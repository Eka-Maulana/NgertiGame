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

## Pipeline teks polos, arsip polos, integrasi, text_clean

Paket Python biasa (bisa di-`import`), berjalan di HP lewat Chaquopy (Python 3.11, ikut dikemas ke APK oleh
`android/app/build.gradle.kts`) dan di PC/Termux. Tanpa subprocess/.exe, tanpa pustaka wajib di luar Python standar
(UnityPy opsional; di APK sudah dibundel).

**Batasan:** hanya konten **tidak terenkripsi**. Tidak ada modul kriptografi, tidak ada opsi kunci/AES, tidak ada
pencari kunci atau brute force. Arsip/berkas dengan tanda enkripsi dikembalikan sebagai `ENCRYPTED_UNSUPPORTED`
dan tidak diproses. Konfigurasi integrasi yang memuat nama seperti `key`, `aes`, `secret`, `decrypt` ditolak.

### Susunan

| Berkas | Isi |
|---|---|
| `models.py` | `Status`, `Project`, `TextSource`, `ArchiveSource`, `Segment`, `CheckpointState`, `Result`, `DiffReport` |
| `encoding.py` | deteksi UTF-8/BOM, UTF-16LE/BE, Shift-JIS, CP932, EUC-JP + `preview(path)`; tulis balik dengan encoding asli |
| `token_guard.py` | lindungi `{0}` `%s` `%d` `\n` `\t` `[tag]` bbcode `<b>` `\C[1]` `[[...]]` → placeholder `⟦n⟧`, lalu `restore()` |
| `text_clean/` | lapisan pembersih bersama: aturan per engine (TOML), `field_whitelist/blacklist`, filter kode-vs-teks (`confidence`, `skipped_reason`), strip markup untuk pratinjau, rapikan balasan AI (gema/pipa/pembuka) |
| `formats/` | `TextExtractor` per format: `detect()` → `extract()` → `apply()` |
| `detectors.py` | `detect_project(dir)`, `detect_text_sources(dir)`, `detect_archives(dir)` |
| `extractors.py` | `extract_source()`, `extract_segments(source, out_jsonl, skipped_jsonl=...)`, `extract_project()` |
| `applicators.py` | `apply_translation(source, translated_jsonl, backup_dir=None, dry_run=False)`, `apply_project()` |
| `backup.py` | `.backup/<timestamp>/<rel>` + `manifest.json`, `restore_backup()`, `pristine_path()` |
| `checkpoint.py` | SQLite (`projects`, `files`, `segments`, `translations`, `checkpoints`) + `run_translation()` |
| `translate_stub.py` | `echo_translate_batch` (uji) dan `LLMTranslateStub(send=...)` — penerjemah netral, API dipasang aplikasi |
| `archive_plain/` | `PlainArchiveAdapter`: `can_handle()`, `list_entries()`, `extract()` |
| `integrations/` | `ToolIntegration`: `can_handle()`, `list()`, `extract()` |
| `workspace.py` | `NgertiGame/_game/<id>/` untuk input `.apk/.xapk/.apks`; folder dipakai langsung |
| `preview.py` | `preview_project()` untuk UI (dipanggil `app_api.core_pratinjau`) |

### Format teks polos

| Format | Diambil | Catatan |
|---|---|---|
| RPG Maker MV/MZ `data/*.json` | 401/405 (+101/105), pilihan 102, nama 320/324/325, pembicara MZ, Actors/Classes/Skills/Items/Weapons/Armors/Enemies/States, System | struktur & tata letak JSON editor dijaga; dialog >4 baris dipecah ke kotak baru |
| Ren'Py `.rpy` | dialog `say`, pilihan `menu`, nama berkutip | `.rpyc` tidak pernah dibaca/diubah; `game/tl/`, blok python/init/screen dilewati |
| Twine HTML / `.twee` | baris teks di passage | tujuan tautan & makro `<<...>>` dilindungi; passage script/stylesheet dilewati |
| TyranoScript / KiriKiri `.ks` | dialog, `#nama`, `text=`/`jname=` di glink/button/chara_new | `@`, `;`, `*label`, `[iscript]`, `[macro]` dilewati; id chara tidak diubah |
| Godot `.tscn/.tres` | properti `text`, `tooltip_text`, ... (whitelist) | `res://`, `uid://`, ExtResource dilewati |
| Unity YAML (`.prefab/.asset/.unity`) | `m_Text`, `m_text`, `m_Caption`, ... (whitelist) | `m_Name`, `m_Script`, guid dilewati |
| GameMaker `strings.txt` | baris yang lolos filter | identifier GML/obj_/spr_/path dibuang |
| `.po` `.csv` `.json` `.ini` | msgid/msgstr, kolom sumber CSV, nilai JSON/INI | CSV: kolom `id`/`translation` diisi bila ada; Unreal `.locres` lewat ekspor CSV/PO |

### Alur

```python
from core.detectors import detect_project
from core.extractors import extract_project, extract_source
from core.checkpoint import CheckpointStore, run_translation
from core.translate_stub import LLMTranslateStub
from core.applicators import apply_project

proj = detect_project(game_dir)                      # engine, sumber, arsip, catatan
extract_project(proj, "segs.jsonl", skipped_jsonl="dilewati.jsonl")
with CheckpointStore("_kerja/checkpoint.sqlite") as st:
    pid = st.register_project(proj)
    for s in proj.sources:
        st.load_segments(pid, extract_source(s))
    res = run_translation(st, pid, LLMTranslateStub(send=kirim_ke_ai), out_jsonl="tl.jsonl")
    # res.status == PAUSED_QUOTA bila kuota habis: panggil lagi nanti = "Lanjutkan dari posisi terakhir"
reports = apply_project(proj, "tl.jsonl", dry_run=True)    # pratinjau diff, tidak menulis
reports = apply_project(proj, "tl.jsonl")                  # cadangan .backup/<timestamp>/, tulis atomik, verifikasi
```

`translate_batch(list[Segment]) -> list[str]` menerjemahkan `segment.masked` dan wajib mempertahankan `⟦n⟧`.
Ia boleh melempar `QuotaExhausted`; posisi (`last_file`, `last_offset`, `segment_hash`) tersimpan.

Penerapan selalu memakai **salinan asli** di `.backup` (sesi tertua) sebagai dasar, jadi menerapkan ulang setelah
terjemahan bertambah tidak menumpuk terjemahan dan kunci segmen tetap sama. `restore_backup(<folder sesi>)`
mengembalikan file sesi itu.

### Aturan per engine (`text_clean`)

Bawaan ada di `text_clean/default_rules.py`. Pengguna bisa menimpa dengan `<akar NgertiGame>/rules/<engine>.toml`
(`export_rules()` menulis templatnya). Kunci: `field_whitelist`, `field_blacklist`, `protect`, `strip`, `reject`,
`min_confidence`, `source_priority`. Daftar `protect/strip/reject/field_blacklist` digabung dengan bawaan.

String yang ditolak tetap bisa dilihat: `extract_segments(..., skipped_jsonl=...)` atau
`preview_project(dir, include_candidates=True)` (alasan: `path`, `guid_hash`, `identifier`, `kode`,
`simbol_angka`, `field_blacklist`, `field_tidak_di_whitelist`, `aturan_reject:...`). Kandidat itu tidak ditulis balik
kecuali `apply_translation(..., options={"allow_candidates": True})`.

### Arsip polos & integrasi

- `archive_plain`: Ren'Py `.rpa` (2.0/3.0/3.2), KiriKiri `.xp3` (tanpa filter; flag protected, tabel nama ter-hash,
  atau checksum tak cocok = `ENCRYPTED_UNSUPPORTED`), Godot `.pck` v1–v3 (juga tertanam di .exe), `.asar`,
  ZIP/APK/XAPK/APKS/OBB. Nama entri berbahaya (`../`) ditolak.
- `integrations`: Unity (UnityPy; flag enkripsi bundle dicek dari header sebelum UnityPy dipanggil, tanpa kunci),
  Unreal (parser `.pak` v1–v11 dan `.locres` sendiri, ekspor/impor CSV/PO), Godot (parser `.pck`), Ren'Py (parser
  `.rpa`), GameMaker (chunk FORM/GEN8/STRG). Dependensi tidak ada → `DEPENDENCY_MISSING`.
  Konfigurasi: `<akar>/integrations.json` atau env `NGERTIGAME_INTEGRATIONS`.

### Uji

```
python -m unittest discover -s tests/core -t .
```

Semua fixture dibuat sendiri oleh `tests/core/fixtures.py` (tidak ada data game asli). Juga dijalankan oleh
`tests/jalankan.py`.
