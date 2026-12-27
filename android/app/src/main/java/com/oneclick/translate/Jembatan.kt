package com.oneclick.translate

import android.Manifest
import android.app.DownloadManager
import android.content.Context
import android.content.ActivityNotFoundException
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import android.os.Environment
import android.provider.OpenableColumns
import android.provider.Settings
import android.view.HapticFeedbackConstants
import android.view.WindowManager
import android.webkit.JavascriptInterface
import android.widget.Toast
import androidx.core.content.FileProvider
import com.chaquo.python.Python
import org.json.JSONObject
import java.io.File
import kotlin.concurrent.thread

/** Objek `OCT` di JavaScript. Semua metode sinkron & mengembalikan string. */
class Jembatan(private val a: MainActivity) {

    @JavascriptInterface
    fun siap(): String = a.siap

    /** Isi teks satu file tampilan di assets/web (mis. lanjut.js yang dimuat saat pertama dipakai). Hanya nama file
     *  sederhana di folder web; selain itu kosong. */
    @JavascriptInterface
    fun aset(nama: String): String = try {
        if (!Regex("[\\w.-]+\\.js").matches(nama)) "" else a.assets.open("web/$nama").bufferedReader().use { it.readText() }
    } catch (e: Exception) {
        ""
    }

    /** Panggil fungsi di app_api.py: nama + argumen JSON (array) -> JSON {ok, hasil|galat}. */
    @JavascriptInterface
    fun panggil(nama: String, argsJson: String): String = try {
        if (a.siap != "ok") JSONObject().put("ok", false).put("galat", "Python belum siap").toString()
        else Python.getInstance().getModule("app_api").callAttr("panggil", nama, argsJson).toString().also { r ->
            if (nama == "mulai" && r.startsWith("{\"ok\": true")) {     // proses panjang dimulai: jaga di latar belakang
                mintaIzinNotif()
                Layanan.mulai(a)
            }
        }
    } catch (e: Throwable) {
        JSONObject().put("ok", false).put("galat", e.toString()).toString()
    }

    @JavascriptInterface
    fun versi(): String = try {
        a.packageManager.getPackageInfo(a.packageName, 0).versionName ?: ""
    } catch (_: Exception) { "" }

    @JavascriptInterface
    fun root(): String = a.folderRoot()

    @JavascriptInterface
    fun gantiRoot(p: String): String {
        val f = File(p.trim())
        if (!f.isAbsolute) return "Folder harus berupa path lengkap, mis. /storage/emulated/0/NgertiGame"
        if (!f.exists() && !f.mkdirs()) return "Folder tidak bisa dibuat: $p"
        a.simpanRoot(f.absolutePath)
        a.siapkanPython()
        return ""
    }

    @JavascriptInterface
    fun izinAda(): Boolean =
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) Environment.isExternalStorageManager()
        else a.checkSelfPermission(Manifest.permission.WRITE_EXTERNAL_STORAGE) == PackageManager.PERMISSION_GRANTED

    @JavascriptInterface
    fun mintaIzin() {
        a.runOnUiThread {
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
                try {
                    a.startActivity(Intent(Settings.ACTION_MANAGE_APP_ALL_FILES_ACCESS_PERMISSION,
                        Uri.parse("package:" + a.packageName)))
                } catch (_: ActivityNotFoundException) {
                    a.startActivity(Intent(Settings.ACTION_MANAGE_ALL_FILES_ACCESS_PERMISSION))
                }
            } else {
                a.requestPermissions(arrayOf(Manifest.permission.READ_EXTERNAL_STORAGE,
                    Manifest.permission.WRITE_EXTERNAL_STORAGE), 7)
            }
        }
    }

    /** Buka pemilih berkas (APK/ZIP). Hasil: window.onBerkas(path_salinan | "", pesan). */
    @JavascriptInterface
    fun pilihBerkas() {
        a.runOnUiThread {
            try {
                a.pilihBerkas.launch(arrayOf("*/*"))
            } catch (e: Exception) {
                kirimBerkas("", "Pemilih berkas tidak tersedia: $e")
            }
        }
    }

    fun berkasDipilih(uri: Uri?) {
        if (uri == null) { kirimBerkas("", ""); return }
        thread(name = "salin-berkas") {
            try {
                var nama = "berkas"
                a.contentResolver.query(uri, arrayOf(OpenableColumns.DISPLAY_NAME), null, null, null)?.use { c ->
                    if (c.moveToFirst()) nama = c.getString(0) ?: nama
                }
                nama = nama.replace(Regex("[/\\\\:*?\"<>|]"), "_")
                val tujuanDir = File(a.folderRoot(), "_impor")
                tujuanDir.mkdirs()
                val tujuan = File(tujuanDir, nama)
                a.contentResolver.openInputStream(uri)!!.use { i -> tujuan.outputStream().use { o -> i.copyTo(o, 1 shl 20) } }
                kirimBerkas(tujuan.absolutePath, "")
            } catch (e: Throwable) {
                kirimBerkas("", "Gagal menyalin berkas: $e")
            }
        }
    }

    private fun kirimBerkas(path: String, pesan: String) {
        a.jalankanJs("window.onBerkas && window.onBerkas(${JSONObject.quote(path)}, ${JSONObject.quote(pesan)})")
    }

    /** Pasang APK hasil terjemahan. */
    @JavascriptInterface
    fun pasang(path: String): String {
        val f = File(path)
        if (!f.exists()) return "Berkas tidak ada: $path"
        if (!a.packageManager.canRequestPackageInstalls()) {
            a.runOnUiThread {
                a.startActivity(Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES,
                    Uri.parse("package:" + a.packageName)))
            }
            return "Izinkan dulu \"Instal aplikasi tak dikenal\" untuk NgertiGame, lalu tekan Pasang lagi."
        }
        return try {
            val uri = FileProvider.getUriForFile(a, a.packageName + ".berkas", f)
            val i = Intent(Intent.ACTION_VIEW).setDataAndType(uri, "application/vnd.android.package-archive")
                .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION or Intent.FLAG_ACTIVITY_NEW_TASK)
            a.startActivity(i)
            ""
        } catch (e: Exception) {
            "Tidak bisa membuka pemasang: $e"
        }
    }

    /** Bagikan berkas (mis. APK/ZIP hasil) ke aplikasi lain. */
    @JavascriptInterface
    fun bagikan(path: String): String = try {
        val f = File(path)
        val uri = FileProvider.getUriForFile(a, a.packageName + ".berkas", f)
        val tipe = if (f.name.endsWith(".apk", true)) "application/vnd.android.package-archive" else "*/*"
        val i = Intent(Intent.ACTION_SEND).setType(tipe).putExtra(Intent.EXTRA_STREAM, uri)
            .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
        a.startActivity(Intent.createChooser(i, "Bagikan ${f.name}"))
        ""
    } catch (e: Exception) {
        "Tidak bisa membagikan: $e"
    }

    /** Uji main game HTML5 dari folder game (data dari app_api.uji_main_siap). */
    @JavascriptInterface
    fun ujiMain(json: String): String = try {
        val d = JSONObject(json)
        val i = android.content.Intent(a, UjiMain::class.java)
        for (k in listOf("root", "timpa", "lapis", "engine", "orientasi", "asal")) i.putExtra(k, d.optString(k))
        a.startActivity(i)
        ""
    } catch (e: Exception) {
        "Tidak bisa membuka uji main: $e"
    }

    /** Pasang alarm "kuota pulih" sesuai catatan Python. -> jam (HH:MM) atau "". */
    @JavascriptInterface
    fun jadwalLanjut(): String = PenerimaLanjut.jadwalkan(a)

    /** Info HP untuk laporan (Kirim log). */
    @JavascriptInterface
    fun infoHp(): String = JSONObject()
        .put("merek", Build.MANUFACTURER).put("model", Build.MODEL).put("android", Build.VERSION.RELEASE)
        .put("sdk", Build.VERSION.SDK_INT).put("abi", Build.SUPPORTED_ABIS.joinToString(","))
        .put("versi_aplikasi", try { a.packageManager.getPackageInfo(a.packageName, 0).versionName } catch (_: Exception) { "?" })
        .toString()

    @JavascriptInterface
    fun bukaTautan(url: String) {
        if (!url.startsWith("https://")) return
        a.runOnUiThread {
            try { a.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(url))) } catch (_: Exception) { }
        }
    }

    /** Plugin pemutar luar (JoiPlay, Kirikiroid2, EasyRPG): sudah terpasang di HP? */
    @JavascriptInterface
    fun aplikasiAda(paket: String): Boolean = try {
        a.packageManager.getLaunchIntentForPackage(paket) != null
    } catch (_: Exception) { false }

    /** Buka aplikasi pemutar luar. -> "" bila berhasil, selain itu pesan galat. */
    @JavascriptInterface
    fun bukaAplikasi(paket: String): String {
        if (!Regex("^[A-Za-z0-9_]+(\\.[A-Za-z0-9_]+)+$").matches(paket)) return "Nama paket tidak valid."
        val i = try { a.packageManager.getLaunchIntentForPackage(paket) } catch (_: Exception) { null }
            ?: return "Aplikasi belum terpasang."
        i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        a.runOnUiThread { try { a.startActivity(i) } catch (_: ActivityNotFoundException) { } }
        return ""
    }

    @JavascriptInterface
    fun pesan(teks: String) {
        a.runOnUiThread { Toast.makeText(a, teks, Toast.LENGTH_SHORT).show() }
    }

    /** Catatan crash yang belum dilihat (JSON {baru, ringkas, daftar}) dan folder catatannya (untuk Kirim log). */
    @JavascriptInterface
    fun crashBaru(): String = CatatanCrash.baru(a)

    @JavascriptInterface
    fun crashDilihat() = CatatanCrash.dilihat(a)

    @JavascriptInterface
    fun crashDaftar(): String = CatatanCrash.daftar(a)

    @JavascriptInterface
    fun crashHapus(nama: String): Int = CatatanCrash.hapus(a, nama)

    @JavascriptInterface
    fun dirCrash(): String = CatatanCrash.dir(a).absolutePath

    @JavascriptInterface
    fun versiAndroid(): Int = Build.VERSION.SDK_INT

    /** Pengaturan Tampilan dari halaman: mode gelap/terang (warna bilah status) dan ukuran huruf (persen). */
    @JavascriptInterface
    fun tampilan(gelap: Boolean, huruf: Int) {
        a.runOnUiThread { a.aturTampilan(gelap, huruf.coerceIn(70, 160)) }
    }

    /** Android 13+: izin notifikasi diminta sekali, saat proses pertama dimulai. */
    private fun mintaIzinNotif() {
        if (Build.VERSION.SDK_INT < 33) return
        if (a.checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) == PackageManager.PERMISSION_GRANTED) return
        val pref = a.getSharedPreferences("oct", android.content.Context.MODE_PRIVATE)
        if (pref.getBoolean("tanya_notif", false)) return
        pref.edit().putBoolean("tanya_notif", true).apply()
        a.runOnUiThread { a.requestPermissions(arrayOf(Manifest.permission.POST_NOTIFICATIONS), 8) }
    }

    @JavascriptInterface
    fun notifAktif(): Boolean = Build.VERSION.SDK_INT < 33 ||
        a.checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) == PackageManager.PERMISSION_GRANTED

    /** Buka pengaturan notifikasi aplikasi (bila izin pernah ditolak). */
    @JavascriptInterface
    fun aturNotif() {
        a.runOnUiThread {
            try {
                a.startActivity(Intent(Settings.ACTION_APP_NOTIFICATION_SETTINGS)
                    .putExtra(Settings.EXTRA_APP_PACKAGE, a.packageName))
            } catch (_: Exception) { }
        }
    }

    /** Salin teks (mis. alamat folder) ke papan klip. */
    @JavascriptInterface
    fun salin(teks: String) {
        a.runOnUiThread {
            val cm = a.getSystemService(android.content.Context.CLIPBOARD_SERVICE) as android.content.ClipboardManager
            cm.setPrimaryClip(android.content.ClipData.newPlainText("NgertiGame", teks))
        }
    }

    /** Getar halus: "tik" (pindah tab, tarik), "ok" (proses selesai), "gagal" (proses gagal). Mengikuti setelan getar HP. */
    @JavascriptInterface
    fun getar(jenis: String) {
        a.runOnUiThread {
            val k = when (jenis) {
                "ok" -> if (Build.VERSION.SDK_INT >= 30) HapticFeedbackConstants.CONFIRM else HapticFeedbackConstants.LONG_PRESS
                "gagal" -> if (Build.VERSION.SDK_INT >= 30) HapticFeedbackConstants.REJECT else HapticFeedbackConstants.LONG_PRESS
                else -> HapticFeedbackConstants.CLOCK_TICK
            }
            try { a.web.performHapticFeedback(k) } catch (_: Exception) { }
        }
    }

    /** Halaman memberi tahu apakah tombol kembali masih punya sesuatu untuk ditutup. */
    @JavascriptInterface
    fun aturKembali(bisa: Boolean) {
        a.runOnUiThread { a.aturKembali(bisa) }
    }

    /** true bila animasi dimatikan di Opsi pengembang / Aksesibilitas ("Hapus animasi"). */
    @JavascriptInterface
    fun kurangiAnimasi(): Boolean = try {
        Settings.Global.getFloat(a.contentResolver, Settings.Global.ANIMATOR_DURATION_SCALE, 1f) == 0f
    } catch (_: Exception) { false }

    // ---------------------------------------------------------------- pembaruan aplikasi
    /** ABI yang didukung HP, urut dari yang paling diutamakan (mis. "arm64-v8a,armeabi-v7a"). */
    @JavascriptInterface
    fun abi(): String = Build.SUPPORTED_ABIS.joinToString(",")

    /** Unduh APK versi baru lewat DownloadManager (ada kemajuan di notifikasi, tetap jalan bila aplikasi ditutup).
     *  Hanya dari GitHub. -> "" bila mulai, atau pesan galat. */
    @JavascriptInterface
    fun unduhUpdate(url: String, nama: String): String {
        if (!url.startsWith("https://github.com/") && !url.startsWith("https://objects.githubusercontent.com/"))
            return "Alamat unduhan tidak dikenal."
        val aman = nama.replace(Regex("[^A-Za-z0-9._-]"), "_").ifEmpty { "NgertiGame.apk" }
        return try {
            val dm = a.getSystemService(Context.DOWNLOAD_SERVICE) as DownloadManager
            val pref = a.getSharedPreferences("oct", Context.MODE_PRIVATE)
            val lama = pref.getLong("unduh_update", -1L)
            if (lama >= 0) try { dm.remove(lama) } catch (_: Exception) { }
            val dir = a.getExternalFilesDir(Environment.DIRECTORY_DOWNLOADS)
            dir?.listFiles()?.filter { it.name.endsWith(".apk") }?.forEach { it.delete() }   // unduhan lama
            val req = DownloadManager.Request(Uri.parse(url))
                .setTitle("NgertiGame: $aman")
                .setDescription("Mengunduh versi baru")
                .setMimeType("application/vnd.android.package-archive")
                .setNotificationVisibility(DownloadManager.Request.VISIBILITY_VISIBLE_NOTIFY_COMPLETED)
                .setDestinationInExternalFilesDir(a, Environment.DIRECTORY_DOWNLOADS, aman)
            val id = dm.enqueue(req)
            pref.edit().putLong("unduh_update", id).apply()
            ""
        } catch (e: Exception) {
            "Gagal memulai unduhan: $e"
        }
    }

    /** Kemajuan unduhan pembaruan: {"status": tidak|jalan|selesai|gagal, "persen", "unduh", "total", "path", "alasan"}. */
    @JavascriptInterface
    fun statusUpdate(): String {
        val o = JSONObject().put("status", "tidak")
        try {
            val id = a.getSharedPreferences("oct", Context.MODE_PRIVATE).getLong("unduh_update", -1L)
            if (id < 0) return o.toString()
            val dm = a.getSystemService(Context.DOWNLOAD_SERVICE) as DownloadManager
            dm.query(DownloadManager.Query().setFilterById(id))?.use { c ->
                if (!c.moveToFirst()) return o.toString()
                val st = c.getInt(c.getColumnIndexOrThrow(DownloadManager.COLUMN_STATUS))
                val unduh = c.getLong(c.getColumnIndexOrThrow(DownloadManager.COLUMN_BYTES_DOWNLOADED_SO_FAR))
                val total = c.getLong(c.getColumnIndexOrThrow(DownloadManager.COLUMN_TOTAL_SIZE_BYTES))
                o.put("unduh", unduh).put("total", total).put("persen", if (total > 0) (unduh * 100 / total).toInt() else -1)
                when (st) {
                    DownloadManager.STATUS_SUCCESSFUL -> {
                        val uri = c.getString(c.getColumnIndexOrThrow(DownloadManager.COLUMN_LOCAL_URI)) ?: ""
                        o.put("status", "selesai").put("path", Uri.parse(uri).path ?: "")
                    }
                    DownloadManager.STATUS_FAILED -> o.put("status", "gagal")
                        .put("alasan", c.getInt(c.getColumnIndexOrThrow(DownloadManager.COLUMN_REASON)))
                    else -> o.put("status", "jalan")
                }
            }
        } catch (e: Exception) {
            o.put("status", "gagal").put("alasan", e.toString())
        }
        return o.toString()
    }

    @JavascriptInterface
    fun batalUpdate() {
        try {
            val pref = a.getSharedPreferences("oct", Context.MODE_PRIVATE)
            val id = pref.getLong("unduh_update", -1L)
            if (id >= 0) (a.getSystemService(Context.DOWNLOAD_SERVICE) as DownloadManager).remove(id)
            pref.edit().remove("unduh_update").apply()
        } catch (_: Exception) { }
    }

    /** Hapus APK pembaruan yang sudah selesai/gagal diunduh (tidak mengganggu unduhan yang masih berjalan).
     *  -> jumlah byte yang dilegakan. */
    @JavascriptInterface
    fun bersihkanUpdate(): Long {
        return try {
            if (JSONObject(statusUpdate()).optString("status") == "jalan") return 0L
            val dir = a.getExternalFilesDir(Environment.DIRECTORY_DOWNLOADS)
            val apk = dir?.listFiles()?.filter { it.name.endsWith(".apk") } ?: emptyList()
            val b = apk.sumOf { it.length() }
            batalUpdate()
            apk.forEach { it.delete() }
            b
        } catch (_: Exception) { 0L }
    }

    /** Layar tetap menyala selama proses panjang berjalan. */
    @JavascriptInterface
    fun layarNyala(nyala: Boolean) {
        a.runOnUiThread {
            if (nyala) a.window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
            else a.window.clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        }
    }
}
