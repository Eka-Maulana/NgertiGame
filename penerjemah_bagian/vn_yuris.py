# Bagian dari penerjemah.py (vn_yuris). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
# ---------------------------------------------------------- Yu-Ris (.ypf berisi ysbin/*.ybn)
# Arsip "YPF\0": u32 versi, u32 jumlah, u32 panjang indeks. Entri: u32 hash nama, u8 panjang nama (dibalik + ditukar
# lewat tabel), nama (di-XOR), u8 jenis, u8 dikompres(zlib), u32 ukuran asli, u32 ukuran simpan, offset (u32/u64),
# [u32 checksum data]. Tabel penukar & lebar ekor entri dicoba otomatis sampai seluruh indeks masuk akal.
# Skrip "YSTB": kepala 0x20 + 4 bagian (perintah, argumen 12 byte, ekspresi, baris) yang di-XOR kunci 4 byte;
# kunci = 4 byte offset argumen pertama (selalu 0). Teks = argumen berisi teks mentah (perintah WORD) dan literal
# string ekspresi (op 'M' "..."). Referensi format: GARbro (MIT) ArcYPF.cs. Kode ditulis sendiri.
KODE_YURIS = re.compile(r"\\[nrt]|＠[A-Za-z0-9]+")
_YPF_TUKAR = [
    [3, 72, 6, 53, 12, 16, 17, 25, 28, 30, 9, 11, 13, 19, 21, 27, 32, 35, 38, 41, 44, 47, 46, 50],
    [12, 16, 17, 25, 28, 30, 9, 11, 13, 19, 21, 27, 32, 35, 38, 41, 44, 47, 46, 50],
    [9, 11, 13, 19, 21, 27, 32, 35, 38, 41, 44, 47, 46, 50],
    [3, 10, 6, 53, 9, 11, 12, 16, 13, 19, 17, 24, 20, 46, 21, 27, 28, 30, 32, 35, 38, 41, 44, 47],
]


def _ypf_tabel(pasangan):
    t = list(range(256))
    for i in range(0, len(pasangan), 2):
        a, b = pasangan[i], pasangan[i + 1]
        t[a], t[b] = b, a
    return t


def _murmur2(d):
    m, h, n = 0x5BD1E995, len(d) & 0xFFFFFFFF, len(d)
    i = 0
    while n - i >= 4:
        k = int.from_bytes(d[i:i + 4], "little")
        k = (k * m) & 0xFFFFFFFF
        k ^= k >> 24
        k = (k * m) & 0xFFFFFFFF
        h = ((h * m) & 0xFFFFFFFF) ^ k
        i += 4
    r = n - i
    if r == 3:
        h ^= d[i + 2] << 16
    if r >= 2:
        h ^= d[i + 1] << 8
    if r >= 1:
        h ^= d[i]
        h = (h * m) & 0xFFFFFFFF
    h ^= h >> 13
    h = (h * m) & 0xFFFFFFFF
    h ^= h >> 15
    return h


def _ypf_cek_fungsi(data, nilai):
    """Fungsi checksum yang dipakai arsip ini (dicocokkan dengan nilai tersimpan)."""
    for fn in (lambda b: zlib.adler32(b) & 0xFFFFFFFF, _murmur2, lambda b: zlib.crc32(b) & 0xFFFFFFFF):
        if fn(data) == nilai:
            return fn
    return None


def ypf_indeks(path, size=None):
    """-> [(nama, offset, ukuran_simpan, ukuran_asli, dikompres, posisi_ekor, lebar_offset, ada_hash)]"""
    size = size or os.path.getsize(path)
    with open(path, "rb") as f:
        kep = f.read(32)
        if kep[:4] != b"YPF\0":
            raise ValueError("bukan YPF")
        ver, n, ilen = struct.unpack_from("<III", kep, 4)
        idx = f.read(min(ilen, size - 32))
    if not 0 < n <= 500000:
        raise ValueError("jumlah entri YPF tidak wajar")
    for tukar in _YPF_TUKAR:
        tb = _ypf_tabel(tukar)
        for ekor in (18, 22, 14, 26):
            out, p, ok, kunci = [], 0, True, None
            for _ in range(n):
                if p + 5 > len(idx):
                    ok = False
                    break
                ln = tb[idx[p + 4] ^ 0xFF]
                q = p + 5 + ln
                if ln < 4 or q + ekor > len(idx):
                    ok = False
                    break
                raw = idx[p + 5:q]
                if kunci is None:
                    kunci = raw[-4] ^ 0x2E                  # nama diakhiri ".ext"
                nm = bytes(b ^ kunci for b in raw)
                if b"\0" in nm or any(b < 0x20 for b in nm):
                    ok = False
                    break
                pk = idx[q + 1]
                usz, psz = struct.unpack_from("<II", idx, q + 2)
                lw = 8 if ekor >= 22 else 4
                off = int.from_bytes(idx[q + 10:q + 10 + lw], "little")
                if pk > 1 or off + psz > size or off < 32:
                    ok = False
                    break
                out.append((nm.decode("cp932", "replace").replace("\\", "/"), off, psz, usz, bool(pk), 32 + q, lw, ekor >= 18))
                p = q + ekor
            if ok and out:
                return out
    raise ValueError("indeks YPF tidak terbaca")


def ystb_urai(d):
    """-> dict bagian (sudah di-XOR balik) atau ValueError."""
    if d[:4] != b"YSTB" or len(d) < 32:
        raise ValueError("bukan YSTB")
    cc, cs, a, es, ls = struct.unpack_from("<5I", d, 8)
    if cs != cc * 4 or a % 12 or a < 12 or 32 + cs + a + es + ls > len(d):
        raise ValueError("kepala YSTB versi ini belum didukung")
    kunci = d[32 + cs + 8:32 + cs + 12]

    def x(b):
        k = (kunci * (len(b) // 4 + 1))[:len(b)]
        return (int.from_bytes(b, "little") ^ int.from_bytes(k, "little")).to_bytes(len(b), "little") if b else b
    p = 32
    sek = []
    for n in (cs, a, es, ls):
        sek.append(x(d[p:p + n]))
        p += n
    return {"kepala": d[:32], "kunci": kunci, "cmd": sek[0], "arg": sek[1], "ex": sek[2], "ln": sek[3],
            "ekor": d[p:], "cc": cc, "x": x}


def _yu_ekspresi(ex, o, e):
    """Pecah [op u8][u16 panjang][isi] tepat menutupi o..e, atau None."""
    out, p = [], o
    while p < e:
        if p + 3 > e:
            return None
        ln = struct.unpack_from("<H", ex, p + 1)[0]
        if p + 3 + ln > e:
            return None
        out.append((p, ex[p], ln))
        p += 3 + ln
    return out


RE_YU_JALUR = re.compile(r"\.[A-Za-z0-9]{2,4}$|[\\/]")


def ystb_titik(s):
    """-> [(pos, panjang_lama, isi_bytes, mentah?)]  mentah = teks WORD; selain itu literal "..." ekspresi."""
    ex, out, ai = s["ex"], {}, 0
    urut = []                                       # string literal berhuruf Latin: nama pembicara dikenali dari urutannya
    narg = len(s["arg"]) // 12
    for i in range(s["cc"]):
        ac = s["cmd"][i * 4 + 1]
        for _ in range(ac):
            if ai >= narg:
                break
            esz, eoff = struct.unpack_from("<II", s["arg"], ai * 12 + 4)
            ai += 1
            o, e = eoff, eoff + esz
            if not esz or e > len(ex):
                continue
            pot = _yu_ekspresi(ex, o, e)
            if pot is None:
                urut.append((None, ex[o:e].decode(enc_vn(), "replace")))
                if any(b >= 0x80 for b in ex[o:e]) or teks_lain_vn(ex[o:e].decode("latin-1")):
                    out[o] = (o, e - o, ex[o:e], True)
                continue
            for p, op, ln in pot:
                isi = ex[p + 3:p + 3 + ln]
                if op == 0x4D and ln >= 2 and isi[:1] == b'"' and isi[-1:] == b'"' and isi.isascii():
                    urut.append(((p, 3 + ln, isi[1:-1]), isi[1:-1].decode("latin-1")))
                if op == 0x4D and ln >= 2 and isi[:1] == b'"' and isi[-1:] == b'"' and \
                        (any(b >= 0x80 for b in isi) or teks_lain_vn(isi[1:-1].decode("latin-1"))):
                    t = isi[1:-1]
                    tt = t.decode(enc_vn(), "replace")
                    if not RE_YU_JALUR.search(tt) and not aset_jp(tt):
                        out[p] = (p, 3 + ln, t, False)
    for k in nama_sebelum_dialog(urut):
        if k:
            out[k[0]] = (*k, False)
    return [out[k] for k in sorted(out)]


def ystb_tulis(s, ganti):
    """ganti {pos: teks_baru}"""
    ex = s["ex"]
    rep = []
    for p, lama, isi, mentah in ystb_titik(s):
        if p not in ganti:
            continue
        b = teks_sjis_aman(ganti[p].replace("\0", "")).encode(enc_vn(), "replace")
        if mentah:
            nb = b
        else:
            b = b'"' + b.replace(b'"', "”".encode(enc_vn(), "replace")) + b'"'
            if len(b) > 0xFFFF:
                continue
            nb = b"M" + struct.pack("<H", len(b)) + b
        rep.append((p, lama, nb))
    if not rep:
        return None
    out, cur = bytearray(), 0
    for p, lama, nb in rep:
        out += ex[cur:p] + nb
        cur = p + lama
    out += ex[cur:]
    arg = bytearray(s["arg"])
    for ai in range(len(arg) // 12):
        esz, eoff = struct.unpack_from("<II", arg, ai * 12 + 4)
        sebelum = sum(len(nb) - lama for p, lama, nb in rep if p + lama <= eoff)
        dalam = sum(len(nb) - lama for p, lama, nb in rep if p >= eoff and p + lama <= eoff + esz)
        struct.pack_into("<II", arg, ai * 12 + 4, esz + dalam, eoff + sebelum)
    kep = bytearray(s["kepala"])
    struct.pack_into("<I", kep, 20, len(out))
    x = s["x"]
    return bytes(kep) + x(s["cmd"]) + x(bytes(arg)) + x(bytes(out)) + x(s["ln"]) + s["ekor"]


def _yu_berkas_ypf(root):
    out = []
    for r, ds, fs in os.walk(root):
        if r[len(root):].count(os.sep) >= 2:
            ds[:] = []
        ds[:] = [x for x in ds if not x.startswith("_")]
        for f in fs:
            if f.lower().endswith(".ypf"):
                out.append(os.path.join(r, f))
    return sorted(out)


def yu_cek(d, isi):
    for p in _yu_berkas_ypf(d):
        try:
            if any(e[0].lower().endswith(".ybn") for e in ypf_indeks(p)):
                return True
        except Exception:
            catat_galat_diam()
    return False


def yu_sumber(pr):
    """-> [(rel, path_arsip_game, path_bersih, nama, data_ybn)]"""
    dibuat = {os.path.abspath(p) for p in pr.daftar_dibuat()}
    out = []
    for p in _yu_berkas_ypf(pr.root):
        if os.path.abspath(p) in dibuat:
            continue
        rel_arc = os.path.relpath(p, pr.root).replace("\\", "/")
        try:
            ent = ypf_indeks(p)
            if not any(e[0].lower().endswith(".ybn") for e in ent):
                continue
            src = pr.cadangkan(p)
            with open(src, "rb") as h:
                for nm, off, psz, usz, pk, _q, _lw, _hs in ypf_indeks(src):
                    if not nm.lower().endswith(".ybn"):
                        continue
                    h.seek(off)
                    d = h.read(psz)
                    if pk:
                        try:
                            d = zlib.decompress(d)
                        except zlib.error as ex:                # satu skrip rusak tidak menjatuhkan skrip lain
                            lewati_berkas(pr, f"{rel_arc}/{nm}", ex, data=d)
                            continue
                    if d[:4] == b"YSTB":
                        out.append((f"{rel_arc}/{nm}", p, src, nm, d))
        except Exception as e:
            lewati_berkas(pr, rel_arc, e, "skrip di arsip itu")
    return out


def yu_ekstrak(pr):
    entries = []
    for rel, _p, _s, _n, d in yu_sumber(pr):
        try:
            s = ystb_urai(d)
        except (ValueError, struct.error, IndexError) as ex:
            lewati_berkas(pr, rel, ex, data=d)
            continue
        for p, _l, isi, mentah in ystb_titik(s):
            t = isi.decode(enc_vn(), "replace")
            if not t.strip():
                continue
            e = entri(rel, f"Y{p}", t, "dialog" if mentah else "lainnya")
            m = re.match(r"^【([^】]{1,16})】", t)
            if m:
                e["pembicara"] = m.group(1)
            e["grup"] = rel
            entries.append(e)
    return entries


def yu_inject(pr, entries, lap):
    per_file = {}
    for e in entries:
        per_file.setdefault(e["file"], {})[e["path"]] = e
    per_arc = {}
    for rel, p, src, nm, d in yu_sumber(pr):
        daftar = per_file.get(rel)
        if not daftar:
            continue
        try:
            s = ystb_urai(d)
        except (ValueError, struct.error, IndexError):
            continue
        ganti = {}
        for pos, _l, isi, _m in ystb_titik(s):
            e = daftar.get(f"Y{pos}")
            tl = terjemahan_valid(e, KODE_YURIS, lap) if e else None
            if tl is not None:
                lap.dipakai += 1
                if tl != isi.decode(enc_vn(), "replace"):
                    ganti[pos] = tl
        baru = ystb_tulis(s, ganti) if ganti else None
        if baru:
            per_arc.setdefault((p, src), {})[nm] = baru
    for (p, src), gt in per_arc.items():
        tmp = p + ".sementara"
        shutil.copyfile(src, tmp)
        with open(tmp, "r+b") as o:
            for nm, off, psz, usz, pk, q, lw, hs in ypf_indeks(src):
                if nm not in gt:
                    continue
                data = gt[nm]
                simpan = zlib.compress(data, 9) if pk else data
                fn = None
                if hs:
                    o.seek(off)
                    lama = o.read(psz)
                    o.seek(q + 10 + lw)
                    fn = _ypf_cek_fungsi(lama, struct.unpack("<I", o.read(4))[0])
                o.seek(0, 2)
                pos = o.tell()
                o.write(simpan)
                o.seek(q + 2)
                o.write(struct.pack("<II", len(data), len(simpan)) + pos.to_bytes(lw, "little"))
                if fn:
                    o.write(struct.pack("<I", fn(simpan)))
        os.replace(tmp, p)
        print(f"  {os.path.relpath(p, pr.root)}: {len(gt)} skrip diperbarui (asli aman di _asli/).")
    return sum(len(g) for g in per_arc.values())


