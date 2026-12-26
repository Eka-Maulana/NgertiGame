"""Uji pembacaan menyeluruh Unity: peta teks semua string, uji kemas ulang (buka-simpan-buka tanpa perubahan),
dan catatan pemeriksaan bawaan game (CRC katalog/manifest, hash, angka ukuran bundle).
Pakai: python tests/tes_baca_menyeluruh.py <folder_kerja>"""
import os, sys, json, shutil, io, contextlib, struct
R = os.path.abspath(sys.argv[1]); shutil.rmtree(R, ignore_errors=True); os.makedirs(R)
os.environ["PENERJEMAH_ROOT"] = R
os.environ["PENERJEMAH_TES"] = "1"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import penerjemah as P
P.muat_pengaturan()


def ok(m):
    print("  ok: " + m)


# ---------- 1) peta teks: semua string di typetree beserta statusnya ----------
tree = {"m_Name": "Dialog", "m_Script": {"m_PathID": 5}, "lines": [{"text": "Hello there, friend.", "id": "LINE_01"},
                                                                  {"text": "Where are you going?", "id": "LINE_02"}],
        "note": "Designer note for testing.", "sceneName": "Chapter_02", "count": 3, "blank": "1234"}
daun = P.daun_tree(tree)
assert (["lines", 0, "text"], "Hello there, friend.", "text") in daun and not any(j[0] == "m_Script" for j, *_ in daun)
peta = []
diambil = {json.dumps(["lines", 0, "text"]), json.dumps(["lines", 1, "text"])}
P.catat_tree_aset(peta, "data.unity3d::7", tree, diambil, {json.dumps(["note"])}, "DialogueData")
st = {b.split(" | ")[1]: b.split(" | ")[2] for b in peta}
assert st['t/["lines", 0, "text"]'] == "diambil" and st['t/["note"]'] == "calon AI", st
assert st['t/["lines", 0, "id"]'].startswith("dilewati") and 't/["blank"]' not in st and 't/["m_Name"]' not in st, st
assert all(b.endswith("| DialogueData") for b in peta)
n, c = P.ringkas_peta(peta)
assert n == len(peta) and c["diambil"] == 2 and c["calon AI"] == 1 and c["dilewati"] == n - 3, (n, c)
ok("peta teks mencatat semua string MonoBehaviour bertypetree: diambil, calon AI, dilewati + alasan")


# ---------- 2) uji kemas ulang ----------
class _Obj:
    def __init__(s, sf, pid, tn, raw):
        s.path_id, s.raw, s.type = pid, raw, type("T", (), {"name": tn})()
        s.assets_file = type("F", (), {"name": sf})()
    def get_raw_data(s): return s.raw
    def set_raw_data(s, b): s.raw = b


class _Env:
    rusak = False
    def __init__(s, data):
        s.objects = [_Obj(sf, pid, tn, raw) for sf, pid, tn, raw in json.loads(data.decode())]
        s.file = s
    def save(s, packer=None):
        objs = s.objects[:-1] if _Env.rusak else s.objects
        return json.dumps([(o.assets_file.name, o.path_id, o.type.name, o.raw) for o in objs]).encode()


U_tiru = type("U", (), {"load": staticmethod(lambda d: _Env(bytes(d)))})
isi = json.dumps([("CAB-a", 1, "MonoBehaviour", "satu"), ("CAB-b", 1, "TextAsset", "dua"),
                  ("CAB-b", 2, "Texture2D", "tiga")]).encode()
assert P._uji_env(U_tiru, isi) is None
_Env.rusak = True
assert "jumlah objek" in P._uji_env(U_tiru, isi)
_Env.rusak = False
game = os.path.join(R, "game")
os.makedirs(game)
open(os.path.join(game, "data.unity3d"), "wb").write(isi)


class _Src:
    daftar = [("data.unity3d", [os.path.join(game, "data.unity3d")])]
    def bagian_bersih(s, b): return b


class _Pr:
    root = folder = game
    kerja = os.path.join(R, "kerja")
    def cadangkan(s, p): return p


lama_u = P.unitypy
P.unitypy = lambda: U_tiru
try:
    with contextlib.redirect_stdout(io.StringIO()) as out:
        assert P.uji_kemas_ulang_unity(_Pr(), _Src(), ["data.unity3d"]) == {}
    assert "1 file aset berisi teks bisa dibuka-simpan" in out.getvalue(), out.getvalue()
    _Env.rusak = True
    with contextlib.redirect_stdout(io.StringIO()) as out:
        g = P.uji_kemas_ulang_unity(_Pr(), _Src(), ["data.unity3d"])
    assert "data.unity3d" in g and "TIDAK" in out.getvalue(), (g, out.getvalue())
finally:
    _Env.rusak = False
    P.unitypy = lama_u
ok("uji kemas ulang: file aset dibuka-simpan-buka tanpa perubahan; objek hilang/berubah dilaporkan")

# ---------- 3) pemeriksaan bawaan game ----------
g2 = os.path.join(R, "game2")
os.makedirs(os.path.join(g2, "aa", "Android"))
os.makedirs(os.path.join(g2, "rh2"))
open(os.path.join(g2, "aa", "catalog.json"), "w").write("{}")
open(os.path.join(g2, "aa", "catalog.hash"), "w").write("abc")
bnd = os.path.join(g2, "rh2", "big.bundle")
with open(bnd, "wb") as f:
    f.write(b"UnityFS\0" + b"\0" * (4 * 2 ** 20))
ukuran = os.path.getsize(bnd)
open(bnd + ".manifest", "w").write("ManifestFileVersion: 0\nCRC: 12345\n")
open(os.path.join(g2, "info.json"), "w").write('{"bundleSize": %d}' % ukuran)


class _Pr2:
    root = folder = g2
    kerja = os.path.join(R, "kerja2")


with contextlib.redirect_stdout(io.StringIO()) as out:
    temuan = P.cek_integritas_unity(_Pr2(), None)
teks = "\n".join(temuan)
assert "catalog.json" in teks and "big.bundle.manifest" in teks and "catalog.hash" in teks, teks
assert f"({ukuran} byte) tercatat di: info.json" in teks, teks
assert os.path.isfile(os.path.join(_Pr2.kerja, "integritas.txt"))
assert P.cari_rujukan_ukuran(_Pr2(), None, [ukuran + 1])[ukuran + 1] == []
ok("pemeriksaan bawaan game dicatat: CRC katalog & manifest, hash, angka ukuran bundle di data game")

# ---------- 4) inti bersama engine lain: peta cakupan dari data mentah ----------
g3 = os.path.join(R, "game3")
os.makedirs(os.path.join(g3, "data"))
skrip = ("\x00\x01Hello traveler, welcome to our village.\x00\x02".encode()
         + "The old bridge was washed away last night.\x00".encode()
         + "\u3053\u3093\u306b\u3061\u306f\u3001\u5143\u6c17\u3067\u3059\u304b".encode("cp932") + b"\x00"
         + "Where did you put the key?".encode("utf-16-le") + b"\x00\x00" + b"img/bg_01.png\x00")
open(os.path.join(g3, "data", "script.dat"), "wb").write(skrip)
open(os.path.join(g3, "data", "pic.png"), "wb").write(b"\x89PNG" + b"Hello traveler, this is inside a picture." * 3)
open(os.path.join(g3, "data", "padat.arc"), "wb").write(os.urandom(2 ** 20 + 10))


class _Pr3:
    engine = "GODOT"
    folder = root = g3
    kerja = os.path.join(R, "kerja3")
    asli = os.path.join(R, "asli3")


es3 = [{"original": "Hello traveler, welcome to our village."}, {"original": "Where did you put the key?"}]
with contextlib.redirect_stdout(io.StringIO()) as out:
    hasil3 = P.peta_cakupan_umum(_Pr3(), es3)
assert hasil3 == (4, 2, 2), (hasil3, out.getvalue())
isi3 = open(os.path.join(_Pr3.kerja, "cakupan_teks.txt"), encoding="utf-8").read()
assert "The old bridge was washed away last night." in isi3 and "padat.arc" in isi3 and "pic.png" not in isi3, isi3
assert "\u3053\u3093\u306b\u3061\u306f" in isi3, isi3
assert "1 file terkompresi" in out.getvalue(), out.getvalue()
_Pr3.engine = "UNITY"
assert P.peta_cakupan_umum(_Pr3(), es3) is None
ok("inti bersama: semua file game dibaca (UTF-8/UTF-16/Shift-JIS), kalimat yang belum diambil dan file terkompresi dicatat")

# ---------- 5) inti bersama: hash/ukuran berkas yang berubah di berkas indeks ----------
import hashlib
g4 = os.path.join(R, "game4")
asli4 = os.path.join(R, "asli4")
os.makedirs(os.path.join(g4, "data"))
os.makedirs(os.path.join(asli4, "data"))
lama4 = b"A" * 150000
baru4 = b"B" * 150123
open(os.path.join(asli4, "data", "story.pak"), "wb").write(lama4)
open(os.path.join(g4, "data", "story.pak"), "wb").write(baru4)
md5l, md5b = hashlib.md5(lama4).hexdigest(), hashlib.md5(baru4).hexdigest()
open(os.path.join(g4, "files.json"), "w").write('{"story.pak": {"md5": "%s", "size": 150000}, "n": 1500000}' % md5l.upper())


class _Pr4:
    engine = "KIRIKIRI"
    folder = root = g4
    kerja = os.path.join(R, "kerja4")
    asli = asli4
    def _dest(s, p): return os.path.join(asli4, os.path.relpath(p, g4))
    def cadangkan(s, p):
        d = s._dest(p)
        if not os.path.exists(d):
            os.makedirs(os.path.dirname(d), exist_ok=True)
            shutil.copyfile(p, d)
        return d


with contextlib.redirect_stdout(io.StringIO()):
    assert P.perbarui_integritas_umum(_Pr4()) == 1
assert open(os.path.join(g4, "files.json")).read() == \
    '{"story.pak": {"md5": "%s", "size": 150123}, "n": 1500000}' % md5b.upper()
assert os.path.exists(os.path.join(asli4, "files.json"))       # berkas indeks dicadangkan sebelum diubah
ok("inti bersama: hash MD5/SHA dan ukuran berkas asli di berkas indeks diganti ke milik berkas baru")
print("LULUS tes_baca_menyeluruh")
