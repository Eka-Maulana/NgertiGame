package id.ngertigame.catat;

import android.content.ContentProvider;
import android.content.ContentResolver;
import android.content.ContentValues;
import android.content.Context;
import android.database.Cursor;
import android.net.Uri;
import android.os.Build;
import android.os.Environment;
import android.provider.MediaStore;

import java.io.BufferedReader;
import java.io.File;
import java.io.FileOutputStream;
import java.io.InputStreamReader;
import java.io.OutputStream;
import java.text.SimpleDateFormat;
import java.util.Date;
import java.util.Locale;

/**
 * NgertiGame: pencatat log untuk APK hasil Porting (ikut di templat Unity).
 *
 * ContentProvider dipakai hanya sebagai titik mulai otomatis (onCreate dijalankan Android sebelum game),
 * tanpa mengubah kode game. Log aplikasi ini sendiri (logcat milik prosesnya: Unity, Mono, crash Java)
 * disalin ke Download/NgertiGame/log_<paket>.txt agar bisa dibaca "Baca log error" di NgertiGame.
 * Semua galat ditelan: pencatat tidak boleh membuat game berhenti.
 */
public class Pencatat extends ContentProvider {
    private static final int MAKS = 400 * 1024;
    private final StringBuilder isi = new StringBuilder();
    private volatile boolean berubah;
    private boolean paksaBaru;        // berkas lama milik pemasangan sebelumnya (tak bisa ditulis): buat yang baru

    @Override
    public boolean onCreate() {
        try {
            final Context k = getContext();
            if (k == null) return true;
            Thread t = new Thread(new Tugas(this, k.getApplicationContext(), null, null), "NgertiPencatat");
            t.setDaemon(true);
            t.setPriority(Thread.MIN_PRIORITY);
            t.start();
        } catch (Throwable e) {
            // diam
        }
        return true;
    }

    /*
     * Sengaja kelas statis bernama (bukan kelas anonim/lambda): javac baru
     * menulis atribut MethodParameters tanpa nama untuk konstruktor kelas
     * anonim, dan D8 bawaan Unity lama (2019.x) crash (NullPointerException)
     * saat membacanya.
     */
    private static final class Tugas implements Runnable {
        private final Pencatat induk;
        private final Context k;
        private final Uri[] tujuan;
        private final File[] berkas;

        Tugas(Pencatat induk, Context k, Uri[] tujuan, File[] berkas) {
            this.induk = induk;
            this.k = k;
            this.tujuan = tujuan;
            this.berkas = berkas;
        }

        public void run() {
            if (tujuan == null) { induk.jalan(k); return; }
            while (true) {
                try { Thread.sleep(1500); } catch (InterruptedException e) { return; }
                if (induk.berubah) induk.tulis(k, tujuan, berkas);
            }
        }
    }

    private void tambah(String s) {
        synchronized (isi) {
            isi.append(s).append('\n');
            if (isi.length() > MAKS) isi.delete(0, isi.length() - MAKS * 3 / 4);
            berubah = true;
        }
    }

    private void jalan(final Context k) {
        String paket = k.getPackageName();
        String versi = "?";
        try { versi = k.getPackageManager().getPackageInfo(paket, 0).versionName; } catch (Throwable e) { /* diam */ }
        String abi = Build.VERSION.SDK_INT >= 21 && Build.SUPPORTED_ABIS.length > 0 ? Build.SUPPORTED_ABIS[0] : Build.CPU_ABI;
        tambah("== Log NgertiGame (Porting) ==");
        tambah("Paket: " + paket + " " + versi);
        tambah("HP: " + Build.MANUFACTURER + " " + Build.MODEL + " · Android " + Build.VERSION.RELEASE
                + " (API " + Build.VERSION.SDK_INT + ") · " + abi);
        tambah("Mulai: " + new SimpleDateFormat("yyyy-MM-dd HH:mm:ss", Locale.US).format(new Date()));
        // Log jalan sebelumnya (mis. sebelum crash) yang masih ada di buffer logcat.
        tambah("-- sebelumnya --");
        salinPerintah(new String[]{"logcat", "-d", "-v", "time"});
        tambah("-- sekarang --");
        final Uri[] tujuan = new Uri[1];
        final File[] berkas = new File[1];
        Thread penulis = new Thread(new Tugas(this, k, tujuan, berkas), "NgertiPencatatTulis");
        penulis.setDaemon(true);
        penulis.start();
        tulis(k, tujuan, berkas);
        salinPerintah(new String[]{"logcat", "-v", "time", "-T", "1"});
    }

    private void salinPerintah(String[] perintah) {
        Process p = null;
        try {
            p = Runtime.getRuntime().exec(perintah);
            BufferedReader r = new BufferedReader(new InputStreamReader(p.getInputStream(), "UTF-8"));
            String s;
            while ((s = r.readLine()) != null) tambah(s);
        } catch (Throwable e) {
            tambah("(logcat tidak bisa dibaca: " + e + ")");
        } finally {
            if (p != null) try { p.destroy(); } catch (Throwable e) { /* diam */ }
        }
    }

    private byte[] ambil() throws Exception {
        synchronized (isi) {
            berubah = false;
            return isi.toString().getBytes("UTF-8");
        }
    }

    private void tulis(Context k, Uri[] tujuan, File[] berkas) {
        String nama = "log_" + k.getPackageName() + ".txt";
        try {
            if (Build.VERSION.SDK_INT >= 29) {
                ContentResolver cr = k.getContentResolver();
                if (tujuan[0] == null) tujuan[0] = paksaBaru ? buat(cr, nama) : cariAtauBuat(cr, nama);
                if (tujuan[0] != null) {
                    OutputStream o = cr.openOutputStream(tujuan[0], "wt");
                    if (o != null) {
                        try { o.write(ambil()); } finally { o.close(); }
                        return;
                    }
                }
            }
        } catch (Throwable e) {
            if (tujuan[0] != null && !paksaBaru) {
                paksaBaru = true;
                tujuan[0] = null;
                berubah = true;
                return;                                 // dicoba lagi 1,5 dtk kemudian dengan berkas baru
            }
            tujuan[0] = null;
        }
        try {
            if (berkas[0] == null) {
                File d = new File(Environment.getExternalStoragePublicDirectory(Environment.DIRECTORY_DOWNLOADS), "NgertiGame");
                if (!d.isDirectory() && !d.mkdirs() || !d.canWrite()) {
                    d = k.getExternalFilesDir(null);              // Android/data/<paket>/files (tanpa izin)
                    if (d == null) d = k.getFilesDir();
                }
                berkas[0] = new File(d, nama);
            }
            FileOutputStream o = new FileOutputStream(berkas[0], false);
            try { o.write(ambil()); } finally { o.close(); }
        } catch (Throwable e) {
            berkas[0] = null;
        }
    }

    private Uri cariAtauBuat(ContentResolver cr, String nama) {
        Uri koleksi = MediaStore.Downloads.EXTERNAL_CONTENT_URI;
        String folder = Environment.DIRECTORY_DOWNLOADS + "/NgertiGame/";
        Cursor c = null;
        try {
            c = cr.query(koleksi, new String[]{MediaStore.MediaColumns._ID},
                    MediaStore.MediaColumns.DISPLAY_NAME + "=? AND " + MediaStore.MediaColumns.RELATIVE_PATH + "=?",
                    new String[]{nama, folder}, null);
            if (c != null && c.moveToFirst()) return Uri.withAppendedPath(koleksi, String.valueOf(c.getLong(0)));
        } catch (Throwable e) {
            // diam
        } finally {
            if (c != null) c.close();
        }
        return buat(cr, nama);
    }

    private Uri buat(ContentResolver cr, String nama) {
        ContentValues v = new ContentValues();
        v.put(MediaStore.MediaColumns.DISPLAY_NAME, nama);
        v.put(MediaStore.MediaColumns.MIME_TYPE, "text/plain");
        v.put(MediaStore.MediaColumns.RELATIVE_PATH, Environment.DIRECTORY_DOWNLOADS + "/NgertiGame/");
        return cr.insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, v);
    }

    @Override public Cursor query(Uri u, String[] p, String s, String[] a, String o) { return null; }
    @Override public String getType(Uri u) { return null; }
    @Override public Uri insert(Uri u, ContentValues v) { return null; }
    @Override public int delete(Uri u, String s, String[] a) { return 0; }
    @Override public int update(Uri u, ContentValues v, String s, String[] a) { return 0; }
}
