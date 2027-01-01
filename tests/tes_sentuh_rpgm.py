"""Sentuhan di APK RPG Maker MV/MZ: pad tersembunyi tembus, satu ketukan di MV, menu khusus keyboard, dan fokus."""
import os, re, shutil, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
R = tempfile.mkdtemp(prefix="sentuh_")
os.environ["PENERJEMAH_TES"] = "1"
os.environ["PENERJEMAH_ROOT"] = R
import penerjemah as P  # noqa: E402

for eng in ("MV", "MZ"):
    assert P.JS_SENTUH_RPGM in P._js_android(eng, False), eng
assert P.JS_SENTUH_RPGM not in P._js_android("TYRANO", False)
# .ocg-item punya pointer-events sendiri: saat pad disembunyikan harus dimatikan juga, kalau tidak ketukan ke game tertelan
assert re.search(r"#ocg-pad-area\.sembunyi \.ocg-item \{ pointer-events: none !important; \}", P.JS_OCG_GAMEPAD)
print("  ok: skrip sentuhan ikut APK MV/MZ, pad tersembunyi tembus sentuhan")

UJI = r"""
const fs = require('fs'), vm = require('vm');
function cek(k, p) { if (!k) { console.error('GAGAL: ' + p); process.exit(1); } }
function dunia(mesin) {
  let jam = 1000, tugas = [], kunci = [], dengar = {}, simpan = {};
  const g = { document: { hidden: false, fokus: true, hasFocus() { return this.fokus; }, addEventListener(t, f) { (dengar[t] = dengar[t] || []).push(f); },
      dispatchEvent(e) { if (e.type === 'keydown') kunci.push(e.keyCode); } },
    localStorage: { getItem: k => (k in simpan ? simpan[k] : null), setItem: (k, v) => { simpan[k] = String(v); } },
    KeyboardEvent: class { constructor(t, o) { this.type = t; Object.assign(this, o); } },
    setTimeout: (f, n) => { tugas.push([jam + (n || 0), f]); }, focus() { g.document.fokus = true; },
    Utils: { RPGMAKER_NAME: mesin }, Graphics: { width: 816, height: 624 }, $gameMessage: { sibuk: false, isBusy() { return this.sibuk; } },
    $gamePlayer: { bebas: true, canMove() { return this.bebas; } }, AudioManager: { playSe() {}, playStaticSe() {} } };
  g.window = g; g.Date = { now: () => jam };
  class Scene_Base { constructor() { this.children = []; } } class Scene_Map extends Scene_Base {} class Scene_Boot extends Scene_Base {}
  class Game_Interpreter { command111() { return 'asli'; } }
  const T = g.TouchInput = { x: 0, y: 0, tekan: false, baru: false, isTriggered() { return this.baru; }, isPressed() { return this.tekan; } };
  // tiruan Window_Selectable/Window_Command MV: ketukan pertama memilih, ketukan kedua di baris yang sama = OK
  class Window_Selectable { constructor(n) { this.n = n; this.i = 0; this.ok = 0; this.active = true; this.visible = true; this.width = 200; this.height = n * 36; this.x = this.y = 0; this.children = []; }
    index() { return this.i; } select(i) { this.i = i; } isOpen() { return true; } isOpenAndActive() { return this.active; }
    canvasToLocalX(x) { return x - this.x; } canvasToLocalY(y) { return y - this.y; } isTouchOkEnabled() { return true; }
    hitTest(x, y) { return x >= 0 && x < 200 && y >= 0 && y < this.height ? Math.floor(y / 36) : -1; }
    isTouchedInsideFrame() { return this.hitTest(T.x - this.x, T.y - this.y) >= 0; } processOk() { this.ok++; g.AudioManager.playSe(); }
    processTouch() { if (!T.isTriggered() || !this.isTouchedInsideFrame()) return; const h = this.hitTest(T.x - this.x, T.y - this.y), l = this.i; this.i = h; if (h === l) this.processOk(); else g.AudioManager.playSe(); } }
  class Window_Command extends Window_Selectable {} class Window_ItemList extends Window_Selectable {}
  Object.assign(g, { Scene_Base, Scene_Map, Scene_Boot, Game_Interpreter, Window_Selectable, Window_Command, Window_ItemList });
  g.SceneManager = { _scene: new Scene_Base(), isGameActive: () => g.document.hasFocus(), isSceneChanging: () => false };
  vm.createContext(g); vm.runInContext(fs.readFileSync(process.argv[2], 'utf8'), g);
  const maju = n => { jam += n; tugas.sort((a, b) => a[0] - b[0]); while (tugas.length && tugas[0][0] <= jam) tugas.shift()[1](); };
  const canvas = { tagName: 'CANVAS' }, sentuh = (t, x, y, n, o) => (dengar[t] || []).forEach(f => f({ type: t, target: o || canvas,
    touches: Array(t === 'touchend' ? 0 : n || 1).fill({ clientX: x, clientY: y }), changedTouches: [{ clientX: x, clientY: y }] }));
  const proses = w => { if (w) w.processTouch(); T.baru = false; };
  // satu gerakan jari: turun, (geser), naik; engine memproses tiap bingkai
  const jari = (x, y, x2, y2, o) => { o = o || {}; Object.assign(T, { x, y, tekan: true, baru: !o.tuli }); sentuh('touchstart', x, y, 1, o.elemen); if (o.dua) sentuh('touchstart', x + 50, y, 2, o.elemen);
    proses(o.w); maju(o.lama || 60); if (x2 != null) { T.x = x2; T.y = y2; proses(o.w); } T.tekan = false; if (o.saat) o.saat(); sentuh('touchend', x2 == null ? x : x2, y2 == null ? y : y2, 1, o.elemen); proses(o.w); maju(200); };
  const ambil = () => { const k = kunci.join(','); kunci.length = 0; return k; };
  return { g, jari, ambil, maju, T };
}
// ---------- MV: satu ketukan
let d = dunia('MV'), g = d.g, w = new g.Window_Command(3); g.SceneManager._scene.children.push(w);
d.jari(50, 40, null, null, { w }); cek(w.i === 1 && w.ok === 1, 'perintah MV: satu ketukan memilih dan OK: ' + [w.i, w.ok]);
d.jari(50, 40, null, null, { w }); cek(w.ok === 2, 'baris yang sudah terpilih: tetap satu OK, bukan dua: ' + w.ok);
d.jari(50, 10, 50, 100, { w }); cek(w.ok === 2, 'jari digeser: hanya memilih: ' + w.ok);
cek(d.ambil() === '', 'jendela biasa tidak mendapat tombol tambahan');
const brg = new g.Window_ItemList(3); w.active = false; g.SceneManager._scene.children.push(brg);
d.jari(50, 40, null, null, { w: brg }); cek(brg.i === 1 && brg.ok === 0, 'daftar barang tetap dua ketukan (baca keterangan dulu)');
// jendela pilihan yang mengabaikan sentuhan: ketuk barisnya = pilih + OK
brg.active = false; const tuli = new g.Window_Selectable(3); g.SceneManager._scene.children.push(tuli);
d.jari(50, 80); cek(tuli.i === 2 && d.ambil() === '13', 'jendela tuli sentuhan dibantu');
d.jari(700, 500); cek(d.ambil() === '', 'ketuk di luar jendela tidak menjadi OK');
// MZ sudah satu ketukan: tidak ditambah
d = dunia('MZ'); w = new d.g.Window_Command(3); d.g.SceneManager._scene.children.push(w);
d.jari(50, 40, null, null, { w }); cek(w.ok === 0, 'MZ: perilaku engine dibiarkan');
// ---------- menu yang hanya kenal keyboard
d = dunia('MV'); g = d.g;
d.jari(400, 300); cek(d.ambil() === '13', 'ketuk = OK');
d.jari(400, 300, 400, 200); cek(d.ambil() === '38', 'usap atas');
d.jari(400, 300, 400, 380); cek(d.ambil() === '40', 'usap bawah');
d.jari(400, 300, 300, 310); cek(d.ambil() === '37', 'usap kiri');
d.jari(400, 300, 500, 310); cek(d.ambil() === '39', 'usap kanan');
d.jari(400, 300, null, null, { dua: true }); cek(d.ambil() === '27', 'dua jari = batal');
d.jari(400, 300, null, null, { lama: 900 }); cek(d.ambil() === '', 'tahan lama bukan ketukan');
d.jari(400, 300, null, null, { elemen: { tagName: 'BUTTON' } }); cek(d.ambil() === '', 'tombol pad/menu tidak diteruskan');
d.jari(400, 300, null, null, { saat: () => g.AudioManager.playSe({}) }); cek(d.ambil() === '', 'menu yang menanggapi sendiri tidak ditambah OK');
d.jari(400, 300, null, null, { saat: () => { g.SceneManager._scene = new g.Scene_Base(); } }); cek(d.ambil() === '', 'pindah adegan: tidak ditambah');
g.$gameMessage.sibuk = true; d.jari(400, 300); cek(d.ambil() === '', 'dialog ditangani engine'); g.$gameMessage.sibuk = false;
g.__OCG_SENTUH__.atur(false); d.jari(400, 300); cek(d.ambil() === '' && !g.__OCG_SENTUH__.nyala(), 'bisa dimatikan'); g.__OCG_SENTUH__.atur(true);
// ---------- peta
g.SceneManager._scene = new g.Scene_Map(); const it = new g.Game_Interpreter();
d.jari(400, 300); d.jari(400, 300, 500, 300); cek(d.ambil() === '', 'jalan di peta tidak diganggu');
g.$gamePlayer.bebas = false; d.jari(400, 300); cek(d.ambil() === '', 'event tanpa pemeriksaan tombol tidak diganggu');
it._params = [11, 'ok']; cek(it.command111() === 'asli', 'perintah asli tetap jalan');
d.jari(400, 300); cek(d.ambil() === '13', 'event sedang memeriksa OK'); it.command111(); d.jari(400, 300, 500, 300); cek(d.ambil() === '', 'arah tidak diperiksa: tidak dikirim');
it.command111([12, "Input.isTriggered('left')"]); d.jari(400, 300, 300, 300); cek(d.ambil() === '37', 'event memeriksa lewat script');
// ---------- fokus
g.document.fokus = false; cek(g.SceneManager.isGameActive() === true, 'game tetap berjalan tanpa fokus');
d.jari(400, 300); cek(g.document.fokus, 'sentuhan mengembalikan fokus');
g.document.hidden = true; cek(g.SceneManager.isGameActive() === false, 'aplikasi di latar belakang: game berhenti');
console.log('ok');
"""
node = shutil.which("node")
if not node:
    print("  dilewati: node tidak ada")
else:
    f, j = os.path.join(R, "uji.js"), os.path.join(R, "sentuh.js")
    open(f, "w", encoding="utf-8").write(UJI)
    open(j, "w", encoding="utf-8").write(P.JS_SENTUH_RPGM)
    r = subprocess.run([node, f, j], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0 and r.stdout.strip() == "ok", r.stdout + r.stderr
    print("  ok: satu ketukan MV, menu khusus keyboard, event gambar, fokus; peta dan menu biasa tidak diganggu")
shutil.rmtree(R, ignore_errors=True)
print("LULUS tes_sentuh_rpgm")
