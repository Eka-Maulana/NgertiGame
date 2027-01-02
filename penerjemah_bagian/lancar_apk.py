# Bagian dari penerjemah.py (lancar_apk). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
# ==========================================================
# MODE LANCAR OTOMATIS di APK hasil porting: satu APK untuk semua HP, beban gambar menyesuaikan HP saat dimainkan.
#   MV/MZ (js/ocg_lancar.js):
#     - selalu: layar 90/120 Hz tidak menggambar lebih dari 60 kali per detik; filter layar yang sedang netral dilewati (gambar
#       sama persis); game tidak "mengejar" ketinggalan sampai macet; MZ tetap berkecepatan normal di 20-59 FPS.
#     - bila FPS turun, bertahap: efek (cuaca, cahaya, blur, partikel) -> resolusi gambar -> kunci 30 FPS. Langkah yang
#       ternyata tidak menolong dibatalkan. Yang berkurang hanya banyaknya gambar; logika game tetap 60 langkah per detik.
#     - gambar peta tujuan disiapkan lebih awal dan memori gambar disesuaikan RAM.
#   TyranoScript: gambar berikutnya di skenario disiapkan lebih awal.
#   Godot, LÖVE, Ren'Py: lihat GD_LANCAR_*, LUA_LANCAR dan RPY_LANCAR_ISI di bawah.
# ==========================================================

LANCAR_PILIHAN = ("otomatis", "hemat", "penuh", "mati")


def mode_lancar(opsi=None):
    """Mode lancar untuk APK yang dibuat: opsi build > pengaturan apk_lancar > otomatis."""
    m = str((opsi or {}).get("lancar", SET.get("apk_lancar", "otomatis")) or "otomatis").lower()
    return m if m in LANCAR_PILIHAN else "otomatis"


def konfigurasi_lancar(opsi, engine):
    """Konfigurasi window.__OCG_LANCAR_CFG__ atau None bila dimatikan / bukan game web."""
    m = mode_lancar(opsi)
    return None if m == "mati" or engine not in MESIN_WEB else {"engine": engine, "mode": m}


def blok_lancar(cfg):
    """Sisipan index.html (sebelum </body>, sebelum menu game) untuk mode lancar."""
    return ("<!-- OCG_LANCAR -->\n<script id=\"ocg-lancar-cfg\">window.__OCG_LANCAR_CFG__ = " +
            json.dumps(cfg, ensure_ascii=True).replace("</", "<\\/") +
            ";</script>\n<script type=\"text/javascript\" src=\"js/ocg_lancar.js\"></script>\n<!-- /OCG_LANCAR -->\n").encode()


JS_OCG_LANCAR = r"""/* js/ocg_lancar.js (NgertiGame) - mode lancar otomatis: beban gambar menyesuaikan kemampuan HP */
(function (G) {
  if (!G || G.__OCG_LANCAR__) return;
  var cfg = G.__OCG_LANCAR_CFG__ || {}, D = G.document, P = G.performance;
  var RPGM = cfg.engine === 'MV' || cfg.engine === 'MZ', KUNCI = 'ocg_lancar_v1', MODE = ['otomatis', 'hemat', 'penuh'];
  function kini() { return P && P.now ? P.now() : Date.now(); }
  function catat(s) { try { if (G.OCTAPK && G.OCTAPK.catat) G.OCTAPK.catat('lancar: ' + s); } catch (e) {} }
  function aman(f) { try { return f(); } catch (e) { catat('galat ' + (e && e.message)); } }

  // ---------- kemampuan HP ----------
  var hp = { ram: 0, rendah: false, inti: 0, hz: 0 };
  try { var ih = JSON.parse(G.OCTAPK.infoHp()); for (var kh in ih) hp[kh] = ih[kh]; } catch (e) {}
  var nav = G.navigator || {};
  if (!hp.ram && nav.deviceMemory) hp.ram = nav.deviceMemory * 1000;      // MB; browser membulatkan (0.5 | 1 | 2 | 4 | 8)
  if (!hp.inti) hp.inti = nav.hardwareConcurrency || 0;
  // 0 = ringan (RAM sampai 3 GB / Android Go / 4 inti), 1 = sedang, 2 = kuat (RAM 6 GB ke atas)
  var kelas = hp.rendah || (hp.ram && hp.ram < 3300) || (hp.inti && hp.inti <= 4) ? 0 : hp.ram >= 5300 ? 2 : 1;

  var simpan = {};
  try { simpan = JSON.parse(G.localStorage.getItem(KUNCI)) || {}; } catch (e) { simpan = {}; }
  var st = { mode: MODE.indexOf(simpan.mode) >= 0 ? simpan.mode : MODE.indexOf(cfg.mode) >= 0 ? cfg.mode : 'otomatis',
             efek: !!simpan.efek, resolusi: !!simpan.resolusi, tiga: !!simpan.tiga, sia: {} };
  function tulis() { try { G.localStorage.setItem(KUNCI, JSON.stringify(st)); } catch (e) {} }

  var capPemain = 0, panasHP = false, nGambar = 0, kerja = 0, api;
  function hemat() { return st.mode === 'hemat'; }
  function otomatis() { return st.mode === 'otomatis'; }
  function pakaiEfek() { return hemat() || (otomatis() && st.efek); }
  function pakaiRes() { return hemat() || (otomatis() && st.resolusi); }
  function target() {                       // batas FPS yang berlaku; 0 = ikut layar
    if (capPemain > 0) return capPemain;
    if (st.mode === 'penuh') return 0;
    return hemat() || st.tiga || panasHP ? 30 : 60;
  }

  // ---------- jeda layar: ukur dulu lalu gambar hanya bila sudah waktunya ----------
  var selang = 0, contoh = [], tAkhir = 0, jatuh = 0;
  function ukurLayar(t) {                   // selang antar-frame layar (persentil bawah: tidak tertipu frame yang telat)
    if (tAkhir && t > tAkhir && t - tAkhir < 60) {
      contoh.push(t - tAkhir);
      if (contoh.length >= 40) { contoh.sort(function (a, b) { return a - b; }); var s = contoh[8]; contoh = [];
        selang = selang ? Math.min(s, selang * 1.02) : s; }
    }
    tAkhir = t;
  }
  function selangLayar() { return hp.hz > 20 ? 1000 / hp.hz : selang || 16.67; }
  function boleh(t) {
    var c = target(), iv, sl, k;
    if (!c) { jatuh = 0; return true; }
    iv = 1000 / c; sl = selangLayar();
    if (jatuh && t < jatuh - Math.min(sl, 16.67) / 2) return false;
    k = iv / sl;
    jatuh = !jatuh || t - jatuh > iv || Math.abs(k - Math.round(k)) < 0.06 ? t + iv : jatuh + iv;
    return true;
  }

  var n0 = 0, SM, GR;
  function versiMZ() { return !!(G.Utils && G.Utils.RPGMAKER_NAME === 'MZ'); }
  function asliBerisi(f, kata) { try { return typeof f === 'function' && Function.prototype.toString.call(f).indexOf(kata) >= 0; } catch (e) { return false; } }

  // ---------- MV ----------
  var tanpaAkum = false, selangSeling = false;
  function pasangMV() {
    if (!asliBerisi(SM.requestUpdate, 'requestAnimationFrame')) return;       // plugin memakai cara sendiri: jangan diganggu
    tanpaAkum = typeof SM._accumulator !== 'number';
    var nUp = 0, us = SM.updateScene;
    if (us) SM.updateScene = function () {
      // satu putaran bisa berisi beberapa langkah logika; hitungan frame (waktu main, animasi plugin) ikut per langkah
      if (nUp++ && !tanpaAkum && GR && typeof GR.frameCount === 'number') GR.frameCount++;
      return us.apply(this, arguments);
    };
    SM.requestUpdate = function () {
      if (this._stopped) return;
      var s = this;
      G.requestAnimationFrame(function tunggu(t) {
        if (s._stopped) return;
        ukurLayar(t);
        if (!bolehMV(t)) { G.requestAnimationFrame(tunggu); return; }
        var a = kini(), maks = 100;
        nUp = 0;
        if (typeof s._currentTime === 'number' && s._getTimeInMsWithoutMobileSafari) {     // jangan mengejar sampai macet
          var w = s._getTimeInMsWithoutMobileSafari();
          if (w - s._currentTime > maks) s._currentTime = w - maks;
        }
        if (GR) GR._maxSkip = target() === 30 ? 0 : 3;       // lompatan bawaan MV + kunci 30 = tinggal 15 gambar per detik
        s.update();
        kerja += kini() - a;
      });
    };
    var rs = SM.renderScene;
    if (rs) SM.renderScene = function () {
      if (tanpaAkum && target() === 30) {                    // MV lama: satu putaran = satu langkah, jadi hanya gambarnya yang dilewati
        selangSeling = !selangSeling;
        if (selangSeling) { if (GR) GR.frameCount++; return; }
      }
      var r = rs.apply(this, arguments);
      if (!GR || GR._rendered !== false) nGambar++;
      return r;
    };
  }
  function bolehMV(t) {
    if (!tanpaAkum || target() !== 30) return boleh(t);
    var c = capPemain, ya;                                    // MV lama dikunci 30: logika tetap 60 putaran
    capPemain = 60; ya = boleh(t); capPemain = c;
    return ya;
  }

  // ---------- MZ ----------
  function pasangMZ() {
    var h = GR._tickHandler, app = GR._app, lewat = false, akum = 0, sisa = 0;
    if (!h || !app || !app.render) return false;
    GR._tickHandler = function (d) {
      var t = kini();
      ukurLayar(t);
      akum += d;
      if (!boleh(t)) { lewat = true; return; }
      lewat = false; d = akum; akum = 0;
      var r = h.call(this, d);
      kerja += kini() - t;
      return r;
    };
    var ar = app.render;
    app.render = function () {
      if (lewat) return;
      var a = kini(), r = ar.apply(this, arguments);
      kerja += kini() - a; nGambar++;
      return r;
    };
    if (app.ticker && app.ticker.maxFPS) app.ticker.maxFPS = 0;
    // Bawaan MZ membulatkan jumlah langkah per gambar: di 45 FPS game berjalan 25% lebih lambat. Sisa pecahannya disimpan.
    if (asliBerisi(SM.determineRepeatNumber, '_smoothDeltaTime')) SM.determineRepeatNumber = function (d) {
      sisa += Math.min(d, 4);
      var n = Math.min(3, Math.max(0, Math.floor(sisa + 0.3)));
      sisa = Math.min(sisa - n, 1);
      return n;
    };
    return true;
  }

  // ---------- filter layar yang sedang netral dilewati (hasil gambar sama) ----------
  function nol(a) { return !a || !(a[0] || a[1] || a[2] || a[3]); }
  function pasangFilter() {
    var SB = G.Spriteset_Base && G.Spriteset_Base.prototype;
    if (!SB) return;
    ['createWebGLToneChanger', 'updateWebGLToneChanger'].forEach(function (k) {
      var f = SB[k];
      if (typeof f === 'function') SB[k] = function () {
        var r = f.apply(this, arguments), t = this._toneFilter;
        if (t) t.enabled = !nol(this._tone);
        return r;
      };
    });
    function netralMZ(f) {
      var u = f && f.uniforms;
      if (!u || u.brightness === undefined || u.colorTone === undefined || u.hue === undefined || u.blendColor === undefined) return;
      f.enabled = !(u.brightness === 255 && !u.hue && nol(u.colorTone) && !(u.blendColor && u.blendColor[3]));
    }
    [['updateBaseFilters', '_baseColorFilter'], ['updateOverallFilters', '_overallColorFilter']].forEach(function (x) {
      var f = SB[x[0]];
      if (typeof f === 'function') SB[x[0]] = function () { var r = f.apply(this, arguments); netralMZ(this[x[1]]); return r; };
    });
    var SP = G.Sprite && G.Sprite.prototype, uc = SP && SP._updateColorFilter;
    if (versiMZ() && typeof uc === 'function') SP._updateColorFilter = function () { var r = uc.apply(this, arguments); netralMZ(this._colorFilter); return r; };
  }

  // ---------- efek hemat ----------
  function pasangEfek() {
    var W = G.Weather && G.Weather.prototype, f = W && W._updateAllSprites;
    if (typeof f === 'function') W._updateAllSprites = function () {
      if (!pakaiEfek() || !(this.power > 0)) return f.apply(this, arguments);
      var p = this.power;
      this.power = p * 0.5;
      try { return f.apply(this, arguments); } finally { this.power = p; }
    };
    var E = G.PIXI && G.PIXI.particles && G.PIXI.particles.Emitter, u = E && E.prototype.update;
    if (typeof u === 'function') E.prototype.update = function () {
      var h = pakaiEfek();
      if (h && !this.__ngAsli) { this.__ngAsli = [this.frequency, this.maxParticles]; this.frequency *= 2; this.maxParticles = Math.ceil(this.maxParticles / 2); }
      else if (!h && this.__ngAsli) { this.frequency = this.__ngAsli[0]; this.maxParticles = this.__ngAsli[1]; this.__ngAsli = null; }
      return u.apply(this, arguments);
    };
  }
  // Cahaya buatan plugin (Terrax/Community Lighting) menggambar ulang kanvas seukuran layar tiap langkah: cukup tiap dua langkah.
  function pasangCahaya(s) {
    var l = s && s._spriteset && s._spriteset._lightmask, f = l && l.update;
    if (!l || l.__ng || typeof f !== 'function') return;
    l.__ng = true;
    var n = 0;
    l.update = function () { if (pakaiEfek() && n++ % 2) return; return f.apply(this, arguments); };
  }
  function adaEfek() {
    var s = SM && SM._scene, ss = s && s._spriteset;
    if (!ss) return false;
    if (ss._lightmask || (ss._weather && ss._weather.type && ss._weather.type !== 'none' && ss._weather.power > 0)) return true;
    return !!(G.PIXI && G.PIXI.particles && G.PIXI.particles.Emitter) || jelajah(ss, function (f) { return f.blur !== undefined; });
  }
  function jelajah(akar, f) {                // filter pada pohon gambar (dangkal, maks 400 simpul)
    var n = 0, kena = false;
    (function ke(o, d) {
      if (!o || d > 5 || ++n > 400) return;
      (o.filters || []).forEach(function (x) { if (x && f(x)) kena = true; });
      (o.children || []).forEach(function (c) { ke(c, d + 1); });
    })(akar, 0);
    return kena;
  }

  // ---------- resolusi gambar ----------
  var r = 1;
  function skalaHemat() {                    // 1280x720 -> 960x540, 1920x1080 -> 1152x648; game kecil (816x624) dibiarkan
    var a = GR && GR._width * GR._height;
    return a > 700000 ? Math.max(0.6, Math.round(Math.sqrt(518400 / a) * 20) / 20) : 1;
  }
  function webgl() { var R = GR && (GR._renderer || (GR._app && GR._app.renderer)); return R && R.gl ? R : null; }
  function terapRes(paksa) {
    var R = webgl(), v = R && pakaiRes() ? skalaHemat() : 1;
    if (!R || (v === r && !paksa)) return;
    r = v;
    R.resolution = r;
    if (R.rootRenderTarget) R.rootRenderTarget.resolution = r;
    R.resize(GR._width, GR._height);
    ukurKanvas();
    if (GR._centerElement) GR._centerElement(GR._canvas);
    filterRes();
    // mengubah ukuran kanvas mengosongkan gambarnya: gambar ulang saat itu juga supaya tidak berkedip hitam
    if (api.siap && SM._scene && SM._sceneStarted !== false) aman(function () { if (GR._app) GR._app.render(); else R.render(SM._scene); });
  }
  function ukurKanvas() {
    var c = GR._canvas;
    if (!c) return;
    var w = Math.floor(GR._width * r), h = Math.floor(GR._height * r);
    if (r !== 1 && (c.width !== w || c.height !== h)) { c.width = w; c.height = h; }
    c.style.imageRendering = r === 1 ? '' : 'auto';         // kanvas kecil dibesarkan halus, bukan kotak-kotak
  }
  function filterRes() {
    try { if (G.PIXI.settings && G.PIXI.settings.FILTER_RESOLUTION !== undefined) G.PIXI.settings.FILTER_RESOLUTION = r; } catch (e) {}
    var e = pakaiEfek();
    jelajah(SM && SM._scene, function (f) {
      var v = e && f.blur !== undefined ? Math.min(r, 0.5) : r;
      if (typeof f.resolution === 'number' && (f.__ngRes || v !== 1)) { f.resolution = v; f.__ngRes = 1; }
    });
  }
  function pasangRes() {
    var ce = GR._centerElement, uk = GR._updateCanvas, rz = GR._updateRenderer;
    if (ce) GR._centerElement = function (el) {
      if (el !== this._canvas || r === 1) return ce.apply(this, arguments);
      var v = ce.apply(this, arguments);                     // ukuran di layar dihitung dari ukuran game, bukan ukuran kanvas
      el.style.width = this._width * this._realScale + 'px';
      el.style.height = this._height * this._realScale + 'px';
      return v;
    };
    if (uk) GR._updateCanvas = function () { var v = uk.apply(this, arguments); if (r !== 1) ukurKanvas(); return v; };
    if (rz) GR._updateRenderer = function () { if (r !== 1 && !webgl()) r = 1; return rz.apply(this, arguments); };
    // Efek Effekseer (MZ) menggambar langsung ke WebGL dengan ukuran kanvas: beri ukuran game, lalu kalikan resolusinya.
    var SA = G.Sprite_Animation && G.Sprite_Animation.prototype, rd = SA && SA._render;
    if (versiMZ() && typeof rd === 'function' && typeof G.Proxy === 'function') SA._render = function (R) {
      if (r === 1 || !R || !R.gl) return rd.apply(this, arguments);
      var gl = R.gl, VP = gl.VIEWPORT, asal = gl.getParameter(VP), tiru = Object.create(R), fungsi = {};
      var gp = new G.Proxy(gl, { get: function (o, k) {
        if (k === 'viewport') return function (x, y, w, h) { o.viewport(x * r, y * r, w * r, h * r); };
        if (k === 'getParameter') return function (p) { var v = o.getParameter(p); return p === VP ? [v[0] / r, v[1] / r, v[2] / r, v[3] / r] : v; };
        var v = o[k];
        return typeof v === 'function' ? fungsi[k] || (fungsi[k] = v.bind(o)) : v;
      } });
      Object.defineProperty(tiru, 'gl', { value: gp });
      Object.defineProperty(tiru, 'view', { value: { width: GR._width, height: GR._height } });
      try { return rd.call(this, tiru); } finally { gl.viewport(asal[0], asal[1], asal[2], asal[3]); }
    };
  }

  // ---------- memori gambar & menyiapkan peta tujuan ----------
  var urut = 0;
  function pasangMemori() {
    var IC = G.ImageCache, IM = G.ImageManager, R = webgl();
    if (IC && IC.limit > 0 && IC.limit <= 20000000) IC.limit = Math.max(IC.limit, [0, 20000000, 30000000][kelas]);
    if (R && R.textureGC && kelas > 0 && R.textureGC.maxIdle < 600) R.textureGC.maxIdle = 600;   // MV: tekstur diam 1 frame langsung dibuang
    if (versiMZ() && IM && typeof IM.clear === 'function' && typeof IM.loadBitmapFromUrl === 'function' && IM._cache) {
      var lb = IM.loadBitmapFromUrl, cl = IM.clear, jatah = [6000000, 16000000, 30000000][kelas];
      IM.loadBitmapFromUrl = function () { var b = lb.apply(this, arguments); if (b) b.__ngPakai = ++urut; return b; };
      IM.clear = function () {                // MZ membuang semua gambar tiap pindah peta: simpan yang baru dipakai
        var c = this._cache, sisa = {}, px = 0;
        if (!c) return cl.apply(this, arguments);
        Object.keys(c).sort(function (a, b) { return (c[b].__ngPakai || 0) - (c[a].__ngPakai || 0); }).forEach(function (k) {
          var b = c[k], siap = b && b.isReady && b.isReady() && !(b.isError && b.isError()), l = siap ? b.width * b.height : 0;
          if (l && px + l <= api.jatah) { px += l; sisa[k] = b; }
          else if (b && b.destroy) b.destroy();
        });
        this._cache = sisa;
      };
      api.jatah = jatah;
    }
  }
  function memoriTipis() {
    aman(function () {
      api.jatah = Math.min(api.jatah || 0, 4000000);
      if (G.ImageCache && G.ImageCache.limit > 8000000) G.ImageCache.limit = 8000000;
      var IM = G.ImageManager, R = webgl();
      if (IM && IM._imageCache && IM._imageCache._truncateCache) IM._imageCache._truncateCache();
      if (R && R.textureGC) { if (R.textureGC.maxIdle > 60) R.textureGC.maxIdle = 60; if (R.textureGC.run) R.textureGC.run(); }
      catat('memori HP tipis, simpanan gambar dikurangi');
    });
  }
  var antre = [], sedang = false, petaSudah = {};
  function ada(url, cb) {                    // diperiksa dulu: gambar yang tidak ada di game tidak boleh memunculkan pesan galat
    try {
      var x = new G.XMLHttpRequest();
      x.open('HEAD', url); x.onload = function () { cb(x.status >= 200 && x.status < 300); }; x.onerror = function () { cb(false); }; x.send();
    } catch (e) { cb(false); }
  }
  function alamat(folder, nama) {
    var u = folder + (versiMZ() && G.Utils.encodeURI ? G.Utils.encodeURI(nama) : encodeURIComponent(nama)) + '.png';
    var Dk = G.Decrypter;
    if (versiMZ()) return G.Utils.hasEncryptedImages && G.Utils.hasEncryptedImages() ? u + '_' : u;
    return Dk && Dk.hasEncryptedImages && Dk.extToEncryptExt ? Dk.extToEncryptExt(u) : u;
  }
  function lanjutAntre() {
    if (sedang || !antre.length) return;
    var a = antre.shift(), s = SM._scene;
    sedang = true;
    function usai() { sedang = false; G.setTimeout(lanjutAntre, kelas ? 180 : 350); }
    if (a.s !== s || (SM.isSceneChanging && SM.isSceneChanging())) { sedang = false; antre = []; return; }
    if (a.peta) return muatPeta(a, usai);
    ada(alamat(a.folder, a.nama), function (ya) {
      if (!ya || SM._scene !== a.s) return usai();
      aman(function () {
        var b = G.ImageManager[a.cara](a.nama), n = 0;
        (function tunggu() { if (!b || (b.isReady && b.isReady()) || ++n > 40) return usai(); G.setTimeout(tunggu, 50); })();
      });
    });
  }
  function muatPeta(a, usai) {
    var id = ('000' + a.peta).slice(-3), x = new G.XMLHttpRequest();
    x.open('GET', 'data/Map' + id + '.json');
    x.onerror = usai;
    x.onload = function () {
      aman(function () {
        var m = JSON.parse(x.responseText), g = [], sudah = {}, ts = G.$dataTilesets && G.$dataTilesets[m.tilesetId];
        function tambah(folder, cara, nama) { if (nama && !sudah[folder + nama]) { sudah[folder + nama] = 1; g.push({ folder: folder, cara: cara, nama: nama, s: a.s }); } }
        ((ts && ts.tilesetNames) || []).forEach(function (n) { tambah('img/tilesets/', 'loadTileset', n); });
        tambah('img/parallaxes/', 'loadParallax', m.parallaxName);
        (m.events || []).forEach(function (e) { var p = e && e.pages && e.pages[0], i = p && p.image; if (i && g.length < 24) tambah('img/characters/', 'loadCharacter', i.characterName); });
        antre = g.concat(antre);
      });
      usai();
    };
    x.send();
  }
  function siapkanTujuan(s) {
    var m = G.$dataMap, pl = G.$gamePlayer, t = {}, d = [];
    if (!m || !m.events || !G.ImageManager || !G.ImageManager.loadTileset) return;
    m.events.forEach(function (e) {
      ((e && e.pages) || []).forEach(function (p) { (p.list || []).forEach(function (c) {
        var q = c.parameters, j;
        if (c.code !== 201 || !q || q[0] !== 0 || !q[1] || (G.$gameMap && q[1] === G.$gameMap.mapId())) return;
        j = pl ? Math.abs(e.x - pl.x) + Math.abs(e.y - pl.y) : 0;
        if (t[q[1]] === undefined || j < t[q[1]]) t[q[1]] = j;
      }); });
    });
    d = Object.keys(t).sort(function (a, b) { return t[a] - t[b]; }).slice(0, [1, 2, 3][kelas]);
    antre = d.map(function (id) { return { peta: Number(id), s: s }; });
    lanjutAntre();
  }

  // ---------- pengamat: naikkan / turunkan penghematan ----------
  var sAwal = null, tAdegan = 0, tContoh = 0, gContoh = 0, kContoh = 0, baik = 0, hasil = [], uji = null, jeda = 45000, tTiga = 0;
  function pernah(k) { return !!st.sia[k]; }
  function langkahBerikut() {
    if (!st.efek && !pernah('efek') && adaEfek()) return 'efek';
    if (!st.resolusi && !pernah('resolusi') && webgl() && skalaHemat() < 1) return 'resolusi';
    return !st.tiga && !capPemain ? 'tiga' : '';
  }
  function setel(k, v) {
    st[k] = v;
    if (k === 'resolusi') aman(terapRes);
    if (k === 'efek') aman(filterRes);
    if (k === 'tiga' && v) tTiga = kini();
    tulis();
  }
  function rata(a) { var s = 0; a.forEach(function (x) { s += x; }); return a.length ? s / a.length : 0; }
  function amati() {
    var t = kini(), s = SM && SM._scene, dt = t - tContoh, g = nGambar - gContoh, kr = kerja - kContoh;
    tContoh = t; gContoh = nGambar; kContoh = kerja;
    if (s !== sAwal) { sAwal = s; tAdegan = t; hasil = []; aman(function () { adeganBaru(s); }); if (uji) uji.h = []; return; }
    if (!otomatis() || panasHP || dt < 500 || dt > 3000 || (D && D.hidden) || t - tAdegan < 2500) return;
    if (!SM._sceneStarted && SM._sceneStarted !== undefined) return;
    if (SM.isSceneChanging && SM.isSceneChanging()) return;
    var fps = g * 1000 / dt, layar = Math.min(60, 1000 / selangLayar()), T = Math.min(target() || 60, layar);
    api.fps = fps; api.beban = g ? kr / g : 0;
    if (uji) {
      uji.h.push(fps);
      if (uji.h.length < 3) return;
      var sesudah = rata(uji.h.slice(1)), u = uji;
      uji = null; hasil = [];
      if (u.k === 'naik') {                  // coba lepas kunci 30: gagal -> kembali dan tunggu lebih lama
        if (sesudah < 0.87 * layar) { setel('tiga', true); jeda = Math.min(jeda * 2, 600000); catat('60 FPS belum kuat (' + Math.round(sesudah) + '), kembali ke 30'); }
        else { jeda = 45000; catat('kembali ke 60 FPS'); }
      } else if (sesudah < 0.87 * layar && sesudah < u.awal * 1.06) {
        st.sia[u.k] = 1; setel(u.k, false); catat(u.k + ' tidak menolong (' + Math.round(u.awal) + ' -> ' + Math.round(sesudah) + ' FPS), dibatalkan');
      } else catat(u.k + ': ' + Math.round(u.awal) + ' -> ' + Math.round(sesudah) + ' FPS');
      return;
    }
    hasil.push(fps);
    if (hasil.length > 3) hasil.shift();
    if (hasil.length < 3) return;
    var f = rata(hasil);
    if (f < 0.87 * T && hasil.filter(function (x) { return x < 0.87 * T; }).length === 3) {
      var k = langkahBerikut();
      if (!k) return;
      hasil = [];
      if (k === 'tiga') { setel('tiga', true); catat('dikunci 30 FPS (sebelumnya ' + Math.round(f) + ', beban ' + api.beban.toFixed(1) + ' ms)'); }
      else { setel(k, true); uji = { k: k, awal: f, h: [] }; }
    }
  }
  function adeganBaru(s) {
    if (!s) return;
    pasangCahaya(s);
    if (pakaiRes() || r !== 1) { terapRes(); filterRes(); }
    // HP yang sudah dikunci 30 dicoba lagi ke 60 hanya saat berganti adegan, dan hanya bila bebannya ringan
    if (otomatis() && st.tiga && !capPemain && !uji && kini() - tTiga > jeda && api.beban > 0 && api.beban < 16) {
      st.tiga = false; tTiga = kini(); uji = { k: 'naik', awal: 30, h: [] };
    }
    if (G.Scene_Map && s instanceof G.Scene_Map) G.setTimeout(function () { if (SM._scene === s) aman(function () { siapkanTujuan(s); }); }, 2000);
  }

  // ---------- TyranoScript: gambar berikutnya di skenario ----------
  function pasangTyrano() {
    var simpanG = {}, urutG = [], LANJUT = { bg: 'bgimage', chara_show: 'fgimage', chara_new: 'fgimage', chara_mod: 'fgimage', image: 0 }, MAKS = [3, 6, 10][kelas], akhir = -1;
    G.setInterval(function () { aman(function () {
      var k = G.TYRANO && G.TYRANO.kag, f = k && k.ftag, a = f && f.array_tag, i, n, t, u, im;
      if (!a || !a.length || (D && D.hidden) || f.current_order_index === akhir) return;
      akhir = f.current_order_index;
      for (i = akhir + 1, n = 0; i < a.length && i < akhir + 60 && n < MAKS; i++) {
        t = a[i];
        if (!t || !(t.name in LANJUT) || !t.pm || !t.pm.storage || /[&%\[]/.test(t.pm.storage) || !/\.(png|jpe?g|webp|gif)$/i.test(t.pm.storage)) continue;
        u = /^(https?:)?\/\//.test(t.pm.storage) ? '' : './data/' + (LANJUT[t.name] || t.pm.folder || (t.pm.layer === 'base' ? 'bgimage' : 'fgimage')) + '/' + t.pm.storage;
        if (!u) continue;
        n++;
        if (simpanG[u]) continue;
        im = new G.Image(); im.src = u;
        if (im.decode) im.decode().then(null, function () {});
        simpanG[u] = im; urutG.push(u);
        if (urutG.length > MAKS) delete simpanG[urutG.shift()];
        break;                                // satu gambar per putaran
      }
    }); }, 300);
  }

  // ---------- pasang ----------
  function aturHz() { try { if (G.OCTAPK && G.OCTAPK.aturHz) G.OCTAPK.aturHz(st.mode === 'penuh' ? 0 : 60); } catch (e) {} }
  api = G.__OCG_LANCAR__ = {
    mode: function () { return st.mode; }, keadaan: st, kelas: kelas, hp: hp, fps: 0, beban: 0, jatah: 0,
    aturMode: function (m) {
      if (MODE.indexOf(m) < 0) return;
      st.mode = m; st.efek = st.resolusi = st.tiga = false; st.sia = {}; uji = null; hasil = []; jeda = 45000; tulis(); aturHz();
      if (RPGM && GR) { aman(terapRes); aman(filterRes); }
    },
    aturCap: function (n) { capPemain = Number(n) > 0 ? Number(n) : 0; jatuh = 0; uji = null; hasil = []; },
    target: target, resolusi: function () { return r; }, gambar: function () { return nGambar; }, kerja: function () { return kerja; },
    memoriTipis: memoriTipis,
    panas: function (v) { var b = Number(v) >= 3; if (b !== panasHP) { panasHP = b; catat(b ? 'HP panas, dikunci 30 FPS' : 'HP sudah dingin'); } },
    status: function () {
      if (st.mode === 'penuh') return 'Kualitas penuh: tidak ada yang dikurangi.';
      var a = ['batas ' + (target() || 'layar') + ' FPS'];
      if (r !== 1) a.push('resolusi ' + Math.round(r * 100) + '%');
      if (pakaiEfek()) a.push('efek dikurangi');
      return (hemat() ? 'Hemat: ' : 'Otomatis: ') + a.join(', ') + '.';
    },
    siap: false
  };
  aturHz();
  if (cfg.engine === 'TYRANO') { api.siap = true; pasangTyrano(); return; }
  if (!RPGM || !G.requestAnimationFrame) return;
  function pasang() {
    SM = G.SceneManager; GR = G.Graphics;
    var mz = versiMZ();
    if (!(SM && SM._scene && GR && (mz ? GR._tickHandler && GR._app : SM.requestUpdate && SM.update))) {
      if (++n0 < 20000) G.requestAnimationFrame(pasang);
      return;
    }
    aman(pasangFilter); aman(pasangEfek); aman(pasangRes); aman(pasangMemori);
    aman(mz ? pasangMZ : pasangMV);
    aman(terapRes);
    api.siap = true; api.amati = amati;
    G.setInterval(function () { aman(amati); }, 1000);
    catat('HP RAM ' + Math.round(hp.ram) + ' MB, ' + hp.inti + ' inti, layar ' + (hp.hz || '?') + ' Hz -> kelas ' + kelas + '; ' + api.status());
  }
  pasang();
})(typeof window !== 'undefined' ? window : this);
"""


# ---------- Godot: autoload tambahan NgertiLancar (tanpa mengubah skrip game) ----------
# Langkahnya sama: efek berat -> gambar dirender di ukuran asli game lalu dibesarkan -> kunci 30 FPS. _physics_process
# tetap 60 kali per detik dan _process memakai delta, jadi kecepatan game tidak berubah.
_GD_LANCAR_INTI = r'''const MODE = "__MODE__"
const BERKAS = "user://ngerti_lancar.dat"
var st = {"efek": false, "resolusi": false, "tiga": false}
var sia = {}
var hasil = []
var uji = null
var jeda = 45.0
var waktu = 0.0
var gambar0 = 0
var adegan = null
var umur = 0.0
var sejak_tiga = 0.0
var asal_fps = 0
var layar = 60.0
var asal_efek = []
var fps = 0.0

func _mulai():
	layar = _hz()
	asal_fps = _fps_baca()
	if MODE == "hemat":
		st = {"efek": true, "resolusi": true, "tiga": true}
	else:
		var d = _muat()
		if typeof(d) == TYPE_DICTIONARY:
			for k in st.keys():
				st[k] = d.get(k, false) == true
	_terap()

func _batas():
	var b = 0
	if st["tiga"]:
		b = 30
	elif layar > 75.0:
		b = 60
	if asal_fps > 0 and (b == 0 or asal_fps < b):
		b = asal_fps
	return b

func _terap():
	_fps_tulis(_batas())
	_efek(st["efek"])
	_resolusi(st["resolusi"])

func _process(delta):
	waktu += delta
	umur += delta
	sejak_tiga += delta
	if waktu < 1.0:
		return
	var n = _gambar_total()
	fps = float(n - gambar0) / waktu
	gambar0 = n
	waktu = 0.0
	if fps > 75.0 and layar <= 75.0:          # layar cepat yang tidak melaporkan kecepatannya
		layar = fps
		_fps_tulis(_batas())
	var s = get_tree().current_scene
	if s != adegan:
		adegan = s
		umur = 0.0
		hasil = []
		if uji != null:
			uji["h"] = []
		if st["efek"]:
			_efek(true)
		if MODE == "otomatis" and st["tiga"] and uji == null and sejak_tiga > jeda:
			st["tiga"] = false
			_fps_tulis(_batas())
			uji = {"k": "naik", "awal": 30.0, "h": []}
		return
	if MODE != "otomatis" or umur < 2.5 or get_tree().paused:
		return
	_amati()

func _rata(a):
	var s = 0.0
	for x in a:
		s += x
	return s / max(1, a.size())

func _amati():
	var puncak = min(60.0, layar)
	if uji != null:
		uji["h"].append(fps)
		if uji["h"].size() < 3:
			return
		var ses = (uji["h"][1] + uji["h"][2]) / 2.0
		var k = uji["k"]
		if k == "naik":
			if ses < 0.87 * puncak:
				_setel("tiga", true)
				jeda = min(jeda * 2.0, 600.0)
			else:
				jeda = 45.0
				_simpan(st)
		elif ses < 0.87 * puncak and ses < uji["awal"] * 1.06:
			sia[k] = true
			_setel(k, false)
		uji = null
		hasil = []
		return
	var t = puncak
	var b = _batas()
	if b > 0:
		t = min(t, float(b))
	hasil.append(fps)
	if hasil.size() > 3:
		hasil.pop_front()
	if hasil.size() < 3:
		return
	for x in hasil:
		if x >= 0.87 * t:
			return
	var awal = _rata(hasil)
	hasil = []
	if not st["efek"] and not sia.has("efek") and _ada_efek():
		_setel("efek", true)
		uji = {"k": "efek", "awal": awal, "h": []}
	elif not st["resolusi"] and not sia.has("resolusi") and _ada_resolusi():
		_setel("resolusi", true)
		uji = {"k": "resolusi", "awal": awal, "h": []}
	elif not st["tiga"]:
		_setel("tiga", true)
		sejak_tiga = 0.0

func _setel(k, v):
	st[k] = v
	_simpan(st)
	if k == "tiga":
		sejak_tiga = 0.0
		_fps_tulis(_batas())
	elif k == "efek":
		_efek(v)
	else:
		_resolusi(v)

func _lingkungan(akar, out, d):
	if out.size() > 8 or d > 8:
		return
	for a in akar.get_children():
		if a is WorldEnvironment and a.environment != null:
			out.append(a.environment)
		_lingkungan(a, out, d + 1)

func _daftar_efek():
	var out = []
	var v = get_viewport()
	for p in EFEK_LAYAR:
		out.append([v, p[0], p[1]])
	var env = []
	_lingkungan(get_tree().root, env, 0)
	for e in env:
		for p in EFEK_DUNIA:
			out.append([e, p, false])
	return out

func _ada_efek():
	for x in _daftar_efek():
		var n = x[0].get(x[1])
		if n != null and n != x[2]:
			return true
	return false

func _efek(ya):
	if not ya:
		for x in asal_efek:
			if is_instance_valid(x[0]):
				x[0].set(x[1], x[2])
		asal_efek = []
		return
	for x in _daftar_efek():
		var n = x[0].get(x[1])
		if n != null and n != x[2]:
			asal_efek.append([x[0], x[1], n])
			x[0].set(x[1], x[2])
'''

GD_LANCAR_4 = '''# NgertiGame: mode lancar otomatis (disisipkan otomatis, tidak mengubah skrip game)
extends Node
const EFEK_LAYAR = [["msaa_2d", 0], ["msaa_3d", 0], ["screen_space_aa", 0], ["use_taa", false]]
const EFEK_DUNIA = ["glow_enabled", "ssao_enabled", "ssil_enabled", "ssr_enabled", "sdfgi_enabled", "volumetric_fog_enabled"]
''' + _GD_LANCAR_INTI + r'''
var asal_mode = -1
var asal_3d = 1.0

func _ready():
	process_mode = Node.PROCESS_MODE_ALWAYS
	asal_mode = get_tree().root.content_scale_mode
	asal_3d = get_tree().root.scaling_3d_scale
	_mulai()

func _hz():
	var h = DisplayServer.screen_get_refresh_rate()
	return h if h > 20.0 else 60.0

func _gambar_total():
	return Engine.get_frames_drawn()

func _fps_baca():
	return Engine.max_fps

func _fps_tulis(n):
	Engine.max_fps = n

func _bisa_2d():
	var w = get_tree().root
	return asal_mode == Window.CONTENT_SCALE_MODE_CANVAS_ITEMS and w.content_scale_size.y >= 480 and w.size.y > w.content_scale_size.y * 1.15

func _ada_resolusi():
	return _bisa_2d() or get_viewport().get_camera_3d() != null

func _resolusi(ya):
	var w = get_tree().root
	if ya and _bisa_2d():
		w.content_scale_mode = Window.CONTENT_SCALE_MODE_VIEWPORT
	elif not ya and w.content_scale_mode != asal_mode:
		w.content_scale_mode = asal_mode
	w.scaling_3d_scale = min(asal_3d, 0.7) if ya and w.get_camera_3d() != null else asal_3d

func _muat():
	if not FileAccess.file_exists(BERKAS):
		return null
	var f = FileAccess.open(BERKAS, FileAccess.READ)
	return JSON.parse_string(f.get_as_text()) if f != null else null

func _simpan(d):
	var f = FileAccess.open(BERKAS, FileAccess.WRITE)
	if f != null:
		f.store_string(JSON.stringify(d))
'''

GD_LANCAR_3 = '''# NgertiGame: mode lancar otomatis (disisipkan otomatis, tidak mengubah skrip game)
extends Node
const EFEK_LAYAR = [["msaa", 0], ["fxaa", false]]
const EFEK_DUNIA = ["glow_enabled", "ssao_enabled", "ss_reflections_enabled", "dof_blur_far_enabled", "dof_blur_near_enabled"]
''' + _GD_LANCAR_INTI + r'''
var kecil = false

func _ready():
	pause_mode = Node.PAUSE_MODE_PROCESS
	_mulai()

func _hz():
	var h = OS.call("get_screen_refresh_rate") if OS.has_method("get_screen_refresh_rate") else 60.0
	return float(h) if h > 20.0 else 60.0

func _gambar_total():
	return Engine.get_frames_drawn()

func _fps_baca():
	return Engine.target_fps

func _fps_tulis(n):
	Engine.target_fps = n

func _atur(k, c):
	return ProjectSettings.get_setting(k) if ProjectSettings.has_setting(k) else c

func _ukuran():
	return Vector2(_atur("display/window/size/width", 1024), _atur("display/window/size/height", 600))

func _ada_resolusi():
	var u = _ukuran()
	return str(_atur("display/window/stretch/mode", "disabled")) == "2d" and u.y >= 480 and OS.window_size.y > u.y * 1.15

func _resolusi(ya):
	if ya == kecil or (ya and not _ada_resolusi()):
		return
	kecil = ya
	var aspek = {"ignore": SceneTree.STRETCH_ASPECT_IGNORE, "keep": SceneTree.STRETCH_ASPECT_KEEP, "keep_width": SceneTree.STRETCH_ASPECT_KEEP_WIDTH,
		"keep_height": SceneTree.STRETCH_ASPECT_KEEP_HEIGHT, "expand": SceneTree.STRETCH_ASPECT_EXPAND}
	get_tree().set_screen_stretch(SceneTree.STRETCH_MODE_VIEWPORT if ya else SceneTree.STRETCH_MODE_2D,
		aspek.get(str(_atur("display/window/stretch/aspect", "ignore")), SceneTree.STRETCH_ASPECT_IGNORE), _ukuran(), _atur("display/window/stretch/shrink", 1))

func _muat():
	var f = File.new()
	if not f.file_exists(BERKAS) or f.open(BERKAS, File.READ) != OK:
		return null
	var r = JSON.parse(f.get_as_text())
	f.close()
	return r.result if r.error == OK else null

func _simpan(d):
	var f = File.new()
	if f.open(BERKAS, File.WRITE) == OK:
		f.store_string(to_json(d))
		f.close()
'''


def gd_skrip_lancar(mayor, mode):
    """Skrip autoload mode lancar untuk Godot 3/4, atau None (mati / kualitas penuh: game dibiarkan apa adanya)."""
    return None if mode not in ("otomatis", "hemat") else (GD_LANCAR_4 if mayor >= 4 else GD_LANCAR_3).replace("__MODE__", mode)


# ---------- LÖVE: jeda gambar + MSAA (dimuat sebelum main.lua & conf.lua asli) ----------
# Layar 90/120 Hz dibatasi 60 (game LÖVE tanpa dt jadi terlalu cepat). Kunci 30 otomatis hanya bila love.update menerima dt.
LUA_LANCAR = r'''-- NgertiGame: mode lancar otomatis (disisipkan otomatis; game asli tidak diubah)
local MODE = "__MODE__"
local M = {fps = 0, kunci = false, n = 0}
local t0, baik, buruk, jeda, sejak, naik, lanjut = nil, 0, 0, 60, 0, false, nil
local kerja, kerjaAwal = 0, nil

local function pakaiDt()
  local ok, i = pcall(debug.getinfo, love.update, "u")
  return ok and i ~= nil and (i.nparams or 0) > 0
end

local function hz()
  local ok, _, _, f = pcall(love.window.getMode)
  local r = ok and type(f) == "table" and tonumber(f.refreshrate) or 60
  return r > 20 and r or 60
end

local function batas()
  if MODE == "hemat" or M.kunci then return 30 end
  return (hz() > 75 or M.cepat) and 60 or 0
end

local function amati(t)
  if not t0 then t0 = t; M.n = 0; kerja = 0; return end
  if t - t0 < 1 then return end
  M.fps = M.n / (t - t0)
  local beban = M.n > 0 and kerja / M.n or 0
  t0, M.n, kerja = t, 0, 0
  if M.fps > 75 then M.cepat = true end      -- layar cepat yang tidak melaporkan kecepatannya / vsync ditolak
  sejak = sejak + 1
  if MODE ~= "otomatis" or sejak < 3 then return end
  if M.kunci then
    if sejak > jeda and beban < 0.016 then M.kunci = false; naik = true; sejak = 0; buruk = 0 end
    return
  end
  if M.fps < 52 and M.fps < hz() * 0.87 then buruk = buruk + 1 else buruk = 0 end
  if buruk >= 3 and pakaiDt() then
    M.kunci = true
    if naik then jeda = math.min(jeda * 2, 900) end
    naik = false; sejak = 0; buruk = 0
  elseif naik and sejak > 20 then
    naik = false; jeda = 60
  end
end

function M.pasang()
  if M.terpasang or not (love.graphics and love.graphics.present and love.timer) then return end
  M.terpasang = true
  local asli = love.graphics.present
  love.graphics.present = function(...)
    local t, b = love.timer.getTime(), batas()
    if kerjaAwal then kerja = kerja + (t - kerjaAwal) end
    if b > 0 then
      local iv = 1 / b
      if lanjut and t < lanjut - 0.003 then love.timer.sleep(lanjut - 0.003 - t); t = love.timer.getTime() end
      lanjut = (lanjut and t - lanjut < iv) and lanjut + iv or t + iv
    else
      lanjut = nil
    end
    local r = asli(...)
    M.n = M.n + 1
    kerjaAwal = love.timer.getTime()
    amati(kerjaAwal)
    return r
  end
end

-- conf.lua: penghalus tepi (MSAA) dimatikan dan vsync dinyalakan; keduanya paling terasa di GPU HP
function M.conf(f)
  return function(t)
    if f then f(t) end
    if type(t) == "table" and type(t.window) == "table" then
      t.window.msaa = 0
      if not t.window.vsync or t.window.vsync == 0 then t.window.vsync = 1 end
    end
  end
end
return M
'''
LUA_CONF_LANCAR = '''-- NgertiGame: conf.lua asli game + penyesuaian mode lancar
if love.filesystem.getInfo("ngerti_conf_asli.lua") then assert(love.filesystem.load("ngerti_conf_asli.lua"))() end
love.conf = require("ngerti_lancar").conf(love.conf)
'''


# ---------- Ren'Py: simpanan gambar menurut RAM + batas 60 gambar per detik ----------
RPY_LANCAR = "ngerti_lancar.rpy"
RPY_LANCAR_ISI = u"""# Dibuat otomatis oleh NgertiGame: mode lancar. Hapus file ini untuk melepasnya.
init 1500 python:
    def _ngl_pasang(mode):
        ram = 0
        try:
            with open("/proc/meminfo") as f:
                for baris in f:
                    if baris.startswith("MemTotal"):
                        ram = int(baris.split()[1]) // 1024
                        break
        except Exception:
            pass
        kini = getattr(config, "image_cache_size_mb", None)
        if ram and kini and getattr(config, "image_cache_size", None) is None:
            # bawaan 300 MB: di HP RAM 2-3 GB game bisa ditutup Android, di HP RAM 6 GB ke atas bisa lebih besar (gambar jarang dimuat ulang)
            if mode == "hemat" or ram < 3300:
                config.image_cache_size_mb = min(kini, 160)
            elif ram >= 5300:
                config.image_cache_size_mb = max(kini, 400)
        batas = 30 if mode == "hemat" else 60
        if getattr(config, "framerate", None) is None or config.framerate > batas:
            config.framerate = batas
    try:
        _ngl_pasang("__MODE__")
    except Exception:
        pass      # gagal: game tetap jalan dengan setelan aslinya
"""


def renpy_lancar_rpyc(templat_list, mode):
    """Kompilasi RPY_LANCAR_ISI jadi .rpyc dengan format salah satu .rpyc game. -> bytes atau None."""
    if mode not in ("otomatis", "hemat"):
        return None
    for _rel, path in templat_list:
        try:
            return renpy_buat_rpyc(path, RPY_LANCAR_ISI.replace("__MODE__", mode), RPY_LANCAR, prioritas=1500)
        except Exception:
            catat_galat_diam()
    return None
