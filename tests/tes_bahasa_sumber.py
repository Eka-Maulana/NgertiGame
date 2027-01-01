"""Uji bahasa sumber dari Pengaturan selalu dianggap bahasa utama: baris Inggris di game Unity yang dulu ditandai
'bahasa lain' (mis. saat bahasa sumber masih otomatis/Jepang) dilepas lagi tanpa ekstrak ulang.
Pakai: python tests/tes_bahasa_sumber.py <folder_kerja>"""
import os, sys, shutil
R = os.path.abspath(sys.argv[1]); shutil.rmtree(R, ignore_errors=True); os.makedirs(R)
os.environ["PENERJEMAH_ROOT"] = R
os.environ["PENERJEMAH_TES"] = "1"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import penerjemah as P
P.muat_pengaturan()

# deteksi per baris: satu kata Spanyol saja tidak cukup untuk menyebut kalimat Inggris "Spanyol"
assert P.deteksi_bahasa_teks("It is curled up, looking sickly") == "Inggris"
assert P.deteksi_bahasa_teks("Sin City") == "?"
assert P.deteksi_bahasa_teks("¿Dónde está?") == "Spanyol"
assert P.deteksi_bahasa_teks("Toma esto ahora") == "Spanyol"

pr = P.Proyek(os.path.join(R, "GameUnity"))
pr.engine = "UNITY"
es = []
for i in range(30):          # banyak baris CJK (tabel lokalisasi di data.unity3d) -> tebakan otomatis bisa Jepang
    es.append({"file": "data.unity3d", "path": f"j/{i}", "original": f"体を丸めている、具合が悪そうだ{i}",
               "kind": "dialog", "translation": ""})
for i in range(10):          # baris Inggris yang ditandai 'bahasa lain' pada proses lama
    es.append({"file": "data.unity3d", "path": f"b/{i}", "original": "It is curled up, looking sickly",
               "kind": "dialog", "translation": "It is curled up, looking sickly", "lain": True})
es.append({"file": "data.unity3d", "path": "k/0", "original": "Locked text", "kind": "dialog",
           "translation": "Locked text", "lain": True, "tanda": "kunci"})
P.simpan_teks(pr, {"engine": "UNITY", "varian": "", "entries": es})
assert any(rel.startswith("bahasa_lain") for rel in os.listdir(pr.dir_teks)), os.listdir(pr.dir_teks)

# 1. bahasa sumber Jepang + saring: baris Inggris memang bahasa lain -> tanda tetap
P.SET["bahasa_sumber"], P.SET["saring_bahasa"] = "Jepang", True
assert P.rapikan_tanda_lain(pr) == 0
assert sum(1 for e in P.muat_teks(pr)["entries"] if e.get("lain")) == 11

# 2. pengguna memilih Inggris: tanda lama dilepas saat editor dibuka, tanpa ekstrak ulang
P.SET["bahasa_sumber"] = "Inggris"
assert P.bahasa_efektif(P.muat_teks(pr)["entries"]) == "Inggris", "pilihan pengguna menang atas tebakan"
n = P.rapikan_tanda_lain(pr)
assert n == 41, n          # 11 baris Inggris dilepas + 30 baris Jepang (belum diterjemahkan) kini masuk 'bahasa lain'
d = P.muat_teks(pr)["entries"]
ing = [e for e in d if e["path"].startswith("b/")]
assert not any(e.get("lain") for e in ing)
assert all(e["translation"] == "" for e in ing), "terjemahan = asli dikosongkan agar diterjemahkan lagi"
kunci = [e for e in d if e["path"] == "k/0"][0]
assert kunci["translation"] == "Locked text", "baris terkunci tidak dikosongkan"
assert all(e.get("lain") and e["translation"] == e["original"] for e in d if e["path"].startswith("j/"))
assert P.rapikan_tanda_lain(pr) == 0, "kedua kalinya tidak ada yang berubah"

# 3. baris CJK di game Inggris tetap boleh jadi 'bahasa lain'
assert P.adalah_bahasa_lain("体を丸めている", "Inggris")
assert not P.adalah_bahasa_lain("It is curled up, looking sickly", "Inggris")

# 4. ekstrak ulang membawa tanda lama: ikut dirapikan
lama = [{"original": "It is curled up, looking sickly", "kind": "dialog", "lain": True,
         "translation": "It is curled up, looking sickly"}]
assert P.lepas_lain_keliru(lama, P.pola_engine(pr)) == 1 and not lama[0].get("lain")
# 5. engine VN Jepang (EntisGLS, Escu:de, AGE, NeXAS, HexenHaus): kalimat Latin ikut diambil hanya bila bahasa
#    sumber Inggris/Spanyol; bawaan (otomatis/Jepang) tetap hanya teks Jepang seperti sebelumnya
P.SET["bahasa_sumber"] = "otomatis"
assert P.teks_sumber_vn("こんにちは") and not P.teks_sumber_vn("It is curled up, looking sickly")
P.SET["bahasa_sumber"] = "Inggris"
assert P.teks_sumber_vn("It is curled up, looking sickly")
for x in ("bgm/title.ogg", "chara_01", "sys_flag set", "{x}=1;", "OK", "Hello"):
    assert not P.teks_sumber_vn(x), x

# 6. Uji main (MV/MZ): 'otomatis' memakai tebakan dari teks game, bukan dianggap Jepang
mv = P.Proyek(os.path.join(R, "GameMV"))
mv.engine = "MV"
P.simpan_teks(mv, {"engine": "MV", "varian": "", "entries": [
    {"file": "data/Map001.json", "path": f"e/{i}", "original": f"Hello there, traveler number {i}.", "kind": "dialog",
     "translation": ""} for i in range(30)]})
P.SET["bahasa_sumber"] = "otomatis"
assert P.bahasa_efektif(P.muat_teks(mv)["entries"]) == "Inggris"
# Cina tradisional (繁體) tanpa kana tidak lagi dianggap Jepang; teks Jepang tanpa kana (judul, nama, istilah) tetap Jepang
P.SET["bahasa_sumber"] = "Jepang"
for t in ("天野，你在說什麼呢？", "我們這裡沒有人會來的", "小雪，妳還好嗎", "註冊完成，你將收到最新的遊戲訊息"):
    assert P.deteksi_bahasa_teks(t) == "Mandarin", t
for t in ("天野", "小雪", "第一章　戦闘開始", "経験値", "誰", "個人情報", "時間", "天野さん、おはよう", "會", "雪ちゃん"):
    assert P.deteksi_bahasa_teks(t) == "Jepang", t
P.SET["saring_bahasa"] = True
assert P.adalah_bahasa_lain("我們這裡沒有人會來的", "Jepang") and not P.adalah_bahasa_lain("天野さん、おはよう", "Jepang")
P.SET["saring_bahasa"] = False
P.SET["bahasa_sumber"] = "otomatis"
print("  ok: Cina tradisional dikenali di game Jepang (tidak ikut diterjemahkan bila bahasa asal disaring)")
# rilis Inggris dari game Jepang: kurung 「」, ー, istilah katakana di kalimat Inggris tetap Inggris
EN_JP = ["[「]Fujioー. What's going on with this case?」",
         "[「]What are you talking about? Hurry up and move forward. Young Wife Pussy[r]\n(ワカヅマオメコ)!!」",
         "「Hey, Young Wife (ワカヅマオメコ)!　Get a grip. I bet all my money on you!」",
         "Hey, Minji (민지)! Where are you going tonight?", "「Lin Feng (林风)! What are you doing here?」"]
for t in EN_JP:
    assert P.deteksi_bahasa_teks(t) == "Inggris", (t, P.deteksi_bahasa_teks(t))
    assert not P.adalah_bahasa_lain(t, "Inggris"), t
for t in ["「OK、それでいいよ」", "HPを回復する", "これはTestです。Game Overになった", "ステータス画面を開く (Status)"]:
    assert P.deteksi_bahasa_teks(t) == "Jepang", (t, P.deteksi_bahasa_teks(t))
for t, b in [("「민지」 OK, 알았어!", "Korea"), ("林风：OK，我们走吧！", "Mandarin"), ("¿Qué haces aquí, Fujioー? No entiendo nada.", "Spanyol")]:
    assert P.deteksi_bahasa_teks(t) == b, (t, P.deteksi_bahasa_teks(t))
P.SET["bahasa_sumber"] = "Inggris"
_pola = P.re.compile(r"\[[^\]]*\]")
_es = [{"original": t, "translation": t, "kind": "dialog", "lain": True} for t in EN_JP]
P.tandai_lain(_es, _pola, "Inggris")
assert not any(e.get("lain") for e in _es), "tanda 'bahasa lain' lama dilepas"
assert all(P.cek_mutu(e, [], _pola) == ["sama"] for e in _es), "masuk Belum diterjemahkan"
# istilah Jepang di kalimat Inggris dibiarkan apa adanya: dikunci sebagai token sebelum dikirim ke AI
_o = "[「]Hey, Young Wife Pussy (ワカヅマオメコ)!　Get a grip, Fujioー.」"
_m, _d = P.lindungi_tl(_o, _pola)
assert not P.JP.search(_m) and "ワカヅマオメコ" in _d and "ー" in _d, (_m, _d)
_ai = P.re.sub(r"Hey, Young Wife Pussy", "Hei, Memek Istri Muda", _m).replace("Get a grip", "Sadarlah")
_jadi, _ok = P.pulihkan(_ai, _d)
assert _ok and "(ワカヅマオメコ)" in _jadi and _jadi.startswith("[「]Hei"), _jadi
assert not P.sisa_jp(_o, _jadi, _pola), "istilah yang dibiarkan bukan 'masih berhuruf Jepang'"
assert "jepang" not in P.cek_mutu({"original": _o, "translation": _jadi, "kind": "dialog"}, [], _pola)
assert P.sisa_jp(_o, _jadi + " これは", _pola), "huruf Jepang baru (bukan dari asli) tetap ditandai"
P.SET["bahasa_sumber"] = "Jepang"
assert P.JP.search(P.lindungi_tl(_o, _pola)[0]), "game Jepang: katakana tetap diterjemahkan"
assert P.JP.search(P.lindungi_tl("「おはよう、Fujio！」", _pola)[0])
# matriks bahasa sumber x kasus: kalimat Inggris berisi istilah asing vs kalimat Jepang berisi kata Inggris
INGGRIS_ISTILAH = ["Hey, Young Wife Pussy (ワカヅマオメコ)! Get a grip.", "Okay, Sakura (さくら). Let's go home together.",
                   "Hmm... Is that so? (そうか)", "\\C[2]Lin Feng (林风)\\C[0]: What are you doing here?",
                   "Hey, Minji (민지)! Where are you going tonight?"]
JEPANG_LATIN = ["Game Over だよ、Retry する?", "「Good morning, everyone! Let's go to school」と彼は言った",
                "Press Z to ジャンプ and X to キャンセル now", "おはよう、Fujioさん！今日もGameしようね。"]
for t in INGGRIS_ISTILAH:
    assert P.deteksi_bahasa_teks(t) == "Inggris", (t, P.deteksi_bahasa_teks(t))
for t in JEPANG_LATIN:
    assert P.deteksi_bahasa_teks(t) == "Jepang", (t, P.deteksi_bahasa_teks(t))
for src, game, dijaga in [("Inggris", None, True), ("Spanyol", None, True), ("Jepang", None, False), ("Korea", None, False),
                          ("Mandarin", None, False), ("otomatis", "Jepang", False), ("otomatis", "Inggris", True)]:
    P.SET["bahasa_sumber"], P._BAHASA_GAME[0] = src, game
    for t in INGGRIS_ISTILAH:
        assert (not P._RE_RUN_ASING.search(P.lindungi_tl(t, _pola)[0])) == dijaga, (src, game, t)
    for t in JEPANG_LATIN:
        assert P._RE_RUN_ASING.search(P.lindungi_tl(t, _pola)[0]), ("kalimat Jepang tetap diterjemahkan", src, t)
P._BAHASA_GAME[0] = None
# campuran Mandarin + Jepang
P.SET["bahasa_sumber"] = "Jepang"
for t in ["サクラ说：你好，我们走吧！", "我叫サクラ，你呢？", "她說：「さようなら」", "获得经验值100点", "攻击力提升", "「天野」对你说了什么？"]:
    assert P.deteksi_bahasa_teks(t) == "Mandarin", (t, P.deteksi_bahasa_teks(t))
for src in ("Jepang", "Mandarin"):
    P.SET["bahasa_sumber"] = src
    for t in ["天野さん、おはよう！", "経験値を手に入れた。", "アイテム入手", "「小雪、行くぞ」", "攻撃力アップ", "戦闘開始",
              "「你好」って中国語で何て言うの？", "個人情報の取り扱いについて"]:
        assert P.deteksi_bahasa_teks(t) == "Jepang", (src, t, P.deteksi_bahasa_teks(t))
P.SET["bahasa_sumber"] = "otomatis"
P.SET["bahasa_sumber"] = "otomatis"
print("  ok: istilah Jepang/katakana di kalimat Inggris dibiarkan persis (tidak dilatinkan AI, tidak ditandai salah)")
P.SET["bahasa_sumber"] = "otomatis"
print("  ok: kalimat Inggris berkurung 「」/ー/istilah katakana tetap Inggris (diterjemahkan, tampil di Belum diterjemahkan)")
# simulasi semua pilihan bahasa sumber di aplikasi x kalimat campuran 2-3 bahasa (aplikasi menyalakan saring_bahasa bila
# bahasa sumber dipilih). T = diterjemahkan seluruhnya, J = diterjemahkan dengan istilah asing dibiarkan apa adanya,
# - = dibiarkan (bukan bahasa sumber), P = game sudah bahasa Indonesia (cukup dipoles)
_pola2 = P.re.compile(r"\[[^\]]*\]")
SET_APP = [("otomatis", "Jepang"), ("otomatis", "Inggris"), ("Jepang", None), ("Inggris", None), ("Korea", None),
           ("Mandarin", None), ("Spanyol", None), ("Indonesia", None)]
HARAP = [("Hey, Young Wife (ワカヅマオメコ)! Get a grip.",               "TJ-J---P"),
         ("Lin Feng (林风): What are you doing here?",                  "TJ-J---P"),
         ("Hey, Minji (민지)! Where are you going?",                    "TJ-J---P"),
         ("¿Qué haces aquí, Tanaka-san (田中さん)? No entiendo nada.",    "TJ----JP"),
         ("Hola amigo, ¿cómo estás? Vamos a la fiesta, let's go!",     "TT----TP"),
         ("Game Over だよ、Retry する?",                                 "TTT----P"),
         ("「你好」って中国語で何て言うの？",                                  "TTT----P"),
         ("我叫サクラ，你呢？",                                            "TT---T-P"),
         ("OK，我们走吧！",                                               "TT---T-P"),
         ("민지야, 어디 가? OK, let's go!",                               "TT--T--P"),
         ("사쿠라(さくら)야, 오늘 뭐 해?",                                    "TT--T--P"),
         ("Sakura (さくら) and Lin Feng (林风) are waiting for you.",     "TJ-J---P"),
         ("Minji (민지) said 「ありがとう」 to Sakura.",                    "TJ-J---P"),
         ("サクラ说：Let's go! 我们走吧",                                   "TT---T-P"),
         ("天野さん、おはよう！",                                            "TTT----P"),
         ("你在这里做什么？",                                              "TT---T-P"),
         ("민지야, 어디 가?",                                             "TT--T--P"),
         ("Where are you going tonight?",                             "TT-T---P"),
         ("¿Adónde vas esta noche?",                                  "TT----TP")]


def _keputusan(o, src, game):
    P.SET["bahasa_sumber"], P.SET["saring_bahasa"], P._BAHASA_GAME[0] = src, src != "otomatis", game
    bahasa = game if src == "otomatis" else src
    if bahasa == "Indonesia":
        return "P"
    if P.SET["saring_bahasa"] and bahasa in P.BAHASA_SUMBER and P.jelas_bukan_sumber(P.lindungi(o, _pola2)[0], bahasa):
        return "-"
    m, d = P.lindungi_tl(o, _pola2)
    return "J" if any(P._RE_RUN_ASING.fullmatch(x) for x in d) else "T"


salah = []
for t, harap in HARAP:
    dapat = "".join(_keputusan(t, s_, g_) for s_, g_ in SET_APP)
    if dapat != harap:
        salah.append((t, harap, dapat))
assert not salah, salah
P.SET["bahasa_sumber"], P.SET["saring_bahasa"], P._BAHASA_GAME[0] = "otomatis", False, None
print("  ok: simulasi 8 pilihan bahasa sumber x 19 kalimat campuran 2-3 bahasa sesuai harapan")
print("LULUS tes_bahasa_sumber")
