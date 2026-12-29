# Kasus simulasi Twine: SugarCube, Harlowe, Chapbook, Snowman, dan Twine 1. Cerita karangan sendiri.
import html
import os
import re

from bangun_lain import Catat, periksa_baca, tulis
from sim_kalimat import kal


class GameTwine:
    def __init__(self, format="SugarCube", versi="2.37.3", lama=False):
        self.format, self.versi, self.lama = format, versi, lama
        self.c, self.p, self.js, self.css = Catat(), [], "", ""

    def bagian(self, nama, teks, benar=(), salah=(), tag=""):
        self.p.append((nama, tag, teks))
        self.c.t(list(benar)), self.c.k(list(salah))

    def html(self):
        e = lambda s: html.escape(s, quote=True)
        if self.lama:
            f = lambda s: e(s).replace("\\", "\\s").replace("\n", "\\n").replace("\t", "\\t")
            isi = "".join(f'<div tiddler="{e(n)}" tags="{t}" created="201401010000" modifier="twee">{f(x)}</div>' for n, t, x in self.p)
            return f'<html><head><title>Kota</title><script>var version = "1.4.2";</script></head><body><div id="passages"></div><div id="storeArea" hidden>{isi}</div></body></html>'
        isi = "".join(f'<tw-passagedata pid="{i + 1}" name="{e(n)}" tags="{t}" position="100,{i * 100}" size="100,100">{e(x)}</tw-passagedata>' for i, (n, t, x) in enumerate(self.p))
        return (f'<!DOCTYPE html><html><head><meta charset="UTF-8"><title>Kota</title><script id="script-sugarcube">var a="Save to disk";</script></head><body><div id="story"></div>'
                f'<tw-storydata name="Kota" startnode="1" creator="Twine" creator-version="2.8.1" format="{self.format}" format-version="{self.versi}" ifid="AAAA" options="" tags="" zoom="1" hidden>'
                f'<style role="stylesheet" id="twine-user-stylesheet" type="text/twine-css">{self.css}</style><script role="script" id="twine-user-script" type="text/twine-javascript">{self.js}</script>'
                f'{isi}</tw-storydata></body></html>')

    def hasil(self, g, ikut=None, **op):
        tulis(g, "index.html", self.html())
        return self.c.hasil(periksa_baca(tw_baca, tw_baca(g), ikut=ikut, longgar=seragam_uji), **op)


def seragam_uji(t):
    """Bentuk setara dianggap sama: [[X]] = [[X|X]], <<choice "P" "T">> = <<choice [[T|P]]>>, <<option "X">> = <<option "X" "X">>, kait bernama."""
    q = lambda s: re.findall(r'"([^"]*)"', s)
    t = re.sub(r"\[\[([^\]|]+?)->([^\]]+)\]\]", r"[[\1|\2]]", t)
    t = re.sub(r"\[\[([^\]|]+?)<-([^\]]+)\]\]", r"[[\2|\1]]", t)
    t = re.sub(r"\[\[([^\]|]+)\]", r"[[\1|\1]", t)
    t = re.sub(r'<<choice ("[^>]*)>>', lambda m: f"<<choice [[{q(m.group(1))[-1]}|{q(m.group(1))[0]}]]>>", t)
    t = re.sub(r'<<actions ("[^>]*)>>', lambda m: "<<actions " + " ".join(f"[[{x}|{x}]]" for x in q(m.group(1))) + ">>", t)
    t = re.sub(r'<<option ("[^"]*")>>', r"<<option \1 \1>>", t)
    t = re.sub(r"\|tl\w+>\[([^\]]*)\]", r"\1", t)
    t = re.sub(r'\((click|replace): (?:\?tl\w+|"[^"]*")\)', r"(\1: @)", t)
    return t.replace("？", "?").replace("！", "!")


def tw_baca(g):
    """Pembaca terpisah: tiap passage dan skrip jadi baris-baris; semua di luar passage harus tetap."""
    t = open(os.path.join(g, "index.html"), encoding="utf-8").read()
    out = {}

    def simpan(nama, isi):
        for i, b in enumerate(isi.split("\n")):
            out[f"{nama}/{i}"] = b
        return "@"
    t = re.sub(r'(<tw-passagedata pid="(\d+)"[^>]*>)(.*?)(</tw-passagedata>)', lambda m: m.group(1) + simpan("P" + m.group(2), html.unescape(m.group(3))) + m.group(4), t, flags=re.S)
    t = re.sub(r'(<div tiddler="([^"]*)"[^>]*>)(.*?)(</div>)', lambda m: m.group(1) + simpan("D" + m.group(2), html.unescape(m.group(3)).replace("\\n", "\n").replace("\\t", "\t").replace("\\s", "\\")) + m.group(4), t, flags=re.S)
    t = re.sub(r'(<script role="script"[^>]*>)(.*?)(</script>)', lambda m: m.group(1) + simpan("JS", m.group(2)) + m.group(3), t, flags=re.S)
    simpan("luar", t)
    return out


def tujuan_utuh(gm):
    """Semua tujuan tautan di hasil Inject harus nama passage yang ada."""
    ada = {n for n, _, _ in gm.p}

    def ikut(lt, a, b):
        """Bentuk setara yang diubah app (choice/actions/option/click) boleh, asal tujuannya tetap."""
        tuj = set(re.findall(r"\[\[[^\]|]*\|([^\]]*)\]\]", b))
        return bool(re.search(r"<<(choice|actions|option)|\((click|replace|click-replace):|\|tl\w+>\[", a + b)) and tuj <= ada
    return ikut


def sugar(gm, a=0, bhs="en"):
    k = kal(bhs, a, 12)
    gm.bagian("Start", f"""<<set $name to "Mira">>\\
{k[0]}

"{k[1]}" said $name. //Really?//
<<if $flag is "met friend">>{k[2]}<<else>>{k[3]}<</if>>
[[Go to the harbor|Harbor]]
[[Harbor]]
[[Talk to the baker->Bakery]]
[[Ask again|Start][$count += 1]]
<<link "Open the box" "Harbor">><<set $flag to "met friend">><</link>>
<<button "Wait">><<run Engine.play("Bakery")>><</button>>
<img src="img/town map.png" alt="">""", [k[0], k[1], k[2], k[3], "Go to the harbor", "Harbor", "Talk to the baker", "Ask again", "Open the box", "Wait", "Mira"], ["met friend", "img/town map.png"])
    gm.bagian("Harbor", f"""/* developer note: fix the pacing here */
{k[4]}
<<choice "Bakery" "Back to town">>
<<actions "Start" "Bakery">>
<span class="big red">{k[5]}</span>""", [k[4], k[5], "Back to town"], ["developer note: fix the pacing here", "big red"])
    gm.bagian("Bakery", f"""{k[6]}
<<back "Return">>""", [k[6], "Return"])
    gm.bagian("StoryCaption", "Coins: $coins", ["Coins:"])
    gm.bagian("StoryInit", "<<set $coins to 0>>\n<<set $flag to \"not yet\">>", (), ["not yet"])
    gm.bagian("css", ".a { color: red; }", (), [".a { color: red; }"], "stylesheet")
    gm.c.netral += ["Start", "Bakery", "<<actions [[Start|Start]] [[Bakery|Bakery]]>>"]
    return gm


@kasus("TWINE", "latih", "sugarcube-dasar")
def _(g):
    gm = sugar(GameTwine())
    return gm.hasil(g, tujuan_utuh(gm))


@kasus("TWINE", "latih", "sugarcube-data")
def _(g):
    """Objek di StoryInit, literal di skrip cerita, notify, print, dan nilai yang dibandingkan."""
    gm = sugar(GameTwine(), 5, "ja")
    k = kal("en", 20, 6)
    gm.bagian("StoryInit", f'''<<set $items to {{
  rope: {{name: "Old Rope", desc: "{k[0]}", icon: "rope icon.png"}},
  lamp: {{name: "Brass Lamp", desc: "{k[1]}", icon: "lamp icon.png"}}
}}>>
<<set $phase to "Quiet Night">>
<<set $greeting to "{k[2]}">>''', ["Old Rope", "Brass Lamp", k[0], k[1], k[2]], ["rope icon.png", "Quiet Night"])
    gm.bagian("Shop", '''$greeting
<<print $items.rope.name>>: <<= $items.rope.desc>>
<<if $phase is "Quiet Night">>The shop is closed.<</if>>
<<notify>>Saved.<</notify>>
<<print "You have " + $coins + " coins.">>
<<cycle "$color">><<option "Red">><<option "Dark blue">><</cycle>>
<<if $color is "Red">>A fine choice.<</if>>''', ["The shop is closed.", "Saved.", "You have ", " coins.", "Red", "Dark blue", "A fine choice."])
    gm.js = f'''setup.tips = ["{k[3]}", "{k[4]}"];
Config.saves.isAllowed = function () {{ return tags("no save") === 0; }};
UI.alert("{k[5]}");
setup.mode = "easy mode"; if (setup.mode === "easy mode") {{ $("#a").addClass("fade in"); }}'''
    gm.c.t(k[3], k[4], k[5]), gm.c.k("easy mode", "fade in", "no save")
    return gm.hasil(g, tujuan_utuh(gm))


@kasus("TWINE", "latih", "sugarcube-widget")
def _(g):
    gm = sugar(GameTwine(), 2)
    k = kal("en", 27, 3)
    gm.bagian("widgets", '''<<widget "say">><div class="box"><b>$args[0]</b>: $args[1]</div><<if $args[2] is "happy face">><img src="happy.png"><</if>><</widget>>
<<widget "pic">><img @src="_args[0]"><</widget>>''', (), ["happy face", "happy.png"], "widget")
    gm.bagian("Talk", f'''<<say "Mira" "{k[0]}" "happy face">>
<<say "Old Fisher" "{k[1]}">>
<<pic "town at night">>
<<say 'Mira' '{k[2]}'>>''', [k[0], k[1], k[2], "Mira", "Old Fisher"], ["town at night"])
    return gm.hasil(g, tujuan_utuh(gm))


@kasus("TWINE", "latih", "harlowe")
def _(g):
    gm = GameTwine("Harlowe", "3.3.9")
    k = kal("en", 8, 8)
    gm.bagian("Start", f"""(set: $name to "Mira")(set: $mood to "calm sea")
{k[0]}
$name says: "{k[1]}"
(if: $mood is "calm sea")[{k[2]}](else:)[{k[3]}]
(link: "Open the letter")[{k[4]}]
(link-goto: "Leave the house", "Harbor")
(link-reveal: "Knock again")[ Nobody answers.]
[[Walk->Harbor]]
(text-color: "dark red")[Danger ahead.]
|door>[The door is locked.] (click: ?door)[It opens.]""", [k[0], k[1], k[2], k[3], k[4], "Open the letter", "Leave the house", "Knock again", "Nobody answers.", "Walk", "Danger ahead.", "The door is locked.", "It opens.", "Mira"], ["calm sea", "dark red"])
    gm.bagian("Harbor", f"""{k[5]}
(set: $hint to "{k[6]}")
Look at the lantern.
(click: "lantern")[It is still warm.]
(print: $hint)
(either: "It rains.", "The sun shines.")
(alert: "Autosaved!")
(display: "Start")""", [k[5], k[6], "Look at the ", "lantern", "It is still warm.", "It rains.", "The sun shines.", "Autosaved!"])
    gm.c.netral += ["Harbor", "Start"]
    return gm.hasil(g, tujuan_utuh(gm))


@kasus("TWINE", "latih", "twine1")
def _(g):
    gm = GameTwine(lama=True)
    k = kal("en", 14, 5)
    gm.bagian("Start", f"""{k[0]}
<<set $door = "shut tight">>
<<if $door eq "shut tight">>{k[1]}<<endif>>
[[Go inside|House]]
<<choice "House" "Sneak in">>""", [k[0], k[1], "Go inside", "Sneak in"], ["shut tight"])
    gm.bagian("House", f"{k[2]}\\\\o/\n{k[3]}\n[[Start]]", [k[2], k[3]])
    gm.bagian("StoryAuthor", "by a friend", ["by a friend"])
    gm.bagian("kode", 'macros.go = { handler: function () { alert("Wrong place, traveler!"); } };', ["Wrong place, traveler!"], (), "script")
    gm.c.netral += ["Start", "House", "[[Start|Start]]"]
    return gm.hasil(g, tujuan_utuh(gm))


@kasus("TWINE", "latih", "chapbook")
def _(g):
    gm = GameTwine("Chapbook", "2.2.0")
    k = kal("en", 9, 6)
    gm.bagian("Start", f"""weather: 'light rain'
hasKey: false
--
{k[0]}

[if hasKey]
{k[1]}

[cont]
The weather is {{weather}}.
{{reveal link: 'Look closer', text: 'A small mark.'}}
{{embed passage: 'Side note'}}
> [[Go on->Side note]]""", [k[0], k[1], "The weather is ", "Look closer", "A small mark.", "Go on"], ["hasKey"])
    gm.c.netral.append("light rain")
    gm.bagian("Side note", f"{k[2]}\n[align center]\n{k[3]}", [k[2], k[3]])
    return gm.hasil(g, tujuan_utuh(gm))


# ---------------------------------------------------------------- sisihan
@kasus("TWINE", "sisihan", "sugarcube-campur")
def _(g):
    """Gaya penulisan lain: kutip tunggal, == dan eq, objek bersarang, tautan <<link [[..]]>>, tabel HTML, <<switch>>."""
    gm = GameTwine()
    k = kal("en", 40, 12)
    gm.bagian("Beginning", f"""<<nobr>>
<table><tr><td>{k[0]}</td><td>Price</td></tr></table>
<</nobr>>
<<link [[Leave the inn|Road]]>><<set $done to true>><</link>>
<<switch $weather>><<case "heavy rain">>{k[1]}<<case "Clear Sky">>{k[2]}<<default>>{k[3]}<</switch>>
<<if $rank == 'Black Belt'>>You bow.<</if>>
<<run setup.log("Entering the inn")>>
Your title: <<= $title>>. Mood: _mood
<<set $title to 'Young Smith'>><<set _mood to "Rather tired">><<set $rank to "Black Belt">>
<<textbox "$hero" "Your name">>
<<timed 2s>>{k[4]}<</timed>>
<<include "Side Part">>
<a data-passage="Road">Take the road</a> <<return>>
/% old idea: talk to the cook %/""", [k[0], "Price", k[1], k[2], k[3], k[4], "Leave the inn", "You bow.", "Young Smith", "Rather tired", "Take the road", "Your title: "],
              ["heavy rain", "Clear Sky", "Black Belt", "Entering the inn", "Side Part"])
    gm.c.netral += ["Your name", "old idea: talk to the cook"]
    gm.bagian("Side Part", k[5], [k[5]])
    gm.bagian("Road", f"""<<if ndef $x>>{k[6]}<</if>>
<<set $people to [{{name: "Tom Reed", role: "road guard", line: "{k[7]}"}}, {{name: 'Ana', role: "cook", line: '{k[8]}'}}]>>
<<for _i to 0; _i lt $people.length; _i++>>$people[_i].name: <<print $people[_i].line>><br><</for>>
<<goto "Beginning">>""", [k[6], k[7], k[8], "Tom Reed", "Ana"], ["road guard"])
    gm.bagian("StoryMenu", '[[Inventory|Bag]]', ["Inventory"])
    gm.bagian("Bag", "Empty.", ["Empty."])
    gm.js = "Setting.addToggle('dark', {label: 'Dark theme', onChange: f}); throw new Error('Broken save data');"
    gm.c.t("Dark theme"), gm.c.k("Broken save data")
    return gm.hasil(g, tujuan_utuh(gm))


@kasus("TWINE", "sisihan", "harlowe-inventori")
def _(g):
    gm = GameTwine("Harlowe", "2.1.0")
    k = kal("en", 52, 8)
    gm.bagian("Cave", f"""(set: $bag to (a: "Iron key", "torch"))(set: $hero to (dm: "name", "Lena", "desc", "{k[0]}"))
{{(if: $bag contains "Iron key")[{k[1]}]
(else:)[{k[2]}]}}
Name: (print: $hero's name). (print: $hero's desc)
=><=
##The deep cave
(link-repeat: 'Shout')[(set: $noise to it + 1)]
(link-reveal-goto: "Run away", "Outside")[(set: $fear to "very high")]
(dropdown: bind $x, "One", "Two")
(replace: "deep cave")[bright hall]
[[Outside<-Climb out]]
(if: $fear is "very high")[{k[3]}]""", [k[0], k[1], k[2], k[3], "Name: ", "deep cave", "Shout", "Run away", "bright hall", "Climb out"], ["Iron key", "very high"])
    gm.bagian("Outside", f"<!-- secret: nobody lives here -->\n{k[4]}\n(prompt: \"What is your name?\", \"Lena\")", [k[4], "What is your name?"], ["secret: nobody lives here"])
    gm.c.netral += ["One", "Two", "Lena"]
    return gm.hasil(g, tujuan_utuh(gm))


@kasus("TWINE", "sisihan", "snowman-jepang")
def _(g):
    gm = GameTwine("Snowman", "2.0.2")
    k = kal("ja", 44, 6)
    gm.bagian("はじまり", f"""<% s.mood = "夜の海"; %>
{k[0]}
<% if (s.mood == "夜の海") {{ %>
{k[1]}
<% }} %>
<p class="big">{k[2]}</p>
[[外へ出る|外]]
[[外]]""", [k[0], k[1], k[2], "外へ出る", "外"], ["夜の海"])
    gm.bagian("外", k[3], [k[3]])
    gm.js = f"window.setup = window.setup || {{}}; setup.names = {{hero: '春香'}}; setup.text = '{k[4]}';"
    gm.c.t(k[4]), gm.c.netral.append("春香")
    return gm.hasil(g, tujuan_utuh(gm))


@kasus("TWINE", "sisihan", "twine-terenkripsi")
def _(g):
    """Isi cerita disandikan pembuat game: dikenali, dijelaskan, tidak disentuh."""
    import base64
    from bangun_lain import random_bytes
    tulis(g, "index.html", '<html><body><tw-storydata name="Kota" startnode="1" format="SugarCube" format-version="2.36" hidden>' + base64.b64encode(random_bytes(9000)).decode() + "</tw-storydata></body></html>")
    return Catat().hasil(periksa_baca(tw_baca, tw_baca(g)), terkunci=["index.html"])
