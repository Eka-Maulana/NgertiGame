# Profil tool eksternal

`core/external_tool_runner.py` menjalankan program CLI yang kamu sediakan sendiri. Setiap profil (`.toml`
atau `.json`) yang kamu tulis menjelaskan satu program. Repo ini **tidak** menyertakan profil siap pakai
maupun biner program apa pun. `external_tool_contoh.toml.example` hanya contoh skema fiktif; berakhiran
`.example` supaya tidak ikut dimuat.

| Kunci | Wajib | Isi |
|---|---|---|
| `name` | ya | Nama unik profil |
| `category` | tidak | Kelompok bebas (bawaan `"general"`) |
| `executablePath` (atau `executable`) | ya | Path program, atau nama program di folder bin privat / PATH |
| `argsTemplate` (atau `args_template`) | ya | Daftar argumen; `{input}` wajib ada, `{output}` opsional |
| `extensions` | ya | Ekstensi yang cocok, mis. `[".abc"]`, atau `["*"]` untuk semua file |
| `timeoutSec` (atau `timeout_sec`) | tidak | Batas waktu dalam detik (bawaan 300) |
| `workDir` (atau `work_dir`) | tidak | Folder kerja program; relatif terhadap folder profil |
| `outputExtension` | tidak | Ekstensi `{output}` bila path keluaran tidak diberikan (mode folder) |

Runner memanggil program tanpa shell (daftar argumen apa adanya), memberi path absolut untuk
`{input}`/`{output}`, menangkap stdout/stderr, dan mengembalikan `Result(ok, exitCode, log, elapsedMs)`
dengan `status` `ok`, `failed`, `timeout`, `not_found`, `not_allowed`, `not_executable`, atau `error`.
Runner tidak membaca atau mengolah isi file.

## Di Android

- Folder bin privat bawaan: `<folder files aplikasi>/bin`. Biner di sana yang belum bisa dijalankan
  di-`chmod 755` otomatis. Biner di luar folder bin privat hanya dijalankan bila foldernya kamu izinkan
  (`RunnerConfig.allowed_dirs`); folder library native aplikasi sudah diizinkan.
- Android 10 ke atas menolak menjalankan biner dari folder data aplikasi yang bisa ditulisi (aplikasi ini
  menargetkan Android 15). Bila itu terjadi, runner mengembalikan `status="error"` dengan penjelasannya.
  Biner yang dibawa di dalam APK (folder library native, nama `lib*.so`) bisa dijalankan.

```
python -m core.external_tool_runner --list
python -m core.external_tool_runner --profile nama_profil --input berkas.abc --output hasil.xyz
python -m core.external_tool_runner --profile nama_profil --input folder/ --output-dir hasil/ --bin-dir ~/bin
```
