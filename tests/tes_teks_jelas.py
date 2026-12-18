"""Uji "Teks game lebih jelas": pengaturan, isi oct_font.js, dan perilakunya di Node dengan tiruan kelas
RPG Maker MV/MZ dan DOM TyranoScript. Pakai: python tests/tes_teks_jelas.py <folder_kerja>"""
import os, sys, json, base64, shutil, subprocess
R = os.path.abspath(sys.argv[1]); shutil.rmtree(R, ignore_errors=True); os.makedirs(R)
os.environ["PENERJEMAH_ROOT"] = R
os.environ["PENERJEMAH_TES"] = "1"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import penerjemah as P
P.muat_pengaturan()

# 1) pengaturan: bawaan = tidak ada perubahan; APK hanya bila apk_teks_jelas; engine lain tidak didukung
assert P.konfigurasi_teks_jelas("MV") is None and P.konfigurasi_teks_jelas("MZ") is None
P.SET.update(teks_font="piksel", teks_ukuran=125, teks_garis="tebal", apk_teks_jelas=False)
cfg = P.konfigurasi_teks_jelas("MZ")
assert cfg == {"font": "piksel", "skala": 1.25, "garis": "tebal"}, cfg
assert P.konfigurasi_teks_jelas("MZ", untuk_apk=True) is None and P.konfigurasi_teks_jelas("RENPY") is None
P.SET["apk_teks_jelas"] = True
assert P.konfigurasi_teks_jelas("MV", untuk_apk=True) == cfg
P.SET["teks_ukuran"] = 400
assert P.konfigurasi_teks_jelas("MV")["skala"] == 1.5
assert "Pixelify Sans" in P.ringkas_teks_jelas(cfg) and P.ringkas_teks_jelas(None) == "teks asli game"
print("  ok: pengaturan teks jelas")

# 2) font piksel: WOFF2 utuh, berlisensi OFL di metadata, huruf Latin lengkap
data = base64.b64decode("".join(P.FONT_PIKSEL_WOFF2))
assert data[:4] == b"wOF2" and 8000 < len(data) < 40000, len(data)
js = P.js_teks_jelas("MZ", cfg)
assert "data:font/woff2;base64," in js and "SIL OFL 1.1" in js and all(ord(c) < 128 for c in js)
assert "NgertiPiksel" not in P.js_teks_jelas("MZ", None)
try:
    from fontTools.ttLib import TTFont
    import io
    f = TTFont(io.BytesIO(data))
    cmap = f.getBestCmap()
    assert all(c in cmap for c in range(0x20, 0x7F)) and 0xE9 in cmap
    assert any(n.nameID == 13 and "Open Font License" in n.toUnicode() for n in f["name"].names)
    print("  ok: font piksel (huruf Latin, lisensi OFL di metadata)")
except ImportError:
    print("  (fontTools tidak ada: cek isi font dilewati)")

# 3) perilaku skrip di Node
if not shutil.which("node"):
    print("  (node tidak ada: uji perilaku dilewati)")
    print("LULUS tes_teks_jelas")
    sys.exit(0)

TIRUAN = r"""
var dimuat = [];
globalThis.window = globalThis;
globalThis.document = { readyState: 'complete', fonts: { add: function (f) { dimuat.push(f); } },
  head: { appendChild: function (el) { document._gaya.push(el.textContent); } }, _gaya: [],
  createElement: function () { return {}; } };
globalThis.FontFace = function (nama, src) { this.nama = nama; this.src = src; };
FontFace.prototype.load = function () { return { 'catch': function () {} }; };
function Window_Base() {}
Window_Base.prototype.lineHeight = function () { return 36; };
Window_Base.prototype.standardFontFace = function () { return 'GameFont'; };
Window_Base.prototype.standardFontSize = function () { return 28; };
function Game_System() {}
Game_System.prototype.mainFontFace = function () { return 'rmmz-mainfont, Verdana'; };
Game_System.prototype.mainFontSize = function () { return 26; };
function Bitmap() { this.initialize(); }
Bitmap.prototype.initialize = function () { this.outlineWidth = MZ ? 3 : 4; this.outlineColor = 'rgba(0, 0, 0, 0.5)'; };
var ColorManager = { outlineColor: function () { return 'rgba(0, 0, 0, 0.6)'; } };
"""


def node(engine, cfg, cek):
    kode = ("var MZ = " + ("true" if engine == "MZ" else "false") + ";" + TIRUAN + P.js_teks_jelas(engine, cfg)
            + "\nsetTimeout(function () {" + cek + "}, 5);")
    r = subprocess.run(["node", "-e", kode], capture_output=True, text=True)
    assert r.returncode == 0, (engine, cfg, r.stderr[-1500:])
    return r.stdout


P.SET.update(teks_font="piksel", teks_ukuran=150, teks_garis="tebal")
node("MV", P.konfigurasi_teks_jelas("MV"), r"""
var w = new Window_Base(), b = new Bitmap();
if (w.standardFontFace() !== "'NgertiPiksel', GameFont") throw new Error('font MV ' + w.standardFontFace());
if (w.standardFontSize() !== 42) throw new Error('ukuran MV ' + w.standardFontSize());
if (w.lineHeight() !== 50) throw new Error('baris MV ' + w.lineHeight());
if (b.outlineWidth !== 7 || b.outlineColor !== 'rgba(0, 0, 0, 0.9)') throw new Error('garis MV ' + b.outlineWidth);
if (dimuat.length !== 1 || dimuat[0].nama !== 'NgertiPiksel') throw new Error('font tidak dimuat');
""")
P.SET.update(teks_font="sans", teks_ukuran=110, teks_garis="asli")
node("MZ", P.konfigurasi_teks_jelas("MZ"), r"""
var g = new Game_System(), b = new Bitmap();
if (g.mainFontFace().indexOf('Roboto') !== 0 || g.mainFontFace().indexOf('rmmz-mainfont') < 0) throw new Error('font MZ ' + g.mainFontFace());
if (g.mainFontSize() !== 29) throw new Error('ukuran MZ ' + g.mainFontSize());
if (b.outlineWidth !== 3 || ColorManager.outlineColor() !== 'rgba(0, 0, 0, 0.6)') throw new Error('garis MZ berubah');
if (new Window_Base().standardFontFace() !== 'GameFont') throw new Error('MZ menyentuh fungsi MV');
if (dimuat.length) throw new Error('font sans tidak perlu dimuat');
""")
P.SET.update(teks_font="asli", teks_ukuran=100, teks_garis="tebal")
node("MZ", P.konfigurasi_teks_jelas("MZ"), r"""
if (new Game_System().mainFontSize() !== 26 || new Window_Base().lineHeight() !== 36) throw new Error('ukuran berubah');
if (new Bitmap().outlineWidth !== 5 || ColorManager.outlineColor() !== 'rgba(0, 0, 0, 0.9)') throw new Error('garis MZ');
""")
P.SET.update(teks_font="sans", teks_ukuran=100, teks_garis="tebal")
node("TYRANO", P.konfigurasi_teks_jelas("TYRANO"), r"""
var g = document._gaya.join('');
if (g.indexOf('.message_inner') < 0 || g.indexOf('Roboto') < 0 || g.indexOf('text-shadow') < 0) throw new Error('css ' + g);
""")
P.SET.update(teks_font="asli", teks_ukuran=100, teks_garis="asli", apk_teks_jelas=False)
print("  ok: skrip teks jelas di MV, MZ, TyranoScript")
print("LULUS tes_teks_jelas")
