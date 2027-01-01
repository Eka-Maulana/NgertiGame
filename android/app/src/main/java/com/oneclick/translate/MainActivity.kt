package com.oneclick.translate

import android.annotation.SuppressLint
import android.content.Context
import android.content.res.Configuration
import android.graphics.Color
import android.graphics.drawable.ColorDrawable
import android.os.Build
import android.view.View
import android.view.WindowInsetsController
import android.net.Uri
import android.os.Bundle
import android.os.Environment
import android.os.SystemClock
import android.system.Os
import android.view.ViewGroup
import android.webkit.RenderProcessGoneDetail
import android.webkit.ValueCallback
import android.widget.Toast
import android.webkit.WebChromeClient
import android.webkit.WebView
import android.webkit.WebViewClient
import androidx.activity.ComponentActivity
import androidx.activity.OnBackPressedCallback
import androidx.activity.result.contract.ActivityResultContracts
import androidx.core.splashscreen.SplashScreen.Companion.installSplashScreen
import androidx.lifecycle.Lifecycle
import com.chaquo.python.Python
import java.io.File
import kotlin.concurrent.thread

class MainActivity : ComponentActivity() {
    lateinit var web: WebView
    private lateinit var jembatan: Jembatan

    /** Status persiapan Python: "" = belum, "ok", atau pesan galat. */
    @Volatile var siap: String = ""

    /** Halaman web sudah selesai dimuat (layar pembuka ditutup). */
    @Volatile private var halamanSiap = false
    @Volatile private var gcJalan = false
    private var gcTerakhir = 0L

    /** Tombol kembali: dinonaktifkan oleh halaman bila tidak ada yang bisa ditutup (animasi kembali prediktif Android). */
    private lateinit var kembali: OnBackPressedCallback

    /** Proses tampilan WebView mati saat aplikasi di latar; dibuat ulang di onStart. */
    private var webMati = false
    private var zoomTerakhir = 100

    val pilihBerkas = registerForActivityResult(ActivityResultContracts.OpenDocument()) { uri: Uri? ->
        jembatan.berkasDipilih(uri)
    }

    @SuppressLint("SetJavaScriptEnabled")
    override fun onCreate(savedInstanceState: Bundle?) {
        val pembuka = installSplashScreen()
        super.onCreate(savedInstanceState)
        val mulai = SystemClock.uptimeMillis()
        pembuka.setKeepOnScreenCondition { !halamanSiap && SystemClock.uptimeMillis() - mulai < 1500 }
        jembatan = Jembatan(this)
        buatWeb()

        kembali = object : OnBackPressedCallback(true) {
            override fun handleOnBackPressed() {
                if (!webSiap()) { finish(); return }
                web.evaluateJavascript("(window.tombolKembali && window.tombolKembali()) ? 1 : 0",
                    ValueCallback { v -> if (v == "0") finish() })   // hanya keluar bila halaman bilang boleh
            }
        }
        onBackPressedDispatcher.addCallback(this, kembali)
        siapkanPython()
    }

    /** WebView baru berisi halaman aplikasi. Dipanggil saat dibuka, dan lagi bila proses tampilan WebView mati
     *  (mis. kehabisan memori): tanpa ini layar menjadi kosong. Python & proses yang berjalan tidak ikut diulang. */
    @SuppressLint("SetJavaScriptEnabled")
    private fun buatWeb() {
        val zoom = zoomTerakhir             // WebView lama mungkin sudah dihancurkan: jangan dibaca lagi
        web = WebView(this)
        val malam = (resources.configuration.uiMode and Configuration.UI_MODE_NIGHT_MASK) == Configuration.UI_MODE_NIGHT_YES
        web.setBackgroundColor(Color.parseColor(if (malam) "#0A1029" else "#EEF2FF"))
        setContentView(web)
        web.settings.apply {
            javaScriptEnabled = true
            domStorageEnabled = true
            allowFileAccess = true
            textZoom = zoom
        }
        web.webChromeClient = WebChromeClient()
        web.webViewClient = object : WebViewClient() {
            override fun onPageFinished(view: WebView?, url: String?) {
                halamanSiap = true
            }

            override fun onRenderProcessGone(view: WebView?, detail: RenderProcessGoneDetail?): Boolean {
                val crash = detail?.didCrash() == true
                if (crash || Aplikasi.terlihat) CatatanCrash.tulis(this@MainActivity, if (crash) "tampilan" else "memori",
                    if (crash) "Proses tampilan (WebView) crash" else "Proses tampilan (WebView) dihentikan sistem karena memori",
                    "didCrash: $crash\nprioritas saat berhenti: ${detail?.rendererPriorityAtExit()}\naplikasi terlihat: ${Aplikasi.terlihat}")
                (view?.parent as? ViewGroup)?.removeView(view)
                view?.destroy()
                if (lifecycle.currentState.isAtLeast(Lifecycle.State.STARTED)) {
                    Toast.makeText(this@MainActivity, "Tampilan dimuat ulang (memori HP penuh).", Toast.LENGTH_LONG).show()
                    buatWeb()
                } else {
                    webMati = true          // aplikasi di latar: tampilan baru dibuat saat dibuka lagi (onStart)
                }
                return true
            }
        }
        web.addJavascriptInterface(jembatan, "OCT")
        web.loadUrl("file:///android_asset/web/index.html")
    }

    override fun onStart() {
        super.onStart()
        if (webMati) {                      // proses tampilan WebView mati selagi aplikasi ditinggal
            webMati = false
            buatWeb()
        }
        Aplikasi.terlihat = true
        androidx.core.app.NotificationManagerCompat.from(this).cancel(Layanan.ID_SELESAI)
    }

    override fun onStop() {
        Aplikasi.terlihat = false
        super.onStop()
    }

    /** Sistem kekurangan RAM: buang cache WebView dan minta Python membebaskan memori (gc + cache besar). */
    @Suppress("DEPRECATION")
    override fun onTrimMemory(level: Int) {
        super.onTrimMemory(level)
        if (level >= TRIM_MEMORY_RUNNING_LOW) {
            if (webSiap()) web.clearCache(false)
            // Memori sedang sempit: membuat thread baru pun bisa gagal (OutOfMemoryError pthread_create) dan dulu
            // membuat aplikasi tertutup. Satu permintaan sekaligus, paling sering tiap 5 detik, galat diabaikan.
            val kini = SystemClock.elapsedRealtime()
            if (gcJalan || kini - gcTerakhir < 5000) return
            gcTerakhir = kini
            gcJalan = true
            try {
                thread(name = "ngerti-gc") {
                    try { Python.getInstance().getModule("app_api").callAttr("bebaskan_memori", level) } catch (_: Throwable) { }
                    gcJalan = false
                }
            } catch (_: Throwable) {
                gcJalan = false
            }
        }
    }

    override fun onResume() {
        super.onResume()
        if (webSiap()) {
            web.onResume()
            jalankanJs("window.onAktif && window.onAktif()")
        }
    }

    /** Aplikasi ditinggal: WebView berhenti menggambar & menjalankan animasi (proses Python tetap jalan di layanan). */
    override fun onPause() {
        if (webSiap()) web.onPause()
        super.onPause()
    }

    fun folderRoot(): String {
        val pref = getSharedPreferences("oct", Context.MODE_PRIVATE)
        return pref.getString("root", null)
            ?: (File(Environment.getExternalStorageDirectory(), "OneClickTranslate").takeIf { it.isDirectory }
                ?: File(Environment.getExternalStorageDirectory(), "NgertiGame")).absolutePath
    }

    fun simpanRoot(p: String) {
        getSharedPreferences("oct", Context.MODE_PRIVATE).edit().putString("root", p).apply()
    }

    /** Program bawaan (ffmpeg, pngkecil) ada di nativeLibraryDir sebagai lib*.so; dibuat tautan bernama biasa.
     *  (ffprobe tidak lagi dibawa; tautan lama dibersihkan.) */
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
        // inti native Rust (ngerti_core): dimuat Python lewat ctypes dari path ini; tidak ada -> jalur Python
        val inti = File(lib, "libngerti_core.so")
        if (inti.exists()) try { Os.setenv("NGERTI_CORE", inti.absolutePath, true) } catch (_: Exception) { }
        return bin.absolutePath
    }

    /** Salin assets/pembungkus.apk (templat APK game HTML5) ke folder aplikasi agar bisa dibaca Python. */
    private fun siapkanPembungkus(): String? = try {
        val tujuan = File(filesDir, "pembungkus.apk")
        assets.open("pembungkus.apk").use { i -> tujuan.outputStream().use { o -> i.copyTo(o) } }
        tujuan.absolutePath
    } catch (_: Exception) {
        null
    }

    fun siapkanPython() {
        siap = ""
        thread(name = "siapkan") {
            siap = try {
                val root = folderRoot()
                if (jembatan.izinAda()) File(root).mkdirs()
                val api = Python.getInstance().getModule("app_api")
                api.callAttr("siapkan", root, siapkanBin(), Penanda)
                siapkanPembungkus()?.let { api.callAttr("atur_pembungkus", it) }
                "ok"
            } catch (e: Throwable) {
                "Gagal menyiapkan Python: $e"
            }
            jalankanJs("window.onSiap && window.onSiap()")
        }
    }

    /** Ukuran huruf WebView + warna/ikon bilah status & navigasi sesuai mode yang dipilih di Pengaturan > Tampilan. */
    @Suppress("DEPRECATION")
    fun aturTampilan(gelap: Boolean, huruf: Int) {
        if (!webSiap()) return
        zoomTerakhir = huruf
        if (web.settings.textZoom != huruf) web.settings.textZoom = huruf
        val warna = if (gelap) Color.parseColor("#0A1029") else Color.parseColor("#EEF2FF")
        window.statusBarColor = warna
        window.navigationBarColor = warna
        window.setBackgroundDrawable(ColorDrawable(warna))
        web.setBackgroundColor(warna)
        if (Build.VERSION.SDK_INT >= 30) {
            val terang = WindowInsetsController.APPEARANCE_LIGHT_STATUS_BARS or WindowInsetsController.APPEARANCE_LIGHT_NAVIGATION_BARS
            window.insetsController?.setSystemBarsAppearance(if (gelap) 0 else terang, terang)
        } else {
            val f = View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR or View.SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR
            val v = window.decorView
            v.systemUiVisibility = if (gelap) v.systemUiVisibility and f.inv() else v.systemUiVisibility or f
        }
    }

    /** Dipanggil halaman: true = tombol kembali ditangani halaman, false = biarkan Android (keluar dengan animasi). */
    fun aturKembali(bisa: Boolean) {
        if (::kembali.isInitialized && kembali.isEnabled != bisa) kembali.isEnabled = bisa
    }

    fun jalankanJs(js: String) {
        runOnUiThread { if (webSiap()) web.evaluateJavascript(js, null) }
    }

    /** WebView ada dan belum dihancurkan (lihat onRenderProcessGone). */
    private fun webSiap(): Boolean = ::web.isInitialized && !webMati
}
