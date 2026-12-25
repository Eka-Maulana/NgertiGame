"""Uji AI pemilah teks Unity per jalur field + kamus jangan diterjemahkan + uji muat setelah Inject.
AI ditiru (tanpa internet): penilai pertama dan kedua menjawab dari tabel di bawah.
Pakai: python tests/tes_unity_ai_pilah.py <folder_kerja>"""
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
assert not any("ai_kunci" in x for x in hasil)
n_awal = len(PANGGIL)
assert n_awal == 2 and PANGGIL[1][0], "satu panggilan penilai pertama + satu panggilan penilai kedua"
assert "Dlg:lines[].text" not in PANGGIL[1][1], "kelompok yakin tidak dikirim ke penilai kedua"
ok("teks lama teknis dibuang, kalimat field baru ditambah, nama/ragu dilewati, pencilan disaring")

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
hasilU = P.unity_ekstrak(prU)
ori = sorted(x["original"] for x in hasilU)
assert ori == ["An old tale of kings", "Hello there friend", "See you tomorrow", "The river runs east"], ori
assert all(x.get("kelas") == "BabScript" for x in hasilU)
assert {x.get("ai_pilah") for x in hasilU} == {None, "BabScript:lines[].lore"}
P.SET["unity_ai_pilah"] = False
assert sorted(x["original"] for x in P.unity_ekstrak(prU)) == ["Hello there friend", "See you tomorrow"]
P.SET["unity_ai_pilah"] = True
ok("Ambil teks Unity: field 'lore' ditambah AI, 'voice' (teknis) tidak; dimatikan = seperti dulu")
print("LULUS tes_unity_ai_pilah")
