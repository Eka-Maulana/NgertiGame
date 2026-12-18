<div align="center">

<img src="android/app/src/main/assets/web/logo.png" width="96" alt="Logo NgertiGame">

# NgertiGame

**Terjemahkan game ke Bahasa Indonesia dengan AI, langsung dari HP.**
Tambahkan game, tekan satu tombol, lalu mainkan versi terjemahannya. Gratis, tanpa perlu paham kode.

[![Rilis terbaru](https://img.shields.io/github/v/release/Eka-Maulana/NgertiGame?label=versi&color=2f6bea)](https://github.com/Eka-Maulana/NgertiGame/releases/latest)
[![Unduhan](https://img.shields.io/github/downloads/Eka-Maulana/NgertiGame/total?label=unduhan&color=29c08a)](https://github.com/Eka-Maulana/NgertiGame/releases)
![Android](https://img.shields.io/badge/Android-8.0%2B%20·%20HP%20%26%20tablet-29c08a?logo=android&logoColor=white)
![Engine](https://img.shields.io/badge/engine-30%2B%20jenis-9b7bff)
![AI](https://img.shields.io/badge/AI-Gemini%20·%20Groq%20·%20OpenRouter-ffad3b)
[![Lisensi](https://img.shields.io/github/license/Eka-Maulana/NgertiGame?label=lisensi&color=ff6f7d)](LICENSE)

### [⬇ Unduh APK terbaru](https://github.com/Eka-Maulana/NgertiGame/releases/latest)

[Panduan pemula (PDF)](docs/Panduan_Pemula_NgertiGame.pdf) · [Dokumentasi lengkap](DOKUMENTASI.md) · [Riwayat versi](DOKUMENTASI.md#18-riwayat-versi) · [Ikut berkontribusi](CONTRIBUTING.md) · [English](#english)

<br>

<img src="docs/gambar/game.png" width="24%" alt="Tab Game: lanjutkan & perpustakaan"> <img src="docs/gambar/ruang.png" width="24%" alt="Layar game dengan tab Terjemah, Periksa, Gambar, Hasil"> <img src="docs/gambar/gambar.png" width="24%" alt="Cek & edit tulisan di gambar"> <img src="docs/gambar/aktivitas.png" width="24%" alt="Tab Aktivitas dan bilah proses mini">

<sub>Tampilan aplikasi dengan contoh data. Nama game di gambar adalah fiktif.</sub>

</div>

---

## Versi 1.3.6e

Gamepad yang bisa kamu atur sendiri, menu game gabungan, dan terjemahan Unity yang lebih rapi.

| | |
|---|---|
| 🕹 **Gamepad kustom (RPG Maker MV/MZ)** | Pilih D-Pad atau analog, atur transparansi dan ukuran, lalu buat tombol sendiri yang meniru tombol keyboard PC. Berlaku di APK dan di Uji main. |
| 🎮 **Menu game gabungan** | Menu ringan dan menu cheat jadi satu menu berlogo NgertiGame. Tombolnya bisa disembunyikan dan tetap bisa dibuka lagi. |
| 🧩 **Unity lebih rapi** | Kalimat dikumpulkan ke file Kumpulan (±300 baris), huruf Korea dan aksara lain ikut diterjemahkan, nama tipe program seperti `UnityEngine.Object` dan teks bawaan seperti `New Text` tidak lagi diterjemahkan. |
| 🛡 **Sintaks dijaga dua lapis** | Unity, Godot, GameMaker, Unreal dan VN biner: baris kode tidak dikirim ke AI, dan dicek lagi saat Inject. |
| 📝 **Editor teks** | Daftar file bisa disaring (belum dicentang, belum 100%, sudah dicentang) dan ada tombol lompat ke file yang belum dicentang. |

## Versi 1.3.6d

Perbaikan untuk 1.3.6c: APK dari game PC kini memakai terjemahanmu, Buka galeri bekerja di lebih banyak game, dan kalimat yang terpecah di Unity dan engine sejenis diterjemahkan utuh.

| | |
|---|---|
| 📦 **Buat APK RPG Maker MV/MZ dan TyranoScript** | APK yang dibangun dari salinan Kecilkan ukuran dulu masih memakai teks bahasa asli. Kini teks, data dan plugin diambil dari hasil Inject terbaru, sedangkan gambar dan audio tetap versi kecil. |
| 🖼️ **Buka galeri** | RPG Maker MV/MZ: switch dari plugin galeri ikut dinyalakan. TyranoScript: flag galeri yang ditulis skenario ikut dibuka. KiriKiri: tombol baru **Buka galeri (Kirikiroid2)** di ruang Mainkan di HP. |
| 🧩 **Kalimat terpecah (Unity, Godot, GameMaker, Unreal, VN biner)** | Satu kalimat yang disimpan game dalam beberapa baris kini dikenali, dan AI menerjemahkannya sebagai satu kalimat yang mengalir. Baris tetap terpisah di editor dan di game, tanpa perlu ekstrak ulang. |

## Versi 1.3.6c

Perbaikan untuk 1.3.6b: bahasa sumber yang kamu atur kini selalu dihormati.

| | |
|---|---|
| 🌐 **Bahasa lain tidak lagi salah tangkap** | Kalimat berbahasa sumber (mis. kalimat Inggris di game Unity dengan bahasa sumber Inggris) yang dulu masuk bagian "Bahasa lain" kini dikeluarkan otomatis saat editor dibuka, lalu ikut diterjemahkan. Tidak perlu Ekstrak ulang. |
| 📦 **Engine VN berbahasa Inggris** | EntisGLS, Escu:de, AGE, NeXAS dan HexenHaus kini ikut mengambil kalimat Inggris/Spanyol bila bahasa sumber diatur ke bahasa itu. |
| 🎮 **Uji main MV/MZ** | Pilihan bahasa sumber "otomatis" kini menebak bahasa dari teks game, jadi teks yang tertangkap saat Uji main tidak salah tersaring. |

## Versi 1.3.6b

Rilis fitur untuk 1.3.6: NgertiGame kini belajar dari game yang sudah kamu terjemahkan.

| | |
|---|---|
| 🗣️ **Gaya bicara per tokoh** | Terjemahan dari kamus dipakai langsung hanya bila tokoh yang bicara sama. Kalimat mirip yang dikirim ke AI kini menyebut siapa tokohnya, jadi kata ganti dan nada tiap tokoh tidak tertukar. |
| ✎ **Belajar dari koreksimu** | Suntingan yang berulang untuk satu tokoh (mis. "saya" jadi "aku") menjadi catatan gaya tokoh itu, lengkap dengan contoh kalimat yang sudah kamu periksa, lalu ikut dikirim ke AI. Penggantian kata yang muncul di beberapa game menjadi aturan umum untuk semua game. Catatannya tampil di Profil tokoh. |
| 📚 **Game satu seri** | Tombol Ambil di Ringkasan cerita & istilah kini membawa istilah, profil tokoh, dan catatan gaya dari game sebelumnya tanpa menimpa isian game baru. Untuk game bernama mirip dengan minimal 2 tokoh yang sama, ini berjalan otomatis. |
| 📊 **Mutu tiap model** | Model yang menerjemahkan tiap baris dicatat. Kartu Ringkasan game menampilkan berapa persen hasil tiap model yang kamu koreksi. |

## Versi 1.3.6

Rilis fitur dan perbaikan untuk 1.3.5.

| | |
|---|---|
| 🧹 **Baris kode tersaring otomatis** | Setelah Ekstrak, baris yang ternyata kode game (nama file, nama variabel, susunan potret Unity, ekspresi skrip, jalur node, dll.) dipindah ke bagian Dilewati, dengan aturan yang disesuaikan untuk tiap engine. |
| ✏️ **Bisa dibatalkan di editor** | Tiap baris tersaring menampilkan alasannya. Tombol **Bukan kode: terjemahkan** mengembalikannya, dan pilihan itu tetap berlaku saat Ekstrak ulang. |
| ⚡ **Ringkasan dan mode ketat lebih cepat** | Mode ketat menguji satu batch dulu, lalu menjalankan hingga 3 batch bersamaan. Ringkasan memakai cuplikan yang lebih padat, dan daftar model dicek bersamaan. |

## Versi 1.3.5

Rilis fitur dan perbaikan untuk 1.3.4.

| | |
|---|---|
| 🔤 **Teks game lebih jelas** | Di Pengaturan, pilih font (asli, sans, atau piksel), perbesar teks sampai 150%, dan tebalkan garis tepi saat Uji main. Untuk RPG Maker MV/MZ dan TyranoScript; bisa juga dipasang ke APK hasil. |
| 🖼️ **Terjemahan gambar untuk game terkemas** | Game NW.js/Electron (package.nw atau app.asar): Terjemahkan tulisan di gambar dan Penjelajah berkas kini membuka isi game di folder `_kerja`, bukan folder PC yang hanya berisi locales dan resources. |
| ✏️ **Editor lebih rapi** | Daftar bagian tampil sebagai kartu dengan bilah progres penuh, dan menandai "selesai diperiksa" tidak lagi membuat daftar berkedip. |
| 🤖 **Aturan penyedia lain** | Model penyedia kompatibel OpenAI (Z.ai, Cloudflare, dll.) diurutkan menurut kualitas terjemahan. GLM di Z.ai tidak berpikir dulu, dan alamat serta batas jawaban Cloudflare dibetulkan otomatis. |

## Versi 1.3.4

Rilis perbaikan untuk 1.3.3.

| | |
|---|---|
| 🎮 **Uji main game MZ jalan lagi** | Uji main dan APK game RPG Maker MZ tidak lagi berhenti dengan error `main.js:138` (`reading 'filename'`). Penyebabnya penyesuaian Android dari aplikasi, bukan terjemahanmu. |
| 🔍 **Cek mutu tidak lagi langsung keluar** | Peringatan tag tidak berpasangan, kode kontrol rusak, dan huruf di luar Shift-JIS kini tampil sebagai kelompok sendiri dengan penjelasan, bukan membuat Cek mutu gagal dibuka. |

## Versi 1.3.3

Rilis perbaikan untuk 1.3.2.

| | |
|---|---|
| 🔄 **Pembaruan aplikasi lebih jujur** | Saat rilis baru sudah terbit tapi APK-nya masih dibangun, aplikasi kini berkata APK sedang disiapkan (bukan "sudah versi terbaru") dan mengecek lagi 15 menit kemudian. Membuka Pembaruan aplikasi juga langsung mengecek ulang. |
| 🧭 **Model Groq dipilih menurut kualitas** | Model Groq di luar daftar pengaturan kini disaring seperti OpenRouter: tanpa sistem agen `compound` (yang memakai pencarian web), model khusus, model di bawah 12B, atau konteks di bawah 16 rb token. Sisanya diurutkan menurut kualitas terjemahan (Kimi K2, gpt-oss-120b, Llama 3.3 70B, Qwen3 32B, dst.). |

## Versi 1.3.2

Rilis perbaikan untuk 1.3.1.

| | |
|---|---|
| ⚙️ **Pilihan di Pengaturan bisa dipilih lagi** | Pilihan di Pengaturan (termasuk pengaturan lanjutan dan APK dari game PC) kadang tidak merespons saat diketuk, karena pengaturannya dimuat sebelum aplikasi siap. Kini pengaturan dimuat setiap kali tab Pengaturan dibuka. |
| 📖 **Panduan aplikasi diperbarui** | Panduan di dalam aplikasi kini menjelaskan fitur 1.3.1: folder `_game`, asisten QA sebelum masuk ke game, **Kompres pelan dan dingin**, pilihan APK dari game PC, Ren'Py 7.4 sampai 8.5, dan bagian baru *Baru di versi 1.3.1*. |

## Versi 1.3.1

Nama baru: **One Click Translate kini bernama NgertiGame**. Folder kerja lama (`OneClickTranslate`) tetap dipakai, dan pembaruan otomatis tetap jalan.

| | |
|---|---|
| 🦀 **Inti Rust (`ngerti_core`)** | Bagian berat dipindah ke Rust: dekripsi & bongkar arsip RGSS, XOR XP3, pindai Unity, zstd/FastLZ Godot, pencarian istilah (Aho-Corasick). Lebih cepat dan hemat memori di HP. Bila pustaka tidak ada, Python dipakai dengan hasil yang sama. |
| 🧱 **Garis hitam tileset hilang** | APK dari game PC (RPG Maker MV/MZ) kini membawa perbaikan render PixiJS: piksel dibulatkan, mode *tajam* (pixel-art) atau *halus* (ilustrasi HD). Kompres media tidak lagi mengubah piksel tileset/karakter. |
| 🎮 **Gamepad virtual & layar penuh** | Pemain memilih sendiri di dalam game: D-Pad 4/8 arah atau analog, transparansi, ukuran, dan tombol buatan sendiri yang meniru tombol keyboard PC (Shift, Ctrl, Enter, A sampai Z, F1 sampai F12, dan lain-lain), tanpa keyboard virtual yang menutupi layar. Gamepad yang sama ada di Uji main. Mode layar sentuh penuh dengan lari otomatis, mode *stretch* memenuhi layar, dan satu menu game opsional: buka galeri, tambah gold, tampilkan & batasi FPS (30/60), atur kontroler, serta cheat untuk MV/MZ. |
| 🩺 **Asisten QA sebelum Inject** | Kode `\N[1]`/`\V[1]` yang rusak jadi `[1]` dipulihkan otomatis. Teks menu kepanjangan, yang belum diterjemahkan, dan istilah tidak konsisten dicatat di `laporan_qa.json`. Audit gaya bahasa AI (opsional) menyarankan perbaikan sapaan/kalimat kaku sesuai tokoh, dan editor punya tombol *Pulihkan kode otomatis*. |
| 🧩 **Atlas & sprite sheet** | Gambar berisi banyak tombol/label kecil dipecah per potongan (dari metadata `.atlas`/`.json`/`.plist` atau bagian transparan), dibaca AI dalam lembar kontak yang diperbesar, lalu tulisan baru digambar tepat di potongannya. |
| 💾 **Alat uji save** | Ubah gold, nyalakan switch, pindah peta pada save RPG Maker MV/MZ dan XP/VX/Ace (tanpa Ruby), buka galeri CG/adegan KiriKiri (`datasu.ksd`), atau aktifkan console Ren'Py. Save asli dicadangkan dulu. |
| 🧹 **Kelola proyek & ruang** | Daftar proyek dengan ukuran, progres, dan status terbengkalai. Bersihkan file sementara dalam satu ketukan. Proses besar dicegah bila ruang tidak cukup. |
| 🌡️ **Tidak bikin HP panas** | Video MP4 dikompres chip media HP (MediaCodec), gambar dikuantisasi tanpa program luar, file kecil & audio hemat dilewati, ffmpeg dibatasi 2 thread. Kompres berhenti sebentar saat HP terlalu panas, dan ada pilihan **Kompres pelan dan dingin** (1 proses dengan jeda antar file). Animasi berhenti dan memori dilepas saat aplikasi di latar. |
| 🖼️ **Game web lebih ringan** | Gambar besar RPG Maker MV/MZ & TyranoScript jadi WebP saat kompres (nama berkas tetap). Sampul & pratinjau dimuat dari cache, berkas sementara dikerjakan di memori internal yang lebih cepat. |
| 📜 **Semua kalimat** | Seluruh kalimat game dalam satu daftar yang dimuat per 50 baris, dengan saringan belum/selesai/bermasalah dan pencarian (indeks SQLite `proyek.db`). |
| 👁️ **Pantau switch/variabel** | Saat Uji main, perubahan switch/variabel muncul sebagai notifikasi lengkap dengan event & baris yang mengubahnya. |
| 🧭 **Jalur AI per penyedia** | Gemini, OpenRouter, dan Groq masing-masing diatur sesuai aturannya (cadangan model OpenRouter, provider tanpa penyimpanan data, JSON Groq, hanya balasan selesai normal). Gerbang validasi batch menghentikan proses bila balasan AI rusak beruntun, dan *Cek AI* menilai mutu tiap penyedia. |
| 🧩 **Plugin engine** | Pemutar engine lain diunduh hanya bila dipakai, jadi aplikasi tetap kecil. **EasyRPG** (RPG Maker 2000/2003), **LÖVE**, **templat Godot**, **Unity**, dan **Ren'Py** per versi untuk membuat APK sendiri. **JoiPlay**, **Kirikiroid2**, dan **mkxp-z** bisa dibuka langsung dari layar game. |
| 📲 **Porting game PC ke Android** | Pemeriksa kelayakan (bisa / bersyarat / tidak) lalu pembuat APK untuk **Godot 3/4**, **LÖVE 11**, **Unity Mono**, **Ren'Py** (7.4 sampai 8.5), dan RPG Maker. Templat Unity dan Ren'Py per versi dibuat otomatis oleh GitHub Actions lalu diunduh aplikasi saat Porting, dan log error porting bisa dibaca dengan bantuan AI. Tombol layar bisa diatur posisinya; APK dicek kesiapan HP 16 KB. |
| 🧊 **Lebih ringan & adem** | Log proses digambar bertahap, efek blur dihapus, animasi tidak menggambar ulang layar, dan polling serta notifikasi lebih jarang. HP tidak cepat panas saat menerjemahkan lama. |
| 🔧 **Ekstraksi lebih kuat** | Godot `.res` terkompresi (RSCC), Unity MonoBehaviour tanpa typetree, KiriKiri teks tersamar & XP3 ber-XOR, save Ren'Py `defaultdict`. |
| 📝 **Terjemahan VN & Ren'Py lebih rapi** | Terjemahan VN dibungkus sesuai lebar baris asli game, dan pratinjau editor memakai lebar yang sama dengan Inject. Ren'Py kini ikut menerjemahkan `extend`, pembicara berupa teks, dialog beberapa baris, dan teks UI. Plugin pembungkus baris MV/MZ dikenali, dan teks template di plugin JS ikut diambil. |
| 💾 **Simpan berkala + jurnal** | Hanya bagian yang berubah yang disusun ulang, dan jurnal per batch membuat terjemahan bisa dilanjutkan setelah proses terhenti. |
| 🗂️ **Folder `_game/`** | Game baru disimpan di satu folder `_game/`. Game lama dipindah sekali saat aplikasi dibuka; nama bentrok dan folder yang bukan game dibiarkan, dan semuanya dicatat di `_kerja/pindah_folder_game.log`. |
| ⚡ **Dekoder VN di Rust** | `Scene.pck` Siglus yang dikemas ulang kini sekitar 3x lebih kecil. Arsip AGE, Escu:de, BGI dan gambar TLG dibuka di Rust dengan hasil yang sama persis dengan Python. |
| ✍️ **Tanda tangan v1 jadi pilihan** | APK hasil selalu bertanda tangan v2+v3. Tanda tangan v1 (hanya perlu untuk Android 5 dan 6) kini mati secara bawaan sehingga APK lebih cepat dibuat; nyalakan di **Pengaturan › APK dari game PC › Bisa dipasang di Android 5 dan 6** bila perlu. |
| 🛡️ **Lebih aman** | Path arsip berbahaya (`..`) ditolak, API key disensor dari log, APK diperiksa setelah dibuat (perataan & tanda tangan), log bertingkat dengan ringkasan. |

## Versi 1.2.1

| | |
|---|---|
| 👁 **Uji main mencatat apa yang tampil** | Setiap teks yang muncul saat bermain (RPG Maker MV/MZ) dicatat. Setelah keluar, **Laporan uji main** menunjukkan baris yang sudah kamu lihat, teks yang lolos, teks kepanjangan, huruf yang hilang di font, dan error. |
| 🕳 **Teks lolos ikut diterjemahkan** | Teks buatan plugin/kode game yang tidak terambil saat ekstrak (mis. *"Uangmu 120 G"*) masuk ke bagian **Teks lolos**. Setelah diterjemahkan, teks ini dipasang ke game, termasuk yang angkanya berubah-ubah. |
| 📝 **Ketuk teks → editor** | Saat dialog tampil, ketuk 📝 untuk langsung membuka baris itu di editor atau mengubahnya di tempat. |
| 🎬 **Pratinjau tanpa inject** | Mainkan game asli dengan terjemahan saat ini tanpa mengubah file game. |
| 🧰 **Alat penguji** | Turbo 1×/2×/4×, lewati dialog, teleport ke peta mana pun, tambah uang & barang. |
| 📏 **Kepanjangan & 🔤 huruf hilang** | Teks yang melebihi jendela diberi tanda ❓ di editor. Huruf yang tampil sebagai kotak bisa diganti dengan huruf aman dalam satu ketukan. |
| 👥 **Profil tokoh** | Atur nama, gender, gaya bicara, dan contoh ucapan tiap tokoh. AI memakainya setiap tokoh itu bicara. |
| 💻 **Edit dari PC lewat Wi‑Fi** | Buka editor di browser laptop dengan layar besar dan keyboard. Setiap simpan langsung masuk ke HP. |
| 📊 **Ringkasan game** | Kartu di tab Periksa: persen selesai, baris yang sudah dicek di game, perlu dicek, kode beda, teks lolos. |
| ⚡ **Lebih ringan** | Statistik editor memakai cache, prompt AI disusun agar cache Gemini lebih sering terpakai, dan *Kirim log* mencatat panggilan yang lambat. |

Perbaikan: tombol 🐞 di Uji main kini selalu bisa diketuk di game MV. Sebelumnya tombol ini bisa tertutup layar game.

## Versi 1.2.0

| | |
|---|---|
| ✍️ **Nyaman menerjemahkan sendiri** | Tombol 🌐 Google/DeepL dan ✨ AI per baris di editor, saran kamus, tanda & catatan, cari & ganti. |
| 🐞 **Debug baris kode** | Edit baris "Hati-hati" dengan aman: cek kutip/kode, lalu **Uji baris ini** langsung membuka game di adegan baris itu. |
| 🔄 **Pindah ke versi game baru** | Terjemahan lama dibawa ke versi game yang baru; kalimat yang berubah ditandai untuk dicek. |
| 📊 **Excel & TMX** | Ekspor/impor tabel untuk kerja bersama, kamus dalam format TMX. |
| 💸 **Mode hemat** | Batch Gemini: lebih hemat kuota, hasil diambil belakangan. |

## Versi 1.1.3

| | |
|---|---|
| 🖼️ **Terjemahkan tulisan di gambar, kamu yang cek** | Pilih folder (otomatis atau sendiri, bisa beberapa), AI membaca tulisannya, lalu kamu **cek & edit** terjemahannya dengan pratinjau sebelum gambar dibuat. Gambar dibuat ulang dengan format aslinya, termasuk MV terenkripsi, TLG, dan XYZ. |
| 🈳 **Tulisan Jepang vertikal** | Pilih arah tulisan terjemahan: **Mendatar**, **Diputar** 90°, atau **Menurun** (huruf ditumpuk ke bawah). |
| 📱 **Tampilan baru** | Tiga tab: **Game**, **Aktivitas**, **Pengaturan**. Layar game punya tab **Terjemah · Periksa · Gambar · Hasil**. |
| ⏬ **Bilah proses mini** | Proses yang berjalan bisa ditinggal: tombol kembali mengecilkannya jadi bilah di bawah layar. Semua proses, antrean, dan hasil (APK, patch) ada di tab **Aktivitas**. |
| ✂️ **Ganti gambar/video sendiri** | Lebih suka mengedit sendiri? Lihat [Mengganti gambar & video secara manual](#mengganti-gambar--video-secara-manual). |

## Versi 1.1.2

| | |
|---|---|
| 🎮 **Engine baru** | Unreal Engine 4/5, GameMaker, RPG Maker 2000/2003, Wolf RPG Editor, dan Twine. Game Unreal dari APK pun bisa, dan ringan karena arsip besarnya tidak disalin. |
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

Banyak game bagus, terutama RPG dan visual novel, hanya tersedia dalam bahasa Inggris atau Jepang. **NgertiGame** mengerjakan seluruh proses penerjemahannya:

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
| 🎮 **Game PC jadi aplikasi Android** | Game PC RPG Maker MV/MZ dan TyranoScript dijadikan APK sendiri (ikon & nama game, layar penuh, gamepad virtual dengan tombol PC yang bisa diatur, menu game opsional), tanpa JoiPlay. Lewat **Porting**, game Godot, LÖVE, Unity Mono, Ren'Py, dan RPG Maker 2000/2003 juga bisa dijadikan APK. |
| 🖼️ **Tulisan di gambar** | AI membaca tulisan di gambar judul, menu, dan cerita; kamu cek & edit terjemahannya, lalu gambar dibuat ulang dengan format aslinya. |
| 🎬 **Gambar & video pengganti** | Gambar dan video yang kamu edit sendiri ikut dipasang saat Inject. Ukuran gambar dan format/resolusi video otomatis disamakan dengan aslinya. |
| 🗜️ **Kecilkan ukuran** | Gambar, audio, dan video dikompres (ffmpeg dan pngquant sudah ada di dalam aplikasi) agar game PC lebih ringan dimainkan di HP. |
| 🔁 **Lanjut kapan saja** | Kalau dihentikan atau kuota AI habis, proses dilanjutkan dari posisi terakhir. Kalimat yang sudah selesai tidak dikirim ulang. |
| 📤 **Ekspor & patch** | Pindahkan pekerjaan ke HP lain, atau buat patch kecil berisi hanya file yang diterjemahkan untuk dibagikan ke teman. |

<div align="center">
<img src="docs/gambar/tablet.png" width="80%" alt="Tampilan di tablet mendatar">
<br><sub>Tampilan di tablet mendatar: menu di samping, isi melebar.</sub>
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

1. Unduh APK dari halaman [**Releases**](https://github.com/Eka-Maulana/NgertiGame/releases/latest), lalu pasang. Butuh Android 8.0 atau lebih baru.
   - `NgertiGame-x.y.z-arm64.apk`: untuk hampir semua HP (ARM 64-bit). Pilih ini bila ragu.
   - `NgertiGame-x.y.z-arm32.apk`: hanya untuk HP lama 32-bit (bila yang arm64 menolak dipasang).
   - Setelah terpasang, versi baru bisa diunduh dan dipasang langsung dari aplikasi (**Pengaturan › Pembaruan aplikasi**); file yang cocok untuk HP-mu dipilih otomatis.
   > **Muncul "Pemindaian aplikasi disarankan" dari Google Play Protect?** Tekan **Pindai aplikasi**, tunggu beberapa detik, lalu pemasangan berlanjut. Ini normal untuk aplikasi yang dipasang dari luar Play Store, dan bisa muncul lagi di setiap versi baru. Jangan pilih *Jangan instal apk*.
   >
   > **Pindah dari versi 1.0.8 atau lebih lama?** Mulai versi 1.0.8b aplikasi memakai kunci tanda tangan baru, jadi tidak bisa dipasang di atas versi lama. Hapus dulu aplikasi lamanya (game, terjemahan, dan API key di folder `NgertiGame` tidak ikut terhapus; bila folder kerja pernah kamu ganti, pilih lagi foldernya), lalu pasang versi baru. Pembaruan berikutnya bisa dipasang di atasnya seperti biasa.
2. Buka aplikasi dan izinkan **akses semua file**. Game disimpan di folder `NgertiGame/_game/` di memori HP. Game dari versi lama dipindah ke sana sekali secara otomatis (catatannya di `_kerja/pindah_folder_game.log`).
3. Buka **Pengaturan**, lalu tempel API key (lihat tabel di atas).
4. Buka tab **Game**, tekan **＋**, lalu pilih APK, ZIP, atau folder game.
5. Ketuk game tersebut, lalu tekan **⚡ Terjemahkan otomatis**. Selesai!
6. Ada tulisan di gambar? Buka tab **Gambar** di layar game, lalu **Terjemahkan tulisan di gambar**.

Baru pertama kali? Ikuti [**Panduan pemula bergambar (PDF)**](docs/Panduan_Pemula_NgertiGame.pdf). Panduan yang sama juga ada di dalam aplikasi.

### 💻 Termux / Linux / Windows

```bash
pip install -r requirements.txt # wajib (requests)
pip install UnityPy             # hanya untuk game Unity (lihat requirements-opsional.txt)
python penerjemah.py            # menu interaktif
python penerjemah.py --game NamaGame --aksi semua    # tanpa menu
```

Taruh `penerjemah.py`, folder `penerjemah_bagian/`, dan `editor.html` di satu folder. Folder game boleh ditaruh di sampingnya atau di subfolder `_game/`; keduanya dibaca. Kebutuhan Python ada di `requirements.txt` (wajib) dan `requirements-opsional.txt` (Pillow, UnityPy, zstandard; per fitur). Kebutuhan tambahan per engine (Ruby, ffmpeg, apksigner) dijelaskan di [bagian 1 dokumentasi](DOKUMENTASI.md#1-pemasangan-termux--linux--windows).

## Mengganti gambar & video secara manual

Lebih suka mengedit gambar atau video sendiri (mis. di aplikasi edit foto)? Ada dua cara.

### Cara 1 (paling mudah): lewat Penjelajah berkas

1. Layar game › tab **Gambar** › **Penjelajah berkas game**, lalu buka gambarnya.
2. **Simpan / bagikan**: gambar disimpan sebagai PNG biasa (juga gambar terenkripsi MV/MZ, TLG, XYZ).
3. Edit di aplikasi lain, simpan sebagai **PNG** atau **JPG**.
4. Buka lagi gambar yang sama di Penjelajah › **Ganti dengan suntinganku**, pilih hasil editmu. Ukuran disamakan, lalu diubah kembali ke format game (termasuk enkripsinya).
5. Jalankan **Masukkan ke game** (langkah 3). Untuk game APK, lanjut **Buat APK**.

### Cara 2: taruh sendiri di folder `gambar/`

Taruh file hasil editmu di:

```
NgertiGame/_kerja/<NamaGame>/gambar/
```

(buat folder `gambar` bila belum ada; alamat folder `_kerja/<NamaGame>` bisa dilihat di menu **⋮ › Folder game ini** › *Folder terjemahan*).

| Aturan | Keterangan |
|---|---|
| **Jalur** | Sama persis dengan letaknya di game, dihitung dari folder utama game (sama seperti yang tampil di Penjelajah berkas). Contoh: `gambar/img/pictures/Judul.png`, `gambar/game/gui/main_menu.png`. Bila nama filenya hanya ada satu di game, cukup `gambar/Judul.png`. |
| **Nama & format gambar** | Nama dan ekstensinya **sama dengan file aslinya**, isinya juga format yang sama (`.png` → PNG, `.jpg` → JPG, `.webp` → WebP). PNG yang tidak standar diubah otomatis ke PNG RGB/RGBA. |
| **Ukuran gambar** | Boleh berbeda. PNG/JPG/WebP disamakan otomatis dengan ukuran asli (bawaan: diberi bingkai transparan agar tidak melar; bisa diganti di pengaturan `gambar_ukuran`: pad / crop / resize / otomatis / mati). |
| **Format khusus** | Gambar terenkripsi MV/MZ (`.rpgmvp`, `.png_`), TLG, XYZ: **pakai Cara 1**, karena file di folder `gambar/` disalin apa adanya. |
| **Ren'Py (.rpa)** | Taruh dengan jalur di dalam arsip, diawali `game/`, mis. `gambar/game/gui/logo.png`. Ren'Py memakai file lepas lebih dulu daripada isi arsip. |
| **RPG Maker XP/VX/Ace** | Arsip `.rgss3a` dibongkar saat game disiapkan, jadi pakai jalur biasa, mis. `gambar/Graphics/Titles/Title.png`. |
| **Video** | mp4, webm, ogv, mkv, mov, avi, m4v, wmv, mpg, flv, 3gp. Cukup **nama yang sama** (ekstensi bebas): `gambar/movies/Opening.mp4` mengganti `Opening.webm` dan `Opening.mp4` sekaligus. Format, kodek, dan resolusinya disamakan otomatis dengan video asli. |

Setelah itu jalankan **Masukkan ke game** (langkah 3). File asli selalu dicadangkan, jadi bisa dibatalkan lewat **⋮ › Pulihkan**. Gambar dari fitur *Terjemahkan tulisan di gambar* juga disimpan di folder ini. Bila salah satunya kamu ganti dengan versimu sendiri, fitur itu **tidak akan menimpa atau menghapusnya**; hapus file itu bila ingin dibuat ulang oleh aplikasi.

Rincian teknis: [DOKUMENTASI bagian 1](DOKUMENTASI.md#1-pemasangan-termux--linux--windows) (*Gambar & video pengganti*) dan [bagian 16](DOKUMENTASI.md#16-penjelajah-berkas-game-menu-16).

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

File asli selalu dicadangkan sebelum diubah, dan setiap file diperiksa ulang setelah terjemahan dimasukkan. File yang gagal diperiksa otomatis dikembalikan ke asli. Kamu juga bisa membatalkan semuanya lewat menu **⋮ › Pulihkan** di layar game.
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
| [`penerjemah_bagian/`](penerjemah_bagian) | Isi `penerjemah.py`, satu berkas per engine atau per fitur. Selalu dibawa bersama `penerjemah.py`. |
| [`requirements.txt`](requirements.txt), [`requirements-opsional.txt`](requirements-opsional.txt) | Kebutuhan Python untuk Termux/PC: wajib (`requests`) dan opsional per fitur (Pillow, UnityPy, zstandard). |
| [`editor.html`](editor.html) | Editor terjemahan (dipakai di aplikasi, bisa juga dibuka di browser) |
| [`android/`](android) | Aplikasi Android: Kotlin + WebView, Python lewat Chaquopy |
| [`inti/`](inti) | Inti Rust `ngerti_core` (arsip, dekripsi, pindai biner, kompresi, pencarian istilah), dipanggil dari Python lewat C ABI |
| [`DOKUMENTASI.md`](DOKUMENTASI.md) | Panduan teknis lengkap: semua menu, format file, pengaturan, dan riwayat versi |
| [`CONTRIBUTING.md`](CONTRIBUTING.md) | Cara ikut membantu: menyiapkan lingkungan, build APK sendiri, tes, peta kode |
| [`tests/`](tests) | Uji regresi otomatis untuk semua engine |
| [`templat/unity_kosong/`](templat/unity_kosong) | Proyek Unity kosong + pencatat log untuk alur GitHub Actions **Templat Unity** (templat Porting per versi) |
| [`templat/bangun_renpy.sh`](templat/bangun_renpy.sh), [`templat/versi_ndk.sh`](templat/versi_ndk.sh) | Pembangun templat Ren'Py (RAPT, headless) untuk alur GitHub Actions **Templat Ren'Py**, beserta pembaca versi NDK yang diminta RAPT |
| [`docs/`](docs) | Panduan pemula (PDF) dan gambar |

APK dibangun otomatis oleh GitHub Actions setiap ada perubahan. Rilis dibuat dari tag `v*`.

## Sumber terbuka

NgertiGame adalah perangkat lunak **sumber terbuka** berlisensi [GNU GPL v3.0](LICENSE). Siapa pun boleh memakai, mempelajari, mengubah, dan membagikannya (termasuk APK-nya), asalkan kode sumbernya ikut dibagikan dengan lisensi yang sama.

- 🙌 **Mau membantu?** Baca [CONTRIBUTING.md](CONTRIBUTING.md). Laporan bug, permintaan engine, ide fitur, perbaikan dokumentasi, semuanya diterima.
- 🐞 **Lapor masalah** lewat [Issues](https://github.com/Eka-Maulana/NgertiGame/issues/new/choose). Lampirkan ZIP dari *Pengaturan › Kirim log*.
- 🔒 **Celah keamanan** dilaporkan secara pribadi, lihat [SECURITY.md](SECURITY.md).
- 🛡️ **Privasi**: tanpa server, iklan, atau pelacak. Rinciannya di [PRIVASI.md](PRIVASI.md).
- 🤝 [Kode Etik](CODE_OF_CONDUCT.md) · 📜 [Lisensi pihak ketiga](THIRD_PARTY_NOTICES.md)

## Catatan

- Gunakan untuk game yang kamu miliki secara sah. Hormati hak cipta pembuat game sebelum membagikan hasil terjemahan; patch terjemahan lebih aman dibagikan daripada game utuh.
- **Lisensi**: [GNU GPL v3.0](LICENSE). Kamu boleh memakai, mengubah, dan membagikan program ini (termasuk APK-nya), asalkan kode sumbernya ikut dibagikan dengan lisensi yang sama.
- Komponen pihak ketiga (ffmpeg, x264, libimagequant, Chaquopy/Python, UnityPy, Bouncy Castle, AndroidX, huruf Plus Jakarta Sans, ikon Material, dll.) memakai lisensinya masing-masing. Daftar lengkapnya ada di [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) dan di aplikasi (*Pengaturan › Lisensi sumber terbuka*).
- **Merek dagang**: RPG Maker, Unity, Unreal Engine, Godot, Ren'Py, TyranoScript, KiriKiri, GameMaker, Wolf RPG Editor, Gemini, Groq, OpenRouter, dan nama lain yang disebut di sini adalah milik pemiliknya masing-masing. Proyek ini tidak berafiliasi dengan, disponsori, atau didukung oleh mereka.

---

<a id="english"></a>
## English

**NgertiGame** is a free, open-source (GPL-3.0) tool that translates games into **Indonesian** (or English) using AI, directly on an Android phone, or from Termux/PC with `penerjemah.py`.

- Supports 30+ engines: RPG Maker XP/VX/Ace/MV/MZ/2000/2003, Ren'Py, TyranoScript, KiriKiri, Unity, Godot, Unreal, GameMaker, Wolf RPG, Twine, and many Japanese visual-novel engines.
- Workflow: **extract** text → **translate** with Gemini, Groq, OpenRouter, or any OpenAI-compatible API (free tiers work) → **inject** back into the game, with backups and one-tap restore. Games from APKs are repacked and signed automatically.
- Heavy work (archive decryption/extraction, binary scanning, zstd/FastLZ, glossary matching) runs in a small Rust core (`inti/`, C ABI via ctypes) with an identical pure-Python fallback.
- Built-in editor, glossary, translation memory, quality checks, in-app play-testing (MV/MZ, TyranoScript), image text translation (Gemini Vision), and media compression for Android.
- Porting PC games to standalone Android APKs: RPG Maker MV/MZ and TyranoScript (with a customizable virtual gamepad that maps on-screen buttons to PC keys, and an optional in-game menu), plus Godot 3/4, LÖVE 11, Unity Mono and Ren'Py using per-version templates built by GitHub Actions.

The app UI and documentation are in Indonesian, but contributions in English are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md) (code map, build, tests), [SECURITY.md](SECURITY.md), and [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Please only translate games you legally own, and respect the original creators' rights when sharing translations (patches are preferred over full games).
