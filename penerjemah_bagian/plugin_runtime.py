# Bagian dari penerjemah.py (plugin_runtime). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
# ==========================================================
# PLUGIN RUNTIME: pemutar/templat engine tambahan diunduh terpisah HANYA bila dipakai (aplikasi utama tetap kecil)
# Daftar plugin: bawaan di bawah + plugin/daftar.json di repo (diperbarui tanpa update aplikasi).
#   jenis "templat_apk"  : APK pemutar yang dibungkus jadi APK game mandiri (mis. EasyRPG Player -> RPG Maker 2000/2003)
#   jenis "pemutar_luar" : aplikasi pemutar terpisah (JoiPlay, Kirikiroid2); hanya dibuka, tidak diunduh oleh kita
#   status "segera"      : belum tersedia (alasan ditampilkan)
# ==========================================================
DIR_PLUGIN = os.path.join(KERJA, "_plugin")
URL_DAFTAR_PLUGIN = "https://raw.githubusercontent.com/Eka-Maulana/NgertiGame/Main/plugin/daftar.json"
PLUGIN_BAWAAN = {
    "easyrpg": {
        "nama": "EasyRPG Player", "jenis": "templat_apk", "engine": ["RM2K"], "status": "siap",
        "fungsi": "Buat APK mandiri dari game RPG Maker 2000/2003 (tanpa aplikasi lain).",
        "berkas": "easyrpg.apk", "url": "https://easyrpg.org/downloads/player/0.8.1.1/easyrpg-player-0.8.1.1-android.apk",
        "sha256": "06fae3b0bb39e3efd11c624c16fff343fa192741329444d037a38fbcfa1c2cd6", "ukuran_mb": 31, "versi": "0.8.1.1",
        "paket_asli": "org.easyrpg.player", "lisensi": "GPL-3.0", "sumber": "https://github.com/EasyRPG/Player",
        "pemutar_paket": "org.easyrpg.player"},
    "joiplay": {
        "nama": "JoiPlay", "jenis": "pemutar_luar", "engine": ["RGSS", "RENPY", "MV", "MZ", "TYRANO", "RM2K"],
        "status": "siap", "paket": "cyou.joiplay.joiplay", "url": "https://joiplay.net",
        "fungsi": "Mainkan RPG Maker XP/VX/VX Ace, Ren'Py, dan game HTML5 lewat aplikasi JoiPlay (beserta plugin-nya)."},
    "kirikiroid2": {
        "nama": "Kirikiroid2", "jenis": "pemutar_luar", "engine": ["KIRIKIRI"], "status": "siap",
        "paket": "org.tvp.kirikiri2", "url": "https://github.com/zeas2/Kirikiroid2",
        "fungsi": "Mainkan game KiriKiri (.xp3 / .ks) di Android."},
    "love": {
        "nama": "LÖVE 11.5", "jenis": "templat_apk", "engine": ["LOVE"], "status": "siap",
        "fungsi": "Buat APK mandiri dari game LÖVE (Love2D) 11.x, lengkap dengan tombol layar.",
        "berkas": "love.apk", "url": "https://github.com/love2d/love/releases/download/11.5/love-11.5-android.apk",
        "sha256": "10a804f84da2cbe1b9c65736bcae0572accc1c7ded46b132c2de73d7e35b1f00", "ukuran_mb": 8, "versi": "11.5",
        "paket_asli": "org.love2d.android", "lisensi": "zlib", "sumber": "https://github.com/love2d/love-android"},
    "godot": {
        "nama": "Templat Android Godot", "jenis": "templat_versi", "engine": ["GODOT"], "status": "siap",
        "fungsi": "Templat resmi per versi Godot (3.x/4.x), diambil otomatis saat membuat APK (hanya bagian Android, ±90 MB).",
        "lisensi": "MIT", "sumber": "https://github.com/godotengine/godot-builds"},
    "unity": {
        "nama": "Templat Unity per versi", "jenis": "templat_versi", "engine": ["UNITY"], "status": "siap",
        "fungsi": "Unity Mono: APK proyek kosong versi yang sama, dibuat otomatis oleh GitHub Actions (alur Templat Unity) "
                  "lalu diunduh saat Porting. Bisa juga memakai templat buatan sendiri.",
        "sumber": "https://github.com/Eka-Maulana/NgertiGame/actions/workflows/templat-unity.yml"},
    "mkxpz": {
        "nama": "mkxp-z (Android)", "jenis": "pemutar_luar", "engine": ["RGSS"], "status": "siap",
        "paket": "com.hatkid.mkxpz", "url": "https://github.com/BookerRues9/mkxp-z-android-reworked/releases",
        "fungsi": "Mainkan RPG Maker XP/VX/VX Ace (salin folder game ke folder mkxp-z di HP). GPL-2.0."},
    "renpy": {
        "nama": "Templat Ren'Py per versi", "jenis": "templat_versi", "engine": ["RENPY"], "status": "siap",
        "fungsi": "Ren'Py 7.x/8.x: APK mesin Ren'Py (RAPT resmi) dengan loader terjemahan NgertiGame, dibuat otomatis oleh "
                  "GitHub Actions (alur Templat Ren'Py) lalu diunduh saat Porting. Arm64, armv7, x86_64.",
        "lisensi": "MIT (Ren'Py)",
        "sumber": "https://github.com/Eka-Maulana/NgertiGame/actions/workflows/templat-renpy.yml"},
}
_PLUGIN_CACHE = {"t": 0.0, "data": None}


def daftar_plugin(segarkan=False):
    """Bawaan + pembaruan dari repo (di-cache 6 jam di _plugin/daftar.json). Tanpa internet: salinan terakhir/bawaan."""
    if _PLUGIN_CACHE["data"] and not segarkan and time.time() - _PLUGIN_CACHE["t"] < 300:
        return _PLUGIN_CACHE["data"]
    data = {k: dict(v) for k, v in PLUGIN_BAWAAN.items()}
    f = os.path.join(DIR_PLUGIN, "daftar.json")
    jauh = baca_json(f) if os.path.exists(f) else None
    if not os.environ.get("PENERJEMAH_TES") and (segarkan or not jauh or time.time() - os.path.getmtime(f) > 6 * 3600):
        try:
            r = _http.get(URL_DAFTAR_PLUGIN, timeout=15)
            if r.status_code == 200 and isinstance(r.json().get("plugin"), dict):
                jauh = r.json()
                os.makedirs(DIR_PLUGIN, exist_ok=True)
                simpan_json(f, jauh)
        except Exception:
            catat_galat_diam()
    for k, v in ((jauh or {}).get("plugin") or {}).items():
        if isinstance(v, dict) and re.fullmatch(r"[a-z0-9_]{2,30}", k):
            data[k] = dict(data.get(k, {}), **v)
    for k, v in data.items():
        v["id"] = k
        v["terpasang"] = plugin_terpasang(k) is not None
    _PLUGIN_CACHE.update(t=time.time(), data=data)
    return data


def plugin_terpasang(pid):
    """Path berkas plugin yang sudah diunduh & lolos cek, atau None."""
    meta = os.path.join(DIR_PLUGIN, pid, "plugin.json")
    if not os.path.exists(meta):
        return None
    m = baca_json(meta)
    p = os.path.join(DIR_PLUGIN, pid, m.get("berkas") or "")
    return p if m.get("berkas") and os.path.isfile(p) and os.path.getsize(p) == m.get("ukuran") else None


def plugin_untuk(engine, jenis=None):
    return [v for v in daftar_plugin().values() if engine in (v.get("engine") or []) and (not jenis or v.get("jenis") == jenis)]


def _cek_apk_plugin(path, info):
    """APK templat valid: zip utuh, ada manifest biner dengan paket asli, dan pustaka native."""
    try:
        with zipfile.ZipFile(path) as z:
            if z.testzip() is not None:
                return "isi zip rusak"
            nama = set(z.namelist())
            if "AndroidManifest.xml" not in nama:
                return "bukan APK (AndroidManifest.xml tidak ada)"
            if info.get("paket_asli") and info["paket_asli"] not in axml_string(z.read("AndroidManifest.xml")):
                return f"bukan {info.get('nama')} (paket {info['paket_asli']} tidak ditemukan)"
            if not any(n.startswith("lib/") and n.endswith(".so") for n in nama):
                return "pustaka native (lib/*.so) tidak ada"
    except (zipfile.BadZipFile, ValueError, OSError) as e:
        return f"bukan APK yang valid ({e})"
    return None


def pasang_plugin(pid, sumber=None):
    """Unduh (atau salin dari berkas `sumber`) plugin templat_apk, cek SHA-256 & isi, simpan di _kerja/_plugin/<id>/."""
    info = daftar_plugin().get(pid)
    if not info:
        raise ValueError(f"Plugin tidak dikenal: {pid}")
    if info.get("jenis") == "templat_versi":
        raise ValueError(f"{info['nama']} diambil otomatis sesuai versi game saat membuat APK (menu Porting).")
    if info.get("jenis") == "templat_pengguna":
        raise ValueError(f"{info['nama']}: pilih APK templat Anda sendiri saat membuat APK (menu Porting).")
    if info.get("jenis") != "templat_apk":
        raise ValueError(f"{info['nama']} adalah aplikasi terpisah: pasang dari {info.get('url') or 'tokonya'}.")
    if info.get("status") == "segera":
        raise ValueError(f"{info['nama']} belum tersedia: {info.get('alasan', '')}")
    d = os.path.join(DIR_PLUGIN, pid)
    os.makedirs(d, exist_ok=True)
    berkas = info.get("berkas") or f"{pid}.apk"
    tujuan, tmp = os.path.join(d, berkas), os.path.join(d, berkas + ".unduh")
    h = hashlib.sha256()
    if sumber:                                       # pasang manual dari berkas (mis. APK yang diunduh sendiri)
        shutil.copyfile(sumber, tmp)
        with open(tmp, "rb") as f:
            for blok in iter(lambda: f.read(1 << 20), b""):
                h.update(blok)
    else:
        if not info.get("url"):
            raise RuntimeError(f"Alamat unduhan {info['nama']} belum diisi. Pasang manual: pilih berkas APK-nya "
                               f"(dari {info.get('sumber') or 'situs resminya'}).")
        print(f"Mengunduh plugin {info['nama']}" + (f" {info['versi']}" if info.get("versi") else "")
              + (f" (±{info['ukuran_mb']} MB)" if info.get("ukuran_mb") else "") + " ...")
        mulai = os.path.getsize(tmp) if os.path.exists(tmp) else 0
        hd = {"Range": f"bytes={mulai}-"} if mulai else {}
        r = _http.get(info["url"], stream=True, timeout=60, headers=hd)
        if r.status_code not in (200, 206):
            raise RuntimeError(f"Unduhan gagal (HTTP {r.status_code}).")
        if r.status_code == 200:
            mulai = 0                               # server tidak mendukung lanjut unduhan: mulai dari awal
        total = mulai + int(r.headers.get("content-length") or 0)
        if mulai:
            with open(tmp, "rb") as f:
                for blok in iter(lambda: f.read(1 << 20), b""):
                    h.update(blok)
        prog = Progres(f"Mengunduh {info['nama']}", 1, max(1, total // 1024))
        prog.mulai()
        n = mulai
        try:
            with open(tmp, "ab" if mulai else "wb") as f:
                for blok in r.iter_content(1 << 16):
                    if BERHENTI.is_set():
                        raise KeyboardInterrupt
                    f.write(blok)
                    h.update(blok)
                    n += len(blok)
                    prog.st = n // 1024
                    if n % (1 << 20) < len(blok):
                        prog.gambar()
        finally:
            prog.selesai()
    if info.get("sha256") and h.hexdigest().lower() != info["sha256"].lower():
        os.remove(tmp)
        raise RuntimeError("Berkas plugin tidak cocok (SHA-256 berbeda); dihapus. Coba unduh lagi.")
    masalah = _cek_apk_plugin(tmp, info)
    if masalah:
        os.remove(tmp)
        raise RuntimeError(f"Berkas plugin ditolak: {masalah}.")
    os.replace(tmp, tujuan)
    simpan_json(os.path.join(d, "plugin.json"), {"id": pid, "berkas": berkas, "ukuran": os.path.getsize(tujuan),
                                                 "sha256": h.hexdigest(), "versi": info.get("versi", ""),
                                                 "dipasang": time.strftime("%Y-%m-%d %H:%M")})
    _PLUGIN_CACHE["data"] = None
    print(f"Plugin {info['nama']} terpasang ({fmt_ukuran(os.path.getsize(tujuan))}).")
    return tujuan


def hapus_plugin(pid):
    d = os.path.join(DIR_PLUGIN, pid)
    if not re.fullmatch(r"[a-z0-9_]{2,30}", pid or "") or not os.path.isdir(d):
        return 0
    n = _ukuran_folder_byte(d)
    shutil.rmtree(d, ignore_errors=True)
    _PLUGIN_CACHE["data"] = None
    return n


def peta_ganti_paket(strings, lama, baru):
    """Peta string manifest saat nama paket APK templat diganti: paket itu sendiri, authority/izin turunannya
    (org.x.fileprovider, org.x.DYNAMIC_RECEIVER_NOT_EXPORTED_PERMISSION). Nama kelas (org.x.InitActivity,
    org.x.sub.Kelas) TIDAK diganti; nama kelas relatif (.InitActivity) dijadikan lengkap dengan paket lama."""
    peta = {lama: baru}
    for s_ in strings:
        if s_.startswith(lama + "."):
            suf = s_[len(lama) + 1:]
            if suf and "." not in suf and not re.fullmatch(r"[A-Z][A-Za-z0-9$]*", suf):
                peta[s_] = baru + "." + suf
        elif re.fullmatch(r"(?:\.[a-z_][\w$]*)*\.[A-Z][\w$]*", s_):
            peta[s_] = lama + s_
    return peta


_RM2K_CP = {"cp932": "932", "cp936": "936", "cp949": "949", "cp950": "950", "cp1252": "1252", "cp1251": "1251", "utf-8": "65001"}
_RM2K_BUANG = (".exe", ".dll", ".lnk", ".bak", ".tmp")


def file_apk_easyrpg(pr):
    return os.path.join(DIR_APK_HASIL, f"{aman_nama(pr.nama)}_android.apk")


def _ini_easyrpg(isi_ini, enc):
    """RPG_RT.ini untuk EasyRPG: pastikan [EasyRPG] Encoding ada agar teks hasil terjemahan terbaca benar."""
    t = isi_ini.decode("latin-1") if isi_ini else "[RPG_RT]\r\n"
    if re.search(r"^\s*Encoding\s*=", t, re.M | re.I):
        return t.encode("latin-1")
    cp = _RM2K_CP.get(enc)
    if not cp:
        return t.encode("latin-1")
    return (t.rstrip("\r\n") + f"\r\n\r\n[EasyRPG]\r\nEncoding={cp}\r\n").encode("latin-1")


class _ZipSaring:
    """Pembungkus ZipFile: infolist() tanpa entri tertentu (untuk _bangun_wadah)."""
    def __init__(self, z, buang):
        self._z, self._buang = z, set(buang)

    def infolist(self):
        return [i for i in self._z.infolist() if i.filename not in self._buang]

    def __getattr__(self, nama):
        return getattr(self._z, nama)


AXML_ATTR_EXTRACT_NATIVE = 0x010104EA
AXML_ATTR_ICON, AXML_ATTR_ROUND_ICON = 0x01010002, 0x0101052C


def _pool_teks(data, off):
    """String pool (chunk 0x0001) di offset mana pun -> daftar string."""
    t, hs, size, n, ns, flags, s_start, _ = struct.unpack_from("<HHIIIIII", data, off)
    offs = struct.unpack_from(f"<{n}I", data, off + hs)
    dasar, utf8, out = off + s_start, flags & 0x100, []
    for o in offs:
        p = dasar + o
        if utf8:
            p += 2 if data[p] & 0x80 else 1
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
    return out


def arsc_berkas_res(arsc, resid):
    """Path berkas (semua kepadatan layar) untuk resource id di resources.arsc, mis. ikon aplikasi
    yang namanya sudah diacak (res/5p.png). Mendukung entri biasa, sparse, offset16, dan compact."""
    if struct.unpack_from("<H", arsc, 0)[0] != 0x0002:
        return []
    hs = struct.unpack_from("<H", arsc, 2)[0]
    glob = _pool_teks(arsc, hs)
    pos = hs + struct.unpack_from("<I", arsc, hs + 4)[0]
    pk, ty, en = resid >> 24, (resid >> 16) & 0xFF, resid & 0xFFFF
    out = []
    while pos + 8 <= len(arsc):
        t, h, sz = struct.unpack_from("<HHI", arsc, pos)
        if sz < 8:
            break
        if t == 0x0200 and struct.unpack_from("<I", arsc, pos + 8)[0] == pk:
            q, akhir = pos + h, pos + sz
            while q + 8 <= akhir:
                t2, h2, sz2 = struct.unpack_from("<HHI", arsc, q)
                if sz2 < 8:
                    break
                if t2 == 0x0201 and arsc[q + 8] == ty:
                    flags = arsc[q + 9]
                    n_ent, e_awal = struct.unpack_from("<II", arsc, q + 12)
                    tabel = q + h2
                    off = None
                    if flags & 0x01:                                   # sparse: (idx u16, off/4 u16)
                        for k in range(n_ent):
                            i_, o_ = struct.unpack_from("<HH", arsc, tabel + 4 * k)
                            if i_ == en:
                                off = o_ * 4
                                break
                    elif en < n_ent:
                        if flags & 0x02:                               # offset16
                            o_ = struct.unpack_from("<H", arsc, tabel + 2 * en)[0]
                            off = None if o_ == 0xFFFF else o_ * 4
                        else:
                            o_ = struct.unpack_from("<I", arsc, tabel + 4 * en)[0]
                            off = None if o_ == 0xFFFFFFFF else o_
                    if off is not None:
                        e = q + e_awal + off
                        e_uk, e_fl = struct.unpack_from("<HH", arsc, e)
                        if e_fl & 0x08:                                # compact
                            tipe, data_ = e_fl >> 8, struct.unpack_from("<I", arsc, e + 4)[0]
                        elif not e_fl & 0x01:
                            tipe, data_ = arsc[e + e_uk + 3], struct.unpack_from("<I", arsc, e + e_uk + 4)[0]
                        else:
                            tipe = data_ = None
                        if tipe == 0x03 and data_ < len(glob) and glob[data_] not in out:
                            out.append(glob[data_])
                q += sz2
        pos += sz
    return out


def arsc_paket(arsc):
    """[(id_paket, nama_paket)] semua chunk paket di resources.arsc."""
    out = []
    if len(arsc) < 12 or struct.unpack_from("<H", arsc, 0)[0] != 0x0002:
        return out
    pos = struct.unpack_from("<H", arsc, 2)[0]
    while pos + 8 <= len(arsc):
        t, h, sz = struct.unpack_from("<HHI", arsc, pos)
        if sz < 8:
            break
        if t == 0x0200 and pos + 12 + 256 <= len(arsc):
            nama = arsc[pos + 12:pos + 12 + 256].decode("utf-16-le", "replace").split("\0", 1)[0]
            out.append((struct.unpack_from("<I", arsc, pos + 8)[0], nama))
        pos += sz
    return out


def arsc_cari_id(arsc, paket, tipe, nama):
    """Tiruan Resources.getIdentifier(nama, tipe, paket) -> id resource, atau 0 bila tidak ada (untuk uji)."""
    if len(arsc) < 12 or struct.unpack_from("<H", arsc, 0)[0] != 0x0002:
        return 0
    pos = struct.unpack_from("<H", arsc, 2)[0]
    while pos + 8 <= len(arsc):
        t, h, sz = struct.unpack_from("<HHI", arsc, pos)
        if sz < 8:
            break
        if t == 0x0200:
            pk = struct.unpack_from("<I", arsc, pos + 8)[0]
            nm = arsc[pos + 12:pos + 268].decode("utf-16-le", "replace").split("\0", 1)[0]
            tipe_off, _lt, kunci_off = struct.unpack_from("<III", arsc, pos + 268)
            if nm == paket:
                tipe_pool, kunci_pool = _pool_teks(arsc, pos + tipe_off), _pool_teks(arsc, pos + kunci_off)
                q = pos + h
                while q + 8 <= pos + sz:
                    t2, h2, sz2 = struct.unpack_from("<HHI", arsc, q)
                    if sz2 < 8:
                        break
                    if t2 == 0x0201 and arsc[q + 8] - 1 < len(tipe_pool) and tipe_pool[arsc[q + 8] - 1] == tipe:
                        ty, flags = arsc[q + 8], arsc[q + 9]
                        n_ent, e_awal = struct.unpack_from("<II", arsc, q + 12)
                        tabel = q + h2
                        for en in range(n_ent):
                            if flags & 0x01:                      # sparse: (idx u16, off/4 u16)
                                if en >= n_ent:
                                    break
                                i_, o_ = struct.unpack_from("<HH", arsc, tabel + 4 * en)
                                idx, off = i_, o_ * 4
                            elif flags & 0x02:                    # offset 16-bit
                                o_ = struct.unpack_from("<H", arsc, tabel + 2 * en)[0]
                                idx, off = en, (None if o_ == 0xFFFF else o_ * 4)
                            else:
                                o_ = struct.unpack_from("<I", arsc, tabel + 4 * en)[0]
                                idx, off = en, (None if o_ == 0xFFFFFFFF else o_)
                            if off is None:
                                continue
                            e = q + e_awal + off
                            kunci = struct.unpack_from("<I", arsc, e + 4)[0]
                            if kunci < len(kunci_pool) and kunci_pool[kunci] == nama:
                                return pk << 24 | ty << 16 | idx
                    q += sz2
        pos += sz
    return 0


def arsc_atur_bool(arsc, nama, nilai):
    """Ubah nilai resource bool (R.bool.<nama>) di resources.arsc untuk semua konfigurasi, mis. 'embed' di
    APK LÖVE resmi agar game.love di assets dipakai. -> (arsc baru, jumlah entri diubah)."""
    b = bytearray(arsc)
    hs = struct.unpack_from("<H", b, 2)[0]
    pos = hs + struct.unpack_from("<I", b, hs + 4)[0]
    n_ubah = 0
    while pos + 8 <= len(b):
        t, h, sz = struct.unpack_from("<HHI", b, pos)
        if sz < 8:
            break
        if t == 0x0200:
            tipe = _pool_teks(b, pos + struct.unpack_from("<I", b, pos + 268)[0])
            kunci = _pool_teks(b, pos + struct.unpack_from("<I", b, pos + 276)[0])
            if nama not in kunci or "bool" not in tipe:
                pos += sz
                continue
            ki, ti = kunci.index(nama), tipe.index("bool") + 1
            q, akhir = pos + h, pos + sz
            while q + 8 <= akhir:
                t2, h2, sz2 = struct.unpack_from("<HHI", b, q)
                if sz2 < 8:
                    break
                if t2 == 0x0201 and b[q + 8] == ti:
                    flags = b[q + 9]
                    n_ent, e_awal = struct.unpack_from("<II", b, q + 12)
                    tabel = q + h2
                    for k in range(n_ent):
                        if flags & 0x01:
                            o_ = struct.unpack_from("<H", b, tabel + 4 * k + 2)[0] * 4
                        elif flags & 0x02:
                            o_ = struct.unpack_from("<H", b, tabel + 2 * k)[0]
                            o_ = None if o_ == 0xFFFF else o_ * 4
                        else:
                            o_ = struct.unpack_from("<I", b, tabel + 4 * k)[0]
                            o_ = None if o_ == 0xFFFFFFFF else o_
                        if o_ is None:
                            continue
                        e = q + e_awal + o_
                        e_uk, e_fl = struct.unpack_from("<HH", b, e)
                        if e_fl & 0x08:                                 # compact: key = u16 pertama
                            if e_uk == ki and (e_fl >> 8) == 0x12:
                                struct.pack_into("<I", b, e + 4, 0xFFFFFFFF if nilai else 0)
                                n_ubah += 1
                        elif not e_fl & 0x01 and struct.unpack_from("<I", b, e + 4)[0] == ki and b[e + e_uk + 3] == 0x12:
                            struct.pack_into("<I", b, e + e_uk + 4, 0xFFFFFFFF if nilai else 0)
                            n_ubah += 1
                q += sz2
        pos += sz
    return bytes(b), n_ubah


AXML_ATTR_DRAWABLE = 0x01010199


def _ikon_lapisan_adaptif(ikon):
    """(depan, belakang) PNG untuk ikon adaptif Android 8+: gambar di tengah zona aman (2/3 kanvas) dan latar
    polos gelap. Tanpa Pillow: (ikon, None) -> latar bawaan templat dibiarkan."""
    try:
        from PIL import Image
    except ImportError:
        return ikon, None
    try:
        im = Image.open(io.BytesIO(ikon)).convert("RGBA")
        W = 432
        im.thumbnail((W * 2 // 3, W * 2 // 3), Image.LANCZOS)
        depan = Image.new("RGBA", (W, W), (0, 0, 0, 0))
        depan.paste(im, ((W - im.width) // 2, (W - im.height) // 2), im)
        belakang = Image.new("RGBA", (W, W), (28, 28, 32, 255))
        out = []
        for x in (depan, belakang):
            b = io.BytesIO()
            x.save(b, "PNG", optimize=True)
            out.append(b.getvalue())
        return out[0], out[1]
    except Exception:
        catat_galat_diam()
        return ikon, None


def _lapisan_ikon_xml(z, arsc, path_xml):
    """Ikon adaptif (<adaptive-icon> .xml biner) -> {"foreground": [png..], "background": [png..]}."""
    out = {"foreground": [], "background": []}
    try:
        data = z.read(path_xml)
        for _pos, _h, nama, attrs, _k in _axml_elemen(data):
            if nama in out and AXML_ATTR_DRAWABLE in attrs:
                _a, tipe, nilai = attrs[AXML_ATTR_DRAWABLE]
                if tipe == 0x01 and nilai >> 24 == 0x7F:
                    out[nama] += [p for p in arsc_berkas_res(arsc, nilai) if p.lower().endswith(".png")]
    except (KeyError, ValueError, struct.error, IndexError):
        pass
    return out


def ganti_ikon_apk(z, man, ikon):
    """{path: png} untuk mengganti ikon aplikasi (dari manifest + resources.arsc): berkas .png langsung, dan
    lapisan depan/belakang ikon adaptif .xml (Android 8+ memakai ikon adaptif, bukan .png lama)."""
    out = {}
    try:
        arsc = z.read("resources.arsc")
    except KeyError:
        return out
    lapisan = None
    for a in (AXML_ATTR_ICON, AXML_ATTR_ROUND_ICON):
        rid = axml_nilai_attr(man, a)
        if rid and rid >> 24 == 0x7F:
            for p in arsc_berkas_res(arsc, rid):
                if p.lower().endswith(".png"):
                    out[p] = ikon
                elif p.lower().endswith(".xml"):
                    lp = _lapisan_ikon_xml(z, arsc, p)
                    if lp["foreground"]:
                        lapisan = lapisan or _ikon_lapisan_adaptif(ikon)
                        for q in lp["foreground"]:
                            out[q] = lapisan[0]
                        if lapisan[1]:
                            for q in lp["background"]:
                                out[q] = lapisan[1]
    return out


def axml_nilai_attr(data, attr_id):
    """Nilai data atribut (berdasarkan resource id) pertama di manifest biner, atau None bila tidak ada."""
    awal, size, _f, _h, daftar = _axml_pool(data)
    pos, resmap = awal + size, []
    while pos + 8 <= len(data):
        t, h, sz = struct.unpack_from("<HHI", data, pos)
        if sz < 8:
            break
        if t == 0x0180:
            resmap = list(struct.unpack_from(f"<{(sz - h) // 4}I", data, pos + h))
        elif t == 0x0102:
            _ns, _nm, a_awal, a_uk, n_attr = struct.unpack_from("<IIHHH", data, pos + h)
            for k in range(n_attr):
                a = pos + h + a_awal + k * a_uk
                an = struct.unpack_from("<I", data, a + 4)[0]
                if an < len(resmap) and resmap[an] == attr_id:
                    return struct.unpack_from("<I", data, a + 16)[0]
        pos += sz
    return None


def aksi_apk_easyrpg(pr, opsi=None):
    """RPG Maker 2000/2003 -> APK mandiri dengan plugin EasyRPG Player (mode standalone: assets/game.zip).
    opsi: {nama, rtp: path folder RTP | "", unduh: bool}."""
    opsi = opsi or {}
    if pr.engine != "RM2K":
        print("Fitur ini khusus RPG Maker 2000/2003.")
        return False
    info = daftar_plugin().get("easyrpg") or PLUGIN_BAWAAN["easyrpg"]
    tpl = plugin_terpasang("easyrpg")
    if not tpl:
        print(f"Butuh plugin {info['nama']} (diunduh sekali, ±{info.get('ukuran_mb') or '?'} MB; lisensi {info.get('lisensi')}).")
        if not opsi.get("unduh", tanya("Unduh plugin sekarang? (y/n)", "y").lower().startswith("y")):
            return False
        tpl = pasang_plugin("easyrpg")
    print(f"\n== BUAT APK (EasyRPG) : {pr.nama} ==")
    root = pr.root
    judul = pr.nama
    ini = ci(root, "RPG_RT.ini")
    if ini:
        m = re.search(r"^\s*GameTitle\s*=\s*(.+)$", _baca(ini, encoding=rm2k_enc(pr), errors="replace"), re.M | re.I)
        if m and m.group(1).strip():
            judul = m.group(1).strip()
    nama_app = (opsi.get("nama") or tanya("Nama aplikasi di HP", judul[:50])).strip()[:50] or judul[:50]
    rtp = opsi.get("rtp")
    if rtp is None:
        kand = [d for d in (os.path.join(DIR_PLUGIN, "rtp_2000"), os.path.join(DIR_PLUGIN, "rtp_2003"),
                            os.path.join(ROOT, "RTP2000"), os.path.join(ROOT, "RTP2003")) if os.path.isdir(d)]
        rtp = kand[0] if len(kand) == 1 else ""
        if len(kand) > 1:
            j = tanya("Sertakan RTP: " + " | ".join(f"{i + 1} {os.path.basename(k)}" for i, k in enumerate(kand)) + " | 0 tanpa RTP", "1")
            rtp = kand[int(j) - 1] if j.isdigit() and 0 < int(j) <= len(kand) else ""
    paket = nama_paket_game(pr.nama)
    sementara = dir_cepat(os.path.join(DIR_APK_HASIL, "_sementara"), _ukuran_folder_byte(root) * 2 + 64 * 1048576)
    os.makedirs(sementara, exist_ok=True)
    gz = os.path.join(sementara, aman_nama(pr.nama) + "_game.zip")
    n_file, n_rtp, ada = 0, 0, set()
    enc = rm2k_enc(pr)
    try:
        with zipfile.ZipFile(gz, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as zg:
            for akar, ds, fs in os.walk(root):
                ds[:] = sorted(d for d in ds if not d.startswith(".") and d.lower() not in ("save", "__macosx"))
                rel_akar = os.path.relpath(akar, root).replace(os.sep, "/")
                for f in sorted(fs):
                    fl = f.lower()
                    if fl.endswith(_RM2K_BUANG) or fl in ("thumbs.db", "desktop.ini") or re.fullmatch(r"save\d+\.lsd", fl):
                        continue
                    rel = f if rel_akar == "." else f"{rel_akar}/{f}"
                    p = os.path.join(akar, f)
                    if rel.lower() == "rpg_rt.ini":
                        zg.writestr(rel, _ini_easyrpg(_baca_byte(p), enc))
                    else:
                        sudah_padat = fl.endswith((".png", ".mp3", ".ogg", ".opus", ".avi", ".mpg", ".mp4", ".wma"))
                        zg.write(p, rel, compress_type=zipfile.ZIP_STORED if sudah_padat else zipfile.ZIP_DEFLATED)
                    ada.add(rel.lower())
                    n_file += 1
            if "rpg_rt.ini" not in ada:
                zg.writestr("RPG_RT.ini", _ini_easyrpg(b"", enc))
            if rtp:                                         # aset RTP yang tidak dibawa game (game tetap menang)
                for akar, ds, fs in os.walk(rtp):
                    rel_akar = os.path.relpath(akar, rtp).replace(os.sep, "/")
                    for f in fs:
                        rel = f if rel_akar == "." else f"{rel_akar}/{f}"
                        if rel.lower() in ada or f.lower().endswith(_RM2K_BUANG):
                            continue
                        zg.write(os.path.join(akar, f), rel)
                        n_rtp += 1
        z = zipfile.ZipFile(tpl)
        try:
            man = z.read("AndroidManifest.xml")
            man = axml_ganti_string(man, peta_ganti_paket(axml_string(man), info.get("paket_asli", "org.easyrpg.player"), paket))
            man = axml_atur_label(man, nama_app)
            ganti = {"AndroidManifest.xml": man}
            ikon_src = next((os.path.join(root, f) for f in os.listdir(root) if f.lower() in ("icon.png", "ikon.png")), None)
            ikon = buat_ikon_apk(ikon_src, nama_app)
            if ikon:
                try:
                    ganti.update(ganti_ikon_apk(z, man, ikon))
                except (ValueError, struct.error, IndexError):
                    pass
            # HP Android = ARM: pustaka x86/x86_64 (emulator PC) dibuang, APK ±14 MB lebih kecil
            buang = {n for n in z.namelist() if re.match(r"lib/x86(_64)?/", n) or n == "assets/game.zip"}
            if not any(n.startswith(("lib/arm64-v8a/", "lib/armeabi-v7a/")) for n in z.namelist()):
                buang = {n for n in buang if n == "assets/game.zip"}
            z_saring = _ZipSaring(z, buang)
            isi = _bangun_wadah(z_saring, ganti, {})
            isi.append(_entri_berkas("assets/game.zip", gz))
            atur = {"engine": "RM2K", "nama": nama_app, "paket": paket, "versi_penerjemah": VERSI,
                    "plugin": "easyrpg", "versi_plugin": (baca_json(os.path.join(DIR_PLUGIN, "easyrpg", "plugin.json")) or {}).get("versi", ""),
                    "encoding": enc, "rtp": os.path.basename(rtp) if rtp else ""}
            isi.append(_entri_baru("assets/oct_pembungkus.json", json.dumps(atur, ensure_ascii=False).encode("utf-8"), 8, (33, 0)))
            print(f"  {n_file} file game" + (f" + {n_rtp} file RTP" if n_rtp else "") + f" · game.zip {fmt_ukuran(os.path.getsize(gz))} · paket {paket}")
            os.makedirs(DIR_APK_HASIL, exist_ok=True)
            akhir = file_apk_easyrpg(pr)
            tmp = os.path.join(sementara, os.path.basename(akhir) + ".tmp")
            zip_tulis_rapi(tmp, isi)
        finally:
            z.close()
        tanda_ok = _tandatangani(tmp)
    finally:
        if os.path.exists(gz):
            os.remove(gz)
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
    print(f"Nama aplikasi: {nama_app}. Dijalankan oleh EasyRPG Player ({info.get('lisensi')}, {info.get('sumber')}).")
    if not rtp:
        print("Bila gambar/suara ada yang hilang, game butuh RTP: taruh folder RTP di _kerja/_plugin/rtp_2000 atau rtp_2003, lalu buat ulang.")
    return True


def menu_plugin():
    """Daftar plugin engine: pasang (unduh / dari berkas), hapus, segarkan daftar."""
    while True:
        dp = daftar_plugin()
        print("\n== PLUGIN ENGINE TAMBAHAN ==")
        ids = list(dp)
        for i, k in enumerate(ids, 1):
            v = dp[k]
            st = ("terpasang" if v.get("terpasang") else "belum") if v.get("jenis") == "templat_apk" else "aplikasi terpisah"
            if v.get("status") == "segera":
                st = "segera"
            print(f" {i:>2}. {v['nama']} [{st}] - {v.get('fungsi') or v.get('alasan', '')}")
        j = tanya("Nomor plugin | s segarkan daftar | 0 kembali", "0").strip().lower()
        if j in ("0", ""):
            return
        if j == "s":
            daftar_plugin(segarkan=True)
            continue
        if not j.isdigit() or not 0 < int(j) <= len(ids):
            continue
        v = dp[ids[int(j) - 1]]
        if v.get("jenis") != "templat_apk" or v.get("status") == "segera":
            print(v.get("alasan") or f"Pasang {v['nama']} dari {v.get('url') or 'toko aplikasi'}; NgertiGame hanya membukanya.")
            continue
        if v.get("terpasang"):
            if tanya(f"Hapus plugin {v['nama']}? (y/n)", "n").lower().startswith("y"):
                print(f"Dihapus ({fmt_ukuran(hapus_plugin(v['id']))}).")
            continue
        src = tanya("Unduh otomatis (Enter) atau tulis path berkas APK-nya", "").strip()
        try:
            pasang_plugin(v["id"], src or None)
        except (RuntimeError, ValueError, OSError) as e:
            print(f"[!] {e}")



def _ukuran_folder_byte(d):
    n = 0
    for akar, _ds, fs in os.walk(d):
        for f in fs:
            try:
                n += os.path.getsize(os.path.join(akar, f))
            except OSError:
                pass
    return n


def _wadah_obb(wn):
    return wn.lower().endswith(".obb")


def _lokasi_baru(rel, peta, awalan_x=False):
    """File baru (mis. loader Ren'Py, patch.xp3) ditaruh di wadah & folder yang sama dengan file lain di foldernya."""
    d, base = (rel.rsplit("/", 1) if "/" in rel else ("", rel))
    if awalan_x:
        base = "x-" + base
    for r, (wn, nm) in peta.items():
        if (r.rsplit("/", 1)[0] if "/" in r else "") == d:
            return wn, (nm.rsplit("/", 1)[0] + "/" + base) if "/" in nm else base
    wn = next((w for w, _ in peta.values() if not _wadah_obb(w)), "")
    jalur = "/".join(("x-" + b) if awalan_x else b for b in rel.split("/"))
    return wn, "assets/" + jalur


def daftar_apk():
    return [os.path.join(ROOT, f) for f in sorted(os.listdir(ROOT))
            if f.lower().endswith(EKS_APK) and os.path.isfile(os.path.join(ROOT, f))]


def folder_untuk_apk(path):
    """Folder hasil bongkar APK: _game/<nama>_apk. Bongkaran lama yang masih lepas di folder kerja tetap dipakai."""
    nama = aman_nama(os.path.splitext(os.path.basename(path))[0]) + "_apk"
    lama = os.path.join(ROOT, nama)
    return lama if os.path.isdir(lama) else os.path.join(DIR_GAME, nama)


def alur_apk(path):
    """Halaman awal APK: cek dulu; bila bisa -> bongkar -> kembalikan folder game. None bila batal/tidak bisa."""
    print(f"\nMemeriksa {os.path.basename(path)} ...")
    h = apk_cek(path)
    print()
    tampil_cek_apk(h)
    if h["status"] == "tidak":
        print("APK ini tidak diproses.")
        return None
    folder = folder_untuk_apk(path)
    if os.path.exists(os.path.join(folder, APK_INFO)):
        info = baca_json(os.path.join(folder, APK_INFO))
        if info.get("ukuran") == os.path.getsize(path):
            print(f"APK ini sudah dibongkar sebelumnya: {os.path.basename(folder)} (lanjutkan dari sana).")
            return folder
        print("[!] Folder hasil bongkaran sebelumnya berasal dari APK yang berbeda ukurannya.")
        if not tanya("Bongkar ulang? Terjemahan di _kerja tetap aman (y/n)", "n").lower().startswith("y"):
            return folder
        shutil.rmtree(folder)
    if not tanya("Bongkar APK dan lanjut ke penerjemahan? (y/n)", "y").lower().startswith("y"):
        return None
    print("Membongkar ...")
    n = apk_bongkar(path, folder)
    print(f"{n} file dibongkar ke {folder}")
    return folder


