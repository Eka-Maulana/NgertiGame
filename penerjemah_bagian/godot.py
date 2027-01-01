# Bagian dari penerjemah.py (godot). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
# ==========================================================
# GODOT 3.x / 4.x  (.pck, .pck di dalam .exe, atau file lepas di folder assets APK)
# Teks: tabel terjemahan bawaan (.translation), scene (.scn/.tscn), resource (.res/.tres), file dialog
# (Dialogic .dtl/.json, Dialogue Manager .dialogue, Ink .json, JSON lain), skrip .gd teks (string di tr(), properti
# teks, add_item, kunci kamus teks; string lain dinilai AI pemilah), juga skrip terkompilasi .gdc yang tidak terenkripsi (godot_skrip.py).
# Inject: file pengganti dimasukkan ke .pck yang dibangun ulang dari salinan ASLI (atau file lepas ditimpa).
# ==========================================================
KODE_GODOT = re.compile(r"\[/?[A-Za-z_][^\[\]\n]{0,80}\]|\{\{?[^{}\n]{0,60}\}?\}|%[-+ 0-9.]*[sdifcxXo]|%%|\$\w+")
GD_MAGIC = b"GDPC"
PROP_UI_GODOT = {"text", "tooltip_text", "hint_tooltip", "placeholder_text", "dialog_text", "window_title", "title",
                 "bbcode_text", "ok_button_text", "cancel_button_text"}
EKS_DIALOG_GODOT = (".dtl", ".dialogue")
RE_PROP_ITEM_GODOT = re.compile(r"(?:popup/)?item_\d+/text|tab_\d+/title|items")


def gd_prop_ui(prop):
    """Properti node yang berisi teks tampilan: text, tooltip, judul, plus item OptionButton/ItemList/PopupMenu
    (Godot 4: popup/item_N/text, item_N/text; Godot 3: larik items) dan judul tab (tab_N/title)."""
    return prop in PROP_UI_GODOT or bool(RE_PROP_ITEM_GODOT.fullmatch(prop or ""))

_SMAZ = (' |the|e|t|a|of|o|and|i|n|s|e |r| th| t|in|he|th|h|he |to|\r\n|l|s |d| a|an|er|c| o|d |on| of|re|of '
         '|t |, |is|u|at|   |n |or|which|f|m|as|it|that|\n|was|en|  | w|es| an| i|\r|f |g|p|nd| s|nd |ed |w|e'
         'd|http://|for|te|ing|y |The| c|ti|r |his|st| in|ar|nt|,| to|y|ng| h|with|le|al|to |b|ou|be|were| b|'
         'se|o |ent|ha|ng |their|"|hi|from| f|in |de|ion|me|v|.|ve|all|re |ri|ro|is |co|f t|are|ea|. |her| m|'
         'er | p|es |by|they|di|ra|ic|not|s, |d t|at |ce|la|h |ne|as |tio|on |n t|io|we| a |om|, a|s o|ur|li|'
         'll|ch|had|this|e t|g |e\r\n| wh|ere| co|e o|a |us| d|ss|\n\r\n|\r\n\r|="| be| e|s a|ma|one|t t|or |'
         'but|el|so|l |e s|s,|no|ter| wa|iv|ho|e a| r|hat|s t|ns|ch |wh|tr|ut|/|have|ly |ta| ha| on|tha|-| l|'
         'ati|en |pe| re|there|ass|si| fo|wa|ec|our|who|its|z|fo|rs|>|ot|un|<|im|th |nc|ate|><|ver|ad| we|ly|'
         'ee| n|id| cl|ac|il|</|rt| wi|div|e, | it|whi| ma|ge|x|e c|men|.com').split("|")
_SMAZ_B = [x.encode("latin-1") for x in _SMAZ]


def smaz_buka(b):
    out, i = bytearray(), 0
    while i < len(b):
        c = b[i]
        if c == 254:
            out.append(b[i + 1])
            i += 2
        elif c == 255:
            n = b[i + 1] + 1
            out += b[i + 2:i + 2 + n]
            i += 2 + n
        else:
            out += _SMAZ_B[c]
            i += 1
    return bytes(out)


def gd_hash(s, d=0):
    """Fungsi hash tabel terjemahan Godot (OptimizedTranslation / PHashTranslation)."""
    if d == 0:
        d = 0x1000193
    for ch in s.encode("utf-8"):
        if ch >= 0x80:
            ch = ch - 256           # char bertanda (signed) seperti di C++
        d = ((d * 0x1000193) & 0xFFFFFFFF) ^ (ch & 0xFFFFFFFF)
    return d & 0xFFFFFFFF


def _gd_bagian_exe(f, n):
    """Letak bagian bernama 'pck' di kepala .exe (PE) atau ELF. -> (jenis, posisi catatan, awal, ukuran) | None"""
    f.seek(0)
    b = f.read(4096)
    try:
        if b[:2] == b"MZ":
            pe = struct.unpack_from("<I", b, 0x3C)[0]
            f.seek(pe)
            b = f.read(4096)
            if b[:4] != b"PE\0\0":
                return None
            jml, opt = struct.unpack_from("<H", b, 6)[0], struct.unpack_from("<H", b, 20)[0]
            for i in range(jml):
                q = 24 + opt + i * 40
                if b[q:q + 8].rstrip(b"\0") == b"pck":
                    uk, ofs = struct.unpack_from("<II", b, q + 16)
                    return "pe", pe + q, ofs, uk
        elif b[:4] == b"\x7fELF":
            b64 = b[4] == 2
            sh = struct.unpack_from("<Q", b, 0x28)[0] if b64 else struct.unpack_from("<I", b, 0x20)[0]
            esz, jml, nm = struct.unpack_from("<3H", b, 0x3A if b64 else 0x2E)
            f.seek(sh)
            t = f.read(esz * jml)

            def cat(i):
                return struct.unpack_from("<QQ", t, i * esz + 24) if b64 else struct.unpack_from("<II", t, i * esz + 16)
            f.seek(cat(nm)[0])
            st = f.read(cat(nm)[1])
            for i in range(jml):
                k = struct.unpack_from("<I", t, i * esz)[0]
                if st[k:k + 4] == b"pck\0":
                    return "elf64" if b64 else "elf32", sh + i * esz, *cat(i)
    except (struct.error, IndexError, OSError, ValueError):
        pass
    return None


def gd_pck_tertanam(f, n):
    """PCK yang menempel di program: dicari dari ekor file, lalu dari bagian 'pck' (program yang ditandatangani punya data
    lain sesudahnya). -> (awal, akhir termasuk ekor 12 byte)"""
    if n >= 32:
        f.seek(n - 12)
        ekor = f.read(12)
        if ekor[8:] == GD_MAGIC:
            awal = n - 12 - struct.unpack("<Q", ekor[:8])[0]
            if awal < 0:
                raise ValueError("PCK tertanam rusak")
            f.seek(awal)
            if f.read(4) != GD_MAGIC:
                raise ValueError("PCK tertanam tidak ditemukan")
            return awal, n
        bg = _gd_bagian_exe(f, n)
        if bg and bg[2] + 32 < n:
            for geser in range(8):
                f.seek(bg[2] + geser)
                if f.read(4) == GD_MAGIC:
                    return bg[2] + geser, min(n, bg[2] + bg[3])
    raise ValueError("bukan PCK Godot")


def gd_pck_bagian(o, src, awal, ukuran):
    """Catatan bagian 'pck' di kepala program ikut disesuaikan dengan ukuran PCK baru (Windows menolak .exe yang bagiannya
    melewati akhir file)."""
    src.seek(0, 2)
    bg = _gd_bagian_exe(src, src.tell())
    if not bg or not 0 <= awal - bg[2] < 8:
        return
    ukuran += awal - bg[2]
    jenis, pos = bg[0], bg[1]
    akhir = o.tell()
    if jenis == "pe":
        o.seek(pos + 16)
        o.write(struct.pack("<I", ukuran))
    elif jenis == "elf64":
        o.seek(pos + 32)
        o.write(struct.pack("<Q", ukuran))
    else:
        o.seek(pos + 20)
        o.write(struct.pack("<I", ukuran))
    o.seek(akhir)


class Pck:
    """Arsip PCK Godot (berdiri sendiri, atau menempel di akhir .exe/.x86_64)."""

    def __init__(self, path):
        self.path, self.files, self.terenkripsi = path, {}, False
        with open(path, "rb") as f:
            f.seek(0, 2)
            n = f.tell()
            f.seek(0)
            awal = 0
            self.sesudah = 0                                 # byte lain sesudah PCK tertanam (tanda tangan digital .exe)
            if f.read(4) != GD_MAGIC:
                awal, akhir = gd_pck_tertanam(f, n)
                self.sesudah = n - akhir
                f.seek(awal + 4)
            self.awal, self.ukuran_file = awal, n
            self.versi, mj, mn, pt = struct.unpack("<4I", f.read(16))
            self.godot = (mj, mn, pt)
            self.flags, self.base, self.dir_ofs = 0, 0, 0
            if self.versi not in (1, 2, 3, 4):
                raise ValueError(f"format PCK versi {self.versi} belum didukung")
            if self.versi >= 2:
                self.flags, self.base = struct.unpack("<IQ", f.read(12))
            if self.versi >= 3:
                self.dir_ofs = struct.unpack("<Q", f.read(8))[0]
            self.renggang = bool(self.flags & 4) and self.versi >= 3    # assets.sparsepck Android: isi ada di file lepas
            if self.flags & 1:
                self.terenkripsi = True
                return
            if self.versi >= 3:
                f.seek(awal + self.dir_ofs)
            else:
                f.read(64)
            if self.versi >= 3 or (self.versi == 2 and (self.flags & 2)):
                dasar = awal + self.base
            elif self.versi == 2:
                dasar = self.base if self.base >= awal else awal + self.base
            else:
                dasar = 0
            jml = struct.unpack("<I", f.read(4))[0]
            if jml > n // 32 + 1:
                raise ValueError("daftar file PCK rusak")
            for _ in range(jml):
                sl = struct.unpack("<I", f.read(4))[0]
                nama = f.read(sl).rstrip(b"\0").decode("utf-8", "replace")
                ofs, ukuran = struct.unpack("<QQ", f.read(16))
                md5 = f.read(16)
                fl = struct.unpack("<I", f.read(4))[0] if self.versi >= 2 else 0
                if not self.renggang and not fl & 2 and dasar + ofs + ukuran > n:
                    raise ValueError("PCK terpotong")
                self.files[nama] = [dasar + ofs, ukuran, md5, fl]
            self.akhir_dir = f.tell()

    @staticmethod
    def rel(nama):
        return nama[6:] if nama.startswith("res://") else nama

    def daftar(self):
        return {self.rel(k): k for k, v in self.files.items() if not v[3] & 6}

    def jalur_renggang(self, nama):
        return os.path.join(os.path.dirname(getattr(self, "lokasi", self.path)), *self.rel(nama).split("/"))

    def baca(self, nama):
        ofs, ukuran, _, fl = self.files[nama]
        if fl & 1:
            raise ValueError("file terenkripsi")
        if self.renggang:
            with open(self.jalur_renggang(nama), "rb") as f:
                return f.read()
        with open(self.path, "rb") as f:
            f.seek(ofs)
            return f.read(ukuran)

    def tulis_ulang(self, tujuan, ganti):
        """Bangun PCK baru: semua file disalin dari arsip ini, kecuali yang ada di 'ganti' {nama_asli: bytes}."""
        import hashlib
        tmp = tujuan + ".tmp"
        urut = list(self.files.items())
        ratakan = 32 if self.versi >= 2 else 16
        pad = lambda n, a: (a - n % a) % a
        with open(self.path, "rb") as src, open(tmp, "wb") as o:
            if self.awal:
                src.seek(0)
                sisa = self.awal
                while sisa:
                    blok = src.read(min(sisa, 1 << 20))
                    o.write(blok)
                    sisa -= len(blok)
            mulai = o.tell()
            ukuran_isi = {k: (len(ganti[k]) if k in ganti else v[1]) for k, v in urut}

            def tulis_dir(posisi):
                for k, v in urut:
                    b = k.encode("utf-8")
                    p = pad(len(b), 4)
                    o.write(struct.pack("<I", len(b) + p) + b + b"\0" * p)
                    o.write(struct.pack("<QQ", posisi[k], ukuran_isi[k]))
                    o.write(hashlib.md5(ganti[k]).digest() if k in ganti else v[2])
                    if self.versi >= 2:
                        o.write(struct.pack("<I", v[3]))

            def tulis_isi():
                if self.renggang:
                    return
                for k, v in urut:
                    o.write(b"\0" * pad(o.tell() - mulai, ratakan))
                    if k in ganti:
                        o.write(ganti[k])
                    else:
                        src.seek(v[0])
                        sisa = v[1]
                        while sisa:
                            blok = src.read(min(sisa, 1 << 20))
                            if not blok:
                                raise ValueError("PCK asli terpotong")
                            o.write(blok)
                            sisa -= len(blok)

            def posisi_dari(dasar_isi):
                pos, p = {}, dasar_isi
                for k, _ in urut:
                    p += pad(p - mulai, ratakan)
                    pos[k] = p
                    p += ukuran_isi[k]
                return pos

            mj, mn, pt = self.godot
            o.write(GD_MAGIC + struct.pack("<4I", self.versi, mj, mn, pt))
            if self.versi >= 3:
                pos_hdr = o.tell()
                o.write(struct.pack("<IQQ", self.flags, 0, 0) + b"\0" * 64)
                o.write(b"\0" * pad(o.tell() - mulai, ratakan))
                base = o.tell() - mulai
                pos = posisi_dari(o.tell())
                tulis_isi()
                o.write(b"\0" * pad(o.tell() - mulai, ratakan))
                dir_ofs = o.tell() - mulai
                o.write(struct.pack("<I", len(urut)))
                tulis_dir({k: 0 if self.renggang else pos[k] - mulai - base for k in pos})
                akhir = o.tell()
                o.seek(pos_hdr)
                o.write(struct.pack("<IQQ", self.flags, base, dir_ofs))
                o.seek(akhir)
            else:
                pos_hdr = o.tell()
                if self.versi == 2:
                    o.write(struct.pack("<IQ", self.flags, 0))
                o.write(b"\0" * 64 + struct.pack("<I", len(urut)))
                dir_awal = o.tell()
                tulis_dir({k: 0 for k, _ in urut})                 # ukur dulu, isi posisinya belakangan
                dir_akhir = o.tell()
                o.write(b"\0" * pad(o.tell() - mulai, ratakan))
                base_abs = o.tell()
                pos = posisi_dari(base_abs)
                tulis_isi()
                akhir = o.tell()
                if self.versi == 2:
                    rel = bool(self.flags & 2) or not self.awal
                    base_simpan = base_abs - mulai if rel else base_abs
                    o.seek(pos_hdr)
                    o.write(struct.pack("<IQ", self.flags, base_simpan))
                    posisi = {k: pos[k] - base_abs for k in pos}
                else:
                    posisi = pos                                   # Godot 3: posisi absolut di dalam file
                o.seek(dir_awal)
                tulis_dir(posisi)
                assert o.tell() == dir_akhir
                o.seek(akhir)
            if self.awal:
                o.write(b"\0" * pad(o.tell() - self.awal + 12, 8))
                o.write(struct.pack("<Q", o.tell() - mulai) + GD_MAGIC)
                gd_pck_bagian(o, src, self.awal, o.tell() - self.awal)
        os.replace(tmp, tujuan)


def fastlz_buka(src, ukuran):
    """Dekompresi FastLZ level 1/2 (dipakai Godot untuk RSCC mode 0)."""
    src = bytes(src)
    if not src:
        return b""
    level = (src[0] >> 5) + 1
    out = bytearray()
    ip, n = 0, len(src)
    ctrl = src[ip] & 31
    ip += 1
    while True:
        if ctrl >= 32:
            ln = (ctrl >> 5) - 1
            ofs = (ctrl & 31) << 8
            if level == 1:
                if ln == 6:
                    ln += src[ip]
                    ip += 1
                ref = len(out) - ofs - 1 - src[ip]
                ip += 1
            else:
                if ln == 6:
                    while True:
                        c = src[ip]
                        ip += 1
                        ln += c
                        if c != 255:
                            break
                code = src[ip]
                ip += 1
                ref = len(out) - ofs - code - 1
                if code == 255 and ofs == (31 << 8):
                    ofs = (src[ip] << 8) + src[ip + 1]
                    ip += 2
                    ref = len(out) - ofs - 8191 - 1
            if ref < 0:
                raise ValueError("data FastLZ rusak")
            for _ in range(ln + 3):          # salin per byte: sumber boleh tumpang tindih dengan hasil
                out.append(out[ref])
                ref += 1
        else:
            ctrl += 1
            out += src[ip:ip + ctrl]
            ip += ctrl
        if ip >= n:
            break
        ctrl = src[ip]
        ip += 1
    if len(out) != ukuran:
        raise ValueError("ukuran hasil FastLZ tidak cocok")
    return bytes(out)


def _zstd_buka(blok, ukuran):
    try:
        import zstandard
        return zstandard.ZstdDecompressor().decompress(blok, max_output_size=ukuran)
    except ImportError:
        pass
    inti = inti_rust()
    if inti and inti.ada("zstd_buka"):
        return inti.zstd_buka(blok, ukuran)
    raise ValueError("resource RSCC memakai Zstd: butuh modul inti Rust atau 'pip install zstandard'")


def gd_buka_rscc(data):
    """RSCC (FileAccessCompressed Godot) -> isi asli (biasanya RSRC).
    Susunan: 'RSCC', mode u32, ukuran blok u32, ukuran total u32, ukuran tiap blok terkompresi u32 x N, data, 'RSCC'."""
    if data[:4] != b"RSCC":
        return data
    mode, blok, total = struct.unpack_from("<III", data, 4)
    if not blok:
        raise ValueError("RSCC: ukuran blok 0")
    jumlah = total // blok + 1
    uk = struct.unpack_from(f"<{jumlah}I", data, 16)
    p = 16 + 4 * jumlah
    out = bytearray()
    for i, c in enumerate(uk):
        asli = blok if i < jumlah - 1 else total - blok * (jumlah - 1)
        b = data[p:p + c]
        p += c
        if asli <= 0:
            continue
        if mode == 0:
            out += fastlz_buka(b, asli)
        elif mode == 1:
            out += zlib.decompress(b)
        elif mode == 2:
            out += _zstd_buka(b, asli)
        elif mode == 3:
            out += zlib.decompress(b, 31)
        else:
            raise ValueError(f"RSCC: mode kompresi {mode} belum didukung")
    if len(out) != total:
        raise ValueError("RSCC: ukuran hasil tidak cocok")
    return bytes(out)


def gd_kemas_rscc(isi, blok=4096):
    """Isi -> RSCC mode Deflate (selalu bisa dibaca Godot 3 & 4, apa pun mode aslinya)."""
    total = len(isi)
    jumlah = total // blok + 1
    potong = [zlib.compress(isi[i * blok:(i + 1) * blok], 9) for i in range(jumlah)]
    return (b"RSCC" + struct.pack("<III", 1, blok, total) + struct.pack(f"<{jumlah}I", *map(len, potong))
            + b"".join(potong) + b"RSCC")


class GdRes:
    """Resource biner Godot (RSRC): dibaca utuh; string bisa diganti dengan menyambung ulang byte-nya,
    jadi bagian lain file tetap identik byte per byte."""
    TEKS_TIPE = {5: "s", 44: "sn"}

    def __init__(self, data):
        self.rscc = data[:4] == b"RSCC"
        if self.rscc:
            data = gd_buka_rscc(data)
        self.d = data
        if data[:4] != b"RSRC":
            raise ValueError("bukan resource biner Godot")
        self.p = 4
        if self._u32():
            raise ValueError("resource big-endian belum didukung")
        real64 = self._u32()
        self.major, self.minor, self.fmt = self._u32(), self._u32(), self._u32()
        self.tipe = self._ustr()[0]
        self.pos_md5 = self.p
        self.p += 8
        flags = 0
        if self.major >= 4:
            flags = self._u32()
            self.p += 8
            if flags & 8:
                self._ustr()
            self.p += 11 * 4
            self.real = 8 if flags & 4 else 4
            self.col = 4
        else:
            self.p += 14 * 4
            self.real = 8 if real64 else 4
            self.col = self.real
        self.nama = [self._ustr()[0] for _ in range(self._u32())]
        self.luar = []                                      # [(jenis, jalur)] resource luar yang dirujuk (skrip, gambar, ...)
        for _ in range(self._u32()):
            self.luar.append((self._ustr()[0], self._ustr()[0]))
            if self.major >= 4 and flags & 2:
                self.p += 8
        self.internal = []
        for _ in range(self._u32()):
            path = self._ustr()[0]
            pos = self.p
            self.internal.append([path, pos, self._u64()])
        self.res = []
        for path, _, ofs in self.internal:
            self.p = ofs
            tipe = self._ustr()[0]
            props = []
            for _ in range(self._u32()):
                nm = self._gstr()
                props.append((nm, self._var()))
            self.res.append((tipe, props, path))

    # --- pembaca dasar ---
    def _u32(self):
        v = struct.unpack_from("<I", self.d, self.p)[0]
        self.p += 4
        return v

    def _u64(self):
        v = struct.unpack_from("<Q", self.d, self.p)[0]
        self.p += 8
        return v

    def _ustr(self):
        a = self.p
        n = self._u32()
        if n > len(self.d) - self.p:
            raise ValueError("panjang string rusak")
        s = self.d[self.p:self.p + n].decode("utf-8", "replace").rstrip("\0")
        self.p += n
        return s, a, self.p

    def _gstr(self):
        i = self._u32()
        if i & 0x80000000:
            n = i & 0x7FFFFFFF
            s = self.d[self.p:self.p + n].decode("utf-8", "replace")
            self.p += n
            return s
        return self.nama[i]

    def _var(self):
        a = self.p
        t = self._u32()
        r, c = self.real, self.col
        tetap = {1: 0, 2: 4, 3: 4, 4: r, 10: 2 * r, 11: 4 * r, 12: 3 * r, 13: 4 * r, 14: 4 * r, 15: 6 * r, 16: 9 * r,
                 17: 12 * r, 18: 6 * r, 20: 4 * c, 23: 4, 40: 8, 41: 8, 42: 0, 43: 0, 45: 8, 46: 16, 47: 12, 50: 4 * r,
                 51: 16, 52: 16 * r}
        if t in tetap:
            if t == 3:
                v = struct.unpack_from("<i", self.d, self.p)[0]
                self.p += 4
                return ("int", v, a, self.p)
            self.p += tetap[t]
            return ("x", None, a, self.p)
        if t in (5, 44):
            s, sa, sb = self._ustr()
            return (self.TEKS_TIPE[t], s, a, sb, sa)
        if t == 22:
            nn = struct.unpack_from("<H", self.d, self.p)[0]
            ns = struct.unpack_from("<H", self.d, self.p + 2)[0] & 0x7FFF
            self.p += 4
            if self.fmt < 3:
                ns += 1
            nama = [self._gstr() for _ in range(nn + ns)]
            return ("np", "/".join(nama[:nn]) + "".join(":" + x for x in nama[nn:] if x), a, self.p)
        if t == 24:
            ot, ref = self._u32(), None
            if ot == 1:
                self._ustr()
                ref = self._ustr()[0]
            elif ot == 2:
                self._u32()
            elif ot == 3:
                i = self._u32()
                ref = self.luar[i][1] if i < len(self.luar) else None
            elif ot != 0:
                raise ValueError("objek resource tak dikenal")
            return ("obj", ref, a, self.p)
        if t == 26:
            n = self._u32() & 0x7FFFFFFF
            isi = [(self._var(), self._var()) for _ in range(n)]
            return ("dict", isi, a, self.p)
        if t == 30:
            n = self._u32() & 0x7FFFFFFF
            return ("arr", [self._var() for _ in range(n)], a, self.p)
        if t == 31:
            n = self._u32()
            isi = self.d[self.p:self.p + n]
            self.p += n + (4 - n % 4) % 4
            return ("bytes", isi, a, self.p)
        if t == 32:
            n = self._u32()
            isi = list(struct.unpack_from(f"<{n}i", self.d, self.p))
            self.p += 4 * n
            return ("ints", isi, a, self.p)
        if t == 34:
            n = self._u32()
            return ("sarr", self._sarr(n), a, self.p)
        lebar = {33: 4 if self.major >= 4 else r, 35: 3 * r, 36: 16, 37: 2 * r, 48: 8, 49: 8, 53: 4 * r}
        if t in lebar:
            n = self._u32()
            self.p += n * lebar[t]
            return ("x", None, a, self.p)
        raise ValueError(f"tipe data {t} belum didukung")

    def _sarr(self, n):
        out = []
        for _ in range(n):
            s, sa, sb = self._ustr()
            out.append(("s", s, sa, sb, sa))
        return out

    # --- penulis ---
    @staticmethod
    def ustr_baru(s):
        b = s.encode("utf-8")
        return struct.pack("<I", len(b) + 1) + b + b"\0"

    def sambung(self, ganti):
        """ganti: [(mulai, akhir, bytes_baru)] tidak tumpang tindih -> bytes resource baru (offset internal diperbarui)."""
        ganti = sorted(ganti)
        out, i = [], 0
        for a, b, baru in ganti:
            if a < i:
                raise ValueError("penggantian tumpang tindih")
            out.append(self.d[i:a])
            out.append(baru)
            i = b
        out.append(self.d[i:])
        data = bytearray(b"".join(out))

        def geser(pos):
            return pos + sum(len(baru) - (b - a) for a, b, baru in ganti if b <= pos)
        for _, pos, ofs in self.internal:
            struct.pack_into("<Q", data, geser(pos), geser(ofs))
        md5 = struct.unpack_from("<Q", self.d, self.pos_md5)[0]
        if md5:
            struct.pack_into("<Q", data, geser(self.pos_md5), geser(md5))
        return bytes(data)


def _gd_props(res):
    return {nm: v for nm, v in res[1]}


def gd_tabel_terjemahan(rs):
    """Resource Translation / OptimizedTranslation / PHashTranslation -> (locale, [(path, teks, kunci, info_ganti)])"""
    tipe, props = rs.res[-1][0], _gd_props(rs.res[-1])
    loc = props.get("locale")
    locale = loc[1] if loc and loc[0] == "s" else "en"
    out = []
    if tipe in ("OptimizedTranslation", "PHashTranslation"):
        ht, bt, st = props.get("hash_table"), props.get("bucket_table"), props.get("strings")
        if not (ht and bt and st) or ht[0] != "ints" or bt[0] != "ints" or st[0] != "bytes":
            return locale, out
        bts, sb = bt[1], st[1]
        j = 0
        for p in ht[1]:
            if p == -1 or p == 0xFFFFFFFF:
                continue
            ukuran = bts[p]
            for e in range(ukuran):
                k, so, cs, us = (x & 0xFFFFFFFF for x in bts[p + 2 + e * 4:p + 6 + e * 4])
                mentah = sb[so:so + cs]
                b = mentah if cs == us else smaz_buka(mentah)[:us]
                teks = b.split(b"\0")[0].decode("utf-8", "replace")
                out.append((f"msg/{j}", teks, "", (p + 2 + e * 4,)))
                j += 1
    elif tipe == "Translation":
        m = props.get("messages")
        if m and m[0] == "sarr":                         # Godot 3: [kunci, nilai, kunci, nilai, ...]
            for j in range(0, len(m[1]) - 1, 2):
                k, v = m[1][j], m[1][j + 1]
                out.append((f"msg/{j // 2}", v[1], k[1], (v[4], v[3])))
        elif m and m[0] == "dict":                       # Godot 4: {kunci: nilai}
            for j, (k, v) in enumerate(m[1]):
                if v[0] in ("s", "sn"):
                    out.append((f"msg/{j}", v[1], k[1] if k[0] in ("s", "sn") else "", (v[4], v[3], v[0])))
    return locale, out


def gd_tabel_tulis(rs, ganti):
    """ganti: {path: teks_baru} -> bytes resource baru."""
    tipe, props = rs.res[-1][0], _gd_props(rs.res[-1])
    _, isi = gd_tabel_terjemahan(rs)
    if tipe in ("OptimizedTranslation", "PHashTranslation"):
        bt, st = props["bucket_table"], props["strings"]
        bts, sb = list(bt[1]), st[1]
        baru = bytearray()
        for path, teks, _, (pos,) in isi:
            k, so, cs, us = (x & 0xFFFFFFFF for x in bts[pos:pos + 4])
            if path in ganti:
                b = ganti[path].encode("utf-8") + b"\0"
                cs = us = len(b)
            else:
                b = sb[so:so + cs]
            bts[pos + 1], bts[pos + 2], bts[pos + 3] = len(baru), cs, us
            baru += b
        bts = [x - (1 << 32) if x >= 1 << 31 else x for x in bts]
        b_bt = struct.pack("<II", 32, len(bts)) + struct.pack(f"<{len(bts)}i", *bts)
        pad = (4 - len(baru) % 4) % 4
        b_st = struct.pack("<II", 31, len(baru)) + bytes(baru) + b"\0" * pad
        return rs.sambung([(bt[2], bt[3], b_bt), (st[2], st[3], b_st)])
    gg = []
    for path, teks, _, info in isi:
        if path in ganti:
            gg.append((info[0], info[1], GdRes.ustr_baru(ganti[path])))
    return rs.sambung(gg)


def gd_kunci_tabel(rs):
    """Tabel terjemahan -> {id_kunci: path}. id_kunci sama untuk kalimat yang sama di tabel bahasa lain:
    Translation biasa memakai teks kunci; OptimizedTranslation memakai posisi bucket + hash kunci (tabel semua
    bahasa dibangun dari kunci yang sama, jadi susunannya sama)."""
    tipe, props = rs.res[-1][0], _gd_props(rs.res[-1])
    _, isi = gd_tabel_terjemahan(rs)
    out = {}
    if tipe in ("OptimizedTranslation", "PHashTranslation"):
        bts = props["bucket_table"][1]
        for path, _, _, (pos,) in isi:
            out[("h", pos, bts[pos] & 0xFFFFFFFF)] = path
    else:
        for path, _, kunci, _ in isi:
            if kunci:
                out[("k", kunci)] = path
    return out


def gd_tabel_ikut(rs_sumber, ganti_sumber, rs_lain):
    """Terjemahan tabel sumber -> ganti untuk tabel bahasa lain (kalimat dengan kunci yang sama). -> {path: teks}"""
    per_id = {kid: ganti_sumber[path] for kid, path in gd_kunci_tabel(rs_sumber).items() if path in ganti_sumber}
    return {path: per_id[kid] for kid, path in gd_kunci_tabel(rs_lain).items() if kid in per_id}


def gd_kunci_ada(tabel_hash, s):
    """True bila s adalah KUNCI di salah satu tabel terjemahan (jangan diterjemahkan langsung di scene)."""
    for ht, bts in tabel_hash:
        if not ht:
            continue
        p = ht[gd_hash(s) % len(ht)]
        if p in (-1, 0xFFFFFFFF):
            continue
        h = gd_hash(s, bts[p + 1] & 0xFFFFFFFF)
        if any((bts[p + 2 + e * 4] & 0xFFFFFFFF) == h for e in range(bts[p])):
            return True
    return False


def gd_scene_teks(rs):
    """PackedScene biner -> [(mulai, akhir, teks, nama_node, prop)] untuk properti teks tampilan."""
    out = []
    for tipe, props, _ in rs.res:
        if tipe != "PackedScene":
            continue
        b = _gd_props((tipe, props)).get("_bundled")
        if not b or b[0] != "dict":
            continue
        d = {k[1]: v for k, v in b[1] if k[0] in ("s", "sn")}
        names = [x[1] for x in d.get("names", ("sarr", []))[1]] if d.get("names", ("",))[0] == "sarr" else []
        varian = d.get("variants", ("arr", []))[1]
        nodes = d.get("nodes", ("ints", []))[1]
        nc = d.get("node_count", ("int", 0))[1]
        idx, sudah = 0, set()
        try:
            for _ in range(nc):
                _, _, _, nm, _ = nodes[idx:idx + 5]
                idx += 5
                nama_node = names[nm & 0x3FFFF] if (nm & 0x3FFFF) < len(names) else "?"
                n_prop = nodes[idx]
                idx += 1
                for _ in range(n_prop):
                    pn, pv = nodes[idx] & 0x3FFFFFFF, nodes[idx + 1]
                    idx += 2
                    prop = names[pn] if pn < len(names) else ""
                    if gd_prop_ui(prop) and pv < len(varian) and pv not in sudah:
                        v = varian[pv]
                        if v[0] == "s":
                            sudah.add(pv)
                            out.append((v[4], v[3], v[1], nama_node, prop))
                        elif v[0] in ("arr", "sarr") and prop == "items":     # Godot 3: [teks, ikon, ...] per item
                            sudah.add(pv)
                            for x in v[1]:
                                if x[0] == "s" and layak_teks_umum(x[1], True):
                                    out.append((x[4], x[3], x[1], nama_node, prop))
                idx += 1 + nodes[idx]
        except (IndexError, ValueError):
            pass
    return out


def gd_res_teks(rs):
    """Resource biner lain -> string di properti/kunci kamus bernama teks. -> [(mulai, akhir, teks, konteks, jenis)]"""
    out = []

    def jelajah(v, kunci, ktx):
        if v[0] == "s":
            if (kunci or "").lower() in KUNCI_TEKS and layak_teks_umum(v[1], True):
                out.append((v[4], v[3], v[1], ktx, "dialog"))
            elif JP.search(v[1]) and (kunci or "").lower() not in KUNCI_BUKAN | KUNCI_NAMA and layak_teks_umum(v[1]):
                out.append((v[4], v[3], v[1], ktx, "dialog"))
        elif v[0] == "sarr" and (kunci or "").lower() in KUNCI_TEKS:
            for x in v[1]:
                if layak_teks_umum(x[1], True):
                    out.append((x[4], x[3], x[1], ktx, "dialog"))
        elif v[0] == "arr":
            for x in v[1]:
                jelajah(x, kunci, ktx)
        elif v[0] == "dict":
            for k, x in v[1]:
                jelajah(x, k[1] if k[0] in ("s", "sn") else kunci, ktx)
    for tipe, props, path in rs.res:
        if tipe in ("PackedScene", "Translation", "OptimizedTranslation", "PHashTranslation"):
            continue
        for nm, v in props:
            if nm in ("script", "resource_name", "resource_path", "metadata/_custom_type_script"):
                continue
            jelajah(v, nm, tipe)
    return out


GD_PROP_LEWATI_AI = {"script", "resource_name", "resource_path", "metadata/_custom_type_script", "resource_local_to_scene"}


def gd_scene_semua(rs):
    """PackedScene biner -> semua properti node bernilai string: [(mulai, akhir, teks, kunci_ai)].
    kunci_ai = 'Godot:<tipe node>:<properti>' (tipe '?' untuk node turunan/instance)."""
    out = []
    for tipe, props, _ in rs.res:
        if tipe != "PackedScene":
            continue
        b = _gd_props((tipe, props)).get("_bundled")
        if not b or b[0] != "dict":
            continue
        d = {k[1]: v for k, v in b[1] if k[0] in ("s", "sn")}
        names = [x[1] for x in d.get("names", ("sarr", []))[1]] if d.get("names", ("",))[0] == "sarr" else []
        varian = d.get("variants", ("arr", []))[1]
        nodes = d.get("nodes", ("ints", []))[1]
        nc = d.get("node_count", ("int", 0))[1]
        idx, sudah = 0, set()
        try:
            for _ in range(nc):
                _, _, tp, _, _ = nodes[idx:idx + 5]
                idx += 5
                tipe_n = names[tp] if 0 <= tp < len(names) else "?"
                n_prop = nodes[idx]
                idx += 1
                for _ in range(n_prop):
                    pn, pv = nodes[idx] & 0x3FFFFFFF, nodes[idx + 1]
                    idx += 2
                    prop = names[pn] if pn < len(names) else ""
                    if prop and prop not in GD_PROP_LEWATI_AI and pv < len(varian) and varian[pv][0] == "s" \
                            and pv not in sudah:
                        v = varian[pv]
                        sudah.add(pv)
                        out.append((v[4], v[3], v[1], f"Godot:{tipe_n}:{prop}"))
                idx += 1 + nodes[idx]
        except (IndexError, ValueError, TypeError):
            pass
    return out


def gd_res_semua(rs):
    """Resource biner selain scene/tabel terjemahan -> semua string: [(mulai, akhir, teks, kunci_ai)].
    kunci_ai = 'Godot:<tipe resource>:<properti>[.<kunci kamus>]'."""
    out = []

    def jelajah(v, jalur, tipe):
        if v[0] == "s":
            out.append((v[4], v[3], v[1], f"Godot:{tipe}:{jalur}"))
        elif v[0] == "sarr":
            for x in v[1]:
                out.append((x[4], x[3], x[1], f"Godot:{tipe}:{jalur}[]"))
        elif v[0] == "arr":
            for x in v[1]:
                jelajah(x, jalur + "[]", tipe)
        elif v[0] == "dict":
            for k, x in v[1]:
                jelajah(x, jalur + "." + str(k[1]) if k[0] in ("s", "sn") else jalur + ".?", tipe)
    for tipe, props, _ in rs.res:
        if tipe in ("PackedScene", "Translation", "OptimizedTranslation", "PHashTranslation"):
            continue
        for nm, v in props:
            if nm not in GD_PROP_LEWATI_AI:
                jelajah(v, nm, tipe)
    return out


# ---------- resource teks Godot (.tscn / .tres) ----------
RE_GD_STR = re.compile(r'([&^]?)"((?:[^"\\]|\\.)*)"', re.S)


def gd_teks_buka(s):
    peta = {"n": "\n", "t": "\t", "r": "\r", "b": "\b", "f": "\f", '"': '"', "\\": "\\", "'": "'"}
    return re.sub(r"\\(u[0-9a-fA-F]{4}|U[0-9a-fA-F]{6}|.)",
                  lambda m: chr(int(m.group(1)[1:], 16)) if m.group(1)[0] in "uU" and len(m.group(1)) > 1
                  else peta.get(m.group(1), m.group(1)), s, flags=re.S)


def gd_teks_tutup(s):
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def gd_tscn_teks(teks):
    """-> [(mulai, akhir, nilai, bagian, prop, kunci_dict)] untuk string di resource teks Godot."""
    out = []
    bagian, prop = "", ""
    i, n = 0, len(teks)
    awal_baris = True
    kedalaman = 0
    sebelum = None              # (nilai, akhir) string terakhir di kedalaman yang sama, untuk kunci dict
    kunci = ""
    while i < n:
        c = teks[i]
        if awal_baris and kedalaman == 0:
            m = re.compile(r"\[([^\]\n]*)\]\s*$", re.M).match(teks, i)
            if m:
                bagian, prop = m.group(1), ""
                i = m.end()
                continue
            m = re.compile(r"([A-Za-z_][\w/:.\-]*)\s*=\s*").match(teks, i)
            if m:
                prop, kunci = m.group(1), ""
                i = m.end()
                awal_baris = False
                continue
        if c == "\n":
            awal_baris = True
            i += 1
            continue
        if c in " \t\r":
            i += 1
            continue
        awal_baris = False
        if c in "{[(":
            kedalaman += 1
        elif c in "}])":
            kedalaman = max(0, kedalaman - 1)
        elif c == ":" and sebelum is not None:
            kunci = sebelum
        elif c == ",":
            kunci = kunci if kedalaman else ""
        if c in "&^\"":
            m = RE_GD_STR.match(teks, i)
            if m:
                nilai = gd_teks_buka(m.group(2))
                j = m.end()
                while j < n and teks[j] in " \t\r\n":
                    j += 1
                adalah_kunci = j < n and teks[j] == ":" and kedalaman > 0
                if not m.group(1) and not adalah_kunci:
                    out.append((m.start(), m.end(), nilai, bagian, prop, kunci if kedalaman else ""))
                sebelum = nilai if adalah_kunci else None
                i = m.end()
                continue
        sebelum = None if c != ":" else sebelum
        i += 1
    return out


def gd_tscn_semua(teks):
    """Resource teks -> semua string (selain kunci kamus, StringName &"..", NodePath ^".."):
    [(mulai, akhir, teks, kunci_ai)] dengan kunci_ai 'Godot:<tipe>:<properti>[.<kunci kamus>]' atau None
    (bagian gd_scene/ext_resource/connection)."""
    m = re.search(r'^\[gd_resource\b([^\]]*)\]', teks, re.M)
    utama = ""
    if m:
        t = re.search(r'\bscript_class="([^"]+)"', m.group(1)) or re.search(r'\btype="([^"]+)"', m.group(1))
        utama = t.group(1) if t else ""
    out = []
    for a, b, v, bag, prop, kunci in gd_tscn_teks(teks):
        if bag.startswith(("gd_scene", "ext_resource", "connection", "editable", "gd_resource")) or \
                prop in GD_PROP_LEWATI_AI or not prop:
            out.append((a, b, v, None))
            continue
        if bag.startswith("resource"):
            tipe = utama or "Resource"
        else:
            t = re.search(r'\btype="([^"]+)"', bag)
            tipe = t.group(1) if t else "?"
        out.append((a, b, v, f"Godot:{tipe}:{prop}" + (f".{kunci}" if kunci else "")))
    return out


# ---------- skrip GDScript teks (.gd) ----------
RE_GD_LEWATI_PANGGIL = re.compile(
    r"\b(?:preload|load|get_node|get_node_or_null|has_node|find_node|find_child|connect|disconnect|emit_signal|"
    r"is_connected|has_signal|has_method|call|call_deferred|callv|get|set|set_meta|get_meta|has_meta|print|prints|"
    r"printt|printerr|print_debug|push_error|push_warning|assert|change_scene|change_scene_to_file|play|"
    r"is_action_pressed|is_action_just_pressed|is_action_just_released|get_action_strength|is_in_group|add_to_group|"
    r"get_nodes_in_group|ResourceLoader\.\w+|FileAccess\.\w+|File\.\w+|DirAccess\.\w+|OS\.\w+|"
    r"ProjectSettings\.\w+|Input\.\w+|InputMap\.\w+|ClassDB\.\w+|JSON\.\w+|str2var|parse_json|match|"
    r"get_setting|set_setting|has_setting)\s*\((?:[^()]*,)?\s*$")
RE_GD_PROP_TEKS = re.compile(r"(?:^|[.\s])(text|bbcode_text|dialog_text|placeholder_text|tooltip_text|hint_tooltip|"
                             r"title|window_title|ok_button_text|cancel_button_text)\s*\+?=\s*$")
RE_GD_SETTER = re.compile(r"\b(set_text|add_item|add_check_item|add_radio_check_item|add_icon_item|set_item_text|"
                          r"set_tab_title|set_tooltip|set_tooltip_text|add_tab|set_title|add_button|set_placeholder)"
                          r"\s*\((?:[^()]*,)?\s*$")
RE_GD_TR = re.compile(r"\b(?:tr|tr_n|atr|atr_n|TranslationServer\.translate)\s*\(\s*$")


def gd_skrip_str(teks):
    """Semua string literal GDScript (selain komentar, StringName &".." dan NodePath ^"..") ->
    [(mulai, akhir, nilai, awalan_baris, panggilan_terbuka)]. awalan_baris = teks baris sebelum string;
    panggilan_terbuka = nama variabel/kunci dari larik/kamus yang belum ditutup (konteks baris lanjutan)."""
    out, i, n = [], 0, len(teks)
    awal_baris, konteks, kedalaman = 0, [], 0
    while i < n:
        c = teks[i]
        if c == "\n":
            awal_baris = i + 1
            i += 1
            continue
        if c == "#":
            j = teks.find("\n", i)
            i = n if j < 0 else j
            continue
        if c in "([{":
            pre = teks[awal_baris:i]
            m = re.search(r"([A-Za-z_]\w*)\s*[:+]?=\s*$|[\"']?([A-Za-z_]\w*)[\"']?\s*:\s*$|([A-Za-z_][\w.]*)\s*$", pre)
            konteks.append((m.group(1) or m.group(2) or m.group(3)) if m else "")
            kedalaman += 1
            i += 1
            continue
        if c in ")]}":
            if konteks:
                konteks.pop()
            kedalaman = max(0, kedalaman - 1)
            i += 1
            continue
        if c in "\"'":
            awalan = teks[i - 1] if i > 0 and teks[i - 1] in "&^rR" and (i < 2 or not (teks[i - 2].isalnum() or teks[i - 2] == "_")) else ""
            q3 = teks.startswith(c * 3, i)
            q = c * 3 if q3 else c
            j = i + len(q)
            while j < n:
                if teks[j] == "\\" and awalan not in ("r", "R"):
                    j += 2
                    continue
                if teks.startswith(q, j):
                    break
                if not q3 and teks[j] == "\n":
                    break
                j += 1
            akhir = min(n, j + len(q))
            isi = teks[i + len(q):j]
            if awalan not in ("&", "^"):
                nilai = isi if awalan in ("r", "R") else gd_teks_buka(isi)
                mulai = i - (1 if awalan else 0)
                out.append((mulai, akhir, nilai, teks[awal_baris:mulai], next((k for k in reversed(konteks) if k), "")))
            i = akhir
            continue
        i += 1
    return out


def gd_skrip_tutup(s):
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n").replace("\t", "\\t").replace("\r", "\\r") + '"'


def gd_skrip_ambil(teks):
    """-> (diambil [(mulai, akhir, nilai, konteks, kunci_ai)], calon [(mulai, akhir, nilai, kunci_ai)]).
    Diambil (aturan): string di tr()/tr_n(), nilai properti teks (text = ..., .dialog_text = ...), argumen
    set_text/add_item/set_tab_title, dan nilai kunci kamus bernama teks ("text": ...). Calon AI: string lain yang
    berbentuk kalimat, dikelompokkan per variabel/fungsi pemakainya. Argumen load/get_node/connect/print/
    perbandingan (== "...") tidak pernah diambil."""
    diambil, calon = [], []
    for a, b, v, pre, terbuka in gd_skrip_str(teks):
        if not v.strip() or not HURUF.search(v):
            continue
        p = pre.rstrip()
        if RE_GD_LEWATI_PANGGIL.search(pre) or re.search(r"(?:==|!=|\bin|\bis|\bmatch)\s*$", p) or \
                re.search(r"^\s*(?:extends|class_name|signal|enum|@export\w*|export\w*|@onready)\b", pre):
            continue
        if RE_GD_TR.search(pre):
            if layak_teks_umum(v):
                diambil.append((a, b, v, "tr", "Godot:skrip:tr"))
            continue
        m = RE_GD_PROP_TEKS.search(pre) or RE_GD_SETTER.search(pre)
        if m:
            if layak_teks_umum(v, True):
                diambil.append((a, b, v, m.group(1), f"Godot:skrip:{m.group(1)}"))
            continue
        mk = re.search(r"[\"']?([A-Za-z_]\w*)[\"']?\s*:\s*$", pre)
        if mk and mk.group(1).lower() in KUNCI_TEKS:
            if layak_teks_umum(v, True):
                diambil.append((a, b, v, mk.group(1), f"Godot:skrip:kunci:{mk.group(1)}"))
            continue
        if mk and mk.group(1).lower() in KUNCI_BUKAN | KUNCI_NAMA:
            continue
        mc = re.search(r"([A-Za-z_][\w.]*)\s*\((?:[^()]*,)?\s*$", pre)
        mv = re.search(r"(?:var\s+|const\s+|\.)?([A-Za-z_]\w*)\s*[:+]?=\s*$", pre)
        if mk:
            ktx = "kunci:" + mk.group(1)
        elif mc:
            ktx = "panggil:" + mc.group(1).split(".")[-1]
        elif mv:
            ktx = "var:" + mv.group(1)
        elif terbuka:
            ktx = "isi:" + terbuka.split(".")[-1]
        else:
            ktx = "?"
        if ktx != "?" and nilai_calon_layak(v):
            calon.append((a, b, v, f"Godot:skrip:{ktx}"))
    return diambil, calon


def gd_tscn_ambil(teks):
    """-> [(mulai, akhir, teks, konteks, jenis, prop)]"""
    out = []
    for a, b, v, bag, prop, kunci in gd_tscn_teks(teks):
        if bag.startswith("node"):
            m = re.search(r'name="([^"]*)"', bag)
            if gd_prop_ui(prop) and not kunci and layak_teks_umum(v, True):
                out.append((a, b, v, m.group(1) if m else "node", "ui", prop))
            continue
        if bag.startswith(("gd_scene", "ext_resource", "connection", "editable")):
            continue
        k = (kunci or prop).lower()
        if k in KUNCI_TEKS and layak_teks_umum(v, True):
            out.append((a, b, v, bag.split(" ")[0], "dialog", prop))
        elif JP.search(v) and k not in KUNCI_BUKAN | KUNCI_NAMA and layak_teks_umum(v):
            out.append((a, b, v, bag.split(" ")[0], "dialog", prop))
    return out


def gd_tscn_ganti(teks, ganti):
    bagian, i = [], 0
    for a in sorted(ganti):
        b, baru = ganti[a]
        bagian.append(teks[i:a])
        bagian.append(gd_teks_tutup(baru))
        i = b
    bagian.append(teks[i:])
    return "".join(bagian)


# ---------- sumber file Godot ----------
EKS_PROGRAM_GD = (".exe", ".x86_64", ".x86_32", ".64", ".32", ".arm64", ".arm32", ".x86")


def gd_pck_di(p):
    """File ini PCK Godot, atau program yang memuat PCK?"""
    low = p.lower()
    try:
        with open(p, "rb") as f:
            if f.read(4) == GD_MAGIC:
                return True
            if low.endswith(EKS_PROGRAM_GD) or "." not in os.path.basename(low):
                gd_pck_tertanam(f, os.path.getsize(p))
                return True
    except (OSError, ValueError, struct.error):
        pass
    return False


def gd_cari_pck(d, dalam=False):
    """Daftar arsip PCK di folder d: *.pck, .sparsepck, file ekspansi .obb, atau PCK yang menempel di program.
    dalam=True: PCK tambahan di subfolder (DLC, paket bahasa) ikut dilihat bila folder ini memang punya PCK."""
    def isi(r):
        try:
            return [os.path.join(r, f) for f in sorted(os.listdir(r))]
        except OSError:
            return []
    berkas = [p for p in isi(d) if os.path.isfile(p)]
    out = [p for p in berkas if p.lower().endswith((".pck", ".sparsepck", ".obb") + EKS_PROGRAM_GD) and gd_pck_di(p)]
    if not out:                                             # program Linux tanpa akhiran nama
        out = [p for p in berkas if "." not in os.path.basename(p) and os.path.getsize(p) > 1 << 20 and gd_pck_di(p)]
    if dalam and (out or gd_folder_lepas(d)):
        for r, ds, fs in os.walk(d):
            ds[:] = [x for x in sorted(ds) if not x.startswith(("_", "."))] if r[len(d):].count(os.sep) < 4 else []
            if r != d:
                out += [os.path.join(r, f) for f in sorted(fs) if f.lower().endswith((".pck", ".sparsepck")) and gd_pck_di(os.path.join(r, f))]
    return out


def gd_folder_lepas(d):
    return os.path.isfile(os.path.join(d, "project.binary")) or os.path.isfile(os.path.join(d, "engine.cfg"))


class GdSumber:
    """Semua file Godot yang bisa dibaca: dari PCK (salinan asli bersih) atau file lepas."""

    def __init__(self, pr, bersih=True):
        self.pr, self.peta, self.pck = pr, {}, []
        self.lepas = gd_folder_lepas(pr.root)
        self.gagal = {}                                     # lokasi -> alasan PCK yang tidak bisa dibuka
        for p in gd_cari_pck(pr.root, dalam=True):
            asli = pr._dest(p)
            sumber = asli if bersih and os.path.exists(asli) else p
            try:
                pk = Pck(sumber)
            except (ValueError, struct.error, UnicodeDecodeError) as ex:
                self.gagal[p] = str(ex)
                continue
            pk.lokasi = p
            self.pck.append(pk)
            if pk.terenkripsi:
                continue
            if pk.renggang and self.lepas:
                continue                                    # isinya file lepas yang sama; ukurannya dicatat ulang saat ditulis
            for rel, nama in pk.daftar().items():
                self.peta.setdefault(rel, ("pck", pk, nama))
        if self.lepas:
            for r, ds, fs in os.walk(pr.root):
                ds[:] = [x for x in ds if not x.startswith("_")]
                for f in fs:
                    full = os.path.join(r, f)
                    rel = os.path.relpath(full, pr.root).replace(os.sep, "/")
                    self.peta.setdefault(rel, ("lepas", full, None))
        self.versi = self._versi()
        self.remap = {}
        for rel in list(self.peta):
            if rel.endswith(".remap"):
                try:
                    m = re.search(r'path="res://([^"]+)"', self.baca(rel).decode("utf-8", "replace"))
                    if m:
                        self.remap[m.group(1)] = rel[:-6]
                except Exception:
                    catat_galat_diam()

    @property
    def minor(self):
        return next((pk.godot[1] for pk in self.pck), 5)

    def _versi(self):
        for pk in self.pck:
            return pk.godot[0]
        if any(r.startswith(".godot/") for r in self.peta):
            return 4
        return 3

    def baca(self, rel):
        jenis, a, b = self.peta[rel]
        if jenis == "pck":
            return a.baca(b)
        asli = self.pr._dest(a)
        with open(asli if os.path.exists(asli) else a, "rb") as f:
            return f.read()

    def nama_tampil(self, rel):
        return self.remap.get(rel, rel)


RE_LOCALE_GD = re.compile(r"(?i)^(?:[a-z]{2,3}|english|japanese|spanish|chinese|korean|french|german|russian|indonesian)(?:[_\-](?:[a-z]{2,4}|\d{3}|hans|hant|valencia|posix))*(?:@\w+)?$")
GD_EKS_ENTRI = (".translation", ".res", ".scn", ".tres", ".tscn", ".json", ".dtl", ".dialogue", ".gd", ".gdc", ".po")


def gd_periksa_tertutup(pr, src):
    """PCK atau isi PCK yang tidak bisa dibaca dicatat (terkunci, rusak, atau format baru) dan dibiarkan apa adanya."""
    def rel(p):
        return os.path.relpath(p, pr.root).replace(os.sep, "/")
    for p, alasan in src.gagal.items():
        baru = re.search(r"format PCK versi (\d+) belum", alasan)
        catat_tak_terbaca(pr, rel(p), "baru" if baru else "rusak", alasan, "seluruh isi paket ini")
    for pk in src.pck:
        if pk.terenkripsi:
            print(f"  [!] {os.path.basename(pk.lokasi)}: daftar file PCK terenkripsi -> tidak bisa dibaca tanpa kunci game.")
            catat_tak_terbaca(pr, rel(pk.lokasi), "terkunci", "daftar isi paket Godot ini dienkripsi pembuat game", "seluruh isi paket ini")
            continue
        kunci = [pk.rel(k) for k, v in pk.files.items() if v[3] & 1]
        if kunci:
            jenis = Counter(os.path.splitext(k)[1].lower() or "?" for k in kunci)
            catat_tak_terbaca(pr, rel(pk.lokasi), "terkunci", f"{len(kunci)} dari {len(pk.files)} file di dalamnya dienkripsi pembuat game",
                              ", ".join(f"{n} {e}" for e, n in jenis.most_common(4)))
    gde = [r for r in src.peta if r.lower().endswith(".gde")]
    if gde:
        catat_tak_terbaca(pr, gde[0], "terkunci", f"{len(gde)} skrip .gde dienkripsi pembuat game", "teks yang ditulis di skrip itu")


def godot_ekstrak(pr):
    pr.tak_terbaca = {}
    src = GdSumber(pr)
    pr.gd_info = {"versi": src.versi, "enkripsi": [os.path.basename(p.lokasi) for p in src.pck if p.terenkripsi]}
    gd_periksa_tertutup(pr, src)
    entries = []
    ai_on = bool(SET.get("ai_pilah", True))
    calon = []                   # string di properti yang tidak diambil: dinilai AI per jalur properti

    gd_mau = set(SET.get("asisten_gd_kunci") or ())
    gd_file = set(SET.get("asisten_berkas_teks") or ())
    letak = []                   # [(rel, tampil, awalan path, posisi, teks, kunci_ai, kelompok, sudah diambil)] seluruh game
    skrip_tok = []               # [(rel, tampil, awalan path, posisi, teks, cara, nama, kunci_ai, tempat)] string skrip seluruh game
    banding, lain = set(), set() # teks yang dibandingkan di skrip; teks yang dipakai skrip untuk hal lain (sinyal, path, ...)

    def ambil_asisten(rel, tampil, awalan, es_file, semua):
        """Properti/variabel yang dikenali Asisten sebagai kalimat (resep gd_properti)."""
        if gd_mau:
            ada = {int(e["path"].split("/")[1]) for e in es_file}
            for a, _, v, k in semua:
                if k in gd_mau and a not in ada and kuat_teks(v):
                    ada.add(a)
                    es_file.append(entri(rel, f"{awalan}/{a}", v, "dialog"))
                    es_file[-1]["grup"] = f"{tampil} • {k.split(':', 1)[1]}"

    def catat_letak(rel, tampil, awalan, es_file, pemilik):
        """Isi ai_kunci entri file ini, lalu kumpulkan string lain untuk dinilai per kelompok sesudah semua file dibaca."""
        semua = gd_kumpul_letak(pemilik)
        ambil_asisten(rel, tampil, awalan, es_file, [(x[0], x[1], x[2], x[3]) for x in semua])
        peta = {x[0]: x[3] for x in semua}
        diambil = set()
        for e in es_file:
            a = int(e["path"].split("/")[1])
            diambil.add(a)
            if ai_on and peta.get(a):
                e["ai_kunci"] = peta[a]
        for a, b, v, k, kel, pasti in semua:
            if pasti and a not in diambil and layak_teks_umum(v, True):
                diambil.add(a)
                e = entri(rel, f"{awalan}/{a}", v, "dialog")
                e["grup"] = f"{tampil} • {k.split(':')[1]}"
                es_file.append(e)
            letak.append((rel, tampil, awalan, a, v, k, kel, a in diambil))

    tabel = {}                   # locale -> [(rel, rs, isi)]
    tabel_hash, tabel_po = [], set()
    gagal = Counter()
    skrip = 0
    for rel in sorted(src.peta):
        low = rel.lower()
        if low.endswith((".gde", ".cs")):
            skrip += 1
        if rel in gd_file and not low.endswith(".json"):
            teks_l, _enc = dekode_teks(src.baca(rel))
            entries += lepas_entri(rel, teks_l) if teks_l else []
            continue
        if not low.endswith(GD_EKS_ENTRI):
            if gd_file_teks(rel):
                try:
                    teks_l, _enc = dekode_teks(src.baca(rel))
                    entries += lepas_entri(rel, teks_l) if teks_l else []
                except Exception as ex:
                    gagal[f"{os.path.splitext(low)[1]}: {str(ex)[:60]}"] += 1
            continue
        if low.startswith((".godot/imported/", ".import/")) and not low.endswith((".translation", ".res", ".tres")):
            continue
        if low.endswith((".gd", ".gdc")) and GD_ADDON.search(low):
            continue
        try:
            data = src.baca(rel)
        except Exception as ex:
            gagal[f"tidak terbaca ({ex.__class__.__name__})"] += 1
            continue
        tampil = src.nama_tampil(rel)
        try:
            if data[:4] in (b"RSRC", b"RSCC"):
                rs = GdRes(data)
                if rs.res and rs.res[-1][0] in ("Translation", "OptimizedTranslation", "PHashTranslation"):
                    loc, isi = gd_tabel_terjemahan(rs)
                    tabel.setdefault(loc, []).append((rel, isi))
                    p = _gd_props(rs.res[-1])
                    if p.get("hash_table") and p.get("bucket_table"):
                        tabel_hash.append((p["hash_table"][1], p["bucket_table"][1]))
                    continue
                es_file = []
                for a, b, v, node, prop in gd_scene_teks(rs):
                    pr_e = entri(rel, f"o/{a}", v, "ui")
                    pr_e["grup"] = f"{tampil} • {node}" + ("" if prop == "text" else f" ({prop})")
                    es_file.append(pr_e)
                for a, b, v, ktx, jenis in gd_res_teks(rs):
                    e = entri(rel, f"o/{a}", v, jenis)
                    e["grup"] = f"{tampil} • {ktx}"
                    es_file.append(e)
                catat_letak(rel, tampil, "o", es_file, gd_pemilik_biner(rs))
                entries.extend(es_file)
            elif low.endswith((".tscn", ".tres")):
                teks = data.decode("utf-8-sig")
                es_file = []
                for a, b, v, ktx, jenis, prop in gd_tscn_ambil(teks):
                    e = entri(rel, f"c/{a}", v, jenis)
                    e["grup"] = f"{tampil} • {ktx}" + ("" if prop in ("text", "") else f" ({prop})")
                    es_file.append(e)
                catat_letak(rel, tampil, "c", es_file, gd_pemilik_teks(teks))
                entries.extend(es_file)
            elif low.endswith((".gd", ".gdc")):
                if data[:4] == b"GDSC":
                    tok, aw = GdcSkrip(data, src.minor).deret(), "t"
                elif b"\0" in data[:4096]:
                    skrip += 1
                    continue
                else:
                    tok, aw = gd_token_teks(data.decode("utf-8-sig")), "s"
                bd = []
                ks = gd_skrip_kumpul(tok, banding=bd)
                banding.update(tok[i][1] for i in bd)
                kena = set(bd) | {x[0] for x in ks}
                lain.update(x[1] for i, x in enumerate(tok) if x[0] == "s" and i not in kena)
                for i, v, c, nm, k, t in ks:
                    skrip_tok.append((rel, tampil, aw, tok[i][2], v, c, nm, k, t))
            elif low.endswith(".po"):
                teks, _enc = dekode_teks(data)
                loc, isi = gd_po_baca(teks or "")
                if isi:
                    loc = loc or os.path.splitext(os.path.basename(rel))[0]
                    tabel.setdefault(loc, []).append((rel, isi))
                    tabel_po.update(x[2].split("[")[0] for x in isi)
            elif low.endswith(".json"):
                teks = data.decode("utf-8-sig")
                ada_j = set()
                for a, b, v, jenis, pem, _ in json_ambil(teks):
                    ada_j.add(a)
                    e = entri(rel, f"c/{a}", v, jenis)
                    if pem:
                        e["pembicara"] = pem
                    entries.append(e)
                if rel in gd_file or gd_file_teks(rel):     # field JSON buatan game, dinilai per field
                    for e in lepas_entri(rel, teks):
                        a = int(e["path"].split("/")[-1])
                        if a not in ada_j:
                            e["path"] = f"c/{a}"
                            entries.append(e)
            elif low.endswith(EKS_DIALOG_GODOT):
                teks = data.decode("utf-8-sig")
                for no, a, b, v, jenis, pem in baris_dialog_ambil(teks, "dtl" if low.endswith(".dtl") else "dialogue"):
                    e = entri(rel, f"l/{no}/{a}", v, jenis)
                    if pem:
                        e["pembicara"] = pem
                    entries.append(e)
        except Exception as ex:
            gagal[f"{os.path.splitext(low)[1]}: {str(ex)[:60]}"] += 1
    # string di properti buatan game: diputuskan per kelompok dari seluruh game
    pilih = gd_putuskan_letak(letak)
    n_letak = len(pilih)
    lain.update(x[4] for i, x in enumerate(letak) if i not in pilih and not x[7])
    for x, (rel, tampil, awalan, a, v, k, _kel, sudah) in enumerate(letak):
        if sudah or not k:
            continue
        if x in pilih or ai_on and nilai_calon_layak(v):
            e = entri(rel, f"{awalan}/{a}", v, "dialog")
            e["grup"] = f"{tampil} • {k.split(':')[1]}"
            if ai_on:
                e["ai_kunci"] = k
            (entries if x in pilih else calon).append(e)
    # string di skrip (.gd teks dan .gdc terkompilasi)
    pilih = gd_skrip_putuskan([(x[0], x[5], x[6], x[4]) for x in skrip_tok])
    lain.update(x[4] for i, x in enumerate(skrip_tok) if i not in pilih)
    campur = banding & lain                                 # dibandingkan dengan nilai yang tidak ikut diterjemahkan: jangan disentuh
    pilih = {x for x in pilih if skrip_tok[x][4] not in campur or skrip_tok[x][5] in ("tr", "prop")}
    pembicara = gd_pembicara_skrip([(x[0], x[5], x[6], x[4], x[8]) for x in skrip_tok], pilih)
    for x, (rel, tampil, aw, a, v, c, nm, k, _t) in enumerate(skrip_tok):
        if v in campur and x not in pilih:
            continue
        if x in pilih or k in gd_mau and kuat_teks(v) or ai_on and c != "tr" and nilai_calon_layak(v):
            e = entri(rel, f"{aw}/{a}", v, "dialog")
            e["grup"] = f"{tampil} • skrip ({nm.split('#')[0] or c})"
            if x in pembicara:
                e["pembicara"] = pembicara[x]
            if ai_on:
                e["ai_kunci"] = k
            (entries if x in pilih or k in gd_mau else calon).append(e)
    for e in entries:                                       # Inject mengganti pembandingnya di skrip dengan terjemahan yang sama
        if e["original"] in banding and e["original"] not in campur:
            e["banding"] = 1
    if n_letak or pilih:
        print(f"  Teks di properti buatan game: {n_letak}; teks di dalam skrip: {len(pilih)}.")
    # csv data biasa yang diimpor Godot sebagai "terjemahan" (kolom speaker, line, pose): bukan bahasa, isinya tidak pernah tampil
    bukan = [x for x in tabel if not RE_LOCALE_GD.match(x)]
    for x in bukan:
        del tabel[x]
    if bukan:
        print(f"  Tabel yang bukan bahasa dilewati: {', '.join(sorted(bukan)[:6])}.")
    # tabel terjemahan bawaan: terjemahkan SATU bahasa yang ada (bahasa itu lalu berisi bahasa Indonesia)
    if tabel:
        loc = pilih_locale_sumber(list(tabel))
        pr.gd_info["locale"] = loc
        pr.gd_info["semua_locale"] = sorted(tabel)
        for rel, isi in tabel[loc]:
            for path, teks, kunci, _ in isi:
                if not teks.strip():
                    continue
                e = entri(rel, path, teks, "tabel")
                e["grup"] = f"Tabel terjemahan [{loc}] {src.nama_tampil(rel)}"
                if kunci:
                    e["kunci"] = kunci
                entries.append(e)
        print(f"  Tabel terjemahan bawaan: bahasa {', '.join(sorted(tabel))} -> yang diterjemahkan: [{loc}] "
              f"(di dalam game pilih bahasa itu; isinya akan ber{nama_tujuan()}).")
    # teks scene yang sebenarnya KUNCI tabel terjemahan tidak diterjemahkan langsung
    if tabel_hash or tabel_po:
        sebelum = len(entries)
        # kunci berupa kalimat ("The rain stopped.") dan bahasa cadangan game tidak punya tabel: kalimat itulah yang tampil
        cadangan = gd_setelan_proyek(src, "internationalization/locale/fallback") or "en"
        ada_cadangan = any(x.split("_")[0] == cadangan.split("_")[0] for x in tabel)
        entries = [e for e in entries if e.get("kind") == "tabel" or not ada_cadangan and kuat_teks(e["original"]) == 2
                   or not (e["original"] in tabel_po or gd_kunci_ada(tabel_hash, e["original"]))]
        if len(entries) < sebelum:
            print(f"  {sebelum - len(entries)} teks scene adalah kunci tabel terjemahan -> diterjemahkan lewat tabelnya.")
    if ai_on or calon:
        try:
            entries = ai_pilah(pr, entries, calon, "Godot")
        except KeyboardInterrupt:
            raise
        except Exception as ex:
            catat_galat_diam()
            print(f"  [AI pilah] dilewati ({ex.__class__.__name__}); hasil memakai aturan lama.")
    if skrip:
        print(f"  {skrip} file skrip (.gde/.cs) tidak disentuh; teks yang ditulis langsung di skrip itu tidak ikut.")
    for alasan, n in gagal.most_common(5):
        print(f"  [Dilewati] {n} file: {alasan}")
    lapor_tak_terbaca(pr, bool(entries))
    return entries


def pilih_locale_sumber(locs):
    sumber = SET.get("bahasa_sumber", "otomatis")
    urutan = {"Jepang": ["ja", "jp", "ja_JP"], "Inggris": ["en", "en_US", "en_GB"], "Spanyol": ["es", "es_ES"],
              "Korea": ["ko", "ko_KR"], "Mandarin": ["zh", "zh_CN", "zh_Hans", "zh_TW", "zh_Hant"]}
    pilihan = urutan.get(sumber, []) + ["en", "en_US", "en_GB", "ja", "ja_JP", "jp"]
    for p in pilihan:
        for l in locs:
            if l.lower() == p.lower():
                return l
    return sorted(locs)[0]


def _gd_bangun(rel, data, daftar, lap, tabel_sumber, ikut=None):
    """Satu file Godot + [(entri, terjemahan)] -> (data_baru, jumlah dipakai), None bila jenis file tidak didukung.
    Entri tambahan AI pemilah (ai_pilah) boleh berada di posisi string mana pun; hasilnya dibaca ulang dan tiap
    terjemahan AI harus terbaca kembali (uji muat), kalau tidak -> ValueError."""
    low = rel.lower()
    ada_ai = any(e.get("ai_pilah") for e, _ in daftar) or bool(SET.get("asisten_gd_kunci"))
    if any(str(e["path"]).startswith(LEPAS) for e, _ in daftar):
        return _lepas_bangun(data, daftar, lap)
    if data[:4] in (b"RSRC", b"RSCC"):
        rs = GdRes(data)
        if rs.res and rs.res[-1][0] in ("Translation", "OptimizedTranslation", "PHashTranslation"):
            gg_t = {e["path"]: tl for e, tl in daftar}
            baru = gd_tabel_tulis(rs, gg_t)
            tabel_sumber[rel] = (rs, gg_t)
            n_ok = len(daftar)
        else:
            posisi = {}
            for x in gd_scene_teks(rs) + [(a, b, v, k, j) for a, b, v, k, j in gd_res_teks(rs)]:
                posisi[x[0]] = x[1]
            for x in gd_kumpul_letak(gd_pemilik_biner(rs)):
                posisi.setdefault(x[0], x[1])
            gg = []
            for e, tl in daftar:
                a = int(e["path"].split("/")[1])
                if a not in posisi:
                    lap.lewati(e, "posisi teks berubah (ekstrak ulang)")
                    continue
                gg.append((a, posisi[a], GdRes.ustr_baru(tl)))
            baru = rs.sambung(gg)
            n_ok = len(gg)
        cek = GdRes(baru)
        if len(cek.res) != len(rs.res):
            raise ValueError("jumlah resource berubah")
        if ada_ai:
            terbaca = {x[2] for x in gd_kumpul_letak(gd_pemilik_biner(cek))}
            hilang = [tl for e, tl in daftar if e.get("ai_pilah") and tl not in terbaca]
            if hilang:
                raise ValueError(f"uji muat: {len(hilang)} terjemahan tambahan AI tidak terbaca ulang")
        if rs.rscc:
            baru = gd_kemas_rscc(baru)       # tetap terkompresi seperti aslinya (mode Deflate)
        return baru, n_ok
    if low.endswith((".tscn", ".tres")):
        teks = data.decode("utf-8-sig")
        posisi = {a: b for a, b, *_ in gd_tscn_teks(teks)}
        for x in gd_kumpul_letak(gd_pemilik_teks(teks)):
            posisi.setdefault(x[0], x[1])
        gg = {}
        for e, tl in daftar:
            a = int(e["path"].split("/")[1])
            if a in posisi:
                gg[a] = (posisi[a], tl)
            else:
                lap.lewati(e, "posisi teks berubah (ekstrak ulang)")
        baru_t = gd_tscn_ganti(teks, gg)
        hasil_baca = gd_tscn_teks(baru_t)
        if len(hasil_baca) != len(gd_tscn_teks(teks)):
            raise ValueError("struktur resource teks berubah")
        if ada_ai:
            terbaca = {x[2] for x in hasil_baca}
            hilang = [tl for e, tl in daftar if e.get("ai_pilah") and tl not in terbaca]
            if hilang:
                raise ValueError(f"uji muat: {len(hilang)} terjemahan tambahan AI tidak terbaca ulang")
        return baru_t.encode("utf-8"), len(gg)
    if low.endswith(".po") and not any(str(e["path"]).startswith(LEPAS) for e, _ in daftar):
        teks, enc = dekode_teks(data)
        gg_t = {e["path"]: tl for e, tl in daftar}
        baru = gd_po_tulis(teks, gg_t)
        a, b = gd_po_baca(teks)[1], gd_po_baca(baru)[1]
        if [x[2] for x in a] != [x[2] for x in b] or any(y[1] != gg_t.get(x[0], x[1]) for x, y in zip(a, b)):
            raise ValueError("struktur .po berubah")
        tabel_sumber[rel] = (GdPo(teks, rel), gg_t)
        return enkode_teks(baru, enc), len(daftar)
    if data[:4] == b"GDSC":
        sk = GdcSkrip(data)
        ada = {x[2]: x[1] for x in sk.deret() if x[0] == "s"}
        gg = {}
        for e, tl in daftar:
            i = int(e["path"].split("/")[1])
            if ada.get(i) == e["original"]:
                gg[i] = tl
            else:
                lap.lewati(e, "posisi teks berubah (ekstrak ulang)")
        n_ok = len(gg)
        gg.update(gd_banding_ikut(sk.deret(), ikut, gg))
        baru = sk.tulis(gg)
        cek = GdcSkrip(baru)                                # uji muat: deretan token sama, hanya string yang dipilih berganti
        a, b = GdcSkrip(data).deret(), cek.deret()
        if [x[:1] + x[2:] for x in a] != [x[:1] + x[2:] for x in b] or \
                any(y[1] != gg.get(x[2], x[1]) for x, y in zip(a, b) if x[0] == "s"):
            raise ValueError("struktur skrip terkompilasi berubah")
        return baru, n_ok
    if low.endswith(".gd"):
        teks = data.decode("utf-8-sig")
        tok = gd_token_teks(teks)
        posisi = {x[2]: (x[4], x[1]) for x in tok if x[0] == "s"}
        gg = {}
        for e, tl in daftar:
            a = int(e["path"].split("/")[1])
            if a in posisi and posisi[a][1] == e["original"]:
                gg[a] = (posisi[a][0], tl)
            else:
                lap.lewati(e, "posisi teks berubah (ekstrak ulang)")
        n_ok = len(gg)
        gg.update({a: (posisi[a][0], tl) for a, tl in gd_banding_ikut(tok, ikut, gg).items()})
        bagian, i = [], 0
        for a in sorted(gg):
            b, baru = gg[a]
            bagian += [teks[i:a], gd_skrip_tutup(baru)]
            i = b
        bagian.append(teks[i:])
        baru_t = "".join(bagian)
        cek, lama = gd_token_teks(baru_t), gd_token_teks(teks)   # uji muat: deretan token sama, hanya isi string yang berganti
        if [x[0] for x in cek] != [x[0] for x in lama] or any(x[1] != y[1] for x, y in zip(cek, lama) if x[0] != "s"):
            raise ValueError("struktur skrip berubah")
        terbaca = {x[1] for x in cek if x[0] == "s"}
        if any(tl not in terbaca for _, tl in gg.values()):
            raise ValueError("terjemahan skrip tidak terbaca ulang")
        baru = baru_t.encode("utf-8")
        if data[:3] == b"\xef\xbb\xbf":
            baru = data[:3] + baru
        return baru, n_ok
    if low.endswith(".json"):
        teks = data.decode("utf-8-sig")
        posisi = {a: (b, aw) for a, b, v, j, p, aw in json_ambil(teks)}
        for a, b, v, _ in JsonPos(teks).str:
            posisi.setdefault(a, (b, ""))
        gg = {}
        for e, tl in daftar:
            a = int(e["path"].split("/")[1])
            if a in posisi:
                gg[a] = (posisi[a][0], tl, posisi[a][1])
            else:
                lap.lewati(e, "posisi teks berubah (ekstrak ulang)")
        baru = json_ganti(teks, gg).encode("utf-8")
        if data[:3] == b"\xef\xbb\xbf":
            baru = data[:3] + baru
        return baru, len(gg)
    if low.endswith(EKS_DIALOG_GODOT):
        teks = data.decode("utf-8-sig")
        ada = {(no, a): b for no, a, b, *_ in baris_dialog_ambil(teks, "dtl" if low.endswith(".dtl") else "dialogue")}
        gg = {}
        for e, tl in daftar:
            _, no, a = e["path"].split("/")
            no, a = int(no), int(a)
            if (no, a) in ada:
                gg[no] = (a, ada[(no, a)], tl)
            else:
                lap.lewati(e, "posisi teks berubah (ekstrak ulang)")
        return baris_dialog_ganti(teks, gg).encode("utf-8"), len(gg)
    return None


def gd_banding_ikut(tok, ikut, sudah):
    """String yang dibandingkan di skrip (== "Follow the light") ikut diganti dengan terjemahan teks yang tampil. -> {posisi: teks}"""
    if not ikut:
        return {}
    bd = []
    gd_pakai_string(tok, bd)
    return {tok[i][2]: ikut[tok[i][1]] for i in bd if tok[i][1] in ikut and tok[i][2] not in sudah}


class GdPo:
    """Tabel .po dengan antarmuka yang sama seperti tabel .translation, untuk mengisi bahasa lain."""

    def __init__(self, teks, rel=""):
        self.teks = teks
        loc, self.isi = gd_po_baca(teks)
        self.loc = loc or os.path.splitext(os.path.basename(rel))[0]


def gd_locale_tabel(rs):
    return rs.loc if isinstance(rs, GdPo) else gd_tabel_terjemahan(rs)[0]


def godot_inject(pr, entries, lap):
    src = GdSumber(pr)
    pola = KODE_GODOT
    jt = baca_jangan_terjemah(pr)
    per_file = {}
    for e in entries:
        r = jangan_terjemah_tolak(jt, e)
        if r:
            if (e.get("translation") or "").strip() and e["translation"] != e["original"]:
                lap.lewati(e, f"diblokir {r} -> asli dipakai")
            continue
        tl = terjemahan_valid(e, pola, lap)
        if tl is None:
            continue
        per_file.setdefault(e["file"], []).append((e, tl))
    hasil, tabel_sumber = {}, {}
    ai_lolos = set()
    # teks yang dibandingkan di skrip: semua kemunculannya harus memakai terjemahan yang sama, atau tidak diterjemahkan sama sekali
    bd = {e["original"]: 0 for e in entries if e.get("banding")}
    ikut = {}
    if bd:
        for e in entries:
            if e["original"] in bd and e.get("kind") != "tabel":
                bd[e["original"]] += 1
        ada = {}
        for daftar in per_file.values():
            for e, tl in daftar:
                if e["original"] in bd and e.get("kind") != "tabel":
                    ada.setdefault(e["original"], []).append(tl)
        for v, tls in ada.items():
            if len(tls) == bd[v]:
                ikut[v] = Counter(tls).most_common(1)[0][0]
        for rel in list(per_file):
            baru = []
            for e, tl in per_file[rel]:
                if e["original"] in ada and e.get("kind") != "tabel":
                    if e["original"] not in ikut:
                        lap.lewati(e, "teks ini dibandingkan di skrip game; terjemahkan semua kemunculannya -> asli dipakai")
                        continue
                    tl = ikut[e["original"]]
                baru.append((e, tl))
            per_file[rel] = baru
    if ikut:
        for rel in src.peta:
            if rel.lower().endswith((".gd", ".gdc")) and not GD_ADDON.search(rel):
                per_file.setdefault(rel, [])
    for rel, daftar in per_file.items():
        if rel not in src.peta:
            for e, _ in daftar:
                lap.lewati(e, "file tidak ada lagi di game")
            continue
        data = src.baca(rel)
        if not daftar and (not ikut or b"\0" in data[:4096] and data[:4] != b"GDSC"):
            continue
        try:
            r = _gd_bangun(rel, data, daftar, lap, tabel_sumber, ikut)
        except Exception as ex:
            ai = [(e, tl) for e, tl in daftar if e.get("ai_pilah")]
            r = None
            if ai:
                # uji muat / tulis gagal dengan teks tambahan AI: batalkan kelompok AI, coba lagi tanpa itu
                kunci = {e["ai_pilah"] for e, _ in ai}
                print(f"  [!] {rel}: gagal dengan teks tambahan AI ({str(ex)[:60]}); {len(kunci)} kelompok dibatalkan.")
                for e, _ in ai:
                    lap.lewati(e, f"uji muat gagal ({str(ex)[:50]}) -> kelompok AI dibatalkan, asli dipakai")
                tandai_ai_gagal(pr, kunci, str(ex))
                sisa = [(e, tl) for e, tl in daftar if not e.get("ai_pilah")]
                try:
                    r = _gd_bangun(rel, data, sisa, lap, tabel_sumber, ikut) if sisa else None
                except Exception as ex2:
                    for e, _ in sisa:
                        lap.lewati(e, f"file {rel} gagal ditulis ulang ({str(ex2)[:60]}) -> asli dipakai")
                    continue
                if r is None:
                    continue
            else:
                for e, _ in daftar:
                    lap.lewati(e, f"file {rel} gagal ditulis ulang ({str(ex)[:60]}) -> asli dipakai")
                continue
        else:
            ai_lolos |= {e["ai_pilah"] for e, _ in daftar if e.get("ai_pilah")}
        if r is None:
            for e, _ in daftar:
                lap.lewati(e, f"jenis file {os.path.splitext(rel)[1] or rel} belum bisa disuntik -> asli dipakai")
            continue
        if not daftar and r[0] == data:
            continue
        hasil[rel], n_ok = r
        lap.dipakai += n_ok
    diisi = []
    if tabel_sumber and SET.get("godot_semua_bahasa", True):
        diisi = gd_isi_bahasa_lain(src, tabel_sumber, hasil)
    try:
        gd_lapor_bahasa(src, tabel_sumber, diisi)
    except Exception:
        catat_galat_diam()
    n = gd_tulis(pr, src, hasil)
    if ai_lolos:
        try:
            pustaka_terbukti(pr, ai_lolos)
            print("  Uji muat: file berisi teks tambahan AI terbaca normal.")
        except Exception:
            catat_galat_diam()
    return n


def gd_setelan_proyek(src, kunci):
    """Nilai String setelan di project.binary (mis. 'internationalization/locale/fallback') atau None."""
    for rel in ("project.binary", "engine.cfb"):
        if rel not in src.peta:
            continue
        try:
            d = src.baca(rel)
        except Exception:
            return None
        for k in (kunci, kunci.replace("internationalization/", "")):
            b = k.encode()
            i = d.find(struct.pack("<I", len(b)) + b)
            if i < 0:
                continue
            p = i + 4 + len(b) + 4
            if p + 8 <= len(d) and struct.unpack_from("<I", d, p)[0] & 0xFFFF == 4:
                n = struct.unpack_from("<I", d, p + 4)[0]
                return d[p + 8:p + 8 + n].decode("utf-8", "replace")
    return None


def gd_lapor_bahasa(src, tabel_sumber, diisi):
    """Ringkasan bahasa yang dipakai game setelah Inject, supaya terjemahan yang tidak tampil bisa dilacak."""
    if not tabel_sumber:
        return
    loc = sorted({gd_locale_tabel(rs) for rs, _ in tabel_sumber.values()})
    cadangan = gd_setelan_proyek(src, "internationalization/locale/fallback") or "en"
    uji = gd_setelan_proyek(src, "internationalization/locale/test")
    print(f"  Bahasa game: tabel yang kamu terjemahkan [{', '.join(loc)}]"
          + (f", ikut diisi [{', '.join(diisi)}]" if diisi else "") + f"; bahasa cadangan proyek: {cadangan}"
          + (f"; bahasa uji dipaksa: {uji}" if uji else "") + ".")
    skrip = [rel for rel in src.peta if rel.lower().endswith((".gd", ".gdc", ".gde"))]
    ganti = []
    for rel in skrip[:400]:
        try:
            if b"set_locale" in src.baca(rel):
                ganti.append(rel)
        except Exception:
            pass
    if ganti:
        print(f"  [!] Skrip game mengatur bahasanya sendiri (set_locale di {', '.join(os.path.basename(x) for x in ganti[:3])}). "
              "Bila terjemahan tidak tampil, pilih bahasa yang tabelnya diterjemahkan di menu bahasa game.")


def gd_isi_bahasa_lain(src, tabel_sumber, hasil):
    """Game Godot memilih tabel menurut bahasa HP (atau pilihan bahasa di game), lalu bahasa cadangan proyek. Bila
    hanya satu bahasa yang diterjemahkan, HP berbahasa lain menampilkan tabel lain dan terjemahan tampak 'tidak masuk'
    padahal Inject berhasil. Tabel bahasa lain diisi terjemahan yang sama per kunci. -> daftar locale yang diisi."""
    loc_sumber = {gd_locale_tabel(rs) for rs, _ in tabel_sumber.values()}
    diisi = []
    po = {}
    for rs, gg in tabel_sumber.values():
        if isinstance(rs, GdPo):
            po.update({k: gg[p] for p, _, k, _ in rs.isi if p in gg})
    for rel in sorted(src.peta) if po else ():
        if rel in tabel_sumber or not rel.lower().endswith(".po"):
            continue
        try:
            teks, enc = dekode_teks(src.baca(rel))
            lain = GdPo(teks or "", rel)
            gg = {p: po[k] for p, _, k, _ in lain.isi if k in po}
            if gg and lain.loc not in loc_sumber:
                hasil[rel] = enkode_teks(gd_po_tulis(teks, gg), enc)
                diisi.append(f"{lain.loc} ({len(gg)})")
        except Exception as ex:
            print(f"  [!] Tabel {rel} tidak ikut diisi ({str(ex)[:60]}).")
    for rel in sorted(src.peta):
        if rel in tabel_sumber or not rel.lower().endswith((".translation", ".res")):
            continue
        try:
            data = src.baca(rel)
            if data[:4] not in (b"RSRC", b"RSCC"):
                continue
            rs = GdRes(data)
            if not rs.res or rs.res[-1][0] not in ("Translation", "OptimizedTranslation", "PHashTranslation"):
                continue
            loc = gd_tabel_terjemahan(rs)[0]
            if loc in loc_sumber:
                continue
            gg = {}
            for rs_s, gg_s in tabel_sumber.values():
                if isinstance(rs_s, GdPo):
                    continue
                gg.update(gd_tabel_ikut(rs_s, gg_s, rs))
            if not gg:
                continue
            baru = gd_tabel_tulis(rs, gg)
            if len(GdRes(baru).res) != len(rs.res):
                raise ValueError("jumlah resource berubah")
            hasil[rel] = gd_kemas_rscc(baru) if rs.rscc else baru
            diisi.append(f"{loc} ({len(gg)})")
        except Exception as ex:
            print(f"  [!] Tabel {rel} tidak ikut diisi ({str(ex)[:60]}).")
    if diisi:
        print(f"  Tabel bahasa lain ikut diisi terjemahanmu: {', '.join(diisi)}. Game tampil ber{nama_tujuan()} apa pun "
              "bahasa HP atau pilihan bahasanya (matikan: SET godot_semua_bahasa false).")
    return diisi


def gd_tulis(pr, src, hasil):
    """Tulis file hasil ke PCK (dibangun ulang dari salinan asli) / file lepas. -> jumlah file diubah."""
    per_pck = {}
    n = 0
    for rel, data in hasil.items():
        jenis, a, b = src.peta[rel]
        if jenis == "pck":
            per_pck.setdefault(id(a), (a, {}))[1][b] = data
        else:
            pr.cadangkan(a)
            with open(a, "wb") as f:
                f.write(data)
            n += 1
    renggang = [pk for pk in src.pck if pk.renggang and not pk.terenkripsi]
    for pk in renggang:                                     # Android: ukuran tiap file lepas tercatat di assets.sparsepck
        _, ganti = per_pck.pop(id(pk), (pk, {}))
        for nama, data in ganti.items():
            p = pk.jalur_renggang(nama)
            pr.cadangkan(p)
            with open(p, "wb") as f:
                f.write(data)
            n += 1
        per = {pk.rel(k): k for k in pk.files}
        ganti.update({per[rel]: data for rel, data in hasil.items() if rel in per})
        if ganti:
            pr.cadangkan(pk.lokasi)
            asli = Pck(pr._dest(pk.lokasi))
            asli.lokasi = pk.lokasi
            asli.tulis_ulang(pk.lokasi, ganti)
    for pk, ganti in per_pck.values():
        pr.cadangkan(pk.lokasi)
        bersih = Pck(pr._dest(pk.lokasi))
        print(f"  Membangun ulang {os.path.basename(pk.lokasi)} ({len(ganti)} file diganti) ...")
        bersih.tulis_ulang(pk.lokasi, ganti)
        cek = Pck(pk.lokasi)
        for nama, data in ganti.items():
            if cek.baca(nama) != data:
                raise RuntimeError(f"verifikasi PCK gagal pada {nama}")
        n += len(ganti)
    return n


