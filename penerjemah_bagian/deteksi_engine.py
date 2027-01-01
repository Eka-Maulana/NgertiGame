# Bagian dari penerjemah.py (deteksi_engine). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
# ==========================================================
# DETEKSI ENGINE
# ==========================================================
EXT_RGSS = {".rvdata2": "VXAce", ".rvdata": "VX", ".rxdata": "XP"}
KEMASAN = [("package.nw", "zip"), ("app.nw", "zip"), (os.path.join("resources", "app.asar"), "asar"),
           (os.path.join("resources", "app.nw"), "zip"), ("app.asar", "asar")]
ARSIP_RGSS = ["Game.rgss3a", "Game.rgss2a", "Game.rgssad"]


def cek_root(d):
    """Mengembalikan (engine, varian, root) atau None untuk folder d."""
    if not d or not os.path.isdir(d):
        return None
    data = ci(d, "data")
    if data and ci(data, "System.json"):
        js = ci(d, "js")
        mz = js and ci(js, "rmmz_core.js")
        return ("MZ" if mz else "MV"), "", d
    www = ci(d, "www")
    if www:
        r = cek_root(www)
        if r:
            return r
    # Electron/NW.js: isi app.asar yang sudah dibongkar ke folder resources/app atau app
    for rel in (("resources", "app"), ("app",)):
        p = d
        for b in rel:
            p = ci(p, b) if p else None
        if p and os.path.isdir(p):
            r = cek_root(p)
            if r:
                return r
    if gd_folder_lepas(d) or gd_cari_pck(d):
        return "GODOT", "", d
    ur = unity_root(d)
    if ur:
        return "UNITY", "", ur
    game = ci(d, "game")
    if game and os.path.isdir(game):
        ada_rpy = any(f.lower().endswith((".rpy", ".rpyc", ".rpa")) for f in os.listdir(game))
        if not ada_rpy:
            for r, ds, fs in os.walk(game):
                if r[len(game):].count(os.sep) >= 2:
                    ds[:] = []
                if any(f.lower().endswith((".rpyc", ".rpy")) for f in fs):
                    ada_rpy = True
                    break
        if ada_rpy or ci(d, "renpy"):
            return "RENPY", "", d
    if not ci(d, "tyrano"):
        try:
            isi = os.listdir(d)
        except OSError:
            isi = []
        if any(f.lower().endswith(".xp3") for f in isi) or ci(d, "startup.tjs") or kiri_exe_berisi(d):
            return "KIRIKIRI", "", d
    if data:
        try:
            ada = [x for x in os.listdir(data) if os.path.splitext(x)[1].lower() in EXT_RGSS]
        except OSError:
            ada = []
        if ada:
            cnt = Counter(os.path.splitext(x)[1].lower() for x in ada)
            return "RGSS", EXT_RGSS[cnt.most_common(1)[0][0]], d
        sc = ci(data, "scenario")
        if sc and any(x.lower().endswith(".ks") for x in os.listdir(sc)):
            return "TYRANO", "", d
    vn = vn_cek_root(d)
    if vn:
        return vn, "", d
    return None


def cari_root_paket(isi, maks=3):
    """Game di dalam kemasan bisa terbungkus satu-dua folder lagi (mis. paket/NamaGame/data/scenario)."""
    r = cek_root(isi)
    if r:
        return r
    for akar, ds, _ in os.walk(isi):
        if akar[len(isi):].count(os.sep) >= maks:
            ds[:] = []
            continue
        ds[:] = sorted(x for x in ds if not x.startswith(".") and x.lower() not in ("node_modules", "locales"))
        for x in ds:
            r = cek_root(os.path.join(akar, x))
            if r:
                return r
    return None


def cari_arsip_rgss(d):
    for n in ARSIP_RGSS:
        p = ci(d, n)
        if p:
            return p
    return None


def cari_kemasan(d):
    for rel, tipe in KEMASAN:
        p = d
        ok = True
        for bagian in rel.split(os.sep):
            p = ci(p, bagian) if p else None
            if not p:
                ok = False
                break
        if ok and os.path.isfile(p):
            return p, tipe
    p = exe_nwjs(d)
    return (p, "zipexe") if p else None


def exe_nwjs(d):
    """Game NW.js yang dikemas jadi satu .exe (zip isi game ditempel di belakang program). Zip biasa, tidak dienkripsi;
    yang dibungkus Enigma Virtual Box atau sejenisnya tidak terbaca di sini. -> path .exe atau None."""
    try:
        isi = sorted(os.listdir(d))
    except OSError:
        return None
    for f in isi:
        p = os.path.join(d, f)
        if not (f.lower().endswith(".exe") and os.path.isfile(p)) or not zipfile.is_zipfile(p):
            continue
        try:
            with zipfile.ZipFile(p) as z:
                nm = {n.lower() for n in z.namelist()}
        except (zipfile.BadZipFile, OSError, ValueError):
            continue
        if "package.json" in nm and ("index.html" in nm or "www/index.html" in nm) and "main.lua" not in nm:
            return p
    return None


def exe_enigma(d):
    """Nama .exe yang dibungkus Enigma Virtual Box (seluruh isi game di dalam satu program), atau None."""
    try:
        isi = sorted(os.listdir(d))
    except OSError:
        return None
    for f in isi:
        if f.lower().endswith(".exe"):
            try:
                with open(os.path.join(d, f), "rb") as fh:
                    kepala = fh.read(4096)
            except OSError:
                continue
            if kepala[:2] == b"MZ" and b".enigma1" in kepala:
                return f
    return None


def intip_kemasan(path, tipe):
    """Engine di dalam kemasan (package.nw / app.asar / .exe NW.js) tanpa membongkarnya: ('MV'|'MZ'|'TYRANO', '') atau None."""
    try:
        nama = [n.replace("\\", "/") for n in nama_isi_kemasan(path, tipe)]
    except Exception:
        catat_galat_diam()
        return None
    kecil = {n.lower().lstrip("/") for n in nama}
    for n in kecil:
        if n.endswith("data/system.json"):
            awal = n[:-len("data/system.json")]
            return ("MZ" if awal + "js/rmmz_core.js" in kecil else "MV"), ""
    if any(n.endswith(".ks") and "data/scenario/" in n for n in kecil) or any(n.startswith("tyrano/") or "/tyrano/" in n for n in kecil):
        return "TYRANO", ""
    return None


def cari_root_dalam(folder, maks=3):
    """Folder hasil bongkar APK: game bisa berada beberapa tingkat di bawahnya."""
    for r, ds, _ in os.walk(folder):
        if r[len(folder):].count(os.sep) >= maks:
            ds[:] = []
            continue
        ds.sort()
        for x in ds:
            h = cek_root(os.path.join(r, x))
            if h:
                return h
    return None


def deteksi_game(folder):
    """-> dict(engine, varian, root, kemasan) atau None. Tidak mengubah apa pun."""
    r = cek_root(folder)
    if not r and os.path.isfile(os.path.join(folder, APK_INFO)):
        r = cari_root_dalam(folder)
    if not r and os.path.isdir(folder):                       # paket macOS: Game.app/Contents/Resources
        for x in sorted(os.listdir(folder)):
            isi = os.path.join(folder, x, "Contents", "Resources")
            r = cek_root(isi) if x.lower().endswith(".app") and os.path.isdir(isi) else None
            if r:
                break
    if r:
        return {"engine": r[0], "varian": r[1], "root": r[2], "kemasan": None, "bayangan": cari_kemasan(folder)}
    ar = cari_arsip_rgss(folder)
    if ar:
        return {"engine": "RGSS", "varian": "ARSIP", "root": folder, "kemasan": (ar, "rgss")}
    k = cari_kemasan(folder)
    if k:
        # sudah pernah dibongkar (Ambil teks): engine aslinya diketahui dari hasil bongkaran di _kerja/<game>/paket.
        # Dulu tetap "?" sehingga Buat APK / Porting / Uji main tidak ditawarkan walau terjemahan jalan.
        r = paket_terbongkar(folder, k)
        if r:
            return {"engine": r[0], "varian": r[1], "root": r[2], "kemasan": k}
        return {"engine": "?", "varian": "KEMASAN", "root": folder, "kemasan": k}
    return None


def paket_terbongkar(folder, k=None):
    """(engine, varian, root) dari hasil bongkaran kemasan package.nw / app.asar yang sudah lengkap, atau None."""
    k = k or cari_kemasan(folder)
    if not k or k[1] not in ("zip", "zipexe", "asar"):
        return None
    isi = os.path.join(KERJA, aman_nama(os.path.basename(folder.rstrip("/\\"))), "paket")
    if not (os.path.isdir(isi) and os.path.exists(isi + ".lengkap")):
        return None
    return cari_root_paket(isi)


def daftar_game():
    """Game di _game/ lalu yang masih lepas di folder kerja (Termux/PC: game di samping penerjemah.py)."""
    hasil = []
    for nama, p in folder_teratas_game():
        d = deteksi_game(p)
        if d:
            hasil.append((nama, p, d))
    return hasil


def siapkan_game(folder):
    """Buka kemasan/arsip bila perlu (arsip aslinya dicadangkan lebih dulu). Mengembalikan Proyek siap pakai."""
    pr = Proyek(folder)
    d = deteksi_game(folder)
    if not d:
        kunci = berkas_acak(folder)[:5] if os.path.isdir(folder) else []
        tambah = (" File " + ", ".join(kunci) + " terkunci: isinya acak seluruhnya (dienkripsi pembuat game), jadi engine dan teksnya "
                  "tidak bisa dibaca. NgertiGame tidak membuka enkripsi buatan pembuat game; file itu dibiarkan apa adanya.") if kunci else ""
        potong = berkas_terpotong(folder)[:5] if os.path.isdir(folder) else []
        if potong:
            raise RuntimeError("File game tidak lengkap, jadi game ini belum bisa dibaca. " + "; ".join(
                f"{rel} {_ket_terpotong(ada, mau)}" for rel, ada, mau in potong) + ". Salin ulang file itu dari sumbernya, lalu coba lagi.")
        raise RuntimeError("Engine game tidak dikenali (bukan RPG Maker / Tyrano / Ren'Py / KiriKiri / Godot / Unity / "
                           "NScripter / Artemis / BGI / WillPlus / Siglus / CatSystem2 / Yu-Ris / FVP / Circus / Silky / QLIE / Majiro / Softpal / AGE / Escu:de / Itufuru / EntisGLS / NeXAS / HexenHaus / RPG Maker 2000/2003 / Wolf RPG / Twine / Unreal / GameMaker)." + tambah)
    pr.bayangan = d.get("bayangan")     # kemasan (app.asar / package.nw) yang berdampingan dengan folder hasil bongkaran
    pr.kemasan = None
    pr.hasil_bukaan = None
    if d["kemasan"]:
        path, tipe = d["kemasan"]
        if tipe == "rgss":
            # arsip dibongkar ke folder game; arsip asli dicadangkan lalu dipindah agar game memakai file lepas
            print(f"Arsip RGSS ditemukan: {os.path.basename(path)}")
            pr.cadangkan(path)
            n = buka_rgss_arsip(path, folder)
            print(f"  {n} file dibongkar ke folder game.")
            os.replace(path, path + ".dibongkar")   # game kini memakai file lepas; asli juga ada di _asli/
            print(f"  Arsip asli dipindah jadi {os.path.basename(path)}.dibongkar (salinan juga ada di _asli).")
        else:
            isi = os.path.join(pr.kerja, "paket")
            tanda = isi + ".lengkap"             # dibuat hanya bila pembongkaran selesai utuh (di luar folder paket)
            if os.path.isdir(isi) and not os.path.exists(tanda) and not cari_root_paket(isi):
                print("Hasil bongkar kemasan sebelumnya tidak lengkap (mungkin dihentikan di tengah jalan). Dibongkar ulang...")
                shutil.rmtree(isi, ignore_errors=True)
            if not os.path.isdir(isi):
                print(f"Membuka kemasan {os.path.basename(path)} ... (jangan dihentikan sampai selesai)")
                pr.cadangkan(path)
                sementara = isi + ".sementara"
                shutil.rmtree(sementara, ignore_errors=True)
                os.makedirs(sementara, exist_ok=True)
                (buka_asar if tipe == "asar" else buka_zip)(path, sementara)
                os.replace(sementara, isi)
                with open(tanda, "w", encoding="utf-8") as f:
                    f.write(os.path.basename(path) + "\nnama-v2")
            elif tipe in ("zip", "zipexe"):
                rapikan_nama_paket(pr, path, isi)
            pr.kemasan = (path, tipe, isi)
            d = cari_root_paket(isi)
            if not d:
                try:
                    atas = sorted(x for x in os.listdir(isi) if not x.startswith("."))
                except OSError:
                    atas = []
                raise RuntimeError(
                    f"Isi kemasan {os.path.basename(path)} tidak dikenali sebagai game yang didukung. Isinya: "
                    + (", ".join(atas[:8]) + (", ..." if len(atas) > 8 else "") if atas else "(kosong)")
                    + f". Bila tadi pembongkaran dihentikan, hapus folder {isi} lalu coba lagi.")
            d = {"engine": d[0], "varian": d[1], "root": d[2]}
        d2 = cek_root(folder) if tipe == "rgss" else None
        if d2:
            d = {"engine": d2[0], "varian": d2[1], "root": d2[2]}
    pr.engine, pr.varian, pr.root = d["engine"], d["varian"], d["root"]
    return pr


def rapikan_nama_paket(pr, path, isi):
    """Sekali per bongkaran: nama file Jepang yang dulu terbongkar jadi huruf acak dibetulkan (dari kemasan asli)."""
    tanda = isi + ".lengkap"
    try:
        with open(tanda, encoding="utf-8") as f:
            if "nama-v2" in f.read():
                return 0
    except OSError:
        return 0
    asli = pr._dest(path)
    n = perbaiki_nama_paket(asli if os.path.isfile(asli) else path, isi)
    if n:
        print(f"  {n} file berhuruf Jepang di hasil bongkaran kemasan dibetulkan namanya.")
    with open(tanda, "a", encoding="utf-8") as f:
        f.write("\nnama-v2")
    return n


def pakai_paket_kerja(pr, d):
    """Game terkemas (package.nw / app.asar): isi game ada di hasil bongkaran _kerja/<game>/paket, bukan di folder
    game PC (yang cuma berisi exe, locales, resources, dll.). Pakai hasil bongkaran itu sebagai akar bila sudah lengkap.
    -> True bila akar diganti ke hasil bongkaran, None bila kemasan belum dibongkar, False bila bukan game terkemas."""
    k = (d or {}).get("kemasan")
    if not k or k[1] not in ("zip", "zipexe", "asar"):
        return False
    isi = os.path.join(pr.kerja, "paket")
    if not (os.path.isdir(isi) and os.path.exists(isi + ".lengkap")):
        return None
    r = cari_root_paket(isi)
    if not r:
        return None
    if k[1] in ("zip", "zipexe"):
        rapikan_nama_paket(pr, k[0], isi)
    pr.engine, pr.varian, pr.root = r[0], r[1], r[2]
    pr.kemasan = (k[0], k[1], isi)
    return True


def selesai_inject_kemasan(pr):
    """Jika game dari kemasan, bungkus ulang ke package.nw / app.asar."""
    if not pr.kemasan:
        return
    path, tipe, isi = pr.kemasan
    bungkus_kemasan(isi, path, tipe)
    print(f"Kemasan dibungkus ulang: {os.path.basename(path)} (asli aman di _asli/)")


