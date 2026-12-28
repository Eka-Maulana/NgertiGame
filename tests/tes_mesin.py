"""Uji jalur mesin non-AI (Google/DeepL, tiruan): istilah & nama tokoh dikunci, bahasa asal dikirim, kalimat yang
dibungkus beberapa baris disatukan lalu dibungkus lagi, Google gratis mengirim beberapa baris sekaligus (dan kembali
satu per satu bila balasan tidak cocok), kalimat terbelah antar-entri, saringan hasil, menu pendek, key DeepL,
dan cek proses 2 sesudah mesin mengisi.
Pakai: python tests/tes_mesin.py <folder_kerja>"""
import os, sys, json, io, contextlib
R = os.path.abspath(sys.argv[1]); os.environ["PENERJEMAH_ROOT"] = R; os.environ["PENERJEMAH_TES"] = "1"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
g = os.path.join(R, "MesinMV")
os.makedirs(os.path.join(g, "data"), exist_ok=True)
json.dump({"gameTitle": "テスト", "currencyUnit": "G", "terms": {"basic": [], "commands": [], "params": [], "messages": {}},
           "elements": [], "skillTypes": [], "weaponTypes": [], "armorTypes": [], "equipTypes": []},
          open(os.path.join(g, "data", "System.json"), "w"), ensure_ascii=False)
json.dump([None, {"id": 1, "name": "手紙", "description": "", "note": ""},
           {"id": 2, "name": "薬草", "description": "", "note": ""}, {"id": 3, "name": "薬草", "description": "", "note": ""}],
          open(os.path.join(g, "data", "Items.json"), "w"), ensure_ascii=False)
json.dump([None, {"id": 1, "name": "MAP001", "parent": 0}], open(os.path.join(g, "data", "MapInfos.json"), "w"))
lst = [{"code": 101, "parameters": ["", 0, 0, 2, "アリス"]}, {"code": 401, "parameters": ["アリスは今日も"]},
       {"code": 401, "parameters": ["元気です。"]},
       {"code": 101, "parameters": ["", 0, 0, 2, ""]}, {"code": 401, "parameters": ["静かな夜だ、"]},
       {"code": 101, "parameters": ["", 0, 0, 2, ""]}, {"code": 401, "parameters": ["星がきれい。"]},
       {"code": 101, "parameters": ["", 0, 0, 2, "ボブ"]}, {"code": 401, "parameters": ["はい。"]},
       {"code": 101, "parameters": ["", 0, 0, 2, "アリス"]}, {"code": 401, "parameters": ["はい"]},
       {"code": 0, "parameters": []}]
json.dump({"displayName": "", "events": [None, {"id": 1, "name": "EV001", "pages": [{"list": lst}]}]},
          open(os.path.join(g, "data", "Map001.json"), "w"), ensure_ascii=False)
json.dump([None], open(os.path.join(g, "data", "CommonEvents.json"), "w"))
open(os.path.join(g, "Game.exe"), "wb").write(b"MZ")
import penerjemah as P
P.muat_pengaturan()
P.SET["analisis_awal"] = "mati"
P.SET["mesin_bantu"] = "google"
pr = P.siapkan_game(g)
with contextlib.redirect_stdout(io.StringIO()):
    assert P.aksi_ekstrak(pr)
pola = P.pola_plus(pr, P.pola_engine(pr))
K = P.TES_MESIN_KIRIM

# 1. istilah/nama tokoh dikunci: mesin hanya melihat token, hasil memakai ejaan wajib
K.clear()
(t, ok), = P.terjemah_mesin_teks(["アリスは元気？"], pola, "google", ist=[("アリス", "Alice")], sumber="Jepang")
assert ok and "Alice" in t and "アリス" not in K[-1][1][0] and "{1}" in K[-1][1][0], (t, K)
assert K[-1][2] == "ja", K[-1]                                         # bahasa asal dikirim, bukan 'auto'
assert P.kode_sumber_mesin("campuran Jepang/Inggris") == "ja" and P.kode_sumber_mesin("??") == "auto"
# istilah Latin hanya kata utuh, tidak mengenai token kode
m = P.kunci_istilah("Ken and Kenji {1}", ["x"], [("Ken", "Ken-kun"), ("1", "satu")])
assert m == "Ken and Kenji {1}" or m.startswith("{2} and Kenji {1}"), m

# 2. kalimat dibungkus 2 baris (tanpa kode): dikirim satu kalimat, dibungkus lagi jadi 2 baris
K.clear()
(t, ok), = P.terjemah_mesin_teks(["今日はとても\nいい天気ですね"], pola, "google", sumber="Jepang")
assert "\n" not in K[-1][1][0], K
assert ok and t.count("\n") == 1, repr(t)
assert P.gabung_baris("a\n\nb") == ("a\n\nb", 1) and P.gabung_baris("one\ntwo") == ("one two", 2)
assert P.bagi_kata("satu dua tiga empat", [1, 1]) == ["satu dua", "tiga empat"]
assert P.bagi_kata("satu", [1, 1]) is None
# dengan kode game: pindah baris dibiarkan seperti asli
(t, ok), = P.terjemah_mesin_teks(["\\C[2]今日は\\C[0]\nいい天気"], pola, "google", sumber="Jepang")
assert ok and "\\C[2]" in t and "\n" in t, repr(t)

# 3. Google gratis: beberapa baris satu permintaan; balasan tidak cocok -> satu per satu
K.clear()
out = P.terjemah_mesin_teks(["一つ目", "二つ目", "三つ目"], pola, "google", sumber="Jepang")
assert len(K) == 1 and len(K[0][1]) == 3 and all(ok for _t, ok in out), K
K.clear()
os.environ["PENERJEMAH_TES_MESIN_GABUNG_RUSAK"] = "1"
out = P.terjemah_mesin_teks(["四つ目", "五つ目"], pola, "google", sumber="Jepang")
del os.environ["PENERJEMAH_TES_MESIN_GABUNG_RUSAK"]
assert [len(k[1]) for k in K] == [1, 1] and all(t.startswith("[MT]") for t, _ok in out), K
K.clear()
P.terjemah_mesin_teks(["六つ目\n七つ目。", "八つ目"], pola, "google", sumber="Jepang")   # kalimat tanpa kode digabung
assert sum(len(k[1]) for k in K) == 2, K

# 4. saringan hasil & menu pendek
assert not P.hasil_mesin_layak("今日は", "今日は", "Jepang")
assert not P.hasil_mesin_layak("今日は", "Hari ini 今日", "Jepang")
assert P.hasil_mesin_layak("今日は", "Hari ini", "Jepang")
assert P._rapikan_pendek("攻撃", "serangan.") == "Serangan" and P._rapikan_pendek("Attack.", "serang.") == "serang."

# 5. DeepL: kode bahasa asal versi DeepL, kelompok besar, konteks; cek key Free/Pro
assert P.DEEPL_SUMBER["zh-CN"] == "ZH" and P.MAKS_KELOMPOK["deepl"][0] == 50
P.SET["deepl_key"] = "x" * 30 + ":fx"
c = P.deepl_cek_key()
assert c["ok"] and c["jenis"] == "Free" and "498.800" in c["pesan"], c
assert P.deepl_cek_key("y" * 30)["jenis"] == "Pro"
P.deepl_cek_key()
st_m = P.mesin_status()
assert st_m["deepl_akun"]["ok"] and st_m["deepl_akun"]["jenis"] == "Free" and "sisa 498.800" in st_m["deepl_akun"]["pesan"], st_m
for kode, kata in (("403", "ditolak"), ("456", "habis")):
    os.environ["PENERJEMAH_TES_DEEPL_KODE"] = kode
    c = P.deepl_cek_key()
    assert not c["ok"] and kata in c["pesan"] and kode in c["pesan"], c
    assert kata in P.mesin_status()["deepl_akun"]["pesan"]
del os.environ["PENERJEMAH_TES_DEEPL_KODE"]
P.SET["deepl_key"] = "z" * 30 + ":fx"                                  # key lain: hasil key lama tidak ditampilkan
assert "deepl_akun" not in P.mesin_status()
P.SET["deepl_key"] = "x" * 30 + ":fx"
assert not P.deepl_cek_key("")["ok"]
K.clear()
P.terjemah_mesin_teks(["回復"], pola, "deepl", sumber="Jepang", jenis=["database"], konteks="menu")
assert K[-1][0] == "deepl" and K[-1][3] == "menu", K

# 5b. kalimat pendek kembar (mode Hemat): menu mesin sekali lalu disalin; dialog TIDAK dibuat draf mesin (dikerjakan AI)
K.clear()
with contextlib.redirect_stdout(io.StringIO()):
    n_menu, n_draf = P.kembar_dengan_mesin(pr)
es = P.muat_entries(pr)["entries"]
hai = [e for e in es if e["original"] in ("はい。", "はい")]
yak = [e for e in es if e["original"] == "薬草"]
# nama item/aktor/skill = istilah game yang juga muncul di dialog: dikerjakan AI sesudah analisis, bukan mesin
assert n_menu == 0 and n_draf == 0, (n_menu, n_draf)
assert all(not e["translation"] and not e.get("draf_mesin") for e in hai), hai
assert all(not e["translation"] for e in yak), yak
dikirim = [x for k in K for x in k[1]]
assert "薬草" not in dikirim and not [x for x in dikirim if x.startswith("はい")], dikirim
assert P.pendek_untuk_mesin({"kind": "sistem", "file": "System.json"})
assert not P.pendek_untuk_mesin({"kind": "database", "file": "data/Items.json"})
assert not P.pendek_untuk_mesin({"kind": "nama", "file": "Map001.json"})
assert not any(e["translation"] for e in es if e["original"] == "手紙")     # tidak kembar: tidak disentuh di sini
# proses 2: baris draf diberi tanda untuk pengecek
pc = P.prompt_cek([(7, "ボブ", "はい。", "Ya."), (8, "", "x", "y")], draf=[7])
assert "7 | ボブ (draf mesin) |" in pc and "8 | - |" in pc and "gaya bicaranya" in pc, pc
e0 = dict(hai[0], draf_mesin=True); P._lepas_meta(e0)
assert "draf_mesin" not in e0                    # diterjemahkan ulang AI: tanda draf dilepas

# 6. isi_dengan_mesin: kalimat terbelah antar-entri dikirim sekali lalu dibagi; nama dikunci; menu pendek
open(P.file_istilah(pr), "w", encoding="utf-8").write("アリス = Alice\n")
es = P.muat_entries(pr)["entries"]
idx = {e["original"]: i for i, e in enumerate(es)}
asli_peta = P.peta_lanjut
P.peta_lanjut = lambda entries, engine: {idx["星がきれい。"]}             # MV aslinya per pesan; dipaksa untuk uji
K.clear()
P.SET["mode_mesin"] = "cadangan"
try:
    with contextlib.redirect_stdout(io.StringIO()):
        n = P.isi_dengan_mesin(pr)
finally:
    P.peta_lanjut = asli_peta
es = P.muat_entries(pr)["entries"]
by = {e["original"]: e for e in es}
assert by["静かな夜だ、"]["sumber"] == "mesin" and by["星がきれい。"]["sumber"] == "mesin", by["静かな夜だ、"]
assert any("静かな夜だ、星がきれい。" in x for k in K for x in k[1]), K
d = by["アリスは今日も\n元気です。"]                                    # MV: satu pesan 2 baris
assert "Alice" in d["translation"] and d["translation"].count("\n") == 1, d
assert any("アリス" not in x and "今日も元気" in x for k in K for x in k[1]), K   # dikirim 1 kalimat, nama jadi token
assert by["手紙"]["sumber"] == "mesin" and all(k[2] == "ja" for k in K), K

# 6b. ditolak SEMUA model AI (teks asli sempat dipakai sementara): hanya kalimat itu yang diisi mesin, semua mode
d = P.muat_entries(pr)
for e in d["entries"]:
    if e["original"] == "手紙":
        e["translation"], e["sumber"] = "手紙", ""
    elif e["original"] == "アリスは今日も\n元気です。":
        e["translation"], e["sumber"] = "", ""
P.simpan_teks(pr, d)
K.clear()
P.SET["mode_mesin"] = "ai"
with contextlib.redirect_stdout(io.StringIO()):
    n = P.isi_dengan_mesin(pr, hanya_asli={"手紙"})
by = {e["original"]: e for e in P.muat_entries(pr)["entries"]}
assert n == 1 and by["手紙"]["sumber"] == "mesin" and by["手紙"]["translation"] != "手紙", by["手紙"]
assert by["アリスは今日も\n元気です。"]["translation"] == ""          # bukan yang ditolak: tidak disentuh
P.SET["mode_mesin"] = "cadangan"

# 7. alur Terjemahkan: proses 2 jalan SESUDAH mesin mengisi (mode cadangan)
urutan = []
asli_isi, asli_cek, asli_perlu = P.isi_dengan_mesin, P.cek_kualitas, P.perlu_cek_otomatis
P.isi_dengan_mesin = lambda pr, kind_pendek=False: urutan.append("pendek" if kind_pendek else "mesin") or 0
P.cek_kualitas = lambda pr, *a, **k: urutan.append("cek")
P.perlu_cek_otomatis = lambda pr: True
try:
    with contextlib.redirect_stdout(io.StringIO()):
        P.terjemah(pr)
finally:
    P.isi_dengan_mesin, P.cek_kualitas, P.perlu_cek_otomatis = asli_isi, asli_cek, asli_perlu
    P.SET["mode_mesin"] = "ai"
assert urutan == ["pendek", "mesin", "cek"], urutan   # Seimbang: menu/sistem pendek lewat mesin dulu, dialog AI, sisa mesin, cek

# 8. Mode terjemahan: satu pilihan, setelan terkait selalu cocok; Lanjutan -> "(diubah)"; pindah dari versi lama
assert P.tebak_mode_tl({}) == "seimbang" and P.tebak_mode_tl({"mode_hemat_batch": True}) == "hemat"
assert P.tebak_mode_tl({"cek_kualitas": "mati"}) == "cepat" and P.tebak_mode_tl({"gerbang_batch": "ketat"}) == "teliti"
P.terapkan_mode_tl("teliti")
assert P.SET["gerbang_batch"] == "ketat" and P.SET["mode_mesin"] == "ai" and P.mode_tl_info()["nama"] == "Teliti"
P.SET["gerbang_batch"] = "longgar"
assert P.mode_tl_info()["nama"] == "Teliti (diubah)" and P.mode_tl_info()["diubah"] == ["gerbang_batch"]
P.terapkan_mode_tl("hemat")
assert P.SET["mode_mesin"] == "campur" and P.SET["mode_hemat_batch"] and P.SET["cek_kualitas"] == "otomatis"
P.terapkan_mode_tl("cepat")
assert P.SET["cek_kualitas"] == "mati" and not P.SET["pengecek_awal"]
json.dump({"mode_hemat_batch": True, "gerbang_batch": "mati"}, open(P.FILE_SET, "w"))
with contextlib.redirect_stdout(io.StringIO()):
    P.muat_pengaturan()
assert P.SET["mode_terjemahan"] == "hemat" and P.SET["mode_mesin"] == "campur", P.SET["mode_terjemahan"]
assert json.load(open(P.FILE_SET))["mode_terjemahan"] == "hemat"
json.dump({"mode_terjemahan": "teliti", "mode_mesin": "cadangan", "mode_hemat_batch": True, "gerbang_batch": "mati"},
          open(P.FILE_SET, "w"))
with contextlib.redirect_stdout(io.StringIO()):
    P.muat_pengaturan()
assert P.SET["mode_mesin"] == "ai" and not P.SET["mode_hemat_batch"], P.SET["mode_mesin"]   # dikunci mode
assert P.SET["gerbang_batch"] == "mati" and P.mode_tl_info()["nama"] == "Teliti (diubah)"     # isian Lanjutan tetap
print("LULUS")
