# Bagian dari penerjemah.py (menu). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
# ==========================================================
# MENU
# ==========================================================
_POLA_RAHASIA = [
    (re.compile(r"(AIza[0-9A-Za-z_\-]{20,}|gsk_[0-9A-Za-z]{20,}|sk-[0-9A-Za-z_\-]{20,}|hf_[0-9A-Za-z]{20,}|"
                r"xai-[0-9A-Za-z]{20,}|r8_[0-9A-Za-z]{20,}|nvapi-[0-9A-Za-z_\-]{20,})"), "(key disembunyikan)"),
    (re.compile(r"(?i)(bearer\s+)[0-9A-Za-z._\-]{16,}"), r"\1(token disembunyikan)"),
    (re.compile(r"(?i)((?:api[_-]?key|token|key|secret)[\"']?\s*[:=]\s*[\"']?)[0-9A-Za-z._\-]{16,}"), r"\1(disembunyikan)"),
    (re.compile(r"(?i)(/accounts/)[0-9a-f]{16,}"), r"\1***REDACTED***"),          # Account ID Cloudflare di URL
    (re.compile(r"(?i)([?&](?:key|token|api_key|apikey|access_token)=)[^&\s\"']+"), r"\1***REDACTED***"),
    (re.compile(r"(?<![0-9a-fA-F])[0-9a-f]{32}(?![0-9a-fA-F])"), "***REDACTED***"),  # hash/ID 32-hex lain
]


def sensor_rahasia(t):
    """Sembunyikan API key, token, Account ID (mis. Cloudflare .../accounts/<id>/...) dan parameter rahasia di URL
    sebelum log/pengaturan dibagikan dalam laporan bug."""
    if not isinstance(t, str):
        return t
    for pola, ganti in _POLA_RAHASIA:
        t = pola.sub(ganti, t)
    return t


def samarkan(k):
    return k[:6] + "..." + k[-3:] if len(k) > 10 else "***"


def menu_pengaturan():
    while True:
        print()
        yt = lambda v: "ya" if v else "tidak"
        UI.menu("Pengaturan", [
            ("API & penyedia", [
                ("1", f"API key Gemini: {len(SET['gemini_keys'])} tersimpan", "", "Tambah key baru (gratis di aistudio.google.com)"),
                ("2", f"API key Groq: {len(SET['groq_keys'])} tersimpan", "", "Tambah key baru (gratis di console.groq.com)"),
                ("40", f"API key OpenRouter: {len(SET.get('openrouter_keys', []))} tersimpan", "", "Tambah key baru; hanya model gratis (:free) yang dipakai"),
                ("3", "Lihat / hapus API key"),
                ("6", f"Penyedia utama: {SET['penyedia_utama']}", "", "AI yang dicoba lebih dulu; yang lain jadi cadangan"),
                ("24", f"Penyedia lain (kompatibel OpenAI): {len(SET['penyedia_lain'])} terpasang"),
                ("15", "Cek AI", "", "Uji key, model yang bisa dipakai, dan sisa kuota"),
                ("34", "Uji mutu AI", "", "Satu terjemahan kecil per penyedia: balasan lengkap & kode game utuh")]),
            ("Penerjemahan", [
                ("5", f"Bahasa sumber: {SET['bahasa_sumber']}"),
                ("41", f"Bahasa tujuan: {bahasa_tujuan()}", "", "Indonesia | Inggris (hasil terjemahan)"),
                ("10", f"Hanya terjemahkan bahasa sumber: {yt(SET['saring_bahasa'])}", "", "Teks berbahasa lain dibiarkan apa adanya"),
                ("4", f"Pekerja paralel: {SET['pekerja'] or 'otomatis'}", "", "0 = otomatis; isi 1-2 bila sering kena limit"),
                ("16", f"Perkiraan + uji 30 baris: {yt(SET['konfirmasi_mulai'])}", "", "Tampilkan perkiraan waktu dan tawarkan uji coba sebelum mulai"),
                ("18", f"Analisis awal cerita & tokoh: {SET['analisis_awal']}", "", "tanya | otomatis | mati"),
                ("26", f"Format balasan AI: {SET['format_balasan']}", "", "otomatis = JSON bila model mendukung; baris = cara lama"),
                ("33", f"Mode terjemahan: {mode_tl_info()['nama']}", "", "cepat | seimbang | teliti | hemat kuota: mengatur gerbang, mesin Google/DeepL, Gemini Batch & cek kualitas sekaligus"),
                ("42", f"Lanjutan: gerbang validasi batch: {SET.get('gerbang_batch', 'longgar')}", "", "longgar = paralel, berhenti bila format rusak beruntun | ketat = batch pertama diuji dulu, lalu paralel kecil | mati"),
                ("43", f"OpenRouter tanpa penyimpanan data: {yt(SET.get('openrouter_tanpa_log', True))}", "", "data_collection: deny"),
                ("20", f"Nama diri: {SET['aturan_nama']}", "", "romaji = nama orang/tempat/item tidak diartikan, Jepang ditulis Romaji; bebas = ikut glosarium")]),
            ("Kamus & istilah", [
                ("12", f"Pakai kamus: {yt(SET['pakai_kamus'])}"),
                ("13", f"Kamus global antar game: {yt(SET['kamus_global'])}", "", "Diisi otomatis saat Inject, dipakai di game lain"),
                ("28", f"Batas kalimat mirip: {int(float(SET.get('batas_mirip', 0.85)) * 100)}%", "", "Kalimat semirip ini dijadikan referensi dari kamus")]),
            ("Baris & kotak teks (RPG Maker)", [
                ("7", f"Bungkus baris dialog: {SET['mode_bungkus']}{' ' + str(SET['lebar_bungkus']) if SET['mode_bungkus'] == 'tetap' else ''}", "", "otomatis | mati | angka huruf per baris"),
                ("22", f"Faktor lebar baris: {SET['faktor_lebar']}", "", "Untuk mode otomatis; makin kecil makin pendek"),
                ("8", f"Maks baris per kotak: {SET['maks_baris_kotak']}"),
                ("23", f"Isi baris penuh dulu: {yt(SET['rapikan_paragraf'])}", "", "tidak = pertahankan pindah baris dari AI"),
                ("29", f"Batasi lebar teks menu/nama: {yt(SET.get('batas_ui', True))}", "", "Teks yang kepanjangan kembali ke asli"),
                ("30", f"Toleransi lebar menu: {int(float(SET.get('toleransi_ui', 1.3)) * 100)}%", "", "Dari lebar teks asli"),
                ("32", "Lebar per jenis teks: " + " · ".join(f"{k} {lebar_jenis(k) or 'biasa'}" for k in ("dialog", "deskripsi", "pesan")), "",
                 "Angka huruf per baris untuk dialog, deskripsi item/skill, pesan pertempuran")]),
            ("Ekstrak teks (RPG Maker)", [
                ("17", f"Database & System: {SET['db_mode']}", "", "aman | dialog | semua"),
                ("9", f"Ikut ekstrak teks .js (MV/MZ): {yt(SET['sertakan_js'])}"),
                ("25", f"Pisahkan teks berisiko: {yt(SET['ekstrak_tinjau'])}", "", "Komentar/script/plugin ke perlu_tinjau/skrip_dan_komentar.json"),
                ("19", f"Comment & Script event (VX/Ace/XP): {yt(SET['rgss_skrip_teks'])}"),
                ("14", f"File data yang dilewati: {len(SET['rgss_lewati'])} file", "", ", ".join(SET['rgss_lewati']) or "(tidak ada)")]),
            ("Lainnya", [
                ("44", f"Plugin engine tambahan: {sum(1 for v in daftar_plugin().values() if v.get('terpasang'))} terpasang", "",
                 "EasyRPG, LÖVE, templat Godot, mkxp-z, JoiPlay, Kirikiroid2; diunduh hanya bila dipakai"),
                ("45", "Porting game PC ke Android", "", "periksa kelayakan lalu buat APK (Godot, LÖVE, Unity Mono, RPG Maker, dll.)"),
                ("46", "Pencari Kunci enkripsi game", "", "cari & uji kunci semua engine; mode mendalam memecah kunci AES Godot/Unreal dari exe"),
                ("21", f"Ukuran gambar pengganti: {SET['gambar_ukuran']}", "", "pad | crop | resize | otomatis | mati"),
                ("27", f"Titik pulih Inject disimpan: {SET['riwayat_maks']}"),
                ("31", f"Tingkat kompres Android: {SET.get('tingkat_kompres', 'sedang')}", "", "ringan | sedang 85% | kuat 75%"),
                ("11", f"Buat patch.xp3 (KiriKiri): {yt(SET['buat_patch_xp3'])}")]),
            (None, [("0", "Kembali")]),
        ])
        p = tanya("Pilih", "0")
        if p == "0":
            break
        if p in ("1", "2", "40"):
            k = bersihkan_key(tanya("Tempel API key (kosong = batal)"))
            if k and len(k) < 20:
                print("Itu bukan API key (terlalu pendek). Salin seluruh key dari situs penyedia lalu tempel.")
            elif k:
                SET.setdefault({"1": "gemini_keys", "2": "groq_keys"}.get(p, "openrouter_keys"), []).append(k)
                print("API key tersimpan.")
        elif p == "3":
            semua = [("gemini_keys", i, k) for i, k in enumerate(SET["gemini_keys"])] + \
                    [("groq_keys", i, k) for i, k in enumerate(SET["groq_keys"])] + \
                    [("openrouter_keys", i, k) for i, k in enumerate(SET.get("openrouter_keys", []))]
            for n, (jenis, i, k) in enumerate(semua, 1):
                print(f"  {n}. {jenis[:-5]:10s} {samarkan(k)}")
            h = tanya("Nomor yang dihapus (kosong = batal)")
            if h.isdigit() and 1 <= int(h) <= len(semua):
                jenis, i, _ = semua[int(h) - 1]
                SET[jenis].pop(i)
        elif p == "4":
            v = tanya("Jumlah pekerja (0 = otomatis)", str(SET["pekerja"]))
            SET["pekerja"] = max(0, int(v)) if v.isdigit() else SET["pekerja"]
        elif p == "5":
            v = tanya("otomatis / " + " / ".join(BAHASA_SUMBER), SET["bahasa_sumber"]).capitalize()
            SET["bahasa_sumber"] = v if v in BAHASA_SUMBER else "otomatis"
            if SET["bahasa_sumber"] != "otomatis":
                SET["saring_bahasa"] = tanya(f"Bahasa selain {SET['bahasa_sumber']} dibiarkan apa adanya? (y/n)", "y").lower().startswith("y")
            else:
                SET["saring_bahasa"] = False
        elif p == "41":
            SET["bahasa_tujuan"] = "Inggris" if bahasa_tujuan() == "Indonesia" else "Indonesia"
            print(f"Bahasa tujuan: {nama_tujuan()}. Kamus global terpisah per bahasa tujuan.")
        elif p == "10":
            SET["saring_bahasa"] = not SET["saring_bahasa"]
        elif p == "12":
            SET["pakai_kamus"] = not SET["pakai_kamus"]
        elif p == "13":
            SET["kamus_global"] = not SET["kamus_global"]
        elif p == "11":
            SET["buat_patch_xp3"] = not SET["buat_patch_xp3"]
        elif p == "17":
            print("aman  : dialog + deskripsi/pesan + nama/istilah yang TIDAK dipakai script/plugin (disarankan)")
            print("dialog: hanya teks event; database & System tidak disentuh")
            print("semua : semua nama ikut diterjemahkan (berisiko: menu/item bisa rusak bila game mencari lewat nama)")
            v = tanya("Mode", SET["db_mode"]).strip().lower()
            SET["db_mode"] = v if v in ("aman", "dialog", "semua") else SET["db_mode"]
            print("Jalankan Ekstrak (menu 1) lagi agar mode baru berlaku.")
        elif p == "21":
            urut = ["pad", "crop", "resize", "otomatis", "mati"]
            SET["gambar_ukuran"] = urut[(urut.index(SET["gambar_ukuran"]) + 1) % len(urut)] if SET["gambar_ukuran"] in urut else "pad"
            print(KET_GAMBAR[SET["gambar_ukuran"]])
        elif p == "25":
            SET["ekstrak_tinjau"] = not SET["ekstrak_tinjau"]
            print("perlu_tinjau/skrip_dan_komentar.json: " + ("teks berisiko diekstrak terpisah; diterjemahkan & disuntik hanya bila kamu setujui (boleh: true)." if SET["ekstrak_tinjau"] else "mati (plugin/js masuk teks biasa seperti versi lama; komentar & script tidak diekstrak)."))
        elif p == "20":
            SET["aturan_nama"] = "bebas" if SET["aturan_nama"] == "romaji" else "romaji"
            print("Nama diri: " + ("tidak diartikan; nama Jepang ditulis Romaji (Sakura, Tanaka)." if SET["aturan_nama"] == "romaji" else "bebas, hanya ikut glosarium."))
        elif p == "18":
            urut = ["tanya", "otomatis", "mati"]
            SET["analisis_awal"] = urut[(urut.index(SET["analisis_awal"]) + 1) % 3] if SET["analisis_awal"] in urut else "tanya"
            print({"tanya": "Analisis awal: tampilkan hasilnya dan tawarkan edit sebelum dipakai.",
                   "otomatis": "Analisis awal: langsung dipakai tanpa bertanya.",
                   "mati": "Analisis awal dimatikan: glosarium biasa yang dipakai."}[SET["analisis_awal"]])
        elif p == "19":
            SET["rgss_skrip_teks"] = not SET["rgss_skrip_teks"]
            if SET["rgss_skrip_teks"]:
                print("Aktif. Ekstrak ulang (menu 1) untuk mengambilnya. Teks di Comment (108) dan string Jepang di Script (355) ikut terambil.")
                print("Berisiko kecil: string di Script kadang bukan teks tampilan. Periksa hasilnya di editor sebelum Inject.")
        elif p == "15":
            cek_ai()
        elif p == "34":
            uji_mutu_ai()
        elif p == "16":
            SET["konfirmasi_mulai"] = not SET["konfirmasi_mulai"]
        elif p == "42":
            urut = ["longgar", "ketat", "mati"]
            SET["gerbang_batch"] = urut[(urut.index(SET.get("gerbang_batch", "longgar")) + 1) % 3
                                        if SET.get("gerbang_batch") in urut else 0]
        elif p == "43":
            SET["openrouter_tanpa_log"] = not SET.get("openrouter_tanpa_log", True)
        elif p == "44":
            menu_plugin()
        elif p == "45":
            menu_porting()
        elif p == "46":
            menu_pencari_kunci()
        elif p == "26":
            SET["format_balasan"] = "baris" if SET["format_balasan"] == "otomatis" else "otomatis"
            print("otomatis: AI diminta membalas JSON terstruktur (lebih rapi, tidak ada baris hilang/komentar); "
                  "model yang menolak otomatis kembali ke format baris." if SET["format_balasan"] == "otomatis"
                  else "baris: AI membalas 'ID|terjemahan' per baris (cara lama).")
        elif p == "28":
            v = tanya("Batas mirip dalam persen (70-98; makin tinggi makin ketat)", str(int(float(SET.get("batas_mirip", 0.85)) * 100)))
            if v.isdigit():
                SET["batas_mirip"] = max(70, min(98, int(v))) / 100
        elif p == "29":
            SET["batas_ui"] = not SET.get("batas_ui", True)
        elif p == "30":
            v = tanya("Toleransi lebar dalam persen dari teks asli (100-250)", str(int(float(SET.get("toleransi_ui", 1.3)) * 100)))
            if v.isdigit():
                SET["toleransi_ui"] = max(100, min(250, int(v))) / 100
        elif p == "33":
            urut = list(MODE_TL)
            m = SET.get("mode_terjemahan", "seimbang")
            terapkan_mode_tl(urut[(urut.index(m) + 1) % len(urut)] if m in urut else "seimbang")
            print(f"Mode terjemahan: {mode_tl_info()['nama']}. " + KET_MODE_TL[SET["mode_terjemahan"]])
        elif p == "32":
            print("Angka = huruf Latin per baris (huruf Jepang dihitung 2). 0 = ikut aturan biasa.")
            print("  dialog    : menggantikan 'Bungkus baris dialog' untuk semua dialog")
            print("  deskripsi : deskripsi item/skill/profil (kotak bantuan 2 baris)")
            print("  pesan     : pesan pertempuran (tidak bisa dibungkus; AI diminta menulis sependek ini, editor memberi peringatan)")
            lj = dict(SET.get("lebar_jenis") or {})
            for k in ("dialog", "deskripsi", "pesan"):
                v = tanya(f"Lebar {k}", str(lj.get(k, 0) or 0)).strip()
                if v.isdigit():
                    lj[k] = int(v) if int(v) == 0 else max(10, min(200, int(v)))
            SET["lebar_jenis"] = lj
            print("Tersimpan. Deskripsi & dialog berlaku saat Inject; batas pesan berlaku setelah Ekstrak ulang.")
        elif p == "31":
            v = tanya("Tingkat kompres: 1 ringan | 2 sedang | 3 kuat", "2")
            SET["tingkat_kompres"] = {"1": "ringan", "2": "sedang", "3": "kuat"}.get(v, "sedang")
        elif p == "27":
            v = tanya("Jumlah titik pulih (1-20)", str(SET["riwayat_maks"]))
            if v.isdigit():
                SET["riwayat_maks"] = max(1, min(20, int(v)))
        elif p == "14":
            v = tanya("Nama file dipisah koma ('tidak' = tak ada yang dilewati, 'bawaan' = daftar awal)", "bawaan").strip().lower()
            if v == "bawaan":
                SET["rgss_lewati"] = list(DEFAULT["rgss_lewati"])
            elif v in ("tidak", "kosong", "-"):
                SET["rgss_lewati"] = []
            else:
                SET["rgss_lewati"] = [x.strip() for x in v.replace(".rvdata2", "").split(",") if x.strip()]
        elif p == "6":
            v = tanya("gemini / groq / openrouter", SET["penyedia_utama"]).strip().lower()
            SET["penyedia_utama"] = v if v in PENYEDIA else "gemini"
        elif p == "7":
            print("Angka = jumlah huruf Latin yang muat dalam SATU baris kotak teks (hitung dari screenshot game, lalu kurangi 2-3 untuk aman).")
            v = tanya("otomatis / mati / angka (mis. 56)", "otomatis").strip().lower()
            if v.isdigit() and int(v) > 0:
                SET["mode_bungkus"], SET["lebar_bungkus"] = "tetap", int(v)
            elif v in ("mati", "0"):
                SET["mode_bungkus"] = "mati"
            else:
                SET["mode_bungkus"] = "otomatis"
        elif p == "24":
            pl = SET["penyedia_lain"]
            for n, x in enumerate(pl, 1):
                print(f"  {n}. {x.get('nama')}  {x.get('base')}  {len(x.get('keys', []))} key, {len(x.get('models', []))} model")
            if not pl:
                print("  (belum ada). Contoh: OpenRouter https://openrouter.ai/api/v1 | Cerebras https://api.cerebras.ai/v1 | Mistral https://api.mistral.ai/v1")
            a = tanya("t = tambah | nomor = hapus | kosong = batal").strip().lower()
            if a == "t":
                nm = tanya("Nama singkat (mis. openrouter)").strip()
                base = tanya("Alamat dasar API (berakhir /v1, tanpa /chat/completions)").strip().rstrip("/")
                ks = [x for x in re.split(r"[\s,]+", tanya("Key (pisah spasi/koma)")) if x]
                ms = [x for x in re.split(r"[\s,]+", tanya("Nama model (pisah spasi/koma)")) if x]
                if nm and base.startswith("http") and ks and ms:
                    pl.append({"nama": nm, "base": base, "keys": ks, "models": ms})
                    print("Ditambahkan. Cek dengan menu 11 (Cek AI).")
                else:
                    print("Data tidak lengkap; dibatalkan.")
            elif a.isdigit() and 1 <= int(a) <= len(pl):
                print("Dihapus:", pl.pop(int(a) - 1).get("nama"))
        elif p == "23":
            SET["rapikan_paragraf"] = not SET["rapikan_paragraf"]
        elif p == "22":
            v = tanya("Faktor lebar mode otomatis (0.5-1.2; makin kecil makin pendek barisnya)", str(SET["faktor_lebar"])).replace(",", ".")
            try:
                SET["faktor_lebar"] = min(1.2, max(0.5, float(v)))
            except ValueError:
                pass
        elif p == "8":
            v = tanya("Maks baris", str(SET["maks_baris_kotak"]))
            SET["maks_baris_kotak"] = int(v) if v.isdigit() else 4
        elif p == "9":
            SET["sertakan_js"] = not SET["sertakan_js"]
        simpan_pengaturan()
        try:
            os.chmod(FILE_SET, 0o600)
        except OSError:
            pass


_CACHE_STATUS = {}


def status_game(pr, ringan=False):
    """Baris ringkas kondisi game untuk header menu + langkah berikutnya yang disarankan.
    ringan=True (daftar game saat sebuah proses berjalan): angka terakhir yang tersimpan dipakai walau file teks sudah
    berubah, dan teks TIDAK dimuat. Memuat semua teks bisa makan beberapa detik di HP dan menahan tampilan, sementara
    proses terjemahan sedang menulis file yang sama."""
    if not ada_teks(pr):
        return ["Teks game belum diambil. Mulai dari langkah 1 (tanda ▶ = langkah yang disarankan)."], "1"
    mt = max([os.path.getmtime(os.path.join(r, f)) for r, _, fs in os.walk(pr.dir_teks) for f in fs] or
             [os.path.getmtime(pr.file_json) if os.path.exists(pr.file_json) else 0])
    f_cache = os.path.join(pr.kerja, "status_ringkas.json")     # bertahan antar buka aplikasi
    if _CACHE_STATUS.get(pr.file_json, (None,))[0] != mt:
        try:
            c = baca_json(f_cache) if os.path.exists(f_cache) else {}
            if c.get("versi") == 1 and (c.get("mt") == mt or (ringan and pr.file_json not in _CACHE_STATUS)):
                _CACHE_STATUS[pr.file_json] = (c["mt"], c["total"], c["isi"], c["beda"])
        except Exception:
            catat_galat_diam()
    if ringan and pr.file_json not in _CACHE_STATUS:
        return ["Terjemahan  sedang diproses; persentase diperbarui setelah proses selesai."], None
    if _CACHE_STATUS.get(pr.file_json, (None,))[0] != mt and not ringan:
        try:
            ada, isi, beda = hitung_status(pr)
            _CACHE_STATUS[pr.file_json] = (mt, ada, isi, beda)
        except Exception:
            return ["Folder teks/ tidak terbaca."], None
        try:
            simpan_json(f_cache, {"versi": 1, "mt": mt, "total": ada, "isi": isi, "beda": beda})
        except OSError:
            pass
    _, total, isi, beda = _CACHE_STATUS[pr.file_json]
    persen = int(100 * isi / total) if total else 0
    baris = [f"Terjemahan  {UI.bar_teks(persen)} {persen}%  ({isi} dari {total} baris)"]
    if beda:
        baris.append(f"Perhatian   {beda} baris perlu diperbaiki (kode game beda), belum ikut masuk game. Cek di editor.")
    sorot = "2" if isi < total else "3"
    baris.append("Berikutnya  " + ("lanjutkan menerjemahkan (2)" if sorot == "2" else
                                   "terjemahan lengkap: masukkan ke game (3)"))
    return baris, sorot


def pilih_game():
    """-> (folder, baru_dibongkar) atau None. Daftar: folder game + berkas APK yang belum dibongkar."""
    ada = daftar_game()
    sudah = {os.path.normcase(os.path.abspath(p)) for _, p, _ in ada}
    apks = [a for a in daftar_apk() if os.path.normcase(os.path.abspath(folder_untuk_apk(a))) not in sudah]
    if not ada and not apks:
        print(f"\nTidak ada folder game atau berkas APK di {ROOT} (game juga dicari di {NAMA_DIR_GAME}/)")
        print("Pindahkan folder game (RPG Maker / Tyrano / Ren'Py / KiriKiri / Godot / Unity / NScripter / Artemis / BGI / WillPlus / Siglus / CatSystem2 / Yu-Ris / FVP / Circus / Silky / QLIE / Majiro / Softpal / AGE / Escu:de / Itufuru / EntisGLS / NeXAS / HexenHaus / RPG Maker 2000/2003 / Wolf RPG / Twine / Unreal / GameMaker) atau berkas")
        print(".apk / .apks / .xapk ke folder ini lalu jalankan lagi.")
        return None
    items, grup = [], []
    for n, (nama, p, d) in enumerate(ada, 1):
        tipe = d["engine"] if d["engine"] != "?" else "dalam kemasan"
        apk = " · dari APK" if os.path.isfile(os.path.join(p, APK_INFO)) else ""
        items.append((str(n), f"{nama}  [{tipe}{' ' + d['varian'] if d['varian'] else ''}{apk}]"))
    if items:
        grup.append(("Folder game", items))
    if apks:
        grup.append(("APK (dicek dulu sebelum diterjemahkan)",
                     [(str(len(ada) + k), f"{os.path.basename(a)}  ({fmt_ukuran(os.path.getsize(a))})")
                      for k, a in enumerate(apks, 1)]))
    print()
    UI.menu("Pilih game", grup, kaki="Ketik nomor game lalu Enter (Enter saja = 1, ketik 0 untuk keluar). "
                                     "Game baru? Salin foldernya (atau berkas .apk) ke folder program ini.")
    p = tanya("Pilih game", "1")
    if not p.isdigit() or not (1 <= int(p) <= len(ada) + len(apks)):
        return None
    k = int(p)
    if k <= len(ada):
        return ada[k - 1][1], False
    folder = alur_apk(apks[k - len(ada) - 1])
    return (folder, True) if folder else ("", False)


def dari_apk(pr):
    return os.path.isfile(os.path.join(pr.folder, APK_INFO))


# ---------- alur 'Jalankan semua': tahap mana yang selesai / sedang / terhenti (layar game di aplikasi) ----------
ALUR = (("ekstrak", "Ambil teks"), ("istilah", "Istilah & ringkasan"), ("terjemah", "Terjemahkan"),
        ("cek", "Cek kualitas"), ("inject", "Masukkan ke game"), ("apk", "Kemas APK"))
TAHAP_KINI = {}            # tahap yang sedang berjalan di proses ini: {kunci, nama, no, total}


def _file_alur(pr):
    return os.path.join(pr.kerja, "alur.json")


def baca_alur(pr):
    """-> {kunci_tahap: {st: jalan/ok/lewat/gagal, t, ket}, '_aktif': kunci}."""
    try:
        d = baca_json(_file_alur(pr)) if os.path.exists(_file_alur(pr)) else {}
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def alur_tandai(pr, kunci, st, ket=""):
    """Catat status satu tahap (tidak pernah menggagalkan proses)."""
    try:
        d = baca_alur(pr)
        d[kunci] = {"st": st, "t": int(time.time()), "ket": str(ket or "")[:120]}
        if st == "jalan":
            d["_aktif"] = kunci
            if getattr(pr, "_otomatis", False):        # label 'Tahap 4/6' hanya untuk Jalankan semua
                urut = [k for k, _n in ALUR if k != "apk" or dari_apk(pr)]
                TAHAP_KINI.clear()
                TAHAP_KINI.update(kunci=kunci, nama=dict(ALUR)[kunci], no=urut.index(kunci) + 1 if kunci in urut else 0,
                                  total=len(urut))
        elif d.get("_aktif") == kunci:
            d.pop("_aktif", None)
            if TAHAP_KINI.get("kunci") == kunci:
                TAHAP_KINI.clear()
        os.makedirs(pr.kerja, exist_ok=True)
        simpan_json(_file_alur(pr), d)
    except Exception:
        catat_galat_diam()


def alur_hasil_cek(pr, r):
    """Catat hasil QC / Cek kualitas ke kartu tahap (r = kembalian cek_kualitas). Dipakai Jalankan semua dan menu QC."""
    belum = (r or {}).get("belum") or 0
    if belum:                                   # kuota pengecek habis / tidak ada pengecek: belum selesai, jangan tampil 'selesai'
        alur_tandai(pr, "cek", "tunda", f"{belum} baris belum dicek" + (
            " · menunggu kuota pulih" if r.get("habis") or not r.get("pesan") else f" · {r.get('pesan')}"))
    else:
        alur_tandai(pr, "cek", "ok")


def jalankan_semua(pr, tanya_kemas=True):
    t0 = time.time()
    apk = dari_apk(pr)
    n = 5 if apk else 4
    UI.tahap(1, n, "Ekstrak")
    pr._otomatis = True                         # pertanyaan yang sudah pernah dijawab tidak diulang
    try:
        ulang = alasan_ambil_ulang(pr)
    except Exception as ex:
        catat_galat_diam()
        ulang = f"pemeriksaan gagal ({ex.__class__.__name__})"
    if ulang is None:                           # Lanjutkan: teks sudah diambil & file game tidak berubah
        print("Teks game sudah diambil dan file game tidak berubah: langsung ke tahap berikutnya.\n"
              "  (Ingin membaca ulang file game? Jalankan Ambil teks.)")
    else:
        if ada_teks(pr):
            print(f"Teks game dibaca ulang ({ulang}). Terjemahan yang sudah ada tetap dipakai.")
        alur_tandai(pr, "ekstrak", "jalan")
        if not aksi_ekstrak(pr):
            alur_tandai(pr, "ekstrak", "gagal" if not BERHENTI.is_set() else "jalan")
            return
    alur_tandai(pr, "ekstrak", "ok")
    UI.tahap(2, n, "Istilah & ringkasan cerita")
    alur_tandai(pr, "istilah", "jalan")
    siapkan_istilah_ringkasan(pr)               # dilewati bila ringkasan sudah ada dan semua istilah sudah dikunci
    if BERHENTI.is_set():
        print("\nDihentikan sebelum menerjemahkan.")
        return
    alur_tandai(pr, "istilah", "ok")
    UI.tahap(3, n, "Terjemahkan")
    terjemah(pr)
    if BERHENTI.is_set():                       # dihentikan pengguna: jangan lanjut Inject setengah jadi
        print("\nDihentikan sebelum Inject. Progres terjemahan tersimpan; jalankan lagi untuk melanjutkan.")
        return
    mutu_oto = bentuk_oto = None
    if SET.get("jaga_otomatis", True):
        try:
            mutu_oto = perbaiki_mutu_otomatis(pr)
        except Exception as ex:
            catat_galat_diam()
            print(f"  [Info] Perbaikan mutu otomatis dilewati ({ex.__class__.__name__}).")
    UI.tahap(4, n, "Inject")
    pr.hasil_inject = None
    pr._jalankan_semua = True
    alur_tandai(pr, "inject", "jalan")
    ok_inject = False
    try:
        ok_inject = aksi_inject(pr)
        alur_tandai(pr, "inject", "ok" if ok_inject and not masalah_inject(pr, ok_inject) else
                    "jalan" if BERHENTI.is_set() else "gagal")
        if ok_inject and SET.get("jaga_otomatis", True):
            try:
                bentuk_oto = periksa_bentuk(pr)
            except Exception as ex:
                catat_galat_diam()
                print(f"  [Info] Pemeriksaan bentuk dilewati ({ex.__class__.__name__}).")
    finally:
        pr._jalankan_semua = False
    if SET.get("jaga_otomatis", True):
        try:
            laporan_otomatis(pr, mutu_oto, bentuk_oto)
        except Exception:
            catat_galat_diam()
    gagal = masalah_inject(pr, ok_inject)
    if apk and not gagal:
        UI.tahap(5, n, "Kemas APK")
        if tanya_kemas and tanya("Cek hasil di editor dulu sebelum dikemas? (y = berhenti di sini, kemas nanti lewat menu K)",
                                 "n").lower().startswith("y"):
            print("Silakan cek di editor, lalu Inject (3) dan Kemas APK (K).")
        else:
            alur_tandai(pr, "apk", "jalan")
            if not aksi_kemas_apk(pr):
                gagal = "Kemas APK tidak menghasilkan APK baru (lihat pesan di atas)."
            alur_tandai(pr, "apk", "gagal" if gagal else "ok")
    elif apk:
        print(f"\nTahap 5/{n} (Kemas APK) tidak dijalankan: belum ada file game yang berubah.")
    if gagal:
        print(f"\n[!] BELUM SELESAI: {gagal}")
        if os.environ.get("PENERJEMAH_APLIKASI"):
            raise RuntimeError(gagal)            # aplikasi: proses ditandai gagal, bukan "selesai"
        return False
    print(f"\nSemua tahap selesai dalam {fmt_waktu(time.time() - t0)}.")
    return True


def masalah_inject(pr, ok_inject):
    """Inject yang selesai tanpa satu pun terjemahan masuk ke game -> kalimat masalah (None bila baik). Dipakai
    Jalankan semua dan menu Inject, supaya Inject seperti itu tidak terlihat 'selesai' tanpa pesan."""
    hi = getattr(pr, "hasil_inject", None) or {}
    if not ok_inject:
        return "Inject tidak memasukkan terjemahan ke game (lihat pesan di atas)."
    if not hi.get("dipakai") and not hi.get("gambar"):
        al = "; ".join(f"{j}x {a}" for a, j in hi.get("alasan") or [])
        return (f"Inject memasukkan 0 terjemahan ke game; {hi.get('dilewati', 0)} entri dilewati"
                + (f" ({al})" if al else "") + ". Rinciannya di inject_dilewati.txt.")
    if not hi.get("file") and not hi.get("gambar"):
        return "Inject tidak mengubah satu pun file game, jadi game tetap seperti aslinya (lihat pesan di atas)."
    return None


def lapor_inject(pr, ok_inject):
    """Setelah Inject dari menu: masalah ditampilkan jelas; di aplikasi proses ditandai gagal, bukan 'selesai'."""
    gagal = masalah_inject(pr, ok_inject)
    if gagal:
        print(f"\n[!] BELUM MASUK KE GAME: {gagal}")
        if os.environ.get("PENERJEMAH_APLIKASI"):
            raise RuntimeError(gagal)
    return gagal


NAMA_MESIN = {"TYRANO": "TyranoScript", "MV": "RPG Maker MV", "MZ": "RPG Maker MZ", "RGSS": "RPG Maker",
              "RENPY": "Ren'Py", "KIRIKIRI": "KiriKiri/KAG", "GODOT": "Godot", "UNITY": "Unity",
              "NSCRIPTER": "NScripter/ONScripter", "ARTEMIS": "Artemis", "BGI": "BGI/Ethornell", "WILLPLUS": "WillPlus/AdvHD", "SIGLUS": "SiglusEngine",
              "CATSYSTEM2": "CatSystem2", "YURIS": "Yu-Ris", "FVP": "FVP/Favorite", "CIRCUS": "Circus/Adv32",
              "SILKY": "Silky's/AI6WIN", "QLIE": "QLIE",
              "MAJIRO": "Majiro", "SOFTPAL": "Softpal/Unison", "AGE": "AGE/Eushully", "ESCUDE": "Escu:de",
              "ITUFURU": "Itufuru", "ENTIS": "EntisGLS/Cotopha", "NEXAS": "NeXAS", "HEXENHAUS": "HexenHaus",
              "TWINE": "Twine (SugarCube/Harlowe)", "RM2K": "RPG Maker 2000/2003", "WOLF": "Wolf RPG Editor",
              "UNREAL": "Unreal Engine", "GAMEMAKER": "GameMaker", "LOVE": "LÖVE (Love2D)"}
# dukungan masih banyak kurangnya: aplikasi memberi label "Eksperimental" di daftar game, layar game, dan sebelum mulai
MESIN_EKSPERIMENTAL = {"UNITY", "UNREAL", "GODOT"}


def tampil_panduan(pr=None):
    print()
    UI.kotak("Panduan singkat", [
        "Program ini menerjemahkan game dalam 3 langkah:",
        "1. Ambil teks (menu 1): semua kalimat game dikumpulkan ke _kerja/<game>/teks/. Game belum diubah.",
        "2. Terjemahkan (menu 2): kalimat dikirim ke AI. Butuh API key (menu 5). Boleh dihentikan dengan Ctrl+C,"
        " nanti lanjut dari posisi terakhir.",
        "3. Masukkan ke game (menu 3, Inject): terjemahan ditulis ke file game. File asli dicadangkan di _asli/.",
        "",
        "Memperbaiki hasil: buka editor.html di peramban (Chrome), buka file di folder teks/, perbaiki,"
        " simpan, lalu jalankan menu 3 lagi. Lihat menu E.",
        "Ada yang rusak di game? Menu 4 mengembalikan game seperti semula. Terjemahanmu tetap aman.",
        "Game dari HP (APK): taruh berkas .apk di folder program, pilih di daftar game, lalu ikuti langkahnya."
        " Di akhir pilih K untuk membuat APK hasil.",
        "Game PC ke Android (Godot, LÖVE, Unity Mono, RPG Maker): Pengaturan > 45 Porting. Aplikasi memeriksa dulu"
        " apakah bisa, lalu membuat APK dengan tombol layar.",
        "",
        "Istilah: Ekstrak = ambil teks | Inject = masukkan terjemahan | Kode game = potongan seperti \\C[2]"
        " atau [r] yang wajib disalin persis | Kamus = catatan terjemahan yang dipakai ulang."])
    tanya("Tekan Enter untuk kembali", "")


def tampil_panduan_editor(pr):
    print()
    UI.kotak("Memperbaiki terjemahan dengan editor.html", [
        "1. Buka editor.html di peramban (Chrome / Firefox). Di HP: buka lewat aplikasi file atau peramban.",
        "2. Tekan 'Buka file' lalu pilih file di folder:",
        f"   {pr.dir_teks}",
        "   Mulai dari 00_indeks.json untuk melihat daftar semua file.",
        "3. Baca teks asli (atas), perbaiki terjemahan (bawah). Kotak hijau = aman, merah = harus diperbaiki.",
        "4. Tekan 'Simpan': file terunduh. Pindahkan menimpa file lama di folder teks/ (lokasinya tertulis di editor).",
        "5. Kembali ke sini, pilih menu 3 agar perbaikan masuk ke game.",
        "Tombol 'Bantuan' di editor menjelaskan semua istilah dan warna."])
    tanya("Tekan Enter untuk kembali", "")


