// Pembungkus game HTML5 (RPG Maker MV/MZ, TyranoScript) menjadi aplikasi Android.
// Dibangun di CI lalu dibawa aplikasi utama sebagai assets/pembungkus.apk; di HP, penerjemah.py mengganti
// nama paket + nama aplikasi di manifest, memasang ikon, memasukkan file game ke assets/www/, lalu menandatangani.
plugins {
    id("com.android.application")
}

android {
    namespace = "com.oneclick.pembungkus"
    compileSdk = 35

    defaultConfig {
        applicationId = "com.oneclick.gamepembungkus"   // diganti per game saat dibuat di HP
        minSdk = 21
        targetSdk = 35
        versionCode = 1
        versionName = "1.0"
    }
    buildTypes {
        getByName("release") { isMinifyEnabled = false }   // ditandatangani ulang di HP
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    lint {
        checkReleaseBuilds = false
        abortOnError = false
    }
}
