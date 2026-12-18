"""Uji saringan baris kode per engine: nama file, pengenal, potongan kode, warna, hash, label, jalur node dikenali
sesuai engine-nya; kalimat biasa (Jepang, Inggris, Korea, Indonesia, ...) tidak ikut tersaring; tanda "bukan kode"
dari editor bertahan setelah Ekstrak ulang. Pakai: python tests/tes_saring_engine.py <folder_kerja>"""
import os, sys, shutil
R = os.path.abspath(sys.argv[1]); shutil.rmtree(R, ignore_errors=True); os.makedirs(R)
os.environ["PENERJEMAH_ROOT"] = R
os.environ["PENERJEMAH_TES"] = "1"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import penerjemah as P
P.muat_pengaturan()


def pola(eng):
    return P.pola_engine(type("Pr", (), {"engine": eng})())


def alasan(t, eng, kind="dialog"):
    return P.alasan_kode({"original": t, "kind": kind}, eng, pola(eng))


SEMUA = sorted(P.SARING_ENGINE)
assert {"UNITY", "GODOT", "UNREAL", "GAMEMAKER", "MV", "MZ", "RGSS", "RENPY", "TYRANO", "KIRIKIRI", "WOLF", "RM2K",
        "TWINE"} <= set(SEMUA)
assert set(P.VN_ENGINE) <= set(SEMUA), set(P.VN_ENGINE) - set(SEMUA)

# 1) kalimat/teks tampilan biasa tidak tersaring di engine mana pun
KALIMAT = """「おはよう、先輩！」|……|！？|「……」|今日はいい天気ですね。|選択肢一|学校へ行く|セーブ|第一章　始まり
ここは学校だ。!w500@|家で$1を待つ。|【春香】「行こう」|春香ルート|共通ルート開始|Ｈシーン|ＣＧモード|おまけ
Hello there!|Mr. Smith|Lv. 5|HP|OK|Yes/No|On/Off|e-mail|I'm learning C++ now.|Wait... what?!|iPhone|McDonald
DeLuca|MacArthur|100%? No way!|Chapter 1|Day 3|1st Floor|A+|R&D|Q&A|#1 fan|@everyone|$100 please|x2|5:00 PM
:)|^_^|T_T|o_O|Score: {0}|Press [Z] to continue|I see (sort of)|for example: this|let me see; ok|new record: 100
return to title|Love = pain.|New Game|Continue|Load Game|Quit|YouTube|Start/Stop|Attack|Ice Cream|Hello(world) haha
He said "yes"; she said "no".|Is 1 + 1 = 2? Yes.|www is down|Note: it's fine|The end.|Save Slot 1|Lv.99 Max|AT&T
Q1: What is it?|Kamu yakin?|你好，世界！|안녕하세요|3일 후에 봐요|2015 год|¿Qué pasa?|I <3 you|Wait--|-- end --
*sigh*|~♪|TheEnd|<Thinking...>|<I see>|Hello, world!|Yes,No|and/or,either/or|ON/OFF|BGM/SE/VOICE|HP+10,MP+5
A/B|Wait...what?!|「こんにちは」|Queen: I am SAD/ANGRY today.|Lv.{lv}|Ok|???|Press A/B to continue
Hi {name}, welcome!|Ya/Tidak|Mother>Father|女王「BASE/HD/FC」って何？|I'll be back... 3/4 done, OK?
<color=red>Danger</color>|Queen: Get out of my castle!|Sound Test|Gallery|Extra|Config""".replace("\n", "|").split("|")
def tertutup_pola(t, eng):
    """Baris yang seluruhnya sudah dianggap kode oleh pola engine itu sendiri (mis. "<I see>" di RPG Maker) memang
    tidak pernah diterjemahkan, jadi boleh masuk Dilewati."""
    p = pola(eng)
    return p is not None and not P._RE_S_HURUF.search(p.sub("", t))


salah = [(e, t, alasan(t, e)) for e in SEMUA for t in KALIMAT if alasan(t, e) and not tertutup_pola(t, e)]
assert not salah, salah[:12]
print(f"  ok: {len(KALIMAT)} kalimat biasa x {len(SEMUA)} engine, tidak ada yang tersaring")

# 2) sampah per engine: [(teks, alasan, engine yang wajib menyaring)]
TABEL = ("UNITY", "GODOT", "UNREAL", "GAMEMAKER", "MV", "RENPY", "TWINE", "TYRANO", "WOLF", "SIGLUS", "FVP", "NEXAS")
VN = ("TYRANO", "KIRIKIRI", "WOLF", "SIGLUS", "YURIS", "FVP", "NEXAS", "SOFTPAL", "CATSYSTEM2", "MAJIRO", "RM2K")
SAMPAH = [
    ("Queen.{q_default},BASE/HD/FC+NOSE,BASE/HD/FC/EYE>SAD", "aset", SEMUA),
    ("bgm/title.ogg", "file", SEMUA), ("image/chara/haruka_smile.png", "file", SEMUA),
    ("背景/教室.png", "file", SEMUA), ("res://scenes/main.tscn", "file", SEMUA), ("se_door.wav", "file", SEMUA),
    ("#ff0000", "warna", SEMUA), ("rgb(255,0,0)", "warna", SEMUA),
    ("0123456789abcdef0123", "hash", SEMUA), ("d3b07384-d9a3-4e7c-9c5f-1a2b3c4d5e6f", "hash", SEMUA),
    ("100", "angka", SEMUA), ("１２３", "angka", SEMUA), ("3/5", "angka", SEMUA),
    ("bg_room", "ident", TABEL), ("SE_DOOR_01", "ident", TABEL), ("bg01", "ident", TABEL), ("ev012a", "ident", TABEL),
    ("ui.menu.title", "ident", TABEL), ("playerName", "ident", TABEL), ("PlayerNameText", "ident", TABEL),
    ("UnityEngine.UI.Text", "ident", TABEL),
    ("f.flag = 1", "kode", TABEL), ("$gameVariables.setValue(1, 10);", "kode", TABEL),
    ("if (a == 1) { b(); }", "kode", TABEL), ("var x = 5", "kode", TABEL), ("function hello() {", "kode", TABEL),
    ("春香_好感度 = 3", "kode", TABEL + ("RM2K",)),
    ('{"a": 1}', "json", TABEL), ('["a", "b"]', "json", TABEL),
    ("フラグ_春香", "label", TABEL + ("RM2K",)), ("@bg01", "awalan", VN), ("$flag", "awalan", VN),
    ("sf.clear", "kode", ("TYRANO", "KIRIKIRI")),
    ("Panel/VBox/Label", "node", ("GODOT",)), ("../Player", "node", ("GODOT",)), ("HUD/HealthBar", "node", ("GODOT",)),
    ("VBoxContainer/Label2", "node", ("GODOT",)),
    ("/Game/Maps/Level01", "file", ("UNREAL",)),
    ("<color=#fff></color>", "tag", ("UNITY", "GODOT", "SIGLUS")), ("{name}", "tag", ("UNITY", "UNREAL", "RENPY")),
    ("\\C[2]\\C[0]", "tag", ("MV", "MZ", "RGSS", "WOLF")),
]
for t, a, engs in SAMPAH:
    for e in engs:
        assert alasan(t, e) == a, (t, e, alasan(t, e), a)
assert alasan("BGM/SE/VOICE", "GODOT") is None and alasan("Start/Stop/Pause", "GODOT") is None
assert alasan("bg_room", "RM2K") is None                  # RPG Maker 2000: tanpa aturan pengenal (nama database)
assert alasan("@everyone", "SIGLUS") is None and alasan("@bg01", "UNITY") is None
assert alasan("bg_room_01", "UNITY", kind="nama") is None   # nama tokoh tidak pernah disaring
print(f"  ok: {len(SAMPAH)} contoh sampah tersaring sesuai engine-nya")

# 3) alasan disimpan, dan tanda "bukan kode" bertahan setelah Ekstrak ulang (penandaan ulang sebelum tanda dibawa)
es = [{"original": "bg_room", "translation": "", "kind": "dialog"},
      {"original": "Hello there!", "translation": "", "kind": "dialog"}]
P.tandai_dilewati(es, pola("UNITY"), "UNITY")
assert es[0]["dilewati"] and es[0]["kode_aset"] and es[0]["alasan_kode"] == "ident" and not es[1].get("dilewati")
assert P.bagian_untuk(es[0], "UNITY")[0] == "dilewati.json"
es[0]["bukan_kode"] = True                       # dibawa dari proyek lama setelah tandai_dilewati
assert P.rapikan_kode_aset(es, "UNITY", pola("UNITY")) == 1
assert not es[0].get("dilewati") and not es[0].get("kode_aset") and not es[0].get("alasan_kode")
assert P.rapikan_kode_aset(es, "UNITY", pola("UNITY")) == 0
print("  ok: alasan tercatat, 'bukan kode' bertahan setelah Ekstrak ulang")

# 4) proyek lama: terjemahan baris yang kini tersaring disimpan untuk dikembalikan
e = {"original": "se_door.wav", "translation": "pintu.wav", "kind": "dialog"}
assert P.rapikan_kode_aset([e], "WOLF", pola("WOLF")) == 1
assert e["translation"] == "se_door.wav" and e["tl_sebelum_kode"] == "pintu.wav" and e["alasan_kode"] == "file"
print("LULUS tes_saring_engine")
