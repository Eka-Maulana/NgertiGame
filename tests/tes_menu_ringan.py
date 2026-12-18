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
assert g2["switch"] == [2, 55, 60, 91, 92] and g2["sumber"] == "nama+plugin", g2
assert "termasuk plugin galeri" in P.ringkas_menu_ringan({"galeri": g2})
c2 = P.konfigurasi_menu_ringan({"menu_ringan": True}, "MZ", MV2)
assert "plugin" not in c2["galeri"] and "contoh" not in c2["galeri"], c2
print("  ok: switch galeri dari plugin galeri MV/MZ")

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
print("  ok: galeri CG TyranoScript")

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
                        "kontrol": "mati", "menu_ringan": True, "fps_batas": 60})
log = buf.getvalue()
hasil = P.file_apk_web(pr)
if not os.path.exists(hasil):
    hasil = hasil[:-4] + "_belum_ditandatangani.apk"          # tanpa apksigner
assert os.path.exists(hasil), log[-1500:]
assert "menu ringan: galeri 8 switch, +gold, FPS, batas FPS" in log, log[-1500:]
with zipfile.ZipFile(hasil) as z:
    nm = z.namelist()
    assert nm.count("assets/www/js/ocg_menu.js") == 1 and "assets/www/js/ocg_gamepad.js" not in nm
    assert z.read("assets/www/js/ocg_menu.js").decode("utf-8") == P.JS_OCG_MENU
    idx = z.read("assets/www/index.html")
    cfg_apk = json.loads(idx.split(b"window.__OCG_MENU_CFG__ = ", 1)[1].split(b";</script>", 1)[0])
    assert cfg_apk["galeri"]["switch"] == [2, 3, 4, 5, 9, 10, 11, 13] and cfg_apk["capAwal"] == 60, cfg_apk
    atur = json.loads(z.read("assets/oct_pembungkus.json"))
    assert atur["menu_ringan"] is True and atur["gamepad"] == "mati"
print("  ok: APK web (menu ringan tanpa gamepad)")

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
console.log('ok');
"""
f_js = os.path.join(R, "menu.js"); tulis(f_js, P.JS_OCG_MENU)
f_uji = os.path.join(R, "uji_menu.js"); tulis(f_uji, UJI_JS)
r = subprocess.run([node, f_uji, f_js], capture_output=True, text=True)
assert r.returncode == 0 and r.stdout.strip() == "ok", r.stdout + r.stderr
print("  ok: logika js/ocg_menu.js (MV, MZ, TyranoScript)")
print("LULUS tes_menu_ringan")
