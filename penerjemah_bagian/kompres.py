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
PANAS_MAKS = 600                         # jeda terpanjang sekali panas; setelah itu kompres lanjut pelan


def _ffmpeg_threads():
    return ["-threads", "1"] if SET.get("kompres_hemat") else FFMPEG_THREADS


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


def kuantisasi_png(src, keluar, faktor, catat=None):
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
        q.save(keluar, optimize=True)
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


def png_tanpa_rugi(src, keluar):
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
            im.save(keluar, "PNG", optimize=True, **({"transparency": tembus[1]} if tembus else {}))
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


def _audio_dilewati(br, detik):
    """Alasan audio tidak perlu dikompres, atau ""."""
    if br <= KOMPRES_MIN_AUDIO_BPS:
        return "bitrate sudah rendah"
    if detik and detik < KOMPRES_MIN_AUDIO_DETIK:
        return "efek suara pendek"
    return ""


def kompres_satu(src, ekst, tingkat, alat, tmpdir, lossless=False, webp=False):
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
        if webp and faktor and ukuran > KOMPRES_WEBP_MIN and _warna_sedikit(src) and png_tanpa_rugi(src, keluar):
            return keluar, ""                    # berpalet persis: tepi tajam tidak perlu jadi WebP yang memburamkannya
        if webp and faktor and ukuran > KOMPRES_WEBP_MIN:
            kw = keluar + ".webp"
            if webp_png(src, kw, faktor):
                kq = keluar + ".q.png"
                if os.path.getsize(kw) > ukuran * 0.5 and kuantisasi_png(src, kq, faktor) and \
                        os.path.getsize(kq) <= os.path.getsize(kw):
                    os.replace(kq, keluar)       # gambar datar: palet bisa mengalahkan WebP
                    return keluar, ""
                os.replace(kw, keluar)
                return keluar, "webp"
        galat = []
        if faktor and kuantisasi_png(src, keluar, faktor, galat):
            return (keluar, "") if os.path.getsize(keluar) <= cukup else (None, "tidak lebih kecil")
        # pngquant lebih teliti tetapi berat: hanya bila selisihnya nyaris lolos, atau Pillow tidak ada
        if faktor and alat.get("pngquant") and (not galat or galat[0] <= max(1.0, (1.0 - faktor) * 16) * 1.25) and \
                not (kepala and kepala[1] == 3):
            q = int(faktor * 100)
            r = subprocess.run([alat["pngquant"], f"--quality={q}-100", "--skip-if-larger", "--strip", "--speed", "3",
                                "--force", "--output", keluar, src], capture_output=True)
            if r.returncode == 0 and os.path.exists(keluar) and os.path.getsize(keluar) <= cukup:
                return keluar, ""
        rapi = png_tanpa_rugi(src, keluar)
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
        alasan = _audio_dilewati(br, detik)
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
    r = subprocess.run(cmd, capture_output=True, text=True)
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


def jalankan_kompres(pr, tingkat):
    """Kompres semua media (dengan cache: file yang sudah dikompres tidak diulang). -> {rel: path_hasil}"""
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
    cache = os.path.join(pr.kerja, "kompres", tingkat)
    os.makedirs(cache, exist_ok=True)
    f_idx = os.path.join(cache, "indeks.json")
    idx = baca_json(f_idx) if os.path.exists(f_idx) else {}
    kunci = _kunci_mv(pr)
    f_timpa = os.path.join(pr.kerja, "kompres", "ditimpa.json")   # file game yang SUDAH berisi versi kecil
    timpa = baca_json(f_timpa) if os.path.exists(f_timpa) else {}
    media = daftar_media(pr)
    if not media:
        print("Tidak ada gambar/audio/video lepas yang bisa dikompres.")
        return {}
    tmpdir = dir_cepat(os.path.join(cache, "_tmp"))
    os.makedirs(tmpdir, exist_ok=True)
    hasil, kunci_idx = {}, threading.Lock()
    stat = Counter()
    t0 = time.time()
    henti = threading.Event()
    webp_boleh = bool(SET.get("kompres_webp", True)) and pr.engine in ("MV", "MZ", "TYRANO")
    panas = [0.0]
    hemat = bool(SET.get("kompres_hemat"))
    kunci_panas = threading.Lock()
    laju = [JEDA_HEMAT if hemat else 0.0, False]   # istirahat (x lama kerja), satu proses saja
    kunci_satu = threading.Lock()
    awalan = os.path.relpath(pr.root, pr.folder).replace(os.sep, "/").lower()       # MV: "www"
    kembar_audio = {r if awalan == "." else f"{awalan}/{r}" for r in audio_kembar_dibuang(pr.root, pr.engine)}  # tidak diputar game di HP

    def tunggu_dingin():
        """HP terlalu panas: semua pekerja berhenti sebentar (yang lain tertahan di kunci) sampai dingin.
        Tanpa data daya (Termux/PC) atau hemat_daya dimatikan: tidak berbuat apa-apa."""
        if DAYA is None or not SET.get("hemat_daya", True):
            return
        with kunci_panas:
            if time.time() - panas[0] < PANAS_CEK:
                return
            panas[0] = time.time()
            daya = _daya_kini()
            alasan = terlalu_panas(daya)
            r, satu = laju_istirahat(daya)
            laju[:] = [max(r, JEDA_HEMAT if hemat else 0.0), satu]
            if not alasan:
                return
            print(f"\n  [Jeda] {alasan}: kompres berhenti sebentar sampai HP lebih dingin ...")
            batas = time.time() + PANAS_MAKS
            while not henti.is_set():
                if henti.wait(PANAS_CEK):
                    break
                if sudah_dingin(_daya_kini()):
                    print("  [Lanjut] HP sudah lebih dingin, kompres dilanjutkan.")
                    break
                if time.time() >= batas:
                    print(f"  [Lanjut] Sudah {PANAS_MAKS // 60} menit, kompres dilanjutkan.")
                    break
            panas[0] = time.time()

    def petak_kah(rel, em):
        return em in EKS_PNG_K and bool(SET.get("kecualikan_tileset_kompresi", True)) and bool(POLA_GAMBAR_PETAK.search(rel))

    def tanda_berkas(em, st):
        t = f"{st.st_size}:{int(st.st_mtime)}"
        if em in EKS_VIDEO_K and int(SET.get("video_tinggi_maks", 0) or 0):
            t += f":v{int(SET['video_tinggi_maks'])}"       # ganti batas tinggi video = kompres ulang videonya
        return t

    def dari_cache(rel, tanda, petak):
        lama = idx.get(rel)
        return lama if lama and lama[0] == tanda and bool(lama[2:3] and lama[2]) == petak else None

    def cari_salinan():
        """File yang isinya persis sama (gambar yang dipakai di dua folder, dsb.) dikerjakan sekali. -> {rel: rel yang dikerjakan}"""
        kel = {}
        for rel, p, ek, em, enk in media:
            st, pt = os.stat(p), petak_kah(rel, em)
            if st.st_size < KOMPRES_MIN_GAMBAR or rel.lower() in kembar_audio or dari_cache(rel, tanda_berkas(em, st), pt):
                continue
            kel.setdefault((st.st_size, ek, pt), []).append((rel, p))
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
                alasan = _audio_dilewati(*info) if info else ""
                if alasan:
                    return None, alasan, raw
            src = os.path.join(tmpdir, f"d{threading.get_ident()}{em}")
            with open(src, "wb") as f:
                f.write(isi)
            del isi
        out, ket = kompres_satu(src, em, tingkat, alat, tmpdir, lossless=petak, webp=webp_boleh)
        return out, ket, raw

    def kerja(item):
        rel, p, ek, em, enk = item
        if henti.is_set():
            return rel, None, "dihentikan"
        st = os.stat(p)
        petak, tanda = petak_kah(rel, em), tanda_berkas(em, st)
        if timpa.get(rel) == tanda:
            return rel, None, "sudah kecil"          # jangan dikompres dua kali (kualitas turun lagi)
        with kunci_idx:
            lama = dari_cache(rel, tanda, petak)
        if lama:
            return rel, (os.path.join(cache, lama[1]) if lama[1] else None), "cache"
        if rel.lower() in kembar_audio:
            return rel, None, "kembaran tidak dipakai"
        if em in EKS_PNG_K and st.st_size - (16 if enk else 0) < KOMPRES_MIN_GAMBAR:
            return rel, None, "terlalu kecil"        # tanpa membaca isinya
        if enk and not kunci:
            return rel, None, "terenkripsi tanpa kunci"
        tunggu_dingin()
        if henti.is_set():
            return rel, None, "dihentikan"
        with kunci_satu if laju[1] else contextlib.nullcontext():
            t_kerja = time.time()
            out, ket, raw = kerjakan(p, em, enk, petak)
            t_kerja = time.time() - t_kerja
            if laju[0]:                          # mode dingin / HP hangat: CPU istirahat sebanding kerjanya
                henti.wait(min(JEDA_MAKS, t_kerja * laju[0]))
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
            idx[rel] = [tanda, simpan, petak]
        return rel, (os.path.join(cache, simpan) if simpan else None), ket or "ok"

    dipakai = {}
    for rel, v in idx.items():
        if v[1]:
            dipakai.setdefault(v[1].lower(), rel)
    salinan = cari_salinan()
    antre = [m for m in media if m[0] not in salinan]
    n_pekerja = max(1, min(2, (os.cpu_count() or 2) // 2))   # maks 2 sejak awal: HP tidak sempat panas
    if hemat:
        n_pekerja = 1
        print("[Mode hemat daya] Kompres memakai 1 proses dan jeda di antara file: lebih lama, HP tetap dingin.")
    elif alasan_hemat():
        n_pekerja = 1
        print(f"[Hemat daya] {alasan_hemat()}: kompres memakai 1 proses saja (lebih lambat, HP tidak makin panas).")
    print(f"Mengompres {len(media)} file media (tingkat {tingkat}, {n_pekerja} proses) ...")
    selesai, t_simpan, t_cetak = 0, time.time(), 0.0
    ex = ThreadPoolExecutor(n_pekerja)
    try:
        for rel, out, ket in ex.map(kerja, antre):
            selesai += 1
            stat[ket if ket in ("ok", "cache", "sudah kecil") else "ok" if ket in ("MediaCodec", "webp") else "dilewati"] += 1
            stat["hw"] += ket == "MediaCodec"
            stat["webp"] += ket == "webp"
            if out:
                hasil[rel] = out
            kini = time.time()
            if kini - t_simpan >= 10:            # menurut waktu, bukan jumlah file: game dengan ribuan file kecil tidak menulis terus
                with kunci_idx:                  # pekerja lain sedang menambah idx: simpan salinannya
                    salin = dict(idx)
                simpan_json(f_idx, salin, ringan=True)
                t_simpan = kini
            if kini - t_cetak >= 1 or selesai == len(antre):
                print(f"  {selesai + len(salinan) if selesai == len(antre) else selesai}/{len(media)}  ({fmt_waktu(kini - t0)})", end="\r")
                t_cetak = kini
    except KeyboardInterrupt:
        # Dihentikan: antrean dibatalkan, file yang sedang dikompres diselesaikan (beberapa detik), lalu
        # hasil yang sudah jadi dicatat di cache sehingga menjalankan ulang melanjutkan dari sini.
        henti.set()
        ex.shutdown(wait=True, cancel_futures=True)
        with kunci_idx:
            simpan_json(f_idx, dict(idx))
        shutil.rmtree(tmpdir, ignore_errors=True)
        print(f"\n  Dihentikan. {len(idx)} file sudah tercatat di cache; jalankan lagi untuk melanjutkan.")
        print("  File game tidak diubah (hasil baru ditulis setelah semua media selesai).")
        raise
    ex.shutdown(wait=True)
    peta_media = {m[0]: m for m in media}
    for rel, utama in salinan.items():           # salinan persis memakai hasil yang sama
        simpan = (idx.get(utama) or ["", ""])[1]
        _, p, _, em, _ = peta_media[rel]
        if utama in idx:
            idx[rel] = [tanda_berkas(em, os.stat(p)), simpan, petak_kah(rel, em)]
        if simpan:
            hasil[rel] = os.path.join(cache, simpan)
        stat["ok" if simpan else "dilewati"] += 1
    print()
    simpan_json(f_idx, idx)
    shutil.rmtree(tmpdir, ignore_errors=True)
    bebaskan_memori()
    sebelum = sum(os.path.getsize(os.path.join(pr.folder, r)) for r in hasil)
    sesudah = sum(os.path.getsize(p) for p in hasil.values())
    print(f"  Dikecilkan: {len(hasil)} file ({stat['cache']} dari cache), dilewati: {stat['dilewati']}"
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


