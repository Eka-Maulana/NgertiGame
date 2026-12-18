# Bagian dari penerjemah.py (teks_jelas). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
# ==========================================================
# TEKS GAME LEBIH JELAS di Uji main (dan opsional di APK dari game PC): ganti font, perbesar teks, garis tepi
# lebih tebal. Berkas game tidak diubah: semuanya lewat skrip oct_font.js yang disisipkan ke index.html.
#   - MV : Window_Base.standardFontFace / standardFontSize / lineHeight, Bitmap.outlineWidth & outlineColor.
#   - MZ : Game_System.mainFontFace / mainFontSize, Window_Base.lineHeight, Bitmap & ColorManager.outlineColor.
#   - TyranoScript: font & garis tepi teks pesan lewat CSS (ukuran mengikuti game).
# Font piksel: Pixelify Sans (SIL OFL 1.1, (c) 2021 The Pixelify Sans Project Authors,
# https://github.com/eifetx/Pixelify-Sans), dipangkas ke huruf Latin (WOFF2). Font "sans" memakai font sistem HP.
# ==========================================================
PILIHAN_FONT = ("asli", "sans", "piksel")
PILIHAN_UKURAN = (100, 110, 125, 150)
PILIHAN_GARIS = ("asli", "tebal")
MESIN_TEKS_JELAS = ("MV", "MZ", "TYRANO")


def konfigurasi_teks_jelas(engine, untuk_apk=False):
    """-> dict pengaturan teks jelas, atau None bila semua masih asli / engine tidak didukung /
    (untuk APK) pilihan 'Pakai juga di APK' mati."""
    if engine not in MESIN_TEKS_JELAS or (untuk_apk and not SET.get("apk_teks_jelas", False)):
        return None
    font = SET.get("teks_font", "asli")
    try:
        ukuran = int(SET.get("teks_ukuran", 100))
    except (TypeError, ValueError):
        ukuran = 100
    garis = SET.get("teks_garis", "asli")
    cfg = {"font": font if font in PILIHAN_FONT else "asli",
           "skala": max(100, min(150, ukuran)) / 100.0,
           "garis": garis if garis in PILIHAN_GARIS else "asli"}
    if cfg["font"] == "asli" and cfg["skala"] == 1.0 and cfg["garis"] == "asli":
        return None
    return cfg


def ringkas_teks_jelas(cfg):
    if not cfg:
        return "teks asli game"
    nama = {"asli": "font asli", "sans": "font sans", "piksel": "font piksel Pixelify Sans"}[cfg["font"]]
    return f"{nama}, ukuran {round(cfg['skala'] * 100)}%" + (", garis tepi tebal" if cfg["garis"] == "tebal" else "")


def js_teks_jelas(engine, cfg):
    """Isi oct_font.js. cfg dari konfigurasi_teks_jelas (None -> skrip kosong yang tidak melakukan apa-apa)."""
    if not cfg:
        return "/* NgertiGame: teks game asli */\n"
    c = dict(cfg, engine=engine)
    if cfg["font"] == "piksel":
        c["data"] = "data:font/woff2;base64," + "".join(FONT_PIKSEL_WOFF2)
    return ("/* NgertiGame: teks game lebih jelas (font, ukuran, garis tepi). Font piksel: Pixelify Sans, SIL OFL 1.1 */\n"
            "window.__OCG_FONT_CFG__ = " + json.dumps(c) + ";\n" + JS_TEKS_JELAS)


JS_TEKS_JELAS = r"""(function () {
  if (window.__OCG_FONT__) return;
  window.__OCG_FONT__ = true;
  var C = window.__OCG_FONT_CFG__ || {};
  var K = C.skala || 1, TEBAL = C.garis === 'tebal';
  var DEPAN = C.font === 'piksel' ? "'NgertiPiksel'" :
              C.font === 'sans' ? "Roboto, 'Noto Sans', 'Droid Sans', Arial, sans-serif" : '';
  if (C.font === 'piksel' && C.data) {
    try {
      if (window.FontFace && document.fonts) {
        var ff = new FontFace('NgertiPiksel', "url(" + C.data + ") format('woff2')");
        document.fonts.add(ff);
        ff.load()['catch'](function (e) { console.warn('[OCG_FONT]', e); });
      } else {
        var st = document.createElement('style');
        st.textContent = "@font-face{font-family:'NgertiPiksel';src:url(" + C.data + ") format('woff2');}";
        (document.head || document.documentElement).appendChild(st);
      }
    } catch (e) { console.warn('[OCG_FONT]', e); }
  }
  function gabung(asal) { return DEPAN ? (asal ? DEPAN + ', ' + asal : DEPAN) : asal; }
  function bungkus(obj, nama, buat) {
    var asal = obj && obj[nama];
    if (typeof asal !== 'function' || asal.__ocgFont) return false;
    obj[nama] = buat(asal);
    obj[nama].__ocgFont = true;
    return true;
  }
  function tingkat(asal) {
    return function () {
      var h = asal.apply(this, arguments);
      return typeof h === 'number' ? Math.round(h * K) : h;
    };
  }
  function rpgm() {
    var MZ = C.engine === 'MZ';
    if (typeof Window_Base === 'undefined') return false;
    if (MZ) {
      if (typeof Game_System === 'undefined') return false;
      if (DEPAN) bungkus(Game_System.prototype, 'mainFontFace', function (a) {
        return function () { return gabung(a.apply(this, arguments)); };
      });
      if (K !== 1) bungkus(Game_System.prototype, 'mainFontSize', tingkat);
    } else {
      if (DEPAN) bungkus(Window_Base.prototype, 'standardFontFace', function (a) {
        return function () { return gabung(a.apply(this, arguments)); };
      });
      if (K !== 1) bungkus(Window_Base.prototype, 'standardFontSize', tingkat);
    }
    if (K !== 1) bungkus(Window_Base.prototype, 'lineHeight', function (a) {
      return function () {
        var h = a.apply(this, arguments);
        return typeof h === 'number' ? Math.max(h, Math.round(h * (1 + (K - 1) * 0.8))) : h;
      };
    });
    if (TEBAL && typeof Bitmap !== 'undefined') {
      bungkus(Bitmap.prototype, 'initialize', function (a) {
        return function () {
          var h = a.apply(this, arguments);
          this.outlineWidth = Math.round((this.outlineWidth || 4) * 1.75);
          this.outlineColor = 'rgba(0, 0, 0, 0.9)';
          return h;
        };
      });
      if (typeof ColorManager !== 'undefined')
        bungkus(ColorManager, 'outlineColor', function () { return function () { return 'rgba(0, 0, 0, 0.9)'; }; });
    }
    return true;
  }
  function tyrano() {
    var css = '';
    if (DEPAN) css += '.message_inner, .message_inner *, .chara_name_area, .chara_name_area * { font-family: ' +
                      DEPAN + ', sans-serif !important; }\n';
    if (TEBAL) css += '.message_inner, .message_inner *, .chara_name_area { text-shadow: ' +
                      '2px 0 0 #000, -2px 0 0 #000, 0 2px 0 #000, 0 -2px 0 #000, 2px 2px 0 #000, -2px -2px 0 #000, ' +
                      '2px -2px 0 #000, -2px 2px 0 #000 !important; }\n';
    if (!css) return true;
    var st = document.createElement('style');
    st.id = 'ocg-font-style';
    st.textContent = css;
    (document.head || document.documentElement).appendChild(st);
    return true;
  }
  var selesai = false;
  function pasang() {
    if (selesai) return;
    try { selesai = C.engine === 'TYRANO' ? tyrano() : rpgm(); } catch (e) { selesai = true; console.warn('[OCG_FONT]', e); }
  }
  // dipasang saat 'load': plugin game sudah termuat (pembungkus ikut membungkus versi plugin), jendela belum dibuat
  if (document.readyState === 'complete') setTimeout(pasang, 0); else window.addEventListener('load', pasang);
})();
"""


FONT_PIKSEL_WOFF2 = (
    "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"
)
