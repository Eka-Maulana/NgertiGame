package com.oneclick.translate

import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.os.Build
import java.io.File
import java.io.FileOutputStream

/** Konversi gambar dengan pengode bawaan Android (dipanggil dari Python bila Pillow tidak membawa libwebp). */
object KompresGambar {
    /**
     * PNG/JPEG -> WebP lossy (alfa dipertahankan), lalu dibuka lagi dan dibandingkan.
     * @return rata-rata selisih kanal (0-255) dari tiap baris ke-8, warna dikali alfa (hanya yang terlihat dihitung);
     *         negatif bila gagal. Diukur di sini karena Pillow di aplikasi tidak bisa membuka WebP.
     */
    @JvmStatic
    fun webpSelisih(masuk: String, keluar: String, mutu: Int): Double {
        val opsi = BitmapFactory.Options().apply {
            inPreferredConfig = Bitmap.Config.ARGB_8888
            inPremultiplied = false
        }
        var asli: Bitmap? = null
        var hasil: Bitmap? = null
        return try {
            val a = BitmapFactory.decodeFile(masuk, opsi) ?: return -1.0
            asli = a
            @Suppress("DEPRECATION")
            val format = if (Build.VERSION.SDK_INT >= 30) Bitmap.CompressFormat.WEBP_LOSSY else Bitmap.CompressFormat.WEBP
            if (!FileOutputStream(File(keluar)).use { a.compress(format, mutu.coerceIn(0, 100), it) }) return -1.0
            val b = BitmapFactory.decodeFile(keluar, opsi) ?: return -1.0
            hasil = b
            if (a.width != b.width || a.height != b.height) return -1.0
            val w = a.width
            val pa = IntArray(w)
            val pb = IntArray(w)
            var jumlah = 0L
            var n = 0L
            var y = 0
            while (y < a.height) {
                a.getPixels(pa, 0, w, 0, y, w, 1)
                b.getPixels(pb, 0, w, 0, y, w, 1)
                for (x in 0 until w) {
                    val p = pa[x]
                    val q = pb[x]
                    val ap = p ushr 24
                    val aq = q ushr 24
                    jumlah += Math.abs(ap - aq)
                    jumlah += Math.abs((p shr 16 and 255) * ap - (q shr 16 and 255) * aq) / 255
                    jumlah += Math.abs((p shr 8 and 255) * ap - (q shr 8 and 255) * aq) / 255
                    jumlah += Math.abs((p and 255) * ap - (q and 255) * aq) / 255
                }
                n += w * 4L
                y += 8
            }
            if (n == 0L) -1.0 else jumlah.toDouble() / n
        } catch (_: Throwable) {
            File(keluar).delete()
            -1.0
        } finally {
            asli?.recycle()
            hasil?.recycle()
        }
    }
}
