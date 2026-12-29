# Kasus simulasi 18 engine VN biner: naskah karangan sendiri ditulis dan dibaca lagi oleh bangun_vn.py / bangun_vn2.py.
import os
import random
import re
import unicodedata

import bangun_vn as B
import bangun_vn2 as C
from bangun_lain import Catat, periksa_baca, tulis
from sim_kalimat import kal

NAMA = {"ja": ["春香", "先輩", "みなと", "店長", "ユキ", "謎の少女"], "en": ["Haruka", "Captain Reed", "Mina", "Shopkeeper", "Yuki", "Strange Girl"]}
NAMA.update(zh=["小雪", "学姐", "店长", "神秘少女", "阿明", "老师"], ko=["하루카", "선배", "점장", "유키", "수상한 소녀", "미나"])
PILIH = {"zh": [["去海边", "回家"], ["说实话", "什么都不说"], ["打开门", "赶快逃跑"]], "ko": [["바다로 간다", "집에 돌아간다"], ["사실대로 말한다", "아무 말도 하지 않는다"], ["문을 연다", "그대로 도망친다"]],
         "ja": [["海へ行く", "家に帰る"], ["はい", "いいえ", "もう少し考える"], ["扉を開ける", "そのまま逃げる"]],
         "en": [["Go to the sea", "Head back home"], ["Tell the truth", "Say nothing at all"], ["Open the door", "Run away quickly"]]}
TEKNIS_KO = ["bg_school_01", "voice/har_0001.ogg", "se03", "배경_교실"]
TEKNIS = ["bg_school_01", "立ち絵_春香", "ＢＧＭ０１", "背景/教室.png", "ev01_海辺", "教室_昼", "voice/har_0001.ogg", "system\\保存画面.bmp", "se03"]


# Teks yang sah tetapi mudah disangka bukan dialog
SULIT = {"ja": ["……え？", "了解", "うん", "もう無理……", "１２時です", "Mちゃんへ", "全部で3つ、東京・大阪・名古屋だ", "はい。", "第１章　始まりの朝", "うそ", "ねえ、聞いてる？　ねえってば！", "ああ～♪",
                "長い長い話になるけれど、最後まで聞いてほしい。あれは十年前の夏、まだ私が小さな町に住んでいたころのことだ。毎日のように川で遊び、日が暮れるまで帰らなかった。そんなある日、見たことのない白い船が岸に着いた。"],
         "en": ["Huh?", "Okay.", "No way...", "It's 7:30 already.", "Mr. Smith, wait!", "Yes!", "Chapter 1: The First Morning", "Hmm... maybe.", "Listen, are you listening? Hey!", "50% off, today only.",
                "This is going to be a long story, but please hear me out until the end. It happened ten years ago in the summer, back when I still lived in a small town by the river and nobody worried about anything at all."]}
SULIT2 = {"ja": ["え", "なんで？", "春香・ユキ「せーの！」", "……", "本当に？本当だよ", "A組の教室", "見て、海だ！", "おはよう　ございます", "二〇二五年、冬", "ふふっ", "「それで」と彼は続けた。「どうする？」", "鍵を手に入れた"],
          "en": ["What?!", "I...", "Fine, let's go.", "Room 3-B", "\u201cSo,\u201d he said, \u201cwhat now?\u201d", "Oh", "You got the key.", "It costs $5.", "Winter, 2025", "Good morning, everyone"]}


def naskah(bhs="ja", a=0, n=14, seed=1, teknis=True, dua_baris=True, kutip=True, pilih=True, sulit=None, petik=True, baris="\n"):
    """Naskah campuran: nama, dialog, narasi berisi kutipan, dua baris, pilihan, string teknis, label dan lompatan."""
    r, k = random.Random(seed * 1000 + a), kal(bhs, a, n + 6)
    o = [("L", "awal")]
    k = [sulit[bhs][(j - 2) // 3 % len(sulit[bhs])] if sulit and j % 3 == 2 else x for j, x in enumerate(k)]
    for i in range(n):
        t = k[i]
        if i % 3 != 1:
            o.append(("N", NAMA[bhs][r.randrange(6)]))
            t = f"「{t}」" if bhs in ("ja", "zh") else f'"{t}"' if petik else t
        elif kutip and i % 6 == 1 and bhs == "ja":
            t = "彼は「" + t.rstrip("。") + "」と静かに言った。"
        elif dua_baris and i % (6 if bhs == "ja" else 2) == (4 if bhs == "ja" else 1):
            t += baris + k[n + i % 6]
        o.append(("M", t))
        if teknis:
            o.append(("K", TEKNIS_KO[(i + a) % 4] if bhs == "ko" else TEKNIS[(i + a) % len(TEKNIS)]))
        if i % 5 == 4:
            o += ([("P", PILIH[bhs][(i // 5 + a) % 3], "akhir")] if pilih else []) + [("J", "awal"), ("L", f"tengah{i}")]
    return o + [("L", "akhir"), ("M", k[n + 5] if bhs == "ja" else k[n + 5])]


def catat(ns, lebih=(), satu=False):
    c = Catat()
    nama = None
    for butir in ns:
        for j, *x in butir:
            if j in "NM":
                (c.t if re.search(r"[^\W\d_]", x[0]) else c.netral.append)(x[0])       # "「……」" boleh diambil, boleh tidak
            elif j == "P":
                c.t(x[0])
            elif j == "K":
                c.k(x[0])
            elif j in "LJ":
                c.netral += [x[0], "#" + x[0]]
    c.netral += ["naskah.txt", *lebih]
    return c


def longgar(t):
    return "".join(c for c in unicodedata.normalize("NFKD", t) if not unicodedata.combining(c))


def _acak(b, awal=0):
    r = random.Random(7)
    return b[:awal] + bytes(x ^ y for x, y in zip(b[awal:], r.randbytes(len(b) - awal)))


def kunci(engine, rel, awal=0):
    """Berkas skrip utama game dienkripsi pembuatnya: tidak ada teks yang bisa diambil, tidak boleh disentuh, dan harus dilaporkan."""
    def f(g):
        B.K["enc"] = "cp932"
        spek = SPEK[engine]
        ns = [naskah("ja", 7 * i, seed=i, n=60) for i in range(3)]
        for r, isi in spek["tulis"](ns).items():
            tulis(g, r, _acak(isi, awal) if r == rel else isi)
        h = catat(ns[:1] if engine in ("WILLPLUS", "CIRCUS") else [])         # dua engine ini juga punya satu skrip lepas yang terbaca
        for q in h.benar if engine == "CIRCUS" else ():
            h.netral.append("".join(chr(ord(c) - 0xFEE0) if "！" <= c <= "～" else c for c in q))
        h.netral, h.benar = h.netral + h.benar, []
        return h.hasil(lambda *a: {"tl": 0, "masuk": 0, "rusak": [], "belum": []}, terkunci=[rel])
    return f


def buat(engine, bhs="ja", a=0, bab=3, enc="cp932", seed=1, varian=None, **op):
    """-> fungsi pembuat game untuk `engine` dengan `bab` naskah; varian = {tulis, baca} pengganti untuk versi format lain."""
    def f(g):
        B.K["enc"] = enc
        spek = dict(SPEK[engine], **(varian or {}))
        ns = [naskah(bhs, a + 7 * i, seed=seed + i, **dict(spek.get("naskah", {}), **op)) for i in range(bab)]
        for rel, isi in spek["tulis"](ns).items():
            tulis(g, rel, isi)

        def baca(gg):
            B.K["enc"] = enc
            return spek["baca"](lambda rel: open(os.path.join(gg, rel), "rb").read())
        h = catat(ns)
        if engine == "HEXENHAUS":
            h.benar = ["".join(chr(ord(c) + 0xFEE0) if "!" <= c <= "~" else "\u3000" if c == " " else c for c in q) for q in h.benar]
        if varian and varian.get("rusak"):
            h.netral += varian["rusak"]
        if spek.get("lebar"):                               # Circus menyimpan huruf lebar; aplikasi menampilkannya sebagai huruf biasa
            h.benar = ["".join(chr(ord(q) - 0xFEE0) if "！" <= q <= "～" else q for q in x) for x in h.benar]
        return h.hasil((spek.get("periksa") or periksa_baca)(baca, baca(g), longgar=longgar))
    return f


def bab(fn, ns, akhiran, awalan="s"):
    return [(f"{awalan}{i:03d}{akhiran}", fn(n)) for i, n in enumerate(ns, 1)]


def gabung(fn, isi):
    out = {}
    for n, d in isi.items():
        out.update(fn(d, n))
    return out


def _tiap(f, pola):
    out = {}
    for i in range(1, 99):
        try:
            out[pola.format(i)] = f(pola.format(i))
        except FileNotFoundError:
            break
    return out


def baca_arc(buka, fn, akh):
    def f(b):
        out = {}
        for n, d in buka(b).items():
            out.update(fn(d, n) if n.endswith(akh) else {n: d.hex()})
        return out
    return f


OGG = ("bgm01.ogg", b"OggS" + bytes(range(60)))


def _hx_periksa(baca, sebelum, longgar=None):
    """HexenHaus: panjang teks tetap, jadi terjemahan boleh terpotong. Yang dicek: awalnya masuk, ukuran berkas dan isi lain tetap."""
    def f(g, peta, tl_benar):
        baru, h = baca(g), {"tl": len(tl_benar), "masuk": 0, "rusak": [], "belum": []}
        lg = lambda t: longgar(t).replace("\n", "").replace(" ", "")
        kena = set()
        for lt, x in sebelum.items():
            y = baru.get(lt, "HILANG")
            if x == y:
                continue
            k = [q for q in peta if lg(q) in lg(x)]
            if k and any(lg(y)[:5] == lg(z)[:5] or lg(y)[:3] in lg(z) or lg(y).endswith(lg(z)[:4]) or any(lg(z)[:6] in lg(y) for z in peta[q]) for q in k for z in peta[q]) and not y.startswith("rusak"):
                kena |= set(k)
            else:
                h["rusak"].append(f"berubah {lt}: {x[:50]!r} -> {y[:80]!r}")
        h["belum"] = [q for q in tl_benar if q not in kena]
        h["masuk"] = len(tl_benar) - len(h["belum"])
        return h
    return f


SPEK = {
    "SIGLUS": dict(tulis=lambda ns: {"Scene.pck": B.sig_pck(bab(B.sig_dat, ns, "", "scn")), "Gameexe.dat": bytes(16), "SiglusEngine.exe": b"MZ"}, baca=lambda f: B.sig_baca(f("Scene.pck"))),
    "BGI": dict(tulis=lambda ns: {"data01000.arc": B.bgi_arc(bab(B.bgi_skrip, ns, "") + [OGG]), "BGI.exe": b"MZ"}, baca=lambda f: B.bgi_baca(f("data01000.arc"), None)),
    "CATSYSTEM2": dict(tulis=lambda ns: {"scene.int": B.cs2_int(bab(B.cs2_cst, ns, ".cst") + [OGG]), "cs2.exe": b"MZ"}, baca=lambda f: B.cs2_baca(f("scene.int"))),
    "YURIS": dict(tulis=lambda ns: {"pac/ysbin.ypf": B.yu_ypf(_yf(ns)), "yu-ris.exe": b"MZ"}, baca=lambda f: B.yu_baca(f("pac/ysbin.ypf"), _YF[-1]), naskah=dict(baris="\\n")),
    "WILLPLUS": dict(tulis=lambda ns: {"Rio.arc": B.will_arc(bab(B.will_ws2, ns, ".ws2") + [OGG]), "lepas.ws2": B.will_ws2(ns[0], enk=False), "AdvHD.exe": b"MZ"},
                     baca=lambda f: {**baca_arc(B.will_arc_baca, B.will_ws2_baca, ".ws2")(f("Rio.arc")), **B.will_ws2_baca(f("lepas.ws2"), "lepas", enk=False)}, naskah=dict(baris="\\n")),
    "FVP": dict(tulis=lambda ns: {"game.hcb": C.fvp_hcb([x for i, n in enumerate(ns) for x in _beda_label(n, i)]), "game.exe": b"MZ"}, baca=lambda f: C.fvp_baca(f("game.hcb"))),
    "CIRCUS": dict(tulis=lambda ns: {"Script.pck": C.circus_pck(bab(C.circus_mes, ns, ".mes") + [OGG]), "AdvData/MES/x01.mes": C.circus_mes(ns[0]), "advdx.exe": b"MZ"},
                   baca=lambda f: {**baca_arc(C.circus_pck_baca, C.circus_baca, ".mes")(f("Script.pck")), **C.circus_baca(f("AdvData/MES/x01.mes"), "lepas")}, naskah=dict(pilih=False), lebar=True),
    "SILKY": dict(tulis=lambda ns: {"MES.ARC": C.silky_arc(bab(C.silky_mes, ns, ".mes") + [OGG]), "silky.exe": b"MZ"}, baca=lambda f: baca_arc(C.silky_arc_baca, C.silky_baca, ".mes")(f("MES.ARC"))),
    "QLIE": dict(tulis=lambda ns: {"GameData/data0.pack": C.qlie_pack(bab(lambda n: B.J(C.qlie_naskah(n)), ns, ".s", "scenario\\s") + [OGG]), "game.exe": b"MZ"}, baca=lambda f: C.qlie_baca(f("GameData/data0.pack"))),
    "MAJIRO": dict(tulis=lambda ns: {"scenario.arc": C.mj_arc(bab(C.mj_obj, ns, ".mjo") + [OGG]), "majiro.exe": b"MZ"}, baca=lambda f: baca_arc(C.mj_arc_baca, C.mj_baca, ".mjo")(f("scenario.arc"))),
    "SOFTPAL": dict(tulis=lambda ns: dict(C.sp_skrip([x for i, n in enumerate(ns) for x in _beda_label(n, i)]), **{"game.exe": b"MZ"}), baca=lambda f: C.sp_baca({k: f(k) for k in ("SCRIPT.SRC", "TEXT.DAT", "POINT.DAT")})),
    "AGE": dict(tulis=lambda ns: dict(bab(C.age_bin, ns, ".BIN", "S"), **{"AGE.EXE": b"MZ"}), baca=lambda f: gabung(C.age_baca, _tiap(f, "S{:03d}.BIN"))),
    "ESCUDE": dict(tulis=lambda ns: {"script.bin": C.esc_arc(bab(C.esc_skrip, ns, ".bin") + [OGG]), "game.exe": b"MZ"}, baca=lambda f: C.esc_baca(f("script.bin"))),
    "ITUFURU": dict(tulis=lambda ns: {"script.scd": C.itu_scd(bab(C.itu_skrip, ns, "")), "game.exe": b"MZ"}, baca=lambda f: C.itu_baca(f("script.scd"))),
    "ENTIS": dict(tulis=lambda ns: {"main.csx": C.csx([x for n in ns for x in n]), "game.exe": b"MZ"}, baca=lambda f: C.csx_baca(f("main.csx"))),
    "NEXAS": dict(tulis=lambda ns: {"Script.pac": C.nx_pac(bab(C.nx_bin, ns, ".bin") + [OGG]), "game.exe": b"MZ"}, baca=lambda f: C.nx_baca(f("Script.pac")), naskah=dict(baris="@n")),
    "HEXENHAUS": dict(tulis=lambda ns: dict(bab(C.hx_nori, ns, ".bin"), **{"game.exe": b"MZ"}), baca=lambda f: {f"{n}/{k}": v for n, d in _tiap(f, "s{:03d}.bin").items() for k, v in C.hx_baca(d).items()}, periksa=_hx_periksa,
                      naskah=dict(teknis=False)),
    "ARTEMIS": dict(tulis=lambda ns: {"root.pfs": C.pf8(bab(lambda n: C.art_ast(n).encode(), ns, ".ast", "script/s") + [("system/ui.lua", b"x=1")]), "game.exe": b"MZ"}, baca=lambda f: _art_baca(f)),
}
_YF = []


def _yf(ns):
    _YF.append(bab(B.yu_ybn, ns, ".ybn", "ysbin\\yst0") + [("ysbin\\ysl.ybn", b"YSLB" + bytes(40))])
    return _YF[-1]


def _beda_label(n, i):
    return [(j, *[f"{y}{i}" if j in "LJ" or (j == "P" and q == 1) else y for q, y in enumerate(x)]) for j, *x in n]


def _art_baca(f):
    isi = {}
    for n in ("root.pfs", "root.pfs.000", "root.pfs.001"):
        try:
            isi.update(C.pf8_baca(f(n)))
        except FileNotFoundError:
            pass
    return {f"{k}/{i}": x for k, v in isi.items() if k.endswith(".ast") for i, x in C.ast_baca(v.decode()).items()}


_AK = lambda n: b"rusak " + b"\1\2\3\0" * 60 * n
VARIAN = {                                                  # bentuk arsip / versi format lain; arsipnya juga memuat satu skrip yang rusak
    "bgi-v1": ("BGI", dict(tulis=lambda ns: {"data01000.arc": B.bgi_arc([("rusak", b"BurikoCompiledScriptVer1.00\0" + bytes(9))] + bab(B.bgi_skrip, ns, ""), 1), "BGI.exe": b"MZ"},
                           baca=lambda f: {k: v for k, v in B.bgi_baca(f("data01000.arc").replace(b"BurikoCompiledScriptVer1.00\0" + bytes(9), b"X" * 37), None).items()})),
    "bgi-ruas": ("BGI", dict(tulis=lambda ns: {"data01000.arc": B.bgi_arc(bab(lambda n: B.bgi_skrip(n, B.U(1) + b"_f\0" + B.U(4)), ns[:2], "")), "data02000.arc": B.bgi_arc([("s9", B.bgi_skrip(ns[2]))]), "BGI.exe": b"MZ"},
                             baca=lambda f: {**B.bgi_baca(f("data01000.arc"), None), **{"b" + k: v for k, v in B.bgi_baca(f("data02000.arc"), None).items()}})),
    "catsystem2-polos": ("CATSYSTEM2", dict(tulis=lambda ns: {"scene.int": B.cs2_int(bab(lambda n: B.cs2_cst(n, False), ns, ".cst"), 0x20), "cs2.exe": b"MZ"}, baca=lambda f: B.cs2_baca(f("scene.int"), 0x20))),
    "yuris-290": ("YURIS", dict(tulis=lambda ns: {"pac/ysbin.ypf": B.yu_ypf(_yf(ns), 290, 4), "yu-ris.exe": b"MZ"}, baca=lambda f: B.yu_baca(f("pac/ysbin.ypf"), _YF[-1], 4))),
    "willplus-v1": ("WILLPLUS", dict(tulis=lambda ns: {"Rio.arc": B.will_arc(bab(lambda n: B.will_ws2(n, 1), ns, ".ws2") + [("rusak.ws2", _AK(2)), OGG], 8), "AdvHD.exe": b"MZ"},
                                     baca=lambda f: baca_arc(lambda b: {k: v for k, v in B.will_arc_baca(b, 8).items() if k != "rusak.ws2"}, lambda d, n: B.will_ws2_baca(d, n, 1), ".ws2")(f("Rio.arc")))),
    "circus-lepas": ("CIRCUS", dict(tulis=lambda ns: dict(bab(C.circus_mes, ns, ".mes", "AdvData/MES/x"), **{"AdvData/MES/rusak.mes": _AK(2), "advdx.exe": b"MZ"}),
                                    baca=lambda f: gabung(C.circus_baca, {f"{i}": f(f"AdvData/MES/x{i:03d}.mes") for i in (1, 2, 3)}))),
    "silky-1e": ("SILKY", dict(tulis=lambda ns: {"MES.ARC": C.silky_arc(bab(C.silky_mes, ns, ".mes") + [("rusak.mes", _AK(2))], 0x33, 0x1E), "silky.exe": b"MZ"},
                               baca=lambda f: baca_arc(lambda b: {k: v for k, v in C.silky_arc_baca(b, 0x33, 0x1E).items() if k != "rusak.mes"}, C.silky_baca, ".mes")(f("MES.ARC")))),
    "majiro-v1": ("MAJIRO", dict(tulis=lambda ns: {"scenario.arc": C.mj_arc(bab(C.mj_obj, ns, ".mjo") + [OGG], 1), "majiro.exe": b"MZ"}, baca=lambda f: baca_arc(C.mj_arc_baca, C.mj_baca, ".mjo")(f("scenario.arc")))),
    "majiro-v2": ("MAJIRO", dict(tulis=lambda ns: {"scenario.arc": C.mj_arc(bab(C.mj_obj, ns, ".mjo") + [("rusak.mjo", _AK(2))], 2), "majiro.exe": b"MZ"},
                                 baca=lambda f: baca_arc(lambda b: {k: v for k, v in C.mj_arc_baca(b).items() if k != "rusak.mjo"}, C.mj_baca, ".mjo")(f("scenario.arc")))),
    "majiro-polos": ("MAJIRO", dict(tulis=lambda ns: {"scenario.arc": C.mj_arc(bab(lambda n: C.mj_obj(n, False), ns, ".mjo")), "majiro.exe": b"MZ"}, baca=lambda f: baca_arc(C.mj_arc_baca, C.mj_baca, ".mjo")(f("scenario.arc")))),
    "softpal-polos": ("SOFTPAL", dict(tulis=lambda ns: dict(C.sp_skrip([x for i, n in enumerate(ns) for x in _beda_label(n, i)], False), **{"game.exe": b"MZ"}),
                                      baca=lambda f: C.sp_baca({k: f(k) for k in ("SCRIPT.SRC", "TEXT.DAT", "POINT.DAT")}, False))),
    "escude-rusak": ("ESCUDE", dict(tulis=lambda ns: {"script.bin": C.esc_arc(bab(C.esc_skrip, ns, ".bin") + [("rusak.bin", b"ESCR1_00" + b"\xff" * 40)], 0x13579BDF), "game.exe": b"MZ"},
                                    baca=lambda f: C.esc_baca(f("script.bin"), "rusak"))),
    "nexas-polos": ("NEXAS", dict(tulis=lambda ns: {"Script.pac": C.nx_pac(bab(C.nx_bin, ns, ".bin") + [OGG], 0, 0x20), "game.exe": b"MZ"}, baca=lambda f: C.nx_baca(f("Script.pac"), None, 0x20))),
    "nexas-campur": ("NEXAS", dict(tulis=lambda ns: {"Script.pac": C.nx_pac(bab(C.nx_bin, ns, ".bin") + [OGG], 4), "game.exe": b"MZ"}, baca=lambda f: C.nx_baca(f("Script.pac")))),
    "nexas-utf8": ("NEXAS", dict(tulis=lambda ns: {"Script.pac": C.nx_pac(bab(lambda n: C.nx_bin(n, "utf-8"), ns, ".bin")), "game.exe": b"MZ"}, baca=lambda f: C.nx_baca(f("Script.pac"), "utf-8"))),
    "qlie-utf16": ("QLIE", dict(tulis=lambda ns: {"GameData/data0.pack": C.qlie_pack(bab(lambda n: b"\xff\xfe" + C.qlie_naskah(n).encode("utf-16-le"), ns, ".s", "scenario\\s")), "game.exe": b"MZ"},
                                baca=lambda f: C.qlie_baca(f("GameData/data0.pack"), "utf-16"))),
}
UNICODE = ("SIGLUS", "ENTIS", "ARTEMIS")                      # teksnya selalu Unicode: rilis bahasa lain tidak punya soal enkoding
for _e in SPEK:
    kasus("VNB", "latih", _e.lower())(buat(_e))
    kasus("VNB", "latih", _e.lower() + "-sulit")(buat(_e, a=20, seed=3, sulit=SULIT))
    kasus("VNB", "latih", _e.lower() + "-mandarin")(buat(_e, "zh", 1, enc="cp932" if _e in UNICODE else "gbk", seed=21, bab=4))
    if _e != "HEXENHAUS":
        kasus("VNB", "latih", _e.lower() + "-inggris")(buat(_e, "en", 3, seed=5, kutip=False))
        kasus("VNB", "latih", _e.lower() + "-inggris-sulit")(buat(_e, "en", 11, seed=6, kutip=False, sulit=SULIT))
        kasus("VNB", "sisihan", _e.lower() + "-inggris-lain")(buat(_e, "en", 30, seed=12, kutip=False, sulit=SULIT2, petik=False))
    kasus("VNB", "sisihan", _e.lower() + "-lain")(buat(_e, a=40, seed=9, sulit=SULIT2))
    if _e not in ("CIRCUS", "HEXENHAUS"):                     # Circus: huruf lebar saja; HexenHaus: teksnya satuan 2 byte
        kasus("VNB", "sisihan", _e.lower() + "-korea")(buat(_e, "ko", 4, enc="cp932" if _e in UNICODE else "cp949", seed=31, bab=4, petik=False))
for _n, (_e, _v) in VARIAN.items():
    kasus("VNB", "latih", _n)(buat(_e, a=9, seed=15, varian=_v))
for _e, _r in (("BGI", "data01000.arc"), ("CATSYSTEM2", "scene.int"), ("YURIS", "pac/ysbin.ypf"), ("WILLPLUS", "Rio.arc"), ("CIRCUS", "Script.pck"), ("SILKY", "MES.ARC"), ("QLIE", "GameData/data0.pack"),
               ("MAJIRO", "scenario.arc"), ("SOFTPAL", "TEXT.DAT"), ("ESCUDE", "script.bin"), ("ITUFURU", "script.scd"), ("ENTIS", "main.csx"), ("NEXAS", "Script.pac"), ("ARTEMIS", "root.pfs")):
    kasus("VNB", "latih", _e.lower() + "-terkunci")(kunci(_e, _r, {"TEXT.DAT": 16}.get(_r, 64)))

# ---- kelompok akhir: ditulis sesudah semua perbaikan selesai, tidak dipakai saat memperbaiki
SULIT3 = {"ja": ["もしもし、小林ですけど", "え、うそでしょ……？", "あと五分", "ただいまー！", "「好き」って言葉は難しい。", "４月１日（月）", "ＯＫ、わかった", "……そっか", "お兄ちゃんのばかっ！", "選択肢：右か左か", "財布を落とした", "１００円玉が３枚"],
          "en": ["Hello? This is Kobayashi.", "Wait, really...?", "Five more minutes", "I'm home!", "Love is a difficult word.", "Monday, April 1st", "OK, got it.", "...I see.", "You big dummy!", "Left or right?", "Dropped the wallet", "Three 100-yen coins"],
          "zh": ["喂？我是小林。", "真的吗……？", "再等五分钟", "我回来了！", "四月一日，星期一", "好的，知道了。", "……这样啊", "钱包丢了"]}
for _i, _e in enumerate(SPEK):
    kasus("VNB", "akhir", _e.lower() + "-jepang")(buat(_e, a=83, bab=5, seed=71 + _i, sulit=SULIT3))
    kasus("VNB", "akhir", _e.lower() + "-besar")(buat(_e, a=11, bab=4 if _e == "HEXENHAUS" else 40, n=400, seed=90 + _i, sulit=SULIT3))
    if _e != "HEXENHAUS":
        kasus("VNB", "akhir", _e.lower() + "-inggris")(buat(_e, "en", 57, bab=5, seed=101 + _i, kutip=False, sulit=SULIT3, petik=bool(_i % 2)))
    if _e != "CIRCUS":
        kasus("VNB", "akhir", _e.lower() + "-mandarin")(buat(_e, "zh", 5, enc="cp932" if _e in UNICODE else "gbk", bab=4, seed=131 + _i, sulit=SULIT3))
for _i, (_n, (_e, _v)) in enumerate(VARIAN.items()):
    kasus("VNB", "akhir", _n)(buat(_e, a=61, seed=151 + _i, varian=_v, sulit=SULIT3))
