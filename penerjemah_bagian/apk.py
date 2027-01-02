# Bagian dari penerjemah.py (apk). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
# ==========================================================
# APK: cek -> bongkar -> (ekstrak, terjemah, inject seperti biasa) -> kemas ulang + tanda tangan
# Didukung: semua engine program ini yang datanya ada di dalam APK (MV/MZ, XP/VX/Ace, Tyrano, Ren'Py, KiriKiri,
# Godot, Unity), termasuk APK pecahan (.apks/.xapk/.apkm) dan OBB. Unreal/Cocos/Flutter/native: tidak.
# ==========================================================
APK_INFO = "apk_info.json"
EKS_APK = (".apk", ".xapk", ".apks", ".apkm")
DIR_APK_HASIL = os.path.join(ROOT, "_apk_hasil")
DIR_KUNCI = os.path.join(ROOT, "_kunci")
KUNCI_PASS = "penerjemah"
MESIN_LAIN = [("libUE4.so", "Unreal Engine"), ("libUnreal.so", "Unreal Engine"), ("libcocos2d", "Cocos2d-x"),
              ("libcocos", "Cocos Creator"), ("libflutter.so", "Flutter"), ("libgdx.so", "libGDX"),
              ("libmonogame", "MonoGame"), ("libyoyo.so", "GameMaker"), ("libGameMaker", "GameMaker"),
              ("libsdl2", "SDL (native)"), ("libdefold", "Defold"), ("libcorona.so", "Solar2D/Corona")]


def apk_wadah(path):
    """-> [(nama_dalam, ZipFile, jenis)] semua APK/OBB di dalam berkas (APK tunggal atau bundel pecahan)."""
    z = _zip_nama_android(zipfile.ZipFile(path))
    nama = set(z.namelist())
    if "AndroidManifest.xml" in nama:
        return [("", z, "apk")] + _obb_di_aset("", z)
    out = []
    ada_pecahan = any(n.lower().startswith("splits/") for n in nama)
    for n in sorted(nama):
        low = n.lower()
        if low.endswith(".apk"):
            if ada_pecahan and low.split("/")[0] in ("standalones", "instant", "system"):
                continue                               # .apks bundletool: APK utuh untuk Android lama, isinya sama dengan splits/
            zd = _zip_dalam(z, n)
            out.append((n, zd, "apk"))
            out += _obb_di_aset(n, zd)
        elif low.endswith(".obb"):
            out.append((n, None, "obb"))
    return out


_RE_OBB_ASET = re.compile(r"(?i)assets/(main|patch)[\w.]*\.obb(\.png|\.jpg)?$")


def _zip_nama_android(z):
    """Android membaca nama entri sebagai UTF-8 walau alat pembuat APK-nya tidak memasang tanda UTF-8. Python membacanya
    sebagai cp437, sehingga nama Jepang/beraksen jadi huruf acak dan filenya 'hilang' setelah dikemas ulang."""
    ubah = False
    for i in z.infolist():
        if not i.flag_bits & 0x800 and not i.filename.isascii():
            try:
                i.filename = i.filename.encode("cp437").decode("utf-8")
                ubah = True
            except UnicodeError:
                pass
    if ubah:
        z.NameToInfo = {i.filename: i for i in z.filelist}
    return z


def _obb_di_aset(wn, z):
    """Unreal 'Package game data inside APK': seluruh isi OBB ada di assets/main.obb.png (zip di dalam APK).
    -> [("<apk>!/assets/main.obb.png", ZipFile, "obb")]"""
    out = []
    for n in z.namelist():
        if _RE_OBB_ASET.match(n):
            try:
                out.append((wn + "!/" + n, _zip_dalam(z, n), "obb"))
            except zipfile.BadZipFile:
                catat_galat_diam()
    return out


class _Potongan(io.RawIOBase):
    """Jendela baca-saja ke sebagian file (entri STORED di dalam zip) tanpa menyalinnya ke memori."""
    def __init__(self, path, awal, ukuran):
        self.f, self.a, self.n, self.p = open(path, "rb"), awal, ukuran, 0

    def readable(self):
        return True

    def seekable(self):
        return True

    def seek(self, off, dari=0):
        self.p = max(0, off if dari == 0 else self.p + off if dari == 1 else self.n + off)
        return self.p

    def tell(self):
        return self.p

    def read(self, k=-1):
        if k is None or k < 0:
            k = self.n - self.p
        k = max(0, min(k, self.n - self.p))
        self.f.seek(self.a + self.p)
        b = self.f.read(k)
        self.p += len(b)
        return b

    def readinto(self, buf):
        b = self.read(len(buf))
        buf[:len(b)] = b
        return len(b)

    def close(self):
        self.f.close()
        super().close()


def _zip_dalam(z_luar, n):
    """Buka zip (APK pecahan / OBB) yang ada di dalam zip lain. STORED: dibaca langsung dari berkas;
    terkompresi & besar: diurai sekali ke folder sementara di _kerja."""
    info = z_luar.getinfo(n)
    dasar = (z_luar.filename, 0) if isinstance(z_luar.filename, str) else (z_luar.fp.f.name, z_luar.fp.a) if isinstance(z_luar.fp, _Potongan) else None
    if info.compress_type == 0 and dasar:
        z_luar.fp.seek(info.header_offset)
        h = z_luar.fp.read(30)
        nl, el = struct.unpack("<HH", h[26:30])
        return _zip_nama_android(zipfile.ZipFile(_Potongan(dasar[0], dasar[1] + info.header_offset + 30 + nl + el, info.file_size)))
    if info.file_size < 64 << 20:
        return _zip_nama_android(zipfile.ZipFile(io.BytesIO(z_luar.read(n))))
    tmp = os.path.join(KERJA, "_apk_sementara")
    os.makedirs(tmp, exist_ok=True)
    aman = re.sub(r"[^\w.]", "_", os.path.basename(n))
    p = os.path.join(tmp, f"{info.CRC:08x}_{info.file_size}_{aman}")
    if not os.path.exists(p) or os.path.getsize(p) != info.file_size:
        with z_luar.open(n) as fi, open(p + ".tmp", "wb") as fo:
            shutil.copyfileobj(fi, fo, 1 << 20)
        os.replace(p + ".tmp", p)
    return _zip_nama_android(zipfile.ZipFile(p))


def _obb_zip(z_luar, n):
    try:
        return _zip_dalam(z_luar, n)
    except zipfile.BadZipFile:
        return None


class _PckLuar:
    """Pembaca OBB berupa PCK, dengan antarmuka open() seperti ZipFile (dipakai apk_cek)."""
    def __init__(self, z, n):
        self.z, self.n = z, n

    def open(self, _nama):
        return self.z.open(self.n)


def _obb_pck(z_luar, n):
    """OBB hasil 'APK Expansion' Godot adalah berkas PCK mentah, bukan zip."""
    try:
        with z_luar.open(n) as f:
            return f.read(4) == GD_MAGIC
    except (KeyError, zipfile.BadZipFile, OSError, zlib.error):
        return False


def apk_cek(path):
    """Halaman cek: engine apa, bisa diterjemahkan atau tidak, dan alasannya. Tidak mengubah apa pun."""
    hasil = {"berkas": os.path.basename(path), "jenis": os.path.splitext(path)[1].lower().lstrip("."),
             "engine": "?", "status": "tidak", "alasan": [], "catatan": [], "pecahan": 0, "obb": 0}
    try:
        z_luar = zipfile.ZipFile(path)
    except zipfile.BadZipFile:
        hasil["alasan"].append("Berkas bukan APK/zip yang sah (rusak atau terenkripsi).")
        return hasil
    wadah = apk_wadah(path)
    semua = []                                      # (nama_wadah, nama_entri, ZipFile)
    for n, z, jenis in wadah:
        if jenis == "obb":
            if "!/" in n:                           # Unreal: isi OBB ikut di dalam APK (assets/main.obb.png)
                semua += [(n, x, z) for x in z.namelist()]
                continue
            hasil["obb"] += 1
            oz = _obb_zip(z_luar, n)
            if oz is None and _obb_pck(z_luar, n):
                semua.append((n, "assets/" + os.path.basename(n) + ".pck", _PckLuar(z_luar, n)))
                continue
            if oz is None:
                hasil["catatan"].append(f"OBB {os.path.basename(n)} bukan zip (format khusus) -> isinya tidak bisa dibaca.")
                continue
            semua += [(n, x, oz) for x in oz.namelist()]
        else:
            if n:
                hasil["pecahan"] += 1
            semua += [(n, x, z) for x in z.namelist()]
    nama = [x for _, x, _ in semua]
    low = [x.lower() for x in nama]
    libs = [x for x in low if x.startswith("lib/") and x.endswith(".so")]

    def ada(pola):
        return [x for x in low if re.search(pola, x)]
    e, ket = "?", []
    if ada(r"(^|/)assets/x-game/") or ada(r"(^|/)assets/private\.mp3$") or any("librenpy" in x for x in libs):
        e = "RENPY"
        if ada(r"x-game/.*\.(rpyc|rpa|rpy)$") or ada(r"private\.mp3$"):
            hasil["status"] = "bisa"
        else:
            hasil["alasan"].append("Ren'Py terdeteksi, tetapi skrip (.rpyc/.rpa) tidak ditemukan di APK.")
    elif ada(r"(^|/)data/system\.json$"):
        e = "MZ" if ada(r"rmmz_core\.js$") else "MV"
        hasil["status"] = "bisa"
        if ada(r"data/.*\.json\.(rpgsave|enc)$") or ada(r"\.rpgmvp$|\.png_$"):
            ket.append("Aset gambar/audio terenkripsi (biasa di MV/MZ): tidak masalah, teks ada di data/*.json.")
    elif ada(r"data/scenario/.*\.ks$") and ada(r"(^|/)tyrano/"):
        e = "TYRANO"
        hasil["status"] = "bisa"
    elif ada(r"\.xp3$"):
        e = "KIRIKIRI"
        hasil["status"] = "bisa"
        ket.append("XP3 yang terenkripsi (umum di port resmi) baru ketahuan saat ekstrak; .ks di dalamnya akan dilewati.")
    elif ada(r"game\.rgss[23]?a?d?$") or ada(r"data/.*\.(rvdata2|rvdata|rxdata)$"):
        e = "RGSS"
        hasil["status"] = "bisa"
    elif ada(r"(^|/)assets/project\.binary$") or ada(r"(^|/)assets/.*\.pck$") or any("libgodot" in x for x in libs):
        e = "GODOT"
        enkrip = False
        for wn, x, z in semua:
            if x.lower().endswith(".pck") and x.lower().startswith("assets/"):
                try:
                    with z.open(x) as fh:
                        k = fh.read(64)
                    if k[:4] == GD_MAGIC and struct.unpack("<I", k[4:8])[0] >= 2 and struct.unpack("<I", k[20:24])[0] & 1:
                        enkrip = True
                except Exception:
                    catat_galat_diam()
        if enkrip:
            hasil["alasan"].append("Isi PCK Godot dienkripsi pembuat game: tidak bisa dibaca tanpa kunci.")
        elif ada(r"(^|/)assets/project\.binary$") or ada(r"(^|/)assets/.*\.pck$"):
            hasil["status"] = "bisa"
            ket.append("Godot: yang bisa diterjemahkan = tabel terjemahan bawaan, teks scene, resource, file dialog, "
                       "dan kalimat di skrip (.gd/.gdc yang tidak terenkripsi).")
        else:
            hasil["alasan"].append("Library Godot ada, tetapi data game (project.binary / .pck) tidak ditemukan "
                                   "(mungkin di asset pack terpisah).")
    elif ada(r"(^|/)assets/bin/data/(globalgamemanagers|data\.unity3d)") or any("libunity.so" in x for x in libs):
        e = "UNITY"
        il2cpp = any("libil2cpp.so" in x for x in libs) or bool(ada(r"global-metadata\.dat$"))
        if not ada(r"(^|/)assets/bin/data/"):
            hasil["alasan"].append("Library Unity ada, tetapi data game tidak ada di berkas ini (biasanya di OBB atau "
                                   "asset pack). Pakai .xapk/.apks lengkap yang menyertakan OBB/asset pack.")
        else:
            try:
                unitypy()
                hasil["status"] = "mungkin"
            except RuntimeError:
                hasil["status"] = "mungkin"
                ket.append("Belum terpasang UnityPy: pip install UnityPy (wajib sebelum ekstrak).")
            ket.append(("IL2CPP" if il2cpp else "Mono") + ": teks di aset (TextAsset, I2 Localization, Unity Localization, "
                       "komponen ber-typetree) bisa; teks yang ditulis langsung di kode tidak.")
            ket.append("Kepastian baru diketahui saat ekstrak (laporan jumlah teks per jenis).")
    elif ada(r"(^|/)assets/(game\.droid|data\.win)$"):
        e = "GAMEMAKER"
        hasil["status"] = "mungkin"
        ket.append("GameMaker: teks di tabel string game.droid diterjemahkan langsung. Game yang dibuat dengan YYC "
                   "(kode mesin) menyimpan teks di library .so -> tidak bisa; kepastian diketahui saat ekstrak.")
    elif ada(r"(^|/)content/paks/[^/]+\.pak$"):
        e = "UNREAL"
        hasil["status"] = "mungkin"
        ket.append("Unreal Engine: yang diterjemahkan = teks lokalisasi (.locres) dan teks di aset, di .pak maupun IoStore "
                   "(.utoc/.ucas). Hasil berupa paket patch kecil (…_OCT_P); arsip besar tidak disalin, jadi ringan di HP.")
        ket.append("Tidak bisa bila paketnya dienkripsi (AES). Kepastian baru diketahui saat ekstrak.")
    else:
        for lib, nm in MESIN_LAIN:
            if any(lib.lower() in x for x in libs):
                e = nm
                break
        if e == "?":
            hasil["alasan"].append("Engine tidak dikenali / data game tidak ada di APK (game native atau data diunduh "
                                   "saat pertama dibuka).")
        else:
            hasil["alasan"].append(f"Engine {e} belum didukung program ini.")
    hasil["engine"] = e
    hasil["catatan"] += ket
    if e == "UNITY" and not hasil["obb"] and any(
            re.search(rb'name="useObb">\s*True', z.read(x)) for _, x, z in semua if x.lower() == "assets/bin/data/settings.xml"):
        hasil["catatan"].append("Sebagian isi game ini ada di file OBB (Android/obb/<nama paket>/) yang belum ikut: teks di sana tidak terambil. "
                                "Pakai .xapk yang menyertakan OBB.")
    if not hasil["pecahan"] and _butuh_pecahan(wadah):
        hasil["catatan"].append("Ini hanya APK dasar dari game yang dibagi beberapa bagian (split APK). Android menolak memasangnya "
                                "tanpa bagian lain: pakai berkas .apks/.xapk/.apkm lengkap.")
    if hasil["pecahan"]:
        hasil["catatan"].append(f"APK pecahan ({hasil['pecahan']} bagian): hasil berupa .apks, pasang dengan aplikasi SAI "
                                "(Split APKs Installer).")
    if hasil["obb"]:
        hasil["catatan"].append(f"{hasil['obb']} file OBB ikut diproses; salin hasilnya ke Android/obb/<nama paket>/.")
    alat = alat_tanda_tangan()
    if hasil["status"] != "tidak" and (not alat["apksigner"] or not alat["keytool"]):
        hasil["catatan"].append("Untuk membuat APK hasil nanti perlu: pkg install apksigner openjdk-17 "
                                "(boleh dipasang belakangan; terjemahan tetap bisa dikerjakan).")
    return hasil


def _butuh_pecahan(wadah):
    """APK tunggal yang manifesnya meminta split APK lain (android:isSplitRequired / meta-data Play Store)."""
    apk = [z for n, z, j in wadah if j == "apk"]
    if len(apk) != 1:
        return False
    try:
        man = apk[0].read("AndroidManifest.xml")
        return axml_nilai_attr(man, 0x01010591) not in (None, 0) or "com.android.vending.splits.required" in axml_string(man)
    except (KeyError, ValueError, struct.error, IndexError):
        return False


def tampil_cek_apk(h):
    st = {"bisa": "BISA diterjemahkan", "mungkin": "KEMUNGKINAN BISA (dipastikan saat ekstrak)",
          "tidak": "TIDAK BISA diterjemahkan"}[h["status"]]
    baris = [f"Berkas  : {h['berkas']}", f"Engine  : {h['engine']}", f"Hasil   : {st}"]
    for a in h["alasan"]:
        baris.append("Alasan  : " + a)
    for c in h["catatan"]:
        baris.append("Catatan : " + c)
    UI.kotak("CEK APK", baris)


def _rel_tanpa_x(n):
    return "/".join(b[2:] if b.startswith("x-") else b for b in n.split("/"))


def apk_bongkar(path, tujuan):
    """Bongkar isi game (assets/ semua APK + isi OBB) ke folder tujuan. Peta asal setiap file disimpan di apk_info.json."""
    z_luar = zipfile.ZipFile(path)
    wadah = apk_wadah(path)
    peta, kembar, sidik, n = {}, {}, {}, 0
    os.makedirs(tujuan, exist_ok=True)
    awalan_x = False
    # patch OBB menimpa main OBB di dalam game, jadi isinya yang dipakai
    for wn, z, jenis in sorted(wadah, key=lambda w: not (w[2] == "obb" and os.path.basename(w[0]).lower().startswith("patch"))):
        if jenis == "obb" and z is None:
            z = _obb_zip(z_luar, wn)
            if z is None:
                if _obb_pck(z_luar, wn):               # Godot: seluruh OBB = satu PCK
                    rel = os.path.basename(wn)
                    with z_luar.open(wn) as src, open(os.path.join(tujuan, rel), "wb") as dst:
                        shutil.copyfileobj(src, dst, 1 << 20)
                    peta[rel] = [wn, ""]
                    n += 1
                continue
        for info in z.infolist():
            nm = info.filename
            if info.is_dir():
                continue
            if jenis == "apk" and (not nm.startswith("assets/") or any(w == wn + "!/" + nm for w, _, _ in wadah)):
                continue
            rel = nm[len("assets/"):] if nm.startswith("assets/") else nm
            if rel.split("/")[0].startswith("x-"):     # Ren'Py Android: setiap nama diberi awalan x-
                awalan_x = True
                rel = _rel_tanpa_x(rel)
            full = None if rel.startswith("/") or ".." in rel.split("/") else os.path.join(tujuan, *rel.split("/"))
            if full is None:                           # nama berbahaya (../ atau path absolut): bisa menimpa file di luar folder game
                print(f"  [!] Dilewati, nama berkas tidak aman di dalam APK: {nm[:120]}")
                continue
            if rel in peta:                            # file sama di beberapa wadah: yang pertama dipakai
                if sidik[rel] == (info.CRC, info.file_size):
                    kembar.setdefault(rel, []).append([wn, nm])        # salinan persis: ikut diganti saat Kemas APK
                continue
            sidik[rel] = (info.CRC, info.file_size)
            if rel.lower().endswith((".pak", ".ucas")) and info.file_size > (8 << 20):
                # Unreal: arsip besar tidak disalin (hemat ruang); dibaca langsung dari APK/OBB lewat rujukan
                os.makedirs(os.path.dirname(full), exist_ok=True)
                simpan_json(full + ".octref", {"wadah": wn, "nama": nm, "ukuran": info.file_size})
                peta[rel] = [wn, nm]
                n += 1
                continue
            os.makedirs(os.path.dirname(full), exist_ok=True)
            with z.open(info) as src, open(full, "wb") as dst:
                shutil.copyfileobj(src, dst, 1 << 20)
            peta[rel] = [wn, nm]
            n += 1
    info = {"apk": os.path.abspath(path), "ukuran": os.path.getsize(path), "mtime": int(os.path.getmtime(path)),
            "peta": peta, "kembar": kembar, "awalan_x": awalan_x, "dibongkar": time.strftime("%Y-%m-%d %H:%M"), "dibongkar_detik": round(time.time(), 3)}
    simpan_json(os.path.join(tujuan, APK_INFO), info, rapat=True)
    return n


PENANDA = None   # aplikasi Android: objek Java dengan buatKunci(ks, pass, alias, dname) & tandatangani(apk, ks, pass, alias, v1)


def alat_tanda_tangan():
    if PENANDA is not None:
        return {"apksigner": "(aplikasi)", "keytool": "(aplikasi)"}
    return {"apksigner": shutil.which("apksigner"), "keytool": shutil.which("keytool")}


def _kunci_apk():
    """Satu kunci tanda tangan untuk semua game (update terjemahan bisa dipasang tanpa uninstall)."""
    ks = os.path.join(DIR_KUNCI, "penerjemah.keystore")
    if os.path.exists(ks):
        return ks
    alat = alat_tanda_tangan()
    if not alat["keytool"]:
        return None
    os.makedirs(DIR_KUNCI, exist_ok=True)
    if PENANDA is not None:
        err = str(PENANDA.buatKunci(ks, KUNCI_PASS, "penerjemah", "CN=Penerjemah Game, O=Pribadi, C=ID") or "")
        if err or not os.path.exists(ks):
            print("  [!] Gagal membuat kunci:", err[:200])
            return None
        print(f"  Kunci tanda tangan dibuat: {ks} (simpan baik-baik; dipakai untuk semua update).")
        return ks
    r = subprocess.run([alat["keytool"], "-genkeypair", "-keystore", ks, "-alias", "penerjemah", "-keyalg", "RSA",
                        "-keysize", "2048", "-validity", "10000", "-storepass", KUNCI_PASS, "-keypass", KUNCI_PASS,
                        "-dname", "CN=Penerjemah Game, O=Pribadi, C=ID"], capture_output=True, text=True)
    if r.returncode != 0 or not os.path.exists(ks):
        print("  [!] Gagal membuat kunci:", (r.stderr or r.stdout).strip()[:200])
        return None
    print(f"  Kunci tanda tangan dibuat: {ks} (simpan baik-baik; dipakai untuk semua update).")
    return ks


def _zip_entri_mentah(z, info):
    """Byte data terkompresi apa adanya (tanpa dekompresi ulang)."""
    f = z.fp
    f.seek(info.header_offset)
    h = f.read(30)
    nl, el = struct.unpack("<HH", h[26:30])
    f.seek(info.header_offset + 30 + nl + el)
    return f.read(info.compress_size)


class _SalinMentah:
    """Data entri zip lama apa adanya, disalin bertahap saat ditulis (paket game 1-2 GB tidak dimuat ke memori)."""
    def __init__(self, z, info):
        self.z, self.i, self.n = z, info, info.compress_size

    def tulis(self, o):
        f = self.z.fp
        f.seek(self.i.header_offset)
        nl, el = struct.unpack("<HH", f.read(30)[26:30])
        pos, sisa = self.i.header_offset + 30 + nl + el, self.n
        while sisa:
            f.seek(pos)
            b = f.read(min(sisa, 1 << 20))
            if not b:
                raise RuntimeError(f"isi {self.i.filename} di berkas asal terpotong")
            o.write(b)
            pos += len(b)
            sisa -= len(b)


class _DeflateBerkas:
    """Berkas besar yang dikompresi langsung ke zip tujuan: hasil kompresinya tidak ditampung di memori. CRC dan ukurannya
    baru diketahui di akhir, lalu ditulis ke kepala entri."""
    def __init__(self, path):
        self.path = path

    def tulis(self, o):
        """-> (crc, ukuran asli, ukuran terkompresi)"""
        crc = uk = n = 0
        c = zlib.compressobj(6, zlib.DEFLATED, -15)
        with open(self.path, "rb") as f:
            while blok := f.read(1 << 20):
                crc = zlib.crc32(blok, crc)
                uk += len(blok)
                n += o.write(c.compress(blok))
        n += o.write(c.flush())
        return crc & 0xFFFFFFFF, uk, n


def zip_tulis_rapi(tujuan, isi):
    """Tulis zip yang sudah 'zipalign': data entri STORED rata 4 byte (.so rata 16384, dibutuhkan HP 16 KB dan juga
    memenuhi 4096 untuk HP lain).
    isi: [(nama, metode, crc, ukuran_asli, data_terkompresi, waktu_dos)] atau fungsi yang mengembalikan tuple itu
    (dibaca saat ditulis, jadi game besar tidak dimuat sekaligus ke memori)."""
    with open(tujuan, "wb") as o:
        pusat = []
        for x in isi:
            nama, metode, crc, uk, data, wkt = x() if callable(x) else x
            nb = nama.encode("utf-8")
            pos = o.tell()
            awal_data = pos + 30 + len(nb)
            ratakan = 16384 if (metode == 0 and nama.endswith(".so")) else (4 if metode == 0 else 1)
            ekstra = b""
            if ratakan > 1 and (awal_data % ratakan or ratakan > 4):       # .so: selalu ditandai agar penanda tangan menjaganya
                kurang = (ratakan - (awal_data + 6) % ratakan) % ratakan      # extra 0xD935 (penanda zipalign)
                ekstra = struct.pack("<HHH", 0xD935, 2 + kurang, ratakan) + b"\0" * kurang
            flag = 0x0800 if any(c > 127 for c in nb) else 0
            alir = isinstance(data, _DeflateBerkas)
            n_data = 0 if alir else data.n if isinstance(data, _SalinMentah) else os.path.getsize(data) if isinstance(data, str) else len(data)
            o.write(struct.pack("<IHHHHHIIIHH", 0x04034B50, 20, flag, metode, wkt[1], wkt[0], crc, n_data, uk,
                                len(nb), len(ekstra)) + nb + ekstra)
            if alir:
                crc, uk, n_data = data.tulis(o)
                akhir = o.tell()
                o.seek(pos + 14)
                o.write(struct.pack("<III", crc, n_data, uk))
                o.seek(akhir)
            elif isinstance(data, _SalinMentah):
                data.tulis(o)
            elif isinstance(data, str):                    # berkas besar (mis. game.zip): disalin bertahap, hemat memori
                with open(data, "rb") as f_in:
                    shutil.copyfileobj(f_in, o, 1 << 20)
            else:
                o.write(data)
            pusat.append((nb, metode, crc, uk, n_data, wkt, pos, flag))
        cd = o.tell()
        for nb, metode, crc, uk, cs, wkt, pos, flag in pusat:
            o.write(struct.pack("<IHHHHHHIIIHHHHHII", 0x02014B50, 20, 20, flag, metode, wkt[1], wkt[0], crc, cs, uk,
                                len(nb), 0, 0, 0, 0, 0, pos) + nb)
        akhir = o.tell()
        if akhir > 0xFFFFFFFF or len(pusat) > 0xFFFF:
            raise RuntimeError("Hasil lebih dari 4 GB / 65535 file: belum didukung.")
        o.write(struct.pack("<IHHHHIIH", 0x06054B50, 0, 0, len(pusat), len(pusat), akhir - cd, cd, 0))


def _dos_waktu(info):
    y, mo, d, h, mi, s = info.date_time
    return ((max(y, 1980) - 1980) << 9 | mo << 5 | d, h << 11 | mi << 5 | s // 2)


def _bangun_wadah(z, ganti, tambah, buang_tanda=True, kompres=None):
    """Isi zip baru dari zip lama: entri di 'ganti' {nama: bytes|path} diganti, 'tambah' {nama: bytes|path} ditambahkan.
    APK utama (manifest + classes.dex) otomatis diberi pencatat log crash/macet (lihat pasang_pencatat)."""
    ganti, tambah = dict(ganti), dict(tambah)
    try:
        pasang_pencatat(z, ganti, tambah)
    except Exception:
        catat_galat_diam()
    isi, sudah, per_eks = [], set(), {}

    def baru(n, data, metode, wkt):
        if isinstance(data, str):                            # dari berkas: tidak dimuat sekaligus ke memori
            return lambda: _entri_dari_berkas(n, data, metode, wkt)
        return _entri_baru(n, data, metode, wkt)
    for info in z.infolist():
        n = info.filename
        if info.is_dir():
            continue
        per_eks.setdefault(os.path.splitext(n)[1].lower(), set()).add(info.compress_type)
        if buang_tanda and re.match(r"META-INF/(.*\.(SF|RSA|DSA|EC)|MANIFEST\.MF)$", n, re.I):
            continue
        wkt = _dos_waktu(info)
        metode = _metode_zip_apk(n, info.compress_type if info.compress_type in (0, 8) else 8)
        if n in ganti:
            isi.append(baru(n, ganti[n], metode, wkt))
        elif kompres and n in kompres:                       # file media hasil kompres (path di cache)
            isi.append(lambda n=n, p=kompres[n], m=metode, w=wkt: _entri_dari_berkas(n, p, m, w))
        else:
            isi.append(lambda n=n, i=info, w=wkt: (n, i.compress_type, i.CRC, i.file_size, _SalinMentah(z, i), w))
        sudah.add(n)
    polos = set().union(*per_eks.values()) == {0} if per_eks else False      # OBB tanpa kompresi sama sekali
    for n, data in tambah.items():
        if n not in sudah:
            # file baru mengikuti cara game menyimpan jenis file itu: Unreal hanya membaca .pak/.utoc/.ucas tanpa kompresi
            e = os.path.splitext(n)[1].lower()
            m = 0 if polos or per_eks.get(e) == {0} or e in (".pak", ".utoc", ".ucas") else _metode_zip_apk(n, 8)
            isi.append(baru(n, data, m, (33, 0)))
    return isi


_ZIP_SIMPAN_EXT = (".so", ".arsc", ".png", ".jpg", ".jpeg", ".webp", ".gif", ".ogg", ".mp3", ".m4a", ".wav", ".opus",
                   ".mp4", ".webm", ".ogv", ".obb", ".zip", ".7z", ".rpgmvp", ".rpgmvo", ".rpgmvm", ".png_", ".ogg_",
                   ".m4a_", ".ress", ".resource", ".bundle", ".unity3d")


def _metode_zip_apk(nama, metode):
    """Aturan kompresi isi APK (Android 11+): lib/*.so & resources.arsc WAJIB tanpa kompresi (STORED, rata 4096/4)
    agar tidak 'UnsatisfiedLinkError'/gagal pasang; media yang sudah terkompresi juga STORED (lebih cepat, tidak
    membuang daya). Unity: .resS/.resource dibaca langsung dari APK (audio/video streaming, tekstur), sehingga
    build Unity sendiri menyimpannya tanpa kompresi (noCompress); asset bundle (.bundle/.unity3d) sudah terkompresi
    sendiri dan AssetBundle.LoadFromFile butuh entri STORED. Entri lain mengikuti aslinya."""
    low = nama.lower()
    if low == "resources.arsc" or (low.startswith("lib/") and low.endswith(".so")):
        return 0
    if metode == 8 and low.endswith(_ZIP_SIMPAN_EXT):
        return 0
    return metode


def verifikasi_apk(path, harus_bertanda=True):
    """Cek pasca-kemas: berkas penting ada & tidak kosong, .so/resources.arsc tidak dikompresi dan rata,
    tanda tangan (v2/v3 atau v1) ada. -> (ok, [masalah], ringkasan)."""
    masalah, catatan = [], []
    split = os.path.basename(path).lower().startswith(("split_", "config."))
    try:
        z = zipfile.ZipFile(path)
    except Exception as e:
        return False, [f"bukan zip yang valid ({e})"], ""
    with z:
        nama = {i.filename: i for i in z.infolist()}
        for wajib in ("AndroidManifest.xml",):
            if wajib not in nama or nama[wajib].file_size == 0:
                masalah.append(f"{wajib} tidak ada/kosong")
        if not split and not any(n.startswith("classes") and n.endswith(".dex") for n in nama):
            catatan.append("classes.dex tidak ada (normal untuk APK pecahan)")
        so_boleh_padat = False                       # extractNativeLibs tidak "false": .so boleh terkompresi
        try:
            so_boleh_padat = axml_nilai_attr(z.read("AndroidManifest.xml"), AXML_ATTR_EXTRACT_NATIVE) != 0
        except (KeyError, ValueError, struct.error):
            pass
        with open(path, "rb") as f:
            for i in nama.values():
                low = i.filename.lower()
                if low == "resources.arsc" or (low.startswith("lib/") and low.endswith(".so")):
                    if i.compress_type != 0:
                        if low.endswith(".so") and so_boleh_padat:
                            continue
                        masalah.append(f"{i.filename} dikompresi (harus STORED)")
                        continue
                    f.seek(i.header_offset + 26)
                    nl, el = struct.unpack("<HH", f.read(4))
                    awal = i.header_offset + 30 + nl + el
                    if awal % 4:
                        masalah.append(f"{i.filename} tidak rata 4 byte (zipalign)")
                    elif low.endswith(".so") and awal % 4096:
                        catatan.append(f"{i.filename} rata 4 byte (bukan 4096)")
        bertanda_v1 = any(re.match(r"META-INF/.*\.(RSA|DSA|EC)$", n, re.I) for n in nama)
        try:
            n16, belum16 = cek_16k_apk(z)
        except (zipfile.BadZipFile, OSError, struct.error):
            n16, belum16 = 0, []
    with open(path, "rb") as f:
        f.seek(0, 2)
        uk = f.tell()
        f.seek(max(0, uk - 65536 - 22))
        ekor = f.read()
    bertanda_v2 = False
    p = ekor.rfind(b"PK\x05\x06")
    if p >= 0:
        cd = struct.unpack_from("<I", ekor, p + 16)[0]
        with open(path, "rb") as f:
            f.seek(max(0, cd - 16))
            bertanda_v2 = f.read(16) == b"APK Sig Block 42"
    if harus_bertanda and not (bertanda_v1 or bertanda_v2):
        masalah.append("belum ditandatangani")
    ringkas = (f"{'tanda tangan v2+' if bertanda_v2 else ('tanda tangan v1' if bertanda_v1 else 'tanpa tanda tangan')}, "
               f"{len(nama)} berkas utuh, 4-byte aligned"
               + ((", siap HP 16 KB" if not belum16 else f", {len(belum16)}/{n16} pustaka belum siap HP 16 KB (Android 15+ tertentu)")
                  if n16 else "")
               + (f" (catatan: {catatan[0]})" if catatan else ""))
    return not masalah, masalah, ringkas


def _baca_byte(p):
    with open(p, "rb") as f:
        return f.read()


def _entri_baru(n, data, metode, wkt):
    crc = zlib.crc32(data) & 0xFFFFFFFF
    if metode == 8:
        c = zlib.compressobj(6, zlib.DEFLATED, -15)
        kom = c.compress(data) + c.flush()
        return (n, 8, crc, len(data), kom, wkt)
    return (n, 0, crc, len(data), data, wkt)


def _entri_berkas(n, path, wkt=(33, 0)):
    """Entri STORED dari berkas di disk tanpa memuatnya ke memori (CRC dihitung bertahap)."""
    crc = 0
    with open(path, "rb") as f:
        for blok in iter(lambda: f.read(1 << 20), b""):
            crc = zlib.crc32(blok, crc)
    return (n, 0, crc & 0xFFFFFFFF, os.path.getsize(path), path, wkt)


def _entri_dari_berkas(n, path, metode, wkt=(33, 0)):
    """Entri zip dari berkas di disk tanpa memuat berkas utuh ke memori: STORED disalin bertahap saat ditulis
    (_entri_berkas); deflate dibaca per 1 MB, dan di atas 8 MB hasilnya langsung ditulis ke zip. Video atau
    audio ratusan MB tidak lagi memakan RAM sebesar ukurannya."""
    if metode == 0:
        return _entri_berkas(n, path, wkt)
    if metode == 8 and os.path.getsize(path) > 8 << 20:
        return (n, 8, 0, 0, _DeflateBerkas(path), wkt)
    crc, c, keluar = 0, zlib.compressobj(6, zlib.DEFLATED, -15), bytearray()
    with open(path, "rb") as f:
        for blok in iter(lambda: f.read(1 << 20), b""):
            crc = zlib.crc32(blok, crc)
            keluar += c.compress(blok)
    keluar += c.flush()
    return (n, 8, crc & 0xFFFFFFFF, os.path.getsize(path), bytes(keluar), wkt)


def apk_berubah(pr, info):
    """File di folder game yang berbeda dari isi APK asli (berdasarkan salinan _asli) + file baru buatan program."""
    folder = pr.folder
    ubah = {}
    for src, dst, rel in _pasangan_asli(pr):
        if rel.split("/")[0] == "_paket" or not os.path.exists(dst) or _sama_file(src, dst):
            continue
        ubah[rel] = dst
    for p in pr.daftar_dibuat():
        if os.path.isfile(p):
            ubah[os.path.relpath(p, folder).replace(os.sep, "/")] = p
    manual = _ubah_manual(pr, info, ubah)
    if manual:
        print(f"  {len(manual)} file yang diubah langsung di folder game (tanpa Inject) ikut dikemas: "
              + ", ".join(sorted(manual)[:4]) + (" ..." if len(manual) > 4 else ""))
        ubah.update(manual)
    return ubah


def _waktu_bongkar(pr, info):
    """Detik paling akhir file hasil Bongkar APK ditulis. apk_info.json ditulis di akhir bongkar (menit dibulatkan ke bawah)."""
    if isinstance(info.get("dibongkar_detik"), (int, float)):
        return info["dibongkar_detik"] + 1
    try:
        return time.mktime(time.strptime(info["dibongkar"], "%Y-%m-%d %H:%M")) + 60
    except (KeyError, TypeError, ValueError, OverflowError):
        try:
            return os.path.getmtime(os.path.join(pr.folder, APK_INFO)) + 1
        except OSError:
            return None


def _ubah_manual(pr, info, sudah):
    """File dari APK yang isinya diubah langsung di folder game (mis. diedit sendiri), tanpa salinan _asli dari Inject.
    Hanya file yang memang berasal dari APK; file baru tidak ditambahkan (bisa sisa bongkaran arsip). Yang dicek CRC-nya
    hanya file yang ukurannya beda atau diubah sesudah dibongkar, jadi tetap ringan untuk game besar."""
    peta = info.get("peta") or {}
    batas = _waktu_bongkar(pr, info)
    calon = []
    for rel, (wn, nm) in peta.items():
        if rel in sudah or rel == APK_INFO or not nm or rel.startswith("/") or ".." in rel.split("/"):
            continue
        full = os.path.join(pr.folder, *rel.split("/"))
        try:
            st = os.stat(full)
        except OSError:
            continue                                   # tidak ada lagi / dipindah ke arsip (.dibongkar, .octref)
        calon.append((rel, wn, nm, full, st))
    if not calon:
        return {}
    ubah, cache = {}, {}
    try:
        z_luar = zipfile.ZipFile(info["apk"])
    except (OSError, KeyError, zipfile.BadZipFile):
        return {}
    with z_luar:
        for rel, wn, nm, full, st in calon:
            zi = _entri_asli(cache, z_luar, wn, nm)
            if zi is None:
                continue
            if st.st_size == zi.file_size and (
                    (batas is not None and st.st_mtime <= batas) or _crc_berkas(full) == zi.CRC):
                continue                               # tidak disentuh sejak dibongkar / isinya sama
            ubah[rel] = full
    return ubah


def _entri_asli(cache, z_luar, wn, nm):
    """ZipInfo entri `nm` di wadah `wn` (APK utama "", APK pecahan, atau OBB) dari APK asli; None bila tidak ada.
    Wadah dibuka dengan cara yang sama seperti saat Bongkar APK (apk_wadah)."""
    if "wadah" not in cache:
        try:
            cache["wadah"] = {w: (z, jenis) for w, z, jenis in apk_wadah(z_luar.filename)}
        except (zipfile.BadZipFile, OSError, ValueError):
            cache["wadah"] = {}
    if ("isi", wn) not in cache:
        z, jenis = cache["wadah"].get(wn, (None, None))
        try:
            if z is None and jenis == "obb":
                z = _obb_zip(z_luar, wn)
            cache[("isi", wn)] = {i.filename: i for i in z.infolist()} if z is not None else {}
        except (zipfile.BadZipFile, KeyError, OSError, ValueError):
            cache[("isi", wn)] = {}
    return cache[("isi", wn)].get(nm)


def _crc_berkas(path):
    c = 0
    with open(path, "rb") as f:
        for blok in iter(lambda: f.read(1 << 20), b""):
            c = zlib.crc32(blok, c)
    return c & 0xFFFFFFFF


def lapisan_apk_web(pr, ubah, opsi=None):
    """Game web (RPG Maker MV/MZ, TyranoScript) dari APK: pasang lapisan yang sama dengan APK dari game PC
    (gamepad virtual + tombol Atur, menu game, perbaikan garis tileset, mode layar) ke index.html game.
    -> {rel: path berkas hasil} untuk ikut dikemas. Pengaturan "APK dari game PC" dipakai; {} bila tidak dipasang."""
    opsi = opsi or {}
    if pr.engine not in MESIN_WEB or not getattr(pr, "root", None):
        return {}
    rel_root = os.path.relpath(pr.root, pr.folder).replace(os.sep, "/")
    rel_root = "" if rel_root == "." else rel_root + "/"
    rel_html = next((r for r in ([rel_root + "index.html"] + [k for k in ubah if k.lower() == (rel_root + "index.html").lower()])
                     if os.path.isfile(os.path.join(pr.folder, *r.split("/")))), None)
    if not rel_html:
        return {}
    rpgm = pr.engine in ("MV", "MZ")
    pasang = opsi.get("lapisan")
    if pasang is None:
        isi = "gamepad virtual + tombol Atur, menu game" if rpgm else "menu game (galeri CG, FPS)"
        pasang = tanya(f"Pasang lapisan NgertiGame ({isi}) seperti APK dari game PC? (y/n)", "y").lower().startswith("y")
    if not pasang:
        return {}
    layar = opsi.get("layar") or SET.get("apk_mode_layar", "normal")
    render = opsi.get("render") or SET.get("mode_render_apk", "tajam")
    fix_tile = SET.get("fix_garis_hitam_webview", True)
    kontrol = opsi.get("kontrol") or SET.get("apk_mode_kontrol", "gamepad")
    pad_cfg = konfigurasi_pad(dict(opsi, kontrol=kontrol, layar=layar)) if rpgm and kontrol != "mati" else None
    menu_cfg = konfigurasi_menu_ringan(dict({"menu_ringan": True}, **opsi), pr.engine, pr.root)
    asal = ubah.get(rel_html) or os.path.join(pr.folder, *rel_html.split("/"))
    lancar_cfg = konfigurasi_lancar(opsi, pr.engine)
    html = sisip_ocg_web(_baca_byte(asal), pr.engine, render, layar, pad_cfg, fix_tile, menu_cfg, lancar_cfg)
    d = os.path.join(pr.kerja, "_lapisan_apk")
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)
    out = {}

    def simpan(rel, data):
        f = os.path.join(d, *rel.split("/"))
        os.makedirs(os.path.dirname(f), exist_ok=True)
        with open(f, "wb") as fh:
            fh.write(data)
        out[rel] = f
    simpan(rel_html, html)
    if pad_cfg is not None:
        simpan(rel_root + "js/ocg_gamepad.js", JS_OCG_GAMEPAD.encode("utf-8"))
    if menu_cfg is not None:
        simpan(rel_root + "js/ocg_menu.js", JS_OCG_MENU.encode("utf-8"))
    if lancar_cfg is not None:
        simpan(rel_root + "js/ocg_lancar.js", JS_OCG_LANCAR.encode("utf-8"))
    print("  Lapisan NgertiGame dipasang: " + ", ".join(
        x for x in ((f"gamepad ({pad_cfg['controlMode']}) + tombol Atur" if pad_cfg else ""),
                    ringkas_menu_ringan(menu_cfg), (f"mode lancar {lancar_cfg['mode']}" if lancar_cfg else ""), (f"render {render}" if fix_tile else ""), f"layar {layar}") if x))
    return out


def lapisan_apk_godot(pr, ubah, opsi=None):
    """Game Godot dari APK (file lepas di assets/): pasang tombol layar NgertiGame + panel ATUR (autoload NgertiPad),
    sama dengan APK hasil Porting. Game yang datanya di .pck dilewati. -> {rel: path} untuk ikut dikemas."""
    opsi = opsi or {}
    if pr.engine != "GODOT" or not getattr(pr, "root", None) or not gd_folder_lepas(pr.root):
        return {}
    rel_root = os.path.relpath(pr.root, pr.folder).replace(os.sep, "/")
    rel_root = "" if rel_root == "." else rel_root + "/"
    rel_pb = rel_root + "project.binary"
    asal = ubah.get(rel_pb) or os.path.join(pr.root, "project.binary")
    if not os.path.isfile(asal):
        return {}
    pasang = opsi.get("pad_godot")
    if pasang is None:
        pasang = tanya("Pasang tombol layar NgertiGame (gamepad + panel ATUR) di APK Godot? (y/n)", "y").lower().startswith("y")
    if not pasang:
        return {}
    versi = GdSumber(pr, bersih=False).versi
    try:
        pb = godot_ecfg_tambah(_baca_byte(asal), "autoload/NgertiPad", "*res://ngerti_pad.gd", versi)
    except (ValueError, struct.error) as e:
        print(f"  [i] Tombol layar Godot dilewati: {e}")
        return {}
    skrip = (GD_PAD_4 if versi >= 4 else GD_PAD_3).replace("__TATA__", json.dumps(rapikan_tata(opsi.get("tata_letak"))))
    d = os.path.join(pr.kerja, "_lapisan_apk_godot")
    shutil.rmtree(d, ignore_errors=True)
    out = {}
    for rel, data in ((rel_pb, pb), (rel_root + "ngerti_pad.gd", skrip.encode("utf-8"))):
        f = os.path.join(d, *rel.split("/"))
        os.makedirs(os.path.dirname(f), exist_ok=True)
        with open(f, "wb") as fh:
            fh.write(data)
        out[rel] = f
    # Godot 4.5+ Android: ukuran tiap file dibaca dari assets.sparsepck, dan file yang tidak tercatat di sana dianggap tidak ada
    for nama in sorted(os.listdir(pr.root)):
        if not nama.lower().endswith(".sparsepck"):
            continue
        rel = rel_root + nama
        try:
            pk = Pck(ubah.get(rel) or os.path.join(pr.root, nama))
            if pk.terenkripsi or not pk.renggang:
                continue
            awalan = "res://" if any(k.startswith("res://") for k in pk.files) else ""
            pk.files.setdefault(awalan + "ngerti_pad.gd", [0, 0, b"\0" * 16, 0])
            f = os.path.join(d, *rel.split("/"))
            pk.tulis_ulang(f, {k: b for k in pk.files for b in ((pb,) if pk.rel(k) == "project.binary" else (skrip.encode("utf-8"),) if pk.rel(k) == "ngerti_pad.gd" else ())})
            out[rel] = f
        except (ValueError, struct.error, OSError) as e:
            print(f"  [i] Tombol layar Godot dilewati: {e}")
            return {}
    print(f"  Tombol layar NgertiGame dipasang (Godot {versi}): gamepad + panel ATUR di dalam game.")
    return out


def aksi_kemas_apk(pr, uji_asli=False):
    """Bangun APK baru (atau .apks + OBB) dari APK asli + file yang diubah, lalu tanda tangani.
    uji_asli=True: APK uji TANPA terjemahan (isi persis APK asli, hanya dikemas & ditandatangani ulang + pencatat log),
    untuk memastikan game memang mau jalan setelah dikemas ulang. Tidak perlu Pulihkan/Inject; hasil: <nama>_id.uji_asli.apk."""
    f_info = os.path.join(pr.folder, APK_INFO)
    if not os.path.exists(f_info):
        print("Game ini tidak berasal dari APK (apk_info.json tidak ada).")
        return False
    if pr.engine == "RENPY" and hapus_debug_renpy(pr):
        print("  Skrip debug Ren'Py (99_ocg_test_helper.rpy) dihapus agar tidak ikut ke APK.")
    info = baca_json(f_info)
    apk = info["apk"]
    if not os.path.exists(apk):
        print(f"APK asli tidak ditemukan: {apk}. Taruh lagi APK itu di tempat semula.")
        return False
    if uji_asli:
        return _kemas_apk_uji_asli(pr, info, apk)
    ubah = apk_berubah(pr, info)
    if pr.engine == "RENPY" and not renpy_loader_rpyc_apk(pr, ubah):
        return False
    if pr.engine == "RENPY":
        renpy_menu_apk(pr, ubah)
    kompres = getattr(pr, "kompres_apk", None)
    f_kom = os.path.join(pr.kerja, "kompres", "pakai_apk.json")
    if kompres is None and os.path.exists(f_kom):
        kompres = {r: p for r, p in baca_json(f_kom).get("hasil", {}).items() if os.path.exists(p)}
        if kompres:
            print(f"  Memakai {len(kompres)} file media hasil kompres sebelumnya.")
    kompres = kompres or {}
    ubah.update(lapisan_apk_web(pr, ubah))
    ubah.update(lapisan_apk_godot(pr, ubah))
    if pr.engine == "RGSS":
        ubah = rgss_masuk_arsip(pr, info, ubah)
    akhiran = "_id"
    if not ubah and not kompres:
        # Tidak perlu Inject dulu: tanpa perubahan apa pun, APK tetap dikemas ulang apa adanya (tanda tangan baru)
        print("Belum ada file yang berubah (belum Inject, tidak ada file yang diedit sendiri, tidak ada hasil kompres).\n"
              "APK dikemas ulang apa adanya, isinya sama dengan APK asli. Untuk versi terjemahan, jalankan Inject (menu 3) dulu.")
        akhiran = "_kemas_ulang"
    if not cek_ruang(pr.kerja, os.path.getsize(apk), 2.2, "Kemas APK"):
        return False
    return _kemas_apk_bangun(pr, info, apk, ubah, kompres, akhiran=akhiran)


def rgss_masuk_arsip(pr, info, ubah):
    """RPG Maker XP/VX/VX Ace di APK dengan Game.rgss3a / .rgss2a / .rgssad: pemutar membaca arsip itu lebih dulu, jadi file yang
    berubah ditulis ke dalam arsip yang sama (kalau hanya ditaruh lepas di sampingnya, terjemahannya tidak pernah tampil)."""
    import mmap
    ubah = dict(ubah)
    for rel_a in [r for r in info["peta"] if re.search(r"\.(rgss3a|rgss2a|rgssad)$", r, re.I)]:
        lama = os.path.join(pr.folder, *rel_a.split("/")) + ".dibongkar"
        if not os.path.isfile(lama):
            continue
        dasar = rel_a.rpartition("/")[0]
        with open(lama, "rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as buf:
            nama = {}
            for n, *_ in rgss_indeks(buf):
                p = path_aman(".", n)
                if p:
                    nama[(dasar + "/" if dasar else "") + os.path.relpath(p, ".").replace(os.sep, "/")] = n
        low = {k.lower(): v for k, v in nama.items()}
        ganti = {low[r.lower()]: r for r in ubah if r.lower() in low}
        if not ganti:
            continue
        baru = os.path.join(pr.kerja, "arsip_rgss_baru", os.path.basename(rel_a))
        os.makedirs(os.path.dirname(baru), exist_ok=True)
        tulis_rgss_arsip(lama, baru, {n: ubah[r] for n, r in ganti.items()})
        for r in ganti.values():
            del ubah[r]
        ubah.pop(rel_a + ".dibongkar", None)
        ubah[rel_a] = baru
        print(f"  {os.path.basename(rel_a)}: {len(ganti)} file terjemahan ditulis ke dalam arsip game.")
    return ubah


def _kemas_apk_uji_asli(pr, info, apk):
    print("Tes APK tanpa terjemahan: isi APK asli dikemas & ditandatangani ulang (+ pencatat log), tanpa file terjemahan.")
    if not cek_ruang(pr.kerja, os.path.getsize(apk), 2.2, "Kemas APK"):
        return False
    ok = _kemas_apk_bangun(pr, info, apk, {}, {}, akhiran="_id.uji_asli")
    if ok:
        print("Pasang APK ini (hapus dulu versi terpasang bila tanda tangannya beda), lalu buka game-nya:\n"
              "  - jalan normal  -> penyebab macet ada di terjemahan/bundle yang diubah; pakai 'Game macet / crash?'.\n"
              "  - tetap macet   -> game menolak APK yang dikemas ulang (bukan karena terjemahan); kirim log di "
              "Download/NgertiGame ke pengembang.")
    return ok


def _tanda_obb_unity(f):
    """Cara Unity mengenali OBB miliknya: MD5 dari 65558 byte terakhir, dicatat di assets/bin/Data/settings.xml. Tanda ini
    dibuat ulang setiap kali OBB dikemas, sama seperti saat pembuat game mem-build."""
    tutup = isinstance(f, str)
    f = open(f, "rb") if tutup else f
    try:
        u = f.seek(0, 2) if tutup else (f.seek(0, 2), f.tell())[1]
        f.seek(max(0, u - 65558))
        return hashlib.md5(f.read()).hexdigest()
    finally:
        if tutup:
            f.close()


def _beda_kemas(z, path, boleh):
    """Entri yang hilang atau berubah padahal tidak diganti program (dibandingkan dari daftar isi zip: CRC dan ukuran)."""
    with zipfile.ZipFile(path) as h:
        baru = {i.filename: (i.CRC, i.file_size) for i in h.infolist()}
    return [i.filename for i in z.infolist()
            if not i.is_dir() and i.filename not in boleh and baru.get(i.filename) != (i.CRC, i.file_size)
            and not re.match(r"META-INF/(.*\.(SF|RSA|DSA|EC)|MANIFEST\.MF)$", i.filename, re.I)]


def _kemas_apk_bangun(pr, info, apk, ubah, kompres, akhiran="_id"):
    alat = alat_tanda_tangan()
    print(f"\n== KEMAS APK: {os.path.basename(apk)} ==  ({len(ubah)} file berubah/baru)")
    peta, kembar = info["peta"], info.get("kembar") or {}
    per_wadah = {}
    for rel, p in ubah.items():
        if rel in peta:
            for wn, nm in [peta[rel]] + kembar.get(rel, []):       # salinan yang sama persis di bagian lain ikut diganti
                per_wadah.setdefault(wn, ({}, {}))[0][nm] = p
        else:
            wn, nm = _lokasi_baru(rel, peta, info.get("awalan_x"))
            per_wadah.setdefault(wn, ({}, {}))[1][nm] = p
    kom_wadah = {}
    for rel, p in kompres.items():                     # {rel: path hasil kompres}
        if rel in peta and rel not in ubah:
            for wn, nm in [peta[rel]] + kembar.get(rel, []):
                kom_wadah.setdefault(wn, {})[nm] = p
    os.makedirs(DIR_APK_HASIL, exist_ok=True)
    stem = os.path.splitext(os.path.basename(apk))[0]
    z_luar = zipfile.ZipFile(apk)
    wadah = apk_wadah(apk)
    tmpdir = dir_cepat(os.path.join(pr.kerja, "_kemas"), os.path.getsize(apk) * 2)
    shutil.rmtree(tmpdir, ignore_errors=True)
    os.makedirs(tmpdir)
    hasil_apk, hasil_obb, tanda_obb, rusak = [], [], {}, []
    for wn, z, jenis in sorted(wadah, key=lambda w: w[2] != "obb"):          # OBB dulu: APK mencatat tanda OBB-nya
        g, t = per_wadah.get(wn, ({}, {}))
        kw = kom_wadah.get(wn, {})
        if jenis == "obb":
            if not g and not t and not kw:
                if "!/" not in wn:
                    hasil_obb.append((wn, None))
                continue
            if "" in g:                                # OBB berupa satu berkas PCK Godot
                hasil_obb.append((wn, shutil.copyfile(g[""], os.path.join(tmpdir, os.path.basename(wn)))))
                continue
            oz = z or _obb_zip(z_luar, wn)
            out = os.path.join(tmpdir, re.sub(r"[^\w.]", "_", wn) if "!/" in wn else os.path.basename(wn))
            zip_tulis_rapi(out, _bangun_wadah(oz, g, t, buang_tanda=False, kompres=kw))
            rusak += _beda_kemas(oz, out, set(g) | set(kw))
            if "!/" in wn:                             # OBB di dalam APK: kembali ke tempatnya, tanpa kompresi
                induk, nm = wn.split("!/", 1)
                per_wadah.setdefault(induk, ({}, {}))[0][nm] = out
                continue
            lama, baru = _tanda_obb_unity(oz.fp), _tanda_obb_unity(out)
            tanda_obb[lama] = baru
            hasil_obb.append((wn, out))
            continue
        g = dict(g)
        if tanda_obb:
            for nm in z.namelist():
                if nm.lower().endswith("bin/data/settings.xml") and nm not in g:
                    x = z.read(nm)
                    y = x
                    for lama, baru in tanda_obb.items():
                        y = y.replace(lama.encode(), baru.encode())
                    if y != x:
                        g[nm] = y
                        print("  Catatan OBB di settings.xml Unity disesuaikan dengan OBB hasil (tanpa itu Unity tidak memuat OBB-nya).")
        nama = os.path.basename(wn) if wn else f"{stem}.apk"
        out = os.path.join(tmpdir, nama)
        zip_tulis_rapi(out, _bangun_wadah(z, g, t, kompres=kw))
        rusak += _beda_kemas(z, out, set(g) | set(kw) | {"AndroidManifest.xml"})
        hasil_apk.append(out)
    if rusak:
        print(f"  [!] Isi hasil kemas berbeda dari APK asli di {len(rusak)} file yang tidak diterjemahkan ({', '.join(rusak[:4])}). APK tidak dibuat.")
        shutil.rmtree(tmpdir, ignore_errors=True)
        return False
    ks = _kunci_apk()
    if not (alat["apksigner"] and ks):
        print("  [!] apksigner/keytool belum ada -> APK belum ditandatangani dan BELUM bisa dipasang.")
        print("      Pasang: pkg install apksigner openjdk-17   lalu jalankan menu Kemas APK lagi.")
    else:
        for p in hasil_apk:
            err = tanda_tangan_apk(p, alat, ks)
            if err:
                print(f"  [!] Gagal menandatangani {os.path.basename(p)}: {err[:300]}")
                return False
    if SET.get("verifikasi_pasca_kompilasi", True):
        bertanda = bool(alat["apksigner"] and ks)
        for p in hasil_apk:
            ok, masalah, ringkas = verifikasi_apk(p, harus_bertanda=bertanda)
            if ok:
                print(f"  [VERIFIKASI OK] {os.path.basename(p)}: {ringkas}")
            else:
                print(f"  [!] Verifikasi {os.path.basename(p)} gagal: {'; '.join(masalah[:5])}")
                if bertanda:
                    return False
    if len(hasil_apk) == 1 and sum(1 for _, _, j in wadah if j == "apk") == 1:
        akhir = os.path.join(DIR_APK_HASIL, f"{stem}{akhiran}.apk")
        shutil.move(hasil_apk[0], akhir)
    else:
        akhir = os.path.join(DIR_APK_HASIL, f"{stem}{akhiran}.apks")
        with zipfile.ZipFile(akhir, "w", zipfile.ZIP_STORED) as zo:
            for p in hasil_apk:
                zo.write(p, os.path.basename(p))
    for wn, p in hasil_obb:
        dst = None if wn.startswith("/") or ".." in wn.split("/") else os.path.join(DIR_APK_HASIL, f"{stem}_obb", *wn.split("/"))
        if dst is None:
            print(f"  [!] OBB dilewati, namanya tidak aman: {wn[:120]}")
            continue
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        if p is None:                                  # OBB tanpa perubahan: tetap diperlukan (ikut terhapus saat uninstall)
            uk = z_luar.getinfo(wn).file_size
            if shutil.disk_usage(DIR_APK_HASIL).free < uk + (200 << 20):
                print(f"  [!] {os.path.basename(wn)} tidak berubah dan tidak disalin (ruang kurang). Game tetap membutuhkannya: ambil dari berkas asli.")
                continue
            with z_luar.open(wn) as fi, open(dst, "wb") as fo:
                shutil.copyfileobj(fi, fo, 1 << 20)
            continue
        shutil.move(p, dst)
    shutil.rmtree(tmpdir, ignore_errors=True)
    print(f"Hasil: {akhir}")
    if hasil_obb:
        print(f"OBB  : {os.path.join(DIR_APK_HASIL, stem + '_obb')} -> pasang APK dulu, lalu salin isi folder Android/obb/... "
              "ke penyimpanan HP sebelum game dibuka.")
    if akhir.endswith(".apks"):
        print("Pasang .apks dengan aplikasi SAI (Split APKs Installer).")
    print("Pemasangan pertama: uninstall dulu game aslinya (tanda tangan berbeda). Cadangkan save-nya bila perlu.")
    print("Update terjemahan berikutnya bisa langsung dipasang di atasnya (kunci yang sama).")
    return True


# ---------------- APK dari game PC: game HTML5 (RPG Maker MV/MZ, TyranoScript) ----------------
TEMPLAT_PEMBUNGKUS = ""              # aplikasi Android: path assets/pembungkus.apk yang sudah disalin (lihat app_api)
MESIN_WEB = ("MV", "MZ", "TYRANO")
PAKET_TEMPLAT = "com.oneclick.gamepembungkus"
LABEL_TEMPLAT = "Game Android One Click Translate"   # penanda internal di templat pembungkus (bukan nama yang terlihat; diganti nama game)
_WEB_SIMPAN = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".ogg", ".m4a", ".mp3", ".opus", ".webm", ".mp4", ".ogv", ".m4v", ".mov",
               ".rpgmvp", ".rpgmvo", ".rpgmvm", ".png_", ".ogg_", ".m4a_", ".woff", ".woff2", ".zip", ".7z"}
_NWJS_EXT = (".exe", ".dll", ".pak", ".dat", ".bin", ".nexe", ".so", ".dylib", ".lnk")
_NWJS_DIR = {"locales", "swiftshader", "pnacl", "save", "lib", "__macosx"}
_NWJS_BERKAS = {"credits.html", "nw_100_percent.pak", "notification_helper.exe", "d3dcompiler_47.dll",
                "package.nw", "app.nw", "app.asar"}          # kemasan game PC: isinya sudah ikut sebagai file lepas


def templat_pembungkus():
    """Templat APK pembungkus: dari aplikasi, atau pembungkus.apk di samping penerjemah.py / di folder kerja."""
    for p in (TEMPLAT_PEMBUNGKUS, os.environ.get("OCT_PEMBUNGKUS"),
              os.path.join(os.path.dirname(os.path.abspath(__file__)), "pembungkus.apk"),
              os.path.join(ROOT, "pembungkus.apk")):
        if p and os.path.isfile(p):
            return p
    return None


def _axml_pool(data):
    """Baca string pool AndroidManifest biner -> (offset chunk, ukuran chunk, flags, daftar string)."""
    if struct.unpack_from("<H", data, 0)[0] != 0x0003:
        raise ValueError("Bukan manifest biner (AXML).")
    t, hs, size, n, ns, flags, s_start, _ = struct.unpack_from("<HHIIIIII", data, 8)
    if t != 0x0001:
        raise ValueError("String pool manifest tidak ditemukan.")
    if ns:
        raise ValueError("String pool bergaya belum didukung.")
    offs = struct.unpack_from(f"<{n}I", data, 8 + hs)
    dasar, utf8, out = 8 + s_start, flags & 0x100, []
    for o in offs:
        p = dasar + o
        if utf8:
            p += 2 if data[p] & 0x80 else 1                  # panjang karakter (dilewati)
            nb = data[p]
            if nb & 0x80:
                nb = ((nb & 0x7F) << 8) | data[p + 1]
                p += 2
            else:
                p += 1
            out.append(data[p:p + nb].decode("utf-8", "replace"))
        else:
            nc = struct.unpack_from("<H", data, p)[0]
            p += 2
            if nc & 0x8000:
                nc = ((nc & 0x7FFF) << 16) | struct.unpack_from("<H", data, p)[0]
                p += 2
            out.append(data[p:p + nc * 2].decode("utf-16-le", "replace"))
    return 8, size, flags, hs, out


def axml_string(data):
    return _axml_pool(data)[4]


def axml_ganti_string(data, peta):
    """Ganti isi string di manifest biner (mis. nama paket & label). Indeks string tetap, jadi atribut yang
    merujuknya ikut berubah. String pool ditulis ulang lengkap (panjang boleh berbeda)."""
    daftar = [peta.get(s, s) for s in _axml_pool(data)[4]]
    return _axml_tulis_pool(data, daftar)


AXML_ATTR_LABEL = 0x01010001


def axml_atur_label(data, label):
    """Jadikan android:label <application> dan activity berlabel = teks biasa `label` (templat yang labelnya
    rujukan @string ke resources.arsc, mis. EasyRPG Player). String baru ditambah di akhir pool (indeks lama tetap)."""
    daftar = list(_axml_pool(data)[4])
    if label in daftar:
        idx = daftar.index(label)
    else:
        daftar.append(label)
        idx = len(daftar) - 1
        data = _axml_tulis_pool(data, daftar)
    hasil = bytearray(data)
    pos = 8 + struct.unpack_from("<I", hasil, 12)[0]          # lewati string pool
    resmap, n_ubah = [], 0
    while pos + 8 <= len(hasil):
        t, h, sz = struct.unpack_from("<HHI", hasil, pos)
        if sz < 8:
            break
        if t == 0x0180:
            resmap = list(struct.unpack_from(f"<{(sz - h) // 4}I", hasil, pos + h))
        elif t == 0x0102:
            _ns, nama, a_awal, a_uk, n_attr = struct.unpack_from("<IIHHH", hasil, pos + h)
            elemen = daftar[nama] if nama < len(daftar) else ""
            if elemen in ("application", "activity", "activity-alias"):
                for k in range(n_attr):
                    a = pos + h + a_awal + k * a_uk
                    an = struct.unpack_from("<I", hasil, a + 4)[0]
                    if (an < len(resmap) and resmap[an] == AXML_ATTR_LABEL) or (an < len(daftar) and daftar[an] == "label"
                                                                              and an >= len(resmap)):
                        struct.pack_into("<I", hasil, a + 8, idx)                 # rawValue
                        struct.pack_into("<HBBI", hasil, a + 12, 8, 0, 0x03, idx)  # Res_value: TYPE_STRING
                        n_ubah += 1
        pos += sz
    if not n_ubah:
        raise ValueError("Atribut label tidak ditemukan di manifest.")
    return bytes(hasil)


def _axml_tulis_pool(data, daftar):
    awal, size, flags, hs, _lama = _axml_pool(data)
    utf8 = flags & 0x100
    isi, offs = bytearray(), []
    for s in daftar:
        offs.append(len(isi))
        if utf8:
            b = s.encode("utf-8")
            for v in (len(s), len(b)):
                isi += bytes([v]) if v < 0x80 else bytes([0x80 | (v >> 8), v & 0xFF])
            isi += b + b"\0"
        else:
            b = s.encode("utf-16-le")
            nc = len(b) // 2
            isi += struct.pack("<H", nc) if nc < 0x8000 else struct.pack("<HH", 0x8000 | (nc >> 16), nc & 0xFFFF)
            isi += b + b"\0\0"
    while len(isi) % 4:
        isi += b"\0"
    tambahan_kepala = data[awal + 28:awal + hs]
    s_start = hs + 4 * len(daftar)
    baru_size = s_start + len(isi)
    chunk = struct.pack("<HHIIIIII", 0x0001, hs, baru_size, len(daftar), 0, flags & 0x100, s_start, 0) + \
        tambahan_kepala + struct.pack(f"<{len(daftar)}I", *offs) + bytes(isi)
    hasil = bytearray(data[:awal] + chunk + data[awal + size:])
    struct.pack_into("<I", hasil, 4, len(hasil))
    return bytes(hasil)


def nama_paket_game(nama):
    """Nama paket Android tetap per game (update APK bisa dipasang di atas versi sebelumnya)."""
    s = unicodedata.normalize("NFKD", nama).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z0-9]", "", s)[:20]
    if not s or not s[0].isalpha():
        s = "g" + s
    return f"com.oct.{s}.g{zlib.crc32(nama.encode('utf-8')) & 0xFFFFFF:06x}"


def _baca_teks(p):
    try:
        with open(p, "rb") as f:
            b = f.read()
    except OSError:
        return ""
    for enc in ("utf-8-sig", "utf-16", "cp932"):
        try:
            return b.decode(enc)
        except UnicodeDecodeError:
            continue
    return b.decode("utf-8", "replace")


def info_game_web(root, engine):
    """-> (judul, lebar, tinggi) dari data game (untuk nama aplikasi & orientasi layar)."""
    judul, w, h = "", 816, 624
    if engine in ("MV", "MZ"):
        f = ci(ci(root, "data") or root, "System.json")
        try:
            sy = json.loads(_baca_teks(f)) if f else {}
        except ValueError:
            sy = {}
        judul = str(sy.get("gameTitle") or "").strip()
        adv = sy.get("advanced") or {}
        if adv.get("screenWidth") and adv.get("screenHeight"):
            w, h = int(adv["screenWidth"]), int(adv["screenHeight"])
        else:                                             # MV: plugin inti (mis. YEP_CoreEngine) bisa mengubah ukuran
            pj = _baca_teks(ci(ci(root, "js") or root, "plugins.js") or "")
            mw = re.search(r'"Screen Width"\s*:\s*"(\d+)"', pj)
            mh = re.search(r'"Screen Height"\s*:\s*"(\d+)"', pj)
            if mw and mh:
                w, h = int(mw.group(1)), int(mh.group(1))
    else:
        cfg = ci(ci(ci(root, "data") or root, "system") or root, "Config.tjs")
        t = _baca_teks(cfg) if cfg else ""
        m = re.search(r"^\s*;\s*System\.title\s*=\s*(.+?)\s*;?\s*$", t, re.M)
        judul = m.group(1).strip() if m else ""
        mw = re.search(r"^\s*;\s*scWidth\s*=\s*(\d+)", t, re.M)
        mh = re.search(r"^\s*;\s*scHeight\s*=\s*(\d+)", t, re.M)
        if mw and mh:
            w, h = int(mw.group(1)), int(mh.group(1))
    if not judul:
        m = re.search(r"<title>\s*([^<]+?)\s*</title>", _baca_teks(ci(root, "index.html") or ""), re.I)
        judul = m.group(1) if m else ""
    return judul, w, h


def ikon_exe(path):
    """Ikon terbesar dari program Windows (.exe): bytes PNG atau berkas .ico satu gambar, atau None.
    Hanya membaca bagian header & resource (exe NW.js bisa ratusan MB)."""
    try:
        with open(path, "rb") as f:
            def baca(off, n):
                f.seek(off)
                b = f.read(n)
                if len(b) < n:
                    raise ValueError("pendek")
                return b
            if baca(0, 2) != b"MZ":
                return None
            pe = struct.unpack("<I", baca(0x3C, 4))[0]
            if baca(pe, 4) != b"PE\0\0":
                return None
            n_sek, _, _, _, uk_opt = struct.unpack("<HIIIH", baca(pe + 6, 16))
            opt = pe + 24
            magic = struct.unpack("<H", baca(opt, 2))[0]
            dd = opt + (96 if magic == 0x10B else 112)
            rva_res = struct.unpack("<I", baca(dd + 16, 4))[0]
            if not rva_res:
                return None
            seksi = []
            for i in range(n_sek):
                s = baca(opt + uk_opt + 40 * i, 40)
                vs, va, rs, ro = struct.unpack("<IIII", s[8:24])
                seksi.append((va, max(vs, rs), ro))

            def off(rva):
                for va, uk, ro in seksi:
                    if va <= rva < va + uk:
                        return rva - va + ro
                raise ValueError("rva")
            dasar = off(rva_res)

            def entri(o):
                nn, ni = struct.unpack("<HH", baca(o + 12, 4))
                out = []
                for i in range(nn + ni):
                    nm, isi = struct.unpack("<II", baca(o + 16 + 8 * i, 8))
                    out.append((None if nm & 0x80000000 else nm, isi))
                return out

            def data_dari(isi):                       # turun sampai entri data (jenis -> nama -> bahasa)
                while isi & 0x80000000:
                    e = entri(dasar + (isi & 0x7FFFFFFF))
                    if not e:
                        return None
                    isi = e[0][1]
                rva, uk = struct.unpack("<II", baca(dasar + isi, 8))
                return baca(off(rva), uk) if uk < 16 * 1048576 else None
            jenis = dict((nm, isi) for nm, isi in entri(dasar) if nm is not None)
            if 14 not in jenis or 3 not in jenis:
                return None
            grp = data_dari(jenis[14])
            ikon = {nm: isi for nm, isi in entri(dasar + (jenis[3] & 0x7FFFFFFF)) if nm is not None}
            n = struct.unpack("<H", grp[4:6])[0]
            pilih = None
            for i in range(n):
                w, h, _, _, _, bit, uk, nid = struct.unpack("<BBBBHHIH", grp[6 + 14 * i: 20 + 14 * i])
                kunci = ((w or 256) * (h or 256), bit)
                if nid in ikon and (pilih is None or kunci > pilih[0]):
                    pilih = (kunci, w, h, bit, nid)
            if not pilih:
                return None
            data = data_dari(ikon[pilih[4]])
            if not data:
                return None
            if data[:8] == b"\x89PNG\r\n\x1a\n":
                return data
            _, w, h, bit, _ = pilih
            return struct.pack("<HHH", 0, 1, 1) + struct.pack("<BBBBHHII", w, h, 0, 0, 1, bit, len(data), 22) + data
    except (OSError, ValueError, struct.error, IndexError, KeyError):
        return None


def _exe_game(folder):
    """Program game Windows di folder game PC, terbesar dulu (pembantu NW.js/Electron/penginstal dilewati)."""
    try:
        exe = [os.path.join(folder, f) for f in os.listdir(folder)
               if f.lower().endswith(".exe") and f.lower() not in _NWJS_BERKAS
               and not re.search(r"unins|setup|helper|crash|update|nwjc|payload", f, re.I)]
    except OSError:
        return None
    return sorted((p for p in exe if os.path.isfile(p)), key=os.path.getsize, reverse=True)


def ikon_atau_exe(src, folder, simpan):
    """Ikon yang sudah ditemukan, atau ikon program .exe game PC (ditulis ke simpan/ikon_exe.*) bila belum ada."""
    if src and os.path.isfile(src):
        return src
    data = next((d for d in map(ikon_exe, _exe_game(folder) if folder else []) if d and len(d) > 100), None)
    if not data:
        return src
    p = os.path.join(simpan, "ikon_exe" + (".png" if data[:4] == b"\x89PNG" else ".ico"))
    os.makedirs(simpan, exist_ok=True)
    with open(p, "wb") as f:
        f.write(data)
    return p


def _ikon_game_web(root, folder, folder_pc=None, simpan=None):
    """Path ikon game (icon/icon.png, ikon jendela NW.js di package.json, atau ikon .exe game PC), atau None.
    folder_pc: folder game PC asli (game terkemas: exe-nya di sana, isi game di hasil bongkaran).
    simpan: folder untuk menulis ikon yang diambil dari .exe."""
    calon = [os.path.join(root, "icon", "icon.png"), os.path.join(folder, "icon", "icon.png")]
    for d in (root, os.path.dirname(root), folder):
        pj = ci(d, "package.json")
        if pj:
            try:
                ik = (json.loads(_baca_teks(pj)).get("window") or {}).get("icon")
                if ik:
                    calon.append(os.path.join(d, ik))
            except (ValueError, AttributeError):
                pass
    for p in calon:
        if p and os.path.isfile(p) and os.path.getsize(p) > 100:
            return p
    if simpan:
        p = ikon_atau_exe(None, folder_pc or folder, simpan)
        if p:
            return p
    for p in (os.path.join(root, "favicon.ico"), os.path.join(root, "tyrano", "images", "system", "icon.png")):
        if os.path.isfile(p) and os.path.getsize(p) > 100:
            return p
    return None


def buat_ikon_apk(sumber, judul):
    """PNG 512x512 untuk ikon aplikasi. Tanpa Pillow: PNG asli dipakai apa adanya (None bila bukan PNG)."""
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError:
        if sumber and sumber.lower().endswith(".png"):
            return _baca_byte(sumber)
        return None
    W = 512
    try:
        if sumber:
            im = Image.open(sumber)
            im = im.convert("RGBA")
            im.thumbnail((W, W), Image.LANCZOS)
            if im.width < W * 0.6:                              # ikon kecil: perbesar halus
                k = W / max(im.width, im.height)
                im = im.resize((max(1, int(im.width * k)), max(1, int(im.height * k))), Image.LANCZOS)
            kanvas = Image.new("RGBA", (W, W), (0, 0, 0, 0))
            kanvas.paste(im, ((W - im.width) // 2, (W - im.height) // 2), im)
            b = io.BytesIO()
            kanvas.save(b, "PNG", optimize=True)
            return b.getvalue()
    except Exception:
        catat_galat_diam()
    # tanpa ikon: gradasi warna + huruf pertama judul
    h = zlib.crc32(judul.encode("utf-8"))
    a = ((h >> 16) & 0x7F) + 60, ((h >> 8) & 0x7F) + 60, (h & 0x7F) + 110
    c = (a[0] // 2, a[1] // 2, min(255, a[2] + 40))
    im = Image.new("RGBA", (W, W))
    d = ImageDraw.Draw(im)
    for y in range(W):
        t = y / W
        d.line([(0, y), (W, y)], fill=tuple(int(a[i] + (c[i] - a[i]) * t) for i in range(3)) + (255,))
    huruf = (re.sub(r"[^\w]", "", judul) or "G")[0].upper()
    font = None
    for nama in ("DejaVuSans-Bold.ttf", "/system/fonts/Roboto-Bold.ttf", "/system/fonts/NotoSansCJK-Regular.ttc"):
        try:
            font = ImageFont.truetype(nama, 300)
            break
        except Exception:
            continue
    if font is None:
        try:
            font = ImageFont.load_default(size=300)
        except Exception:
            font = None
    if font is not None:
        d.text((W / 2, W / 2), huruf, fill=(255, 255, 255, 240), font=font, anchor="mm")
    b = io.BytesIO()
    im.save(b, "PNG", optimize=True)
    return b.getvalue()


def matikan_plugin_mouse(raw):
    """js/plugins.js: matikan plugin pemblokir mouse/sentuh (DisableMouse dkk.) -> (bytes, [nama])."""
    t = raw.decode("utf-8-sig", "replace")
    m = re.search(r"(\$plugins\s*=\s*)(\[.*\])(\s*;?)", t, re.S)
    if not m:
        return raw, []
    try:
        daftar = json.loads(m.group(2))
    except ValueError:
        return raw, []
    mati = []
    for pl in daftar:
        if isinstance(pl, dict) and pl.get("status") and RE_PLUGIN_MOUSE_MATI.search(str(pl.get("name", ""))):
            pl["status"] = False
            mati.append(str(pl.get("name")))
    if not mati:
        return raw, []
    baru = t[:m.start(2)] + json.dumps(daftar, ensure_ascii=False) + t[m.end(2):]
    return baru.encode("utf-8"), mati


_AUDIO_OGG = (".ogg", ".rpgmvo", ".ogg_")
_AUDIO_M4A = (".m4a", ".rpgmvm", ".m4a_")
_RE_AUDIO_EXT = re.compile(r"AudioManager\.audioFileExt\s*=\s*function\s*\(\s*\)\s*\{(.*?)\n\s*\};", re.S)


def format_audio_hp(root, engine):
    """Format audio yang benar-benar diminta game RPG Maker di WebView Android, dibaca dari kode engine game itu
    sendiri (AudioManager.audioFileExt). MV: '.ogg' hanya bila bukan HP (Utils.isMobileDevice) -> di HP '.m4a'.
    MZ: selalu '.ogg'. -> "ogg" / "m4a" / None (tidak yakin: misalnya plugin ikut mengganti audioFileExt)."""
    if engine not in ("MV", "MZ"):
        return None
    js = ci(root, "js")
    if not js:
        return None
    inti = ci(js, "rmmz_managers.js") or ci(js, "rpg_managers.js")
    if not inti:
        return None
    m = _RE_AUDIO_EXT.search(_baca(inti, encoding="utf-8-sig"))
    if not m:
        return None
    badan = m.group(1)
    fol = ci(js, "plugins")
    if fol:
        for f in sorted(os.listdir(fol)):
            if f.lower().endswith(".js") and "audioFileExt" in _baca(os.path.join(fol, f), encoding="utf-8-sig"):
                return None                           # plugin memilih format sendiri: jangan buang apa pun
    if "m4a" not in badan:
        return "ogg" if "ogg" in badan else None
    if "isMobileDevice" in badan:
        return "m4a"
    return None


def audio_kembar_dibuang(root, engine):
    """-> set path relatif (huruf kecil, '/') audio yang tidak akan diputar di HP karena kembarannya (nama sama,
    format yang dipakai engine) ada. Audio tanpa kembaran tidak disentuh."""
    pakai = format_audio_hp(root, engine)
    if not pakai:
        return set()
    buang_ext, pakai_ext = (_AUDIO_M4A, _AUDIO_OGG) if pakai == "ogg" else (_AUDIO_OGG, _AUDIO_M4A)
    ada, calon = set(), []
    for akar, ds, fs in os.walk(root):
        rel_akar = os.path.relpath(akar, root).replace(os.sep, "/")
        for f in fs:
            rel = (f if rel_akar == "." else f"{rel_akar}/{f}").lower()
            stem, ext = os.path.splitext(rel)
            if ext in pakai_ext:
                ada.add(stem)
            elif ext in buang_ext:
                calon.append((stem, rel))
    return {rel for stem, rel in calon if stem in ada}


# Plugin buatan untuk versi PC (NW.js), mis. Steamworks/greenworks, memanggil require() di luar try. JoiPlay
# menyediakan require tiruan; tanpa itu game berhenti dengan "require is not defined". Modul Node yang umum diberi
# pengganti aman (fs selalu "tidak ada file", path, os, nw.gui), modul lain (mis. greenworks) jadi objek kosong yang
# semua fungsinya tidak melakukan apa-apa. Supaya RPG Maker tidak mengira dirinya NW.js (lalu menyimpan save lewat
# fs tiruan dan kehilangan save), Utils.isNwjs selalu dijawab false.
JS_REQUIRE_ANDROID = r"""  if(typeof window.require==='undefined'){
    var ngNol=function(){return undefined;};
    var ngMatikanNw=function(){try{if(window.Utils&&Utils.isNwjs&&!Utils.isNwjs.__ngerti){var f=function(){return false;};f.__ngerti=1;Utils.isNwjs=f;}}catch(e){}};
    var ngKosong=function(){var dasar=function(){};
      if(typeof Proxy!=='function'){return {};}
      return new Proxy(dasar,{get:function(t,k){if(k==='then'||k===Symbol.iterator)return undefined;
        if(k===Symbol.toPrimitive)return function(h){return h==='string'?'':0;};if(k==='valueOf')return function(){return 0;};
        if(k==='toString'||k==='toJSON')return function(){return '';};if(k==='length')return 0;return ngNol;},
        apply:function(){return undefined;},construct:function(){return {};}});};
    var ngPath={sep:'/',delimiter:':',
      join:function(){return Array.prototype.slice.call(arguments).filter(function(x){return x;}).join('/').replace(/\/+/g,'/');},
      dirname:function(p){p=String(p);var i=p.lastIndexOf('/');return i>0?p.slice(0,i):(i===0?'/':'.');},
      basename:function(p,e){p=String(p).replace(/\/+$/,'');var b=p.slice(p.lastIndexOf('/')+1);return e&&b.slice(-e.length)===e?b.slice(0,-e.length):b;},
      extname:function(p){var b=String(p).slice(String(p).lastIndexOf('/')+1);var i=b.lastIndexOf('.');return i>0?b.slice(i):'';},
      resolve:function(){return ngPath.join.apply(null,arguments);},normalize:function(p){return String(p).replace(/\/+/g,'/');},
      relative:function(a,b){var x=String(a).replace(/\/+$/,'').split('/').filter(function(s){return s&&s!=='.';}),
        y=String(b).replace(/\/+$/,'').split('/').filter(function(s){return s&&s!=='.';}),i=0;
        while(i<x.length&&i<y.length&&x[i]===y[i])i++;
        return x.slice(i).map(function(){return '..';}).concat(y.slice(i)).join('/');},isAbsolute:function(p){return String(p).charAt(0)==='/';}};
    var ngTakAda=function(p){var e=new Error('ENOENT: no such file or directory, '+p);e.code='ENOENT';return e;};
    // Daftar folder game (oct_daftar.json, dibuat saat Buat APK / Uji main): plugin yang memindai folder lewat fs
    // (mis. daftar suara voice/) tetap mendapat isinya. Hanya FOLDER yang dikenali existsSync; file tetap "tidak ada"
    // agar plugin tidak beralih ke readFileSync (tidak tersedia di HP).
    var ngDaftar=null;
    var ngMuatDaftar=function(){if(ngDaftar)return ngDaftar;ngDaftar={d:{'':{}},f:{}};
      try{var x=new XMLHttpRequest();x.open('GET','oct_daftar.json',false);x.send(null);
        if(x.status===200||(x.status===0&&x.responseText)){var a=JSON.parse(x.responseText)||[];
          for(var i=0;i<a.length;i++){var s=String(a[i]).split('/'),jalur='';
            for(var j=0;j<s.length;j++){var nm=s[j],k=(jalur?jalur+'/':'')+nm.toLowerCase();
              if(!ngDaftar.d[jalur])ngDaftar.d[jalur]={};ngDaftar.d[jalur][nm]=1;
              if(j===s.length-1)ngDaftar.f[k]=1;else if(!ngDaftar.d[k])ngDaftar.d[k]={};jalur=k;}}}}catch(e){}
      return ngDaftar;};
    var ngRel=function(p){p=String(p==null?'':p).replace(/\\/g,'/');try{p=decodeURIComponent(p);}catch(e){}
      if(typeof location!=='undefined'&&location.origin&&p.indexOf(location.origin)===0)p=p.slice(location.origin.length);
      p=p.replace(/^file:\/\//,'').replace(/^\/android(\/|$)/,'/').replace(/^(\.\/)+/,'').replace(/^\/+/,'').replace(/\/+$/,'');
      return p.replace(/\/+/g,'/').toLowerCase();};
    var ngFolder=function(p){var D=ngMuatDaftar(),r=ngRel(p);return D.d[r]?r:null;};
    var ngStat=function(dir){return {isDirectory:function(){return dir;},isFile:function(){return !dir;},isSymbolicLink:function(){return false;},
      size:0,mtime:new Date(0),ctime:new Date(0),atime:new Date(0),birthtime:new Date(0),mtimeMs:0};};
    var ngFs={existsSync:function(p){return ngFolder(p)!==null;},readFileSync:function(p){throw ngTakAda(p);},
      statSync:function(p){if(ngFolder(p)!==null)return ngStat(true);if(ngMuatDaftar().f[ngRel(p)])return ngStat(false);throw ngTakAda(p);},
      lstatSync:function(p){return ngFs.statSync(p);},
      readdirSync:function(p){var r=ngFolder(p);return r===null?[]:Object.keys(ngMuatDaftar().d[r]);},writeFileSync:ngNol,appendFileSync:ngNol,
      mkdirSync:ngNol,unlinkSync:ngNol,rmdirSync:ngNol,renameSync:ngNol,copyFileSync:ngNol,
      readFile:function(p,o,cb){cb=typeof o==='function'?o:cb;if(cb)setTimeout(function(){cb(ngTakAda(p));},0);},
      writeFile:function(p,d,o,cb){cb=typeof o==='function'?o:cb;if(cb)setTimeout(function(){cb(null);},0);},
      exists:function(p,cb){if(cb)setTimeout(function(){cb(false);},0);}};
    var ngJendela={on:ngNol,once:ngNol,removeListener:ngNol,removeAllListeners:ngNol,showDevTools:ngNol,closeDevTools:ngNol,
      close:ngNol,focus:ngNol,show:ngNol,hide:ngNol,maximize:ngNol,minimize:ngNol,restore:ngNol,enterFullscreen:ngNol,
      leaveFullscreen:ngNol,toggleFullscreen:ngNol,setAlwaysOnTop:ngNol,resizeTo:ngNol,moveTo:ngNol,isFullscreen:false,title:''};
    var ngModul={fs:ngFs,path:ngPath,os:{platform:function(){return 'android';},homedir:function(){return '/';},
      tmpdir:function(){return '/tmp';},type:function(){return 'Linux';},EOL:'\n'},
      'nw.gui':{Window:{get:function(){return ngJendela;}},App:{quit:ngNol,argv:[],dataPath:'/'},Shell:{openExternal:function(u){try{window.open(u);}catch(e){}}}}};
    var ngRequire=function(nama){ngMatikanNw();var k=String(nama||'').replace(/^node:/,'');return ngModul[k]||ngKosong();};
    ngRequire.__ngerti=true;ngRequire.resolve=function(n){return String(n);};ngRequire.cache={};
    window.require=ngRequire;
    ngMatikanNw();
    var ngN=0,ngT=setInterval(function(){ngMatikanNw();if(++ngN>1200)clearInterval(ngT);},50);
    if(window.addEventListener)window.addEventListener('load',ngMatikanNw,true);
  }"""


# MV menghitung skala layar dari window.innerWidth/innerHeight. Di WebView dengan viewport lebar atau layar berponi,
# nilai itu bisa lebih besar dari area yang terlihat: kanvas tergeser dan terpotong di kanan/bawah. Skala dihitung
# dari document.documentElement.clientWidth/clientHeight (area yang benar-benar terlihat), seperti MZ di HP.
JS_MV_PAS_LAYAR = r"""  (function(){var n=0;function pas(){var G=window.Graphics;
    if(!G||!G._updateRealScale){if(++n<600)setTimeout(pas,100);return;}
    if(G._updateRealScale.__ngerti)return;
    var asli=G._updateRealScale;
    // Di HP game selalu dipaskan ke layar, juga bila "stretch" dimatikan (opsi game/plugin) atau plugin resolusi
    // memakai skala 1: tanpa ini kanvas 1120x630 di layar 820x360 terpotong.
    var f=function(){if(!this._width||!this._height)return asli.apply(this,arguments);
      var d=document.documentElement,vw=d.clientWidth||window.innerWidth,vh=d.clientHeight||window.innerHeight;
      var h=vw/this._width,v=vh/this._height;if(h>=1&&h-0.01<=1)h=1;if(v>=1&&v-0.01<=1)v=1;
      this._realScale=Math.min(h,v);};
    f.__ngerti=1;G._updateRealScale=f;
    try{if(G._canvas){G._updateRealScale();G._updateAllElements();}}catch(e){}}
    pas();if(window.addEventListener){window.addEventListener('load',function(){pas();
      try{if(window.Graphics&&Graphics._canvas){Graphics._updateRealScale();Graphics._updateAllElements();}}catch(e){}},false);}
    // Penjaga: plugin resolusi/layar penuh bisa mengganti _updateRealScale sendiri. Bila kanvas tetap lebih besar dari
    // area yang terlihat, skalanya diperkecil sampai pas (berapa pun cara skala itu dihitung).
    function vp(){var d=document.documentElement||{},w=Math.min(d.clientWidth||1e9,window.innerWidth||1e9),
      h=Math.min(d.clientHeight||1e9,window.innerHeight||1e9),q=window.visualViewport;
      if(q&&q.width&&q.height){w=Math.min(w,q.width);h=Math.min(h,q.height);}return [w,h];}
    function jaga(){var G=window.Graphics;if(!G||!G._canvas||!G._updateAllElements||!G._canvas.getBoundingClientRect)return;
      var r=G._canvas.getBoundingClientRect(),v=vp();if(!r||!r.width||!r.height||v[0]>=1e9)return;
      if(r.width>v[0]+2||r.height>v[1]+2){var k=Math.min(v[0]/r.width,v[1]/r.height);
        G._realScale=(G._realScale||1)*k;try{G._updateAllElements();}catch(e){}}}
    // Halaman game dikunci seukuran layar: tanpa ini halaman bisa lebih lebar/tinggi dari layar dan ikut tergeser
    // (pita hitam di satu sisi, gambar terpotong di sisi lain).
    function kunci(){try{var mv=document.querySelector&&document.querySelector('meta[name="viewport"]'),
      isiM='width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no, viewport-fit=cover';
      if(document.head&&!mv){mv=document.createElement('meta');mv.name='viewport';document.head.appendChild(mv);}
      if(mv&&mv.content!==isiM)mv.content=isiM;
      if(!document.getElementById('ngerti-kunci-layar')){var st=document.createElement('style');
      st.id='ngerti-kunci-layar';st.textContent='html,body{margin:0!important;padding:0!important;width:100%!important;'+
      'height:100%!important;overflow:hidden!important;overscroll-behavior:none}body{position:fixed!important;left:0!important;'+
      'top:0!important;right:0!important;bottom:0!important}';(document.head||document.documentElement).appendChild(st);}
      if(window.scrollX||window.scrollY)window.scrollTo(0,0);
      var se=document.scrollingElement;if(se&&(se.scrollLeft||se.scrollTop)){se.scrollLeft=0;se.scrollTop=0;}}catch(e){}}
    if(typeof document!=='undefined'&&document.readyState==='loading'&&document.addEventListener)document.addEventListener('DOMContentLoaded',kunci,false);else kunci();
    if(window.addEventListener)window.addEventListener('scroll',kunci,true);
    window.__ngertiPasLayar=function(){kunci();var G=window.Graphics;
      if(G&&G._updateRealScale&&!G._updateRealScale.__ngerti){pas();}   // plugin mengganti skala setelah kita: pasang lagi
      jaga();};setInterval(window.__ngertiPasLayar,700);
    if(window.addEventListener)window.addEventListener('resize',function(){setTimeout(window.__ngertiPasLayar,60);},false);
  })();"""


# TyranoScript versi PC sering memakai configSave=file (simpanan lewat fs milik NW.js/Electron). Di WebView tidak ada fs:
# muncul "セーブデータが壊れている…" lalu "この環境はセーブ機能を利用できません". Simpanan "file" dialihkan ke localStorage.
# Dipasang saat DOMContentLoaded (pendengar ini terdaftar lebih dulu dari jQuery, jadi jalan sebelum game dimulai).
JS_TYRANO_SIMPAN = r"""  var ngTySimpan=function(){var $=window.jQuery;if(!$||typeof $.getStorage!=='function'||$.getStorage.__ngerti)return false;
    var web=function(t){return (t==='file'||t==='File')?'webstorage':t;};
    var g=$.getStorage,s=$.setStorage;
    $.getStorage=function(k,t){return g.call(this,k,web(t));};$.getStorage.__ngerti=1;
    if(typeof s==='function'){$.setStorage=function(k,v,t){return s.call(this,k,v,web(t));};}
    try{if(window.TYRANO&&TYRANO.kag&&TYRANO.kag.config&&TYRANO.kag.config.configSave==='file')TYRANO.kag.config.configSave='webstorage';}catch(e){}
    return true;};
  if(document.addEventListener)document.addEventListener('DOMContentLoaded',ngTySimpan,true);
  var ngTyN=0,ngTyT=setInterval(function(){if(ngTySimpan()||++ngTyN>400)clearInterval(ngTyT);},25);"""


# Catatan masalah dari dalam APK (galat JS, file gagal dimuat, keadaan video), dikirim ke pembungkus (OCTAPK.catat)
# dan bisa dibagikan dari menu NgertiGame "Kirim catatan masalah". Tidak melakukan apa pun tanpa pembungkus.
JS_CATAT_APK = r"""  var ngLapor=function(s){try{if(window.OCTAPK&&OCTAPK.catat)OCTAPK.catat(String(s).slice(0,600));}catch(e){}};
  if(window.addEventListener&&typeof document!=='undefined'&&document.addEventListener){
    window.addEventListener('error',function(e){var t=e&&e.target;
      if(t&&t!==window&&t.tagName){ngLapor('gagal memuat '+t.tagName+' '+(t.currentSrc||t.src||t.href||'')+(t.error&&t.error.code?' kode '+t.error.code+' '+(t.error.message||''):''));}
      else if(e){ngLapor('galat '+(e.message||'')+' @'+String(e.filename||'').replace(location.origin,'')+':'+(e.lineno||''));}},true);
    window.addEventListener('unhandledrejection',function(e){try{ngLapor('promise ditolak: '+((e.reason&&(e.reason.stack||e.reason.message))||e.reason));}catch(x){}});
    (function(){var n=0;(function pasang(){var G=window.Graphics;       // RPG Maker: file yang gagal dimuat hanya ditulis di layar
      if(!G||!(G.printError||G.printLoadingError)){if(++n<1200&&window.requestAnimationFrame)requestAnimationFrame(pasang);return;}
      [['printError',function(a){return a[0]+': '+a[1];}],['printLoadingError',function(a){return 'Failed to load: '+a[0];}]].forEach(function(x){
        var f=G[x[0]];if(typeof f==='function')G[x[0]]=function(){try{ngLapor(x[1](arguments));}catch(e){}return f.apply(this,arguments);};});})();})();
    var ngVideo=function(j){return function(e){var t=e.target;if(!t||t.tagName!=='VIDEO')return;
      var r=t.getBoundingClientRect(),cs=window.getComputedStyle?getComputedStyle(t):{};
      var atas=document.elementFromPoint?document.elementFromPoint(r.left+r.width/2,r.top+r.height/2):null;
      ngLapor('video '+j+' '+String(t.currentSrc||t.src||'').replace(location.origin,'')+' '+t.videoWidth+'x'+t.videoHeight+
        ' kotak='+Math.round(r.left)+','+Math.round(r.top)+','+Math.round(r.width)+'x'+Math.round(r.height)+
        ' tampil='+cs.display+'/'+cs.visibility+'/'+cs.opacity+' z='+cs.zIndex+' error='+(t.error?t.error.code:'-')+
        ' paling atas='+(atas?(atas.tagName+'#'+(atas.id||'')+'.'+String(atas.className||'').slice(0,60)):'-'));};};
    ['playing','error','stalled','emptied'].forEach(function(j){document.addEventListener(j,ngVideo(j),true);});
    document.addEventListener('playing',function(e){var t=e.target;if(t&&t.tagName==='VIDEO')setTimeout(function(){ngVideo('1dtk')({target:t});},1000);},true);
  }"""


# Gambar lebih besar dari batas tekstur GPU HP (mis. peta satu gambar/parallax ribuan piksel) tidak tergambar di
# WebGL: layar gelap padahal file ada. Gambar seperti itu diperkecil saat dimuat; ukuran logisnya tetap sama
# (lebar/tinggi Bitmap & tekstur), jadi letak di peta tidak berubah, hanya ketajamannya turun.
JS_MV_GAMBAR_BESAR = r"""  (function(){var n=0,maks=0,dicatat=0;
    function batas(){if(maks)return maks;var m=0;
      try{var R=window.Graphics&&Graphics._renderer,gl=R&&R.gl;if(gl)m=gl.getParameter(gl.MAX_TEXTURE_SIZE)||0;}catch(e){}
      if(!m){try{var c=document.createElement('canvas'),g=c.getContext('webgl')||c.getContext('experimental-webgl');
        if(g){m=g.getParameter(g.MAX_TEXTURE_SIZE)||0;var x=g.getExtension('WEBGL_lose_context');if(x)x.loseContext();}}catch(e){}}
      maks=m>0?m:4096;return maks;}
    function catat(s){try{if(typeof ngLapor==='function')ngLapor(s);}catch(e){}
      try{if(window.OCTUJI&&OCTUJI.lapor&&dicatat<20){dicatat++;OCTUJI.lapor(JSON.stringify({j:'galat',p:s}));}}catch(e){}}
    function pasang(){var B=window.Bitmap;if(!B||!B.prototype||!B.prototype._createBaseTexture){if(++n<600)setTimeout(pasang,50);return;}
      if(B.prototype._createBaseTexture.__ngerti)return;
      var asli=B.prototype._createBaseTexture;
      // Hanya tekstur yang diperkecil; this._image tetap gambar asli, jadi lebar/tinggi Bitmap tidak berubah.
      var f=function(src){var w0=0,h0=0,k0=1;
        try{var w=src&&(src.naturalWidth||src.width),h=src&&(src.naturalHeight||src.height);
          if(w&&h&&src.tagName==='IMG'){var m=batas(),k=Math.min(1,m/w,m/h,Math.sqrt(24000000/(w*h)));
            if(k<0.999||w>m||h>m){h0=h;var c=document.createElement('canvas');
              // dibulatkan ke ATAS (maks batas GPU): dibulatkan ke bawah, ukuran logis jadi kurang < 1 px dari aslinya
              // (mis. 3359.53 dari 3360) dan pixi menolak frame selebar gambar: "frame does not fit inside the base Texture"
              c.width=Math.max(1,Math.min(m,Math.ceil(w*k-1e-6)));c.height=Math.max(1,Math.min(m,Math.ceil(h*k-1e-6)));
              var x=c.getContext('2d');x.imageSmoothingEnabled=true;x.drawImage(src,0,0,c.width,c.height);
              w0=w;k0=k;src=c;
              catat('Gambar terlalu besar untuk HP ('+w+'x'+h+', batas '+m+'), diperkecil ke '+c.width+'x'+c.height+': '+
                decodeURIComponent(String(this._url||'')).replace(location.origin,'').slice(-120));}}}catch(e){}
        var r=asli.call(this,src);
        try{if(w0&&this._baseTexture){var bt=this._baseTexture,res=k0;
          if(bt.setRealSize){bt.setRealSize(src.width,src.height,res);}
          else{bt.resolution=res;if(bt.update)bt.update();}
          bt.width=w0;bt.height=h0;}}catch(e){}         // ukuran logis persis sama dengan gambar asli
        return r;};
      f.__ngerti=1;B.prototype._createBaseTexture=f;}
    pasang();
    if(typeof document!=='undefined'&&document.addEventListener)
      document.addEventListener('webglcontextlost',function(){catat('Konteks WebGL hilang (memori GPU HP habis?): layar bisa jadi gelap.');},true);
  })();"""


# Sentuhan di game RPG Maker hasil port (dipasang sesudah semua plugin dimuat, lihat _js_android):
# 1) fokus: MZ berhenti memperbarui adegan selama halaman tidak berfokus; kanvas memakai preventDefault, jadi ketukan di
#    game tidak mengembalikan fokus. 2) MV: daftar perintah & pilihan cukup satu ketukan seperti MZ. 3) menu buatan plugin/event
#    yang hanya membaca tombol keyboard: bila ketukan tidak ditanggapi, ketuk = OK, usap = arah, ketuk dua jari = batal.
JS_SENTUH_RPGM = r"""  (function(){var W=window;if(typeof document==='undefined'||!document.addEventListener)return;
    var KODE={ok:[13,'Enter'],escape:[27,'Escape'],left:[37,'ArrowLeft'],up:[38,'ArrowUp'],right:[39,'ArrowRight'],down:[40,'ArrowDown']};
    var nyala=true,mulai=null,nSe=0,dicek={},SM,WS;
    try{nyala=localStorage.getItem('ocg_bantu_sentuh')!=='0';}catch(e){}
    W.__OCG_SENTUH__={nyala:function(){return nyala;},atur:function(v){nyala=!!v;try{localStorage.setItem('ocg_bantu_sentuh',nyala?'1':'0');}catch(e){}}};
    function pasang(){SM=W.SceneManager;WS=W.Window_Selectable;
      if(!(SM&&SM._scene&&WS&&W.Window_Command&&W.AudioManager&&W.Game_Interpreter)){if(W.requestAnimationFrame)requestAnimationFrame(pasang);return;}
      if(typeof SM.isGameActive==='function')SM.isGameActive=function(){return !document.hidden;};
      ['playSe','playStaticSe'].forEach(function(k){var a=AudioManager[k];if(typeof a==='function')AudioManager[k]=function(){nSe++;return a.apply(this,arguments);};});
      var GI=W.Game_Interpreter.prototype,c=GI.command111;
      if(c)GI.command111=function(p){var q=p&&typeof p==='object'?p:this._params;
        if(q&&q[0]===11)dicek[q[1]]=Date.now();
        else if(q&&q[0]===12&&/\bInput\s*\./.test(String(q[1]))&&!/TouchInput/.test(String(q[1])))dicek['*']=Date.now();
        return c.apply(this,arguments);};
      if(!W.Utils||Utils.RPGMAKER_NAME!=='MZ')satuKetuk();
      document.addEventListener('touchstart',awal,{passive:true});
      document.addEventListener('touchend',akhir,{passive:true});
      document.addEventListener('touchcancel',function(){mulai=null;},{passive:true});
    }
    function satuKetuk(){var P=WS.prototype,C=W.Window_Command.prototype,ok=P.processOk,pt=C.processTouch;if(!ok||!pt||!P.isTouchedInsideFrame)return;
      P.processOk=function(){this.__ngKetuk=null;return ok.apply(this,arguments);};
      C.processTouch=function(){var T=W.TouchInput,i=this.index(),baru=this.isOpenAndActive()&&T.isTriggered()&&this.isTouchedInsideFrame(),h=pt.apply(this,arguments),k;
        if(!this.isOpenAndActive()){this.__ngKetuk=null;return h;}
        if(baru&&this.index()!==i&&this.index()>=0)this.__ngKetuk={i:this.index(),x:T.x,y:T.y};
        k=this.__ngKetuk;if(!k)return h;
        if(this.index()!==k.i||Math.abs(T.x-k.x)+Math.abs(T.y-k.y)>24)this.__ngKetuk=null;      // jari digeser: memilih saja, seperti aslinya
        else if(!T.isPressed()){this.__ngKetuk=null;if(this.isTouchOkEnabled())this.processOk();}
        return h;};
    }
    // jendela pilihan yang sedang aktif dan memang terlihat di layar; jendela yang disembunyikan plugin tidak dihitung
    function aktif(){var hasil=null,lebar=(W.Graphics&&Graphics.width)||1e9,tinggi=(W.Graphics&&Graphics.height)||1e9;
      (function cari(o,x,y,d){var i,a;if(!o||hasil||d>8||o.visible===false||o.alpha===0)return;x+=o.x||0;y+=o.y||0;
        if(o instanceof WS&&o.active&&(!o.isOpen||o.isOpen())&&!(o.opacity===0&&o.contentsOpacity===0)&&
           x+o.width>0&&y+o.height>0&&x<lebar&&y<tinggi){hasil=o;return;}
        a=o.children||[];for(i=0;i<a.length;i++)cari(a[i],x,y,d+1);})(SM._scene,0,0,0);
      return hasil;}
    function berpindah(){return !!(SM.isSceneChanging&&SM.isSceneChanging());}
    function titik(e){return e.changedTouches&&e.changedTouches[0];}
    function awal(e){var t=titik(e),o=e.target,w;
      try{if(document.hasFocus&&!document.hasFocus())W.focus();}catch(x){}
      if(e.touches&&e.touches.length>1){if(mulai)mulai.jari=e.touches.length;return;}
      if(!nyala||!t||!SM._scene||!/^(canvas|video|body|html|p)$/i.test((o&&o.tagName)||'')){mulai=null;return;}
      w=aktif();mulai={x:t.clientX,y:t.clientY,t:Date.now(),jari:1,se:nSe,s:SM._scene,w:w,i:w?w.index():-1};}
    function akhir(e){var m=mulai,t=titik(e),dx,dy,lama,tombol='';if(e.touches&&e.touches.length)return;mulai=null;if(!m||!t)return;
      dx=t.clientX-m.x;dy=t.clientY-m.y;lama=Date.now()-m.t;if(lama>600)return;
      if(m.jari>1)tombol='escape';
      else if(Math.abs(dx)+Math.abs(dy)<16)tombol=lama<400?'ok':'';
      else if(Math.max(Math.abs(dx),Math.abs(dy))>=32)tombol=Math.abs(dx)>Math.abs(dy)?(dx<0?'left':'right'):(dy<0?'up':'down');
      if(tombol)setTimeout(function(){bantu(m,tombol);},130);}
    // game sudah menanggapi sendiri (bunyi, ganti adegan, pilihan berpindah): jangan ditambah tombol
    function bantu(m,tombol){var w,i;try{
      if(mulai||berpindah()||SM._scene!==m.s||nSe!==m.se)return;
      w=aktif();if(w!==m.w||w&&w.index()!==m.i)return;
      if(w){                                       // jendela pilihan biasa: hanya bila barisnya diketuk tetapi jendelanya mengabaikan sentuhan
        if(tombol!=='ok'||m.jari>1)return;
        i=w.hitIndex?w.hitIndex():w.hitTest&&w.canvasToLocalX?w.hitTest(w.canvasToLocalX(TouchInput.x),w.canvasToLocalY(TouchInput.y)):-1;
        if(!(i>=0))return;
        if(i!==w.index()&&w.select)w.select(i);
      }else{
        if(W.$gameMessage&&$gameMessage.isBusy&&$gameMessage.isBusy())return;
        if(W.Scene_Boot&&m.s instanceof Scene_Boot)return;
        if(W.Scene_Map&&m.s instanceof Scene_Map){  // di peta: hanya saat event berjalan dan event itu sedang memeriksa tombol ini
          if(W.$gamePlayer&&$gamePlayer.canMove&&$gamePlayer.canMove())return;
          if(Date.now()-Math.max(dicek[tombol]||0,tombol==='escape'?dicek.cancel||0:0,dicek['*']||0)>700)return;}
      }
      tekan(tombol);}catch(x){}}
    function tekan(nama){var k=KODE[nama];
      function kirim(j){var e=new KeyboardEvent(j,{key:k[1],code:k[1],keyCode:k[0],which:k[0],bubbles:true,cancelable:true});
        try{Object.defineProperty(e,'keyCode',{get:function(){return k[0];}});Object.defineProperty(e,'which',{get:function(){return k[0];}});}catch(x){}
        document.dispatchEvent(e);}
      kirim('keydown');setTimeout(function(){kirim('keyup');},90);}
    pasang();
  })();"""


def daftar_file_web(nama):
    """Daftar file game (relatif, '/') untuk fs tiruan di HP: tanpa file buatan NgertiGame."""
    return sorted({unicodedata.normalize("NFC", n) for n in nama if n and not n.lower().startswith(("oct_", "js/ocg_"))})


def _js_android(engine, ada_m4a):
    """Skrip kecil yang disisipkan ke index.html: penyesuaian game PC agar jalan di Android."""
    baris = ["/* NgertiGame: penyesuaian game PC untuk Android */", "(function(){", JS_CATAT_APK]
    if engine in ("MV", "MZ"):
        # Khusus RPG Maker: process & require tiruan agar plugin versi PC (NW.js) tidak menghentikan game.
        # TyranoScript TIDAK boleh mendapatkannya: dengan require tiruan Tyrano mengira berjalan di NW.js/Electron
        # (simpanan & jalur file lewat fs) dan berhenti di layar hitam.
        # plugin yang membaca process.versions sebelum mengecek NW.js (mis. SRD_TranslationEngine) tidak crash.
        # mainModule.filename wajib ada: main.js MZ (isPathRandomized) membacanya begitu 'process' berupa objek.
        baris.append("  if(typeof window.process==='undefined'){window.process={versions:{},env:{},argv:[],platform:'android',"
                     "mainModule:{filename:'/android/index.html'},execPath:'',cwd:function(){return '';}};}")
        baris.append(JS_REQUIRE_ANDROID)
        baris.append(JS_MV_PAS_LAYAR)
        baris.append(JS_MV_GAMBAR_BESAR)
        baris.append(JS_SENTUH_RPGM)
    if engine == "TYRANO":
        baris.append(JS_TYRANO_SIMPAN)
    if engine == "MV" and not ada_m4a:
        # MV di HP mencari audio .m4a; build PC biasanya hanya berisi .ogg (WebView Android bisa memutar ogg)
        baris.append("  if(window.AudioManager){AudioManager.audioFileExt=function(){return '.ogg';};}")
    baris.append("})();")
    return "\n".join(baris) + "\n"


# ---------- debug baris berisiko: cek pemakaian di kode game, lompat & panel debug di Uji main ----------
RE_BANDING = re.compile(r"===?|!==?|\bindexOf\s*\(|\bincludes\s*\(|\bmatch\s*\(|\bcase\b|\bstartsWith\s*\(|\bendsWith\s*\(|\bsearch\s*\(")


def _sumber_kode_game(pr):
    """-> [(tempat, teks kode)] dari js/plugins/*.js, plugins.js, dan script event (355/655, kondisi 111, variabel 122)."""
    out = []
    js = ci(pr.root, "js") if pr.root else None
    if js:
        pj = ci(js, "plugins.js")
        if pj:
            out.append(("js/plugins.js", _baca(pr.cadangkan(pj), encoding="utf-8-sig")))
        fol = ci(js, "plugins")
        if fol:
            for f in sorted(os.listdir(fol)):
                if f.lower().endswith(".js"):
                    try:
                        out.append(("js/plugins/" + f, _baca(pr.cadangkan(os.path.join(fol, f)), encoding="utf-8-sig")))
                    except Exception:
                        catat_galat_diam()
    data_dir = ci(pr.root, "data") if pr.root else None
    if data_dir and pr.engine in ("MV", "MZ"):
        for nama in sorted(os.listdir(data_dir)):
            low = nama.lower()
            if not (low.startswith("map") or low in ("commonevents.json", "troops.json")) or not low.endswith(".json"):
                continue
            try:
                teks = _baca(pr.cadangkan(os.path.join(data_dir, nama)), encoding="utf-8-sig")
            except Exception:
                continue
            potong = []
            for m in re.finditer(r'"code":\s*(355|655|111|122)\s*,\s*"indent":\s*\d+\s*,\s*"parameters":\s*(\[[^\]]*\])', teks):
                try:
                    par = json.loads(m.group(2))
                except ValueError:
                    continue
                for v in par:
                    if isinstance(v, str) and len(v) > 2:
                        potong.append(v)
            if potong:
                out.append(("data/" + nama, "\n".join(potong)))
    return out


def cek_rujukan_kode(pr, teks, maks=12):
    """Tempat teks asli dipakai sebagai string di kode game. Bila dibandingkan (=== 'teks', indexOf...),
    menerjemahkannya bisa membuat kondisi game tidak cocok lagi. -> [{tempat, cuplikan, banding}]."""
    t = (teks or "").strip()
    if not t or len(t) > 200:
        return []
    pola = re.compile(r"""(['"`])""" + re.escape(t) + r"""\1""")
    hasil = []
    for tempat, kode in _sumber_kode_game(pr):
        if t not in kode:
            continue
        for m in pola.finditer(kode):
            a = kode.rfind("\n", 0, m.start()) + 1
            b = kode.find("\n", m.end())
            baris = kode[a:b if b >= 0 else len(kode)].strip()
            hasil.append({"tempat": tempat, "cuplikan": baris[:160], "banding": bool(RE_BANDING.search(baris))})
            if len(hasil) >= maks:
                return hasil
    hasil.sort(key=lambda x: not x["banding"])
    return hasil


def cek_sintaks_py(asli, tl):
    """Ren'Py: baris kode Python ($ ... / python:) yang teksnya diterjemahkan masih bisa dibaca Python?
    -> pesan galat atau "" (juga "" bila aslinya memang bukan kode Python)."""
    def bersih(x):
        x = (x or "").strip()
        return x[1:].strip() if x.startswith("$") else x
    if not (asli or "").strip().startswith("$") and not re.search(r"[()=\[\]\"']", asli or ""):
        return ""                                    # teks biasa (huruf Jepang pun sah sebagai nama di Python)
    try:
        compile(bersih(asli), "<asli>", "exec")
    except SyntaxError:
        return ""
    try:
        compile(bersih(tl), "<terjemahan>", "exec")
        return ""
    except SyntaxError as e:
        return f"{e.msg} (kolom {e.offset or '?'})"


def target_uji(pr, e):
    """Tempat baris di game untuk dilompati saat Uji main. -> dict atau None (hanya MV/MZ event & event umum)."""
    if pr.engine not in ("MV", "MZ"):
        return None
    f = str(e.get("file") or "").split("/")[-1]
    p = str(e.get("path") or "")
    m = re.match(r"events/(\d+)/pages/(\d+)/list/(\d+)", p)
    mm = re.match(r"map(\d+)\.json$", f, re.I)
    if m and mm:
        ev, hal, idx = int(m.group(1)), int(m.group(2)), int(m.group(3))
        x = y = 0
        try:
            d = baca_json(pr.cadangkan(os.path.join(ci(pr.root, "data"), f)))
            o = (d.get("events") or [])[ev] or {}
            x, y = int(o.get("x", 0)), int(o.get("y", 0))
        except Exception:
            catat_galat_diam()
        return {"jenis": "map", "map": int(mm.group(1)), "event": ev, "hal": hal, "baris": idx, "x": x, "y": y,
                "ket": f"Map {int(mm.group(1))} · Event {ev} · hal. {hal + 1}"}
    m = re.match(r"(\d+)/list/(\d+)", p)
    if m and f.lower() == "commonevents.json":
        return {"jenis": "umum", "id": int(m.group(1)), "baris": int(m.group(2)), "ket": f"Event umum #{m.group(1)}"}
    return None


def _js_debug_uji(engine, target=None):
    """Panel debug Uji main (MV/MZ): penangkap error, log teks (bisa diubah), switch/variabel, simpan cepat, lompat ke baris."""
    t = json.dumps(target or None, ensure_ascii=False)
    js = (JS_DEBUG_TYRANO if engine == "TYRANO" else JS_DEBUG_RPGM).replace("__TARGET__", t).replace("__NORM__", JS_NORM_UJI)
    return _js_ascii(js)


def _js_ascii(js):
    """Huruf non-ASCII jadi \\uXXXX agar aman walau halaman game tidak menyebut charset."""
    def esc(m):
        c = ord(m.group(0))
        if c > 0xFFFF:
            c -= 0x10000
            return "\\u%04x\\u%04x" % (0xD800 + (c >> 10), 0xDC00 + (c & 0x3FF))
        return "\\u%04x" % c
    return re.sub(r"[^\x00-\x7f]", esc, js)


JS_DEBUG_UMUM = r"""
var D=window.OCT_DEBUG={log:[],pesanI:-1,pesanTl:-1};
var P=window.OCT_PETA||{a:{},t:{},g:{}};P.a=P.a||{};P.t=P.t||{};P.g=P.g||{};
__NORM__
function el(t,c,h){var e=document.createElement(t);if(c)e.style.cssText=c;if(h!=null)e.innerHTML=h;return e}
function esc(s){return String(s==null?"":s).replace(/[&<>"]/g,function(c){return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]})}
function lapor(o){try{OCTUJI.lapor(JSON.stringify(o))}catch(e){}}
var SL={lihat:{},antre:[],lolos:{},nLolos:0,panjang:{},huruf:{},cekHuruf:[],hilang:""};
function kirimLihat(){if(SL.antre.length){lapor({j:"lihat",k:SL.antre});SL.antre=[]}}
setInterval(kirimLihat,4000);window.addEventListener("pagehide",kirimLihat);
document.addEventListener("visibilitychange",function(){if(document.hidden) kirimLihat()});
function keluar(){kirimLihat();try{OCTUJI.keluar()}catch(e){history.back()}}
function bukaEditor(i){kirimLihat();try{OCTUJI.buka(JSON.stringify({i:i}))}catch(e){alert("Perbarui aplikasi untuk memakai fitur ini.")}}
/* teks yang tampil -> nomor baris di hasil ekstrak (dari teks asli atau terjemahan) */
function cari(s){var x=k(s);if(!x) return -1;var i=P.a[x];if(i==null) i=P.t[x];return i==null?-1:i}
function lokasi(){try{var sc=window.SceneManager&&SceneManager._scene;
  if(window.$gameMap&&window.Scene_Map&&sc instanceof Scene_Map){var id=$gameMap.mapId(),inf=window.$dataMapInfos&&$dataMapInfos[id];return "Map "+id+(inf&&inf.name?" "+inf.name:"")}
  return sc&&sc.constructor?String(sc.constructor.name||"").replace(/^Scene_/,"Layar "):""}catch(e){return ""}}
var RX_SUMBER=P.jp?/[぀-ヿ㐀-鿿]/:/[A-Za-z぀-ヿ㐀-鿿]{2}/;
var TD=null;   /* kunci tanpa angka: teks yang sama kecuali angkanya (uang, jumlah) tidak dianggap lolos */
function tanpaAngka(x){return x.replace(/\d+/g,"#")}
function adaTanpaAngka(x){if(!TD){TD={};[P.a,P.t].forEach(function(m){for(var q in m) if(/\d/.test(q)) TD[tanpaAngka(q)]=1})}return !!TD[tanpaAngka(x)]}
function amati(s){
  if(typeof s!=="string"||s.length<1) return -1;
  var i=cari(s);
  if(i>=0){if(!SL.lihat[i]){SL.lihat[i]=1;SL.antre.push(i);if(SL.antre.length>=50) kirimLihat()}return i}
  if(P.lolos&&s.length>=2&&SL.nLolos<400){var x=k(s),xa=tanpaAngka(x);if(x.length>=2&&!SL.lolos[xa]&&RX_SUMBER.test(x)&&!adaTanpaAngka(x)){SL.lolos[xa]=1;SL.nLolos++;lapor({j:"lolos",t:s,lok:lokasi()})}}
  return -1;
}
function ganti(s){if(!P.pratinjau||typeof s!=="string"||s.length<1) return s;var t=P.g[k(s)];return t==null?s:t}
/* nomor baris bila teks yang tampil adalah TERJEMAHAN (dipakai untuk cek kepanjangan & huruf) */
function idTl(s){var i=P.t[k(s)];return i==null?-1:i}
var GAYA="position:fixed;z-index:2147483646;font:14px/1.4 sans-serif;color:#fff;";
function hentikan(x){["touchstart","touchend","touchmove","mousedown","mouseup","keydown","keyup","pointerdown","pointerup","wheel"].forEach(function(n){x.addEventListener(n,function(ev){ev.stopPropagation()})})}
function kotak(judul,isi,tombol){
  var l=el("div",GAYA+"inset:0;background:rgba(0,0,0,.72);display:flex;align-items:center;justify-content:center;padding:14px");
  var k2=el("div","background:#1d2433;border-radius:14px;max-width:560px;width:100%;max-height:88vh;overflow:auto;padding:14px;box-shadow:0 8px 30px #000");
  k2.appendChild(el("div","font-weight:700;font-size:16px;margin-bottom:8px",judul));k2.appendChild(isi);
  var r=el("div","display:flex;gap:8px;flex-wrap:wrap;margin-top:12px");
  (tombol||[]).forEach(function(b){var x=el("button","flex:1;min-width:120px;padding:10px;border:0;border-radius:10px;font-weight:700;background:"+(b[2]||"#3b6ef5")+";color:#fff",esc(b[0]));x.onclick=function(ev){ev.stopPropagation();if(b[1]()!==false) l.remove()};r.appendChild(x)});
  k2.appendChild(r);l.appendChild(k2);hentikan(l);
  document.body.appendChild(l);return l;
}
function tombolMenu(m){var b=el("button","display:block;width:100%;text-align:left;padding:11px;margin:4px 0;border:0;border-radius:10px;background:#2a3348;color:#fff;font-size:14px",esc(m[0]));return b}
/* daftar pilihan dengan kotak cari (peta, barang) */
function pilihDaftar(judul,daftar,pilih){
  var isi=el("div",""),cariI=el("input","width:100%;box-sizing:border-box;padding:9px;border-radius:9px;border:0;margin-bottom:6px;font-size:14px");cariI.placeholder="Cari…";
  var wadah=el("div","");isi.appendChild(cariI);isi.appendChild(wadah);
  function isiUlang(){var q=cariI.value.toLowerCase();wadah.innerHTML="";var n=0;
    daftar.forEach(function(d){if(n>=150||(q&&d.t.toLowerCase().indexOf(q)<0)) return;n++;var b=tombolMenu([d.t]);b.onclick=function(){if(pilih(d)!==false) l.remove()};wadah.appendChild(b)});
    if(!n) wadah.appendChild(el("div","color:#cdd6f4;padding:8px","Tidak ada."))}
  cariI.oninput=isiUlang;var l=kotak(judul,isi,[["Tutup",function(){},"#555"]]);isiUlang();return l;
}
var adaGalat=0;
function galat(pesan){
  lapor({j:"galat",p:String(pesan||"").slice(0,1500)});
  if(adaGalat++>3) return;
  var isi=el("div","");isi.appendChild(el("div","color:#ffb3b3;white-space:pre-wrap;word-break:break-word;font-family:monospace;font-size:12.5px",esc(pesan)));
  if(D.terakhir) isi.appendChild(el("div","margin-top:10px;color:#cdd6f4","Teks terakhir yang tampil:<br><b>"+esc(D.terakhir.t)+"</b>"));
  isi.appendChild(el("div","margin-top:10px;color:#cdd6f4","Biasanya karena terjemahan di baris script/plugin merusak kode (mis. tanda kutip ' di tengah kalimat). Perbaiki baris itu di editor, Masukkan ke game lagi, lalu uji ulang."));
  var tb=[["Kembali ke editor",function(){keluar()},"#d64545"],["Tutup",function(){},"#555"]];
  if(D.terakhir&&D.terakhir.i>=0) tb.unshift(["📝 Buka teks terakhir di editor",function(){bukaEditor(D.terakhir.i)},"#3b6ef5"]);
  kotak("⚠ Game berhenti karena error",isi,tb);
}
window.addEventListener("error",function(ev){galat((ev.message||"Error")+(ev.filename?"\n"+String(ev.filename).split("/").pop()+":"+ev.lineno:""))});
window.addEventListener("unhandledrejection",function(ev){var r=ev.reason;galat(String(r&&r.stack||r))});
function catat(t,i){t=String(t||"");if(!t.trim()) return;if(i==null) i=cari(t);var o={t:t,i:i};D.terakhir=o;
  var a=D.log[D.log.length-1];if(a&&a.t===t) return;D.log.push(o);if(D.log.length>80) D.log.shift()}
/* kotak isian beberapa baris: prompt() hanya satu baris, jadi nama di baris pertama menyatu dengan kalimatnya */
function ubahTeks(o,cb){
  var isi=el("div",""),t=el("textarea","width:100%;box-sizing:border-box;min-height:110px;padding:9px;border-radius:9px;border:0;font:15px/1.4 sans-serif;color:#111;background:#fff");
  t.value=o.t;isi.appendChild(t);
  isi.appendChild(el("div","color:#cdd6f4;margin-top:6px;font-size:12.5px","Perubahan masuk ke editor; berlaku di game setelah Masukkan ke game lagi."));
  kotak("✏️ Ubah terjemahan",isi,[["Simpan",function(){var baru=t.value;
    if(baru.trim()&&baru!==o.t){try{OCTUJI.ubah(JSON.stringify({lama:o.t,baru:baru}));if(cb) cb(baru)}catch(e){alert("Tidak bisa menyimpan: "+e);return false}}},"#2f8f5b"],["Batal",function(){},"#555"]]);
}
function bukaBaris(o){
  var isi=el("div","");isi.appendChild(el("div","white-space:pre-wrap;padding:8px;background:#2a3348;border-radius:9px",esc(o.t)));
  if(o.i<0) isi.appendChild(el("div","color:#cdd6f4;margin-top:8px","Teks ini tidak ditemukan di hasil ekstrak (dibuat plugin/kode game). Kalau masih bahasa asli, teks ini dicatat sebagai teks lolos."));
  var tb=[];if(o.i>=0) tb.push(["📝 Buka di editor",function(){bukaEditor(o.i)},"#3b6ef5"]);
  tb.push(["✏️ Ubah di sini",function(){ubahTeks(o)},"#2f8f5b"],["Tutup",function(){},"#555"]);
  kotak("Baris di layar",isi,tb);
}
function bukaLog(){
  var isi=el("div","");
  if(!D.log.length) isi.appendChild(el("div","color:#cdd6f4","Belum ada teks yang tampil."));
  D.log.slice().reverse().forEach(function(o){
    var b=el("div","padding:8px;border-bottom:1px solid #334;white-space:pre-wrap;cursor:pointer",esc(o.t)+(o.i>=0?' <span style="color:#8fb3ff;font-size:12px">· ada di editor</span>':''));
    b.onclick=function(){l.remove();bukaBaris(o)};isi.appendChild(b)});
  var l=kotak("📜 Teks barusan (ketuk untuk membuka / mengubah)",isi,[["Tutup",function(){},"#555"]]);
}
/* notifikasi singkat di pojok kiri bawah yang tidak menghentikan game */
var TS=null;
function toast(h,warna){if(!document.body) return;
  if(!TS){TS=el("div",GAYA+"left:8px;bottom:8px;display:flex;flex-direction:column;gap:6px;max-width:72vw;pointer-events:none");document.body.appendChild(TS);jagaAtas(TS)}
  var b=el("div","background:"+(warna||"rgba(20,30,50,.88)")+";padding:7px 10px;border-radius:9px;font-size:13px;box-shadow:0 2px 10px rgba(0,0,0,.5);transition:opacity .4s",h);
  TS.appendChild(b);while(TS.children.length>4) TS.removeChild(TS.firstChild);
  setTimeout(function(){b.style.opacity="0";setTimeout(function(){if(b.parentNode) b.parentNode.removeChild(b)},450)},3600)}
/* ---- pantau switch / variabel: notifikasi tiap kali nilainya berubah (atau jeda game dengan alert) ---- */
var PV={mode:"mati",ids:{},jeda:false,riwayat:[],t:{},antre:[]};
try{var svp=JSON.parse(localStorage.getItem("oct_pantau")||"null");if(svp){PV.mode=svp.mode||"mati";PV.ids=svp.ids||{};PV.jeda=!!svp.jeda}}catch(e){}
function simpanPV(){try{localStorage.setItem("oct_pantau",JSON.stringify({mode:PV.mode,ids:PV.ids,jeda:PV.jeda}))}catch(e){}}
function dipantau(kunci){return PV.mode==="semua"||(PV.mode==="pilih"&&!!PV.ids[kunci])}
function nilaiTeks(v){if(v===true) return "ON";if(v===false) return "OFF";if(v==null) return "(kosong)";
  var s;try{s=typeof v==="object"?JSON.stringify(v):String(v)}catch(e){s=String(v)}return s.length>40?s.slice(0,40)+"…":s}
function berubah(kunci,nama,lama,baru,asal){
  if(PV.mode==="mati"||!dipantau(kunci)) return;
  var a=nilaiTeks(lama),b=nilaiTeks(baru);if(a===b) return;
  var o={k:kunci,n:String(nama||""),a:a,b:b,s:asal||lokasi()||"",w:Date.now()};
  PV.riwayat.push(o);if(PV.riwayat.length>200) PV.riwayat.shift();PV.antre.push(o);
  var now=Date.now();if(PV.t[kunci]&&now-PV.t[kunci]<1000) return;   /* event paralel: maks 1 notifikasi/detik per kunci */
  PV.t[kunci]=now;
  if(PV.jeda&&PV.mode==="pilih"){alert("Berubah: "+kunci+(o.n?" "+o.n:"")+"\n"+a+"  ->  "+b+(o.s?"\n\nDari: "+o.s:"")+"\n\nGame dijeda sampai OK ditekan.");return}
  toast("🔀 <b>"+esc(kunci)+"</b>"+(o.n?" "+esc(o.n):"")+": "+esc(a)+" → <b>"+esc(b)+"</b>"+(o.s?'<br><span style="color:#9fb3d9;font-size:11.5px">'+esc(o.s)+"</span>":""));
}
setInterval(function(){if(PV.antre.length){lapor({j:"var",v:PV.antre.slice(-50)});PV.antre=[]}},2000);
function bukaRiwayatVar(){
  var isi=el("div","");
  if(!PV.riwayat.length) isi.appendChild(el("div","color:#cdd6f4","Belum ada perubahan yang tercatat. Nyalakan pantau dulu."));
  PV.riwayat.slice().reverse().forEach(function(o){var d=new Date(o.w);
    isi.appendChild(el("div","padding:7px;border-bottom:1px solid #334;font-size:13px",'<span style="color:#9fb3d9">'+("0"+d.getHours()).slice(-2)+":"+("0"+d.getMinutes()).slice(-2)+":"+("0"+d.getSeconds()).slice(-2)+"</span> <b>"+esc(o.k)+"</b> "+esc(o.n)+": "+esc(o.a)+" → <b>"+esc(o.b)+"</b>"+(o.s?'<br><span style="color:#9fb3d9;font-size:11.5px">'+esc(o.s)+"</span>":"")))});
  kotak("📒 Riwayat perubahan ("+PV.riwayat.length+")",isi,[["Kosongkan",function(){PV.riwayat=[]}, "#555"],["Tutup",function(){},"#555"]]);
}
/* norm(teks) -> kunci baku (mis. "s12" -> "S12"), atau null bila tidak sah; contoh = petunjuk penulisan */
function menuPantau(norm,contoh){
  var isi=el("div","");
  var info=el("div","color:#cdd6f4;font-size:13px;margin-bottom:6px","Notifikasi muncul di pojok kiri bawah setiap kali nilai yang dipantau berubah, lengkap dengan asal perubahannya.");isi.appendChild(info);
  var mode={mati:"Mati",pilih:"Hanya yang dipilih",semua:"Semua (bisa ramai)"};
  var m=[["🎚 Mode: "+mode[PV.mode]+" (ketuk untuk ganti)",function(){PV.mode=PV.mode==="mati"?"pilih":PV.mode==="pilih"?"semua":"mati";simpanPV();menuPantau(norm,contoh)}],
    ["➕ Tambah yang dipantau ("+contoh+")",function(){var t=prompt("Tulis yang dipantau, pisahkan koma ("+contoh+"):","");if(!t) return menuPantau(norm,contoh);
      var salah=[];t.split(",").forEach(function(x){x=x.trim();if(!x) return;var n=norm(x);if(n) PV.ids[n]=1;else salah.push(x)});
      if(salah.length) alert("Tidak dikenali: "+salah.join(", "));if(PV.mode==="mati") PV.mode="pilih";simpanPV();menuPantau(norm,contoh)}],
    ["⏸ Jeda game dengan alert saat berubah: "+(PV.jeda?"YA":"tidak")+" (hanya mode dipilih)",function(){PV.jeda=!PV.jeda;simpanPV();menuPantau(norm,contoh)}],
    ["📒 Riwayat perubahan ("+PV.riwayat.length+")",bukaRiwayatVar]];
  var ids=Object.keys(PV.ids);
  if(ids.length) m.push(["🗑 Hapus semua yang dipilih ("+ids.join(", ").slice(0,60)+")",function(){PV.ids={};simpanPV();menuPantau(norm,contoh)}]);
  m.forEach(function(x){var b=tombolMenu(x);b.onclick=function(){l.remove();x[1]()};isi.appendChild(b)});
  var l=kotak("👁 Pantau perubahan variabel",isi,[["Tutup",function(){},"#555"]]);
}
var tbl,tbPesan;
/* Ukuran layar yang dilihat game: untuk melacak tampilan yang terpotong/bergeser (kirim tangkapan layar panel ini) */
function infoLayar(){var d=document.documentElement||{},q=window.visualViewport,G=window.Graphics,r=null,o=[];
  function b(x){return Math.round(x*10)/10}
  o.push("Layar: inner "+innerWidth+"x"+innerHeight+", client "+d.clientWidth+"x"+d.clientHeight+
    (q?", visual "+b(q.width)+"x"+b(q.height)+" @"+b(q.offsetLeft)+","+b(q.offsetTop):"")+", dpr "+b(window.devicePixelRatio||1)+
    ", screen "+screen.width+"x"+screen.height);
  if(G){try{r=G._canvas&&G._canvas.getBoundingClientRect()}catch(e){}
    o.push("Game: "+G._width+"x"+G._height+" skala "+b(G._realScale||0)+(G._stretchEnabled===false?" (stretch mati)":"")+
      (G._updateRealScale&&G._updateRealScale.__ngerti?" [pas]":" [skala diganti plugin]")+
      (r?", kanvas "+b(r.left)+","+b(r.top)+" "+b(r.width)+"x"+b(r.height):""))}
  o.push("Penjaga: "+(window.__ngertiPasLayar?"aktif":"tidak ada"));
  return o.join("\n")}
/* RPG Maker MV meng-nol-kan z-index semua elemen saat grafis dimulai: tombol dijaga tetap di atas kanvas */
function jagaAtas(x){setInterval(function(){if(x.style.zIndex!=="2147483646") x.style.zIndex="2147483646"},700)}
function tombolDebug(menu,pesanSekarang){
  if(tbl) return;tbl=el("div",GAYA+"top:6px;right:6px;width:38px;height:38px;border-radius:19px;background:rgba(30,40,60,.55);display:flex;align-items:center;justify-content:center;font-size:20px;opacity:.75","🐞");
  hentikan(tbl);
  tbl.onclick=function(ev){ev.stopPropagation();var isi=el("div","");
    menu().forEach(function(m){var b=tombolMenu(m);b.onclick=function(){l.remove();m[1]()};isi.appendChild(b)});
    isi.appendChild(el("div","font-size:11px;opacity:.8;margin-top:8px;white-space:pre-wrap;word-break:break-all",esc(infoLayar())));
    var l=kotak("🐞 Debug uji main"+(P.pratinjau?" (pratinjau)":""),isi,[["Selesai uji",function(){keluar()},"#d64545"],["Tutup",function(){},"#555"]])};
  document.body.appendChild(tbl);jagaAtas(tbl);
  if(pesanSekarang){
    tbPesan=el("div",GAYA+"top:6px;right:50px;width:38px;height:38px;border-radius:19px;background:rgba(40,90,200,.7);display:none;align-items:center;justify-content:center;font-size:19px","📝");
    hentikan(tbPesan);tbPesan.onclick=function(ev){ev.stopPropagation();var o=pesanSekarang();if(o) bukaBaris(o)};document.body.appendChild(tbPesan);jagaAtas(tbPesan);
    setInterval(function(){var o=null;try{o=pesanSekarang()}catch(e){}tbPesan.style.display=o?"flex":"none"},350);
  }
}
"""

JS_DEBUG_RPGM = r"""/* NgertiGame: panel debug uji main (RPG Maker MV/MZ) */
(function(){
var T=__TARGET__;
""" + JS_DEBUG_UMUM + r"""
var tunggu=false,sudahLompat=false,turbo=1,lewati=false,cariTempat=false;
function jalankanTarget(dariAwal){
  if(!T||!window.$gameMap) return;
  if(T.jenis==="umum"){
    var ce=$dataCommonEvents[T.id];if(!ce){alert("Event umum tidak ditemukan.");return}
    $gameMap._interpreter.setup(ce.list,0);if(!dariAwal) $gameMap._interpreter._index=T.baris;return;
  }
  if($gameMap.mapId()!==T.map){tunggu=dariAwal?"awal":"baris";$gamePlayer.reserveTransfer(T.map,T.x,T.y,2,0);return}
  var ev=$dataMap.events[T.event],pg=ev&&ev.pages[T.hal];if(!pg){alert("Event tidak ditemukan di peta ini.");return}
  $gameMap._interpreter.setup(pg.list,T.event);if(!dariAwal) $gameMap._interpreter._index=T.baris;
}
function mulaiTarget(){
  if(!T||sudahLompat) return;sudahLompat=true;
  if(T.jenis==="map"){tunggu="baris";DataManager.setupNewGame();$gamePlayer.reserveTransfer(T.map,T.x,T.y,2,0);SceneManager.goto(Scene_Map)}
  else{DataManager.setupNewGame();SceneManager.goto(Scene_Map);tunggu="umum"}
}
function diPeta(){return window.$gameMap&&window.Scene_Map&&SceneManager._scene instanceof Scene_Map}
function swvar(){
  var id=prompt("Nomor switch (S12) atau variabel (V5):","S1");if(!id) return;var m=/^([SV])\s*(\d+)$/i.exec(id.trim());if(!m){alert("Tulis S nomor atau V nomor.");return}
  var n=+m[2];
  if(m[1].toUpperCase()==="S"){var nm=($dataSystem.switches[n]||"");var v=$gameSwitches.value(n);if(confirm("Switch "+n+" "+nm+" sekarang "+(v?"ON":"OFF")+". Ubah jadi "+(v?"OFF":"ON")+"?")) $gameSwitches.setValue(n,!v)}
  else{var nv=($dataSystem.variables[n]||"");var b=prompt("Variabel "+n+" "+nv+" = "+$gameVariables.value(n)+". Nilai baru:",String($gameVariables.value(n)));if(b!=null&&b!=="") $gameVariables.setValue(n,isNaN(+b)?b:+b)}
}
function simpanCepat(){
  try{$gameSystem.onBeforeSave();var r=DataManager.saveGame(1);
    if(r&&r.then) r.then(function(){alert("Tersimpan di slot 1.")},function(e){alert("Gagal menyimpan: "+e)});else alert(r?"Tersimpan di slot 1.":"Gagal menyimpan.")}
  catch(e){alert("Belum bisa menyimpan di layar ini: "+e.message)}
}
/* ---- alat penguji ---- */
function teleport(){
  if(!diPeta()){alert("Mulai permainan dulu (masuk ke peta), lalu pakai teleport.");return}
  var d=[];(window.$dataMapInfos||[]).forEach(function(m){if(m) d.push({t:m.id+" · "+(m.name||"(tanpa nama)"),id:m.id})});
  pilihDaftar("🗺 Teleport ke peta",d,function(x){cariTempat=true;$gamePlayer.reserveTransfer(x.id,$gamePlayer.x,$gamePlayer.y,2,0)});
}
function tempatAman(){
  var x0=$gamePlayer.x,y0=$gamePlayer.y,w=$gameMap.width(),h=$gameMap.height();
  function bisa(x,y){return x>=0&&y>=0&&x<w&&y<h&&$gameMap.isPassable(x,y,2)&&!$gameMap.eventsXy(x,y).length}
  if(bisa(x0,y0)) return;
  for(var r=1;r<Math.max(w,h);r++) for(var dx=-r;dx<=r;dx++) for(var dy=-r;dy<=r;dy++){
    if(Math.max(Math.abs(dx),Math.abs(dy))!==r) continue;var x=Math.min(w-1,Math.max(0,Math.floor(w/2)))+dx,y=Math.min(h-1,Math.max(0,Math.floor(h/2)))+dy;
    if(bisa(x,y)){$gamePlayer.locate(x,y);return}}
}
function uangBarang(){
  if(!window.$gameParty||!diPeta()){alert("Mulai permainan dulu (masuk ke peta).");return}
  var isi=el("div","");
  var m=[["💰 Tambah uang",function(){var n=prompt("Tambah uang berapa? (sekarang "+$gameParty.gold()+")","1000");if(n&&!isNaN(+n)) $gameParty.gainGold(+n)}],
    ["🎒 Tambah barang / senjata / pelindung",function(){
      var d=[];[[window.$dataItems,"Barang"],[window.$dataWeapons,"Senjata"],[window.$dataArmors,"Pelindung"]].forEach(function(p){(p[0]||[]).forEach(function(o){if(o&&o.name) d.push({t:p[1]+" · "+o.name,o:o})})});
      pilihDaftar("🎒 Pilih (ketuk = +1)",d,function(x){$gameParty.gainItem(x.o,1);try{SoundManager.playShop()}catch(e){}return false})}]];
  m.forEach(function(x){var b=tombolMenu(x);b.onclick=function(){l.remove();x[1]()};isi.appendChild(b)});
  var l=kotak("💰 Uang & barang",isi,[["Tutup",function(){},"#555"]]);
}
function tanpaTekan(fn){
  var ti=window.TouchInput||{},cs=ti._currentState,simpan=[window.Input&&Input._pressedTime,ti._triggered,ti._cancelled,cs&&cs.triggered,cs&&cs.cancelled];
  if(window.Input) Input._pressedTime=Math.max(1,Input._pressedTime||0);ti._triggered=false;ti._cancelled=false;if(cs){cs.triggered=false;cs.cancelled=false}
  try{fn()}finally{if(window.Input) Input._pressedTime=simpan[0];ti._triggered=simpan[1];ti._cancelled=simpan[2];if(cs){cs.triggered=simpan[3];cs.cancelled=simpan[4]}}
}
/* ---- pratinjau: bungkus baris agar muat di jendela ---- */
function polos(s){return String(s).replace(/\\[A-Za-z]+(?:\[[^\]]*\]|<[^>]*>)?|\\[{}.|!><^$\\]/g,"")}
function bungkus(win,t,lebar){
  if(!(lebar>60)||!win.textWidth) return t;
  return String(t).split("\n").map(function(p){var kata=p.split(" "),out=[],cur="";
    kata.forEach(function(w){var c=cur?cur+" "+w:w;if(cur&&win.textWidth(polos(c))>lebar){out.push(cur);cur=w}else cur=c});out.push(cur);return out.join("\n")}).join("\n");
}
function lebarPesan(win){var ada=window.$gameMessage&&$gameMessage.faceName()!=="";var fw=ada?(window.ImageManager&&ImageManager.faceWidth?ImageManager.faceWidth+20:168):0;return win.contentsWidth()-fw-6}
function gantiData(o,d){
  if(!o||typeof o!=="object"||d>6) return;
  if(Array.isArray(o)){for(var i=0;i<o.length;i++){if(typeof o[i]==="string") o[i]=ganti(o[i]);else gantiData(o[i],d+1)}return}
  for(var key in o){if(!o.hasOwnProperty(key)||key==="note"||key==="list"||key==="events"||key==="parameters") continue;
    var v=o[key];if(typeof v==="string") o[key]=ganti(v);else gantiData(v,d+1)}
}
/* ---- huruf yang tidak ada di font game (jadi kotak kosong) ---- */
var kanvas=null;
function adaHuruf(face,c){
  if(!kanvas) kanvas=document.createElement("canvas").getContext("2d");
  function w(f){kanvas.font="28px "+f;return kanvas.measureText(c).width}
  var m=w("monospace"),s=w("serif");if(m===s) return true;
  return !(w(face+",monospace")===m&&w(face+",serif")===s);
}
function antreHuruf(teks,face){
  if(!face) return;var s=String(teks);
  for(var j=0;j<s.length;j++){var c=s.charAt(j),kd=s.charCodeAt(j);
    if(kd<128||(kd>=0x3040&&kd<=0x9fff)||(kd>=0xff00&&kd<=0xffef)||(kd>=0xd800&&kd<=0xdfff)||SL.huruf[c]) continue;SL.huruf[c]=1;SL.cekHuruf.push([c,face])}
}
setInterval(function(){
  if(!SL.cekHuruf.length) return;if(window.Graphics&&Graphics.isFontLoaded&&!Graphics.isFontLoaded("GameFont")) return;
  var h="",f="";SL.cekHuruf.splice(0,40).forEach(function(x){try{if(!adaHuruf(x[1],x[0])){h+=x[0];f=x[1]}}catch(e){}});
  if(h){SL.hilang+=h;lapor({j:"font",h:h,f:f})}
},3000);
function laporPanjang(i,lebih,win){if(i<0||lebih<3) return;var k2=i+"";if(SL.panjang[k2]>=lebih) return;SL.panjang[k2]=lebih;lapor({j:"panjang",i:i,lebih:Math.round(lebih),w:win&&win.constructor?win.constructor.name:""})}
function pasang(){
  if(!(window.SceneManager&&window.Scene_Map&&window.Game_Message&&window.Window_Message&&window.Window_Base&&window.DataManager&&window.Bitmap)) return false;
  if(window.Graphics&&Graphics.printError){var pe=Graphics.printError;Graphics.printError=function(n,m,e){galat((n||"")+": "+(m||"")+(e&&e.stack?"\n"+String(e.stack).split("\n").slice(0,4).join("\n"):""));return pe.apply(this,arguments)}}
  var WB=Window_Base.prototype,WM=Window_Message.prototype;
  /* semua teks berkode (pesan, deskripsi, pilihan, nama) lewat convertEscapeCharacters */
  var cec=WB.convertEscapeCharacters;WB.convertEscapeCharacters=function(text){
    if(typeof text==="string"&&text&&!this._octUkur){var i=amati(text);this._octI=i;var g=ganti(text);
      if(g!==text){if(this instanceof Window_Message) g=bungkus(this,g,lebarPesan(this));else if(window.Window_Help&&this instanceof Window_Help) g=bungkus(this,g,this.contentsWidth()-4);text=g}
      if(this.contents&&idTl(text)>=0) antreHuruf(text,this.contents.fontFace)}
    return cec.call(this,text)};
  /* teks polos (nama barang, menu, angka) */
  var bdt=Bitmap.prototype.drawText;Bitmap.prototype.drawText=function(text){
    if(typeof text==="string"&&text.length>=2){amati(text);var g=ganti(text);if(g!==text){var a=Array.prototype.slice.call(arguments);a[0]=g;return bdt.apply(this,a)}}
    return bdt.apply(this,arguments)};
  var wdt=WB.drawText;WB.drawText=function(text,x,y,maxWidth){
    var t=ganti(text);
    if(typeof t==="string"&&t.length>=2&&maxWidth>0&&this.textWidth){var i=idTl(t);if(i>=0){var lb=this.textWidth(t)-maxWidth;if(lb>2) laporPanjang(i,lb,this);if(this.contents) antreHuruf(t,this.contents.fontFace)}}
    return wdt.apply(this,arguments)};
  var wdx=WB.drawTextEx;WB.drawTextEx=function(text,x,y){
    var r=wdx.apply(this,arguments);
    try{if(typeof text==="string"&&this.contents&&y<this.contents.height&&!(this instanceof Window_Message)&&typeof r==="number"){
      var lb=(x||0)+r-this.contentsWidth();if(lb>2) laporPanjang(idTl(ganti(text)),lb,this)}}catch(e){}
    return r};
  var tw=WB.textWidthEx;if(tw) WB.textWidthEx=function(){this._octUkur=true;try{return tw.apply(this,arguments)}finally{this._octUkur=false}};
  function cekPesan(win,ts){try{if(ts&&D.pesanTl>=0){var lb=ts.x-win.contentsWidth();if(lb>2) laporPanjang(D.pesanTl,lb,win)}}catch(e){}}
  var pnl=WB.processNewLine;WB.processNewLine=function(ts){if(this instanceof Window_Message) cekPesan(this,ts);return pnl.apply(this,arguments)};
  if(WM.onEndOfText){var eot=WM.onEndOfText;WM.onEndOfText=function(){cekPesan(this,this._textState);return eot.apply(this,arguments)}}
  var sm=WM.startMessage;WM.startMessage=function(){try{var t=$gameMessage.allText(),g=ganti(t);D.pesanI=cari(t);D.pesanTl=idTl(g);catat(g,D.pesanI)}catch(e){}return sm.apply(this,arguments)};
  var tm=WM.terminateMessage;if(tm) WM.terminateMessage=function(){D.pesanI=-1;D.pesanTl=-1;return tm.apply(this,arguments)};
  var sc=Game_Message.prototype.setChoices;Game_Message.prototype.setChoices=function(c){try{(c||[]).forEach(function(x){catat(ganti(x))})}catch(e){}return sc.apply(this,arguments)};
  /* lewati dialog */
  if(WM.updateShowFast){var usf=WM.updateShowFast;WM.updateShowFast=function(){if(lewati){this._showFast=true;this._lineShowFast=true}return usf.apply(this,arguments)}}
  if(WM.isTriggered){var itr=WM.isTriggered;WM.isTriggered=function(){return lewati||itr.apply(this,arguments)}}
  /* turbo */
  var us=SceneManager.updateScene;SceneManager.updateScene=function(){us.apply(this,arguments);
    if(turbo>1&&this._scene&&this.isCurrentSceneStarted&&this.isCurrentSceneStarted()){var s=this._scene;tanpaTekan(function(){for(var n=1;n<turbo;n++) s.update()})}};
  /* pratinjau: database diterjemahkan saat dimuat (file game tidak diubah) */
  if(P.pratinjau&&DataManager.onLoad){var ol=DataManager.onLoad;DataManager.onLoad=function(o){try{if(o&&o!==window.$dataMap&&!(Array.isArray(o)&&o[1]&&o[1].list)) gantiData(o,0)}catch(e){}return ol.apply(this,arguments)}}
  if(window.Scene_Title){var st=Scene_Title.prototype.start;Scene_Title.prototype.start=function(){st.apply(this,arguments);if(T&&!sudahLompat){var s=this;setTimeout(function(){if(SceneManager._scene===s) mulaiTarget()},400)}}}
  var ms=Scene_Map.prototype.start;Scene_Map.prototype.start=function(){ms.apply(this,arguments);
    if(cariTempat){cariTempat=false;try{tempatAman()}catch(e){}}
    if(tunggu&&T){var t=tunggu;if(T.jenis!=="map"||$gameMap.mapId()===T.map){tunggu=false;setTimeout(function(){jalankanTarget(t==="awal")},300)}}};
  /* pantau switch/variabel/self switch + asal perubahan (event & baris yang sedang dijalankan) */
  var CUR=null;
  if(window.Game_Interpreter){var gec=Game_Interpreter.prototype.executeCommand;Game_Interpreter.prototype.executeCommand=function(){var lm=CUR;CUR=this;try{return gec.apply(this,arguments)}finally{CUR=lm}}}
  function asal(){try{if(CUR){var ev=CUR._eventId,mp=CUR._mapId||($gameMap&&$gameMap.mapId());
    var nm=ev&&window.$dataMap&&$dataMap.events&&$dataMap.events[ev]?$dataMap.events[ev].name:"";
    return (ev?"Map "+mp+" · Event "+ev+(nm?" "+nm:""):"Event umum / paralel")+" · baris "+((CUR._index||0)+1)}}catch(e){}var lk=lokasi();return (lk?lk+" · ":"")+"plugin/skrip"}
  if(window.Game_Switches){var gsv=Game_Switches.prototype.setValue;Game_Switches.prototype.setValue=function(id){var a=this.value(id);var r=gsv.apply(this,arguments);
    try{if(PV.mode!=="mati") berubah("S"+id,window.$dataSystem&&$dataSystem.switches[id],a,this.value(id),asal())}catch(e){}return r}}
  if(window.Game_Variables){var gvv=Game_Variables.prototype.setValue;Game_Variables.prototype.setValue=function(id){var a=this.value(id);var r=gvv.apply(this,arguments);
    try{if(PV.mode!=="mati") berubah("V"+id,window.$dataSystem&&$dataSystem.variables[id],a,this.value(id),asal())}catch(e){}return r}}
  if(window.Game_SelfSwitches){var gss=Game_SelfSwitches.prototype.setValue;Game_SelfSwitches.prototype.setValue=function(key){var a=this.value(key);var r=gss.apply(this,arguments);
    try{if(PV.mode!=="mati") berubah("SS"+[].concat(key).join("/"),"self switch",a,this.value(key),asal())}catch(e){}return r}}
  function normRpgm(x){var m=/^(S|V)\s*(\d+)$/i.exec(x);if(m) return m[1].toUpperCase()+(+m[2]);m=/^SS\s*(\d+)\s*\/\s*(\d+)\s*\/\s*([ABCD])$/i.exec(x);return m?"SS"+(+m[1])+"/"+(+m[2])+"/"+m[3].toUpperCase():null}
  tombolDebug(function(){var m=[];
    if(T) m.push(["▶ Lompat ke baris yang diuji ("+T.ket+")",function(){jalankanTarget(false)}],["⏮ Jalankan event itu dari awal",function(){jalankanTarget(true)}]);
    m.push(["📜 Teks barusan ("+D.log.length+"): buka di editor / ubah",bukaLog],
      ["⏩ Turbo: "+turbo+"× (ketuk untuk ganti)",function(){turbo=turbo>=4?1:turbo*2}],
      ["⏭ Lewati dialog otomatis: "+(lewati?"NYALA":"mati"),function(){lewati=!lewati}],
      ["🗺 Teleport ke peta",teleport],["💰 Uang & barang",uangBarang],
      ["🔀 Switch / variabel",swvar],
      ["👁 Pantau perubahan switch/variabel: "+({mati:"mati",pilih:Object.keys(PV.ids).length+" dipilih",semua:"semua"}[PV.mode]),function(){menuPantau(normRpgm,"S12, V5, SS3/12/A")}],
      ["💾 Simpan cepat (slot 1)",simpanCepat]);
    if(SL.hilang) m.push(["🔤 Huruf tidak ada di font game: "+SL.hilang,function(){alert("Huruf ini tampil sebagai kotak kosong di game: "+SL.hilang+"\nSaat Uji main ditutup, aplikasi menawarkan untuk menggantinya dengan huruf yang aman.")}]);
    return m},
    function(){if(window.$gameMessage&&$gameMessage.isBusy()&&D.terakhir&&D.pesanI>=0) return D.terakhir;return null});
  return true;
}
(function coba(n){if(!pasang()&&n<400) setTimeout(function(){coba(n+1)},50)})(0);
})();
"""

JS_DEBUG_TYRANO = r"""/* NgertiGame: panel debug uji main (TyranoScript) */
(function(){
var T=__TARGET__;
""" + JS_DEBUG_UMUM + r"""
function pasang(){
  if(!(window.TYRANO&&TYRANO.kag&&TYRANO.kag.ftag)) return false;
  try{var mt=TYRANO.kag.ftag.master_tag.text,asli=mt.start;mt.start=function(pm){try{if(pm&&typeof pm.val==="string"){var i=amati(pm.val);catat(pm.val,i)}}catch(e){}return asli.apply(this,arguments)}}catch(e){}
  /* pantau f.* / sf.*: dibandingkan tiap 400 ms (Tyrano menulis variabel langsung lewat eval) */
  var potret={};
  function asalTy(){try{var st=TYRANO.kag.stat;return (st.current_scenario||"")+" · baris "+((st.current_line|0)+1)}catch(e){return ""}}
  function ambil(){var o={};try{var f=TYRANO.kag.stat.f||{};for(var a in f) o["f."+a]=nilaiTeks(f[a])}catch(e){}
    try{var sf=(TYRANO.kag.variable&&TYRANO.kag.variable.sf)||{};for(var b in sf) o["sf."+b]=nilaiTeks(sf[b])}catch(e){}return o}
  setInterval(function(){if(PV.mode==="mati"){potret=null;return}var baru=ambil();
    if(potret){for(var kk in baru) if(potret[kk]!==baru[kk]) berubah(kk,"",potret[kk]==null?null:potret[kk],baru[kk],asalTy());
      for(var kl in potret) if(!(kl in baru)) berubah(kl,"",potret[kl],null,asalTy())}
    potret=baru},400);
  function normTy(x){x=x.replace(/^\s+|\s+$/g,"");return /^(f|sf)\.[\w$.\[\]]+$/.test(x)?x:(/^[A-Za-z_$][\w$]*$/.test(x)?"f."+x:null)}
  tombolDebug(function(){var m=[["📜 Teks barusan ("+D.log.length+"): buka di editor / ubah",bukaLog],
      ["👁 Pantau perubahan variabel: "+({mati:"mati",pilih:Object.keys(PV.ids).length+" dipilih",semua:"semua"}[PV.mode]),function(){menuPantau(normTy,"f.nama, sf.clear")}]];
    if(T&&T.storage) m.unshift(["▶ Buka skenario "+T.storage,function(){try{TYRANO.kag.ftag.startTag("jump",{storage:T.storage})}catch(e){alert(e.message)}}]);return m},
    function(){return D.terakhir&&D.terakhir.i>=0?D.terakhir:null});
  return true;
}
(function coba(n){if(!pasang()&&n<400) setTimeout(function(){coba(n+1)},50)})(0);
})();
"""


def file_ubah_uji(pr):
    return os.path.join(pr.kerja, "_uji_main", "ubah_uji.jsonl")


def terapkan_ubah_uji(pr):
    """Suntingan teks dari log Uji main -> terjemahan di file bagian (dicocokkan dengan teks yang tampil). -> jumlah."""
    f = file_ubah_uji(pr)
    if not os.path.exists(f):
        return 0
    try:
        with open(f, encoding="utf-8") as fh:
            ubah = [json.loads(b) for b in fh if b.strip()]
    except (OSError, ValueError):
        ubah = []
    os.replace(f, f + ".diterapkan")
    norm = lambda s: re.sub(r"\s+", "", str(s or ""))
    peta = {norm(u.get("lama")): str(u.get("baru") or "") for u in ubah if norm(u.get("lama")) and str(u.get("baru") or "").strip()}
    if not peta:
        return 0
    n = 0
    for rel, full in _bagian_semua(pr):
        try:
            with open(full, encoding="utf-8") as fh:
                d = json.load(fh)
        except (OSError, ValueError):
            continue
        ubah_file = False
        for e in _es_bagian(d):
            k = norm(e.get("translation"))
            if k and k in peta and peta[k] != e.get("translation"):
                lama, sumber = e.get("translation"), e.get("sumber")
                e["translation"], e["sumber"] = peta[k], "manual"
                catat_riwayat(e, lama, sumber)
                n += 1
                ubah_file = True
        if ubah_file:
            _tulis_bagian_teks(full, d)
    if n:
        pr._cache_teks = {}
    return n

# ---------- Uji main lanjutan: peta terjemahan, teks lolos, cakupan uji, kepanjangan, huruf font, laporan sesi ----------
RE_KODE_UJI = re.compile(r"\\[A-Za-z]+(?:\[[^\]]*\]|<[^>]*>)?|\\[{}.|!><^$\\]")
# Sama persis dengan fungsi k() di skrip Uji main: kode \C[2], \N[1], \{ dst. dan semua spasi/baris baru dibuang.
JS_NORM_UJI = r"""function k(s){return String(s==null?"":s).replace(/\\[A-Za-z]+(?:\[[^\]]*\]|<[^>]*>)?|\\[{}.|!><^$\\]/g,"").replace(/\s+/g,"")}"""
HURUF_AMAN = {"\u2026": "...", "\u2014": "-", "\u2013": "-", "\u201c": '"', "\u201d": '"', "\u2018": "'", "\u2019": "'",
              "\u00ab": '"', "\u00bb": '"', "\u00a0": " ", "\u2022": "-", "\u300c": '"', "\u300d": '"'}
BAGIAN_TAK_DISUNTIK = ("perlu_tinjau/", "dilewati.json", "bahasa_lain.json")
REL_LOLOS = "teks_lolos.json"


def norm_uji(s):
    return re.sub(r"\s+", "", RE_KODE_UJI.sub("", str(s or "")))


def dir_uji(pr):
    return os.path.join(pr.kerja, "_uji_main")


def peta_uji(pr, pratinjau=False):
    """Peta untuk skrip Uji main. -> (peta, ids)
    peta: {a: {kunci_asli: i}, t: {kunci_terjemahan: i}, g: {kunci_asli: terjemahan} (hanya pratinjau)}
    ids[i] = [file bagian, id baris] (dipakai saat laporan sesi diolah, jadi skrip cukup mengirim nomor)."""
    a, t, g, ids = {}, {}, {}, []
    pola = pola_engine(pr)
    for rel, full in _bagian_semua(pr):
        try:
            d = baca_json(full)
        except Exception:
            continue
        disuntik = not rel.startswith(BAGIAN_TAK_DISUNTIK)
        for e in _es_bagian(d):
            ka = norm_uji(e.get("original"))
            if not ka:
                continue
            i = len(ids)
            ids.append([rel, e.get("id") or f"{e.get('file')}|{e.get('path')}"])
            a.setdefault(ka, i)
            tl = e.get("translation") or ""
            kt = norm_uji(tl)
            if kt:
                t.setdefault(kt, i)
            if pratinjau and disuntik and kt and kt != ka and tag_sama(e.get("original") or "", tl, pola):
                g.setdefault(ka, tl)
    return {"a": a, "t": t, "g": g}, ids


def tulis_peta_uji(pr, pratinjau=False):
    peta, ids = peta_uji(pr, pratinjau)
    d = dir_uji(pr)
    os.makedirs(d, exist_ok=True)
    peta["mesin"] = pr.engine
    peta["lolos"] = pr.engine in ("MV", "MZ")
    peta["pratinjau"] = bool(pratinjau)
    try:                                   # bahasa sumber pilihan pengguna; bila 'otomatis', tebakan dari teks game
        data = muat_teks(pr)
        peta["jp"] = bahasa_efektif(data["entries"] if data else []) == "Jepang"
    except Exception:
        peta["jp"] = SET.get("bahasa_sumber") == "Jepang"
    js = "window.OCT_PETA=" + json.dumps(peta, ensure_ascii=False, separators=(",", ":")) + ";\n"
    tulis_atomik(os.path.join(d, "oct_peta.js"), js.encode("utf-8"))
    simpan_json(os.path.join(d, "peta_ids.json"), ids, rapat=True)
    return len(ids)


def file_sesi_uji(pr):
    return os.path.join(dir_uji(pr), "sesi_uji.jsonl")


def file_cakupan(pr):
    return os.path.join(pr.kerja, "cakupan_uji.json")


def baca_cakupan(pr):
    """-> {file bagian: set(id)} baris yang pernah tampil di Uji main."""
    try:
        d = baca_json(file_cakupan(pr))
        return {k: set(v) for k, v in d.items() if isinstance(v, list)}
    except Exception:
        return {}


def _sumber_teks_game(pr, t):
    """Cari teks yang lolos di file game (data/*.json, plugins). -> 'js/plugins/X.js' / 'data/Map003.json' / ''."""
    root = pr.root or pr.folder
    bentuk = {t, json.dumps(t, ensure_ascii=False)[1:-1], json.dumps(t)[1:-1]}
    calon = []
    js = ci(root, "js")
    if js:
        if ci(js, "plugins.js"):
            calon.append(ci(js, "plugins.js"))
        fol = ci(js, "plugins")
        if fol:
            calon += [os.path.join(fol, f) for f in sorted(os.listdir(fol)) if f.lower().endswith(".js")]
    dd = ci(root, "data")
    if dd:
        calon += [os.path.join(dd, f) for f in sorted(os.listdir(dd)) if f.lower().endswith(".json")]
    for p in calon:
        try:
            isi = _baca(pr.cadangkan(p), encoding="utf-8", errors="ignore")
        except Exception:
            continue
        if any(b and b in isi for b in bentuk):
            return pr.rel(p)
    return ""


def catat_teks_lolos(pr, daftar):
    """Teks yang tampil di game tetapi tidak ada di hasil ekstrak -> bagian teks_lolos.json (MV/MZ).
    -> (daftar [{t, lok, sumber}], jumlah baru)."""
    data = muat_teks(pr)
    if not data:
        return [], 0
    bahasa = bahasa_efektif(data["entries"])     # pilihan pengguna; bila otomatis, tebakan dari teks game
    korpus = "\x00".join(norm_uji(x) for e in data["entries"] for x in (e.get("original"), e.get("translation")) if x)
    korpus_angka = re.sub(r"\d+", "#", korpus)
    tanpa_angka = lambda x: re.sub(r"\d+", "#", norm_uji(x))
    ada = {tanpa_angka(e.get("original")): e for e in data["entries"] if e.get("kind") == "lolos"}
    hasil, baru = [], 0
    for x in daftar[:500]:
        t = str(x.get("t") or "").strip("\n")
        k = norm_uji(t)
        if not k or len(t) > 2000 or not layak_js(t, bahasa):
            continue
        if tanpa_angka(t) in ada:
            hasil.append({"t": t, "lok": x.get("lok", ""), "sumber": "", "lama": True})
            continue
        if k in korpus or re.sub(r"\d+", "#", k) in korpus_angka:     # potongan dari baris yang sudah ada (angka boleh beda)
            continue
        src = _sumber_teks_game(pr, t)
        h = hashlib.sha1(t.encode("utf-8")).hexdigest()[:12]
        e = {"file": "(teks lolos)", "path": f"lolos/{h}", "id": f"(teks lolos)|lolos/{h}", "kind": "lolos",
             "original": t, "translation": "", "grup": str(x.get("lok") or "Uji main")[:60],
             "catatan": "Tertangkap saat Uji main" + (f" ({x.get('lok')})" if x.get("lok") else "") + ". "
                        + (f"Ada di {src}: bila ini bagian dari plugin, coba aktifkan pengambilan plugin di Opsi ambil teks." if src
                           else "Dibuat oleh kode game; diterjemahkan lewat plugin kecil OCT_TeksLolos.js saat Masukkan ke game.")}
        data["entries"].append(e)
        ada[tanpa_angka(t)] = e
        baru += 1
        hasil.append({"t": t, "lok": x.get("lok", ""), "sumber": src})
    if baru:
        simpan_teks(pr, data)
    return hasil, baru


def tandai_kepanjangan(pr, daftar):
    """Baris yang terlalu lebar di layar game -> tanda 'cek' + catatan. -> jumlah baris yang ditandai."""
    per = defaultdict(dict)
    for x in daftar:
        per[x["rel"]][x["id"]] = x
    n = 0
    for rel, peta_id in per.items():
        full = os.path.join(pr.dir_teks, *rel.split("/"))
        try:
            d = baca_json(full)
        except Exception:
            continue
        ubah = False
        for e in _es_bagian(d):
            x = peta_id.get(e.get("id") or f"{e.get('file')}|{e.get('path')}")
            if not x:
                continue
            ket = f"📏 Kepanjangan di layar game (+{int(x.get('lebih', 0))}px di {x.get('jendela') or 'jendela'})"
            cat = re.sub(r"📏 Kepanjangan di layar game \([^)]*\)\s*", "", e.get("catatan") or "").strip()
            e["catatan"] = (ket + (" " + cat if cat else "")).strip()
            if e.get("tanda") not in ("kunci",):
                e["tanda"] = "cek"
            x["teks"] = e.get("translation") or e.get("original")
            n += 1
            ubah = True
        if ubah:
            _tulis_bagian_teks(full, d)
    if n:
        pr._cache_teks = {}
    return n


def ganti_huruf_aman(pr, huruf):
    """Ganti huruf yang tidak ada di font game (…, —, tanda kutip miring) di semua terjemahan. -> jumlah baris."""
    peta = {h: HURUF_AMAN[h] for h in huruf if h in HURUF_AMAN}
    if not peta:
        return 0
    rx = re.compile("|".join(re.escape(h) for h in peta))
    n = 0
    for rel, full in _bagian_semua(pr):
        try:
            d = baca_json(full)
        except Exception:
            continue
        ubah = False
        for e in _es_bagian(d):
            tl = e.get("translation") or ""
            if tl and rx.search(tl):
                lama, sumber = tl, e.get("sumber")
                e["translation"] = rx.sub(lambda m: peta[m.group(0)], tl)
                catat_riwayat(e, lama, sumber)
                n += 1
                ubah = True
        if ubah:
            _tulis_bagian_teks(full, d)
    if n:
        pr._cache_teks = {}
    return n


def proses_sesi_uji(pr):
    """Olah catatan sesi Uji main (sesi_uji.jsonl yang ditulis aplikasi) -> laporan sesi.
    Suntingan teks, cakupan, teks lolos, baris kepanjangan, huruf yang tidak ada di font, galat, permintaan buka editor."""
    lap = {"ubah": terapkan_ubah_uji(pr), "dilihat": 0, "dilihat_baru": 0, "total": 0, "lolos": [], "lolos_baru": 0,
           "panjang": [], "font": None, "galat": [], "buka": None}
    f = file_sesi_uji(pr)
    peristiwa = []
    if os.path.exists(f):
        try:
            with open(f, encoding="utf-8") as fh:
                for b in fh:
                    try:
                        peristiwa.append(json.loads(b))
                    except ValueError:
                        pass
        except OSError:
            pass
        os.replace(f, f + ".diproses")
    try:
        ids = baca_json(os.path.join(dir_uji(pr), "peta_ids.json"))
    except Exception:
        ids = []

    def id_dari(i):
        return ids[i] if isinstance(i, int) and 0 <= i < len(ids) else None
    lihat, lolos, panjang, font_h, font_nama = set(), {}, {}, set(), ""
    for p in peristiwa:
        if not isinstance(p, dict):
            continue
        j = p.get("j")
        if j == "lihat":
            for i in p.get("k") or []:
                x = id_dari(i)
                if x:
                    lihat.add((x[0], x[1]))
        elif j == "lolos":
            t = str(p.get("t") or "")
            if t.strip():
                v = lolos.setdefault(t, {"t": t, "lok": str(p.get("lok") or ""), "n": 0})
                v["n"] += 1
        elif j == "panjang":
            x = id_dari(p.get("i"))
            if x:
                k = (x[0], x[1])
                if k not in panjang or panjang[k]["lebih"] < p.get("lebih", 0):
                    panjang[k] = {"rel": x[0], "id": x[1], "lebih": int(p.get("lebih") or 0), "jendela": str(p.get("w") or "")[:40]}
        elif j == "font":
            font_h.update(str(p.get("h") or "")[:200])
            font_nama = str(p.get("f") or font_nama)[:80]
        elif j == "galat":
            g = str(p.get("p") or "")[:1500]
            if g and g not in lap["galat"] and len(lap["galat"]) < 10:
                lap["galat"].append(g)
        elif j == "var":
            for v in (p.get("v") or [])[-50:]:
                if isinstance(v, dict) and v.get("k"):
                    lap.setdefault("variabel", []).append({k: str(v.get(k) or "")[:120] for k in ("k", "n", "a", "b", "s")})
            lap["variabel"] = lap.get("variabel", [])[-200:]
        elif j == "buka":
            x = id_dari(p.get("i"))
            if x:
                lap["buka"] = {"rel": x[0], "id": x[1]}
    cak = baca_cakupan(pr)
    sebelum = sum(len(v) for v in cak.values())
    for rel, eid in lihat:
        cak.setdefault(rel, set()).add(eid)
    sesudah = sum(len(v) for v in cak.values())
    if sesudah != sebelum:
        simpan_json(file_cakupan(pr), {k: sorted(v) for k, v in cak.items()}, rapat=True)
    lap["dilihat"], lap["dilihat_baru"], lap["total"], lap["cakupan"] = len(lihat), sesudah - sebelum, len(ids), sesudah
    if lolos and pr.engine in ("MV", "MZ"):
        lap["lolos"], lap["lolos_baru"] = catat_teks_lolos(pr, sorted(lolos.values(), key=lambda v: -v["n"]))
    tinjau = defaultdict(set)                         # tampil di game tetapi masih menunggu persetujuan (Tinjau teks berisiko)
    for rel, eid in lihat:
        if rel.startswith("perlu_tinjau/"):
            tinjau[rel].add(eid)
    lap["tinjau"] = []
    for rel, s_id in tinjau.items():
        try:
            d = baca_json(os.path.join(pr.dir_teks, *rel.split("/")))
        except Exception:
            continue
        for e in _es_bagian(d):
            if (e.get("id") or f"{e.get('file')}|{e.get('path')}") in s_id and e.get("boleh") is not True:
                lap["tinjau"].append({"rel": rel, "id": e.get("id"), "teks": (e.get("original") or "")[:200]})
    if panjang:
        daftar = sorted(panjang.values(), key=lambda v: -v["lebih"])
        tandai_kepanjangan(pr, daftar)
        lap["panjang"] = daftar[:100]
    if font_h:
        lap["font"] = {"huruf": "".join(sorted(font_h)), "font": font_nama,
                       "bisa_ganti": "".join(sorted(h for h in font_h if h in HURUF_AMAN))}
    lap["ada"] = bool(peristiwa or lap["ubah"])
    simpan_json(os.path.join(dir_uji(pr), "laporan_sesi.json"), lap)
    return lap


def js_teks_lolos(peta):
    """Plugin kecil MV/MZ: mengganti teks yang dibuat plugin/kode game (tidak ada di file data) saat tampil."""
    return _js_ascii(JS_TEKS_LOLOS.replace("__PETA__", json.dumps(peta, ensure_ascii=False)).replace("__NORM__", JS_NORM_UJI))


JS_TEKS_LOLOS = r"""//=============================================================================
// OCT_TeksLolos.js  (dibuat NgertiGame)
//=============================================================================
/*:
 * @plugindesc Terjemahan teks yang dibuat plugin/kode game (teks lolos). Dibuat otomatis, jangan diedit.
 * @author NgertiGame
 */
(function(){
var M=__PETA__;
__NORM__
var N={};for(var a in M){var na=(a.match(/\d+/g)||[]).length,nt=(M[a].match(/\d+/g)||[]).length;if(na&&na===nt) N[a.replace(/\d+/g,"#")]=M[a]}
function g(s){if(typeof s!=="string"||s.length<2) return s;var x=k(s),t=M[x];if(t!=null) return t;
  t=N[x.replace(/\d+/g,"#")];if(t==null) return s;var n=s.match(/\d+/g)||[],j=0;return t.replace(/\d+/g,function(m){return j<n.length?n[j++]:m})}
if(window.Window_Base){var c=Window_Base.prototype.convertEscapeCharacters;Window_Base.prototype.convertEscapeCharacters=function(x){return c.call(this,g(x))}}
if(window.Bitmap){var d=Bitmap.prototype.drawText;Bitmap.prototype.drawText=function(x){var a=Array.prototype.slice.call(arguments);a[0]=g(x);return d.apply(this,a)}}
})();
"""


def pasang_teks_lolos(pr, entries, lap):
    """Inject MV/MZ: bagian teks_lolos.json -> js/plugins/OCT_TeksLolos.js + didaftarkan di plugins.js. -> jumlah."""
    pola = pola_engine(pr)
    peta = {}
    for e in entries:
        tl = (e.get("translation") or "").strip()
        if e.get("kind") != "lolos" or not tl or tl == e.get("original"):
            continue
        if not tag_sama(e.get("original") or "", tl, pola):
            lap.lewati(e, "kode game di terjemahan berbeda dengan teks asli")
            continue
        peta[norm_uji(e["original"])] = tl
        lap.dipakai += 1
    js = ci(pr.root, "js") if pr.root else None
    pj = ci(js, "plugins.js") if js else None
    if not peta or not pj:
        return 0
    fol = ci(js, "plugins") or os.path.join(js, "plugins")
    os.makedirs(fol, exist_ok=True)
    f = os.path.join(fol, "OCT_TeksLolos.js")
    if not os.path.exists(f):
        pr.catat_baru(f)
    tulis_atomik(f, js_teks_lolos(peta).encode("utf-8"))
    pr.cadangkan(pj)
    awal, arr, akhir = plugins_js_baca(pj)
    if not any(isinstance(p, dict) and p.get("name") == "OCT_TeksLolos" for p in arr):
        arr.append({"name": "OCT_TeksLolos", "status": True, "description": "Terjemahan teks lolos (NgertiGame)", "parameters": {}})
        teks = awal + "[\n" + ",\n".join(json.dumps(p, ensure_ascii=False) for p in arr) + "\n]" + akhir
        tulis_atomik(pj, teks.encode("utf-8"))
    return len(peta)



# ---------- APK web: perbaikan garis hitam tileset, layar penuh/stretch, gamepad virtual yang bisa diatur pemain ----------
OCG_PENANDA = re.compile(rb"(?is)<!-- OCG_TILE_FIX -->.*?<!-- /OCG_TILE_FIX -->\s*|<!-- OCG_LAYAR -->.*?<!-- /OCG_LAYAR -->\s*|"
                         rb"<!-- OCG_PAD -->.*?<!-- /OCG_PAD -->\s*|<!-- OCG_MENU -->.*?<!-- /OCG_MENU -->\s*|"
                         rb"<!-- OCG_LANCAR -->.*?<!-- /OCG_LANCAR -->\s*|"
                         rb"<style id=\"ocg-(?:base-touch|stretch)-style\">.*?</style>\s*|<script id=\"ocg-(?:stretch-script|pad-cfg)\">.*?</script>\s*|"
                         rb"<script[^>]*src=\"js/ocg_gamepad\.js\"[^>]*></script>\s*")


def _html_tile_fix(mode):
    """Gaya + skrip OCG_TILE_FIX (disisipkan sebelum js/main.js): ROUND_PIXELS selalu; mode 'tajam' juga
    SCALE_MODE NEAREST + CSS pixelated (menghilangkan garis hitam antar-tile di WebView dengan devicePixelRatio pecahan)."""
    tajam = mode != "halus"
    css_canvas = ("  canvas { image-rendering: -moz-crisp-edges; image-rendering: -webkit-crisp-edges; "
                  "image-rendering: pixelated; image-rendering: crisp-edges; }\n") if tajam else ""
    return ("<!-- OCG_TILE_FIX -->\n<style>\n"
            "  html, body { margin: 0; padding: 0; background-color: #000000; overflow: hidden; touch-action: none;"
            " -webkit-user-select: none; user-select: none; }\n" + css_canvas + "</style>\n<script>\n"
            "(function () {\n  /* OCG_TILE_FIX */\n  var TAJAM = " + ("true" if tajam else "false") + ";\n"
            "  var pixiOk = false, petaOk = false;\n"
            "  function pasangPixi() {\n"
            "    if (pixiOk || typeof window.PIXI === 'undefined') return pixiOk;\n"
            "    try {\n"
            "      if (PIXI.settings) {\n"
            "        PIXI.settings.ROUND_PIXELS = true;\n"
            "        if (TAJAM && PIXI.SCALE_MODES) PIXI.settings.SCALE_MODE = PIXI.SCALE_MODES.NEAREST;\n"
            "      }\n"
            "      if (TAJAM && PIXI.SCALE_MODES && 'DEFAULT' in PIXI.SCALE_MODES) PIXI.SCALE_MODES.DEFAULT = PIXI.SCALE_MODES.NEAREST;\n"
            "      pixiOk = true;\n"
            "    } catch (e) { console.warn('[OCG_TILE_FIX]', e); }\n"
            "    return pixiOk;\n"
            "  }\n"
            "  function bungkus(proto, nama) {\n"
            "    var asal = proto && proto[nama];\n"
            "    if (!asal || asal.__ocg) return;\n"
            "    proto[nama] = function () { this.roundPixels = true; return asal.apply(this, arguments); };\n"
            "    proto[nama].__ocg = true;\n"
            "  }\n"
            "  function pasangPeta() {\n"
            "    if (petaOk) return true;\n"
            "    var ada = false;\n"
            "    try {\n"
            "      if (typeof ShaderTilemap !== 'undefined' && ShaderTilemap.prototype) {\n"
            "        bungkus(ShaderTilemap.prototype, 'renderCanvas'); bungkus(ShaderTilemap.prototype, 'renderWebGL'); ada = true;\n"
            "      }\n"
            "      if (typeof Tilemap !== 'undefined' && Tilemap.prototype) {\n"
            "        Tilemap.prototype.roundPixels = true; bungkus(Tilemap.prototype, 'render'); ada = true;\n"
            "      }\n"
            "    } catch (e) { console.warn('[OCG_TILE_FIX]', e); }\n"
            "    petaOk = ada;\n"
            "    return ada;\n"
            "  }\n"
            "  var n = 0;\n"
            "  (function pantau() {\n"
            "    var a = pasangPixi(), b = pasangPeta();\n"
            "    if (!(a && b) && ++n < 400) setTimeout(pantau, 50);\n"
            "  })();\n"
            "  function meta() {\n"
            "    var m = document.querySelector('meta[name=\"viewport\"]');\n"
            "    if (!m) { m = document.createElement('meta'); m.name = 'viewport'; document.head.appendChild(m); }\n"
            "    m.content = 'width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no, viewport-fit=cover';\n"
            "  }\n"
            "  if (document.readyState === 'loading') window.addEventListener('DOMContentLoaded', meta); else meta();\n"
            "})();\n</script>\n<!-- /OCG_TILE_FIX -->\n")


META_VIEWPORT = (b'<meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, '
                 b'user-scalable=no, viewport-fit=cover">')


def pasang_meta_viewport(html):
    """Lebar halaman = lebar layar HP. Meta viewport bawaan game (MV: content="user-scalable=no", tanpa width)
    diganti: tanpa width= WebView memakai lebar bawaan 980 px, sehingga game lebih besar dari layar dan terpotong."""
    html = re.sub(rb"<meta[^>]*name\s*=\s*[\"']?viewport[\"']?[^>]*>\s*", b"", html, flags=re.I)
    m = re.search(rb"</head\s*>", html, re.I)
    if not m:
        m = re.search(rb"<head[^>]*>", html, re.I)
        return (html[:m.end()] + META_VIEWPORT + b"\n" + html[m.end():]) if m else META_VIEWPORT + b"\n" + html
    return html[:m.start()] + META_VIEWPORT + b"\n" + html[m.start():]


def _html_layar(layar):
    """Sebelum </head>: anti-zoom sentuh (selalu, agar ketuk 2 jari = batal/menu tidak dibajak pinch-zoom) dan,
    untuk layar 'stretch', kanvas memenuhi layar + koreksi koordinat sentuh."""
    h = ("<!-- OCG_LAYAR -->\n"
         '<meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no, viewport-fit=cover">\n'
         '<style id="ocg-base-touch-style">\n'
         "  html, body, #GameCanvas, #UpperCanvas { touch-action: none !important; user-select: none !important;"
         " -webkit-user-select: none !important; -webkit-touch-callout: none !important; overscroll-behavior: none; }\n"
         "</style>\n")
    if layar == "stretch":
        h += ('<style id="ocg-stretch-style">\n'
              "  html, body { margin: 0 !important; padding: 0 !important; width: 100vw !important; height: 100vh !important;"
              " overflow: hidden !important; }\n  html { background: #000 !important; }\n"
              "  #GameCanvas, #UpperCanvas, #GameVideo, #gameCanvas { position: fixed !important; inset: 0 !important;"
              " width: 100vw !important; height: 100vh !important; margin: 0 !important; object-fit: fill !important; }\n"
              "</style>\n"
              '<script id="ocg-stretch-script">\n'
              "(function () {\n"
              "  var n = 0;\n"
              "  function kanvas() { return (window.Graphics && Graphics._canvas) || document.getElementById('GameCanvas') || document.getElementById('gameCanvas'); }\n"
              "  function pasang() {\n"
              "    if (!window.Graphics || !Graphics.pageToCanvasX) { if (++n < 600) setTimeout(pasang, 100); return; }\n"
              "    Graphics.pageToCanvasX = function (x) {\n"
              "      var c = kanvas(); if (!c || !c.clientWidth) return x;\n"
              "      var r = c.getBoundingClientRect(); return Math.round((x - r.left - window.pageXOffset) * (Graphics.width / r.width));\n"
              "    };\n"
              "    Graphics.pageToCanvasY = function (y) {\n"
              "      var c = kanvas(); if (!c || !c.clientHeight) return y;\n"
              "      var r = c.getBoundingClientRect(); return Math.round((y - r.top - window.pageYOffset) * (Graphics.height / r.height));\n"
              "    };\n"
              "  }\n"
              "  pasang();\n"
              "})();\n"
              "</script>\n")
    return h + "<!-- /OCG_LAYAR -->\n"


OPASITAS_PAD = (30, 45, 60, 80)          # persen; pemain bisa mengubahnya lagi di dalam game (🕹 Atur)


def opasitas_pad(opsi):
    """Transparansi bawaan gamepad 0..1: opsi build > pengaturan apk_opasitas_pad (persen) > 45%."""
    v = opsi.get("opasitas_pad", SET.get("apk_opasitas_pad", 45))
    try:
        v = float(v)
    except (TypeError, ValueError):
        v = 45.0
    if v <= 1:                                # nilai lama berupa pecahan (0.45)
        v *= 100
    return round(max(10.0, min(100.0, v)) / 100, 2)


def blok_pad(pad_cfg):
    """Sisipan index.html (sebelum </body>) untuk gamepad virtual: konfigurasi + js/ocg_gamepad.js."""
    return ("<!-- OCG_PAD -->\n<script id=\"ocg-pad-cfg\">window.__OCG_PAD_CFG__ = " +
            json.dumps(pad_cfg, ensure_ascii=True).replace("</", "<\\/") +
            ";</script>\n<script type=\"text/javascript\" src=\"js/ocg_gamepad.js\"></script>\n<!-- /OCG_PAD -->\n").encode()


# Preset tata letak controller gamepad virtual (lihat TATA di JS_OCG_GAMEPAD). klasik = A, B, LARI saja.
PRESET_PAD = ("xbox", "ps", "switch", "retro", "klasik")


def konfigurasi_pad(opsi):
    """Konfigurasi gamepad (window.__OCG_PAD_CFG__) dari opsi builder & pengaturan."""
    kontrol = opsi.get("kontrol") or SET.get("apk_mode_kontrol", "gamepad")
    tipe = opsi.get("tipe_pad") or SET.get("apk_tipe_pad", "dpad")
    preset = str(opsi.get("preset_pad") or SET.get("apk_preset_pad", "xbox") or "xbox").lower()
    if preset not in PRESET_PAD:
        preset = "xbox"
    cfg = {
        "screenMode": opsi.get("layar") or SET.get("apk_mode_layar", "normal"),
        "controlMode": "touchscreen" if kontrol == "touchscreen" else "gamepad",
        "autoDash": bool(opsi.get("auto_dash", SET.get("apk_auto_dash", kontrol == "touchscreen"))),
        "controller": {"type": tipe if tipe in ("dpad", "dpad8", "analog") else "dpad", "x": 4, "y": 60,
                       "scale": float(opsi.get("skala_pad", SET.get("apk_skala_pad", 1.0)) or 1.0),
                       "opacity": opasitas_pad(opsi)},
        "buttons": [
            {"id": "btn_ok", "label": "A", "action": "ok", "keyCode": 90, "key": "z", "code": "KeyZ", "x": 84, "y": 72, "size": 56},
            {"id": "btn_cancel", "label": "B", "action": "escape", "keyCode": 88, "key": "x", "code": "KeyX", "x": 72, "y": 62, "size": 50},
            {"id": "btn_shift", "label": "LARI", "action": "shift", "keyCode": 16, "key": "Shift", "code": "ShiftLeft",
             "x": 85, "y": 48, "size": 44}],
    }
    tambahan = opsi.get("tombol_tambahan") or SET.get("apk_tombol_tambahan") or []
    for i, b in enumerate(tambahan[:6]):
        try:
            kode = int(b.get("keyCode", 0))
            kode = kode if 1001 <= kode <= 1005 else max(0, min(255, kode))      # 1001..1005 = klik & scroll mouse
        except (TypeError, ValueError, AttributeError):
            continue
        cfg["buttons"].append({"id": f"btn_x{i}", "label": str(b.get("label", "?"))[:6],
                               "action": "mouse" if kode > 1000 else "custom",
                               "keyCode": kode, "key": str(b.get("key", ""))[:12],
                               "x": float(b.get("x", 74 - 10 * (i % 2))), "y": float(b.get("y", 40 - 9 * (i // 2))),
                               "size": int(b.get("size", 44))})
    if preset != "klasik":
        cfg["preset"] = preset                      # tombol diambil dari preset di js/ocg_gamepad.js
        cfg["extraButtons"] = cfg.pop("buttons")[3:]
    return cfg


def sisip_ocg_web(html, engine, render="tajam", layar="normal", pad_cfg=None, fix_tile=True, menu_cfg=None, lancar_cfg=None):
    """Sisipkan perbaikan WebView ke index.html (idempoten: sisipan lama dibersihkan dulu)."""
    html = OCG_PENANDA.sub(b"", html)
    m_head = re.search(rb"</head\s*>", html, re.I)
    blok_head = _html_layar(layar).encode()
    if m_head:
        html = html[:m_head.start()] + blok_head + html[m_head.start():]
    else:
        html = blok_head + html
    if fix_tile and engine in ("MV", "MZ"):
        # Hanya RPG Maker (PIXI). Di TyranoScript gaya ini memberi <body> latar hitam yang menutupi video
        # [bgmovie] (z-index negatif): latar judul jadi hitam, gambar latar lama tertinggal.
        fix = _html_tile_fix(render).encode()
        m = re.search(rb"<script[^>]*src=[\"'][^\"']*js/main\.js[\"'][^>]*>", html, re.I)
        if not m:
            m = None
            for m in re.finditer(rb"</body\s*>", html, re.I):
                pass
        html = (html[:m.start()] + fix + html[m.start():]) if m else html + fix
    if pad_cfg is not None:
        tag = blok_pad(pad_cfg)
        m = None
        for m in re.finditer(rb"</body\s*>", html, re.I):
            pass
        html = (html[:m.start()] + tag + html[m.start():]) if m else html + tag
    # mode lancar (bagian lancar_apk) lalu menu game (bagian menu_ringan_apk): sesudah gamepad
    tag = (blok_lancar(lancar_cfg) if lancar_cfg is not None else b"") + (blok_menu_ringan(menu_cfg) if menu_cfg is not None else b"")
    if tag:
        m = None
        for m in re.finditer(rb"</body\s*>", html, re.I):
            pass
        html = (html[:m.start()] + tag + html[m.start():]) if m else html + tag
    return html


JS_OCG_GAMEPAD = r"""/* js/ocg_gamepad.js (NgertiGame) - kontroler virtual untuk RPG Maker MV/MZ: pemain memilih jenis kontroler,
   transparansi & ukuran, dan membuat tombol sendiri yang meniru tombol keyboard PC (mis. Shift, Ctrl, A, F5). */
(function () {
  if (window.__OCG_GAMEPAD_LOADED__) return;
  window.__OCG_GAMEPAD_LOADED__ = true;

  var KUNCI = 'ocg_pad_layout_v2', KUNCI_LAMA = 'ocg_pad_layout_v1', MAKS_TOMBOL = 14;
  var DEFAULT_CFG = {
    controlMode: 'gamepad', // 'gamepad' | 'touchscreen'
    autoDash: false,
    controller: { type: 'dpad', x: 4, y: 60, scale: 1.0, opacity: 0.45 },
    btnScale: 1.0,
    buttons: [
      { id: 'btn_ok',     label: 'A',    action: 'ok',     keyCode: 90, key: 'z',     code: 'KeyZ',      x: 84, y: 72, size: 56 },
      { id: 'btn_cancel', label: 'B',    action: 'escape', keyCode: 88, key: 'x',     code: 'KeyX',      x: 72, y: 62, size: 50 },
      { id: 'btn_shift',  label: 'LARI', action: 'shift',  keyCode: 16, key: 'Shift', code: 'ShiftLeft', x: 85, y: 48, size: 44 }
    ]
  };

  // Preset tata letak controller. Xbox = bawaan; PlayStation & Switch = tata letak sama dengan simbol berbeda
  // (Switch: A/B dan X/Y bertukar tempat); Retro = ringkas ala SNES/NES. Semua tombol tetap bisa diganti tombol PC.
  // [label per preset {xbox, ps, switch}, aksi, keyCode, key, code, x, y, ukuran]
  var FUNGSI = {
    ok:     ['ok', 90, 'z', 'KeyZ'],         batal: ['escape', 88, 'x', 'KeyX'],
    lari:   ['shift', 16, 'Shift', 'ShiftLeft'], menu: ['custom', 27, 'Escape', 'Escape'],
    hlmKiri: ['custom', 81, 'q', 'KeyQ'],    hlmKanan: ['custom', 87, 'w', 'KeyW'],
    ctrl:   ['custom', 17, 'Control', 'ControlLeft'], spasi: ['custom', 32, ' ', 'Space'],
    tab:    ['custom', 9, 'Tab', 'Tab']
  };
  // posisi (persen layar): wajah = berlian kanan, bahu = pojok atas, start/select = bawah tengah
  var POS = { bawah: [84, 70, 52], kanan: [90, 57, 52], kiri: [77, 57, 52], atas: [84, 44, 52],
              lt: [3, 8, 42], lb: [3, 20, 42], rt: [89, 8, 42], rb: [89, 20, 42], start: [56, 88, 38], select: [40, 88, 38] };
  var TATA = {
    xbox:   [['A', 'bawah', 'ok'], ['B', 'kanan', 'batal'], ['X', 'kiri', 'lari'], ['Y', 'atas', 'menu'],
             ['LB', 'lb', 'hlmKiri'], ['RB', 'rb', 'hlmKanan'], ['LT', 'lt', 'ctrl'], ['RT', 'rt', 'spasi'],
             ['Start', 'start', 'menu'], ['Back', 'select', 'tab']],
    ps:     [['\u2715', 'bawah', 'ok'], ['\u25CB', 'kanan', 'batal'], ['\u25A1', 'kiri', 'lari'], ['\u25B3', 'atas', 'menu'],
             ['L1', 'lb', 'hlmKiri'], ['R1', 'rb', 'hlmKanan'], ['L2', 'lt', 'ctrl'], ['R2', 'rt', 'spasi'],
             ['Options', 'start', 'menu'], ['Share', 'select', 'tab']],
    // Switch: A di kanan (konfirmasi), B di bawah (batal), Y di kiri, X di atas
    'switch': [['A', 'kanan', 'ok'], ['B', 'bawah', 'batal'], ['Y', 'kiri', 'lari'], ['X', 'atas', 'menu'],
               ['L', 'lb', 'hlmKiri'], ['R', 'rb', 'hlmKanan'], ['ZL', 'lt', 'ctrl'], ['ZR', 'rt', 'spasi'],
               ['+', 'start', 'menu'], ['\u2212', 'select', 'tab']],
    retro:  [['A', 'kanan', 'ok'], ['B', 'bawah', 'batal'], ['Start', 'start', 'menu'], ['Select', 'select', 'lari']]
  };
  var NAMA_PRESET = { xbox: 'Xbox', ps: 'PlayStation', 'switch': 'Switch', retro: 'Retro' };
  function tombolPreset(nama) {
    var t = TATA[nama];
    if (!t) return null;
    return t.map(function (d, i) {
      var f = FUNGSI[d[2]], p = POS[d[1]];
      var x = p[0], y = p[1], sz = p[2];
      if (nama === 'retro' && d[1] === 'kanan') { x = 89; y = 64; sz = 58; }
      if (nama === 'retro' && d[1] === 'bawah') { x = 79; y = 72; sz = 58; }
      return { id: 'btn_' + nama + i, label: d[0], action: f[0], keyCode: f[1], key: f[2], code: f[3], x: x, y: y, size: sz };
    });
  }

  // Tombol keyboard PC yang bisa dipasang ke tombol layar: [nama, keyCode, key, code]
  var GRUP_TOMBOL = [
    ['Umum', [['Enter', 13, 'Enter', 'Enter'], ['Spasi', 32, ' ', 'Space'], ['Esc', 27, 'Escape', 'Escape'],
              ['Shift', 16, 'Shift', 'ShiftLeft'], ['Ctrl', 17, 'Control', 'ControlLeft'], ['Alt', 18, 'Alt', 'AltLeft'],
              ['Tab', 9, 'Tab', 'Tab'], ['Backspace', 8, 'Backspace', 'Backspace'], ['Insert', 45, 'Insert', 'Insert'],
              ['Delete', 46, 'Delete', 'Delete'], ['Home', 36, 'Home', 'Home'], ['End', 35, 'End', 'End'],
              ['PgUp', 33, 'PageUp', 'PageUp'], ['PgDn', 34, 'PageDown', 'PageDown']]],
    ['Panah', [['\u2191', 38, 'ArrowUp', 'ArrowUp'], ['\u2193', 40, 'ArrowDown', 'ArrowDown'],
               ['\u2190', 37, 'ArrowLeft', 'ArrowLeft'], ['\u2192', 39, 'ArrowRight', 'ArrowRight']]],
    ['Huruf', 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'.split('').map(function (h) { return [h, h.charCodeAt(0), h.toLowerCase(), 'Key' + h]; })],
    ['Angka', '0123456789'.split('').map(function (h) { return [h, 48 + Number(h), h, 'Digit' + h]; })],
    ['F', [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12].map(function (n) { return ['F' + n, 111 + n, 'F' + n, 'F' + n]; })],
    // mouse: kode 1001..1005 (di luar kode keyboard). Klik di titik terakhir yang kamu sentuh di layar game.
    ['Mouse (klik & scroll)', [['Mouse L', 1001, '', 'kiri'], ['Mouse R', 1002, '', 'kanan'], ['Mouse M', 1003, '', 'tengah'],
                               ['Gulir \u25B2', 1004, '', 'gulir_atas'], ['Gulir \u25BC', 1005, '', 'gulir_bawah']]]
  ];
  var KODE_MOUSE = { 1001: 0, 1002: 2, 1003: 1 };     // kode -> MouseEvent.button
  function kodeMouse(k) { return k >= 1001 && k <= 1005; }
  var PILIH_OPASITAS = [0.2, 0.35, 0.45, 0.6, 0.8, 1];
  var PILIH_UKURAN = [0.8, 1, 1.2, 1.4];

  function salin(o) { return JSON.parse(JSON.stringify(o)); }
  function angka(v, bawah, atas, cadangan) { v = Number(v); return isFinite(v) ? Math.max(bawah, Math.min(atas, v)) : cadangan; }
  function rapikanTombol(b, i) {
    if (!b || typeof b !== 'object') return null;
    var kode = Math.round(Number(b.keyCode));
    if (!kodeMouse(kode)) kode = Math.round(angka(b.keyCode, 0, 255, 0));
    return { id: String(b.id || ('btn_u' + i)).slice(0, 20), label: String(b.label == null ? '?' : b.label).slice(0, 8),
             action: kodeMouse(kode) ? 'mouse' : /^(ok|escape|shift|custom)$/.test(b.action) ? b.action : 'custom', keyCode: kode,
             key: String(b.key || '').slice(0, 14), code: String(b.code || '').slice(0, 16),
             x: angka(b.x, 0, 95, 70), y: angka(b.y, 0, 95, 40), size: Math.round(angka(b.size, 30, 90, 48)) };
  }

  var buildCfg = Object.assign({}, DEFAULT_CFG, window.__OCG_PAD_CFG__ || {});
  buildCfg.controller = Object.assign({}, DEFAULT_CFG.controller, buildCfg.controller || {});
  var asalBuild = window.__OCG_PAD_CFG__ || {};
  if (asalBuild.preset && TATA[asalBuild.preset] && !Array.isArray(asalBuild.buttons)) {
    // build baru: tombol dari preset + tombol tambahan dari pengaturan aplikasi
    buildCfg.buttons = tombolPreset(asalBuild.preset).concat(Array.isArray(asalBuild.extraButtons) ? asalBuild.extraButtons : []);
  }
  buildCfg.preset = TATA[buildCfg.preset] ? buildCfg.preset : '';
  var cfg = salin(buildCfg);
  var tersimpan = null;
  try { tersimpan = JSON.parse(localStorage.getItem(KUNCI)); } catch (e) {}
  if (!tersimpan) { try { tersimpan = JSON.parse(localStorage.getItem(KUNCI_LAMA)); } catch (e) {} }   // tata letak versi lama
  if (tersimpan && typeof tersimpan === 'object') {
    if (tersimpan.controller) cfg.controller = Object.assign({}, cfg.controller, tersimpan.controller);
    if (Array.isArray(tersimpan.buttons)) cfg.buttons = tersimpan.buttons;
    if (tersimpan.btnScale != null) cfg.btnScale = tersimpan.btnScale;
    if (tersimpan.preset != null) cfg.preset = TATA[tersimpan.preset] ? tersimpan.preset : '';
    if (tersimpan.haptic != null) cfg.haptic = tersimpan.haptic;
  }
  function rapikanCfg() {
    var c = cfg.controller;
    if (!/^(dpad|dpad8|analog)$/.test(c.type)) c.type = 'dpad';
    c.x = angka(c.x, 0, 95, 4); c.y = angka(c.y, 0, 95, 60);
    c.scale = angka(c.scale, 0.5, 2, 1); c.opacity = angka(c.opacity, 0.1, 1, 0.45);
    cfg.btnScale = angka(cfg.btnScale, 0.5, 2, 1);
    cfg.haptic = cfg.haptic !== false;
    cfg.buttons = (cfg.buttons || []).map(rapikanTombol).filter(Boolean).slice(0, MAKS_TOMBOL);
  }
  rapikanCfg();
  function simpanCfg() {
    try {
      localStorage.setItem(KUNCI, JSON.stringify({ v: 2, controller: cfg.controller, btnScale: cfg.btnScale, buttons: cfg.buttons,
                                                   preset: cfg.preset || '', haptic: cfg.haptic }));
    } catch (e) {}
  }

  // Jika mode touchscreen dipilih saat build, gamepad tersembunyi di awal
  var storedVis = localStorage.getItem('ocg_gamepad_visible');
  var isVisible = storedVis !== null ? (storedVis === 'true') : (cfg.controlMode !== 'touchscreen');
  var isEditMode = false;
  var activeKeys = {};

  // --- AUTO-DASH RPG MAKER MV/MZ ---
  function patchRPGMakerTouch() {
    if (!cfg.autoDash) return;
    var n = 0;
    (function coba() {
      if (window.Game_Player && Game_Player.prototype.isDashing && !Game_Player.prototype.__ocgDash) {
        var _isDashing = Game_Player.prototype.isDashing;
        Game_Player.prototype.isDashing = function () {
          if (this.isInVehicle()) return _isDashing.call(this);
          return true;
        };
        Game_Player.prototype.__ocgDash = true;
        return;
      }
      if (++n < 600) setTimeout(coba, 100);
    })();
  }

  // --- EMULASI INPUT RPG MAKER + EVENT KEYBOARD (untuk plugin yang membaca tombol PC) ---
  // --- EMULASI MOUSE: klik kiri/kanan/tengah & scroll wheel di titik terakhir yang disentuh pemain ---
  var titikX = -1, titikY = -1, gulirT = 0;
  function catatTitik(e) {
    var t = e.touches && e.touches.length ? e.touches[0] : e;
    if (!t || t.clientX == null) return;
    var el = e.target;
    if (el && el.closest && el.closest('.ocg-item, #ocg-topbar, #ocg-atur, #ocg-menu-btn, #ocg-menu-panel')) return;   // sentuhan di tombol pad/menu
    titikX = t.clientX; titikY = t.clientY;
  }
  function titik() {
    var x = titikX, y = titikY;
    if (x < 0) { x = (window.innerWidth || 800) / 2; y = (window.innerHeight || 600) / 2; }
    return { x: x, y: y };
  }
  function kirimMouse(jenis, tombol, p) {
    var target = (document.elementFromPoint && document.elementFromPoint(p.x, p.y)) || document.querySelector('canvas') || document.body;
    try {
      var ev = new MouseEvent(jenis, { bubbles: true, cancelable: true, view: window, clientX: p.x, clientY: p.y,
                                       screenX: p.x, screenY: p.y, button: tombol, buttons: jenis === 'mouseup' || jenis === 'click' || jenis === 'contextmenu' ? 0 : (tombol === 2 ? 2 : tombol === 1 ? 4 : 1) });
      target.dispatchEvent(ev);
    } catch (e) {}
  }
  function gulir(arah) {
    var p = titik(), target = (document.elementFromPoint && document.elementFromPoint(p.x, p.y)) || document.querySelector('canvas') || document.body;
    try {
      target.dispatchEvent(new WheelEvent('wheel', { bubbles: true, cancelable: true, view: window, clientX: p.x, clientY: p.y,
                                                     deltaY: arah * 100, deltaMode: 0 }));
    } catch (e) {}
  }
  function mouseInput(kode, pressed) {
    clearInterval(gulirT); gulirT = 0;
    if (kode === 1004 || kode === 1005) {                    // scroll: sekali saat ditekan, lalu berulang selama ditahan
      if (pressed) { var arah = kode === 1004 ? -1 : 1; gulir(arah); gulirT = setInterval(function () { gulir(arah); }, 150); }
      return;
    }
    var tombol = KODE_MOUSE[kode], p = titik();
    if (pressed) { kirimMouse('mousedown', tombol, p); return; }
    kirimMouse('mouseup', tombol, p);
    kirimMouse(tombol === 2 ? 'contextmenu' : 'click', tombol, p);
  }

  function triggerInput(actionName, keyCode, keyChar, code, pressed) {
    var uid = actionName + '_' + keyCode;
    if (!!activeKeys[uid] === pressed) return;
    activeKeys[uid] = pressed ? { key: keyChar || '', code: code || '' } : false;
    if (kodeMouse(Number(keyCode))) { mouseInput(Number(keyCode), pressed); return; }

    if (window.Input && Input._currentState) {
      if (actionName && actionName !== 'custom') {
        Input._currentState[actionName] = pressed;
        if (pressed) { Input._latestButton = actionName; Input._pressedTime = 0; }
      }
      var mapped = Input.keyMapper && Input.keyMapper[keyCode];
      if (mapped) {
        Input._currentState[mapped] = pressed;
        if (pressed) { Input._latestButton = mapped; Input._pressedTime = 0; }
      }
    }

    var kc = Number(keyCode) || 0;
    try {
      var ev = new KeyboardEvent(pressed ? 'keydown' : 'keyup', {
        key: keyChar || '', code: code || '', keyCode: kc, which: kc, bubbles: true, cancelable: true,
        shiftKey: kc === 16 && pressed, ctrlKey: kc === 17 && pressed, altKey: kc === 18 && pressed
      });
      Object.defineProperty(ev, 'keyCode', { get: function () { return kc; } });
      Object.defineProperty(ev, 'which', { get: function () { return kc; } });
      document.dispatchEvent(ev);
    } catch (e) {}
  }

  function releaseAllInputs() {
    Object.keys(activeKeys).forEach(function (uid) {
      var a = activeKeys[uid];
      if (!a) return;
      var i = uid.lastIndexOf('_');
      triggerInput(uid.slice(0, i), Number(uid.slice(i + 1)), a.key, a.code, false);
    });
    document.querySelectorAll('.ocg-vbtn.aktif').forEach(function (b) { b.classList.remove('aktif'); });
    jariArah = null; sektorKini = -1; tombolDitekan = [];
    var kn = document.getElementById('ocg-knob'), an = document.getElementById('ocg-analog');
    if (kn) { kn.classList.remove('pegang'); kn.style.transform = 'translate(0,0)'; }
    if (an) an.classList.remove('aktif');
  }

  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (m) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[m]; });
  }
  ['touchstart', 'mousedown', 'pointerdown'].forEach(function (n) { document.addEventListener(n, catatTitik, true); });
  function namaTombolPC(keyCode) {
    for (var g = 0; g < GRUP_TOMBOL.length; g++) {
      var d = GRUP_TOMBOL[g][1];
      for (var i = 0; i < d.length; i++) if (d[i][1] === keyCode) return d[i][0];
    }
    return keyCode ? '#' + keyCode : '?';
  }
  function cariTombolPC(keyCode) {
    for (var g = 0; g < GRUP_TOMBOL.length; g++) {
      var d = GRUP_TOMBOL[g][1];
      for (var i = 0; i < d.length; i++) if (d[i][1] === keyCode) return d[i];
    }
    return null;
  }

  var root, padArea, panel, btnVis, btnAtur;

  function initHUD() {
    patchRPGMakerTouch();

    var style = document.createElement('style');
    style.textContent = [
      '#ocg-root { position: fixed; inset: 0; z-index: 99990; pointer-events: none; user-select: none; -webkit-user-select: none; touch-action: none; font-family: sans-serif; }',
      '#ocg-topbar { position: fixed; top: 8px; left: 50%; transform: translateX(-50%); display: flex; gap: 6px; pointer-events: auto; z-index: 99999; }',
      '.ocg-pill { background: rgba(14, 18, 34, 0.55); color: #fff; border: 1px solid rgba(255,255,255,0.25); border-radius: 999px; padding: 5px 11px; font-size: 11px; font-weight: 700; backdrop-filter: blur(4px); cursor: pointer; }',
      '.ocg-pill.aktif { background: #2f6bea; border-color: #8cb8ff; }',
      '.ocg-pill.redup { opacity: 0.35; }',
      '.ocg-pill.ocg-geser { padding: 5px 8px; letter-spacing: -1px; touch-action: none; }',
      '#ocg-topbar.seret .ocg-pill { background: #2f6bea; }',
      '#ocg-pad-area { position: fixed; inset: 0; transition: opacity .2s ease; }',
      /* tersembunyi = benar-benar hilang: .ocg-item punya pointer-events sendiri, jadi opacity 0 saja masih menelan ketukan ke game */
      '#ocg-pad-area.sembunyi { opacity: 0; visibility: hidden; pointer-events: none; transition: opacity .2s ease, visibility 0s .2s; }',
      '#ocg-pad-area.sembunyi .ocg-item { pointer-events: none !important; }',
      '#ocg-topbar.redup .ocg-pill { opacity: 0.35; }',
      '.ocg-item { position: fixed; pointer-events: auto; transform-origin: top left; }',
      '#ocg-root.mode-edit .ocg-item { outline: 2px dashed #5b9bff; background: rgba(91,155,255,0.15); border-radius: 16px; }',
      '.ocg-dpad-box { width: 138px; height: 138px; position: relative; }',
      '.ocg-vbtn { position: absolute; display: flex; align-items: center; justify-content: center; background: rgba(18, 24, 44, var(--op, 0.45)); border: 1.5px solid rgba(255,255,255, calc(var(--op, 0.45) * 0.7 + 0.05)); color: rgba(255,255,255, calc(var(--op, 0.45) * 0.6 + 0.4)); font-weight: 800; backdrop-filter: blur(2px); }',
      '.ocg-vbtn { transition: transform .12s cubic-bezier(.2,.9,.3,1.4), background-color .12s ease, border-color .12s ease, box-shadow .12s ease; will-change: transform; }',
      '.ocg-vbtn.aktif { background: rgba(91, 155, 255, 0.72); border-color: #fff; transform: scale(0.9); box-shadow: 0 0 14px rgba(120, 175, 255, 0.55); transition-duration: .03s; }',
      /* jangkauan sentuh lebih lebar dari gambarnya: jari tidak harus tepat di tombol */
      '.ocg-item.ocg-tb::before { content: ""; position: absolute; inset: -12px; border-radius: 50%; }',
      '#ocg-ctrl-wrap::before { content: ""; position: absolute; inset: -22px; border-radius: 30%; }',
      '#ocg-root.mode-edit .ocg-item::before { display: none; }',
      '.ocg-d-up    { top: 0;    left: 46px; width: 46px; height: 46px; border-radius: 12px 12px 4px 4px; }',
      '.ocg-d-down  { bottom: 0; left: 46px; width: 46px; height: 46px; border-radius: 4px 4px 12px 12px; }',
      '.ocg-d-left  { top: 46px; left: 0;    width: 46px; height: 46px; border-radius: 12px 4px 4px 12px; }',
      '.ocg-d-right { top: 46px; right: 0;   width: 46px; height: 46px; border-radius: 4px 12px 12px 4px; }',
      '.ocg-d-diag { width: 40px; height: 40px; border-radius: 50%; opacity: .55; }',
      '.ocg-analog-base { width: 130px; height: 130px; border-radius: 50%; background: rgba(18, 24, 44, var(--op, 0.4)); border: 2px solid rgba(255,255,255, calc(var(--op, 0.45) * 0.6 + 0.05)); position: relative; }',
      '.ocg-analog-knob { width: 52px; height: 52px; border-radius: 50%; background: rgba(255,255,255, calc(var(--op, 0.45) * 0.8 + 0.1)); border: 2px solid #fff; position: absolute; top: 37px; left: 37px; pointer-events: none; transition: transform .16s cubic-bezier(.2,.9,.3,1.3); will-change: transform; }',
      '.ocg-analog-knob.pegang { transition: none; background: rgba(150, 195, 255, 0.95); }',
      '.ocg-analog-base.aktif { border-color: rgba(140, 184, 255, 0.95); }',
      '.ocg-act-btn { border-radius: 50%; font-size: 13px; text-align: center; line-height: 1.1; overflow: hidden; }',
      /* panel atur kontroler */
      '#ocg-atur { position: fixed; inset: 0; background: rgba(6,10,24,0.78); z-index: 100012; display: none; align-items: center; justify-content: center; pointer-events: auto; padding: 12px; box-sizing: border-box; }',
      '#ocg-atur.on { display: flex; }',
      '.ocg-a-kartu { background: #141d45; color: #fff; border: 1px solid #2e408a; border-radius: 16px; padding: 12px; width: 100%; max-width: 420px; max-height: 92vh; max-height: 100%; box-sizing: border-box; overflow-y: auto; overscroll-behavior: contain; -webkit-overflow-scrolling: touch; touch-action: pan-y; font-size: 12px; }',
      /* baris judul + Tutup menempel di atas saat isi digulir */
      '.ocg-a-kartu > .ocg-a-kepala { position: sticky; top: -12px; margin: -12px -12px 0; padding: 12px 12px 6px; background: #141d45; z-index: 1; border-radius: 16px 16px 0 0; }',
      '.ocg-a-judul { font-size: 11px; color: #9aa6d6; margin: 10px 0 4px; }',
      '.ocg-a-baris { display: flex; gap: 6px; flex-wrap: wrap; }',
      '.ocg-a-b { flex: 1 1 auto; background: #1e2b63; border: 1px solid #394ea3; color: #fff; border-radius: 10px; padding: 8px 7px; font-size: 12px; font-weight: 700; }',
      '.ocg-a-b.on { background: #1f9d63; border-color: #5fd39a; }',
      '.ocg-a-b.hapus { flex: 0 0 auto; background: #5c2130; border-color: #a34a5e; }',
      '.ocg-a-kecil { flex: 0 0 auto; min-width: 38px; padding: 7px 5px; }',
      '.ocg-a-tombol { display: flex; gap: 6px; align-items: center; margin-top: 6px; }',
      '.ocg-a-tombol .nama { flex: 1 1 auto; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }',
      '.ocg-a-ket { font-size: 11px; color: #9aa6d6; margin-top: 8px; line-height: 1.35; }'
    ].join('\n');
    document.head.appendChild(style);

    root = document.createElement('div');
    root.id = 'ocg-root';
    root.innerHTML = '<div id="ocg-topbar">' +
      '<button type="button" class="ocg-pill ocg-geser" id="ocg-btn-geser" title="Seret untuk memindah bar ini">\u283F</button>' +
      '<button type="button" class="ocg-pill" id="ocg-btn-menu" style="display:none">\u2630 Menu</button>' +
      '<button type="button" class="ocg-pill" id="ocg-btn-vis">\uD83C\uDFAE Sembunyikan</button>' +
      '<button type="button" class="ocg-pill" id="ocg-btn-atur">\uD83D\uDD79 Atur</button></div>' +
      '<div id="ocg-pad-area"></div><div id="ocg-atur"></div>';
    document.body.appendChild(root);
    ['touchstart', 'touchmove', 'touchend', 'touchcancel', 'mousedown', 'mousemove', 'mouseup', 'pointerdown', 'pointerup', 'wheel']
      .forEach(function (jenis) { root.addEventListener(jenis, function (e) { e.stopPropagation(); }, { passive: false }); });

    padArea = document.getElementById('ocg-pad-area');
    panel = document.getElementById('ocg-atur');
    btnVis = document.getElementById('ocg-btn-vis');
    btnAtur = document.getElementById('ocg-btn-atur');

    btnVis.addEventListener('click', function () {
      if (isEditMode) { selesaiEdit(); return; }
      isVisible = !isVisible;
      localStorage.setItem('ocg_gamepad_visible', isVisible ? 'true' : 'false');
      syncVis();
    });
    btnAtur.addEventListener('click', function () { panel.classList.contains('on') ? tutupAtur() : bukaAtur(); });
    btnMenu = document.getElementById('ocg-btn-menu');
    btnMenu.addEventListener('click', function () { if (bukaMenu) { tutupAtur(); bukaMenu(); } });
    pasangGeserBar();
    // menu game (js/ocg_menu.js) bisa dimuat lebih dulu atau sesudah gamepad
    if (!bukaMenu && window.__OCG_MENU__ && window.__OCG_MENU__.buka) bukaMenu = window.__OCG_MENU__.buka;
    syncMenu();
    panel.addEventListener('click', function (e) { if (e.target === panel) tutupAtur(); });

    padArea.addEventListener('touchstart', function (e) { if (!isEditMode) { e.preventDefault(); syncTouches(e); } }, { passive: false });
    padArea.addEventListener('touchmove', function (e) { if (!isEditMode) { e.preventDefault(); syncTouches(e); } }, { passive: false });
    padArea.addEventListener('touchend', function (e) { if (!isEditMode) { e.preventDefault(); syncTouches(e); } }, { passive: false });
    padArea.addEventListener('touchcancel', releaseAllInputs);
    window.addEventListener('resize', function () { kotakArah = null; });

    renderPad();
    syncVis();
  }

  // --- BAR TOMBOL (Atur / Sembunyikan / Menu) BISA DIGESER: tidak menutupi tombol menu game. Letak tersimpan di HP. ---
  var KUNCI_BAR = 'ocg_topbar_pos', LETAK_BAR = [['Atas tengah', 50, 1], ['Atas kanan', 78, 1], ['Bawah tengah', 50, 90], ['Kiri tengah', 10, 45]];
  function letakBar(pos) {
    var bar = document.getElementById('ocg-topbar');
    if (!bar) return;
    if (!pos) { bar.style.left = ''; bar.style.top = ''; return; }
    bar.style.left = angka(pos.x, 3, 97, 50) + '%';
    bar.style.top = angka(pos.y, 0, 94, 1) + '%';
  }
  function simpanBar(pos) {
    try { if (pos) localStorage.setItem(KUNCI_BAR, JSON.stringify(pos)); else localStorage.removeItem(KUNCI_BAR); } catch (e) {}
    letakBar(pos);
  }
  function pasangGeserBar() {
    var bar = document.getElementById('ocg-topbar'), mulai = null, geser = false, abaikanKlik = false, sentuhTerakhir = 0;
    try { letakBar(JSON.parse(localStorage.getItem(KUNCI_BAR))); } catch (e) {}
    function titikDari(e) { var t = e.touches && e.touches.length ? e.touches[0] : (e.changedTouches && e.changedTouches[0]) || e; return t; }
    // Bar hanya bisa digeser lewat pegangan \u283F. Di HP, ketukan juga memicu mousedown/mousemove tiruan; tanpa
    // penyaring ini bar bisa "menempel" di jari dan pindah ke tempat ketukan berikutnya.
    function awal(e) {
      var sentuh = e.type === 'touchstart';
      if (sentuh) sentuhTerakhir = Date.now();
      else if (Date.now() - sentuhTerakhir < 1200 || (e.button !== undefined && e.button !== 0)) return;
      if (!(e.target && e.target.id === 'ocg-btn-geser')) { mulai = null; return; }
      var t = titikDari(e), r = bar.getBoundingClientRect ? bar.getBoundingClientRect() : { left: 0, top: 0, width: 0 };
      mulai = { x: t.clientX, y: t.clientY, cx: r.left + r.width / 2, ty: r.top, grip: true, mouse: !sentuh };
      geser = false;
    }
    function gerak(e) {
      if (!mulai) return;
      var mouse = e.type === 'mousemove';
      if (mouse !== mulai.mouse) return;
      if (mouse && !(e.buttons & 1)) { akhir(); return; }
      var t = titikDari(e), dx = t.clientX - mulai.x, dy = t.clientY - mulai.y;
      if (!geser && (mulai.grip ? Math.abs(dx) + Math.abs(dy) > 3 : Math.abs(dx) + Math.abs(dy) > 14)) { geser = true; bar.classList.add('seret'); }
      if (!geser) return;
      if (e.preventDefault) e.preventDefault();
      var W = window.innerWidth || 800, H = window.innerHeight || 450;
      letakBar({ x: 100 * (mulai.cx + dx) / W, y: 100 * (mulai.ty + dy) / H });
    }
    function akhir(e) {
      if (!mulai) return;
      if (e && e.type && (e.type === 'mouseup') !== mulai.mouse) return;
      if (geser) {
        abaikanKlik = true; setTimeout(function () { abaikanKlik = false; }, 350);
        var W = window.innerWidth || 800, H = window.innerHeight || 450, r = bar.getBoundingClientRect ? bar.getBoundingClientRect() : null;
        if (r) simpanBar({ x: 100 * (r.left + r.width / 2) / W, y: 100 * r.top / H });
      }
      bar.classList.remove('seret'); mulai = null; geser = false;
    }
    bar.addEventListener('touchstart', awal, { passive: true });
    bar.addEventListener('touchmove', gerak, { passive: false });
    bar.addEventListener('touchend', akhir);
    bar.addEventListener('touchcancel', akhir);
    bar.addEventListener('mousedown', awal);
    // tahap capture: lapisan gamepad menghentikan mouseup di jalan, sehingga dulu seretan tidak pernah berakhir
    document.addEventListener('mousemove', gerak, true);
    document.addEventListener('mouseup', akhir, true);
    // klik sesudah menyeret tidak dihitung sebagai tekan tombol
    bar.addEventListener('click', function (e) {
      if (abaikanKlik || (e.target && e.target.id === 'ocg-btn-geser')) { e.stopPropagation(); if (e.preventDefault) e.preventDefault(); }
    }, true);
  }

  function syncVis() {
    padArea.classList.toggle('sembunyi', !isVisible && !isEditMode);
    btnVis.classList.toggle('redup', !isVisible && !isEditMode);
    document.getElementById('ocg-topbar').classList.toggle('redup', !isVisible && !isEditMode);
    btnVis.classList.toggle('aktif', isEditMode);
    btnVis.textContent = isEditMode ? '\u2713 Simpan posisi' : (isVisible ? '\uD83C\uDFAE Sembunyikan' : '\uD83C\uDFAE Pad');
    btnAtur.style.display = isEditMode ? 'none' : 'inline-block';
    if (typeof syncMenu === 'function') syncMenu();
    root.classList.toggle('mode-edit', isEditMode);
    if (!isVisible) releaseAllInputs();
  }

  // --- GAMBAR KONTROLER & TOMBOL ---
  function renderPad() {
    releaseAllInputs();
    var c = cfg.controller;
    root.style.setProperty('--op', c.opacity);
    var h = '<div class="ocg-item" id="ocg-ctrl-wrap" style="left:' + c.x + '%;top:' + c.y + '%;transform:scale(' + c.scale + ')">';
    if (c.type === 'analog') {
      h += '<div class="ocg-analog-base" id="ocg-analog"><div class="ocg-analog-knob" id="ocg-knob"></div></div>';
    } else {
      h += '<div class="ocg-dpad-box">' +
        '<div class="ocg-vbtn ocg-d-up" data-act="up" data-code="38" data-key="ArrowUp" data-kc="ArrowUp">\u25B2</div>' +
        '<div class="ocg-vbtn ocg-d-down" data-act="down" data-code="40" data-key="ArrowDown" data-kc="ArrowDown">\u25BC</div>' +
        '<div class="ocg-vbtn ocg-d-left" data-act="left" data-code="37" data-key="ArrowLeft" data-kc="ArrowLeft">\u25C0</div>' +
        '<div class="ocg-vbtn ocg-d-right" data-act="right" data-code="39" data-key="ArrowRight" data-kc="ArrowRight">\u25B6</div>' +
        (c.type === 'dpad8' ?
          '<div class="ocg-vbtn ocg-d-diag" style="top:0;left:0" data-act="up" data-code="38" data-key="ArrowUp" data-kc="ArrowUp" data-act2="left" data-code2="37" data-key2="ArrowLeft"></div>' +
          '<div class="ocg-vbtn ocg-d-diag" style="top:0;right:0" data-act="up" data-code="38" data-key="ArrowUp" data-kc="ArrowUp" data-act2="right" data-code2="39" data-key2="ArrowRight"></div>' +
          '<div class="ocg-vbtn ocg-d-diag" style="bottom:0;left:0" data-act="down" data-code="40" data-key="ArrowDown" data-kc="ArrowDown" data-act2="left" data-code2="37" data-key2="ArrowLeft"></div>' +
          '<div class="ocg-vbtn ocg-d-diag" style="bottom:0;right:0" data-act="down" data-code="40" data-key="ArrowDown" data-kc="ArrowDown" data-act2="right" data-code2="39" data-key2="ArrowRight"></div>' : '') +
        '</div>';
    }
    h += '</div>';
    cfg.buttons.forEach(function (b, idx) {
      var sz = Math.round(b.size * cfg.btnScale);
      h += '<div class="ocg-item ocg-tb" data-bidx="' + idx + '" style="left:' + b.x + '%;top:' + b.y + '%">' +
        '<div class="ocg-vbtn ocg-act-btn" style="position:relative;width:' + sz + 'px;height:' + sz + 'px;font-size:' + Math.max(10, Math.round(sz / 4)) + 'px" ' +
        'data-act="' + esc(b.action) + '" data-code="' + b.keyCode + '" data-key="' + esc(b.key) + '" data-kc="' + esc(b.code) + '">' + esc(b.label) + '</div></div>';
    });
    padArea.innerHTML = h;
    pasangGeser();
    pasangAnalog();
  }

  // --- MODE UBAH POSISI (seret) ---
  function pasangGeser() {
    padArea.querySelectorAll('.ocg-item').forEach(function (item) {
      var dragging = false, offX = 0, offY = 0;
      item.addEventListener('touchstart', function (e) {
        if (!isEditMode) return;
        e.preventDefault();
        var t = e.touches[0], rect = item.getBoundingClientRect();
        dragging = true; offX = t.clientX - rect.left; offY = t.clientY - rect.top;
      }, { passive: false });
      item.addEventListener('touchmove', function (e) {
        if (!isEditMode || !dragging) return;
        e.preventDefault();
        var t = e.touches[0];
        var px = Math.max(0, Math.min(92, ((t.clientX - offX) / window.innerWidth) * 100));
        var py = Math.max(5, Math.min(92, ((t.clientY - offY) / window.innerHeight) * 100));
        item.style.left = px.toFixed(1) + '%';
        item.style.top = py.toFixed(1) + '%';
        if (item.id === 'ocg-ctrl-wrap') {
          cfg.controller.x = Number(px.toFixed(1)); cfg.controller.y = Number(py.toFixed(1));
        } else {
          var b = cfg.buttons[Number(item.getAttribute('data-bidx'))];
          if (b) { b.x = Number(px.toFixed(1)); b.y = Number(py.toFixed(1)); }
        }
      }, { passive: false });
      item.addEventListener('touchend', function () { dragging = false; });
    });
  }
  function mulaiEdit() {
    tutupAtur();
    isEditMode = true;
    releaseAllInputs();
    syncVis();
  }
  function selesaiEdit() {
    isEditMode = false;
    simpanCfg();
    syncVis();
  }

  // --- RASA KONTROL ---
  // Arah dibaca dari SUDUT jari terhadap pusat D-Pad/analog (bukan dari panah yang tepat tersentuh), jadi jari bisa
  // menggeser memutar tanpa terputus, dan tetap terbaca walau sedikit keluar dari gambar. Ada histeresis agar arah
  // tidak bergetar di perbatasan, zona mati kecil di tengah, getar halus saat ditekan, dan jangkauan tombol diperluas.
  var jariArah = null, sektorKini = -1, kotakArah = null, tombolDitekan = [];
  var ARAH_KEY = { up: [38, 'ArrowUp'], down: [40, 'ArrowDown'], left: [37, 'ArrowLeft'], right: [39, 'ArrowRight'] };
  function getar(ms) {
    if (!cfg.haptic) return;
    try { if (window.OCTAPK && OCTAPK.getar) { OCTAPK.getar(ms || 10); return; } } catch (e) {}
    try { if (navigator.vibrate) navigator.vibrate(ms || 10); } catch (e) {}
  }
  function ukurArah() {
    var w = document.getElementById('ocg-ctrl-wrap'), isi = w && (document.getElementById('ocg-analog') || w.querySelector('.ocg-dpad-box'));
    if (!isi) return null;
    var r = isi.getBoundingClientRect();
    return { x: r.left + r.width / 2, y: r.top + r.height / 2, r: r.width / 2 };
  }
  // sektor 0..7 searah jarum jam mulai kanan (0 kanan, 2 bawah, 4 kiri, 6 atas, ganjil = diagonal)
  function lebarSektor(s) {
    var t = cfg.controller.type;
    if (t === 'dpad') return s % 2 ? 0 : 45;                // 4 arah: diagonal tidak ada
    if (t === 'analog') return s % 2 ? 16 : 29;             // analog: diagonal sempit, arah lurus lebih mudah
    return 22.5;                                            // D-Pad 8 arah: rata
  }
  function bedaSudut(a, b) { var d = Math.abs(a - b) % 360; return d > 180 ? 360 - d : d; }
  function cariSektor(dx, dy, rad) {
    var jarak = Math.sqrt(dx * dx + dy * dy), mati = rad * (cfg.controller.type === 'analog' ? 0.22 : 0.16);
    if (jarak < (sektorKini >= 0 ? mati * 0.7 : mati)) return -1;
    var sudut = (Math.atan2(dy, dx) * 180 / Math.PI + 360) % 360;
    if (sektorKini >= 0 && bedaSudut(sudut, sektorKini * 45) <= lebarSektor(sektorKini) + 9) return sektorKini;   // histeresis
    var terbaik = -1, beda = 999;
    for (var s = 0; s < 8; s++) {
      var lb = lebarSektor(s); if (!lb) continue;
      var d = bedaSudut(sudut, s * 45);
      if (d <= lb && d < beda) { beda = d; terbaik = s; }
    }
    return terbaik;
  }
  function arahDariSektor(s) {
    return { right: s === 7 || s === 0 || s === 1, down: s >= 1 && s <= 3, left: s >= 3 && s <= 5, up: s >= 5 && s <= 7 };
  }
  function aturArah(s, dx, dy) {
    var knob = document.getElementById('ocg-knob');
    if (knob && kotakArah) {
      var maxR = kotakArah.r * 0.72, j = Math.sqrt(dx * dx + dy * dy) || 1, k = jariArah === null ? 0 : Math.min(1, maxR / j);
      knob.classList.toggle('pegang', jariArah !== null);
      knob.style.transform = k ? 'translate(' + (dx * k).toFixed(1) + 'px,' + (dy * k).toFixed(1) + 'px)' : 'translate(0,0)';
      var an = document.getElementById('ocg-analog'); if (an) an.classList.toggle('aktif', jariArah !== null);
    }
    if (s === sektorKini) return;
    var lama = arahDariSektor(sektorKini), baru = arahDariSektor(s), n;
    sektorKini = s;
    for (n in ARAH_KEY) if (lama[n] && !baru[n]) triggerInput(n, ARAH_KEY[n][0], ARAH_KEY[n][1], ARAH_KEY[n][1], false);   // lepas dulu
    for (n in ARAH_KEY) if (baru[n] && !lama[n]) triggerInput(n, ARAH_KEY[n][0], ARAH_KEY[n][1], ARAH_KEY[n][1], true);
    var wrap = document.getElementById('ocg-ctrl-wrap');
    if (wrap) wrap.querySelectorAll('.ocg-vbtn').forEach(function (el) {
      var a1 = el.getAttribute('data-act'), a2 = el.getAttribute('data-act2');
      el.classList.toggle('aktif', a2 ? !!(baru[a1] && baru[a2]) : !!(baru[a1] && !(cfg.controller.type === 'dpad8' && s % 2)));
    });
    if (s >= 0) getar(s % 2 ? 6 : 8);
  }
  function tombolDi(t) {
    var el = document.elementFromPoint && document.elementFromPoint(t.clientX, t.clientY);
    if (el && el.classList && el.classList.contains('ocg-item') && el.querySelector) el = el.querySelector('.ocg-act-btn') || el;
    if (el && el.classList && el.classList.contains('ocg-act-btn')) return el;
    // di luar gambar: tombol terdekat dalam jangkauan (jari bergeser dari satu tombol ke sebelahnya tetap terbaca)
    var hasil = null, skor = 1.35;
    padArea.querySelectorAll('.ocg-act-btn').forEach(function (b) {
      var r = b.getBoundingClientRect(), rr = r.width / 2 || 1;
      var d = Math.sqrt(Math.pow(t.clientX - r.left - rr, 2) + Math.pow(t.clientY - r.top - r.height / 2, 2)) / rr;
      if (d < skor) { skor = d; hasil = b; }
    });
    return hasil;
  }
  function pasangAnalog() { jariArah = null; sektorKini = -1; kotakArah = null; }

  // --- MULTI-SENTUH: satu jari untuk arah, jari lain untuk tombol ---
  function syncTouches(e) {
    if (isEditMode || !isVisible) return;
    var i, t, ada = false;
    if (e.type === 'touchstart' && e.changedTouches) {
      for (i = 0; i < e.changedTouches.length; i++) {
        t = e.changedTouches[i];
        if (jariArah !== null) break;
        var el = document.elementFromPoint && document.elementFromPoint(t.clientX, t.clientY);
        var wr = document.getElementById('ocg-ctrl-wrap');
        if (el && wr && wr.contains && wr.contains(el)) { jariArah = t.identifier; kotakArah = ukurArah(); }
      }
    }
    var tekan = [];
    for (i = 0; i < (e.touches || []).length; i++) {
      t = e.touches[i];
      if (t.identifier === jariArah && jariArah !== null) {
        ada = true;
        if (!kotakArah) kotakArah = ukurArah();
        if (kotakArah) { var dx = t.clientX - kotakArah.x, dy = t.clientY - kotakArah.y; aturArah(cariSektor(dx, dy, kotakArah.r), dx, dy); }
        continue;
      }
      var b = tombolDi(t);
      if (b && tekan.indexOf(b) < 0) tekan.push(b);
    }
    if (!ada && jariArah !== null) { jariArah = null; aturArah(-1, 0, 0); }
    else if (!ada && sektorKini >= 0) aturArah(-1, 0, 0);
    var mau = {}, baruDitekan = false;
    padArea.querySelectorAll('.ocg-act-btn').forEach(function (btn) {
      var on = tekan.indexOf(btn) >= 0;
      if (on && tombolDitekan.indexOf(btn) < 0) baruDitekan = true;
      btn.classList.toggle('aktif', on);
      var k1 = btn.getAttribute('data-act') + '|' + btn.getAttribute('data-code') + '|' + (btn.getAttribute('data-key') || '') + '|' + (btn.getAttribute('data-kc') || '');
      mau[k1] = mau[k1] || on;
    });
    tombolDitekan = tekan;
    Object.keys(mau).forEach(function (k) {
      var p = k.split('|');
      triggerInput(p[0], Number(p[1]), p[2], p[3], mau[k]);
    });
    if (baruDitekan) getar(12);
  }

  // --- PANEL ATUR KONTROLER ---
  var pilihUntuk = null;    // null = tidak memilih; -1 = tombol baru; n = ganti tombol ke-n
  function bukaAtur() { releaseAllInputs(); pilihUntuk = null; renderAtur(); panel.classList.add('on'); }
  function tutupAtur() { panel.classList.remove('on'); pilihUntuk = null; }
  function pilihan(nilai, kini, label, data) {
    return '<button type="button" class="ocg-a-b' + (Math.abs(nilai - kini) < 0.001 ? ' on' : '') + '" ' + data + '="' + nilai + '">' + label + '</button>';
  }
  function renderAtur() {
    var c = cfg.controller, h = '<div class="ocg-a-kartu">';
    h += '<div class="ocg-a-kepala" style="display:flex;justify-content:space-between;align-items:center"><b>\uD83D\uDD79 Atur kontroler</b>' +
      '<button type="button" class="ocg-a-b ocg-a-kecil" data-a="tutup">Tutup</button></div>';
    if (pilihUntuk !== null) {
      h += '<div class="ocg-a-judul">' + (pilihUntuk < 0 ? 'Tombol baru meniru tombol PC:' : 'Ganti tombol PC untuk "' + esc(cfg.buttons[pilihUntuk].label) + '":') + '</div>';
      GRUP_TOMBOL.forEach(function (g) {
        h += '<div class="ocg-a-judul">' + g[0] + '</div><div class="ocg-a-baris">';
        g[1].forEach(function (k) { h += '<button type="button" class="ocg-a-b ocg-a-kecil" data-kode="' + k[1] + '">' + esc(k[0]) + '</button>'; });
        h += '</div>';
      });
      h += '<div class="ocg-a-baris" style="margin-top:10px"><button type="button" class="ocg-a-b" data-a="batal">Batal</button></div></div>';
      panel.innerHTML = h;
      ikatAtur();
      return;
    }
    h += '<div class="ocg-a-judul">Preset tata letak controller (tombolnya tetap bisa diganti tombol PC di bawah)</div><div class="ocg-a-baris">' +
      ['xbox', 'ps', 'switch', 'retro'].map(function (n) {
        return '<button type="button" class="ocg-a-b' + (cfg.preset === n ? ' on' : '') + '" data-preset="' + n + '">' + NAMA_PRESET[n] + '</button>';
      }).join('') + '</div>';
    h += '<div class="ocg-a-judul">Jenis kontroler arah</div><div class="ocg-a-baris">' +
      ['dpad', 'dpad8', 'analog'].map(function (t, i) {
        return '<button type="button" class="ocg-a-b' + (c.type === t ? ' on' : '') + '" data-jenis="' + t + '">' + ['D-Pad 4 arah', 'D-Pad 8 arah', 'Analog'][i] + '</button>';
      }).join('') + '</div>';
    h += '<div class="ocg-a-judul">Transparansi (makin kecil makin tembus pandang)</div><div class="ocg-a-baris">' +
      PILIH_OPASITAS.map(function (o) { return pilihan(o, c.opacity, Math.round(o * 100) + '%', 'data-op'); }).join('') + '</div>';
    h += '<div class="ocg-a-judul">Ukuran kontroler arah</div><div class="ocg-a-baris">' +
      PILIH_UKURAN.map(function (u) { return pilihan(u, c.scale, Math.round(u * 100) + '%', 'data-skala'); }).join('') + '</div>';
    h += '<div class="ocg-a-judul">Ukuran tombol</div><div class="ocg-a-baris">' +
      PILIH_UKURAN.map(function (u) { return pilihan(u, cfg.btnScale, Math.round(u * 100) + '%', 'data-skalab'); }).join('') + '</div>';
    h += '<div class="ocg-a-judul">Getar halus saat tombol ditekan</div><div class="ocg-a-baris">' +
      '<button type="button" class="ocg-a-b' + (cfg.haptic ? ' on' : '') + '" data-getar="1">Nyala</button>' +
      '<button type="button" class="ocg-a-b' + (cfg.haptic ? '' : ' on') + '" data-getar="0">Mati</button></div>';
    h += '<div class="ocg-a-judul">Letak bar tombol ini (Atur, Sembunyikan). Bisa juga diseret lewat \u283F.</div><div class="ocg-a-baris">' +
      LETAK_BAR.map(function (l, i) { return '<button type="button" class="ocg-a-b" data-bar="' + i + '">' + l[0] + '</button>'; }).join('') + '</div>';
    h += '<div class="ocg-a-judul">Tombol (' + cfg.buttons.length + '/' + MAKS_TOMBOL + '). Tiap tombol meniru satu tombol keyboard PC atau mouse (klik &amp; scroll).</div>';
    cfg.buttons.forEach(function (b, i) {
      h += '<div class="ocg-a-tombol"><span class="nama"><b>' + esc(b.label) + '</b> = ' + esc(namaTombolPC(b.keyCode)) + '</span>' +
        '<button type="button" class="ocg-a-b ocg-a-kecil" data-ganti="' + i + '">Tombol PC</button>' +
        '<button type="button" class="ocg-a-b ocg-a-kecil" data-nama="' + i + '">Nama</button>' +
        '<button type="button" class="ocg-a-b ocg-a-kecil hapus" data-hapus="' + i + '">Hapus</button></div>';
    });
    h += '<div class="ocg-a-baris" style="margin-top:8px">' +
      (cfg.buttons.length < MAKS_TOMBOL ? '<button type="button" class="ocg-a-b" data-a="tambah">+ Tambah tombol</button>' : '') +
      '<button type="button" class="ocg-a-b" data-a="posisi">\u270E Ubah posisi</button></div>' +
      '<div class="ocg-a-baris" style="margin-top:6px"><button type="button" class="ocg-a-b" data-a="reset">\u21BA Kembali ke bawaan</button></div>' +
      '<div class="ocg-a-ket">Tombol baru muncul di tengah kanan layar. Pakai "Ubah posisi" untuk menyeretnya, lalu ketuk "Simpan posisi" di atas. Semua pilihan tersimpan di HP ini.</div></div>';
    panel.innerHTML = h;
    ikatAtur();
  }
  function ubahDanSimpan() { rapikanCfg(); simpanCfg(); renderPad(); syncVis(); renderAtur(); }
  function ikatAtur() {
    panel.querySelectorAll('[data-a]').forEach(function (b) {
      b.addEventListener('click', function () {
        var a = b.getAttribute('data-a');
        if (a === 'tutup') tutupAtur();
        else if (a === 'batal') { pilihUntuk = null; renderAtur(); }
        else if (a === 'tambah') { pilihUntuk = -1; renderAtur(); }
        else if (a === 'posisi') mulaiEdit();
        else if (a === 'reset') {
          try { localStorage.removeItem(KUNCI); localStorage.removeItem(KUNCI_LAMA); } catch (e) {}
          simpanBar(null);
          cfg = salin(buildCfg); rapikanCfg(); renderPad(); syncVis(); renderAtur();
        }
      });
    });
    panel.querySelectorAll('[data-bar]').forEach(function (b) {
      b.addEventListener('click', function () { var l = LETAK_BAR[Number(b.getAttribute('data-bar'))]; simpanBar(l[1] === 50 && l[2] === 1 ? null : { x: l[1], y: l[2] }); });
    });
    panel.querySelectorAll('[data-preset]').forEach(function (b) {
      b.addEventListener('click', function () {
        var n = b.getAttribute('data-preset'), baru = tombolPreset(n);
        if (!baru || cfg.preset === n) return;
        var ok = true;
        if (!cfg.preset && cfg.buttons.length) {
          try { ok = typeof window.confirm !== 'function' || window.confirm('Tombol yang kamu atur sekarang diganti tombol preset ' + NAMA_PRESET[n] + '. Lanjut?'); } catch (e) { ok = true; }
        }
        if (!ok) return;
        if (cfg.preset && TATA[cfg.preset]) {
          // Xbox <-> PlayStation: hanya simbol yang berganti, tombol PC yang sudah kamu atur per posisi tetap dipakai
          var lama = {};
          cfg.buttons.forEach(function (t) { lama[t.x + ',' + t.y] = t; });
          baru.forEach(function (t) {
            var l = lama[t.x + ',' + t.y];
            if (l && /^(xbox|ps)$/.test(n) && /^(xbox|ps)$/.test(cfg.preset)) { t.keyCode = l.keyCode; t.key = l.key; t.code = l.code; t.action = l.action; }
          });
        }
        cfg.preset = n; cfg.buttons = baru; ubahDanSimpan();
      });
    });
    panel.querySelectorAll('[data-jenis]').forEach(function (b) {
      b.addEventListener('click', function () { cfg.controller.type = b.getAttribute('data-jenis'); ubahDanSimpan(); });
    });
    panel.querySelectorAll('[data-op]').forEach(function (b) {
      b.addEventListener('click', function () { cfg.controller.opacity = Number(b.getAttribute('data-op')); ubahDanSimpan(); });
    });
    panel.querySelectorAll('[data-skala]').forEach(function (b) {
      b.addEventListener('click', function () { cfg.controller.scale = Number(b.getAttribute('data-skala')); ubahDanSimpan(); });
    });
    panel.querySelectorAll('[data-getar]').forEach(function (b) {
      b.addEventListener('click', function () { cfg.haptic = b.getAttribute('data-getar') === '1'; ubahDanSimpan(); if (cfg.haptic) getar(15); });
    });
    panel.querySelectorAll('[data-skalab]').forEach(function (b) {
      b.addEventListener('click', function () { cfg.btnScale = Number(b.getAttribute('data-skalab')); ubahDanSimpan(); });
    });
    panel.querySelectorAll('[data-hapus]').forEach(function (b) {
      b.addEventListener('click', function () { cfg.buttons.splice(Number(b.getAttribute('data-hapus')), 1); ubahDanSimpan(); });
    });
    panel.querySelectorAll('[data-ganti]').forEach(function (b) {
      b.addEventListener('click', function () { pilihUntuk = Number(b.getAttribute('data-ganti')); renderAtur(); });
    });
    panel.querySelectorAll('[data-nama]').forEach(function (b) {
      b.addEventListener('click', function () {
        var t = cfg.buttons[Number(b.getAttribute('data-nama'))], baru = null;
        try { baru = window.prompt('Nama tombol (maks. 8 huruf):', t.label); } catch (e) {}
        if (baru != null && String(baru).trim()) { t.label = String(baru).trim().slice(0, 8); ubahDanSimpan(); }
      });
    });
    panel.querySelectorAll('[data-kode]').forEach(function (b) {
      b.addEventListener('click', function () { pasangTombolPC(Number(b.getAttribute('data-kode'))); });
    });
  }
  function pasangTombolPC(keyCode) {
    var k = cariTombolPC(keyCode);
    if (!k) return;
    if (pilihUntuk !== null && pilihUntuk >= 0 && cfg.buttons[pilihUntuk]) {
      var t = cfg.buttons[pilihUntuk], namaLama = namaTombolPC(t.keyCode);
      if (t.label === namaLama || t.label === '?') t.label = k[0];
      t.action = kodeMouse(k[1]) ? 'mouse' : 'custom'; t.keyCode = k[1]; t.key = k[2]; t.code = k[3];
    } else if (cfg.buttons.length < MAKS_TOMBOL) {
      var n = cfg.buttons.length, id = 'btn_u' + Date.now().toString(36);
      cfg.buttons.push({ id: id, label: k[0], action: kodeMouse(k[1]) ? 'mouse' : 'custom', keyCode: k[1], key: k[2], code: k[3],
                         x: 62 - 9 * (n % 3), y: 30 + 10 * (Math.floor(n / 3) % 4), size: 46 });
    }
    pilihUntuk = null;
    ubahDanSimpan();
  }

  // tombol "Menu" di bar atas: jalan pasti ke menu game saat tombol menu di pojok disembunyikan
  var btnMenu = null, bukaMenu = null, menuTampil = false;
  function syncMenu() {
    if (!btnMenu) return;
    btnMenu.style.display = (bukaMenu && menuTampil && !isEditMode) ? 'inline-block' : 'none';
  }
  window.__OCG_PAD__ = {
    bukaAtur: function () { if (root) bukaAtur(); },
    pasangMenu: function (fn) { bukaMenu = fn; syncMenu(); },
    tampilMenu: function (v) { menuTampil = !!v; syncMenu(); },
    tampil: function (v) { if (!root) return; isVisible = !!v; localStorage.setItem('ocg_gamepad_visible', isVisible ? 'true' : 'false'); syncVis(); },
    cfg: function () { return cfg; },
    preset: function (n) { return tombolPreset(n); },
    tombolPC: function (keyCode) { return cariTombolPC(keyCode); },
    tekan: function (keyCode, pressed) {
      var k = cariTombolPC(keyCode);
      if (k) triggerInput('custom', k[1], k[2], k[3], !!pressed);
    }
  };

  document.readyState === 'loading'
    ? document.addEventListener('DOMContentLoaded', initHUD)
    : initHUD();
})();
"""


def _sisip_skrip(html, nama_js):
    tag = f'<script type="text/javascript" src="{nama_js}"></script>\n'.encode()
    m = None
    for m in re.finditer(rb"</body\s*>", html, re.I):
        pass
    if m:
        return html[:m.start()] + tag + html[m.start():]
    return html + b"\n" + tag


def _tandatangani(p):
    """Tanda tangani APK dengan kunci bersama. -> True / False."""
    alat, ks = alat_tanda_tangan(), _kunci_apk()
    if not (alat["apksigner"] and ks):
        print("  [!] apksigner/keytool belum ada -> APK belum ditandatangani dan BELUM bisa dipasang.")
        print("      Pasang: pkg install apksigner openjdk-17   lalu ulangi.")
        return False
    err = tanda_tangan_apk(p, alat, ks)
    if err:
        print(f"  [!] Gagal menandatangani: {err[:300]}")
        return False
    return True


def perintah_apksigner(apksigner, ks, p, v1=None):
    """Argumen apksigner sign. v2 dan v3 selalu dibuat; v1 (skema JAR, hanya dibutuhkan Android 5 dan 6) mengikuti
    pengaturan apk_tanda_v1. v1 menghitung hash setiap berkas di APK sekali lagi, jadi mematikannya membuat
    tanda tangan lebih cepat dan HP tidak bekerja sekeras itu."""
    if v1 is None:
        v1 = bool(SET.get("apk_tanda_v1", False))
    return [apksigner, "sign", "--ks", ks, "--ks-pass", f"pass:{KUNCI_PASS}", "--key-pass", f"pass:{KUNCI_PASS}",
            "--ks-key-alias", "penerjemah", "--v1-signing-enabled", "true" if v1 else "false",
            "--v2-signing-enabled", "true", "--v3-signing-enabled", "true", p]


def tanda_tangan_apk(p, alat, ks):
    """Tanda tangani satu APK (aplikasi Android: lewat PENANDA, Termux/PC: apksigner). -> "" bila berhasil,
    atau pesan galat."""
    v1 = bool(SET.get("apk_tanda_v1", False))
    if PENANDA is not None:
        return str(PENANDA.tandatangani(p, ks, KUNCI_PASS, "penerjemah", v1) or "")
    r = subprocess.run(perintah_apksigner(alat["apksigner"], ks, p, v1), capture_output=True, text=True)
    if os.path.exists(p + ".idsig"):
        os.remove(p + ".idsig")
    if r.returncode != 0:
        return (r.stderr or r.stdout).strip() or f"apksigner keluar dengan kode {r.returncode}"
    return ""


def file_apk_web(pr):
    return os.path.join(DIR_APK_HASIL, f"{aman_nama(pr.nama)}_android.apk")


def _ada_video(folder):
    for r, ds, fs in os.walk(folder):
        ds[:] = [d for d in ds if not d.startswith("_")]
        if any(f.lower().endswith(EKS_VIDEO_K) for f in fs):
            return True
    return False


def _kompres_dulu(pr, opsi):
    """Belum ada salinan _android: tawarkan Kecilkan ukuran (menu 15) dulu. Media yang lebih kecil membuat APK
    lebih kecil, menulisnya lebih cepat, dan game lebih ringan di HP. Video bisa sekalian dibatasi 720p.
    opsi kompres: True/False (uji/otomatis), video_720: True/False. -> True bila kompres dijalankan."""
    mau = opsi.get("kompres")
    if mau is None:
        mau = tanya("Kecilkan ukuran media dulu (menu 15)? APK lebih kecil dan game lebih ringan di HP (y/n)",
                    "n").lower().startswith("y")
    if not mau:
        print("  Tips: jalankan Kecilkan ukuran (menu 15, simpan ke _android) dulu agar APK jauh lebih kecil.")
        return False
    lama = SET.get("video_tinggi_maks", 0)
    v720 = opsi.get("video_720")
    if v720 is None and not int(lama or 0) and _ada_video(pr.folder):
        v720 = tanya("Kecilkan video ke 720p? File jauh lebih kecil dan HP tidak berat memutarnya (y/n)",
                     "y").lower().startswith("y")
    if v720:
        SET["video_tinggi_maks"] = 720           # hanya untuk kompres kali ini; pengaturan tersimpan tidak diubah
    try:
        aksi_kompres(pr)
    finally:
        SET["video_tinggi_maks"] = lama
    return True


def sumber_segar_android(pr, kecil):
    """Salinan _android (hasil Kecilkan ukuran) hanya potret saat dikompres: data teks (data/*.json, js/plugins.js,
    plugin buatan Inject) di sana bisa masih bahasa asli. -> (pilih {rel: path_folder_game}, buang set(rel)).
    rel relatif terhadap akar folder game/salinan. Non-media selalu diambil dari folder game (hasil Inject terbaru);
    media diambil dari folder game hanya bila Inject/terjemahan gambar mengubahnya (selain itu versi kecil dipakai).
    File non-media yang sudah tidak ada di folder game (mis. plugin terjemahan setelah Pulihkan) tidak ikut."""
    berubah = {r for _, _, r in file_berubah(pr)}
    berubah |= {os.path.relpath(x, pr.folder).replace(os.sep, "/") for x in pr.daftar_dibuat() if os.path.isfile(x)}
    bb, bd, _ = file_khusus_pc(pr)
    pilih, buang = {}, set()

    eks_media = tuple(EKS_ENKRIP_MV) + EKS_PNG_K + EKS_AUDIO_K + EKS_VIDEO_K     # yang bisa dikecilkan (menu 15)

    def media(rel):
        return rel.lower().endswith(eks_media)

    for r, ds, fs in os.walk(kecil):
        ds[:] = [x for x in ds if not x.startswith("_")]
        for f in fs:
            rel = os.path.relpath(os.path.join(r, f), kecil).replace(os.sep, "/")
            g = os.path.join(pr.folder, *rel.split("/"))
            if media(rel):
                if rel in berubah and os.path.isfile(g):
                    pilih[rel] = g
            elif os.path.isfile(g):
                pilih[rel] = g
            elif not rel.lower().endswith(".oct_tmp"):
                buang.add(rel)
    for r, ds, fs in os.walk(pr.folder):
        ds[:] = [x for x in ds if not x.startswith(("_", "."))]
        for f in fs:
            g = os.path.join(r, f)
            rel = os.path.relpath(g, pr.folder).replace(os.sep, "/")
            if rel in pilih or os.path.exists(os.path.join(kecil, *rel.split("/"))):
                continue
            if f == APK_INFO or rel in bb or any(rel == d or rel.startswith(d + "/") for d in bd):
                continue
            if not media(rel) or rel in berubah:
                pilih[rel] = g                              # file baru sejak dikompres (mis. plugin terjemahan)
    return pilih, buang


def aksi_apk_web(pr, opsi=None):
    """Bangun APK Android dari game PC HTML5 (RPG Maker MV/MZ, TyranoScript) dengan templat pembungkus WebView.
    opsi (untuk uji/otomatis): {sumber: 'asli'|'kecil', nama, orientasi: landscape|portrait|sensor}."""
    opsi = opsi or {}
    if pr.engine not in MESIN_WEB:
        print("Fitur ini khusus RPG Maker MV/MZ dan TyranoScript (game HTML5).")
        if pr.engine == "RGSS":
            print("RPG Maker XP/VX/VX Ace adalah program Windows: mainkan lewat JoiPlay.")
        return False
    if dari_apk(pr):
        print("Game ini berasal dari APK: pakai menu K (Buat APK hasil terjemahan).")
        return False
    tpl = templat_pembungkus()
    if not tpl:
        print("Templat pembungkus (pembungkus.apk) tidak ditemukan. Di aplikasi Android templat sudah terpasang;")
        print("di Termux/PC, unduh pembungkus.apk dari halaman Releases dan taruh di samping penerjemah.py.")
        return False
    print(f"\n== BUAT APK DARI GAME PC: {pr.nama} ==")
    sumber = pr.folder
    kecil = os.path.join(DIR_ANDROID, pr.nama)
    terkemas = not cek_root(pr.folder) and paket_terbongkar(pr.folder)
    if terkemas:
        k = cari_kemasan(pr.folder)
        if k and k[1] in ("zip", "zipexe"):
            rapikan_nama_paket(pr, k[0], os.path.join(pr.kerja, "paket"))
        # game terkemas (package.nw / app.asar): isi game = hasil bongkaran (sudah berisi terjemahan setelah Inject)
        sumber = terkemas[2]
        print("  Sumber: isi kemasan game yang sudah dibongkar (Kecilkan ukuran dilewati untuk game terkemas).")
    elif os.path.isdir(kecil) and cek_root(kecil):
        pakai = opsi.get("sumber")
        if pakai is None:
            pakai = "kecil" if tanya("Pakai salinan hasil Kecilkan ukuran (APK lebih kecil)? (y/n)", "y").lower().startswith("y") else "asli"
        if pakai == "kecil":
            sumber = kecil
            print(f"  Sumber: salinan yang sudah dikecilkan ({kecil})")
    elif _kompres_dulu(pr, opsi):
        if os.path.isdir(kecil) and cek_root(kecil):
            sumber = kecil
            print(f"  Sumber: salinan yang sudah dikecilkan ({kecil})")
    r = cek_root(sumber)
    root = r[2] if r and r[0] == pr.engine else None
    if not root or not ci(root, "index.html"):
        print("  [!] index.html game tidak ditemukan. Game ini mungkin terkemas (mis. app.asar / exe NW.js) dan perlu dibongkar dulu.")
        return False
    judul, w, h = info_game_web(root, pr.engine)
    judul = (judul or pr.nama).strip()[:50]
    nama_app = (opsi.get("nama") or tanya("Nama aplikasi di HP", judul)).strip()[:50] or judul
    bawaan = "2" if h > w * 1.05 else "1"
    o = opsi.get("orientasi")
    if not o:
        j = tanya(f"Orientasi layar (game {w}x{h}): 1 mendatar (landscape) | 2 tegak (portrait) | 3 ikut putaran HP", bawaan)
        o = {"2": "portrait", "3": "sensor"}.get(j.strip(), "landscape")
    rpgm = pr.engine in ("MV", "MZ")
    layar = opsi.get("layar")
    if not layar:
        bawaan_l = "2" if SET.get("apk_mode_layar", "normal") == "stretch" else "1"
        layar = "stretch" if tanya("Mode layar: 1 normal (rasio asli, ada pinggir hitam) | 2 penuh (stretch, memenuhi layar HP)",
                                   bawaan_l).strip() == "2" else "normal"
    pad_cfg, kontrol = None, "gamepad"
    if rpgm:
        kontrol = opsi.get("kontrol")
        if not kontrol:
            bk = {"touchscreen": "2", "mati": "3"}.get(SET.get("apk_mode_kontrol", "gamepad"), "1")
            j = tanya("Kontrol: 1 gamepad virtual di layar | 2 layar sentuh penuh (pad bisa dimunculkan) | 3 tanpa pad", bk).strip()
            kontrol = {"2": "touchscreen", "3": "mati"}.get(j, "gamepad")
        if kontrol != "mati":
            pad_cfg = konfigurasi_pad(dict(opsi, kontrol=kontrol, layar=layar))
    # satu menu game (galeri, gold, FPS, dan cheat untuk MV/MZ). Opsi lama "cheat" saja ikut menyalakan menu.
    if "menu_ringan" not in opsi and not SET.get("apk_menu_ringan", False) and not (rpgm and opsi.get("cheat")):
        isi_menu = "buka galeri, +gold, tampilan & batas FPS" if rpgm else "buka galeri CG, tampilan FPS"
        opsi = dict(opsi, menu_ringan=tanya(f"Tambahkan menu game ({isi_menu})? (y/n)", "y").lower().startswith("y"))
    if rpgm and "cheat" not in opsi and not SET.get("apk_cheat", False) and \
            opsi.get("menu_ringan", SET.get("apk_menu_ringan", False)):
        opsi = dict(opsi, cheat=tanya("Isi juga cheat di menu (god mode, tembus tembok, pulihkan party, +10 level)? (y/n)",
                                      "n").lower().startswith("y"))
    menu_cfg = konfigurasi_menu_ringan(opsi, pr.engine, root)
    if menu_cfg and rpgm and not menu_cfg.get("galeri") and "galeri_switch" not in opsi:
        manual = tanya("Switch galeri tidak terdeteksi dari nama switch. Nomor switch galeri (mis. 21-40,55), Enter = lewati",
                       "").strip()
        if manual:
            menu_cfg = konfigurasi_menu_ringan(dict(opsi, galeri_switch=manual), pr.engine, root)
    render = opsi.get("render") or SET.get("mode_render_apk", "tajam")
    fix_tile = SET.get("fix_garis_hitam_webview", True)
    lancar_cfg = konfigurasi_lancar(opsi, pr.engine)               # bagian lancar_apk: beban gambar menyesuaikan HP
    font_cfg = konfigurasi_teks_jelas(pr.engine, untuk_apk=True)   # bagian teks_jelas: font/ukuran/garis tepi
    paket = nama_paket_game(pr.nama)

    z = zipfile.ZipFile(tpl)
    try:
        man = axml_ganti_string(z.read("AndroidManifest.xml"), {PAKET_TEMPLAT: paket, LABEL_TEMPLAT: nama_app})
    except (KeyError, ValueError) as e:
        print(f"  [!] Templat pembungkus rusak: {e}")
        return False
    if paket not in axml_string(man):
        print("  [!] Templat pembungkus tidak cocok (nama paket templat tidak ditemukan).")
        return False
    ganti = {"AndroidManifest.xml": man}
    ikon = buat_ikon_apk(_ikon_game_web(root, sumber, pr.folder, pr.kerja), nama_app)
    if ikon:
        png = [n for n in z.namelist() if n.startswith("res/") and n.lower().endswith(".png")]
        for n in [n for n in png if os.path.basename(n).lower() == "ikon.png"] or png:   # templat: res/drawable-nodpi*/ikon.png
            ganti[n] = ikon
    isi = _bangun_wadah(z, ganti, {})

    ada_m4a, n_file, total = False, 0, 0
    nama_www = []
    buang_audio, hemat_audio = audio_kembar_dibuang(root, pr.engine), 0
    berkas = []                                          # [(path_sumber, rel terhadap root)]
    for akar, ds, fs in os.walk(root):
        rel_akar = os.path.relpath(akar, root).replace(os.sep, "/")
        atas = rel_akar == "."
        ds[:] = sorted(d for d in ds if not d.startswith(".") and not (atas and d.lower() in _NWJS_DIR))
        for f in sorted(fs):
            berkas.append((os.path.join(akar, f), f if atas else f"{rel_akar}/{f}"))
    if sumber != pr.folder and not terkemas:      # salinan Kecilkan ukuran: teks/data terbaru dari folder game
        pilih, buang = sumber_segar_android(pr, sumber)
        awal_root = os.path.relpath(root, sumber).replace(os.sep, "/")
        awal_root = "" if awal_root == "." else awal_root + "/"
        segar, ada = [], set()
        for p, rel in berkas:
            rk = awal_root + rel
            ada.add(rk)
            if rk in buang:
                continue
            segar.append((pilih.get(rk, p), rel))
        for rk, g in sorted(pilih.items()):
            if rk not in ada and rk.startswith(awal_root) and "/." not in "/" + rk:
                segar.append((g, rk[len(awal_root):]))
        n_segar = sum(1 for p, _ in segar if not p.startswith(sumber + os.sep))
        berkas = segar
        print(f"  Teks & data diambil dari folder game (hasil Inject terbaru): {n_segar} file; "
              f"media memakai versi yang sudah dikecilkan.")
    for p, rel in berkas:
        f = rel.rsplit("/", 1)[-1]
        fl = f.lower()
        atas = "/" not in rel
        if atas and (fl.endswith(_NWJS_EXT) or fl in _NWJS_BERKAS):
            continue
        if not atas and rel.split("/")[0].lower() in _NWJS_DIR:
            continue
        if rel.lower() in ("resources/app.asar", "resources/app.nw"):
            continue
        if fl in (APK_INFO.lower(), "thumbs.db", "desktop.ini") or fl.endswith((".bak", ".tmp")):
            continue
        if rel.lower() in buang_audio:            # kembaran format yang tidak dipakai engine di HP
            hemat_audio += os.path.getsize(p)
            continue
        if fl.endswith((".m4a", ".m4a_", ".rpgmvm")):
            ada_m4a = True
        nama = "assets/www/" + rel
        wkt = _dos_waktu(zipfile.ZipInfo(date_time=time.localtime(os.path.getmtime(p))[:6]))
        if rel.lower() == "index.html":
            html = _sisip_skrip(sisip_ocg_web(_baca_byte(p), pr.engine, render, layar, pad_cfg, fix_tile, menu_cfg, lancar_cfg),
                                "oct_android.js")
            if font_cfg:
                html = _sisip_skrip(html, "oct_font.js")
            isi.append(_entri_baru(nama, html, 8, wkt))
        elif rel.lower() in ("js/ocg_gamepad.js", "js/ocg_menu.js", "js/ocg_lancar.js", "oct_font.js"):
            continue
        elif rel.lower() == "js/plugins.js" and rpgm and kontrol != "gamepad":
            data_pl, mati = matikan_plugin_mouse(_baca_byte(p))
            if mati:
                print("  Plugin pemblokir sentuh dimatikan (mode layar sentuh): " + ", ".join(mati))
            isi.append(_entri_baru(nama, data_pl, 8, wkt))
        else:
            m = 0 if os.path.splitext(fl)[1] in _WEB_SIMPAN else 8
            isi.append(lambda n=nama, p=p, m=m, w=wkt: _entri_dari_berkas(n, p, m, w))
        nama_www.append(rel)
        n_file += 1
        total += os.path.getsize(p)
    isi.append(_entri_baru("assets/www/oct_android.js", _js_android(pr.engine, ada_m4a).encode(), 8, (33, 0)))
    # game PC dibuat di Windows (nama file tidak membedakan huruf besar/kecil): pembungkus mencari lewat daftar ini
    # bila "Title.png" diminta tetapi file bernama "title.png" (dulu: 404, latar hitam)
    peta_nama, ganda = {}, set()
    for rel in nama_www:
        k = unicodedata.normalize("NFC", rel).lower()
        if k in peta_nama and peta_nama[k] != rel:
            ganda.add(k)
        peta_nama[k] = rel
    peta_nama = {k: v for k, v in peta_nama.items() if k not in ganda and k != v}
    isi.append(_entri_baru("assets/oct_nama.json", json.dumps(peta_nama, ensure_ascii=False).encode("utf-8"), 8, (33, 0)))
    if pr.engine in ("MV", "MZ"):
        isi.append(_entri_baru("assets/www/oct_daftar.json", json.dumps(daftar_file_web(nama_www), ensure_ascii=False,
                                                                        separators=(",", ":")).encode("utf-8"), 8, (33, 0)))
    if pad_cfg is not None:
        isi.append(_entri_baru("assets/www/js/ocg_gamepad.js", JS_OCG_GAMEPAD.encode("utf-8"), 8, (33, 0)))
    if menu_cfg is not None:
        isi.append(_entri_baru("assets/www/js/ocg_menu.js", JS_OCG_MENU.encode("utf-8"), 8, (33, 0)))
    if lancar_cfg is not None:
        isi.append(_entri_baru("assets/www/js/ocg_lancar.js", JS_OCG_LANCAR.encode("utf-8"), 8, (33, 0)))
    if font_cfg:
        isi.append(_entri_baru("assets/www/oct_font.js", js_teks_jelas(pr.engine, font_cfg).encode("utf-8"), 8, (33, 0)))
    atur = {"engine": pr.engine, "orientasi": o, "nama": nama_app, "paket": paket, "versi_penerjemah": VERSI,
            "layar": layar, "render": render, "gamepad": (pad_cfg or {}).get("controlMode", "mati"),
            "cheat": bool((menu_cfg or {}).get("cheat")), "menu_ringan": menu_cfg is not None, "lancar": (lancar_cfg or {}).get("mode", "mati"),
            "teks": ringkas_teks_jelas(font_cfg)}
    isi.append(_entri_baru("assets/oct_pembungkus.json", json.dumps(atur, ensure_ascii=False).encode("utf-8"), 8, (33, 0)))
    print(f"  {n_file} file game ({fmt_ukuran(total)}) · paket {paket} · layar {o} ({layar})"
          + (f" · render {render}" if fix_tile else " · tanpa perbaikan garis tileset")
          + (f" · kontrol {pad_cfg['controlMode']}" if pad_cfg else ""))
    if menu_cfg is not None:
        print("  " + ringkas_menu_ringan(menu_cfg))
    if lancar_cfg is not None:
        print(f"  Mode lancar: {lancar_cfg['mode']} (beban gambar menyesuaikan HP; ubah di Pengaturan atau menu game)")
    if font_cfg:
        print("  Teks: " + ringkas_teks_jelas(font_cfg))
    if buang_audio:
        print(f"  Audio kembar tidak ikut: {len(buang_audio)} file ({fmt_ukuran(hemat_audio)}), "
              f"game di HP memakai {format_audio_hp(root, pr.engine)}")

    os.makedirs(DIR_APK_HASIL, exist_ok=True)
    akhir = file_apk_web(pr)
    tmp = os.path.join(dir_cepat(os.path.join(DIR_APK_HASIL, "_sementara"), total + 64 * 1048576),
                       os.path.basename(akhir) + ".tmp")
    os.makedirs(os.path.dirname(tmp), exist_ok=True)
    try:
        zip_tulis_rapi(tmp, isi)
        tanda_ok = _tandatangani(tmp)
    except RuntimeError as e:
        print(f"  [!] {e}")
        return False
    except BaseException:
        if os.path.exists(tmp):
            os.remove(tmp)                       # dihentikan: jangan tinggalkan APK setengah jadi
        raise
    finally:
        z.close()
    if not tanda_ok:
        shutil.move(tmp, akhir[:-4] + "_belum_ditandatangani.apk")
        return False
    shutil.move(tmp, akhir)
    if SET.get("verifikasi_pasca_kompilasi", True):
        ok, masalah, ringkas = verifikasi_apk(akhir)
        print(("  [VERIFIKASI OK] " if ok else "  [!] VERIFIKASI GAGAL: ") + ringkas)
        for m_ in masalah[:8]:
            print("      - " + m_)
    print(f"Hasil: {akhir} ({fmt_ukuran(os.path.getsize(akhir))})")
    if pad_cfg:
        print("Gamepad: tombol 🎮 di atas layar menyembunyikan/memunculkan pad; ✎ Posisi untuk menggeser tombol.")
    if menu_cfg is not None:
        print("Menu game: ketuk tombol kecil berlogo NgertiGame (tahan lama untuk memindahkannya).")
    print(f"Nama aplikasi: {nama_app}. Data simpanan game tersimpan di dalam aplikasi ini (tidak ikut save versi PC).")
    print("Tombol kembali: RPG Maker = batal/menu (Esc); TyranoScript = tanya keluar.")
    print("Bila ada plugin khusus PC (Steam, akses file), sebagian fitur game bisa tidak jalan.")
    return True


