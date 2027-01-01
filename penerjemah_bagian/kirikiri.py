# Bagian dari penerjemah.py (kirikiri). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
# ==========================================================
# KIRIKIRI / KAG3  (.ks di folder atau di dalam .xp3)  -> berlaku juga untuk Kirikiroid2
# ==========================================================
XP3_MAGIC = b"XP3\r\n \n\x1a\x8b\x67\x01"


def xp3_dalam_exe(f):
    """Arsip XP3 yang ditempel di belakang exe game (KiriKiri Releaser) -> posisi awalnya, atau None."""
    f.seek(0)
    if f.read(2) != b"MZ":
        return None
    f.seek(0, 2)
    ukuran, pos, sisa = f.tell(), 0, b""
    f.seek(0)
    while pos < ukuran:
        b = f.read(4 << 20)
        if not b:
            return None
        g, i = sisa + b, -1
        while True:
            i = g.find(XP3_MAGIC, i + 1)
            if i < 0:
                break
            p = pos - len(sisa) + i
            if p % 16 == 0 and i + 19 <= len(g) and 0 < struct.unpack_from("<Q", g, i + 11)[0] < ukuran - p:
                return p
        pos, sisa = pos + len(b), g[-32:]
    return None


def kiri_exe_berisi(folder):
    """Exe di folder game yang memuat arsip XP3 (hasil dicatat per ukuran dan waktu ubah)."""
    out = []
    try:
        isi = sorted(os.listdir(folder))
    except OSError:
        return out
    for f in isi:
        p = os.path.join(folder, f)
        if not f.lower().endswith(".exe") or not os.path.isfile(p):
            continue
        st = os.stat(p)
        k = (p, st.st_size, st.st_mtime_ns)
        if k not in _XP3_EXE:
            try:
                with open(p, "rb") as fh:
                    _XP3_EXE[k] = xp3_dalam_exe(fh) is not None
            except OSError:
                _XP3_EXE[k] = False
        if _XP3_EXE[k]:
            out.append(f)
    return out


_XP3_EXE = {}


def xp3_indeks(f, adler=None):
    """-> {nama: (segmen, protected)}. adler (dict, opsional) diisi {nama: nilai adlr di indeks}: game yang
    menyamarkan isi arsip per file sering menurunkan kuncinya dari nilai ini."""
    f.seek(0)
    dasar = 0
    if f.read(11) != XP3_MAGIC:
        dasar = xp3_dalam_exe(f)
        if dasar is None:
            raise ValueError("bukan arsip XP3")
        f.seek(dasar + 11)
    off = struct.unpack("<Q", f.read(8))[0]
    if off == 0x17:
        _ver, _flag, _tsize, off = struct.unpack("<IBQQ", f.read(21))
    f.seek(dasar + off)
    flag = f.read(1)[0]
    if flag & 7 == 1:
        csize, _rsize = struct.unpack("<QQ", f.read(16))
        data = zlib.decompress(f.read(csize))
    else:
        data = f.read(struct.unpack("<Q", f.read(8))[0])
    files, pos = {}, 0
    while pos + 12 <= len(data):
        tag, size = data[pos:pos + 4], struct.unpack("<Q", data[pos + 4:pos + 12])[0]
        chunk = data[pos + 12:pos + 12 + size]
        pos += 12 + size
        if tag != b"File":
            continue
        nama, segs, prot, p = None, [], False, 0
        while p + 12 <= len(chunk):
            t2, s2 = chunk[p:p + 4], struct.unpack("<Q", chunk[p + 4:p + 12])[0]
            c2 = chunk[p + 12:p + 12 + s2]
            p += 12 + s2
            if t2 == b"info":
                fl, _o, _a, nl = struct.unpack("<IQQH", c2[:22])
                nama = c2[22:22 + nl * 2].decode("utf-16-le", "replace").replace("\\", "/")
                prot = bool(fl & 0x80000000)
            elif t2 == b"segm":
                for i in range(0, len(c2) - 27, 28):
                    fl, o, osz, asz = struct.unpack("<IQQQ", c2[i:i + 28])
                    segs.append((fl, dasar + o, osz, asz))
            elif t2 == b"adlr" and len(c2) >= 4 and adler is not None:
                adler["_"] = struct.unpack("<I", c2[:4])[0]
        if nama:
            files[nama] = (segs, prot)
            if adler is not None and "_" in adler:
                adler[nama] = adler.pop("_")
        elif adler is not None:
            adler.pop("_", None)
    return files


def xp3_baca(f, segs):
    out = bytearray()
    for fl, o, _osz, asz in segs:
        f.seek(o)
        b = f.read(asz)
        out += zlib.decompress(b) if (fl & 7) == 1 else b
    return bytes(out)


def xp3_tulis(path, files, adler=None, akar=False):
    """Tulis arsip XP3 sederhana (tanpa enkripsi). files: {nama: bytes}. adler: {nama: nilai adlr} yang dipakai
    menggantikan checksum isi (untuk file yang disamarkan dengan kunci turunan adlr file aslinya).
    akar=True (patch): file di subfolder juga didaftarkan dengan nama tanpa folder, menunjuk isi yang sama. KiriKiri
    memasang patch sebagai 'patch.xp3>' dan mencari file menurut namanya di akar arsip, jadi 'scenario/a.ks' saja
    tidak pernah ditemukan dan game tetap memakai isi data.xp3. -> jumlah nama yang bentrok (tidak didaftarkan)."""
    adler = adler or {}
    bentrok = 0
    tmp = path + ".tmp"
    with open(tmp, "wb") as o:
        o.write(XP3_MAGIC + b"\0" * 8)
        daftar = []
        for nama, data in files.items():
            off = o.tell()
            o.write(data)
            daftar.append((nama, off, len(data), adler.get(nama, zlib.adler32(data) & 0xFFFFFFFF)))
        if akar:
            ada = {n.lower() for n, *_ in daftar}
            for nama, off, n, ad in list(daftar):
                dasar = nama.replace("\\", "/").rsplit("/", 1)[-1]
                if dasar == nama:
                    continue
                if dasar.lower() in ada:
                    bentrok += 1
                    continue
                ada.add(dasar.lower())
                daftar.append((dasar, off, n, ad))
        idx = b""
        for nama, off, n, ad in daftar:
            nb = nama.encode("utf-16-le")
            info = struct.pack("<IQQH", 0, n, n, len(nb) // 2) + nb
            segm = struct.pack("<IQQQ", 0, off, n, n)
            body = (b"info" + struct.pack("<Q", len(info)) + info + b"segm" + struct.pack("<Q", len(segm)) + segm +
                    b"adlr" + struct.pack("<Q", 4) + struct.pack("<I", ad))
            idx += b"File" + struct.pack("<Q", len(body)) + body
        zi = zlib.compress(idx)
        ioff = o.tell()
        o.write(b"\x01" + struct.pack("<QQ", len(zi), len(idx)) + zi)
        o.seek(11)
        o.write(struct.pack("<Q", ioff))
    os.replace(tmp, path)
    return bentrok


def kiri_buka_teks(raw):
    """Teks KiriKiri yang disamarkan (header FE FE <mode> FF FE): mode 0 XOR, 1 tukar bit, 2 zlib.
    -> bytes UTF-16LE ber-BOM yang bisa dibaca biasa (engine juga membaca teks polos), atau raw bila bukan samaran."""
    if len(raw) < 5 or raw[:2] != b"\xfe\xfe" or raw[3:5] != b"\xff\xfe":
        return raw
    mode, isi = raw[2], raw[5:]
    if mode == 2:
        csz, _usz = struct.unpack_from("<QQ", isi, 0)
        return b"\xff\xfe" + zlib.decompress(isi[16:16 + csz])
    n = len(isi) // 2
    ch = list(struct.unpack(f"<{n}H", isi[:n * 2]))
    if mode == 0:
        ch = [c ^ (((c & 0xFE) << 8) ^ 1) if c >= 0x20 else c for c in ch]
    elif mode == 1:
        ch = [((c & 0xAAAA) >> 1) | ((c & 0x5555) << 1) for c in ch]
    else:
        raise ValueError(f"samaran teks KiriKiri mode {mode} belum dikenal")
    return b"\xff\xfe" + struct.pack(f"<{n}H", *ch)


def _ks_masuk_akal(b):
    """Apakah byte ini terlihat seperti skrip .ks/.tjs polos?"""
    contoh = b[:2048]
    if b[:2] == b"\xff\xfe":
        daftar_enc, contoh = ("utf-16-le",), contoh[2:len(contoh) // 2 * 2]
    elif b[:2] == b"\xfe\xff":
        daftar_enc, contoh = ("utf-16-be",), contoh[2:len(contoh) // 2 * 2]
    else:
        daftar_enc = ("utf-8", "cp932")
        if b[:3] == b"\xef\xbb\xbf":
            contoh = contoh[3:]
    for enc in daftar_enc:
        try:
            t = contoh.decode(enc)
        except UnicodeDecodeError:
            try:
                t = contoh[:-1].decode(enc)
            except UnicodeDecodeError:
                continue
        kontrol = sum(1 for c in t if ord(c) < 32 and c not in "\r\n\t")
        if t and kontrol <= len(t) * 0.01 and re.search(r"[\[@*;]", t) and sum(c.isalpha() for c in t) >= len(t) * 0.2:
            return True
    return False


def _ks_acak(b):
    """Skrip .ks yang byte-nya bukan teks dalam sandi huruf apa pun yang dipakai KiriKiri: dienkripsi (atau rusak)."""
    if len(b) < 32 or _ks_masuk_akal(b):
        return False
    if tampak_acak(b[:65536]):
        return True
    c = b[:4096]
    if c[:2] in (b"\xff\xfe", b"\xfe\xff"):
        t = c[2:len(c) // 2 * 2].decode("utf-16-le" if c[:1] == b"\xff" else "utf-16-be", "replace")
    else:
        t = c.decode("cp932", "replace")
        if "\ufffd" in t:
            u = c.decode("utf-8", "replace")
            t = u if u.count("\ufffd") < t.count("\ufffd") else t
    return sum(1 for x in t if x == "\ufffd" or ord(x) < 32 and x not in "\r\n\t") > len(t) * 0.08


def kiri_coba_buka(data):
    """Entri XP3 bertanda 'protected': sering tetap polos, kadang disamarkan header FE FE, kadang XOR 1 byte.
    -> (data_polos, kunci_xor_atau_None) atau None bila memang terenkripsi (cxdec dsb.)."""
    if data[:2] == b"\xfe\xfe":
        try:
            return kiri_buka_teks(data), None
        except Exception:
            return None
    if _ks_masuk_akal(data):
        return data, None
    if len(data) >= 2:
        k = data[0] ^ 0xFF
        if data[1] ^ k == 0xFE:                         # XOR konstan: BOM UTF-16 muncul setelah di-XOR
            polos = bytes(x ^ k for x in data)
            if _ks_masuk_akal(polos):
                return polos, k
        contoh = data[:4096]
        def skor(k):           # skrip KAG penuh dengan [ ] @ * ; dan baris baru
            return sum(contoh.count(c ^ k) for c in b"[]@*;\n\r")
        for k in sorted(range(1, 256), key=skor, reverse=True)[:16]:
            polos = bytes(x ^ k for x in data)
            if _ks_masuk_akal(polos):
                return polos, k
    return None


RE_PATCH_XP3 = re.compile(r"^patch(\d*)\.xp3$", re.I)


def _urut_xp3(f):
    """Urutan baca KiriKiri: arsip biasa dulu, lalu patch.xp3, patch2.xp3, patch3.xp3, ... (yang belakangan menang)."""
    m = RE_PATCH_XP3.match(f)
    return (1, int(m.group(1) or 1), f.lower()) if m else (0, 0, f.lower())


def kiri_patch_luar(pr):
    """patch*.xp3 di folder game yang BUKAN buatan NgertiGame (mis. patch terjemahan Inggris dari penggemar)."""
    dibuat = {os.path.abspath(p) for p in pr.daftar_dibuat()}
    try:
        isi = os.listdir(pr.root)
    except OSError:
        return []
    return sorted((f for f in isi if RE_PATCH_XP3.match(f) and os.path.abspath(os.path.join(pr.root, f)) not in dibuat),
                  key=_urut_xp3)


def _file_pilihan_sumber(pr):
    return os.path.join(pr.kerja, "kiri_sumber.json")


def kiri_baca_pilihan_sumber(pr):
    """'patch' (teks dari patch yang sudah ada, bawaan) atau 'asli' (skrip asli di data.xp3, patch lain diabaikan)."""
    f = _file_pilihan_sumber(pr)
    d = baca_json(f) if os.path.exists(f) else {}
    return d.get("sumber") if d.get("sumber") in ("patch", "asli") else None


def kiri_pilih_sumber(pr, tanya_lagi=True):
    """Bila game punya patch yang bukan buatan kita: tanya sumber teksnya (sekali; diulang saat Ekstrak biasa,
    tidak saat Terjemahkan otomatis). -> 'patch' | 'asli' | None (tidak ada patch luar)."""
    luar = kiri_patch_luar(pr)
    if not luar:
        return None
    lama = kiri_baca_pilihan_sumber(pr)
    if lama and not tanya_lagi:
        print(f"  [Info] Sumber teks: {'patch yang sudah ada (' + ', '.join(luar) + ')' if lama == 'patch' else 'skrip asli (patch yang sudah ada diabaikan)'}.")
        return lama
    print()
    UI.menu("Sumber teks KiriKiri", [(None, [
        ("1", f"Ambil dari patch yang sudah ada ({', '.join(luar)})", "", "Mis. terjemahan Inggris dari penggemar; biasanya lebih rapi."),
        ("2", "Ambil dari skrip asli (data.xp3)", "", "Biasanya Jepang; lebih dekat ke arti aslinya.")])],
        status=["Game ini sudah punya patch yang bukan buatan NgertiGame.",
                "Hasil terjemahan ditulis ke patch bernomor berikutnya, jadi patch itu tidak diubah.",
                "Mengganti sumber setelah menerjemahkan membuat baris yang berbeda perlu diterjemahkan lagi."])
    j = tanya("Pilih", "2" if lama == "asli" else "1").strip()
    sumber = "asli" if j == "2" else "patch"
    try:
        os.makedirs(pr.kerja, exist_ok=True)
        simpan_json(_file_pilihan_sumber(pr), {"sumber": sumber})
    except OSError:
        pass
    return sumber


def _rantai_patch(pr):
    """Patch yang benar-benar dimuat KAG3 (system/Initialize.tjs): patch.xp3, lalu patch2.xp3, patch3.xp3, ... berurutan
    sampai nomor pertama yang tidak ada (nomor sesudah celah tidak pernah dimuat). Yang dimuat belakangan menang."""
    ada = {f.lower(): f for f in os.listdir(pr.root)}
    rantai = [ada["patch.xp3"]] if "patch.xp3" in ada else []
    i = 2
    while f"patch{i}.xp3" in ada:
        rantai.append(ada[f"patch{i}.xp3"])
        i += 1
    return rantai, i


def kiri_nama_patch(pr):
    """Nama patch buatan kita: patch.xp3 bila game tidak punya patch sendiri; bila punya, nomor kosong pertama di ujung
    rantai patch2.xp3, patch3.xp3, ... supaya dimuat PALING AKHIR (menang atas patch milik game, yang tidak diubah)."""
    dibuat = {os.path.abspath(p) for p in pr.daftar_dibuat()}
    milik = lambda f: os.path.abspath(os.path.join(pr.root, f)) in dibuat
    rantai, berikut = _rantai_patch(pr)
    if rantai and milik(rantai[-1]):
        return rantai[-1]
    if not kiri_patch_luar(pr):
        return "patch.xp3"
    for f in rantai:                     # patch lama buatan kita yang kini tidak lagi dimuat paling akhir
        if milik(f):
            try:
                os.remove(os.path.join(pr.root, f))
            except OSError:
                pass
            rantai, berikut = _rantai_patch(pr)
            break
    return f"patch{berikut}.xp3"


RE_MUAT_PATCH_NOMOR = re.compile(r"""["']patch["']\s*\+|patch%d|patch\$\{|patch\d\.xp3""", re.I)


def kiri_muat_patch_bernomor(pr):
    """Apakah skrip awal game (Initialize.tjs / startup.tjs) memuat patch2.xp3 dst.? -> True, False, atau None (tak terbaca,
    mis. terenkripsi). KAG3 standar memuatnya; game dengan skrip awal buatan sendiri bisa tidak."""
    dibuat = {os.path.abspath(p) for p in pr.daftar_dibuat()}
    ditemukan = False
    def cek(isi):
        try:
            b = kiri_buka_teks(isi)
            enc, bom = deteksi_enc(b)
            return bool(RE_MUAT_PATCH_NOMOR.search(b[len(bom):].decode(enc, errors="replace")))
        except Exception:
            return False
    for r, _ds, fs in os.walk(pr.root):
        for f in fs:
            if f.lower() in ("initialize.tjs", "startup.tjs"):
                ditemukan = True
                if cek(_baca(os.path.join(r, f), "rb")):
                    return True
    for f in sorted(os.listdir(pr.root), key=_urut_xp3):
        p = os.path.join(pr.root, f)
        if not f.lower().endswith(".xp3") or os.path.abspath(p) in dibuat:
            continue
        try:
            with open(p, "rb") as fh:
                for nama, (segs, prot) in xp3_indeks(fh).items():
                    if nama.lower().rsplit("/", 1)[-1] in ("initialize.tjs", "startup.tjs") and not prot:
                        ditemukan = True
                        if cek(xp3_baca(fh, segs)):
                            return True
        except Exception:
            continue
    return False if ditemukan else None


def kiri_enc_tulis(meta, baris_asli, baris_baru):
    """KiriKiri/Kirikiroid2 membaca teks tanpa BOM sebagai Shift-JIS. Skrip asli tanpa BOM yang hanya berisi ASCII
    (mis. patch Inggris) terbaca 'UTF-8', sehingga huruf non-ASCII terjemahan (…, é, tanda kutip miring) dulu ditulis
    UTF-8 tanpa BOM dan tampil rusak di game. -> meta (encoding, bom) yang aman."""
    enc, bom = meta
    if bom or enc not in ("utf-8", "cp932"):        # enkoding lain (mis. GBK) ditulis balik apa adanya
        return meta
    teks = "\n".join(baris_baru)
    if all(ord(c) < 128 for c in teks):
        return meta
    if enc == "utf-8" and any(ord(c) >= 128 for c in "\n".join(baris_asli)):
        return meta                      # asli memang UTF-8 bernon-ASCII tanpa BOM: game sudah diatur membacanya begitu
    try:
        teks.encode("cp932")
        return ("cp932", b"")
    except UnicodeEncodeError:
        return ("utf-16-le", b"\xff\xfe")


# Aturan samaran XP3 yang umum (sama dengan filter di koleksi xp3filter.tjs Kirikiroid2): kunci XOR 1 byte per file
# diturunkan dari checksum adlr file. Dikenali dari pasangan (kunci, adlr) yang tercatat saat Ambil teks.
ATURAN_XP3FILTER = (
    ("xor_hash", lambda h: h & 0xFF, "b.xor(0,l,h);"),
    ("xor_hash_rshift_3", lambda h: (h >> 3) & 0xFF, "b.xor(0,l,h>>3);"),
    ("xor_hash_rshift_5", lambda h: (h >> 5) & 0xFF, "b.xor(0,l,h>>5);"),
    ("xor_hash_addrev", lambda h: (~(h + 1)) & 0xFF, "b.xor(0,l,~(h+1));"),
)


def kiri_kenali_samaran(kunci, adler):
    """{nama: kunci} + {nama: adlr} -> (nama_aturan, isi_xp3filter, fungsi_kunci_atau_None) atau None.
    Kunci sama di semua file = XOR konstan; selain itu dicocokkan ke aturan turunan adlr (semua file harus cocok)."""
    if not kunci:
        return None
    nilai = set(kunci.values())
    if len(nilai) == 1:
        k = nilai.pop()
        return f"xor_{k:02x}", f"b.xor(0,l,0x{k:02X});", (lambda h, k=k: k)
    pas = [(k, adler[n]) for n, k in kunci.items() if n in adler]
    if len(pas) < 3:
        return None
    for nama, f, isi in ATURAN_XP3FILTER:
        if all(f(h) == k for k, h in pas):
            return nama, isi, f
    return None


def kiri_pasang_xp3filter(pr):
    """Samaran arsip game dikenali -> tulis xp3filter.tjs di folder game supaya Kirikiroid2 bisa membuka arsipnya
    (game PC tidak memakai berkas ini). Berkas milik pengguna tidak ditimpa. -> nama aturan atau None."""
    f_kunci, f_adler = os.path.join(pr.kerja, "xp3_kunci.json"), os.path.join(pr.kerja, "xp3_adler.json")
    kunci = baca_json(f_kunci) if os.path.exists(f_kunci) else {}
    adler = baca_json(f_adler) if os.path.exists(f_adler) else {}
    hasil = kiri_kenali_samaran(kunci, adler)
    if not hasil:
        return None
    nama, isi, _f = hasil
    try:
        simpan_json(os.path.join(pr.kerja, "xp3_aturan.json"), {"aturan": nama, "filter": isi})
    except OSError:
        pass
    teks = "Storages.setXP3ArchiveExtractionFilter(function(h,o,b,l){" + isi + "});"
    tujuan = os.path.join(pr.root, "xp3filter.tjs")
    if os.path.exists(tujuan):
        if _baca(tujuan, encoding="utf-8", errors="replace").strip() != teks and \
                os.path.abspath(tujuan) not in {os.path.abspath(x) for x in pr.daftar_dibuat()}:
            print(f"  [Info] Samaran arsip dikenali ({nama}), tetapi xp3filter.tjs milik Anda sudah ada dan tidak diubah.")
            return nama
    else:
        pr.catat_baru(tujuan)
    with open(tujuan, "w", encoding="utf-8", newline="") as fh:
        fh.write(teks)
    print(f"  Samaran arsip XP3 dikenali ({nama}): xp3filter.tjs dibuat di folder game supaya bisa dimainkan di "
          "Kirikiroid2.")
    return nama


def eks_ks_lain():
    """Akhiran skrip KAG selain .ks yang dikenali Asisten untuk game ini."""
    return tuple(SET.get("asisten_ks_ekstensi") or ())


def kiri_sumber(pr):
    """-> {nama_kecil: (nama_relatif, path_sumber_bersih)} untuk semua .ks. Loose asli > patch*.xp3 > xp3 lain.
    Bila sumber dipilih 'asli', patch milik game (mis. terjemahan Inggris) tidak dibaca."""
    dibuat = {os.path.abspath(p) for p in pr.daftar_dibuat()}
    hasil, terenkripsi, dibuka_xor = {}, 0, 0
    f_kunci = os.path.join(pr.kerja, "xp3_kunci.json")
    kunci_xor = baca_json(f_kunci) if os.path.exists(f_kunci) else {}
    f_adler = os.path.join(pr.kerja, "xp3_adler.json")
    adler_xor = baca_json(f_adler) if os.path.exists(f_adler) else {}
    abaikan = set(kiri_patch_luar(pr)) if kiri_baca_pilihan_sumber(pr) == "asli" else set()
    rantai = set(_rantai_patch(pr)[0])
    abaikan |= {f for f in kiri_patch_luar(pr) if f not in rantai}     # sesudah celah nomor: tidak dimuat game
    xp3 = kiri_exe_berisi(pr.root) + sorted((f for f in os.listdir(pr.root) if f.lower().endswith(".xp3")), key=_urut_xp3)
    for f in xp3:
        p = os.path.join(pr.root, f)
        if os.path.abspath(p) in dibuat or f in abaikan:
            continue
        acak = []
        try:
            with open(p, "rb") as fh:
                adl = {}
                for nama, (segs, prot) in xp3_indeks(fh, adl).items():
                    if not nama.lower().endswith((".ks", ".scn") + eks_ks_lain()) or ".." in nama.split("/"):
                        continue
                    if nama in adl:
                        adler_xor.setdefault(nama, adl[nama])
                    # per arsip: dulu satu folder untuk semua arsip, jadi skrip patch yang namanya sama dengan
                    # skrip di data.xp3 tidak pernah dibaca (salinan data.xp3 yang lebih dulu ditulis menutupinya)
                    dst = os.path.join(pr.kerja, "xp3", os.path.splitext(f)[0], *nama.split("/"))
                    if not os.path.exists(dst):
                        isi = xp3_baca(fh, segs)
                        if prot or isi[:2] == b"\xfe\xfe":
                            buka = kiri_coba_buka(isi)
                            if buka is None:
                                terenkripsi += 1
                                acak.append(nama)
                                continue
                            isi, kunci = buka
                            if kunci is not None:
                                kunci_xor[nama] = kunci
                                dibuka_xor += 1
                        elif not nama.lower().endswith(".scn") and _ks_acak(isi):
                            terenkripsi += 1
                            acak.append(nama)
                            continue
                        os.makedirs(os.path.dirname(dst), exist_ok=True)
                        with open(dst, "wb") as g:
                            g.write(isi)
                    hasil[nama.lower()] = (nama, dst)
        except Exception as e:
            catat_gagal(pr, f, p, "skrip dan teks di arsip itu", e)
        if acak:
            catat_tak_terbaca(pr, f, "terkunci", f"{len(acak)} skrip di dalamnya dienkripsi pembuat game (mis. "
                              + ", ".join(sorted(acak)[:3]) + ")", "dialog di skrip itu")
    for r, ds, fs in os.walk(pr.root):
        for f in fs:
            if f.lower().endswith((".ks", ".scn") + eks_ks_lain()):
                full = os.path.join(r, f)
                if os.path.abspath(full) in dibuat:
                    continue
                if not f.lower().endswith(".scn"):
                    with open(full, "rb") as fh:
                        awal = fh.read(65536)
                    if awal[:2] != b"\xfe\xfe" and _ks_acak(awal):
                        catat_tak_terbaca(pr, os.path.relpath(full, pr.root).replace("\\", "/"), "terkunci", "isi skripnya acak seluruhnya: dienkripsi pembuat game", "dialog di skrip itu")
                        continue
                rel = os.path.relpath(full, pr.root).replace("\\", "/")
                hasil[rel.lower()] = (rel, pr.cadangkan(full))
    if kunci_xor:
        simpan_json(f_kunci, kunci_xor)
        simpan_json(f_adler, {n: a for n, a in adler_xor.items() if n in kunci_xor})
        try:
            kiri_pasang_xp3filter(pr)
        except Exception:
            catat_galat_diam()
    if dibuka_xor:
        print(f"  [Info] {dibuka_xor} skrip XP3 tersamar XOR berhasil dibuka; patch.xp3 akan disamarkan dengan kunci yang sama.")
    if terenkripsi:
        print(f"[Peringatan] {terenkripsi} skrip di XP3 terenkripsi khusus dan dilewati; file lain tetap diambil. "
              f"Rinciannya ada di ringkasan file terkunci di bawah.")
    return hasil


def kiri_ekstrak(pr):
    kiri_pilih_sumber(pr, tanya_lagi=not getattr(pr, "_otomatis", False))
    entries, nama_ada = [], {}
    sumber = kiri_sumber(pr)
    kag_siapkan(pr, [src for key, (_r, src) in sumber.items() if not key.endswith(".scn")])
    for key, (rel, src) in sorted(sumber.items()):
        if key.endswith(".scn"):
            try:
                entries += scn_ekstrak_file(rel, _baca(src, "rb"), nama_ada)
            except Exception as e:
                print(f"[SKIP] {rel}: {e}")
            continue
        try:
            baris, _meta, _nl = baca_ks(src)
        except Exception as e:
            print(f"[SKIP] {rel}: {e}")
            continue
        pem = pembicara_per_baris(baris)
        lbl = label_per_baris(baris)
        tag_game = _KAG_GAME["tag"]
        dipakai = set()
        for it in klasifikasi_ks(baris, hash_nama=False, tag_attr=tag_game, kag=True):
            if it[0] == "attr":
                _, i, tag, a, k = it
                nilai = nilai_attr_baris(baris[i], tag, a, k)
                if nilai is not None:
                    entries.append(entri(rel, f"L{i}@{tag}.{a}.{k}", nilai, "atribut"))
                    entries[-1]["grup"] = f"{rel} {lbl[i]}"
            elif it[0] == "teks":
                dipakai |= set(range(it[1], it[2] + 1))
                entries.append(entri(rel, f"L{it[1]}-{it[2]}", "\n".join(baris[it[1]:it[2] + 1]), "dialog"))
                entries[-1]["grup"] = f"{rel} {lbl[it[1]]}"
                p_ = next((pem[j] for j in range(it[1], it[2] + 1) if pem[j]), "")   # 【nama】 bisa di baris ke-2
                if p_:
                    entries[-1]["pembicara"] = p_
        for i, e in kag_isi_ekstrak(rel, baris, dipakai):
            e["grup"] = f"{rel} {lbl[i]}"
            entries.append(e)
    return entries + list(nama_ada.values())


def kiri_gambar_terpasang(pr):
    """Gambar pengganti yang sudah dipasang di folder game -> {jalur di game (relatif root): isi}. Isinya dibaca dari
    berkas yang terpasang (sudah disesuaikan ukuran/formatnya)."""
    sumber = folder_gambar(pr)
    if not os.path.isdir(sumber):
        return {}
    indeks = {}
    for r, ds, fs in os.walk(pr.root):
        ds[:] = [d for d in ds if d not in ("_asli", "_kerja", "__pycache__")]
        for f in fs:
            indeks.setdefault(f.lower(), []).append(os.path.join(r, f))
    out = {}
    for r, _, fs in os.walk(sumber):
        for f in sorted(fs):
            rel = os.path.relpath(os.path.join(r, f), sumber).replace("\\", "/")
            cur = pr.root
            for bagian in rel.split("/"):
                cur = ci(cur, bagian) if cur else None
            if not (cur and os.path.isfile(cur)):
                cand = indeks.get(f.lower(), [])
                cur = cand[0] if len(cand) == 1 else None
            if cur and os.path.isfile(cur):
                rg = os.path.relpath(cur, pr.root).replace("\\", "/")
                out[rg] = _baca(cur, "rb")
                if rg.lower().startswith("data/"):      # game lepas dengan folder data/: nama di arsip tanpa awalan itu
                    out.setdefault(rg[5:], out[rg])
    return out


def kiri_tulis_patch(pr, ks_rel=None):
    """Tulis patch XP3 buatan kita: skrip .ks/.scn terjemahan + gambar pengganti yang terpasang. KiriKiri (dan
    Kirikiroid2) mengambil berkas dari patch lebih dulu daripada data.xp3 maupun berkas lepas, jadi gambar pengganti
    yang hanya ditaruh lepas di folder game bisa tidak pernah dibaca; di dalam patch gambar itu pasti dipakai.
    ks_rel None = daftar skrip dari patch terakhir. -> nama patch, atau None bila tidak ada isi."""
    f_isi = os.path.join(pr.kerja, "kiri_patch_isi.json")
    try:
        isi_lama = baca_json(f_isi) if os.path.exists(f_isi) else {}
    except Exception:
        isi_lama = {}
    if ks_rel is None:
        ks_rel = list(isi_lama.get("ks") or [])
    files = {}
    for rel in ks_rel:
        p_ = os.path.join(pr.root, *rel.split("/"))
        if os.path.isfile(p_):
            files[rel] = _baca(p_, "rb")
    gbr = kiri_gambar_terpasang(pr)
    files.update(gbr)
    if not files:
        return None
    nama_patch = kiri_nama_patch(pr)                  # patch milik game (mis. Inggris) tidak pernah diubah
    patch = os.path.join(pr.root, nama_patch)
    luar = kiri_patch_luar(pr)
    if luar:
        print(f"  [Info] Patch milik game ({', '.join(luar)}) tidak diubah; terjemahan ditulis ke {nama_patch}, "
              "yang dibaca game sesudahnya.")
        if nama_patch != "patch.xp3" and kiri_muat_patch_bernomor(pr) is False:
            print(f"  [Peringatan] Skrip awal game ini tidak tampak memuat {nama_patch}, jadi terjemahan mungkin tidak "
                  "tampil. Bila begitu, pilih sumber teks 'skrip asli' lalu pindahkan patch milik game keluar folder, "
                  "atau pakai file .ks lepas yang juga sudah ditulis.")
    f_kunci = os.path.join(pr.kerja, "xp3_kunci.json")
    kunci = baca_json(f_kunci) if os.path.exists(f_kunci) else {}
    kunci_sama = set(kunci.values())
    isi, adler_tulis = files, {}
    if kunci and len(kunci_sama) == 1:               # filter XOR konstan arsip game juga dipakai saat membaca patch
        k = kunci_sama.pop()
        isi = {n: bytes(x ^ k for x in d) for n, d in files.items()}
    elif kunci and (aturan := kiri_kenali_samaran(kunci, baca_json(os.path.join(pr.kerja, "xp3_adler.json"))
                                                 if os.path.exists(os.path.join(pr.kerja, "xp3_adler.json")) else {})):
        # aturan samaran dikenali (kunci = f(adlr)): semua file patch, termasuk gambar baru, disamarkan dengan kunci
        # dari checksum isinya sendiri, persis seperti cara game (dan xp3filter.tjs) membukanya
        f_k = aturan[2]
        isi = {}
        for n, d in files.items():
            ad = zlib.adler32(d) & 0xFFFFFFFF
            isi[n] = bytes(x ^ f_k(ad) for x in d)
            adler_tulis[n] = ad
    elif kunci:
        # kunci beda tiap file (mis. diturunkan dari checksum adlr file asli): filter game juga membuka patch.xp3,
        # jadi tiap file disamarkan dengan kunci file aslinya dan memakai nilai adlr aslinya. Dulu ditulis polos,
        # sehingga game membuka-samarkan teks polos dan skripnya rusak.
        f_adl = os.path.join(pr.kerja, "xp3_adler.json")
        adl = baca_json(f_adl) if os.path.exists(f_adl) else {}
        isi, polos = {}, []
        for n, d in files.items():
            k = kunci.get(n)
            if k is None:
                isi[n] = d
                polos.append(n)
                continue
            isi[n] = bytes(x ^ k for x in d)
            if n in adl:
                adler_tulis[n] = adl[n]
        if len(adler_tulis) < len(files) - len(polos):
            print("  [Peringatan] Checksum asli sebagian skrip belum tercatat; jalankan Ambil teks sekali lagi lalu Inject "
                  "supaya patch.xp3 disamarkan persis seperti arsip game.")
        if polos:
            print(f"  [Peringatan] {len(polos)} file di patch tanpa kunci samaran yang diketahui (mis. {polos[0]}); "
                  "game bisa salah membacanya.")
    bentrok = xp3_tulis(patch, isi, adler_tulis, akar=True)
    if bentrok:
        print(f"  [Peringatan] {bentrok} file di patch punya nama sama di folder berbeda; hanya yang pertama dibaca game.")
    pr.catat_baru(patch)
    try:
        simpan_json(f_isi, {"ks": ks_rel, "gambar": sorted(gbr), "patch": nama_patch})
    except OSError:
        pass
    print(f"  {nama_patch} dibuat ({len(ks_rel)} skrip" + (f", {len(gbr)} gambar" if gbr else "") +
          "). File .ks lepas juga ditulis di folder game.")
    return nama_patch


# ---- Bungkus baris KAG: KiriKiri memotong baris di huruf mana pun (dibuat untuk teks Jepang), jadi teks Latin
# terpotong di tengah kata ("sela" / "lu"), lalu [r] bawaan terjemahan memaksa baris baru dan menyisakan ruang.
# Terjemahan dibungkus ulang per kata menurut lebar kotak; bila melebihi tinggi kotak, dipecah jadi halaman baru
# dengan tag yang sama seperti yang dipakai game ([p][cm] / [p][er]).
_RE_TAG_KAG = re.compile(r"\[[^\[\]\n]*\]")
_RE_NAMA_KAG = re.compile(r"^【[^】\n]{0,40}】")
_RE_BARIS_TETAP_KAG = re.compile(r"^\s*(?:[@*;]|$)")
_SEMPIT = set("il.,:;!|'`ıjf ")
_AGAK_SEMPIT = set("trI()[]\"-1")
_LEBAR = set("mwMW@%")


def _em_latin(t, tabel=None, n=0.0):
    """Perkiraan lebar teks dalam em pada huruf proporsional (huruf lebar/Jepang = 1 em). tabel: {huruf: em} dari
    font game (kag_tabel_font); huruf yang tidak ada di tabel memakai perkiraan."""
    for c in t:
        w = tabel.get(c) if tabel else None
        if w is None:
            w = _EM_HURUF.get(c)
            if w is None:
                w = _EM_HURUF[c] = _em_huruf(c)
        n += w
    return n


_EM_HURUF = {}


def _em_huruf(c):
    if unicodedata.east_asian_width(c) in "WF":
        return 1.0
    if c in _SEMPIT:
        return 0.3
    if c in _AGAK_SEMPIT:
        return 0.4
    if c in _LEBAR:
        return 0.85
    return 0.62 if c.isupper() or c.isdigit() else 0.53


def _baris_tampil_kag(teks):
    """Isi teks dialog KAG -> daftar baris yang tampil (dipisah [r]); baris berkas yang hanya tag/perintah dibuang."""
    isi = "".join(b for b in teks.split("\n") if not _RE_BARIS_TETAP_KAG.match(_RE_TAG_KAG.sub("", b)))
    isi = _RE_NAMA_KAG.sub("", isi.strip())
    return [_RE_TAG_KAG.sub("", x) for x in re.split(r"\[r\]", isi, flags=re.I)]


# Tag yang mengosongkan kotak / pindah halaman: teks sesudahnya mulai lagi di baris pertama
_RE_HAL_KAG = re.compile(r"((?:\[[ \t]*(?:p|pg|np|pcm|cm|er|ct)(?:\s[^\[\]]*)?\]\s*)+)", re.I)
_RE_KATA_KAG = re.compile(r"(?:\[[^\[\]\n]*\]|[^ ])+")              # kata; tag berspasi ([simbol tx=x]) tidak terbelah
_RE_AKHIR_KALIMAT = re.compile(r"[.!?…。！？♪]['\"”’」』)）]*$")
_RE_AKHIR_ANAK = re.compile(r"[,;:、，—]['\"”’」』)）]*$")


def _halaman_tampil_kag(teks):
    """Seperti _baris_tampil_kag, dipisah per halaman menurut tag halaman di tengah teks -> [[baris, ...], ...]."""
    isi = "".join(b for b in teks.split("\n") if not _RE_BARIS_TETAP_KAG.match(_RE_TAG_KAG.sub("", b)))
    isi = _RE_NAMA_KAG.sub("", isi.strip())
    hal = [[_RE_TAG_KAG.sub("", x) for x in re.split(r"\[r\]", h, flags=re.I)] for h in _RE_HAL_KAG.split(isi)[::2]]
    return [h for h in hal if any(b.strip() for b in h)] or [[""]]


def _ada_huruf_kag(teks):
    """Baris pertamanya tampil sebagai tulisan; '[knight][r]' (makro) tidak: pembungkus biasa sudah membiarkannya sendirian."""
    return bool(_RE_TAG_KAG.sub("", teks.split("\n", 1)[0]).strip())


def kag_ukuran_kotak(entries, tabel=None):
    """Dari dialog asli: (lebar baris dalam em, jumlah baris per halaman) atau None bila contoh kurang."""
    lebar, tinggi, kpl = [], [], kepala_game(entries)
    for e in entries:
        if e.get("kind") != "dialog" or not str(e.get("path", "")).startswith("L"):
            continue
        nama = bool(kepala_dialog(e["original"], kpl)) and _ada_huruf_kag(e["original"])
        for brs in _halaman_tampil_kag(e["original"]):
            if not any(b.strip() for b in brs):
                continue
            tinggi.append(len(brs))
            if nama:                                   # baris nama pendek: bukan acuan lebar kotak
                brs, nama = brs[1:], False
            lebar += [_em_latin(b, tabel) for b in brs[:-1] if b.strip()]      # baris terakhir sering pendek
    if len(lebar) < 20 or len(tinggi) < 20:
        return None
    lebar.sort()
    tinggi.sort()
    return lebar[int(len(lebar) * 0.9)], max(2, tinggi[min(len(tinggi) - 1, int(len(tinggi) * 0.98))])


def kag_pemisah_halaman(sumber):
    """Tag yang dipakai game untuk pindah halaman di tengah teks: '[p][cm]' atau '[p][er]', atau None."""
    hit = Counter()
    for key, (_rel, src) in list(sumber.items())[:40]:
        if not key.endswith(".ks"):
            continue
        try:
            t = "\n".join(baca_ks(src)[0]).lower()
        except Exception:
            continue
        hit["[p][cm]"] += len(re.findall(r"\[p\]\s*\[cm\]", t))
        hit["[p][er]"] += len(re.findall(r"\[p\]\s*\[er\]", t))
    return hit.most_common(1)[0][0] if hit and hit.most_common(1)[0][1] else None


def kag_pisah_bawaan(engine="KIRIKIRI"):
    """Pemisah halaman bila skrip game tidak memakai [p][cm]/[p][er] di tengah teks. Dulu None: terjemahan yang lebih
    panjang dari kotak ditumpuk di satu halaman dan baris bawahnya meluber keluar kotak (tidak terbaca). [p][er] adalah
    tag bawaan KAG (tunggu klik, kosongkan lapisan pesan) jadi berlaku di semua game KAG; TyranoScript: [p] (tunggu
    klik lalu halaman baru). Setelan kag_pisah_bawaan '' = tidak dipecah (semua engine)."""
    v = SET.get("kag_pisah_bawaan", "[p][er]")
    if v not in ("[p][er]", "[p][cm]"):
        return None
    return KOTAK_PECAH_KAG.get(engine, v) if engine != "KIRIKIRI" else v


_RE_POSISI_KAG = re.compile(r"\[position\b([^\]]*)\]|^@position\b(.*)$", re.I | re.M)
_RE_ATR_KAG = re.compile(r"(\w+)\s*=\s*[\"']?([^\"'\s\]]+)")


def _teks_mentah_kag(raw):
    raw = kiri_buka_teks(raw)
    enc, bom = deteksi_enc(raw)
    return raw[len(bom):].decode(enc, errors="replace")


def _hitung_tjs(expr, nilai):
    """Ekspresi angka sederhana di Config.tjs ('640 - 32', 'scWidth - 32') -> int atau None."""
    import ast, operator as op
    ops = {ast.Add: op.add, ast.Sub: op.sub, ast.Mult: op.mul, ast.FloorDiv: op.floordiv, ast.Div: op.truediv}

    def ev(n):
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)):
            return n.value
        if isinstance(n, ast.Name) and n.id in nilai:
            return nilai[n.id]
        if isinstance(n, ast.BinOp) and type(n.op) in ops:
            return ops[type(n.op)](ev(n.left), ev(n.right))
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.USub):
            return -ev(n.operand)
        raise ValueError(expr)
    try:
        return int(ev(ast.parse(expr.strip(), mode="eval").body))
    except Exception:
        return None


def _lebar_gambar(data):
    """Lebar gambar PNG / BMP / TLG5 / TLG6 (juga TLG0 pembungkus) dari kepalanya, atau None."""
    if data[:8] == b"\x89PNG\r\n\x1a\n" and len(data) >= 24:
        return struct.unpack(">I", data[16:20])[0]
    if data[:2] == b"BM" and len(data) >= 22:
        return abs(struct.unpack("<i", data[18:22])[0])
    if data[:11] == b"TLG0.0\x00sds\x1a":
        data = data[15:]
    if data[:11] == b"TLG5.0\x00raw\x1a" and len(data) >= 16:
        return struct.unpack("<I", data[12:16])[0]
    if data[:11] == b"TLG6.0\x00raw\x1a" and len(data) >= 19:
        return struct.unpack("<I", data[15:19])[0]
    return None


def _berkas_kag(pr, cocok):
    """Berkas game (lepas, lalu di arsip .xp3 yang tidak terkunci; yang dimuat belakangan menang) yang namanya
    dipilih cocok(nama_kecil) -> {nama_kecil: pembaca}."""
    out = {}
    for r, ds, fs in os.walk(pr.root):
        ds[:] = [x for x in ds if not x.startswith(("_", "."))]
        for f in fs:
            if cocok(f.lower()):
                out.setdefault(f.lower(), lambda p=os.path.join(r, f): _baca(p, "rb"))
    try:
        xp3 = sorted((f for f in os.listdir(pr.root) if f.lower().endswith(".xp3")), key=_urut_xp3)
    except OSError:
        xp3 = []
    dibuat = {os.path.abspath(p) for p in pr.daftar_dibuat()} if hasattr(pr, "daftar_dibuat") else set()
    for f in xp3:
        p = os.path.join(pr.root, f)
        if os.path.abspath(p) in dibuat:
            continue
        try:
            with open(p, "rb") as fh:
                for nama, (segs, prot) in xp3_indeks(fh).items():
                    n = nama.lower().split("/")[-1]
                    if cocok(n) and not prot:
                        def baca(p=p, segs=segs):
                            with open(p, "rb") as g:
                                return xp3_baca(g, segs)
                        out[n] = baca
        except Exception:
            continue
    return out


def kag_kotak_game(pr):
    """Lebar isi kotak pesan dibaca dari game, seperti pembaca kotak RPG Maker: Config.tjs (ml/mw, marginL/marginR,
    frameGraphic, defaultFontSize) lalu [position layer=message0 width=/frame= marginl= marginr=] di skrip .ks, dan
    ukuran huruf [deffont size=]. -> {"calon": [(lebar_em, sumber)], "huruf": px} atau {"calon": [], "alasan": ...}."""
    ks = []
    d = os.path.join(pr.kerja, "xp3")
    for r, ds, fs in os.walk(pr.root):
        ds[:] = [x for x in ds if not x.startswith(("_", "."))]
        ks += [os.path.join(r, f) for f in fs if f.lower().endswith(".ks")]
    for r, _, fs in os.walk(d) if os.path.isdir(d) else ():
        ks += [os.path.join(r, f) for f in fs if f.lower().endswith(".ks")]
    cfg, nilai = {}, {}
    for n, baca in _berkas_kag(pr, lambda n: n == "config.tjs").items():
        try:
            t = _teks_mentah_kag(baca())
        except Exception:
            continue
        for m in re.finditer(r"^\s*;\s*(\w+)\s*=\s*([^;\n]+);", t, re.M):
            cfg.setdefault(m.group(1), m.group(2).strip())
    for k in ("scWidth", "scHeight", "ml", "mw", "marginL", "marginR", "defaultFontSize"):
        if k in cfg:
            v = _hitung_tjs(cfg[k], nilai)
            if v is not None:
                nilai[k] = v
    gambar = {}

    def lebar_frame(nama):
        nama = nama.strip("\"'").lower()
        if not nama:
            return None
        if not gambar:
            gambar.update(_berkas_kag(pr, lambda n: n.endswith((".png", ".tlg", ".bmp"))))
        for ek in ("", ".png", ".tlg", ".bmp"):
            if nama + ek in gambar:
                try:
                    return _lebar_gambar(gambar[nama + ek]()[:64])
                except Exception:
                    return None
        return None
    posisi, ukuran = [], None
    for p in ks[:600]:
        try:
            t = _teks_mentah_kag(_baca(p, "rb"))
        except Exception:
            continue
        for m in _RE_POSISI_KAG.finditer(t):
            a = {k.lower(): v for k, v in _RE_ATR_KAG.findall(m.group(1) or m.group(2) or "")}
            if a.get("layer", "message0").lower() in ("message0", "message") and ("width" in a or "frame" in a):
                posisi.append((a, os.path.basename(p)))
        m = re.search(r"\[deffont\b[^\]]*\bsize\s*=\s*[\"']?(\d+)", t, re.I)
        if m and not ukuran:
            ukuran = int(m.group(1))
    ukuran = ukuran or nilai.get("defaultFontSize") or 24          # 24 = bawaan KAG3
    ml_, mr_ = nilai.get("marginL", 8), nilai.get("marginR", 8)
    calon = []
    if "mw" in nilai:
        calon.append((nilai["mw"] - ml_ - mr_, "Config.tjs (mw, marginL/marginR)"))
    elif cfg.get("frameGraphic"):
        w = lebar_frame(cfg["frameGraphic"])
        if w:
            calon.append((w - ml_ - mr_, "Config.tjs (gambar frameGraphic)"))
    for a, f in posisi:
        try:
            w = int(float(a["width"])) if "width" in a else lebar_frame(a.get("frame", ""))
            if w:
                calon.append((w - int(float(a.get("marginl", ml_) or 0)) - int(float(a.get("marginr", mr_) or 0)),
                              f"[position] di {f}"))
        except ValueError:
            pass
    calon = [(round(w / float(ukuran), 2), s_) for w, s_ in calon if w > ukuran * 8]
    if not calon:
        return {"calon": [], "huruf": ukuran,
                "alasan": "pengaturan kotak pesan tidak ditemukan di Config.tjs maupun [position] skrip"}
    return {"calon": calon, "huruf": ukuran}


def kag_kotak_skrip(pr):
    """Lebar kotak (em) terkecil dari kag_kotak_game, atau None (dipakai uji lama)."""
    c = kag_kotak_game(pr)["calon"]
    return min(w for w, _ in c) if c else None


def _kag_ukuran(pr, entries, tabel):
    """Ukuran kotak. KiriKiri: lebar dibaca dari game (Config.tjs / [position], kag_kotak_game) bila masuk akal
    dibanding baris asli (0,75 sampai 2,2 kali); bila tidak ada atau tidak masuk akal, ditebak dari baris asli.
    Tinggi (baris per halaman) dari dialog asli. TyranoScript yang dialognya tidak memakai [r]: dari [position].
    -> (lebar_em, baris, sumber, keterangan) atau None."""
    uk = kag_ukuran_kotak(entries, tabel)
    if uk:
        uk = (uk[0], uk[1], "baris asli game", "")
    if uk and pr is not None and getattr(pr, "engine", "") == "KIRIKIRI" and getattr(pr, "root", None):
        try:
            g = kag_kotak_game(pr)
        except Exception:
            catat_galat_diam()
            g = {"calon": [], "alasan": "gagal membaca pengaturan kotak (lihat galat_diam.log)"}
        sah = [(w, s_) for w, s_ in g["calon"] if uk[0] * 0.75 <= w <= uk[0] * 2.2]
        if sah:
            w, s_ = min(sah)
            uk = (w, uk[1], s_, "")
        elif g["calon"]:
            w, s_ = min(g["calon"])
            uk = (uk[0], uk[1], "baris asli game", f"lebar dari {s_} ({w} em) ditolak: tidak masuk akal dibanding "
                                                    f"baris asli ({round(uk[0], 1)} em)")
        else:
            uk = (uk[0], uk[1], "baris asli game", g.get("alasan", ""))
    if not uk and pr is not None and getattr(pr, "engine", "") == "TYRANO" and getattr(pr, "root", None):
        try:
            uk = tyrano_ukuran_skrip(pr)
        except Exception:
            catat_galat_diam()
            uk = None
    return uk


def _kag_baris(kata, em, spasi, lebar):
    """Kata -> baris yang muat (kata tidak pernah dipotong). em: lebar tiap kata."""
    baris, cur, n = [], [], 0.0
    for k, w in zip(kata, em):
        if cur and n + spasi + w > lebar:
            baris.append(" ".join(cur))
            cur, n = [k], w
        else:
            n = n + spasi + w if cur else w
            cur.append(k)
    if cur:
        baris.append(" ".join(cur))
    return baris


def _kag_halaman(kata, lebar, maks, longgar, tabel):
    """Kata -> [[baris, ...] per halaman]. Kelebihan sedikit ditampung dengan baris yang sedikit lebih lebar (selebar
    baris asli game); selebihnya dibagi ke halaman yang seimbang, dipotong di akhir kalimat atau koma bila ada, supaya
    halaman baru tidak hanya berisi satu-dua kata sisa."""
    em, spasi = [_em_latin(_RE_TAG_KAG.sub("", k), tabel) for k in kata], _em_latin(" ", tabel)
    baris = _kag_baris(kata, em, spasi, lebar)
    if not maks or len(baris) <= maks:
        return [baris]
    if longgar > 1:
        b2 = _kag_baris(kata, em, spasi, lebar * longgar)
        if len(b2) <= maks:
            return [b2]
    out = []
    while len(baris) > maks:
        n = -(-len(baris) // maks)
        penuh = sum(len(_RE_KATA_KAG.findall(b)) for b in baris[:maks])
        pilih, biaya = penuh, None
        for c in range(1, penuh + 1):
            if len(_kag_baris(kata[c:], em[c:], spasi, lebar)) > (n - 1) * maks:
                continue
            k = _RE_TAG_KAG.sub("", kata[c - 1])
            b = abs(c / len(kata) - 1 / n) - (0.3 if _RE_AKHIR_KALIMAT.search(k) else 0.12 if _RE_AKHIR_ANAK.search(k) else 0)
            if biaya is None or b < biaya:
                pilih, biaya = c, b
        out.append(_kag_baris(kata[:pilih], em[:pilih], spasi, lebar))
        kata, em = kata[pilih:], em[pilih:]
        baris = _kag_baris(kata, em, spasi, lebar)
    return out + [baris]


def _kag_patah_janggal(baris, lebar, tabel):
    """Pindah baris dari AI yang memutus kalimat padahal barisnya masih sangat longgar ('kali' / 'dua atau tiga ...')."""
    for a, b in zip(baris, baris[1:]):
        a, b = a.strip(), b.strip()
        if a and b and b[0].islower() and not _RE_AKHIR_KALIMAT.search(a) and not _RE_AKHIR_ANAK.search(a) \
                and _em_latin(a + " " + b.split(" ")[0], tabel) < lebar * 0.6:
            return True
    return False


def _kag_bungkus_bernama(tl, lebar_em, maks_baris, pisah, tabel, longgar):
    """Nama pembicara di baris pertama ('Mashiro[r]') tetap sendirian; hanya kalimatnya yang dibungkus. Halaman tambahan
    diawali nama yang sama."""
    b1, isi = tl.split("\n", 1)
    nama = re.sub(r"\s*\[r\]\s*$", "", b1, flags=re.I).rstrip()
    baru = kag_bungkus_teks(isi, lebar_em, max(1, maks_baris - 1) if maks_baris else 0, pisah + "\x02" if pisah else pisah, tabel, longgar)
    if baru == isi and re.search(r"\[r\]\s*$", b1, re.I):
        return tl
    return nama + "[r]\n" + baru.replace("\x02\n", "\n" + nama + "[r]\n").replace("\x02", "")


def kag_bungkus_teks(tl, lebar_em, maks_baris=0, pisah=None, tabel=None, longgar=1, kepala=False):
    """Bungkus ulang terjemahan dialog KAG per kata. Baris yang hanya perintah (@..., *label, ;komentar, tag saja) di
    awal/akhir tetap; perintah di tengah teks tetap di barisnya sendiri di antara kata yang sama (label di tengah: tidak
    diubah). Tag halaman yang sudah ada di tengah teks
    ([p][er], [cm], ...) tetap di tempatnya dan teks sesudahnya dibungkus mulai baris pertama lagi. -> teks baru."""
    if kepala:
        return _kag_bungkus_bernama(tl, lebar_em, maks_baris, pisah, tabel, longgar)
    brs = tl.split("\n")
    tetap = [bool(_RE_BARIS_TETAP_KAG.match(_RE_TAG_KAG.sub("", b))) for b in brs]
    isi_i = [i for i, t in enumerate(tetap) if not t]
    if not isi_i:
        return tl
    tengah = [i for i in range(isi_i[0], isi_i[-1] + 1) if tetap[i]]
    if tengah:
        # perintah di tengah pesan (@se, [voice ...], ;komentar): dulu pesan seperti ini tidak dibungkus sama sekali,
        # jadi pindah baris dari AI ("Kopi" sendirian di baris pertama) tetap terbawa. Perintah ditempel ke kata
        # sebelumnya sebagai penanda tak berlebar, lalu dikembalikan ke barisnya sendiri sesudah dibungkus.
        if any(not brs[i].strip() or brs[i].lstrip().startswith("*") for i in tengah):
            return tl
        cmd, gabung = [], []
        for i, x in enumerate(brs):
            if i in tengah:
                gabung[-1] = gabung[-1].rstrip() + f"[\x01{len(cmd)}]"
                cmd.append(x)
            else:
                gabung.append(x)
        hasil = kag_bungkus_teks("\n".join(gabung), lebar_em, maks_baris, pisah, tabel, longgar)
        if "\x01" not in hasil or hasil == "\n".join(gabung):
            return tl
        hasil = re.sub(r"( ?)\[\x01(\d+)\]((?:\[[^\[\]\n\x01]*\])*)( ?)\n?",
                       lambda m: m.group(3) + (" " if m.group(1) or m.group(4) else "") + "\n" + cmd[int(m.group(2))]
                       + "\n", hasil)
        return hasil.rstrip("\n") if not tl.endswith("\n") else hasil
    kepala, ekor = brs[:isi_i[0]], brs[isi_i[-1] + 1:]
    isi = " ".join(brs[i].strip() for i in isi_i)
    if "[" in isi:
        isi = re.sub(r"\s*\[r\]\s*", " ", isi, flags=re.I)
    isi = isi.strip()
    m = _RE_NAMA_KAG.match(isi)
    nama = m.group(0) if m else ""
    isi = isi[len(nama):]
    if not isi.strip():
        return tl
    if all((not maks_baris or len(h) <= maks_baris) and all(_em_latin(b, tabel) <= lebar_em for b in h)
           and not _kag_patah_janggal(h, lebar_em, tabel) for h in _halaman_tampil_kag(tl)):
        return tl                                        # sudah muat apa adanya: pindah baris bawaan dibiarkan
    # baris baru di berkas tidak boleh diawali * ; @ (label, komentar, perintah KAG): "*menghela napas*" tetap sebaris
    sambung = lambda a, b: a + ("" if b[:1] in ("*", ";", "@") else "\n") + b
    bagian, jadi = _RE_HAL_KAG.split(isi), ""
    for n in range(0, len(bagian), 2):
        kata = _RE_KATA_KAG.findall(bagian[n])
        if kata:
            hal = _kag_halaman(kata, lebar_em, maks_baris if pisah else 0, longgar, tabel)
            teks = ""
            for i, h in enumerate(hal):
                for k, b in enumerate(h):
                    teks = b if not (i or k) else sambung(teks + ("[r]" if k else pisah), b)
            jadi = sambung(jadi, teks) if _RE_TAG_KAG.sub("", jadi).strip() else jadi + teks
        if n + 1 < len(bagian):
            jadi += bagian[n + 1].strip()
    return "\n".join(kepala + [nama + jadi] + ekor)


KAG_HURUF_UKUR = "".join(chr(i) for i in range(32, 127)) + "…“”‘’–—·éèêàáâíóôúüñçÉÀ"
_EKOR_FONT = (".ttf", ".otf", ".ttc")


def _font_sah(b):
    return b[:4] in (b"\x00\x01\x00\x00", b"OTTO", b"ttcf", b"true")


def _ukur_font(data):
    """Isi file font -> {huruf: lebar em} untuk huruf Latin & tanda baca umum, atau None."""
    try:
        from PIL import ImageFont
        f = ImageFont.truetype(io.BytesIO(data), 100)
        t = {c: round(f.getlength(c) / 100.0, 3) for c in KAG_HURUF_UKUR}
    except Exception:
        return None
    return t if t.get("M", 0) > 0.2 and t.get("i", 0) > 0 else None


def _face_kag(pr):
    """Nama font yang dipakai skrip ([font face=..], [deffont face=..]) -> Counter."""
    hit = Counter()
    d = os.path.join(pr.kerja, "xp3")
    for r, _, fs in os.walk(d) if os.path.isdir(d) else ():
        for f in fs[:400]:
            if f.lower().endswith(".ks"):
                try:
                    t = _baca(os.path.join(r, f), encoding="utf-8", errors="replace")
                except OSError:
                    continue
                for m in re.finditer(r"\[(?:def)?font\b[^\]]*?\bface\s*=\s*\"?([^\"\]\s]+)", t, re.I):
                    hit[m.group(1).lower()] += 1
    return hit


def kag_tabel_font(pr):
    """Lebar huruf dari font yang dibawa game (TTF/OTF/TTC lepas atau di .xp3) -> {"nama", "tabel"} atau None.
    Font sistem (mis. MS P明朝 di PC, font bawaan pemutar di HP) tidak bisa dibaca: dipakai perkiraan. Hasil disimpan
    di kag_font.json dan dihitung ulang bila daftar/ukuran arsip berubah."""
    try:
        xp3 = sorted(f for f in os.listdir(pr.root) if f.lower().endswith(".xp3"))
    except OSError:
        return None
    sidik = [[f, os.path.getsize(os.path.join(pr.root, f))] for f in xp3]
    f_cache = os.path.join(pr.kerja, "kag_font.json")
    try:
        c = baca_json(f_cache) if os.path.exists(f_cache) else None
        if c and c.get("sidik") == sidik:
            return c.get("hasil")
    except Exception:
        pass
    calon = []                                       # (nama, ukuran, pembaca)
    for r, ds, fs in os.walk(pr.root):
        ds[:] = [x for x in ds if not x.startswith(("_", "."))]
        for f in fs:
            if f.lower().endswith(_EKOR_FONT):
                p = os.path.join(r, f)
                calon.append((f, os.path.getsize(p), lambda p=p: open(p, "rb").read()))
    for f in xp3:
        p = os.path.join(pr.root, f)
        try:
            with open(p, "rb") as fh:
                for nama, (segs, prot) in xp3_indeks(fh).items():
                    if nama.lower().endswith(_EKOR_FONT) and not prot:
                        def baca(p=p, segs=segs):
                            with open(p, "rb") as g:
                                return xp3_baca(g, segs)
                        calon.append((nama.split("/")[-1], sum(x[3] for x in segs), baca))
        except Exception:
            continue
    hasil = None
    if calon:
        face = _face_kag(pr)
        def nilai(x):
            n = os.path.splitext(x[0])[0].lower()
            return (sum(k for f, k in face.items() if f in n or n in f), x[1])
        for nama, _, baca in sorted(calon, key=nilai, reverse=True)[:4]:
            try:
                data = baca()
            except Exception:
                continue
            t = _ukur_font(data) if _font_sah(data) else None
            if t:
                hasil = {"nama": nama, "tabel": t}
                break
    try:
        simpan_json(f_cache, {"sidik": sidik, "hasil": hasil})
    except Exception:
        pass
    return hasil


def kag_longgar(tabel):
    """Pelebaran baris yang boleh dipakai supaya sisa satu-dua kata tidak pindah halaman: paling jauh selebar baris asli
    game. Lebar yang ditetapkan pengguna (mode bungkus 'tetap') tidak dilampaui."""
    return 1 if SET.get("mode_bungkus") == "tetap" else 1.05 if tabel else 1.1


def kag_info_pratinjau(pr, entries):
    """Ukuran kotak dialog KAG untuk 🖼 Pratinjau dialog di editor: angka yang sama dengan kag_bungkus saat Inject.
    Pemisah halaman dibaca dari Inject terakhir (kag_kotak.json) atau dari teks asli; tidak membuka arsip .xp3."""
    mode = SET.get("mode_bungkus", "otomatis")
    if mode == "mati":
        return {"gaya": "kag", "lebar_em": 0, "baris": 0, "pisah": None, "mati": True}
    fnt = kag_tabel_font(pr) if getattr(pr, "root", None) else None
    tabel = fnt["tabel"] if fnt else None
    uk = _kag_ukuran(pr, entries, tabel)
    if mode == "tetap" and int(SET.get("lebar_bungkus", 0) or 0) > 0:
        uk = (int(SET["lebar_bungkus"]) * 0.5, uk[1] if uk else 0)
    pisah = None
    try:
        f = os.path.join(pr.kerja, "kag_kotak.json")
        if os.path.exists(f):
            pisah = (baca_json(f) or {}).get("pisah")
    except Exception:
        pisah = None
    if not pisah:
        hit = Counter()
        for e in entries[:4000]:
            t = str(e.get("original", "")).lower()
            hit["[p][cm]"] += len(re.findall(r"\[p\]\s*\[cm\]", t))
            hit["[p][er]"] += len(re.findall(r"\[p\]\s*\[er\]", t))
        pisah = hit.most_common(1)[0][0] if hit and hit.most_common(1)[0][1] else None
    pisah = pisah or kag_pisah_bawaan(getattr(pr, "engine", "KIRIKIRI"))
    tambah = {"font": fnt["nama"], "tabel": tabel} if fnt else {}
    if not uk:
        return {"gaya": "kag", "lebar_em": 0, "baris": 0, "pisah": pisah, **tambah}
    return {"gaya": "kag", "lebar_em": round(uk[0] * (0.95 if tabel else 0.9), 2), "baris": uk[1], "pisah": pisah,
            "longgar": kag_longgar(tabel), **tambah, **({"sumber_lebar": uk[2]} if len(uk) > 2 and uk[2] != "baris asli game" else {})}


def kag_bungkus(entries, sumber, pr=None):
    """-> (entries, info). Salinan entri dialog .ks yang terjemahannya dibungkus ulang; data terjemahan tidak diubah."""
    if SET.get("mode_bungkus", "otomatis") == "mati":
        return entries, None
    fnt = None
    if pr is not None and getattr(pr, "root", None):
        try:
            fnt = kag_tabel_font(pr)
        except Exception:
            catat_galat_diam()
    tabel = fnt["tabel"] if fnt else None
    uk = _kag_ukuran(pr, entries, tabel)
    if SET.get("mode_bungkus") == "tetap" and int(SET.get("lebar_bungkus", 0) or 0) > 0:
        uk = (int(SET["lebar_bungkus"]) * 0.5, uk[1] if uk else 0)       # lebar_bungkus dalam kolom (huruf lebar = 2)
    if not uk:
        return entries, None
    lebar_em = uk[0] * (0.95 if tabel else 0.9)        # cadangan: huruf tebal; lebih kecil bila lebar huruf diukur
    engine = getattr(pr, "engine", "KIRIKIRI") if pr is not None else "KIRIKIRI"
    pisah = (kag_pemisah_halaman(sumber) if engine == "KIRIKIRI" else None) or kag_pisah_bawaan(engine)
    longgar = kag_longgar(tabel)
    out, n, n_hal = [], 0, 0
    for e in entries:
        tl = e.get("translation") or ""
        if e.get("kind") == "dialog" and str(e.get("path", "")).startswith("L") and str(e.get("file", "")).lower().endswith(".ks") \
                and tl.strip() and tl != e["original"]:
            kpl = bool(pisah_kepala(e["original"], tl)[0]) and _ada_huruf_kag(tl)
            bk = kag_bungkus_teks(tl, lebar_em, uk[1], pisah, tabel, longgar, kpl)
            if bk != tl:
                n += 1
                if pisah and bk.count(pisah) > tl.count(pisah):
                    n_hal += 1
            # dibungkus di terjemahan_valid SESUDAH diperiksa (tag selain [r] tetap harus sama dengan aslinya)
            e = dict(e, _kag_bungkus=(lebar_em, uk[1], pisah, tabel, longgar, kpl))
        out.append(e)
    return out, {"lebar_em": round(lebar_em, 1), "baris": uk[1], "pisah": pisah, "dibungkus": n, "dipecah": n_hal,
                 "font": fnt["nama"] if fnt else None,
                 "sumber_lebar": uk[2] if len(uk) > 2 else "pengaturan Lebar bungkus", "ket_lebar": uk[3] if len(uk) > 3 else ""}


def kiri_inject(pr, entries, lap):
    sumber = kiri_sumber(pr)
    kag_siapkan(pr, [src for key, (_r, src) in sumber.items() if not key.endswith(".scn")])
    try:
        entries, info = kag_bungkus(entries, sumber, pr)
        if info:                                    # untuk 🖼 Pratinjau dialog di editor (pemisah halaman game)
            try:
                tulis_atomik(os.path.join(pr.kerja, "kag_kotak.json"), json.dumps(info).encode("utf-8"))
            except OSError:
                pass
        if info and info["dibungkus"]:
            print(f"  Baris dialog dibungkus per kata: {info['dibungkus']} pesan (lebar kotak ±{info['lebar_em']} huruf "
                  f"lebar dari {info.get('sumber_lebar')}, {info['baris']} baris per halaman" +
                  (f", lebar huruf dari font {info['font']}" if info.get("font") else "") +
                  (f", kelebihan dipecah dengan {info['pisah']}" if info["pisah"] else "") + ").")
        if info and info.get("ket_lebar"):
            print(f"  [Info] Lebar kotak: {info['ket_lebar']}. Kirim catatan masalah bila baris dialog di game tampak "
                  f"terlalu pendek atau terlalu panjang.")
    except Exception:
        catat_galat_diam()
    per_file, tl_nama = {}, {}
    for e in entries:
        if e.get("kind") == "nama" and e["path"].startswith("nama:"):
            tl = terjemahan_valid(e, KODE_TYRANO, lap)
            if tl is not None:
                tl_nama[e["original"]] = tl.replace("\n", " ").strip()
                lap.dipakai += 1
            continue
        per_file.setdefault(e["file"], []).append(e)
    if tl_nama:                                    # .scn tanpa entri teks tetap perlu nama tokoh diterjemahkan
        for key, (rel, _src) in sumber.items():
            if key.endswith(".scn"):
                per_file.setdefault(rel, [])
    ditulis = {}
    for rel, daftar in per_file.items():
        if rel.lower() not in sumber:
            continue
        _nama, src = sumber[rel.lower()]
        if rel.lower().endswith(".scn"):
            try:
                data = scn_inject_file(_baca(src, "rb"), {e["path"]: e for e in daftar}, tl_nama, lap, KODE_TYRANO)
            except Exception as e:
                print(f"[SKIP] {rel}: {e}")
                continue
            if data is None:
                continue
            tujuan = os.path.join(pr.root, *rel.split("/"))
            baru = not os.path.exists(tujuan)
            tulis_atomik(tujuan, data)
            if baru:
                pr.catat_baru(tujuan)
            ditulis[rel] = data
            continue
        baris, meta, nl = baca_ks(src)
        hasil = ks_terapkan(baris, daftar, lap)
        if hasil == baris:
            continue
        tujuan = os.path.join(pr.root, *rel.split("/"))
        baru = not os.path.exists(tujuan)
        os.makedirs(os.path.dirname(tujuan), exist_ok=True)
        tulis_ks(tujuan, hasil, kiri_enc_tulis(meta, baris, hasil), nl)
        if baru:
            pr.catat_baru(tujuan)
        ditulis[rel] = _baca(tujuan, "rb")
    if ditulis and SET["buat_patch_xp3"]:
        kiri_tulis_patch(pr, list(ditulis))
    return len(ditulis)


