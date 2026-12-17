# Ikut berkontribusi

Terima kasih sudah mau membantu NgertiGame! Kontribusi apa pun diterima: laporan bug, ide fitur, perbaikan terjemahan antarmuka, dukungan engine baru, sampai perbaikan dokumentasi.

Dengan mengirim kontribusi, kamu setuju kontribusimu dirilis dengan lisensi [GNU GPL v3.0](LICENSE), sama seperti proyek ini. Harap patuhi [Kode Etik](CODE_OF_CONDUCT.md).

## Cara cepat membantu tanpa menulis kode

- **Laporkan bug**: buka [Issues](https://github.com/Eka-Maulana/NgertiGame/issues/new/choose) dan pilih *Laporan bug*. Lampirkan ZIP dari **Pengaturan › Kirim log** (API key otomatis disensor).
- **Minta engine baru**: pilih *Permintaan engine*. Sebutkan nama game, engine (bila tahu), dan daftar file/folder di dalam game.
- **Uji rilis**: setiap push ke repo membangun APK uji di tab [Actions](https://github.com/Eka-Maulana/NgertiGame/actions) (artefak `NgertiGame-…-uji.N`). Coba, lalu laporkan hasilnya.

Jangan unggah file game yang berhak cipta. Cukup sebutkan nama dan potongan kecil yang perlu (mis. satu file data atau tangkapan layar).

## Menyiapkan lingkungan

### Program utama (`penerjemah.py`): Termux, Linux, Windows, macOS

```bash
git clone https://github.com/Eka-Maulana/NgertiGame.git
cd NgertiGame
pip install requests pillow          # wajib
pip install UnityPy                  # opsional: game Unity
python penerjemah.py                 # menu teks
```

Beberapa engine butuh alat tambahan. RPG Maker XP/VX/Ace butuh Ruby, dan kompres media butuh ffmpeg. Lihat [DOKUMENTASI.md](DOKUMENTASI.md) bagian 1.

### Aplikasi Android

Butuh JDK 17, Android SDK (compileSdk 35), dan Gradle 8.x. Plugin Chaquopy mengunduh Python 3.11 sendiri.

```bash
gradle -p android assembleRelease    # atau assembleDebug
```

- `penerjemah.py` dan `editor.html` disalin otomatis dari akar repo saat build. Jangan buat salinannya di folder `android/`.
- Tanpa variabel `KUNCI_FILE`/`KUNCI_PASS`, APK ditandatangani dengan **kunci debug**. APK ini bisa dipasang untuk uji, tetapi tidak bisa memperbarui APK rilis resmi (kunci berbeda).
- `ffmpeg` dan `pngkecil` (fitur Kecilkan ukuran) dibangun terpisah dengan Android NDK: `bash android/alat/bangun_alat.sh arm64-v8a android/alat/_hasil/arm64-v8a`, lalu taruh hasilnya di `android/app/src/main/jniLibs/<abi>/` seperti langkah *Taruh alat di jniLibs* di `.github/workflows/build.yml`. Tanpa langkah ini aplikasi tetap jalan; hanya fitur kompres yang tidak tersedia.
- Inti Rust (`inti/`, opsional): `cd inti && cargo test --release && cargo build --release`. `penerjemah.py` menemukan `inti/target/release/libngerti_core.so` sendiri. Untuk Android: `bash inti/bangun_android.sh arm64-v8a` (butuh NDK), lalu taruh `libngerti_core.so` di `jniLibs/<abi>/`. Tanpa pustaka ini semua fitur tetap jalan lewat Python.
- Untuk mencoba tampilan tanpa HP, buka `android/app/src/main/assets/web/index.html` lewat server lokal dengan objek `window.OCT` tiruan. Tampilan memanggil Python hanya lewat `OCT.panggil(nama, argsJson)`.

## Menjalankan tes

```bash
python tests/jalankan.py              # semua: engine, mutu, gambar, penjelajah, lanjut (Rust/arsip/save/QA), editor
python tests/tes_editor.py /tmp/uji   # satu tes saja (folder kerja kosong)
```

`tests/buat_sampel.py` membuat game sintetis untuk semua engine, jadi tes tidak butuh file game asli. GitHub Actions menjalankan tes ini di setiap push, dan APK hanya dibangun bila tes lulus. **Tambahkan tes untuk setiap perbaikan bug atau fitur baru**, terutama untuk ekstrak/inject.

## Peta kode

| Berkas | Isi |
|---|---|
| `penerjemah.py` | Seluruh mesin: deteksi engine, ekstrak, AI, inject, kamus, APK, kompres, penjelajah. Bisa dijalankan sendiri (menu teks) atau diimpor aplikasi. |
| `editor.html` | Editor terjemahan (satu file, tanpa dependensi). Dipakai di PC, di aplikasi, dan lewat *Edit dari PC*. |
| `android/app/src/main/python/app_api.py` | Jembatan tampilan ⇄ `penerjemah.py`. Semua fungsi yang boleh dipanggil tampilan ada di `_BOLEH`. Yang berjalan di latar ada di `_BOLEH_LATAR`. |
| `android/app/src/main/assets/web/index.html` | Tampilan aplikasi (satu halaman). `panduan.html`: panduan pemula. |
| `android/app/src/main/java/com/oneclick/translate/` | Kotlin: `MainActivity` (WebView), `Jembatan` (objek `OCT`), `Layanan` (proses latar + notifikasi), `UjiMain` (Uji main), `Penanda` (tanda tangan APK). |
| `android/pembungkus/` | Pembungkus game HTML5 menjadi APK (fitur *APK dari game PC*). |
| `android/alat/` | `pngkecil.c` dan skrip build ffmpeg. |
| `inti/` | Inti Rust `ngerti_core` (C ABI): `arsip.rs` (RGSS), `biner.rs` (XOR, pindai Unity), `kompresi.rs` (zstd, FastLZ), `glosarium.rs` (Aho-Corasick). Setiap fungsi wajib punya padanan Python yang hasilnya identik (`tests/tes_lanjut.py`). |
| `tests/` | Uji regresi. |

`penerjemah.py` cukup besar (±25.000 baris). Isinya dibagi dengan judul `# ====` dan bisa dicari dengan judul ini:

| Judul bagian | Isi |
|---|---|
| `PENGATURAN`, `UTILITAS` | `DEFAULT` (semua pengaturan dan nilai bawaannya), baca/tulis berkas |
| `CADANGAN FILE ASLI` | `class Proyek`: folder kerja `_kerja/<game>/`, cadangan, pemulihan |
| `DETEKSI ENGINE` | `deteksi_game()` |
| `PENGAMAN UMUM SAAT INJECT` | `tag_sama()`: kode game di terjemahan wajib sama dengan aslinya |
| `TYRANOSCRIPT`, `RPG MAKER MV / MZ`, `RPG MAKER XP / VX / VX ACE` | ekstrak/inject per engine |
| `LAPISAN AI` | Gemini/Groq/OpenRouter, banyak key, kuota, cooldown |
| `PENERJEMAHAN` | `terjemah()`: batch, prompt, konteks tokoh, istilah |
| `REN'PY`, `KIRIKIRI`, `ENGINE VISUAL NOVEL TAMBAHAN` | engine VN; daftar di `VN_ENGINE` |
| `UNREAL`, `GAMEMAKER`, `GODOT`, `UNITY` | engine lain |
| `APK` | bongkar/kemas APK, *APK dari game PC*, debug & **Uji main** (`peta_uji`, `proses_sesi_uji`, teks lolos) |
| `KOMPRES UNTUK ANDROID` | gambar/audio/video |
| `KAMUS v2`, `ISTILAH`, `EKSPOR / IMPOR` | memori terjemahan, glosarium, cek mutu, patch |
| `ALAT EDITOR LANJUT`, `MESIN TERJEMAHAN NON-AI` | statistik, cari & ganti, Google/DeepL |
| `GAMBAR`, `TEKS DI GAMBAR` | gambar pengganti, Gemini Vision |
| `ANALISIS AWAL` | ringkasan cerita, profil tokoh |
| `PENYIMPANAN TEKS PER BAGIAN` | `_kerja/<game>/teks/*.json` |
| `AKSI UTAMA` | `aksi_ekstrak`, `aksi_inject`, pulihkan |
| `MENU`, `PENJELAJAH FILE GAME` | menu teks, penjelajah berkas |

### Menambah engine baru (visual novel)

1. Tulis tiga fungsi: `xx_cek(folder)` mengenali game, `xx_ekstrak(pr)` mengembalikan daftar entri `{"file", "path", "original", "translation": "", "kind"}`, dan `xx_inject(pr, entries, lap)` menulis terjemahan kembali.
2. Buat pola kode `KODE_XX`, yaitu regex untuk kode/tag yang tidak boleh diubah AI.
3. Daftarkan di `VN_ENGINE` dan di `NAMA_MESIN`.
4. Tambahkan pembuat game sintetis di `tests/buat_sampel.py`, supaya `tests/jalankan.py` menguji ekstrak → inject dua kali.

## Aturan menulis kode

- **Bahasa**: nama fungsi, variabel, komentar, dan pesan untuk pengguna memakai **bahasa Indonesia** yang sederhana. Pengguna aplikasi ini kebanyakan pemula.
- Python 3.9+ (aplikasi memakai 3.11). Hindari dependensi baru. Kalau terpaksa, pastikan ada versi murni Python atau dukungan Chaquopy.
- Jangan pernah mengubah file game asli tanpa cadangan. Pakai `pr.cadangkan()` / `pr.catat_baru()` supaya **Pulihkan** tetap bekerja.
- Pekerjaan berat di aplikasi harus berjalan di latar (`_BOLEH_LATAR` / `octLatar`), jangan membekukan tampilan.
- Tampilan: tanpa framework, tanpa CDN. Semua berkas harus bisa dibuka tanpa internet.
- Jangan pernah menyimpan API key, kunci tanda tangan, atau file game di repo.

## Mengirim perubahan

1. *Fork* repo, buat branch dari branch utama (`main`).
2. Buat perubahan kecil dan terfokus, satu topik per PR.
3. Jalankan `python tests/jalankan.py` sampai `LULUS`.
4. Perbarui dokumentasi bila perilaku berubah: `DOKUMENTASI.md`, dan `panduan.html` bila menyangkut pengguna aplikasi.
5. Buka *Pull Request* dan isi templatnya.

## Rilis (khusus pengelola)

1. Naikkan `android/VERSI` dan `VERSI` di `penerjemah.py`, tulis riwayat di `DOKUMENTASI.md` bagian 18 dan bagian "Segera di versi …" di README.
2. Buat tag `vX.Y.Z`. GitHub Actions membangun APK bertanda tangan resmi dan membuat rilis.
