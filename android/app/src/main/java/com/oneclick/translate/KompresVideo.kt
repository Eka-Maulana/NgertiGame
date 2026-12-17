package com.oneclick.translate

import android.net.Uri
import android.os.Handler
import android.os.HandlerThread
import androidx.media3.common.MediaItem
import androidx.media3.common.MimeTypes
import androidx.media3.common.util.UnstableApi
import androidx.media3.effect.Presentation
import androidx.media3.transformer.Composition
import androidx.media3.transformer.DefaultEncoderFactory
import androidx.media3.transformer.EditedMediaItem
import androidx.media3.transformer.Effects
import androidx.media3.transformer.ExportException
import androidx.media3.transformer.ExportResult
import androidx.media3.transformer.Transformer
import androidx.media3.transformer.VideoEncoderSettings
import com.chaquo.python.Python
import com.chaquo.python.android.AndroidPlatform
import java.io.File
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit

/**
 * Kompres video dengan enkoder H.264 perangkat keras (MediaCodec + MediaMuxer, lewat Media3 Transformer).
 * Jauh lebih dingin & cepat daripada x264 di CPU. Dipanggil dari Python (penerjemah.py, Chaquopy) di thread
 * pekerja; fungsi ini menunggu sampai selesai.
 */
@UnstableApi
object KompresVideo {
    /**
     * @param bitrate bit/detik video target (audio disalin apa adanya)
     * @param maxTinggi tinggi maksimum; 0 = resolusi asli
     * @return "" bila berhasil, selain itu pesan galat (Python lalu memakai ffmpeg)
     */
    @JvmStatic
    fun kompres(masuk: String, keluar: String, bitrate: Int, maxTinggi: Int, batasDetik: Long): String {
        val ctx = (Python.getPlatform() as AndroidPlatform).application
        val utas = HandlerThread("ngerti-video").apply { start() }
        val h = Handler(utas.looper)
        val selesai = CountDownLatch(1)
        var galat = ""
        var trans: Transformer? = null
        h.post {
            try {
                val enk = DefaultEncoderFactory.Builder(ctx)
                    .setRequestedVideoEncoderSettings(VideoEncoderSettings.Builder().setBitrate(bitrate).build())
                    .setEnableFallback(true)
                    .build()
                val t = Transformer.Builder(ctx)
                    .setLooper(utas.looper)
                    .setVideoMimeType(MimeTypes.VIDEO_H264)
                    .setEncoderFactory(enk)
                    .addListener(object : Transformer.Listener {
                        override fun onCompleted(composition: Composition, exportResult: ExportResult) {
                            selesai.countDown()
                        }

                        override fun onError(composition: Composition, exportResult: ExportResult,
                                             exportException: ExportException) {
                            galat = "${exportException.errorCodeName}: ${exportException.message ?: ""}"
                            selesai.countDown()
                        }
                    })
                    .build()
                trans = t
                val efek = if (maxTinggi > 0) Effects(listOf(), listOf(Presentation.createForHeight(maxTinggi)))
                           else Effects.EMPTY
                val item = EditedMediaItem.Builder(MediaItem.fromUri(Uri.fromFile(File(masuk))))
                    .setEffects(efek)
                    .build()
                t.start(item, keluar)
            } catch (e: Throwable) {
                galat = e.toString()
                selesai.countDown()
            }
        }
        val tepat = selesai.await(if (batasDetik > 0) batasDetik else 1800, TimeUnit.SECONDS)
        if (!tepat) {
            galat = "waktu habis"
            val batal = CountDownLatch(1)
            h.post { try { trans?.cancel() } catch (_: Throwable) {} ; batal.countDown() }
            batal.await(10, TimeUnit.SECONDS)
        }
        utas.quitSafely()
        if (galat.isNotEmpty()) File(keluar).delete()
        return galat
    }

    /** Ada enkoder H.264 perangkat keras di HP ini? */
    @JvmStatic
    fun tersedia(): Boolean = try {
        android.media.MediaCodecList(android.media.MediaCodecList.REGULAR_CODECS).codecInfos.any { info ->
            info.isEncoder && info.supportedTypes.any { it.equals(MimeTypes.VIDEO_H264, true) } && kerasKah(info)
        }
    } catch (_: Throwable) { false }

    private fun kerasKah(info: android.media.MediaCodecInfo): Boolean {
        if (android.os.Build.VERSION.SDK_INT >= 29) return info.isHardwareAccelerated
        val n = info.name.lowercase()
        return !n.startsWith("omx.google.") && !n.startsWith("c2.android.")   // enkoder perangkat lunak bawaan
    }
}
