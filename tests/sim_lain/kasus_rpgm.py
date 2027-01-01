# Kasus simulasi RPG Maker MV/MZ (dijalankan sim_ekstraksi.py). Kalimat karangan sendiri; susunan plugin meniru kebiasaan umum plugin.
import json as _j
from bangun_lain import GameMV, buka_kemas, cmd, kemas_asar, kemas_nw, mv_baca, periksa_baca, rapat, tulis  # noqa: F401
from sim_kalimat import kal

SISTEM_EN = dict(gameTitle="Harbor of Lanterns", currencyUnit="Coins", elements=["", "Physical", "Fire", "Ice"], skillTypes=["", "Magic", "Craft"],
                 weaponTypes=["", "Oar", "Hook"], armorTypes=["", "Coat"], equipTypes=["", "Weapon", "Head"])
TERMS_EN = {"basic": ["Level", "Lv", "HP", "HP"], "commands": ["Fight", "Escape", None, "Guard", "Item"], "params": ["Max HP", "Attack", "Defense"],
            "messages": {"actionFailure": "There was no effect on %1!", "alwaysDash": "Always Dash", "victory": "%1 was victorious!",
                         "obtainItem": "%1 found!", "emerge": "%1 emerged!"}}


def isi_umum(gm, bhs="en", a=0):
    """Isi yang ada di hampir semua game: sistem, database, beberapa acara."""
    gm.sistem.update(SISTEM_EN)
    gm.sistem["terms"] = _j.loads(_j.dumps(TERMS_EN))
    k = kal(bhs, a, 12)
    gm.acara(gm.dialog("\\n<Mira>" + k[0], k[1]), gm.dialog("\\c[6]" + k[2] + "\\c[0]", k[3][:40]), gm.pilihan("Yes, let's go", "Not today"),
             cmd(230, 60), cmd(250, {"name": "Door1", "volume": 90}), cmd(121, 1, 1, 0), nama="Baker NPC")
    gm.acara(gm.dialog(k[4], nama="Old Fisher"), gm.gulir(k[5], k[6], ""), cmd(320, 1, "Mira Vale"), nama="Fisher", peta=1)
    gm.c.t("Mira Vale")
    gm.item("Items", "Sea Biscuit", description="Restores a little health.\nTastes like salt.")
    gm.item("Weapons", "Copper Hook", description="A hook with a worn handle.")
    gm.item("Skills", "Tide Call", description="Hits all enemies with water.", message1=" calls the tide!", message2="")
    gm.item("States", "Soaked", message1=" is dripping wet!", message2="", message3=" is still wet.", message4=" is dry again.")
    gm.item("Enemies", "Marsh Crab")
    gm.item("Actors", "Mira", nickname="Lantern Keeper", profile="A quiet keeper who knows every pier.")
    gm.c.k("Baker NPC", "Fisher", "Door1")
    return gm


def isi_kecil(gm, a=0):
    gm.sistem["gameTitle"] = "Harbor of Lanterns"
    gm.acara(gm.dialog(kal("en", a)), gm.pilihan("Yes, let's go", "Not today"), nama="Baker NPC")
    gm.item("Items", "Sea Biscuit", description="Restores a little health.")
    gm.c.k("Baker NPC")
    return gm


@kasus("RPGM", "latih", "mv-lengkap")
def _(g):
    return isi_umum(GameMV()).hasil(g)


@kasus("RPGM", "latih", "mz-lengkap-www")
def _(g):
    return isi_umum(GameMV(mz=True, akar="www/")).hasil(g)


@kasus("RPGM", "latih", "mv-jepang-nw")
def _(g):
    return isi_umum(GameMV(), "ja").hasil(g, kemas_nw())


@kasus("RPGM", "latih", "mz-asar")
def _(g):
    return isi_umum(GameMV(mz=True), "en", 3).hasil(g, kemas_asar())


@kasus("RPGM", "latih", "mz-argumen-plugin")
def _(g):
    gm = isi_kecil(GameMV(mz=True))
    c = gm.c
    c.k("QuestBook", "addQuest", "quest_lantern", "left", "BannerText", "show", "Window_Base", "true", "#ffcc00", "img/pictures/Banner.png", "questId")
    gm.acara(cmd(357, "QuestBook", "addQuest", "Add Quest", {"questId": "quest_lantern", "title": c.t("The Missing Lantern"),
                                                             "summary": c.t("Find the lantern that fell into the harbor."), "align": "left"}),
             cmd(657, "Quest Title = The Missing Lantern"),
             cmd(357, "BannerText", "show", "Show Banner", {"text": c.t("Three days later..."), "color": "#ffcc00", "wait": "true", "file": "img/pictures/Banner.png"}),
             cmd(357, "BannerText", "show", "Show Banner", {"text": c.t("The harbor wakes before dawn."), "color": "#ffcc00", "wait": "true", "file": ""}),
             cmd(357, "QuestBook", "addQuest", "Add Quest", {"questId": "quest_bread", "title": c.t("Bread for the Crew"), "summary": c.t("Bring ten loaves to the ship before noon."),
                                                             "align": "left", "steps": _j.dumps([_j.dumps({"id": "s1", "label": c.t("Talk to the baker")}), _j.dumps({"id": "s2", "label": c.t("Carry the bread")})])}))
    c.k("quest_bread", "s1", "s2")
    c.netral.append("Quest Title = The Missing Lantern")
    return gm.hasil(g)


@kasus("RPGM", "latih", "mv-parameter-plugin")
def _(g):
    gm = isi_kecil(GameMV())
    c = gm.c
    gm.plugin = [
        ("MenuPlus", True, "Extends the main menu.", {"---Text---": "", "Playtime Text": c.t("Time played"), "Location Text": c.t("Location"), "Font Face": c.k("GameFont"), "Font Size": "28",
                                                      "Show Gold": "true", "Window Skin": c.k("Window_Dark"), "Help Text": c.t("Choose a command from the list."),
                                                      "Width Formula": c.k("Graphics.boxWidth - 240"), "Commands": _j.dumps([
                                                          _j.dumps({"Name": c.t("Journal"), "Symbol": c.k("journal"), "Icon": "87", "Enable Code": c.k("return $gameSwitches.value(12);")}),
                                                          _j.dumps({"Name": c.t("Crew List"), "Symbol": c.k("crewList"), "Icon": "88", "Enable Code": "return true;"})])}),
        ("TitleExtra", True, "Title command options.", {"Credits Label": c.t("About This Game"), "Credits Scene": c.k("Scene_CreditsRoll"), "Background": c.k("Title_Night"),
                                                        "Version Text": c.t("Version 1.2 (demo)"), "Easing": c.k("easeInOutQuad")}),
        ("BattlePopup", True, "Popup words in battle.", {"Miss Word": c.t("Missed!"), "Critical Word": c.t("Critical hit!"), "Color": c.k("rgba(255, 0, 0, 0.8)"), "Mode": c.k("float up")}),
        ("OldThing", False, "", {"Text": "This plugin is turned off."})]
    c.k("MenuPlus", "This plugin is turned off.", "Extends the main menu.", "Title command options.")
    return gm.hasil(g)


@kasus("RPGM", "latih", "mv-skrip-event")
def _(g):
    gm = isi_kecil(GameMV())
    c = gm.c
    a, b, d = kal("en", 7, 3)
    gm.acara(cmd(355, "$gameMessage.setFaceImage('Actor1', 2);"), cmd(655, "$gameMessage.add(\"" + c.t(a) + "\");"), cmd(655, "$gameSwitches.setValue(3, true);"),
             cmd(355, "$gameVariables.setValue(5, \"" + c.t("The gate is open now.") + "\");"),
             cmd(355, "$gameMessage.add('" + c.t(b) + "');"), cmd(655, "$gameScreen.showPicture(1, 'Banner_Night', 0, 0, 0, 100, 100, 255, 0);"),
             cmd(355, "AudioManager.playSe({name: 'Bell Toll', volume: 90, pitch: 100, pan: 0});"),
             cmd(355, "console.log('Baker event finished without errors');"),
             cmd(122, 7, 7, 0, 4, "\"" + c.t("a rainy afternoon") + "\""), cmd(122, 8, 8, 0, 4, "$gameParty.steps() + 5"),
             cmd(108, "Move the baker after the festival, do not forget the shadow."), cmd(408, "TODO: check the switch"),
             gm.dialog("It was \\V[7]. " + d), nama="Clock")
    c.k("Actor1", "Banner_Night", "Bell Toll", "Baker event finished without errors", "$gameParty.steps() + 5", "TODO: check the switch",
        "Move the baker after the festival, do not forget the shadow.", "$gameSwitches.setValue(3, true);")
    return gm.hasil(g)


@kasus("RPGM", "latih", "mv-notetag")
def _(g):
    gm = isi_kecil(GameMV())
    c = gm.c
    gm.item("Items", "Storm Glass", description="Shows tomorrow's weather.", note="<Info Text>\n" + c.t("The glass turns cloudy\nwhen a storm is near.") + "\n</Info Text>\n<Category: KeyThings>\n<rarity:3>")
    gm.item("Items", "Rope", description="Ten meters long.", note="<Info Text>\n" + c.t("Every sailor owns one of these.") + "\n</Info Text>\n<Category: Tools>\n<On Use Eval>\n$gameSwitches.setValue(9, true);\n</On Use Eval>")
    gm.item("Armors", "Oilskin Coat", description="Keeps the rain out.", note="<Flavor: " + c.t("It still smells of the sea.") + ">\n<Set Bonus: SailorSet>")
    gm.item("Armors", "Wool Cap", description="Warm and simple.", note="<Flavor: " + c.t("Knitted by someone's grandmother.") + ">\n<Set Bonus: SailorSet>\n<Param Formula: a.atk * 2 + 10>")
    c.k("KeyThings", "Tools", "SailorSet", "a.atk * 2 + 10", "$gameSwitches.setValue(9, true);")
    gm.acara(cmd(0), nama="Sign", catatan="<Label: " + c.t("Baker's shop") + ">\n<Label Range: 5>")
    gm.acara(cmd(0), nama="Sign2", catatan="<Label: " + c.t("Harbor office") + ">\n<Label Range: 4>")
    return gm.hasil(g)


@kasus("RPGM", "latih", "mv-data-tambahan")
def _(g):
    gm = isi_kecil(GameMV())
    c = gm.c
    gm.berkas["data/Quests.json"] = _j.dumps([None] + [{"id": f"quest_{i}", "title": c.t(f"{x} Errand"), "text": c.t(kal("en", 12 + i)), "icon": 80 + i, "type": "main_story", "next": f"quest_{i + 1}"}
                                                       for i, x in enumerate(("Baker's", "Fisher's", "Captain's"))])
    gm.berkas["data/Recipes.csv"] = "id,name,description,time\nr1," + c.t("Fish Stew") + ",\"" + c.t("Warm, thick, and filling.") + "\",30\nr2," + c.t("Harbor Bread") + "," + c.t("The crust cracks nicely.") + ",45\n"
    c.k("quest_0", "quest_1", "quest_2", "main_story", "r1", "r2")
    return gm.hasil(g)


@kasus("RPGM", "latih", "mv-teks-di-plugin-js")
def _(g):
    gm = isi_kecil(GameMV())
    c = gm.c
    gm.plugin = [("KotaMenu", True, "", {})]
    gm.berkas["js/plugins/KotaMenu.js"] = """/*:
 * @plugindesc Custom menu for this game. Not shown to the player.
 * @param Speed
 */
(function() {
    'use strict';
    var params = PluginManager.parameters('KotaMenu');
    Window_MenuCommand.prototype.addOriginalCommands = function() {
        this.addCommand("Ship's Log", 'shipLog', true);
        this.addCommand('Talk to crew', 'crewTalk');
    };
    Scene_Menu.prototype.commandLog = function() {
        this._helpWindow.setText("Read what happened so far.");
        this._helpWindow.drawText("Nothing is written yet.", 0, 0, 200, 'center');
        console.warn('KotaMenu failed to load the log data');
        if (this._mode === 'night mode') { throw new Error('Unknown menu mode given'); }
        ImageManager.loadPicture('Log Page Background');
    };
})();
"""
    c.t("Ship's Log", "Talk to crew", "Read what happened so far.", "Nothing is written yet.")
    c.k("shipLog", "crewTalk", "KotaMenu failed to load the log data", "Unknown menu mode given", "Log Page Background", "center", "night mode",
        "Custom menu for this game. Not shown to the player.")
    return gm.hasil(g)


@kasus("RPGM", "latih", "mv-perintah-plugin")
def _(g):
    gm = isi_kecil(GameMV())
    c = gm.c
    x = [kal("en", i) for i in (13, 14, 15)]
    gm.acara(*[cmd(356, "ShowNotice " + c.t(t)) for t in x], cmd(356, "OpenShopWindow 3 sell"), cmd(356, "SetWeather storm 40 slow"), cmd(356, "GainQuest quest_bread"),
             nama="Notices")
    c.k("OpenShopWindow 3 sell", "SetWeather storm 40 slow", "GainQuest quest_bread")
    c.netral += ["ShowNotice " + t for t in x]
    return gm.hasil(g)


@kasus("RPGM", "latih", "mv-nama-dirujuk")
def _(g):
    gm = isi_kecil(GameMV())
    c = gm.c
    gm.item("Items", "Iron Ore", description="Heavy and dull.")
    gm.item("Items", "Iron Ingot", description="Ready for the forge.", note="<Synthesis>\nIron Ore: 3\nSea Biscuit: 1\n</Synthesis>")
    gm.acara(cmd(111, 12, "$gameParty.items().some(function(i) { return i.name === 'Iron Ore'; })"), gm.dialog("You brought \\I[97]Iron Ore, thank you!"), cmd(412),
             cmd(355, "$gameParty.gainItem($dataItems.find(i => i && i.name === \"Iron Ingot\"), 1);"), nama="Smith")
    s = g

    def ikut(lt, a, b):                                   # nama yang dipakai mencari barang harus ikut nama barunya
        return "Iron" in a or "Sea Biscuit" in a
    h = gm.hasil(g, pr={"ikut": ikut})
    p0 = h["periksa"]

    def periksa(g, peta, tl):
        r = p0(g, peta, tl)
        b = mv_baca(g)
        nm = {b["data/Items.json/2/name"], b["data/Items.json/3/name"], b["data/Items.json/1/name"]}
        for lt, t in b.items():
            if "Synthesis" in t:
                r["rusak"] += [f"rujukan putus di note: {x}" for x in t.split("\n")[1:-1] if x.rsplit(":", 1)[0] not in nm]
            for m in __import__("re").finditer(r"\.name === (['\"])(.*?)\1", t):
                if m.group(2) not in nm:
                    r["rusak"].append(f"rujukan putus di skrip: {m.group(2)}")
        return r
    return dict(h, periksa=periksa)


@kasus("RPGM", "latih", "mv-terkunci")
def _(g):
    """Data yang benar-benar dienkripsi dikenali dan dibiarkan; peta lain tetap terambil."""
    import random
    gm = isi_kecil(GameMV())
    gm.berkas["data/Map009.json"] = random.Random(5).randbytes(4000)
    h = gm.hasil(g, terkunci=["data/Map009.json"])
    return h


@kasus("RPGM", "latih", "mv-rusak")
def _(g):
    """Berkas terpotong bukan berkas terkunci."""
    gm = isi_kecil(GameMV())
    gm.berkas["data/Map009.json"] = '{"displayName":"","events":[null,{"id":1,"na'
    return gm.hasil(g, pesan=[r"Map009\.json[^\n]*(rusak|terpotong|tidak lengkap)"])


# ---------------------------------------------------------------- sisihan: gaya penulisan lain, tidak dipakai saat memperbaiki
@kasus("RPGM", "sisihan", "mz-asing-param")
def _(g):
    gm = isi_kecil(GameMV(mz=True, akar="www/"))
    c = gm.c
    gm.plugin = [
        ("Sea/WeatherHud", True, "", {"General/Layout": "", "Label/Rain": c.t("Rainy"), "Label/Sun": c.t("Clear skies"), "HUD/Position": c.k("top-right"), "HUD/Image": c.k("hud_frame"),
                                      "HUD/Opacity": "200", "Notice/Storm Warning": c.t("A storm is coming. Tie the boats!")}),
        ("AchieveBook", True, "", {"menuCommand": c.t("Achievements"), "achievements": _j.dumps([_j.dumps({"key": c.k("first_catch"), "title": c.t("First Catch"), "hint": c.t("Catch any fish."), "reward": "5", "se": c.k("Chime2")}),
                                                                                                   _j.dumps({"key": c.k("night_owl"), "title": c.t("Night Owl"), "hint": c.t("Stay awake until dawn."), "reward": "9", "se": "Chime2"})]),
                                   "textColor": c.k("system 6"), "lockedText": c.t("???  Not found yet"), "sortOrder": c.k("newest first")})]
    gm.berkas["js/plugins/AchieveBook.js"] = """/*:
 * @target MZ
 * @plugindesc Achievement list
 * @param menuCommand
 * @desc Name of the command shown in the main menu.
 * @param achievements
 * @type struct<Ach>[]
 * @param sortOrder
 * @type select
 * @option newest first
 * @option oldest first
 */
/*~struct~Ach:
 * @param key
 * @param title
 * @param hint
 * @param se
 * @type file
 * @dir audio/se/
 */
(() => { const pluginName = "AchieveBook"; PluginManager.registerCommand(pluginName, "unlock", args => { $gameSystem.unlock(args.key); }); })();
"""
    c.k("unlock")
    return gm.hasil(g)


@kasus("RPGM", "sisihan", "mv-jepang-param")
def _(g):
    gm = GameMV()
    c = gm.c
    gm.sistem["gameTitle"] = "灯台の町"
    gm.acara(gm.dialog("今日は風が強いですね。"), gm.pilihan("海へ行く", "家に帰る"), nama="漁師のイベント")
    c.k("漁師のイベント")
    gm.plugin = [("KotaMenuJP", True, "メニューの拡張", {"表示名称": c.t("航海日誌"), "ヘルプ文章": c.t("これまでの出来事を読み返します。"), "フォント名": c.k("明朝フォント"), "背景画像": c.k("夜の港"), "文字サイズ": "24"})]
    gm.berkas["js/plugins/KotaMenuJP.js"] = """/*:
 * @plugindesc メニューの拡張
 * @param 表示名称
 * @desc メニューに表示される名称です。
 * @param フォント名
 * @desc 使用するフォントの名前
 * @param 背景画像
 * @type file
 * @dir img/pictures
 */
"""
    gm.acara(cmd(355, "this._msg = '" + c.t("船が港に着きました。") + "';"), cmd(655, "$gameMessage.add(this._msg);"), cmd(355, "$gameScreen.showPicture(3, '夜の港', 0, 0, 0, 100, 100, 255, 0);"),
             cmd(356, "NOTICE " + c.t("嵐が近づいています。")), cmd(356, "NOTICE " + c.t("船に戻ってください！")), cmd(356, "天気変更 嵐"), nama="EV2")
    c.k("天気変更 嵐")
    return gm.hasil(g)


@kasus("RPGM", "sisihan", "mz-kode-plugin")
def _(g):
    gm = isi_kecil(GameMV(mz=True))
    c = gm.c
    gm.plugin = [("PierUI", True, "", {"Width": "300"}), ("OffOne", False, "", {})]
    gm.berkas["js/plugins/PierUI.js"] = """/*:
 * @target MZ
 * @plugindesc Window for the pier. The help below is only for developers.
 */
class Window_Pier extends Window_Selectable {
    refresh() {
        const labels = ["Boats at anchor", "Crates waiting"];
        this.contents.clear();
        this.drawTextEx(`Harbor fee: ${this._fee} coins`, 0, 0);
        this.drawText(this._open ? "The pier is open" : "The pier is closed", 0, 40, 300);
        labels.forEach((l, i) => this.drawText(l, 0, 80 + i * 36, 300));
        if ($gameActors.actor(1).currentClass().name === "Dock Worker") { this.changeTextColor("rgba(20, 20, 20, 1)"); }
        this.contents.fontFace = "Georgia, serif";
        ImageManager.loadBitmap("img/pier/", "Rope Border");
    }
}
TextManager.pierCommand = "Visit the pier";
const PIER_STATE = { ready: "ready to sail", busy: "busy loading" };
DataManager._databaseFiles.push({ name: "$dataPier", src: "Pier.json" });
"""
    gm.berkas["js/plugins/OffOne.js"] = "Window_Base.prototype.x = function() { this.drawText('Never shown to anybody here', 0, 0); };"
    c.t("Harbor fee: ", " coins", "The pier is open", "The pier is closed", "Boats at anchor", "Crates waiting", "Visit the pier")
    c.k("Dock Worker", "rgba(20, 20, 20, 1)", "Georgia, serif", "Rope Border", "img/pier/", "Never shown to anybody here", "$dataPier", "Pier.json",
        "Window for the pier. The help below is only for developers.")
    c.netral += ["ready to sail", "busy loading"]
    return gm.hasil(g)


@kasus("RPGM", "sisihan", "mv-komentar-label")
def _(g):
    """Komentar event bertag yang ditampilkan plugin; komentar biasa untuk pembuat game tidak diambil."""
    gm = isi_kecil(GameMV())
    c = gm.c
    gm.acara(cmd(108, "<Event Label: " + c.t("Rope maker") + ">"), cmd(108, "<Sprite Offset X: +12>"), gm.dialog("Good rope lasts for years."), nama="Rope1")
    gm.acara(cmd(108, "<Event Label: " + c.t("Sleeping dog") + ">"), cmd(108, "Remember to add the bark sound here later."), gm.dialog("The dog is dreaming."), nama="Dog1")
    gm.acara(cmd(108, "<Event Label: " + c.t("The old harbor clock, stopped at noon.") + ">"), gm.dialog("It has not moved since spring."), nama="Clock1")
    c.k("Remember to add the bark sound here later.")
    return gm.hasil(g)


@kasus("RPGM", "sisihan", "mz-data-bertingkat-asar")
def _(g):
    gm = isi_kecil(GameMV(mz=True))
    c = gm.c
    gm.berkas["data/journal/pages.json"] = _j.dumps({"meta": {"rev": 4, "owner": c.k("ui_team")}, "pages": [
        {"key": c.k(f"pg_{i}"), "heading": c.t(h), "paragraphs": [c.t(x) for x in kal("en", 3 * i, 3)], "bg": c.k(f"paper_0{i}")} for i, h in enumerate(("Arrival", "The First Night"))]}, indent=2)
    gm.berkas["locales/en.json"] = _j.dumps({"menu.start": "Begin the voyage", "menu.quit": "Leave the harbor", "hint.save": "Your progress is saved at the inn."})
    c.netral += ["Begin the voyage", "Leave the harbor", "Your progress is saved at the inn."]
    return gm.hasil(g, kemas_asar())


@kasus("RPGM", "sisihan", "mv-exe-satu")
def _(g):
    return isi_umum(GameMV(akar="www/"), "ru").hasil(g, kemas_nw("Game.exe", exe=True))


@kasus("RPGM", "sisihan", "mv-rujukan-plugin")
def _(g):
    """Nama barang dirujuk plugin lewat parameter dan notetag; nama yang dibandingkan di kode plugin harus tetap."""
    gm = isi_kecil(GameMV())
    c = gm.c
    gm.item("Weapons", "Silver Oar", description="Light and strong.", note="<Upgrade: Golden Oar>\n<Material: Sea Biscuit x2>")
    gm.item("Weapons", "Golden Oar", description="Nobody rows with it.")
    c.benar.remove("Golden Oar"), c.netral.append("Golden Oar")
    gm.plugin = [("Smithy", True, "", {"Starter Item": "Silver Oar", "Smith Name": c.t("Uncle Perrin"), "Success Text": c.t("The work is done!")})]
    gm.berkas["js/plugins/Smithy.js"] = """(function(){ var p = PluginManager.parameters('Smithy');
Game_Party.prototype.isRich = function() { return this.weapons().some(function(w) { return w.name === 'Golden Oar'; }); }; })();
"""
    h = gm.hasil(g, pr={"ikut": lambda lt, a, b: "Oar" in a or "Sea Biscuit" in a})
    p0 = h["periksa"]

    def periksa(d, peta, tl):
        r = p0(d, peta, tl)
        b = mv_baca(d)
        w1, w2, it = b["data/Weapons.json/1/name"], b["data/Weapons.json/2/name"], b["data/Items.json/1/name"]
        if w2 != "Golden Oar":
            r["rusak"].append("nama yang dibandingkan kode plugin ikut berubah")
        if b["js/plugins.js/0/parameters/Starter Item"] != w1 or f"<Upgrade: {w2}>" not in b["data/Weapons.json/1/note"] or f"<Material: {it} x2>" not in b["data/Weapons.json/1/note"]:
            r["rusak"].append("rujukan putus: " + b["data/Weapons.json/1/note"] + " | " + b["js/plugins.js/0/parameters/Starter Item"])
        return r
    return dict(h, periksa=periksa)


@kasus("RPGM", "sisihan", "mz-terkunci-sandi")
def _(g):
    """Data disandikan jadi deretan huruf acak: dikenali terkunci, bukan rusak."""
    import base64
    import random
    gm = isi_kecil(GameMV(mz=True))
    gm.berkas["data/Map007.json"] = base64.b64encode(random.Random(9).randbytes(6000))
    return gm.hasil(g, terkunci=["data/Map007.json"])
