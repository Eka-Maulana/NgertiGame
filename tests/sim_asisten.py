"""Simulasi Asisten perbaikan: game buatan untuk semua engine dengan masalah yang penyebabnya sudah diketahui, lalu diukur
apakah penyebabnya ditebak benar, perbaikannya berhasil, dan game sehat tidak diganggu. Semua kalimat karangan sendiri.
Pakai: python tests/sim_asisten.py <folder_kerja> [latih|uji|semua] [--repo folder] [--json hasil.json] [--tanpa-ai] [--hanya kata]
Kelompok 'latih' dipakai saat memperbaiki; kelompok 'uji' disisihkan dan hanya dilihat angkanya."""
import contextlib
import io
import json
import os
import re
import shutil
import struct
import sys
import time
from collections import Counter

ARG = [a for a in sys.argv[1:] if not a.startswith("--")]


def opsi(nama, bawaan=None):
    return sys.argv[sys.argv.index(nama) + 1] if nama in sys.argv else bawaan


for _n in ("--repo", "--json", "--hanya", "--bagian"):
    if opsi(_n) in ARG:
        ARG.remove(opsi(_n))
R = os.path.abspath(ARG[0])
REPO = os.path.abspath(opsi("--repo", os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
shutil.rmtree(R, ignore_errors=True)
os.makedirs(R)
os.environ["PENERJEMAH_ROOT"] = R
os.environ["PENERJEMAH_TES"] = "1"
sys.stdin = open(os.devnull)                             # pertanyaan aplikasi dijawab dengan pilihan bawaan
sys.path.insert(0, REPO)
import penerjemah as P  # noqa: E402
P.muat_pengaturan()

JA = ["今日はとてもいい天気ですね。", "駅前の本屋で待ち合わせをしよう。", "この道をまっすぐ行くと海が見えます。", "誰かが窓をたたく音がした。",
      "明日の試験の準備はもう終わった？", "古い時計が静かに時を刻んでいる。", "お茶を入れたから少し休もうよ。", "地図によると村はもうすぐだ。",
      "雨がやむまでここにいてもいいですか？", "朝ごはんはパンとスープにしましょう。", "先生はいつも同じ席に座っている。", "箱の中には小さな鍵が入っていた。",
      "風が強いから帽子を押さえてね。", "花火大会は来週の土曜日です。", "猫が屋根の上で眠っている。", "川の向こうに古い塔が見えた。",
      "約束の時間に遅れてごめんなさい。", "この扉は内側からしか開かない。", "旅の商人が市場に戻ってきた。", "焚き火を囲んでみんなで歌った。"]
EN = ["The rain finally stopped this morning.", "We should meet near the old station.", "I left the lantern beside the door.",
      "Nobody has seen the baker since Monday.", "Can you help me carry these boxes?", "The bridge was closed for repairs.",
      "My brother painted this boat himself.", "There is a quiet village behind the hill.", "Please close the window before you leave.",
      "The librarian smiled and waved at us.", "A warm wind came from the sea.", "They found a small key under the carpet.",
      "It takes three days to cross the valley.", "Have you ever climbed that tower?", "She keeps old letters in a tin box.",
      "The market opens at seven every day.", "I promised to water the plants.", "Dinner will be ready in ten minutes.",
      "Someone knocked twice and walked away.", "The map ends at the edge of the forest."]
ZH = ["今天的天气真不错，我们出去走走吧。", "他把旧地图放在桌子上。", "你有没有听到外面的声音？", "这条路一直通到海边。", "明天的考试你准备好了吗？",
      "老师每天都坐在同一个位置。", "我们在车站前面见面吧。", "雨停之前可以待在这里吗？", "箱子里有一把小小的钥匙。", "村子就在山的后面。",
      "她把信都收在一个铁盒里。", "风很大，请把窗户关上。", "晚饭十分钟以后就好了。", "有人敲了两下门就走了。", "那座桥正在修理，不能过去。"]
KO = ["오늘은 날씨가 정말 좋네요.", "역 앞에서 만나기로 했어요.", "창문을 닫고 나가 주세요.", "그는 낡은 지도를 책상 위에 놓았다.", "내일 시험 준비는 다 했어?",
      "비가 그칠 때까지 여기 있어도 될까요?", "상자 안에는 작은 열쇠가 있었다.", "마을은 언덕 뒤에 있습니다.", "누군가 문을 두 번 두드렸다.", "저녁은 십 분 뒤에 준비됩니다.",
      "이 길을 따라가면 바다가 보여요.", "선생님은 항상 같은 자리에 앉는다."]
RU = ["Сегодня очень хорошая погода.", "Мы встретимся у старого вокзала.", "Закройте окно перед уходом, пожалуйста.", "В коробке лежал маленький ключ.",
      "Деревня находится за холмом.", "Кто-то дважды постучал в дверь.", "Ты готов к завтрашнему экзамену?", "Мост закрыт на ремонт.",
      "Она хранит старые письма в шкафу.", "Ужин будет готов через десять минут."]
ES = ["La lluvia paró por fin esta mañana.", "Nos vemos junto a la vieja estación.", "Dejé la lámpara al lado de la puerta.",
      "¿Puedes ayudarme a llevar estas cajas?", "El puente está cerrado por reparación.", "Hay un pueblo tranquilo detrás de la colina.",
      "Alguien llamó dos veces y se fue.", "La cena estará lista en diez minutos."]
ZHT = ["今天的天氣真不錯，我們出去走走吧。", "他把舊地圖放在桌子上。", "你有沒有聽到外面的聲音？", "這條路一直通到海邊。", "明天的考試你準備好了嗎？",
       "老師每天都坐在同一個位置。", "我們在車站前面見面吧。", "雨停之前可以待在這裡嗎？", "箱子裡有一把小小的鑰匙。", "村子就在山的後面。",
       "她把信都收在一個鐵盒裡。", "風很大，請把窗戶關上。", "晚飯十分鐘以後就好了。", "有人敲了兩下門就走了。", "那座橋正在修理，不能過去。"]
BHS = {"zht": ZHT, "ja": JA, "en": EN, "zh": ZH, "ko": KO, "ru": RU, "es": ES}


def kal(bhs, a, n=1):
    d = BHS[bhs]
    out = []
    for i in range(a, a + n):
        t = d[i % len(d)]
        out.append(t if i < len(d) else t[:-1] + ("" if bhs in ("ja", "zh", "zht") else " ") + str(i) + t[-1])
    return out if n > 1 else out[0]


def tulis(g, rel, isi, enc="utf-8"):
    p = os.path.join(g, *rel.split("/"))
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "wb") as f:
        f.write(isi if isinstance(isi, (bytes, bytearray)) else isi.encode(enc))
    return p


KASUS = []


def kasus(grup, id_, engine, sebab, bisa=None):
    """sebab: kode resep yang diharapkan, 'sehat', atau penyebab yang hanya bisa dijelaskan."""
    def bungkus(fn):
        KASUS.append({"grup": grup, "id": id_, "engine": engine, "sebab": sebab, "buat": fn,
                      "bisa": (sebab in P.__dict__.get("RESEP_ENGINE", {}) or sebab in SEMUA_RESEP) if bisa is None else bisa})
        return fn
    return bungkus


SEMUA_RESEP = {"tag_teks", "ks_luar", "ks_ekstensi", "berkas_teks", "note_teks", "arg_plugin", "rpy_fungsi", "ns_perintah", "tw_makro",
               "gd_properti", "gm_longgar", "art_tag", "ue_bahasa", "enkoding", "bahasa_lain"}


# ================================================================ kerangka game per engine
def ks_dialog(bhs, a, n):
    return "\r\n".join(["*start"] + [f"{t}[l][r]" if i % 2 else f"{t}[p]" for i, t in enumerate(kal(bhs, a, n))]) + "\r\n"


def g_tyrano(g, bhs="ja", n=60, tambah="", lain=None, a=0):
    tulis(g, "index.html", "<html><body></body></html>")
    tulis(g, "data/scenario/first.ks", ks_dialog(bhs, a, n // 2) + tambah)
    tulis(g, "data/scenario/scene2.ks", ks_dialog(bhs, a + n // 2, n - n // 2))
    tulis(g, "data/system/Config.tjs", ";System.title = game\n")
    for k, v in (lain or {}).items():
        tulis(g, k, v)


def g_kiri(g, bhs="ja", n=60, tambah="", lain=None, a=0, enc="cp932", arsip=False):
    f = {"scenario/first.ks": (ks_dialog(bhs, a, n // 2) + tambah).encode(enc), "scenario/bab2.ks": ks_dialog(bhs, a + n // 2, n - n // 2).encode(enc)}
    f.update({k: v if isinstance(v, bytes) else v.encode(enc) for k, v in (lain or {}).items()})
    if arsip:
        os.makedirs(g, exist_ok=True)
        f["startup.tjs"] = b'Scripts.execStorage("system/Initialize.tjs");\r\n'
        P.xp3_tulis(os.path.join(g, "data.xp3"), f)
    else:
        tulis(g, "startup.tjs", 'Scripts.execStorage("system/Initialize.tjs");\r\n')
        for k, v in f.items():
            tulis(g, k, v)
    tulis(g, "krkr.exe", b"MZ" + bytes(100))


def mv_cmd(kode, par, ind=0):
    return {"code": kode, "indent": ind, "parameters": par}


def g_mv(g, mz=False, bhs="ja", n=30, cmds=None, items=None, lain=None, a=0, peta_hilang=0, plugin=None, www=False):
    akar = "www/" if www else ""
    tulis(g, akar + ("js/rmmz_core.js" if mz else "js/rpg_core.js"), 'Utils.RPGMAKER_NAME = "%s";\nUtils.RPGMAKER_VERSION = "%s";\n' % (("MZ", "1.6.0") if mz else ("MV", "1.6.2")))
    tulis(g, akar + "index.html", "<html></html>")
    tulis(g, akar + "js/plugins.js", "var $plugins =\n" + json.dumps(plugin or [{"name": "Quest", "status": True, "description": "", "parameters": {}}], ensure_ascii=False) + ";\n")
    lst = []
    for t in kal(bhs, a, n):
        lst += [mv_cmd(101, ["", 0, 0, 2] + (["Mira"] if mz else [])), mv_cmd(401, [t])]
    lst += (cmds or []) + [mv_cmd(0, [])]
    ev = {"id": 1, "name": "EV001", "note": "", "pages": [{"list": lst}], "x": 1, "y": 1}
    tulis(g, akar + "data/Map001.json", json.dumps({"displayName": "", "note": "", "events": [None, ev]}, ensure_ascii=False))
    info = [None] + [{"id": i, "name": f"MAP{i:03d}", "order": i, "parentId": 0} for i in range(1, 2 + peta_hilang)]
    tulis(g, akar + "data/MapInfos.json", json.dumps(info))
    tulis(g, akar + "data/System.json", json.dumps({"gameTitle": "Bukit Angin", "currencyUnit": "G", "elements": [""], "skillTypes": [""], "weaponTypes": [""],
                                                    "armorTypes": [""], "equipTypes": [""], "terms": {"basic": [], "commands": [], "params": [], "messages": {}}}))
    for f in ("Actors", "Classes", "Skills", "Weapons", "Armors", "Enemies", "States", "Troops", "CommonEvents"):
        tulis(g, akar + f"data/{f}.json", "[null]")
    tulis(g, akar + "data/Items.json", json.dumps([None] + (items or [{"id": 1, "name": kal(bhs, 3)[:6], "description": kal(bhs, 4), "note": ""}]), ensure_ascii=False))
    for k, v in (lain or {}).items():
        tulis(g, akar + k, v)


def rs(t, enc="utf-8"):
    return P.RStr(t.encode(enc), {P.RSym("E"): True} if enc == "utf-8" else {})


def robj(kelas, **iv):
    return P.RObj(P.RSym(kelas), {P.RSym("@" + k): v for k, v in iv.items()})


def g_rgss(g, var="VXAce", bhs="ja", n=30, catatan=None, lain=None, a=0, enc="utf-8", peta_hilang=0):
    ext, dll = {"VXAce": (".rvdata2", "RGSS301"), "VX": (".rvdata", "RGSS202E"), "XP": (".rxdata", "RGSS104E")}[var]
    cm = lambda c, p: robj("RPG::EventCommand", code=c, indent=0, parameters=p)
    lst = []
    for t in kal(bhs, a, n):
        if var == "XP":
            lst += [cm(101, [rs(t, enc)])]
        else:
            lst += [cm(101, [rs("", enc), 0, 0, 2]), cm(401, [rs(t, enc)])]
    lst.append(cm(0, []))
    hal = robj("RPG::Event::Page", list=lst)
    ev = robj("RPG::Event", id=1, name=rs("EV001", enc), pages=[hal])
    d = os.path.join(g, "Data")
    os.makedirs(d)
    P.rgss_tulis(os.path.join(d, "Map001" + ext), robj("RPG::Map", display_name=rs("", enc), note=rs("", enc), events=P.RHash({kunci_int(1): ev})))
    info = P.RHash({kunci_int(i): robj("RPG::MapInfo", name=rs(f"MAP{i}", enc), order=i) for i in range(1, 2 + peta_hilang)})
    P.rgss_tulis(os.path.join(d, "MapInfos" + ext), info)
    items = [None] + [robj("RPG::Item", id=i + 1, name=rs(kal(bhs, 3 + i)[:6], enc), description=rs(kal(bhs, 4 + i), enc), note=rs(c, enc))
                      for i, c in enumerate(catatan or [""])]
    P.rgss_tulis(os.path.join(d, "Items" + ext), items)
    P.rgss_tulis(os.path.join(d, "Scripts" + ext), [])
    tulis(g, "Game.ini", f"[Game]\r\nLibrary=System\\{dll}.dll\r\nScripts=Data\\Scripts{ext}\r\nTitle=Tes\r\n")
    for k, v in (lain or {}).items():
        tulis(g, k, v)


def kunci_int(i):
    return P._KunciR(i)


def g_renpy(g, bhs="en", n=30, tambah="", lain=None, a=0):
    b = ["define m = Character(\"Mira\")", "", "label start:"]
    for i, t in enumerate(kal(bhs, a, n)):
        b.append(f"    {'m ' if i % 2 else ''}\"{t}\"")
    b += ["    return", ""]
    tulis(g, "game/script.rpy", "\n".join(b) + tambah)
    tulis(g, "renpy/__init__.py", "")
    tulis(g, "renpy/vc_version.py", "version = u'8.1.3.23091805'\n")
    for k, v in (lain or {}).items():
        tulis(g, k, v)


def g_godot(g, bhs="en", n=20, tambah=None, a=0, pck=False):
    f = {"project.binary": b"ECFG" + bytes(4), "scenes/main.tscn": '[gd_scene format=2]\n\n[node name="Root" type="Control"]\n\n' + "\n".join(
        f'[node name="L{i}" type="Label" parent="."]\ntext = "{t}"\n' for i, t in enumerate(kal(bhs, a, n)))}
    f.update(tambah or {})
    for k, v in f.items():
        tulis(g, k, v)


def g_ns(g, bhs="ja", n=30, kepala="", isi="", enc="cp932", a=0, lain=None):
    b = ["*define", kepala.strip("\n"), "game", "*start", 'bg "bg\\room.png",1']
    for i, t in enumerate(kal(bhs, a, n)):
        b.append((("`" if ord(t[0]) < 128 else "") + t) + "\\")
    b += [isi.strip("\n"), "end", ""]
    tulis(g, "0.txt", "\r\n".join(b).replace("\n", "\r\n").replace("\r\r", "\r"), enc)
    tulis(g, "arc.nsa", bytes(6))
    for k, v in (lain or {}).items():
        tulis(g, k, v, enc)


def pf8(files):
    import hashlib
    names = [(k, k.replace("/", "\\").encode()) for k in files]
    isz = 4 + sum(4 + len(n) + 12 for _, n in names)
    pos, idx = 7 + isz, bytearray(struct.pack("<I", len(names)))
    for k, n in names:
        idx += struct.pack("<I", len(n)) + n + struct.pack("<III", 0, pos, len(files[k]))
        pos += len(files[k])
    key = hashlib.sha1(bytes(idx)).digest()
    out = bytearray(b"pf8" + struct.pack("<I", isz) + idx)
    for k, _ in names:
        out += bytes(b ^ key[i % 20] for i, b in enumerate(files[k]))
    return bytes(out)


def g_art(g, bhs="ja", n=20, tag="", lain=None, a=0):
    b = ["astver = 2.0", "ast = {"]
    for i, t in enumerate(kal(bhs, a, n)):
        b.append(f'\tblock_{i:05d} = {{\n\t\t{{"bg", file="bg{i:02d}"}},\n\t\ttext = {{ ja = {{ {{ name = {{"春香"}}, "{t}" }} }} }},\n\t\t{tag if i == 1 else ""}\n\t}},')
    b.append("}\n")
    f = {"script/main.ast": "\n".join(b).encode(), "system/ui.lua": b"x=1"}
    f.update({k: v.encode() for k, v in (lain or {}).items()})
    tulis(g, "root.pfs", pf8(f))
    tulis(g, "Artemis.exe", b"MZ")


def g_twine(g, bhs="en", n=20, isi="", fmt="SugarCube", ver="2.36.1", a=0, bagian=None):
    import html
    esc = lambda t: html.escape(t, quote=True)
    p = []
    for i, t in enumerate(kal(bhs, a, n)):
        p.append(f'<tw-passagedata pid="{i + 1}" name="P{i}" tags="" position="0,0" size="1,1">{esc(t + chr(10) + (isi if i == 1 else "") + chr(10) + f"[[Lanjut|P{(i + 1) % n}]]")}</tw-passagedata>')
    for i, (nm, tg, t) in enumerate(bagian or ()):
        p.append(f'<tw-passagedata pid="{n + i + 1}" name="{nm}" tags="{tg}" position="0,0" size="1,1">{esc(t)}</tw-passagedata>')
    tulis(g, "cerita.html", f'<html><body><tw-storydata name="Cerita" startnode="1" creator="Twine" format="{fmt}" format-version="{ver}" options="">'
          + "".join(p) + "</tw-storydata></body></html>")


def gm_data(teks):
    gen8 = bytearray(8)
    pos = 8 + 8 + len(gen8) + 8 + 4 + 4 * len(teks)
    ptr, badan = [], bytearray()
    for t in teks:
        raw = t.encode("utf-8")
        ptr.append(pos + len(badan))
        badan += struct.pack("<I", len(raw)) + raw + b"\0"
        badan += bytes((-len(badan)) % 4)
    strg = struct.pack("<I", len(teks)) + b"".join(struct.pack("<I", x) for x in ptr) + bytes(badan)
    struct.pack_into("<I", gen8, 0, ptr[0] + 4)
    ch = b"GEN8" + struct.pack("<I", len(gen8)) + bytes(gen8) + b"STRG" + struct.pack("<I", len(strg)) + strg
    ch += b"TXTR" + struct.pack("<I", 16) + bytes(16) + b"AUDO" + struct.pack("<I", 4) + bytes(4)
    return b"FORM" + struct.pack("<I", len(ch)) + ch


def g_gm(g, teks, lain=None, n=20, bhs="en", a=0):
    tulis(g, "data.win", gm_data(["Bukit", "obj_player", "gml_Script_scr_text", "spr_door", "save.ini"] + kal(bhs, a, n) + teks))
    tulis(g, "Game.exe", b"MZ")
    for k, v in (lain or {}).items():
        tulis(g, k, v)


def g_ue(g, bud, lain=None, asli="en"):
    meta = P.UE_LOCMETA_MAGIC + b"\x01" + P._ue_fstr(asli) + P._ue_fstr(asli + "/Game.locres")
    L = "Game/Content/Localization/Game/"
    for b, isi in bud.items():
        tulis(g, L + b + "/Game.locres", P.ue_locres_tulis({"versi": 2, "ns": [("Dialog", 0x1234, [(k, 0x55, 0x9999, t) for k, t in isi])]}))
    tulis(g, L + "Game.locmeta", meta)
    os.makedirs(os.path.join(g, "Engine", "Binaries"), exist_ok=True)
    for k, v in (lain or {}).items():
        tulis(g, k, v)


# ---------------------------------------------------------------- engine skrip biner Jepang dalam enkoding/bahasa lain
VN_BINER = {"NsGame": "NSCRIPTER", "BgiGame": "BGI", "WillGame": "WILLPLUS", "Cs2Game": "CATSYSTEM2", "YuGame": "YURIS", "FvpGame": "FVP",
            "CircusGame": "CIRCUS", "SilkyGame": "SILKY", "MajiroLooseGame": "MAJIRO", "SoftpalGame": "SOFTPAL", "AgeGame": "AGE",
            "EscudeGame": "ESCUDE", "ItufuruGame": "ITUFURU", "HexenGame": "HEXENHAUS", "Rm2kGame": "RM2K", "WolfGame": "WOLF",
            "QlieGame": "QLIE", "NexasGame": "NEXAS", "EntisGame": "ENTIS", "SigPolos": "SIGLUS"}
RE_JP_RUN = re.compile(r"[\u3040-\u30ff\u3400-\u9fff\uff66-\uff9f々ー〆、。！？…・～]*[\u3040-\u30ff\u3400-\u9fff々ー][\u3040-\u30ff\u3400-\u9fff\uff66-\uff9f々ー〆、。！？…・～]*")
_VN = {}


def sampel_vn(varian):
    """Bangun semua game buat_sampel.py dalam bahasa/enkoding lain: setiap potongan teks Jepang diganti kalimat dari
    kumpulan bahasa tujuan, enkodingnya ikut diganti. -> (folder, peta teks Jepang -> pengganti)"""
    if varian in _VN:
        return _VN[varian]
    bhs, enc = {"ja": ("ja", "cp932"), "zh": ("zh", "gbk"), "ko": ("ko", "cp949"), "ru": ("ru", "cp932"), "en": ("en", "cp932"),
                "big5": ("zht", "big5"), "es": ("es", "cp932")}[varian]
    src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "buat_sampel.py"), encoding="utf-8").read()
    peta, no = {}, Counter()

    def ganti(m):
        t = m.group(0)
        if t not in peta:
            panjang = len(t) >= 6 or t[-1] in "。！？…"
            no["p" if panjang else "k"] += 1
            i = no["p" if panjang else "k"]
            kali = BHS[bhs][i % len(BHS[bhs])]
            if bhs == "es":                               # cp932 tidak punya huruf beraksen; rilis seperti ini menulisnya polos
                kali = "".join(c for c in __import__("unicodedata").normalize("NFD", kali) if c.isascii() or c == "?").lstrip("¿")
            if not panjang:
                kata = re.findall(r"[^\W\d_]+", kali)
                kali = max(kata, key=len)[:6] if bhs in ("zh", "zht") else max(kata, key=len)
            if i > len(BHS[bhs]):
                kali = kali[:-1] + str(i // len(BHS[bhs])) + kali[-1] if panjang or bhs in ("zh", "zht", "ko") else \
                    kali + " " + ["ii", "iii", "iv", "vi", "vii"][min(4, i // len(BHS[bhs]) - 1)]
            peta[t] = kali.replace('"', "")
        return peta[t]
    akar = os.path.join(R, "_vn", varian)
    os.makedirs(akar)
    if bhs != "ja":
        bagian = re.split(r"(テストpass|\\xe[0-9a-f])", src)
        src = "".join(RE_JP_RUN.sub(ganti, b) if i % 2 == 0 else b for i, b in enumerate(bagian))
        src = src.replace('"cp932"', f'"{enc}"').replace(f'"テストpass".encode("{enc}")', '"テストpass".encode("cp932")')
    # tiap blok game berdiri sendiri: yang gagal dibangun dalam enkoding ini dilewati
    blok = re.split(r"(?m)^(?=# ---------------- )", src)
    env = {"__name__": "__main__", "__file__": __file__}
    argv, sys.argv = sys.argv, ["buat_sampel.py", akar]
    kepala = blok[0].replace("sys.path.insert(0,", "(lambda *a: None)(0,").replace("shutil.rmtree(R, ignore_errors=True)\nos.makedirs(R)", "")
    P.SET["asisten_enkoding"] = None if enc == "cp932" else enc
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            exec(compile(kepala, "sampel", "exec"), env)
            for b in blok[1:]:
                try:
                    exec(compile(b, "sampel", "exec"), env)
                except Exception as ex:
                    env.setdefault("_gagal", []).append((b[:50], repr(ex)[:90]))
    finally:
        P.SET.pop("asisten_enkoding", None)
        sys.argv = argv
    _VN[varian] = (akar, peta, env.get("_gagal", []))
    return _VN[varian]


def buat_vn(nama, varian):
    def f(g):
        akar, peta, _ = sampel_vn(varian)
        if not os.path.isdir(os.path.join(akar, nama)):
            return None
        shutil.copytree(os.path.join(akar, nama), g)
        ja, _, _ = sampel_vn("ja")
        g0 = g + "_ja"
        shutil.copytree(os.path.join(ja, nama), g0)
        pr = P.siapkan_game(g0)
        with contextlib.redirect_stdout(io.StringIO()):
            es = P.ekstrak_engine(pr)
        shutil.rmtree(g0)
        if varian == "ja":
            return [e["original"] for e in es], []
        hasil = [RE_JP_RUN.sub(lambda m: peta.get(m.group(0), m.group(0)), e["original"]) for e in es]
        hasil = [t for t in hasil if not re.search(r"[\u3040-\u30ff]", t)]      # potongan yang dibentuk program, bukan dari teks sampel
        if nama == "HexenGame" and varian not in ("en", "es", "ru"):                            # skripnya menyimpan huruf Latin dan spasi sebagai huruf lebar
            hasil = ["".join(chr(ord(c) + 0xFEE0) if "!" <= c <= "~" else "\u3000" if c == " " else c for c in t) for t in hasil]
        if varian in ("en", "es", "ru"):                   # kata tunggal tidak bisa dibedakan dari nama fungsi/file di skrip biner
            hasil = [t for t in hasil if len(re.findall(r"[^\W\d_]+", t)) >= 3 and re.search(r"[.!?]", t)]
        return hasil, []
    return f


exec(compile(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "sim_asisten_kasus.py"), encoding="utf-8").read(), "kasus", "exec"))


# ================================================================ jalankan & ukur
def rapat(t):
    return re.sub(r"\s+", "", t or "")


def isi_terjemahan(entries, pola, pendek=False):
    n = 0
    for i, e in enumerate(entries):
        if e.get("dilewati") and not e.get("translation") or pendek and (
                e.get("kind") == "nama" or int(e.get("maks_byte") or 99) < 14):      # ruang teks tetap: nama memakan jatah kalimat, penanda uji 12 byte
            continue
        a, out, isi = 0, [], False
        for m in list(pola.finditer(e["original"])) + [None]:
            t = e["original"][a:m.start() if m else None]
            if not isi and t.strip() and P.HURUF.search(t):
                br = t.split("\n")
                k = next(x for x, y in enumerate(br) if y.strip() and P.HURUF.search(y))
                kiri = re.match(r"^\s*[「『（(\"“]?", br[k]).group(0)
                kanan = re.search(r"[」』）)\"”]?\s*$", br[k]).group(0)
                ekor = "".join(c for c in br[k] if c.isalpha() and not c.isascii())[:1 if pendek else 3]
                sela = " " if k == 0 and out and out[-1][-1:].isalnum() and not kiri else ""
                br[k] = kiri + sela + f"Tl{i}x kata" + (" " + ekor if ekor else "") + ("" if pendek else " ini terjemahan contoh.") + kanan
                t, isi = "\n".join(br), True
            out.append(t)
            if m:
                out.append(m.group(0))
                a = m.end()
        if isi:
            e["translation"], e["sumber"] = "".join(out), "manual"
            n += 1
    return n


def tebakan(pr):
    """Penyebab menurut Asisten: kode resep yang dipakai + jenis masalah di kartu."""
    d = set()
    for r in P.resep_game(pr):
        d.add(r["kode"])
    teks, status = "", ""
    for k in P._kartu_semua():
        if k.get("folder") == pr.folder and k.get("proses") == "ekstrak":
            status = k.get("status")
            teks = " ".join([k.get("judul", ""), k.get("ringkas", "")] + list(k.get("temuan") or []))
            for t in k.get("tahap") or []:
                if t["status"] in ("gagal", "sebagian"):
                    d.add("tahap:" + t["kode"])
            for s in k.get("saran") or []:
                d.add("saran:" + s["kode"])
    return d, status, teks


JELAS = {"terkunci": r"enkripsi|terkunci|kunci", "berkas_hilang": r"tidak ada|tidak lengkap|hilang", "rusak": r"rusak|gagal|SKIP|berhenti",
         "skrip_kompil": r"dikompilasi|terkompilasi", "plugin_lama": r"356", "gambar": r"gambar", "kode_iscript": r"iscript",
         "variabel": r"\[variabel\]"}
N_AI = [0]


def ai_tiruan(target):
    kunci = {rapat(t) for t in target}

    def f(prompt, *a, **k):
        N_AI[0] += 1
        out = []
        for m in re.finditer(r"(?m)^(\d+)\. .*? contoh: (.*)$", prompt):
            isi = re.findall(r'"((?:[^"\\]|\\.)*)"', m.group(2))
            tampil = any(any(rapat(json.loads(f'"{x}"')) in t or t in rapat(json.loads(f'"{x}"')) for t in kunci) for x in isi)
            out.append(f"{m.group(1)}|{'tampil' if tampil else 'teknis'}|90")
        return "\n".join(out), "TIRUAN", "OK"
    return f


def jalankan(ks, i):
    g = os.path.join(R, f"G{i:03d}_{re.sub(r'[^A-Za-z0-9]+', '', ks['id'])}")
    t0 = time.time()
    h = {k: ks[k] for k in ("grup", "id", "engine", "sebab", "bisa")}
    buat = ks["buat"](g)
    if buat is None:
        return None
    target, jebak, *sisa = buat
    t0 = time.time()
    dasar = sisa[0] if sisa else []
    N_AI[0] = 0
    asal_ai = P.panggil_ai
    if "--tanpa-ai" not in sys.argv:
        P.panggil_ai = ai_tiruan(target)
    lama_ap = P.SET.get("ai_pilah")
    P.SET["ai_pilah"] = False                             # pemilah AI lama punya kuotanya sendiri; di sini yang diukur Asisten
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf):
            pr = P.siapkan_game(g)
            h["engine_terbaca"] = pr.engine
            try:
                P.aksi_ekstrak(pr)
            except Exception as ex:
                h["galat"] = repr(ex)[:160]
            h["t_ekstrak"] = round(time.time() - t0, 2)
            h["ai"] = N_AI[0]
            d, status, teks = tebakan(pr)
            h["tebakan"], h["status"], h["temuan"] = sorted(d), status, teks[:600]
            data = P.muat_entries(pr) or {"entries": []}
            es = data["entries"]
            ada = rapat("\n".join(e["original"] for e in es))
            h["n"] = len(es)
            kena = [t for t in target if rapat(t) in ada or all(rapat(x) in ada for x in re.split(r"\{[^{}]*\}|<[^<>]*>", t) if x.strip())]
            h["target"], h["kena"] = len(target), len(kena)
            h["dasar_hilang"] = [t for t in dasar if rapat(t) not in ada][:4]
            h["luput"] = [t for t in target if t not in kena][:4]
            asli = [rapat(e["original"]) for e in es]
            h["salah_ambil"] = [j for j in jebak if rapat(j) in asli][:6]
            # inject lalu baca ulang game dari nol
            h["masuk"] = 0
            if es:
                n_tl = isi_terjemahan(es, P.pola_engine(pr), pr.engine == "HEXENHAUS")
                P.simpan_teks(pr, data)
                P.SET["qa_sebelum_inject"] = False
                try:
                    P.aksi_inject(pr, None)
                except Exception as ex:
                    h["galat_inject"] = repr(ex)[:160]
                g2 = g + "_cek"
                shutil.copytree(g, g2)
                pr2 = P.siapkan_game(g2)
                fr = P.file_resep_game(pr)
                if os.path.exists(fr):
                    os.makedirs(P.dir_asisten(pr2), exist_ok=True)
                    shutil.copyfile(fr, P.file_resep_game(pr2))
                P.SET["asisten_mode"] = "mati"
                try:
                    with P.timpa_set(P.resep_set_game(pr2)):
                        e2 = (P.ekstrak_lengkap if hasattr(P, "ekstrak_lengkap") else lambda a, b: b(a))(pr2, P.ekstrak_engine)
                finally:
                    P.SET["asisten_mode"] = "otomatis"
                baca = rapat("\n".join(e["original"] for e in e2))
                if pr.engine == "RENPY":
                    for f in (P.RPY_DATA, P.RPY_DATA_UI):
                        q = os.path.join(g, "game", f)
                        if os.path.exists(q):
                            baca += rapat("\n".join(P.baca_json(q).values()))
                if pr.engine == "GAMEMAKER":              # tabel teksnya dibaca langsung, tanpa penyaring kalimat
                    baca += rapat("\n".join(t for _, _, t in P.gm_teks(open(P.gm_file(g), "rb").read())))
                dites = [(i, e) for i, e in enumerate(es) if e.get("translation") and not e.get("dirujuk")]
                masuk = {i for i, _ in dites if f"Tl{i}xkata" in baca}
                h["tl"], h["masuk"] = len(dites), len(masuk)
                rt = [rapat(t) for t in target]
                kena_t = {i for i, e in dites if any(rapat(e["original"]) in t or t in rapat(e["original"]) for t in rt)}
                h["target_masuk"] = len(kena_t & masuk) / max(1, len(kena_t))
                shutil.rmtree(g2, ignore_errors=True)
            else:
                h["tl"], h["target_masuk"] = 0, 0
    except Exception as ex:
        import traceback
        h["galat"] = repr(ex)[:200] + traceback.format_exc()[-400:]
    finally:
        P.panggil_ai = asal_ai
        P.SET["ai_pilah"] = lama_ap
        if "--log" in sys.argv:
            print(buf.getvalue())
    h["t"] = round(time.time() - t0, 2)
    # ---- putusan
    resep = {x for x in h.get("tebakan", []) if x in SEMUA_RESEP}
    lengkap = h.get("target", 0) and h.get("kena", 0) >= 0.95 * h["target"]
    masuk = h.get("target_masuk", 0) >= 0.95 and h.get("masuk", 0) >= 0.95 * h.get("tl", 1)
    if ks["sebab"] == "sehat":
        h["tebak_ok"] = not h.get("status")
        h["perbaik_ok"] = None
        if (h.get("n") or 0) < 50 and set(h.get("tebakan", [])) <= {"tahap:teks", "saran:cari_rgss"}:
            h["tebak_ok"], h["status"] = True, "kecil"       # contoh engine biner memang hanya beberapa baris
        h["merusak"] = bool(resep or h.get("status") in ("perlu", "diperbaiki") or h.get("salah_ambil") or not lengkap or not masuk)
    elif ks["bisa"]:
        h["tebak_ok"] = ks["sebab"] in resep
        h["perbaik_ok"] = bool(lengkap and masuk)
        h["merusak"] = bool(h.get("salah_ambil") or h.get("dasar_hilang") or (h.get("tl") and h.get("masuk", 0) < 0.95 * h["tl"]) or h.get("galat_inject"))
    else:
        h["tebak_ok"] = bool(re.search(JELAS[ks["sebab"]], h.get("temuan", ""), re.I)) and h.get("status") in ("perlu", "info", "diperbaiki")
        h["perbaik_ok"] = None
        h["merusak"] = bool(h.get("salah_ambil") or h.get("galat_inject"))
    return h


if __name__ == "__main__":
    mau = ARG[1] if len(ARG) > 1 else "latih"
    kata = opsi("--hanya")
    daf = [k for k in KASUS if (mau == "semua" or k["grup"] == mau) and (not kata or re.search(kata, k["id"] + " " + k["engine"]))]
    if opsi("--bagian"):
        a, b = map(int, opsi("--bagian").split("/"))
        daf = [k for i, k in enumerate(daf) if i % b == a]
    hasil = []
    for i, k in enumerate(daf):
        h = jalankan(k, i)
        if h is None:
            print(f"  (dilewati: {k['id']} {k['engine']} tidak bisa dibangun)")
            continue
        hasil.append(h)
        if mau == "latih" or "--rinci" in sys.argv:
            tanda = ("OK " if h["tebak_ok"] and h["perbaik_ok"] is not False and not h["merusak"] else "XX ")
            print(f"{tanda}{h['engine']:<10} {h['id']:<28} sebab={h['sebab']:<13} tebak={int(bool(h['tebak_ok']))} perbaik={h['perbaik_ok']} "
                  f"merusak={int(h['merusak'])} {h.get('kena')}/{h.get('target')} masuk={h.get('masuk')}/{h.get('tl')} ai={h.get('ai')} {h['t']}s", flush=True)
    if opsi("--json"):
        with open(opsi("--json"), "w", encoding="utf-8") as f:
            json.dump(hasil, f, ensure_ascii=False, indent=1)
