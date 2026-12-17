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
JEDA_HEMAT = 1.0                         # mode hemat daya kompres: jeda (detik) setelah tiap file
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


def kuantisasi_png(src, keluar, faktor):
    """Kuantisasi 256 warna di dalam proses (Pillow; libimagequant bila ada, sama dengan pngquant).
    Ditolak bila selisih rata-rata piksel melebihi batas mutu tingkat ini. -> True bila keluar ditulis & lebih kecil."""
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
        q = asli.quantize(colors=256, method=metode, dither=Image.Dither.FLOYDSTEINBERG)
        batas = max(1.0, (1.0 - faktor) * 16)    # sedang 0.85 -> 2.4, kuat 0.75 -> 4.0
        if _galat_gambar(asli, q) > batas:
            return False
        q.save(keluar, optimize=True)
        return os.path.getsize(keluar) < os.path.getsize(src)
    except Exception:
        return False


KOMPRES_WEBP_MIN = 150 * 1024            # gambar lebih besar dari ini dicoba WebP lossy (engine web saja)


def _webp_android(src, keluar, mutu):
    """Cadangan bila Pillow tanpa libwebp: Bitmap.compress(WEBP_LOSSY) Android lewat KompresGambar.kt."""
    if os.environ.get("PENERJEMAH_TES"):
        return False
    try:
        from java import jclass
        return bool(jclass("com.oneclick.translate.KompresGambar").webp(src, keluar, int(mutu)))
    except Exception:
        return False


def webp_png(src, keluar, faktor):
    """PNG -> WebP lossy (alfa tetap), DISIMPAN DENGAN NAMA ASLI: Chromium/WebView (RPG Maker MV/MZ, TyranoScript)
    mengenali gambar dari isinya, bukan ekstensinya. Ditolak bila selisih piksel melewati batas mutu."""
    try:
        from PIL import Image, features
    except ImportError:
        return False
    mutu = max(70, min(90, int(faktor * 100)))
    try:
        with Image.open(src) as im:
            im.load()
            asli = im.convert("RGBA") if im.mode not in ("RGB", "RGBA") else im.copy()
        if features.check("webp"):
            asli.save(keluar, "WEBP", quality=mutu, method=4, alpha_quality=100, exact=False)
        elif not _webp_android(src, keluar, mutu):
            return False
        with Image.open(keluar) as hasil:
            hasil.load()
            if hasil.size != asli.size or _galat_gambar(asli, hasil) > max(1.5, (1.0 - faktor) * 16) + 1.0:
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

def kompres_satu(src, ekst, tingkat, alat, tmpdir, lossless=False, webp=False):
    """Kecilkan satu file media. -> (path_hasil atau None, keterangan). src = file biasa (bukan terenkripsi).
    lossless=True (gambar petak/tileset): hanya optipng, tanpa kuantisasi warna."""
    faktor = 0 if lossless else TINGKAT_KOMPRES[tingkat]
    ukuran = os.path.getsize(src)
    keluar = os.path.join(tmpdir, f"k{threading.get_ident()}_{os.getpid()}{ekst}")
    if ekst in EKS_PNG_K:
        if ukuran < KOMPRES_MIN_GAMBAR:
            return None, "terlalu kecil"
        hasil = src
        if webp and faktor and ukuran > KOMPRES_WEBP_MIN:
            kw = keluar + ".webp"
            if webp_png(src, kw, faktor):
                kq = keluar + ".q.png"
                if not (kuantisasi_png(src, kq, faktor) and os.path.getsize(kq) <= os.path.getsize(kw)):
                    os.replace(kw, keluar)
                    return keluar, "webp"
                os.replace(kq, keluar)
                return keluar, ""
        if faktor and kuantisasi_png(src, keluar, faktor):
            hasil = keluar
        elif faktor and alat.get("pngquant"):
            q = int(faktor * 100)
            r = subprocess.run([alat["pngquant"], f"--quality={q}-100", "--skip-if-larger", "--strip", "--speed", "3",
                                "--force", "--output", keluar, src], capture_output=True)
            if r.returncode == 0 and os.path.exists(keluar):
                hasil = keluar
        if alat.get("optipng"):
            if hasil == src:
                shutil.copyfile(src, keluar)
                hasil = keluar
            subprocess.run([alat["optipng"], "-quiet", "-o2", "-strip", "all", hasil], capture_output=True)
        if hasil != src and os.path.exists(hasil) and os.path.getsize(hasil) < ukuran:
            return hasil, ""
        return None, "tidak lebih kecil"
    if not faktor:
        return None, "tingkat ringan: hanya PNG"
    if not alat.get("ffmpeg") and not (ekst in (".mp4", ".m4v") and video_hw()):
        return None, "ffmpeg belum terpasang"
    total, per = _bitrate(src, alat) if alat.get("ffmpeg") or alat.get("ffprobe") else (None, None)
    if ekst in EKS_AUDIO_K:
        br = (per or {}).get("audio") or total
        if not br:
            return None, "bitrate tidak terbaca"
        if br <= KOMPRES_MIN_AUDIO_BPS:
            return None, "bitrate sudah rendah"
        if total and ukuran * 8.0 / total < KOMPRES_MIN_AUDIO_DETIK:
            return None, "efek suara pendek"
        target = max(int(br * faktor / 1000), 32)
        kodek = {".ogg": ["-c:a", "libvorbis"], ".m4a": ["-c:a", "aac"], ".mp3": ["-c:a", "libmp3lame"],
                 ".opus": ["-c:a", "libopus"]}[ekst]
        cmd = [alat["ffmpeg"], "-y", "-v", "error", "-i", src, "-vn", "-map_metadata", "0"] + _ffmpeg_threads() + kodek + [
            "-b:a", f"{target}k", keluar]
        if ekst == ".ogg":
            cmd[-1:-1] = ["-f", "ogg"]
    else:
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
        kodek = {".webm": ["-c:v", "libvpx", "-c:a", "libvorbis"], ".ogv": ["-c:v", "libtheora", "-c:a", "libvorbis"]}.get(
            ekst, ["-c:v", "libx264", "-preset", "veryfast", "-c:a", "aac"])
        cmd = [alat["ffmpeg"], "-y", "-v", "error", "-i", src] + _ffmpeg_threads() + kodek + ["-b:v", f"{target}k"]
        batas = int(SET.get("video_tinggi_maks", 0) or 0)
        if batas:                                # tinggi maksimum juga berlaku tanpa MediaCodec (lebar ikut, genap)
            cmd += ["-vf", f"scale=-2:min({batas}\\,ih)"]
        if ab:
            cmd += ["-b:a", f"{max(int(ab * faktor / 1000), 32)}k"]
        cmd += [keluar]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0 or not os.path.exists(keluar) or os.path.getsize(keluar) == 0:
        return None, "ffmpeg gagal: " + (r.stderr or "").strip()[-80:]
    if not _media_utuh(keluar, alat):
        return None, "hasil tidak bisa dibuka"
    if os.path.getsize(keluar) >= ukuran:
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
    kurang = [k for k in ("ffmpeg", "optipng") if not alat[k]] + ([] if ada_pil or alat["pngquant"] else ["pngquant"])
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
    jeda = [0]
    webp_boleh = bool(SET.get("kompres_webp", True)) and pr.engine in ("MV", "MZ", "TYRANO")
    panas = [0.0]
    hemat = bool(SET.get("kompres_hemat"))
    kunci_panas = threading.Lock()

    def tunggu_dingin():
        """HP terlalu panas: semua pekerja berhenti sebentar (yang lain tertahan di kunci) sampai dingin.
        Tanpa data daya (Termux/PC) atau hemat_daya dimatikan: tidak berbuat apa-apa."""
        if DAYA is None or not SET.get("hemat_daya", True):
            return
        with kunci_panas:
            if time.time() - panas[0] < PANAS_CEK:
                return
            panas[0] = time.time()
            alasan = terlalu_panas(_daya_kini())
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

    def kerja(item):
        rel, p, ek, em, enk = item
        if henti.is_set():
            return rel, None, "dihentikan"
        tunggu_dingin()
        if henti.is_set():
            return rel, None, "dihentikan"
        with kunci_idx:
            jeda[0] += 1
            istirahat = jeda[0] % 5 == 0
        if istirahat and not hemat:
            time.sleep(0.03)                     # jeda mikro tiap 5 berkas (thermal pacing)
        st = os.stat(p)
        petak = em in EKS_PNG_K and SET.get("kecualikan_tileset_kompresi", True) and bool(POLA_GAMBAR_PETAK.search(rel))
        tanda = f"{st.st_size}:{int(st.st_mtime)}"
        if em in EKS_VIDEO_K and int(SET.get("video_tinggi_maks", 0) or 0):
            tanda += f":v{int(SET['video_tinggi_maks'])}"   # ganti batas tinggi video = kompres ulang videonya
        if timpa.get(rel) == tanda:
            return rel, None, "sudah kecil"          # jangan dikompres dua kali (kualitas turun lagi)
        with kunci_idx:
            lama = idx.get(rel)
        if lama and lama[0] == tanda and bool(lama[2:3] and lama[2]) == petak:
            return rel, (os.path.join(cache, lama[1]) if lama[1] else None), "cache"
        src = p
        if enk:
            if not kunci:
                return rel, None, "terenkripsi tanpa kunci"
            with open(p, "rb") as f:
                raw = f.read()
            src = os.path.join(tmpdir, f"d{threading.get_ident()}{em}")
            with open(src, "wb") as f:
                f.write(mv_buka_aset(raw, kunci))
        if hemat and henti.wait(JEDA_HEMAT):     # mode hemat daya: CPU istirahat sebelum tiap file yang dikompres
            return rel, None, "dihentikan"
        out, ket = kompres_satu(src, em, tingkat, alat, tmpdir, lossless=petak, webp=webp_boleh)
        simpan = ""
        if out:
            simpan = re.sub(r"[^\w.\-]", "_", rel)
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

    n_pekerja = max(1, min(2, (os.cpu_count() or 2) // 2))   # maks 2 sejak awal: HP tidak sempat panas
    if hemat:
        n_pekerja = 1
        print("[Mode hemat daya] Kompres memakai 1 proses dan jeda di antara file: lebih lama, HP tetap dingin.")
    elif alasan_hemat():
        n_pekerja = 1
        print(f"[Hemat daya] {alasan_hemat()}: kompres memakai 1 proses saja (lebih lambat, HP tidak makin panas).")
    print(f"Mengompres {len(media)} file media (tingkat {tingkat}, {n_pekerja} proses) ...")
    selesai = 0
    ex = ThreadPoolExecutor(n_pekerja)
    try:
        for rel, out, ket in ex.map(kerja, media):
            selesai += 1
            stat[ket if ket in ("ok", "cache", "sudah kecil") else "ok" if ket in ("MediaCodec", "webp") else "dilewati"] += 1
            stat["hw"] += ket == "MediaCodec"
            stat["webp"] += ket == "webp"
            if out:
                hasil[rel] = out
            if selesai % 25 == 0 or selesai == len(media):
                with kunci_idx:                  # pekerja lain sedang menambah idx: simpan salinannya
                    salin = dict(idx)
                simpan_json(f_idx, salin)
                print(f"  {selesai}/{len(media)}  ({fmt_waktu(time.time() - t0)})", end="\r")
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


