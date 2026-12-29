# Kasus simulasi TyranoScript dan KiriKiri (KAG). Skrip karangan sendiri, gaya tag dari dokumentasi umum kedua engine.
import re

from bangun_lain import GameKag, kemas_asar, kemas_nw, tulis, xp3_buat  # noqa: F401
from sim_kalimat import kal


def tyrano(gm, bhs="ja", a=0):
    k = kal(bhs, a, 12)
    n1, n2 = ("春香", "漁師") if bhs == "ja" else ("Mira", "Old Fisher")
    p1, p2, jd = ("海へ行く", "家に帰る", "港の朝") if bhs == "ja" else ("Go to the sea", "Go home", "Harbor morning")
    gm.ks("index.html", "<html><head><title>Kota</title></head><body></body></html>")
    gm.ks("data/system/Config.tjs", ";System.title = Kota\n;scWidth = 1280\n", (), ["System.title = Kota"])
    gm.ks("data/scenario/first.ks", f''';最初のシナリオ（開発者メモ）
*start|{jd}
[title name="{jd}"]
[bg storage="room.jpg" time="100"]
[chara_new name="haruka" storage="chara/haruka.png" jname="{n1}"]
#{n1}
{k[0]}[l][r]
{k[1]}[p]
#
{k[2]}[p]
#{n2}:smile
「[ruby text="みなと"]{k[3][0]}{k[3][1:]}」[l][cm]
[glink color="blue" storage="scene1.ks" target="*umi" size="20" x="360" y="150" text="{p1}"]
@glink color="blue" target="*ie" x="360" y="250" text="{p2}"
[s]
*umi
[ptext layer="1" page="fore" text="{k[4]}" x="100" y="20" size="24"]
[eval exp="f.place = 'harbor'"]
[iscript]
f.flag = "opened";
console.log("scene umi is loaded");
[endscript]
/*
{k[5]}
*/
{k[6]}[font color="red"]{k[7]}[resetfont][p]
[jump target="*start" cond="f.flag == 'opened'"]
*ie
[link target="*start"]{p2}[endlink][r]
[dialog type="alert" text="{k[8]}"]
[button graphic="btn.png" hint="{k[9]}" target="*start"]
[s]
''', [k[0], k[1], k[2], k[4], k[6], k[7], k[8], k[9], p1, p2, n1, n2], ["最初のシナリオ（開発者メモ）", "haruka", "room.jpg", "scene umi is loaded", "opened", "harbor", k[5]] if bhs == "ja" else ["haruka", "scene umi is loaded", "opened", "harbor", k[5]])
    gm.c.t(f'「[ruby text="みなと"]{k[3]}」')
    gm.c.netral += [jd, "みなと", "smile"]
    return gm


@kasus("KAG", "latih", "tyrano-jepang")
def _(g):
    return tyrano(GameKag()).hasil(g)


@kasus("KAG", "latih", "tyrano-inggris-asar")
def _(g):
    return tyrano(GameKag(), "en").hasil(g, kemas_asar())


@kasus("KAG", "latih", "tyrano-exe-nw")
def _(g):
    return tyrano(GameKag(), "ja", 5).hasil(g, kemas_nw("Kota.exe", exe=True))


@kasus("KAG", "latih", "tyrano-variabel-teks")
def _(g):
    """Teks yang disimpan di variabel lalu ditampilkan [emb], dan daftar di [iscript]."""
    gm = tyrano(GameKag(), "en")
    a, b, d = kal("en", 13, 3)
    gm.ks("data/scenario/var.ks", f'''*var
[eval exp="f.letter = '{a}'"]
[emb exp="f.letter"][p]
[iscript]
f.items = [{{id: "rope", name: "Old Rope", desc: "{b}"}}, {{id: "glass", name: "Glass Bottle", desc: "{d}"}}];
f.mode = "night view";
if (f.mode == "day view") {{ alert("Mode is wrong, check the script"); }}
tf.popup_text = "You found something!";
[endscript]
[ptext layer="0" text="&f.items[0].name" x="0" y="0"]
''', [a, b, d, "Old Rope", "Glass Bottle", "You found something!"], ["rope", "glass", "night view", "day view"])
    gm.c.netral.append("Mode is wrong, check the script")
    return gm.hasil(g)


@kasus("KAG", "latih", "tyrano-macro-teks")
def _(g):
    gm = tyrano(GameKag(), "en", 3)
    k = kal("en", 16, 4)
    gm.ks("data/scenario/macro.ks", '[macro name="mail"]\n[ptext layer="1" text="%subject" x="10" y="10"]\n[mtext text="%body" x="10" y="40"]\n[endmacro]\n[macro name="talk"]\n[chara_mod name="%who" face="%face"]\n[endmacro]\n[return]\n')
    gm.ks("data/scenario/mail.ks", f'''[mail subject="A letter from home" body="{k[0]}"]
[mail subject="Market news" body="{k[1]}"]
[talk who="haruka" face="big smile"]
[mail subject="Reminder" body="{k[2]}"]
''', ["A letter from home", "Market news", "Reminder", k[0], k[1], k[2]], ["big smile"])
    return gm.hasil(g)


def kiri(gm, bhs="ja", a=0, enc="cp932"):
    k = kal(bhs, a, 12)
    gm.ks("startup.tjs", 'Scripts.execStorage("system/Initialize.tjs");\r\n')
    gm.ks("system/Config.tjs", 'class Config { var title = "港の朝"; }\r\n// 開発者メモ：後で直す\r\n', (), ["開発者メモ：後で直す"], enc)
    gm.c.netral.append("港の朝")
    t = f'''; 開発者メモ
*start|港の朝
[wait time=200]
@bg storage="room" time=100
【春香】「{k[0]}」[l][r]
{k[1]}[p]
[cm]
[nm t="漁師"]{k[2]}[l]
{k[3]}[pg]
[link target="*umi"]海へ行く[endlink][r]
[link target="*ie"]家に帰る[endlink][s]
*umi|海
[iscript]
f.place = "harbor";
Debug.message("海の場面");
[endscript]
[image storage="umi" page=fore layer=base]
{k[4]}[r]{k[5]}[p]
[if exp="f.place=='港'"]
{k[6]}[p]
[endif]
[jump target="*start"]
'''.replace("\n", "\r\n")
    gm.ks("scenario/first.ks", t, [k[0], k[1], k[2], k[3], k[4], k[5], k[6], "海へ行く", "家に帰る"], ["開発者メモ", "海の場面", "room", "港"], enc)
    gm.c.netral += ["漁師", "春香"]
    return gm


@kasus("KAG", "latih", "kiri-lepas-sjis")
def _(g):
    return kiri(GameKag()).hasil(g, buat=lambda g, f: [tulis(g, k, v) for k, v in f.items()] + [tulis(g, "krkr.exe", b"MZ" + bytes(99))])


@kasus("KAG", "latih", "kiri-xp3-utf16")
def _(g):
    def buat(g, f):
        xp3_buat(g + "/data.xp3", f, kompres=True)
        tulis(g, "kota.exe", b"MZ" + bytes(99))
    return kiri(GameKag(), "ja", 3, "utf-16").hasil(g, buat=buat)


@kasus("KAG", "latih", "kiri-xp3-lanjut")
def _(g):
    """Kepala XP3 KrkrZ (penunjuk indeks lanjutan), indeks polos, isi beberapa segmen, dan patch."""
    def buat(g, f):
        xp3_buat(g + "/data.xp3", f, "polos", lanjut=True, potong=300)
        baru = {"first2.ks": "*x\r\n今日はパッチの日です。[p]\r\n".encode("cp932")}
        xp3_buat(g + "/patch.xp3", baru, lanjut=True, kompres=True)
        tulis(g, "kota.exe", b"MZ" + bytes(99))
    gm = kiri(GameKag(), "ja", 6)
    gm.c.t("今日はパッチの日です。")
    return gm.hasil(g, buat=buat)


@kasus("KAG", "latih", "kiri-xp3-di-exe")
def _(g):
    def buat(g, f):
        xp3_buat(g + "/kota.exe", f, awal=b"MZ" + bytes(4094), kompres=True)
    return kiri(GameKag(), "ja", 8).hasil(g, buat=buat)


@kasus("KAG", "latih", "kiri-pilihan-tjs")
def _(g):
    gm = kiri(GameKag())
    gm.ks("scenario/sub.ks", '''*sub
[eval exp="f.sel1 = '市場を見る', f.sel2 = '宿に戻る'"]
[seladd text="市場を見る" target="*a"]
[seladd text="宿に戻る" target="*b"]
[select]
[mail title="母からの手紙" body="体に気をつけてね。"]
[mail title="市場の知らせ" body="明日は休みです。"]
[quake time=100 effect="強い揺れ"]
'''.replace("\n", "\r\n"), ["市場を見る", "宿に戻る", "母からの手紙", "市場の知らせ", "体に気をつけてね。", "明日は休みです。"], ["強い揺れ"], "cp932")
    return gm.hasil(g, buat=lambda g, f: xp3_buat(g + "/data.xp3", f))


@kasus("KAG", "latih", "kiri-terkunci")
def _(g):
    """Satu arsip isinya dienkripsi: dikenali terkunci, arsip lain tetap diambil."""
    import random

    def buat(g, f):
        xp3_buat(g + "/data.xp3", f, kompres=True)
        xp3_buat(g + "/bab2.xp3", {"scenario/bab2.ks": random.Random(4).randbytes(3000), "scenario/bab3.ks": random.Random(5).randbytes(3000)})
    return kiri(GameKag()).hasil(g, buat=buat, terkunci=["bab2.xp3"])


# ---------------------------------------------------------------- sisihan
@kasus("KAG", "sisihan", "tyrano-tanpa-jname")
def _(g):
    """Tokoh Jepang tanpa jname, nama lewat variabel, tanda kutip tunggal, atribut tanpa kutip, komentar di tengah."""
    k = kal("ja", 20, 8)
    gm = GameKag()
    gm.ks("index.html", "<html><head><title>Mori</title></head></html>")
    gm.ks("data/scenario/first.ks", f"""*start
[chara_new name=夏樹 storage="chara/natsu.png"]
[chara_face name=夏樹 face=喜び storage="chara/natsu2.png"]
[chara_config talk_focus="none"]
#夏樹
{k[0]}[p]
;ここから夜のシーン
#&f.player
{k[1]}[p]
#夏樹:喜び
{k[2]}[r]
{k[3]}[p]
[glink text='はい、行きます' target='*a' color='btn_01']
[glink text=いいえ target=*b]
[s]
*a
[if exp="f.key == '銀の鍵'"]
{k[4]}[p]
[else]
{k[5]}[p]
[endif]
[eval exp="f.key = '銀の鍵'"]
[eval exp="tf.msg = '{k[6]}'"]
[ptext name="info" layer=0 x=10 y=10 text=&tf.msg]
[playse storage="ドア.ogg"]
*b
[jump storage="夜.ks" target="*始まり"]
""", [k[i] for i in range(7)] + ["はい、行きます", "いいえ"], ["ここから夜のシーン", "喜び", "銀の鍵", "ドア.ogg", "夜.ks", "*始まり", "&f.player", "btn_01"])
    gm.ks("data/scenario/夜.ks", f"*始まり\n{k[7]}[p]\n[return]\n", [k[7]], ["始まり"])
    gm.c.netral.append("夏樹")
    return gm.hasil(g, pr={"ikut": lambda lt, a, b: "chara_new" in a and re.sub(r' jname=".*?"', "", b) == a})


@kasus("KAG", "sisihan", "tyrano-daftar-kode")
def _(g):
    """Data menu di [iscript] (quest, surat, toko) dan halaman [html]."""
    k = kal("en", 24, 6)
    gm = GameKag()
    gm.ks("index.html", "<html><head><title>Mori</title></head></html>")
    gm.ks("data/scenario/first.ks", f"""*start
[iscript]
// quest list for the test build
f.quests = [];
f.quests.push({{key: "letter", title: "Deliver the letter", detail: '{k[0]}', img: "letter.png"}});
f.quests.push({{key: "boat", title: "Repair the boat", detail: '{k[1]}', img: "boat.png"}});
var phase = "phase two";
switch (phase) {{ case "phase two": tf.next = "second.ks"; break; }}
tf.labels = {{yes: "Yes, please", no: "Not now"}};
$("#status").text("Harbor status: calm");
$(".menu_button").addClass("button big");
[endscript]
[html name="help"]
<style>.help {{ color: red; }}</style>
<div class="help_box"><h1>How to play</h1><p>{k[2]}</p></div>
[endhtml]
#
{k[3]}[p]
[emb exp="'Coins: ' + f.coins"][p]
[emb exp="f.rain ? 'It is raining' : 'The sky is clear'"][p]
""", [k[0], k[1], k[2], k[3], "Deliver the letter", "Repair the boat", "Yes, please", "Not now", "Harbor status: calm", "How to play", "Coins: ", "It is raining", "The sky is clear"], ["phase two", "letter.png", "second.ks", "button big", "quest list for the test build", "help_box"])
    return gm.hasil(g)


@kasus("KAG", "sisihan", "kiri-macro-nama")
def _(g):
    """Macro nama tokoh dan jendela pesan sendiri, satu nilai dipakai sebagai pembanding, tag bertumpuk."""
    k = kal("ja", 30, 7)
    gm = GameKag()
    gm.ks("startup.tjs", 'Scripts.execStorage("system/Initialize.tjs");\r\n')
    gm.ks("scenario/macro.ks", """[macro name=nm]
[if exp="mp.t=='僕'"][eval exp="f.c=1"][endif]
[ch text="【"][ch text=%t][ch text="】"][r]
[endmacro]
[macro name=memo]
[ch text=%isi|空]
[quake time=%lama|100]
[endmacro]
[return]
""".replace("\n", "\r\n"), (), (), "cp932")
    gm.ks("scenario/first.ks", f"""*start|始まり
[call storage="macro.ks"]
[nm t="冬馬"]
「{k[0]}」[l][r]
{k[1]}[np]
[nm t="僕"]
「{k[2]}」[np]
[memo isi="{k[3]}" lama=200]
[eval exp="f.名前 = '冬馬'"]
[font color=0xff0000]{k[4]}[resetfont][l][er]
[ruby text="とけい"]時計が鳴った。[p]
[button graphic="btn" hint="{k[5]}" target="*a"]
@eval exp="System.inform('{k[6]}')"
[eval exp="Debug.message('デバッグ用の文字')"]
[s]
""".replace("\n", "\r\n"), [k[0], k[1], k[2], k[3], k[4], k[5], k[6], "時計が鳴った。", "冬馬"], ["僕", "デバッグ用の文字", "macro.ks"], "cp932")
    gm.c.netral += ["とけい", '[ruby text="とけい"]時計が鳴った。', "【", "】", "空", "始まり"]
    return gm.hasil(g, buat=lambda g, f: xp3_buat(g + "/data.xp3", f, kompres=True))


@kasus("KAG", "sisihan", "kiri-rusak-dan-xor")
def _(g):
    """Arsip terpotong, skrip lepas yang diacak, dan skrip biasa: yang biasa tetap terambil."""
    import random

    def buat(g, f):
        xp3_buat(g + "/data.xp3", f)
        xp3_buat(g + "/extra.xp3", {"scenario/x.ks": "テスト".encode("cp932") * 90})
        b = open(g + "/extra.xp3", "rb").read()
        open(g + "/extra.xp3", "wb").write(b[:-60])
        tulis(g, "scenario/bab4.ks", random.Random(9).randbytes(5000))
    return kiri(GameKag(), "ja", 9, "utf-16").hasil(g, buat=buat, terkunci=["bab4.ks"], pesan=[r"extra\.xp3[^\n]*(rusak|terpotong)|(rusak|terpotong)[^\n]*extra\.xp3"])
