"""Kasus untuk sim_asisten.py (dijalankan di namespace-nya). Tiap pembuat mengembalikan (teks yang harus terambil,
jebakan yang tidak boleh terambil, dialog biasa yang tidak boleh hilang)."""

J = json.dumps

# ================================================================ LATIH
# ---------------- TyranoScript
@kasus("latih", "macro pesan ber-atribut", "TYRANO", "tag_teks")
def _(g):
    t = kal("ja", 140, 5)
    g_tyrano(g, tambah='[macro name="popup"]\n[ptext layer=1 text=%text]\n[endmacro]\n' + "".join(f'[popup text="{x}" se="ping.ogg" time=300]\n' for x in t))
    return t, ["ping.ogg"], kal("ja", 0, 30)


@kasus("latih", "atribut tanpa nama baku", "TYRANO", "tag_teks")
def _(g):
    t = kal("en", 140, 5)
    g_tyrano(g, "en", tambah="".join(f'[journal_add id="j{i}" entry_body="{x}"]\n' for i, x in enumerate(t)))
    return t, ["j0", "j1"], kal("en", 0, 30)


@kasus("latih", "skrip di luar scenario", "TYRANO", "ks_luar")
def _(g):
    t = kal("ja", 140, 12)
    g_tyrano(g, lain={"data/others/bonus/extra.ks": ks_dialog("ja", 140, 12)})
    return t, [], kal("ja", 0, 30)


@kasus("latih", "naskah di json", "TYRANO", "berkas_teks")
def _(g):
    t = kal("ja", 140, 8)
    g_tyrano(g, tambah='[loadjs storage="quest.js"]\n[eval exp="$.getJSON(\'./data/others/quest.json\')"]\n',
             lain={"data/others/quest.json": J([{"id": f"q{i}", "title_text": x, "icon": f"icon{i}.png"} for i, x in enumerate(t)], ensure_ascii=False)})
    return t, ["icon0.png", "q0"], kal("ja", 0, 30)


@kasus("latih", "sehat + atribut teknis", "TYRANO", "sehat")
def _(g):
    g_tyrano(g, tambah='[fx_play kind="Slow Fade In" storage="fade.png"]\n[fx_play kind="Slow Fade Out" storage="fade2.png"]\n[note_dev memo="直す予定のところです。あとで見る。"]\n[bg storage="room.jpg" time=1000]\n',
             lain={"readme.txt": "\n".join(kal("ja", 90, 6))})
    return kal("ja", 0, 30), ["Slow Fade In", "直す予定のところです。あとで見る。", kal("ja", 90)]


# ---------------- KiriKiri
@kasus("latih", "macro buatan game", "KIRIKIRI", "tag_teks")
def _(g):
    t = kal("ja", 140, 5)
    g_kiri(g, tambah="".join(f"@cutin storage=ci{i} msg='{x}'\r\n" for i, x in enumerate(t)))
    return t, ["ci0"], kal("ja", 0, 30)


@kasus("latih", "naskah berakhiran .txt", "KIRIKIRI", "ks_ekstensi")
def _(g):
    t = kal("ja", 140, 20)
    g_kiri(g, n=4, lain={"scenario/route_a.txt": ks_dialog("ja", 140, 20)})
    return t, [], kal("ja", 0, 4)


@kasus("latih", "naskah GBK", "KIRIKIRI", "enkoding")
def _(g):
    g_kiri(g, "zh", enc="gbk")
    return kal("zh", 0, 30), []


@kasus("latih", "csv di dalam xp3", "KIRIKIRI", "berkas_teks")
def _(g):
    t = kal("ja", 140, 8)
    g_kiri(g, arsip=True, tambah='[eval exp="f.items = [].load(\'item.csv\')"]\r\n',
           lain={"data/item.csv": "id,name,explain\r\n" + "".join(f"{i},item{i},{x}\r\n" for i, x in enumerate(t))})
    return t, ["item1"], kal("ja", 0, 30)


@kasus("latih", "sehat", "KIRIKIRI", "sehat")
def _(g):
    g_kiri(g, tambah='[playse storage="door.ogg" buf=1]\r\n[quake time=300 timemode="Fast Mode Only"]\r\n', lain={"お読みください.txt": "\r\n".join(kal("ja", 90, 6))})
    return kal("ja", 0, 30), ["Fast Mode Only", kal("ja", 90)]


# ---------------- RPG Maker MV/MZ
@kasus("latih", "notetag keterangan", "MV", "note_teks")
def _(g):
    t = kal("ja", 140, 5)
    g_mv(g, items=[{"id": i + 1, "name": f"道具{i}", "description": kal("ja", 60 + i), "note": f"<Lore: {x}>\n<Price Rate: 120%>\n<Icon Set: small blue>"} for i, x in enumerate(t)])
    return t, ["120%", "small blue"], kal("ja", 0, 30)


@kasus("latih", "argumen plugin MZ", "MZ", "arg_plugin")
def _(g):
    t = kal("en", 140, 5)
    g_mv(g, True, "en", cmds=[mv_cmd(357, ["TextPicture", "show", "Show", {"text": x, "font": "Main Font Bold", "x": "10"}]) for x in t])
    return t, ["Main Font Bold"], kal("en", 0, 30)


@kasus("latih", "data quest plugin (json)", "MV", "berkas_teks")
def _(g):
    t = kal("ja", 140, 10)
    g_mv(g, lain={"data/Quests.json": J([None] + [{"id": i, "key": f"quest_{i}", "detail": x, "icon": 12} for i, x in enumerate(t)], ensure_ascii=False),
                  "js/plugins/Quest.js": 'DataManager._databaseFiles.push({ name: "$dataQuests", src: "Quests.json" });'})
    return t, ["quest_1"], kal("ja", 0, 30)


@kasus("latih", "peta hilang", "MV", "berkas_hilang", False)
def _(g):
    g_mv(g, peta_hilang=9)
    return kal("ja", 0, 30), []


@kasus("latih", "plugin lama 356", "MV", "plugin_lama", False)
def _(g):
    g_mv(g, n=2, bhs="en", cmds=[mv_cmd(356, ["ShowInfo " + x]) for x in kal("en", 140, 6)])
    return kal("en", 0, 2), []


@kasus("latih", "sehat + notetag teknis", "MZ", "sehat")
def _(g):
    g_mv(g, True, items=[{"id": i + 1, "name": f"道具{i}", "description": kal("ja", 60 + i), "note": f"<Category: Key Items Only>\n<Use Animation: {i}>\n<Custom Apply Effect>\nvalue = target.hp * 0.2;\n</Custom Apply Effect>"} for i in range(5)],
         cmds=[mv_cmd(357, ["Audio", "play", "Play", {"name": "Battle Theme One", "volume": "90"}])], lain={"js/libs/note.txt": "x" * 40})
    return kal("ja", 0, 30), ["Key Items Only", "Battle Theme One"]


# ---------------- RPG Maker XP/VX/Ace
@kasus("latih", "notetag Ace", "RGSS", "note_teks")
def _(g):
    t = kal("ja", 140, 5)
    g_rgss(g, catatan=[f"<help>\n{x}\n</help>\n<element rate: fire 50%>" for x in t])
    return t, ["fire 50%"], kal("ja", 0, 30)


@kasus("latih", "naskah txt dibaca script", "RGSS", "berkas_teks")
def _(g):
    t = kal("ja", 140, 10)
    g_rgss(g, "VX", lain={"Text/Events.txt": "\r\n".join(["[intro]"] + t)})
    return t, [], kal("ja", 0, 30)


@kasus("latih", "peta hilang", "RGSS", "berkas_hilang", False)
def _(g):
    g_rgss(g, "XP", peta_hilang=6)
    return kal("ja", 0, 30), []


@kasus("latih", "sehat", "RGSS", "sehat")
def _(g):
    g_rgss(g, catatan=["<drop rate: 3>", "<weapon type: Long Sword Only>\n<icon: 12>", ""], lain={"ReadMe.txt": "\r\n".join(kal("ja", 90, 6))})
    return kal("ja", 0, 30), ["Long Sword Only", kal("ja", 90)]


# ---------------- Ren'Py
@kasus("latih", "fungsi pesan telepon", "RENPY", "rpy_fungsi")
def _(g):
    t = kal("en", 140, 6)
    g_renpy(g, tambah="\n    " + "\n    ".join(f'$ phone_message("mira", "{x}")' for x in t) + "\n    return\n")
    return t, ["mira"], kal("en", 0, 30)


@kasus("latih", "kamus keterangan di init python", "RENPY", "rpy_fungsi")
def _(g):
    t = kal("en", 140, 6)
    g_renpy(g, tambah="\ninit python:\n    items = {\n" + "".join(f'        "item{i}": {{"desc": "{x}", "img": "gui/i{i}.png"}},\n' for i, x in enumerate(t)) + "    }\n")
    return t, ["gui/i0.png", "item0"], kal("en", 0, 30)


@kasus("latih", "monolog tiga kutip", "RENPY", "rpy_fungsi")
def _(g):
    t = kal("en", 140, 6)
    g_renpy(g, tambah='\nlabel tidur:\n    """\n    ' + "\n\n    ".join(t) + '\n    """\n    return\n')
    return t, [], kal("en", 0, 30)


@kasus("latih", "naskah json", "RENPY", "berkas_teks")
def _(g):
    t = kal("en", 140, 8)
    g_renpy(g, tambah='\ninit python:\n    import json\n    data = json.load(renpy.file("data/letters.json"))\n',
            lain={"game/data/letters.json": J({"letters": [{"from": "Mira", "body": x, "id": i} for i, x in enumerate(t)]})})
    return t, [], kal("en", 0, 30)


@kasus("latih", "sehat", "RENPY", "sehat")
def _(g):
    g_renpy(g, tambah='\nscreen info():\n    text "Status"\n\ninit python:\n    config.name = "Bukit"\n    config.window_title = u"Bukit"\n    renpy.music.register_channel("ambient sound loop", "sfx")\n    style_prefix = "main menu button"\n\ndefault persistent.chapter = "chapter one done"\n')
    return kal("en", 0, 30), ["ambient sound loop", "main menu button", "chapter one done"]


# ---------------- Godot
@kasus("latih", "properti skrip buatan", "GODOT", "gd_properti")
def _(g):
    t = kal("en", 140, 6)
    g_godot(g, tambah={"scenes/npc.tscn": '[gd_scene format=2]\n\n' + "\n".join(f'[node name="N{i}" type="Node2D"]\nscript = ExtResource( 1 )\ngreeting_line = "{x}"\nanim = "Walk Down Slow"\n' for i, x in enumerate(t))})
    return t, ["Walk Down Slow"], kal("en", 0, 20)


@kasus("latih", "larik di .gd", "GODOT", "gd_properti")
def _(g):
    t = kal("en", 140, 6)
    g_godot(g, tambah={"scripts/story.gd": "extends Node\n\nvar chapter_lines = [\n" + "".join(f'\t"{x}",\n' for x in t) + "]\n\nfunc _ready():\n\tplay(\"Main Theme Loop\")\n"})
    return t, ["Main Theme Loop"], kal("en", 0, 20)


@kasus("latih", "csv dialog", "GODOT", "berkas_teks")
def _(g):
    t = kal("en", 140, 10)
    g_godot(g, tambah={"data/dialogue/act1.csv": "id;speaker;line\n" + "".join(f"d{i};Mira;{x}\n" for i, x in enumerate(t)),
                       "scripts/db.gd": 'extends Node\nvar f = "res://data/dialogue/act1.csv"\n'})
    return t, ["d1"], kal("en", 0, 20)


@kasus("latih", "skrip terkompilasi", "GODOT", "skrip_kompil", False)
def _(g):
    g_godot(g, n=2, tambah={"scripts/a.gdc": b"GDSC" + bytes(60), "scripts/b.gdc": b"GDSC" + bytes(60)})
    return kal("en", 0, 2), []


@kasus("latih", "sehat", "GODOT", "sehat")
def _(g):
    g_godot(g, tambah={"scenes/hud.tscn": '[gd_scene format=2]\n\n[node name="H" type="Node2D"]\nstate_name = "Idle State Machine"\nmeta_info = "Player Spawn Point A"\n'})
    return kal("en", 0, 20), ["Idle State Machine", "Player Spawn Point A"]


# ---------------- NScripter
@kasus("latih", "perintah defsub", "NSCRIPTER", "ns_perintah")
def _(g):
    t = kal("ja", 140, 5)
    g_ns(g, kepala="defsub telop", isi="\n".join(f'telop "{x}",{i}' for i, x in enumerate(t)))
    return t, [], kal("ja", 0, 30)


@kasus("latih", "naskah GBK", "NSCRIPTER", "enkoding")
def _(g):
    g_ns(g, "zh", enc="gbk", kepala='caption "山坡上的风"')
    return kal("zh", 0, 30), []


@kasus("latih", "sehat", "NSCRIPTER", "sehat")
def _(g):
    g_ns(g, kepala='caption "丘の風"\nstralias bgroom,"image\\部屋.png"', isi='mov $5,"フラグ名"\nbgm "音楽.mp3"')
    return kal("ja", 0, 30), ["フラグ名", "音楽.mp3"]


# ---------------- Artemis
@kasus("latih", "tag telop", "ARTEMIS", "art_tag")
def _(g):
    t = kal("ja", 140, 4)
    g_art(g, tag="\n".join(f'{{"telop", text="{x}", file="tl{i}"}},' for i, x in enumerate(t)))
    return t, ["tl0"], kal("ja", 0, 20)


@kasus("latih", "csv di pfs", "ARTEMIS", "berkas_teks")
def _(g):
    t = kal("ja", 140, 8)
    g_art(g, lain={"system/tips.csv": "no,title,text\n" + "".join(f"{i},tips{i},{x}\n" for i, x in enumerate(t)), "system/tips.lua": 'loadcsv("system/tips.csv")'})
    return t, ["tips1"], kal("ja", 0, 20)


@kasus("latih", "sehat", "ARTEMIS", "sehat")
def _(g):
    g_art(g, tag='{"trans", rule="Slow Wipe Left", time=1000},\n{"se", file="door_open"},')
    return kal("ja", 0, 20), ["Slow Wipe Left", "door_open"]


# ---------------- Twine
@kasus("latih", "makro say", "TWINE", "tw_makro")
def _(g):
    t = kal("en", 140, 5)
    g_twine(g, isi="\n".join(f'<<say "mira" "{x}">>' for x in t))
    return t, ["mira"], kal("en", 0, 20)


@kasus("latih", "harlowe link", "TWINE", "tw_makro")
def _(g):
    t = kal("en", 140, 4)
    g_twine(g, isi="\n".join(f'(link: "{x}")[(set: $a to 1)]' for x in t), fmt="Harlowe", ver="3.3.8")
    return t, [], kal("en", 0, 20)


@kasus("latih", "sehat", "TWINE", "sehat")
def _(g):
    g_twine(g, isi='<<audio "main theme" play>>\n<<addclass "body" "night mode">>\n<<run setup.go("Room One")>>')
    return kal("en", 0, 20), ["night mode", "main theme", "Room One"]


# ---------------- GameMaker
@kasus("latih", "kalimat berkode warna", "GAMEMAKER", "gm_longgar")
def _(g):
    t = ["[c_yellow]{player}[/c], " + x[0].lower() + x[1:] for x in kal("en", 140, 5)] + ["Speed = {0}; that is quite fast, my friend!"]
    g_gm(g, t + ["var a = 5; b = {x: 1};", "if (keyboard_check(vk_up)) { y -= 4; }"])
    return t, ["var a = 5; b = {x: 1};", "if (keyboard_check(vk_up)) { y -= 4; }"], kal("en", 0, 20)


@kasus("latih", "json lepas", "GAMEMAKER", "berkas_teks")
def _(g):
    t = kal("en", 140, 10)
    g_gm(g, ["lang_en.json"], lain={"lang_en.json": J({f"msg_{i}": x for i, x in enumerate(t)})})
    return t, [], kal("en", 0, 20)


@kasus("latih", "sehat", "GAMEMAKER", "sehat")
def _(g):
    g_gm(g, ["uniform float u_time;", "x = lengthdir_x(4, dir);", "options.ini"], lain={"options.ini": "[video]\nfullscreen=1\nscale=2\n"})
    return kal("en", 0, 20), ["x = lengthdir_x(4, dir);"]


# ---------------- Unreal
@kasus("latih", "bahasa asal kosong", "UNREAL", "ue_bahasa")
def _(g):
    t = kal("ja", 0, 15)
    g_ue(g, {"en": [(f"D{i}", kal("en", i) if i < 2 else "") for i in range(15)], "ja": [(f"D{i}", x) for i, x in enumerate(t)]})
    return t, []


@kasus("latih", "csv di Content", "UNREAL", "berkas_teks")
def _(g):
    t = kal("en", 140, 10)
    g_ue(g, {"en": [(f"D{i}", x) for i, x in enumerate(kal("en", 0, 15))]}, {"Game/Content/Data/Tutorial.csv": "Key,SourceString\n" + "".join(f"T{i},{x}\n" for i, x in enumerate(t))})
    return t, ["T1"], kal("en", 0, 15)


@kasus("latih", "sehat", "UNREAL", "sehat")
def _(g):
    g_ue(g, {"en": [(f"D{i}", x) for i, x in enumerate(kal("en", 0, 15))], "ja": [(f"D{i}", x) for i, x in enumerate(kal("ja", 0, 15))]})
    return kal("en", 0, 15), []


# ================================================================ LATIH, gelombang kedua (bentuk yang lebih beragam)
def zip_rpa(g, nama, files, ver=3):
    """Arsip Ren'Py RPA-3.0 buatan sendiri."""
    import pickle
    import zlib
    kunci, badan, idx = 0x42, bytearray(b" " * 40), {}
    for k, v in files.items():
        idx[k] = [(len(badan) ^ kunci, len(v) ^ kunci, b"")]
        badan += v
    off = len(badan)
    badan += zlib.compress(pickle.dumps(idx, 2))
    badan[:40] = (b"RPA-3.0 %016x %08x\n" % (off, kunci)).ljust(40)
    tulis(g, nama, bytes(badan))


@kasus("latih", "naskah json di rpa", "RENPY", "berkas_teks")
def _(g):
    t = kal("en", 200, 9)
    g_renpy(g, tambah='\ninit python:\n    d = json.load(renpy.file("story/mail.json"))\n')
    zip_rpa(g, "game/archive.rpa", {"story/mail.json": J([{"subject": f"Letter {i}", "content": x} for i, x in enumerate(t)]).encode()})
    return t, [], kal("en", 0, 30)


@kasus("latih", "layar dengan variabel teks", "RENPY", "rpy_fungsi")
def _(g):
    t = kal("ja", 200, 5)
    g_renpy(g, "ja", tambah="\nscreen tips():\n    vbox:\n" + "".join(f'        use tipbox("{x}")\n' for x in t) + '\ndefault tip_text = "' + kal("ja", 210) + '"\n')
    return t + [kal("ja", 210)], [], kal("ja", 0, 30)


@kasus("latih", "sehat nama berkas & gaya", "RENPY", "sehat")
def _(g):
    g_renpy(g, tambah='\nimage bg room = "images/bg room night.png"\ndefine config.save_directory = "Hill Story Save 2020"\ndefine audio.town = "music/quiet town.ogg"\ninit python:\n    achievement.register("First Step Done")\n    renpy.call_in_new_context("after load screen")\n    assert True, "This should never happen in game."\n')
    return kal("en", 0, 30), ["images/bg room night.png", "This should never happen in game.", "after load screen"]


@kasus("latih", "nama pembicara di macro", "TYRANO", "tag_teks")
def _(g):
    t = kal("en", 200, 6)
    g_tyrano(g, "en", tambah="".join(f'[talk who="Mira" face="smile" line="{x}"]\n' for x in t))
    return t, ["smile"], kal("en", 0, 60)


@kasus("latih", "sehat dua macro label", "TYRANO", "sehat")
def _(g):
    g_tyrano(g, tambah='[se_play title="Door Open Sound"]\n[anim_go pattern="左から右へ流れる"]\n[eval exp="tf.a=\'ここは内部のメモです。\'"]\n[button graphic="はい.png" target="*yes"]\n')
    return kal("ja", 0, 60), ["左から右へ流れる", "ここは内部のメモです。"]


@kasus("latih", "json tabel bahasa", "TYRANO", "berkas_teks")
def _(g):
    t = kal("en", 200, 8)
    g_tyrano(g, "en", lain={"data/others/lang/en.json": J({f"ui_{i}": x for i, x in enumerate(t)}), "data/others/plugin/lang.js": 'load("en.json")'})
    return t, [], kal("en", 0, 60)


@kasus("latih", "naskah UTF-16 berakhiran .nvl", "KIRIKIRI", "ks_ekstensi")
def _(g):
    t = kal("ja", 200, 22)
    g_kiri(g, n=4, lain={"scenario/hiru.nvl": b"\xff\xfe" + ks_dialog("ja", 200, 22).encode("utf-16-le")})
    return t, [], kal("ja", 0, 4)


@kasus("latih", "naskah Big5", "KIRIKIRI", "enkoding")
def _(g):
    t = ["這條路一直通到海邊。", "你有沒有聽到外面的聲音？", "老師每天都坐在同一個位置。", "箱子裡有一把小小的鑰匙。", "雨停之前可以待在這裡嗎？", "風很大，請把窗戶關上。",
         "那座橋正在修理，不能過去。", "她把信都收在一個鐵盒裡。", "今天的天氣真不錯，我們出去走走吧。", "明天的考試你準備好了嗎？"] * 3
    t = [x[:-1] + str(i) + x[-1] for i, x in enumerate(t)]
    tulis(g, "startup.tjs", 'Scripts.execStorage("a.tjs");')
    tulis(g, "scenario/first.ks", ("*start\r\n" + "\r\n".join(x + "[p]" for x in t) + "\r\n").encode("big5"))
    return t, []


@kasus("latih", "sehat naskah kecil", "KIRIKIRI", "sehat")
def _(g):
    g_kiri(g, n=60, tambah="[font face='ＭＳ ゴシック']\r\n[loadplugin module='wuvorbis.dll']\r\n@playbgm storage=朝の風景.ogg\r\n", arsip=True,
           lain={"system/history.txt": "2020/1/1 " + kal("ja", 200) + "\r\n2020/1/2 " + kal("ja", 201)})
    return kal("ja", 0, 60), ["朝の風景.ogg", kal("ja", 200)]


@kasus("latih", "argumen struct MZ", "MZ", "arg_plugin")
def _(g):
    t = kal("ja", 200, 5)
    g_mv(g, True, cmds=[mv_cmd(357, ["Popup", "open", "", {"data": J({"title": f"通知{i}", "body": x, "image": "a.png"}, ensure_ascii=False)}]) for i, x in enumerate(t)])
    return t, ["a.png"], kal("ja", 0, 30)


@kasus("latih", "notetag event peta", "MV", "note_teks")
def _(g):
    t = kal("en", 200, 6)
    g_mv(g, False, "en")
    d = os.path.join(g, "data", "Map001.json")
    m = json.load(open(d, encoding="utf-8"))
    for i, x in enumerate(t):
        m["events"].append({"id": i + 2, "name": f"EV{i}", "note": f"<Hover Text: {x}>\n<Shadow Style: Round Small>", "pages": []})
    json.dump(m, open(d, "w", encoding="utf-8"), ensure_ascii=False)
    return t, ["Round Small"], kal("en", 0, 30)


@kasus("latih", "sehat notetag rumus", "MV", "sehat")
def _(g):
    g_mv(g, False, "en", items=[{"id": i + 1, "name": f"Herb {i}", "description": kal("en", 60 + i), "note": "<Custom Requirement>\nif (user.level >= 10) {\n  value = true;\n}\n</Custom Requirement>\n<Target: All Allies But User>\n<comment>Rebalance this item later, too strong.</comment>"} for i in range(6)],
         cmds=[mv_cmd(108, ["Check the door state here."]), mv_cmd(355, ["$gameSwitches.setValue(3, true);"])])
    return kal("en", 0, 30), ["All Allies But User", "Rebalance this item later, too strong."]


@kasus("latih", "json skrip di data", "RGSS", "berkas_teks")
def _(g):
    t = kal("ja", 200, 9)
    g_rgss(g, "XP", lain={"Data/Extra/book.json": J({"pages": [{"no": i, "text": x} for i, x in enumerate(t)]}, ensure_ascii=False)})
    return t, [], kal("ja", 0, 30)


@kasus("latih", "sehat Ace notetag angka", "RGSS", "sehat")
def _(g):
    g_rgss(g, "VXAce", "en", catatan=["<equip skill: 12>\n<level restrict: 20>", "<sound: Open Chest Slow>", "<type: Holy Relic>"], lain={"Graphics/Credits.txt": "\n".join(kal("en", 200, 5))})
    return kal("en", 0, 30), ["Open Chest Slow"]


@kasus("latih", "json bertingkat", "GODOT", "berkas_teks")
def _(g):
    t = kal("ja", 200, 9)
    g_godot(g, "ja", tambah={"dialogs/npc_01.json": J({"start": [{"speaker": "ミラ", "sentence": x, "portrait": "mira_happy"} for x in t]}, ensure_ascii=False), "s/a.gd": 'extends Node\nvar p = "res://dialogs/npc_01.json"\n'})
    return t, ["mira_happy"], kal("ja", 0, 20)


@kasus("latih", "kamus di .gd", "GODOT", "gd_properti")
def _(g):
    t = kal("ja", 200, 6)
    g_godot(g, "ja", tambah={"scripts/items.gd": "extends Reference\n\nconst DATA = {\n" + "".join(f'\t"item{i}": {{"flavor": "{x}", "icon": "res://i{i}.png", "rank": "S Rank Item"}},\n' for i, x in enumerate(t)) + "}\n"})
    return t, ["res://i0.png", "S Rank Item"], kal("ja", 0, 20)


@kasus("latih", "sehat skrip log", "GODOT", "sehat")
def _(g):
    g_godot(g, tambah={"scripts/net.gd": 'extends Node\nvar anim_name = "Run Left Fast"\nfunc f():\n\tprintt("Connected to the test server now.")\n\tassert(false, "This branch should not be reached.")\n\tInput.start_joy_vibration("weak motor", 1)\n',
                       "default_bus_layout.tres": '[gd_resource type="AudioBusLayout" format=2]\n\n[resource]\nbus/1/name = "Music And Ambience"\n'})
    return kal("en", 0, 20), ["Run Left Fast", "Connected to the test server now.", "This branch should not be reached.", "Music And Ambience"]


@kasus("latih", "perintah dengan dua teks", "NSCRIPTER", "ns_perintah")
def _(g):
    a, b = kal("ja", 200, 4), kal("ja", 206, 4)
    g_ns(g, kepala="defsub mailbox", isi="\n".join(f'mailbox "{x}","{y}",3' for x, y in zip(a, b)))
    return a + b, [], kal("ja", 0, 30)


@kasus("latih", "naskah Big5", "NSCRIPTER", "enkoding")
def _(g):
    t = ["這條路一直通到海邊。", "你有沒有聽到外面的聲音？", "老師每天都坐在同一個位置。", "箱子裡有一把小小的鑰匙。", "雨停之前可以待在這裡嗎？", "風很大，請把窗戶關上。",
         "那座橋正在修理，不能過去。", "她把信都收在一個鐵盒裡。"] * 3
    t = [x[:-1] + str(i) + x[-1] for i, x in enumerate(t)]
    tulis(g, "0.txt", "\r\n".join(["*define", "game", "*start"] + [x + "\\" for x in t] + ["end", ""]), "big5")
    tulis(g, "arc.nsa", bytes(6))
    return t, []


@kasus("latih", "sehat perintah gambar", "NSCRIPTER", "sehat")
def _(g):
    g_ns(g, kepala="defsub fadebg\ndefsub setname", isi='fadebg "背景\\夕焼け.jpg",10\nsetname "voice\\春01.ogg"\nmov $3,"イベント番号"')
    return kal("ja", 0, 30), ["背景\\夕焼け.jpg", "イベント番号"]


@kasus("latih", "tag judul bab", "ARTEMIS", "art_tag")
def _(g):
    t = kal("ja", 200, 5)
    g_art(g, tag="\n".join(f'{{"chapter", no={i}, title="{x}", bg="ch{i}"}},' for i, x in enumerate(t)))
    return t, ["ch1"], kal("ja", 0, 20)


@kasus("latih", "sehat tag suara", "ARTEMIS", "sehat")
def _(g):
    g_art(g, "en", tag='{"bgm", file="Morning Walk Theme", fade=100},\n{"move", ease="Ease Out Back"},', lain={"readme.txt": "\n".join(kal("en", 200, 6))})
    return kal("en", 0, 20), ["Morning Walk Theme", "Ease Out Back", kal("en", 200)]


@kasus("latih", "makro catatan panjang", "TWINE", "tw_makro")
def _(g):
    t = kal("en", 200, 6)
    g_twine(g, isi="\n".join(f'<<journal "{x}" "note_{i}">>' for i, x in enumerate(t)))
    return t, ["note_1"], kal("en", 0, 20)


@kasus("latih", "sehat makro gaya", "TWINE", "sehat")
def _(g):
    g_twine(g, isi='<<transition "Slow Fade In">>\n<<set $room to "north wing">>\n<<set $name to "Mira">>\n<<bg "forest night rain">>', bagian=[("Kode", "script", 'var s = "This is only a script passage.";')])
    return kal("en", 0, 20), ["Slow Fade In", "forest night rain", "This is only a script passage."]


@kasus("latih", "csv dialog lepas", "GAMEMAKER", "berkas_teks")
def _(g):
    t = kal("ja", 200, 10)
    g_gm(g, ["dialog.csv"], bhs="ja", lain={"dialog.csv": "id,jp\n" + "".join(f"{i},{x}\n" for i, x in enumerate(t))})
    return t, [], kal("ja", 0, 20)


@kasus("latih", "sehat potongan kode", "GAMEMAKER", "sehat")
def _(g):
    g_gm(g, ["global.hp = 10; global.mp = 5;", "return (a + b) / 2;", "{\"a\": 1, \"b\": [2, 3]}", "attribute vec3 in_Position;", "layer_sequence_create(0, x, y);"], lain={"notes/changelog.txt": "\n".join(kal("en", 200, 9))})
    return kal("en", 0, 20), ["global.hp = 10; global.mp = 5;", "return (a + b) / 2;", kal("en", 200)]


@kasus("latih", "json lepas di Content", "UNREAL", "berkas_teks")
def _(g):
    t = kal("ja", 200, 10)
    g_ue(g, {"ja": [(f"D{i}", x) for i, x in enumerate(kal("ja", 0, 15))]}, {"Game/Content/Dialogue/ch1.json": J([{"Id": i, "Speaker": "ミラ", "Line": x} for i, x in enumerate(t)], ensure_ascii=False)}, asli="ja")
    return t, [], kal("ja", 0, 15)


@kasus("latih", "sehat dua bahasa hampir sama", "UNREAL", "sehat")
def _(g):
    g_ue(g, {"en": [(f"D{i}", x) for i, x in enumerate(kal("en", 0, 14))], "es": [(f"D{i}", x) for i, x in enumerate(kal("es", 0, 16))]})
    return kal("en", 0, 14), []


@kasus("latih", "file peta kosong", "MV", "rusak", False)
def _(g):
    g_mv(g, n=3)
    for i in (2, 3, 4):
        tulis(g, f"data/Map{i:03d}.json", b"")
    return kal("ja", 0, 3), []


@kasus("latih", "xp3 rusak", "KIRIKIRI", "rusak", False)
def _(g):
    g_kiri(g, n=4)
    tulis(g, "data.xp3", b"XP3\r\n \n\x1a\x8bg\x01" + bytes(range(200)))
    return kal("ja", 0, 4), []


# ---------------- engine biner Jepang: enkoding Mandarin, dan sampel Jepang yang sehat
TAHU_ENKODING = {"RM2K", "ENTIS", "SIGLUS"}          # engine yang enkodingnya sudah pasti atau sudah dikenali pembacanya
TEKS_PADAT = {"SILKY", "ESCUDE"}                     # hurufnya dipadatkan dengan tabel kana sendiri: enkoding lain tidak berlaku
for _nm, _en in VN_BINER.items():
    if _en not in TEKS_PADAT | {"NSCRIPTER"}:
        kasus("latih", f"{_nm} GBK", _en, "sehat" if _en in TAHU_ENKODING else "enkoding")(buat_vn(_nm, "zh"))
    if _en not in TEKS_PADAT | {"NSCRIPTER", "CIRCUS"}:      # Circus menyimpan huruf Latin sebagai huruf lebar: sudah terbaca
        kasus("latih", f"{_nm} Spanyol", _en, "bahasa_lain")(buat_vn(_nm, "es"))
    kasus("latih", f"{_nm} sehat", _en, "sehat")(buat_vn(_nm, "ja"))


# ================================================================ UJI (disisihkan; tidak dilihat rincinya saat memperbaiki)
@kasus("uji", "atribut tanpa kutip", "TYRANO", "tag_teks")
def _(g):
    t = kal("ja", 150, 6)
    g_tyrano(g, tambah="".join(f"@telop_center body={x} time=1200\n" for x in t))
    return t, ["1200"], kal("ja", 0, 30)


@kasus("uji", "dua macro berbeda, Spanyol", "TYRANO", "tag_teks")
def _(g):
    a, b = kal("es", 8, 4), kal("es", 14, 4)
    g_tyrano(g, "es", tambah="".join(f"[achievement id=a{i} caption='{x}']\n" for i, x in enumerate(a)) + "".join(f'[sms from="Ana" line="{x}"]\n' for x in b))
    return a + b, ["Ana"], kal("es", 0, 30)


@kasus("uji", "csv tips", "TYRANO", "berkas_teks")
def _(g):
    t = kal("ja", 150, 9)
    g_tyrano(g, tambah='[loadcsv file="tips.csv"]\n', lain={"data/others/tips.csv": "no,midashi,honbun\n" + "".join(f'{i},項目{i},"{x}"\n' for i, x in enumerate(t))})
    return t, [], kal("ja", 0, 30)


@kasus("uji", "sehat plugin besar", "TYRANO", "sehat")
def _(g):
    g_tyrano(g, "en", tambah='[glink_config margin="Auto Center Box" color="Light Blue Gray"]\n[tween_def name="Bounce In Slowly" to="Left Top Corner"]\n',
             lain={"tyrano/plugins/kag/kag.js": "// " + kal("en", 60), "data/others/credits_license.txt": "\n".join(kal("en", 60, 8))})
    return kal("en", 0, 30), ["Auto Center Box", "Light Blue Gray", kal("en", 61)]


@kasus("uji", "naskah Korea cp949", "KIRIKIRI", "enkoding")
def _(g):
    g_kiri(g, "ko", enc="cp949")
    return kal("ko", 0, 30), []


@kasus("uji", "naskah .sc di xp3", "KIRIKIRI", "ks_ekstensi")
def _(g):
    t = kal("ja", 150, 24)
    g_kiri(g, n=4, arsip=True, lain={"scenario/02.sc": ks_dialog("ja", 150, 24)})
    return t, [], kal("ja", 0, 4)


@kasus("uji", "macro di xp3", "KIRIKIRI", "tag_teks")
def _(g):
    t = kal("ja", 150, 5)
    g_kiri(g, arsip=True, tambah="".join(f'[infomsg serif="{x}" face="smile"]\r\n' for x in t))
    return t, ["smile"], kal("ja", 0, 30)


@kasus("uji", "teks di iscript", "KIRIKIRI", "kode_iscript", False)
def _(g):
    g_kiri(g, n=4, tambah="[iscript]\r\n" + "".join(f'f.msg{i} = "{x}";\r\n' for i, x in enumerate(kal("ja", 150, 6))) + "[endscript]\r\n")
    return kal("ja", 0, 4), []


@kasus("uji", "notetag penutup", "MZ", "note_teks")
def _(g):
    t = kal("en", 150, 5)
    g_mv(g, True, "en", items=[{"id": i + 1, "name": f"Potion {i}", "description": kal("en", 60 + i), "note": f"<Flavor Text>\n{x}\n</Flavor Text>\n<Boost Fire: 2>"} for i, x in enumerate(t)])
    return t, ["2"], kal("en", 0, 30)


@kasus("uji", "argumen plugin dua perintah", "MZ", "arg_plugin")
def _(g):
    a, b = kal("ja", 150, 4), kal("ja", 156, 4)
    g_mv(g, True, cmds=[mv_cmd(357, ["LogWin", "add", "", {"line": x, "se": "Bell1"}]) for x in a] + [mv_cmd(357, ["Toast", "push", "", {"caption": x, "pos": "Upper Right Side"}]) for x in b])
    return a + b, ["Bell1", "Upper Right Side"], kal("ja", 0, 30)


@kasus("uji", "teks csv di www", "MV", "berkas_teks")
def _(g):
    t = kal("en", 150, 10)
    g_mv(g, False, "en", www=True, lain={"data/dictionary.csv": "key\ttext\n" + "".join(f"k{i}\t{x}\n" for i, x in enumerate(t)), "js/plugins/Dic.js": 'load("data/dictionary.csv")'})
    return t, ["k1"], kal("en", 0, 30)


@kasus("uji", "peta hilang banyak", "MZ", "berkas_hilang", False)
def _(g):
    g_mv(g, True, "en", peta_hilang=20)
    return kal("en", 0, 30), []


@kasus("uji", "sehat plugin Visu", "MZ", "sehat")
def _(g):
    g_mv(g, True, "en", items=[{"id": i + 1, "name": f"Blade {i}", "description": kal("en", 60 + i), "note": f"<Class Restriction: Sun Knight, Moon Knight>\n<Equip Sound: Sword Draw Loud>\n<JS Pre-Apply>\nconst user = this.subject();\n</JS Pre-Apply>"} for i in range(6)],
         cmds=[mv_cmd(357, ["Camera", "focus", "", {"target": "This Event", "easing": "Ease In Out Quad"}])])
    return kal("en", 0, 30), ["Sun Knight, Moon Knight", "Sword Draw Loud", "Ease In Out Quad", "const user = this.subject();"]


@kasus("uji", "notetag satu baris VX", "RGSS", "note_teks")
def _(g):
    t = kal("ja", 150, 5)
    g_rgss(g, "VX", catatan=[f"<図鑑説明:{x}>\n<掲載順:{i}>" for i, x in enumerate(t)])
    return t, ["0", "1"], kal("ja", 0, 30)


@kasus("uji", "naskah csv", "RGSS", "berkas_teks")
def _(g):
    t = kal("en", 150, 10)
    g_rgss(g, "VXAce", "en", lain={"Data/Dialogue/scene_01.csv": "id,actor,message\n" + "".join(f"{i},Mira,{x}\n" for i, x in enumerate(t))})
    return t, [], kal("en", 0, 30)


@kasus("uji", "sehat XP", "RGSS", "sehat")
def _(g):
    g_rgss(g, "XP", "en", lain={"Manual.txt": "\n".join(kal("en", 60, 8)), "Fonts/OFL-License.txt": "\n".join(kal("en", 70, 8))})
    return kal("en", 0, 30), [kal("en", 60), kal("en", 70)]


@kasus("uji", "define + daftar tips", "RENPY", "rpy_fungsi")
def _(g):
    t = kal("ja", 150, 6)
    g_renpy(g, "ja", tambah="\ndefine loading_tips = [\n" + "".join(f'    "{x}",\n' for x in t) + "]\n")
    return t, [], kal("ja", 0, 30)


@kasus("uji", "argumen bernama + tag", "RENPY", "rpy_fungsi")
def _(g):
    t = [x[:-1] + " {b}now{/b}" + x[-1] for x in kal("en", 150, 5)]
    g_renpy(g, tambah="\n    " + "\n    ".join(f'$ show_hint(title="hint_{i}", message="{x}")' for i, x in enumerate(t)) + "\n    return\n")
    return t, ["hint_0"], kal("en", 0, 30)


@kasus("uji", "teks bervariabel di kode", "RENPY", "variabel", False)
def _(g):
    g_renpy(g, n=3, tambah="\n    " + "\n    ".join(f'$ toast("[player], {x}")' for x in kal("en", 150, 6)) + "\n    return\n")
    return kal("en", 0, 3), []


@kasus("uji", "sehat kode panjang", "RENPY", "sehat")
def _(g):
    g_renpy(g, tambah='\ninit python:\n    def set_mode(m):\n        """Change the display mode of the game."""\n        store.mode = m\n    renpy.log("Loaded the first module without errors.")\n    print("Debug output is enabled for this build.")\n    raise_text = {"path": "images/bg room.png", "ease_mode": "Ease in and out"}\n')
    return kal("en", 0, 30), ["Loaded the first module without errors.", "Debug output is enabled for this build.", "Change the display mode of the game.", "Ease in and out"]


@kasus("uji", "resource .tres kamus", "GODOT", "gd_properti")
def _(g):
    t = kal("ja", 150, 6)
    g_godot(g, "ja", tambah={"data/quests.tres": '[gd_resource type="Resource" format=2]\n\n[resource]\nscript = ExtResource( 1 )\n' + "".join(f'step_{c} = "{x}"\n' for c, x in zip("abcdef", t))})
    return t, [], kal("ja", 0, 20)


@kasus("uji", "json bersarang", "GODOT", "berkas_teks")
def _(g):
    t = kal("en", 150, 9)
    g_godot(g, tambah={"story/intro.json": J({"nodes": {f"n{i}": {"line_en": x, "next": f"n{i+1}", "sfx": "soft bell ring"} for i, x in enumerate(t)}}), "scripts/a.gd": 'extends Node\nconst P = "res://story/intro.json"\n'})
    return t, ["n1", "soft bell ring"], kal("en", 0, 20)


@kasus("uji", "sehat 2", "GODOT", "sehat")
def _(g):
    g_godot(g, "ja", tambah={"scripts/p.gd": 'extends Node\nconst GROUP = "Enemy Units Group"\nfunc a():\n\tprint("Something went wrong here.")\n\tpush_error("The save file could not be opened.")\n', "addons/x/readme.md.txt": "\n".join(kal("en", 60, 6))})
    return kal("ja", 0, 20), ["Enemy Units Group", "Something went wrong here.", "The save file could not be opened.", kal("en", 60)]


@kasus("uji", "dua perintah buatan", "NSCRIPTER", "ns_perintah")
def _(g):
    a, b = kal("ja", 150, 4), kal("ja", 156, 3)
    g_ns(g, kepala="defsub d_msg\ndefsub shirase", isi="\n".join(f'd_msg {i},"{x}"' for i, x in enumerate(a)) + "\n" + "\n".join(f'shirase "{x}","icon{i}.png"' for i, x in enumerate(b)))
    return a + b, ["icon0.png"], kal("ja", 0, 30)


@kasus("uji", "naskah Korea", "NSCRIPTER", "enkoding")
def _(g):
    g_ns(g, "ko", enc="cp949")
    return kal("ko", 0, 30), []


@kasus("uji", "tag bahasa ja di tabel", "ARTEMIS", "art_tag")
def _(g):
    t = kal("ja", 150, 4)
    g_art(g, tag='{"cutin", ja={' + ", ".join(f'"{x}"' for x in t) + '}, file="ci01"},')
    return t, ["ci01"], kal("ja", 0, 20)


@kasus("uji", "ini lepas di pfs", "ARTEMIS", "berkas_teks")
def _(g):
    t = kal("ja", 150, 8)
    g_art(g, lain={"system/message.ini": "[msg]\n" + "".join(f"msg{i:02d} = {x}\n" for i, x in enumerate(t))})
    return t, [], kal("ja", 0, 20)


@kasus("uji", "set variabel cerita", "TWINE", "tw_makro")
def _(g):
    t = kal("en", 150, 5)
    g_twine(g, isi="\n".join(f'<<set $note{i} to "{x}">>' for i, x in enumerate(t)))
    return t, [], kal("en", 0, 20)


@kasus("uji", "makro dialog tiga argumen", "TWINE", "tw_makro")
def _(g):
    t = kal("es", 8, 5)
    g_twine(g, "es", isi="\n".join(f'<<speak "ana" happy "{x}">>' for x in t))
    return t, ["ana"], kal("es", 0, 20)


@kasus("uji", "penanda gaya lama", "GAMEMAKER", "gm_longgar")
def _(g):
    t = [f"* {x[:-1]}{{name}}^2; ok?{x[-1]}/%%" for x in kal("en", 150, 5)]
    g_gm(g, t + ["draw_text(x, y, \"hp\");", "for (var i = 0; i < 4; i++) { a[i] = 0; }"])
    return t, ["draw_text(x, y, \"hp\");", "for (var i = 0; i < 4; i++) { a[i] = 0; }"], kal("en", 0, 20)


@kasus("uji", "ini bahasa", "GAMEMAKER", "berkas_teks")
def _(g):
    t = kal("ja", 150, 10)
    g_gm(g, ["strings_ja.ini"], bhs="ja", lain={"strings_ja.ini": "[text]\r\n" + "".join(f'line{i}="{x}"\r\n' for i, x in enumerate(t))})
    return t, [], kal("ja", 0, 20)


@kasus("uji", "asal hanya separuh", "UNREAL", "ue_bahasa")
def _(g):
    t = kal("ko", 0, 20)
    g_ue(g, {"ja": [(f"D{i}", kal("ja", i) if i < 6 else "") for i in range(20)], "ko": [(f"D{i}", x) for i, x in enumerate(t)]}, asli="ja")
    return t, []


@kasus("uji", "sehat 2", "UNREAL", "sehat")
def _(g):
    g_ue(g, {"en": [(f"D{i}", x) for i, x in enumerate(kal("en", 0, 15))]}, {"Game/Content/Data/Input.csv": "Key,Binding\n" + "".join(f"Act{i},Left Mouse Button\n" for i in range(9))})
    return kal("en", 0, 15), ["Left Mouse Button"]


for _nm, _en in VN_BINER.items():
    for _v, _sb in (("ko", "enkoding"), ("en", "bahasa_lain"), ("ru", "bahasa_lain")):
        if _en != "NSCRIPTER" and _en not in TEKS_PADAT | {"CIRCUS"}:
            kasus("uji", f"{_nm} {_v}", _en, ("enkoding" if _v == "ko" and _en == "RM2K" else "bahasa_lain") if _en in TAHU_ENKODING else _sb)(buat_vn(_nm, _v))


# ================================================================ AKHIR (kelompok sisihan kedua, dibuat sebelum rincian
# kelompok 'uji' dibuka; hanya dipakai untuk angka penutup)
@kasus("akhir", "tag kutip tunggal campur", "TYRANO", "tag_teks")
def _(g):
    t = kal("ja", 300, 7)
    g_tyrano(g, tambah="".join(f"[cg_unlock id=cg{i} hint='{x}' thumb=\"t{i}.png\"]\n" for i, x in enumerate(t)))
    return t, ["t0.png", "cg0"], kal("ja", 0, 60)


@kasus("akhir", "tag bahasa Mandarin", "TYRANO", "tag_teks")
def _(g):
    t = kal("zh", 300, 6)
    g_tyrano(g, "zh", tambah="".join(f'[bubble txt="{x}" pos=left]\n' for x in t))
    return t, ["left"], kal("zh", 0, 60)


@kasus("akhir", "skrip bab di subfolder luar", "TYRANO", "ks_luar")
def _(g):
    t = kal("en", 300, 10)
    g_tyrano(g, "en", lain={"data/dlc/episode2/main.ks": ks_dialog("en", 300, 10)})
    return t, [], kal("en", 0, 60)


@kasus("akhir", "sehat eval dan ptext", "TYRANO", "sehat")
def _(g):
    g_tyrano(g, tambah='[kanim name="chara" keyframe="ゆれるアニメ" time=600]\n[filter blur="Soft Light Focus"]\n[trace exp="f.x"]\n[layopt layer=message0 visible=true]\n', lain={"data/others/memo_kaihatsu.txt": "TODO\n" + kal("ja", 300)})
    return kal("ja", 0, 60), ["ゆれるアニメ", "Soft Light Focus"]


@kasus("akhir", "tag Rusia UTF-8", "KIRIKIRI", "tag_teks")
def _(g):
    t = kal("ru", 300, 6)
    g_kiri(g, "ru", enc="utf-8", tambah="".join(f'@toast caption="{x}" icon=bell\r\n' for x in t))
    return t, ["bell"], kal("ru", 0, 60)


@kasus("akhir", "naskah GBK di xp3", "KIRIKIRI", "enkoding")
def _(g):
    g_kiri(g, "zh", enc="gbk", arsip=True, a=20)
    return kal("zh", 20, 60), []


@kasus("akhir", "txt pesan sistem", "KIRIKIRI", "berkas_teks")
def _(g):
    t = kal("ja", 300, 10)
    g_kiri(g, arsip=True, lain={"data/tips.txt": "\r\n".join(t), "system/tips.tjs": 'var tips = [].load("tips.txt");'})
    return t, [], kal("ja", 0, 60)


@kasus("akhir", "sehat plugin tjs", "KIRIKIRI", "sehat")
def _(g):
    g_kiri(g, "en", enc="utf-8", tambah='[trans method=universal rule="Circle Wipe Slow"]\r\n[wse buf=0]\r\n[bgmopt gvolume=80]\r\n', lain={"system/Config.tjs": ';title = "Hill";\r\n// ' + kal("en", 300)})
    return kal("en", 0, 60), ["Circle Wipe Slow"]


@kasus("akhir", "notetag beberapa baris", "MV", "note_teks")
def _(g):
    t = [a + "\n" + b for a, b in zip(kal("ja", 300, 4), kal("ja", 310, 4))]
    g_mv(g, items=[{"id": i + 1, "name": f"剣{i}", "description": "", "note": f"<Story>\n{x}\n</Story>\n<Sell: 20>"} for i, x in enumerate(t)])
    return t, ["20"], kal("ja", 0, 30)


@kasus("akhir", "argumen larik struct", "MZ", "arg_plugin")
def _(g):
    t = kal("en", 300, 6)
    g_mv(g, True, "en", cmds=[mv_cmd(357, ["Journal", "write", "", {"entries": J([J({"note": x, "tag": "main quest line"})])}]) for x in t])
    return t, ["main quest line"], kal("en", 0, 30)


@kasus("akhir", "json teks plugin bahasa", "MZ", "berkas_teks")
def _(g):
    t = kal("en", 300, 9)
    g_mv(g, True, "en", lain={"data/Texts/strings.json": J({"intro": t[0], "bridge": t[1], "camp": t[2], "deck": t[3], "east": t[4], "farm": t[5], "gate": t[6], "hall": t[7], "inn": t[8]})})
    return t, [], kal("en", 0, 30)


@kasus("akhir", "sehat MZ inti", "MZ", "sehat")
def _(g):
    g_mv(g, True, cmds=[mv_cmd(357, ["Weather", "set", "", {"type": "Heavy Rain Storm", "power": "5", "note": ""}])], items=[{"id": i + 1, "name": f"石{i}", "description": kal("ja", 80 + i), "note": f"<Element: Fire, Water>\n<Learn Skill: {i}>\n<Animation Name: Star Burst Blue>"} for i in range(5)], lain={"data/build.json": J({"tool": "RPG Maker MZ Deploy Tool", "date": "2020"})})
    return kal("ja", 0, 30), ["Fire, Water", "Star Burst Blue", "Heavy Rain Storm", "RPG Maker MZ Deploy Tool"]


@kasus("akhir", "peta hilang", "RGSS", "berkas_hilang", False)
def _(g):
    g_rgss(g, "VXAce", "en", peta_hilang=12)
    return kal("en", 0, 30), []


@kasus("akhir", "notetag XP tanpa note, teks ini", "RGSS", "berkas_teks")
def _(g):
    t = kal("ja", 300, 9)
    g_rgss(g, "XP", lain={"Text/messages.ini": "[msg]\r\n" + "".join(f"m{i}={x}\r\n" for i, x in enumerate(t))})
    return t, [], kal("ja", 0, 30)


@kasus("akhir", "notetag Ace Inggris", "RGSS", "note_teks")
def _(g):
    t = kal("en", 300, 6)
    g_rgss(g, "VXAce", "en", catatan=[f"<Lore Text: {x}>\n<Color: Dark Red Tint>" for x in t])
    return t, ["Dark Red Tint"], kal("en", 0, 30)


@kasus("akhir", "sehat VX", "RGSS", "sehat")
def _(g):
    g_rgss(g, "VX", catatan=["<攻撃回数:2>", "<属性:炎>\n<アイコン:12>", "<コモンイベント:3>"], lain={"更新履歴.txt": "\r\n".join(kal("ja", 300, 8))})
    return kal("ja", 0, 30), ["炎", kal("ja", 300)]


@kasus("akhir", "kelas buatan game", "RENPY", "rpy_fungsi")
def _(g):
    t = kal("en", 300, 6)
    g_renpy(g, tambah="\ninit python:\n    class Quest(object):\n        pass\n    quests = []\n" + "".join(f'    quests.append(Quest("q_{i}", "{x}"))\n' for i, x in enumerate(t)))
    return t, ["q_0"], kal("en", 0, 30)


@kasus("akhir", "variabel panjang berurutan", "RENPY", "rpy_fungsi")
def _(g):
    t = kal("es", 0, 7)
    g_renpy(g, "es", n=30, a=20, tambah="\n" + "".join(f'default diary_{c} = "{x}"\n' for c, x in zip("abcdefg", t)))
    return t, [], kal("es", 20, 30)


@kasus("akhir", "csv di folder game", "RENPY", "berkas_teks")
def _(g):
    t = kal("ja", 300, 9)
    g_renpy(g, "ja", tambah='\ninit python:\n    f = renpy.file("table/tips.csv")\n', lain={"game/table/tips.csv": "no,text\n" + "".join(f"{i},{x}\n" for i, x in enumerate(t))})
    return t, [], kal("ja", 0, 30)


@kasus("akhir", "sehat layar bawaan", "RENPY", "sehat")
def _(g):
    g_renpy(g, "ja", tambah='\nscreen say(who, what):\n    style_prefix "say"\n    window:\n        id "window"\ninit python:\n    config.keymap["toggle skip mode"] = ["K_TAB"]\n    build.classify("game/**.rpy", None)\n    build.documentation("*.html and other files")\n')
    return kal("ja", 0, 30), ["toggle skip mode", "*.html and other files"]


@kasus("akhir", "ekspor var Godot", "GODOT", "gd_properti")
def _(g):
    t = kal("en", 300, 6)
    g_godot(g, tambah={"scripts/tut.gd": "extends Control\n\nfunc start():\n" + "".join(f'\tqueue_hint("{x}", {i})\n' for i, x in enumerate(t)) + '\tplay_sfx("Paper Turn Soft")\n'})
    return t, ["Paper Turn Soft"], kal("en", 0, 20)


@kasus("akhir", "yarn", "GODOT", "berkas_teks")
def _(g):
    t = kal("en", 300, 9)
    g_godot(g, tambah={"dialogue/town.yarn": "title: Town\ntags:\n---\n" + "\n".join(f"Mira: {x}" for x in t) + "\n===\n", "s/d.gd": 'extends Node\nvar y = "res://dialogue/town.yarn"\n'})
    return t, [], kal("en", 0, 20)


@kasus("akhir", "sehat tema", "GODOT", "sehat")
def _(g):
    g_godot(g, tambah={"theme/a.tres": '[gd_resource type="Theme" format=2]\n\n[resource]\nresource_name = "Main Menu Theme Dark"\nstyle_note = "Rounded Corner Box"\n', "scripts/q.gd": 'extends Node\nvar table = "player save slots"\nfunc x():\n\tdb.query("SELECT name FROM slots WHERE id = 3;")\n'})
    return kal("en", 0, 20), ["Main Menu Theme Dark", "Rounded Corner Box", "player save slots", "SELECT name FROM slots WHERE id = 3;"]


@kasus("akhir", "perintah judul bab", "NSCRIPTER", "ns_perintah")
def _(g):
    t = kal("ja", 300, 6)
    g_ns(g, kepala="defsub chapname", isi="\n".join(f'chapname {i},"第{i}話　{x}"' for i, x in enumerate(t)))
    return [f"第{i}話　{x}" for i, x in enumerate(t)], [], kal("ja", 0, 30)


@kasus("akhir", "skrip dat Mandarin", "NSCRIPTER", "enkoding")
def _(g):
    b = ["*define", "game", "*start"] + [x + "\\" for x in kal("zh", 0, 30)] + ["end", ""]
    tulis(g, "nscript.dat", bytes(c ^ 0x84 for c in "\r\n".join(b).encode("gbk")))
    return kal("zh", 0, 30), []


@kasus("akhir", "sehat numalias", "NSCRIPTER", "sehat")
def _(g):
    g_ns(g, kepala='numalias 春フラグ,20\neffect 10,18,300,"mask\\丸.bmp"\ndefsub playvo', isi='playvo "声\\春\\0012.ogg"\nsaveon\nmov %1,3')
    return kal("ja", 0, 30), ["mask\\丸.bmp", "声\\春\\0012.ogg"]


@kasus("akhir", "tag catatan harian", "ARTEMIS", "art_tag")
def _(g):
    t = kal("en", 300, 5)
    g_art(g, "en", tag="\n".join(f'{{"diary", body="{x}", stamp="d{i}"}},' for i, x in enumerate(t)))
    return t, ["d1"], kal("en", 0, 20)


@kasus("akhir", "tabel lua di pfs", "ARTEMIS", "berkas_teks")
def _(g):
    t = kal("ja", 300, 8)
    g_art(g, lain={"system/help.tbl": "".join(f'help{i:02d} = "{x}",\n' for i, x in enumerate(t)), "system/h.lua": 'include("system/help.tbl")'})
    return t, [], kal("ja", 0, 20)


@kasus("akhir", "harlowe print", "TWINE", "tw_makro")
def _(g):
    t = kal("en", 300, 5)
    g_twine(g, isi="\n".join(f'(notify: "{x}")' for x in t), fmt="Harlowe", ver="3.2.1")
    return t, [], kal("en", 0, 20)


@kasus("akhir", "makro kutip tunggal", "TWINE", "tw_makro")
def _(g):
    t = kal("en", 320, 5)
    g_twine(g, isi="\n".join(f"<<thought '{x}'>>" for x in t))
    return t, [], kal("en", 0, 20)


@kasus("akhir", "sehat Harlowe", "TWINE", "sehat")
def _(g):
    g_twine(g, isi='(set: $mood to "calm")\n(background: "deep blue")\n(font: "Fira Sans Book")\n(if: $a is "north gate")[ok then.]', fmt="Harlowe", ver="3.3.0")
    return kal("en", 0, 20), ["deep blue", "Fira Sans Book", "north gate"]


@kasus("akhir", "kode tag sudut", "GAMEMAKER", "gm_longgar")
def _(g):
    t = [f"<wave>{x[:-1]}</wave>, {{0}} = friend; right?" for x in kal("en", 300, 6)]
    g_gm(g, t + ["instance_create(x, y, obj_a);", "vec4 col = texture2D(s, v);"])
    return t, ["instance_create(x, y, obj_a);", "vec4 col = texture2D(s, v);"], kal("en", 0, 20)


@kasus("akhir", "txt cerita", "GAMEMAKER", "berkas_teks")
def _(g):
    t = kal("en", 300, 12)
    g_gm(g, ["story.txt"], lain={"story.txt": "\r\n".join(t)})
    return t, [], kal("en", 0, 20)


@kasus("akhir", "sehat ini & csv angka", "GAMEMAKER", "sehat")
def _(g):
    g_gm(g, ["hp: ", "%s/%s", "ds_map_destroy(m); exit;"], lain={"balance.csv": "enemy,hp,atk\nslime,10,2\nbat big,12,3\nold golem,40,9\n", "credits.txt": "Code by Someone\nMusic by Someone Else\n"})
    return kal("en", 0, 20), ["bat big", "ds_map_destroy(m); exit;"]


@kasus("akhir", "budaya zh lengkap", "UNREAL", "ue_bahasa")
def _(g):
    t = kal("zh", 0, 18)
    g_ue(g, {"en": [(f"D{i}", kal("en", i) if i < 4 else "") for i in range(18)], "zh-Hans": [(f"D{i}", x) for i, x in enumerate(t)]})
    return t, []


@kasus("akhir", "sehat tiga budaya", "UNREAL", "sehat")
def _(g):
    g_ue(g, {"en": [(f"D{i}", x) for i, x in enumerate(kal("en", 0, 15))], "ko": [(f"D{i}", x) for i, x in enumerate(kal("ko", 0, 12))], "zh-Hans": [(f"D{i}", "") for i in range(15)]}, {"Game/Content/Data/Weapons.csv": "Name,Damage,Mesh\n" + "".join(f"Row{i},{i},Iron Sword Mesh\n" for i in range(9))})
    return kal("en", 0, 15), ["Iron Sword Mesh"]


for _nm, _en in VN_BINER.items():
    if _en not in TEKS_PADAT | {"NSCRIPTER"}:
        kasus("akhir", f"{_nm} Big5", _en, "sehat" if _en in TAHU_ENKODING else "enkoding")(buat_vn(_nm, "big5"))
