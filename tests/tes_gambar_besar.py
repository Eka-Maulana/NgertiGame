"""Uji gambar lebih besar dari batas tekstur GPU (peta satu gambar ribuan piksel) di game MV/MZ hasil porting & Uji main:
tekstur diperkecil, ukuran logis Bitmap & tekstur tetap, gambar kecil tidak disentuh.
Pakai: python tests/tes_gambar_besar.py <folder_kerja>"""
import os, sys, subprocess, shutil
R = os.path.abspath(sys.argv[1]); shutil.rmtree(R, ignore_errors=True); os.makedirs(R)
os.environ["PENERJEMAH_ROOT"] = R
os.environ["PENERJEMAH_TES"] = "1"
D = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(D))
import penerjemah as P

assert "JS_MV_GAMBAR_BESAR" in dir(P) and P.JS_MV_GAMBAR_BESAR in P._js_android("MV", False) and P.JS_MV_GAMBAR_BESAR in P._js_android("MZ", True)
assert P.JS_MV_GAMBAR_BESAR not in P._js_android("TYRANO", False)

JS = P._js_android("MV", False)
uji = r"""
const vm = require('vm');
const log = [];
function kanvas() { return { tagName: 'CANVAS', width: 0, height: 0, getContext: (j) => j === '2d' ? { drawImage() {}, imageSmoothingEnabled: false } : null }; }
const doc = { createElement: (t) => kanvas(), addEventListener() {}, documentElement: { clientWidth: 800, clientHeight: 400 }, querySelector: () => null };
// PIXI v4 (MV): lebar = realWidth / resolution
function BT4(src) { this.source = src; this.resolution = 1; this.update(); }
BT4.prototype.update = function () { this.realWidth = this.source.naturalWidth || this.source.width; this.realHeight = this.source.naturalHeight || this.source.height;
  this.width = this.realWidth / this.resolution; this.height = this.realHeight / this.resolution; };
// PIXI v5 (MZ): setRealSize
function BT5(src) { this.width = src.width; this.height = src.height; this.resolution = 1; }
BT5.prototype.setRealSize = function (w, h, r) { this.resolution = r; this.width = w / r; this.height = h / r; this.realWidth = w; this.realHeight = h; };
function buatBitmap(BT) {
  function Bitmap() {}
  Bitmap.prototype._createBaseTexture = function (src) { this._baseTexture = new BT(src); this._sumber = src; };
  Object.defineProperty(Bitmap.prototype, 'width', { get() { return this._image ? this._image.width : 0; }, configurable: true });
  return Bitmap;
}
function gambar(w, h) { return { tagName: 'IMG', naturalWidth: w, naturalHeight: h, width: w, height: h }; }
for (const [nama, BT] of [['MV', BT4], ['MZ', BT5]]) {
  const g = { console, setTimeout, setInterval: () => 0, clearInterval() {}, addEventListener() {}, navigator: { userAgent: 'Android' }, document: doc, location: { origin: 'https://x' }, decodeURIComponent, JSON, Math, String, Object,
    OCTAPK: { catat: (s) => log.push(s) }, Bitmap: buatBitmap(BT),
    Graphics: { _renderer: { gl: { MAX_TEXTURE_SIZE: 3379, getParameter: (k) => 4096 } } } };
  g.window = g; vm.createContext(g); vm.runInContext(JS, g);
  const besar = new g.Bitmap(); besar._image = gambar(10000, 3000); besar._url = 'img/parallaxes/%E6%A3%AE5.rpgmvp';
  besar._createBaseTexture(besar._image);
  const bt = besar._baseTexture;
  if (!(besar._sumber.tagName === 'CANVAS' && besar._sumber.width <= 4096 && besar._sumber.height <= 4096)) throw nama + ': tekstur tidak diperkecil';
  if (bt.width !== 10000 || bt.height !== 3000) throw nama + ': ukuran logis tekstur berubah ' + bt.width + 'x' + bt.height;
  // 5760x3360 (laporan pengguna): tinggi dulu jadi 3359.53 -> pixi "frame does not fit inside the base Texture"
  for (const [w, h] of [[5760, 3360], [4097, 3001], [8191, 4095], [5000, 7777]]) {
    const b = new g.Bitmap(); b._image = gambar(w, h); b._createBaseTexture(b._image);
    const t = b._baseTexture, sw = b._sumber.width, sh = b._sumber.height;
    if (t.width !== w || t.height !== h) throw nama + ': ' + w + 'x' + h + ' -> logis ' + t.width + 'x' + t.height;
    if (sw > 4096 || sh > 4096) throw nama + ': ' + w + 'x' + h + ' melebihi batas ' + sw + 'x' + sh;
    if (sw < w * t.resolution - 1e-6 || sh < h * t.resolution - 1e-6) throw nama + ': tekstur kurang dari frame ' + sw + 'x' + sh;
  }
  if (besar.width !== 10000 || besar._image.tagName !== 'IMG') throw nama + ': ukuran Bitmap berubah';
  const kecil = new g.Bitmap(); kecil._image = gambar(816, 624); kecil._createBaseTexture(kecil._image);
  if (kecil._sumber !== kecil._image || kecil._baseTexture.width !== 816) throw nama + ': gambar kecil ikut diubah';
  const luas = new g.Bitmap(); luas._image = gambar(4000, 4000); luas._createBaseTexture(luas._image);
  if (luas._sumber.width * luas._sumber.height > 24000000 || Math.abs(luas._baseTexture.width - 4000) > 1) throw nama + ': gambar sangat luas tidak dibatasi';
}
if (!log.some(s => /terlalu besar/.test(s) && /parallaxes\/森5/.test(s))) throw 'tidak dicatat di log: ' + JSON.stringify(log);
console.log('ok');
"""
f = os.path.join(R, "uji.js")
open(f, "w", encoding="utf-8").write(uji.replace("const JS_PLACEHOLDER", ""))
open(os.path.join(R, "android.js"), "w", encoding="utf-8").write(JS)
r = subprocess.run(["node", "-e", "const JS=require('fs').readFileSync(process.argv[1],'utf8');" + uji, os.path.join(R, "android.js")],
                   capture_output=True, text=True, timeout=120)
assert r.returncode == 0 and r.stdout.strip() == "ok", r.stdout + r.stderr
print("  ok: gambar besar diperkecil (MV & MZ), ukuran logis tetap, gambar kecil tidak disentuh, dicatat di log")
print("LULUS tes_gambar_besar")
