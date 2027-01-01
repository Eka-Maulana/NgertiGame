# Kelompok "akhir": kasus gaya baru untuk engine selain Unity/Unreal/Godot. Ditulis sesudah aturan selesai dan dibuka sekali,
# supaya angkanya menunjukkan hasil pada game yang belum pernah dilihat.
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else ".")
from bangun_lain import Catat, GameGM, GameKag, GameMV, GameRenpy, GameRGSS, cmd, kemas_asar, random_bytes, tulis, xp3_buat  # noqa: F401
from sim_kalimat import kal


# ---------------------------------------------------------------- RPG Maker
@kasus("AKHIR-RPGM", "akhir", "mz-kedai")
def _(g):
    gm = GameMV(mz=True)
    c = gm.c
    k = kal("en", 90, 14)
    gm.sistem["gameTitle"], gm.sistem["currencyUnit"] = "Tea House", "pearls"
    gm.acara(gm.dialog(k[0], k[1], nama="Suri"), gm.pilihan("Order tea", "Leave quietly"), cmd(108, "TODO rewrite this scene"),
             cmd(355, "$gameVariables.setValue(4, '" + c.t(k[2]) + "');"), cmd(657, "text = ignored"),
             cmd(357, "TeaHouse", "openMenu", "Open menu", {"header": c.t("Tonight's menu"), "items": json.dumps(["Green tea", "Rice cake"]), "bgm": c.k("Inn Theme"), "layout": c.k("two columns")}))
    c.t("Green tea", "Rice cake")
    gm.plugin = [("TeaHouse", True, "", {"Closed Text": c.t("We are closed for today."), "Open Hour": "8", "Bubble Font": c.k("Comic Neue"), "Staff": json.dumps([json.dumps({"Name": "Old Karim", "Greeting": k[3], "Face File": "Actor 2"})])})]
    c.t("Old Karim", k[3]), c.k("Actor 2")
    gm.berkas["js/plugins/TeaHouse.js"] = """/*:
 * @target MZ
 * @plugindesc Tea house. (developer text)
 * @param Closed Text
 * @type multiline_string
 * @param Bubble Font
 * @desc Font family used for the bubbles
 * @param Staff
 * @type struct<Staff>[]
 * @command openMenu
 * @arg header
 * @type string
 * @arg items
 * @type string[]
 * @arg bgm
 * @type file
 * @dir audio/bgm/
 */
/*~struct~Staff:
 * @param Name
 * @param Greeting
 * @param Face File
 */
(() => { const F = "Comic Neue"; if (navigator.language === "en US") { console.warn("Language is not checked yet"); }
 Window_Base.prototype.drawTea = function () { this.drawText("%s", 0, 0, 200); }; Sprite_Bubble.setText(""" + json.dumps(c.t("The kettle is singing.")) + """); })();
"""
    c.k("Language is not checked yet", "en US")
    gm.item("Items", "Cinnamon Stick", description=k[4], note="<Lore: " + c.t(k[5]) + ">\n<Shop Icon: cinnamon small>")
    gm.item("Skills", "Slow Pour", description=k[6], message1=" pours the tea slowly.", message2="")
    c.k("cinnamon small")
    return gm.hasil(g)


@kasus("AKHIR-RPGM", "akhir", "mv-jepang-asar")
def _(g):
    gm = GameMV(akar="www/")
    c = gm.c
    k = kal("ja", 90, 10)
    gm.sistem["gameTitle"] = "茶屋の夜"
    gm.acara(gm.dialog("\\\\n<女将>" + k[0]), gm.gulir(k[1], k[2]), cmd(356, "ShowInfo " + c.t(k[3])), cmd(356, "SetWeather 小雨 3"), nama="女将イベント")
    c.benar = [x.replace("\\\\n<女将>", "") for x in c.benar]
    c.netral += ["女将", "\\\\n<女将>" + k[0]]
    c.k("SetWeather 小雨 3", "女将イベント")
    gm.item("Armors", "麦わら帽子", description=k[4], note="<分類:頭装備>")
    c.k("頭装備")
    gm.umum.append({"id": 1, "name": "共通の処理", "trigger": 0, "list": [cmd(122, 5, 5, 0, 4, "'" + c.t(k[5]) + "'"), cmd(0)]})
    c.k("共通の処理")
    return gm.hasil(g, kemas_asar())


@kasus("AKHIR-RGSS", "akhir", "ace-kedai")
def _(g):
    gm = GameRGSS()
    c = gm.c
    k = kal("en", 95, 6)
    gm.sistem["gameTitle"] = c.t("Tea House") if "gameTitle" in gm.sistem else "Tea House"
    gm.acara(gm.dialog(k[0], k[1]), nama="keeper")
    c.k("keeper")
    gm.skrip = [("Tea", f'''class Window_Tea < Window_Command
  RECIPES = [
    ["Green Tea", 3, "{k[2]}", "Leaf Green"],
    ["Black Tea", 5, "{k[3]}", "Leaf Black"],
  ]
  # list of commands (developer note)
  def make_command_list
    add_command("Brew", :brew, true)
    add_command(Vocab::cancel, :cancel)
  end
  def draw_note
    draw_text_ex(0, 0, "{k[4]}\\\\nCome again!")
    msgbox_p("Recipe table is empty") if RECIPES.empty?
    RPG::SE.new("Water Pour", 80).play
    $game_message.add(sprintf("You have %d cups left.", @cups))
  end
end
'''), ("Main", "rgss_main { SceneManager.run }\n")]
    c.t("Green Tea", "Black Tea", k[2], k[3], "Brew", "You have %d cups left.")
    c.netral += [k[4] + "\\nCome again!", "Recipe table is empty", "Leaf Green", "Leaf Black"]
    c.k("Water Pour", "list of commands (developer note)")
    return gm.hasil(g)


# ---------------------------------------------------------------- Ren'Py
@kasus("AKHIR-RENPY", "akhir", "kedai-rpy")
def _(g):
    gm = GameRenpy()
    k = kal("en", 100, 9)
    gm.c.netral += ["Harbor of Lanterns"]
    gm.file("script.rpy", f'''define s = Character("Suri", who_color="#a0f")
define tea_names = {{"green": _("Green tea"), "black": _("Black tea")}}
default order = "green"
default letters = []
image bg shop = "images/tea shop.webp"

label start:
    s "{k[0]}"
    extend " Sit down, please."
    s "{k[1]}{{nw}}"
    $ letters.append("{k[2]}")
    centered "{k[3]}"
    menu:
        s "Which tea would you like?"
        "The usual ([tea_names[order]])" if order == "green":
            pass
        "Nothing, thanks":
            jump leave
    show screen board
label leave:
    if order == "never set":
        "{k[4]}"
    return
''', [k[0], " Sit down, please.", k[1], k[2], k[3], k[4], "Which tea would you like?", "Nothing, thanks", "Suri", "Green tea", "Black tea"], ["never set", "images/tea shop.webp"])
    gm.c.netral += ["The usual ([tea_names[order]])"]
    gm.file("board.rpy", '''
screen board():
    default tab = "today"
    frame:
        vbox:
            text "Today's special" style "board_title"
            text "[order] letters waiting"
            imagebutton idle "gui/bell.png" action NullAction() alt "Ring the bell"
            if tab == "today":
                text "Fresh bread"
            for x in letters:
                text x
''', ["Today's special", "Fresh bread"], ["board_title", "today", "gui/bell.png"])
    gm.c.netral += ["[order] letters waiting", "Ring the bell"]
    gm.layar = ["board"]
    gm.kode = ["tea_names['green']", "tea_names['black']", repr(k[2])]
    return gm.hasil(g)


# ---------------------------------------------------------------- KAG
@kasus("AKHIR-KAG", "akhir", "tyrano-kedai")
def _(g):
    gm = GameKag()
    k = kal("en", 110, 10)
    gm.ks("index.html", "<html><head><title>Tea</title></head></html>")
    gm.ks("data/scenario/macros.ks", """[macro name="notice"]
[iscript]
tf.line = mp.msg;
[endscript]
[ptext layer="2" name="nt" text="&tf.line" x="0" y="0" size="20"]
[endmacro]
[macro name="shop_item"]
[glink * color="btn" target="*buy"]
[endmacro]
[return]
""")
    gm.ks("data/scenario/first.ks", f"""[call storage="macros.ks"]
[chara_new name="suri" storage="chara/suri.png" jname="Suri"]
#suri
{k[0]}[p]
#??? 
{k[1]}[p]
#Old Karim
“{k[2]}”[l]
{k[3]}[r]{k[4]}[cm]
[shop_item text="Green tea" x="10" y="10"]
[ptext layer="1" page="fore" x="1" y="1" vertical="true" text='{k[5]}' name="note big"]
[if exp="sf.ending == 'good ending'"]
[dialog type="confirm" text="Watch the ending again?" target="*end" label_ok="Yes" label_cancel="Not today"]
[endif]
[eval exp="sf.ending = 'good ending'"]
[mask effect="fade In Down" time="100"]
; {k[6]}
[text_none]
*end
[s]
""", [k[0], k[1], k[3], k[4], k[5], "“" + k[2] + "”", "Suri", "Old Karim", "Green tea", "Watch the ending again?", "Yes", "Not today"], ["good ending", "fade In Down", k[6], "note big"])
    gm.c.netral += ["??? "]
    return gm.hasil(g, kemas_asar())


@kasus("AKHIR-KAG", "akhir", "kiri-kedai")
def _(g):
    gm = GameKag()
    k = kal("ja", 110, 9)
    gm.ks("startup.tjs", 'Scripts.execStorage("system/Initialize.tjs");\r\n')
    gm.ks("scenario/macro.ks", """@macro name=voice
@playse storage=%file buf=1
@endmacro
@macro name=pop
@layopt layer=message1 visible=true
@ch text="&mp.words"
@endmacro
@return
""".replace("\n", "\r\n"), (), (), "utf-16")
    gm.ks("scenario/first.ks", f"""@call storage=macro.ks
*top|茶屋の朝
@voice file="女将の声01"
［女将］
「{k[0]}」[k]
{k[1]}[k][n]
@pop words="{k[2]}"
@pop words=いらっしゃい
[locate x=10 y=10]{k[3]}[wt][ws buf=0]
[eval exp="f.客 = '常連'"]
[if exp="f.客 == '常連'"]{k[4]}[p][endif]
@title name="茶屋の夜"
[link storage="second.ks" exp="f.x=1"]お茶を頼む[endlink]　[link target=*top]帰る[endlink]
[s]
""".replace("\n", "\r\n"), [k[0], k[1], k[2], k[3], k[4], "いらっしゃい", "お茶を頼む", "帰る"], ["女将の声01", "常連"], "utf-16")
    gm.c.netral += ["茶屋の夜", "茶屋の朝", "女将"]

    def buat(g, f):
        xp3_buat(g + "/data.xp3", {"startup.tjs": f["startup.tjs"]}, lanjut=True)
        xp3_buat(g + "/scenario.xp3", {k: v for k, v in f.items() if k != "startup.tjs"}, kompres=True, potong=500)
        tulis(g, "chaya.exe", b"MZ" + bytes(99))
    return gm.hasil(g, buat=buat)


# ---------------------------------------------------------------- GameMaker
@kasus("AKHIR-GM", "akhir", "gms2-kedai")
def _(g):
    v = lambda n: ("v", n)
    gm = GameGM(17, True)
    k = kal("en", 120, 8)
    gm.aset("SPRT", "spr_kettle", "Tea Cup"), gm.aset("SOND", "Kettle Whistle"), gm.aset("ROOM", "Tea House")
    gm.skrip("gml_GlobalScript_tea", [
        ("=", "menu_text", ("c", "@@NewGMLArray@@", "Brew", "Serve", "Close shop")),
        ("[]=", "npc_talk", 0, k[0]), ("[]=", "npc_talk", 1, k[1]),
        ("c", "ds_map_set", v("tips"), "tip_1", k[2]),
        ("=", "phase", "morning rush"), ("c", "window_set_caption", "The Tea House"),
        ("c", "audio_play_sound", ("c", "asset_get_index", "Kettle Whistle"), 1, 0),
        ("c", "gml_Script_toast", ("+", "Earned ", ("c", "string", v("coins"))))],
        ["Brew", "Serve", "Close shop", k[0], k[1], k[2], "Earned "], ["morning rush"])
    gm.skrip("gml_Script_toast", [("c", "ds_queue_enqueue", v("toasts"), v("argument0"))])
    gm.skrip("gml_Object_o_ui_Draw_64", [
        ("=", "t", ("c", "ds_queue_head", v("toasts"))), ("c", "draw_text_transformed_colour", 1, 1, v("t"), 1, 1, 0, 1, 1, 1, 1, 1),
        ("c", "draw_text", 1, 1, ("ar", "menu_text", 0)), ("c", "draw_text", 1, 1, ("ar", "npc_talk", 0)),
        ("c", "draw_text", 1, 1, ("c", "ds_map_find_value", v("tips"), "tip_1")),
        ("if", ("==", v("phase"), "morning rush"), [("c", "draw_text", 1, 1, ("?", v("open"), "Open", "Closed"))]),
        ("c", "show_debug_message", "drawing the interface now")], ["Open", "Closed"], ["drawing the interface now"])
    gm.c.netral += ["The Tea House", "tip_1"]
    return gm.hasil(g)


# ---------------------------------------------------------------- Twine, Wolf, NScripter: pembuat gamenya diambil dari berkas kasusnya
def _ambil(nama, berkas):
    env = {"kasus": lambda *a, **k: (lambda f: f)}
    p = os.path.join(os.path.dirname(os.path.abspath(sys.modules["bangun_lain"].__file__)), berkas)
    exec(compile(open(p, encoding="utf-8").read(), berkas, "exec"), env)
    return [env[n] for n in nama]


GameTwine, tujuan_utuh = _ambil(("GameTwine", "tujuan_utuh"), "kasus_twine.py")
GameWolf, GameNS = _ambil(("GameWolf", "GameNS"), "kasus_wolfns.py")


@kasus("AKHIR-TWINE", "akhir", "sugarcube-kedai")
def _(g):
    gm = GameTwine()
    k = kal("en", 130, 9)
    gm.bagian("Tea House", f"""<<if visited() is 1>>{k[0]}<<else>>{k[1]}<</if>>
<<set $guest to {{name: "Karim", mood: "very tired", greeting: "{k[2]}"}}>>\\
$guest.greeting
<<if $guest.mood is "very tired">>He yawns.<</if>>
* [[Pour the tea|Pour][$tea to "green leaf"]]
* <<link "Ask his name">><<replace "#who">>$guest.name<</replace>><</link>>
<span id="who">Who is he?</span>
<<linkappend "Listen">> {k[3]}<</linkappend>>
<<message "Read the note">>{k[4]}<</message>>""", [k[0], k[1], k[2], k[3], k[4], "He yawns.", "Pour the tea", "Ask his name", "Who is he?", "Listen", "Read the note", "Karim"], ["very tired", "green leaf"])
    gm.bagian("Pour", f"{k[5]}<br><<return \"Go back\">>", [k[5], "Go back"])
    gm.bagian("PassageFooter", "//Day $day//", ["Day "])
    gm.js = "Macro.add('message', { tags: null, handler() { if (!this.args[0]) { return this.error('no text was given'); } } });\nsetup.endings = {a: {title: 'Quiet Evening', text: " + json.dumps(k[6]) + "}};\nDialog.setup('About this game');"
    gm.c.t("Quiet Evening", k[6], "About this game"), gm.c.k("no text was given")
    return gm.hasil(g, tujuan_utuh(gm))


@kasus("AKHIR-TWINE", "akhir", "harlowe-kedai")
def _(g):
    gm = GameTwine("Harlowe", "3.3.8")
    k = kal("en", 140, 8)
    gm.bagian("Tea House", f"""(set: $guest to "Karim", $seen to false)
{k[0]} (if: $seen)[{k[1]}](else:)[{k[2]}]
(link-reveal: "Open the window")[{k[3]}(set: $seen to true)]
(button:)[(link: "Pour")[Hot tea, $guest?]]
[[Leave the shop->Street]]
(for: each _x, ...(a: 1,2))[Cup _x ]
(live: 2s)[(stop:)The kettle whistles.]
|aside)[{k[4]}]
(show: ?aside)""", [k[0], k[1], k[2], k[3], k[4], "Open the window", "Pour", "Hot tea, ", "Leave the shop", "Cup ", "The kettle whistles.", "Karim"])
    gm.bagian("Street", k[5], [k[5]])
    return gm.hasil(g, tujuan_utuh(gm))


@kasus("AKHIR-WOLFNS", "akhir", "wolf-kedai")
def _(g):
    gm, C = GameWolf(), GameWolf.cmd
    k = kal("ja", 130, 9)
    gm.peta["茶屋"] = [C(101, (), [f"女将\r\n「{k[0]}」"]), C(102, (2,), ["お茶を頼む", "帰る"]), C(300, (0,), ["お知らせ表示", k[1], "黄色"]),
                      C(122, (1600002, 0), ["看板娘"]), C(122, (3000020, 0), [k[2]]), C(103, (), ["仮の台詞です。後で直す。"]), C(150, (0x20, 3), ["\\s[20]"])]
    gm.ce[4] = [C(101, (), [k[3]]), C(112, (1, 1600005), ["黄色"]), C(251, (0,), ["Save/客.csv"]), C(250, (1, 0, 0), ["営業中", "店", "", "状態"])]
    gm.db += [("お茶", ["名前", "味の説明", "淹れる音"], [["緑茶", k[4], "湯の音"], ["ほうじ茶", k[5], "湯の音"]]), ("ヒント", ["本文"], [[k[6]], [k[7]]])]
    gm.c.t(k[:8], "お茶を頼む", "帰る", "緑茶", "ほうじ茶")
    gm.c.k("黄色", "お知らせ表示", "仮の台詞です。後で直す。", "Save/客.csv", "状態")
    gm.c.netral += ["女将", "看板娘", "営業中", "湯の音"]
    return gm.hasil(g)


@kasus("AKHIR-WOLFNS", "akhir", "ns-kedai")
def _(g):
    k = kal("ja", 140, 9)
    gm = GameNS()
    gm.b(f"""*define
caption "茶屋の夜"
defsub tegami
defsub kaigyou
rmenu "しおりを挟む",save,"しおりを開く",load,"やめる",end
game
*start
mov %1,3
bgmstop
tegami "母より","{k[0]}"
{k[1]}/
{k[2]}\\
%1日後。@
「{k[3]}」!d500「{k[4]}」\\
if %1>2 select "お茶を飲む",*a,"外へ出る",*b
*a
mov $10,"湯の温度"
if $10="湯の温度" {k[5]}\\
nsa
lsph 7,":s18,18,0;#FFFFFF#AAAAAA{k[6]}",0,0
cmp %0,$10,"湯の温度"
*b
end
*tegami
getparam $11,$12
puttext $11
mov $13,$12
puttext $13
return""", ["茶屋の夜", "しおりを挟む", "しおりを開く", "やめる", "母より", k[0], k[1], k[2], k[3], k[4], k[6], "お茶を飲む", "外へ出る", "日後。"], ["湯の温度"])
    gm.c.netral.append(k[5])
    return gm.hasil(g)
