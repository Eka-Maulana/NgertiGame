package com.oneclick.translate

import android.annotation.SuppressLint
import android.content.Context
import android.net.Uri
import android.os.Bundle
import android.os.Environment
import android.system.Os
import android.webkit.ValueCallback
import android.webkit.WebChromeClient
import android.webkit.WebView
import android.webkit.WebViewClient
import androidx.activity.ComponentActivity
import androidx.activity.OnBackPressedCallback
import androidx.activity.result.contract.ActivityResultContracts
import com.chaquo.python.Python
import java.io.File
import kotlin.concurrent.thread

class MainActivity : ComponentActivity() {
    lateinit var web: WebView
    private lateinit var jembatan: Jembatan

    /** Status persiapan Python: "" = belum, "ok", atau pesan galat. */
    @Volatile var siap: String = ""

    val pilihBerkas = registerForActivityResult(ActivityResultContracts.OpenDocument()) { uri: Uri? ->
        jembatan.berkasDipilih(uri)
    }

    @SuppressLint("SetJavaScriptEnabled")
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        web = WebView(this)
        setContentView(web)
        jembatan = Jembatan(this)
        web.settings.apply {
            javaScriptEnabled = true
            domStorageEnabled = true
            allowFileAccess = true
            textZoom = 100
        }
        web.webChromeClient = WebChromeClient()
        web.webViewClient = WebViewClient()
        web.addJavascriptInterface(jembatan, "OCT")
        web.loadUrl("file:///android_asset/web/index.html")

        onBackPressedDispatcher.addCallback(this, object : OnBackPressedCallback(true) {
            override fun handleOnBackPressed() {
                web.evaluateJavascript("(window.tombolKembali && window.tombolKembali()) ? 1 : 0",
                    ValueCallback { v -> if (v == "0") finish() })   // hanya keluar bila halaman bilang boleh
            }
        })
        siapkanPython()
    }

    override fun onStart() {
        super.onStart()
        Aplikasi.terlihat = true
        androidx.core.app.NotificationManagerCompat.from(this).cancel(Layanan.ID_SELESAI)
    }

    override fun onStop() {
        Aplikasi.terlihat = false
        super.onStop()
    }

    override fun onResume() {
        super.onResume()
        if (::web.isInitialized) jalankanJs("window.onAktif && window.onAktif()")
    }

    fun folderRoot(): String {
        val pref = getSharedPreferences("oct", Context.MODE_PRIVATE)
        return pref.getString("root", null)
            ?: File(Environment.getExternalStorageDirectory(), "OneClickTranslate").absolutePath
    }

    fun simpanRoot(p: String) {
        getSharedPreferences("oct", Context.MODE_PRIVATE).edit().putString("root", p).apply()
    }

    /** Program bawaan (ffmpeg, ffprobe, pngkecil) ada di nativeLibraryDir sebagai lib*.so; dibuat tautan bernama biasa. */
    private fun siapkanBin(): String {
        val bin = File(filesDir, "bin")
        bin.mkdirs()
        val lib = applicationInfo.nativeLibraryDir
        val peta = mapOf("ffmpeg" to "libffmpeg.so", "ffprobe" to "libffprobe.so",
                         "pngquant" to "libpngkecil.so", "optipng" to "libpngkecil.so")
        for ((nama, berkas) in peta) {
            val sumber = File(lib, berkas)
            val tautan = File(bin, nama)
            try {
                tautan.delete()
                if (sumber.exists()) Os.symlink(sumber.absolutePath, tautan.absolutePath)
            } catch (_: Exception) { }
        }
        return bin.absolutePath
    }

    fun siapkanPython() {
        siap = ""
        thread(name = "siapkan") {
            siap = try {
                val root = folderRoot()
                if (jembatan.izinAda()) File(root).mkdirs()
                Python.getInstance().getModule("app_api").callAttr("siapkan", root, siapkanBin(), Penanda)
                "ok"
            } catch (e: Throwable) {
                "Gagal menyiapkan Python: $e"
            }
            jalankanJs("window.onSiap && window.onSiap()")
        }
    }

    fun jalankanJs(js: String) {
        runOnUiThread { if (::web.isInitialized) web.evaluateJavascript(js, null) }
    }
}
