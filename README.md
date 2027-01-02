<div align="center">

<img src="android/app/src/main/assets/web/logo.png" width="96" alt="Logo NgertiGame">

# NgertiGame

**Terjemahkan game ke Bahasa Indonesia dengan AI, langsung dari HP.**
Tambahkan game, tekan satu tombol, lalu mainkan versi terjemahannya. Gratis, tanpa perlu paham kode.

[![Rilis terbaru](https://img.shields.io/github/v/release/Eka-Maulana/NgertiGame?label=versi&color=2f6bea)](https://github.com/Eka-Maulana/NgertiGame/releases/latest)
[![Unduhan](https://img.shields.io/github/downloads/Eka-Maulana/NgertiGame/total?label=unduhan&color=29c08a)](https://github.com/Eka-Maulana/NgertiGame/releases)
![Android](https://img.shields.io/badge/Android-8.0%2B%20·%20HP%20%26%20tablet-29c08a?logo=android&logoColor=white)
![Engine](https://img.shields.io/badge/engine-30%2B%20jenis-9b7bff)
![AI](https://img.shields.io/badge/AI-Gemini%20·%20Groq%20·%20OpenRouter%20·%20DeepL-ffad3b)
[![Lisensi](https://img.shields.io/github/license/Eka-Maulana/NgertiGame?label=lisensi&color=ff6f7d)](LICENSE)

### [⬇ Unduh APK terbaru](https://github.com/Eka-Maulana/NgertiGame/releases/latest)

[Panduan pemula (PDF)](docs/Panduan_Pemula_NgertiGame.pdf) · [Dokumentasi lengkap](DOKUMENTASI.md) · [Riwayat versi](DOKUMENTASI.md#18-riwayat-versi) · [Ikut berkontribusi](CONTRIBUTING.md) · [English](#english)

<br>

<img src="docs/gambar/game.png" width="24%" alt="Tab Game: lanjutkan & perpustakaan"> <img src="docs/gambar/ruang.png" width="24%" alt="Layar game dengan tab Terjemah, Periksa, Gambar, Hasil"> <img src="docs/gambar/gambar.png" width="24%" alt="Cek & edit tulisan di gambar"> <img src="docs/gambar/aktivitas.png" width="24%" alt="Tab Aktivitas dan bilah proses mini">

<sub>Tampilan aplikasi dengan contoh data. Nama game di gambar adalah fiktif.</sub>

</div>

---

## ✨ Baru di 1.4.5

- 🌐 **Terjemahan lebih rapi**: bila bahasa asal dipilih, kalimat berbahasa lain tidak ikut tercampur di penerjemah, editor, QC dan Poles. Dialog berkurung `<<…>>` tidak lagi disangka kode game.
- 💬 **Kalimat pas di kotak dialog**: kalimat kepanjangan dibungkus atau dipecah mengikuti lebar kotak di lebih banyak engine.
- 🔎 **QC dan Cek mutu**: QC bisa dijalankan ulang tanpa menerjemahkan dari awal, model pengecek bisa dipilih, dan kalimat yang sudah dibetulkan langsung hilang dari daftar.
- 🪄 **Asisten perbaikan**: ikon mengambang yang memberi tahu tahap yang hasilnya mencurigakan beserta sebabnya.
- 🔋 **Lebih ringan dan hemat kuota**: *Lanjutkan* tidak mengulang Ambil teks, permintaan AI yang sia-sia dikurangi, dan *Kecilkan ukuran* punya mode Cepat.
- 🧩 **Pembacaan teks lebih lengkap** di RPG Maker, Ren'Py, TyranoScript, KiriKiri, GameMaker, Twine, Wolf RPG dan VN Jepang.
- 📱 **Tampilan baru** untuk layar proses dan Pengaturan; menu bawah terlihat lagi di HP dengan WebView lama; game yang berserakan bisa dipindah ke `_game` sekali ketuk.
- 🧪 **Unity, Unreal Engine dan Godot diberi label Eksperimental**: pembacaannya sudah bertambah, tetapi kekurangannya masih banyak.

<details>
<summary><b>Baru di 1.4.4</b></summary>

- 🗂 **File bahasa CSV**: game RPG Maker MZ/MV yang dialognya hanya kunci seperti `\T[w1_con_1083]` (plugin Chimaki_Lang) kini bisa diterjemahkan. Kalimatnya diambil dari file `csv/*.csv`, dan terjemahan tampil apa pun bahasa yang dipilih di game.
- 🗣 **Suara tokoh di APK porting**: plugin yang mencari daftar suara di folder `audio/voice` kini menemukan isinya di HP.
- 🗺 **Peta satu gambar yang sangat besar** tidak lagi gelap di Uji main dan APK: gambar yang melebihi batas GPU HP diperkecil saat dimuat.

</details>

<details>
<summary><b>Baru di 1.4.3</b></summary>

- 📱 **Menu dalam game muat di layar**: di game hasil porting, menu NgertiGame tidak lagi lebih tinggi dari layar (misalnya HP landscape). Isinya bisa digulir dan tombol **Tutup** selalu terlihat. Panel *Atur kontroler* juga. Buat ulang APK game-nya agar perbaikan ini ikut.

</details>

<details>
<summary><b>Baru di 1.4.2b</b></summary>

- 📲 **Porting langsung dari file asli**: tidak perlu Ambil teks atau terjemahan dulu. Game yang dikunci pembuatnya tetap bisa dijadikan APK, termasuk yang terbungkus `package.nw`, `app.nw`, `app.asar` atau satu `.exe` NW.js.
- 🧹 **Sisa nama tokoh dibersihkan**: tulisan seperti `Enomoto | 「…」` di kotak dialog dibuang saat terjemah, Poles dan Inject.
- 📖 **README dan panduan pemula** (juga PDF) diperbarui: mode terjemahan, Poles, mesin Google/DeepL, dan catatan masalah dari dalam game.

</details>

<details>
<summary><b>Baru di 1.4.2</b></summary>

- ⚡ **Terjemahkan otomatis lebih lengkap**: istilah dicatat, ringkasan cerita dibuat, istilah diterjemahkan dan dikunci, baru kemudian menerjemahkan. Langkah yang sudah ada dilewati.
- 🔒 **Istilah wajib dijaga**: istilah "tetap seperti aslinya" tidak diterjemahkan, termasuk oleh Google/DeepL dan Poles; daftar istilah bisa dipilih, disamakan dan dihapus sekaligus.
- 🌍 **Bahasa sumber**: bila dipilih, kalimat berbahasa lain dibiarkan apa adanya.
- 🪄 **Poles lebih andal**: selesai sekali jalan, bisa dilanjutkan, jarang kena limit, dan menjaga sapaan -san/-chan/Mr./Ms.
- 🖼 **Editor gambar per folder** dengan warna huruf, latar dan ukuran tulisan.
- 📦 **Game HTML5 terkemas** (app.nw, package.nw, app.asar) dikenali; APK-nya ramping, ikon dari .exe, nama file Jepang aman.
- 🎮 **APK TyranoScript** tidak lagi berlayar hitam, bisa menyimpan, menampilkan video latar, dan Buka galeri membuka replay TyranoBuilder.
- 🛠 **Lainnya**: Ren'Py tidak melewatkan kalimat, patch KiriKiri membawa gambar pengganti, gamepad layar Artemis, key DeepL bisa dihapus, log proses ringkas.

</details>

[Semua riwayat versi →](DOKUMENTASI.md#18-riwayat-versi)

## Cara kerjanya

```mermaid
flowchart LR
    A["📦 Game<br><sub>APK · ZIP · folder</sub>"] --> B["🔍 Ambil teks"]
    B --> B2["📚 Istilah & ringkasan<br><sub>dikunci sebelum menerjemahkan</sub>"]
    B2 --> C["🤖 Terjemahkan<br><sub>Gemini · Groq · OpenRouter</sub>"]
    C --> D["✍️ Periksa<br><sub>editor & cek mutu</sub>"]
    D --> E["🎮 Masukkan ke game"]
    E --> F["📱 APK siap pasang"]
```

Aplikasi mengenali jenis game sendiri. Dialog, pilihan, nama tokoh, menu dan item diambil. Nama dan istilah penting dicatat dan dikunci lebih dulu, lalu kalimat diterjemahkan AI dengan menjaga kode warna dan variabel, dan dimasukkan kembali. Kamu tidak perlu paham pemrograman.

## Fitur unggulan

| | |
|---|---|
| ⚡ **Satu ketukan** | *Terjemahkan otomatis* menjalankan semua langkah di latar belakang: ambil teks → catat istilah → ringkasan cerita & tokoh → istilah diterjemahkan dan dikunci → terjemahkan → masukkan. Ringkasan dan istilah yang sudah ada dilewati. Kemajuannya tampil di notifikasi. |
| 🧠 **Terjemahan yang nyambung** | AI membaca ringkasan cerita, pembicara dan kalimat sekitar, lalu belajar dari koreksimu per tokoh. |
| 🎚 **Mode terjemahan** | Pilih Cepat, Seimbang, Teliti atau Hemat kuota; Google Translate dan DeepL bisa membantu kalimat pendek supaya kuota AI awet. |
| 🔎 **Cek kualitas otomatis** | AI pengecek membaca hasil per bab dan hanya menerjemahkan ulang baris yang salah, dengan bar progres. |
| 🪄 **Poles terjemahan** | Rapikan salah ketik, kalimat janggal dan istilah yang tidak konsisten, termasuk game yang sudah berbahasa Indonesia. |
| 📚 **Istilah & kamus** | Nama tokoh, tempat dan jurus selalu sama. Istilah yang dikunci tidak diubah oleh AI, Google/DeepL maupun Poles, dan bisa dibagi ke game satu seri. |
| ✍️ **Editor & cek mutu** | Betulkan hasil AI per kalimat dengan pratinjau kotak dialog; kalimat mencurigakan dikumpulkan per kelompok. |
| 🛡️ **Aman** | File asli dicadangkan, kode game dijaga, dan setiap Inject bisa dibatalkan. |
| 📱 **APK masuk, APK keluar** | Game Android dibongkar, diterjemahkan, dikemas dan ditandatangani ulang. |
| 🎮 **Game PC jadi APK** | RPG Maker MV/MZ dan TyranoScript (juga yang terkemas `package.nw`, `app.nw`, `app.asar`) jadi aplikasi sendiri dengan gamepad kustom, ikon dari `.exe` dan tombol **Kirim catatan masalah** di menu game; Godot, LÖVE, Ren'Py dan RPG Maker 2000/2003 lewat **Porting**, lengkap dengan panel ATUR (Godot, LÖVE) atau menu Buka galeri (Ren'Py). |
| 🚀 **Mode lancar** | Game hasil porting menyesuaikan beban gambar dengan HP: layar 120 Hz tidak boros, dan di HP ringan efek, resolusi, lalu FPS diturunkan bertahap tanpa memperlambat game. Paling lengkap di RPG Maker MV/MZ. |
| 🛟 **Game macet / crash?** | APK hasil NgertiGame menulis log crash/macet sendiri ke `Download/NgertiGame` (tanpa adb). Satu tombol membaca log itu, memperbaiki penyebabnya (ukuran bundle, teks yang dipakai sebagai kunci, baris rusak), lalu memasukkan dan mengemas ulang. Bundle Unity hasil Inject dibuat berukuran sama persis dengan aslinya. |
| 🔑 **Pencari Kunci** | Cari dan uji kunci enkripsi game semua engine (RPG Maker, Ren'Py termasuk header RPA yang diubah, Unity XOR/byte sampah, KiriKiri, Siglus, CatSystem2, dll.); mode mendalam memecah kunci AES-256 Godot dan Unreal dari exe. Tidak membobol DRM. |
| 🖼️ **Tulisan di gambar** | AI membaca dan menggambar ulang tulisan di judul, menu dan gambar cerita. |
| 🗜️ **Kecilkan ukuran** | Gambar, audio dan video dikompres agar game PC ringan di HP. |
| 🔁 **Lanjut kapan saja** | Kuota habis atau proses dihentikan? Lanjutkan dari posisi terakhir. |

<div align="center">
<img src="docs/gambar/tablet.png" width="80%" alt="Tampilan di tablet mendatar">
</div>

## Engine yang didukung

| Kelompok | Engine |
|---|---|
| **RPG** | RPG Maker XP · VX · VX Ace · MV · MZ · 2000/2003 · Wolf RPG Editor |
| **Visual novel** | Ren'Py · TyranoScript · KiriKiri (KAG, `.scn`) |
| **Engine umum** | GameMaker · Twine |
| **VN Jepang** | NScripter · Artemis · BGI/Ethornell · WillPlus · Siglus · CatSystem2 · Yu-Ris · FVP · Circus · Silky's · QLIE · Majiro · Softpal · AGE · Escu:de · Itufuru · EntisGLS · NeXAS · HexenHaus |
| 🧪 **Eksperimental** | Unity (Mono & IL2CPP) · Godot 3 & 4 · Unreal Engine 4/5 (`.locres`) |

> [!WARNING]
> **Unity, Unreal Engine dan Godot masih eksperimental.** Kekurangannya masih banyak: sebagian kalimat bisa terlewat, dan sebagian game bisa gagal dijalankan sesudah diterjemahkan. Periksa hasilnya di editor dan coba mainkan dulu. File asli selalu dicadangkan, jadi bisa dipulihkan.

Semuanya bisa dari **folder game PC** maupun **APK Android**. Di Unity, Godot, GameMaker, Unreal dan VN Jepang berformat biner, kalimat tersimpan bercampur dengan kode game, jadi hasilnya perlu diperiksa di editor dan dicoba main dulu. Aplikasi mengingatkan hal ini sebelum menerjemahkan.

## Mulai cepat

1. Unduh dan pasang APK dari [**Releases**](https://github.com/Eka-Maulana/NgertiGame/releases/latest) (Android 8.0+). Pilih `arm64` bila ragu, `arm32` hanya untuk HP lama.
2. Izinkan **akses semua file**. Game disimpan di `NgertiGame/_game/`.
3. Di **Pengaturan**, tempel satu API key gratis:
   - [Google Gemini](https://aistudio.google.com/apikey) (disarankan)
   - [Groq](https://console.groq.com/keys) (cepat)
   - [OpenRouter](https://openrouter.ai/settings/keys) (puluhan model gratis)

   Google Translate atau key DeepL boleh ditambahkan di **Pengaturan › Mesin terjemahan** untuk membantu kalimat pendek.
4. Tab **Game** › **＋** › pilih APK, ZIP atau folder game.
5. Ketuk gamenya, lalu **⚡ Terjemahkan otomatis**. Selesai!

Mode **Seimbang** (bawaan) sudah cocok untuk kebanyakan game. Mode lain (**Cepat**, **Teliti**, **Hemat kuota**) bisa dipilih di **Pengaturan › Mode terjemahan**. Untuk game yang sudah berbahasa Indonesia, pilih **Indonesia** di **Pengaturan › Gaya terjemahan › Bahasa sumber**, lalu pakai **Poles terjemahan**.

Bila kuota satu penyedia habis, aplikasi pindah sendiri ke key, model atau penyedia lain. Key hanya disimpan di HP-mu. Baru pertama kali? Ikuti [**panduan pemula bergambar (PDF)**](docs/Panduan_Pemula_NgertiGame.pdf); panduan yang sama ada di dalam aplikasi, dan versi baru bisa dipasang dari **Pengaturan › Pembaruan aplikasi**.

<div align="center">
<img src="docs/gambar/ai.png" width="30%" alt="Pengaturan API key"> <img src="docs/gambar/onb.png" width="30%" alt="Panduan saat pertama dibuka">
</div>

<details>
<summary><b>💻 Termux / Linux / Windows</b></summary>

```bash
pip install -r requirements.txt   # wajib (requests)
pip install UnityPy               # hanya untuk game Unity
python penerjemah.py              # menu interaktif
python penerjemah.py --game NamaGame --aksi semua
```

Taruh `penerjemah.py`, folder `penerjemah_bagian/` dan `editor.html` di satu folder. Kebutuhan per engine (ffmpeg, apksigner) ada di [bagian 1 dokumentasi](DOKUMENTASI.md#1-pemasangan-termux--linux--windows).
</details>

## Pertanyaan umum

<details>
<summary><b>Apakah benar-benar gratis?</b></summary>

Ya. Aplikasinya gratis, dan ketiga penyedia AI punya kuota gratis harian. Game besar bisa butuh lebih dari sehari; proses berhenti dengan aman dan bisa dilanjutkan.
</details>

<details>
<summary><b>Play Protect meminta memindai aplikasi. Bahaya?</b></summary>

Tidak. Itu normal untuk APK dari luar Play Store. Tekan **Pindai aplikasi** lalu pemasangan berlanjut. APK di Releases dibangun otomatis oleh GitHub Actions dari kode di repo ini.
</details>

<details>
<summary><b>Bagaimana kalau hasilnya merusak game?</b></summary>

File asli selalu dicadangkan, dan file yang gagal diperiksa dikembalikan otomatis. Semua bisa dibatalkan lewat **⋮ › Pulihkan** di layar game.
</details>

<details>
<summary><b>APK hasil terjemahan tidak mau terpasang?</b></summary>

Tanda tangannya berbeda dari game asli. Hapus dulu game aslinya (cadangkan save bila perlu), lalu pasang APK hasil.
</details>

<details>
<summary><b>APK game PC berlayar hitam atau ada yang tidak jalan?</b></summary>

Di dalam game, buka menu NgertiGame (ketuk tombol kecil berlogo NgertiGame), tekan **Kirim catatan masalah**, lalu kirim berkasnya lewat [Lapor masalah](https://github.com/Eka-Maulana/NgertiGame/issues/new/choose). Untuk masalah di aplikasinya sendiri, pakai **Pengaturan › Kirim log** (API key tidak ikut).
</details>

<details>
<summary><b>Bagaimana menghapus API key?</b></summary>

Key Gemini, Groq dan OpenRouter dihapus dengan ikon tempat sampah di sebelah key. Key DeepL dan Google Cloud dihapus di **Pengaturan › Mesin terjemahan** dengan tombol **Hapus key**.
</details>

<details>
<summary><b>Mau mengganti gambar atau video sendiri?</b></summary>

Buka tab **Gambar** › **Penjelajah berkas game**, simpan gambarnya, edit di aplikasi lain, lalu **Ganti dengan suntinganku**. Bisa juga taruh file di `_kerja/<NamaGame>/gambar/` dengan jalur yang sama seperti di game. Rinciannya di [bagian 16 dokumentasi](DOKUMENTASI.md#16-penjelajah-berkas-game-menu-16).
</details>

<details>
<summary><b>Pindah dari versi 1.0.8 atau lebih lama?</b></summary>

Versi 1.0.8b ke atas memakai kunci tanda tangan baru. Hapus aplikasi lama dulu (folder `NgertiGame` berisi game dan key tidak ikut terhapus), lalu pasang versi baru.
</details>

## Isi repositori

| Berkas | Isi |
|---|---|
| [`penerjemah.py`](penerjemah.py) + [`penerjemah_bagian/`](penerjemah_bagian) | Mesin penerjemah: deteksi engine, ambil teks, AI, Inject |
| [`editor.html`](editor.html) | Editor terjemahan (di aplikasi atau di browser) |
| [`android/`](android) | Aplikasi Android: Kotlin + WebView, Python lewat Chaquopy |
| [`inti/`](inti) | Inti Rust `ngerti_core` untuk arsip, pindai biner dan kompresi |
| [`tests/`](tests) | Uji regresi semua engine |
| [`DOKUMENTASI.md`](DOKUMENTASI.md) | Panduan teknis lengkap dan riwayat versi |

## Sumber terbuka

Berlisensi [GNU GPL v3.0](LICENSE): boleh dipakai, diubah dan dibagikan asalkan kode sumbernya ikut dibagikan. Tanpa server, iklan, atau pelacak ([PRIVASI.md](PRIVASI.md)).

🙌 [Ikut membantu](CONTRIBUTING.md) · 🐞 [Lapor masalah](https://github.com/Eka-Maulana/NgertiGame/issues/new/choose) · 🔒 [Keamanan](SECURITY.md) · 🤝 [Kode Etik](CODE_OF_CONDUCT.md) · 📜 [Lisensi pihak ketiga](THIRD_PARTY_NOTICES.md)

> Gunakan untuk game yang kamu miliki secara sah, dan hormati hak cipta pembuatnya; patch terjemahan lebih aman dibagikan daripada game utuh. RPG Maker, Unity, Unreal Engine, Godot, Ren'Py, TyranoScript, KiriKiri, GameMaker, Gemini, Groq, OpenRouter dan nama lain adalah merek milik pemiliknya; proyek ini tidak berafiliasi dengan mereka.

---

<a id="english"></a>
## English

**NgertiGame** is a free, open-source (GPL-3.0) tool that translates games into **Indonesian** (or English) using AI, directly on an Android phone, or from Termux/PC with `penerjemah.py`.

- Supports 30+ engines: RPG Maker XP/VX/Ace/MV/MZ/2000/2003, Ren'Py, TyranoScript, KiriKiri, GameMaker, Wolf RPG, Twine, and many Japanese visual-novel engines. **Unity, Unreal Engine and Godot support is experimental**: expect missed lines, and some games may fail to run after translation.
- Workflow: **extract** text → collect and lock glossary terms with a story summary → **translate** with Gemini, Groq, OpenRouter, or any OpenAI-compatible API (free tiers work), optionally helped by Google Translate or DeepL → **inject** back into the game, with backups and one-tap restore. Games from APKs are repacked and signed automatically.
- Translation modes (Fast, Balanced, Thorough, Quota saver), an automatic AI quality check that re-translates only flagged lines, and a polish-only pass for text that is already in Indonesian.
- Heavy work (archive decryption/extraction, binary scanning, zstd/FastLZ, glossary matching) runs in a small Rust core (`inti/`, C ABI via ctypes) with an identical pure-Python fallback.
- Built-in editor, glossary, translation memory, quality checks, in-app play-testing (MV/MZ, TyranoScript), image text translation (Gemini Vision), and media compression for Android.
- Porting PC games to standalone Android APKs: RPG Maker MV/MZ and TyranoScript, including packaged NW.js/Electron games (`package.nw`, `app.nw`, `app.asar`) with the icon taken from the `.exe` and an in-game "send problem log" button (with a customizable virtual gamepad that maps on-screen buttons to PC keys, and an optional in-game menu), plus Godot 3/4 and LÖVE 11 (with an in-game button editor) and Ren'Py (with a gallery-unlock menu), using per-version templates built by GitHub Actions. Unity and Unreal PC games are not ported.

The app UI and documentation are in Indonesian, but contributions in English are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md) (code map, build, tests), [SECURITY.md](SECURITY.md), and [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Please only translate games you legally own, and respect the original creators' rights when sharing translations (patches are preferred over full games).
