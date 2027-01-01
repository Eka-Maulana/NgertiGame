"""Uji AI pemilah teks per jalur field (Unity & Godot) + kamus jangan diterjemahkan + uji muat setelah Inject.
AI ditiru (tanpa internet): penilai pertama dan kedua menjawab dari tabel di bawah.
Pakai: python tests/tes_ai_pilah.py <folder_kerja>"""
import os, sys, json, shutil
R = os.path.abspath(sys.argv[1]); shutil.rmtree(R, ignore_errors=True); os.makedirs(R)
os.environ["PENERJEMAH_ROOT"] = R
os.environ["PENERJEMAH_TES"] = "1"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import penerjemah as P
P.muat_pengaturan()


def ok(m):
    print("  ok: " + m)


# ---------- kunci kelompok ----------
K = P.unity_kunci_field
assert K({"file": "a::1", "path": 't/["lines", 3, "text"]', "kelas": "DialogueData"}) == "DialogueData:lines[].text"
assert K({"file": "a::1", "path": 't/["m_text"]'}) == "MonoBehaviour:m_text"
assert K({"file": "a::1", "path": "b/88", "field": "quests[2].desc", "kelas": "Quest"}) == "Quest:quests[].desc"
assert K({"file": "a::1", "path": "b/88", "kelas": "Quest"}) is None                     # biner tanpa nama field
assert K({"file": "a::1", "path": "b/88", "field": "m_text", "kelas": "TextMeshProUGUI"}) is None   # teks UI
assert K({"file": "a::1", "path": 't/["mSource"]', "grup": "I2 Localization [en]"}) is None
assert K({"file": "a::lit", "path": "7"}) is None and K({"file": "data.json", "path": "c/12"}) is None
assert K({"file": "a::1", "path": "b/4", "field": "x", "vn": 1}) is None
ok("kunci kelompok per jalur field; tabel lokalisasi, skrip VN, teks UI & teks kode tidak dinilai")

# ---------- keputusan dua penilai ----------
D = P.putuskan_kelompok
assert D(("kalimat", 95, "m1"), None, "calon", 80) == "ambil"
assert D(("kalimat", 60, "m1"), None, "calon", 80) is None                     # minta penilai kedua
assert D(("kalimat", 60, "m1"), ("kalimat", 70, "m2"), "calon", 80) == "ambil"
assert D(("kalimat", 60, "m1"), ("teknis", 70, "m2"), "calon", 80) == "ragu"
assert D(("nama", 99, "m1"), ("nama", 99, "m2"), "calon", 80) == "ragu"        # nama tidak ditambah otomatis
assert D(("teknis", 90, "m1"), None, "calon", 80) == "lewati"
assert D(None, None, "calon", 80) == "ragu" and D(None, None, "diambil", 80) == "tetap"
assert D(("ui", 50, "m1"), None, "diambil", 80) == "tetap"
assert D(("teknis", 99, "m1"), None, "diambil", 80) is None                    # buang teks lama: wajib dua penilai
assert D(("teknis", 99, "m1"), ("teknis", 60, "m2"), "diambil", 80) == "lewati"
assert D(("teknis", 99, "m1"), ("kalimat", 60, "m2"), "diambil", 80) == "tetap"
ok("calon diambil bila yakin/dua model sepakat; teks lama dibuang hanya bila dua model sepakat teknis; ragu = aman")

# ---------- penilai AI tiruan ----------
J1 = {"Dlg:lines[].text": ("kalimat", 95), "Dlg:lines[].id": ("teknis", 90), "Dlg:lines[].mood": ("teknis", 85),
      "Quest:list[].desc": ("kalimat", 92), "Quest:note": ("kalimat", 60), "Quest:anim": ("ui", 70),
      "Npc:speaker": ("nama", 95), "Quest:cmd": ("teknis", 95)}
J2 = {"Dlg:lines[].id": ("teknis", 80), "Dlg:lines[].mood": ("kalimat", 55), "Quest:note": ("kalimat", 75),
      "Quest:anim": ("teknis", 60)}
PANGGIL = []


def ai_tiruan(prompt, sistem=None, suhu=0.3, baris=1, hindari=None, **kw):
    kedua = bool(hindari)
    PANGGIL.append((kedua, prompt))
    out = []
    for b in prompt.splitlines():
        if "|" in b and b[:1].isdigit():
            no, kunci = b.split("|")[0].strip(), b.split("|")[1].strip()
            j = (J2 if kedua else J1).get(kunci)
            if j:
                out.append(f"{no}|{j[0]}|{j[1]}")
    return "\n".join(out), ("model-b" if kedua else "model-a"), "OK"


P.panggil_ai = ai_tiruan


def e(rel, pid, path, ori, kelas, field=None, calon=False):
    x = P.entri(f"{rel}::{pid}", path, ori, "dialog")
    x["kelas"] = kelas
    if field:
        x["field"] = field
    if calon:
        x["ai_kunci"] = P.unity_kunci_field(x)
    return x


def susun():
    lama = []
    for i in range(6):
        lama.append(e("level1", 10, f't/["lines", {i}, "text"]', f"Hello there number {i}.", "Dlg"))
        lama.append(e("level1", 10, f't/["lines", {i}, "id"]', f"line id {i}", "Dlg"))
        lama.append(e("level1", 10, f't/["lines", {i}, "mood"]', f"very happy {i}", "Dlg"))
    lama.append(e("level1", 11, "c/5", "TextAsset kept", "x"))                  # tanpa kunci: tidak disentuh
    calon = [e("level1", 20, f'b/{40 + i}', f"Find the {i} lost cats in town", "Quest", f"list[{i}].desc", True)
             for i in range(4)]
    calon.append(e("level1", 20, "b/90", "Go to the bakery today", "Quest", "note", True))
    calon.append(e("level1", 20, "b/91", "Assets/Art/x.png", "Quest", "desc", True))   # pencilan di kelompok kalimat
    calon.append(e("level1", 20, "b/92", "idle loop", "Quest", "anim", True))
    calon.append(e("level1", 21, 't/["speaker"]', "Old Man", "Npc", calon=True))
    calon.append(e("level1", 20, "b/95", "goto scene two", "Quest", "cmd", True))
    for x in calon:
        assert x["ai_kunci"], x
    calon[5]["ai_kunci"] = "Quest:list[].desc"                                          # pencilan ikut kelompok desc
    return lama, calon


pr = P.Proyek(os.path.join(R, "GameA"))
pr.engine = "UNITY"
os.makedirs(pr.kerja, exist_ok=True)
lama, calon = susun()
hasil = P.unity_ai_pilah(pr, lama, calon)
asli = {x["original"] for x in hasil}
assert all(f"Hello there number {i}." in asli for i in range(6))
assert not any(o.startswith("line id") for o in asli), "id dibuang (dua penilai teknis)"
assert all(f"very happy {i}" in asli for i in range(6)), "penilai kedua tidak setuju: tetap diambil"
assert "TextAsset kept" in asli
assert all(f"Find the {i} lost cats in town" in asli for i in range(4)), "kalimat yakin dari field baru diambil"
assert "Go to the bakery today" in asli, "dua model sepakat kalimat"
assert "Assets/Art/x.png" not in asli, "pencilan jalur file tidak ikut"
assert "idle loop" not in asli and "Old Man" not in asli and "goto scene two" not in asli
assert all(x.get("ai_pilah") for x in hasil if x["file"].endswith("::20"))
assert all(P.kunci_ai(x) or x["file"].endswith("::11") for x in hasil)
n_awal = len(PANGGIL)
assert n_awal == 2 and PANGGIL[1][0], "satu panggilan penilai pertama + satu panggilan penilai kedua"
assert "Dlg:lines[].text" not in PANGGIL[1][1], "kelompok yakin tidak dikirim ke penilai kedua"
ok("teks lama teknis dibuang, kalimat field baru ditambah, nama/ragu dilewati, pencilan disaring")

kel = open(os.path.join(pr.kerja, "ai_pilah_kelompok.txt"), encoding="utf-8").read()
assert "lewati | ai | diambil | 6 | teknis 90% (model-a) | teknis 80% (model-b) | Dlg:lines[].id" in kel, kel
jt = open(P.file_jangan_terjemah(pr), encoding="utf-8").read()
assert "field: Dlg:lines[].id" in jt and "field: Quest:cmd" in jt and "field: Dlg:lines[].mood" not in jt
assert P.AWAL_JT in jt and P.AKHIR_JT in jt
bersama = open(P.file_jangan_terjemah_bersama(), encoding="utf-8").read()
assert "field: Dlg:lines[].id" in bersama and "field: Quest:cmd" not in bersama, "hanya yang disepakati dua model"
pust = json.load(open(P.file_pustaka_field(), encoding="utf-8"))
assert pust["Dlg:lines[].id"]["keputusan"] == "lewati"
ok("field teknis masuk kamus jangan diterjemahkan (per game; disepakati dua model juga kamus bersama)")

# ambil teks lagi: keputusan dari cache, tanpa panggil AI, hasil sama
lama, calon = susun()
hasil2 = P.unity_ai_pilah(pr, lama, calon)
assert len(PANGGIL) == n_awal and sorted(x["original"] for x in hasil2) == sorted(asli)
ok("Ambil teks berikutnya memakai keputusan tersimpan (tanpa kuota AI)")

# pengguna menghapus baris otomatis dari kamus -> field itu dipakai lagi dan tidak ditulis ulang
teks = open(P.file_jangan_terjemah(pr), encoding="utf-8").read().replace("field: Quest:cmd\n", "")
P.simpan_jangan_terjemah(P.file_jangan_terjemah(pr), teks)
lama, calon = susun()
hasil3 = P.unity_ai_pilah(pr, lama, calon)
assert "goto scene two" in {x["original"] for x in hasil3}
assert "field: Quest:cmd" not in open(P.file_jangan_terjemah(pr), encoding="utf-8").read()
assert len(PANGGIL) == n_awal
ok("baris otomatis yang dihapus pengguna dihormati dan tidak ditulis lagi")

# game lain: keputusan pustaka bersama dipakai tanpa AI
pr2 = P.Proyek(os.path.join(R, "GameB"))
pr2.engine = "UNITY"
os.makedirs(pr2.kerja, exist_ok=True)
J1.clear()
J2.clear()
b = [e("x", 1, f't/["lines", {i}, "id"]', f"nid {i}", "Dlg") for i in range(3)]
b += [e("x", 1, f't/["lines", {i}, "text"]', f"Hi {i} friend", "Dlg") for i in range(3)]
hb = P.unity_ai_pilah(pr2, b, [])
assert {x["original"] for x in hb} == {f"Hi {i} friend" for i in range(3)}, "kamus bersama: field id dilewati"
ok("kamus bersama berlaku untuk game lain")

# AI tidak tersedia -> hasil sama dengan aturan lama, calon tidak diambil
pr3 = P.Proyek(os.path.join(R, "GameC"))
pr3.engine = "UNITY"
os.makedirs(pr3.kerja, exist_ok=True)
P.panggil_ai = lambda *a, **k: (None, None, "HABIS")
lama, calon = susun()
for x in lama:
    x["kelas"] = "Lain" + x["kelas"]                                           # bukan kunci pustaka
h4 = P.unity_ai_pilah(pr3, lama, calon)
assert [x["original"] for x in h4] == [x["original"] for x in lama]
assert not json.load(open(P.file_ai_pilah(pr3), encoding="utf-8"))["kelompok"], "tanpa jawaban: tidak disimpan"
P.panggil_ai = ai_tiruan
ok("tanpa AI: hasil sama persis dengan aturan lama, field baru tidak diambil")

# ---------- kamus jangan diterjemahkan (semua engine) ----------
n, salah = P.periksa_jangan_terjemah("# catatan\nSE_01\n/^BGM_\\d+$/\nfield: A:b\n/[rusak/\n")
assert n == 3 and salah == ["/[rusak/"], (n, salah)
prm = P.Proyek(os.path.join(R, "GameMV"))
prm.engine = "MV"
os.makedirs(prm.kerja, exist_ok=True)
P.simpan_jangan_terjemah(P.file_jangan_terjemah(prm), "SE_01\n/^BGM_\\d+$/\n")
es = [P.entri("a.json", str(i), t) for i, t in enumerate(["SE_01", "BGM_12", "Halo semua", "SE_01x"])]
sisa, nb = P.saring_jangan_terjemah(prm, es)
assert nb == 2 and [x["original"] for x in sisa] == ["Halo semua", "SE_01x"]
f = os.path.join(R, "jt_uji.txt")
assert P.tambah_jangan_terjemah(f, [("field: A:b", "cth")]) == 1
assert P.tambah_jangan_terjemah(f, [("field: A:b", "cth"), ("XYZ", "")]) == 1
t = open(f, encoding="utf-8").read()
assert t.count("field: A:b") == 1 and t.index("XYZ") < t.index(P.AKHIR_JT)
ok("kamus: teks persis & regex disaring saat Ambil teks; baris otomatis tidak ganda")

# ---------- calon dari typetree & MonoBehaviour biner ----------
tree = {"m_Name": "Q", "lines": [{"text": "Hello friend", "note": "Bring two apples home", "id": "q_01",
                                   "path": "Assets/q.png", "sfx": "door open"}]}
diambil = {json.dumps(["lines", 0, "text"])}
c = P.calon_tree(tree, diambil)
assert [x[1] for x in c] == ["Bring two apples home", "door open"], c
cal = []
P.mb_entri_bernama("f::1", ([(8, 8, "Bring the key back", "items[0].lore"), (40, 40, "abc_def", "items[0].code")], []),
                   (), None, cal)
assert cal == [("b/8", "Bring the key back", "items[0].lore")], cal
ok("string di field yang tidak diambil dikumpulkan sebagai calon (id/jalur tidak)")

# [SerializeReference] (perintah skrip Naninovel 1.19+): kelas objek masuk kunci, jadi dialog dan goto terpisah
tree_n = {"m_Name": "Bab1", "references": {"version": 2, "RefIds": [
    {"rid": 1, "type": {"class": "PrintText", "ns": "Naninovel.Commands", "asm": "Elringus.Naninovel.Runtime"},
     "data": {"Text": {"value": "Proceed to the next room"}}},
    {"rid": 2, "type": {"class": "Goto", "ns": "Naninovel.Commands", "asm": "Elringus.Naninovel.Runtime"},
     "data": {"Path": {"value": "H scene third meetup"}}}]}}
kn = {P.kunci_tree("Script", tree_n, j) for j, _ in P.calon_tree(tree_n, set())}
assert kn == {"Script:references.RefIds[PrintText].data.Text.value", "Script:references.RefIds[Goto].data.Path.value"}, kn
assert P.kunci_tree("", {"a": [{"b": "x"}]}, ["a", 0, "b"]) == "MonoBehaviour:a[].b"
ok("SerializeReference: kelas perintah masuk kunci kelompok (PrintText terpisah dari Goto)")

# ---------- uji muat setelah Inject + batal otomatis ----------
game = os.path.join(R, "GameA")
os.makedirs(os.path.join(game, "Data"), exist_ok=True)
pa, pb = os.path.join(game, "Data", "level1"), os.path.join(game, "Data", "level2")
for p_, isi in ((pa, b"TERJEMAHAN"), (pb, b"TERJEMAHAN")):
    open(p_, "wb").write(isi)
    os.makedirs(os.path.dirname(pr._dest(p_)), exist_ok=True)
    open(pr._dest(p_), "wb").write(b"ASLI")


class Sumber:
    def __init__(self, pr):
        self.daftar = [("Data/level1", [pa]), ("Data/level2", [pb])]


P.UnitySumber = Sumber
P.unity_uji_muat_berkas = lambda pr, bagian, rel, objek: "ValueError: rusak" if rel == "Data/level1" else None
es = [dict(P.entri("Data/level1::20", "b/40", "Find cats"), translation="Cari kucing", ai_pilah="Quest:list[].desc"),
      dict(P.entri("Data/level1::10", 't/["lines", 0, "text"]', "Hello"), translation="Halo"),
      dict(P.entri("Data/level2::5", 't/["x"]', "Go home now"), translation="Pulang", ai_pilah="Npc:x"),
      dict(P.entri("Data/level2::6", 't/["y"]', "Hey"), translation="Hei")]
lap = P.Laporan()
ulang = []
nb, lolos = P.unity_uji_muat(pr, es, lap, lambda xs, lp: ulang.append([x["original"] for x in xs]))
assert nb == 1 and lolos == {"Npc:x"}, (nb, lolos)
assert ulang == [["Hello"]], "file gagal disuntik ulang tanpa kelompok AI"
assert open(pa, "rb").read() == b"ASLI" and open(pb, "rb").read() == b"TERJEMAHAN"
assert any("uji muat gagal" in x[2] for x in lap.dilewati)
c = json.load(open(P.file_ai_pilah(pr), encoding="utf-8"))["kelompok"]["Quest:list[].desc"]
assert c["keputusan"] == "lewati" and c["sumber"] == "uji_muat"
assert "field: Quest:list[].desc" in open(P.file_jangan_terjemah(pr), encoding="utf-8").read()
assert P.pustaka_terbukti(pr, lolos) == 1
assert json.load(open(P.file_pustaka_field(), encoding="utf-8"))["Npc:x"]["keputusan"] == "ambil"
ok("uji muat gagal -> kelompok AI dibatalkan dari salinan asli + masuk kamus; yang lolos jadi pustaka terbukti")

r = P.ai_pilah_ringkas(pr)
assert r["jumlah"] >= 5 and r["kelompok"][0]["keputusan"] == "ambil"
assert P.ai_pilah_lupakan(pr) and not os.path.exists(P.file_ai_pilah(pr))
ok("ringkasan keputusan untuk aplikasi + nilai ulang")

# ---------- alur Ambil teks Unity (lingkungan aset tiruan, tanpa UnityPy) ----------
class Tipe:
    def __init__(self, n):
        self.name = n


class Obj:
    def __init__(self, pid, tree):
        self.path_id, self.type, self._t = pid, Tipe("MonoBehaviour"), tree

    def read_typetree(self):
        return self._t


class Env:
    objects = [Obj(1, {"m_Name": "Bab1", "m_Script": {"m_FileID": 0, "m_PathID": 9},
                       "lines": [{"text": "Hello there friend", "voice": "vo_line_one take", "lore": "An old tale of kings"},
                                 {"text": "See you tomorrow", "voice": "vo_line_two take", "lore": "The river runs east"}]})]


prU = P.Proyek(os.path.join(R, "GameU"))
prU.engine = "UNITY"
os.makedirs(prU.kerja, exist_ok=True)
prU.root = os.path.join(R, "GameU", "Data")
os.makedirs(prU.root, exist_ok=True)


class SumberU:
    def __init__(self, pr, bersih=True):
        self.daftar = [("level1", [os.path.join(prU.root, "level1")])]

    def bagian_bersih(self, b):
        return b


for nama, f in (("unitypy", lambda: None), ("UnitySumber", SumberU), ("xor_buka", lambda d, *a: d),
                ("webgl_buka", lambda d: (d, None)), ("_env_dari", lambda d: Env()), ("_gabung", lambda b: b"x"),
                ("bundle_punya_teks", lambda p: True), ("mono_ekstrak", lambda pr: []),
                ("uitk_ekstrak_lepas", lambda pr: []), ("sa_ekstrak", lambda pr: []), ("yaml_ekstrak", lambda pr: []),
                ("kelas_tree", lambda obj, tree: "BabScript")):
    setattr(P, nama, f)
J1.clear()
J2.clear()
J1.update({"BabScript:lines[].text": ("kalimat", 97), "BabScript:lines[].lore": ("kalimat", 93),
           "BabScript:lines[].voice": ("teknis", 96)})
P.SET["unity_lewati_bundle_tanpa_teks"] = False
P.SET["unity_pilah_lokal"] = False                       # yang diuji di sini pilihan AI, bukan penilaian lokal
hasilU = P.unity_ekstrak(prU)
ori = sorted(x["original"] for x in hasilU)
assert ori == ["An old tale of kings", "Hello there friend", "See you tomorrow", "The river runs east"], ori
assert all(x.get("kelas") == "BabScript" for x in hasilU)
assert {x.get("ai_pilah") for x in hasilU} == {None, "BabScript:lines[].lore"}
P.SET["ai_pilah"] = False
assert sorted(x["original"] for x in P.unity_ekstrak(prU)) == ["Hello there friend", "See you tomorrow"]
P.SET["ai_pilah"] = True
ok("Ambil teks Unity: field 'lore' ditambah AI, 'voice' (teknis) tidak; dimatikan = seperti dulu")

# ---------- Godot: resource teks (.tscn / .tres) di folder lepas ----------
g = os.path.join(R, "GameGd")
os.makedirs(os.path.join(g, "scenes"))
os.makedirs(os.path.join(g, "data"))
open(os.path.join(g, "project.binary"), "wb").write(b"ECFG\0\0\0\0")
MENU = """[gd_scene load_steps=2 format=3]

[node name="Root" type="Control"]

[node name="Title" type="Label" parent="."]
text = "Welcome to the village"

[node name="Npc" type="Node2D" parent="."]
anim_name = "walk cycle left"
metadata/bio = "A quiet farmer who loves rain"
"""
QUEST = """[gd_resource type="Resource" script_class="QuestData" load_steps=2 format=3]

[resource]
title_key = "quest_01"
summary = "Bring three apples to the mayor"
lines = {"hint": "Look near the old well", "sfx": "door creak loud"}
"""
open(os.path.join(g, "scenes", "menu.tscn"), "w", encoding="utf-8").write(MENU)
open(os.path.join(g, "data", "quest.tres"), "w", encoding="utf-8").write(QUEST)
kunci = {x[3] for x in P.gd_tscn_semua(QUEST)} | {x[3] for x in P.gd_tscn_semua(MENU)}
assert {"Godot:QuestData:summary", "Godot:QuestData:lines.hint", "Godot:Label:text", "Godot:Node2D:anim_name",
        "Godot:Node2D:metadata/bio"} <= kunci, kunci
prg = P.Proyek(g)
prg.engine, prg.root, prg.kemasan = "GODOT", g, None
J1.clear()
J2.clear()
J1.update({"Godot:Label:text": ("ui", 95), "Godot:QuestData:summary": ("kalimat", 96),
           "Godot:QuestData:lines.hint": ("kalimat", 90), "Godot:Node2D:metadata/bio": ("kalimat", 94),
           "Godot:Node2D:anim_name": ("teknis", 97), "Godot:QuestData:lines.sfx": ("teknis", 70)})
J2.update({"Godot:QuestData:lines.sfx": ("teknis", 80)})
PANGGIL.clear()
es = P.godot_ekstrak(prg)
ori = {x["original"]: x for x in es}
assert set(ori) == {"Welcome to the village", "Bring three apples to the mayor", "Look near the old well",
                    "A quiet farmer who loves rain"}, set(ori)
assert ori["A quiet farmer who loves rain"].get("ai_pilah") == "Godot:Node2D:metadata/bio"
assert any("Godot" in p for _, p in PANGGIL)
jt_g = open(P.file_jangan_terjemah(prg), encoding="utf-8").read()
assert "field: Godot:Node2D:anim_name" in jt_g and "field: Godot:QuestData:lines.sfx" in jt_g
ok("Godot: properti kalimat ditambah AI (metadata/bio), properti teknis (anim_name, sfx) masuk kamus")

tl = {"Welcome to the village": "Selamat datang di desa", "Bring three apples to the mayor": "Bawa tiga apel ke wali kota",
      "Look near the old well": "Cari di dekat sumur tua", "A quiet farmer who loves rain": "Petani pendiam pencinta hujan"}
for x in es:
    x["translation"] = tl[x["original"]]
lap = P.Laporan()
n = P.godot_inject(prg, es, lap)
menu = open(os.path.join(g, "scenes", "menu.tscn"), encoding="utf-8").read()
assert n == 2 and "Petani pendiam pencinta hujan" in menu and "Selamat datang di desa" in menu, menu
assert 'anim_name = "walk cycle left"' in menu
assert json.load(open(P.file_pustaka_field(), encoding="utf-8"))["Godot:Node2D:metadata/bio"]["keputusan"] == "ambil"
ok("Godot Inject: teks tambahan AI masuk, lolos uji muat, jadi pustaka terbukti")

# uji muat gagal hanya bila ada teks AI -> file tetap ditulis tanpa kelompok AI
for p_, isi in (("scenes/menu.tscn", MENU), ("data/quest.tres", QUEST)):
    open(os.path.join(g, *p_.split("/")), "w", encoding="utf-8").write(isi)
asli_bangun = P._gd_bangun


def bangun_rusak(rel, data, daftar, lap, tabel, *lagi):
    if any(e.get("ai_pilah") for e, _ in daftar):
        raise ValueError("uji muat: tiruan rusak")
    return asli_bangun(rel, data, daftar, lap, tabel, *lagi)


P._gd_bangun = bangun_rusak
lap = P.Laporan()
P.godot_inject(prg, es, lap)
P._gd_bangun = asli_bangun
menu = open(os.path.join(g, "scenes", "menu.tscn"), encoding="utf-8").read()
assert "Selamat datang di desa" in menu and "A quiet farmer who loves rain" in menu, menu
assert any("kelompok AI dibatalkan" in x[2] for x in lap.dilewati)
c = json.load(open(P.file_ai_pilah(prg), encoding="utf-8"))["kelompok"]["Godot:Node2D:metadata/bio"]
assert c["keputusan"] == "lewati" and c["sumber"] == "uji_muat"
ok("Godot: uji muat gagal -> kelompok AI dibatalkan, terjemahan lain di file yang sama tetap masuk")

# kamus berlaku saat Inject Godot juga
P.simpan_jangan_terjemah(P.file_jangan_terjemah(prg), "Welcome to the village\n")
open(os.path.join(g, "scenes", "menu.tscn"), "w", encoding="utf-8").write(MENU)
lap = P.Laporan()
P.godot_inject(prg, [x for x in es if x["file"] == "scenes/menu.tscn"], lap)
assert "Welcome to the village" in open(os.path.join(g, "scenes", "menu.tscn"), encoding="utf-8").read()
assert any("kamus jangan diterjemahkan" in x[2] for x in lap.dilewati)
ok("Godot Inject: teks di kamus jangan diterjemahkan diblokir")

# Godot biner: PackedScene + resource lain (struktur tiruan seperti hasil GdRes)
class RsTiruan:
    def __init__(self, res):
        self.res = res


def sv(t, a):
    return ("s", t, 0, a + len(t), a)


bundled = ("dict", [(("s", "names"), ("sarr", [sv("Npc", 0), sv("Label", 0), sv("text", 0), sv("anim", 0)])),
                    (("s", "variants"), ("arr", [sv("Hello friend", 10), sv("walk loop", 40)])),
                    (("s", "nodes"), ("ints", [-1, -1, 1, 0, -1, 2, 2, 0, 3, 1, 0])),
                    (("s", "node_count"), ("int", 1))])
rs_s = RsTiruan([("PackedScene", [("_bundled", bundled)], "")])
assert P.gd_scene_semua(rs_s) == [(10, 22, "Hello friend", "Godot:Label:text"), (40, 49, "walk loop", "Godot:Label:anim")]
rs_r = RsTiruan([("QuestData", [("script", sv("res://q.gd", 0)), ("summary", sv("Bring it home", 1)),
                                ("data", ("dict", [(("s", "hint"), sv("Near the well", 30))])),
                                ("tags", ("sarr", [sv("red fox", 50)]))], "")])
assert [x[3] for x in P.gd_res_semua(rs_r)] == ["Godot:QuestData:summary", "Godot:QuestData:data.hint",
                                              "Godot:QuestData:tags[]"]
ok("Godot biner: semua string scene/resource dengan kunci Godot:Tipe:properti (script tidak ikut)")

# ---------- bahasa asal Jepang: label Latin bukan bahasa sumber ----------
for t in ("Q.SAVE", "SETTINGS", "Extra Large", "Default", "EXTERNAL SCRIPTS"):
    assert P.jelas_bukan_sumber(t, "Jepang"), t
    assert not P.jelas_bukan_sumber(t, "Inggris"), t
assert not P.jelas_bukan_sumber("セーブ", "Jepang") and not P.jelas_bukan_sumber("OKボタン", "Jepang")
assert P.jelas_bukan_sumber("설정", "Jepang") and not P.jelas_bukan_sumber("설정", "Korea")
ok("bahasa asal Jepang/Korea/Mandarin: teks hanya huruf Latin dianggap bahasa lain (Q.SAVE, Extra Large)")

# ---------- Cek mutu: pilih banyak -> biarkan asli / terjemahkan ulang ----------
prk = P.Proyek(os.path.join(R, "GamePilih"))
prk.engine = "MV"
es = [dict(P.entri("data/System.json", f"p{i}", t), translation=tl, kind="ui", id=f"x{i}")
      for i, (t, tl) in enumerate([("Q.SAVE", "CEPAT"), ("Extra Large", "San"), ("こんにちは", "Halo")])]
P.simpan_teks(prk, {"engine": "MV", "varian": "", "entries": es})
r = P.biarkan_asli_pilihan(prk, ["x0", "x1"])
assert r == {"baris": 2, "kamus": 2}, r
d = P.muat_entries(prk)["entries"]
byid = {e["id"]: e for e in d}
assert byid["x0"]["translation"] == "Q.SAVE" and byid["x0"]["tanda"] == "kunci" and byid["x2"]["translation"] == "Halo"
kam = open(P.file_jangan_terjemah(prk), encoding="utf-8").read()
assert "Q.SAVE" in kam and "Extra Large" in kam
dipanggil = []
asli_terjemah = P.terjemah
P.terjemah = lambda pr, paksa=None, alasan=None: dipanggil.append(sorted(paksa))
assert P.ulang_pilihan(prk, ["x2", "tidak-ada"]) == 1
P.terjemah = asli_terjemah
assert dipanggil == [[[e["id"] for e in d].index("x2")]], dipanggil
ok("Cek mutu pilih banyak: biarkan asli (+kamus) dan terjemahkan ulang hanya baris terpilih")

# ---------- path_id sama di dua file serial dalam satu bundle (penyebab force close game RH2) ----------
class SF:
    def __init__(self, n):
        self.name = n


class TaObj:
    def __init__(self, pid, sf, teks):
        self.path_id, self.assets_file, self.type = pid, SF(sf), Tipe("TextAsset")
        self.raw = b"TA:" + teks.encode()
        self.m_Script = teks

    def read(self):
        return self

    def save(self):
        self.raw = b"TA:" + self.m_Script.encode()

    def get_raw_data(self):
        return self.raw

    def set_raw_data(self, r):
        self.raw = r


class MbObj:
    def __init__(self, pid, sf, raw):
        self.path_id, self.assets_file, self.type, self.raw = pid, SF(sf), Tipe("MonoBehaviour"), raw

    def get_raw_data(self):
        return self.raw

    def set_raw_data(self, r):
        self.raw = r

    def read_typetree(self):
        raise ValueError("tanpa typetree")


teks_ta = '{"lines": [{"text": "Hello there, my friend."}, {"text": "Good night, see you soon."}]}'
ta = TaObj(44, "sharedassets0.assets", teks_ta)
mb_raw = bytes(range(256)) * 4
mb = MbObj(44, "level0", mb_raw)
baris = P.ta_ambil(teks_ta)[1]
assert baris, baris
es = []
for path, v, jenis, _ in baris:
    x = P.entri("bin/Data/data.unity3d::44", path, v, jenis)
    x["sf"] = "sharedassets0.assets"
    es.append((x, "Halo semua." if "Hello" in v else "Selamat malam."))
lap = P.Laporan()
P._ATURAN_INJECT[0] = P.urai_aturan_unity("")
cek, asli, dob, n, ketemu, dipasang = P._ubah_objek_unity([mb, ta], {44: es}, lap)
assert mb.raw == mb_raw, "MonoBehaviour dengan path_id sama tidak boleh tersentuh"
assert "Halo semua." in ta.m_Script and list(cek) == [("sharedassets0.assets", 44)], (cek, lap.dilewati)
P._kembalikan_objek([mb, ta], ("sharedassets0.assets", 44), asli)
assert mb.raw == mb_raw and ta.raw == b"TA:" + teks_ta.encode(), "batal hanya mengembalikan objek miliknya"
# entri lama tanpa 'sf': jenis TextAsset hanya cocok ke satu objek -> tetap dipasang dengan benar
ta2 = TaObj(44, "sharedassets0.assets", teks_ta)
mb2 = MbObj(44, "level0", mb_raw)
es2 = [(dict(x, sf=None), t) for x, t in es]
cek2 = P._ubah_objek_unity([mb2, ta2], {44: es2}, P.Laporan())[0]
assert mb2.raw == mb_raw and list(cek2) == [("sharedassets0.assets", 44)]
# dua TextAsset ber-path_id sama tanpa 'sf': tidak bisa dipastikan -> dilewati, tidak ada yang tertimpa
ta3, ta4 = TaObj(44, "a.assets", teks_ta), TaObj(44, "b.assets", teks_ta)
lap3 = P.Laporan()
cek3 = P._ubah_objek_unity([ta3, ta4], {44: es2}, lap3)[0]
assert not cek3 and ta3.m_Script == teks_ta == ta4.m_Script and "Ambil teks ulang" in lap3.dilewati[0][2]
ok("Unity: objek ber-path_id sama di file serial berbeda tidak lagi tertukar saat Inject maupun saat batal")

# ---------- Godot: cakupan lebih luas (item menu, judul tab, skrip .gd) ----------
g2 = os.path.join(R, "GameGd2")
os.makedirs(os.path.join(g2, "ui"))
open(os.path.join(g2, "project.binary"), "wb").write(b"ECFG\0\0\0\0")
MENU2 = """[gd_scene format=3]

[node name="Pilih" type="OptionButton" parent="."]
item_count = 2
popup/item_0/text = "Easy mode"
popup/item_1/text = "Hard mode"

[node name="Tabs" type="TabContainer" parent="."]
tab_0/title = "Inventory items"

[node name="Lama" type="PopupMenu" parent="."]
items = ["Save game", null, 0, false, false, 0, 0, null, "", false]
"""
SKRIP = """extends Node
const SCENE = "res://ui/menu.tscn"
var lines = [
    "Hello there, traveler.",
    "The bridge is gone now.",
]
func _ready():
    $Label.text = "Press start to begin"
    var t = tr("Game over, try again")
    if mode == "story mode":
        print("debug only text")
"""
open(os.path.join(g2, "ui", "menu.tscn"), "w", encoding="utf-8").write(MENU2)
open(os.path.join(g2, "ui", "main.gd"), "w", encoding="utf-8").write(SKRIP)
pr4 = P.Proyek(g2)
pr4.engine, pr4.root, pr4.kemasan = "GODOT", g2, None
J1.clear()
J2.clear()
J1.update({"Godot:skrip:isi:lines": ("kalimat", 96)})
es4 = P.godot_ekstrak(pr4)
o4 = {x["original"]: x for x in es4}
for t in ("Easy mode", "Hard mode", "Inventory items", "Save game", "Press start to begin", "Game over, try again",
          "Hello there, traveler.", "The bridge is gone now."):
    assert t in o4, (t, sorted(o4))
assert not any(t in o4 for t in ("res://ui/menu.tscn", "story mode", "debug only text"))
assert o4["Hello there, traveler."].get("ai_pilah") == "Godot:skrip:isi:lines"
ok("Godot: item OptionButton/PopupMenu, judul tab, dan teks di skrip .gd ikut diambil (path/print/perbandingan tidak)")
tl4 = {"Easy mode": "Mode mudah", "Hard mode": "Mode sulit", "Inventory items": "Barang", "Save game": "Simpan",
       "Press start to begin": "Tekan mulai", "Game over, try again": 'Kalah, "coba" lagi',
       "Hello there, traveler.": "Halo,\npengembara.", "The bridge is gone now.": "Jembatannya hilang."}
for x in es4:
    x["translation"] = tl4[x["original"]]
lap4 = P.Laporan()
assert P.godot_inject(pr4, es4, lap4) == 2, lap4.dilewati
gd = open(os.path.join(g2, "ui", "main.gd"), encoding="utf-8").read()
assert '$Label.text = "Tekan mulai"' in gd and 'tr("Kalah, \\"coba\\" lagi")' in gd and '"Halo,\\npengembara.",' in gd, gd
assert 'const SCENE = "res://ui/menu.tscn"' in gd and 'mode == "story mode"' in gd
m2 = open(os.path.join(g2, "ui", "menu.tscn"), encoding="utf-8").read()
assert 'popup/item_1/text = "Mode sulit"' in m2 and 'tab_0/title = "Barang"' in m2 and '["Simpan", null' in m2, m2
ok("Godot Inject: item menu, tab dan skrip .gd ditulis dengan escape yang benar; path & perbandingan tetap")
print("LULUS tes_ai_pilah")
