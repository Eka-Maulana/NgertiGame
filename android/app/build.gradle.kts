plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
    id("com.chaquo.python")
}

// penerjemah.py & editor.html ada di akar repo: disalin ke folder build saat dibangun (satu sumber).
val akarRepo = rootProject.projectDir.parentFile
val pyHasil = layout.buildDirectory.dir("generated/penerjemah/python")
val webHasil = layout.buildDirectory.dir("generated/penerjemah/assets")
val salinPenerjemah by tasks.registering(Copy::class) {
    from(akarRepo) { include("penerjemah.py") }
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
        ndk { abiFilters += listOf("arm64-v8a", "armeabi-v7a") }
    }

    signingConfigs {
        create("rilis") {
            // Kunci tetap (di repo) agar APK versi baru bisa memperbarui versi lama tanpa uninstall.
            // Bisa diganti lewat secret GitHub: KUNCI_BASE64 / KUNCI_PASS.
            val dariSecret = System.getenv("KUNCI_FILE")
            storeFile = file(dariSecret ?: "kunci/oneclick.p12")
            storePassword = System.getenv("KUNCI_PASS") ?: "oneclicktranslate"
            keyAlias = System.getenv("KUNCI_ALIAS") ?: "oneclick"
            keyPassword = System.getenv("KUNCI_PASS") ?: "oneclicktranslate"
            storeType = "pkcs12"
        }
    }
    buildTypes {
        getByName("debug") { signingConfig = signingConfigs.getByName("rilis") }
        getByName("release") {
            isMinifyEnabled = false
            signingConfig = signingConfigs.getByName("rilis")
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
    implementation("com.android.tools.build:apksig:8.7.3")
    implementation("org.bouncycastle:bcpkix-jdk18on:1.79")
    implementation("org.bouncycastle:bcprov-jdk18on:1.79")
}
