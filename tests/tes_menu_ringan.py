"""Uji menu ringan APK web (buka galeri, +gold, FPS): deteksi switch galeri MV/MZ, CG TyranoScript, sisipan index.html,
APK web utuh dengan templat pembungkus tiruan, dan (bila node ada) logika js/ocg_menu.js dengan objek RPG Maker tiruan.
Pakai: python tests/tes_menu_ringan.py <folder_kerja>"""
import os, sys, io, json, struct, zipfile, shutil, subprocess, contextlib
R = os.path.abspath(sys.argv[1]); shutil.rmtree(R, ignore_errors=True); os.makedirs(R)
os.environ["PENERJEMAH_ROOT"] = R
os.environ["PENERJEMAH_TES"] = "1"
D = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(D))
import penerjemah as P
P.muat_pengaturan()


def tulis(p, data):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "wb") as f:
        f.write(data if isinstance(data, bytes) else data.encode("utf-8"))


# ---------- game MV tiruan ----------
MV = os.path.join(R, "MenuMV")
www = os.path.join(MV, "www")
nama_switch = ["", "Pintu terbuka", "回想01", "CG解放_2", "Gallery Open", "Recollection room", "CGM aktif", "Scene1 selesai",
               "Memory", "おまけ解放", "シーン回想3", "cg_07", "Cage key", "Replay_flag", ""]
tulis(os.path.join(www, "data", "System.json"), json.dumps({"gameTitle": "Uji Menu", "switches": nama_switch}, ensure_ascii=False))
tulis(os.path.join(www, "index.html"), "<!DOCTYPE html><html><head><meta charset='UTF-8'><title>x</title></head><body>"
      "<script type='text/javascript' src='js/libs/pixi.js'></script><script type='text/javascript' src='js/main.js'></script></body></html>")
tulis(os.path.join(www, "js", "main.js"), "PluginManager.setup($plugins);")
tulis(os.path.join(www, "js", "plugins.js"), "var $plugins = [];")
tulis(os.path.join(www, "js", "ocg_menu.js"), "/* sisa build lama: harus diganti */")
ditemukan = P.switch_galeri_mv(www)
assert [i for i, _ in ditemukan] == [2, 3, 4, 5, 9, 10, 11, 13], ditemukan
print("  ok: switch galeri MV dari nama (CGM/Cage/Scene/Memory tidak ikut)")

assert P.urai_nomor_switch("21-23, 5;5 x 0 9999 12345") == [21, 22, 23, 5, 9999]
assert P.urai_nomor_switch("30-28") == [28, 29, 30] and P.urai_nomor_switch("") == []
assert len(P.urai_nomor_switch("1-9999")) == P.BATAS_SWITCH_GALERI
g = P.galeri_web(www, "MV", "40-41")
assert g == {"switch": [40, 41], "sumber": "manual"}, g
assert P.galeri_web(www, "MZ")["sumber"] == "nama" and P.galeri_web(os.path.join(R, "kosong"), "MV") is None
print("  ok: nomor switch manual")

# galeri tidak ketemu: nomor ditanya, jawaban ngawur ditanya lagi, kosong = lewati
def _jawab(*jawaban):
    sisa, tampil, asli = list(jawaban), [], P.tanya
    P.tanya = lambda t, d="": (tampil.append(t), sisa.pop(0))[1]
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            return P.minta_switch_galeri(www), tampil
    finally:
        P.tanya = asli
h, t = _jawab("")
assert h == "" and len(t) == 1 and "Galeri tidak ditemukan" in t[0] and t[0].endswith("| Enter = lewati"), (h, t)
h, t = _jawab("tidak tahu", "500", "3-5,99")
assert h == "3,4,5" and len(t) == 3 and "tidak tahu" in t[1] and "1 sampai 14" in t[2], (h, t)
print("  ok: pertanyaan nomor switch galeri (lewati, jawaban salah ditanya lagi)")
if shutil.which("node"):
    import re
    html = open(os.path.join(os.path.dirname(D), "android", "app", "src", "main", "assets", "web", "index.html"), encoding="utf-8").read()
    fn = re.search(r"function pisahEnter\(t\)\{[\s\S]*?\n\}\n", html).group(0)
    kasus = [["Galeri (mis. 21-40,55) | Enter = lewati: ", "Galeri (mis. 21-40,55)", "Lewati"], ["Tulis path (Enter = batal):", "Tulis path", "Batal"],
             ["Baru (- = biarkan tulisan asli, Enter = tetap): ", "Baru (- = biarkan tulisan asli)", "Tetap"],
             ["Arah: 1 mendatar | 2 diputar | Enter = tetap", "Arah: 1 mendatar | 2 diputar", "Tetap"],
             ["Tekan Enter untuk kembali: ", "Tekan Enter untuk kembali: ", ""], ["Kontrol: 1 a | 2 b [1]: ", "Kontrol: 1 a | 2 b [1]: ", ""]]
    r = subprocess.run(["node", "-e", fn + "const k=" + json.dumps(kasus) + ";for(const [a,b,c] of k){const r=pisahEnter(a);if(r.teks!==b||r.enter!==c){console.log(JSON.stringify([a,r]));process.exit(1)}}"],
                       capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stdout + r.stderr
    print("  ok: tulisan 'Enter = ...' jadi tombol di aplikasi")

# switch dari plugin galeri MV/MZ (parameter & berkas plugin), bukan dari plugin lain / plugin mati / switch sembunyi
MV2 = os.path.join(R, "MenuMV2")
tulis(os.path.join(MV2, "data", "System.json"), json.dumps({"switches": ["", "Pintu", "回想01"]}, ensure_ascii=False))
pl = [{"name": "CGGallery", "status": True, "description": "CG gallery on title",
       "parameters": {"Switch ID": "55", "Hide Switch": "70", "Title Command Switch": "71", "Label": "12",
                      "CG List": json.dumps([json.dumps({"Picture": "a", "Unlock Switch": "60"}),
                                             json.dumps({"Picture": "b", "Unlock Switch": "60"})])}},
      {"name": "RecollectionMode", "status": True, "description": "", "parameters": {}},
      {"name": "MOG_Weather", "status": True, "description": "", "parameters": {"Switch": "80"}},
      {"name": "Galeri_Mati", "status": False, "description": "", "parameters": {"Switch": "81"}}]
tulis(os.path.join(MV2, "js", "plugins.js"), "// Generated\nvar $plugins =\n" + json.dumps(pl) + ";\n")
tulis(os.path.join(MV2, "js", "plugins", "RecollectionMode.js"),
      "var rngd_recollection_mode_settings = {\n 'rec_cg_set': {\n  1: { 'title': 'x', 'switch_id': 91 },\n"
      "  2: { \"switch_id\": \"92\" }\n }\n};\n")
assert P.switch_galeri_plugin_mv(MV2) == ([55, 60, 91, 92], ["CGGallery", "RecollectionMode"]), P.switch_galeri_plugin_mv(MV2)
g2 = P.galeri_web(MV2, "MV")
assert g2["switch"] == [55, 60] and g2["reko"] == [91, 92] and g2["sumber"] == "plugin", g2   # daftar plugin menang: tebakan nama (2) dibuang
assert "galeri 2 adegan + 2 switch (dari plugin galeri game)" in P.ringkas_menu_ringan({"galeri": g2})
c2 = P.konfigurasi_menu_ringan({"menu_ringan": True}, "MZ", MV2)
assert "plugin" not in c2["galeri"] and "contoh" not in c2["galeri"], c2
print("  ok: switch galeri dari plugin galeri MV/MZ")

# RecollectionModeMZ: daftar adegannya di berkas data yang ditunjuk parameternya (img/system), bukan di kode atau nama switch
MZ3 = os.path.join(R, "RekoMZ")
tulis(os.path.join(MZ3, "data", "System.json"), json.dumps({"switches": [""] * 61 + ["回想↓", "おっぱい", "お尻"] + [""] * 56 + ["回想絶対ONにならんスイッチ"]}, ensure_ascii=False))
tulis(os.path.join(MZ3, "js", "plugins.js"), "var $plugins =\n" + json.dumps([
    {"name": "RecollectionModeMZ", "status": True, "description": "回想モード", "parameters": {"sandboxMapId": "3", "recoCgSettingList": "RecollectionModeMZData.json"}}], ensure_ascii=False) + ";\n")
tulis(os.path.join(MZ3, "js", "plugins", "RecollectionModeMZ.js"), "const rngdRecollectionModeMZSettings = {};\nconst rngdRecollectionGlobalContents = { switches: {} };\n")
g3 = P.galeri_web(MZ3, "MZ")
assert g3["reko"] == [] and "switch" not in g3, g3                             # berkas data tidak terbaca: tetap tidak menebak
tulis(os.path.join(MZ3, "img", "system", "RecollectionModeMZData.json"), json.dumps([
    {"title": "a", "pictures": ["x"], "common_event_id": 5, "switch_id": 62}, {"title": "b", "pictures": ["y"], "common_event_id": 6, "switch_id": 63},
    {"title": "c", "pictures": ["y"], "common_event_id": 6, "switch_id": 63}]))
g3 = P.galeri_web(MZ3, "MZ")
assert g3["reko"] == [62, 63] and "galeri 2 adegan (dari plugin" in P.ringkas_menu_ringan({"galeri": g3}), g3
# plugin galeri lain: DarkPlasma_Memories, MOG_PictureGallery, kz_CGallery, dan berkas data yang ditunjuk parameter
MV4 = os.path.join(R, "GaleriLain")


def perintah(*c):
    return [{"code": k, "indent": 0, "parameters": p} for k, p in c] + [{"code": 0, "indent": 0, "parameters": []}]


def galeri_plugin(nama, kode, par):
    shutil.rmtree(os.path.join(MV4, "js"), ignore_errors=True)
    tulis(os.path.join(MV4, "js", "plugins.js"), "var $plugins =\n" + json.dumps([{"name": nama, "status": True, "description": "", "parameters": par}]) + ";\n")
    tulis(os.path.join(MV4, "js", "plugins", nama + ".js"), kode)
    return P.galeri_web(MV4, "MV")


tulis(os.path.join(MV4, "data", "System.json"), json.dumps({"switches": ["", "回想01"]}, ensure_ascii=False))
tulis(os.path.join(MV4, "data", "Memories.json"), json.dumps({"tags": [{"text": "a", "symbol": "a", "switch": 9}], "scenes": [{"title": "s", "switch": 7}], "cgs": [{"title": "c", "switch": 8}, {"title": "d", "switch": 7}]}))
tulis(os.path.join(MV4, "data", "galeri", "daftar.json"), json.dumps({"items": [{"pic": "a", "unlockSwitch": 31}, {"pic": "b", "unlockSwitch": "32"}]}))
tulis(os.path.join(MV4, "data", "CommonEvents.json"), json.dumps([None, {"id": 1, "name": "x", "trigger": 0, "switchId": 1, "list": perintah(
    (356, ["enable_picture 3"]), (356, ["add_sabun 3 2"]), (356, ["enable_picture 4"]), (356, ["enable_picture \\\\v[1]"]))}]))
gl = galeri_plugin("DarkPlasma_Memories", "var $dataMemories = null; window.MemoriesManager = MemoriesManager;", {})
assert gl["memori"] == [7, 8, 9] and "switch" not in gl, gl
gl = galeri_plugin("MOG_PictureGallery", "this._picgl_data = [];", {"Number of Pictures": "12"})
assert gl["mog"] == 12 and "12 gambar" in P.ringkas_menu_ringan({"galeri": gl}), gl
gl = galeri_plugin("kz_CGallery", "this._galleryFlags = []; Game_System.prototype.setGalleryFlag = function () {};", {})
assert gl["kz"] == [[3, [1, 2]], [4, []]], gl
gl = galeri_plugin("SimpleGallery", "", {"Data File": "galeri/daftar.json"})
assert gl["switch"] == [31, 32] and gl["sumber"] == "plugin", gl
print("  ok: RecollectionModeMZ, DarkPlasma_Memories, MOG_PictureGallery, kz_CGallery, dan berkas data plugin galeri")

# tanpa plugin galeri: nama switch disaring dengan bukti dari event, dan ruang galeri dibaca dari peta
MV5 = os.path.join(R, "RuangGaleri")
nm = {1: "回想↓", 2: "回想01", 3: "回想02", 4: "回想絶対ONにならんスイッチ", 5: "回想中", 6: "---CG---", 7: "CG使わない", 8: "回想03 belum dipakai", 9: "公園イベント済",
      10: "bos kalah", 11: "回想オート", 12: "sihir", 13: "回想フラグ仮", 14: "鍵"}
tulis(os.path.join(MV5, "data", "System.json"), json.dumps({"switches": [""] + [nm[i] for i in range(1, 15)]}, ensure_ascii=False))
tulis(os.path.join(MV5, "data", "MapInfos.json"), json.dumps([None, {"id": 1, "name": "街"}, {"id": 2, "name": "回想部屋"}], ensure_ascii=False))


def hal(syarat, trig, *c):
    k = {"switch1Valid": bool(syarat), "switch1Id": syarat or 1, "switch2Valid": False, "switch2Id": 1}
    return {"conditions": k, "trigger": trig, "list": perintah(*c)}


tulis(os.path.join(MV5, "data", "Map001.json"), json.dumps({"events": [None, {"id": 1, "pages": [
    hal(0, 0, (121, [1, 3, 0]), (121, [4, 13, 0]), (121, [5, 5, 1]), (121, [13, 13, 1])), hal(11, 3), hal(10, 0), (hal(14, 0))]}]}))
tulis(os.path.join(MV5, "data", "Map002.json"), json.dumps({"events": [None, {"id": 1, "pages": [
    hal(2, 0), hal(9, 0), hal(0, 0, (111, [0, 10, 0]), (111, [0, 5, 0]), (111, [0, 14, 0]), (102, [["if(s[12])Lihat", "Batal"], 1]))]}]}))
tulis(os.path.join(MV5, "js", "plugins.js"), "var $plugins =\n[];\n")
g5 = P.galeri_web(MV5, "MV")
# 2, 3, 8 = nama; 9, 12 = hanya diperiksa di ruang galeri. 10 (dipakai cerita), 14 (tidak pernah dinyalakan), 5 & 13 (dimatikan lagi), 11 (menjalankan event) tidak ikut
assert g5["switch"] == [2, 3, 8, 9, 12] and g5["sumber"] == "nama+ruang", g5
tulis(os.path.join(MV5, "data", "Map001.json"), json.dumps({"events": [None, {"id": 1, "pages": [hal(0, 0, (121, [2, 2, 0]))]}]}))
assert P.galeri_web(MV5, "MV")["switch"] == [2], P.galeri_web(MV5, "MV")
# ruang galeri dengan nama peta biasa: dikenali dari bentuknya; syarat boleh switch atau variabel
MV6 = os.path.join(R, "RuangBiasa")
tulis(os.path.join(MV6, "data", "System.json"), json.dumps({"switches": [""] + ["adegan"] * 30, "variables": [""] * 20}))
tulis(os.path.join(MV6, "data", "MapInfos.json"), json.dumps([None, {"id": 1, "name": "Kota"}, {"id": 2, "name": "Rumah 2F"}, {"id": 3, "name": "Gerbang"}]))
tulis(os.path.join(MV6, "js", "plugins.js"), "var $plugins =\n[];\n")


def hal_var(no, nilai, *c):
    h = hal(0, 0, *c)
    h["conditions"].update({"variableValid": True, "variableId": no, "variableValue": nilai})
    return h


def peta(*hal2):
    return json.dumps({"events": [None] + [{"id": i, "pages": [h]} for i, h in enumerate(hal2, 1)]})


ulang = ((401, ["Putar ulang adegan ini?"]), (102, [["Ya", "Tidak"], 1]), (201, [0, 5, 1, 1, 0, 0]))
pindah = ((401, ["Pergi ke tempat ini?"]), (102, [["Ya", "Tidak"], 1]), (201, [0, 5, 1, 1, 0, 0]))
# cerita: switch 1-4 dan 21-24 menyala, variabel 1 & 2 bertambah, 3 dipakai cerita juga, 4 tidak pernah diisi
tulis(os.path.join(MV6, "data", "Map001.json"), peta(hal(0, 0, (121, [1, 4, 0]), (121, [21, 24, 0]), (122, [1, 3, 1, 0, 1]), (111, [1, 3, 0, 2, 1]))))
tulis(os.path.join(MV6, "data", "Map002.json"), peta(
    *[hal(i, 0, *ulang) for i in (1, 2, 3, 4)], hal_var(1, 2, *ulang), hal_var(1, 5, *ulang), hal_var(3, 4, *ulang), hal_var(4, 1, *ulang),
    hal(0, 0, (111, [1, 2, 0, 3, 0]), *ulang)))
tulis(os.path.join(MV6, "data", "Map003.json"), peta(*[hal(i, 0, *pindah) for i in (21, 22, 23, 24)]))   # pindah cepat: bentuk sama, bukan galeri
g6 = P.galeri_web(MV6, "MV")
assert g6["switch"] == [1, 2, 3, 4] and g6["sumber"] == "ruang" and g6["variabel"] == [[1, 5, False], [2, 3, True]], g6
assert "galeri 4 switch + 2 variabel" in P.ringkas_menu_ringan({"galeri": g6}), P.ringkas_menu_ringan({"galeri": g6})
tulis(os.path.join(MV6, "data", "Map002.json"), peta(*[hal(i, 0, *ulang) for i in (1, 2, 3)]))
assert P.galeri_web(MV6, "MV") is None, "tiga objek belum cukup untuk disebut ruang galeri"
# ajakannya boleh berada di common event yang dipanggil objeknya
tulis(os.path.join(MV6, "data", "CommonEvents.json"), json.dumps([None, {"id": 1, "name": "x", "trigger": 0, "switchId": 1, "list": perintah(*ulang)}]))
tulis(os.path.join(MV6, "data", "Map002.json"), peta(*[hal(i, 0, (117, [1])) for i in (1, 2, 3, 4)]))
assert P.galeri_web(MV6, "MV")["switch"] == [1, 2, 3, 4]
print("  ok: ruang galeri dikenali dari bentuknya (switch & variabel); peta pindah cepat tidak ikut")
print("  ok: judul bagian, larangan, tanda sementara, dan switch cerita tidak ikut dinyalakan; ruang galeri dibaca dari peta")

# konfigurasi: mati secara bawaan, opsi menyalakan, batas FPS hanya 0/60/30 & hanya MV/MZ
assert P.DEFAULT["apk_menu_ringan"] is False and P.konfigurasi_menu_ringan({}, "MV", www) is None
cfg = P.konfigurasi_menu_ringan({"menu_ringan": True, "fps_batas": 30, "fps_tampil": True}, "MV", www)
assert cfg["gold"] and cfg["fpsCap"] and cfg["fpsAwal"] and cfg["capAwal"] == 30 and cfg["galeri"]["switch"][0] == 2, cfg
assert P.konfigurasi_menu_ringan({"menu_ringan": True, "fps_batas": 144}, "MZ", www)["capAwal"] == 0
assert P.konfigurasi_menu_ringan({"menu_ringan": True}, "RENPY", www) is None
P.SET["apk_menu_ringan"] = True
assert P.konfigurasi_menu_ringan({}, "MV", www) and P.konfigurasi_menu_ringan({"menu_ringan": False}, "MV", www) is None
P.SET["apk_menu_ringan"] = False
assert "galeri 8 switch" in P.ringkas_menu_ringan(cfg) and "batas FPS" in P.ringkas_menu_ringan(cfg)
print("  ok: konfigurasi menu ringan")

# ---------- TyranoScript tiruan: wadah & nilai dibaca dari kode engine game ----------
TY = os.path.join(R, "MenuTyrano")
tulis(os.path.join(TY, "tyrano", "plugins", "kag", "kag.tag_ext.js"),
      "tyrano.plugin.kag.tag.cg = {\n  vital: ['storage'],\n  start: function (pm) {\n"
      "    this.kag.variable.sf.cg_view[pm.storage] = \"on\";\n    this.kag.saveSystemVariable();\n  }\n};\n")
tulis(os.path.join(TY, "data", "scenario", "first.ks"), "*start\n[cg storage=\"rouka.jpg\"]\n@cg storage=kyoshitsu.png\n"
      "[cg storage=\"&f.dinamis\"]\n[bg storage=\"bukan_cg.jpg\"]\n[cg storage='rouka.jpg']\n")
tulis(os.path.join(TY, "data", "scenario", "sjis.ks"), "*a\n[cg storage=\"ev_01.jpg\"]\n夜の学校\n".encode("cp932"))
tulis(os.path.join(TY, "index.html"), "<html><head></head><body><script src='tyrano/libs.js'></script></body></html>")
cg = P.cg_tyrano(TY)
assert cg == {"var": "cg_view", "nilai": "on", "cg": ["rouka.jpg", "kyoshitsu.png", "ev_01.jpg"]}, cg
shutil.move(os.path.join(TY, "tyrano"), os.path.join(R, "_tyrano_simpan"))
assert P.cg_tyrano(TY) is None, "tanpa kode engine yang bisa dibaca, galeri Tyrano tidak boleh ditebak"
shutil.move(os.path.join(R, "_tyrano_simpan"), os.path.join(TY, "tyrano"))
ct = P.konfigurasi_menu_ringan({"menu_ringan": True, "fps_batas": 60}, "TYRANO", TY)
assert not ct["gold"] and not ct["fpsCap"] and ct["capAwal"] == 0 and ct["galeri"]["cg"], ct
tulis(os.path.join(TY, "data", "scenario", "galeri.ks"),
      "[eval exp=\"sf.kaisou_01 = 1\"]\n[eval exp=\"sf.bgmvolume=50\"]\n[eval exp='sf.cg_02=true']\n"
      "[iscript]\nsf[\"omake_open\"] = \"on\";\nsf.cg_03 = 0;\nf.cg_04 = 1;\nsf.cg_05 == 1;\n[endscript]\n")
assert P.flag_galeri_tyrano(TY) == {"kaisou_01": 1, "cg_02": True, "omake_open": "on"}, P.flag_galeri_tyrano(TY)
gt = P.galeri_web(TY, "TYRANO")
assert gt["cg"] and gt["sf"] == {"kaisou_01": 1, "cg_02": True, "omake_open": "on"} and "galeri 3 CG + 3 flag" in \
    P.ringkas_menu_ringan({"galeri": gt}), gt
shutil.move(os.path.join(TY, "tyrano"), os.path.join(R, "_tyrano_simpan"))
assert P.galeri_web(TY, "TYRANO") == {"sf": {"kaisou_01": 1, "cg_02": True, "omake_open": "on"}}
shutil.move(os.path.join(R, "_tyrano_simpan"), os.path.join(TY, "tyrano"))
# proyek TyranoScript biasa: [cg], [cg_image_button], [setreplay] adalah makro di data/scenario/tyrano.ks, bukan kode engine
TM = os.path.join(R, "TyranoMakro")
tulis(os.path.join(TM, "tyrano", "libs.js"), "var a = 1;")
tulis(os.path.join(TM, "data", "scenario", "tyrano.ks"),
      "[macro name=\"cg_image_button\"]\n[iscript]\nif(sf.cg_view[mp.graphic[0]]){ tf.is_cg_open = true; }\n[endscript]\n[endmacro]\n"
      "[macro name=\"cg\" ]\n[iscript]\nsf.cg_view[mp.storage] = \"on\";\n[endscript]\n[endmacro]\n"
      "[macro name=\"setreplay\" ]\n[iscript]\nsf.replay_view[mp.name] = {storage:mp.storage, target:mp.target};\n[endscript]\n[endmacro]\n")
tulis(os.path.join(TM, "data", "scenario", "cg.ks"), "[cg_image_button graphic=\"ev1.jpg,ev1b.jpg\" no_graphic=\"no.png\" x=60 ]\n[cg_image_button graphic=\"ev2.jpg\" x=1]\n")
tulis(os.path.join(TM, "data", "scenario", "s1.ks"), "[macro name=gambar][cg storage=%file][endmacro]\n[cg storage=ev1.jpg]\n@cg storage=ev3.jpg\n"
      "[setreplay name=\"r1\" storage=\"s1.ks\" target=\"*mulai\"]\n@setreplay name=r2 storage=s2.ks\n[setreplay name=&f.x storage=s3.ks]\n")
gm = P.cg_tyrano(TM)
assert gm == {"var": "cg_view", "nilai": "on", "cg": ["ev1.jpg", "ev2.jpg", "ev3.jpg"],
              "replay": {"var": "replay_view", "isi": {"r1": {"storage": "s1.ks", "target": "*mulai"}, "r2": {"storage": "s2.ks"}}}}, gm
assert "galeri 3 CG + 2 replay" in P.ringkas_menu_ringan({"galeri": P.galeri_web(TM, "TYRANO")})
print("  ok: galeri CG & replay TyranoScript biasa (makro di tyrano.ks)")
# TyranoBuilder: makro tb_replay / tb_cg menulis sf.replay_id / sf.cg_id
TB = os.path.join(R, "TyranoBuilder")
tulis(os.path.join(TB, "data", "scenario", "system", "builder.ks"),
      "[macro name=\"tb_replay\"]\n[iscript]\nsf.replay_id[mp.id] = \"on\";\n[endscript]\n[endmacro]\n"
      "[macro name=\"tb_cg\"]\n[iscript]\nsf.cg_id[mp.id] = \"on\";\n[endscript]\n[endmacro]\n")
tulis(os.path.join(TB, "data", "scenario", "replay1.ks"),
      "[tb_replay_image_button  graphic=\"a.png\"  storage=\"scene1_1.ks\"  id=\"scene1\"  ]\n"
      "[tb_replay_image_button  graphic=\"b.png\"  storage=\"scene2_1.ks\"  id=\"scene2\"  ]\n")
tulis(os.path.join(TB, "data", "scenario", "scene1_1.ks"), "[tb_replay_start  ]\n[tb_replay  id=\"scene1\"  ]\n[tb_cg id=\"cg01\"]\n")
assert P.galeri_builder_tyrano(TB) == {"cg_id": {"cg01": "on"}, "replay_id": {"scene1": "on", "scene2": "on"}}, P.galeri_builder_tyrano(TB)
assert "2 replay" in P.ringkas_menu_ringan({"galeri": P.galeri_web(TB, "TYRANO")})
assert P.galeri_builder_tyrano(TY) == {}
print("  ok: galeri CG TyranoScript (juga replay/CG TyranoBuilder)")

# ---------- sisipan index.html: idempoten, bisa dicabut, aman dari </script> ----------
html = open(os.path.join(www, "index.html"), "rb").read()
cfg_aneh = dict(cfg, galeri={"switch": [1], "sumber": "manual"}, catatan="</script><b>")
pad = P.konfigurasi_pad({"kontrol": "gamepad"})
h1 = P.sisip_ocg_web(html, "MV", "tajam", "normal", pad, True, cfg_aneh)
assert P.sisip_ocg_web(h1, "MV", "tajam", "normal", pad, True, cfg_aneh) == h1
assert h1.count(b"<!-- OCG_MENU -->") == 1 and h1.index(b"ocg_gamepad.js") < h1.index(b"ocg_menu.js") < h1.rindex(b"</body>")
assert b"</script><b>" not in h1 and b"<\\/script>" in h1
h2 = P.sisip_ocg_web(h1, "MV", "tajam", "normal", pad, True, None)
assert b"OCG_MENU" not in h2 and b"ocg_menu.js" not in h2 and b"ocg_gamepad.js" in h2
print("  ok: sisipan index.html")


# ---------- APK web utuh dengan templat pembungkus tiruan ----------
def axml_mini(strings):
    isi, offs = bytearray(), []
    for s in strings:
        offs.append(len(isi))
        b = s.encode("utf-8")
        isi += bytes([len(s), len(b)]) + b + b"\0"
    while len(isi) % 4:
        isi += b"\0"
    hs = 28
    s_start = hs + 4 * len(strings)
    pool = struct.pack("<HHIIIIII", 0x0001, hs, s_start + len(isi), len(strings), 0, 0x100, s_start, 0) + \
        struct.pack(f"<{len(strings)}I", *offs) + bytes(isi)
    return struct.pack("<HHI", 0x0003, 8, 8 + len(pool)) + pool


tpl = os.path.join(R, "pembungkus.apk")
with zipfile.ZipFile(tpl, "w") as z:
    z.writestr("AndroidManifest.xml", axml_mini(["manifest", P.PAKET_TEMPLAT, P.LABEL_TEMPLAT]))
    z.writestr("classes.dex", b"dex\n035\0")
    z.writestr("res/drawable-nodpi-v4/ikon.png", b"\x89PNG\r\n\x1a\n")
os.environ["OCT_PEMBUNGKUS"] = tpl
pr = P.siapkan_game(MV)
assert pr.engine == "MV", pr.engine
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    P.aksi_apk_web(pr, {"sumber": "asli", "nama": "Uji Menu", "orientasi": "landscape", "layar": "normal",
                        "kontrol": "mati", "cheat": True, "fps_batas": 60})
log = buf.getvalue()
hasil = P.file_apk_web(pr)
if not os.path.exists(hasil):
    hasil = hasil[:-4] + "_belum_ditandatangani.apk"          # tanpa apksigner
assert os.path.exists(hasil), log[-1500:]
assert "menu game: galeri 8 switch, +gold, FPS, batas FPS, cheat" in log, log[-1500:]
with zipfile.ZipFile(hasil) as z:
    nm = z.namelist()
    assert nm.count("assets/www/js/ocg_menu.js") == 1 and "assets/www/js/ocg_gamepad.js" not in nm
    assert z.read("assets/www/js/ocg_menu.js").decode("utf-8") == P.JS_OCG_MENU
    idx = z.read("assets/www/index.html")
    cfg_apk = json.loads(idx.split(b"window.__OCG_MENU_CFG__ = ", 1)[1].split(b";</script>", 1)[0])
    assert cfg_apk["galeri"]["switch"] == [2, 3, 4, 5, 9, 10, 11, 13] and cfg_apk["capAwal"] == 60 and cfg_apk["cheat"], cfg_apk
    atur = json.loads(z.read("assets/oct_pembungkus.json"))
    assert atur["menu_ringan"] is True and atur["gamepad"] == "mati" and atur["cheat"] is True
print("  ok: APK web (menu game dengan cheat tanpa gamepad)")
# cheat hanya untuk MV/MZ; tanpa menu & tanpa cheat -> tidak ada menu
assert P.konfigurasi_menu_ringan({"cheat": True}, "MV", MV)["cheat"] is True
assert P.konfigurasi_menu_ringan({"menu_ringan": False, "cheat": False}, "MV", MV) is None
assert P.konfigurasi_menu_ringan({"cheat": True}, "TYRANO", TY) is None
assert P.konfigurasi_menu_ringan({"menu_ringan": True, "cheat": True}, "TYRANO", TY)["cheat"] is False
assert "Scene_Debug" not in P.JS_OCG_MENU and "Scene_Debug" not in P.JS_OCG_GAMEPAD
# ikon tombol menu: logo NgertiGame (PNG 96x96 transparan) tertanam sebagai data URI
import base64 as _b64
_ik = _b64.b64decode(P.IKON_MENU_GAME_B64)
assert _ik[:8] == b"\x89PNG\r\n\x1a\n" and struct.unpack(">II", _ik[16:24]) == (96, 96) and len(_ik) < 8000
assert "__OCG_IKON__" not in P.JS_OCG_MENU and ("data:image/png;base64," + P.IKON_MENU_GAME_B64) in P.JS_OCG_MENU
print("  ok: konfigurasi menu game (cheat MV/MZ saja, tanpa Scene Debug)")

# ---------- logika js/ocg_menu.js (node, objek RPG Maker tiruan) ----------
node = shutil.which("node")
if not node:
    print("LULUS tes_menu_ringan (node tidak ada: uji JS dilewati)")
    sys.exit(0)
UJI_JS = r"""
const vm = require('vm'), fs = require('fs');
const JS = fs.readFileSync(process.argv[2], 'utf8');
function cek(k, p) { if (!k) { console.error('GAGAL: ' + p); process.exit(1); } }
function konteks(cfg, mesin, tokoAwal) {
  const toko = Object.assign({}, tokoAwal || {});
  const raf = [];
  const g = {
    __OCG_MENU_CFG__: cfg, setTimeout: (f) => 0, setInterval: () => 0, clearInterval: () => 0,
    requestAnimationFrame: (f) => { raf.push(f); return raf.length; },
    localStorage: { getItem: (k) => (k in toko ? toko[k] : null), setItem: (k, v) => { toko[k] = String(v); } },
  };
  Object.assign(g, mesin || {});
  g.window = g;
  vm.createContext(g);
  vm.runInContext(JS, g);
  return { g, toko, raf };
}
function mesinRPGM(nama) {
  class Scene_Boot {} class Scene_Title {} class Scene_Map {} class Scene_Gameover {}
  let gold = 0;
  const sw = {};
  const m = {
    Scene_Boot, Scene_Title, Scene_Map, Scene_Gameover,
    Utils: { RPGMAKER_NAME: nama },
    $gameParty: { gold: () => gold, gainGold: (n) => { gold = Math.max(0, Math.min(gold + n, 99999999)); } },
    $gameSwitches: { value: (i) => !!sw[i], setValue: (i, v) => { sw[i] = v; } },
    SceneManager: { _scene: new Scene_Title(), _stopped: false, n: 0,
                    update() { this.n++; }, requestUpdate() { this.asli = (this.asli || 0) + 1; }, renderScene() { this.r = (this.r || 0) + 1; } },
    _sw: sw,
  };
  return m;
}
// --- MV: gold & galeri hanya di dalam game; batas FPS lewat requestUpdate ---
let mv = mesinRPGM('MV');
let k = konteks({ engine: 'MV', gold: true, fpsCap: true, capAwal: 30, galeri: { switch: [2, 5] } }, mv);
let A = k.g.__OCG_MENU__;
cek(A && !A.tambahGold(10000).ok, 'gold di layar judul harus ditolak');
cek(!A.bukaGaleri().ok, 'galeri di layar judul harus ditolak');
mv.SceneManager._scene = new mv.Scene_Map();
cek(A.tambahGold(10000).ok && mv.$gameParty.gold() === 10000, 'gold +10000');
mv.$gameParty.gainGold(99999999);
cek(!A.tambahGold(100000).ok, 'gold maksimal');
let r = A.bukaGaleri();
cek(r.ok && mv._sw[2] === true && mv._sw[5] === true && /2 switch/.test(r.pesan), 'galeri MV: ' + r.pesan);
cek(/sudah/.test(A.bukaGaleri().pesan), 'galeri kedua kali');
cek(mv.SceneManager.__ocgCap && A.keadaan.cap === 30, 'hook batas FPS MV terpasang');
mv.SceneManager.requestUpdate();
const loop = (t) => { const f = k.raf.shift(); f(t); };
loop(1000); cek(mv.SceneManager.n === 1, 'frame pertama jalan');
mv.SceneManager.requestUpdate(); loop(1016.7); cek(mv.SceneManager.n === 1 && k.raf.length === 1, 'frame 2 (16 ms) dilewati pada batas 30');
loop(1033.4); cek(mv.SceneManager.n === 2, 'frame 3 (33 ms) jalan');
cek(A.aturCap(0).ok && A.keadaan.cap === 0, 'ikut layar');
mv.SceneManager.requestUpdate(); cek(mv.SceneManager.asli === 1, 'tanpa batas: requestUpdate asli dipakai');
cek(JSON.parse(k.toko.ocg_menu_v1).cap === 0, 'pilihan tersimpan');
mv.SceneManager.renderScene(); cek(A.hitung() === 1 && mv.SceneManager.r === 1, 'hitung FPS MV');
// pilihan tersimpan dipakai saat game dibuka lagi (mengalahkan nilai bawaan build)
let k2 = konteks({ engine: 'MV', gold: true, fpsCap: true, capAwal: 30 }, mesinRPGM('MV'), { ocg_menu_v1: k.toko.ocg_menu_v1 });
cek(k2.g.__OCG_MENU__.keadaan.cap === 0, 'pilihan pemain dipakai lagi');
// --- plugin RecollectionModeMZ: daftar pluginnya sendiri yang dibuka, dari layar judul, tanpa menyentuh switch cerita ---
const REKO_MZ = `const rngdRecollectionModeMZSettings = { recoCgSettingList: 'D.json', recModeSelectWindow: { recModeSelectWindowRecoTitle: 'Mode Kenangan' } };
const rngdRecollectionGlobalContents = { switches: { 62: true } }; window['D.json'] = null;`;
function konteksReko(kode, mesin, cfg, toko) {      // plugin dan datanya dimuat sesudah menu game, seperti di game asli
  const antre = [];
  const kk = konteks(cfg, Object.assign(mesin, {}), toko);
  return { kk, plugin: (s) => vm.runInContext(s, kk.g) };
}
let rm = mesinRPGM('MZ');
let kr = konteksReko('', rm, { engine: 'MZ', gold: true, fpsCap: true, galeri: { reko: [62, 63], sumber: 'plugin' } });
kr.plugin(REKO_MZ);
let AR = kr.kk.g.__OCG_MENU__;
cek(!AR.bukaGaleri().ok, 'data plugin belum dimuat: tidak mengaku terbuka');
kr.plugin("window['D.json'] = [{ title: 'a', switch_id: 62 }, { title: 'b', switch_id: 63 }, { title: 'c', switch_id: 64 }]");
r = AR.bukaGaleri();
cek(r.ok && /3 adegan/.test(r.pesan) && /Mode Kenangan/.test(r.pesan) && !/Simpan game supaya/.test(r.pesan), 'reko MZ: ' + r.pesan);
cek(vm.runInContext('rngdRecollectionGlobalContents.switches[63] && rngdRecollectionGlobalContents.switches[64]', kr.kk.g) === true, 'adegan MZ terbuka');
cek(Object.keys(rm._sw).length === 0, 'switch game tidak disentuh');
cek(/sudah terbuka/.test(AR.bukaGaleri().pesan), 'reko MZ kedua kali');
cek(JSON.parse(kr.kk.toko.ocg_menu_v1).galeri === true, 'pilihan galeri tersimpan');
// game dibuka lagi: dipasang sendiri begitu plugin dan datanya siap
const tunda = [];
rm = mesinRPGM('MZ'); rm.setTimeout = (f) => { tunda.push(f); return 0; };
kr = konteksReko('', rm, { engine: 'MZ', galeri: { reko: [62, 63] } }, { ocg_menu_v1: kr.kk.toko.ocg_menu_v1 });
kr.plugin(REKO_MZ); tunda.splice(0).forEach((f) => f());
kr.plugin("window['D.json'] = [{ switch_id: 62 }, { switch_id: 63 }]"); tunda.splice(0).forEach((f) => f());
cek(vm.runInContext('rngdRecollectionGlobalContents.switches[63]', kr.kk.g) === true, 'galeri tetap terbuka saat game dibuka lagi');
// --- RecollectionMode (MV): hasil baca save dilengkapi, tetap terbuka walau belum ada save ---
let rv = mesinRPGM('MV');
kr = konteksReko('', rv, { engine: 'MV', galeri: { reko: [5, 6] } });
kr.plugin(`var rngd_recollection_mode_settings = { rec_mode_window: { recollection_title: 'Kenangan' }, rec_cg_set: { 1: { switch_id: 5 }, 2: { switch_id: 6 } } };
function Window_RecList() {} Window_RecList.prototype.get_global_variables = function () { this._global_variables = { switches: {} }; };
Window_RecList.prototype.refresh = function () { this.n = (this.n || 0) + 1; };
var daftar = new Window_RecList(); daftar.get_global_variables(); SceneManager._scene._rec_list = daftar;`);
r = kr.kk.g.__OCG_MENU__.bukaGaleri();
cek(r.ok && /2 adegan/.test(r.pesan) && /Kenangan/.test(r.pesan), 'reko MV: ' + r.pesan);
cek(vm.runInContext('daftar.n === 1 && daftar._global_variables.switches[5] && daftar._global_variables.switches[6]', kr.kk.g) === true, 'daftar MV yang sedang tampil ikut terbuka');
cek(vm.runInContext('var d2 = new Window_RecList(); d2.get_global_variables(); d2._global_variables.switches[6]', kr.kk.g) === true, 'daftar MV baru terbuka');
// --- DarkPlasma_Memories, MOG_PictureGallery, kz_CGallery ---
let dm = mesinRPGM('MV');
dm.$dataMemories = { tags: [{ 'switch': 9 }], scenes: [{ 'switch': 7 }], cgs: [{ 'switch': 8 }] };
dm.MemoriesManager = { loadSwitches: () => [false, true] };
kr = konteks({ engine: 'MV', galeri: { memori: [7, 8, 9] } }, dm);
r = kr.g.__OCG_MENU__.bukaGaleri();
let hs = dm.MemoriesManager.loadSwitches();
cek(r.ok && hs[1] && hs[7] && hs[8] && hs[9] && !hs[2], 'DarkPlasma_Memories: ' + r.pesan);
let mg = mesinRPGM('MV');
mg.$gameSystem = { _picgl_data: [[false, 'Pic_1'], [true, 'Pic_2'], [false, 'Pic_3']], _galleryFlags: null,
  setGalleryFlag(id, d, v) { this._galleryFlags = this._galleryFlags || []; (this._galleryFlags[id] = this._galleryFlags[id] || [])[d] = v; } };
kr = konteks({ engine: 'MV', galeri: { mog: 3 } }, mg);
cek(!kr.g.__OCG_MENU__.bukaGaleri().ok, 'MOG di layar judul ditolak');
mg.SceneManager._scene = new mg.Scene_Map();
r = kr.g.__OCG_MENU__.bukaGaleri();
cek(r.ok && /2 gambar/.test(r.pesan) && mg.$gameSystem._picgl_data.every((x) => x[0]), 'MOG: ' + r.pesan);
kr = konteks({ engine: 'MV', galeri: { kz: [[3, [1, 2]], [4, []]] } }, mg);
r = kr.g.__OCG_MENU__.bukaGaleri();
cek(r.ok && /4 gambar/.test(r.pesan) && mg.$gameSystem._galleryFlags[3][2] && mg.$gameSystem._galleryFlags[4][0], 'kz: ' + r.pesan);
// --- MZ: batas FPS lewat ticker.maxFPS, hitung lewat ticker ---
let mz = mesinRPGM('MZ');
const tickers = [];
mz.Graphics = { _app: { ticker: { maxFPS: 0, add: (f) => tickers.push(f) } } };
k = konteks({ engine: 'MZ', gold: true, fpsCap: true, capAwal: 60 }, mz);
A = k.g.__OCG_MENU__;
cek(mz.Graphics._app.ticker.maxFPS === 60, 'MZ maxFPS 60');
A.aturCap(30); cek(mz.Graphics._app.ticker.maxFPS === 30, 'MZ maxFPS 30');
A.aturCap(0); cek(mz.Graphics._app.ticker.maxFPS === 0, 'MZ tanpa batas');
tickers.forEach((f) => f()); cek(A.hitung() === 1, 'hitung FPS MZ');
cek(!A.bukaGaleri().ok, 'MZ tanpa data galeri');
// --- Tyrano: galeri CG ditulis ke sf lalu disimpan; gold & batas FPS tidak ada ---
let simpanSf = 0;
const ty = { TYRANO: { kag: { variable: { sf: { cg_view: { 'a.jpg': 'on' } } }, saveSystemVariable: () => { simpanSf++; } } } };
k = konteks({ engine: 'TYRANO', gold: false, fpsCap: false, capAwal: 0, galeri: { var: 'cg_view', nilai: 'on', cg: ['a.jpg', 'b.png'] } }, ty);
A = k.g.__OCG_MENU__;
r = A.bukaGaleri();
cek(r.ok && ty.TYRANO.kag.variable.sf.cg_view['b.png'] === 'on' && simpanSf === 1 && /1 CG/.test(r.pesan), 'galeri Tyrano: ' + r.pesan);
cek(!A.tambahGold(1).ok && !A.aturCap(30).ok, 'Tyrano tanpa gold & batas FPS');
const ty2 = { TYRANO: { kag: { variable: { sf: { kaisou_01: 1 } }, saveSystemVariable: () => { simpanSf++; } } } };
k = konteks({ engine: 'TYRANO', gold: false, fpsCap: false, capAwal: 0, galeri: { sf: { kaisou_01: 1, cg_02: true, omake_open: 'on' } } }, ty2);
r = k.g.__OCG_MENU__.bukaGaleri();
const sf2 = ty2.TYRANO.kag.variable.sf;
cek(r.ok && sf2.cg_02 === true && sf2.omake_open === 'on' && simpanSf === 2 && /2 flag galeri/.test(r.pesan), 'flag galeri Tyrano: ' + r.pesan);
cek(/sudah terbuka/.test(k.g.__OCG_MENU__.bukaGaleri().pesan), 'flag galeri Tyrano kedua kali');
// replay TyranoScript biasa: sf.replay_view[nama] = {storage, target}
const ty4 = { TYRANO: { kag: { variable: { sf: {} }, saveSystemVariable: () => {} } } };
k = konteks({ engine: 'TYRANO', galeri: { replay: { var: 'replay_view', isi: { r1: { storage: 's1.ks', target: '*a' }, r2: { storage: 's2.ks' } } } } }, ty4);
r = k.g.__OCG_MENU__.bukaGaleri();
cek(r.ok && ty4.TYRANO.kag.variable.sf.replay_view.r1.target === '*a' && /2 replay/.test(r.pesan), 'replay Tyrano: ' + r.pesan);
// TyranoBuilder: sf.replay_id / sf.cg_id = {id: "on"}
const ty3 = { TYRANO: { kag: { variable: { sf: { replay_id: { scene1: 'on' } } }, saveSystemVariable: () => { simpanSf++; } } } };
k = konteks({ engine: 'TYRANO', gold: false, fpsCap: false, capAwal: 0, galeri: { peta: { replay_id: { scene1: 'on', scene2: 'on' }, cg_id: { cg1: 'on' } } } }, ty3);
r = k.g.__OCG_MENU__.bukaGaleri();
const sf3 = ty3.TYRANO.kag.variable.sf;
cek(r.ok && sf3.replay_id.scene2 === 'on' && sf3.cg_id.cg1 === 'on' && /2 replay\/CG/.test(r.pesan), 'TyranoBuilder replay: ' + r.pesan);
// --- cheat MV: hanya di dalam game, god mode menjaga HP/MP, tembus, pulihkan, +10 level sampai batas ---
mv = mesinRPGM('MV');
function aktor(lv) {
  return { hp: 5, mhp: 100, mp: 1, mmp: 50, level: lv, pulih: 0,
           setHp(v) { this.hp = v; }, setMp(v) { this.mp = v; }, recoverAll() { this.pulih++; this.hp = this.mhp; },
           maxLevel() { return 99; }, changeLevel(v) { this.level = v; } };
}
const party = [aktor(1), aktor(95)];
mv.$gameParty.members = () => party;
let tembusan = false;
mv.$gamePlayer = { isThrough: () => tembusan, setThrough: (v) => { tembusan = v; } };
k = konteks({ engine: 'MV', gold: true, fpsCap: true, capAwal: 0, cheat: true }, mv);
A = k.g.__OCG_MENU__;
cek(!A.aturDewa().ok && !A.dewa(), 'cheat di layar judul ditolak');
mv.SceneManager._scene = new mv.Scene_Map();
cek(A.aturDewa().ok && A.dewa() && party[0].hp === 100 && party[0].mp === 50, 'god mode menyala & mengisi HP/MP');
party[0].hp = 3; A.jagaDewa(); cek(party[0].hp === 100, 'god mode menjaga HP');
cek(A.aturDewa().ok && !A.dewa(), 'god mode mati');
cek(A.tembus().ok && tembusan && A.tembus().ok && !tembusan, 'tembus tembok bolak-balik');
cek(A.pulihkan().ok && party[1].pulih === 1, 'pulihkan party');
r = A.naikLevel(10);
cek(r.ok && party[0].level === 11 && party[1].level === 99, 'naik level: ' + r.pesan);
party[0].level = 99; cek(!A.naikLevel(10).ok, 'level maksimal');
k = konteks({ engine: 'MV', gold: true, fpsCap: true, capAwal: 0, cheat: false }, mv);
cek(!k.g.__OCG_MENU__.aturDewa().ok && !k.g.__OCG_MENU__.tembus().ok, 'tanpa cheat saat build: cheat ditolak');
console.log('ok');
"""
f_js = os.path.join(R, "menu.js"); tulis(f_js, P.JS_OCG_MENU)
f_uji = os.path.join(R, "uji_menu.js"); tulis(f_uji, UJI_JS)
r = subprocess.run([node, f_uji, f_js], capture_output=True, text=True)
assert r.returncode == 0 and r.stdout.strip() == "ok", r.stdout + r.stderr
print("  ok: logika js/ocg_menu.js (MV, MZ, TyranoScript, cheat)")

# ---------- js/ocg_gamepad.js: tombol PC, tombol buatan pemain, transparansi ----------
UJI_PAD = r"""
const vm = require('vm'), fs = require('fs');
const JS = fs.readFileSync(process.argv[2], 'utf8');
function cek(k, p) { if (!k) { console.error('GAGAL: ' + p); process.exit(1); } }
function konteks(cfg, toko) {
  toko = toko || {};
  const ev = [];
  class KeyboardEvent { constructor(t, o) { this.type = t; Object.assign(this, o); } }
  class MouseEvent { constructor(t, o) { this.type = t; Object.assign(this, o); } }
  class WheelEvent { constructor(t, o) { this.type = t; Object.assign(this, o); } }
  const kanvas = { dispatchEvent: (e) => ev.push(e) }, dengar = {};
  const g = {
    __OCG_PAD_CFG__: cfg, setTimeout: () => 0, setInterval: () => 7, clearInterval() {}, KeyboardEvent, MouseEvent, WheelEvent,
    innerWidth: 800, innerHeight: 450,
    localStorage: { getItem: (k) => (k in toko ? toko[k] : null), setItem: (k, v) => { toko[k] = String(v); }, removeItem: (k) => { delete toko[k]; } },
    document: { readyState: 'loading', addEventListener: (t, f) => { dengar[t] = f; }, dispatchEvent: (e) => ev.push(e), querySelectorAll: () => [],
                elementFromPoint: () => kanvas, querySelector: () => kanvas, dengar },
    Input: { _currentState: {}, keyMapper: { 16: 'shift', 90: 'ok', 88: 'escape', 13: 'ok' } },
  };
  g.window = g;
  vm.createContext(g);
  vm.runInContext(JS, g);
  return { g, ev, toko };
}
let k = konteks({ controlMode: 'gamepad', controller: { type: 'analog', opacity: 0.3 } });
const P = k.g.__OCG_PAD__;
cek(P && P.cfg().controller.type === 'analog' && P.cfg().controller.opacity === 0.3, 'konfigurasi build dipakai');
cek(P.cfg().buttons.length === 3 && P.cfg().buttons[2].code === 'ShiftLeft', 'tombol bawaan');
cek(P.tombolPC(16)[0] === 'Shift' && P.tombolPC(65)[3] === 'KeyA' && P.tombolPC(116)[0] === 'F5' && P.tombolPC(17)[2] === 'Control', 'daftar tombol PC');
P.tekan(16, true);
cek(k.g.Input._currentState.shift === true && k.ev.length === 1 && k.ev[0].type === 'keydown' && k.ev[0].keyCode === 16 && k.ev[0].shiftKey, 'Shift ditekan');
P.tekan(16, true); cek(k.ev.length === 1, 'tekan dua kali tidak mengulang keydown');
P.tekan(16, false); cek(k.g.Input._currentState.shift === false && k.ev[1].type === 'keyup', 'Shift dilepas');
P.tekan(65, true); cek(k.ev[2].key === 'a' && k.ev[2].code === 'KeyA' && k.ev[2].keyCode === 65, 'tombol A tanpa pemetaan RPG Maker tetap mengirim event keyboard');
// tombol mouse: klik kiri/kanan di titik terakhir yang disentuh, scroll wheel
cek(P.tombolPC(1001)[0] === 'Mouse L' && P.tombolPC(1005)[3] === 'gulir_bawah', 'daftar tombol mouse');
k.g.document.dengar.touchstart({ touches: [{ clientX: 300, clientY: 200 }], target: { closest: () => null } });
let n0 = k.ev.length; P.tekan(1001, true); P.tekan(1001, false);
let me = k.ev.slice(n0);
cek(me.map(e => e.type).join() === 'mousedown,mouseup,click' && me.every(e => e.button === 0 && e.clientX === 300 && e.clientY === 200), 'klik kiri: ' + JSON.stringify(me.map(e => [e.type, e.button, e.clientX, e.clientY])));
k.g.document.dengar.touchstart({ touches: [{ clientX: 5, clientY: 5 }], target: { closest: () => ({}) } });   // sentuhan di tombol pad tidak dicatat
n0 = k.ev.length; P.tekan(1002, true); P.tekan(1002, false); me = k.ev.slice(n0);
cek(me.map(e => e.type).join() === 'mousedown,mouseup,contextmenu' && me.every(e => e.button === 2 && e.clientX === 300), 'klik kanan: ' + JSON.stringify(me.map(e => [e.type, e.button, e.clientX])));
n0 = k.ev.length; P.tekan(1005, true); P.tekan(1005, false); me = k.ev.slice(n0);
cek(me.length === 1 && me[0].type === 'wheel' && me[0].deltaY === 100, 'scroll turun: ' + JSON.stringify(me.map(e => [e.type, e.deltaY])));
n0 = k.ev.length; P.tekan(1004, true); me = k.ev.slice(n0); P.tekan(1004, false);
cek(me.length === 1 && me[0].deltaY === -100, 'scroll naik');
// tata letak pemain (v2) mengalahkan build; nilai rusak dirapikan
const simpanan = JSON.stringify({ v: 2, controller: { type: 'dpad8', opacity: 5, scale: 1.2 }, btnScale: 1.4,
  buttons: [{ label: 'CTRL', action: 'custom', keyCode: 17, key: 'Control', code: 'ControlLeft', x: 50, y: 40, size: 46 }, null, { label: 'X', keyCode: 'aneh', action: 'hack' },
            { label: 'Gulir', action: 'custom', keyCode: 1004, x: 60, y: 40 }, { label: 'Y', keyCode: 999, action: 'mouse' }] });
k = konteks({ controller: { type: 'analog' } }, { ocg_pad_layout_v2: simpanan });
const c = k.g.__OCG_PAD__.cfg();
cek(c.controller.type === 'dpad8' && c.controller.opacity === 1 && c.controller.scale === 1.2 && c.btnScale === 1.4, 'tata letak pemain dipakai & dirapikan');
cek(c.buttons.length === 4 && c.buttons[0].label === 'CTRL' && c.buttons[1].action === 'custom' && c.buttons[1].keyCode === 0, 'tombol pemain dirapikan');
cek(c.buttons[2].keyCode === 1004 && c.buttons[2].action === 'mouse' && c.buttons[3].keyCode === 255 && c.buttons[3].action === 'custom', 'tombol mouse tersimpan, kode lain dibatasi');
// tata letak versi lama (v1) tetap terbaca
k = konteks({}, { ocg_pad_layout_v1: JSON.stringify({ controller: { x: 10, y: 50 }, buttons: [{ label: 'A', action: 'ok', keyCode: 90, x: 80, y: 70 }] }) });
cek(k.g.__OCG_PAD__.cfg().controller.x === 10 && k.g.__OCG_PAD__.cfg().buttons.length === 1, 'tata letak lama terbaca');
// build baru: preset dari aplikasi (+ tombol tambahan); Switch: A di kanan = konfirmasi
k = konteks({ preset: 'switch', extraButtons: [{ label: 'M', action: 'custom', keyCode: 77, key: 'm', x: 50, y: 30 }] }, {});
let cp = k.g.__OCG_PAD__.cfg();
cek(cp.preset === 'switch' && cp.buttons.length === 11 && cp.buttons[0].label === 'A' && cp.buttons[0].keyCode === 90 && cp.buttons[0].x === 90
    && cp.buttons[1].label === 'B' && cp.buttons[1].keyCode === 88 && cp.buttons[10].label === 'M', 'preset switch: ' + JSON.stringify(cp.buttons.map(b => b.label)));
k = konteks({ preset: 'retro' }, {}); cp = k.g.__OCG_PAD__.cfg();
cek(cp.buttons.map(b => b.label).join() === 'A,B,Start,Select', 'preset retro');
k = konteks({ preset: 'xbox', buttons: [{ label: 'Z', action: 'ok', keyCode: 90 }] }, {});
cek(k.g.__OCG_PAD__.cfg().buttons.length === 1, 'build lama dengan daftar tombol tetap dipakai');
console.log('ok');
"""
f_pad = os.path.join(R, "pad.js"); tulis(f_pad, P.JS_OCG_GAMEPAD)
f_uji_pad = os.path.join(R, "uji_pad.js"); tulis(f_uji_pad, UJI_PAD)
r = subprocess.run([node, f_uji_pad, f_pad], capture_output=True, text=True)
assert r.returncode == 0 and r.stdout.strip() == "ok", r.stdout + r.stderr
r = subprocess.run([node, "--check", f_pad], capture_output=True, text=True)
assert r.returncode == 0, r.stderr
print("  ok: logika js/ocg_gamepad.js (tombol PC, klik & scroll mouse, tombol buatan pemain, tata letak)")

# ---------- panel Atur kontroler & menu game di DOM tiruan (klik sungguhan lewat event) ----------
DOM = os.path.join(os.path.dirname(os.path.abspath(__file__)), "dom_tiruan.js")
UJI_PAD_DOM = r"""const vm = require('vm'), fs = require('fs'); const { buatDokumen } = require(process.argv[3]);
const JS = fs.readFileSync(process.argv[2], 'utf8');
function cek(k, p) { if (!k) { console.error('GAGAL: ' + p); process.exit(1); } }
const toko = {}; const doc = buatDokumen(); let jawabPrompt = 'LARI';
class KeyboardEvent { constructor(t, o) { this.type = t; Object.assign(this, o); } }
const g = { __OCG_PAD_CFG__: { controlMode: 'gamepad', controller: { type: 'dpad', opacity: 0.45 } }, document: doc, KeyboardEvent,
  setTimeout: () => 0, clearTimeout() {}, innerWidth: 800, innerHeight: 450, addEventListener() {}, prompt: () => jawabPrompt,
  localStorage: { getItem: k => (k in toko ? toko[k] : null), setItem: (k, v) => { toko[k] = String(v); }, removeItem: k => { delete toko[k]; } },
  Input: { _currentState: {}, keyMapper: { 16: 'shift', 90: 'ok', 88: 'escape' }, clear() {} },
  TouchInput: { _onTouchStart() {}, _onMouseDown() {} } };
g.window = g; vm.createContext(g); vm.runInContext(JS, g);
const $ = id => doc.getElementById(id);
cek($('ocg-root') && $('ocg-pad-area') && $('ocg-btn-atur') && $('ocg-btn-vis'), 'HUD terpasang');
const area = $('ocg-pad-area');
cek(area.querySelectorAll('.ocg-vbtn').length >= 4 + 3, 'D-Pad 4 + 3 tombol: ' + area.querySelectorAll('.ocg-vbtn').length);
cek(String($('ocg-root').style['--op']) === '0.45', 'opasitas awal: ' + JSON.stringify(area.style));
$('ocg-btn-atur').click();
const atur = $('ocg-atur'); cek(atur.classList.contains('on'), 'panel atur terbuka');
const klik = sel => { const b = atur.querySelectorAll(sel); cek(b.length, 'ada ' + sel); return b; };
klik('[data-jenis]').find(b => b.getAttribute('data-jenis') === 'analog').click();
cek(g.__OCG_PAD__.cfg().controller.type === 'analog' && $('ocg-analog') && $('ocg-knob'), 'ganti ke analog');
klik('[data-op]').find(b => b.getAttribute('data-op') === '0.2').click();
cek(g.__OCG_PAD__.cfg().controller.opacity === 0.2 && String($('ocg-root').style['--op']) === '0.2', 'opasitas 20%');
klik('[data-skalab]').find(b => b.getAttribute('data-skalab') === '1.4').click();
cek(g.__OCG_PAD__.cfg().btnScale === 1.4, 'ukuran tombol');
// bar tombol (Atur/Sembunyikan) bisa dipindah agar tidak menutupi menu game; letaknya tersimpan
cek($('ocg-btn-geser'), 'pegangan geser bar');
klik('[data-bar]').find(b => b.getAttribute('data-bar') === '2').click();
cek(JSON.parse(toko.ocg_topbar_pos).y === 90 && String($('ocg-topbar').style.top) === '90%', 'bar dipindah ke bawah: ' + toko.ocg_topbar_pos);
klik('[data-bar]').find(b => b.getAttribute('data-bar') === '0').click();
cek(!toko.ocg_topbar_pos && !$('ocg-topbar').style.top, 'bar kembali ke atas tengah');
// seret lewat pegangan: letak baru tersimpan (rect tiruan: kiri 0, lebar 100 -> pusat 50 px + geser)
const bar = $('ocg-topbar'), pg = $('ocg-btn-geser');
bar.fire('touchstart', { target: pg, touches: [{ clientX: 50, clientY: 10 }] });
bar.fire('touchmove', { target: pg, touches: [{ clientX: 450, clientY: 210 }] });
cek(bar.classList.contains('seret') && String(bar.style.left) === '56.25%', 'bar ikut diseret: ' + bar.style.left);
bar.fire('touchend', { target: pg, touches: [], changedTouches: [{ clientX: 450, clientY: 210 }] });
cek(toko.ocg_topbar_pos && !bar.classList.contains('seret'), 'letak seretan tersimpan: ' + toko.ocg_topbar_pos);
toko.ocg_topbar_pos && delete toko.ocg_topbar_pos;
// ketuk tombol bar (bukan pegangan) lalu ketuk di tempat lain: bar TIDAK ikut pindah (mouse tiruan sesudah sentuhan,
// mouseup yang tertahan lapisan gamepad, dan seretan dari tombol selain pegangan diabaikan)
const kiriAwal = String(bar.style.left), vis = $('ocg-btn-vis');
const docFire = (t, ev) => (doc.ls[t] || []).forEach(f => f(Object.assign({ type: t, target: doc, preventDefault() {}, stopPropagation() {} }, ev)));
bar.fire('touchstart', { target: vis, touches: [{ clientX: 60, clientY: 10 }] });
bar.fire('touchend', { target: vis, touches: [], changedTouches: [{ clientX: 60, clientY: 10 }] });
bar.fire('mousedown', { target: vis, clientX: 60, clientY: 10, button: 0, buttons: 1 });
docFire('mousemove', { clientX: 700, clientY: 400, buttons: 0 });
docFire('mousemove', { clientX: 700, clientY: 400, buttons: 1 });
cek(String(bar.style.left) === kiriAwal && !bar.classList.contains('seret') && !toko.ocg_topbar_pos, 'ketukan biasa tidak memindah bar: ' + bar.style.left);
bar.fire('touchstart', { target: vis, touches: [{ clientX: 60, clientY: 10 }] });
bar.fire('touchmove', { target: vis, touches: [{ clientX: 400, clientY: 300 }] });
bar.fire('touchend', { target: vis, touches: [], changedTouches: [{ clientX: 400, clientY: 300 }] });
cek(String(bar.style.left) === kiriAwal && !toko.ocg_topbar_pos, 'seret dari tombol selain pegangan tidak memindah bar');
// mouse sungguhan (tanpa sentuhan): seret lewat pegangan tetap bisa, dan berhenti saat tombol mouse dilepas
vm.runInContext('var __dn = Date.now; Date.now = function () { return __dn() + 5000; };', g);
bar.fire('mousedown', { target: pg, clientX: 50, clientY: 10, button: 0, buttons: 1 });
docFire('mousemove', { clientX: 250, clientY: 110, buttons: 1 });
cek(bar.classList.contains('seret'), 'mouse menyeret lewat pegangan');
docFire('mouseup', { clientX: 250, clientY: 110, button: 0 });
const kiriMouse = String(bar.style.left);
docFire('mousemove', { clientX: 700, clientY: 400, buttons: 0 });
cek(!bar.classList.contains('seret') && String(bar.style.left) === kiriMouse && toko.ocg_topbar_pos, 'seretan mouse berhenti saat dilepas');
vm.runInContext('Date.now = __dn;', g);
toko.ocg_topbar_pos && delete toko.ocg_topbar_pos;
klik('[data-bar]').find(b => b.getAttribute('data-bar') === '1').click();
// tambah tombol Shift... pakai Ctrl
klik('[data-a]').find(b => b.getAttribute('data-a') === 'tambah').click();
const kode = atur.querySelectorAll('[data-kode]'); cek(kode.length > 60, 'daftar tombol PC: ' + kode.length);
kode.find(b => b.getAttribute('data-kode') === '17').click();
let c = g.__OCG_PAD__.cfg(); cek(c.buttons.length === 4 && c.buttons[3].label === 'Ctrl' && c.buttons[3].code === 'ControlLeft', 'tombol Ctrl ditambah');
// ganti tombol PC dari tombol ke-4 jadi F5, namanya ikut
klik('[data-ganti]').find(b => b.getAttribute('data-ganti') === '3').click();
atur.querySelectorAll('[data-kode]').find(b => b.getAttribute('data-kode') === '116').click();
c = g.__OCG_PAD__.cfg(); cek(c.buttons[3].label === 'F5' && c.buttons[3].keyCode === 116, 'ganti ke F5');
klik('[data-nama]').find(b => b.getAttribute('data-nama') === '3').click();
cek(g.__OCG_PAD__.cfg().buttons[3].label === 'LARI', 'nama tombol diganti');
const tbl = $('ocg-pad-area').querySelectorAll('.ocg-vbtn').find(b => b.getAttribute('data-kc') === '116' || b.getAttribute('data-code') === '116');
cek(tbl, 'tombol F5 tampil di layar');
// sentuh tombol itu -> event keyboard F5
doc.titik = tbl; $('ocg-pad-area').fire('touchstart', { touches: [{ clientX: 1, clientY: 1 }], changedTouches: [{ identifier: 1, clientX: 1, clientY: 1 }] });
cek(doc.ev.some(e => e.type === 'keydown' && e.keyCode === 116 && e.key === 'F5'), 'sentuh -> keydown F5: ' + JSON.stringify(doc.ev.map(e => [e.type, e.keyCode])));
doc.titik = null; $('ocg-pad-area').fire('touchend', { touches: [], changedTouches: [{ identifier: 1 }] });
cek(doc.ev.some(e => e.type === 'keyup' && e.keyCode === 116), 'lepas -> keyup F5');
// analog: arah dari sudut jari terhadap pusat (rect tiruan 0..100 -> pusat 50,50), geser memutar tanpa angkat jari
const st = g.Input._currentState, area2 = $('ocg-pad-area'), jari = (tp, x, y) => area2.fire(tp, { touches: tp === 'touchend' ? [] : [{ identifier: 7, clientX: x, clientY: y }], changedTouches: [{ identifier: 7, clientX: x, clientY: y }] });
doc.titik = $('ocg-analog'); jari('touchstart', 95, 52); doc.titik = null;
cek(st.right && !st.up && !st.down, 'analog kanan: ' + JSON.stringify(st));
jari('touchmove', 140, -40);          // keluar gambar, condong kanan-atas 45°: masih terbaca
cek(st.right && st.up, 'analog diagonal kanan-atas walau jari di luar gambar: ' + JSON.stringify(st));
jari('touchmove', 52, 2);
cek(st.up && !st.right, 'geser memutar ke atas: ' + JSON.stringify(st));
jari('touchmove', 10, 50);
cek(st.left && !st.up, 'lalu ke kiri: ' + JSON.stringify(st));
cek(/translate\(-/.test(String($('ocg-knob').style.transform)) && $('ocg-knob').classList.contains('pegang'), 'kenop ikut jari');
jari('touchend', 10, 50);
cek(!st.left && !st.up && !st.right && !st.down && String($('ocg-knob').style.transform) === 'translate(0,0)', 'lepas -> semua arah dilepas, kenop kembali');
// zona mati di tengah: sentuhan tepat di pusat tidak menekan arah apa pun
doc.titik = $('ocg-analog'); jari('touchstart', 52, 51); doc.titik = null;
cek(!st.left && !st.up && !st.right && !st.down, 'zona mati di tengah');
jari('touchend', 52, 51);
const simpan = JSON.parse(toko.ocg_pad_layout_v2); cek(simpan.v === 2 && simpan.buttons.length === 4 && simpan.controller.opacity === 0.2, 'tersimpan di HP');
klik('[data-hapus]').find(b => b.getAttribute('data-hapus') === '0').click();
cek(g.__OCG_PAD__.cfg().buttons.length === 3, 'hapus tombol');
klik('[data-a]').find(b => b.getAttribute('data-a') === 'posisi').click();
cek($('ocg-root').classList.contains('mode-edit') && !atur.classList.contains('on'), 'mode ubah posisi');
$('ocg-btn-vis').click(); cek(!$('ocg-root').classList.contains('mode-edit'), 'simpan posisi');
$('ocg-btn-atur').click(); klik('[data-a]').find(b => b.getAttribute('data-a') === 'reset').click();
c = g.__OCG_PAD__.cfg(); cek(c.controller.type === 'dpad' && c.buttons.length === 3 && !toko.ocg_pad_layout_v2, 'kembali ke bawaan');
cek(!toko.ocg_topbar_pos, 'letak bar ikut kembali ke bawaan');
// preset tata letak di panel Atur
klik('[data-preset]').find(b => b.getAttribute('data-preset') === 'xbox').click();
c = g.__OCG_PAD__.cfg();
cek(c.preset === 'xbox' && c.buttons.length === 10 && c.buttons[0].label === 'A' && c.buttons[0].keyCode === 90 && c.buttons[4].label === 'LB', 'preset xbox');
cek(JSON.parse(toko.ocg_pad_layout_v2).preset === 'xbox', 'preset tersimpan');
klik('[data-ganti]').find(b => b.getAttribute('data-ganti') === '3').click();
atur.querySelectorAll('[data-kode]').find(b => b.getAttribute('data-kode') === '116').click();
klik('[data-preset]').find(b => b.getAttribute('data-preset') === 'ps').click();
c = g.__OCG_PAD__.cfg();
cek(c.buttons[0].label === '\u2715' && c.buttons[3].label === '\u25B3' && c.buttons[3].keyCode === 116, 'ps: simbol berganti, tombol PC yang diatur tetap');
klik('[data-preset]').find(b => b.getAttribute('data-preset') === 'switch').click();
c = g.__OCG_PAD__.cfg();
cek(c.buttons[0].label === 'A' && c.buttons[0].action === 'ok' && c.buttons[1].label === 'B' && c.buttons[1].action === 'escape', 'switch: A konfirmasi di kanan');
klik('[data-preset]').find(b => b.getAttribute('data-preset') === 'retro').click();
cek(g.__OCG_PAD__.cfg().buttons.length === 4 && $('ocg-pad-area').querySelectorAll('.ocg-act-btn').length === 4, 'retro: 4 tombol tampil');
klik('[data-a]').find(b => b.getAttribute('data-a') === 'reset').click();
klik('[data-a]').find(b => b.getAttribute('data-a') === 'tutup').click(); cek(!atur.classList.contains('on'), 'tutup');
$('ocg-btn-vis').click(); cek($('ocg-pad-area').classList.contains('sembunyi') && toko.ocg_gamepad_visible === 'false', 'sembunyikan');
console.log('ok');
"""
UJI_MENU_DOM = r"""const vm = require('vm'), fs = require('fs'); const { buatDokumen } = require(process.argv[4]);
const PAD = fs.readFileSync(process.argv[2], 'utf8'), MENU = fs.readFileSync(process.argv[3], 'utf8');
function cek(k, p) { if (!k) { console.error('GAGAL: ' + p); process.exit(1); } }
const toko = {}; const doc = buatDokumen();
class KeyboardEvent { constructor(t, o) { this.type = t; Object.assign(this, o); } }
class Scene_Map {}
const aktor = { hp: 1, mhp: 50, mp: 0, mmp: 9, level: 3, setHp(v) { this.hp = v; }, setMp(v) { this.mp = v; }, recoverAll() { this.hp = 50; }, maxLevel: () => 99, changeLevel(v) { this.level = v; } };
let tembusan = false;
const g = { __OCG_PAD_CFG__: { controlMode: 'gamepad' }, __OCG_MENU_CFG__: { engine: 'MV', gold: true, fpsCap: true, cheat: true },
  document: doc, KeyboardEvent, Scene_Map, tunda: [], setTimeout: f => g.tunda.push(f), setInterval: () => 1, clearInterval() {}, clearTimeout() {}, innerWidth: 800, innerHeight: 450,
  wls: {}, addEventListener(t, f, o) { (g.wls[t] = g.wls[t] || []).push([f, o]); },
  localStorage: { getItem: k => (k in toko ? toko[k] : null), setItem: (k, v) => { toko[k] = String(v); }, removeItem: k => { delete toko[k]; } },
  Input: { _currentState: {}, keyMapper: {}, clear() {} }, TouchInput: { _onTouchStart() {} },
  SceneManager: { _scene: new Scene_Map(), _deltaTime: 1 / 60 }, $gameSwitches: { setValue() {}, value() {} },
  $gameParty: { members: () => [aktor], gainGold() {}, gold: () => 0, maxGold: () => 99999999 },
  $gamePlayer: { isThrough: () => tembusan, setThrough(v) { tembusan = v; } } };
g.window = g; vm.createContext(g); vm.runInContext(PAD, g); vm.runInContext(MENU, g);
const $ = id => doc.getElementById(id);
cek($('ocg-menu-btn') && $('ocg-m-dewa') && $('ocg-m-pad'), 'menu game terpasang');
$('ocg-menu-btn').click();
cek($('ocg-menu-panel').classList.contains('on') && $('ocg-m-pad-baris').style.display === 'flex', 'tombol Atur kontroler tampil');
$('ocg-m-dewa').click(); cek(aktor.hp === 50 && $('ocg-m-dewa').textContent === 'God mode: nyala', 'god mode dari menu: ' + $('ocg-m-pesan').textContent);
$('ocg-m-tembus').click(); cek(tembusan && $('ocg-m-tembus').classList.contains('on'), 'tembus dari menu');
$('ocg-m-level').click(); cek(aktor.level === 13, 'level dari menu');
$('ocg-m-pad').click(); cek(!$('ocg-menu-panel').classList.contains('on') && $('ocg-atur').classList.contains('on'), 'menu -> panel atur kontroler');
// sembunyikan tombol menu: menu tetap bisa dibuka (tombol Menu di bar gamepad)
$('ocg-atur').classList.remove('on');
cek($('ocg-btn-menu') && $('ocg-btn-menu').style.display === 'none', 'tombol Menu gamepad tersembunyi selama tombol menu tampil');
$('ocg-menu-btn').click(); $('ocg-m-sembunyi').click();
cek($('ocg-menu-btn').classList.contains('sembunyi') && $('ocg-m-sembunyi').textContent === 'Tampilkan tombol menu', 'tombol menu disembunyikan');
cek(/bar gamepad/.test($('ocg-m-pesan').textContent) && JSON.parse(toko.ocg_menu_v1).tombol === false, 'pesan cara membuka lagi');
cek($('ocg-btn-menu').style.display === 'inline-block', 'tombol Menu muncul di bar gamepad');
// menu lebih tinggi dari layar (landscape): tinggi kartu dibatasi, isi bisa digulir, Tutup di luar bagian yang digulir
const gayaMenu = doc.head.children.map(x => x.textContent || '').join('\n');
cek(/\.ocg-m-kartu \{[^}]*max-height: 100%[^}]*flex-direction: column/.test(gayaMenu) && /\.ocg-m-isi \{[^}]*overflow-y: auto/.test(gayaMenu), 'kartu menu dibatasi setinggi layar dan isinya bisa digulir');
cek(/\.ocg-a-kartu \{[^}]*max-height: 100%/.test(gayaMenu) && /\.ocg-a-kepala \{[^}]*position: sticky/.test(gayaMenu), 'panel atur kontroler: Tutup menempel di atas');
cek(/ocg-m-kepala[\s\S]*ocg-m-tutup[\s\S]*ocg-m-isi/.test(MENU), 'tombol Tutup di kepala menu, di luar isi yang digulir');
$('ocg-m-tutup').click(); cek(!$('ocg-menu-panel').classList.contains('on'), 'menu ditutup');
cek($('ocg-menu-btn').classList.contains('hilang') && /#ocg-menu-btn\.hilang \{[^}]*pointer-events: none/.test(gayaMenu), 'ada bar gamepad: tombol tersembunyi tidak menelan ketukan');
$('ocg-btn-menu').click(); cek($('ocg-menu-panel').classList.contains('on'), 'tombol Menu di bar gamepad membuka menu');
$('ocg-m-tutup').click();
// 3 jari tidak lagi membuka menu
const kirim = (t, e) => (g.wls[t] || []).forEach(x => x[0](Object.assign({ type: t, preventDefault() {}, stopPropagation() {} }, e)));
kirim('touchstart', { touches: [{ clientX: 300, clientY: 200 }, { clientX: 1, clientY: 1 }, { clientX: 2, clientY: 2 }] });
cek(!$('ocg-menu-panel').classList.contains('on'), '3 jari tidak membuka menu');
$('ocg-btn-menu').click();
$('ocg-m-sembunyi').click();
cek(!$('ocg-menu-btn').classList.contains('sembunyi') && $('ocg-btn-menu').style.display === 'none', 'tombol menu tampil lagi');
$('ocg-m-tutup').click();
// tahan lama lalu geser: tombol pindah (rect tiruan 100 x 100), klik susulan tidak membuka menu, letak tersimpan
const sentuh = (x, y) => ({ touches: [{ clientX: x, clientY: y }] });
kirim('touchstart', sentuh(20, 20)); kirim('touchmove', sentuh(400, 200)); g.tunda.splice(0).forEach(f => f()); kirim('touchmove', sentuh(400, 200)); kirim('touchend', sentuh(400, 200));
cek(!$('ocg-menu-btn').style.left && !JSON.parse(toko.ocg_menu_v1).letak.menu, 'geseran cepat tidak memindah tombol');
kirim('touchstart', sentuh(20, 20)); g.tunda.splice(0).forEach(f => f());
cek($('ocg-menu-btn').classList.contains('seret'), 'tahan lama: siap dipindah');
kirim('touchmove', sentuh(400, 180)); kirim('touchend', sentuh(400, 180));
cek($('ocg-menu-btn').style.left === '350px' && $('ocg-menu-btn').style.top === '130px' && !$('ocg-menu-btn').classList.contains('seret'), 'tombol pindah: ' + $('ocg-menu-btn').style.left);
$('ocg-menu-btn').click(); cek(!$('ocg-menu-panel').classList.contains('on'), 'klik susulan sesudah memindah diabaikan');
cek(JSON.stringify(JSON.parse(toko.ocg_menu_v1).letak.menu) === '{"x":0.5,"y":0.4}', 'letak tersimpan: ' + toko.ocg_menu_v1);
// angka FPS: tetap tembus sentuhan, tetapi bisa dipindah; tidak bisa keluar layar
$('ocg-menu-btn').getBoundingClientRect = () => ({ left: 350, top: 130, right: 386, bottom: 166, width: 36, height: 36 });
$('ocg-m-fps').click(); cek(JSON.parse(toko.ocg_menu_v1).fps === true, 'FPS tampil');
g.tunda.splice(0); kirim('touchstart', sentuh(60, 20)); g.tunda.splice(0).forEach(f => f()); kirim('touchmove', sentuh(799, 449)); kirim('touchend', sentuh(799, 449));
cek($('ocg-fps').style.left === '700px' && $('ocg-fps').style.top === '350px' && JSON.parse(toko.ocg_menu_v1).letak.fps, 'FPS pindah dan tetap di dalam layar: ' + $('ocg-fps').style.left);
cek(/#ocg-fps \{[^}]*pointer-events: none/.test(gayaMenu), 'angka FPS tidak menelan ketukan');
console.log('ok');
"""
f_menu = os.path.join(R, "menu.js"); tulis(f_menu, P.JS_OCG_MENU)
f1 = os.path.join(R, "uji_pad_dom.js"); tulis(f1, UJI_PAD_DOM)
f2 = os.path.join(R, "uji_menu_dom.js"); tulis(f2, UJI_MENU_DOM)
r = subprocess.run([node, f1, f_pad, DOM], capture_output=True, text=True)
assert r.returncode == 0 and r.stdout.strip() == "ok", r.stdout + r.stderr
print("  ok: panel Atur kontroler (jenis, transparansi, ukuran, letak bar tombol, tambah/ganti/nama/hapus tombol PC, ubah posisi, bawaan)")
r = subprocess.run([node, f2, f_pad, f_menu, DOM], capture_output=True, text=True)
assert r.returncode == 0 and r.stdout.strip() == "ok", r.stdout + r.stderr
print("  ok: menu game (cheat, Atur kontroler, tombol menu disembunyikan tetap bisa dibuka lagi)")
print("LULUS tes_menu_ringan")
