package com.oneclick.translate

import android.Manifest
import android.annotation.SuppressLint
import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.content.pm.ServiceInfo
import android.net.wifi.WifiManager
import android.os.Build
import android.os.IBinder
import android.os.PowerManager
import androidx.core.app.NotificationCompat
import androidx.core.app.NotificationManagerCompat
import androidx.core.app.ServiceCompat
import com.chaquo.python.Python
import org.json.JSONObject
import kotlin.concurrent.thread

/**
 * Menjaga proses panjang (terjemahan, kompres, buat APK) tetap berjalan saat layar mati atau aplikasi
 * diminimalkan, dan menampilkan kemajuannya (persen) di notifikasi. Pekerjaannya sendiri tetap berjalan
 * di thread Python (app_api); layanan ini hanya membaca ringkasannya tiap detik.
 */
class Layanan : Service() {
    @Volatile private var jalan = false
    @Volatile private var idAkhir = 0       // startId permintaan mulai terakhir (lihat selesai)
    private var kunciCpu: PowerManager.WakeLock? = null
    private var kunciWifi: WifiManager.WifiLock? = null

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        if (intent?.action == AKSI_HENTI) {
            try { Python.getInstance().getModule("app_api").callAttr("batal") } catch (_: Throwable) { }
            return START_NOT_STICKY
        }
        buatSaluran(this)
        val awal = bangun("Menyiapkan…", "Proses dimulai", -1, false)
        try {
            ServiceCompat.startForeground(this, ID_PROSES, awal,
                if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) ServiceInfo.FOREGROUND_SERVICE_TYPE_DATA_SYNC else 0)
        } catch (e: Exception) {          // mis. Android menolak layanan latar: proses tetap jalan selama aplikasi terbuka
            stopSelf()
            return START_NOT_STICKY
        }
        synchronized(this) {
            idAkhir = startId
            if (!jalan) {
                jalan = true
                kunci()
                thread(name = "pantau-proses") { pantau() }
            }
        }
        return START_NOT_STICKY
    }

    private fun kunci() {
        try {
            val pm = getSystemService(Context.POWER_SERVICE) as PowerManager
            kunciCpu = pm.newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "oct:proses").apply {
                setReferenceCounted(false); acquire(6 * 60 * 60 * 1000L)
            }
            val wm = applicationContext.getSystemService(Context.WIFI_SERVICE) as WifiManager
            @Suppress("DEPRECATION")
            kunciWifi = wm.createWifiLock(WifiManager.WIFI_MODE_FULL_HIGH_PERF, "oct:proses").apply {
                setReferenceCounted(false); acquire()
            }
        } catch (_: Throwable) { }
    }

    /** Kunci CPU dibatasi 6 jam; proses yang lebih lama memperpanjangnya (dulu CPU bisa tertidur dan proses macet saat layar mati). */
    private fun perpanjang() {
        try { if (jalan) kunciCpu?.acquire(6 * 60 * 60 * 1000L) } catch (_: Throwable) { }
    }

    /** Android 15+: layanan jenis ini dibatasi 6 jam sehari. Tanpa ini sistem menutup paksa aplikasi (crash). Prosesnya sendiri
     *  tetap jalan selama aplikasi terbuka, dan bisa dilanjutkan bila sistem menghentikannya. */
    override fun onTimeout(startId: Int, fgsType: Int) {
        jalan = false
        lepas()
        ServiceCompat.stopForeground(this, ServiceCompat.STOP_FOREGROUND_REMOVE)
        stopSelf()
    }

    private fun lepas() {
        try { kunciCpu?.let { if (it.isHeld) it.release() } } catch (_: Throwable) { }
        try { kunciWifi?.let { if (it.isHeld) it.release() } } catch (_: Throwable) { }
    }

    @SuppressLint("MissingPermission")          // izin diperiksa lewat izinNotif()
    private fun pantau() {
        val nm = NotificationManagerCompat.from(this)
        var terakhir = ""
        var kunciUtama = ""
        var waktuNotif = 0L
        var waktuKunci = System.currentTimeMillis()
        while (jalan) {
            val id = idAkhir                 // dibaca SEBELUM bertanya ke Python: mulai yang datang sesudahnya membatalkan 'selesai'
            if (System.currentTimeMillis() - waktuKunci > 60 * 60 * 1000L) { waktuKunci = System.currentTimeMillis(); perpanjang() }
            val r = try {
                // lewat panggil(): JSON asli. Dulu repr dict Python dibaca sebagai JSON, sehingga None menjadi teks
                // "None" dan proses yang berhasil tampil di notifikasi sebagai "Ada masalah" (keterangan: None).
                JSONObject(Python.getInstance().getModule("app_api").callAttr("panggil", "ringkas_proses", "[]").toString())
                    .optJSONObject("hasil") ?: JSONObject().put("selesai", true)
            } catch (_: Throwable) { JSONObject().put("selesai", true) }
            if (r.optBoolean("selesai", true)) {
                if (selesai(r, id)) break
                continue                     // proses baru dimulai tepat saat yang lama selesai: tetap dijaga
            }
            val judul = r.optString("judul").ifEmpty { "Sedang bekerja" }
            val persen = if (r.isNull("persen")) -1 else r.optInt("persen", -1)
            val teks = when {
                r.optBoolean("tanya") -> "Menunggu jawabanmu. Ketuk untuk membuka."
                r.optBoolean("berhenti") -> "Menghentikan dengan aman…"
                else -> r.optString("teks").ifEmpty { "Berjalan…" }
            }
            val kunciTampil = "$judul|$persen|$teks"
            val utama = "$judul|$persen|${r.optBoolean("tanya")}|${r.optBoolean("berhenti")}"
            // hanya teks rincian yang berubah: perbarui notifikasi paling sering 3 detik sekali (hemat baterai)
            val boleh = utama != kunciUtama || System.currentTimeMillis() - waktuNotif >= 3000
            if (kunciTampil != terakhir && boleh && izinNotif()) {
                terakhir = kunciTampil
                kunciUtama = utama
                waktuNotif = System.currentTimeMillis()
                try { nm.notify(ID_PROSES, bangun(judul + (if (persen >= 0) " · $persen%" else ""), teks, persen,
                    !r.optBoolean("berhenti"))) } catch (_: SecurityException) { }
            }
            try { Thread.sleep(1000) } catch (_: InterruptedException) { break }
        }
    }

    @SuppressLint("MissingPermission")
    private fun selesai(r: JSONObject, id: Int): Boolean {
        synchronized(this) {
            if (idAkhir != id) return false
            jalan = false
            lepas()
            ServiceCompat.stopForeground(this, ServiceCompat.STOP_FOREGROUND_REMOVE)
        }
        try { PenerimaLanjut.jadwalkan(this) } catch (_: Throwable) { }
        if (!Aplikasi.terlihat && izinNotif()) {          // hanya bila pengguna tidak sedang melihat aplikasinya
            // Isi notifikasi dihitung app_api.pesan_akhir() (sama dengan hasil di aplikasi). Cadangan bila tidak ada:
            // catatan lanjut-kuota lama tidak dipakai di sini, supaya proses yang berhasil tidak tampak "kuota habis".
            val akhir = r.optJSONObject("akhir")
            val galat = if (r.isNull("galat")) "" else r.optString("galat").takeUnless { it == "None" || it == "null" }.orEmpty()
            val judul = r.optString("judul").ifEmpty { "Proses" }
            val (atas, bawah) = when {
                akhir != null && akhir.optString("atas").isNotEmpty() -> akhir.optString("atas") to akhir.optString("bawah")
                galat == "dibatalkan" -> "Dihentikan: $judul" to "Jalankan lagi untuk melanjutkan dari posisi terakhir."
                galat.isNotEmpty() -> "Ada masalah: $judul" to galat.lineSequence().firstOrNull { it.isNotBlank() }.orEmpty().take(220)
                else -> "Selesai ✓ $judul" to "Ketuk untuk melihat hasilnya."
            }
            val n = NotificationCompat.Builder(this, SALURAN_SELESAI)
                .setSmallIcon(R.drawable.ic_notif).setContentTitle(atas).setContentText(bawah)
                .setStyle(NotificationCompat.BigTextStyle().bigText(bawah))
                .setContentIntent(bukaAplikasi()).setAutoCancel(true)
                .setPriority(NotificationCompat.PRIORITY_DEFAULT).build()
            try { NotificationManagerCompat.from(this).notify(ID_SELESAI, n) } catch (_: SecurityException) { }
        }
        stopSelf(id)                         // tidak menghentikan layanan bila proses baru sudah dimulai (dulu ikut mati, lalu Android menutup prosesnya)
        return true
    }

    private fun bukaAplikasi(): PendingIntent = PendingIntent.getActivity(this, 0,
        Intent(this, MainActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP or Intent.FLAG_ACTIVITY_CLEAR_TOP),
        PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)

    private fun bangun(judul: String, teks: String, persen: Int, bisaHenti: Boolean): Notification {
        val b = NotificationCompat.Builder(this, SALURAN_PROSES)
            .setSmallIcon(R.drawable.ic_notif).setContentTitle(judul).setContentText(teks)
            .setOngoing(true).setOnlyAlertOnce(true).setSilent(true)
            .setContentIntent(bukaAplikasi())
            .setForegroundServiceBehavior(NotificationCompat.FOREGROUND_SERVICE_IMMEDIATE)
            .setProgress(100, if (persen >= 0) persen else 0, persen < 0)
        if (bisaHenti) {
            val henti = PendingIntent.getService(this, 1, Intent(this, Layanan::class.java).setAction(AKSI_HENTI),
                PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)
            b.addAction(R.drawable.ic_henti, "Hentikan", henti)
        }
        return b.build()
    }

    private fun izinNotif(): Boolean = Build.VERSION.SDK_INT < 33 ||
        checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) == PackageManager.PERMISSION_GRANTED

    override fun onDestroy() {
        jalan = false
        lepas()
        super.onDestroy()
    }

    companion object {
        const val SALURAN_PROSES = "proses"
        const val SALURAN_SELESAI = "selesai"
        const val ID_PROSES = 41
        const val ID_SELESAI = 42
        const val AKSI_HENTI = "com.oneclick.translate.HENTI"

        fun buatSaluran(c: Context) {
            if (Build.VERSION.SDK_INT < 26) return
            val nm = c.getSystemService(NotificationManager::class.java)
            nm.createNotificationChannel(NotificationChannel(SALURAN_PROSES, "Proses berjalan",
                NotificationManager.IMPORTANCE_LOW).apply { description = "Kemajuan terjemahan dan proses lain (persen)" })
            nm.createNotificationChannel(NotificationChannel(SALURAN_SELESAI, "Proses selesai",
                NotificationManager.IMPORTANCE_DEFAULT).apply { description = "Pemberitahuan saat proses selesai atau berhenti" })
        }

        fun mulai(c: Context) {
            try {
                NotificationManagerCompat.from(c).cancel(ID_SELESAI)
                androidx.core.content.ContextCompat.startForegroundService(c, Intent(c, Layanan::class.java))
            } catch (_: Exception) { }
        }
    }
}
