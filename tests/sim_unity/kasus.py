# Kasus simulasi Unity (dijalankan sim_ekstraksi.py). Skrip C# dan kalimat karangan sendiri.
import json as _json
import random as _rnd
import struct as _st
from bangun import CPP, DATA, Game, K, N, SERUNITY, T, gzip  # noqa: F401
from sim_kalimat import PENDEK_EN, PENDEK_JA, kal

SIAP_UNITY = os.path.exists(SERUNITY) and os.path.isdir(CPP)
PAKAI = "using UnityEngine;\nusing System;\nusing System.Collections.Generic;\nusing UnityEngine.Events;\nusing UnityEngine.UI;\nusing TMPro;\n"


def tt(bhs, a, n=1):
    v = kal(bhs, a, n)
    return T(v) if n == 1 else [T(x) for x in v]


# ---------------------------------------------------------------- pemeriksaan sesudah Inject (UnityPy + tipe dari serunity, bukan pembaca aplikasi)
def _env_semua(g):
    """-> {nama file serial: {path_id: obj}} dari semua wadah di folder game."""
    import UnityPy
    out, pecah = {}, {}
    for r, _, fs in os.walk(g):
        if "Managed" in r or "_kerja" in r:
            continue
        for f in fs:
            p = os.path.join(r, f)
            m = re.match(r"(.*)\.split(\d+)$", f)
            b = open(p, "rb").read()
            if m:
                pecah.setdefault(m.group(1), {})[int(m.group(2))] = b
                continue
            if f.endswith(".gz"):
                b = gzip.decompress(b)
            if os.path.basename(f).startswith(("putus_", "kunci_", "depan_")):
                continue
            if not (b[:5] == b"Unity" or b[8:12] in (b"\0\0\0\x16", b"\0\0\0\x15", b"\0\0\0\x11")) or f == "globalgamemanagers":
                continue
            _muat(UnityPy.load(b), f, out)
    for f, d in pecah.items():
        _muat(UnityPy.load(b"".join(d[i] for i in sorted(d))), f, out)
    return out


def _muat(env, nama, out):
    for o in env.objects:
        nm = o.assets_file.name or nama
        if re.fullmatch(r"-?\d+", str(nm)):
            nm = nama
        out.setdefault(nm, {})[o.path_id] = o


def periksa_unity(gm, tanpa_file=()):
    import hashlib
    import UnityPy
    from UnityPy.helpers.TypeTreeNode import TypeTreeNode
    asli = {}
    UnityPy.config.FALLBACK_UNITY_VERSION = gm.unity
    for f, b in gm.fs.items():
        asli[f] = {o.path_id: o.get_raw_data() for o in UnityPy.load(b).objects}
    node = {k: TypeTreeNode.from_list([dict(x, m_RefTypeHash=0) for x in n]) for k, (c, n, _) in gm.tipe.items() if c == 114}

    def baca(obj, k, raw=None):
        from UnityPy.streams import EndianBinaryReader
        from UnityPy.helpers import TypeTreeHelper
        d = raw if raw is not None else obj.get_raw_data()

        class AF:
            ref_types = [type("R", (), {"m_ClassName": c, "m_NameSpace": n, "m_AssemblyName": a, "node": TypeTreeNode.from_list([dict(x, m_RefTypeHash=0) for x in nd])})() for c, n, a, nd in gm.ref]
        return TypeTreeHelper.read_typetree(node[k], EndianBinaryReader(d, "<"), as_dict=True, byte_size=len(d), assetsfile=AF)

    def f(g, peta, tl_benar):
        h = {"tl": 0, "masuk": 0, "rusak": []}
        try:
            semua = _env_semua(g)
        except Exception as ex:
            return {"tl": len(peta), "masuk": 0, "rusak": [f"file game tidak bisa dibaca lagi: {ex!r}"[:200]]}
        masuk_t = set()
        for fs, per in asli.items():
            if fs in tanpa_file:
                continue
            cari = semua.get(fs) or semua.get("CAB-" + hashlib.md5(fs.encode()).hexdigest()) or {}
            for pid, raw in per.items():
                o = cari.get(pid)
                k = gm.kunci.get((fs, pid))
                if o is None:
                    h["rusak"].append(f"{fs}::{pid} hilang")
                    continue
                if k is None or k == "TA":
                    baru = o.get_raw_data()
                    if k is None:
                        if baru != raw:
                            h["rusak"].append(f"{fs}::{pid} berubah")
                        continue
                    ta, tb = _isi_ta(raw), _isi_ta(baru)
                    _periksa_teks(ta, tb, peta, h, masuk_t, f"{fs}::{pid}")
                    continue
                try:
                    a, b = baca(None, k, raw), baca(o, k)
                except Exception as ex:
                    h["rusak"].append(f"{fs}::{pid} {k} tidak terbaca: {ex!r}"[:160])
                    continue
                _banding(a, b, peta, h, masuk_t, f"{fs}::{pid}")
        for rel, isi in gm.lepas.items():
            p = os.path.join(gm.dir_data, *rel.split("/"))
            if os.path.exists(p) and rel not in gm.terkunci:
                _periksa_teks(isi, open(p, "rb").read(), peta, h, masuk_t, rel)
        md = os.path.join(gm.dir_data, "il2cpp_data", "Metadata", "global-metadata.dat")
        if gm.il2cpp and os.path.exists(md):
            d = open(md, "rb").read()
            for t in gm.kode_t:
                if any(x.encode("utf-8") in d for x in peta.get(t, ())):
                    masuk_t.add(t)
        if gm.dll_path and gm.pakai_dll and gm.mono and os.path.exists(os.path.join(gm.dir_data, "Managed", "Assembly-CSharp.dll")):
            d = open(os.path.join(gm.dir_data, "Managed", "Assembly-CSharp.dll"), "rb").read()
            for t in gm.kode_t:
                for x in peta.get(t, ()):
                    if x.encode("utf-16-le") in d:
                        masuk_t.add(t)
        h["tl"], h["masuk"] = len(tl_benar), len(set(tl_benar) & masuk_t)
        return h
    return f


def _isi_ta(raw):
    n = _st.unpack_from("<I", raw, 0)[0]
    p = 4 + n + (-n % 4)
    m = _st.unpack_from("<I", raw, p)[0]
    return bytes(raw[p + 4:p + 4 + m])


def _periksa_teks(ta, tb, peta, h, masuk, di):
    if ta == tb:
        return
    for enc in ("utf-8-sig", "utf-16", "cp932"):
        try:
            a, b = ta.decode(enc), tb.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    else:
        h["rusak"].append(f"{di} biner berubah")
        return
    if a.lstrip()[:1] in "{[":
        try:
            ja = _json.loads(a)
        except ValueError:
            ja = None
        try:
            jb = _json.loads(b) if ja is not None else None
        except ValueError as ex:
            h["rusak"].append(f"{di} JSON rusak {ex}"[:120])
            return
        if ja is not None:
            _banding(ja, jb, peta, h, masuk, di)
            return
    n = 0
    kunci = lambda s: re.sub(r"\s+", " ", s.replace("\\n", " ").replace('""', '"').replace("&amp;", "&")).strip()
    kb = kunci(b)
    for o, ts in peta.items():
        if kunci(o) in kunci(a) and any(kunci(t) in kb for t in ts):
            masuk.add(o)
            n += 1
    if not n or abs(a.count("\n") - b.count("\n")) > 0:
        h["rusak"].append(f"{di} susunan baris berubah {a.count(chr(10))}->{b.count(chr(10))}")


def _banding(a, b, peta, h, masuk, di):
    if isinstance(a, str) and isinstance(b, str):
        if a == b:
            return
        if b in peta.get(a, ()):
            masuk.add(a)
            return
        for o, ts in peta.items():                        # sebagian string (paragraf, awalan) diganti
            if o in a and any(t in b for t in ts):
                masuk.add(o)
                return
        h["rusak"].append(f"{di}: {a[:50]!r} -> {b[:50]!r}")
    elif isinstance(a, dict) and isinstance(b, dict):
        if list(a) != list(b):
            h["rusak"].append(f"{di}: field berubah")
            return
        for k in a:
            _banding(a[k], b[k], peta, h, masuk, f"{di}.{k}")
    elif isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        if len(a) != len(b):
            h["rusak"].append(f"{di}: jumlah elemen berubah")
            return
        for i, (x, y) in enumerate(zip(a, b)):
            _banding(x, y, peta, h, masuk, f"{di}[{i}]")
    elif a != b and not (a != a and b != b):
        h["rusak"].append(f"{di}: {a!r} -> {b!r}"[:120])


def unity(grup, id_, **op):
    """Fungsi kasus mengisi Game; op 'bentuk' = daftar (nama, argumen Game, argumen bangun)."""
    def bungkus(fn):
        for nm, arg, bg in op.get("bentuk") or [("", {}, {})]:
            def buat(g, fn=fn, arg=arg, bg=bg):
                if not SIAP_UNITY:
                    return None
                gm = Game(**arg)
                r = fn(gm) or {}
                gm.bangun(g, **bg)
                gm.fs = gm.bangun_file()
                for a in r.get("sesudah", ()):
                    a(g, gm)
                out = {"benar": gm.benar + gm.kode_t, "salah": gm.salah + gm.kode_k, "netral": gm.netral, "periksa": periksa_unity(gm, r.get("tanpa_file", ()))}
                out.update({k: r[k] for k in ("terkunci", "pesan") if k in r})
                return out
            kasus("UNITY", grup, id_ + ("-" + nm if nm else ""))(buat)
        return fn
    return bungkus


V19, V21, V22, V6 = "2019.4.34f1", "2021.3.0f1", "2022.3.35f1", "6000.0.65f1"
MONO = ("mono", dict(unity=V22), {})
TREE = ("typetree", dict(unity=V21, typetree=True, mono=False), dict(wadah="bundle"))
IL2 = ("tanpa-dll", dict(unity=V6, mono=False), dict(wadah="data"))
ILC = ("il2cpp", dict(unity=V22, il2cpp=True), {})
ILC5 = [(f"il2cpp-v{v}", dict(unity=V22, il2cpp=True, meta=v), {}) for v in (21, 22, 23)]
MONO19 = ("mono19", dict(unity=V19), dict(wadah="data"))

# ================================================================ latih
CS_VN = PAKAI + """
public enum Rasa : byte { Biasa, Senang, Marah }
[Serializable] public class Ucapan { public string tokohId; public string isi; public Rasa rasa; public bool otomatis; public AudioClip suara; public float jeda; }
[Serializable] public class Cabang { public string kalimatPilihan; public string tujuanBab; }
public class Bab : ScriptableObject { public string idBab; public List<Ucapan> ucapan; public Cabang[] cabang; public Dictionary<string, int> cache; public string latar; }
"""


@unity("latih", "vn-scriptableobject", bentuk=[MONO, TREE, IL2, ILC] + ILC5)
def _(g):
    g.skrip = CS_VN
    for b in range(3):
        g.objek("Bab", f"bab_{b}", idBab=K(f"bab_{b:02d}"), latar=K("Night Street Loop"), ucapan=[dict(tokohId=K("mira") if i % 2 else K("tuan_hadi"), isi=t, rasa=i % 3, otomatis=i % 2, jeda=1.5)
                for i, t in enumerate(tt("en", b * 14, 14))], cabang=[dict(kalimatPilihan=T(x), tujuanBab=K(f"bab_{b + 1:02d}")) for x in (f"Follow the road {b}", f"Stay here tonight {b}")])


@unity("latih", "bark-npc", bentuk=[MONO, TREE, IL2, ILC, MONO19] + ILC5)
def _(g):
    g.skrip = PAKAI + """
public class Penduduk : MonoBehaviour { [SerializeField] private string[] _celoteh; public string pemicuAnim = "Wave"; public UnityEvent saatBicara; public AnimationCurve lenting; [SerializeField] Color warna; public Transform titik; [NonSerialized] public string sementara; public Action<string> cb; public HashSet<int> set; }
"""
    for i in range(6):
        g.objek("Penduduk", f"npc{i}", _celoteh=tt("ja", i * 4, 4), pemicuAnim=K("Wave Left Hand"))


@unity("latih", "singleton-generik", bentuk=[MONO, TREE, IL2, ILC] + ILC5)
def _(g):
    g.skrip = PAKAI + """
public abstract class Tunggal<T> : MonoBehaviour where T : MonoBehaviour { public static T I; [SerializeField] protected bool tahan; protected string rahasia; }
public class TeksUmum : Tunggal<TeksUmum> { public string sapaanPagi; public string peringatanKeluar; public string namaPrefKey; public Gradient langit; }
public class PapanMisi : Tunggal<PapanMisi> { [TextArea(2,5)] public string arahan; public int[] hadiah; public List<List<int>> aneh; public string[] langkah; }
"""
    g.objek("TeksUmum", "teks", sapaanPagi=tt("en", 3), peringatanKeluar=T("Leave without saving your progress?"), namaPrefKey=K("pref.greeting.seen"))
    g.objek("PapanMisi", "misi", arahan=T("Bring three lamps to the harbor.\nReturn before the bell rings."), hadiah=[1, 2, 3], langkah=tt("en", 30, 5))


@unity("latih", "ui-tombol", bentuk=[MONO19, TREE, IL2, ("mono-loose", dict(unity=V22), {})])
def _(g):
    g.skrip = PAKAI + "public class Kosong : MonoBehaviour { public int a; }"
    for i, t in enumerate(PENDEK_EN):
        k = "UnityEngine.UI|UnityEngine.UI.Text" if i % 2 else "Unity.TextMeshPro|TMPro.TextMeshProUGUI"
        g.objek(k, f"label{i}", **{"m_Text" if i % 2 else "m_text": T(t)})
    g.objek("UnityEngine.UI|UnityEngine.UI.Dropdown", "dd", m_Options=dict(m_Options=[dict(m_Text=T(x)) for x in ("Windowed", "Full Screen", "Borderless")]))
    g.objek("UnityEngine.UI|UnityEngine.UI.Button", "b1", m_OnClick=dict(m_PersistentCalls=dict(m_Calls=[dict(m_TargetAssemblyTypeName=K("MenuUtama, Assembly-CSharp"), m_MethodName=K("LoadLevel"), m_Mode=5, m_Arguments=dict(m_StringArgument=K("Level One Forest"), m_ObjectArgumentAssemblyTypeName=K("UnityEngine.Object, UnityEngine")), m_CallState=2)])))


@unity("latih", "basis-barang", bentuk=[MONO, TREE, IL2, ILC])
def _(g):
    g.skrip = PAKAI + """
[Serializable] public struct Biaya { public string mataUang; public int jumlah; }
public struct TakIkut { public string x; }
[Serializable] public class Barang { public string sku; public string sebutan; public string riwayat; public Sprite gambar; public Biaya biaya; public TakIkut lepas; public short tumpuk; public string bunyiAmbil; public char kelas; public long harga; }
public class Gudang : ScriptableObject { public string versi; public List<Barang> barang; public DateTime dibuat; public Nullable<int> batas; }
"""
    nama = ["Copper Lantern", "Woven Basket", "Old Compass", "Glass Bottle", "Salted Fish", "Blue Ribbon", "Iron Nail", "Honey Jar"]
    g.objek("Gudang", "gudang", versi=K("1.4.2"), barang=[dict(sku=K(f"ITM_{i:03d}"), sebutan=T(n), riwayat=t, biaya=dict(mataUang=K("gold"), jumlah=i * 5), tumpuk=9, bunyiAmbil=K("Pickup Metal Light"), kelas=66, harga=i)
                                                      for i, (n, t) in enumerate(zip(nama, tt("en", 41, 8)))])


@unity("latih", "perintah-serializereference", bentuk=[TREE, MONO, ILC])
def _(g):
    g.skrip = PAKAI + """
public interface IPerintah {}
[Serializable] public class Ucap : IPerintah { public string siapa; public string kata; }
[Serializable] public class Tunggu : IPerintah { public float detik; public string label; }
[Serializable] public class Tawarkan : IPerintah { public string tanya; public string[] jawab; public string[] lompat; }
public class Adegan : ScriptableObject { public string kode; [SerializeReference] public List<IPerintah> perintah; }
"""
    A = "Assembly-CSharp|"
    p = []
    for i, t in enumerate(tt("ja", 60, 8)):
        p.append({"$tipe": A + "Ucap", "siapa": K("mira"), "kata": t})
        if i % 3 == 0:
            p.append({"$tipe": A + "Tunggu", "detik": 1.5, "label": K("wait for fade")})
    p.append({"$tipe": A + "Tawarkan", "tanya": T("どちらの道を選びますか？"), "jawab": [T("左の道へ行く"), T("右の道へ行く")], "lompat": [K("scene_left"), K("scene_right")]})
    g.objek("Adegan", "adegan1", kode=K("adegan_1"), perintah=p)


@unity("latih", "teks-aset", bentuk=[("lepas", dict(unity=V22, mono=False), {}), ("tree", dict(unity=V21, typetree=True, mono=False), dict(wadah="bundle", komp="lz4"))])
def _(g):
    a = tt("en", 70, 40)
    g.teks("npc_talk", _json.dumps({"npc": [{"code": "NPC_%d" % i, "utterance": str(t), "clip": "voice line take %d" % i, "next": "n%d" % (i + 1)} for i, t in enumerate(a[:8])]}, indent=1), a[:8], ["voice line take 0", "voice line take 1"])
    g.teks("quests", "code;chara;serif;se\r\n" + "".join(f"q{i};Hadi;{t};door_open\r\n" for i, t in enumerate(a[8:16])), a[8:16], ["door_open"])
    g.teks("lines_en", "Key,Speaker,Line\n" + "".join(f'k{i},Mira,"{t}, she said."\n' for i, t in enumerate(a[16:22])), [str(t) + ", she said." for t in a[16:22]])
    g.teks("cerita", "title: Harbor\ntags: scene_01\n---\n" + "\n".join(f"Mira: {t}" for t in a[22:28]) + "\n-> Take the small boat\n    <<jump Boat>>\n===\n", a[22:28] + ["Take the small boat"])
    g.teks("strings", "<strings>\n" + "\n".join(f'  <entry id="s{i}" icon="big red icon"><value>{t}</value></entry>' for i, t in enumerate(a[28:34])) + "\n</strings>\n", a[28:34], ["big red icon"])
    g.teks("ui_text", "".join(f"menu.item{i} = {t}\n" for i, t in enumerate(a[34:40])), a[34:40])
    g.teks("balancing", "level,hp,atk\n" + "".join(f"{i},{i * 10},{i * 3}\n" for i in range(20)))
    g.teks("shader_notes", _json.dumps({"pipeline": "Universal Render Pipeline", "passes": ["Depth Only Pass", "Forward Lit Pass"], "version": 3}), (), ["Universal Render Pipeline", "Depth Only Pass"])


@unity("latih", "kode-mono", bentuk=[("22", dict(unity=V22), {}), ("19data", dict(unity=V19), dict(wadah="data")), ("il2cpp", dict(unity=V22, il2cpp=True), {})])
def _(g):
    g.kode_t = ["Press any key to begin", "The gate is locked from inside.", "You found a rusty key!", "Game Over", "Not enough coins to buy this.", "Good morning, traveler."]
    g.kode_k = ["Could not load the save slot", "Player entered trigger zone", "Main Camera Rig", "Audio Mixer Group Master", "Enemy Spawner Root", "last visited town", "Saving the profile to disk", "Fade Out Slowly"]
    t, k = g.kode_t, g.kode_k
    g.skrip = PAKAI.replace("using UnityEngine.Events;\n", "") + f"""/*acuan*/
public class Papan : MonoBehaviour {{ public Text label; public TextMeshProUGUI pesan; public Animator an; string isi;
 void Start() {{ label.text = "{t[0]}"; Debug.Log("{k[1]}"); var c = GameObject.Find("{k[2]}"); if (c == null) Debug.LogError("{k[0]}"); PlayerPrefs.SetInt("{k[5]}", 1); }}
 public void Kunci(bool a) {{ Tampil(a ? "{t[1]}" : "{t[2]}"); an.Play("{k[7]}"); var q = transform.Find("{k[4]}"); }}
 void Tampil(string s) {{ isi = s; pesan.text = s; }}
 void Kalah() {{ pesan.SetText("{t[3]}"); Debug.LogWarning("{k[6]}" + name); }}
 string Beli(int n) {{ if (n < 3) return "{t[4]}"; return "{t[5]}"; }}
 void Bunyi() {{ var g = GameObject.Find("{k[3]}"); }} }}
"""
    g.objek("Papan", "papan")


@unity("latih", "webgl", bentuk=[("polos", dict(unity=V22, mono=False), dict(wadah="web")), ("gz", dict(unity=V22, mono=False), dict(wadah="web", web=".gz"))])
def _(g):
    g.skrip = CS_VN
    g.objek("Bab", "b", idBab=K("bab_01"), ucapan=[dict(tokohId=K("mira"), isi=t) for t in tt("en", 5, 12)])


@unity("latih", "android-split", bentuk=[("", dict(unity=V22, mono=False), dict(apk=True, split=1 << 14))])
def _(g):
    g.skrip = CS_VN
    for b in range(4):
        g.objek("Bab", f"b{b}", idBab=K("bab_01"), ucapan=[dict(tokohId=K("mira"), isi=t) for t in tt("en", 40 * b, 40)])


@unity("latih", "versi-dihapus", bentuk=[("", dict(unity=V6, typetree=True, mono=False), dict(wadah="bundle", versi_kosong=True))])
def _(g):
    g.skrip = CS_VN
    g.objek("Bab", "b", idBab=K("bab_01"), ucapan=[dict(tokohId=K("mira"), isi=t) for t in tt("en", 5, 12)])
    f0 = g.bangun_file

    def f():
        import bangun
        asli = bangun.file_serial
        bangun.file_serial = lambda u, o, t, *a, **k: asli(u, o, t, *a, **dict(k, versi_kosong=True))
        try:
            return f0()
        finally:
            bangun.file_serial = asli
    g.bangun_file = f


@unity("latih", "eks-lain", bentuk=[("", dict(unity=V21, typetree=True, mono=False), dict(wadah="bundle", eks=".dat", info_akhir=True, versi=6))])
def _(g):
    g.skrip = CS_VN
    g.objek("Bab", "b", idBab=K("bab_01"), ucapan=[dict(tokohId=K("mira"), isi=t) for t in tt("ja", 5, 12)])


def _kunci_bundle(rel, benih=3):
    def f(g, gm):
        r = _rnd.Random(benih)
        p = os.path.join(gm.dir_data, *rel.split("/"))
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "wb") as o:
            o.write(bytes(r.getrandbits(8) for _ in range(60000)))
    return f


@unity("latih", "terkunci-sebagian", bentuk=[("", dict(unity=V21, typetree=True, mono=False), dict(wadah="bundle"))])
def _(g):
    g.skrip = CS_VN
    g.objek("Bab", "b", idBab=K("bab_01"), ucapan=[dict(tokohId=K("mira"), isi=t) for t in tt("en", 5, 12)])
    return {"sesudah": [_kunci_bundle("StreamingAssets/aa/StandaloneWindows64/story_assets_all.bundle")],
            "terkunci": ["Game_Data/StreamingAssets/aa/StandaloneWindows64/story_assets_all.bundle"]}


# ================================================================ sisihan: gaya penulisan lain, dibuat sesudah putaran latihan selesai
@unity("sisihan", "properti-kamus", bentuk=[MONO, TREE, IL2, ILC] + ILC5)
def _(g):
    g.skrip = PAKAI + """
[Serializable] public class PasanganSerial<K1, V1> { public List<K1> kunci; public List<V1> nilai; }
[Serializable] public class KamusTeks : PasanganSerial<string, string> {}
[Serializable] public class Kartu { [field: SerializeField] public string Judul { get; private set; } [field: SerializeField] public string Uraian { get; private set; } [field: SerializeField] public string IkonPath { get; private set; } [field: SerializeField] public int Biaya { get; private set; } }
public class Dek : ScriptableObject { [SerializeField] Kartu[] _isi; [SerializeField] KamusTeks _peta; [SerializeField] string _tagPemilik; }
"""
    J = ["Silent Step", "Heavy Rain", "Second Wind", "Paper Shield", "Night Market", "Broken Clock"]
    g.objek("Dek", "dek", _tagPemilik=K("Player Deck Owner"), _isi=[{"<Judul>k__BackingField": T(j), "<Uraian>k__BackingField": u, "<IkonPath>k__BackingField": K(f"Icons/card_{i}"), "<Biaya>k__BackingField": i} for i, (j, u) in enumerate(zip(J, tt("en", 100, 6)))],
            _peta=dict(kunci=[K(f"ui_{x}") for x in ("a", "b", "c")], nilai=tt("en", 110, 3)))


@unity("sisihan", "dua-bahasa", bentuk=[MONO, TREE, IL2, ILC] + ILC5)
def _(g):
    g.skrip = PAKAI + """
[Serializable] public struct TeksDua { public string ja; public string note; }
[Serializable] public class Simpul { public int id; public TeksDua naskah; public Pilih[] keluar; public string kamera; public string bgm; }
[Serializable] public class Pilih { public TeksDua naskah; public int ke; public string syarat; }
public class Percakapan : ScriptableObject { public List<Simpul> simpul; }
"""
    v = tt("ja", 90, 12)
    g.objek("Percakapan", "p1", simpul=[dict(id=i, naskah=dict(ja=t, note=K("TODO check tone")), kamera=K("Close Up Shot Left"), bgm=K("bgm_rain"),
                                             keluar=[dict(naskah=dict(ja=T(x), note=K("")), ke=i + 1, syarat=K("flag.met_mira")) for x in (("行く", "待つ") if i % 4 == 0 else ())]) for i, t in enumerate(v)])


@unity("sisihan", "tutorial-menu", bentuk=[MONO19, TREE, IL2, ILC] + ILC5)
def _(g):
    g.skrip = PAKAI + """
public class Panduan : MonoBehaviour { public string body; public string header; public string animTrigger; public KeyCode tombol; public float lama; public string footer; }
public class Tombol2 : MonoBehaviour { public string tulisan; public string suaraKlik; public UnityEvent klik; }
public enum KeyCode2 { A, B }
"""
    B = ["Hold <b>Shift</b> to run faster.", "Press {0} to open the map, then pick a place.", "Use the lantern near dark corners.\\nIt burns out quickly.", "Talk to people twice; they may remember more."]
    H = ["Running", "The Map", "Light", "Talking"]
    for i in range(4):
        g.objek("Panduan", f"tips{i}", body=T(B[i]), header=T(H[i]), animTrigger=K("ShowPanelFast"), lama=2.5, footer=N("Tap to close"))
    for i, t in enumerate(["Resume Game", "Change Outfit", "Back to Camp", "Abandon Quest"]):
        g.objek("Tombol2", f"btn{i}", tulisan=T(t), suaraKlik=K("UI Click Soft"))


@unity("sisihan", "aset-teks-aneh", bentuk=[("lepas", dict(unity=V22, mono=False), {}), ("bundle6", dict(unity=V6, typetree=True, mono=False), dict(wadah="bundle", komp="lzma"))])
def _(g):
    a = tt("en", 130, 40)
    j = tt("ja", 130, 20)
    g.teks("Dialogue_ch1", _json.dumps({"root": [{"$type": "line", "actor": 3, "t": str(t), "fx": "camera shake small"} for t in a[:8]]}, separators=(",", ":")), a[:8], ["camera shake small"])
    g.teks("story.ink", _json.dumps({"inkVersion": 21, "root": [["^" + str(a[8]), "\n", "^" + str(a[9]), "\n", "ev", "str", "^Open the door", "/str", "/ev", {"*": "0.c-0", "flg": 20}, {"c-0": ["\n", "^" + str(a[10]), "\n", {"->": "akhir"}, {"#f": 5}]}], "done", {"akhir": ["^" + str(a[11]), "\n", "end", {"#f": 1}]}], "listDefs": {}}),
           a[8:12] + ["Open the door"])
    g.teks("Localization", "\"id\"\t\"ja\"\t\"memo\"\n" + "".join(f"\"t{i}\"\t\"{t}\"\t\"dev memo\"\n" for i, t in enumerate(j[:8])), j[:8])
    g.teks("items.txt", "\n".join(f"{i}|{n}|{d}|item_{i}.png" for i, (n, d) in enumerate(zip(("Clay Cup", "Old Letter", "Red Scarf", "Tin Whistle"), a[12:16]))), ["Clay Cup", "Old Letter", "Red Scarf", "Tin Whistle"] + a[12:16])
    g.teks("lagu", "[ar: Orkes]\n[00:12.00]" + "\n[00:16.50]".join(str(x) for x in a[16:20]), a[16:20])
    g.teks("ending", "\r\n".join(str(x) for x in a[20:28]), a[20:28])
    g.teks("ja_utf16", ("\ufeff" + "\r\n".join(str(x) for x in j[8:14])).encode("utf-16-le"), j[8:14])
    g.teks("spawn_table", "wave,enemy,delay\n" + "".join(f"{i},Goblin Archer {i % 3},{i}\n" for i in range(12)), (), [])


@unity("sisihan", "kode-menu", bentuk=[("mono", dict(unity=V22), {}), ("il2cpp", dict(unity=V22, il2cpp=True), {})])
def _(g):
    g.kode_t = ["Are you sure you want to quit?", "Your bag is full.", "Day {0}: {1} visitors came.", "You are too tired to work now.", "New high score!"]
    g.kode_k = ["Player Input Actions", "Hero Idle Breathing", "Failed to parse the story file", "Enemy Bullet Pool", "Quest log opened by player"]
    t, k = g.kode_t, g.kode_k
    g.skrip = PAKAI.replace("using UnityEngine.Events;\n", "") + f"""/*acuan*/
public static class Kotak {{ public static TextMeshProUGUI papan; public static void Tanya(string judul, Action ya) {{ papan.text = judul; }} }}
public class Menu2 : MonoBehaviour {{ public Text skor; public Animator an; List<string> antre = new List<string>();
 public void Keluar() {{ Kotak.Tanya("{t[0]}", null); }}
 void Tas(int n) {{ if (n > 9) antre.Add("{t[1]}"); skor.text = string.Format("{t[2]}", n, n * 2); }}
 string Cek(int e) {{ switch (e) {{ case 0: return "{t[3]}"; case 1: return "{t[4]}"; }} Debug.LogError("{k[2]}"); return null; }}
 void Awal() {{ new GameObject("{k[0]}"); an.Play("{k[1]}"); var o = GameObject.Find("{k[3]}"); Debug.Log("{k[4]}" + skor.text); }} }}
"""
    g.objek("Menu2", "m")


@unity("sisihan", "apk-il2cpp", bentuk=[("", dict(unity=V22, il2cpp=True), dict(apk=True, split=1 << 14))])
def _(g):
    g.skrip = PAKAI + """
[Serializable] public class Baris { public int no; public string penutur; public string naskah; public string ekspresi; }
public class Babak : ScriptableObject { public string judulBabak; public Baris[] baris; }
"""
    for b in range(3):
        g.objek("Babak", f"babak{b}", judulBabak=T(["The Empty Station", "Rain at Noon", "Letters from Home"][b]), baris=[dict(no=i, penutur=N("Mira" if i % 2 else "Hadi"), naskah=t, ekspresi=K("smile soft")) for i, t in enumerate(tt("en", 200 + b * 30, 30))])


def _rusak_file(fn):
    def f(g, gm):
        fn(gm.dir_data)
    return f


def _bundle_lain(d, nama, ubah):
    p = os.path.join(d, "StreamingAssets", "aa", "StandaloneWindows64")
    s = [x for x in os.listdir(p) if x.startswith("level0")][0]
    b = bytearray(open(os.path.join(p, s), "rb").read())
    open(os.path.join(p, nama), "wb").write(ubah(b))


def _bendera_kunci(b):
    q = b.index(b"\0", b.index(b"\0", 12) + 1) + 1 + 8 + 4 + 4
    _st.pack_into(">I", b, q, _st.unpack_from(">I", b, q)[0] | 0x1400)
    r = _rnd.Random(5)
    for i in range(q + 16, len(b)):
        b[i] = r.getrandbits(8)
    return bytes(b)


@unity("sisihan", "campur-rusak-terkunci", bentuk=[("", dict(unity=V21, typetree=True, mono=False), dict(wadah="bundle"))])
def _(g):
    g.skrip = CS_VN
    g.objek("Bab", "b", idBab=K("bab_01"), ucapan=[dict(tokohId=K("mira"), isi=t) for t in tt("en", 5, 12)])
    A = "Game_Data/StreamingAssets/aa/StandaloneWindows64/"
    return {"sesudah": [_rusak_file(lambda d: _bundle_lain(d, "putus_assets_all.bundle", lambda b: bytes(b[:len(b) * 2 // 3]))),
                        _rusak_file(lambda d: _bundle_lain(d, "kunci_assets_all.bundle", _bendera_kunci)),
                        _rusak_file(lambda d: _bundle_lain(d, "depan_assets_all.bundle", lambda b: bytes(bytes(x ^ 0xA7 ^ (i * 31 & 255) for i, x in enumerate(b[:512])) + b[512:])))],
            "terkunci": [A + "kunci_assets_all.bundle", A + "depan_assets_all.bundle"], "rusak_asli": [A + "putus_assets_all.bundle"]}


@unity("besar", "banyak-objek", bentuk=[MONO, ILC, TREE])
def _(g):
    g.skrip = CS_VN + "public class Benda : MonoBehaviour { public string idBenda; public float x; public int[] data; public string catatan; }\n"
    for b in range(12):
        g.objek("Bab", f"b{b}", idBab=K(f"bab_{b}"), ucapan=[dict(tokohId=K("mira"), isi=t) for t in tt("en", 200 * b, 200)])
    for b in range(1500):
        g.objek("Benda", f"benda{b}", file="level1", idBenda=f"bnd_{b}", x=1.5, data=list(range(40)), catatan="")


# ================================================================ akhir: dibuka sekali sesudah semua putaran selesai
@unity("akhir", "resep-toko", bentuk=[MONO, TREE, IL2, ILC] + ILC5)
def _(g):
    g.skrip = PAKAI + """
[Serializable] public class Bahan { public string name; public string description; public string spriteKey; public int harga; }
[Serializable] public class Pelanggan { public string julukan; public string[] keluhan; public string pujian; public string animasiDatang; }
public class Toko : ScriptableObject { public List<Bahan> rak; public Pelanggan[] antrean; public string papanNama; public string kategori; }
"""
    nm = ["Honey Bread", "Ginger Tea", "Plum Jam", "Oat Biscuit", "Mint Soup"]
    a = tt("en", 800, 30)
    g.objek("Toko", "toko", papanNama=T("Welcome to the corner bakery!"), kategori=K("shop_small"), rak=[dict(name=T(n), description=a[i], spriteKey=K(f"food_{i}_big"), harga=i) for i, n in enumerate(nm)],
            antrean=[dict(julukan=N("Hadi"), keluhan=a[5 + 3 * i:8 + 3 * i], pujian=a[20 + i], animasiDatang=K("walk in slowly")) for i in range(5)])


@unity("akhir", "sms-jepang", bentuk=[MONO, TREE, IL2, ILC])
def _(g):
    g.skrip = PAKAI + """
[Serializable] public class Pesan { public bool dariPemain; public string teksPesan; public string jam; public string stiker; public List<string> balasan; }
public class Obrolan : MonoBehaviour { public string kontak; public Pesan[] riwayat; public string nadaDering; }
"""
    j = tt("ja", 200, 18)
    for k in range(2):
        g.objek("Obrolan", f"c{k}", kontak=N("ミラ"), nadaDering=K("Phone Ring Short"), riwayat=[dict(dariPemain=bool(i % 2), teksPesan=t, jam="19:0%d" % i, stiker=K("cat_wave"), balasan=[T("わかった！"), T("また明日ね。")] if i == 4 else []) for i, t in enumerate(j[k * 9:k * 9 + 9])])


@unity("akhir", "aset-teks", bentuk=[("lepas", dict(unity=V21, mono=False), {}), ("bundle", dict(unity=V22, typetree=True, mono=False), dict(wadah="bundle", komp="lz4"))])
def _(g):
    a = tt("en", 840, 30)
    g.teks("letters", _json.dumps({"letters": {f"day{i}": {"from": "Mira", "content": str(t), "stamp": "blue wave stamp"} for i, t in enumerate(a[:8])}}), a[:8], ["blue wave stamp"])
    g.teks("tips_en", "\n".join(f"- {t}" for t in a[8:14]), a[8:14])
    g.teks("shop", "ItemId\tItemName\tItemDesc\tIcon\n" + "".join(f"it{i}\t{n}\t{t}\ticon_{i}\n" for i, (n, t) in enumerate(zip(("Blue Umbrella", "Pocket Radio", "Wool Gloves", "Paper Map"), a[14:18]))), [T(x) for x in ("Blue Umbrella", "Pocket Radio", "Wool Gloves", "Paper Map")] + a[14:18])
    g.teks("vn_script", "*start\n" + "".join(f"@bg room{i}\n{t}\n" for i, t in enumerate(a[18:26])) + "@end\n", a[18:26])
    g.teks("physics_layers", _json.dumps({"layers": ["Ground Layer", "Water Layer"], "matrix": [1, 0, 1]}), (), ["Ground Layer", "Water Layer"])


@unity("akhir", "kode-kasir", bentuk=[("mono", dict(unity=V22), {}), ("il2cpp", dict(unity=V22, il2cpp=True), {})])
def _(g):
    g.kode_t = ["The shop closes in five minutes.", "Thank you, please come again!", "Total: {0} coins", "Your change is wrong, look again.", "It is raining outside today."]
    g.kode_k = ["Cashier Root Canvas", "Money Pickup Loop", "Unable to open the ledger file", "Customer Queue Holder", "register opened by script"]
    t, k = g.kode_t, g.kode_k
    g.skrip = PAKAI.replace("using UnityEngine.Events;\n", "") + f"""/*acuan*/
public class Kasir : MonoBehaviour {{ public TextMeshProUGUI layar; public Text total; Queue<string> siar = new Queue<string>();
 System.Collections.IEnumerator Tutup() {{ siar.Enqueue("{t[0]}"); yield return null; layar.text = "{t[1]}"; Debug.Log("{k[4]}"); }}
 void Hitung(int n) {{ total.text = string.Format("{t[2]}", n); if (n < 0) {{ layar.SetText("{t[3]}"); throw new Exception("{k[2]}"); }} }}
 string Cuaca(bool h) {{ return h ? "{t[4]}" : ""; }}
 void Siap() {{ var a = GameObject.Find("{k[0]}"); var b = transform.Find("{k[3]}"); GetComponent<Animator>().Play("{k[1]}"); }} }}
"""
    g.objek("Kasir", "k")
