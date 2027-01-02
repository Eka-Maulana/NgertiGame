package com.oneclick.pembungkus;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Intent;
import android.content.pm.ActivityInfo;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.SystemClock;
import android.view.KeyEvent;
import android.view.View;
import android.view.ViewGroup;
import android.view.Window;
import android.view.WindowInsets;
import android.view.WindowInsetsController;
import android.view.WindowManager;
import android.webkit.ConsoleMessage;
import android.webkit.JavascriptInterface;
import android.webkit.RenderProcessGoneDetail;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Toast;

import org.json.JSONObject;

import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.util.HashMap;
import java.util.Locale;
import java.util.Map;

/**
 * Memutar game HTML5 dari assets/www/ lewat alamat https tiruan (bukan file://), sehingga XHR/fetch,
 * localStorage, IndexedDB, dan WebAudio bekerja seperti di browser biasa. Pengaturan dibaca dari
 * assets/oct_pembungkus.json yang ditulis penerjemah.py: engine, orientasi.
 */
public class Utama extends Activity {
    private static final String HOST = "appassets.androidplatform.net";
    private static final String AWAL = "https://" + HOST + "/";

    private WebView web;
    private String engine = "MV";
    private boolean dijeda;
    /** Waktu (uptime) mesin tampilan WebView mati; dipakai agar tidak memuat ulang tanpa henti. */
    private final long[] matiTerakhir = new long[3];
    private int matiKe;
    private volatile long getarTerakhir;
    /** Catatan masalah dari dalam game (galat JS, file tidak ada, video gagal); dibagikan dari menu NgertiGame. */
    private final java.util.ArrayDeque<String> catatan = new java.util.ArrayDeque<>();
    private final java.util.HashSet<String> takAda = new java.util.HashSet<>();

    private void catat(String s) {
        if (s == null) return;
        android.util.Log.w("NgertiGame", s);          // ikut tercatat Pencatat (Download/NgertiGame/log_<paket>.txt)
        synchronized (catatan) {
            if (catatan.size() >= 400) catatan.pollFirst();
            catatan.addLast(new java.text.SimpleDateFormat("HH:mm:ss", Locale.ROOT).format(new java.util.Date()) + " " + s);
        }
    }

    /** Jembatan untuk menu NgertiGame: kirim catatan game lewat Bagikan (mis. ke aplikasi chat atau file). */
    private final class Jembatan {
        @JavascriptInterface
        public void catat(String s) {
            if (s != null && s.length() < 4000) Utama.this.catat("[js] " + s);
        }

        /** Kemampuan HP untuk mode lancar (js/ocg_lancar.js): RAM (MB), Android Go, jumlah inti, kecepatan layar. */
        @JavascriptInterface
        public String infoHp() {
            JSONObject o = new JSONObject();
            try {
                android.app.ActivityManager am = (android.app.ActivityManager) getSystemService(ACTIVITY_SERVICE);
                android.app.ActivityManager.MemoryInfo m = new android.app.ActivityManager.MemoryInfo();
                am.getMemoryInfo(m);
                o.put("ram", m.totalMem / 1048576L);
                o.put("rendah", am.isLowRamDevice());
                o.put("inti", Runtime.getRuntime().availableProcessors());
                o.put("hz", hzLayar > 0 ? hzLayar : Math.round(getWindowManager().getDefaultDisplay().getRefreshRate()));
            } catch (Exception ignored) { }
            return o.toString();
        }

        /** 60 = layar 90/120 Hz diminta berjalan di 60 Hz selama game dibuka; 0 = ikut setelan HP. */
        @JavascriptInterface
        public void aturHz(int hz) {
            runOnUiThread(() -> aturLayarHz(hz));
        }

        /** Getar halus saat tombol layar ditekan: umpan balik sentuh bawaan (tanpa izin VIBRATE, ikut setelan HP). */
        @JavascriptInterface
        public void getar(int ms) {
            final WebView w = web;
            if (w == null) return;
            final long kini = SystemClock.uptimeMillis();
            if (kini - getarTerakhir < 35) return;
            getarTerakhir = kini;
            w.post(() -> {
                int jenis = ms >= 12 ? android.view.HapticFeedbackConstants.KEYBOARD_TAP
                        : (Build.VERSION.SDK_INT >= 27 ? android.view.HapticFeedbackConstants.TEXT_HANDLE_MOVE
                        : android.view.HapticFeedbackConstants.CLOCK_TICK);
                w.performHapticFeedback(jenis);
            });
        }

        @JavascriptInterface
        public void bagikanLog() {
            final StringBuilder b = new StringBuilder();
            b.append("Catatan game NgertiGame · ").append(getPackageName()).append(" · engine ").append(engine)
                    .append(" · Android ").append(Build.VERSION.RELEASE).append(" · ").append(Build.MODEL).append("\n");
            try {
                b.append("WebView ").append(getPackageManager().getPackageInfo("com.google.android.webview", 0).versionName).append("\n");
            } catch (Exception ignored) { }
            synchronized (catatan) {
                for (String s : catatan) b.append(s).append("\n");
            }
            runOnUiThread(() -> {
                try {
                    Intent i = new Intent(Intent.ACTION_SEND);
                    i.setType("text/plain");
                    i.putExtra(Intent.EXTRA_SUBJECT, "Catatan game " + getPackageName());
                    i.putExtra(Intent.EXTRA_TEXT, b.toString());
                    startActivity(Intent.createChooser(i, "Kirim catatan game"));
                } catch (Exception e) {
                    Toast.makeText(Utama.this, "Tidak bisa membagikan catatan", Toast.LENGTH_SHORT).show();
                }
            });
        }
    }

    /** Kecepatan layar yang sedang diminta (Hz); 0 = belum diatur / ikut setelan HP. */
    private volatile int hzLayar;
    private Object pendengarPanas;

    /** Pilih mode layar dengan ukuran sama yang paling dekat ke hz. RPG Maker menghitung 60 langkah per detik: di layar
     *  90 Hz gambar jadi tidak rata, di 120 Hz GPU bekerja dua kali lipat tanpa gerakan yang lebih halus. */
    @SuppressWarnings("deprecation")
    private void aturLayarHz(int hz) {
        try {
            Window w = getWindow();
            WindowManager.LayoutParams lp = w.getAttributes();
            int pilih = 0;
            float dapat = 0;
            if (hz > 0 && Build.VERSION.SDK_INT >= 23) {
                android.view.Display d = getWindowManager().getDefaultDisplay();
                android.view.Display.Mode kini = d.getMode();
                for (android.view.Display.Mode m : d.getSupportedModes()) {
                    if (m.getPhysicalWidth() != kini.getPhysicalWidth() || m.getPhysicalHeight() != kini.getPhysicalHeight()) continue;
                    if (Math.abs(m.getRefreshRate() - hz) < 2.5f && (pilih == 0 || Math.abs(m.getRefreshRate() - hz) < Math.abs(dapat - hz))) {
                        pilih = m.getModeId();
                        dapat = m.getRefreshRate();
                    }
                }
            }
            if (Build.VERSION.SDK_INT >= 23) lp.preferredDisplayModeId = pilih;
            lp.preferredRefreshRate = pilih != 0 ? dapat : 0f;
            w.setAttributes(lp);
            hzLayar = Math.round(dapat);
        } catch (Exception ignored) { }
    }

    /** Kirim kabar ke mode lancar di dalam game (bila terpasang). */
    private void kabarLancar(String js) {
        if (web != null && !dijeda) web.evaluateJavascript("try{window.__OCG_LANCAR__&&__OCG_LANCAR__." + js + "}catch(e){}", null);
    }

    /** HP mulai panas (Android 10+): game dikunci 30 FPS sampai dingin, sebelum Android sendiri memperlambat HP. */
    private void pantauPanas() {
        if (Build.VERSION.SDK_INT < 29 || pendengarPanas != null) return;
        try {
            android.os.PowerManager.OnThermalStatusChangedListener l = s -> kabarLancar("panas(" + s + ")");
            ((android.os.PowerManager) getSystemService(POWER_SERVICE)).addThermalStatusListener(getMainExecutor(), l);
            pendengarPanas = l;
        } catch (Exception ignored) { }
    }

    private void lepasPanas() {
        if (Build.VERSION.SDK_INT < 29 || pendengarPanas == null) return;
        try {
            ((android.os.PowerManager) getSystemService(POWER_SERVICE))
                    .removeThermalStatusListener((android.os.PowerManager.OnThermalStatusChangedListener) pendengarPanas);
        } catch (Exception ignored) { }
        pendengarPanas = null;
    }

    /** RAM HP hampir habis saat bermain: simpanan gambar game dikurangi dulu, daripada game ditutup Android. */
    @Override
    @SuppressWarnings("deprecation")
    public void onTrimMemory(int level) {
        super.onTrimMemory(level);
        if (level == TRIM_MEMORY_RUNNING_LOW || level == TRIM_MEMORY_RUNNING_CRITICAL) kabarLancar("memoriTipis()");
    }

    @Override
    protected void onCreate(Bundle simpanan) {
        super.onCreate(simpanan);
        JSONObject atur = bacaAtur();
        engine = atur.optString("engine", "MV").toUpperCase(Locale.ROOT);
        String o = atur.optString("orientasi", "landscape");
        setRequestedOrientation("portrait".equals(o) ? ActivityInfo.SCREEN_ORIENTATION_SENSOR_PORTRAIT
                : "sensor".equals(o) ? ActivityInfo.SCREEN_ORIENTATION_FULL_SENSOR
                : ActivityInfo.SCREEN_ORIENTATION_SENSOR_LANDSCAPE);
        Window w = getWindow();
        w.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        if (Build.VERSION.SDK_INT >= 28) {
            WindowManager.LayoutParams lp = w.getAttributes();
            lp.layoutInDisplayCutoutMode = Build.VERSION.SDK_INT >= 30
                    ? WindowManager.LayoutParams.LAYOUT_IN_DISPLAY_CUTOUT_MODE_ALWAYS
                    : WindowManager.LayoutParams.LAYOUT_IN_DISPLAY_CUTOUT_MODE_SHORT_EDGES;
            w.setAttributes(lp);
        }
        // Android 11+: isi memakai layar penuh (tanpa sisa area poni/bilah navigasi yang jadi pita hitam).
        if (Build.VERSION.SDK_INT >= 30) w.setDecorFitsSystemWindows(false);

        // Semua engine kecuali "Kualitas penuh" / mode lancar mati: 60 Hz sejak awal (game bisa mengubahnya lewat aturHz)
        String lancar = atur.optString("lancar", "mati");
        if (!"mati".equals(lancar) && !"penuh".equals(lancar)) aturLayarHz(60);
        pantauPanas();

        buatWeb();
        layarPenuh();
        if (simpanan == null) web.loadUrl(AWAL + "index.html");
        else web.restoreState(simpanan);
    }

    private void buatWeb() {
        web = new WebView(this);
        web.setBackgroundColor(0xFF000000);
        setContentView(web);
        web.setFocusable(true);
        web.setFocusableInTouchMode(true);
        web.requestFocus();

        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setMediaPlaybackRequiresUserGesture(false);
        s.setAllowFileAccess(false);
        s.setAllowContentAccess(false);
        s.setTextZoom(100);
        s.setLoadWithOverviewMode(true);
        s.setUseWideViewPort(true);
        s.setSupportZoom(false);
        s.setBuiltInZoomControls(false);
        s.setCacheMode(WebSettings.LOAD_NO_CACHE);

        web.addJavascriptInterface(new Jembatan(), "OCTAPK");
        web.setWebChromeClient(new WebChromeClient() {
            @Override
            public boolean onConsoleMessage(ConsoleMessage m) {
                if (m.messageLevel() == ConsoleMessage.MessageLevel.ERROR || m.messageLevel() == ConsoleMessage.MessageLevel.WARNING) {
                    String sumber = m.sourceId() == null ? "" : m.sourceId().replace(AWAL, "");
                    catat("[" + m.messageLevel().name().toLowerCase(Locale.ROOT) + "] " + m.message() + " (" + sumber + ":" + m.lineNumber() + ")");
                }
                return false;
            }
        });
        web.setWebViewClient(new WebViewClient() {
            @Override
            public WebResourceResponse shouldInterceptRequest(WebView v, WebResourceRequest r) {
                Uri u = r.getUrl();
                if (!HOST.equals(u.getHost())) return null;
                return berkas(u.getPath(), r.getRequestHeaders());
            }

            @Override
            public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest r) {
                Uri u = r.getUrl();
                if (HOST.equals(u.getHost())) return false;
                try {   // tautan ke luar (mis. situs pembuat game) dibuka di browser
                    startActivity(new Intent(Intent.ACTION_VIEW, u));
                } catch (Exception ignored) { }
                return true;
            }

            /** Mesin tampilan WebView mati (kehabisan memori atau crash). Tanpa ini Android menutup aplikasi;
             *  di sini WebView dibuat ulang dan game dimuat ulang. Save tetap aman di localStorage/IndexedDB. */
            @Override
            public boolean onRenderProcessGone(WebView v, RenderProcessGoneDetail d) {
                pulihkanWeb(v);
                return true;
            }
        });
    }

    /** Buang WebView yang mesinnya mati lalu buat yang baru. Bila mati 3 kali dalam 1 menit, aplikasi ditutup
     *  dengan pesan, supaya tidak terjebak memuat ulang terus. */
    private void pulihkanWeb(WebView mati) {
        if (mati != web) {   // WebView lama yang sudah diganti: cukup dibuang
            if (mati != null) try { mati.destroy(); } catch (Exception ignored) { }
            return;
        }
        long kini = SystemClock.uptimeMillis();
        long tertua = matiTerakhir[matiKe % matiTerakhir.length];
        matiTerakhir[matiKe % matiTerakhir.length] = kini;
        matiKe++;
        if (mati != null) {
            ViewGroup induk = (ViewGroup) mati.getParent();
            if (induk != null) induk.removeView(mati);
            try { mati.destroy(); } catch (Exception ignored) { }
        }
        if (mati == web) web = null;
        if (matiKe >= matiTerakhir.length && kini - tertua < 60_000) {
            Toast.makeText(this, "Game berhenti karena memori HP penuh. Tutup aplikasi lain lalu buka lagi.",
                    Toast.LENGTH_LONG).show();
            finish();
            return;
        }
        Toast.makeText(this, "Memori penuh, game dimuat ulang", Toast.LENGTH_SHORT).show();
        buatWeb();
        layarPenuh();
        if (dijeda) {
            web.onPause();
        }
        web.loadUrl(AWAL + "index.html");
    }

    private JSONObject bacaAtur() {
        try (InputStream i = getAssets().open("oct_pembungkus.json")) {
            return new JSONObject(new String(bacaSemua(i), "UTF-8"));
        } catch (Exception e) {
            return new JSONObject();
        }
    }

    private static byte[] bacaSemua(InputStream i) throws java.io.IOException {
        ByteArrayOutputStream o = new ByteArrayOutputStream();
        byte[] b = new byte[16384];
        int n;
        while ((n = i.read(b)) > 0) o.write(b, 0, n);
        return o.toByteArray();
    }

    /** Sajikan assets/www/<path>; 404 bila tidak ada (game memang sering mencoba beberapa nama file).
     *  Media (video/audio) mendukung permintaan Range -> 206 Partial Content, agar cutscene bisa diputar,
     *  dilompati dan diulang (Chromium meminta potongan file, termasuk "bytes=-N" untuk ekor mp4). */
    /** Nama asli aset bila game meminta dengan huruf besar/kecil berbeda (game PC dibuat di Windows, yang tidak
     *  membedakannya). Daftar assets/oct_nama.json: nama huruf kecil (NFC) -> nama sebenarnya. */
    private Map<String, String> petaNama;

    private String namaAsli(String path) {
        if (petaNama == null) {
            petaNama = new HashMap<>();
            try (InputStream i = getAssets().open("oct_nama.json")) {
                JSONObject o = new JSONObject(new String(bacaSemua(i), "UTF-8"));
                java.util.Iterator<String> k = o.keys();
                while (k.hasNext()) {
                    String a = k.next();
                    petaNama.put(a, o.getString(a));
                }
            } catch (Exception ignored) { }
        }
        String p = path.startsWith("/") ? path.substring(1) : path;
        String kunci = java.text.Normalizer.normalize(p, java.text.Normalizer.Form.NFC).toLowerCase(java.util.Locale.ROOT);
        String asli = petaNama.get(kunci);
        return asli != null ? asli : kunci;
    }

    private static boolean adaAset(android.content.res.AssetManager am, String rel) {
        try (InputStream i = am.open(rel)) {
            return true;
        } catch (Exception e) {
            return false;
        }
    }

    private WebResourceResponse berkas(String path, Map<String, String> minta) {
        if (path == null || path.equals("/") || path.isEmpty()) path = "/index.html";
        String rel = "www" + path;
        if (!adaAset(getAssets(), rel)) {
            String lain = "www/" + namaAsli(path);
            if (!lain.equals(rel) && adaAset(getAssets(), lain)) rel = lain;
        }
        Map<String, String> kepala = new HashMap<>();
        kepala.put("Access-Control-Allow-Origin", "*");
        // Gambar boleh dipakai ulang dari memori WebView selama game terbuka (isi aset tidak berubah); data & skrip tidak.
        kepala.put("Cache-Control", jenis(path).startsWith("image/") ? "max-age=3600" : "no-cache");
        String range = null;
        if (minta != null) {
            for (Map.Entry<String, String> e : minta.entrySet()) {
                if ("range".equalsIgnoreCase(e.getKey())) range = e.getValue();
            }
        }
        try {
            InputStream i = getAssets().open(rel, android.content.res.AssetManager.ACCESS_STREAMING);
            // TyranoScript: [bgmovie] (video latar judul/adegan) tidak tampil bila dijawab 206 Partial Content dari sini;
            // dijawab utuh (200) seperti Uji main di aplikasi, yang memutarnya dengan benar.
            if ("TYRANO".equals(engine)) range = null;
            if (range == null || !range.startsWith("bytes=")) {
                if (media(path) && !"TYRANO".equals(engine)) kepala.put("Accept-Ranges", "bytes");
                return new WebResourceResponse(jenis(path), null, 200, "OK", kepala, i);
            }
            long total = panjang(rel);
            if (total <= 0) {   // aset terkompresi: panjangnya tidak diketahui pasti -> kirim utuh (200), bukan potongan salah
                if (media(path)) kepala.put("Accept-Ranges", "none");
                return new WebResourceResponse(jenis(path), null, 200, "OK", kepala, i);
            }
            String spek = range.substring(6).split(",")[0].trim();
            long awal, akhir;
            int strip = spek.indexOf('-');
            try {
                if (strip == 0) {                                  // bytes=-N : N byte terakhir
                    long n = Long.parseLong(spek.substring(1));
                    awal = Math.max(0, total - n);
                    akhir = total - 1;
                } else {
                    awal = Long.parseLong(spek.substring(0, strip));
                    String b = spek.substring(strip + 1);
                    akhir = b.isEmpty() ? total - 1 : Math.min(Long.parseLong(b), total - 1);
                }
            } catch (Exception e) {
                awal = 0;
                akhir = total - 1;
            }
            if (awal >= total || awal > akhir) {
                i.close();
                kepala.put("Content-Range", "bytes */" + total);
                return new WebResourceResponse(jenis(path), null, 416, "Range Not Satisfiable", kepala,
                        new ByteArrayInputStream(new byte[0]));
            }
            i.close();
            InputStream j = getAssets().open(rel, android.content.res.AssetManager.ACCESS_STREAMING);
            long lewat = awal;
            while (lewat > 0) {
                long k = j.skip(lewat);
                if (k <= 0) break;
                lewat -= k;
            }
            long n = akhir - awal + 1;
            kepala.put("Accept-Ranges", "bytes");
            kepala.put("Content-Range", "bytes " + awal + "-" + akhir + "/" + total);
            kepala.put("Content-Length", String.valueOf(n));
            return new WebResourceResponse(jenis(path), null, 206, "Partial Content", kepala, new Terbatas(j, n));
        } catch (Exception e) {
            boolean baru;
            synchronized (takAda) { baru = takAda.size() < 300 && takAda.add(path); }
            if (baru && !path.endsWith("favicon.ico")) catat("[404] " + path);
            kepala.put("Cache-Control", "no-cache");
            return new WebResourceResponse("text/plain", "utf-8", 404, "Not Found", kepala,
                    new ByteArrayInputStream(new byte[0]));
        }
    }

    private static boolean media(String p) {
        String t = jenis(p);
        return t.startsWith("video/") || t.startsWith("audio/");
    }

    /** Ukuran aset tanpa kompresi (dari descriptor); -1 untuk aset terkompresi (available() bukan ukuran utuh). */
    private long panjang(String rel) {
        try (android.content.res.AssetFileDescriptor fd = getAssets().openFd(rel)) {
            return fd.getLength();
        } catch (Exception ignored) { }
        return -1;
    }

    /** Stream yang berhenti setelah n byte (badan respons 206). */
    private static final class Terbatas extends java.io.FilterInputStream {
        private long sisa;
        Terbatas(InputStream i, long n) { super(i); sisa = n; }
        @Override public int read() throws java.io.IOException {
            if (sisa <= 0) return -1;
            int b = super.read();
            if (b >= 0) sisa--;
            return b;
        }
        @Override public int read(byte[] b, int off, int len) throws java.io.IOException {
            if (sisa <= 0) return -1;
            int n = super.read(b, off, (int) Math.min(len, sisa));
            if (n > 0) sisa -= n;
            return n;
        }
        @Override public long skip(long n) throws java.io.IOException {
            long k = super.skip(Math.min(n, sisa));
            sisa -= k;
            return k;
        }
        @Override public int available() throws java.io.IOException {
            return (int) Math.min(super.available(), sisa);
        }
    }

    private static String jenis(String p) {
        String e = p.substring(p.lastIndexOf('.') + 1).toLowerCase(Locale.ROOT);
        switch (e) {
            case "html": case "htm": return "text/html";
            case "js": case "mjs": return "application/javascript";
            case "json": return "application/json";
            case "css": return "text/css";
            case "png": return "image/png";
            case "jpg": case "jpeg": return "image/jpeg";
            case "gif": return "image/gif";
            case "webp": return "image/webp";
            case "svg": return "image/svg+xml";
            case "ogg": return "audio/ogg";
            case "m4a": return "audio/mp4";
            case "mp3": return "audio/mpeg";
            case "wav": return "audio/wav";
            case "opus": return "audio/ogg";
            case "mp4": case "m4v": return "video/mp4";
            case "mov": return "video/quicktime";
            case "webm": return "video/webm";
            case "ogv": return "video/ogg";
            case "wasm": return "application/wasm";
            case "ttf": return "font/ttf";
            case "otf": return "font/otf";
            case "woff": return "font/woff";
            case "woff2": return "font/woff2";
            case "txt": case "ks": case "tjs": case "csv": return "text/plain";
            default: return "application/octet-stream";
        }
    }

    @SuppressWarnings("deprecation")
    private void layarPenuh() {
        if (Build.VERSION.SDK_INT >= 30) {
            WindowInsetsController c = getWindow().getInsetsController();
            if (c != null) {
                c.hide(WindowInsets.Type.systemBars());
                c.setSystemBarsBehavior(WindowInsetsController.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE);
            }
        } else {
            getWindow().getDecorView().setSystemUiVisibility(View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY
                    | View.SYSTEM_UI_FLAG_FULLSCREEN | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION
                    | View.SYSTEM_UI_FLAG_LAYOUT_STABLE | View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN
                    | View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION);
        }
    }

    @Override
    public void onWindowFocusChanged(boolean fokus) {
        super.onWindowFocusChanged(fokus);
        if (!fokus) return;
        layarPenuh();
        // RPG Maker berhenti memperbarui adegan (layar diam/hitam) selama halaman tidak berfokus
        if (web != null && !web.hasFocus()) web.requestFocus();
    }

    /** RPG Maker: tombol kembali = Esc (batal / buka menu). TyranoScript: tanya dulu sebelum keluar. */
    @Override
    @SuppressWarnings("deprecation")
    public void onBackPressed() {
        if (web == null) { super.onBackPressed(); return; }
        if (engine.startsWith("TYRANO")) {
            new AlertDialog.Builder(this)
                    .setMessage("Keluar dari game?\nSimpan permainan dulu bila perlu.")
                    .setPositiveButton("Keluar", (d, i) -> finish())
                    .setNegativeButton("Batal", null)
                    .show();
            return;
        }
        web.dispatchKeyEvent(new KeyEvent(KeyEvent.ACTION_DOWN, KeyEvent.KEYCODE_ESCAPE));
        web.dispatchKeyEvent(new KeyEvent(KeyEvent.ACTION_UP, KeyEvent.KEYCODE_ESCAPE));
    }

    private String jsSuara(boolean nyala) {
        if (engine.startsWith("TYRANO")) return "try{window.Howler&&Howler.mute(" + !nyala + ")}catch(e){}";
        return "try{window.WebAudio&&WebAudio._context&&WebAudio._context." + (nyala ? "resume" : "suspend") + "()}catch(e){}";
    }

    /** Saat ditinggal: suara dihentikan dulu, lalu timer JavaScript (setInterval/setTimeout) dan tata letak
     *  dijeda supaya game tidak terus bekerja di latar (HP panas, baterai). pauseTimers berlaku untuk semua
     *  WebView di aplikasi, jadi dipanggil setelah skrip suara selesai. */
    @Override
    protected void onPause() {
        dijeda = true;
        if (web != null) {
            final WebView w = web;
            w.evaluateJavascript(jsSuara(false), v -> { if (dijeda && w == web) w.pauseTimers(); });
            w.onPause();
        }
        super.onPause();
    }

    @Override
    protected void onResume() {
        super.onResume();
        dijeda = false;
        if (web != null) {
            web.resumeTimers();
            web.onResume();
            web.evaluateJavascript(jsSuara(true), null);
        }
    }

    @Override
    protected void onSaveInstanceState(Bundle b) {
        super.onSaveInstanceState(b);
        if (web != null) web.saveState(b);
    }

    @Override
    protected void onDestroy() {
        lepasPanas();
        if (web != null) {
            web.destroy();
            web = null;
        }
        super.onDestroy();
    }
}
