package com.oneclick.translate

import com.android.apksig.ApkSigner
import org.bouncycastle.asn1.x500.X500Name
import org.bouncycastle.cert.jcajce.JcaX509CertificateConverter
import org.bouncycastle.cert.jcajce.JcaX509v3CertificateBuilder
import org.bouncycastle.operator.jcajce.JcaContentSignerBuilder
import java.io.File
import java.io.FileInputStream
import java.io.FileOutputStream
import java.math.BigInteger
import java.security.KeyPairGenerator
import java.security.KeyStore
import java.security.PrivateKey
import java.security.cert.X509Certificate
import java.util.Date

/**
 * Pengganti keytool + apksigner di dalam aplikasi (dipanggil dari penerjemah.py lewat PENANDA).
 * Mengembalikan "" bila berhasil, atau pesan galat.
 */
object Penanda {
    @JvmStatic
    fun buatKunci(ks: String, pass: String, alias: String, dname: String): String = try {
        val kpg = KeyPairGenerator.getInstance("RSA")
        kpg.initialize(2048)
        val kp = kpg.generateKeyPair()
        val mulai = Date(System.currentTimeMillis() - 86_400_000L)
        val akhir = Date(mulai.time + 30L * 365 * 86_400_000L)
        val nama = X500Name(dname)
        val pembuat = JcaX509v3CertificateBuilder(nama, BigInteger.valueOf(System.currentTimeMillis()),
            mulai, akhir, nama, kp.public)
        val sertifikat = JcaX509CertificateConverter()
            .getCertificate(pembuat.build(JcaContentSignerBuilder("SHA256withRSA").build(kp.private)))
        val store = KeyStore.getInstance("PKCS12")
        store.load(null, null)
        store.setKeyEntry(alias, kp.private, pass.toCharArray(), arrayOf(sertifikat))
        File(ks).parentFile?.mkdirs()
        FileOutputStream(ks).use { store.store(it, pass.toCharArray()) }
        ""
    } catch (e: Throwable) {
        "buat kunci gagal: $e"
    }

    /** v2 dan v3 selalu dibuat; v1 (skema JAR) hanya perlu untuk Android 5 dan 6 (pengaturan apk_tanda_v1). */
    @JvmStatic
    @JvmOverloads
    fun tandatangani(apk: String, ks: String, pass: String, alias: String, v1: Boolean = false): String = try {
        val store = KeyStore.getInstance("PKCS12")
        FileInputStream(ks).use { store.load(it, pass.toCharArray()) }
        val kunci = store.getKey(alias, pass.toCharArray()) as PrivateKey
        val rantai = store.getCertificateChain(alias).map { it as X509Certificate }
        val signer = ApkSigner.SignerConfig.Builder(alias, kunci, rantai).build()
        val asal = File(apk)
        val sementara = File(asal.parentFile, asal.name + ".ttd")
        ApkSigner.Builder(listOf(signer))
            .setInputApk(asal)
            .setOutputApk(sementara)
            .setV1SigningEnabled(v1)
            .setV2SigningEnabled(true)
            .setV3SigningEnabled(true)
            .build()
            .sign()
        if (!asal.delete() || !sementara.renameTo(asal)) throw Exception("tidak bisa mengganti $apk")
        ""
    } catch (e: Throwable) {
        "tanda tangan gagal: $e"
    }
}
