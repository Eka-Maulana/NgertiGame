# ---------------------------------------------------------------------------
# UNITY: susunan field MonoBehaviour/ScriptableObject tanpa typetree.
# Build Player tidak menyimpan nama field. Susunannya bisa disusun ulang dari kelas skrip game:
#   - Mono   : metadata .NET di Managed/*.dll                         (JenisMono)
#   - IL2CPP : global-metadata.dat + libil2cpp.so / GameAssembly.dll  (JenisIl2cpp)
# Aturan serialisasi Unity sama untuk keduanya (class TataLetak). Hasilnya hanya dipakai bila pembacaan objek berakhir
# TEPAT di ujung datanya, jadi tebakan yang salah tidak pernah dipakai; bila gagal dipakai pindai biner biasa.
# File yang dienkripsi tidak dibuka: susunannya dianggap tidak ada.
# ---------------------------------------------------------------------------
import mmap

# Bentuk tipe: ("prim", kode) ("str",) ("larik", T) ("kelas", ref, (T, ...)) ("luar", ns, nama, (T, ...)) ("var", n) ("lain",)
_PRIM_UKURAN = {0x02: 1, 0x03: 2, 0x04: 1, 0x05: 1, 0x06: 2, 0x07: 2, 0x08: 4, 0x09: 4, 0x0A: 8, 0x0B: 8, 0x0C: 4, 0x0D: 8}
_NILAI_UNITY = {"Vector2": 8, "Vector3": 12, "Vector4": 16, "Quaternion": 16, "Color": 16, "Color32": 4, "Rect": 16, "RectInt": 16, "Bounds": 24,
                "BoundsInt": 24, "Vector2Int": 8, "Vector3Int": 12, "LayerMask": 4, "Matrix4x4": 64, "Hash128": 16, "RectOffset": 16}
_PANGKAL_UNITY = {("UnityEngine", "MonoBehaviour"), ("UnityEngine", "ScriptableObject"), ("UnityEngine", "Behaviour"), ("UnityEngine", "Component"),
                  ("UnityEngine", "Object"), ("System", "Object"), ("System", "ValueType")}
KelasTL = __import__("collections").namedtuple("KelasTL", "ns nama flags induk nilai enum field")   # field: [(nama, flags, T, atribut)]


class TataLetak:
    """jenis: penyedia tipe dengan cari(assembly, ns, kelas) -> ref dan kelas(ref) -> KelasTL."""

    def __init__(self, jenis, versi=(2022, 3)):
        self.j, self.versi = jenis, tuple(versi[:2])
        self._cache, self._obj, self._bawaan = {}, {}, {}

    # ---- aturan serialisasi
    def _rantai(self, T):
        out, n = [], 0
        while T and n < 20:
            if T[0] == "luar":
                out.append((T[1], T[2]))
                break
            if T[0] != "kelas":
                break
            k = self.j.kelas(T[1])
            out.append((k.ns, k.nama))
            T, n = k.induk, n + 1
        return out

    @staticmethod
    def _isi_var(T, args):
        if not args:
            return T
        if T[0] == "var":
            return args[T[1]] if T[1] < len(args) else ("lain",)
        if T[0] == "larik":
            return ("larik", TataLetak._isi_var(T[1], args))
        if T[0] in ("kelas", "luar") and T[-1]:
            return T[:-1] + (tuple(TataLetak._isi_var(x, args) for x in T[-1]),)
        return T

    def _field(self, T, v, akar=False):
        """T = ("kelas", ref, args) -> [(nama, node)] termasuk milik kelas induknya."""
        k, args = self.j.kelas(T[1]), T[2]
        out = []
        if k.induk:
            I = self._isi_var(k.induk, args)
            nm = (I[1], I[2]) if I[0] == "luar" else None
            if I[0] == "kelas":
                ki = self.j.kelas(I[1])
                nm = (ki.ns, ki.nama)
            if nm not in _PANGKAL_UNITY:
                if I[0] != "kelas":
                    if nm and (nm[0] == "System" or nm[0].startswith("System.")):
                        pass
                    else:
                        raise TidakDidukung(f"kelas induk {nm} tidak ada")
                elif akar or ki.flags & 0x2000 or not v["induk_wajib"]:
                    out += self._field(I, v, akar)
        for nama, flags, F, atr in k.field():
            if flags & (0x10 | 0x20 | 0x40 | 0x80):               # static, readonly, const, NonSerialized
                continue
            ref = "SerializeReference" in atr
            if flags & 7 != 6 and not ref and "SerializeField" not in atr:
                continue
            F = self._isi_var(F, args)
            if ref:
                n = ("ref",)
                if F[0] == "larik" or (F[0] == "luar" and F[1:3] == ("System.Collections.Generic", "List`1")):
                    n = ("a", n)
            else:
                n = self._node(F, v)
            if n is not None:
                out.append((nama, n))
        return out

    def _node(self, T, v, dalam=False):
        """-> node, atau None bila Unity tidak menyimpan field berjenis ini."""
        t = T[0]
        if t == "prim":
            u = _PRIM_UKURAN.get(T[1])
            return ("p", u, u < 4) if u else None
        if t == "str":
            return ("s",)
        if t == "larik" or (t == "luar" and T[1:3] == ("System.Collections.Generic", "List`1")):
            if dalam:
                return None
            el = self._node(T[1] if t == "larik" else T[3][0], v, True)
            return ("a", el) if el is not None else None
        if t == "luar":
            ns, nm = T[1], T[2]
            if ns == "UnityEngine" and nm in _NILAI_UNITY:
                return ("f", _NILAI_UNITY[nm])
            if ns == "System" or ns.startswith(("System.", "Microsoft.")):
                return None
            raise TidakDidukung(f"tipe {ns}.{nm} tidak ada di file game")
        if t != "kelas":
            return None
        k = self.j.kelas(T[1])
        if k.ns == "UnityEngine":
            if k.nama in _NILAI_UNITY:
                return ("f", _NILAI_UNITY[k.nama])
            if k.nama in ("AnimationCurve", "Gradient"):
                return self._dari_tpk(k.nama)
            if k.nama in ("GUIStyle", "ExposedReference`1", "LazyLoadReference`1"):
                raise TidakDidukung(k.nama)
        if k.ns == "System.Collections.Generic" and k.nama == "List`1":
            return self._node(("luar", k.ns, k.nama, T[2]), v, dalam)
        if k.enum:
            for _, fl, F, _ in k.field():
                if not fl & 0x10 and F[0] == "prim":
                    u = _PRIM_UKURAN.get(F[1], 4)
                    return ("p", u, u < 4)
            return ("p", 4, False)
        r = self._rantai(T)
        if ("UnityEngine", "Object") in r or r[-1][0] == "UnityEngine" and r[-1][1] in ("MonoBehaviour", "ScriptableObject", "Component", "Behaviour"):
            return ("r",)
        if k.ns == "System" or k.ns.startswith("System.") or ("System", "MulticastDelegate") in r or ("System", "Delegate") in r:
            return None
        if not k.flags & 0x2000 and not (k.nilai and k.ns.startswith("UnityEngine") and v["struct_unity"]):
            return None                                           # tanpa [Serializable]
        if k.flags & 0x20 or (k.flags & 0x80 and not k.nilai):    # interface / abstract
            return None
        if T[2] and not v["generik"]:                             # kelas generik baru ikut disimpan sejak Unity 2020.1
            return None
        kunci = (T, tuple(v.items()))
        if kunci not in self._obj:
            self._obj[kunci] = isi = []                           # diisi sesudahnya: tipe yang menunjuk dirinya sendiri aman
            isi += self._field(T, v)
        return ("o", self._obj[kunci])

    def _dari_tpk(self, nama):
        if nama not in self._bawaan:
            from UnityPy.helpers.Tpk import get_typetree_node
            from UnityPy.helpers.UnityVersion import UnityVersion
            n = get_typetree_node(198, UnityVersion.from_list(*self.versi))
            self._bawaan[nama] = _node_dari_tree(next(x for x in n.traverse() if x.m_Type == nama))
        return self._bawaan[nama]

    # ---- pemakaian
    def _varian(self):
        g = self.versi >= (2020, 1)
        out = [dict(generik=g, induk_wajib=True, struct_unity=False)]
        for k in ("struct_unity", "induk_wajib", "generik"):
            out.append(dict(out[0], **{k: not out[0][k]}))
        return out

    def letak(self, assembly, ns, kelas, i=0):
        """Daftar field kelas skrip menurut varian aturan ke-i. TidakDidukung bila tidak bisa."""
        k = (assembly, ns, kelas, i)
        if k not in self._cache:
            try:
                ref = self.j.cari(assembly, ns, kelas)
                if ref is None:
                    raise TidakDidukung(f"kelas {ns}.{kelas} tidak ada")
                self._cache[k] = self._field(("kelas", ref, ()), self._varian()[i], True)
            except TidakDidukung as ex:
                self._cache[k] = ex
            except (struct.error, IndexError, KeyError, ValueError, RecursionError) as ex:
                self._cache[k] = TidakDidukung(f"{ex.__class__.__name__}: {ex}")
        if isinstance(self._cache[k], Exception):
            raise self._cache[k]
        return self._cache[k]

    def baca(self, raw, assembly, ns, kelas, mulai=28, fmt=22):
        """-> (string, byte_array) seperti mb_baca_bernama."""
        kc = (assembly, ns, kelas)
        urut = list(range(4))
        ingat = self._cache.get(("varian",) + kc)
        if ingat:
            urut.remove(ingat)
            urut.insert(0, ingat)
        galat = TidakDidukung("tidak cocok")
        lihat = []
        for i in urut:
            try:
                L = self.letak(assembly, ns, kelas, i)
                if any(L is x or repr_letak(L) == repr_letak(x) for x in lihat):
                    continue
                lihat.append(L)
                out = mb_baca_bernama(raw, L, mulai, self, i, fmt)
                self._cache[("varian",) + kc] = i
                return out
            except TidakDidukung as ex:
                galat = ex
        raise galat


def repr_letak(L, dalam=0):
    if dalam > 6:
        return "..."
    return tuple((n, _repr_node(x, dalam)) for n, x in L)


def _repr_node(x, dalam):
    return ("o", repr_letak(x[1], dalam + 1)) if x[0] == "o" else ("a", _repr_node(x[1], dalam)) if x[0] == "a" else x


def _node_dari_tree(n):
    """Node typetree (UnityPy) -> node tata letak."""
    if n.m_Children and n.m_Children[0].m_Type == "Array":
        return ("a", _node_dari_tree(n.m_Children[0].m_Children[1]))
    if n.m_Children:
        return ("o", [(c.m_Name, _node_dari_tree(c)) for c in n.m_Children])
    u = max(1, n.m_ByteSize) if n.m_ByteSize and n.m_ByteSize > 0 else \
        {"UInt8": 1, "SInt8": 1, "bool": 1, "UInt16": 2, "SInt16": 2, "SInt64": 8, "UInt64": 8, "double": 8}.get(n.m_Type, 4)
    return ("p", u, bool((n.m_MetaFlag or 0) & 0x4000))


# ============================================================ Mono
class JenisMono:
    """Tipe dari Managed/*.dll (memakai pembaca metadata DotNetMeta)."""

    def __init__(self, folder):
        self.meta, self.indeks, self._k, self._sarang = {}, {}, {}, {}
        for f in sorted(os.listdir(folder)):
            low = f.lower()
            if not low.endswith(".dll") or low.startswith(("system", "mscorlib", "mono.", "netstandard", "microsoft.")):
                continue
            try:
                with open(os.path.join(folder, f), "rb") as fh:
                    m = DotNetMeta(fh.read(), f)
            except (OSError, ValueError, struct.error, IndexError):
                continue
            self.meta[low[:-4]] = m
            luar = dict(m.tabel.get(0x29, []))
            self._sarang[low[:-4]] = luar
            for ti in range(1, len(m.tabel.get(2, [])) + 1):
                self.indeks.setdefault(self._nama(m, ti, luar), []).append((low[:-4], ti))

    @staticmethod
    def _nama(m, ti, luar, n=0):
        r = m.tabel[2][ti - 1]
        ns, nm = m.s(r[2]), m.s(r[1])
        if ti in luar and n < 8:
            lns, lnm = JenisMono._nama(m, luar[ti], luar, n + 1)
            return lns, f"{lnm}/{nm}"
        return ns, nm

    def cari(self, assembly, ns, kelas):
        a = (assembly or "").lower()
        a = a[:-4] if a.endswith(".dll") else a
        k = self.indeks.get((ns or "", kelas)) or self.indeks.get((ns or "", kelas.replace("+", "/"))) or []
        return next((x for x in k if x[0] == a), k[0] if k else None)

    def _nama_ref(self, m, i, n=0):
        """TypeRef -> (ns, nama) dengan kelas bersarang."""
        r = m.baris(1, i)
        t, j = DotNetMeta.kode("ResolutionScope", r[0])
        if t == 1 and n < 8:
            ns, nm = self._nama_ref(m, j, n + 1)
            return ns, f"{nm}/{m.s(r[1])}"
        return m.s(r[2]), m.s(r[1])

    def _dari_kode(self, a, m, kode, args=()):
        t, i = DotNetMeta.kode("TypeDefOrRef", kode)
        if t == 2:
            return ("kelas", (a, i), args)
        if t == 1:
            nm = self._nama_ref(m, i)
            ref = self.cari("", *nm)
            return ("kelas", ref, args) if ref and not nm[0].startswith("System") else ("luar",) + nm + (args,)
        return self._sig(a, m, m.blob(m.baris(0x1B, i)[0]), 0)[0]

    def _sig(self, a, m, b, p):
        while b[p] in (0x1F, 0x20):
            _, p = _blob_int(b, p + 1)
        e = b[p]
        p += 1
        if e in _PRIM_UKURAN:
            return ("prim", e), p
        if e == 0x0E:
            return ("str",), p
        if e == 0x1D:
            T, p = self._sig(a, m, b, p)
            return ("larik", T), p
        if e in (0x11, 0x12):
            k, p = _blob_int(b, p)
            return self._dari_kode(a, m, k), p
        if e == 0x13:
            n, p = _blob_int(b, p)
            return ("var", n), p
        if e == 0x15:
            k, p = _blob_int(b, p + 1)
            n, p = _blob_int(b, p)
            args = []
            for _ in range(n):
                T, p = self._sig(a, m, b, p)
                args.append(T)
            return self._dari_kode(a, m, k, tuple(args)), p
        if e == 0x14:                                             # larik banyak dimensi: dilewati seluruhnya
            _, p = self._sig(a, m, b, p)
            for _ in range(1):
                _, p = _blob_int(b, p)
            for _ in range(2):
                n, p = _blob_int(b, p)
                for _ in range(n):
                    _, p = _blob_int(b, p)
            return ("lain",), p
        if e in (0x0F, 0x10):
            _, p = self._sig(a, m, b, p)
            return ("lain",), p
        if e == 0x1E:
            _, p = _blob_int(b, p)
        return ("lain",), p

    def kelas(self, ref):
        if ref not in self._k:
            a, ti = ref
            m = self.meta[a]
            r = m.tabel[2][ti - 1]
            induk = self._dari_kode(a, m, r[3]) if r[3] else None
            ns, nm = self._nama(m, ti, self._sarang[a])
            en = bool(induk) and induk[0] == "luar" and induk[1:3] == ("System", "Enum")
            nilai = en or (bool(induk) and induk[0] == "luar" and induk[1:3] == ("System", "ValueType"))

            def field(isi=[]):  # noqa: B006
                if not isi:
                    atr = m.atribut_field()
                    out = []
                    for fi in m.field_tipe(ti):
                        fl, n_, sg = m.tabel[4][fi - 1]
                        if fl & 0x50 or (fl & 0xA0 and not en):
                            continue
                        at = {x[:-9] if x.endswith("Attribute") else x for x in atr.get(fi, ())}
                        b = m.blob(sg)
                        out.append((m.s(n_), fl, self._sig(a, m, b, 1)[0] if b[:1] == b"\x06" else ("lain",), at))
                    isi.append(out)
                return isi[0]
            self._k[ref] = KelasTL(ns, nm, r[0], induk, nilai, en, field)
        return self._k[ref]


# ============================================================ IL2CPP
class _Biner:
    """ELF (.so) / PE (.dll): alamat maya -> isi file, dengan penunjuk hasil relokasi. Hanya dibaca, lewat mmap."""

    def __init__(self, path):
        self.f = open(path, "rb")
        self.d = d = mmap.mmap(self.f.fileno(), 0, access=mmap.ACCESS_READ)
        self.seg, self.rel, self.basis = [], [], 0
        if d[:4] == b"\x7fELF":
            self.b64 = d[4] == 2
            self._elf()
        elif d[:2] == b"MZ":
            self._pe()
        else:
            raise ValueError("bukan ELF/PE")
        self.w = 8 if self.b64 else 4
        self.fw = "<Q" if self.b64 else "<I"

    def tutup(self):
        self.d.close()
        self.f.close()

    def _pe(self):
        d = self.d
        pe = struct.unpack_from("<I", d, 0x3C)[0]
        n, opt = struct.unpack_from("<H", d, pe + 6)[0], struct.unpack_from("<H", d, pe + 20)[0]
        o = pe + 24
        self.b64 = struct.unpack_from("<H", d, o)[0] == 0x20B
        self.basis = struct.unpack_from("<Q", d, o + 24)[0] if self.b64 else struct.unpack_from("<I", d, o + 28)[0]
        for i in range(n):
            vs, va, rs, rp = struct.unpack_from("<IIII", d, o + opt + 40 * i + 8)
            ch = struct.unpack_from("<I", d, o + opt + 40 * i + 36)[0]
            self.seg.append((self.basis + va, rs, rp, not ch & 0x20000000))

    def _elf(self):
        d = self.d
        if self.b64:
            phoff, ent, n = struct.unpack_from("<Q", d, 32)[0], *struct.unpack_from("<HH", d, 54)
        else:
            phoff, ent, n = struct.unpack_from("<I", d, 28)[0], *struct.unpack_from("<HH", d, 42)
        dyn = None
        for i in range(n):
            q = phoff + ent * i
            if self.b64:
                t, fl, off, va, _, fs = struct.unpack_from("<IIQQQQ", d, q)
            else:
                t, off, va, _, fs, _, fl = struct.unpack_from("<IIIIIII", d, q)
            if t == 1:
                self.seg.append((va, fs, off, not fl & 1))
            elif t == 2:
                dyn = (off, fs)
        if not dyn:
            return
        tag = {}
        w = 16 if self.b64 else 8
        for q in range(dyn[0], dyn[0] + dyn[1], w):
            a, b = struct.unpack_from("<QQ" if self.b64 else "<II", d, q)
            if not a:
                break
            tag[a] = b
        if 7 in tag and 8 in tag and self.b64:                    # DT_RELA: nilai ada di tabel, urut menurut alamat
            self.rel = [self.off(tag[7]), tag[8] // 24]
            # bagian RELATIVE selalu di depan (DT_RELACOUNT) dan urut naik
            if 0x6FFFFFF9 in tag:
                self.rel[1] = tag[0x6FFFFFF9]

    def off(self, va):
        for a, n, o, _ in self.seg:
            if a <= va < a + n:
                return o + va - a
        raise ValueError(f"alamat {va:#x} di luar file")

    def sah(self, va):
        return any(a <= va < a + n for a, n, _, _ in self.seg)

    def ptr(self, va):
        """Isi penunjuk di alamat va sesudah relokasi."""
        v = struct.unpack_from(self.fw, self.d, self.off(va))[0]
        if v or not self.rel:
            return v
        a, b = 0, self.rel[1]
        while a < b:
            c = (a + b) // 2
            r = struct.unpack_from("<Q", self.d, self.rel[0] + 24 * c)[0]
            if r < va:
                a = c + 1
            else:
                b = c
        if a < self.rel[1]:
            r, _, ad = struct.unpack_from("<QQq", self.d, self.rel[0] + 24 * a)
            if r == va:
                return ad
        return 0

    def kata(self, va):
        return struct.unpack_from(self.fw, self.d, self.off(va))[0]

    def cari_kata(self, nilai):
        """Alamat maya semua kata sejajar yang bernilai `nilai` di segmen data."""
        pola = struct.pack(self.fw, nilai)
        for a, n, o, data in self.seg:
            if not data:
                continue
            p = self.d.find(pola, o, o + n)
            while p >= 0:
                if (p - o + a) % self.w == 0:
                    yield a + p - o
                p = self.d.find(pola, p + 1, o + n)


def _lebar(n):
    return 1 if n <= 0xFF else 2 if n <= 0xFFFF else 4


class JenisIl2cpp:
    """Tipe dari global-metadata.dat (21..108; 21-23 = Unity 5.3-5.6) + tabel tipe di libil2cpp.so / GameAssembly.dll."""

    def __init__(self, meta, path_biner, unity=(2022, 3, 0)):
        self.m = m = bytes(meta)
        if m[:4] != b"\xaf\x1b\xb1\xfa":
            raise ValueError("bukan global-metadata.dat")
        self.v = v = struct.unpack_from("<i", m, 4)[0]
        if not 21 <= v <= 108:
            raise ValueError(f"metadata IL2CPP versi {v} belum dikenal")
        self.uv = tuple(unity[:3])
        self._k = {}
        for sub in self._sub_versi():
            try:
                self._kepala(sub)
                self._uji_kepala()
                break
            except (ValueError, struct.error, IndexError):
                continue
        else:
            raise ValueError("susunan metadata tidak cocok")
        self.b = _Biner(path_biner)
        self._cari_registrasi()
        self._indeks()

    def _sub_versi(self):
        """v24 punya beberapa bentuk; yang cocok dengan versi Unity dicoba dulu, lalu yang lain."""
        if self.v != 24:
            return [float(self.v)]
        u = self.uv
        t = 24.5 if u >= (2019, 4, 21) else 24.4 if u >= (2019, 4, 15) else 24.2 if u >= (2019,) else 24.1 if u >= (2018, 3) else 24.0
        return [t] + [x for x in (24.5, 24.2, 24.1, 24.0) if x != t]

    def _kepala(self, sv):
        self.sv, m = sv, self.m
        nm = ["lit", "litd", "str", "event", "prop", "method", "pdef", "fdef", "fdat", "fmars", "param", "field", "gpar", "gcon", "gcont", "sarang",
              "iface", "vt", "ioff", "tipe"]
        if sv >= 104:
            nm.append("inline")
        if sv <= 24.15:
            nm.append("rgctx")
        nm += ["image", "asm"]
        if sv < 27:
            nm += ["mul", "mup"]
        nm += ["fref", "rasm", "atr", "atrt"]
        self.sek, p = {}, 8
        for x in nm:
            if self.v >= 38:
                o, n, c = struct.unpack_from("<iii", m, p)
                p += 12
            else:
                o, n = struct.unpack_from("<ii", m, p)
                c = None
                p += 8
            if o < 0 or n < 0 or o + n > len(m):
                raise ValueError("bagian di luar file")
            self.sek[x] = (o, n, c)
        v = self.v
        L = {k: 4 for k in ("tipe", "gcont", "T", "param", "iface", "event", "prop", "sarang", "method", "gpar", "field")}
        if v >= 38:
            c = {k: s[2] for k, s in self.sek.items()}
            L["tipe"], L["gcont"] = _lebar(c["tipe"]), _lebar(c["gcont"])
            L["T"] = self.sek["ioff"][1] // max(1, c["ioff"]) - 4 if c["ioff"] else 4
            if v >= 39:
                L["param"] = _lebar(c["param"])
            if v >= 104:
                L.update(iface=_lebar(c["ioff"]), event=_lebar(c["event"]), prop=_lebar(c["prop"]), sarang=_lebar(c["sarang"]))
            if v >= 105:
                L["method"] = _lebar(c["method"])
            if v >= 106:
                L["gpar"], L["field"] = _lebar(c["gpar"]), _lebar(c["field"])
        self.L = L
        F = {1: "B", 2: "H", 4: "i"}
        T = F[L["T"]]
        s = "<ii" + ("i" if sv <= 24 else "") + T + ("i" if sv < 27 else "") + T + T + ("i" if v < 35 else "") + ("ii" if sv <= 24.15 else "")
        self._i_induk = 2 + (sv <= 24) + 1 + (sv < 27) + 1
        self._i_luar = self._i_induk - 1
        self._i_flag = len(s) - 1 + 1
        s += F[L["gcont"]] + ("4i" if sv < 23 else "") + "I"
        if sv < 23:                                        # pembungkus delegasi, marshal, ccw, guid
            self._i_flag += 4
        self._i_field = self._i_flag + 1
        s += F[L["field"]] + F[L["method"]] + F[L["event"]] + F[L["prop"]] + F[L["sarang"]] + F[L["iface"]] + "i" + F[L["iface"]] + "8HII"
        self.fT = struct.Struct(s)
        self.n_tipe = self.sek["tipe"][1] // self.fT.size
        self.fF = struct.Struct("<i" + T + ("i" if sv <= 24 else "") + "I")
        self.fM = struct.Struct("<i" + F[L["tipe"]])
        # Il2CppMethodDefinition: hanya ukuran barisnya yang dibutuhkan (nama + tipe pemilik)
        self.uM = 4 + L["tipe"] + L["T"] + (4 if sv >= 31 else 0) + L["param"] + (4 if sv <= 24 else 0) + L["gcont"] + (20 if sv <= 24.15 else 0) + 4 + 8
        self.fI = struct.Struct("<ii" + F[L["tipe"]] + "I" + (F[L["tipe"]] + "I" if sv >= 24 else "") + F[L["method"]] + "I" + ("iI" if sv >= 24.1 else "") +
                                (("iiI" + F[L["tipe"]] + "I") if v >= 108 else ""))

    def _uji_kepala(self):
        if self.sek["tipe"][1] % self.fT.size or self.sek["field"][1] % self.fF.size or self.sek["image"][1] % self.fI.size or not self.n_tipe:
            raise ValueError("ukuran baris tidak pas")
        if self.sek["method"][1] % self.uM:
            raise ValueError("ukuran method tidak pas")
        n = sum(self.fI.unpack_from(self.m, self.sek["image"][0] + self.fI.size * i)[3] for i in range(self.sek["image"][1] // self.fI.size))
        if n != self.n_tipe or not self.s(self.fI.unpack_from(self.m, self.sek["image"][0])[0]).lower().endswith(".dll"):
            raise ValueError("daftar image tidak cocok")

    def s(self, i):
        o = self.sek["str"][0] + i
        return self.m[o:self.m.index(b"\0", o)].decode("utf-8", "replace")

    def _td(self, i):
        return self.fT.unpack_from(self.m, self.sek["tipe"][0] + self.fT.size * i)

    def _cari_registrasi(self):
        b, w, n = self.b, self.b.w, self.n_tipe
        for va in b.cari_kata(n):
            try:
                if b.kata(va - 2 * w) != n and self.v > 21 or not b.sah(b.ptr(va - w)) or not b.sah(b.ptr(va + w)):
                    continue
                a = va - 2 * w - (2 if self.v >= 108 else 4) * w      # numTypes, types
                nt, pt = b.kata(a), b.ptr(a + w)
                if not n // 2 < nt < 0x400000 or not b.sah(pt) or not b.sah(b.ptr(pt)):
                    continue
                self.n_T, self.p_T = nt, pt
                # num_mods 5 bit sejak 2021.1 (bit valuetype pindah); jenis selalu di bit 16..23
                return
            except (ValueError, struct.error):
                continue
        raise ValueError("tabel tipe IL2CPP tidak ditemukan di biner (dilindungi atau versi baru)")

    def _indeks(self):
        self.indeks, self.gambar = {}, []
        o = self.sek["image"][0]
        for i in range(self.sek["image"][1] // self.fI.size):
            r = self.fI.unpack_from(self.m, o + self.fI.size * i)
            nm = self.s(r[0]).lower()
            self.gambar.append((r[2], r[3], nm[:-4] if nm.endswith(".dll") else nm, r[8] if self.sv >= 24.1 else 0, r[9] if self.sv >= 24.1 else 0))
        self.gambar.sort()
        for i in range(self.n_tipe):
            r = self._td(i)
            self.indeks.setdefault(r[0], []).append(i)            # menurut indeks nama; dibaca saat dicari
        self._nama_i = None

    def _asm(self, ti):
        k = bisect.bisect_right(self.gambar, (ti, 1 << 40)) - 1
        return self.gambar[k]

    def _T_dari_ptr(self, p, n=0):
        """Il2CppType di alamat p -> (T, atribut_field)."""
        b = self.b
        o = b.off(p)
        bit = struct.unpack_from("<I", b.d, o + b.w)[0]
        e = bit >> 16 & 0xFF
        if n > 12:
            return ("lain",), bit & 0xFFFF
        if e in _PRIM_UKURAN:
            T = ("prim", e)
        elif e == 0x0E:
            T = ("str",)
        elif e in (0x11, 0x12):
            T = ("kelas", b.kata(p), ())
        elif e == 0x1C:
            T = ("luar", "System", "Object", ())
        elif e == 0x1D:
            T = ("larik", self._T_dari_ptr(b.ptr(p), n + 1)[0])
        elif e == 0x13:
            gp = b.kata(p)
            f = struct.Struct("<" + {1: "B", 2: "H", 4: "i"}[self.L["gcont"]] + "ihhHH")
            T = ("var", f.unpack_from(self.m, self.sek["gpar"][0] + f.size * gp)[4])
        elif e == 0x15:
            g = b.ptr(p)
            if self.v < 27:
                td = b.kata(g)
            else:
                td = b.kata(b.ptr(g))
            inst = b.ptr(g + b.w)
            args = ()
            if inst:
                k, pp = b.kata(inst) & 0xFFFFFFFF, b.ptr(inst + b.w)
                args = tuple(self._T_dari_ptr(b.ptr(pp + b.w * i), n + 1)[0] for i in range(min(k, 16)))
            T = ("kelas", td, args)
        else:
            T = ("lain",)
        if T[0] == "kelas":
            ns, nm = self._nama(T[1])
            if ns == "System" or ns.startswith("System."):
                T = ("luar", ns, nm, T[2])
        return T, bit & 0xFFFF

    def _T(self, i):
        if not 0 <= i < self.n_T or (self.L["T"] < 4 and i == (1 << 8 * self.L["T"]) - 1):
            return None, 0
        return self._T_dari_ptr(self.b.ptr(self.p_T + self.b.w * i))

    def _nama(self, ti, n=0):
        r = self._td(ti)
        ns, nm = self.s(r[1]), self.s(r[0])
        lu = r[self._i_luar]
        if n < 8 and lu >= 0 and not (self.L["T"] < 4 and lu == (1 << 8 * self.L["T"]) - 1):
            p = self.b.ptr(self.p_T + self.b.w * lu)
            if struct.unpack_from("<I", self.b.d, self.b.off(p) + self.b.w)[0] >> 16 & 0xFF in (0x11, 0x12):
                lns, lnm = self._nama(self.b.kata(p), n + 1)
                return lns, f"{lnm}/{nm}"
        return ns, nm

    def cari(self, assembly, ns, kelas):
        if self._nama_i is None:
            self._nama_i = {}
            for i in self.indeks:
                self._nama_i.setdefault(self.s(i), []).extend(self.indeks[i])
        a = (assembly or "").lower()
        a = a[:-4] if a.endswith(".dll") else a
        kelas = kelas.replace("+", "/")
        cocok = [i for i in self._nama_i.get(kelas.split("/")[-1], ()) if self._nama(i) == (ns or "", kelas)]
        return next((i for i in cocok if self._asm(i)[2] == a), cocok[0] if cocok else None)

    # ---- atribut field (SerializeField, SerializeReference)
    def _atribut(self, ti, token):
        g = self._asm(ti)
        o, n = g[3], g[4]
        if not n:
            return ()
        ao = self.sek["atrt" if self.sv >= 29 else "atr"][0]
        u = 8 if self.sv >= 29 else 12
        a, b = o, o + n
        while a < b:
            c = (a + b) // 2
            if struct.unpack_from("<I", self.m, ao + u * c)[0] < token:
                a = c + 1
            else:
                b = c
        if a >= o + n or struct.unpack_from("<I", self.m, ao + u * a)[0] != token:
            return ()
        out = []
        if self.sv >= 29:
            q = struct.unpack_from("<I", self.m, ao + u * a + 4)[0] + self.sek["atr"][0]
            k, q = _blob_int(self.m, q)
            for i in range(min(k, 64)):
                mi = struct.unpack_from("<I", self.m, q + 4 * i)[0]
                if self.v >= 104:
                    if mi >> 29 != 3:
                        continue
                    mi = (mi & 0x1FFFFFFE) >> 1
                if 0 <= mi * self.uM < self.sek["method"][1]:
                    t = self.fM.unpack_from(self.m, self.sek["method"][0] + self.uM * mi)[1]
                    out.append(self.s(self._td(t)[0]))
        else:
            st, k = struct.unpack_from("<ii", self.m, ao + u * a + 4)
            for i in range(min(k, 64)):
                T, _ = self._T(struct.unpack_from("<i", self.m, self.sek["atrt"][0] + 4 * (st + i))[0])
                if T and T[0] in ("kelas", "luar"):
                    out.append(T[2] if T[0] == "luar" else self.s(self._td(T[1])[0]))
        return out

    def _atribut_24(self, idx):
        out = []
        if idx >= 0:
            st, k = struct.unpack_from("<ii", self.m, self.sek["atr"][0] + 8 * idx)
            for i in range(min(k, 64)):
                T, _ = self._T(struct.unpack_from("<i", self.m, self.sek["atrt"][0] + 4 * (st + i))[0])
                if T and T[0] == "kelas":
                    out.append(self.s(self._td(T[1])[0]))
        return out

    def kelas(self, ti):
        if ti not in self._k:
            r = self._td(ti)
            ns, nm = self._nama(ti)
            induk, _ = self._T(r[self._i_induk])
            bit = r[-2]
            en, nilai = bool(bit & 2), bool(bit & 1)
            f0, nf = r[self._i_field], r[self._i_field + 10]

            def field(isi=[]):  # noqa: B006
                if not isi:
                    out = []
                    for i in range(nf):
                        x = self.fF.unpack_from(self.m, self.sek["field"][0] + self.fF.size * (f0 + i))
                        T, fl = self._T(x[1])
                        if fl & 0x50 or (fl & 0xA0 and not en):
                            continue
                        at = ()
                        if fl & 7 != 6 or T[0] in ("kelas", "larik", "luar"):
                            at = self._atribut_24(x[2]) if self.sv <= 24 else self._atribut(ti, x[-1])
                        out.append((self.s(x[0]), fl, T, {y[:-9] if y.endswith("Attribute") else y for y in at}))
                    isi.append(out)
                return isi[0]
            self._k[ti] = KelasTL(ns, nm, r[self._i_flag], induk, nilai, en, field)
        return self._k[ti]


def il2cpp_cari_biner(pr):
    """libil2cpp.so (arm64 dulu) / GameAssembly.dll di folder game; juga di samping folder assets APK yang dibongkar."""
    akar = [pr.root] + [x for x in (os.path.dirname(pr.root.rstrip("/\\")), getattr(pr, "folder", None)) if x and os.path.isdir(x)]
    out = []
    for a in dict.fromkeys(akar):
        if a != pr.root and not (os.path.isdir(os.path.join(a, "lib")) or os.path.exists(os.path.join(a, "GameAssembly.dll"))):
            continue
        for r, ds, fs in os.walk(a if a == pr.root or os.path.exists(os.path.join(a, "GameAssembly.dll")) else os.path.join(a, "lib")):
            for f in fs:
                if f in ("libil2cpp.so", "GameAssembly.dll"):
                    out.append(os.path.join(r, f))
            if r[len(a):].count(os.sep) >= 5:
                ds[:] = []
        if out:
            break
    return sorted(set(out), key=lambda p: ("arm64" not in p, "x86" in p, p))


def tata_letak_unity(pr):
    """TataLetak untuk game ini (Mono atau IL2CPP), atau None. Alasan gagal dicatat di pr.unity_info["letak"]."""
    if not SET.get("unity_pindai_bernama", True):
        return None
    if getattr(pr, "_tata_letak", None) is not None:
        return pr._tata_letak or None
    pr._tata_letak = False
    info = getattr(pr, "unity_info", None) or {}
    versi = [int(x) for x in re.findall(r"\d+", versi_unity_game(pr) or "2022.3.0")[:3]]
    try:
        if info.get("backend") == "IL2CPP":
            md = il2cpp_cari_metadata(pr.root)
            if not md:
                return None
            asli = pr._dest(md)
            with open(asli if os.path.exists(asli) else md, "rb") as f:
                meta = il2cpp_buka(f.read(), md)
            galat = "biner IL2CPP (libil2cpp.so / GameAssembly.dll) tidak ada di folder game"
            for p in il2cpp_cari_biner(pr)[:3]:
                try:
                    pr._tata_letak = TataLetak(JenisIl2cpp(meta, p, versi), versi)
                    break
                except (ValueError, struct.error, IndexError, OSError) as ex:
                    galat = str(ex)[:120]
            if not pr._tata_letak:
                info["letak"] = galat
        else:
            dll = mono_cari_dll(pr.root)
            if dll:
                folder = os.path.dirname(dll[0])
                asli = pr._dest(folder)
                pr._tata_letak = TataLetak(JenisMono(asli if os.path.isdir(asli) else folder), versi)
    except (ValueError, struct.error, IndexError, OSError) as ex:
        info["letak"] = str(ex)[:120]
    return pr._tata_letak or None


# ============================================================ menilai field dari isinya
_RE_KUNCI_TEKNIS_LABEL = re.compile(r"(?i)(?:anim|clip|sound|audio|sfx|bgm|voice|scene|level|prefab|trigger|state|tag|layer|shader|sprite|icon|image|"
                                    r"texture|material|key|id|guid|path|file|asset|event|method|func|class|type|param|input|axis|button|bone|node|"
                                    r"pool|effect|vfx|particle|mixer|group|channel|camera|spawn|slot|hash|address|url|version|format|suffix|prefix|debug)s?$")


def label_tombol(v):
    """Kumpulan tulisan tombol/menu: >= 4 label berbeda dan separuhnya memuat kata menu umum ("Resume Game", "Back to Camp")."""
    u = set(v)
    return len(u) >= 4 and sum(1 for x in u if any(k.lower() in KATA_UI for k in _RE_KATA_AS.findall(x))) >= 0.5 * len(u) and \
        sum(1 for x in u if " " in x) >= 0.4 * len(u) and not any(re.search(r"[_/\\\d]", x) for x in u)


_KATA_ORANG = {"speaker", "character", "chara", "char", "npc", "person", "actor", "player", "tokoh", "talker", "user", "file", "asset", "scene", "level", "map",
               "class", "object", "obj", "prefab", "bone", "tag", "layer", "state", "anim", "event", "row", "table", "sheet", "node", "param", "slot"}


def label_beragam(kunci, nilai, ada_kalimat, nama_aset=()):
    """Field berisi label pendek (nama barang, judul) tanpa kalimat: diambil bila isinya beragam, bentuknya label
    ("Copper Lantern"), nama fieldnya tidak teknis, dan fieldnya bertetangga dengan field kalimat. Nilai teknis
    ("Pickup Metal Light") berulang di banyak elemen atau sama dengan nama aset."""
    v = [x.strip() for x in nilai if x and x.strip()]
    t = token_kunci(kunci)
    if jenis_kunci(kunci) == "orang" and len(t) > 1 and t[-1] in ("name", "nama") and t[0] not in _KATA_ORANG:
        kunci = "".join(t[:-1])                              # placeName, itemName: nama tempat/barang, bukan pembicara
        t = t[:-1]
    if len(v) < 3 or not (ada_kalimat or label_tombol(v)) or jenis_kunci(kunci) in ("kode", "orang") or (t and _RE_KUNCI_TEKNIS_LABEL.match(t[-1])):
        return False
    u = set(v)
    if len(u) < 0.8 * len(v) or sum(1 for x in u if x in nama_aset) > 0.2 * len(u):
        return False
    return sum(1 for x in u if kuat_teks(x) >= 1 and (len(x) <= 40)) >= 0.9 * len(u)


_KATA_TUGAS = {"of", "the", "at", "from", "in", "with", "my", "your", "a", "an", "and", "for", "by", "to"}


def _kalimat_kecil(t):
    """"Follow the road", "Stay here tonight": >= 3 kata, hanya kata pertama kapital (label teknis biasanya Tiap Kata Kapital)."""
    k = _RE_KATA_AS.findall(_RE_KODE_TEKS.sub(" ", t))
    if len(k) >= 3 and k[0][:1].isupper() and (k[0] in ("The", "A", "An", "My", "Your") or any(x in _KATA_TUGAS for x in k[1:])):
        return True                                              # "Letters from Home": nama teknis tidak memakai kata tugas
    return len(k) >= 3 and k[0][:1].isupper() and sum(1 for x in k[1:] if x[:1].islower()) >= 0.7 * (len(k) - 1)


_RE_CATATAN_DEV = re.compile(r"\s*(?:TODO|FIXME|XXX|HACK|WIP|DEBUG)\b[:\s]")


def wadah_tampil(kunci, nilai):
    """nilai_wadah + dua bentuk yang tidak punya kalimat panjang: field berhuruf Jepang/Cina/Korea, dan pilihan pendek
    berbentuk kalimat ("Follow the road")."""
    v = [str(x) for x in nilai if str(x or "").strip()]
    if nilai_wadah(kunci, v)[0]:
        if set(token_kunci(kunci)[-1:]) & _KATA_URAIAN and len(set(v)) < 3 and not any(kuat_teks(x) == 2 for x in v):
            return False                                     # "meta_info": "Player Spawn Point A" - uraian mestinya kalimat
        return not all(_RE_CATATAN_DEV.match(x) for x in v)
    if v and jenis_kunci(kunci) == "orang" and sum(1 for x in v if kuat_teks(x) == 2 and _RE_TANDA_AS.search(x)) >= 0.6 * len(v):
        return True                                          # "papanNama" berisi "Welcome to the corner bakery!": bukan nama orang
    if not v or jenis_kunci(kunci) in ("kode", "orang"):
        return False
    u = set(v)
    if sum(1 for x in u if _RE_CJK_AS.search(x) and kuat_teks(x)) >= 0.8 * len(u):
        return True
    t = token_kunci(kunci)
    return len(u) >= 2 and len(u) >= 0.6 * len(v) and not (t and _RE_KUNCI_TEKNIS_LABEL.match(t[-1])) and \
        sum(1 for x in u if _kalimat_kecil(x) and kuat_teks(x)) >= 0.7 * len(u)


def tanda_letak(semua, i):
    """Tanda letak string ke-i di data biner tanpa nama field: jarak ke string sebelum dan sesudahnya. Field yang sama di
    larik struct selalu berjarak sama."""
    o, u, _ = semua[i]
    a = o - (semua[i - 1][0] + semua[i - 1][1]) if i else -1
    b = semua[i + 1][0] - o - u if i + 1 < len(semua) else -1
    return min(a, 400), min(b, 400)


def saring_letak_biner(entries):
    """Entri pindai biner tanpa nama field: kelompok letak yang isinya selalu sama dan tanpa kalimat ("Pickup Metal
    Light" di semua barang) adalah kode, bukan teks. -> (entries, jumlah dibuang)"""
    kel = {}
    for e in entries:
        if e.get("letak"):
            for sisi, jarak in zip("ab", e["letak"]):
                kel.setdefault((e.get("kelas") or "", sisi, jarak), []).append(e)
            if len(_RE_KATA_AS.findall(e["original"])) >= 3:     # frasa yang sama persis di banyak elemen ("Close Up Shot Left")
                kel.setdefault((e.get("kelas") or "", "=", e["original"]), []).append(e)
    buang = set()
    for es in kel.values():
        v = [e["original"] for e in es]
        if len(v) >= 4 and len(set(v)) <= 0.25 * len(v) and not any(kuat_teks(x) == 2 or _RE_CJK_AS.search(x) for x in v):
            buang |= {id(e) for e in es}
    for e in entries:
        e.pop("letak", None)
    return [e for e in entries if id(e) not in buang], len(buang)


def daun_field(kunci):
    """'Kelas:ucapan[].isi' -> 'isi'; larik string memakai nama lariknya."""
    x = re.sub(r"(?:\[[^\]]*\])+$", "", kunci.split(":", 1)[-1])
    d = x.split(".")[-1]
    m = re.match(r"^<(\w+)>k__BackingField$", d)
    return m.group(1) if m else d


def pilah_wadah_lokal(entries, calon, kecil=(), nama_aset=()):
    """Tanpa AI: tiap field yang namanya tidak dikenal dinilai dari SEMUA isinya di seluruh game (nilai_wadah: kalimat
    tampil atau kode). -> (entries, calon tersisa, {field: jumlah}). kecil: string pendek/satu kata dari field yang sama."""
    if not SET.get("unity_pilah_lokal", True):
        return entries, calon, {}
    per, per_k = kelompokkan_field(calon), kelompokkan_field(kecil)
    lama = kelompokkan_field(entries)
    terima, out = {}, list(entries)
    kalimat = set()                                              # "Kelas:induk." yang punya field kalimat

    def induk(k):
        return k.rsplit(".", 1)[0] if "." in k else k.split(":", 1)[0] + ":"
    for k, es in lama.items():
        if any(kuat_teks(e["original"]) == 2 for e in es[:50]):
            kalimat.add(induk(k))
    sisa = []
    for k in set(per) | set(per_k):
        es = per.get(k, []) + per_k.get(k, [])
        nilai = [e["original"] for e in es]
        ok = wadah_tampil(daun_field(k), nilai)
        if ok:
            terima[k] = es
            kalimat.add(induk(k))
        else:
            sisa.append((k, es, nilai))
    saudara = {}
    for k in set(lama) | set(per) | set(per_k):
        saudara.setdefault(induk(k), set()).add(daun_field(k))
    for k, es, nilai in sisa:
        if label_beragam(daun_field(k), nilai, induk(k) in kalimat, nama_aset) or \
                len(nilai) >= 2 and nama_benda(daun_field(k), saudara[induk(k)], nilai) and sum(1 for x in nilai if x in nama_aset) <= 0.2 * len(nilai):
            terima[k] = es
    n = {}
    for k, es in terima.items():
        pakai = [e for e in es if kuat_teks(e["original"]) or layak_teks_umum(e["original"], True)]
        for e in pakai:
            e["wadah_dinilai"] = 1
            e.setdefault("ai_kunci", k)
        out += pakai
        if pakai:
            n[k] = len(pakai)
    return out, [e for e in calon if (kunci_ai(e) or "") not in terima], n


# ============================================================ kelas skrip tiap objek (MonoScript, bisa di file lain)
class PetaSkrip:
    """m_Script sebuah MonoBehaviour -> (assembly, namespace, kelas). MonoScript biasanya ada di file lain
    (globalgamemanagers.assets, atau bundle *monoscripts*); file itu dicari lewat daftar rujukan luar dan dibaca sekali."""

    def __init__(self, src=None):
        self.src, self.per, self._file, self._cab = src, {}, {}, None

    @staticmethod
    def _dari_objek(o):
        try:
            t = o.read_typetree()
            return str(t.get("m_AssemblyName") or ""), str(t.get("m_Namespace") or ""), str(t.get("m_ClassName") or "")
        except MemoryError:
            raise
        except Exception:
            b = o.get_raw_data()                                  # m_Name, urutan, hash 16, kelas, namespace, assembly
            q, s = 0, []
            for i in range(4):
                n = struct.unpack_from("<I", b, q)[0]
                s.append(bytes(b[q + 4:q + 4 + n]).decode("utf-8"))
                q += 4 + n + -n % 4 + (20 if i == 0 else 0)
            return s[3], s[2], s[1]

    def _isi(self, muat):
        out = {}
        try:
            for o in unitypy().load(muat).objects:
                if o.type.name == "MonoScript":
                    out[o.path_id] = self._dari_objek(o)
        except MemoryError:
            raise
        except Exception:
            catat_galat_diam()
        return out

    def _indeks_cab(self):
        self._cab, self._lepas = {}, {}
        for rel, bag in (self.src.daftar if self.src else ()):
            p = self.src.bagian_bersih(bag)
            nm = os.path.basename(rel).lower()
            self._lepas.setdefault(nm, p)
            if len(p) != 1:
                continue
            try:
                with open(p[0], "rb") as fh:
                    if fh.read(8) != b"UnityFS\0":
                        continue
                ub = UfsBundle(p[0])
                for i in ub.node_serial():
                    self._cab.setdefault(ub.node[i][3].lower(), (p[0], i))
            except (ValueError, OSError, struct.error, IndexError):
                continue

    def _luar(self, nama):
        nama = nama.lower()
        if nama not in self._file:
            if self._cab is None:
                self._indeks_cab()
            isi = {}
            if nama in self._cab:
                p, i = self._cab[nama]
                try:
                    isi = self._isi(UfsBundle(p).baca_node(i))
                except (ValueError, OSError, struct.error):
                    catat_galat_diam()
            elif nama in self._lepas:
                isi = self._isi(_gabung(self._lepas[nama]))
            self._file[nama] = isi
        return self._file[nama]

    def cari(self, obj, fid, pid):
        if not pid:
            return None
        af = obj.assets_file
        k = (id(af), fid, pid)
        if k in self.per:
            return self.per[k]
        out = None
        try:
            if fid == 0:
                o = af.objects.get(pid)
                out = self._dari_objek(o) if o is not None else None
            elif 0 < fid <= len(af.externals):
                nm = os.path.basename(af.externals[fid - 1].path.replace("\\", "/"))
                saudara = getattr(af.parent, "files", None) or {}
                f = next((x for n, x in saudara.items() if n.lower() == nm.lower()), None) if isinstance(saudara, dict) else None
                if f is not None and hasattr(f, "objects") and pid in f.objects:
                    out = self._dari_objek(f.objects[pid])
                else:
                    out = self._luar(nm).get(pid)
        except MemoryError:
            raise
        except Exception:
            catat_galat_diam()
        self.per[k] = out
        return out


PETA_SKRIP = [PetaSkrip()]


def skrip_objek(obj, raw):
    """(assembly, namespace, kelas) skrip objek MonoBehaviour dari 28 byte pertama datanya, atau None."""
    if raw is None or len(raw) < 28:
        return None
    return PETA_SKRIP[0].cari(obj, *struct.unpack_from("<iq" if getattr(obj.reader, "endian", "<") != ">" else ">iq", raw, 16))


# ============================================================ file yang tidak terbaca: terkunci, rusak, atau format baru?
_RE_NAMA_BUNDLE = re.compile(r"(?i)\.(?:bundle|unity3d|ab|assetbundle|assets?|cf|archive|unityweb)$|(?:^|/)(?:level\d+|globalgamemanagers|maindata|data\.unity3d)$|"
                             r"(?:^|/)aa/(?:.*/)?[^/.]+$|_assets_|\.data(?:\.(?:gz|br))?$")


def unity_nilai_gagal(paths, ex=None):
    """File aset yang tidak bisa dibuka -> (jenis, alasan) untuk catat_tak_terbaca."""
    try:
        with open(paths[0], "rb") as f:
            k = f.read(4096)
        ukuran = sum(os.path.getsize(p) for p in paths)
        contoh = contoh_berkas(paths[0])
    except OSError as e:
        return "rusak", f"tidak bisa dibuka ({e.__class__.__name__})"
    if k.startswith(b"UnityFS\0"):
        try:
            ver = struct.unpack_from(">I", k, 8)[0]
            _, q = _cstr(k, 12)
            mesin, q = _cstr(k, q)
            total, c_sz, u_sz, fl = struct.unpack_from(">qIII", k, q)
        except (struct.error, ValueError, IndexError):
            return "rusak", "kepala bundle terpotong"
        v = tuple(int(x) for x in re.findall(r"\d+", mesin)[:3])
        lama = v and v[0] and (v < (2020, 3, 34) or (2021,) <= v < (2021, 3, 2) or (2022,) <= v < (2022, 1, 1))
        if fl & 0x1400 or (lama and fl & 0x200):
            return "terkunci", "bundle memakai enkripsi bawaan Unity (AssetBundle terenkripsi, butuh kunci dari pembuat game)"
        if total > ukuran:
            return "rusak", f"ukurannya {fmt_ukuran(ukuran)}, seharusnya {fmt_ukuran(total)}: salinannya tidak lengkap"
        if ver > 9 or fl & 0x3F > 5:
            return "baru", f"bundle UnityFS format {ver} (kompresi {fl & 0x3F}) belum dikenal"
        if c_sz > ukuran or u_sz > 1 << 28 or tampak_acak(contoh[256:]):
            return "terkunci", "kepala bundle utuh tetapi isinya teracak: dienkripsi pembuat game"
        return "rusak", "isi bundle tidak cocok dengan daftar isinya"
    if len(k) >= 48 and k[:4] == b"\0\0\0\0" or len(k) >= 20 and 9 <= struct.unpack_from(">I", k, 8)[0] <= 60:
        ver = struct.unpack_from(">I", k, 8)[0]
        if ver > 29:
            return "baru", f"file aset format {ver} (versi Unity baru) belum dikenal"
        total = struct.unpack_from(">q", k, 24)[0] if ver >= 22 else struct.unpack_from(">I", k, 4)[0]
        if 9 <= ver and 0 < total != ukuran and total < 1 << 40:
            return "rusak", f"ukurannya {fmt_ukuran(ukuran)}, seharusnya {fmt_ukuran(total)}: salinannya tidak lengkap"
        if 9 <= ver and tampak_acak(contoh[48:]):
            return "terkunci", "kepala file utuh tetapi isinya teracak: dienkripsi pembuat game"
        if 9 <= ver:
            return "rusak", "susunan file aset tidak terbaca" + (f" ({ex.__class__.__name__})" if ex else "")
    j, a = nilai_tak_dikenal(k, contoh)
    return {"terkunci": ("terkunci", a), "kosong": ("rusak", a), "kompres": ("kompres", a)}.get(j, ("lain", a))


def unity_cari_tak_terbaca(pr, src):
    """File yang dari nama/letaknya jelas aset Unity tetapi tidak dikenali formatnya (mis. bundle yang dienkripsi utuh)."""
    dikenal = {rel for rel, _ in src.daftar}
    for r, ds, fs in os.walk(pr.root):
        ds[:] = [x for x in ds if x not in ("Managed", "Plugins", "MonoBleedingEdge") and not x.startswith("_")]
        for f in fs:
            full = os.path.join(r, f)
            rel = os.path.relpath(full, pr.root).replace(os.sep, "/")
            if f == "global-metadata.dat":
                with open(full, "rb") as fh:
                    k = fh.read(8)
                if k[:4] != b"\xaf\x1b\xb1\xfa" and not xor_buka_uji(full, "metadata"):
                    j, a = nilai_tak_dikenal(k, contoh_berkas(full))
                    catat_tak_terbaca(pr, rel, "terkunci" if j in ("terkunci", "lain") else "rusak",
                                      "metadata IL2CPP tidak berkepala baku: dienkripsi pembuat game" if j in ("terkunci", "lain") else a,
                                      "teks yang ditulis di kode game")
                continue
            if rel in dikenal or not _RE_NAMA_BUNDLE.search(rel) or re.search(r"\.split\d+$|\.(?:resS|resource|manifest|hash|json|txt|bin)$", f, re.I):
                continue
            try:
                if os.path.getsize(full) < 64:
                    continue
                j, a = unity_nilai_gagal([full])
            except OSError:
                continue
            if j in ("terkunci", "rusak", "baru", "kompres"):
                catat_tak_terbaca(pr, rel, j, a, "semua teks di dalam bundle ini")


def xor_buka_uji(path, jenis):
    """True bila file terbaca sesudah pembuka XOR yang sudah ada (tidak dianggap terkunci)."""
    try:
        with open(path, "rb") as f:
            d = f.read()
        return xor_buka(d, path, jenis)[:4] == b"\xaf\x1b\xb1\xfa"
    except (OSError, ValueError, struct.error):
        return False
