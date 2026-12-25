"""Game MZ dengan file bahasa CSV (plugin Chimaki_Lang): dialog di event hanya kunci \\T[kunci], kalimatnya di csv/*.csv.
Ambil teks mengambil kolom bahasa sumber, baris event yang hanya kunci dilewati, Inject menulis terjemahan ke semua
kolom bahasa dengan format CSV yang tetap sah (koma, kutip, baris baru, BOM).
Pakai: python tests/tes_lang_csv.py <folder_kerja>"""
import os, sys, json, shutil, io, csv, contextlib
R = os.path.abspath(sys.argv[1]); shutil.rmtree(R, ignore_errors=True); os.makedirs(R)
os.environ["PENERJEMAH_ROOT"] = R
os.environ["PENERJEMAH_TES"] = "1"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import penerjemah as P
P.muat_pengaturan()
P.SET["qa_sebelum_inject"] = False
P.SET["bahasa_sumber"] = "otomatis"


def tulis(p, data):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "wb") as f:
        f.write(data if isinstance(data, bytes) else data.encode("utf-8"))


G = os.path.join(R, "_game", "Chimaki MZ")
tulis(os.path.join(G, "index.html"), "<html><body><script src='js/main.js'></script></body></html>")
tulis(os.path.join(G, "js", "main.js"), "// main")
tulis(os.path.join(G, "js", "rmmz_core.js"), "// core")
plug = [{"name": "utils/Chimaki_Lang", "status": True, "description": "", "parameters": {
    "defaultLang": "tw", "allLang": "['tw','cn','en','ja']", "loadfileName": "['ui','story']"}}]
tulis(os.path.join(G, "js", "plugins.js"), "var $plugins =\n" + json.dumps(plug, ensure_ascii=False) + ";\n")
tulis(os.path.join(G, "js", "plugins", "utils", "Chimaki_Lang.js"), "// lang")
sistem = {"gameTitle": "Tes", "hasEncryptedImages": False, "hasEncryptedAudio": False, "terms": {"basic": [], "commands": [], "params": [], "messages": {}},
          "elements": [], "skillTypes": [], "weaponTypes": [], "armorTypes": [], "equipTypes": [], "currencyUnit": "G", "advanced": {}}
tulis(os.path.join(G, "data", "System.json"), json.dumps(sistem))
for n in ("Actors", "Classes", "Skills", "Items", "Weapons", "Armors", "Enemies", "States", "Troops", "Animations", "Tilesets"):
    tulis(os.path.join(G, "data", n + ".json"), "[null]")
tulis(os.path.join(G, "data", "MapInfos.json"), "[null]")
ce = [None, {"id": 1, "name": "cerita", "list": [
    {"code": 101, "indent": 0, "parameters": ["", 0, 0, 2, "\\T[name_1003]"]},
    {"code": 401, "indent": 0, "parameters": ["\\T[w1_con_1083]"]},
    {"code": 101, "indent": 0, "parameters": ["", 0, 0, 2, ""]},
    {"code": 401, "indent": 0, "parameters": ["\\C[2]Kalimat biasa di event\\C[0]"]},
    {"code": 108, "indent": 0, "parameters": ["我：這是給開發者看的註解"]},
    {"code": 0, "indent": 0, "parameters": []}]}]
tulis(os.path.join(G, "data", "CommonEvents.json"), json.dumps(ce, ensure_ascii=False))
story = ("\ufeffid,tw,cn,en,ja\r\n"
         "w1_con_1083,\"你好，旅人。\n今天天氣真好\",你好，旅人。,\"Hello, traveler.\",こんにちは\r\n"
         "w1_con_1084,\"他說：\"\"走吧\"\"\",他说走吧,\"He said \"\"let's go\"\"\",\r\n"
         ",空的鍵,,,\r\n"
         "w1_con_1085,,,,\r\n")
tulis(os.path.join(G, "csv", "story.csv"), story)
tulis(os.path.join(G, "csv", "ui.csv"), "id,tw,cn,en,ja\nname_1003,結衣,结衣,Yui,ユイ\nsystem_save,存檔,存档,Save,セーブ\n")
tulis(os.path.join(G, "csv", "lain.csv"), "id,tw\nx,不該被讀取\n")

pr = P.siapkan_game(G)
assert pr.engine == "MZ", pr.engine
info = P.info_lang_csv(pr)
assert info and [n for n, _ in info["files"]] == ["ui", "story"] and info["default"] == "tw", info
with contextlib.redirect_stdout(io.StringIO()) as buf:
    es = P.mv_ekstrak(pr)
out = buf.getvalue()
ori = {e["original"]: e for e in es}
assert "\\T[w1_con_1083]" not in ori and "\\T[name_1003]" not in ori, sorted(ori)
assert "\\C[2]Kalimat biasa di event\\C[0]" in ori
assert "你好，旅人。\n今天天氣真好" in ori and '他說："走吧"' in ori and "結衣" in ori and "存檔" in ori, sorted(ori)
assert "空的鍵" not in ori and "不該被讀取" not in ori
assert ori["結衣"]["kind"] == "nama" and ori["你好，旅人。\n今天天氣真好"]["file"] == "csv/story.csv"
assert "kunci" in out and "file bahasa csv" in out, out
print("  ok: kolom tw diambil dari csv yang dipakai plugin; baris event yang hanya kunci dilewati; komentar tidak diambil")

P.SET["bahasa_sumber"] = "Inggris"
with contextlib.redirect_stdout(io.StringIO()):
    es_en = P.mv_ekstrak(pr)
assert "Hello, traveler." in {e["original"] for e in es_en}
P.SET["bahasa_sumber"] = "otomatis"
print("  ok: bahasa sumber Inggris memakai kolom en")

tl = {"你好，旅人。\n今天天氣真好": "Halo, pengelana.\nCuaca hari ini cerah", '他說："走吧"': 'Dia bilang: "Ayo"', "結衣": "Yui",
      "存檔": "Simpan", "\\C[2]Kalimat biasa di event\\C[0]": "\\C[2]Kalimat biasa\\C[0]"}
for e in es:
    e["translation"] = tl.get(e["original"], "")
P.simpan_teks(pr, {"engine": "MZ", "varian": "", "entries": es})
with contextlib.redirect_stdout(io.StringIO()):
    hasil = P.aksi_inject(pr, None)
assert hasil is True, hasil
raw = open(os.path.join(G, "csv", "story.csv"), "rb").read()
assert raw.startswith(b"\xef\xbb\xbf") and b"\r\n" in raw
rows = list(csv.reader(io.StringIO(raw.decode("utf-8-sig"), newline="")))
assert rows[0] == ["id", "tw", "cn", "en", "ja"]
assert rows[1] == ["w1_con_1083"] + ["Halo, pengelana.\nCuaca hari ini cerah"] * 4, rows[1]
assert rows[2] == ["w1_con_1084"] + ['Dia bilang: "Ayo"'] * 4, rows[2]
assert rows[3][1] == "空的鍵" and rows[4] == ["w1_con_1085", "", "", "", ""]
ui = list(csv.reader(open(os.path.join(G, "csv", "ui.csv"), encoding="utf-8", newline="")))
assert ui[1] == ["name_1003", "Yui", "Yui", "Yui", "Yui"] and ui[2][1:] == ["Simpan"] * 4, ui
assert "不該被讀取" in open(os.path.join(G, "csv", "lain.csv"), encoding="utf-8").read()
asli = os.path.join(pr.asli, "csv", "story.csv")
assert os.path.exists(asli) and open(asli, "rb").read() == story.encode("utf-8"), "cadangan csv asli"
ce2 = json.load(open(os.path.join(G, "data", "CommonEvents.json"), encoding="utf-8"))
assert ce2[1]["list"][1]["parameters"][0] == "\\T[w1_con_1083]"
print("  ok: Inject menulis ke semua kolom bahasa, CSV tetap sah (kutip, koma, baris baru, BOM), file asli dicadangkan")
# APK: daftar file untuk fs tiruan; fs tiruan memindai folder (mis. Audio/voice) tanpa beralih ke readFileSync
import zipfile, subprocess, struct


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
tulis(os.path.join(G, "Audio", "voice", "con_asa_1.enc"), b"x")
tulis(os.path.join(G, "Audio", "voice", "sub", "con_asa_2.enc"), b"x")
with contextlib.redirect_stdout(io.StringIO()):
    P.aksi_apk_web(pr, {"sumber": "asli", "nama": "Uji Lang", "orientasi": "landscape", "layar": "normal", "kontrol": "mati",
                        "menu_ringan": False, "cheat": False, "kompres": False, "tl_main": False})
hasil_apk = P.file_apk_web(pr)
if not os.path.exists(hasil_apk):
    hasil_apk = hasil_apk[:-4] + "_belum_ditandatangani.apk"
with zipfile.ZipFile(hasil_apk) as z:
    daftar = json.loads(z.read("assets/www/oct_daftar.json"))
assert "csv/story.csv" in daftar and "Audio/voice/sub/con_asa_2.enc" in daftar and not any(d.startswith("oct_") for d in daftar), daftar[:20]
js = P._js_android("MZ", False)
uji = r"""
const vm = require('vm');
const daftar = JSON.parse(process.argv[2]);
function XHR() {} XHR.prototype.open = function (m, u, a) { this.u = u; };
XHR.prototype.send = function () { if (this.u === 'oct_daftar.json') { this.status = 200; this.responseText = JSON.stringify(daftar); } else { this.status = 404; this.responseText = ''; } };
const g = { console, setTimeout, setInterval: () => 0, clearInterval() {}, addEventListener() {}, XMLHttpRequest: XHR,
  location: { origin: 'https://appassets.androidplatform.net' }, decodeURIComponent, JSON, Object, String, Array, Date, Error, Proxy, Symbol };
g.window = g; vm.createContext(g); vm.runInContext(process.argv[1], g);
const r = vm.runInContext(`(function(){
  var fs = require('fs'), path = require('path');
  var base = path.dirname(process.mainModule.filename), p = path.join(base, 'audio/voice');
  var out = {ada: fs.existsSync(p), fileAda: fs.existsSync(path.join(p, 'con_asa_1.enc')), semua: []};
  var kumpul = function (dir) { fs.readdirSync(dir).forEach(function (n) { var full = path.join(dir, n);
    if (fs.statSync(full).isDirectory()) kumpul(full); else out.semua.push(path.relative(p, full)); }); };
  kumpul(p);
  out.kosong = fs.readdirSync(path.join(base, 'tidak/ada')).length;
  try { fs.readFileSync(path.join(p, 'con_asa_1.enc')); out.baca = 'bisa'; } catch (e) { out.baca = e.code; }
  return JSON.stringify(out); })()`, g);
console.log(r);
"""
o = subprocess.run(["node", "-e", uji, js, json.dumps(daftar)], capture_output=True, text=True, timeout=120)
assert o.returncode == 0, o.stderr
hasil_fs = json.loads(o.stdout.strip().splitlines()[-1])
assert hasil_fs == {"ada": True, "fileAda": False, "semua": ["con_asa_1.enc", "sub/con_asa_2.enc"], "kosong": 0, "baca": "ENOENT"}, hasil_fs
print("  ok: APK membawa daftar file; fs tiruan memindai folder Audio/voice (huruf besar/kecil bebas), file tetap tidak dibaca")
print("LULUS tes_lang_csv")
