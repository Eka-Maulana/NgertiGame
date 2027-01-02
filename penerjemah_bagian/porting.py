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
GD_EKS_SUARA = (".oggvorbisstr", ".oggstr", ".mp3str", ".sample", ".ogg", ".wav", ".mp3", ".opus", ".flac")
_EKS_SUARA_LUAR = (".ogg", ".wav", ".mp3", ".opus", ".flac", ".m4a")


def gd_pck_porting(root):
    """Pilih PCK untuk Porting. -> (utama, tambahan, lain).
    utama = (path, Pck) yang berisi project.binary (data game); bila ada beberapa, yang tertanam di executable
    didahulukan (urutan muat mesin Godot), lalu yang namanya sama dengan executable.
    tambahan = [(path, Pck)] PCK lain tanpa project.binary dengan versi mayor sama: biasanya paket suara/musik/DLC
    yang dimuat skrip game lewat ProjectSettings.load_resource_pack() dari folder samping .exe. Di APK folder itu
    tidak ada, jadi isinya digabung ke assets/ (file tambahan menimpa file utama, sama seperti load_resource_pack).
    lain = [path] PCK berisi project.binary juga (salinan/versi lain) yang tidak dipakai."""
    semua = []
    for p in gd_cari_pck(root):
        try:
            semua.append((p, Pck(p)))
        except (ValueError, OSError, struct.error):
            continue
    if not semua:
        return None, [], []
    exe = {os.path.splitext(os.path.basename(p))[0].lower() for p, _ in semua if not p.lower().endswith(".pck")}

    def ada_pb(pk):
        return not pk.terenkripsi and ("project.binary" in pk.daftar() or "engine.cfb" in pk.daftar())

    calon = [x for x in semua if ada_pb(x[1])] or [x for x in semua if x[1].terenkripsi]
    if calon:
        calon.sort(key=lambda x: (x[0].lower().endswith(".pck"),
                                  os.path.splitext(os.path.basename(x[0]))[0].lower() not in exe))
        utama = calon[0]
    else:
        utama = semua[0]
    mj = utama[1].godot[0]
    tambahan = [x for x in semua if x is not utama and not x[1].terenkripsi and not ada_pb(x[1]) and x[1].godot[0] == mj]
    lain = [x[0] for x in semua if x is not utama and x not in tambahan]
    return utama, tambahan, lain


_EKS_BUKAN_DATA = (".exe", ".dll", ".pck", ".so", ".x86_64", ".x86_32", ".64", ".32", ".arm64", ".pdb", ".lib", ".exp",
                   ".url", ".lnk", ".md", ".pdf", ".log", ".sh", ".bat", ".cmd", ".desktop", ".app", ".dylib")
_NAMA_BUKAN_DATA = re.compile(r"^(readme|license|licence|copying|credits|changelog|eula|third.?party|steam_appid|"
                              r"unins\d*|override\.cfg)", re.I)


def gd_file_luar(root, batas=5000):
    """File data lepas di folder game (di luar .pck): suara, video, gambar, teks, dll. yang dibuka skrip game dari
    folder samping .exe. File mesin (.exe/.dll/.pck), dokumen (readme/license) dan override.cfg tidak dihitung. -> [rel]."""
    out = []
    for d, sub, files in os.walk(root):
        sub[:] = [x for x in sub if not x.startswith((".", "_"))]
        if os.path.relpath(d, root).count(os.sep) >= 3:
            sub[:] = []
        for f in files:
            low = f.lower()
            if low.endswith(_EKS_BUKAN_DATA) or _NAMA_BUKAN_DATA.match(low):
                continue
            out.append(os.path.relpath(os.path.join(d, f), root).replace(os.sep, "/"))
            if len(out) >= batas:
                return sorted(out)
    return sorted(out)


def gd_suara_luar(root, batas=2000):
    """File suara lepas di folder game (di luar .pck), misalnya folder music/ di samping .exe. -> [rel]."""
    return [r for r in gd_file_luar(root) if r.lower().endswith(_EKS_SUARA_LUAR)][:batas]


def gd_info_porting(root):
    """-> dict(versi (mj,mn,pt), pck, terenkripsi, mono, ekstensi[], steam)."""
    info = {"versi": None, "pck": None, "terenkripsi": False, "mono": False, "ekstensi": [], "steam": False,
            "lepas": gd_folder_lepas(root), "pck_tambahan": [], "pck_lain": [], "suara_pck": 0, "suara_luar": [],
            "file_luar": [], "override": None}
    utama, tambahan, lain = gd_pck_porting(root)
    if utama:
        pk = utama[1]
        info["versi"], info["pck"], info["terenkripsi"] = pk.godot, utama[0], pk.terenkripsi
        info["pck_tambahan"], info["pck_lain"] = [p for p, _ in tambahan], lain
        for _p, pk_ in [utama] + tambahan:
            for n in pk_.files:
                nl = n.lower()
                if nl.endswith((".gdextension", ".gdnlib", ".gdns")):
                    info["ekstensi"].append(Pck.rel(n))
                    if "steam" in nl:
                        info["steam"] = True
                if nl.endswith((".cs", ".csproj")) or "/.mono/" in nl:
                    info["mono"] = True
                if nl.endswith(GD_EKS_SUARA):
                    info["suara_pck"] += 1
    info["file_luar"] = gd_file_luar(root)
    info["suara_luar"] = [r for r in info["file_luar"] if r.lower().endswith(_EKS_SUARA_LUAR)]
    oc = os.path.join(root, "override.cfg")
    info["override"] = oc if os.path.isfile(oc) else None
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
    if gi["pck_tambahan"]:
        lap["info"].append("PCK tambahan ikut dikemas ke APK (suara/musik/DLC): " +
                           ", ".join(os.path.basename(p) for p in gi["pck_tambahan"][:4]) + ".")
    if gi["pck_lain"]:
        lap["peringatan"].append("PCK lain tidak dipakai (salinan data game atau terenkripsi): " +
                                 ", ".join(os.path.basename(p) for p in gi["pck_lain"][:4]) + ".")
    if gi["suara_luar"] and not gi["suara_pck"]:
        lap["peringatan"].append(f"Suara game ada di luar .pck ({len(gi['suara_luar'])} file, mis. {gi['suara_luar'][0]}) "
                                 "dan dimuat dari folder samping .exe: di APK suara bisa tidak terdengar.")
    lain_luar = [r for r in gi["file_luar"] if r not in gi["suara_luar"]]
    if lain_luar or (gi["suara_luar"] and gi["suara_pck"]):
        semua_luar = (gi["suara_luar"] if gi["suara_pck"] else []) + lain_luar
        lap["peringatan"].append(f"Ada {len(semua_luar)} file data di luar .pck (mis. {', '.join(semua_luar[:3])}): "
                                 "bila game membukanya dari folder samping .exe, file itu tidak ada di APK.")
    if gi["override"]:
        lap["info"].append("override.cfg (pengaturan tambahan di samping .exe) ikut dikemas ke APK.")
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


def _periksa_unity(lap, root):
    lap["versi"] = unity_versi(root)
    lap["alasan"].append("Porting game Unity tidak tersedia: shader DirectX dan plugin Windows game PC membuat hasilnya "
                         "tidak bisa diandalkan di HP (layar pink, tulisan hilang, crash). Terjemahkan versi APK/Android "
                         "game-nya bila ada, atau mainkan di PC.")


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
    -> laporan dict: putusan bisa/bersyarat/tidak, jalur (web/easyrpg/love/godot/renpy/pemutar), alasan, peringatan."""
    folder = os.path.abspath(folder)
    r = cek_root(folder)
    if not r and os.path.isfile(os.path.join(folder, APK_INFO)):
        r = cari_root_dalam(folder)
    terkemas = None
    if not r:
        terkemas = cari_kemasan(folder)
        r = paket_terbongkar(folder, terkemas) if terkemas else None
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
    belum_dibongkar = False
    if not r and terkemas:
        # game terkemas yang belum pernah dibongkar: engine dibaca dari daftar isi kemasan; kemasan dibongkar ke folder
        # kerja saat Buat APK (tanpa Ambil teks atau terjemahan dulu)
        e = intip_kemasan(*terkemas)
        if e:
            r, belum_dibongkar = (e[0], e[1], folder), True
    engine, varian, root = r if r else ("?", "", folder)
    nama_e = "LÖVE (Love2D)" if engine == "LOVE" else NAMA_MESIN.get(engine, engine if engine != "?" else "Tidak dikenali")
    lap = _laporan_porting(folder, engine, nama_e)
    if os.path.isfile(os.path.join(folder, APK_INFO)):
        lap["alasan"].append("Game ini berasal dari APK Android: pakai menu Buat APK hasil terjemahan.")
        return lap
    pindai = _pindai_ringan(root)
    lap["ukuran"] = pindai["ukuran"]
    try:
        if engine in MESIN_WEB and belum_dibongkar:
            lap["jalur"], lap["putusan"] = "web", "bisa"
            lap["kontrol"] = ("Gamepad virtual / layar sentuh / gamepad fisik" if engine in ("MV", "MZ")
                              else "Sentuh (ketuk = klik)")
            lap["info"].append(f"Game terkemas ({os.path.basename(terkemas[0])}): isinya dibongkar ke folder kerja saat "
                               "Buat APK, tanpa perlu Ambil teks atau terjemahan. File game asli tidak diubah.")
        elif engine in MESIN_WEB:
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
        elif engine == "UNREAL":
            lap["alasan"].append("Porting game Unreal Engine tidak tersedia: game Unreal PC adalah program Windows asli "
                                 "(kode mesin dan shader DirectX), tidak bisa dipindah ke Android.")
        elif engine == "?" and terkemas:
            lap["alasan"].append("Isi kemasan " + os.path.basename(terkemas[0]) + " bukan game RPG Maker MV/MZ atau "
                                 "TyranoScript yang dikenali.")
        elif engine == "?" and exe_enigma(folder):
            lap["alasan"].append(f"Seluruh isi game dibungkus di dalam {exe_enigma(folder)} (Enigma Virtual Box). "
                                 "Isinya tidak bisa dibaca tanpa membuka pembungkus itu, dan NgertiGame tidak membukanya. "
                                 "Porting butuh file game yang terpisah (mis. folder www atau data).")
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
                 "renpy": "APK Ren'Py (templat per versi)", "pemutar": "aplikasi pemutar"}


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
    lancar = mode_lancar(opsi)
    pad = _godot_pad_entri(pk, gi["versi"], opsi.get("tata_letak"), pad=opsi.get("pad", True), lancar=lancar)
    diganti = {e[0] for e in pad}
    # isi PCK utama lalu PCK tambahan (paket suara/DLC); file dari PCK tambahan menimpa yang sama namanya
    sumber = {}
    for pk_ in [pk] + [Pck(p) for p in gi.get("pck_tambahan", [])]:
        for rel, asli in pk_.daftar().items():
            if rel.startswith("/") or ".." in rel.split("/") or "assets/" + rel in diganti:
                continue
            sumber[rel] = (pk_, asli)
    tambah, n, total, n_suara = [], 0, 0, 0
    for rel, (pk_, asli) in sorted(sumber.items()):
        tambah.append(lambda nm="assets/" + rel, p_=pk_, a=asli: _entri_baru(nm, p_.baca(a), _metode_zip_apk(nm, 8), (33, 0)))
        n += 1
        total += pk_.files[asli][1]
        n_suara += rel.lower().endswith(GD_EKS_SUARA)
    if gi.get("override") and "override.cfg" not in sumber:
        with open(gi["override"], "rb") as f:
            tambah.append(_entri_baru("assets/override.cfg", f.read(), 8, (33, 0)))
        n += 1
        print("  override.cfg ikut dikemas.")
    for p in gi.get("pck_tambahan", []):
        print(f"  PCK tambahan ikut dikemas: {os.path.basename(p)}")
    luar = [r for r in gi.get("file_luar", []) if not (n_suara == 0 and r in gi.get("suara_luar", []))]
    if luar:
        print(f"  [i] {len(luar)} file data di luar .pck tidak ikut (mis. {', '.join(luar[:3])}); "
              "bila game membukanya dari folder samping .exe, file itu tidak ada di APK.")
    if not n_suara:
        print("  [!] Tidak ada file suara di data game (.pck)." +
              (f" Suara game ada di luar .pck ({len(gi['suara_luar'])} file, mis. {gi['suara_luar'][0]}),"
               " dimuat dari folder samping .exe: di APK suara bisa tidak terdengar." if gi.get("suara_luar") else ""))
    tambah.append(_entri_baru("assets/_cl_", _cl_godot(["--xr_mode_regular", "--use_immersive"]), 0, (33, 0)))
    atur = {"engine": "GODOT", "versi_godot": vt, "nama": nama_app, "paket": paket, "versi_penerjemah": VERSI, "lancar": lancar}
    tambah.append(_entri_baru("assets/oct_pembungkus.json", json.dumps(atur, ensure_ascii=False).encode(), 8, (33, 0)))
    tambah += pad
    ikon_src = _ikon_dari_folder(root)
    if not ikon_src and "icon.png" in pk.daftar():
        p_ikon = os.path.join(dir_cepat(os.path.join(DIR_APK_HASIL, "_sementara"), 0), aman_nama(lap["nama"]) + "_ikon.png")
        os.makedirs(os.path.dirname(p_ikon), exist_ok=True)
        with open(p_ikon, "wb") as f:
            f.write(pk.baca(pk.daftar()["icon.png"]))
        ikon_src = p_ikon
    ikon_src = ikon_atau_exe(ikon_src, folder, Proyek(folder).kerja)      # ikon .exe game PC bila tidak ada
    akhir = file_apk_porting(folder)
    ok = _rakit_apk_templat(tpl, man, nama_app, ikon_src, tambah, akhir,
                            buang=lambda nm: nm.startswith("assets/") and not nm.startswith("assets/dexopt/"),
                            info_cetak=f"  {n} file game ({fmt_ukuran(total)}, {n_suara} file suara) · Godot {vt} · paket {paket} · {orient}")
    if ok:
        print(f"Nama aplikasi: {nama_app}. Dijalankan oleh mesin Godot {vt} resmi (MIT).")
    return ok


# ---------- tombol layar untuk Godot (autoload tambahan, tanpa mengubah skrip game) ----------
def _godot_pad_entri(pk, versi, tata=None, pad=True, lancar="mati"):
    """Sisipkan autoload NgertiPad: project.binary ditambah satu entri autoload/NgertiPad -> res://ngerti_pad.gd.
    Tombol memicu aksi bawaan ui_* (dan aksi gerak umum) lewat Input.action_press, jadi tidak perlu tahu kode game.
    lancar: mode lancar (bagian lancar_apk) ikut dipasang sebagai autoload/NgertiLancar -> res://ngerti_lancar.gd."""
    d = pk.daftar()
    pasang = []                                          # [(nama autoload, nama file, isi)]
    if pad:
        pasang.append(("NgertiPad", "ngerti_pad.gd", (GD_PAD_4 if versi[0] >= 4 else GD_PAD_3).replace("__TATA__", json.dumps(rapikan_tata(tata)))))
    skrip = gd_skrip_lancar(versi[0], lancar)
    if skrip:
        pasang.append(("NgertiLancar", "ngerti_lancar.gd", skrip))
    if "project.binary" not in d or not pasang:
        return []
    try:
        pb = pk.baca(d["project.binary"])
        for nama, berkas, _isi in pasang:
            pb = godot_ecfg_tambah(pb, "autoload/" + nama, "*res://" + berkas, versi[0])
    except (ValueError, struct.error) as e:
        print(f"  [i] Tombol layar & mode lancar Godot dilewati: {e}")
        return []
    if skrip:
        print(f"  Mode lancar: {lancar} (beban gambar menyesuaikan HP)")
    return [_entri_baru("assets/project.binary", pb, 8, (33, 0))] + \
        [_entri_baru("assets/" + berkas, isi.encode("utf-8"), 8, (33, 0)) for _n, berkas, isi in pasang]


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

_GD_PAD_INTI = r'''var tata = __TATA__
var bawaan = __TATA__
var tombol = []
var sentuh = {}
var tampil = true
var ukuran_layar = Vector2.ZERO
var kanvas
var mode_atur = false
var pilih = -1
var seret = {}
var bar = Vector2(0.5, 0.0)
var jari_bar = -1
var geser_bar = Vector2.ZERO
var titik = Vector2(-1, -1)
var gulir = {}
var jeda_gulir = 0.0
var pilihan = []
const SIMPAN = "user://ngerti_pad.json"
const SEL = [["Ukuran -", "uk-"], ["Ukuran +", "uk+"], ["Jelas -", "tr-"], ["Jelas +", "tr+"], ["+ Tombol", "tambah"], ["Ganti fungsi", "ganti"], ["Hapus tombol", "hapus"], ["Reset", "reset"], ["Selesai", "selesai"]]

func _siapkan_tombol():
	pilihan = [["Mouse kiri", "mouse:1"], ["Mouse kanan", "mouse:2"], ["Mouse tengah", "mouse:3"], ["Gulir atas", "gulir:4"], ["Gulir bawah", "gulir:5"]]
	for a in InputMap.get_actions():
		var s = str(a)
		if not s.begins_with("ui_text") and not s.begins_with("ui_graph") and not s.begins_with("ui_filedialog") and not s.begins_with("ui_swap") and not s.begins_with("ui_colorpicker") and not s.begins_with("spatial_editor"):
			pilihan.append([s, "aksi:" + s])
	tombol = []
	for t in tata["tombol"]:
		_tambah_tombol(t)

func _tambah_tombol(t):
	var aksi = []
	var f = str(t.get("fungsi", ""))
	if f.begins_with("aksi:"):
		if InputMap.has_action(f.substr(5)):
			aksi.append(f.substr(5))
	elif not f.begins_with("mouse:") and not f.begins_with("gulir:"):
		for a in t.get("aksi", []):
			if InputMap.has_action(a):
				aksi.append(a)
	tombol.append({"t": t, "aksi": aksi, "fungsi": f, "tekan": false})

func _muat():
	var s = _baca_teks(SIMPAN)
	if s == "":
		return
	var d = _json_baca(s)
	if typeof(d) != TYPE_DICTIONARY:
		return
	tata["ukuran"] = clamp(float(d.get("ukuran", tata["ukuran"])), 0.06, 0.25)
	tata["transparan"] = clamp(float(d.get("transparan", tata["transparan"])), 0.1, 0.9)
	var b = d.get("bar", [])
	if typeof(b) == TYPE_ARRAY and b.size() == 2:
		bar = Vector2(clamp(float(b[0]), 0.0, 1.0), clamp(float(b[1]), 0.0, 1.0))
	var per_id = {}
	for t in tata["tombol"]:
		per_id[str(t["id"])] = t
	var baru = []
	for u in d.get("tombol", []):
		if typeof(u) != TYPE_DICTIONARY:
			continue
		var id = str(u.get("id", ""))
		var t
		if per_id.has(id):
			t = per_id[id].duplicate()
		elif id.begins_with("c") and str(u.get("fungsi", "")) != "":
			t = {"id": id, "label": str(u.get("label", "?")).substr(0, 4), "fungsi": str(u.get("fungsi", "")), "aksi": []}
		else:
			continue
		t["x"] = clamp(float(u.get("x", t.get("x", 0.5))), 0.0, 1.0)
		t["y"] = clamp(float(u.get("y", t.get("y", 0.5))), 0.0, 1.0)
		baru.append(t)
	if baru.size() > 0:
		tata["tombol"] = baru

func _simpan():
	var arr = []
	for b in tombol:
		var t = b["t"]
		var u = {"id": t["id"], "x": t["x"], "y": t["y"], "label": t["label"]}
		if b["fungsi"] != "":
			u["fungsi"] = b["fungsi"]
		arr.append(u)
	_tulis_teks(SIMPAN, _json_tulis({"ukuran": tata["ukuran"], "transparan": tata["transparan"], "bar": [bar.x, bar.y], "tombol": arr}))

func _process(d):
	var u = get_viewport().get_visible_rect().size
	if u != ukuran_layar:
		ukuran_layar = u
		_gambar_ulang()
	if gulir.size() > 0:
		jeda_gulir -= d
		if jeda_gulir <= 0.0:
			jeda_gulir = 0.15
			for k in gulir.keys():
				_klik_mouse(int(k), true)
				_klik_mouse(int(k), false)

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

func _tinggi_bar():
	return max(26.0, ukuran_layar.y * 0.055)

func _kotak_bar():
	var h = _tinggi_bar()
	var w = h * 6.5
	var x = clamp(bar.x * ukuran_layar.x - w * 0.5, 0.0, max(0.0, ukuran_layar.x - w))
	var y = clamp(bar.y * ukuran_layar.y, 0.0, max(0.0, ukuran_layar.y - h))
	return Rect2(x, y, w, h)

func _bagian_bar(p):
	var r = _kotak_bar()
	if not r.has_point(p):
		return ""
	var h = r.size.y
	if p.x < r.position.x + h:
		return "geser"
	if p.x < r.position.x + h * 3.5:
		return "atur"
	return "tampil"

func _kotak_sel(i):
	var w = min(ukuran_layar.x * 0.2, 260.0)
	var h = max(30.0, min(ukuran_layar.y * 0.085, 70.0))
	var x0 = ukuran_layar.x * 0.5 - w * 1.5
	var y0 = _kotak_bar().end.y + h * 0.9 + 6.0
	if y0 + h * 3.0 > ukuran_layar.y:
		y0 = max(0.0, ukuran_layar.y - h * 3.0)
	return Rect2(x0 + (i % 3) * w + 2.0, y0 + int(i / 3) * h + 2.0, w - 4.0, h - 4.0)

func _sel_kena(p):
	for i in range(SEL.size()):
		if _kotak_sel(i).has_point(p):
			return i
	return -1

func _klik_mouse(no, tekan):
	if titik.x < 0:
		titik = ukuran_layar * 0.5
	var ev = InputEventMouseButton.new()
	ev.button_index = no
	ev.pressed = tekan
	ev.position = titik
	ev.global_position = titik
	Input.parse_input_event(ev)

func _atur(i, tekan):
	if i < 0 or tombol[i]["tekan"] == tekan:
		return
	tombol[i]["tekan"] = tekan
	var f = tombol[i]["fungsi"]
	if f.begins_with("mouse:"):
		_klik_mouse(int(f.substr(6)), tekan)
	elif f.begins_with("gulir:"):
		if tekan:
			gulir[f.substr(6)] = true
			jeda_gulir = 0.0
		else:
			gulir.erase(f.substr(6))
	for a in tombol[i]["aksi"]:
		if tekan:
			Input.action_press(a)
		else:
			Input.action_release(a)
		var ev = InputEventAction.new()
		ev.action = a
		ev.pressed = tekan
		Input.parse_input_event(ev)
	_gambar_ulang()

func _lepas_semua():
	for i in range(tombol.size()):
		_atur(i, false)
	sentuh = {}

func _jalankan_sel(k):
	if k == "uk-" or k == "uk+":
		tata["ukuran"] = clamp(tata["ukuran"] + (0.01 if k == "uk+" else -0.01), 0.06, 0.25)
	elif k == "tr-" or k == "tr+":
		tata["transparan"] = clamp(tata["transparan"] + (0.05 if k == "tr+" else -0.05), 0.1, 0.9)
	elif k == "tambah":
		var n = 1
		var ada = true
		while ada:
			ada = false
			for b in tombol:
				if str(b["t"]["id"]) == "c" + str(n):
					ada = true
			if ada:
				n += 1
		var t = {"id": "c" + str(n), "label": "M1", "fungsi": "mouse:1", "aksi": [], "x": 0.5, "y": 0.5}
		_tambah_tombol(t)
		pilih = tombol.size() - 1
	elif k == "ganti":
		if pilih >= 0 and str(tombol[pilih]["t"]["id"]).begins_with("c"):
			var j = 0
			for q in range(pilihan.size()):
				if pilihan[q][1] == tombol[pilih]["fungsi"]:
					j = (q + 1) % pilihan.size()
			_pasang_fungsi(pilih, j)
	elif k == "hapus":
		if pilih >= 0 and str(tombol[pilih]["t"]["id"]).begins_with("c"):
			var sisa = []
			for q in range(tombol.size()):
				if q != pilih:
					sisa.append(tombol[q])
			tombol = sisa
			pilih = -1
	elif k == "reset":
		tata = bawaan.duplicate(true)
		bar = Vector2(0.5, 0.0)
		pilih = -1
		_siapkan_tombol()
	elif k == "selesai":
		mode_atur = false
		pilih = -1
	_simpan()
	_gambar_ulang()

func _pasang_fungsi(i, j):
	var nama = pilihan[j][0]
	var f = pilihan[j][1]
	var t = tombol[i]["t"]
	t["fungsi"] = f
	if f.begins_with("mouse:"):
		t["label"] = ["", "M1", "M2", "M3"][int(f.substr(6))]
	elif f.begins_with("gulir:"):
		t["label"] = "G+" if f.substr(6) == "4" else "G-"
	else:
		t["label"] = nama.substr(0, 4)
	tombol[i]["fungsi"] = f
	tombol[i]["aksi"] = [f.substr(5)] if f.begins_with("aksi:") else []

func _nama_fungsi(b):
	var f = b["fungsi"]
	for q in pilihan:
		if q[1] == f:
			return q[0]
	if b["aksi"].size() > 0:
		return str(b["aksi"][0])
	return "-"

func _sentuh_atur(e):
	if e is InputEventScreenTouch and e.pressed:
		var s = _sel_kena(e.position)
		if s >= 0:
			_jalankan_sel(SEL[s][1])
			return
		var bg = _bagian_bar(e.position)
		if bg == "atur":
			_jalankan_sel("selesai")
			return
		if bg == "geser":
			jari_bar = e.index
			geser_bar = e.position - _kotak_bar().position
			return
		var i = _kena(e.position)
		pilih = i
		if i >= 0:
			seret[e.index] = [i, e.position - _pusat(tombol[i]["t"])]
		_gambar_ulang()
	elif e is InputEventScreenDrag:
		if e.index == jari_bar:
			_pindah_bar(e.position)
		elif seret.has(e.index):
			var i = seret[e.index][0]
			if i < tombol.size():
				var p = e.position - seret[e.index][1]
				tombol[i]["t"]["x"] = clamp(p.x / max(1.0, ukuran_layar.x), 0.0, 1.0)
				tombol[i]["t"]["y"] = clamp(p.y / max(1.0, ukuran_layar.y), 0.0, 1.0)
				_gambar_ulang()
	elif e is InputEventScreenTouch and not e.pressed:
		if e.index == jari_bar:
			jari_bar = -1
			_simpan()
		if seret.has(e.index):
			seret.erase(e.index)
			_simpan()

func _pindah_bar(p):
	var r = _kotak_bar()
	var kiri = p - geser_bar
	bar = Vector2(clamp((kiri.x + r.size.x * 0.5) / max(1.0, ukuran_layar.x), 0.0, 1.0), clamp(kiri.y / max(1.0, ukuran_layar.y), 0.0, 1.0))
	_gambar_ulang()

func _input(e):
	if e is InputEventJoypadButton and tampil:
		tampil = false
		_lepas_semua()
		_gambar_ulang()
	if not (e is InputEventScreenTouch or e is InputEventScreenDrag):
		return
	if mode_atur:
		_sentuh_atur(e)
		_tandai()
		return
	if e is InputEventScreenTouch and e.pressed:
		var bg = _bagian_bar(e.position)
		if bg != "":
			if bg == "geser":
				jari_bar = e.index
				geser_bar = e.position - _kotak_bar().position
			elif bg == "atur":
				_lepas_semua()
				mode_atur = true
				tampil = true
				pilih = -1
			else:
				tampil = not tampil
				_lepas_semua()
			_gambar_ulang()
			_tandai()
			return
		if e.position.x < ukuran_layar.x * 0.08 and e.position.y < ukuran_layar.y * 0.1:
			tampil = not tampil
			_lepas_semua()
			_gambar_ulang()
			_tandai()
			return
	if e.index == jari_bar:
		if e is InputEventScreenDrag:
			_pindah_bar(e.position)
		elif not e.pressed:
			jari_bar = -1
			_simpan()
		_tandai()
		return
	if not tampil:
		return
	var lama = sentuh.get(e.index, -1)
	var i = _kena(e.position)
	if i < 0 and lama < 0:
		titik = e.position
	if e is InputEventScreenTouch and not e.pressed:
		_atur(lama, false)
		sentuh.erase(e.index)
		if lama >= 0:
			_tandai()
		return
	if i != lama:
		_atur(lama, false)
		_atur(i, true)
		if i >= 0:
			sentuh[e.index] = i
		else:
			sentuh.erase(e.index)
	if i >= 0 or lama >= 0:
		_tandai()

func _label(c, r, s, w):
	var k = r * 0.45
	if s == "▲":
		kanvas.draw_colored_polygon([c + Vector2(0, -k), c + Vector2(k, k * 0.7), c + Vector2(-k, k * 0.7)], w)
	elif s == "▼":
		kanvas.draw_colored_polygon([c + Vector2(0, k), c + Vector2(-k, -k * 0.7), c + Vector2(k, -k * 0.7)], w)
	elif s == "◀":
		kanvas.draw_colored_polygon([c + Vector2(-k, 0), c + Vector2(k * 0.7, -k), c + Vector2(k * 0.7, k)], w)
	elif s == "▶":
		kanvas.draw_colored_polygon([c + Vector2(k, 0), c + Vector2(-k * 0.7, k), c + Vector2(-k * 0.7, -k)], w)
	elif s == "≡":
		for j in range(3):
			kanvas.draw_rect(Rect2(c.x - k, c.y - k * 0.7 + j * k * 0.6, k * 2.0, k * 0.22), w)
	else:
		_teks(c + Vector2(-r * 0.22 * min(4, s.length()), r * 0.22), s, r * 0.6, w)

func _gambar():
	if ukuran_layar.y < 40:
		return
	var rb = _kotak_bar()
	var h = rb.size.y
	kanvas.draw_rect(rb, Color(0, 0, 0, 0.45))
	_teks(Vector2(rb.position.x + h * 0.25, rb.position.y + h * 0.72), "::", h * 0.5, Color(1, 1, 1, 0.8))
	_teks(Vector2(rb.position.x + h * 1.2, rb.position.y + h * 0.72), ("SELESAI" if mode_atur else "ATUR"), h * 0.45, Color(1, 1, 1, 0.9))
	_teks(Vector2(rb.position.x + h * 3.8, rb.position.y + h * 0.72), ("SEMBUNYI" if tampil else "TAMPIL"), h * 0.45, Color(1, 1, 1, 0.9))
	var r = _jari()
	if (tampil or mode_atur) and r >= 4:
		for i in range(tombol.size()):
			var b = tombol[i]
			var c = _pusat(b["t"])
			var a = 0.55 if b["tekan"] else tata["transparan"]
			if mode_atur:
				a = max(a, 0.5)
			kanvas.draw_circle(c, r, Color(1, 1, 1, a))
			if mode_atur and i == pilih:
				kanvas.draw_arc(c, r + 3.0, 0.0, 6.2832, 32, Color(1, 0.8, 0.1, 1), 3.0)
			_label(c, r, str(b["t"]["label"]), Color(0, 0, 0, 0.75))
	if mode_atur:
		var info = "Seret tombol untuk memindah. Ketuk tombol untuk memilih."
		if pilih >= 0 and pilih < tombol.size():
			info = "Dipilih: " + _nama_fungsi(tombol[pilih])
		var k0 = _kotak_sel(0)
		kanvas.draw_rect(Rect2(k0.position.x - 2.0, k0.position.y - k0.size.y * 0.9, k0.size.x * 3.0 + 4.0, k0.size.y * 0.9), Color(0, 0, 0, 0.75))
		_teks(Vector2(k0.position.x + 6.0, k0.position.y - k0.size.y * 0.3), info, k0.size.y * 0.36, Color(1, 1, 1, 1))
		for i in range(SEL.size()):
			var k = _kotak_sel(i)
			kanvas.draw_rect(k, Color(0.16, 0.16, 0.16, 0.92))
			_teks(Vector2(k.position.x + 8.0, k.position.y + k.size.y * 0.66), SEL[i][0], k.size.y * 0.42, Color(1, 1, 1, 1))
'''

_GD_PAD_V4 = r'''func _ready():
	layer = 128
	process_mode = Node.PROCESS_MODE_ALWAYS
	tampil = DisplayServer.is_touchscreen_available() and Input.get_connected_joypads().size() == 0
	kanvas = Control.new()
	kanvas.name = "Kanvas"
	kanvas.mouse_filter = Control.MOUSE_FILTER_IGNORE
	kanvas.set_anchors_preset(Control.PRESET_FULL_RECT)
	add_child(kanvas)
	kanvas.draw.connect(_gambar)
	_muat()
	_siapkan_tombol()

func _gambar_ulang():
	if kanvas:
		kanvas.queue_redraw()

func _tandai():
	get_viewport().set_input_as_handled()

func _teks(pos, s, ukuran, warna):
	kanvas.draw_string(ThemeDB.fallback_font, pos, s, HORIZONTAL_ALIGNMENT_LEFT, -1, max(8, int(ukuran)), warna)

func _baca_teks(p):
	if not FileAccess.file_exists(p):
		return ""
	var f = FileAccess.open(p, FileAccess.READ)
	if f == null:
		return ""
	return f.get_as_text()

func _tulis_teks(p, s):
	var f = FileAccess.open(p, FileAccess.WRITE)
	if f != null:
		f.store_string(s)

func _json_baca(s):
	return JSON.parse_string(s)

func _json_tulis(d):
	return JSON.stringify(d)
'''

_GD_PAD_V3 = r'''var huruf

func _ready():
	layer = 128
	pause_mode = Node.PAUSE_MODE_PROCESS
	tampil = OS.has_touchscreen_ui_hint() and Input.get_connected_joypads().size() == 0
	kanvas = Control.new()
	kanvas.mouse_filter = Control.MOUSE_FILTER_IGNORE
	kanvas.anchor_right = 1
	kanvas.anchor_bottom = 1
	add_child(kanvas)
	kanvas.connect("draw", self, "_gambar")
	huruf = kanvas.get_font("font")
	_muat()
	_siapkan_tombol()

func _gambar_ulang():
	if kanvas:
		kanvas.update()

func _tandai():
	get_tree().set_input_as_handled()

func _teks(pos, s, ukuran, warna):
	if huruf == null:
		return
	var sk = max(0.5, ukuran / max(1.0, huruf.get_height()))
	kanvas.draw_set_transform(pos, 0.0, Vector2(sk, sk))
	kanvas.draw_string(huruf, Vector2.ZERO, s, warna)
	kanvas.draw_set_transform(Vector2.ZERO, 0.0, Vector2(1, 1))

func _baca_teks(p):
	var f = File.new()
	if not f.file_exists(p):
		return ""
	if f.open(p, File.READ) != OK:
		return ""
	var s = f.get_as_text()
	f.close()
	return s

func _tulis_teks(p, s):
	var f = File.new()
	if f.open(p, File.WRITE) == OK:
		f.store_string(s)
		f.close()

func _json_baca(s):
	var r = JSON.parse(s)
	if r.error != OK:
		return null
	return r.result

func _json_tulis(d):
	return to_json(d)
'''

_GD_PAD_KEPALA = '''# NgertiGame: tombol layar sentuh + panel ATUR (disisipkan otomatis, tidak mengubah skrip game)
extends CanvasLayer
'''
GD_PAD_4 = _GD_PAD_KEPALA + _GD_PAD_INTI + "\n" + _GD_PAD_V4
GD_PAD_3 = _GD_PAD_KEPALA + _GD_PAD_INTI + "\n" + _GD_PAD_V3


# ---------- LÖVE ----------
LUA_PAD = r'''-- NgertiGame: tombol layar sentuh + panel ATUR untuk game LÖVE (disisipkan otomatis; game asli tidak diubah)
local tata = __TATA__
local bawaan = __TATA__
local pad = {tekan = {}, jari = {}, tampil = true, atur = false, pilih = nil, seret = {}, bar = {0.5, 0}, jari_bar = nil,
             geser_bar = {0, 0}, titik = nil, gulir = {}, jeda = 0, mouse = {}}
local tombol = {}
local SIMPAN = "ngerti_pad_atur.dat"   -- jangan .lua: folder simpan didahulukan saat require("ngerti_pad")
local SEL = {{"Ukuran -", "uk-"}, {"Ukuran +", "uk+"}, {"Jelas -", "tr-"}, {"Jelas +", "tr+"}, {"+ Tombol", "tambah"},
             {"Ganti fungsi", "ganti"}, {"Hapus tombol", "hapus"}, {"Reset", "reset"}, {"Selesai", "selesai"}}
local PILIHAN = {{"Mouse kiri", "mouse:1", "M1"}, {"Mouse kanan", "mouse:2", "M2"}, {"Mouse tengah", "mouse:3", "M3"},
                 {"Gulir atas", "gulir:1", "G+"}, {"Gulir bawah", "gulir:-1", "G-"}}
for _, k in ipairs({"space", "return", "escape", "z", "x", "c", "v", "a", "s", "d", "w", "q", "e", "r", "f",
                    "lshift", "lctrl", "lalt", "tab", "backspace", "up", "down", "left", "right", "1", "2", "3", "4", "5",
                    "p", "m", "i"}) do
  PILIHAN[#PILIHAN + 1] = {"Tombol " .. k, "kunci:" .. k, (#k <= 3 and k or k:sub(1, 3))}
end

local function salin(t)
  if type(t) ~= "table" then return t end
  local o = {}
  for k, v in pairs(t) do o[k] = salin(v) end
  return o
end

local function batas(v, a, b, c)
  v = tonumber(v)
  if not v or v ~= v then return c end
  return math.min(b, math.max(a, v))
end

local function siapkan()
  tombol = {}
  for _, t in ipairs(tata.tombol) do
    if t.fungsi == nil then t.fungsi = "kunci:" .. t.kunci end
    tombol[#tombol + 1] = t
  end
end

local function serial(x)
  if type(x) == "table" then
    local o = {}
    for k, v in pairs(x) do o[#o + 1] = "[" .. serial(k) .. "]=" .. serial(v) end
    return "{" .. table.concat(o, ",") .. "}"
  elseif type(x) == "string" then
    return string.format("%q", x)
  end
  return tostring(x)
end

local function simpan()
  local arr = {}
  for _, t in ipairs(tombol) do arr[#arr + 1] = {id = t.id, x = t.x, y = t.y, label = t.label, fungsi = t.fungsi} end
  pcall(love.filesystem.write, SIMPAN, "return " .. serial({ukuran = tata.ukuran, transparan = tata.transparan,
                                                            bar = pad.bar, tombol = arr}))
end

local function muat()
  local ok, f = pcall(love.filesystem.load, SIMPAN)
  if not ok or not f then return end
  local ok2, d = pcall(setfenv and setfenv(f, {}) or f)
  if not ok2 or type(d) ~= "table" then return end
  tata.ukuran = batas(d.ukuran, 0.06, 0.25, tata.ukuran)
  tata.transparan = batas(d.transparan, 0.1, 0.9, tata.transparan)
  if type(d.bar) == "table" then pad.bar = {batas(d.bar[1], 0, 1, 0.5), batas(d.bar[2], 0, 1, 0)} end
  local per_id = {}
  for _, t in ipairs(tata.tombol) do per_id[t.id] = t end
  local baru = {}
  for _, u in ipairs(type(d.tombol) == "table" and d.tombol or {}) do
    if type(u) == "table" and type(u.id) == "string" then
      local t
      if per_id[u.id] then
        t = salin(per_id[u.id])
      elseif u.id:sub(1, 1) == "c" and type(u.fungsi) == "string" then
        t = {id = u.id, label = tostring(u.label or "?"):sub(1, 4), fungsi = u.fungsi}
      end
      if t then
        t.x, t.y = batas(u.x, 0, 1, t.x or 0.5), batas(u.y, 0, 1, t.y or 0.5)
        baru[#baru + 1] = t
      end
    end
  end
  if #baru > 0 then tata.tombol = baru end
end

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

local function kotak_bar()
  local w, h = love.graphics.getDimensions()
  local bh = math.max(26, h * 0.055)
  local bw = bh * 6.5
  local x = math.min(math.max(pad.bar[1] * w - bw * 0.5, 0), math.max(0, w - bw))
  local y = math.min(math.max(pad.bar[2] * h, 0), math.max(0, h - bh))
  return x, y, bw, bh
end

local function bagian_bar(px, py)
  local x, y, bw, bh = kotak_bar()
  if px < x or py < y or px > x + bw or py > y + bh then return nil end
  if px < x + bh then return "geser" end
  if px < x + bh * 3.5 then return "atur" end
  return "tampil"
end

local function kotak_sel(i)
  local w, h = love.graphics.getDimensions()
  local cw = math.min(w * 0.2, 260)
  local ch = math.max(30, math.min(h * 0.085, 70))
  local _, by, _, bh = kotak_bar()
  local y0 = by + bh + ch * 0.9 + 6
  if y0 + ch * 3 > h then y0 = math.max(0, h - ch * 3) end
  local x0 = w * 0.5 - cw * 1.5
  local k = i - 1
  return x0 + (k % 3) * cw + 2, y0 + math.floor(k / 3) * ch + 2, cw - 4, ch - 4
end

local function sel_kena(px, py)
  for i = 1, #SEL do
    local x, y, cw, ch = kotak_sel(i)
    if px >= x and py >= y and px <= x + cw and py <= y + ch then return i end
  end
end

local function di_sudut(x, y)
  local w, h = love.graphics.getDimensions()
  return x < w * 0.08 and y < h * 0.1
end

local function mouse(no, nyala)
  local w, h = love.graphics.getDimensions()
  local x, y = (pad.titik or {w * 0.5, h * 0.5})[1], (pad.titik or {w * 0.5, h * 0.5})[2]
  pad.mouse[no] = nyala or nil
  love.event.push(nyala and "mousepressed" or "mousereleased", x, y, no, false, 1)
end

local function atur(i, nyala)
  if not i or not tombol[i] then return end
  local t = tombol[i]
  if (pad.tekan[i] or false) == nyala then return end
  pad.tekan[i] = nyala or nil
  local f = t.fungsi or ""
  if f:sub(1, 6) == "mouse:" then
    mouse(tonumber(f:sub(7)) or 1, nyala)
  elseif f:sub(1, 6) == "gulir:" then
    pad.gulir[i] = nyala and (tonumber(f:sub(7)) or 1) or nil
    pad.jeda = 0
  else
    local k = f:sub(7)
    love.event.push(nyala and "keypressed" or "keyreleased", k, k, false)
  end
end

local function kunci_ditekan(k)
  for i, t in ipairs(tombol) do
    if pad.tekan[i] and t.fungsi == "kunci:" .. k then return true end
  end
end

local asliIsDown = love.keyboard.isDown
love.keyboard.isDown = function(...)
  for _, k in ipairs({...}) do if kunci_ditekan(k) then return true end end
  return asliIsDown(...)
end
local asliScan = love.keyboard.isScancodeDown
love.keyboard.isScancodeDown = function(...)
  for _, k in ipairs({...}) do if kunci_ditekan(k) then return true end end
  return asliScan(...)
end
local asliMouse = love.mouse.isDown
love.mouse.isDown = function(...)
  for _, b in ipairs({...}) do if pad.mouse[b] then return true end end
  return asliMouse(...)
end

local function lepas_semua()
  for i in pairs(pad.tekan) do atur(i, false) end
  pad.jari = {}
end

local function nama_fungsi(t)
  for _, q in ipairs(PILIHAN) do if q[2] == t.fungsi then return q[1] end end
  return t.fungsi or "-"
end

local function jalankan(k)
  if k == "uk-" or k == "uk+" then
    tata.ukuran = batas(tata.ukuran + (k == "uk+" and 0.01 or -0.01), 0.06, 0.25, tata.ukuran)
  elseif k == "tr-" or k == "tr+" then
    tata.transparan = batas(tata.transparan + (k == "tr+" and 0.05 or -0.05), 0.1, 0.9, tata.transparan)
  elseif k == "tambah" then
    local n, ada = 1, true
    while ada do
      ada = false
      for _, t in ipairs(tombol) do if t.id == "c" .. n then ada = true end end
      if ada then n = n + 1 end
    end
    tombol[#tombol + 1] = {id = "c" .. n, label = "M1", fungsi = "mouse:1", x = 0.5, y = 0.5}
    tata.tombol = tombol
    pad.pilih = #tombol
  elseif k == "ganti" then
    local t = pad.pilih and tombol[pad.pilih]
    if t and t.id:sub(1, 1) == "c" then
      local j = 1
      for q, p in ipairs(PILIHAN) do if p[2] == t.fungsi then j = q % #PILIHAN + 1 end end
      t.fungsi, t.label = PILIHAN[j][2], PILIHAN[j][3]
    end
  elseif k == "hapus" then
    local t = pad.pilih and tombol[pad.pilih]
    if t and t.id:sub(1, 1) == "c" then
      table.remove(tombol, pad.pilih)
      tata.tombol = tombol
      pad.pilih = nil
    end
  elseif k == "reset" then
    tata = salin(bawaan)
    pad.bar = {0.5, 0}
    pad.pilih = nil
    siapkan()
  elseif k == "selesai" then
    pad.atur = false
    pad.pilih = nil
  end
  simpan()
end

local function pindah_bar(x, y)
  local w, h = love.graphics.getDimensions()
  local _, _, bw = kotak_bar()
  local kx, ky = x - pad.geser_bar[1], y - pad.geser_bar[2]
  pad.bar = {batas((kx + bw * 0.5) / w, 0, 1, 0.5), batas(ky / h, 0, 1, 0)}
end

local function bungkus(nama, f)
  local asli = love.handlers[nama]
  love.handlers[nama] = function(...)
    if f(...) then return end
    if asli then return asli(...) end
  end
end

bungkus("touchpressed", function(id, x, y)
  if pad.atur then
    local s = sel_kena(x, y)
    if s then jalankan(SEL[s][2]); return true end
    local b = bagian_bar(x, y)
    if b == "atur" then jalankan("selesai"); return true end
    if b == "geser" then
      local bx, by = kotak_bar()
      pad.jari_bar, pad.geser_bar = id, {x - bx, y - by}
      return true
    end
    local i = kena(x, y)
    pad.pilih = i
    if i then
      local w, h = love.graphics.getDimensions()
      pad.seret[id] = {i, x - tombol[i].x * w, y - tombol[i].y * h}
    end
    return true
  end
  local b = bagian_bar(x, y)
  if b == "geser" then
    local bx, by = kotak_bar()
    pad.jari_bar, pad.geser_bar = id, {x - bx, y - by}
    return true
  elseif b == "atur" then
    lepas_semua(); pad.atur, pad.tampil, pad.pilih = true, true, nil
    return true
  elseif b == "tampil" then
    pad.tampil = not pad.tampil; lepas_semua()
    return true
  end
  if di_sudut(x, y) then pad.tampil = not pad.tampil; lepas_semua(); return true end
  if not pad.tampil then return false end
  local i = kena(x, y)
  if i then pad.jari[id] = i; atur(i, true); return true end
  pad.titik = {x, y}
end)
bungkus("touchmoved", function(id, x, y)
  if id == pad.jari_bar then pindah_bar(x, y); return true end
  if pad.atur then
    local s = pad.seret[id]
    if s and tombol[s[1]] then
      local w, h = love.graphics.getDimensions()
      tombol[s[1]].x = batas((x - s[2]) / w, 0, 1, 0.5)
      tombol[s[1]].y = batas((y - s[3]) / h, 0, 1, 0.5)
    end
    return true
  end
  local lama = pad.jari[id]
  if not lama or not pad.tampil then pad.titik = {x, y}; return false end
  local i = kena(x, y)
  if i ~= lama then atur(lama, false); if i then atur(i, true) end; pad.jari[id] = i end
  return true
end)
bungkus("touchreleased", function(id, x, y)
  if id == pad.jari_bar then pad.jari_bar = nil; simpan(); return true end
  if pad.atur then
    if pad.seret[id] then pad.seret[id] = nil; simpan() end
    return true
  end
  local lama = pad.jari[id]
  if not lama then return false end
  atur(lama, false); pad.jari[id] = nil
  return true
end)
local function telan_mouse(x, y, b, istouch)
  return istouch and (pad.atur or bagian_bar(x, y) ~= nil or di_sudut(x, y) or (pad.tampil and kena(x, y) ~= nil))
end
bungkus("mousepressed", telan_mouse)
bungkus("mousereleased", telan_mouse)
bungkus("joystickadded", function() pad.tampil = false; lepas_semua() end)

local asliTimer = love.timer.step
love.timer.step = function(...)
  local dt = asliTimer(...)
  if next(pad.gulir) then
    pad.jeda = pad.jeda - (dt or 0)
    if pad.jeda <= 0 then
      pad.jeda = 0.15
      for _, arah in pairs(pad.gulir) do love.event.push("wheelmoved", 0, arah) end
    end
  end
  return dt
end

local huruf = {}
local function tulis(s, x, y, ukur)
  ukur = math.max(8, math.floor(ukur))
  if not huruf[ukur] then huruf[ukur] = love.graphics.newFont(ukur) end
  love.graphics.setFont(huruf[ukur])
  love.graphics.print(s, x, y)
end

local function label(s, cx, cy, r)
  local k = r * 0.45
  if s == "▲" then love.graphics.polygon("fill", cx, cy - k, cx + k, cy + k * 0.7, cx - k, cy + k * 0.7)
  elseif s == "▼" then love.graphics.polygon("fill", cx, cy + k, cx - k, cy - k * 0.7, cx + k, cy - k * 0.7)
  elseif s == "◀" then love.graphics.polygon("fill", cx - k, cy, cx + k * 0.7, cy - k, cx + k * 0.7, cy + k)
  elseif s == "▶" then love.graphics.polygon("fill", cx + k, cy, cx - k * 0.7, cy + k, cx - k * 0.7, cy - k)
  elseif s == "≡" then
    for j = 0, 2 do love.graphics.rectangle("fill", cx - k, cy - k * 0.7 + j * k * 0.6, k * 2, k * 0.22) end
  else
    local ukur = math.max(8, math.floor(r * 0.6))
    if not huruf[ukur] then huruf[ukur] = love.graphics.newFont(ukur) end
    love.graphics.setFont(huruf[ukur])
    love.graphics.printf(s, cx - r, cy - huruf[ukur]:getHeight() * 0.5, r * 2, "center")
  end
end

local asliPresent = love.graphics.present
love.graphics.present = function(...)
  if love.graphics.isActive() then
    love.graphics.push("all")
    love.graphics.origin()
    love.graphics.setCanvas()
    love.graphics.setShader()
    love.graphics.setScissor()
    local w, h, r = ukuran()
    local bx, by, bw, bh = kotak_bar()
    love.graphics.setColor(0, 0, 0, 0.45)
    love.graphics.rectangle("fill", bx, by, bw, bh)
    love.graphics.setColor(1, 1, 1, 0.9)
    tulis("::", bx + bh * 0.25, by + bh * 0.2, bh * 0.5)
    tulis(pad.atur and "SELESAI" or "ATUR", bx + bh * 1.2, by + bh * 0.25, bh * 0.45)
    tulis(pad.tampil and "SEMBUNYI" or "TAMPIL", bx + bh * 3.8, by + bh * 0.25, bh * 0.45)
    if pad.tampil or pad.atur then
      for i, t in ipairs(tombol) do
        local a = pad.tekan[i] and 0.55 or tata.transparan
        if pad.atur then a = math.max(a, 0.5) end
        love.graphics.setColor(1, 1, 1, a)
        love.graphics.circle("fill", t.x * w, t.y * h, r)
        if pad.atur and pad.pilih == i then
          love.graphics.setColor(1, 0.8, 0.1, 1)
          love.graphics.setLineWidth(3)
          love.graphics.circle("line", t.x * w, t.y * h, r + 3)
        end
        love.graphics.setColor(0, 0, 0, 0.75)
        label(t.label or "?", t.x * w, t.y * h, r)
      end
    end
    if pad.atur then
      local x0, y0, cw, ch = kotak_sel(1)
      love.graphics.setColor(0, 0, 0, 0.75)
      love.graphics.rectangle("fill", x0 - 2, y0 - ch * 0.9, cw * 3 + 4, ch * 0.9)
      love.graphics.setColor(1, 1, 1, 1)
      local info = "Seret tombol untuk memindah. Ketuk tombol untuk memilih."
      local t = pad.pilih and tombol[pad.pilih]
      if t then info = "Dipilih: " .. nama_fungsi(t) end
      tulis(info, x0 + 6, y0 - ch * 0.75, ch * 0.36)
      for i, s in ipairs(SEL) do
        local x, y, sw, sh = kotak_sel(i)
        love.graphics.setColor(0.16, 0.16, 0.16, 0.92)
        love.graphics.rectangle("fill", x, y, sw, sh)
        love.graphics.setColor(1, 1, 1, 1)
        tulis(s[1], x + 8, y + sh * 0.25, sh * 0.42)
      end
    end
    love.graphics.pop()
  end
  return asliPresent(...)
end

muat()
siapkan()
pad.uji = {jalankan = jalankan, atur = atur, tombol = function() return tombol end, tata = function() return tata end,
           kotak_bar = kotak_bar, kotak_sel = kotak_sel, kena = kena, simpan = simpan, muat = muat}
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
if love.filesystem.getInfo("ngerti_lancar.lua") then require("ngerti_lancar").pasang() end
local f = assert(love.filesystem.load("ngerti_main_asli.lua"))
return f(...)
'''


def buat_game_love(src, tujuan, pad=True, tata=None, lancar="mati"):
    """Kemas game LÖVE (folder / .love / exe fused) jadi game.love siap Android (+ tombol layar, mode lancar)."""
    jenis, p = src
    lua_pad = LUA_PAD.replace("__TATA__", _lua_tabel(rapikan_tata(tata)))
    lancar = lancar in ("otomatis", "hemat") and lancar          # bagian lancar_apk
    n = 0
    with zipfile.ZipFile(tujuan, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as zo:
        def tulis(rel, data):
            nonlocal n
            if (pad or lancar) and rel == "main.lua":
                rel = "ngerti_main_asli.lua"
            elif lancar and rel == "conf.lua":
                rel = "ngerti_conf_asli.lua"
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
        if lancar:
            zo.writestr("ngerti_lancar.lua", LUA_LANCAR.replace("__MODE__", lancar))
            zo.writestr("conf.lua", LUA_CONF_LANCAR)
        if pad or lancar:
            zo.writestr("main.lua", LUA_MAIN_PEMBUNGKUS if pad else
                        "\n".join(b for b in LUA_MAIN_PEMBUNGKUS.split("\n") if "ngerti_pad" not in b))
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
        n = buat_game_love(src, gl, pad=opsi.get("pad", True), tata=opsi.get("tata_letak"), lancar=mode_lancar(opsi))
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
        atur = {"engine": "LOVE", "nama": nama_app, "paket": paket, "versi_penerjemah": VERSI, "plugin": "love", "lancar": mode_lancar(opsi)}
        tambah = [_entri_berkas("assets/game.love", gl),
                  _entri_baru("assets/oct_pembungkus.json", json.dumps(atur, ensure_ascii=False).encode(), 8, (33, 0))]
        root = src[1] if src[0] == "folder" else os.path.dirname(src[1])
        if not n_embed and "MainActivity" not in "".join(axml_string(man)):
            print("  [!] Penanda 'embed' tidak ditemukan di templat LÖVE: game.love mungkin tidak terbaca.")
        ok = _rakit_apk_templat(tpl, man, nama_app, ikon_atau_exe(_ikon_dari_folder(root, folder), folder, Proyek(folder).kerja), tambah,
                                file_apk_porting(folder),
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


# ---------- unduhan templat dari rilis GitHub (dipakai templat Ren'Py) ----------
REPO_NGERTI = "Eka-Maulana/NgertiGame"


class TemplatBelumAda(RuntimeError):
    pass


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


# ---------- Pembaca log error porting (aturan lokal + penjelasan AI) ----------
# (pola, judul, saran). {1} diganti tangkapan pertama.
ATURAN_LOG = [
    (r"DllNotFoundException:\s*([^\s:]+)", "Pustaka Windows tidak ada: {1}",
     "Game memanggil pustaka native '{1}' yang hanya ada di Windows. Bila itu Steam/Discord/analitik, fitur itu tidak jalan "
     "tapi game bisa tetap jalan; bila itu bagian inti (fisika, video, audio khusus), game tidak bisa diporting tanpa versi Android pustakanya."),
    (r"(?i)steam_?api|steamworks|SteamAPI", "Game memakai Steam",
     "Steam tidak ada di Android. Biasanya hanya pencapaian/simpan awan yang gagal; bila game menolak jalan tanpa Steam, porting tidak bisa."),
    (r"(?i)(No supported (sub)?shader|shader [^\n]* (is )?not supported|WARNING: Shader Unsupported|Shader .* failed to compile)", "Shader tidak didukung HP",
     "Shader game hanya dibuat untuk DirectX (PC). Tampilan bisa pink/hitam; tidak bisa diperbaiki tanpa proyek asli game."),
    (r"(?i)(OutOfMemory|Could not allocate memory|failed to allocate)", "Memori HP tidak cukup",
     "Game butuh RAM lebih besar dari yang tersedia. Tutup aplikasi lain, kecilkan tekstur (Kompres), atau coba di HP dengan RAM lebih besar."),
    (r"Alasan keluar: CRASH_NATIVE", "Crash native (catatan Android)",
     "Proses mati di kode native (mesin game atau pustaka). Lihat bagian 'tombstone' di log: nama pustaka dan fungsi "
     "terakhir menunjukkan bagian yang gagal. Penyebab umum: templat beda versi, pustaka Windows, memori."),
    (r"Alasan keluar: LOW_MEMORY", "Ditutup Android karena memori habis",
     "Game butuh RAM lebih besar. Tutup aplikasi lain, kecilkan tekstur (Kompres), atau coba di HP dengan RAM lebih besar."),
    (r"(?i)(FATAL EXCEPTION|SIGSEGV|signal 11|Fatal signal|backtrace:|== CRASH Java)", "Game tertutup paksa (crash)",
     "Crash di dalam mesin. Penyebab umum: templat beda versi, HP tanpa dukungan arsitektur pustakanya, atau DLL native Windows."),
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


# Pembaca kepala & tabel objek SerializedFile Unity (dipakai pelindung nama scene di unity.py).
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
    menu_info, lancar = "", mode_lancar(opsi)
    if lancar in ("otomatis", "hemat"):                 # bagian lancar_apk: simpanan gambar menurut RAM, maks 60 gambar/detik
        isi_lancar = renpy_lancar_rpyc([(f, os.path.join(a, f)) for a, _d, fs in os.walk(game) for f in sorted(fs)
                                        if f.lower().endswith(".rpyc")][:40], lancar)
        if isi_lancar is None:
            print("  [!] Mode lancar tidak bisa dikompilasi untuk versi Ren'Py ini; APK dibuat tanpa mode lancar.")
        else:
            nm_lancar = _nama_aset_renpy(RPY_LANCAR + "c")
            tambah.append(_entri_baru(nm_lancar, isi_lancar, 8, (33, 0)))
            dipakai.add(nm_lancar)
            menu_info = f" · mode lancar {lancar}"
    if opsi.get("menu_renpy", True if opsi else tanya("Pasang menu NgertiGame (Buka galeri)? (y/n)", "y").lower().startswith("y")):
        contoh = []
        for akar, ds, fs in os.walk(game):
            ds[:] = sorted(d for d in ds if d.lower() not in _RENPY_BUANG_DIR | {"tl", "cache"} and not d.startswith("."))
            for f in sorted(fs):
                if f.lower().endswith(".rpyc") and f.lower() not in (RPY_LOADER + "c", RPY_MENU + "c"):
                    contoh.append((os.path.relpath(os.path.join(akar, f), game).replace(os.sep, "/"), os.path.join(akar, f)))
        isi_menu, ket = renpy_menu_rpyc(contoh[:40])
        if isi_menu is None:
            print(f"  [!] Menu NgertiGame tidak bisa dikompilasi ({ket[:200]}); APK dibuat tanpa menu.")
        else:
            nm_menu = _nama_aset_renpy(RPY_MENU + "c")
            tambah.append(_entri_baru(nm_menu, isi_menu, 8, (33, 0)))
            dipakai.add(nm_menu)
            menu_info += " · menu NgertiGame (Buka galeri)"
    loader_tpl = _nama_aset_renpy(RPY_LOADER + "c")

    def buang(nm):
        if nm in dipakai:
            return True
        if nm == loader_tpl:
            return not pakai_loader        # loader .rpyc bawaan templat dipakai bila game diterjemahkan
        return nm.startswith("assets/x-game/") or nm.endswith(".keystore") or nm == "assets/ngerti_templat.json"
    atur = {"engine": "RENPY", "versi_renpy": tinfo.get("versi", ""), "nama": nama_app, "paket": paket, "versi_penerjemah": VERSI}
    tambah.append(_entri_baru("assets/oct_pembungkus.json", json.dumps(atur, ensure_ascii=False).encode(), 8, (33, 0)))
    ok = _rakit_apk_templat(tpl, man, nama_app, ikon_atau_exe(_ikon_renpy(root, game), folder, Proyek(folder).kerja), tambah, file_apk_porting(folder), buang=buang,
                            ganti_lain=ganti,
                            info_cetak=f"  {n} file game ({fmt_ukuran(total)}) · Ren'Py {tinfo.get('versi') or '?'} · paket {paket}"
                            + (" · loader terjemahan" if pakai_loader else "") + menu_info)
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
