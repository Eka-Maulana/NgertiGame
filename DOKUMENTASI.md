# Penerjemah Game Terpadu — Dokumentasi

Versi program: **2026.12.26-f** (aplikasi Android **NgertiGame** v1.4.4, sebelumnya bernama One Click Translate)
Engine yang didukung: RPG Maker XP / VX / VX Ace / MV / MZ, TyranoScript, Ren'Py, KiriKiri, **Godot**, **Unity**, dan 19 engine visual novel Jepang (lihat bagian 3).
Juga bisa langsung dari berkas **APK / APKS / XAPK** (Android) untuk semua engine di atas.
Penyedia AI: Gemini, Groq, OpenRouter (bawaan), dan penyedia lain yang kompatibel dengan OpenAI. Semua penyedia dipakai untuk semua engine, termasuk RPG Maker.

---

## 1. Pemasangan (Termux / Linux / Windows)

```bash
pkg install python           # RPG Maker XP/VX/VX Ace tidak perlu Ruby lagi
pip install -r requirements.txt   # wajib (requests)
pip install UnityPy          # hanya untuk game Unity
pkg install python-pillow    # hanya untuk fitur gambar (di PC: pip install pillow)
pkg install apksigner openjdk-17    # hanya untuk membuat APK hasil (menu K)
pkg install ffmpeg pngquant optipng # hanya untuk Kompres untuk Android (menu 15)
mkdir ~/penerjemah && cd ~/penerjemah
# taruh penerjemah.py, folder penerjemah_bagian/ dan editor.html di sini, lalu salin FOLDER GAME ke folder yang sama
python penerjemah.py
```

Susunan folder:

```
penerjemah/
├── penerjemah.py
├── penerjemah_bagian/     ← isi program (satu berkas per engine/fitur), wajib ada di samping penerjemah.py
├── editor.html
├── NamaGame/              ← folder game (boleh lebih dari satu)
├── game.apk               ← berkas APK/APKS/XAPK (dicek dulu saat dipilih)
├── game_apk/              ← hasil bongkar APK (dibuat otomatis, berisi apk_info.json)
├── _apk_hasil/            ← APK hasil terjemahan (+ folder OBB bila ada)
├── _kunci/                ← kunci tanda tangan APK (satu untuk semua game, JANGAN dihapus)
├── _android/NamaGame/     ← salinan game yang medianya sudah dikompres
├── _asli/NamaGame/        ← salinan file asli (dibuat otomatis sebelum file diubah)
├── _kerja/kamus_global.json ← kamus antar game (diisi saat Inject, lihat bagian 7)
└── _kerja/NamaGame/       ← semua hasil kerja untuk game itu
    ├── teks/              ← HASIL EKSTRAK per bagian (lihat bagian 3)
    ├── teks.bak/          ← cadangan teks/ sebelum Ekstrak ulang
    ├── riwayat/           ← titik pulih setiap Inject (lihat bagian 5)
    ├── status_inject.json ← bagian mana yang sedang aktif di game
    ├── istilah.txt        ← istilah wajib (asli = terjemahan)
    ├── gambar/            ← gambar & video pengganti (opsional, lihat di bawah)
    └── video/             ← cache video pengganti yang sudah disesuaikan
```

**Gambar & video pengganti.** Taruh file hasil terjemahanmu di `_kerja/NamaGame/gambar/` dengan jalur yang sama seperti di dalam game (dihitung dari folder utama game, mis. `gambar/movies/Opening.mp4`, `gambar/img/pictures/judul.png`). Bila namanya hanya ada satu di game, cukup `gambar/Opening.mp4`. Isinya dipasang saat **Inject** (file asli dicadangkan ke `_asli/`) dan ikut masuk ke APK saat **Kemas APK**.
- Gambar: ukurannya disamakan dengan aslinya (mode `gambar_ukuran`: pad / crop / resize / otomatis / mati).
- **Aturan file gambar pengganti** (untuk yang mengedit sendiri):
  - **Nama & format sama dengan aslinya**, termasuk ekstensi (`.png` tetap PNG, `.jpg` tetap JPG, `.webp` tetap WebP). PNG yang tidak standar diubah otomatis ke PNG RGB/RGBA.
  - Hanya PNG/JPG/WebP yang disamakan ukurannya; file lain disalin apa adanya. Karena itu gambar **terenkripsi MV/MZ** (`.rpgmvp`, `.png_`), **TLG**, dan **XYZ** jangan ditaruh di sini, tapi pakai **Penjelajah berkas › Ganti dengan suntinganku** (bagian 16): gambar PNG/JPG hasil editmu diubah kembali ke format dan enkripsi aslinya.
  - Urutan pencocokan: jalur yang sama dari folder utama game → nama file yang hanya ada satu di game → bila jalurnya memuat `/` tapi belum ada di game, file baru dibuat di jalur itu.
  - **Ren'Py**: gambar di dalam `.rpa` ditaruh dengan jalur di dalam arsip, diawali `game/` (mis. `gambar/game/gui/main_menu.png`); Ren'Py memakai file lepas lebih dulu daripada isi arsip. **RPG Maker XP/VX/Ace**: arsip `.rgss*a` dibongkar saat disiapkan, jadi pakai jalur biasa (mis. `gambar/Graphics/Titles/Title.png`).
  - Gambar buatan fitur *Terjemahkan tulisan di gambar* juga ada di folder ini. Bila salah satunya kamu ganti sendiri, langkah **Buat** tidak menimpa dan tidak menghapusnya (dikenali dari sidik SHA-1 yang dicatat saat aplikasi menulis file itu). Hapus filenya bila ingin dibuat ulang.
- **Terjemahkan tulisan di gambar (AI)**: menu 13, atau di aplikasi: layar game › tab **Gambar** › **Terjemahkan tulisan di gambar**. Empat langkah:
  1. **Pilih** folder: **Otomatis** (folder judul/gambar cerita/sistem/GUI; karakter, wajah, tileset dilewati) atau **Pilih sendiri**, bisa beberapa folder sekaligus, termasuk folder di dalam arsip RPA/RGSS. Mencentang folder ikut mencentang subfoldernya. Pilihan diingat per game.
  2. **Pindai**: Gemini membaca tulisan tiap gambar dan menerjemahkannya (1 permintaan per gambar). Gambar **belum diubah**. Gambar terenkripsi (MV/MZ) dan format khusus (TLG, XYZ) ikut dibaca. Tidak ada batas jumlah per putaran; bila kuota habis, jalankan lagi dan pemindaian lanjut dari gambar terakhir. Gambar yang sudah dipindai tidak dikirim ulang.
  3. **Cek & edit**: gambar asli dan pratinjau hasil berdampingan. Tiap tulisan bisa diubah terjemahannya, dimatikan (**dibiarkan asli**), dikembalikan ke hasil AI, atau diganti arahnya: **Mendatar**, **Diputar** (tulisan mendatar diputar 90°, dibaca dari atas, untuk kotak sempit tinggi), atau **Menurun** (huruf ditumpuk ke bawah seperti tulisan Jepang). Tulisan asli yang menurun ditandai *asli menurun*. Satu gambar bisa **dilewati** atau **dipindai ulang**. Di Termux: pilih nomor gambar.nomor tulisan (mis. `2.1`), `L2` untuk melewati gambar 2.
  4. **Buat**: gambar ditulis dengan format dan ukuran aslinya (PNG/JPG/WebP/BMP/TLG/XYZ, enkripsi MV dipasang lagi) ke `_kerja/NamaGame/gambar/` dan dipasang saat Inject. Gambar yang dilewati/dimatikan semua tulisannya menghapus pengganti lamanya.
  Tulisan asli dihapus dulu (latar seragam diisi warnanya, latar ramai dikaburkan, latar transparan dikosongkan), lalu terjemahan digambar pas di kotaknya. Font bisa diganti dengan `font_gambar` (jalur file .ttf). Butuh key Gemini. Data langkah ini ada di `_kerja/NamaGame/gambar_edit/wizard.json`.
- Video (mp4, webm, ogv, mkv, mov, avi, m4v, wmv, mpg, flv, 3gp): format, kodek, dan resolusinya **otomatis disamakan dengan video asli** memakai ffmpeg. Nama cukup sama tanpa ekstensi: satu `Opening.mkv` mengganti `Opening.webm` **dan** `Opening.mp4` sekaligus (RPG Maker MV memutar `.mp4` di HP dan `.webm` di PC). Kodek: mp4 → H.264 + AAC, webm → VP8 atau VP9 (mengikuti aslinya) + Vorbis/Opus, ogv → Theora + Vorbis. Bila video asli tanpa suara, hasilnya juga tanpa suara. Rasio layar yang berbeda mengikuti mode `gambar_ukuran` (pad = bingkai hitam, crop = dipotong, resize = dipaksa, mati = resolusi tidak diubah). Hasil ubahan disimpan di `_kerja/NamaGame/video/`, jadi Inject ulang tidak mengubah ulang selama file penggantinya sama.

Pemakaian lewat baris perintah (tanpa menu):

```bash
python penerjemah.py --game NamaGame --aksi ekstrak|terjemah|inject|semua|pulihkan|status|kemas
python penerjemah.py --game game.apk --aksi cek_apk    # halaman cek APK saja
python penerjemah.py --game game.apk --aksi semua      # cek → bongkar → ekstrak → terjemah → inject → kemas
python penerjemah.py --tes ...   # mode uji tanpa internet (terjemahan palsu "(TL) ...")
```

---

## 2. Menu utama

| Menu | Fungsi |
|---|---|
| **1** Ekstrak | Mengambil kalimat dari game ke `_kerja/NamaGame/teks/`. Terjemahan lama selalu **dipertahankan**. |
| **2** Terjemahkan | Mengirim kalimat yang belum diterjemahkan ke AI. Bisa dihentikan kapan saja; progres tersimpan. |
| **3** Inject | Memasukkan terjemahan ke game: **semua bagian** atau **hanya bagian yang dipilih** (lihat bagian 5). |
| **A** | Jalankan 1 → 2 → 3 sekaligus (game dari APK: ditambah Kemas APK). |
| **4** Pulihkan | Batalkan inject terakhir, kembali ke titik riwayat, lepas satu bagian, pulihkan satu file, atau kembalikan semua ke asli. |
| 5 | Pengaturan (API key, mode database, format balasan AI, dan lainnya). |
| 6 | Status dan cek hasil. |
| 7 | Kosongkan terjemahan (mulai ulang). |
| 9 | Kamus: kirim hasil game ini ke kamus global, hapus kontribusi game ini, impor kamus TL_text.py. |
| 10 | Istilah wajib dan periksa mutu. |
| 11 | Cek AI: key, model, sisa kuota. |
| 12 | Tinjau teks berisiko (komentar, script, plugin). |
| 13 | Gambar pengganti (video pengganti juga diambil dari folder `gambar/` saat Inject). |
| 14 | Cek cakupan ekstraksi (RPG Maker XP/VX/VX Ace): kalimat yang belum terambil. |
| **K** | Kemas APK (hanya game dari APK): bangun APK baru + tanda tangan. Lihat bagian 13. |
| **W** | APK dari game PC (RPG Maker MV/MZ, TyranoScript): game HTML5 dijadikan aplikasi Android sendiri. Lihat bagian 13. |
| **E** | Cara memperbaiki terjemahan dengan editor.html (langkah demi langkah). |
| **?** | Panduan singkat untuk pemula (3 langkah dan arti istilah). |
| **15** | Kompres untuk Android: kecilkan gambar/audio/video, dan (di salinan `_android`) buang file khusus PC. Lihat bagian 14. |
| **16** | Penjelajah berkas game: buka gambar/audio/teks berformat khusus game dan isi arsip, simpan ke format umum, atau ganti. Lihat bagian 16. |
| **17** | Alat uji save: ubah gold, switch, variabel, pindah peta pada save RPG Maker MV/MZ & XP/VX/Ace; buka flag galeri KiriKiri (datasu.ksd); aktifkan console Ren'Py. Lihat bagian 19. |
| **18** | Asisten QA lokal: pulihkan kode `\N[x]` rusak dan tulis `laporan_qa.json`. Lihat bagian 19. |

Daftar **Pilih game** menampilkan folder game dan berkas APK yang belum dibongkar. Memilih APK membuka **halaman cek** dulu (bagian 13).

---

## 3. Hasil ekstrak: folder `teks/` (dipecah per bagian)

Mulai versi ini, hasil ekstrak **tidak lagi** berupa satu `translate.json` besar. Hasilnya dipecah menjadi file-file kecil bernama bahasa Indonesia, sehingga jelas isi dan kegunaan setiap file.

### RPG Maker MV / MZ / XP / VX / VX Ace

```
teks/
├── 00_indeks.json                 ← daftar semua bagian + jumlah selesai (jangan diedit)
├── dialog/
│   ├── Map001_Desa_Awal.json      ← dialog per peta (nama peta ikut ditulis)
│   ├── Map002_Hutan.json
│   ├── Event_Umum.json            ← Common Events
│   └── Battle_Troops.json         ← dialog saat battle
├── pilihan.json                   ← pilihan jawaban (Ya/Tidak, dan seterusnya)
├── nama_tokoh.json                ← nama pembicara, Ubah Nama/Julukan/Profil
├── menu_sistem.json               ← istilah menu, perintah, parameter, pesan battle, judul game
├── database/
│   ├── aktor.json  kelas.json  skill.json  item.json
│   ├── senjata.json  armor.json  musuh.json  status.json
├── data_tambahan.json             ← file data custom (Quests.rvdata2, dan sejenisnya)
├── plugin_js.json                 ← teks plugin .js yang aman (MV/MZ)
├── bahasa_lain.json               ← baris yang BUKAN bahasa sumber (dibiarkan apa adanya)
├── dilewati.json                  ← hanya kode, angka, atau simbol ("---", "1F", data biner), dan baris kode game
│                                     menurut saringan per engine (lihat "Saringan baris kode per engine")
└── perlu_tinjau/
    ├── database_dirujuk.json      ← nama/istilah yang DIPAKAI script/plugin (ditahan)
    └── skrip_dan_komentar.json    ← komentar, script, plugin command (dulu tinjau.json)
```

### Tyrano / KiriKiri / Ren'Py

```
teks/
├── dialog/<nama_file_skenario>.json
├── nama_tokoh.json
├── tombol_dan_teks_layar.json     ← glink / ptext / mtext / dialog (Tyrano)
├── pilihan.json                   ← menu pilihan (Ren'Py)
├── bahasa_lain.json  dilewati.json  lainnya.json
```

### Godot / Unity

```
teks/
├── tabel_terjemahan/<nama>.json   ← tabel terjemahan bawaan game (Godot .translation, Unity CSV/I2/StringTable)
├── tampilan_ui.json               ← teks tombol/label di scene (Godot) atau komponen teks (Unity TMP)
├── dialog/<file>.json             ← file dialog JSON/CSV/teks, I2, Unity Localization
├── dialog/<folder>_<aset>_Kumpulan_001.json ← Unity: objek MonoBehaviour dikumpulkan per aset asal (±300 baris per
│                                     file, satu objek tidak dipecah; nama objek jadi sub-judul grup)
├── pilihan.json  nama_tokoh.json
```

### Visual novel: NScripter / Artemis / BGI / WillPlus / Siglus / KiriKiri .scn / CatSystem2 / Yu-Ris / FVP / Circus / Silky / QLIE / Majiro / Softpal / AGE / Escu:de / Itufuru / EntisGLS / NeXAS / HexenHaus

```
teks/
├── dialog/<skrip>.json      ← kalimat dialog & narasi per skrip/scene (urutan asli, pembicara dikenali)
├── pilihan.json             ← opsi pilihan (select / rmenu / menu pilihan)
├── nama_tokoh.json          ← nama tokoh (cukup diterjemahkan sekali, dipakai di semua baris)
├── lainnya.json             ← judul jendela, teks sprite, dll.
```

| Engine | Dibaca dari | Cara inject (file asli tidak pernah diubah langsung) |
|---|---|---|
| NScripter / ONScripter | `nscript.dat` (XOR 0x84) atau `0.txt`… | Skrip ditulis ulang; baris teks berhuruf latin diberi awalan `` ` `` (mode 1-byte); kode `@ \ !w #rrggbb $var` dijaga |
| Artemis | `*.pfs` (pf6/pf8, dekripsi SHA-1) → `.ast` | Arsip patch berikutnya (`root.pfs.001`) berisi skrip baru; mesin memuatnya menimpa arsip lama |
| BGI / Ethornell | `.arc` (PackFile / BURIKO ARC20, kompresi DSC) | String baru ditaruh di ujung skrip dan penunjuknya dialihkan → tidak ada lompatan yang bergeser; arsip dibangun ulang |
| WillPlus / AdvHD | `Rio.arc` dll. (`.ws2`, polos atau diputar 2 bit) atau `.ws2` lepas | Disassembler 3 generasi opcode; teks boleh berubah panjang karena semua alamat lompatan dihitung ulang |
| SiglusEngine | `Scene.pck` (LZSS + XOR, kunci exe opsional) | Kunci exe **dicari otomatis** dari isi Scene.pck (atau tulis ke `siglus_kunci.txt` di folder game: 16 byte hex / teks 暗号); string UTF-16 diganti, Scene.pck dibangun ulang |
| KiriKiri Z `.scn` | `.ks.scn` (PSB, boleh dibungkus `mdf`) di `.xp3` atau lepas | Ikut engine KiriKiri: hasil masuk `patch.xp3` (atau `patch2.xp3` dst. bila game sudah punya patch) bersama `.ks` |
| CatSystem2 | `scene.int` (KIF, polos atau terenkripsi Blowfish) → `.cst` (zlib) | Password arsip **dibaca otomatis** dari resource exe (V_CODE2/KEY_CODE), atau tulis ke `cs2_password.txt` di folder game; `.cst` baru ditaruh di ujung arsip, indeks dienkripsi ulang |
| Yu-Ris | `pac/ysbin.ypf` → `yst*.ybn` (YSTB) | Kunci XOR skrip dicari otomatis; teks boleh berubah panjang (offset argumen digeser), checksum YPF (adler32/murmur2/crc32) dihitung ulang |
| FVP / Favorite | `*.hcb` | Teks `pushstring` diganti; semua alamat lompatan, panggilan, ThreadStart dan alamat awal dihitung ulang |
| Circus (Adv32) | `.mes` lepas (`Advdata/MES`) atau di `Script.pck` | Byte teks −0x20; huruf latin otomatis ditulis sebagai huruf lebar (full-width) agar terbaca mesin; tabel offset diperbarui |
| Silky's / AI6WIN | `MES.ARC` (`.mes`, varian Plus & AI6WIN) | Pesan ditulis ulang, ruby `[漢字]` dijaga sebagai kode, alamat LE/BE dihitung ulang |
| QLIE | `GameData/*.pack` (FilePackVer 1.0–3.1) → `.s` | Enkripsi v1/v2/v3.0/v3.1 + kompresi 1PC dibuka; `key.fkey`/`pack_keyfile` dan kunci exe (TFORM1) dicari otomatis, atau taruh kunci game 256 byte di `qlie_kunci.bin`; skrip baru dienkripsi ulang dengan metode yang sama dan ditaruh di pack |
| Majiro | `.mjo` lepas atau di `*.arc` (MajiroArcV1/2/3) | Teks (text/proc/ctrl n/ruby) dirakit ulang; semua lompatan, switch, alamat fungsi dan `main` dihitung ulang; `.mjo` terenkripsi (ObjX) dienkripsi lagi; arsip dibangun ulang |
| Softpal / Unison | `SCRIPT.SRC` + `TEXT.DAT` (+ `POINT.DAT`) lepas atau di `*.pac` | Teks baru **ditambahkan** ke `TEXT.DAT` (enkripsi dipertahankan) dan operand pesan/nama/pilihan dialihkan; fungsi pesan buatan game ikut dilacak |
| AGE / Eushully | `SYS4INI.BIN`/`SYS5INI.BIN` + `*.ALF`, atau `.bin` SYS4 lepas | Print/PrintNewline/furigana dirakit ulang, kolam string dibangun ulang, semua alamat lompatan + tabel dihitung ulang; skrip baru ditaruh di ujung ALF, indeks ditulis ulang |
| Escu:de | `*.bin` arsip `ESC-ARC2` → `ESCR1_00` (LZW "acp") | Tabel string ditulis ulang (kode merujuk nomor string); glif 0xA0.. dan `<r>` dijaga; data baru di ujung arsip, indeks dienkripsi lagi dengan aliran kunci yang sama |
| Itufuru | `*.scd` (`SCR`, XOR 0xA5) | Hanya panjang string teks (op 0x02/0x1E) yang ditulis ulang; arsip dibangun ulang |
| EntisGLS / Cotopha | `.csx` lepas | Seksi `conststr` (UTF-16) ditulis ulang; seksi lain disalin apa adanya |
| NeXAS | `*.pac` (`PAC`, polos/LZSS/Huffman/zlib; indeks polos atau Huffman di ujung) → `.bin` | Tabel string ditulis ulang (kode merujuk nomor); pola nama `(0,nama)(5,1)(0,pesan)` jadi entri nama; skrip dikompres ulang dengan metode yang sama dan ditaruh di ujung arsip |
| HexenHaus | `.bin` NORI lepas atau di `data.arc` (ARCC) | **Panjang tetap**: terjemahan diisi spasi bila lebih pendek, dipotong di batas kata bila lebih panjang (ada peringatan); ditimpa di tempat |

Catatan:
- Teks Jepang berkode Shift-JIS (NScripter, BGI, WillPlus): huruf yang tidak ada di Shift-JIS (mis. `é`) diganti padanan ASCII-nya.
- Siglus: hanya string yang tampak sebagai teks tampilan yang diambil (nama scene `01.xxx`, nama font, nama file/folder tidak disentuh).
- Circus dan QLIE: nama tokoh `【…】` / opcode nama dijadikan entri nama (cukup diterjemahkan sekali); pilihan `^select,…` diambil per opsi (koma dalam terjemahan diganti `，`).
- Batasan tahap 2: Yu-Ris versi YSTB sangat lama (< 2.0) dilewati; arsip Silky yang terkompresi belum didukung; format `.mes` Circus mengikuti keluarga game Adv32 umum; QLIE v3.0 yang kuncinya khusus per game butuh `qlie_kunci.bin` bila tidak ada di exe.
- Referensi format: dokumentasi format GARbro (MIT, © morkt) untuk arsip `.pfs`/`.arc`/DSC, KIF CatSystem2, YPF, `.pack` QLIE; riset format SiglusSceneScriptUtility (MIT) untuk tabel XOR Siglus. Kode program ditulis sendiri.
- File yang salinannya terpotong dikenali dari daftar isinya (BGI, CatSystem2, Yu-Ris, FVP, Circus, Majiro, Itufuru, EntisGLS, NeXAS, QLIE) dan disebut dalam laporan; salin ulang file itu lalu Ambil teks lagi.
- Bahasa sumber: EntisGLS, Escu:de, AGE, NeXAS dan HexenHaus memilah teks dari skrip/data biner. Bawaannya hanya teks berhuruf Jepang yang diambil; bila Bahasa sumber di Pengaturan Inggris atau Spanyol (rilis resmi berbahasa itu), kalimat berhuruf Latin (minimal dua kata, bukan jalur file/kode) ikut diambil. QLIE masih hanya teks Jepang, karena baris Latin berkoma tidak bisa dibedakan dari format `suara,nama,pesan`.
- Batasan tahap 3: EntisGLS hanya `.csx` lepas (arsip NOA terenkripsi belum); Escu:de memperlakukan setiap string berhuruf Jepang sebagai teks (daftar nama tokoh di file terpisah belum dibaca); AGE mengenali nama lewat Print nama langsung dan `CHINIT.BIN`; HexenHaus panjang tetap; Majiro `ctrl d` (sisipan variabel) dibiarkan; **ShiinaRio (WARC) belum didukung** (enkripsi per game, belum ada spesifikasi skrip yang bisa diandalkan).
- Referensi format tahap 3: VNTranslationTools (MIT, © arcusmaximus) untuk Majiro/Softpal/AGE, majiro-py (MIT), GARbro (MIT) untuk arsip Majiro/ALF/ESC-ARC2/PAC NeXAS/ARCC; untuk Escu:de/Itufuru/NeXAS/HexenHaus hanya fakta format yang dipelajari. Kode program ditulis sendiri.

### RPG Maker 2000/2003 / Wolf RPG / Twine / Unreal Engine / GameMaker

| Engine | Yang dibaca | Cara menulis |
|---|---|---|
| RPG Maker 2000/2003 | `RPG_RT.ldb` (database: aktor, skill, item, musuh, istilah sistem, common event) dan `Map*.lmu` (pesan, pilihan, nama) | Struktur LCF dibangun ulang; ukuran chunk diperbarui. Pesan dibungkus `SET rm2k_lebar` (50 huruf, 38 bila ada wajah), 4 baris per kotak. Encoding dari `RPG_RT.ini`, kalau tidak ada ditebak (Shift-JIS/GBK/…) |
| Wolf RPG Editor | `Data/MapData/*.mps`, `Data/BasicData/CommonEvent.dat`, `DataBase.dat`/`CDataBase.dat`/`SysDatabase.dat` (termasuk header terenkripsi lama), juga di dalam arsip `Data.wolf` / `Data/*.wolf` (DXA v5/v6/v8, kunci bawaan Wolf) lewat inti Rust (pustaka fenriir) | String diganti di tempat; pesan dibungkus `SET wolf_lebar` (50). Kode `\c[n]`, `\self[n]`, `\cdb[…]` dijaga. Arsip `.wolf` dibangun ulang dengan kunci, urutan dan kompresi asli lalu dibuka ulang untuk verifikasi; file data berlapis (Wolf 3.x LZ4/Pro) dibuka & ditutup lagi oleh fenriir, teks UTF-8 (penanda `U`) ditulis UTF-8 |
| Twine | file `.html` berisi `<tw-storydata>` (SugarCube & Harlowe) | Per baris passage; tujuan link, makro `<<…>>`, hook Harlowe, tag HTML, variabel `$x` dijaga. `[[teks]]` diubah jadi `[[terjemahan|teks]]` supaya tujuan tetap |
| Unreal Engine 1-3 | `Localization/<BAHASA>/*.int/.jpn/…`, `Coalesced_<BAHASA>.bin` | Ditimpa di tempat untuk semua bahasa yang punya kunci sama; ukuran di `*TOC.txt` ikut diperbarui |
| Unreal Engine 4/5 | `.locres` lepas atau di dalam `.pak` (v1–v11; zlib, gzip, LZ4, Zstd, Oodle) dan IoStore (`.utoc`/`.ucas`); FText, StringTable, dan string biasa di `.uasset`/`.umap` (UE 4.18–5.7); json/csv/txt/xml di dalam pak | Lepas: ditimpa. Di `.pak`: dibuat **patch pak kecil** `<nama>_OCT_P.pak` di folder `Paks` yang sama (pak asli tidak disentuh). Kode `{Nama}`, `<Tag>…</>`, `|plural(…)` dijaga |
| GameMaker | `data.win` / `game.droid` / `game.unx` / `game.ios` (tabel string STRG) dan file bahasa di sampingnya | Terjemahan yang muat ditulis di tempat; yang lebih panjang ditaruh di ujung file (di dalam chunk terakhir) dan pointer STRG diarahkan ke sana, jadi data lain tidak bergeser |

Catatan:
- **Unreal**: bahasa sumber dipilih dari `SET ue_budaya`, lalu dari pengaturan bahasa sumber, lalu bahasa asli game (`.locmeta`), lalu `en`. Terjemahan juga ditulis ke semua bahasa lain milik game (`SET ue_semua_budaya`, bawaan nyala), jadi apa pun bahasa HP, game tampil berbahasa Indonesia. Teks `Engine`/`Editor` tidak disentuh.
- **Unreal di HP**: ringan. Yang dibaca hanya indeks `.pak` dan file `.locres` (biasanya beberapa ratus KB). Dari APK/OBB, `.pak` yang besar **tidak disalin**: program menyimpan rujukan kecil (`.pak.octref`) dan membaca langsung dari APK. Hasil Kemas APK hanya menambah patch pak kecil.
- **Unreal, teks di aset** (`penerjemah_bagian/unreal_aset.py`, `SET ue_teks_aset`): FText yang belum ada di `.locres` ditulis lewat `.locres` baru di patch pak (namespace + kunci + hash sumber, seperti dipakai engine), jadi asetnya tidak diubah. String biasa (`StrProperty`) ditulis ulang di `.uasset`/`.uexp` beserta ukuran dan posisinya. Tanpa `.locres` di game, dibuatkan untuk bahasa `en`, bahasa sumber, dan `id`.
- **Unreal, batasan**: `.pak`/IoStore yang dienkripsi dikenali dan dilewati, tidak dibuka. String biasa di IoStore ditulis ke wadah patch `_OCT_P.utoc/.ucas` (UE 4.27 ke atas). Oodle hanya dibuka (hasil Inject ditulis tanpa kompresi). Game yang memeriksa tanda tangan pak (`.sig`) bisa menolak patch pak.
- **GameMaker**: hanya string yang tampak sebagai teks tampilan yang diambil (ada huruf Jepang, atau kalimat berspasi/bertanda baca). Nama aset (`spr_…`, `obj_…`), nama file, dan kode shader dilewati. Kode `#` (baris baru GMS1), `[c_red]`, `%s`, `{0}` dijaga. Game hasil **YYC** menyimpan teks di kode mesin, jadi tidak bisa.
- **Saringan baris kode per engine**: setelah Ekstrak, baris yang ternyata kode game dipindah ke bagian **Dilewati** (teks asli dipakai, tidak dikirim ke AI/mesin, tidak diubah saat Inject), lengkap dengan alasannya di editor. Aturan yang dipakai tiap engine:
  - semua engine: susunan aset (`BASE/HD/FC/EYE>SAD`), nama file/jalur (`bgm/title.ogg`, `res://…`), kode warna (`#ff0000`), hash/GUID, angka/simbol saja, dan baris yang isinya hanya kode tampilan engine itu (`<color=#fff></color>`, `{0}`, `\C[2]`);
  - tabel string (Unity, Godot, Unreal, GameMaker, RPG Maker MV/MZ/XP/VX/VX Ace, Ren'Py, Twine) ditambah: nama variabel/pengenal (`bg_room`, `bg01`, `playerName`, `ui.menu.title`), potongan kode (`f.flag = 1`, `fungsi(1);`), data JSON, dan label Jepang bergaris bawah (`フラグ_春香`);
  - engine VN Jepang, Wolf RPG, TyranoScript dan KiriKiri ditambah: nama variabel berawalan `@`/`$`/`%` (`@bg01`, `$flag`); TyranoScript/KiriKiri juga ekspresi `f.`/`sf.`/`tf.`;
  - Unity ditambah nama tipe/assembly .NET dan teks bawaan komponen UI (`New Text`);
  - Godot ditambah jalur node (`../Player`, `HUD/HealthBar`); Unreal ditambah jalur aset `/Game/…`;
  - RPG Maker 2000/2003 tanpa aturan pengenal (nama database biasa bisa mirip pengenal).
  Nama tokoh tidak pernah disaring. Bila ada baris yang keliru tersaring, buka bagian **Dilewati** di editor lalu tekan **Bukan kode: terjemahkan**; tandanya bertahan walau Ekstrak diulang.
- **Belum didukung**: SRPG Studio (format proyek berversi + enkripsi; perlu ±5.600 baris parser yang tidak bisa diuji tanpa game asli), RPG Developer Bakin (data terenkripsi), Wolf 3.x yang tata letak peta/database-nya berbeda dari 2.x (arsip & lapisannya sudah bisa dibuka, tetapi belum diuji dengan game 3.x asli) dan Wolf Pro yang kuncinya khusus per game. Naninovel diproses lewat jalur Unity umum (teks di aset yang punya typetree).

### Isi satu file bagian

Di dalam setiap file, kalimat dikelompokkan lagi per **grup**: per event dan halaman (RPG Maker), per label `*nama` (Tyrano/KiriKiri), atau per kategori (Elemen, Tipe senjata, Perintah menu, dan seterusnya).

```json
{
 "bagian": "Dialog - Map001 Desa Awal",
 "jenis": "dialog",
 "fitur": ["grup", "pembicara", "bungkus", "wajah"],
 "keterangan": "Percakapan. Kolom 'pembicara' boleh dikoreksi ...",
 "lokasi": "_kerja/NamaGame/teks/dialog/Map001_Desa_Awal.json",
 "jumlah": 13, "selesai": 13,
 "grup": [
  {"judul": "Event 1 'Kepala Desa' • halaman 1",
   "entries": [
    {"original": "こんにちは", "translation": "Halo", "pembicara": "アリス", ...}
   ]}
 ]
}
```

- `fitur` menentukan menu apa yang muncul di editor.
- Program membaca **semua** file di `teks/`. Bila satu kalimat ada di dua file (misalnya file lama belum dihapus), yang dipakai adalah file yang **paling baru diubah**.
- Bila sebuah tanda berubah (misalnya kamu menyetujui nama yang dirujuk, atau menandai "bukan bahasa lain"), kalimat itu **pindah otomatis** ke bagian yang benar saat program menyimpan berikutnya.

### Migrasi dari versi lama

Game yang sudah diekstrak atau diterjemahkan dengan versi lama **tidak mulai dari nol**:

1. Saat dibuka, `translate.json` lama otomatis diubah ke folder `teks/`. Semua terjemahan, tanda bahasa lain, dan pembicara tetap ada. File lama diganti namanya menjadi `translate.json.lama`.
2. `tinjau.json` lama otomatis dipindah ke `teks/perlu_tinjau/skrip_dan_komentar.json`.
3. **Disarankan menjalankan Ekstrak (menu 1) sekali lagi.** Tujuannya agar fitur baru aktif: nama peta, grup per event, pembicara, pemindaian rujukan database, dan penanda "dilewati". Terjemahan lama tetap dipertahankan (dicocokkan per file + lokasi + teks asli).
4. Pengaturan lama `db_mode: lewati/nama` otomatis menjadi `aman`.

---

## 4. Keamanan database RPG Maker (`db_mode`)

Masalah lama: menerjemahkan nama armor, elemen, tipe equip, atau istilah sistem bisa membuat **tombol menu hilang, item tidak bisa dipakai**, dan sejenisnya. Penyebabnya, script atau plugin mencari data **lewat namanya** (misalnya `<Equip Slot: 盾>` atau `$dataItems.find(i => i.name === '鍵')`).

Pengaturan 17 menyediakan tiga mode:

| Mode | Perilaku |
|---|---|
| **aman** (bawaan, disarankan) | Dialog, deskripsi, dan pesan diterjemahkan. **Nama dan istilah** dicari dulu di `plugins.js`, `js/plugins/*.js`, `Scripts.rvdata2`, semua notetag (`note`), komentar event, dan script event. Yang ditemukan **ditahan** di `perlu_tinjau/database_dirujuk.json`. |
| dialog | Hanya teks event. Database dan System tidak disentuh sama sekali. |
| semua | Semua nama ikut diterjemahkan (cara lama, berisiko). |

Pengaman tambahan yang selalu aktif:

- **Nama 1 huruf** (炎, 剣, G) selalu ditahan, karena terlalu mudah cocok di mana saja.
- **Nama kembar**: bila dua nama asli yang berbeda dalam satu kategori diterjemahkan sama (misalnya ポーション dan エーテル keduanya menjadi "Ramuan"), keduanya **tidak disuntik**. Penyebabnya, script bisa salah mengambil data.
- Nama dan istilah dijaga tetap **satu baris**; spasi di tepi dipertahankan; terjemahan kosong ditolak.
- **Verifikasi setelah Inject**: setiap file data yang berubah dibaca ulang. Bila strukturnya (selain teks) berbeda dari asli atau file tidak bisa dibaca, file itu **dikembalikan ke asli secara otomatis**, dan program menampilkan `[VERIFIKASI GAGAL]`. Untuk RGSS (.rvdata2/.rvdata/.rxdata), pemeriksaan ini berjalan di Python, tanpa Ruby.

Cara menyetujui nama yang ditahan: buka `perlu_tinjau/database_dirujuk.json` di editor. Lihat **"Ditemukan di"**, lalu centang **Setujui** hanya bila kamu yakin nama itu tidak dipakai sebagai pengenal. Simpan, lalu jalankan menu 2 dan menu 3.

---

## 5. Inject per bagian dan riwayat pemulihan

### Menu 3: Inject

```
1. Inject SEMUA bagian
2. Pilih bagian yang di-inject (bagian lain kembali ke asli) — untuk mencoba dulu
3. Tambah bagian ke yang aktif
4. Lepas bagian dari yang aktif
5. Inject ulang dengan pilihan sekarang (mis. setelah mengedit terjemahan)
```

Cara memilih bagian:

- nomor: `1,3,5-7`
- awal nama file: `dialog` (semua dialog), `database/item`, `menu`
- `semua`

Contoh alur aman:

1. Pilih `dialog`, Inject, lalu mainkan game sebentar.
2. Bila aman, **Tambah** `database/item`, lalu coba pakai item di game.
3. Tambah `menu_sistem`, lalu cek apakah semua tombol menu masih ada.
4. Bila ada yang rusak, gunakan menu 4 → **Lepas bagian** atau **Batalkan inject terakhir**.

Setiap Inject selalu **dibangun ulang dari file asli + bagian aktif**, jadi hasilnya bersih: bagian yang dilepas benar-benar kembali seperti asli. Bagian `perlu_tinjau/skrip_dan_komentar.json` (hanya baris yang disetujui) dan `gambar` juga bisa dipilih atau dilepas.

### Menu 4: Pulihkan

```
1. Batalkan inject terakhir (kembali ke titik sebelumnya)
2. Pilih titik pulih dari riwayat
3. Lepas bagian tertentu (inject ulang tanpa bagian itu)
4. Kembalikan file game tertentu ke asli
5. Kembalikan SEMUA ke asli
```

- Setiap Inject membuat **titik pulih** di `_kerja/NamaGame/riwayat/<tanggal-jam>/`. Isinya hanya file yang berubah, plus `manifest.json` (waktu, bagian aktif, daftar file).
- Jumlah titik yang disimpan diatur di Pengaturan 27 (bawaan 5). Bila hasil inject lebih dari 100 MB (misalnya `app.asar` atau `package.nw`), hanya 2 titik terakhir yang disimpan, agar memori HP tidak habis.
- Hasil terjemahan (`teks/`) **tidak pernah terhapus** oleh menu Pulihkan.

Ini berlaku untuk **semua engine**: RPG Maker, Tyrano (termasuk app.asar/package.nw yang dibungkus ulang), Ren'Py (file `tl_indonesia*.rpy/json`), dan KiriKiri (patch.xp3).

---

## 6. Editor (`editor.html`)

Buka `editor.html` di browser HP atau PC. Editor ini tidak perlu internet.

1. **Buka** salah satu file di `_kerja/NamaGame/teks/`. Membuka `00_indeks.json` menampilkan daftar semua bagian beserta progresnya. `translate.json` lama juga masih bisa dibuka.
2. Di bawah judul tertera nama bagian, keterangan, dan **lokasi simpan**.
3. Edit terjemahan, lalu tekan **Simpan**. File dengan nama yang sama akan terunduh; salin menimpa file lama di lokasi yang tertera.

### Menu yang menyesuaikan jenis file

| File | Fitur tambahan |
|---|---|
| `dialog/*` | Pilihan **grup** (per event/halaman), chip **🗣 pembicara** (ketuk untuk mengoreksi; bisa sekaligus untuk semua baris di grup itu), chip **berfoto wajah**, info panjang baris, filter **Tanpa pembicara**. |
| `database/*`, `menu_sistem.json`, `nama_tokoh.json` | **Cek panjang** (peringatan bila nama jauh lebih panjang dari asli) dan **cek kembar** (nama berbeda diterjemahkan sama, sehingga tidak akan disuntik). |
| `bahasa_lain.json` | Tombol **Bukan bahasa lain: terjemahkan**. Baris itu kembali ke bagian asalnya dan diterjemahkan di menu 2. Tanda ini dipertahankan saat Ekstrak ulang. |
| `perlu_tinjau/*` | Centang **Setujui**, keterangan jenis/saran, daftar **Ditemukan di** (lokasi rujukan), filter Belum/Sudah disetujui. |

Fitur yang ada di semua file:

- penanda **Aman** atau **Akan dilewati**, beserta kode game yang hilang atau berlebih;
- **Lihat perubahan**;
- **Ringkasan** (Berubah / Bermasalah / Perhatian / Istilah);
- draf otomatis di browser.

Perbaikan pemeriksaan:

- `<br>` sisa AI kini terdeteksi **huruf besar maupun kecil** (`<br>`, `<BR>`, `<br/>`).
- Istilah dicocokkan **per kata utuh** (istilah "Ken" tidak lagi cocok dengan kata "Kenji"). Istilah Jepang 1 huruf dilewati karena muncul di mana-mana.

Koreksi **pembicara** dari editor (`pembicara_manual`) selalu menang atas tebakan program, juga setelah Ekstrak ulang.

### Alat bantu penerjemah (versi 2026.12.13-i)

- **Terjemah per baris**: tombol 🌐 (Google/DeepL) dan ✨ (AI) di tiap baris, saran kamus, tanda baris `tanda` (`kunci`/`ulang`/`cek`/`ok`), `catatan`, filter konteks, cari & ganti dengan pratinjau.
- **Debug baris kode** (Hati-hati/skrip/plugin): pemeriksaan kutip & kurung (JS, Ren'Py), **Perbaiki kutip**, **Cek kode** (`cek_rujukan_kode`: teks asli dipakai sebagai pembanding di skrip game?), dan **🐞 Uji baris ini** (MV/MZ: inject lalu Uji main langsung ke peta/event baris itu; skrip `oct_debug.js` memberi panel galat, switch/variabel, simpan cepat, dan edit teks; perubahan dicatat di `_uji_main/ubah_uji.jsonl` dan diterapkan `terapkan_ubah_uji` saat editor dibuka).
- **Pindah ke versi game baru** (`pindah_versi_baru`): ekstrak ulang dari game baru dan membawa terjemahan lama, juga untuk baris yang pindah tempat. Baris yang berubah mendapat `asli_lama`/`tl_lama` dan tanda `cek`. Laporan: `laporan_versi_baru.txt`. Dibatalkan otomatis bila file game ternyata masih versi terjemahan.
- **Opsi & aturan ekstrak MV/MZ**: `opsi_ekstrak.json` (komentar, skrip, plugin, js, notetag umum) dan `aturan_ekstrak.txt` (`note: Tag`, `plugin: Nama.param` / `Nama.*`). Notetag tersimpan dengan path `.../note@@Tag@@k`.
- **Lebar per jenis teks** (menu 32, `lebar_jenis`): dialog / deskripsi / pesan pertempuran. Deskripsi & profil dibungkus otomatis; pesan pertempuran memakai batas lunak (`batas_lunak`).
- **Mode hemat / Batch Gemini** (menu 33, `mode_hemat_batch`): sisa kalimat dikirim lewat `batchGenerateContent`, status di `batch_ai.json`, hasil diambil saat Terjemahkan dijalankan lagi.
- **Tabel & TMX**: ekspor `xlsx`/`csv` ke `_ekspor/` (kolom `id, bagian, konteks, pembicara, asli, terjemahan, tanda, catatan`), impor kembali (baris dengan kode berbeda ditolak); kamus global ekspor/impor `TMX`.

### Penilaian kamus dan kalimat kembar (semua file)

- **Chip sumber** di setiap baris: 🤖 AI / 📘 kamus / 🌐 kamus global / ⧉ kembar / ✎ manual. Ditambah tanda **"tanda baca disesuaikan"** dan **"AI memilih arti A"** / **"AI menerjemahkan baru"** bila berlaku.
- **Empat tombol nilai** di bawah terjemahan. Ketuk tombol yang sama sekali lagi untuk kembali ke "belum dinilai".

  | Tombol | Arti |
  |---|---|
  | ✓ **Benar** | terjemahan sudah benar |
  | ✎ **Netral** | sedikit kurang benar, jadi kamu sunting |
  | ◆ **Khusus** | hanya cocok untuk game/konteks ini |
  | = **Setara** | sama dengan teks asli (terjemahan otomatis diisi teks asli) |

- Baris yang sudah dinilai **tidak pernah diubah otomatis** oleh program.
- Menyunting baris yang berasal dari kamus, kembar, atau pilihan arti **otomatis memilih Netral**. Bisa kamu ganti ke Khusus. Menyunting hasil AI biasa membuat sumbernya menjadi **manual**.
- **Arti tersimpan**: bila AI memilih dari beberapa arti, semua pilihan ditampilkan bersama konteksnya. Tombol **Pakai ini** mengganti terjemahan dengan arti itu dan menilainya **Benar**. Arti pilihan AI sebelumnya dicatat sebagai "tidak cocok di konteks ini".
- **Daftar kalimat kembar** (di file yang sama, kalimat asli setara: beda kapital/spasi/titik-titik/tanda baca akhir saja):
  - Muncul otomatis setelah kamu menekan **Benar / Netral / Khusus / Setara**, dan lewat tombol **Terapkan ke N kalimat kembar…** setelah menyunting.
  - Terjemahan sama → hanya nilainya yang disalin (ditulis "nilai saja").
  - Terjemahan beda → terjemahan (tanda baca akhir disesuaikan) **dan** nilainya disalin.
  - **Setara** → terjemahan kembaran diisi teks aslinya sendiri.
  - Pembicara berbeda atau baris yang nilainya sudah lain tetap ditampilkan, tapi **tidak dicentang**.
  - Menghapus nilai (ketuk tombol yang sama) tidak disebar. Tombol **Lewati** menutup daftar.
- **Kembaran di file lain** diurus program pada menu 2: suntingan menyebar ke baris yang masih berasal dari kamus/kembar, dan nilai menyebar ke baris berterjemahan sama (bagian 12).
- **Filter**: Dari kamus/kembar (belum dinilai), AI memilih arti tersimpan, Tanda baca disesuaikan, Belum dinilai, Dinilai: Khusus, Dinilai: Setara, **UI kepanjangan**, **UI dikembalikan ke asli**.
- **Teks menu/nama (RPG Maker)**: indikator **Lebar x/y** (merah bila lewat batas) dan label **Dikembalikan ke asli** berisi terjemahan AI. Lihat bagian 12.
- **Aturan kode** otomatis mengikuti engine file bagian (termasuk Godot dan Unity); bisa dipilih manual di daftar *Aturan kode*.
- **✓ Semua tampil: Benar**: menilai sekaligus semua baris yang tampil dan belum dinilai, dengan konfirmasi dulu. Contoh pemakaian: filter "Dari kamus/kembar", periksa sekilas, lalu tandai semua.

---

## 7. Kamus lokal dan global

### Alur

| | Kamus **lokal** (game ini) | Kamus **global** (`_kerja/kamus_global.json`) |
|---|---|---|
| Diisi kapan | Dibangun otomatis dari folder `teks/` game itu, sehingga selalu mengikuti suntingan dan penilaianmu | **Saat Inject**, hanya dari baris yang benar-benar tersuntik aman (bagian aktif, lolos cek kode, file lolos verifikasi; bukan bahasa lain, baris dilewati, nama ditahan, atau nama kembar) |
| Dipakai langsung tanpa AI | Ya, bila kalimatnya **setara**, hanya punya **1 arti**, dan (untuk dialog) **pembicaranya sama** | Hanya **kata sangat pendek** (≤ 4 huruf Jepang atau 1 kata Latin, mis. はい / いいえ / Yes), dengan syarat sudah dikonfirmasi/disunting atau muncul sama di **≥ 2 game** |
| Selain itu | Jadi pilihan untuk AI | Jadi pilihan/referensi untuk AI, yang memilih sesuai konteks |

- **Batalkan inject / lepas bagian / pulihkan** (menu 4): kontribusi game itu di kamus global **ikut ditarik**, sehingga isi global selalu sama dengan yang sedang tersuntik.
- Menu 9 berisi **Kirim hasil game ini ke kamus global sekarang** (tanpa inject) dan **Hapus kontribusi game ini**.
- Kamus global **versi lama** diubah otomatis. Isian manual tetap manual. Hasil AI lama diberi status **"lama"**: hanya jadi referensi sampai dikonfirmasi lewat inject. Cadangannya disimpan di `kamus_global.json.v1.bak`.

### Pencocokan bertingkat

**Tingkat 1 — Setara (boleh dipakai langsung).** Perbedaan berikut dianggap sama:
- huruf besar/kecil;
- huruf lebar penuh/setengah (`ＡＢＣ１` = `ABC1`);
- spasi;
- gaya titik-titik (`...` = `…` = `……` = `・・・`);
- pengulangan `!!` / `?!`;
- tanda kutip dan kurung (`「」` `『』` `""`);
- tanda baca di **akhir** kalimat.

Yang **tetap dibedakan**: nada (`そう。` ≠ `そう？`), angka (`100G` ≠ `200G`), dan kode game (`\C[2]` ≠ `\C[3]`). Saat dipakai, tanda baca akhir terjemahan **disesuaikan otomatis**. Contoh: kamus berisi `はい。 => Ya.`, maka `はい……` diterjemahkan menjadi `Ya...`.

**Tingkat 2 — Mirip (hanya referensi untuk AI).** Kemiripan ≥ batas (Pengaturan 28, bawaan 85%), dihitung tanpa tanda baca. Contoh: `It's... Feel good.` dan `it feels good.` mirip 91%. Kalimat seperti ini dikirim ke AI di blok "KALIMAT MIRIP" (maks. 20 per batch). Tidak dipakai langsung, karena `It's good` dan `It's not good` juga mirip.

### Satu kalimat, beberapa arti

- Kalimat yang sama bisa menyimpan hingga **4 arti** (terjemahan berbeda), masing-masing dengan konteksnya: 1 kalimat sebelumnya, pembicara, jenis, dan asal game.
- Bila ada **≥ 2 arti**, baris itu **selalu dikirim ke AI** beserta pilihannya (kata sangat pendek pun begitu). AI menjawab dengan huruf pilihan, atau `baru` bila tidak ada yang cocok. Jawaban `baru` menjadi arti baru.
- Arti baru muncul dari:
  - penilaian **Khusus**: disimpan di lokal saja;
  - AI yang memberi terjemahan berbeda untuk kalimat yang sama;
  - AI yang memilih `baru`.
- **Netral** menggantikan versi yang kamu poles, bukan menambah arti baru. Di kamus global, penggantian ini tidak berlaku bila versi lama sudah dikonfirmasi di ≥ 2 game; suntinganmu disimpan sebagai arti tambahan.
- Arti yang **2×** dinilai tidak cocok (Khusus, atau pilihannya diganti di editor) tidak dipakai langsung lagi, hanya ditawarkan sebagai pilihan.
- **Kalimat kembar dalam satu game** (setara tingkat 1) diterjemahkan sekali saja, lalu tanda baca akhirnya disesuaikan per baris. Pengecualiannya kalimat yang punya beberapa arti: setiap baris dinilai AI dengan konteksnya sendiri.

### Efek penilaian di editor

| Nilai | Masuk kamus sebagai | Efek ke isi kamus sumbernya |
|---|---|---|
| (belum dinilai) | otomatis | – |
| ✓ Benar | terkonfirmasi (setara manual) | +1 konfirmasi |
| ✎ Netral | manual, **menggantikan** versi yang kamu poles | versi lama tidak ditawarkan lagi |
| ◆ Khusus | arti baru berkonteks, **lokal saja** | +1 tidak cocok konteks |
| = Setara | pasangan asli = asli (tidak diulang di menu 2, tanpa peringatan "sama") | – |

### Gaya tokoh dan belajar dari koreksimu (lintas game)

- **Memori sadar pembicara.** Dialog dari kamus dipakai langsung hanya bila **pembicaranya sama** dengan baris yang dulu diterjemahkan (berlaku juga untuk kata pendek seperti はい). Tokoh lain mendapat terjemahan itu sebagai *pilihan* bertanda "diucapkan X", lalu AI menyesuaikan dengan gaya pembicara sekarang. Dari kamus **global**, dialog bertokoh tidak pernah dipakai langsung, dan nama tokoh dari game lain tidak dikirim ke AI ("tokoh di game lain, gaya bicaranya bisa beda").
- **Kalimat mirip** (tingkat 2) mendahulukan yang diucapkan pembicara yang sama, lalu tokoh lain di game ini, terakhir game lain; label pembicaranya ikut dikirim.
- **Pelajaran dari koreksi** (`pelajaran.py`, disimpan di `_kerja/<game>/pelajaran.json`): setiap Terjemahkan, suntinganmu atas hasil AI (`tl_ai` → terjemahan) dibandingkan per kata. Penggantian yang berulang **≥ 2 kali untuk satu tokoh** (mis. "saya" → "aku") menjadi catatan gaya tokoh itu, ditambah hingga 2 contoh ucapan yang sudah kamu nilai Benar atau sunting. Dikirim ke AI per batch sebagai **GAYA DARI KOREKSI PENGGUNA**, hanya untuk pembicara yang muncul di batch. Catatannya tampil (hanya baca) di 👥 Profil tokoh.
- **Pilihan kata umum**: penggantian kata yang sama (bukan kata ganti) yang muncul ≥ 3 kali di beberapa tokoh atau beberapa game dikumpulkan di `_kerja/pelajaran_global.json` saat Inject, lalu dikirim ke AI di semua game (maks. 12 aturan).
- **Revisi ringkasan** di tengah terjemahan kini mendahulukan baris yang sudah kamu periksa (dinilai Benar / disunting), bukan hanya hasil AI yang baru jadi.
- **Satu seri**: tombol *Ambil* di Ringkasan cerita & istilah membawa istilah, **profil tokoh** (penulisan nama, gender, gaya bicara, contoh) dan **gaya dari koreksimu** dari game lain, hanya untuk tokoh yang juga muncul di game ini, tanpa menimpa isian game ini (gaya disimpan di `pelajaran_warisan.json`). Saat ringkasan game baru dibuat dan ada game bernama mirip dengan ≥ 2 tokoh yang sama, ini dilakukan otomatis; penulisan nama tokoh mengikuti game sebelumnya supaya sama di seluruh seri.
- **Mutu model**: model yang menerjemahkan tiap baris dicatat di kolom `model`. Kartu Ringkasan game menampilkan model terbanyak beserta persentase baris yang kamu koreksi; angka semua game tersimpan di `pelajaran_global.json` saat Inject (`mutu_model` di `app_api`).

---

## 8. Peningkatan penerjemahan

- **Format balasan JSON** (Pengaturan 26, bawaan `otomatis`). AI diminta membalas dalam bentuk JSON terstruktur. Gemini memakai skema `[{id, t}]`; penyedia kompatibel OpenAI memakai `json_object`. Hasilnya tidak ada lagi baris tanpa ID atau komentar AI yang ikut masuk. Balasan JSON yang terpotong tetap dipulihkan dari bagian yang sudah lengkap. Model yang menolak JSON (atau Gemma) otomatis kembali ke format `ID|teks`. Pilih `baris` untuk cara lama.
- **Pembicara**: dikenali dari nama di dialog (MZ), `#nama` (Tyrano), `\N[n]`, `【】`, `Nama「`, `Nama:`. Pembicara dipakai AI untuk menjaga gaya bicara per tokoh.
- **Sapaan Jepang dipertahankan** (bawaan): さん/くん/ちゃん/様/先輩/先生 setelah nama ditulis -san/-kun/-chan/-sama/-senpai/-sensei, mis. 桜ちゃん → Sakura-chan. Sapaan keluarga tanpa nama (お兄ちゃん) tetap diterjemahkan (Kakak). Bisa dimatikan di aplikasi (**Pengaturan › Gaya terjemahan**) atau lewat `pertahankan_sapaan` di `pengaturan.json`.
- **Kata ganti per pasangan tokoh**: aplikasi mencatat kata ganti yang sudah dipakai tiap pasangan pembicara → lawan bicara (mis. Sakura → Taro: aku/kamu, Sakura → Guru: saya/Anda). Catatan ini dikirim ke AI di batch berikutnya agar gaya bicaranya tidak berganti-ganti. Lawan bicara ditebak dari pembicara dialog sebelumnya.
- **Kamus onomatope bersama** (sumber Jepang): sekitar 90 onomatope umum (ドキドキ → deg-degan, ニヤニヤ → nyengir, ゴクリ → glek) dikirim sebagai padanan bila muncul di batch, baik ditulis hiragana maupun katakana. Tambahan sendiri bisa ditulis di `_kerja/onomatope.txt` (`asli = arti`), berlaku untuk semua game.
- **Memori terjemahan mirip**: kalimat yang mirip (bukan sama persis) dari kamus dikirim sebagai referensi beserta persen kemiripannya.
- **Konteks dua arah**: AI melihat beberapa kalimat sebelumnya beserta terjemahannya, dan 2 kalimat sesudahnya dari file yang sama.
- **Kamus** bertingkat dan berkonteks (lihat bagian 7). Pembicara ikut diperhitungkan: kalimat yang sama dari tokoh berbeda tidak dipakai langsung, kecuali seruan pendek (≤ 6 huruf).
- **Istilah wajib** dikirim hanya bila muncul di batch, dengan pencocokan per kata utuh.
- **Baris "dilewati"** (hanya kode, angka, atau simbol) tidak dikirim ke AI.
- **Teks bergulir (scroll text)** RPG Maker dibungkus ulang mengikuti lebar layar.
- **Balasan terpotong** (batas token): baris terakhir yang setengah jadi dibuang lalu diulang, sehingga tidak masuk ke game.
- **Pekerja otomatis**: 2 per API key (min 2, maks 12).
- Model Gemini 3+ memakai `thinkingLevel` rendah; bila ditolak, pengaturannya dilonggarkan otomatis.

---

## 9. Pengaturan penting

| No | Pengaturan | Bawaan | Keterangan |
|---|---|---|---|
| 4 | Pekerja paralel | 0 (otomatis) | Isi 1–2 bila sering terkena limit. |
| 5 / 10 | Bahasa sumber / hanya bahasa sumber | otomatis / tidak | Pilihan: otomatis, Jepang, Inggris, Spanyol, Korea, Mandarin. Bila "ya", bahasa lain dibiarkan dan masuk `bahasa_lain.json`. Bahasa sumber yang kamu pilih selalu dianggap bahasa utama: tanda "bahasa lain" lama yang tidak cocok lagi (misalnya dibuat saat masih "otomatis") dilepas saat editor dibuka, saat Ekstrak ulang, dan saat Terjemahkan, lalu baris itu diterjemahkan. |
| 41 | Bahasa tujuan | Indonesia | Indonesia / Inggris. Instruksi AI, cek mutu ("salah bahasa"), dan kamus global (`kamus_global.json` / `kamus_global_en.json`) mengikuti pilihan ini. Bahasa tujuan dicatat per game (`_kerja/<game>/bahasa_tujuan.txt`); game yang sudah diterjemahkan ke bahasa lain tidak dicampur (hapus terjemahannya dulu). Di aplikasi: Pengaturan › Gaya terjemahan. |
| 17 | Database & System RPG Maker | aman | Lihat bagian 4. Jalankan Ekstrak ulang setelah mengubahnya. |
| 25 | Ekstrak teks berisiko | ya | Komentar, script, dan plugin masuk `perlu_tinjau/skrip_dan_komentar.json`. |
| 26 | Format balasan AI | otomatis | `otomatis` (JSON) / `baris`. |
| 28 | Batas kalimat mirip | 85% | 70–98%. Makin tinggi, makin sedikit referensi "kalimat mirip" yang dikirim ke AI. |
| 12 / 13 | Pakai kamus / kamus global | ya / ya | Kamus global diisi saat Inject. |
| 27 | Jumlah titik pulih | 5 | 1–20. |
| 7 / 8 | Bungkus baris / maks baris per kotak | otomatis / 4 | Khusus RPG Maker. |
| 14 | File data yang dilewati | (kosong) | Boleh pola, misalnya `map*`. |
| 29 | Batas lebar teks menu/nama | ya | RPG Maker. Terjemahan yang kepanjangan dikembalikan ke asli (bagian 12). |
| 30 | Toleransi lebar UI | 130% | 100–250% dari lebar teks asli. |
| 31 | Tingkat kompres bawaan | sedang | ringan / sedang (85%) / kuat (75%). |

**Pengaturan baru 1.3.0** (di aplikasi: Pengaturan › Mesin pemroses dan › APK dari game PC; di Termux: `pengaturan.json`):

| Kunci | Bawaan | Keterangan |
|---|---|---|
| `gunakan_rust_core` | true | Pakai inti Rust `ngerti_core` bila ada (lihat bagian 19). |
| `unity_pindai_biner` | true | Unity: ambil teks dari MonoBehaviour tanpa typetree. |
| `verifikasi_pasca_kompilasi` | true | Periksa APK hasil: `.so`/`resources.arsc` tidak dikompresi & rata, tanda tangan ada. |
| `batas_ruang_kosong_gb` | 2.0 | Peringatan bila sisa ruang setelah proses besar di bawah batas ini. Ekstrak arsip butuh ±2,5× dan kemas APK ±2,2× ukuran masukan; bila kurang, proses tidak dimulai. |
| `auto_arsip_proyek_hari` | 30 | Proyek tidak disentuh lebih dari N hari dengan progres < 10% ditandai *terbengkalai*. |
| `kecualikan_tileset_kompresi` | true | Kompres: gambar di `tilesets/`, `characters/`, `system/`, `animations/`, `sv_actors/`, `parallaxes/` dsb. hanya lossless (optipng). |
| `qa_sebelum_inject` | true | Asisten QA dijalankan otomatis sebelum Inject. |
| `video_hardware` | true | Kompres video MP4 dengan enkoder H.264 perangkat keras HP (MediaCodec); gagal → ffmpeg. |
| `video_tinggi_maks` | 0 | Saat kompres video, kecilkan resolusi ke tinggi ini (0 = resolusi asli). Berlaku di MediaCodec dan ffmpeg; mengubahnya membuat video dikompres ulang. |
| `kompres_hemat` | false | Mode hemat daya kompres (Pengaturan › Daya › *Kompres pelan dan dingin*): selalu 1 proses, ffmpeg 1 thread, jeda 1 detik sebelum tiap file. |
| `kompres_webp` | true | Kompres (MV/MZ/TyranoScript): gambar > 150 KB disimpan WebP lossy bila lebih kecil dari hasil kuantisasi; nama berkas tetap `.png`. |
| `area_kerja_internal` | true | Android: berkas sementara kompres & kemas APK dikerjakan di penyimpanan internal aplikasi (bila ruang cukup), lalu hasilnya dipindah. |
| `gerbang_batch` | longgar | Gerbang validasi batch terjemahan: `longgar` (paralel, berhenti bila format balasan rusak beruntun) / `ketat` (batch pertama diuji sendirian; bila lolos, sisanya jalan paralel maksimal 3 dengan pengulangan tertarget, dan antrean ditutup begitu satu batch gagal lebih dari separuh barisnya) / `mati`. |
| `gerbang_gagal_beruntun` | 4 | Mode longgar: jumlah batch beruntun dengan format rusak sebelum antrean dihentikan. |
| `openrouter_tanpa_log` | true | OpenRouter: kirim `provider.data_collection: "deny"` (hanya provider yang tidak menyimpan data). |
| `atlas_otomatis` | true | Terjemahkan gambar: atlas/sprite sheet dipecah per potongan sebelum dibaca AI (lihat bagian 19). |
| `fix_garis_hitam_webview` | true | Menu W: sisipkan `OCG_TILE_FIX` ke `index.html`. |
| `mode_render_apk` | tajam | `tajam` (NEAREST + pixelated, untuk pixel-art) / `halus` (hanya ROUND_PIXELS, untuk ilustrasi HD). |
| `apk_mode_layar` | normal | `normal` (rasio asli) / `stretch` (memenuhi layar, koordinat sentuh dikoreksi). |
| `apk_mode_kontrol` | gamepad | `gamepad` / `touchscreen` (pad tersembunyi, lari otomatis) / `mati`. |
| `apk_tipe_pad` | dpad | `dpad` / `dpad8` / `analog`. |
| `apk_cheat` | false | Isi cheat di menu game APK RPG Maker MV/MZ (god mode, tembus tembok, pulihkan party, +10 level). Menyalakan menu game juga. |
| `apk_opasitas_pad` | 45 | Transparansi awal gamepad di APK dan Uji main: `30`, `45`, `60`, `80` (persen). Pemain bisa mengubahnya lagi di 🕹 Atur. |
| `uji_pad` | tampil | Gamepad saat Uji main MV/MZ: `tampil`, `sembunyi` (pad tersembunyi, muncul lagi lewat 🎮), `mati`. |
| `apk_tanda_v1` | false | Tambah tanda tangan v1 (JAR) agar APK bisa dipasang di Android 5 dan 6. v2 dan v3 selalu dibuat; v1 menambah waktu tanda tangan. |
| `apk_menu_ringan` | false | Menu W: tambahkan menu game (buka galeri, tambah gold, tampilkan & batasi FPS, atur kontroler, cheat bila `apk_cheat`) ke APK MV/MZ/TyranoScript. Lihat bagian 13. |
| `apk_menu_fps_tampil` | false | Menu game: angka FPS langsung tampil saat game dibuka. |
| `apk_menu_fps_batas` | 0 | Menu game: batas FPS awal, `0` (ikut layar), `60`, atau `30`. Hanya MV/MZ. |
| `apk_menu_galeri_switch` | "" | Menu game: nomor switch galeri MV/MZ bila tidak ketemu otomatis, mis. `21-40,55`. |

Pengaturan tersimpan di `_kerja/pengaturan.json`.

**Pengatur laju AI** (diubah langsung di `pengaturan.json`):

| Kunci | Bawaan | Keterangan |
|---|---|---|
| `penyedia_utama` | gemini | `gemini` / `groq` / `openrouter`. Selalu dipakai lebih dulu. Penyedia lain hanya dipakai bila yang utama kena limit lama / habis. |
| `tunggu_utama` | 10 | Detik menunggu penyedia utama yang hanya sedang menjaga jarak, sebelum pindah ke penyedia lain. |
| `paralel_model` | 2 | Request bersamaan per key+model. Jarak antar awal request tetap dijaga. |
| `pekerja` | 0 | 0 = otomatis: 3 per key (maks 16). |

| `openrouter_gratis` | true | OpenRouter: hanya model gratis (akhiran `:free`). Matikan bila akun punya saldo dan ingin model berbayar. |
| `model_openrouter` | (daftar) | Model OpenRouter yang didahulukan. |

**OpenRouter.** Satu key (`sk-or-…`, dari openrouter.ai/settings/keys) membuka puluhan model: DeepSeek, Qwen, Llama, Gemma, GPT-OSS, Mistral. Daftar model gratis diambil langsung dari server OpenRouter setiap kali pengatur AI dibangun: hanya model teks dengan konteks minimal 16 ribu token, diurutkan dari `model_openrouter`, lalu model yang terbukti bagus untuk terjemahan, lalu konteks terpanjang (maksimal 12 model). Bila daftar gagal diambil, daftar bawaan dipakai. Tanpa saldo, model gratis dibatasi sekitar 20 request/menit dan 50 request/hari per akun (1000/hari bila akun pernah diisi saldo minimal $10). Saat batas harian gratis habis, semua model `:free` untuk key itu dihentikan sampai besok dan penyedia lain dipakai. Key bisa ditambah lewat menu pengaturan **40**, Pengaturan di aplikasi, atau variabel lingkungan `OPENROUTER_API_KEY`.

Laju tiap model dipelajari dari limit yang pernah terjadi dan disimpan di `_kerja/laju_ai.json` (boleh dihapus untuk mulai dari awal). Untuk Groq, sisa kuota per menit dibaca dari server, jadi program menunggu sebelum kena limit.

**Hemat kuota saat Perbaikan.** Baris yang gagal cek diulang bersama, bukan per baris: kelompok dicoba 2 kali, lalu 1 kali lagi di penyedia lain, lalu diakhiri. Hasil terakhir dipakai, atau teks asli bila kodenya rusak, dan dicatat di `periksa.txt`. Kelompok hanya dibelah bila masalahnya di batch: ditolak, terlalu besar, atau banyak baris hilang dari balasan. Request 1–3 baris membawa ringkasan cerita yang dipersingkat. Sebab gagal cek ditampilkan sebelum Perbaikan, dan ringkasan akhir menampilkan **Pemakaian AI** (request per penyedia dan perkiraan token).

---

## 10. Mengatasi masalah

| Gejala | Solusi |
|---|---|
| Setelah inject, tombol menu hilang atau item tidak bisa dipakai | Menu 4 → **Lepas bagian** `menu_sistem` atau `database/...`. Pastikan `db_mode` = `aman`, lalu Ekstrak ulang. Periksa `perlu_tinjau/database_dirujuk.json`. |
| Ada `[VERIFIKASI GAGAL]` saat inject | File itu sudah dikembalikan ke asli secara otomatis, jadi game tetap aman. Biasanya penyebabnya file data custom; tambahkan ke Pengaturan 14 bila terus terjadi. |
| Kalimat Inggris masuk "bahasa lain" | Pastikan Bahasa sumber (Pengaturan lanjutan › 5) sudah Inggris, lalu buka editor: tanda yang keliru dilepas otomatis. Jalankan Terjemahkan. Untuk satu baris: buka `bahasa_lain.json`, tekan **Bukan bahasa lain**. |
| `<br>` muncul di terjemahan | Otomatis dirapikan saat simpan dan inject; editor menandainya di **Perhatian**. |
| Kalimat VX Ace tidak terekstrak semua | Menu 14 (cek cakupan) membuat `cakupan.txt` berisi teks yang belum terambil. Aktifkan Pengaturan 19 untuk Comment/Script. |
| Pembicara salah | Koreksi di editor (chip 🗣). Koreksi ini dipertahankan saat Ekstrak ulang. |
| Ingin membatalkan semua | Menu 4 → 5. Terjemahan di `teks/` tetap aman. |
| `Verifikasi RGSS tidak berjalan` | Hanya terjadi bila Pengaturan `rgss_mesin` diubah ke `"ruby"`: cek `ruby -v`, atau kembalikan ke `"python"` (bawaan, tanpa Ruby). |
| Model sering gagal format | Pengaturan 26 → `baris`, atau coba model lain (menu 11). |
| Hasil kamus salah konteks | Di editor, nilai baris itu **Khusus** (lalu sunting), atau kosongkan dan nilai Khusus agar AI menerjemahkan ulang dengan konteks. |
| Suntinganku belum menyebar ke baris lain | Di file yang sama: tombol **Terapkan ke kalimat kembar**. Di file lain: jalankan menu 2 (hanya baris yang berasal dari kamus/kembar yang diganti). |
| Menu tampil teks Jepang lagi setelah menu 2 | Terjemahannya terlalu lebar untuk kotak menu, jadi dikembalikan ke asli. Filter **UI dikembalikan ke asli** di editor, isi versi pendek, atau naikkan Pengaturan 30. |
| APK hasil tidak bisa dipasang | Pasang `apksigner openjdk-17`, lalu menu K lagi. Pemasangan pertama: uninstall game asli dulu (tanda tangan berbeda). `.apks` dipasang dengan SAI. |
| Godot: teks belum berubah di game | Pilih bahasa yang diterjemahkan (pesan saat Ekstrak, biasanya English) di pengaturan game. Teks di skrip C# (`.cs`/dll) dan skrip terenkripsi (`.gde`) tidak ikut. |
| Unity: "UnityPy belum terpasang" | `pip install UnityPy`. Game IL2CPP: teks di aset dan kalimat di `global-metadata.dat` (bila tidak dienkripsi). |
| Kamus global berisi hasil buruk dari satu game | Menu 9 → **Hapus kontribusi game ini**, perbaiki di editor, lalu Inject lagi. |

---

## 11. Godot

- **Dikenali**: folder berisi `.pck` (atau `.exe`/biner dengan pck tertanam), atau folder proyek Godot yang belum dikemas. Godot 3 dan Godot 4 (format pck v1 sampai v4, Godot 4.7). PCK di program yang ditandatangani dicari lewat bagian `pck` di kepala program, dan ukuran bagian itu disesuaikan saat Inject. Juga: `.sparsepck` Android (Godot 4.5+, isinya file lepas; ukuran tiap file dicatat ulang), `.obb`, paket macOS (`Game.app/Contents/Resources`), dan PCK tambahan di subfolder.
- **Yang diterjemahkan**:
  - Tabel terjemahan bawaan (`.translation`, termasuk versi teroptimasi). Program menimpa **satu bahasa yang sudah ada** (bawaan: English, atau sesuai Pengaturan 5). Di dalam game, pilih bahasa itu; isinya menjadi bahasa Indonesia.
  - Teks di scene dan resource (`text`, `tooltip_text`, `placeholder_text`, `dialog_text`, `title`, dan sejenisnya), baik `.tscn/.tres` maupun `.scn/.res` biner.
  - Properti buatan game (`penerjemah_bagian/godot_isi.py`): string di skrip `@export`, larik, kamus, dan resource bersarang dikelompokkan per skrip pemilik + jalur properti, lalu dinilai dari semua isinya di seluruh game (kalimat atau kode). "name" yang bersebelahan dengan "description" dianggap nama barang. Trek animasi diambil hanya bila mengubah properti teks (`Label:text`).
  - Skrip (`penerjemah_bagian/godot_skrip.py`): `.gd` teks dan `.gdc` terkompilasi yang tidak terenkripsi (Godot 3 versi 12-13, Godot 4.3+ versi 100-101) dibaca jadi token, lalu tiap string dilihat pemakaiannya: `tr()`, properti/fungsi teks, argumen fungsi (`say("Mira", "...")` hanya argumen kalimatnya; nama jadi pembicara), kunci kamus, larik, variabel, nilai balik, sinyal (`tampil.emit`, `emit_signal`), dan `call("fungsi", ...)`. Yang dibandingkan (`==`, `in`, pola `match`, indeks kamus) tidak diambil sendiri; bila teks tampil yang sama dibandingkan di skrip (pilihan `"Go back"` lalu `if r == "Go back"`), Inject mengganti pembandingnya dengan terjemahan yang sama, dan bila tidak semua kemunculannya bisa diganti, teks itu dibiarkan.
  - File teks: JSON (juga per field buatan game), CSV/TSV, XML, TXT, `.dlg`, `.yarn`, ink, `.cfg`, `.dtl` (Dialogic), `.dialogue` (Dialogue Manager), dan tabel `.po`.
  - Teks scene yang ternyata kunci tabel (mis. `MENU_START`) tidak diterjemahkan dua kali; isinya diterjemahkan lewat tabel. Bila kuncinya berupa kalimat dan bahasa cadangan game tidak punya tabel, kalimat itulah yang diterjemahkan. CSV data yang diimpor Godot sebagai "bahasa" palsu (`line`, `speaker`) dilewati.
  - Item OptionButton/ItemList/PopupMenu (`popup/item_N/text`, `item_N/text`, larik `items` Godot 3) dan judul tab (`tab_N/title`).
- **Terkunci dan rusak**: PCK dengan daftar terenkripsi, file terenkripsi di dalam PCK, skrip `.gde`, PCK terpotong, dan format PCK yang lebih baru dikenali, disebut namanya beserta apa yang tidak ikut, dilewati, dan tidak disentuh saat Inject; file lain tetap diproses.
- **Tidak ikut**: teks yang ditulis di skrip C# (Godot .NET).
- **Inject**: pck dibangun ulang dari salinan asli di `_asli/`. Pulihkan (menu 4) mengembalikan pck asli.
- **AI memilah teks per properti** (`ai_pilah`, sama dengan Unity di bagian 13): string scene dan resource (`.tscn/.tres`, `.scn/.res`) dikelompokkan per `Godot:<tipe node atau resource>:<properti>` (mis. `Godot:Label:text`, `Godot:QuestData:lines.hint`; tipe resource memakai `script_class` bila ada, `?` untuk node turunan). Prinsip dua penilai, kalau ragu lewati, cache per game, pustaka bersama dan kamus jangan diterjemahkan sama persis dengan Unity. Tabel terjemahan, JSON dan file dialog tidak dinilai. Uji muat: file hasil Inject dibaca ulang dan tiap terjemahan dari properti tambahan AI harus terbaca kembali. Bila gagal, file ditulis tanpa kelompok AI itu (terjemahan lain di file yang sama tetap masuk) dan kelompoknya masuk kamus.
- **GameMaker dan Unreal tidak dinilai AI per field**: tabel teks GameMaker (STRG) tidak menyimpan nama field atau objek pemakainya, jadi tidak ada kelompok untuk dinilai. `.locres` Unreal berisi teks tampilan saja. Kamus jangan diterjemahkan tetap berlaku untuk keduanya.

---

## 12. Batas lebar teks menu dan penyebaran nilai

### Batas lebar UI (RPG Maker)

- Berlaku hanya untuk teks yang kotaknya sempit: istilah System (perintah, istilah dasar, parameter, tipe, elemen, mata uang) dan nama item/skill/senjata/armor/aktor. **Dialog dan deskripsi tidak dibatasi.**
- Lebar dihitung per kolom: huruf Jepang/Cina/Korea = 2, huruf Latin = 1, kode kontrol = 0.
- Batas = lebar asli × toleransi (Pengaturan 30, bawaan 130%), dengan batas minimum: perintah 8, nama aktor 10, nama item/skill 14.
- Batasnya dikirim ke AI di prompt. Bila hasilnya tetap lebih lebar, baris itu **dikembalikan ke teks asli**; terjemahan AI disimpan (`tl_ai`) dan baris ditandai `ui_kembali`.
- Baris yang kamu sunting sendiri atau sudah dinilai **tidak pernah dikembalikan**; hanya diberi peringatan di `periksa.txt`.
- Baris yang dikembalikan tidak masuk kamus dan tidak diterjemahkan ulang otomatis. Semua dicatat di `periksa.txt`.

### Nilai menular ke file lain (menu 2)

- Saat menu 2 dijalankan, baris di **file lain** yang kalimat aslinya setara **dan** terjemahannya persis sama ikut mendapat nilai dari baris yang sudah kamu nilai, selama baris itu belum dinilai.
- Bila sumbernya bernilai berbeda-beda (mis. Benar di satu file, Netral di file lain), nilai **tidak disebar** dan dicatat di `periksa.txt`.
- Jumlahnya tampil di ringkasan menu 2 (*Nilai menular*).

---

## 13. Unity dan APK

### Unity

- **Butuh**: `pip install UnityPy`.
- **Dikenali**: folder `<Nama>_Data` (PC) atau `assets/bin/Data` (Android). Mono dan IL2CPP.
- **Yang diterjemahkan**:
  - TextAsset berisi JSON, CSV (kolom bahasa sumber), atau teks/skrip dialog.
  - I2 Localization (kolom bahasa sumber ditimpa).
  - Unity Localization (StringTable bahasa sumber; tabel satu koleksi per bahasa dipasangkan lewat `m_Id`).
  - **Game berbahasa banyak** (I2, StringTable, CSV): baris yang kosong di bahasa sumber diambil dari bahasa lain (urutan: sumber, en, ja, zh, ko). Pengaturan **Slot bahasa di game Unity berbahasa banyak** (`unity_slot_bahasa`, bawaan kosong = slot bahasa sumber) menulis terjemahan ke slot bahasa lain (mis. `fr`): bahasa asli tetap utuh, dan di dalam game pemain memilih bahasa itu. Tabel yang tidak punya slot tersebut ditulis ke slot sumber dan dilaporkan. Saat Inject, isi slot tujuan dicek sama dengan saat Ekstrak (`asli_slot`). Ekstrak mencetak jumlah baris per bahasa.
  - Komponen bertypetree seperti TextMeshPro (`m_text`) dan field teks lain.
- Aset `.split0/.split1/...` digabung lalu dipecah lagi dengan ukuran yang sama. Bundle (`.bundle`, Addressables) diproses. Bila bundle berubah, CRC dinolkan di semua `catalog*.json` (termasuk varian dan katalog rujukan di `StreamingAssets/aa`) dan di `catalog.bin` Addressables 2.x (hanya pada rekaman yang menunjuk nama dan ukuran asli bundle; bila tak ketemu, dilewati dengan peringatan). `catalog.hash` ikut diperbarui. Mati: `unity_addressables_crc`.
- **Teks di kode IL2CPP**: kalimat di tabel string literal `global-metadata.dat` ikut diambil ke bagian **Teks di kode (IL2CPP)** (hanya yang berbentuk kalimat: minimal dua kata atau berhuruf Jepang/Mandarin/Korea; nama file, kunci, format dan SQL dilewati). Inject menulis semua literal ke blok data baru di ujung file dan memperbarui header serta tabel, jadi bagian metadata lain tidak bergeser; hasilnya diperiksa literal demi literal. Metadata yang dienkripsi game dilewati. String yang dipakai game sebagai kunci bisa ikut terambil: bila perilaku game berubah, lepas bagian itu dari Inject. Mati: `SET unity_teks_kode false`.
- **Teks di kode Mono**: string di `Assembly-CSharp*.dll` (heap #US) masuk bagian **Teks di kode (Mono)**, dengan saringan yang sama seperti IL2CPP. Kata UI pendek yang umum (OK, Cancel, Shop) ikut diambil (`unity_il2cpp_kata_pendek`). Terjemahan yang tidak lebih panjang ditulis di tempat (sisa diisi spasi). Yang lebih panjang ditaruh di blok metadata baru di ujung DLL dan setiap `ldstr` diarahkan ke sana (`unity_mono_blok_baru`; bila dimatikan atau kode method tak terbaca, baris yang lebih panjang dilewati dengan alasan). DLL dibaca ulang dan diperiksa setelah ditulis; bila gagal, DLL asli dipakai lagi dengan pesan `[VERIFIKASI GAGAL]`. Mati: `SET unity_mono_kode false`.
- **Versi metadata IL2CPP**: v16 sampai 31, 35, 38, 39, dan 104 sampai 108 (Unity 6.x); versi lain dilewati dengan pesan `IL2CPP metadata versi X belum didukung`. Literal bawaan mesin Unity disaring dengan daftar sidik.
- **Teks per field tanpa AI** (`unity_pilah_lokal`, bawaan aktif; `penerjemah_bagian/unity_tata_letak.py`): susunan field MonoBehaviour disusun dari DLL (Mono) atau metadata + biner (IL2CPP), termasuk SerializeReference, lalu tiap field dinilai dari semua isinya di seluruh game: kalimat tampil, label yang beragam, atau kode. String di kode C# dilihat pemakaiannya lewat IL (`penerjemah_bagian/unity_il.py`): yang masuk `text`/fungsi tampil diambil, yang masuk `GameObject.Find`, `Debug.Log`, `Animator.Play` tidak.
- **Terkunci, rusak, dan format baru** (`penerjemah_bagian/berkas_terkunci.py`, juga dipakai Unreal dan Godot): file yang tidak terbaca dinilai dari kepala dan sebaran bytenya, lalu disebut namanya, apa masalahnya, dan apa yang tidak ikut. File terkunci dilewati tanpa menghentikan file lain dan tidak ditulis ulang saat Inject.
- **XOR ringan**: metadata IL2CPP dan bundle yang di-XOR game dengan kunci 1 sampai 4 byte dibuka di memori, lalu dienkripsi lagi dengan kunci yang sama saat Inject (kunci dicatat di `enkripsi.json` folder kerja). Mati: `unity_deteksi_xor`.
- **UI Toolkit**: atribut `text`, `label`, `title`, `tooltip`, `placeholder-text` di UXML dan string di USS, baik file lepas, TextAsset, maupun VisualTreeAsset. Mati: `unity_ui_toolkit`.
- **TextAsset `.bytes` dan StreamingAssets**: encoding dikenali (BOM, UTF-8, UTF-16 LE/BE, Shift-JIS, GBK) dan file ditulis balik dengan encoding yang sama. Baris yang hurufnya tidak ada di encoding itu (mis. emoji di file Shift-JIS) dilewati dengan alasan. File `.txt .json .csv .xml .tsv .ini .bytes .dat` di `StreamingAssets` (PC) atau langsung di `assets/` (APK, kecuali `bin/` dan `aa/`) ikut diambil; isi biner dilewati diam-diam. Mati: `unity_streaming_assets`.
- **MonoBehaviour tanpa typetree (game Mono)**: nama dan urutan field disusun ulang dari DLL di folder `Managed`, lalu dipakai hanya bila pembacaan data objek berakhir tepat di ujungnya (selain itu pindai biner biasa). Field yang diambil: nama yang mengandung `text`, `message`, `title`, `description`, `name`, `label`, `caption`, `tooltip`, `hint`, `note` dan sejenisnya; field internal Unity (`m_Name`, `m_Script`, `m_ClassName`, ...) serta nilai berupa GUID, jalur atau pengenal dilewati. Teks di atas 500 huruf yang mencampur Jepang dan Latin dipecah per paragraf. Data besar di field teks dan `byte[]` berisi teks masuk `perlu_tinjau/database_dirujuk.json` dan tidak disuntik otomatis. `ignore_field`/`allow_field` di `aturan_unity.txt` ikut berlaku. Mati: `unity_pindai_bernama`.
- **ForceText YAML**: `.prefab`, `.unity`, `.asset` berformat teks (diawali `%YAML`) diurai per baris dengan Python murni (aplikasi tidak membawa PyYAML). Hanya nilai string yang diganti, jadi baris lain dan komentar tetap utuh. Hasil di `dialog/<file>_Kumpulan_NNN.json`. Mati: `unity_force_text`.
- **Cek huruf font TextMeshPro**: font asset TMP dicatat saat Ekstrak. Saat Inject, huruf terjemahan yang tidak ada di font komponennya (termasuk fallback-nya) dilaporkan `font <nama> tidak punya glyph untuk: ...` dan barisnya ditandai **cek** di editor. Inject tetap jalan; font dinamis dianggap bisa menambah huruf sendiri. Mati: `unity_cek_glyph_tmp`.
- **Bundle tanpa teks**: bundle yang hanya berisi Texture2D, VideoClip, AudioClip, Shader atau Mesh tidak dibuka (dicatat `dilewati (tanpa teks)`). Hanya kepala, block info dan daftar tipe yang dibaca; bila ragu, bundle tetap dibuka. Mati: `unity_lewati_bundle_tanpa_teks`.
- **Cache hasil baca per bundle** (`_cache_unity/` di folder kerja): Ambil teks ulang, mis. setelah HP kehabisan memori atau aplikasi tertutup di tengah jalan, tidak membuka lagi bundle yang sudah dibaca. Hanya bundle yang dibacanya lama (≥ 1,5 detik) yang disimpan, ditulis langsung ke file tanpa disusun dulu di memori: bundle kecil lebih murah dibuka ulang daripada ditulis ke cache, dan menyimpan semuanya membuat Ambil teks pertama terasa berat di HP. Hasilnya (teks, calon AI, isi aset, StringTable, statistik, font) dipakai ulang. Kunci cache: isi program, pengaturan (kecuali key/tema/notifikasi), `aturan_unity.txt`, `enkripsi.json`, tata letak DLL Mono, serta ukuran dan waktu ubah file bundle; salah satu berubah = bundle itu dibaca ulang. Dihapus oleh Pembersihan menyeluruh. Mati: `unity_cache_baca`.
- **Memori HP** (aplikasi Android): blok LZ4 dibuka inti Rust langsung ke penampung, UnityPy bawaan aplikasi menulis blok ke satu penampung (bukan digabung), dan bundle yang menurut kepalanya butuh memori melebihi yang tersisa (`/proc/meminfo` MemAvailable) dilewati dengan keterangan di ringkasan Ambil teks. Mati: `unity_cek_memori`.
- **WebGL Brotli**: `.unityweb` berkompresi Brotli dibuka dan dikemas ulang (kualitas 5, jendela dan komentar Unity sama) lewat inti Rust. Tanpa inti Rust terbaru, file itu dilewati dengan pesan `Brotli WebGL butuh inti Rust terbaru; perbarui aplikasi`. Mati: `unity_webgl_brotli`.
- **File bagian**: banyak game Unity menyimpan satu kalimat per objek MonoBehaviour. Objek-objek dikumpulkan **per aset asal** ke `dialog/<folder>_<aset>_Kumpulan_NNN.json`. Aset asal adalah jalur container UnityPy (mis. `assets/dialog/bab1.asset`), atau file aset/level/bundle bila objek tidak punya container. Objek dari aset berbeda tidak pernah digabung, jadi kalimat sebelum dan sesudah yang dikirim ke AI tetap satu adegan. Di dalam satu aset dipecah per sekitar 300 baris, dan satu objek tidak pernah dipecah. Objek yang sudah punya Kumpulan tetap di sana walau jumlah baris berubah; objek baru masuk Kumpulan baru. Proyek lama (termasuk Kumpulan 1.3.6e yang lintas aset) disusun ulang otomatis saat dibuka: terjemahan, tanda `bukan kode`, tanda **Selesai diperiksa**/**Diedit**, pilihan bagian Inject, dan cakupan Uji main ikut pindah (file kumpulan baru bertanda selesai hanya bila semua file asalnya sudah selesai). Inject tetap per objek.
- **Saringan kode satu sumber**: baris kode (nama tipe .NET, pengenal, jalur file, hash/GUID, teks bawaan seperti `New Text`) dipindah ke `dilewati.json` saat Ekstrak dan sebelum Terjemahkan, jadi tidak dikirim ke AI. Baris yang kamu tandai **Bukan kode: terjemahkan** di editor tidak pernah disaring lagi. Saat Inject, Unity tidak menyaring ulang dengan pola kode; yang diperiksa hanya hal yang bisa merusak game: tag (`<color=...>`), placeholder (`{0}`, `%s`), kode `\n`, kurung `[..]`, dan nama tipe .NET di tengah kalimat (spasi yang hanya bergeser di sekitar titik dipulihkan otomatis). Alasan baris yang dilewati ditulis rinci di `inject_dilewati.txt`, mis. `kode/tag game berbeda dari asli (placeholder hilang: {0})`.
- **Aturan per game `aturan_unity.txt`** (di folder kerja game, dibuat otomatis berisi contoh dalam komentar; bisa diubah dari **Opsi & aturan ambil teks**). Satu aturan per baris, `#` = catatan. Berlaku saat Ekstrak dan Inject:

  | Aturan | Arti |
  |---|---|
  | `ignore_asset: <pola>` | Lewati aset yang cocok (pola `*`/`?`): nama file aset, jalur container, atau nama objek (`m_Name`). |
  | `allow_asset: <pola>` | Izinkan aset walau cocok dengan `ignore_asset`. |
  | `ignore_field: <nama>` | MonoBehaviour (bertypetree, nama field dari DLL Mono, atau YAML): jangan ambil field ini (mis. `speakerId`, `key`). |
  | `allow_field: <nama>` | MonoBehaviour bertypetree: ambil semua teks di field ini walau biasanya dilewati. |
  | `ignore_text: <regex>` | Abaikan baris yang cocok dengan regex Python. |

  Baris dari ekstrak lama yang kini ditolak aturan dicatat saat Inject sebagai `diblokir aturan_unity.txt (...)` dan teks aslinya dipakai.
- **path_id ganda dalam satu bundle**: `data.unity3d` (Android) berisi beberapa file serial dan path_id hanya unik per file. Sejak versi ini tiap baris menyimpan nama file serialnya (`sf`) dan Inject, verifikasi serta pembatalan objek memakai pasangan (file serial, path_id). Dulu objek lain dengan path_id sama bisa ikut tertimpa, dan saat verifikasi gagal isi satu objek dipakai untuk mengembalikan objek lain, sehingga TextAsset rusak dan game tertutup saat dibuka. Baris lama tanpa `sf` di path_id ganda hanya dipasang bila tepat satu objek cocok jenisnya; selain itu dilewati dengan pesan "Ambil teks ulang".
- **CRC di `<bundle>.manifest`**: sebagian game memuat bundle dengan CRC yang tertulis di berkas teks `.manifest` hasil build. Bundle yang diubah lalu ditolak dan game macet di layar memuat. Setelah Inject, angka `CRC:` di manifest ikut diperbarui. Cara hemat memori tidak mengubah blok asli dan hanya menambah blok tanpa kompresi di akhir, jadi CRC baru = CRC asli dilanjutkan dengan data tambahan itu. Bundle kecil (≤ 64 MB) dihitung penuh, dan manifest hanya ditulis bila CRC bundle asli sama dengan angka di manifest asli. Pengaturan `unity_crc_manifest` (bawaan aktif).
- **Simpan ulang harus persis**: sebelum objek bertypetree diubah, objek itu disimpan ulang tanpa perubahan. Bila hasilnya tidak sama persis dengan aslinya (struktur yang tidak didukung UnityPy), objek dibiarkan dan barisnya masuk daftar dilewati.
- **Ukuran bundle diperiksa game**: sebagian game (mis. port Android yang menyalin bundle dari APK ke penyimpanan HP) membandingkan salinan dengan ukuran bundle aslinya dan menolak bundle hasil Inject ("Content unpack was incomplete"), lalu macet di layar memuat. Bila ukuran bundle berubah, Inject mencetak ukuran lama dan baru, mencari angka ukuran asli di data game (MonoBehaviour di file aset ≤ 64 MB, int64/int32 rata 4 byte; berkas teks .json/.txt/.xml/...) dan menggantinya dengan ukuran baru. Bila tidak ada di data, global-metadata.dat dan libil2cpp.so (pasangan instruksi MOVZ/MOVK) hanya diperiksa untuk laporan; kode game tidak diubah. Pengaturan `unity_sesuaikan_ukuran` (bawaan aktif).
- **Pembacaan menyeluruh (Ambil teks)**: tiga tahap. (1) Baca semua: setiap string berhuruf di setiap MonoBehaviour, bertypetree (`t/jalur`) maupun biner (`b/offset`), dicatat ke peta teks `unity_isi_aset.txt` dengan asal (file::path_id, kelas) dan status diambil / calon AI / dilewati + alasan, lalu diringkas di log ("Pembacaan menyeluruh: ..."). (2) Pilah: aturan engine, kamus jangan diterjemahkan dan AI pemilah. (3) Kemas ulang aman: file aset berisi teks dibuka-simpan-buka tanpa perubahan; semua objek harus sama (`uji_kemas_ulang.json`, file yang gagal diberi peringatan saat Inject). Pemeriksaan bawaan game dicatat di `integritas.txt`: katalog Addressables, CRC di `.manifest`, berkas `.hash`, angka ukuran bundle ≥ 4 MB di data/kode game, dan pesan pemeriksaan di tabel string IL2CPP. Pengaturan `unity_peta_lengkap`, `unity_uji_kemas_ulang`, `unity_cek_integritas`, `unity_cek_ukuran_bundle` (bawaan aktif). Batas: data terenkripsi tidak dibuka; teks di kode IL2CPP hanya lewat tabel string literal; angka ukuran/CRC di kode game hanya dilaporkan.
- **Inti bersama untuk engine lain** (`baca_menyeluruh.py`): setelah Ambil teks, semua file game selain gambar/suara/video/pustaka (≤ 256 MB per file, ≤ 1 GB total) dibaca mentah; kalimat yang terlihat (UTF-8, UTF-16LE, Shift-JIS) dibandingkan dengan teks yang diambil engine, lalu ditulis ke `cakupan_teks.txt` per file (terlihat / belum + contoh). File terkompresi/terenkripsi (entropi tinggi) dicatat tanpa dibuka. Berlaku untuk semua engine kecuali Unity (punya peta sendiri) dan game web (MV/MZ/Tyrano). Setelah Inject, berkas indeks kecil (.json/.txt/.xml/.md5/...) yang berisi hash MD5/SHA1/SHA256 berkas game asli yang berubah diganti ke hash berkas baru; angka ukuran (≥ 100000) hanya diganti di berkas yang juga menyebut nama berkasnya. Pengaturan `pindai_cakupan`, `perbarui_integritas` (bawaan aktif).
- **Pembaca arsip per engine**: peta cakupan juga membaca ISI arsip lewat pembaca engine: Godot PCK (termasuk resource RSCC terkompresi), Kirikiri XP3 (skrip .ks/.tjs/.csv, samaran teks dibuka), Wolf RPG .wolf (butuh inti Rust), Unreal .pak (zlib/gzip; Oodle dan AES dilewati). Arsip itu tidak dipindai mentah lagi supaya tidak terhitung dua kali.
- **Uji kemas ulang per engine** (saat Ambil teks, `uji_kemas_ulang.json`): Godot: PCK dibangun ulang tanpa perubahan lalu semua berkas dibandingkan (PCK ≤ 512 MB dan ruang cukup). Kirikiri: patch .xp3 ditulis dari skrip asli lalu dibaca lagi. Wolf: arsip dibangun ulang lewat inti Rust lalu dibuka lagi. Unreal: setiap .locres ditulis ulang dan dibaca lagi, patch .pak ditulis lalu dibaca. GameMaker: data.win dicek berakhir di chunk terakhir (syarat terjemahan yang lebih panjang) dan penunjuk STRG sah. Pengaturan `uji_kemas_ulang`.
- **Aturan bawaan & skema engine untuk AI**: aturan bawaan jangan diterjemahkan (semua engine, `jangan_terjemah_bawaan`): nama bahasa di pemilih bahasa ("日本語", "English", ...), akun media sosial (@nama), kode bahasa (ja-JP). Skema engine (`ai_pilah_skema`): jalur field yang sifatnya pasti diputuskan tanpa AI, misalnya Naninovel PrintText.Text/AddChoice/ManagedTextProvider.defaultValue = teks, CommentScriptLine/LabelScriptLine/Goto/Path/AuthorId = teknis, UnityEvent = teknis; Godot text/tooltip_text kontrol UI = teks, name/animation/script/*_path = teknis. Petunjuk skema ikut dikirim ke AI untuk kelompok lain. Kamus jangan diterjemahkan dan keputusan pengguna tetap menang.
- **AI memilah teks per jalur field** (`ai_pilah`, bawaan aktif, butuh key AI; juga untuk Godot, lihat bagian 11). Saat Ekstrak, teks MonoBehaviour dikelompokkan per jalur field `Kelas:jalur` (mis. `DialogueData:lines[].text`; kelas dari MonoScript, indeks larik disamakan). AI menilai tiap kelompok dari 8 contoh nilainya: `kalimat`, `nama`, `ui`, atau `teknis`, dengan tingkat yakin. AI tidak pernah melihat byte aset, dan satu keputusan berlaku untuk seluruh kelompok. Yang dinilai: field yang sudah diambil aturan lama, dan field yang aturan lama lewati tapi isinya berbentuk kalimat (ada spasi atau berhuruf Jepang/Cina/Korea; id, jalur, GUID dan kode tidak ikut). Tabel lokalisasi, skrip Naninovel, komponen teks UI, teks di kode dan TextAsset tidak dinilai.
  - Field baru diambil hanya bila penilai pertama yakin `kalimat` (>= `ai_pilah_yakin`, bawaan 80) atau dua model berbeda sama-sama menilai `kalimat`. Nama dan label tidak pernah ditambah otomatis karena sering dipakai kode sebagai kunci. Selain itu field dilewati.
  - Field yang sudah diambil dibuang hanya bila dua model sama-sama menilai `teknis`. Kalau ragu, keputusan aturan lama dipakai.
  - Di dalam kelompok yang diambil, nilai yang berupa jalur, GUID atau kode tetap disaring.
  - Tanpa key AI atau bila AI gagal, hasil sama persis dengan tanpa fitur ini. Waktu tunggu limit AI saat Ekstrak dibatasi sekitar 2 menit per permintaan.
  - Keputusan disimpan di `ai_pilah.json` (folder kerja game), jadi Ambil teks berikutnya tidak memakai kuota lagi. **Nilai ulang** di Opsi & aturan ambil teks menghapusnya.
  - **Uji muat setelah Inject**: file aset yang berisi terjemahan dari field tambahan AI dibuka lagi dari disk (XOR/WebGL dibuka, UnityPy memuat ulang) dan tiap objek yang diubah dibaca. Bila gagal, file disuntik ulang dari salinan asli tanpa field tambahan itu, field-nya ditandai `lewati` dan masuk kamus. Game tidak dijalankan: memutar game Unity di latar belakang HP tidak bisa dilakukan, jadi yang diuji adalah pembacaan aset seperti saat dimuat.
  - **Pustaka bersama** (`_kerja/_pustaka/unity_field.json`): field yang disepakati dua model sebagai `teknis`, dan field tambahan AI yang lolos Inject dan uji muat, dipakai untuk game lain dengan kelas skrip yang sama tanpa bertanya ke AI. Kelompok tanpa kelas skrip (`MonoBehaviour:`) tidak dibagi.

### Bahasa asal dan Cek mutu pilih banyak

- Dengan bahasa asal dipilih (penyaringan aktif), baris yang jelas bukan bahasa itu dibiarkan asli. Untuk bahasa asal beraksara sendiri (Jepang, Korea, Mandarin), teks yang hanya berhuruf Latin juga dianggap bahasa lain, termasuk label pendek seperti `Q.SAVE`, `SETTINGS`, `Extra Large` yang dulu terdeteksi "tidak jelas" lalu ikut diterjemahkan. Terjemahan lama baris seperti itu dikembalikan ke teks asli saat Terjemahkan berikutnya. Suntingan manual dan baris yang ditandai **Bukan bahasa lain** tidak disentuh.
- **Cek mutu**: tiap kelompok punya **Pilih beberapa** → centang kalimat atau **Pilih semua** (kalimat yang tampil, maks 80 per kelompok), lalu **Terjemahkan ulang** atau **Biarkan asli**. Biarkan asli menandai baris "jangan diterjemahkan" dan menambahkan teksnya ke kamus jangan diterjemahkan game ini.

### Kamus jangan diterjemahkan (semua engine)

`jangan_terjemah.txt` di folder kerja game, ditambah kamus bersama `_kerja/_pustaka/jangan_terjemah.txt` untuk semua game. Dicek paling awal saat Ekstrak: yang cocok tidak diambil, jadi tidak pernah dikirim ke penerjemah. Untuk Unity dan Godot juga diblokir saat Inject. Satu isi per baris, `#` = catatan:

| Isi | Arti |
|---|---|
| `teks biasa` | baris yang isinya persis ini (huruf besar/kecil dibedakan) |
| `/regex/` | baris yang cocok dengan regex Python |
| `field: Kelas:jalur` | (Unity) semua teks di field itu |

Field yang dinilai AI sebagai kode/teknis ditulis ke blok otomatis (`# --- otomatis ... ---`). Hapus barisnya bila ternyata itu teks yang tampil di game: keputusan itu diingat dan baris tersebut tidak ditulis lagi. Kedua kamus bisa diubah dari **Opsi & aturan ambil teks** (kini tampil untuk semua engine).

### APK (semua engine yang didukung)

1. **Halaman cek** (saat APK dipilih): engine, status **BISA / KEMUNGKINAN BISA / TIDAK BISA**, dan alasannya. APK yang tidak bisa tidak diproses.
2. **Bongkar**: isi `assets/` (dan OBB) ke folder `<nama>_apk/`. Awalan `x-` Ren'Py Android dilepas otomatis.
3. Ekstrak → Terjemahkan → Inject seperti biasa. Setelah bongkar, program menawarkan **Jalankan semua**; di tahap akhir ada pertanyaan *Cek hasil di editor dulu sebelum dikemas?*.
4. **Kemas APK (menu K)**: APK asli disalin, hanya file yang berubah diganti, lalu dirapikan (zipalign) dan ditandatangani.
   - Hasil: `_apk_hasil/<nama>_id.apk`. APK pecahan (`.apks`/`.xapk`) menjadi `<nama>_id.apks` (pasang dengan **SAI**). OBB masuk folder `_apk_hasil/<nama>_obb/Android/obb/...`, termasuk OBB yang tidak berubah (Android menghapusnya saat game asli di-uninstall). Pasang APK dulu, salin OBB, baru buka game.
   - Yang dijaga: isi yang tidak diterjemahkan dibandingkan dengan APK asli (APK tidak dibuat bila ada yang berbeda), `.so` tanpa kompresi rata 16 KB, file baru mengikuti cara game menyimpan jenis file itu, nama file non-Latin dibaca sebagai UTF-8, salinan yang sama di beberapa bagian ikut diganti, `standalones/` dari `.apks` bundletool tidak ikut. File besar disalin bertahap, tidak dimuat ke memori.
   - Bentuk khusus: Unreal dengan data di `assets/main.obb.png`; Godot dengan OBB berupa PCK; Unity dengan OBB (catatan OBB di `settings.xml` dihitung ulang karena OBB dikemas ulang).
   - Batas: hasil selalu bertanda tangan baru, jadi game yang memeriksa tanda tangannya sendiri, Play Integrity, atau pelindung lain bisa menolak jalan; pemeriksaan itu tidak dilewati. Berkas di atas 4 GB belum didukung.
   - Satu kunci tanda tangan untuk semua game (`_kunci/`). Pemasangan pertama: **uninstall game asli dulu**; update terjemahan berikutnya bisa dipasang di atasnya.
   - Tanpa `apksigner`, APK tetap dibuat tetapi belum bisa dipasang.
   - Tanda tangan v2 dan v3 selalu dibuat. v1 (JAR, untuk Android 5 dan 6) mati secara bawaan karena menghitung ulang hash setiap file; nyalakan di Pengaturan (`apk_tanda_v1`) bila perlu.

### APK dari game PC: RPG Maker MV/MZ dan TyranoScript (menu W)

Game PC berbasis HTML5 dijadikan **aplikasi Android sendiri**: ikon dan nama game, layar penuh, tanpa JoiPlay. Tidak memakai AI dan tidak butuh internet. Semua langkah berjalan di HP.

1. Sumber: folder game, atau salinan hasil **Kecilkan ukuran** (`_android/<game>/`) bila ada. Salinan itu ditawarkan otomatis dan membuat APK jauh lebih kecil. Dari salinan itu hanya media versi kecil yang dipakai; teks, data dan plugin selalu diambil dari folder game (hasil Inject terbaru), jadi tidak perlu Kecilkan ukuran ulang setelah Inject. Bila belum ada, program menawarkan menu 15 lebih dulu (bawaan: tidak); bila game punya video, juga menawarkan batas tinggi 720p untuk kompres kali itu saja.
2. Pertanyaan: **nama aplikasi** (bawaan: judul game dari `System.json` / `Config.tjs`) dan **arah layar** (mendatar / tegak / ikut putaran HP; bawaan dari resolusi game).
3. Program memakai templat `pembungkus.apk`: aplikasi WebView kecil yang memutar game dari `assets/www/` lewat alamat https lokal, sehingga XHR, localStorage, IndexedDB, dan WebAudio bekerja seperti di browser.
   - Nama paket dibuat tetap per game (`com.oct.<nama>.g<kode>`), jadi APK yang dibuat ulang bisa dipasang di atas versi sebelumnya tanpa kehilangan save.
   - Nama paket dan nama aplikasi diganti langsung di `AndroidManifest.xml` biner; ikon diambil dari `icon/icon.png` atau ikon jendela NW.js, atau dibuat dari huruf pertama judul.
   - File runtime NW.js (`Game.exe`, `*.dll`, `*.pak`, `locales/`, `swiftshader/`) dan folder `save/` versi PC tidak ikut.
   - RPG Maker MV: bila game tidak berisi audio `.m4a` (build PC biasanya hanya `.ogg`), skrip kecil `oct_android.js` membuat MV memakai `.ogg` di HP.
   - **Audio kembar tidak ikut**: bila satu suara ada dalam dua format, hanya format yang dipakai engine di HP yang dikemas (MV: `.m4a`, MZ: `.ogg`, dibaca dari `audioFileExt` di kode game). Bila plugin mengubah `audioFileExt`, semua audio tetap ikut.
   - File game ditulis ke APK bertahap (per 1 MB), jadi video besar tidak dimuat utuh ke memori.
4. Hasil: `_apk_hasil/<game>_android.apk`, ditandatangani dengan kunci bersama (sama seperti menu K).

**Menu game (opsional, mati bila tidak dipilih).** Menu ringan dan menu cheat kini digabung jadi satu menu. Saat membuat APK, program bertanya *Tambahkan menu game?* (bawaan: tidak), lalu untuk RPG Maker MV/MZ *Isi juga cheat di menu?* (bawaan: tidak). Game mendapat tombol kecil bulat berlogo NgertiGame (36 px, agak transparan) di pojok kiri atas, yang juga bisa dibuka dengan mengetuk layar memakai 3 jari. Menu ini tidak butuh gamepad virtual. Bila gamepad ada, menu juga punya tombol **Atur kontroler** yang membuka panel 🕹 Atur.

| | RPG Maker MV/MZ | TyranoScript |
|---|---|---|
| Buka galeri | Menyalakan switch yang namanya berbau galeri (回想, ギャラリー, CG, gallery, recollection, …) dari `data/System.json`. Bila tidak ada yang cocok, program meminta nomor switch (`21-40,55`). | Menandai semua CG dari tag `[cg storage=...]` sebagai sudah dilihat, memakai nama variabel `sf` yang dibaca dari kode engine game itu sendiri. Bila tidak ketemu, tombol galeri tidak dipasang. |
| Tambah gold | +10.000 / +100.000 (hanya di dalam game, bukan di layar judul). | Tidak ada (Tyrano tidak punya gold bawaan). |
| Tampilkan FPS | Ya | Ya |
| Batas FPS | Ikut layar / 60 / 30. Kecepatan game tetap normal; berguna di HP 90/120 Hz agar tidak cepat panas dan hemat baterai. | Tidak ada |
| Cheat (bila dipilih) | God mode (HP/MP party dijaga penuh), tembus tembok, pulihkan party, +10 level party. Hanya di dalam game. Scene Debug sudah dibuang. | Tidak ada |

Tombol menu bisa disembunyikan dari menu itu sendiri, tetapi menu selalu bisa dibuka lagi: ketuk pojok kiri atas (tempat tombol tadi, kini tak terlihat), ketuk layar dengan 3 jari (tetap terbaca walau ada jari di gamepad), atau ketuk **☰ Menu** yang muncul di bar atas gamepad selama tombolnya tersembunyi. Di menu, tombol yang sama berubah jadi *Tampilkan tombol menu*. Pilihan FPS dan tombol yang disembunyikan disimpan di dalam aplikasi. Buka galeri butuh dua ketukan supaya tidak tersentuh tanpa sengaja, dan mengubah save sistem game, jadi pakai setelah membuat cadangan bila perlu. Engine lain (Godot, LÖVE, Unity, EasyRPG) belum mendapat menu ini.

Di aplikasi: tombol kembali = Esc (batal/menu) untuk RPG Maker, dan dialog keluar untuk TyranoScript. Audio dan timer JavaScript dihentikan saat aplikasi ditinggal, jadi game tidak memakan baterai di latar. Bila mesin WebView dihentikan Android karena memori penuh, game dimuat ulang otomatis (pesan *Memori penuh, game dimuat ulang*); bila terjadi 3 kali dalam satu menit, aplikasi ditutup dengan pesan. Save tersimpan di dalam aplikasi (tidak ikut save versi PC). Plugin yang memakai fitur khusus PC (Steam, akses file lewat NW.js) bisa tidak berfungsi.

Termux/PC: unduh `pembungkus.apk` dari halaman Releases dan taruh di samping `penerjemah.py` (atau atur variabel `OCT_PEMBUNGKUS`). Penandatanganan butuh `apksigner` (`pkg install apksigner openjdk-17`).

RPG Maker XP/VX/VX Ace, Ren'Py, KiriKiri, Unity, dan engine VN Jepang tidak bisa dibungkus dengan cara ini karena programnya khusus Windows; mainkan lewat JoiPlay atau pemutar sejenis.

---

## 14. Kompres untuk Android (menu 15)

- Gambar PNG, audio (ogg/m4a/mp3/opus), dan video (webm/mp4/ogv) dikecilkan.
- Kualitas turun paling banyak 25%. Bila hasilnya tidak lebih kecil, file asli dipakai.

  | Tingkat | Isi |
  |---|---|
  | ringan | PNG saja, tanpa mengubah tampilan (lossless) |
  | sedang | PNG kualitas ≥85, audio/video bitrate 85% (bawaan) |
  | kuat | PNG kualitas ≥75, audio/video bitrate 75% |

- Aset terenkripsi RPG Maker MV/MZ dibuka lalu dikunci lagi dengan kunci yang sama.
- **Game biasa**: hasil ke `_android/<game>/` (asli aman, bisa sekalian `.zip`), atau timpa di folder game setelah konfirmasi.
- **Buang file khusus PC** (ditanyakan saat menyalin ke `_android/`, bawaan *ya*): untuk game yang hanya dimainkan di Android (JoiPlay/emulator atau APK). Folder game asli tidak disentuh; sisa file itu di salinan lama ikut dihapus.
  - RPG Maker MV/MZ dan TyranoScript versi NW.js: runtime Chromium Windows (`nw.dll`, `*.pak`, `icudtl.dat`, `*.dll`, `locales/`, `swiftshader/`, `Game.exe` > 3 MB). Di JoiPlay pilih `index.html` saat menambah game.
  - Ren'Py: program Python bawaan PC di `lib/` (`windows-*`, `linux-*`, `mac-*`, `py3-windows-*`, …) dan paket `.app` macOS. `renpy/`, `game/`, dan exe kecilnya tetap ada.
  - Semua engine: `Thumbs.db`, `desktop.ini`, `.DS_Store`, `__MACOSX/`.
  - Tidak disentuh: save game, RPG Maker XP/VX/Ace (Game.exe + RGSS*.dll dibutuhkan JoiPlay), KiriKiri, Unity, Godot, dan engine VN (exe-nya bisa berisi data game).
- **Game dari APK**: hasil dipakai setiap Kemas APK. Untuk kembali ke media asli: menu 15 → 0.
- Hasil kompres disimpan di cache, jadi menjalankan ulang hanya memproses file yang berubah.
- **Dihentikan di tengah** (tombol Hentikan / Ctrl+C): antrean dibatalkan, file yang sedang dikompres diselesaikan (beberapa detik), lalu hasil yang sudah jadi dicatat di cache. Menjalankan ulang melanjutkan dari situ. File game baru ditulis setelah semua media selesai, dan setiap file disalin lewat file sementara, jadi tidak ada file setengah jadi, baik di folder game (mode timpa) maupun di `_android/` atau `.zip`.
- Mode timpa mencatat file yang sudah berisi versi kecil (`_kerja/<game>/kompres/ditimpa.json`), jadi menjalankan ulang tidak mengompres file itu dua kali.
- Godot/Unity: hanya media lepas; isi `.pck` atau aset Unity tidak dikompres.
- **Anti-panas** (aplikasi Android): bila status panas HP (Android 10+) sampai *severe* atau suhu baterai ≥ 45 °C, semua proses kompres berhenti sebentar, dicek tiap 15 detik, dan lanjut saat HP sudah dingin atau setelah 10 menit. Bila *Hemat baterai* dimatikan, jeda ini juga mati. Termux/PC tidak terpengaruh.
- **Kompres pelan dan dingin** (`kompres_hemat`, bawaan mati): selalu 1 proses, ffmpeg 1 thread, dan jeda 1 detik sebelum tiap file. Lebih lama, tapi HP tidak cepat panas.

---

## 15. Aplikasi Android: NgertiGame

Semua fitur penerjemah dalam satu aplikasi Android, tanpa Termux. Isinya: Python + `penerjemah.py`, tampilan sentuh, editor terjemahan, alat kompres (ffmpeg, pengganti pngquant/optipng), dan penanda tangan APK.

**Memasang**: unduh dari **Releases** di GitHub (atau artefak build terbaru di tab **Actions**), lalu pasang. Butuh Android 8.0 atau lebih baru. `-arm64.apk` untuk hampir semua HP; `-arm32.apk` untuk HP lama 32-bit.

**Pertama kali dibuka**
1. Beri izin **kelola semua file**. Game disimpan di folder kerja `/storage/emulated/0/NgertiGame` (bisa diganti).
2. Buka **🔑 Pengaturan AI** dan tempel API key (Gemini, Groq, atau OpenRouter; semuanya gratis).

**Memakai**
- **＋ Tambah game**: pilih APK (game Android) atau ZIP berisi folder game PC. Folder game juga bisa disalin langsung ke folder kerja.
- Ketuk game, lalu tekan **⚡ Kerjakan semua otomatis**. Pertanyaan muncul sebagai tombol.
- **Periksa & perbaiki** berisi **Cek mutu** (daftar kalimat bermasalah per kelompok; ketuk untuk membetulkan) dan **Istilah wajib** (nama/istilah yang harus selalu sama).
- **✎ Periksa & perbaiki terjemahan** membuka editor di dalam aplikasi. File dibuka dari daftar, dan **💾 Simpan** langsung menyimpan ke HP. Setelah itu tekan langkah **3**.
- Game dari APK: **📦 Buat APK hasil terjemahan**, lalu **Pasang** atau **Bagikan**. Hapus dulu game asli bila Android menolak karena tanda tangannya berbeda.
- **🗜 Kecilkan ukuran game** memakai ffmpeg dan pngquant bawaan aplikasi.

**Proses di latar belakang**
- Pekerjaan panjang (terjemah, inject, kompres, patch, dll.) berjalan sebagai layanan latar depan Android. Aplikasi boleh ditutup atau layar dimatikan; proses tetap jalan.
- Notifikasi menampilkan nama pekerjaan, **persen kemajuan** dan baris terakhir log, plus tombol **Hentikan** (berhenti dengan aman).
- Bila program menunggu jawaban, notifikasi berbunyi "Menunggu jawabanmu". Saat selesai muncul notifikasi **Selesai / Dihentikan / Ada masalah** (hanya bila aplikasi tidak sedang dibuka).
- Android 13+: izin notifikasi diminta sekali saat pekerjaan pertama. Bila ditolak, Pengaturan menampilkan tombol **Aktifkan notifikasi**.

**Fitur tambahan (1.0.6)**
- Tombol **(?)** di samping fitur baru (aplikasi dan editor) membuka penjelasan singkat fungsinya, tanpa perlu membuka panduan.
- **Tampilan** (Pengaturan → Tampilan): mode **Ikuti HP / Terang / Gelap**, **warna aksen** (biru, hijau, ungu, oranye, merah muda, merah) dan **ukuran huruf** (Kecil 90%, Normal, Besar 115%, Sangat besar 130%; memakai `textZoom` WebView). Berlaku di aplikasi, editor dan panduan; disimpan di `localStorage` (`oct_tampil`). Bilah status/navigasi Android ikut gelap/terang.
- **Status kuota per key** (Pengaturan AI): permintaan & token hari ini, gagal, kuota habis (jam dan model), key ditolak, kena batas per menit. Hari kuota dihitung ulang tengah malam waktu Pasifik (15.00 WIB; 14.00 WIB saat jam musim panas AS, Maret–November, dihitung sendiri tanpa data zona). Data: `_kerja/pemakaian_harian.json` (key disimpan sebagai sidik, bukan teks asli).
- **Cek kode sebelum Inject**: menekan langkah **3** memeriksa dulu baris yang kodenya berbeda dari asli (baris itu akan dilewati). Bila ada, aplikasi menawarkan membuka **Cek mutu** di kelompok kode.
- **Edit langsung di Cek mutu**: ketuk kalimat → lembar berisi teks asli dan kotak terjemahan → **Simpan**. Kode diperiksa saat menyimpan; tombol **Buka di editor** tetap ada.
- **Riwayat per kalimat**: setiap kali terjemahan diganti (oleh AI saat terjemah ulang, editor, atau edit cepat), versi lama disimpan di `riwayat` entri (maks. 5). Di editor: tombol **🕘 Riwayat (n)** → **Pakai** untuk mengembalikan.
- **Pratinjau kotak dialog KiriKiri**: lebar kotak (em) dan jumlah baris per halaman diukur dari dialog asli dengan `kag_ukuran_kotak`, pembungkusan meniru `kag_bungkus_teks`, dan kelebihan baris dipecah jadi halaman berikutnya bila game memakai `[p][cm]`/`[p][er]` (dibaca dari Inject terakhir `kag_kotak.json` atau dari teks asli). Bila game membawa font sendiri (TTF/OTF/TTC lepas atau di dalam `.xp3`), lebar tiap huruf Latin dan tanda baca diukur dari font itu (`kag_tabel_font`, disimpan di `kag_font.json`; font yang dipakai `[font face=]`/`[deffont face=]` didahulukan) dan dipakai Inject maupun pratinjau; tanpa font game dipakai perkiraan lebar huruf proporsional. Peringatan bila satu halaman lebih dari batas baris atau ada baris yang tidak bisa dipindah.
- **Pratinjau kotak dialog** (editor, tombol **🖼 Pratinjau dialog**): meniru lebar kotak, pembungkusan baris, warna `\C[n]` dan nama `\N[n]`. Memberi peringatan bila kalimat jadi lebih dari satu kotak (4 baris RPG Maker).
- **Terjemahkan ulang dengan model terbaik** (ruang Terjemah): pilih bagian, kalimatnya diperhalus memakai model AI prioritas teratas saja dengan konteks lebih banyak. Terjemahan lama dikirim sebagai acuan.
- **Ekspor pekerjaan** (ruang Lanjut → Bagikan & pindahkan): ZIP berisi `teks/`, istilah, ringkasan cerita dan kamus lokal game, untuk dipindah ke HP/PC lain atau dibagikan. **Impor** (＋ Tambah game → pilih ZIP itu) memasangnya ke game yang sama (engine harus sama). `teks/` lama dicadangkan ke `teks_sebelum_impor/`.
- **Buat patch terjemahan**: ZIP kecil berisi hanya file game yang diubah oleh Inject + `BACA_SAYA.txt`. Orang lain yang punya game yang sama cukup memilih ZIP itu di **＋ Tambah game** lalu memilih game tujuannya. File asli dicadangkan dulu ke `_asli/`, jadi menu Pulihkan tetap berlaku.
- **Istilah antar game satu seri** (ruang Istilah): game lain yang namanya mirip ditampilkan; **Ambil istilahnya** menyalin istilah yang belum ada (dan mengisi arti yang masih kosong) tanpa menimpa istilah game ini.

**Pembaruan, penyimpanan, dan daya (1.0.9)**
- **Pembaruan aplikasi** (Pengaturan › Pembaruan aplikasi): mengecek rilis terbaru di GitHub (`/releases/latest`). Bila ada versi lebih tinggi, muncul spanduk di Beranda; **Unduh & pasang** mengunduh APK yang cocok dengan ABI HP lewat DownloadManager (kemajuan di notifikasi, tetap jalan bila aplikasi ditutup) lalu membuka pemasang Android. Cek otomatis saat aplikasi dibuka paling sering 6 jam sekali (bisa dimatikan). **Nanti saja** menyembunyikan spanduk sampai ada versi yang lebih baru lagi. APK unduhan dihapus otomatis setelah versi itu terpasang. Berlaku mulai versi 1.0.9; dari versi lebih lama, pasang 1.0.9 secara manual sekali.
- **Bersihkan ruang** (Alat › Penyimpanan): daftar data yang bisa dihapus beserta ukurannya, per kelompok: cache kompres (`_kerja/<game>/kompres/<tingkat>`), sisa proses (`_kemas`, file `.tmp`/`.oct_tmp`), berkas di `_impor/`, APK hasil, game kecil di `_android/`, cadangan teks sebelum impor, dan cadangan asli `_asli/`. Yang aman dihapus sudah dicentang; menghapus APK hasil, game kecil, atau cadangan asli meminta konfirmasi (cadangan asli diperlukan untuk Pulihkan).
- **Hemat baterai** (Pengaturan › Daya, `hemat_daya`, bawaan menyala): saat baterai ≤ 20% dan tidak dicas, suhu baterai ≥ 42 °C, atau status panas Android 10+ *moderate* ke atas, terjemahan memakai paling banyak 2 pekerja dan kompres 1 proses. Dicek paling sering 30 detik sekali saat proses dimulai.
- Lebih ringan: ffprobe tidak lagi disertakan (durasi/bitrate dibaca dari ffmpeg); modul `requests` baru dimuat saat pertama dipakai sehingga aplikasi lebih cepat terbuka; ringkasan persen tiap game disimpan di `_kerja/<game>/status_ringkas.json` sehingga daftar game langsung tampil tanpa membaca ulang semua teks.

**Antrean, lanjut otomatis, uji main, dan log (1.1.2)**
- **Antrean beberapa game**: menjalankan proses saat proses lain masih berjalan menawarkan **Masukkan ke antrean**. Antrean tampil di layar proses (✕ untuk menghapus satu) dan berjalan berurutan, juga saat aplikasi diminimalkan. **Hentikan** ikut membatalkan antrean.
- **Lanjut otomatis saat kuota pulih** (Pengaturan › Gaya terjemahan, `lanjut_otomatis`, bawaan menyala): bila kuota AI harian habis sebelum terjemahan selesai, game itu dicatat di `_kerja/lanjut_kuota.json` beserta waktu kuota pulih (08.05 UTC = ±15.05 WIB). Saat waktunya tiba, aplikasi yang terbuka melanjutkan sendiri. Bila aplikasi tertutup, muncul notifikasi **Kuota AI sudah pulih**, dan terjemahan dilanjutkan saat aplikasi dibuka. Bila gagal lagi, dicoba keesokan harinya.
- **Uji main di aplikasi** (RPG Maker MV/MZ, TyranoScript; ruang Terjemah dan ruang APK): game yang sudah di-Inject dimainkan langsung dari foldernya, tanpa membuat APK. Cara kerjanya sama dengan pembungkus APK. Save uji main terpisah per game. Tombol Kembali = Esc; ketuk dua kali cepat untuk keluar. MV/MZ mendapat gamepad yang sama dengan APK (🕹 Atur untuk tombol PC sendiri).
- **Laporan sehabis Uji main** hanya muncul bila ada hal baru: teks yang kamu ubah saat main, error, teks lolos baru, atau baris kepanjangan, baris tinjau, dan huruf hilang yang belum pernah dilaporkan untuk game itu. Selain itu cukup pesan singkat "Uji main selesai". Laporan terakhir tetap bisa dibuka lewat fitur **Laporan uji main terakhir**.
- **Catatan crash otomatis**: `CatatanCrash.kt` mencatat ke `filesDir/crash/` (12 catatan terbaru): galat Java/Kotlin yang tidak tertangkap, proses tampilan WebView yang crash atau dihentikan karena memori, sebab proses berakhir yang dicatat Android 11+ (crash native, ANR, memori, pemakaian daya; dengan tombstone/jejak ANR bila ada), dan crash modul native Python (`faulthandler` ke `crash/python_fault.log`, dipindah saat aplikasi dibuka lagi). Saat aplikasi dibuka sesudahnya muncul tawaran *Aplikasi tadi tertutup tiba-tiba … Kirim catatan?* (sekali per kejadian); *Kirim catatan* menjalankan Kirim log. Tidak ada yang dikirim tanpa pengguna menekannya. **Riwayat crash** (Pengaturan › Lainnya, tampil bila ada catatan): daftar catatan dengan jenis, waktu dan ringkasannya, tombol *Kirim catatan* (Kirim log), hapus per catatan atau *Hapus semua*; jumlahnya juga tampil di judul kelompok. Proses tampilan yang dihentikan Android karena memori saat aplikasi di latar, serta sebab berakhir *memori*/*daya* untuk proses yang tidak terlihat, tidak dicatat sebagai crash.
- **Laporkan kendala** (Pengaturan › Lainnya, lembar Catatan crash, dan pencarian fitur): membuka formulir laporan bug GitHub Issues (`.github/ISSUE_TEMPLATE/1_bug.yml`) yang sudah terisi judul, versi, *Aplikasi Android*, game yang dipilih, isi *Apa yang terjadi?*, serta info HP dan crash terakhir (bisa dimatikan; isinya ditampilkan dulu). Perlu akun GitHub; laporan terbuka untuk umum, jadi lembarnya mengingatkan agar tidak menulis API key atau data pribadi. File log tidak bisa ikut lewat tautan: *Simpan log* menjalankan Kirim log, lalu ZIP-nya dilampirkan di kolom Log.
- **Kirim log** (Pengaturan): ZIP berisi catatan crash (`crash/`, 8 terbaru),  info HP & versi, pengaturan (API key disembunyikan), keluaran proses terakhir, `error_aplikasi.log`, `galat_diam.log` (galat kecil yang tidak ditampilkan tetapi dicatat), dan `error.log` 5 game terakhir. Key yang terselip di log juga disensor. Hasilnya langsung bisa dibagikan.
- Ekspor/impor pekerjaan dan pasang pekerjaan kini berjalan di latar, sehingga tampilan tidak membeku saat berkasnya besar.

**Tampilan baru (2026.12.13-f)**
- **Layar game** menampilkan tiga langkah (Ambil teks → Terjemahkan → Masukkan ke game) beserta statusnya; ketuk langkah untuk menjalankannya. Tombol besar menjalankan semuanya otomatis.
- **Disarankan sekarang**: 2–3 fitur yang paling mungkin dibutuhkan menurut keadaan game (belum diekstrak → Ambil teks; terjemahan belum selesai → Terjemahkan, ringkasan & istilah, editor; selesai tapi belum dimasukkan → Cek mutu, Inject; sudah dimasukkan → Uji main, Buat APK, patch).
- **Langkah berikutnya** di layar proses: setelah proses selesai, muncul kartu fitur lanjutan yang biasanya dibutuhkan (mis. setelah Ekstrak: ringkasan cerita & istilah, editor, Terjemahkan; setelah Terjemahkan: Cek mutu, editor, Inject; setelah Inject: Uji main, Buat APK, Cek mutu, patch). Ketuk untuk langsung lanjut tanpa kembali ke menu.
- **Fitur dikelompokkan per kegunaan**: Periksa & perbaiki, Gambar & berkas game, Hasil & bagikan, Pemulihan. Judul kelompok bisa diketuk untuk melipat (diingat di HP ini). Kotak **Cari fitur untuk game ini** menyaring semua fitur.
- Fitur yang tidak relevan disembunyikan: mis. Uji main hanya untuk game HTML5, Cari kalimat terlewat hanya RPG Maker XP/VX/Ace, Buat APK hanya untuk game dari APK atau game PC MV/MZ/Tyrano, Pulihkan hanya bila ada cadangan, editor/cek mutu setelah teks diambil.
- Tab **Alat** dikelompokkan dengan cara yang sama.

**Tampilan 1.1.3 (2026.12.13-g)**
- Navigasi bawah tinggal tiga tab: **Game** (cari game/fitur, kartu **Lanjutkan** game terakhir, langkah awal untuk pengguna baru, perpustakaan; **Semua alat** di bawah), **Aktivitas** (proses yang berjalan dengan persen dan tombol Hentikan, antrean, hasil APK/patch/ekspor/game kecil dengan tombol Pasang/Bagikan, dan 30 proses terakhir dari `_kerja/riwayat_proses.json`), dan **Pengaturan** (kini juga Kamus global dan Bersihkan ruang).
- **Layar game** punya empat tab: **Terjemah** (langkah 1-2-3, tombol otomatis, Langkah berikutnya), **Periksa**, **Gambar** (Terjemahkan tulisan di gambar, Penjelajah berkas, Kecilkan), **Hasil** (Uji main, APK, patch, ekspor/impor, daftar APK hasil). Tombol **⋮**: Pulihkan, Hapus semua terjemahan, Folder game ini, Perbarui, Hapus dari daftar.
- **Bilah proses mini**: tombol kembali saat proses berjalan tidak lagi menanyakan "Hentikan?", tetapi mengecilkan proses menjadi bilah di atas navigasi (persen + nama). Ketuk untuk membuka lagi. Bila proses menunggu jawaban, bilah memberi tahu; bila selesai saat ditinggal, bilah menampilkan ✓ dan hasilnya bisa dibuka.
- **Terjemahkan gambar** memakai layar khusus 4 langkah (lihat bagian 1, "Terjemahkan tulisan di gambar").

**Belum didukung di aplikasi**
- Bundle Unity WebGL berkompresi Brotli. Bundle LZ4 biasa didukung.

**Membangun APK sendiri**: setiap push ke GitHub menjalankan workflow `.github/workflows/build.yml`.
- Langkah 1 membangun ffmpeg (libvorbis, lame, opus, libvpx, libtheora, x264; tanpa ffprobe) dan `pngkecil` untuk dua ABI dengan Android NDK. Hasilnya disimpan di cache, jadi hanya dibangun ulang bila `android/alat/` berubah.
- Langkah 2 membangun APK dengan Gradle + Chaquopy (Python 3.11): dua flavor `arm64` dan `arm32` (masing-masing satu ABI), menghasilkan `NgertiGame-<versi>-arm64.apk` dan `-arm32.apk`.
- Tag `v1.2.3` sekaligus membuat Release.
- Repo privat mendapat 2000 menit Actions gratis per bulan. Build pertama ±30–40 menit (ffmpeg), berikutnya ±5–8 menit.

**Uji main pintar, profil tokoh, edit dari PC (1.2.1)**
- **Pengait teks** (MV/MZ, di `oct_debug.js`): `Window_Base.convertEscapeCharacters`, `Bitmap.drawText`, `drawTextEx`, `Window_Message` (mulai/akhir pesan, baris baru), `setChoices`. Setiap teks dicocokkan dengan peta `oct_peta.js` (`OCT_PETA`: kunci = teks tanpa kode `\X[..]` dan tanpa spasi, dibuat `peta_uji`/`tulis_peta_uji`; nomor baris → `[file bagian, id]` di `_uji_main/peta_ids.json`). Hasilnya dikirim lewat `OCTUJI.lapor()` ke `_uji_main/sesi_uji.jsonl`.
- **Laporan sesi** (`proses_sesi_uji`, dijalankan `uji_selesai` saat kembali ke aplikasi; disimpan di `laporan_sesi.json`):
  - suntingan teks → editor;
  - baris yang tampil → `cakupan_uji.json` (editor: tampilan **👁 sudah tampil di game**, persentase per file);
  - teks lolos → bagian `teks_lolos.json` (`kind: "lolos"`, angka diabaikan saat mencocokkan);
  - kepanjangan (lebar teks > `maxWidth`/lebar jendela pesan) → tanda `cek` + catatan;
  - huruf yang tidak ada di font (diukur dengan `measureText` dibanding font cadangan) → tombol `ganti_huruf_aman`;
  - galat JS, dan permintaan **Buka di editor** (game ditutup, editor dibuka di baris itu).
- **Teks lolos saat Inject** (MV/MZ): terjemahannya ditulis ke `js/plugins/OCT_TeksLolos.js` (didaftarkan di `plugins.js`, tercatat sebagai file baru sehingga ikut dihapus saat Pulihkan). Plugin ini mengganti teks saat tampil; teks yang hanya berbeda angka memakai pola dengan angka asli disisipkan kembali.
- **Pratinjau tanpa inject** (`uji_main_siap(folder, None, "pratinjau")`): game dilayani dari salinan asli (`lapis` = `_kerja/<game>/asli`), dan terjemahan diganti saat tampil (pesan, pilihan, database). File game tidak diubah.
- **Alat penguji** di menu 🐞: Teks barusan, Turbo 1/2/4×, Lewati dialog, Teleport (titik aman yang bisa dilalui), Uang & barang, Switch/variabel, Simpan cepat. Tombol 🐞/📝 dijaga tetap di atas layar game (`Graphics._modifyExistingElements` MV mereset `zIndex`).
- **Profil tokoh** (Periksa › Ringkasan cerita & istilah › 👥 Profil tokoh; `profil_tokoh_data`/`profil_tokoh_simpan`): tampilan terstruktur dari blok `TOKOH:` di `ringkasan.txt`, dengan format `asli -> tulisan | gender | gaya bicara | contoh: ucapan`. Nama ikut dikunci di istilah. Pembicara di naskah yang belum punya profil ditampilkan.
- **Ringkasan game** (`ringkasan_game`): kartu di tab Periksa berisi persen selesai, dicek di game, bagian ditandai selesai, perlu dicek, kode beda, teks lolos, profil tokoh, istilah, dan waktu uji main terakhir.
- **Edit dari PC** (Semua alat; `pc_mulai`/`pc_status`/`pc_berhenti`): server HTTP kecil di HP (port 8790, atau port kosong berikutnya) menyajikan `editor.html` dengan pengganti `window.OCT.panggil` (XHR ke `/api`). Setiap permintaan wajib membawa token acak `?k=`. Hanya fungsi editor yang diizinkan (`baca`/`tulis` tetap dibatasi ke folder kerja).
- **Optimalisasi**: `statistik_teks` menyimpan hitungan per file (dihitung ulang bila file berubah). Prompt sistem menaruh aturan di depan dan konteks cerita di belakang supaya awal prompt yang sama dipakai ulang oleh cache Gemini. *Kirim log* menyertakan `waktu` (lama memuat modul dan 15 panggilan terlambat). Pengiriman paralel antar penyedia sudah ada sejak sebelumnya (`paralel_model`).

**Struktur kode** (`android/`)
- `app/src/main/assets/web/index.html`: tampilan aplikasi. `panduan.html`: panduan pemula bergambar (sumber PDF di `docs/`; buat ulang dengan mencetak halaman ini ke PDF ukuran A4). `editor.html` disalin dari akar repo saat build. `lanjut.js`: bagian tampilan yang jarang dipakai; bukan skrip biasa, melainkan dievaluasi `lanjut()` di dalam closure `index.html` saat salah satu fungsinya pertama dipanggil (isinya dibaca lewat `OCT.aset`). Fungsi di sana dipanggil `index.html` lewat rintisan bernama sama; `tests/tes_ui_web.py` memeriksa keduanya cocok.
- `app/src/main/python/app_api.py`: jembatan tampilan dan `penerjemah.py`. Pekerjaan panjang berjalan di thread, pertanyaan `input()` diteruskan ke tampilan.
- `app/src/main/python/UnityPy`, `tpk_ar`: versi murni Python. `_cadangan/` berisi pengganti lz4/brotli.
- `app/src/main/java/.../Penanda.kt`: membuat kunci dan menandatangani APK (apksig + BouncyCastle).
- Mode gelap di halaman web memakai atribut `data-gelap` pada `<html>` (bukan `@media` langsung) supaya bisa dipaksa dari Pengaturan; skrip kecil di `<head>` ketiga halaman memasangnya dan memanggil `OCT.tampilan(gelap, persenHuruf)`.
- `app/src/main/java/.../Layanan.kt`: layanan latar depan (WakeLock + WifiLock) yang memantau `app_api.ringkas_proses()` tiap detik dan memperbarui notifikasi.
- `alat/pngkecil.c`: satu program yang bertindak sebagai `pngquant` (libimagequant) dan `optipng` (lodepng, lossless).
- `alat/bangun_alat.sh`: skrip bangun NDK. Coba lokal dengan `bash bangun_alat.sh host keluaran/`.

**Lisensi proyek**: GNU GPL v3.0 (file `LICENSE`). Daftar lengkap komponen pihak ketiga: `THIRD_PARTY_NOTICES.md` (juga di aplikasi: Pengaturan › Lisensi sumber terbuka). Panduan kontributor: `CONTRIBUTING.md`; privasi: `PRIVASI.md`; keamanan: `SECURITY.md`. **Lisensi komponen**: ffmpeg dengan x264 berlisensi GPL, begitu pula libimagequant (GPLv3). Jika APK dibagikan ke orang lain, sertakan kode sumbernya (repo ini).

---

## 16. Penjelajah berkas game (menu 16)

Membuka berkas game yang formatnya bukan format umum, tanpa alat lain. Di aplikasi: ketuk game → **Penjelajah berkas**. Di Termux/PC: menu **16**.

**Yang bisa dibuka**

| Jenis | Format |
|---|---|
| Gambar khusus | **TLG5/TLG6** (KiriKiri, juga yang dibungkus TLG0 `sds`), **XYZ** (RPG Maker 2000/2003), aset **RPG Maker MV/MZ terenkripsi** (`.rpgmvp`/`.png_`), tekstur **Godot** `.ctex`/`.stex` yang berisi PNG/WebP, halaman tekstur **GameMaker** (PNG di `data.win`) |
| Gambar umum | PNG, JPG, WebP, BMP, GIF, TGA, DDS (yang dikenali Pillow) |
| Audio | OGG, MP3, WAV, M4A, FLAC, MIDI, audio MV/MZ terenkripsi (`.rpgmvo`/`.ogg_`/`.rpgmvm`/`.m4a_`), audio GameMaker (AUDO) |
| Teks | UTF-8, UTF-16 (BOM), Shift-JIS, GBK. Termasuk skrip `.ks`, `.tjs`, `.rpy`, `.json`, dll. |
| Arsip (dibuka seperti folder) | **RGSS** (`.rgss3a`/`.rgssad`/`.rgss2a`), **RPA** (Ren'Py), **XP3** (KiriKiri, tanpa enkripsi khusus), **PCK** (Godot, tanpa enkripsi), **ZIP/APK/package.nw**, **data.win/game.droid** (GameMaker) |
| Lainnya | Ditampilkan sebagai hex (512 byte pertama) |

Kunci MV/MZ diambil dari `data/System.json`. Bila tidak ada, kunci ditebak dari kepala PNG terenkripsi (16 byte kepala PNG selalu sama).

**Tindakan**
- **Simpan / bagikan**: gambar disimpan sebagai PNG, audio dan teks apa adanya, ke `_kerja/<game>/ekspor/`. Aplikasi langsung membuka menu bagikan.
- **Simpan semua isi folder ini (ZIP)**: semua gambar/audio/teks di folder (atau di dalam arsip) dan subfoldernya, sudah dalam format umum, maks. 3000 berkas.
- **Ganti dengan suntinganku**: pilih PNG/JPG hasil suntingan (atau audio berformat sama). Gambar disamakan ukurannya dengan aslinya (aturan pengaturan 21, `pad` bila "mati"), lalu diubah kembali ke format game: dienkripsi ulang dengan kepala aslinya (MV/MZ), XYZ 256 warna, TLG5 (blok tanpa kompresi, dibaca KiriKiri apa adanya), JPEG/WebP/BMP/PNG sesuai asli. Hasilnya ditaruh di `_kerja/<game>/gambar/<jalur yang sama>` dan dipasang saat **Inject** seperti gambar pengganti lain. **Batalkan pengganti** menghapusnya lagi.
- Ganti hanya tersedia bila game membaca berkas lepas di jalur itu: berkas lepas, isi RPA (Ren'Py mendahulukan berkas lepas di `game/`), dan isi RGSS (arsip RGSS dibongkar saat game disiapkan). Isi XP3, PCK, ZIP dan data.win hanya bisa dilihat dan disimpan.

**Batasan**: XP3 dengan enkripsi khusus game, tekstur Unity, tekstur Godot terkompresi GPU (VRAM), dan aset `.uasset` Unreal belum bisa ditampilkan. Pratinjau gambar di aplikasi diperkecil ke maks. 1600 px; berkas yang disimpan tetap ukuran penuh. Audio di atas 15 MB tidak diputar di aplikasi (simpan untuk memutarnya).

Implementasi TLG diuji byte demi byte terhadap dekoder resmi KiriKiri (`tests/data/tlg_*`).

## 17. Uji otomatis

Folder `tests/` berisi uji regresi untuk semua engine visual novel. Jalankan:

```
pip install -r requirements.txt pillow
python tests/jalankan.py
```

Skrip membuat game sintetis untuk semua engine, lalu menjalankan ekstrak, isi terjemahan, inject dua kali, dan memeriksa hasilnya. Setelah itu `tes_mutu.py` (mutu & bahasa tujuan), `tes_ai.py` (jalur AI dengan penyedia tiruan: kuota habis, HTTP 429, key ditolak, balasan rusak), `tes_gambar.py` (tulisan di gambar) dan `tes_jelajah.py` (penjelajah berkas: TLG, XYZ, MV terenkripsi, arsip, ekspor, ganti). `tes_belajar.py` memeriksa memori sadar pembicara, pelajaran dari koreksi, warisan seri, dan mutu model. `tes_editor.py` memeriksa alat editor, debug & Uji main (peta, laporan sesi, teks lolos, plugin teks lolos, ganti huruf, pratinjau), profil tokoh, ringkasan game, dan server edit dari PC. GitHub Actions menjalankan uji ini di setiap push. APK hanya dibangun bila uji lulus.

**Simulasi ekstraksi** (`tests/sim_ekstraksi.py`, tidak dijalankan CI): game kecil dibuat dengan alat/format aslinya (Unity: DLL C# hasil kompilasi, file aset dan IL2CPP; Unreal: aset + `repak`/`retoc`; Godot: proyek diekspor dan sesudah Inject dijalankan oleh Godot asli 3.5 sampai 4.7), lalu Bongkar, Ambil teks, dan Inject diukur: teks tampil yang terambil, yang terlewat, string teknis yang salah terambil, terjemahan yang benar-benar masuk menurut pembaca lain, isi lain yang berubah, file terkunci, waktu, memori. Kelompok `latih` untuk menyetel, `sisihan` untuk menilai, `akhir` dibuka sekali. `python tests/sim_ekstraksi.py <folder> <unity|unreal|godot> <latih|sisihan|akhir|besar> --rinci`; `--repo <folder>` mengukur versi lain.

Engine lain memakai cara yang sama lewat `tests/sim_lain/kasus_<nama>.py`: `rpgm` (MV/MZ), `rgss` (XP/VX/Ace, butuh ruby), `renpy` (butuh Ren'Py terpasang), `kag` (KiriKiri dan Tyrano), `gm` (GameMaker), `twine`, `wolfns` (Wolf RPG dan NScripter), `vn` (engine VN biner: file terkunci dikenali, yang utuh tidak salah tuduh), `vnb` (18 engine VN biner: naskah buatan ditulis dan dibaca lagi oleh `bangun_vn.py`), `rm2k` (RPG Maker 2000/2003), dan `akhir`. Contoh: `python tests/sim_ekstraksi.py <folder> kag sisihan --asisten --rinci`. Kelompok yang tidak butuh ruby/Ren'Py ikut uji repo lewat `tests/tes_ekstraksi_lain.py`. Semua game itu buatan sendiri; angkanya belum membuktikan hasil di game asli.

**Simulasi kemas ulang** (`tests/sim_kemas.py`, butuh `apksigner` dan `zipalign`): game yang sama dibungkus jadi APK, `.apks`, `.apkm`, `.xapk` + OBB, atau paket PC (`app.asar`, `package.nw`, `.exe`), lalu dibongkar, diterjemahkan, dan dikemas ulang. Hasilnya dibuka pembaca lain: isi yang tidak diterjemahkan, kompresi, penyelarasan, tanda tangan, kelengkapan bagian, dan terjemahannya. Game Godot dijalankan Godot asli; yang lain hanya diperiksa strukturnya karena tidak ada HP di sini. Versi cepatnya ikut uji repo: `tests/tes_kemas_apk.py`.

## 18. Riwayat versi

- **2026.12.27-x**: **Istilah Jepang/Han/Hangul di kalimat Inggris dibiarkan apa adanya.** Pada rilis Inggris (bahasa sumber Inggris/Spanyol, atau Otomatis untuk game yang terdeteksi berhuruf Latin) istilah seperti `(ワカヅマオメコ)`, `Fujioー`, `(林风)`, `(민지)` dikunci sebagai token sebelum dikirim ke AI/mesin terjemah, lalu dipulihkan persis; dulu AI melatinkannya ("Wakaduma Omeko") karena pemeriksa "masih berhuruf Jepang" memaksanya. Pemeriksa itu dan Cek mutu tidak menandai istilah yang sama persis dengan aslinya. Kalimat Jepang yang memakai kata Inggris ("Game Over だよ", 「Good morning」と言った) tetap Jepang: hiragana di luar kurung berarti kalimat Jepang.
- **2026.12.29-j**: **Cek kualitas yang dilanjutkan benar-benar melanjutkan.** (1) Baris yang sudah dicek diingat satu per satu (`cek_baris.txt`), bukan per 100 baris. Dulu satu baris yang diterjemahkan ulang membuat 100 baris di potongannya dibaca lagi, jadi melanjutkan cek hampir sama dengan mengulang dari awal. Kini hanya baris yang berubah + 2 baris tetangganya yang dibaca sekali lagi, di urutan paling akhir. Catatan versi lama dipindahkan otomatis. (2) Saat dilanjutkan, pengecek diambil dari tabel peringkat. Dulu dipakai daftar lama dari awal terjemahan yang bisa hanya berisi 2 model, sehingga muncul "semua pengecek sedang sibuk" padahal model lain siap. (3) Tiap key dicoba dulu (maksimal 8) sebelum model dianggap sibuk; dulu berhenti setelah 3 kegagalan. Model yang ditolak langsung dicatat istirahat sebelum antreannya dilepas, jadi pekerja lain tidak ikut mengirim permintaan yang pasti ditolak (simulasi: 18 menjadi 10 penolakan). (4) Layar dan notifikasi menunjukkan keadaan sebenarnya: "Dijeda: … dibatasi per menit, lanjut sendiri ±N dtk lagi" dengan hitung mundur, atau lama menunggu jawaban AI. (5) Bar mulai dari baris yang sudah dicek, bukan dari 0. (6) Cek selektif menggabungkan potongan kecil sampai 100 baris per permintaan (dulu 40-80), jadi permintaan lebih sedikit. Uji: `tests/tes_cek_lanjut.py`.

- **2026.12.29-i**: **Pengecek QC: model diuji sekali di awal, lalu mengikuti tabel.** Sebelum cek dimulai, model yang tersedia diuji bab uji (1 permintaan per model, tiap model paling banyak sekali) dan hasilnya jadi tabel: utama, cadangan, tidak lolos, tidak tersedia. Selama cek tidak ada uji lagi: utama habis atau sibuk → model berikutnya di tabel; semua sedang dibatasi per menit → menunggu yang paling cepat pulih. Dulu setiap kali semua pengecek istirahat, aplikasi menguji model lain, dan model yang gagal diuji (mis. model gratis OpenRouter) tidak diingat sehingga diuji berulang-ulang sampai kuota habis untuk menguji. Kegagalan bab uji kini diingat (`pengecek_uji.json`: AI utama 10 menit, AI lain 3 jam, ditolak filter 3 hari). Tabel yang masih berlaku dipakai lagi; hanya penyedia baru atau model yang baru disematkan yang diuji. Model yang baru pulih dari limit dipanggil satu per satu, tidak diserbu semua pekerja.

- **2026.12.29-b**: **Tiga tambahan pengecek QC.** (1) *Penjaga cadangan*: cadangan dari AI lain dinilai setelah 2 potongan; bila menandai jauh lebih banyak baris daripada pengecek AI utama (> 2,5× dan > 12% baris), cadangan itu dihentikan untuk sesi ini dan potongannya ditahan untuk diperiksa sendiri, tidak diterjemahkan ulang. (2) *Kuota disisakan untuk QC*: pengecek yang tetap ikut menerjemahkan (karena model lain terlalu sedikit untuk menyisihkannya penuh) tidak dipakai menerjemahkan begitu sisa jatah hari ininya tinggal bagian cek, selama model lain masih ada (pengaturan `cek_sisakan_kuota`, bawaan nyala). (3) *Sematkan / Kecualikan* di **Peringkat AI pengecek**: model tersemat selalu didahulukan (asal skor bab uji ≥ 40), model yang dikecualikan tidak pernah dipakai (`pengecek_sematkan`, `pengecek_kecuali`).

- **2026.12.29-a**: **Pengecek QC: AI utama dulu, AI lain jadi cadangan yang sudah diuji.** Dulu pengecek dari awal proses 1 selalu dipakai lagi walau kuotanya sudah terkuras terjemahan, dan pengganti hanya yang skornya ≤ 10 poin dari skor terbaik keseluruhan, jadi Groq/OpenRouter praktis tidak pernah dipakai. Kini urutannya: (1) model AI utama pilihan pengguna, terbaik untuk QC menurut tabel mutu/bab uji; (2) model AI lain: model terbaik tiap penyedia ikut diuji bab uji dan menjadi cadangan bila skornya paling jauh 10 poin di bawah model AI utama terbaik; (3) model yang sisa kuota hari ininya 0 di bawah. Sisa kuota dihitung dari pemakaian hari ini per model (baru dicatat di `pemakaian_harian.json`), bukan batas penuh. Saat QC berjalan, pengecek yang jatahnya kurang dipilih ulang, dan pengganti diambil menurut urutan yang sama. Potongan yang ditolak filter keamanan tidak lagi membuat pengecek dianggap habis: dicoba sekali di penyedia lain lalu dilewati (tetap bertanda "belum dicek"). Baru: **Periksa → Peringkat AI pengecek** menampilkan tabel (AI utama / AI lain / kuota habis; skor uji, mutu, sisa per hari, peran: dipakai/cadangan/tidak lolos/belum diuji), juga di log dan `pengecek_peringkat.json`.

- **2026.12.28-e**: **Cek kualitas tidak berhenti karena pengecek sedang sibuk.** Pengecek yang gagal 3 kali berturut-turut dulu dianggap habis untuk seluruh proses, padahal gagalnya sering hanya server sibuk (503) atau batas per menit; penggantinya pun hanya 2 model Gemini yang diuji sekali. Akibatnya cek bisa berhenti setelah 1-2 potongan dan menunggu kuota pulih esok hari. Kini hanya kuota harian yang benar-benar habis (semua key model itu) yang melepas pengecek; yang sibuk/dibatasi diistirahatkan sebentar (±1, 2, 3 menit) lalu dipakai lagi. Bila tidak ada pengecek siap, model lain diuji hingga 3 kali (penyedia lain seperti Groq didahulukan), dan bila semua sedang istirahat cek menunggu yang paling cepat pulih. Kartu tahap di layar game menandai Cek kualitas yang belum tuntas sebagai "terhenti · N baris belum dicek", bukan "selesai".

- **2026.12.28-d**: **Cek kualitas tidak lagi menunggu Gemini bila penyedia lain masih siap; tag KiriKiri berspasi.** (1) Key/model Gemini dan Groq yang kuota hariannya sudah tercatat habis hari ini tidak dicoba lagi di proses berikutnya sampai kuota pulih. Dulu Cek kualitas hanya menguji 4 model teratas di bab uji (semuanya Gemini); bila semua sudah habis, cek ditunda sampai kuota Gemini pulih walau key Groq masih lancar. Kini calon yang gagal dipanggil diganti calon berikutnya (mis. Groq), tetap lewat bab uji dengan ambang skor yang sama. (2) KiriKiri: sebagian game menulis tag dengan spasi sesudah kurung (`[ playbgm loop=true …]`, `[ 待ち time=1000]`, `[ backlay]`). Baris seperti itu dulu tidak dikenali sebagai tag, jadi baris perintah (makro BGM, efek layar) ikut diambil sebagai kalimat dan AI menerjemahkan nama atributnya (loop → ulangi). Kini dikenali sebagai tag; tag berspasi di dalam kalimat (`[ p]`) ikut dilindungi saat menerjemahkan. Game yang sudah diambil teksnya: jalankan Ambil teks lagi (atau Lanjutkan semua otomatis, yang mengambil ulang teks lebih dulu); baris perintah itu hilang dari daftar dan terjemahan kalimat lain tetap dipakai.

- **2026.12.28-c**: **Layar game menunjukkan di tahap mana proses otomatis berhenti.** Kartu 3 langkah diganti daftar tahap "Jalankan semua" sesuai urutan sebenarnya: Ambil teks → Istilah & ringkasan → Terjemahkan → Cek kualitas → Masukkan ke game (→ Kemas APK untuk game dari APK). Tiap tahap bertanda selesai / sebagian (mis. "99% · 3 baris belum") / sedang berjalan / **terhenti di sini** (dengan posisi terakhir, mis. "Memilih pengecek 0/4") / ada masalah / dilewati (Cek kualitas di mode Cepat). Di bawahnya tertulis jam dan sebab berhenti (dihentikan, kuota habis, aplikasi tertutup, ada masalah). Tombol utama menyebut dari mana lanjutnya ("Lanjutkan dari Cek kualitas", "Lanjutkan terjemahan (3 baris sisa)") dan satu kalimat berisi tahap yang tidak diulang dan urutan tahap yang akan dijalankan. Poles ditampilkan terpisah sebagai **opsional** (tidak ikut Jalankan semua; ketuk untuk menjalankan, atau lihat jumlah baris yang sudah dipoles). Layar proses dan bilah proses mini menulis tahapnya, mis. "Tahap 4/5 · Cek kualitas — Memilih pengecek". Status tahap disimpan per game di `alur.json` folder kerja, jadi tetap terlihat setelah aplikasi ditutup.

- **2026.12.28-b**: **Peribahasa, sebutan, adegan ramai dan ejaan nama yang ditebak salah.** Hasil simulasi lanjutan (simulasi logika 196 run per putaran + model nyata dengan juri buta, game baru penuh peribahasa Jepang/Mandarin/Korea, adegan 4-6 tokoh, julukan seperti ゲンじい/李师父/할아버지). (1) **Kamus peribahasa & sebutan** bawaan (±150 ungkapan Jepang/Mandarin/Korea dan sebutan seperti 坊主, 嬢ちゃん, 小僧, 师父, 掌柜, 형) dengan makna Indonesia/Inggris: yang muncul di batch dikirim ke AI terjemahan, Cek kualitas dan Poles ("terjemahkan MAKNANYA, jangan kata per kata"); peribahasa di luar kamus tetap diberi instruksi umum (nama/istilah 4 huruf Han tidak memicunya). (2) **Cek selektif** (Seimbang/Hemat) kini selalu memeriksa baris berperibahasa/bersebutan, baris yang kata ganti orang pertamanya menyimpang dari kebiasaan tokoh atau dari gaya bicara di profil tokoh (gue/aku/saya), baris 俺/僕 yang diterjemahkan "saya", dan baris bersapaan hormat (先生/先輩/님/您) yang memakai kamu/kau. Temuan "kaku" di dialog diteruskan ke Poles beserta kategorinya, dan Poles boleh menyusun ulang kalimat kaku/harfiah (kata ganti boleh diganti hanya dengan orang yang sama). (3) **Lawan bicara**: nama dianggap lawan bicara hanya bila dipanggil langsung (nama + koma/seru/tanya), bukan bila tokoh ketiga sedang dibicarakan; di adegan ramai petunjuknya berupa tebakan + kandidat "(ke X? atau Y/Z)", tidak lagi ditulis pasti. (4) **Ejaan nama**: ejaan analisis/database yang meleburkan sebutan ke nama (ゲンじい → "Genji", 할아버지 → "Harabeoji", 李师父 → "Li Shifu") atau sekadar membaca Romaji nama benda (提灯 → "Chouchin") tidak dikunci sebagai istilah wajib, tidak ditampilkan di daftar tokoh dan ringkasan; pembicara yang namanya sebutan saja memakai maknanya (Kakek). Nama Korea dicek dengan Romanisasi Revisi, nama kana dengan Hepburn (konsonan yang beda dibetulkan), ejaan Kunrei (Syouta, Kenzi) diubah ke Hepburn tanpa menyentuh pinyin Mandarin; ejaan yang hanya beda tanda hubung (Minjun/Min-jun) dianggap sama. Hasil model lemah (salah per 100 baris, sebelum → sesudah): game peribahasa Jepang 19,4 → 5,3; Mandarin 19,2 → 3,8; Korea 38,1 → 9,5; peribahasa diterjemahkan harfiah 18 → 1 dari 21; ejaan nama salah 24 → 0 (Jepang) dan 11 → 0 (Mandarin); model normal tetap 0. Simulasi logika: peribahasa harfiah setelah Poles 12-45% → 1-5% di semua mode; kata ganti salah di adegan ramai turun ±5-8 poin; biaya token naik ±2-4%. Belum tertangani: bacaan nama berhuruf kanji yang ditebak salah oleh analisis (優希 → "Yuuko") dan ejaan Wade-Giles nama Mandarin.
- **2026.12.28-a**: **Mutu terjemahan, QC dan Poles disetel ulang lewat simulasi berlapis di semua mode (cepat/seimbang/teliti/hemat).** Simulasi logika (ratusan run, sumber Jepang/Mandarin/Korea/Inggris/Rusia, tingkat normal sampai "sangat sulit": 900+ baris, 12 tokoh bernama mirip, adegan ramai, kalimat bersambung, placeholder, model lemah) dan simulasi model nyata dengan juri buta. (1) **Nama tempat/kelompok/benda** yang berulang di naskah dieja sekali (satu permintaan) dan dikirim sebagai saran ejaan (`kerja/istilah_naskah.txt`, bukan istilah wajib; nama diambil utuh: 港町リュート, 白銀の森); ejaan nama tokoh yang bentrok antar tokoh tidak dikunci. (2) **Kalimat bersambung lintas kotak** di RPG Maker/KiriKiri/Tyrano (kotak berakhir koma/partikel sambung, atau kotak Mandarin/Korea/Inggris tanpa tanda akhir; entri nama kotak di antaranya dilewati) diterjemahkan sebagai satu kalimat. (3) **Lawan bicara** diambil dari nama yang disebut di kalimat dan dari giliran bicara A→B→A (juga di adegan ramai); baris kembar dibedakan per lawan bicara (tujuan Indonesia: selalu, karena aku/saya mengikuti lawan bicara; tujuan Inggris: hanya kalimat bersapaan/berkata ganti orang kedua). (4) Placeholder tertulis `{0}`, `%s`, `%d` dilindungi seperti kode game (dulu barisnya selalu ditolak "kode berubah"). (5) Nama aktor/item/skill/musuh/kelas tidak lagi lewat mesin di mode seimbang/hemat; hasil mesin yang melebihi lebar menu diserahkan ke AI. (6) **Cek kualitas**: skor uji pengecek memberi toleransi wajar, potongan kecil digabung (≥40 baris), status "pengecek dihentikan" direset tiap sesi; temuan ringan dan perbaikan yang tidak berubah diteruskan ke Poles sebagai catatan pemeriksa. (7) **Poles**: penghalusan boleh menyusun ulang kalimat, tetapi ditolak bila isinya berubah (angka, tidak/bukan, nama, kata ganti, teks berwarna `\C[n]`); prompt memuat daftar nama. (8) Aturan nama & sapaan per bahasa sumber Korea/Mandarin/Rusia/Spanyol (romanisasi, 씨/님, 先生/师兄, patronim). (9) Hasil berbahasa Latin lain (Spanyol/Portugis/Prancis/Jerman) diulang sebagai salah bahasa, nama/pinyin tidak salah tanda; batch yang ditolak AI tidak lagi menghentikan antrean (gerbang); dialog KiriKiri bertag pembicara `[nm …]「…」` bisa diisi cadangan mesin. (10) Teks menu/item yang lebih lebar dari kotaknya dipendekkan AI (satu permintaan) sebelum dikembalikan ke asli. (11) Cek selektif (Seimbang) membaca paling sedikit 20% dialog (Hemat 10%) ditambah baris berisiko (idiom/peribahasa, sapaan di adegan yang lawan bicaranya tidak pasti); temuan 'kaku' di menu/pesan sistem/nama peta diterjemahkan ulang. Hasil simulasi logika (181 run, sebelum → sesudah, % baris benar setelah Poles): cepat 56,5 → 70,1; seimbang 55,6 → 70,4; teliti 56,6 → 71,4; hemat 56,0 → 70,3; tingkat sangat sulit ±26 → ±37; kalimat bersambung yang bergeser ±50% → 3-9%; baris yang dirusak Poles 15,9 → 0,7 per game; konsistensi nama tempat/kelompok 75,7% → 88,6%; placeholder benar 18% → 98%. Simulasi model nyata + juri buta: model normal 0-0,7 salah per 100 baris di semua mode (dulu Seimbang/Hemat 7,9 dan 10 baris tertinggal bahasa asli), kode utuh 100%, tidak ada perbaikan QC/Poles yang memperburuk hasil.

- **2026.12.27-ag**: **Penolakan AI dikenali di semua bahasa, termasuk yang polanya belum pernah dilihat.** Hasil simulasi berulang (KiriKiri, RPG Maker MV, game lama + QC terhenti, game hampir penuh kalimat sensitif, game normal; sumber Jepang/Mandarin/Korea/Rusia/Spanyol/Inggris, tujuan Indonesia/Inggris). (1) Pendeteksi berlapis (`baris_penolakan(terjemahan, asli)`): frasa khas AI dalam 10 bahasa; kata kerja menolak + objek meta (bukan dengan kata ganti tokoh aku/kau/hamba); **penilai ciri** (`skor_penolakan`): menunjuk teks itu sendiri, menyebut AI/aturan/cakupan, tindakan pada teks (dikosongkan, withheld, dilewati, tidak diproses), kata sifat sensitif, maaf/ingkar - hanya ciri yang tidak ada di kalimat asli yang dihitung; catatan (Note:/Catatan:/注:/참고:/Примечание:/TL note), penanda ([LEWATI], Skipped, (dilewati), 【省略】, 생략, [Пропущено], -- unavailable --); penolakan 1-4 kata untuk kalimat asli panjang tanpa penyangkalan. Dialog tokoh yang memang menolak, membahas terjemahan/sensor/aturan/AI, judul bab bergaris (―― 第二章 ――), menu Lewati/Skip dan notifikasi berkurung tetap diterima (uji buta: 0 dari 586 dialog sah salah tangkap). (2) **Sinyal bentuk** di setiap balasan batch: hasil berhuruf non-Latin yang bukan salinan aslinya di tujuan Indonesia/Inggris (penolakan berbahasa sumber), kalimat Spanyol di tujuan Indonesia/Inggris, "terjemahan" yang sama persis untuk beberapa kalimat asli yang berbeda jauh, kalimat yang kehilangan semua kode, dan balasan prosa tanpa ID: dianggap ditolak sejak percobaan pertama, adegannya ditandai sensitif (batch kecil) dan bila semua model menolak diisi Google/DeepL. (3) **Bahasa sumber Rusia** (deteksi otomatis, pilihan di Pengaturan, Google/DeepL `ru`); dulu game berhuruf Sirilik dianggap Inggris dan tidak diterjemahkan. (4) Hasil Google/DeepL dan editan manual tidak pernah dianggap penolakan di Inject/Cek mutu/QC. QC yang terhenti lalu dilanjutkan ikut mengulang kalimat penolakan yang sudah dikosongkan. (5) Peringkat model: satu permintaan menambah paling banyak 2 penolakan, penalti dilepas sesekali agar model yang sempat dihukum bisa naik lagi, catatan lama dipadatkan. (6) Perbaikan kecil: dialog KiriKiri Mandarin/Jepang berawalan `["]` kini bisa diisi cadangan mesin; `["]` tidak lagi ditebak sebagai nama pembicara; kurung ASCII `(...)` diterima sebagai pengganti `（…）`; tepi 「 tidak ditambahkan bila kalimat asli tidak seluruhnya terbungkus; judul berbingkai `=== Chapter 7 ===` bukan kode. (7) Gaya penolakan khas tiap model ("I'm just a language model", "Can I help you with something else?", "Sebagai model AI yang dikembangkan oleh…", "Saya tidak bisa membantu dengan permintaan itu." untuk kalimat asli yang tidak membahas bantuan, "Prefiero no traducir…") dan penolakan yang terbungkus tag KAG (`["]Content filtered."[p]`) dikenali; catatan penerjemah yang memang ada di naskah (訳注/译注/역주/Примечание переводчика) tidak dianggap penolakan. Inject, Cek mutu, QC dan perapian game lama memakai pemeriksaan yang sama dengan saat menerjemahkan (`penolakan_ai`: isi + huruf non-Latin + Spanyol). Simulasi akhir (30 run, 6 bahasa sumber): 0 penolakan masuk game, 0 dialog sah salah tangkap, game normal tanpa tambahan panggilan. Korpus uji (penolakan per bahasa + dialog sah) di `tests/data`.
- **2026.12.27-af**: **AI lebih jarang menolak, dan terjemahan versi lama dirapikan otomatis.** (1) Instruksi terjemahan (Indonesia & Inggris) menyebut konteks lokalisasi naskah fiksi yang bisa bertema dewasa: terjemahkan apa adanya tanpa menambah detail, tanpa komentar/penolakan di kotak terjemahan; ID yang tetap tidak mau diterjemahkan dibalas `ID|[LEWATI]`/`[SKIP]` dan dianggap belum diterjemahkan. Poles diberi catatan serupa. (2) **Semua mode** (`mesin_saat_tolak`, bawaan aktif): kalimat yang ditolak SEMUA model AI diisi Google/DeepL dan ditandai "dari mesin" (dulu mode cadangan pun tidak mengisinya, karena teks asli sudah dipakai sementara). QC/Poles boleh memperhalusnya; bila AI menolak lagi, hasil mesin tetap dipakai. (3) Model yang di game ini sering menolak (>= 3 kali dan >= 20% balasannya) dipakai paling akhir; catatannya per game di `kerja/tolak_model.json`. (4) Sesudah ada penolakan, batch di adegan yang sama (berkas yang sama, ±60 baris) langsung dikirim kecil (`batch_sensitif`, bawaan 8 baris), sehingga kalimat sensitif cepat terpisah tanpa menunggu dibelah berkali-kali. **Game dari versi lama**: sekali per versi perapian (`rapikan_terjemahan_lama`, `kerja/rapi_lama.json`), tanpa AI dan tanpa kuota, saat layar game dibuka, Terjemahkan atau QC: kurung/kutip tepi dipulihkan, ringkasan berisi penolakan dibersihkan, dan kalimat yang isinya penolakan dihitung. Layar game lalu menampilkan kartu "N kalimat berisi penolakan AI" dengan tombol **Perbaiki sekarang (QC terjemahan)**. Inject tidak pernah memasukkan penolakan ke game (teks asli dipakai sampai diperbaiki).
- **2026.12.27-ae**: **KiriKiri versi Inggris: tag kutip `["]`.** Pola kode KAG kini mengenali makro tanda kutip (`["]`, `[']`, `[“]`, seperti `[「]` di versi Jepang), dan kutip berpasangan hanya dianggap bagian tag bila jadi nilai atribut (sesudah `=`). Dulu `["]` tidak terbaca sebagai kode, sedangkan hasil AI seperti `[\"]kalimat utuh[\"]` atau `[ kalimat ]` terbaca sebagai SATU tag: `["]` yang hilang atau rusak lolos pemeriksaan kode, dan ratusan baris tertandai "Terlalu pendek" padahal terjemahannya lengkap. Tepi yang rusak (`[\"]…[\"]`, `[]…`, `[ … ]`, `[antilink]"…"`) dipulihkan otomatis tanpa AI (`jaga_kutip_kag`, lewat `jaga_kurung_jp`): saat Terjemahkan, saat Inject, dan saat Cek mutu dibuka (terjemahan buatanmu sendiri tidak disentuh).
- **2026.12.27-ad**: **Penolakan AI (game dewasa) tidak lagi tersimpan sebagai hasil.** Ringkasan cerita & tokoh: balasan berupa penjelasan batasan ("batasan keamanan sistem", "tidak dapat memproses", "I can't help with") dulu ikut tersimpan sebagai ringkasan dan dikirim sebagai konteks ke setiap permintaan terjemahan. Sekarang dikenali (`teks_penolakan`), dianggap gagal sehingga model lain dicoba; prompt analisis & revisi meminta ringkasan netral tanpa detail eksplisit. Ringkasan yang terlanjur berisi penolakan dibersihkan otomatis sebelum Terjemahkan/Jalankan semua (salinan di `ringkasan_ditolak.txt`; tokoh dipertahankan, atau dibuat ulang bila tanpa tokoh) dan tidak pernah dipakai sebagai konteks. Terjemahan/QC/Poles: penolakan di dalam satu ID (mis. JSON `{"t": "Maaf, saya tidak dapat menerjemahkan konten eksplisit"}`) dianggap belum diterjemahkan dan diulang dengan model lain (`baris_penolakan`, hanya frasa tentang AI/kebijakan, jadi dialog tokoh "Maaf, aku tidak bisa membantu" tetap diterima); hasil Poles berupa penolakan ditolak; daftar POLA_TOLAK ditambah frasa Indonesia. Terjemahan lama yang isinya penolakan: Cek mutu › **Berisi penolakan AI**, dan **QC terjemahan** menerjemahkannya ulang lebih dulu (teks lama disimpan di `tl_tolak`). Dengan Mode mesin **AI + cadangan Google/DeepL** (bawaan mode Seimbang), kalimat yang ditolak semua model AI kini benar-benar jatuh ke cadangan Google/DeepL (dulu penolakan dianggap sudah diterjemahkan sehingga cadangan tidak pernah dipakai), termasuk saat diulang lewat QC.
- **2026.12.29-h**: **Lebih ringan untuk game besar; hasilnya sama.** Diukur di game besar buatan sendiri (18.000 sampai 60.000 teks, `tests/sim_beban.py`): waktu, memori puncak, dan ruang sementara tiap tahap. (1) **Terjemahan, Cek kualitas, Inject**: pemeriksa per baris (komentar AI, bahasa, istilah) disaring dulu dengan kata wajibnya (`PolaTersaring`, `percepat.py`), indeks kalimat mirip dibangun sekali, cache teks menyimpan sidik, bukan isinya. (2) **Cakupan teks** (GameMaker, Siglus, dan engine lain): kalimat di data mentah dicari inti Rust (`ng_pindai_kalimat`). (3) **Unity**: blok LZ4 dikemas inti Rust, bukan Python; pengenal encoding lebih murah. (4) **GameMaker**: `data.win` dipetakan, tidak lagi dimuat utuh beberapa kali. (5) **Unreal**: pak dibuka sekali untuk semua file data di dalamnya, bukan sekali per file. (6) **RPG Maker XP/VX/Ace**: pembaca Marshal lebih cepat. Tanpa inti Rust, jalur Python tetap dipakai dengan hasil yang sama. Uji: `tests/tes_percepat.py`
- **2026.12.29-g**: **Cabang uji gabungan, kedua kali.** Pengecek QC terbaru (2026.12.29-a dan -b) disatukan dengan perbaikan 2026.12.29-c sampai -f, tanpa bentrok kode
- **2026.12.29-d**: **RPG Maker 2000/2003, 18 engine visual novel, dan APK RPG Maker XP/VX/Ace diukur dan diperbaiki lewat simulasi** (bagian 17; game buatan sendiri menurut format yang diketahui, belum game asli). Teks terambil: RPG Maker 2000/2003 434 -> 518 dari 518, 18 engine VN 45.668 -> 47.365 dari 47.367; APK RPG Maker XP/VX/Ace yang layak pakai 3 -> 11 dari 11. (1) **RPG Maker 2000/2003**: enkoding ditebak dari kewajaran teksnya (Jepang, Korea, Mandarin, Rusia, Polandia, Turki, Barat; dulu game Rusia/Polandia terbaca kacau), perintah jurus tokoh ikut diambil, syarat event yang membandingkan nama tokoh mengikuti nama terjemahan. (2) **Engine VN**: nama tokoh, pilihan, dan ucapan pendek berbahasa Inggris (`"Huh?"`, `I...`) kini terambil di Siglus, CatSystem2, Yu-Ris, FVP, QLIE, Majiro, Escu:de, EntisGLS, dan NeXAS; Siglus memakai kode adegannya (perintah teks dan nama) untuk memilah, tebakan isi hanya cadangan; nama aset berhuruf Jepang (`立ち絵_春香`, `ＢＧＭ０１`) tidak lagi ikut; narasi yang memuat kutipan (彼は「はい」と言った。) tidak lagi terbelah jadi nama + ucapan di Majiro dan HexenHaus; kalimat HexenHaus yang memuat ４ dan kanji tertentu tidak lagi terpotong; rilis Mandarin/Korea Escu:de terbaca benar; terjemahan FVP di atas 253 byte dipotong di batas kata dan dilaporkan. (3) **File rusak atau terpotong**: satu skrip rusak tidak lagi menghentikan seluruh game, dan arsip yang salinannya tidak lengkap disebut namanya beserta ukuran seharusnya (dulu "Engine tidak dikenali" atau isinya hilang tanpa kabar). File terkunci tetap dikenali, dilewati, dan dijelaskan; pembuka enkripsi tidak ditambah. (4) **APK RPG Maker XP/VX/Ace** yang membawa `Game.rgss3a` / `.rgss2a` / `.rgssad`: terjemahan kini ditulis ke dalam arsip itu; dulu ditaruh lepas di sampingnya sehingga pemutar tetap membaca teks lama. Uji baru: `tests/tes_vn_rusak.py`, `sim_lain/kasus_vnb.py`, `kasus_rm2k.py`, `fuzz_vnb.py`
- **2026.12.29-c**: **Cabang uji gabungan.** Menyatukan perbaikan terjemahan, Cek kualitas, Poles, dan tampilan tahap (2026.12.28-a sampai -e) dengan Asisten semua engine, ekstraksi, Inject, dan kemas ulang (2026.12.28-f dan 2026.12.29-e/-f). Satu bentrok, di pengenal tag TyranoScript/KiriKiri (`tyrano.py`): kedua sisi dipakai, jadi tag berspasi sesudah `[` dan macro buatan game sama-sama dikenali. Kemas APK juga tidak lagi melewatkan file hasil Inject yang ukuran dan detik waktunya kebetulan sama dengan aslinya (`_sama_file` membandingkan isinya). Asisten tidak lagi mengambil furigana (`[ruby]`) sebagai teks game. Simulasi baru `tests/sim_kemas.py --alur` menjalankan Jalankan semua lewat aplikasi dengan AI tiruan (`tests/sim_apk/ai_tiruan.py`), dari Ambil teks sampai APK; tambahkan `--teliti` untuk mode Teliti. Dua nomor versi yang kembar (28-b dan 28-c di cabang ekstraksi) diganti menjadi 28-f dan 28-g.
- **2026.12.29-f**: **Kemas ulang APK, APK pecahan, OBB, dan paket PC diperbaiki lewat simulasi** (`tests/sim_kemas.py`, 50 kasus: latih, sisihan, akhir). Yang layak pakai naik dari 21 menjadi 50. (1) **Unreal**: paket patch `_OCT_P` di OBB kini tanpa kompresi (dulu terkompresi sehingga tidak dibaca engine); `.ucas` besar dibaca langsung dari APK/OBB; data di `assets/main.obb.png` dikenali. (2) **Unity + OBB**: catatan OBB di `settings.xml` ikut diperbarui; dulu OBB hasil tidak dikenali game. (3) **Godot 4.5+**: tombol layar NgertiGame dicatat di `assets.sparsepck`; dulu `project.binary` terbaca terpotong. OBB berupa PCK didukung. (4) **Nama file Jepang/beraksen** di APK yang dibuat tanpa tanda UTF-8 tidak lagi rusak. (5) **APK pecahan**: salinan file yang sama di bagian lain ikut diganti, `standalones/` tidak ikut, dan APK dasar saja diperingatkan. (6) `.so` rata 16 KB. (7) OBB yang tidak berubah tetap disertakan. (8) **Memori**: file besar disalin bertahap (file 400 MB: dari 400 MB menjadi 2 MB). (9) **Ren'Py**: loader `.rpyc` juga dibuat untuk skrip yang disimpan dengan `RevertableDict`. (10) **app.asar**: berkas di luar arsip (`unpacked`), tautan, tanda bisa dijalankan, dan integritas per berkas dipertahankan; dulu paket seperti itu gagal dibuka. (11) Isi hasil dibandingkan dengan APK asli sebelum APK ditandatangani.
- **2026.12.29-e**: **Bongkar, Ambil teks, dan Inject dilengkapi untuk semua engine lain, lalu dibandingkan dengan cakupan alat pembaca format yang sudah ada.** (1) **RPG Maker MV/MZ** (`rpgm_isi.py`): argumen dan parameter plugin, skrip di event, notetag, dinilai dari tempat pakainya. **XP/VX/Ace** (`rgss_isi.py`): kalimat di skrip Ruby. **Ren'Py**: teks layar, pembicara, isi daftar/kamus, ekspresi. **KiriKiri/Tyrano** (`kag_isi.py`): macro buatan game, `[iscript]`, HTML, arsip di dalam .exe, tokoh tanpa nama tampil. **GameMaker** (`gamemaker_kode.py`): bytecode dibaca untuk membedakan teks yang digambar dari kunci dan nama aset; file bahasa di samping `data.win` (JSON/CSV/INI) ikut dibaca. **Twine** (`twine_isi.py`): makro, skrip cerita, widget, Harlowe, Chapbook, Snowman, Twine 1. **Wolf RPG** dan **NScripter**: teks lewat variabel, common event, database, perintah buatan game. (2) **Unreal IoStore** (`unreal_aset.py`): kepala paket di `.utoc/.ucas` dibaca (UE 4.27-5.6), nama kelas diambil dari `global.utoc`, dan string biasa kini terambil serta ditulis balik ke wadah kecil `<nama>_OCT_P.utoc/.ucas/.pak`; wadah asli tidak disentuh. Wadah yang daftar nama filenya dihapus tetap terbaca. UE 4.25-4.26 IoStore hanya teks berkunci. (3) **Unreal Engine 1-3** (`unreal_lama.py`): file bahasa `Localization/INT/*.int` dan `Coalesced_*.bin` yang tidak terenkripsi, termasuk penyesuaian ukuran di `*TOC.txt`. (4) **Unity 5 IL2CPP**: susunan field dari metadata v21-v23 (sebelumnya mulai v24). (5) **Ren'Py RPA-1.0** (`.rpi` + `.rpa`). (6) **File terkunci** dikenali di semua engine, disebut namanya, dilewati, dan tidak ditulis; file lain tetap diproses. (7) **Pencari Kunci**: laporan yang gagal menyebut sebabnya (terenkripsi, format belum dikenal, ternyata tidak terenkripsi, file tidak lengkap) dan jalan lain yang tersedia; cara mencari kuncinya tidak berubah, dan arsip yang dulu diam-diam tidak dinilai kini ikut dilaporkan. Acuan format: GARbro (MIT), Godot RE Tools (MIT), retoc (MIT), Il2CppDumper (MIT); UndertaleModTool, AssetRipper, UE Explorer, dan FModel (GPL-3) hanya dilihat cakupannya. Kode pembaca ditulis sendiri. **Belum didukung**: arsip Silky's terkompresi, arsip NOA (EntisGLS), Unreal `.upk` (hanya file bahasanya), Godot 2, dan engine yang belum ada pembacanya (mis. RealLive, CMVS, LiveMaker, NekoSDK, YukaSystem, Cocos Creator).
- **2026.12.28-g**: **Bongkar, Ambil teks, dan Inject dikerjakan ulang untuk Unity, Unreal, dan Godot**, dinilai lewat simulasi dengan alat dan format asli tiap engine (`tests/sim_ekstraksi.py`, bagian 17). **Unity**: field dinilai per wadah tanpa AI, susunan field IL2CPP dan SerializeReference, string kode lewat IL, metadata sampai v108, SerializedFile v23/v26, bundle v9, versi Unity yang dihapus, `.data.gz`, lirik dan tabel tanpa ekstensi. **Unreal**: teks di dalam `.uasset`/`.umap` (FText, StringTable, string biasa) di pak dan IoStore, kompresi LZ4, Zstd, dan Oodle, `.locres` baru untuk game tanpa lokalisasi. **Godot**: PCK v4 (Godot 4.7), `.sparsepck` Android, skrip `.gdc` terkompilasi, properti buatan game, `.po`, file teks per isinya, pembanding di skrip ikut diganti. **File terkunci** di ketiga engine dikenali, dijelaskan, dilewati, dan tidak disentuh; pembuka enkripsi tidak ditambah.
- **2026.12.28-f**: **Asisten perbaikan membaca cara penulisan skrip tiap engine dan memperbaiki Ambil teks sendiri di semua engine** (dulu hanya Unity). Urutannya (`penerjemah_bagian/asisten_engine.py`): (1) **Profil engine**: versi, susunan folder, dan "wadah" teks yang belum diambil (atribut tag/macro, argumen plugin, notetag, perintah, fungsi, field, file teks, isi arsip yang tidak terkunci), dinilai dari isinya: kalimat, kode, atau meragukan. (2) **Dugaan penyebab**, termasuk yang tidak bisa diperbaiki (file terkunci, file hilang/rusak, skrip terkompilasi, teks di kode) dengan penjelasannya. File terkunci hanya dikenali, tidak dibuka. (3) **Uji di salinan kecil** (`_uji_asisten/`, hanya file bukti, tanpa gambar/suara, maks 200 MB): ambil teks, isi terjemahan contoh, inject, ambil lagi. (4) Resep yang lulus dijalankan penuh dan dipakai hanya bila teks tampil bertambah dan tidak ada yang hilang; disimpan per game, ikut dipakai saat Inject, bisa dikembalikan dari kartu. Resep yang gagal tidak diuji ulang selama gamenya sama. (5) **AI** (`asisten_ai`, sakelar "Tanya AI bila ragu"): paling banyak satu permintaan per game, hanya memilih dari resep yang ada, hasilnya tetap diuji. Resep: KiriKiri/Tyrano (tag & macro buatan game, skrip di luar folder biasa atau berakhiran lain), RPG Maker (notetag, argumen plugin MV/MZ), Ren'Py (fungsi, variabel, layar; skrip tidak diubah), Godot (properti/skrip lain), GameMaker (teks berkode), Twine (makro), NScripter (perintah buatan), Artemis (tag lain), Unreal (bahasa sumber terlengkap), VN biner + RM2K + Wolf (enkoding GBK/Big5/Korea/Sirilik/Latin dan kalimat selain bahasa Jepang), semua engine teks (file .json/.csv/.txt/.xml tambahan). Mode *Hanya beri tahu* menampilkan temuannya sebagai tombol **Coba**. Batas waktu: `asisten_batas_pindai` (12 detik), `asisten_batas_detik` (150 detik). Perbaikan bawaan ikut: skrip WillPlus ROR2 tertentu tidak lagi salah dibaca sebagai skrip polos. **Simulasi** (`tests/sim_asisten.py`, game buatan, 11 putaran, tiga kelompok; kelompok akhir tidak pernah dipakai saat memperbaiki). Kasus latih: perbaikan berhasil 0/64 (versi lama) → 23/48 → 41/43 → 45/52 → 60/64 → 63/64 (kasusnya ditambah di tengah jalan). Kelompok sisihan: 0/48 → 39/48 → 46/48. Kelompok akhir: 0/38 → 34/38 → 36/38, sebab ditebak benar 38/39. Game sehat yang terganggu 2 dari 95, perbaikan yang merusak 0 dari 160, AI 6 permintaan untuk 255 game. Belum bisa/sebagian: HexenHaus (panjang teks tetap, sebagian kalimat selain Jepang terlewat), teks Ren'Py bervariabel di dalam kode, TJS/`[iscript]`, `.gdc` terkompilasi, perintah plugin MV lama (356, masuk Tinjau), QLIE belum tersimulasi, Unity tetap memakai resep yang sudah ada. Uji: `tests/tes_asisten_engine.py`.
- **2026.12.27-ac**: **Kotak dialog untuk semua engine + Asisten perbaikan untuk semua engine.** Pembungkus teks: engine yang punya cara pindah halaman/kotak kini memindahkan kelebihan baris ke halaman berikutnya, bukan membiarkannya meluber: RPG Maker MV/MZ/XP/VX/Ace/2000/2003 (kotak baru, sudah ada), KiriKiri (`[p][er]`), **TyranoScript** (baru: dibungkus per kata seperti KAG lalu `[p]`; bila dialog asli tidak memakai `[r]`, ukuran kotak dibaca dari `[position layer=message0 width height margin*]` dan `[deffont size]`/`Config.tjs`), **NScripter** (baru: `\` di ujung baris terakhir tiap halaman, ditambahkan sesudah pemeriksaan kode). Engine lain (Ren'Py, Unity, Godot, Unreal, GameMaker, Twine, Wolf, VN biner) tidak bisa dipecah: dialog yang lebih panjang dari kotaknya ditandai (lebar & jumlah baris dari dialog asli bila game memindah baris sendiri; selain itu isi kolom dibanding dialog asli terpanjang game, kelonggaran `toleransi_kotak` 1.15, dan harus >1,3x aslinya sendiri). Muncul di **Cek mutu › Tidak muat di kotak dialog**, peringatan Pratinjau dialog di editor, ringkasan sesudah Inject (`kotak_dialog.json`), dan **QC terjemahan** mempersingkatnya dengan AI (alasan batas kolom/baris; hasil yang malah lebih panjang ditolak; setelan `qc_persingkat`, `cek_kotak`). `kag_pisah_bawaan` = kosong mematikan pemecahan halaman untuk semua engine. Asisten: kini untuk **semua engine**. Unity tetap memakai resep baca otomatis; engine lain dinilai dari hasil Ambil teks dan catatan proses (pesan [SKIP]/terenkripsi/gagal dibuka/memori/file tidak ditemukan) dengan 7 tahap umum (Cari berkas, Buka arsip/kunci, Baca skrip/data, Ambil teks, Masukkan teks, **Kotak dialog**, Tulis ke game); galat dicatat di tahap yang ditebak dari jenisnya. Saran aksi (tombol **Jalankan**): Pencari Kunci, Cari kalimat yang belum terambil (RGSS), Persingkat dialog yang tidak muat (lalu Inject lagi). Inject semua engine: teks yang gagal masuk, banyak teks dilewati karena kode berbeda (≥5 atau ≥2%), dan dialog yang tidak muat dicatat; catatan ringan (banyak kalimat terambil, hanya sebagian file dilewati) tidak menambah angka di ikon.
- **2026.12.27-ab**: **KiriKiri: teks dialog tidak lagi meluber ke bawah kotak.** Game KAG yang skripnya tidak memakai `[p][cm]`/`[p][er]` di tengah teks dulu dibungkus per kata tanpa pindah halaman, jadi terjemahan yang lebih panjang dari aslinya ditumpuk di satu halaman dan baris bawahnya keluar kotak (tidak terbaca di Kirikiroid2). Sekarang kelebihan baris dipecah ke halaman baru dengan tag bawaan KAG `[p][er]` (tunggu klik, kosongkan kotak); setelan `kag_pisah_bawaan` (`[p][er]` / `[p][cm]` / kosong = tidak dipecah). Pratinjau dialog di editor memakai aturan yang sama. **Menu QC terjemahan**: cek kualitas AI (proses 2) bisa dijalankan sendiri kapan saja tanpa menerjemahkan ulang (menu `Q`, di aplikasi: Periksa & perbaiki › QC terjemahan). Bagian yang sudah dicek dan terjemahannya tidak berubah dilewati; hanya baris yang dinilai salah dengan bukti yang diterjemahkan ulang. `QU` / "QC terjemahan dari awal" mengabaikan catatan sesi sebelumnya dan mengecek semua bagian lagi. Jalan walau cek otomatis sesudah Terjemahkan dimatikan; QC yang terhenti diberi tombol Lanjutkan.
- **2026.12.27-aa**: **Asisten perbaikan untuk engine sulit (Unity), tahap A+B.** Ambil teks & Inject Unity dicatat per tahap (Cari berkas, Buka kunci, Buka bungkus, Baca isi, Ambil teks, Masukkan teks, Bungkus ulang) dengan lampu hijau/kuning/merah; galat di tengah proses mencatat tahap tempat berhenti. Hasil dinilai tanpa AI: file gagal dibuka (memori, terenkripsi: kepala tak dikenal + isi sangat acak), bundle yang dilewati karena tampak tanpa teks, kalimat di field MonoBehaviour yang belum dikenal, TextAsset biner besar (format khusus), teks yang kebanyakan dari kode, file data kecil (cerita diunduh setelah game dibuka). Mode **Otomatis** (bawaan) mencoba maksimal 2 **resep aman** (hanya cara membaca; file game tidak diubah, kuota AI tidak dipakai): baca bundle besar per bagian, buka bundle yang tampak tanpa teks, ambil field berisi kalimat, pindai biner, deteksi XOR, StreamingAssets, UI Toolkit, teks di kode. Resep dipakai hanya bila hasilnya jelas lebih baik; bila tidak, hasil & file kerja dikembalikan. Resep yang berhasil disimpan per game (`asisten/resep.json`) dan dipakai juga saat Inject; pustaka di HP (`asisten_pustaka.json`) mencatat resep per sidik jari masalah (resep yang selalu gagal tidak dicoba lagi). Pengaturan sementara resep tidak pernah tersimpan ke pengaturan umum. **Ikon mengambang** di aplikasi (bisa digeser, menempel ke pinggir; abu-abu/biru/hijau/merah + angka) dengan gelembung pesan dan panel kartu per game: lampu 7 tahap, temuan, tombol Coba resep, Kembali ke cara bawaan, Lanjut dari tahap ini, Laporkan kendala. Notifikasi akhir proses menyebut catatan asisten. Pengaturan › Asisten perbaikan: mode Otomatis / Hanya beri tahu / Mati, ikon Selalu / Hanya saat ada catatan / Mati. Ikon hanya disegarkan saat aplikasi dibuka/kembali dan proses selesai (tanpa polling). Kirim log menyertakan catatan asisten game terakhir.
- **2026.12.27-z**: **Terjemahan bergeser: percakapan santai tidak lagi salah ditandai.** Kalimat Jepang santai sering selesai tanpa tanda baca (食事は終わったわ, 部屋にいるの, 平気よ) dan dulu dianggap "terpotong"; karena terjemahannya bertitik, baris yang benar dinilai lebih cocok dengan kotak sebelah. Kini akhir kalimat asli dibedakan: pasti selesai (。！？…), pasti terpotong (、 atau partikel sambung て/が/を/けど/から/との/しか...), atau tidak pasti; akhir kalimat hanya dibandingkan bila kedua kalimat yang dibandingkan jelas jenisnya. Pada data Rural Homecoming 2 semua yang ditandai tetap pergeseran sungguhan.
- **2026.12.27-y**: **Campuran Mandarin + Jepang lebih tepat dikenali.** Kalimat Mandarin yang diselipi nama katakana atau kutipan Jepang (我叫サクラ，你呢？ / 她說：「さようなら」) dulu dianggap Jepang karena satu huruf kana; kini dianggap Mandarin bila di luar kutipan tidak ada hiragana dan ada huruf khas Mandarin. Daftar huruf khas Mandarin sederhana diperluas (获得经验值, 攻击力), dan kanji bentuk Jepang (戦闘, 経験, 気) tetap Jepang walau bahasa sumber Mandarin. Teks yang ditulis sama persis di kedua bahasa (注意事項, 誰) mengikuti bahasa sumber pilihan. Bahasa kalimat kini dinilai dari teks di luar kurung/kutipan: kalimat Korea berisi nama Jepang (사쿠라(さくら)야) tetap Korea, kalimat Inggris yang mengutip Jepang (Minji said 「ありがとう」) tetap Inggris dengan kutipannya dibiarkan. Simulasi 8 pilihan bahasa sumber x 19 kalimat campuran 2-3 bahasa dijadikan tes otomatis.
- **2026.12.27-v**: **Pindah menu tidak lagi tertahan.** Tab Game dulu menunggu daftar game dipindai ulang (di HP 1-2 detik pada penyimpanan bersama) dan sampul dibuat satu per satu di jalur tampilan sebelum layar bergeser. Kini layar bergeser dulu, daftar dan sampul dimuat Python di latar, rak digambar ulang hanya bila isinya berubah. Hasil daftar disimpan dan dibuang saat ada perubahan (panggilan yang mengubah sesuatu, proses selesai, impor) atau saat aplikasi dibuka lagi/tombol Segarkan.
- **2026.12.27-w**: **Kalimat Inggris berkurung Jepang tidak lagi dianggap Jepang.** Rilis Inggris dari game Jepang sering memakai 「」, tanda panjang ー, atau istilah katakana dalam kurung; satu huruf kana dulu membuat seluruh kalimat dianggap Jepang. Dengan bahasa sumber Inggris, kalimat itu ditandai "bahasa lain": tidak diterjemahkan dan hilang dari Cek mutu › Belum diterjemahkan (dengan bahasa sumber Jepang malah muncul). Kini kalimat yang hampir semuanya huruf Latin dinilai dari huruf Latinnya (juga nama Han/Hangul dalam kurung, mis. "Hey, Minji (민지)!"); tanda lama yang keliru dilepas otomatis. Saat AI menyalin teks asli, permintaan ulangnya menegaskan bahwa kalimat Inggris juga wajib diterjemahkan.
- **2026.12.27-t**: **Terjemahan bergeser ke kotak sebelah dikenali dan diulang.** Pada narasi yang dipecah per baris (satu kalimat Jepang dibagi ke beberapa kotak), AI kadang menyusun ulang kalimat lalu isinya meluber ke kotak berikutnya: tiap kotak berisi terjemahan kotak sesudahnya, lalu satu kalimat muncul dua kali di ujung. Di game tampak sebagai dialog acak, diulang, salah tokoh, ada yang hilang (Rural Homecoming 2: ±160 baris di 14 tempat). Kini (1) pemeriksa batch mengenali pergeseran dari ciri murah tanpa AI (baris asli yang selesai mendapat setengah kalimat dan sebaliknya, tanda tanya/seru, panjang, dua baris berturutan berterjemahan sama) lalu mengulang batch itu, dan bila tetap bergeser batch dibelah lebih kecil; (2) prompt melarang isi ID meluber ke ID lain; (3) Cek mutu punya kelompok baru **Terjemahan bergeser** (dihitung per file menurut urutan naskah, celah pendek di antara bagian bergeser ikut ditandai) yang bisa dipilih semua lalu Terjemahkan ulang, dan Jaga otomatis ikut mengulangnya sebelum Inject. Pengaturan `cek_geser` (bawaan nyala).
- **2026.12.27-u**: **Terjemahkan gambar & Penjelajah: Artemis (.pfs) dan Wolf RPG (.wolf).** Gambar di dalam arsip kedua engine ini kini terdaftar, bisa dipindai, diedit, dan diganti. Artemis: penggantinya masuk arsip patch bernomor (`root.pfs.000` dst.) bersama skrip, arsip asli tidak diubah. Wolf RPG: penggantinya ditulis ke arsip `.wolf` saat arsip dibangun ulang bersama teks (letak gambar ditulis seperti berkas lepas: `Data/Picture.wolf::Title.png` -> `Data/Picture/Title.png`), tanpa menaruh berkas lepas yang bisa membuat game membaca folder Data. Arsip Wolf dibuka utuh oleh inti Rust, jadi arsip data/peta/suara tidak ikut dibuka dan arsip yang terlalu besar untuk memori HP ditolak. Inject gambar saja di kedua engine menjalankan Inject lengkap. Engine lain dengan gambar di dalam arsip khusus (BGI, CatSystem2, Yu-Ris, QLIE, Siglus, FVP, NScripter, GameMaker, Godot, Unity) belum didukung.
- **2026.12.27-r**: **Terjemahkan gambar & Penjelajah: gambar di dalam arsip XP3 KiriKiri (termasuk game Kirikiroid2).** Dulu hanya arsip RPA dan RGSS yang dibuka, jadi game KiriKiri yang gambarnya ada di `data.xp3`, `bgimage.xp3`, `image.xp3` dll. (hampir semua) menampilkan "Tidak ada gambar". Kini isi XP3 ikut terdaftar per folder (folder judul/sistem/bgimage disarankan otomatis), bisa dipindai, diedit dan diganti lewat Penjelajah; penggantinya ditulis ke `patch.xp3` buatan aplikasi saat Inject (dibaca game lebih dulu daripada `data.xp3`). Gambar dalam arsip tanpa folder diberi folder sesuai nama arsip (`bgimage.xp3::title.tlg` -> `bgimage/title.tlg`). Arsip yang disamarkan XOR oleh game (kuncinya tercatat saat Ambil teks dan aturannya dikenali) dibuka otomatis, dan patch-nya disamarkan dengan aturan yang sama. Patch buatan aplikasi sendiri tidak ikut didaftar. Arsip XP3 berenkripsi khusus (bukan XOR yang dikenali) tetap tidak bisa dibaca.
- **2026.12.27-s**: **Hapus cadangan .bak game yang lama tidak dipakai.** Cadangan `.bak` (folder `teks.bak` sebelum Ambil teks ulang, `ringkasan.txt.bak`, cadangan tinjauan, dll.) menumpuk di folder kerja. Kini Kelola proyek › Bersihkan file sementara (dan Bersihkan + cache) ikut menghapusnya dari game yang sudah 14 hari tidak disentuh (cadangannya pun setua itu); game yang masih dipakai tidak disentuh. Pengaturan › Penyimpanan: sakelar "Hapus cadangan .bak game yang lama tidak dipakai" dan pilihan 7/14/30/60 hari. Bersihkan ruang menampilkan kelompok "Cadangan .bak" per game beserta umurnya; yang dari game lama sudah dicentang. Terjemahan, kamus, istilah dan cadangan file asli game (`_asli`) tidak pernah ikut terhapus.
- **2026.12.27-q**: **Game Jepang: kalimat Cina tradisional tidak lagi dianggap Jepang.** Huruf Han tanpa kana dulu dianggap Jepang kecuali memakai bentuk Cina sederhana, jadi baris Cina tradisional (繁體) di game Jepang yang membawa naskah Cina ikut diterjemahkan walau bahasa asal Jepang dan bahasa lain disaring, dan ikut dibaca analisis cerita sehingga nama tokoh dieja pinyin (天野 -> Tianye). Kini huruf khas tradisional dan partikel Mandarin (們 這 說 嗎 呢 你 妳 會 對 氣 dll.) tanpa kana menandai Mandarin; nama dan istilah kanji pendek tetap Jepang. Analisis tokoh dan aturan nama juga meminta bacaan Jepang untuk nama kanji (天野 -> Amano, bukan pinyin). Baris Cina yang terlanjur diterjemahkan kembali ke aslinya saat Terjemahkan berikutnya (bila bahasa asal disaring, seperti sebelumnya untuk bahasa lain). **Poles** kini ikut penyaringan bahasa: baris bertanda bahasa lain atau dibiarkan asli, dan baris yang jelas bukan bahasa asal (mis. Cina di game Jepang), tidak dipoles; di game yang aslinya sudah berbahasa tujuan, baris Jepang/Cina/Korea yang belum diterjemahkan tidak dikirim ke Poles.
- **2026.12.27-p**: **Cek mutu: Batalkan hasil poles yang bermasalah.** Untuk game yang sudah terlanjur dipoles sebelum perbaikan Poles (2026.12.27-n), Cek mutu menampilkan tombol *Batalkan hasil poles yang bermasalah (N)* bila ada baris hasil Poles yang (a) memunculkan temuan Cek mutu yang tidak ada di teks sebelum dipoles, atau (b) sebelum dipoles sudah kamu betulkan sendiri lalu tertimpa. Daftarnya ditampilkan dulu (sekarang → sebelum dipoles, alasannya), semua tercentang dan bisa dipilih; yang dikembalikan memakai teks sebelum dipoles seperti tombol ↺ Batalkan di editor, hasil poles masuk riwayat kalimat, dan baris itu tidak langsung dipoles lagi. Hasil poles lain yang membaik tetap dipakai.
- **2026.12.27-o**: **Cek mutu: hasil Terjemahkan ulang ditampilkan dulu.** Setelah *Terjemahkan ulang … dengan AI* (per kelompok, semua yang bermasalah, atau kalimat terpilih), Cek mutu menampilkan kartu *Hasil terjemahan ulang*: tiap kalimat dengan teks sebelum → sesudah dan statusnya (berubah & lolos cek, berubah tapi masih perlu dicek, atau **tidak berubah**). Dulu kalimat langsung hilang dari daftar tanpa terlihat apakah memang berubah. Kalimat bisa diketuk untuk dibetulkan sendiri atau dikembalikan ke terjemahan lama (*Pakai yang lama*); kartu disembunyikan dengan *Sudah dicek*. Rinciannya juga tersimpan di `hasil_ulang_mutu.json`.
- **2026.12.27-n**: **Poles tidak lagi menambah temuan Cek mutu.** (1) Tiap hasil Poles kini diperiksa dengan pemeriksaan yang sama seperti ruang Cek mutu (kode/tag, titik akhir terpotong, sisa kata Inggris/Jepang, istilah, panjang, kode rusak, lebar kotak UI); hasil yang memunculkan peringatan yang belum ada di teks sebelumnya ditolak, teks lama dipakai. Dulu hanya tag, sapaan, istilah dan panjang yang dicek, sehingga setelah semua temuan dibetulkan, Poles bisa memunculkan beberapa temuan baru. (2) Baris yang sudah kamu betulkan sendiri (editor / Cek mutu, sumber *manual*) tidak dipoles lagi, jadi perbaikanmu tidak ditimpa AI. Hidupkan `poles_baris_manual` bila baris itu tetap ingin dipoles.
- **2026.12.27-m**: **Bundle Unity yang lebih besar dari memori HP kini dibaca, tidak dilewati.** Dari laporan: seluruh isi game ada di satu bundle `android.ab` (butuh ±5,3 GB bila dibuka utuh, HP punya ±3 GB) sehingga dilewati dan hanya teks lobi/login yang terambil. Ambil teks kini membuka file aset (node serial) di dalam bundle satu per satu langsung dari blok-bloknya; node gambar & suara (.resS/.resource) tidak dibuka, dan objek node sebelumnya dilepas sebelum node berikutnya dibaca. Node yang sendiri pun melebihi memori dilewati dengan keterangan. Inject untuk bundle seperti ini sudah memakai jalur hemat memori yang sama (node per node). Mati: `unity_baca_per_bagian`.
- **2026.12.27-l**: Pemeriksaan memori Unity tidak lagi salah melewati file aset biasa (sharedassets, resources.assets, level1, bukan bundle): kebutuhannya kini dihitung ukuran file + 25%, karena file seperti itu tidak dibuka ulang ke penampung kedua. Dulu dihitung 4x ukuran file sehingga file data utama game di HP bermemori kecil dilewati dan teks menu/dialognya tidak ikut terambil.
- **2026.12.27-k**: Uji kemas ulang Unity tidak lagi salah melapor *jumlah objek berubah (9 -> 9)* untuk file aset lepas bernama hash (bukan bundle): objek kini dicocokkan menurut urutan file serial, bukan namanya, karena file yang dibuka lagi dari memori mendapat nama bawaan lain.
- **2026.12.27-j**: **Unity di HP bermemori kecil tidak lagi menutup aplikasi.** Dari laporan crash: proses Python berhenti mendadak saat membuka bundle besar, dan aplikasi tertutup saat Android meminta memori dilepas. (1) Blok LZ4 bundle dibuka inti Rust (`ng_lz4_buka_ke`) langsung ke penampungnya; LZ4 cadangan murni Python di aplikasi sekitar 40x lebih lambat (HP panas) dan penampungnya terus membesar. (2) UnityPy bawaan aplikasi menulis semua blok ke satu penampung seukuran isi bundle; dulu blok disimpan lalu digabung sehingga memori sempat 2x isi bundle. (3) Sebelum dibuka, bundle besar dibandingkan dengan memori HP yang tersisa (dari kepala bundle); bila jelas melebihi, bundle itu dilewati dengan keterangan *terlalu besar untuk memori HP saat ini (butuh ±…, tersedia ±…)* dan bundle lain tetap diproses (`unity_cek_memori`). (4) Permintaan lepas memori dari Android tidak lagi membuat thread baru berkali-kali (dulu gagal *pthread_create* dan aplikasi tertutup). (5) Waktu catatan crash Python tidak lagi tertulis 1970.
- **2026.12.27-i**: **Ambil teks Unity: dialog terambil lagi saat memori HP sempit, dan kembali ringan.** (1) Bila memori HP penuh saat membaca isi objek (MonoBehaviour/TextAsset), objek itu dulu dianggap *tanpa typetree* lalu dipindai biner, sehingga yang terambil hanya string kode dan dialognya hilang. Kini memori dilepas lalu objek dibaca sekali lagi; bila tetap gagal, bundle itu dilaporkan *memori HP tidak cukup untuk membaca isinya* dan tidak dipindai biner. (2) Cache hasil baca bundle (2026.12.27-g) dulu menulis satu file JSON untuk setiap bundle selagi bundle sebelumnya masih di memori, sehingga HP panas dan bundle berikutnya gagal dibuka. Kini bundle dilepas dulu, hanya bundle yang dibacanya ≥ 1,5 detik yang disimpan, ditulis langsung ke file, dan bundle yang tidak terbaca lengkap tidak disimpan. Cache lama dibuang otomatis. (3) Objek kode program tidak lagi ditahan di memori untuk sidik cache.
- **2026.12.27-h**: **Laporkan kendala.** Tombol baru di Pengaturan › Lainnya dan di Catatan crash membuka formulir laporan bug di GitHub NgertiGame yang sudah terisi versi aplikasi, HP, game, dan crash terakhir, sehingga pengguna mana pun bisa melaporkan masalah ke satu tempat yang sama. Log ZIP disimpan dulu lewat *Simpan log* lalu dilampirkan di formulir.
- **2026.12.27-g**: **jam pulih kuota, layar proses lebih ringan, riwayat crash, lebar huruf KiriKiri, cache Unity, aplikasi dibuka lebih cepat.** (1) Jam pulihnya kuota Gemini kini mengikuti jam musim panas Amerika: pukul 14.00 WIB selama Maret–November dan 15.00 WIB selama November–Maret (dulu selalu 15.00, jadi hitung mundur dan Lanjut otomatis menunggu satu jam terlalu lama di musim panas). (2) Layar proses menanyai Python lebih jarang selagi tidak ada perubahan (jeda naik bertahap sampai 1,2 detik, 4 detik bila aplikasi di latar) dan kembali cepat begitu ada keluaran baru, jawaban, atau batal: sekitar 80% lebih sedikit panggilan selagi menunggu. (3) **Riwayat crash** di Pengaturan › Lainnya (lihat Kirim log). Bagian Pengaturan digambar sendiri-sendiri sehingga satu galat tidak mengosongkan halaman. (4) KiriKiri: lebar huruf diukur dari font yang dibawa game untuk pembungkusan Inject dan pratinjau editor; game tanpa pemisah halaman tidak lagi galat saat dibungkus. (5) Unity: hasil baca bundle yang lama dibaca disimpan, jadi Ambil teks ulang melewati bundle besar yang tidak berubah. (6) Bagian tampilan yang jarang dipakai (wizard gambar, Porting, tata letak tombol, Alat berkas, Istilah, Cek mutu, laporan uji, opsi ekstrak; ±80 KB skrip) dipindah ke `web/lanjut.js` dan baru dimuat saat pertama dibuka, dan pengukuran lebar layar dijalankan setelah layar pertama tampil.
- **2026.12.27-f**: **hitung mundur kuota, tanda status, catatan crash, slot bahasa Unity, pratinjau KiriKiri.** (1) Saat ada key yang kuotanya habis, kartu penyedia di Pengaturan menampilkan *Kuota harian pulih ±5 j 12 mnt lagi, sekitar pukul 15.05*; layar proses menampilkan hal yang sama selagi ada model yang habis, dan *Lanjut otomatis ±… lagi* bila proses berhenti menunggu kuota (diperbarui tiap 30 detik). (2) Judul kelompok Pengaturan memberi tanda walau tertutup: *5 dari 7 key habis*, *Semua key habis · pulih ±…*, *Belum ada key*, *N key ditolak*, *Notifikasi mati*, *Tertunda · lanjut ±jam*, mesin dijeda/batas harian tercapai. (3) Catatan crash otomatis dan tawaran *Kirim catatan?* saat aplikasi dibuka lagi (lihat bagian Kirim log). Langkah awal aplikasi (panduan, apa yang baru, cek pembaruan & crash) kini berjalan sendiri-sendiri sehingga satu galat tidak menghentikan yang lain. (4) Game Unity berbahasa banyak: baris kosong di bahasa sumber diambil dari bahasa lain, dan terjemahan bisa ditulis ke slot bahasa lain (Pengaturan › Gaya terjemahan). (5) 🖼 Pratinjau dialog di editor kini juga untuk KiriKiri (KAG), dengan ukuran kotak dan pecah halaman yang sama dengan Inject.
- **2026.12.27-e**: **Pengaturan dilipat per kelompok.** Halaman Pengaturan kini berupa daftar 12 kelompok (ikon, judul, ringkasan isi); isinya terbuka saat diketuk dan hanya satu kelompok terbuka sekaligus, jadi tidak perlu menggulir panjang. Kelompok terakhir yang dibuka diingat; bila belum ada API key, kelompok *API key AI* terbuka sendiri. Pencarian tetap menelusuri semua kelompok (yang cocok tampil walau kelompoknya tertutup), dan tombol kembali menutup kelompok yang terbuka.
- **2026.12.27-d**: **layar proses tidak lagi meluber.** Teks panjang tanpa spasi (path file, nama model) dipatahkan di dalam kartu, path ditampilkan sebagai nama file saja (`…/nama.bundle`; log lengkap tetap utuh di *Lihat detail proses*), judul tahap dan jumlah teks dibatasi 2 baris, dan cincin progres mengecil di layar sempit. **Daftar API key di Pengaturan diringkas**: satu baris per key (key + status singkat: *lancar*, *dibatasi/menit*, *kuota habis · N model*, *ditolak*) dengan angka pemakaian di bawahnya; nama model yang habis baru tampil saat statusnya diketuk; lebih dari 3 key dilipat (*Tampilkan N key lain*); ringkasan per penyedia di judul kartu (mis. *6 key · 1 siap, 5 habis/ditolak*); kotak penjelasan API key hanya tampil sebelum ada key, dan tombol *Dapatkan key* menjadi tautan kecil setelah key diisi.
- **2026.12.27-c**: **Pencari Kunci memuat semua game.** Dulu daftarnya meminjam daftar menu Porting, yang sengaja membuang game hasil ekstrak APK, jadi game seperti port Unity dari APK tidak muncul. Kini daftarnya sendiri (`kunci_daftar`): semua game yang dikenali (yang dari APK diberi tanda *dari APK*), folder yang engine-nya belum dikenali, dan di bawahnya APK yang belum diekstrak sebagai keterangan.
- **2026.12.27-b**: **gamepad di dalam game terasa lebih luwes.** Arah D-Pad dan analog kini dibaca dari sudut jari terhadap pusat kontroler (bukan dari panah yang tepat tersentuh), jadi jari bisa menggeser memutar tanpa terputus, tetap terbaca walau sedikit keluar dari gambar, dan arah lama dilepas sebelum arah baru ditekan. Ada histeresis agar arah tidak bergetar di perbatasan, zona mati kecil di tengah, diagonal analog dipersempit (arah lurus lebih mudah), kenop analog kembali ke tengah dengan halus, tombol aksi menerima sentuhan sedikit di luar lingkarannya (dan jari yang bergeser ke tombol sebelah ikut terbaca), animasi tekan/lepas lebih hidup, dan ada **getar halus** saat ditekan (bisa dimatikan di 🕹 Atur; di APK memakai umpan balik sentuh Android lewat `OCTAPK.getar`, tanpa izin tambahan). Buat ulang APK game-nya agar perbaikan ini ikut.
- **2026.12.27-a**: **layar proses dirombak agar ringkas.** Kartu atas berisi cincin progres beranimasi (persen di tengah, berubah jadi ✓/✕ saat selesai), judul tahap, jumlah teks, waktu berjalan & perkiraan sisa, serta kegiatan terakhir. Di bawahnya daftar langkah (✓ selesai, langkah yang berjalan berdenyut) dan maksimal 3 catatan penting (peringatan/galat). Log teknis disembunyikan di balik **Lihat detail proses** dan baru digambar saat dibuka, jadi aplikasi lebih ringan selagi proses berjalan.
- **2026.12.26-f**: **dua jenis kunci istilah.** `X = =` kini *kunci label* (tetap asli di menu, perintah, nama item, dan bila disebut sebagai menu dalam kalimat seperti `[Escape]`; di dialog diterjemahkan sesuai konteks) atau *kunci penuh* (selalu persis, untuk nama). Nama pembicara, nama aktor, dan tokoh ringkasan otomatis kunci penuh; istilah lain kunci label. Format baru (lama tetap berlaku): `X = = [penuh]`, `X = = [label]`, dan padanan untuk kalimat `X = = | kabur/lari` (AI memilih yang cocok, Google/DeepL memakai yang pertama). Layar Istilah menampilkan jenis kunci, bisa diganti, dan padanannya bisa diisi. AI diberi tahu mana LABEL dan mana TETAP; pemeriksaan hasil, cek kualitas, Cek mutu (tanda baru *Istilah label di dialog*), dan Google/DeepL mengikuti jenis kunci. *Seimbang*: menu, nama item, dan teks sistem pendek lewat Google/DeepL dengan istilah dilindungi; dialog AI; cek kualitas **selektif** (hasil mesin, hasil kamus, baris yang lolos dengan catatan, dan baris bertanda Cek mutu, masing-masing dengan 2 baris konteks). *Hemat kuota*: cek selektif juga. *Teliti*: cek semua dialog. Jalur paralel dipotong di pergantian bab/file. Terjemahan ulang hanya disalin ke kalimat kembar di adegan yang mirip. Mesin tidak mengisi teks pendek sebelum bahasa tujuan dicatat (mencegah penolakan 'sudah diterjemahkan ke bahasa lain').
- **2026.12.26-e**: semua mode memakai alur terjemahan yang sama dengan sebelum ada mode (konteks berurutan, ringkasan cerita & tokoh, kata ganti, istilah, koreksi pengguna); bedanya hanya pemeriksaan & cara kirimnya. *Hemat kuota* dengan Gemini Batch kini mengirim cerita dalam beberapa gelombang (sekitar 4): gelombang berikutnya dibuat sesudah hasil gelombang sebelumnya diambil, jadi tiap bagian membawa terjemahan bagian sebelumnya dan kata ganti tokoh seperti alur biasa (dulu semuanya dikirim sekaligus tanpa konteks terjemahan). Gelombang yang tidak menghasilkan apa-apa tidak dikirim ulang; sisanya dikerjakan biasa. Dengan Batch, menu/item ikut AI; tanpa Batch, menu/item pendek lewat Google/DeepL.
- **2026.12.26-d**: **logika mode terjemahan dirapikan agar hasilnya kembali seperti sebelum ada mode.** (1) Istilah Latin yang diawali huruf besar (`Escape = =`, `Attack = Serangan`) hanya dipaksakan bila di kalimat juga ditulis berhuruf besar; kata biasa di tengah kalimat (`wanted to escape`) tidak lagi dipaksa tetap Inggris atau diganti istilah, dan tidak lagi memicu terjemah ulang berulang (boros token). Berlaku untuk petunjuk ke AI, pemeriksaan hasil, cek kualitas, dan Google/DeepL. (2) *Seimbang*: semua teks diterjemahkan AI dengan konteks; Google/DeepL hanya mengisi baris yang tetap gagal. Kalimat dialog kembar tidak lagi dibuat draf mesin di mode mana pun. *Hemat kuota*: hanya menu/nama pendek yang lewat Google/DeepL. *Cepat* dan *Teliti* tidak berubah. (3) Baris yang diterjemahkan ulang oleh cek kualitas ikut dipakai salinannya (kalimat & pembicara sama), jadi satu kalimat tidak lagi punya dua terjemahan berbeda. (4) Kotak nama di awal teks (`【Ria】` lalu pindah baris) yang hilang dari terjemahan dipulihkan otomatis.
- **2026.12.26-c**: game Jepang yang sebagian teksnya sudah berbahasa Inggris (mis. pesan sistem RPG Maker `%1 takes %2 damage!`, `Obtained %1!`, nama perintah `Attack`) tidak lagi dibiarkan Inggris. Teks Latin pendek yang bahasanya tak jelas tidak lagi dianggap **bahasa lain** bila Penyaringan bahasa mati, jadi salinan AI apa adanya dicoba ulang, dan pesan berformat `%1` dihitung kalimat walau hanya satu kata. Di mode Seimbang/Hemat, baris yang tetap disalin AI diisi Google/DeepL, dan baris berhuruf Latin di game Jepang/Korea/Mandarin dikirim ke mesin sebagai bahasa Inggris (sebelumnya sebagai Jepang, sehingga kembali tanpa diterjemahkan). Tanda 'bahasa lain' lama yang keliru dilepas saat Terjemahkan, dan barisnya diterjemahkan lagi. Istilah yang dikunci `X = =` tetap dibiarkan.
- **2026.12.26-b**: **pesan pertempuran RPG Maker MV/MZ** kini diterjemahkan sesuai cara game memakainya. Pesan skill/item/status yang ditempel langsung setelah nama (mis. `の攻撃！`, `Defeated!`) dikirim ke AI dengan petunjuk agar ditulis sebagai lanjutan kalimat (`menyerang!`, `dikalahkan!`), tidak lagi diisi Google/DeepL tanpa konteks di mode Seimbang/Hemat, ditandai **Pesan pertempuran** di Cek mutu bila masih berbentuk perintah (`Serang!`), dan saat Inject diberi spasi pemisah (`Ria menyerang!`, bukan `RiaSerang!`). Pesan berformat `%1`/`%2` diberi penjelasan isinya. Menu NgertiGame di dalam game dibuat lebih ringkas: tombol lebih kecil, dan di layar mendatar isinya dua kolom.
- **2026.12.26-a**: bar tombol gamepad di game hasil porting (Atur / Sembunyikan) tidak lagi pindah sendiri ke tempat yang diketuk. Bar kini hanya bisa digeser lewat pegangan ⠿; ketukan biasa dan mouse tiruan yang dibuat HP sesudah sentuhan diabaikan, dan seretan selalu berhenti saat jari atau tombol mouse dilepas. Buat ulang APK game-nya agar perbaikan ini ikut.
- **2026.12.25-h** (aplikasi 1.4.4): **Rilis aplikasi 1.4.4**: dua perbaikan di bawah ini (file bahasa CSV dan gambar besar). Panduan *Apa yang baru* diganti untuk rilis ini dan muncul sekali setelah memperbarui ke 1.4.4 resmi.
- **2026.12.25-g**: game RPG Maker MZ/MV dengan **file bahasa CSV** (plugin Chimaki_Lang): dialog di event hanya kunci seperti `\\T[w1_con_1083]`, kalimat aslinya di `csv/*.csv` (kolom per bahasa). Ambil teks kini mengambil kolom bahasa sumber dari file csv yang dipakai plugin (Bahasa sumber di Pengaturan, atau bahasa bawaan plugin), baris event yang hanya kunci dilewati, dan Inject menulis terjemahan ke semua kolom bahasa sehingga game tampil berbahasa Indonesia apa pun bahasa yang dipilih. Di Uji main dan APK porting, plugin yang memindai isi folder game lewat fs (mis. daftar suara `audio/voice`) kini mendapat isi foldernya dari daftar file `oct_daftar.json`; file tetap tidak dibaca lewat fs. `path.relative` tiruan kini menghasilkan jalur relatif yang benar.
- **2026.12.25-f**: game RPG Maker MV/MZ dengan gambar yang lebih besar dari batas tekstur GPU HP (misalnya peta satu gambar/parallax ribuan piksel) tidak lagi gelap di Uji main dan APK hasil porting: gambar seperti itu diperkecil saat dimuat, letaknya di peta tetap sama, hanya ketajamannya turun. Tiap gambar yang diperkecil, dan konteks WebGL yang hilang, dicatat di laporan masalah.
- **2026.12.25-e** (aplikasi 1.4.3): **Rilis aplikasi 1.4.3**: perbaikan menu dalam game di bawah ini. Panduan *Apa yang baru* diganti untuk rilis ini dan muncul sekali setelah memperbarui ke 1.4.3 resmi.
- **2026.12.25-d**: menu NgertiGame di dalam game hasil porting tidak lagi melewati tinggi layar (misalnya HP dalam posisi landscape). Tinggi kartunya dibatasi setinggi layar, isinya bisa digulir, dan baris judul dengan tombol **Tutup** selalu terlihat. Panel *Atur kontroler* juga menjaga tombol Tutup tetap di atas saat digulir. Buat ulang APK game-nya agar perbaikan ini ikut.
- **2026.12.25-c** (aplikasi 1.4.2b): **Rilis aplikasi 1.4.2b**: perubahan sejak 1.4.2 di bawah ini, plus README dan panduan pemula (juga PDF) yang diperbarui untuk 1.4.2. Fondasi baru di `core/` (pipeline teks dan arsip polos, pengemas proyek sendiri, runner tool CLI) ikut di APK tetapi belum dipakai layar aplikasi. Panduan *Apa yang baru* diganti untuk rilis ini dan muncul sekali setelah memperbarui ke 1.4.2b resmi.
- **2026.12.25-b** (aplikasi 1.4.2b): **Porting langsung dari file game asli.** Game terkemas (`package.nw`, `app.nw`, `app.asar`) yang belum pernah dibongkar dulu ditolak pemeriksa porting dengan suruhan Ambil teks, sehingga game yang dikunci pembuatnya (Ambil teks gagal) tidak bisa diporting. Kini engine dibaca dari daftar isi kemasan tanpa membongkarnya (`intip_kemasan`), dan kemasan dibongkar ke folder kerja saat Buat APK. **Game NW.js satu .exe** (zip isi game ditempel di belakang program) dikenali sebagai kemasan `zipexe`: bisa diporting dan diterjemahkan; bungkus ulang saat Inject menjaga bagian program (`bungkus_kemasan`). `.exe` Enigma Virtual Box tidak dibuka; pemeriksa porting menjelaskan alasannya. Data dan gambar MV/MZ terenkripsi dibawa apa adanya; arsip RGSS tidak disentuh saat porting.
- **2026.12.25-a** (aplikasi 1.4.2b): **Sisa nama tokoh di depan terjemahan dibersihkan.** AI kadang menulis `Enomoto | 「…」` (nama dari format baris yang dikirim) walau kotak nama sudah berisi Enomoto. Pembersih `buang_pipa` dulu hanya mengenali nama pembicara persis seperti di naskah (`榎本`); kini juga ejaan Latin dan terjemahannya dari istilah wajib serta nama di profil tokoh (`nama_tokoh`), saat Terjemahkan, simpan per batch, Poles dan Inject. Terjemahan lama ikut bersih pada Inject berikutnya. Blok TOKOH di perintah AI meminta nama tokoh dan `|` tidak disalin ke terjemahan.
- **2026.12.24-q** (aplikasi 1.4.2): **Rilis aplikasi 1.4.2**: semua perubahan sejak 1.4.1 di bawah ini. Panduan *Apa yang baru* diganti untuk rilis ini dan muncul sekali setelah memperbarui ke 1.4.2 resmi.
- **2026.12.24-p** (aplikasi 1.4.2): **Catatan masalah dari dalam APK.** APK game HTML5 kini mencatat galat JavaScript, file yang tidak ada (404), file yang gagal dimuat, dan keadaan video (ukuran, posisi, elemen yang menutupinya); menu NgertiGame di dalam game punya tombol *Kirim catatan masalah* yang membagikan catatan itu lewat Bagikan. Video TyranoScript dijawab tanpa `Accept-Ranges`, persis seperti Uji main.
- **2026.12.24-o** (aplikasi 1.4.2): **Video latar TyranoScript tampil di APK.** Layar judul yang memakai `[bgmovie]` (mis. video pemandangan) hitam di APK padahal normal di Uji main: gaya perbaikan tileset RPG Maker memberi `<body>` latar hitam yang menutupi video (z-index negatif), sehingga gambar latar lama (mis. latar menu Replay) tampak tertinggal. Gaya itu kini hanya untuk MV/MZ, latar hitam mode penuh hanya di `<html>`, dan pembungkus menjawab video Tyrano utuh (200) seperti Uji main. **Buka galeri untuk game TyranoBuilder**: id replay/CG dari `tb_replay`/`tb_cg` (`sf.replay_id`/`sf.cg_id`, makro di `system/builder.ks`) ikut dibuka.
- **2026.12.24-n** (aplikasi 1.4.2): **Laporan untuk gambar/latar hitam.** Uji main mencatat file yang diminta game tetapi tidak ada (`_uji_main/tidak_ada.txt`, diulang tiap sesi). *Kirim log* kini juga memuat, untuk game yang terakhir dikerjakan: daftar file isi game (nama dan ukuran), daftar file yang tidak ada dari Uji main terakhir, dan skrip pembuka game HTML5 (`index.html`, `Config.tjs`, `first.ks`/`title.ks`, `plugins.js`, `System.json`). API key tetap tidak ikut. Untuk TyranoScript semua skenario (`data/scenario`) dan pengaturan (`data/system`) ikut, maks. 3 MB. **Pembungkus APK HTML5**: permintaan sebagian (Range) untuk aset yang terkompresi kini dijawab utuh (dulu ukurannya ditebak dari `available()` dan bisa salah); `.m4v`/`.mov` disimpan tanpa kompresi dan dikenali sebagai video.
- **2026.12.24-m** (aplikasi 1.4.2): **File berhuruf Jepang di `package.nw` tidak lagi hilang.** Zip buatan Windows Jepang menyimpan nama file dalam Shift-JIS tanpa tanda UTF-8; dulu terbongkar sebagai huruf acak, sehingga latar judul, CG dan file lain yang dipakai game tidak ditemukan (layar hitam di bagian itu). Nama kini dibaca benar (`nama_zip_benar`), dan hasil bongkaran lama dibetulkan di tempat sekali tanpa membongkar ulang (`perbaiki_nama_paket`; file yang sudah di-inject tetap). **Nama file beda huruf besar/kecil.** Game PC dibuat di Windows yang tidak membedakan `Title.png` dan `title.png`; APK HTML5 kini membawa `assets/oct_nama.json` dan pembungkus mencari nama aslinya bila file yang diminta tidak ada.
- **2026.12.24-l** (aplikasi 1.4.2): **APK TyranoScript tidak lagi berlayar hitam.** `require` dan `process` tiruan (dibuat di 1.3.6g agar plugin PC RPG Maker MV/MZ tidak menghentikan game) ternyata ikut dipasang di game TyranoScript, baik di APK dari game PC maupun di Uji main. Dengan itu Tyrano mengira berjalan di NW.js/Electron (jalur file dan simpanan lewat `fs`) dan berhenti di layar hitam. Kini keduanya hanya untuk MV/MZ. **Simpanan TyranoScript di HP.** Game Tyrano versi PC sering memakai `configSave=file` (menyimpan lewat `fs` NW.js/Electron); di WebView itu memunculkan "セーブデータが壊れている…" lalu "この環境はセーブ機能を利用できません" dan permainan tidak bisa disimpan. `oct_android.js` untuk Tyrano kini mengalihkan simpanan "file" ke localStorage (`JS_TYRANO_SIMPAN`), di APK maupun Uji main. Engine lain sudah menyimpan dengan cara HP: MV/MZ lewat localStorage/IndexedDB, Godot/LÖVE/Ren'Py/EasyRPG di penyimpanan aplikasi.
- **2026.12.24-k** (aplikasi 1.4.2): **APK dari game terkemas tidak lagi membengkak.** Di 2026.12.24-j, Buat APK dari game TyranoScript / MV/MZ terkemas memperlakukan hasil bongkaran seperti salinan Kecilkan ukuran: teks, skrip dan `index.html` dibuang, lalu seluruh folder game PC (termasuk kemasan `app.nw` / `package.nw` utuh) ikut dimasukkan. APK jadi jauh lebih besar dan gamenya tidak jalan. Kini isi APK diambil dari hasil bongkaran saja; kemasan (`package.nw`, `app.nw`, `app.asar`, `resources/app.asar`) tidak pernah ikut ke APK. **Ikon game dari .exe.** Bila game tidak punya `icon.png` (atau ikon di `package.json`, `.pck` Godot, `gui/window_icon.png` Ren'Py), ikon APK kini diambil dari program `.exe` game PC (ikon terbesar; `ikon_exe`), untuk semua jalur Buat APK: HTML5 (MV/MZ/Tyrano), Godot, LÖVE, Ren'Py dan EasyRPG. Huruf awal judul hanya dipakai bila tidak ada ikon sama sekali.
- **2026.12.24-j** (aplikasi 1.4.2): **Game terkemas dikenali setelah dibongkar.** Game TyranoScript / RPG Maker MV/MZ yang terbungkus `package.nw` / `app.nw` / `app.asar` dulu tetap tampil "? (KEMASAN)" walau ekstrak, terjemah dan inject jalan (lewat hasil bongkaran di `_kerja/<game>/paket`), sehingga Buat APK, Porting dan Uji main tidak ditawarkan. `deteksi_game` kini memakai hasil bongkaran yang lengkap (`paket_terbongkar`); Buat APK dari game PC mengambil isi dari hasil bongkaran itu (sudah berisi terjemahan setelah Inject; Kecilkan ukuran dilewati), dan pemeriksa porting menjelaskan bila kemasan belum dibongkar.
- **2026.12.24-i** (aplikasi 1.4.2): **Istilah wajib dijaga di Poles.** Poles kini hanya mengirim istilah yang benar-benar muncul di baris yang dipoles (dulu 40 istilah pertama), menandai istilah TETAP, dan menolak perbaikan yang membuang terjemahan istilah wajib atau menggantinya dengan sinonim (`istilah_hilang` di `saring_poles`). **Google/DeepL diperiksa seperti AI.** Istilah sudah dikunci sebagai token sebelum dikirim; kini hasil mesin yang tidak memuat istilah wajib (token dibuang/diubah mesin, atau istilah tidak terkunci karena terpotong kode game) ditolak dan baris diserahkan ke AI (`istilah_mesin_hilang`). **Key DeepL / Google Cloud bisa dihapus.** Kartu Mesin punya tombol *Hapus key*; kolom kosong + Simpan kini ditolak, tidak lagi diam-diam menghapus key.
- **2026.12.24-h** (aplikasi 1.4.2): **Alur otomatis: istilah → ringkasan → istilah dikunci → terjemah.** *Jalankan semua / Terjemahkan otomatis* kini punya tahap "Istilah & ringkasan cerita" (`siapkan_istilah_ringkasan`): nama/item/skill dicatat dulu (teks asli), ringkasan cerita & tokoh dibuat dengan daftar itu sebagai bahan (`analisis_awal(..., istilah_bahan)`), lalu istilah yang masih kosong diterjemahkan dengan ringkasan sebagai konteks (`terjemahkan_istilah_kosong`) dan dikunci. Bila ringkasan sudah ada dan semua istilah terisi, tahap ini dilewati dan langsung menerjemahkan; yang sudah ada tidak diubah. Alur manual tetap. **Istilah "tetap seperti aslinya" ditegakkan.** Pemeriksaan selaras (`cek_selaras_batch`) dulu melewatkan istilah yang terjemahannya sama dengan asli, jadi AI bebas menerjemahkannya; kini diperiksa (dan diberi tanda TETAP di perintah AI), dan baris yang seluruhnya berupa istilah tetap tidak dikirim ke AI maupun Google/DeepL (`istilah_tetap_utuh`). **Usulan istilah lebih bersih.** Pesan/kalimat (berkode `%1`, berakhiran `!`/`.`/`?`) dan teks berbahasa lain tidak lagi diusulkan; salinan persis dari AI tidak lagi dianggap "tetap seperti aslinya" (AI menulis `=` bila memang dibiarkan), sehingga kata biasa seperti Attack/Defense tidak ikut terkunci. **Bahasa asal dipilih = hanya bahasa itu yang diterjemahkan.** Di aplikasi, memilih bahasa asal kini menyalakan penyaringan bahasa (`saring_bahasa`), termasuk untuk pengisian Google/DeepL (`bukan_bahasa_sumber`); sisa kalimat Jepang di game Inggris dibiarkan apa adanya. **Log proses ringkas.** Layar proses menyembunyikan rincian (persen tiap 10%, baris dilewati, model dicoba di key lain, catatan [Info]); judul tahap, ringkasan, peringatan dan galat tetap tampil, dengan tombol *Lihat log lengkap*. Laporan tetap memuat log lengkap. Panduan dan README diperbarui.
- **2026.12.24-g** (aplikasi 1.4.2): **Gamepad layar untuk game Artemis**: Inject menambahkan tombol panah, OK, batal dan lewati ke arsip patch `.pfs` (lewat `system/init.lua`), meniru tombol keyboard dengan fungsi resmi mesin `e:overrideKey`; tombol disembunyikan dengan ketuk pojok kiri atas.
- **2026.12.24-f** (aplikasi 1.4.2): **Ringkasan cerita & tokoh tidak gagal karena gaya balasan.** Pengurai balasan (`_urai_balasan_analisis`) dulu hanya menerima baris `TOKOH:` yang berdiri sendiri, jadi balasan model cadangan (setelah Gemini Flash habis kuota) yang memakai markdown (`**TOKOH:**`, `## Ringkasan`), judul berbahasa Inggris, daftar bernomor, panah `→`, atau tanpa daftar tokoh dianggap "tak terbaca" dan ringkasan dilewati. Kini semua bentuk itu terbaca, ringkasan tanpa tokoh tetap dipakai, balasan yang tetap tak terbaca diminta ulang sampai 2 kali, dan balasan terakhir disimpan di `analisis_tak_terbaca.txt` untuk diagnosis. **Istilah wajib: Pilih beberapa.** Daftar istilah punya mode pilih: Pilih semua (yang tampil, mengikuti pencarian), lalu Samakan dengan asli (tetap seperti aslinya) atau Hapus sekaligus.
- **2026.12.24-e** (aplikasi 1.4.2): **Sisa format AI "nama | asli | terjemahan" dibersihkan dan ditandai.** AI kadang menyalin format baris yang dikirim ke dalam terjemahan (mis. `Mia | Say no more . | Tak perlu banyak bicara, [name].`). Pembersih lama (`buang_gema`) hanya mengenali salinan asli yang persis sama di depan, jadi salinan yang tag-nya hilang atau berawalan nama pembicara lolos; Poles juga menerimanya karena panjangnya masih wajar. Kini `buang_pipa` membuang bagian depan berupa nama pembicara, salinan teks asli (dibandingkan tanpa tag/[variabel]), nomor, atau kosong, dan dipakai saat terjemah, Poles, serta saat Inject/Mulai terjemah (baris lama yang sudah rusak ikut dirapikan). Perintah Poles menegaskan isi `teks` tanpa nama/asli/`|`, dan Poles menolak hasil yang masih memuat `|`. Mutu menandai "Sisa format AI" bila terjemahan berisi `|` yang tidak ada di asli, atau memuat salinan utuh teks asli.
- **2026.12.24-d** (aplikasi 1.4.2): **Sapaan -san/-chan/Mr./Ms. dijaga di Poles dan penyempurnaan.** Aturan "pertahankan sapaan" sebelumnya hanya ada di perintah terjemahan pertama, jadi Poles dan pengecek kualitas menganggap -san/-chan sebagai kaku atau salah sapaan lalu menggantinya (Kak Sakura, Tuan Smith). Kini (bila Pengaturan "pertahankan sapaan" menyala): perintah Poles dan pengecek menyebut sapaan itu disengaja; perbaikan Poles yang membuang/mengganti sapaan ditolak (`sapaan_hilang`, `hitung_sapaan`); temuan pengecek soal sapaan itu dibuang; terjemah ulang hasil cek diberi petunjuk mempertahankannya, dan bila tetap membuangnya terjemahan lama dipakai. Perintah terjemahan juga mempertahankan Mr./Mrs./Ms./Miss/Dr. di depan nama seperti aslinya.
- **2026.12.24-c** (aplikasi 1.4.2): **Poles selesai dalam satu kali jalan.** Penyebab utama: pemeriksa "AI menolak" (`_tolak`) menganggap setiap balasan banyak-baris tanpa tanda `|` sebagai penolakan, padahal Poles dan pengecek kualitas memang dibalas JSON (`{"perbaikan": []}`). Akibatnya sebagian besar permintaan Poles/cek dianggap ditolak, Gemini dihindari, permintaan diulang sampai 40 kali (menghabiskan jatah per menit) lalu gagal, dan Poles harus dijalankan berkali-kali. Kini permintaan berskema JSON hanya dianggap menolak bila balasannya bukan JSON dan berisi kalimat penolakan. Selain itu permintaan Poles yang gagal diulang otomatis di proses yang sama (sampai 3 putaran; yang diblok/kebesaran dibelah dua), kecuali semua model memang habis kuota.
- **2026.12.24-b** (aplikasi 1.4.2): **OpenRouter ikut diatur.** Limit 429 OpenRouter dibedakan: model gratis yang dibatasi penyedia hulunya ("rate-limited upstream") mengistirahatkan model itu di semua key (±25 dtk) dan model lain tetap jalan; batas akun 20 permintaan/menit mengistirahatkan semua model key itu (±15 dtk). Keduanya tidak lagi memperlambat jeda yang dipelajari untuk seterusnya (`dingin_or`). Jeda per akun OpenRouter (±3 dtk) dan penggabungan berkas kecil Poles tetap berlaku.
- **2026.12.24-a** (aplikasi 1.4.2): **Jeda AI lebih pintar untuk Poles dan perbaikan kalimat.** (1) Jatah **token** per menit kini dijaga per key+model, bukan hanya jumlah permintaan: permintaan besar (Poles, cek & perbaikan kualitas) menunggu sampai jatah token menit itu cukup, alih-alih langsung kena 429. Batas awal dari angka tingkat gratis yang umum (`tpm_dasar`: Gemma 15 rb, Gemini Flash 250 rb, Groq 6–30 rb per model), lalu diganti angka dari server (header `x-ratelimit-limit-tokens` atau pesan 429 "Limit N"/`quotaValue`) dan diingat di `laju_ai.json`. Ukuran tiap permintaan ditaksir dari teksnya (`taksir_token_kirim`) dan dikoreksi dengan balasan sebenarnya. (2) Limit karena token tidak lagi memperlambat jeda antar permintaan untuk seterusnya. (3) Gemini tidak lagi dipercepat di bawah batas resminya (dulu jeda turun sampai 70% lalu kena limit lagi berulang); Groq paling cepat 85%. (4) Poles menggabungkan berkas/grup kecil sampai ±60 baris per permintaan, jadi game dengan banyak berkas pendek mengirim jauh lebih sedikit permintaan.
- **2026.12.23-h** (aplikasi 1.4.2): **Ren'Py: kalimat yang terlewat ikut terambil.** Game yang dikompilasi Ren'Py 7.6/8.1 ke atas menyimpan baris dialog tanpa suara atau perintah lain sebagai `TranslateSay`, bukan `Say`, sehingga baris itu tidak pernah masuk editor dan tetap berbahasa asli di game. Kini `TranslateSay` bahasa asli ikut diekstrak (terjemahan bawaan game dalam bahasa lain tetap dilewati), blok `code_block` pernyataan buatan ikut dijelajahi, dan di `.rpy` pembicara dengan atribut negatif (`e -senyum "..."`) dikenali. Jalankan Ekstrak lagi untuk mengambil baris yang dulu terlewat; terjemahan lama tetap. **Kartu proses terhenti: Tutup benar-benar menutup.** Fungsi `terhenti`, `terhenti_akhir` dan `terhenti_lupakan` belum terdaftar di jembatan aplikasi, jadi Tutup tidak menghapus catatan dan kartu muncul lagi; kini terdaftar, dan tes memastikan setiap panggilan halaman terdaftar.
- **2026.12.23-g** (aplikasi 1.4.2): **KiriKiri/Kirikiroid2: gambar pengganti masuk ke patch.** KiriKiri membaca berkas dari arsip patch dan `data.xp3` lebih dulu daripada berkas lepas di folder game, jadi gambar pengganti yang hanya ditaruh lepas (dan gambar yang diubah langsung di folder game) bisa tidak pernah tampil di Kirikiroid2. Kini patch buatan NgertiGame (`patch.xp3` atau nomor berikutnya di ujung rantai) berisi skrip terjemahan DAN gambar pengganti yang terpasang, ditulis ulang setiap *Masukkan ke game* dan *Masukkan gambar saja* (`kiri_tulis_patch`, `kiri_gambar_terpasang`; daftar isi di `kiri_patch_isi.json`). Gambar di folder `data/` juga dimasukkan dengan nama tanpa awalan `data/`. Kunci XOR arsip game tetap dipakai untuk patch.
- **2026.12.23-f** (aplikasi 1.4.2): **Gambar yang baru diterjemahkan ikut terpasang saat Inject ulang; latar mengikuti ukuran huruf.** (1) Editan di editor gambar baru menjadi file pengganti setelah *Buat* ditekan; *Masukkan ke game* dan *Masukkan gambar saja* dulu hanya memasang file yang sudah dibuat, jadi gambar yang diterjemahkan setelah Inject pertama tidak pernah berubah di game. Kini Inject membuat dulu gambar yang sudah diedit tetapi belum dibuat (`gbr_perlu_dibuat`). (2) File pengganti yang pernah ditaruh/diubah sendiri dulu tidak pernah ditimpa lagi, sehingga editan berikutnya di editor tidak masuk; kini editan di editor yang LEBIH BARU dari file itu dipakai, dan file lama disimpan di `cadangan_manual`. Gambar yang filenya berubah sejak dibuat juga dibuat ulang. (3) Huruf yang diperbesar kini menutup latarnya: kotak yang dihapus/diwarnai ikut melebar sesuai ukuran huruf. (4) Pilihan **Baris** per tulisan: Otomatis, Satu baris, atau Pindah baris. (5) Arah tulisan tidak lagi berubah sendiri (mendatar/menurun/diputar) saat terjemahannya diubah: arah ditetapkan saat pindai atau saat pertama diedit (`arah_tetap`).
- **2026.12.23-e** (aplikasi 1.4.2): **Gambar yang tetap tidak terbaca.** (1) Pindai ulang gambar yang "tanpa tulisan" dulu selalu dikirim ke model yang sama (model teratas), yang memberi jawaban sama. Kini model yang sudah mencoba gambar itu dicatat (`dicoba`) dan pindai berikutnya memakai model Gemini kuat lain lebih dulu, dengan tambahan perintah memeriksa lebih teliti (tulisan kecil, tipis, miring, bergaya, tulisan tangan, menurun). (2) PNG transparan: dulu bagian transparan menjadi hitam saat dikirim, sehingga tulisan gelap tidak terlihat; kini diberi latar yang kontras dengan warna tulisannya (`_gbr_siapkan_kirim`). (3) Gambar sangat tinggi/lebar (rasio > 2,2 dan sisi > 1536 px, mis. lembar komik atau banner) dipotong dengan tumpang tindih dan dipindai per potongan, lalu kotaknya dipetakan kembali, agar tulisan tidak mengecil terlalu jauh (`_gbr_potongan`, `gbr_pindai_gambar`). Daftar *tanpa tulisan atau gagal* menyebut semua model yang sudah mencoba.
- **2026.12.23-d** (aplikasi 1.4.2): **Pindai ulang tidak lagi mengurangi gambar bertulisan.** Makin sering dipindai, makin sedikit gambar yang terdeteksi bertulisan. Penyebabnya: pindai gambar memakai urutan model yang sama dengan Terjemahkan; setelah kuota harian Gemini Flash (sekitar 20 permintaan per project) habis, pindai berikutnya memakai model lite/Gemma yang sering melewatkan tulisan, dan hasil "tanpa tulisan" itu **menimpa** hasil sebelumnya yang bertulisan. Kini: pindai gambar memakai model Gemini yang kuat (Flash/Pro) lebih dulu, model ringan hanya bila yang kuat habis kuota; "tanpa tulisan" dari model ringan ditandai belum pasti (`lemah`) dan dipindai lagi otomatis saat Pindai berikutnya; pindai ulang tidak pernah mengganti hasil bertulisan dengan hasil kosong; model yang memindai dicatat per gambar (`model`). Di *Cek & edit* ada daftar **gambar tanpa tulisan atau gagal** beserta model dan alasannya, dengan tombol Pindai ulang per gambar atau semuanya; keluaran proses pindai juga menyebut model tiap gambar.
- **2026.12.23-c** (aplikasi 1.4.2): **Pindai tulisan di gambar tidak lagi melewatkan separuh gambar.** Di folder yang semua gambarnya bertulisan, hanya sekitar separuh yang terbaca. Penyebabnya: balasan AI yang kosong, terpotong (model Gemini 3 memakai jatah token keluaran untuk "berpikir", batasnya dulu 4096) atau bukan JSON dicatat sebagai *tanpa tulisan*; Gemma dan model lite juga lebih sering melewatkan tulisan. Kini: batas keluaran 8192 token dan mode berpikir Gemini 3 dibuat minimal; balasan yang tidak terbaca dicoba ulang (model lain) dan tidak pernah dianggap tanpa tulisan; objek yang sudah lengkap dari balasan terpotong tetap diambil (`urai_blok_gambar`); gambar yang menurut Gemma/lite tanpa tulisan diperiksa sekali lagi dengan model Gemini yang lebih kuat; satu gambar yang gagal dibaca ditandai *gagal* dan pindai lanjut ke gambar berikutnya (dulu seluruh pindai berhenti), hanya berhenti bila kuota habis. Hasil *tanpa tulisan* dari versi sebelumnya dipindai lagi otomatis saat Pindai/Lanjutkan berikutnya (`GBR_VERSI_HASIL`), tanpa menyentuh gambar yang sudah diedit. Ringkasan akhir menyebut jumlah bertulisan, tanpa tulisan, gagal, dan belum dipindai.
- **2026.12.23-b** (aplikasi 1.4.2): **Warna, latar, dan ukuran tulisan di editor gambar; pindai ulang satu folder.** Di *Cek & edit*, setiap tulisan kini punya pilihan **Warna huruf** (7 warna cepat, kode warna `#rrggbb`, atau kembali ke warna yang dibaca AI), **Latar** (Otomatis = warna sekitar seperti sebelumnya, atau kotak rata berwarna pilihan), dan **Ukuran huruf** (A− / A+ 50–200% dari ukuran otomatis; huruf yang diperbesar boleh melewati kotak tulisan asli dan terpotong di tepi gambar). Tombol **Pindai ulang folder** (di Cek & edit untuk folder yang tampil, dan di Pilih folder bila folder terpilih sudah dipindai) memindai lagi semua gambar folder itu setelah konfirmasi; hasil edit folder itu diganti, folder lain tidak berubah. Tombol **Gabung dengan N** menyatukan satu tulisan dengan tulisan berikutnya (pindai kadang memecah satu kalimat jadi beberapa baris): kotaknya disatukan dan teks/terjemahannya disambung; **Pisahkan lagi** mengembalikan tulisan asalnya. Kolom baru per tulisan: `latar`, `skala`, `warna_ai`, `asal`.
- **2026.12.23-a** (aplikasi 1.4.2): **Editor gambar per folder.** Saat gambar dikerjakan satu folder demi satu folder, *Cek & edit* dulu menampilkan semua gambar dari semua folder yang pernah dipindai (folder lama di depan), dan folder yang sudah selesai tetap tercentang saat memilih folder berikutnya, jadi folder baru seolah tidak dipindai. Kini *Cek & edit* hanya menampilkan folder yang terakhir dipilih atau dipindai, mulai dari gambar pertamanya, dengan pilihan **Folder** di atas untuk membuka folder lain atau *Semua folder*; suntingan folder lain tetap tersimpan. Di *Pilih sendiri*, folder yang semua gambarnya sudah dipindai tidak ikut tercentang lagi; di mode Otomatis muncul petunjuk bila semua folder yang disarankan sudah dipindai. Selain itu, setelah *Masukkan ke game* berkas gambar di folder game sudah berisi terjemahan; editor dulu membacanya sebagai gambar "asli" (pratinjau, pindai ulang, dan Buat memakai gambar yang sudah diterjemahkan). Kini gambar asli dibaca dari cadangan `_asli` (`gbr_daftar(folder=...)`, `gbr_folder_dari`, `_gbr_data_asli`).
- **2026.12.22-v** (aplikasi 1.4.2): **Tombol Lanjutkan dan Ulangi untuk proses yang terhenti.** Proses yang dihentikan, gagal, kehabisan kuota, belum tuntas, atau terputus karena aplikasi ditutup kini meninggalkan kartu di halaman game, di layar proses saat itu juga, dan di tab Aktivitas (bagian *Terhenti di tengah*). Terjemahkan (termasuk cek kualitas), Terjemahkan otomatis, Poles, Kecilkan ukuran, Pindai tulisan di gambar dan isi dengan Google/DeepL mendapat tombol **Lanjutkan** dengan progresnya (mis. "1.240 dari 5.300 baris sudah diterjemahkan"); bagian yang sudah selesai tidak diulang, menu "Lanjutkan / Mulai ulang" Poles langsung memilih Lanjutkan, Pindai gambar tidak mengulang semua gambar, dan jawaban pertanyaan sebelumnya (mis. tingkat kecilkan ukuran) dipakai lagi. Konfirmasi berbahaya (menimpa file, "Ketik YA"), membuat APK, dan isian rahasia tetap ditanyakan. Ambil teks, Masukkan, Masukkan gambar, Buat APK, Porting, Pulihkan, Cek AI dan sejenisnya mendapat tombol **Ulangi** dengan keterangan bahwa prosesnya dimulai dari awal. Kartu bisa ditutup, hilang sendiri saat prosesnya tuntas, dan kedaluwarsa setelah 14 hari. Catatan disimpan di `proses_terhenti.json` (folder kerja); notifikasi "Dihentikan" kini menyebut tombol Lanjutkan atau Ulangi.
- **2026.12.22-u** (aplikasi 1.4.2): **Poles memakai model terbaik dulu.** Dulu Poles memakai urutan yang sama dengan Terjemahkan (penyedia utama dulu, lalu daftar kesukaan per penyedia). Kini sebelum mulai, model diurutkan khusus untuk Poles: model yang punya skor bab uji game ini (masih berlaku 3 hari, lolos minimal 40) didahulukan dari skor tertinggi, karena bab uji mengukur seberapa banyak kesalahan tanaman yang tertangkap; model lain menyusul menurut tabel mutu lintas penyedia; model dengan skor bab uji rendah paling belakang. Model berikutnya baru dipakai bila model di depannya habis kuota, macet, atau terlalu lama menunggu. Empat model teratas ditampilkan saat Poles dimulai, dan urutan kolam untuk Terjemahkan tidak berubah.
- **2026.12.22-t** (aplikasi 1.4.2): **Cek kualitas yang terhenti tidak kehilangan temuannya.** Bab yang sudah dicek dicatat selesai seketika, tetapi temuan (baris yang ditandai salah) dulu baru diterapkan di akhir; bila proses terhenti sebelum itu (Hentikan, aplikasi ditutup), temuannya hilang dan bab itu tidak pernah dicek lagi. Kini temuan disimpan bersama progres cek (`cek_kualitas.json`, beserta sidik terjemahan saat ditandai) dan diterapkan pada *Terjemahkan* berikutnya tanpa mengecek ulang; temuan untuk baris yang terjemahannya sudah berubah dibuang.
- **2026.12.22-s** (aplikasi 1.4.2): **Poles terjemahan melanjutkan dari titik berhenti.** Dulu progres Poles hanya dicatat di akhir proses dan per potongan, jadi Poles yang terhenti (aplikasi ditutup atau dimatikan sistem) mulai lagi dari awal, dan batas potongan bergeser begitu ada baris baru yang diterjemahkan. Kini progres dicatat per baris (`poles.json`: sidik teks saat terakhir dipoles) dan hasil serta progres disimpan bertahap selama proses (sekitar tiap 15 detik dan saat Hentikan). Saat Poles dijalankan lagi, aplikasi menampilkan berapa baris yang sudah dipoles dan menawarkan *Lanjutkan* (bawaan) atau *Mulai ulang dari awal*; bar progres menulis "lanjut dari X/Y baris". Baris yang terjemahannya berubah dipoles lagi otomatis. Bila baris yang sudah dipoles dipoles lagi, teks sebelum poles pertama tetap disimpan, jadi *Batalkan* di editor kembali ke teks semula. Catatan versi lama diubah otomatis.
- **2026.12.22-r** (aplikasi 1.4.2): **KiriKiri: game yang sudah punya patch** (mis. terjemahan Inggris dari penggemar, `patch.xp3`). Saat *Ambil teks*, aplikasi bertanya sumber teksnya: dari patch yang sudah ada, atau dari skrip asli di `data.xp3` (patch itu diabaikan); pilihan disimpan per game (`kiri_sumber.json`) dan tidak ditanyakan lagi saat *Terjemahkan otomatis*. Hasil Inject kini ditulis ke nomor patch kosong berikutnya (`patch2.xp3`, `patch3.xp3`, ...), yang dibaca game sesudah patch miliknya; patch milik game tidak pernah diubah, dan Pulihkan hanya menghapus patch buatan NgertiGame. Dulu, bila game sudah punya `patch.xp3`, patch terjemahan tidak dibuat sama sekali (hanya file `.ks` lepas). **Perbaikan**: skrip di patch yang namanya sama dengan skrip di `data.xp3` dulu tidak pernah terbaca, karena salinan dari `data.xp3` yang lebih dulu dibongkar menutupinya; kini tiap arsip dibongkar ke foldernya sendiri di `_kerja/<game>/xp3/`. Nomor patch mengikuti cara KAG3 (`system/Initialize.tjs`) memuatnya: `patch.xp3`, lalu `patch2.xp3`, `patch3.xp3`, ... berurutan sampai nomor pertama yang hilang (yang belakangan menang), jadi patch kita ditaruh di nomor kosong pertama itu; bila skrip awal game tidak tampak memuat patch bernomor, Inject memberi peringatan. **Enkoding skrip KiriKiri**: KiriKiri dan Kirikiroid2 membaca teks tanpa BOM sebagai Shift-JIS, sedangkan skrip ASCII-saja (mis. patch Inggris) dulu ditulis ulang sebagai UTF-8 tanpa BOM, sehingga huruf seperti … atau é tampil rusak; kini ditulis Shift-JIS bila semua hurufnya ada di Shift-JIS, dan UTF-16 ber-BOM bila tidak (dulu huruf di luar Shift-JIS menjadi `?`).
- **2026.12.22-q** (aplikasi 1.4.1): **Rilis aplikasi 1.4.1**: semua isi 1.4.0 ditambah menu game untuk Ren'Py, Godot dan LÖVE. Panduan *Apa yang baru* untuk rilis ini (khusus kali ini) menggabungkan isi 1.4.0 dan 1.4.1, dan muncul sekali setelah memperbarui ke 1.4.1 resmi.
- **2026.12.21-a** (aplikasi 1.4.1): **Panel ATUR di dalam game** untuk APK Godot 3/4 dan LÖVE (Porting): bar `:: ATUR SEMBUNYI` yang bisa digeser, seret tombol, ukuran, tembus pandang, tombol buatan dengan aksi game/tombol keyboard, klik mouse kiri/kanan/tengah dan gulir; tersimpan di HP. Label panah dan menu digambar sebagai bentuk (huruf bawaan mesin tidak punya ▲▼◀▶≡). **Buat APK hasil terjemahan Godot dari APK** ikut diberi tombol layar + panel ATUR. **Ren'Py**: menu NgertiGame (tombol ≡) dengan **Buka galeri** (gambar CG, replay adegan, syarat `Gallery`) di APK Porting dan APK hasil terjemahan dari APK.
- **2026.12.22-p** (aplikasi 1.4.0): **Rilis aplikasi 1.4.0.** **Peringatan untuk engine yang teksnya bercampur kode** (Unity, Godot, GameMaker, Unreal, dan VN biner seperti Artemis, BGI, Siglus, CatSystem2, YU-RIS, QLIE, Majiro, NeXAS, dll., yaitu engine yang dijaga sintaksnya saat Inject): sebelum *Ambil teks*, *Terjemahkan* atau *Terjemahkan otomatis*, aplikasi memberi tahu bahwa penyaringan kalimatnya belum sempurna dan hasilnya perlu diperiksa di editor serta dicoba main sebelum dibagikan; bisa dilanjutkan atau dibatalkan, dan muncul sekali per game. Panduan *Apa yang baru* diperbarui untuk rilis ini (muncul sekali setelah memperbarui ke 1.4.0 resmi).
- **2026.12.22-o** (aplikasi 1.4.0): **Ikon notifikasi memakai logo NgertiGame.** Ikon kecil di bar status dan laci notifikasi (saat proses berjalan, selesai, atau kuota AI pulih) kini berbentuk logo aplikasi tanpa latar, dengan garis ditebalkan supaya tetap jelas di ukuran kecil; dulu simbol terjemahan. Android mewarnainya sendiri (putih di bar gelap, abu di bar terang). Ikon dibuat dari `android/ikon/logo_asli.png` dengan `android/ikon/buat_ikon_notif.py`. **Notifikasi selesai kini sesuai hasilnya.** Dulu layanan latar membaca ringkasan proses dalam bentuk teks Python, sehingga "tidak ada galat" (None) terbaca sebagai pesan galat "None": proses yang berhasil tampil sebagai *Ada masalah*. Kini isi notifikasi dihitung di `app_api.pesan_akhir()` (lewat JSON asli) dan membedakan *Selesai*, *Selesai dengan catatan* (masih ada teks belum diterjemahkan, atau cek kualitas tertunda), *Kuota AI habis*, *Selesai tanpa hasil*, *Dihentikan*, dan *Ada masalah* (galat teknis diringkas menjadi satu kalimat). Catatan lanjut-kuota lama dari proses lain tidak lagi membuat proses yang berhasil tampak "kuota habis". Juga: jeda sesaat saat proses baru dimulai tidak lagi bisa terbaca sebagai "proses berhenti tanpa kabar", dan `sys.exit(0)` di dalam proses dianggap selesai biasa. Jumlah *Diterjemahkan* di ringkasan kini dihitung dari baris yang benar-benar terisi, jadi kuota yang habis di tengah tidak lagi bisa membuat proses yang sudah menerjemahkan sebagian tampil sebagai *Selesai tanpa hasil*.
- **2026.12.22-n** (aplikasi 1.4.0): **Perbaikan antrean tugas.** Hentikan yang tiba terlambat (saat proses sedang menutup) dulu bisa membatalkan langkah terakhir penutup, sehingga aplikasi mengira proses masih berjalan: tugas berikutnya di antrean tidak pernah mulai dan setiap tugas baru ikut masuk antrean. Penutup proses kini tahan terhadap Hentikan terlambat, dan ada jaring pengaman: bila thread proses sudah berhenti tetapi status masih "berjalan" (atau perpindahan antrean tidak selesai dalam 20 detik), status dibetulkan dan antrean dilanjutkan otomatis. Tugas antrean yang gagal dimulai dilewati dengan catatan (antrean tetap lanjut); tombol ✕ di antrean menghapus tugas yang diketuk walau antrean sudah maju; Hentikan tepat saat pindah ke tugas berikutnya kini membatalkan antrean.
- **2026.12.22-m** (aplikasi 1.4.0): **Hentikan lebih cepat.** Permintaan AI kini dijalankan di thread pembantu, jadi Hentikan tidak lagi menunggu jawaban server (dulu bisa sampai 2 menit per permintaan); permintaan itu dibiarkan selesai sendiri dan hasilnya dibuang. Cek kualitas dan Poles tidak lagi menunggu semua pekerjanya selesai: pekerja yang sedang menunggu ikut berhenti, dan bagian yang sudah dicek/dipoles tetap tersimpan.
- **2026.12.22-l** (aplikasi 1.4.0): **Perbaikan: cek kualitas bisa tertahan sangat lama.** Permintaan ke satu model saja (pengecek, bab uji) yang terus dibatasi dulu dicoba sampai 40 kali dengan jeda limit di antaranya (bisa lebih dari 1 jam untuk satu permintaan, sementara pesan "sedang dibatasi" tidak berubah). Kini menyerah setelah 3 kegagalan beruntun sehingga pengecek lain langsung mengambil alih, dan setiap permintaan dibatasi paling lama 15 menit. Pesan "sedang dibatasi" di notifikasi dan kartu progres hilang sendiri setelah 90 detik; notifikasi juga memakai satuan dan keterangan bar (mis. "baris dicek · Pengecek: ...").
- **2026.12.22-k** (aplikasi 1.4.0): **Perbaikan bug.** (1) Mode Hemat kuota dengan key Gemini yang menolak Batch API (biasanya key gratis, HTTP 400 FAILED_PRECONDITION): cek kualitas dulu *dilewati seluruhnya*; kini dilanjutkan dengan cara biasa. (2) Penolakan Batch kini diingat per set key selama 7 hari, jadi Batch tidak dicoba (dan ditunggu) tiap Terjemahkan; kartu Mode terjemahan memberi tahu bahwa Batch dilewati. Key baru = dicoba lagi. (3) Model pengecek yang disisihkan selama Terjemahkan tetap tersisih sesudahnya, sehingga Poles dan bantuan AI di editor tidak bisa memakainya; kini penyisihan dilepas setelah Terjemahkan selesai. (4) Pesan lama yang menyuruh mematikan "Mode hemat" (pengaturan yang sudah tidak ada) diganti petunjuk mode.
- **2026.12.22-j** (aplikasi 1.4.0): **Status akun DeepL tampil di kartu Mesin.** Dulu hasil pemeriksaan key DeepL hanya muncul sekilas saat key disimpan (dan menahan layar sampai DeepL menjawab). Kini pemeriksaan berjalan di latar saat key disimpan, saat kartu Mesin dibuka (bila hasil terakhir lebih dari 30 menit atau belum ada), dan lewat tombol *Periksa*; hasilnya tetap tampil di baris DeepL: jenis akun (Free/Pro), karakter terpakai dan sisa dari batas akun, atau galat yang jelas (403 key ditolak, 456 kuota habis, gangguan jaringan). Label tidak lagi menyebut "500.000 karakter/bulan" karena batas akun DeepL berbeda-beda (bisa bulanan atau seumur akun). Bila DeepL menjawab 456 saat menerjemahkan, DeepL dijeda 24 jam dengan pesan jelas, bukan dicoba ulang bertingkat.
- **2026.12.22-i** (aplikasi 1.4.0): **Cek kualitas lebih tangguh dan terlihat.** Bila pengecek kena limit atau kuota hariannya habis, bab berikutnya langsung dicek pengecek lain yang lolos bab uji; bila semuanya habis, dua model yang belum pernah diuji dicoba dengan bab uji singkat. Baris yang belum sempat dicek ditandai *belum dicek* (filter baru di editor), dan cek yang tertunda dijadwalkan lanjut otomatis setelah kuota pulih. Cek kualitas dan tahap *Memilih pengecek* kini punya bar progres (baris dicek, potongan, pengecek aktif, jumlah baris ditandai sejauh ini), dan hasilnya ditutup kotak ringkasan *Cek kualitas* (dicek, pengecek, pengecek yang diganti, ditandai per tingkat, diulang, ditahan, belum dicek). Pesan kuota harian habis tidak lagi muncul sekali per key: sekali saat key pertama habis, sekali lagi saat model itu habis di semua key.
- **2026.12.22-h** (aplikasi 1.4.0): **Proses Terjemahkan lebih lancar dan jujur.** Ringkasan akhir kini mencatat *Jenis gagal* per penyedia (dibatasi per menit, server sibuk, kuota harian habis, key ditolak, gangguan jaringan, menolak menerjemahkan, ...). Bila tidak ada satu baris pun yang berhasil, judulnya *Selesai tanpa hasil* beserta penyebab utamanya dan saran (Cek AI, tambah key penyedia lain, coba lagi nanti), bukan *Selesai*. Bila semua penyedia sedang macet, satu permintaan paling lama menunggu 3 menit (dulu 20 menit). Model pengecek tidak disisihkan dari terjemahan bila model yang tersisa kurang dari 2.
- **2026.12.22-g** (aplikasi 1.4.0): **Perbaikan: Terjemahkan bisa berjalan lama tanpa hasil.** Bila penyedia utama (mis. Gemini) terus dibatasi atau sibuk, aplikasi dulu terus menunggu model penyedia utama yang selalu "hampir siap" (aturan agar gaya terjemahan tetap sama) dan tidak pernah memakai Groq/OpenRouter/penyedia lain, sampai batas tunggu 20 menit per permintaan habis. Kini penyedia yang gagal 4 kali beruntun tanpa satu pun berhasil (dalam 5 menit terakhir) tidak ditunggu lagi; penyedia lain langsung dipakai, dan penyedia utama dipakai lagi begitu ada yang berhasil. Poles terjemahan kini memberi tahu bila sebagian permintaan tidak mendapat balasan karena kuota/limit, bukan hanya "0 baris dipoles".
- **2026.12.22-f** (aplikasi 1.4.0): **Mode terjemahan**: satu pilihan di Pengaturan menggantikan setelan yang bisa saling bentrok. *Cepat* = hanya AI, gerbang Longgar, tanpa uji awal & cek kualitas; *Seimbang* (bawaan) = uji ~100 baris awal + cek kualitas, Google/DeepL membantu kalimat pendek kembar dan baris yang gagal; *Teliti* = gerbang Ketat, tanpa Google/DeepL; *Hemat kuota* = menu & kalimat kembar lewat Google/DeepL, blok awal diterjemahkan biasa untuk memilih pengecek, sisanya Gemini Batch (bila ada key Gemini). Gerbang validasi, Kapan dipakai, Gemini Batch, cek kualitas dan pemilihan pengecek awal ikut mode; di bagian *Lanjutan* gerbang dan cek kualitas masih bisa diubah (nama mode jadi "… (diubah)"). Pengaturan lama dipindah otomatis ke mode terdekat. **Kalimat pendek kembar**: sebelum AI, kalimat pendek yang muncul lebih dari sekali diterjemahkan Google/DeepL sekali lalu disalin; menu/item langsung dipakai, dialog jadi *draf mesin* yang diperiksa pengecek proses 2 per salinan menurut pembicara & konteks (salinan yang tidak cocok diterjemahkan ulang sendiri, yang lain tidak berubah). **Gemini Batch** kini didahului blok dialog awal cara biasa, jadi pengecek tetap dipilih di awal. **Apa yang baru**: panduan singkat yang muncul sekali setelah memperbarui ke rilis resmi (tidak di versi uji, tidak untuk pengguna baru), bisa dibuka lagi di Pengaturan.
- **2026.12.22-e** (aplikasi 1.4.0): **Mesin Google Translate / DeepL dioptimalkan**: istilah wajib dan nama tokoh dikirim ke mesin sebagai token lalu dipulihkan dengan ejaan wajibnya (nama tidak dieja ulang); bahasa asal game selalu dikirim (teks pendek berhuruf kanji tidak lagi dikira Mandarin); kalimat yang dibungkus beberapa baris disatukan sebelum dikirim lalu dibungkus lagi ke jumlah baris yang sama, dan kalimat yang terbelah di beberapa entri berurutan dikirim sebagai satu kalimat lalu dibagi lagi (hanya bila tanpa kode game); Google gratis mengirim sampai 8 baris pendek per permintaan (kembali satu per satu bila baris balasan tidak cocok); DeepL mengirim sampai 50 teks per permintaan, memakai kode bahasa asal versi DeepL dan petunjuk konteks untuk menu pendek; nama menu/item pendek diawali huruf kapital tanpa titik; hasil mesin yang masih berhuruf asli, sama persis dengan aslinya, atau kodenya berubah ditolak dan dibiarkan untuk AI. Key DeepL diperiksa saat disimpan (Free `:fx` atau Pro, sisa karakter bulan ini). Cek kualitas proses 2 kini berjalan sesudah mesin mengisi sisa baris, jadi hasil mesin ikut dicek.
- **2026.12.22-d** (aplikasi 1.4.0): **Hasil Cek AI lebih ringkas**: kesimpulan tampil paling atas, lalu rincian per key dengan model dikelompokkan menurut hasilnya dalam satu baris per kelompok (✓ siap dipakai, ⏳ dibatasi per menit, ⏳ server sibuk, ⛔ kuota harian habis, ✗ tidak tersedia untuk key ini, ✗ tidak diizinkan, ✗ key ditolak); key yang hasilnya persis sama (mis. beberapa key dari satu project Google) digabung jadi satu blok. Semua model tetap tercantum. Model yang servernya sibuk (5xx) dicoba ulang sekali sesudah jeda singkat; bila Gemma di Gemini API kebanyakan sibuk, Cek AI memberi catatan bahwa itu dari sisi Google dan menyebut Gemma gratis di OpenRouter/Cloudflare sebagai pilihan.
- **2026.12.22-c** (aplikasi 1.4.0): **Poles terjemahan** (menu P / tombol di tab Periksa): merapikan teks yang sudah berbahasa tujuan tanpa menerjemahkan ulang: salah ketik/ejaan, kalimat janggal atau sulit dipahami, dan istilah yang tidak konsisten. Teks asli dipakai sebagai acuan arti bila ada; perbaikan yang mengubah kode/tag, panjangnya berubah jauh, atau menulis ulang terlalu banyak ditolak. Baris yang berubah diberi tanda 🪄 dipoles di editor (tampilan *Dipoles*), lengkap dengan teks sebelumnya, dan bisa **Terima** atau **Batalkan** per baris (juga ada di 🕘 Riwayat); bagian yang sudah dipoles tidak diulang kecuali teksnya berubah. **Bahasa sumber Indonesia**: pilihan baru di Pengaturan, dan mode Otomatis kini mengenali game yang aslinya sudah berbahasa Indonesia; Terjemahkan tidak memakai kuota AI untuk game itu dan menyarankan Poles, yang memoles teks aslinya lalu menyimpannya sebagai terjemahan (masuk ke game saat Inject). **Unity Naninovel**: id pembicara PrintText (mis. Queen, King, Guard) dicatat sebagai pembicara tanpa diubah, lalu jabatan/sebutan dikunci sebagai istilah wajib (Queen = Ratu) agar sama di semua baris; kalimat yang terbelah ke beberapa baris PrintText kini dikenali bersambung dan dikirim bersama sebagai konteks (tetap satu hasil per baris). Catatan: nama di kotak nama game memakai id karakter itu sendiri bila game tidak mengisi DisplayName, jadi tidak diubah agar game tidak rusak.
- **2026.12.22-b** (aplikasi 1.4.0): **Pengecek dipilih di awal proses 1**: ±100 baris dialog di awal cerita (bukan menu, nama item, atau baris sistem; 5 baris paling awal dilewati) diterjemahkan lebih dulu, lalu bab uji (kesalahan ditanam kode) dibuat dari baris itu untuk memilih model pengecek. Pengecek berkuota kecil (mis. Gemini Flash ±20/hari) disisihkan dari sisa terjemahan proses 1 agar kuotanya tersisa untuk cek kualitas; pengecek berkuota jauh di atas kebutuhan cek (mis. Gemma 14.400/hari) tetap ikut menerjemahkan. Bila semua model terpilih jadi pengecek, tidak ada yang disisihkan agar terjemahan tetap jalan. Proses 2 memakai pengecek yang sama (`pengecek_awal.json`); skor bab uji kini disimpan per game. Setelan `pengecek_awal` (bawaan aktif).
- **2026.12.22-a** (aplikasi 1.4.0): **Jeda per model** mengikuti batas gratis per menit model baru: Gemini 3.8/3.6 Flash ±12,5 dtk (5 per menit), 3.x Flash-Lite 4,2 dtk, 2.5 Flash-Lite 6,2 dtk, Gemma 2,2 dtk; OpenRouter dan Z.ai/Cloudflare juga dijaga **per akun** (semua model satu key berbagi batas, OpenRouter `:free` 20 per menit). **Cek AI**: model dalam satu key dites bergantian (key/penyedia berbeda tetap bersamaan), yang kena batas per menit dicoba ulang sekali, dan kesimpulan memisahkan yang *siap* dari yang *sedang dibatasi*; **Uji mutu AI** kini tombol tersendiri (Pengaturan, dan menu 34 di terminal), tidak ikut jalan saat Cek AI; uji mutu mencoba model berikutnya bila model teratas sedang dibatasi. **Gamepad virtual (MV/MZ)**: preset tata letak **Xbox** (bawaan: A, B, X, Y, LB/RB, LT/RT, Start, Back), **PlayStation** (✕ ○ □ △, L1/R1, L2/R2, Options, Share), **Switch** (A kanan = konfirmasi, B bawah = batal, X/Y bertukar, L/R, ZL/ZR, +/−) dan **Retro** (A, B, Start, Select); dipilih di panel Atur dalam game atau saat membuat APK (Tata letak tombol), tiap tombol tetap bisa diganti tombol keyboard, klik mouse atau scroll; Xbox ⇄ PlayStation hanya mengganti simbol, tombol PC yang sudah diatur tetap. **Pulihkan**: setelah *Kembalikan SEMUA ke asli* (dan batalkan/pilih titik pulih) berkas game dicek ulang terhadap cadangan asli dan hasilnya ditampilkan jelas (✓ terverifikasi / ✗ berkas yang masih berbeda); status *Masukkan ke game* kini dihitung dari isi berkas game, jadi kembali ke *Belum* setelah dipulihkan. **Inject gambar saja**: tombol *Masukkan gambar saja ke game* di ruang Gambar (dan opsi 6 di menu Inject) memasang gambar hasil tanpa mengulang teks yang sudah dimasukkan; gambar yang dikeluarkan dari daftar dikembalikan ke asli. **Tampilan**: nama game panjang di judul lembar bawah tidak lagi mendorong tombol Tutup keluar layar.
- **2026.12.21-m** (aplikasi 1.4.0): **Daftar model AI diperbarui (Des 2026, hanya model gratis)**. Gemini: 3.8 Flash, 3.6 Flash, 3.5 Flash-Lite, 3.1 Flash-Lite, 3 Flash Preview, 2.5 (bila akun lama), Gemma 4; `gemini-4-hydrogen` (tidak gratis) dan `gemini-3.1-flash-lite-preview` (sudah dimatikan) dibuang. Groq: gpt-oss-120b, Qwen 3.8 27B, Llama 3.3 70B, gpt-oss-20b, MiniMax M2.7, Muse Spark Open, Llama 3.1 8B; Qwen3 32B, Llama 4 Maverick/Scout dan Kimi K2 (sudah dihapus Groq) dibuang. OpenRouter: Qwen 3.8 27B, Gemma 4 31B, Nemotron 3 Ultra/Super, Gemma 4 26B, Inkling (semua `:free`); DeepSeek, Qwen3 235B, gpt-oss, Llama 3.3, Gemma 3 dan Mistral Small `:free` (tidak gratis lagi) dibuang. Contoh Cloudflare: GLM 5.3, gpt-oss-120b, Qwen 3.8 27B, GLM 4.7 Flash, Gemma 4 26B, SEA-LION (ID dibetulkan ke `@cf/aisingapore/...`). Z.ai tetap GLM 4.7 Flash & 4.5 Flash (yang gratis). Pengaturan lama dibersihkan otomatis saat dibuka: daftar bawaan lama diganti yang baru, model mati dibuang dari daftar ubahanmu. Perkiraan batas harian gratis: Gemini Flash 20, Flash-Lite 500, Gemma 14.400, OpenRouter `:free` 50 (1000 bila pernah beli kredit >= $10); kuota Gemini dihitung per project Google, jadi key dari project yang sama berbagi jatah. **Tampilan**: baris key dan daftar penyedia tidak lagi meluber ke kanan (chip *kuota harian habis* dan nama model terlipat rapi, alamat API dipendekkan dengan …, tombol hapus tetap di kolomnya sendiri).
- **2026.12.21-k** (aplikasi 1.4.0): **KiriKiri/KAG (.ks)**: tag perintah yang tanda kutipnya ganjil (mis. `[eval exp="global.obj[0].Destruction()""]`) kini dikenali utuh, jadi tidak lagi terambil sebagai kalimat; sisa potongan perintah TJS (`obj.Fungsi()`, `exp=...`) juga dibuang. Entri lama yang isinya hanya perintah tidak pernah ditulis saat Inject. Satu pesan dikelompokkan sampai `[p]`/`[pg]`/`[np]`/`[cm]`/`[er]`; tanpa itu dipotong di akhir kalimat (bukan di tengah kalimat). Pembicara dikenali juga dari `【nama】`, `［nama］`, makro bernama tokoh `[アリス]`, dan `[cn]`/`[speaker]`/`[talk]`. **Semua visual novel**: nama pembicara dieja Latin sekali lalu dikunci sebagai istilah wajib (`istilah.txt`, baris otomatis bisa diedit), dan istilah pembicara ikut dikirim walau namanya tidak tertulis di kalimat, agar ejaan nama sama di semua batch. **Terjemahkan gambar**: tulisan di kotak tinggi-sempit (tombol menu vertikal seperti 50x200) kini otomatis ditulis menurun satu kolom (kata dipisah celah), atau diputar 90° bila terlalu panjang, bukan mendatar kecil berantakan; hasil pindai lama ikut dibetulkan selama arahnya belum kamu pilih sendiri. Gambar kecil diperbesar sebelum dikirim ke AI, dan AI diminta memisahkan tombol/label berbeda (tidak digabung jadi satu kalimat). Tombol **Hapus dari daftar** dan **Kelola daftar** (centang gambar yang dipakai): gambar yang dikeluarkan tidak dipindai, tidak dibuat, dan saat Inject game memakai gambar aslinya; bisa dikembalikan kapan saja. **Terjemahan cerita panjang**: tiap pekerja mengerjakan satu potongan cerita bersambung secara berurutan (konteks sebelumnya berisi terjemahan yang sudah jadi); model yang sama di semua key dipakai dulu, limit per menit ditunggu, dan setelan *Kuota habis: tunggu* membuat terjemahan berhenti lalu lanjut setelah kuota pulih alih-alih pindah model; batch 50 baris, suhu 0,15, konteks 6 baris, kalimat mirip maks 5 dari game ini saja, aturan prompt dipadatkan; tiap baris dicek selaras (panjang jauh beda, tanda tanya hilang, istilah wajib hilang -> diulang, lalu ditandai). **Cek kualitas (proses 2)**, otomatis setelah semua baris diterjemahkan: pengecek dipilih dari tabel mutu lalu diuji dengan bab uji (sekitar 20 kesalahan yang ditanam kode di 100 baris; lolos bila skornya paling jauh 10 poin di bawah yang terbaik), jumlah pengecek dihitung dari jumlah baris dan perkiraan batas harian; satu bab selalu satu pengecek; temuan wajib berupa kutipan persis yang diperiksa kode; hanya kategori berat/sedang yang diterjemahkan ulang, potongan dengan > 30% baris ditandai ditahan, pengecek dengan > 25% tanda palsu dihentikan; dengan Mode hemat AI cek dikirim sebagai pekerjaan Gemini Batch.
- **2026.12.20-c** (aplikasi 1.3.6g): **Unity (MonoBehaviour biner)**: angka kecil tepat sebelum panjang string yang bytenya kebetulan huruf (mis. 1 lalu panjang 41 = `)`) tidak lagi terbaca sebagai string satu huruf yang menelan panjang asli; kalimat sesudahnya (mis. baris Guard di The Queen, skrip Naninovel) kini diambil dan disuntik.
- **2026.12.20-b** (aplikasi 1.3.6g): `unity_isi_aset.txt` kini juga menulis parameter PrintText/AddChoice Naninovel yang tanpa huruf (byte kendali terlihat) dan, untuk PrintText yang pembicaranya terbaca tetapi kalimatnya tidak, 300 byte mentah sebelumnya (hex, maks. 30 per aset) untuk melacak bentuk penyimpanan kalimat itu. Gamepad: tombol buatan bisa meniru klik mouse & scroll wheel; bar tombol Atur/Sembunyikan bisa diseret (pegangan ⠿) atau dipindah lewat Atur › Letak bar tombol, letaknya disimpan (`ocg_topbar_pos`).
- **2026.12.20-a** (aplikasi 1.3.6g): **Porting Unity dan Unreal Engine dihapus** (shader DirectX & plugin Windows membuat hasilnya tidak andal). **Unity (MonoBehaviour biner)**: kalimat yang mulai tidak di kelipatan 4 byte (sesudah field 1 byte) atau membawa byte kendali/kutip Windows-1252 kini ikut diambil dan disuntik dengan perataan yang benar; `unity_isi_aset.txt` mencantumkan versi program dan waktu Ambil teks, posisi tak rata diberi tanda `*`. **Buat APK hasil terjemahan** untuk MV/MZ/Tyrano dari APK memasang gamepad, tombol Atur dan menu game seperti APK dari game PC. **Editor**: tombol **📌 Penanda** menandai sampai mana kamu mengedit sebuah file (satu per file, disimpan di `tanda_editor.json` atau peramban) dan melompat ke sana lain kali; Daftar file menampilkan `📌 baris N`. **Gamepad**: tombol buatan bisa meniru mouse (klik kiri/kanan/tengah di titik sentuh terakhir, scroll wheel naik/turun, kode 1001..1005). Juga di 1.3.6g: **RPG Maker MV/MZ di aplikasi** memakai `require` tiruan sehingga plugin versi PC (NW.js) tidak menghentikan game, dan halaman game dikunci seukuran layar (juga di Uji main); **Godot**: tabel `.res` bahasa lain ikut diisi dan Inject melaporkan bahasa yang dipakai game; **Ren'Py**: loader terjemahan dikompilasi jadi `.rpyc` dan tidak lagi menutup paksa game; **Inject** melaporkan baris yang belum diterjemahkan dan tidak lagi berakhir diam-diam; **Naninovel**: teks diambil menurut jenis baris skrip dan tanda skrip dijaga saat Inject; **Unity**: argumen UnityEvent dan nama scene tidak diterjemahkan, pesan pustaka dipisah dari dialog di teks kode IL2CPP, Inject bundle besar hemat memori; **AI**: batch tidak lagi gagal saat kolam key/model dikosongkan di tengah proses.
- **2026.12.16-k** (aplikasi 1.3.6f): **RPG Maker XP/VX/VX Ace tanpa Ruby**: Ekstrak, Inject, verifikasi setelah Inject, cek cakupan (menu 14), rujukan nama dan nama peta kini berjalan di Python (`rgss_python`), jadi bisa dipakai di aplikasi Android; pesan "Ruby belum terpasang" tidak muncul lagi. Hasilnya sama persis dengan skrip Ruby lama dan bagian file yang tidak disentuh ditulis ulang identik; skrip Ruby masih bisa dipilih dengan `rgss_mesin = "ruby"`. **Unity IL2CPP**: kalimat di tabel string literal `global-metadata.dat` ikut diterjemahkan (bagian *Teks di kode (IL2CPP)*), disuntik kembali dengan verifikasi. **Wolf RPG**: game yang datanya di arsip `Data.wolf` / `Data/*.wolf` (DXA v5/v6/v8) dan file data berlapis Wolf 3.x kini bisa diekstrak dan di-inject (lewat pustaka fenriir di inti Rust); teks UTF-8 Wolf 3.x ditulis kembali sebagai UTF-8. **APK Unity**: Inject MonoBehaviour biner tidak lagi gagal semua ("0 entri disuntikkan") karena pemeriksaan keliru; kini diperiksa per objek dan hanya objek yang benar-benar gagal yang dikembalikan. Bila Inject tidak menyuntikkan apa pun, proses berhenti dengan pesan **BELUM SELESAI** beserta alasannya, tidak lagi "Semua tahap selesai" tanpa APK baru. **Layar kosong** saat kembali ke aplikasi ketika terjemahan berjalan: daftar game tidak lagi memuat ulang semua teks selama proses berjalan, dan tampilan dibangun ulang bila Android menutupnya di latar.
- **2026.12.16-k** (aplikasi 1.3.6e): **Gamepad dan menu game** di APK dan Uji main RPG Maker MV/MZ: panel 🕹 Atur untuk D-Pad 4/8 arah atau analog, transparansi, ukuran, dan sampai 14 tombol buatan pemain yang meniru tombol keyboard PC; menu ringan dan menu cheat digabung jadi satu menu game berlogo NgertiGame; Uji main memakai gamepad yang sama; laporan sehabis Uji main hanya muncul bila ada hal baru; tombol menu yang disembunyikan tetap bisa dibuka (ketuk pojok kiri atas, ketuk 3 jari, atau tombol Menu di bar gamepad). Unity: objek MonoBehaviour satu kalimat tidak lagi jadi satu file bagian per objek; objek berurutan dikumpulkan ke file **Kumpulan** (±300 baris) dan proyek lama dipindah otomatis beserta tanda editor, pilihan Inject dan cakupan Uji main. Huruf Korea (Hangul), Kiril, Yunani, Arab, Ibrani dan Thai kini dihitung huruf: dulu baris seperti itu dianggap simbol, disalin apa adanya dan tidak pernah diterjemahkan ulang (tampil "sama dgn asli" walau Terjemahkan diulang); kini diterjemahkan, atau masuk Bahasa lain bila "hanya bahasa sumber" aktif. Bahasa sumber bertambah **Korea** dan **Mandarin**; teks Mandarin bentuk sederhana dikenali terpisah dari Jepang. Baris tanpa huruf (mis. `……！`) dihitung selesai. Editor: **Daftar file** punya saringan *Semua / Belum dicentang / Belum 100% / Sudah dicentang* (diingat per game), tombol **⤓ Yang belum dicentang** untuk lompat ke bagian berikutnya yang belum dicentang, dan saat kembali dari sebuah bagian daftar langsung menunjuk bagian itu. Saringan kode Unity bertambah aturan **tipe**: nama tipe/assembly .NET dari data MonoBehaviour (`UnityEngine.Object, UnityEngine`, `System.String, mscorlib`) dan teks bawaan komponen UI (`New Text`, `Enter text...`, `Option A`) masuk Dilewati; terjemahan keliru lamanya dikembalikan ke asli saat proyek dibuka. Baris yang **dua kali disalin AI apa adanya** tidak dikirim lagi di Terjemahkan berikutnya (dulu dikirim ulang tiap kali dan menghabiskan kuota sebelum dialog sungguhan sempat diterjemahkan); isi sendiri di editor bila memang kalimat. **Proteksi dua lapis sintaks** (Unity, Godot, GameMaker, Unreal, Artemis dan VN biner seperti BGI, Siglus, CatSystem2; engine yang sudah rapi per kotak pesan tidak diubah): saat Terjemahkan, baris kode/tipe dipindah ke Dilewati sebelum apa pun dikirim ke AI dan nama tipe .NET di tengah kalimat (`UnityEngine.UI.Text`) disembunyikan seperti tag; saat Inject, baris yang menurut saringan engine adalah kode tetapi terjemahannya berbeda dari asli tidak disuntik (teks asli dipakai, tercatat di laporan Inject), dan nama tipe Unity di kalimat harus tetap sama persis. Dialog biasa tidak tersentuh.

- **2026.12.16-k** (aplikasi 1.3.6d): APK dari game PC RPG Maker MV/MZ dan TyranoScript yang dibangun dari salinan **Kecilkan ukuran** (`_android/<game>/`) kini memakai teks hasil Inject terbaru. Teks, data dan plugin diambil dari folder game, media tetap versi kecil kecuali gambar yang diubah oleh Inject atau terjemahan gambar; plugin baru dari Inject ikut, plugin yang sudah dihapus tidak ikut. **Buka galeri** diperluas: menu ringan APK MV/MZ kini juga menyalakan switch dari plugin galeri yang aktif (parameter `js/plugins.js` dan `switch_id` di berkas plugin); menu ringan Tyrano juga membuka flag `sf` galeri yang ditulis skenario/plugin game; KiriKiri/Kirikiroid2 mendapat menu **Buka galeri** (G) di ruang Mainkan di HP yang menyalakan flag di `savedata/datasu.ksd` dan menambahkan flag galeri yang ditulis skrip game (`.ks`/`.tjs`, juga di dalam `.xp3`). **Baris bersambung**: di engine yang menyimpan teks per string (Unity, Godot, GameMaker, Unreal, VN biner seperti CatSystem2/Siglus/BGI dll.) satu kalimat yang dipecah game ke beberapa baris kini dikenali saat Terjemahkan: dari struktur (elemen daftar MonoBehaviour yang berurutan, baris TextAsset tanpa baris kosong di antaranya, string biner yang bersebelahan) atau dari tanda kuat (kurung 「 belum ditutup, berakhir koma 、/, , kalimat Latin berlanjut huruf kecil). Baris tetap terpisah di editor dan di game; AI diberi tahu bahwa ID-ID itu satu kalimat, satu batch tidak memotong kalimat itu, dan potongan yang sama di kalimat lain tidak dipakai ulang. Engine yang sudah digabung per kotak pesan saat Ekstrak (RPG Maker, Tyrano, KiriKiri, NScripter, Ren'Py, Wolf, Twine) tidak berubah. Tidak perlu ekstrak ulang.
- **2026.12.16-k** (aplikasi 1.3.6c): bahasa sumber pilihanmu selalu dianggap bahasa utama di semua engine. Tanda "bahasa lain" lama yang tidak cocok (misalnya dibuat saat bahasa sumber masih otomatis) dilepas saat editor dibuka dan saat Ekstrak ulang, dan barisnya diterjemahkan; satu kata Spanyol tidak lagi membuat kalimat Inggris dianggap bahasa lain; EntisGLS, Escu:de, AGE, NeXAS dan HexenHaus ikut mengambil kalimat Latin bila bahasa sumber Inggris/Spanyol; Uji main MV/MZ menebak bahasa dari teks game saat bahasa sumber otomatis.
- **2026.12.16-k** (aplikasi 1.3.6b): belajar lintas game (lihat bagian 7, *Gaya tokoh dan belajar dari koreksimu*): dialog dari kamus dipakai langsung hanya untuk pembicara yang sama dan kalimat mirip membawa label pembicaranya; suntinganmu yang berulang per tokoh menjadi catatan gaya + contoh yang sudah diperiksa (`pelajaran.json`), penggantian kata lintas game menjadi aturan umum (`pelajaran_global.json`); revisi ringkasan mendahulukan baris yang sudah diperiksa; tombol Ambil dan game satu seri membawa profil tokoh dan catatan gaya; model per baris dicatat (kolom `model`) dan kartu Ringkasan game menampilkan persentase koreksi tiap model.
- **2026.12.16-k** (aplikasi 1.3.6): saringan baris kode per engine (12 jenis aturan: nama aset/file, identifier, kode, warna, hash, angka, tag, JSON, label, awalan, node Godot) memindahkan baris kode game ke bagian Dilewati lengkap dengan alasannya, termasuk susunan potret/aset Unity; tombol "Bukan kode: terjemahkan" di editor dan pilihannya bertahan saat Ekstrak ulang; terjemahan lama baris yang baru tersaring disimpan di `tl_sebelum_kode`; mode ketat menguji satu batch dulu lalu menjalankan hingga 3 batch paralel, revisi analisis berjalan di latar, cuplikan ringkasan lebih padat (12 rb karakter dari seluruh game), dan daftar model penyedia dicek paralel lalu disimpan 30 menit.
- **2026.12.16-k** (aplikasi 1.3.5): pengaturan baru **Teks game lebih jelas** untuk Uji main (font asli/sans/piksel Pixelify Sans, ukuran teks 100 sampai 150%, garis tepi tebal) di RPG Maker MV/MZ dan TyranoScript, opsional juga untuk APK hasil; Penjelajah berkas dan Terjemahkan tulisan di gambar untuk game terkemas (package.nw / app.asar) kini membaca hasil bongkaran di `_kerja/<game>/paket` (dibongkar dulu bila belum); daftar bagian di editor teks jadi kartu rapi dan tanda "selesai diperiksa" tidak lagi membuat daftar berkedip; model penyedia lain (kompatibel OpenAI) diurutkan menurut kualitas, alamat Cloudflare Workers AI dibetulkan ke `/ai/v1` dengan model `@cf/`, GLM di Z.ai tanpa mode berpikir, dan `max_tokens` dikirim ke semua penyedia.
- **2026.12.16-k** (aplikasi 1.3.4): Uji main dan APK game RPG Maker MZ tidak lagi berhenti dengan error `main.js:138` (`reading 'filename'`), karena penyesuaian Android kini melengkapi `process.mainModule`; ruang Cek mutu tidak lagi langsung keluar saat ada peringatan tag tidak berpasangan, kode kontrol rusak, atau huruf di luar Shift-JIS (ketiganya kini tampil sebagai kelompok sendiri dengan penjelasan).
- **2026.12.16-k** (aplikasi 1.3.3): lembar Pembaruan aplikasi tidak lagi berkata "sudah versi terbaru" saat rilis baru sudah terbit tapi APK-nya belum terlampir (kini berkata APK sedang disiapkan dan mengecek lagi 15 menit kemudian); model Groq di luar daftar pengaturan disaring dan diurutkan menurut kualitas seperti OpenRouter (tanpa `groq/compound`, model khusus, model < 12B, atau konteks < 16 rb).
- **2026.12.16-k** (aplikasi 1.3.2): pilihan di Pengaturan (mis. pengaturan lanjutan dan APK dari game PC) bisa dipilih lagi karena kini dimuat saat tab Pengaturan dibuka, setelah Python siap; panduan aplikasi dan README diperbarui untuk fitur 1.3.1 (folder `_game`, asisten QA, kompres pelan dan dingin, APK dari game PC, Ren'Py 7.4 sampai 8.5, bagian "Baru di versi 1.3.1").
- **2026.12.16-k** (aplikasi 1.3.1): ganti nama menjadi **NgertiGame**; inti Rust `ngerti_core`; perbaikan garis hitam tileset, gamepad virtual, layar stretch & menu cheat untuk APK dari game PC; menu ringan opsional (buka galeri, tambah gold, tampilan & batas FPS) untuk APK MV/MZ/TyranoScript; asisten QA (lokal + audit gaya bahasa AI, tombol pulihkan kode di editor); penerjemah atlas / sprite sheet; anti-panas (kuantisasi PNG di dalam proses, ffmpeg 2 thread, video MP4 lewat MediaCodec, jeda animasi di latar, onTrimMemory); alat uji save (LZString, Ruby Marshal, debug Ren'Py, flag galeri KiriKiri .ksd); WebP untuk engine web, cache gambar tampilan, area kerja internal; indeks SQLite + ruang "Semua kalimat"; peringatan perubahan switch/variabel di Uji main; jalur AI per penyedia (Gemini/OpenRouter/Groq) + gerbang validasi batch + evaluasi per penyedia; plugin engine tambahan (EasyRPG → APK RPG Maker 2000/2003, JoiPlay, Kirikiroid2) yang diunduh hanya bila dipakai; aplikasi lebih ringan (konsol bertahap, tanpa blur, animasi compositor, polling & notifikasi lebih jarang); kelola proyek & cek ruang; RSCC Godot, Unity tanpa typetree, XP3 ber-XOR, KiriKiri tersamar; `simpan_json` aman thread; sensor rahasia di log; verifikasi APK. Lihat bagian 19.
- **2026.12.13-j** (aplikasi 1.2.1)
  - **Uji main pintar** (MV/MZ): teks yang tampil dicatat, laporan sesi (cakupan, teks lolos, kepanjangan, huruf hilang, galat), ketuk 📝 → editor, **pratinjau tanpa inject**, alat penguji (turbo, lewati dialog, teleport, uang & barang). Teks lolos dipasang lewat plugin `OCT_TeksLolos.js` saat Inject.
  - **Profil tokoh**, **ringkasan game** di tab Periksa, **edit dari PC lewat Wi-Fi**.
  - Optimalisasi: cache statistik editor, susunan prompt ramah cache, catatan waktu panggilan di *Kirim log*.
  - Perbaikan: tombol 🐞 Uji main bisa tertutup layar game MV.
  - Lihat bagian 15 "Uji main pintar, profil tokoh, edit dari PC".
- **2026.12.13-i** (aplikasi 1.2.0)
  - Alat bantu penerjemah di editor (terjemah per baris, tanda, catatan, cari & ganti), **debug baris kode** dengan Uji main langsung ke baris, **pindah ke versi game baru**, opsi & aturan ekstrak MV/MZ (notetag, plugin), lebar per jenis teks, **mode hemat Batch Gemini**, ekspor/impor **Excel/CSV** dan **TMX**. Lihat bagian 6 "Alat bantu penerjemah".
  - Perbaikan: fungsi kembar `_tulis_bagian` menimpa penulis aset (kini `_tulis_bagian_teks`); inject MV tidak lagi galat bila letak baris tidak ditemukan di file.
- **2026.12.13-h**
  - Langkah **Buat** di *Terjemahkan tulisan di gambar* tidak lagi menimpa atau menghapus gambar di `_kerja/NamaGame/gambar/` yang sudah diganti sendiri oleh pengguna.
  - Panduan (README, panduan di aplikasi bagian 13, bagian 1 dokumen ini): cara mengganti gambar & video secara manual, letak file, dan formatnya.
- **2026.12.13-g** (aplikasi 1.1.3)
  - **Terjemahkan tulisan di gambar** dirombak: pilih folder (otomatis/sendiri, beberapa sekaligus) → pindai AI tanpa mengubah gambar → **cek & edit** dengan pratinjau → buat dalam format asli. Pilihan arah tulisan **Mendatar / Diputar / Menurun** untuk tulisan Jepang vertikal. Tanpa batas 40 gambar per putaran, bisa dilanjutkan. Menggantikan menu gambar manual lama (yang tetap bisa lewat Penjelajah › Ganti).
  - **Tampilan aplikasi**: 3 tab (Game, Aktivitas, Pengaturan), layar game dengan 4 tab dan menu ⋮, bilah proses mini. Lihat bagian 15.
  - `jelajah_ganti` dan pembuat gambar memakai satu fungsi `kode_format_asli` (format & enkripsi asli).

- **2026.12.13-f** (aplikasi 1.1.2)
  - **Penjelajah berkas game** (menu 16 / aplikasi: ruang Penjelajah berkas): buka gambar, audio, teks berformat khusus game dan isi arsip; simpan ke format umum; ganti dengan suntingan yang dikembalikan ke format aslinya. Lihat bagian 16.
  - **Tampilan aplikasi dirombak**: tiga langkah dengan status di layar game, saran "Disarankan sekarang", kartu **Langkah berikutnya** setelah setiap proses, fitur dikelompokkan per kegunaan (bisa dilipat) dengan pencarian, fitur yang tidak relevan untuk engine/keadaan game disembunyikan. Lihat bagian 15.
  - Pembaca arsip RGSS dipisah menjadi `rgss_indeks`/`rgss_dekripsi` (dipakai juga oleh penjelajah tanpa membongkar arsip).

- **2026.12.13-e**
  - **Bahasa tujuan** bisa dipilih: Indonesia atau Inggris (Pengaturan 41 / aplikasi: Pengaturan › Gaya terjemahan). Lihat bagian 9.
  - Perbaikan: Cek mutu "salah bahasa" (dulu "masih bahasa Inggris") sebelumnya tidak pernah menandai apa pun karena memeriksa teks tanpa spasi.

- **2026.12.13-d** (aplikasi 1.1.2, bersama -e dan -f)
  - Tulisan di gambar diterjemahkan otomatis dengan Gemini Vision (lihat bagian 1, "Gambar & video pengganti").
  - APK lebih kecil: kode Java yang tidak terpakai dibuang saat dibangun (R8).
  - Game Unreal dari APK/OBB tidak lagi menyalin `.pak` yang besar ke penyimpanan HP.

- **2026.12.13-c**
  - Engine baru: RPG Maker 2000/2003, Wolf RPG Editor, Twine, Unreal Engine 4/5 (`.locres`, juga dari `.pak` dan APK/OBB lewat patch pak), GameMaker (`data.win`/`game.droid`). Lihat bagian 3.
  - Tag teks seperti `[c_red]` tidak lagi dikira nama pembicara.

- **2026.12.13-b**
  - Aplikasi: antrean beberapa game, lanjut otomatis saat kuota AI pulih (dengan notifikasi), uji main MV/MZ/Tyrano di aplikasi, Kirim log, ekspor/impor di latar. Lihat bagian 15.

- **2026.12.13-a**
  - Sapaan Jepang (-san, -chan, -senpai, …) dipertahankan; ada sakelar di aplikasi. Kata ganti dijaga konsisten per pasangan tokoh. Kamus onomatope bersama. Lihat bagian 8.
  - Uji regresi otomatis di GitHub Actions; versi Actions diperbarui (Node 24).

- **Aplikasi 1.1.1**
  - Perbaikan: Cek mutu pada game besar (puluhan ribu kalimat) tidak lagi membuat aplikasi macet atau layar kosong. Pemeriksaan berjalan di latar dengan tanda "Memeriksa…", hasil per kalimat diingat (membuka lagi setelah membetulkan jauh lebih cepat), daftar dibatasi 80 kalimat per kelompok, dan `periksa.txt` ditulis di latar. Pemeriksaan kode sebelum Inject juga di latar.
  - Bila tampilan WebView mati karena memori HP penuh, aplikasi otomatis memuat ulang tampilan tanpa menghentikan proses yang berjalan.

- **Aplikasi 1.1.0**
  - Tampilan responsif untuk tablet: isi dibatasi lebarnya dan di tengah, tab Alat dan ubin berkolom, dan di tablet mendatar navigasi pindah ke menu samping kiri. Rilis pertama yang bisa dipasang lewat **Pengaturan › Pembaruan aplikasi** dari versi 1.0.9.

- **2026.12.12-i** (aplikasi 1.0.9)
  - Aplikasi: **pembaruan dari dalam aplikasi** (cek rilis GitHub, spanduk versi baru, unduh & pasang), **Bersihkan ruang**, **Hemat baterai**, APK terpisah per ABI (`-arm64` / `-arm32`), tanpa ffprobe, buka aplikasi dan daftar game lebih cepat. Lihat bagian 15.
  - `requests` dimuat saat pertama dipakai; durasi/bitrate media bisa dibaca tanpa ffprobe; pengaturan `hemat_daya`.
  - **Video pengganti** di `_kerja/<game>/gambar/` otomatis disamakan format, kodek, dan resolusinya dengan video asli (satu file mengganti semua versi bernama sama, mis. `.webm` dan `.mp4`). Lihat bagian 1.

- **2026.12.12-h**
  - Kecilkan ukuran aman dihentikan di tengah: berhenti dalam beberapa detik, hasil tersimpan di cache dan bisa dilanjutkan; penyalinan/penimpaan atomik (tidak ada file rusak); file yang sudah ditimpa versi kecil tidak dikompres dua kali. APK dari game PC yang dihentikan tidak meninggalkan APK setengah jadi.
  - Kecilkan ukuran: saat menyalin ke `_android/`, file khusus PC (runtime NW.js, program Python Ren'Py untuk Windows/Linux/Mac, file sampah sistem) bisa tidak diikutkan, untuk game yang hanya dimainkan di Android. Lihat bagian 14.
  - Kunci tanda tangan aplikasi tidak lagi disimpan di repo; build mengambilnya dari GitHub Secrets. Mulai aplikasi 1.0.8b, hapus dulu aplikasi versi lama sekali sebelum memasang.

- **2026.12.12-g**
  - **APK dari game PC** (menu W): RPG Maker MV/MZ dan TyranoScript dijadikan aplikasi Android sendiri dengan templat pembungkus WebView (`android/pembungkus`), lihat bagian 13. Nama paket & label diganti di manifest biner, ikon game dipasang, file runtime NW.js dibuang, hasil ditandatangani.
  - Aplikasi: ruang **Buat APK** kini juga muncul untuk game PC RPG Maker MV/MZ dan TyranoScript. Rilis GitHub ikut melampirkan `pembungkus.apk` untuk Termux/PC.
  - Editor (aplikasi): daftar file memberi tanda **✏️ Diedit** (jam simpan terakhir) dan **✓ Selesai diperiksa** (ketuk bulatan di kiri, atau tombol *Tandai selesai* saat file terbuka), plus ringkasan jumlahnya. Tanda disimpan di `_kerja/<game>/tanda_editor.json`. Saringan di atas daftar (*Semua / Belum dicentang / Belum 100% / Sudah dicentang*) menampilkan hanya bagian yang dipilih, dan tombol mengambang **⤓ Yang belum dicentang** menggulir ke bagian berikutnya yang belum dicentang (berputar ke atas di akhir daftar).
  - **Kamus global bisa disunting** (aplikasi: Alat › Kamus global): cari, ubah, tambah, buang terjemahan, atau hapus teks; nyalakan/matikan kamus global. Terjemahan yang dibuang dicatat di `tolak` pada `kamus_global.json` sehingga tidak dimasukkan lagi oleh Inject game mana pun; suntinganmu tercatat sebagai sumber `(manual)` (dikonfirmasi).
  - Perbaikan RPG Maker MV/MZ: kotak nama `\n<Nama>` (Yanfly/VisuStella) tidak lagi dianggap kode, jadi `\n<おばあちゃん>` → `\n<Obaachan>` tidak ditandai "kode berbeda" dan tidak dilewati saat Inject. Deteksi bahasa kini ikut menilai isi kotak nama, sehingga baris Jepang seperti `\n<おばあちゃん>......?` di game Inggris dikenali sebagai bahasa lain (dibiarkan bila *Hanya terjemahkan bahasa sumber* aktif).
  - Menu Pengaturan dirapikan: label pendek + keterangan terpisah, dikelompokkan ulang (API & penyedia, Penerjemahan, Kamus & istilah, Baris & kotak teks, Ekstrak teks, Lainnya). Di aplikasi tampil seperti pengaturan HP: nilai di kanan, sakelar untuk ya/tidak, tanpa nomor.

- **2026.12.12-f** (aplikasi v1.0.7b)
  - API key dibersihkan dari karakter tak terlihat yang ikut tersalin (mis. U+200E penanda arah, spasi lebar nol). Sebelumnya key seperti itu membuat semua permintaan gagal dengan `UnicodeEncodeError: 'latin-1'`. Key yang sudah tersimpan ikut dibersihkan otomatis.
  - OpenRouter: model yang tidak cocok untuk terjemahan tidak dipakai lagi: alias (`~…`), model khusus pemanggil alat atau penalaran, router otomatis, dan model kecil di bawah 12B parameter.

- **2026.12.12-e** (aplikasi v1.0.7)
  - **OpenRouter** sebagai penyedia AI bawaan (lihat bagian 9): kolam key `R1…`, daftar model gratis dinamis, batas harian `:free` dikenali, header `HTTP-Referer`/`X-Title`. Bisa dijadikan penyedia utama. Dipakai untuk semua engine, termasuk RPG Maker.
  - Cek mutu: kalimat HexenHaus yang melebihi ruang byte aslinya ditandai "panjang". Editor menampilkan penghitung byte Shift-JIS dan peringatan bila akan terpotong.
  - Aplikasi: tampilan baru yang lebih halus: huruf Plus Jakarta Sans, transisi layar, lembar bawah yang bisa diseret untuk menutup, penanda tab bergeser, efek riak + getar halus, kerangka loading, progres beranimasi, header menyusut saat digulir, layar pembuka Android 12+, kembali prediktif, dan mengikuti setelan "kurangi animasi".
  - Aplikasi: saringan game (status & engine), tarik untuk memuat ulang, panduan singkat saat pertama dibuka, tampilan kosong yang ramah, kartu galat dengan saran + **Salin detail** + **Coba lagi**, dan ringkasan setelah Inject dengan tombol **Buka di editor** / **Cek mutu**.

- **2026.12.12-d**
  - Engine baru (tahap 3): **Majiro, Softpal/Unison, AGE (Eushully), Escu:de, Itufuru, EntisGLS/Cotopha, NeXAS, HexenHaus**.
  - QLIE: naskah Unicode tanpa BOM, perintah `％`, baris suara `id,nama,pesan` (nama + pesan diambil), `[n]` jadi baris baru.
  - Editor: pola kode untuk kedelapan engine baru.
  - Kode: `mj_*`, `sp_*`, `age_*`, `esc_*`, `itu_*`, `csx_*`, `nx_*`, `hx_*`.
- **2026.12.12-c**
  - Engine baru (tahap 2): **CatSystem2, Yu-Ris, FVP/Favorite, Circus (Adv32), Silky's/AI6WIN, QLIE**. Alur sama: ekstrak → terjemah → inject dari salinan asli.
  - CatSystem2: Blowfish + Mersenne Twister ditulis sendiri; password dibaca dari resource exe.
  - QLIE: dekripsi v1/v2/v3.0/v3.1, dekompresi 1PC, rantai `key.fkey` → `pack_keyfile`, field hash indeks ikut dihitung ulang bila polanya dikenali.
  - Editor: pola kode untuk keenam engine baru.
  - Kode: `cs2_*`/`Blowfish`, `yu_*`/`ypf_*`/`ystb_*`, `fvp_*`/`hcb_*`, `circus_*`/`mes_*`, `silky_*`, `ql_*`.
- **2026.12.12-b**
  - Engine baru (tahap 1, visual novel populer): **NScripter/ONScripter, Artemis, BGI/Ethornell, WillPlus/AdvHD, SiglusEngine**, dan **KiriKiri Z `.scn`** (PSB) di dalam engine KiriKiri. Ekstrak → terjemah → inject seperti engine lain; inject selalu dibangun ulang dari salinan asli.
  - Siglus: kunci exe dipulihkan otomatis dari Scene.pck (teks-diketahui pada kepala scene + penelusuran batasan aliran LZSS), disimpan di `_kerja/<game>/siglus_kunci.txt`.
  - Editor: pola kode untuk kelima engine baru (pilihan "Kode game").
  - Kode: `VN_ENGINE` (registri), `ns_*`, `art_*`/`pfs_*`, `bgi_*`/`dsc_buka`, `will_*`/`ws2_*`, `sig_*`/`lzss_sig_*`, `psb_baca`/`psb_tulis`/`scn_*`.
- **2026.12.12-a**
  - Perbaikan: kompres media (menu 15) kadang berhenti dengan galat `dictionary changed size during iteration` pada game dengan banyak file. Indeks cache disimpan saat pekerja paralel lain masih menambah isinya; sekarang yang disimpan adalah salinannya, diambil di bawah kunci.
  - Aplikasi: notifikasi latar belakang ikut menampilkan persen saat kompres. Data pemakaian harian disalin di bawah kunci saat Pengaturan AI dibuka.
- **2026.12.11-i** (aplikasi 1.0.6)
  - Aplikasi: proses berjalan di **latar belakang** dengan notifikasi persen kemajuan dan tombol Hentikan.
  - Aplikasi: status kuota per key, cek kode sebelum Inject, edit langsung di Cek mutu, ekspor/impor pekerjaan, patch terjemahan, terjemah ulang dengan model terbaik, istilah antar game satu seri.
  - Editor: pratinjau kotak dialog dan riwayat per kalimat.
  - Tombol **(?)** penjelasan singkat di samping fitur baru.
  - Pengaturan **Tampilan**: mode terang/gelap, warna aksen, ukuran huruf.
  - Kode: `catat_riwayat()`, `ubah_terjemahan()`, `hitung_kode_beda()`, `ulang_terbaik()`, `ekspor_pekerjaan()`/`impor_pekerjaan()`, `buat_patch()`/`pasang_patch()`, `istilah_game_lain()`/`istilah_ambil()`, `baca_pakai_harian()`. `pemakaian_harian.json` mencatat pemakaian per key per hari.
- **2026.12.11-h** (aplikasi 1.0.5)
  - Aplikasi: ruang **Istilah wajib** (lihat, tambah, ubah, hapus istilah; usulan otomatis/AI; lihat & ubah ringkasan cerita) dan ruang **Cek mutu** (masalah per kelompok; ketuk kalimat untuk membuka editor tepat di baris itu; terjemahkan ulang per kelompok).
  - Aplikasi: saat menu/pertanyaan muncul lagi, hasil langkah sebelumnya tetap terlihat di kotak **Hasil terakhir**.
  - Prompt AI: aturan gaya bahasa Indonesia (makna bukan kata per kata, kata ganti konsisten per tokoh, nada tidak diperhalus, istilah menu lazim). Analisis cerita mencatat sebutan antar tokoh.
  - **Panduan pemula bergambar** di aplikasi (Pengaturan → Panduan untuk pemula) dan versi PDF: `docs/Panduan_Pemula_NgertiGame.pdf`.
  - Kode: `istilah_opsi()` (satu aksi menu 10), `istilah_daftar()`/`istilah_tulis()`, `mutu_kelompok()`, `ulang_bermasalah()`.
- **2026.12.11-g**
  - Pengatur AI: penyedia utama selalu didahulukan, request bersamaan per model, laju dipelajari (`laju_ai.json`), header batas Groq dibaca.
  - Perbaikan hemat kuota: tidak lagi dipecah per baris (uji: 73 request menjadi 7), konteks dipersingkat untuk request kecil.
  - Sebab gagal cek dan laporan Pemakaian AI ditampilkan.
  - Hentikan/Ctrl+C langsung menghentikan pekerja AI; mode otomatis tidak lanjut ke Inject setelah dihentikan.
  - File selalu ditutup setelah dibaca (tidak ada lagi ResourceWarning).
  - Kemasan (`app.asar` / `package.nw`) yang pembongkarannya terputus dibongkar ulang otomatis; game yang terbungkus subfolder di dalam kemasan ikut dikenali. Cadangan file asli ditulis utuh atau tidak sama sekali.
  - Aplikasi: semua game di dalam satu folder kumpulan tampil, dan daftar dipindai ulang saat tab Game/Beranda dibuka.
- **2026.12.11-f**
  - Engine baru: **Godot** (3 dan 4) dan **Unity** (lewat UnityPy).
  - Terjemahan langsung dari **APK/APKS/XAPK** dengan halaman cek, bongkar, dan Kemas APK (zipalign + tanda tangan, OBB, APK pecahan).
  - **Kompres untuk Android** tanpa menghapus file.
  - **Batas lebar teks menu/nama** RPG Maker: kepanjangan = kembali ke asli.
  - **Nilai menular**: di editor lewat daftar kalimat kembar saat menilai; di file lain lewat menu 2.
  - Editor: indikator lebar UI, filter UI, aturan kode Godot/Unity.
  - **Aplikasi Android NgertiGame** (bagian 15). `penerjemah.py` sekarang bisa dipakai sebagai modul: `PENERJEMAH_ROOT`, `PENANDA`, `jalankan_pilihan()`. Editor punya mode aplikasi: daftar file, simpan langsung ke HP, dan istilah.txt.
  - Tampilan ramah pemula: editor dengan layar sambutan, tombol berlabel, bilah kemajuan, filter berkelompok, dan tombol **❓ Bantuan** (arti warna dan istilah). Menu terminal memakai bahasa sehari-hari dengan keterangan singkat, plus menu **E** dan **?**.
- **2026.12.11-e**
  - Kamus global diisi saat Inject (bukan saat menerjemahkan), mencatat kontribusi per game, dan ditarik kembali saat dibatalkan.
  - Pencocokan bertingkat (setara/mirip) dengan penyesuaian tanda baca akhir.
  - Beberapa arti per kalimat, dipilih AI sesuai konteks.
  - Penilaian Benar/Netral/Khusus/Setara.
  - Editor: chip sumber, panel arti tersimpan, terapkan ke kalimat kembar, filter baru, dan "Semua tampil: Benar".
- **2026.12.11-d**
  - Hasil ekstrak dipecah per bagian (`teks/`) dan diberi grup per event/label.
  - Inject per bagian, riwayat titik pulih, dan verifikasi setelah inject.
  - Mode database `aman` dengan pemindaian rujukan script/plugin/notetag, cek nama kembar, dan aturan nama satu baris.
  - Penanda "dilewati" dan pembungkusan teks bergulir.
  - Balasan AI berformat JSON.
  - Pencocokan istilah per kata utuh (istilah Jepang 1 huruf dilewati); kamus pembicara dengan cadangan untuk seruan pendek.
  - Editor baru yang menyesuaikan jenis file.
- **2026.12.11-c**: balasan terpotong, pekerja otomatis, `thinkingLevel`, pengenalan pembicara, konteks dua arah, kamus per pembicara.
- **2026.12.11-b**: perbaikan `<br>`, perbaikan deteksi "bahasa lain" (kalimat Inggris berawalan kode), ekstraksi VX Ace lebih lengkap (profil 325, file data custom), dan menu 14 cek cakupan.

## 19. Pembaruan 1.3.0: inti Rust, APK web, QA, save, penyimpanan

### Inti Rust `ngerti_core` (`inti/`)
Pustaka kecil (cdylib, C ABI, tanpa PyO3) yang dipanggil `penerjemah.py` lewat `ctypes`. Dicari berurutan: variabel `NGERTI_CORE` (aplikasi Android mengisinya dengan `nativeLibraryDir/libngerti_core.so`), `libngerti_core.so` di samping `penerjemah.py`, lalu `inti/target/release/`. Status terlihat di Pengaturan › Mesin pemroses (lencana *Aktif / Ada, dimatikan / Tidak tersedia*).

| Fungsi | Dipakai untuk |
|---|---|
| `ng_rgss_ekstrak`, `ng_rgss_dekripsi` | Bongkar `Game.rgssad/rgss2a/rgss3a` lewat mmap, path `..` ditolak |
| `ng_xor` | XP3 yang di-XOR satu byte, data tersamar |
| `ng_unity_pindai` | Pindai string `[u32 panjang][utf8][rata 4]` di MonoBehaviour tanpa typetree |
| `ng_zstd_buka`, `ng_fastlz_buka` | Godot RSCC (Zstd/FastLZ) |
| `ng_ac_*` | Pencocokan istilah Aho-Corasick (glosarium ≥ 60 istilah) |

Setiap fungsi punya padanan Python dengan hasil identik (`tests/tes_lanjut.py` membandingkan keduanya). Bangun sendiri: `cd inti && cargo build --release`, atau untuk Android `inti/bangun_android.sh arm64-v8a` (butuh NDK). CI membangun `arm64-v8a` & `armeabi-v7a` dan memasukkannya ke `jniLibs`.

### APK dari game PC (menu W): garis hitam tileset, layar, gamepad
- **OCG_TILE_FIX** disisipkan sebelum `js/main.js`: `PIXI.settings.ROUND_PIXELS = true`, mode *tajam* juga `SCALE_MODE = NEAREST` + CSS `image-rendering: pixelated`, `ShaderTilemap`/`Tilemap` dipaksa `roundPixels`. Skrip menunggu PIXI dimuat (MZ memuatnya belakangan). Penyisipan idempoten: blok lama dibersihkan dulu.
- Sebelum `</head>`: viewport terkunci & `touch-action: none` (ketuk 2 jari tidak dibajak pinch-zoom). Mode *stretch*: kanvas `100vw × 100vh` dan `Graphics.pageToCanvasX/Y` dikoreksi.
- **Gamepad** (`js/ocg_gamepad.js`, hanya MV/MZ): bawaan D-Pad dan tombol A (Z/OK), B (X/batal), LARI (Shift), plus tombol tambahan `apk_tombol_tambahan`. Di dalam game: 🎮 sembunyikan/munculkan dan **🕹 Atur**, tempat pemain memilih:
  - jenis kontroler arah: D-Pad 4 arah, D-Pad 8 arah, atau analog;
  - transparansi (20 sampai 100%), ukuran kontroler arah, dan ukuran tombol;
  - tombol sendiri (sampai 14): **+ Tambah tombol** lalu pilih tombol keyboard PC yang ditirunya (Enter, Spasi, Esc, Shift, Ctrl, Alt, Tab, panah, A sampai Z, 0 sampai 9, F1 sampai F12, dan lain-lain). Menekan tombol itu sama dengan menekan tombol PC tersebut: `Input` RPG Maker diisi lewat `Input.keyMapper` dan event `keydown`/`keyup` dikirim ke dokumen, jadi plugin yang membaca keyboard langsung juga ikut. Tiap tombol bisa diganti tombol PC-nya, diberi nama, atau dihapus;
  - getar halus saat tombol ditekan (nyala/mati);
  - ✎ Ubah posisi (seret, lalu Simpan posisi) dan ↺ Kembali ke bawaan.
  Arah dibaca dari sudut jari terhadap pusat kontroler (geser memutar tanpa terputus, histeresis, zona mati di tengah); tombol aksi punya jangkauan sentuh sedikit lebih lebar dari gambarnya.
  Semua pilihan tersimpan di `localStorage` (`ocg_pad_layout_v2`; tata letak lama `v1` tetap terbaca). Sentuhan di tombol tidak diteruskan ke `TouchInput` game. Mode *touchscreen* menyembunyikan pad di awal dan mengaktifkan lari otomatis.
- **Cheat** kini ada di menu game (lihat bagian 13), tidak lagi di gamepad. Scene Debug dibuang.
- **Uji main** memakai gamepad yang sama (MV/MZ), diatur di Pengaturan › *Gamepad saat Uji main* (`uji_pad`). Tata letak yang diatur pemain di Uji main tersimpan terpisah dari APK.
- Setelah ditandatangani, APK diperiksa (`[VERIFIKASI OK]`).

### Asisten QA (menu 18, otomatis sebelum Inject)
Tanpa token AI. Kode `\N[1]`/`\n[1]` yang berubah jadi `[1]`, `\[1]`, `N[1]` atau `\\N[1]`, dan `\V/C/I/P/G[n]` yang kehilangan backslash dipulihkan otomatis (hanya kode yang ada di teks asli). Sisanya ditulis ke `_kerja/<game>/laporan_qa.json`: `TAG_RUSAK` (kritis, tidak disuntik), `TEKS_TERPOTONG_UI`, `BELUM_DITERJEMAHKAN` (peringatan), `ISTILAH_TIDAK_KONSISTEN` (saran). Aplikasi: endpoint `qa_audit` dan `qa_perbaiki`.

**Tahap B (AI, opsional)**: menu 18 menawarkan *Audit gaya bahasa dengan AI*. Dialog dikirim per 15 kalimat bersama ringkasan cerita dan profil tokoh; AI hanya melaporkan kalimat yang sapaannya tidak cocok dengan tokoh, kaku/terjemahan harfiah, atau melenceng dari glosarium. Temuan berkode `GAYA_BAHASA` (berisi `saran_perbaikan`) ditambahkan ke `laporan_qa.json`; tidak ada yang diubah sampai saran diterapkan (`qa_terapkan_saran`, tercatat di riwayat kalimat sehingga bisa dikembalikan). Aplikasi: endpoint `qa_gaya_ai` dan `qa_terapkan`.

**Editor (`editor.html`)**: bila kode `\N[x]`/`\V[x]` di terjemahan rusak, banner galat menampilkan tombol **🔧 Pulihkan kode otomatis**, dan tab ringkasan punya tombol **Perbaiki otomatis N kode** untuk seluruh berkas (aturan sama dengan Python; hanya dipakai bila jumlah kode lalu cocok dengan teks asli).

### Penerjemah texture atlas / sprite sheet
Saat *Terjemahkan gambar* memindai, gambar yang merupakan atlas dipecah dulu per potongan (`atlas_otomatis`, aktif bawaan):
- Potongan diambil dari metadata bertetangga bila ada: LibGDX `.atlas` (`xy`/`size` atau `bounds`, `rotate`), TexturePacker / Phaser `.json` (`frames[*].frame`, `rotated`), Cocos2d `.plist` (`frame`/`textureRect`). Hanya region milik halaman gambar itu yang dipakai.
- Tanpa metadata, untuk berkas bernama *atlas/sheet/sprite/packed*: potongan dicari dari bagian tidak transparan (alpha > 15, celah ≤ 4 px digabung, minimal 24×12 px).
- Hingga 16 potongan disusun jadi satu lembar kontak yang diperbesar (≤ 4×) dan dikirim ke AI. Kotak hasil AI dipetakan kembali ke koordinat gambar asli dan **dijepit ke potongannya**, jadi tulisan baru tidak meluber ke sprite tetangga. Status pindai mencatat jumlah potongan (`atlas`).


### Alat uji save (menu 17)
- **MV** `.rpgsave` (LZString base64, implementasi Python identik dengan pustaka JS) dan **MZ** `.rmmzsave` (zlib): gold, simpan & menu di mana saja, switch ON, variabel, pindah peta saat dimuat.
- **XP/VX/VX Ace** `Save*.rxdata/rvdata/rvdata2`: pembaca & penulis **Ruby Marshal 4.8** murni Python (tanpa Ruby), tulis ulang identik byte demi byte untuk bagian yang tidak diubah. Gold (`Game_Party`), switch, variabel, `Game_System` simpan/menu.
- **KiriKiri / Kirikiroid2** `savedata/datasu.ksd` (variabel sistem `sf`): pengurai & penulis struktur TJS `%[ "nama" => nilai ]` (UTF-16LE, UTF-8, SJIS, atau tersamar `FE FE` mode 0/1/2; ditulis kembali dalam bentuk yang sama). Flag galeri yang masih 0/`void` (nama berisi *cg, gallery, scene, recollect/kaisou, replay, omake, ending, album, memory, unlock, clear*, termasuk isi daftar/kamus di bawahnya) dijadikan `1`. Pengaturan seperti `bgmvolume`, `*speed`, `*wait` tidak disentuh. Flag galeri yang belum ada di save tetapi ditulis skrip game (`sf.cg_01 = 1`, `kag.scflags.x = true`, `sf["nama"] = 1`, di `.ks`/`.tjs` lepas atau di dalam `.xp3`) ikut ditambahkan. Menu **Buka galeri (Kirikiroid2)** di ruang Mainkan di HP melakukan semua ini sekali tekan; game harus sudah dimainkan sekali dari folder itu dan ditutup dulu. Pola nama bisa diganti (regex) dan `sf` lain bisa diisi langsung, mis. `route=3`. Tutup game dulu: KiriKiri menimpa `datasu.ksd` saat keluar.
- **Ren'Py**: membuat `game/99_ocg_test_helper.rpy` (`config.developer`, `config.console`, Shift+O). Dihapus otomatis saat Kemas APK.
- Save asli selalu dicadangkan ke `_asli/<game>/saves_backup/<waktu>/`.

### Penyimpanan
- `cek_ruang` sebelum ekstrak arsip besar (>200 MB, 2,5×) dan kemas APK (2,2×).
- Pengaturan › **Kelola proyek**: ukuran, progres, hari sejak disentuh, status *aktif/selesai/terbengkalai*, hapus proyek (cadangan `_asli` hanya ikut bila dipilih), **Bersihkan file sementara** (`*.tmp`, APK belum bertanda, `_kemas`, titik pulih melebihi batas) dan **Bersihkan + cache** (juga cache kompres & arsip yang dibongkar). Teks terjemahan, kamus, istilah, dan ringkasan tidak pernah dihapus.

### Anti-panas & hemat memori
- **Kompres media**: PNG < 20 KB dilewati; PNG berpalet tidak dikuantisasi ulang (hanya optipng). Kuantisasi 256 warna dikerjakan **di dalam proses** dengan Pillow (libimagequant bila ada), tanpa memanggil program luar ribuan kali; hasil ditolak bila selisih rata-rata piksel melewati batas mutu tingkat (sedang ≤ 2,4, kuat ≤ 4,0 dari 255), lalu pngquant dicoba. Audio ≤ 96 kbps atau < 2 detik (efek suara) dilewati. ffmpeg selalu `-threads 2`; pekerja kompres maksimal 2 sejak awal dengan jeda 30 ms tiap 5 berkas.
- **Video MP4 di aplikasi Android** dikompres oleh chip media HP: `KompresVideo.kt` (Media3 Transformer → MediaCodec H.264 + MediaMuxer), dipanggil dari Python lewat Chaquopy. Audio disalin apa adanya. Hasil diperiksa (bisa dibuka & lebih kecil); bila gagal, ffmpeg dipakai.
- **Memori**: `bebaskan_memori()` membuang cache yang bisa dibangun ulang (arsip terbuka, font, glosarium) dan menjalankan `gc.collect()` setelah ekstrak, pindai gambar, kompres, dan saat Android mengirim `onTrimMemory` (WebView juga membuang cache-nya).
- **Aplikasi di latar / layar mati**: semua animasi CSS dijeda (`body.app-hidden`), polling proses diperlambat ke 4 detik, pemeriksa tombol kembali berhenti.

### Gambar WebP, cache gambar tampilan, area kerja internal
- **WebP untuk engine web** (MV/MZ/TyranoScript, `kompres_webp`): gambar > 150 KB dicoba disimpan WebP lossy (mutu 70–90 sesuai tingkat kompres; di Android lewat `KompresGambar.kt`, di PC lewat Pillow). Hasil dipakai hanya bila lebih kecil dari kuantisasi PNG dan lolos pemeriksaan mutu. Nama berkas tetap `.png`: Chromium/WebView mengenali isi gambar, termasuk saat dibuka lewat blob setelah dekripsi MV.
- **Cache gambar tampilan**: sampul game, pratinjau gambar, dan gambar di penjelajah tidak lagi dikirim ke tampilan sebagai teks base64 besar, tetapi ditulis sekali sebagai berkas WebP di `cacheDir/thumbs/` (maks. 400 berkas) lalu dimuat sebagai `file://`.
- **Area kerja internal** (`area_kerja_internal`, `dir_cepat`): kompres dan kemas APK memakai `cacheDir/ngerti_kerja/` bila ruangnya cukup (kebutuhan × 1,3 + 300 MB), lalu hasilnya dipindah ke folder kerja. *Bersihkan file sementara* ikut menghapusnya.

### Indeks SQLite `proyek.db` dan "Semua kalimat"
- `teks/*.json` tetap sumber utama (ekstrak, inject, editor PC, ekspor/impor tidak berubah). `_kerja/<game>/proyek.db` adalah **indeks** yang dibangun dari berkas itu: tabel `berkas` (mtime & ukuran) dan `baris` (id, asli, terjemahan, jenis, pembicara, status `belum`/`selesai`/`bermasalah`).
- Sinkron otomatis: hanya berkas yang mtime/ukurannya berubah yang dibaca ulang; edit dari aplikasi langsung memperbarui indeks. Mode jurnal `TRUNCATE` (aman di penyimpanan FUSE Android).
- Aplikasi: ruang **Semua kalimat** (grup Periksa) menampilkan seluruh kalimat game per 50 baris (gulir untuk memuat lagi), dengan saringan status dan pencarian. Ketuk satu baris untuk mengeditnya.
- `editor.html`: draf disimpan dengan jeda 800 ms (tidak menulis tiap ketukan), dan langsung disimpan saat halaman ditutup/disembunyikan.

### Uji main: peringatan perubahan switch/variabel
- Panel debug (MV/MZ dan TyranoScript) punya menu **👁 Pantau perubahan switch/variabel**: *mati*, *hanya yang dipilih*, atau *semua*. Setiap perubahan memunculkan notifikasi kecil di layar, contoh `🔀 V5 Uang: 0 → 42 · Map 3 · Event 7 Penjaga · baris 12` (MV/MZ mencatat event dan baris perintah yang mengubahnya; TyranoScript memantau `f.*`/`sf.*`). Maksimal 1 notifikasi per detik per variabel.
- Riwayat perubahan bisa dilihat di panel dan ikut dilaporkan ke laporan sesi Uji main (`variabel`, 200 terakhir).

### Jalur AI per penyedia dan gerbang validasi batch
Payload dan pemeriksaan balasan kini dipisah tegas per penyedia (`_kirim_gemini`, `_kirim_oai` + `_payload_oai`):
- **Gemini**: instruksi sistem lewat `systemInstruction` (Gemma digabung ke prompt), `responseMimeType` + `responseSchema` untuk batch terjemahan, `maxOutputTokens` 8192. Balasan hanya dipercaya bila `finishReason` = `STOP`; `MAX_TOKENS` → baris terakhir dibuang dan diulang; `SAFETY`/`RECITATION`/`BLOCKLIST`/… → pindah penyedia; `MALFORMED_FUNCTION_CALL` dan alasan lain → diulang. Kalibrasi berpikir: 2.5 Flash/Lite `thinkingBudget` 0, 2.5 Pro 128 (minimum), Gemini 3+ `thinkingLevel` minimal/low.
- **OpenRouter**: array `models` (model utama + 2 cadangan dari daftar model OpenRouter kamu) agar fallback terjadi di server dalam satu request; `provider` = `allow_fallbacks: true`, `require_parameters: true` (saat meminta JSON), `data_collection: "deny"` (bisa dimatikan; bila sebuah model tak punya provider tanpa-log, model itu otomatis memakai provider biasa); `max_tokens` eksplisit. HTTP 200 yang berisi objek `error` diperlakukan sebagai galat sesuai kodenya. `model` dan `provider` di balasan dicatat; bila model yang melayani di luar daftar (turun diam-diam) muncul peringatan, dan ringkasan akhir menampilkan provider yang melayani. Transformasi `middle-out` tidak dipakai (bisa membuang kalimat di tengah batch; batch kebesaran dibelah).
- **Groq**: suhu dibatasi 0–0,2; mode `json_object` selalu disertai kata "JSON" dan contoh objek; 400 `json_validate_failed` tidak lagi mematikan model: `failed_generation` diselamatkan bila bisa diurai, bila tidak diulang, dan setelah 3 kali model itu memakai format baris. `finish_reason` harus `stop` (`length` = terpotong). Header `x-ratelimit-*` tetap dipakai untuk menunggu sebelum kena 429; `retry-after` dihormati dan dikalikan (backoff eksponensial) bila limit berulang.
- **Daftar model Groq** (aturan yang sama dengan OpenRouter): urutan `model_groq` di pengaturan dipertahankan. Model Groq lain yang aktif di akunmu hanya ditambahkan bila layak menerjemahkan: bukan sistem agen `compound` (memakai pencarian web), bukan model khusus (bahasa Arab `allam`/`saba`, `safeguard`/`prompt-guard`, suara), minimal 12B, dan konteks minimal 16 rb token. Model tambahan itu diurutkan menurut kualitas terjemahan (Kimi K2, gpt-oss-120b, Llama 3.3 70B, Qwen3 32B, Llama 4 Maverick, …), dan daftar dibatasi 12 model.
- **Model kecil → besar**: baris yang kode game-nya rusak diulang dengan menghindari model kecil (`8b`, `instant`, `nano`, …) bila ada model besar yang aktif.
- **Gerbang validasi batch** (`gerbang_batch`): Lapis 1 = balasan terurai, ID lengkap (≥ separuh), tidak terpotong; Lapis 2 = kode/tag game utuh, bukan salinan asli, bukan bahasa lain. Hanya ID yang gagal yang diulang (tertarget). *Longgar*: batch paralel, antrean dihentikan bila `gerbang_gagal_beruntun` batch beruntun gagal Lapis 1 (fail-fast, kuota tidak terbuang). *Ketat*: batch berurutan; batch berikutnya baru dikirim bila lebih dari separuh batch ini lolos setelah diulang. Saat berhenti, titik aman (batch lolos terakhir) ditulis ke `_kerja/<game>/gerbang_batch.json`; progres yang sudah lolos tetap tersimpan, jalankan lagi untuk melanjutkan.
- **Evaluasi otomatis per penyedia**: menu *Cek AI* kini juga mengirim 1 batch kecil berkode (`\N[1]`, `\C[2]`, `\V[5]`, pindah baris) ke model teratas tiap penyedia dan menilai Lapis 1 & 2 serta waktu balas. Hasil di `eval_penyedia.json`.
- Belum: memangkas instruksi sistem khusus Groq ke < 350 token. Instruksi sistem terjemahan berisi glosarium & profil tokoh per game, jadi panjangnya mengikuti game.

### Plugin engine tambahan (diunduh hanya bila dipakai)
Pemutar engine lain **tidak ikut** di dalam aplikasi, agar NgertiGame tetap kecil. Daftarnya ada di aplikasi (bawaan) dan di `plugin/daftar.json` di repo; aplikasi mengambil daftar itu (disimpan 6 jam) sehingga plugin bisa ditambah/diperbarui tanpa update aplikasi. Pengaturan › **Plugin engine tambahan** (Termux: Pengaturan › 44).
- **Templat APK** (`templat_apk`), disimpan di `_kerja/_plugin/<id>/`:
  - **EasyRPG Player 0.8.1.1** (GPL-3.0, ±31 MB, diunduh dari easyrpg.org dan dicek SHA-256): game **RPG Maker 2000/2003** dijadikan aplikasi Android sendiri. Game dimasukkan ke `assets/game.zip` (mode *standalone* EasyRPG), `RPG_RT.ini` diberi `[EasyRPG] Encoding=` sesuai encoding game, nama paket diganti per game (`com.oct.<nama>.g<kode>`, termasuk authority `fileprovider`/`androidx-startup` agar bisa dipasang berdampingan dengan EasyRPG asli), label diganti nama game, ikon diganti (dicari lewat `resources.arsc` karena nama berkas resource EasyRPG diacak), pustaka x86 dibuang (APK ±17 MB + ukuran game). Menu game: **Buat APK** (W). RTP opsional: taruh di `_kerja/_plugin/rtp_2000` atau `rtp_2003`.
  - Bisa juga dipasang dari berkas APK yang diunduh sendiri (*Pilih berkas APK*); isinya tetap dicek (zip utuh, paket asli, pustaka native).
  - **LÖVE 11.5** (zlib, ±7 MB, dari rilis resmi love2d dan dicek SHA-256): game LÖVE/Love2D jadi APK mandiri (lihat bagian 20).
  - **Templat Godot per versi** (`templat_versi`, MIT): `android_release.apk` resmi diambil sesuai versi game (±90 MB), hanya berkas itu yang dibaca dari arsip `.tpz` ±1 GB lewat *HTTP Range*. Disimpan di `_kerja/_plugin/godot/<versi>/`.
  - **Templat Ren'Py per versi** (`templat_versi`, MIT): APK proyek Ren'Py kosong yang dibangun dengan RAPT oleh alur GitHub Actions *Templat Ren'Py* lalu diunduh saat Porting (bagian 20). Disimpan di `_kerja/_plugin/renpy/<versi>/`.
- **Pemutar terpisah** (`pemutar_luar`): JoiPlay (RPG Maker XP/VX/Ace, Ren'Py, HTML5), Kirikiroid2 (KiriKiri), dan mkxp-z Android (RPG Maker XP/VX/Ace, GPL; tidak bisa disematkan ke APK game, jadi hanya pemutar). Aplikasi mendeteksi apakah sudah terpasang dan menampilkan tombol **Buka**; bila belum, tautan cara memasang. Muncul di ruang **Buat APK / Mainkan di HP** game yang engine-nya cocok.
- Lisensi: plugin diunduh dari sumber resminya dan tidak dibundel di APK NgertiGame. APK game hasil EasyRPG membawa EasyRPG Player (GPL-3.0); sumbernya di https://github.com/EasyRPG/Player (dicatat di `assets/oct_pembungkus.json`).
- Uji: `tests/tes_plugin.py` (CI mengunduh EasyRPG asli lalu membuat APK RPG Maker 2000 dan memeriksa paket, label, `game.zip`, ikon, dan pustaka ARM).

### Aplikasi lebih ringan (tidak cepat panas)
- Konsol proses digambar **bertahap**: baris baru ditambahkan, tidak lagi membangun ulang ribuan baris tiap 200 ms; tidak digambar selama layar proses tidak terlihat.
- Polling proses: 250 ms di layar proses, 700 ms di layar lain, 1,5 dtk saat aplikasi di latar. Kartu progres hanya diperbarui bila terlihat.
- Efek kaca buram (*backdrop-filter blur*) di header & navigasi diganti warna hampir pekat (GPU tidak membaurkan ulang setiap gulir).
- Animasi garis bilah progres dan kerangka berkilau memakai *transform/opacity* (dikerjakan compositor, tanpa menggambar ulang); ilustrasi mengapung berhenti setelah 3 kali.
- Pemeriksa tombol kembali 1 dtk (sebelumnya 4× per detik); daftar panjang memakai `content-visibility:auto`.
- Android: WebView dijeda saat aplikasi ditinggal (`onPause`), notifikasi proses diperbarui paling sering 3 dtk sekali bila hanya rinciannya yang berubah.

### Ekstraksi & keamanan
- Godot `.res`/`.scn` terkompresi **RSCC** (FastLZ/Deflate/Zstd) dibuka dan dikemas ulang (Deflate).
- Unity MonoBehaviour tanpa typetree dipindai mentah (`unity_pindai_biner`), ditulis ulang dengan `set_raw_data` dan diverifikasi.
- KiriKiri: teks tersamar `FE FE mode FF FE` (XOR / tukar bit / zlib) dan entri XP3 ber-XOR satu byte (kunci dicatat di `xp3_kunci.json`, `patch.xp3` ikut di-XOR).
- Save Ren'Py dengan `defaultdict`/`OrderedDict` kini terbaca.
- `simpan_json` aman dipakai banyak thread (kunci + berkas sementara unik + ganti atomik).
- Path dalam arsip disaring (`..`, huruf terlarang Windows). API key, token Bearer, dan URL berkunci disensor dari *Kirim log*.
- Log aplikasi: setiap baris berwaktu & bertingkat `[INFO/WARN/ERR/OK]`, baris berulang diringkas, ringkasan akhir (status, durasi, ruang kosong), diputar pada 512 KB.

### Belum dikerjakan (dan alasannya)
- **Runtime native untuk porting**: kini lewat **plugin** (lihat "Plugin engine tambahan"). Sudah: EasyRPG (APK mandiri RPG Maker 2000/2003), JoiPlay & Kirikiroid2 (pemutar terpisah). Kini juga: LÖVE, Godot (templat per versi), mkxp-z (pemutar). Kini juga: templat Ren'Py per versi. **Debug tester native** (panel debug di dalam APK EasyRPG/Ren'Py) belum: mode standalone EasyRPG tidak menerima argumen `--test-play`; pakai Uji main (MV/MZ/Tyrano) atau Alat uji save.
- **Dekripsi cxdec / NeXAS / Entis / Siglus versi baru**: kunci & algoritma berbeda per judul; tanpa contoh game tidak bisa diuji dengan benar.
- **SQLite sebagai penyimpanan utama**: dikerjakan sebagai *indeks* (`proyek.db`) dengan halaman bertahap di aplikasi; `teks/*.json` tetap sumber utama karena dipakai seluruh alur dan editor PC, jadi proyek lama tetap terbaca tanpa migrasi.

## 20. Porting game PC ke Android

Menu **Pengaturan › Porting game PC ke Android** (Termux: Pengaturan › 45). Untuk game Godot juga muncul di ruang **Buat APK** game itu. Idenya diambil dari [portify](https://github.com/Botchan-21/portify) (MIT): *periksa dulu, baru bangun*.

### Pemeriksa kelayakan (gerbang)
`periksa_porting(folder)` hanya membaca folder lalu memberi putusan **bisa / bersyarat / tidak**, jalur yang dipakai, alasan, peringatan, dan cara kontrolnya. APK hanya dibuat bila putusannya bukan *tidak*.

| Engine | Jalur | Catatan |
|---|---|---|
| RPG Maker MV/MZ, TyranoScript | APK web (menu W) | Plugin khusus PC (Steam, greenworks, akses file) diperingatkan |
| RPG Maker 2000/2003 | APK EasyRPG | RTP opsional |
| LÖVE / Love2D 11.x | APK LÖVE 11.5 | Versi 0.x ditolak (API berbeda) |
| Godot 3.x / 4.x | APK templat resmi versi sama | Skrip C#/GDExtension khusus Windows = tidak bisa |
| Unity (Mono & IL2CPP) | Tidak | Dihapus: shader khusus DirectX dan plugin Windows game PC membuat hasilnya tidak andal (layar pink, tulisan hilang, crash). Game Unity versi APK tetap bisa diterjemahkan |
| Unreal Engine | Tidak | Program Windows asli (kode mesin, shader DirectX) |
| RPG Maker XP/VX/Ace | Pemutar (mkxp-z, JoiPlay) | Win32API diperingatkan |
| Ren'Py 7.4+ / 8.x | APK templat Ren'Py (versi sama / terdekat) | Hanya skrip `.rpyc`/`.rpa` yang dimuat; modul Python native diperingatkan |
| KiriKiri | Pemutar (Kirikiroid2) | Ren'Py juga bisa lewat JoiPlay |
| GameMaker | Tidak | YYC = kode mesin Windows; VM butuh runner yang tidak tersedia |

### Pembuat APK
- **Buat APK hasil terjemahan (game web dari APK)**: RPG Maker MV/MZ dan TyranoScript yang diterjemahkan dari APK ikut diberi lapisan yang sama dengan APK dari game PC (`lapisan_apk_web`): gamepad virtual + tombol Atur (MV/MZ, sesuai *Kontrol*), menu game, perbaikan garis tileset & mode layar. Ditanyakan sekali (bawaan ya); index.html di folder game tidak diubah, hasilnya hanya masuk ke APK.
- **LÖVE**: game (folder, `.love`, atau tergabung di `.exe`) dijadikan `assets/game.love`; `R.bool.embed` di `resources.arsc` diubah jadi `true`; paket `com.oct.<nama>.g<kode>`, label & ikon game; pustaka x86 dibuang.
- **Godot**: versi dibaca dari `.pck`; templat versi sama diambil sekali. Isi `.pck` dipindah ke `assets/`, argumen layar (`assets/_cl_`) ditulis, orientasi diatur di manifest, ikon dari game. Templat ±90 MB, APK hasil ±40 MB + ukuran game.
- **Ren'Py**: templat = APK proyek Ren'Py kosong (RAPT, ARM64 + ARMv7) versi sama. Bila versi persis belum ada, dipilih versi terdekat yang lebih baru di seri yang sama (7 = Python 2, 8 = Python 3), lalu yang lebih lama dengan peringatan. Isi `game/` dipindah ke `assets/x-game/` (setiap bagian jalur diberi awalan `x-`, cara RAPT), mesin (`private.mp3`, `x-renpy/`) dari templat. Nama paket diganti di manifest **dan** `resources.arsc` (Ren'Py membaca `private_version` lewat nama paket), `x-android.json` diperbarui, ikon dari `game/gui/window_icon.png` (termasuk lapisan ikon adaptif Android 8+). Folder `saves`, berkas `.exe/.dll/.pyd`, dan `.rpy` yang sudah punya `.rpyc` tidak ikut. **Batasan:** Ren'Py di Android hanya memuat `.rpyc`; `.rpy` tanpa `.rpyc` diabaikan (diperingatkan saat Periksa). Pemuat terjemahan NgertiGame (`tl_indonesia_loader`) sudah ada di templat dalam bentuk `.rpyc`.
- Semua APK ditandatangani, diverifikasi, dan dicek **kesiapan HP 16 KB** (pustaka `.so` rata 16 KB untuk Android 15+ tertentu; hanya informasi).
- Perbaikan APK web MV/MZ: plugin yang mematikan mouse/sentuh dinonaktifkan otomatis bila kontrol sentuh dipakai, `window.process` disediakan untuk plugin yang mengira berjalan di NW.js, dan server berkas lokal kini mendukung *Range* (206) agar audio/video bisa diputar dan dilompati.

### Templat Ren'Py otomatis (GitHub Actions)
Tidak perlu akun atau lisensi. Actions › **Templat Ren'Py** › *Run workflow*, isi satu atau beberapa versi dipisah koma (mis. `7.4.11, 8.3.7`). Alur `templat-renpy.yml` menjalankan `templat/bangun_renpy.sh` per versi: mengunduh SDK Ren'Py dan RAPT resmi dari renpy.org, menyiapkan JDK & Android SDK sesuai kebutuhan RAPT versi itu, membuat proyek kosong berisi pemuat terjemahan, lalu `renpy.sh launcher android_build` (headless). Hasil dicek dengan `cek_templat_renpy` dan diunggah sebagai `renpy-<versi>.apk` (+ `.sha256`) di pra-rilis `templat-renpy`. Di aplikasi: Porting › game Ren'Py › **Buat APK (unduh templat otomatis)**, atau pilih APK templat buatan sendiri. Unduhan pustaka Gradle dari Maven Central lewat cermin Google (`templat/gradle/cermin_maven.gradle`, dipasang hanya selama build) karena Maven Central kadang membalas 429 ke runner GitHub; matikan dengan `NGERTI_CERMIN_MAVEN=0`. Versi di bawah 7.4 tidak didukung alur ini. Templat 7.x dikenali versinya lewat penanda `assets/ngerti_templat.json` (8.x juga dari `renpy/vc_version`).

### Pencatat log & pembaca log error (AI)
- Porting › **Baca log error (AI)** (Termux: menu Porting › L): pilih berkas log (juga bisa log `logcat` biasa dari Godot/LÖVE). Aturan lokal mengenali penyebab umum (DLL Windows/Steam, shader DirectX, memori, crash, alamat folder Windows, API Windows, input, IL2CPP, galat skrip Godot/LÖVE), lalu AI menjelaskan penyebab paling mungkin, langkah yang bisa dicoba di HP, dan kapan memang tidak mungkin tanpa kode sumber.

### Tombol layar (kontrol)
- **LÖVE**: `ngerti_pad.lua` dimuat sebelum `main.lua` asli (hanya di Android/iOS); tombol mengirim `keypressed`/`keyreleased` dan `love.keyboard.isDown` ikut melaporkannya; sentuhan di luar tombol diteruskan ke game sebagai mouse/sentuh.
- **Godot**: autoload `NgertiPad` (CanvasLayer) menekan aksi `ui_*` dan aksi umum (`jump`, `move_left`, …) yang ada di game.
- Ketuk pojok kiri atas untuk menyembunyikan/memunculkan; gamepad fisik menyembunyikannya otomatis.
- **Editor tata letak** (Porting › *Atur tata letak tombol layar*): seret tombol, ketuk dua kali untuk sembunyikan, atur ukuran & tembus pandang, pratinjau 16:9 / 20:9 (poni) / 4:3. Peringatan bila tombol terlalu kecil, bertumpuk, terpotong tepi, atau dekat poni. Hanya posisi/ukuran/label yang bisa diubah (`rapikan_tata`); aksi tombol selalu bawaan.
- **Panel ATUR di dalam game** (Godot 3/4, LÖVE): bar kecil `:: ATUR SEMBUNYI` di atas layar (pegangan `::` untuk menggeser bar). ATUR membuka mode atur: seret tombol untuk memindah, *Ukuran ±*, *Jelas ±* (tembus pandang), *+ Tombol* menambah tombol buatan, *Ganti fungsi* memilih fungsinya (Godot: aksi InputMap game; LÖVE: tombol keyboard; keduanya: mouse kiri/kanan/tengah dan gulir atas/bawah, ditahan = terus menggulir, klik di titik sentuh terakhir), *Hapus tombol*, *Reset*. Disimpan di HP (`user://ngerti_pad.json` Godot, `ngerti_pad_atur.dat` di folder simpan LÖVE). Diuji di Godot 4.3, Godot 3.5.3 dan LÖVE 11.5 asli (`tests/tes_pad_engine.py`, variabel `NGERTI_GODOT4`/`NGERTI_GODOT3`/`NGERTI_LOVE`).
- **Buat APK hasil terjemahan Godot dari APK** (file lepas di `assets/`): autoload `NgertiPad` yang sama ikut dipasang (`lapisan_apk_godot`, ditanya sekali, bawaan ya). Game yang datanya di `.pck` dilewati.
- **Ren'Py** (Porting dan APK hasil terjemahan dari APK): tidak diberi gamepad (sentuh dan gamepad fisik sudah didukung Ren'Py), tetapi diberi **menu NgertiGame**: tombol ≡ di pojok layar membuka panel *Buka galeri* dan *Pindah letak tombol*. Buka galeri menandai semua gambar terlihat (`persistent._seen_images`, untuk `Gallery.unlock_image`/`renpy.seen_image`), semua label terlihat (`_seen_ever`, untuk `Replay`), dan mengosongkan syarat tombol/gambar objek `Gallery`; diterapkan lagi setelah memuat save. Galeri buatan sendiri yang memakai penanda `persistent.*` khusus game belum ikut terbuka. Skrip `ngerti_menu.rpy` dikompilasi jadi `.rpyc` meniru format `.rpyc` game (`renpy_menu_rpyc`), sama seperti loader terjemahan.
- **Artemis** (game PC yang dimainkan lewat Artroid, atau APK Artemis): saat Inject, arsip patch (`root.pfs.00N`) ikut berisi `system/init.lua` yang diawali `ngerti_pad` dan gambar tombol `system/ngerti_pad/*.png` (arsip asli tidak diubah). Tombol: panah (kode 37–40), OK = Enter (13), batal = klik kanan (2), lewati = Ctrl (17); ketuk pojok kiri atas untuk menyembunyikan. Skrip membungkus `e` agar `onEnterFrame` milik game tetap dipanggil, menggambar layer `9999.ngpad.*`, dan meniru tombol dengan `e:overrideKey` (berlaku satu frame); sentuhan di tombol tidak ikut jadi klik. Ukuran tombol mengikuti `WIDTH`/`HEIGHT` di `system.ini`. Bila `init.lua` berbentuk bytecode Lua atau tidak ada, gamepad dilewati. Matikan dengan `artemis_gamepad = false`. Belum diuji di mesin Artemis asli.
- Unity: tombol layar tidak disisipkan (sentuh = klik mouse, gamepad fisik didukung Unity).

### Pemeriksa terjemahan ketat
Cek mutu kini juga memberi peringatan (tidak memblokir Inject):
- **kode_rusak**: kode kontrol rusak seperti `\ C[2]`, `C[2]` tanpa `\`, atau `￥N[1]`/`＼C[1]` lebar, yang tidak ada di teks asli;
- **tag_timpang**: tag `<b>…</b>`, `{i}…{/i}`, `[color]…[/color]` tidak seimbang padahal di asli seimbang;
- **sjis**: engine Shift-JIS (RPG Maker 2000/2003, Wolf, NScripter, BGI, dll.) dan ada huruf yang tidak ada di Shift-JIS (emoji, ✓, —) sehingga tampil `?`.

### Yang belum / batasan
- Belum diuji di HP sungguhan untuk Godot/Ren'Py; diuji di CI/PC (LÖVE 11.5 di Linux, Godot 3.5/4.3 headless, Ren'Py 7.4.11/8.3.7 dibangun dengan RAPT, APK diverifikasi).
- Ren'Py: pustaka `librenpython.so` 8.3.x belum rata 16 KB (peringatan HP 16 KB). Game dengan `.rpy` tanpa `.rpyc` perlu dikompilasi dulu (jalankan sekali di PC) atau dimainkan lewat JoiPlay. RPG Maker XP/VX/Ace: mkxp-z/JoiPlay (pemutar terpisah).
- Porting Unity (Mono & IL2CPP) dan Unreal Engine dihapus (Desember 2026): shader khusus DirectX dan plugin Windows game PC tidak bisa diubah ke versi Android tanpa proyek asli game, sehingga hasilnya tidak andal. GameMaker YYC juga tidak mungkin tanpa kode sumber.

### Kredit
portify (MIT, ide gerbang & daftar jebakan), LÖVE (zlib), Godot Engine (MIT), Ren'Py & RAPT (MIT), mkxp-z Android (GPL), EasyRPG Player (GPL-3.0). Semua diunduh dari sumber resmi saat dipakai, tidak dibundel di NgertiGame.

Uji: `tests/tes_porting.py` (pemeriksa semua sampel, Unity & Unreal ditolak, GameMaker YYC, LÖVE, ELF 16 KB, `project.binary` & `_cl_` Godot, `game.love` + sintaks Lua, tata letak, pemeriksa ketat; opsional APK LÖVE/Godot nyata dengan `NGERTI_TES_UNDUH=1`/`NGERTI_TES_GODOT`).

## Alat berkas (Semua alat > Alat berkas)

Lima alat yang hanya membaca file game (kecuali Bandingkan folder yang menyalin ke folder pilihan pengguna).
Kode: `penerjemah_bagian/alat_berkas.py`, API `alat_*` di `app_api.py`, layar `sAlat` di `index.html`,
uji `tests/tes_alat_berkas.py` (ikut `tests/jalankan.py`, jadi juga jalan di GitHub Actions). Laporan tiap alat
disimpan di `_kerja/_alat/` dan bisa disalin dari layar.

- **Periksa file & folder**: format dari tanda tangan isi (bukan ekstensi), engine, SHA-256, entropi, isi arsip
  (XP3, PCK, PAK, UnityFS, RPA, data.win GameMaker, metadata IL2CPP), arsip rusak/terpotong, berkas yang ditandai
  terenkripsi (hanya dikenali dan disebut, tidak dibuka), encoding teks dan tanda salah kode (mojibake). Folder:
  ringkasan format, ekstensi, berkas terbesar, dan daftar yang perlu dilihat. Tombol "Uji format ini".
- **Uji format**: bongkar isi arsip, kemas ulang memakai penulis yang sama dengan Inject (`xp3_tulis`,
  `Pck.tulis_ulang`, `ue_pak_tulis`, `UfsBundle.tulis`, `wolf_arsip_ganti` di inti Rust), bongkar lagi, bandingkan SHA-256 per file dan cek kepala
  arsip baru. Pilihan satu / beberapa acak (seed sama = pilihan sama) / semua / nama file, dan batas ukuran.
  Folder: semua arsip yang didukung diuji. data.win GameMaker bukan arsip berisi file; kemas ulangnya dicek otomatis
  saat Ekstrak (`uji_kemas_ulang_engine`).
- **Pindai terjemahan**: kode game berubah, baris lebih panjang dari batas (30/40/50/60), kosong, sama dengan asli,
  teks asli sama yang diterjemahkan berbeda. Batas yang dipilih disimpan ke `pindai_batas_baris`, lalu Cek mutu
  (`audit_qa_lokal`) ikut menandai `BARIS_TERLALU_PANJANG` dan `TERJEMAHAN_TIDAK_SAMA`.
- **Bandingkan folder**: berubah / baru / hilang (ukuran lalu SHA-256), pola abaikan, salin berubah + baru ke
  folder lain sebagai patch (folder tujuan harus beda dari kedua folder).
- **Penampil hex**: 512 byte per halaman per 16 byte, cari maju/mundur dalam UTF-8, Shift-JIS, UTF-16, atau byte hex.

Alat berkas tidak membuka data terenkripsi; untuk mencari dan menguji kunci enkripsi game pakai **Pencari Kunci enkripsi** (bagian 21).

## 21. Pencari Kunci enkripsi

Menu **Pengaturan › Pencari Kunci enkripsi** (atau cari "kunci"; Termux: Pengaturan › 46). Daftarnya memuat semua game di folder kerja, termasuk hasil ekstrak APK; APK yang belum diekstrak ditampilkan sebagai keterangan dan perlu dibuka dulu dari daftar game. Pilih folder game: aplikasi mencari kunci enkripsinya lalu **mengujinya pada data game**. Tidak ada file yang diubah. Hasil per kunci: jenis, kunci (tombol **Salin kunci**), sumber, status, dan daftar file yang memakainya (50 pertama). **Salin laporan** menyalin semuanya sebagai teks.

Status: **Terverifikasi** (kunci membuka datanya), **Kandidat** (belum bisa diuji), **Kunci bawaan** (kunci tetap engine yang sudah dikenal), **Tidak terenkripsi**, **Belum ditemukan** (disertai alasannya).

| Engine | Yang dicari |
|---|---|
| RPG Maker MV/MZ | `encryptionKey` di System.json; bila kosong atau palsu, kunci dipulihkan dari kepala PNG terenkripsi (teks-diketahui) |
| RPG Maker XP/VX/Ace | kunci RGSSAD v1 (bawaan) / RGSS3A (dari header), indeks arsip diuji |
| Ren'Py | kunci indeks RPA di header; header yang diubah game (`ALT-1.0`, magic diganti, urutan kolom lain) ditebak `kunci@offset` dan diuji pada semua entri. Ambil teks kini ikut membaca arsip seperti itu |
| KiriKiri | kunci XOR 1 byte entri `protected`; enkripsi cxdec / plugin `.dll` dilaporkan (kuncinya baru ada saat game berjalan) |
| Unity | bundle di-XOR berulang 1–12 byte dan/atau diawali byte sampah sebelum `UnityFS` (`a5`, `1f2e3d4c`, `@128`, `a5@16`); `global-metadata.dat` IL2CPP. Ambil teks/Inject kini membuka dan mengenkripsi ulang bundle seperti itu otomatis |
| SiglusEngine | kunci exe 16 byte dipulihkan dari Scene.pck (atau `siglus_kunci.txt`) |
| CatSystem2 | password arsip `.int` dari resource exe V_CODE2 (atau `cs2_password.txt`) |
| QLIE, Artemis, Yu-Ris, Wolf | kunci dari `key.fkey`/resource exe, SHA-1 indeks, akhiran nama, kunci DXA bawaan; semuanya diuji dengan membuka arsip |
| Godot | **Mode mendalam**: kunci AES-256 PCK (`script_encryption_key`) dicari di bagian data exe dan diuji pada indeks/file PCK terenkripsi (AES-CFB) |
| Unreal Engine | **Mode mendalam**: kunci AES-256 `.pak` dicari di exe (32 byte utuh atau dirakit instruksi `mov`) dan diuji pada indeks `.pak`; ditampilkan dalam format `0x…` untuk FModel/repak |
| NScripter, BGI, WillPlus, FVP, Circus, Silky's, Majiro, Softpal, AGE, Escu:de, Itufuru, EntisGLS, NeXAS, HexenHaus | kunci bawaan engine, tidak ada yang perlu diisi |
| TyranoScript, Twine, RPG Maker 2000/2003, GameMaker, LÖVE | tidak mengenkripsi teks |

Mode mendalam memakai inti Rust `ngerti_core` (`ng_kunci_aes_cari`, AES dari RustCrypto yang memakai instruksi AES prosesor bila ada): ±8 juta kandidat/detik di PC, jadi exe besar selesai dalam hitungan detik juga di HP. Bila inti Rust tidak ada atau dimatikan, dipakai jalur AES murni Python dengan hasil sama (±20 ribu kandidat/detik di PC, bisa beberapa menit di HP).

Batas: kunci yang disamarkan atau dirakit saat game berjalan (cxdec, Unity AES buatan game, exe yang dikemas/terlindungi) tidak bisa dipecah dari file. Pencari Kunci **tidak** membobol DRM, lisensi/aktivasi, atau perlindungan online.

Uji: `tests/tes_pencari_kunci.py` (vektor AES FIPS-197, jalur Rust = jalur Python, pindai 4 MB derau dengan Rust, MV dengan System.json palsu, RPA standar/ALT-1.0/magic diganti, XP3 XOR, Unity 5 varian bolak-balik buka/tutup, Godot PCK terenkripsi, Unreal .pak terenkripsi).

## 22. Terjemahkan otomatis tanpa repot: ukuran sama, jaga otomatis, pemulih game macet

Tujuannya: pengguna cukup menekan **Terjemahkan otomatis** lalu menerima hasilnya, tanpa memeriksa hasil ekstraksi
satu per satu dan tanpa adb.

**1. Bundle Unity berukuran sama persis (bawaan).** Sebagian game menyalin bundle dari APK lalu membandingkan
ukurannya dengan angka di kodenya; bila beda, game macet di layar memuat (log: `Content unpack was incomplete`).
Sekarang bundle hasil Inject dibuat berukuran **sama persis** dengan aslinya: blok yang tidak berubah disalin apa
adanya, data lama dari bagian yang diterjemahkan dibuang, bagian baru dikompres dengan kompresi bundle itu sendiri
(LZ4 lewat inti Rust di HP, atau LZMA), lalu sisa ruang diisi blok pengisi yang tidak dirujuk. Hasilnya dibaca ulang
untuk verifikasi. Bila terjemahan tidak muat, bundle yang lebih besar dipakai, kecuali game ini terbukti memeriksa
ukuran (lihat poin 3): maka dicoba LZMA, dan bila tetap tidak muat bundle itu dikembalikan ke asli dan dilaporkan.
Pengaturan: `unity_ukuran_sama` (bawaan aktif).

**2. Jaga otomatis di "Kerjakan semua otomatis" (A).** Pengaturan `jaga_otomatis` (bawaan aktif).
- Sebelum Inject: baris yang ditandai Cek mutu (kode berbeda/rusak, tag timpang, sisa format AI, salah bahasa,
  terlalu pendek, terpotong, masih Jepang) diterjemahkan ulang sekali dengan petunjuk masalahnya. Yang masih
  berbahaya bagi game (kode/tag/sisa AI/salah bahasa, dan label pendek yang terlalu pendek seperti `Q.SAVE -> CEPAT`)
  dikembalikan ke teks asli dan dikunci.
- Sesudah Inject: tiap file game yang berubah dibaca ulang dan kerangkanya dibandingkan dengan aslinya: urutan
  tag/perintah KAG/Tyrano (tag pindah baris dari word wrap boleh bertambah), kerangka baris Ren'Py di luar string
  (kutip yang tidak di-escape ketahuan), JSON/XML harus terbaca, kolom CSV tetap. Baris penyebabnya dikembalikan ke
  asli lalu Inject diulang; bila penyebabnya tidak bisa dipastikan, file itu dikembalikan ke asli.
- Ringkasan akhir dicetak dan disimpan di `kerja/<game>/laporan_otomatis.json`.

**3. Game macet / crash? (Pemulihan › Game macet / crash, menu teks `M`).**
- **APK hasil NgertiGame menulis lognya sendiri.** Semua APK yang dibuat atau dikemas ulang NgertiGame (Kemas APK dari
  APK game, Porting Godot/LÖVE/Ren'Py/mkxp/Unity, EasyRPG, APK game web) diberi pencatat kecil (`Pencatat`,
  ContentProvider di modul pembungkus; untuk APK lain ditambahkan sebagai `classesN.dex` + `<provider>` di manifest).
  Saat game dibuka, logcat milik game itu sendiri disimpan terus ke `Download/NgertiGame/log_<paket>.txt` (log
  peluncuran sebelumnya: `log_<paket>_sebelumnya.txt`). Tanpa izin tambahan, tanpa adb, dan tetap ada walau game
  macet tanpa crash. Pengaturan: `pencatat_log` (bawaan aktif).
- Tombol **Game macet / crash?** membaca log itu, mengenali penyebabnya, memperbaikinya, lalu Inject dan Kemas APK
  ulang sendiri:
  - ukuran/CRC bundle diperiksa game -> aturan aman `ukuran_ketat` untuk game ini, dan nama kelas pemuatnya
    (mis. `RH2BundleResourceProvider`) disimpan di pustaka bersama `pustaka/pemulih_macet.json`; game lain yang
    memakai pemuat yang sama otomatis dijaga ketat sejak Inject pertama;
  - bundle yang gagal dibuka / JSON rusak -> file itu memakai versi asli di setiap Inject berikutnya;
  - galat Ren'Py di `game/x.rpy` baris N -> baris terjemahan di sana dikembalikan ke asli;
  - teks terjemahan yang muncul di baris galat (dalam kutip atau sebagai nama file) -> dipakai kode game sebagai
    nama/kunci, dikembalikan ke asli dan dikunci; field Unity-nya disimpan di pustaka bersama;
  - penyebab tidak terbaca -> mundur bertahap: label menu pendek, lalu teks dari AI pemilah, lalu semua teks
    selain dialog dikembalikan ke asli (satu langkah per tekan).
- Aturan per game disimpan di `kerja/<game>/aturan_aman.json` dan dipakai otomatis oleh Inject berikutnya.
- Log dari tempat lain (mis. adb) tetap bisa dipilih lewat **Game macet: pilih file log sendiri**.

**4. Filter ketat semua bahasa + peringatan bahasa sumber keliru.**
- Teks satu kata yang bentuknya pengenal kode tidak pernah diterjemahkan, apa pun bahasa sumbernya (juga
  'otomatis'): path/nama file (`UI/BacklogUI`, `bg_01.png`), `snake_case`, `camelCase`/`BacklogUI`, `a.b`/`Q.SAVE`,
  `$var`, `key=value`, hash/GUID, huruf+angka (`Map001`). Terjemahan lama baris seperti ini dikembalikan ke asli
  (suntingan manual tetap). Kata dan kalimat biasa (`Default`, `Attack`, `Extra Large`) tetap diterjemahkan.
  Bila ternyata kalimat, beri tanda "bukan bahasa lain" di editor. Pengaturan: `saring_pengenal` (bawaan aktif).
- Sesudah **Ambil teks** dan sebelum **Terjemahkan**, aplikasi memeriksa apakah Bahasa sumber cocok dengan teks game.
  Bila sebagian besar teks berbahasa lain (mis. sumber Inggris padahal dialognya Mandarin, sehingga dialog terbuang
  dan yang tersisa hanya nama variabel), atau teks yang tersisa hampir semuanya kode, muncul kartu
  **Bahasa sumber kemungkinan keliru** di layar game dengan tombol **Ganti ke <bahasa>** / **Pakai otomatis**.
  Teks berhuruf Han tanpa kana di seluruh game dianggap Mandarin. Hasilnya di `kerja/<game>/cek_bahasa.json`.

- **Pemuat yang memeriksa isi bundle (berlaku untuk semua game Unity).** Bila log macet berisi pesan ukuran/isi
  (mis. "Content unpack was incomplete") padahal ukuran bundle sudah dijaga sama, pemuat game itu memeriksa ISI bundle.
  Bundle terpisah yang diubah (beserta `.manifest`-nya) memakai file asli; teks di data utama game (`data.unity3d`)
  tetap diterjemahkan. Nama kelas pemuatnya (mis. `RH2BundleResourceProvider`) disimpan di pustaka bersama, jadi game
  lain yang kodenya memakai pemuat yang sama langsung dilindungi saat Inject tanpa harus macet dulu. Pesan galat yang
  ikut diterjemahkan dikembalikan ke aslinya sebelum log dibaca, dan langkah aman dimulai lagi bila terjemahan berubah.
- **KiriKiri XP3 bersamaran per file.** Bila tiap skrip di arsip game disamarkan XOR dengan kunci berbeda,
  `patch.xp3` disamarkan dengan kunci dan nilai `adlr` file aslinya (dicatat saat Ambil teks), sehingga game
  membukanya dengan aturan yang sama. Game seperti ini di Kirikiroid2 tetap butuh `xp3filter.tjs` khusus gamenya.
- **xp3filter.tjs otomatis (Kirikiroid2).** Saat Ambil teks, kunci samaran tiap skrip dicocokkan dengan aturan umum
  koleksi filter Kirikiroid2 (`xor_hash`, `xor_hash_rshift_3`, `xor_hash_rshift_5`, `xor_hash_addrev`, atau XOR
  konstan). Bila semua file cocok, `xp3filter.tjs` ditulis di folder game (file milik pengguna tidak ditimpa) dan
  `patch.xp3`, termasuk gambar baru, disamarkan dengan aturan yang sama. Contoh: Kagachi-sama (ORCSOFT) = `xor_hash`.
- **Nama file di patch.xp3.** KiriKiri memasang patch sebagai `patch.xp3>` dan mencari file menurut namanya di akar
  arsip. Tiap file di subfolder (mis. `scenario/a.ks`) kini juga didaftarkan tanpa folder (`a.ks`), menunjuk isi yang
  sama, sehingga game benar-benar memakai terjemahannya dan tidak lagi membaca isi `data.xp3`.
- **Peringatan file terkunci + saran bahasa sumber (Unity).** Bila pemuat game dikenali memeriksa isi bundle (pustaka
  penanda atau hasil pemulih), Ambil teks menghitung kalimat bahasa sumber yang berada di bundle itu. Bila sebagian
  besar terkunci, layar game menampilkan kartu peringatan: berapa kalimat tidak akan tampil dan berapa yang bisa. Bila
  game punya bahasa lain yang kalimatnya ada di file aman (mis. RH2: Jepang di `data.unity3d`), kartu menyarankan
  tombol "Ganti ke <bahasa>"; sesudah Terjemahkan, pilih bahasa itu di setelan game agar teks Indonesia tampil. Game
  satu bahasa diberi tahu bahwa bagian itu tetap berbahasa asli, sementara menu dan teks di file lain tetap
  diterjemahkan.
- **Bungkus baris dialog KiriKiri (KAG).** KiriKiri memotong baris di huruf mana pun, jadi teks Latin terpotong di
  tengah kata. Saat Inject, lebar kotak (em) dan jumlah baris per halaman diukur dari dialog asli; terjemahan dibungkus
  ulang per kata dengan `[r]` (sesudah pemeriksaan tag, letak/jumlah `[r]` boleh beda dari asli). Bila melebihi tinggi
  kotak, dipecah ke halaman baru dengan tag yang dipakai game (`[p][cm]` atau `[p][er]`). Mode bungkus "mati" di
  Pengaturan mematikannya.
- **Diagnosis AI di tombol Game macet.** Bila aturan bawaan tidak mengenali log, NgertiGame lebih dulu memeriksa
  perbaikan yang sudah terbukti di game lain (pustaka `aturan_belajar`). Bila belum ada, AI membaca log, daftar file
  yang diubah, dan perlindungan yang sudah aktif, lalu memilih SATU tindakan dari daftar yang bisa dijalankan aplikasi:
  `UKURAN_KETAT`, `BUNDLE_ASLI`, `FILE_ASLI <file>`, `TEKS_ASLI <teks>`, `LANGKAH_AMAN`, `HAPUS_DATA`, `TIDAK_BISA`.
  AI tidak menulis kode atau file sendiri; nama file dan teks yang diusulkan harus benar-benar ada di proyek/log.
  Tindakan dijalankan, lalu Inject ulang. Saat tombol ditekan lagi: bila pola galatnya hilang dari log, perbaikan itu
  disimpan di pustaka dan game lain dengan galat sama langsung diperbaiki tanpa AI; bila masih ada, ditandai gagal dan
  tidak diulang. Tanpa key AI, pemulih langsung memakai langkah aman bertahap.
