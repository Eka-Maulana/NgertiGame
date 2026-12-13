package com.oneclick.translate

import android.Manifest
import android.app.AlarmManager
import android.app.PendingIntent
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Build
import androidx.core.app.NotificationCompat
import androidx.core.app.NotificationManagerCompat
import com.chaquo.python.Python
import org.json.JSONObject

/**
 * Kuota AI habis sebelum terjemahan selesai: penerjemah.py mencatat waktu kuota pulih (±15.05 WIB).
 * Alarm ini membangunkan aplikasi pada waktu itu. Bila aplikasi terbuka, tampilan langsung melanjutkan sendiri;
 * bila tertutup, muncul notifikasi "Kuota pulih" dan terjemahan dilanjutkan saat aplikasi dibuka.
 */
class PenerimaLanjut : BroadcastReceiver() {
    override fun onReceive(c: Context, intent: Intent) {
        val info = baca() ?: return
        if (Aplikasi.terlihat) return            // tampilan yang melanjutkan (pengecekan tiap menit)
        if (Build.VERSION.SDK_INT >= 33 &&
            c.checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) return
        Layanan.buatSaluran(c)
        val buka = PendingIntent.getActivity(c, 3,
            Intent(c, MainActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP or Intent.FLAG_ACTIVITY_CLEAR_TOP),
            PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)
        val nama = info.optString("nama")
        val n = NotificationCompat.Builder(c, Layanan.SALURAN_SELESAI)
            .setSmallIcon(R.drawable.ic_notif).setContentTitle("Kuota AI sudah pulih")
            .setContentText("Ketuk untuk melanjutkan terjemahan $nama.")
            .setContentIntent(buka).setAutoCancel(true).setPriority(NotificationCompat.PRIORITY_DEFAULT).build()
        try { NotificationManagerCompat.from(c).notify(ID, n) } catch (_: SecurityException) { }
    }

    companion object {
        const val ID = 43

        private fun baca(): JSONObject? = try {
            val r = JSONObject(Python.getInstance().getModule("app_api").callAttr("panggil", "lanjut_kuota_info", "[]").toString())
            r.optJSONObject("hasil")
        } catch (_: Throwable) { null }

        /** Pasang (atau batalkan) alarm sesuai catatan lanjut_kuota.json. -> jam lanjut, atau "" bila tidak ada. */
        fun jadwalkan(c: Context): String {
            val am = c.getSystemService(Context.ALARM_SERVICE) as AlarmManager
            val pi = PendingIntent.getBroadcast(c, 0, Intent(c, PenerimaLanjut::class.java),
                PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)
            val info = baca()
            if (info == null) { am.cancel(pi); return "" }
            val kapan = info.optLong("waktu") * 1000L
            try { am.setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, kapan, pi) } catch (_: Exception) { }
            return info.optString("jam")
        }
    }
}
