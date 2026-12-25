# core/

Modul Python murni (tanpa dependensi luar, Python 3.11+). Di aplikasi Android keduanya berjalan lewat Python
bawaan aplikasi (Chaquopy), sama seperti `penerjemah_bagian/`; build Android menyalin `core/` ke APK.

## project_packer/

Mengemas folder proyek game **milikmu sendiri** menjadi arsip/build siap distribusi.

```python
from core.project_packer import pack, build_manifest

man = build_manifest("ProyekSaya")          # engine, daftar file + ukuran + sha256
man = pack("ProyekSaya", "dist/ProyekSaya.zip", {"encrypt_audio": True})
print(man.summary, man.to_json())
```

| Engine | Deteksi | Hasil |
|---|---|---|
| RPG Maker MV | `data/System.json` + `js/rpg_core.js` atau `*.rpgproject` | zip/folder; `img/`, `audio/` `.png/.ogg/.m4a` dienkripsi dengan `encryptionKey` proyek ke `.rpgmvp/.rpgmvo/.rpgmvm` |
| RPG Maker MZ | `data/System.json` + `js/rmmz_core.js` atau `*.rmmzproject` | sama, ekstensi bawaan `.png_/.ogg_/.m4a_` (yang dibaca engine MZ); `encrypted_ext_style="mv"` untuk `.rpgmv*` |
| Godot | `project.godot` | `.pck` lewat `godotpcktool` yang kamu sediakan, atau `.pck` polos dari penulis bawaan |
| APK milikmu | folder APK dibongkar (`AndroidManifest.xml` + `classes.dex`/`resources.arsc`) | `.apk` rata zipalign, tanda tangan lama dibuang, ditandatangani keystore lokalmu |
| Loose | lainnya | zip polos |

Catatan:
- Proyek sumber tidak diubah. `System.json` di hasil kemas diberi `hasEncryptedImages`/`hasEncryptedAudio`.
- Tanpa `encryptionKey` di `System.json`, pack berhenti dengan galat, kecuali `generate_key=True`.
- Yang tidak ikut: `.git`, file tersembunyi, `save/`, file proyek editor (`*.rpgproject`, `*.rmmzproject`),
  `.godot/editor`, `.godot/shader_cache`, `export_presets.cfg`, plus pola `exclude` milikmu.
- Godot: `godot_writer` = `auto` (godotpcktool bila ada, selain itu penulis bawaan), `tool`, atau `builtin`.
  Penulis bawaan membuat .pck polos format 1 (Godot 3) atau 2 (Godot 4). Key enkripsi opsional hanya dari
  konfigurasi proyekmu (`encryption_key`, atau `encryption_key_file` yang tidak ikut terkemas) dan hanya lewat
  godotpcktool; nama argumennya diatur `godot_key_flag` (bawaan `--encryption-key`). Bila godotpcktool tidak
  menyebutnya di `--help`, pack berhenti dengan galat, tidak diam-diam tanpa enkripsi.
- Godot dikemas dari file proyek apa adanya (termasuk `.godot/imported`); ini bukan pengganti Export Godot.
- APK: `keystore`, `key_alias`, `keystore_password` (atau `keystore_password_env`). Di aplikasi Android
  ditandatangani apksig bawaan aplikasi (keystore PKCS12, satu sandi); di PC/Termux lewat `apksigner`, sandi
  dikirim lewat variabel lingkungan. `finalize_apk(apk_masuk, apk_keluar, options)` melakukan zipalign +
  tanda tangan ulang untuk file .apk milikmu.
- Modul ini hanya mengemas. Tidak ada fungsi untuk membaca, membuka, atau mendekripsi arsip.

## external_tool_runner.py

Menjalankan program CLI yang kamu sediakan, berdasarkan `profiles/*.toml` yang kamu tulis
(format: `profiles/README.md`). Hanya mencocokkan ekstensi, memanggil subprocess tanpa shell,
menangkap stdout/stderr dan timeout, lalu mengembalikan `Result(ok, exitCode, log, elapsedMs)`. Profil TOML/JSON,
folder bin privat (chmod 755), folder yang diizinkan, dan `workDir` dijelaskan di sana.
Tidak ada logika kriptografi atau parsing format di dalamnya.

## Uji

```
python tests/tes_project_packer.py /tmp/uji_packer
python tests/tes_external_tool_runner.py /tmp/uji_runner
```
Keduanya juga dijalankan oleh `tests/jalankan.py`.
