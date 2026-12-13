# Kebijakan keamanan

## Versi yang didukung

Perbaikan keamanan hanya dibuat untuk **rilis terbaru** di halaman [Releases](https://github.com/Eka-Maulana/One-Click-Translate/releases/latest). Aplikasi bisa memperbarui dirinya sendiri lewat **Pengaturan › Pembaruan aplikasi**.

## Melaporkan celah keamanan

**Jangan laporkan celah keamanan lewat Issues publik.**

Pakai fitur laporan pribadi GitHub: buka tab **Security** di repo ini, lalu **Report a vulnerability**. Kalau tombol itu tidak ada, kirim pesan pribadi ke pengelola ([@Eka-Maulana](https://github.com/Eka-Maulana)) dan minta jalur aman.

Sertakan:
- versi aplikasi atau `penerjemah.py` (lihat Pengaturan, atau baris `VERSI` di `penerjemah.py`);
- langkah untuk memunculkan masalahnya;
- dampaknya, misalnya kebocoran API key, akses berkas di luar folder kerja, atau eksekusi kode.

Laporanmu akan dibalas sesegera mungkin, biasanya dalam 7 hari. Setelah perbaikan dirilis, kamu boleh membagikan temuanmu. Namamu akan dicantumkan di catatan rilis bila kamu mau.

## Hal yang dianggap masalah keamanan

- API key terkirim ke pihak selain penyedia AI yang dipilih pengguna, atau tidak tersensor di *Kirim log*.
- Berkas di luar folder kerja bisa dibaca/ditulis lewat `app_api` (fungsi `baca`/`tulis` dibatasi oleh `_dalam_root`).
- Server **Edit dari PC** bisa dipakai tanpa token, atau bisa memanggil fungsi di luar daftar editor (`_PC_BOLEH`).
- Game atau berkas buatan orang lain (ZIP, APK, patch, berkas proyek) bisa menjalankan kode atau menulis di luar foldernya saat dibuka (mis. *zip slip*).
- Uji main bisa membaca berkas di luar folder game.

## Catatan untuk pengguna

- **Edit dari PC** hanya untuk jaringan Wi-Fi yang kamu percaya (rumah, hotspot HP sendiri). Matikan server setelah selesai. Lalu lintasnya memakai HTTP biasa (tidak terenkripsi) di jaringan lokal.
- Pasang APK hanya dari halaman [Releases](https://github.com/Eka-Maulana/One-Click-Translate/releases) resmi. APK yang dibangun orang lain memakai kunci tanda tangan berbeda.
