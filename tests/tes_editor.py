"""Uji alat editor lanjut: tanda baris (otomatis & manual), konteks rinci, statistik, cari & ganti semua,
saran kamus, mesin non-AI (tiruan) + pengaman, bantu AI per baris, pola pelindung, mode campur/cadangan.
Pakai: python tests/tes_editor.py <folder_kerja>"""
import os, sys, json, io, contextlib, time
R = os.path.abspath(sys.argv[1]); os.environ["PENERJEMAH_ROOT"] = R; os.environ["PENERJEMAH_TES"] = "1"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
g = os.path.join(R, "EditorMV")
os.makedirs(os.path.join(g, "data"), exist_ok=True)
json.dump({"gameTitle": "ハーズの施し [ryuugames.com]", "currencyUnit": "G", "terms": {"basic": [], "commands": [], "params": [], "messages": {}},
           "elements": [], "skillTypes": [], "weaponTypes": [], "armorTypes": [], "equipTypes": []},
          open(os.path.join(g, "data", "System.json"), "w"), ensure_ascii=False)
json.dump([None, {"id": 1, "name": "ポーション", "description": "体力を回復する薬。", "note": ""}],
          open(os.path.join(g, "data", "Items.json"), "w"), ensure_ascii=False)
json.dump([None, {"id": 1, "name": "MAP001", "parent": 0}], open(os.path.join(g, "data", "MapInfos.json"), "w"))
lst = [{"code": 101, "parameters": ["", 0, 0, 2, "アリス"]}, {"code": 401, "parameters": ["こんにちは、\\C[2]勇者\\C[0]さま。"]},
       {"code": 101, "parameters": ["", 0, 0, 2, "アリス"]}, {"code": 401, "parameters": ["こんにちは、勇者さま！"]},
       {"code": 101, "parameters": ["", 0, 0, 2, ""]}, {"code": 401, "parameters": ["www.example.com"]},
       {"code": 0, "parameters": []}]
json.dump({"displayName": "はじまりの村", "events": [None, {"id": 1, "name": "EV001", "pages": [{"list": lst}]}]},
          open(os.path.join(g, "data", "Map001.json"), "w"), ensure_ascii=False)
json.dump([None], open(os.path.join(g, "data", "CommonEvents.json"), "w"))
open(os.path.join(g, "Game.exe"), "wb").write(b"MZ")
import penerjemah as P
P.muat_pengaturan()
P.SET["analisis_awal"] = "mati"
pr = P.siapkan_game(g)
with contextlib.redirect_stdout(io.StringIO()):
    assert P.aksi_ekstrak(pr)
es = P.muat_entries(pr)["entries"]
by = {e["original"]: e for e in es}
judul = by["ハーズの施し [ryuugames.com]"]
assert judul.get("tanda") == "kunci", judul                        # judul game otomatis 'jangan diterjemahkan'
assert by["www.example.com"].get("tanda") == "kunci"                 # isi hanya alamat situs
assert not by["こんにちは、勇者さま！"].get("tanda")

# konteks rinci
k = P.konteks_baris(by["こんにちは、勇者さま！"])
assert "Event 1" in k and "hal. 1" in k and "Tampilkan Teks" in k, k
assert "#1 deskripsi" in P.konteks_baris(by["体力を回復する薬。"]), P.konteks_baris(by["体力を回復する薬。"])

# pola pelindung pengguna + situs: ikut disembunyikan dari AI
open(P.file_pola_lindung(pr), "w", encoding="utf-8").write("# catatan\n勇者\n/\\d+G/\n/[/\n")
pl = P.pola_plus(pr, P.pola_engine(pr))
m, daftar = P.lindungi("勇者は100Gと [ryuugames.com] を持つ", pl)
assert daftar == ["勇者", "100G", "[ryuugames.com]"], daftar
assert P.periksa_pola_lindung("/[/\nbiasa") and not P.periksa_pola_lindung("/a+/")

# mode campur: teks pendek lewat mesin (tiruan), sisanya AI (tiruan); judul tetap asli
P.SET["mode_mesin"] = "campur"
with contextlib.redirect_stdout(io.StringIO()):
    P.terjemah(pr)
es = P.muat_entries(pr)["entries"]
by = {e["original"]: e for e in es}
# nama item = istilah game (dipakai juga di dialog): dikerjakan AI sesudah analisis, bukan mesin
assert by["ポーション"]["translation"].startswith("(TL)") and by["ポーション"]["sumber"] == "ai", by["ポーション"]
assert all(not e["translation"].startswith("[MT]") or P.pendek_untuk_mesin(e) for e in es)
assert by["こんにちは、勇者さま！"]["translation"].startswith("(TL)"), by["こんにちは、勇者さま！"]
assert by["ハーズの施し [ryuugames.com]"]["translation"] == "ハーズの施し [ryuugames.com]"
d = by["こんにちは、\\C[2]勇者\\C[0]さま。"]
assert "\\C[2]" in d["translation"] and "勇者" in d["translation"], d          # kode & pola pengguna utuh
P.SET["mode_mesin"] = "ai"

# statistik
st = P.statistik_teks(pr)
assert st["total"]["jumlah"] == len(es) and st["total"]["t_kunci"] == 2 and st["total"]["selesai"] >= 4, st["total"]

# cari & ganti semua (pratinjau -> terapkan); baris yang kodenya rusak tidak diubah
r = P.cari_semua(pr, "勇者", {"kolom": "asli"})
assert r["total"] == 2 and r["hasil"][0]["konteks"], r
r = P.cari_semua(pr, "", {"tanda": "kunci"})
assert r["total"] == 2
pv = P.ganti_semua(pr, "(TL)", "(ID)")
assert len(pv["daftar"]) >= 2 and pv["diubah"] == 0
pv2 = P.ganti_semua(pr, r"\\C\[2\]", "", {"regex": True}, terapkan=True)
assert pv2["dilewati_kode"] == 1 and pv2["diubah"] == 0, pv2                   # menghapus kode -> ditolak
ok = P.ganti_semua(pr, "(TL)", "(ID)", terapkan=True)
assert ok["diubah"] >= 2
es = P.muat_entries(pr)["entries"]
x = next(e for e in es if e["original"] == "こんにちは、勇者さま！")
assert x["translation"].startswith("(ID)") and x["sumber"] == "manual" and x["riwayat"][0]["t"].startswith("(TL)"), x

# tanda manual: kunci -> terjemahan jadi asli; lepas -> kembali; 'ulang' -> diterjemahkan ulang lalu tanda dilepas
rel = P.cari_semua(pr, "こんにちは、勇者さま！", {"kolom": "asli"})["hasil"][0]
kunci = f"{rel['rel']}::{rel['id']}"
assert P.ubah_tanda(pr, [kunci], "kunci") == 1
x = next(e for e in P.muat_entries(pr)["entries"] if e["original"] == "こんにちは、勇者さま！")
assert x["translation"] == x["original"] and x["tanda"] == "kunci"
P.ubah_tanda(pr, [kunci], "")
x = next(e for e in P.muat_entries(pr)["entries"] if e["original"] == "こんにちは、勇者さま！")
assert x["translation"].startswith("(ID)") and x["tanda"] == "", x
P.ubah_tanda(pr, [kunci], "ulang")
with contextlib.redirect_stdout(io.StringIO()):
    assert P.ulang_bertanda(pr) == 1
x = next(e for e in P.muat_entries(pr)["entries"] if e["original"] == "こんにちは、勇者さま！")
assert x["translation"].startswith("(TL)") and x["tanda"] == "", x
# tanda dipertahankan saat Ekstrak ulang ('' = dilepas, menang atas tanda otomatis)
P.ubah_tanda(pr, [f"{c['rel']}::{c['id']}" for c in P.cari_semua(pr, "", {"tanda": "kunci"})["hasil"] if "example" in c["original"]], "")
P.ubah_tanda(pr, [kunci], "cek")
with contextlib.redirect_stdout(io.StringIO()):
    assert P.aksi_ekstrak(pr)
by = {e["original"]: e for e in P.muat_entries(pr)["entries"]}
assert by["こんにちは、勇者さま！"]["tanda"] == "cek" and by["www.example.com"]["tanda"] == "" and by["ハーズの施し [ryuugames.com]"]["tanda"] == "kunci"

# saran kamus: kalimat mirip dari game ini
s = P.saran_kamus(pr, "こんにちは、勇者さま。")
assert s and s[0]["t"], s

# bantu per baris
b = P.bantu_mesin(pr, "こんにちは、\\C[2]勇者\\C[0]さま。")
assert b["kode_ok"] and "\\C[2]" in b["t"] and b["t"].startswith("[MT]"), b
a = P.bantu_ai(pr, "こんにちは、\\C[2]勇者\\C[0]さま。", {"sebelum": ["…"], "pembicara": "アリス"})
assert len(a["pilihan"]) == 2 and all(p["kode_ok"] for p in a["pilihan"]) and a["arti"], a

# pengaman mesin: cache (tidak diminta 2x), dibatasi -> jeda bertingkat, batas harian
P.SET["mesin_bantu"] = "google"
n0 = P._mesin_st()["req"].get("google", 0)
P.bantu_mesin(pr, "こんにちは、\\C[2]勇者\\C[0]さま。")
assert P._mesin_st()["req"].get("google", 0) == n0                     # dari cache
os.environ["PENERJEMAH_TES_MESIN_BLOK"] = "1"
try:
    P.bantu_mesin(pr, "まったく新しい文。")
    raise AssertionError("seharusnya dibatasi")
except P.MesinGagal as ex:
    assert "dijeda" in str(ex).lower() or "membatasi" in str(ex), ex
st = P.mesin_status()
gg = next(x for x in st["daftar"] if x["id"] == "google")
assert gg["jeda_detik"] > 0
try:
    P.bantu_mesin(pr, "別の文。")
    raise AssertionError("seharusnya masih dijeda")
except P.MesinGagal as ex:
    assert "masih dijeda" in str(ex), ex
del os.environ["PENERJEMAH_TES_MESIN_BLOK"]
s = P._mesin_st(); s["blok"] = {}; P._mesin_simpan(s)
P.SET["mesin_batas_harian"] = {"google": 5}
try:
    P.bantu_mesin(pr, "とても長い文章がここにあります。")
    raise AssertionError("seharusnya kena batas harian")
except P.MesinGagal as ex:
    assert "Batas harian" in str(ex), ex
P.SET["mesin_batas_harian"] = {}
P.SET["mesin_bantu"] = "deepl"
assert "DeepL" in P.mesin_siap("deepl")
try:
    P.bantu_mesin(pr, "x")
    raise AssertionError("DeepL tanpa key")
except P.MesinGagal:
    pass
P.SET["mesin_bantu"] = "google"
# ---- aturan ekstrak: notetag & parameter plugin, opsi ekstrak, word wrap per jenis, pindah versi baru ----
g2 = os.path.join(R, "EkstrakMV")
os.makedirs(os.path.join(g2, "data"), exist_ok=True); os.makedirs(os.path.join(g2, "js"), exist_ok=True)
def tulis(nama, obj):
    json.dump(obj, open(os.path.join(g2, "data", nama), "w", encoding="utf-8"), ensure_ascii=False)
tulis("System.json", {"gameTitle": "テスト", "terms": {"basic": [], "commands": [], "params": [], "messages": {}}})
tulis("Items.json", [None, {"id": 1, "name": "剣", "description": "伝説の剣。", "note": "<Help Description:勇者だけが使える剣だ。>\n<Price:100>\n<Flavor:美しい刃>"},
                     {"id": 2, "name": "盾", "description": "", "note": "<Desc>\n長い説明です。\n二行目です。\n</Desc>"}])
tulis("MapInfos.json", [None, {"id": 1, "name": "M", "parent": 0}])
lst2 = [{"code": 101, "parameters": ["", 0, 0, 2, ""]}, {"code": 401, "parameters": ["一行目のセリフ。"]},
        {"code": 108, "parameters": ["コメントの文章"]}, {"code": 0, "parameters": []}]
tulis("Map001.json", {"displayName": "", "events": [None, {"id": 1, "name": "E", "note": "<Talk:やあ、旅人よ。>", "pages": [{"list": lst2}]}]})
tulis("CommonEvents.json", [None])
open(os.path.join(g2, "js", "plugins.js"), "w", encoding="utf-8").write(
    'var $plugins =\n[\n{"name":"MenuText","status":true,"description":"","parameters":{"Title":"メニュー画面","File":"img.png"}},\n'
    '{"name":"Other","status":true,"description":"","parameters":{"Msg":"別のテキスト"}}\n];\n')
open(os.path.join(g2, "Game.exe"), "wb").write(b"MZ")
pr2 = P.siapkan_game(g2)
os.makedirs(pr2.kerja, exist_ok=True)
open(P.file_aturan_ekstrak(pr2), "w", encoding="utf-8").write(P.CONTOH_ATURAN + "note: Help Description\nnote: <Desc>\nplugin: MenuText.Title\nsalah baris\n")
a = P.baca_aturan_ekstrak(pr2)
assert a["note"] == ["Help Description", "Desc"] and a["plugin"] == [("menutext", "title")] and a["salah"] == ["salah baris"], a
assert P.periksa_aturan_ekstrak("note: A\nplugin: X.y\nhalo")[1] == ["halo"]
P.simpan_opsi_ekstrak(pr2, {"komentar": False, "notetag_umum": True})
with contextlib.redirect_stdout(io.StringIO()):
    assert P.aksi_ekstrak(pr2)
es2 = P.muat_entries(pr2)["entries"]
b2 = {e["original"]: e for e in es2}
assert b2["勇者だけが使える剣だ。"]["path"] == "1/note@@Help Description@@0", b2["勇者だけが使える剣だ。"]
assert "長い説明です。\n二行目です。" in b2 and "美しい刃" in b2 and "やあ、旅人よ。" in b2, list(b2)
assert b2["やあ、旅人よ。"]["path"] == "events/1/note@@Talk@@0"
assert "100" not in b2
assert b2["メニュー画面"]["file"] == "js/plugins.js"                       # aturan plugin -> langsung teks biasa
tj = json.dumps(P.muat_tinjau(pr2), ensure_ascii=False)
assert "コメントの文章" not in tj and "コメントの文章" not in b2           # komentar dimatikan lewat opsi
with contextlib.redirect_stdout(io.StringIO()):
    P.terjemah(pr2)
P.SET["lebar_jenis"] = {"dialog": 0, "deskripsi": 12, "pesan": 0}
with contextlib.redirect_stdout(io.StringIO()):
    P.aksi_inject(pr2)
it = json.load(open(os.path.join(g2, "data", "Items.json"), encoding="utf-8"))
assert it[1]["note"].startswith("<Help Description:(TL) ") and "<Price:100>" in it[1]["note"], it[1]["note"]
assert "<Desc>\n(TL)" in it[2]["note"] and it[2]["note"].endswith("</Desc>"), it[2]["note"]
assert "\n" in it[1]["description"], it[1]["description"]                  # deskripsi dibungkus 12 kolom
assert "(TL)" in json.load(open(os.path.join(g2, "data", "Map001.json"), encoding="utf-8"))["events"][1]["note"]
assert "(TL) " in open(os.path.join(g2, "js", "plugins.js"), encoding="utf-8").read()
P.SET["lebar_jenis"] = {"dialog": 0, "deskripsi": 0, "pesan": 0}

# pindah versi: file game ditimpa versi baru (baris digeser, satu diubah, satu baru, satu hilang)
with contextlib.redirect_stdout(io.StringIO()):
    hasil = P.pindah_versi_baru(pr2)
assert hasil is None                                                       # file belum ditimpa (masih terjemahan) -> batal
assert os.path.isdir(pr2.asli)
lst3 = [{"code": 101, "parameters": ["", 0, 0, 2, ""]}, {"code": 401, "parameters": ["新しいセリフ。"]},
        {"code": 101, "parameters": ["", 0, 0, 2, ""]}, {"code": 401, "parameters": ["一行目のセリフ。"]}, {"code": 0, "parameters": []}]
tulis("Map001.json", {"displayName": "", "events": [None, {"id": 1, "name": "E", "note": "<Talk:やあ、旅人よ。>", "pages": [{"list": lst3}]}]})
tulis("Items.json", [None, {"id": 1, "name": "剣", "description": "伝説の剣だよ。", "note": "<Help Description:勇者だけが使える剣だ。>"}])
tulis("System.json", {"gameTitle": "テスト", "terms": {"basic": [], "commands": [], "params": [], "messages": {}}})
open(os.path.join(g2, "js", "plugins.js"), "w", encoding="utf-8").write(
    'var $plugins =\n[\n{"name":"MenuText","status":true,"description":"","parameters":{"Title":"メニュー画面","File":"img.png"}}\n];\n')
with contextlib.redirect_stdout(io.StringIO()):
    hasil = P.pindah_versi_baru(pr2)
assert hasil and hasil["dipindah"] >= 1 and hasil["berubah"] == 1 and hasil["baru"] == 1 and hasil["hilang"] >= 2, hasil
es3 = {e["original"]: e for e in P.muat_entries(pr2)["entries"]}
assert es3["一行目のセリフ。"]["translation"].startswith("(TL)")             # pindah tempat, terjemahan ikut
assert es3["伝説の剣だよ。"]["tanda"] == "cek" and es3["伝説の剣だよ。"]["tl_lama"].startswith("(TL)") and not es3["伝説の剣だよ。"]["translation"]
assert not es3["新しいセリフ。"]["translation"]
assert os.path.isdir(pr2.asli + ".versi_lama") and "BERUBAH" in open(hasil["laporan"], encoding="utf-8").read()
# ---- debug: pemakaian teks di kode game, target uji main, panel debug, suntingan dari uji main ----
os.makedirs(os.path.join(g2, "js", "plugins"), exist_ok=True)
open(os.path.join(g2, "js", "plugins", "Cek.js"), "w", encoding="utf-8").write("if (name === '鍵') { open(); }\nvar t = '鍵';\n")
open(os.path.join(g2, "js", "plugins.js"), "w", encoding="utf-8").write(
    'var $plugins =\n[\n{"name":"MenuText","status":true,"description":"","parameters":{"Title":"メニュー画面"}},\n{"name":"Cek","status":true,"description":"","parameters":{}}\n];\n')
rj = P.cek_rujukan_kode(pr2, "鍵")
assert rj and rj[0]["banding"] and rj[0]["tempat"] == "js/plugins/Cek.js", rj
assert P.cek_rujukan_kode(pr2, "存在しない文") == []
tg = P.target_uji(pr2, {"file": "Map001.json", "path": "events/1/pages/0/list/3/dialogue"})
assert tg["jenis"] == "map" and tg["map"] == 1 and tg["event"] == 1 and tg["baris"] == 3, tg
assert P.target_uji(pr2, {"file": "CommonEvents.json", "path": "4/list/2/dialogue"})["id"] == 4
assert P.target_uji(pr2, {"file": "Items.json", "path": "1/name"}) is None
js = P._js_debug_uji("MZ", tg)
assert "OCTUJI" in js and '"map": 1' in js and all(ord(c) < 128 for c in js)
assert P.cek_sintaks_py('$ renpy.notify("やあ")', '$ renpy.notify("Hai "kamu"")') and not P.cek_sintaks_py("やあ", "x(")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "android", "app", "src", "main", "python"))
import app_api as A
A.P = P
open(os.path.join(g2, "index.html"), "w").write("<html><body><script src='js/main.js'></script></body></html>")
d = A.uji_main_siap(g2, tg)
assert os.path.exists(os.path.join(d["timpa"], "oct_debug.js"))
assert b"oct_debug.js" in open(os.path.join(d["timpa"], "index.html"), "rb").read()
# gamepad yang sama dengan APK ikut di Uji main (MV/MZ), bisa disembunyikan atau dimatikan dari Pengaturan
_ih = open(os.path.join(d["timpa"], "index.html"), "rb").read()
_pj = open(os.path.join(d["timpa"], "js", "ocg_gamepad.js"), "rb").read()
assert b"__OCG_PAD_CFG__" in _ih and b"js/ocg_gamepad.js" in _ih and all(c < 128 for c in _pj) and b"bukaAtur" in _pj
assert A.konfigurasi_pad_uji("TYRANO") is None and A.konfigurasi_pad_uji("MZ")["controlMode"] == "gamepad"
P.SET["uji_pad"] = "sembunyi"; assert A.konfigurasi_pad_uji("MV")["controlMode"] == "touchscreen"
P.SET["uji_pad"] = "mati"; assert A.konfigurasi_pad_uji("MV") is None
_d = A.uji_main_siap(g2, tg)
assert b"__OCG_PAD_CFG__" not in open(os.path.join(_d["timpa"], "index.html"), "rb").read()
P.SET["uji_pad"] = "tampil"
assert A.atur_opsi_lanjut({"apk_opasitas_pad": 60, "uji_pad": "sembunyi"})["nilai"]["uji_pad"] == "sembunyi"
A.atur_opsi_lanjut({"apk_opasitas_pad": 45, "uji_pad": "tampil"})
# teks game lebih jelas: oct_font.js ditulis dan disisipkan hanya bila ada pilihan yang bukan "asli"
assert b"oct_font.js" not in open(os.path.join(d["timpa"], "index.html"), "rb").read()
P.SET.update(teks_font="piksel", teks_ukuran=125)
d = A.uji_main_siap(g2, tg)
assert b"oct_font.js" in open(os.path.join(d["timpa"], "index.html"), "rb").read()
assert "NgertiPiksel" in open(os.path.join(d["timpa"], "oct_font.js"), encoding="utf-8").read()
assert A.atur_opsi_lanjut({"teks_ukuran": 110, "teks_garis": "tebal"})["nilai"]["teks_ukuran"] == 110
try:
    A.atur_opsi_lanjut({"teks_ukuran": 999}); raise AssertionError("teks_ukuran 999 diterima")
except ValueError:
    pass
P.SET.update(teks_font="asli", teks_ukuran=100, teks_garis="asli")
x = next(e for e in P.muat_entries(pr2)["entries"] if e["original"] == "一行目のセリフ。")
with open(P.file_ubah_uji(pr2), "w", encoding="utf-8") as fh:
    fh.write(json.dumps({"lama": x["translation"].replace(" ", "\n", 1), "baru": "Baris pertama (diubah di game)."}) + "\n")
assert P.terapkan_ubah_uji(pr2) == 1 and P.terapkan_ubah_uji(pr2) == 0
x = next(e for e in P.muat_entries(pr2)["entries"] if e["original"] == "一行目のセリフ。")
assert x["translation"] == "Baris pertama (diubah di game)." and x["sumber"] == "manual" and x["riwayat"], x
# ---- uji main v1.2.1: peta, sesi (cakupan, teks lolos, kepanjangan, font), plugin teks lolos, pratinjau ----
assert P.norm_uji("\\C[2]勇者\\C[0] さま\n") == "勇者さま"
assert os.path.exists(os.path.join(d["timpa"], "oct_peta.js")) and "OCT_PETA" in open(os.path.join(d["timpa"], "oct_peta.js"), encoding="utf-8").read()
ids = json.load(open(os.path.join(P.dir_uji(pr2), "peta_ids.json"), encoding="utf-8"))
i1 = next(i for i, (rel, eid) in enumerate(ids) if eid == x["id"] or eid.endswith(x["path"]))
with open(P.file_sesi_uji(pr2), "w", encoding="utf-8") as fh:
    for ev in ({"j": "lihat", "k": [i1]}, {"j": "lolos", "t": "所持金は120です", "lok": "Scene_Map"},
               {"j": "lolos", "t": "所持金は999です", "lok": "Scene_Map"}, {"j": "lolos", "t": x["translation"]},
               {"j": "panjang", "i": i1, "lebih": 40, "w": "Window_Message"}, {"j": "font", "h": "…", "f": "GameFont"},
               {"j": "galat", "p": "TypeError: boom"}):
        fh.write(json.dumps(ev, ensure_ascii=False) + "\n")
lap = P.proses_sesi_uji(pr2)
assert lap["dilihat"] == 1 and lap["cakupan"] >= 1 and lap["lolos_baru"] == 1, lap            # angka beda = teks yang sama
assert [v.get("lama", False) for v in lap["lolos"]] == [False, True], lap["lolos"]
assert lap["panjang"] and lap["galat"] == ["TypeError: boom"] and lap["font"]["bisa_ganti"] == "…", lap
assert not os.path.exists(P.file_sesi_uji(pr2)) and P.proses_sesi_uji(pr2)["ada"] is False
x = next(e for e in P.muat_entries(pr2)["entries"] if e["original"] == "一行目のセリフ。")
assert x["tanda"] == "cek" and "Kepanjangan" in (x.get("catatan") or ""), x
st = P.statistik_teks(pr2)
assert st["total"]["dilihat"] >= 1 and any(f["rel"] == P.REL_LOLOS and f["jumlah"] == 1 for f in st["file"])
dl = P.baca_json(os.path.join(pr2.dir_teks, P.REL_LOLOS))
el = P._es_bagian(dl)
assert el[0]["kind"] == "lolos" and el[0]["original"] == "所持金は120です"
el[0]["translation"] = "Uangmu 120"
P.simpan_json(os.path.join(pr2.dir_teks, P.REL_LOLOS), dl)
assert any(e.get("kind") == "lolos" for e in P.muat_entries(pr2)["entries"])
class _Lap:
    dipakai = 0
    def lewati(self, e, alasan): raise AssertionError(alasan)
assert P.pasang_teks_lolos(pr2, [e for e in P.muat_entries(pr2)["entries"] if e.get("kind") == "lolos"], _Lap()) == 1
jl = open(os.path.join(g2, "js", "plugins", "OCT_TeksLolos.js"), encoding="utf-8").read()
assert "OCT" in jl and all(ord(c) < 128 for c in jl)
assert '"OCT_TeksLolos"' in open(os.path.join(g2, "js", "plugins.js"), encoding="utf-8").read()
x["translation"] = "Satu… dua"
dd = P.muat_teks(pr2)
for e in dd["entries"]:
    if e["original"] == "一行目のセリフ。":
        e["translation"] = "Satu… dua"
P.simpan_teks(pr2, dd)
assert A.ganti_huruf(g2, "…")["jumlah"] >= 1
assert next(e for e in P.muat_entries(pr2)["entries"] if e["original"] == "一行目のセリフ。")["translation"] == "Satu... dua"
dp = A.uji_main_siap(g2, None, "pratinjau")
assert dp["pratinjau"] and dp["lapis"] and os.path.isdir(dp["lapis"])
assert '"g"' in open(os.path.join(dp["timpa"], "oct_peta.js"), encoding="utf-8").read()
# ---- profil tokoh, ringkasan game, edit dari PC ----
P.profil_tokoh_simpan(pr2, "Cerita singkat.", [{"asli": "アリス", "latin": "Alice", "gender": "perempuan", "gaya": "aku-kamu, ceria",
                                               "contoh": "Ayo | cepat!"}, {"asli": "ボブ", "tetap": True}, {"asli": ""}])
cer, tk = P.baca_ringkasan(pr2)
assert cer == "Cerita singkat." and tk[0] == ("アリス", "Alice", "perempuan | aku-kamu, ceria | contoh: Ayo / cepat!") and tk[1] == ("ボブ", "=", ""), tk
pt = A.tokoh_data(g2)["tokoh"]
assert pt[0]["gender"] == "perempuan" and pt[0]["gaya"] == "aku-kamu, ceria" and pt[1]["tetap"], pt
assert "アリス = Alice" in open(P.file_istilah(pr2), encoding="utf-8").read()
assert P.tokoh_relevan("アリスが来た", tk) == ["アリス -> Alice | perempuan | aku-kamu, ceria | contoh: Ayo / cepat!"]
rg = A.ringkasan_game(g2)
assert rg["tokoh"] == 2 and rg["lolos"] == 1 and rg["dilihat"] >= 1 and rg["jumlah"] > 0, rg
import urllib.request
A._DIR_PY = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))     # editor.html di akar repo
A._ROOT = R
pc = A.pc_mulai(18790)
try:
    tok = pc["url"].split("k=")[1]
    bas = f"http://127.0.0.1:{A._PC['port']}"
    def _api(n, a):
        q = urllib.request.Request(f"{bas}/api?k={tok}", json.dumps({"n": n, "a": a}).encode(), {"Content-Type": "application/json"})
        return json.loads(urllib.request.urlopen(q, timeout=10).read())
    assert "EkstrakMV" in urllib.request.urlopen(f"{bas}/?k={tok}", timeout=10).read().decode()
    h = urllib.request.urlopen(f"{bas}/editor.html?k={tok}", timeout=10).read().decode()
    assert "window.OCT={panggil" in h and "Editor" in h
    assert _api("daftar_teks", [pr2.dir_teks])["ok"]
    assert not _api("kirim_log", [])["ok"] and not _api("latar_mulai", ["proyek_hapus", []])["ok"]
    try:
        urllib.request.urlopen(f"{bas}/?k=salah", timeout=10)
        assert False, "token salah harus ditolak"
    except urllib.error.HTTPError as e:
        assert e.code == 403
finally:
    A.pc_berhenti()
# ---- mode hemat (Gemini Batch, tiruan): kirim -> tunggu -> ambil hasil ----
P.SET["mode_hemat_batch"], P.SET["gemini_keys"] = True, ["k" * 39]
P.BATCH_SISA_BIASA = 0
d3 = P.muat_teks(pr2)
for e in d3["entries"]:
    if e.get("kind") == "dialog" or e["original"] in ("勇者だけが使える剣だ。",):
        e["translation"] = ""
        e.pop("sumber", None)
P.simpan_teks(pr2, d3)
kosong = lambda: sum(1 for e in P.muat_entries(pr2)["entries"] if not e["translation"].strip() and e.get("tanda") != "kunci" and not e.get("dirujuk"))
n0 = kosong()
assert n0 >= 2
with contextlib.redirect_stdout(io.StringIO()) as out:
    P.terjemah(pr2)
assert os.path.exists(P.file_batch(pr2)) and kosong() == n0 and "Mode hemat" in out.getvalue(), out.getvalue()[-500:]
os.environ["PENERJEMAH_TES_BATCH_TUNGGU"] = "1"
with contextlib.redirect_stdout(io.StringIO()) as out:
    P.terjemah(pr2)
assert "masih diproses" in out.getvalue() and kosong() == n0
del os.environ["PENERJEMAH_TES_BATCH_TUNGGU"]
with contextlib.redirect_stdout(io.StringIO()) as out:
    P.terjemah(pr2)
assert "hasil batch diambil" in out.getvalue() and not os.path.exists(P.file_batch(pr2)), out.getvalue()[-800:]
assert kosong() == 0, [e for e in P.muat_entries(pr2)["entries"] if not e["translation"].strip() and e.get("tanda") != "kunci"]
# key yang tidak bisa memakai Batch API (HTTP 400 FAILED_PRECONDITION): terjemahan lanjut dengan cara biasa
d3 = P.muat_teks(pr2)
for e in d3["entries"]:
    if e.get("kind") == "dialog":
        e["translation"] = ""
        e.pop("sumber", None)
P.simpan_teks(pr2, d3)
asli_kirim = P._batch_kirim
P._batch_kirim = lambda *a: (_ for _ in ()).throw(RuntimeError(
    'Batch tidak bisa dikirim (HTTP 400: {"error": {"status": "FAILED_PRECONDITION"}}). Mode hemat butuh key ...'))
try:
    with contextlib.redirect_stdout(io.StringIO()) as out:
        P.terjemah(pr2)
finally:
    P._batch_kirim = asli_kirim
assert "Gemini Batch tidak bisa dipakai" in out.getvalue() and kosong() == 0, out.getvalue()[-800:]
assert not P.batch_hemat_aktif()                       # penolakan diingat: Batch tidak dicoba lagi untuk key ini
P.SET["mode_hemat_batch"], P.SET["gemini_keys"] = False, []
P.SET.pop("batch_gagal", None)
# ---- kolaborasi: XLSX/CSV ekspor -> ubah -> impor; kamus global TMX ----
xp, nx = P.ekspor_tabel(pr2, "xlsx")
rows = P.baca_xlsx(xp)
assert rows[0] == P.KOLOM_TABEL and len(rows) == nx + 1 and nx >= 3, rows[:2]
ki, kt, kd = 0, 5, 6
for r in rows[1:]:
    if r[4] == "新しいセリフ。":
        r[kt] = "Dialog baru dari Excel."
    elif r[4] == "伝説の剣だよ。":
        r[kt] = "Pedang legenda, lho."
        r[kd] = "ok"
    elif r[4] == "一行目のセリフ。":
        r[kt] = "rusak \\C[9]"                                       # kode tambahan -> ditolak
P.tulis_xlsx(xp, rows[0], rows[1:])
h = P.impor_tabel(pr2, xp)
assert h["diubah"] == 2 and h["kode"] == 1 and h["tidak_cocok"] == 0, h
b4 = {e["original"]: e for e in P.muat_entries(pr2)["entries"]}
assert b4["新しいセリフ。"]["translation"] == "Dialog baru dari Excel." and b4["新しいセリフ。"]["sumber"] == "manual"
assert b4["伝説の剣だよ。"]["tanda"] == "ok" and b4["一行目のセリフ。"]["translation"] != "rusak \\C[9]"
cp, nc = P.ekspor_tabel(pr2, "csv", hanya_belum=True)
import csv
with open(cp, encoding="utf-8-sig", newline="") as fh:
    cr = list(csv.reader(fh))
assert cr[0] == P.KOLOM_TABEL and all(not r[5] for r in cr[1:])
if len(cr) > 1:
    cr[1][5] = "Dari CSV"
    with open(cp, "w", encoding="utf-8-sig", newline="") as fh:
        csv.writer(fh, delimiter=";").writerows(cr)                   # Excel lokal Indonesia memakai titik koma
    assert P.impor_tabel(pr2, cp)["diubah"] == 1
g0 = P._muat_global()
g0["isi"][P.kunci_setara("はい")] = {"contoh": "はい", "arti": [{"t": "Ya", "konteks": {}, "sumber": {"X": {"n": 1, "manual": 1}}}]}
P.simpan_json(P.file_kamus_global(), g0)
tp, nt = P.ekspor_tmx()
assert nt >= 1 and "<seg>はい</seg>" in open(tp, encoding="utf-8").read()
open(tp, "w", encoding="utf-8").write('<?xml version="1.0"?><tmx version="1.4"><header srclang="ja-JP"/><body>'
                                     '<tu><tuv xml:lang="ja-JP"><seg>いいえ</seg></tuv><tuv xml:lang="id-ID"><seg>Tidak</seg></tuv></tu>'
                                     '<tu><tuv xml:lang="ja"><seg>はい</seg></tuv><tuv xml:lang="id"><seg>Ya</seg></tuv></tu></body></tmx>')
assert P.impor_tmx(tp) == 1
assert any(a["t"] == "Tidak" for a in P._muat_global()["isi"][P.kunci_setara("いいえ")]["arti"])
print("LULUS tes_editor")
