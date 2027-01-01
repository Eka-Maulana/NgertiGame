# Bagian dari penerjemah.py (vn_catsystem2). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
# ---------------------------------------------------------- CatSystem2 (.int berisi .cst)
# Arsip "KIF\0": u32 jumlah; entri = nama[0x40 atau 0x20] + u32 offset + u32 ukuran. Versi terenkripsi diawali entri
# "__key__.dat": nama diacak per entri (Mersenne Twister), offset/ukuran & isi dienkripsi Blowfish (kunci dari MT).
# Kunci utama = CRC32 (MSB-first) dari password game; password ada di resource exe DATA/V_CODE2 (Blowfish).
# Skrip .cst "CatScene": [u32 packed][u32 asli] + zlib -> kepala 0x10, tabel alamat, string (01 tipe teks 00).
# Referensi format: GARbro (MIT, (c) morkt) ArcINT.cs. Kode ditulis sendiri.
KODE_CATSYS = re.compile(r"\\f[a-z]|\\p[a-z]|\\[cw]\d+;?|\\[@A-Za-z]|\[[^\[\]\n]*\]")
_BF_PI = None


def _bf_pi():
    """Digit heksadesimal pi untuk tabel awal Blowfish (18 P + 4x256 S), dihitung sekali dengan rumus Machin."""
    global _BF_PI
    if _BF_PI is None:
        n = 1042 * 8
        skala = 1 << (4 * (n + 16))

        def atan_inv(x):
            jml, t, k, x2 = 0, skala // x, 1, x * x
            while t:
                jml += t // k if (k // 2) % 2 == 0 else -(t // k)
                t //= x2
                k += 2
            return jml
        pi = 4 * (4 * atan_inv(5) - atan_inv(239))
        frac = (pi - 3 * skala) >> 64
        h = f"{frac:0{n}x}"[:n]
        _BF_PI = [int(h[i * 8:i * 8 + 8], 16) for i in range(1042)]
    return _BF_PI


class Blowfish:
    def __init__(self, kunci):
        w = _bf_pi()
        self.P = list(w[:18])
        self.S = [list(w[18 + 256 * i:18 + 256 * (i + 1)]) for i in range(4)]
        j = 0
        for i in range(18):
            d = 0
            for _ in range(4):
                d = ((d << 8) | kunci[j]) & 0xFFFFFFFF
                j = (j + 1) % len(kunci)
            self.P[i] ^= d
        l = r = 0
        for i in range(0, 18, 2):
            l, r = self.enk(l, r)
            self.P[i], self.P[i + 1] = l, r
        for s in self.S:
            for i in range(0, 256, 2):
                l, r = self.enk(l, r)
                s[i], s[i + 1] = l, r

    def _f(self, x):
        S = self.S
        return ((((S[0][x >> 24] + S[1][(x >> 16) & 255]) & 0xFFFFFFFF) ^ S[2][(x >> 8) & 255]) + S[3][x & 255]) & 0xFFFFFFFF

    def enk(self, l, r):
        P, f = self.P, self._f
        for i in range(16):
            l ^= P[i]
            r ^= f(l)
            l, r = r, l
        l, r = r, l
        return l ^ P[17], r ^ P[16]

    def dek(self, l, r):
        P, f = self.P, self._f
        for i in range(17, 1, -1):
            l ^= P[i]
            r ^= f(l)
            l, r = r, l
        l, r = r, l
        return l ^ P[0], r ^ P[1]

    def blok(self, data, buka=True):
        """Blok 8 byte (2 u32 little-endian); sisa < 8 byte dibiarkan."""
        n = len(data) // 8 * 8
        w = list(struct.unpack_from(f"<{n // 4}I", data))
        fn = self.dek if buka else self.enk
        for i in range(0, len(w), 2):
            w[i], w[i + 1] = fn(w[i], w[i + 1])
        return struct.pack(f"<{n // 4}I", *w) + bytes(data[n:])


class _MT:
    """Mersenne Twister dengan pengisian benih gaya lama (LCG 69069) seperti dipakai CatSystem2."""
    def __init__(self, benih):
        self.benih(benih)

    def benih(self, s):
        mt = []
        for _ in range(624):
            atas = s & 0xFFFF0000
            s = (69069 * s + 1) & 0xFFFFFFFF
            mt.append(atas | ((s & 0xFFFF0000) >> 16))
            s = (69069 * s + 1) & 0xFFFFFFFF
        self.mt, self.i = mt, 624

    def acak(self):
        mt = self.mt
        if self.i >= 624:
            for k in range(624):
                y = (mt[k] & 0x80000000) | (mt[(k + 1) % 624] & 0x7FFFFFFF)
                mt[k] = mt[(k + 397) % 624] ^ (y >> 1) ^ (0x9908B0DF if y & 1 else 0)
            self.i = 0
        y = mt[self.i]
        self.i += 1
        y ^= y >> 11
        y ^= (y << 7) & 0x9D2C5680
        y ^= (y << 15) & 0xEFC60000
        y ^= y >> 18
        return y & 0xFFFFFFFF


_CRC_MSB = None


def cs2_kunci_password(pw):
    global _CRC_MSB
    if _CRC_MSB is None:
        _CRC_MSB = []
        for i in range(256):
            c = i << 24
            for _ in range(8):
                c = ((c << 1) ^ 0x04C11DB7) if c & 0x80000000 else (c << 1)
            _CRC_MSB.append(c & 0xFFFFFFFF)
    k = 0xFFFFFFFF
    for c in pw.encode("cp932", "replace"):
        k = (~_CRC_MSB[(k >> 24) ^ c] ^ (k << 8)) & 0xFFFFFFFF
    return k


def pe_resource(path, tipe, nama):
    """Ambil resource bernama (tipe & nama berupa teks) dari file .exe Windows, atau None."""
    try:
        d = _baca(path, "rb")
        pe = _u32(d, 0x3C)
        if d[pe:pe + 4] != b"PE\0\0":
            return None
        nsek = struct.unpack_from("<H", d, pe + 6)[0]
        opt = struct.unpack_from("<H", d, pe + 20)[0]
        mag = struct.unpack_from("<H", d, pe + 24)[0]
        dd = pe + 24 + (96 if mag == 0x10B else 112)
        rva_res = _u32(d, dd + 2 * 8)
        sek = pe + 24 + opt
        peta = []
        for i in range(nsek):
            s = sek + i * 40
            vs, va, rs, rp = struct.unpack_from("<IIII", d, s + 8)
            peta.append((va, max(vs, rs), rp))

        def fo(rva):
            for va, sz, rp in peta:
                if va <= rva < va + sz:
                    return rva - va + rp
            return None
        akar = fo(rva_res)
        if akar is None:
            return None

        def entri_dir(off):
            nn, ni = struct.unpack_from("<HH", d, off + 12)
            for k in range(nn + ni):
                a, b = struct.unpack_from("<II", d, off + 16 + k * 8)
                if a & 0x80000000:
                    p = akar + (a & 0x7FFFFFFF)
                    ln = struct.unpack_from("<H", d, p)[0]
                    nm = d[p + 2:p + 2 + ln * 2].decode("utf-16-le", "replace")
                else:
                    nm = a
                yield nm, b

        def cari(off, kunci):
            for nm, b in entri_dir(off):
                if kunci is None or (isinstance(nm, str) and isinstance(kunci, str) and nm.upper() == kunci.upper()) \
                        or (isinstance(kunci, int) and nm == kunci):
                    return b
            return None
        b = cari(akar, tipe)
        if b is None or not b & 0x80000000:
            return None
        b = cari(akar + (b & 0x7FFFFFFF), nama)
        if b is None or not b & 0x80000000:
            return None
        b = cari(akar + (b & 0x7FFFFFFF), None)          # bahasa pertama
        if b is None or b & 0x80000000:
            return None
        rva, sz = struct.unpack_from("<II", d, akar + b)
        p = fo(rva)
        return d[p:p + sz] if p is not None else None
    except Exception:
        return None


def cs2_password_exe(path):
    kode = pe_resource(path, "DATA", "V_CODE2")
    if not kode or len(kode) < 8:
        return None
    kunci = pe_resource(path, "KEY", "KEY_CODE")
    kunci = bytes(b ^ 0xCD for b in kunci) if kunci else b"windmill"
    t = Blowfish(kunci).blok(kode)
    return t.split(b"\0")[0].decode("cp932", "replace")


_CS2_ABJAD = "zyxwvutsrqponmlkjihgfedcbaZYXWVUTSRQPONMLKJIHGFEDCBA"


def _cs2_nama(buf, kunci):
    k = ((kunci >> 24) + (kunci >> 16) + (kunci >> 8) + kunci) & 0xFF
    out = bytearray()
    for c in buf:
        if c == 0:
            break
        j = _CS2_ABJAD.find(chr(c))
        if j != -1:
            j -= k % 0x34
            if j < 0:
                j += 0x34
            c = ord(_CS2_ABJAD[0x33 - j])
        out.append(c)
        k += 1
    return out.decode("cp932", "replace")


def cs2_int_indeks(path, kunci_utama=None):
    """-> (bf atau None, [(nama, offset, ukuran, posisi_entri, nomor)]) ; ValueError bila tak terbaca / butuh kunci."""
    size = os.path.getsize(path)
    with open(path, "rb") as f:
        kep = f.read(8)
        if kep[:4] != b"KIF\0":
            raise ValueError("bukan arsip KIF")
        n = _u32(kep, 4)
        if not 0 < n <= 500000:
            raise ValueError("jumlah entri KIF tidak wajar")
        if f.read(12) == b"__key__.dat\0":
            if kunci_utama is None:
                raise ValueError("terenkripsi")
            f.seek(8)
            idx = f.read(n * 0x48)
            mt = _MT(_u32(idx, 0x44))
            bf = Blowfish(struct.pack("<I", mt.acak()))
            out = []
            for i in range(1, n):
                p = i * 0x48
                o, s = struct.unpack_from("<II", idx, p + 0x40)
                o, s = bf.dek((o + i) & 0xFFFFFFFF, s)
                mt.benih((kunci_utama + i) & 0xFFFFFFFF)
                nm = _cs2_nama(idx[p:p + 0x40], mt.acak())
                if o + s > size or not nm or any(ord(c) < 0x20 for c in nm):
                    raise ValueError("kunci salah")
                out.append((nm, o, s, 8 + p, i))
            return bf, out
        for nl in (0x40, 0x20):
            f.seek(8)
            es = nl + 8
            idx = f.read(n * es)
            awal = 8 + n * es
            out, ok = [], True
            for i in range(n):
                nm = idx[i * es:i * es + nl].split(b"\0")[0]
                o, s = struct.unpack_from("<II", idx, i * es + nl) if len(idx) >= (i + 1) * es else (0, 0)
                if not nm or any(b < 0x20 for b in nm) or o < awal or o + s > size:
                    ok = False
                    break
                out.append((nm.decode("cp932", "replace"), o, s, 8 + i * es + nl - nl, i))
            if ok:
                return None, [(a, b, c, p + nl, i) for a, b, c, p, i in out]
        raise ValueError("indeks KIF tidak terbaca")


def cst_urai(raw):
    """-> (inner, terkompres?, [(nomor, tipe, teks_bytes, alamat, panjang_tempat)], off_alamat, off_string)"""
    if raw[:8] != b"CatScene":
        raise ValueError("bukan CatScene")
    kom, asli = _u32(raw, 8), _u32(raw, 12)
    inner = zlib.decompress(raw[16:]) if kom else raw[16:]
    oa, os_ = 0x10 + _u32(inner, 8), 0x10 + _u32(inner, 12)
    if not 0x10 <= oa <= os_ <= len(inner):
        raise ValueError("kepala CatScene tidak valid")
    st = []
    for i in range((os_ - oa) // 4):
        a = _u32(inner, oa + i * 4) + os_
        if a + 2 > len(inner) or inner[a] != 1:
            raise ValueError("penanda string tidak valid")
        e = inner.find(b"\0", a + 2)
        if e < 0:
            raise ValueError("string tak berujung")
        st.append((i, inner[a + 1], inner[a + 2:e], a, e - a + 1))
    return inner, bool(kom), st, oa, os_


RE_CS2_PERINTAH = re.compile(r"^(\d+\s+\w+\s+)(.+)$")


def cst_titik(st):
    """-> [(nomor, jenis N/M/P, teks_tampil)]"""
    out = []
    for i, t, b, _a, _l in st:
        s = b.decode(enc_vn(), "replace")
        if t == 0x20 and s:
            out.append((i, "M", s.replace("\\n", "\n")))
        elif t == 0x21 and s:
            out.append((i, "N", s))
        elif t == 0x30:
            m = RE_CS2_PERINTAH.match(s)
            if m and HURUF.search(m.group(2)) and not aset_jp(m.group(2)) and (JP.search(m.group(2)) or " " in m.group(2).strip()
                                                                              or m.group(2)[:1].isupper() or teks_vn(m.group(2))):
                out.append((i, "P", m.group(2)))
    return out


def cst_tulis(raw, ganti):
    """ganti {nomor: teks_baru_tampil}"""
    inner, kom, st, oa, os_ = cst_urai(raw)
    buf, ekor = bytearray(inner), bytearray()
    for i, t, b, a, ln in st:
        if i not in ganti:
            continue
        s = ganti[i]
        if t == 0x20:
            s = s.replace("\r\n", "\n").replace("\n", "\\n")
        elif t == 0x21:
            s = s.replace("\n", " ")
        else:
            m = RE_CS2_PERINTAH.match(b.decode(enc_vn(), "replace"))
            s = m.group(1) + s.replace("\n", " ")
        data = bytes([1, t]) + teks_sjis_aman(s).encode(enc_vn(), "replace") + b"\0"
        if len(data) <= ln:
            buf[a:a + len(data)] = data
        else:
            struct.pack_into("<I", buf, oa + i * 4, len(buf) + len(ekor) - os_)
            ekor += data
    inner = bytes(buf + ekor)
    inner = struct.pack("<I", len(inner) - 0x10) + inner[4:]
    if kom:
        z = zlib.compress(inner, 6)
        return b"CatScene" + struct.pack("<II", len(z), len(inner)) + z
    return b"CatScene" + struct.pack("<II", 0, len(inner)) + inner


def cs2_cek(d, isi):
    for f in isi:
        if f.lower().endswith(".int"):
            try:
                with open(os.path.join(d, f), "rb") as h:
                    if h.read(4) == b"KIF\0" and f.lower().startswith(("scene", "script")):
                        return True
            except OSError:
                pass
    return False


def cs2_kunci_game(pr):
    """Password: cs2_password.txt di folder game -> resource exe. -> (kunci_utama, password) atau (None, None)."""
    for p in (os.path.join(pr.root, "cs2_password.txt"), os.path.join(pr.kerja, "cs2_password.txt")):
        if os.path.isfile(p):
            pw = _baca(p, encoding="utf-8", errors="replace").strip()
            if pw:
                return cs2_kunci_password(pw), pw
    for f in sorted(os.listdir(pr.root)):
        if f.lower().endswith(".exe"):
            pw = cs2_password_exe(os.path.join(pr.root, f))
            if pw:
                return cs2_kunci_password(pw), pw
    return None, None


def cs2_sumber(pr):
    """-> [(rel, nama_arsip, path_bersih, nama_entri, raw_cst, bf)]"""
    dibuat = {os.path.abspath(p) for p in pr.daftar_dibuat()}
    out, kunci = [], "?"
    for f in sorted(os.listdir(pr.root)):
        p = os.path.join(pr.root, f)
        if not f.lower().endswith(".int") or os.path.abspath(p) in dibuat:
            continue
        try:
            with open(p, "rb") as h:
                if h.read(4) != b"KIF\0":
                    continue
            src = pr.cadangkan(p)
            try:
                bf, ent = cs2_int_indeks(src)
            except ValueError as e:
                if str(e) != "terenkripsi":
                    raise
                if kunci == "?":
                    kunci, _pw = cs2_kunci_game(pr)
                if kunci is None:
                    raise RuntimeError("arsip terenkripsi; password tidak ditemukan di exe. Tulis password game ke "
                                       "cs2_password.txt di folder game.")
                bf, ent = cs2_int_indeks(src, kunci)
            if not any(n.lower().endswith(".cst") for n, *_ in ent):
                continue
            with open(src, "rb") as h:
                for nm, o, s, _ip, _i in ent:
                    if nm.lower().endswith(".cst"):
                        h.seek(o)
                        raw = h.read(s)
                        out.append((f"{f}/{nm}", f, src, nm, bf.blok(raw) if bf else raw, bf))
        except Exception as e:
            lewati_berkas(pr, f, e, "skrip di arsip itu")
    return out


def cs2_ekstrak(pr):
    entries, nama_ada = [], {}
    for rel, _a, _s, _n, raw, _bf in cs2_sumber(pr):
        try:
            _in, _k, st, _oa, _os = cst_urai(raw)
        except Exception as e:
            lewati_berkas(pr, rel, e, data=raw)
            continue
        nm_aktif = None
        for i, j, teks in cst_titik(st):
            if j == "N":
                nm_aktif = teks
                if teks not in nama_ada:
                    nama_ada[teks] = entri("nama tokoh", f"nama:{teks}", teks, "nama")
                continue
            e = entri(rel, f"S{i}", teks, "dialog" if j == "M" else "pilihan")
            if j == "M" and nm_aktif:
                e["pembicara"] = nm_aktif
            nm_aktif = None
            e["grup"] = rel
            entries.append(e)
    return entries + list(nama_ada.values())


def cs2_inject(pr, entries, lap):
    tl_nama, per_file = {}, {}
    for e in entries:
        if e.get("kind") == "nama" and e["path"].startswith("nama:"):
            tl = terjemahan_valid(e, KODE_CATSYS, lap)
            if tl is not None:
                tl_nama[e["original"]] = tl.replace("\n", " ").strip()
                lap.dipakai += 1
        else:
            per_file.setdefault(e["file"], {})[e["path"]] = e
    per_arc = {}
    for rel, arc, src, nm, raw, bf in cs2_sumber(pr):
        daftar = per_file.get(rel, {})
        if not daftar and not tl_nama:
            continue
        try:
            _in, _k, st, _oa, _os = cst_urai(raw)
        except Exception:
            continue
        ganti = {}
        for i, j, teks in cst_titik(st):
            if j == "N":
                baru = tl_nama.get(teks)
            else:
                e = daftar.get(f"S{i}")
                baru = terjemahan_valid(e, KODE_CATSYS, lap) if e else None
                if baru is not None:
                    lap.dipakai += 1
            if baru is not None and baru != teks:
                ganti[i] = baru
        if ganti:
            per_arc.setdefault((arc, src), {})[nm] = (cst_tulis(raw, ganti), bf)
    for (arc, src), gt in per_arc.items():
        bf = next(iter(gt.values()))[1]
        _b, ent = cs2_int_indeks(src, cs2_kunci_game(pr)[0] if bf else None)
        tmp = os.path.join(pr.root, arc) + ".sementara"
        shutil.copyfile(src, tmp)
        with open(tmp, "r+b") as o:
            o.seek(0, 2)
            for nama, _off, _sz, ip, i in ent:
                if nama not in gt:
                    continue
                data = gt[nama][0]
                pos = o.tell()
                o.write(bf.blok(data, buka=False) if bf else data)
                if bf:
                    eo, es = bf.enk(pos, len(data))
                    isi = struct.pack("<II", (eo - i) & 0xFFFFFFFF, es)
                else:
                    isi = struct.pack("<II", pos, len(data))
                o.seek(ip + 0x40 if bf else ip)
                o.write(isi)
                o.seek(0, 2)
        os.replace(tmp, os.path.join(pr.root, arc))
        print(f"  {arc}: {len(gt)} skrip diperbarui (asli aman di _asli/).")
    return sum(len(g) for g in per_arc.values())


