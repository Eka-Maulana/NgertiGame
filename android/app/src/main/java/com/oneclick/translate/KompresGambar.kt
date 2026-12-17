package com.oneclick.translate

import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.os.Build
import java.io.File
import java.io.FileOutputStream

/** Konversi gambar dengan pengode bawaan Android (dipanggil dari Python bila Pillow tidak membawa libwebp). */
object KompresGambar {
    /** PNG/JPEG -> WebP lossy (alfa dipertahankan). true bila berhasil ditulis. */
    @JvmStatic
    fun webp(masuk: String, keluar: String, mutu: Int): Boolean {
        val bmp = BitmapFactory.decodeFile(masuk, BitmapFactory.Options().apply {
            inPreferredConfig = Bitmap.Config.ARGB_8888
            inPremultiplied = false
        }) ?: return false
        return try {
            @Suppress("DEPRECATION")
            val format = if (Build.VERSION.SDK_INT >= 30) Bitmap.CompressFormat.WEBP_LOSSY else Bitmap.CompressFormat.WEBP
            FileOutputStream(File(keluar)).use { bmp.compress(format, mutu.coerceIn(0, 100), it) }
        } catch (_: Throwable) {
            File(keluar).delete()
            false
        } finally {
            bmp.recycle()
        }
    }
}
