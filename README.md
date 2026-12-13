<div align="center">

<img src="android/app/src/main/assets/web/logo.png" width="96" alt="Logo One Click Translate">

# One Click Translate

**Terjemahkan game ke Bahasa Indonesia dengan AI, langsung dari HP.**
Tambahkan game, tekan satu tombol, lalu mainkan versi terjemahannya. Gratis, tanpa perlu paham kode.

[![Rilis terbaru](https://img.shields.io/github/v/release/Eka-Maulana/One-Click-Translate?label=versi&color=2f6bea)](https://github.com/Eka-Maulana/One-Click-Translate/releases/latest)
[![Unduhan](https://img.shields.io/github/downloads/Eka-Maulana/One-Click-Translate/total?label=unduhan&color=29c08a)](https://github.com/Eka-Maulana/One-Click-Translate/releases)
![Android](https://img.shields.io/badge/Android-8.0%2B%20·%20HP%20%26%20tablet-29c08a?logo=android&logoColor=white)
![Engine](https://img.shields.io/badge/engine-30%2B%20jenis-9b7bff)
![AI](https://img.shields.io/badge/AI-Gemini%20·%20Groq%20·%20OpenRouter-ffad3b)
[![Lisensi](https://img.shields.io/github/license/Eka-Maulana/One-Click-Translate?label=lisensi&color=ff6f7d)](LICENSE)

### [⬇ Unduh APK terbaru](https://github.com/Eka-Maulana/One-Click-Translate/releases/latest)

[Panduan pemula (PDF)](docs/Panduan_Pemula_One_Click_Translate.pdf) · [Dokumentasi lengkap](DOKUMENTASI.md) · [Riwayat versi](DOKUMENTASI.md#17-riwayat-versi)

<br>

<img src="docs/gambar/beranda.png" width="24%" alt="Beranda"> <img src="docs/gambar/game.png" width="24%" alt="Perpustakaan game"> <img src="docs/gambar/ruang.png" width="24%" alt="Ruang kerja game"> <img src="docs/gambar/inject.png" width="24%" alt="Hasil terjemahan masuk ke game">

<sub>Tampilan aplikasi dengan contoh data. Nama game di gambar adalah fiktif.</sub>

</div>

---

## ✨ Baru di versi 1.2

| | |
|---|---|
| 🎮 **Engine baru** | Unreal Engine 4/5, GameMaker, RPG Maker 2000/2003, Wolf RPG Editor, dan Twine. Game Unreal dari APK pun bisa, dan ringan karena arsip besarnya tidak disalin. |
| 🖼️ **Tulisan di gambar ikut diterjemahkan** | Gemini menemukan tulisan di gambar judul, menu, dan gambar cerita, lalu menggantinya dengan terjemahan yang pas di tempatnya. |
| 🇯🇵 **Sapaan Jepang tetap natural** | -san, -chan, -senpai dipertahankan (bisa dimatikan). Kata ganti antar tokoh dijaga konsisten, efek suara diterjemahkan dengan kamus onomatope. |
| ⏰ **Lanjut sendiri saat kuota pulih** | Bila kuota AI habis, aplikasi memberi tahu saat kuota pulih (±15.00 WIB) dan melanjutkan terjemahan. |
| 📋 **Antrean game** | Daftarkan beberapa game; dikerjakan bergantian otomatis. |
| ▶️ **Uji main di aplikasi** | Coba game RPG Maker MV/MZ dan TyranoScript hasil terjemahan langsung di aplikasi. |

## Versi 1.1

| | |
|---|---|
| 🔄 **Pembaruan dari dalam aplikasi** | Aplikasi memberi tahu bila ada versi baru, lalu mengunduh dan memasangnya sendiri. Tidak perlu membuka GitHub lagi. |
| 📱 **Nyaman di tablet** | Tata letak menyesuaikan layar: isi di tengah, fitur berkolom, dan menu di samping saat tablet mendatar. |
| 🎬 **Video terjemahan otomatis pas** | Taruh video hasil terjemahanmu, lalu format, kodek, dan resolusinya disamakan dengan video asli game. |
| 🧹 **Bersihkan ruang** | Lihat apa yang memakan penyimpanan (cache, sisa proses, APK lama), lalu hapus dengan aman. |
| 🔋 **Hemat baterai** | Saat baterai lemah atau HP panas, pekerjaan diperlambat otomatis. |
| 🪶 **Lebih ringan** | APK hampir setengah ukuran sebelumnya (±25 MB), dan aplikasi terbuka lebih cepat. |

## Apa ini?

Banyak game bagus, terutama RPG dan visual novel, hanya tersedia dalam bahasa Inggris atau Jepang. **One Click Translate** mengerjakan seluruh proses penerjemahannya:

1. **Mengambil teks** dari file game: dialog, pilihan, nama tokoh, menu, dan item.
2. **Menerjemahkan** teks itu dengan AI. Nama tokoh dan istilah dijaga tetap konsisten, dan kode warna, variabel, serta jeda baris tidak dirusak.
3. **Memasukkan kembali** terjemahan ke game. Hasilnya bisa langsung dimainkan, atau dijadikan APK baru yang siap dipasang.

Kamu tidak perlu mengerti pemrograman. Aplikasi mengenali jenis game secara otomatis, dan setiap pertanyaan muncul sebagai tombol.

```mermaid
flowchart LR
    A["📦 Game<br><sub>APK · ZIP · folder</sub>"] --> B["🔍 Ambil teks"]
    B --> C["🤖 Terjemahkan<br><sub>Gemini · Groq · OpenRouter</sub>"]
    C --> D["✍️ Periksa<br><sub>editor & cek mutu</sub>"]
    D --> E["🎮 Masukkan ke game"]
    E --> F["📱 APK siap pasang"]
```

## Fitur unggulan

| | |
|---|---|
| ⚡ **Satu ketukan** | Tombol *Terjemahkan otomatis* menjalankan ambil teks, terjemah, dan masukkan ke game berurutan. Proses tetap jalan di latar belakang, dan kemajuannya tampil di notifikasi. |
| 🧠 **Terjemahan yang nyambung** | AI menerima ringkasan cerita, nama pembicara, dan kalimat sekitarnya. Hasilnya terdengar alami, bukan terjemahan kata per kata. |
| 📚 **Istilah wajib & kamus** | Nama tokoh, tempat, dan jurus selalu diterjemahkan sama. Istilah bisa dibagikan antar game dalam satu seri. |
| ✍️ **Editor bawaan** | Baca dan betulkan hasil AI kalimat demi kalimat. Ada pratinjau kotak dialog, riwayat perubahan, dan penanda kode yang tidak boleh hilang. |
| ✅ **Cek mutu** | Kalimat yang mencurigakan dikumpulkan per kelompok: masih bahasa asing, kode berbeda, terlalu panjang, atau istilah tidak konsisten. Ketuk untuk langsung membetulkan. |
| 🛡️ **Aman** | File asli selalu dicadangkan. Setiap kali terjemahan dimasukkan, aplikasi membuat *titik pulih* yang bisa dibatalkan kapan saja. |
| 📱 **APK masuk, APK keluar** | Game Android (APK / APKS / XAPK) dibongkar, diterjemahkan, lalu dikemas ulang dan ditandatangani, siap dipasang atau dibagikan. |
| 🎮 **Game PC jadi aplikasi Android** | Game PC RPG Maker MV/MZ dan TyranoScript dijadikan APK sendiri (ikon & nama game, layar penuh), tanpa JoiPlay. Semua dibuat di HP, tanpa AI dan tanpa internet. |
| 🖼️ **Gambar & video pengganti** | Gambar bertulisan dan video yang sudah kamu terjemahkan ikut dipasang saat Inject. Ukuran gambar dan format/resolusi video otomatis disamakan dengan aslinya. |
| 🗜️ **Kecilkan ukuran** | Gambar, audio, dan video dikompres (ffmpeg dan pngquant sudah ada di dalam aplikasi) agar game PC lebih ringan dimainkan di HP. |
| 🔁 **Lanjut kapan saja** | Kalau dihentikan atau kuota AI habis, proses dilanjutkan dari posisi terakhir. Kalimat yang sudah selesai tidak dikirim ulang. |
| 📤 **Ekspor & patch** | Pindahkan pekerjaan ke HP lain, atau buat patch kecil berisi hanya file yang diterjemahkan untuk dibagikan ke teman. |

<div align="center">
<img src="docs/gambar/tablet.png" width="80%" alt="Tampilan di tablet mendatar">
<br><sub>Tampilan di tablet mendatar: menu di samping, fitur berkolom.</sub>
</div>

## Engine yang didukung

| Kelompok | Engine |
|---|---|
| **RPG** | RPG Maker XP · VX · VX Ace · MV · MZ |
| **Visual novel populer** | Ren'Py · TyranoScript · KiriKiri (KAG, `.scn`) |
| **Engine umum** | Unity (Mono & IL2CPP) · Godot 3 & 4 · Unreal Engine 4/5 (`.locres`) · GameMaker · Twine |
| **RPG lain** | RPG Maker 2000/2003 · Wolf RPG Editor |
| **Visual novel Jepang** | NScripter · Artemis · BGI/Ethornell · WillPlus · Siglus · CatSystem2 · Yu-Ris · FVP · Circus · Silky's · QLIE · Majiro · Softpal · AGE · Escu:de · Itufuru · EntisGLS · NeXAS · HexenHaus |

Semua engine di atas bisa diproses dari **folder game PC** maupun dari **APK Android**. Untuk Unity, hanya teks yang tersimpan di aset yang bisa diterjemahkan; teks yang tertanam di kode program tidak ikut.

## AI yang dipakai (semuanya punya paket gratis)

| Penyedia | Peran | Cara dapat key |
|---|---|---|
| **Google Gemini** | Disarankan sebagai penyedia utama | Masuk dengan akun Google di [aistudio.google.com/apikey](https://aistudio.google.com/apikey) |
| **Groq** | Cadangan yang sangat cepat | Daftar dengan email di [console.groq.com/keys](https://console.groq.com/keys) |
| **OpenRouter** | Satu key untuk puluhan model gratis (DeepSeek, Qwen, Llama, Gemma, …) | [openrouter.ai/settings/keys](https://openrouter.ai/settings/keys) |

Cukup **satu key** untuk mulai. Kalau kuota satu penyedia habis, aplikasi otomatis pindah ke key, model, atau penyedia lain. Semua penyedia bisa dipakai untuk semua engine, termasuk RPG Maker.

> 🔒 Key hanya disimpan di HP-mu dan hanya dikirim ke penyedia AI yang bersangkutan.

<div align="center">
<img src="docs/gambar/ai.png" width="30%" alt="Pengaturan API key"> <img src="docs/gambar/onb.png" width="30%" alt="Panduan saat pertama dibuka">
</div>

## Mulai cepat

### 📱 Aplikasi Android (disarankan)

1. Unduh APK dari halaman [**Releases**](https://github.com/Eka-Maulana/One-Click-Translate/releases/latest), lalu pasang. Butuh Android 8.0 atau lebih baru.
   - `OneClickTranslate-x.y.z-arm64.apk`: untuk hampir semua HP (ARM 64-bit). Pilih ini bila ragu.
   - `OneClickTranslate-x.y.z-arm32.apk`: hanya untuk HP lama 32-bit (bila yang arm64 menolak dipasang).
   - Setelah terpasang, versi baru bisa diunduh dan dipasang langsung dari aplikasi (**Pengaturan › Pembaruan aplikasi**); file yang cocok untuk HP-mu dipilih otomatis.
   > **Muncul "Pemindaian aplikasi disarankan" dari Google Play Protect?** Tekan **Pindai aplikasi**, tunggu beberapa detik, lalu pemasangan berlanjut. Ini normal untuk aplikasi yang dipasang dari luar Play Store, dan bisa muncul lagi di setiap versi baru. Jangan pilih *Jangan instal apk*.
   >
   > **Pindah dari versi 1.0.8 atau lebih lama?** Mulai versi 1.0.8b aplikasi memakai kunci tanda tangan baru, jadi tidak bisa dipasang di atas versi lama. Hapus dulu aplikasi lamanya (game, terjemahan, dan API key di folder `OneClickTranslate` tidak ikut terhapus; bila folder kerja pernah kamu ganti, pilih lagi foldernya), lalu pasang versi baru. Pembaruan berikutnya bisa dipasang di atasnya seperti biasa.
2. Buka aplikasi dan izinkan **akses semua file**. Game disimpan di folder `OneClickTranslate` di memori HP.
3. Buka **Pengaturan**, lalu tempel API key (lihat tabel di atas).
4. Buka tab **Game**, tekan **＋**, lalu pilih APK, ZIP, atau folder game.
5. Ketuk game tersebut, lalu tekan **⚡ Terjemahkan otomatis**. Selesai!

Baru pertama kali? Ikuti [**Panduan pemula bergambar (PDF)**](docs/Panduan_Pemula_One_Click_Translate.pdf). Panduan yang sama juga ada di dalam aplikasi.

### 💻 Termux / Linux / Windows

```bash
pip install requests            # wajib
pip install UnityPy             # hanya untuk game Unity
python penerjemah.py            # menu interaktif
python penerjemah.py --game NamaGame --aksi semua    # tanpa menu
```

Taruh `penerjemah.py` dan `editor.html` di satu folder bersama folder game-nya. Kebutuhan tambahan per engine (Ruby, ffmpeg, apksigner) dijelaskan di [bagian 1 dokumentasi](DOKUMENTASI.md#1-pemasangan-termux--linux--windows).

## Pertanyaan umum

<details>
<summary><b>Apakah benar-benar gratis?</b></summary>

Ya. Aplikasinya gratis, dan ketiga penyedia AI punya kuota gratis harian. Untuk game yang sangat besar, kuota gratis bisa habis sebelum selesai. Proses lalu berhenti dengan aman dan bisa dilanjutkan besok atau dengan key lain.
</details>

<details>
<summary><b>Berapa lama menerjemahkan satu game?</b></summary>

Tergantung jumlah teks dan kuota AI. Game RPG kecil biasanya beberapa menit, sedangkan visual novel panjang bisa satu jam atau lebih. Proses boleh ditinggal karena tetap berjalan di latar belakang.
</details>

<details>
<summary><b>Bagaimana kalau hasilnya merusak game?</b></summary>

File asli selalu dicadangkan sebelum diubah, dan setiap file diperiksa ulang setelah terjemahan dimasukkan. File yang gagal diperiksa otomatis dikembalikan ke asli. Kamu juga bisa membatalkan semuanya lewat ruang **Pulihkan**.
</details>

<details>
<summary><b>Play Protect meminta memindai aplikasi. Apakah berbahaya?</b></summary>

Tidak. Google Play Protect meminta pemindaian untuk setiap APK dari luar Play Store yang belum pernah dilihatnya, dan setiap versi baru dianggap file baru. Tekan **Pindai aplikasi**; setelah pemindaian selesai, aplikasi terpasang seperti biasa. Kode sumber aplikasi ini terbuka di repo ini, dan APK di halaman Releases dibangun otomatis oleh GitHub Actions dari kode tersebut.
</details>

<details>
<summary><b>APK hasil terjemahan tidak mau terpasang?</b></summary>

APK hasil ditandatangani ulang, jadi tanda tangannya berbeda dari game asli. Hapus dulu game versi aslinya, lalu pasang APK hasil terjemahan. Data simpanan game lama ikut terhapus, jadi cadangkan bila perlu.
</details>

<details>
<summary><b>Game saya tidak dikenali.</b></summary>

Folder itu akan muncul di bagian *Folder yang tidak dikenali* beserta alasannya. Biasanya file game-nya belum lengkap, atau engine-nya belum didukung. Daftar engine ada di atas.
</details>

## Isi repositori

| Berkas | Isi |
|---|---|
| [`penerjemah.py`](penerjemah.py) | Mesin penerjemah: deteksi engine, ambil teks, AI, masukkan ke game. Bisa dipakai sendiri di Termux/PC. |
| [`editor.html`](editor.html) | Editor terjemahan (dipakai di aplikasi, bisa juga dibuka di browser) |
| [`android/`](android) | Aplikasi Android: Kotlin + WebView, Python lewat Chaquopy |
| [`DOKUMENTASI.md`](DOKUMENTASI.md) | Panduan teknis lengkap: semua menu, format file, pengaturan, dan riwayat versi |
| [`docs/`](docs) | Panduan pemula (PDF) dan gambar |

APK dibangun otomatis oleh GitHub Actions setiap ada perubahan. Rilis dibuat dari tag `v*`.

## Catatan

- Gunakan untuk game yang kamu miliki secara sah. Hormati hak cipta pembuat game sebelum membagikan hasil terjemahan; patch terjemahan lebih aman dibagikan daripada game utuh.
- **Lisensi**: [GNU GPL v3.0](LICENSE). Kamu boleh memakai, mengubah, dan membagikan program ini (termasuk APK-nya), asalkan kode sumbernya ikut dibagikan dengan lisensi yang sama.
- Komponen pihak ketiga: ffmpeg, x264, dan libimagequant (GPL), huruf Plus Jakarta Sans (SIL Open Font License), dan ikon Material (Apache 2.0).
