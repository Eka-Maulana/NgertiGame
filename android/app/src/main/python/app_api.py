"""Jembatan antara tampilan aplikasi (WebView) dan penerjemah.py.

Semua fungsi publik dipanggil lewat panggil(nama, args_json) dan mengembalikan JSON.
Pekerjaan panjang (ekstrak, terjemah, inject, ...) berjalan di thread sendiri: keluarannya ditampung,
dan setiap pertanyaan (input()) diteruskan ke tampilan lalu menunggu jawaban.
"""
import builtins
import contextlib
import ctypes
import io
import json
import os
import re
import shutil
import sys
import threading
import time
import traceback
import warnings
import zipfile

warnings.simplefilter("ignore", ResourceWarning)   # peringatan teknis Python, bukan untuk pengguna

P = None                  # modul penerjemah (diimpor di siapkan)
_ROOT = ""
_ROOT_LAMA = ""            # folder kerja sebelum siapkan() terakhir (tampilan dibuat ulang = folder sama)
_PINDAH_GAME = None        # hasil pindahkan_game_lama() saat aplikasi dibuka (None = tidak ada yang dijalankan)
_DIR_PY = os.path.dirname(os.path.abspath(__file__))


# ---------------------------------------------------------------- persiapan
def _pasang_cadangan():
    """Paket C yang mungkin tidak ada di Android diganti versi murni Python (lz4).
    brotli TIDAK dipasang global (lihat _brotli_cadangan.py): bila urllib3 melihat modul "brotli",
    ia meminta respons terkompresi br dari server (mis. Groq/Cloudflare) yang tidak bisa dibuka cadangan."""
    cad = os.path.join(_DIR_PY, "_cadangan")
    for nama in ("lz4.block",):
        try:
            __import__(nama)
        except Exception:
            if cad not in sys.path:
                sys.path.append(cad)
            for k in [k for k in sys.modules if k == nama.split(".")[0] or k.startswith(nama.split(".")[0] + ".")]:
                del sys.modules[k]
            __import__(nama)


_PEMBUNGKUS = ""


def atur_pembungkus(path):
    """Kotlin: lokasi templat APK game HTML5 (assets/pembungkus.apk yang sudah disalin ke folder aplikasi)."""
    global _PEMBUNGKUS
    _PEMBUNGKUS = str(path or "")
    if P is not None:
        P.TEMPLAT_PEMBUNGKUS = _PEMBUNGKUS


# Catatan waktu (optimalisasi): lama memuat modul dan panggilan yang paling lambat, ikut di laporan Kirim log.
WAKTU = {"muat_modul": None, "panggil": {}}


def _catat_waktu(nama, dt):
    w = WAKTU["panggil"].setdefault(nama, {"n": 0, "maks": 0.0, "total": 0.0})
    w["n"] += 1
    w["total"] = round(w["total"] + dt, 3)
    w["maks"] = round(max(w["maks"], dt), 3)


_FAULT = [None]


def dir_crash():
    """Folder catatan crash aplikasi Android (filesDir/crash, ditulis CatatanCrash.kt) atau None di luar Android."""
    try:
        from java import jclass
        d = os.path.join(str(jclass("com.chaquo.python.Python").getPlatform().getApplication().getFilesDir().getAbsolutePath()), "crash")
        os.makedirs(d, exist_ok=True)
        return d
    except Exception:
        return None


def _pasang_faulthandler():
    """Crash di modul native Python (segfault, abort) ditulis ke crash/python_fault.log; saat aplikasi dibuka lagi
    CatatanCrash.kt memindahkannya jadi catatan crash dan pengguna ditawari mengirimnya."""
    if _FAULT[0] is not None:
        return
    d = dir_crash()
    if not d:
        return
    try:
        import faulthandler
        _FAULT[0] = open(os.path.join(d, "python_fault.log"), "a", buffering=1)
        faulthandler.enable(file=_FAULT[0], all_threads=True)
    except Exception:
        _FAULT[0] = False


def siapkan(root, dir_bin="", penanda=None):
    """Dipanggil sekali saat aplikasi dibuka (dan saat folder kerja diganti)."""
    global P, _ROOT, _ROOT_LAMA
    _ROOT_LAMA, _ROOT = _ROOT, os.path.abspath(root)
    os.makedirs(_ROOT, exist_ok=True)
    _DAFTAR["hasil"] = None
    os.environ["PENERJEMAH_ROOT"] = _ROOT
    os.environ.setdefault("COLUMNS", "46")
    os.environ["PENERJEMAH_APLIKASI"] = "1"
    if dir_bin and dir_bin not in os.environ.get("PATH", ""):
        os.environ["PATH"] = dir_bin + os.pathsep + os.environ.get("PATH", "")
    _pasang_cadangan()
    try:                                 # penyimpanan internal aplikasi (tanpa FUSE) untuk berkas sementara
        from java import jclass
        cache = str(jclass("com.chaquo.python.Python").getPlatform().getApplication().getCacheDir().getAbsolutePath())
        os.environ["NGERTI_CACHE"] = cache
        import tempfile
        tempfile.tempdir = os.path.join(cache, "tmp")
        os.makedirs(tempfile.tempdir, exist_ok=True)
    except Exception:
        pass
    _pasang_faulthandler()
    t0 = time.time()
    if P is not None and _proses_jalan() and _ROOT_LAMA == _ROOT:
        # Tampilan aplikasi dibuat ulang (mis. Android menutupnya saat di latar) sementara terjemahan masih berjalan:
        # modul TIDAK dimuat ulang, karena proses yang berjalan memakai modul dan pengaturan yang sama.
        if penanda is not None:
            P.PENANDA = penanda
        WAKTU["muat_modul"] = 0
        return {"versi": P.VERSI, "root": _ROOT}
    if P is None:
        import penerjemah as modul
        P = modul
    else:
        import importlib
        P = importlib.reload(P)
    WAKTU["muat_modul"] = round(time.time() - t0, 3)
    if penanda is not None:
        P.PENANDA = penanda
    if _PEMBUNGKUS:
        P.TEMPLAT_PEMBUNGKUS = _PEMBUNGKUS
    P.DAYA = _status_daya
    _pasang_tampilan()
    os.makedirs(P.KERJA, exist_ok=True)
    P.muat_pengaturan()
    if P.SET.get("bahasa_sumber") in P.BAHASA_SUMBER and not P.SET.get("saring_bahasa"):
        P.SET["saring_bahasa"] = True          # bahasa asal yang dipilih sebelum penyaringan ikut menyala di aplikasi
    if not os.path.exists(P.FILE_SET):
        P.simpan_pengaturan()
    global _PINDAH_GAME
    try:                                 # sekali saja: game yang masih lepas di folder kerja dipindah ke _game/
        _PINDAH_GAME = P.pindahkan_game_lama()
    except Exception:
        _PINDAH_GAME = None
        P.catat_galat_diam()
    return {"versi": P.VERSI, "root": _ROOT}


def _pasang_tampilan():
    """Di aplikasi, menu berkotak tidak dicetak sebagai teks: datanya dikirim ke tampilan (jadi tombol),
    dan kotak info dicetak polos tanpa garis (tidak rusak di layar sempit)."""
    def menu(judul, bagian, status=None, sorot=None, kaki=None):
        data = {"judul": str(judul), "status": [str(x) for x in (status or [])], "sorot": sorot,
                "kaki": str(kaki or ""), "bagian": []}
        for hj, items in bagian:
            data["bagian"].append({"judul": hj or "", "isi": [
                {"k": str(it[0]), "t": str(it[1]), "gaya": it[2] if len(it) > 2 else "",
                 "ket": it[3] if len(it) > 3 else ""} for it in items]})
        data["hasil"] = _hasil_sejak()
        print(f"\n■ {judul}")
        K.menu = data                     # setelah print: print membersihkan K.menu

    def kotak(judul, baris):
        print(f"\n■ {judul}")
        for b in baris:                   # rata kolom "Label      : isi" tak berguna di huruf proporsional
            print("  " + re.sub(r"^(\S[^:]*?)\s+:\s*", r"\1: ", str(b).strip()))

    P.UI.menu = menu
    P.UI.kotak = kotak

    # Bar progres: dikirim sebagai data (kartu progres di layar), tidak dicetak baris demi baris
    def gambar(self, paksa=False):
        e = self.eta()
        K.progres = {"judul": self.judul, "persen": self.persen, "teks": self.st + self.terlewat, "total": self.tt,
                     "batch": self.sb, "total_batch": self.tb, "lewat": self.terlewat,
                     "waktu": int(time.time() - self.mulai_t), "sisa": int(e) if e is not None else None,
                     "satuan": getattr(self, "satuan", "teks"), "satuan_batch": getattr(self, "satuan_batch", "bagian"),
                     "ket": getattr(self, "ket", "")}
        try:
            _rekam_progres(K.progres)
        except Exception:
            pass

    def selesai(self):
        gambar(self)
        print(f"{self.judul}: {self.persen}% ({self.st + self.terlewat}/{self.tt} {getattr(self, 'satuan', 'teks')})")
        P.UI.bar = None
        K.progres = None

    P.Progres.gambar = gambar
    P.Progres.selesai = selesai
    info_asli = P.UI.info

    def info(pesan):
        m = re.search(r"\[Limit/menit\]\s*(\S+?):(\S+) istirahat ~(\d+)", str(pesan))
        if m:                                   # tidak membanjiri layar: jadi status singkat di kartu progres
            K.status = f"{m.group(2).split('/')[-1]} sedang dibatasi ~{m.group(3)} dtk, model lain dipakai"
            K.status_t = time.time()
            return
        info_asli(pesan)

    P.UI.info = info


# ---------------------------------------------------------------- pengaturan AI (layar sendiri di aplikasi)
_JENIS_KEY = {"gemini": "gemini_keys", "groq": "groq_keys", "openrouter": "openrouter_keys"}


def _status_daya():
    """Baterai & suhu HP dari Android (siaran sticky ACTION_BATTERY_CHANGED). None bila tidak di Android."""
    try:
        from java import jclass
    except ImportError:
        return None
    ctx = jclass("com.chaquo.python.Python").getPlatform().getApplication()
    i = ctx.registerReceiver(None, jclass("android.content.IntentFilter")("android.intent.action.BATTERY_CHANGED"))
    if i is None:
        return None
    lv, sk = i.getIntExtra("level", -1), i.getIntExtra("scale", 100)
    suhu = i.getIntExtra("temperature", -1)
    termal = None
    try:                                         # Android 10+: status panas seluruh HP (0 normal .. 6 shutdown)
        if jclass("android.os.Build$VERSION").SDK_INT >= 29:
            termal = int(ctx.getSystemService("power").getCurrentThermalStatus())
    except Exception:
        termal = None
    return {"persen": int(lv * 100 / sk) if lv >= 0 and sk > 0 else None,
            "suhu": suhu / 10 if suhu > 0 else None, "cas": i.getIntExtra("plugged", 0) != 0, "termal": termal}


def atur_hemat_daya(nyala):
    P.SET["hemat_daya"] = bool(nyala)
    P.simpan_pengaturan()
    P._HEMAT[0] = 0
    return {"aktif": bool(nyala)}


def atur_sapaan(nyala):
    P.SET["pertahankan_sapaan"] = bool(nyala)
    P.simpan_pengaturan()
    return {"aktif": bool(nyala)}


def atur_bahasa_sumber(v):
    v = str(v or "").strip().capitalize()
    P.SET["bahasa_sumber"] = v if v in P.BAHASA_SUMBER else "otomatis"
    # bahasa asal dipilih = hanya bahasa itu yang diterjemahkan; teks berbahasa lain (mis. sisa kalimat Jepang di game
    # Inggris) dibiarkan apa adanya. Dulu pilihan ini di aplikasi tidak menyalakan penyaringan.
    P.SET["saring_bahasa"] = P.SET["bahasa_sumber"] != "otomatis"
    P.simpan_pengaturan()
    return {"bahasa_sumber": P.SET["bahasa_sumber"]}


_SLOT_UNITY = ("", "en", "ja", "zh", "ko", "fr", "de", "es", "ru", "pt", "it")


def atur_slot_unity(v):
    """Game Unity berbahasa banyak: slot bahasa yang ditulisi terjemahan ("" = slot bahasa sumber, seperti dulu)."""
    v = str(v or "").strip().lower()
    P.SET["unity_slot_bahasa"] = v if v in _SLOT_UNITY else ""
    P.simpan_pengaturan()
    return {"unity_slot": P.SET["unity_slot_bahasa"]}


def atur_bahasa_tujuan(v):
    P.SET["bahasa_tujuan"] = "Inggris" if str(v).lower() in ("inggris", "english", "en") else "Indonesia"
    P.simpan_pengaturan()
    return {"bahasa_tujuan": P.bahasa_tujuan()}


def pengaturan_ai():
    S = P.SET
    try:
        with P._kunci_pakai:
            harian = json.loads(json.dumps(P.baca_pakai_harian().get("key", {})))
    except Exception:
        harian = {}
    sekarang = time.time()

    def pakai(k):
        h = harian.get(P.sidik_key(k))
        if not h:
            return None
        lim = h.get("limit_t") or 0
        return {"req": h.get("req", 0), "token": h.get("token", 0), "gagal": h.get("gagal", 0),
                "habis": h.get("habis"), "habis_model": h.get("habis_model") or [], "ditolak": h.get("ditolak"),
                "limit_baru": bool(lim and sekarang - lim < 600), "terakhir": h.get("terakhir")}
    out = {j: [P.samarkan(k) for k in S.get(kk, [])] for j, kk in _JENIS_KEY.items()}
    out["pakai"] = {j: [pakai(k) for k in S.get(kk, [])] for j, kk in _JENIS_KEY.items()}
    return {**out,
            "or_gratis": bool(S.get("openrouter_gratis", True)),
            "hemat_daya": bool(S.get("hemat_daya", True)),
            "sapaan": bool(S.get("pertahankan_sapaan", True)), "bahasa_tujuan": P.bahasa_tujuan(), "bahasa_sumber": S.get("bahasa_sumber", "otomatis"),
            "unity_slot": S.get("unity_slot_bahasa", ""),
            "lanjut_otomatis": bool(S.get("lanjut_otomatis", True)),
            "utama": S.get("penyedia_utama", "gemini"),
            "lain": len(S.get("penyedia_lain", [])),
            "reset_kuota": P.waktu_reset_kuota()}


def tambah_key(jenis, key):
    key = P.bersihkan_key(key)          # juga membuang karakter tak terlihat (mis. U+200E) yang ikut tersalin
    if jenis not in _JENIS_KEY:
        raise ValueError("Jenis tidak dikenal.")
    if len(key) < 20:
        raise ValueError("Itu bukan API key (terlalu pendek). Salin seluruh key dari situs penyedia lalu tempel.")
    awal = {"gemini": ("AIza", "AQ."), "groq": ("gsk_",), "openrouter": ("sk-or-",)}[jenis]      # Gemini: AQ. = format baru AI Studio (2026)
    peringatan = "" if key.startswith(awal) else (f"Catatan: key {jenis} biasanya diawali {' atau '.join(awal)}. "
                                                   "Pastikan tidak tertukar.")
    daftar = P.SET.setdefault(_JENIS_KEY[jenis], [])
    if key in daftar:
        raise ValueError("Key ini sudah tersimpan.")
    daftar.append(key)
    P.simpan_pengaturan()
    return {"pesan": "API key tersimpan.", "peringatan": peringatan, **pengaturan_ai()}


def hapus_key(jenis, nomor):
    daftar = P.SET.get(_JENIS_KEY.get(jenis, ""), [])
    if not 0 <= int(nomor) < len(daftar):
        raise ValueError("Key tidak ditemukan.")
    del daftar[int(nomor)]
    P.simpan_pengaturan()
    return pengaturan_ai()


def atur_or_gratis(nyala):
    P.SET["openrouter_gratis"] = bool(nyala)
    P.simpan_pengaturan()
    return pengaturan_ai()


def atur_penyedia(nama):
    if nama not in _JENIS_KEY:
        raise ValueError("Penyedia tidak dikenal.")
    P.SET["penyedia_utama"] = nama
    P.simpan_pengaturan()
    return pengaturan_ai()


# ---------------------------------------------------------------- panggilan cepat (sinkron)
def _dalam_root(path):
    p = os.path.realpath(path)
    r = os.path.realpath(_ROOT)
    if not (p == r or p.startswith(r + os.sep)):
        raise ValueError("Berkas di luar folder kerja tidak boleh dibuka.")
    return p


def info():
    alat = {k: bool(shutil.which(k)) for k in ("ffmpeg", "pngquant", "optipng")}
    try:                                   # cukup cek ada/tidak: mengimpor UnityPy memperlambat aplikasi dibuka
        import importlib.util
        unity = importlib.util.find_spec("UnityPy") is not None
    except Exception:
        unity = False
    return {"versi": P.VERSI, "root": _ROOT, "alat": alat, "unity": unity, "ruby": bool(shutil.which("ruby")),
            "ada_key": bool(P.SET.get("gemini_keys") or P.SET.get("groq_keys") or P.SET.get("openrouter_keys")
                           or P.SET.get("penyedia_lain"))}


def _proses_jalan():
    """Ada proses (terjemahan, inject, dll.) yang sedang berjalan atau menunggu di antrean."""
    return not K.selesai or bool(K.antre) or K.pindah


def _persen(pr, ringan=False):
    try:
        baris, sorot = P.status_game(pr, ringan=ringan)
    except Exception as e:
        return [f"Status tidak terbaca: {e}"], None, None
    c = P._CACHE_STATUS.get(pr.file_json)
    persen = None
    if c and P.ada_teks(pr):
        _, total, isi, _ = c
        persen = int(100 * isi / total) if total else 0
    return baris, sorot, persen


_KUNCI_TAMBAHAN = "folder_game_aplikasi"      # folder game di luar folder kerja yang dipilih pengguna


def _cari_game_dalam(folder, maks=4):
    """SEMUA game di bawah sebuah folder (mis. hasil ekstrak ZIP: Game/Game/www, atau folder kumpulan
    beberapa game). Folder yang sudah dikenali sebagai game tidak ditelusuri lebih dalam."""
    hasil = []
    for r, ds, _ in os.walk(folder):
        if r[len(folder):].count(os.sep) >= maks:
            ds[:] = []
            continue
        lanjut = []
        for x in sorted(x for x in ds if not x.startswith((".", "_"))):
            p = os.path.join(r, x)
            if P.deteksi_game(p):
                hasil.append(p)
            else:
                lanjut.append(x)
        ds[:] = lanjut
    return hasil


def _info_game(folder, d, catatan=""):
    g = {"nama": os.path.basename(folder), "folder": folder, "engine": d["engine"], "varian": d.get("varian") or "",
         "mesin": P.NAMA_MESIN.get(d["engine"], d["engine"] if d["engine"] != "?" else "dalam kemasan"),
         "apk": os.path.isfile(os.path.join(folder, P.APK_INFO)), "persen": None, "diekstrak": False,
         "web": d["engine"] in P.MESIN_WEB + ("RM2K",) and not os.path.isfile(os.path.join(folder, P.APK_INFO)),
         "catatan": catatan, "tambahan": False, "perlu_cek": d["engine"] in P.SINTAKS_DIJAGA,
         "eksperimental": d["engine"] in P.MESIN_EKSPERIMENTAL}
    try:
        pr = P.Proyek(folder)
        pr.engine, pr.varian, pr.root = d["engine"], d.get("varian"), d.get("root")
        if P.ada_teks(pr):
            g["diekstrak"] = True
            g["persen"] = _persen(pr, ringan=_proses_jalan())[2]   # selama proses jalan: angka terakhir, tanpa muat teks
    except Exception:
        pass
    return g


# Hasil daftar() disimpan: di HP memindai folder game (penyimpanan bersama lewat FUSE) bisa makan 1-2 detik, padahal
# daftar dipanggil setiap pindah ke tab Game / aplikasi dibuka lagi. Dibuang saat ada perubahan (panggilan yang
# mengubah sesuatu, proses selesai) atau sudah lama; muat=segar memindai ulang (tombol Segarkan, aplikasi dibuka lagi).
_DAFTAR = {"hasil": None, "t": 0.0}
# panggilan yang hanya membaca: tidak membuang daftar tersimpan
_TANPA_UBAH = {"daftar", "info", "sampul", "sampul_banyak", "status", "latar_ambil", "latar_mulai", "ringkas_proses", "ambil",
               "pengaturan_ai", "opsi_lanjut", "lanjut_kuota_info", "mesin_info", "penyedia_lain_daftar", "daftar_teks",
               "baca", "atur_lebar", "jelajah", "aktivitas_data", "ruang_data", "crash_daftar", "plugin_daftar",
               "kamus_global_data", "istilah_data", "mutu_data", "tokoh_data", "tokoh_isi_ai", "ringkasan_game", "ed_info", "ed_statistik", "mutu_terakhir", "banyak", "terhenti", "antre_daftar",
               "ed_cakupan", "ed_cari", "gbr_daftar", "gbr_kecil", "gbr_pratinjau", "gbr_folder", "pj_daftar", "pj_buka",
               "porting_daftar", "kunci_daftar", "core_pratinjau", "asisten_daftar", "kompres_kira", "kompres_cukup",
               "asisten_lewati_uji"}


def _hanya_baca(nama):
    # mengganti pengaturan tidak mengubah daftar game (kecuali opsi_lanjut: area kerja), jadi foldernya tidak dipindai ulang
    return nama in _TANPA_UBAH or (nama.startswith("atur_") and nama != "atur_opsi_lanjut") or nama in ("tambah_key", "hapus_key")


def daftar_basi():
    _DAFTAR["hasil"] = None


def daftar(segar=True):
    """Daftar game. Aplikasi memanggil daftar(false): hasil tersimpan dipakai bila masih berlaku."""
    h, umur = _DAFTAR["hasil"], time.time() - _DAFTAR["t"]
    if h is not None and not segar and umur < (20 if _proses_jalan() else 300):
        return {**h, "info": info()}
    h = _DAFTAR["hasil"] = _daftar()
    _DAFTAR["t"] = time.time()
    return {**h, "info": info()}           # satu panggilan untuk satu layar: ada_key dibaca segar


def _daftar():
    games, lain, sudah, lepas = [], [], set(), []

    def kunci(p):
        return os.path.normcase(os.path.realpath(p))

    for nama, p in P.folder_teratas_game():      # _game/ dulu, lalu game lama yang masih lepas di folder kerja
        d = P.deteksi_game(p)
        if d:
            games.append(_info_game(p, d))
            sudah.add(kunci(p))
            if os.path.dirname(p) != P.DIR_GAME:
                lepas.append(nama)
            continue
        dalam = _cari_game_dalam(p)
        if dalam:
            for q in dalam:
                games.append(_info_game(q, P.deteksi_game(q), "ditemukan di " + os.path.relpath(q, _ROOT)))
                sudah.add(kunci(q))
            if os.path.dirname(p) != P.DIR_GAME:
                lepas.append(nama)
            continue
        try:
            isi = [x for x in os.listdir(p) if not x.startswith(".")]
        except OSError:
            isi = []
        lain.append({"nama": nama, "path": p, "alasan": "folder kosong" if not isi else
                     "engine game tidak dikenali (" + ", ".join(sorted(isi)[:4]) + (", ..." if len(isi) > 4 else "") + ")"})
    for p in list(P.SET.get(_KUNCI_TAMBAHAN, [])):
        if kunci(p) in sudah or not os.path.isdir(p):
            continue
        d = P.deteksi_game(p)
        if d:
            g = _info_game(p, d, "di " + p)
            g["tambahan"] = True
            games.append(g)
            sudah.add(kunci(p))
    apks = [{"nama": os.path.basename(a), "path": a, "ukuran": P.fmt_ukuran(os.path.getsize(a))}
            for a in P.daftar_apk() if kunci(P.folder_untuk_apk(a)) not in sudah]
    hasil = {"games": games, "lain": lain, "apks": apks, "root": _ROOT, "dir_game": P.DIR_GAME,
             "pindah": P.peta_pindah_game(), "lepas": lepas}
    if _PINDAH_GAME and _PINDAH_GAME.get("pindah"):
        hasil["info_pindah"] = {"jumlah": len(_PINDAH_GAME["pindah"]), "dibiarkan": len(_PINDAH_GAME["dibiarkan"]),
                                "log": os.path.relpath(P.LOG_PINDAH_GAME, _ROOT)}
    return hasil


def rapikan_folder_game():
    """Game yang masih lepas di folder kerja (disalin sesudah pemindahan pertama) dipindah ke _game/ atas permintaan pengguna.
    -> {"jumlah", "dibiarkan": [[nama, alasan]], "log"}"""
    if _proses_jalan():
        raise RuntimeError("Masih ada proses yang berjalan. Tunggu selesai, lalu coba lagi.")
    h = P.pindahkan_game_lama(paksa=True, nama_saja=set(_daftar()["lepas"]))
    daftar_basi()
    return {"jumlah": len(h["pindah"]), "dibiarkan": [list(x) for x in h["dibiarkan"]], "log": os.path.relpath(P.LOG_PINDAH_GAME, _ROOT)}


def jelajah(path=""):
    """Isi sebuah folder untuk pemilih folder: subfolder + tanda game."""
    awal = "/storage/emulated/0"
    path = os.path.realpath(path) if path and os.path.isdir(path) else _ROOT
    try:
        nama = sorted(x for x in os.listdir(path) if not x.startswith(".") and os.path.isdir(os.path.join(path, x)))
    except OSError as e:
        raise ValueError(f"Folder tidak bisa dibuka: {e}")
    folder = []
    for x in nama[:400]:
        p = os.path.join(path, x)
        try:
            d = P.deteksi_game(p)
        except Exception:
            d = None
        folder.append({"nama": x, "path": p,
                       "game": (P.NAMA_MESIN.get(d["engine"], d["engine"]) if d else "")})
    induk = os.path.dirname(path)
    if not path.startswith(awal) or path == awal:
        induk = awal if path != awal and os.path.isdir(awal) else ""
    d = P.deteksi_game(path)
    return {"path": path, "induk": induk, "folder": folder, "root": _ROOT,
            "game": P.NAMA_MESIN.get(d["engine"], d["engine"]) if d else ""}


def pakai_folder(path):
    """Tambahkan folder game pilihan pengguna ke daftar (boleh di luar folder kerja)."""
    path = os.path.realpath(path)
    if not P.deteksi_game(path):
        dalam = _cari_game_dalam(path)
        if not dalam:
            raise ValueError("Di folder ini tidak ditemukan game yang dikenali (RPG Maker, TyranoScript, Ren'Py, "
                             "KiriKiri, Godot, Unity). Pilih folder yang berisi file game-nya.")
        path = dalam[0]
    if os.path.dirname(path) not in (os.path.realpath(_ROOT), os.path.realpath(P.DIR_GAME)):
        daf = P.SET.setdefault(_KUNCI_TAMBAHAN, [])
        if path not in daf:
            daf.append(path)
            P.simpan_pengaturan()
    return {"folder": path, "nama": os.path.basename(path)}


def pakai_folder_induk(path):
    """Tambah massal: setiap subfolder yang berisi game ikut ditambahkan."""
    path = os.path.realpath(path)
    tambah = []
    for x in sorted(os.listdir(path)):
        p = os.path.join(path, x)
        if x.startswith((".", "_")) or not os.path.isdir(p):
            continue
        try:
            tambah.append(pakai_folder(p)["nama"])
        except ValueError:
            pass
    if not tambah:
        raise ValueError("Tidak ada subfolder berisi game yang dikenali di folder ini.")
    return {"jumlah": len(tambah), "nama": tambah}


def lupakan_folder(path):
    daf = P.SET.get(_KUNCI_TAMBAHAN, [])
    if path in daf:
        daf.remove(path)
        P.simpan_pengaturan()
    return True


def status(folder):
    d = P.deteksi_game(folder)
    if not d:
        raise ValueError("Game tidak dikenali lagi (folder dipindah atau dihapus?).")
    pr = P.Proyek(folder)
    pr.engine, pr.varian, pr.root = d["engine"], d.get("varian"), d.get("root")
    baris, sorot, persen = _persen(pr)
    hasil = []
    if os.path.isdir(P.DIR_APK_HASIL):
        stem = ""
        f_info = os.path.join(folder, P.APK_INFO)
        if os.path.exists(f_info):
            stem = os.path.splitext(os.path.basename(P.baca_json(f_info).get("apk", "")))[0]
        for f in sorted(os.listdir(P.DIR_APK_HASIL)):
            p = os.path.join(P.DIR_APK_HASIL, f)
            if ((stem and f.startswith(stem + "_id.")) or f == os.path.basename(P.file_apk_web(pr))) and os.path.isfile(p):
                hasil.append({"nama": f, "path": p, "ukuran": P.fmt_ukuran(os.path.getsize(p)),
                              "waktu": time.strftime("%d-%m %H:%M", time.localtime(os.path.getmtime(p)))})
    return {"nama": pr.nama, "folder": folder, "engine": pr.engine, "varian": pr.varian or "",
            "mesin": P.NAMA_MESIN.get(pr.engine, pr.engine), "apk": P.dari_apk(pr), "baris": baris,
            "eksperimental": pr.engine in P.MESIN_EKSPERIMENTAL,
            "perlu_cek": pr.engine in P.SINTAKS_DIJAGA,     # teks bercampur kode: hasil otomatis perlu diperiksa
            "bisa_web": pr.engine in P.MESIN_WEB and not P.dari_apk(pr), "uji_main": pr.engine in P.MESIN_WEB, "templat_web": bool(P.templat_pembungkus()),
            "bisa_easyrpg": pr.engine == "RM2K" and not P.dari_apk(pr),
            "bisa_porting": pr.engine == "GODOT" and not P.dari_apk(pr), "plugin_easyrpg": P.plugin_terpasang("easyrpg") is not None,
            "pemutar": _pemutar_untuk(pr.engine),
            "sorot": sorot, "persen": persen, "diekstrak": bool(P.ada_teks(pr)), "teks": pr.dir_teks,
            "hasil_apk": hasil, "periksa": os.path.exists(pr.file_periksa),
            "diinject": P.sudah_terpasang(pr), "ada_asli": os.path.isdir(pr.asli), "ada_ringkasan": os.path.exists(P.file_ringkas(pr)),
            "ada_pengganti": _ada_berkas(P.folder_gambar(pr)), "rgss": pr.engine == "RGSS" or bool(re.search(r"xp|vx", pr.varian or "", re.I)),
            "folder_info": _folder_info(pr), "hasil_kompres": _hasil_kompres(pr), "gbr": _gbr_ringkas(pr),
            "terhenti": _terhenti_aman(folder), "cek_bahasa": _cek_bahasa(pr), "rapi_lama": _rapi_lama(pr), "rapi_jalan": pr.kerja in _RAPI_JALAN,
            "alur": _alur_aman(pr, folder, persen)}


def _tahap_kini():
    """'Tahap 4/6 · Cek kualitas' selama Jalankan semua (None di proses lain)."""
    tk = dict(getattr(P, "TAHAP_KINI", None) or {})
    if K.selesai or not tk.get("nama") or not tk.get("no"):
        return None
    return f"Tahap {tk['no']}/{tk['total']} · {tk['nama']}"


def _alur_aman(pr, folder, persen):
    try:
        return _alur(pr, folder, persen)
    except Exception:
        return None


_ST_TERHENTI = {"pilihan:A", "pilihan:2"}


# proses yang dijalankan sendiri (bukan Jalankan semua) -> tahap yang ditandai 'sedang berjalan' di layar game
_TAHAP_PILIHAN = {"pilihan:1": "ekstrak", "pilihan:2": "terjemah", "pilihan:3": "inject", "pilihan:K": "apk",
                  "pilihan:Q": "cek", "pilihan:P": "poles"}


def _alur(pr, folder, persen):
    """Tahap 'Jalankan semua' untuk layar game: tiap tahap selesai/sedang/terhenti/dilewati/belum, tahap tempat tombol
    Lanjutkan mulai, dan sebab berhentinya. Poles opsional (tidak ikut Jalankan semua) ditampilkan terpisah."""
    rec = P.baca_alur(pr)
    e = getattr(K, "rekam", None)
    jalan_kini = bool(e) and e.get("folder") == folder and not K.selesai
    diekstrak, diinject = bool(P.ada_teks(pr)), bool(P.sudah_terpasang(pr))
    mode = P.SET.get("mode_terjemahan") if P.SET.get("mode_terjemahan") in P.MODE_TL else "seimbang"
    cek_mati = str(P.SET.get("cek_kualitas", "otomatis")).lower() in ("mati", "false", "0", "off")
    h = _tl_hitung(folder) if diekstrak else None
    sisa = (h[1] - h[0]) if h else 0
    aktif = rec.get("_aktif")
    kini, ket_kini = None, ""                     # tahap yang sedang berjalan sekarang + kemajuannya
    if jalan_kini:
        kini = _TAHAP_PILIHAN.get(e.get("kunci"))
        if kini in (None, "terjemah") and (rec.get(aktif) or {}).get("st") == "jalan":
            kini = aktif                          # Jalankan semua / Terjemahkan: tahapnya dicatat prosesnya sendiri
        pg = K.progres or {}
        if pg.get("total"):
            ket_kini = f"{pg.get('judul') or ''} {_angka(pg.get('teks') or 0)}/{_angka(pg['total'])}".strip()
    out = []
    for k, nama in P.ALUR:
        if k == "apk" and not P.dari_apk(pr):
            continue
        r = rec.get(k) or {}
        st, ket = "belum", ""
        if k == "ekstrak":
            st = "ok" if diekstrak else st
        elif k == "istilah":
            st = "ok" if os.path.exists(P.file_ringkas(pr)) or r.get("st") == "ok" else st
        elif k == "terjemah":
            if persen == 100 or (h and h[0] >= h[1]):
                st = "ok"
            elif persen:
                st, ket = "sebagian", f"{persen}%" + (f" · {_angka(sisa)} baris belum" if sisa else "")
        elif k == "cek":
            if cek_mati and r.get("st") not in ("ok", "gagal", "tunda"):      # QC yang dijalankan sendiri tetap tercatat
                st, ket = "lewat", f"dilewati (mode {P.NAMA_MODE_TL.get(mode, mode)})"
            elif r.get("st") in ("ok", "gagal", "lewat"):
                st = r["st"]
            elif r.get("st") == "tunda":          # sebagian baris belum dicek (kuota pengecek habis)
                st, ket = "terhenti", r.get("ket") or "belum semua baris dicek"
            elif sisa:
                ket = "menunggu semua baris terisi"
        elif k == "inject":
            st = "ok" if diinject else ("gagal" if r.get("st") == "gagal" else st)
        elif k == "apk":
            st = r.get("st") if r.get("st") in ("ok", "gagal") else st
        if st == "gagal" and not ket:
            ket = r.get("ket") or "ada masalah"
        if kini == k:
            st, ket = "jalan", "sedang berjalan" + (f" · {ket_kini}" if ket_kini else "")
        elif aktif == k and r.get("st") == "jalan" and st not in ("lewat", "terhenti"):
            st = "jalan" if jalan_kini else "terhenti"
        out.append({"kunci": k, "nama": nama, "st": st, "ket": ket})
    # sebab & posisi berhenti dari catatan proses terhenti (Jalankan semua / Terjemahkan)
    th = None
    for kunci in ("pilihan:A",):
        x = (_baca_terhenti().get(folder) or {}).get(kunci)
        if x and _masih_relevan(x) and not (x.get("status") == "berjalan" and x.get("sesi") == _SESI and not K.selesai):
            th = x if not th or (x.get("waktu") or 0) > (th.get("waktu") or 0) else th
    berhenti = None
    if th and not jalan_kini:
        kt = _ket_terhenti(th)
        pg = th.get("progres") or {}
        posisi = ""
        if pg.get("judul") and pg.get("total"):
            posisi = f"{pg['judul']} {_angka(pg.get('teks') or 0)}/{_angka(pg['total'])}"
        berhenti = {"sebab": kt.get("sebab") or "", "waktu": time.strftime("%d-%m %H.%M", time.localtime(th.get("waktu") or 0)),
                    "posisi": posisi, "kunci": th.get("kunci")}
        for x in out:
            if x["st"] == "terhenti" and posisi and (rec.get(x["kunci"]) or {}).get("st") != "tunda":
                x["ket"] = posisi
    if not any(x["st"] == "terhenti" for x in out) and berhenti:
        # catatan lama tanpa alur.json: tahap pertama yang belum selesai dianggap tempat berhenti
        y = next((x for x in out if x["st"] in ("belum", "sebagian")), None)
        if y:
            y["st"], y["ket"] = "terhenti", berhenti["posisi"] or y["ket"]
    mulai = next((x for x in out if x["st"] not in ("ok", "lewat")), None)
    lanjut = None
    if diekstrak and mulai and any(x["st"] in ("ok", "sebagian", "terhenti", "gagal") for x in out):
        sesudah = [x["nama"] for x in out[out.index(mulai) + 1:] if x["st"] != "lewat"]
        if mulai["kunci"] == "terjemah" and sisa:
            tombol, awal = f"Lanjutkan terjemahan ({_angka(sisa)} baris)", f"{_angka(sisa)} baris yang belum diterjemahkan dikerjakan dulu"
        else:
            tombol, awal = f"Lanjutkan dari {mulai['nama']}", mulai["nama"]
            if sisa and mulai["kunci"] != "ekstrak":
                awal = f"{_angka(sisa)} baris yang belum diterjemahkan dicoba lagi dulu, lalu " + mulai["nama"]
        lanjut = {"tombol": tombol, "dari": mulai["kunci"],
                  "ket": "Terjemahan dan hasil cek yang sudah ada tidak diulang (teks game hanya dibaca ulang bila file gamenya berubah). "
                         + awal + (" → " + " → ".join(sesudah) if sesudah else "") + "."}
    pol = None
    try:
        ph = _poles_hitung(folder) if diekstrak else None
        if ph and ph[1]:
            pol = {"selesai": ph[0], "total": ph[1]}
        if kini == "poles":
            pol = dict(pol or {"selesai": 0, "total": 0}, jalan=True, ket="sedang berjalan" + (f" · {ket_kini}" if ket_kini else ""))
    except Exception:
        pass
    return {"tahap": out, "lanjut": lanjut, "berhenti": berhenti, "poles": pol, "berjalan": jalan_kini}


_RAPI_JALAN = set()


def _rapi_latar(pr):
    if pr.kerja in _RAPI_JALAN or _proses_jalan() or not P.ada_teks(pr):
        return
    _RAPI_JALAN.add(pr.kerja)

    def kerja():
        try:
            P.rapikan_lama_latar(pr, boleh=lambda: not _proses_jalan())
        except Exception:
            P.catat_galat_diam()
        finally:
            _RAPI_JALAN.discard(pr.kerja)
    threading.Thread(target=kerja, daemon=True, name="rapi-lama").start()


def _rapi_lama(pr):
    """Terjemahan dari versi lama: dirapikan sekali tanpa AI (kurung/kutip, ringkasan berisi penolakan); kalimat yang
    isinya penolakan AI ditampilkan sebagai kartu di layar game -> {kurung, tolak} atau None."""
    try:
        f = P._file_rapi(pr)
        d = P.baca_json(f) if os.path.exists(f) else {}
        if d.get("versi") != P.RAPI_VERSI:
            _rapi_latar(pr)              # game besar: puluhan detik di HP, jadi tidak boleh menahan layar game
            return None
    except Exception:
        P.catat_galat_diam()
        return None
    if d and d.get("tutup"):
        d = {**d, "tolak": 0}
    letak = 0 if not d or d.get("letak_tutup") else (d.get("letak") or 0) + (d.get("letak_sisa") or 0)
    if not d or not ((d.get("tolak") or 0) > 0 or (d.get("sudut") or 0) > 0 or letak):
        return None
    return {"sudut": int(d.get("sudut") or 0), "sudut_pulih": int(d.get("sudut_pulih") or 0), "tolak": int(d.get("tolak") or 0), "kurung": int(d.get("kurung") or 0), "ringkasan": bool(d.get("ringkasan")),
            "letak": int(d.get("letak") or 0) if letak else 0, "letak_sisa": int(d.get("letak_sisa") or 0) if letak else 0}


def rapi_lama_tutup(folder, sudut=False):
    P.catat_rapi_lama(_pr_data(folder), **({"letak_tutup": True} if sudut == "letak" else {"sudut": 0} if sudut else {"tutup": True}))
    return True


def _cek_bahasa(pr):
    """Peringatan 'Bahasa sumber keliru' terakhir (kerja/cek_bahasa.json), hanya bila pengaturannya belum diubah."""
    f = os.path.join(pr.kerja, "cek_bahasa.json")
    if not os.path.exists(f):
        return None
    try:
        h = P.baca_json(f)
    except Exception:
        return None
    return h if h.get("pilih") == P.SET.get("bahasa_sumber") else None


def _gbr_ringkas(pr):
    try:
        h = P.gbr_status(pr)["hasil"]
    except Exception:
        return {"teks": 0, "dibuat": 0, "dipindai": 0}
    return {"dipindai": len(h), "teks": sum(1 for v in h.values() if v.get("status") == "teks"),
            "dibuat": sum(1 for v in h.values() if v.get("dibuat"))}


def _ada_berkas(d):
    for _, _, fs in os.walk(d):
        if fs:
            return True
    return False


def _ukuran_folder(path, batas=20000):
    total, n = 0, 0
    for r, _, fs in os.walk(path):
        for f in fs:
            n += 1
            if n > batas:
                return total
            try:
                total += os.path.getsize(os.path.join(r, f))
            except OSError:
                pass
    return total


def _folder_info(pr):
    """Folder yang dipakai game ini, untuk ditampilkan ke pengguna."""
    out = [{"nama": "Folder game", "path": pr.folder, "ket": "File game yang dimainkan (diubah saat Inject)."}]
    if os.path.isdir(pr.kerja):
        out.append({"nama": "Folder terjemahan", "path": pr.kerja, "ket": "Teks hasil ekstrak, terjemahan, laporan."})
    if os.path.isdir(pr.asli):
        out.append({"nama": "Cadangan file asli", "path": pr.asli, "ket": "Salinan sebelum diubah (dipakai Pulihkan)."})
    and_dir = os.path.join(P.DIR_ANDROID, pr.nama)
    if os.path.isdir(and_dir):
        out.append({"nama": "Hasil kecilkan ukuran", "path": and_dir, "ket": "Salinan game yang sudah dikecilkan."})
    return out


def _hasil_kompres(pr):
    out = []
    for p in (os.path.join(P.DIR_ANDROID, pr.nama), os.path.join(P.DIR_ANDROID, pr.nama + ".zip")):
        if os.path.exists(p):
            uk = os.path.getsize(p) if os.path.isfile(p) else _ukuran_folder(p)
            out.append({"nama": os.path.basename(p) + ("" if os.path.isfile(p) else "/"), "path": p,
                        "ukuran": P.fmt_ukuran(uk), "berkas": os.path.isfile(p),
                        "waktu": time.strftime("%d-%m %H:%M", time.localtime(os.path.getmtime(p)))})
    return out


# ---------------------------------------------------------------- sampul game
_NAMA_SAMPUL = ("icon", "cover", "title", "titles1", "banner", "splash", "ic_launcher", "logo", "window_icon", "thumb")


def _cari_gambar_sampul(pr):
    root = getattr(pr, "root", None) or pr.folder
    calon = []
    # RPG Maker MV/MZ: layar judul paling mewakili
    for sub in ("img/titles1", "www/img/titles1"):
        d = os.path.join(root, sub)
        if os.path.isdir(d):
            calon += sorted(os.path.join(d, f) for f in os.listdir(d)
                            if f.lower().endswith((".png", ".rpgmvp", ".png_", ".jpg")))
    for r, ds, fs in os.walk(pr.folder):
        if r[len(pr.folder):].count(os.sep) >= 5:
            ds[:] = []
            continue
        ds[:] = [x for x in ds if not x.startswith(".")]
        for f in fs:
            low = f.lower()
            if low.endswith((".png", ".jpg", ".jpeg", ".webp", ".rpgmvp", ".png_")) and \
                    any(k in low for k in _NAMA_SAMPUL):
                calon.append(os.path.join(r, f))
    return calon


def _buka_gambar(path, pr):
    from PIL import Image
    low = path.lower()
    data = P._baca(path, "rb")
    if low.endswith((".rpgmvp", ".png_")):
        kunci = P._kunci_mv(pr)
        if not kunci:
            return None
        data = P.mv_buka_aset(data, kunci)
    im = Image.open(io.BytesIO(data))
    im.load()
    return im


def sampul_banyak(folders):
    """Sampul beberapa game sekaligus (satu panggilan latar) -> {folder: data URL atau ""}."""
    out = {}
    for f in folders or []:
        try:
            out[f] = sampul(f)
        except Exception:
            out[f] = ""
    return out


def sampul(folder):
    """Gambar sampul game (data URL JPEG kecil) atau "" bila tidak ada. Disimpan di folder terjemahan."""
    import base64
    d = P.deteksi_game(folder)
    if not d:
        return ""
    pr = P.Proyek(folder)
    pr.engine, pr.varian, pr.root = d["engine"], d.get("varian"), d.get("root")
    cache = os.path.join(pr.kerja, "sampul.jpg")
    if not os.path.exists(cache):
        if os.path.exists(cache + ".kosong"):
            return ""
        terbaik = None
        for p in _cari_gambar_sampul(pr)[:40]:
            try:
                im = _buka_gambar(p, pr)
            except Exception:
                continue
            if im is None or min(im.size) < 32:
                continue
            nilai = im.size[0] * im.size[1] * (4 if "title" in p.lower() else 1)
            if terbaik is None or nilai > terbaik[0]:
                terbaik = (nilai, im)
        if terbaik is None:
            open(cache + ".kosong", "w").close()
            return ""
        from PIL import Image
        im = terbaik[1].convert("RGBA")
        latar = Image.new("RGB", im.size, (20, 28, 60))
        latar.paste(im, mask=im.split()[3])
        latar.thumbnail((360, 360))
        latar.save(cache, "JPEG", quality=82)
    if os.environ.get("NGERTI_CACHE"):
        from PIL import Image
        with Image.open(cache) as im:
            im.load()
            return _url_gambar(im, 240, 75)
    with open(cache, "rb") as f:
        return "data:image/jpeg;base64," + base64.b64encode(f.read()).decode()


def daftar_teks(dir_teks):
    dir_teks = _dalam_root(dir_teks)
    if not os.path.isdir(dir_teks):
        return {"file": [], "indeks": None}
    judul = {}
    f_idx = os.path.join(dir_teks, "00_indeks.json")
    if os.path.exists(f_idx):
        try:
            for b in P.baca_json(f_idx).get("bagian", []):
                judul[b.get("file", "").replace("\\", "/")] = b
        except Exception:
            pass
    out = []
    for r, ds, fs in os.walk(dir_teks):
        ds.sort()
        for f in sorted(fs):
            if not f.endswith(".json") or f == "00_indeks.json":
                continue
            p = os.path.join(r, f)
            rel = os.path.relpath(p, dir_teks).replace(os.sep, "/")
            b = judul.get(rel, {})
            out.append({"rel": rel, "path": p, "judul": b.get("judul", ""), "jumlah": b.get("jumlah"),
                        "selesai": b.get("selesai")})
    return {"file": out, "indeks": f_idx if os.path.exists(f_idx) else None}


def baca(path):
    with open(_dalam_root(path), encoding="utf-8-sig") as f:
        return f.read()


def tulis(path, isi):
    p = _dalam_root(path)
    if p.lower().endswith(".json"):
        json.loads(isi)                               # jangan simpan JSON rusak
    elif not p.lower().endswith(".txt"):
        raise ValueError("Hanya file .json atau .txt yang boleh disimpan.")
    os.makedirs(os.path.dirname(p), exist_ok=True)
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(isi)
    os.replace(tmp, p)
    return {"path": p}


def impor(path):
    """Berkas yang dipilih dari penyimpanan (sudah disalin ke _impor/): APK dipindah ke folder kerja,
    ZIP berisi game diurai jadi folder game."""
    p = _dalam_root(path)
    nama = os.path.basename(p)
    low = nama.lower()
    if low.endswith(P.EKS_APK):
        tujuan = os.path.join(_ROOT, nama)
        os.replace(p, tujuan)
        return {"jenis": "apk", "path": tujuan, "pesan": f"{nama} siap dipilih di daftar APK."}
    if low.endswith(".tmx"):
        n = P.impor_tmx(p)
        os.remove(p)
        return {"jenis": "tmx", "jumlah": n, "pesan": f"{n} terjemahan dari {nama} masuk ke kamus global."}
    if low.endswith((".xlsx", ".csv")):
        m = re.match(r"(.+?)_tabel_\d", nama)
        sama = [g["folder"] for g in daftar().get("games", []) if m and P.aman_nama(g.get("nama", "")) == m.group(1)]
        return {"jenis": "tabel", "path": p, "cocok": sama, "meta": {"nama": m.group(1) if m else ""},
                "pesan": "Tabel terjemahan (Excel/CSV). Pilih game tujuannya."}
    if low.endswith(".zip"):
        meta = P.baca_meta_zip(p)
        if meta:                                      # hasil ekspor pekerjaan / patch: dipasang ke game yang dipilih
            sama = [g["folder"] for g in daftar().get("games", []) if g.get("nama") == meta.get("nama")] if meta.get("nama") else []
            return {"jenis": meta["jenis"], "path": p, "meta": meta, "cocok": sama,
                    "pesan": ("Berkas pekerjaan terjemahan" if meta["jenis"] == "pekerjaan" else "Patch terjemahan")
                    + (f" untuk {meta.get('nama')}" if meta.get("nama") else "") + ". Pilih game tujuannya."}
        tujuan = P.folder_game_baru(os.path.splitext(nama)[0])      # game baru masuk ke _game/
        os.makedirs(tujuan, exist_ok=True)
        with zipfile.ZipFile(p) as z:
            for info in z.infolist():
                target = os.path.realpath(os.path.join(tujuan, info.filename))
                if not target.startswith(os.path.realpath(tujuan) + os.sep) and target != os.path.realpath(tujuan):
                    continue                          # lindungi dari nama berkas berbahaya (../)
                if info.is_dir():
                    os.makedirs(target, exist_ok=True)
                    continue
                os.makedirs(os.path.dirname(target), exist_ok=True)
                with z.open(info) as src, open(target, "wb") as dst:
                    shutil.copyfileobj(src, dst, 1 << 20)
        os.remove(p)
        # zip yang isinya satu folder: naikkan satu tingkat agar game langsung dikenali
        isi = [x for x in os.listdir(tujuan) if not x.startswith(".")]
        if len(isi) == 1 and os.path.isdir(os.path.join(tujuan, isi[0])) and not P.deteksi_game(tujuan):
            dalam = os.path.join(tujuan, isi[0])
            baru = P.folder_game_baru(isi[0])       # nama bentrok -> <nama>_2, tidak pernah menimpa
            if not os.path.exists(baru):
                os.replace(dalam, baru)
                shutil.rmtree(tujuan, ignore_errors=True)
                tujuan = baru
        ok = bool(P.deteksi_game(tujuan))
        return {"jenis": "folder", "path": tujuan,
                "pesan": (f"Game diurai ke folder {os.path.basename(tujuan)}." if ok else
                          f"Diurai ke {os.path.basename(tujuan)}, tapi engine-nya belum dikenali.")}
    return {"jenis": "lain", "path": p, "pesan": "Berkas disalin ke folder _impor (bukan APK/ZIP)."}


def atur_lebar(kolom):
    os.environ["COLUMNS"] = str(max(30, min(int(kolom), 120)))
    return True


# ---------------------------------------------------------------- pekerjaan panjang
class _Kerja:
    def __init__(self):
        self.kunci = threading.Lock()
        self.keluaran = []
        self.thread = None
        self.tanya = None              # {"teks":..., "id": n}
        self.jawaban = None
        self.ada_jawaban = threading.Event()
        self.selesai = True
        self.hasil = None
        self.galat = None
        self.batal = False
        self.no_tanya = 0
        self.menu = None               # menu terakhir yang belum diikuti teks lain
        self.progres = None            # kartu progres (terjemahan dll.)
        self.status = ""
        self.judul = ""                # judul proses (untuk notifikasi)
        self.baris_akhir = ""          # baris keluaran terakhir (untuk notifikasi)
        self.sejak = []                # keluaran sejak jawaban terakhir (ditampilkan di atas menu/pertanyaan)
        self.antre = []                # pekerjaan berikutnya: [{"jenis", "arg", "judul"}]
        self.nomor = 0                 # naik tiap proses baru (tampilan tahu bila antrean pindah ke proses berikutnya)
        self.diambil = threading.Event()   # tampilan sudah membaca akhir proses (sebelum antrean lanjut)
        self.pindah = False            # sedang berpindah ke pekerjaan antrean berikutnya
        self.log = []                  # keluaran terakhir semua proses (untuk "Kirim log")
        self.t_mulai = 0.0             # waktu proses terakhir dimulai (catatan lanjut-kuota milik proses ini?)
        self.rekam = None              # catatan proses ini di proses_terhenti.json (tombol Lanjutkan/Ulangi)
        self.rekam_t = 0.0
        self.jawab_log = []            # jawaban pengguna di proses ini (diputar lagi saat Lanjutkan)
        self.putar = []                # jawaban yang sedang diputar ulang
        self.terhenti_akhir = None     # (folder, kunci) bila proses terakhir terhenti


K = _Kerja()


class _LogBerkas:
    """keluaran_terakhir.txt di _log/: tiap baris diberi [JJ:MM:DD] [LEVEL], baris kembar beruntun diringkas
    "(berulang Nx)", ringkasan di akhir proses, dan dibatasi 512 KB (yang lama -> keluaran_sebelumnya.txt)."""
    BATAS = 512 * 1024

    def __init__(self):
        self.kunci = threading.Lock()
        self.sisa = ""
        self.akhir = None
        self.ulang = 0

    def _path(self):
        d = os.path.join(P.KERJA, "_log")
        os.makedirs(d, exist_ok=True)
        return os.path.join(d, "keluaran_terakhir.txt")

    @staticmethod
    def level(b):
        u = b.upper()
        if "[ERROR]" in u or "TRACEBACK" in u or u.startswith("ERROR"):
            return "ERR"
        if "[PERINGATAN]" in u or "[!]" in u or "[SKIP]" in u or "[DILEWATI]" in u or "WARN" in u:
            return "WARN"
        if u.startswith(("SELESAI", "[OK]", "✓", "LULUS")) or "BERHASIL" in u:
            return "OK"
        return "INFO"

    def _tulis(self, teks):
        try:
            f = self._path()
            if os.path.exists(f) and os.path.getsize(f) > self.BATAS:
                os.replace(f, os.path.join(os.path.dirname(f), "keluaran_sebelumnya.txt"))
            with open(f, "a", encoding="utf-8") as h:
                h.write(teks)
        except OSError:
            pass

    def _keluarkan_ulang(self):
        if self.ulang:
            self._tulis(f"{time.strftime('[%H:%M:%S]')} [INFO] ... (baris di atas berulang {self.ulang}x)\n")
            self.ulang = 0

    def tambah(self, s):
        with self.kunci:
            self.sisa += s
            if "\n" not in self.sisa:
                if len(self.sisa) > 4000:
                    self.sisa = self.sisa[-2000:]
                return
            *baris, self.sisa = self.sisa.split("\n")
            out = []
            for b in baris:
                b = b.split("\r")[-1].rstrip()          # bilah progres (\r) -> hanya keadaan terakhirnya
                if not b.strip() or b.lstrip().startswith("■"):
                    continue
                if b == self.akhir:
                    self.ulang += 1
                    continue
                if self.ulang:
                    out.append(f"{time.strftime('[%H:%M:%S]')} [INFO] ... (baris di atas berulang {self.ulang}x)")
                    self.ulang = 0
                self.akhir = b
                out.append(f"{time.strftime('[%H:%M:%S]')} [{self.level(b)}] {b}")
            if out:
                self._tulis("\n".join(out) + "\n")

    def mulai(self, judul):
        with self.kunci:
            self.sisa, self.akhir, self.ulang = "", None, 0
            self._tulis(f"\n{time.strftime('[%Y-%m-%d %H:%M:%S]')} ━━━ MULAI: {judul or 'proses'} ━━━\n")

    def ringkasan(self, judul, mulai_t, galat, hasil):
        with self.kunci:
            if self.sisa.strip():
                b = self.sisa.split("\r")[-1].rstrip()
                self._tulis(f"{time.strftime('[%H:%M:%S]')} [{self.level(b)}] {b}\n")
            self.sisa = ""
            self._keluarkan_ulang()
            d = int(time.time() - mulai_t)
            try:
                bebas = P.fmt_ukuran(shutil.disk_usage(P.KERJA).free)
            except Exception:
                bebas = "?"
            baris = ["━━━ RINGKASAN PROSES ━━━━━━━━━━━━━━━━━━━━━━",
                     f"Proses        : {judul or '-'}",
                     f"Status        : {'GAGAL: ' + str(galat)[:200] if galat else 'SELESAI'}",
                     f"Durasi Total  : {d // 60:02d}m {d % 60:02d}d"]
            if isinstance(hasil, dict):
                for k in ("jumlah", "selesai", "gagal", "dipakai", "file"):
                    if isinstance(hasil.get(k), (int, float)):
                        baris.append(f"{k.capitalize():14s}: {hasil[k]}")
            baris += [f"Ruang Bebas   : {bebas} tersisa", "━" * 43]
            self._tulis("\n".join(baris) + "\n")


LOG = _LogBerkas()


class _Tulis(io.TextIOBase):
    def writable(self):
        return True

    def write(self, s):
        if s:
            with K.kunci:
                K.keluaran.append(str(s))
                K.sejak.append(str(s))
                K.log.append(str(s))
                if len(K.log) > 3000:
                    K.log = K.log[-2000:]
            LOG.tambah(str(s))
            with K.kunci:
                akhir = [b.strip() for b in str(s).splitlines() if b.strip() and not b.strip().startswith("■")]
                if akhir:
                    K.baris_akhir = akhir[-1][:120]
                if len(K.sejak) > 400:
                    K.sejak = K.sejak[-200:]
                if str(s).strip():
                    K.menu = None
        return len(s)

    def flush(self):
        pass

    def isatty(self):
        return False

    @property
    def encoding(self):
        return "utf-8"


def _hasil_sejak():
    """Keluaran program sejak jawaban terakhir (tanpa judul menu), agar hasil aksi tetap terlihat saat menu muncul lagi."""
    with K.kunci:
        t = "".join(K.sejak)
    t = "\n".join(b for b in t.splitlines() if b.strip() and not b.startswith("■ ")).strip()
    return t[-3000:]


def _input(prompt=""):
    if threading.current_thread() is not K.thread:
        return ""
    menu, K.menu = K.menu, None
    hasil = menu.get("hasil", "") if menu else _hasil_sejak()
    if prompt:
        sys.stdout.write(str(prompt))
    rahasia = bool(re.search(r"api key|token|sandi|password", str(prompt), re.I))
    judul_menu = (menu or {}).get("judul", "")
    putar = getattr(K, "putar", None) or []
    for n, x in enumerate(putar):          # Lanjutkan: jawaban yang sama untuk pertanyaan yang sama dipakai lagi
        if x.get("p") == str(prompt) and x.get("m", "") == judul_menu and not rahasia:
            putar.pop(n)
            j = str(x.get("a") or "")
            sys.stdout.write(j + "  (jawaban sebelumnya)\n")
            K.jawab_log.append({"p": str(prompt), "m": judul_menu, "a": j})
            with K.kunci:
                K.sejak = []
            return j
    with K.kunci:
        K.no_tanya += 1
        K.tanya = {"teks": str(prompt), "id": K.no_tanya, "menu": menu, "rahasia": rahasia, "hasil": hasil}
        K.ada_jawaban.clear()
    while not K.ada_jawaban.wait(0.2):
        if K.batal:
            raise KeyboardInterrupt
    with K.kunci:
        j = K.jawaban or ""
        K.tanya = None
    sys.stdout.write(("•" * min(len(j), 12) if rahasia and j else j) + "\n")   # key tidak ditampilkan di layar
    if not rahasia and not _JAWAB_TIDAK_DIULANG.search(str(prompt)):
        try:
            K.jawab_log.append({"p": str(prompt), "m": judul_menu, "a": j})
        except AttributeError:
            K.jawab_log = [{"p": str(prompt), "m": judul_menu, "a": j}]
    with K.kunci:
        K.sejak = []
    return j


def _jalankan(fn, *args):
    lama_out, lama_err, lama_in = sys.stdout, sys.stderr, builtins.input
    sys.stdout = sys.stderr = _Tulis()
    builtins.input = _input
    t_mulai = time.time()
    LOG.mulai(K.judul)
    try:
        K.hasil = fn(*args)
        if K.batal:
            K.galat = "dibatalkan"
    except KeyboardInterrupt:
        K.galat = "dibatalkan"
        print("\n(dibatalkan)")
    except SystemExit as e:
        if e.code not in (None, 0):            # sys.exit() / sys.exit(0) = selesai biasa, bukan masalah
            K.galat = str(e) or "berhenti"
    except RuntimeError as e:                 # masalah yang sudah dijelaskan program: cukup pesannya
        K.galat = str(e)
        print(f"\n[ERROR] {e}")
        try:                                  # rincian teknis tetap dicatat untuk pelacakan
            with open(os.path.join(P.KERJA, "error_aplikasi.log"), "a", encoding="utf-8") as f:
                f.write(time.strftime("--- %Y-%m-%d %H:%M:%S\n") + traceback.format_exc() + "\n")
        except OSError:
            pass
    except Exception as e:
        K.galat = f"{e.__class__.__name__}: {e}"
        print(f"\n[ERROR] {e.__class__.__name__}: {e}")
        print("".join(traceback.format_exc().splitlines(True)[-6:]))
    finally:
        daftar_basi()
        _akhiri(lama_out, lama_err, lama_in, t_mulai)


def _akhiri(lama_out, lama_err, lama_in, t_mulai):
    """Penutup proses. Tahan terhadap Hentikan yang terlambat: KeyboardInterrupt yang dikirim ke thread ini bisa
    tiba di tengah penutup dan dulu membatalkan 'K.selesai = True', sehingga aplikasi mengira proses masih jalan:
    antrean tidak lanjut dan setiap tugas baru ikut masuk antrean."""
    try:                                       # buang Hentikan yang masih tertunda untuk thread ini
        ctypes.pythonapi.PyThreadState_SetAsyncExc(ctypes.c_ulong(threading.get_ident()), None)
    except Exception:
        pass
    for langkah in (lambda: P.simpan_pakai_harian(paksa=True),
                    lambda: LOG.ringkasan(K.judul, t_mulai, K.galat, K.hasil)):
        try:
            langkah()
        except BaseException:
            pass
    for _ in range(5):
        try:
            sys.stdout, sys.stderr, builtins.input = lama_out, lama_err, lama_in
            P.LANJUT_PILIHAN[0] = None
            break
        except BaseException:
            continue
    try:
        _catat_riwayat()
    except BaseException:
        pass
    try:
        _rekam_akhir()
    except BaseException:
        pass
    lanjut = False
    for _ in range(5):
        try:
            with K.kunci:
                lanjut = bool(K.antre) and not K.batal
                K.pindah = lanjut
                K.pindah_t = time.time()
                K.selesai = True
                K.tanya = None
            break
        except BaseException:
            continue
    if lanjut:
        threading.Thread(target=_antre_berikut, daemon=True, name="antrean").start()


def _pulihkan_status():
    """Jaring pengaman: thread proses sudah mati tetapi status masih 'berjalan', atau perpindahan antrean tidak
    pernah selesai -> status dibetulkan dan antrean dilanjutkan, jadi tugas baru tidak tertahan selamanya."""
    mulai_antre = False
    with K.kunci:
        t = K.thread
        # ident None = thread proses baru belum sempat start(): bukan thread yang mati. Dulu jeda sesaat antara
        # 'selesai = False' dan start() di mulai() bisa terbaca sebagai "proses berhenti tanpa kabar".
        if not K.selesai and t is not None and t.ident is not None and not t.is_alive():
            K.selesai = True
            K.galat = K.galat or "proses berhenti tanpa kabar"
            K.tanya = None
            if K.antre and not K.batal:
                K.pindah, K.pindah_t, mulai_antre = True, time.time(), True
        elif K.pindah and time.time() - getattr(K, "pindah_t", 0) > 20:
            K.pindah = bool(K.antre) and not K.batal
            K.pindah_t = time.time()
            mulai_antre = K.pindah
    if mulai_antre:
        K.diambil.set()
        threading.Thread(target=_antre_berikut, daemon=True, name="antrean").start()


def _file_riwayat():
    return os.path.join(P.KERJA, "riwayat_proses.json")


def _catat_riwayat():
    """Proses yang selesai dicatat (30 terakhir) untuk tab Aktivitas."""
    try:
        if not K.judul:
            return
        f = _file_riwayat()
        r = P.baca_json(f) if os.path.exists(f) else []
        h = K.hasil if isinstance(K.hasil, dict) else {}
        r.insert(0, {"judul": K.judul, "waktu": int(time.time()), "galat": K.galat or "",
                     "folder": h.get("folder") or "", "baris": (K.baris_akhir or "")[:200]})
        P.simpan_json(f, r[:30])
    except Exception:
        pass


def _antre_berikut():
    """Pekerjaan berikutnya di antrean dimulai setelah tampilan sempat membaca akhir proses sebelumnya.
    Bila satu pekerjaan tidak bisa dimulai, pekerjaan itu dilewati (dicatat) dan antrean tetap lanjut; dulu antrean
    berhenti diam-diam dan tampilan menunggu 'antrean berikutnya' selamanya."""
    K.diambil.wait(4)
    time.sleep(0.3)
    try:
        while True:
            with K.kunci:
                item = K.antre.pop(0) if K.antre and not K.batal and not getattr(K, "henti_antre", False) else None
                K.henti_antre = False
            if not item:
                break
            try:
                mulai(item["jenis"], item["arg"], item["judul"], _antre=True)
                break
            except Exception as ex:
                with K.kunci:
                    K.keluaran.append(f"\n[Antrean] \"{item['judul']}\" dilewati: {ex}\n")
                    K.antre_gagal = getattr(K, "antre_gagal", []) + [item["judul"]]
    finally:
        K.pindah = False


def _pr(folder):
    return P.siapkan_game(folder)


def _tugas(jenis, arg):
    if jenis == "lanjut":                 # tombol Lanjutkan / Ulangi untuk proses yang terhenti: [folder, kunci]
        return _tugas_lanjut(str(arg[0] or ""), str(arg[1]))
    if jenis == "asisten_resep":          # panel Asisten perbaikan: coba satu resep aman lewat Ambil teks
        folder, kode = arg[0], str(arg[1])
        P.asisten_coba_resep(_pr(folder), kode)
        return {"folder": folder}
    if jenis == "pilihan":
        folder, p = arg
        pr = _pr(folder)
        P.LANJUT_PILIHAN[0] = (pr.folder, str(p))
        P.jalankan_pilihan(pr, p)
        return {"folder": folder}
    if jenis == "apk":
        folder = P.alur_apk(arg)
        return {"folder": folder or ""}
    if jenis == "pengaturan":
        P.menu_pengaturan()
        return {}
    if jenis == "cek_ai":
        P.cek_ai()
        return {}
    if jenis == "uji_mutu_ai":
        P.uji_mutu_ai()
        return {}
    if jenis == "uji_pengecek":           # tabel Peringkat AI pengecek: [folder, [pid, ...]]
        return _uji_pengecek(arg[0], arg[1])
    if jenis == "istilah":                # satu aksi di ruang Istilah / Cek mutu, lalu kembali ke ruangnya
        folder, p = arg[0], str(arg[1])
        pilih = arg[2] if len(arg) > 2 else None
        pr = _pr(folder)
        P.istilah_opsi(pr, p, pilih=pilih)
        return {}
    if jenis == "ulang_pilihan":          # Cek mutu: baris yang dipilih (pilih banyak / pilih semua)
        folder, ids = arg
        P.ulang_pilihan(_pr(folder), ids or [])
        return {"folder": folder}
    if jenis == "ulang_tanda":            # baris bertanda kuning di editor
        P.ulang_bertanda(_pr(arg))
        return {"folder": arg}
    if jenis == "uji_baris":              # editor: simpan -> masukkan ke game -> uji main langsung di baris itu
        folder, file, path = arg
        pr = _pr(folder)
        target = P.target_uji(pr, {"file": file, "path": path})
        if P.aksi_inject(pr) is False:                 # pilihan bagian aktif terakhir, tanpa menu
            raise RuntimeError("Gagal memasukkan terjemahan ke game; Uji main tidak dibuka.")
        print("\nMembuka Uji main" + (f" di {target['ket']}" if target else "") + "…")
        return {"folder": folder, "uji": uji_main_siap(folder, target)}
    if jenis == "pindah_versi":           # game diperbarui pembuatnya: bawa terjemahan ke versi baru
        hasil = P.pindah_versi_baru(_pr(arg))
        return {"folder": arg, "pindah": hasil or {}}
    if jenis == "isi_mesin":              # isi baris kosong dengan Google/DeepL
        P.isi_dengan_mesin(_pr(arg))
        return {"folder": arg}
    if jenis == "ulang_terbaik":
        folder, rels = arg
        P.ulang_terbaik(_pr(folder), rels)
        return {}
    if jenis == "patch_buat":
        path = P.buat_patch(_pr(arg))
        return {"berkas": path}
    if jenis == "patch_pasang":
        folder, path = arg
        P.pasang_patch(_pr(folder), _dalam_root(path))
        return {"folder": folder, "buka": folder}
    if jenis == "porting":                # [folder, jalur, opsi]: periksa lalu buat APK lewat jalur yang cocok
        folder, jalur = arg[0], (arg[1] if len(arg) > 1 else None)
        opsi = dict(arg[2]) if len(arg) > 2 and isinstance(arg[2], dict) else {}
        if opsi.get("templat"):
            opsi["templat"] = _dalam_root(opsi["templat"])
        opsi = {k: v for k, v in opsi.items() if k in ("templat", "nama", "orientasi", "pad", "unduh", "tata_letak")}
        P.aksi_porting(folder, jalur, opsi)
        return {"folder": folder}
    if jenis == "batal_aman":             # [folder]: buka lagi baris yang dikembalikan pemulih
        P.batalkan_langkah_aman(_pr(arg[0]))
        return {"folder": arg[0]}
    if jenis == "pulih_macet":            # [folder, path log atau ""]: baca log game, perbaiki, Inject & kemas ulang
        folder = arg[0]
        path = _dalam_root(arg[1]) if len(arg) > 1 and arg[1] else None
        P.pulihkan_dari_log(_pr(folder), path)
        return {"folder": folder}
    if jenis == "porting_log":            # [path log yang dipilih, folder game atau ""]: diagnosis + penjelasan AI
        folder = arg[1] if len(arg) > 1 and arg[1] else None
        P.baca_log_porting(_dalam_root(arg[0]), folder)
        return {"folder": folder} if folder else {}
    if jenis == "plugin_pasang":          # [id] atau [id, path berkas APK yang dipilih pengguna]
        pid = arg[0] if isinstance(arg, list) else arg
        src = arg[1] if isinstance(arg, list) and len(arg) > 1 and arg[1] else None
        P.pasang_plugin(pid, _dalam_root(src) if src else None)
        return {"plugin": pid}
    if jenis == "panduan":
        P.tampil_panduan()
        return {}
    if jenis == "gambar_pindai":          # [folder, daftar folder | None, ulang, daftar rel | None]
        folder = arg[0]
        pr = _pr_data(folder)
        P.gbr_pindai(pr, folder=arg[1] if len(arg) > 1 else None, ulang=bool(arg[2]) if len(arg) > 2 else False,
                     file=arg[3] if len(arg) > 3 else None)
        return {"folder": folder, "gambar": "cek"}
    if jenis == "gambar_buat":
        folder = arg
        n = P.gbr_buat(_pr_data(folder))
        return {"folder": folder, "gambar": "buat", "jumlah": n}
    raise ValueError(f"Pekerjaan tidak dikenal: {jenis}")


def mulai(jenis, arg=None, judul="", _antre=False):
    if not _antre:
        _pulihkan_status()
    if not K.selesai or (K.pindah and not _antre):
        raise RuntimeError("Masih ada proses yang berjalan.")
    with K.kunci:
        K.nomor += 1
        K.diambil.clear()
        K.keluaran, K.tanya, K.jawaban, K.hasil, K.galat, K.batal = [], None, None, None, None, False
        K.menu, K.progres, K.status, K.sejak = None, None, "", []
        K.judul, K.baris_akhir = str(judul or ""), ""
        K.t_mulai = time.time()
        K.jawab_log, K.putar, K.rekam, K.terhenti_akhir = [], [], None, None
        try:
            P.TAHAP_KINI.clear()
        except AttributeError:
            pass
        try:
            P.AKHIR_TL.clear()
        except AttributeError:
            pass
        t = threading.Thread(target=_jalankan, args=(_tugas, jenis, arg), daemon=True, name="kerja")
        K.thread = t                     # dipasang bersama 'selesai = False' (lihat _pulihkan_status)
        K.selesai = False
    P.BERHENTI = threading.Event()       # baru tiap proses: sisa pekerja proses lama tidak ikut terhenti/terlepas
    P.KOLAM = None                       # key / penyedia utama yang baru diubah langsung terpakai
    if jenis != "lanjut":                # "lanjut" dicatat di _tugas_lanjut (jenis & arg aslinya)
        try:
            _rekam_mulai(jenis, arg, K.judul)
        except Exception:
            K.rekam = None
    t.start()
    return True


def ambil():
    _pulihkan_status()
    with K.kunci:
        teks = "".join(K.keluaran)
        K.keluaran = []
        if K.selesai:
            K.diambil.set()
        return {"teks": teks, "tanya": K.tanya, "selesai": K.selesai, "progres": K.progres, "status": K.status,
                "reset_kuota": P.waktu_reset_kuota(), "tahap": _tahap_kini(),
                "cukup": not K.selesai and not K.batal and P.KOMPRES_KINI["henti"] is not None and not P.KOMPRES_KINI["cukup"],
                "uji": P.uji_asisten_kini() if not K.selesai and not K.batal else None,
                "id": K.nomor, "judul": K.judul, "antre": [x["judul"] for x in K.antre],
                "lanjut": K.selesai and bool(K.antre) and not K.batal,
                "hasil": K.hasil if K.selesai else None,
                "asisten": _asisten_hitung_aman() if K.selesai else ({"jalan": True} if P.ASISTEN_JALAN[0] else None),
                "galat": K.galat if K.selesai else None}


def _mnt(d):
    d = int(d or 0)
    return f"{d // 60} mnt" if d >= 90 else f"{d} dtk"


def _galat_ramah(g):
    """Galat untuk notifikasi: satu kalimat yang bisa dibaca, bukan jejak teknis."""
    baris = [x.strip() for x in str(g or "").splitlines() if x.strip()]
    t = re.sub(r"^\[ERROR\]\s*", "", baris[0]) if baris else ""
    if not t:
        return "Proses berhenti. Buka aplikasi untuk melihat rinciannya."
    if t == "proses berhenti tanpa kabar":
        return "Proses berhenti tanpa kabar. Buka aplikasi untuk melihat lognya."
    m = re.match(r"^([A-Z][A-Za-z]*(?:Error|Exception|Interrupt|Exit))\b:?\s*(.*)$", t)
    if m:                                       # pengecualian tak terduga (bukan pesan yang sudah dijelaskan program)
        return f"Terjadi kesalahan tak terduga ({m.group(1)}). Buka aplikasi untuk melihat rinciannya."
    return t if len(t) <= 220 else t[:217].rstrip() + "…"


def _lanjut_dari_proses_ini():
    """Jam lanjut otomatis bila catatan lanjut-kuota DIBUAT oleh proses yang baru selesai, selain itu None.
    Catatan lama (proses lain/kemarin) tidak boleh membuat proses yang berhasil tampak 'kuota habis'."""
    try:
        d = lanjut_kuota_info()
        if not d or os.path.getmtime(P.file_lanjut_kuota()) < (K.t_mulai or 0) - 1:
            return None
        return d.get("jam") or ""
    except Exception:
        return None


def pesan_akhir():
    """Isi notifikasi saat proses selesai: {"jenis": ok|catatan|kuota|tanpa_hasil|henti|gagal, "atas", "bawah"}.
    Dihitung di sini (satu sumber) supaya notifikasi sama dengan hasil yang tampil di aplikasi."""
    judul = K.judul or "Proses"
    g = (K.galat or "").strip()
    th = None
    try:
        th = terhenti_akhir()
    except Exception:
        pass
    henti = ("Buka aplikasi lalu tekan Lanjutkan; bagian yang sudah selesai tidak diulang." if th and th["mode"] == "lanjut"
             else "Buka aplikasi lalu tekan Ulangi; prosesnya dimulai dari awal." if th
             else "Jalankan lagi untuk melanjutkan dari posisi terakhir.")
    ak = P.ASISTEN_AKHIR[0]
    if ak and ak.get("t", 0) < (K.t_mulai or 0) - 1:
        ak = None                               # catatan asisten dari proses lain
    if g == "dibatalkan":
        return {"jenis": "henti", "atas": f"Dihentikan: {judul}", "bawah": henti}
    if g:
        return {"jenis": "gagal", "atas": f"Ada masalah: {judul}", "bawah": _galat_ramah(g)
                + (" Asisten mencatat letak masalahnya: ketuk ikon asisten." if ak else "")}
    if ak and ak.get("status") == "perlu":
        return {"jenis": "catatan", "atas": f"Selesai dengan catatan: {judul}",
                "bawah": f"Asisten: {ak.get('judul', '')}. Ketuk ikon asisten untuk rinciannya."}
    a = dict(getattr(P, "AKHIR_TL", None) or {})
    if a.get("dihentikan"):
        return {"jenis": "henti", "atas": f"Dihentikan: {judul}", "bawah": henti}
    if a.get("tanpa_hasil"):
        sebab = f": sebagian besar permintaan {a['sebab']}" if a.get("sebab") else ""
        return {"jenis": "tanpa_hasil", "atas": f"Selesai tanpa hasil: {judul}",
                "bawah": f"Tidak ada baris yang berhasil diterjemahkan{sebab}. Buka aplikasi untuk melihat sarannya."}
    jam = _lanjut_dari_proses_ini()
    if jam is not None and "kosong" in a and not a["kosong"]:      # terjemahan beres, cek kualitas yang tertunda
        return {"jenis": "catatan", "atas": f"Selesai dengan catatan: {judul}",
                "bawah": "Semua teks sudah diterjemahkan. Sebagian belum dicek kualitasnya karena kuota AI habis; "
                         "pengecekan dilanjutkan otomatis setelah kuota pulih" + (f" (±{jam})." if jam else ".")}
    if jam is not None:
        return {"jenis": "kuota", "atas": f"Kuota AI habis: {judul}",
                "bawah": "Progres aman. Sisanya dilanjutkan otomatis setelah kuota pulih" + (f" (±{jam})." if jam else ".")}
    if a.get("kosong"):
        return {"jenis": "catatan", "atas": f"Selesai dengan catatan: {judul}",
                "bawah": f"{a['kosong']} teks belum diterjemahkan. Jalankan lagi untuk melanjutkan."}
    if th and th.get("kunci") == "pilihan:P":                     # dulu tertulis 'Selesai' walau baru sebagian dipoles
        h = _poles_hitung(th["folder"]) or (0, 0)
        return {"jenis": "kuota" if "kuota" in th["sebab"] else "catatan", "atas": f"Belum selesai: {judul}",
                "bawah": f"{_angka(h[0])} dari {_angka(h[1])} baris sudah dipoles ({th['sebab']}). Buka aplikasi lalu tekan "
                         "Lanjutkan; yang sudah dipoles tidak diulang."}
    if ak and ak.get("status") == "diperbaiki":
        return {"jenis": "ok", "atas": f"Selesai ✓ {judul}", "bawah": f"{ak.get('judul', '')}: {ak.get('ringkas', '')}"[:220]}
    return {"jenis": "ok", "atas": f"Selesai ✓ {judul}", "bawah": "Ketuk untuk melihat hasilnya."}


# ---------------------------------------------------------------- Asisten perbaikan (ikon mengambang)
def _asisten_hitung_aman():
    try:
        return P.asisten_hitung()
    except Exception:
        return None


def asisten_daftar():
    """Kartu catatan Asisten perbaikan untuk ikon mengambang & panelnya (baca saja, murah)."""
    kartu = []
    for k in P.asisten_kartu_daftar():
        k = dict(k)
        k.pop("sidik", None)
        k["saran"] = [{x: s.get(x, "") for x in ("kode", "judul", "ket")} for s in k.get("saran") or ()]
        kartu.append(k)
    return {"mode": P.set_asli("asisten_mode", "otomatis"), "ikon": P.set_asli("asisten_ikon", "catatan"),
            "jalan": bool(P.ASISTEN_JALAN[0]), "baru": P.asisten_hitung(), "kartu": kartu}


def asisten_baca(ids):
    P.asisten_tandai_baca(list(ids or []))
    return asisten_daftar()


def asisten_hapus(kid):
    P.asisten_hapus_kartu(str(kid))
    return asisten_daftar()


def asisten_resep_batal(folder):
    """Resep game ini dihapus: Ambil teks/Inject berikutnya memakai cara bawaan lagi."""
    pr = _pr(folder)
    P.hapus_resep_game(pr)
    daf = P.asisten_kartu_daftar()
    for k in daf:
        if k.get("folder") == pr.folder:
            k["resep_aktif"] = []
    P._kartu_simpan(daf)
    return asisten_daftar()


def ringkas_proses():
    """Ringkasan TANPA mengambil keluaran (untuk notifikasi di latar belakang)."""
    _pulihkan_status()
    with K.kunci:
        pg, st = K.progres, K.status
        if st and time.time() - getattr(K, "status_t", 0) > 90:   # pesan limit lama tidak menempel selamanya
            st = ""
        r = {"judul": K.judul, "selesai": K.selesai and not K.pindah, "tanya": K.tanya is not None, "berhenti": bool(K.batal),
             "nomor": K.nomor, "belum_diambil": K.selesai and not K.diambil.is_set(),
             "antre": len(K.antre),
             "galat": K.galat if K.selesai else None, "persen": None, "teks": ""}
        if pg:
            r["persen"] = int(pg.get("persen") or 0)
            t = f"{pg.get('teks', 0)}/{pg.get('total', 0)} {pg.get('satuan') or 'teks'}"
            if pg.get("sisa") is not None:
                t += f" · sisa ±{_mnt(pg['sisa'])}"
            r["teks"] = (pg.get("judul") or "") + (": " if pg.get("judul") else "") + t + (f" · {pg['ket']}" if pg.get("ket") else "")
        r["tahap"] = _tahap_kini()
        if st:
            r["teks"] = (r["teks"] + " · " if r["teks"] else "") + st
        if not r["teks"]:
            r["teks"] = K.baris_akhir
        if r["selesai"]:
            try:
                r["akhir"] = pesan_akhir()
            except Exception:
                pass
        if r["persen"] is None and not K.selesai:          # mis. kompres: "  500/1609  (01:17)"
            m = re.match(r"\s*(\d+)/(\d+)\b", K.baris_akhir or "")
            if m and int(m.group(2)) > 0:
                r["persen"] = min(100, int(m.group(1)) * 100 // int(m.group(2)))
    return r


# ---------------------------------------------------------------- proses yang terhenti: tombol Lanjutkan / Ulangi
# Proses yang bisa dilanjutkan dari posisi terakhir (bagian yang sudah selesai tidak diulang) dan proses yang memang
# dimulai dari awal bila dijalankan lagi. Proses lain (menu, pengaturan, panduan, alat kecil) tidak diberi tombol.
_PILIHAN_LANJUT = {"2", "A", "P", "15", "Q", "QU"}
_PILIHAN_ULANG = {"1", "3", "3G", "K", "KU", "W", "4", "11", "13a", "18"}
_JENIS_LANJUT = {"gambar_pindai", "isi_mesin", "uji_pengecek"}
_JENIS_ULANG = {"apk", "porting", "cek_ai", "uji_mutu_ai", "pindah_versi", "patch_buat", "patch_pasang", "gambar_buat",
                "ulang_terbaik", "ulang_tanda"}
_TERHENTI_BERLAKU = 14 * 86400
# jawaban yang TIDAK diputar ulang saat Lanjutkan: konfirmasi berbahaya, membuat APK, rahasia
_JAWAB_TIDAK_DIULANG = re.compile(r"yakin|timpa|hapus|ketik ya|tidak bisa dibatalkan|kemas apk|\(y/n\)|api key|token|sandi|"
                                  r"password", re.I)
_SESI = f"{os.getpid()}-{time.time():.0f}"      # aplikasi dibuka ulang = sesi baru: catatan 'berjalan' lama = tertutup


def _file_terhenti():
    return os.path.join(P.KERJA, "proses_terhenti.json")


def _baca_terhenti():
    try:
        d = P.baca_json(_file_terhenti()) if os.path.exists(_file_terhenti()) else {}
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def _simpan_terhenti(d):
    try:
        P.simpan_json(_file_terhenti(), {f: v for f, v in d.items() if v})
    except Exception:
        pass


def _jenis_terhenti(jenis, arg):
    """-> (kunci, folder, mode 'lanjut'/'ulang') atau None bila proses ini tidak diberi tombol."""
    if jenis == "pilihan" and isinstance(arg, (list, tuple)) and len(arg) >= 2:
        p = str(arg[1]).strip().upper() if str(arg[1]).strip().upper() != "13A" else "13a"
        if p == "QU":                       # QC dari awal yang terhenti: dilanjutkan, tidak diulang dari awal lagi
            return "pilihan:Q", str(arg[0]), "lanjut"
        if p in _PILIHAN_LANJUT:
            return f"pilihan:{p}", str(arg[0]), "lanjut"
        if p in _PILIHAN_ULANG:
            return f"pilihan:{p}", str(arg[0]), "ulang"
        return None
    if jenis in _JENIS_LANJUT or jenis in _JENIS_ULANG:
        if isinstance(arg, (list, tuple)):
            folder = str(arg[0]) if arg and isinstance(arg[0], str) else ""
        else:
            folder = str(arg) if isinstance(arg, str) else ""
        if jenis == "apk":
            folder = ""                     # APK dari file APK: bukan game di daftar
        return jenis, folder, ("lanjut" if jenis in _JENIS_LANJUT else "ulang")
    return None


def _rekam_mulai(jenis, arg, judul, lanjut=False):
    """Dipanggil saat proses dimulai: dicatat 'berjalan', jadi aplikasi yang ditutup paksa tetap meninggalkan tombol."""
    K.rekam = None
    j = _jenis_terhenti(jenis, arg)
    if not j:
        return
    kunci, folder, mode = j
    d = _baca_terhenti()
    lama = (d.get(folder) or {}).get(kunci) or {}
    e = {"kunci": kunci, "folder": folder, "jenis": jenis, "arg": arg, "judul": str(judul or ""), "mode": mode,
         "status": "berjalan", "sesi": _SESI, "waktu": int(time.time()), "progres": lama.get("progres"),
         "jawaban": lama.get("jawaban") or [], "lanjut": bool(lanjut)}
    d.setdefault(folder, {})[kunci] = e
    _simpan_terhenti(d)
    K.rekam = e
    K.rekam_t = 0.0


def _rekam_progres(pg):
    """Progres terakhir ikut disimpan (paling sering tiap 20 dtk) untuk keterangan tombol bila aplikasi ditutup paksa."""
    e = getattr(K, "rekam", None)
    if not e or not pg:
        return
    e["progres"] = {"teks": pg.get("teks"), "total": pg.get("total"), "satuan": pg.get("satuan") or "teks",
                    "judul": pg.get("judul") or ""}
    if time.time() - getattr(K, "rekam_t", 0.0) >= 20:
        K.rekam_t = time.time()
        d = _baca_terhenti()
        if e["kunci"] in (d.get(e["folder"]) or {}):
            d[e["folder"]][e["kunci"]]["progres"] = e["progres"]
            _simpan_terhenti(d)


def _poles_hitung(folder):
    try:
        pr = P.Proyek(folder) if os.path.isdir(folder) else None
        st = P.baca_json(P._file_poles(pr)) if pr and os.path.exists(P._file_poles(pr)) else {}
        if st.get("total"):
            return int(st.get("sudah", len(st.get("baris") or {}))), int(st["total"])
    except Exception:
        pass
    return None


def _poles_sebab(folder):
    """Kenapa Poles terakhir belum tuntas (dicatat poles.py), atau ''."""
    try:
        return str((P.baca_json(P._file_poles(P.Proyek(folder))) or {}).get("henti") or "")
    except Exception:
        return ""


def _tl_hitung(folder):
    try:
        d = P.deteksi_game(folder)
        if not d:
            return None
        pr = P.Proyek(folder)
        pr.engine, pr.varian, pr.root = d["engine"], d.get("varian"), d.get("root")
        if not P.ada_teks(pr):
            return None
        P.status_game(pr, ringan=True)
        c = P._CACHE_STATUS.get(pr.file_json)
        if c and c[1]:
            return int(c[2]), int(c[1])
    except Exception:
        pass
    return None


def _angka(n):
    return f"{int(n):,}".replace(",", ".")


def _rekam_akhir():
    """Penutup proses: proses yang tuntas menghapus catatannya; yang terhenti/gagal/belum tuntas disimpan dengan sebabnya."""
    e = getattr(K, "rekam", None)
    K.rekam = None
    K.terhenti_akhir = None
    if not e:
        return
    g = (K.galat or "").strip()
    a = dict(getattr(P, "AKHIR_TL", None) or {})
    sebab = ""
    if g == "dibatalkan" or a.get("dihentikan"):
        sebab = "dihentikan"
    elif g:
        sebab = "ada masalah"
    elif e["mode"] == "lanjut":
        jam = _lanjut_dari_proses_ini()
        if jam is not None:
            sebab = "kuota AI habis" + (f", dilanjutkan otomatis ±{jam}" if jam else "")
        elif a.get("kosong"):
            sebab = f"{_angka(a['kosong'])} teks belum diterjemahkan"
        elif e["kunci"] == "pilihan:P":
            h = _poles_hitung(e["folder"])
            if h and h[0] < h[1]:
                sebab = _poles_sebab(e["folder"]) or "belum semua baris dipoles"
    d = _baca_terhenti()
    per = d.setdefault(e["folder"], {})
    if not sebab:
        per.pop(e["kunci"], None)
    else:
        e = dict(e)
        e.update(status="terhenti", sebab=sebab, waktu=int(time.time()), sesi=_SESI)
        log = [x for x in (getattr(K, "jawab_log", None) or []) if x.get("a") is not None]
        if log:
            e["jawaban"] = log[:20]
        per[e["kunci"]] = e
        K.terhenti_akhir = (e["folder"], e["kunci"])
    _simpan_terhenti(d)


def _ket_terhenti(e):
    """-> dict untuk tampilan: judul, ket (progres + sebab), tombol, catatan."""
    folder, kunci = e.get("folder") or "", e.get("kunci") or ""
    sebab = e.get("sebab") or ""
    if e.get("status") == "berjalan":
        sebab = "proses berhenti sebelum selesai" if e.get("sesi") == _SESI else "aplikasi tertutup sebelum selesai"
    bagian = []
    if e.get("mode") == "lanjut":
        h = None
        if kunci in ("pilihan:2", "pilihan:A", "isi_mesin") and folder:
            h = _tl_hitung(folder)
            if h:
                bagian.append(f"{_angka(h[0])} dari {_angka(h[1])} baris sudah diterjemahkan")
        elif kunci == "pilihan:P" and folder:
            h = _poles_hitung(folder)
            if h:
                bagian.append(f"{_angka(h[0])} dari {_angka(h[1])} baris sudah dipoles")
        if not h:
            pg = e.get("progres") or {}
            if pg.get("total"):
                bagian.append(f"{_angka(pg.get('teks') or 0)} dari {_angka(pg['total'])} {pg.get('satuan') or 'teks'}")
    if sebab:
        bagian.append(sebab)
    bagian.append(time.strftime("%d-%m %H.%M", time.localtime(e.get("waktu") or time.time())))
    judul = (e.get("judul") or "Proses").split(" · ")[0]
    lanjut = e.get("mode") == "lanjut"
    return {"kunci": kunci, "folder": folder, "judul": judul, "judul_penuh": e.get("judul") or judul,
            "mode": e.get("mode"), "tombol": "Lanjutkan" if lanjut else "Ulangi", "ket": " · ".join(bagian),
            "catatan": ("Bagian yang sudah selesai tidak diulang." if lanjut else "Prosesnya dimulai dari awal."),
            "sebab": sebab, "waktu": e.get("waktu") or 0, "jenis": e.get("jenis"), "arg": e.get("arg")}


def _masih_relevan(e):
    if time.time() - (e.get("waktu") or 0) > _TERHENTI_BERLAKU:
        return False
    folder, kunci = e.get("folder") or "", e.get("kunci") or ""
    if folder and not os.path.isdir(folder):
        return False
    if e.get("mode") == "lanjut" and kunci in ("pilihan:2", "pilihan:A", "isi_mesin") and folder:
        h = _tl_hitung(folder)
        if h and h[0] >= h[1]:
            return "kuota" in (e.get("sebab") or "")     # semua baris terisi: hanya tersisa cek kualitas yang tertunda
    if kunci == "pilihan:P" and folder:
        h = _poles_hitung(folder)
        if h and h[0] >= h[1]:
            return False
    return True


def terhenti(folder=None):
    """Proses yang terhenti di tengah: [{judul, ket, tombol 'Lanjutkan'/'Ulangi', catatan, kunci, folder}], terbaru dulu.
    folder=None: semua (tab Aktivitas); folder="": proses tanpa game (Cek AI, APK dari berkas)."""
    d = _baca_terhenti()
    out, ubah = [], False
    for f, per in list(d.items()):
        if folder is not None and f != folder:
            continue
        for k, e in list((per or {}).items()):
            if e.get("status") == "berjalan" and e.get("sesi") == _SESI and not K.selesai:
                continue                                # sedang berjalan sekarang
            if not _masih_relevan(e):
                per.pop(k, None)
                ubah = True
                continue
            out.append(_ket_terhenti(e))
    if ubah:
        _simpan_terhenti(d)
    return sorted(out, key=lambda x: -x["waktu"])


def _terhenti_aman(folder):
    try:
        return terhenti(folder)
    except Exception:
        return []


def terhenti_akhir():
    """Tombol untuk proses yang BARU berakhir (layar proses), atau None bila prosesnya tuntas."""
    t = getattr(K, "terhenti_akhir", None)
    if not t:
        return None
    e = (_baca_terhenti().get(t[0]) or {}).get(t[1])
    return _ket_terhenti(e) if e else None


def terhenti_lupakan(folder, kunci):
    d = _baca_terhenti()
    if (d.get(folder) or {}).pop(kunci, None) is not None:
        _simpan_terhenti(d)
    return True


def _tugas_lanjut(folder, kunci):
    """Jalankan lagi proses yang terhenti. Mode lanjut: menu 'Lanjutkan/Mulai ulang' langsung memilih Lanjutkan dan
    jawaban pertanyaan sebelumnya (mis. tingkat kecilkan ukuran) dipakai lagi, kecuali konfirmasi berbahaya."""
    e = (_baca_terhenti().get(folder) or {}).get(kunci)
    if not e:
        raise RuntimeError("Catatan proses ini sudah tidak ada. Jalankan lagi dari halaman game.")
    jenis, arg = e["jenis"], e["arg"]
    if jenis == "gambar_pindai" and isinstance(arg, list) and len(arg) > 2:
        arg = list(arg)
        arg[2] = False                               # pindai ulang semua -> lanjut dari gambar yang belum
    lanjut = e.get("mode") == "lanjut"
    _rekam_mulai(jenis, arg, e.get("judul") or K.judul, lanjut=lanjut)
    if lanjut:
        K.putar = [x for x in (e.get("jawaban") or []) if not _JAWAB_TIDAK_DIULANG.search(x.get("p", ""))]
        P.MODE_LANJUT[0] = True
    try:
        return _tugas(jenis, arg)
    finally:
        P.MODE_LANJUT[0] = False
        K.putar = []


def antre_tambah(jenis, arg=None, judul=""):
    """Masukkan pekerjaan ke antrean; langsung dimulai bila tidak ada proses yang berjalan."""
    _pulihkan_status()
    if K.selesai and not K.pindah and not K.antre:
        mulai(jenis, arg, judul)
        return {"mulai": True, "posisi": 0}
    with K.kunci:
        if any(x["jenis"] == jenis and x["arg"] == arg for x in K.antre):
            return {"mulai": False, "posisi": 0, "ada": True}
        K.antre.append({"jenis": jenis, "arg": arg, "judul": str(judul or "Proses")})
        return {"mulai": False, "posisi": len(K.antre)}


def antre_daftar():
    with K.kunci:
        return [x["judul"] for x in K.antre]


def antre_hapus(i, judul=None):
    """Hapus pekerjaan dari antrean. judul (dari tampilan) dipakai untuk memastikan yang dihapus memang pekerjaan
    yang diketuk: antrean bisa sudah maju satu langkah sejak daftar ditampilkan."""
    with K.kunci:
        i = int(i)
        if judul is not None and not (0 <= i < len(K.antre) and K.antre[i]["judul"] == judul):
            i = next((k for k, x in enumerate(K.antre) if x["judul"] == judul), -1)
        if 0 <= i < len(K.antre):
            K.antre.pop(i)
        return [x["judul"] for x in K.antre]


# ---------------------------------------------------------------- lanjut otomatis setelah kuota pulih
def peringkat_pengecek(folder, susun=False):
    """Tabel peringkat AI pengecek (QC) dari SEMUA penyedia: mutu (skor bab uji / tabel mutu) x jatah harian yang
    masih tersisa. Tanpa 'susun' dibaca dari pilihan terakhir (pengecek_peringkat.json); dengan 'susun' (atau belum
    ada) disusun sekarang dari key yang terpasang tanpa memakai kuota (skor bab uji lama dipakai bila masih berlaku)."""
    pr = _pr(folder)
    f = os.path.join(pr.kerja, "pengecek_peringkat.json")
    if not susun and os.path.exists(f):
        try:
            d = P.baca_json(f)
            d["sumber"] = "terakhir"
            return d
        except Exception:
            pass
    if P.KOLAM is None or not P.KOLAM.kombinasi:
        k = P.Kolam()
        k.bangun()
    else:
        k = P.KOLAM
    lama, P.KOLAM = P.KOLAM, k
    try:
        try:
            es = P.muat_entries(pr)["entries"]
            butuh = P.perkiraan_permintaan_cek(es)
        except Exception:
            butuh = 0
        uji = {}
        try:
            d_uji = P.baca_json(P._file_uji(pr)) if os.path.exists(P._file_uji(pr)) else {}
            for pid, v in (d_uji or {}).items():
                if isinstance(v, dict) and time.time() - float(v.get("waktu", 0)) < P.UJI_BERLAKU and v.get("skor") is not None:
                    uji[pid] = v["skor"]
        except Exception:
            pass
        semua = sorted({f"{c['prov']}:{c['model']}" for c in k.kombinasi})
        hidup = set(P.calon_pengecek())
        for pid in semua:                       # kombinasi yang ditandai habis hari ini: jatah 0 di tabel
            if pid not in hidup:
                uji.pop(pid, None)
        # utama ditentukan dengan aturan yang sama dengan cek kualitas (dulu daftar lama dari awal terjemahan)
        lama_p, P.KOLAM = P.KOLAM, k
        pilih = P._ambil_utama(P._lolos(uji), butuh)[0] if uji else []
        P.KOLAM = lama_p
        model = P.susun_peringkat(semua, uji, pilih, P.uji_baru_gagal(pr))
        for b in model:
            if b["pid"] in P.pengecek_kecuali():
                b["peran"] = "dikecualikan"
            elif b["pid"] not in hidup:
                b["jatah"], b["peran"] = 0, "habis"
        return {"butuh": butuh, "waktu": time.strftime("%Y-%m-%d %H:%M"), "model": model, "sumber": "sekarang",
                "utama": P.penyedia_utama(), "ambang": P.ambang_cadangan(uji)}
    finally:
        P.KOLAM = lama


def _uji_pengecek(folder, daftar):
    """Tombol Uji / Uji semua di tabel peringkat, sebagai proses biasa: tetap jalan saat layarnya ditutup atau aplikasi
    ditinggal, kemajuannya di notifikasi, bisa dihentikan dan dilanjutkan. Tiap model 1 permintaan, hasilnya langsung
    disimpan; model yang sudah punya skor dilewati."""
    pr = _pr(folder)
    P.ambil_kolam()
    daftar = list(dict.fromkeys(str(p) for p in daftar or []))
    ada = P.uji_tersimpan(pr)
    prog = P.Progres("Uji AI pengecek", len(daftar), len(daftar))
    prog.satuan, prog.satuan_batch = "model diuji", "model"
    kini, tutup = {"nama": "", "t": time.time()}, threading.Event()

    def segarkan():                                       # lama menunggu jawaban terus terlihat di layar & notifikasi
        while not tutup.wait(2):
            dt = int(time.time() - kini["t"])
            prog.ket = f"Menguji {kini['nama']}" + (f" · menunggu jawaban {dt} dtk" if dt >= 4 else "")
            prog.gambar()
    prog.mulai()
    threading.Thread(target=segarkan, daemon=True, name="uji-pengecek").start()
    n_skor = 0
    try:
        for pid in daftar:
            nama = pid.split(":", 1)[-1]
            kini.update(nama=nama, t=time.time())
            prog.ket = f"Menguji {nama}"
            prog.gambar(paksa=True)
            if pid in ada:
                r = {"skor": ada[pid], "sebab": ""}
            else:
                r = P.uji_satu_pengecek(pr, pid)
            ok = r["skor"] is not None
            n_skor += ok
            prog.tambah(ok=1 if ok else 0, miss=0 if ok else 1)
            P.UI.info(f"  {nama}: " + (f"skor {r['skor']}" + (f" ({r['tangkap']} dari {r['tanam']} kesalahan ditemukan, "
                                                              f"{r['palsu']} tanda palsu)" if r.get("tanam") else " (sudah diuji)")
                                       if ok else f"tidak bisa diuji: {r['sebab']}"))
    finally:
        tutup.set()
        prog.selesai()
    print(f"\n{len(daftar)} model dicoba, {n_skor} dapat skor" + (f", {len(daftar) - n_skor} tidak tersedia" if n_skor < len(daftar) else "")
          + ". Skor berlaku 3 hari dan dipakai cek kualitas berikutnya.")
    return {"folder": folder, "peringkat": True}


def atur_pengecek(pid, aksi):
    """Tabel peringkat pengecek: 'tambah' (masuk daftar QC, urutannya menurut skor), 'kecualikan' (tidak pernah dipakai) atau 'biasa'."""
    pid = str(pid or "")
    if ":" not in pid:
        raise ValueError("model tidak dikenal")
    tb = [p for p in P.pengecek_tambah() if p != pid]
    kc = [p for p in (P.SET.get("pengecek_kecuali") or []) if p != pid]
    if aksi == "tambah":
        tb.append(pid)
    elif aksi == "kecualikan":
        kc.append(pid)
    elif aksi != "biasa":
        raise ValueError("aksi tidak dikenal")
    P.SET["pengecek_tambah"], P.SET["pengecek_kecuali"] = tb, kc
    P.SET.pop("pengecek_sematkan", None)          # versi lama
    P.simpan_pengaturan()
    return {"tambah": tb, "kecuali": kc}


def lanjut_kuota_info():
    if not P.SET.get("lanjut_otomatis", True):
        return None
    d = P.baca_lanjut_kuota()
    if not d:
        return None
    d["sisa"] = int(d["waktu"] - time.time())
    d["jam"] = time.strftime("%H:%M", time.localtime(d["waktu"]))
    return d


def lanjut_kuota_mulai():
    """Dipanggil tampilan saat waktunya tiba (atau saat aplikasi dibuka sesudahnya). -> judul proses, atau None."""
    d = lanjut_kuota_info()
    if not d or d["sisa"] > 0 or not K.selesai or K.pindah:
        return None
    d["waktu"] = P.waktu_reset_kuota()          # bila gagal lagi, dicoba besok (tidak berulang terus hari ini)
    P.tulis_atomik(P.file_lanjut_kuota(), json.dumps({k: d[k] for k in ("folder", "nama", "pilihan", "waktu", "jaringan") if k in d},
                                                     ensure_ascii=False).encode("utf-8"))
    judul = f"Lanjutkan terjemahan ({'coba lagi' if d.get('jaringan') else 'kuota pulih'}) · " + d.get("nama", "")
    mulai("pilihan", [d["folder"], d.get("pilihan") or "2"], judul)
    return judul


def lanjut_kuota_batal():
    P.hapus_lanjut_kuota()
    return True


def atur_lanjut_otomatis(nyala):
    P.SET["lanjut_otomatis"] = bool(nyala)
    P.simpan_pengaturan()
    return {"aktif": bool(nyala)}


# ---------------------------------------------------------------- kirim log
def kirim_log(info_hp=None):
    """Kumpulkan log untuk laporan masalah (tanpa API key) -> path ZIP untuk dibagikan."""
    dir_log = os.path.join(P.KERJA, "_log")
    os.makedirs(dir_log, exist_ok=True)
    for f in os.listdir(dir_log):                  # hanya simpan laporan terbaru
        if f.startswith("laporan_") and f.endswith(".zip"):
            try:
                os.remove(os.path.join(dir_log, f))
            except OSError:
                pass
    path = os.path.join(dir_log, time.strftime("laporan_%Y%m%d_%H%M%S.zip"))
    aman = {}
    for k, v in P.SET.items():
        if k.endswith("_keys") or "key" in k.lower() or "token" in k.lower():
            aman[k] = f"({len(v) if isinstance(v, (list, tuple)) else 1} disembunyikan)" if v else v
        elif k == "penyedia_lain":
            aman[k] = [{a: (P.sensor_rahasia(b) if isinstance(b, str) else b) for a, b in (x or {}).items()
                        if a not in ("keys", "key", "token")} for x in (v or [])]
        else:
            aman[k] = v

    sensor = P.sensor_rahasia
    with K.kunci:
        log = "".join(K.log)[-400000:]
    ringkas = {"versi_penerjemah": P.VERSI, "python": sys.version, "waktu": time.strftime("%Y-%m-%d %H:%M:%S %z"),
               "hp": info_hp or {}, "root": _ROOT, "proses_terakhir": K.judul, "galat_terakhir": K.galat,
               "waktu_proses": {"muat_modul_detik": WAKTU["muat_modul"],
                         "panggilan_terlambat": dict(sorted(WAKTU["panggil"].items(), key=lambda x: -x[1]["maks"])[:15])}}
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("info.json", json.dumps(ringkas, ensure_ascii=False, indent=1))
        z.writestr("pengaturan.json", json.dumps(aman, ensure_ascii=False, indent=1, default=str))
        z.writestr("keluaran_terakhir.txt", sensor(log))
        f = os.path.join(P.KERJA, "error_aplikasi.log")
        if os.path.exists(f):
            z.writestr("error_aplikasi.log", sensor(P._baca(f, encoding="utf-8", errors="replace")[-300000:]))
        f = os.path.join(P.KERJA, "galat_diam.log")      # galat yang sengaja tidak ditampilkan (catat_galat_diam)
        if os.path.exists(f):
            z.writestr("galat_diam.log", sensor(P._baca(f, encoding="utf-8", errors="replace")[-200000:]))
        logs = []
        try:
            for g in os.listdir(P.KERJA):
                e = os.path.join(P.KERJA, g, "error.log")
                if os.path.isfile(e):
                    logs.append((os.path.getmtime(e), g, e))
        except OSError:
            pass
        for _, g, e in sorted(logs, reverse=True)[:5]:
            z.writestr(f"game/{g}/error.log", sensor(P._baca(e, encoding="utf-8", errors="replace")[-100000:]))
        d = dir_crash()                                    # catatan crash dari CatatanCrash.kt (terbaru dulu)
        if d:
            try:
                cr = sorted((os.path.join(d, f) for f in os.listdir(d) if f.endswith(".txt")), key=os.path.getmtime, reverse=True)
                for f in cr[:8]:
                    z.writestr("crash/" + os.path.basename(f), sensor(P._baca(f, encoding="utf-8", errors="replace")[-200000:]))
            except OSError:
                pass
        try:
            _laporan_game_terakhir(z, sensor)
        except Exception:
            P.catat_galat_diam()
    return {"path": path, "ukuran": os.path.getsize(path)}


def _laporan_game_terakhir(z, sensor):
    """Untuk game yang terakhir dikerjakan: daftar file isi game (nama & ukuran), file yang diminta game tetapi
    tidak ada saat Uji main, dan skrip pembuka (game HTML5). Membantu mencari layar/gambar hitam."""
    calon = []
    for nama, folder, d in P.daftar_game():
        kerja = os.path.join(P.KERJA, P.aman_nama(nama))
        try:
            calon.append((os.path.getmtime(kerja), nama, folder, d))
        except OSError:
            pass
    if not calon:
        return
    _, nama, folder, d = max(calon, key=lambda x: x[0])
    root = d.get("root") or folder
    akar = f"game_terakhir/{P.aman_nama(nama)}"
    baris, n = [f"# {nama} · engine {d.get('engine')} · akar {os.path.relpath(root, P.KERJA) if root.startswith(P.KERJA) else 'folder game'}"], 0
    for a, ds, fs in os.walk(root):
        ds[:] = sorted(x for x in ds if not x.startswith(("_", ".")))
        for f in sorted(fs):
            p = os.path.join(a, f)
            try:
                baris.append(f"{os.path.relpath(p, root).replace(os.sep, '/')}\t{os.path.getsize(p)}")
            except OSError:
                continue
            n += 1
            if n >= 20000:
                break
        if n >= 20000:
            baris.append("... (dipotong)")
            break
    z.writestr(f"{akar}/daftar_file.txt", "\n".join(baris))
    kerja = os.path.join(P.KERJA, P.aman_nama(nama))
    for f, maks in (("ai_pilah_kelompok.txt", 200000), ("jangan_terjemah.txt", 50000), ("inject_dilewati.txt", 200000),
                    ("status_inject.json", 50000), ("aturan_unity.txt", 50000), ("unity_isi_aset.txt", 300000),
                    ("integritas.txt", 50000), ("uji_kemas_ulang.json", 20000), ("cakupan_teks.txt", 200000),
                    ("asisten/jejak_ekstrak.json", 60000), ("asisten/jejak_inject.json", 60000), ("asisten/resep.json", 20000)):
        p = os.path.join(kerja, f)               # diagnosis ekstrak/inject (isi teks game sendiri, tanpa key)
        if os.path.isfile(p):
            z.writestr(f"{akar}/{f}", sensor(P._baca(p, encoding="utf-8", errors="replace")[:maks]))
    ta = os.path.join(P.KERJA, P.aman_nama(nama), "_uji_main", "tidak_ada.txt")
    if os.path.isfile(ta):
        z.writestr(f"{akar}/uji_main_tidak_ada.txt", P._baca(ta, encoding="utf-8", errors="replace")[-100000:])
    if d.get("engine") in P.MESIN_WEB:
        ambil = ["index.html", "data/system/Config.tjs", "data/scenario/first.ks", "data/scenario/title.ks",
                 "data/scenario/title_screen.ks", "data/scenario/make.ks", "js/plugins.js", "data/System.json"]
        for rel in ambil:
            p = root
            for bag in rel.split("/"):
                p = P.ci(p, bag) if p else None
            if p and os.path.isfile(p) and os.path.getsize(p) < 300000:
                z.writestr(f"{akar}/{rel}", sensor(P._baca(p, encoding="utf-8", errors="replace")))
    if d.get("engine") == "TYRANO":                  # semua skenario & pengaturan (nama file judul tiap game berbeda)
        total = 0
        for sub in ("data/scenario", "data/system"):
            dd = root
            for bag in sub.split("/"):
                dd = P.ci(dd, bag) if dd else None
            if not dd or not os.path.isdir(dd):
                continue
            for a, ds, fs in os.walk(dd):
                ds.sort()
                for f in sorted(fs):
                    if not f.lower().endswith((".ks", ".tjs")):
                        continue
                    p = os.path.join(a, f)
                    rel = os.path.relpath(p, root).replace(os.sep, "/")
                    if rel in ambil or total > 3 * 1048576:
                        continue
                    total += os.path.getsize(p)
                    z.writestr(f"{akar}/{rel}", sensor(P._baca(p, encoding="utf-8", errors="replace")))


# ---------------------------------------------------------------- uji main (MV/MZ/Tyrano) di dalam aplikasi
def konfigurasi_pad_uji(engine):
    """Gamepad untuk Uji main (MV/MZ) menurut Pengaturan › Gamepad saat Uji main; None bila mati/bukan RPG Maker."""
    mode = P.SET.get("uji_pad", "tampil")
    if engine not in ("MV", "MZ") or mode == "mati":
        return None
    return P.konfigurasi_pad({"kontrol": "touchscreen" if mode == "sembunyi" else "gamepad", "layar": "normal",
                              "auto_dash": P.SET.get("apk_auto_dash", False)})


def uji_main_siap(folder, target=None, mode=""):
    """Siapkan uji main game HTML5: -> {root, timpa, lapis, engine, orientasi, judul, asal}.
    `target` (dari P.target_uji): langsung lompat ke baris itu saat permainan baru dimulai.
    mode "pratinjau": file asli game dipakai (dari cadangan bila sudah di-inject) dan terjemahan terbaru di editor
    dipasang saat teks tampil, tanpa mengubah file game."""
    pr = _pr_data(folder)
    if pr.engine not in P.MESIN_WEB:
        raise RuntimeError("Uji main hanya untuk RPG Maker MV/MZ dan TyranoScript.")
    r = P.cek_root(pr.folder) or P.paket_terbongkar(pr.folder)       # game terkemas: isi hasil bongkaran
    root = r[2] if r and r[0] == pr.engine else None
    if not root or not P.ci(root, "index.html"):
        raise RuntimeError("index.html game tidak ditemukan (game mungkin masih terkemas).")
    judul, w, h = P.info_game_web(root, pr.engine)
    ada_m4a = False
    for akar, _, fs in os.walk(root):
        if any(f.lower().endswith((".m4a", ".m4a_", ".rpgmvm")) for f in fs):
            ada_m4a = True
            break
    timpa = os.path.join(pr.kerja, "_uji_main")
    os.makedirs(timpa, exist_ok=True)
    try:
        os.remove(os.path.join(timpa, "tidak_ada.txt"))     # daftar file yang tidak ada: hanya sesi ini
    except OSError:
        pass
    pratinjau = mode == "pratinjau"
    try:
        P.proses_sesi_uji(pr)                         # sisa sesi sebelumnya yang belum diolah
    except Exception:
        pass
    lapis = ""
    if pratinjau:
        cad = os.path.join(pr.asli, os.path.relpath(root, pr.folder)) if os.path.abspath(root).startswith(pr.folder) else ""
        if cad and os.path.isdir(cad):
            lapis = cad                               # file yang sudah diubah inject -> versi asli dari cadangan
    P.tulis_peta_uji(pr, pratinjau)
    html = P._baca_byte(P.ci(lapis, "index.html") or P.ci(root, "index.html")) if lapis else P._baca_byte(P.ci(root, "index.html"))
    html = P._sisip_skrip(P._sisip_skrip(P._sisip_skrip(html, "oct_android.js"), "oct_peta.js"), "oct_debug.js")
    html = P.pasang_meta_viewport(html)               # sama dengan APK: lebar halaman = lebar layar HP
    font_cfg = P.konfigurasi_teks_jelas(pr.engine)      # Pengaturan › Teks game: font, ukuran, garis tepi
    if font_cfg:
        html = P._sisip_skrip(html, "oct_font.js")
    pad_cfg = konfigurasi_pad_uji(pr.engine)            # gamepad yang sama dengan APK (bisa diatur pemain)
    if pad_cfg:
        html = P.OCG_PENANDA.sub(b"", html)
        m = None
        for m in re.finditer(rb"</body\s*>", html, re.I):
            pass
        tag = P.blok_pad(pad_cfg)
        html = (html[:m.start()] + tag + html[m.start():]) if m else html + tag
        P.tulis_atomik(os.path.join(timpa, "js", "ocg_gamepad.js"), P._js_ascii(P.JS_OCG_GAMEPAD).encode("ascii"))
    P.tulis_atomik(os.path.join(timpa, "index.html"), html)
    P.tulis_atomik(os.path.join(timpa, "oct_android.js"), P._js_android(pr.engine, ada_m4a).encode("utf-8"))
    if pr.engine in ("MV", "MZ"):                     # fs tiruan: isi folder game (mis. daftar suara voice/)
        semua = []
        for akar, ds, fs in os.walk(root):
            ds[:] = [x for x in ds if not x.startswith(".")]
            r_akar = os.path.relpath(akar, root).replace(os.sep, "/")
            semua += [f if r_akar == "." else r_akar + "/" + f for f in fs]
        P.tulis_atomik(os.path.join(timpa, "oct_daftar.json"),
                       json.dumps(P.daftar_file_web(semua), ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
    P.tulis_atomik(os.path.join(timpa, "oct_debug.js"), P._js_debug_uji(pr.engine, target).encode("utf-8"))
    P.tulis_atomik(os.path.join(timpa, "oct_font.js"), P.js_teks_jelas(pr.engine, font_cfg).encode("utf-8"))
    import hashlib
    return {"root": root, "timpa": timpa, "lapis": lapis, "pratinjau": pratinjau, "engine": pr.engine, "judul": judul or pr.nama,
            "orientasi": "portrait" if h > w * 1.05 else "landscape",
            "asal": "g" + hashlib.sha1(pr.folder.encode("utf-8")).hexdigest()[:10]}


def uji_selesai(folder):
    """Uji main ditutup: olah catatan sesi -> laporan (teks lolos, kepanjangan, huruf, cakupan, galat, buka editor)."""
    pr = _pr_data(folder)
    lap = P.proses_sesi_uji(pr)
    lap["lolos_bisa"] = pr.engine in ("MV", "MZ")
    return lap


def ganti_huruf(folder, huruf):
    pr = _pr_data(folder)
    return {"jumlah": P.ganti_huruf_aman(pr, huruf)}


def jawab(teks):
    with K.kunci:
        K.jawaban = str(teks)
    K.ada_jawaban.set()
    return True


def bebaskan_memori(level=0):
    """Dari MainActivity.onTrimMemory: buang cache penerjemah.py + gc. Aman dipanggil saat proses berjalan."""
    try:
        return P.bebaskan_memori()
    except Exception:
        import gc
        return gc.collect()

def batal():
    with K.kunci:
        ada_antre = bool(K.antre)
        K.antre = []                     # Hentikan = hentikan juga antrean (juga saat sedang pindah ke pekerjaan berikutnya)
    if K.selesai or not K.thread:
        if K.pindah:
            K.henti_antre = True         # Hentikan tepat saat pindah: pekerjaan berikutnya tidak dimulai
        return ada_antre or K.pindah
    K.batal = True
    with K.kunci:
        K.antre = []
    P.BERHENTI.set()                     # pekerja AI yang sedang menunggu giliran langsung berhenti
    tid = K.thread.ident
    if tid:
        ctypes.pythonapi.PyThreadState_SetAsyncExc(ctypes.c_ulong(tid), ctypes.py_object(KeyboardInterrupt))
    return True


# ---------------------------------------------------------------- istilah wajib, ringkasan cerita & cek mutu
def _pr_data(folder, bongkar=False):
    """Proyek tanpa membongkar/menyiapkan apa pun (cukup untuk membaca/menulis file kerja).
    Game terkemas (package.nw / app.asar) memakai hasil bongkaran di _kerja bila sudah ada;
    bongkar=True membongkar kemasannya dulu bila belum (untuk penjelajah & terjemahan gambar)."""
    d = P.deteksi_game(folder)
    if not d:
        raise ValueError("Game tidak dikenali lagi (folder dipindah atau dihapus?).")
    pr = P.Proyek(folder)
    pr.engine, pr.varian, pr.root = d["engine"], d.get("varian"), d.get("root")
    if P.pakai_paket_kerja(pr, d) is None and bongkar:
        pr = P.siapkan_game(folder)
    return pr


def kompres_kira(folder):
    """Ruang Kecilkan ukuran: perkiraan hemat & lama tiap mode sebelum mulai (tingkat bawaan)."""
    pr = _pr_data(folder)
    if not pr.folder or not os.path.isdir(pr.folder):
        return None
    tk = P.SET.get("tingkat_kompres")
    k = P.kira_kompres(pr, tk if tk in P.TINGKAT_KOMPRES else "sedang")
    return {"total": P.fmt_ukuran(k["total"]), "ada": k["total"] > 0, "cepat": P.teks_kira_kompres(k["cepat"]), "lengkap": P.teks_kira_kompres(k["lengkap"]),
            "baru": k["cepat"]["detik"] is None or k["lengkap"]["detik"] is None}


def asisten_lewati_uji():
    """Tombol 'Lewati uji': uji Asisten di salinan dihentikan; teks yang sudah terambil tetap dipakai."""
    return P.lewati_uji_asisten()


def kompres_cukup():
    """Tombol 'Cukup sampai sini': kompres diselesaikan dengan file yang sudah jadi."""
    return P.cukupkan_kompres()


def istilah_data(folder):
    pr = _pr_data(folder)
    try:
        P.rapikan_istilah_tokoh(pr)          # "Istilah khusus: Covenant" yang tersimpan sebagai tokoh -> istilah biasa
    except Exception:
        P.catat_galat_diam()
    f_r = P.file_ringkas(pr)
    cerita, tokoh = P.baca_ringkasan(pr)
    return {"item": P.istilah_daftar(pr), "file": P.file_istilah(pr), "ringkasan": f_r,
            "ada_ringkasan": os.path.exists(f_r), "cerita": cerita, "tokoh": len(tokoh),
            "diekstrak": bool(P.ada_teks(pr)), "lain": P.seri_game_lain(pr)}


def tokoh_data(folder):
    return P.profil_tokoh_data(_pr_data(folder))


def tokoh_isi_ai(folder, nama):
    """Profil beberapa pembicara ditebak AI sekaligus; belum disimpan, diperiksa dulu di layar."""
    if P.BERHENTI.is_set() and K.selesai:
        P.BERHENTI = threading.Event()
    with (contextlib.redirect_stdout(io.StringIO()) if K.selesai else contextlib.nullcontext()):
        return P.isi_profil_ai(_pr_data(folder), nama)


def tokoh_simpan(folder, daftar, cerita=None):
    return {"jumlah": P.profil_tokoh_simpan(_pr_data(folder), cerita, daftar)}


def istilah_ambil(folder, nama_lain):
    """Satu seri: istilah + profil tokoh + gaya dari koreksi. -> {jumlah, tokoh, pelajaran}"""
    return P.seri_ambil(_pr_data(folder), nama_lain)


def mutu_model(folder):
    return P.mutu_model(_pr_data(folder))


def istilah_simpan(folder, item):
    pr = _pr_data(folder)
    return {"jumlah": P.istilah_tulis(pr, item or [])}


def istilah_kunci(folder, item, jenis="", pakai_asli=False):
    """Istilah / nama tokoh terpilih dikunci sekaligus (label | penuh | "" = lepas)."""
    return P.istilah_kunci(_pr_data(folder), item or [], str(jenis or ""), bool(pakai_asli))


def mutu_data(folder):
    pr = _pr_data(folder)
    if not P.ada_teks(pr):
        raise ValueError("Teks belum diambil. Jalankan Ambil teks dulu.")

    def tambahan(h):
        try:
            h["poles_masalah"] = len(P.poles_bermasalah(pr))
        except Exception:
            P.catat_galat_diam()
            h["poles_masalah"] = 0
    with contextlib.redirect_stdout(io.StringIO()):
        h = P.mutu_kelompok_simpanan(pr, 80, tambahan)          # daftar dibatasi: ribuan kalimat sekaligus membuat tampilan kehabisan memori
    if not h:
        raise ValueError("Teks belum diambil. Jalankan Ambil teks dulu.")
    return _mutu_lengkapi(pr, h)


def _mutu_lengkapi(pr, h):
    h["teks"] = pr.dir_teks
    u = P.baca_hasil_ulang(pr)
    h["ulang"] = u if u and not u.get("dilihat") else None
    return h


def mutu_terakhir(folder):
    """Hasil Cek mutu terakhir untuk langsung ditampilkan (basi=True: tampilan menyusul dengan mutu_data), atau None."""
    pr = _pr_data(folder)
    h = P.mutu_terakhir(pr) if P.ada_teks(pr) else None
    return _mutu_lengkapi(pr, h) if h else None


def poles_masalah(folder):
    """Cek mutu: baris hasil Poles yang menambah temuan Cek mutu atau menimpa perbaikanmu sendiri."""
    with contextlib.redirect_stdout(io.StringIO()):
        return P.poles_bermasalah(_pr_data(folder))


def poles_kembalikan(folder, ids):
    with contextlib.redirect_stdout(io.StringIO()):
        return {"jumlah": P.poles_kembalikan(_pr_data(folder), ids or [])}


def mutu_ulang_tutup(folder):
    """Cek mutu: kartu hasil terjemahan ulang terakhir sudah dilihat (tidak ditampilkan lagi)."""
    P.baca_hasil_ulang(_pr_data(folder), tandai_dilihat=True)
    return True


def mutu_ulang_lama(folder, eid):
    """Cek mutu: kalimat dari hasil terjemahan ulang dikembalikan ke terjemahan sebelumnya."""
    with contextlib.redirect_stdout(io.StringIO()):
        return P.hasil_ulang_kembalikan(_pr_data(folder), eid)


def mutu_biarkan(folder, ids):
    """Cek mutu: baris terpilih dibiarkan asli + masuk kamus jangan diterjemahkan."""
    with contextlib.redirect_stdout(io.StringIO()):
        return P.biarkan_asli_pilihan(_pr_data(folder), ids or [])


def cek_inject(folder):
    pr = _pr_data(folder)
    with contextlib.redirect_stdout(io.StringIO()):
        return {"kode": P.hitung_kode_beda(pr) if P.ada_teks(pr) else 0}


def ekspor_tabel(folder, fmt="xlsx", hanya_belum=False):
    path, n = P.ekspor_tabel(_pr_data(folder), fmt, bool(hanya_belum))
    return {"path": path, "nama": os.path.basename(path), "jumlah": n, "ukuran": P.fmt_ukuran(os.path.getsize(path))}


def impor_tabel(path, folder):
    return P.impor_tabel(_pr_data(folder), _dalam_root(path))


def ekspor_tmx():
    path, n = P.ekspor_tmx()
    return {"path": path, "nama": os.path.basename(path), "jumlah": n, "ukuran": P.fmt_ukuran(os.path.getsize(path))}


def ekspor_pekerjaan(folder):
    path, n = P.ekspor_pekerjaan(_pr_data(folder))
    return {"path": path, "nama": os.path.basename(path), "jumlah": n, "ukuran": P.fmt_ukuran(os.path.getsize(path))}


def pasang_pekerjaan(path, folder):
    n = P.impor_pekerjaan(_pr_data(folder), _dalam_root(path))
    return {"jumlah": n}


def daftar_kalimat(folder, status="", cari="", mulai=0, batas=50):
    """Daftar kalimat per halaman dari indeks SQLite proyek.db (disamakan otomatis dengan teks/*.json)."""
    pr = _pr_data(folder)
    if not P.ada_teks(pr):
        raise ValueError("Teks belum diambil. Jalankan Ambil teks dulu.")
    return P.db_halaman(pr, status or "", cari or "", "", int(mulai or 0), int(batas or 50))


def ubah_entri(folder, rel, eid, tl):
    return P.ubah_terjemahan(_pr_data(folder), rel, eid, tl)


def mutu_simpan(folder, rel, eid, tl, setuju=False):
    """Cek mutu: simpan satu kalimat (setuju=True: 'Sudah benar'). Daftar yang sudah ditambal ikut dikembalikan."""
    pr = _pr_data(folder)
    with contextlib.redirect_stdout(io.StringIO()):
        r = P.betulkan_kalimat(pr, rel, eid, str(tl), bool(setuju))
        P.hasil_ulang_dibetulkan(pr, eid, str(tl), [x["judul"] for x in r["sisa"]])
    if r["mutu"]:
        r["mutu"] = _mutu_lengkapi(pr, r["mutu"])
    return r


def mutu_benar(folder, ids):
    """Cek mutu: kalimat terpilih memang sudah benar (tanda 'Sudah oke'), tidak dilaporkan lagi."""
    with contextlib.redirect_stdout(io.StringIO()):
        return {"jumlah": P.tandai_benar(_pr_data(folder), ids or [])}


# ---------------------------------------------------------------- editor lanjut (tanda, cari & ganti, bantu terjemah)
def _pr_editor(folder):
    pr = _pr_data(folder)
    if not P.ada_teks(pr):
        raise ValueError("Teks belum diambil. Jalankan Ambil teks dulu.")
    return pr


def ed_info(folder):
    """Data awal editor: pengaturan tombol bantu + jumlah baris bertanda kuning + pola pelindung."""
    pr = _pr_data(folder)
    f = P.file_pola_lindung(pr)
    try:
        n_uji = P.terapkan_ubah_uji(pr)
    except Exception:
        n_uji = 0
    try:
        n_lain = P.rapikan_tanda_lain_sekali(pr)     # baris berbahasa sumber yang dulu ditandai 'bahasa lain'
    except Exception:
        n_lain = 0
    return {"engine": pr.engine, "ubah_uji": n_uji, "lain_dilepas": n_lain, "tombol_mesin": bool(P.SET.get("tombol_mesin", True)), "mesin": P.MESIN_NAMA[P.mesin_dipilih()].split(" (")[0],
            "mesin_siap": P.mesin_siap(P.mesin_dipilih()), "ada_ai": bool(P.SET.get("gemini_keys") or P.SET.get("groq_keys")
                                                                        or P.SET.get("openrouter_keys") or P.SET.get("penyedia_lain")),
            "pola_lindung": open(f, encoding="utf-8-sig").read() if os.path.exists(f) else "", "file_pola": f}


def ed_statistik(folder):
    return P.statistik_teks(_pr_editor(folder))


def ringkasan_game(folder):
    """Satu kartu ringkas per game: progres, mutu, cakupan Uji main, teks lolos, tokoh & istilah."""
    pr = _pr_editor(folder)
    st = P.statistik_teks(pr)
    t = st["total"]
    lolos = next((f["jumlah"] for f in st["file"] if f["rel"] == P.REL_LOLOS), 0)
    try:
        tanda = P.baca_json(os.path.join(pr.kerja, "tanda_editor.json"))
        bagian_ok = sum(1 for v in tanda.values() if isinstance(v, dict) and v.get("s"))
    except Exception:
        bagian_ok = 0
    sesi = None
    f_l = os.path.join(P.dir_uji(pr), "laporan_sesi.json")
    if os.path.exists(f_l):
        sesi = time.strftime("%d-%m %H:%M", time.localtime(os.path.getmtime(f_l)))
    try:
        n_ist = sum(1 for x in P.istilah_daftar(pr) if x.get("tl"))
    except Exception:
        n_ist = 0
    try:
        model = P.mutu_model(pr)["game"][:3]
    except Exception:
        model = []
    return {"jumlah": t["jumlah"], "selesai": t["selesai"], "kosong": t["kosong"], "sama": t["sama"], "kode": t["kode"],
            "cek": t["t_cek"], "dilihat": t["dilihat"], "lolos": lolos, "bagian": len(st["file"]), "bagian_ok": bagian_ok,
            "tokoh": len(P.baca_ringkasan(pr)[1]), "istilah": n_ist, "uji_terakhir": sesi, "model": model}


def ed_cakupan(folder, rel):
    """id baris di file bagian ini yang pernah tampil saat Uji main."""
    return sorted(P.baca_cakupan(_pr_editor(folder)).get(rel, ()))


def ed_cari(folder, q, opsi=None):
    return P.cari_semua(_pr_editor(folder), q, opsi or {})


def ed_ganti(folder, q, ganti, opsi=None, terapkan=False, ids=None):
    return P.ganti_semua(_pr_editor(folder), q, ganti, opsi or {}, bool(terapkan), ids)


def ed_tanda(folder, item, tanda):
    return {"jumlah": P.ubah_tanda(_pr_editor(folder), item or [], tanda or "")}


def ed_saran(folder, teks):
    with contextlib.redirect_stdout(io.StringIO()):
        return P.saran_kamus(_pr_editor(folder), teks)


def ed_bantu_mesin(folder, teks):
    try:
        return P.bantu_mesin(_pr_data(folder), teks)
    except P.MesinGagal as ex:
        raise ValueError(str(ex))


def ed_bantu_ai(folder, teks, konteks=None):
    with contextlib.redirect_stdout(io.StringIO()):
        P.BERHENTI = threading.Event() if P.BERHENTI.is_set() and K.selesai else P.BERHENTI
        return P.bantu_ai(_pr_data(folder), teks, konteks or {})


def ed_cek_baris(folder, file, path, teks, tl="", kind=""):
    """Debug baris berisiko: tempat teks asli dipakai di kode game, bisa diuji langsung atau tidak,
    dan (Ren'Py) apakah baris kode Python hasil terjemahan masih valid."""
    pr = _pr_data(folder)
    return {"rujukan": P.cek_rujukan_kode(pr, teks), "target": P.target_uji(pr, {"file": file, "path": path}),
            "uji": pr.engine in P.MESIN_WEB, "sintaks_py": P.cek_sintaks_py(teks, tl) if pr.engine == "RENPY" else ""}


def _kamus_jt(pr):
    """Kamus jangan diterjemahkan (per game + bersama) dan, untuk Unity, keputusan AI per jalur field."""
    def baca(f):
        try:
            with open(f, encoding="utf-8-sig") as fh:
                return fh.read()
        except OSError:
            return ""
    d = {"jt": baca(P.file_jangan_terjemah(pr)) or P.KEPALA_JT, "jt_bersama": baca(P.file_jangan_terjemah_bersama()) or P.KEPALA_JT}
    if pr.engine in ("UNITY", "GODOT"):
        d["ai"] = P.ai_pilah_ringkas(pr)
        d["ai_aktif"] = bool(P.SET.get("ai_pilah", True))
    return d


def ekstrak_opsi(folder):
    """Opsi & aturan ambil teks per game (MV/MZ: opsi + aturan_ekstrak.txt; Unity: aturan_unity.txt) + kamus jangan
    diterjemahkan (semua engine)."""
    pr = _pr_data(folder)
    d = _ekstrak_opsi(pr)
    d.update(_kamus_jt(pr))
    return d


def _ekstrak_opsi(pr):
    if pr.engine == "UNITY":
        try:
            with open(P.file_aturan_unity(pr), encoding="utf-8-sig") as f:
                aturan = f.read()
        except OSError:
            aturan = P.TEMPLAT_ATURAN_UNITY
        return {"bisa": True, "unity": True, "opsi": {}, "ket": {}, "aturan": aturan, "ada_teks": P.ada_teks(pr),
                "laporan_versi": ""}
    try:
        with open(P.file_aturan_ekstrak(pr), encoding="utf-8-sig") as f:
            aturan = f.read()
    except OSError:
        aturan = P.CONTOH_ATURAN
    lap = os.path.join(pr.kerja, "laporan_versi_baru.txt")
    return {"bisa": pr.engine in ("MV", "MZ"), "opsi": P.baca_opsi_ekstrak(pr), "ket": P.KET_OPSI_EKSTRAK,
            "aturan": aturan, "ada_teks": P.ada_teks(pr), "laporan_versi": lap if os.path.exists(lap) else ""}


def ekstrak_opsi_simpan(folder, opsi=None, aturan=None, jt=None, jt_bersama=None, ai_aktif=None):
    pr = _pr_data(folder)
    hasil = {}
    if jt is not None:
        hasil["jt"] = P.simpan_jangan_terjemah(P.file_jangan_terjemah(pr), jt)
    if jt_bersama is not None:
        hasil["jt_bersama"] = P.simpan_jangan_terjemah(P.file_jangan_terjemah_bersama(), jt_bersama)
    if ai_aktif is not None:
        P.SET["ai_pilah"] = bool(ai_aktif)
        P.simpan_pengaturan()
    if opsi is not None:
        hasil["opsi"] = P.simpan_opsi_ekstrak(pr, opsi)
    if aturan is not None and pr.engine in ("UNITY", "MV", "MZ"):
        unity = pr.engine == "UNITY"
        n, salah = (P.periksa_aturan_unity if unity else P.periksa_aturan_ekstrak)(aturan)
        if salah:
            raise ValueError("Aturan tidak dikenali: " + "; ".join(salah[:3]) + (
                ". Tulis ignore_asset:, allow_asset:, ignore_field:, allow_field: atau ignore_text: (regex)" if unity
                else ". Tulis note: NamaTag atau plugin: NamaPlugin.parameter"))
        os.makedirs(pr.kerja, exist_ok=True)
        f = P.file_aturan_unity(pr) if unity else P.file_aturan_ekstrak(pr)
        with open(f + ".tmp", "w", encoding="utf-8") as fh:
            fh.write(str(aturan))
        os.replace(f + ".tmp", f)
        hasil["aturan"] = n
    return hasil


def ai_pilah_lupakan(folder):
    """Keputusan AI per jalur field game ini dihapus: dinilai ulang saat Ambil teks berikutnya (kamus tidak disentuh)."""
    return {"ok": P.ai_pilah_lupakan(_pr_data(folder))}


def ed_pola_simpan(folder, teks):
    salah = P.periksa_pola_lindung(teks)
    if salah:
        raise ValueError("Pola tidak valid: " + "; ".join(salah[:3]))
    pr = _pr_data(folder)
    f = P.file_pola_lindung(pr)
    os.makedirs(os.path.dirname(f), exist_ok=True)
    with open(f + ".tmp", "w", encoding="utf-8") as fh:
        fh.write(str(teks or ""))
    os.replace(f + ".tmp", f)
    return {"jumlah": len(P.baca_pola_lindung(pr))}


# ---------------------------------------------------------------- pengaturan mesin non-AI (Google / DeepL)
def mesin_info():
    m = P.mesin_status()
    m["mode_tl"] = P.mode_tl_info()
    m["mode_tl_ket"] = P.KET_MODE_TL
    m["cek_kualitas"] = str(P.SET.get("cek_kualitas", "otomatis")) != "mati"
    m["kuota_tunggu"] = P.SET.get("kuota_habis", "pindah") == "tunggu"
    return m


def atur_mesin(opsi):
    """opsi: {mesin, mode, tombol, deepl_key, google_key, batas: {mesin: karakter}} (yang tidak dikirim tidak diubah)."""
    o = opsi or {}
    S = P.SET
    if "mesin" in o:
        if o["mesin"] not in P.MESIN_NAMA:
            raise ValueError("Mesin tidak dikenal.")
        S["mesin_bantu"] = o["mesin"]
    if "mode" in o:
        if o["mode"] not in P.MODE_MESIN:
            raise ValueError("Mode tidak dikenal.")
        S["mode_mesin"] = o["mode"]
    if "mode_terjemahan" in o:
        P.terapkan_mode_tl(o["mode_terjemahan"])
    if "gerbang" in o:                   # Lanjutan: "ikut" = kembali ke isian mode
        g = o["gerbang"]
        if g == "ikut":
            g = P.MODE_TL[P.mode_tl_info()["mode"]]["gerbang_batch"]
        if g not in ("longgar", "ketat", "mati"):
            raise ValueError("Gerbang tidak dikenal.")
        S["gerbang_batch"] = g
    if "tombol" in o:
        S["tombol_mesin"] = bool(o["tombol"])
    if "hemat" in o:
        S["mode_hemat_batch"] = bool(o["hemat"])
    if "cek_kualitas" in o:
        S["cek_kualitas"] = "otomatis" if o["cek_kualitas"] else "mati"
    if "kuota_tunggu" in o:
        S["kuota_habis"] = "tunggu" if o["kuota_tunggu"] else "pindah"
    for k in ("deepl_key", "google_key"):
        if k in o:
            v = P.bersihkan_key(o[k] or "")
            if not v:                                   # dulu kolom kosong + Simpan diam-diam menghapus key
                raise ValueError("Tempel key dulu. Untuk menghapus key yang tersimpan, tekan Hapus key.")
            if len(v) < 20:
                raise ValueError("Itu bukan API key (terlalu pendek). Salin seluruh key lalu tempel.")
            S[k] = v
    if o.get("hapus_key") in ("deepl_key", "google_key"):
        S[o["hapus_key"]] = ""
    if "batas" in o:
        b = dict(S.get("mesin_batas_harian") or {})
        for m, v in (o["batas"] or {}).items():
            if m in P.MESIN_NAMA:
                try:
                    b[m] = max(1000, int(v))
                except (TypeError, ValueError):
                    b.pop(m, None)
        S["mesin_batas_harian"] = b
    if o.get("lepas_jeda"):
        st = P._mesin_st()
        st["blok"].pop(o["lepas_jeda"], None)
        P._mesin_simpan(st)
    P.simpan_pengaturan()
    return mesin_info()


def deepl_periksa():
    """Periksa key DeepL tersimpan (jenis Free/Pro, sisa karakter, atau galat 403/456). Dijalankan di latar."""
    return {"cek": P.deepl_cek_key(), "info": mesin_info()}


# ---------------------------------------------------------------- pengaturan lanjutan (inti Rust, verifikasi, penyimpanan, APK web)
_OPSI_LANJUT = {
    "gunakan_rust_core": bool, "unity_pindai_biner": bool, "verifikasi_pasca_kompilasi": bool,
    "kecualikan_tileset_kompresi": bool, "fix_garis_hitam_webview": bool, "apk_cheat": bool, "apk_auto_dash": bool,
    "qa_sebelum_inject": bool, "atlas_otomatis": bool, "video_hardware": bool,
    "kompres_webp": bool, "area_kerja_internal": bool, "openrouter_tanpa_log": bool,
    "gerbang_batch": ("longgar", "ketat", "mati"),
    "batas_ruang_kosong_gb": float, "auto_arsip_proyek_hari": int, "hapus_bak_lama": bool, "bak_lama_hari": int,
    "mode_render_apk": ("tajam", "halus"), "apk_mode_layar": ("normal", "stretch"),
    "apk_mode_kontrol": ("gamepad", "touchscreen", "mati"), "apk_tipe_pad": ("dpad", "dpad8", "analog"), "apk_preset_pad": ("xbox", "ps", "switch", "retro", "klasik"),
    "apk_opasitas_pad": (30, 45, 60, 80), "uji_pad": ("tampil", "sembunyi", "mati"),
    "teks_font": ("asli", "sans", "piksel"), "teks_ukuran": (100, 110, 125, 150), "teks_garis": ("asli", "tebal"),
    "apk_teks_jelas": bool,
    "apk_menu_ringan": bool, "apk_tanda_v1": bool, "kompres_hemat": bool, "kompres_mode": ("cepat", "lengkap"), "kompres_saat_cas": bool, "apk_menu_fps_tampil": bool, "apk_menu_fps_batas": (0, 60, 30),
    "apk_lancar": ("otomatis", "hemat", "penuh", "mati"),
    "asisten_mode": ("otomatis", "beritahu", "mati"), "asisten_ikon": ("selalu", "catatan", "mati"),
    "asisten_ai": bool,
}


def opsi_lanjut():
    """Nilai pengaturan lanjutan + status inti Rust (untuk lencana di Pengaturan)."""
    S = P.SET
    return {"nilai": {k: P.set_asli(k, P.DEFAULT.get(k)) for k in _OPSI_LANJUT}, "inti": P.status_inti(),
            "bebas": P.fmt_ukuran(P.ruang_bebas(P.KERJA) or 0)}


def atur_opsi_lanjut(opsi):
    S = P.SET
    for k, v in (opsi or {}).items():
        jenis = _OPSI_LANJUT.get(k)
        if jenis is None:
            raise ValueError(f"Pengaturan tidak dikenal: {k}")
        if isinstance(jenis, tuple):
            if v not in jenis:
                raise ValueError(f"Nilai {k} harus salah satu dari: {', '.join(map(str, jenis))}")
            S[k] = v
        elif jenis is float:
            S[k] = max(0.0, min(64.0, float(v)))
        elif jenis is int:
            S[k] = max(1, min(3650, int(v)))
        else:
            S[k] = bool(v)
    P.simpan_pengaturan()
    if "gunakan_rust_core" in (opsi or {}):
        P.inti_rust(paksa=True)
    return opsi_lanjut()


def proyek_kelola():
    """Daftar proyek dengan ukuran, terakhir disentuh, progres dan status (aktif/selesai/terbengkalai)."""
    out = P.daftar_proyek_kelola()
    for x in out:
        x["ukuran"] = P.fmt_ukuran(x["kerja"] + x["asli"])
    return {"proyek": out, "bebas": P.fmt_ukuran(P.ruang_bebas(P.KERJA) or 0)}


def proyek_hapus(nama, hapus_cadangan=False):
    if not K.selesai:
        raise RuntimeError("Tunggu proses yang berjalan selesai dulu.")
    return P.hapus_proyek(nama, bool(hapus_cadangan))


def qa_audit(folder):
    """Asisten QA lokal: -> laporan_qa.json (ringkasan + temuan)."""
    return P.audit_qa_lokal(_pr(folder)) or {"ringkasan": {"kritis": 0, "peringatan": 0, "saran": 0}, "temuan": []}


def qa_perbaiki(folder):
    """Pulihkan semua kode \\N[x]/\\V[x] rusak yang pasti benar, lalu audit ulang."""
    pr = _pr(folder)
    n = P.qa_perbaiki_tag(pr)
    return {"diperbaiki": n, "laporan": P.audit_qa_lokal(pr)}


def qa_gaya_ai(folder, maks=60):
    """QA tahap B: audit gaya bahasa dengan AI (memakai kuota). -> laporan_qa.json terbaru."""
    pr = _pr(folder)
    P.audit_gaya_ai(pr, int(maks or 60))
    return P.baca_json(os.path.join(pr.kerja, "laporan_qa.json"))


def qa_terapkan(folder, indeks):
    """Terapkan saran_perbaikan laporan QA untuk nomor entri terpilih."""
    pr = _pr(folder)
    return {"diterapkan": P.qa_terapkan_saran(pr, indeks or []), "laporan": P.audit_qa_lokal(pr)}


def bersihkan_cepat(mode="aman"):
    if not K.selesai:
        raise RuntimeError("Tunggu proses yang berjalan selesai dulu.")
    return P.bersihkan_cache("menyeluruh" if mode == "menyeluruh" else "aman")


# ---------------------------------------------------------------- penyedia lain (kompatibel OpenAI: OpenAI, DeepSeek, xAI, Mistral…)
PENYEDIA_CONTOH = {
    "openai": {"nama": "OpenAI", "base": "https://api.openai.com/v1", "model": "gpt-5-mini"},
    "deepseek": {"nama": "DeepSeek", "base": "https://api.deepseek.com/v1", "model": "deepseek-chat"},
    "xai": {"nama": "xAI Grok", "base": "https://api.x.ai/v1", "model": "grok-4-fast"},
    "mistral": {"nama": "Mistral", "base": "https://api.mistral.ai/v1", "model": "mistral-small-latest"},
    "cerebras": {"nama": "Cerebras", "base": "https://api.cerebras.ai/v1", "model": "gpt-oss-120b"},
    "anthropic": {"nama": "Claude", "base": "https://api.anthropic.com/v1", "model": "claude-haiku-5-5"},
    "zai": {"nama": "Z.ai", "base": "https://api.z.ai/api/paas/v4", "model": "glm-4.7-flash, glm-4.5-flash"},
    "cloudflare": {"nama": "Cloudflare", "base": "https://api.cloudflare.com/client/v4/accounts/ID_AKUN/ai/v1",
                   "model": "@cf/zai-org/glm-5.3, @cf/openai/gpt-oss-120b, @cf/qwen/qwen3.8-27b, "
                            "@cf/zai-org/glm-4.7-flash, @cf/google/gemma-4-26b-a4b-it, "
                            "@cf/aisingapore/gemma-sea-lion-v4-27b-it"},
}


def penyedia_lain_daftar():
    out = []
    for i, p in enumerate(P.SET.get("penyedia_lain", [])):
        base, ms = P.rapikan_penyedia_lain(p.get("base", ""), p.get("models", []))
        # urutan yang benar-benar dipakai saat menerjemahkan (kualitas dulu, model khusus paling belakang)
        out.append({"i": i, "nama": p.get("nama", ""), "base": base, "model": ", ".join(P.urut_model_lain(ms)),
                    "key": [P.samarkan(k) for k in p.get("keys", [])]})
    return {"daftar": out, "contoh": PENYEDIA_CONTOH}


def penyedia_lain_tambah(nama, base, key, model):
    nama, base, model = str(nama or "").strip(), str(base or "").strip().rstrip("/"), str(model or "").strip()
    key = P.bersihkan_key(key or "")
    if not nama or not re.match(r"^https://[\w.-]+(:\d+)?(/[\w./-]*)?$", base):
        raise ValueError("Isi nama dan alamat API (diawali https://, mis. https://api.deepseek.com/v1).")
    if len(key) < 16:
        raise ValueError("API key terlalu pendek. Salin seluruh key lalu tempel.")
    models = [m.strip() for m in re.split(r"[,\n]", model) if m.strip()]
    if not models:
        raise ValueError("Isi nama model (mis. deepseek-chat). Bisa beberapa, pisahkan dengan koma.")
    if "ID_AKUN" in base:
        raise ValueError("Ganti ID_AKUN di alamat API dengan Account ID Cloudflare kamu (ada di dasbor Cloudflare).")
    base, models = P.rapikan_penyedia_lain(base, models)
    daftar = P.SET.setdefault("penyedia_lain", [])
    for p in daftar:
        if P.rapikan_penyedia_lain(p.get("base", ""), [])[0] == base:
            p["base"] = base
            if key not in p.setdefault("keys", []):
                p["keys"].append(key)
            p["models"] = models
            p["nama"] = nama
            break
    else:
        daftar.append({"nama": nama, "base": base, "keys": [key], "models": models})
    P.simpan_pengaturan()
    return penyedia_lain_daftar()


def penyedia_lain_hapus(i):
    daftar = P.SET.get("penyedia_lain", [])
    if not 0 <= int(i) < len(daftar):
        raise ValueError("Penyedia tidak ditemukan.")
    del daftar[int(i)]
    P.simpan_pengaturan()
    return penyedia_lain_daftar()


# ---------------------------------------------------------------- pintu masuk dari Kotlin
def rilis_terbaru():
    """Info rilis terbaru di GitHub (cadangan bila fetch dari halaman diblokir)."""
    import requests
    r = requests.get("https://api.github.com/repos/Eka-Maulana/NgertiGame/releases/latest",
                     headers={"Accept": "application/vnd.github+json"}, timeout=15)
    if r.status_code == 404:
        return {"status": 404}
    r.raise_for_status()
    j = r.json()
    return {"status": 200, "tag_name": j.get("tag_name", ""), "body": j.get("body") or "", "html_url": j.get("html_url", ""),
            "published_at": j.get("published_at", ""),
            "assets": [{"name": x.get("name", ""), "size": x.get("size", 0), "browser_download_url": x.get("browser_download_url", "")}
                       for x in j.get("assets") or []]}


def kamus_global_data(cari="", batas=200):
    return P.kamus_global_daftar(cari, batas)


def kamus_global_simpan(k, daftar_t, asli=None):
    return {"jumlah": P.kamus_global_simpan(k, daftar_t, asli)}


def kamus_global_aktif(nyala):
    P.SET["kamus_global"] = bool(nyala)
    if nyala:
        P.SET["pakai_kamus"] = True
    P.simpan_pengaturan()
    return {"aktif": bool(nyala)}


# ---------------------------------------------------------------- bersihkan ruang
_RUANG = {}          # id -> path, hanya path dari daftar terakhir yang boleh dihapus


def _ukuran(path):
    try:
        return os.path.getsize(path) if os.path.isfile(path) else _ukuran_folder(path, 200000)
    except OSError:
        return 0


def ruang_data():
    """Daftar data yang bisa dihapus untuk melegakan penyimpanan. aman=True: boleh dihapus tanpa ragu."""
    _RUANG.clear()
    out = []

    def tambah(kel, nama, path, ket, aman):
        if not os.path.exists(path):
            return
        b = _ukuran(path)
        if b <= 0 and os.path.isfile(path):
            return
        i = str(len(_RUANG) + 1)
        _RUANG[i] = path
        out.append({"id": i, "kelompok": kel, "nama": nama, "ket": ket, "bytes": b, "ukuran": P.fmt_ukuran(b),
                    "aman": aman, "berkas": os.path.isfile(path)})

    sisa = []
    if os.path.isdir(P.KERJA):
        for g in sorted(os.listdir(P.KERJA), key=str.lower):
            d = os.path.join(P.KERJA, g)
            if not os.path.isdir(d):
                continue
            kom = os.path.join(d, "kompres")
            if os.path.isdir(kom):
                for t in sorted(os.listdir(kom)):
                    if os.path.isdir(os.path.join(kom, t)):
                        tambah("Cache kompres", f"{g} ({t})", os.path.join(kom, t),
                               "Hasil kompres yang disimpan agar kompres ulang cepat. Aman dihapus (kompres ulang bila perlu).", True)
            tambah("Cache kompres", f"{g} (video pengganti)", os.path.join(d, "video"),
                   "Video terjemahan yang sudah diubah ke format/resolusi asli. Aman dihapus (dibuat ulang saat Inject).", True)
            tambah("Sisa proses", f"{g}: folder kemas APK", os.path.join(d, "_kemas"),
                   "Folder sementara saat membuat APK. Aman dihapus.", True)
            tambah("Cadangan teks", f"{g}: teks sebelum impor", os.path.join(d, "teks_sebelum_impor"),
                   "Teks lama sebelum memasang berkas pekerjaan.", False)
            hari_b = int(P.SET.get("bak_lama_hari", 14) or 14)
            daftar_b, umur_g = P.cadangan_bak_proyek(d)
            for p_b, _ub, mt in sorted(daftar_b):
                umur_b = int((time.time() - mt) / 86400)
                lama_b = umur_g >= hari_b and umur_b >= hari_b
                tambah("Cadangan .bak", f"{g}: {os.path.relpath(p_b, d)} ({umur_b} hari)", p_b,
                       f"Cadangan sementara (teks sebelum Ambil teks ulang, ringkasan lama, dll.). Yang dicentang berasal dari "
                       f"game yang sudah {hari_b} hari atau lebih tidak dipakai. Terjemahanmu sekarang tidak ikut terhapus.",
                       lama_b)
    for akar in (P.KERJA, getattr(P, "DIR_ANDROID", ""), getattr(P, "DIR_APK_HASIL", "")):
        if akar and os.path.isdir(akar):
            for r, ds, fs in os.walk(akar):
                for f in fs:
                    if f.endswith((".oct_tmp", ".tmp", ".sementara")):
                        sisa.append(os.path.join(r, f))
    for p in sisa[:300]:
        tambah("Sisa proses", os.path.relpath(p, _ROOT), p, "File setengah jadi dari proses yang terhenti.", True)
    imp = os.path.join(_ROOT, "_impor")
    if os.path.isdir(imp):
        for f in sorted(os.listdir(imp)):
            tambah("Berkas impor", f, os.path.join(imp, f), "Salinan berkas yang pernah dibuka dari penyimpanan.", True)
    d = getattr(P, "DIR_APK_HASIL", "")
    if d and os.path.isdir(d):
        for f in sorted(os.listdir(d), key=str.lower):
            if not f.endswith((".tmp", ".oct_tmp")):
                tambah("APK hasil", f, os.path.join(d, f), "APK terjemahan yang sudah dibuat. Hapus bila sudah dipasang/disalin.", False)
    d = getattr(P, "DIR_ANDROID", "")
    if d and os.path.isdir(d):
        for f in sorted(os.listdir(d), key=str.lower):
            if not f.endswith(".oct_tmp"):
                tambah("Game kecil (Android)", f, os.path.join(d, f), "Salinan game yang sudah dikecilkan.", False)
    if os.path.isdir(P.ASLI):
        for f in sorted(os.listdir(P.ASLI), key=str.lower):
            tambah("Cadangan asli", f, os.path.join(P.ASLI, f),
                   "Salinan file asli sebelum Inject. Tanpa ini, Pulihkan/inject ulang tidak bisa.", False)
    total = sum(x["bytes"] for x in out)
    return {"item": out, "total": P.fmt_ukuran(total)}


def ruang_hapus(ids):
    """Hapus item terpilih dari daftar ruang_data terakhir."""
    if not K.selesai:
        raise RuntimeError("Tunggu proses yang berjalan selesai dulu.")
    akar = os.path.realpath(_ROOT)
    lega, n, gagal = 0, 0, []
    for i in ids or []:
        p = _RUANG.get(str(i))
        if not p:
            continue
        rp = os.path.realpath(p)
        if not rp.startswith(akar + os.sep) or not os.path.exists(rp):
            continue
        b = _ukuran(rp)
        try:
            if os.path.isdir(rp) and not os.path.islink(p):
                shutil.rmtree(rp)
            else:
                os.remove(p)
            lega += b
            n += 1
        except OSError as e:
            gagal.append(f"{os.path.basename(p)}: {e}")
        _RUANG.pop(str(i), None)
    return {"dihapus": n, "lega": P.fmt_ukuran(lega), "gagal": gagal}


# ---------------------------------------------------------------- penjelajah file game
_MIME_J = {".png": "image/png", ".ogg": "audio/ogg", ".mp3": "audio/mpeg", ".wav": "audio/wav", ".m4a": "audio/mp4",
           ".opus": "audio/ogg", ".flac": "audio/flac", ".webm": "video/webm", ".mp4": "video/mp4"}


def pj_daftar(folder, rel=""):
    d = P.jelajah_daftar(_pr_data(folder, bongkar=not rel), rel or "")
    for x in d["isi"]:
        if "ukuran" in x:
            x["uk"] = P.fmt_ukuran(x["ukuran"])
    return d


def pj_buka(folder, rel):
    """Buka satu berkas: gambar/audio jadi data URL untuk pratinjau, teks/hex apa adanya."""
    import base64
    h = P.jelajah_buka(_pr_data(folder), rel)
    h["uk"] = P.fmt_ukuran(h["ukuran"])
    p = h.pop("pratinjau", None)
    if p:
        eks = os.path.splitext(p)[1].lower()
        if h["jenis"] == "gambar" and os.environ.get("NGERTI_CACHE"):
            from PIL import Image
            with Image.open(p) as im:
                im.load()
                h["url"] = _url_gambar(im, 1600, 90)
        elif h["jenis"] == "gambar":
            from PIL import Image
            with Image.open(p) as im:
                if max(im.size) > 1600:
                    im.thumbnail((1600, 1600))
                    buf = io.BytesIO()
                    im.save(buf, "PNG")
                    data = buf.getvalue()
                else:
                    data = open(p, "rb").read()
            h["url"] = "data:image/png;base64," + base64.b64encode(data).decode()
        elif os.path.getsize(p) <= 15 * 1048576 and eks in _MIME_J:
            h["url"] = "data:" + _MIME_J[eks] + ";base64," + base64.b64encode(open(p, "rb").read()).decode()
        else:
            h["catatan"] = (h.get("catatan") or "") + " Terlalu besar atau tidak bisa diputar di sini; simpan untuk membukanya di aplikasi lain."
    return h


def pj_ekspor(folder, rel):
    path = P.jelajah_ekspor(_pr_data(folder), rel)
    return {"path": path, "nama": os.path.basename(path), "ukuran": P.fmt_ukuran(os.path.getsize(path))}


def pj_ekspor_folder(folder, rel):
    path, n = P.jelajah_ekspor_folder(_pr_data(folder), rel or "")
    return {"path": path, "nama": os.path.basename(path), "jumlah": n, "ukuran": P.fmt_ukuran(os.path.getsize(path))}


def pj_ganti(folder, rel, sumber):
    return P.jelajah_ganti(_pr_data(folder), rel, _dalam_root(sumber))


def pj_batal(folder, rel):
    return {"dibatalkan": P.jelajah_batal_ganti(_pr_data(folder), rel)}


# ---------------------------------------------------------------- terjemahkan gambar (pilih folder, pindai, cek & edit, buat)
_THUMB_MAKS_BERKAS = 400


def _url_gambar(im, maks, mutu=80):
    """Gambar untuk tampilan: disimpan sebagai berkas .webp di cacheDir/thumbs dan dikembalikan sebagai URL file://
    (dirender langsung oleh WebView, tanpa base64 yang menggandakan memori Python & JS).
    Di luar aplikasi Android (tanpa NGERTI_CACHE) tetap data URL."""
    cache = os.environ.get("NGERTI_CACHE")
    if not cache:
        return _data_url(im, maks)
    import hashlib
    from PIL import features
    im = im.copy()
    if max(im.size) > maks:
        im.thumbnail((maks, maks))
    if im.mode not in ("RGB", "RGBA"):
        im = im.convert("RGBA")
    buf = io.BytesIO()
    if features.check("webp"):
        im.save(buf, "WEBP", quality=mutu, method=3)
        eks = ".webp"
    elif im.mode == "RGB":
        im.save(buf, "JPEG", quality=mutu)
        eks = ".jpg"
    else:
        im.save(buf, "PNG")
        eks = ".png"
    data = buf.getvalue()
    d = os.path.join(cache, "thumbs")
    os.makedirs(d, exist_ok=True)
    p = os.path.join(d, hashlib.md5(data).hexdigest() + eks)
    if not os.path.exists(p):
        with open(p + ".tmp", "wb") as f:
            f.write(data)
        os.replace(p + ".tmp", p)
        _pangkas_thumbs(d)
    return "file://" + p


def _pangkas_thumbs(d):
    try:
        isi = [os.path.join(d, f) for f in os.listdir(d)]
        if len(isi) <= _THUMB_MAKS_BERKAS:
            return
        isi.sort(key=lambda x: os.path.getmtime(x))
        for x in isi[:len(isi) - _THUMB_MAKS_BERKAS * 3 // 4]:
            os.remove(x)
    except OSError:
        pass


def _data_url(im, maks):
    import base64
    from PIL import Image
    im = im.copy()
    if max(im.size) > maks:
        im.thumbnail((maks, maks))
    if im.mode not in ("RGB", "RGBA", "L", "LA"):
        im = im.convert("RGBA")
    buf = io.BytesIO()
    if im.mode in ("RGB", "L"):
        im.save(buf, "JPEG", quality=85)
        return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()
    im.save(buf, "PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


def gbr_folder(folder):
    pr = _pr_data(folder, bongkar=True)
    st = P.gbr_status(pr)
    fl = P.gbr_folder_daftar(pr)
    return {"folder": fl, "pilihan": st.get("folder"), "otomatis": [x["folder"] for x in fl if x["saran"]],
            "dipindai": len(st["hasil"]), "bertulisan": sum(1 for v in st["hasil"].values() if v.get("status") == "teks"),
            "dibuat": sum(1 for v in st["hasil"].values() if v.get("dibuat"))}


def gbr_kecil(folder, rel, maks=160):
    """Gambar game (format apa pun yang terbaca) sebagai data URL kecil."""
    _, h = P._gbr_buka(_pr_data(folder), rel)
    return _url_gambar(h["gambar"], min(int(maks), 720) if os.environ.get("NGERTI_CACHE") else int(maks))


def gbr_pilih(folder, pilihan):
    pr = _pr_data(folder)
    st = P.gbr_status(pr)
    st["folder"] = list(pilihan or [])
    P.gbr_simpan(pr, st)
    return True


def gbr_daftar(folder, lihat=None):
    """lihat: None = folder yang terakhir dipilih/dipindai, "semua", atau nama satu folder."""
    d = P.gbr_daftar(_pr_data(folder), folder=lihat or "aktif")
    d["arah"] = P.ARAH_TULISAN
    return d


def gbr_pratinjau(folder, rel, maks=720):
    hasil, asli = P.gbr_render(_pr_data(folder), rel)
    return {"asli": _url_gambar(asli, int(maks)), "hasil": _url_gambar(hasil, int(maks)), "ukuran": list(asli.size)}


def gbr_ubah(folder, rel, i=None, ubah=None):
    ubah = ubah or {}
    v = P.gbr_ubah(_pr_data(folder), rel, i, terjemahan=ubah.get("terjemahan"), aktif=ubah.get("aktif"),
                   arah=ubah.get("arah"), lewati=ubah.get("lewati"), warna=ubah.get("warna"),
                   latar=ubah.get("latar"), skala=ubah.get("skala"), baris=ubah.get("baris"))
    blok = [dict(b, arah=P.arah_efektif(b, v.get("ukuran"))) for b in v["blok"]]
    return {"blok": blok, "lewati": bool(v.get("lewati"))}


def gbr_hapus(folder, rels, hapus=True):
    """Keluarkan gambar dari daftar terjemahan gambar (tidak dipindai, dibuat, atau dipasang saat Inject) atau
    kembalikan. -> {"berubah": n, "dihapus": [rel, ...]}"""
    pr = _pr_data(folder)
    n = P.gbr_hapus(pr, list(rels or []), bool(hapus))
    return {"berubah": n, "dihapus": P.gbr_status(pr).get("dihapus") or []}


def _gbr_blok_tampil(v):
    return {"blok": [dict(b, arah=P.arah_efektif(b, v.get("ukuran"))) for b in v["blok"]], "lewati": bool(v.get("lewati"))}


def gbr_gabung(folder, rel, i):
    """Gabung tulisan i dengan tulisan berikutnya."""
    return _gbr_blok_tampil(P.gbr_gabung(_pr_data(folder), rel, i))


def gbr_pisah(folder, rel, i):
    """Pisahkan lagi tulisan hasil gabungan."""
    return _gbr_blok_tampil(P.gbr_pisah(_pr_data(folder), rel, i))


def gbr_reset(folder, rel, i):
    """Kembalikan terjemahan satu tulisan ke hasil AI."""
    pr = _pr_data(folder)
    st = P.gbr_status(pr)
    b = st["hasil"][rel]["blok"][int(i)]
    return gbr_ubah(folder, rel, i, {"terjemahan": b.get("tl_ai", ""), "aktif": bool(b.get("tl_ai"))})


# ---------------------------------------------------------------- tab Aktivitas
def aktivitas_data():
    """Hasil yang bisa dipakai (APK, patch, ekspor, game kecil) + proses yang sudah selesai."""
    out = []

    def tambah(jenis, path):
        try:
            uk = os.path.getsize(path) if os.path.isfile(path) else _ukuran_folder(path)
            out.append({"jenis": jenis, "nama": os.path.basename(path), "path": path, "ukuran": P.fmt_ukuran(uk),
                        "berkas": os.path.isfile(path), "t": os.path.getmtime(path),
                        "waktu": time.strftime("%d-%m %H:%M", time.localtime(os.path.getmtime(path)))})
        except OSError:
            pass
    for d, jenis in ((P.DIR_APK_HASIL, "apk"), (os.path.join(_ROOT, "_ekspor"), "ekspor"), (P.DIR_ANDROID, "kompres")):
        if os.path.isdir(d):
            for f in os.listdir(d):
                if f.endswith((".tmp", ".oct_tmp", ".sementara")) or f.startswith("."):
                    continue
                p = os.path.join(d, f)
                j = jenis
                if jenis == "ekspor":
                    j = "patch" if "_patch_" in f else "ekspor"
                elif jenis == "apk" and not f.lower().endswith(".apk"):
                    continue
                tambah(j, p)
    out.sort(key=lambda x: -x["t"])
    f = _file_riwayat()
    try:
        riw = P.baca_json(f) if os.path.exists(f) else []
    except Exception:
        riw = []
    for r in riw:
        r["kapan"] = time.strftime("%d-%m %H:%M", time.localtime(r.get("waktu", 0)))
    return {"hasil": out[:60], "riwayat": riw}


def aktivitas_hapus_riwayat():
    try:
        os.remove(_file_riwayat())
    except OSError:
        pass
    return True


# ---------------------------------------------------------------- panggilan berat di latar
# Panggilan dari halaman bersifat sinkron: selama Python bekerja, tampilan tidak bisa disentuh. Panggilan yang bisa
# lama untuk game besar (puluhan ribu kalimat) dijalankan di thread; halaman menanyakan hasilnya sedikit-sedikit.
_LATAR, _LATAR_N = {}, [0]
def core_pratinjau(path, kandidat=False):
    """Pratinjau modul core/ (teks polos): engine, sumber, jumlah segmen, dan string yang dilewati + alasannya."""
    from core.preview import preview_project
    return preview_project(_dalam_root(path), include_candidates=bool(kandidat))


# ---------- lima alat berkas (Semua alat > Alat berkas) ----------
def alat_jelajah(path=""):
    """Isi folder untuk pemilih berkas/folder alat: subfolder dan berkas beserta ukurannya."""
    awal = "/storage/emulated/0"
    path = os.path.realpath(path) if path and os.path.exists(path) else _ROOT
    if os.path.isfile(path):
        path = os.path.dirname(path)
    try:
        isi = sorted(os.listdir(path), key=str.lower)
    except OSError as e:
        raise ValueError(f"Folder tidak bisa dibuka: {e}")
    folder, berkas = [], []
    for x in isi[:1500]:
        if x.startswith("."):
            continue
        p = os.path.join(path, x)
        if os.path.isdir(p):
            folder.append({"nama": x, "path": p})
        else:
            try:
                berkas.append({"nama": x, "path": p, "ukuran": P.fmt_ukuran(os.path.getsize(p))})
            except OSError:
                pass
    induk = os.path.dirname(path)
    if not path.startswith(awal) or path == awal:
        induk = awal if path != awal and os.path.isdir(awal) else ""
    return {"path": path, "induk": induk, "root": _ROOT, "folder": folder, "berkas": berkas}


def _hasil_alat(nama, baris, **lain):
    return dict(lain, teks="\n".join(baris), laporan=P.simpan_laporan_alat(nama, baris))


def alat_periksa(path):
    path = os.path.realpath(path)
    if os.path.isdir(path):
        r, detail = P.periksa_folder(path)
        return _hasil_alat("periksa_folder", P.laporan_periksa_folder(r, detail), ujiable=[])
    if not os.path.isfile(path):
        raise ValueError("Berkas atau folder tidak ditemukan")
    h = P.periksa_berkas(path)
    return _hasil_alat("periksa_berkas", P.laporan_periksa_berkas(h), ujiable=[path] if h["format"] in P.FORMAT_UJI else [])


def alat_uji_format(path, mode="satu", n=5, nama="", batas_kb=4096, seed=""):
    path = os.path.realpath(path)
    daftar = []
    if os.path.isdir(path):                       # folder: uji setiap arsip yang formatnya didukung
        for r_, ds, fs in os.walk(path):
            ds[:] = [d for d in ds if not d.startswith(".")]
            for f in fs:
                p = os.path.join(r_, f)
                try:
                    if P.kenali_format(p)[0] in P.FORMAT_UJI:
                        daftar.append(p)
                except OSError:
                    pass
        if not daftar:
            raise ValueError("Tidak ada arsip XP3, PCK, PAK, UnityFS, atau Wolf di folder ini")
    else:
        daftar = [path]
    baris, total = [], {"cocok": 0, "beda": 0, "gagal": 0}
    for p in daftar[:200]:
        try:
            r, isi = P.uji_format(p, mode, n, nama or None, batas_kb, seed)
            total["cocok"] += r["cocok"]
            total["beda"] += r["beda"]
            baris += P.laporan_uji_format(p, r, isi) + [""]
        except Exception as e:
            total["gagal"] += 1
            baris += [f"Uji format: {p}", f"Tidak bisa diuji: {e}", ""]
    kepala = [f"{len(daftar)} arsip · {total['cocok']} berkas cocok · {total['beda']} beda · {total['gagal']} arsip tidak bisa diuji", ""]
    return _hasil_alat("uji_format", kepala + baris, **total)


def alat_pindai(folder, batas=40):
    pr = _pr(folder)
    h = P.pindai_terjemahan(pr, int(batas or 0))
    if int(batas or 0) != int(P.SET.get("pindai_batas_baris", 0) or 0):   # Cek mutu ikut memakai batas ini
        P.SET["pindai_batas_baris"] = int(batas or 0)
        P.simpan_pengaturan()
    P.simpan_json(os.path.join(pr.kerja, "pindai_terjemahan.json"),
                  {k: [x[0] for x in v] for k, v in h["kategori"].items()})
    return _hasil_alat("pindai_terjemahan", P.laporan_pindai_terjemahan(pr, h),
                       jumlah={k: len(v) for k, v in h["kategori"].items()})


def alat_bandingkan(asli, ubah, abaikan="", salin_ke=""):
    asli, ubah = os.path.realpath(asli), os.path.realpath(ubah)
    if not (os.path.isdir(asli) and os.path.isdir(ubah)):
        raise ValueError("Pilih dua folder untuk dibandingkan")
    if salin_ke:
        salin_ke = os.path.realpath(salin_ke)
    h = P.bandingkan_folder(asli, ubah, abaikan, salin_ke or None)
    return _hasil_alat("bandingkan_folder", P.laporan_bandingkan(asli, ubah, h, salin_ke or None),
                       jumlah={k: len(h[k]) for k in ("berubah", "baru", "hilang")}, disalin=h["disalin"])


def alat_hex(path, offset=0, panjang=512):
    return P.hex_lihat(os.path.realpath(path), offset, panjang)


def alat_hex_cari(path, kueri, mode="utf8", mulai=0, mundur=False):
    return P.hex_cari(os.path.realpath(path), kueri, mode, mulai, bool(mundur))


def alat_laporan_salin(path):
    """Isi laporan alat untuk disalin ke papan klip."""
    path = os.path.realpath(path)
    if not path.startswith(os.path.realpath(P.dir_alat())):
        raise ValueError("Laporan tidak dikenal")
    return P._baca(path, encoding="utf-8")


_BOLEH_LATAR = ("status", "rapikan_folder_game", "banyak", "mutu_terakhir", "rilis_terbaru", "peringkat_pengecek", "asisten_daftar", "asisten_baca", "asisten_hapus", "asisten_resep_batal", "core_pratinjau", "porting_daftar", "porting_periksa", "kunci_cari", "kunci_daftar", "plugin_daftar", "daftar_kalimat", "qa_gaya_ai", "qa_terapkan", "qa_audit", "qa_perbaiki", "proyek_kelola", "bersihkan_cepat", "ekspor_tabel", "impor_tabel", "ekspor_tmx", "ed_cek_baris", "mutu_data", "mutu_simpan", "mutu_benar", "cek_inject", "istilah_data", "ruang_data", "status", "kirim_log", "uji_main_siap", "uji_selesai", "ganti_huruf",
                "ekspor_pekerjaan", "pasang_pekerjaan", "impor", "kamus_global_data",
                "pj_daftar", "pj_buka", "pj_ekspor", "pj_ekspor_folder", "pj_ganti", "pj_batal",
                "gbr_folder", "gbr_kecil", "gbr_daftar", "gbr_pratinjau", "gbr_ubah", "gbr_reset", "aktivitas_data",
                "ed_statistik", "tokoh_data", "tokoh_isi_ai", "ringkasan_game", "ed_cari", "ed_ganti", "ed_saran", "ed_bantu_mesin", "ed_bantu_ai", "ed_tanda", "deepl_periksa",
                "alat_periksa", "alat_uji_format", "alat_pindai", "alat_bandingkan", "alat_hex_cari", "kompres_kira", "daftar", "sampul", "sampul_banyak")


_BOLEH_BANYAK = {"pengaturan_ai", "penyedia_lain_daftar", "mesin_info", "opsi_lanjut", "lanjut_kuota_info", "ringkas_proses", "antre_daftar",
                 "terhenti", "aktivitas_data", "info"}


def banyak(daftar):
    """Beberapa panggilan baca sekaligus untuk satu layar: {nama: hasil}; yang gagal -> {"_galat": pesan}."""
    out = {}
    for nama, args in daftar:
        if nama not in _BOLEH_BANYAK:
            raise ValueError(f"Tidak bisa digabung: {nama}")
        try:
            out[nama] = _BOLEH[nama](*(args or []))
        except Exception as e:
            out[nama] = {"_galat": f"{e}"}
    return out


_LATAR_UBAH = set()


def latar_mulai(nama, args=None):
    if nama not in _BOLEH_LATAR:
        raise ValueError(f"Tidak bisa dijalankan di latar: {nama}")
    _LATAR_N[0] += 1
    t = str(_LATAR_N[0])
    tugas = _LATAR[t] = {"selesai": False, "hasil": None, "galat": None, "mulai": time.time()}

    def jalan():
        t0 = time.time()
        try:
            tugas["hasil"] = _BOLEH[nama](*(args or []))
        except Exception as e:
            tugas["galat"] = f"{e}"
        _catat_waktu("latar:" + nama, time.time() - t0)
        if t in _LATAR_UBAH:
            _LATAR_UBAH.discard(t)
            daftar_basi()                     # hasil impor/pasang/hapus baru terlihat di daftar game
        tugas["selesai"] = True
    if nama not in _TANPA_UBAH:
        _LATAR_UBAH.add(t)
    threading.Thread(target=jalan, daemon=True, name="latar-" + nama).start()
    for k in [k for k, v in _LATAR.items() if v["selesai"] and time.time() - v["mulai"] > 600]:
        _LATAR.pop(k, None)                           # hasil lama yang tidak pernah diambil
    return t


def latar_ambil(t):
    tugas = _LATAR.get(str(t))
    if tugas is None:
        return {"selesai": True, "galat": "Hasil tidak ditemukan. Coba lagi."}
    if not tugas["selesai"]:
        return {"selesai": False, "detik": int(time.time() - tugas["mulai"])}
    _LATAR.pop(str(t), None)
    return {"selesai": True, "hasil": tugas["hasil"], "galat": tugas["galat"]}


# ---------------------------------------------------------------- edit dari PC lewat Wi-Fi
# Server kecil di HP: browser PC di jaringan Wi-Fi yang sama membuka editor yang sama.
# Hanya fungsi editor yang boleh dipanggil, dan setiap permintaan wajib membawa token acak.
_PC = {"srv": None, "token": "", "url": "", "port": 0}
_PC_BOLEH = {"ed_info", "ed_statistik", "ed_cakupan", "ed_cari", "ed_ganti", "ed_tanda", "ed_saran", "ed_bantu_mesin",
             "ed_bantu_ai", "ed_pola_simpan", "ed_cek_baris", "daftar_teks", "baca", "tulis", "latar_ambil"}
_PC_SHIM = ("<script>(function(){var K=%s;window.OCT={panggil:function(n,a){var x=new XMLHttpRequest();"
            "x.open('POST','/api?k='+K,false);x.setRequestHeader('Content-Type','application/json');"
            "x.send(JSON.stringify({n:n,a:JSON.parse(a||'[]')}));if(x.status!==200) return JSON.stringify({ok:false,galat:'HP tidak menjawab ('+x.status+'). Aplikasi masih terbuka?'});"
            "return x.responseText}}})();</script>")


def _ip_lokal():
    import socket
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))          # UDP: tidak ada paket terkirim, hanya memilih antarmuka
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


def _editor_html():
    f = os.path.join(_DIR_PY, "editor.html")
    if os.path.isfile(f):
        with open(f, encoding="utf-8") as h:
            return h.read()
    import pkgutil
    return pkgutil.get_data("app_api", "editor.html").decode("utf-8")


def _pc_panggil(nama, args):
    if nama == "latar_mulai":
        if not args or args[0] not in _PC_BOLEH:
            return json.dumps({"ok": False, "galat": "Tidak diizinkan dari PC"})
    elif nama not in _PC_BOLEH:
        return json.dumps({"ok": False, "galat": "Tidak diizinkan dari PC: " + str(nama)})
    return panggil(nama, json.dumps(args or [], ensure_ascii=False))


def _halaman_pc(token):
    from html import escape
    from urllib.parse import quote
    baris = []
    for g in daftar()["games"]:
        if not g.get("diekstrak"):
            continue
        teks = P.Proyek(g["folder"]).dir_teks
        u = (f"/editor.html?k={token}&teks={quote(teks)}&nama={quote(g['nama'])}&folder={quote(g['folder'])}")
        persen = "" if g.get("persen") is None else f" · {g['persen']}%"
        baris.append(f'<a href="{escape(u)}"><b>{escape(g["nama"])}</b><span>{escape(g["mesin"])}{persen}</span></a>')
    isi = "".join(baris) or "<p>Belum ada game yang diekstrak. Ekstrak teks dulu di aplikasi.</p>"
    return ("<!DOCTYPE html><html lang=id><meta charset=utf-8><meta name=viewport content='width=device-width'>"
            "<title>NgertiGame · Editor PC</title><style>body{font:16px system-ui,sans-serif;max-width:720px;"
            "margin:30px auto;padding:0 16px;background:#14161c;color:#e8e8ee}a{display:flex;justify-content:space-between;"
            "gap:12px;padding:14px 16px;margin:8px 0;border-radius:12px;background:#22252f;color:inherit;text-decoration:none}"
            "a:hover{background:#2c3040}span{opacity:.7}</style><h2>📝 Pilih game</h2>"
            "<p style=opacity:.7>Perubahan langsung tersimpan di HP. Biarkan aplikasi tetap terbuka selama mengedit.</p>"
            + isi + "</html>")


def pc_mulai(port=8790):
    """Nyalakan server editor untuk PC. Hasil: alamat yang diketik di browser PC."""
    if _PC["srv"]:
        return pc_status()
    import secrets
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    from urllib.parse import urlparse, parse_qs
    token = secrets.token_urlsafe(6)

    class Penangan(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _kirim(self, kode, isi, jenis="text/html; charset=utf-8"):
            b = isi.encode("utf-8") if isinstance(isi, str) else isi
            self.send_response(kode)
            self.send_header("Content-Type", jenis)
            self.send_header("Content-Length", str(len(b)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(b)

        def _boleh(self):
            u = urlparse(self.path)
            k = (parse_qs(u.query).get("k") or [""])[0]
            if not secrets.compare_digest(k, token):
                self._kirim(403, "<h3>Alamat tidak lengkap. Ketik alamat persis seperti yang tampil di aplikasi.</h3>")
                return None
            return u

        def do_GET(self):
            u = self._boleh()
            if u is None:
                return
            if u.path in ("/", "/index.html"):
                self._kirim(200, _halaman_pc(token))
            elif u.path == "/editor.html":
                h = _editor_html()
                shim = _PC_SHIM % json.dumps(token)
                h = h.replace("<head>", "<head>" + shim, 1) if "<head>" in h else shim + h
                self._kirim(200, h)
            else:
                self._kirim(404, "tidak ada")

        def do_POST(self):
            u = self._boleh()
            if u is None:
                return
            if u.path != "/api":
                self._kirim(404, "tidak ada")
                return
            try:
                n = int(self.headers.get("Content-Length") or 0)
                if n > 20 * 1024 * 1024:
                    raise ValueError("terlalu besar")
                d = json.loads(self.rfile.read(n).decode("utf-8"))
                hasil = _pc_panggil(d.get("n"), d.get("a"))
            except Exception as e:
                hasil = json.dumps({"ok": False, "galat": f"{e}"})
            self._kirim(200, hasil, "application/json; charset=utf-8")

    srv = None
    for p in range(int(port), int(port) + 10):
        try:
            srv = ThreadingHTTPServer(("0.0.0.0", p), Penangan)
            break
        except OSError:
            continue
    if srv is None:
        raise RuntimeError("Tidak ada port yang bisa dipakai.")
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True, name="editor-pc").start()
    p = srv.server_address[1]
    _PC.update(srv=srv, token=token, port=p, url=f"http://{_ip_lokal()}:{p}/?k={token}")
    return pc_status()


def pc_status():
    if not _PC["srv"]:
        return {"aktif": False}
    ip = _ip_lokal()
    _PC["url"] = f"http://{ip}:{_PC['port']}/?k={_PC['token']}"
    return {"aktif": True, "url": _PC["url"], "wifi": not ip.startswith("127.")}


def pc_berhenti():
    srv = _PC["srv"]
    if srv:
        _PC["srv"] = None
        threading.Thread(target=lambda: (srv.shutdown(), srv.server_close()), daemon=True).start()
    return {"aktif": False}


def _pemutar_untuk(engine):
    try:
        return [{"id": v["id"], "nama": v["nama"], "paket": v.get("paket", ""), "url": v.get("url", ""), "fungsi": v.get("fungsi", "")}
                for v in P.plugin_untuk(engine, "pemutar_luar") if v.get("paket") and v.get("status") != "segera"]
    except Exception:
        return []


def plugin_daftar(segarkan=False):
    """Untuk Pengaturan > Plugin engine. Ukuran terpasang ikut dikirim."""
    out = []
    for v in P.daftar_plugin(segarkan).values():
        x = {k: v.get(k) for k in ("id", "nama", "jenis", "engine", "status", "fungsi", "alasan", "ukuran_mb", "versi",
                                   "lisensi", "sumber", "paket", "url", "terpasang")}
        x["engine"] = [P.NAMA_MESIN.get(e, e) for e in (v.get("engine") or [])]
        x["bisa_unduh"] = bool(v.get("url"))
        p = P.plugin_terpasang(v["id"])
        x["ukuran"] = P.fmt_ukuran(os.path.getsize(p)) if p else ""
        if v.get("jenis") == "templat_versi":
            tv = {"renpy": P.daftar_templat_renpy}.get(v["id"], P.daftar_templat_godot)()
            x["versi_terpasang"] = [a for a, _b in tv]
            x["terpasang"] = bool(tv)
            x["ukuran"] = P.fmt_ukuran(sum(b for _a, b in tv)) if tv else ""
        out.append(x)
    return out


def porting_daftar():
    """Folder game untuk menu Porting: game yang dikenali + folder lain yang ternyata game LÖVE/GameMaker."""
    d = daftar()
    out = [{"nama": g["nama"], "path": g["folder"], "mesin": g["mesin"]} for g in d["games"] if not g["apk"]]
    for x in d["lain"]:
        m = "LÖVE (Love2D)" if P.love_sumber(x["path"]) else ""
        out.append({"nama": x["nama"], "path": x["path"], "mesin": m})
    return out


def porting_periksa(folder):
    """Pemeriksa kelayakan porting (hanya membaca)."""
    if not folder or not os.path.isdir(folder):
        raise ValueError("Folder game tidak ditemukan.")
    lap = P.periksa_porting(folder)
    lap["jalur_nama"] = P.JALUR_PORTING.get(lap["jalur"], "")
    lap["ukuran_teks"] = P.fmt_ukuran(lap["ukuran"]) if lap["ukuran"] else ""
    return lap


def kunci_daftar():
    """Folder game untuk Pencari Kunci: SEMUA game yang dikenali, termasuk hasil ekstrak APK (daftar Porting
    sengaja membuangnya), folder lain yang belum dikenali, lalu APK yang belum diekstrak (hanya keterangan)."""
    d = daftar()
    out = [{"nama": g["nama"], "path": g["folder"], "mesin": g["mesin"] + (" · dari APK" if g["apk"] else "")} for g in d["games"]]
    out += [{"nama": x["nama"], "path": x["path"], "mesin": ""} for x in d["lain"]]
    out += [{"nama": a["nama"], "path": "", "mesin": "APK belum diekstrak", "mentah": True} for a in d["apks"]]
    return out


def kunci_cari(folder, mendalam=False):
    """Pencari Kunci (hanya membaca): kunci enkripsi game, diuji pada datanya."""
    lap = P.cari_kunci(folder, bool(mendalam), lambda t: print(t, flush=True))
    lap["teks"] = P.laporan_kunci_teks(lap)
    return lap


def plugin_hapus(pid):
    return P.fmt_ukuran(P.hapus_plugin(pid))


_BOLEH = {"banyak": banyak, "mutu_terakhir": mutu_terakhir, "asisten_daftar": asisten_daftar, "asisten_baca": asisten_baca, "asisten_hapus": asisten_hapus,
          "asisten_resep_batal": asisten_resep_batal, "core_pratinjau": core_pratinjau, "porting_daftar": porting_daftar, "porting_periksa": porting_periksa, "kunci_cari": kunci_cari, "kunci_daftar": kunci_daftar, "plugin_daftar": plugin_daftar, "plugin_hapus": plugin_hapus, "qa_gaya_ai": qa_gaya_ai, "qa_terapkan": qa_terapkan, "qa_audit": qa_audit, "qa_perbaiki": qa_perbaiki, "opsi_lanjut": opsi_lanjut, "atur_opsi_lanjut": atur_opsi_lanjut, "proyek_kelola": proyek_kelola,
          "proyek_hapus": proyek_hapus, "bersihkan_cepat": bersihkan_cepat, "ekspor_tabel": ekspor_tabel, "impor_tabel": impor_tabel, "ekspor_tmx": ekspor_tmx, "ed_cek_baris": ed_cek_baris, "ekstrak_opsi": ekstrak_opsi, "ekstrak_opsi_simpan": ekstrak_opsi_simpan, "ai_pilah_lupakan": ai_pilah_lupakan, "ed_info": ed_info, "ed_statistik": ed_statistik, "ed_cakupan": ed_cakupan, "ringkasan_game": ringkasan_game, "tokoh_data": tokoh_data, "tokoh_simpan": tokoh_simpan, "pc_mulai": pc_mulai, "pc_status": pc_status, "pc_berhenti": pc_berhenti, "ed_cari": ed_cari, "ed_ganti": ed_ganti, "ed_tanda": ed_tanda,
          "ed_saran": ed_saran, "ed_bantu_mesin": ed_bantu_mesin, "ed_bantu_ai": ed_bantu_ai, "ed_pola_simpan": ed_pola_simpan,
          "mesin_info": mesin_info, "atur_mesin": atur_mesin, "deepl_periksa": deepl_periksa, "penyedia_lain_daftar": penyedia_lain_daftar,
          "penyedia_lain_tambah": penyedia_lain_tambah, "penyedia_lain_hapus": penyedia_lain_hapus, "atur_bahasa_tujuan": atur_bahasa_tujuan, "atur_bahasa_sumber": atur_bahasa_sumber, "atur_slot_unity": atur_slot_unity, "gbr_folder": gbr_folder, "gbr_kecil": gbr_kecil, "gbr_pilih": gbr_pilih,
          "gbr_daftar": gbr_daftar, "gbr_pratinjau": gbr_pratinjau, "gbr_ubah": gbr_ubah, "gbr_reset": gbr_reset, "gbr_hapus": gbr_hapus,
          "aktivitas_data": aktivitas_data, "aktivitas_hapus_riwayat": aktivitas_hapus_riwayat, "pj_daftar": pj_daftar, "pj_buka": pj_buka, "pj_ekspor": pj_ekspor,
          "pj_ekspor_folder": pj_ekspor_folder, "pj_ganti": pj_ganti, "pj_batal": pj_batal, "antre_tambah": antre_tambah, "antre_daftar": antre_daftar, "antre_hapus": antre_hapus,
          "peringkat_pengecek": peringkat_pengecek, "atur_pengecek": atur_pengecek, "lanjut_kuota_info": lanjut_kuota_info, "lanjut_kuota_mulai": lanjut_kuota_mulai, "lanjut_kuota_batal": lanjut_kuota_batal,
          "atur_lanjut_otomatis": atur_lanjut_otomatis, "kirim_log": kirim_log, "uji_main_siap": uji_main_siap, "uji_selesai": uji_selesai, "ganti_huruf": ganti_huruf,
          "info": info, "daftar": daftar, "status": status, "daftar_teks": daftar_teks, "baca": baca, "tulis": tulis,
          "impor": impor, "atur_lebar": atur_lebar, "pengaturan_ai": pengaturan_ai, "tambah_key": tambah_key,
          "hapus_key": hapus_key, "atur_penyedia": atur_penyedia, "atur_or_gratis": atur_or_gratis,
          "jelajah": jelajah, "pakai_folder": pakai_folder, "lupakan_folder": lupakan_folder,
          "pakai_folder_induk": pakai_folder_induk, "sampul": sampul, "sampul_banyak": sampul_banyak, "istilah_data": istilah_data,
          "istilah_simpan": istilah_simpan, "istilah_kunci": istilah_kunci, "istilah_ambil": istilah_ambil, "mutu_model": mutu_model, "mutu_data": mutu_data, "mutu_biarkan": mutu_biarkan, "mutu_ulang_tutup": mutu_ulang_tutup, "mutu_ulang_lama": mutu_ulang_lama, "poles_masalah": poles_masalah, "poles_kembalikan": poles_kembalikan, "ubah_entri": ubah_entri, "mutu_simpan": mutu_simpan, "mutu_benar": mutu_benar, "daftar_kalimat": daftar_kalimat, "cek_inject": cek_inject,
          "ekspor_pekerjaan": ekspor_pekerjaan, "pasang_pekerjaan": pasang_pekerjaan, "mulai": mulai, "ringkas_proses": ringkas_proses,
          "kamus_global_data": kamus_global_data, "rilis_terbaru": rilis_terbaru, "kamus_global_simpan": kamus_global_simpan, "kamus_global_aktif": kamus_global_aktif, "ruang_data": ruang_data, "latar_mulai": latar_mulai, "latar_ambil": latar_ambil, "ruang_hapus": ruang_hapus, "atur_hemat_daya": atur_hemat_daya, "atur_sapaan": atur_sapaan, "ambil": ambil, "jawab": jawab, "batal": batal}


_BOLEH.update(alat_jelajah=alat_jelajah, alat_periksa=alat_periksa, alat_uji_format=alat_uji_format, alat_pindai=alat_pindai,
              alat_bandingkan=alat_bandingkan, alat_hex=alat_hex, alat_hex_cari=alat_hex_cari, alat_laporan_salin=alat_laporan_salin)
_BOLEH.update(terhenti=terhenti, terhenti_akhir=terhenti_akhir, terhenti_lupakan=terhenti_lupakan)  # kartu Lanjutkan/Ulangi
_BOLEH.update(kompres_kira=kompres_kira, kompres_cukup=kompres_cukup, asisten_lewati_uji=asisten_lewati_uji)
_BOLEH.update(tokoh_isi_ai=tokoh_isi_ai)  # Profil tokoh: isi beberapa sekaligus dengan AI
_BOLEH.update(rapikan_folder_game=rapikan_folder_game)  # Pengaturan > Folder
_BOLEH.update(rapi_lama_tutup=rapi_lama_tutup)  # kartu "kalimat berisi penolakan AI" (terjemahan versi lama)


def panggil(nama, args_json="[]"):
    try:
        fn = _BOLEH.get(nama)
        if fn is None:
            raise ValueError(f"Fungsi tidak dikenal: {nama}")
        args = json.loads(args_json or "[]")
        if not _hanya_baca(nama) or (nama == "latar_mulai" and args and not _hanya_baca(args[0])):
            daftar_basi()
        t0 = time.time()
        hasil = fn(*args)
        if nama not in ("latar_ambil", "ringkas_proses", "ambil"):
            _catat_waktu(nama, time.time() - t0)
        return json.dumps({"ok": True, "hasil": hasil}, ensure_ascii=False)
    except Exception as e:
        return json.dumps({"ok": False, "galat": f"{e}"}, ensure_ascii=False)
