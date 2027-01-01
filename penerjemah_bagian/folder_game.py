# ==========================================================
# FOLDER GAME: semua game disimpan di satu folder (_game/) di dalam folder kerja
# ==========================================================
# Dulu tiap game (hasil ekstrak ZIP, bongkaran APK, salinan pengguna) diletakkan lepas di folder kerja,
# bercampur dengan _kerja, _asli, _ekspor, pengaturan.json, dst. Kini game baru masuk ke _game/<nama>.
# Game lama yang masih lepas tetap dikenali (Termux/PC: game di samping penerjemah.py tetap jalan),
# dan aplikasi Android memindahkannya sekali ke _game/ lewat pindahkan_game_lama().
# _kerja/<nama> dan _asli/<nama> memakai NAMA folder game, jadi pekerjaan terjemahan ikut tanpa diubah.

NAMA_DIR_GAME = "_game"
DIR_GAME = os.path.join(ROOT, NAMA_DIR_GAME)
FILE_PINDAH_GAME = os.path.join(KERJA, "pindah_game.json")
LOG_PINDAH_GAME = os.path.join(KERJA, "pindah_folder_game.log")
KUNCI_PINDAH_SELESAI = "folder_game_dipindah"
# folder di akar yang bukan game walau isinya mirip (paket RTP dipakai bersama, kode program)
BUKAN_GAME_AKAR = {"rtp2000", "rtp2003", "rtp", "penerjemah_bagian", "tests", "android", "__pycache__"}


def akar_game():
    """Tempat game dicari, berurutan: _game/ lalu folder kerja (game lama / Termux / PC)."""
    return [DIR_GAME, ROOT]


def folder_teratas_game():
    """[(nama, path)] semua subfolder teratas di _game/ dan di folder kerja yang mungkin game
    (tanpa folder tersembunyi, berawalan '_' dan folder program)."""
    hasil, sudah = [], set()
    for akar in akar_game():
        try:
            isi = sorted(os.listdir(akar))
        except OSError:
            continue
        for nama in isi:
            p = os.path.join(akar, nama)
            if nama.startswith((".", "_")) or nama.lower() in BUKAN_GAME_AKAR or not os.path.isdir(p):
                continue
            k = os.path.normcase(os.path.realpath(p))
            if k in sudah:
                continue
            sudah.add(k)
            hasil.append((nama, p))
    return hasil


def ada_folder_game(nama):
    """True bila nama folder game itu sudah dipakai, di _game/ ataupun lepas di folder kerja."""
    return any(os.path.lexists(os.path.join(a, nama)) for a in akar_game())


def folder_game_baru(nama):
    """Path untuk game BARU bernama `nama` di _game/ (nama dibuat aman; ditambah _2, _3 ... bila sudah ada)."""
    dasar = aman_nama(nama) or "game"
    os.makedirs(DIR_GAME, exist_ok=True)
    cal, n = dasar, 1
    while ada_folder_game(cal):
        n += 1
        cal = f"{dasar}_{n}"
    return os.path.join(DIR_GAME, cal)


def cari_folder_game(nama):
    """Path folder game bernama `nama` (di _game/ dulu, lalu di folder kerja), None bila tidak ada."""
    for a in akar_game():
        p = os.path.join(a, nama)
        if os.path.isdir(p):
            return p
    return None


def _baca_json_aman(path):
    try:
        return baca_json(path) if os.path.exists(path) else None
    except (OSError, ValueError):
        return None


def _ganti_awalan(nilai, peta):
    """Ganti path lama -> baru di dalam nilai pengaturan (str / list / dict, bertingkat). -> (nilai, berubah)"""
    if isinstance(nilai, str):
        for lama, baru in peta.items():
            if nilai == lama:
                return baru, True
            if nilai.startswith(lama + os.sep):
                return baru + nilai[len(lama):], True
        return nilai, False
    if isinstance(nilai, list):
        ubah = False
        out = []
        for x in nilai:
            y, u = _ganti_awalan(x, peta)
            out.append(y)
            ubah = ubah or u
        return out, ubah
    if isinstance(nilai, dict):
        ubah = False
        out = {}
        for k, x in nilai.items():
            k2, uk = _ganti_awalan(k, peta)
            y, u = _ganti_awalan(x, peta)
            out[k2] = y
            ubah = ubah or u or uk
        return out, ubah
    return nilai, False


def ganti_path_tersimpan(peta):
    """Sesuaikan path game yang tersimpan (pengaturan.json, lanjut_kuota.json) setelah folder dipindah.
    -> daftar nama berkas yang diubah."""
    if not peta:
        return []
    diubah = []
    ubah_set = False
    for k in list(SET):
        baru, u = _ganti_awalan(SET[k], peta)
        if u:
            SET[k] = baru
            ubah_set = True
    if ubah_set:
        simpan_pengaturan()
        diubah.append(os.path.basename(FILE_SET))
    f = file_lanjut_kuota()
    d = _baca_json_aman(f)
    if isinstance(d, dict):
        baru, u = _ganti_awalan(d, peta)
        if u:
            tulis_atomik(f, json.dumps(baru, ensure_ascii=False, indent=1).encode("utf-8"))
            diubah.append(os.path.basename(f))
    return diubah


def peta_pindah_game():
    """{path_lama: path_baru} semua game yang pernah dipindah ke _game/ (untuk menyesuaikan data di tampilan)."""
    d = _baca_json_aman(FILE_PINDAH_GAME)
    return dict(d.get("pindah") or {}) if isinstance(d, dict) else {}


def pindahkan_game_lama(paksa=False, nama_saja=None):
    """Pindahkan SEKALI semua folder game yang masih lepas di folder kerja ke _game/.
    Aman: hanya folder yang dikenali sebagai game; nama yang sudah ada di _game/ tidak ditimpa (dibiarkan);
    folder lain dibiarkan di tempatnya. Semua dicatat di _kerja/pindah_folder_game.log dan pindah_game.json,
    lalu path tersimpan disesuaikan. nama_saja: hanya folder itu (sudah dikenali pemanggil, termasuk game di subfolder). -> {"pindah": [(lama, baru)], "dibiarkan": [(nama, alasan)]} atau None
    bila sudah pernah dijalankan."""
    if SET.get(KUNCI_PINDAH_SELESAI) and not paksa:
        return None
    pindah, dibiarkan = [], []
    try:
        isi = sorted(os.listdir(ROOT))
    except OSError:
        isi = []
    for nama in isi:
        p = os.path.join(ROOT, nama)
        if nama.startswith((".", "_")) or nama.lower() in BUKAN_GAME_AKAR or not os.path.isdir(p):
            continue
        if nama_saja is not None and nama not in nama_saja:
            continue
        if os.path.islink(p):
            dibiarkan.append((nama, "tautan (symlink), tidak dipindah"))
            continue
        try:
            dikenali = nama_saja is not None or bool(deteksi_game(p))
        except Exception:
            dikenali = False
            catat_galat_diam()
        if not dikenali:
            dibiarkan.append((nama, "bukan game yang dikenali"))
            continue
        tujuan = os.path.join(DIR_GAME, nama)
        if os.path.lexists(tujuan):
            dibiarkan.append((nama, "nama yang sama sudah ada di " + NAMA_DIR_GAME + "/, tidak ditimpa"))
            continue
        try:
            os.makedirs(DIR_GAME, exist_ok=True)
            os.rename(p, tujuan)
        except OSError as e:
            dibiarkan.append((nama, f"gagal dipindah ({e})"))
            continue
        pindah.append((p, tujuan))
    peta = dict(pindah)
    berkas = ganti_path_tersimpan(peta)
    if pindah:
        lama = peta_pindah_game()
        for a, b in list(lama.items()):          # pindahan berantai: tetap menunjuk ke tempat terbaru
            if b in peta:
                lama[a] = peta[b]
        lama.update(peta)
        tulis_atomik(FILE_PINDAH_GAME, json.dumps({"waktu": time.strftime("%Y-%m-%d %H:%M:%S"), "pindah": lama},
                                                  ensure_ascii=False, indent=1).encode("utf-8"))
    if pindah or dibiarkan:
        os.makedirs(KERJA, exist_ok=True)
        with open(LOG_PINDAH_GAME, "a", encoding="utf-8") as f:
            f.write(f"== {time.strftime('%Y-%m-%d %H:%M:%S')} pindah folder game ke {NAMA_DIR_GAME}/ ==\n")
            for a, b in pindah:
                f.write(f"DIPINDAH  {a} -> {b}\n")
            for n, alasan in dibiarkan:
                f.write(f"DIBIARKAN {n}: {alasan}\n")
            if berkas:
                f.write("Path disesuaikan di: " + ", ".join(berkas) + "\n")
    SET[KUNCI_PINDAH_SELESAI] = True
    simpan_pengaturan()
    return {"pindah": pindah, "dibiarkan": dibiarkan}
