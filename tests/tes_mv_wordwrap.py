"""Uji deteksi plugin pembungkus baris bawaan game RPG Maker MV/MZ (YEP/VisuMZ MessageCore, tag <WordWrap>):
bila game sudah membungkus sendiri, terjemahan tidak dibungkus atau dipecah ke kotak baru lagi.
Pakai: python tests/tes_mv_wordwrap.py <folder_kerja>"""
import os, sys, json, shutil, types
R = os.path.abspath(sys.argv[1]); shutil.rmtree(R, ignore_errors=True); os.makedirs(R)
os.environ["PENERJEMAH_ROOT"] = R
os.environ["PENERJEMAH_TES"] = "1"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import penerjemah as P
P.muat_pengaturan()


def game(nama, plugin):
    g = os.path.join(R, nama)
    os.makedirs(os.path.join(g, "js"))
    with open(os.path.join(g, "js", "plugins.js"), "w", encoding="utf-8") as f:
        f.write("var $plugins =\n" + json.dumps(plugin, ensure_ascii=False) + ";\n")
    return types.SimpleNamespace(root=g)


assert P.mv_plugin_wordwrap(game("Yep", [{"name": "YEP_MessageCore", "status": True, "description": "",
                                          "parameters": {"Word Wrapping": "true", "Tab Size": "4"}}])) == "YEP_MessageCore"
assert P.mv_plugin_wordwrap(game("YepMati", [{"name": "YEP_MessageCore", "status": True, "description": "",
                                              "parameters": {"Word Wrapping": "false"}}])) == ""
assert P.mv_plugin_wordwrap(game("PluginMati", [{"name": "YEP_MessageCore", "status": False, "description": "",
                                                 "parameters": {"Word Wrapping": "true"}}])) == ""
struktur = json.dumps({"EnableWordWrap": "true", "LineBreakSpace": "true"})
assert P.mv_plugin_wordwrap(game("Visu", [{"name": "VisuMZ_1_MessageCore", "status": True, "description": "",
                                           "parameters": {"WordWrap": struktur}}])) == "VisuMZ_1_MessageCore"
assert P.mv_plugin_wordwrap(game("Polos", [{"name": "Lain", "status": True, "description": "", "parameters": {}}])) == ""
print("  ok: deteksi word wrap di parameter plugin (termasuk JSON bersarang gaya VisuMZ)")

panjang = "Selamat pagi senpai, hari ini cuacanya sangat cerah sekali, ayo kita pergi jalan-jalan ke taman kota bersama"


def terapkan(tl):
    lst = [{"code": 101, "indent": 0, "parameters": ["", 0, 0, 2]}, {"code": 401, "indent": 0, "parameters": ["あ"]},
           {"code": 0, "indent": 0, "parameters": []}]
    data = {"events": [None, {"pages": [{"list": lst}]}]}
    e = {"file": "Map001.json", "path": "events/1/pages/0/list/0/dialogue", "kind": "dialog", "original": "あ"}
    P.mv_terapkan(data, [(e, tl)], P.Laporan())
    return lst


P.SET["lebar_jenis"] = {"dialog": 16, "deskripsi": 0, "pesan": 0}
P.SET["maks_baris_kotak"] = 4
P.MV_BUNGKUS_PLUGIN["nama"] = ""
biasa = terapkan(panjang)
assert sum(1 for x in biasa if x["code"] == 401) > 4 and sum(1 for x in biasa if x["code"] == 101) >= 2, biasa
P.MV_BUNGKUS_PLUGIN["nama"] = "YEP_MessageCore"
lst = terapkan(panjang)
assert [x["parameters"][0] for x in lst if x["code"] == 401] == [panjang], lst
assert sum(1 for x in lst if x["code"] == 101) == 1, "tidak boleh dipecah ke kotak baru"
P.MV_BUNGKUS_PLUGIN["nama"] = ""
lst = terapkan("<WordWrap>" + panjang)
assert [x["parameters"][0] for x in lst if x["code"] == 401] == ["<WordWrap>" + panjang], lst
print("  ok: dialog tidak dibungkus/dipecah bila plugin aktif atau pesan memakai tag <WordWrap>")
P.SET["lebar_jenis"] = {"dialog": 0, "deskripsi": 0, "pesan": 0}
print("LULUS")
