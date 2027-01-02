// Simulasi mode lancar (js/ocg_lancar.js) dengan jam tiruan: layar 60/90/120 Hz, prosesor & GPU lambat, MV baru/lama dan MZ.
// Putaran gamenya sama dengan SceneManager/Graphics RPG Maker; biaya logika & gambar dalam milidetik ditentukan tiap skenario.
// Pakai: node tests/sim_lancar.js <ocg_lancar.js>   (baris JSON per skenario, keluar 1 bila ada yang tidak sesuai)
'use strict';
const fs = require('fs'), SUMBER = fs.readFileSync(process.argv[2], 'utf8');

function dunia(o) {
  let now = 1000, gpuSelesai = 0, id = 0, raf = [], jam = [];
  const iv = 1000 / o.hz, simpanan = o.simpanan || {}, catatan = [];
  const G = {
    performance: { now: () => now }, Function, navigator: { hardwareConcurrency: 8 },
    localStorage: { getItem: k => (k in simpanan ? simpanan[k] : null), setItem: (k, v) => { simpanan[k] = String(v); } },
    requestAnimationFrame: f => { raf.push(f); return ++id; },
    setTimeout: (f, t) => { jam.push({ t: now + (t || 0), f }); return ++id; },
    setInterval: (f, t) => { jam.push({ t: now + t, f, u: t }); return ++id; },
    OCTAPK: { catat: s => catatan.push(s), infoHp: () => JSON.stringify(o.hp || { ram: 4000, inti: 8, hz: o.hz, rendah: false }), aturHz: () => {} },
    document: { hidden: false }, Utils: { RPGMAKER_NAME: o.mz ? 'MZ' : 'MV', isMobileSafari: () => false }
  };
  if (o.lancar !== 'mati') G.__OCG_LANCAR_CFG__ = { engine: o.mz ? 'MZ' : 'MV', mode: o.lancar || 'otomatis' };
  const hit = { gambar: 0, logika: 0, jarak: [], akhir: 0 };
  const kanvas = { width: o.w || 816, height: o.h || 624, style: {} };
  const R = { gl: {}, resolution: 1, rootRenderTarget: { resolution: 1 }, textureGC: { maxIdle: 1, run() {} },
    resize(w, h) { kanvas.width = Math.floor(w * this.resolution); kanvas.height = Math.floor(h * this.resolution); },
    render() {
      const b = o.beban(G, hit);
      now += b.cpu || 0;
      gpuSelesai = Math.max(gpuSelesai, now) + (b.gpu || 0) * (kanvas.width * kanvas.height) / ((o.w || 816) * (o.h || 624));
      hit.gambar++; if (hit.akhir) hit.jarak.push(now - hit.akhir); hit.akhir = now;
    } };
  function Adegan() { this._spriteset = o.cuaca ? { _weather: { type: 'rain', power: 9 }, children: [] } : { children: [] }; this.children = [this._spriteset]; }
  const GR = G.Graphics = { _width: o.w || 816, _height: o.h || 624, _realScale: 1, _canvas: kanvas, frameCount: 0, _skipCount: 0, _maxSkip: 3, _rendered: true,
    _centerElement(el) { el.style.width = el.width * this._realScale + 'px'; el.style.height = el.height * this._realScale + 'px'; },
    _updateCanvas() { kanvas.width = this._width; kanvas.height = this._height; this._centerElement(kanvas); } };
  const SM = G.SceneManager = { _scene: new Adegan(), _sceneStarted: true, _stopped: false, isSceneChanging: () => false,
    updateScene() { now += o.beban(G, hit).logika || 0; hit.logika++; } };
  if (o.mz) {
    let akhir = now;
    const app = GR._app = { stage: {}, renderer: R, render() { R.render(); }, ticker: { maxFPS: 0 } };
    GR._tickHandler = d => SM.update(d);
    SM._smoothDeltaTime = 1; SM._elapsedTime = 0;
    SM.determineRepeatNumber = function (deltaTime) {
      this._smoothDeltaTime *= 0.8; this._smoothDeltaTime += Math.min(deltaTime, 2) * 0.2;
      if (this._smoothDeltaTime >= 0.9) { this._elapsedTime = 0; return Math.round(this._smoothDeltaTime); }
      this._elapsedTime += deltaTime;
      if (this._elapsedTime >= 1) { this._elapsedTime -= 1; return 1; }
      return 0;
    };
    SM.update = function (d) { const n = this.determineRepeatNumber(d); for (let i = 0; i < n; i++) { GR.frameCount++; this.updateScene(); } };
    (function tik(t) { if (t !== undefined) { const d = Math.min(t - akhir, 100) * 0.06; akhir = t; GR._tickHandler(d); app.render(); } G.requestAnimationFrame(tik); })();
  } else {
    GR._renderer = R;
    GR.render = function () {
      if (this._skipCount <= 0) { const a = now; R.render(); this._skipCount = Math.min(Math.floor((now - a) / 15), this._maxSkip); this._rendered = true; }
      else { this._skipCount--; this._rendered = false; }
      this.frameCount++;
    };
    SM.requestUpdate = function () { if (!this._stopped) requestAnimationFrame(this.update.bind(this)); };
    const requestAnimationFrame = G.requestAnimationFrame;
    SM.renderScene = function () { GR.render(); };
    SM.update = function () { this.updateMain(); };
    if (o.lama) SM.updateMain = function () { this.updateScene(); this.renderScene(); this.requestUpdate(); };
    else {
      SM._accumulator = 0; SM._currentTime = now; SM._deltaTime = 1 / 60; SM._getTimeInMsWithoutMobileSafari = () => now;
      SM.updateMain = function () {
        let f = (now - this._currentTime) / 1000; if (f > 0.25) f = 0.25;
        this._currentTime = now; this._accumulator += f;
        while (this._accumulator >= this._deltaTime) { this.updateScene(); this._accumulator -= this._deltaTime; }
        this.renderScene(); this.requestUpdate();
      };
    }
    SM.requestUpdate();
  }
  if (o.sebelum) o.sebelum(G);
  if (o.lancar !== 'mati') new Function('window', SUMBER)(G);
  let vs = now;
  function jalan(detik) {                    // maju sampai detik tertentu; frame layar berikutnya menunggu prosesor & GPU selesai
    const akhir = now + detik * 1000;
    while (now < akhir) {
      vs += iv; while (vs < now || vs < gpuSelesai) vs += iv;
      for (;;) { let k = -1; jam.forEach((j, i) => { if (j.t <= vs && (k < 0 || j.t < jam[k].t)) k = i; }); if (k < 0) break;
        const j = jam[k]; now = Math.max(now, j.t); if (j.u) j.t += j.u; else jam.splice(k, 1); j.f(); }
      now = Math.max(now, vs);
      const t = vs, q = raf; raf = []; q.forEach(f => f(t));
    }
  }
  return { G, hit, jalan, catatan, simpanan, gantiAdegan() { SM._scene = new Adegan(); },
    ukur(detik) {
      const a = [hit.gambar, hit.logika, GR.frameCount, now]; hit.jarak = []; jalan(detik);
      const dt = (now - a[3]) / 1000, j = hit.jarak, m = j.reduce((x, y) => x + y, 0) / j.length;
      return { fps: +((hit.gambar - a[0]) / dt).toFixed(1), logika: +((hit.logika - a[1]) / dt).toFixed(1), hitung: +((GR.frameCount - a[2]) / dt).toFixed(1),
        goyang: +Math.sqrt(j.reduce((x, y) => x + (y - m) * (y - m), 0) / j.length).toFixed(1), kanvas: kanvas.width + 'x' + kanvas.height,
        status: G.__OCG_LANCAR__ ? G.__OCG_LANCAR__.status() : '-' };
    } };
}

let gagal = 0;
function uji(nama, o, syarat, pemanasan) {
  const hasil = {};
  ['mati', o.lancar || 'otomatis'].forEach((m, i) => { const d = dunia(Object.assign({}, o, { lancar: m })); d.jalan(pemanasan || 30); hasil[i ? 'sesudah' : 'sebelum'] = d.ukur(10); });
  const ok = syarat(hasil.sesudah, hasil.sebelum);
  if (!ok) gagal++;
  console.log((ok ? '  ok: ' : '  GAGAL: ') + nama + '\n      sebelum ' + JSON.stringify(hasil.sebelum) + '\n      sesudah ' + JSON.stringify(hasil.sesudah));
}
function cek(nama, v, ket) { if (!v) gagal++; console.log((v ? '  ok: ' : '  GAGAL: ') + nama + (v ? '' : ' ' + JSON.stringify(ket))); }
const dekat = (a, b, t) => Math.abs(a - b) <= t, tetap = (logika, cpu, gpu) => () => ({ logika, cpu, gpu });

for (const mz of [false, true]) {
  const E = mz ? 'MZ' : 'MV';
  uji(E + ' HP kuat 60 Hz: tidak ada yang berubah', { mz, hz: 60, beban: tetap(2, 3, 4) }, s => dekat(s.fps, 60, 1) && dekat(s.logika, 60, 1) && /60 FPS\.$/.test(s.status));
  uji(E + ' layar 120 Hz: 120 -> 60 gambar', { mz, hz: 120, beban: tetap(1, 2, 3) }, (s, b) => dekat(s.fps, 60, 1) && dekat(s.logika, 60, 1) && b.fps > 110);
  uji(E + ' layar 90 Hz: 60 gambar', { mz, hz: 90, beban: tetap(1, 2, 3) }, s => dekat(s.fps, 60, 2) && dekat(s.logika, 60, 1.5));
  uji(E + ' GPU lambat (22 ms), gambar kecil: dikunci 30 rata, game tidak melambat', { mz, hz: 60, beban: tetap(2, 3, 22) },
    s => dekat(s.fps, 30, 0.6) && dekat(s.logika, 60, 1) && s.goyang < 1.5 && dekat(s.hitung, 60, 1));
  uji(E + ' GPU lambat 1280x720: resolusi turun, tetap 60', { mz, hz: 60, w: 1280, h: 720, beban: tetap(1.5, 3, 18) },
    (s, b) => dekat(s.fps, 60, 1.5) && dekat(s.logika, 60, 1) && s.kanvas === '960x540' && b.fps < 45);
  uji(E + ' beban dari prosesor 1920x1080: resolusi tidak menolong lalu dikembalikan', { mz, hz: 60, w: 1920, h: 1080, beban: tetap(3, 18, 1) },
    s => s.kanvas === '1920x1080' && dekat(s.fps, 30, 1) && dekat(s.logika, 60, 1.5));
  uji(E + ' mode hemat', { mz, hz: 60, w: 1280, h: 720, lancar: 'hemat', beban: tetap(1, 2, 3) }, s => dekat(s.fps, 30, 0.6) && dekat(s.logika, 60, 1) && s.kanvas === '960x540');
  uji(E + ' kualitas penuh di 120 Hz', { mz, hz: 120, w: 1280, h: 720, lancar: 'penuh', beban: tetap(1, 2, 3) }, s => s.fps > 110 && dekat(s.logika, 60, 1.5) && s.kanvas === '1280x720');
}
uji('MZ 45 FPS: kecepatan game tetap normal (bawaan MZ jadi 25% lebih lambat)', { mz: true, hz: 90, beban: tetap(1, 2, 16) },
  (s, b) => dekat(s.logika, 60, 1.5) && b.logika < 50);
uji('MV logika sangat berat (22 ms per langkah): tidak macet mengejar ketinggalan', { hz: 60, beban: tetap(22, 4, 3) }, (s, b) => b.fps < 4 && s.fps > 6);
uji('MV lama tanpa akumulator, 120 Hz: game tidak lagi dua kali lebih cepat', { lama: true, hz: 120, beban: tetap(1, 2, 3) }, (s, b) => b.logika > 110 && dekat(s.logika, 60, 1) && dekat(s.fps, 60, 1));
uji('MV lama hemat: gambar 30, logika tetap 60', { lama: true, lancar: 'hemat', hz: 60, beban: tetap(1, 2, 3) }, s => dekat(s.logika, 60, 1) && dekat(s.fps, 30, 1) && dekat(s.hitung, 60, 1));
uji('RPG Maker MV lama 90 Hz', { lama: true, hz: 90, beban: tetap(1, 2, 3) }, (s, b) => b.logika > 85 && dekat(s.logika, 60, 1.5));

{ // berat di satu peta, ringan di peta berikutnya: kembali ke 60 saat berganti adegan; yang tetap berat tidak bolak-balik
  let berat = 22; const d = dunia({ hz: 60, beban: () => ({ logika: 2, cpu: 3, gpu: berat }) });
  d.jalan(25); cek('MV terkunci 30 di peta berat', d.G.__OCG_LANCAR__.target() === 30, d.ukur(1));
  let coba = 0; const awal = d.catatan.length;
  for (let i = 0; i < 20; i++) { d.jalan(15); d.gantiAdegan(); }
  coba = d.catatan.slice(awal).filter(s => /belum kuat/.test(s)).length;
  cek('MV peta tetap berat: percobaan naik makin jarang (' + coba + ' dalam 5 menit)', coba >= 1 && coba <= 4, d.catatan);
  berat = 4; d.jalan(400); d.gantiAdegan(); d.jalan(12); const h = d.ukur(5);
  cek('MV peta ringan: kembali ke 60', dekat(h.fps, 60, 1) && d.G.__OCG_LANCAR__.target() === 60, h);
  const e = dunia({ hz: 60, beban: tetap(2, 3, 22) }); e.jalan(25);
  const f = dunia({ hz: 60, beban: tetap(2, 3, 22), simpanan: e.simpanan }); f.jalan(2);
  cek('setelan yang cocok diingat saat game dibuka lagi', f.G.__OCG_LANCAR__.target() === 30, f.ukur(1)); }
{ const d = dunia({ hz: 60, beban: tetap(2, 3, 4) }), L = () => d.G.__OCG_LANCAR__; d.jalan(3);
  L().panas(3); cek('HP panas: 30 FPS', dekat(d.ukur(3).fps, 30, 1)); L().panas(0); cek('HP dingin: 60 lagi', dekat(d.ukur(3).fps, 60, 1));
  L().aturCap(30); cek('batas 30 dari pemain', dekat(d.ukur(3).fps, 30, 1)); L().aturCap(0);
  L().aturMode('hemat'); cek('ganti ke Hemat saat bermain', dekat(d.ukur(3).fps, 30, 1)); L().aturMode('otomatis'); cek('kembali Otomatis', dekat(d.ukur(3).fps, 60, 1)); }
{ // MZ: simpanan gambar saat pindah peta, filter netral, cuaca
  const buang = [], bmp = (n, px) => ({ n, width: px, height: 1000, isReady: () => true, isError: () => false, destroy() { buang.push(n); } });
  const d = dunia({ mz: true, hz: 60, beban: tetap(1, 1, 1), sebelum: G => {
    G.ImageManager = { _cache: {}, loadBitmapFromUrl(u) { return this._cache[u] || (this._cache[u] = bmp(u, 6000)); }, clear() { Object.values(this._cache).forEach(b => b.destroy()); this._cache = {}; } };
    G.Spriteset_Base = function () {}; G.Spriteset_Base.prototype = { updateBaseFilters() {}, updateOverallFilters() {} };
    G.Sprite = function () {}; G.Sprite.prototype = { _updateColorFilter() {} };
    G.Weather = function () {}; G.Weather.prototype = { _updateAllSprites() { this.n = Math.floor(this.power * 10); } }; } });
  d.jalan(1); const G = d.G, IM = G.ImageManager;
  ['a', 'b', 'c', 'd'].forEach(u => IM.loadBitmapFromUrl(u)); IM.loadBitmapFromUrl('a'); IM.clear();
  cek('MZ pindah peta: gambar terakhir dipakai disimpan, sisanya dibuang', Object.keys(IM._cache).sort().join() === 'a,d' && buang.sort().join() === 'b,c', [Object.keys(IM._cache), buang]);
  const ss = new G.Spriteset_Base(), fl = (x) => ({ enabled: true, uniforms: Object.assign({ hue: 0, colorTone: [0, 0, 0, 0], blendColor: [0, 0, 0, 0], brightness: 255 }, x) });
  ss._baseColorFilter = fl({}); ss._overallColorFilter = fl({ brightness: 200 }); ss.updateBaseFilters(); ss.updateOverallFilters();
  cek('MZ filter netral dilewati, filter terpakai tetap', ss._baseColorFilter.enabled === false && ss._overallColorFilter.enabled === true);
  ss._baseColorFilter.uniforms.colorTone = [-60, -60, 0, 0]; ss.updateBaseFilters(); cek('MZ filter menyala lagi saat warna layar diubah', ss._baseColorFilter.enabled === true);
  const w = new G.Weather(); w.power = 9; w._updateAllSprites(); const n1 = w.n; G.__OCG_LANCAR__.aturMode('hemat'); w._updateAllSprites();
  cek('cuaca: penuh di HP kuat, separuh saat hemat, kekuatan asli tidak berubah', n1 === 90 && w.n === 45 && w.power === 9, [n1, w.n]);
  const g = d.catatan.filter(s => /galat/.test(s)); cek('tidak ada galat', !g.length, g); }
{ const d = dunia({ hz: 60, beban: tetap(1, 1, 1), sebelum: G => { G.SceneManager.requestUpdate = function () { }; } });
  d.jalan(2); cek('plugin yang mengganti putaran game sendiri tidak diganggu', d.G.SceneManager.requestUpdate.toString().length < 25); }
{ // TyranoScript: gambar berikutnya disiapkan, yang sudah lewat dibuang, yang memakai variabel dilewati
  const d = [], jam = [], a = [];
  for (let i = 0; i < 40; i++) a.push(i % 4 === 0 ? { name: 'bg', pm: { storage: 'b' + i + '.jpg' } } : i % 4 === 1 ? { name: 'chara_show', pm: { storage: '&f.tokoh' } } :
    i % 4 === 2 ? { name: 'image', pm: { storage: 'i' + i + '.png', layer: '0' } } : { name: 'text', pm: { val: 'halo' } });
  const f = { array_tag: a, current_order_index: 0 }, G = { __OCG_LANCAR_CFG__: { engine: 'TYRANO', mode: 'otomatis' }, document: { hidden: false }, performance: { now: () => 0 },
    localStorage: { getItem: () => null, setItem() {} }, TYRANO: { kag: { ftag: f } }, setInterval: q => jam.push(q), setTimeout() {}, Image: function () { Object.defineProperty(this, 'src', { set(v) { d.push(v); } }); } };
  new Function('window', SUMBER)(G);
  for (let i = 0; i < 40; i++) { f.current_order_index = i; jam.forEach(q => q()); }
  cek('TyranoScript: gambar berikutnya disiapkan tepat sekali', d.length > 12 && new Set(d).size === d.length && d.includes('./data/bgimage/b4.jpg') && d.includes('./data/fgimage/i6.png') && !d.some(u => /&/.test(u)), d); }
process.exit(gagal ? 1 : 0);
