"""Pesan pertempuran RPG Maker MV/MZ: pesan yang ditempel langsung setelah nama (message skill/item/status tanpa %1)
diberi konteks ke AI, tidak diisi Google/DeepL tanpa konteks, ditandai Cek mutu bila ditulis sebagai perintah
('Serang!'), dan saat Inject diberi spasi pemisah ('Ria menyerang!', bukan 'RiaSerang!').
Pakai: python tests/tes_pesan_tempur.py <folder_kerja>"""
import os, sys, shutil, re
R = os.path.abspath(sys.argv[1]); shutil.rmtree(R, ignore_errors=True); os.makedirs(R)
os.environ["PENERJEMAH_ROOT"] = R
os.environ["PENERJEMAH_TES"] = "1"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import penerjemah as P
P.muat_pengaturan()

E1 = dict(file="Skills.json", path="1/message1", original="Attack!", translation="Serang!", kind="database")
E2 = dict(file="States.json", path="1/message2", original="は倒れた！", translation="dikalahkan!", kind="database")
E3 = dict(file="System.json", path="terms/messages/enemyDamage", original="%1 takes %2 damage!", translation="%1 menerima %2 kerusakan!", kind="sistem")
E4 = dict(file="Skills.json", path="1/description", original="Basic attack.", translation="Serangan dasar.", kind="database")
E5 = dict(file="Skills.json", path="3/message1", original="%1 attacks!", translation="%1 menyerang!", kind="database")
assert [P.pesan_tempur_mv(e) for e in (E1, E2, E3, E4, E5)] == ["tempel", "tempel", "pola", None, "pola"]
assert P.rapikan_pesan_tempel(E2, "dikalahkan!") == " dikalahkan!" and P.rapikan_pesan_tempel(E2, " dikalahkan!") == " dikalahkan!"
assert P.rapikan_pesan_tempel(E3, "%1 menerima") == "%1 menerima" and P.rapikan_pesan_tempel(E1, "'s attack!") == "'s attack!"
pola = P.pola_engine_nama("MV") if hasattr(P, "pola_engine_nama") else re.compile(r"\\[A-Za-z]+\[\d+\]|%\d")
assert "pesan_tempel" in P.cek_mutu(E1, [], pola) and "pesan_tempel" not in P.cek_mutu(E2, [], pola)
assert "pesan_tempel" not in P.cek_mutu(E3, [], pola) and "pesan_tempel" not in P.cek_mutu(E4, [], pola)
assert "pesan_tempel" in P.HINT_MUTU and "pesan_tempel" in P.LABEL_MUTU
print("  ok: pesan tempel/pola dikenali, spasi pemisah, Cek mutu menandai 'Serang!'")

# Inject: spasi pemisah ditulis ke Skills.json / States.json
import json, io, contextlib
def tulis(p, data):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, "w", encoding="utf-8").write(data)
G = os.path.join(R, "_game", "Tempur MV")
tulis(os.path.join(G, "www", "index.html"), "<html><body><script src='js/rpg_core.js'></script></body></html>")
tulis(os.path.join(G, "www", "js", "rpg_core.js"), "// core")
tulis(os.path.join(G, "www", "js", "plugins.js"), "var $plugins =\n[];\n")
sistem = {"gameTitle": "Tes", "terms": {"basic": [], "commands": [], "params": [], "messages": {"enemyDamage": "%1は %2 のダメージを受けた！"}},
          "elements": [], "skillTypes": [], "weaponTypes": [], "armorTypes": [], "equipTypes": [], "currencyUnit": "G"}
tulis(os.path.join(G, "www", "data", "System.json"), json.dumps(sistem, ensure_ascii=False))
for n in ("Actors", "Classes", "Items", "Weapons", "Armors", "Enemies", "Troops", "Animations", "Tilesets", "MapInfos", "CommonEvents"):
    tulis(os.path.join(G, "www", "data", n + ".json"), "[null]")
tulis(os.path.join(G, "www", "data", "Skills.json"), json.dumps([None, {"id": 1, "name": "攻撃", "description": "", "message1": "の攻撃！", "message2": "", "note": ""}], ensure_ascii=False))
tulis(os.path.join(G, "www", "data", "States.json"), json.dumps([None, {"id": 1, "name": "戦闘不能", "message1": "は倒れた！", "message2": "を倒した！", "message3": "", "message4": "は立ち上がった！", "note": ""}], ensure_ascii=False))
pr = P.siapkan_game(G)
with contextlib.redirect_stdout(io.StringIO()):
    es = P.mv_ekstrak(pr)
tl = {"の攻撃！": "menyerang!", "は倒れた！": "tumbang!", "を倒した！": "dikalahkan!", "は立ち上がった！": " bangkit kembali!",
      "%1は %2 のダメージを受けた！": "%1 menerima %2 kerusakan!", "攻撃": "Serang", "戦闘不能": "Tak Berdaya"}
for e in es:
    e["translation"] = tl.get(e["original"], "")
P.simpan_teks(pr, {"engine": "MV", "varian": "", "entries": es})
P.SET["qa_sebelum_inject"] = False
with contextlib.redirect_stdout(io.StringIO()):
    assert P.aksi_inject(pr, None) is True
sk = json.load(open(os.path.join(G, "www", "data", "Skills.json"), encoding="utf-8"))
st = json.load(open(os.path.join(G, "www", "data", "States.json"), encoding="utf-8"))
sy = json.load(open(os.path.join(G, "www", "data", "System.json"), encoding="utf-8"))
assert sk[1]["message1"] == " menyerang!" and sk[1]["name"] == "Serang", sk[1]
assert st[1]["message1"] == " tumbang!" and st[1]["message2"] == " dikalahkan!" and st[1]["message4"] == " bangkit kembali!", st[1]
assert sy["terms"]["messages"]["enemyDamage"] == "%1 menerima %2 kerusakan!"
print("  ok: Inject memberi spasi pemisah pada pesan yang ditempel ke nama; nama & pesan %1 tidak diubah")
print("LULUS tes_pesan_tempur")
