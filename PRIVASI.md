# Privasi

One Click Translate **tidak punya server sendiri**, tidak memakai iklan, pelacak, atau analitik, dan tidak membuat akun pengguna. Semua pekerjaan disimpan di HP atau komputermu sendiri.

## Data yang dikirim ke luar, dan ke mana

| Dikirim | Ke | Kapan |
|---|---|---|
| Potongan teks game + ringkasan cerita, istilah, dan profil tokoh (sebagai konteks) | Penyedia AI yang **kamu pilih dan isi API key-nya**: Google Gemini, Groq, OpenRouter, atau penyedia lain yang kamu tambahkan (mis. OpenAI, Anthropic, Mistral, DeepSeek, Cerebras, xAI) | Saat menerjemahkan, membuat ringkasan/istilah, atau memakai tombol ✨ AI di editor |
| Gambar dari game | Google Gemini (Vision) | Hanya saat memakai **Terjemahkan tulisan di gambar** |
| Potongan teks game | Google Translate / DeepL | Hanya bila kamu mengaktifkan mesin non-AI atau memakai tombol 🌐 di editor |
| Permintaan cek versi (tanpa data pribadi) | GitHub (`api.github.com`) | Saat memeriksa pembaruan aplikasi |

Data yang dikirim ke penyedia AI atau mesin terjemahan tunduk pada kebijakan privasi penyedia tersebut. Beberapa layanan gratis bisa memakai data masukan untuk melatih model. Baca ketentuan penyedia yang kamu pakai.

## Data yang disimpan di perangkatmu

- **API key** disimpan di `pengaturan.json` di folder kerja. Key hanya dikirim ke penyedia miliknya sendiri.
- Hasil kerja (teks, terjemahan, kamus, istilah, cadangan game asli) ada di folder `_kerja/`.
- Menghapus aplikasi atau folder kerja menghapus semua data ini.

## Kirim log

**Pengaturan › Kirim log** membuat ZIP berisi info HP & versi aplikasi, pengaturan, dan catatan error. API key di dalamnya **disensor**, termasuk key yang terselip di teks log. ZIP ini tidak terkirim otomatis; kamu sendiri yang memilih mau membagikannya ke mana.

## Edit dari PC

Server kecil yang menyala lewat **Edit dari PC** hanya bisa diakses di jaringan Wi-Fi yang sama dan wajib memakai kode acak di alamatnya. Server ini tidak terhubung ke internet. Matikan server setelah selesai.

## Izin aplikasi Android

- **Akses penyimpanan**: membaca dan menulis folder game yang kamu pilih.
- **Internet**: menghubungi penyedia AI dan GitHub (cek pembaruan).
- **Notifikasi, layanan latar depan, wake lock, status Wi-Fi**: proses panjang tetap berjalan dan kemajuannya tampil saat layar mati.
- **Pasang aplikasi**: memasang pembaruan aplikasi atau APK game hasil terjemahan, hanya saat kamu menekan tombol pasang.

Pertanyaan soal privasi bisa diajukan lewat [Issues](https://github.com/Eka-Maulana/One-Click-Translate/issues).
