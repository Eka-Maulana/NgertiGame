"""Pembuat game Unity untuk simulasi: skrip C# dikompilasi csc terhadap DLL Unity asli, objeknya diserialisasi serunity.cs, lalu file
serial (format 17/21/22), bundle UnityFS, WebGL, dan pecahan .split ditulis di sini. Tidak memakai pembaca/penulis NgertiGame.
Bahan luar (tidak ada di repo): folder Managed & globalgamemanagers dari game uji Cpp2IL, lewat variabel lingkungan SIM_DATA."""
import gzip
import hashlib
import json
import re
import lzma
import os
import struct
import subprocess

DATA = os.environ.get("SIM_DATA", "/home/claude/data")
SERUNITY = os.environ.get("SIM_SERUNITY", "/home/claude/alat/serunity/serunity.dll")
CPP = os.path.join(DATA, "Cpp2IL", "TestFiles")
MANAGED = os.path.join(CPP, "Simple_2019_4_34", "Managed")
import glob
SINI_UNITY = os.path.dirname(os.path.abspath(globals().get("__file__") or "sim_unity/x"))
CSC = sorted(glob.glob("/usr/lib/dotnet/sdk/*/Roslyn/bincore/csc.dll"))
CACHE = os.environ.get("SIM_CACHE", "/tmp/sim_unity_cache")


class T(str):
    """Teks yang tampil ke pemain."""


class K(str):
    """String teknis: tidak boleh diambil."""


class N(str):
    """Nama tokoh/label pendek: boleh diambil, tidak dihitung."""


# atribut yang konstruktornya dibuang dari DLL Managed game uji (dikenali lewat namanya, sama seperti aslinya)
KEPALA_CS = "namespace UnityEngine { class SerializeReference : System.Attribute {} }\n"


# acuan kompilasi untuk skrip yang memanggil API yang dibuang dari DLL Managed game uji; hanya untuk csc, nama assembly-nya sama
ACUAN_CS = """
using System;
namespace UnityEngine {
 public class Object { public string name { get { return null; } set {} } public static bool operator ==(Object a, Object b) { return true; } public static bool operator !=(Object a, Object b) { return false; } public override bool Equals(object o) { return true; } public override int GetHashCode() { return 0; } public static T Instantiate<T>(T a) where T : Object { return a; } }
 public class Component : Object { public Transform transform { get { return null; } } public GameObject gameObject { get { return null; } } public T GetComponent<T>() { return default(T); } }
 public class Behaviour : Component {} public class MonoBehaviour : Behaviour { public void Invoke(string m, float t) {} public Coroutine StartCoroutine(string m) { return null; } }
 public class Coroutine {} public class ScriptableObject : Object {} public class Transform : Component { public Transform Find(string n) { return null; } }
 public class GameObject : Object { public GameObject(string n) {} public static GameObject Find(string n) { return null; } public static GameObject FindWithTag(string n) { return null; } public void SetActive(bool a) {} public void SendMessage(string m) {} }
 public static class PlayerPrefs { public static void SetInt(string k, int v) {} public static int GetInt(string k, int v) { return v; } public static string GetString(string k) { return null; } public static void SetString(string k, string v) {} }
 public static class Debug { public static void Log(object o) {} public static void LogWarning(object o) {} public static void LogError(object o) {} public static void LogFormat(string f, params object[] a) {} }
 public static class Resources { public static T Load<T>(string p) where T : Object { return null; } } public static class Application { public static void OpenURL(string u) {} }
 public class SerializeField : Attribute {} public class TextAreaAttribute : Attribute { public TextAreaAttribute(int a, int b) {} } public class HeaderAttribute : Attribute { public HeaderAttribute(string h) {} } public class TooltipAttribute : Attribute { public TooltipAttribute(string h) {} }
 public class CreateAssetMenuAttribute : Attribute { public string menuName, fileName; } public class Shader : Object { public static Shader Find(string n) { return null; } } public class Sprite : Object {} public class Material : Object { public void SetFloat(string n, float v) {} }
 public struct Vector2 { public float x, y; } public struct Vector3 { public float x, y, z; } public struct Color { public float r, g, b, a; } }
namespace UnityEngine.SceneManagement { public static class SceneManager { public static void LoadScene(string n) {} } }
"""
ACUAN_ANIM = "using System; namespace UnityEngine { public class Animator : Behaviour { public void Play(string s) {} public void SetTrigger(string s) {} public void SetBool(string s, bool b) {} } }"


def _csc(sumber, nama, ref):
    h = hashlib.sha1((nama + sumber + "".join(ref)).encode()).hexdigest()[:16]
    out = os.path.join(CACHE, h, nama + ".dll")
    if not os.path.exists(out):
        d = os.path.join(CACHE, h, str(os.getpid()))
        os.makedirs(d, exist_ok=True)
        cs = os.path.join(d, "a.cs")
        with open(cs, "w", encoding="utf-8") as f:
            f.write(sumber)
        r = subprocess.run(["dotnet", CSC[-1], "-nologo", "-nostdlib", "-noconfig", "-target:library", "-optimize+", "-nowarn:0649,0169,0414,1701,1702,0436,0660,0661",
                            "-deterministic", "-pathmap:" + d + "=/s", f"-out:{os.path.join(d, nama + '.dll')}"] + ["-r:" + x for x in ref] + [cs], capture_output=True, text=True)
        if r.returncode:
            raise RuntimeError("csc: " + (r.stdout + r.stderr)[:900])
        os.replace(os.path.join(d, nama + ".dll"), out)
    return out


def kompilasi(sumber, nama="Assembly-CSharp"):
    br = sumber.split("\n")
    sumber = "\n".join(b for b in br if b.startswith("using ")) + "\n" + KEPALA_CS + "\n".join(b for b in br if not b.startswith("using "))
    man = {x: os.path.join(MANAGED, x) for x in sorted(os.listdir(MANAGED)) if x.endswith(".dll") and not x.startswith("Assembly-")}
    if "/*acuan*/" in sumber:
        ms = man["mscorlib.dll"]
        man["UnityEngine.CoreModule.dll"] = _csc(ACUAN_CS, "UnityEngine.CoreModule", [ms])
        man["UnityEngine.AnimationModule.dll"] = _csc(ACUAN_ANIM, "UnityEngine.AnimationModule", [ms, man["UnityEngine.CoreModule.dll"]])
        man.pop("UnityEngine.dll")
    return _csc(sumber, nama, list(man.values()))


def serialisasi(dll, unity, objek):
    js = json.dumps({"managed": MANAGED, "dll": [dll] if dll else [], "unity": unity, "objek": objek}, ensure_ascii=False)
    h = hashlib.sha1((js + (hashlib.sha1(open(dll, "rb").read()).hexdigest() if dll else "") + str(os.path.getmtime(SERUNITY))).encode()).hexdigest()
    f = os.path.join(CACHE, "ser_" + h + ".json")
    os.makedirs(CACHE, exist_ok=True)
    if not os.path.exists(f):
        r = subprocess.run(["dotnet", SERUNITY], input=js.encode(), capture_output=True)
        if r.returncode:
            raise RuntimeError("serunity: " + r.stderr.decode()[:2000])
        with open(f + ".tmp" + str(os.getpid()), "wb") as o:
            o.write(r.stdout)
        os.replace(f + ".tmp" + str(os.getpid()), f)
    return json.load(open(f, encoding="utf-8"))


# ---------------------------------------------------------------- file serial
def s4(t):
    b = t.encode("utf-8") if isinstance(t, str) else bytes(t)
    return struct.pack("<I", len(b)) + b + b"\0" * (-len(b) % 4)


def blob_tipe(nodes, fmt):
    buf, pos, isi = bytearray(), {}, b""

    def st(s):
        if s not in pos:
            pos[s] = len(buf)
            buf.extend(s.encode() + b"\0")
        return pos[s]
    for i, n in enumerate(nodes):
        isi += struct.pack("<HBBIIiii", n["m_Version"], n["m_Level"], n["m_TypeFlags"], st(n["m_Type"]), st(n["m_Name"]), n["m_ByteSize"], i, n["m_MetaFlag"])
        if fmt >= 19:
            isi += struct.pack("<Q", 0)
    return struct.pack("<ii", len(nodes), len(buf)) + isi + bytes(buf)


def file_serial(unity, objek, tipe, eks=(), fmt=22, typetree=True, target=13, versi_kosong=False, ref=()):
    """objek: [(path_id, kunci_tipe, raw)], tipe: {kunci: (class_id, nodes|None, script_id|None)}; ref: [(cls, ns, asm, nodes)]"""
    urut = list(dict.fromkeys(k for _, k, _ in objek))
    m = bytearray((b"0.0.0" if versi_kosong else unity.encode()) + b"\0" + struct.pack("<i?", target, typetree) + struct.pack("<i", len(urut)))
    ns = 0
    for k in urut:
        cid, nodes, sid = tipe[k]
        m += struct.pack("<i?h", cid, False, ns if cid == 114 else -1)
        ns += cid == 114
        if cid == 114:
            m += sid or hashlib.md5(str(k).encode()).digest()
        m += hashlib.md5(b"t" + str(k).encode()).digest()
        if typetree:
            m += blob_tipe(nodes, fmt)
            if fmt >= 21:
                m += struct.pack("<i", len(ref) if cid == 114 else 0) + (struct.pack(f"<{len(ref)}i", *range(len(ref))) if cid == 114 else b"")
    kepala = 48 if fmt >= 22 else 20
    isi, letak = bytearray(), []
    for pid, k, raw in sorted(objek, key=lambda x: x[0]):
        isi += b"\0" * (-len(isi) % 8)
        letak.append((pid, len(isi), len(raw), urut.index(k)))
        isi += raw
    m += struct.pack("<i", len(letak))
    for pid, a, n, t in letak:
        m += b"\0" * (-(kepala + len(m)) % 4)
        m += struct.pack("<q" + ("q" if fmt >= 22 else "I") + "Ii", pid, a, n, t)
    skr = [k for k in urut if tipe[k][0] == 114]
    m += struct.pack("<i", len(skr))
    for i, k in enumerate(skr):
        m += struct.pack("<i", 1)
        m += b"\0" * (-(kepala + len(m)) % 4)
        m += struct.pack("<q", i + 1)
    m += struct.pack("<i", len(eks))
    for e in eks:
        m += b"\0" + b"\0" * 16 + struct.pack("<i", 0) + e.encode() + b"\0"
    if fmt >= 20:
        m += struct.pack("<i", len(ref))
        for c, n, a, nodes in ref:
            m += struct.pack("<i?h", -1, False, 0) + hashlib.md5(c.encode()).digest() * 2
            if typetree:
                m += blob_tipe(nodes, fmt) + c.encode() + b"\0" + n.encode() + b"\0" + a.encode() + b"\0"
    m += b"\0"
    doff = kepala + len(m)
    doff += -doff % 16
    if doff < 4096 and fmt < 22:
        doff = 4096
    total = doff + len(isi)
    if fmt >= 22:
        h = struct.pack(">IIII", 0, 0, fmt, 0) + b"\0\0\0\0" + struct.pack(">IQQQ", len(m), total, doff, 0)
    else:
        h = struct.pack(">IIII", len(m), total, fmt, doff) + b"\0\0\0\0"
    out = h + m
    return bytes(out + b"\0" * (doff - len(out)) + isi)


# ---------------------------------------------------------------- kompresi & wadah
def lz4_kompres(src):
    """LZ4 blok sederhana (greedy)."""
    n, i, a, out, tab = len(src), 0, 0, bytearray(), {}

    def tulis(lit, off, ml):
        t = min(15, len(lit)) << 4 | (min(15, ml - 4) if ml else 0)
        out.append(t)
        x = len(lit) - 15
        while x >= 0:
            out.append(min(255, x))
            x -= 255
        out.extend(lit)
        if ml:
            out.extend(struct.pack("<H", off))
            x = ml - 19
            while x >= 0:
                out.append(min(255, x))
                x -= 255
    while i < n - 12:
        k = src[i:i + 4]
        j = tab.get(k, -1)
        tab[k] = i
        if j >= 0 and i - j < 65535:
            ml = 4
            while i + ml < n - 5 and src[j + ml] == src[i + ml]:
                ml += 1
            tulis(src[a:i], i - j, ml)
            i += ml
            a = i
        else:
            i += 1
    tulis(src[a:], 0, 0)
    return bytes(out)


def lzma_unity(b):
    f = {"id": lzma.FILTER_LZMA1, "dict_size": 1 << 19, "lc": 3, "lp": 0, "pb": 2}
    return bytes([93]) + struct.pack("<I", 1 << 19) + lzma.compress(b, format=lzma.FORMAT_RAW, filters=[f])


def unityfs(unity, node, komp="lz4", versi=8, info_akhir=False, versi_kosong=False, tanda=0):
    """node: [(nama, bytes)]"""
    data = b"".join(b for _, b in node)
    blok, isi = [], bytearray()
    besar = len(data) if komp == "lzma" else 0x20000
    for i in range(0, len(data), max(1, besar)):
        p = data[i:i + besar]
        k = {"lz4": lz4_kompres, "lzma": lzma_unity, "polos": bytes}[komp](p)
        f = {"lz4": 3, "lzma": 1, "polos": 0}[komp]
        if len(k) >= len(p) and komp != "lzma":
            k, f = p, 0
        blok.append((len(p), len(k), f | (0x40 if komp == "lzma" else 0)))
        isi += k
    info = b"\0" * 16 + struct.pack(">i", len(blok)) + b"".join(struct.pack(">IIH", *x) for x in blok) + struct.pack(">i", len(node))
    o = 0
    for nm, b in node:
        info += struct.pack(">qqI", o, len(b), 0 if nm.endswith((".resS", ".resource")) else 4) + nm.encode() + b"\0"
        o += len(b)
    ki = lz4_kompres(info)
    v = tuple(int(x) for x in re.findall(r"\d+", unity)[:3])
    ln = 0 if versi < 7 or v < (2020, 3, 34) or (2021,) <= v < (2021, 3, 2) or (2022,) <= v < (2022, 1, 1) else 0x200   # perataan awal blok data
    flags = 0x43 | (0x80 if info_akhir else 0) | ln | tanda
    h = b"UnityFS\0" + struct.pack(">I", versi) + b"5.x.x\0" + (b"0.0.0" if versi_kosong else unity.encode()) + b"\0"
    pos = len(h)
    h += struct.pack(">qIII", 0, len(ki), len(info), flags)
    if versi >= 7:
        h += b"\0" * (-len(h) % 16)
    out = bytearray(h)
    if not info_akhir:
        out += ki
    if ln:
        out += b"\0" * (-len(out) % 16)
    out += isi
    if info_akhir:
        out += ki
    struct.pack_into(">q", out, pos, len(out))
    return bytes(out)


def webdata(node):
    k = b"UnityWebData1.0\0"
    n = len(k) + 4 + sum(12 + len(a.encode()) for a, _ in node)
    h, o = k + struct.pack("<I", n), n
    for a, b in node:
        h += struct.pack("<III", o, len(b), len(a.encode())) + a.encode()
        o += len(b)
    return h + b"".join(b for _, b in node)


# ---------------------------------------------------------------- game
def _simpul_bawaan(cid, unity):
    from UnityPy.helpers.Tpk import get_typetree_node
    from UnityPy.helpers.UnityVersion import UnityVersion
    n = get_typetree_node(cid, UnityVersion.from_str(unity))
    return [{"m_Level": x.m_Level, "m_Type": x.m_Type, "m_Name": x.m_Name, "m_ByteSize": x.m_ByteSize, "m_Version": x.m_Version,
             "m_TypeFlags": 1 if x.m_Type == "Array" else 0, "m_MetaFlag": x.m_MetaFlag or 0} for x in n.traverse()]


FMT = {2018: 17, 2019: 21, 2020: 22, 2021: 22, 2022: 22, 2023: 22, 6000: 22}


class Game:
    """skrip: sumber C#; isi ditambah lewat objek()/teks(); bangun() menulis folder game."""

    def __init__(self, unity="2022.3.35f1", skrip="", typetree=False, mono=True, dll=True, il2cpp=False, meta=31):
        self.il2cpp, self.meta = il2cpp, meta
        self.unity, self.skrip, self.typetree, self.mono, self.pakai_dll = unity, skrip, typetree, mono, dll
        self.daf, self.ta, self.lepas, self.benar, self.salah, self.netral, self.terkunci = [], [], {}, [], [], [], []
        self.fmt = FMT[int(unity.split(".")[0])]
        self.kode_t, self.kode_k = [], []

    def _catat(self, v):
        if isinstance(v, T):
            self.benar.append(str(v))
        elif isinstance(v, K):
            self.salah.append(str(v))
        elif isinstance(v, N):
            self.netral.append(str(v))
        elif isinstance(v, dict):
            for x in v.values():
                self._catat(x)
        elif isinstance(v, (list, tuple)):
            for x in v:
                self._catat(x)

    def objek(self, kelas, nama, file="level0", **nilai):
        """kelas 'Nama' (Assembly-CSharp) atau 'Asm|Ns.Nama'."""
        self._catat(nilai)
        self.salah.append(nama) if " " in nama else None
        self.daf.append((kelas if "|" in kelas else "Assembly-CSharp|" + kelas, nama, file, nilai))

    def teks(self, nama, isi, benar=(), salah=(), file="resources.assets"):
        self.ta.append((nama, isi, file))
        self.benar += [str(x) for x in benar]
        self.salah += [str(x) for x in salah]

    def file(self, rel, isi, benar=(), salah=()):
        self.lepas[rel] = isi if isinstance(isi, bytes) else isi.encode("utf-8")
        self.benar += [str(x) for x in benar]
        self.salah += [str(x) for x in salah]

    def bangun_file(self):
        """-> {nama file serial: bytes}; mengisi self.kunci = {(file, path_id): (kelas, nodes)} untuk pemeriksaan ulang."""
        ver = [int(x) for x in self.unity.split(".")[:2]]
        self.dll_path = kompilasi(self.skrip) if self.skrip else None
        kelas = list(dict.fromkeys(k for k, *_ in self.daf))
        spek = [{"id": 100 + i, "kelas": k, "nama": nm, "skrip_file": 1, "skrip_id": kelas.index(k) + 1, "nilai": v} for i, (k, nm, _, v) in enumerate(self.daf)]
        h = serialisasi(self.dll_path, ver, spek) if spek else {"tipe": {}, "ref": {}, "objek": []}
        self.h_ref = list(h["ref"])
        raw = {o["id"]: bytes.fromhex(o["hex"]) for o in h["objek"]}
        tt = self.typetree
        tipe = {k: (114, n, hashlib.md5(k.encode()).digest()) for k, n in h["tipe"].items()}
        tipe["TA"] = (49, _simpul_bawaan(49, self.unity) if tt else None, None)
        tipe["MS"] = (115, _simpul_bawaan(115, self.unity) if tt else None, None)
        self.tipe, self.kunci = tipe, {}
        ref = [(k.split("|")[1].split(".")[-1], ".".join(k.split("|")[1].split(".")[:-1]), k.split("|")[0], n) for k, n in h["ref"].items()]
        self.ref = ref
        out = {}
        ms = []
        for i, k in enumerate(kelas):
            asm, penuh = k.split("|")
            ns, _, nm = penuh.rpartition(".")
            ms.append((i + 1, "MS", s4(nm) + struct.pack("<i", 0) + hashlib.md5(k.encode()).digest() + s4(nm) + s4(ns) + s4(asm + ".dll")))
        out["globalgamemanagers.assets"] = file_serial(self.unity, ms or [(1, "MS", s4("X") + bytes(20) + s4("X") + s4("") + s4("Assembly-CSharp.dll"))], tipe, (), self.fmt, tt)
        per = {}
        for i, (k, nm, f, _) in enumerate(self.daf):
            per.setdefault(f, []).append((100 + i, k, raw[100 + i]))
            self.kunci[(f, 100 + i)] = k
        for i, (nm, isi, f) in enumerate(self.ta):
            b = isi if isinstance(isi, bytes) else isi.encode("utf-8")
            per.setdefault(f, []).append((9000 + i, "TA", s4(nm) + s4(b)))
            self.kunci[(f, 9000 + i)] = "TA"
        for f, ob in per.items():
            out[f] = file_serial(self.unity, ob, tipe, ("globalgamemanagers.assets",), self.fmt, tt, ref=ref if self.fmt >= 20 else ())
        return out

    def bangun(self, g, wadah="lepas", **op):
        os.makedirs(g, exist_ok=True)
        fs = self.bangun_file()
        apk = op.get("apk")
        d = os.path.join(g, "assets", "bin", "Data") if apk else os.path.join(g, "Game_Data")
        self.dir_data = d

        def tulis(rel, b, akar=d):
            p = os.path.join(akar, *rel.split("/"))
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "wb") as f:
                f.write(b)
        ggm = open(os.path.join(CPP, "Simple_2022_3_35", "Simple_2022_3_35_Data", "globalgamemanagers"), "rb").read()
        if wadah == "lepas":
            tulis("globalgamemanagers", ggm)
            for f, b in fs.items():
                if op.get("split") and len(b) > op["split"]:
                    for i in range(0, len(b), op["split"]):
                        tulis(f"{f}.split{i // op['split']}", b[i:i + op["split"]])
                else:
                    tulis(f, b)
        elif wadah == "data":                              # data.unity3d (kompresi LZ4 Player)
            tulis("data.unity3d", unityfs(self.unity, [("globalgamemanagers", ggm)] + list(fs.items()), op.get("komp", "lz4"), op.get("versi", 8), op.get("info_akhir", False)))
        elif wadah == "bundle":                            # Addressables: tiap file jadi satu bundle
            tulis("globalgamemanagers", ggm)
            ms = fs.pop("globalgamemanagers.assets")
            tulis("globalgamemanagers.assets", ms)
            for i, (f, b) in enumerate(fs.items()):
                cab = "CAB-" + hashlib.md5(f.encode()).hexdigest()
                tulis(f"StreamingAssets/aa/{'Android' if apk else 'StandaloneWindows64'}/{f.replace('.', '_')}_assets_all{op.get('eks', '.bundle')}",
                      unityfs(self.unity, [(cab, b), (cab + ".resS", bytes(64))], op.get("komp", "lzma"), op.get("versi", 8), op.get("info_akhir", False), op.get("versi_kosong", False)))
        elif wadah == "web":
            isi = webdata([("data.unity3d", unityfs(self.unity, [("globalgamemanagers", ggm)] + list(fs.items()), "polos"))] +
                          [(k, v) for k, v in self.lepas.items()])
            b = {"": bytes, ".gz": gzip.compress}[op.get("web", "")](isi)
            tulis("Build/Game.data" + op.get("web", ""), b, g)
            tulis("Build/Game.loader.js", b"// loader\n", g)
            tulis("index.html", b"<html><body></body></html>", g)
        if self.il2cpp:
            import sys
            import tempfile
            akar = sorted({(k.split("|")[0], k.split("|")[1].rpartition(".")[0], k.split("|")[1].rpartition(".")[2]) for k in [d[0] for d in self.daf] + self.h_ref})
            asli = os.path.join(CPP, "Simple_2022_3_35", "Simple_2022_3_35_Data", "il2cpp_data", "Metadata", "global-metadata.dat")
            with tempfile.TemporaryDirectory() as td:                    # proses sendiri: penerjemah.py menetapkan folder kerjanya saat diimpor
                os.makedirs(os.path.join(td, "m"))
                for f in os.listdir(MANAGED):
                    if f.endswith(".dll") and not f.startswith("Assembly-"):
                        os.symlink(os.path.join(MANAGED, f), os.path.join(td, "m", f))
                if self.dll_path:
                    os.symlink(self.dll_path, os.path.join(td, "m", "Assembly-CSharp.dll"))
                json.dump([akar, asli], open(os.path.join(td, "spek.json"), "w"))
                r = subprocess.run([sys.executable, os.path.join(SINI_UNITY, "il2cpp.py"), td], capture_output=True, text=True,
                                   env=dict(os.environ, PENERJEMAH_ROOT=os.path.join(td, "k"), PENERJEMAH_TES="1", SIM_IL2CPP_VERSI=str(self.meta), PYTHONPATH=os.pathsep.join(sys.path)))
                if r.returncode:
                    raise RuntimeError("il2cpp.py: " + r.stderr[-600:])
                md, so = (open(os.path.join(td, x), "rb").read() for x in ("md", "so"))
            tulis("il2cpp_data/Metadata/global-metadata.dat" if not apk else "Managed/Metadata/global-metadata.dat", md)
            tulis("lib/arm64-v8a/libil2cpp.so" if apk else "libil2cpp.so", so, g)
        if self.mono and not self.il2cpp and wadah != "web" and self.pakai_dll:
            for f in sorted(os.listdir(MANAGED)):
                if f.endswith(".dll") and not f.startswith("Assembly-"):
                    tulis("Managed/" + f, open(os.path.join(MANAGED, f), "rb").read())
            if self.dll_path:
                tulis("Managed/Assembly-CSharp.dll", open(self.dll_path, "rb").read())
        for k, v in self.lepas.items():
            if wadah != "web":
                tulis(k, v)
        if not apk and wadah != "web":
            tulis("Game.exe", b"MZ" + bytes(64), g)
        return g
