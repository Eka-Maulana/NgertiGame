# Bagian dari penerjemah.py (penyimpanan). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
# ==========================================================
# PENYIMPANAN: cek ruang sebelum proses besar, pembersih cache, kelola proyek selesai/terbengkalai
# ==========================================================
def ukuran_folder(path):
    total = 0
    for r, _, fs in os.walk(path):
        for f in fs:
            try:
                total += os.lstat(os.path.join(r, f)).st_size
            except OSError:
                pass
    return total


def dir_cepat(bawaan, perlu=0):
    """Folder kerja sementara di penyimpanan internal aplikasi (cacheDir Android, tanpa lapisan FUSE) bila ada
    dan cukup ruang (perlu x 1,3 + 300 MB); selain itu `bawaan`. Hasil akhir selalu dipindah dengan shutil.move."""
    akar = os.environ.get("NGERTI_CACHE")
    if not akar or not SET.get("area_kerja_internal", True):
        return bawaan
    try:
        bebas = ruang_bebas(akar)
        if bebas is None or bebas < int(perlu * 1.3) + 300 * 1048576:
            return bawaan
        h = hashlib.md5(os.path.abspath(bawaan).encode("utf-8")).hexdigest()[:8]
        d = os.path.join(akar, "ngerti_kerja", f"{os.path.basename(bawaan.rstrip(os.sep)) or 'x'}_{h}")
        os.makedirs(d, exist_ok=True)
        return d
    except OSError:
        return bawaan

def ruang_bebas(path=None):
    p = path or ROOT
    while p and not os.path.exists(p):
        p = os.path.dirname(p)
    try:
        return shutil.disk_usage(p or ROOT).free
    except OSError:
        return None


_EKS_ARSIP = (".xp3", ".rpa", ".rgssad", ".rgss2a", ".rgss3a", ".pck", ".asar", ".nw", ".arc", ".pak", ".dat", ".npa", ".pfs")


def _ukuran_arsip_game(folder, batas=4000):
    """Jumlah ukuran file kemasan/arsip di folder game (untuk cek ruang sebelum ekstrak)."""
    total, n = 0, 0
    for r, ds, fs in os.walk(folder):
        ds[:] = [d for d in ds if not d.startswith(".")]
        for f in fs:
            n += 1
            if n > batas:
                return total
            if f.lower().endswith(_EKS_ARSIP):
                try:
                    total += os.path.getsize(os.path.join(r, f))
                except OSError:
                    pass
    return total


def cek_ruang(path, ukuran_input, faktor, aksi):
    """Pre-flight: ruang kosong minimal faktor x ukuran masukan (ekstrak arsip 2.5x, kemas APK 2.2x).
    Kurang -> proses tidak dimulai (False). Di bawah batas_ruang_kosong_gb -> hanya peringatan."""
    bebas = ruang_bebas(path)
    if bebas is None:
        return True
    butuh = int(ukuran_input * faktor)
    if bebas < butuh:
        print(f"[ERROR] Ruang penyimpanan tidak cukup untuk {aksi}: butuh ±{fmt_ukuran(butuh)}, tersedia "
              f"{fmt_ukuran(bebas)}. Kosongkan ruang (Pengaturan › Kelola proyek › Bersihkan file sementara) lalu ulangi.")
        return False
    batas = float(SET.get("batas_ruang_kosong_gb", 2.0) or 0) * (1 << 30)
    if bebas - butuh < batas:
        print(f"  [!] Sisa ruang setelah {aksi} tinggal ±{fmt_ukuran(max(0, bebas - butuh))} "
              f"(di bawah batas {SET.get('batas_ruang_kosong_gb', 2.0)} GB). Proses tetap dijalankan.")
    return True


_SEMENTARA_EKOR = (".tmp", ".sementara", "_unsigned.apk", "_aligned.apk", ".idsig")


def _bak(nama):
    return nama.endswith(".bak") or nama == "teks.bak"


def cadangan_bak_proyek(k):
    """Cadangan .bak satu folder kerja game -> (daftar [(path, ukuran, mtime)], hari sejak game terakhir dipakai).
    Cadangan: folder teks.bak (teks sebelum Ambil teks ulang) dan berkas *.bak (ringkasan.txt.bak, tinjau .bak, ...).
    'Terakhir dipakai' dihitung dari berkas lain (bukan cadangan), jadi cadangan yang baru dibuat tidak membuat game
    tampak baru dipakai."""
    out, terakhir = [], 0.0
    if not os.path.isdir(k):
        return out, 0
    for r, ds, fs in os.walk(k):
        for d in [d for d in ds if _bak(d)]:
            p = os.path.join(r, d)
            try:
                out.append((p, ukuran_folder(p), os.path.getmtime(p)))
            except OSError:
                pass
        ds[:] = [d for d in ds if not _bak(d)]
        for f in fs:
            p = os.path.join(r, f)
            try:
                st = os.stat(p)
            except OSError:
                continue
            if _bak(f):
                out.append((p, st.st_size, st.st_mtime))
            elif not f.endswith(_SEMENTARA_EKOR):
                terakhir = max(terakhir, st.st_mtime)
    hari = int((time.time() - terakhir) / 86400) if terakhir else 0
    return out, hari


def bak_lama(k, hari=None):
    """Cadangan .bak game yang sudah `hari` (bawaan: pengaturan bak_lama_hari) tidak dipakai, dan cadangannya pun
    setua itu. -> [(path, ukuran)]"""
    hari = int(hari if hari is not None else SET.get("bak_lama_hari", 14) or 14)
    daftar, umur = cadangan_bak_proyek(k)
    if umur < hari:
        return []
    batas = time.time() - hari * 86400
    return [(p, b) for p, b, mt in daftar if mt <= batas]


def bersihkan_cache(mode="aman", nama=None):
    """mode 'aman': file sementara (*.tmp, APK belum bertanda, folder _kemas) + riwayat Inject lebih dari riwayat_maks.
    Kedua mode juga menghapus cadangan .bak (teks.bak, *.bak) dari game yang sudah bak_lama_hari tidak dipakai.
    mode 'menyeluruh': + cache yang bisa dibuat ulang (hasil kompres media, skrip XP3/RPA yang dibongkar, cache
    pratinjau). Teks terjemahan (teks/), kamus, istilah, ringkasan & cadangan _asli TIDAK pernah dihapus.
    -> {"dibebaskan": byte, "berkas": n}"""
    dibebaskan, n = 0, 0

    def buang(p):
        nonlocal dibebaskan, n
        try:
            if os.path.isdir(p) and not os.path.islink(p):
                uk = ukuran_folder(p)
                shutil.rmtree(p)
            else:
                uk = os.lstat(p).st_size
                os.remove(p)
            dibebaskan += uk
            n += 1
        except OSError:
            pass
    akar = [os.path.join(KERJA, aman_nama(nama))] if nama else (
        [os.path.join(KERJA, d) for d in os.listdir(KERJA)] if os.path.isdir(KERJA) else [])
    for r0 in [KERJA, DIR_APK_HASIL] + akar:
        if not os.path.isdir(r0):
            continue
        for r, ds, fs in os.walk(r0):
            for f in fs:
                if f.endswith(_SEMENTARA_EKOR):
                    buang(os.path.join(r, f))
            if r == r0:
                break
    if not nama:
        for d in (os.path.join(os.environ.get("NGERTI_CACHE") or "", "ngerti_kerja"), os.path.join(DIR_APK_HASIL, "_sementara")):
            if os.environ.get("NGERTI_CACHE") or d.startswith(DIR_APK_HASIL):
                if os.path.isdir(d):
                    buang(d)
    maks = max(1, int(SET.get("riwayat_maks", 5) or 5))
    for k in akar:
        if not os.path.isdir(k):
            continue
        for sub in ("_kemas", "_apk_web", "_sementara"):
            if os.path.isdir(os.path.join(k, sub)):
                buang(os.path.join(k, sub))
        for r, ds, fs in os.walk(k):
            ds[:] = [d for d in ds if d not in ("teks", "riwayat")]
            for f in fs:
                if f.endswith(_SEMENTARA_EKOR):
                    buang(os.path.join(r, f))
        if SET.get("hapus_bak_lama", True):
            for p, _b in bak_lama(k):                  # cadangan .bak game yang lama tidak dipakai
                buang(p)
        rw = os.path.join(k, "riwayat")
        if os.path.isdir(rw):
            titik = sorted((os.path.join(rw, d) for d in os.listdir(rw)), key=lambda p: os.path.getmtime(p), reverse=True)
            for p in titik[maks:]:
                buang(p)
        if mode == "menyeluruh":
            for sub in ("kompres", "xp3", "rpa", "_pratinjau", "_uji_main", "_cache", "_cache_unity"):
                if os.path.isdir(os.path.join(k, sub)):
                    buang(os.path.join(k, sub))
    print(f"Pembersihan {mode}: {n} berkas/folder dihapus, {fmt_ukuran(dibebaskan)} dibebaskan.")
    return {"dibebaskan": dibebaskan, "berkas": n, "teks": fmt_ukuran(dibebaskan)}


def _progres_kerja(kerja):
    total = selesai = 0
    teks = os.path.join(kerja, "teks")
    for r, _, fs in os.walk(teks):
        for f in fs:
            if not f.endswith(".json") or f.startswith("00_"):
                continue
            try:
                d = baca_json(os.path.join(r, f))
            except Exception:
                continue
            for e in (d.get("entries") if isinstance(d, dict) else d) or []:
                if isinstance(e, dict) and "original" in e:
                    total += 1
                    selesai += 1 if (e.get("translation") or "").strip() else 0
    return total, selesai


def daftar_proyek_kelola(hari_terbengkalai=None):
    """Semua proyek di _kerja/: ukuran kerja & cadangan, terakhir disentuh, progres, status
    ('selesai' = 100% & sudah di-inject, 'terbengkalai' = lebih dari N hari tidak disentuh dengan progres < 10%)."""
    hari = int(hari_terbengkalai or SET.get("auto_arsip_proyek_hari", 30) or 30)
    out = []
    if not os.path.isdir(KERJA):
        return out
    for d in sorted(os.listdir(KERJA)):
        k = os.path.join(KERJA, d)
        if d.startswith(("_", ".")) or not os.path.isdir(os.path.join(k, "teks")):
            continue
        terakhir = 0
        for r, _, fs in os.walk(k):
            for f in fs:
                try:
                    terakhir = max(terakhir, os.path.getmtime(os.path.join(r, f)))
                except OSError:
                    pass
        total, selesai = _progres_kerja(k)
        persen = round(100 * selesai / total) if total else 0
        asli = os.path.join(ASLI, d)
        sudah_inject = os.path.isdir(asli) and any(True for _ in os.scandir(asli))
        umur = (time.time() - terakhir) / 86400 if terakhir else 0
        status = ("selesai" if persen >= 100 and sudah_inject else
                  "terbengkalai" if umur > hari and persen < 10 else "aktif")
        out.append({"nama": d, "kerja": ukuran_folder(k), "asli": ukuran_folder(asli) if os.path.isdir(asli) else 0,
                    "terakhir": int(terakhir), "hari": int(umur), "total": total, "selesai": selesai,
                    "persen": persen, "sudah_inject": sudah_inject, "status": status})
    return out


def hapus_proyek(nama, hapus_cadangan=False):
    """Hapus folder kerja satu proyek. Cadangan file asli (_asli/) hanya ikut dihapus bila diminta: tanpa cadangan,
    game yang sudah di-inject tidak bisa dipulihkan ke aslinya lagi."""
    d = aman_nama(nama)
    if not d or d in (".", "..") or "/" in d or "\\" in d:
        raise ValueError("nama proyek tidak sah")
    dibebaskan = 0
    for p in [os.path.join(KERJA, d)] + ([os.path.join(ASLI, d)] if hapus_cadangan else []):
        if os.path.isdir(p):
            dibebaskan += ukuran_folder(p)
            shutil.rmtree(p, ignore_errors=True)
    print(f"Proyek {nama} dihapus ({fmt_ukuran(dibebaskan)} dibebaskan)" +
          ("" if hapus_cadangan else "; cadangan file asli tetap disimpan."))
    return {"dibebaskan": dibebaskan, "teks": fmt_ukuran(dibebaskan)}


