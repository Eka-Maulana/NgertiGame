# Bagian dari penerjemah.py (rpgm_2000_2003). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
# ---------------------------------------------------------- RPG Maker 2000/2003 (format LCF: RPG_RT.ldb, MapXXXX.lmu)
# Struktur LCF: chunk = BER(id) BER(panjang) isi; struct diakhiri id 0 (kecuali Database di tingkat atas);
# array = BER(jumlah) lalu tiap elemen BER(id) + struct. Daftar perintah event: code, indent, string, parameter,
# diakhiri 4 byte nol, dengan chunk 'ukuran' (byte) di sebelahnya. Hanya cabang yang berisi teks yang diurai;
# selebihnya disalin apa adanya sehingga file hasil identik kecuali bagian yang diterjemahkan.
KODE_RM2K = re.compile(r"\\[CSNVTcsnvt]\[\d+\]|\\[$!.|^><_\\]")
RM2K_STR = "s"
RM2K_SKEMA_LDB = {
    0x0B: ("arr", {0x01: ("s", "nama"), 0x02: ("s", "nama"), 0x43: ("s", "nama")}),              # aktor: nama, gelar, perintah jurus
    0x0C: ("arr", {0x01: ("s", "nama"), 0x02: ("s", "database"), 0x03: ("s", "database"),         # skill
                   0x04: ("s", "database"), 0x07: ("s", "database")}),
    0x0D: ("arr", {0x01: ("s", "nama"), 0x02: ("s", "database")}),                               # item
    0x0E: ("arr", {0x01: ("s", "nama")}),                                                         # musuh
    0x0F: ("arr", {0x0B: ("arr", {0x0C: ("cmd", 0x0B)})}),                                       # pasukan: halaman event
    0x11: ("arr", {0x01: ("s", "nama")}),                                                         # atribut
    0x12: ("arr", {0x01: ("s", "nama"), 0x33: ("s", "database"), 0x34: ("s", "database"),         # status
                   0x35: ("s", "database"), 0x36: ("s", "database"), 0x37: ("s", "database")}),
    0x15: ("struct", "semua_sistem"),                                                             # istilah (Terms)
    0x19: ("arr", {0x16: ("cmd", 0x15)}),                                                         # common event
    0x1D: ("struct", {0x0A: ("arr", {0x01: ("s", "nama")})}),                                    # perintah tempur (2003)
    0x1E: ("arr", {0x01: ("s", "nama")}),                                                         # kelas (2003)
}
RM2K_SKEMA_LMU = {0x51: ("arr", {0x05: ("arr", {0x34: ("cmd", 0x33)})})}                       # event -> halaman -> perintah
RM2K_PESAN, RM2K_PESAN2, RM2K_WAJAH, RM2K_PILIH, RM2K_OPSI, RM2K_OPSI_AKHIR = 10110, 20110, 10130, 10140, 20140, 20141
RM2K_NAMA_CMD = {10610: "nama", 10620: "nama"}       # ganti nama / gelar aktor
RM2K_SYARAT = 12010                                  # cabang bersyarat; jenis 5 butir 1 = "nama tokoh adalah ..."


def _ber(b, p):
    v = 0
    for _ in range(6):
        c = b[p]
        p += 1
        v = (v << 7) | (c & 0x7F)
        if not c & 0x80:
            return v & 0xFFFFFFFF, p
    raise ValueError("BER rusak")


def _ber_tulis(v):
    v &= 0xFFFFFFFF
    out = [v & 0x7F]
    v >>= 7
    while v:
        out.append(0x80 | (v & 0x7F))
        v >>= 7
    return bytes(reversed(out))


def rm2k_struct(b, p, end, tutup=True):
    """-> ({'c': [[id, bytes]], 'tutup': bool}, posisi)"""
    ch = []
    while p < end:
        cid, p = _ber(b, p)
        if cid == 0:
            return {"c": ch, "tutup": True}, p
        n, p = _ber(b, p)
        ch.append([cid, b[p:p + n]])
        p += n
    return {"c": ch, "tutup": False}, p


def rm2k_struct_tulis(s):
    out = bytearray()
    for cid, isi in s["c"]:
        raw = rm2k_tulis_isi(isi)
        out += _ber_tulis(cid) + _ber_tulis(len(raw)) + raw
    if s["tutup"]:
        out += b"\0"
    return bytes(out)


def rm2k_arr(b):
    n, p = _ber(b, 0)
    items = []
    for _ in range(n):
        iid, p = _ber(b, p)
        s, p = rm2k_struct(b, p, len(b))
        items.append([iid, s])
    return {"a": items, "ekor": b[p:]}


def rm2k_cmd(b):
    cmds, p = [], 0
    while p < len(b):
        if b[p] == 0 and b[p:p + 4] == b"\0\0\0\0":
            return {"cmd": cmds, "ekor": b[p:]}
        code, p = _ber(b, p)
        ind, p = _ber(b, p)
        sl, p = _ber(b, p)
        st = b[p:p + sl]
        p += sl
        n, p = _ber(b, p)
        par = []
        for _ in range(n):
            v, p = _ber(b, p)
            par.append(v)
        cmds.append([code, ind, st, par])
    return {"cmd": cmds, "ekor": b""}


def rm2k_tulis_isi(isi):
    if isinstance(isi, (bytes, bytearray)):
        return bytes(isi)
    if "a" in isi:
        return _ber_tulis(len(isi["a"])) + b"".join(_ber_tulis(i) + rm2k_struct_tulis(s) for i, s in isi["a"]) + isi["ekor"]
    if "cmd" in isi:
        return b"".join(_ber_tulis(c) + _ber_tulis(ind) + _ber_tulis(len(st)) + st + _ber_tulis(len(par))
                        + b"".join(_ber_tulis(v) for v in par) for c, ind, st, par in isi["cmd"]) + isi["ekor"]
    return rm2k_struct_tulis(isi)


def rm2k_urai(b, skema, tutup_atas=True):
    """-> (kepala, struct tingkat atas) dengan cabang skema yang sudah diurai."""
    nl, p = _ber(b, 0)
    kepala = b[:p + nl]
    akar, _ = rm2k_struct(b, p + nl, len(b))
    if not tutup_atas:
        akar["tutup"] = False
    _rm2k_turun(akar, skema)
    return kepala, akar


def _rm2k_turun(s, skema):
    for ch in s["c"]:
        sk = skema.get(ch[0]) if isinstance(skema, dict) else None
        if sk is None and skema == "semua_sistem":
            sk = ("s", "sistem")
        if not sk:
            continue
        if sk[0] == "arr":
            ch[1] = rm2k_arr(ch[1])
            for _, el in ch[1]["a"]:
                _rm2k_turun(el, sk[1])
        elif sk[0] == "struct":
            ch[1], _ = rm2k_struct(ch[1], 0, len(ch[1]))
            _rm2k_turun(ch[1], sk[1])
        elif sk[0] == "cmd":
            ch[1] = rm2k_cmd(ch[1])


def rm2k_jelajah(s, skema, jalur=""):
    """Hasilkan (jalur, chunk, jenis_skema, struct_induk) untuk string dan daftar perintah."""
    for ch in s["c"]:
        sk = skema.get(ch[0]) if isinstance(skema, dict) else (("s", "sistem") if skema == "semua_sistem" else None)
        if not sk:
            continue
        j = f"{jalur}/{ch[0]:x}"
        if sk[0] == "s":
            yield j, ch, sk, s
        elif sk[0] == "arr":
            for iid, el in ch[1]["a"]:
                yield from rm2k_jelajah(el, sk[1], f"{j}.{iid}")
        elif sk[0] == "struct":
            yield from rm2k_jelajah(ch[1], sk[1], j)
        elif sk[0] == "cmd":
            yield j, ch, sk, s


def _rm2k_contoh(pr, batas=3000):
    """Teks mentah (bytes) dari database dan beberapa peta, untuk menebak enkoding."""
    out = []
    for rel in rm2k_file(pr)[::-1][:1] + rm2k_file(pr)[:40]:
        try:
            _k, akar = rm2k_buka(pr, rel)
        except (ValueError, IndexError):
            continue
        for _j, ch, sk, _i in rm2k_jelajah(akar, RM2K_SKEMA_LDB if rel.lower().endswith(".ldb") else RM2K_SKEMA_LMU):
            out += [ch[1]] if sk[0] == "s" else [c[2] for c in ch[1]["cmd"] if c[0] in (RM2K_PESAN, RM2K_PESAN2, RM2K_PILIH)]
        if len(out) > batas:
            break
    return [x for x in out if any(b >= 0x80 for b in x)][:batas]


def rm2k_tebak_enc(contoh):
    """Enkoding game RM2K dari contoh teksnya. Tiap calon harus terurai DAN hasilnya wajar (kana, Hangul, Hanzi umum):
    teks Rusia atau Polandia juga sering lolos sebagai huruf Tionghoa bila hanya dilihat dari terurai atau tidaknya."""
    if not contoh:
        return "cp932"

    def urai(enc):
        out = []
        for x in contoh:
            try:
                out.append(x.decode(enc))
            except UnicodeDecodeError:
                pass
        return ("".join(c for c in "".join(out) if ord(c) >= 0x80), len(out) / len(contoh))
    t, lolos = urai("utf-8")
    if lolos >= 0.95:
        return "utf-8"
    for enc, wajar, ambang in (("cp932", r"[\u3041-\u30fe\u3001\u3002\u300c-\u300f\uff01\uff1f\u2026\u4e00-\u9fff]", 0.85), ("cp949", r"[\uac00-\ud7a3]", 0.7)):
        t, lolos = urai(enc)
        if lolos >= 0.9 and t and len(re.findall(wajar, t)) >= ambang * len(t):
            if enc != "cp932" or len(re.findall(r"[\u3041-\u30fe]", t)) >= 0.08 * len(t) or \
                    re.fullmatch(r"[\u3000-\u303f\uff01-\uff5e\u2026\u30fc\u30fb]+", t):         # rilis Inggris/Spanyol yang hanya memakai 「」 dan …
                return enc
    dua = [x[k:k + 2] for x in contoh for k in _pasangan_tinggi(x)]
    if dua and urai("gbk")[1] >= 0.9 and sum(0xB0 <= d[0] <= 0xD7 or 0xA1 <= d[0] <= 0xA3 for d in dua) >= 0.75 * len(dua):
        return "cp936"
    if dua and urai("cp950")[1] >= 0.9 and sum(0xA4 <= d[0] <= 0xC6 or 0xA1 <= d[0] <= 0xA3 for d in dua) >= 0.75 * len(dua):
        return "cp950"
    # satu byte per huruf: Rusia berupa kata utuh dari huruf tinggi; Eropa hanya sisipan di antara huruf ASCII
    runtun = [len(r) for x in contoh for r in re.findall(rb"[\x80-\xff]+", x)]
    if sum(runtun) >= 2.2 * len(runtun):
        t = urai("cp1251")[0]
        if len(re.findall(r"[\u0400-\u045f]", t)) >= 0.8 * len(t):
            return "cp1251"
        t, lolos = urai("cp932")
        return "cp932" if lolos >= 0.5 else "cp1251"
    semua = b"\n".join(contoh)
    if len(re.findall(rb"[A-Za-z][\xb9\xb3\xbf\x9f\x9c]|[\xb9\xb3][A-Za-z]|\xf8[a-z]*\xec|\xec[a-z]*\xf8|[a-z]\x9d", semua)) >= max(2, len(runtun) // 25):
        return "cp1250"
    if len(re.findall(rb"[\xfd\xfe\xf0]", semua)) >= 0.3 * sum(runtun):
        return "cp1254"
    return "cp1252"


def _pasangan_tinggi(x):
    """Awal tiap pasangan dua byte (byte pertama tinggi) di sebuah teks."""
    k = 0
    while k < len(x) - 1:
        if x[k] >= 0x81:
            yield k
            k += 2
        else:
            k += 1


def rm2k_enc(pr):
    if SET.get("asisten_enkoding"):                    # resep Asisten: enkoding yang terbukti untuk game ini
        return SET["asisten_enkoding"]
    if getattr(pr, "_rm2k_enc", None):
        return pr._rm2k_enc
    enc = None
    ini = ci(pr.root, "RPG_RT.ini")
    if ini:
        m = re.search(r"^\s*Encoding\s*=\s*(\d+|[\w-]+)", _baca(ini, encoding="latin-1"), re.M | re.I)
        if m:
            v = m.group(1)
            enc = {"932": "cp932", "936": "cp936", "949": "cp949", "950": "cp950", "1252": "cp1252",
                   "1251": "cp1251", "65001": "utf-8"}.get(v, v)
    if not enc:
        enc = rm2k_tebak_enc(_rm2k_contoh(pr))
    pr._rm2k_enc = enc
    return enc


def rm2k_cek(d, isi):
    low = {f.lower() for f in isi}
    return "rpg_rt.ldb" in low and "rpg_rt.lmt" in low


def rm2k_file(pr):
    out = []
    for f in sorted(os.listdir(pr.root)):
        low = f.lower()
        if low == "rpg_rt.ldb" or re.fullmatch(r"map\d{4}\.lmu", low):
            out.append(f)
    return out


def _rm2k_dek(b, enc):
    return b.decode(enc, "replace").replace("\r\n", "\n")


def _rm2k_enk(t, enc):
    if enc != "utf-8":
        t = teks_sjis_aman(t, enc)
    return t.encode(enc, "replace")


def _rm2k_ada_teks(t):
    return bool(t.strip()) and bool(re.search(r"[^\W\d_]", KODE_RM2K.sub("", t)))


def rm2k_cmd_entri(cmds, enc, pfx):
    """-> [(path, teks, kind, extra)] dari daftar perintah."""
    out, i, n = [], 0, len(cmds)
    while i < n:
        code, ind, st, par = cmds[i]
        if code == RM2K_PESAN:
            baris = [_rm2k_dek(st, enc)]
            j = i + 1
            while j < n and cmds[j][0] == RM2K_PESAN2:
                baris.append(_rm2k_dek(cmds[j][2], enc))
                j += 1
            t = "\n".join(baris)
            if _rm2k_ada_teks(t):
                out.append((f"{pfx}:M{i}-{j - 1}", t, "dialog"))
            i = j
            continue
        if code == RM2K_PILIH:
            for k, o in enumerate(_rm2k_dek(st, enc).split("/")):
                if _rm2k_ada_teks(o):
                    out.append((f"{pfx}:Q{i}.{k}", o, "pilihan"))
        elif code in RM2K_NAMA_CMD:
            t = _rm2k_dek(st, enc)
            if _rm2k_ada_teks(t):
                out.append((f"{pfx}:S{i}", t, RM2K_NAMA_CMD[code]))
        i += 1
    return out


def rm2k_buka(pr, rel):
    src = pr.cadangkan(os.path.join(pr.root, rel))
    b = _baca(src, "rb")
    if rel.lower().endswith(".ldb"):
        return rm2k_urai(b, RM2K_SKEMA_LDB, tutup_atas=False)
    return rm2k_urai(b, RM2K_SKEMA_LMU)


def rm2k_ekstrak(pr):
    enc = rm2k_enc(pr)
    entries = []
    for rel in rm2k_file(pr):
        try:
            _kepala, akar = rm2k_buka(pr, rel)
        except (ValueError, IndexError) as ex:
            lewati_berkas(pr, rel, ex, "teks di peta atau database itu")
            continue
        skema = RM2K_SKEMA_LDB if rel.lower().endswith(".ldb") else RM2K_SKEMA_LMU
        for j, ch, sk, _ in rm2k_jelajah(akar, skema):
            if sk[0] == "s":
                t = _rm2k_dek(ch[1], enc)
                if _rm2k_ada_teks(t):
                    entries.append(entri(rel, j, t, sk[1]))
            else:
                for path, t, kind in rm2k_cmd_entri(ch[1]["cmd"], enc, j):
                    e = entri(rel, path, t, kind)
                    e["grup"] = f"{rel} {j.split('/')[1] if rel.lower().endswith('.lmu') else j}"
                    entries.append(e)
    return entries


def rm2k_lebar(wajah):
    return int(SET.get("rm2k_lebar", 50)) - (12 if wajah else 0)


def rm2k_cmd_baru(cmds, ganti, enc, pfx, lap, tl_nama=None):
    """Bangun ulang daftar perintah dengan terjemahan. ganti: {path: teks}. tl_nama: {nama tokoh asli: terjemahan},
    dipakai supaya syarat "nama tokoh adalah ..." tetap cocok sesudah namanya diterjemahkan."""
    out, i, n, wajah = [], 0, len(cmds), False
    opsi_baru = {}                         # indeks 10140 -> [teks per opsi]
    while i < n:
        code, ind, st, par = cmds[i]
        if code == RM2K_WAJAH:
            wajah = bool(st)
        if code == RM2K_PESAN:
            j = i + 1
            while j < n and cmds[j][0] == RM2K_PESAN2:
                j += 1
            tl = ganti.get(f"{pfx}:M{i}-{j - 1}")
            if tl is None:
                out.extend(cmds[i:j])
            else:
                baris = []
                kpl, isi = pisah_kepala("\n".join(_rm2k_dek(c[2], enc) for c in cmds[i:j]), tl)
                for b in isi.split("\n"):
                    baris.extend(bungkus(b, rm2k_lebar(wajah), satukan=False).split("\n") if b.strip() else [""])
                if kpl:                         # nama di baris pertama diulang di kotak lanjutannya
                    baris = [x for k in range(0, len(baris), 3) for x in [kpl] + baris[k:k + 3]]
                for k, b in enumerate(baris):
                    out.append([RM2K_PESAN if k % 4 == 0 else RM2K_PESAN2, ind, _rm2k_enk(b, enc), list(par) if k % 4 == 0 else []])
            i = j
            continue
        if code == RM2K_PILIH:
            asli = _rm2k_dek(st, enc).split("/")
            baru = [ganti.get(f"{pfx}:Q{i}.{k}", o).replace("/", "／" if enc in ("cp932", "utf-8") else "-") for k, o in enumerate(asli)]
            if baru != asli:
                opsi_baru = {"ind": ind, "teks": baru}
                out.append([code, ind, _rm2k_enk("/".join(baru), enc), par])
                i += 1
                continue
            opsi_baru = {}
        elif code == RM2K_OPSI and opsi_baru and ind == opsi_baru["ind"] and par and par[0] < len(opsi_baru["teks"]):
            out.append([code, ind, _rm2k_enk(opsi_baru["teks"][par[0]], enc), par])
            i += 1
            continue
        elif code == RM2K_OPSI_AKHIR and opsi_baru and ind == opsi_baru["ind"]:
            opsi_baru = {}
        elif code in RM2K_NAMA_CMD and f"{pfx}:S{i}" in ganti:
            out.append([code, ind, _rm2k_enk(ganti[f"{pfx}:S{i}"], enc), par])
            i += 1
            continue
        elif code == RM2K_SYARAT and tl_nama and len(par) > 2 and par[0] == 5 and par[2] == 1 and _rm2k_dek(st, enc) in tl_nama:
            out.append([code, ind, _rm2k_enk(tl_nama[_rm2k_dek(st, enc)], enc), par])
            i += 1
            continue
        out.append(cmds[i])
        i += 1
    return out


def rm2k_inject(pr, entries, lap):
    enc = rm2k_enc(pr)
    per_file, tl_nama = {}, {}
    for e in entries:
        tl = terjemahan_valid(e, KODE_RM2K, lap)
        if tl is not None:
            per_file.setdefault(e["file"], {})[e["path"]] = tl
            lap.dipakai += 1
            if re.search(r"^/b\.\d+/1$|:S\d+$", e["path"]):
                tl_nama[e["original"]] = tl
    n = 0
    for rel in rm2k_file(pr):
        ganti = per_file.get(rel, {})
        if not ganti and not tl_nama:
            continue
        try:
            kepala, akar = rm2k_buka(pr, rel)
        except (ValueError, IndexError):
            continue                                       # sudah dilaporkan saat Ambil teks
        ubah = False
        skema = RM2K_SKEMA_LDB if rel.lower().endswith(".ldb") else RM2K_SKEMA_LMU
        for j, ch, sk, induk in list(rm2k_jelajah(akar, skema)):
            if sk[0] == "s":
                if j in ganti:
                    ch[1], ubah = _rm2k_enk(ganti[j], enc), True
            else:
                lama = ch[1]["cmd"]
                ch[1]["cmd"] = rm2k_cmd_baru(lama, ganti, enc, j, lap, tl_nama)
                if ch[1]["cmd"] == lama:
                    continue
                ubah = True
                raw = rm2k_tulis_isi(ch[1])
                for c2 in induk["c"]:                      # chunk ukuran (byte) daftar perintah
                    if c2[0] == sk[1]:
                        c2[1] = _ber_tulis(len(raw))
        if ubah:
            tulis_atomik(os.path.join(pr.root, rel), kepala + rm2k_struct_tulis(akar))
            n += 1
    return n

