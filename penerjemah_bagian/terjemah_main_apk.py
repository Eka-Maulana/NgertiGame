# Bagian dari penerjemah.py (terjemah_main_apk). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
# ==========================================================
# TERJEMAH SAAT MAIN (APK RPG Maker MV/MZ dari game PC)
# Untuk game yang filenya tidak bisa diambil teksnya (dikunci pembuatnya): teks diterjemahkan saat game
# menampilkannya, bukan dengan membuka file game. Dialog, pilihan dan nama pembicara ditangkap sesaat sebelum
# digambar, diterjemahkan dengan key AI milik pemain (diisi di menu NgertiGame di dalam game, disimpan di HP itu
# saja, tidak ikut di dalam APK), lalu disimpan di cache HP agar baris yang sama langsung tampil dan bisa offline.
# Perlindungan game tidak dibuka atau dilepas: hanya teks yang sedang ditampilkan game yang dibaca.
# ==========================================================

TL_MAIN_ENGINE = ("MV", "MZ")


def konfigurasi_tl_main(pr, opsi=None):
    """window.__OCG_TL_CFG__ untuk js/ocg_tl.js, atau None bila tidak dipasang.
    Bawaan: dipasang untuk MV/MZ yang belum diterjemahkan (belum Inject). Pengaturan 'apk_tl_main' (True/False) atau
    opsi tl_main: True/'otomatis' = bila belum diterjemahkan, 'ya' = selalu, False/'tidak' = tidak dipasang."""
    opsi = opsi or {}
    if pr.engine not in TL_MAIN_ENGINE:
        return None
    pilih = opsi.get("tl_main", SET.get("apk_tl_main", True))
    if pilih in (False, "tidak", "n"):
        return None
    if pilih != "ya":
        try:
            if sudah_terpasang(pr):
                return None
        except Exception:
            catat_galat_diam()
    model = {"gemini": [m for m in SET.get("model_gemini", []) if m.startswith("gemini")][:4] or ["gemini-2.5-flash"],
             "groq": list(SET.get("model_groq", []))[:3] or ["llama-3.3-70b-versatile"],
             "openrouter": list(SET.get("model_openrouter", []))[:3]}
    return {"engine": pr.engine, "bahasa": nama_tujuan(), "model": model}


def blok_tl_main(cfg):
    """Sisipan index.html (sebelum </body>) untuk terjemah saat main. Dimuat sebelum menu game."""
    return ("<!-- OCG_TL -->\n<script id=\"ocg-tl-cfg\">window.__OCG_TL_CFG__ = " +
            json.dumps(cfg, ensure_ascii=True).replace("</", "<\\/") +
            ";</script>\n<script type=\"text/javascript\" src=\"js/ocg_tl.js\"></script>\n<!-- /OCG_TL -->\n").encode()


def sisip_tl_main(html, cfg):
    """Sisipkan blok terjemah saat main sebelum blok menu game (atau sebelum </body>). Idempoten."""
    html = re.sub(rb"<!-- OCG_TL -->.*?<!-- /OCG_TL -->\n?", b"", html, flags=re.S)
    if not cfg:
        return html
    tag = blok_tl_main(cfg)
    m = re.search(rb"<!-- OCG_MENU -->", html)
    if not m:
        for m in re.finditer(rb"</body\s*>", html, re.I):
            pass
    return (html[:m.start()] + tag + html[m.start():]) if m else html + tag


JS_OCG_TL = r"""/* js/ocg_tl.js (NgertiGame) - terjemah saat main untuk RPG Maker MV/MZ.
   Dialog, pilihan dan nama pembicara diterjemahkan sesaat sebelum tampil, dengan key AI milik pemain (disimpan di HP ini
   saja). Hasilnya disimpan di cache HP: baris yang sama langsung tampil, juga tanpa internet. File game tidak diubah. */
(function (G) {
  if (!G || G.__OCG_TL_LOADED__) return;
  G.__OCG_TL_LOADED__ = true;
  var cfg = G.__OCG_TL_CFG__ || {};
  var LS = G.localStorage, KCFG = 'ocg_tl_cfg', KC = 'ocgtl:';
  var MODEL = cfg.model || {};
  var BAHASA = cfg.bahasa || 'Indonesia';
  var BATAS_TUNGGU = 25000, MAKS_UNIT = 25;

  function baca(k) { try { return JSON.parse(LS.getItem(k)); } catch (e) { return null; } }
  var st = baca(KCFG) || {};
  st.aktif = !!st.aktif;
  st.penyedia = { gemini: 1, groq: 1, openrouter: 1 }[st.penyedia] ? st.penyedia : 'gemini';
  st.key = String(st.key || '');
  st.model = String(st.model || '');
  function tulis() { try { LS.setItem(KCFG, JSON.stringify(st)); } catch (e) {} }

  // ---------- cache di HP ----------
  function hash(s) {
    var a = 0x811c9dc5, b = 0, i, c;
    for (i = 0; i < s.length; i++) { c = s.charCodeAt(i); a ^= c; a = Math.imul(a, 16777619) >>> 0; b = (b * 31 + c) >>> 0; }
    return a.toString(36) + b.toString(36) + s.length.toString(36);
  }
  var memo = {}, penuh = false;
  function ambil(s) {
    if (Object.prototype.hasOwnProperty.call(memo, s)) return memo[s];
    var v = null;
    try { v = LS.getItem(KC + hash(s)); } catch (e) {}
    if (v != null) {
      try { var o = JSON.parse(v); if (o && o.a === s) { memo[s] = o.t; return o.t; } } catch (e) {}
    }
    return null;
  }
  function taruh(s, t) {
    memo[s] = t;
    try { LS.setItem(KC + hash(s), JSON.stringify({ a: s, t: t })); } catch (e) { penuh = true; }
  }
  function jumlahCache() {
    var n = 0, i;
    try { for (i = 0; i < LS.length; i++) if ((LS.key(i) || '').indexOf(KC) === 0) n++; } catch (e) {}
    return n;
  }
  function hapusCache() {
    var k = [], i;
    try { for (i = 0; i < LS.length; i++) if ((LS.key(i) || '').indexOf(KC) === 0) k.push(LS.key(i)); } catch (e) {}
    k.forEach(function (x) { try { LS.removeItem(x); } catch (e) {} });
    memo = {}; penuh = false;
    return k.length;
  }

  // ---------- kode game dilindungi sebagai token ----------
  var RE_KODE = /\\[A-Za-z]+\[[^\]]*\]|\\[A-Za-z]+<[^>]*>|\\[{}$.|!><^\\]|\\[A-Za-z]+|%\d+/g;
  function topeng(s) {
    var tok = [];
    function t(x) { tok.push(x); return '\u27e6' + (tok.length - 1) + '\u27e7'; }
    // kotak nama \n<Nama> (plugin pesan): namanya ikut diterjemahkan, tanda kodenya dijaga
    var r = s.replace(/(\\n[lrc]?<)([^>\n]*)(>)/gi, function (m, a, b, c) { return t(a) + b + t(c); });
    r = r.replace(RE_KODE, function (m) { return t(m); });
    return { t: r, tok: tok };
  }
  function bukaTopeng(s, tok) {
    var pakai = {}, rusak = false;
    var r = String(s).replace(/\u27e6\s*(\d+)\s*\u27e7/g, function (m, i) {
      i = Number(i);
      if (i >= tok.length || pakai[i]) { rusak = true; return ''; }
      pakai[i] = 1;
      return tok[i];
    });
    for (var i = 0; i < tok.length; i++) if (!pakai[i]) rusak = true;
    return rusak ? null : r;
  }
  var RE_HURUF = /[A-Za-z\u00c0-\u024f\u0400-\u04ff\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af\uff66-\uff9f]/;
  function perlu(s) {
    if (!s || typeof s !== 'string' || s.length > 1500) return false;
    return RE_HURUF.test(s.replace(RE_KODE, ''));
  }

  // ---------- permintaan ke penyedia AI ----------
  var tunggu = {}, nId = 0;
  G.__ocgTlJawab = function (id, kode, teks) { var f = tunggu[id]; delete tunggu[id]; if (f) f(kode, teks); };
  function post(url, kepala, isi, cb) {
    if (G.OCTAPK && G.OCTAPK.minta) {
      var id = 't' + (++nId);
      tunggu[id] = cb;
      try { G.OCTAPK.minta(id, url, JSON.stringify(kepala), isi); return; } catch (e) { delete tunggu[id]; }
    }
    if (!G.fetch) { cb(0, 'Tidak ada koneksi'); return; }
    G.fetch(url, { method: 'POST', headers: kepala, body: isi })
      .then(function (r) { return r.text().then(function (t) { cb(r.status, t); }); })
      .catch(function (e) { cb(0, String(e && e.message || e)); });
  }
  var OPENAI = function (url) {
    return {
      url: function () { return url; },
      kepala: function (k) { return { 'Content-Type': 'application/json', 'Authorization': 'Bearer ' + k }; },
      isi: function (p, m) { return JSON.stringify({ model: m, temperature: 0.3, messages: [{ role: 'user', content: p }] }); },
      teks: function (j) { var c = j && j.choices && j.choices[0]; return c && c.message ? String(c.message.content || '') : ''; }
    };
  };
  var PENYEDIA = {
    gemini: {
      url: function (m) { return 'https://generativelanguage.googleapis.com/v1beta/models/' + encodeURIComponent(m) + ':generateContent'; },
      kepala: function (k) { return { 'Content-Type': 'application/json', 'x-goog-api-key': k }; },
      isi: function (p) { return JSON.stringify({ contents: [{ role: 'user', parts: [{ text: p }] }],
                                                  generationConfig: { temperature: 0.3, responseMimeType: 'application/json' } }); },
      teks: function (j) {
        var c = j && j.candidates && j.candidates[0], p = c && c.content && c.content.parts;
        return p ? p.map(function (x) { return x.thought ? '' : (x.text || ''); }).join('') : '';
      }
    },
    groq: OPENAI('https://api.groq.com/openai/v1/chat/completions'),
    openrouter: OPENAI('https://openrouter.ai/api/v1/chat/completions')
  };
  function daftarModel() {
    if (st.model) return [st.model];
    var m = MODEL[st.penyedia] || [];
    return m.length ? m : (st.penyedia === 'gemini' ? ['gemini-2.5-flash'] : []);
  }
  function prompt(arr) {
    return 'Terjemahkan setiap teks game dalam array JSON di bawah ke Bahasa ' + BAHASA + '. Pakai bahasa percakapan yang ' +
      'natural dan sesuai suasana game. Token seperti \u27e60\u27e7 adalah kode game: tulis persis, jangan dihapus, ' +
      'diubah atau dipindah ke teks lain. Nama tokoh ditulis dengan huruf Latin dan tidak diartikan. Pertahankan ' +
      'pindah baris (\\n). Jangan menambah nama pembicara, nomor, atau komentar. Balas HANYA array JSON berisi ' +
      arr.length + ' teks terjemahan dengan urutan yang sama.\n\n' + JSON.stringify(arr);
  }
  function uraiArray(t) {
    t = String(t || '');
    var a = t.indexOf('['), b = t.lastIndexOf(']');
    if (a < 0 || b <= a) return null;
    try { var r = JSON.parse(t.slice(a, b + 1)); return Array.isArray(r) ? r : null; } catch (e) { return null; }
  }
  // terjemahkan daftar teks; cb(ok, pesan)
  function terjemahkan(daftar, cb) {
    var P = PENYEDIA[st.penyedia], models = daftarModel();
    if (!st.key) { cb(false, 'Isi key AI dulu di menu NgertiGame \u203a Terjemah saat main.'); return; }
    if (!models.length) { cb(false, 'Isi nama model di pengaturan Terjemah saat main.'); return; }
    var tp = daftar.map(topeng), arr = tp.map(function (x) { return x.t; }), pr = prompt(arr), ke = 0;
    (function coba() {
      var m = models[ke];
      post(P.url(m), P.kepala(st.key), P.isi(pr, m), function (kode, teks) {
        if (kode === 200) {
          var j = null;
          try { j = JSON.parse(teks); } catch (e) {}
          var hasil = uraiArray(P.teks(j));
          if (hasil && hasil.length === daftar.length) {
            var n = 0;
            hasil.forEach(function (h, i) {
              var b = typeof h === 'string' ? bukaTopeng(h, tp[i].tok) : null;
              if (b != null && b.trim()) { taruh(daftar[i], b); n++; }
            });
            if (n) { cb(true, n + ' teks diterjemahkan.'); return; }
          }
          if (++ke < models.length) { coba(); return; }
          cb(false, 'Jawaban AI tidak bisa dibaca.');
          return;
        }
        if (kode === 401 || kode === 403) { cb(false, 'Key ditolak oleh penyedia (' + kode + ').'); return; }
        if (kode === 400 && st.penyedia === 'gemini' && /API key/i.test(teks)) { cb(false, 'Key Gemini tidak valid.'); return; }
        if (++ke < models.length) { coba(); return; }
        cb(false, kode === 429 ? 'Kuota AI sedang habis, coba lagi nanti.' : kode ? 'Penyedia AI menjawab ' + kode + '.' :
           'Tidak tersambung ke internet.');
      });
    })();
  }

  // ---------- tanda kecil di layar ----------
  var D = G.document, tandaEl = null, tandaTimer = 0;
  function tanda(teks, lama) {
    if (!D || !D.body) return;
    if (!tandaEl) {
      tandaEl = D.createElement('div');
      tandaEl.style.cssText = 'position:fixed;right:8px;bottom:8px;z-index:100012;padding:5px 9px;border-radius:8px;' +
        'background:rgba(0,0,0,.65);color:#fff;font:600 12px sans-serif;pointer-events:none;display:none;max-width:70%';
      D.body.appendChild(tandaEl);
    }
    G.clearTimeout(tandaTimer);
    if (!teks) { tandaEl.style.display = 'none'; return; }
    tandaEl.textContent = teks;
    tandaEl.style.display = 'block';
    if (lama) tandaTimer = G.setTimeout(function () { tandaEl.style.display = 'none'; }, lama);
  }

  // ---------- pesan game ----------
  var sedang = false, mulaiTunggu = 0, istirahatSampai = 0, gagal = {};
  function unitPesan(m) {
    var u = [];
    if (m._texts && m._texts.length) u.push(m._texts.join('\n'));
    (m._choices || []).forEach(function (c) { u.push(String(c)); });
    if (m._speakerName) u.push(String(m._speakerName));
    return u.filter(perlu);
  }
  function interpreterAktif() {
    var daftar = [];
    function tambah(i) { while (i) { if (i._list && i.isRunning && i.isRunning()) daftar.push(i); i = i._childInterpreter; } }
    try {
      if (G.$gameParty && G.$gameParty.inBattle && G.$gameParty.inBattle() && G.$gameTroop) tambah(G.$gameTroop._interpreter);
      if (G.$gameMap) tambah(G.$gameMap._interpreter);
    } catch (e) {}
    return daftar.length ? daftar[daftar.length - 1] : null;
  }
  // teks pesan berikutnya di event yang sedang berjalan: ikut diminta sekalian agar tidak menunggu tiap baris
  function berikutnya(sudah) {
    var it = interpreterAktif(), out = [], ada = {};
    sudah.forEach(function (s) { ada[s] = 1; });
    if (!it) return out;
    var L = it._list, i = it._index, akhir = Math.min(L.length, i + 160);
    function dorong(s) { if (perlu(s) && !ada[s] && ambil(s) == null && !gagal[s]) { ada[s] = 1; out.push(s); } }
    while (i < akhir && out.length + sudah.length < MAKS_UNIT) {
      var c = L[i];
      if (c && c.code === 101) {
        if (c.parameters && c.parameters[4]) dorong(String(c.parameters[4]));
        var baris = [];
        i++;
        while (i < L.length && L[i] && L[i].code === 401) { baris.push(String(L[i].parameters[0])); i++; }
        if (baris.length) dorong(baris.join('\n'));
        continue;
      }
      if (c && c.code === 102 && c.parameters && Array.isArray(c.parameters[0])) c.parameters[0].forEach(function (x) { dorong(String(x)); });
      i++;
    }
    return out;
  }
  function mintaSekarang(kurang) {
    sedang = true;
    mulaiTunggu = Date.now();
    var semua = kurang.concat(berikutnya(kurang));
    tanda('Menerjemahkan\u2026');
    terjemahkan(semua, function (ok, psn) {
      sedang = false;
      if (!ok) {
        kurang.forEach(function (s) { gagal[s] = 1; });
        istirahatSampai = Date.now() + 30000;
        tanda('Terjemah saat main: ' + psn, 5000);
      } else {
        tanda('');
        semua.forEach(function (s) { if (ambil(s) == null) gagal[s] = 1; });
      }
    });
  }
  function bungkus(w, baris, wajah) {
    // baris terjemahan lebih panjang dari aslinya: pindah baris di spasi bila melebihi lebar kotak pesan
    try {
      var lebar = w.contentsWidth() - (wajah ? (G.Window_Base._faceWidth || 144) + 24 : 0) - 8;
      if (!(lebar > 50) || !w.textWidth) return baris;
      var ukur = function (s) {
        var t = w.convertEscapeCharacters ? w.convertEscapeCharacters(s) : s;
        return w.textWidth(t.replace(/\x1b[A-Za-z]+(\[[^\]]*\]|<[^>]*>)?|\x1b[{}$.|!><^]/g, ''));
      };
      var out = [];
      baris.forEach(function (b) {
        if (ukur(b) <= lebar || b.indexOf(' ') < 0) { out.push(b); return; }
        var kata = b.split(' '), kini = '';
        kata.forEach(function (k) {
          var coba = kini ? kini + ' ' + k : k;
          if (kini && ukur(coba) > lebar) { out.push(kini); kini = k; } else kini = coba;
        });
        if (kini) out.push(kini);
      });
      return out;
    } catch (e) { return baris; }
  }
  function terapkan(w, m) {
    if (m._texts && m._texts.length) {
      var t = ambil(m._texts.join('\n'));
      if (t != null) m._texts = bungkus(w, String(t).split('\n'), m._faceName);
    }
    if (m._choices) m._choices = m._choices.map(function (c) { var t = ambil(String(c)); return t != null ? t : c; });
    if (m._speakerName) { var s = ambil(String(m._speakerName)); if (s != null) m._speakerName = s; }
    m._ocgTl = true;
  }
  // true bila pesan siap ditampilkan (terjemahan ada, gagal, atau terlalu lama)
  function siapPesan(w, m) {
    var u = unitPesan(m);
    var kurang = u.filter(function (s) { return ambil(s) == null && !gagal[s]; });
    if (kurang.length && Date.now() > istirahatSampai) {
      if (!sedang) mintaSekarang(kurang);
      if (Date.now() - mulaiTunggu < BATAS_TUNGGU) return false;
      tanda('');
    }
    terapkan(w, m);
    return true;
  }
  function pasang() {
    var WM = G.Window_Message, GM = G.Game_Message, SM = G.SceneManager;
    if (!WM || !GM || !SM || !SM._scene || (G.Scene_Boot && SM._scene instanceof G.Scene_Boot)) return false;
    if (WM.prototype.__ocgTl) return true;
    WM.prototype.__ocgTl = true;
    var hapus = GM.prototype.clear;
    GM.prototype.clear = function () { hapus.apply(this, arguments); this._ocgTl = false; };
    var muat = WM.prototype.updateLoading;
    WM.prototype.updateLoading = function () {
      var m = G.$gameMessage;
      if (st.aktif && st.key && !this._textState && m && !m._ocgTl && (m.hasText() || m.isChoice())) {
        if (!siapPesan(this, m)) return true;
      }
      return muat.apply(this, arguments);
    };
    return true;
  }
  (function tungguGame() { if (!pasang()) G.setTimeout(tungguGame, 300); })();

  // ---------- pengaturan (dibuka dari menu NgertiGame) ----------
  var panel = null;
  function bukaAtur() {
    if (!D || !D.body) return;
    if (!panel) {
      panel = D.createElement('div');
      panel.id = 'ocg-tl-panel';
      panel.style.cssText = 'position:fixed;inset:0;background:rgba(6,10,24,.78);z-index:100013;display:flex;align-items:center;' +
        'justify-content:center;padding:14px;font-family:sans-serif';
      ['touchstart', 'touchmove', 'touchend', 'touchcancel', 'mousedown', 'mousemove', 'mouseup', 'pointerdown', 'pointerup',
       'wheel', 'keydown', 'keyup', 'keypress'].forEach(function (j) {
        panel.addEventListener(j, function (e) { e.stopPropagation(); }, { passive: false });
      });
      D.body.appendChild(panel);
    }
    var b = 'background:#1e2b63;border:1px solid #394ea3;color:#fff;border-radius:10px;padding:9px 8px;font-size:12px;font-weight:700;flex:1 1 auto';
    var on = 'background:#1f9d63;border-color:#5fd39a';
    var inp = 'width:100%;box-sizing:border-box;margin-top:6px;padding:8px;border-radius:8px;border:1px solid #394ea3;background:#0d1433;color:#fff;font-size:13px';
    var bar = 'display:flex;gap:6px;margin-top:8px;flex-wrap:wrap';
    panel.innerHTML = '<div style="background:#141d45;color:#fff;border:1px solid #2e408a;border-radius:16px;padding:14px;width:100%;max-width:340px;max-height:92vh;overflow:auto">' +
      '<div style="display:flex;justify-content:space-between;align-items:center"><b>Terjemah saat main</b>' +
      '<button type="button" id="ocg-tl-tutup" style="' + b + ';flex:0 0 auto">Tutup</button></div>' +
      '<div style="font-size:11px;color:#9aa6d6;margin-top:6px">Dialog, pilihan dan nama pembicara diterjemahkan ke Bahasa ' + BAHASA +
      ' saat tampil. Menu, item dan skill tidak ikut. Hasil disimpan di HP, jadi baris yang sama langsung tampil.</div>' +
      '<div style="' + bar + '"><button type="button" id="ocg-tl-aktif" style="' + b + (st.aktif ? ';' + on : '') + '">' +
      (st.aktif ? 'Nyala' : 'Mati') + '</button></div>' +
      '<div style="font-size:11px;color:#9aa6d6;margin-top:10px">Penyedia AI</div><div style="' + bar + '">' +
      ['gemini', 'groq', 'openrouter'].map(function (p) {
        return '<button type="button" data-p="' + p + '" style="' + b + (st.penyedia === p ? ';' + on : '') + '">' +
          { gemini: 'Gemini', groq: 'Groq', openrouter: 'OpenRouter' }[p] + '</button>';
      }).join('') + '</div>' +
      '<input id="ocg-tl-key" type="password" autocomplete="off" placeholder="Tempel API key" style="' + inp + '" value="">' +
      '<input id="ocg-tl-model" type="text" autocomplete="off" placeholder="Model (kosong = ' + (MODEL[st.penyedia] || [''])[0] + ')" style="' + inp + '" value="">' +
      '<div style="' + bar + '"><button type="button" id="ocg-tl-simpan" style="' + b + '">Simpan</button>' +
      '<button type="button" id="ocg-tl-uji" style="' + b + '">Uji key</button></div>' +
      '<div style="font-size:11px;color:#9aa6d6;margin-top:6px">' + (st.key ? 'Key tersimpan (' + st.key.slice(0, 4) + '\u2026). ' : 'Belum ada key. ') +
      'Key disimpan di HP ini saja dan tidak ikut bila APK dibagikan. Teks game dikirim ke penyedia yang dipilih.</div>' +
      '<div style="' + bar + '"><button type="button" id="ocg-tl-hapus" style="' + b + '">Hapus cache (' + jumlahCache() + ' teks)</button></div>' +
      '<div id="ocg-tl-pesan" style="min-height:16px;margin-top:10px;font-size:12px;color:#c9d4ff">' +
      (penuh ? 'Penyimpanan cache penuh: hapus cache bila perlu.' : '') + '</div></div>';
    panel.style.display = 'flex';
    var $ = function (id) { return D.getElementById(id); };
    var pesan = function (t, ok) { var p = $('ocg-tl-pesan'); p.textContent = t; p.style.color = ok ? '#9ff0b8' : '#ffc38a'; };
    $('ocg-tl-model').value = st.model;
    $('ocg-tl-tutup').onclick = function () { panel.style.display = 'none'; };
    panel.onclick = function (e) { if (e.target === panel) panel.style.display = 'none'; };
    $('ocg-tl-aktif').onclick = function () {
      if (!st.aktif && !st.key) { pesan('Tempel key AI dulu, lalu tekan Simpan.', false); return; }
      st.aktif = !st.aktif; tulis(); bukaAtur();
    };
    panel.querySelectorAll('[data-p]').forEach(function (x) {
      x.onclick = function () { st.penyedia = x.getAttribute('data-p'); st.model = ''; tulis(); bukaAtur(); };
    });
    function ambilIsian() {
      var k = $('ocg-tl-key').value.trim();
      if (k) st.key = k;
      st.model = $('ocg-tl-model').value.trim();
      tulis();
    }
    $('ocg-tl-simpan').onclick = function () {
      ambilIsian();
      if (st.key && !st.aktif) st.aktif = true;
      tulis(); bukaAtur();
      pesan(st.key ? 'Tersimpan. Terjemah saat main menyala.' : 'Belum ada key.', !!st.key);
    };
    $('ocg-tl-uji').onclick = function () {
      ambilIsian();
      pesan('Menguji\u2026', true);
      var contoh = '\u3053\u3093\u306b\u3061\u306f\u3001\u5143\u6c17\uff1f';
      delete memo[contoh];
      terjemahkan([contoh], function (ok, psn) { pesan(ok ? 'Key berfungsi: ' + ambil(contoh) : psn, ok); });
    };
    var yakin = 0;
    $('ocg-tl-hapus').onclick = function () {
      if (Date.now() > yakin) { yakin = Date.now() + 3000; pesan('Ketuk sekali lagi untuk menghapus semua terjemahan tersimpan.', false); return; }
      var n = hapusCache(); gagal = {}; bukaAtur(); pesan(n + ' teks dihapus dari cache.', true);
    };
  }

  G.__OCG_TL__ = { bukaAtur: bukaAtur, keadaan: st, ambil: ambil, taruh: taruh, topeng: topeng, bukaTopeng: bukaTopeng,
                   perlu: perlu, jumlahCache: jumlahCache, hapusCache: hapusCache, terjemahkan: terjemahkan,
                   berikutnya: berikutnya, pasang: pasang, uraiArray: uraiArray, prompt: prompt };
})(typeof window !== 'undefined' ? window : this);
"""
