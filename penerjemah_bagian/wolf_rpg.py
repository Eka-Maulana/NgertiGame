# Bagian dari penerjemah.py (wolf_rpg). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
# ---------------------------------------------------------- Wolf RPG Editor (data lepas: Data/MapData/*.mps,
# Data/BasicData/CommonEvent.dat, *DataBase.dat). Struktur diurai hanya untuk MENCARI posisi string; string lalu
# diganti di tempat (panjang string tersimpan lokal, tidak ada offset global), sehingga bagian lain file utuh.
# Arsip .wolf (DXA v5/v6/v8, kunci bawaan Wolf) dan lapisan enkripsi/kompresi file data (2.x, 3.x LZ4, 3.x Pro)
# dibuka lewat inti Rust (pustaka fenriir); tanpa inti Rust hanya data lepas yang bisa. Teks UTF-8 (Wolf 3.x)
# dikenali dari byte 'U' di penanda file.
KODE_WOLF = re.compile(r"\\(?:cself|cdb|udb|sdb|self|sys|space|ax|ay|font|img|ruby|[a-zA-Z])\[[^\]\n]*\]"
                       r"|\\[-.^|!<>_EN]|<[CLR]>|\\\\")
WOLF_MAGIC_PETA = b"WOLFM"
WOLF_MAGIC_CE = bytes([0x00, 0x57, 0x00, 0x00, 0x4F, 0x4C, 0x00, 0x46, 0x43, 0x00, 0x8F])
WOLF_MAGIC_DB = bytes([0x57, 0x00, 0x00, 0x4F, 0x4C, 0x00, 0x46, 0x4D, 0x00, 0xC1])
WOLF_PESAN, WOLF_PILIH, WOLF_GAMBAR = 101, 102, 150
# perintah lain yang membawa teks: isi variabel teks, syarat teks, panggil common event (langsung/dengan nama), tulis database
WOLF_LAIN = {122: "set", 112: "syarat", 210: "panggil", 300: "panggil", 250: "db"}


class _WolfBaca:
    def __init__(self, b, enc="cp932"):
        self.b, self.p, self.enc = b, 0, enc
        self.str = []                        # [(posisi_awal_int_panjang, panjang_total, teks, jenis)]

    def u8(self):
        v = self.b[self.p]
        self.p += 1
        return v

    def i32(self):
        v = struct.unpack_from("<i", self.b, self.p)[0]
        self.p += 4
        return v

    def lewat(self, n):
        if self.p + n > len(self.b):
            raise ValueError("data terpotong")
        self.p += n

    def cocok(self, data):
        if self.b[self.p:self.p + len(data)] != data:
            raise ValueError(f"penanda tidak cocok di {self.p:#x}")
        self.p += len(data)

    def s(self, catat=None):
        awal = self.p
        n = self.i32()
        if n < 0 or self.p + n > len(self.b):
            raise ValueError(f"string rusak di {awal:#x}")
        raw = self.b[self.p:self.p + n]
        self.p += n
        t = raw[:-1].decode(self.enc, "replace") if n else ""
        if catat:
            self.str.append((awal, 4 + n, t, catat))
        return t


def wolf_perintah(r, kumpul):
    """Satu perintah event. kumpul(cid, jenis) -> jenis string yang dicatat (atau None)."""
    nargs = r.u8() - 1
    cid = r.i32()
    args = [r.i32() for _ in range(max(0, nargs))]
    r.u8()                                   # indent
    nstr = r.u8()
    for k in range(nstr):
        jenis = None
        if cid == WOLF_PESAN and k == 0:
            jenis = "dialog"
        elif cid == WOLF_PILIH:
            jenis = "pilihan"
        elif cid == WOLF_GAMBAR and k == 0 and args and ((args[0] >> 4) & 7) == 2:
            jenis = "sistem"                 # gambar berupa teks
        elif cid in WOLF_LAIN:
            jenis = (WOLF_LAIN[cid], k, cid, tuple(args[:4]))
        r.s(kumpul(cid, jenis, k) if jenis else None)
    akhir = r.u8()
    if akhir == 1:                           # perintah gerak: rute
        r.lewat(6)
        for _ in range(r.i32()):
            r.u8()
            n = r.u8()
            r.lewat(4 * n)
            r.cocok(b"\x01\x00")
    elif akhir != 0:
        raise ValueError(f"akhir perintah tak dikenal ({akhir}) di {r.p:#x}")


def wolf_daftar_perintah(r, label):
    n = r.i32()
    if not 0 <= n < 1_000_000:
        raise ValueError("jumlah perintah tidak wajar")
    for i in range(n):
        wolf_perintah(r, lambda cid, jenis, k, i=i: (f"{label}.C{i}" + (f".{k}" if cid == WOLF_PILIH else f".s{k}" if cid in WOLF_LAIN else ""), jenis))


def wolf_urai_peta(b, enc):
    r = _WolfBaca(b, enc)
    if b[10:15] != WOLF_MAGIC_PETA:
        raise ValueError("bukan peta Wolf")
    r.p = 0x14
    if r.i32() != 0x64:
        raise ValueError("versi peta tidak didukung")
    r.u8()
    r.s()                                    # string kepala
    r.i32()                                  # tileset
    w, h = r.i32(), r.i32()
    r.i32()
    r.lewat(w * h * 3 * 4)
    while (ind := r.u8()) == 0x6F:
        r.cocok(b"\x39\x30\x00\x00")
        eid = r.i32()
        r.s()                                # nama event
        r.lewat(8)
        r.i32()
        r.cocok(b"\x00\x00\x00\x00")
        hal = 0
        while (ih := r.u8()) == 0x79:
            r.i32()
            r.s()                            # grafis
            r.lewat(4 + 1 + 4 + 16 + 16 + 4 + 1 + 1)
            for _ in range(r.i32()):         # rute gerak halaman
                r.u8()
                n = r.u8()
                r.lewat(4 * n)
                r.cocok(b"\x01\x00")
            wolf_daftar_perintah(r, f"E{eid}.P{hal}")
            r.cocok(b"\x03\x00\x00\x00")
            r.lewat(3)
            if r.u8() != 0x7A:
                raise ValueError("akhir halaman event tidak cocok")
            hal += 1
        if ih != 0x70:
            raise ValueError("penanda halaman event tidak cocok")
    if ind != 0x66 or r.p != len(b):
        raise ValueError("peta tidak terbaca utuh")
    return r.str


def wolf_urai_ce(b, enc):
    r = _WolfBaca(b, enc)
    r.cocok(WOLF_MAGIC_CE)
    for _ in range(r.i32()):
        if r.u8() != 0x8E:
            raise ValueError("penanda common event tidak cocok")
        ceid = r.i32()
        r.i32()
        r.lewat(7)
        r.s()                                # nama
        wolf_daftar_perintah(r, f"CE{ceid}")
        r.s()
        r.s()                                # keterangan
        if r.u8() != 0x8F:
            raise ValueError("penanda data common event tidak cocok")
        m = b"\x0a\x00\x00\x00"
        r.cocok(m)
        for _ in range(10):
            r.s()
        r.cocok(m)
        r.lewat(10)
        r.cocok(m)
        for _ in range(10):
            for _ in range(r.i32()):
                r.s()
        r.cocok(m)
        for _ in range(10):
            r.lewat(4 * r.i32())
        r.lewat(0x1D)
        for _ in range(100):
            r.s()
        if r.u8() != 0x91:
            raise ValueError("penanda 0x91 tidak cocok")
        r.s()
        ind = r.u8()
        if ind == 0x92:
            r.s()
            r.i32()
            if r.u8() != 0x92:
                raise ValueError("penanda 0x92 tidak cocok")
        elif ind != 0x91:
            raise ValueError("penanda akhir common event tidak cocok")
    if r.u8() != 0x8F:
        raise ValueError("akhir CommonEvent.dat tidak cocok")
    return r.str


def wolf_crypt(data, seeds):
    d = bytearray(data)
    for s, seed in enumerate(seeds):
        for i in range(0, len(d), (1, 2, 5)[s]):
            seed = (seed * 0x343FD + 0x269EC3) & 0xFFFFFFFF
            d[i] ^= (seed >> 28) & 7
    return bytes(d)


def wolf_buka_db(raw):
    """-> (kepala, isi_terbuka, terenkripsi)"""
    if raw[0] == 0:
        return raw[:1], raw[1:], False
    kepala = raw[:10]
    return kepala, wolf_crypt(raw[10:], [kepala[i] for i in (0, 3, 9)]), True


def wolf_urai_db(isi, terenkripsi, enc, label):
    r = _WolfBaca(isi, enc)
    if terenkripsi:
        r.u8()
    else:
        r.cocok(WOLF_MAGIC_DB)
    for t in range(r.i32()):
        r.cocok(b"\xfe\xff\xff\xff")
        r.i32()
        info = [r.i32() for _ in range(r.i32())]
        n_int = sum(1 for x in info if x < 0x07D0)
        n_str = len(info) - n_int
        for d in range(r.i32()):
            r.lewat(4 * n_int)
            for k in range(n_str):
                r.s((f"{label}.T{t}.D{d}.S{k}", "database"))
    if r.p < len(isi) and r.u8() != 0xC1:
        raise ValueError("akhir database tidak cocok")
    return r.str


WOLF_JENIS_FENRIIR = {"ce": 1, "db": 2, "peta": 4}
_WOLF_UTF8_INDEKS = {"peta": 16, "ce": 5, "db": 5}      # posisi byte penanda yang jadi 'U' di file UTF-8 (isi terbuka)


def wolf_arsip(root):
    """Arsip .wolf game: Data.wolf (2.x) atau Data/*.wolf (3.x: BasicData.wolf, MapData.wolf, ...)."""
    out = []
    a = ci(root, "Data.wolf")
    if a and os.path.isfile(a):
        out.append(a)
    data = ci(root, "Data")
    if data and os.path.isdir(data):
        out += sorted(os.path.join(data, f) for f in os.listdir(data)
                      if f.lower().endswith(".wolf") and os.path.isfile(os.path.join(data, f)))
    return out


def wolf_jalur_lepas(arsip_rel, nama):
    """Jalur berkas lepas yang setara dengan isi arsip .wolf: Data.wolf::Picture/a.png -> Data/Picture/a.png,
    Data/Picture.wolf::a.png -> Data/Picture/a.png (dipakai sebagai letak gambar pengganti)."""
    dasar = arsip_rel.strip("/")
    dasar = dasar[:-5] if dasar.lower().endswith(".wolf") else dasar
    n = nama.strip("/")
    stem = dasar.rsplit("/", 1)[-1]
    if n.lower().startswith(stem.lower() + "/") and "/" in dasar:
        n = n[len(stem) + 1:]
    return dasar + "/" + n


def wolf_gambar_pengganti(pr):
    """Gambar pengganti (Terjemahkan gambar / Penjelajah › Ganti) yang aslinya ada di dalam arsip .wolf.
    -> {arsip_rel: {nama_bytes: isi}}; ditulis bersama teks saat arsip dibangun ulang."""
    src = folder_gambar(pr)
    if not os.path.isdir(src):
        return {}
    berkas = {}
    for r, _ds, fs in os.walk(src):
        for f in fs:
            p = os.path.join(r, f)
            berkas[os.path.relpath(p, src).replace("\\", "/").lower()] = p
    out = {}
    for p in wolf_arsip(pr.root):
        a = os.path.relpath(p, pr.root).replace("\\", "/")
        dasar = (a[:-5] if a.lower().endswith(".wolf") else a).lower() + "/"
        if not any(k.startswith(dasar) for k in berkas):
            continue                                   # arsip ini tidak punya gambar pengganti: tidak dibuka
        try:
            isi = _wolf_isi_arsip(pr, a)
        except (ValueError, OSError) as ex:
            print(f"  [!] {a}: gambar pengganti tidak bisa dipasang ({ex}).")
            continue
        for nama, (nb, _lama) in isi.items():
            k = wolf_jalur_lepas(a, nama).lower()
            if k in berkas:
                out.setdefault(a, {})[nb] = _baca(berkas[k], "rb")
    return out


def _wolf_nama(b):
    try:
        return b.decode("utf-8")
    except UnicodeDecodeError:
        return b.decode("cp932", "replace")


def _wolf_jenis(nama):
    low = nama.lower().replace("\\", "/")
    if low.endswith(".mps"):
        return "peta"
    if low.endswith("commonevent.dat"):
        return "ce"
    if low.endswith("database.dat"):
        return "db"
    return None


def _wolf_isi_arsip(pr, rel_arsip):
    """Isi arsip .wolf dari salinan ASLI: {nama: (nama_bytes, isi)}; di-cache per proses."""
    cache = pr.__dict__.setdefault("_wolf_arsip", {})
    if rel_arsip not in cache:
        inti = inti_rust()
        if not (inti and inti.ada("wolf_arsip_buka")):
            raise ValueError("arsip .wolf butuh inti Rust (ngerti_core) versi baru")
        raw = _baca(pr.cadangkan(os.path.join(pr.root, rel_arsip)), "rb")
        cache[rel_arsip] = {_wolf_nama(n).replace("\\", "/"): (n, isi) for n, isi in inti.wolf_arsip_buka(raw)}
    return cache[rel_arsip]


def wolf_dir(pr):
    data = ci(pr.root, "Data")
    return data


def wolf_cek(d, isi):
    if wolf_arsip(d) and (ci(d, "Game.exe") or ci(d, "GamePro.exe") or ci(d, "Config.exe") or ci(d, "Data")):
        return True
    data = ci(d, "Data")
    if not data or not os.path.isdir(data):
        return False
    basic = ci(data, "BasicData")
    return bool(basic and (ci(basic, "CommonEvent.dat") or ci(basic, "Game.dat")) and ci(data, "MapData"))


def wolf_file(pr):
    """-> [(rel, jenis)] jenis: peta | ce | db. File di arsip .wolf: rel = '<arsip>::<nama di arsip>'.
    Bila data lepas ada, itu yang dipakai (game memuatnya lebih dulu)."""
    data = wolf_dir(pr)
    out = []
    basic, peta = (ci(data, "BasicData"), ci(data, "MapData")) if data else (None, None)
    if not (basic and os.path.isdir(basic)):
        for a in wolf_arsip(pr.root):
            rel_a = os.path.relpath(a, pr.root).replace(os.sep, "/")
            try:
                isi = _wolf_isi_arsip(pr, rel_a)
            except ValueError as ex:
                j = catat_gagal(pr, rel_a, a, "isi arsip itu", ex)
                if j == "baru" and "Rust" not in str(ex):         # arsip DXA berkunci sendiri (Wolf Pro)
                    catat_tak_terbaca(pr, rel_a, "terkunci", "arsip .wolf memakai kunci buatan pembuat game", "isi arsip itu")
                continue
            for nama in sorted(isi):
                j = _wolf_jenis(nama)
                if j:
                    out.append((f"{rel_a}::{nama}", j))
        return out
    if basic:
        for f in sorted(os.listdir(basic)):
            low = f.lower()
            rel = os.path.relpath(os.path.join(basic, f), pr.root).replace(os.sep, "/")
            if low == "commonevent.dat":
                out.append((rel, "ce"))
            elif low.endswith("database.dat"):
                out.append((rel, "db"))
    if peta:
        for f in sorted(os.listdir(peta)):
            if f.lower().endswith(".mps"):
                out.append((os.path.relpath(os.path.join(peta, f), pr.root).replace(os.sep, "/"), "peta"))
    return out


def _wolf_raw(pr, rel):
    if "::" in rel:
        a, nama = rel.split("::", 1)
        return _wolf_isi_arsip(pr, a)[nama][1]
    return _baca(pr.cadangkan(os.path.join(pr.root, rel)), "rb")


def _wolf_urai_isi(raw, jenis, enc):
    if jenis == "db":
        kepala, isi, kunci = wolf_buka_db(raw)
        return wolf_urai_db(isi, kunci, enc, "DB"), (kepala, isi, kunci)
    return (wolf_urai_peta if jenis == "peta" else wolf_urai_ce)(raw, enc), (b"", raw, False)


def _wolf_urai(pr, rel, jenis, enc):
    """-> (daftar_string, (kepala, isi, kunci), lapis). lapis = None untuk file biasa, atau
    {"raw": file_asli, "enc": ...} bila isinya dibuka lewat fenriir (enkripsi/kompresi 3.x, teks UTF-8)."""
    raw = _wolf_raw(pr, rel)
    try:
        d, x = _wolf_urai_isi(raw, jenis, enc)
        return d, x, None
    except (ValueError, IndexError, struct.error) as ex0:
        inti = inti_rust()
        if not (inti and inti.ada("wolf_data_buka")):
            raise
        try:
            utf8, berlapis, isi = inti.wolf_data_buka(raw, WOLF_JENIS_FENRIIR[jenis])
        except ValueError:
            raise ex0
        # fenriir melepas byte 0 di depan CE/database; pengurai Python mengharapkannya, jadi dipasang lagi sementara
        tambah = b"\0" if jenis in ("ce", "db") and isi[:1] == b"\x57" else b""
        buf = bytearray(tambah + isi)
        k = _WOLF_UTF8_INDEKS[jenis] + len(tambah)
        utf8 = utf8 or (len(buf) > k and buf[k] == 0x55)
        normal = bytearray(buf)
        if utf8 and normal[k] == 0x55:
            normal[k] = 0x00                       # penanda UTF-8 -> bentuk Shift-JIS agar pengurai mengenalinya
        enc2 = "utf-8" if utf8 else enc
        d, (kepala, _isi_n, kunci) = _wolf_urai_isi(bytes(normal), jenis, enc2)
        if kunci or kepala not in (b"", tambah):
            raise ex0
        isi_buf = bytes(buf)[len(kepala):]
        return d, (kepala, isi_buf, False), {"raw": raw, "enc": enc2, "potong": len(tambah)}


def _wolf_kolom(pr, rel):
    """Nama kolom database dari file .project di sebelahnya -> {tipe: [nama kolom teks]} (kosong bila tidak terbaca)."""
    try:
        raw = _wolf_raw(pr, re.sub(r"(?i)\.dat$", ".project", rel))
    except (KeyError, OSError, ValueError):
        return {}
    for enc in ("cp932", "utf-8"):
        try:
            r, out = _WolfBaca(raw, enc), {}
            for t in range(r.i32()):
                r.s()
                kol = [r.s() for _ in range(r.i32())]
                for _ in range(r.i32()):
                    r.s()
                r.s()
                n = r.i32()
                r.lewat(n)                          # jenis tiap kolom
                for _ in range(r.i32()):
                    r.s()
                for _ in range(r.i32()):
                    for _ in range(r.i32()):
                        r.s()
                for _ in range(r.i32()):
                    r.lewat(4 * r.i32())
                for _ in range(r.i32()):
                    r.i32()
                out[t] = kol
            if out and not any("\ufffd" in x for k in out.values() for x in k):
                return out
        except (ValueError, IndexError, struct.error):
            continue
    return {}


def _wolf_pilih(semua):
    """Pilih teks dari perintah selain pesan. semua: [(rel, jenis, daftar)]. -> {(rel, path)} yang tampil ke pemain."""
    banding, tampil = set(), set()
    for rel, _j, daftar in semua:
        for _a, _u, t, (path, kind) in daftar:
            if isinstance(kind, tuple):
                if kind[0] == "syarat" and t:
                    banding.add(t)
                if kind[0] == "panggil":
                    pass
            if not isinstance(kind, tuple) or kind[0] == "set":
                ce = path.split(".")[0] if path.startswith("CE") else ""
                if kind == "database":
                    continue
                if isinstance(kind, tuple):
                    continue
                for nm, n in re.findall(r"\\(s|cself|self)\[(\d+)\]", t):
                    tampil.add((ce if nm == "cself" else "", {"s": 3000000, "cself": 1600000, "self": 1100000}[nm] + int(n)))
    ya = set()
    for rel, _j, daftar in semua:
        for _a, _u, t, (path, kind) in daftar:
            if not isinstance(kind, tuple) or not _wolf_ada_teks(t) or t in banding:
                continue
            jenis, k, cid, arg = kind
            kt = kuat_teks(KODE_WOLF.sub("", t))
            ce = path.split(".")[0] if path.startswith("CE") else ""
            if jenis == "set" and k == 0:
                v = arg[0] if arg else 0
                if (ce if 1600000 <= v < 1700000 else "", v) in tampil and kt or kt == 2:
                    ya.add((rel, path))
            elif jenis == "panggil" and k >= 1:
                tuju = f"CE{arg[0] - 500000}" if cid == 210 and arg and 500000 <= arg[0] < 600000 else None
                if tuju and (tuju, 1600005 + k - 1) in tampil and kt or kt == 2:
                    ya.add((rel, path))
            elif jenis == "db" and k == 0 and kt == 2:
                ya.add((rel, path))
    return ya, banding


def _wolf_teks(t):
    return t.replace("\r\n", "\n")


def _wolf_ada_teks(t):
    return bool(re.search(r"[^\W\d_]", KODE_WOLF.sub("", t))) and not re.fullmatch(r"[\w./\\ -]+\.\w{2,4}", t.strip())


def wolf_ekstrak(pr):
    enc = enc_vn()
    entries, semua = [], []
    for rel, jenis in wolf_file(pr):
        try:
            semua.append((rel, jenis, _wolf_urai(pr, rel, jenis, enc)[0]))
        except (ValueError, IndexError, struct.error) as ex:
            try:
                isi = _wolf_raw(pr, rel)
            except (OSError, ValueError, KeyError):
                isi = b""
            catat_gagal(pr, rel, isi, {"peta": "dialog di peta itu", "ce": "teks common event", "db": "teks database itu"}[jenis], ex)
    ya, banding = _wolf_pilih(semua)
    for rel, jenis, daftar in semua:
        kolom = _wolf_kolom(pr, rel) if jenis == "db" else {}
        for awal, uk, t, (path, kind) in daftar:
            if isinstance(kind, tuple):
                if (rel, path) not in ya:
                    continue
                kind = "sistem"
            elif jenis == "db":
                m = re.match(r"DB\.T(\d+)\.D\d+\.S(\d+)$", path)
                nk = (kolom.get(int(m.group(1))) or []) if m else []
                if t in banding or re.fullmatch(r"[^\s。、！？]+(/[^\s。、！？]+)+/?", t.strip()):
                    continue                                   # nilai pembanding atau jalur gambar/suara
                if nk and len(nk) > int(m.group(2)) and re.search(r"(?i)ファイル|画像|BGM|SE名|効果音|アニメ|グラフィック|変数|番号|file|graphic|image|sound|path", nk[int(m.group(2))]) \
                        and kuat_teks(t) < 2:
                    continue
            t = _wolf_teks(t)
            if _wolf_ada_teks(t):
                e = entri(rel, path, t, kind)
                if jenis != "db":
                    e["grup"] = f"{os.path.basename(rel)} {path.split('.')[0]}"
                entries.append(e)
    return entries


def wolf_inject(pr, entries, lap):
    enc = enc_vn()
    per_file = {}
    for e in entries:
        tl = terjemahan_valid(e, KODE_WOLF, lap)
        if tl is not None:
            per_file.setdefault(e["file"], {})[e["path"]] = (tl, e.get("kind"))
            lap.dipakai += 1
    n = 0
    lebar = int(SET.get("wolf_lebar", 50))
    arsip_ganti = {}                                   # rel arsip -> {nama_bytes: isi baru}
    for rel, jenis in wolf_file(pr):
        ganti = per_file.get(rel)
        if not ganti:
            continue
        try:
            daftar, (kepala, isi, kunci), lapis = _wolf_urai(pr, rel, jenis, enc)
        except (ValueError, IndexError, struct.error):
            continue
        enc_f = lapis["enc"] if lapis else enc
        out, last = bytearray(), 0
        for awal, uk, t, (path, kind) in daftar:
            if path not in ganti:
                continue
            tl, _k = ganti[path]
            if kind == "dialog" and lebar > 0:
                tl = "\n".join(bungkus(b, lebar, satukan=False) if b.strip() else b for b in tl.split("\n"))
            if "\r\n" in t:
                tl = tl.replace("\n", "\r\n")
            raw = (tl.encode("utf-8") if enc_f == "utf-8" else teks_sjis_aman(tl).encode(enc, "replace")) + b"\0"
            out += isi[last:awal] + struct.pack("<i", len(raw)) + raw
            last = awal + uk
        out += isi[last:]
        data = bytes(out)
        if jenis == "db":
            data = kepala + (wolf_crypt(data, [kepala[i] for i in (0, 3, 9)]) if kunci else data)
        if lapis:
            data = inti_rust().wolf_data_tutup(lapis["raw"], WOLF_JENIS_FENRIIR[jenis], data[lapis["potong"]:])
        if "::" in rel:
            a, nama = rel.split("::", 1)
            arsip_ganti.setdefault(a, {})[_wolf_isi_arsip(pr, a)[nama][0]] = data
            continue
        tulis_atomik(os.path.join(pr.root, rel), data)
        n += 1
    n_gbr = 0
    for a, g in wolf_gambar_pengganti(pr).items():
        arsip_ganti.setdefault(a, {}).update(g)
        n_gbr += len(g)
    if n_gbr:
        print(f"  {n_gbr} gambar pengganti ikut ditulis ke arsip .wolf.")
    for a, ganti in arsip_ganti.items():
        path = os.path.join(pr.root, a)
        try:
            baru = inti_rust().wolf_arsip_ganti(_baca(pr.cadangkan(path), "rb"), ganti)
        except ValueError as ex:
            print(f"  [!] {a} gagal dibangun ulang ({ex}); arsip asli dipakai.")
            for e in entries:
                if e["file"].startswith(a + "::"):
                    lap.lewati(e, f"{a}: arsip gagal dibangun ulang -> asli dipakai")
                    lap.dipakai -= 1
            continue
        cek = dict(inti_rust().wolf_arsip_buka(baru))
        if any(cek.get(k) != v for k, v in ganti.items()):
            print(f"  [!] {a}: isi arsip baru tidak sama setelah dibuka ulang; arsip asli dipakai.")
            for e in entries:
                if e["file"].startswith(a + "::"):
                    lap.lewati(e, f"{a}: verifikasi arsip gagal -> asli dipakai")
                    lap.dipakai -= 1
            continue
        tulis_atomik(path, baru)
        n += 1
    return n


