"""Pembuat game Unreal untuk simulasi: aset cooked (UE 4.27 bernama/bertag, UE 4.27 & 5.3 tanpa nama properti) ditulis dari nol menurut
susunan paket engine, lalu dikemas dengan alat lain (repak untuk .pak, retoc untuk .utoc/.ucas). Tidak memakai pembaca/penulis NgertiGame."""
import hashlib
import json
import os
import shutil
import struct
import subprocess
import tempfile
import zlib

ALAT = os.environ.get("SIM_ALAT", "/home/claude/alat/bin")
KELAS = set()                                              # (paket, kelas) yang dipakai aset, untuk global.utoc
SIAP = os.path.exists(os.path.join(ALAT, "repak"))


class T(str):
    """Teks yang tampil ke pemain."""


class K(str):
    """String teknis: tidak boleh diambil."""


class N(str):
    """Boleh diambil, tidak dihitung."""


class Nm(str):
    """FName."""


def fs(s):
    if not s:
        return struct.pack("<i", 0)
    if s.isascii():
        return struct.pack("<i", len(s) + 1) + s.encode() + b"\0"
    b = s.encode("utf-16-le") + b"\0\0"
    return struct.pack("<i", -(len(b) // 2)) + b


def kunci_guid(s):
    return hashlib.md5(s.encode("utf-8", "surrogatepass")).hexdigest().upper()


class FT:
    """FText. kunci None = tanpa kunci (culture invariant)."""

    def __init__(self, t, ns="", kunci=0, tabel=None):
        self.t, self.ns, self.kunci, self.tabel = t, ns, kunci_guid(ns + t) if kunci == 0 else kunci, tabel

    def tulis(self, a):
        if self.tabel:
            return struct.pack("<Ib", 0, 11) + a.nm(self.tabel) + fs(self.kunci)
        if self.kunci is None:
            return struct.pack("<IbI", 2, -1, 1 if self.t else 0) + (fs(self.t) if self.t else b"")
        return struct.pack("<Ib", 8, 0) + fs(self.ns) + fs(self.kunci) + fs(self.t)


class Aset:
    """Satu paket. ver: '4.27' (properti bertag), '4.27u' / '5.3u' (tanpa nama properti)."""

    def __init__(self, nama, ver):
        self.nama, self.ver, self.u5 = nama, ver, ver.startswith("5")
        self.unv = ver.endswith("u")
        self.daftar, self.idx, self.imp, self.eks = [], {}, [], []
        self.nm("None")

    def nm(self, s):
        s = str(s)
        if s not in self.idx:
            self.idx[s] = len(self.daftar)
            self.daftar.append(s)
        return struct.pack("<ii", self.idx[s], 0)

    def impor(self, paket, kelas_paket, kelas, nama):
        """-> indeks paket (negatif)."""
        luar = 0
        if paket:
            luar = self.impor("", "/Script/CoreUObject", "Package", paket)
        r = (self.nm(kelas_paket), self.nm(kelas), luar, self.nm(nama))
        if r not in self.imp:
            self.imp.append(r)
        return -self.imp.index(r) - 1

    # ---- properti
    def nilai(self, v):
        """-> (tipe, tambahan tag, isi, bool)"""
        if isinstance(v, FT):
            return "TextProperty", b"", v.tulis(self), 0
        if isinstance(v, Nm):
            return "NameProperty", b"", self.nm(v), 0
        if isinstance(v, bool):
            return "BoolProperty", b"", b"", int(v)
        if isinstance(v, int):
            return "IntProperty", b"", struct.pack("<i", v), 0
        if isinstance(v, float):
            return "FloatProperty", b"", struct.pack("<f", v), 0
        if isinstance(v, str):
            return "StrProperty", b"", fs(v), 0
        if isinstance(v, dict):
            return "StructProperty", self.nm(v.get("$struct", "RowInner")) + bytes(16), self.props({k: x for k, x in v.items() if k != "$struct"}), 0
        if isinstance(v, list):
            isi = [self.nilai(x) for x in v]
            t = isi[0][0]
            if t == "StructProperty" and not self.unv:
                st = b"".join(x[2] for x in isi)
                dalam = self.nm(self._nama) + self.nm(t) + struct.pack("<ii", len(st), 0) + isi[0][1] + b"\0"
                return "ArrayProperty", self.nm(t), struct.pack("<i", len(v)) + dalam + st, 0
            return "ArrayProperty", self.nm(t), struct.pack("<i", len(v)) + b"".join(x[2] for x in isi), 0
        raise TypeError(type(v))

    def props(self, d):
        if self.unv:
            if not d:
                return struct.pack("<H", 0x100)
            out = struct.pack("<H", len(d) << 9 | 0x100)
            for k, v in d.items():
                self._nama = k
                t, _, isi, b = self.nilai(v)
                out += bytes([b]) if t == "BoolProperty" else isi
            return out
        out = b""
        for k, v in d.items():
            self._nama = k
            t, tb, isi, b = self.nilai(v)
            out += self.nm(k) + self.nm(t) + struct.pack("<ii", len(isi), 0) + (bytes([b]) if t == "BoolProperty" else tb) + b"\0" + isi
        return out + self.nm("None")

    def ekspor(self, nama, kelas, isi, paket="/Script/Engine", aset=True):
        KELAS.add((paket, kelas))
        c = self.impor(paket, "/Script/CoreUObject", "Class", kelas)
        t = self.impor(paket, paket, kelas, "Default__" + kelas)
        self.eks.append((c, t, self.nm(nama), isi, aset))

    # ---- kelas siap pakai
    def datatable(self, nama, baris, struct_="FBaris"):
        isi = self.props({"RowStruct": 0} if False else {}) + struct.pack("<I", 0) + struct.pack("<i", len(baris))
        for k, v in baris.items():
            isi += self.nm(k) + self.props(v)
        self.ekspor(nama, "DataTable", isi)
        return self

    def stringtable(self, nama, isi_, ns=None):
        b = self.props({}) + struct.pack("<I", 0) + fs(ns or nama) + struct.pack("<i", len(isi_)) + b"".join(fs(k) + fs(v) for k, v in isi_.items()) + struct.pack("<i", 0)
        self.ekspor(nama, "StringTable", b)
        return self

    def objek(self, nama, kelas, paket="/Script/Engine", aset=False, ekor=b"", **d):
        self.ekspor(nama, kelas, self.props(d) + struct.pack("<I", 0) + ekor, paket, aset)
        return self

    def fungsi(self, nama, teks):
        """Fungsi Blueprint: kode Kismet berisi EX_LocalVirtualFunction(Conv...) + EX_TextConst / EX_StringConst."""
        k = b""
        for t in teks:
            lit = lambda s: b"\x1f" + s.encode() + b"\0" if s.isascii() else b"\x34" + s.encode("utf-16-le") + b"\0\0"  # noqa: E731
            if isinstance(t, FT):
                k += b"\x1b" + self.nm("SetText") + b"\x29\x01" + lit(t.t) + lit(t.kunci) + lit(t.ns) + b"\x16"
            else:
                k += b"\x1b" + self.nm("PrintString") + lit(t) + b"\x16"
        k += b"\x04\x0b\x53"
        self.ekspor(nama, "Function", self.props({}) + struct.pack("<Iiii", 0, 0, 0, 0) + struct.pack("<ii", len(k), len(k)) + k + struct.pack("<I", 0x04020401), "/Script/CoreUObject", False)
        return self

    def tulis(self):
        """-> (uasset, uexp)"""
        paket = self.nm(self.nama)  # noqa: F841
        self.nm("/Script/CoreUObject"), self.nm("Class"), self.nm("Package")
        nama = b"".join(fs(x) + struct.pack("<HH", zlib.crc32(x.lower().encode("utf-8", "replace")) & 0xFFFF, zlib.crc32(x.encode("utf-8", "replace")) & 0xFFFF) for x in self.daftar)
        u6 = self.ver[:3] >= "5.6"
        baru = self.ver[:3] >= "5.1"                         # UE 5.0: belum ada daftar jalur lunak & sumber data, GUID ekspor masih ada
        ui, ue = (32, 96 if baru else 108) if self.u5 else (28, 104)
        flag = 0x80000000 | (0x2000 if self.unv else 0) | 0x200

        def kepala(o):
            h = struct.pack("<Iiii", 0x9E2A83C1, -9 if u6 else -8 if self.u5 else -7, 0, 0) + (struct.pack("<i", 0) if self.u5 else b"") + struct.pack("<ii", 0, 0)
            if u6:                                               # UE 5.6: hash paket dan ukuran kepala pindah ke depan daftar versi
                h = h[:-8] + struct.pack("<i", 0) + hashlib.sha1(self.nama.encode()).digest() + struct.pack("<ii", o["total"], 0) + fs(self.nama)
            else:
                h += struct.pack("<i", o["total"]) + fs(self.nama if self.u5 else "None")
            h += struct.pack("<I", flag) + struct.pack("<ii", len(self.daftar), o["nama"])
            if self.u5 and baru:
                h += struct.pack("<ii", 0, 0)
            h += struct.pack("<ii", 0, 0) + struct.pack("<iiii", len(self.eks), o["eks"], len(self.imp), o["imp"]) + (bytes(20) if u6 else b"") + struct.pack("<iii", o["dep"], 0, 0) + struct.pack("<ii", 0, 0)
            h += (b"" if u6 else hashlib.md5(self.nama.encode()).digest()) + struct.pack("<iii", 1, len(self.eks), len(self.daftar))
            h += (struct.pack("<HHHI", 0, 0, 0, 0) + fs("")) * 2 + struct.pack("<IiI", 0, 0, zlib.crc32(self.nama.encode())) + struct.pack("<i", 0)
            h += struct.pack("<iqi", o["reg"], o["bulk"], 0) + struct.pack("<i", 0) + struct.pack("<ii", 0, o["pre"])
            if self.u5:
                h += struct.pack("<iq", len(self.daftar), -1) + (struct.pack("<i", -1) if self.ver[:3] >= "5.2" else b"")
            return h
        o = dict.fromkeys(("total", "nama", "eks", "imp", "dep", "reg", "bulk", "pre"), 0)
        n = len(kepala(o))
        o["nama"] = n
        o["imp"] = n + len(nama)
        o["eks"] = o["imp"] + ui * len(self.imp)
        o["dep"] = o["eks"] + ue * len(self.eks)
        o["reg"] = o["dep"] + 4 * len(self.eks)
        o["pre"] = o["reg"] + 4
        o["total"] = o["pre"]
        off, ek = o["total"], b""
        for c, t, nm, isi, aset in self.eks:
            ek += struct.pack("<iiii", c, 0, t, 0) + nm + struct.pack("<I", 1 if aset else 8) + struct.pack("<qq", len(isi), off) + struct.pack("<iii", 0, 0, 0)
            ek += (b"" if self.u5 and baru else bytes(16)) + (struct.pack("<i", 0) if self.u5 and baru else b"") + struct.pack("<I", 0) + struct.pack("<ii", 0, int(aset))
            ek += (struct.pack("<i", 0) if self.u5 else b"") + struct.pack("<iiiii", -1, 0, 0, 0, 0)
            off += len(isi)
        o["bulk"] = off
        im = b"".join(a + b + struct.pack("<i", c) + d + (struct.pack("<i", 0) if self.u5 else b"") for a, b, c, d in self.imp)
        ua = kepala(o) + nama + im + ek + bytes(4 * len(self.eks)) + struct.pack("<i", 0)
        assert len(ua) == o["total"] and len(ek) == ue * len(self.eks), (len(ua), o["total"], len(ek), ue)
        return ua, b"".join(e[3] for e in self.eks) + struct.pack("<I", 0x9E2A83C1)


MAGIC_LOCRES = bytes.fromhex("0E147475674A03FC4A15909DC3377F1B")


def crc_sumber(t):
    return zlib.crc32(b"".join(t.encode("utf-16-le")[i:i + 2] + b"\0\0" for i in range(0, 2 * len(t), 2)))


def locres(isi, versi=3):
    """isi: {ns: {kunci: (sumber, teks)}}"""
    if versi == 0:
        b = struct.pack("<I", len(isi))
        for ns, d in isi.items():
            b += fs(ns) + struct.pack("<I", len(d)) + b"".join(fs(k) + struct.pack("<I", crc_sumber(s)) + fs(t) for k, (s, t) in d.items())
        return b
    tabel = list(dict.fromkeys(t for d in isi.values() for _, t in d.values()))
    badan, n = struct.pack("<I", len(isi)), sum(len(d) for d in isi.values())
    h = lambda x: struct.pack("<I", zlib.crc32(x.encode("utf-16-le"))) if versi >= 2 else b""  # noqa: E731
    for ns, d in isi.items():
        badan += h(ns) + fs(ns) + struct.pack("<I", len(d))
        for k, (s, t) in d.items():
            badan += h(k) + fs(k) + struct.pack("<Ii", crc_sumber(s), tabel.index(t))
    kep = MAGIC_LOCRES + bytes([versi])
    pj = len(kep) + 8 + (4 if versi >= 2 else 0)
    return kep + struct.pack("<Q", pj + len(badan)) + (struct.pack("<I", n) if versi >= 2 else b"") + badan + struct.pack("<I", len(tabel)) + \
        b"".join(fs(t) + (struct.pack("<i", 1) if versi >= 2 else b"") for t in tabel)


def locres_baca(b):
    """Pembaca pembanding (bentuk 0..3) -> {ns: {kunci: (hash sumber, teks)}}"""
    p = [0]

    def u(f):
        v = struct.unpack_from("<" + f, b, p[0])[0]
        p[0] += struct.calcsize(f)
        return v

    def s():
        n = u("i")
        a = p[0]
        if n >= 0:
            p[0] += n
            return b[a:a + n - 1].decode("latin-1") if n else ""
        p[0] -= 2 * n
        return b[a:a - 2 * n - 2].decode("utf-16-le")
    out = {}
    if b[:16] != MAGIC_LOCRES:
        for _ in range(u("I")):
            d = out.setdefault(s(), {})
            for _ in range(u("I")):
                k, h = s(), u("I")
                d[k] = (h, s())
        return out
    v = b[16]
    p[0] = 17
    off = u("Q")
    if v >= 2:
        u("I")
    balik = p[0]
    p[0] = off
    tabel = []
    for _ in range(u("I")):
        tabel.append(s())
        if v >= 2:
            u("i")
    p[0] = balik
    for _ in range(u("I")):
        if v >= 2:
            u("I")
        d = out.setdefault(s(), {})
        for _ in range(u("I")):
            if v >= 2:
                u("I")
            k, h, i = s(), u("I"), u("i")
            d[k] = (h, tabel[i])
    return out


class Game:
    def __init__(self, proyek="Kota"):
        self.proyek, self.berkas, self.benar, self.salah, self.netral = proyek, {}, [], [], []
        self.ft, self.st = {}, []                            # (ns, kunci) -> sumber; [(path, teks)]

    def _catat(self, v, path):
        if isinstance(v, FT):
            self._catat(v.t, path)
            if v.kunci is not None and not v.tabel:
                self.ft[(v.ns, v.kunci)] = str(v.t)
            elif v.kunci is None and isinstance(v.t, T):
                self.st.append((path, str(v.t)))
            return
        if isinstance(v, dict):
            for x in v.values():
                self._catat(x, path)
        elif isinstance(v, (list, tuple)):
            for x in v:
                self._catat(x, path)
        elif isinstance(v, T):
            self.benar.append(str(v))
        elif isinstance(v, K):
            self.salah.append(str(v))
        elif isinstance(v, N):
            self.netral.append(str(v))

    def aset(self, path, ver, jenis, nama, *isi, **kw):
        a = Aset(f"/Game/{path}/{nama}", ver)
        p = f"{self.proyek}/Content/{path}/{nama}"
        for x in isi:
            self._catat(x, p)
        if jenis == "stringtable":
            for k, v in isi[0].items():
                self.ft[(kw.get("ns") or nama, k)] = str(v)
        elif jenis != "datatable":
            self._catat(kw, p)
        else:
            pass
        for x in [y for d in ([isi] if jenis == "datatable" else []) for y in d]:
            self._str(x, p)
        if jenis not in ("datatable", "stringtable"):
            self._str(kw, p)
        getattr(a, jenis)(nama, *isi, **kw)
        self.berkas[p + ".uasset"], self.berkas[p + ".uexp"] = a.tulis()
        return a

    def _str(self, v, p):
        if isinstance(v, dict):
            for x in v.values():
                self._str(x, p)
        elif isinstance(v, list):
            for x in v:
                self._str(x, p)
        elif type(v) is T:
            self.st.append((p, str(v)))

    def locres(self, budaya, isi, versi=3, target="Game", benar=True):
        """isi: {ns: {kunci: (sumber, teks)}}"""
        self.berkas[f"{self.proyek}/Content/Localization/{target}/{budaya}/{target}.locres"] = locres(isi, versi)
        if benar:
            for ns, d in isi.items():
                for k, (s, t) in d.items():
                    self._catat(t, "")
                    self.ft[(ns, k)] = str(s)

    def file(self, rel, b, benar=(), salah=()):
        self.berkas[f"{self.proyek}/{rel}"] = b if isinstance(b, bytes) else b.encode("utf-8")
        self.benar += [str(x) for x in benar]
        self.salah += [str(x) for x in salah]

    def bangun(self, g, versi="V11", komp=None, iostore=None, aes=None, lepas=False, nama=None, ekstra=()):
        self.paks = os.path.join(g, self.proyek, "Content", "Paks")
        os.makedirs(self.paks)
        open(os.path.join(g, self.proyek + ".exe"), "wb").write(b"MZ" + bytes(64))
        nama = nama or (f"{self.proyek}-WindowsNoEditor" if not iostore else f"{self.proyek}-Windows")
        self.berkas.setdefault(f"{self.proyek}/Config/DefaultGame.ini", b"[/Script/EngineSettings.GeneralProjectSettings]\nProjectName=Kota Lama Cerita\n")
        if lepas:
            for k, b in self.berkas.items():
                p = os.path.join(g, *k.split("/"))
                os.makedirs(os.path.dirname(p), exist_ok=True)
                open(p, "wb").write(b)
            shutil.rmtree(self.paks)
            return
        with tempfile.TemporaryDirectory() as td:
            aset, lain = os.path.join(td, "aset"), os.path.join(td, "lain")
            for k, b in self.berkas.items():
                p = os.path.join(aset if iostore and k.endswith((".uasset", ".uexp", ".umap")) else lain, *k.split("/"))
                os.makedirs(os.path.dirname(p), exist_ok=True)
                open(p, "wb").write(b)
            repak_pack(lain, os.path.join(self.paks, nama + ".pak"), versi, komp)
            if iostore:
                r = subprocess.run([os.path.join(ALAT, "retoc"), "to-zen", "--version", iostore, aset, os.path.join(self.paks, nama + ".utoc")], capture_output=True, text=True)
                if r.returncode or not os.path.exists(os.path.join(self.paks, nama + ".utoc")):
                    raise RuntimeError("retoc: " + (r.stdout + r.stderr)[-800:])
                if KELAS:
                    skrip_global(KELAS, iostore, os.path.join(self.paks, "global.utoc"))
                if not os.path.exists(os.path.join(self.paks, nama + ".pak")) or os.path.getsize(os.path.join(self.paks, nama + ".pak")) < 400:
                    repak_pack(lain, os.path.join(self.paks, nama + ".pak"), versi, komp)


def repak_pack(folder, out, versi="V11", komp=None):
    r = subprocess.run([os.path.join(ALAT, "repak"), "pack", "--version", versi, *(["--compression", komp] if komp else []), folder, out], capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError("repak: " + (r.stdout + r.stderr)[-800:])


def skrip_global(kelas, versi, out):
    """global.utoc berisi daftar objek skrip (kelas engine yang dipakai aset), dibuat retoc."""
    def obj(luar, jenis="Class"):
        d = {"type": jenis, "address": "0x0", "vtable": "0x0", "object_flags": "", "outer": luar, "children": [], "property_values": {}, "class": "/Script/CoreUObject.Class"}
        if jenis == "Class":
            d.update(super_struct=None, properties=[], properties_size=0, min_alignment=1, script="", class_flags="", class_cast_flags="", instance_vtable=None,
                     class_default_object=None)
        return d
    o = {}
    for paket, k in sorted(kelas):
        o[paket] = obj(None, "Package")
        o[f"{paket}.{k}"] = dict(obj(paket), class_default_object=f"{paket}.Default__{k}")
        o[f"{paket}.Default__{k}"] = obj(paket, "Object")
    o.setdefault("/Script/CoreUObject", obj(None, "Package"))
    with tempfile.TemporaryDirectory() as td:
        json.dump({"metadata": None, "image_base_address": "0x0", "objects": o, "vtables": {}}, open(os.path.join(td, "a.jmap"), "w"))
        r = subprocess.run([os.path.join(ALAT, "retoc"), "gen-script-objects", "--version", versi, os.path.join(td, "a.jmap"), out], capture_output=True, text=True)
        if r.returncode:
            raise RuntimeError("retoc: " + r.stderr[-400:])


def semua_isi(g):
    """Isi game sesudah Inject seperti dilihat engine: pak dibuka repak, pak _P menimpa. -> {path: bytes}"""
    out, paks = {}, []
    for r, ds, fs_ in os.walk(g):
        ds[:] = [d for d in ds if d not in ("_kerja", "_asli")]
        for f in fs_:
            p = os.path.join(r, f)
            if f.endswith(".pak"):
                paks.append(p)
            elif f.endswith((".uasset", ".uexp", ".locres", ".json", ".csv", ".txt", ".xml")):
                out[os.path.relpath(p, g).replace(os.sep, "/")] = open(p, "rb").read()
    for d in {os.path.dirname(p) for p in paks}:              # wadah IoStore: diubah balik ke .uasset oleh retoc, wadah _P menimpa
        if os.path.exists(os.path.join(d, "global.utoc")):
            with tempfile.TemporaryDirectory() as td:
                os.makedirs(os.path.join(td, "p"))
                os.makedirs(os.path.join(td, "m"))
                for f in os.listdir(d):
                    if f.endswith((".utoc", ".ucas")) and "chunk2" not in f:         # pakchunk2 = wadah terkunci buatan simulasi
                        os.symlink(os.path.abspath(os.path.join(d, f)), os.path.join(td, "p", f))
                r = subprocess.run([os.path.join(ALAT, "retoc"), "to-legacy", os.path.join(td, "p"), os.path.join(td, "x")], capture_output=True, text=True)
                if "no path name entry" in r.stderr:               # daftar nama dihapus pembuat game: isi mentah tiap paket, wadah _P terakhir
                    for f in sorted(os.listdir(os.path.join(td, "p"))):
                        if f.endswith(".utoc") and f != "global.utoc":
                            subprocess.run([os.path.join(ALAT, "retoc"), "unpack-raw", os.path.join(td, "p", f), os.path.join(td, "m", f)], capture_output=True)
                    ch = {}
                    for q, ds, fs_ in os.walk(os.path.join(td, "m")):
                        ds.sort()
                        ch.update({f: open(os.path.join(q, f), "rb").read() for f in fs_})
                    out["*.uexp"] = b"".join(ch.values())
                elif r.returncode or "rror" in r.stderr:
                    raise RuntimeError("retoc tidak bisa membuka wadah: " + (r.stdout + r.stderr)[-400:])
                for q, _, fs_ in os.walk(os.path.join(td, "x")):
                    for f in fs_:
                        out[os.path.relpath(os.path.join(q, f), os.path.join(td, "x")).replace(os.sep, "/")] = open(os.path.join(q, f), "rb").read()
    for p in sorted(paks, key=lambda x: (x.lower().endswith("_p.pak"), x.lower())):
        with tempfile.TemporaryDirectory() as td:
            r = subprocess.run([os.path.join(ALAT, "repak"), "unpack", "-o", os.path.join(td, "x"), p], capture_output=True, text=True)
            if r.returncode and "chunk1" in p:                # pak terkunci buatan simulasi
                continue
            if r.returncode:
                raise RuntimeError(f"repak tidak bisa membuka {os.path.basename(p)}: " + (r.stdout + r.stderr)[-300:])
            for q, _, fs_ in os.walk(os.path.join(td, "x")):
                for f in fs_:
                    out[os.path.relpath(os.path.join(q, f), os.path.join(td, "x")).replace(os.sep, "/")] = open(os.path.join(q, f), "rb").read()
    return out
