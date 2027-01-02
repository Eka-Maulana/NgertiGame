# Bagian dari penerjemah.py (utilitas). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
# ==========================================================
# UTILITAS
# ==========================================================
def _baca(*a, **k):
    """Baca isi file lalu langsung tutup (hindari ResourceWarning: unclosed file)."""
    with open(*a, **k) as f:
        return f.read()


def _baca_peta(path):
    """Isi file untuk dibaca acak tanpa memuat semuanya ke memori (mmap: hanya bagian yang disentuh yang dibaca).
    Potongannya tetap bytes. File kosong atau yang tidak bisa dipetakan dibaca seperti biasa."""
    import mmap
    try:
        with open(path, "rb") as f:
            return mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
    except (OSError, ValueError):
        return _baca(path, "rb")


_GALAT_DIAM = {"kunci": threading.Lock(), "sudah": set(), "jumlah": 0}


def catat_galat_diam():
    """Dipanggil di blok `except` yang sengaja diam (galat boleh diabaikan, program jalan terus).
    Galatnya tetap tidak ditampilkan, tapi dicatat ke _kerja/galat_diam.log supaya masalah di HP pengguna bisa
    dilacak (ikut di "Kirim log"). Galat yang sama dari tempat yang sama dicatat sekali per proses, paling banyak
    200 catatan, berkas dipangkas bila lewat 512 KB, dan fungsi ini sendiri tidak pernah menimbulkan galat."""
    try:
        jenis, nilai, tb = sys.exc_info()
        if jenis is None:
            return
        tempat = f"{os.path.basename(tb.tb_frame.f_code.co_filename)}:{tb.tb_lineno} {tb.tb_frame.f_code.co_name}"
        while tb.tb_next is not None:
            tb = tb.tb_next
        asal = f"{os.path.basename(tb.tb_frame.f_code.co_filename)}:{tb.tb_lineno}"
        del tb
        tanda = (tempat, jenis.__name__)
        with _GALAT_DIAM["kunci"]:
            if tanda in _GALAT_DIAM["sudah"] or _GALAT_DIAM["jumlah"] >= 200:
                return
            _GALAT_DIAM["sudah"].add(tanda)
            _GALAT_DIAM["jumlah"] += 1
            pesan = str(nilai).replace("\n", " ")[:300]
            sensor = globals().get("sensor_rahasia")
            if sensor:
                pesan = sensor(pesan)
            f = os.path.join(KERJA, "galat_diam.log")
            os.makedirs(KERJA, exist_ok=True)
            if os.path.exists(f) and os.path.getsize(f) > 512 * 1024:
                with open(f, "rb") as b:
                    b.seek(-256 * 1024, 2)
                    sisa = b.read()
                with open(f, "wb") as b:
                    b.write(sisa[sisa.find(b"\n") + 1:])
            with open(f, "a", encoding="utf-8") as b:
                b.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} versi {VERSI} | {tempat} | "
                        f"{jenis.__name__}: {pesan} | asal {asal}\n")
    except Exception:       # pencatat galat tidak boleh menimbulkan galat sendiri
        pass


def baca_json_berkas(*a, **k):
    with open(*a, **k) as f:
        return json.load(f)


# ---------- pola besar yang jarang cocok: disaring dulu dengan kata wajibnya ----------
# Huruf yang disamakan re.I tetapi tidak oleh lower() (tabel khusus modul re), dan İ yang lower()-nya dua huruf.
# (?-i:...) di depan: karena re.I, kelas ini juga mengenai s, k, i biasa (sama dengan \u017f, \u212a, \u0130), jadi dulu setiap kalimat yang
# memuat satu saja tanda bukan ASCII (\u2026, \u300c\u300d) dianggap aneh dan semua pola dijalankan utuh.
_RE_HURUF_ANEH = re.compile(r"(?=(?-i:[^\x00-\x7f]))" "[\u0130\xb5\u0131\u017f\u0345\u0390\u03b0\u03b2\u03b5\u03b8\u03b9\u03ba\u03bc\u03c0\u03c1\u03c2\u03c3\u03c6\u03d0\u03d1\u03d5\u03d6\u03f0\u03f1\u03f5\u212a"
                            "\u0432\u0434\u043e\u0441\u0442\u044a\u0463\u1c80-\u1c88\u1e61\u1e9b\u1e9e\u1fbe\u1fd3\u1fe3\ua64b\ufb05\ufb06]", re.I)
_TEKS_KECIL = [(None, None)]         # (teks terakhir, huruf kecilnya atau None bila memuat huruf aneh): teks yang sama ditanya puluhan kali


def teks_kecil(t):
    """t.lower(), atau None bila perbandingan huruf kecil tidak pasti sama dengan re.I."""
    a = _TEKS_KECIL[0]
    if a[0] is t:
        return a[1]
    k = None if not t.isascii() and _RE_HURUF_ANEH.search(t) else t.lower()
    _TEKS_KECIL[0] = (t, k)
    return k


def _awal_pola(isi):
    """Potongan huruf pembuka pohon pola: himpunan 'pasti diawali salah satu dari ini' ('' = tidak diketahui)."""
    run = ""
    for op, arg in isi:
        nm = str(op)
        if nm == "LITERAL":
            run += chr(arg)
        elif nm == "SUBPATTERN" and not arg[1] and not arg[2]:
            return {run + x for x in _awal_pola(arg[3])}
        elif nm == "BRANCH":
            return {run + x for b in arg[1] for x in _awal_pola(b)}
        else:
            break
    return {run}


def _kata_wajib(isi, kecil):
    """Potongan huruf yang pasti ada di setiap teks yang cocok dengan pohon pola ini: himpunan 'salah satu dari ini', atau None."""
    calon, run, isi = [], "", list(isi)
    for k, (op, arg) in enumerate(isi + [(None, None)]):
        nm = str(op)
        if nm == "LITERAL":
            run += chr(arg)
            continue
        if run:
            calon.append({run + x for x in _awal_pola(isi[k:k + 1])})        # "t(?:ranslat|l)" -> translat, tl
            run = ""
        if nm == "SUBPATTERN":
            x = _kata_wajib(arg[3], kecil) if not arg[1] and not arg[2] else None
        elif nm == "BRANCH":
            bag = [_kata_wajib(b, kecil) for b in arg[1]]
            x = None if any(b is None for b in bag) else set().union(*bag)
        elif nm in ("MAX_REPEAT", "MIN_REPEAT", "POSSESSIVE_REPEAT"):
            x = _kata_wajib(arg[2], kecil) if arg[0] >= 1 else None
        elif nm == "ATOMIC_GROUP":
            x = _kata_wajib(arg, kecil)
        else:
            x = None
        if x:
            calon.append(x)
    if not calon:
        return None
    k = max(calon, key=lambda c: (min(min(map(len, c)), 4), -len(c)))        # potongan terpanjang, lalu yang pilihannya paling sedikit
    return {x.lower() for x in k} if kecil else k


def _cabang_pola(p):
    """'a|b(c|d)|[|]' -> ['a', 'b(c|d)', '[|]']: pilihan di tingkat paling luar."""
    out, dalam, awal, i, kelas = [], 0, 0, 0, False
    while i < len(p):
        c = p[i]
        if c == "\\":
            i += 2
            continue
        if kelas:
            kelas = c != "]" or i == kelas_awal
        elif c == "[":
            kelas, kelas_awal = True, i + 1 + (p[i + 1:i + 2] == "^")
        elif c == "(":
            dalam += 1
        elif c == ")":
            dalam -= 1
        elif c == "|" and not dalam:
            out.append(p[awal:i])
            awal = i + 1
        i += 1
    return out + [p[awal:]]


class _KataSerentak:
    """Kata wajib semua PolaTersaring dicari sekaligus dalam satu lintasan Rust (Aho-Corasick), lalu hasilnya dipakai semua pola untuk teks
    yang sama. Satu terjemahan ditanya belasan pola dengan ratusan kata; satu per satu di Python makan separuh waktu Cek mutu.
    Tanpa pustaka Rust: tidak dipakai, tiap pola mencari katanya sendiri."""

    def __init__(self):
        self.kata, self.nomor, self.cari, self.mati, self.kunci = [], {}, None, False, threading.Lock()
        self.ingat = ((None, None), (None, None))              # dua teks terakhir (terjemahan & aslinya)

    def daftar(self, kata):
        """Daftarkan kata sebuah pola. -> False bila ada kata yang tidak bisa dicari lewat Rust."""
        if any(not k or "\0" in k for k in kata):
            return False
        with self.kunci:
            for k in kata:
                if k not in self.nomor:
                    self.nomor[k] = len(self.kata)
                    self.kata.append(k)
                    self.cari = None
            self.ingat = ((None, None), (None, None))
        return True

    def di(self, kecil):
        """Himpunan kata terdaftar yang ada di teks (huruf kecil), atau None bila Rust tidak tersedia."""
        a, b = self.ingat
        if a[0] is kecil:
            return a[1]
        if b[0] is kecil:
            return b[1]
        if self.mati or not SET.get("gunakan_rust_core", True):
            return None
        try:
            cari, kata = self.cari or self._siapkan()
            h = [kata[i] for i in cari(kecil.encode("utf-8"))]
        except UnicodeEncodeError:
            return None
        except Exception:
            self.mati = True
            return None
        if kata is self.kata and self.cari is not None:
            self.ingat = ((kecil, h), a)
        return h

    def _siapkan(self):
        inti = inti_rust()
        if inti is None or not inti.ada("ac_cari_ke"):
            raise ValueError("inti Rust tidak ada")
        with self.kunci:
            self.cari = (inti.pencocok_cepat(self.kata), self.kata)
            return self.cari


_KATA_SERENTAK = _KataSerentak()


class PolaTersaring:
    """Pembungkus re.Pattern untuk pola panjang (puluhan pilihan kata) yang dijalankan di tiap baris. Tiap pilihan punya kata wajib;
    yang katanya tidak ada di teks pasti tidak cocok, jadi hanya pilihan yang mungkin yang dijalankan (biasanya tidak satu pun).
    Hasilnya sama persis dengan pola aslinya. Hanya untuk pola tanpa grup penangkap."""
    __slots__ = ("pola", "pattern", "flags", "groups", "_kecil", "_kata", "_cabang", "_jadi", "_satu", "_peta")
    MAKS_JADI = 60

    def __init__(self, pola):
        self.pola = pola
        self.pattern, self.flags, self.groups = pola.pattern, pola.flags, pola.groups
        self._kecil, self._kata, self._peta = bool(pola.flags & re.I), None, None

    def _siap(self):
        try:
            if self.groups:
                raise ValueError
            try:
                from re import _parser as pr
            except ImportError:
                import sre_parse as pr
            cb = _cabang_pola(self.pattern)
            kata, selalu = {}, set()
            for i, c in enumerate(cb):
                k = _kata_wajib(pr.parse(c, self.flags), bool(self.flags & re.I))
                if not k:
                    selalu.add(i)
                for x in k or ():
                    kata.setdefault(x, set()).add(i)
            self._cabang, self._jadi, self._satu = cb, {}, {}
            if self._kecil and len(kata) >= 8 and _KATA_SERENTAK.daftar(list(kata)):
                self._peta = {x: frozenset(v) for x, v in kata.items()}
            self._kata = (tuple((x, frozenset(v)) for x, v in kata.items()), frozenset(selalu))
        except Exception:                        # versi Python lain: jalankan pola seperti biasa
            self._kata = ()
        return self._kata

    def untuk(self, t):
        """Pola yang cukup dijalankan pada teks ini, atau None bila pasti tidak cocok."""
        kata = self._kata if self._kata is not None else self._siap()
        if not kata:
            return self.pola
        kecil = t
        if self._kecil:
            kecil = teks_kecil(t)
            if kecil is None:
                return self.pola
        kena = kata[1]
        ada = _KATA_SERENTAK.di(kecil) if self._peta else None
        if ada is not None:
            peta = self._peta
            for k in ada:
                if k in peta:
                    kena = kena | peta[k]
        else:
            for k, i in kata[0]:
                if k in kecil:
                    kena = kena | i
        if not kena:
            return None
        r = self._jadi.get(kena)
        if r is None:
            if len(kena) == len(self._cabang):
                return self.pola
            if len(self._jadi) >= self.MAKS_JADI:      # terlalu banyak gabungan: tiap pilihan dicoba sendiri; tidak ada = pasti tidak cocok
                for i in kena:
                    p = self._satu.get(i)
                    if p is None:
                        p = self._satu[i] = re.compile(self._cabang[i], self.flags)
                    if p.search(t):
                        return self.pola
                return None
            r = self._jadi[kena] = re.compile("|".join(self._cabang[i] for i in sorted(kena)), self.flags)
        return r

    def search(self, t):
        r = self.untuk(t)
        return r and r.search(t)

    def match(self, t):
        r = self.untuk(t)
        return r and r.match(t)

    def fullmatch(self, t):
        r = self.untuk(t)
        return r and r.fullmatch(t)

    def finditer(self, t):
        r = self.untuk(t)
        return r.finditer(t) if r else iter(())

    def findall(self, t):
        r = self.untuk(t)
        return r.findall(t) if r else []

    def sub(self, ganti, t):
        r = self.untuk(t)
        return r.sub(ganti, t) if r else t


# ---------- inti native Rust (ngerti_core) lewat ctypes; tanpa pustaka -> jalur Python, hasil sama ----------
class _IntiRust:
    FUNGSI = ("ng_xor", "ng_rgss_dekripsi", "ng_rgss_ekstrak", "ng_unity_pindai", "ng_zstd_buka", "ng_fastlz_buka",
              "ng_ac_baru", "ng_ac_cari", "ng_ac_hapus", "ng_sig_lzss_buka", "ng_sig_lzss_kemas", "ng_age_lzss",
              "ng_esc_lzw_buka", "ng_dsc_buka", "ng_tlg5_buka", "ng_tlg6_buka", "ng_wolf_arsip_buka",
              "ng_wolf_arsip_ganti", "ng_wolf_arsip_buat", "ng_wolf_data_buka", "ng_wolf_data_tutup",
              "ng_brotli_dekompres", "ng_brotli_kompres", "ng_kunci_aes_cari", "ng_lz4_kompres", "ng_lz4_buka_ke",
              "ng_oodle_buka", "ng_pindai_kalimat", "ng_ac_cari_ke", "ng_js_baca", "ng_js_periksa",
              "ng_js_pembanding", "ng_js_regex")

    def __init__(self, lib, path):
        import ctypes as C
        self.C, self.lib, self.path = C, lib, path
        P, S, U8 = C.c_void_p, C.c_size_t, C.POINTER(C.c_ubyte)
        self._ada = {n for n in self.FUNGSI if hasattr(lib, n)}
        for n, arg, res in (("ng_bebas", [P, S], None), ("ng_xor", [P, S, C.c_ubyte], C.c_int),
                            ("ng_rgss_dekripsi", [P, S, C.c_uint32], C.c_int),
                            ("ng_rgss_ekstrak", [C.c_char_p, C.c_char_p, C.POINTER(C.c_uint32)], C.c_int),
                            ("ng_unity_pindai", [P, S, C.POINTER(U8), C.POINTER(S)], C.c_int),
                            ("ng_pindai_kalimat", [C.c_char_p, S, C.POINTER(U8), C.POINTER(S)], C.c_int),
                            ("ng_js_baca", [C.c_char_p, S, C.POINTER(U8), C.POINTER(S)], C.c_int),
                            ("ng_js_periksa", [C.c_char_p, S, C.POINTER(U8), C.POINTER(S)], C.c_int),
                            ("ng_js_pembanding", [C.c_char_p, S, C.POINTER(U8), C.POINTER(S)], C.c_int),
                            ("ng_js_regex", [C.c_char_p, S, C.POINTER(U8), C.POINTER(S)], C.c_int),
                            ("ng_zstd_buka", [P, S, S, C.POINTER(U8), C.POINTER(S)], C.c_int),
                            ("ng_oodle_buka", [P, S, S, C.POINTER(U8), C.POINTER(S)], C.c_int),
                            ("ng_fastlz_buka", [P, S, S, C.POINTER(U8), C.POINTER(S)], C.c_int),
                            ("ng_brotli_dekompres", [P, S, S, C.POINTER(U8), C.POINTER(S)], C.c_int),
                            ("ng_brotli_kompres", [P, S, C.c_uint32, C.c_uint32, P, S, C.POINTER(U8), C.POINTER(S)], C.c_int),
                            ("ng_lz4_kompres", [P, S, C.POINTER(U8), C.POINTER(S)], C.c_int),
                            ("ng_lz4_buka_ke", [C.c_char_p, S, P, S], C.c_int64),
                            ("ng_ac_baru", [P, S], P), ("ng_ac_cari", [P, P, S, C.POINTER(U8), C.POINTER(S)], C.c_int),
                            ("ng_ac_hapus", [P], None),
                            ("ng_sig_lzss_buka", [P, S, S, C.POINTER(U8), C.POINTER(S)], C.c_int),
                            ("ng_sig_lzss_kemas", [P, S, C.POINTER(U8), C.POINTER(S)], C.c_int),
                            ("ng_age_lzss", [P, S, S, S, C.POINTER(U8), C.POINTER(S)], C.c_int),
                            ("ng_esc_lzw_buka", [P, S, C.POINTER(U8), C.POINTER(S)], C.c_int),
                            ("ng_dsc_buka", [P, S, C.POINTER(U8), C.POINTER(S)], C.c_int),
                            ("ng_tlg5_buka", [P, S, S, S, S, S, C.POINTER(U8), C.POINTER(S)], C.c_int),
                            ("ng_tlg6_buka", [P, S, S, S, S, S, C.POINTER(U8), C.POINTER(S)], C.c_int),
                            ("ng_wolf_arsip_buka", [P, S, C.POINTER(U8), C.POINTER(S)], C.c_int),
                            ("ng_wolf_arsip_ganti", [P, S, P, S, C.POINTER(U8), C.POINTER(S)], C.c_int),
                            ("ng_wolf_arsip_buat", [P, S, C.c_uint32, C.POINTER(U8), C.POINTER(S)], C.c_int),
                            ("ng_wolf_data_buka", [P, S, C.c_uint32, C.POINTER(U8), C.POINTER(S)], C.c_int),
                            ("ng_wolf_data_tutup", [P, S, C.c_uint32, P, S, C.POINTER(U8), C.POINTER(S)], C.c_int),
                            ("ng_kunci_aes_cari", [P, S, C.POINTER(C.c_uint64), S, S, C.c_uint32, P, S, S,
                                                   C.POINTER(C.c_uint64), C.POINTER(C.c_uint64)], C.c_int)):
            if hasattr(lib, n):
                f = getattr(lib, n)
                f.argtypes, f.restype = arg, res

    def ada(self, nama):
        if nama == "tlg_buka":
            return {"ng_tlg5_buka", "ng_tlg6_buka"} <= self._ada
        if nama == "js_pembanding_ast":
            return "ng_js_pembanding" in self._ada
        return ("ng_" + nama) in self._ada

    def _buf(self, data):
        b = (self.C.c_ubyte * max(1, len(data))).from_buffer_copy(bytes(data) or b"\0")
        return b

    def _hasil(self, fn, *args):
        C = self.C
        out, n = C.POINTER(C.c_ubyte)(), C.c_size_t()
        r = fn(*args, C.byref(out), C.byref(n))
        if r != 0:
            raise ValueError(f"inti Rust gagal (kode {r})")
        try:
            return C.string_at(out, n.value) if n.value else b""
        finally:
            self.lib.ng_bebas(C.cast(out, C.c_void_p), n.value)

    def kunci_aes_cari(self, raw, rentang, langkah, mode, blok, batas=0):
        """-> (posisi kunci atau None, jumlah kandidat diuji). raw tidak disalin."""
        C = self.C
        r = (C.c_uint64 * max(1, 2 * len(rentang)))(*[x for ab in rentang for x in ab])
        pos, n = C.c_uint64(), C.c_uint64()
        kode = self.lib.ng_kunci_aes_cari(bytes(raw), len(raw), r, len(rentang), langkah, mode, bytes(blok), len(blok),
                                          batas, C.byref(pos), C.byref(n))
        if kode < 0:
            raise ValueError(f"inti Rust gagal (kode {kode})")
        return (pos.value if kode == 0 else None), n.value

    def xor(self, data, kunci):
        b = self._buf(data)
        self.lib.ng_xor(b, len(data), kunci)
        return bytes(b)[:len(data)]

    def rgss_dekripsi(self, data, kunci):
        b = self._buf(data)
        self.lib.ng_rgss_dekripsi(b, len(data), kunci & 0xFFFFFFFF)
        return bytes(b)[:len(data)]

    def rgss_ekstrak(self, path, tujuan):
        n = self.C.c_uint32()
        r = self.lib.ng_rgss_ekstrak(os.fsencode(path), os.fsencode(tujuan), self.C.byref(n))
        if r != 0:
            raise ValueError(f"arsip RGSS gagal dibuka (kode {r})")
        return n.value

    def unity_pindai(self, raw):
        b = self._buf(raw)
        data, hasil, p = self._hasil(self.lib.ng_unity_pindai, b, len(raw)), [], 0
        while p + 12 <= len(data):
            o, u, ln = struct.unpack_from("<III", data, p)
            hasil.append((o, u, data[p + 12:p + 12 + ln].decode("utf-8")))
            p += 12 + ln
        return hasil

    def pindai_kalimat(self, raw):
        """-> [(jenis, bytes)] deretan yang mungkin kalimat (0 UTF-8, 1 UTF-16LE, 2 Shift-JIS). raw tidak disalin."""
        raw = raw if isinstance(raw, bytes) else bytes(raw)
        data, hasil, p = self._hasil(self.lib.ng_pindai_kalimat, raw, len(raw)), [], 0
        while p + 5 <= len(data):
            ln = int.from_bytes(data[p + 1:p + 5], "little")
            hasil.append((data[p], data[p + 5:p + 5 + ln]))
            p += 5 + ln
        return hasil

    # --- kode JavaScript plugin (lihat inti/src/js.rs). Teks dengan surrogate lepas -> UnicodeEncodeError (ValueError): jalur Python
    def js_baca(self, src):
        """-> (literal [(a, b, kutip)], regex [(a, b)], templat [(a, b)], topeng, konteks [(jenis, nama, arg, wadah)])"""
        b = src.encode("utf-8")
        d = self._hasil(self.lib.ng_js_baca, b, len(b))
        u, p = struct.Struct("<I").unpack_from, 4
        lits, kon, n = [], [], u(d, 0)[0]
        for _ in range(n):
            a, z, q, j, arg, ln = struct.unpack_from("<6I", d, p)
            p += 24
            nm = d[p:p + ln].decode("utf-8")
            p += ln
            ln = u(d, p)[0]
            lits.append((a, z, chr(q)))
            kon.append((j, nm, arg, d[p + 4:p + 4 + ln].decode("utf-8")))
            p += 4 + ln
        bag = []
        for _ in range(2):
            n = u(d, p)[0]
            x = struct.unpack_from(f"<{2 * n}I", d, p + 4)
            bag.append(list(zip(x[::2], x[1::2])))
            p += 4 + 8 * n
        return lits, bag[0], bag[1], d[p:].decode("utf-8"), kon

    def js_periksa(self, src):
        """-> () bila sah, atau (baris, kolom, pesan)."""
        b = src.encode("utf-8")
        d = self._hasil(self.lib.ng_js_periksa, b, len(b))
        return (*struct.unpack_from("<2I", d), d[8:].decode("utf-8", "replace")) if d else ()

    def js_pembanding_ast(self, src):
        """-> [(a, b)] literal yang dipakai sebagai pembanding menurut pohon kode. ValueError = tidak bisa diurai."""
        b = src.encode("utf-8")
        d = self._hasil(self.lib.ng_js_pembanding, b, len(b))
        x = struct.unpack(f"<{len(d) // 4}I", d)
        return list(zip(x[::2], x[1::2]))

    def js_regex(self, pola, bendera, teks):
        """Jalankan regex dengan aturan JavaScript -> [[utuh, kelompok 1, ...]] (None = kelompok tidak ikut cocok)."""
        b = "\0".join((pola, bendera, teks)).encode("utf-8")
        d, p, out = self._hasil(self.lib.ng_js_regex, b, len(b)), 4, []
        for _ in range(struct.unpack_from("<I", d)[0]):
            n, m = struct.unpack_from("<I", d, p)[0], []
            p += 4
            for _ in range(n):
                ln = struct.unpack_from("<I", d, p)[0]
                p += 4
                if ln == 0xFFFFFFFF:
                    m.append(None)
                else:
                    m.append(d[p:p + ln].decode("utf-8", "replace"))
                    p += ln
            out.append(m)
        return out

    def zstd_buka(self, data, batas):
        return self._hasil(self.lib.ng_zstd_buka, self._buf(data), len(data), batas)

    def oodle_buka(self, data, ukuran):
        return self._hasil(self.lib.ng_oodle_buka, self._buf(data), len(data), ukuran)

    def brotli_dekompres(self, data, batas=1 << 31):
        return self._hasil(self.lib.ng_brotli_dekompres, self._buf(data), len(data), batas)

    def brotli_kompres(self, data, kualitas=5, lgwin=0, metadata=b""):
        return self._hasil(self.lib.ng_brotli_kompres, self._buf(data), len(data), kualitas, lgwin,
                           self._buf(metadata), len(metadata))

    def lz4_kompres(self, data):
        try:
            return self._hasil(self.lib.ng_lz4_kompres, self._buf(data), len(data))
        except (ValueError, AttributeError):
            return None

    def lz4_buka_ke(self, src, dst, mulai=0, ukuran=None):
        """Buka blok LZ4 langsung ke dst[mulai:mulai+ukuran] (bytearray) tanpa salinan. -> jumlah byte hasil.
        ValueError = data rusak / fungsi tidak ada (pakai jalur Python)."""
        if "ng_lz4_buka_ke" not in self._ada:
            raise ValueError("ng_lz4_buka_ke tidak ada")
        C = self.C
        if not isinstance(src, bytes):
            src = bytes(src)
        ukuran = len(dst) - mulai if ukuran is None else ukuran
        if ukuran <= 0:
            return 0
        tujuan = (C.c_ubyte * ukuran).from_buffer(dst, mulai)
        try:
            r = self.lib.ng_lz4_buka_ke(src, len(src), C.addressof(tujuan), ukuran)
        finally:
            del tujuan
        if r < 0:
            raise ValueError(f"inti Rust gagal membuka LZ4 (kode {r})")
        return r

    def fastlz_buka(self, data, ukuran):
        return self._hasil(self.lib.ng_fastlz_buka, self._buf(data), len(data), ukuran)

    # --- skrip VN & gambar KiriKiri: hasil identik dengan jalur Python; ValueError = pakai jalur Python
    def sig_lzss_buka(self, data, batas=None):
        return self._hasil(self.lib.ng_sig_lzss_buka, self._buf(data), len(data),
                           (1 << (8 * self.C.sizeof(self.C.c_size_t))) - 1 if batas is None else max(0, batas))

    def sig_lzss_kemas(self, data):
        return self._hasil(self.lib.ng_sig_lzss_kemas, self._buf(data), len(data))

    def age_lzss(self, data, off, n):
        if off < 0 or n < 0:
            raise ValueError("posisi negatif")
        return self._hasil(self.lib.ng_age_lzss, self._buf(data), len(data), off, n)

    def esc_lzw_buka(self, data):
        return self._hasil(self.lib.ng_esc_lzw_buka, self._buf(data), len(data))

    def dsc_buka(self, data):
        return self._hasil(self.lib.ng_dsc_buka, self._buf(data), len(data))

    # --- Wolf RPG lewat fenriir: arsip .wolf & lapisan file data. Galat -> ValueError berisi pesan fenriir.
    def _wolf(self, fn, *args):
        C = self.C
        out, n = C.POINTER(C.c_ubyte)(), C.c_size_t()
        r = fn(*args, C.byref(out), C.byref(n))
        try:
            data = C.string_at(out, n.value) if n.value else b""
        finally:
            self.lib.ng_bebas(C.cast(out, C.c_void_p), n.value)
        if r != 0:
            raise ValueError(data.decode("utf-8", "replace") or f"kode {r}")
        return data

    @staticmethod
    def _wolf_kemas(pasangan):
        return b"".join(struct.pack("<I", len(x)) + x for a, b in pasangan for x in (a, b))

    @staticmethod
    def _wolf_urai(data):
        bag, p = [], 0
        while p + 4 <= len(data):
            n = struct.unpack_from("<I", data, p)[0]
            bag.append(data[p + 4:p + 4 + n])
            p += 4 + n
        return list(zip(bag[0::2], bag[1::2]))

    def wolf_arsip_buka(self, arsip):
        """-> [(nama_bytes, isi)]"""
        return self._wolf_urai(self._wolf(self.lib.ng_wolf_arsip_buka, self._buf(arsip), len(arsip)))

    def wolf_arsip_ganti(self, arsip, ganti):
        """ganti: {nama_bytes: isi} -> arsip baru (kunci, urutan & kompresi sama)."""
        g = self._wolf_kemas(sorted(ganti.items()))
        return self._wolf(self.lib.ng_wolf_arsip_ganti, self._buf(arsip), len(arsip), self._buf(g), len(g))

    def wolf_arsip_buat(self, berkas, generasi=8):
        g = self._wolf_kemas(sorted(berkas.items()))
        return self._wolf(self.lib.ng_wolf_arsip_buat, self._buf(g), len(g), generasi)

    def wolf_data_buka(self, raw, jenis):
        """-> (utf8, berlapis, isi_terbuka). jenis: 1 CommonEvent, 2 database, 4 peta."""
        d = self._wolf(self.lib.ng_wolf_data_buka, self._buf(raw), len(raw), jenis)
        return bool(d[0] & 1), bool(d[0] & 2), d[1:]

    def wolf_data_tutup(self, raw, jenis, isi):
        return self._wolf(self.lib.ng_wolf_data_tutup, self._buf(raw), len(raw), jenis, self._buf(isi), len(isi))

    def tlg_buka(self, versi, data, p, w, h, warna):
        fn = self.lib.ng_tlg6_buka if versi == 6 else self.lib.ng_tlg5_buka
        if min(p, w, h, warna) < 0:
            raise ValueError("kepala TLG tidak wajar")
        return self._hasil(fn, self._buf(data), len(data), p, w, h, warna)

    def pencocok(self, istilah):
        """-> fungsi(teks) -> [indeks istilah yang muncul]."""
        raw = b"\0".join(t.encode("utf-8") for t in istilah)
        h = self.lib.ng_ac_baru(self._buf(raw), len(raw))
        if not h:
            raise ValueError("pencocok istilah gagal dibuat")
        lib, C = self.lib, self.C

        class _P:
            def __call__(s, teks):
                t = teks.encode("utf-8")
                d = self._hasil(lib.ng_ac_cari, h, self._buf(t), len(t))
                return list(struct.unpack(f"<{len(d) // 4}I", d))

            def __del__(s):
                try:
                    lib.ng_ac_hapus(h)
                except Exception:       # sengaja tidak dicatat: __del__ bisa jalan saat Python sedang ditutup
                    pass
        return _P()

    def pencocok_cepat(self, kata):
        """-> fungsi(bytes UTF-8) -> [indeks kata yang muncul], untuk teks pendek yang ditanya puluhan ribu kali. Dipanggil
        tanpa melepas GIL (PyDLL): melepasnya per kalimat membuat thread lain menyela dan kita menunggu giliran 5 ms tiap kali."""
        C = self.C
        raw = b"\0".join(k.encode("utf-8") for k in kata)
        h = self.lib.ng_ac_baru(self._buf(raw), len(raw))
        if not h:
            raise ValueError("pencocok kata gagal dibuat")
        f = C.PyDLL(self.path).ng_ac_cari_ke
        f.argtypes, f.restype = [C.c_void_p, C.c_char_p, C.c_size_t, C.c_void_p, C.c_size_t], C.c_int64
        wadah = C.c_uint32 * 48

        def cari(b):
            out = wadah()
            n = f(h, b, len(b), out, 48)
            if n <= 0:
                if n < 0:
                    raise ValueError("inti Rust gagal")
                return ()
            if n > 48:
                out = (C.c_uint32 * n)()
                f(h, b, len(b), out, n)
            return out[:n]
        return cari


_INTI = {"cek": False, "obj": None, "info": "belum dicek"}
VERSI_ABI_INTI = 1


def inti_rust(paksa=False):
    """Muat pustaka ngerti_core (Rust) sekali. None bila tidak ada / dimatikan di pengaturan (gunakan_rust_core)."""
    if not SET.get("gunakan_rust_core", True) and not paksa:
        return None
    if _INTI["cek"]:
        return _INTI["obj"]
    _INTI["cek"] = True
    import ctypes
    nama = {"win32": "ngerti_core.dll", "darwin": "libngerti_core.dylib"}.get(sys.platform, "libngerti_core.so")
    calon = [os.environ.get("NGERTI_CORE", ""), os.path.join(os.path.dirname(os.path.abspath(__file__)), nama),
             os.path.join(os.path.dirname(os.path.abspath(__file__)), "inti", "target", "release", nama), nama]
    for p in calon:
        if not p or (os.sep in p and not os.path.exists(p)):
            continue
        try:
            lib = ctypes.CDLL(p)
            lib.ng_versi.restype = ctypes.c_uint32
            v = lib.ng_versi()
            if v != VERSI_ABI_INTI:
                _INTI["info"] = f"versi ABI {v} tidak cocok (butuh {VERSI_ABI_INTI})"
                continue
            _INTI["obj"] = _IntiRust(lib, p)
            _INTI["info"] = f"aktif ({os.path.basename(p)})"
            return _INTI["obj"]
        except (OSError, AttributeError):
            continue
    _INTI["info"] = "tidak terpasang (memakai Python)"
    return None


def pakai_inti(nama, *arg):
    """Jalankan fungsi inti Rust `nama` bila tersedia. -> hasilnya, atau None bila pustaka tidak ada, versinya
    belum punya fungsi itu, atau Rust menyerahkan ke jalur Python (data tidak wajar)."""
    inti = inti_rust()
    if inti is None or not inti.ada(nama):
        return None
    try:
        return getattr(inti, nama)(*arg)
    except (ValueError, OverflowError):
        return None


def status_inti():
    o = inti_rust(paksa=True)
    return {"ada": bool(o), "aktif": bool(o) and SET.get("gunakan_rust_core", True), "info": _INTI["info"],
            "fungsi": sorted(f[3:] for f in o._ada) if o else []}


_JSON_LOCK = threading.RLock()


def _json_teks(data, rapat):
    """Serialisasi di memori. Diulang bila thread lain mengubah dict/list tepat saat dibaca."""
    kw = {"separators": (",", ":")} if rapat else {"indent": 2}
    for i in range(8):
        try:
            return json.dumps(data, ensure_ascii=False, **kw)
        except RuntimeError:          # "dictionary changed size during iteration"
            time.sleep(0.01 * (i + 1))
    import copy
    return json.dumps(copy.deepcopy(data), ensure_ascii=False, **kw)


def simpan_json(path, data, rapat=False, ringan=False):
    """Atomik & aman antar-thread. ringan=True: tanpa fsync (untuk simpan berkala yang sering; lebih cepat di HP).
    Data diserialisasi dulu di memori di bawah kunci (diulang bila berubah di tengah jalan), jadi thread latar yang mengubah dict yang sama tidak membuat json.dump gagal
    ("dictionary changed size during iteration"). File sementara unik per thread agar dua penulis tidak bertabrakan."""
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with _JSON_LOCK:
        teks = _json_teks(data, rapat)
        tmp = f"{path}.{os.getpid()}.{threading.get_ident()}.tmp"
        try:
            with open(tmp, "w", encoding="utf-8") as f:
                f.write(teks)
                if not ringan:
                    f.flush()
                    os.fsync(f.fileno())
            os.replace(tmp, path)   # atomik: file tidak rusak kalau program mati mendadak
        finally:
            if os.path.exists(tmp):
                try:
                    os.remove(tmp)
                except OSError:
                    pass


def baca_json(path):
    with open(path, encoding="utf-8-sig") as f:
        return json.load(f)


def ci(folder, nama):
    """Cari berkas/folder tanpa peduli huruf besar-kecil (Android peka huruf)."""
    try:
        for x in os.listdir(folder):
            if x.lower() == nama.lower():
                return os.path.join(folder, x)
    except OSError:
        pass
    return None


def tanya(teks, default=""):
    try:
        j = input(f"{teks}" + (f" [{default}]" if default != "" else "") + ": ").strip()
    except EOFError:
        return default
    return j or default


def aman_nama(n):
    return re.sub(r"[^\w\-. ]", "_", n).strip() or "game"


JP = re.compile(r"[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uff66-\uff9f]")
# Aksara non-Latin selain Jepang/Han: Yunani, Kiril, Ibrani, Arab, Thai, Hangul. Dulu tidak dihitung "huruf", jadi
# baris Korea (dsb.) dianggap kode/simbol: disalin apa adanya dan tidak pernah diterjemahkan ulang.
AKSARA_LAIN = re.compile(r"[\u0370-\u03ff\u0400-\u04ff\u0590-\u05ff\u0600-\u06ff\u0e00-\u0e7f\u1100-\u11ff\u3130-\u318f\uac00-\ud7af]")
HANGUL = re.compile(r"[\u1100-\u11ff\u3130-\u318f\uac00-\ud7af]")
KANA = re.compile(r"[\u3040-\u30ff\uff66-\uff9f]")
# huruf Han bentuk sederhana yang tidak dipakai dalam tulisan Jepang: penanda kuat teks Mandarin
ZH_SEDERHANA = re.compile("[们这说吗么对还让给门问间时个过动开关见觉样现话谁听东车长鸟马获经验击级战发应务选择设请输读认识记录"
                          "进运远难欢乐书买卖钱银铁闭页题颜风飞线红绿蓝结统续终节杀伤场敌无爱变总报华业产头实师从岁]")
# kanji bentuk Jepang (shinjitai) yang tidak dipakai di Mandarin sederhana maupun tradisional
JP_KHAS = re.compile("[戦闘図駅広気経験売読単変楽様薬鉄発県圧辺歳帰応窓択訳続観桜沢浜児労効価両悪処拠検険権総稲弾頼撃値剣雑隣黒亜亀竜姫嬢関]")
# Huruf Cina tradisional (繁體) yang di Jepang ditulis lain (們/这 -> -, 說 -> 説, 會 -> 会, 對 -> 対, 氣 -> 気) dan partikel
# khas Mandarin (嗎 呢 啊 喔 嘛 妳 咱). Dulu kalimat Cina tradisional tanpa kana dianggap Jepang dan ikut diterjemahkan
# di game Jepang (nama tokoh pun dieja pinyin: 天野 -> Tianye).
ZH_TRADISIONAL = re.compile("[們這說嗎麼對讓覺樣聽關妳你她將戲訊呢啊喔嘛咱沒會來點裡學國實體歡寫從經錢戰氣誰給還個過]")
HURUF = re.compile(r"[A-Za-z\u00c0-\u024f\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uff66-\uff9f"
                   r"\u0370-\u03ff\u0400-\u04ff\u0590-\u05ff\u0600-\u06ff\u0e00-\u0e7f\u1100-\u11ff\u3130-\u318f\uac00-\ud7af]")
BAHASA_SUMBER = ("Jepang", "Inggris", "Spanyol", "Korea", "Mandarin", "Rusia", "Indonesia")      # pilihan 'Bahasa sumber' di Pengaturan
KODE_SUMBER = {"Jepang": "ja", "Inggris": "en", "Spanyol": "es", "Korea": "ko", "Mandarin": "zh", "Rusia": "ru"}
SIRILIK = re.compile(r"[\u0400-\u04ff]")


def tag_sudut(isi):
    """Pola tag <...>. Isi kurung sudut ganda (<<Where are you going?>>) adalah dialog, bukan tag: dulu kalimatnya dikunci
    sehingga AI tidak bisa menerjemahkannya. Tag asli di dalamnya (<<b>Hi</b>>) tetap dikenali."""
    return rf"(?:(?<!<)<{isi}>|(?<=<)<{isi}>(?!>))"


# tag dibuang sebelum menilai isi/bahasa kalimat; makro <<link "Pergi">> / <<set $x = 1>> (Twine, Yarn) tetap dianggap kode
TAG_BUANG = r"<<[a-z/][\w-]*(?:\s[^<>\n]*[\"$=][^<>\n]*)?>>|" + tag_sudut(r"[A-Za-z/!][^<>]*")
TAG_BUANG_SEMUA = r"<<[a-z/][\w-]*(?:\s[^<>\n]*[\"$=][^<>\n]*)?>>|" + tag_sudut(r"[^<>]*")

# kode kontrol RPG Maker, placeholder %1, tag <...>
# <tag> sesudah \n / \nc / \nr adalah kotak nama (Yanfly/VisuStella: \n<Nama>): isinya teks tampilan, bukan kode,
# jadi tidak dihitung kode (\n<アリス> -> \n<Alice> bukan "kode berbeda").
KODE_RPGM = re.compile(r"\\[A-Za-z]+\[[^\]]*\]|\\[.|!^$<>{}\\]|\\[A-Za-z](?![A-Za-z])|\\[nN][cCrR](?=<)|%\d+|%[sd]|#\{[^{}\n]*\}|(?<!\\[nN])(?<!\\[nN][cCrR])" + tag_sudut(r"[A-Za-z/][^<>\n]{0,40}"))
# ["] / ['] / [“] = tag makro tanda kutip (KiriKiri versi Inggris; seperti [「] di versi Jepang). Kutip berpasangan hanya
# sebagai nilai atribut (sesudah '='): dulu '[\"]kalimat utuh[\"]' atau '[ kalimat ]' buatan AI terbaca SATU tag, sehingga
# ["] yang hilang/rusak lolos pemeriksaan kode dan ratusan baris tertandai "Terlalu pendek".
KODE_TYRANO = re.compile(r"\[[\"'“”‘’「」『』]\]|"
                         r"\[(?=[^\s\[\]])(?:[^\[\]\n\"']|=\s*\"[^\"\n]*\"|=\s*'[^'\n]*'|\[[^\[\]\n]*\])*\]|"
                         r"\[\w+(?:[^\[\]\n]|\[[^\[\]\n]*\])*\]|"   # tag berkutip ganjil (KiriKiri): kutip = huruf biasa
                         # tag KiriKiri berspasi sesudah '[' ([ p], [ wait time=100]); '[ kalimat utuh ]' (tanpa '=') bukan tag
                         r"\[[ \t]+\w+(?:\]|[ \t]+[^\[\]\n=]*=[^\[\]\n]*\])|"
                         r"%[^%\s]+%|(?<![\w])&?(?:f|sf|tf|mp)\.[A-Za-z_][\w.]*")


# placeholder format yang tertulis apa adanya di teks game ("Dapat {0} emas", "%s bergabung!"): dulu tidak dilindungi,
# jadi {0} di hasil AI bentrok dengan token buatan sendiri dan baris itu selalu ditolak sebagai "kode berubah"
_RE_PH_LITERAL = re.compile(r"\{\d+\}|%(?:\d+\$)?[-+ #]?\d*(?:\.\d+)?[sdif](?![A-Za-z])")


def lindungi(teks, pola):
    """Ganti kode game dengan token {1} {2}.. agar AI tidak merusaknya."""
    daftar = []

    def r(m):
        daftar.append(m.group(0))
        return "{%d}" % len(daftar)
    if not _RE_PH_LITERAL.search(teks):
        return pola.sub(r, teks), daftar
    lit = []

    def s1(m):
        lit.append(m.group(0))
        return "\ue000%d\ue001" % (len(lit) - 1)
    out = pola.sub(r, _RE_PH_LITERAL.sub(s1, teks))

    def s2(m):
        daftar.append(lit[int(m.group(1))])
        return "{%d}" % len(daftar)
    out = re.sub("\ue000(\\d+)\ue001", s2, out)
    # sentinel yang ikut tertangkap pola engine (jarang) dikembalikan ke bentuk aslinya
    daftar[:] = [re.sub("\ue000(\\d+)\ue001", lambda m: lit[int(m.group(1))], x) for x in daftar]
    urut = [int(x) for x in re.findall(r"\{(\d+)\}", out)]          # nomori ulang sesuai urutan muncul
    if urut != list(range(1, len(urut) + 1)) and sorted(urut) == list(range(1, len(daftar) + 1)):
        baru = {k: n + 1 for n, k in enumerate(urut)}
        out = re.sub(r"\{(\d+)\}", lambda m: "{%d}" % baru[int(m.group(1))], out)
        daftar[:] = [daftar[k - 1] for k in urut]
    return out, daftar


RE_BR = re.compile(r"[ \t]*<\s*/?\s*br\s*/?\s*>[ \t]*", re.I)


def rapikan_br(ori, tl):
    """AI kadang menulis <br>, <Br>, <br/>, <BR /> (bukan <BR> persis). Semua diubah jadi pindah baris,
    kecuali teks asli memang memuat <br> (kode asli game). Tanpa ini, <br> terbaca sebagai tag game baru."""
    if not tl or RE_BR.search(ori) or not RE_BR.search(tl):
        return tl
    t = RE_BR.sub("\n", tl)
    if "\n\n" not in ori:
        t = re.sub(r"\n{2,}", "\n", t)
    return t.strip("\n") if not ori.startswith("\n") and not ori.endswith("\n") else t


def perbaiki_token(teks):
    """Perbaikan otomatis salah ketik AI pada token kode: '{ 2 }', '{2 }', '｛2｝' -> '{2}'."""
    return re.sub(r"[{｛]\s*(\d+)\s*[}｝]", r"{\1}", teks)


def perbaiki_kode_rpgm(asli, tl):
    """Pulihkan kode kontrol RPG Maker yang rusak di terjemahan (hasil AI atau suntingan tangan):
    \\N[1]/\\n[1] yang jadi [1], \\[1] atau N[1]; \\V/C/I/P/G[n] yang kehilangan backslash; \\\\N[1] berlipat.
    Hanya kode yang memang ada di teks asli yang dipulihkan, dan hanya bila jumlahnya kurang dari di asli."""
    if not tl or "\\" not in (asli or ""):
        return tl
    for m in re.finditer(r"\\([A-Za-z]{1,2})\[(\d+)\]", asli):
        kode, n = m.group(1), m.group(2)
        utuh = f"\\{kode}[{n}]"
        if "\\" + utuh not in asli:
            tl = re.sub(r"\\{2,}" + re.escape(kode) + r"\[" + n + r"\]", lambda _: utuh, tl)   # \\N[1] -> \N[1]
        if tl.count(utuh) >= asli.count(utuh):
            continue
        if kode.upper() == "N":
            pola = r"\\\[" + n + r"\]|(?<![\\A-Za-z])[Nn]\[" + n + r"\]|(?<![\\\w\]])\[" + n + r"\]"
        else:
            pola = r"(?<![\\A-Za-z])" + re.escape(kode) + r"\[" + n + r"\]"
        kurang = asli.count(utuh) - tl.count(utuh)
        tl = re.compile(pola, re.I if len(kode) == 1 else 0).sub(lambda _: utuh, tl, count=kurang)
    return tl


def ganti_aman(pola, pengganti, teks, **kw):
    """re.sub dengan teks pengganti literal: \\N[1] atau \\1 di terjemahan tidak memicu 're.error: bad escape'."""
    return re.sub(pola, lambda _: pengganti, teks, **kw)


def pulihkan(teks, daftar):
    ada = sorted(int(x) for x in re.findall(r"\{(\d+)\}", teks))
    ok = ada == list(range(1, len(daftar) + 1))
    if getattr(daftar, "jeda", None) or getattr(daftar, "tepi", None):
        teks = rapikan_br("", teks)                            # selagi kodenya masih token: <br> milik game tidak ikut berubah
    if getattr(daftar, "jeda", None):                          # jeda yang tidak dikirim ke AI (letak_kode.py)
        teks = pasang_jeda(teks, daftar.jeda)
    out = re.sub(r"\{(\d+)\}",
                 lambda m: daftar[int(m.group(1)) - 1] if 0 < int(m.group(1)) <= len(daftar) else m.group(0), teks)
    if getattr(daftar, "jeda", None):
        out = out.replace("\ue011", "").replace("\ue012", "")
    if getattr(daftar, "tepi", None):                          # kode tepi baris yang tidak dikirim ke AI (letak_kode.py)
        out = pasang_tepi(out, daftar.tepi, daftar.garis)
    return out, ok


class _LebarHuruf(dict):
    def __missing__(self, c):
        n = self[c] = 2 if unicodedata.east_asian_width(c) in "WF" else 1
        return n


_LEBAR_HURUF = _LebarHuruf()
_RE_ADA_KODE_RPGM = re.compile(r"[\\%#<]")          # semua kode KODE_RPGM berawalan salah satu huruf ini


def kolom_teks(t):
    """Lebar teks dalam kolom: huruf lebar (kanji/kana) = 2, lainnya = 1."""
    return len(t) if t.isascii() else sum(map(_LEBAR_HURUF.__getitem__, t))


def panjang_terlihat(s):
    """Lebar tampilan dalam kolom: huruf lebar (kanji/kana) = 2, huruf Latin = 1, kode kontrol = 0."""
    return kolom_teks(KODE_RPGM.sub("", s) if _RE_ADA_KODE_RPGM.search(s) else s)


# ---------- batas lebar teks UI (RPG Maker): menu, perintah, parameter, nama item/skill/aktor ----------
RE_UI_SISTEM = re.compile(r"terms/@?(basic|commands|params)|@words|elements|skill_?types|weapon_?types|armor_?types|"
                          r"equip_?types|etypes|currency", re.I)
RE_UI_NAMA = re.compile(r"(^|/)@?(name|nickname)$")
MIN_UI = {"perintah": 8, "aktor": 10, "nama_db": 14}


def jenis_ui(e, engine):
    """Jenis teks UI (kotaknya sempit) atau None. Dialog, deskripsi & pesan bukan UI."""
    if engine not in ("MV", "MZ", "RGSS") or e.get("kind") not in ("menu", "database", "nama", "sistem"):
        return None
    p = e.get("path", "")
    if RE_UI_SISTEM.search(p) and "messages" not in p.lower():
        return "perintah"
    if RE_UI_NAMA.search(p):
        return "aktor" if _stem(e.get("file", "")).lower() == "actors" else "nama_db"
    return None


RE_DESKRIPSI = re.compile(r"(^|/)@?(description|profile)$")
RE_PESAN = re.compile(r"(^|/)@?message[1-4]$|(^|/)@?messages?/", re.I)


def lebar_jenis(j):
    """Lebar pilihan pengguna untuk jenis teks dialog/deskripsi/pesan (0 = aturan biasa)."""
    try:
        return max(0, int((SET.get("lebar_jenis") or {}).get(j, 0) or 0))
    except (TypeError, ValueError):
        return 0


def jenis_bungkus(e):
    """Jenis teks untuk aturan lebar: dialog | deskripsi | pesan | None."""
    p = e.get("path", "")
    if e.get("kind") == "dialog":
        return "dialog"
    if RE_DESKRIPSI.search(p):
        return "deskripsi"
    if e.get("kind") in ("database", "sistem", "menu") and RE_PESAN.search(p):
        return "pesan"
    return None


def bungkus_deskripsi(tl):
    w = lebar_jenis("deskripsi")
    return bungkus(tl, w, satukan=True) if w else tl


def pasang_batas_ui(entries, engine):
    """Isi kolom batas_ui (lebar maksimum, huruf lebar = 2) untuk teks UI. -> jumlah entri UI."""
    aktif = SET.get("batas_ui", True)
    tol = float(SET.get("toleransi_ui", 1.3))
    n = 0
    for e in entries:
        j = jenis_ui(e, engine) if aktif else None
        o = e.get("original", "").strip()
        wp = lebar_jenis("pesan") if engine in ("MV", "MZ", "RGSS") else 0
        if j and o and "\n" not in o:
            e["batas_ui"] = max(MIN_UI[j], int(panjang_terlihat(o) * tol + 0.5))
            e.pop("batas_lunak", None)
            n += 1
        elif wp and o and jenis_bungkus(e) == "pesan":
            e["batas_ui"] = wp          # pesan pertempuran: AI diberi batas, editor memberi peringatan; tidak dikembalikan ke asli
            e["batas_lunak"] = True
            n += 1
        else:
            e.pop("batas_lunak", None)
            e.pop("batas_ui", None)
            e.pop("ui_kembali", None)
    return n


def terapkan_batas_ui(entries):
    """Terjemahan UI yang lebih lebar dari batasnya dikembalikan ke teks asli (terjemahan AI disimpan di tl_ai).
    Suntingan manual & baris yang sudah dinilai tidak disentuh. -> jumlah yang dikembalikan."""
    n = 0
    for e in entries:
        b = e.get("batas_ui")
        tl = (e.get("translation") or "").strip()
        if not b or not tl or tl == e["original"].strip() or e.get("kamus") or e.get("sumber") == "manual" or e.get("batas_lunak"):
            continue
        if panjang_terlihat(tl) > b:
            e["tl_ai"] = e["translation"]
            e["translation"] = e["original"]
            e["ui_kembali"] = True
            n += 1
    return n


def sebar_nilai(entries, ubah=True):
    """Nilai kamus dari editor menular ke baris di FILE LAIN yang kalimat aslinya setara (tingkat 1) dan
    terjemahannya persis sama, selama baris itu belum dinilai. Bila sumbernya bernilai berbeda-beda -> tidak
    disebar (dicatat di periksa.txt). -> (jumlah_diberi_nilai, [(asli, terjemahan, {nilai: [file]})])"""
    grup = {}
    for e in entries:
        t = (e.get("translation") or "").strip()
        if not t or e.get("lain") or e.get("dilewati") or e.get("ui_kembali") or not e["original"].strip():
            continue
        grup.setdefault((kunci_setara(e["original"]), t), []).append(e)
    n, konflik = 0, []
    for (_, t), es in grup.items():
        dinilai = [e for e in es if e.get("kamus")]
        belum = [e for e in es if not e.get("kamus")]
        if not dinilai or len(es) < 2:
            continue
        nilai = {}
        for e in dinilai:
            nilai.setdefault(e["kamus"], set()).add(e["file"])
        if len(nilai) > 1:
            konflik.append((dinilai[0]["original"], t, {k: sorted(v) for k, v in nilai.items()}))
            continue
        if not belum:
            continue
        v, file_sumber = next(iter(nilai.items()))
        for e in belum:
            if e["file"] in file_sumber:            # file yang sama: diatur di editor (daftar kembar)
                continue
            if v == "setara" and t != e["original"].strip():
                continue
            if ubah:
                e["kamus"] = v
            n += 1
    return n, konflik


LEBAR = {"p90": 0, "maks": 0, "kotak": None}


def hitung_lebar(entries):
    """Perkirakan lebar kotak dialog dari teks asli game itu sendiri (otomatis)."""
    mode = SET.get("mode_bungkus", "otomatis")
    LEBAR["p90"] = LEBAR["maks"] = 0
    if mode == "tetap":
        LEBAR["p90"] = LEBAR["maks"] = max(0, int(SET.get("lebar_bungkus", 0)))
    elif mode == "otomatis":
        w = sorted(panjang_terlihat(b) for e in entries if e.get("kind") == "dialog"
                   for b in e["original"].split("\n") if b.strip())
        if len(w) >= 20:
            LEBAR["p90"] = w[int(len(w) * 0.90)]
            LEBAR["maks"] = w[-1]
    return LEBAR["p90"]


def lebar_untuk(e):
    """Lebar batas untuk satu dialog. Mode otomatis: ikut lebar baris asli dialog itu sendiri
    (penulis game sudah menyesuaikan dengan kotak/foto wajah), dengan batas bawah dan atas dari seluruh game."""
    if lebar_jenis("dialog"):
        return lebar_jenis("dialog")
    if SET.get("mode_bungkus", "otomatis") != "otomatis":
        return LEBAR["p90"]
    k = LEBAR.get("kotak")
    if k:
        return Px(int((k["area_wajah"] if e.get("wajah") else k["area"]) * float(SET.get("faktor_px", 0.97))))
    if not LEBAR["p90"]:
        return 0
    baris = [panjang_terlihat(b) for b in e["original"].split("\n") if b.strip()]
    sendiri = max(baris) if baris else 0
    lebar = max(int(LEBAR["p90"] * 0.6), min(sendiri, LEBAR["maks"]))
    return max(8, int(lebar * float(SET.get("faktor_lebar", 0.8))))


def bungkus_gulir(teks, lebar):
    """Teks gulir (105/405): tiap baris dibungkus sendiri, baris kosong (jeda paragraf) dipertahankan."""
    if not lebar or lebar <= 0:
        return teks
    return "\n".join(bungkus(b, lebar, satukan=False) if b.strip() else "" for b in teks.split("\n"))


def bungkus(teks, lebar, satukan=None):
    """Potong baris panjang pada spasi. Kode kontrol tidak dihitung."""
    if lebar <= 0:
        return teks
    if isinstance(lebar, Px):
        ukur = lambda x: ukur_px(x, LEBAR["kotak"])
    else:
        ukur = panjang_terlihat
    hasil = []
    if satukan is None:
        satukan = SET.get("rapikan_paragraf", True)
    if satukan:
        teks = " ".join(b.strip() for b in teks.split("\n") if b.strip())      # satukan jadi satu paragraf, lalu isi tiap baris sampai batas
    else:
        teks = "\n".join(b.rstrip() for b in teks.split("\n") if b.strip())   # tanpa baris kosong / spasi di ujung (memicu baris ganda)
    polos = ukur is panjang_terlihat and not _RE_ADA_KODE_RPGM.search(teks)      # tanpa kode: lebar baris = jumlah lebar katanya
    for baris in teks.split("\n"):
        if ukur(baris) <= lebar:
            hasil.append(baris)
            continue
        if polos:
            kata = [(k, kolom_teks(k)) for k in baris.split(" ")]
            if all(n <= lebar for _k, n in kata):
                cur, n_cur, isi = [], 0, False
                for k, n in kata:
                    if isi and n_cur + 1 + n > lebar:
                        hasil.append(" ".join(cur))
                        cur, n_cur, isi = [k], n, bool(k)
                    elif isi:
                        cur.append(k)
                        n_cur += 1 + n
                    else:
                        cur, n_cur, isi = [k], n, bool(k)
                hasil.append(" ".join(cur))
                continue
        cur = ""
        for kata in baris.split(" "):
            while ukur(kata) > lebar and len(kata) > 1:          # satu kata lebih panjang dari satu baris penuh: potong per huruf
                if cur:
                    hasil.append(cur)
                    cur = ""
                n = len(kata)
                while n > 1 and ukur(kata[:n]) > lebar:
                    n -= 1
                hasil.append(kata[:n])
                kata = kata[n:]
            kandidat = kata if not cur else cur + " " + kata
            if cur and ukur(kandidat) > lebar:
                hasil.append(cur)
                cur = kata
            else:
                cur = kandidat
        hasil.append(cur)
    return "\n".join(hasil)


def pecah_kotak(baris, maks):
    """Bagi daftar baris dialog menjadi kotak-kotak berisi maks baris."""
    if maks <= 0 or len(baris) <= maks:
        return [baris]
    return [baris[i:i + maks] for i in range(0, len(baris), maks)]


