# Kasus simulasi Godot (dijalankan sim_ekstraksi.py): proyek diekspor Godot asli 3.5-4.7. Kalimat karangan sendiri.
import json as _json
import os
from bangun import Game, K, N, SIAP, T, isi_pck, q  # noqa: F401
from sim_kalimat import kal


def tt(bhs, a, n=1):
    v = kal(bhs, a, n)
    return T(v) if n == 1 else [T(x) for x in v]


def periksa_gd(gm, awal):
    def f(g, peta, tl_benar):
        h = {"tl": len(tl_benar), "masuk": 0, "rusak": []}
        if "daf" not in awal:                               # sebagian terkunci: Godot tanpa kunci tidak bisa menjalankannya
            a, b = awal["isi"], isi_pck(gm.jalur(g))
            semua = b"\n".join(v[0] for v in b.values()).decode("utf-8", "replace")
            for o, ts in peta.items():
                if o in tl_benar and any(t in semua or _json.dumps(t, ensure_ascii=False)[1:-1] in semua for t in ts):
                    h["masuk"] += 1
            for k, v in a.items():
                if k not in b or (v[2] & 1 or k.endswith(".gde")) and b[k][0] != v[0] or v[2] != b[k][2]:
                    h["rusak"].append("berkas terkunci berubah: " + k)
            return h
        try:
            daf, log = gm.jalankan(g)
        except Exception as ex:
            h["rusak"].append(repr(ex)[:900])
            return h
        teks = [x[0] for x in daf]
        pas = set(teks)
        berkas = "\n".join(x for x in teks if len(x) > 60)
        lama = awal["log"]
        h["rusak"] += [x[:200] for x in log.split("\n") if "rror" in x and x not in lama][:5]
        h["rusak"] += [f"tidak termuat: {x[1]}" for x in daf if x[0] == "GAGAL" and x not in awal["daf"]]
        if len(daf) != len(awal["daf"]):
            h["rusak"].append(f"jumlah nilai {len(awal['daf'])} -> {len(daf)}")
        for o, ts in peta.items():
            if o in tl_benar and any(t in pas or t.replace("%d", "3").replace("%s", "Rena").replace("{who}", "Rena") in pas or t in berkas or _json.dumps(t, ensure_ascii=False)[1:-1] in berkas or t.replace('"', '""') in berkas for t in ts):
                h["masuk"] += 1
        # nilai yang bukan teks tampil tidak boleh berubah
        ubah = {t for ts in peta.values() for t in ts}
        for x, y in zip(awal["daf"], daf):
            if x[0] in gm.salah and y[0] != x[0]:
                h["rusak"].append(f"teknis berubah: {x[0]} -> {y[0]}"[:160])
        if gm.bentuk != "zip":
            a, b = awal["isi"], isi_pck(gm.jalur(g))
            if set(a) != set(b):
                h["rusak"].append("daftar berkas berubah")
            import hashlib
            for k, v in b.items():
                if not v[2] & 1 and any(v[1]) and hashlib.md5(v[0]).digest() != v[1]:
                    h["rusak"].append("md5 salah: " + k)
                if k in a and a[k][0] != v[0] and (k.startswith(".godot") or not k.endswith(".cfg")) and k.endswith((".binary", ".cfg", ".import", ".remap", ".bin", ".ctex", ".png")):
                    h["rusak"].append("berubah: " + k)
        return h
    return f


V3, V4, SEMUA = ("3.5", "3.6"), ("4.1", "4.3", "4.5", "4.7"), ("3.5", "3.6", "4.0", "4.1", "4.2", "4.3", "4.4", "4.5", "4.6", "4.7")


def gd(grup, id_, versi, mode=(2,), r_g3=1, **bg):
    def bungkus(fn):
        for v in versi:
            for m in (mode if v >= "4.3" else (r_g3,)):
                def buat(g, fn=fn, v=v, m=m):
                    if not SIAP:
                        return None
                    gm = Game(v, m)
                    r = fn(gm) or {}
                    gm.bangun(g, **bg)
                    awal = {"isi": isi_pck(gm.jalur(g)) if gm.bentuk != "zip" else {}}
                    if not r.get("tertutup"):
                        awal["daf"], awal["log"] = gm.jalankan(g)
                        salah = [x for x in gm.benar if not any(x.replace("%d", "3").replace("%s", "Rena").replace("{who}", "Rena") in y[0] or _json.dumps(x, ensure_ascii=False)[1:-1] in y[0] for y in awal["daf"])]
                        if salah and "SIM_CEK" in __import__("os").environ:
                            print("tak tampil di game asli:", v, salah[:5], awal["log"][-300:])
                    for a in r.get("sesudah", ()):
                        a(g, gm)
                    out = {"benar": gm.benar, "salah": gm.salah, "netral": gm.netral, "periksa": periksa_gd(gm, awal)}
                    out.update({k: r[k] for k in ("pesan",) if k in r})
                    out["terkunci"] = r.get("terkunci", [])
                    if r.get("terkunci_isi"):
                        out["pesan"] = [r"terkunci"]
                    return out
                kasus("GODOT", grup, f"{id_}-{v}" + (f"m{m}" if len(mode) > 1 and v >= "4.3" else ""))(buat)
        return fn
    return bungkus


# ================================================================ latih
@gd("latih", "scene-ui", SEMUA)
def _(g):
    a = tt("en", 0, 6)
    g4 = g.g4
    g.scene("ui/menu.tscn", [
        ("Menu", "Control", None, {}),
        ("Judul", "Label", ".", {"text": T("The Lantern Keeper")}),
        ("Mulai", "Button", ".", {"text": T("Start Game"), "tooltip_text" if g4 else "hint_tooltip": a[0]}),
        ("Lanjut", "Button", ".", {"text": T("Continue")}),
        ("Keluar", "LinkButton", ".", {"text": T("Quit")}),
        ("Cerita", "RichTextLabel", ".", {"bbcode_enabled": True, "text" if g4 else "bbcode_text": T(f"[center]{a[1]}[/center]\n[i]{a[2]}[/i]")}),
        ("Nama", "LineEdit", ".", {"placeholder_text": T("Enter your name")}),
        ("Tanya", "ConfirmationDialog", ".", {"dialog_text": a[3], "title" if g4 else "window_title": T("Leave the village?")}),
        ("Tab", "TabContainer", ".", {}),
        ("Suara", "AudioStreamPlayer", ".", {"bus": K("Master Bus Quiet")}),
        ("Dasar", "Label", ".", {"text": a[4], "theme_type_variation" if g4 else "editor_description": K("Header Large Style")})])
    g.scene("ui/pilih.tscn", [("P", "Control", None, {}),
            ("O", "OptionButton", ".", {"item_count": 3, "popup/item_0/text": T("Easy"), "popup/item_0/id": 0, "popup/item_1/text": T("Normal"), "popup/item_1/id": 1, "popup/item_2/text": T("Very Hard"), "popup/item_2/id": 2}
             if g4 else {"items": [T("Easy"), 0, False, 0, 0, T("Normal"), 0, False, 1, 1, T("Very Hard"), 0, False, 2, 2]})])


NPC = 'extends Node2D\nexport(String) var npc_id = ""\nexport(String) var display_name = ""\nexport(Array) var lines = []\nexport(String) var greeting = ""\nexport(String) var anim_idle = ""\nexport(Dictionary) var data = {}\n'


@gd("latih", "scene-ekspor", ("3.5", "3.6", "4.0", "4.2", "4.4", "4.7"))
def _(g):
    g.gd("npc.gd", NPC)
    a = tt("en", 20, 24)
    for i in range(4):
        b = a[i * 6:i * 6 + 6]
        g.scene(f"map/desa{i}.tscn", [("Desa", "Node2D", None, {}),
                ("Npc", "Node2D", ".", {"npc_id": K(f"villager_{i}"), "display_name": N("Mira"), "lines": b[:3], "greeting": b[3], "anim_idle": K("idle front slow"),
                                        "data": {"prompt": b[4], "next_scene": K(f"res://map/desa{i + 1}.tscn"), "after": b[5], "flag": K("met_villager")}}, "npc.gd"),
                ("Papan", "Label", ".", {"text": T(f"Village {'ABCD'[i]} Gate")})])


BARIS = 'extends Resource\nexport(String) var speaker = ""\nexport(String) var body = ""\nexport(String) var portrait = ""\nexport(Array) var options = []\n'
NASKAH = 'extends Resource\nexport(String) var id = ""\nexport(Array) var entries = []\nexport(String) var chapter_title = ""\nexport(String) var music = ""\n'


@gd("latih", "resource-dialog", ("3.5", "3.6", "4.1", "4.3", "4.5", "4.6", "4.7"))
def _(g):
    g.gd("baris.gd", BARIS)
    g.gd("naskah.gd", NASKAH)
    for k, bhs in ((0, "en"), (1, "en"), (2, "ja")):
        a = tt(bhs, 60 + 12 * k, 12)
        g.res(f"dialog/bab{k}.tres", "naskah.gd", [("baris.gd", dict(speaker=N(("Mira", "Hadi")[i % 2]), body=t, portrait=K("mira smile left"),
              options=[T(("Follow the road", "Stay here tonight", "Ask about the lamp")[(i // 4) % 3]), T(("Say nothing", "Go back", "Open the letter")[(i // 4) % 3])] if i % 4 == 0 and bhs == "en" else [])) for i, t in enumerate(a)],
              id=K(f"chapter_{k}"), entries=[f"@{i}" for i in range(len(a))], chapter_title=T(("The Quiet Harbor", "A Letter at Dawn", "霧の港")[k]), music=K("Harbor Night Theme"))


def _kunci_en(n, a=100):
    return {f"DLG_{i:03d}": [kal("en", a + i), kal("ja", i)] for i in range(n)}


@gd("latih", "tabel-csv", SEMUA)
def _(g):
    d = _kunci_en(16)
    d["MENU_START"], d["MENU_QUIT"] = ["Start Game", "はじめる"], ["Quit", "やめる"]
    g.tabel("lang/teks.csv", ["en", "ja"], d)
    g.benar += [v[0] for v in d.values()]
    g.netral += [v[1] for v in d.values()]
    g.scene("menu.tscn", [("M", "Control", None, {}), ("A", "Button", ".", {"text": K("MENU_START")}), ("B", "Button", ".", {"text": K("MENU_QUIT")}), ("C", "Label", ".", {"text": T("Version for early friends")})])


SKRIP = '''extends Node
signal selesai(nilai)
const PEMBUKA = [
	%s,
	%s,
]
const JALUR = "res://art/lamp.png"
export(String) var hadiah = "old_compass"
var percakapan = {
	"start": {"who": "Mira", "text": %s, "next": "ask"},
	"ask": {"who": "Hadi", "text": %s, "next": "end"},
}
var keadaan = "menunggu tamu"
func _mulai():
	print("mulai cerita babak satu")
	var l = Label.new()
	l.text = %s
	l.name = "Papan Kayu"
	if keadaan == "Lantern Room":
		tampil("Lantern Room")
	add_child(l)
	push_error("gagal memuat cerita babak satu")
	return l
func tampil(isi):
	return isi
func bicara(siapa, isi):
	return [siapa, isi]
func semua_teks():
	var o = []
	o.append(PEMBUKA)
	o.append(percakapan)
	var l = _mulai()
	o.append(l.text)
	l.free()
	o.append(bicara("Mira", %s))
	o.append(bicara("Hadi", %s))
	keadaan = "Lantern Room"
	if keadaan == "Lantern Room":
		o.append(tampil("Lantern Room"))
	var n = 3
	o.append(%s %% n)
	o.append("cek_%%d" %% n)
	o.append(%s if n > 2 else %s)
	match keadaan:
		"Lantern Room":
			o.append(%s)
	return o
'''
SALAH_SKRIP = ["mulai cerita babak satu", "Papan Kayu", "gagal memuat cerita babak satu", "res://art/lamp.png", "old_compass", "ask", "start"]


def skrip_dialog(g, nama, bhs, a):
    t = kal(bhs, a, 11)
    if bhs == "en":
        t[7] = "You have %d candles left."
    else:
        t[7] = "ろうそくは残り%d本です。"
    g.gd(nama, SKRIP % tuple(q(x) for x in t), [x for i, x in enumerate(t) if i != 9], SALAH_SKRIP, muat=True)
    g.netral += ["Mira", "Hadi", "Lantern Room", t[9], "menunggu tamu"]
    g.benar = [x for x in g.benar if x != t[7]] + [t[7].replace("%d", "3")] if False else g.benar


@gd("latih", "skrip", ("3.5", "3.6", "4.0", "4.2", "4.3", "4.4", "4.5", "4.6", "4.7"), mode=(1, 2))
def _(g):
    skrip_dialog(g, "babak1.gd", "en", 140)
    skrip_dialog(g, "babak2.gd", "ja", 30)


@gd("latih", "json-csv-txt", ("3.6", "4.2", "4.5", "4.7"))
def _(g):
    a = tt("en", 200, 40)
    g.file("data/bab1.json", _json.dumps({"scene": "harbor_night", "lines": [{"id": f"h{i}", "who": "Mira", "say": t, "sfx": "door open slow"} for i, t in enumerate(a[:12])]}, indent="\t", ensure_ascii=False), a[:12], ["door open slow", "harbor_night"])
    g.file("data/barang.json", _json.dumps({f"item_{i}": {"name": n, "desc": d, "icon": f"res://icon/{i}.png", "price": i} for i, (n, d) in enumerate(zip(("Copper Lantern", "Old Compass", "Glass Bottle", "Wool Blanket"), a[12:16]))}, ensure_ascii=False), a[12:16] + [T("Copper Lantern"), T("Old Compass"), T("Glass Bottle"), T("Wool Blanket")])
    if g.versi >= "4.4":                                   # csv dengan .import "keep" ikut apa adanya; bentuk teks lain dibaca FileAccess
        g.file("data/tanya.txt", "# bab dua\n" + "".join(f"Mira: {t}\n" if i % 2 else f"Hadi: {t}\n" for i, t in enumerate(a[16:28])), a[16:28])
    g.file("data/petunjuk.dlg", "~ mulai\n" + "".join(f"{t}\n" for t in a[28:40]) + "=> END\n", a[28:40])


@gd("latih", "dialogue-manager", ("4.3", "4.6"))
def _(g):
    a = tt("en", 250, 12)
    s = "~ start\n" + "".join(f"Mira: {t}\n" for t in a[:5]) + f"- {a[5]}\n\tHadi: {a[6]}\n- {a[7]}\n\tMira: {a[8]}\n=> END\n"
    g.file("dialog/a.dialogue", s, a[:9], ["start", "END"])
    s = "join mira (happy) left\n" + "".join(f"mira: {t}\n" for t in a[9:12]) + "[wait time=\"1.0\"]\n"
    g.file("dialog/b.dtl", s, a[9:12])


@gd("latih", "exe-tertanam", ("3.6", "4.3", "4.6"), bentuk="exe")
def _(g):
    a = tt("en", 270, 6)
    g.scene("a.tscn", [("A", "Control", None, {})] + [(f"L{i}", "Label", ".", {"text": t}) for i, t in enumerate(a)])


@gd("latih", "folder-lepas", ("3.6", "4.5"), bentuk="zip")
def _(g):
    a = tt("en", 280, 6)
    g.scene("a.tscn", [("A", "Control", None, {})] + [(f"L{i}", "Label", ".", {"text": t}) for i, t in enumerate(a)])


def _kunci(cara):
    def b(g):
        a = tt("en", 290, 5)
        g.scene("a.tscn", [("A", "Control", None, {})] + [(f"L{i}", "Label", ".", {"text": t}) for i, t in enumerate(a)])
        g.enk = cara
        g.benar, g.netral = [], list(a)
        return {"terkunci": ["Kota.pck"], "tertutup": True}
    return b


gd("latih", "terkunci-daftar", ("4.3", "4.5"))(_kunci("dir"))
gd("latih", "terkunci-isi", ("4.2", "4.6"))(_kunci("isi"))


@gd("latih", "skrip-gde", ("3.6",), r_g3=2)
def _(g):
    """Godot 3: skrip dienkripsi (.gde), isi lain terbuka."""
    g.gd("a.gd", "extends Node\nfunc a():\n\treturn %s\n" % q(kal("en", 300)))
    a = tt("en", 301, 5)
    g.enk = "isi"
    g.scene("a.tscn", [("A", "Control", None, {})] + [(f"L{i}", "Label", ".", {"text": t}) for i, t in enumerate(a)])
    return {"terkunci": ["a.gde"], "tertutup": True}


# ================================================================ sisihan (dipakai menilai, tidak untuk menyetel)
@gd("sisihan", "skrip-vn", ("3.6", "4.1", "4.3", "4.5", "4.7"))
def _(g):
    a = kal("en", 400, 30)
    g4 = g.g4
    aw = "await " if g4 else ""
    g.gd("vn/adegan.gd", "extends Node\nvar catatan = []\nfunc say(who, isi, wajah = \"calm face\"):\n\tcatatan.append([who, isi])\n\treturn isi\nfunc ask(isi, pilihan):\n\tcatatan.append([isi, pilihan])\n\treturn pilihan[0]\n"
         "func bg(nama, cara):\n\tcatatan.append(nama)\nfunc babak():\n\tbg(\"old harbor night\", \"slow fade in\")\n" + "".join(f"\t{aw}say({q(('Mira', 'Hadi')[i % 2])}, {q(t)}" + (', "sad face"' if i % 5 == 0 else "") + ")\n" for i, t in enumerate(a[:12]))
         + f"\tvar r = ask({q(a[12])}, [\"Follow the light\", \"Go back home\"])\n\tif r == \"Follow the light\":\n\t\tsay(\"Mira\", {q(a[13])})\n\telif r == \"Go back home\":\n\t\tsay(\"Mira\", {q(a[14])})\n"
         + f"\tvar nama = \"Rena\"\n\tsay(\"Hadi\", \"Welcome back, \" + nama + \". We kept your room warm.\")\n\tsay(\"Hadi\", \"\"\"{a[15]}\n{a[16]}\"\"\")\n"
         + "func semua_teks():\n\tbabak()\n\tsay(\"\", " + q(a[13]) + ")\n\tsay(\"\", " + q(a[14]) + ")\n\tcatatan.append([\"Follow the light\", \"Go back home\"])\n\treturn catatan\n",
         a[:15] + [f"{a[15]}\n{a[16]}"], ["old harbor night", "slow fade in", "calm face", "sad face"], muat=True)
    g.netral += ["Welcome back, ", ". We kept your room warm.", "Mira", "Hadi", "Rena", "Follow the light", "Go back home"]
    tip = ": Array[String]" if g.versi >= "4.1" else ""
    g.gd("vn/surat.gd", f"extends Node\nconst BATAS = 3\nvar halaman{tip} = [\n" + "".join(f"\t{q(t)},  # catatan \"penulis\"\n" for t in a[17:25]) + "]\nvar judul_surat = \"A Letter from the Sea\"\nvar kelas_css = \"paper dark wide\"\nfunc ambil(i):\n\tmatch i:\n\t\t0:\n\t\t\treturn "
         + q(a[25]) + "\n\t\t1, 2:\n\t\t\treturn " + q(a[26]) + "\n\treturn " + q(a[27]) + "\nfunc semua_teks():\n\treturn [halaman, judul_surat, kelas_css, ambil(0), ambil(1), ambil(9)]\n",
         a[17:28] + ["A Letter from the Sea"], ["paper dark wide"], muat=True)


@gd("sisihan", "data-rpg", ("3.6", "4.2", "4.4", "4.7"))
def _(g):
    g.gd("barang.gd", 'extends Resource\nexport(Dictionary) var daftar = {}\nexport(Array) var misi = []\n')
    a = tt("en", 440, 20)
    nm = ["Copper Lantern", "Old Compass", "Glass Bottle", "Wool Blanket", "Silver Bell", "Salted Fish"]
    g.res("db/barang.tres", "barang.gd", daftar={f"itm_{i:02d}": {"name": T(n), "description": a[i], "icon": K(f"res://icon/{i}.png"), "category": K(("light source", "travel tool")[i % 2]), "price": i * 5} for i, n in enumerate(nm)},
          misi=[{"title": T(t), "steps": [a[6 + 2 * i], a[7 + 2 * i]], "reward": K(f"itm_{i:02d}"), "giver": N("Hadi")} for i, t in enumerate(("The Missing Boat", "Letters for Mira", "A Light in the Fog"))])
    g.gd("musuh.gd", 'extends Node\nconst MUSUH = {\n' + "".join(f'\t"m{i}": {{"name": {q(n)}, "desc": {q(str(a[12 + i]))}, "sprite": "enemy walk {i}", "sound": "growl low"}},\n' for i, n in enumerate(("Marsh Crab", "Fog Wolf", "Stone Heron")))
         + '}\nfunc semua_teks():\n\treturn MUSUH\n', ["Marsh Crab", "Fog Wolf", "Stone Heron"] + a[12:15], ["growl low", "enemy walk 0"], muat=True)


@gd("sisihan", "animasi-teks", ("3.6", "4.2", "4.6"))
def _(g):
    a = tt("en", 470, 6)
    g4 = g.g4
    larik = "PackedFloat32Array(0, 1, 2)" if g4 else "PoolRealArray( 0, 1, 2 )"
    trans = "PackedFloat32Array(1, 1, 1)" if g4 else "PoolRealArray( 1, 1, 1 )"

    def anim(id_, jalur, nilai):
        return f'\n[sub_resource type="Animation" id={q(id_) if g4 else 1 if id_ == "a" else 2}]\n' + ("" if g4 else 'resource_name = "x"\n') + \
            f'length = 3.0\ntracks/0/type = "value"\ntracks/0/path = NodePath("{jalur}")\ntracks/0/interp = 1\ntracks/0/loop_wrap = true\ntracks/0/imported = false\ntracks/0/enabled = true\ntracks/0/keys = {{\n"times": {larik},\n"transitions": {trans},\n"update": 1,\n"values": {q(nilai)}\n}}\n'
    pustaka = '\n[sub_resource type="AnimationLibrary" id="p"]\n_data = {\n"cerita": SubResource("a"),\n"lain": SubResource("b")\n}\n' if g4 else ""
    g.berkas["film.tscn"] = f"[gd_scene load_steps=4 format={3 if g4 else 2}]\n" + anim("a", "Teks:text", a[:3]) + anim("b", "Lampu:editor_description" if g4 else "Lampu:editor_description", ["soft blue light", "warm red light", "no light here"]) + pustaka + \
        '\n[node name="Film" type="Control"]\n\n[node name="Teks" type="Label" parent="."]\ntext = ' + q(str(a[3])) + '\n\n[node name="Lampu" type="Node" parent="."]\n\n[node name="Main" type="AnimationPlayer" parent="."]\n' + \
        ('libraries = {\n"": SubResource("p")\n}\n' if g4 else 'anims/cerita = SubResource( 1 )\nanims/lain = SubResource( 2 )\n')
    g.muat.append("res://film.tscn")
    g.benar += a[:4]
    g.salah += ["soft blue light", "warm red light", "no light here"]


@gd("sisihan", "po-tiga-bahasa", ("3.6", "4.3", "4.7"))
def _(g):
    a = kal("en", 480, 14)
    g.po("lang/ja.po", "ja", {t: kal("ja", 40 + i) for i, t in enumerate(a[:7])})
    g.po("lang/en.po", "en", {f"line_{i}": t for i, t in enumerate(a[7:])}, benar=True)


@gd("sisihan", "csv-jepang", ("3.5", "4.4"))
def _(g):
    d = {f"txt.{i}": [kal("ja", 60 + i), kal("zh", i) if False else f"第{i}章，灯塔看守人的故事。"] for i in range(12)}
    g.tabel("teks/dialog.csv", ["ja", "zh"], d)
    g.benar += [v[0] for v in d.values()]
    g.netral += [v[1] for v in d.values()]
    g.scene("m.tscn", [("M", "Control", None, {}), ("A", "Label", ".", {"text": K("txt.3")})])


@gd("sisihan", "sebagian-terkunci", ("4.3", "4.7"))
def _(g):
    a = tt("en", 500, 8)
    g.scene("a.tscn", [("A", "Control", None, {})] + [(f"L{i}", "Label", ".", {"text": t}) for i, t in enumerate(a[:4])])
    g.file("data/rahasia.json", _json.dumps({"lines": [str(x) for x in a[4:]]}))
    g.benar = [x for x in g.benar if x in a[:4]]
    g.netral += a[4:]
    g.enk = "json"
    return {"terkunci": ["Kota.pck"], "tertutup": True, "boleh_ubah": True}


@gd("sisihan", "pck-subfolder", ("4.5",), sub="Kota.app/Contents/Resources")
def _(g):
    a = tt("en", 510, 4)
    g.scene("a.tscn", [("A", "Control", None, {})] + [(f"L{i}", "Label", ".", {"text": t}) for i, t in enumerate(a)])


@gd("sisihan", "pck-putus", ("4.4",))
def _(g):
    a = tt("en", 520, 8)
    g.scene("a.tscn", [("A", "Control", None, {})] + [(f"L{i}", "Label", ".", {"text": t}) for i, t in enumerate(a)])

    def putus(d, gm):
        b = open(gm.jalur(d), "rb").read()
        open(os.path.join(d, "tambahan.pck"), "wb").write(b[:len(b) // 2])
        open(os.path.join(d, "acak.pck"), "wb").write(b"GDPC" + os.urandom(3000))
    return {"sesudah": [putus]}


@gd("sisihan", "sparse-android", ("4.7",), bentuk="sparse")
def _(g):
    a = tt("en", 530, 6)
    g.scene("a.tscn", [("A", "Control", None, {})] + [(f"L{i}", "Label", ".", {"text": t}) for i, t in enumerate(a)])
    skrip_dialog(g, "babak.gd", "en", 540)


@gd("besar", "banyak", ("3.6", "4.6"))
def _(g):
    g.gd("npc.gd", NPC)
    for k in range(120):
        a = tt("en", 1000 + k * 20, 20)
        g.scene(f"peta/p{k}.tscn", [("D", "Node2D", None, {}), ("Npc", "Node2D", ".", {"npc_id": K(f"v_{k}"), "lines": a[:16]}, "npc.gd")] + [(f"L{i}", "Label", ".", {"text": t}) for i, t in enumerate(a[16:])])


# ---------------- sisihan putaran 2
@gd("sisihan", "ui-lain", ("3.6", "4.2", "4.5", "4.7"))
def _(g):
    a = tt("en", 600, 8)
    g4 = g.g4
    n = [("U", "Control", None, {}),
         ("Kotak", "TextEdit", ".", {"text": a[0]}),
         ("Tautan", "LinkButton", ".", {"text": T("Visit our page")} | ({"uri": K("https://example.org/kota")} if g4 else {})),
         ("Peringatan", "AcceptDialog", ".", {"dialog_text": a[1]} | ({"title": T("Something went wrong"), "ok_button_text": T("Understood")} if g4 else {"window_title": T("Something went wrong")})),
         ("Pilih", "FileDialog", ".", {"filters": [K("*.png ; PNG Images"), K("*.sav ; Save Files")] if not g4 else 0} if not g4 else {"title": T("Open a File")}),
         ("Suara", "AudioStreamPlayer", ".", {"bus": K("Voice Over Bus")}),
         ("Rich", "RichTextLabel", ".", {"bbcode_enabled": True, "text" if g4 else "bbcode_text": T(f"[wave amp=50]{a[2]}[/wave] [url=res://a.tscn]{a[3]}[/url]")}),
         ("Simbol", "Label", ".", {"text": "▶ 100%"}), ("Kosong", "Label", ".", {"text": "0123"})]
    if g4:
        n += [("Papan3D", "Label3D", ".", {"text": a[4]}), ("Menu", "MenuButton", ".", {"text": T("File"), "item_count": 2, "popup/item_0/text": T("New Journal"), "popup/item_1/text": T("Close Book")}),
              ("Daftar", "ItemList", ".", {"item_count": 2, "item_0/text": T("Red Ribbon"), "item_1/text": T("Tin Soldier")})]
    g.scene("u.tscn", n)


@gd("sisihan", "resource-kelas", ("4.1", "4.4", "4.6"))
def _(g):
    g.gd("item_data.gd", 'class_name ItemData\nextends Resource\nenum Jenis {ALAT, OBAT}\n@export var id: StringName\n@export var name: String\n@export_multiline var tooltip: String\n@export var rarity: String\n@export var sound_name: String\n@export var tags: Array[String]\n@export var jenis: Jenis\n')
    a = tt("en", 620, 9)
    for i, n in enumerate(("Brass Key", "Dried Mint", "Broken Mirror", "Paper Crane")):
        g.res(f"items/i{i}.tres", "item_data.gd", name=T(n), tooltip=T(a[i] + "\n" + a[i + 1]), rarity=K("very rare"), sound_name=K("Pickup Metal Light"), tags=[K("quest item"), K("small thing")])
    g.gd("dlg_res.gd", 'class_name DlgRes\nextends Resource\n@export var lines: Dictionary = {}\n@export var titles: Dictionary = {}\n@export var first_title: String\n@export var using_states: Array[String]\n')
    g.res("dlg/a.tres", "dlg_res.gd", lines={str(i + 2): {"id": str(i + 2), "type": K("dialogue") if i % 3 else "dialogue", "next_id": str(i + 3), "character": N("Mira"), "text": t, "translation_key": str(t) if False else K(f"dlg_a_{i}")} for i, t in enumerate(a)},
          titles={"start": "2", "after the rain": "5"}, first_title="start", using_states=["GameState"])


@gd("sisihan", "format-lain", ("3.6", "4.4", "4.7"))
def _(g):
    a = tt("en", 640, 40)
    g.file("dlg/satu.yarn", "title: Start\ntags: \n---\n" + "".join(f"Mira: {t}\n" for t in a[:5]) + f"-> {a[5]}\n    <<set $lamp to true>>\n    Hadi: {a[6]}\n<<jump End>>\n===\n", a[:7], ["<<jump End>>"])
    g.file("dlg/ink.json", _json.dumps({"inkVersion": 21, "root": [["^" + a[7], "\n", "^" + a[8], "\n", "done", {"#n": "g-0"}], "done", None], "listDefs": {}}, ensure_ascii=False), a[7:9])
    g.file("lang/semua.json", _json.dumps({"en": {f"k{i}": t for i, t in enumerate(a[9:15])}, "ja": {f"k{i}": kal("ja", 80 + i) for i in range(6)}}, ensure_ascii=False, indent=2), a[9:15])
    g.netral += [kal("ja", 80 + i) for i in range(6)]
    g.file("data/misi.xml", "<misi>\n" + "".join(f'  <langkah id="s{i}" next="s{i + 1}"><teks>{t}</teks></langkah>\n' for i, t in enumerate(a[15:20])) + "</misi>\n", a[15:20], ["s1"])
    g.file("data/dialog.tsv", "id\tspeaker\tline\tpose\n" + "".join(f'd{i}\tMira\t{t}\tsit down\n' for i, t in enumerate(a[20:28])), a[20:28], ["sit down"])
    g.file("data/pesan.cfg", "[pesan]\n" + "".join(f'm{i}="{t}"\n' for i, t in enumerate(a[28:34])), a[28:34])
    g.file("dialogic/timelines/t1.json", _json.dumps({"events": [{"event_id": "dialogic_001", "character": "c1.json", "portrait": "smile wide", "text": t} for t in a[34:39]] + [{"event_id": "dialogic_010", "question": a[39], "options": []}], "metadata": {"name": "intro scene one"}}, ensure_ascii=False), a[34:40], ["smile wide", "dialogic_001", "intro scene one"])


@gd("sisihan", "skrip-gaya-lain", ("3.5", "4.0", "4.3", "4.5", "4.7"))
def _(g):
    a = kal("en", 700, 26)
    e = "tampil.emit(%s)" if g.g4 else 'emit_signal("tampil", %s)'
    g.gd("ui/kotak.gd", f'''extends Node
signal tampil(isi)
var antrean = []
var hasil = []
var data = {{}}
class Baris:
	var isi = ""
	func _init(x):
		isi = x
func _terima(x):
	hasil.append(x)
func tahap():
	{e % q(a[0])}
	{e % q(a[1])}
	call_deferred("_terima", {q(a[2])})
	call("_terima", {q(a[3])})
	antrean.push_back({{"t": {q(a[4])}, "s": "mira"}})
	antrean.push_back({{"t": {q(a[5])}, "s": "hadi"}})
	antrean.push_back({{"t": {q(a[6])}, "s": "mira"}})
	data["pembuka"] = [{q(a[7])}, {q(a[8])}]
	data.penutup = {q(a[9])}
	hasil.append(Baris.new({q(a[10])}).isi)
	hasil.append(Baris.new({q(a[11])}).isi)
	hasil.append("{{who}} joined the party.".format({{"who": "Rena"}}))
	hasil.append("%s found %d coins in the old well." % ["Rena", 3])
	set_meta("alasan gagal", {q("internal reason text")})
	var t = OS.get_name()
	if t == "Mars Colony One":
		push_warning("this never happens at all")
	var pesan = {q(a[12])} if t != "" else {q(a[13])}
	hasil.append(pesan)
	pesan = {q(a[14])}
	pesan += "\\n" + {q(a[15])}
	hasil.append(pesan)
	return {q(a[16])}
static func bantuan(topik):
	match topik:
		"lampu tua":
			return {q(a[17])}
		"perahu":
			return {q(a[18])}
		_:
			return {q(a[19])}
func semua_teks():
	{"tampil.connect(_terima)" if g.g4 else 'connect("tampil", self, "_terima")'}
	var r = tahap()
	return [hasil, antrean, data, r, bantuan("lampu tua"), bantuan("perahu"), bantuan("x"), {q(a[13])}, {q(a[2])}]
''', a[:20] + ["{who} joined the party.", "%s found %d coins in the old well."], ["internal reason text", "Mars Colony One", "this never happens at all", "lampu tua", "alasan gagal"], muat=True)
    g.netral += ["Rena", "mira", "hadi"]


# ================================================================ akhir: dibuka sekali sesudah semua putaran selesai
@gd("akhir", "toko-roti", ("3.5", "4.0", "4.4", "4.6", "4.7"))
def _(g):
    a = kal("en", 1100, 40)
    nm = ["Honey Bread", "Ginger Tea", "Plum Jam", "Oat Biscuit"]
    g.gd("pelanggan.gd", 'extends Node2D\nexport(String) var nama_npc = ""\nexport(Array) var keluhan = []\nexport(String) var pujian = ""\nexport(String) var pose_awal = ""\n')
    for i in range(3):
        g.scene(f"npc/p{i}.tscn", [("P", "Node2D", None, {"nama_npc": N("Hadi"), "keluhan": [T(x) for x in a[i * 4:i * 4 + 3]], "pujian": T(a[i * 4 + 3]), "pose_awal": K("stand near door")}, "pelanggan.gd"), ("Balon", "Label", ".", {"text": T("Hungry...")})])
    e = "pesan_baru.emit(%s, 2.0)" if g.g4 else 'emit_signal("pesan_baru", %s, 2.0)'
    g.gd("kasir.gd", "extends Node\nsignal pesan_baru(isi, lama)\nvar catat = []\nconst RESEP = {\n" + "".join(f"\t{i}: {{\"title\": {q(n)}, \"info\": {q(a[12 + i])}, \"img\": \"res://img/{i}.png\", \"kind\": \"baked goods\"}},\n" for i, n in enumerate(nm))
         + "}\nfunc _catat(isi, lama):\n\tcatat.append(isi)\nfunc umumkan():\n" + "".join(f"\t{e % q(x)}\n" for x in a[16:20])
         + f"\tvar jawab = [\"Buy bread\", \"Just looking\"]\n\tvar pilih = jawab[1]\n\tif pilih == \"Just looking\":\n\t\tcatat.append({q(a[20])})\n\telse:\n\t\tcatat.append(\"salah cabang\")\n\tcatat.append(pilih)\n\tcatat.append(\"Total: %d coins\" % 3)\n"
         + "func semua_teks():\n\t" + ("pesan_baru.connect(_catat)" if g.g4 else 'connect("pesan_baru", self, "_catat")') + "\n\tumumkan()\n\treturn [catat, RESEP]\n",
         nm + a[12:21], ["res://img/0.png"], muat=True)
    g.netral += ["Buy bread", "Just looking", "salah cabang", "Total: %d coins", "baked goods"]
    g.file("surat/hari.json", _json.dumps({"letters": {f"day{i}": {"from": "Mira", "content": t, "stamp": "blue wave stamp"} for i, t in enumerate(a[21:28])}}, ensure_ascii=False), a[21:28], ["blue wave stamp"])
    g.file("surat/tips.txt", "\n".join(f"- {t}" for t in a[28:34]) + "\n", a[28:34])
    d = {f"UI_{i}": [t, kal("ja", 240 + i)] for i, t in enumerate(a[34:40])}
    g.tabel("lang/ui.csv", ["en", "ja"], d)
    g.benar += [v[0] for v in d.values()]
    g.netral += [v[1] for v in d.values()]


@gd("akhir", "sms-jepang", ("3.6", "4.3", "4.5", "4.7"))
def _(g):
    g.gd("obrolan.gd", 'extends Resource\nexport(String) var kontak = ""\nexport(Array) var riwayat = []\nexport(String) var nada = ""\n')
    j = tt("ja", 260, 18)
    for k in range(2):
        g.res(f"sms/c{k}.tres", "obrolan.gd", kontak=N("ミラ"), nada=K("Phone Ring Short"), riwayat=[{"dari": "pemain" if i % 2 else "npc", "isi_pesan": t, "jam": f"19:0{i}", "stiker": K("cat_wave")} for i, t in enumerate(j[k * 9:k * 9 + 9])])
    b = kal("ja", 280, 6)
    g.gd("cerita.gd", "extends Node\nfunc narasi(t):\n\treturn t\nfunc semua_teks():\n\tprint(\"デバッグ開始です\")\n\treturn [" + ", ".join(f"narasi({q(x)})" for x in b) + "]\n", b, ["デバッグ開始です"], muat=True)


@gd("akhir", "terkunci-dan-exe", ("4.4",), bentuk="exe")
def _(g):
    a = tt("en", 1160, 6)
    g.scene("a.tscn", [("A", "Control", None, {})] + [(f"L{i}", "Label", ".", {"text": t}) for i, t in enumerate(a)])

    def lain(d, gm):
        gk = Game("4.4")
        gk.scene("b.tscn", [("B", "Label", None, {"text": "locked words here"})])
        gk.enk = "dir"
        import shutil
        shutil.copy(gk.ekspor(), os.path.join(d, "dlc.pck"))
    return {"sesudah": [lain], "terkunci": ["dlc.pck"]}
