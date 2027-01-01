# Bagian dari penerjemah.py (penjelajah). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
# ==========================================================
# PENJELAJAH FILE GAME: lihat isi folder & arsip game, buka format khusus (TLG, XYZ, aset MV/MZ terenkripsi,
# tekstur Godot, halaman tekstur GameMaker, ...), ekspor ke format umum, atau ganti dengan versi suntingan.
# ==========================================================
# ---------- gambar KiriKiri: TLG5 / TLG6 (dibaca saja) ----------
def _tlg_slide(inbuf, outlen, text, r):
    """Dekompresi LZSS TLG (jendela 4096). -> (bytearray, r baru)"""
    out = bytearray(outlen)
    o = i = 0
    flags = 0
    n = len(inbuf)
    while i < n and o < outlen:
        flags >>= 1
        if not flags & 256:
            flags = inbuf[i] | 0xff00
            i += 1
            if i >= n:
                break
        if flags & 1:
            mpos = inbuf[i] | ((inbuf[i + 1] & 0xf) << 8)
            mlen = ((inbuf[i + 1] & 0xf0) >> 4) + 3
            i += 2
            if mlen == 18:
                mlen += inbuf[i]
                i += 1
            for _ in range(mlen):
                c = text[mpos]
                if o < outlen:
                    out[o] = c
                o += 1
                text[r] = c
                mpos = (mpos + 1) & 4095
                r = (r + 1) & 4095
        else:
            c = inbuf[i]
            i += 1
            out[o] = c
            o += 1
            text[r] = c
            r = (r + 1) & 4095
    return out, r


def _tlg5(b, p, w, h, warna):
    tinggi_blok = struct.unpack_from("<i", b, p)[0]
    p += 4
    jml_blok = (h - 1) // tinggi_blok + 1
    p += 4 * jml_blok
    gambar = bytearray(w * h * 4)
    text = bytearray(4096)
    r = 0
    baris_atas = None
    for yb in range(0, h, tinggi_blok):
        ylim = min(h, yb + tinggi_blok)
        n = (ylim - yb) * w
        kanal = []
        for _c in range(warna):
            tanda = b[p]
            size = struct.unpack_from("<i", b, p + 1)[0]
            p += 5
            if tanda == 0:
                buf, r = _tlg_slide(b[p:p + size], n, text, r)
            else:
                buf = bytearray(b[p:p + size])
            p += size
            kanal.append(buf)
        for y in range(yb, ylim):
            o = (y - yb) * w
            dst = y * w * 4
            k0, k1, k2 = kanal[0], kanal[1], kanal[2]
            k3 = kanal[3] if warna == 4 else None
            p0 = p1 = p2 = p3 = 0
            for x in range(w):
                c1 = k1[o + x]
                c0 = (k0[o + x] + c1) & 255
                c2 = (k2[o + x] + c1) & 255
                p0 = (p0 + c0) & 255
                p1 = (p1 + c1) & 255
                p2 = (p2 + c2) & 255
                if k3 is not None:
                    p3 = (p3 + k3[o + x]) & 255
                d = dst + x * 4
                if baris_atas is None:
                    gambar[d], gambar[d + 1], gambar[d + 2] = p0, p1, p2
                    gambar[d + 3] = p3 if k3 is not None else 255
                else:
                    u = baris_atas + x * 4
                    gambar[d] = (p0 + gambar[u]) & 255
                    gambar[d + 1] = (p1 + gambar[u + 1]) & 255
                    gambar[d + 2] = (p2 + gambar[u + 2]) & 255
                    gambar[d + 3] = (p3 + gambar[u + 3]) & 255 if k3 is not None else 255
            baris_atas = dst
    return gambar


_TLG6_GOLOMB = [[3, 7, 15, 27, 63, 108, 223, 448, 130], [3, 5, 13, 24, 51, 95, 192, 384, 257],
                [2, 5, 12, 21, 39, 86, 155, 320, 384], [2, 3, 9, 18, 33, 61, 129, 258, 511]]
_TLG6_BL = None


def _tlg6_tabel():
    global _TLG6_BL
    if _TLG6_BL is None:
        t = [[0] * 4 for _ in range(4 * 2 * 128)]
        for n in range(4):
            a = 0
            for i in range(9):
                for _ in range(_TLG6_GOLOMB[n][i]):
                    t[a][n] = i
                    a += 1
        _TLG6_BL = t
    return _TLG6_BL


def _tlg6_golomb(bits, jml):
    """Urai nilai golomb TLG6 (tiruan persis TVPTLG6DecodeGolombValues) -> list byte."""
    tabel = _tlg6_tabel()
    bits = bytes(bits) + b"\0" * 16
    u32 = lambda i: int.from_bytes(bits[i:i + 4], "little")
    out = [0] * jml
    n, a = 3, 0
    bi, bp = 0, 1
    nol = (bits[0] & 1) == 0

    def gamma():
        nonlocal bi, bp
        hitung = 0
        while True:
            t = (u32(bi) >> bp) & 4095
            if t:
                b = (t & -t).bit_length()
                hitung += b
                break
            hitung += 12
            bp += 12
            bi += bp >> 3
            bp &= 7
            if bi >= len(bits):                 # data habis: dulu berputar tanpa akhir
                raise ValueError("data TLG6 terpotong")
        bp += b
        bi += bp >> 3
        bp &= 7
        return hitung - 1

    px = 0
    while px < jml:
        bc = gamma()
        count = (1 << bc) + ((u32(bi) >> bp) & ((1 << bc) - 1))
        bp += bc
        bi += bp >> 3
        bp &= 7
        if nol:
            px += count
        else:
            for _ in range(count):
                k = tabel[a][n]
                t = u32(bi) >> bp
                if t:
                    b = 0
                    bc = 0
                    while True:
                        tt = t & 4095
                        if tt:
                            b = (tt & -tt).bit_length()
                            bc += b
                            break
                        bc += 12
                        bp += 12
                        bi += bp >> 3
                        bp &= 7
                        t = u32(bi) >> bp
                    bc -= 1
                else:
                    bi += 5
                    bc = bits[bi - 1]
                    bp = 0
                    t = u32(bi)
                    b = 0
                v = (bc << k) + ((t >> b) & ((1 << k) - 1))
                sign = (v & 1) - 1
                v >>= 1
                a += v
                if px < jml:
                    out[px] = ((v ^ sign) + sign + 1) & 255
                px += 1
                bp += b + k
                bi += bp >> 3
                bp &= 7
                n -= 1
                if n < 0:
                    a >>= 1
                    n = 3
        nol = not nol
    return out


def _tlg_med(a, b, c, v):
    # per kanal: median edge detector lalu + v
    hasil = 0
    for s in (0, 8, 16, 24):
        x, y, z = (a >> s) & 255, (b >> s) & 255, (c >> s) & 255
        lo, hi = (x, y) if x < y else (y, x)
        if z >= hi:
            m = lo
        elif z <= lo:
            m = hi
        else:
            m = x + y - z
        hasil |= ((m + ((v >> s) & 255)) & 255) << s
    return hasil


def _tlg_avg(a, b, _c, v):
    hasil = 0
    for s in (0, 8, 16, 24):
        m = (((a >> s) & 255) + ((b >> s) & 255) + 1) >> 1
        hasil |= ((m + ((v >> s) & 255)) & 255) << s
    return hasil


# filter korelasi warna TLG6: (R, G, B) baru dari (R, G, B) mentah
_TLG6_KORELASI = [
    lambda R, G, B: (R, G, B),
    lambda R, G, B: (R + G, G, B + G),
    lambda R, G, B: (R + B + G, G + B, B),
    lambda R, G, B: (R, G + R, B + R + G),
    lambda R, G, B: (2 * R + B + G, G + B + R, B + R),
    lambda R, G, B: (R, G + B + R, B + R),
    lambda R, G, B: (R, G, B + G),
    lambda R, G, B: (R, G + B, B),
    lambda R, G, B: (R + G, G, B),
    lambda R, G, B: (R + B, G + R + B, B + G + R + B),
    lambda R, G, B: (R, G + R, B + R),
    lambda R, G, B: (R + B, G + B, B),
    lambda R, G, B: (R + B, G + R + B, B),
    lambda R, G, B: (R + B + G, G + R + B + G, B + G),
    lambda R, G, B: (2 * R + B + G, G + R, B + G + R),
    lambda R, G, B: (R + 2 * B, G + 2 * B, B),
]


def _tlg6_warna(v, kode):
    R, G, B = _TLG6_KORELASI[kode]((v >> 16) & 255, (v >> 8) & 255, v & 255)
    return (v & 0xff000000) | ((R & 255) << 16) | ((G & 255) << 8) | (B & 255)


def _tlg6(b, p, w, h, warna):
    p += 4                                          # max_bit_length
    xbc = (w - 1) // 8 + 1
    ybc = (h - 1) // 8 + 1
    main_count = w // 8
    fraction = w - main_count * 8
    text = bytearray(4096)
    q = 0
    for i in range(32):
        for j in range(16):
            for v in (i, i, i, i, j, j, j, j):
                text[q] = v
                q += 1
    n = struct.unpack_from("<i", b, p)[0]
    p += 4
    ft, _ = _tlg_slide(b[p:p + n], xbc * ybc, text, 0)
    p += n
    nol_warna = 0xff000000 if warna == 3 else 0
    img = [0] * (w * h)
    prev = [nol_warna] * w
    prev_i = 0
    prev_buf = prev
    for y in range(0, h, 8):
        ylim = min(h, y + 8)
        jml = (ylim - y) * w
        pix = [0] * (jml + 1)
        for c in range(warna):
            bl = struct.unpack_from("<i", b, p)[0]
            p += 4
            metode = (bl >> 30) & 3
            bl &= 0x3fffffff
            nb = (bl + 7) // 8
            bits = b[p:p + nb]
            p += nb
            if metode != 0:
                raise ValueError("metode entropi TLG6 belum didukung")
            nilai = _tlg6_golomb(bits, jml)
            if c == 0 and warna != 1:
                for i in range(jml):
                    pix[i] = nilai[i]
            else:
                geser = c * 8
                mask = ~(0xff << geser) & 0xffffffff
                for i in range(jml):
                    pix[i] = (pix[i] & mask) | (nilai[i] << geser)
        if warna == 1:
            pix = [v * 0x010101 for v in pix]
        ftb = (y // 8) * xbc
        skip = (ylim - y) * 8
        for yy in range(y, ylim):
            cur = yy * w
            arah = (yy & 1) ^ 1
            oddskip = (ylim - yy - 1) - (yy - y)
            for (sb, bl, lebar_awal) in ((0, main_count, min(w, 8)), (main_count, xbc, min(fraction, 8))):
                if sb >= bl:
                    continue
                inp = lebar_awal * (yy - y)
                if sb:
                    pi = prev_i + sb * 8
                    ci_ = cur + sb * 8
                    pp = img[ci_ - 1]
                    up = prev_buf[pi - 1]
                else:
                    pi, ci_ = prev_i, cur
                    pp = up = nol_warna
                inp += skip * sb
                langkah = 1 if arah & 1 else -1
                for i in range(sb, bl):
                    ww = min(8, w - i * 8)
                    if langkah == -1:
                        inp += ww - 1
                    if i & 1:
                        inp += oddskip * ww
                    kode = ft[ftb + i]
                    fn = _tlg_avg if kode & 1 else _tlg_med
                    kw = kode >> 1
                    for _ in range(ww):
                        u = prev_buf[pi]
                        v = _tlg6_warna(pix[inp], kw)
                        pp = fn(pp, u, up, v)
                        up = u
                        img[ci_] = pp
                        ci_ += 1
                        pi += 1
                        inp += langkah
                    if langkah == 1:
                        inp += skip - ww
                    else:
                        inp += skip + 1
                    if i & 1:
                        inp -= oddskip * ww
            prev_buf, prev_i = img, cur
    out = bytearray(w * h * 4)
    for i, v in enumerate(img):
        out[i * 4:i * 4 + 4] = v.to_bytes(4, "little")
    return out


def tlg_baca(b):
    """TLG5/TLG6 (atau dibungkus TLG0 'sds') -> PIL.Image RGBA."""
    from PIL import Image
    p = 0
    if b[:11] == b"TLG0.0\x00sds\x1a":
        p = 15
    kepala = b[p:p + 11]
    if kepala[6:11] != b"\x00raw\x1a":
        raise ValueError("bukan gambar TLG")
    versi = kepala[:6]
    if versi not in (b"TLG5.0", b"TLG6.0"):
        raise ValueError(f"TLG {versi!r} belum didukung (mungkin terenkripsi)")
    warna = b[p + 11]
    if versi == b"TLG6.0":
        w, h = struct.unpack_from("<II", b, p + 15)
        data = pakai_inti("tlg_buka", 6, b, p + 23, w, h, warna)
        if data is None:
            data = _tlg6(b, p + 23, w, h, warna)
    else:
        w, h = struct.unpack_from("<II", b, p + 12)
        data = pakai_inti("tlg_buka", 5, b, p + 20, w, h, warna)
        if data is None:
            data = _tlg5(b, p + 20, w, h, warna)
    im = Image.frombytes("RGBA", (w, h), bytes(data), "raw", "BGRA")
    return im if warna == 4 else im.convert("RGB")


def tlg5_tulis(im):
    """PIL.Image -> bytes TLG5 (blok tanpa kompresi, tetap dibaca KiriKiri apa adanya)."""
    alfa = im.mode in ("RGBA", "LA", "PA") or "transparency" in im.info
    im = im.convert("RGBA")
    w, h = im.size
    warna = 4 if alfa else 3
    src = im.tobytes("raw", "BGRA")
    tinggi_blok = 4
    out = io.BytesIO()
    out.write(b"TLG5.0\x00raw\x1a" + bytes([warna]) + struct.pack("<III", w, h, tinggi_blok))
    blok = []
    for yb in range(0, h, tinggi_blok):
        ylim = min(h, yb + tinggi_blok)
        kanal = [bytearray() for _ in range(warna)]
        for y in range(yb, ylim):
            baris = y * w * 4
            atas = (y - 1) * w * 4
            sebelum = [0, 0, 0, 0]
            for x in range(w):
                d = baris + x * 4
                selisih = [(src[d + c] - (src[atas + x * 4 + c] if y else 0)) & 255 for c in range(4)]
                hz = [(selisih[c] - sebelum[c]) & 255 for c in range(4)]
                sebelum = selisih
                kanal[0].append((hz[0] - hz[1]) & 255)
                kanal[1].append(hz[1])
                kanal[2].append((hz[2] - hz[1]) & 255)
                if warna == 4:
                    kanal[3].append(hz[3])
        isi = b"".join(b"\x01" + struct.pack("<i", len(k)) + bytes(k) for k in kanal)
        blok.append(isi)
    out.write(b"".join(struct.pack("<i", len(b)) for b in blok))
    for b in blok:
        out.write(b)
    return out.getvalue()


# ---------- gambar RPG Maker 2000/2003: .xyz ----------
def xyz_baca(b):
    from PIL import Image
    if b[:4] != b"XYZ1":
        raise ValueError("bukan gambar XYZ")
    w, h = struct.unpack_from("<HH", b, 4)
    isi = zlib.decompress(b[8:])
    im = Image.frombytes("P", (w, h), isi[768:768 + w * h])
    im.putpalette(isi[:768])
    return im


def xyz_tulis(im):
    from PIL import Image
    if im.mode != "P":
        im = im.convert("RGB").quantize(256, method=Image.Quantize.MEDIANCUT)
    pal = (im.getpalette() or [])[:768]
    pal += [0] * (768 - len(pal))
    w, h = im.size
    return b"XYZ1" + struct.pack("<HH", w, h) + zlib.compress(bytes(pal) + im.tobytes(), 9)


# ---------- penjelajah ----------
PEMISAH_ARSIP = "::"
EKS_JELAJAH = {
    "gambar": (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif", ".tga", ".dds", ".tlg", ".xyz", ".rpgmvp", ".png_",
               ".ctex", ".stex", ".jng", ".eri", ".hg3", ".ico"),
    "audio": (".ogg", ".mp3", ".wav", ".m4a", ".opus", ".flac", ".aac", ".mid", ".midi", ".rpgmvo", ".ogg_", ".rpgmvm",
              ".m4a_", ".oggstr", ".sample"),
    "video": (".mp4", ".webm", ".ogv", ".m4v", ".mpg", ".mpeg", ".wmv", ".avi", ".mov"),
    "teks": (".txt", ".json", ".csv", ".tsv", ".ks", ".tjs", ".rpy", ".xml", ".ini", ".cfg", ".lua", ".js", ".html",
             ".htm", ".css", ".md", ".yml", ".yaml", ".nani", ".tres", ".tscn", ".gd", ".po", ".pot", ".scn.txt",
             ".twee", ".tw", ".asd", ".map", ".sql", ".bat", ".sh"),
}
EKS_ARSIP_J = (".rgss3a", ".rgssad", ".rgss2a", ".rpa", ".xp3", ".pck", ".zip", ".apk", ".obb", ".nw", ".win",
               ".droid", ".unx", ".ios", ".dibongkar", ".pfs", ".wolf")
_RE_PFS_NOMOR = re.compile(r"\.pfs\.\d{3}$", re.I)       # arsip patch Artemis: root.pfs.000, root.pfs.001, ...
_WOLF_ISI = {}         # satu arsip .wolf yang terakhir dibuka: path -> (mtime, {nama: isi}); arsipnya dibuka utuh
_ARSIP_J = {}          # path -> (mtime, objek arsip)


def _tanda_arsip(path):
    """True bila berkas benar-benar arsip yang bisa dibuka penjelajah (dicek dari tanda tangannya)."""
    try:
        with open(path, "rb") as f:
            k = f.read(16)
    except OSError:
        return False
    if path.lower().endswith(".wolf"):
        return len(k) >= 8
    return (k[:6] == b"RGSSAD" or k[:4] in (b"RPA-", GD_MAGIC, b"PK\x03\x04", b"FORM") or k[:11] == XP3_MAGIC
            or (k[:2] == b"pf" and k[2:3] in (b"2", b"6", b"8")))


def jelajah_jenis(nama):
    n = nama.lower()
    if n.endswith(EKS_ARSIP_J) or _RE_PFS_NOMOR.search(n):
        return "arsip"
    for j, eks in EKS_JELAJAH.items():
        if n.endswith(eks):
            return j
    return "data"


class ArsipJelajah:
    """Isi arsip game yang bisa dilihat satu per satu: RGSS, RPA (Ren'Py), XP3 (KiriKiri), PCK (Godot), ZIP/APK,
    data.win (GameMaker: halaman tekstur & audio)."""

    def __init__(self, path):
        self.path = path
        with open(path, "rb") as f:
            kepala = f.read(16)
        self.isi = {}                  # nama -> ukuran
        self._baca = {}                # nama -> penunjuk baca
        if kepala[:6] == b"RGSSAD":
            self.jenis = "RGSS"
            import mmap
            with open(path, "rb") as f:
                mm = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
                try:
                    for nama, off, size, kunci in rgss_indeks(mm):
                        rel = nama.replace("\\", "/").lstrip("/")
                        self.isi[rel] = size
                        self._baca[rel] = (off, size, kunci)
                finally:
                    mm.close()
        elif kepala[:4] == b"RPA-":
            self.jenis = "RPA"
            for nama, ents in rpa_indeks(path).items():
                rel = nama.replace("\\", "/")
                self.isi[rel] = sum(e[1] for e in ents)
                self._baca[rel] = ents
        elif kepala[:11] == XP3_MAGIC:
            self.jenis = "XP3"
            with open(path, "rb") as f:
                for nama, (segs, prot) in xp3_indeks(f).items():
                    self.isi[nama] = sum(s[2] for s in segs)
                    self._baca[nama] = segs
        elif kepala[:4] == GD_MAGIC or path.lower().endswith(".pck"):
            self.jenis = "PCK"
            self.pck = Pck(path)
            if self.pck.terenkripsi:
                raise ValueError("arsip PCK ini terenkripsi")
            for rel, nama in self.pck.daftar().items():
                self.isi[rel] = self.pck.files[nama][1]
                self._baca[rel] = nama
        elif kepala[:4] == b"PK\x03\x04":
            self.jenis = "ZIP"
            with zipfile.ZipFile(path) as z:
                for m in z.infolist():
                    if not m.is_dir():
                        self.isi[m.filename] = m.file_size
                        self._baca[m.filename] = m.filename
        elif kepala[:2] == b"pf" and kepala[2:3] in (b"2", b"6", b"8"):
            self.jenis = "PFS"                          # Artemis
            _ver, ents, kunci = pfs_indeks(path)
            for nama, off, size in ents:
                self.isi[nama] = size
                self._baca[nama] = (off, size, kunci)
        elif path.lower().endswith(".wolf"):
            self.jenis = "WOLF"                         # Wolf RPG: dibuka utuh oleh inti Rust
            for nama, isi in _wolf_buka_arsip(path).items():
                self.isi[nama] = len(isi)
                self._baca[nama] = nama
        elif kepala[:4] == b"FORM":
            self.jenis = "GameMaker"
            with open(path, "rb") as f:
                b = f.read()
            ch, _ = gm_chunk(b)
            if "TXTR" in ch:
                a, n = ch["TXTR"]
                i, p = 0, a
                while True:
                    p = b.find(b"\x89PNG\r\n\x1a\n", p, a + n)
                    if p < 0:
                        break
                    e = b.find(b"IEND", p, a + n)
                    if e < 0:
                        break
                    nama = f"tekstur/halaman_{i:03d}.png"
                    self.isi[nama] = e + 8 - p
                    self._baca[nama] = (p, e + 8 - p)
                    i, p = i + 1, e + 8
            if "AUDO" in ch:
                a, n = ch["AUDO"]
                jml = struct.unpack_from("<I", b, a)[0]
                for i in range(min(jml, 100000)):
                    ptr = struct.unpack_from("<I", b, a + 4 + 4 * i)[0]
                    if ptr + 4 > len(b):
                        continue
                    ln = struct.unpack_from("<I", b, ptr)[0]
                    data = b[ptr + 4:ptr + 8]
                    eks = ".ogg" if data == b"OggS" else ".wav" if data == b"RIFF" else ".bin"
                    nama = f"audio/audio_{i:04d}{eks}"
                    self.isi[nama] = ln
                    self._baca[nama] = (ptr + 4, ln)
        else:
            raise ValueError("format arsip tidak dikenali")

    def baca(self, nama):
        info = self._baca[nama]
        if self.jenis == "RGSS":
            off, size, kunci = info
            with open(self.path, "rb") as f:
                f.seek(off)
                return rgss_dekripsi(f.read(size), kunci)
        if self.jenis == "RPA":
            data = b""
            with open(self.path, "rb") as f:
                for o, ln, pre in info:
                    f.seek(o)
                    data += pre + f.read(ln - len(pre))
            return data
        if self.jenis == "XP3":
            with open(self.path, "rb") as f:
                return xp3_baca(f, info)
        if self.jenis == "PFS":
            return pfs_baca(self.path, *info)
        if self.jenis == "WOLF":
            return _wolf_buka_arsip(self.path)[info]
        if self.jenis == "PCK":
            return self.pck.baca(info)
        if self.jenis == "ZIP":
            with zipfile.ZipFile(self.path) as z:
                return z.read(info)
        off, ln = info
        with open(self.path, "rb") as f:
            f.seek(off)
            return f.read(ln)


def _wolf_buka_arsip(path):
    """Isi arsip .wolf -> {nama: isi}, disimpan untuk satu arsip saja. Arsip yang terlalu besar untuk memori HP
    ditolak (dibuka utuh oleh inti Rust)."""
    mt = os.path.getmtime(path)
    lama = _WOLF_ISI.get(path)
    if lama and lama[0] == mt:
        return lama[1]
    inti = inti_rust()
    if not (inti and inti.ada("wolf_arsip_buka")):
        raise ValueError("arsip .wolf butuh inti Rust (ngerti_core) versi baru")
    sz = os.path.getsize(path)
    bebas = memori_tersedia() if "memori_tersedia" in globals() else None
    if bebas and sz * 3 > bebas:
        raise ValueError(f"arsip {os.path.basename(path)} terlalu besar untuk memori HP saat ini")
    _WOLF_ISI.clear()
    with open(path, "rb") as f:
        isi = {(n.decode("utf-8") if _utf8_ok(n) else n.decode("cp932", "replace")).replace("\\", "/"): d
               for n, d in inti.wolf_arsip_buka(f.read())}
    _WOLF_ISI[path] = (mt, isi)
    return isi


def _utf8_ok(b):
    try:
        b.decode("utf-8")
        return True
    except UnicodeDecodeError:
        return False


def bebaskan_memori():
    """Dipanggil saat sistem kekurangan RAM (Android onTrimMemory) dan setelah proses besar:
    buang cache yang bisa dibangun ulang lalu gc.collect(). -> jumlah objek yang dibebaskan gc."""
    import gc
    for c in (_ARSIP_J, _FONT_CACHE, _AC_CACHE, _RE_ATTR_CACHE, _RE_ISTILAH, _CACHE_STAT, _XP3_ADLER, _WOLF_ISI, _JS_SIMPAN, _JS_TOPENG):
        try:
            c.clear()
        except Exception:
            catat_galat_diam()
    return gc.collect()

def _arsip_j(path):
    mt = os.path.getmtime(path)
    lama = _ARSIP_J.get(path)
    if lama and lama[0] == mt:
        return lama[1]
    a = ArsipJelajah(path)
    if len(_ARSIP_J) >= 4:
        _ARSIP_J.pop(next(iter(_ARSIP_J)))
    _ARSIP_J[path] = (mt, a)
    return a


def _jelajah_akar(pr):
    return getattr(pr, "root", None) or pr.folder


def _jelajah_path(pr, rel):
    """'a/b.xp3::image/x.tlg' -> (path asli di disk, nama di dalam arsip atau None). Tidak boleh keluar dari folder game."""
    akar = os.path.realpath(_jelajah_akar(pr))
    luar, _, dalam = rel.partition(PEMISAH_ARSIP)
    luar = luar.strip("/")
    p = os.path.realpath(os.path.join(akar, *[x for x in luar.split("/") if x])) if luar else akar
    if p != akar and not p.startswith(akar + os.sep):
        raise ValueError("jalur di luar folder game")
    return p, (dalam if PEMISAH_ARSIP in rel else None)


def jelajah_daftar(pr, rel=""):
    """Isi satu folder (atau folder di dalam arsip). -> {"jalur", "induk", "isi": [...], "arsip": jenis|None}"""
    p, dalam = _jelajah_path(pr, rel)
    isi, jenis_arsip = [], None
    if dalam is None and os.path.isdir(p):
        for nama in sorted(os.listdir(p), key=lambda s: (not os.path.isdir(os.path.join(p, s)), s.lower())):
            if nama.startswith(".") or nama in ("_asli", "_kerja", "__pycache__"):
                continue
            full = os.path.join(p, nama)
            r = (rel.strip("/") + "/" + nama).lstrip("/")
            if os.path.isdir(full):
                isi.append({"nama": nama, "rel": r, "jenis": "folder"})
            else:
                j = jelajah_jenis(nama)
                if j == "arsip" and not _tanda_arsip(full):
                    j = "data"
                isi.append({"nama": nama, "rel": r + (PEMISAH_ARSIP if j == "arsip" else ""), "jenis": j,
                            "ukuran": os.path.getsize(full)})
    else:
        if not os.path.isfile(p):
            raise ValueError("folder tidak ditemukan")
        a = _arsip_j(p)
        jenis_arsip = a.jenis
        awalan = (dalam or "").strip("/")
        awalan = awalan + "/" if awalan else ""
        folder, berkas = {}, []
        for nama, uk in a.isi.items():
            if not nama.startswith(awalan):
                continue
            sisa = nama[len(awalan):]
            if "/" in sisa:
                d = sisa.split("/", 1)[0]
                folder[d] = folder.get(d, 0) + 1
            else:
                berkas.append((sisa, uk))
        dasar = rel.split(PEMISAH_ARSIP)[0] + PEMISAH_ARSIP
        for d in sorted(folder, key=str.lower):
            isi.append({"nama": d, "rel": dasar + awalan + d, "jenis": "folder", "jumlah": folder[d]})
        for n, uk in sorted(berkas, key=lambda x: x[0].lower()):
            isi.append({"nama": n, "rel": dasar + awalan + n, "jenis": jelajah_jenis(n), "ukuran": uk})
    induk = None
    if rel.strip("/"):
        if PEMISAH_ARSIP in rel:
            luar, dalam = rel.split(PEMISAH_ARSIP, 1)
            dalam = dalam.strip("/")
            induk = (luar + PEMISAH_ARSIP + dalam.rsplit("/", 1)[0]) if "/" in dalam else (luar + PEMISAH_ARSIP if dalam else luar.rsplit("/", 1)[0] if "/" in luar else "")
        else:
            induk = rel.strip("/").rsplit("/", 1)[0] if "/" in rel.strip("/") else ""
    return {"jalur": rel, "induk": induk, "isi": isi, "arsip": jenis_arsip}


def jelajah_data(pr, rel):
    """Isi mentah berkas (dari disk atau dari dalam arsip)."""
    p, dalam = _jelajah_path(pr, rel)
    if dalam is None:
        with open(p, "rb") as f:
            return f.read()
    a = _arsip_j(p)
    data = a.baca(dalam.strip("/"))
    if a.jenis == "XP3" and getattr(pr, "engine", "") == "KIRIKIRI":
        data = _xp3_buka_samaran(pr, p, dalam.strip("/"), data)
    return data


_TANDA_BERKAS_POLOS = (b"\x89PNG", b"TLG", b"\xff\xd8\xff", b"BM", b"RIFF", b"GIF8", b"OggS", b"ID3", b"\xff\xfe",
                       b"\xfe\xfe", b"\xef\xbb\xbf", b"XYZ1", b"PSB", b"PIMG")
_XP3_ADLER = {}


def _xp3_buka_samaran(pr, path, nama, data):
    """Isi XP3 yang disamarkan XOR oleh game (tercatat saat Ambil teks: xp3_kunci.json, aturannya dikenali) dibuka
    supaya gambar di dalam arsip bisa dilihat/diterjemahkan. Isi yang sudah berbentuk berkas biasa dibiarkan."""
    if not data or data.startswith(_TANDA_BERKAS_POLOS):
        return data
    try:
        f_k, f_a = os.path.join(pr.kerja, "xp3_kunci.json"), os.path.join(pr.kerja, "xp3_adler.json")
        if not os.path.exists(f_k):
            return data
        aturan = kiri_kenali_samaran(baca_json(f_k), baca_json(f_a) if os.path.exists(f_a) else {})
        if not aturan:
            return data
        mt = os.path.getmtime(path)
        lama = _XP3_ADLER.get(path)
        if not lama or lama[0] != mt:
            adl = {}
            with open(path, "rb") as fh:
                xp3_indeks(fh, adl)
            if len(_XP3_ADLER) >= 8:
                _XP3_ADLER.pop(next(iter(_XP3_ADLER)))
            _XP3_ADLER[path] = lama = (mt, adl)
        h = lama[1].get(nama)
        if h is None:
            return data
        k = aturan[2](h) & 0xFF
        buka = bytes(x ^ k for x in data)
        return buka if buka.startswith(_TANDA_BERKAS_POLOS) else data
    except Exception:
        catat_galat_diam()
        return data


def _kunci_mv_tebak(pr):
    """Kunci MV/MZ dari System.json; bila tidak ada, ditebak dari kepala PNG terenkripsi mana pun."""
    k = _kunci_mv(pr)
    if k:
        return k
    kepala_png = bytes.fromhex("89504E470D0A1A0A0000000D49484452")
    for r, _, fs in os.walk(_jelajah_akar(pr)):
        for f in fs:
            if f.lower().endswith((".rpgmvp", ".png_")):
                with open(os.path.join(r, f), "rb") as g:
                    b = g.read(32)
                if len(b) == 32:
                    return bytes(x ^ y for x, y in zip(b[16:32], kepala_png))
    return None


def _jenis_isi(b):
    """Tebak isi dari tanda tangan biner -> (jenis, ekstensi, nama format) atau None."""
    tanda = [(b"\x89PNG", "gambar", ".png", "PNG"), (b"\xff\xd8\xff", "gambar", ".jpg", "JPEG"), (b"GIF8", "gambar", ".gif", "GIF"),
             (b"BM", "gambar", ".bmp", "BMP"), (b"DDS ", "gambar", ".dds", "DDS"), (b"XYZ1", "gambar", ".xyz", "XYZ (RPG Maker 2000/2003)"),
             (b"TLG", "gambar", ".tlg", "TLG (KiriKiri)"), (b"OggS", "audio", ".ogg", "Ogg"), (b"ID3", "audio", ".mp3", "MP3"),
             (b"\xff\xfb", "audio", ".mp3", "MP3"), (b"\xff\xf3", "audio", ".mp3", "MP3"), (b"fLaC", "audio", ".flac", "FLAC"),
             (b"MThd", "audio", ".mid", "MIDI"), (b"\x1aE\xdf\xa3", "video", ".webm", "WebM")]
    for t, j, e, n in tanda:
        if b.startswith(t):
            return j, e, n
    if b[:4] == b"RIFF" and b[8:12] == b"WEBP":
        return "gambar", ".webp", "WebP"
    if b[:4] == b"RIFF" and b[8:12] == b"WAVE":
        return "audio", ".wav", "WAV"
    if b[4:8] == b"ftyp":
        return ("audio", ".m4a", "M4A") if b[8:11] in (b"M4A", b"M4B") else ("video", ".mp4", "MP4")
    return None


def _teks_dari(b):
    if b.startswith(b"\xef\xbb\xbf"):
        return b[3:].decode("utf-8", "replace")
    if b.startswith((b"\xff\xfe", b"\xfe\xff")):
        return b.decode("utf-16", "replace")
    for enc in ("utf-8", "cp932", "gbk"):
        try:
            return b.decode(enc)
        except UnicodeDecodeError:
            pass
    return None


def _mirip_teks(t):
    if t is None:
        return False
    s = t[:4000]
    if not s:
        return True
    buruk = sum(1 for c in s if (ord(c) < 32 and c not in "\r\n\t") or c == "�")
    return buruk / len(s) < 0.02


def jelajah_urai(pr, nama, b):
    """Ubah isi berkas game ke bentuk yang bisa dilihat. -> dict:
    {"jenis": gambar|audio|video|teks|data, "format", "gambar": PIL.Image?, "audio": (bytes, ekstensi)?, "teks"?, "catatan"?}"""
    n = nama.lower()
    # aset terenkripsi RPG Maker MV/MZ
    if b[:5] == b"RPGMV" or n.endswith(tuple(EKS_ENKRIP_MV)):
        kunci = _kunci_mv_tebak(pr)
        if not kunci:
            return {"jenis": "data", "format": "Aset RPG Maker MV/MZ terenkripsi", "catatan": "Kunci enkripsi tidak ditemukan."}
        isi = mv_buka_aset(b, kunci)
        hasil = jelajah_urai(pr, os.path.splitext(n)[0] + EKS_ENKRIP_MV.get(os.path.splitext(n)[1], ""), isi)
        hasil["format"] = "RPG Maker MV/MZ terenkripsi → " + hasil.get("format", "?")
        return hasil
    # tekstur Godot: PNG/WebP di dalam .ctex/.stex
    if b[:4] in (b"GST2", b"GDST") or n.endswith((".ctex", ".stex")):
        for tanda in (b"\x89PNG", b"RIFF"):
            i = b.find(tanda, 0, 512)
            if i >= 0:
                hasil = jelajah_urai(pr, n + ".bin", b[i:])
                hasil["format"] = "Tekstur Godot → " + hasil.get("format", "?")
                return hasil
        return {"jenis": "data", "format": "Tekstur Godot (terkompresi GPU)", "catatan": "Format tekstur ini belum bisa ditampilkan."}
    if b[:4] == b"TLG0" or b[:6] in (b"TLG5.0", b"TLG6.0"):
        return {"jenis": "gambar", "format": "TLG (KiriKiri)", "gambar": tlg_baca(b)}
    if b[:4] == b"XYZ1":
        return {"jenis": "gambar", "format": "XYZ (RPG Maker 2000/2003)", "gambar": xyz_baca(b)}
    t = _jenis_isi(b)
    if t and t[0] == "gambar":
        try:
            from PIL import Image
            im = Image.open(io.BytesIO(b))
            im.load()
            return {"jenis": "gambar", "format": t[2], "gambar": im}
        except Exception as e:
            return {"jenis": "data", "format": t[2], "catatan": f"Gambar tidak terbaca ({e.__class__.__name__})."}
    if t:
        return {"jenis": t[0], "format": t[2], "audio": (b, t[1])}
    if n.endswith((".tga", ".ico")):
        try:
            from PIL import Image
            im = Image.open(io.BytesIO(b))
            im.load()
            return {"jenis": "gambar", "format": im.format or "gambar", "gambar": im}
        except Exception:
            catat_galat_diam()
    teks = None if n.endswith((".exe", ".dll", ".so", ".dylib", ".bin", ".dat", ".pak", ".pck")) else _teks_dari(b[:2_000_000])
    if _mirip_teks(teks):
        return {"jenis": "teks", "format": "Teks", "teks": teks}
    catatan = None
    if n.endswith((".tlg", ".png", ".jpg", ".ogg", ".txt", ".ks", ".tjs")):
        catatan = "Isinya tidak sesuai ekstensi; kemungkinan terenkripsi khusus oleh game ini."
    return {"jenis": "data", "format": "Biner", "catatan": catatan}


def _hex(b, n=512):
    baris = []
    for i in range(0, min(len(b), n), 16):
        p = b[i:i + 16]
        baris.append(f"{i:06x}  {p.hex(' '):<47}  " + "".join(chr(c) if 32 <= c < 127 else "." for c in p))
    return "\n".join(baris)


def _jelajah_cache(pr):
    d = os.path.join(pr.kerja, "_jelajah")
    os.makedirs(d, exist_ok=True)
    lama = sorted((os.path.getmtime(os.path.join(d, f)), f) for f in os.listdir(d))
    for _, f in lama[:-30]:
        try:
            os.remove(os.path.join(d, f))
        except OSError:
            pass
    return d


def arsip_gambar_bisa_ganti(pr):
    """Jenis arsip yang isinya bisa diganti: RPA/RGSS (game membaca berkas lepas lebih dulu), dan XP3 di game
    KiriKiri (gambar pengganti ditulis ke patch.xp3 buatan kita, yang dibaca KiriKiri/Kirikiroid2 lebih dulu)."""
    eng = getattr(pr, "engine", "")
    return ("RPA", "RGSS") + {"KIRIKIRI": ("XP3",), "ARTEMIS": ("PFS",), "WOLF": ("WOLF",)}.get(eng, ())


def kiri_patch_kita(pr):
    """Nama patch XP3 yang ditulis aplikasi ini untuk game KiriKiri (relatif root), atau None."""
    try:
        f = os.path.join(pr.kerja, "kiri_patch_isi.json")
        return (baca_json(f).get("patch") or None) if os.path.exists(f) else None
    except Exception:
        return None


def _bisa_ganti(pr, rel, hasil):
    """Boleh diganti bila game membaca berkas lepas di jalur itu (berkas lepas, atau arsip RPA/RGSS), atau isi XP3
    game KiriKiri (masuk ke patch buatan kita)."""
    if hasil["jenis"] not in ("gambar", "audio"):
        return False
    if PEMISAH_ARSIP in rel:
        try:
            jenis = _arsip_j(_jelajah_path(pr, rel)[0]).jenis
        except Exception:
            return False
        return jenis in arsip_gambar_bisa_ganti(pr)
    return True


def jelajah_tujuan_ganti(pr, rel):
    """Jalur relatif di dalam game tempat berkas pengganti dipasang saat Inject."""
    if PEMISAH_ARSIP not in rel:
        return rel.strip("/")
    luar, dalam = rel.split(PEMISAH_ARSIP, 1)
    p = _jelajah_path(pr, rel)[0]
    jenis = _arsip_j(p).jenis
    dasar = os.path.dirname(luar.strip("/")) if jenis == "RPA" else ""
    if jenis == "WOLF":
        return wolf_jalur_lepas(luar, dalam)
    if jenis == "XP3" and "/" not in dalam.strip("/"):
        # isi XP3 tanpa folder (mis. bgimage.xp3 berisi title.tlg): diberi folder sesuai nama arsip supaya pengganti
        # punya jalur lengkap (bgimage/title.tlg); patch tetap mendaftarkannya dengan nama tanpa folder
        dasar = os.path.splitext(os.path.basename(luar.strip("/")))[0]
    return (dasar + "/" + dalam.strip("/")).lstrip("/")


def jelajah_buka(pr, rel):
    """Buka satu berkas untuk dilihat. -> dict ringkas + "pratinjau" (path PNG/audio di cache) atau "teks"."""
    b = jelajah_data(pr, rel)
    nama = rel.rsplit("/", 1)[-1].split(PEMISAH_ARSIP)[-1]
    h = jelajah_urai(pr, nama, b)
    out = {"rel": rel, "nama": nama, "ukuran": len(b), "jenis": h["jenis"], "format": h.get("format", ""),
           "catatan": h.get("catatan"), "bisa_ganti": _bisa_ganti(pr, rel, h)}
    tanda = hashlib.md5(rel.encode("utf-8")).hexdigest()[:12]
    if h.get("gambar") is not None:
        im = h["gambar"]
        out["lebar"], out["tinggi"] = im.size
        cache = os.path.join(_jelajah_cache(pr), tanda + ".png")
        im2 = im if im.mode in ("RGB", "RGBA") else im.convert("RGBA")
        im2.save(cache, "PNG")
        out["pratinjau"] = cache
    elif h.get("audio"):
        data, eks = h["audio"]
        cache = os.path.join(_jelajah_cache(pr), tanda + eks)
        with open(cache, "wb") as f:
            f.write(data)
        out["pratinjau"] = cache
    elif h["jenis"] == "teks":
        t = h["teks"]
        out["teks"] = t[:200_000] + ("\n\n… (dipotong, ekspor untuk melihat semuanya)" if len(t) > 200_000 else "")
    else:
        out["hex"] = _hex(b)
    if out["bisa_ganti"]:
        dipasang = os.path.join(folder_gambar(pr), *jelajah_tujuan_ganti(pr, rel).split("/"))
        out["sudah_diganti"] = os.path.isfile(dipasang)
    return out


def jelajah_ekspor(pr, rel):
    """Simpan berkas dalam format umum (gambar -> PNG, audio/teks apa adanya) ke _kerja/<game>/ekspor/. -> path"""
    b = jelajah_data(pr, rel)
    nama = rel.rsplit("/", 1)[-1].split(PEMISAH_ARSIP)[-1]
    h = jelajah_urai(pr, nama, b)
    d = os.path.join(pr.kerja, "ekspor")
    os.makedirs(d, exist_ok=True)
    dasar = os.path.splitext(nama)[0] or "berkas"
    if h.get("gambar") is not None:
        out = os.path.join(d, dasar + ".png")
        im = h["gambar"]
        (im if im.mode in ("RGB", "RGBA") else im.convert("RGBA")).save(out, "PNG")
    elif h.get("audio"):
        data, eks = h["audio"]
        out = os.path.join(d, dasar + eks)
        with open(out, "wb") as f:
            f.write(data)
    elif h["jenis"] == "teks":
        out = os.path.join(d, dasar + ".txt")
        with open(out, "w", encoding="utf-8") as f:
            f.write(h["teks"])
    else:
        out = os.path.join(d, nama)
        with open(out, "wb") as f:
            f.write(b)
    return out


def jelajah_ekspor_folder(pr, rel, batas=3000):
    """Ekspor semua berkas yang bisa dibuka di satu folder (termasuk subfolder) ke satu ZIP. -> (path, jumlah)"""
    antre, hasil = [rel], []
    while antre and len(hasil) < batas:
        d = jelajah_daftar(pr, antre.pop(0))
        for x in d["isi"]:
            if x["jenis"] == "folder":
                antre.append(x["rel"])
            elif x["jenis"] in ("gambar", "audio", "teks"):
                hasil.append(x["rel"])
    nama = (rel.replace(PEMISAH_ARSIP, "_").strip("/").replace("/", "_") or os.path.basename(_jelajah_akar(pr))) or "game"
    dz = os.path.join(pr.kerja, "ekspor")
    os.makedirs(dz, exist_ok=True)
    path = os.path.join(dz, re.sub(r"[^\w.-]+", "_", nama) + ".zip")
    n = 0
    with zipfile.ZipFile(path + ".tmp", "w", zipfile.ZIP_DEFLATED) as z:
        for r in hasil[:batas]:
            try:
                b = jelajah_data(pr, r)
                h = jelajah_urai(pr, r.rsplit("/", 1)[-1].split(PEMISAH_ARSIP)[-1], b)
            except Exception:
                continue
            dalam = r[len(rel):].replace(PEMISAH_ARSIP, "/").strip("/") or r.rsplit("/", 1)[-1]
            akar_n = os.path.splitext(dalam)[0]
            if h.get("gambar") is not None:
                buf = io.BytesIO()
                im = h["gambar"]
                (im if im.mode in ("RGB", "RGBA") else im.convert("RGBA")).save(buf, "PNG")
                z.writestr(akar_n + ".png", buf.getvalue())
            elif h.get("audio"):
                z.writestr(akar_n + h["audio"][1], h["audio"][0])
            elif h["jenis"] == "teks":
                z.writestr(akar_n + ".txt", h["teks"].encode("utf-8"))
            else:
                continue
            n += 1
    os.replace(path + ".tmp", path)
    return path, n


def kode_format_asli(pr, asli, h, im, catatan=None):
    """Gambar baru (PIL) -> bytes berformat sama dengan berkas asli game (ukuran disamakan, MV dienkripsi ulang,
    TLG5, XYZ, JPEG/WebP/BMP/PNG). h = hasil jelajah_urai(berkas asli)."""
    catatan = catatan if catatan is not None else []
    uk = h["gambar"].size
    if im.size != uk:
        mode = SET.get("gambar_ukuran", "pad")
        im = sesuaikan_ukuran(im, uk[0], uk[1], "resize" if mode in ("paksa", "otomatis", "resize") else ("pad" if mode == "mati" else mode))
        catatan.append(f"ukuran disamakan ke {uk[0]}x{uk[1]}")
    fmt = h.get("format", "")
    buf = io.BytesIO()
    if "TLG" in fmt:
        data = tlg5_tulis(im)
    elif "XYZ" in fmt:
        data = xyz_tulis(im)
    elif "JPEG" in fmt:
        im.convert("RGB").save(buf, "JPEG", quality=95)
        data = buf.getvalue()
    elif "WebP" in fmt:
        im.save(buf, "WEBP", lossless=True)
        data = buf.getvalue()
    elif "BMP" in fmt:
        im.convert("RGB").save(buf, "BMP")
        data = buf.getvalue()
    else:
        if im.mode not in ("RGB", "RGBA"):
            im = im.convert("RGBA")
        im.save(buf, "PNG")
        data = buf.getvalue()
    if asli[:5] == b"RPGMV":
        data = mv_kunci_aset(data, asli[:16], _kunci_mv_tebak(pr))
        catatan.append("dienkripsi ulang seperti aslinya")
    return data


def jelajah_ganti(pr, rel, sumber):
    """Pasang berkas suntingan (PNG/JPG/OGG biasa) menggantikan berkas game: diubah ke format aslinya
    (dienkripsi ulang MV/MZ, XYZ, TLG, dsb), disamakan ukurannya, lalu ditaruh di folder gambar pengganti
    sehingga ikut dipasang saat Inject. -> {"tujuan", "catatan"}"""
    from PIL import Image
    asli = jelajah_data(pr, rel)
    nama = rel.rsplit("/", 1)[-1].split(PEMISAH_ARSIP)[-1]
    h = jelajah_urai(pr, nama, asli)
    if not _bisa_ganti(pr, rel, h):
        raise ValueError("Berkas ini tidak bisa diganti (game tidak membaca berkas lepas untuk arsip ini, atau jenisnya bukan gambar/audio).")
    with open(sumber, "rb") as f:
        baru = f.read()
    catatan = []
    if h["jenis"] == "gambar":
        im = Image.open(io.BytesIO(baru))
        im.load()
        data = kode_format_asli(pr, asli, h, im, catatan)
    else:
        t = _jenis_isi(baru)
        harus = h["audio"][1] if h.get("audio") else None
        if not t or t[1] != harus:
            raise ValueError(f"Berkas pengganti harus berformat sama dengan aslinya ({(harus or '?').lstrip('.').upper()}).")
        data = baru
        if asli[:5] == b"RPGMV":
            data = mv_kunci_aset(data, asli[:16], _kunci_mv_tebak(pr))
            catatan.append("dienkripsi ulang seperti aslinya")
    tujuan = os.path.join(folder_gambar(pr), *jelajah_tujuan_ganti(pr, rel).split("/"))
    os.makedirs(os.path.dirname(tujuan), exist_ok=True)
    tulis_atomik(tujuan, data)
    return {"tujuan": tujuan, "catatan": catatan}


def jelajah_batal_ganti(pr, rel):
    tujuan = os.path.join(folder_gambar(pr), *jelajah_tujuan_ganti(pr, rel).split("/"))
    if os.path.isfile(tujuan):
        os.remove(tujuan)
        return True
    return False


def aksi_jelajah(pr):
    """Penjelajah berkas versi teks: masuk folder/arsip, buka berkas -> simpan ke ekspor/ atau ganti."""
    rel = ""
    while True:
        try:
            d = jelajah_daftar(pr, rel)
        except Exception as e:
            print(f"  Tidak bisa dibuka: {e}")
            rel = ""
            continue
        print(f"\n== {rel or '(folder game)'} ==" + (f"  [arsip {d['arsip']}]" if d["arsip"] else ""))
        isi = d["isi"][:300]
        for i, x in enumerate(isi, 1):
            ket = "folder" if x["jenis"] == "folder" else f"{x['jenis']}, {fmt_ukuran(x.get('ukuran', 0))}"
            print(f"  {i:3}. {x['nama']}  ({ket})")
        if len(d["isi"]) > len(isi):
            print(f"  ... {len(d['isi']) - len(isi)} lainnya tidak ditampilkan")
        p = tanya("Nomor | .. = naik | z = simpan semua isi folder ini (ZIP) | 0 = selesai", "0").strip().lower()
        if p in ("0", ""):
            return
        if p == "..":
            rel = d["induk"] or ""
            continue
        if p == "z":
            path, n = jelajah_ekspor_folder(pr, rel)
            print(f"  {n} berkas disimpan ke {path}")
            continue
        if not p.isdigit() or not 1 <= int(p) <= len(isi):
            continue
        x = isi[int(p) - 1]
        if x["jenis"] in ("folder", "arsip"):
            rel = x["rel"]
            continue
        try:
            h = jelajah_buka(pr, x["rel"])
        except Exception as e:
            print(f"  Tidak bisa dibuka: {e}")
            continue
        print(f"  {h['nama']}: {h['format']}, {fmt_ukuran(h['ukuran'])}" + (f", {h['lebar']}x{h['tinggi']} px" if h.get("lebar") else ""))
        if h.get("catatan"):
            print("  " + h["catatan"])
        if h.get("teks"):
            print(textwrap.indent(h["teks"][:1500], "    | "))
        pil = tanya("s = simpan ke format umum" + (" | g = ganti dengan berkas suntingan" if h["bisa_ganti"] else "") + " | Enter = kembali", "").strip().lower()
        if pil == "s":
            print(f"  Disimpan: {jelajah_ekspor(pr, x['rel'])}")
        elif pil == "g" and h["bisa_ganti"]:
            src = tanya("Path berkas pengganti (PNG/JPG, atau audio berformat sama)", "").strip().strip('"')
            if src and os.path.isfile(src):
                r = jelajah_ganti(pr, x["rel"], src)
                print(f"  Pengganti siap di {r['tujuan']}" + (f" ({', '.join(r['catatan'])})" if r["catatan"] else "") + ". Jalankan Inject (3).")
            else:
                print("  Berkas tidak ditemukan.")


def jalankan_pilihan(pr, p):
    """Jalankan satu pilihan menu game. -> 'ganti' / 'keluar' / None. Dipakai menu teks & aplikasi Android."""
    p = p.strip().upper()
    if p == "1":
        aksi_ekstrak(pr)
    elif p == "2":
        terjemah(pr)
    elif p == "3":
        menu_inject(pr)
        if dari_apk(pr) and tanya("Kemas APK sekarang? (y/n)", "n").lower().startswith("y"):
            aksi_kemas_apk(pr)
    elif p == "P":
        poles_terjemahan(pr)
    elif p in ("Q", "QU"):
        jalankan_qc(pr, ulang=(p == "QU"))
    elif p == "3G":
        inject_gambar(pr)
        if dari_apk(pr) and tanya("Kemas APK sekarang? (y/n)", "n").lower().startswith("y"):
            aksi_kemas_apk(pr)
    elif p == "K" and dari_apk(pr):
        aksi_kemas_apk(pr)
    elif p == "KU" and dari_apk(pr):
        aksi_kemas_apk(pr, uji_asli=True)
    elif p == "W" and pr.engine in MESIN_WEB and not dari_apk(pr):
        aksi_apk_web(pr)
    elif p == "W" and pr.engine == "RM2K" and not dari_apk(pr):
        aksi_apk_easyrpg(pr)
    elif p == "15":
        aksi_kompres(pr)
    elif p == "17":
        aksi_save_helper(pr)
    elif p == "G" and pr.engine == "KIRIKIRI":
        aksi_buka_galeri_kiri(pr)
    elif p == "18":
        lap = ringkas_qa_sebelum_inject(pr)
        if lap and not any(lap["ringkasan"].values()):
            print("  [QA] tidak ada temuan. Siap di-inject.")
        if tanya("Audit gaya bahasa dengan AI juga (kata ganti, kalimat kaku; memakai kuota)? (y/n)", "n").lower().startswith("y"):
            audit_gaya_ai(pr)
    elif p in ("?", "H"):
        tampil_panduan(pr)
    elif p == "E":
        tampil_panduan_editor(pr)
    elif p == "A":
        jalankan_semua(pr)
    elif p == "M":
        path = tanya("Path file log (kosong = cari otomatis di Download/NgertiGame)", "").strip().strip('"')
        pulihkan_dari_log(pr, path or None)
    elif p == "4":
        menu_pulihkan(pr)
    elif p == "5":
        menu_pengaturan()
    elif p == "6":
        aksi_status(pr)
    elif p == "7":
        aksi_reset(pr)
    elif p == "8":
        return "ganti"
    elif p == "9":
        aksi_kamus(pr)
    elif p == "10":
        aksi_istilah(pr)
    elif p == "11":
        cek_ai()
    elif p == "12":
        aksi_tinjau(pr)
    elif p == "13":
        aksi_gambar(pr)
    elif p == "13a":
        gambar_ai(pr)
    elif p == "14":
        if pr.engine == "RGSS":
            rgss_cakupan(pr)
        else:
            print("Cek cakupan saat ini khusus RPG Maker XP/VX/VX Ace.")
    elif p == "16":
        aksi_jelajah(pr)
    elif p == "0":
        return "keluar"
    return None


def jalankan_menu(pr):
    while True:
        st, sorot = status_game(pr)
        print()
        apk = dari_apk(pr)
        UI.menu(f"{pr.nama}  [{NAMA_MESIN.get(pr.engine, pr.engine)}{' ' + pr.varian if pr.varian else ''}]", [
            ("Langkah utama", [
                ("1", "Ambil teks dari game (Ekstrak)", "", "Membaca semua kalimat game ke folder teks/. Aman, game belum diubah."),
                ("2", "Terjemahkan dengan AI", "", "Bisa dihentikan kapan saja (Ctrl+C); lanjut lagi dari posisi terakhir."),
                ("P", "Poles terjemahan", "", "Rapikan salah ketik, kalimat janggal & istilah tanpa menerjemahkan ulang."),
                ("Q", "QC terjemahan (cek mutu AI)", "", "Ulangi cek kualitas tanpa menerjemahkan ulang; QU = dari awal."),
                ("3", "Masukkan terjemahan ke game (Inject)", "", "File asli dicadangkan dulu; bisa dibatalkan lewat menu 4."),
                ("A", "Kerjakan semua otomatis (1 -> 2 -> 3" + (" -> K)" if apk else ")"))]),
            ("Periksa hasil", [
                ("6", "Lihat kemajuan & hasil"),
                ("E", "Cara memperbaiki terjemahan dengan editor.html"),
                ("10", "Istilah wajib & cek mutu terjemahan"),
                ("9", "Kamus (terjemahan yang dipakai ulang)"),
                ("12", "Tinjau teks berisiko (komentar/script/plugin)"),
                ("13", "Terjemahkan tulisan di gambar: pilih folder, pindai AI, cek & edit, buat"),
                ("14", "Cari kalimat yang belum terambil (RPG Maker XP/VX/Ace)"),
                ("16", "Penjelajah berkas game (TLG, XYZ, MV terenkripsi, arsip XP3/RPA/RGSS/PCK)"),
                ("18", "Asisten QA: audit lokal sebelum Inject (laporan_qa.json)"),
                ("17", "Alat uji save (gold, switch, pindah peta; galeri KiriKiri; debug Ren'Py)")]),
            ("Android", ([("K", "Buat APK hasil terjemahan", "", "APK baru + tanda tangan, siap dipasang.")] if apk else []) +
                        ([("W", "Buat APK Android dari game PC", "", "Game HTML5 jadi aplikasi Android sendiri, siap dipasang.")]
                         if pr.engine in MESIN_WEB and not apk else []) +
                        ([("W", "Buat APK Android (plugin EasyRPG)", "", "RPG Maker 2000/2003 jadi aplikasi Android sendiri; plugin diunduh sekali.")]
                         if pr.engine == "RM2K" and not apk else []) +
                        ([("G", "Buka galeri (Kirikiroid2)", "", "Buka CG/adegan di save datasu.ksd game ini; save dicadangkan dulu.")]
                         if pr.engine == "KIRIKIRI" else []) +
                        [("15", "Kecilkan ukuran game (gambar/audio/video)", "", "Tanpa menghapus file; kualitas turun maks 25%.")]),
            ("Kalau ada masalah", [
                ("4", "Pulihkan / batalkan perubahan pada game", "bahaya", "Kembalikan game ke sebelum Inject, sebagian atau semua."),
                ("M", "Game macet / crash? Baca log & perbaiki otomatis", "", "Log ditulis APK hasil sendiri ke Download/NgertiGame."),
            ] + ([("KU", "Tes APK tanpa terjemahan", "", "APK asli dikemas ulang saja: game macet karena terjemahan atau karena dikemas ulang?")]
                 if apk else []) + [
                ("7", "Hapus semua terjemahan (mulai ulang)", "bahaya")]),
            ("Lainnya", [("5", "Pengaturan (API key AI, dll)"), ("11", "Cek koneksi AI (key, model, kuota)"),
                         ("?", "Panduan singkat untuk pemula"), ("8", "Ganti game"), ("0", "Keluar")]),
        ], status=st, sorot=sorot, kaki="Ketik nomor/huruf lalu Enter. Langkah yang disarankan ditandai ▶.")
        p = tanya("Pilih", "6").upper()
        try:
            h = jalankan_pilihan(pr, p)
            if h:
                return h
        except KeyboardInterrupt:
            print("\n(dibatalkan)")
        except Exception as e:
            print(f"\n[ERROR] {e.__class__.__name__}: {e}")
            if os.environ.get("PENERJEMAH_DEBUG"):
                raise


def main():
    import argparse
    ap = argparse.ArgumentParser(description="Penerjemah game terpadu")
    ap.add_argument("--game", help="nama folder game (tanpa menu)")
    ap.add_argument("--aksi", choices=["ekstrak", "terjemah", "inject", "semua", "pulihkan", "status", "kemas", "cek_apk"])
    ap.add_argument("--tes", action="store_true", help="mode uji tanpa internet (terjemahan palsu)")
    a = ap.parse_args()
    if a.tes:
        os.environ["PENERJEMAH_TES"] = "1"
    os.makedirs(KERJA, exist_ok=True)
    muat_pengaturan()
    if not os.path.exists(FILE_SET):
        simpan_pengaturan()
    UI.kotak("PENERJEMAH GAME TERPADU", [f"versi {VERSI} | python {sys.version.split()[0]}", "RPG Maker | TyranoScript | Ren'Py | KiriKiri | Godot | Unity | APK"])
    if a.game and a.aksi:
        g = os.path.join(ROOT, a.game)
        if not os.path.exists(g):
            g = cari_folder_game(a.game) or g
        if a.aksi == "cek_apk":
            tampil_cek_apk(apk_cek(g))
            return
        if os.path.isfile(g) and g.lower().endswith(EKS_APK):
            g = alur_apk(g)
            if not g:
                return
        pr = siapkan_game(g)
        if a.aksi == "semua":
            jalankan_semua(pr, tanya_kemas=False)
            return
        {"ekstrak": aksi_ekstrak, "terjemah": terjemah, "inject": aksi_inject, "pulihkan": aksi_pulihkan,
         "status": aksi_status, "kemas": aksi_kemas_apk}.get(a.aksi, jalankan_semua)(pr)
        return
    while True:
        h = pilih_game()
        if not h:
            return
        folder, baru = h
        if not folder:
            continue
        try:
            pr = siapkan_game(folder)
        except Exception as e:
            print(f"[ERROR] {e}")
            continue
        if baru and tanya("Jalankan semua sekarang (ekstrak -> terjemah -> inject -> kemas APK)? (y/n)",
                          "n").lower().startswith("y"):
            try:
                jalankan_semua(pr)
            except KeyboardInterrupt:
                print("\n(dibatalkan)")
        if jalankan_menu(pr) == "keluar":
            return


