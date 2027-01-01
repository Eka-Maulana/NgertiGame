# Kasus simulasi RPG Maker XP / VX / VX Ace. Data ditulis Marshal Ruby asli; kalimat karangan sendiri.
from bangun_lain import GameRGSS, cmd, periksa_baca, rapat, rgss_baca  # noqa: F401
from sim_kalimat import kal

VOCAB = '''#==============================================================================
# ** Vocab
#------------------------------------------------------------------------------
#  This module defines terms and messages. It is not shown to the player.
#==============================================================================
module Vocab
  # Shop Screen
  ShopBuy         = "Buy"
  ShopSell        = "Sell"
  Possession      = "Owned"
  # Battle Messages
  Emerge          = "%s emerged!"
  Preemptive      = "%s got the upper hand!"
  ObtainGold      = "%s\\\\G found!"
  PartyName       = "%s's Party"
  DefenseFailure  = "%s took no damage!"
  def self.basic(basic_id)
    $data_system.terms.basic[basic_id]
  end
  def self.level;       basic(0);     end   # Level
end
'''
MAIN = "rgss_main { SceneManager.run }\n"


def isi(gm, bhs="en", a=0):
    s = gm.sistem
    s.update(gameTitle="Harbor of Lanterns", currencyUnit="Coins", elements=["", "Physical", "Fire"], skillTypes=["", "Magic"], weaponTypes=["", "Oar"], armorTypes=["", "Coat"],
             equipTypes=["Weapon", "Head"])
    s["terms"] = {"basic": ["Level", "Lv"], "params": ["Max HP", "Attack"], "commands": ["Fight", "Escape", "", "Guard"], "messages": {}}
    k = kal(bhs, a, 8)
    gm.acara(gm.dialog("\\\\c[6]" .replace("\\\\", "\\") + k[0], k[1]), gm.dialog(k[2]), gm.pilihan("Yes, let's go", "Not today"), cmd(250, {"name": "Door1", "volume": 90, "pitch": 100}), nama="Baker NPC")
    gm.acara(gm.dialog(k[3], k[4], k[5]), *([gm.gulir(k[6], k[7])] if gm.var == "VXAce" else []), nama="Fisher", peta=1)
    gm.item("Items", "Sea Biscuit", description="Restores a little health.")
    gm.item("Skills", "Tide Call", description="Hits all enemies with water.", **({"message1": " calls the tide!"} if gm.var != "XP" else {}))
    gm.item("Enemies", "Marsh Crab")
    gm.item("Actors", "Mira", **({"nickname": "Lantern Keeper"} if gm.var == "VXAce" else {}))
    gm.c.k("Baker NPC", "Fisher", "Door1")
    return gm


def kecil(gm, a=0):
    gm.sistem["gameTitle"] = "Harbor of Lanterns" if gm.var != "XP" else ""
    gm.acara(gm.dialog(kal("en", a)), gm.pilihan("Yes, let's go", "Not today"), nama="Baker NPC")
    gm.item("Items", "Sea Biscuit", description="Restores a little health.")
    gm.c.k("Baker NPC")
    return gm


def vocab(gm):
    gm.skrip = [("▼ Modules", ""), ("Vocab", VOCAB), ("Main", MAIN)]
    gm.c.t("Buy", "Sell", "Owned", "%s emerged!", "%s got the upper hand!", "%s\\G found!", "%s's Party", "%s took no damage!")
    gm.c.k("▼ Modules", "This module defines terms and messages. It is not shown to the player.")
    return gm


@kasus("RGSS", "latih", "ace-lengkap")
def _(g):
    return vocab(isi(GameRGSS())).hasil(g)


@kasus("RGSS", "latih", "vx-lengkap")
def _(g):
    gm = isi(GameRGSS("VX", "polos"))
    gm.kata = {"level": "Level", "hp": "HP", "attack": "Attack", "new_game": "New Game", "to_title": "Return to Title"}
    return vocab(gm).hasil(g)


@kasus("RGSS", "latih", "xp-lengkap")
def _(g):
    gm = isi(GameRGSS("XP", "polos"))
    gm.kata = {"gold": "Coins", "hp": "HP", "attack": "Attack", "item": "Item", "equip": "Equip"}
    return gm.hasil(g)


@kasus("RGSS", "latih", "xp-jepang")
def _(g):
    gm = GameRGSS("XP", "polos")
    gm.acara(gm.dialog(*kal("ja", 0, 3)), gm.dialog(kal("ja", 5)), gm.pilihan("はい", "いいえ"), nama="パン屋")
    gm.kata = {"gold": "ゴールド", "hp": "体力"}
    gm.c.k("パン屋")
    return gm.hasil(g)


@kasus("RGSS", "latih", "ace-skrip-menu")
def _(g):
    gm = kecil(GameRGSS())
    c = gm.c
    gm.skrip = [("Menu Logbook", '''# Logbook menu by the harbor team. Notes for developers only here.
class Window_MenuCommand < Window_Command
  alias kota_make make_command_list
  def make_command_list
    kota_make
    add_command("Ship's Log", :ship_log, true)
    add_command('Crew list', :crew)
  end
end
class Window_Log < Window_Base
  def refresh
    contents.clear
    draw_text(0, 0, 240, line_height, "Days at sea", 1)
    draw_text_ex(4, 40, "\\\\\\\\C[2]Nothing is written yet.")
    @help_window.set_text("Read what happened so far.")
    bitmap = Cache.picture("Log Page Background")
    contents.font.name = "Times New Roman"
    RPG::SE.new("Page Turn", 80, 100).play
    raise "Log window was not created" if @bad
    puts "log window refreshed again"
    if $game_actors[1].name == "Mira Vale"
      self.windowskin = Cache.system("Window Dark")
    end
    @mode = "night mode"
  end
end
'''.replace("\\\\\\\\", "\\\\")), ("Main", MAIN)]
    c.t("Ship's Log", "Crew list", "Days at sea", "Read what happened so far.", "\\C[2]Nothing is written yet.")
    c.k("Log Page Background", "Times New Roman", "Page Turn", "Log window was not created", "log window refreshed again", "Mira Vale", "Window Dark", "night mode", "Menu Logbook")
    return gm.hasil(g)


@kasus("RGSS", "latih", "ace-skrip-event")
def _(g):
    gm = kecil(GameRGSS())
    c = gm.c
    gm.acara(cmd(355, "$game_message.add(\"" + c.t(kal("en", 7)) + "\")"), cmd(655, "$game_switches[3] = true"),
             cmd(355, "$game_variables[5] = \"" + c.t("a rainy afternoon") + "\""), cmd(355, "$game_map.screen.pictures[1].show(\"Banner Night\", 0, 0, 0, 100, 100, 255, 0)"),
             cmd(111, 12, "$game_variables[6] == \"left side\""), cmd(412), gm.dialog("It was \\V[5] when we met."),
             cmd(108, "Move the baker after the festival, do not forget."), cmd(408, "TODO: check the switch"), nama="Clock")
    c.k("Banner Night", "left side", "TODO: check the switch", "Move the baker after the festival, do not forget.")
    return gm.hasil(g)


@kasus("RGSS", "latih", "ace-notetag")
def _(g):
    gm = kecil(GameRGSS())
    c = gm.c
    gm.item("Items", "Storm Glass", description="Shows tomorrow's weather.", note="<help text>\n" + c.t("The glass turns cloudy\nwhen a storm is near.") + "\n</help text>\n<category: KeyThings>")
    gm.item("Items", "Rope", description="Ten meters long.", note="<help text>\n" + c.t("Every sailor owns one of these.") + "\n</help text>\n<category: Tools>\n<rarity: 3>")
    c.k("KeyThings", "Tools")
    return gm.hasil(g)


@kasus("RGSS", "latih", "ace-nama-dirujuk")
def _(g):
    gm = kecil(GameRGSS())
    gm.item("Items", "Iron Ore", description="Heavy and dull.")
    gm.item("Items", "Iron Ingot", description="Ready for the forge.", note="<recipe>\nIron Ore: 3\nSea Biscuit: 1\n</recipe>")
    gm.acara(cmd(111, 12, "$game_party.items.any? { |i| i.name == \"Iron Ore\" }"), gm.dialog("You brought it, thank you!"), cmd(412),
             cmd(355, "it = $data_items.find { |i| i && i.name == 'Iron Ingot' }"), cmd(655, "$game_party.gain_item(it, 1)"), nama="Smith")
    h = gm.hasil(g, pr={"ikut": lambda lt, a, b: "Iron" in a or "Sea Biscuit" in a})
    p0 = h["periksa"]

    def periksa(d, peta, tl):
        r = p0(d, peta, tl)
        b = rgss_baca(d)
        nm = {b[f"Items.rvdata2/{i}/@name"] for i in (1, 2, 3)}
        import re as _re
        for lt, t in b.items():
            if "<recipe>" in t:
                r["rusak"] += [f"rujukan putus di note: {x}" for x in t.split("\n")[1:-1] if x.rsplit(":", 1)[0] not in nm]
            for m in _re.finditer(r"\.name == (['\"])(.*?)\1", t):
                if m.group(2) not in nm:
                    r["rusak"].append(f"rujukan putus di skrip: {m.group(2)}")
        return r
    return dict(h, periksa=periksa)


@kasus("RGSS", "latih", "ace-terkunci")
def _(g):
    import random
    gm = kecil(GameRGSS())
    gm.berkas["Data/Map009.rvdata2"] = random.Random(5).randbytes(4000)
    h = None
    import bangun_lain as bl
    asli = bl.rgss_baca

    def baca(d):
        import os as _o
        p = _o.path.join(d, "Data", "Map009.rvdata2")
        x = open(p, "rb").read() if _o.path.exists(p) else b""
        if x:
            _o.remove(p)
        try:
            return dict(asli(d), kunci=repr(x))
        finally:
            if x:
                open(p, "wb").write(x)
    bl.rgss_baca = baca
    try:
        h = GameRGSS.hasil.__globals__["rgss_baca"] and gm.hasil(g, terkunci=["Data/Map009.rvdata2"])
    finally:
        bl.rgss_baca = asli
    return h


@kasus("RGSS", "sisihan", "vx-skrip-jepang")
def _(g):
    gm = GameRGSS("VX", "polos")
    c = gm.c
    gm.sistem["gameTitle"] = "灯台の町"
    gm.acara(gm.dialog("今日は風が強いですね。"), nama="漁師")
    gm.skrip = [("Vocab", 'module Vocab\n  # 戦闘の行動\n  Attack = "攻撃"\n  EscapeStart = "%sは逃げ出した！"\n  ObtainItem = "%sを手に入れた！"\nend\n'),
                ("航海日誌", '''class Scene_Log < Scene_Base
  #画像ファイルの場所
  FILE = "夜の港"
  def start
    @help_window.set_text("これまでの出来事を読み返します。")
    @cmd = Window_Command.new(160, ["航海日誌", "乗組員", "戻る"])
    self.contents.draw_text(0, 0, 200, WLH, "まだ何も書かれていない。")
    Sound.play("鐘の音") if $game_party.name == "灯台組"
  end
end
'''), ("Main", MAIN)]
    c.t("攻撃", "%sは逃げ出した！", "%sを手に入れた！", "これまでの出来事を読み返します。", "まだ何も書かれていない。", "航海日誌", "乗組員", "戻る")
    c.k("夜の港", "鐘の音", "灯台組", "戦闘の行動", "漁師")
    return gm.hasil(g)


@kasus("RGSS", "sisihan", "ace-tabel-skrip")
def _(g):
    """Teks di tabel konstanta skrip (buku misi, toko)."""
    gm = kecil(GameRGSS())
    c = gm.c
    gm.skrip = [("Quest Data", '''module QuestData
  QUESTS = {
    :lantern => { :name => "The Missing Lantern", :desc => "Find the lantern that fell into the harbor.", :icon => 87, :switch => "S1", :pic => "quest lantern" },
    :bread => { :name => "Bread for the Crew", :desc => "Bring ten loaves to the ship before noon.", :icon => 90, :switch => "S2", :pic => "quest bread" },
  }
  EMPTY_TEXT = "You have no quests right now."
  FONT = ["Verdana", "Arial"]
  SOUND = "Audio/SE/Chime2"
end
'''), ("Main", MAIN)]
    c.t("The Missing Lantern", "Find the lantern that fell into the harbor.", "Bread for the Crew", "Bring ten loaves to the ship before noon.", "You have no quests right now.")
    c.k("quest lantern", "quest bread", "Verdana", "Arial", "Audio/SE/Chime2", "S1")
    return gm.hasil(g)


@kasus("RGSS", "sisihan", "xp-skrip")
def _(g):
    gm = kecil(GameRGSS("XP", "polos"))
    c = gm.c
    gm.skrip = [("Window_Gold", '''class Window_Harbor < Window_Base
  def refresh
    self.contents.clear
    cx = contents.text_size("Days at sea").width
    self.contents.draw_text(4, 0, 120, 32, "Days at sea", 2)
    self.contents.draw_text(4, 32, 120, 32, "Coins: #{$game_party.gold}")
    case @kind
    when "storm warning"
      $game_temp.message_text = "A storm is coming. Tie the boats!"
    end
    self.windowskin = RPG::Cache.windowskin("Blue Harbor")
  end
end
class Scene_Title
  def main
    s1 = "New Game"
    s2 = "Continue"
    @command_window = Window_Command.new(192, [s1, s2, "Shutdown"])
    print "This file could not be found."
  end
end
'''), ("Main", "begin\n  $scene = Scene_Title.new\nend\n")]
    c.t("Days at sea", "Coins: #{$game_party.gold}", "A storm is coming. Tie the boats!", "Shutdown")
    c.k("storm warning", "Blue Harbor")
    c.netral += ["New Game", "Continue", "This file could not be found."]
    return gm.hasil(g)


@kasus("RGSS", "sisihan", "ace-berkas-luar")
def _(g):
    """Dialog di file teks luar yang dibaca skrip (gaya message dari file)."""
    gm = kecil(GameRGSS())
    c = gm.c
    b = [kal("en", i) for i in range(6, 12)]
    gm.berkas["Data/Text/act1.txt"] = "\r\n".join(f"<<line_{i}>>\r\n" + c.t(t) for i, t in enumerate(b)) + "\r\n"
    gm.skrip = [("Text Loader", 'class Game_Interpreter\n  def message(id)\n    File.open("Data/Text/act1.txt", "r:UTF-8") { |f| f.read }\n  end\nend\n'), ("Main", MAIN)]
    gm.acara(cmd(355, "message(:line_0)"), cmd(355, "message(:line_1)"), nama="Loader")
    return gm.hasil(g)
