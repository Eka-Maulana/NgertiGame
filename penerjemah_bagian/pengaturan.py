# Bagian dari penerjemah.py (pengaturan). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
# ==========================================================
# PENGATURAN
# ==========================================================
DEFAULT = {
    "gemini_keys": [],            # boleh banyak (akun berbeda = kuota terpisah)
    "groq_keys": [],
    "openrouter_keys": [],
    "penyedia_utama": "gemini",   # "gemini" | "groq" | "openrouter"
    "openrouter_gratis": True,    # OpenRouter: hanya model gratis (akhiran :free)
    "unity_slot_bahasa": "",      # game Unity berbahasa banyak: slot bahasa yang ditulisi terjemahan ("" = slot bahasa sumber)
    "bahasa_sumber": "otomatis",  # "otomatis" | "Jepang" | "Inggris" | "Spanyol" | "Korea" | "Mandarin" | "Rusia" | "Indonesia" (poles saja)
    "bahasa_tujuan": "Indonesia",  # "Indonesia" | "Inggris"
    "saring_bahasa": False,       # True = hanya terjemahkan bahasa_sumber; teks bahasa lain dibiarkan apa adanya
    "konfirmasi_mulai": True,     # tampilkan perkiraan pemakaian + tawaran uji 30 baris sebelum menerjemahkan
    "pakai_kamus": True,          # pakai ulang terjemahan yang sama persis (hemat AI)
    "kamus_global": True,         # bagikan teks pendek (menu/istilah) antar game
    "pekerja": 0,                 # request paralel; 0 = otomatis (3 per API key, maks 16)
    "hemat_daya": True,           # Android: kurangi pekerja saat baterai <= 20% (tidak dicas) atau HP panas (>= 42 C)
    "maks_karakter_batch": 6500,
    "maks_baris_batch": 50,       # 75 -> 50: lebih jarang ID tertukar/terlewat, permintaan tetap hemat
    "jumlah_konteks": 6,          # baris sebelumnya yang ikut dikirim sebagai konteks
    "rapikan_paragraf": True,     # RPG Maker: baris-baris satu dialog disatukan lalu diisi penuh sampai batas lebar sebelum pindah baris
    "faktor_px": 0.97,           # mode piksel (kotak dibaca dari file game): batas dikali faktor ini sebagai sisa aman
    "faktor_lebar": 0.8,         # mode otomatis: lebar batas = lebar baris asli x faktor ini (huruf Latin biasanya lebih lebar dari kolom kanji; turunkan bila teks masih melebar)
    "mode_bungkus": "otomatis",   # RPG Maker: "otomatis" (lebar dari teks asli game) | "tetap" | "mati"
    "lebar_bungkus": 44,          # dipakai bila mode_bungkus = "tetap" (kolom; huruf kanji/kana dihitung 2)
    "lebar_jenis": {"dialog": 0, "deskripsi": 0, "pesan": 0},  # RPG Maker: lebar per jenis teks (kolom, kanji = 2); 0 = ikut aturan biasa
    "maks_baris_kotak": 4,        # RPG Maker: maks baris per kotak dialog (kelebihan dipecah ke kotak baru)
    "buat_patch_xp3": True,       # KiriKiri: selain file .ks lepas, buat juga patch.xp3
    "rgss_mesin": "python",   # RPG Maker XP/VX/VX Ace: "python" (bawaan, tanpa Ruby) atau "ruby" (skrip Ruby lama, perlu pkg install ruby)
    "rgss_skrip_teks": False,  # RPG Maker VX/Ace/XP: ikut ambil teks Jepang di Comment (108) dan string di Script (355) pada event
    "analisis_awal": "tanya",  # ringkasan cerita + tokoh sebelum menerjemahkan: tanya (tunjukkan, boleh diedit) | otomatis | mati (pakai glosarium biasa)
    "ekstrak_tinjau": True,   # teks berisiko (komentar/script/plugin) diekstrak ke tinjau.json untuk disetujui dulu (boleh: true) sebelum diterjemahkan & disuntik
    "aturan_nama": "romaji",  # nama diri tidak diartikan; nama Jepang ditulis Romaji (alfabet Latin umum): romaji | bebas
    "pertahankan_sapaan": True,  # sapaan Jepang setelah nama dipertahankan: Sakura-chan, Tanaka-senpai (False = Kak/Pak/Bu)
    "lanjut_otomatis": True,      # aplikasi Android: kuota AI habis -> terjemahan dilanjutkan sendiri setelah kuota pulih
    "gambar_ukuran": "pad",  # gambar pengganti beda ukuran dari asli: pad (rasio tetap, bingkai transparan) | crop | resize/paksa (bisa melar) | otomatis (hanya bila rasio sama) | mati
    "mode_terjemahan": "seimbang",  # cepat | seimbang | teliti | hemat: mengatur gerbang, mesin, Gemini Batch & cek sekaligus
    "cek_kualitas": "otomatis",   # proses 2 setelah Terjemahkan: pengecek AI berbukti per bab, hanya baris salah diulang | mati
    "kuota_habis": "pindah",      # semua key model utama habis: pindah = model terdekat berikutnya | tunggu = berhenti, lanjut setelah pulih
    "satu_model": True,           # model yang sama di semua key dipakai dulu (gaya terjemahan tidak berganti-ganti)
    "rantai_berurutan": True,     # tiap pekerja mengerjakan satu potongan cerita bersambung, batch demi batch
    "suhu_terjemah": 0.15,
    "maks_kalimat_mirip": 5,      # contoh kalimat mirip per batch (hanya dari game ini)
    "cek_pilih": True,            # cek kualitas selektif: pengecek hanya membaca baris curiga + konteksnya (Teliti: semua)
    "cek_selaras": True,          # tolak & ulang terjemahan yang panjangnya jauh beda / tanya hilang / istilah wajib hilang
    "mode_hemat_batch": False,    # Gemini Batch API: semua permintaan dikirim sekaligus, biaya ±50%, hasil diambil belakangan (s/d 24 jam)
    "istilah_naskah": True,       # nama tempat/kelompok/benda yang berulang di naskah dieja sekali lalu dikunci (1 request)
    "mode_mesin": "ai",           # ai | cadangan (sisa yang gagal/kuota habis diisi Google/DeepL) | campur (teks pendek menu/item lewat Google/DeepL)
    "mesin_bantu": "google",      # mesin non-AI: google (gratis, eksperimental) | google_resmi (key) | deepl (key)
    "deepl_key": "",
    "google_key": "",
    "mesin_batas_harian": {},     # {"google": 150000, ...} karakter per hari; kosong = bawaan
    "tombol_mesin": True,         # editor: tampilkan tombol 🌐 terjemah mesin per baris
    "penyedia_lain": [],          # penyedia kompatibel OpenAI: [{"nama":"openrouter","base":"https://openrouter.ai/api/v1","keys":["..."],"models":["..."]}]
    "fase_jeda": [0, 1.5, 3, 6, 12, 25], # jeda tambahan PER key+model; naik tiap kena limit, turun cepat bila lancar
    "jeda_min": 0.3,              # jarak minimum antar awal request (semua pekerja)
    "paralel_model": 2,           # request bersamaan per key+model (jarak antar awal request tetap dijaga)
    "tunggu_utama": 10,           # detik; penyedia utama sibuk/menjaga jarak sebentar -> ditunggu, bukan pindah ke penyedia lain
    "jeda_dasar_lain": 2.0,  # jarak minimum antar awal request (semua pekerja)
    "maks_tunggu": 1200,          # detik menunggu bila semua kombinasi cooldown, lalu berhenti (progres aman)
    "simpan_tiap": 15,            # detik; simpan hasil (folder teks/) berkala (bukan tiap batch) agar tidak lambat di HP
    "db_mode": "aman",        # RPG Maker database & System: "aman" (nama/istilah yang dipakai script/plugin ditahan) | "dialog" (hanya event) | "semua"
    "rgss_lewati": [],            # RPG Maker (semua versi): file data yang tidak disentuh sama sekali (boleh pola: map*)
    "riwayat_maks": 5,            # jumlah titik pulih Inject yang disimpan (game dalam kemasan besar: maks 2)
    "gunakan_rust_core": True,    # pakai pustaka inti Rust (ngerti_core) bila ada: XOR/RGSS/Unity/zstd/glosarium lebih cepat
    "unity_pindai_biner": True,   # Unity: pindai string di MonoBehaviour tanpa typetree (data skrip mentah)
    "unity_mono_kode": True,           # Unity Mono: ambil string di kode C# (heap #US Assembly-CSharp*.dll)
    "unity_mono_blok_baru": True,      # Mono: terjemahan lebih panjang dari asli ditaruh di blok metadata baru
    "unity_il2cpp_kata_pendek": True,  # teks di kode (IL2CPP & Mono): ambil juga kata UI satu kata (OK, Cancel, Shop)
    "unity_ui_toolkit": True,          # Unity UI Toolkit: teks di UXML/USS (file lepas, TextAsset, VisualTreeAsset)
    "unity_deteksi_xor": True,         # Unity: buka metadata IL2CPP / bundle yang di-XOR kunci 1..4 byte (di memori saja)
    "unity_pilah_lokal": True,         # Unity: field yang namanya tidak dikenal dinilai dari semua isinya (tanpa AI)
    "unity_pindai_bernama": True,      # Unity Mono: MonoBehaviour tanpa typetree dibaca per nama field dari DLL
    "unity_ukuran_sama": True,          # Unity: bundle hasil Inject dibuat berukuran sama persis dengan aslinya
    "pencatat_log": True,               # APK hasil: game menulis log crash/macet ke Download/NgertiGame sendiri
    "jaga_otomatis": True,              # Terjemahkan otomatis: perbaiki mutu & periksa bentuk sendiri, lalu ringkasan
    "saring_pengenal": True,            # nama variabel/path/kunci (UI/BacklogUI, bg_01, playerName) tidak pernah diterjemahkan
    "unity_inject_hemat_memori": True,  # Unity: bundle besar diinject per file serial (hindari MemoryError di HP)
    "unity_hemat_memori_mb": 48,        # ukuran bundle (MB) mulai memakai cara hemat memori
    "unity_addressables_crc": True,    # Unity: nolkan CRC bundle di katalog Addressables (.json/.bin) saat bundle diubah
    "unity_cek_glyph_tmp": True,       # Unity: laporkan huruf terjemahan yang tidak ada di font TextMeshPro (tidak memblokir)
    "unity_force_text": True,          # Unity: .prefab/.unity/.asset berformat teks YAML (ForceText), tanpa PyYAML
    "unity_lewati_bundle_tanpa_teks": True,  # Unity: bundle yang hanya berisi gambar/suara/video/shader/mesh tidak dibuka
    "cek_geser": True,            # tandai/ulang terjemahan yang bergeser ke kotak sebelah (batch AI & Cek mutu)
    "hapus_bak_lama": True,       # Bersihkan file sementara: hapus juga cadangan .bak dari game yang lama tidak dipakai
    "bak_lama_hari": 14,          # ... yang sudah sekian hari tidak dipakai (cadangannya pun setua itu)
    "poles_baris_manual": False,  # Poles: ikut memoles baris yang sudah kamu betulkan sendiri (sumber manual)
    "unity_baca_per_bagian": True,  # Unity: bundle yang lebih besar dari memori HP dibaca per file aset di dalamnya
    "cek_kotak": True,
    "mesin_saat_tolak": True,     # semua mode: kalimat yang ditolak SEMUA model AI diisi Google/DeepL (ditandai 'mesin')
    "batch_sensitif": 8,          # sesudah ada penolakan, batch di adegan yang sama dikirim sekecil ini
    "qc_persingkat": True,        # QC terjemahan juga mempersingkat dialog yang tidak muat di kotak            # tandai dialog yang tidak muat di kotak (engine tanpa pemecah halaman)
    "toleransi_kotak": 1.15,      # kelonggaran terhadap dialog asli terpanjang game sebelum dianggap tidak muat
    "kag_pisah_bawaan": "[p][er]",  # KiriKiri KAG: pemisah halaman bila skrip game tidak memakai [p][cm]/[p][er] ("" = tidak dipecah)
    "asisten_mode": "otomatis",  # Asisten perbaikan (engine sulit): otomatis (coba resep aman sendiri) / beritahu / mati
    "asisten_ikon": "catatan",   # ikon mengambang asisten: selalu / catatan (hanya saat ada catatan) / mati
    "asisten_ai": True,          # Asisten: tanya AI (satu permintaan per game) hanya untuk teks yang meragukan; hasilnya tetap diuji
    "asisten_batas_pindai": 12,  # Asisten: detik paling lama untuk membaca cara penulisan skrip game
    "asisten_batas_detik": 150,  # Asisten: detik paling lama untuk menguji resep di salinan kecil
    "asisten_maks_coba": 2,      # resep aman yang dicoba otomatis per Ambil teks (tiap coba membaca ulang bundle yang gagal)
    "unity_paksa_per_bagian": False,  # resep Asisten: bundle Unity besar (>128 MB) selalu dibaca per bagian
    "unity_field_tambahan": [],   # resep Asisten: nama field MonoBehaviour tambahan yang berisi kalimat (seperti allow_field)
    "unity_cek_memori": True,    # Unity: bundle yang jelas melebihi memori HP saat ini dilewati (dilaporkan), proses tidak tertutup
    "unity_cache_baca": True,    # Unity: hasil baca bundle disimpan (_cache_unity); Ambil teks ulang melewati bundle yang tidak berubah
    "unity_webgl_brotli": True,        # Unity WebGL: .unityweb Brotli dibuka/dikemas lewat inti Rust
    "unity_streaming_assets": True,    # Unity: file teks di StreamingAssets (.json/.csv/.xml/.txt/.bytes/...), encoding dipertahankan
    "godot_semua_bahasa": True,        # Godot: tabel terjemahan bahasa lain ikut diisi (game ikut bahasa HP / pilihan bahasa)
    "unity_teks_kode": True,      # Unity IL2CPP: ambil kalimat dari string literal global-metadata.dat (teks di kode)
    "ai_pilah": True,             # Unity & Godot: AI menilai per jalur field mana kalimat & mana kode (dua penilai, ragu = lewati)
    "ai_pilah_yakin": 80,         # AI pilah: batas yakin (0-100) penilai pertama sebelum minta pendapat model kedua
    "verifikasi_pasca_kompilasi": True,  # cek APK hasil (perataan .so/arsc, tanda tangan) setelah dibuat
    "batas_ruang_kosong_gb": 2.0,  # peringatan bila sisa ruang setelah proses besar di bawah angka ini (GB)
    "auto_arsip_proyek_hari": 30,  # proyek tidak disentuh lebih dari N hari dengan progres < 10% = terbengkalai
    "kecualikan_tileset_kompresi": True,  # Kompres: tileset/karakter/system hanya lossless (cegah garis hitam antar-tile)
    "fix_garis_hitam_webview": True,  # APK dari game PC: sisipkan OCG_TILE_FIX (PIXI ROUND_PIXELS/NEAREST)
    "mode_render_apk": "tajam",   # tajam (pixel-art, tanpa garis) | halus (ilustrasi HD)
    "apk_mode_layar": "normal",   # normal (rasio asli) | stretch (penuh satu layar)
    "apk_mode_kontrol": "gamepad",  # gamepad | touchscreen | mati  (RPG Maker MV/MZ)
    "apk_tipe_pad": "dpad",       # dpad | dpad8 | analog
    "apk_preset_pad": "xbox",     # tata letak tombol gamepad: xbox | ps | switch | retro | klasik (A, B, LARI)
    "apk_opasitas_pad": 45,       # transparansi bawaan gamepad (persen: 30 | 45 | 60 | 80); pemain bisa mengubahnya di game
    "uji_pad": "tampil",          # Uji main MV/MZ: gamepad tampil | sembunyi (bisa dimunculkan) | mati
    "apk_cheat": False,           # APK RPG Maker: isi cheat di menu game (ikut menyalakan menu game)
    "apk_menu_ringan": False,     # APK MV/MZ/Tyrano: menu game (buka galeri, +gold, FPS) di balik tombol kecil
    "apk_menu_fps_tampil": False, # menu ringan: angka FPS tampil sejak awal
    "apk_lancar": "otomatis",     # APK hasil porting: mode lancar "otomatis" | "hemat" | "penuh" | "mati" (bagian lancar_apk)
    "apk_menu_fps_batas": 0,      # menu ringan MV/MZ: batas FPS awal (0 = ikut layar | 60 | 30)
    "apk_menu_galeri_switch": "", # menu ringan MV/MZ: nomor switch galeri manual (mis. "21-40,55"); kosong = deteksi nama switch
    "teks_font": "asli",          # Uji main (dan APK bila apk_teks_jelas): asli | sans (font sistem) | piksel (Pixelify Sans)
    "teks_ukuran": 100,           # Uji main/APK MV/MZ: ukuran teks dalam persen (100 | 110 | 125 | 150)
    "teks_garis": "asli",         # Uji main/APK: garis tepi teks asli | tebal
    "apk_teks_jelas": False,      # pakai pilihan teks di atas juga di APK dari game PC
    "apk_tanda_v1": False,        # tanda tangan v1 (JAR) hanya untuk Android 5/6; v2+v3 selalu dibuat
    "qa_sebelum_inject": True,    # audit QA lokal + pulihkan \\N[x] rusak sebelum Inject (laporan_qa.json)
    "atlas_otomatis": True,       # gambar atlas/sprite sheet dipotong per sprite sebelum dibaca AI (lebih akurat)
    "video_hardware": True,       # kompres video MP4 dengan enkoder H.264 perangkat keras HP (MediaCodec) bila ada
    "kompres_hemat": False,       # mode hemat daya kompres: 1 proses, ffmpeg 1 thread, jeda 1 detik tiap file
    "kompres_mode": "cepat",      # cepat = semua gambar + audio/video yang boros saja | lengkap = semuanya
    "kompres_saat_cas": False,    # kompres menunggu sampai HP dicas dan tidak panas
    "video_tinggi_maks": 0,       # kecilkan resolusi video ke tinggi ini saat kompres (0 = resolusi asli)
    "area_kerja_internal": True,  # Android: berkas sementara (kompres, kemas APK) dikerjakan di cacheDir lalu dipindah
    "kompres_webp": True,         # MV/MZ/Tyrano: gambar > 150 KB disimpan WebP lossy (nama berkas tetap)
    "openrouter_tanpa_log": True, # OpenRouter: hanya provider yang tidak menyimpan/melatih data (data_collection: deny)
    "gerbang_batch": "longgar",   # longgar = batch paralel, berhenti bila format balasan rusak beruntun | ketat = batch
                                  # pertama diuji sendirian, bila lolos cek format + kode sisanya paralel kecil | mati
    "gerbang_gagal_beruntun": 4,  # mode longgar: berapa batch beruntun berformat rusak sebelum berhenti (fail-fast)
    "batas_mirip": 0.85,          # kamus: kalimat MIRIP (>= batas ini) dikirim ke AI sebagai referensi
    "batas_ui": True,             # RPG Maker: teks menu/nama yang terjemahannya terlalu lebar dikembalikan ke asli
    "toleransi_ui": 1.3,          # batas lebar UI = lebar teks asli x angka ini (minimal 8/10/14 kolom per jenis)
    "tingkat_kompres": "sedang",  # Kompres untuk Android: ringan | sedang (85%) | kuat (75%)
    "format_balasan": "otomatis",  # otomatis = minta balasan JSON terstruktur bila model mendukung | baris = 'ID|teks' saja
    "sertakan_js": True,          # RPG Maker MV/MZ: ikut ekstrak teks di plugins.js & js/plugins/*.js
    "model_gemini": ["gemini-3.8-flash", "gemini-3.6-flash", "gemini-3.5-flash-lite", "gemini-3.1-flash-lite",
                     "gemini-3-flash-preview", "gemini-2.5-flash-lite", "gemini-2.5-flash", "gemma-4-31b-it",
                     "gemma-4-26b-a4b-it"],
    "model_groq": ["openai/gpt-oss-120b", "qwen/qwen3.8-27b", "llama-3.3-70b-versatile", "openai/gpt-oss-20b",
                   "minimaxai/minimax-m2.7", "meta-models/muse-spark-open", "llama-3.1-8b-instant"],
    # OpenRouter: urutan pilihan; daftar model gratis yang aktif diambil otomatis dari openrouter.ai/api/v1/models
    "model_openrouter": ["qwen/qwen3.8-27b:free", "google/gemma-4-31b-it:free", "nvidia/nemotron-3-ultra-550b-a55b:free",
                         "nvidia/nemotron-3-super-120b-a12b:free", "google/gemma-4-26b-a4b-it:free",
                         "thinkingmachines/inkling:free"],
}
SET = {}


# Model yang sudah dimatikan/tidak gratis lagi (dicek Des 2026). Daftar model tersimpan yang isinya hanya model
# bawaan lama diganti daftar bawaan baru; daftar yang diubah pengguna hanya dibuang model matinya.
MODEL_USANG = {
    "gemini-4-hydrogen", "gemini-3.1-flash-lite-preview", "gemini-2.0-flash", "gemini-2.0-flash-lite",
    "gemini-1.5-flash", "gemini-1.5-flash-8b",
    "qwen/qwen3-32b", "meta-llama/llama-4-maverick-17b-128e-instruct", "meta-llama/llama-4-scout-17b-16e-instruct",
    "moonshotai/kimi-k2-instruct", "moonshotai/kimi-k2-instruct-0905", "qwen/qwen3.6-27b",
    "deepseek/deepseek-chat-v3.1:free", "deepseek/deepseek-chat-v3-0324:free", "qwen/qwen3-235b-a22b:free",
    "openai/gpt-oss-120b:free", "meta-llama/llama-3.3-70b-instruct:free", "google/gemma-3-27b-it:free",
    "mistralai/mistral-small-3.2-24b-instruct:free", "openai/gpt-oss-20b:free",
}
GANTI_MODEL_ID = {"@cf/google/gemma-sea-lion-v4-27b-it": "@cf/aisingapore/gemma-sea-lion-v4-27b-it"}


def perbarui_daftar_model(st):
    """Bersihkan model usang dari pengaturan tersimpan. Hasil: True bila ada yang berubah."""
    ubah = False
    for kunci in ("model_gemini", "model_groq", "model_openrouter"):
        lama = [str(m) for m in (st.get(kunci) or [])]
        baru_bawaan = DEFAULT[kunci]
        if lama and all(m in MODEL_USANG or m in baru_bawaan for m in lama):
            baru = list(baru_bawaan)                      # daftar bawaan lama -> bawaan baru
        else:
            baru = [m for m in lama if m not in MODEL_USANG] or list(baru_bawaan)
        if baru != lama:
            st[kunci] = baru
            ubah = True
    for pv in st.get("penyedia_lain") or []:
        if not isinstance(pv, dict):
            continue
        for k in ("model", "models"):
            v = pv.get(k)
            if isinstance(v, str) and any(a in v for a in GANTI_MODEL_ID):
                for a, b in GANTI_MODEL_ID.items():
                    v = v.replace(a, b)
                pv[k] = v
                ubah = True
            elif isinstance(v, list) and any(m in GANTI_MODEL_ID for m in v):
                pv[k] = [GANTI_MODEL_ID.get(m, m) for m in v]
                ubah = True
    return ubah


# ---------- Mode terjemahan: satu pilihan yang mengatur setelan yang saling terkait, jadi tidak pernah bentrok ----------
MODE_TL = {
    "cepat": {"gerbang_batch": "longgar", "mode_mesin": "ai", "mode_hemat_batch": False, "cek_kualitas": "mati",
              "pengecek_awal": False, "cek_pilih": False},
    "seimbang": {"gerbang_batch": "longgar", "mode_mesin": "cadangan", "mode_hemat_batch": False,
                 "cek_kualitas": "otomatis", "pengecek_awal": True, "cek_pilih": True},
    "teliti": {"gerbang_batch": "ketat", "mode_mesin": "ai", "mode_hemat_batch": False, "cek_kualitas": "otomatis",
               "pengecek_awal": True, "cek_pilih": False},
    "hemat": {"gerbang_batch": "longgar", "mode_mesin": "campur", "mode_hemat_batch": True, "cek_kualitas": "otomatis",
              "pengecek_awal": True, "cek_pilih": True},
}
KET_MODE_TL = {
    "cepat": "Hanya AI, tanpa uji awal dan tanpa cek kualitas. Untuk mencoba game dengan cepat.",
    "seimbang": "Dialog diterjemahkan AI dengan konteks. Menu, nama item, dan teks sistem pendek lewat Google/DeepL "
                "dengan istilah dilindungi. Lalu cek kualitas selektif: hasil mesin & baris curiga dibaca pengecek AI.",
    "teliti": "Semua teks lewat AI dengan gerbang Ketat, lalu semua dialog dicek. Tanpa Google/DeepL. Paling teliti, "
              "paling boros kuota.",
    "hemat": "Dengan key Gemini yang mendukung Batch: semua teks lewat Gemini Batch (biaya ±50%) dalam beberapa "
             "gelombang agar konteks tetap terbawa, lalu dicek; hasil bisa baru siap beberapa jam. Tanpa Batch: menu/item "
             "pendek lewat Google/DeepL, dialog tetap AI.",
}
NAMA_MODE_TL = {"cepat": "Cepat", "seimbang": "Seimbang", "teliti": "Teliti", "hemat": "Hemat kuota"}
# yang boleh diubah sendiri di bagian Lanjutan (label mode jadi "(diubah)"); sisanya selalu ikut mode
LANJUTAN_TL = ("gerbang_batch", "cek_kualitas")


def tebak_mode_tl(lama):
    """Pengaturan versi lama (tanpa mode_terjemahan) -> mode terdekat."""
    if lama.get("mode_hemat_batch") or lama.get("mode_mesin") == "campur":
        return "hemat"
    if str(lama.get("cek_kualitas", "otomatis")).lower() == "mati":
        return "cepat"
    if lama.get("gerbang_batch") == "ketat" and lama.get("mode_mesin", "ai") == "ai":
        return "teliti"
    return "seimbang"


def terapkan_mode_tl(mode):
    """Pilih mode: semua setelan terkait diisi sesuai mode (isian Lanjutan ikut dikembalikan)."""
    if mode not in MODE_TL:
        raise ValueError("Mode terjemahan tidak dikenal.")
    SET["mode_terjemahan"] = mode
    SET.update(MODE_TL[mode])


def mode_tl_info():
    mode = SET.get("mode_terjemahan") if SET.get("mode_terjemahan") in MODE_TL else "seimbang"
    pre = MODE_TL[mode]
    diubah = [k for k in LANJUTAN_TL if str(SET.get(k)) != str(pre[k])]
    return {"mode": mode, "nama": NAMA_MODE_TL[mode] + (" (diubah)" if diubah else ""), "diubah": diubah,
            "gerbang": SET.get("gerbang_batch", pre["gerbang_batch"]),
            "cek": str(SET.get("cek_kualitas", "otomatis")).lower() != "mati"}


def muat_pengaturan():
    global SET
    SET = json.loads(json.dumps(DEFAULT))
    mentah = {}
    if os.path.exists(FILE_SET):
        try:
            with open(FILE_SET, encoding="utf-8") as f:
                mentah = json.load(f)
                SET.update(mentah)
        except Exception as e:
            print(f"[Peringatan] pengaturan.json rusak ({e}), memakai bawaan.")
    if "mode_terjemahan" not in mentah:          # pertama kali / versi lama: pindah ke mode terdekat
        terapkan_mode_tl(tebak_mode_tl(mentah))
        if mentah:
            simpan_json(FILE_SET, SET)
    else:                                        # setelan yang dikunci mode selalu ikut mode (bukan Lanjutan)
        m = SET["mode_terjemahan"] if SET["mode_terjemahan"] in MODE_TL else "seimbang"
        SET["mode_terjemahan"] = m
        for k, v in MODE_TL[m].items():
            if k not in LANJUTAN_TL:
                SET[k] = v
    if os.path.exists(FILE_SET) and perbarui_daftar_model(SET):
        print("[Info] Daftar model diperbarui: model yang sudah dimatikan atau tidak gratis lagi dibuang.")
        simpan_json(FILE_SET, SET)
    if SET.get("db_mode") in ("lewati", "nama"):       # pengaturan versi lama -> mode aman per kolom
        print(f"[Info] db_mode '{SET['db_mode']}' diganti 'aman': deskripsi & pesan diterjemahkan, nama yang dipakai "
              "script/plugin ditahan otomatis. Ubah di Pengaturan 17 bila perlu.")
        SET["db_mode"] = "aman"
        if [str(x).lower() for x in SET.get("rgss_lewati", [])] == ["system"]:
            SET["rgss_lewati"] = []
        simpan_json(FILE_SET, SET)
    for jenis in ("gemini_keys", "groq_keys", "openrouter_keys"):   # buang isian yang jelas bukan key (mis. "1")
        bersih = []                       # + buang karakter tak terlihat yang ikut tersalin (mis. U+200E, spasi lebar nol)
        for k in SET.get(jenis, []):
            k = bersihkan_key(k)
            if len(k) >= 20 and k not in bersih:
                bersih.append(k)
        if bersih != SET.get(jenis, []):
            SET[jenis] = bersih
            simpan_json(FILE_SET, SET)
    if not SET["gemini_keys"]:
        SET["gemini_keys"] = [bersihkan_key(v) for k, v in sorted(os.environ.items()) if k.startswith("GEMINI_API_KEY") and v.strip()]
    if not SET["groq_keys"]:
        SET["groq_keys"] = [bersihkan_key(v) for k, v in sorted(os.environ.items()) if k.startswith("GROQ_API_KEY") and v.strip()]
    if not SET.get("openrouter_keys"):
        SET["openrouter_keys"] = [bersihkan_key(v) for k, v in sorted(os.environ.items()) if k.startswith("OPENROUTER_API_KEY") and v.strip()]


_TIMPA_SET = {}          # nilai asli pengaturan yang sedang ditimpa sementara (resep Asisten perbaikan saat proses jalan)
_TANPA_NILAI = object()


def set_asli(k, bawaan=None):
    """Nilai pengaturan pilihan pengguna (bukan timpaan sementara resep Asisten)."""
    if k in _TIMPA_SET:
        v = _TIMPA_SET[k]
        return bawaan if v is _TANPA_NILAI else v
    return SET.get(k, bawaan)


def simpan_pengaturan():
    if _TIMPA_SET:               # timpaan sementara tidak ikut tersimpan permanen
        d = dict(SET)
        for k, v in _TIMPA_SET.items():
            if v is _TANPA_NILAI:
                d.pop(k, None)
            else:
                d[k] = v
        simpan_json(FILE_SET, d)
        return
    simpan_json(FILE_SET, SET)


