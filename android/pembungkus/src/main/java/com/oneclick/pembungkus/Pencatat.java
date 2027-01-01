package com.oneclick.pembungkus;

import android.content.ContentProvider;
import android.content.ContentResolver;
import android.content.ContentUris;
import android.content.ContentValues;
import android.content.Context;
import android.content.pm.PackageInfo;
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
import java.io.PrintWriter;
import java.io.StringWriter;
import java.nio.charset.StandardCharsets;
import java.text.SimpleDateFormat;
import java.util.Date;
import java.util.Locale;

/**
 * Pencatat log game (dipasang NgertiGame ke APK hasil terjemahan/porting): berjalan sendiri saat aplikasi dibuka
 * (ContentProvider dibuat sebelum Activity), membaca logcat milik aplikasi ini sendiri lalu menulisnya ke
 * Download/NgertiGame/log_&lt;paket&gt;.txt. Log disimpan terus selama game berjalan, jadi saat game crash ATAU macet
 * (mis. di layar memuat) pengguna tinggal membuka NgertiGame dan menekan "Game macet / crash" tanpa adb.
 * Log peluncuran sebelumnya disimpan sebagai log_&lt;paket&gt;_sebelumnya.txt. Tidak butuh izin apa pun.
 */
public class Pencatat extends ContentProvider {
    private static final String FOLDER = "NgertiGame";
    private static final long MAKS = 8L * 1024 * 1024;          // batas ukuran satu log
    private static volatile boolean jalan;

    @Override
    public boolean onCreate() {
        try {
            mulai(getContext());
        } catch (Throwable ignored) {
            // pencatat tidak boleh membuat game gagal dibuka
        }
        return true;
    }

    static synchronized void mulai(Context c) {
        if (jalan || c == null) return;
        jalan = true;
        final Context app = c.getApplicationContext() != null ? c.getApplicationContext() : c;
        Thread t = new Thread(() -> {
            try {
                catat(app);
            } catch (Throwable ignored) {
            }
        }, "ngerti-log");
        t.setDaemon(true);
        t.start();
    }

    private static void catat(Context c) throws Exception {
        String pkg = c.getPackageName();
        String nama = "log_" + pkg + ".txt";
        OutputStream os = buka(c, nama, "log_" + pkg + "_sebelumnya.txt");
        if (os == null) return;
        final PrintWriter w = new PrintWriter(new java.io.OutputStreamWriter(os, StandardCharsets.UTF_8), false);
        String versi = "?";
        try {
            PackageInfo pi = c.getPackageManager().getPackageInfo(pkg, 0);
            versi = pi.versionName + " (" + (Build.VERSION.SDK_INT >= 28 ? pi.getLongVersionCode() : pi.versionCode) + ")";
        } catch (Throwable ignored) {
        }
        w.println("# NgertiGame log: " + pkg + " " + versi);
        w.println("# Perangkat: " + Build.MANUFACTURER + " " + Build.MODEL + ", Android " + Build.VERSION.RELEASE
                + " (API " + Build.VERSION.SDK_INT + "), ABI " + (Build.SUPPORTED_ABIS.length > 0 ? Build.SUPPORTED_ABIS[0] : "?"));
        w.println("# Mulai: " + new SimpleDateFormat("yyyy-MM-dd HH:mm:ss", Locale.US).format(new Date()));
        w.flush();

        final Thread.UncaughtExceptionHandler lama = Thread.getDefaultUncaughtExceptionHandler();
        Thread.setDefaultUncaughtExceptionHandler((th, e) -> {
            try {
                StringWriter sw = new StringWriter();
                e.printStackTrace(new PrintWriter(sw));
                synchronized (w) {
                    w.println("# FATAL (thread " + th.getName() + "): " + sw);
                    w.flush();
                }
            } catch (Throwable ignored) {
            }
            if (lama != null) lama.uncaughtException(th, e);
        });

        Thread simpan = new Thread(() -> {                // log tersimpan walau game macet tanpa baris baru
            while (true) {
                try {
                    Thread.sleep(1500);
                    synchronized (w) {
                        w.flush();
                    }
                } catch (Throwable e) {
                    return;
                }
            }
        }, "ngerti-log-simpan");
        simpan.setDaemon(true);
        simpan.start();

        // Android 4.1+ hanya memberi aplikasi log miliknya sendiri, jadi tidak perlu --pid (dengan begitu catatan
        // crash native dari proses pembantu ber-uid sama juga ikut).
        Process p = Runtime.getRuntime().exec(new String[]{"logcat", "-v", "threadtime"});
        BufferedReader r = new BufferedReader(new InputStreamReader(p.getInputStream(), StandardCharsets.UTF_8), 16384);
        long n = 0;
        String baris;
        while ((baris = r.readLine()) != null) {
            synchronized (w) {
                w.println(baris);
                if (baris.contains(" E ") || baris.contains(" F ")) w.flush();
            }
            n += baris.length() + 1;
            if (n > MAKS) {
                synchronized (w) {
                    w.println("# Log dipotong: lebih dari " + (MAKS >> 20) + " MB.");
                    w.flush();
                }
                p.destroy();
                break;
            }
        }
    }

    /** Buka log baru di Download/NgertiGame (log lama milik aplikasi ini dipindah ke nama `sebelumnya`). */
    private static OutputStream buka(Context c, String nama, String sebelumnya) {
        if (Build.VERSION.SDK_INT >= 29) {
            try {
                ContentResolver cr = c.getContentResolver();
                Uri koleksi = MediaStore.Downloads.EXTERNAL_CONTENT_URI;
                String rel = Environment.DIRECTORY_DOWNLOADS + "/" + FOLDER + "/";
                Uri lamaUri = cari(cr, koleksi, rel, nama);
                Uri prevUri = cari(cr, koleksi, rel, sebelumnya);
                if (lamaUri != null) {
                    if (prevUri != null) cr.delete(prevUri, null, null);
                    ContentValues ganti = new ContentValues();
                    ganti.put(MediaStore.MediaColumns.DISPLAY_NAME, sebelumnya);
                    try {
                        cr.update(lamaUri, ganti, null, null);
                    } catch (Throwable e) {
                        return cr.openOutputStream(lamaUri, "wt");
                    }
                }
                ContentValues v = new ContentValues();
                v.put(MediaStore.MediaColumns.DISPLAY_NAME, nama);
                v.put(MediaStore.MediaColumns.MIME_TYPE, "text/plain");
                v.put(MediaStore.MediaColumns.RELATIVE_PATH, rel);
                Uri uri = cr.insert(koleksi, v);
                if (uri != null) return cr.openOutputStream(uri, "wt");
            } catch (Throwable ignored) {
            }
        } else {
            try {
                File d = new File(Environment.getExternalStoragePublicDirectory(Environment.DIRECTORY_DOWNLOADS), FOLDER);
                if (d.isDirectory() || d.mkdirs()) {
                    File f = new File(d, nama);
                    if (f.exists()) {
                        File prev = new File(d, sebelumnya);
                        prev.delete();
                        f.renameTo(prev);
                    }
                    return new FileOutputStream(f);
                }
            } catch (Throwable ignored) {
            }
        }
        try {
            File d = c.getExternalFilesDir(null);             // cadangan: Android/data/<paket>/files
            if (d != null) {
                File f = new File(d, nama);
                if (f.exists()) {
                    File prev = new File(d, sebelumnya);
                    prev.delete();
                    f.renameTo(prev);
                }
                return new FileOutputStream(f);
            }
        } catch (Throwable ignored) {
        }
        return null;
    }

    private static Uri cari(ContentResolver cr, Uri koleksi, String rel, String nama) {
        try (Cursor q = cr.query(koleksi, new String[]{MediaStore.MediaColumns._ID},
                MediaStore.MediaColumns.RELATIVE_PATH + "=? AND " + MediaStore.MediaColumns.DISPLAY_NAME + "=?",
                new String[]{rel, nama}, null)) {
            if (q != null && q.moveToFirst()) return ContentUris.withAppendedId(koleksi, q.getLong(0));
        } catch (Throwable ignored) {
        }
        return null;
    }

    @Override
    public Cursor query(Uri uri, String[] p, String s, String[] a, String o) {
        return null;
    }

    @Override
    public String getType(Uri uri) {
        return null;
    }

    @Override
    public Uri insert(Uri uri, ContentValues v) {
        return null;
    }

    @Override
    public int delete(Uri uri, String s, String[] a) {
        return 0;
    }

    @Override
    public int update(Uri uri, ContentValues v, String s, String[] a) {
        return 0;
    }
}
