package com.oneclick.pembungkus;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Intent;
import android.content.pm.ActivityInfo;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.view.KeyEvent;
import android.view.View;
import android.view.Window;
import android.view.WindowInsets;
import android.view.WindowInsetsController;
import android.view.WindowManager;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;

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
            w.getAttributes().layoutInDisplayCutoutMode = WindowManager.LayoutParams.LAYOUT_IN_DISPLAY_CUTOUT_MODE_SHORT_EDGES;
        }

        web = new WebView(this);
        web.setBackgroundColor(0xFF000000);
        setContentView(web);
        layarPenuh();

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

        web.setWebChromeClient(new WebChromeClient());
        web.setWebViewClient(new WebViewClient() {
            @Override
            public WebResourceResponse shouldInterceptRequest(WebView v, WebResourceRequest r) {
                Uri u = r.getUrl();
                if (!HOST.equals(u.getHost())) return null;
                return berkas(u.getPath());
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
        });
        if (simpanan == null) web.loadUrl(AWAL + "index.html");
        else web.restoreState(simpanan);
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

    /** Sajikan assets/www/<path>; 404 bila tidak ada (game memang sering mencoba beberapa nama file). */
    private WebResourceResponse berkas(String path) {
        if (path == null || path.equals("/") || path.isEmpty()) path = "/index.html";
        String rel = "www" + path;
        Map<String, String> kepala = new HashMap<>();
        kepala.put("Access-Control-Allow-Origin", "*");
        kepala.put("Cache-Control", "no-cache");
        try {
            InputStream i = getAssets().open(rel, android.content.res.AssetManager.ACCESS_STREAMING);
            return new WebResourceResponse(jenis(path), null, 200, "OK", kepala, i);
        } catch (Exception e) {
            return new WebResourceResponse("text/plain", "utf-8", 404, "Not Found", kepala,
                    new ByteArrayInputStream(new byte[0]));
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
            case "mp4": return "video/mp4";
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
        if (fokus) layarPenuh();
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

    @Override
    protected void onPause() {
        if (web != null) {
            web.evaluateJavascript(jsSuara(false), null);
            web.onPause();
        }
        super.onPause();
    }

    @Override
    protected void onResume() {
        super.onResume();
        if (web != null) {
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
        if (web != null) {
            web.destroy();
            web = null;
        }
        super.onDestroy();
    }
}
