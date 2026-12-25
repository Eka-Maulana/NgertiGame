"""Uji Terjemah saat main (APK RPG Maker MV/MZ dari game PC tanpa proses terjemah): konfigurasi, sisipan index.html,
APK web dengan templat pembungkus tiruan, dan (bila node ada) logika js/ocg_tl.js dengan objek RPG Maker tiruan dan
penyedia AI tiruan. Pakai: python tests/tes_tl_main.py <folder_kerja>"""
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


# ---------- game MV tiruan (belum diterjemahkan) ----------
MV = os.path.join(R, "TerkunciMV")
www = os.path.join(MV, "www")
tulis(os.path.join(www, "data", "System.json"), json.dumps({"gameTitle": "Uji TL", "switches": ["", ""]}))
tulis(os.path.join(www, "index.html"), "<!DOCTYPE html><html><head><meta charset='UTF-8'><title>x</title></head><body>"
      "<script type='text/javascript' src='js/main.js'></script></body></html>")
tulis(os.path.join(www, "js", "main.js"), "PluginManager.setup($plugins);")
tulis(os.path.join(www, "js", "plugins.js"), "var $plugins = [];")
tulis(os.path.join(www, "js", "ocg_tl.js"), "/* sisa build lama: harus diganti */")
pr = P.siapkan_game(MV)
assert pr.engine == "MV", pr.engine

cfg = P.konfigurasi_tl_main(pr)
assert cfg and cfg["engine"] == "MV" and cfg["bahasa"] == P.nama_tujuan() and cfg["model"]["gemini"], cfg
assert all(m.startswith("gemini") for m in cfg["model"]["gemini"]) and "key" not in json.dumps(cfg).lower()
assert P.konfigurasi_tl_main(pr, {"tl_main": "tidak"}) is None
asli_cek = P.sudah_terpasang
P.sudah_terpasang = lambda pr_: True                      # sudah diterjemahkan: bawaan tidak memasang, 'ya' tetap memasang
assert P.konfigurasi_tl_main(pr) is None and P.konfigurasi_tl_main(pr, {"tl_main": "ya"})
P.sudah_terpasang = asli_cek


class _Pr:
    engine = "TYRANO"


assert P.konfigurasi_tl_main(_Pr()) is None
print("  ok: konfigurasi (MV/MZ belum diterjemahkan, bisa dimatikan, tanpa key di dalam APK)")

html = open(os.path.join(www, "index.html"), "rb").read()
menu = P.konfigurasi_menu_ringan({"menu_ringan": True}, "MV", P.cek_root(MV)[2])
h1 = P.sisip_tl_main(P.sisip_ocg_web(html, "MV", "tajam", "normal", None, True, menu), cfg)
assert P.sisip_tl_main(h1, cfg) == h1 and h1.count(b"<!-- OCG_TL -->") == 1
assert h1.index(b"ocg_tl.js") < h1.index(b"ocg_menu.js") < h1.rindex(b"</body>")
assert b"OCG_TL" not in P.sisip_tl_main(h1, None)
print("  ok: sisipan index.html (sebelum menu game, idempoten)")

# ---------- APK web utuh: menu game ikut dipasang walau dijawab tidak, karena pengaturannya ada di sana ----------
tpl = os.path.join(R, "pembungkus.apk")
with zipfile.ZipFile(tpl, "w") as z:
    z.writestr("AndroidManifest.xml", axml_mini(["manifest", P.PAKET_TEMPLAT, P.LABEL_TEMPLAT]))
    z.writestr("classes.dex", b"dex\n035\0")
    z.writestr("res/drawable-nodpi-v4/ikon.png", b"\x89PNG\r\n\x1a\n")
os.environ["OCT_PEMBUNGKUS"] = tpl
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    P.aksi_apk_web(pr, {"sumber": "asli", "nama": "Uji TL", "orientasi": "landscape", "layar": "normal",
                        "kontrol": "mati", "menu_ringan": False, "cheat": False})
log = buf.getvalue()
hasil = P.file_apk_web(pr)
if not os.path.exists(hasil):
    hasil = hasil[:-4] + "_belum_ditandatangani.apk"
assert os.path.exists(hasil), log[-1500:]
assert "Terjemah saat main: tersedia" in log and "key tidak ikut" in log, log[-1500:]
with zipfile.ZipFile(hasil) as z:
    nm = z.namelist()
    assert nm.count("assets/www/js/ocg_tl.js") == 1 and "assets/www/js/ocg_menu.js" in nm
    assert z.read("assets/www/js/ocg_tl.js").decode("utf-8") == P.JS_OCG_TL
    idx = z.read("assets/www/index.html")
    assert idx.index(b"ocg_tl.js") < idx.index(b"ocg_menu.js")
    assert json.loads(z.read("assets/oct_pembungkus.json"))["tl_main"] is True
print("  ok: APK web berisi js/ocg_tl.js dan menu game")

# ---------- pembungkus: izin internet & jembatan yang hanya ke penyedia AI ----------
A = os.path.join(os.path.dirname(D), "android", "pembungkus", "src", "main")
man = open(os.path.join(A, "AndroidManifest.xml"), encoding="utf-8").read()
jv = open(os.path.join(A, "java", "com", "oneclick", "pembungkus", "Utama.java"), encoding="utf-8").read()
assert "android.permission.INTERNET" in man
assert "public void minta(String id" in jv and "HOST_AI" in jv and '"https".equals(u.getProtocol())' in jv
assert "generativelanguage.googleapis.com" in jv and "__ocgTlJawab" in jv
assert "ocg-m-tl" in P.JS_OCG_MENU and "__OCG_TL__.bukaAtur()" in P.JS_OCG_MENU
print("  ok: pembungkus (izin internet, jembatan HTTPS khusus host penyedia AI) dan tombol di menu game")

# ---------- logika js/ocg_tl.js (node) ----------
if shutil.which("node"):
    uji = r"""
var LSdata = {};
var window = { setTimeout: function (f, ms) { return 0; }, clearTimeout: function () {},
  localStorage: { getItem: function (k) { return k in LSdata ? LSdata[k] : null; }, setItem: function (k, v) { LSdata[k] = String(v); },
                  removeItem: function (k) { delete LSdata[k]; }, key: function (i) { return Object.keys(LSdata)[i]; },
                  get length() { return Object.keys(LSdata).length; } } };
var dikirim = [], balas = null;
window.OCTAPK = { minta: function (id, url, kepala, isi) { dikirim.push({ id: id, url: url, kepala: JSON.parse(kepala), isi: JSON.parse(isi) }); } };
function Scene_Boot() {} function Scene_Map() {}
window.Scene_Boot = Scene_Boot;
window.SceneManager = { _scene: new Scene_Map() };
function Game_Message() { this.clear(); }
Game_Message.prototype.clear = function () { this._texts = []; this._choices = []; this._faceName = ''; this._speakerName = ''; };
Game_Message.prototype.hasText = function () { return this._texts.length > 0; };
Game_Message.prototype.isChoice = function () { return this._choices.length > 0; };
function Window_Message() { this._textState = null; }
Window_Message.prototype.updateLoading = function () { return false; };
Window_Message.prototype.contentsWidth = function () { return 400; };
Window_Message.prototype.textWidth = function (s) { return s.length * 10; };
Window_Message.prototype.convertEscapeCharacters = function (s) { return s.replace(/\\/g, '\x1b'); };
window.Game_Message = Game_Message; window.Window_Message = Window_Message; window.Window_Base = { _faceWidth: 144 };
window.__OCG_TL_CFG__ = __CFG__;
(function () { __JS__ }).call(window);
var TL = window.__OCG_TL__, w = new Window_Message(), m = new Game_Message();
window.$gameMessage = m;
function ok(c, p) { if (!c) { console.log('GAGAL: ' + p); process.exit(1); } }
ok(TL.pasang() && Window_Message.prototype.__ocgTl, 'hook terpasang');
// mati: pesan langsung jalan tanpa permintaan
m._texts = ['\\C[2]こんにちは\\C[0]'];
ok(w.updateLoading() === false && dikirim.length === 0, 'mati: tidak mengirim');
// token kode game
var tp = TL.topeng('\\n<アリス>\\C[2]よろしく\\V[3]%1');
ok(tp.tok.length === 5 && tp.t.indexOf('アリス') > 0 && tp.t.indexOf('\\') < 0, 'topeng ' + JSON.stringify(tp));
ok(TL.bukaTopeng('\u27e60\u27e7Alice\u27e61\u27e7\u27e62\u27e7Salam kenal\u27e63\u27e7\u27e64\u27e7', tp.tok) === '\\n<Alice>\\C[2]Salam kenal\\V[3]%1', 'buka topeng');
ok(TL.bukaTopeng('\u27e60\u27e7Alice Salam', tp.tok) === null, 'token hilang ditolak');
ok(!TL.perlu('\\C[2]\\V[1]') && TL.perlu('はい'), 'perlu');
// nyala + key: pesan menunggu terjemahan, pesan berikutnya di event ikut diminta
TL.keadaan.aktif = true; TL.keadaan.key = 'KEY-UJI'; TL.keadaan.penyedia = 'gemini';
m.clear(); m._texts = ['\\C[2]こんにちは\\C[0]', '元気？']; m._choices = ['はい', 'いいえ'];
window.$gameMap = { _interpreter: { _list: [{ code: 101, parameters: ['', 0, 0, 2] }, { code: 401, parameters: ['次の台詞'] },
  { code: 102, parameters: [['行く', 'はい']] }, { code: 0, parameters: [] }], _index: 0, isRunning: function () { return true; } } };
window.$gameParty = { inBattle: function () { return false; } };
ok(w.updateLoading() === true, 'menunggu terjemahan');
ok(w.updateLoading() === true && dikirim.length === 1, 'satu permintaan saja');
var d = dikirim[0];
ok(d.url.indexOf('https://generativelanguage.googleapis.com/v1beta/models/') === 0 && d.kepala['x-goog-api-key'] === 'KEY-UJI', 'alamat & key');
ok(d.url.indexOf('KEY-UJI') < 0, 'key tidak di alamat');
var arr = JSON.parse(d.isi.contents[0].parts[0].text.split('\n\n').pop());
ok(arr.length === 5 && arr[0] === '\u27e60\u27e7こんにちは\u27e61\u27e7\n元気？' && arr[3] === '次の台詞' && arr[4] === '行く', 'isi ' + JSON.stringify(arr));
var jawab = ['\u27e60\u27e7Halo, apa kabar kamu hari ini teman lamaku yang baik hati?\u27e61\u27e7\nSehat?', 'Ya', 'Tidak', 'Kalimat berikutnya', 'Pergi'];
window.__ocgTlJawab(d.id, 200, JSON.stringify({ candidates: [{ content: { parts: [{ text: JSON.stringify(jawab) }] } }] }));
ok(w.updateLoading() === false && m._ocgTl, 'siap setelah dijawab');
ok(m._texts.length === 3 && m._texts[0].indexOf('\\C[2]Halo') === 0 && m._texts[2] === 'Sehat?', 'dibungkus & kode utuh ' + JSON.stringify(m._texts));
ok(m._choices[0] === 'Ya' && m._choices[1] === 'Tidak', 'pilihan');
// pesan berikutnya langsung dari cache, tanpa permintaan baru
m.clear(); m._texts = ['次の台詞']; m._choices = ['行く', 'はい'];
ok(w.updateLoading() === false && m._texts[0] === 'Kalimat berikutnya' && m._choices[0] === 'Pergi' && dikirim.length === 1, 'cache');
ok(TL.jumlahCache() === 5, 'cache tersimpan ' + TL.jumlahCache());
// key ditolak: pesan tetap jalan dalam bahasa asli, game tidak macet
m.clear(); m._texts = ['新しい台詞'];
ok(w.updateLoading() === true, 'menunggu lagi');
window.__ocgTlJawab(dikirim[1].id, 401, '{"error":"bad key"}');
ok(w.updateLoading() === false && m._texts[0] === '新しい台詞', 'gagal: teks asli');
// Groq/OpenRouter memakai format OpenAI dan key di header
TL.keadaan.penyedia = 'groq';
TL.terjemahkan(['テスト'], function () {});
var g = dikirim[dikirim.length - 1];
ok(g.url === 'https://api.groq.com/openai/v1/chat/completions' && g.kepala.Authorization === 'Bearer KEY-UJI' && g.isi.messages, 'groq');
ok(TL.hapusCache() === 5 && TL.jumlahCache() === 0, 'hapus cache');
console.log('OK');
"""
    uji = uji.replace("__CFG__", json.dumps(cfg)).replace("__JS__", P.JS_OCG_TL)
    r = subprocess.run(["node", "-e", uji], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0 and "OK" in r.stdout, (r.stdout + r.stderr)[-2000:]
    print("  ok: js/ocg_tl.js (menunggu terjemahan, kode game utuh, pesan berikutnya ikut diminta, cache, gagal tidak macet)")
print("LULUS")
