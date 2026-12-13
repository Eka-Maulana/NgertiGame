# Hanya membuang kode yang tidak terpakai (APK lebih kecil); nama kelas tidak diacak.
-dontobfuscate
# Kelas aplikasi dipanggil dari Python (Chaquopy) dan JavaScript (WebView) lewat refleksi.
-keep class com.oneclick.translate.** { *; }
-keepattributes *Annotation*,Signature,InnerClasses,EnclosingMethod
-keepclassmembers class * { @android.webkit.JavascriptInterface <methods>; }
# BouncyCastle: hanya pembuat sertifikat yang dipakai; penyedia algoritma dimuat lewat nama kelas.
-keep class org.bouncycastle.jcajce.provider.** { *; }
-keep class org.bouncycastle.jce.provider.** { *; }
-keep class com.android.apksig.** { *; }
-dontwarn org.bouncycastle.**
-dontwarn javax.naming.**
-dontwarn com.android.apksig.**
-dontwarn org.conscrypt.**
