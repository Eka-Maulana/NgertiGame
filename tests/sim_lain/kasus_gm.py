# Kasus simulasi GameMaker: data.win buatan sendiri dengan bytecode, dari pola kode GML yang umum.
from bangun_lain import GameGM
from sim_kalimat import kal


def v(n):
    return ("v", n)


def dasar(gm, a=0, bhs="en"):
    k = kal(bhs, a, 6)
    gm.aset("SPRT", "spr_player", "spr_door", "sprite12")
    gm.aset("ROOM", "rm_title", "Harbor Room")
    gm.aset("FONT", "fnt_main", "Pixel Operator Regular")
    gm.aset("OBJT", "obj_player", "ObjectShop")
    gm.skrip("gml_Object_obj_title_Draw_0", [
        ("c", "draw_text", 10, 10, "Start"), ("c", "draw_text", 10, 30, "Options"), ("c", "draw_text_color", 10, 50, "Quit", 1, 1, 1, 1, 1),
        ("c", "draw_text", 1, 1, ("+", "Score: ", ("c", "string", v("score")))),
        ("c", "draw_text", 1, 9, ("?", ("==", v("lang"), "jp"), "Continue", "New Game"))],
        ["Start", "Options", "Quit", "Score: ", "Continue", "New Game"], ["jp"])
    gm.skrip("gml_Object_obj_npc_Create_0", [
        ("[]=", "text", 0, k[0]), ("[]=", "text", 1, k[1]), ("[]=", "text", 2, k[2]),
        ("=", "speaker", "Mira"), ("=", "state", "walking home"), ("=", "sound_name", "Door Open"),
        ("c", "show_debug_message", "npc created without a schedule"), ("c", "ini_open", "save data.ini"),
        ("=", "hp", ("c", "ini_read_real", "Player Stats", "Max HP", 10))],
        [k[0], k[1], k[2], "Mira"], ["walking home", "Door Open", "npc created without a schedule", "Player Stats", "Max HP"])
    gm.skrip("gml_Object_obj_npc_Draw_0", [("c", "draw_text", 1, 1, ("ar", "text", 0)), ("c", "draw_text", 1, 1, v("speaker")),
                                           ("if", ("==", v("state"), "walking home"), [("=", "x", 4)])])
    gm.skrip("gml_Script_scr_say", [("[]=", "queue", 0, v("argument0")), ("=", "face", v("argument1"))])
    gm.skrip("gml_Object_obj_box_Draw_64", [("=", "baris", ("ar", "queue", 0)), ("c", "draw_text_ext", 1, 1, v("baris"), 1, 1)])
    gm.skrip("gml_Object_obj_door_Other_10", [("c", "gml_Script_scr_say", k[3], "face happy"), ("c", "gml_Script_scr_say", "Locked.", "face sad"),
                                              ("c", "room_goto", ("c", "asset_get_index", "Harbor Room"))],
             [k[3], "Locked."], ["face happy", "face sad"])
    return gm


@kasus("GM", "latih", "gms1-dasar")
def _(g):
    return dasar(GameGM(16)).hasil(g)


@kasus("GM", "latih", "gms23-jepang")
def _(g):
    gm = dasar(GameGM(17, True), 3, "ja")
    gm.skrip("gml_GlobalScript_menu", [("=", "items", ("c", "@@NewGMLArray@@", "はじめから", "つづきから", "終了")), ("=", "mode", "待機")],
             ["はじめから", "つづきから", "終了"], ["待機"])
    gm.skrip("gml_Object_menu_Draw_0", [("c", "draw_text", 1, 1, ("ar", "items", 0)), ("if", ("==", v("mode"), "待機"), [])])
    return gm.hasil(g)


@kasus("GM", "latih", "gms1-ds-dan-switch")
def _(g):
    gm = dasar(GameGM(15), 6)
    k = kal("en", 12, 5)
    gm.skrip("gml_Script_scr_quest", [
        ("=", "quests", ("c", "ds_map_create")),
        ("c", "ds_map_add", v("quests"), "title", "Lost cat"), ("c", "ds_map_add", v("quests"), "description", k[0]),
        ("c", "ds_map_add", v("quests"), "sprite", "Cat Portrait"),
        ("=", "log_list", ("c", "ds_list_create")), ("c", "ds_list_add", v("log_list"), k[1]), ("c", "ds_list_add", v("log_list"), "Autumn"),
        ("switch", v("command"), [("open shop", [("c", "show_message", k[2])]), ("close shop", [("c", "show_message", "Goodbye!")])]),
        ("ret", k[3])], ["Lost cat", k[0], k[1], k[2], "Goodbye!", k[3], "Autumn"], ["Cat Portrait", "open shop", "close shop"])
    gm.c.netral += ["title", "description", "sprite"]
    gm.skrip("gml_Object_obj_log_Draw_0", [("c", "draw_text", 1, 1, ("c", "ds_list_find_value", v("log_list"), 0)), ("c", "draw_text", 1, 1, ("c", "gml_Script_scr_quest"))])
    return gm.hasil(g)


@kasus("GM", "latih", "gms2-kode-warna")
def _(g):
    gm = dasar(GameGM(17), 9)
    t = ["\\YHey!\\W You found the \\Rred key\\W./%%", "* Do you want to rest?&* It costs 5 gold.^1/", "[c_red]Danger[/c] ahead!", "HP {0}/{1}", "[shake]Boo[/shake]"]
    gm.skrip("gml_Object_obj_a_Create_0", [("[]=", "msg", i, x) for i, x in enumerate(t)], t[:3] + [t[4]])
    gm.c.netral.append(t[3])
    gm.skrip("gml_Object_obj_a_Draw_0", [("c", "draw_text", 1, 1, ("ar", "msg", 0))])
    return gm.hasil(g)


@kasus("GM", "latih", "gms2-yyc")
def _(g):
    gm = dasar(GameGM(17), 2)
    gm.c.netral += gm.c.salah
    gm.c.salah = []
    pendek = ["Start", "Options", "Quit", "Continue", "Mira"]
    gm.c.benar = [x for x in gm.c.benar if x not in pendek]
    gm.c.netral += pendek
    return gm.hasil(g, yyc=True)


@kasus("GM", "latih", "gms2-file-lepas")
def _(g):
    """Teks di file lampiran (json bahasa, csv, txt) di sebelah data.win."""
    import json
    gm = dasar(GameGM(17), 4)
    k = kal("en", 17, 7)
    gm.lepas["lang/en.json"] = json.dumps({"obj_npc_1": k[0], "obj_npc_2": k[1], "menu_start": "Begin", "date": "2020"}, indent=1)
    gm.lepas["dialog.csv"] = f'id,speaker,text\nd1,Mira,"{k[2]}"\nd2,Fisher,"{k[3]}"\n'
    gm.lepas["story/intro.txt"] = f"{k[4]}\n{k[5]}\n{k[6]}\n"
    gm.skrip("gml_Object_obj_muat_Create_0", [("=", "f", ("c", "file_text_open_read", x)) for x in ("dialog.csv", "intro.txt")])
    gm.lepas["options.ini"] = "[Windows]\nUseNewAudio=True\nCreate Texture On Demand=0\n"
    gm.c.t(k, "Begin")
    gm.c.netral += ["Mira", "Fisher"]
    gm.c.k("obj_npc_1", "Create Texture On Demand")
    return gm.hasil(g)


@kasus("GM", "latih", "gms2-terkunci")
def _(g):
    gm = dasar(GameGM(17))
    gm.c.benar, gm.c.salah = [], []
    gm.lepas["readme.txt"] = "Thank you for playing this small harbor game.\n"
    gm.c.netral.append("Thank you for playing this small harbor game.")
    return gm.hasil(g, acak=True, terkunci=["data.win"])


# ---------------------------------------------------------------- sisihan
@kasus("GM", "sisihan", "gms1-toko-dan-inventori")
def _(g):
    gm = GameGM(16)
    k = kal("en", 30, 8)
    gm.aset("SPRT", "spr_shop_keeper", "Sprite Sheet 1")
    gm.aset("SOND", "snd_buy", "Buy Sound")
    gm.aset("ROOM", "rm_shop")
    gm.aset("FONT", "fnt_dialog", "Arial Black")
    gm.skrip("gml_Script_item_create", [("[]=", "item_name", 0, v("argument0")), ("[]=", "item_desc", 0, v("argument1")), ("[]=", "item_spr", 0, v("argument2"))])
    gm.skrip("gml_Object_obj_ctrl_Create_0", [
        ("c", "item_create", "Rope", k[0], "Item Rope"), ("c", "item_create", "Glass Bottle", k[1], "Item Bottle"),
        ("c", "item_create", "Lamp", k[2], "Item Lamp"), ("=", "greeting", ("c", "choose", "Welcome!", "Come in!", "Oh, hello")),
        ("=", "weekday", "Monday"), ("=", "control scheme", "Arrow Keys")],
        ["Rope", "Glass Bottle", "Lamp", k[0], k[1], k[2], "Welcome!", "Come in!", "Oh, hello", "Monday"], ["Item Rope", "Item Bottle", "Item Lamp"])
    gm.c.netral.append("Arrow Keys")
    gm.skrip("gml_Object_obj_ctrl_Draw_64", [
        ("c", "draw_text", 1, 1, ("ar", "item_name", 0)), ("c", "draw_text_ext_color", 1, 1, ("ar", "item_desc", 0), 1, 1, 1, 1, 1, 1, 1),
        ("c", "draw_sprite", ("c", "asset_get_index", ("ar", "item_spr", 0)), 0, 1, 1),
        ("c", "draw_text_transformed", 1, 1, ("+", ("+", "Day: ", v("weekday")), ("+", " - ", ("c", "string_upper", v("greeting")))), 1, 1, 0),
        ("if", ("==", v("weekday"), "Monday"), [("c", "draw_text", 1, 1, "Closed today")])], ["Day: ", "Closed today"])
    gm.skrip("gml_Object_obj_ctrl_Other_62", [
        ("c", "http_get", "https://example.org/a b"), ("c", "steam_set_achievement", "First Purchase"), ("c", "show_debug_message", ("+", "Loaded shop with ", k[3])),
        ("c", "buffer_write", 1, 2, "Save Header"), ("c", "event_perform", 1, 2)], (), ["First Purchase", "Loaded shop with ", "Save Header", k[3]])
    gm.skrip("gml_Script_talk", [("=", "msg", v("argument0")), ("c", "gml_Script_box_draw", v("msg"))])
    gm.skrip("gml_Script_box_draw", [("c", "draw_text", 1, 1, ("c", "string_copy", v("argument0"), 1, 9))])
    gm.skrip("gml_Object_obj_ctrl_Alarm_0", [("c", "gml_Script_talk", k[4]), ("c", "gml_Script_talk", "Thanks!"), ("c", "gml_Script_play_anim", "wave hand", 2)],
             [k[4], "Thanks!"], ["wave hand"])
    return gm.hasil(g)


@kasus("GM", "sisihan", "gms23-struct")
def _(g):
    """GMS 2.3: struct (konstruktor anonim) dan array_push, android (game.droid)."""
    gm = GameGM(17, True)
    k = kal("ja", 33, 6)
    gm.aset("SPRT", "spr_顔", "spr_npc")
    for i, (nm, d) in enumerate((("漁師", k[0]), ("旅人", k[1]))):
        gm.skrip(f"gml_Script____struct___{i}_npc_create", [("=", "name", nm), ("=", "dialogue", d), ("=", "sprite", "顔グラ"), ("=", "id_kode", "npc one")],
                 [nm, d], ["顔グラ", "npc one"])
    gm.skrip("gml_GlobalScript_npc_create", [
        ("=", "npcs", ("c", "@@NewGMLArray@@")), ("c", "array_push", v("npcs"), ("c", "@@NewGMLObject@@", 1)),
        ("=", "lines", ("c", "@@NewGMLArray@@")), ("c", "array_push", v("lines"), k[2]), ("c", "array_push", v("lines"), "はい"),
        ("c", "variable_global_set", "窓の状態", "開いた窓"), ("c", "gml_Script_show_popup", "保存しました")], [k[2], "はい", "保存しました"], ["窓の状態"])
    gm.c.netral.append("開いた窓")
    gm.skrip("gml_Object_npc_Draw_0", [("c", "draw_text", 1, 1, ("ar", "lines", 0)), ("c", "draw_text", 1, 1, v("dialogue")), ("c", "draw_text", 1, 1, v("name"))])
    return gm.hasil(g, nama="game.droid")


@kasus("GM", "sisihan", "gms1-jepang-angka")
def _(g):
    gm = GameGM(16)
    k = kal("ja", 40, 5)
    gm.aset("ROOM", "タイトル画面")
    gm.aset("SPRT", "主人公")
    gm.skrip("gml_Object_obj_a_Create_0", [("[]=", "serifu", i, x) for i, x in enumerate(k)] + [("=", "phase", "戦闘中"), ("[]=", "waza", 0, "火の玉")], k + ["火の玉"], ["戦闘中"])
    gm.skrip("gml_Object_obj_a_Step_0", [("switch", v("phase"), [("戦闘中", [("=", "a", 1)]), ("勝利した", [("c", "room_goto", ("c", "asset_get_index", "タイトル画面"))])])], (), ["勝利した"])
    gm.skrip("gml_Object_obj_a_Draw_0", [("c", "draw_text", 1, 1, ("ar", "serifu", 0)), ("c", "draw_text", 1, 1, ("+", ("ar", "waza", 0), "を使った！")),
                                        ("c", "draw_text", 1, 1, ("+", ("+", "残り", ("c", "string", 3)), "回"))], ["を使った！", "残り", "回"])
    return gm.hasil(g)


@kasus("GM", "sisihan", "gms2-terpotong")
def _(g):
    """data.win yang putus di tengah: dijelaskan rusak, tidak disentuh."""
    gm = dasar(GameGM(17))
    gm.c.benar, gm.c.salah = [], []
    h = gm.hasil(g, pesan=[r"data\.win[^\n]*(rusak|terpotong|lengkap)|(rusak|terpotong|lengkap)[^\n]*data\.win"])
    b = open(g + "/data.win", "rb").read()
    open(g + "/data.win", "wb").write(b[:len(b) // 3])
    return h


def _berkas_bahasa(gm, g, berkas, benar, salah):
    """Game yang menyimpan dialognya di file bahasa di samping data.win; hasil Inject dibaca ulang sebagai JSON/CSV biasa."""
    import csv
    import io
    import json
    import os
    h = gm.hasil(g)
    for rel, isi in berkas.items():
        p = os.path.join(g, *rel.split("/"))
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, "wb").write(isi.encode("utf-8"))
    periksa = h["periksa"]

    def f(g, peta, tl_benar):
        r = periksa(g, peta, tl_benar)
        r["rusak"] = [x for x in r["rusak"] if not x.startswith(tuple(f"muncul {rel}/" for rel in berkas))]      # file ini diperiksa sendiri di bawah
        semua = ""
        for rel, isi in berkas.items():
            t = open(os.path.join(g, *rel.split("/")), encoding="utf-8").read()
            if rel.endswith(".json"):
                a, b = json.loads(isi), json.loads(t)
                if list(a) != list(b):
                    r["rusak"].append("kunci berubah: " + rel)
                semua += json.dumps(b, ensure_ascii=False)
            elif rel.endswith(".csv"):
                a, b = list(csv.reader(io.StringIO(isi))), list(csv.reader(io.StringIO(t)))
                if [len(x) for x in a] != [len(x) for x in b] or [x[0] for x in a] != [x[0] for x in b]:
                    r["rusak"].append("tabel berubah: " + rel)
                semua += "\n".join(y for x in b for y in x)
            else:
                semua += t
        ada = {o for o, ts in peta.items() if o in benar and any(x in semua or json.dumps(x, ensure_ascii=False)[1:-1] in semua for x in ts)}
        r["masuk"] = r["masuk"] + len(ada & set(tl_benar))
        r["tl"], r["belum"] = len(tl_benar), [x for x in r.get("belum") or [] if x not in ada]
        return r
    h.update(benar=h["benar"] + benar, salah=h["salah"] + salah, periksa=f)
    return h


@kasus("GM", "latih", "file-bahasa-json")
def _(g):
    import json
    k = kal("en", 200, 20)
    isi = {f"scr_harbor_{i}_0": t for i, t in enumerate(k)}
    return _berkas_bahasa(dasar(GameGM(16)), g, {"lang/lang_en.json": json.dumps(isi, indent=1)}, k, [])


@kasus("GM", "sisihan", "file-bahasa-csv")
def _(g):
    k = kal("en", 230, 14)
    isi = "key,en,icon\n" + "".join(f'dlg_{i},"{t}",spr_face_{i}\n' for i, t in enumerate(k))
    return _berkas_bahasa(dasar(GameGM(17, True), 9), g, {"localization/strings.csv": isi}, k, ["spr_face_3"])
