# Bagian dari penerjemah.py (kompres). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
# ==========================================================
# KOMPRES UNTUK ANDROID: gambar/audio/video dikecilkan; saat disalin ke _android/ file khusus PC
# (runtime NW.js, program Python Ren'Py untuk Windows/Linux/Mac, file sampah sistem) boleh tidak diikutkan
# Kualitas turun paling banyak 25% dari asli: audio/video bitrate >= 75% asli, pngquant kualitas >= 75.
# Tingkat: ringan (PNG tanpa ubah tampilan saja) | sedang (85%) | kuat (75%).
# Hasil ke _android/<game>/ (folder game asli tidak disentuh), atau menimpa di tempat (dengan konfirmasi).
# ==========================================================
import contextlib

TINGKAT_KOMPRES = {"ringan": None, "sedang": 0.85, "kuat": 0.75}
EKS_AUDIO_K = (".ogg", ".m4a", ".mp3", ".opus")
EKS_VIDEO_K = (".webm", ".mp4", ".ogv", ".m4v")
EKS_PNG_K = (".png",)
EKS_ENKRIP_MV = {".rpgmvp": ".png", ".png_": ".png", ".rpgmvo": ".ogg", ".ogg_": ".ogg", ".rpgmvm": ".m4a", ".m4a_": ".m4a"}
DIR_ANDROID = os.path.join(ROOT, "_android")


def alat_kompres():
    return {k: shutil.which(k) for k in ("ffmpeg", "ffprobe", "pngquant", "optipng", "zip")}


def _kunci_mv(pr):
    """Kunci enkripsi aset RPG Maker MV/MZ (System.json -> encryptionKey) atau None."""
    try:
        sysf = ci(ci(pr.root, "data"), "System.json")
        k = baca_json(sysf).get("encryptionKey") if sysf else None
        return bytes.fromhex(k) if k else None
    except Exception:
        return None


def mv_buka_aset(data, kunci):
    isi = bytearray(data[16:])
    for i in range(min(16, len(isi))):
        isi[i] ^= kunci[i]
    return bytes(isi)


def mv_kunci_aset(data, kepala, kunci):
    isi = bytearray(data)
    for i in range(min(16, len(isi))):
        isi[i] ^= kunci[i]
    return kepala + bytes(isi)


def _bitrate_ffmpeg(path, alat):
    """Seperti _bitrate, tapi dibaca dari keluaran 'ffmpeg -i' (aplikasi Android tidak membawa ffprobe)."""
    if not alat.get("ffmpeg"):
        return None, None
    r = subprocess.run([alat["ffmpeg"], "-hide_banner", "-i", path], capture_output=True, text=True, errors="replace")
    teks = r.stderr or ""
    total = None
    m = re.search(r"Duration:\s*(\d+):(\d+):([\d.]+).*?bitrate:\s*(\d+)\s*kb/s", teks)
    if m:
        total = int(m.group(4)) * 1000
    else:
        m = re.search(r"Duration:\s*(\d+):(\d+):([\d.]+)", teks)
        if m:
            dur = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))
            if dur > 0:
                total = int(os.path.getsize(path) * 8 / dur)
    st = {}
    for jenis, br in re.findall(r"Stream #\S+.*?:\s*(Audio|Video):[^\n]*?(\d+)\s*kb/s", teks):
        st.setdefault(jenis.lower(), int(br) * 1000)
    return total, st


def _media_utuh(path, alat):
    """True bila file media hasil bisa dibuka & didekode (dua detik pertama)."""
    if alat.get("ffprobe"):
        return subprocess.run([alat["ffprobe"], "-v", "error", path], capture_output=True, text=True).returncode == 0
    r = subprocess.run([alat["ffmpeg"], "-v", "error", "-i", path, "-t", "2", "-f", "null", "-"], capture_output=True, text=True)
    return r.returncode == 0


def _bitrate(path, alat):
    """bit/detik audio atau video (perkiraan dari ffprobe, atau dari ffmpeg bila ffprobe tidak ada) atau None."""
    if not alat.get("ffprobe"):
        return _bitrate_ffmpeg(path, alat)
    r = subprocess.run([alat["ffprobe"], "-v", "error", "-show_entries", "format=bit_rate,duration:stream=codec_type,bit_rate",
                        "-of", "json", path], capture_output=True, text=True)
    try:
        j = json.loads(r.stdout)
    except Exception:
        return None, None
    fm = j.get("format", {})
    total = int(float(fm.get("bit_rate") or 0)) or None
    dur = float(fm.get("duration") or 0)
    if not total and dur:
        total = int(os.path.getsize(path) * 8 / dur)
    st = {s.get("codec_type"): int(s["bit_rate"]) for s in j.get("streams", []) if str(s.get("bit_rate", "")).isdigit()}
    return total, st


# Gambar yang dipotong per petak/sel oleh engine (tileset, sprite karakter, window skin, animasi): kuantisasi warna
# lossy (pngquant) mengubah piksel tepi & alfa sehingga muncul garis hitam/celah antar-petak. Folder ini hanya
# dioptimalkan lossless (optipng) - piksel tetap identik, dimensi tidak pernah diubah.
POLA_GAMBAR_PETAK = re.compile(r"(?i)(^|/)(tilesets?|characters?|system|animations?|sv_actors|sv_enemies|parallaxes|"
                               r"autotiles|windowskins?|iconset|battlebacks?\d?)(/|$)")


# Anti-panas: berkas kecil/sudah hemat dilewati, kuantisasi PNG di dalam proses (tanpa fork pngquant),
# ffmpeg dibatasi 2 thread, video MP4 memakai enkoder perangkat keras HP (MediaCodec) bila ada.
KOMPRES_MIN_GAMBAR = 20 * 1024           # PNG lebih kecil dari ini tidak sepadan dikompres
KOMPRES_MIN_AUDIO_BPS = 96000            # audio <= 96 kbps sudah hemat
KOMPRES_MIN_AUDIO_DETIK = 2.0            # efek suara pendek dilewati
FFMPEG_THREADS = ["-threads", "2"]
KOMPRES_MIN_UNTUNG = 0.02                # hasil yang hemat kurang dari 2% tidak dipakai (tidak sepadan ditulis & disalin)
JEDA_HEMAT = 1.0                         # mode hemat daya kompres: istirahat = 1 x lama kerja tiap file (CPU jalan separuh waktu)
JEDA_MAKS = 20.0                         # istirahat terpanjang setelah satu file (detik)
PANAS_CEK = 15                           # detik antar cek panas saat kompres
# Mode cepat (bawaan): audio & video memakan sebagian besar waktu tetapi hematnya kecil, jadi hanya yang boros dikerjakan.
CEPAT_AUDIO_BPS = 200000                 # audio di bawah 200 kbps dibiarkan
CEPAT_VIDEO_BIT = 5.0                    # bit per piksel per detik; 720p di bawah ±4,6 Mbps dibiarkan (kecuali lewat chip video HP)
# Perkiraan awal per jenis: (bagian ukuran yang hemat, detik per MB). Diganti angka dari HP ini sendiri setelah kompres pertama.
LAJU_KOMPRES = {"webp": (0.75, 0.2), "png": (0.2, 0.45), "petak": (0.25, 0.2), "audio": (0.15, 0.65), "hw": (0.15, 0.3), "video": (0.15, 1.5)}
KOMPRES_KINI = {"henti": None, "cukup": False}   # kompres yang sedang berjalan; lihat cukupkan_kompres
PANAS_MAKS = 600                         # jeda terpanjang sekali panas; setelah itu kompres lanjut pelan


def _ffmpeg_threads():
    return ["-threads", "1"] if SET.get("kompres_hemat") else FFMPEG_THREADS


def kompres_cepat():
    return SET.get("kompres_mode", "cepat") != "lengkap"


def _simpan_png_kw(cepat):
    """Mode cepat: zlib tingkat 7. Kerjanya sekitar separuh tingkat 9, hasilnya rata-rata 1% lebih besar."""
    return {"compress_level": 7} if cepat else {"optimize": True}


def cukupkan_kompres():
    """Selesaikan kompres yang sedang berjalan dengan hasil yang sudah jadi. -> False bila tidak ada kompres yang berjalan."""
    h = KOMPRES_KINI["henti"]
    if h is None:
        return False
    KOMPRES_KINI["cukup"] = True
    h.set()
    return True


def _jalankan_kodek(cmd):
    """subprocess.run untuk ffmpeg yang lama; dihentikan segera bila kompres dihentikan atau dicukupkan."""
    henti = KOMPRES_KINI["henti"]
    if henti is None:
        return subprocess.run(cmd, capture_output=True, text=True)
    with subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, errors="replace") as p:
        while True:
            try:
                keluar, galat = p.communicate(timeout=0.5)
                return subprocess.CompletedProcess(cmd, p.returncode, keluar, galat)
            except subprocess.TimeoutExpired:
                if henti.is_set():
                    p.kill()
                    p.communicate()
                    return None


def _daya_kini():
    if DAYA is None:
        return {}
    try:
        return DAYA() or {}
    except Exception:
        return {}


def terlalu_panas(d):
    """Alasan berhenti sebentar, atau "": status termal Android 10+ 'severe' ke atas, atau baterai >= 45 C."""
    t, s = d.get("termal"), d.get("suhu")
    if t is not None and t >= 3:
        return "HP sangat panas (status panas Android)"
    if s is not None and s >= 45:
        return f"suhu baterai {s:.0f} C"
    return ""


def laju_istirahat(d):
    """Istirahat setelah tiap file sebagai kelipatan lama kerjanya, naik bertahap sejak HP mulai hangat, supaya HP tidak
    sampai perlu berhenti lama. -> (kelipatan, satu_proses)"""
    t, s = d.get("termal") or 0, d.get("suhu") or 0
    if t >= 3 or s >= 43:
        return 1.0, True
    if t >= 2 or s >= 41:
        return 0.5, True
    if t >= 1 or s >= 39:
        return 0.2, False
    return 0.0, False


def sudah_dingin(d):
    t, s = d.get("termal"), d.get("suhu")
    return (t is None or t <= 1) and (s is None or s < 41)
_VIDEO_HW = {}


def video_hw():
    """Kelas KompresVideo (Kotlin, MediaCodec) bila berjalan di aplikasi Android & HP punya enkoder H.264, atau None."""
    if "k" not in _VIDEO_HW:
        k = None
        if SET.get("video_hardware", True) and not os.environ.get("PENERJEMAH_TES"):
            try:
                from java import jclass
                c = jclass("com.oneclick.translate.KompresVideo")
                k = c if c.tersedia() else None
            except Exception:
                k = None
        _VIDEO_HW["k"] = k
    return _VIDEO_HW["k"]


def _galat_gambar(a, b):
    """Rata-rata selisih piksel (0-255) dua gambar RGBA berukuran sama."""
    from PIL import ImageChops, ImageStat
    d = ImageChops.difference(a.convert("RGBA"), b.convert("RGBA"))
    return sum(ImageStat.Stat(d).mean) / 4.0


def kuantisasi_png(src, keluar, faktor, catat=None, cepat=False):
    """Kuantisasi 256 warna di dalam proses (Pillow; libimagequant bila ada, sama dengan pngquant).
    Ditolak bila selisih rata-rata piksel melebihi batas mutu tingkat ini. -> True bila keluar ditulis & lebih kecil.
    Gambar besar dicoba dulu pada seperempat pikselnya: yang jelas ditolak tidak dikerjakan utuh.
    catat (daftar) diisi selisih yang terukur, untuk menilai perlu tidaknya mencoba pngquant."""
    try:
        from PIL import Image, features
    except ImportError:
        return False
    try:
        with Image.open(src) as im:
            im.load()
            if im.mode == "P":
                return False                     # sudah berpalet
            asli = im.convert("RGBA") if im.mode not in ("RGB", "RGBA") else im.copy()
        alpha = asli.mode == "RGBA" and asli.getchannel("A").getextrema()[0] < 255
        if not alpha:
            asli = asli.convert("RGB")
        liq = features.check_feature("libimagequant")
        metode = Image.Quantize.LIBIMAGEQUANT if liq else (Image.Quantize.FASTOCTREE if alpha else Image.Quantize.MEDIANCUT)
        batas = max(1.0, (1.0 - faktor) * 16)    # sedang 0.85 -> 2.4, kuat 0.75 -> 4.0
        if asli.width * asli.height > 200000:
            kecil = asli.resize((asli.width // 2, asli.height // 2), Image.Resampling.NEAREST)
            galat = _galat_gambar(kecil, kecil.quantize(colors=256, method=metode, dither=Image.Dither.FLOYDSTEINBERG))
            if galat > batas * 1.15:
                if catat is not None:
                    catat.append(galat)
                return False
        q = asli.quantize(colors=256, method=metode, dither=Image.Dither.FLOYDSTEINBERG)
        galat = _galat_gambar(asli, q)
        if catat is not None:
            catat.append(galat)
        if galat > batas:
            return False
        q.save(keluar, **_simpan_png_kw(cepat))
        return os.path.getsize(keluar) < os.path.getsize(src)
    except Exception:
        return False


def _warna_sedikit(src):
    """Gambar datar (seni piksel, menu): paling banyak 256 warna walau PNG-nya tidak berpalet."""
    try:
        from PIL import Image
        with Image.open(src) as im:
            return im.mode in ("RGB", "RGBA") and im.getcolors(256) is not None
    except Exception:
        return False


def _kepala_png(src):
    """-> (bit per kanal, jenis warna, bergerak) dari kepala PNG, atau None bila bukan PNG."""
    try:
        with open(src, "rb") as f:
            k = f.read(65536)
    except OSError:
        return None
    if k[:8] != b"\x89PNG\r\n\x1a\n" or len(k) < 33:
        return None
    a, isi = k.find(b"acTL"), k.find(b"IDAT")
    return k[24], k[25], a > 0 and (isi < 0 or a < isi)


def _palet_persis(im):
    """Gambar RGB/RGBA berisi paling banyak 256 warna -> versi berpalet yang pikselnya PERSIS sama, atau None."""
    from PIL import Image
    warna = im.getcolors(256)
    if not warna:
        return None
    mentah = im.tobytes()
    metode = [Image.Quantize.FASTOCTREE] if im.mode == "RGBA" else [Image.Quantize.MEDIANCUT, Image.Quantize.FASTOCTREE]
    for m in metode:
        q = im.quantize(colors=len(warna), method=m, kmeans=1 if m == Image.Quantize.FASTOCTREE else 0, dither=Image.Dither.NONE)
        if q.convert(im.mode).tobytes() == mentah:
            return q
    return None


def _warna_tembus(im):
    """RGBA yang alfanya hanya 0/255 dan piksel tembusnya sewarna (umum di tileset & karakter) -> (gambar RGB, warna tembus) yang
    terbaca kembali PERSIS sama, atau None."""
    from PIL import Image, ImageChops
    a = im.getchannel("A")
    h = a.histogram()
    if not h[0] or h[0] + h[255] != im.width * im.height:
        return None
    mentah = a.tobytes().find(b"\0")
    rgb = im.convert("RGB")
    warna = rgb.getpixel((mentah % im.width, mentah // im.width))
    r, g, b = ImageChops.difference(rgb, Image.new("RGB", im.size, warna)).split()
    beda = ImageChops.lighter(ImageChops.lighter(r, g), b).point([0] + [255] * 255)
    return (rgb, warna) if beda.tobytes() == a.tobytes() else None


def png_tanpa_rugi(src, keluar, cepat=False):
    """Tulis ulang PNG tanpa mengubah piksel: alfa yang seluruhnya padat dibuang, alfa 0/255 jadi satu warna tembus,
    <= 256 warna jadi berpalet, lalu dipadatkan sekali (zlib tingkat 9). Ukurannya setara optipng/pngkecil dengan sebagian kecil kerja CPU-nya: optipng mencoba empat cara penyaringan,
    termasuk mencoba semua saringan di tiap baris. -> True (ditulis & cukup lebih kecil) | False | None bila tidak bisa di sini
    (PNG 16-bit, Pillow tidak ada): pemanggil memakai optipng."""
    try:
        from PIL import Image
    except ImportError:
        return None
    kepala = _kepala_png(src)
    if not kepala or kepala[0] > 8:
        return None                              # 16 bit per kanal: Pillow memotongnya jadi 8 bit
    try:
        with Image.open(src) as im:
            im.load()
            if im.mode == "RGBA" and im.getextrema()[3][0] == 255:
                im = im.convert("RGB")
            if im.mode in ("RGB", "RGBA") and "transparency" not in im.info:
                im = _palet_persis(im) or im
            tembus = _warna_tembus(im) if im.mode == "RGBA" else None
            im = tembus[0] if tembus else im
            im.info.pop("icc_profile", None)     # sama seperti optipng -strip all
            im.save(keluar, "PNG", **_simpan_png_kw(cepat), **({"transparency": tembus[1]} if tembus else {}))
        return os.path.getsize(keluar) <= os.path.getsize(src) * (1 - KOMPRES_MIN_UNTUNG)
    except Exception:
        return None


KOMPRES_WEBP_MIN = 150 * 1024            # gambar lebih besar dari ini dicoba WebP lossy (engine web saja)


def _webp_android_uji(src, keluar, mutu):
    """Bitmap.compress(WEBP_LOSSY) Android lewat KompresGambar.kt, untuk Pillow tanpa libwebp (begitu di aplikasi). Mutunya juga
    diukur di sana, karena Pillow itu tidak bisa membuka hasilnya.
    -> rata-rata selisih piksel yang terlihat (0-255), atau None bila gagal / tidak tersedia."""
    if os.environ.get("PENERJEMAH_TES"):
        return None
    try:
        from java import jclass
        s = float(jclass("com.oneclick.translate.KompresGambar").webpSelisih(src, keluar, int(mutu)))
        return s if s >= 0 else None
    except Exception:
        return None


def webp_png(src, keluar, faktor):
    """PNG -> WebP lossy (alfa tetap), DISIMPAN DENGAN NAMA ASLI: Chromium/WebView (RPG Maker MV/MZ, TyranoScript)
    mengenali gambar dari isinya, bukan ekstensinya. Ditolak bila selisih piksel melewati batas mutu."""
    try:
        from PIL import Image, features
    except ImportError:
        return False
    mutu = max(70, min(90, int(faktor * 100)))
    batas = max(1.5, (1.0 - faktor) * 16) + 1.0
    try:
        with Image.open(src) as im:
            if not features.check("webp"):       # aplikasi Android: semuanya dikerjakan & dinilai oleh pengode bawaan HP
                galat = _webp_android_uji(src, keluar, mutu)
                return galat is not None and galat <= batas and os.path.getsize(keluar) < os.path.getsize(src)
            im.load()
            asli = im.convert("RGBA") if im.mode not in ("RGB", "RGBA") else im.copy()
        asli.save(keluar, "WEBP", quality=mutu, method=4, alpha_quality=100, exact=False)
        with Image.open(keluar) as hasil:
            hasil.load()
            if hasil.size != asli.size or _galat_gambar(asli, hasil) > batas:
                return False
        return os.path.getsize(keluar) < os.path.getsize(src)
    except Exception:
        return False

def _video_hw_kompres(src, keluar, target_kbps, alat):
    k = video_hw()
    if not k:
        return False
    tinggi = 0
    batas = int(SET.get("video_tinggi_maks", 0) or 0)
    if batas and alat.get("ffmpeg"):
        inf = info_video(src, alat["ffmpeg"])
        if inf and inf.get("h", 0) > batas:
            tinggi = batas
    try:
        galat = str(k.kompres(src, keluar, int(target_kbps * 1000), tinggi, 1800) or "")
    except Exception as ex:
        galat = str(ex)
    if galat or not os.path.exists(keluar) or os.path.getsize(keluar) == 0:
        if galat:
            print(f"\n  [Info] MediaCodec gagal ({galat[:80]}), dicoba dengan ffmpeg.")
        return False
    return True

def _info_ogg(k, e, n):
    """(bit/detik nominal, detik) dari awal & akhir berkas Ogg Vorbis/Opus."""
    i = k.find(b"\x01vorbis", 0, 4096)
    if i >= 0:
        laju, nominal = struct.unpack_from("<I", k, i + 12)[0], struct.unpack_from("<i", k, i + 20)[0]
        lewati = 0
    else:
        i = k.find(b"OpusHead", 0, 4096)
        if i < 0:
            return None
        laju, nominal, lewati = 48000, 0, struct.unpack_from("<H", k, i + 10)[0]
    seri = k[14:18]
    j = e.rfind(b"OggS")
    while j >= 0 and not (e[j + 14:j + 18] == seri and e[j + 6:j + 14] != b"\xff" * 8 and len(e) >= j + 27):
        j = e.rfind(b"OggS", 0, j)
    if j < 0 or not laju:
        return None
    detik = (struct.unpack_from("<q", e, j + 6)[0] - lewati) / laju
    if detik <= 0:
        return None
    return (nominal if nominal > 0 else int(n * 8 / detik)), detik


_MP3_KBPS = {3: (0, 32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320), 2: (0, 8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160)}


def _info_mp3(k, n):
    """MP3 lapis III. Tanpa kepala Xing/Info dianggap bitrate tetap."""
    awal = 0
    if k[:3] == b"ID3" and len(k) > 10:
        awal = 10 + ((k[6] & 127) << 21 | (k[7] & 127) << 14 | (k[8] & 127) << 7 | (k[9] & 127))
    while awal + 4 < len(k) and not (k[awal] == 255 and k[awal + 1] & 0xE6 == 0xE2):
        awal += 1
        if awal > len(k) - 200:
            return None
    ver, h2 = k[awal + 1] >> 3 & 3, k[awal + 2]
    if ver == 1 or h2 >> 4 in (0, 15) or h2 >> 2 & 3 == 3:
        return None
    kbps = _MP3_KBPS[3 if ver == 3 else 2][h2 >> 4]
    laju = (44100, 48000, 32000)[h2 >> 2 & 3] >> (3 - ver if ver else 2)
    contoh, mono = 1152 if ver == 3 else 576, k[awal + 3] >> 6 == 3
    x = awal + 4 + ((17 if mono else 32) if ver == 3 else (9 if mono else 17))
    if k[x:x + 4] in (b"Xing", b"Info") and k[x + 7] & 1:
        detik = struct.unpack_from(">I", k, x + 8)[0] * contoh / laju
        return (int((n - awal) * 8 / detik), detik) if detik > 0 else None
    if k[awal + 36:awal + 40] == b"VBRI":
        return None
    return kbps * 1000, (n - awal) * 8 / (kbps * 1000)


def _info_mp4(b):
    """M4A: lama dari moov/mvhd, bitrate dari isi mdat."""
    def kotak(a, z):
        while a + 8 <= z:
            u, nm, kep = struct.unpack_from(">I", b, a)[0], bytes(b[a + 4:a + 8]), 8
            if u == 1:
                u, kep = struct.unpack_from(">Q", b, a + 8)[0], 16
            u = u or z - a
            if u < kep or a + u > z:
                return
            yield nm, a + kep, a + u
            a += u
    detik, isi, jejak = 0, 0, 0
    for nm, a, z in kotak(0, len(b)):
        if nm == b"mdat":
            isi += z - a
        elif nm == b"moov":
            for nm2, a2, _ in kotak(a, z):
                jejak += nm2 == b"trak"
                if nm2 == b"mvhd":
                    skala, lama = struct.unpack_from(">IQ", b, a2 + 20) if b[a2] else struct.unpack_from(">II", b, a2 + 12)
                    detik = lama / skala if skala else 0
    return (int(isi * 8 / detik), detik) if detik > 0 and isi and jejak == 1 else None


def info_audio(b, ekst):
    """(bit/detik, detik) dari isi berkas audio, dibaca langsung tanpa menjalankan ffmpeg. None bila tidak dikenali."""
    try:
        if ekst in (".ogg", ".opus"):
            return _info_ogg(b[:8192], b[-70000:], len(b)) if b[:4] == b"OggS" else None
        if ekst == ".mp3":
            return _info_mp3(b[:300000], len(b))
        if ekst == ".m4a":
            return _info_mp4(b)
    except Exception:
        pass
    return None


def _audio_dilewati(br, detik, cepat=False):
    """Alasan audio tidak perlu dikompres, atau ""."""
    if br <= KOMPRES_MIN_AUDIO_BPS:
        return "bitrate sudah rendah"
    if detik and detik < KOMPRES_MIN_AUDIO_DETIK:
        return "efek suara pendek"
    if cepat and br < CEPAT_AUDIO_BPS:
        return "mode cepat"
    return ""


def _video_boros(src, alat):
    """Video yang layak dikerjakan prosesor di mode cepat: bitratenya jauh di atas kebutuhan, atau lebih tinggi dari batas yang diminta."""
    v = info_video(src, alat["ffmpeg"]) if alat.get("ffmpeg") else None
    if not v or not v["durasi"]:
        return True
    batas = int(SET.get("video_tinggi_maks", 0) or 0)
    return bool(batas and v["h"] > batas) or os.path.getsize(src) * 8 / v["durasi"] / (v["w"] * v["h"]) > CEPAT_VIDEO_BIT


def kompres_satu(src, ekst, tingkat, alat, tmpdir, lossless=False, webp=False, cepat=False):
    """Kecilkan satu file media. -> (path_hasil atau None, keterangan). src = file biasa (bukan terenkripsi).
    lossless=True (gambar petak/tileset): hanya optipng, tanpa kuantisasi warna."""
    faktor = 0 if lossless else TINGKAT_KOMPRES[tingkat]
    ukuran = os.path.getsize(src)
    keluar = os.path.join(tmpdir, f"k{threading.get_ident()}_{os.getpid()}{ekst}")
    if ekst in EKS_PNG_K:
        if ukuran < KOMPRES_MIN_GAMBAR:
            return None, "terlalu kecil"
        kepala = _kepala_png(src)
        if kepala and kepala[2]:
            return None, "gambar bergerak"       # dikompres = tinggal satu gambar
        cukup = ukuran * (1 - KOMPRES_MIN_UNTUNG)
        if webp and faktor and ukuran > KOMPRES_WEBP_MIN and _warna_sedikit(src) and png_tanpa_rugi(src, keluar, cepat):
            return keluar, ""                    # berpalet persis: tepi tajam tidak perlu jadi WebP yang memburamkannya
        if webp and faktor and ukuran > KOMPRES_WEBP_MIN:
            kw = keluar + ".webp"
            if webp_png(src, kw, faktor):
                kq = keluar + ".q.png"
                if os.path.getsize(kw) > ukuran * 0.5 and kuantisasi_png(src, kq, faktor, cepat=cepat) and \
                        os.path.getsize(kq) <= os.path.getsize(kw):
                    os.replace(kq, keluar)       # gambar datar: palet bisa mengalahkan WebP
                    return keluar, ""
                os.replace(kw, keluar)
                return keluar, "webp"
        galat = []
        if faktor and kuantisasi_png(src, keluar, faktor, galat, cepat):
            return (keluar, "") if os.path.getsize(keluar) <= cukup else (None, "tidak lebih kecil")
        # pngquant lebih teliti tetapi berat: hanya bila selisihnya nyaris lolos, atau Pillow tidak ada
        if faktor and alat.get("pngquant") and (not galat or galat[0] <= max(1.0, (1.0 - faktor) * 16) * 1.25) and \
                not (kepala and kepala[1] == 3):
            q = int(faktor * 100)
            r = subprocess.run([alat["pngquant"], f"--quality={q}-100", "--skip-if-larger", "--strip", "--speed", "3",
                                "--force", "--output", keluar, src], capture_output=True)
            if r.returncode == 0 and os.path.exists(keluar) and os.path.getsize(keluar) <= cukup:
                return keluar, ""
        rapi = png_tanpa_rugi(src, keluar, cepat)
        if rapi is None and alat.get("optipng"):
            shutil.copyfile(src, keluar)
            subprocess.run([alat["optipng"], "-quiet", "-o2", "-strip", "all", keluar], capture_output=True)
            rapi = os.path.getsize(keluar) <= cukup
        return (keluar, "") if rapi else (None, "tidak lebih kecil")
    if not faktor:
        return None, "tingkat ringan: hanya PNG"
    if not alat.get("ffmpeg") and not (ekst in (".mp4", ".m4v") and video_hw()):
        return None, "ffmpeg belum terpasang"
    if ekst in EKS_AUDIO_K:
        with open(src, "rb") as f:
            info = info_audio(f.read(), ekst)
        br, detik = info or (None, None)
        if not info:                             # kepala tidak dikenali: tanya ffmpeg
            total, per = _bitrate(src, alat)
            br = (per or {}).get("audio") or total
            detik = ukuran * 8.0 / total if total else None
        if not br:
            return None, "bitrate tidak terbaca"
        alasan = _audio_dilewati(br, detik, cepat)
        if alasan:
            return None, alasan
        target = max(int(br * faktor / 1000), 32)
        kodek = {".ogg": ["-c:a", "libvorbis"], ".m4a": ["-c:a", "aac"], ".mp3": ["-c:a", "libmp3lame"],
                 ".opus": ["-c:a", "libopus"]}[ekst]
        cmd = [alat["ffmpeg"], "-y", "-v", "error"] + _ffmpeg_threads() + ["-i", src, "-vn", "-map_metadata", "0"] + _ffmpeg_threads() + kodek + [
            "-b:a", f"{target}k", keluar]
        if ekst == ".ogg":
            cmd[-1:-1] = ["-f", "ogg"]
    else:
        info = None
        total, per = _bitrate(src, alat) if alat.get("ffmpeg") or alat.get("ffprobe") else (None, None)
        vb = (per or {}).get("video") or (total and int(total * 0.9))
        if not vb and ekst in (".mp4", ".m4v") and video_hw():
            vb = int(ukuran * 8 / 60)            # tanpa ffmpeg: perkiraan kasar, HP menyesuaikan
        if not vb:
            return None, "bitrate tidak terbaca"
        ab = (per or {}).get("audio")
        target = max(int(vb * faktor / 1000), 100)
        if ekst in (".mp4", ".m4v") and _video_hw_kompres(src, keluar, target, alat):
            if (not alat.get("ffmpeg") or _media_utuh(keluar, alat)) and os.path.getsize(keluar) < ukuran:
                return keluar, "MediaCodec"
            if not alat.get("ffmpeg"):
                return None, "tidak lebih kecil"
        if cepat and not _video_boros(src, alat):
            return None, "mode cepat"
        # libvpx bawaan (cpu-used 1) 5-8 kali lebih berat untuk mutu yang nyaris sama di bitrate yang sama
        kodek = {".webm": ["-c:v", "libvpx", "-deadline", "good", "-cpu-used", "5", "-c:a", "libvorbis"], ".ogv": ["-c:v", "libtheora", "-c:a", "libvorbis"]}.get(
            ekst, ["-c:v", "libx264", "-preset", "veryfast", "-c:a", "aac"])
        cmd = [alat["ffmpeg"], "-y", "-v", "error"] + _ffmpeg_threads() + ["-i", src] + _ffmpeg_threads() + kodek + ["-b:v", f"{target}k"]
        batas = int(SET.get("video_tinggi_maks", 0) or 0)
        if batas:                                # tinggi maksimum juga berlaku tanpa MediaCodec (lebar ikut, genap)
            cmd += ["-vf", f"scale=-2:min({batas}\\,ih)"]
        if ab:
            cmd += ["-b:a", f"{max(int(ab * faktor / 1000), 32)}k"]
        cmd += [keluar]
    r = _jalankan_kodek(cmd)
    if r is None:
        return None, "dihentikan"
    if r.returncode != 0 or not os.path.exists(keluar) or os.path.getsize(keluar) == 0:
        return None, "ffmpeg gagal: " + (r.stderr or "").strip()[-80:]
    utuh = None
    if info:                                     # audio: lama putar hasil harus sama dengan aslinya (dibaca langsung)
        with open(keluar, "rb") as f:
            baru = info_audio(f.read(), ekst)
        utuh = abs(baru[1] - info[1]) <= max(0.25, info[1] * 0.01) if baru else None
    if not (_media_utuh(keluar, alat) if utuh is None else utuh):
        return None, "hasil tidak bisa dibuka"
    if os.path.getsize(keluar) > ukuran * (1 - KOMPRES_MIN_UNTUNG):
        return None, "tidak lebih kecil"
    return keluar, ""


def daftar_media(pr):
    """-> [(rel, path, ekst_asli, ekst_media, terenkripsi)] file media lepas di folder game."""
    out = []
    for r, ds, fs in os.walk(pr.folder):
        ds[:] = [x for x in ds if not x.startswith((".", "_"))]
        for f in fs:
            low = f.lower()
            ek = os.path.splitext(low)[1]
            p = os.path.join(r, f)
            rel = os.path.relpath(p, pr.folder).replace(os.sep, "/")
            if ek in EKS_ENKRIP_MV:
                out.append((rel, p, ek, EKS_ENKRIP_MV[ek], True))
            elif ek in EKS_PNG_K + EKS_AUDIO_K + EKS_VIDEO_K:
                out.append((rel, p, ek, ek, False))
    return out


def _petak_kompres(rel, em):
    return em in EKS_PNG_K and bool(SET.get("kecualikan_tileset_kompresi", True)) and bool(POLA_GAMBAR_PETAK.search(rel))


def _tanda_kompres(em, st):
    t = f"{st.st_size}:{int(st.st_mtime)}"
    if em in EKS_VIDEO_K and int(SET.get("video_tinggi_maks", 0) or 0):
        t += f":v{int(SET['video_tinggi_maks'])}"       # ganti batas tinggi video = kompres ulang videonya
    return t


def _dari_cache_kompres(idx, rel, tanda, petak, cepat):
    """Catatan hasil sebelumnya, atau None. Gambar hasil mode cepat (catatan ke-4) dikerjakan lagi di mode lengkap."""
    lama = idx.get(rel)
    cocok = lama and lama[0] == tanda and bool(lama[2:3] and lama[2]) == petak and (cepat or not lama[3:])
    return lama if cocok else None


def _baca_indeks_kompres(pr, tingkat):
    """-> (folder cache, indeks hasil, file game yang SUDAH berisi versi kecil)"""
    cache = os.path.join(pr.kerja, "kompres", tingkat)
    f_idx, f_timpa = os.path.join(cache, "indeks.json"), os.path.join(pr.kerja, "kompres", "ditimpa.json")
    return cache, baca_json(f_idx) if os.path.exists(f_idx) else {}, baca_json(f_timpa) if os.path.exists(f_timpa) else {}


def _kembar_kompres(pr):
    """Audio dengan format yang tidak diputar game di HP (huruf kecil, relatif ke folder game)."""
    awalan = os.path.relpath(pr.root, pr.folder).replace(os.sep, "/").lower()       # MV: "www"
    return {r if awalan == "." else f"{awalan}/{r}" for r in audio_kembar_dibuang(pr.root, pr.engine)}


_INGAT_MEDIA = {}                        # hasil membaca kepala audio/video: layar, menu, dan kompresnya menilai file yang sama


def _ingat_media(p, st, hitung):
    k = (p, st.st_size, st.st_mtime, SET.get("video_tinggi_maks", 0))
    if k not in _INGAT_MEDIA:
        if len(_INGAT_MEDIA) > 20000:
            _INGAT_MEDIA.clear()
        _INGAT_MEDIA[k] = hitung()
    return _INGAT_MEDIA[k]


def _info_audio_berkas(p, em, kunci):
    """info_audio tanpa membaca seluruh file (kecuali M4A). kunci = None bila tidak terenkripsi."""
    lewat = 16 if kunci else 0
    n = os.path.getsize(p) - lewat
    with open(p, "rb") as f:
        k = f.read(-1 if em == ".m4a" else 300016 if em == ".mp3" else 8208)
        e = b""
        if em in (".ogg", ".opus"):
            f.seek(max(lewat, n + lewat - 70000))
            e = f.read()
    if kunci:
        k = mv_buka_aset(k, kunci)
    try:
        if em in (".ogg", ".opus"):
            return _info_ogg(k, e, n) if k[:4] == b"OggS" else None
        return _info_mp3(k, n) if em == ".mp3" else _info_mp4(k)
    except Exception:
        return None


def _f_laju_kompres():
    return os.path.join(KERJA, "laju_kompres.json")


def _laju_kompres():
    """-> ({jenis: (bagian yang hemat, detik per MB)}, True bila lamanya pernah diukur di perangkat ini)"""
    try:
        d = baca_json(_f_laju_kompres()) if os.path.exists(_f_laju_kompres()) else {}
        ukur = {k: (1 - v[1] / v[0], v[2] / (v[0] / 1e6)) for k, v in d.items() if k in LAJU_KOMPRES and v[0] >= 2e6}
    except Exception:
        ukur = {}
    return {**LAJU_KOMPRES, **ukur}, set(ukur)


def _catat_laju_kompres(baru):
    """Gabungkan [byte asli, byte hasil, detik] per jenis ke catatan perangkat ini; yang lama makin kecil pengaruhnya."""
    try:
        d = baca_json(_f_laju_kompres()) if os.path.exists(_f_laju_kompres()) else {}
        for k, v in baru.items():
            a = d.get(k) or [0, 0, 0]
            kali = min(1.0, 200e6 / a[0]) if a[0] else 0
            d[k] = [round(x * kali + y, 2) for x, y in zip(a, v)]
        simpan_json(_f_laju_kompres(), d)
    except Exception:
        pass


def rencana_kompres(pr, tingkat, media=None):
    """Nilai tiap file tanpa mengerjakannya (cepat: hanya kepala audio yang dibaca).
    -> {rel: {"jenis", "ukuran", "untung" (byte), "detik", "boros" (ikut di mode cepat), "alasan" (tidak perlu dikerjakan, atau "")}}"""
    media = daftar_media(pr) if media is None else media
    cache, idx, timpa = _baca_indeks_kompres(pr, tingkat)
    laju, _ = _laju_kompres()
    faktor, kunci = TINGKAT_KOMPRES[tingkat], _kunci_mv(pr)
    webp = bool(SET.get("kompres_webp", True)) and pr.engine in ("MV", "MZ", "TYRANO") and faktor
    kembar, alat, out, video = _kembar_kompres(pr), alat_kompres(), {}, []
    for rel, p, ek, em, enk in media:
        st = os.stat(p)
        n, petak = st.st_size, _petak_kompres(rel, em)
        r = out[rel] = {"jenis": "", "ukuran": n, "untung": 0, "detik": 0.0, "boros": True, "alasan": ""}
        tanda = _tanda_kompres(em, st)
        jenis = ("petak" if petak or not faktor else "webp" if webp and n > KOMPRES_WEBP_MIN else "png") if em in EKS_PNG_K else \
            "audio" if em in EKS_AUDIO_K else "hw" if em in (".mp4", ".m4v") and video_hw() else "video"
        r["jenis"] = jenis
        if timpa.get(rel) == tanda:
            r["alasan"] = "sudah kecil"
            continue
        lama = _dari_cache_kompres(idx, rel, tanda, petak, True)
        if lama and lama[1] and not os.path.exists(os.path.join(cache, lama[1])):
            lama = None                          # hasilnya sudah terhapus: kerjakan lagi
        if lama:                                 # sudah pernah dikerjakan: hematnya diketahui
            r["lama"] = lama
            r["untung"] = max(0, n - os.path.getsize(os.path.join(cache, lama[1]))) if lama[1] else 0
            if not lama[3:]:
                r["alasan"] = "cache"
                continue
        if rel.lower() in kembar:
            r["alasan"] = "kembaran tidak dipakai"
        elif enk and not kunci:
            r["alasan"] = "terenkripsi tanpa kunci"
        elif em in EKS_PNG_K and n - (16 if enk else 0) < KOMPRES_MIN_GAMBAR:
            r["alasan"] = "terlalu kecil"
        elif em not in EKS_PNG_K and not faktor:
            r["alasan"] = "tingkat ringan: hanya PNG"
        elif jenis in ("audio", "video") and not alat.get("ffmpeg"):
            r["alasan"] = "ffmpeg belum terpasang"
        elif jenis == "audio":
            if n * 8 < KOMPRES_MIN_AUDIO_BPS * KOMPRES_MIN_AUDIO_DETIK:      # pasti pendek atau sudah hemat: tidak perlu dibuka
                r["alasan"] = "efek suara pendek"
            else:
                try:
                    info = _ingat_media(p, st, lambda: _info_audio_berkas(p, em, kunci if enk else None))
                except OSError:
                    info = None
                if info:
                    r["alasan"], r["boros"] = _audio_dilewati(*info), not _audio_dilewati(*info, cepat=True)
        elif jenis == "video":
            video.append((n, rel, p, st))
        if not r["alasan"]:
            bagian, per_mb = laju[jenis]
            r["untung"] = r["untung"] or int(n * (bagian if em in EKS_PNG_K else 1 - faktor))
            r["detik"] = n / 1e6 * per_mb
    for _, rel, p, st in sorted(video, key=lambda v: -v[0])[:30]:   # sisanya dinilai saat dikerjakan
        out[rel]["boros"] = _ingat_media(p, st, lambda: _video_boros(p, alat))
    return out


def ringkas_rencana(rencana, cepat):
    """-> {"hemat": byte, "detik": lama kerja (0 = semua sudah jadi) atau None bila belum bisa diperkirakan, "file": jumlah yang dikerjakan}"""
    kerja = [r for r in rencana.values() if not r["alasan"] and (r["boros"] or not cepat) and not (cepat and r.get("lama"))]
    jadi = [r for r in rencana.values() if r["alasan"] == "cache" or (cepat and r.get("lama"))]
    pekerja = 1 if SET.get("kompres_hemat") else max(1, min(2, (os.cpu_count() or 2) // 2))
    detik = sum(r["detik"] for r in kerja) / pekerja * (2 if SET.get("kompres_hemat") else 1)
    dikenal = _laju_kompres()[1]
    return {"hemat": sum(r["untung"] for r in kerja + jadi), "file": len(kerja),
            "detik": int(detik) if all(r["jenis"] in dikenal for r in kerja if r["detik"] > 1) else None}


def kira_kompres(pr, tingkat):
    """Perkiraan hemat & lama kedua mode, untuk ditampilkan sebelum mulai."""
    r = rencana_kompres(pr, tingkat)
    return {"total": sum(x["ukuran"] for x in r.values()), "cepat": ringkas_rencana(r, True), "lengkap": ringkas_rencana(r, False)}


def teks_kira_kompres(x):
    t = f"hemat ±{fmt_ukuran(x['hemat'])}"
    if not x["file"]:
        return t + ", semuanya sudah jadi"
    return t + ("" if x["detik"] is None else f", ±{max(1, round(x['detik'] / 60))} menit" if x["detik"] >= 45 else ", di bawah 1 menit")


def jalankan_kompres(pr, tingkat):
    """Kompres semua media (dengan cache: file yang sudah dikompres tidak diulang). -> {rel: path_hasil}"""
    henti = threading.Event()
    KOMPRES_KINI.update(henti=henti, cukup=False)
    try:
        return _jalankan_kompres(pr, tingkat, henti)
    finally:
        KOMPRES_KINI.update(henti=None, cukup=False)


def _jalankan_kompres(pr, tingkat, henti):
    alat = alat_kompres()
    try:
        import PIL  # noqa: F401  (kuantisasi PNG di dalam proses)
        ada_pil = True
    except ImportError:
        ada_pil = False
    if not alat["pngquant"] and not alat["optipng"] and not alat["ffmpeg"] and not ada_pil and not video_hw():
        print("Alat kompres belum ada. Pasang: pkg install ffmpeg pngquant optipng")
        return None
    kurang = [k for k in ("ffmpeg",) if not alat[k]] + ([] if ada_pil else [k for k in ("optipng", "pngquant") if not alat[k]])
    if video_hw():
        print("  Video MP4 memakai enkoder perangkat keras HP (MediaCodec): lebih cepat & tidak panas.")
    if kurang:
        print(f"  [Info] Belum terpasang: {', '.join(kurang)} -> jenis file terkait dilewati.")
    cepat = kompres_cepat()
    cache, idx, timpa = _baca_indeks_kompres(pr, tingkat)
    os.makedirs(cache, exist_ok=True)
    f_idx = os.path.join(cache, "indeks.json")
    kunci = _kunci_mv(pr)
    media = daftar_media(pr)
    if not media:
        print("Tidak ada gambar/audio/video lepas yang bisa dikompres.")
        return {}
    tmpdir = dir_cepat(os.path.join(cache, "_tmp"))
    os.makedirs(tmpdir, exist_ok=True)
    hasil, kunci_idx = {}, threading.Lock()
    stat = Counter()
    t0 = time.time()
    webp_boleh = bool(SET.get("kompres_webp", True)) and pr.engine in ("MV", "MZ", "TYRANO")
    panas = [0.0]
    hemat = bool(SET.get("kompres_hemat"))
    kunci_panas = threading.Lock()
    laju = [JEDA_HEMAT if hemat else 0.0, False]   # istirahat (x lama kerja), satu proses saja
    kunci_satu = threading.Lock()
    rencana = rencana_kompres(pr, tingkat, media)
    laju_baru = {}                               # {jenis: [byte asli, byte hasil, detik]} untuk perkiraan berikutnya

    def saat_cas():
        return DAYA is not None and bool(SET.get("kompres_saat_cas"))

    def jeda(alasan, boleh, maks=None):
        """Berhenti sebentar sampai boleh() atau dihentikan. -> False bila batas waktunya lewat."""
        t0_jeda, prog.tunggu = time.time(), alasan
        prog.gambar()
        try:
            while not henti.is_set() and not henti.wait(PANAS_CEK):
                if boleh():
                    break
                if maks and time.time() - t0_jeda >= maks:
                    return False
            return True
        finally:
            prog.tunggu = ""
            prog.jeda += time.time() - t0_jeda

    def tunggu_cas():
        """'Kerjakan saat dicas': tunggu sampai HP dicas (tanpa batas waktu) dan tidak hangat. Sakelarnya boleh dimatikan sambil menunggu."""
        if not saat_cas() or _daya_kini().get("cas") is not False:
            return
        print("\n  [Jeda] Menunggu HP dicas. Colokkan pengisi daya, atau matikan 'Kerjakan saat dicas' untuk mulai sekarang.")

        def siap():
            d = _daya_kini()
            return not saat_cas() or (d.get("cas") is not False and sudah_dingin(d))
        jeda("menunggu HP dicas", siap)
        _HEMAT[0] = 0                            # baterai lemah tadi tidak berlaku lagi
        if not henti.is_set():
            print("  [Lanjut] Kompres dimulai.")

    def tunggu_dingin():
        """HP terlalu panas: semua pekerja berhenti sebentar (yang lain tertahan di kunci) sampai dingin.
        Tanpa data daya (Termux/PC) atau hemat_daya dimatikan: tidak berbuat apa-apa."""
        if DAYA is None or not (SET.get("hemat_daya", True) or saat_cas()):
            return
        with kunci_panas:
            if time.time() - panas[0] < PANAS_CEK:
                return
            tunggu_cas()
            panas[0] = time.time()
            if not SET.get("hemat_daya", True):
                return
            daya = _daya_kini()
            alasan = terlalu_panas(daya)
            r, satu = laju_istirahat(daya)
            laju[:] = [max(r, JEDA_HEMAT if hemat else 0.0), satu]
            if not alasan:
                return
            print(f"\n  [Jeda] {alasan}: kompres berhenti sebentar sampai HP lebih dingin ...")
            if not jeda("menunggu HP dingin", lambda: sudah_dingin(_daya_kini()), PANAS_MAKS):
                print(f"  [Lanjut] Sudah {PANAS_MAKS // 60} menit, kompres dilanjutkan.")
            elif not henti.is_set():
                print("  [Lanjut] HP sudah lebih dingin, kompres dilanjutkan.")
            panas[0] = time.time()

    def dari_cache(rel, tanda, petak):
        return _dari_cache_kompres(idx, rel, tanda, petak, cepat)

    def lewati(r):
        """Alasan file ini tidak dikerjakan (atau sudah jadi), atau ""."""
        return r["alasan"] or ("cache" if cepat and r.get("lama") else "" if r["boros"] or not cepat else "mode cepat")

    def cari_salinan():
        """File yang isinya persis sama (gambar yang dipakai di dua folder, dsb.) dikerjakan sekali. -> {rel: rel yang dikerjakan}"""
        kel = {}
        for rel, p, ek, em, enk in media:
            r = rencana[rel]
            if r["ukuran"] < KOMPRES_MIN_GAMBAR or lewati(r):
                continue
            pt = _petak_kompres(rel, em)
            kel.setdefault((r["ukuran"], ek, pt), []).append((rel, p))
        peta = {}
        for isi in kel.values():
            if len(isi) < 2 or henti.is_set():
                continue
            sidik = {}
            for rel, p in isi:
                h = hashlib.sha1()
                with open(p, "rb") as f:
                    for b in iter(lambda: f.read(1 << 20), b""):
                        h.update(b)
                utama = sidik.setdefault(h.digest(), rel)
                if utama != rel:
                    peta[rel] = utama
        return peta

    def nama_simpan(rel):
        """Nama datar di folder cache; dua file berbeda (mis. "a b.png" dan "a_b.png") tidak boleh berbagi nama."""
        n = re.sub(r"[^\w.\-]", "_", rel)
        if dipakai.setdefault(n.lower(), rel) != rel:
            akar, e = os.path.splitext(n)
            n = f"{akar}_{hashlib.md5(rel.encode('utf-8', 'replace')).hexdigest()[:8]}{e}"
            dipakai[n.lower()] = rel
        return n

    def kerjakan(p, em, enk, petak):
        """-> (hasil, keterangan, isi terkunci asli bila terenkripsi)"""
        src, raw = p, None
        if enk:
            with open(p, "rb") as f:
                raw = f.read()
            isi = mv_buka_aset(raw, kunci)
            if em in EKS_AUDIO_K:                # yang pasti dilewati tidak perlu ditulis dulu ke file sementara
                info = info_audio(isi, em)
                alasan = _audio_dilewati(*info, cepat=cepat) if info else ""
                if alasan:
                    return None, alasan, raw
            src = os.path.join(tmpdir, f"d{threading.get_ident()}{em}")
            with open(src, "wb") as f:
                f.write(isi)
            del isi
        out, ket = kompres_satu(src, em, tingkat, alat, tmpdir, lossless=petak, webp=webp_boleh, cepat=cepat)
        return out, ket, raw

    def kerja(item):
        rel, p, ek, em, enk = item
        r = rencana[rel]
        alasan = lewati(r)
        if alasan == "cache":
            simpan = r["lama"][1]
            return rel, (os.path.join(cache, simpan) if simpan else None), "cache"
        if alasan:                               # termasuk "sudah kecil": jangan dikompres dua kali (kualitas turun lagi)
            return rel, None, alasan
        if henti.is_set():
            return rel, None, "dihentikan"
        st = os.stat(p)
        petak, tanda = _petak_kompres(rel, em), _tanda_kompres(em, st)
        tunggu_dingin()
        if henti.is_set():
            return rel, None, "dihentikan"
        with kunci_satu if laju[1] else contextlib.nullcontext():
            t_kerja = time.time()
            out, ket, raw = kerjakan(p, em, enk, petak)
            t_kerja = time.time() - t_kerja
            if laju[0]:                          # mode dingin / HP hangat: CPU istirahat sebanding kerjanya
                henti.wait(min(JEDA_MAKS, t_kerja * laju[0]))
        if ket in ("dihentikan", "mode cepat"):  # belum dikerjakan: tidak dicatat, supaya dikerjakan di mode lengkap / lain kali
            return rel, None, ket
        with kunci_idx:
            lj = laju_baru.setdefault(r["jenis"], [0, 0, 0.0])
            lj[0] += st.st_size
            lj[1] += os.path.getsize(out) if out else st.st_size
            lj[2] += t_kerja
        simpan = ""
        if out:
            with kunci_idx:
                simpan = nama_simpan(rel)
            dst = os.path.join(cache, simpan)
            if enk:
                with open(out, "rb") as f:
                    data = f.read()
                with open(dst, "wb") as f:
                    f.write(mv_kunci_aset(data, raw[:16], kunci))
            else:
                shutil.move(out, dst)
        with kunci_idx:
            idx[rel] = [tanda, simpan, petak] + ([1] if cepat and em in EKS_PNG_K and ket != "webp" else [])
        return rel, (os.path.join(cache, simpan) if simpan else None), ket or "ok"

    dipakai = {}
    for rel, v in idx.items():
        if v[1]:
            dipakai.setdefault(v[1].lower(), rel)
    salinan = cari_salinan()
    # yang hematnya paling besar per detik kerja didahulukan: kapan pun dicukupkan, sebagian besar hasilnya sudah didapat
    antre = sorted((m for m in media if m[0] not in salinan), key=lambda m: (-rencana[m[0]]["untung"] / max(0.02, rencana[m[0]]["detik"]),
                                                                          -rencana[m[0]]["untung"]))
    bobot = {m[0]: 0.0 if lewati(rencana[m[0]]) else rencana[m[0]]["detik"] + 0.01 for m in antre}
    prog = ProgresKompres(len(media), sum(bobot.values()))
    prog.mulai()
    tunggu_cas()
    n_pekerja = max(1, min(2, (os.cpu_count() or 2) // 2))   # maks 2 sejak awal: HP tidak sempat panas
    if hemat:
        n_pekerja = 1
        print("[Mode hemat daya] Kompres memakai 1 proses dan jeda di antara file: lebih lama, HP tetap dingin.")
    elif alasan_hemat():
        n_pekerja = 1
        print(f"[Hemat daya] {alasan_hemat()}: kompres memakai 1 proses saja (lebih lambat, HP tidak makin panas).")
    print(f"Mengompres {len(media)} file media (tingkat {tingkat}, {n_pekerja} proses) ..."
          + (" Mode cepat: audio & video yang sudah wajar dibiarkan." if cepat and TINGKAT_KOMPRES[tingkat] else ""))
    t_simpan, untung = time.time(), 0
    ex = ThreadPoolExecutor(n_pekerja)
    try:
        for rel, out, ket in ex.map(kerja, antre):
            stat[ket if ket in ("ok", "cache", "sudah kecil", "dihentikan", "mode cepat") else "ok" if ket in ("MediaCodec", "webp") else "dilewati"] += 1
            stat["hw"] += ket == "MediaCodec"
            stat["webp"] += ket == "webp"
            if out:
                hasil[rel] = out
                untung += rencana[rel]["ukuran"] - os.path.getsize(out)
            if ket != "dihentikan":
                prog.maju(bobot[rel], f"hemat {fmt_ukuran(untung)}" if untung > 0 else None)
            kini = time.time()
            if kini - t_simpan >= 10:            # menurut waktu, bukan jumlah file: game dengan ribuan file kecil tidak menulis terus
                with kunci_idx:                  # pekerja lain sedang menambah idx: simpan salinannya
                    salin = dict(idx)
                simpan_json(f_idx, salin, ringan=True)
                t_simpan = kini
    except KeyboardInterrupt:
        # Dihentikan: antrean dibatalkan, file yang sedang dikompres diselesaikan (beberapa detik), lalu
        # hasil yang sudah jadi dicatat di cache sehingga menjalankan ulang melanjutkan dari sini.
        henti.set()
        ex.shutdown(wait=True, cancel_futures=True)
        with kunci_idx:
            simpan_json(f_idx, dict(idx))
        _catat_laju_kompres(laju_baru)
        UI.bar = None
        shutil.rmtree(tmpdir, ignore_errors=True)
        print(f"\n  Dihentikan. {len(idx)} file sudah tercatat di cache; jalankan lagi untuk melanjutkan.")
        print("  File game tidak diubah. Untuk memakai yang sudah jadi saja: jalankan lagi lalu tekan 'Cukup sampai sini'.")
        raise
    ex.shutdown(wait=True)
    peta_media = {m[0]: m for m in media}
    for rel, utama in salinan.items():           # salinan persis memakai hasil yang sama
        simpan = (idx.get(utama) or ["", ""])[1]
        _, p, _, em, _ = peta_media[rel]
        if utama in idx:
            idx[rel] = [_tanda_kompres(em, os.stat(p)), simpan, _petak_kompres(rel, em)] + idx[utama][3:]
        if simpan:
            hasil[rel] = os.path.join(cache, simpan)
        stat["ok" if simpan else "dilewati"] += 1
    if KOMPRES_KINI["cukup"]:
        prog.tt = max(1, prog.st)
        prog.ket = "dicukupkan"
        prog.gambar()
        prog.selesai()
        print(f"\n  Dicukupkan: {stat['dihentikan']} file belum dikerjakan dan tetap memakai aslinya. Yang sudah jadi dipakai.")
    else:
        prog.st = prog.tt                        # termasuk salinan persis
        prog.gambar()
        prog.selesai()
    _catat_laju_kompres(laju_baru)
    simpan_json(f_idx, idx)
    shutil.rmtree(tmpdir, ignore_errors=True)
    bebaskan_memori()
    sebelum = sum(os.path.getsize(os.path.join(pr.folder, r)) for r in hasil)
    sesudah = sum(os.path.getsize(p) for p in hasil.values())
    print(f"  Dikecilkan: {len(hasil)} file ({stat['cache']} dari cache), dilewati: {stat['dilewati']}"
          + (f", dibiarkan mode cepat: {stat['mode cepat']}" if stat["mode cepat"] else "")
          + (f", sudah versi kecil: {stat['sudah kecil']}" if stat["sudah kecil"] else "")
          + (f", {stat['hw']} video lewat MediaCodec" if stat["hw"] else "")
          + (f", {stat['webp']} gambar jadi WebP" if stat["webp"] else ""))
    if hasil:
        print(f"  Ukuran file itu: {fmt_ukuran(sebelum)} -> {fmt_ukuran(sesudah)} (hemat {fmt_ukuran(sebelum - sesudah)})")
    return hasil


def fmt_ukuran(n):
    for s in ("B", "KB", "MB", "GB"):
        if abs(n) < 1024 or s == "GB":
            return f"{n:.0f} {s}" if s == "B" else f"{n:.1f} {s}"
        n /= 1024


# ---- file khusus PC yang tidak dipakai di Android (JoiPlay / APK pembungkus) ----
_SAMPAH_OS = {"thumbs.db", "desktop.ini", ".ds_store", "ehthumbs.db"}
_NW_PENANDA = ("nw.dll", "nw.pak", "nw_elf.dll", "resources.pak", "icudtl.dat", "node.dll")
_RENPY_LIB_PC = re.compile(r"^(?:py\d-)?(?:windows|linux|mac|darwin)(?:-|$)", re.I)


def file_khusus_pc(pr):
    """File/folder yang hanya berguna di PC dan aman dibuang bila game dimainkan di Android (JoiPlay atau APK).
    -> (set rel file, set rel folder, total byte). Sengaja hati-hati: engine yang exe-nya bisa berisi data game
    (KiriKiri, Unity, Godot, engine VN) tidak disentuh, kecuali file sampah sistem."""
    berkas, folder = set(), set()
    akar = pr.folder
    try:
        atas = os.listdir(akar)
    except OSError:
        return berkas, folder, 0
    low = {x.lower(): x for x in atas}
    if pr.engine in ("MV", "MZ", "TYRANO") and any(n in low for n in _NW_PENANDA):
        # Runtime NW.js (Chromium untuk Windows): di Android game HTML5 jalan di WebView.
        for x in atas:
            xl, px = x.lower(), os.path.join(akar, x)
            if os.path.isdir(px):
                if xl in ("locales", "swiftshader", "pnacl"):
                    folder.add(x)
            elif xl in _NWJS_BERKAS or xl.endswith((".dll", ".pak", ".nexe", ".so", ".dylib", ".lnk")) or \
                    xl in ("icudtl.dat", "natives_blob.bin", "snapshot_blob.bin", "v8_context_snapshot.bin") or \
                    (xl.endswith(".exe") and os.path.getsize(px) > 3 * 1024 * 1024):
                berkas.add(x)        # exe kecil dibiarkan (tidak memakan tempat, beberapa pemutar mencarinya)
    elif pr.engine == "RENPY":
        lib = low.get("lib")
        if lib and os.path.isdir(os.path.join(akar, lib)):
            for x in os.listdir(os.path.join(akar, lib)):
                if os.path.isdir(os.path.join(akar, lib, x)) and _RENPY_LIB_PC.match(x):
                    folder.add(f"{lib}/{x}")       # program Python bawaan Windows/Linux/Mac; Android memakai miliknya sendiri
        for x in atas:
            if x.lower().endswith(".app") and os.path.isdir(os.path.join(akar, x)):
                folder.add(x)                      # paket aplikasi macOS
    for x in atas:
        if x.lower() == "__macosx" and os.path.isdir(os.path.join(akar, x)):
            folder.add(x)
    for r, ds, fs in os.walk(akar):
        ds[:] = [d for d in ds if not d.startswith("_")]
        for f in fs:
            if f.lower() in _SAMPAH_OS:
                berkas.add(os.path.relpath(os.path.join(r, f), akar).replace(os.sep, "/"))
    total = 0
    for b in berkas:
        try:
            total += os.path.getsize(os.path.join(akar, *b.split("/")))
        except OSError:
            pass
    for d in folder:
        for r, _, fs in os.walk(os.path.join(akar, *d.split("/"))):
            for f in fs:
                try:
                    total += os.path.getsize(os.path.join(r, f))
                except OSError:
                    pass
    return berkas, folder, total


def salin_aman(src, dst):
    """Salin lewat file sementara lalu ganti sekaligus: bila dihentikan di tengah, dst lama tetap utuh."""
    tmp = dst + ".oct_tmp"
    try:
        shutil.copyfile(src, tmp)
        os.replace(tmp, dst)
    except BaseException:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise


def _zip_android(pr, tujuan, z):
    with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as zo:
        for r, _, fs in os.walk(tujuan):
            for f in fs:
                if f.endswith(".oct_tmp"):
                    continue
                p = os.path.join(r, f)
                rel = os.path.relpath(p, tujuan)
                ek = os.path.splitext(f)[1].lower()
                zo.write(p, os.path.join(pr.nama, rel),
                         zipfile.ZIP_STORED if ek in EKS_PNG_K + EKS_AUDIO_K + EKS_VIDEO_K + tuple(EKS_ENKRIP_MV) else zipfile.ZIP_DEFLATED)


def _dibuang(rel, berkas, folder):
    return rel in berkas or any(rel == d or rel.startswith(d + "/") for d in folder)


def aksi_kompres(pr):
    """Menu: Kemas untuk Android (kompres media)."""
    print(f"\n== KOMPRES UNTUK ANDROID: {pr.nama} ==")
    if pr.engine in ("GODOT", "UNITY"):
        print("[Info] Godot/Unity: media ada di dalam .pck/aset Unity, jadi hanya file media lepas yang dikompres.")
    if pr.engine == "RENPY":
        print("[Info] Ren'Py: hanya file lepas di folder game; isi .rpa tidak dibongkar.")
    try:
        kira = kira_kompres(pr, SET.get("tingkat_kompres") if SET.get("tingkat_kompres") in TINGKAT_KOMPRES else "sedang")
        for k, n in (("cepat", "Cepat"), ("lengkap", "Lengkap")):
            print(f"  Mode {n}: {teks_kira_kompres(kira[k])}" + (" (dipakai)" if (k == "cepat") == kompres_cepat() else ""))
    except OSError:
        pass
    awal = {"ringan": "1", "sedang": "2", "kuat": "3"}.get(SET.get("tingkat_kompres"), "2")
    f_kom = os.path.join(pr.kerja, "kompres", "pakai_apk.json")
    pesan = " | 0 jangan kompres saat Kemas APK" if os.path.exists(f_kom) else ""
    t = tanya("Tingkat: 1 ringan (PNG saja, tanpa ubah tampilan) | 2 sedang (85%) | 3 kuat (75%)" + pesan, awal)
    if t == "0" and pesan:
        os.remove(f_kom)
        pr.kompres_apk = {}
        print("Kemas APK berikutnya memakai media asli.")
        return
    tingkat = {"1": "ringan", "2": "sedang", "3": "kuat"}.get(t, "sedang")
    apk = os.path.exists(os.path.join(pr.folder, APK_INFO))
    hasil = jalankan_kompres(pr, tingkat)
    if hasil is None or (not hasil and (apk or not any(file_khusus_pc(pr)[:2]))):
        return
    if apk:
        pr.kompres_apk = hasil
        simpan_json(os.path.join(pr.kerja, "kompres", "pakai_apk.json"), {"tingkat": tingkat, "hasil": hasil})
        print("Hasil kompres akan dipakai setiap Kemas APK (menu K). Hapus pilihan ini: menu 15 lalu 0.")
        if tanya("Kemas APK sekarang? (y/n)", "y").lower().startswith("y"):
            aksi_kemas_apk(pr)
        return
    m = tanya("Hasil: 1 salin ke _android/<game> (asli aman) | 2 timpa di folder game (TANPA cadangan media)", "1")
    buang_b, buang_d = set(), set()
    if m != "2":
        bb, bd, total = file_khusus_pc(pr)
        if bb or bd:
            contoh = sorted(bd)[:3] + sorted(bb)[:3]
            print(f"File khusus PC yang tidak dipakai di Android: {len(bb)} file + {len(bd)} folder ({fmt_ukuran(total)}),"
                  f" mis. {', '.join(contoh)}{' ...' if len(bb) + len(bd) > 6 else ''}")
            if tanya("Game hanya dimainkan di Android (JoiPlay/emulator atau APK)? Buang file itu dari salinan _android (y/n)",
                     "y").lower().startswith("y"):
                buang_b, buang_d = bb, bd
    if m == "2":
        if not tanya("Yakin menimpa file media asli? Tidak bisa dibatalkan. Ketik YA", "").strip().upper() == "YA":
            print("Dibatalkan.")
            return
        n = 0
        f_timpa = os.path.join(pr.kerja, "kompres", "ditimpa.json")
        timpa = baca_json(f_timpa) if os.path.exists(f_timpa) else {}
        try:
            for rel, p in hasil.items():
                dst = os.path.join(pr.folder, *rel.split("/"))
                salin_aman(p, dst)
                st = os.stat(dst)
                timpa[rel] = f"{st.st_size}:{int(st.st_mtime)}"
                n += 1
                if n % 25 == 0:
                    simpan_json(f_timpa, timpa)
        except KeyboardInterrupt:
            simpan_json(f_timpa, timpa)
            print(f"\nDihentikan: {n} dari {len(hasil)} file sudah ditimpa versi kecil, sisanya masih asli (tidak ada file rusak)."
                  " Jalankan lagi untuk menyelesaikan.")
            raise
        simpan_json(f_timpa, timpa)
        print(f"{len(hasil)} file media di folder game ditimpa versi kecil.")
        return
    tujuan = os.path.join(DIR_ANDROID, pr.nama)
    print(f"Menyalin game ke {tujuan} ...")
    n = hapus = 0
    for r, ds, fs in os.walk(pr.folder):
        ds[:] = [x for x in ds if not x.startswith("_")]
        for f in fs:
            p = os.path.join(r, f)
            rel = os.path.relpath(p, pr.folder).replace(os.sep, "/")
            dst = os.path.join(tujuan, *rel.split("/"))
            if f.endswith(".oct_tmp"):
                continue                         # sisa salinan yang terputus
            if _dibuang(rel, buang_b, buang_d):
                if os.path.exists(dst):          # sisa salinan lama
                    os.remove(dst)
                    hapus += 1
                continue
            src = hasil.get(rel, p)
            if os.path.exists(dst) and os.path.getsize(dst) == os.path.getsize(src) and \
                    int(os.path.getmtime(dst)) >= int(os.path.getmtime(src)):
                continue
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            salin_aman(src, dst)
            n += 1
    for d in buang_d:
        shutil.rmtree(os.path.join(tujuan, *d.split("/")), ignore_errors=True)
    print(f"{n} file disalin/diperbarui (file yang sama dilewati)."
          + (f" File khusus PC tidak ikut: {len(buang_b)} file + {len(buang_d)} folder." if buang_b or buang_d else "")
          + (f" {hapus} sisa salinan lama dihapus." if hapus else ""))
    if tanya("Buat juga .zip? (y/n)", "n").lower().startswith("y"):
        z = tujuan + ".zip"
        zt = z + ".oct_tmp"
        try:
            _zip_android(pr, tujuan, zt)
            os.replace(zt, z)
        except BaseException:
            if os.path.exists(zt):
                os.remove(zt)
            raise
        print(f"Zip: {z} ({fmt_ukuran(os.path.getsize(z))})")
    print("Main di Android: salin folder itu ke HP lalu buka lewat JoiPlay (atau pemutar lain)"
          + (", pilih file index.html saat menambah game." if pr.engine in ("MV", "MZ", "TYRANO") and buang_b else "."))


