package id.ngertigame.catat;

import android.app.ActivityManager;
import android.app.ApplicationExitInfo;
import android.content.ContentProvider;
import android.content.ContentResolver;
import android.content.ContentValues;
import android.content.Context;
import android.content.SharedPreferences;
import android.database.Cursor;
import android.net.Uri;
import android.os.Build;
import android.os.Environment;
import android.provider.MediaStore;

import java.io.BufferedReader;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.io.OutputStream;
import java.io.PrintWriter;
import java.io.StringWriter;
import java.text.SimpleDateFormat;
import java.util.Date;
import java.util.List;
import java.util.Locale;

/**
 * NgertiGame: pencatat log untuk APK hasil Porting (ikut di templat Unity).
 *
 * ContentProvider dipakai hanya sebagai titik mulai otomatis (onCreate dijalankan Android sebelum game),
 * tanpa mengubah kode game. Log aplikasi ini sendiri (logcat milik prosesnya: Unity, Mono, crash Java)
 * disalin ke Download/NgertiGame/log_<paket>.txt agar bisa dibaca "Baca log error" di NgertiGame.
 *
 * Crash yang membunuh proses dalam sekejap (crash native di libunity/libmono, crash Java) dulu tidak
 * tercatat karena log hanya ditulis tiap 1,5 detik. Kini:
 *  - log ditulis ke berkas segera setelah ada baris baru (jeda singkat), dan langsung untuk baris crash;
 *  - crash Java dicatat oleh penjaga uncaught exception sebelum proses mati;
 *  - pada jalan berikutnya, alasan keluar dari Android (Android 11+) ikut dicatat, termasuk isi
 *    tombstone crash native (Android 12+), dan ekor log jalan sebelumnya disimpan di awal berkas.
 * Semua galat ditelan: pencatat tidak boleh membuat game berhenti.
 */
public class Pencatat extends ContentProvider {
    private static final int MAKS = 400 * 1024;
    private static final int MAKS_LOG_LAMA = 96 * 1024;
    static final String AWAL_LAMA = "== Log jalan sebelumnya (ekor) ==";
    static final String AKHIR_LAMA = "== akhir log jalan sebelumnya ==";
    private static final String[] BUFFER = {"-b", "main", "-b", "system", "-b", "crash"};

    private final StringBuilder isi = new StringBuilder();
    private final Object kunciTulis = new Object();
    private final Object sinyal = new Object();
    private volatile boolean berubah;
    private volatile Context konteks;
    private volatile long mulaiMs;
    private boolean paksaBaru;        // berkas lama milik pemasangan sebelumnya (tak bisa ditulis): buat yang baru
    private Uri tujuan;               // dijaga kunciTulis
    private File berkas;              // dijaga kunciTulis

    @Override
    public boolean onCreate() {
        try {
            final Context k = getContext();
            if (k == null) return true;
            konteks = k.getApplicationContext();
            mulaiMs = System.currentTimeMillis();
            try {
                Thread.UncaughtExceptionHandler lama = Thread.getDefaultUncaughtExceptionHandler();
                Thread.setDefaultUncaughtExceptionHandler(new Penjaga(this, lama));
            } catch (Throwable e) {
                // diam
            }
            Thread t = new Thread(new Tugas(this, Tugas.JALAN), "NgertiPencatat");
            t.setDaemon(true);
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
        static final int JALAN = 0, TULIS = 1;
        private final Pencatat induk;
        private final int mode;

        Tugas(Pencatat induk, int mode) {
            this.induk = induk;
            this.mode = mode;
        }

        public void run() {
            try {
                if (mode == JALAN) induk.jalan();
                else induk.ulangTulis();
            } catch (Throwable e) {
                // diam
            }
        }
    }

    /** Penjaga crash Java: catat jejak tumpukan ke berkas sebelum proses mati, lalu serahkan ke penjaga lama. */
    private static final class Penjaga implements Thread.UncaughtExceptionHandler {
        private final Pencatat induk;
        private final Thread.UncaughtExceptionHandler lama;

        Penjaga(Pencatat induk, Thread.UncaughtExceptionHandler lama) {
            this.induk = induk;
            this.lama = lama;
        }

        public void uncaughtException(Thread t, Throwable e) {
            try {
                induk.catatCrashJava(t, e);
            } catch (Throwable x) {
                // diam
            }
            if (lama != null) {
                lama.uncaughtException(t, e);
            } else {
                android.os.Process.killProcess(android.os.Process.myPid());
                System.exit(10);
            }
        }
    }

    void catatCrashJava(Thread t, Throwable e) {
        StringWriter sw = new StringWriter();
        PrintWriter pw = new PrintWriter(sw);
        e.printStackTrace(pw);
        pw.flush();
        tambah("== CRASH Java di thread \"" + (t != null ? t.getName() : "?") + "\" ==");
        tambah(sw.toString());
        tulisSekarang();
    }

    static boolean barisCrash(String s) {
        return s.indexOf("FATAL EXCEPTION") >= 0 || s.indexOf("Fatal signal") >= 0 || s.indexOf("SIGSEGV") >= 0
                || s.indexOf("SIGABRT") >= 0 || s.indexOf("Abort message") >= 0 || s.indexOf("backtrace:") >= 0
                || s.indexOf("CRASH") >= 0;
    }

    void tambah(String s) {
        synchronized (isi) {
            isi.append(s).append('\n');
            if (isi.length() > MAKS) isi.delete(0, isi.length() - MAKS * 3 / 4);
            berubah = true;
        }
        synchronized (sinyal) {
            sinyal.notifyAll();
        }
    }

    /** Penulis latar: tulis segera setelah ada baris baru. Jeda pendek di 15 detik pertama (saat crash biasa terjadi). */
    void ulangTulis() {
        while (true) {
            try {
                synchronized (sinyal) {
                    while (!berubah) sinyal.wait();
                }
                long umur = System.currentTimeMillis() - mulaiMs;
                Thread.sleep(umur < 15000 ? 120 : 1000);
            } catch (InterruptedException e) {
                return;
            } catch (Throwable e) {
                // diam
            }
            tulisSekarang();
        }
    }

    private void jalan() {
        final Context k = konteks;
        String paket = k.getPackageName();
        String versi = "?";
        try { versi = k.getPackageManager().getPackageInfo(paket, 0).versionName; } catch (Throwable e) { /* diam */ }
        String abi = Build.VERSION.SDK_INT >= 21 && Build.SUPPORTED_ABIS.length > 0 ? Build.SUPPORTED_ABIS[0] : Build.CPU_ABI;
        String semuaAbi = abi;
        try {
            if (Build.VERSION.SDK_INT >= 21) {
                StringBuilder b = new StringBuilder();
                for (String a : Build.SUPPORTED_ABIS) b.append(b.length() > 0 ? "," : "").append(a);
                semuaAbi = b.toString();
            }
        } catch (Throwable e) { /* diam */ }
        String lama = bacaLogLama(k);
        tambah("== Log NgertiGame (Porting) ==");
        tambah("Paket: " + paket + " " + versi);
        tambah("HP: " + Build.MANUFACTURER + " " + Build.MODEL + " · Android " + Build.VERSION.RELEASE
                + " (API " + Build.VERSION.SDK_INT + ") · " + abi);
        tambah("ABI didukung: " + semuaAbi + " · proses " + (is64() ? "64-bit" : "32-bit"));
        tambah("Mulai: " + new SimpleDateFormat("yyyy-MM-dd HH:mm:ss", Locale.US).format(new Date()));
        if (Build.VERSION.SDK_INT >= 30) {
            try {
                AlasanKeluar.catat(this, k);
            } catch (Throwable e) {
                tambah("(alasan keluar tidak bisa dibaca: " + e + ")");
            }
        }
        if (lama != null && lama.length() > 0) {
            tambah(AWAL_LAMA);
            tambah(lama);
            tambah(AKHIR_LAMA);
        }
        // Log jalan sebelumnya (mis. sebelum crash) yang masih ada di buffer logcat.
        tambah("-- sebelumnya --");
        salinPerintah(gabung(new String[]{"logcat", "-d", "-v", "time"}, BUFFER), true);
        tambah("-- sekarang --");
        Thread penulis = new Thread(new Tugas(this, Tugas.TULIS), "NgertiPencatatTulis");
        penulis.setDaemon(true);
        penulis.start();
        tulisSekarang();
        salinPerintah(gabung(new String[]{"logcat", "-v", "time", "-T", "1"}, BUFFER), true);
    }

    private static String[] gabung(String[] a, String[] b) {
        String[] c = new String[a.length + b.length];
        System.arraycopy(a, 0, c, 0, a.length);
        System.arraycopy(b, 0, c, a.length, b.length);
        return c;
    }

    private static String[] tanpaBuffer(String[] perintah) {
        int n = 0;
        for (int i = 0; i < perintah.length; i++) if (!"-b".equals(perintah[i]) && (i == 0 || !"-b".equals(perintah[i - 1]))) n++;
        String[] c = new String[n];
        n = 0;
        for (int i = 0; i < perintah.length; i++) if (!"-b".equals(perintah[i]) && (i == 0 || !"-b".equals(perintah[i - 1]))) c[n++] = perintah[i];
        return c;
    }

    private static boolean is64() {
        try {
            if (Build.VERSION.SDK_INT >= 23) return android.os.Process.is64Bit();
        } catch (Throwable e) { /* diam */ }
        String arch = System.getProperty("os.arch", "");
        return arch.indexOf("64") >= 0;
    }

    private void salinPerintah(String[] perintah, boolean cadangan) {
        Process p = null;
        int n = 0;
        try {
            p = Runtime.getRuntime().exec(perintah);
            BufferedReader r = new BufferedReader(new InputStreamReader(p.getInputStream(), "UTF-8"));
            String s;
            while ((s = r.readLine()) != null) {
                tambah(s);
                n++;
                if (barisCrash(s)) tulisSekarang();
            }
        } catch (Throwable e) {
            if (!cadangan) tambah("(logcat tidak bisa dibaca: " + e + ")");
        } finally {
            if (p != null) try { p.destroy(); } catch (Throwable e) { /* diam */ }
        }
        // Sebagian HP menolak buffer "crash": ulangi dengan buffer bawaan.
        if (n == 0 && cadangan) salinPerintah(tanpaBuffer(perintah), false);
    }

    private byte[] ambil() throws Exception {
        synchronized (isi) {
            berubah = false;
            return isi.toString().getBytes("UTF-8");
        }
    }

    void tulisSekarang() {
        Context k = konteks;
        if (k == null) return;
        synchronized (kunciTulis) {
            tulis(k);
        }
    }

    private void tulis(Context k) {
        String nama = "log_" + k.getPackageName() + ".txt";
        try {
            if (Build.VERSION.SDK_INT >= 29) {
                ContentResolver cr = k.getContentResolver();
                if (tujuan == null) tujuan = paksaBaru ? buat(cr, nama) : cariAtauBuat(cr, nama);
                if (tujuan != null) {
                    OutputStream o = cr.openOutputStream(tujuan, "wt");
                    if (o != null) {
                        try { o.write(ambil()); } finally { o.close(); }
                        return;
                    }
                }
            }
        } catch (Throwable e) {
            if (tujuan != null && !paksaBaru) {
                paksaBaru = true;
                tujuan = null;
                berubah = true;
                return;                                 // dicoba lagi sebentar kemudian dengan berkas baru
            }
            tujuan = null;
        }
        try {
            if (berkas == null) berkas = berkasCadangan(k, nama, true);
            FileOutputStream o = new FileOutputStream(berkas, false);
            try { o.write(ambil()); } finally { o.close(); }
        } catch (Throwable e) {
            berkas = null;
        }
    }

    private static File berkasCadangan(Context k, String nama, boolean buatFolder) {
        File d = new File(Environment.getExternalStoragePublicDirectory(Environment.DIRECTORY_DOWNLOADS), "NgertiGame");
        if (!d.isDirectory() && !(buatFolder && d.mkdirs()) || !d.canWrite()) {
            d = k.getExternalFilesDir(null);              // Android/data/<paket>/files (tanpa izin)
            if (d == null) d = k.getFilesDir();
        }
        return new File(d, nama);
    }

    /** Ekor berkas log jalan sebelumnya (tanpa ekor jalan sebelum itu), atau null. */
    private String bacaLogLama(Context k) {
        String nama = "log_" + k.getPackageName() + ".txt";
        InputStream in = null;
        try {
            if (Build.VERSION.SDK_INT >= 29) {
                Uri u = cari(k.getContentResolver(), nama);
                if (u != null) in = k.getContentResolver().openInputStream(u);
            }
            if (in == null) {
                File f = berkasCadangan(k, nama, false);
                if (f.isFile()) in = new FileInputStream(f);
            }
            if (in == null) return null;
            return rapikanLogLama(new String(bacaSemua(in, 2 * 1024 * 1024), "UTF-8"), MAKS_LOG_LAMA);
        } catch (Throwable e) {
            return null;
        } finally {
            if (in != null) try { in.close(); } catch (Throwable e) { /* diam */ }
        }
    }

    /** Buang blok log jalan sebelum-sebelumnya, lalu ambil ekornya (maks karakter). */
    static String rapikanLogLama(String s, int maks) {
        int a = s.indexOf(AWAL_LAMA);
        if (a >= 0) {
            int b = s.indexOf(AKHIR_LAMA, a);
            s = b >= 0 ? s.substring(0, a) + s.substring(b + AKHIR_LAMA.length()) : s.substring(0, a);
        }
        s = s.trim();
        if (s.length() > maks) {
            s = s.substring(s.length() - maks);
            int nl = s.indexOf('\n');
            if (nl >= 0 && nl < 400) s = s.substring(nl + 1);
            s = "(dipotong)\n" + s;
        }
        return s;
    }

    /** Baca isi aliran, paling banyak `maks` byte pertama. */
    static byte[] bacaSemua(InputStream in, int maks) throws Exception {
        ByteArrayOutputStream o = new ByteArrayOutputStream();
        byte[] b = new byte[16384];
        int n;
        while (o.size() < maks && (n = in.read(b, 0, Math.min(b.length, maks - o.size()))) > 0) o.write(b, 0, n);
        return o.toByteArray();
    }

    /** Teks yang terbaca (ASCII cetak, >= 4 huruf) dari data biner, mis. tombstone protobuf Android 12. */
    static String teksDariBiner(byte[] b, int maksBaris) {
        StringBuilder out = new StringBuilder();
        StringBuilder cur = new StringBuilder();
        String sebelum = null;
        int baris = 0;
        for (int i = 0; i <= b.length && baris < maksBaris; i++) {
            int c = i < b.length ? b[i] & 0xFF : 0;
            if (c >= 0x20 && c < 0x7F) {
                cur.append((char) c);
                continue;
            }
            if (cur.length() >= 4) {
                String s = cur.toString();
                if (!s.equals(sebelum)) {
                    out.append(s).append('\n');
                    baris++;
                    sebelum = s;
                }
            }
            cur.setLength(0);
        }
        return out.toString();
    }

    /** Hanya dipanggil di Android 11+ (API 30), agar kelas baru tidak disentuh di HP lama. */
    private static final class AlasanKeluar {
        static String namaAlasan(int r) {
            switch (r) {
                case 1: return "EXIT_SELF (game menutup diri, mis. Application.Quit)";
                case 2: return "SIGNALED (dihentikan sinyal)";
                case 3: return "LOW_MEMORY (memori HP habis)";
                case 4: return "CRASH (crash Java)";
                case 5: return "CRASH_NATIVE (crash native: libunity/libmono/plugin)";
                case 6: return "ANR (macet, tidak merespons)";
                case 7: return "INITIALIZATION_FAILURE";
                case 8: return "PERMISSION_CHANGE";
                case 9: return "EXCESSIVE_RESOURCE_USAGE";
                case 10: return "USER_REQUESTED (dihentikan pengguna)";
                case 11: return "USER_STOPPED";
                case 12: return "DEPENDENCY_DIED";
                case 13: return "OTHER";
                default: return "kode " + r;
            }
        }

        static void catat(Pencatat p, Context k) throws Exception {
            ActivityManager am = (ActivityManager) k.getSystemService(Context.ACTIVITY_SERVICE);
            if (am == null) return;
            List<ApplicationExitInfo> daftar = am.getHistoricalProcessExitReasons(k.getPackageName(), 0, 5);
            SharedPreferences sp = k.getSharedPreferences("ngertipencatat", Context.MODE_PRIVATE);
            long terakhir = sp.getLong("waktu_keluar", 0);
            long terbaru = terakhir;
            SimpleDateFormat f = new SimpleDateFormat("yyyy-MM-dd HH:mm:ss", Locale.US);
            p.tambah("-- alasan keluar jalan sebelumnya (Android) --");
            int n = 0;
            for (int i = 0; daftar != null && i < daftar.size(); i++) {
                ApplicationExitInfo a = daftar.get(i);
                if (a.getTimestamp() <= terakhir) continue;
                terbaru = Math.max(terbaru, a.getTimestamp());
                n++;
                p.tambah("Keluar: " + f.format(new Date(a.getTimestamp())) + " · Alasan keluar: " + namaAlasan(a.getReason())
                        + " · status " + a.getStatus() + " · kepentingan " + a.getImportance()
                        + " · PSS " + a.getPss() / 1024 + " MB · RSS " + a.getRss() / 1024 + " MB");
                if (a.getDescription() != null) p.tambah("Keterangan: " + a.getDescription());
                if (n > 2) continue;                     // jejak hanya untuk dua yang terbaru
                int r = a.getReason();
                boolean nativ = r == ApplicationExitInfo.REASON_CRASH_NATIVE;
                if (!(nativ && Build.VERSION.SDK_INT >= 31) && r != ApplicationExitInfo.REASON_ANR) continue;
                InputStream in = null;
                try {
                    in = a.getTraceInputStream();
                    if (in == null) {
                        p.tambah("(jejak tidak tersedia)");
                        continue;
                    }
                    byte[] b = bacaSemua(in, 1024 * 1024);
                    if (nativ) {
                        p.tambah("-- tombstone (teks yang terbaca) --");
                        p.tambah(teksDariBiner(b, 700));
                    } else {
                        String s = new String(b, "UTF-8");
                        p.tambah("-- jejak ANR --");
                        p.tambah(s.length() > 64 * 1024 ? s.substring(0, 64 * 1024) : s);
                    }
                    p.tambah("-- akhir jejak --");
                } catch (Throwable e) {
                    p.tambah("(jejak tidak bisa dibaca: " + e + ")");
                } finally {
                    if (in != null) try { in.close(); } catch (Throwable e) { /* diam */ }
                }
            }
            if (n == 0) p.tambah("(tidak ada catatan keluar yang baru)");
            if (terbaru != terakhir) sp.edit().putLong("waktu_keluar", terbaru).apply();
        }
    }

    private Uri cari(ContentResolver cr, String nama) {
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
        return null;
    }

    private Uri cariAtauBuat(ContentResolver cr, String nama) {
        Uri u = cari(cr, nama);
        return u != null ? u : buat(cr, nama);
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
