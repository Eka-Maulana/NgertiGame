# Kasus simulasi Ren'Py. Skrip karangan sendiri; dikompilasi dan dijalankan Ren'Py asli (paket Ubuntu 8.1.3).
from bangun_lain import GameRenpy
from sim_kalimat import kal


def naskah(gm, bhs="en", a=0):
    k = [t.replace('"', "'") for t in kal(bhs, a, 10)]
    gm.file("script.rpy", f'''# Komentar pembuat game: jangan lupa ganti musik di sini nanti.
define m = Character(_("Mira"), color="#c8ffc8")
define n = Character("Old Fisher", image="fisher")
default coins = 5
default player_name = "Sam"
image bg harbor = Solid("#224466")

label start:
    scene bg harbor
    with dissolve
    "{k[0]}"
    m "{k[1]}"
    m "You have {{b}}[coins]{{/b}} coins, [player_name]."
    n "{k[2]}{{w=0.5}} {k[3]}"
    "{{i}}{k[4]}{{/i}}"
    menu:
        "{k[5]}"
        "Go to the pier":
            jump pier
        "Stay here" if coins > 2:
            "{k[6]}"
    return

label pier:
    m "{k[7]}"
    extend " And then it was quiet."
    $ coins += 1
    if player_name == "Sam Hill":
        n "{k[8]}"
    $ renpy.notify(_("Journal updated"))
    centered "{k[9]}"
    return
''', [k[0], k[1], "You have {b}[coins]{/b} coins, [player_name].", k[2] + "{w=0.5} " + k[3], "{i}" + k[4] + "{/i}", k[5], "Go to the pier", "Stay here", k[6], k[7],
      " And then it was quiet.", k[8], k[9], "Mira", "Old Fisher", "Journal updated"],
        ["Komentar pembuat game: jangan lupa ganti musik di sini nanti.", "Sam Hill", "#c8ffc8", "#224466"])
    gm.c.netral += ["Harbor of Lanterns", "Sam"]
    gm.kode.append("[_('Journal updated')]")
    return gm


LAYAR = '''
screen harbor_status():
    frame:
        vbox:
            text "Harbor status"
            text "Coins: [coins]"
            text _("The {b}lighthouse{/b} is on.")
            textbutton "Open the journal" action NullAction()
            textbutton _("Close") action Hide("harbor_status")
            if coins > 3:
                label "Rich enough"
            text "[player_name]'s boat":
                size 20
            add Solid("#445566")
'''
LAYAR_T = ["Harbor status", "Coins: [coins]", "The {b}lighthouse{/b} is on.", "Open the journal", "Close", "Rich enough", "[player_name]'s boat"]


@kasus("RENPY", "latih", "rpy-lepas")
def _(g):
    gm = naskah(GameRenpy())
    gm.file("screens.rpy", LAYAR, LAYAR_T, ["harbor_status", "#445566"])
    gm.layar = ["harbor_status"]
    return gm.hasil(g, "rpy")


@kasus("RENPY", "latih", "rpyc-saja")
def _(g):
    gm = naskah(GameRenpy(), "en", 4)
    gm.file("screens.rpy", LAYAR, LAYAR_T, ["harbor_status", "#445566"])
    gm.layar = ["harbor_status"]
    return gm.hasil(g, "rpyc")


@kasus("RENPY", "latih", "rpa3-jepang")
def _(g):
    return naskah(GameRenpy(), "ja").hasil(g, "rpa")


@kasus("RENPY", "latih", "rpa2")
def _(g):
    return naskah(GameRenpy(), "es").hasil(g, "rpa", "2.0")


DATA = '''
init python:
    quests = {
        "lantern": {"title": "The Missing Lantern", "desc": "Find the lantern that fell into the harbor.", "icon": "gui/lantern.png", "state": "not started"},
        "bread": {"title": "Bread for the Crew", "desc": "Bring ten loaves to the ship before noon.", "icon": "gui/bread.png", "state": "not started"},
    }
    tips = ["You can sleep at the inn for free.", "The baker knows every rumor in town.", "Fishing is easier at dawn."]

    def add_log(text):
        store.log_lines.append(text)

    def debug_print(x):
        print("Entering the debug printer with " + x)
        if x == "bad state here":
            raise Exception("The debug printer got a bad state")

default log_lines = []
default weather_text = "It is raining today."

screen quest_list():
    vbox:
        for q in quests.values():
            text q["title"]
            text q["desc"] size 14
        for t in tips:
            text t
        text weather_text
        for l in log_lines:
            text l

label later:
    $ add_log("You talked to the baker.")
    $ add_log("The ship left without you.")
    $ weather_text = "The sky is clear again."
    $ mood = "calm sea"
    jump start
'''
DATA_T = ["The Missing Lantern", "Find the lantern that fell into the harbor.", "Bread for the Crew", "Bring ten loaves to the ship before noon.", "You can sleep at the inn for free.",
          "The baker knows every rumor in town.", "Fishing is easier at dawn.", "It is raining today.", "You talked to the baker.", "The ship left without you.", "The sky is clear again."]
DATA_S = ["gui/lantern.png", "Entering the debug printer with ", "bad state here", "The debug printer got a bad state", "lantern", "calm sea"]


@kasus("RENPY", "latih", "data-python-rpy")
def _(g):
    gm = naskah(GameRenpy())
    gm.file("data.rpy", DATA, DATA_T, DATA_S)
    gm.c.netral.append("not started")
    gm.layar = ["quest_list"]
    gm.kode += ["['You talked to the baker.', 'The ship left without you.', 'The sky is clear again.']"]
    return gm.hasil(g, "rpy")


@kasus("RENPY", "latih", "data-python-rpyc")
def _(g):
    gm = naskah(GameRenpy())
    gm.file("data.rpy", DATA, DATA_T, DATA_S)
    gm.c.netral.append("not started")
    gm.layar = ["quest_list"]
    gm.kode += ["['You talked to the baker.', 'The ship left without you.', 'The sky is clear again.']"]
    return gm.hasil(g, "rpa")


@kasus("RENPY", "latih", "terjemahan-bawaan")
def _(g):
    """Game yang sudah punya terjemahan resmi bahasa lain: hanya bahasa sumber yang diambil."""
    gm = naskah(GameRenpy())
    gm.file("tl/spanish/script.rpy", "translate spanish strings:\n    old \"Go to the pier\"\n    new \"Ir al muelle\"\n    old \"Stay here\"\n    new \"Quedarse aqui\"\n", [], ["Ir al muelle", "Quedarse aqui"])
    return gm.hasil(g, "rpyc")


@kasus("RENPY", "latih", "monolog-tiga-kutip")
def _(g):
    gm = GameRenpy()
    gm.c.netral.append("Harbor of Lanterns")
    k = kal("en", 0, 6)
    gm.file("script.rpy", f'define m = Character("Mira")\nlabel start:\n    """\n    {k[0]}\n\n    {k[1]}\n    {k[2]}\n    """\n    m """\n    {k[3]}\n\n    {k[4]}\n    """\n    show text "{k[5]}"\n    return\n',
            [k[0], k[1] + " " + k[2], k[3], k[4], k[5], "Mira"])
    gm.kode.append(repr([k[5]]))
    return gm.hasil(g, "rpy")


# ---------------------------------------------------------------- sisihan
@kasus("RENPY", "sisihan", "layar-python-campur")
def _(g):
    gm = GameRenpy()
    gm.c.netral += ["Harbor of Lanterns"]
    k = kal("en", 8, 6)
    gm.file("script.rpy", f'''default affection = {{"mira": 2}}
default inventory = ["Old Rope", "Glass Bottle"]
define narrator_soft = Character(None, what_italic=True)
define mira = Character("Mira", what_prefix='"', what_suffix='"')
define gate_open = "gate open"

label start:
    narrator_soft "{k[0]}"
    mira "{k[1]}" (what_color="#fff")
    "Captain Vale" "{k[2]}"
    mira @ happy "{k[3]}"
    $ renpy.say(mira, "{k[4]}")
    $ renpy.input("What is your name?", length=12)
    $ reply = renpy.display_menu([("Ask about the ship", "ship"), ("Ask about the storm", "storm")])
    if reply == "ship":
        mira "It leaves at noon.{{p}}Do not be late."
    menu harbor_choice:
        "What now?"

        "Leave [affection[mira]] coins on the table":
            pass
    return
''', [k[0], k[1], k[2], k[3], k[4], "What is your name?", "Ask about the ship", "Ask about the storm", "It leaves at noon.{p}Do not be late.", "What now?",
      "Leave [affection[mira]] coins on the table", "Mira", "Captain Vale"], ["ship", "storm", "gate open"])
    gm.file("ui.rpy", '''
screen bag(items=[], title="Your bag"):
    tag menu
    vbox:
        label _("Bag")
        text title
        for i in inventory:
            textbutton i action Notify("You looked at it closely.")
        text ("Room left" if len(inventory) < 3 else "The bag is full") size 20
        text "Weight: {} kg".format(len(inventory))
        textbutton "Use":
            action Return("use_item")
        text "{size=-4}Tap an item to inspect it{/size}" xalign 0.5
        text "{:.0%}".format(0.5)

style bag_text is text:
    font "DejaVuSans.ttf"
''', ["Your bag", "Bag", "Room left", "The bag is full", "Use", "{size=-4}Tap an item to inspect it{/size}", "You looked at it closely.", "Old Rope", "Glass Bottle"],
            ["use_item", "DejaVuSans.ttf", "inventory"])
    gm.c.netral += ["Weight: {} kg"]
    gm.layar = ["bag"]
    gm.kode += [repr([k[4], "What is your name?", "Ask about the ship", "Ask about the storm", "You looked at it closely.", "The bag is full"])]
    return gm.hasil(g, "rpa")


@kasus("RENPY", "sisihan", "kelas-python")
def _(g):
    gm = naskah(GameRenpy(), "en", 9)
    gm.file("world/items.rpy", '''
init -5 python:
    class Item(object):
        """An item the player can carry. This docstring is for developers."""
        def __init__(self, name, description, price=0, icon=None):
            self.name, self.description, self.price, self.icon = name, description, price, icon

        def __repr__(self):
            return "Item object with name " + self.name

    ITEMS = [
        Item("Lantern", "Keeps the dark away for one night.", 20, "images/items/lantern.webp"),
        Item("Harbor Map", "Shows every pier in the bay.", 35, icon="images/items/map.webp"),
        Item("Dry Biscuit", "Hard, but better than nothing.", 2),
    ]

    HELP = {
        "move": """Tap the edge of the screen to walk.""",
        "save": """You can save the game at any inn.""",
    }

    renpy.log("Items module has been loaded")

screen shop():
    vbox:
        for it in ITEMS:
            text it.name
            text it.description
        for h in sorted(HELP):
            text HELP[h]
''', ["Lantern", "Harbor Map", "Dry Biscuit", "Keeps the dark away for one night.", "Shows every pier in the bay.", "Hard, but better than nothing.",
      "Tap the edge of the screen to walk.", "You can save the game at any inn."],
            ["images/items/lantern.webp", "Items module has been loaded", "An item the player can carry. This docstring is for developers.", "Item object with name "])
    gm.layar = ["shop"]
    return gm.hasil(g, "rpyc")


@kasus("RENPY", "sisihan", "skrip-terkunci")
def _(g):
    """Satu .rpyc diacak pembuat game: dikenali, dilewati, yang lain tetap diambil."""
    import random
    gm = naskah(GameRenpy(), "en", 2)

    def sesudah(d):
        import os
        open(os.path.join(d, "bab2.rpyc"), "wb").write(b"RENPY RPC2" + random.Random(3).randbytes(9000))
    gm.sesudah = sesudah
    asli = gm.jalankan

    def jalan(g2, peta, cek=True):
        import os
        import shutil
        import tempfile
        t = tempfile.mkdtemp()
        g3 = shutil.copytree(g2, os.path.join(t, "g"))
        p = os.path.join(g3, "game", "bab2.rpyc")
        if os.path.exists(p):
            os.remove(p)
        try:
            return asli(g3 if cek else g2, peta, cek)
        finally:
            shutil.rmtree(t)
    gm.jalankan = jalan
    return gm.hasil(g, "rpyc", terkunci=["game/bab2.rpyc"])


@kasus("RENPY", "sisihan", "bahasa-sumber-jepang")
def _(g):
    gm = GameRenpy()
    gm.c.netral += ["Harbor of Lanterns"]
    gm.file("script.rpy", '''define h = Character("春香", color="#ffcccc")
default 天気 = "雨"
label start:
    "駅前は静かだった。"
    h "「[天気]が降りそうですね」"
    show text "三日後" at truecenter
    menu:
        "傘を買う":
            h "ありがとうございます！{w}助かりました。"
        "走って帰る":
            pass
    $ renpy.notify("好感度が上がった")
    return
''', ["駅前は静かだった。", "「[天気]が降りそうですね」", "三日後", "傘を買う", "ありがとうございます！{w}助かりました。", "走って帰る", "好感度が上がった", "春香"], ["#ffcccc"])
    gm.c.netral += ["雨"]
    gm.kode.append("['三日後', '好感度が上がった']")
    return gm.hasil(g, "rpa", "3.2")
