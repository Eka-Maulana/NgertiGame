"""Uji filter baris kode aset (mis. susunan potret di MonoBehaviour Unity): dikenali, dipindah ke bagian Dilewati,
tidak diterjemahkan/disuntik, dialog normal tidak ikut tersaring, dan bisa dikembalikan dari editor.
Pakai: python tests/tes_kode_aset.py <folder_kerja>"""
import os, sys, json, shutil, subprocess
R = os.path.abspath(sys.argv[1]); shutil.rmtree(R, ignore_errors=True); os.makedirs(R)
os.environ["PENERJEMAH_ROOT"] = R
os.environ["PENERJEMAH_TES"] = "1"
AKAR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, AKAR)
import penerjemah as P
P.muat_pengaturan()

CONTOH = "Queen.{q_default},BASE/HD/FC+NOSE,BASE/HD/FC/EYE>SAD,BASE/HD/FC/MOUTH>HAH,BASE/HD/FC/EXTRA-"

# 1) pengenal: baris kode dikenali, dialog/menu normal tidak
KODE = [CONTOH, "BASE/HD/FC/EYE>SAD", "BASE/HD/FC+NOSE, BASE/HD/FC/EYE>SAD", "Alice.{a_smile},BODY/ARM>UP",
        "Sprites/Chara/Queen/face_01", "img/pictures/Face_01,img/pictures/Body_01"]
TEKS = ["Hello, world!", "Yes,No", "and/or,either/or", "ON/OFF", "BGM/SE/VOICE", "HP+10,MP+5", "1/2/3", "A/B",
        "<color=red>Danger</color>", "Wait...what?!", "「こんにちは」", "Queen: I am SAD/ANGRY today.", "Score: {0}/{1}",
        "{0},{1}", "Lv.{lv}", "Ok", "???", "100/200", "Press A/B to continue", "Hi {name}, welcome!", "Ya/Tidak",
        "Mother>Father", "x>y", "女王「BASE/HD/FC」って何？", "I'll be back... 3/4 done, OK?"]
for s in KODE:
    assert P.baris_kode_aset(s), s
for s in TEKS:
    assert not P.baris_kode_aset(s), s
print("  ok: pengenal baris kode aset")

# 2) saat ekstrak: masuk dilewati.json, dialog normal tetap di bagian dialog
def entri(o, i, tl=""):
    return {"file": "bin/Data/data.unity3d", "path": f"b/{i}", "original": o, "translation": tl, "kind": "dialog"}

es = [entri(CONTOH, 1), entri("Queen: Get out of my castle!", 2), entri("BASE/HD/FC/EYE>SAD", 3)]
P.tandai_dilewati(es, P.KODE_UNITY, "UNITY")
assert es[0]["dilewati"] and es[0]["kode_aset"] and es[2]["kode_aset"]
assert not es[1].get("dilewati")
assert P.bagian_untuk(es[0], "UNITY")[0] == "dilewati.json"
assert P.bagian_untuk(es[1], "UNITY")[0].startswith("dialog/")
es[2]["bukan_kode"] = True                          # ditandai "bukan kode" di editor: tidak disaring lagi
P.tandai_dilewati(es, P.KODE_UNITY, "UNITY")
assert not es[2].get("dilewati") and not es[2].get("kode_aset")
print("  ok: ditandai saat ekstrak, 'bukan kode' dihormati")

# 3) proyek lama: baris kode yang sudah terlanjur diterjemahkan dipindah sekali, terjemahan lama disimpan
g = os.path.join(R, "GameUji")
os.makedirs(g)
with open(os.path.join(g, "0.txt"), "wb") as f:
    f.write("*start\r\n「こんにちは」\\\r\nend\r\n".encode("cp932"))
with open(os.path.join(g, "arc.nsa"), "wb") as f:
    f.write(b"\0" * 6)
pr = P.siapkan_game(g)
es = [entri(CONTOH, 1, "Ratu.{q_default},DASAR/HD/FC+HIDUNG,DASAR/HD/FC/MATA>SEDIH"),
      entri("Queen: Get out of my castle!", 2, "Ratu: Keluar dari kastilku!"),
      entri("BASE/HD/FC/EYE>SAD", 3)]
P.simpan_teks(pr, {"engine": "UNITY", "entries": es})
assert not os.path.exists(os.path.join(pr.dir_teks, "dilewati.json"))
data = P.muat_teks(pr)
d = json.load(open(os.path.join(pr.dir_teks, "dilewati.json"), encoding="utf-8"))
ids = {e["id"] for gr in d["grup"] for e in gr["entries"]}
assert ids == {"bin/Data/data.unity3d|b/1", "bin/Data/data.unity3d|b/3"}, ids
e1 = next(e for e in data["entries"] if e["path"] == "b/1")
assert e1["translation"] == CONTOH and e1["tl_sebelum_kode"].startswith("Ratu.")
assert e1["alasan_kode"] == "aset"
assert next(e for e in P.muat_teks(pr)["entries"] if e["path"] == "b/1")["alasan_kode"] == "aset"   # ikut tersimpan
e2 = next(e for e in data["entries"] if e["path"] == "b/2")
assert e2["translation"] == "Ratu: Keluar dari kastilku!" and not e2.get("dilewati")
mt = os.path.getmtime(os.path.join(pr.dir_teks, "dilewati.json"))
assert P.rapikan_kode_aset(P.muat_teks(pr)["entries"]) == 0       # sekali saja
assert os.path.getmtime(os.path.join(pr.dir_teks, "dilewati.json")) == mt
print("  ok: proyek lama dirapikan sekali, terjemahan lama disimpan")

# 4) AI/mesin melewati entri bertanda dilewati, dan Inject menulis teks asli (terjemahan = asli)
for e in data["entries"]:
    if e.get("kode_aset"):
        assert e["dilewati"] and e["translation"] == e["original"]

# 5) dikembalikan dari editor ("Bukan kode: terjemahkan") -> kembali ke bagian dialog, terjemahan lama pulih
e1.pop("dilewati"); e1.pop("kode_aset"); e1["bukan_kode"] = True
e1["translation"] = e1.pop("tl_sebelum_kode")
P.simpan_teks(pr, data)
data = P.muat_teks(pr)
e1 = next(e for e in data["entries"] if e["path"] == "b/1")
assert e1["translation"].startswith("Ratu.") and not e1.get("dilewati")
d = json.load(open(os.path.join(pr.dir_teks, "dilewati.json"), encoding="utf-8"))
assert {e["id"] for gr in d["grup"] for e in gr["entries"]} == {"bin/Data/data.unity3d|b/3"}
print("  ok: 'bukan kode' mengembalikan baris ke bagiannya")

# 6) editor: tombol & logika bolak-balik (Node)
html = open(os.path.join(AKAR, "editor.html"), encoding="utf-8").read()
assert 'id="xBukanKode"' in html and 'id="xKode"' in html and '"bukan_kode"' in html and '"tl_sebelum_kode"' in html
a = html.index('if(id==="xBukanKode")')
b = html.index('else if(id==="xBukanLain")')
blok = html[a:b]
js = ("var hasil=[];function ubahMetaEntri(i,fn){fn(E)}var i=0;var E={original:'X/Y/Z/W',translation:'X/Y/Z/W',"
      "dilewati:true,kode_aset:true,tl_sebelum_kode:'lama'};function jalan(id){" + blok + "}"
      "jalan('xBukanKode');hasil.push(JSON.stringify(E));jalan('xKode');hasil.push(JSON.stringify(E));"
      "console.log(JSON.stringify(hasil))")
try:
    out = subprocess.run(["node", "-e", js], capture_output=True, text=True, timeout=30)
    h = [json.loads(x) for x in json.loads(out.stdout)]
    assert h[0] == {"original": "X/Y/Z/W", "translation": "lama", "bukan_kode": True}, h[0]
    assert h[1] == {"original": "X/Y/Z/W", "translation": "X/Y/Z/W", "dilewati": True, "kode_aset": True,
                    "tl_sebelum_kode": "lama"}, h[1]
    print("  ok: tombol editor bolak-balik")
except FileNotFoundError:
    print("  (node tidak ada: uji tombol editor dilewati)")
print("LULUS tes_kode_aset")
