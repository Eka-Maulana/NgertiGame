# Bagian dari penerjemah.py (save_helper). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
# ==========================================================
# SAVE HELPER (alat uji terjemahan): ubah save RPG Maker MV/MZ & XP/VX/Ace, debug Ren'Py. Save asli selalu dicadangkan.
# ==========================================================
_LZ_B64 = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/="


def _lz_kompres(teks, bits, char_fn):
    if teks is None:
        return ""
    kamus, buat, w, ukuran, jumlah_bit, nbit = {}, {}, "", 3, 2, 2
    b16 = teks.encode("utf-16-le", "surrogatepass")                 # LZString bekerja per unit UTF-16 (seperti JS)
    teks = [chr(b16[i] | (b16[i + 1] << 8)) for i in range(0, len(b16), 2)]
    data, val, pos = [], 0, 0

    def tulis(nilai, n):
        nonlocal val, pos
        for _ in range(n):
            val = (val << 1) | (nilai & 1)
            if pos == bits - 1:
                pos = 0
                data.append(char_fn(val))
                val = 0
            else:
                pos += 1
            nilai >>= 1

    def keluarkan(w):
        nonlocal jumlah_bit, nbit
        if w in buat:
            if ord(w[0]) < 256:
                tulis(0, nbit)
                tulis(ord(w[0]), 8)
            else:
                tulis(1, nbit)
                tulis(ord(w[0]), 16)
            jumlah_bit -= 1
            if jumlah_bit == 0:
                jumlah_bit = 1 << nbit
                nbit += 1
            del buat[w]
        else:
            tulis(kamus[w], nbit)
        jumlah_bit -= 1
        if jumlah_bit == 0:
            jumlah_bit = 1 << nbit
            nbit += 1
    for c in teks:
        if c not in kamus:
            kamus[c] = ukuran
            ukuran += 1
            buat[c] = True
        wc = w + c
        if wc in kamus:
            w = wc
        else:
            keluarkan(w)
            kamus[wc] = ukuran
            ukuran += 1
            w = c
    if w != "":
        keluarkan(w)
    tulis(2, nbit)
    while True:
        val <<= 1
        if pos == bits - 1:
            data.append(char_fn(val))
            break
        pos += 1
    return "".join(data)


def lz_kompres_base64(teks):
    """LZString.compressToBase64 (format save RPG Maker MV .rpgsave)."""
    hasil = _lz_kompres(teks, 6, lambda a: _LZ_B64[a])
    return hasil + "=" * ((4 - len(hasil) % 4) % 4)


def _dari_utf16(s):
    return "".join(s).encode("utf-16-le", "surrogatepass").decode("utf-16-le", "replace")


def lz_buka_base64(isi):
    """LZString.decompressFromBase64."""
    isi = (isi or "").strip()
    if not isi:
        return ""
    peta = {c: i for i, c in enumerate(_LZ_B64)}
    panjang, reset = len(isi), 32
    kamus = {0: 0, 1: 1, 2: 2}
    ukuran, jumlah, nbit, hasil = 4, 4, 3, []
    st = {"val": peta[isi[0]], "pos": reset, "i": 1}

    def baca(n):
        b, p = 0, 1
        for _ in range(n):
            bit = st["val"] & st["pos"]
            st["pos"] >>= 1
            if st["pos"] == 0:
                st["pos"] = reset
                st["val"] = peta.get(isi[st["i"]], 0) if st["i"] < panjang else 0
                st["i"] += 1
            b |= (1 if bit > 0 else 0) * p
            p <<= 1
        return b
    nxt = baca(2)
    if nxt == 2:
        return ""
    c = chr(baca(8 if nxt == 0 else 16))
    kamus[3] = c
    w = c
    hasil.append(c)
    while True:
        if st["i"] > panjang:
            return ""
        c = baca(nbit)
        if c in (0, 1):
            kamus[ukuran] = chr(baca(8 if c == 0 else 16))
            ukuran += 1
            c = ukuran - 1
            jumlah -= 1
        elif c == 2:
            return _dari_utf16("".join(hasil))
        if jumlah == 0:
            jumlah = 1 << nbit
            nbit += 1
        if c in kamus:
            masuk = kamus[c]
        elif c == ukuran:
            masuk = w + w[0]
        else:
            return None
        hasil.append(masuk)
        kamus[ukuran] = w + masuk[0]
        ukuran += 1
        jumlah -= 1
        w = masuk
        if jumlah == 0:
            jumlah = 1 << nbit
            nbit += 1


def daftar_save(pr):
    """Berkas save game (RPG Maker MV/MZ www/save, save/, RGSS Save*.rvdata2, KiriKiri savedata/*.ksd)."""
    out = []
    for r, ds, fs in os.walk(pr.folder):
        ds[:] = [d for d in ds if not d.startswith((".", "_"))]
        for f in fs:
            low = f.lower()
            if low.endswith((".rpgsave", ".rmmzsave")) and not low.startswith(("config", "global")) or \
                    re.match(r"save\d+\.(rxdata|rvdata2?)$", low) or low.endswith(".ksd"):
                out.append(os.path.join(r, f))
    return sorted(out)


def cadangkan_save(pr, path):
    d = os.path.join(pr.asli, "saves_backup", time.strftime("%Y%m%d_%H%M%S"))
    os.makedirs(d, exist_ok=True)
    tuj = os.path.join(d, os.path.basename(path))
    if not os.path.exists(tuj):
        shutil.copy2(path, tuj)
    return tuj


def baca_save_mv(path):
    """-> (objek_json, jenis) jenis 'mv' (LZString base64) atau 'mz' (zlib/pako)."""
    raw = _baca_byte(path)
    if path.lower().endswith(".rmmzsave"):
        return json.loads(zlib.decompress(raw).decode("utf-8")), "mz"
    teks = lz_buka_base64(raw.decode("ascii", "ignore"))
    if not teks:
        raise ValueError("save MV tidak bisa dibuka (bukan LZString base64)")
    return json.loads(teks), "mv"


def tulis_save_mv(path, obj, jenis):
    teks = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
    data = zlib.compress(teks.encode("utf-8"), 1) if jenis == "mz" else lz_kompres_base64(teks).encode("ascii")
    tmp = path + ".tmp"
    with open(tmp, "wb") as f:
        f.write(data)
    os.replace(tmp, path)


def _jsonex_isi(v):
    """JsonEx RPG Maker: array disimpan {"@a": [...]} (MV) atau langsung list."""
    return v["@a"] if isinstance(v, dict) and "@a" in v else v


def ubah_save_mv(obj, opsi):
    """opsi: gold (angka), save_dimana_saja (bool), switch_on [id], variabel {id: nilai}, teleport (map, x, y).
    -> daftar perubahan (teks)."""
    ubah = []
    party, sistem = obj.setdefault("party", {}), obj.setdefault("system", {})
    if opsi.get("gold") is not None:
        party["_gold"] = max(0, min(99999999, int(opsi["gold"])))
        ubah.append(f"gold = {party['_gold']}")
    if opsi.get("save_dimana_saja"):
        sistem["_saveEnabled"] = True
        sistem["_menuEnabled"] = True
        ubah.append("simpan & menu diaktifkan")
    sw = _jsonex_isi((obj.get("switches") or {}).get("_data"))
    for i in opsi.get("switch_on") or []:
        if isinstance(sw, list) and 0 < int(i) < 5000:
            while len(sw) <= int(i):
                sw.append(None)
            sw[int(i)] = True
            ubah.append(f"switch {i} = ON")
    va = _jsonex_isi((obj.get("variables") or {}).get("_data"))
    for i, v in (opsi.get("variabel") or {}).items():
        if isinstance(va, list) and 0 < int(i) < 5000:
            while len(va) <= int(i):
                va.append(None)
            va[int(i)] = v
            ubah.append(f"variabel {i} = {v}")
    tp = opsi.get("teleport")
    if tp:
        pl = obj.setdefault("player", {})
        m, x, y = (int(v) for v in tp)
        pl.update({"_newMapId": m, "_newX": x, "_newY": y, "_transferring": True, "_needsMapReload": True,
                   "_fadeType": 0, "_newDirection": 2})
        ubah.append(f"pindah ke peta {m} ({x},{y}) saat dimuat")
    return ubah


# ---------- Ruby Marshal 4.8 (save RPG Maker XP/VX/Ace) tanpa Ruby: baca & tulis ulang tanpa mengubah yang tidak disentuh ----------
class RSym(str):
    pass


class RObj:
    def __init__(self, kelas, ivar=None):
        self.kelas, self.ivar = kelas, ivar if ivar is not None else {}


class RRaw:
    """Objek yang disimpan apa adanya (user-defined 'u': Table/Color/Tone, dsb.)."""
    def __init__(self, tipe, kelas, data):
        self.tipe, self.kelas, self.data = tipe, kelas, data


class RStr:
    """String Ruby + ivar (biasanya :E => true untuk UTF-8)."""
    def __init__(self, b, ivar=None):
        self.b, self.ivar = b, ivar or {}


class RHash(dict):
    default = None


class RFloat(float):
    mentah = None


class _MarshalBaca:
    def __init__(self, data, pos=0):
        self.d, self.p, self.sym, self.obj = data, pos, [], []

    def b(self):
        v = self.d[self.p]
        self.p += 1
        return v

    def int_(self):
        c = self.d[self.p]
        self.p += 1
        if c == 0:
            return 0
        if c > 127:
            c -= 256
        if c > 4:
            return c - 5
        if c < -4:
            return c + 5
        n = abs(c)
        v = int.from_bytes(self.d[self.p:self.p + n], "little")
        self.p += n
        return v if c > 0 else v - (1 << (8 * n))

    def byt(self):
        n = self.int_()
        v = self.d[self.p:self.p + n]
        self.p += n
        return v

    def symbol(self):
        if self.d[self.p] == 59:                       # ";": hampir semua simbol berupa rujukan
            self.p += 1
            return self.sym[self.int_()]
        t = chr(self.b())
        if t == ":":
            s = RSym(self.byt().decode("utf-8", "replace"))
            self.sym.append(s)
            return s
        if t == "I":
            s = self.symbol()
            iv = []
            for _ in range(self.int_()):
                iv.append((self.symbol(), self.baca()))
            s.iv = iv                                  # simbol non-ASCII (:E true): ditulis lagi dengan ivar yang sama
            return s
        raise ValueError(f"simbol tidak dikenal {t!r}")

    def daftar(self, o):
        self.obj.append(o)
        return o

    def baca(self):
        t = chr(self.d[self.p])
        self.p += 1
        if t == "i":
            return self.int_()
        if t == "o":                                   # yang paling sering lebih dulu: daftar perintah event ribuan objek
            baca, symbol = self.baca, self.symbol
            o = self.daftar(RObj(symbol()))
            iv = o.ivar
            for _ in range(self.int_()):
                k = symbol()
                iv[k] = baca()
            return o
        if t == "[":
            o, baca = self.daftar([]), self.baca
            for _ in range(self.int_()):
                o.append(baca())
            return o
        if t == '"':
            return self.daftar(RStr(self.byt()))
        if t == "0":
            return None
        if t == "T":
            return True
        if t == "F":
            return False
        if t in ":;":
            self.p -= 1
            return self.symbol()
        if t == "@":
            return self.obj[self.int_()]
        if t == "I":
            o = self.baca()
            iv = {}
            for _ in range(self.int_()):
                k = self.symbol()
                iv[k] = self.baca()
            if isinstance(o, RStr):
                o.ivar = iv
            elif isinstance(o, RRaw):
                o.ivar = iv
            return o
        if t == "f":
            mentah = self.byt()
            s = mentah.split(b"\0")[0].decode()
            f = RFloat(float({"inf": "inf", "-inf": "-inf", "nan": "nan"}.get(s, s)))
            f.mentah = mentah                          # tulis ulang persis seperti asli (format angka tiap versi Ruby beda)
            return self.daftar(f)
        if t == "l":
            tanda = chr(self.b())
            n = self.int_()
            v = int.from_bytes(self.d[self.p:self.p + 2 * n], "little")
            self.p += 2 * n
            return self.daftar(-v if tanda == "-" else v)
        if t in "{}":
            o = self.daftar(RHash())
            for _ in range(self.int_()):
                k = self.baca()
                o[_KunciR(k)] = self.baca()
            if t == "}":
                o.default = self.baca()
            return o
        if t == "u":
            k = self.symbol()
            return self.daftar(RRaw("u", k, self.byt()))
        if t == "U":
            k = self.symbol()
            o = self.daftar(RRaw("U", k, None))
            o.data = self.baca()
            return o
        if t in "cmM":
            return self.daftar(RRaw(t, None, self.byt()))
        if t == "/":
            src = self.byt()
            return self.daftar(RRaw("/", None, (src, self.b())))
        if t == "S":
            o = self.daftar(RObj(self.symbol()))
            o.struct = True
            for _ in range(self.int_()):
                k = self.symbol()
                o.ivar[k] = self.baca()
            return o
        if t in "eC":
            k = self.symbol()
            o = self.baca()
            return RRaw(t, k, o)
        raise ValueError(f"tipe Marshal tidak didukung {t!r} di posisi {self.p - 1}")


class _KunciR:
    """Kunci hash Ruby (bisa objek tak-hashable): dibandingkan menurut identitas, nilai aslinya di .v."""
    def __init__(self, v):
        self.v = v

    def __hash__(self):
        return hash(self.v) if isinstance(self.v, (int, str, type(None), bool, float)) else id(self.v)

    def __eq__(self, o):
        return isinstance(o, _KunciR) and (self.v is o.v or (type(self.v) is type(o.v) and isinstance(self.v, (int, str)) and self.v == o.v))


class _MarshalTulis:
    def __init__(self):
        self.out, self.sym, self.obj = bytearray(), {}, {}

    def int_(self, v):
        if v == 0:
            self.out.append(0)
        elif 0 < v < 123:
            self.out.append(v + 5)
        elif -124 < v < 0:
            self.out += struct.pack("b", v - 5)
        else:
            for n in range(1, 5):
                if (0 < v < (1 << (8 * n))) or (v < 0 and v >= -(1 << (8 * n))):
                    self.out += struct.pack("b", n if v > 0 else -n)
                    self.out += (v if v > 0 else v + (1 << (8 * n))).to_bytes(n, "little")
                    return
            raise ValueError("bilangan terlalu besar untuk fixnum")

    def byt(self, b):
        self.int_(len(b))
        self.out += b

    def symbol(self, s):
        if s in self.sym:
            self.out += b";"
            self.int_(self.sym[s])
            return
        self.sym[s] = len(self.sym)
        iv = getattr(s, "iv", None)
        if iv:
            self.out += b"I"
        self.out += b":"
        self.byt(s.encode("utf-8"))
        if iv:
            self.int_(len(iv))
            for k, v in iv:
                self.symbol(k)
                self.tulis(v)

    def link(self, o):
        if id(o) in self.obj:
            self.out += b"@"
            self.int_(self.obj[id(o)][0])
            return True
        self.obj[id(o)] = (len(self.obj), o)            # simpan o agar id tidak dipakai ulang
        return False

    def tulis(self, o):
        if o is None:
            self.out += b"0"
        elif o is True:
            self.out += b"T"
        elif o is False:
            self.out += b"F"
        elif isinstance(o, RSym):
            self.symbol(o)
        elif isinstance(o, int):
            if -(1 << 30) <= o < (1 << 30):
                self.out += b"i"
                self.int_(o)
            else:
                if self.link(o):
                    return
                self.out += b"l" + (b"-" if o < 0 else b"+")
                v = abs(o)
                n = (v.bit_length() + 15) // 16
                self.int_(n)
                self.out += v.to_bytes(2 * n, "little")
        elif isinstance(o, float):
            if self.link(o):
                return
            self.out += b"f"
            m = getattr(o, "mentah", None)
            if m is not None:
                self.byt(m)
                return
            s = "inf" if o == float("inf") else "-inf" if o == float("-inf") else "nan" if o != o else repr(o)
            if s.endswith(".0"):
                s = s[:-2]
            self.byt(s.encode())
        elif isinstance(o, RStr):
            if self.link(o):
                return
            if o.ivar:
                self.out += b"I"
            self.out += b'"'
            self.byt(o.b)
            if o.ivar:
                self.int_(len(o.ivar))
                for k, v in o.ivar.items():
                    self.symbol(k)
                    self.tulis(v)
        elif isinstance(o, list):
            if self.link(o):
                return
            self.out += b"["
            self.int_(len(o))
            for x in o:
                self.tulis(x)
        elif isinstance(o, RHash):
            if self.link(o):
                return
            self.out += b"}" if o.default is not None else b"{"
            self.int_(len(o))
            for k, v in o.items():
                self.tulis(k.v)
                self.tulis(v)
            if o.default is not None:
                self.tulis(o.default)
        elif isinstance(o, RObj):
            if self.link(o):
                return
            self.out += b"S" if getattr(o, "struct", False) else b"o"
            self.symbol(o.kelas)
            self.int_(len(o.ivar))
            for k, v in o.ivar.items():
                self.symbol(k)
                self.tulis(v)
        elif isinstance(o, RRaw):
            if o.tipe in "eC":
                self.out += o.tipe.encode()
                self.symbol(o.kelas)
                self.tulis(o.data)
                return
            if self.link(o):
                return
            iv = getattr(o, "ivar", None)
            if iv:
                self.out += b"I"
            self.out += o.tipe.encode()
            if o.tipe == "u":
                self.symbol(o.kelas)
                self.byt(o.data)
            elif o.tipe == "U":
                self.symbol(o.kelas)
                self.tulis(o.data)
            elif o.tipe == "/":
                self.byt(o.data[0])
                self.out.append(o.data[1])
            else:
                self.byt(o.data)
            if iv:
                self.int_(len(iv))
                for k, v in iv.items():
                    self.symbol(k)
                    self.tulis(v)
        else:
            raise TypeError(f"tidak bisa ditulis ke Marshal: {type(o).__name__}")


def marshal_baca_semua(data):
    """Save RGSS = beberapa dump Marshal berurutan. -> [objek]"""
    out, p = [], 0
    while p < len(data):
        if data[p:p + 2] != b"\x04\x08":
            raise ValueError(f"bukan Marshal 4.8 di posisi {p}")
        r = _MarshalBaca(data, p + 2)
        out.append(r.baca())
        p = r.p
    return out


def marshal_tulis_semua(objek):
    out = bytearray()
    for o in objek:
        w = _MarshalTulis()
        w.tulis(o)
        out += b"\x04\x08" + w.out
    return bytes(out)


def ubah_save_rgss(objek, opsi):
    """Cari Game_Party/Game_Switches/Game_Variables/Game_System di dump save lalu ubah. -> daftar perubahan."""
    ubah = []
    for o in objek:
        if not isinstance(o, RObj):
            continue
        if o.kelas == "Game_Party" and opsi.get("gold") is not None:
            o.ivar[RSym("@gold")] = max(0, min(9999999, int(opsi["gold"])))
            ubah.append(f"gold = {o.ivar[RSym('@gold')]}")
        elif o.kelas == "Game_Switches":
            d = o.ivar.get(RSym("@data"))
            for i in opsi.get("switch_on") or []:
                if isinstance(d, list) and 0 < int(i) < 5000:
                    while len(d) <= int(i):
                        d.append(None)
                    d[int(i)] = True
                    ubah.append(f"switch {i} = ON")
        elif o.kelas == "Game_Variables":
            d = o.ivar.get(RSym("@data"))
            for i, v in (opsi.get("variabel") or {}).items():
                if isinstance(d, list) and 0 < int(i) < 5000 and isinstance(v, int):
                    while len(d) <= int(i):
                        d.append(0)
                    d[int(i)] = v
                    ubah.append(f"variabel {i} = {v}")
        elif o.kelas == "Game_System" and opsi.get("save_dimana_saja"):
            for k in ("@save_disabled", "@menu_disabled"):
                if RSym(k) in o.ivar:
                    o.ivar[RSym(k)] = False
            ubah.append("simpan & menu diaktifkan")
    return ubah


# ---------- KiriKiri / Kirikiroid2: variabel sistem sf (savedata/*.ksd) ----------
# Berkas .ksd = hasil Dictionary.saveStruct: teks TJS "%[ "nama" => nilai, ... ]", polos (UTF-16LE/UTF-8/SJIS)
# atau disamarkan header FE FE <mode> FF FE (0 XOR, 1 tukar bit, 2 zlib). Ditulis kembali dalam bentuk yang sama.
class TjsMentah:
    """Token TJS yang disimpan apa adanya (angka, void, string literal) agar tulis ulang tidak mengubah apa pun."""
    __slots__ = ("teks",)

    def __init__(self, teks):
        self.teks = teks

    def __repr__(self):
        return f"TjsMentah({self.teks!r})"


class TjsStr(TjsMentah):
    __slots__ = ("nilai",)

    def __init__(self, teks, nilai):
        super().__init__(teks)
        self.nilai = nilai


class TjsKamus(list):
    """Kamus TJS %[...] sebagai daftar pasangan [kunci TjsStr, nilai] (urutan dipertahankan)."""


_TJS_ESC = {"n": "\n", "t": "\t", "r": "\r", "\\": "\\", '"': '"', "'": "'", "a": "\a", "b": "\b", "f": "\f", "v": "\v", "0": "\0"}


def _tjs_str(s, i):
    q = s[i]
    j, out = i + 1, []
    while j < len(s) and s[j] != q:
        if s[j] == "\\" and j + 1 < len(s):
            c = s[j + 1]
            if c == "x":
                m = re.match(r"[0-9a-fA-F]{1,4}", s[j + 2:])
                if m:
                    out.append(chr(int(m.group(), 16)))
                    j += 2 + len(m.group())
                    continue
            out.append(_TJS_ESC.get(c, c))
            j += 2
            continue
        out.append(s[j])
        j += 1
    if j >= len(s):
        raise ValueError("string TJS tidak ditutup")
    return TjsStr(s[i:j + 1], "".join(out)), j + 1


def tjs_urai(s):
    """Teks saveStruct -> objek (TjsKamus / list / TjsMentah)."""
    pos = [0]

    def lewati():
        while pos[0] < len(s):
            c = s[pos[0]]
            if c in " \t\r\n\ufeff":
                pos[0] += 1
            elif s.startswith("//", pos[0]):
                k = s.find("\n", pos[0])
                pos[0] = len(s) if k < 0 else k + 1
            elif s.startswith("/*", pos[0]):
                k = s.find("*/", pos[0])
                pos[0] = len(s) if k < 0 else k + 2
            elif s.startswith("(const)", pos[0]):
                pos[0] += 7
            else:
                break

    def nilai():
        lewati()
        i = pos[0]
        if s.startswith("%[", i):
            pos[0] += 2
            d = TjsKamus()
            while True:
                lewati()
                if s.startswith("]", pos[0]):
                    pos[0] += 1
                    return d
                k = nilai()
                lewati()
                if not s.startswith("=>", pos[0]):
                    raise ValueError(f"'=>' diharapkan di posisi {pos[0]}")
                pos[0] += 2
                d.append([k, nilai()])
                lewati()
                if s.startswith(",", pos[0]):
                    pos[0] += 1
        if s.startswith("[", i):
            pos[0] += 1
            a = []
            while True:
                lewati()
                if s.startswith("]", pos[0]):
                    pos[0] += 1
                    return a
                a.append(nilai())
                lewati()
                if s.startswith(",", pos[0]):
                    pos[0] += 1
        if i < len(s) and s[i] in "\"'":
            v, pos[0] = _tjs_str(s, i)
            return v
        if s.startswith("<%", i):
            k = s.find("%>", i)
            if k < 0:
                raise ValueError("oktet TJS tidak ditutup")
            pos[0] = k + 2
            return TjsMentah(s[i:k + 2])
        m = re.compile(r"[-+]?(0x[0-9a-fA-F.]+(p[-+]?\d+)?|\d+(\.\d*)?(e[-+]?\d+)?|NaN|Infinity)|void|true|false|null",
                       re.I).match(s, i)
        if not m or not m.group():
            raise ValueError(f"token TJS tidak dikenal di posisi {i}: {s[i:i + 20]!r}")
        pos[0] = m.end()
        return TjsMentah(m.group())

    hasil = nilai()
    lewati()
    if pos[0] < len(s):
        raise ValueError(f"sisa teks setelah struktur TJS di posisi {pos[0]}")
    return hasil


def tjs_tulis(o, lekuk=0):
    sp = " " * lekuk
    if isinstance(o, TjsKamus):
        if not o:
            return "%[]"
        isi = ",\n".join(f"{sp} {tjs_tulis(k)} => {tjs_tulis(v, lekuk + 1)}" for k, v in o)
        return f"%[\n{isi}\n{sp}]"
    if isinstance(o, list):
        if not o:
            return "[]"
        if all(not isinstance(v, list) for v in o):
            return "[" + ", ".join(tjs_tulis(v) for v in o) + "]"
        return "[\n" + ",\n".join(f"{sp} {tjs_tulis(v, lekuk + 1)}" for v in o) + f"\n{sp}]"
    if isinstance(o, TjsMentah):
        return o.teks
    if isinstance(o, str):
        return '"' + o.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n").replace("\t", "\\t") + '"'
    return str(int(o)) if isinstance(o, bool) else repr(o)


def _kiri_samarkan(teks_utf16, mode):
    """Kebalikan kiri_buka_teks: bytes UTF-16LE tanpa BOM -> berkas bersamaran FE FE <mode> FF FE."""
    kepala = b"\xfe\xfe" + bytes([mode]) + b"\xff\xfe"
    if mode == 2:
        z = zlib.compress(teks_utf16, 9)
        return kepala + struct.pack("<QQ", len(z), len(teks_utf16)) + z
    n = len(teks_utf16) // 2
    ch = list(struct.unpack(f"<{n}H", teks_utf16[:n * 2]))
    if mode == 0:
        ch = [c ^ (((c & 0xFE) << 8) ^ 1) if c >= 0x20 else c for c in ch]
    elif mode == 1:
        ch = [((c & 0xAAAA) >> 1) | ((c & 0x5555) << 1) for c in ch]
    return kepala + struct.pack(f"<{n}H", *ch)


def baca_ksd(path):
    """-> (objek TJS, bentuk) bentuk = {"samaran": None|0|1|2, "enc": ...} untuk tulis_ksd."""
    raw = _baca_byte(path)
    samaran = raw[2] if len(raw) >= 5 and raw[:2] == b"\xfe\xfe" and raw[3:5] == b"\xff\xfe" else None
    b = kiri_buka_teks(raw)
    if b[:2] == b"\xff\xfe":
        enc, teks = "utf-16-le", b[2:].decode("utf-16-le")
    elif b[:3] == b"\xef\xbb\xbf":
        enc, teks = "utf-8-sig", b[3:].decode("utf-8")
    else:
        for enc in ("utf-8", "cp932"):
            try:
                teks = b.decode(enc)
                break
            except UnicodeDecodeError:
                continue
        else:
            raise ValueError("isi .ksd tidak terbaca sebagai teks (mungkin format biner/terenkripsi khusus)")
    teks = teks.lstrip("\ufeff")
    if not teks.lstrip().startswith(("%[", "(const)", "[")):
        raise ValueError("isi .ksd bukan struktur TJS %[...]")
    return tjs_urai(teks), {"samaran": samaran, "enc": enc}


def tulis_ksd(path, obj, bentuk):
    teks = tjs_tulis(obj) + "\n"
    if bentuk.get("samaran") is not None:
        data = _kiri_samarkan(teks.encode("utf-16-le"), bentuk["samaran"])
    elif bentuk.get("enc") == "utf-16-le":
        data = b"\xff\xfe" + teks.encode("utf-16-le")
    else:
        data = teks.encode(bentuk.get("enc") or "utf-8")
    with open(path + ".tmp", "wb") as f:
        f.write(data)
    os.replace(path + ".tmp", path)


POLA_FLAG_GALERI = (r"cg|gallery|galler|scene|recollect|kaisou|kaisō|回想|replay|omake|ending|album|memor|"
                    r"^ev\d|^ev_|event_?(cg|flag|open|seen)|music_?room|bgm_?(flag|open|unlock|seen|list)|"
                    r"unlock|opened|clear|鑑賞|おまけ|シーン")
# kunci pengaturan yang tidak boleh ikut dinyalakan walau namanya mirip (mis. sf.bgmvolume, sf.scenespeed)
POLA_BUKAN_FLAG = re.compile(r"vol|speed|wait|skip|auto|config|font|window|alpha|opacity|size|pos|_x$|_y$|last|count|time",
                             re.I)
_ANGKA_TJS = re.compile(r"^[-+]?(0x0+(\.0*)?(p[-+]?\d+)?|0+(\.0*)?(e[-+]?\d+)?)$", re.I)


def _flag_mati(v):
    return isinstance(v, TjsMentah) and not isinstance(v, TjsStr) and \
        (v.teks.lower() in ("void", "false", "null") or bool(_ANGKA_TJS.match(v.teks)))


def _flag_angka(v):
    return isinstance(v, TjsMentah) and not isinstance(v, TjsStr) and not v.teks.startswith("<%")


def ksd_flag_galeri(obj, pola=None, nyalakan=False):
    """Cari flag galeri/CG/adegan di sf. Kunci yang cocok pola: nilai angka 0/void -> 1, juga isi daftar/kamus
    di bawahnya. Hanya nilai angka yang disentuh (teks & struktur lain dibiarkan).
    -> daftar (jalur, nilai_lama) yang mati (dan dinyalakan bila nyalakan=True)."""
    rx = re.compile(pola or POLA_FLAG_GALERI, re.I)
    temuan = []

    def jalan(o, jalur, cocok):
        if isinstance(o, TjsKamus):
            for pas in o:
                k, v = pas
                nama = k.nilai if isinstance(k, TjsStr) else getattr(k, "teks", str(k))
                if POLA_BUKAN_FLAG.search(nama) and not (pola and rx.search(nama)):
                    continue
                c = cocok or bool(rx.search(nama))
                jp = f"{jalur}.{nama}" if jalur else nama
                if c and _flag_mati(v):
                    temuan.append((jp, v.teks))
                    if nyalakan:
                        pas[1] = TjsMentah("1")
                else:
                    jalan(v, jp, c)
        elif isinstance(o, list):
            if not cocok or not o or not all(_flag_angka(v) for v in o):
                for i, v in enumerate(o):
                    if isinstance(v, list):
                        jalan(v, f"{jalur}[{i}]", cocok)
                return
            for i, v in enumerate(o):
                if _flag_mati(v):
                    temuan.append((f"{jalur}[{i}]", v.teks))
                    if nyalakan:
                        o[i] = TjsMentah("1")

    jalan(obj, "sf", False)
    return temuan


# ---------- flag galeri yang DITULIS skrip game (sf.nama = 1) ----------
# Galeri KiriKiri/Tyrano sering memakai flag sf yang baru ada di save setelah adegannya dilihat. Nama & nilainya
# dibaca dari skrip game itu sendiri (bukan tebakan), lalu hanya nama yang cocok pola galeri yang dipakai.
_RE_SF_SET = re.compile(
    r"""(?<![\w.$])(?:sf|kag\s*\.\s*scflags|(?:TYRANO\s*\.\s*kag|this\s*\.\s*kag|kag)\s*\.\s*variable\s*\.\s*sf)\s*"""
    r"""(?:\.\s*([A-Za-z_]\w{0,79})|\[\s*(["'])([A-Za-z_][\w.\-]{0,79})\2\s*\])\s*=(?!=)\s*"""
    r"""(true|"[^"\\\n]{1,40}"|'[^'\\\n]{1,40}'|[-+]?\d{1,9}(?![\w.]))""")
BATAS_FLAG_SKRIP = 3000


def flag_sf_dari_teks(teks_daftar, pola=None):
    """Daftar teks skrip -> {nama: nilai} untuk sf.nama = <nilai benar> yang namanya cocok pola galeri.
    nilai: int (angka bukan nol), True, atau str. Nilai pertama yang ditemukan yang dipakai."""
    rx = re.compile(pola or POLA_FLAG_GALERI, re.I)
    hasil = {}
    for teks in teks_daftar:
        for m in _RE_SF_SET.finditer(teks or ""):
            nama = m.group(1) or m.group(3)
            if nama in hasil or not rx.search(nama) or (POLA_BUKAN_FLAG.search(nama) and not pola):
                continue
            v = m.group(4)
            if v == "true":
                nilai = True
            elif v[0] in "\"'":
                nilai = v[1:-1]
                if nilai.strip().lower() in ("", "0", "false", "off", "no", "void", "null"):
                    continue
            else:
                nilai = int(v)
                if nilai == 0:
                    continue
            hasil[nama] = nilai
            if len(hasil) >= BATAS_FLAG_SKRIP:
                return hasil
    return hasil


def _dekode_skrip(raw):
    b = kiri_buka_teks(raw) if raw[:2] == b"\xfe\xfe" else raw
    enc, bom = deteksi_enc(b)
    return b[len(bom):].decode(enc, "replace")


def teks_skrip_kiri(root, batas=64 * 1048576):
    """Isi semua .ks/.tjs game KiriKiri (lepas di folder + di dalam .xp3 yang tidak terenkripsi khusus), sebagai teks."""
    out, total = [], 0
    for r, ds, fs in os.walk(root):
        ds[:] = [d for d in ds if not d.startswith((".", "_"))]
        for f in sorted(fs):
            p = os.path.join(r, f)
            low = f.lower()
            try:
                if low.endswith((".ks", ".tjs")) and os.path.getsize(p) <= 8 * 1048576:
                    raw = _baca_byte(p)
                    out.append(_dekode_skrip(raw))
                    total += len(raw)
                elif low.endswith(".xp3"):
                    with open(p, "rb") as fh:
                        for nama, (segs, prot) in xp3_indeks(fh).items():
                            if not nama.lower().endswith((".ks", ".tjs")) or total > batas:
                                continue
                            isi = xp3_baca(fh, segs)
                            if prot or isi[:2] == b"\xfe\xfe":
                                buka = kiri_coba_buka(isi)
                                if buka is None:
                                    continue
                                isi = buka[0]
                            out.append(_dekode_skrip(isi))
                            total += len(isi)
            except Exception:
                continue
            if total > batas:
                return out
    return out


def flag_galeri_skrip_kiri(root, pola=None):
    return flag_sf_dari_teks(teks_skrip_kiri(root), pola)


def _tjs_literal(nilai):
    if nilai is True:
        return TjsMentah("1")
    if isinstance(nilai, str):
        return TjsStr(tjs_tulis(nilai), nilai)
    return TjsMentah(str(int(nilai)))


def ksd_tambah_flag(obj, flag):
    """Isi sf dari {nama: nilai}: kunci yang belum ada ditambahkan, yang masih 0/void dinyalakan, sisanya dibiarkan.
    -> jumlah yang berubah."""
    if not isinstance(obj, TjsKamus):
        return 0
    ada = {pas[0].nilai: pas for pas in obj if isinstance(pas[0], TjsStr)}
    n = 0
    for nama, nilai in flag.items():
        pas = ada.get(nama)
        if pas is None:
            obj.append([TjsStr(tjs_tulis(nama), nama), _tjs_literal(nilai)])
            n += 1
        elif _flag_mati(pas[1]):
            pas[1] = _tjs_literal(nilai)
            n += 1
    return n


def ubah_save_ksd(obj, opsi):
    ubah = []
    if opsi.get("galeri"):
        t = ksd_flag_galeri(obj, opsi.get("pola"), nyalakan=True)
        if t:
            ubah.append(f"{len(t)} flag galeri/CG/adegan dinyalakan")
    if opsi.get("flag_skrip"):
        n = ksd_tambah_flag(obj, opsi["flag_skrip"])
        if n:
            ubah.append(f"{n} flag galeri dari skrip game diisi")
    for nama, nilai in (opsi.get("set") or {}).items():
        if isinstance(obj, TjsKamus):
            for pas in obj:
                if isinstance(pas[0], TjsStr) and pas[0].nilai == nama:
                    pas[1] = TjsMentah(str(nilai))
                    break
            else:
                obj.append([TjsStr(tjs_tulis(nama), nama), TjsMentah(str(nilai))])
            ubah.append(f"sf.{nama} = {nilai}")
    return ubah


def ubah_save(pr, path, opsi):
    """Ubah satu berkas save (dicadangkan dulu ke _asli/<game>/saves_backup/<waktu>/). -> daftar perubahan."""
    cad = cadangkan_save(pr, path)
    low = path.lower()
    if low.endswith((".rpgsave", ".rmmzsave")):
        obj, jenis = baca_save_mv(path)
        ubah = ubah_save_mv(obj, opsi)
        if ubah:
            tulis_save_mv(path, obj, jenis)
    elif re.search(r"\.(rxdata|rvdata2?)$", low):
        objek = marshal_baca_semua(_baca_byte(path))
        ubah = ubah_save_rgss(objek, opsi)
        if ubah:
            data = marshal_tulis_semua(objek)
            with open(path + ".tmp", "wb") as f:
                f.write(data)
            os.replace(path + ".tmp", path)
    elif low.endswith(".ksd"):
        obj, bentuk = baca_ksd(path)
        ubah = ubah_save_ksd(obj, opsi)
        if ubah:
            tulis_ksd(path, obj, bentuk)
    else:
        raise ValueError("Jenis save belum didukung (RPG Maker MV/MZ, XP/VX/Ace, KiriKiri .ksd).")
    print(f"  {os.path.basename(path)}: {', '.join(ubah) or 'tidak ada yang diubah'} (cadangan: {cad})")
    return ubah


RENPY_DEBUG = "99_ocg_test_helper.rpy"


def aktifkan_debug_renpy(pr):
    """Ren'Py: console (Shift+O) & developer mode untuk menguji terjemahan. Dihapus otomatis saat Kemas APK."""
    g = ci(getattr(pr, "root", None) or pr.folder, "game") or os.path.join(pr.folder, "game")
    p = os.path.join(g, RENPY_DEBUG)
    with open(p, "w", encoding="utf-8") as f:
        f.write("# dibuat NgertiGame untuk uji terjemahan; hapus sebelum dibagikan\n"
                "init 999 python:\n    config.developer = True\n    config.console = True\n")
    return p


def hapus_debug_renpy(pr):
    n = 0
    for r, _, fs in os.walk(pr.folder):
        for f in fs:
            if f in (RENPY_DEBUG, RENPY_DEBUG + "c"):
                os.remove(os.path.join(r, f))
                n += 1
    return n


_RE_KSD_SISTEM = re.compile(r"(su|system)\.ksd$", re.I)


def save_sistem_kiri(pr):
    """Berkas variabel sistem (sf) KiriKiri di folder game: datasu.ksd / <nama>su.ksd / system.ksd. Terbaru dulu."""
    ks = [x for x in daftar_save(pr) if _RE_KSD_SISTEM.search(os.path.basename(x))]
    return sorted(ks, key=lambda x: (not os.path.basename(x).lower().startswith("datasu"), -os.path.getmtime(x)))


def aksi_buka_galeri_kiri(pr, yakin=None):
    """KiriKiri / Kirikiroid2: buka galeri CG/adegan langsung di save variabel sistem (sf), tanpa APK.
    Flag yang sudah ada di save dinyalakan, flag yang ditulis skrip game (sf.cg_xx = 1) ditambahkan."""
    print(f"\n== BUKA GALERI (KiriKiri / Kirikiroid2): {pr.nama} ==")
    saves = save_sistem_kiri(pr)
    if not saves:
        print("  Save variabel sistem (savedata/datasu.ksd) belum ada di folder game ini.\n"
              "  Mainkan game sekali di Kirikiroid2 dari folder ini, lalu keluar lewat menu game (bukan ditutup paksa)\n"
              "  supaya datasu.ksd tertulis. Setelah itu ulangi menu ini.")
        return False
    path = saves[0]
    try:
        obj, _b = baca_ksd(path)
    except Exception as ex:
        print(f"  [!] {os.path.basename(path)} tidak terbaca: {ex}")
        return False
    mati = ksd_flag_galeri(obj)
    skrip = flag_galeri_skrip_kiri(getattr(pr, "root", None) or pr.folder)
    ada = {pas[0].nilai: pas[1] for pas in obj if isinstance(pas[0], TjsStr)} if isinstance(obj, TjsKamus) else {}
    baru = {k: v for k, v in skrip.items() if k not in ada or _flag_mati(ada[k])}
    print(f"  Save: {os.path.relpath(path, pr.folder)}")
    print(f"  {len(mati)} flag galeri di save masih terkunci; {len(baru)} flag galeri dari skrip game belum terisi"
          + (" (" + ", ".join(list(baru)[:8]) + (" ..." if len(baru) > 8 else "") + ")" if baru else "") + ".")
    if not mati and not baru:
        print("  Tidak ada yang perlu dibuka: semua flag galeri yang dikenali sudah menyala.\n"
              "  Bila galeri game tetap terkunci, game memakai penanda lain; coba Alat uji save > Ubah sf lain.")
        return True
    if yakin is None:
        yakin = tanya("Tutup game di Kirikiroid2 dulu. Buka galeri sekarang? (y/n)", "y").lower().startswith("y")
    if not yakin:
        print("  Dibatalkan.")
        return True
    try:
        ubah_save(pr, path, {"galeri": True, "flag_skrip": baru})
    except Exception as ex:
        print(f"  [!] Gagal: {ex}. Save asli tidak diubah.")
        return False
    print("  Selesai. Buka game lagi di Kirikiroid2 dan lihat menu galeri/回想.\n"
          "  Bila tidak berubah, game sempat terbuka dan menimpa save saat keluar: tutup game, lalu ulangi.")
    return True


def aksi_save_helper(pr):
    """Menu alat uji: ubah save / debug Ren'Py."""
    print(f"\n== ALAT UJI SAVE: {pr.nama} ==")
    if pr.engine == "RENPY":
        ada = any(RENPY_DEBUG in fs for _, _, fs in os.walk(pr.folder))
        j = tanya(("Debug Ren'Py AKTIF. 1 matikan" if ada else "1 aktifkan console & developer mode (Shift+O)") + " | 0 batal", "0")
        if j == "1":
            if ada:
                print(f"  {hapus_debug_renpy(pr)} berkas debug dihapus.")
            else:
                print(f"  Dibuat {aktifkan_debug_renpy(pr)}. Akan dihapus otomatis saat Kemas APK.")
        return True
    saves = daftar_save(pr)
    if not saves:
        print("Belum ada berkas save (main dan simpan dulu sekali). Didukung: RPG Maker MV/MZ, XP/VX/VX Ace, "
              "KiriKiri/Kirikiroid2 (savedata/datasu.ksd).")
        return False
    ksd = [x for x in saves if x.lower().endswith(".ksd")]
    if ksd:
        # utamakan berkas variabel sistem (datasu/system) di atas
        ksd.sort(key=lambda x: (not _RE_KSD_SISTEM.search(os.path.basename(x)), x))
        saves = ksd + [x for x in saves if x not in ksd]
    for i, s_ in enumerate(saves, 1):
        print(f"  {i}. {os.path.relpath(s_, pr.folder)}")
    try:
        path = saves[int(tanya("Nomor save", "1")) - 1]
    except (ValueError, IndexError):
        return False
    if path.lower().endswith(".ksd"):
        try:
            obj, _b = baca_ksd(path)
        except Exception as ex:
            print(f"  [!] {os.path.basename(path)} tidak terbaca: {ex}")
            return False
        t = ksd_flag_galeri(obj)
        print(f"  {len(t)} flag galeri/CG/adegan masih terkunci" + (": " + ", ".join(j for j, _ in t[:12]) +
                                                                  (" ..." if len(t) > 12 else "") if t else "."))
        opsi = {}
        pola = tanya("Pola nama flag (regex, kosong = bawaan cg/gallery/scene/replay/omake/ending/...)", "").strip()
        if pola:
            try:
                re.compile(pola)
                opsi["pola"] = pola
                t = ksd_flag_galeri(obj, pola)
                print(f"  Dengan pola itu: {len(t)} flag.")
            except re.error as ex:
                print(f"  [!] Pola tidak sah ({ex}); dipakai pola bawaan.")
        skrip = {}
        if _RE_KSD_SISTEM.search(os.path.basename(path)):
            ada = {pas[0].nilai: pas[1] for pas in obj if isinstance(pas[0], TjsStr)} if isinstance(obj, TjsKamus) else {}
            skrip = {k: v for k, v in flag_galeri_skrip_kiri(getattr(pr, "root", None) or pr.folder, opsi.get("pola")).items()
                     if k not in ada or _flag_mati(ada[k])}
            if skrip:
                print(f"  {len(skrip)} flag galeri dari skrip game belum ada di save: " + ", ".join(list(skrip)[:12]) +
                      (" ..." if len(skrip) > 12 else ""))
        if (t or skrip) and tanya("Buka semua (jadikan 1)? (y/n)", "y").lower().startswith("y"):
            opsi["galeri"] = True
            if skrip:
                opsi["flag_skrip"] = skrip
        for pas in re.findall(r"([A-Za-z_]\w*)\s*=\s*(-?\d+)", tanya("Ubah sf lain, mis. clear=1, route=3 (kosong = tidak)", "")):
            opsi.setdefault("set", {})[pas[0]] = int(pas[1])
        if not opsi.get("galeri") and not opsi.get("set"):
            print("  Tidak ada yang diubah.")
            return True
        try:
            ubah_save(pr, path, opsi)
        except Exception as ex:
            print(f"  [!] Gagal: {ex}. Save asli tidak diubah.")
            return False
        print("  Jalankan game untuk melihat galeri. Bila game sedang terbuka, tutup dulu lalu ulangi: KiriKiri menimpa datasu.ksd saat keluar.")
        return True
    opsi = {}
    g = tanya("Gold baru (kosong = tidak diubah)", "").strip()
    if g.isdigit():
        opsi["gold"] = int(g)
    if tanya("Aktifkan simpan & menu di mana saja? (y/n)", "y").lower().startswith("y"):
        opsi["save_dimana_saja"] = True
    sw = tanya("Nyalakan switch nomor (pisahkan koma, kosong = tidak ada)", "").strip()
    opsi["switch_on"] = [int(x) for x in re.findall(r"\d+", sw)]
    if path.lower().endswith((".rpgsave", ".rmmzsave")):
        tp = re.findall(r"\d+", tanya("Pindah ke peta: id,x,y (kosong = tidak)", ""))
        if len(tp) == 3:
            opsi["teleport"] = tp
    try:
        ubah_save(pr, path, opsi)
    except Exception as ex:
        print(f"  [!] Gagal: {ex}. Save asli tidak diubah.")
        return False
    return True


INJECT_ENGINE = {"TYRANO": "tyrano_inject", "MV": "mv_inject", "MZ": "mv_inject", "RGSS": "rgss_inject",
                 "RENPY": "renpy_inject", "KIRIKIRI": "kiri_inject", "GODOT": "godot_inject", "UNITY": "unity_inject"}


def inject_engine(pr, entries, lap):
    """Inject per engine, lalu kotak dialog diperiksa (kelebihan baris dipecah ke halaman/kotak berikutnya, atau dialog
    yang tidak muat dicatat). -> jumlah file yang ditulis."""
    info = None
    if pr.engine in INJECT_ENGINE:
        n = globals()[INJECT_ENGINE[pr.engine]](pr, entries, lap)
        if pr.engine == "TYRANO":
            info = dict(TYRANO_KOTAK_INFO)
        elif pr.engine == "KIRIKIRI":
            f = os.path.join(pr.kerja, "kag_kotak.json")
            try:
                info = baca_json(f) if os.path.exists(f) else None
            except Exception:
                info = None
    else:
        entries, lebar = bungkus_vn(entries, pr.engine)
        if lebar:
            print(f"Lebar baris dialog: ±{lebar} kolom menurut teks asli game; terjemahan dibungkus di spasi."
                  + (f" {BUNGKUS_VN_INFO['dipecah']} dialog dipecah ke halaman berikutnya (lebih dari "
                     f"{BUNGKUS_VN_INFO['baris']} baris)." if BUNGKUS_VN_INFO.get("dipecah") else ""))
        n = VN_ENGINE[pr.engine]["inject"](pr, entries, lap)
        info = dict(BUNGKUS_VN_INFO)
    pr._tahap = "kotak"
    try:
        KOTAK_AKHIR[0] = periksa_kotak_inject(pr, entries, info)
    except Exception:
        catat_galat_diam()
        KOTAK_AKHIR[0] = None
    return n


KOTAK_AKHIR = [None]


def aksi_inject(pr, aktif=False):
    """aktif: None = semua bagian, list = hanya bagian itu, False (bawaan) = pakai pilihan terakhir (status_inject.json).
    Setiap Inject membangun ulang file game dari salinan ASLI + semua bagian aktif, memverifikasi hasilnya,
    lalu menyimpan titik pulih."""
    print(f"\n== INJECT: {pr.nama} ({pr.engine}) ==")
    data = muat_entries(pr)
    if not data:
        print("Hasil ekstrak (folder teks/) belum ada. Jalankan Ekstrak dulu.")
        return False
    st = baca_status_inject(pr)
    if aktif is False:
        aktif = st.get("aktif")
    INJEK["tinjau"] = aktif is None or REL_TINJAU in aktif
    INJEK["gambar"] = aktif is None or "gambar" in aktif
    semua_entries = data["entries"]
    peta = data.get("nama_peta") or {}
    entries = [e for e in semua_entries if aktif is None or bagian_untuk(e, pr.engine, peta)[0] in aktif]
    tidak_aktif = []                           # baris berterjemahan yang tidak ikut karena bagiannya tidak dipilih
    if aktif is not None:
        print(f"Bagian aktif: {len(aktif)} ({', '.join(aktif[:6])}{' ...' if len(aktif) > 6 else ''})")
        for e in semua_entries:
            b = bagian_untuk(e, pr.engine, peta)[0]
            if b not in aktif and (e.get("translation") or "").strip() and e["translation"] != e["original"] \
                    and not e.get("dilewati"):
                tidak_aktif.append((b, e))
    n_reset = reset_ke_asli(pr)
    if n_reset:
        print(f"  {n_reset} file game dikembalikan ke asli dulu (dibangun ulang dari salinan asli).")
    if pr.engine in ("MV", "MZ", "RGSS"):
        nk = cek_kembar_db(entries)
        if nk:
            print(f"  [!] {nk} nama/istilah diterjemahkan SAMA padahal aslinya berbeda -> tidak disuntik (lihat inject_dilewati.txt)")
    nb = bersihkan_gema(entries, pola_engine(pr), nama_tokoh(pr, entries)) + rapikan_nama_game(pr, entries)
    if nb:
        simpan_teks(pr, data)
        print(f"{nb} terjemahan dirapikan otomatis (salinan teks asli / sisa huruf Jepang ringan).")
    if SET.get("qa_sebelum_inject", True) and ringkas_qa_sebelum_inject(pr):
        data = muat_entries(pr)
        semua_entries = data["entries"]
        entries = [e for e in semua_entries if aktif is None or bagian_untuk(e, pr.engine, peta)[0] in aktif]
    sudah = sum(1 for e in entries if e["translation"].strip() and e["translation"] != e["original"])
    ada_gambar = os.path.isdir(folder_gambar(pr)) and any(fs for _, _, fs in os.walk(folder_gambar(pr)))
    if not sudah and not ada_gambar:
        if aktif is not None and any(x["translation"].strip() for x in semua_entries):
            print("Bagian yang dipilih belum berisi terjemahan. Game dibiarkan seperti aslinya.")
            st["aktif"] = aktif
            tulis_status_inject(pr, st)
        else:
            print("Belum ada terjemahan. Jalankan Terjemahkan dulu.")
        return False
    lap = Laporan()
    if pr.engine in ("MV", "MZ", "RGSS"):
        w = hitung_lebar(entries)
        k = siapkan_kotak(pr, data)
        if k:
            nw = sum(1 for e in entries if e.get("wajah"))
            if k.get("dari_asli"):
                print(f"Lebar kotak menurut pengaturan game {k['area_asli']}px, tetapi baris asli terpanjang hanya muat ~{k['area']}px "
                      f"(game memakai tata letak khusus); batas diturunkan mengikuti teks asli.")
            print(f"Kotak dialog dibaca dari game ({k['sumber']}): area teks {k['area']}px, dengan foto wajah {k['area_wajah']}px, "
                  f"font {k['ukuran_font']}px" + (f" ({os.path.basename(k['font_path'])}, diukur per piksel)" if k["font_path"] else " (lebar huruf diperkirakan)")
                  + f"; {nw} dialog berfoto wajah.")
        elif pr.engine in ("MV", "MZ", "RGSS") and SET.get("mode_bungkus", "otomatis") == "otomatis" and not data.get("info_wajah"):
            print("[Info] Hasil ekstrak ini dibuat versi lama (belum mencatat dialog berfoto wajah). Jalankan Ekstrak ulang (menu 1; terjemahan dipertahankan) agar lebar kotak dibaca dari game.")
        if k:
            pass
        elif w:
            print(f"Lebar baris dialog: {SET['mode_bungkus']} (acuan {w} kolom; tiap dialog mengikuti lebar teks aslinya)")
    lolos = [e for e in entries if e.get("kind") == "lolos"]
    entries = [e for e in entries if e.get("kind") != "lolos"]
    entries, n_sintaks = jaga_sintaks(entries, pr.engine, pola_engine(pr), lap)
    if n_sintaks:
        print(f"[Pengaman] {n_sintaks} baris sintaks/kode game yang terjemahannya berbeda dari asli tidak disuntik "
              "(teks asli dipakai).")
    if pr.engine not in INJECT_ENGINE and pr.engine not in VN_ENGINE:
        print("Engine belum didukung.")
        return False
    n = asisten_jalankan_inject(pr, entries, lap, inject_engine)
    if lolos and pr.engine in ("MV", "MZ"):
        nl = pasang_teks_lolos(pr, lolos, lap)
        if nl:
            n += 1
            print(f"{nl} teks lolos (tertangkap saat Uji main) diterjemahkan lewat plugin OCT_TeksLolos.js.")
    kb = getattr(pr, "bayangan", None)
    if pr.engine == "TYRANO" and kb and not pr.kemasan:
        path, tipe = kb
        if (os.path.isfile(os.path.join(pr.root, "index.html")) or os.path.isfile(os.path.join(pr.root, "package.json"))
                or ci(pr.root, "data") or ci(pr.root, "tyrano")):
            hilang = []
            if tipe == "asar":
                try:
                    ada = set()
                    for dp, dn, fn in os.walk(pr.root):
                        for x in fn:
                            ada.add(os.path.relpath(os.path.join(dp, x), pr.root).replace(os.sep, "/"))
                    hilang = sorted(daftar_asar(path) - ada)
                except Exception as ex:
                    hilang = [f"(gagal membaca {os.path.basename(path)}: {ex})"]
            if hilang and tipe == "asar" and not hilang[0].startswith("(gagal"):
                nb = os.path.basename(path)
                print(f"[!] Folder hasil bongkaran kurang {len(hilang)} file dibanding isi {nb}, mis. {', '.join(hilang[:3])}")
                print(f"    Folder yang tidak lengkap membuat game gagal jalan (mis. ERR_CONNECTION_REFUSED di emulator).")
                print(f"    Dilengkapi dari {nb}: hanya file yang belum ada yang disalin, file yang sudah ada tidak ditimpa.")
                if tanya("Lengkapi folder dari " + nb + " sekarang? (y/n)", "y").lower().startswith("y"):
                    nn = lengkapi_dari_asar(path, pr.root)
                    print(f"    {nn} file dilengkapi.")
                    hilang = []
            if hilang:
                print(f"[!] {os.path.basename(path)} TIDAK dibungkus ulang: folder hasil bongkaran kurang {len(hilang)} file dibanding isi {os.path.basename(path)}.")
                print(f"    Contoh yang hilang: {', '.join(hilang[:5])}")
                print(f"    Bungkus ulang akan merusak game, jadi dilewati. Bongkar ulang {os.path.basename(path)} utuh ke folder itu dulu.")
            else:
                pr.cadangkan(path)
                bungkus_kemasan(pr.root, path, tipe)
                print(f"{os.path.basename(path)} ada di samping folder hasil bongkaran, dan engine memakai kemasan itu lebih dulu.")
                print(f"  -> sudah dibungkus ulang dari folder hasil bongkaran (asli aman di _asli/).")
        else:
            print(f"[!] Ada {os.path.basename(path)} di samping folder ini; engine bisa memakainya dan mengabaikan folder yang diubah.")
            print(f"    (folder {pr.root} tidak berisi index.html/package.json/data, jadi tidak dibungkus otomatis)")
    if INJEK["gambar"] and gbr_perlu_dibuat(pr):
        # editan di editor gambar yang belum dibuat (Buat belum ditekan) ikut dibuat dulu, supaya Inject memasangnya
        print(f"{len(gbr_perlu_dibuat(pr))} gambar yang sudah diedit belum dibuat: dibuat dulu sebelum dipasang.")
        gbr_buat(pr)
    ng, masalah_g = salin_gambar(pr) if INJEK["gambar"] else (0, [])
    if ng and pr.engine == "KIRIKIRI" and SET.get("buat_patch_xp3", True):
        kiri_tulis_patch(pr)                          # gambar juga masuk patch: dibaca lebih dulu oleh KiriKiri
    if ng or masalah_g:
        print(f"{ng} berkas gambar pengganti disalin dari {folder_gambar(pr)}")
        for rel, ket in masalah_g:
            print(f"  [Gambar dilewati] {rel}: {ket}")
    rusak = verifikasi_inject(pr)
    try:
        terapkan_file_asli(pr)                    # file yang terbukti membuat game macet (pemulih macet): tetap asli
    except Exception:
        catat_galat_diam()
    for rel, alasan in rusak:
        print(f"  [VERIFIKASI GAGAL] {rel}: {alasan} -> file ini dikembalikan ke asli.")
    if SET.get("pakai_kamus", True) and SET.get("kamus_global", True):
        # kamus global diisi dari hasil yang BENAR-BENAR tersuntik (bagian aktif, tidak dilewati, file lolos verifikasi)
        lewat = {(a, b) for a, b, _ in lap.dilewati}
        gagal_file = {os.path.basename(r) for r, _ in rusak}
        pola_k = pola_engine(pr)
        aman = [e for e in entri_aktif_aman(pr, data, pola_k, aktif)
                if (e.get("file"), e.get("path")) not in lewat and os.path.basename(e.get("file", "")) not in gagal_file]
        sinkron_global(pr, aman, pola_k)
    sinkron_pelajaran(pr, semua_entries)          # gaya tokoh & pilihan kata dari koreksimu + mutu model, untuk game berikutnya
    selesai_inject_kemasan(pr)
    try:
        perbarui_integritas_umum(pr)              # hash/ukuran berkas yang berubah di berkas indeks bawaan game
    except Exception as ex:
        catat_galat_diam()
        print(f"  [Info] Pembaruan hash/ukuran berkas dilewati ({ex.__class__.__name__}).")
    print(f"{lap.dipakai} entri disuntikkan ke {n} file. File asli aman di: {pr.asli}")
    f_lewat = os.path.join(pr.kerja, "inject_dilewati.txt")
    if lap.dilewati:
        with open(f_lewat, "w", encoding="utf-8") as o:
            o.write("\n".join(f"{a} | {b} | {c}" for a, b, c in lap.dilewati))
        print(f"{len(lap.dilewati)} entri dilewati (teks asli dipakai). Rinciannya: {f_lewat}")
        for alasan, jml in ringkas_alasan_dilewati(lap.dilewati):
            print(f"  - {jml}x {alasan}")
    elif os.path.exists(f_lewat):
        os.remove(f_lewat)                     # laporan Inject sebelumnya tidak berlaku lagi (dulu tertinggal & menyesatkan)
    belum = [e for e in entries if not e.get("dilewati") and
             (not (e.get("translation") or "").strip() or e["translation"] == e["original"])]
    f_belum = os.path.join(pr.kerja, "inject_belum_diterjemahkan.txt")
    if belum:
        with open(f_belum, "w", encoding="utf-8") as o:
            o.write("Baris ini belum punya terjemahan (kosong atau sama dengan asli), jadi teks asli yang tampil di game.\n"
                    "Terjemahkan lewat editor atau jalankan Terjemahkan lagi, lalu Inject ulang.\n\n")
            o.write("\n".join(f"{e.get('file')} | {e.get('path')} | " + re.sub(r"\s+", " ", e["original"])[:120]
                               for e in belum))
        contoh = "; ".join('"' + re.sub(r"\s+", " ", e["original"]).strip()[:40] + '"' for e in belum[:3])
        print(f"[!] {len(belum)} baris belum diterjemahkan, jadi teks aslinya tetap tampil di game (mis. {contoh}). "
              f"Daftarnya: {f_belum}")
    elif os.path.exists(f_belum):
        os.remove(f_belum)
    if tidak_aktif:
        print(f"[!] {len(tidak_aktif)} baris yang sudah diterjemahkan TIDAK di-inject karena bagiannya tidak dipilih: "
              + ", ".join(sorted({b for b, _ in tidak_aktif})[:4]) + (" ..." if len({b for b, _ in tidak_aktif}) > 4 else ""))
        print("    Pilih 'Inject SEMUA bagian' (atau tambahkan bagian itu) agar ikut masuk ke game.")
    pr.hasil_inject = {"dipakai": lap.dipakai, "file": n, "dilewati": len(lap.dilewati), "gambar": ng,
                       "alasan": ringkas_alasan_dilewati(lap.dilewati), "tidak_aktif": len(tidak_aktif)}
    titik = simpan_titik_pulih(pr, aktif)
    st["aktif"] = aktif
    st["terakhir"] = {"waktu": time.strftime("%Y-%m-%d %H:%M:%S"), "engine": pr.engine, "dipakai": lap.dipakai,
                      "file": n, "dilewati": len(lap.dilewati), "tidak_aktif": len(tidak_aktif), "gambar": ng,
                      "belum_diterjemahkan": len(belum),
                      "verifikasi_gagal": [r for r, _ in rusak][:20]}
    tulis_status_inject(pr, st)
    if os.path.exists(os.path.join(pr.folder, APK_INFO)) and (lap.dipakai or ng) and not getattr(pr, "_jalankan_semua", False):
        print("[!] Game ini dari APK: terjemahan baru ada di folder kerja, BELUM di game yang terpasang di HP. "
              "Jalankan Kemas APK (menu K), lalu pasang APK hasilnya (pemasangan pertama: uninstall game asli dulu).")
    if titik:
        print(f"Titik pulih dibuat: {titik} (menu 4 untuk membatalkan / kembali ke titik ini)")
    return True


EKS_MEDIA_GANTI = (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif", ".tlg", ".rpgmvp", ".png_", ".ogv", ".webm", ".mp4")


def inject_gambar(pr):
    """Pasang gambar pengganti SAJA: teks yang sudah dimasukkan tidak dibangun ulang. Gambar game yang pernah diganti
    dikembalikan ke asli dulu (agar gambar yang dikeluarkan dari daftar ikut batal), lalu gambar hasil disalin."""
    print(f"\n== INJECT GAMBAR SAJA: {pr.nama} ==")
    if gbr_perlu_dibuat(pr):
        # editan di editor gambar yang belum dibuat (Buat belum ditekan) ikut dibuat dulu, supaya terpasang
        print(f"{len(gbr_perlu_dibuat(pr))} gambar yang sudah diedit belum dibuat: dibuat dulu sebelum dipasang.")
        gbr_buat(pr)
    sumber = folder_gambar(pr)
    if not (os.path.isdir(sumber) and any(fs for _, _, fs in os.walk(sumber))):
        print("Belum ada gambar hasil/pengganti. Buat dulu di ruang Gambar (Terjemahkan tulisan di gambar).")
        return False
    if (pr.engine == "TYRANO" and getattr(pr, "bayangan", None) and not pr.kemasan) or pr.engine in ("ARTEMIS", "WOLF"):
        print("Gambar game ini ada di dalam arsip yang ditulis ulang bersama teks: Inject lengkap dijalankan."
              if pr.engine in ("ARTEMIS", "WOLF") else
              "Game ini memakai kemasan berdampingan yang harus dibungkus ulang bersama teks: Inject lengkap dijalankan.")
        st = baca_status_inject(pr)
        ak = st.get("aktif")
        return aksi_inject(pr, None if ak is None else list(dict.fromkeys(list(ak or []) + ["gambar"])))
    n_balik = 0
    for src, dst, rel in file_berubah(pr):                  # gambar lama dikembalikan; file teks tidak disentuh
        if rel.lower().endswith(EKS_MEDIA_GANTI) and not rel.startswith("_paket"):
            shutil.copy2(src, dst)
            n_balik += 1
    ng, masalah = salin_gambar(pr)
    if pr.engine == "KIRIKIRI" and SET.get("buat_patch_xp3", True):
        kiri_tulis_patch(pr)                          # gambar juga masuk patch: dibaca lebih dulu oleh KiriKiri
    print(f"{ng} berkas gambar pengganti dipasang dari {sumber}" + (f" ({n_balik} gambar lama dikembalikan dulu)" if n_balik else ""))
    for rel, ket in masalah:
        print(f"  [Gambar dilewati] {rel}: {ket}")
    selesai_inject_kemasan(pr)
    st = baca_status_inject(pr)
    ak = st.get("aktif")
    if ak is not None:
        ak = list(dict.fromkeys(list(ak or []) + ["gambar"]))   # inject teks berikutnya ikut memasang gambar
    titik = simpan_titik_pulih(pr, ak)
    st["aktif"] = ak
    st.setdefault("terakhir", {})["gambar"] = ng
    tulis_status_inject(pr, st)
    print("Teks yang sudah dimasukkan sebelumnya tetap; hanya gambar yang diperbarui.")
    if os.path.exists(os.path.join(pr.folder, APK_INFO)) and ng:
        print("[!] Game ini dari APK: jalankan Kemas APK (menu K) agar gambar baru ikut ke APK.")
    if titik:
        print(f"Titik pulih dibuat: {titik}")
    return ng > 0


def ringkas_alasan_dilewati(dilewati, maks=3):
    """Alasan entri dilewati Inject, dikelompokkan (rincian dalam kurung & nama file di depan dibuang)
    -> [(alasan, jumlah)] terbanyak dulu."""
    hit = Counter()
    for _, _, alasan in dilewati:
        a = re.sub(r"\s*\(.*$", "", str(alasan)).strip()
        if ": " in a and " " not in a.split(": ", 1)[0]:          # "data.unity3d: gagal disimpan" -> "gagal disimpan"
            a = a.split(": ", 1)[1]
        hit[a or str(alasan)[:60]] += 1
    return hit.most_common(maks)


def sinkron_dari_status(pr):
    """Kamus global mengikuti bagian yang sedang aktif di game (setelah Pulihkan / batal inject)."""
    if not (SET.get("pakai_kamus", True) and SET.get("kamus_global", True)) or not ada_teks(pr):
        return
    pola = pola_engine(pr)
    sinkron_global(pr, entri_aktif_aman(pr, muat_teks(pr), pola), pola, tampil=False)


def sudah_terpasang(pr):
    """Apakah terjemahan benar-benar sedang terpasang di game: ada file game yang berbeda dari cadangan asli,
    atau file buatan program masih ada. (Riwayat titik pulih saja tidak cukup: tetap ada setelah Pulihkan.)"""
    if any(os.path.isfile(x) for x in pr.daftar_dibuat()):
        return True
    return bool(file_berubah(pr))


def _sama_isi(a, b, batas=32 * 1048576):
    """Bandingkan isi byte (file besar: cukup ukuran + waktu, sama seperti saat inject)."""
    try:
        sa, sb = os.path.getsize(a), os.path.getsize(b)
    except OSError:
        return False
    if sa != sb:
        return False
    if sa > batas:
        return _sama_file(a, b)
    with open(a, "rb") as fa, open(b, "rb") as fb:
        while True:
            x, y = fa.read(1048576), fb.read(1048576)
            if x != y:
                return False
            if not x:
                return True


def verifikasi_asli(pr):
    """Cek ulang setelah Pulihkan semua: -> {"dicek", "beda": [rel], "hilang": [rel], "buatan": [rel]}"""
    beda, hilang, dicek = [], [], 0
    for src, dst, rel in _pasangan_asli(pr):
        if rel.lower().endswith(EKS_ARSIP) and not os.path.exists(dst):
            continue                                       # arsip RGSS yang sudah dibongkar memang tidak dikembalikan
        dicek += 1
        if not os.path.exists(dst):
            hilang.append(rel)
        elif not _sama_isi(src, dst):
            beda.append(rel)
    buatan = [os.path.relpath(x, pr.folder).replace(os.sep, "/") for x in pr.daftar_dibuat() if os.path.isfile(x)]
    return {"dicek": dicek, "beda": beda, "hilang": hilang, "buatan": buatan}


def lapor_pulih(pr, judul):
    """Laporan jelas sesudah Pulihkan: hasil cek berkas + langkah progress yang kini berlaku."""
    v = verifikasi_asli(pr)
    masalah = v["beda"] + v["hilang"] + v["buatan"]
    print(f"\n--- HASIL PULIHKAN: {judul} ---")
    if not masalah:
        print(f"✓ Terverifikasi: {v['dicek']} file game sama persis dengan cadangan asli, tidak ada file buatan tersisa.")
        print("  Langkah 'Masukkan ke game' kembali ke Belum. Teks & terjemahan tetap tersimpan; Inject lagi kapan saja.")
        if dari_apk(pr):
            print("  APK hasil sebelumnya di tab Hasil tidak dihapus; buat APK lagi setelah Inject ulang.")
    else:
        print(f"✗ Belum sepenuhnya asli: {len(v['beda'])} file masih berbeda, {len(v['hilang'])} hilang, "
              f"{len(v['buatan'])} file buatan masih ada.")
        for r in masalah[:8]:
            print(f"   - {r}")
        print("  Coba Pulihkan > Kembalikan SEMUA ke asli sekali lagi; bila tetap, file itu mungkin sedang dipakai/terkunci.")
    return v


def aksi_pulihkan(pr):
    n = pr.pulihkan_semua()
    st = baca_status_inject(pr)
    st["aktif"] = []
    tulis_status_inject(pr, st)
    sinkron_dari_status(pr)
    if n == 0 and not os.path.isdir(pr.asli):
        print("Tidak ada yang perlu dipulihkan (game belum diubah).")
        return
    print(f"{n} file dikembalikan/dihapus ke kondisi asli.")
    lapor_pulih(pr, "semua ke asli")


def aksi_status(pr):
    data = muat_entries(pr)
    print(f"\nGame   : {pr.nama}\nEngine : {pr.engine} {pr.varian}\nIsi    : {pr.root}")
    if pr.kemasan:
        print(f"Kemasan: {os.path.basename(pr.kemasan[0])} ({pr.kemasan[1]})")
    print(f"Cadangan asli: {'ada' if os.path.isdir(pr.asli) else 'belum'} ({pr.asli})")
    if os.path.isdir(pr.asli):
        sama = beda = hilang = 0
        for r, _, fs in os.walk(pr.asli):
            for f in fs:
                src = os.path.join(r, f)
                rel = os.path.relpath(src, pr.asli)
                if rel.split(os.sep)[0] == "_paket":
                    continue
                dst = os.path.join(pr.folder, rel)
                if not os.path.exists(dst):
                    hilang += 1
                elif os.path.getsize(src) == os.path.getsize(dst) and _baca(src, "rb") == _baca(dst, "rb"):
                    sama += 1
                else:
                    beda += 1
        print(f"  Dibanding game sekarang: {beda} file berbeda (sudah ter-Inject), {sama} sama dengan asli, {hilang} hilang")
    if getattr(pr, "bayangan", None):
        print(f"Kemasan berdampingan: {os.path.basename(pr.bayangan[0])} (ikut dibungkus ulang saat Inject)")
    if not data:
        print("Hasil ekstrak: belum ada")
        return
    es = data["entries"]
    ada = sum(1 for e in es if e["translation"].strip())
    sama = sum(1 for e in es if e["translation"].strip() and e["translation"] == e["original"])
    print(f"Entri  : {len(es)} | terisi {ada} ({sama} disalin apa adanya) | kosong {len(es) - ada}")
    per = Counter(e.get("kind", "?") for e in es if not e["translation"].strip())
    if per:
        print("  kosong per jenis: " + ", ".join(f"{k}={v}" for k, v in per.most_common()))
    ist = baca_istilah(pr)
    mutu = ringkas_mutu(es, ist, pola_engine(pr), pr.engine in MESIN_SJIS)
    if mutu:
        per = Counter(k.split(":")[0] for v in mutu.values() for k in v)
        print(f"Peringatan mutu: {len(mutu)} entri (" + ", ".join(f"{k}={v}" for k, v in per.most_common()) + ")")
    if os.path.exists(pr.file_periksa):
        print(f"Perlu dicek: {pr.file_periksa}")


def aksi_reset(pr):
    data = muat_entries(pr)
    if not data:
        print("Hasil ekstrak belum ada.")
        return
    print("1. Kosongkan SEMUA terjemahan\n2. Kosongkan hanya yang bermasalah (kode berbeda)\n3. Kosongkan yang kena peringatan mutu (agar diterjemahkan ulang)\n0. Batal")
    p = tanya("Pilih", "0")
    pola = pola_engine(pr)
    n = 0
    ist = baca_istilah(pr)
    for e in data["entries"]:
        if p == "3" and e["translation"].strip() and cek_mutu(e, ist, pola, pr.engine in MESIN_SJIS):
            e["translation"] = ""
            n += 1
            continue
        if p == "1" or (p == "2" and e["translation"].strip() and e["translation"] != e["original"]
                        and not tag_sama(e["original"], e["translation"], pola)):
            if e["translation"]:
                e["translation"] = ""
                n += 1
    if p in ("1", "2", "3"):
        simpan_teks(pr, data)
        print(f"{n} terjemahan dikosongkan.")


