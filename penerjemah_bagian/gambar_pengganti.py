# Bagian dari penerjemah.py (gambar_pengganti). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
# ==========================================================
# GAMBAR / BERKAS PENGGANTI (mis. gambar yang sudah kamu terjemahkan sendiri)
# ==========================================================
def folder_gambar(pr):
    return os.path.join(pr.kerja, "gambar")


def bersihkan_gambar(sp, tmpdir):
    """Pastikan gambar benar-benar PNG 8-bit RGB/RGBA bila Pillow tersedia. -> (path_dipakai, catatan|None)"""
    try:
        from PIL import Image
    except ImportError:
        return sp, "nopil"
    if not sp.lower().endswith(".png"):
        return sp, None
    try:
        with Image.open(sp) as im:
            fmt, mode = im.format, im.mode
            standar = fmt == "PNG" and mode in ("RGB", "RGBA") and not getattr(im, "is_animated", False)
            if standar:
                return sp, None
            im.load()
            if mode in ("I;16", "I;16L", "I;16B", "I"):
                im = im.point(lambda v: v * (1 / 256)).convert("L")
            im = im.convert("RGBA" if (mode in ("RGBA", "LA", "PA", "P", "La") or "transparency" in im.info) else "RGB")
            out = os.path.join(tmpdir, os.path.basename(sp))
            im.save(out, "PNG")
        return out, f"dikonversi dari {fmt}/{mode} ke PNG {im.mode}"
    except Exception as e:
        return sp, f"gagal diperiksa ({e.__class__.__name__}), disalin apa adanya"


def ukuran_gambar(path):
    """(lebar, tinggi) atau None bila bukan gambar yang terbaca / Pillow tidak ada."""
    try:
        from PIL import Image
        with Image.open(path) as im:
            return im.size
    except Exception:
        return None


def sesuaikan_ukuran(im, tw, th, mode, jpeg=False):
    """Kembalikan objek gambar berukuran (tw, th). mode: pad (rasio tetap, bingkai transparan; JPEG: hitam) | crop (potong tengah) | resize (paksa)."""
    from PIL import Image
    w, h = im.size
    if mode == "crop":
        k = max(tw / w, th / h)
        w2, h2 = max(tw, round(w * k)), max(th, round(h * k))
        b = im.resize((w2, h2), Image.LANCZOS)
        kiri, atas = (w2 - tw) // 2, (h2 - th) // 2
        return b.crop((kiri, atas, kiri + tw, atas + th))
    if mode == "pad":
        k = min(tw / w, th / h)
        w2, h2 = max(1, round(w * k)), max(1, round(h * k))
        b = im.resize((w2, h2), Image.LANCZOS).convert("RGBA")
        kanvas = Image.new("RGBA", (tw, th), (0, 0, 0, 255) if jpeg else (0, 0, 0, 0))
        kanvas.paste(b, ((tw - w2) // 2, (th - h2) // 2))
        return kanvas
    return im.resize((tw, th), Image.LANCZOS)


def samakan_ukuran(sp, tmpdir, target, mode):
    """Ubah ukuran gambar pengganti ke ukuran gambar asli (target=(w,h)).
    pad (standar): rasio tetap, sisanya dibingkai transparan (tanpa melar) | crop: potong tengah | resize / paksa: paksa (bisa melar)
    otomatis: hanya bila rasio sama (selisih <= 1%), selain itu hanya peringatan | mati: tidak diubah.
    -> (path_dipakai, catatan|None)"""
    if mode == "mati" or not target:
        return sp, None
    try:
        from PIL import Image
    except ImportError:
        return sp, None
    try:
        with Image.open(sp) as im:
            w, h = im.size
            if (w, h) == tuple(target):
                return sp, None
            tw, th = target
            sama_rasio = abs((w / h) - (tw / th)) / (tw / th) <= 0.01
            if mode == "otomatis" and not sama_rasio:
                return sp, f"UKURAN BEDA {w}x{h} (asli {tw}x{th}), rasio tidak sama sehingga tidak diubah; atur pengaturan 21 ke 'pad' atau sesuaikan di editor gambar"
            im.load()
            fmt = (im.format or "PNG").upper()
            jpeg = fmt in ("JPEG", "JPG")
            efektif = "resize" if mode in ("paksa", "otomatis", "resize") else mode
            baru = sesuaikan_ukuran(im, tw, th, efektif, jpeg=jpeg)
            out = os.path.join(tmpdir, "u_" + os.path.basename(sp))
            if jpeg:
                baru.convert("RGB").save(out, "JPEG", quality=95)
            else:
                if baru.mode not in ("RGB", "RGBA", "L", "LA"):
                    baru = baru.convert("RGBA" if "A" in baru.mode or "transparency" in baru.info else "RGB")
                baru.save(out, fmt if fmt in ("PNG", "WEBP", "GIF") else "PNG")
        ket = {"pad": "diberi bingkai transparan, tidak melar", "crop": "dipotong di tengah"}.get(efektif, "")
        return out, f"ukuran diubah {w}x{h} -> {tw}x{th}" + (f" ({ket})" if ket else ("" if sama_rasio else " (rasio berbeda, gambar bisa melar)"))
    except Exception as e:
        return sp, f"gagal mengubah ukuran ({e.__class__.__name__}), disalin apa adanya"


def salin_gambar(pr):
    """Salin semua berkas di _kerja/<game>/gambar/ ke dalam game, menimpa berkas lama (asli dicadangkan).
    Letak tujuan: (1) sesuai jalur relatif, mis. gambar/data/bgimage/title.png -> <game>/data/bgimage/title.png;
    (2) bila hanya nama berkas (tanpa folder) atau jalurnya tak ada: dicari berkas bernama sama di dalam game."""
    sumber = folder_gambar(pr)
    if not os.path.isdir(sumber):
        return 0, []
    root = getattr(pr, "root", pr.folder)
    indeks = {}
    for r, _, fs in os.walk(root):
        for f in fs:
            indeks.setdefault(f.lower(), []).append(os.path.join(r, f))
    n, masalah = 0, []
    import tempfile
    tmp = tempfile.mkdtemp(prefix="gbr_")
    tanpa_pil = False
    for r, _, fs in os.walk(sumber):
        for f in sorted(fs):
            sp = os.path.join(r, f)
            rel = os.path.relpath(sp, sumber).replace("\\", "/")
            if f.lower().endswith(EKS_VIDEO_GANTI):           # video: disesuaikan format & resolusinya dengan aslinya
                n_v, msl = pasang_video(pr, sp, rel, root, indeks)
                n += n_v
                masalah += msl
                continue
            tujuan, cur = None, root
            for bagian in rel.split("/"):
                cur = ci(cur, bagian) if cur else None
            if cur and os.path.isfile(cur):
                tujuan = cur
            else:
                cand = indeks.get(f.lower(), [])
                if len(cand) == 1:
                    tujuan = cand[0]
                elif len(cand) > 1:
                    masalah.append((rel, "ada %d berkas bernama sama di game; taruh dengan jalur lengkap, mis. gambar/%s"
                                    % (len(cand), os.path.relpath(cand[0], root).replace("\\", "/"))))
                    continue
                elif "/" in rel and getattr(pr, "engine", "") in ("ARTEMIS", "WOLF"):
                    continue          # gambar dari dalam arsip .pfs/.wolf: ditulis ke arsip saat Inject, bukan berkas lepas
                elif "/" in rel:
                    tujuan = os.path.join(root, rel)
                    os.makedirs(os.path.dirname(tujuan), exist_ok=True)
                    pr.catat_baru(tujuan)
                else:
                    masalah.append((rel, "tidak ada berkas bernama itu di game; taruh dengan jalur lengkap, mis. gambar/data/bgimage/" + f))
                    continue
            if os.path.exists(tujuan):
                pr.cadangkan(tujuan)
            pakai, cat = bersihkan_gambar(sp, tmp)
            if cat == "nopil":
                tanpa_pil = True
            elif cat:
                print(f"  [Gambar] {rel}: {cat}")
            if not tanpa_pil and f.lower().endswith((".png", ".jpg", ".jpeg", ".webp")):
                asli_p = pr._dest(tujuan)
                ukuran_asli = ukuran_gambar(asli_p if os.path.isfile(asli_p) else tujuan) if os.path.exists(tujuan) else None
                pakai, cat2 = samakan_ukuran(pakai, tmp, ukuran_asli, SET.get("gambar_ukuran", "pad"))
                if cat2:
                    print(f"  [Gambar] {rel}: {cat2}")
            shutil.copy2(pakai, tujuan)
            n += 1
    shutil.rmtree(tmp, ignore_errors=True)
    if tanpa_pil and any(f.lower().endswith(".png") for _, _, fs in os.walk(sumber) for f in fs):
        print("  (Pillow belum terpasang, PNG disalin apa adanya. Untuk pemeriksaan format otomatis: pip install pillow)")
    return n, masalah


# ---------- video pengganti: disamakan format & resolusinya dengan video asli ----------
EKS_VIDEO_GANTI = (".mp4", ".webm", ".ogv", ".mkv", ".mov", ".avi", ".m4v", ".wmv", ".mpg", ".mpeg", ".flv", ".3gp")
EKS_VIDEO_GAME = (".mp4", ".webm", ".ogv", ".m4v", ".mov", ".avi", ".wmv", ".mpg", ".mpeg")


def info_video(path, ffmpeg):
    """-> {"w", "h", "vkodek", "akodek", "durasi"} dari keluaran 'ffmpeg -i', atau None bila bukan video."""
    r = subprocess.run([ffmpeg, "-hide_banner", "-i", path], capture_output=True, text=True, errors="replace")
    t = r.stderr or ""
    mv = re.search(r"Stream #\S+.*?: Video: (\w+)[^\n]*?, (\d{2,5})x(\d{2,5})", t)
    if not mv:
        return None
    ma = re.search(r"Stream #\S+.*?: Audio: (\w+)", t)
    md = re.search(r"Duration:\s*(\d+):(\d+):([\d.]+)", t)
    return {"w": int(mv.group(2)), "h": int(mv.group(3)), "vkodek": mv.group(1).lower(),
            "akodek": ma.group(1).lower() if ma else None,
            "durasi": int(md.group(1)) * 3600 + int(md.group(2)) * 60 + float(md.group(3)) if md else 0}


def _cari_video_asli(rel, root, indeks):
    """Video di game yang akan diganti oleh berkas pengganti `rel` (nama sama, ekstensi video apa pun).
    -> ([path tujuan], pesan_masalah|None)"""
    stem = os.path.splitext(os.path.basename(rel))[0].lower()
    folder_rel = os.path.dirname(rel)
    if folder_rel:                                     # jalur lengkap: cari di folder itu saja
        cur = root
        for bagian in folder_rel.split("/"):
            cur = ci(cur, bagian) if cur else None
        if cur and os.path.isdir(cur):
            cocok = [os.path.join(cur, f) for f in sorted(os.listdir(cur))
                     if os.path.splitext(f)[0].lower() == stem and f.lower().endswith(EKS_VIDEO_GAME)]
            if cocok:
                return cocok, None
    cocok = [p for nama, ps in indeks.items() if os.path.splitext(nama)[0] == stem and nama.endswith(EKS_VIDEO_GAME)
             for p in ps]
    per_folder = {}
    for p in cocok:
        per_folder.setdefault(os.path.dirname(p), []).append(p)
    if len(per_folder) == 1:
        return sorted(cocok), None
    if len(per_folder) > 1:
        contoh = os.path.relpath(sorted(per_folder)[0], root).replace("\\", "/")
        return [], f"ada video bernama sama di {len(per_folder)} folder game; taruh dengan jalur lengkap, mis. gambar/{contoh}/{os.path.basename(rel)}"
    return [], None


_ENKODER = {}


def ada_enkoder(ffmpeg, nama):
    """True bila ffmpeg ini punya enkoder `nama` (ffmpeg di aplikasi Android hanya membawa sebagian)."""
    if ffmpeg not in _ENKODER:
        try:
            r = subprocess.run([ffmpeg, "-hide_banner", "-encoders"], capture_output=True, text=True, errors="replace")
            _ENKODER[ffmpeg] = set(re.findall(r"^\s*[VAS][.\w]{5}\s+(\S+)", r.stdout or "", re.M))
        except OSError:
            _ENKODER[ffmpeg] = set()
    return nama in _ENKODER[ffmpeg]


def _perintah_video(ffmpeg, src, keluar, asli, mode):
    """Perintah ffmpeg untuk membuat video berformat & beresolusi seperti `asli` (dict info_video)."""
    w, h = asli["w"] - asli["w"] % 2, asli["h"] - asli["h"] % 2
    if mode == "crop":
        vf = f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h}"
    elif mode == "resize":
        vf = f"scale={w}:{h}"
    elif mode == "mati":
        vf = "scale=trunc(iw/2)*2:trunc(ih/2)*2"
    else:                                              # pad / otomatis: utuh di tengah, sisanya hitam
        vf = f"scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:black"
    ekst = os.path.splitext(keluar)[1].lower()
    if ekst == ".webm":
        if asli["vkodek"] == "vp9" and ada_enkoder(ffmpeg, "libvpx-vp9"):
            kv = ["-c:v", "libvpx-vp9", "-crf", "32", "-b:v", "0", "-row-mt", "1", "-deadline", "good", "-cpu-used", "4"]
        else:
            kv = ["-c:v", "libvpx", "-crf", "10", "-b:v", "2M", "-deadline", "good", "-cpu-used", "4"]
        ka = ["-c:a", "libopus", "-b:a", "128k"] if asli["akodek"] == "opus" else ["-c:a", "libvorbis", "-q:a", "5"]
    elif ekst == ".ogv":
        kv, ka = ["-c:v", "libtheora", "-q:v", "7"], ["-c:a", "libvorbis", "-q:a", "5"]
    elif ekst in (".mp4", ".m4v", ".mov"):
        kv = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p", "-movflags", "+faststart"]
        ka = ["-c:a", "aac", "-b:a", "160k"]
    else:                                              # avi/wmv/mpg: biarkan ffmpeg memilih kodek bawaan wadahnya
        kv, ka = ["-q:v", "3"], []
    cmd = [ffmpeg, "-y", "-v", "error", "-i", src, "-map", "0:v:0", "-vf", vf + ",setsar=1", "-pix_fmt", "yuv420p"] + kv
    cmd += (["-map", "0:a:0?"] + ka) if asli["akodek"] else ["-an"]
    return cmd + [keluar]


def pasang_video(pr, sp, rel, root, indeks):
    """Video pengganti dari _kerja/<game>/gambar/: setiap video asli bernama sama (mis. Opening.webm DAN Opening.mp4)
    diganti dengan versi yang format, kodek, dan resolusinya disamakan dengan aslinya. -> (jumlah, [(rel, masalah)])"""
    tujuan, msl = _cari_video_asli(rel, root, indeks)
    if msl:
        return 0, [(rel, msl)]
    if not tujuan:
        if "/" in rel and rel.lower().endswith(EKS_VIDEO_GAME):  # video baru (tidak ada di game): disalin apa adanya
            t = os.path.join(root, *rel.split("/"))
            os.makedirs(os.path.dirname(t), exist_ok=True)
            pr.catat_baru(t)
            shutil.copy2(sp, t)
            return 1, []
        return 0, [(rel, "tidak ada video bernama itu di game; taruh dengan jalur lengkap, mis. gambar/movies/" + os.path.basename(rel))]
    import hashlib
    ffmpeg = shutil.which("ffmpeg")
    mode = SET.get("gambar_ukuran", "pad")
    cache = os.path.join(pr.kerja, "video")
    os.makedirs(cache, exist_ok=True)
    st = os.stat(sp)
    n, out = 0, []
    for t in tujuan:
        rel_t = os.path.relpath(t, root).replace("\\", "/")
        asli_p = pr._dest(t)
        asli_p = asli_p if os.path.isfile(asli_p) else t
        ekst = os.path.splitext(t)[1].lower()
        if not ffmpeg:
            if ekst == os.path.splitext(sp)[1].lower():
                pr.cadangkan(t)
                shutil.copy2(sp, t)
                n += 1
                print(f"  [Video] {rel_t}: ffmpeg tidak ada, disalin apa adanya (resolusi tidak disamakan).")
            else:
                out.append((rel, f"butuh ffmpeg untuk mengubahnya jadi {ekst} ({rel_t})"))
            continue
        asli = info_video(asli_p, ffmpeg)
        baru = info_video(sp, ffmpeg)
        if not baru:
            out.append((rel, "bukan video yang bisa dibaca ffmpeg"))
            break
        if not asli:
            out.append((rel, f"video asli {rel_t} tidak terbaca; tidak diganti"))
            continue
        sama = (ekst == os.path.splitext(sp)[1].lower() and (baru["w"], baru["h"]) == (asli["w"], asli["h"])
                and baru["vkodek"] == asli["vkodek"] and (baru["akodek"] is None) == (asli["akodek"] is None))
        if sama:
            hasil = sp
        else:
            kunci = hashlib.sha1(f"{os.path.abspath(sp)}|{st.st_size}|{st.st_mtime_ns}|{ekst}|{asli['w']}x{asli['h']}|"
                                 f"{asli['vkodek']}|{asli['akodek']}|{mode}".encode()).hexdigest()[:16]
            hasil = os.path.join(cache, kunci + ekst)
            if not os.path.exists(hasil):
                print(f"  [Video] {rel_t}: mengubah {os.path.basename(sp)} ({baru['w']}x{baru['h']} {baru['vkodek']}) "
                      f"-> {asli['w']}x{asli['h']} {ekst[1:]} ({asli['vkodek']}) ... ({baru['durasi']:.0f} detik video)")
                sementara = os.path.join(cache, kunci + ".oct_tmp" + ekst)
                t0 = time.time()
                try:
                    r = subprocess.run(_perintah_video(ffmpeg, sp, sementara, asli, mode), capture_output=True, text=True,
                                       errors="replace")
                except BaseException:
                    if os.path.exists(sementara):
                        os.remove(sementara)
                    raise
                if r.returncode != 0 or not os.path.exists(sementara) or not _media_utuh(sementara, {"ffmpeg": ffmpeg}):
                    if os.path.exists(sementara):
                        os.remove(sementara)
                    out.append((rel, f"gagal diubah jadi {rel_t}: " + (r.stderr or "").strip()[-100:]))
                    continue
                os.replace(sementara, hasil)
                print(f"          selesai dalam {time.time() - t0:.0f} detik ({fmt_ukuran(os.path.getsize(hasil))}).")
                if baru["w"] * asli["h"] != baru["h"] * asli["w"] and mode not in ("resize", "mati"):
                    print(f"          rasio layar berbeda dari aslinya: diberi {'potongan' if mode == 'crop' else 'bingkai hitam'} (mode {mode}).")
        pr.cadangkan(t)
        shutil.copy2(hasil, t)
        n += 1
    return n, out


# ---------- menu Gambar: pindai -> edit di kerja/ -> auto-pad -> inject ----------
EKSTENSI_GAMBAR = (".png", ".jpg", ".jpeg", ".webp", ".bmp")
FOLDER_GAMBAR_ENGINE = {
    "TYRANO": ("data/bgimage", "data/fgimage", "data/image", "data/cg", "data/scenario/image", "tyrano/images"),
    "MV": ("img",), "MZ": ("img",),
    "RGSS": ("Graphics",), "RENPY": ("images", "gui"), "KIRIKIRI": ("image", "images", "bgimage", "fgimage"),
    "GODOT": (), "UNITY": (),
}


def _gbr_dir(pr):
    d = os.path.join(pr.kerja, "gambar_edit")
    return d, os.path.join(d, "kerja"), os.path.join(d, "daftar.json")


def _nama_datar(rel):
    return rel.replace("/", "__")


def _muat_daftar_gambar(pr):
    _, _, fd = _gbr_dir(pr)
    if os.path.exists(fd):
        try:
            return baca_json(fd).get("gambar", [])
        except Exception:
            catat_galat_diam()
    return []


def pindai_gambar(pr, salin_ke_kerja=True):
    """Catat semua gambar game (jalur, ukuran asli) ke daftar.json; salin ke kerja/ dengan nama datar untuk diedit."""
    try:
        from PIL import Image
    except ImportError:
        print("  Pillow belum terpasang (Termux: pkg install python-pillow). Pemindaian butuh Pillow untuk membaca ukuran.")
        return 0
    d, kerja, fd = _gbr_dir(pr)
    os.makedirs(kerja, exist_ok=True)
    lama = {e["file"]: e for e in _muat_daftar_gambar(pr)}
    folder = FOLDER_GAMBAR_ENGINE[pr.engine] if pr.engine in FOLDER_GAMBAR_ENGINE else (".",)
    daftar = []
    for rel_f in folder:
        fa = pr.root
        for bag in ([] if rel_f == "." else rel_f.split("/")):
            fa = ci(fa, bag) if fa else None
        if not fa or not os.path.isdir(fa):
            continue
        for r, _, fs in os.walk(fa):
            for f in sorted(fs):
                if not f.lower().endswith(EKSTENSI_GAMBAR):
                    continue
                full = os.path.join(r, f)
                rel = os.path.relpath(full, pr.root).replace("\\", "/")
                try:
                    with Image.open(full) as im:
                        uk = list(im.size)
                except Exception:
                    continue
                e = lama.get(rel, {})
                daftar.append({"file": rel, "ukuran_asli": uk, "ada_teks": e.get("ada_teks"), "status": e.get("status", "belum_edit"),
                               "mtime_asli": os.path.getmtime(full), "bytes": os.path.getsize(full)})
    if not daftar:
        print("  Tidak ada gambar ditemukan di folder yang dikenali untuk engine ini.")
        return 0
    total = sum(e["bytes"] for e in daftar)
    simpan_json(fd, {"gambar": daftar})
    rata = (round(sum(e["ukuran_asli"][0] for e in daftar) / len(daftar)), round(sum(e["ukuran_asli"][1] for e in daftar) / len(daftar)))
    print(f"  {len(daftar)} gambar dipindai ({total / 1048576:.0f} MB), ukuran rata-rata {rata[0]}x{rata[1]}.")
    print(f"  Daftar: {fd}")
    salin = salin_ke_kerja
    if salin and total > 150 * 1048576:
        salin = tanya(f"Salin SEMUA ke kerja/ ({total / 1048576:.0f} MB, makan memori HP)? y = semua | n = hanya daftar (salin yang perlu dengan opsi 5)", "n").lower().startswith("y")
    n = 0
    if salin:
        for e in daftar:
            tj = os.path.join(kerja, _nama_datar(e["file"]))
            if not os.path.exists(tj):
                shutil.copy2(os.path.join(pr.root, *e["file"].split("/")), tj)
                n += 1
        print(f"  {n} gambar disalin ke {kerja}  (nama datar: data__bgimage__title.png)")
    return len(daftar)


def salin_gambar_pilihan(pr):
    daftar = _muat_daftar_gambar(pr)
    if not daftar:
        print("  Belum ada daftar. Pindai dulu (opsi 1).")
        return
    kata = tanya("Cari nama/jalur gambar (mis. title, cg01, bgimage)", "").strip().lower()
    if not kata:
        return
    _, kerja, _ = _gbr_dir(pr)
    os.makedirs(kerja, exist_ok=True)
    n = 0
    for e in daftar:
        if kata in e["file"].lower():
            tj = os.path.join(kerja, _nama_datar(e["file"]))
            if not os.path.exists(tj):
                shutil.copy2(os.path.join(pr.root, *e["file"].split("/")), tj)
                n += 1
    print(f"  {n} gambar disalin ke {kerja}.")


def auto_pad_semua(pr):
    """Gambar di kerja/ yang sudah diedit (lebih baru dari aslinya) disesuaikan ke ukuran asli lalu ditaruh di gambar/<jalur asli>,
    folder yang dipakai Inject. Yang tidak diedit diabaikan (tidak perlu disalin balik)."""
    try:
        from PIL import Image
    except ImportError:
        print("  Pillow belum terpasang (Termux: pkg install python-pillow).")
        return 0
    d, kerja, fd = _gbr_dir(pr)
    daftar = _muat_daftar_gambar(pr)
    if not daftar:
        print("  Belum ada daftar.json. Pindai dulu (opsi 1).")
        return 0
    mode = SET.get("gambar_ukuran", "pad")
    mode_pakai = "pad" if mode in ("otomatis", "mati") else mode
    n = skip = 0
    import tempfile
    tmp = tempfile.mkdtemp(prefix="pad_")
    for e in daftar:
        kp = os.path.join(kerja, _nama_datar(e["file"]))
        if not os.path.exists(kp) or os.path.getmtime(kp) <= e.get("mtime_asli", 0) + 1:
            continue
        try:
            tw, th = e["ukuran_asli"]
            tujuan = os.path.join(folder_gambar(pr), *e["file"].split("/"))
            os.makedirs(os.path.dirname(tujuan), exist_ok=True)
            with Image.open(kp) as im:
                im.load()
                jpeg = e["file"].lower().endswith((".jpg", ".jpeg"))
                if im.size == (tw, th):
                    hasil = im
                else:
                    hasil = sesuaikan_ukuran(im, tw, th, mode_pakai, jpeg=jpeg)
                if jpeg:
                    hasil.convert("RGB").save(tujuan, "JPEG", quality=95)
                elif e["file"].lower().endswith(".webp"):
                    hasil.save(tujuan, "WEBP")
                else:
                    hasil.save(tujuan, "PNG")
            e["status"] = "selesai"
            n += 1
        except Exception as ex:
            print(f"  [!] {e['file']}: {ex}")
            skip += 1
    shutil.rmtree(tmp, ignore_errors=True)
    simpan_json(fd, {"gambar": daftar})
    print(f"  Auto-{mode_pakai}: {n} gambar diedit dipakai ({skip} gagal). Hasil di {folder_gambar(pr)}  -> jalankan Inject (menu 3 / opsi 3 di sini).")
    return n


KET_GAMBAR = {
    "pad": "Mode pad: gambar dipasang utuh di tengah, sisanya bingkai transparan (tanpa melar, tanpa potong).",
    "crop": "Mode crop: gambar dibesarkan lalu dipotong di tengah agar pas.",
    "resize": "Mode resize: dipaksa ke ukuran asli (bisa melar).",
    "otomatis": "Mode otomatis: disamakan hanya bila rasio sama; selain itu hanya peringatan.",
    "mati": "Ukuran gambar tidak diubah (hanya format PNG yang diperiksa).",
}


