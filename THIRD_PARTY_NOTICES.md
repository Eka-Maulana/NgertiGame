# Lisensi pihak ketiga

NgertiGame berlisensi [GNU GPL v3.0](LICENSE). Aplikasi Android (APK) juga membawa komponen dari pihak lain berikut. Setiap komponen tetap memakai lisensinya sendiri.

## Dibawa di dalam APK

| Komponen | Versi | Lisensi | Sumber |
|---|---|---|---|
| Python (lewat Chaquopy) | 3.11 | PSF License 2.0 | https://www.python.org |
| Chaquopy (runtime Python Android) | 16.1.0 | MIT | https://github.com/chaquo/chaquopy |
| Kotlin standard library | 2.0.21 | Apache 2.0 | https://kotlinlang.org |
| AndroidX (activity, core, core-splashscreen, webkit) | lihat `android/app/build.gradle.kts` | Apache 2.0 | https://developer.android.com/jetpack/androidx |
| apksig (tanda tangan APK) | 8.7.3 | Apache 2.0 | https://android.googlesource.com/platform/tools/apksig |
| Bouncy Castle (bcprov, bcpkix) | 1.79 | MIT (Bouncy Castle Licence) | https://www.bouncycastle.org |
| UnityPy | disertakan di `android/app/src/main/python/UnityPy` | MIT, © 2019-2026 K0lb3 | https://github.com/K0lb3/UnityPy |
| Profil pola huruf dari langdetect (diringkas menjadi `penerjemah_bagian/bahasa_pola_huruf.py`) | 1.0.9 | Apache 2.0, © 2010-2014 Cybozu Labs, © 2014-2015 Michal Danilak | https://github.com/Mimino666/langdetect |
| tpk_ar | disertakan di `android/app/src/main/python/tpk_ar` | MIT, © 2026 K0lb3 | https://github.com/K0lb3 |
| brotli, brotli-decompressor, alloc-no-stdlib, alloc-stdlib (di inti Rust `ngerti_core`) | 8.0 / 5.0 / 2.0 / 0.2 | BSD-3-Clause atau MIT, © Dropbox Inc. | https://github.com/dropbox/rust-brotli |
| fenriir (di inti Rust `ngerti_core`) | 1.0.0 | WTFPL; sebagian port dari UberWolf & WolfSave (MIT, © Sinflower) | https://github.com/RPG-Maker-Translation-Tools/fenriir |
| aes, cipher, crypto-common, inout, cpufeatures, generic-array, typenum (di inti Rust `ngerti_core`, Pencari Kunci) | 0.8 / 0.4 / 0.1 / 0.1 / 0.2 / 0.14 / 1.x | MIT atau Apache-2.0, © RustCrypto Developers (typenum: © Paho Lurie-Gregg & Andre Bogus) | https://github.com/RustCrypto/block-ciphers |
| lz4_flex (di inti Rust `ngerti_core`: Inject Unity ukuran sama, arsip Wolf) | 0.14 | MIT, © Pascal Seitz & kontributor | https://github.com/PSeitz/lz4_flex |
| oozextract (di inti Rust `ngerti_core`: membuka kompresi Oodle di game Unreal) | 0.5.8 | MIT, © lvlvllvlvllvlvl & kontributor; port dari [ooz](https://github.com/powzix/ooz) | https://github.com/lvlvllvlvllvlvl/oozextract |
| oxc_parser, oxc_ast, oxc_ast_visit, oxc_allocator, oxc_span dan pendukungnya (di inti Rust `ngerti_core`: membaca kode plugin RPG Maker) | 0.150 | MIT, © VoidZero Inc. & kontributor | https://github.com/oxc-project/oxc |
| regress (di inti Rust `ngerti_core`: regex beraturan JavaScript) | 0.13 | MIT atau Apache-2.0, © ridiculousfish & kontributor | https://github.com/ridiculousfish/regress |
| icu4x (icu_segmenter, icu_provider, icu_collections, zerovec dan pendukungnya), phf, serde, num-bigint, hashbrown, smallvec, textwrap dan turunannya (dibawa oxc) | lihat `inti/Cargo.lock` | Unicode-3.0 (icu4x), MIT, Apache-2.0, BSL-1.0, atau Zlib | https://crates.io |
| wide, safe_arch, bytemuck, bytes, futures, log, test-log, env_logger, anstyle, memchr, slab, pin-project-lite dan turunannya (dibawa oozextract) | lihat `inti/Cargo.lock` | MIT, Apache-2.0, atau Zlib | https://crates.io |
| requests | terbaru saat build | Apache 2.0 | https://github.com/psf/requests |
| urllib3 | terbaru saat build | MIT | https://github.com/urllib3/urllib3 |
| idna | terbaru saat build | BSD 3-Clause | https://github.com/kjd/idna |
| charset-normalizer | terbaru saat build | MIT | https://github.com/jawah/charset_normalizer |
| certifi | terbaru saat build | MPL 2.0 | https://github.com/certifi/python-certifi |
| Pillow | terbaru saat build | MIT-CMU (HPND) | https://github.com/python-pillow/Pillow |
| attrs | terbaru saat build | MIT | https://github.com/python-attrs/attrs |
| fsspec | terbaru saat build | BSD 3-Clause | https://github.com/fsspec/filesystem_spec |
| FFmpeg | n7.1 | GPL v2+ (dibangun dengan `--enable-gpl` karena x264) | https://github.com/FFmpeg/FFmpeg |
| x264 | cabang `stable` | GPL v2+ | https://code.videolan.org/videolan/x264 |
| LAME (mp3) | 3.100 | LGPL 2.0+ | https://lame.sourceforge.io |
| libogg | v1.3.5 | BSD 3-Clause | https://github.com/xiph/ogg |
| libvorbis | v1.3.7 | BSD 3-Clause | https://github.com/xiph/vorbis |
| Opus | v1.5.2 | BSD 3-Clause | https://github.com/xiph/opus |
| libtheora | v1.2.0 | BSD 3-Clause | https://github.com/xiph/theora |
| libvpx | v1.14.1 | BSD 3-Clause | https://github.com/webmproject/libvpx |
| libimagequant | 2.18.0 | GPL v3+ | https://github.com/ImageOptim/libimagequant |
| LodePNG | cabang utama | zlib | https://github.com/lvandeve/lodepng |
| Plus Jakarta Sans (huruf tampilan) | — | SIL Open Font License 1.1 | https://github.com/tokotype/PlusJakartaSans |
| Pixelify Sans (font piksel "Teks game lebih jelas", dipangkas ke huruf Latin, WOFF2) | — | SIL Open Font License 1.1, © 2021 The Pixelify Sans Project Authors | https://github.com/eifetx/Pixelify-Sans |
| Material Icons (bentuk ikon) | — | Apache 2.0 | https://github.com/google/material-design-icons |

Versi paket Python yang dipasang lewat pip ditentukan saat build. Daftar pastinya bisa dilihat di log GitHub Actions setiap rilis.

## Kode sumber komponen GPL (ffmpeg, x264, libimagequant)

Program `libffmpeg.so` dan `libpngkecil.so` di dalam APK dibangun oleh skrip [`android/alat/bangun_alat.sh`](android/alat/bangun_alat.sh). Skrip ini mengunduh kode sumber versi persis yang tercantum di atas, lalu membangunnya dengan Android NDK. Langkah ini dijalankan GitHub Actions untuk setiap rilis (`.github/workflows/build.yml`, langkah *Bangun ffmpeg + pngkecil*). Kode program penghubung `android/alat/pngkecil.c` ada di repo ini.

Kalau kamu menerima APK dari kami dan butuh salinan kode sumber komponen tersebut, ambil dari tautan di atas sesuai versinya, atau minta lewat [Issues](https://github.com/Eka-Maulana/NgertiGame/issues).

## Teks lisensi

- GPL v3: [LICENSE](LICENSE)
- Apache 2.0: https://www.apache.org/licenses/LICENSE-2.0
- MIT: https://opensource.org/license/mit
- BSD 3-Clause: https://opensource.org/license/bsd-3-clause
- PSF 2.0: https://docs.python.org/3/license.html
- MPL 2.0: https://www.mozilla.org/MPL/2.0/
- LGPL 2.0: https://www.gnu.org/licenses/old-licenses/lgpl-2.0.html
- zlib: https://zlib.net/zlib_license.html
- SIL OFL 1.1: https://openfontlicense.org
