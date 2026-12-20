# Bagian dari penerjemah.py (porting). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
# ==========================================================
# PORTING: periksa kelayakan dulu (bisa / bersyarat / tidak), baru bangun APK lewat jalur yang cocok.
# Alur & daftar jebakan diadaptasi dari portify (MIT, github.com/Botchan-21/portify); engine Android diambil dari
# sumber resmi: EasyRPG Player, LÖVE (love2d/love), templat ekspor Godot (godotengine/godot-builds).
# ==========================================================
ELF_PT_LOAD = 1


def elf_rata_16k(data):
    """True bila semua segmen LOAD pustaka ELF 64-bit rata >= 16 KB (siap HP berhalaman 16 KB, Android 15+),
    False bila belum, None bila bukan ELF yang bisa dibaca."""
    if len(data) < 64 or data[:4] != b"\x7fELF":
        return None
    kelas, endian = data[4], data[5]
    if endian != 1:
        return None
    if kelas == 2:
        phoff = struct.unpack_from("<Q", data, 32)[0]
        phentsize, phnum = struct.unpack_from("<HH", data, 54)
        tata = "<IIQQQQQQ"
    elif kelas == 1:
        phoff = struct.unpack_from("<I", data, 28)[0]
        phentsize, phnum = struct.unpack_from("<HH", data, 42)
        tata = "<IIIIIIII"
    else:
        return None
    ada = False
    for k in range(phnum):
        a = phoff + k * phentsize
        if a + struct.calcsize(tata) > len(data):
            return None
        f = struct.unpack_from(tata, data, a)
        if f[0] != ELF_PT_LOAD:
            continue
        ada = True
        p_align = f[7] if kelas == 2 else f[7]
        if p_align < 16384:
            return False
    return True if ada else None


def cek_16k_apk(z):
    """-> (jumlah pustaka arm64 yang dicek, [nama yang belum rata 16 KB])."""
    dicek, belum = 0, []
    for i in z.infolist():
        if i.filename.startswith("lib/arm64-v8a/") and i.filename.endswith(".so"):
            try:
                with z.open(i) as fh:
                    kepala = fh.read(65536)
            except Exception:
                continue
            r = elf_rata_16k(kepala)
            if r is None:
                continue
            dicek += 1
            if not r:
                belum.append(os.path.basename(i.filename))
    return dicek, belum


# ---------- pemeriksa per engine ----------
_PUTUSAN_URUT = {"bisa": 0, "bersyarat": 1, "tidak": 2}


def _laporan_porting(folder, engine, nama_engine):
    return {"folder": folder, "nama": os.path.basename(os.path.normpath(folder)), "engine": engine,
            "nama_engine": nama_engine, "versi": "", "putusan": "tidak", "jalur": "", "plugin": "",
            "pemutar": [], "alasan": [], "peringatan": [], "info": [], "kontrol": "", "ukuran": 0}


def _pindai_ringan(root, maks_dalam=5):
    """Satu kali jalan folder: ukuran, DLL/EXE, Steam, video."""
    hasil = {"ukuran": 0, "dll": [], "exe": [], "steam": False, "video_win": [], "jumlah": 0}
    for akar, ds, fs in os.walk(root):
        if akar[len(root):].count(os.sep) >= maks_dalam:
            ds[:] = []
        ds[:] = [d for d in ds if not d.startswith((".", "_asli", "_kerja"))]
        for f in fs:
            p = os.path.join(akar, f)
            try:
                hasil["ukuran"] += os.path.getsize(p)
            except OSError:
                pass
            hasil["jumlah"] += 1
            fl = f.lower()
            if fl.endswith(".dll"):
                hasil["dll"].append(f)
                if fl.startswith(("steam_api", "steamworks", "csteamworks", "greenworks")):
                    hasil["steam"] = True
            elif fl.endswith(".exe"):
                hasil["exe"].append(f)
            elif fl.endswith((".wmv", ".avi", ".mpg", ".mpeg", ".bik", ".usm")):
                hasil["video_win"].append(f)
            elif fl.startswith("libsteam_api") or fl in ("greenworks.js", "steam_appid.txt"):
                hasil["steam"] = True
    return hasil


def _plugins_mv(root):
    """[(nama, aktif)] dari js/plugins.js MV/MZ."""
    js = ci(root, "js")
    pj = ci(js, "plugins.js") if js else None
    if not pj:
        return []
    t = _baca(pj, encoding="utf-8-sig", errors="replace")
    m = re.search(r"\$plugins\s*=\s*(\[.*\])\s*;?", t, re.S)
    if not m:
        return []
    try:
        return [(str(p.get("name", "")), bool(p.get("status"))) for p in json.loads(m.group(1)) if isinstance(p, dict)]
    except ValueError:
        return []


RE_PLUGIN_MOUSE_MATI = re.compile(r"disable.?mouse|no.?mouse|mouse.?disable|disable.?touch|no.?touch", re.I)


def _periksa_web(lap, root, engine):
    lap["jalur"], lap["putusan"] = "web", "bisa"
    lap["kontrol"] = "Gamepad virtual / layar sentuh / gamepad fisik"
    if engine in ("MV", "MZ"):
        pl = _plugins_mv(root)
        mati = [n for n, a in pl if a and RE_PLUGIN_MOUSE_MATI.search(n)]
        if mati:
            lap["peringatan"].append("Plugin pemblokir mouse/sentuh aktif (" + ", ".join(mati[:3]) + "): otomatis dimatikan "
                                     "bila APK memakai mode layar sentuh.")
        steam = [n for n, a in pl if a and re.search(r"steam|greenworks|achiev", n, re.I)]
        if steam:
            lap["peringatan"].append("Plugin Steam (" + ", ".join(steam[:3]) + ") tidak jalan di HP; biasanya game tetap bisa dimainkan.")
        fol = ci(ci(root, "js") or "", "plugins") if ci(root, "js") else None
        pakai_node = []
        if fol:
            for f in sorted(os.listdir(fol))[:400]:
                if f.lower().endswith(".js"):
                    try:
                        t = _baca(os.path.join(fol, f), encoding="utf-8", errors="replace")
                    except OSError:
                        continue
                    if re.search(r"require\(\s*['\"](fs|path|child_process|nw\.gui)['\"]\s*\)|\bnw\.(Window|App)\b", t):
                        pakai_node.append(f)
        if pakai_node:
            lap["peringatan"].append(f"{len(pakai_node)} plugin memakai fitur khusus PC (akses file/jendela NW.js), mis. "
                                     + ", ".join(pakai_node[:3]) + ". Fitur itu dilewati di HP; biasanya aman, tapi uji dulu.")
        lap["info"].append("Plugin yang membaca 'process' sebelum mengecek PC sudah diamankan otomatis.")
        mv = ci(root, "movies")
        if mv and any(f.lower().endswith((".webm", ".mp4")) for f in os.listdir(mv)):
            lap["info"].append("Video game diputar dengan streaming per bagian (bisa dilompati/diulang).")
    else:
        lap["kontrol"] = "Sentuh (ketuk = klik)"


def _periksa_rm2k(lap, root):
    lap["jalur"], lap["plugin"], lap["putusan"] = "easyrpg", "easyrpg", "bisa"
    lap["kontrol"] = "Tombol virtual bawaan EasyRPG + gamepad fisik"
    ini = ci(root, "RPG_RT.ini")
    t = _baca(ini, encoding="latin-1", errors="replace") if ini else ""
    if not re.search(r"^\s*FullPackageFlag\s*=\s*1", t, re.M | re.I):
        ada_rtp = any(os.path.isdir(d) for d in (os.path.join(DIR_PLUGIN, "rtp_2000"), os.path.join(DIR_PLUGIN, "rtp_2003"),
                                                 os.path.join(ROOT, "RTP2000"), os.path.join(ROOT, "RTP2003")))
        (lap["info"] if ada_rtp else lap["peringatan"]).append(
            "Game mungkin butuh RTP (aset bawaan RPG Maker)" + (": RTP ditemukan, ikut dimasukkan." if ada_rtp else
            ": bila gambar/suara hilang, taruh folder RTP di _kerja/_plugin/rtp_2000 atau rtp_2003."))
    if ci(root, "DynPlugins") or ci(root, "dynloader.dll"):
        lap["peringatan"].append("Patch DynRPG terdeteksi: plugin DynRPG tidak jalan di EasyRPG (fitur tambahan game bisa hilang).")
    if ci(root, "ultimate_rt_eb.dll") or re.search(r"maniac", " ".join(os.listdir(root)), re.I):
        lap["info"].append("Maniacs Patch didukung sebagian oleh EasyRPG.")


def _rgss_pakai_win32(root):
    data = ci(root, "Data")
    for nama in ("Scripts.rvdata2", "Scripts.rvdata", "Scripts.rxdata"):
        p = ci(data, nama) if data else None
        if not p:
            continue
        raw = _baca_byte(p)
        for m in re.finditer(rb"x\x9c", raw):                # skrip RGSS = potongan zlib di dalam Marshal
            try:
                d = zlib.decompressobj().decompress(raw[m.start():m.start() + 400000])
            except zlib.error:
                continue
            if b"Win32API" in d or b"DL.dlopen" in d or b"Fiddle" in d:
                return True
    return False


def _periksa_rgss(lap, root, varian):
    lap["versi"] = {"XP": "XP", "VX": "VX", "VXAce": "VX Ace"}.get(varian, varian or "")
    lap["jalur"], lap["putusan"] = "pemutar", "bersyarat"
    lap["pemutar"] = ["mkxpz", "joiplay"]
    lap["kontrol"] = "Tombol sentuh bawaan pemutar + gamepad fisik"
    lap["info"].append("Dimainkan lewat aplikasi pemutar (mkxp-z atau JoiPlay); APK mandiri belum tersedia karena "
                       "mkxp-z Android belum bisa membawa game di dalam APK.")
    try:
        if _rgss_pakai_win32(root):
            lap["peringatan"].append("Skrip game memanggil Win32API/DLL Windows: fitur itu (mis. Steam, ukuran jendela) "
                                     "tidak jalan; sebagian game perlu skrip tambahan agar tidak berhenti.")
    except OSError:
        pass


def renpy_versi(root):
    """'8.1.3' / '7.4.11' / '' dari renpy/__init__.py, vc_version.py, atau nama folder lib."""
    r = ci(root, "renpy")
    for nama in ("vc_version.py", "__init__.py"):
        p = ci(r, nama) if r else None
        if p:
            t = _baca(p, encoding="utf-8", errors="replace")
            m = re.search(r"version_tuple\s*=\s*\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)", t) or \
                re.search(r"^version\s*=\s*['\"](\d+)\.(\d+)\.(\d+)", t, re.M)
            if m:
                return ".".join(m.groups())
    lib = ci(root, "lib")
    if lib:
        isi = " ".join(os.listdir(lib)).lower()
        if "py3-" in isi or "python3" in isi:
            return "8"
        if "py2-" in isi or "python2" in isi:
            return "7"
    return ""


def _periksa_renpy(lap, root):
    lap["versi"] = renpy_versi(root)
    lap["jalur"], lap["plugin"] = "renpy", "renpy"
    lap["putusan"] = "bisa" if len(_vt_renpy(lap["versi"])) == 3 else "bersyarat"
    lap["pemutar"] = ["joiplay"]
    lap["kontrol"] = "Ketuk layar (klik) + gamepad fisik; Ren'Py sudah mendukung layar sentuh"
    lap["info"].append("APK mandiri memakai templat Ren'Py " + (lap["versi"] or "?") + " (dibuat otomatis oleh GitHub Actions, "
                       "alur Templat Ren'Py, lalu diunduh). Alternatif tanpa APK: JoiPlay.")
    if not lap["versi"]:
        lap["peringatan"].append("Versi Ren'Py tidak terbaca: pilih templat Ren'Py sendiri (versi sama dengan game).")
    elif len(_vt_renpy(lap["versi"])) < 3:
        lap["peringatan"].append(f"Hanya generasi Ren'Py {lap['versi']}.x yang terbaca: dipakai templat terbaru generasi itu.")
    game = ci(root, "game")
    if not game:
        lap["alasan"].append("Folder game/ Ren'Py tidak ditemukan.")
    if game:
        tanpa = renpy_skrip_tanpa_rpyc(game)
        if tanpa:
            lap["peringatan"].append(f"{len(tanpa)} skrip .rpy tanpa .rpyc (mis. {tanpa[0]}): Ren'Py di Android hanya memuat "
                                     ".rpyc, jalankan game sekali di PC agar .rpyc dibuat.")
        native = []
        for akar, ds, fs in os.walk(game):
            native += [f for f in fs if f.lower().endswith((".pyd", ".so", ".dll"))]
        if native:
            lap["peringatan"].append("Modul native Python di game/ (" + ", ".join(native[:3]) + ") hanya untuk PC: bagian game itu bisa error.")
        if not any(f.lower().endswith(".rpy") for _a, _d, fs in os.walk(game) for f in fs):
            lap["info"].append("Game hanya membawa .rpyc/.rpa: pemutar harus memakai Ren'Py " + (lap["versi"][:1] or "?") + ".x.")


def _periksa_kirikiri(lap):
    lap["jalur"], lap["putusan"], lap["pemutar"] = "pemutar", "bersyarat", ["kirikiroid2"]
    lap["kontrol"] = "Ketuk layar (klik)"
    lap["info"].append("Dimainkan lewat Kirikiroid2. Game dengan XP3 terenkripsi/plugin DLL khusus bisa tidak jalan.")


def gm_yyc(path):
    """True: GameMaker YYC (kode mesin, chunk CODE kosong); False: VM (bytecode); None: tidak terbaca."""
    try:
        with open(path, "rb") as f:
            kepala = f.read(8)
            if kepala[:4] != b"FORM":
                return None
            akhir = 8 + struct.unpack_from("<I", kepala, 4)[0]
            p = 8
            while p + 8 <= akhir:
                f.seek(p)
                h = f.read(8)
                if len(h) < 8:
                    break
                n = struct.unpack_from("<I", h, 4)[0]
                if h[:4] == b"CODE":
                    return n == 0
                p += 8 + n
    except OSError:
        return None
    return True


def _periksa_gamemaker(lap, root):
    p = next((os.path.join(root, f) for f in os.listdir(root) if f.lower() in ("data.win", "game.unx", "game.droid")), None)
    yyc = gm_yyc(p) if p else None
    lap["jalur"], lap["putusan"] = "", "tidak"
    if yyc:
        lap["alasan"].append("GameMaker YYC: logika game sudah jadi kode mesin Windows, tidak bisa dipindah ke Android.")
    else:
        lap["alasan"].append("GameMaker VM: butuh pemutar GameMaker Android (gmloader) yang belum tersedia untuk APK biasa.")


# ----- Godot -----
def gd_info_porting(root):
    """-> dict(versi (mj,mn,pt), pck, terenkripsi, mono, ekstensi[], steam)."""
    info = {"versi": None, "pck": None, "terenkripsi": False, "mono": False, "ekstensi": [], "steam": False, "lepas": gd_folder_lepas(root)}
    for p in gd_cari_pck(root):
        try:
            pk = Pck(p)
        except (ValueError, OSError, struct.error):
            continue
        info["versi"], info["pck"], info["terenkripsi"] = pk.godot, p, pk.terenkripsi
        for n in pk.files:
            nl = n.lower()
            if nl.endswith((".gdextension", ".gdnlib", ".gdns")):
                info["ekstensi"].append(Pck.rel(n))
                if "steam" in nl:
                    info["steam"] = True
            if nl.endswith((".cs", ".csproj")) or "/.mono/" in nl:
                info["mono"] = True
        break
    try:
        for f in os.listdir(root):
            p = os.path.join(root, f)
            if f.lower().startswith("data_") and os.path.isdir(p) and any(x.lower().endswith(".dll") for x in os.listdir(p)):
                info["mono"] = True
            if f.lower() in ("godotsharp",) and os.path.isdir(p):
                info["mono"] = True
            if f.lower().startswith(("libgodotsteam", "godotsteam")):
                info["steam"] = True
    except OSError:
        pass
    return info


def _versi_godot_teks(v):
    if not v:
        return ""
    mj, mn, pt = v
    return f"{mj}.{mn}" + (f".{pt}" if pt else "")


def _periksa_godot(lap, root):
    gi = gd_info_porting(root)
    lap["versi"] = _versi_godot_teks(gi["versi"])
    lap["jalur"], lap["plugin"] = "godot", "godot"
    lap["kontrol"] = "Tombol layar NgertiGame (tombol arah + aksi) + gamepad fisik"
    if not gi["versi"]:
        lap["alasan"].append("Data game Godot (.pck) tidak ditemukan atau tidak terbaca" +
                             (" (game berupa folder lepas: belum didukung)." if gi["lepas"] else "."))
        return
    mj = gi["versi"][0]
    if mj < 3:
        lap["alasan"].append(f"Godot {lap['versi']} terlalu lama: templat Android resminya tidak lagi tersedia.")
    if gi["terenkripsi"]:
        lap["alasan"].append("PCK dienkripsi pembuat game: templat Android harus dirakit dengan kunci yang sama (tidak bisa otomatis).")
    if gi["mono"]:
        lap["alasan"].append("Game memakai C# (.NET/Mono): versi Android Godot C# belum bisa dipakai untuk game jadi.")
    lain = [e for e in gi["ekstensi"] if "steam" not in e.lower()]
    if lain:
        lap["alasan"].append("Game memakai ekstensi native khusus Windows (" + ", ".join(lain[:3]) + "): tidak ada versi Android-nya.")
    if gi["steam"]:
        lap["peringatan"].append("GodotSteam terdeteksi: fitur Steam mati. Bila skrip game wajib memanggil Steam, game bisa error di awal.")
    if not lap["alasan"]:
        lap["putusan"] = "bersyarat" if gi["steam"] else "bisa"
        sudah = templat_godot_terpasang(gi["versi"]) is not None
        lap["info"].append(f"Butuh templat Android Godot {lap['versi']} resmi" +
                           (" (sudah terpasang)." if sudah else " (±90 MB sekali unduh, diambil sebagian dari paket resmi godotengine)."))
        lap["info"].append("Game 3D dengan tekstur kompresi PC (S3TC/BPTC) bisa lebih lambat/berat di HP; game 2D umumnya aman.")


# ----- Unity -----
RE_VERSI_UNITY = re.compile(rb"((?:20[12]\d|[2-6])\.\d{1,2}\.\d{1,3}[abfpx]\d{1,3}(?:c\d+)?)")


def unity_versi(root):
    """Versi Unity ('2019.4.31f1') dari header globalgamemanagers / data.unity3d / mainData."""
    ur = unity_root(root) or root
    kand = []
    for d in (ur, os.path.join(ur, "bin", "Data")):
        try:
            for f in os.listdir(d):
                p = os.path.join(d, f)
                if f.endswith("_Data") and os.path.isdir(p):
                    kand += [os.path.join(p, n) for n in NAMA_DATA_UNITY]
                kand += [os.path.join(d, n) for n in NAMA_DATA_UNITY if n == f]
        except OSError:
            pass
    for p in kand:
        if os.path.isfile(p):
            try:
                with open(p, "rb") as f:
                    m = RE_VERSI_UNITY.search(f.read(512))
                if m:
                    return m.group(1).decode()
            except OSError:
                pass
    return ""


def _unity_folder_data(root):
    ur = unity_root(root) or root
    try:
        for f in os.listdir(ur):
            p = os.path.join(ur, f)
            if f.endswith("_Data") and os.path.isdir(p):
                return p
    except OSError:
        pass
    return ur


def _versi_tuple(s):
    return tuple(int(x) for x in re.findall(r"\d+", s.split("f")[0].split("p")[0])[:3]) if s else ()


def _periksa_unity(lap, root):
    lap["versi"] = unity_versi(root)
    lap["jalur"], lap["plugin"] = "unity", "unity"
    lap["kontrol"] = "Sentuh = klik mouse + gamepad fisik (game khusus keyboard tidak bisa diberi tombol layar)"
    data = _unity_folder_data(root)
    backend = unity_backend(os.path.dirname(data) if data.endswith("_Data") else data)
    if backend == "IL2CPP" or os.path.isfile(os.path.join(os.path.dirname(data), "GameAssembly.dll")):
        lap["alasan"].append("Unity IL2CPP: kode game sudah jadi kode mesin Windows (GameAssembly.dll), tidak bisa dipindah.")
        return
    if backend != "Mono":
        lap["alasan"].append("Kode game Unity (Managed/Assembly-CSharp.dll) tidak ditemukan.")
        return
    v = _versi_tuple(lap["versi"])
    if not v:
        lap["peringatan"].append("Versi Unity tidak terbaca: templat harus dicocokkan manual.")
    elif v < (5, 0, 0):
        lap["alasan"].append(f"Unity {lap['versi']} terlalu lama untuk HP Android sekarang.")
        return
    elif v < (2017, 4, 0):
        lap["peringatan"].append("Unity sebelum 2017.4 hanya bisa jadi APK 32-bit (sebagian HP baru tidak bisa memasangnya).")
    elif v < (2022, 3, 56):
        lap["info"].append("Unity sebelum 2022.3.56 belum siap HP berhalaman 16 KB (Android 15+ tertentu).")
    plug = os.path.join(data, "Plugins")
    native = []
    if os.path.isdir(plug):
        for akar, ds, fs in os.walk(plug):
            native += [f for f in fs if f.lower().endswith(".dll") and not f.lower().startswith("steam_api")]
    if native:
        lap["peringatan"].append("Plugin native Windows (" + ", ".join(native[:3]) + ") tidak punya versi Android: fitur itu mati/error.")
    lap["peringatan"].append("Shader PC (DirectX) belum tentu tampil di HP: shader bawaan diganti versi Android dari templat, "
                             "tetapi shader buatan game bisa tampil hitam/pink. Game 2D/visual novel peluangnya paling besar.")
    lap["putusan"] = "bersyarat"
    lap["info"].append(f"Butuh templat: APK proyek Unity kosong versi {lap['versi'] or 'yang sama'} (Mono). Diunduh otomatis "
                       "bila sudah dibuat lewat alur GitHub 'Templat Unity'. Unity Mono di HP hanya 32-bit (ARMv7): "
                       "HP tanpa dukungan aplikasi 32-bit tidak bisa memasang hasilnya.")


# ----- LÖVE -----
def love_sumber(folder):
    """-> (jenis, path) game LÖVE di folder: ('folder', root berisi main.lua) | ('love', berkas .love) |
    ('exe', exe fused berisi zip) | None."""
    if not folder or not os.path.isdir(folder):
        return None
    if os.path.isfile(os.path.join(folder, "main.lua")):
        return "folder", folder
    try:
        isi = sorted(os.listdir(folder))
    except OSError:
        return None
    for f in isi:
        if f.lower().endswith(".love") and zipfile.is_zipfile(os.path.join(folder, f)):
            return "love", os.path.join(folder, f)
    if any(f.lower() in ("love.dll", "lua51.dll") for f in isi):
        for f in isi:
            p = os.path.join(folder, f)
            if f.lower().endswith(".exe") and zipfile.is_zipfile(p):
                try:
                    with zipfile.ZipFile(p) as z:
                        if any(n.lower() == "main.lua" or n.lower().endswith("/main.lua") for n in z.namelist()):
                            return "exe", p
                except (zipfile.BadZipFile, OSError):
                    pass
    for f in isi:                                         # satu tingkat lebih dalam
        p = os.path.join(folder, f)
        if os.path.isdir(p) and os.path.isfile(os.path.join(p, "main.lua")):
            return "folder", p
    return None


def _love_baca(src, nama):
    jenis, p = src
    if jenis == "folder":
        f = os.path.join(p, nama)
        return _baca_byte(f) if os.path.isfile(f) else None
    with zipfile.ZipFile(p) as z:
        akar = _love_akar_zip(z)
        try:
            return z.read(akar + nama)
        except KeyError:
            return None


def _love_akar_zip(z):
    """Awalan folder di dalam .love bila main.lua tidak di akar (zip dibuat dari folder)."""
    nama = z.namelist()
    if "main.lua" in nama:
        return ""
    kand = sorted((n for n in nama if n.endswith("/main.lua")), key=len)
    return kand[0][:-len("main.lua")] if kand else ""


def love_versi(src):
    t = (_love_baca(src, "conf.lua") or b"").decode("utf-8", "replace")
    m = re.search(r"\.version\s*=\s*['\"]([\d.]+)['\"]", t)
    return m.group(1) if m else ""


def _periksa_love(lap, folder):
    src = love_sumber(folder)
    lap["jalur"], lap["plugin"] = "love", "love"
    lap["kontrol"] = "Tombol layar NgertiGame (bisa diatur) + sentuh + gamepad fisik"
    if not src:
        lap["alasan"].append("main.lua / berkas .love tidak ditemukan.")
        return
    v = love_versi(src)
    lap["versi"] = v or "11.x?"
    if v and not v.startswith("11."):
        lap["alasan"].append(f"Game dibuat untuk LÖVE {v}; pemutar Android yang tersedia LÖVE 11.5 (API berbeda).")
        return
    lap["putusan"] = "bisa"
    lain = [f for f in os.listdir(os.path.dirname(src[1]) if src[0] != "folder" else src[1])
            if f.lower().endswith(".dll") and f.lower() not in ("love.dll", "lua51.dll", "sdl2.dll", "openal32.dll",
                                                                "mpg123.dll", "msvcp120.dll", "msvcr120.dll", "msvcp140.dll", "vcruntime140.dll")]
    if lain:
        lap["peringatan"].append("Pustaka DLL tambahan (" + ", ".join(lain[:3]) + ") dipakai lewat FFI: bagian game itu tidak jalan di HP.")
        lap["putusan"] = "bersyarat"
    if not v:
        lap["info"].append("Versi LÖVE di conf.lua tidak tertulis; dianggap 11.x.")


def periksa_porting(folder):
    """Pemeriksa kelayakan porting ke Android (gerbang sebelum membuat APK). Tidak mengubah apa pun.
    -> laporan dict: putusan bisa/bersyarat/tidak, jalur (web/easyrpg/love/godot/unity/pemutar), alasan, peringatan."""
    folder = os.path.abspath(folder)
    r = cek_root(folder)
    if not r and os.path.isfile(os.path.join(folder, APK_INFO)):
        r = cari_root_dalam(folder)
    if not r:
        if love_sumber(folder):
            r = ("LOVE", "", folder)
        elif cari_arsip_rgss(folder):
            r = ("RGSS", "ARSIP", folder)
        else:
            try:
                isi = [f.lower() for f in os.listdir(folder)]
            except OSError:
                isi = []
            if any(f in GM_NAMA_DATA for f in isi):
                r = ("GAMEMAKER", "", folder)
    engine, varian, root = r if r else ("?", "", folder)
    nama_e = "LÖVE (Love2D)" if engine == "LOVE" else NAMA_MESIN.get(engine, engine if engine != "?" else "Tidak dikenali")
    lap = _laporan_porting(folder, engine, nama_e)
    if os.path.isfile(os.path.join(folder, APK_INFO)):
        lap["alasan"].append("Game ini berasal dari APK Android: pakai menu Buat APK hasil terjemahan.")
        return lap
    pindai = _pindai_ringan(root)
    lap["ukuran"] = pindai["ukuran"]
    try:
        if engine in MESIN_WEB:
            _periksa_web(lap, root, engine)
        elif engine == "RM2K":
            _periksa_rm2k(lap, root)
        elif engine == "RGSS":
            _periksa_rgss(lap, root, varian)
        elif engine == "RENPY":
            _periksa_renpy(lap, root)
        elif engine == "KIRIKIRI":
            _periksa_kirikiri(lap)
        elif engine == "GODOT":
            _periksa_godot(lap, root)
        elif engine == "UNITY":
            _periksa_unity(lap, root)
        elif engine == "LOVE":
            _periksa_love(lap, folder)
        elif engine == "GAMEMAKER":
            _periksa_gamemaker(lap, root)
        elif engine == "?":
            lap["alasan"].append("Engine game tidak dikenali.")
        else:
            lap["alasan"].append(f"{nama_e} adalah program Windows asli: butuh kode sumber untuk dipindah ke Android.")
    except (OSError, ValueError, struct.error) as e:
        lap["alasan"].append(f"Pemeriksaan gagal: {e}")
        lap["putusan"] = "tidak"
    if lap["alasan"]:
        lap["putusan"] = "tidak"
    if pindai["steam"] and engine not in ("GODOT",) and not any("Steam" in x for x in lap["peringatan"]):
        lap["peringatan"].append("Game memakai Steam: fitur Steam (achievement, cloud save) mati di HP.")
    if pindai["video_win"] and lap["putusan"] != "tidak":
        lap["peringatan"].append("Video format khusus PC (" + ", ".join(pindai["video_win"][:2]) + ") kemungkinan tidak diputar di HP.")
    if pindai["ukuran"] > 3 * 1024 ** 3 and lap["putusan"] != "tidak":
        lap["peringatan"].append(f"Game besar ({fmt_ukuran(pindai['ukuran'])}): APK di atas 4 GB tidak bisa dipasang; kecilkan ukuran dulu.")
    for pid in lap["pemutar"]:
        v = daftar_plugin().get(pid)
        if v:
            lap.setdefault("pemutar_info", []).append({"id": pid, "nama": v.get("nama"), "paket": v.get("paket", ""), "url": v.get("url", "")})
    return lap


def cetak_laporan_porting(lap):
    tanda = {"bisa": "✅ BISA", "bersyarat": "🟡 BERSYARAT", "tidak": "❌ TIDAK BISA"}[lap["putusan"]]
    print(f"\n== PERIKSA PORTING: {lap['nama']} ==")
    print(f"Engine : {lap['nama_engine']}" + (f" {lap['versi']}" if lap["versi"] else "") +
          (f" · {fmt_ukuran(lap['ukuran'])}" if lap["ukuran"] else ""))
    print(f"Hasil  : {tanda}" + (f"  (jalur: {JALUR_PORTING.get(lap['jalur'], lap['jalur'])})" if lap["jalur"] else ""))
    if lap["kontrol"]:
        print(f"Kontrol: {lap['kontrol']}")
    for judul, k in (("Penghalang", "alasan"), ("Perhatian", "peringatan"), ("Catatan", "info")):
        for x in lap[k]:
            print(f"  [{judul}] {x}")


JALUR_PORTING = {"web": "APK web (WebView)", "easyrpg": "APK EasyRPG", "love": "APK LÖVE", "godot": "APK Godot",
                 "unity": "APK Unity (templat sendiri)", "renpy": "APK Ren'Py (templat per versi)", "pemutar": "aplikasi pemutar"}


def gerbang_porting(folder, jalur):
    """Gerbang sebelum membangun APK: False (dengan alasan dicetak) bila hasil pemeriksaan 'tidak'."""
    lap = periksa_porting(folder)
    if lap["putusan"] == "tidak":
        cetak_laporan_porting(lap)
        print("APK tidak dibuat: atasi penghalang di atas dulu.")
        return None
    if lap["jalur"] and jalur and lap["jalur"] != jalur:
        print(f"[!] Jalur yang cocok untuk game ini: {JALUR_PORTING.get(lap['jalur'], lap['jalur'])}.")
        return None
    for x in lap["peringatan"]:
        print(f"  [Perhatian] {x}")
    return lap


# ---------- zip jarak jauh: ambil SATU berkas dari arsip besar di server (HTTP Range) ----------
def _http_range(url, awal, akhir):
    r = _http.get(url, headers={"Range": f"bytes={awal}-{akhir}"}, timeout=60)
    if r.status_code != 206:
        raise RuntimeError(f"Server tidak mendukung unduhan sebagian (HTTP {r.status_code}).")
    return r.content


def zip_jauh_daftar(url):
    """Direktori pusat zip di server tanpa mengunduh seluruh arsip -> {nama: (offset_header, ukuran_kompres, ukuran, metode, crc)}."""
    r = _http.get(url, headers={"Range": "bytes=0-0"}, timeout=60)       # ukuran total (sebagian server menolak bytes=-N)
    if r.status_code != 206:
        raise RuntimeError(f"Server tidak mendukung unduhan sebagian (HTTP {r.status_code}).")
    m = re.search(r"/(\d+)$", r.headers.get("content-range", ""))
    total = int(m.group(1)) if m else None
    if not total:
        raise RuntimeError("Ukuran arsip di server tidak diketahui.")
    ekor = _http_range(url, max(0, total - 65558), total - 1)
    p = ekor.rfind(b"PK\x05\x06")
    if p < 0:
        raise RuntimeError("Akhir arsip zip tidak ditemukan.")
    n, cd_uk, cd_off = struct.unpack_from("<HII", ekor, p + 10)
    if cd_off == 0xFFFFFFFF or n == 0xFFFF:                 # zip64
        q = ekor.rfind(b"PK\x06\x07")
        if q < 0:
            raise RuntimeError("Penanda zip64 tidak ditemukan.")
        z64 = struct.unpack_from("<Q", ekor, q + 8)[0]
        rec = _http_range(url, z64, z64 + 55)
        n, cd_uk, cd_off = struct.unpack_from("<QQQ", rec, 32)
    cd = _http_range(url, cd_off, cd_off + cd_uk - 1)
    out, pos = {}, 0
    for _ in range(n):
        if cd[pos:pos + 4] != b"PK\x01\x02":
            break
        metode, = struct.unpack_from("<H", cd, pos + 10)
        crc, ukomp, uk = struct.unpack_from("<III", cd, pos + 16)
        nl, el, kl = struct.unpack_from("<HHH", cd, pos + 28)
        off, = struct.unpack_from("<I", cd, pos + 42)
        nama = cd[pos + 46:pos + 46 + nl].decode("utf-8", "replace")
        ex = cd[pos + 46 + nl:pos + 46 + nl + el]
        if 0xFFFFFFFF in (ukomp, uk, off):
            e = 0
            while e + 4 <= len(ex):
                hid, hl = struct.unpack_from("<HH", ex, e)
                if hid == 1:
                    vals, k = [], e + 4
                    for asli in (uk, ukomp, off):
                        if asli == 0xFFFFFFFF:
                            vals.append(struct.unpack_from("<Q", ex, k)[0])
                            k += 8
                        else:
                            vals.append(asli)
                    uk, ukomp, off = vals
                e += 4 + hl
        out[nama] = (off, ukomp, uk, metode, crc)
        pos += 46 + nl + el + kl
    return out


def zip_jauh_ambil(url, nama, tujuan, label="berkas", daftar=None):
    """Unduh satu entri zip dari server ke `tujuan` (stream + inflate + cek CRC)."""
    daftar = daftar or zip_jauh_daftar(url)
    if nama not in daftar:
        raise RuntimeError(f"{nama} tidak ada di arsip.")
    off, ukomp, uk, metode, crc_harap = daftar[nama]
    kepala = _http_range(url, off, off + 29)
    nl, el = struct.unpack_from("<HH", kepala, 26)
    awal = off + 30 + nl + el
    r = _http.get(url, headers={"Range": f"bytes={awal}-{awal + ukomp - 1}"}, stream=True, timeout=60)
    if r.status_code != 206:
        raise RuntimeError(f"Unduhan sebagian ditolak (HTTP {r.status_code}).")
    dec = zlib.decompressobj(-15) if metode == 8 else None
    crc, n = 0, 0
    tmp = tujuan + ".unduh"
    prog = Progres(f"Mengunduh {label}", 1, max(1, ukomp // 1024))
    prog.mulai()
    try:
        with open(tmp, "wb") as f:
            for blok in r.iter_content(1 << 16):
                if BERHENTI.is_set():
                    raise KeyboardInterrupt
                n += len(blok)
                data = dec.decompress(blok) if dec else blok
                f.write(data)
                crc = zlib.crc32(data, crc)
                prog.st = n // 1024
                if n % (1 << 20) < len(blok):
                    prog.gambar()
            if dec:
                sisa = dec.flush()
                f.write(sisa)
                crc = zlib.crc32(sisa, crc)
    finally:
        prog.selesai()
    if (crc & 0xFFFFFFFF) != crc_harap or os.path.getsize(tmp) != uk:
        os.remove(tmp)
        raise RuntimeError("Berkas yang diunduh rusak (CRC tidak cocok). Coba lagi.")
    os.replace(tmp, tujuan)
    return tujuan


# ---------- Godot: templat Android resmi per versi ----------
URL_TEMPLAT_GODOT = "https://github.com/godotengine/godot-builds/releases/download/{v}-stable/Godot_v{v}-stable_export_templates.tpz"


def _dir_templat_godot(versi):
    return os.path.join(DIR_PLUGIN, "godot", _versi_godot_teks(versi))


def templat_godot_terpasang(versi):
    d = _dir_templat_godot(versi)
    m = baca_json(os.path.join(d, "plugin.json")) if os.path.exists(os.path.join(d, "plugin.json")) else None
    p = os.path.join(d, "android_release.apk")
    return p if m and os.path.isfile(p) and os.path.getsize(p) == m.get("ukuran") else None


def pasang_templat_godot(versi, sumber=None):
    """Templat android_release.apk Godot versi `versi` (mj,mn,pt): diambil SEBAGIAN dari paket templat resmi
    (±1 GB, yang diunduh hanya ±90 MB bagian Android) atau disalin dari berkas `sumber` (.apk / .tpz)."""
    vt = _versi_godot_teks(versi)
    d = _dir_templat_godot(versi)
    os.makedirs(d, exist_ok=True)
    tujuan = os.path.join(d, "android_release.apk")
    nama = "templates/android_release.apk"
    if sumber:
        if zipfile.is_zipfile(sumber) and sumber.lower().endswith(".tpz"):
            with zipfile.ZipFile(sumber) as z, z.open(nama) as a, open(tujuan + ".unduh", "wb") as b:
                shutil.copyfileobj(a, b, 1 << 20)
            os.replace(tujuan + ".unduh", tujuan)
        else:
            shutil.copyfile(sumber, tujuan)
    else:
        url = URL_TEMPLAT_GODOT.format(v=vt)
        print(f"Mengambil templat Android Godot {vt} dari paket resmi godotengine (hanya bagian Android) ...")
        try:
            daftar = zip_jauh_daftar(url)
        except RuntimeError as e:
            raise RuntimeError(f"Templat Godot {vt} tidak bisa diambil: {e}") from e
        if nama not in daftar:
            raise RuntimeError(f"Paket templat Godot {vt} tidak berisi {nama}.")
        zip_jauh_ambil(url, nama, tujuan, f"templat Godot {vt}", daftar)
    masalah = _cek_apk_plugin(tujuan, {"nama": f"templat Godot {vt}", "paket_asli": "com.godot.game"})
    if masalah:
        os.remove(tujuan)
        raise RuntimeError(f"Templat Godot ditolak: {masalah}.")
    h = hashlib.sha256()
    with open(tujuan, "rb") as f:
        for blok in iter(lambda: f.read(1 << 20), b""):
            h.update(blok)
    simpan_json(os.path.join(d, "plugin.json"), {"id": "godot", "versi": vt, "berkas": "android_release.apk",
                                                 "ukuran": os.path.getsize(tujuan), "sha256": h.hexdigest(),
                                                 "dipasang": time.strftime("%Y-%m-%d %H:%M")})
    _PLUGIN_CACHE["data"] = None
    print(f"Templat Godot {vt} terpasang ({fmt_ukuran(os.path.getsize(tujuan))}).")
    return tujuan


def daftar_templat_godot():
    d = os.path.join(DIR_PLUGIN, "godot")
    out = []
    if os.path.isdir(d):
        for v in sorted(os.listdir(d)):
            p = os.path.join(d, v, "android_release.apk")
            if os.path.isfile(p):
                out.append((v, os.path.getsize(p)))
    return out


def _cl_godot(args):
    """assets/_cl_: argumen baris perintah Godot (jumlah + [panjang + teks], little-endian)."""
    b = struct.pack("<I", len(args))
    for a in args:
        x = a.encode("utf-8")
        b += struct.pack("<I", len(x)) + x
    return b


AXML_ATTR_NAME = 0x01010003
AXML_ATTR_THEME = 0x01010000
AXML_ATTR_LAUNCH_MODE = 0x0101001D
AXML_ATTR_ORIENTASI = 0x0101001E
AXML_ATTR_CONFIG_CHANGES = 0x0101001F
ORIENTASI_ANDROID = {"landscape": 0, "portrait": 1, "sensor": 4, "sensorLandscape": 6, "sensorPortrait": 7}


def _axml_elemen(data):
    """Iterasi elemen manifest biner -> [(pos_chunk, header, nama_elemen, {attr_id: (posisi_rekaman, tipe, nilai)}, nama_kelas)]."""
    daftar = _axml_pool(data)[4]
    pos = 8 + struct.unpack_from("<I", data, 12)[0]
    resmap, out = [], []
    while pos + 8 <= len(data):
        t, h, sz = struct.unpack_from("<HHI", data, pos)
        if sz < 8:
            break
        if t == 0x0180:
            resmap = list(struct.unpack_from(f"<{(sz - h) // 4}I", data, pos + h))
        elif t == 0x0102:
            _ns, nm, a_awal, a_uk, n_attr = struct.unpack_from("<IIHHH", data, pos + h)
            attrs, kelas = {}, ""
            for k in range(n_attr):
                a = pos + h + a_awal + k * a_uk
                an = struct.unpack_from("<I", data, a + 4)[0]
                tipe, nilai = data[a + 15], struct.unpack_from("<I", data, a + 16)[0]
                rid = resmap[an] if an < len(resmap) else None
                if rid:
                    attrs[rid] = (a, tipe, nilai)
                if rid == AXML_ATTR_NAME and tipe == 0x03 and nilai < len(daftar):
                    kelas = daftar[nilai]
            out.append((pos, h, daftar[nm] if nm < len(daftar) else "", attrs, kelas))
        pos += sz
    return out


def axml_salin_attr(data, dari_kelas, ke_kelas, attr_ids):
    """Salin rekaman atribut (theme, configChanges, dll.) dari elemen bernama `dari_kelas` ke elemen `ke_kelas`
    (diganti bila sudah ada, disisipkan bila belum; urutan atribut tetap urut resource id)."""
    el = {k: (p, h, a) for p, h, _n, a, k in _axml_elemen(data) if k}
    if dari_kelas not in el or ke_kelas not in el:
        raise ValueError("Elemen manifest tidak ditemukan.")
    _pd, _hd, a_dari = el[dari_kelas]
    salin = {rid: bytes(data[a_dari[rid][0]:a_dari[rid][0] + 20]) for rid in attr_ids if rid in a_dari}
    pos, h, a_ke = el[ke_kelas]
    t, _h, sz = struct.unpack_from("<HHI", data, pos)
    _ns, nm, a_awal, a_uk, n_attr, id_i, cls_i, sty_i = struct.unpack_from("<IIHHHHHH", data, pos + h)
    if a_uk != 20:
        raise ValueError("Format atribut manifest tidak dikenal.")
    resmap = []
    q = 8 + struct.unpack_from("<I", data, 12)[0]
    while q + 8 <= len(data):
        t2, h2, sz2 = struct.unpack_from("<HHI", data, q)
        if t2 == 0x0180:
            resmap = list(struct.unpack_from(f"<{(sz2 - h2) // 4}I", data, q + h2))
            break
        q += sz2
    rek = []
    for k in range(n_attr):
        a = pos + h + a_awal + k * 20
        rek.append(bytes(data[a:a + 20]))

    def rid_dari(r):
        an = struct.unpack_from("<I", r, 4)[0]
        return resmap[an] if an < len(resmap) else 0xFFFFFFFF
    istimewa = {i: rid_dari(rek[i - 1]) for i in (id_i, cls_i, sty_i) if i}
    baru = [r for r in rek if rid_dari(r) not in salin] + list(salin.values())
    baru.sort(key=rid_dari)
    blok = b"".join(baru)
    lama_awal = pos + h + a_awal
    lama_akhir = lama_awal + n_attr * 20

    def indeks(rid):
        for i, r in enumerate(baru, 1):
            if rid_dari(r) == rid:
                return i
        return 0
    ext = struct.pack("<IIHHHHHH", _ns, nm, a_awal, 20, len(baru), indeks(istimewa.get(id_i, -1)) if id_i else 0,
                      indeks(istimewa.get(cls_i, -1)) if cls_i else 0, indeks(istimewa.get(sty_i, -1)) if sty_i else 0)
    hasil = bytearray(data[:pos + h]) + ext + data[pos + h + 20:lama_awal] + blok + data[lama_akhir:]
    selisih = len(blok) - (lama_akhir - lama_awal)
    struct.pack_into("<I", hasil, pos + 4, sz + selisih)
    struct.pack_into("<I", hasil, 4, len(hasil))
    return bytes(hasil)


def axml_atur_nilai(data, kelas, attr_id, nilai, tipe=0x10):
    """Ubah nilai atribut yang SUDAH ada pada elemen bernama `kelas` (mis. screenOrientation activity Godot)."""
    hasil = bytearray(data)
    for _p, _h, _n, attrs, k in _axml_elemen(data):
        if k == kelas and attr_id in attrs:
            a = attrs[attr_id][0]
            struct.pack_into("<I", hasil, a + 8, 0xFFFFFFFF)
            struct.pack_into("<HBBI", hasil, a + 12, 8, 0, tipe, nilai)
            return bytes(hasil)
    raise ValueError("Atribut tidak ditemukan di manifest.")


def _nama_app_porting(opsi, judul):
    return ((opsi.get("nama") or tanya("Nama aplikasi di HP", judul[:50])).strip()[:50] or judul[:50])


def _rakit_apk_templat(tpl, man, nama_app, ikon_src, tambah, akhir, buang=lambda n: False, info_cetak="", ganti_lain=None):
    """Bangun APK dari templat: manifest baru, ikon game, buang entri tertentu, tambah entri game; tanda tangan;
    verifikasi (termasuk kesiapan 16 KB). tambah = daftar entri siap zip_tulis_rapi."""
    sementara = dir_cepat(os.path.join(DIR_APK_HASIL, "_sementara"), 64 * 1048576)
    os.makedirs(sementara, exist_ok=True)
    tmp = os.path.join(sementara, os.path.basename(akhir) + ".tmp")
    z = zipfile.ZipFile(tpl)
    try:
        ganti = dict(ganti_lain or {}, **{"AndroidManifest.xml": man})
        ikon = buat_ikon_apk(ikon_src, nama_app)
        if ikon:
            try:
                ganti.update(ganti_ikon_apk(z, man, ikon))
            except (ValueError, struct.error, IndexError):
                pass
        ada_arm = any(n.startswith(("lib/arm64-v8a/", "lib/armeabi-v7a/")) for n in z.namelist())
        dibuang = {n for n in z.namelist() if buang(n) or (ada_arm and re.match(r"lib/x86(_64)?/", n))}
        isi = _bangun_wadah(_ZipSaring(z, dibuang), ganti, {})
        isi += tambah
        if info_cetak:
            print(info_cetak)
        os.makedirs(DIR_APK_HASIL, exist_ok=True)
        try:
            zip_tulis_rapi(tmp, isi)
        except BaseException:
            if os.path.exists(tmp):
                os.remove(tmp)
            raise
    finally:
        z.close()
    if not _tandatangani(tmp):
        shutil.move(tmp, akhir[:-4] + "_belum_ditandatangani.apk")
        return False
    shutil.move(tmp, akhir)
    if SET.get("verifikasi_pasca_kompilasi", True):
        ok, masalah, ringkas = verifikasi_apk(akhir)
        print(("  [VERIFIKASI OK] " if ok else "  [!] VERIFIKASI GAGAL: ") + ringkas)
        for m_ in masalah[:8]:
            print("      - " + m_)
    print(f"Hasil: {akhir} ({fmt_ukuran(os.path.getsize(akhir))})")
    return True


def file_apk_porting(folder):
    return os.path.join(DIR_APK_HASIL, f"{aman_nama(os.path.basename(os.path.normpath(folder)))}_android.apk")


def _ikon_dari_folder(*folders):
    for d in folders:
        try:
            for f in sorted(os.listdir(d)):
                if f.lower() in ("icon.png", "ikon.png", "icon.jpg"):
                    return os.path.join(d, f)
        except OSError:
            pass
    return None


def aksi_apk_godot(folder, opsi=None):
    """Game Godot 3/4 (PC) -> APK mandiri: isi .pck dipindah ke assets/ templat Android resmi versi yang sama."""
    opsi = opsi or {}
    lap = gerbang_porting(folder, "godot")
    if not lap:
        return False
    root = cek_root(folder)[2]
    gi = gd_info_porting(root)
    vt = _versi_godot_teks(gi["versi"])
    tpl = templat_godot_terpasang(gi["versi"])
    if not tpl:
        print(f"Butuh templat Android Godot {vt} (diambil sekali dari paket resmi, ±90 MB; APK hasil hanya membawa bagian ARM).")
        if not opsi.get("unduh", tanya("Ambil templat sekarang? (y/n)", "y").lower().startswith("y")):
            return False
        tpl = pasang_templat_godot(gi["versi"], opsi.get("templat"))
    print(f"\n== BUAT APK (Godot {vt}) : {lap['nama']} ==")
    pk = Pck(gi["pck"])
    judul = os.path.splitext(os.path.basename(gi["pck"]))[0]
    try:
        if "project.binary" in pk.daftar():
            m = re.search(rb"application/config/name.{4,16}?([\x20-\x7e\x80-\xff]{2,60})\x00",
                          pk.baca(pk.daftar()["project.binary"]), re.S)
            if m:
                judul = m.group(1).decode("utf-8", "replace").strip() or judul
    except (ValueError, OSError):
        pass
    nama_app = _nama_app_porting(opsi, judul)
    orient = opsi.get("orientasi") or ("portrait" if tanya("Orientasi: 1 mendatar | 2 tegak", "1").strip() == "2" else "landscape")
    paket = nama_paket_game(lap["nama"])
    with zipfile.ZipFile(tpl) as z:
        man = z.read("AndroidManifest.xml")
    man = axml_ganti_string(man, peta_ganti_paket(axml_string(man), "com.godot.game", paket))
    man = axml_atur_label(man, nama_app)
    try:
        man = axml_atur_nilai(man, "com.godot.game.GodotApp", AXML_ATTR_ORIENTASI, ORIENTASI_ANDROID.get(orient, 0))
    except ValueError:
        pass
    pad = _godot_pad_entri(pk, gi["versi"], opsi.get("tata_letak")) if opsi.get("pad", True) else []
    diganti = {e[0] for e in pad}
    tambah, n, total = [], 0, 0
    for rel, asli in sorted(pk.daftar().items()):
        if rel.startswith("/") or ".." in rel.split("/") or "assets/" + rel in diganti:
            continue
        tambah.append(lambda nm="assets/" + rel, a=asli: _entri_baru(nm, pk.baca(a), _metode_zip_apk(nm, 8), (33, 0)))
        n += 1
        total += pk.files[asli][1]
    tambah.append(_entri_baru("assets/_cl_", _cl_godot(["--xr_mode_regular", "--use_immersive"]), 0, (33, 0)))
    atur = {"engine": "GODOT", "versi_godot": vt, "nama": nama_app, "paket": paket, "versi_penerjemah": VERSI}
    tambah.append(_entri_baru("assets/oct_pembungkus.json", json.dumps(atur, ensure_ascii=False).encode(), 8, (33, 0)))
    tambah += pad
    ikon_src = _ikon_dari_folder(root)
    if not ikon_src and "icon.png" in pk.daftar():
        p_ikon = os.path.join(dir_cepat(os.path.join(DIR_APK_HASIL, "_sementara"), 0), aman_nama(lap["nama"]) + "_ikon.png")
        os.makedirs(os.path.dirname(p_ikon), exist_ok=True)
        with open(p_ikon, "wb") as f:
            f.write(pk.baca(pk.daftar()["icon.png"]))
        ikon_src = p_ikon
    akhir = file_apk_porting(folder)
    ok = _rakit_apk_templat(tpl, man, nama_app, ikon_src, tambah, akhir,
                            buang=lambda nm: nm.startswith("assets/") and not nm.startswith("assets/dexopt/"),
                            info_cetak=f"  {n} file game ({fmt_ukuran(total)}) · Godot {vt} · paket {paket} · {orient}")
    if ok:
        print(f"Nama aplikasi: {nama_app}. Dijalankan oleh mesin Godot {vt} resmi (MIT).")
    return ok


# ---------- tombol layar untuk Godot (autoload tambahan, tanpa mengubah skrip game) ----------
def _godot_pad_entri(pk, versi, tata=None):
    """Sisipkan autoload NgertiPad: project.binary ditambah satu entri autoload/NgertiPad -> res://ngerti_pad.gd.
    Tombol memicu aksi bawaan ui_* (dan aksi gerak umum) lewat Input.action_press, jadi tidak perlu tahu kode game."""
    d = pk.daftar()
    if "project.binary" not in d:
        return []
    try:
        pb = pk.baca(d["project.binary"])
        baru = godot_ecfg_tambah(pb, "autoload/NgertiPad", "*res://ngerti_pad.gd", versi[0])
    except (ValueError, struct.error) as e:
        print(f"  [i] Tombol layar Godot dilewati: {e}")
        return []
    skrip = (GD_PAD_4 if versi[0] >= 4 else GD_PAD_3).replace("__TATA__", json.dumps(rapikan_tata(tata)))
    return [_entri_baru("assets/project.binary", baru, 8, (33, 0)),
            _entri_baru("assets/ngerti_pad.gd", skrip.encode("utf-8"), 8, (33, 0))]


def godot_ecfg_tambah(data, kunci, nilai_teks, mayor):
    """Tambah pengaturan String ke project.binary (ECFG). Format: 'ECFG' + jumlah + [panjang kunci + kunci +
    panjang varian + varian]. Varian String = tipe 4 (Godot 3 & 4) + panjang + teks (rata 4 byte)."""
    if data[:4] != b"ECFG":
        raise ValueError("project.binary tidak dikenali")
    n = struct.unpack_from("<I", data, 4)[0]
    pos, isi = 8, []
    for _ in range(n):
        kl = struct.unpack_from("<I", data, pos)[0]
        k = data[pos + 4:pos + 4 + kl]
        pos += 4 + kl
        vl = struct.unpack_from("<I", data, pos)[0]
        v = data[pos + 4:pos + 4 + vl]
        pos += 4 + vl
        if k.rstrip(b"\0").decode("utf-8", "replace") == kunci:
            continue
        isi.append((k, v))
    t = nilai_teks.encode("utf-8")
    var = struct.pack("<II", 4, len(t)) + t + b"\0" * ((4 - len(t) % 4) % 4)
    isi.append((kunci.encode("utf-8"), var))
    out = b"ECFG" + struct.pack("<I", len(isi))
    for k, v in isi:
        out += struct.pack("<I", len(k)) + k + struct.pack("<I", len(v)) + v
    return out + data[pos:]


TATA_PAD_BAWAAN = {
    "ukuran": 0.13, "transparan": 0.35,
    "tombol": [
        {"id": "up", "label": "▲", "x": 0.12, "y": 0.62, "aksi": ["ui_up", "move_up", "up"], "kunci": "up"},
        {"id": "down", "label": "▼", "x": 0.12, "y": 0.88, "aksi": ["ui_down", "move_down", "down"], "kunci": "down"},
        {"id": "left", "label": "◀", "x": 0.05, "y": 0.75, "aksi": ["ui_left", "move_left", "left"], "kunci": "left"},
        {"id": "right", "label": "▶", "x": 0.19, "y": 0.75, "aksi": ["ui_right", "move_right", "right"], "kunci": "right"},
        {"id": "a", "label": "A", "x": 0.90, "y": 0.80, "aksi": ["ui_accept", "jump", "interact", "accept"], "kunci": "z"},
        {"id": "b", "label": "B", "x": 0.80, "y": 0.88, "aksi": ["ui_cancel", "cancel", "back"], "kunci": "x"},
        {"id": "menu", "label": "≡", "x": 0.93, "y": 0.08, "aksi": ["ui_cancel", "pause", "menu"], "kunci": "escape"},
    ]}



def _angka_batas(v, bawah, atas, cadang):
    try:
        v = float(v)
    except (TypeError, ValueError):
        return cadang
    return cadang if v != v else round(min(atas, max(bawah, v)), 4)


def rapikan_tata(tata):
    """Tata letak dari pengguna -> tata aman. Hanya posisi/ukuran/label/tampil yang boleh diubah;
    aksi & tombol keyboard selalu dari bawaan (tidak bisa disusupi skrip)."""
    if not isinstance(tata, dict):
        return TATA_PAD_BAWAAN
    per_id = {t.get("id"): t for t in tata.get("tombol", []) if isinstance(t, dict)}
    out = {"ukuran": _angka_batas(tata.get("ukuran"), 0.06, 0.25, TATA_PAD_BAWAAN["ukuran"]),
           "transparan": _angka_batas(tata.get("transparan"), 0.1, 0.9, TATA_PAD_BAWAAN["transparan"]), "tombol": []}
    for b in TATA_PAD_BAWAAN["tombol"]:
        u = per_id.get(b["id"], {})
        if u.get("tampil") is False:
            continue
        lbl = re.sub(r"[\x00-\x1f\\\"]", "", str(u.get("label") or b["label"]))[:3] or b["label"]
        out["tombol"].append(dict(b, x=_angka_batas(u.get("x"), 0.0, 1.0, b["x"]), y=_angka_batas(u.get("y"), 0.0, 1.0, b["y"]), label=lbl))
    return out


def cek_tata_pad(tata, rasio=16 / 9):
    """Peringatan tata letak: tombol terlalu kecil, tumpang tindih, atau terpotong tepi layar (layar mendatar w/h = rasio)."""
    t = rapikan_tata(tata)
    pesan = []
    tinggi = 1.0
    r = min(rasio, 1.0) * t["ukuran"] * 0.5            # jari-jari relatif terhadap sisi pendek (tinggi)
    if t["ukuran"] < 0.09:
        pesan.append("Tombol kecil: susah ditekan di HP layar kecil (saran ukuran >= 0.09).")
    pos = [(b["id"], b["x"] * rasio, b["y"] * tinggi) for b in t["tombol"]]
    for i, (a, ax, ay) in enumerate(pos):
        if ax - r < 0 or ax + r > rasio or ay - r < 0 or ay + r > tinggi:
            pesan.append(f"Tombol {a} terpotong tepi layar.")
        for b, bx, by in pos[i + 1:]:
            if ((ax - bx) ** 2 + (ay - by) ** 2) ** 0.5 < 2 * r * 0.9:
                pesan.append(f"Tombol {a} dan {b} bertumpuk.")
    return pesan

GD_PAD_4 = r'''# NgertiGame: tombol layar sentuh (disisipkan otomatis, tidak mengubah skrip game)
extends CanvasLayer
var tata = __TATA__
var tombol = []
var sentuh = {}
var tampil = true
var ukuran_layar = Vector2.ZERO

func _ready():
	layer = 128
	process_mode = Node.PROCESS_MODE_ALWAYS
	tampil = DisplayServer.is_touchscreen_available() and Input.get_connected_joypads().is_empty()
	var kanvas = Control.new()
	kanvas.name = "Kanvas"
	kanvas.mouse_filter = Control.MOUSE_FILTER_IGNORE
	kanvas.set_anchors_preset(Control.PRESET_FULL_RECT)
	add_child(kanvas)
	kanvas.draw.connect(_gambar.bind(kanvas))
	for t in tata["tombol"]:
		var aksi = []
		for a in t["aksi"]:
			if InputMap.has_action(a):
				aksi.append(a)
		tombol.append({"t": t, "aksi": aksi, "tekan": false})

func _process(_d):
	var u = get_viewport().get_visible_rect().size
	if u != ukuran_layar:
		ukuran_layar = u
		get_node("Kanvas").queue_redraw()

func _pusat(t):
	return Vector2(t["x"], t["y"]) * ukuran_layar

func _jari():
	return min(ukuran_layar.x, ukuran_layar.y) * tata["ukuran"] * 0.5

func _kena(p):
	var r = _jari() * 1.25
	for i in tombol.size():
		if p.distance_to(_pusat(tombol[i]["t"])) <= r:
			return i
	return -1

func _atur(i, tekan):
	if i < 0 or tombol[i]["tekan"] == tekan:
		return
	tombol[i]["tekan"] = tekan
	for a in tombol[i]["aksi"]:
		if tekan:
			Input.action_press(a)
		else:
			Input.action_release(a)
		var ev = InputEventAction.new()
		ev.action = a
		ev.pressed = tekan
		Input.parse_input_event(ev)
	get_node("Kanvas").queue_redraw()

func _input(e):
	if e is InputEventJoypadButton and tampil:
		tampil = false
		get_node("Kanvas").queue_redraw()
	if not (e is InputEventScreenTouch or e is InputEventScreenDrag):
		return
	if e is InputEventScreenTouch and e.pressed and e.position.x < ukuran_layar.x * 0.08 and e.position.y < ukuran_layar.y * 0.1:
		tampil = not tampil
		get_node("Kanvas").queue_redraw()
		get_viewport().set_input_as_handled()
		return
	if not tampil:
		return
	var lama = sentuh.get(e.index, -1)
	var i = _kena(e.position)
	if e is InputEventScreenTouch and not e.pressed:
		_atur(lama, false)
		sentuh.erase(e.index)
		if lama >= 0:
			get_viewport().set_input_as_handled()
		return
	if i != lama:
		_atur(lama, false)
		_atur(i, true)
		if i >= 0:
			sentuh[e.index] = i
		else:
			sentuh.erase(e.index)
	if i >= 0 or lama >= 0:
		get_viewport().set_input_as_handled()

func _gambar(k):
	if ukuran_layar.y >= 40:
		k.draw_string(ThemeDB.fallback_font, Vector2(8, 22), "PAD", HORIZONTAL_ALIGNMENT_LEFT, -1, 14, Color(1, 1, 1, 0.5))
	var r = _jari()
	if not tampil or r < 4:
		return
	for b in tombol:
		var c = _pusat(b["t"])
		k.draw_circle(c, r, Color(1, 1, 1, (0.55 if b["tekan"] else tata["transparan"])))
		k.draw_string(ThemeDB.fallback_font, c + Vector2(-r * 0.35, r * 0.25), b["t"]["label"], HORIZONTAL_ALIGNMENT_LEFT, -1, int(r * 0.7), Color(0, 0, 0, 0.7))
'''

GD_PAD_3 = r'''# NgertiGame: tombol layar sentuh (disisipkan otomatis, tidak mengubah skrip game)
extends CanvasLayer
var tata = __TATA__
var tombol = []
var sentuh = {}
var tampil = true
var ukuran_layar = Vector2.ZERO
var kanvas

func _ready():
	layer = 128
	pause_mode = Node.PAUSE_MODE_PROCESS
	tampil = OS.has_touchscreen_ui_hint() and Input.get_connected_joypads().empty()
	kanvas = Control.new()
	kanvas.mouse_filter = Control.MOUSE_FILTER_IGNORE
	kanvas.anchor_right = 1
	kanvas.anchor_bottom = 1
	add_child(kanvas)
	kanvas.connect("draw", self, "_gambar")
	for t in tata["tombol"]:
		var aksi = []
		for a in t["aksi"]:
			if InputMap.has_action(a):
				aksi.append(a)
		tombol.append({"t": t, "aksi": aksi, "tekan": false})

func _process(_d):
	var u = get_viewport().get_visible_rect().size
	if u != ukuran_layar:
		ukuran_layar = u
		kanvas.update()

func _pusat(t):
	return Vector2(t["x"], t["y"]) * ukuran_layar

func _jari():
	return min(ukuran_layar.x, ukuran_layar.y) * tata["ukuran"] * 0.5

func _kena(p):
	var r = _jari() * 1.25
	for i in range(tombol.size()):
		if p.distance_to(_pusat(tombol[i]["t"])) <= r:
			return i
	return -1

func _atur(i, tekan):
	if i < 0 or tombol[i]["tekan"] == tekan:
		return
	tombol[i]["tekan"] = tekan
	for a in tombol[i]["aksi"]:
		if tekan:
			Input.action_press(a)
		else:
			Input.action_release(a)
		var ev = InputEventAction.new()
		ev.action = a
		ev.pressed = tekan
		Input.parse_input_event(ev)
	kanvas.update()

func _input(e):
	if e is InputEventJoypadButton and tampil:
		tampil = false
		kanvas.update()
	if not (e is InputEventScreenTouch or e is InputEventScreenDrag):
		return
	if e is InputEventScreenTouch and e.pressed and e.position.x < ukuran_layar.x * 0.08 and e.position.y < ukuran_layar.y * 0.1:
		tampil = not tampil
		kanvas.update()
		get_tree().set_input_as_handled()
		return
	if not tampil:
		return
	var lama = sentuh.get(e.index, -1)
	var i = _kena(e.position)
	if e is InputEventScreenTouch and not e.pressed:
		_atur(lama, false)
		sentuh.erase(e.index)
		if lama >= 0:
			get_tree().set_input_as_handled()
		return
	if i != lama:
		_atur(lama, false)
		_atur(i, true)
		if i >= 0:
			sentuh[e.index] = i
		else:
			sentuh.erase(e.index)
	if i >= 0 or lama >= 0:
		get_tree().set_input_as_handled()

func _gambar():
	var r = _jari()
	if not tampil or r < 4:
		return
	for b in tombol:
		var c = _pusat(b["t"])
		kanvas.draw_circle(c, r, Color(1, 1, 1, (0.55 if b["tekan"] else tata["transparan"])))
'''


# ---------- LÖVE ----------
LUA_PAD = r'''-- NgertiGame: tombol layar sentuh untuk game LÖVE (disisipkan otomatis; game asli tidak diubah)
local tata = __TATA__
local pad = {tekan = {}, jari = {}, tampil = true}
local tombol = tata.tombol

local function ukuran()
  local w, h = love.graphics.getDimensions()
  return w, h, math.min(w, h) * tata.ukuran * 0.5
end

local function kena(x, y)
  local w, h, r = ukuran()
  for i, t in ipairs(tombol) do
    local dx, dy = x - t.x * w, y - t.y * h
    if dx * dx + dy * dy <= (r * 1.25) ^ 2 then return i end
  end
end

local function di_sudut(x, y)
  local w, h = love.graphics.getDimensions()
  return x < w * 0.08 and y < h * 0.1
end

local function atur(i, nyala)
  if not i then return end
  local t = tombol[i]
  if (pad.tekan[t.kunci] or false) == nyala then return end
  pad.tekan[t.kunci] = nyala or nil
  love.event.push(nyala and "keypressed" or "keyreleased", t.kunci, t.kunci, false)
end

local asliIsDown = love.keyboard.isDown
love.keyboard.isDown = function(...)
  for _, k in ipairs({...}) do if pad.tekan[k] then return true end end
  return asliIsDown(...)
end
local asliScan = love.keyboard.isScancodeDown
love.keyboard.isScancodeDown = function(...)
  for _, k in ipairs({...}) do if pad.tekan[k] then return true end end
  return asliScan(...)
end

local function bungkus(nama, f)
  local asli = love.handlers[nama]
  love.handlers[nama] = function(...)
    if f(...) then return end
    if asli then return asli(...) end
  end
end

bungkus("touchpressed", function(id, x, y)
  if di_sudut(x, y) then pad.tampil = not pad.tampil; return true end
  if not pad.tampil then return false end
  local i = kena(x, y)
  if i then pad.jari[id] = i; atur(i, true); return true end
end)
bungkus("touchmoved", function(id, x, y)
  local lama = pad.jari[id]
  if not lama or not pad.tampil then return false end
  local i = kena(x, y)
  if i ~= lama then atur(lama, false); if i then atur(i, true) end; pad.jari[id] = i end
  return true
end)
bungkus("touchreleased", function(id, x, y)
  local lama = pad.jari[id]
  if not lama then return false end
  atur(lama, false); pad.jari[id] = nil
  return true
end)
local function telan_mouse(x, y, b, istouch)
  return istouch and pad.tampil and (kena(x, y) ~= nil or di_sudut(x, y))
end
bungkus("mousepressed", telan_mouse)
bungkus("mousereleased", telan_mouse)
bungkus("joystickadded", function() pad.tampil = false end)

local asliPresent = love.graphics.present
love.graphics.present = function(...)
  if pad.tampil and love.graphics.isActive() then
    love.graphics.push("all")
    love.graphics.origin()
    love.graphics.setCanvas()
    love.graphics.setShader()
    love.graphics.setScissor()
    local w, h, r = ukuran()
    for _, t in ipairs(tombol) do
      local a = pad.tekan[t.kunci] and 0.55 or tata.transparan
      love.graphics.setColor(1, 1, 1, a)
      love.graphics.circle("fill", t.x * w, t.y * h, r)
      love.graphics.setColor(0, 0, 0, 0.7)
      love.graphics.printf(t.label, t.x * w - r, t.y * h - 7, r * 2, "center")
    end
    love.graphics.pop()
  end
  return asliPresent(...)
end
return pad
'''


def _lua_tabel(x):
    """dict/list Python -> tabel Lua."""
    if isinstance(x, dict):
        return "{" + ", ".join(f"[{json.dumps(k)}] = {_lua_tabel(v)}" for k, v in x.items()) + "}"
    if isinstance(x, (list, tuple)):
        return "{" + ", ".join(_lua_tabel(v) for v in x) + "}"
    if isinstance(x, bool):
        return "true" if x else "false"
    if isinstance(x, (int, float)):
        return repr(x)
    return json.dumps(str(x), ensure_ascii=False)


LUA_MAIN_PEMBUNGKUS = '''-- NgertiGame: muat tombol layar lalu jalankan main.lua asli game
if love.system.getOS() == "Android" or love.system.getOS() == "iOS" then require("ngerti_pad") end
local f = assert(love.filesystem.load("ngerti_main_asli.lua"))
return f(...)
'''


def buat_game_love(src, tujuan, pad=True, tata=None):
    """Kemas game LÖVE (folder / .love / exe fused) jadi game.love siap Android (+ tombol layar)."""
    jenis, p = src
    lua_pad = LUA_PAD.replace("__TATA__", _lua_tabel(rapikan_tata(tata)))
    n = 0
    with zipfile.ZipFile(tujuan, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as zo:
        def tulis(rel, data):
            nonlocal n
            if pad and rel == "main.lua":
                rel = "ngerti_main_asli.lua"
            zo.writestr(rel, data)
            n += 1
        if jenis == "folder":
            for akar, ds, fs in os.walk(p):
                ds[:] = sorted(d for d in ds if not d.startswith("."))
                rel_akar = os.path.relpath(akar, p).replace(os.sep, "/")
                for f in sorted(fs):
                    if f.lower().endswith((".exe", ".dll")) and rel_akar == ".":
                        continue
                    rel = f if rel_akar == "." else f"{rel_akar}/{f}"
                    tulis(rel, _baca_byte(os.path.join(akar, f)))
        else:
            with zipfile.ZipFile(p) as zi:
                akar = _love_akar_zip(zi)
                for i in zi.infolist():
                    if i.is_dir() or not i.filename.startswith(akar):
                        continue
                    tulis(i.filename[len(akar):], zi.read(i))
        if pad:
            zo.writestr("ngerti_pad.lua", lua_pad)
            zo.writestr("main.lua", LUA_MAIN_PEMBUNGKUS)
    return n


def aksi_apk_love(folder, opsi=None):
    """Game LÖVE 11.x -> APK mandiri dengan APK resmi LÖVE 11.5 (assets/game.love)."""
    opsi = opsi or {}
    lap = gerbang_porting(folder, "love")
    if not lap:
        return False
    info = daftar_plugin().get("love") or PLUGIN_BAWAAN["love"]
    tpl = plugin_terpasang("love")
    if not tpl:
        print(f"Butuh plugin {info['nama']} (diunduh sekali, ±{info.get('ukuran_mb')} MB; lisensi {info.get('lisensi')}).")
        if not opsi.get("unduh", tanya("Unduh plugin sekarang? (y/n)", "y").lower().startswith("y")):
            return False
        tpl = pasang_plugin("love")
    src = love_sumber(folder)
    t = (_love_baca(src, "conf.lua") or b"").decode("utf-8", "replace")
    m = re.search(r"\.title\s*=\s*['\"]([^'\"]{1,60})['\"]", t)
    judul = m.group(1) if m else lap["nama"]
    print(f"\n== BUAT APK (LÖVE) : {lap['nama']} ==")
    nama_app = _nama_app_porting(opsi, judul)
    paket = nama_paket_game(lap["nama"])
    sementara = dir_cepat(os.path.join(DIR_APK_HASIL, "_sementara"), 64 * 1048576)
    os.makedirs(sementara, exist_ok=True)
    gl = os.path.join(sementara, aman_nama(lap["nama"]) + "_game.love")
    try:
        n = buat_game_love(src, gl, pad=opsi.get("pad", True), tata=opsi.get("tata_letak"))
        with zipfile.ZipFile(tpl) as z:
            man = z.read("AndroidManifest.xml")
        kelas_game, kelas_menu = "org.love2d.android.GameActivity", "org.love2d.android.MainActivity"
        if kelas_menu in axml_string(man):
            # APK LÖVE versi baru: layar pembuka = daftar game (MainActivity). Jadikan GameActivity layar pembuka:
            # salin atribut penting GameActivity ke elemen peluncur, lalu tukar nama kelas kedua elemen.
            man = axml_salin_attr(man, kelas_game, kelas_menu, (AXML_ATTR_THEME, AXML_ATTR_LAUNCH_MODE,
                                                                AXML_ATTR_ORIENTASI, AXML_ATTR_CONFIG_CHANGES))
            man = axml_ganti_string(man, {kelas_game: kelas_menu, kelas_menu: kelas_game})
        with zipfile.ZipFile(tpl) as z:
            arsc, n_embed = arsc_atur_bool(z.read("resources.arsc"), "embed", True)   # 11.5: R.bool.embed -> baca assets/game.love
        orient = opsi.get("orientasi")
        if orient:
            man = axml_atur_nilai(man, kelas_game, AXML_ATTR_ORIENTASI, ORIENTASI_ANDROID.get(orient, 0))
        man = axml_ganti_string(man, peta_ganti_paket(axml_string(man), info.get("paket_asli", "org.love2d.android"), paket))
        man = axml_atur_label(man, nama_app)
        atur = {"engine": "LOVE", "nama": nama_app, "paket": paket, "versi_penerjemah": VERSI, "plugin": "love"}
        tambah = [_entri_berkas("assets/game.love", gl),
                  _entri_baru("assets/oct_pembungkus.json", json.dumps(atur, ensure_ascii=False).encode(), 8, (33, 0))]
        root = src[1] if src[0] == "folder" else os.path.dirname(src[1])
        if not n_embed and "MainActivity" not in "".join(axml_string(man)):
            print("  [!] Penanda 'embed' tidak ditemukan di templat LÖVE: game.love mungkin tidak terbaca.")
        ok = _rakit_apk_templat(tpl, man, nama_app, _ikon_dari_folder(root, folder), tambah, file_apk_porting(folder),
                                info_cetak=f"  {n} file game · game.love {fmt_ukuran(os.path.getsize(gl))} · paket {paket}",
                                ganti_lain={"resources.arsc": arsc} if n_embed else None)
    finally:
        if os.path.exists(gl):
            os.remove(gl)
    if ok:
        print(f"Nama aplikasi: {nama_app}. Dijalankan oleh LÖVE 11.5 ({info.get('lisensi')}).")
        if opsi.get("pad", True):
            print("Tombol layar: ketuk pojok kiri atas untuk menyembunyikan/memunculkan. Gamepad fisik menyembunyikannya otomatis.")
    return ok


# ---------- Unity (Mono): templat = APK proyek Unity KOSONG buatan pengguna (versi sama) ----------
def _unity_versi_apk(z):
    for n in z.namelist():
        if n.startswith("assets/bin/Data/") and os.path.basename(n) in NAMA_DATA_UNITY:
            with z.open(n) as fh:
                m = RE_VERSI_UNITY.search(fh.read(512))
            if m:
                return m.group(1).decode()
    for n in z.namelist():
        if n.endswith("libunity.so"):
            with z.open(n) as fh:
                m = RE_VERSI_UNITY.search(fh.read())
            if m:
                return m.group(1).decode()
    return ""


def cek_templat_unity(path, versi_game=""):
    """-> (ok, pesan, info). Templat sah: APK Unity Mono (libmonobdwgc/libmono), ARM, versi sama dengan game."""
    try:
        with zipfile.ZipFile(path) as z:
            nama = z.namelist()
            libs = [n for n in nama if n.startswith("lib/") and n.endswith(".so")]
            if not any(n.endswith("libunity.so") for n in libs):
                return False, "bukan APK Unity (libunity.so tidak ada)", {}
            if any(n.endswith("libil2cpp.so") for n in libs):
                return False, "templat memakai IL2CPP; buat ulang dengan Scripting Backend = Mono", {}
            if not any(re.search(r"libmono(bdwgc-2\.0)?\.so$", n) for n in libs):
                return False, "pustaka Mono tidak ada di templat", {}
            v = _unity_versi_apk(z)
            abi = sorted({n.split("/")[1] for n in libs})
    except (zipfile.BadZipFile, OSError) as e:
        return False, f"bukan APK yang valid ({e})", {}
    if versi_game and v and v != versi_game:
        return False, f"versi templat {v} berbeda dengan game {versi_game} (harus sama persis)", {"versi": v}
    return True, f"Unity {v or '?'} Mono · {', '.join(abi)}", {"versi": v, "abi": abi}


REPO_NGERTI = "Eka-Maulana/NgertiGame"
URL_TEMPLAT_UNITY = "https://github.com/" + REPO_NGERTI + "/releases/download/templat-unity/unity-{v}-mono.apk"
URL_ALUR_TEMPLAT_UNITY = "https://github.com/" + REPO_NGERTI + "/actions/workflows/templat-unity.yml"


class TemplatBelumAda(RuntimeError):
    pass


def _dir_templat_unity(versi):
    if not re.fullmatch(r"\d{4}\.\d+\.\d+[abfp]\d+", versi or ""):
        raise ValueError(f"Versi Unity tidak sah: {versi!r}")
    return os.path.join(DIR_PLUGIN, "unity", versi)


def templat_unity_terpasang(versi):
    try:
        d = _dir_templat_unity(versi)
    except ValueError:
        return None
    p = os.path.join(d, "templat.apk")
    m = baca_json(os.path.join(d, "plugin.json")) if os.path.exists(os.path.join(d, "plugin.json")) else None
    return p if m and os.path.isfile(p) and os.path.getsize(p) == m.get("ukuran") else None


def daftar_templat_unity():
    d = os.path.join(DIR_PLUGIN, "unity")
    out = []
    if os.path.isdir(d):
        for v in sorted(os.listdir(d)):
            p = os.path.join(d, v, "templat.apk")
            if os.path.isfile(p):
                out.append((v, os.path.getsize(p)))
    return out


def cara_templat_unity(versi):
    """Langkah membuat templat lewat GitHub Actions (alur templat-unity.yml)."""
    return [f"Templat Unity {versi} belum dibuat. Buat sekali lewat GitHub (±20 menit, tanpa PC untuk build):",
            f"  1. Buka {URL_ALUR_TEMPLAT_UNITY}",
            f"  2. Run workflow, isi versi: {versi}, lalu tunggu sampai selesai (centang hijau).",
            "  3. Kembali ke sini dan tekan Buat APK lagi: templat diunduh otomatis.",
            "  Sekali saja: secret UNITY_LICENSE, UNITY_EMAIL, UNITY_PASSWORD harus sudah diisi di repo (lihat DOKUMENTASI.md bagian 20).",
            "  Atau pilih berkas APK templat buatanmu sendiri (proyek kosong, Mono, versi sama)."]


def _unduh_templat_rilis(url, tmp, judul, cara):
    """Unduh templat dari rilis GitHub ke `tmp` dengan bilah progres. 404 -> TemplatBelumAda(cara())."""
    print(f"Mengunduh {judul} ...")
    try:
        r = _http.get(url, stream=True, timeout=60)
    except Exception as e:
        raise RuntimeError(f"{judul} tidak bisa diunduh: {e}") from e
    if r.status_code == 404:
        raise TemplatBelumAda(cara())
    if r.status_code != 200:
        raise RuntimeError(f"Unduhan {judul} gagal (HTTP {r.status_code}).")
    total = int(r.headers.get("content-length") or 0)
    prog = Progres(judul, 1, max(1, total // 1024))
    prog.mulai()
    n = 0
    try:
        with open(tmp, "wb") as f:
            for blok in r.iter_content(1 << 16):
                if BERHENTI.is_set():
                    raise KeyboardInterrupt
                f.write(blok)
                n += len(blok)
                prog.st = n // 1024
                if n % (1 << 20) < len(blok):
                    prog.gambar()
    finally:
        prog.selesai()


def _sha256_berkas(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for blok in iter(lambda: f.read(1 << 20), b""):
            h.update(blok)
    return h.hexdigest()


def pasang_templat_unity(versi, sumber=None):
    """Templat Unity versi `versi`: diunduh dari rilis templat-unity (dibuat alur GitHub Actions) atau disalin dari `sumber`.
    -> path templat. TemplatBelumAda bila versi itu belum pernah dibuat."""
    d = _dir_templat_unity(versi)
    os.makedirs(d, exist_ok=True)
    tujuan = os.path.join(d, "templat.apk")
    tmp = tujuan + ".unduh"
    if sumber:
        shutil.copyfile(sumber, tmp)
    else:
        _unduh_templat_rilis(URL_TEMPLAT_UNITY.format(v=versi), tmp, f"Templat Unity {versi}",
                             lambda: "\n".join(cara_templat_unity(versi)))
    ok, pesan, _info = cek_templat_unity(tmp, versi)
    if not ok:
        os.remove(tmp)
        raise RuntimeError(f"Templat Unity ditolak: {pesan}.")
    os.replace(tmp, tujuan)
    h = hashlib.sha256()
    with open(tujuan, "rb") as f:
        for blok in iter(lambda: f.read(1 << 20), b""):
            h.update(blok)
    simpan_json(os.path.join(d, "plugin.json"), {"id": "unity", "versi": versi, "berkas": "templat.apk",
                                                 "ukuran": os.path.getsize(tujuan), "sha256": h.hexdigest(),
                                                 "pencatat": _templat_ada_pencatat(tujuan),
                                                 "dipasang": time.strftime("%Y-%m-%d %H:%M")})
    _PLUGIN_CACHE["data"] = None
    print(f"Templat Unity {versi} terpasang ({fmt_ukuran(os.path.getsize(tujuan))}): {pesan}.")
    return tujuan


def _templat_ada_pencatat(path):
    try:
        with zipfile.ZipFile(path) as z:
            return b"ngertipencatat" in z.read("AndroidManifest.xml") or "ngertipencatat" in "".join(axml_string(z.read("AndroidManifest.xml")))
    except (zipfile.BadZipFile, KeyError, OSError, ValueError, struct.error):
        return False


# ---------- Pembaca log error porting (aturan lokal + penjelasan AI) ----------
# (pola, judul, saran). {1} diganti tangkapan pertama.
ATURAN_LOG = [
    (r"DllNotFoundException:\s*([^\s:]+)", "Pustaka Windows tidak ada: {1}",
     "Game memanggil pustaka native '{1}' yang hanya ada di Windows. Bila itu Steam/Discord/analitik, fitur itu tidak jalan "
     "tapi game bisa tetap jalan; bila itu bagian inti (fisika, video, audio khusus), game tidak bisa diporting tanpa versi Android pustakanya."),
    (r"(?i)steam_?api|steamworks|SteamAPI", "Game memakai Steam",
     "Steam tidak ada di Android. Biasanya hanya pencapaian/simpan awan yang gagal; bila game menolak jalan tanpa Steam, porting tidak bisa."),
    (r"(MissingMethodException|MissingFieldException|TypeLoadException)[^\n]*", "Versi DLL tidak cocok",
     "Ada DLL game yang dibuat untuk versi Unity/mesin lain. Pastikan templat versi PERSIS sama dengan game, lalu buat ulang APK."),
    (r"(?i)(Invalid serialized file|SerializedFile.*(version|corrupt)|The file .* is corrupted)", "Data game tidak cocok dengan templat",
     "Berkas data game dibaca dengan versi Unity yang berbeda. Periksa ulang versi game, unduh templat versi yang tepat."),
    (r"(?i)(No supported (sub)?shader|shader [^\n]* (is )?not supported|WARNING: Shader Unsupported|Shader .* failed to compile)", "Shader tidak didukung HP",
     "Shader game hanya dibuat untuk DirectX (PC). Tampilan bisa pink/hitam; tidak bisa diperbaiki tanpa proyek asli game."),
    (r"(?i)(OutOfMemory|Could not allocate memory|failed to allocate)", "Memori HP tidak cukup",
     "Game butuh RAM lebih besar dari yang tersedia. Tutup aplikasi lain, kecilkan tekstur (Kompres), atau coba di HP dengan RAM lebih besar."),
    (r"Resources\$NotFoundException: String resource ID #0x0", "Resource aplikasi tidak ditemukan saat dibuka",
     "Pemutar Unity mencari teks resource menurut nama paket, tetapi nama paket di resources.arsc masih milik templat. "
     "APK ini dibuat NgertiGame versi lama: perbarui NgertiGame, lalu buat ulang APK game lewat Porting."),
    (r"Alasan keluar: CRASH_NATIVE", "Crash native (catatan Android)",
     "Proses mati di kode native (libunity/libmono/plugin). Lihat bagian 'tombstone' di log: nama pustaka dan fungsi "
     "terakhir menunjukkan bagian yang gagal. Penyebab umum: templat beda versi, data game tidak cocok, memori."),
    (r"Alasan keluar: EXIT_SELF", "Game menutup dirinya sendiri",
     "Game memanggil Application.Quit (sering pemeriksaan Steam/DRM). NgertiGame melewati Quit di kelas Steam; "
     "bila tetap tertutup, pemeriksaan ada di bagian lain kode game."),
    (r"Alasan keluar: LOW_MEMORY", "Ditutup Android karena memori habis",
     "Game butuh RAM lebih besar. Tutup aplikasi lain, kecilkan tekstur (Kompres), atau coba di HP dengan RAM lebih besar."),
    (r"\[Steamworks\.NET\][^\n]*(Could not load|SteamAPI_Init|RestartAppIfNecessary)", "Steam tidak tersedia",
     "Game mencoba memuat Steam. Bila game lalu tertutup, buat ulang APK dengan NgertiGame terbaru (Quit di kelas Steam dilewati)."),
    (r"(?i)(FATAL EXCEPTION|SIGSEGV|signal 11|Fatal signal|backtrace:|== CRASH Java)", "Game tertutup paksa (crash)",
     "Crash di dalam mesin. Penyebab umum: templat beda versi, HP 64-bit tanpa dukungan 32-bit (templat Mono hanya ARMv7), atau DLL native Windows."),
    (r"(?i)(UnauthorizedAccessException|DirectoryNotFoundException|IOException)[^\n]*([A-Z]:\\|\\\\)", "Game memakai alamat folder Windows",
     "Kode game menulis/membaca alamat seperti C:\\... yang tidak ada di Android (biasanya simpanan/konfigurasi). Perlu perbaikan di kode game."),
    (r"(?i)(user32|kernel32|System\.Windows\.Forms|gdi32)", "Game memanggil API Windows",
     "Fungsi khusus Windows (jendela, registry, dialog) tidak ada di Android."),
    (r"(?i)(Input Axis \S+ is not setup|InvalidOperationException: You are trying to read Input)", "Pengaturan input",
     "Game membaca tombol/sumbu yang tidak ada. Pakai gamepad fisik atau sentuh; untuk Input System baru, kontrol sentuh mungkin tidak terbaca."),
    (r"(?i)il2cpp", "Jejak IL2CPP", "Game ini memakai IL2CPP: kodenya sudah jadi kode mesin Windows, tidak bisa diporting."),
    (r"(?i)(SCRIPT ERROR|Parse Error)[^\n]*", "Galat skrip Godot", "Skrip game error di versi Android; lihat baris yang disebut. Bisa karena fitur khusus PC."),
    (r"(?i)(GDExtension|Can't open dynamic library)[^\n]*", "Ekstensi native Godot", "Game memakai ekstensi native (.dll) yang tidak punya versi Android."),
    (r"(?i)module '([^']+)' not found", "Modul Lua tidak ada: {1}", "Game LÖVE memerlukan modul '{1}' (sering pustaka .dll). Tanpa versi Android, bagian itu tidak jalan."),
    (r"(?i)Error: [^\n]*\.lua:\d+:[^\n]*", "Galat skrip LÖVE", "Skrip Lua error; lihat berkas & baris yang disebut."),
]
RE_LOG_PENTING = re.compile(r"(?i)(unity|mono|exception|error|fatal|crash|sigsegv|signal|shader|dll|assembly|godot|love|lua|"
                            r"AndroidRuntime|failed|not found|unable)")


def diagnosa_log(teks):
    """Aturan lokal (tanpa AI): -> [(judul, saran, contoh_baris)] urut kemunculan, tanpa duplikat."""
    hasil, sudah = [], set()
    for pola, judul, saran in ATURAN_LOG:
        m = re.search(pola, teks)
        if not m:
            continue
        g1 = (m.group(1) if m.groups() and m.group(1) else "").strip()
        j = judul.replace("{1}", g1)
        if j in sudah:
            continue
        sudah.add(j)
        baris = teks[teks.rfind("\n", 0, m.start()) + 1: (teks.find("\n", m.end()) + 1 or len(teks) + 1) - 1]
        hasil.append((m.start(), j, saran.replace("{1}", g1), baris.strip()[:240]))
    return [(j, s, b) for _p, j, s, b in sorted(hasil)]


def ringkas_log(teks, maks=12000):
    """Baris log yang relevan saja (untuk AI): baris penting + 2 baris sesudahnya (jejak tumpukan), dari bagian akhir."""
    baris = teks.splitlines()
    pilih = set()
    for i, b in enumerate(baris):
        if RE_LOG_PENTING.search(b):
            pilih.update((i, i + 1, i + 2))
    out = [baris[i] for i in sorted(pilih) if i < len(baris)]
    hasil = "\n".join(dict.fromkeys(out))
    return hasil[-maks:]


def baca_log_porting(path, folder=None, pakai_ai=True):
    """Baca log dari APK hasil Porting (Download/NgertiGame/log_<paket>.txt atau logcat), beri diagnosis lokal,
    lalu penjelasan & langkah perbaikan dari AI. -> dict {aturan, ai}."""
    with open(path, "rb") as f:
        f.seek(0, 2)
        n = f.tell()
        f.seek(max(0, n - 600 * 1024))
        teks = f.read().decode("utf-8", "replace")
    aturan = diagnosa_log(teks)
    print(f"\n== BACA LOG PORTING: {os.path.basename(path)} ({fmt_ukuran(n)}) ==")
    if aturan:
        for j, s_, b in aturan:
            print(f"  [!] {j}\n      {s_}" + (f"\n      Baris: {b}" if b else ""))
    else:
        print("  Tidak ada pola galat yang dikenal di log.")
    lap = None
    if folder and os.path.isdir(folder):
        try:
            lap = periksa_porting(folder)
        except Exception:                    # pemeriksaan hanya pelengkap
            catat_galat_diam()
    jawab = ""
    if pakai_ai:
        inti = ringkas_log(teks)
        if not inti.strip():
            print("  (Log tidak berisi baris galat; AI tidak dipanggil.)")
        else:
            konteks = ""
            if lap:
                konteks = (f"Engine: {lap['nama_engine']} {lap.get('versi', '')}; putusan pemeriksa: {lap['putusan']}; "
                           f"peringatan: {'; '.join(lap['peringatan'][:6]) or '-'}; penghalang: {'; '.join(lap['alasan'][:4]) or '-'}\n")
            temuan = "".join(f"- {j}\n" for j, _s, _b in aturan) or "- (tidak ada)\n"
            prompt = ("Kamu membantu pengguna awam yang membuat APK Android dari game PC (porting) dengan NgertiGame. "
                      "Game hasil porting gagal/bermasalah. Berdasarkan log di bawah, jelaskan dalam bahasa Indonesia sederhana:\n"
                      "1) penyebab paling mungkin (maks 3, urut dari yang paling mungkin),\n"
                      "2) langkah perbaikan yang BISA dilakukan pengguna di HP (mis. pakai templat versi lain, kompres, buang DLL Steam, "
                      "pakai pemutar lain), dan\n3) kapan harus menyerah (tidak mungkin tanpa kode sumber game).\n"
                      "Jangan mengarang nama berkas yang tidak ada di log. Singkat, maksimal 12 baris.\n\n"
                      + konteks + "Temuan otomatis:\n" + temuan + "\nLOG:\n" + inti)
            try:
                siapkan_kolam()
                jawab, _label, st = panggil_ai(prompt, suhu=0.2)
                if st != "OK":
                    jawab = ""
                    print("  [Info] AI tidak tersedia sekarang; pakai diagnosis di atas.")
            except Exception:
                catat_galat_diam()
                jawab = ""
            if jawab:
                print("\n-- Penjelasan AI --\n" + jawab.strip())
    return {"aturan": [{"judul": j, "saran": s_, "baris": b} for j, s_, b in aturan], "ai": jawab.strip()}


def nama_apk_unity(rel):
    """Path berkas di <Game>_Data (PC) -> nama entri di APK. StreamingAssets di Android dibaca dari
    jar:file://<apk>!/assets (Application.streamingAssetsPath), jadi isinya ke akar assets/, bukan ke bin/Data.
    Nama yang bentrok dengan berkas mesin (bin/, oct_pembungkus.json) tetap di tempat lama."""
    bagian = rel.split("/", 1)
    if len(bagian) == 2 and bagian[0].lower() == "streamingassets" and bagian[1]:
        isi = bagian[1]
        if not (isi.lower().startswith("bin/") or isi.lower() == "oct_pembungkus.json"):
            return "assets/" + isi
    return "assets/bin/Data/" + rel


# DLL yang dibuat per platform oleh mesin Unity (pengikat ke libunity & pustaka kelas Mono): pakai versi Android
# dari templat. DLL paket (UnityEngine.UI, Unity.TextMeshPro, Unity.Timeline, Newtonsoft.Json, ...) mengikuti
# versi paket GAME, bukan versi bawaan proyek kosong: tata letak data MonoBehaviour game ditulis menurut DLL itu,
# jadi DLL paket selalu diambil dari game.
RE_DLL_MESIN_UNITY = re.compile(r"(?i)^(UnityEngine(\.\w+Module)?|mscorlib|netstandard|System(\.[\w.]+)?|Mono\.[\w.]+|"
                                r"Microsoft\.[\w.]+)\.dll$")
RE_MODUL_MESIN_UNITY = re.compile(r"(?i)^UnityEngine\.\w+Module\.dll$")
# Kunci boot.config yang khusus PC (grafis DirectX, VR, jendela, debugger) tidak dibawa ke HP.
_BOOT_KHUSUS_PC = ("gfx-", "vr-", "xr-", "hdr-", "wait-for-native-debugger", "player-connection", "single-instance",
                   "window-", "force-", "headless", "android")


def unity_dll_dari_templat(nama, managed_tpl):
    """True bila DLL Managed ini memakai versi Android dari templat (mesin & pustaka sistem yang ada di templat)."""
    return nama in managed_tpl and bool(RE_DLL_MESIN_UNITY.match(nama))


def unity_dll_khusus_pc(nama, managed_tpl):
    """Modul mesin yang hanya ada di build PC (mis. UnityEngine.NVIDIAModule.dll): tidak punya pasangan di libunity HP."""
    return nama not in managed_tpl and bool(RE_MODUL_MESIN_UNITY.match(nama))


def unity_gabung_boot_config(teks_game, teks_tpl):
    """boot.config untuk HP: kunci templat (Android) menang; kunci game ikut kecuali yang khusus PC.
    -> (teks, [kunci game yang dibuang])."""
    def urai(t):
        out = {}
        for b in (t or "").splitlines():
            if "=" in b and b.strip():
                k, v = b.split("=", 1)
                out[k.strip()] = v.strip()
        return out
    tpl, game = urai(teks_tpl), urai(teks_game)
    hasil, dibuang = dict(tpl), []
    for k, v in game.items():
        if k in tpl:
            continue
        if k.lower().startswith(_BOOT_KHUSUS_PC):
            dibuang.append(k)
            continue
        hasil[k] = v
    return "".join(f"{k}={v}\n" for k, v in hasil.items()), dibuang


def unity_gabung_scripting_assemblies(teks_game, teks_tpl, ada):
    """ScriptingAssemblies.json untuk HP: daftar game, tanpa DLL yang tidak ikut ke APK (modul khusus PC),
    ditambah modul mesin Android dari templat yang tidak ada di daftar game (mis. AndroidJNIModule).
    `ada` = nama DLL yang ada di Managed APK. -> teks JSON, atau None bila daftar game tidak terbaca."""
    try:
        g = json.loads(teks_game)
        names, types = list(g["names"]), list(g["types"])
    except (ValueError, KeyError, TypeError):
        return None
    try:
        t = json.loads(teks_tpl) if teks_tpl else {}
        t_names, t_types = list(t.get("names", [])), list(t.get("types", []))
    except (ValueError, AttributeError, TypeError):
        t_names, t_types = [], []
    out_n, out_t = [], []
    for i, n in enumerate(names):
        if n in ada and n not in out_n:
            out_n.append(n)
            out_t.append(types[i] if i < len(types) else 2)
    for i, n in enumerate(t_names):
        if n not in out_n and n in ada and RE_DLL_MESIN_UNITY.match(n):
            out_n.append(n)
            out_t.append(t_types[i] if i < len(t_types) else 2)
    return json.dumps({"names": out_n, "types": out_t}, separators=(",", ":"))


# Target platform di kepala SerializedFile (BuildTarget): pemutar Android menolak berkas data yang dibuat untuk
# target lain ("The file can not be loaded because it was created for another build target ... File's Build target
# is: 19") lalu menampilkan "Unable to initialize the Unity Engine". Berkas data PC diberi target Android (13).
UNITY_TARGET_ANDROID = 13
UNITY_TARGET_PC = {2: "macOS", 5: "Windows", 17: "Linux", 19: "Windows 64-bit", 24: "Linux 64-bit", 25: "Linux", 27: "macOS"}


def unity_letak_target(kepala, ukuran_berkas=None):
    """Kepala SerializedFile Unity (>= 64 byte awal berkas) -> (offset_int_target, nilai, '<'|'>') atau None bila
    bukan SerializedFile yang dikenali (berkas biasa, .resS, bundle UnityFS, format < 9)."""
    if len(kepala) < 48 or kepala[:7] == b"UnityFS" or kepala[:8] in (b"UnityWeb", b"UnityRaw"):
        return None
    meta, fsize, ver, doff = struct.unpack_from(">IIII", kepala, 0)
    if not 9 <= ver <= 40:
        return None
    endian = "<" if kepala[16] == 0 else ">"
    if kepala[16] not in (0, 1):
        return None
    if ver >= 22:
        meta = struct.unpack_from(">I", kepala, 20)[0]
        fsize, doff = struct.unpack_from(">QQ", kepala, 24)
        p = 48
    else:
        p = 20
    if not meta or doff < p or (ukuran_berkas is not None and fsize != ukuran_berkas):
        return None
    akhir = kepala.find(b"\0", p, p + 40)
    if akhir < 0 or not re.fullmatch(rb"\d{1,4}\.\d+\.\d+[a-z]*\d*[\w.]*", kepala[p:akhir]):
        return None
    off = akhir + 1
    if off + 4 > len(kepala):
        return None
    return off, struct.unpack_from(endian + "i", kepala, off)[0], endian


def _entri_tambal(n, path, metode, tambal, wkt=(33, 0)):
    """Entri zip dari berkas di disk dengan beberapa byte diganti ({offset: bytes}), dibaca per 1 MB
    (berkas data ratusan MB tidak dimuat utuh ke memori bila dikompresi)."""
    crc, c, keluar, pos = 0, zlib.compressobj(6, zlib.DEFLATED, -15), bytearray(), 0
    utuh = bytearray() if metode == 0 else None
    with open(path, "rb") as f:
        for blok in iter(lambda: f.read(1 << 20), b""):
            b = bytearray(blok)
            for o, isi in tambal.items():
                if pos <= o < pos + len(b):
                    k = o - pos
                    b[k:k + len(isi)] = isi
            blok = bytes(b)
            pos += len(blok)
            crc = zlib.crc32(blok, crc)
            if utuh is not None:
                utuh += blok
            else:
                keluar += c.compress(blok)
    if utuh is not None:
        return (n, 0, crc & 0xFFFFFFFF, len(utuh), bytes(utuh), wkt)
    keluar += c.flush()
    return (n, 8, crc & 0xFFFFFFFF, pos, bytes(keluar), wkt)


# ---------- Data PC -> HP: daftar API grafis, bundle, katalog Addressables, lokasi simpanan ----------
# BuildSettings.m_GraphicsAPIs (globalgamemanagers) = API grafis yang dipakai pemutar. Data PC berisi Direct3D saja,
# sehingga pemutar Android jatuh ke GLES2 (shader bawaan templat tidak punya GLES2 -> layar pink) dan menampilkan
# "Your device does not match the hardware requirements of this application".
UNITY_API_ANDROID = (11, 21)                       # OpenGLES3, Vulkan (seperti templat 2021)
UNITY_KELAS_BUILDSETTINGS = 141


def unity_objek_serial(data):
    """SerializedFile utuh (bytes) tanpa typetree, format >= 17 -> {path_id: (class_id, awal_abs, ukuran)}.
    None bila format tidak didukung."""
    lt = unity_letak_target(data[:256], len(data))
    if not lt:
        return None
    off, _t, en = lt
    ver = struct.unpack_from(">I", data, 8)[0]
    doff = struct.unpack_from(">Q", data, 32)[0] if ver >= 22 else struct.unpack_from(">I", data, 12)[0]
    if ver < 17:
        return None
    p = off + 4
    if data[p]:                                    # typetree aktif: tidak diurai di sini
        return None
    p += 1
    n_tipe = struct.unpack_from(en + "i", data, p)[0]
    p += 4
    kelas = []
    for _ in range(n_tipe):
        cid = struct.unpack_from(en + "i", data, p)[0]
        p += 4 + 1 + 2
        if cid == 114:
            p += 16
        p += 16
        kelas.append(cid)
    n_obj = struct.unpack_from(en + "i", data, p)[0]
    p += 4
    out = {}
    for _ in range(n_obj):
        p += (-p) % 4
        pid = struct.unpack_from(en + "q", data, p)[0]
        p += 8
        if ver >= 22:
            awal = struct.unpack_from(en + "q", data, p)[0]
            p += 8
        else:
            awal = struct.unpack_from(en + "I", data, p)[0]
            p += 4
        uk, ti = struct.unpack_from(en + "Ii", data, p)
        p += 8
        out[pid] = (kelas[ti] if 0 <= ti < len(kelas) else -1, doff + awal, uk)
    return out


def unity_tambal_api_grafis(data):
    """globalgamemanagers (bytes) -> {offset: bytes} yang mengganti BuildSettings.m_GraphicsAPIs dengan API Android
    (ukuran tetap: jumlah entri sama). {} bila sudah berisi API Android atau tidak terbaca."""
    try:
        obj = unity_objek_serial(data)
        if not obj:
            return {}
        en = unity_letak_target(data[:256], len(data))[2]
        for cid, awal, uk in obj.values():
            if cid != UNITY_KELAS_BUILDSETTINGS or uk < 8:
                continue
            for n in range(1, 9):
                p = awal + uk - 4 * n - 4
                if p < awal or struct.unpack_from(en + "i", data, p)[0] != n:
                    continue
                api = struct.unpack_from(en + f"{n}i", data, p + 4)
                if not all(0 <= a <= 40 for a in api):
                    continue
                if any(a in (8, 11, 21) for a in api):
                    return {}
                baru = (list(UNITY_API_ANDROID) + [UNITY_API_ANDROID[0]] * n)[:n]
                return {p + 4: struct.pack(en + f"{n}i", *baru)}
    except (struct.error, IndexError, ValueError):
        pass
    return {}


UNITY_KELAS_PLAYERSETTINGS = 129
UNITY_ORIENTASI_LANDSCAPE = 3                      # ScreenOrientation.LandscapeLeft


def unity_tambal_orientasi(data, nilai=UNITY_ORIENTASI_LANDSCAPE):
    """globalgamemanagers (bytes) -> {offset: bytes} yang mengganti PlayerSettings.defaultScreenOrientation.
    Data PC biasanya AutoRotation dengan semua arah diizinkan, sehingga game tampil tegak di HP. Kolom ini ada di
    offset 20 objek (productGUID 16 byte + 3 bool + perataan); dicek dulu sebelum diubah. {} bila tidak cocok."""
    try:
        obj = unity_objek_serial(data)
        if not obj:
            return {}
        en = unity_letak_target(data[:256], len(data))[2]
        for cid, awal, uk in obj.values():
            if cid != UNITY_KELAS_PLAYERSETTINGS or uk < 40:
                continue
            if any(b > 1 for b in data[awal + 16:awal + 19]) or data[awal + 19] != 0:
                return {}
            lama = struct.unpack_from(en + "i", data, awal + 20)[0]
            if not 0 <= lama <= 4 or lama == nilai:
                return {}
            return {awal + 20: struct.pack(en + "i", nilai)}
    except (struct.error, IndexError, ValueError):
        pass
    return {}


def ufs_tambal_target(sumber, tujuan):
    """Bundle UnityFS bertarget PC -> salinan di `tujuan` dengan target tiap file serial = Android. Blok yang memuat
    kepala file serial ditulis ulang tanpa kompresi, blok lain disalin apa adanya. -> jumlah file serial diubah
    (0 = tidak ada yang perlu diubah; `tujuan` tidak dibuat)."""
    b = UfsBundle(sumber)
    tambal = {}
    for i in b.node_serial():
        off, sz = b.node[i][0], b.node[i][1]
        kepala = bytearray()
        with open(b.path, "rb") as fh:
            for u, c, f, pos, uo in b.blok:
                if uo + u <= off:
                    continue
                if uo >= off + min(sz, 256) or len(kepala) >= 256:
                    break
                fh.seek(pos)
                isi = _dekompres_unity(fh.read(c), f & 0x3F, u)
                kepala += isi[max(off - uo, 0):min(off + sz - uo, u)]
        lt = unity_letak_target(bytes(kepala[:256]), sz)
        if lt and lt[1] in UNITY_TARGET_PC:
            tambal[off + lt[0]] = struct.pack(lt[2] + "i", UNITY_TARGET_ANDROID)
    if not tambal:
        return 0
    blok = []
    with open(b.path, "rb") as fh:
        for u, c, f, pos, uo in b.blok:
            kena = {o - uo: v for o, v in tambal.items() if uo <= o < uo + u}
            if not kena:
                blok.append((u, c, f, pos, None))
                continue
            fh.seek(pos)
            isi = bytearray(_dekompres_unity(fh.read(c), f & 0x3F, u))
            for k, v in kena.items():
                isi[k:k + len(v)] = v
            blok.append((u, u, f & ~0x3F, pos, bytes(isi)))
    info = bytearray(b.hash) + struct.pack(">i", len(blok))
    for u, c, f, _p, _d in blok:
        info += struct.pack(">IIH", u, c, f)
    info += struct.pack(">i", len(b.node))
    for off, sz, f, nama in b.node:
        info += struct.pack(">qqI", off, sz, f) + nama.encode("utf-8") + b"\0"
    flags = b.flags & ~0x3F & ~0x80
    kepala = bytearray(b"UnityFS\0" + struct.pack(">I", b.versi) + b.pemain.encode() + b"\0" + b.mesin.encode() + b"\0")
    posisi_ukuran = len(kepala)
    kepala += struct.pack(">qIII", 0, len(info), len(info), flags)
    if b.versi >= 7:
        kepala += b"\0" * ((-len(kepala)) % 16)
    kepala += info
    if flags & 0x200:
        kepala += b"\0" * ((-len(kepala)) % 16)
    total = len(kepala) + sum(c for _u, c, _f, _p, _d in blok)
    struct.pack_into(">q", kepala, posisi_ukuran, total)
    with open(tujuan, "wb") as out, open(b.path, "rb") as fh:
        out.write(kepala)
        for u, c, f, pos, isi in blok:
            if isi is None:
                fh.seek(pos)
                out.write(fh.read(c))
            else:
                out.write(isi)
    return len(tambal)


RUNTIME_AA = "{UnityEngine.AddressableAssets.Addressables.RuntimePath}"


def unity_katalog_android(teks, akar_game, folder_data):
    """catalog.json Addressables dari build PC -> (teks_baru, {nama_di_apk: path_sumber}, [catatan]) atau None.
    - ID bundle relatif (mis. DlcBundles\\StandaloneWindows64\\x.bundle, dimuat dari folder game di PC) ->
      {RuntimePath}/DlcBundles/StandaloneWindows64/x.bundle; berkasnya ikut ke assets/aa/.
    - Pemisah '\\' pada ID {RuntimePath} diganti '/'.
    - CRC bundle dinolkan (bundle diubah targetnya, jadi CRC lama tidak cocok)."""
    import base64
    try:
        kat = json.loads(teks)
        ids = list(kat["m_InternalIds"])
    except (ValueError, KeyError, TypeError):
        return None
    pref = kat.get("m_InternalIdPrefixes") or []
    if pref:
        def luaskan(s):
            m = re.match(r"(\d+)#(.*)$", s, re.S)
            return pref[int(m.group(1))] + m.group(2) if m and int(m.group(1)) < len(pref) else s
        ids = [luaskan(s) for s in ids]
        kat["m_InternalIdPrefixes"] = []
    salin, catatan = {}, []
    for i, s in enumerate(ids):
        if s.startswith(RUNTIME_AA) and "\\" in s:
            ids[i] = s.replace("\\", "/")
            continue
        if not s.lower().endswith(".bundle") or "{" in s or "://" in s or s.startswith(("/", "\\")) or re.match(r"[A-Za-z]:", s):
            continue
        rel = s.replace("\\", "/").lstrip("./")
        sumber = next((os.path.join(d, *rel.split("/")) for d in (akar_game, folder_data)
                       if os.path.isfile(os.path.join(d, *rel.split("/")))), None)
        if not sumber:
            catatan.append(f"bundle tidak ditemukan: {rel}")
            continue
        ids[i] = f"{RUNTIME_AA}/{rel}"
        salin["assets/aa/" + rel] = sumber
    kat["m_InternalIds"] = ids
    ex = kat.get("m_ExtraDataString")
    if ex:
        try:
            kat["m_ExtraDataString"] = base64.b64encode(_crc_nol(_crc_nol(base64.b64decode(ex)), True)).decode("ascii")
        except ValueError:
            catatan.append("data CRC katalog tidak terbaca")
    hasil = json.dumps(kat, ensure_ascii=False, separators=(",", ":"))
    return _crc_nol(hasil.encode("utf-8")).decode("utf-8"), salin, catatan


def dotnet_tambah_string(data, teks):
    """Pastikan `teks` ada di heap #Strings -> (data_baru, indeks). Bila belum ada, metadata disalin ke ujung section
    terakhir dengan #Strings yang diperpanjang (indeks lama tetap). ValueError bila tidak bisa."""
    pe = DotNetMeta(data)
    b = teks.encode("utf-8") + b"\0"
    h = pe.h_str
    i = h.find(b)
    while i != -1:
        if i == 0 or h[i - 1] == 0:
            return data, i
        i = h.find(b, i + 1)
    hp, so, ss = pe.stream["#Strings"]
    baru_idx = ss
    tambah = b + b"\0" * ((-(ss + len(b))) % 4)
    if not pe.heapsz & 1 and ss + len(tambah) >= 0x10000:
        raise ValueError("heap #Strings akan melebihi 64 KB")
    out = bytearray(data)
    md_lama = bytes(out[pe.md:pe.md + pe.md_size])
    md_baru = bytearray(md_lama) + md_lama[so:so + ss] + tambah
    struct.pack_into("<II", md_baru, hp - pe.md, len(md_lama), ss + len(tambah))
    md_baru += b"\0" * ((-len(md_baru)) % 4)
    sek = max(pe.sek, key=lambda s_: s_[3])
    so_h, va, vsize, rptr, rsize = sek
    akhir_data = rptr + max(rsize, 0)
    out = out[:akhir_data] + b"\0" * max(0, akhir_data - len(out))
    pos = akhir_data + ((-akhir_data) % 4)
    out += b"\0" * (pos - len(out))
    md_rva_baru = va + (pos - rptr)
    out += md_baru
    rsize_baru = len(out) - rptr
    rsize_baru += (-rsize_baru) % pe.file_align
    out += b"\0" * (rptr + rsize_baru - len(out))
    vsize_baru = max(vsize, len(md_baru) + (pos - rptr))
    struct.pack_into("<I", out, so_h + 8, vsize_baru)
    struct.pack_into("<I", out, so_h + 16, rsize_baru)
    ukuran_img = va + vsize_baru
    ukuran_img += (-ukuran_img) % pe.sek_align
    struct.pack_into("<I", out, pe.opt + 56, max(struct.unpack_from("<I", out, pe.opt + 56)[0], ukuran_img))
    struct.pack_into("<II", out, pe.md_rva_pos, md_rva_baru, len(md_baru))
    return bytes(out), baru_idx


def unity_datapath_ke_persistent(data):
    """Application.dataPath di Android = berkas APK (tidak bisa ditulis): game yang menyimpan ke dataPath/Save gagal
    (UnauthorizedAccessException). Rujukan get_dataPath() di assembly game diarahkan ke get_persistentDataPath()
    (tanda tangan sama: static string ()). -> (data_baru, jumlah rujukan diubah)."""
    try:
        m = DotNetMeta(data)
    except (ValueError, struct.error, IndexError):
        return data, 0
    rows = []
    for i, r in enumerate(m.tabel.get(0x0A, []), 1):
        try:
            tab, idx = m.kode("MemberRefParent", r[0])
            if (tab == 1 and m.s(r[1]) == "get_dataPath" and m.nama_tipe(1, idx) == ("UnityEngine", "Application")
                    and m.blob(r[2]) == b"\x00\x00\x0e"):
                rows.append(i)
        except (IndexError, ValueError, struct.error):
            continue
    if not rows:
        return data, 0
    try:
        data2, idx = dotnet_tambah_string(data, "get_persistentDataPath")
        m2 = DotNetMeta(data2)
    except (ValueError, struct.error, IndexError):
        return data, 0
    awal, n_baris, kol = m2.posisi_tabel[0x0A]
    lebar = kol[1]
    if lebar == 2 and idx >= 0x10000:
        return data, 0
    out = bytearray(data2)
    for i in rows:
        p = awal + n_baris * (i - 1) + kol[0]
        struct.pack_into("<H" if lebar == 2 else "<I", out, p, idx)
    try:
        m3 = DotNetMeta(bytes(out))
        if any(m3.s(m3.tabel[0x0A][i - 1][1]) != "get_persistentDataPath" for i in rows):
            return data, 0
    except (ValueError, struct.error, IndexError):
        return data, 0
    return bytes(out), len(rows)


def ikon_dari_exe(path):
    """Ikon utama aplikasi Windows (.exe) -> (bytes, '.png'|'.ico') atau None. Unity menulis ikon game (Player
    Settings) ke dalam .exe; ukuran terbesar dipilih (256 px biasanya PNG, ukuran lain BMP -> dibungkus .ico)."""
    try:
        with open(path, "rb") as f:
            d = f.read(64 * 1048576)
        if d[:2] != b"MZ":
            return None
        pe = struct.unpack_from("<I", d, 0x3C)[0]
        if d[pe:pe + 4] != b"PE\0\0":
            return None
        n_sek, opt_uk = struct.unpack_from("<H", d, pe + 6)[0], struct.unpack_from("<H", d, pe + 20)[0]
        opt = pe + 24
        magic = struct.unpack_from("<H", d, opt)[0]
        dd = opt + (96 if magic == 0x10B else 112 if magic == 0x20B else -1)
        if dd < opt:
            return None
        rsrc_rva = struct.unpack_from("<I", d, dd + 2 * 8)[0]
        if not rsrc_rva:
            return None
        sek = [struct.unpack_from("<IIII", d, opt + opt_uk + 40 * i + 8) for i in range(n_sek)]

        def off(rva):
            for vsize, va, rsize, rptr in sek:
                if va <= rva < va + max(vsize, rsize):
                    return rva - va + rptr
            raise ValueError("RVA di luar section")
        akar = off(rsrc_rva)

        def entri(o):
            n_nama, n_id = struct.unpack_from("<HH", d, o + 12)
            return [struct.unpack_from("<II", d, o + 16 + 8 * i) for i in range(n_nama + n_id)]

        def daun(o):
            """Turun sampai data pertama (bahasa apa pun) -> bytes."""
            for _ in range(3):
                if o & 0x80000000:
                    o = entri(akar + (o & 0x7FFFFFFF))[0][1]
                else:
                    break
            rva, uk = struct.unpack_from("<II", d, akar + o)
            p = off(rva)
            return d[p:p + uk]
        jenis = {}
        for nm, o in entri(akar):
            if not nm & 0x80000000 and nm in (3, 14) and o & 0x80000000:
                jenis[nm] = [(i, o2) for i, o2 in entri(akar + (o & 0x7FFFFFFF))]
        if 3 not in jenis or 14 not in jenis:
            return None
        ikon = {i: o2 for i, o2 in jenis[3] if not i & 0x80000000}
        grup = daun(jenis[14][0][1])
        n = struct.unpack_from("<H", grup, 4)[0]
        calon = []
        for k in range(n):
            w, h, cc, _r, planes, bits, uk, iid = struct.unpack_from("<BBBBHHIH", grup, 6 + 14 * k)
            if iid in ikon:
                calon.append(((w or 256) * (h or 256), bits, w, h, cc, planes, iid))
        if not calon:
            return None
        _l, bits, w, h, cc, planes, iid = max(calon)
        data = daun(ikon[iid])
        if data[:8] == b"\x89PNG\r\n\x1a\n":
            return data, ".png"
        ico = struct.pack("<HHH", 0, 1, 1) + struct.pack("<BBBBHHII", w, h, cc, 0, planes or 1, bits, len(data), 22) + data
        return ico, ".ico"
    except (OSError, ValueError, struct.error, IndexError):
        return None


def ikon_unity(data, folder):
    """Ikon game Unity PC -> path berkas gambar, atau None. Urutan: ikon di <Game>.exe (sama dengan ikon di PC),
    <Game>_Data/Resources/UnityPlayer.png, lalu icon.png di folder game."""
    akar = os.path.dirname(data) if data.endswith("_Data") else data
    exe = []
    if data.endswith("_Data"):
        exe.append(os.path.join(akar, os.path.basename(data)[:-5] + ".exe"))
    try:
        exe += sorted(os.path.join(akar, f) for f in os.listdir(akar)
                      if f.lower().endswith(".exe") and not f.lower().startswith(("unitycrashhandler", "unins")))
    except OSError:
        pass
    for p in dict.fromkeys(exe):
        if os.path.isfile(p):
            hasil = ikon_dari_exe(p)
            if hasil:
                tujuan = os.path.join(dir_cepat(os.path.join(DIR_APK_HASIL, "_sementara"), 1048576),
                                      "ikon_" + aman_nama(os.path.basename(akar)) + hasil[1])
                os.makedirs(os.path.dirname(tujuan), exist_ok=True)
                with open(tujuan, "wb") as f:
                    f.write(hasil[0])
                return tujuan
    p = os.path.join(data, "Resources", "UnityPlayer.png")
    if os.path.isfile(p) and os.path.getsize(p) > 100:
        return p
    return _ikon_dari_folder(data, folder)


def _il_jalan(d, mulai, panjang):
    """Instruksi IL satu badan method -> [(posisi, opcode, panjang_instruksi)]. ValueError bila tak terbaca pasti."""
    out, p, akhir = [], mulai, mulai + panjang
    while p < akhir:
        op = d[p]
        if op == 0xFE:
            n = _IL2.get(d[p + 1])
            if n is None:
                raise ValueError(f"opcode IL FE {d[p + 1]:02X} tidak dikenal")
            out.append((p, 0xFE00 | d[p + 1], 2 + n))
            p += 2 + n
            continue
        if op == 0x45:
            k = struct.unpack_from("<I", d, p + 1)[0]
            out.append((p, op, 5 + 4 * k))
            p += 5 + 4 * k
            continue
        n = _IL1.get(op)
        if n is None:
            raise ValueError(f"opcode IL {op:02X} tidak dikenal")
        out.append((p, op, 1 + n))
        p += 1 + n
    if p != akhir:
        raise ValueError("badan method tidak berakhir di batas instruksi")
    return out


def unity_lewati_quit_steam(data):
    """Game PC dengan Steamworks.NET (SteamManager) memanggil Application.Quit() bila steam_api tidak bisa dimuat,
    jadi di HP game langsung menutup diri. Panggilan Application.Quit() di dalam kelas bernama *Steam* diganti NOP
    (Quit(int) -> pop + NOP), selain itu tidak ada yang berubah (ukuran & offset tetap).
    -> (data_baru, ['Kelas.Method', ...]); data tidak berubah bila tidak ada yang cocok/terbaca."""
    try:
        m = DotNetMeta(data)
    except (ValueError, struct.error, IndexError):
        return data, []
    quit_tok = {}
    for i, r in enumerate(m.tabel.get(0x0A, []), 1):
        try:
            tab, idx = m.kode("MemberRefParent", r[0])
            if tab != 1 or m.s(r[1]) != "Quit" or m.nama_tipe(1, idx) != ("UnityEngine", "Application"):
                continue
            sig = m.blob(r[2])
        except (IndexError, ValueError, struct.error):
            continue
        if sig == b"\x00\x00\x01":
            quit_tok[0x0A000000 | i] = b"\x00" * 5                      # call Quit()      -> 5x nop
        elif sig == b"\x00\x01\x01\x08":
            quit_tok[0x0A000000 | i] = b"\x26" + b"\x00" * 4            # call Quit(int)   -> pop + 4x nop
    if not quit_tok:
        return data, []
    td, md = m.tabel.get(2, []), m.tabel.get(6, [])
    baru, diubah = bytearray(data), []
    for ti, r in enumerate(td, 1):
        ns, nm = m.nama_tipe(2, ti)
        if "steam" not in f"{ns}.{nm}".lower():
            continue
        awal = r[5]
        akhir = td[ti][5] if ti < len(td) else len(md) + 1
        for mi in range(awal, min(akhir, len(md) + 1)):
            rva, nama_m = md[mi - 1][0], m.s(md[mi - 1][3])
            if not rva or re.search(r"(?i)quit|exit", nama_m):
                continue
            try:
                o = m.off(rva)
                h = data[o]
                if h & 3 == 2:
                    mulai, panjang = o + 1, h >> 2
                elif h & 3 == 3:
                    mulai, panjang = o + (struct.unpack_from("<H", data, o)[0] >> 12) * 4, struct.unpack_from("<I", data, o + 4)[0]
                else:
                    continue
                ins = _il_jalan(data, mulai, panjang)
            except (ValueError, struct.error, IndexError):
                continue
            for p, op, n in ins:
                if op == 0x28 and n == 5:
                    tok = struct.unpack_from("<I", data, p + 1)[0]
                    if tok in quit_tok:
                        baru[p:p + 5] = quit_tok[tok]
                        diubah.append(f"{nm}.{nama_m}")
    return (bytes(baru), sorted(set(diubah))) if diubah else (data, [])


def _bundle_android(p, rel, sementara, ok, gagal):
    """Bundle UnityFS -> path versi bertarget Android (salinan di `sementara`), atau `p` bila tidak perlu/gagal."""
    try:
        os.makedirs(sementara, exist_ok=True)
        tujuan = os.path.join(sementara, f"{len(ok) + len(gagal):05d}_" + os.path.basename(p))
        if ufs_tambal_target(p, tujuan):
            ok.append(rel)
            return tujuan
    except (ValueError, OSError, struct.error, IndexError) as e:
        gagal.append(f"{rel} ({str(e)[:40]})")
    return p


def aksi_apk_unity(folder, opsi=None):
    """Unity Mono (PC) -> APK: data game (<Game>_Data) dipindah ke assets/bin/Data templat Unity versi sama.
    Berkas bawaan Unity (unity default resources, unity_builtin_extra) memakai versi Android dari templat."""
    opsi = opsi or {}
    lap = gerbang_porting(folder, "unity")
    if not lap:
        return False
    tpl = opsi.get("templat") or templat_unity_terpasang(lap["versi"])
    if not tpl and lap["versi"]:
        if opsi.get("unduh", True if opsi else tanya(f"Unduh templat Unity {lap['versi']}? (y/n)", "y").lower().startswith("y")):
            try:
                tpl = pasang_templat_unity(lap["versi"])
            except TemplatBelumAda as e:
                print(str(e))
            except (RuntimeError, OSError) as e:
                print(f"[!] {e}")
    if not tpl and not opsi:
        tpl = tanya("Atau tulis path APK templat buatanmu sendiri (Enter = batal)", "").strip()
    if not tpl or not os.path.isfile(tpl):
        if not lap["versi"]:
            print("Versi Unity game tidak terbaca: pilih APK templat buatanmu sendiri (proyek kosong, Mono, versi sama).")
        return False
    ok, pesan, tinfo = cek_templat_unity(tpl, lap["versi"])
    print(f"  Templat: {pesan}")
    if not ok:
        return False
    data = _unity_folder_data(folder)
    print(f"\n== BUAT APK (Unity {lap['versi']}) : {lap['nama']} ==")
    nama_app = _nama_app_porting(opsi, lap["nama"].replace("_", " "))
    paket = nama_paket_game(lap["nama"])
    with zipfile.ZipFile(tpl) as z:
        man = z.read("AndroidManifest.xml")
        pk_lama = next((s for s in axml_string(man) if re.fullmatch(r"[a-z][\w]*(\.[a-z][\w]*)+", s)), "")
    paket_asli = _axml_paket(man) or pk_lama
    man = axml_ganti_string(man, peta_ganti_paket(axml_string(man), paket_asli, paket))
    man = axml_atur_label(man, nama_app)
    if opsi.get("landscape", True):                # game PC selalu mendatar
        try:
            man = axml_atur_nilai(man, "com.unity3d.player.UnityPlayerActivity", AXML_ATTR_ORIENTASI, 6)  # sensorLandscape
        except (ValueError, struct.error, IndexError):
            pass
    pertahankan = {"unity default resources", "unity_builtin_extra"}
    with zipfile.ZipFile(tpl) as z:
        nama_tpl = set(z.namelist())
        managed_tpl = {os.path.basename(n) for n in nama_tpl if n.startswith("assets/bin/Data/Managed/") and n.endswith(".dll")}
        baca_tpl = lambda n: z.read(n).decode("utf-8", "replace") if n in nama_tpl else ""
        boot_tpl = baca_tpl("assets/bin/Data/boot.config")
        sa_tpl = baca_tpl("assets/bin/Data/ScriptingAssemblies.json")
        arsc = z.read("resources.arsc") if "resources.arsc" in nama_tpl else b""
    # UnityPlayer mencari string resource menurut nama dengan getPackageName(): nama paket tabel resource harus
    # ikut diganti, kalau tidak game tertutup saat dibuka (Resources$NotFoundException: String resource ID #0x0).
    # (Sama seperti porting Ren'Py.)
    ganti_lain = {}
    if arsc:
        try:
            ganti_lain["resources.arsc"] = arsc_ganti_paket(arsc, paket_asli, paket)
        except (ValueError, struct.error) as e:
            print(f"  [!] resources.arsc templat tidak bisa disesuaikan ({e}); paket di tabel: "
                  + (", ".join(nm_ for _i, nm_ in arsc_paket(arsc)) or "-"))
    tambah, dipakai, n, total = [], set(), 0, 0
    dari_tpl, khusus_pc, managed_apk, steam = [], [], set(managed_tpl), []
    boot_game = sa_game = None
    target_asal, bundle, bundle_gagal, simpan_dll = {}, [], [], []
    luar_aa, catatan_aa, katalog_aa = {}, [], []
    sementara_u = os.path.join(dir_cepat(os.path.join(DIR_APK_HASIL, "_sementara"), 64 * 1048576), "unity_bundle")
    shutil.rmtree(sementara_u, ignore_errors=True)
    for akar, ds, fs in os.walk(data):
        rel_akar = os.path.relpath(akar, data).replace(os.sep, "/")
        if rel_akar.split("/")[0] in ("Plugins", "MonoBleedingEdge", "Mono", "il2cpp_data", "UnitySubsystems"):
            ds[:] = []
            continue
        for f in fs:
            rel = f if rel_akar == "." else f"{rel_akar}/{f}"
            p = os.path.join(akar, f)
            if f in pertahankan or f.lower().endswith((".pdb", ".exe", ".dll.mdb")):
                continue
            if rel == "boot.config":
                boot_game = open(p, encoding="utf-8", errors="replace").read()
                continue
            if rel == "ScriptingAssemblies.json":
                sa_game = open(p, encoding="utf-8", errors="replace").read()
                continue
            nm = nama_apk_unity(rel)
            if rel_akar == "Managed" and f.lower().endswith(".dll"):
                # DLL mesin & pustaka sistem dibuat per platform: pakai versi Android templat. DLL paket & kode game dari game.
                if unity_dll_dari_templat(f, managed_tpl):
                    dari_tpl.append(f)
                    continue
                if unity_dll_khusus_pc(f, managed_tpl):
                    khusus_pc.append(f)
                    continue
                managed_apk.add(f)
                with open(p, "rb") as fh:
                    isi = fh.read()
                isi_baru = isi
                if opsi.get("steam_quit", True) and b"Steam" in isi and b"Quit" in isi:
                    isi_baru, ubah = unity_lewati_quit_steam(isi_baru)
                    steam += ubah
                if opsi.get("simpan_persistent", True) and b"get_dataPath" in isi:
                    isi_baru, k = unity_datapath_ke_persistent(isi_baru)
                    if k:
                        simpan_dll.append(f)
                if isi_baru is not isi and isi_baru != isi:
                    tambah.append(_entri_baru(nm, isi_baru, _metode_zip_apk(nm, 8), (33, 0)))
                    dipakai.add(nm)
                    n += 1
                    total += len(isi_baru)
                    continue
            if re.fullmatch(r"(?i)streamingassets/aa/catalog[^/]*\.json", rel):
                hasil_kat = unity_katalog_android(open(p, encoding="utf-8-sig", errors="replace").read(),
                                                  os.path.dirname(data) if data.endswith("_Data") else data, data)
                if hasil_kat:
                    teks_kat, salin, cat_kat = hasil_kat
                    tambah.append(_entri_baru(nm, teks_kat.encode("utf-8"), _metode_zip_apk(nm, 8), (33, 0)))
                    dipakai.add(nm)
                    n += 1
                    total += len(teks_kat)
                    luar_aa.update(salin)
                    catatan_aa.extend(cat_kat)
                    katalog_aa.append(rel)
                    continue
            if rel_akar != "Managed":
                try:
                    with open(p, "rb") as fh:
                        kepala = fh.read(256)
                except OSError:
                    kepala = b""
                if kepala[:8] == b"UnityFS\0":
                    pb = _bundle_android(p, rel, sementara_u, bundle, bundle_gagal)
                    if pb != p:
                        tambah.append(lambda nm=nm, pb=pb: _entri_dari_berkas(nm, pb, _metode_zip_apk(nm, 8)))
                        dipakai.add(nm)
                        n += 1
                        total += os.path.getsize(pb)
                        continue
                letak = unity_letak_target(kepala, os.path.getsize(p))
                if letak and letak[1] != UNITY_TARGET_ANDROID:
                    off_t, asal, en = letak
                    target_asal[asal] = target_asal.get(asal, 0) + 1
                    if asal in UNITY_TARGET_PC:
                        tb = {off_t: struct.pack(en + "i", UNITY_TARGET_ANDROID)}
                        if rel == "globalgamemanagers":
                            with open(p, "rb") as fh:
                                api = unity_tambal_api_grafis(fh.read())
                            if api:
                                tb.update(api)
                                print("  Daftar API grafis game diganti ke Android (OpenGL ES 3 / Vulkan).")
                            if opsi.get("landscape", True):
                                with open(p, "rb") as fh:
                                    tb.update(unity_tambal_orientasi(fh.read()))
                        tambah.append(lambda nm=nm, p=p, tb=tb: _entri_tambal(nm, p, _metode_zip_apk(nm, 8), tb))
                        dipakai.add(nm)
                        n += 1
                        total += os.path.getsize(p)
                        continue
            tambah.append(lambda nm=nm, p=p: _entri_dari_berkas(nm, p, _metode_zip_apk(nm, 8)))
            dipakai.add(nm)
            n += 1
            total += os.path.getsize(p)
    # bundle Addressables yang di PC dimuat dari folder game (di luar <Game>_Data), mis. DlcBundles/StandaloneWindows64
    for nm, p in sorted(luar_aa.items()):
        if nm in dipakai:
            continue
        pb = _bundle_android(p, nm[len("assets/aa/"):], sementara_u, bundle, bundle_gagal)
        tambah.append(lambda nm=nm, pb=pb: _entri_dari_berkas(nm, pb, _metode_zip_apk(nm, 8)))
        dipakai.add(nm)
        n += 1
        total += os.path.getsize(pb)
    if target_asal:
        print("  Target data game diubah ke Android: " + ", ".join(
            f"{v} berkas {UNITY_TARGET_PC.get(k, f'target {k} (tidak diubah)')}" for k, v in sorted(target_asal.items())))
    if bundle:
        print(f"  Target {len(bundle)} asset bundle diubah ke Android.")
    if bundle_gagal:
        print("  [!] Asset bundle tidak bisa disesuaikan (mungkin ditolak di HP): " + ", ".join(bundle_gagal[:4])
              + ("..." if len(bundle_gagal) > 4 else ""))
    if katalog_aa:
        print(f"  Katalog Addressables disesuaikan ({', '.join(katalog_aa[:2])}): {len(luar_aa)} bundle dari folder game ikut,"
              " CRC bundle dimatikan.")
        for c_ in catatan_aa[:5]:
            print("  [!] Addressables: " + c_)
    if simpan_dll:
        print("  Lokasi simpanan: Application.dataPath diarahkan ke folder data aplikasi (" + ", ".join(simpan_dll[:3]) + ").")
    if boot_game is not None or boot_tpl:
        boot, boot_buang = unity_gabung_boot_config(boot_game or "", boot_tpl)
        tambah.append(_entri_baru("assets/bin/Data/boot.config", boot.encode(), 8, (33, 0)))
        dipakai.add("assets/bin/Data/boot.config")
        if boot_buang:
            print("  boot.config: pengaturan khusus PC tidak dibawa (" + ", ".join(boot_buang[:6]) + ")")
    if sa_game is not None:
        sa = unity_gabung_scripting_assemblies(sa_game, sa_tpl, managed_apk)
        if sa is not None:
            tambah.append(_entri_baru("assets/bin/Data/ScriptingAssemblies.json", sa.encode(), 8, (33, 0)))
            dipakai.add("assets/bin/Data/ScriptingAssemblies.json")
        else:
            print("  [!] ScriptingAssemblies.json game tidak terbaca: dipakai apa adanya.")
            tambah.append(_entri_baru("assets/bin/Data/ScriptingAssemblies.json", sa_game.encode(), 8, (33, 0)))
            dipakai.add("assets/bin/Data/ScriptingAssemblies.json")

    def buang(nm):
        if nm in dipakai:
            return True
        if not nm.startswith("assets/bin/Data/") or nm.startswith("assets/bin/Data/Managed/"):
            return False
        return os.path.basename(nm) not in pertahankan     # data proyek kosong templat (level0, sharedassets0, ...)
    atur = {"engine": "UNITY", "versi_unity": lap["versi"], "nama": nama_app, "paket": paket, "versi_penerjemah": VERSI}
    tambah.append(_entri_baru("assets/oct_pembungkus.json", json.dumps(atur, ensure_ascii=False).encode(), 8, (33, 0)))
    if khusus_pc:
        print("  Modul mesin khusus PC tidak dibawa: " + ", ".join(khusus_pc[:5]) + ("..." if len(khusus_pc) > 5 else ""))
    if steam:
        print("  Steam: Application.Quit di " + ", ".join(steam[:4]) + " dilewati (game tidak menutup diri karena Steam tidak ada di HP).")
    ok = _rakit_apk_templat(tpl, man, nama_app, ikon_unity(data, folder), tambah, file_apk_porting(folder), buang=buang,
                            info_cetak=f"  {n} file game ({fmt_ukuran(total)}) · Unity {lap['versi']} · paket {paket}"
                            + (f" · {len(dari_tpl)} DLL mesin memakai versi Android" if dari_tpl else ""),
                            ganti_lain=ganti_lain)
    shutil.rmtree(sementara_u, ignore_errors=True)
    if ok:
        print("Uji di HP: bila layar hitam/pink, shader game tidak punya versi Android (lihat catatan pemeriksaan).")
    return ok


# ---------- Ren'Py: APK mandiri dari templat per versi (alur GitHub Actions templat-renpy) ----------
# Templat = APK proyek Ren'Py kosong yang dirakit RAPT (templat/bangun_renpy.sh). Isi game ada di
# assets/x-game/ (tiap nama berawalan "x-"); mesin (private.mp3, x-renpy/x-common) tetap dari templat.
# Ren'Py di Android hanya memuat .rpyc dari APK, jadi loader terjemahan NgertiGame ikut dikompilasi di templat.
URL_TEMPLAT_RENPY = "https://github.com/" + REPO_NGERTI + "/releases/download/templat-renpy/renpy-{v}.apk"
URL_RILIS_TEMPLAT_RENPY = "https://api.github.com/repos/" + REPO_NGERTI + "/releases/tags/templat-renpy"
URL_ALUR_TEMPLAT_RENPY = "https://github.com/" + REPO_NGERTI + "/actions/workflows/templat-renpy.yml"
_RENPY_SIMPAN = (".rpyc", ".rpymc", ".rpyb", ".rpa", ".ogv", ".avi", ".mpg", ".mkv", ".mp2", ".flac", ".avif")
_RENPY_BUANG_DIR = {"saves", "__pycache__"}
_RENPY_BUANG_EXT = (".exe", ".dll", ".pyd", ".bak", ".tmp", ".lnk")
_RENPY_DAFTAR_CACHE = {"t": 0.0, "v": None}


def _vt_renpy(v):
    return tuple(int(x) for x in re.findall(r"\d+", v or "")[:3])


def _versi_dari_private(data):
    """Versi Ren'Py dari assets/private.mp3 (tar berisi paket renpy/ yang sudah dikompilasi)."""
    import tarfile
    try:
        with tarfile.open(fileobj=io.BytesIO(data), mode="r:*") as t:
            for nm in ("renpy/vc_version.py", "renpy/vc_version.pyc", "renpy/vc_version.pyo"):
                try:
                    isi = t.extractfile(nm).read()
                except (KeyError, AttributeError):
                    continue
                m = re.search(rb"(\d+\.\d+\.\d+)\.\d{6,}", isi) or re.search(rb"version\s*=\s*u?['\"](\d+\.\d+\.\d+)", isi)
                if m:
                    return m.group(1).decode()
    except (tarfile.TarError, OSError, EOFError, zlib.error):
        pass
    return ""


def cek_templat_renpy(path, versi_game=""):
    """-> (ok, pesan, info). Templat sah: APK Ren'Py (private.mp3, x-renpy/x-common, librenpython.so) dengan
    versi utama (7.x/8.x) sama dengan game."""
    try:
        with zipfile.ZipFile(path) as z:
            nm = z.namelist()
            if "assets/private.mp3" not in nm or not any(n.startswith("assets/x-renpy/x-common/") for n in nm):
                return False, "bukan APK Ren'Py (assets/private.mp3 / x-renpy tidak ada)", {}
            abi = sorted({n.split("/")[1] for n in nm if n.startswith("lib/") and n.endswith("/librenpython.so")})
            if not abi:
                return False, "pustaka mesin Ren'Py (librenpython.so) tidak ada", {}
            v = ""
            if "assets/ngerti_templat.json" in nm:
                try:
                    v = json.loads(z.read("assets/ngerti_templat.json")).get("versi", "")
                except ValueError:
                    v = ""
            v = v or _versi_dari_private(z.read("assets/private.mp3"))
            loader = "assets/x-game/x-" + RPY_LOADER + "c" in nm
    except (zipfile.BadZipFile, OSError, KeyError) as e:
        return False, f"APK tidak terbaca ({e})", {}
    vg = _vt_renpy(versi_game)
    if vg and v and _vt_renpy(v)[:1] != vg[:1]:
        return False, f"templat Ren'Py {v} beda generasi dengan game {versi_game} (7.x = Python 2, 8.x = Python 3)", {"versi": v}
    return True, f"Ren'Py {v or '?'} · {', '.join(abi)}" + ("" if loader else " · tanpa loader terjemahan"), \
        {"versi": v, "abi": abi, "loader": loader}


def _dir_templat_renpy(versi):
    if not re.fullmatch(r"\d+\.\d+(\.\d+)?", versi or ""):
        raise ValueError(f"Versi Ren'Py tidak sah: {versi!r}")
    return os.path.join(DIR_PLUGIN, "renpy", versi)


def templat_renpy_terpasang(versi):
    try:
        d = _dir_templat_renpy(versi)
    except ValueError:
        return None
    p = os.path.join(d, "templat.apk")
    m = baca_json(os.path.join(d, "plugin.json")) if os.path.exists(os.path.join(d, "plugin.json")) else None
    return p if m and os.path.isfile(p) and os.path.getsize(p) == m.get("ukuran") else None


def daftar_templat_renpy():
    d = os.path.join(DIR_PLUGIN, "renpy")
    out = []
    if os.path.isdir(d):
        for v in sorted(os.listdir(d), key=_vt_renpy):
            p = os.path.join(d, v, "templat.apk")
            if os.path.isfile(p):
                out.append((v, os.path.getsize(p)))
    return out


def versi_templat_renpy_daring(segarkan=False):
    """Versi templat Ren'Py yang sudah diterbitkan di rilis templat-renpy (cache 1 jam). Tanpa internet: []."""
    c = _RENPY_DAFTAR_CACHE
    if not segarkan and c["v"] is not None and time.time() - c["t"] < 3600:
        return c["v"]
    out = []
    try:
        r = _http.get(URL_RILIS_TEMPLAT_RENPY, timeout=20, headers={"Accept": "application/vnd.github+json"})
        if r.status_code == 200:
            for a in r.json().get("assets", []):
                m = re.fullmatch(r"renpy-(\d+\.\d+(?:\.\d+)?)\.apk", a.get("name", ""))
                if m:
                    out.append(m.group(1))
    except Exception:
        return c["v"] or []
    c["t"], c["v"] = time.time(), sorted(set(out), key=_vt_renpy)
    return c["v"]


def pilih_templat_renpy(versi_game, tersedia):
    """Pilih versi templat untuk game: sama persis; bila tidak ada, versi terdekat yang LEBIH BARU dalam
    generasi yang sama (Ren'Py memuat .rpyc versi lama); terakhir versi terbaru yang lebih lama (bisa gagal).
    -> (versi atau None, catatan)."""
    vg = _vt_renpy(versi_game)
    if not vg:
        return None, "versi Ren'Py game tidak terbaca"
    sama = sorted((v for v in tersedia if _vt_renpy(v)[:1] == vg[:1]), key=_vt_renpy)
    if not sama:
        return None, f"belum ada templat Ren'Py {vg[0]}.x"
    for v in sama:
        if _vt_renpy(v) == vg or (len(vg) < 3 and _vt_renpy(v)[:len(vg)] == vg and v == sama[-1]):
            return v, ""
    if len(vg) < 3:
        return sama[-1], f"versi game hanya terbaca {versi_game}.x: memakai templat terbaru {sama[-1]}"
    baru = [v for v in sama if _vt_renpy(v) > vg]
    if baru:
        return baru[0], f"templat {versi_game} belum ada: memakai {baru[0]} (lebih baru, biasanya cocok)"
    return sama[-1], f"templat {versi_game} belum ada: memakai {sama[-1]} (LEBIH LAMA dari game, bisa gagal)"


def cara_templat_renpy(versi):
    return [f"Templat Ren'Py {versi} belum dibuat. Buat sekali lewat GitHub (±10 menit, gratis, tanpa akun Ren'Py):",
            f"  1. Buka {URL_ALUR_TEMPLAT_RENPY}",
            f"  2. Run workflow, isi versi: {versi}, lalu tunggu sampai selesai (centang hijau).",
            "  3. Kembali ke sini dan tekan Buat APK lagi: templat diunduh otomatis.",
            "  Atau mainkan lewat JoiPlay (plugin Ren'Py) tanpa membuat APK."]


def pasang_templat_renpy(versi, sumber=None):
    """Templat Ren'Py `versi`: diunduh dari rilis templat-renpy atau disalin dari `sumber`. -> path templat."""
    d = _dir_templat_renpy(versi)
    os.makedirs(d, exist_ok=True)
    tujuan = os.path.join(d, "templat.apk")
    tmp = tujuan + ".unduh"
    if sumber:
        shutil.copyfile(sumber, tmp)
    else:
        _unduh_templat_rilis(URL_TEMPLAT_RENPY.format(v=versi), tmp, f"Templat Ren'Py {versi}",
                             lambda: "\n".join(cara_templat_renpy(versi)))
    ok, pesan, info = cek_templat_renpy(tmp, versi)
    if ok and info.get("versi") and _vt_renpy(info["versi"]) != _vt_renpy(versi):
        ok, pesan = False, f"isi templat Ren'Py {info['versi']}, bukan {versi}"
    if not ok:
        os.remove(tmp)
        raise RuntimeError(f"Templat Ren'Py ditolak: {pesan}.")
    os.replace(tmp, tujuan)
    simpan_json(os.path.join(d, "plugin.json"), {"id": "renpy", "versi": versi, "berkas": "templat.apk",
                                                 "ukuran": os.path.getsize(tujuan), "sha256": _sha256_berkas(tujuan),
                                                 "loader": info.get("loader", False),
                                                 "dipasang": time.strftime("%Y-%m-%d %H:%M")})
    _PLUGIN_CACHE["data"] = None
    print(f"Templat Ren'Py {versi} terpasang ({fmt_ukuran(os.path.getsize(tujuan))}): {pesan}.")
    return tujuan


def arsc_ganti_paket(arsc, lama, baru):
    """Ganti nama paket di resources.arsc (ResTable_package.name, char16[128]). Wajib bila paket manifest
    diganti dan kode memanggil getIdentifier(nama, jenis, getPackageName()) (mis. Ren'Py membaca
    string private_version: tanpa ini mesin Python tidak pernah diekstrak). -> arsc baru (panjang sama)."""
    if len(baru) > 127:
        raise ValueError("nama paket terlalu panjang")
    b = bytearray(arsc)
    if struct.unpack_from("<H", b, 0)[0] != 0x0002:
        raise ValueError("resources.arsc tidak sah")
    pos = struct.unpack_from("<H", b, 2)[0]
    diganti = 0
    while pos + 8 <= len(b):
        t, _h, sz = struct.unpack_from("<HHI", b, pos)
        if sz < 8:
            break
        if t == 0x0200:
            nm = bytes(b[pos + 12:pos + 12 + 256]).decode("utf-16-le", "replace").split("\x00", 1)[0]
            if nm == lama:
                b[pos + 12:pos + 12 + 256] = baru.encode("utf-16-le").ljust(256, b"\x00")
                diganti += 1
        pos += sz
    if not diganti:
        raise ValueError(f"paket {lama} tidak ada di resources.arsc")
    return bytes(b)


def _nama_aset_renpy(rel):
    """game/x/y.png -> assets/x-game/x-x/x-y.png (aturan RAPT: tiap komponen diberi awalan x-)."""
    return "assets/x-game/" + "/".join("x-" + c for c in rel.split("/"))


def _ikon_renpy(root, game):
    for d, nama in ((game, "gui/window_icon.png"), (root, "icon.png"), (game, "icon.png"), (game, "gui/game_menu.png")):
        p = os.path.join(d, *nama.split("/")) if d else None
        if p and os.path.isfile(p):
            return p
    return None


def renpy_skrip_tanpa_rpyc(game):
    """.rpy tanpa .rpyc di sebelahnya (selain loader terjemahan): tidak dimuat Ren'Py di Android."""
    out = []
    for akar, ds, fs in os.walk(game):
        ds[:] = [d for d in ds if d.lower() not in _RENPY_BUANG_DIR and not d.startswith(".")]
        low = {f.lower() for f in fs}
        for f in fs:
            if f.lower().endswith(".rpy") and f.lower() + "c" not in low and f != RPY_LOADER:
                out.append(os.path.relpath(os.path.join(akar, f), game).replace(os.sep, "/"))
    return out


def aksi_apk_renpy(folder, opsi=None):
    """Ren'Py (PC) -> APK mandiri: isi folder game/ dipasang di assets/x-game/ templat Ren'Py generasi sama."""
    opsi = opsi or {}
    lap = gerbang_porting(folder, "renpy")
    if not lap:
        return False
    r = cek_root(os.path.abspath(folder))
    root = r[2] if r else folder
    game = ci(root, "game")
    if not game:
        print("Folder game/ Ren'Py tidak ditemukan.")
        return False
    tpl, catatan = opsi.get("templat"), ""
    if not tpl:
        lokal = [v for v, _u in daftar_templat_renpy()]
        v, catatan = pilih_templat_renpy(lap["versi"], lokal)
        if not v or _vt_renpy(v) != _vt_renpy(lap["versi"]):
            v2, c2 = pilih_templat_renpy(lap["versi"], sorted(set(lokal) | set(versi_templat_renpy_daring()), key=_vt_renpy))
            if v2:
                v, catatan = v2, c2
        if v:
            tpl = templat_renpy_terpasang(v)
            if not tpl and opsi.get("unduh", True if opsi else tanya(f"Unduh templat Ren'Py {v}? (y/n)", "y").lower().startswith("y")):
                try:
                    tpl = pasang_templat_renpy(v)
                except TemplatBelumAda as e:
                    print(str(e))
                except (RuntimeError, OSError) as e:
                    print(f"[!] {e}")
        elif lap["versi"]:
            print("\n".join(cara_templat_renpy(lap["versi"])))
    if not tpl and not opsi:
        tpl = tanya("Atau tulis path APK templat Ren'Py buatanmu sendiri (Enter = batal)", "").strip()
    if not tpl or not os.path.isfile(tpl):
        if not lap["versi"]:
            print("Versi Ren'Py game tidak terbaca: pilih APK templat sendiri (versi sama dengan game).")
        return False
    ok, pesan, tinfo = cek_templat_renpy(tpl, lap["versi"])
    print(f"  Templat: {pesan}")
    if catatan:
        print(f"  [Perhatian] {catatan}")
    if not ok:
        return False
    print(f"\n== BUAT APK (Ren'Py {tinfo.get('versi') or '?'}) : {lap['nama']} ==")
    nama_app = _nama_app_porting(opsi, lap["nama"].replace("_", " "))
    paket = nama_paket_game(lap["nama"])
    with zipfile.ZipFile(tpl) as z:
        man = z.read("AndroidManifest.xml")
        arsc = z.read("resources.arsc")
        konf_lama = z.read("assets/x-android.json") if "assets/x-android.json" in z.namelist() else b"{}"
    paket_asli = _axml_paket(man)
    man = axml_ganti_string(man, peta_ganti_paket(axml_string(man), paket_asli, paket))
    man = axml_atur_label(man, nama_app)
    ganti = {"resources.arsc": arsc_ganti_paket(arsc, paket_asli, paket)}
    try:
        konf = json.loads(konf_lama)
    except ValueError:
        konf = {}
    konf.update({"package": paket, "name": nama_app, "icon_name": nama_app})
    ganti["assets/x-android.json"] = json.dumps(konf, indent=4, sort_keys=True).encode()
    pakai_loader = os.path.isfile(os.path.join(game, RPY_LOADER)) and not os.path.isfile(os.path.join(game, RPY_LOADER + "c"))
    if pakai_loader and not tinfo.get("loader"):
        print("[!] Templat ini tidak membawa loader terjemahan terkompilasi: terjemahan tidak akan tampil di APK.")
    tanpa_rpyc = renpy_skrip_tanpa_rpyc(game)
    if tanpa_rpyc:
        print(f"  [Perhatian] {len(tanpa_rpyc)} skrip .rpy tanpa .rpyc tidak dimuat di Android (mis. {tanpa_rpyc[0]}). "
              "Jalankan game sekali di PC agar .rpyc dibuat.")
    presplash = next((p for p in (os.path.join(root, "android-presplash.jpg"), os.path.join(game, "android-presplash.jpg"))
                      if os.path.isfile(p)), None)
    if presplash:
        ganti["assets/android-presplash.jpg"] = _baca_byte(presplash)
    tambah, dipakai, n, total = [], set(), 0, 0
    for akar, ds, fs in os.walk(game):
        ds[:] = sorted(d for d in ds if d.lower() not in _RENPY_BUANG_DIR and not d.startswith("."))
        rel_akar = os.path.relpath(akar, game).replace(os.sep, "/")
        nama_f = {f.lower() for f in fs}
        for f in sorted(fs):
            low = f.lower()
            if f.startswith(".") or low.endswith(_RENPY_BUANG_EXT):
                continue
            if low.endswith(".rpy") and (low + "c" in nama_f or (rel_akar == "." and f == RPY_LOADER)):
                continue                    # Android hanya memuat .rpyc: sumbernya tidak perlu ikut
            rel = f if rel_akar == "." else f"{rel_akar}/{f}"
            nm = _nama_aset_renpy(rel)
            p = os.path.join(akar, f)
            metode = 0 if low.endswith(_RENPY_SIMPAN) else _metode_zip_apk(nm, 8)
            tambah.append(lambda nm=nm, p=p, m=metode: _entri_baru(nm, _baca_byte(p), m, (33, 0)))
            dipakai.add(nm)
            n += 1
            total += os.path.getsize(p)
    loader_tpl = _nama_aset_renpy(RPY_LOADER + "c")

    def buang(nm):
        if nm in dipakai:
            return True
        if nm == loader_tpl:
            return not pakai_loader        # loader .rpyc bawaan templat dipakai bila game diterjemahkan
        return nm.startswith("assets/x-game/") or nm.endswith(".keystore") or nm == "assets/ngerti_templat.json"
    atur = {"engine": "RENPY", "versi_renpy": tinfo.get("versi", ""), "nama": nama_app, "paket": paket, "versi_penerjemah": VERSI}
    tambah.append(_entri_baru("assets/oct_pembungkus.json", json.dumps(atur, ensure_ascii=False).encode(), 8, (33, 0)))
    ok = _rakit_apk_templat(tpl, man, nama_app, _ikon_renpy(root, game), tambah, file_apk_porting(folder), buang=buang,
                            ganti_lain=ganti,
                            info_cetak=f"  {n} file game ({fmt_ukuran(total)}) · Ren'Py {tinfo.get('versi') or '?'} · paket {paket}"
                            + (" · loader terjemahan" if pakai_loader else ""))
    if ok:
        print("Uji di HP: pembukaan pertama agak lama (mesin Ren'Py diekstrak sekali).")
    return ok


def _axml_paket(man):
    """Atribut package <manifest>."""
    daftar = _axml_pool(man)[4]
    pos = 8 + struct.unpack_from("<I", man, 12)[0]
    while pos + 8 <= len(man):
        t, h, sz = struct.unpack_from("<HHI", man, pos)
        if sz < 8:
            break
        if t == 0x0102:
            _ns, nm_i, a_awal, a_uk, n_attr = struct.unpack_from("<IIHHH", man, pos + h)
            if nm_i < len(daftar) and daftar[nm_i] == "manifest":
                for k in range(n_attr):
                    a = pos + h + a_awal + k * a_uk
                    an = struct.unpack_from("<I", man, a + 4)[0]
                    if an < len(daftar) and daftar[an] == "package":
                        v = struct.unpack_from("<I", man, a + 8)[0]
                        return daftar[v] if v < len(daftar) else ""
            break
        pos += sz
    return ""


def aksi_porting(folder, jalur=None, opsi=None):
    """Satu pintu porting: periksa -> jalur yang cocok -> bangun APK."""
    lap = periksa_porting(folder)
    cetak_laporan_porting(lap)
    if lap["putusan"] == "tidak":
        return False
    jalur = jalur or lap["jalur"]
    if jalur == "love":
        return aksi_apk_love(folder, opsi)
    if jalur == "godot":
        return aksi_apk_godot(folder, opsi)
    if jalur == "unity":
        return aksi_apk_unity(folder, opsi)
    if jalur == "renpy":
        return aksi_apk_renpy(folder, opsi)
    if jalur in ("web", "easyrpg"):
        pr = siapkan_game(folder)
        return (aksi_apk_web if jalur == "web" else aksi_apk_easyrpg)(pr, opsi)
    if jalur == "pemutar":
        print("Game ini dimainkan lewat aplikasi pemutar: " + ", ".join(x["nama"] for x in lap.get("pemutar_info", [])))
        return False
    return False


def menu_porting():
    """CLI: pilih folder game -> periksa -> buat APK."""
    while True:
        kand = [p for _, p in folder_teratas_game()]
        print("\n== PORTING KE ANDROID ==")
        for i, k in enumerate(kand, 1):
            print(f" {i:>2}. {os.path.basename(k)}")
        print("  L. Baca log error game hasil porting (diagnosis + penjelasan AI)")
        j = tanya("Nomor folder game | L log | 0 kembali", "0").strip()
        if j.lower() == "l":
            p = tanya("Path berkas log (mis. Download/NgertiGame/log_<paket>.txt)", "").strip().strip('"')
            if p and os.path.isfile(os.path.expanduser(p)):
                baca_log_porting(os.path.expanduser(p))
            elif p:
                print("[!] Berkas tidak ditemukan.")
            continue
        if not j.isdigit() or not 0 < int(j) <= len(kand):
            return
        f = kand[int(j) - 1]
        lap = periksa_porting(f)
        cetak_laporan_porting(lap)
        if lap["putusan"] != "tidak" and lap["jalur"] != "pemutar":
            if tanya("Buat APK sekarang? (y/n)", "y").lower().startswith("y"):
                try:
                    aksi_porting(f, lap["jalur"])
                except (RuntimeError, ValueError, OSError) as e:
                    print(f"[!] {e}")
