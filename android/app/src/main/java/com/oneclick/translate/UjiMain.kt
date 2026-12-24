package com.oneclick.translate

import android.app.Activity
import android.app.AlertDialog
import android.content.Intent
import android.content.pm.ActivityInfo
import android.os.Build
import android.os.Bundle
import android.view.KeyEvent
import android.view.View
import android.view.WindowInsets
import android.view.WindowInsetsController
import android.view.WindowManager
import android.webkit.JavascriptInterface
import android.webkit.WebChromeClient
import android.webkit.WebResourceRequest
import android.webkit.WebResourceResponse
import android.webkit.WebView
import android.webkit.WebViewClient
import java.io.ByteArrayInputStream
import java.io.File
import java.io.FileInputStream
import java.util.Locale

/**
 * Uji main game HTML5 (RPG Maker MV/MZ, TyranoScript) yang sudah diterjemahkan, langsung dari folder game
 * tanpa membuat APK. Cara kerjanya sama dengan pembungkus APK: file disajikan lewat alamat https tiruan.
 * Tiap game punya alamat sendiri, jadi save uji main tidak bercampur antar game.
 */
class UjiMain : Activity() {
    private var web: WebView? = null
    private var engine = "MV"
    private lateinit var akar: File
    private lateinit var timpa: File
    private var lapis: File? = null
    private lateinit var host: String

    override fun onCreate(simpanan: Bundle?) {
        super.onCreate(simpanan)
        val i = intent
        akar = File(i.getStringExtra("root") ?: run { finish(); return })
        timpa = File(i.getStringExtra("timpa") ?: "")
        lapis = i.getStringExtra("lapis")?.takeIf { it.isNotEmpty() }?.let { File(it) }?.takeIf { it.isDirectory }
        engine = (i.getStringExtra("engine") ?: "MV").uppercase(Locale.ROOT)
        host = (i.getStringExtra("asal") ?: "uji") + ".appassets.androidplatform.net"
        requestedOrientation = if (i.getStringExtra("orientasi") == "portrait")
            ActivityInfo.SCREEN_ORIENTATION_SENSOR_PORTRAIT else ActivityInfo.SCREEN_ORIENTATION_SENSOR_LANDSCAPE
        window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        if (Build.VERSION.SDK_INT >= 28) window.attributes = window.attributes.also {
            it.layoutInDisplayCutoutMode = if (Build.VERSION.SDK_INT >= 30)
                WindowManager.LayoutParams.LAYOUT_IN_DISPLAY_CUTOUT_MODE_ALWAYS
            else WindowManager.LayoutParams.LAYOUT_IN_DISPLAY_CUTOUT_MODE_SHORT_EDGES
        }
        // Tanpa ini Android 11+ tetap menyisakan area poni/kamera & bilah navigasi untuk isi (pita hitam di tepi),
        // sementara game menghitung ukuran layar penuh -> gambar tergeser dan terpotong di kanan/bawah.
        if (Build.VERSION.SDK_INT >= 30) window.setDecorFitsSystemWindows(false)

        val w = WebView(this)
        web = w
        w.setBackgroundColor(0xFF000000.toInt())
        setContentView(w)
        layarPenuh()
        w.settings.apply {
            javaScriptEnabled = true
            domStorageEnabled = true
            mediaPlaybackRequiresUserGesture = false
            allowFileAccess = false
            allowContentAccess = false
            textZoom = 100
            loadWithOverviewMode = true
            useWideViewPort = true
            setSupportZoom(false)
            builtInZoomControls = false
            cacheMode = android.webkit.WebSettings.LOAD_NO_CACHE
        }
        w.webChromeClient = WebChromeClient()
        if (timpa.path.isNotEmpty()) w.addJavascriptInterface(Debug(), "OCTUJI")
        w.webViewClient = object : WebViewClient() {
            override fun shouldInterceptRequest(v: WebView, r: WebResourceRequest): WebResourceResponse? {
                if (r.url.host != host) return null
                return berkas(r.url.path)
            }

            override fun shouldOverrideUrlLoading(v: WebView, r: WebResourceRequest): Boolean {
                if (r.url.host == host) return false
                try { startActivity(Intent(Intent.ACTION_VIEW, r.url)) } catch (_: Exception) { }
                return true
            }
        }
        if (simpanan == null) w.loadUrl("https://$host/index.html") else w.restoreState(simpanan)
    }

    /** Jembatan kecil untuk panel debug uji main: keluar, dan mencatat suntingan teks / catatan sesi ke folder uji main. */
    inner class Debug {
        @JavascriptInterface
        fun keluar() {
            runOnUiThread { finish() }
        }

        /** Catatan sesi (baris yang tampil, teks lolos, kepanjangan, huruf, galat): diolah aplikasi saat uji main ditutup. */
        @JavascriptInterface
        fun lapor(json: String) {
            if (json.length > 20000) return
            try {
                val f = File(timpa, "sesi_uji.jsonl")
                if (f.length() > 8_000_000) return
                org.json.JSONObject(json)
                f.appendText(json.replace("\n", " ").replace("\r", " ") + "\n", Charsets.UTF_8)
            } catch (_: Exception) { }
        }

        /** Buka baris ini di editor: dicatat, lalu uji main ditutup (aplikasi membuka editor di baris itu). */
        @JavascriptInterface
        fun buka(json: String) {
            try {
                val d = org.json.JSONObject(json)
                val baris = org.json.JSONObject().put("j", "buka").put("i", d.optInt("i", -1)).toString()
                File(timpa, "sesi_uji.jsonl").appendText(baris + "\n", Charsets.UTF_8)
            } catch (_: Exception) { }
            runOnUiThread { finish() }
        }

        @JavascriptInterface
        fun ubah(json: String) {
            if (json.length > 20000) return
            try {
                val d = org.json.JSONObject(json)
                val baris = org.json.JSONObject().put("lama", d.optString("lama")).put("baru", d.optString("baru")).toString()
                File(timpa, "ubah_uji.jsonl").appendText(baris + "\n", Charsets.UTF_8)
            } catch (_: Exception) { }
        }
    }

    private fun berkas(p: String?): WebResourceResponse {
        val path = if (p.isNullOrEmpty() || p == "/") "/index.html" else p
        val kepala = mapOf("Access-Control-Allow-Origin" to "*", "Cache-Control" to "no-cache")
        val rel = path.trimStart('/')
        // timpa (skrip uji main) -> lapis (file asli game, untuk pratinjau tanpa inject) -> folder game
        val f = File(timpa, rel).takeIf { timpa.path.isNotEmpty() && it.isFile }
            ?: lapis?.let { File(it, rel) }?.takeIf { it.isFile } ?: File(akar, rel)
        return try {
            val kanon = f.canonicalPath
            if (!(kanon.startsWith(akar.canonicalPath + File.separator) || kanon.startsWith(timpa.canonicalPath + File.separator)
                    || (lapis != null && kanon.startsWith(lapis!!.canonicalPath + File.separator))))
                throw SecurityException("di luar folder game")
            val utf8 = if (rel.startsWith("oct_")) "utf-8" else null
            WebResourceResponse(jenis(path), utf8, 200, "OK", kepala, FileInputStream(f))
        } catch (_: Exception) {
            catatTakAda(rel)
            WebResourceResponse("text/plain", "utf-8", 404, "Not Found", kepala, ByteArrayInputStream(ByteArray(0)))
        }
    }

    /** File yang diminta game tetapi tidak ada (untuk laporan masalah: gambar/latar hitam). Tiap nama sekali. */
    private val takAda = HashSet<String>()
    private fun catatTakAda(rel: String) {
        if (timpa.path.isEmpty() || rel.isEmpty() || rel == "favicon.ico") return
        synchronized(takAda) {
            if (takAda.size >= 500 || !takAda.add(rel)) return
        }
        try { File(timpa, "tidak_ada.txt").appendText(rel + "\n", Charsets.UTF_8) } catch (_: Exception) { }
    }

    private fun jenis(p: String): String = when (p.substringAfterLast('.', "").lowercase(Locale.ROOT)) {
        "html", "htm" -> "text/html"
        "js", "mjs" -> "application/javascript"
        "json" -> "application/json"
        "css" -> "text/css"
        "png" -> "image/png"
        "jpg", "jpeg" -> "image/jpeg"
        "gif" -> "image/gif"
        "webp" -> "image/webp"
        "svg" -> "image/svg+xml"
        "ogg", "opus" -> "audio/ogg"
        "m4a" -> "audio/mp4"
        "mp3" -> "audio/mpeg"
        "wav" -> "audio/wav"
        "mp4" -> "video/mp4"
        "webm" -> "video/webm"
        "ogv" -> "video/ogg"
        "wasm" -> "application/wasm"
        "ttf" -> "font/ttf"
        "otf" -> "font/otf"
        "woff" -> "font/woff"
        "woff2" -> "font/woff2"
        "txt", "ks", "tjs", "csv" -> "text/plain"
        else -> "application/octet-stream"
    }

    @Suppress("DEPRECATION")
    private fun layarPenuh() {
        if (Build.VERSION.SDK_INT >= 30) {
            window.insetsController?.let {
                it.hide(WindowInsets.Type.systemBars())
                it.systemBarsBehavior = WindowInsetsController.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE
            }
        } else {
            window.decorView.systemUiVisibility = (View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY or View.SYSTEM_UI_FLAG_FULLSCREEN
                or View.SYSTEM_UI_FLAG_HIDE_NAVIGATION or View.SYSTEM_UI_FLAG_LAYOUT_STABLE
                or View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN or View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION)
        }
    }

    override fun onWindowFocusChanged(fokus: Boolean) {
        super.onWindowFocusChanged(fokus)
        if (fokus) layarPenuh()
    }

    /** Kembali: RPG Maker = Esc (menu/batal); tekan lama tidak perlu. Selalu bisa keluar lewat dialog. */
    @Deprecated("Deprecated in Java")
    override fun onBackPressed() {
        val w = web ?: return super.onBackPressed()
        if (engine.startsWith("TYRANO")) {
            tanyaKeluar(); return
        }
        val kini = System.currentTimeMillis()
        if (kini - kembaliTerakhir < 600) { tanyaKeluar(); return }      // ketuk Kembali dua kali cepat = keluar
        kembaliTerakhir = kini
        w.dispatchKeyEvent(KeyEvent(KeyEvent.ACTION_DOWN, KeyEvent.KEYCODE_ESCAPE))
        w.dispatchKeyEvent(KeyEvent(KeyEvent.ACTION_UP, KeyEvent.KEYCODE_ESCAPE))
    }

    private var kembaliTerakhir = 0L

    private fun tanyaKeluar() {
        AlertDialog.Builder(this).setMessage("Selesai uji main?\nSave uji main tersimpan untuk uji berikutnya.")
            .setPositiveButton("Keluar") { _, _ -> finish() }.setNegativeButton("Lanjut main", null).show()
    }

    private fun jsSuara(nyala: Boolean): String =
        if (engine.startsWith("TYRANO")) "try{window.Howler&&Howler.mute(${!nyala})}catch(e){}"
        else "try{window.WebAudio&&WebAudio._context&&WebAudio._context.${if (nyala) "resume" else "suspend"}()}catch(e){}"

    override fun onPause() {
        web?.let { it.evaluateJavascript(jsSuara(false), null); it.onPause() }
        super.onPause()
    }

    override fun onResume() {
        super.onResume()
        web?.let { it.onResume(); it.evaluateJavascript(jsSuara(true), null) }
    }

    override fun onSaveInstanceState(b: Bundle) {
        super.onSaveInstanceState(b)
        web?.saveState(b)
    }

    override fun onDestroy() {
        web?.destroy()
        web = null
        super.onDestroy()
    }
}
