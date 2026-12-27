package com.oneclick.translate

import android.app.Application
import com.chaquo.python.Python
import com.chaquo.python.android.AndroidPlatform

class Aplikasi : Application() {
    companion object {
        /** true selama layar aplikasi terlihat (notifikasi "selesai" hanya dikirim bila tidak). */
        @Volatile var terlihat = false
    }

    override fun onCreate() {
        super.onCreate()
        CatatanCrash.pasang(this)          // sebelum Python: jejak crash sesi lalu dipindahkan dulu
        if (!Python.isStarted()) Python.start(AndroidPlatform(this))
    }
}
