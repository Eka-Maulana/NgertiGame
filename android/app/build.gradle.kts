plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
    id("com.chaquo.python")
}

// penerjemah.py, penerjemah_bagian/ & editor.html ada di akar repo: disalin ke folder build saat dibangun (satu sumber).
val akarRepo = rootProject.projectDir.parentFile
val pyHasil = layout.buildDirectory.dir("generated/penerjemah/python")
val webHasil = layout.buildDirectory.dir("generated/penerjemah/assets")
val salinPenerjemah by tasks.registering(Copy::class) {
    from(akarRepo) { include("penerjemah.py", "penerjemah_bagian/*.py", "core/**/*.py", "editor.html") }   // editor.html juga untuk "Edit dari PC"
    into(pyHasil)
}
val salinEditor by tasks.registering(Copy::class) {
    from(akarRepo) { include("editor.html") }
    into(webHasil.map { it.dir("web") })
}
// Pembungkus game HTML5 (modul :pembungkus) -> assets/pembungkus.apk, dipakai fitur "APK dari game PC".
val pembungkusHasil = layout.buildDirectory.dir("generated/pembungkus/assets")
val salinPembungkus by tasks.registering(Copy::class) {
    dependsOn(":pembungkus:assembleRelease")
    from(rootProject.file("pembungkus/build/outputs/apk/release")) {
        include("*.apk")
        rename { "pembungkus.apk" }
    }
    into(pembungkusHasil)
}

val versiNama = (System.getenv("VERSI_APLIKASI") ?: "1.0.0").removePrefix("v")
val versiKode = (System.getenv("GITHUB_RUN_NUMBER") ?: "1").toInt()

android {
    namespace = "com.oneclick.translate"
    compileSdk = 35

    defaultConfig {
        applicationId = "com.oneclick.translate"
        minSdk = 26
        targetSdk = 35
        versionCode = versiKode
        versionName = versiNama
    }

    // Satu APK per jenis prosesor: masing-masing hanya membawa Python & ffmpeg untuk prosesornya sendiri,
    // jadi unduhan kira-kira separuh APK gabungan. Pemeriksa pembaruan di aplikasi memilih yang cocok.
    flavorDimensions += "abi"
    productFlavors {
        create("arm64") {
            dimension = "abi"
            ndk { abiFilters += "arm64-v8a" }         // hampir semua HP sejak ~2017
        }
        create("arm32") {
            dimension = "abi"
            ndk { abiFilters += "armeabi-v7a" }       // HP lama / Android 32-bit
        }
    }

    // Kunci tanda tangan rilis TIDAK disimpan di repo: CI mengambilnya dari GitHub Secrets
    // (KUNCI_BASE64 = isi .p12 dalam base64, KUNCI_PASS = kata sandinya), lalu mengisi KUNCI_FILE.
    // Tanpa KUNCI_FILE (bangun di komputer sendiri) APK ditandatangani kunci debug bawaan Android.
    val kunciFile = System.getenv("KUNCI_FILE")?.takeIf { it.isNotBlank() && file(it).exists() }
    signingConfigs {
        if (kunciFile != null) {
            create("rilis") {
                storeFile = file(kunciFile)
                storePassword = System.getenv("KUNCI_PASS")
                keyAlias = System.getenv("KUNCI_ALIAS")?.takeIf { it.isNotBlank() } ?: "oneclick"
                keyPassword = System.getenv("KUNCI_PASS")
                storeType = "pkcs12"
            }
        }
    }
    buildTypes {
        val tanda = signingConfigs.findByName("rilis") ?: signingConfigs.getByName("debug")
        getByName("debug") { signingConfig = tanda }
        getByName("release") {
            // R8: buang kode Java/Kotlin yang tidak terpakai (terutama BouncyCastle) -> APK lebih kecil
            isMinifyEnabled = true
            isShrinkResources = true
            proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"), "proguard-rules.pro")
            signingConfig = tanda
        }
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions { jvmTarget = "17" }

    sourceSets["main"].assets.srcDir(webHasil)
    sourceSets["main"].assets.srcDir(pembungkusHasil)

    packaging {
        // ffmpeg/pngkecil adalah program (bukan pustaka): harus diekstrak ke nativeLibraryDir agar bisa dijalankan.
        jniLibs { useLegacyPackaging = true }
        resources {
            excludes += setOf("META-INF/versions/**", "META-INF/DEPENDENCIES", "META-INF/LICENSE*",
                              "META-INF/NOTICE*", "META-INF/*.kotlin_module")
        }
    }
}

chaquopy {
    defaultConfig {
        version = "3.11"
        System.getenv("PYTHON_BUILD")?.let { buildPython(it) }
        pip {
            install("requests")
            install("pillow")
            install("attrs")
            install("fsspec")
        }
        extractPackages("UnityPy", "certifi")
    }
    sourceSets {
        getByName("main") {
            srcDir("src/main/python")
            srcDir(pyHasil)
        }
    }
}

tasks.named("preBuild") { dependsOn(salinPenerjemah, salinEditor, salinPembungkus) }
afterEvaluate {
    tasks.matching { it.name.startsWith("merge") && it.name.contains("Python") }.configureEach {
        dependsOn(salinPenerjemah)
    }
}

dependencies {
    implementation("androidx.activity:activity-ktx:1.9.3")
    implementation("androidx.core:core-ktx:1.13.1")
    implementation("androidx.core:core-splashscreen:1.0.1")
    implementation("androidx.webkit:webkit:1.12.1")
    // kompres video H.264 perangkat keras (MediaCodec/MediaMuxer), dipanggil dari Python
    implementation("androidx.media3:media3-transformer:1.5.1")
    implementation("androidx.media3:media3-effect:1.5.1")
    implementation("androidx.media3:media3-common:1.5.1")
    implementation("com.android.tools.build:apksig:8.7.3")
    implementation("org.bouncycastle:bcpkix-jdk18on:1.79")
    implementation("org.bouncycastle:bcprov-jdk18on:1.79")
}
