package com.oneclick.translate

import android.app.ActivityManager
import android.app.ApplicationExitInfo
import android.content.Context
import android.os.Build
import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.io.PrintWriter
import java.io.StringWriter
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

/**
 * Catatan crash otomatis. Bila aplikasi tertutup tiba-tiba, sebabnya dicatat di filesDir/crash/ dan saat aplikasi
 * dibuka lagi pengguna ditawari mengirim catatan (lewat Kirim log). Sumbernya:
 *  - galat Java/Kotlin yang tidak tertangkap (handler bawaan tetap dipanggil sesudahnya);
 *  - proses tampilan WebView yang mati (crash atau dihentikan sistem karena memori);
 *  - Android 11+: sebab proses berakhir yang dicatat sistem (crash native, macet/ANR, kehabisan memori), lengkap
 *    dengan jejak (tombstone/ANR trace) bila ada;
 *  - crash di modul native Python ditulis faulthandler ke crash/python_fault.log (dipasang di app_api.py).
 * Tidak ada data yang dikirim ke mana pun tanpa pengguna menekan Kirim.
 */
object CatatanCrash {
    private const val PREF = "catatan_crash"
    private const val MAKS_FILE = 12

    fun dir(c: Context): File = File(c.filesDir, "crash").apply { mkdirs() }

    private fun waktu(t: Long = System.currentTimeMillis()): String =
        SimpleDateFormat("yyyyMMdd_HHmmss", Locale.ROOT).format(Date(t))

    private fun info(c: Context): String = try {
        val v = c.packageManager.getPackageInfo(c.packageName, 0).versionName
        "NgertiGame $v · Android ${Build.VERSION.RELEASE} (API ${Build.VERSION.SDK_INT}) · ${Build.MANUFACTURER} ${Build.MODEL}\n"
    } catch (e: Exception) { "" }

    @Synchronized
    fun tulis(c: Context, jenis: String, ringkas: String, isi: String, t: Long = System.currentTimeMillis()) {
        try {
            val d = dir(c)
            File(d, "${jenis}_${waktu(t)}.txt").writeText(
                "jenis: $jenis\nwaktu: ${Date(t)}\nringkas: $ringkas\n${info(c)}\n$isi\n")
            d.listFiles { f -> f.name.endsWith(".txt") }?.sortedByDescending { it.lastModified() }
                ?.drop(MAKS_FILE)?.forEach { it.delete() }
            c.getSharedPreferences(PREF, Context.MODE_PRIVATE).edit()
                .putInt("baru", c.getSharedPreferences(PREF, Context.MODE_PRIVATE).getInt("baru", 0) + 1)
                .putString("ringkas", ringkas).apply()
        } catch (e: Throwable) { }
    }

    /** Dipasang di Aplikasi.onCreate: galat JVM yang tidak tertangkap dicatat dulu (tulis sinkron). */
    fun pasang(c: Context) {
        periksaPython(c)
        periksaKeluar(c)
        val lama = Thread.getDefaultUncaughtExceptionHandler()
        Thread.setDefaultUncaughtExceptionHandler { th, e ->
            try {
                val sw = StringWriter(); e.printStackTrace(PrintWriter(sw))
                val sebab = generateSequence(e) { it.cause }.last()
                val p = c.getSharedPreferences(PREF, Context.MODE_PRIVATE)
                File(dir(c), "aplikasi_${waktu()}.txt").writeText(
                    "jenis: aplikasi\nwaktu: ${Date()}\nringkas: ${sebab.javaClass.simpleName}: ${sebab.message ?: ""}\n" +
                        "thread: ${th.name}\n${info(c)}\n$sw\n")
                p.edit().putInt("baru", p.getInt("baru", 0) + 1)
                    .putString("ringkas", "${sebab.javaClass.simpleName}: ${(sebab.message ?: "").take(160)}").commit()
            } catch (x: Throwable) { }
            lama?.uncaughtException(th, e)
        }
    }

    /** Android 11+: sebab proses sebelumnya berakhir. Hanya yang baru (sesudah pemeriksaan terakhir) & bukan
     *  penutupan biasa (pengguna mengusap aplikasi, pembaruan, dsb.). */
    fun periksaKeluar(c: Context) {
        if (Build.VERSION.SDK_INT < 30) return
        try {
            val p = c.getSharedPreferences(PREF, Context.MODE_PRIVATE)
            val batas = p.getLong("keluar_t", 0L)
            val am = c.getSystemService(ActivityManager::class.java) ?: return
            var terbaru = batas
            for (x in am.getHistoricalProcessExitReasons(c.packageName, 0, 8)) {
                if (x.timestamp <= batas) continue
                terbaru = maxOf(terbaru, x.timestamp)
                if (batas == 0L) continue          // pemasangan pertama: riwayat lama tidak dilaporkan
                val jenis = when (x.reason) {
                    ApplicationExitInfo.REASON_CRASH -> "aplikasi"
                    ApplicationExitInfo.REASON_CRASH_NATIVE -> "native"
                    ApplicationExitInfo.REASON_ANR -> "macet"
                    ApplicationExitInfo.REASON_LOW_MEMORY -> "memori"
                    ApplicationExitInfo.REASON_EXCESSIVE_RESOURCE_USAGE -> "daya"
                    ApplicationExitInfo.REASON_INITIALIZATION_FAILURE -> "gagalmulai"
                    else -> null
                } ?: continue
                if (jenis == "aplikasi") continue  // sudah dicatat handler JVM dengan jejak lengkap
                // ditutup karena memori/daya saat hanya tersimpan di latar itu wajar di Android: tidak dilaporkan
                if ((jenis == "memori" || jenis == "daya") &&
                    x.importance > ActivityManager.RunningAppProcessInfo.IMPORTANCE_PERCEPTIBLE) continue
                val jejak = try {
                    x.traceInputStream?.use { it.readBytes().toString(Charsets.UTF_8).take(200_000) } ?: ""
                } catch (e: Exception) { "" }
                val ringkas = when (jenis) {
                    "native" -> "Crash di kode native (proses ${x.processName})"
                    "macet" -> "Aplikasi tidak merespons (ANR)"
                    "memori" -> "Ditutup sistem karena memori HP penuh"
                    "daya" -> "Ditutup sistem karena memakai daya/CPU berlebihan"
                    else -> "Gagal memulai"
                }
                tulis(c, jenis, ringkas, "proses: ${x.processName}\nstatus: ${x.status}\nimportance: ${x.importance}\n" +
                    "pss: ${x.pss} KB · rss: ${x.rss} KB\nketerangan: ${x.description ?: ""}\n\n$jejak", x.timestamp)
            }
            p.edit().putLong("keluar_t", if (batas == 0L) maxOf(terbaru, System.currentTimeMillis()) else terbaru).apply()
        } catch (e: Throwable) { }
    }

    /** Jejak crash Python (faulthandler) dari sesi sebelumnya: dipindah jadi catatan sendiri. Dipanggil sebelum
     *  Python dimulai, jadi file itu belum dibuka lagi. */
    fun periksaPython(c: Context) {
        try {
            val f = File(dir(c), "python_fault.log")
            if (!f.isFile || f.length() == 0L) return
            val isi = f.readText().takeLast(200_000)
            val t = f.lastModified().takeIf { it > 0 } ?: System.currentTimeMillis()   // dibaca sebelum dihapus
            f.delete()
            val baris = isi.lineSequence().firstOrNull { it.startsWith("Fatal Python error") || it.contains("Segmentation fault") }
            tulis(c, "python", baris?.trim()?.take(160) ?: "Crash di modul native Python", isi, t)
        } catch (e: Throwable) { }
    }

    /** Untuk tampilan: catatan baru yang belum dilihat -> {"baru": n, "ringkas": "...", "daftar": [...]}. */
    fun baru(c: Context): String {
        val p = c.getSharedPreferences(PREF, Context.MODE_PRIVATE)
        val n = p.getInt("baru", 0)
        val daftar = JSONArray()
        if (n > 0) dir(c).listFiles { f -> f.name.endsWith(".txt") }?.sortedByDescending { it.lastModified() }
            ?.take(n)?.forEach { f -> daftar.put(f.name.substringBefore('_')) }
        return JSONObject().put("baru", n).put("ringkas", p.getString("ringkas", "") ?: "").put("daftar", daftar).toString()
    }

    /** Riwayat untuk Pengaturan: [{nama, jenis, waktu (ms), ringkas}] terbaru dulu. */
    fun daftar(c: Context): String {
        val out = JSONArray()
        dir(c).listFiles { f -> f.name.endsWith(".txt") }?.sortedByDescending { it.lastModified() }?.forEach { f ->
            val ringkas = try {
                f.bufferedReader().use { r -> generateSequence { r.readLine() }.take(6).firstOrNull { it.startsWith("ringkas: ") } }
                    ?.removePrefix("ringkas: ") ?: ""
            } catch (e: Exception) { "" }
            out.put(JSONObject().put("nama", f.name).put("jenis", f.name.substringBefore('_'))
                .put("waktu", f.lastModified()).put("ringkas", ringkas.take(200)))
        }
        return out.toString()
    }

    /** Hapus satu catatan (nama file dari daftar) atau semuanya (nama kosong). -> jumlah yang dihapus. */
    fun hapus(c: Context, nama: String): Int {
        var n = 0
        dir(c).listFiles { f -> f.name.endsWith(".txt") && (nama.isEmpty() || f.name == nama) }?.forEach { if (it.delete()) n++ }
        if (nama.isEmpty()) dilihat(c)
        return n
    }

    fun dilihat(c: Context) {
        c.getSharedPreferences(PREF, Context.MODE_PRIVATE).edit().putInt("baru", 0).apply()
    }
}
