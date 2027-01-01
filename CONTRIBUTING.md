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
pip install -r requirements.txt pillow   # wajib (pillow untuk tes gambar)
pip install -r requirements-opsional.txt # opsional: UnityPy, zstandard
python penerjemah.py                 # menu teks
```

Beberapa fitur butuh alat tambahan, misalnya kompres media butuh ffmpeg. RPG Maker XP/VX/Ace dibaca dengan Python (`rgss_python`), tanpa Ruby. Lihat [DOKUMENTASI.md](DOKUMENTASI.md) bagian 1.

### Aplikasi Android

Butuh JDK 17, Android SDK (compileSdk 35), dan Gradle 8.x. Plugin Chaquopy mengunduh Python 3.11 sendiri.

```bash
gradle -p android assembleRelease    # atau assembleDebug
```

- `penerjemah.py`, `penerjemah_bagian/`, dan `editor.html` disalin otomatis dari akar repo saat build. Jangan buat salinannya di folder `android/`.
- Tanpa variabel `KUNCI_FILE`/`KUNCI_PASS`, APK ditandatangani dengan **kunci debug**. APK ini bisa dipasang untuk uji, tetapi tidak bisa memperbarui APK rilis resmi (kunci berbeda).
- `ffmpeg` dan `pngkecil` (fitur Kecilkan ukuran) dibangun terpisah dengan Android NDK: `bash android/alat/bangun_alat.sh arm64-v8a android/alat/_hasil/arm64-v8a`, lalu taruh hasilnya di `android/app/src/main/jniLibs/<abi>/` seperti langkah *Taruh alat di jniLibs* di `.github/workflows/build.yml`. Tanpa langkah ini aplikasi tetap jalan; hanya fitur kompres yang tidak tersedia.
- Inti Rust (`inti/`, opsional): `cd inti && cargo test --release && cargo build --release`. `penerjemah.py` menemukan `inti/target/release/libngerti_core.so` sendiri. Untuk Android: `bash inti/bangun_android.sh arm64-v8a` (butuh NDK), lalu taruh `libngerti_core.so` di `jniLibs/<abi>/`. Tanpa pustaka ini semua fitur tetap jalan lewat Python.
- Untuk mencoba tampilan tanpa HP, buka `android/app/src/main/assets/web/index.html` lewat server lokal dengan objek `window.OCT` tiruan. Tampilan memanggil Python hanya lewat `OCT.panggil(nama, argsJson)`.

## Menjalankan tes

```bash
python tests/jalankan.py              # semua: engine, mutu, AI tiruan, gambar, penjelajah, lanjut (Rust/arsip/save/QA), editor
python tests/tes_editor.py /tmp/uji   # satu tes saja (folder kerja kosong)
```

`tests/buat_sampel.py` membuat game sintetis untuk semua engine, jadi tes tidak butuh file game asli. GitHub Actions menjalankan tes ini di setiap push, dan APK hanya dibangun bila tes lulus. **Tambahkan tes untuk setiap perbaikan bug atau fitur baru**, terutama untuk ekstrak/inject.

## Peta kode

| Berkas | Isi |
|---|---|
| `penerjemah.py` | Titik masuk: versi, folder kerja, lalu memuat semua berkas `penerjemah_bagian/` berurutan. Bisa dijalankan sendiri (menu teks) atau diimpor aplikasi. |
| `penerjemah_bagian/` | Seluruh mesin, satu berkas per engine atau fitur: deteksi engine, ekstrak, AI, inject, kamus, APK, kompres, penjelajah. |
| `requirements.txt`, `requirements-opsional.txt` | Kebutuhan Python: wajib (`requests`) dan opsional per fitur (Pillow, UnityPy, zstandard). |
| `editor.html` | Editor terjemahan (satu file, tanpa dependensi). Dipakai di PC, di aplikasi, dan lewat *Edit dari PC*. |
| `android/app/src/main/python/app_api.py` | Jembatan tampilan ⇄ `penerjemah.py`. Semua fungsi yang boleh dipanggil tampilan ada di `_BOLEH`. Yang berjalan di latar ada di `_BOLEH_LATAR`. |
| `android/app/src/main/assets/web/index.html` | Tampilan aplikasi (satu halaman). `panduan.html`: panduan pemula. |
| `android/app/src/main/java/com/oneclick/translate/` | Kotlin: `MainActivity` (WebView), `Jembatan` (objek `OCT`), `Layanan` (proses latar + notifikasi), `UjiMain` (Uji main), `Penanda` (tanda tangan APK). |
| `android/pembungkus/` | Pembungkus game HTML5 menjadi APK (fitur *APK dari game PC*). |
| `android/alat/` | `pngkecil.c` dan skrip build ffmpeg. |
| `inti/` | Inti Rust `ngerti_core` (C ABI): `arsip.rs` (RGSS), `biner.rs` (XOR, pindai Unity), `kompresi.rs` (zstd, FastLZ), `glosarium.rs` (Aho-Corasick), `js.rs` (kode plugin JavaScript). Setiap fungsi wajib punya padanan Python yang hasilnya identik (`tests/tes_lanjut.py`, `tests/tes_inti_js.py`). |
| `tests/` | Uji regresi. |
| `templat/bangun_renpy.sh` | Membangun templat APK Ren'Py per versi dengan RAPT (headless); dipakai alur `.github/workflows/templat-renpy.yml`. |
| `templat/gradle/cermin_maven.gradle` | Init script Gradle: Maven Central lewat cermin Google, dipakai `bangun_renpy.sh` selama build. |

Mesin penerjemah (±30.000 baris) dipecah di folder `penerjemah_bagian/`, satu berkas per engine atau fitur. `penerjemah.py` hanya berisi versi, folder kerja, dan daftar `BAGIAN`, lalu menjalankan berkas-berkas itu **berurutan di namespace `penerjemah` sendiri**. Akibatnya:

- Nama dari berkas sebelumnya langsung bisa dipakai tanpa `import`, sama seperti saat semuanya masih satu berkas. Editor atau linter bisa menandai nama itu "tidak dikenal"; itu wajar.
- Urutan di `BAGIAN` penting: berkas yang memakai nama saat dimuat (misalnya `VN_ENGINE` di `daftar_engine_vn.py`) harus ada sesudah berkas yang membuat nama itu.
- `P.nama = ...` dari luar (tes, `app_api.py`) tetap berlaku untuk semua berkas, karena semuanya memakai satu namespace.
- Impor `penerjemah`, jangan berkas di `penerjemah_bagian/`.

| Berkas di `penerjemah_bagian/` | Isi |
|---|---|
| `pengaturan`, `utilitas` | `DEFAULT` (semua pengaturan dan nilai bawaannya), baca/tulis berkas |
| `proyek` | `class Proyek`: folder kerja `_kerja/<game>/`, cadangan, pemulihan |
| `kemasan_arsip` | arsip RGSS, `package.nw`, `app.asar` |
| `deteksi_engine` | `deteksi_game()` |
| `pengaman_inject` | `tag_sama()`: kode game di terjemahan wajib sama dengan aslinya |
| `tyrano`, `rpgm_mv_mz`, `rpgm_xp_vx_ace`, `rgss_python`, `rpgm_2000_2003`, `wolf_rpg` | ekstrak/inject per engine (`rgss_python` = RPG Maker XP/VX/Ace tanpa Ruby) |
| `ai` | Gemini/Groq/OpenRouter, banyak key, kuota, cooldown |
| `penerjemahan` | `terjemah()`: batch, prompt, konteks tokoh, istilah |
| `renpy`, `kirikiri`, `vn_umum`, `vn_*`, `vn_twine` | engine VN (`vn_umum` berisi fungsi bersama); daftar di `daftar_engine_vn` (`VN_ENGINE`) |
| `unreal`, `gamemaker`, `teks_terstruktur`, `godot`, `unity` | engine lain |
| `apk` | bongkar/kemas APK, *APK dari game PC*, debug & **Uji main** (`peta_uji`, `proses_sesi_uji`, teks lolos) |
| `plugin_runtime` | pemutar/templat engine tambahan yang diunduh saat dipakai |
| `porting` | porting game PC ke Android: pemeriksa kelayakan, APK LÖVE/Godot/Unity, templat Unity per versi, pembaca log error, tombol layar & tata letaknya |
| `kompres` | gambar/audio/video |
| `kamus`, `istilah_mutu`, `ekspor_impor`, `penyimpanan` | memori terjemahan, glosarium, cek mutu, patch, ruang penyimpanan |
| `editor_lanjut`, `mesin_non_ai` | statistik, cari & ganti, Google/DeepL |
| `tampilan`, `cek_ai` | progress bar, cek key & kuota AI |
| `gambar_pengganti`, `teks_di_gambar` | gambar pengganti, Gemini Vision |
| `analisis_awal`, `kotak_dialog_rpgm`, `tinjau` | ringkasan cerita, profil tokoh, ukuran kotak dialog, `tinjau.json` |
| `teks_per_bagian` | `_kerja/<game>/teks/*.json` |
| `aksi_utama`, `qa_lokal`, `save_helper` | `aksi_ekstrak`, `aksi_inject`, pulihkan, laporan QA, alat save |
| `menu`, `penjelajah` | menu teks, penjelajah berkas |

### Menambah engine baru (visual novel)

1. Buat berkas `penerjemah_bagian/vn_xx.py` dan tambahkan `"vn_xx"` ke `BAGIAN` di `penerjemah.py`, sebelum `daftar_engine_vn`. Di berkas itu tulis tiga fungsi: `xx_cek(folder)` mengenali game, `xx_ekstrak(pr)` mengembalikan daftar entri `{"file", "path", "original", "translation": "", "kind"}`, dan `xx_inject(pr, entries, lap)` menulis terjemahan kembali.
2. Buat pola kode `KODE_XX`, yaitu regex untuk kode/tag yang tidak boleh diubah AI.
3. Daftarkan di `VN_ENGINE` dan di `NAMA_MESIN`.
   Engine bisa diberi **pembaca wadah** untuk Asisten perbaikan di `penerjemah_bagian/asisten_engine.py` (`_WADAH_ENGINE`): fungsi yang melaporkan tempat teks yang belum diambil beserta setelan `asisten_*` yang mengambilnya. Resep baru wajib punya kasus di `tests/sim_asisten_kasus.py`; ukur dengan `python tests/sim_asisten.py /tmp/sim semua --rinci`.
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
