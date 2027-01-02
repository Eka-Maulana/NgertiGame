# ---------- Aturan aman per proyek + pemulih game macet/crash (T3) ----------
# Aturan aman: hal yang sudah terbukti untuk game ini (mis. "game memeriksa ukuran bundle") disimpan di
# kerja/aturan_aman.json dan dipakai otomatis oleh Inject berikutnya, jadi pengguna tidak perlu mengatur apa pun.


def _file_aturan_aman(pr):
    return os.path.join(pr.kerja, "aturan_aman.json")


def aturan_aman(pr):
    try:
        with open(_file_aturan_aman(pr), encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def aturan_aman_ubah(pr, **ubah):
    d = aturan_aman(pr)
    for k, v in ubah.items():
        if v is None:
            d.pop(k, None)
        else:
            d[k] = v
    os.makedirs(pr.kerja, exist_ok=True)
    sementara = _file_aturan_aman(pr) + ".tmp"
    with open(sementara, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    os.replace(sementara, _file_aturan_aman(pr))
    return d


# ---- Pencatat log di APK hasil (T3): game menulis lognya sendiri ke Download/NgertiGame tanpa adb ----
# Kelas Pencatat (ContentProvider, lihat android/pembungkus) ada di classes.dex templat pembungkus. Untuk APK lain
# (APK game yang dikemas ulang, templat Porting, EasyRPG) dex itu ditambahkan sebagai classesN.dex dan <provider>
# disisipkan ke manifest biner. Provider dibuat Android sebelum Activity pertama, jadi log mulai sejak game dibuka.
KELAS_PENCATAT = "com.oneclick.pembungkus.Pencatat"
_ATTR_PROVIDER = ((0x01010003, "name"), (0x01010010, "exported"), (0x01010018, "authorities"), (0x0101001A, "initOrder"))
ANDROID_NS = "http://schemas.android.com/apk/res/android"
_DEX_PENCATAT = {}


def dex_pencatat():
    """classes.dex templat pembungkus yang berisi Pencatat, atau None (templat lama / tidak ada)."""
    p = templat_pembungkus()
    if not p:
        return None
    kunci = (p, os.path.getmtime(p))
    if kunci not in _DEX_PENCATAT:
        dex = None
        try:
            with zipfile.ZipFile(p) as z:
                d = z.read("classes.dex")
            if b"Lcom/oneclick/pembungkus/Pencatat;" in d:
                dex = d
        except (OSError, KeyError, zipfile.BadZipFile):
            dex = None
        _DEX_PENCATAT.clear()
        _DEX_PENCATAT[kunci] = dex
    return _DEX_PENCATAT[kunci]


def _axml_cari_chunk(data, tipe):
    pos = 8 + struct.unpack_from("<I", data, 12)[0]
    while pos + 8 <= len(data):
        t, h, sz = struct.unpack_from("<HHI", data, pos)
        if sz < 8:
            break
        if t == tipe:
            return pos, h, sz
        pos += sz
    return None


def _axml_geser_indeks(data, mulai, geser):
    """Semua rujukan string di chunk XML (>= mulai) digeser `geser` (string baru disisipkan di indeks mulai)."""
    out = bytearray(data)

    def g(p):
        v = struct.unpack_from("<I", out, p)[0]
        if v != 0xFFFFFFFF and v >= mulai:
            struct.pack_into("<I", out, p, v + geser)
    pos = 8 + struct.unpack_from("<I", out, 12)[0]
    while pos + 8 <= len(out):
        t, h, sz = struct.unpack_from("<HHI", out, pos)
        if sz < 8:
            break
        if t in (0x0100, 0x0101, 0x0102, 0x0103, 0x0104):
            g(pos + 12)                                          # komentar
            if t in (0x0100, 0x0101, 0x0103):
                g(pos + 16), g(pos + 20)
            elif t == 0x0104:
                g(pos + 16)
                if out[pos + 23] == 0x03:
                    g(pos + 24)
            else:
                g(pos + 16), g(pos + 20)
                a_awal, a_uk, n_attr = struct.unpack_from("<HHH", out, pos + 24)
                for k in range(n_attr):
                    a = pos + 16 + a_awal + k * a_uk
                    g(a), g(a + 4)
                    if struct.unpack_from("<I", out, a + 8)[0] != 0xFFFFFFFF:
                        g(a + 8)
                    if out[a + 15] == 0x03:
                        g(a + 16)
        pos += sz
    return bytes(out)


def axml_sisip_provider(man, kelas, authority, init_order=1000):
    """Sisipkan <provider android:name=kelas android:authorities=authority android:exported=false
    android:initOrder=...> di akhir <application>. -> manifest baru."""
    daftar = list(_axml_pool(man)[4])
    rm = _axml_cari_chunk(man, 0x0180)
    if not rm:
        raise ValueError("resource map manifest tidak ada")
    pos, h, sz = rm
    resmap = list(struct.unpack_from(f"<{(sz - h) // 4}I", man, pos + h))
    hilang = [(rid, nm) for rid, nm in _ATTR_PROVIDER if rid not in resmap]
    if hilang:                                    # nama atribut baru harus berada di bagian awal pool yang terpetakan
        n_res = len(resmap)
        man = _axml_geser_indeks(man, n_res, len(hilang))
        resmap += [rid for rid, _ in hilang]
        pos, h, sz = _axml_cari_chunk(man, 0x0180)
        chunk = struct.pack("<HHI", 0x0180, h, h + 4 * len(resmap)) + bytes(man[pos + 8:pos + h]) + \
            struct.pack(f"<{len(resmap)}I", *resmap)
        man = man[:pos] + chunk + man[pos + sz:]
        daftar = daftar[:n_res] + [nm for _, nm in hilang] + daftar[n_res:]
    def si(s):
        if s not in daftar[len(resmap):]:
            daftar.append(s)
            return len(daftar) - 1
        return daftar.index(s, len(resmap))
    i_el, i_kelas, i_auth = si("provider"), si(kelas), si(authority)
    i_ns = daftar.index(ANDROID_NS) if ANDROID_NS in daftar else None
    if i_ns is None:
        raise ValueError("namespace android tidak ada di manifest")
    man = bytearray(_axml_tulis_pool(man, daftar))
    if hilang:
        struct.pack_into("<I", man, 4, len(man))
    attr_idx = {rid: resmap.index(rid) for rid, _ in _ATTR_PROVIDER}
    nilai = {0x01010003: (i_kelas, 0x03, i_kelas), 0x01010010: (0xFFFFFFFF, 0x12, 0),
             0x01010018: (i_auth, 0x03, i_auth), 0x0101001A: (0xFFFFFFFF, 0x10, init_order)}
    attrs = b"".join(struct.pack("<IIIHBBI", i_ns, attr_idx[rid], nilai[rid][0], 8, 0, nilai[rid][1], nilai[rid][2])
                     for rid, _ in _ATTR_PROVIDER)
    # cari </application>
    p = 8 + struct.unpack_from("<I", man, 12)[0]
    akhir_app, baris = None, 0
    while p + 8 <= len(man):
        t, hh, s2 = struct.unpack_from("<HHI", man, p)
        if s2 < 8:
            break
        if t == 0x0103 and struct.unpack_from("<I", man, p + 20)[0] < len(daftar) and \
                daftar[struct.unpack_from("<I", man, p + 20)[0]] == "application":
            akhir_app, baris = p, struct.unpack_from("<I", man, p + 8)[0]
            break
        p += s2
    if akhir_app is None:
        raise ValueError("</application> tidak ditemukan")
    n = len(_ATTR_PROVIDER)
    buka = struct.pack("<HHIII", 0x0102, 16, 36 + 20 * n, baris, 0xFFFFFFFF) + \
        struct.pack("<IIHHHHHH", 0xFFFFFFFF, i_el, 20, 20, n, 0, 0, 0) + attrs
    tutup = struct.pack("<HHIII", 0x0103, 16, 24, baris, 0xFFFFFFFF) + struct.pack("<II", 0xFFFFFFFF, i_el)
    hasil = bytearray(man[:akhir_app]) + buka + tutup + man[akhir_app:]
    struct.pack_into("<I", hasil, 4, len(hasil))
    return bytes(hasil)


def axml_paket(man):
    try:
        return _axml_paket(man)
    except Exception:
        return ""


def pasang_pencatat(z, ganti, tambah):
    """Dipanggil _bangun_wadah untuk APK utama (berisi manifest + classes.dex): pasang Pencatat bila belum ada.
    ganti/tambah diubah di tempat. -> True bila dipasang."""
    if not SET.get("pencatat_log", True):
        return False
    try:
        nama = [i.filename for i in z.infolist()]
    except Exception:
        return False
    if "AndroidManifest.xml" not in nama or "classes.dex" not in nama:
        return False
    man = ganti.get("AndroidManifest.xml")
    if man is None:
        man = z.read("AndroidManifest.xml")
    try:
        strings = axml_string(man)
    except Exception:
        return False
    paket = axml_paket(man)
    if not paket:
        return False
    authority = paket + ".ngertilog"
    if KELAS_PENCATAT in strings or ".Pencatat" in strings:   # templat pembungkus: authority disesuaikan paketnya
        lama = [s for s in strings if s.endswith(".ngertilog") and s != authority]
        if lama:
            ganti["AndroidManifest.xml"] = axml_ganti_string(man, {lama[0]: authority})
        return False
    dex = dex_pencatat()
    if not dex:
        return False
    try:
        man_baru = axml_sisip_provider(man, KELAS_PENCATAT, authority)
    except (ValueError, struct.error, IndexError) as ex:
        print(f"  [Info] Pencatat log tidak dipasang ({ex}).")
        return False
    ada = {n for n in nama + list(tambah) if re.fullmatch(r"classes\d*\.dex", n)}
    k = 2
    while f"classes{k}.dex" in ada:
        k += 1
    ganti["AndroidManifest.xml"] = man_baru
    tambah[f"classes{k}.dex"] = dex
    print(f"  Pencatat log dipasang: bila game crash/macet, lognya ada di Download/NgertiGame/log_{paket}.txt.")
    return True


# ---- Pemulih game macet / crash: baca log, kenali penyebabnya, perbaiki, Inject (dan kemas APK) ulang ----
def file_pustaka_macet():
    return os.path.join(DIR_PUSTAKA, "pemulih_macet.json")


# Pemuat bundle yang sudah terbukti (dari laporan pengguna) memeriksa ukuran / isi bundle. Berlaku untuk semua game
# yang kodenya memuat nama kelas ini; pustaka di perangkat menambah sendiri dari log macet berikutnya.
PUSTAKA_MACET_BAWAAN = {
    "penanda_ukuran": ["RH2BundleResourceProvider"],
    "penanda_cek_isi": ["RH2BundleResourceProvider"],     # Rural Homecoming 2 (port HAJQK): "Content unpack was incomplete"
}


def pustaka_macet():
    try:
        with open(file_pustaka_macet(), encoding="utf-8") as f:
            d = json.load(f)
        d = d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        d = {}
    for k, v in PUSTAKA_MACET_BAWAAN.items():
        d[k] = list(dict.fromkeys(list(d.get(k) or []) + v))
    return d


def pustaka_macet_tambah(kunci, nilai):
    d = pustaka_macet()
    daftar = d.setdefault(kunci, [])
    if nilai and nilai not in daftar:
        daftar.append(nilai)
        os.makedirs(os.path.dirname(file_pustaka_macet()), exist_ok=True)
        simpan_json(file_pustaka_macet(), d)
        return True
    return False


def terapkan_file_asli(pr):
    """File game yang terbukti membuat game macet tetap memakai versi asli (dipanggil di akhir Inject).
    Unity dengan pemuat yang memeriksa isi bundle (proyek ini atau dikenali dari game lain): bundle terpisah yang
    diubah otomatis ikut memakai file asli."""
    n = 0
    if getattr(pr, "engine", "") == "UNITY":
        try:
            if unity_penanda_cek_isi(pr):
                fa0 = aturan_aman(pr).get("file_asli") or []
                baru = [r for r in _bundle_berubah(pr) if r not in fa0]
                if baru:
                    aturan_aman_ubah(pr, file_asli=fa0 + baru)
        except Exception:
            catat_galat_diam()
    for rel in aturan_aman(pr).get("file_asli") or []:
        for r in (rel, rel + ".manifest"):            # CRC di <bundle>.manifest ikut kembali ke aslinya
            p = os.path.join(pr.folder, r)
            a = pr._dest(p)
            if os.path.isfile(a) and os.path.isfile(p) and (os.path.getsize(a) != os.path.getsize(p) or _isi_beda(p, a)):
                shutil.copyfile(a, p)
                if r == rel:
                    n += 1
                    print(f"  {rel}: memakai file asli (pernah membuat game macet).")
    return n


def _kelas_pemuat(teks):
    """Nama kelas pemuat bundle buatan game di jejak galat log (mis. RH2BundleResourceProvider)."""
    return list(dict.fromkeys(re.findall(r"at\s+([A-Za-z_]\w*(?:BundleResourceProvider|Bundle\w*Loader|"
                                         r"ResourceProvider|AssetLoader|BundleManager|ContentProvider|"
                                         r"ContentLoader))[.+]", teks)))


def _berkas_kode(pr):
    """global-metadata.dat (il2cpp) dan .dll di folder Managed (Mono) -> [path]. Folder lain tidak dijelajahi isinya."""
    out = []
    for r, ds, fs in os.walk(pr.folder):
        ds[:] = [d for d in ds if not d.startswith(".") and d.lower() not in ("streamingassets", "aa", "res", "lib")]
        for f in fs:
            if f == "global-metadata.dat" or (f.lower().endswith(".dll") and "managed" in r.lower()):
                out.append(os.path.join(r, f))
    return out


def _cari_di_berkas(path, cari, potong=1 << 20):
    """Bytes mana dari `cari` yang ada di file -> set. Dibaca per potongan 1 MB (dengan tumpang tindih) supaya HP tidak
    kehabisan memori: dulu seluruh file (sampai 64 MB) dibaca sekaligus dan aplikasi bisa ditutup paksa oleh Android."""
    ada, sisa = set(), b""
    tumpang = max(len(c) for c in cari) - 1
    with open(path, "rb") as fh:
        while len(ada) < len(cari):
            blok = fh.read(potong)
            if not blok:
                break
            isi = sisa + blok
            ada.update(c for c in cari if c not in ada and c in isi)
            sisa = isi[-tumpang:] if tumpang > 0 else b""
    return ada


def penanda_di_kode(pr):
    """Penanda pemuat (pustaka bersama: penanda_ukuran + penanda_cek_isi) yang ada di kode game -> set nama.
    Satu kali pindai per proyek; diulang hanya bila daftar penanda bertambah."""
    d = pustaka_macet()
    semua = sorted({p for k in ("penanda_ukuran", "penanda_cek_isi") for p in d.get(k) or [] if p})
    if not semua:
        return set()
    at = aturan_aman(pr)
    if at.get("penanda_kode_dicari") == semua:
        return set(at.get("penanda_kode") or [])
    cari = {p.encode(): p for p in semua}
    kena = set()
    for path in _berkas_kode(pr):
        try:
            kena.update(cari[b] for b in _cari_di_berkas(path, list(cari)))
        except (OSError, MemoryError):
            continue
        if len(kena) == len(cari):
            break
    aturan_aman_ubah(pr, penanda_kode=sorted(kena), penanda_kode_dicari=semua)
    return kena


def _file_memuat(path, cari, potong=1 << 20):
    """Cari salah satu pola bytes di file sepotong demi sepotong (tidak memuat file utuh ke memori) -> pola atau None."""
    sambung = max(len(c) for c in cari) - 1
    try:
        with open(path, "rb") as fh:
            sisa = b""
            while True:
                blok = fh.read(potong)
                if not blok:
                    return None
                buf = sisa + blok
                for c in cari:
                    if c in buf:
                        return c
                sisa = buf[-sambung:] if sambung else b""
    except OSError:
        return None


def _kode_memuat(pr, penanda):
    """Ada penanda (nama kelas) di kode game (global-metadata.dat / *.dll)? -> nama penanda pertama atau None.
    Dibaca per potongan 1 MB: dulu tiap file dibaca sampai 64 MB sekaligus, dan di akhir Ambil teks (memori sedang
    penuh) aplikasi bisa ditutup paksa oleh Android."""
    penanda = [p for p in dict.fromkeys(penanda) if p]
    if not penanda:
        return None
    cari = {p.encode(): p for p in penanda}
    for r, _, fs in os.walk(pr.folder):
        for f in fs:
            if f == "global-metadata.dat" or f.lower().endswith(".dll"):
                kena = _file_memuat(os.path.join(r, f), list(cari))
                if kena:
                    return cari[kena]
    return None


def unity_penanda_cek_isi(pr):
    """Game memakai pemuat yang di game lain terbukti memeriksa ISI bundle (bukan hanya ukurannya) -> True.
    Hasilnya diingat di aturan aman proyek (cek_isi)."""
    at = aturan_aman(pr)
    if "cek_isi" in at or at.get("cek_isi_dicek"):
        return bool(at.get("cek_isi"))
    kena = _kode_memuat(pr, pustaka_macet().get("penanda_cek_isi", []))
    aturan_aman_ubah(pr, cek_isi_dicek=True, **({"cek_isi": True} if kena else {}))
    if kena:
        print(f"  Game ini memakai pemuat '{kena}' yang memeriksa isi bundle (dikenali dari game lain): bundle terpisah "
              "memakai file asli, teks di data utama game tetap diterjemahkan.")
    return bool(kena)


def unity_penanda_ketat(pr):
    """Kode game memuat penanda pemeriksa ukuran yang sudah dikenal dari game lain (pustaka bersama) -> True.
    Hasilnya diingat di aturan aman proyek."""
    at = aturan_aman(pr)
    if "ukuran_ketat" in at or at.get("penanda_dicek"):
        return bool(at.get("ukuran_ketat"))
    kena = bool(_kode_memuat(pr, pustaka_macet().get("penanda_ukuran", [])))
    aturan_aman_ubah(pr, penanda_dicek=True, **({"ukuran_ketat": True} if kena else {}))
    if kena:
        print("  Game ini memakai pemuat yang memeriksa ukuran file (dikenali dari game lain): ukuran dijaga ketat.")
    return kena


def folder_log_hp():
    dasar = os.environ.get("EXTERNAL_STORAGE") or "/storage/emulated/0"
    return os.path.join(dasar, "Download", "NgertiGame")


def paket_game(pr):
    """Nama paket Android game ini (APK asli yang dikemas ulang, atau APK hasil Porting/pembungkus)."""
    out = []
    f_info = os.path.join(pr.folder, APK_INFO)
    if os.path.isfile(f_info):
        try:
            with zipfile.ZipFile(baca_json(f_info)["apk"]) as z:
                p = axml_paket(z.read("AndroidManifest.xml"))
                if p:
                    out.append(p)
        except Exception:
            pass
    try:
        out.append(nama_paket_game(pr.nama))
    except Exception:
        pass
    return list(dict.fromkeys(out))


def cari_log_game(pr, folder=None):
    """-> daftar path log terbaru untuk game ini (log sekarang dulu, lalu log peluncuran sebelumnya)."""
    calon = []
    for d in [folder or folder_log_hp()] + [os.path.join(os.path.dirname(os.path.dirname(folder_log_hp())),
                                                         "Android", "data", p, "files") for p in paket_game(pr)]:
        try:
            for f in os.listdir(d):
                if f.startswith("log_") and f.endswith(".txt"):
                    calon.append(os.path.join(d, f))
        except OSError:
            continue
    paket = paket_game(pr)
    cocok = [p for p in calon if any(os.path.basename(p).startswith(f"log_{k}") for k in paket)]
    if not cocok and calon:
        baru = max(calon, key=os.path.getmtime)
        if time.time() - os.path.getmtime(baru) < 86400:
            cocok = [baru]
    return sorted(cocok, key=lambda p: ("_sebelumnya" in p, -os.path.getmtime(p)))


def _baca_log(path, maks=3 << 20):
    with open(path, "rb") as f:
        f.seek(0, 2)
        n = f.tell()
        f.seek(max(0, n - maks))
        return f.read().decode("utf-8", "replace")


_RE_BARIS_GALAT = re.compile(r"(?:\s[EF]\s|Exception|Error|error|FATAL|failed|Failed|not found|Not Found|Cannot|Could not)")
_RE_KUTIP_LOG = re.compile(r"'([^'\n]{2,120})'|\"([^\"\n]{2,120})\"|`([^`\n]{2,120})`")


def _entri_dipakai_sebagai_kunci(es, teks):
    """Terjemahan yang muncul utuh di baris galat log (dalam kutip atau sebagai nama file) -> [indeks entri]."""
    peta = {}
    for i, e in enumerate(es):
        t = (e.get("translation") or "").strip()
        if len(t) >= 2 and t != (e.get("original") or "").strip() and "\n" not in t:
            for k in dict.fromkeys((t, _tanpa_tag(t))):
                if len(k) >= 2:
                    peta.setdefault(k, []).append(i)
    if not peta:
        return []
    kena = set()
    for b in teks.splitlines():
        if not _RE_BARIS_GALAT.search(b):
            continue
        for m in _RE_KUTIP_LOG.finditer(b):
            k = next(x for x in m.groups() if x)
            for kand in (k, os.path.splitext(os.path.basename(k))[0]):
                kena.update(peta.get(kand.strip(), []))
        for m in re.finditer(r"[\w./\\-]+\.(?:png|jpg|ogg|m4a|wav|json|txt|ks|rpy|asset|prefab|bundle)\b", b):
            kena.update(peta.get(os.path.splitext(os.path.basename(m.group(0)))[0], []))
    return sorted(kena)


def _rel_berubah(pr, akhiran):
    """File game hasil Inject yang namanya berakhiran `akhiran` -> jalur relatif terhadap folder game."""
    akhiran = akhiran.replace("\\", "/")
    for p, _a in berkas_diubah(pr):
        r = os.path.relpath(p, pr.folder).replace("\\", "/")
        if r == akhiran or r.endswith("/" + akhiran):
            return r
    return None


def _kembalikan(es, idx, alasan):
    for i in idx:
        lama = es[i].get("translation") or ""
        if lama.strip() and lama != es[i]["original"]:
            es[i]["tl_sebelum_aman"] = lama               # bisa dikembalikan: batalkan_langkah_aman
            catat_riwayat(es[i], lama, "sebelum pemulih")
        es[i]["translation"] = es[i]["original"]
        es[i]["tanda"] = "kunci"
        es[i]["aman_asli"] = alasan


from urllib.parse import unquote

_RE_PLUGIN_LOG = re.compile(r"js/plugins/([^\s:?()'\"]+?)\.js(?:\?[^\s:)]*)?(?::(\d+))?")


def _pulih_rpgm_plugin(pr, es, teks, hasil):
    """Galat di kode plugin RPG Maker MV/MZ (Cannot read property, is not a function, ...): plugin yang disebut di log memakai
    nilai yang berubah. Yang dikembalikan hanya milik plugin itu: file .js-nya, parameternya, lalu notetag yang dibacanya."""
    nama = list(dict.fromkeys(unquote(m.group(1)) for m in _RE_PLUGIN_LOG.finditer(teks)))[:4]
    if not nama:
        return
    fa = list(aturan_aman(pr).get("file_asli") or [])
    try:
        arr = plugins_js_baca(pr.cadangkan(ci(ci(pr.root, "js"), "plugins.js")))[1]
    except (OSError, ValueError, TypeError):
        arr = []
    nomor = {str(i): str(p.get("name", "")) for i, p in enumerate(arr) if isinstance(p, dict)}
    for nm in nama:
        ubah = lambda e: (e.get("translation") or "").strip() not in ("", (e.get("original") or "").strip())
        rel = _rel_berubah(pr, f"js/plugins/{nm}.js")
        if rel and rel not in fa and any(ubah(e) and str(e.get("file", "")).endswith(f"js/plugins/{nm}.js") for e in es):
            fa.append(rel)
            aturan_aman_ubah(pr, file_asli=fa)
            hasil["tindakan"].append(f"plugin {nm} berhenti karena galat: {rel} memakai file asli")
            return
        idx = [i for i, e in enumerate(es) if ubah(e) and str(e.get("file", "")).endswith("js/plugins.js")
               and nomor.get(str(e.get("path", "")).split("/")[0]) == nm]
        if idx:
            _kembalikan(es, idx, "kunci")
            hasil["tindakan"].append(f"plugin {nm} berhenti karena galat: {len(idx)} teks di parameternya dikembalikan ke asli")
            return
        f = _js_berkas_plugin(pr, nm)
        src = _baca(pr.cadangkan(f), encoding="utf-8-sig", errors="replace") if f else ""
        idx = [i for i, e in enumerate(es) if ubah(e) and NOTE_SEP in str(e.get("path", "")) and
               re.search(r"(?<!\w)" + re.escape(e["path"].split(NOTE_SEP)[1]) + r"(?!\w)", src)]
        if idx:
            _kembalikan(es, idx, "kunci")
            hasil["tindakan"].append(f"plugin {nm} berhenti karena galat: {len(idx)} teks di notetag yang dibacanya dikembalikan ke asli")
            return


def _pulih_rpgm_muat(pr, es, teks, hasil):
    """'Failed to load: img/pictures/X.png': nama file ikut diterjemahkan, atau filenya memang tidak ada di game."""
    hilang = []
    for m in _RE_GAGAL_MUAT.finditer(teks):
        rel = unquote(m.group(1)).replace("\\", "/")
        if rel in hilang or len(hilang) >= 20:
            continue
        hilang.append(rel)
        nm = os.path.splitext(os.path.basename(rel))[0].strip()
        idx = [i for i, e in enumerate(es) if (e.get("translation") or "").strip() == nm != (e.get("original") or "").strip()]
        if idx:
            _kembalikan(es, idx, "kunci")
            hasil["tindakan"].append(f"'{nm[:40]}' dipakai game sebagai nama file: {len(idx)} teks dikembalikan ke asli")
            continue
        ubah = _rel_berubah(pr, rel)
        if ubah:
            fa = aturan_aman(pr).get("file_asli") or []
            if ubah not in fa:
                aturan_aman_ubah(pr, file_asli=fa + [ubah])
                hasil["tindakan"].append(f"{ubah} memakai file asli")
            continue
        d, bagian = pr.root, rel.split("/")
        for b in bagian[:-1]:
            d = ci(d, b) if d else None
        ada = os.listdir(d) if d and os.path.isdir(d) else []
        batang = os.path.splitext(bagian[-1])[0]
        mirip = next((x for x in ada if os.path.splitext(x)[0].lower() == batang.lower()), None)
        if mirip is None:
            hasil["luar"] = f"File {rel} tidak ada di folder game, juga sebelum diterjemahkan. Salin lagi game aslinya secara utuh."
        elif os.path.splitext(mirip)[0] != batang:
            hasil["luar"] = (f"Game meminta {rel}, tetapi nama filenya {mirip}. Di Android huruf besar dan kecil dibedakan: "
                             "samakan nama filenya, lalu buat APK lagi.")


def _pulih_rpgm_sintaks(pr, hasil):
    """File .js hasil Inject yang sintaksnya rusak (aslinya sah) memakai file asli."""
    fa = list(aturan_aman(pr).get("file_asli") or [])
    for p, asli in berkas_diubah(pr):
        rel = os.path.relpath(p, pr.folder).replace("\\", "/")
        if not rel.lower().endswith(".js") or rel in fa:
            continue
        try:
            rusak = js_cek(_baca(p, encoding="utf-8-sig", errors="replace"))
            if rusak and not js_cek(_baca(asli, encoding="utf-8-sig", errors="replace")):
                fa.append(rel)
                aturan_aman_ubah(pr, file_asli=fa)
                hasil["tindakan"].append(f"{rel} rusak ({rusak}): memakai file asli")
        except OSError:
            continue


_RE_GAGAL_MUAT = re.compile(r"(?:Failed to load|Loading Error|gagal memuat \w+)[:\s]+(?:https?://[^/\s]+/|file:///\S*?/(?=(?:img|audio|data|movies|fonts)/))?"
                            r"(?:www/)?((?:img|audio|movies|fonts)/[^\n\"'<>?]+?\.\w{2,5})(?=[\s\"'?)]|$)", re.I | re.M)
ATURAN_MACET = (
    ("ukuran", r"Content unpack was incomplete|unpack(?:ed)? size mismatch|[Ss]ize mismatch|file size (?:does not match|mismatch)",
     "Game memeriksa ukuran file bundle yang berubah setelah diterjemahkan"),
    ("crc", r"CRC [Mm]ismatch|CRC (?:check )?failed",
     "Game memeriksa CRC (sidik jari) bundle"),
    ("bundle", r"Unable to read header from archive file|Failed to decompress data for the AssetBundle|"
               r"Failed to read data for the AssetBundle|The AssetBundle '[^']*' can't be loaded",
     "Bundle Unity hasil terjemahan tidak bisa dibuka game"),
    ("renpy", r'File "game/([^"]+\.rpy)", line (\d+)', "Skrip Ren'Py galat di baris yang diterjemahkan"),
    ("rpgm_muat", _RE_GAGAL_MUAT.pattern, "Game tidak menemukan file gambar/suara yang dimintanya"),
    ("rpgm_plugin", r"(?:TypeError|ReferenceError|RangeError|Cannot read propert(?:y|ies)|is not a function|is not defined|"
                    r"SyntaxError: [^\n]*JSON)[^\n]*(?:\n[^\n]*){0,6}?js/plugins/[^\n]+?\.js",
     "Plugin RPG Maker berhenti karena galat"),
    ("rpgm_sintaks", r"(?:SyntaxError: [^\n]*(?:\n[^\n]*){0,2}?js/(?:plugins/)?[^\n]+?\.js)|(?:js/plugins/[^\n]+?\.js:\d+[^\n]*\n?[^\n]*SyntaxError)",
     "File skrip (.js) game rusak"),
    ("json", r"SyntaxError: (?:Unexpected token|JSON\.parse|Unexpected end of JSON)", "File data JSON rusak"),
    ("unity_mulai", r"NullReferenceException[\s\S]{0,400}?at Naninovel\.\w+\.(?:LoadServiceState|InitializeService|"
     r"PerformPostEngineInitialization)\w*",
     "Naninovel gagal mulai (error saat engine memuat layanannya, layar 'Preparing the game' tidak selesai)"),
    ("unity_kunci", _RE_UNITY_MULAI.pattern,
     "Kode game tidak menemukan nama atau kolom yang dicarinya saat mulai (ikut diterjemahkan)"),
)


def diagnosa_macet(teks):
    """-> [(id, judul, cocokan pertama)] urut kemunculan."""
    out = []
    for kid, pola, judul in ATURAN_MACET:
        m = re.search(pola, teks, re.I | re.M if kid == "rpgm_muat" else 0)
        if m:
            out.append((kid, judul, m))
    return sorted(out, key=lambda x: x[2].start())


_LANGKAH_AMAN = (
    ("label", "label menu/tombol pendek di luar dialog"),
    ("ai_pilah", "teks yang diambil dari field tambahan (AI pemilah)"),
    ("non_dialog", "semua teks selain dialog cerita"),
)


def _idx_langkah(es, langkah):
    out = []
    for i, e in enumerate(es):
        t, o = (e.get("translation") or ""), (e.get("original") or "")
        if not t.strip() or t == o or e.get("sumber") == "manual":
            continue
        dialog = ((e.get("kind") or "") in ("dialog", "dialogue", "scroll", "choices")
                  or bool(re.search(r"[.!?…。！？」』\"]\s*$", o.strip())) or o.strip().count(" ") >= 3)   # kalimat
        if langkah == "label" and not dialog and len(o.strip()) <= 30 and o.count(" ") <= 2:
            out.append(i)
        elif langkah == "ai_pilah" and e.get("ai_pilah"):
            out.append(i)
        elif langkah == "non_dialog" and not dialog:
            out.append(i)
    return out


_RE_DATA_UTAMA = re.compile(r"(?:^|/)(?:bin/)?(?:Data|[^/]+_Data)/(?:data\.unity3d|globalgamemanagers|level\d+|"
                            r"sharedassets|resources\.assets|Managed/)")


def _bundle_berubah(pr):
    """Bundle Unity terpisah (bukan data utama game di Data/ atau *_Data/) yang diubah Inject -> [rel]."""
    out = []
    for p, _a in berkas_diubah(pr):
        r = os.path.relpath(p, pr.folder).replace("\\", "/")
        if _RE_DATA_UTAMA.search(r):
            continue
        try:
            with open(p, "rb") as fh:
                if fh.read(8) != b"UnityFS\0":
                    continue
        except OSError:
            continue
        out.append(r)
    return out


NAMA_BAHASA_GAME = {"Jepang": "日本語 / Japanese", "Mandarin": "中文 / Chinese", "Korea": "한국어 / Korean",
                    "Inggris": "English", "Indonesia": "Bahasa Indonesia"}


def _kalimat(o):
    """Teks yang jelas kalimat (bukan nama variabel/aset) -> True."""
    o = (o or "").strip()
    if not o or tampak_pengenal(o):
        return False
    return bool(JP.search(o) or HANGUL.search(o)) or len(re.findall(r"[A-Za-z']+", o)) >= 3


def cek_file_terkunci(pr, entries, bahasa=None):
    """Unity: kalimat bahasa sumber yang berada di file yang tidak boleh diubah (pemuat game memeriksa isi bundle, atau
    file_asli dari pemulih). Bila sebagian besar terkunci -> {"pilih", "saran", "pesan", "judul", "catatan", ...}
    dengan saran bahasa lain yang kalimatnya ada di file aman (slot bahasa itu diisi teks Indonesia). None bila aman."""
    if getattr(pr, "engine", "") != "UNITY" or not entries:
        return None
    at = aturan_aman(pr)
    fa = set(at.get("file_asli") or [])
    try:
        cek_isi = unity_penanda_cek_isi(pr)
    except Exception:
        cek_isi = bool(at.get("cek_isi"))
    if not fa and not cek_isi:
        return None
    pilih_set = SET.get("bahasa_sumber")
    pilih = bahasa or (pilih_set if pilih_set in BAHASA_SUMBER else deteksi_bahasa(entries))
    hit, file_kunci = {}, Counter()
    for e in entries:
        if e.get("tanda") == "kunci" or e.get("kind") == "lolos" or not _kalimat(e.get("original")):
            continue
        rel = (e.get("file") or "").split("::", 1)[0].replace("\\", "/")
        if not rel:
            continue
        kunci = rel in fa or (cek_isi and not _RE_DATA_UTAMA.search(rel) and
                              not rel.endswith(("global-metadata.dat", ".dll")))
        b = deteksi_bahasa_teks(e["original"])
        if b == "?":
            continue
        h = hit.setdefault(b, [0, 0])
        h[0 if kunci else 1] += 1
        if kunci and b == pilih:
            file_kunci[rel] += 1
    t, b_ = hit.get(pilih, [0, 0])
    if t < 20 or t < b_:
        if t:
            print(f"  [Info] {t} kalimat {pilih} ada di file yang isinya diperiksa game "
                  f"({', '.join(f for f, _ in file_kunci.most_common(2))}); file itu tetap memakai aslinya.")
        return None
    lain = sorted(((v[1], k) for k, v in hit.items() if k != pilih and k in BAHASA_SUMBER), reverse=True)
    saran = lain[0][1] if lain and lain[0][0] >= max(20, t // 2) else None
    files = ", ".join(os.path.basename(f) for f, _ in file_kunci.most_common(2))
    pesan = (f"{t} kalimat {pilih} ada di file yang isinya diperiksa game ({files}); file itu harus tetap asli, jadi "
             f"kalimat tersebut tidak akan tampil terjemahannya. Hanya {b_} kalimat {pilih} yang bisa masuk ke game.")
    if saran:
        pesan += (f" Game ini juga punya teks {saran} ({lain[0][0]} kalimat) di file yang aman: ganti Bahasa sumber ke "
                  f"{saran}, terjemahkan, lalu di setelan game pilih bahasa {NAMA_BAHASA_GAME.get(saran, saran)}. "
                  "Teks Indonesia akan tampil di slot bahasa itu.")
    else:
        pesan += " Game tidak punya bahasa lain di file yang aman, jadi bagian ini tetap berbahasa asli."
    return {"pilih": pilih_set, "bahasa": pilih, "saran": saran, "pesan": pesan, "terkunci": t, "bisa": b_,
            "judul": "Sebagian besar teks ada di file yang dikunci game",
            "catatan": (f"Sesudah diganti, tekan Terjemahkan lagi, lalu pilih bahasa "
                        f"{NAMA_BAHASA_GAME.get(saran, saran)} di setelan game." if saran else
                        "Menu dan teks di file lain tetap diterjemahkan.")}


def _sidik_terjemahan(es):
    """Sidik singkat isi terjemahan proyek, untuk tahu apakah terjemahan berubah sejak langkah aman terakhir."""
    import hashlib
    h = hashlib.sha1()
    for e in es:
        t = e.get("translation") or ""
        if t and t != e.get("original"):
            h.update(f"{e.get('file')}|{e.get('path')}|{t}\n".encode("utf-8", "replace"))
    return h.hexdigest()[:16]


def log_ke_asli(teks, es):
    """Teks terjemahan yang muncul di log (mis. pesan galat game sendiri yang ikut diterjemahkan:
    'Ekstraksi konten tidak lengkap') dikembalikan ke aslinya ('Content unpack was incomplete'), supaya aturan
    pemulih tetap mengenali penyebabnya."""
    ganti = {}
    for e in es:
        t, o = (e.get("translation") or "").strip(), (e.get("original") or "").strip()
        if len(t) >= 8 and t != o and "\n" not in t and t in teks:
            ganti[t] = o
    for t in sorted(ganti, key=len, reverse=True):
        teks = teks.replace(t, ganti[t] + " [diterjemahkan: " + t + "]")
    return teks


def batalkan_langkah_aman(pr):
    """Kembalikan terjemahan yang dulu diganti teks asli oleh pemulih (langkah aman / teks kunci) -> jumlah."""
    data = muat_entries(pr)
    n = 0
    for e in data["entries"]:
        if e.get("aman_asli") and e.get("tanda") == "kunci":
            e.pop("tanda", None)
            e.pop("aman_asli", None)
            e["translation"] = e.pop("tl_sebelum_aman", "") or ""   # kosong = diterjemahkan lagi oleh Terjemahkan
            n += 1
    if n:
        simpan_teks(pr, data)
    aturan_aman_ubah(pr, langkah_aman=None, unity_mulai=None, koma_tabel=None)
    print(f"{n} baris yang dikembalikan pemulih dibuka lagi (terjemahan lama dipulihkan bila tersimpan; "
          "yang kosong ikut diterjemahkan saat Terjemahkan). Jalankan Inject lagi.")
    return n


# ---- Diagnosis AI: dipakai bila aturan bawaan tidak mengenali log. AI hanya MEMILIH dari tindakan yang bisa
# dijalankan aplikasi (tidak menulis kode / file sendiri). Tindakan yang terbukti berhasil (pola lognya hilang setelah
# diperbaiki) disimpan di pustaka bersama, jadi game lain dengan galat yang sama langsung diperbaiki tanpa AI.
TINDAKAN_AI = {
    "UKURAN_KETAT": "jaga ukuran tiap file/bundle sama persis dengan aslinya (untuk pemuat yang memeriksa ukuran/CRC)",
    "BUNDLE_ASLI": "semua bundle Unity terpisah yang diubah memakai file asli (teks di data utama game tetap diterjemahkan)",
    "FILE_ASLI": "satu file game memakai versi asli; argumen = jalur file dari DAFTAR FILE DIUBAH",
    "TEKS_ASLI": "kembalikan teks yang dipakai kode game sebagai nama/kunci; argumen = teks asli PERSIS seperti di log",
    "LANGKAH_AMAN": "penyebab tidak jelas: kembalikan teks bertahap (label/nama dulu, lalu teks bukan dialog)",
    "HAPUS_DATA": "bukan karena terjemahan: data/simpanan lama game rusak; pengguna menghapus data game lalu membuka lagi",
    "TIDAK_BISA": "tidak bisa diperbaiki dari terjemahan (mis. game asli juga gagal, butuh perangkat/versi lain)",
}
_TANPA_INJECT = ("HAPUS_DATA", "TIDAK_BISA", "LANGKAH_AMAN")
_TANDA_PROMPT_MACET = "Kamu mendiagnosis game yang macet/crash setelah diterjemahkan NgertiGame."


def _pola_layak(pola, teks):
    """Pola yang diusulkan AI dipakai hanya bila potongan PERSIS dari log dan cukup khas (bukan alamat/angka)."""
    pola = (pola or "").strip().strip("`'\"")
    if not 12 <= len(pola) <= 160 or pola not in teks:
        return None
    if len(re.sub(r"[0-9a-fA-Fx:.\s-]", "", pola)) < 8:
        return None
    return pola


def _parse_ai_macet(jawab):
    out = {}
    for b in (jawab or "").splitlines():
        m = re.match(r"\s*(PENYEBAB|TINDAKAN|ARGUMEN|POLA|PENJELASAN)\s*:\s*(.*)$", b, re.I)
        if m:
            out.setdefault(m.group(1).upper(), m.group(2).strip())
    t = (out.get("TINDAKAN") or "").upper().split()
    out["TINDAKAN"] = t[0] if t and t[0] in TINDAKAN_AI else ""
    return out


def _jalankan_tindakan(pr, es, kode, arg, teks, hasil):
    """Tindakan dari daftar TINDAKAN_AI -> True bila ada yang diubah (perlu Inject ulang)."""
    at = aturan_aman(pr)
    fa0 = at.get("file_asli") or []
    if kode == "UKURAN_KETAT":
        if not at.get("ukuran_ketat"):
            aturan_aman_ubah(pr, ukuran_ketat=True)
            hasil["tindakan"].append("ukuran file dijaga sama persis dengan aslinya")
            return True
        kode = "BUNDLE_ASLI"                                # sudah dijaga: naik satu tingkat
    if kode == "BUNDLE_ASLI":
        baru = [r for r in _bundle_berubah(pr) if r not in fa0]
        if baru:
            aturan_aman_ubah(pr, file_asli=fa0 + baru, cek_isi=True)
            hasil["tindakan"].append("bundle terpisah yang diubah memakai file asli: " + ", ".join(baru[:4]))
            return True
        return False
    if kode == "FILE_ASLI" and arg:
        rel = _rel_berubah(pr, arg.strip().lstrip("/")) or _rel_berubah(pr, os.path.basename(arg.strip()))
        if rel and rel not in fa0:
            aturan_aman_ubah(pr, file_asli=fa0 + [rel])
            hasil["tindakan"].append(f"{rel} memakai file asli")
            return True
        return False
    if kode == "TEKS_ASLI" and arg and es:
        arg = arg.strip().strip("'\"")
        if len(arg) >= 2 and arg in teks:
            idx = [i for i, e in enumerate(es) if (e.get("original") or "").strip() == arg
                   and (e.get("translation") or "").strip() not in ("", arg)]
            if idx:
                _kembalikan(es, idx, "kunci")
                hasil["tindakan"].append(f"{len(idx)} teks '{arg[:30]}' (dipakai kode game) dikembalikan ke asli")
                return True
    return False


def _daftar_diubah(pr, maks=40):
    out = []
    for p, a in berkas_diubah(pr):
        try:
            out.append(f"{os.path.relpath(p, pr.folder)} ({fmt_ukuran(os.path.getsize(a))} -> "
                       f"{fmt_ukuran(os.path.getsize(p))})")
        except OSError:
            out.append(os.path.relpath(p, pr.folder))
    return out[:maks]


def _tanya_ai_macet(pr, teks, riwayat):
    teks = buang_derau_log(teks)
    inti = ringkas_log(teks, 9000) if "ringkas_log" in globals() else teks[-9000:]
    if not inti.strip():
        return {}
    at = aturan_aman(pr)
    keadaan = ", ".join(k for k in ("ukuran_ketat", "cek_isi") if at.get(k)) or "-"
    if at.get("file_asli"):
        keadaan += "; file asli: " + ", ".join(at["file_asli"][:8])
    gagal = "".join(f"- {r['tindakan']} {r.get('argumen', '')} (pola '{r.get('pola', '')[:60]}') -> game TETAP macet\n"
                    for r in riwayat if r.get("hasil") == "gagal") or "- (belum ada)\n"
    menu = "".join(f"- {k}: {v}\n" for k, v in TINDAKAN_AI.items())
    prompt = (_TANDA_PROMPT_MACET + " Pesan galat yang ikut diterjemahkan sudah dikembalikan ke aslinya.\n"
              f"Engine: {pr.engine}\nPerlindungan yang sudah aktif: {keadaan}\n"
              "DAFTAR FILE DIUBAH (ukuran asli -> sekarang):\n" + ("\n".join(_daftar_diubah(pr)) or "-") +
              "\nTindakan yang sudah dicoba:\n" + gagal +
              "\nPilih SATU tindakan yang paling mungkin memperbaiki, HANYA dari daftar ini:\n" + menu +
              "\nJawab persis 5 baris, tanpa teks lain:\nPENYEBAB: <1 kalimat bahasa Indonesia sederhana>\n"
              "TINDAKAN: <kode dari daftar>\nARGUMEN: <jalur file / teks asli, atau ->\n"
              "POLA: <potongan PERSIS dari log (12-160 huruf) yang khas untuk galat ini, tanpa alamat memori/angka acak>\n"
              "PENJELASAN: <cara menanggulangi, maks 2 kalimat>\n"
              "Jangan memilih tindakan yang sudah gagal. Jangan mengarang nama file yang tidak ada di daftar.\n\nLOG:\n" + inti)
    try:
        siapkan_kolam()
        jawab, _label, st = panggil_ai(prompt, suhu=0.1)
    except Exception:
        catat_galat_diam()
        return {}
    return _parse_ai_macet(jawab) if st == "OK" else {}


def _diagnosa_belajar(pr, es, teks, hasil):
    """Aturan hasil belajar (pustaka bersama), lalu AI. -> True bila ada perubahan yang perlu Inject ulang;
    None bila tidak ada keputusan (lanjut ke langkah aman)."""
    at = aturan_aman(pr)
    riwayat = list(at.get("riwayat_ai") or [])
    # 1) tindakan sebelumnya: pola galatnya hilang -> terbukti, simpan untuk semua game; masih ada -> gagal
    for r in riwayat:
        if r.get("hasil") == "dicoba":
            r["hasil"] = "gagal" if r.get("pola") and r["pola"] in teks else "berhasil"
            if r["hasil"] == "berhasil" and r.get("pola") and r["tindakan"] not in _TANPA_INJECT[1:]:
                d = pustaka_macet()
                d_ai = [x for x in d.get("aturan_belajar") or [] if x.get("pola") != r["pola"]]
                d_ai.append({k: r.get(k) for k in ("pola", "tindakan", "argumen", "penyebab", "engine")})
                d["aturan_belajar"] = d_ai[-200:]
                os.makedirs(os.path.dirname(file_pustaka_macet()), exist_ok=True)
                simpan_json(file_pustaka_macet(), d)
                print(f"  Perbaikan sebelumnya berhasil ({r['tindakan']}): disimpan, game lain dengan galat yang sama "
                      "langsung diperbaiki.")
    gagal = {(r["tindakan"], r.get("argumen") or "") for r in riwayat if r.get("hasil") == "gagal"}
    # 2) aturan yang sudah terbukti di game lain
    for a in reversed(pustaka_macet().get("aturan_belajar") or []):
        if a.get("pola") and a["pola"] in teks and (a.get("engine") in (None, pr.engine)) and \
                (a["tindakan"], a.get("argumen") or "") not in gagal:
            arg = a.get("argumen") or ""
            print(f"  [!] Dikenali dari perbaikan yang berhasil sebelumnya: {a.get('penyebab') or a['pola'][:80]}")
            if _jalankan_tindakan(pr, es, a["tindakan"], os.path.basename(arg) if a["tindakan"] == "FILE_ASLI" else arg,
                                  teks, hasil):
                riwayat.append(dict(a, hasil="dicoba", sumber="pustaka"))
                aturan_aman_ubah(pr, riwayat_ai=riwayat[-30:])
                hasil["temuan"].append(a.get("penyebab") or "galat yang pernah diperbaiki")
                return True
    # 3) tanya AI (sekali per galat; jawaban yang sama tidak diulang)
    if not ada_key_ai():
        aturan_aman_ubah(pr, riwayat_ai=riwayat[-30:])
        return None
    print("  Aturan bawaan tidak mengenali log ini: AI membaca log & mencari penyebabnya…")
    j = _tanya_ai_macet(pr, teks, riwayat)
    kode, arg = j.get("TINDAKAN", ""), (j.get("ARGUMEN") or "").strip()
    if arg in ("-", "—"):
        arg = ""
    if not kode:
        print("  [Info] AI tidak memberi jawaban yang bisa dipakai; lanjut ke langkah aman.")
        aturan_aman_ubah(pr, riwayat_ai=riwayat[-30:])
        return None
    pola = _pola_layak(j.get("POLA"), buang_derau_log(teks))
    hasil["ai"] = {"penyebab": j.get("PENYEBAB", ""), "tindakan": kode, "argumen": arg, "penjelasan": j.get("PENJELASAN", "")}
    hasil["temuan"].append("AI: " + (j.get("PENYEBAB") or kode))
    print(f"  [AI] Penyebab: {j.get('PENYEBAB') or '-'}\n       Tindakan: {kode}{' ' + arg if arg else ''}")
    if j.get("PENJELASAN"):
        print(f"       {j['PENJELASAN']}")
    catat = {"pola": pola, "tindakan": kode, "argumen": arg, "penyebab": j.get("PENYEBAB", ""), "engine": pr.engine,
             "hasil": "dicoba", "sumber": "ai"}
    if (kode, arg) in gagal:
        print("  [Info] Tindakan itu sudah pernah dicoba dan gagal; lanjut ke langkah aman.")
        aturan_aman_ubah(pr, riwayat_ai=riwayat[-30:])
        return None
    if kode in ("HAPUS_DATA", "TIDAK_BISA"):
        riwayat.append(catat)
        aturan_aman_ubah(pr, riwayat_ai=riwayat[-30:])
        hasil["saran"] = kode
        if kode == "HAPUS_DATA":
            print("  Saran: hapus data game (Setelan HP > Aplikasi > game > Penyimpanan > Hapus data), lalu buka lagi. "
                  "File game tidak diubah.")
        else:
            print("  Masalah ini tidak bisa diperbaiki lewat terjemahan. Coba 'Tes APK tanpa terjemahan': bila game asli "
                  "juga gagal, penyebabnya di port/perangkat.")
        return False
    if kode == "LANGKAH_AMAN":
        aturan_aman_ubah(pr, riwayat_ai=riwayat[-30:])
        return None
    if _jalankan_tindakan(pr, es, kode, arg, teks, hasil):
        riwayat.append(catat)
        aturan_aman_ubah(pr, riwayat_ai=riwayat[-30:])
        return True
    print("  [Info] Tindakan AI tidak bisa dijalankan di proyek ini (file/teks tidak ada); lanjut ke langkah aman.")
    catat["hasil"] = "gagal"
    riwayat.append(catat)
    aturan_aman_ubah(pr, riwayat_ai=riwayat[-30:])
    return None


_RE_CRC_UNITY = re.compile(r"CRC Mismatch\. Provided ([0-9a-f]{1,8}), calculated [0-9a-f]{1,8} from data\. Will not load "
                           r"AssetBundle '([^'\n]+)'", re.I)


def _pulih_crc_unity(pr, teks, hasil):
    """Pesan CRC bawaan Unity menyebut bundle dan angka di katalog dengan persis. Pertama kali: angka itu dimatikan di
    katalog saat Inject (terjemahan tetap dipakai). Bila bundle yang sama masih ditolak: bundle itu memakai file asli."""
    temu = {os.path.basename(nm): int(a, 16) for a, nm in _RE_CRC_UNITY.findall(teks)}
    at = aturan_aman(pr)
    lama = dict(at.get("crc_katalog") or {})
    ulang = [rel for rel in (_rel_berubah(pr, nm) for nm in temu if nm in lama) if rel]
    baru = {nm: a for nm, a in temu.items() if nm not in lama}
    if baru:
        aturan_aman_ubah(pr, crc_katalog={**lama, **baru})
        hasil["tindakan"].append("sidik jari (CRC) " + ", ".join(list(baru)[:3]) + " dimatikan di katalog game")
    if ulang:
        aturan_aman_ubah(pr, file_asli=list(dict.fromkeys((at.get("file_asli") or []) + ulang)))
        hasil["tindakan"].append(", ".join(ulang[:4]) + " memakai file asli")
    return bool(temu)


def pulihkan_dari_log(pr, path=None, kemas=True):
    """Tombol 'Game macet / crash': baca log game, kenali penyebabnya, perbaiki tanpa ditanya, lalu Inject ulang
    (dan kemas APK bila game dari APK). -> {"log", "temuan", "tindakan", "langkah_aman"}."""
    print(f"\n== PEMULIH GAME MACET: {pr.nama} ==")
    if path:
        logs = [path]
    else:
        logs = cari_log_game(pr)
    teks = ""
    for p in logs[:2]:
        try:
            teks += _baca_log(p) + "\n"
            print(f"  Log dibaca: {p}")
        except OSError:
            continue
    hasil = {"log": logs[:2], "temuan": [], "tindakan": [], "langkah_aman": None, "ai": None, "saran": None}
    if not teks.strip():
        print("  Log game belum ada. Buka gamenya sekali sampai macet/crash (APK dari NgertiGame menulis lognya sendiri ke "
              f"{folder_log_hp()}), lalu tekan tombol ini lagi. Atau pilih file log sendiri.")
        return hasil
    data = muat_entries(pr)
    es = data["entries"] if data else []
    teks = log_ke_asli(teks, es)          # pesan galat game yang ikut diterjemahkan -> teks aslinya
    temuan = diagnosa_macet(teks)
    for kid, judul, m in temuan:
        hasil["temuan"].append(judul)
        print(f"  [!] {judul}\n      Baris log: {teks[max(0, m.start() - 0):m.end() + 60].splitlines()[0][:160]}")
        if kid == "crc" and _pulih_crc_unity(pr, teks, hasil):
            continue
        if kid in ("ukuran", "crc"):
            if not aturan_aman(pr).get("ukuran_ketat"):
                aturan_aman_ubah(pr, ukuran_ketat=True)
                hasil["tindakan"].append("ukuran file dijaga sama persis dengan aslinya")
            else:
                # ukuran sudah dijaga sama tetapi game tetap menolak: pemuatnya memeriksa isi bundle (hash), jadi
                # bundle yang dibongkar pemuat itu memakai file asli (teks di data utama game tetap diterjemahkan)
                fa0 = aturan_aman(pr).get("file_asli") or []
                baru = [r for r in _bundle_berubah(pr) if r not in fa0]
                aturan_aman_ubah(pr, cek_isi=True)
                for kls in _kelas_pemuat(teks):
                    if pustaka_macet_tambah("penanda_cek_isi", kls):
                        print(f"      Penanda '{kls}' disimpan: game lain dengan pemuat yang sama otomatis memakai bundle asli.")
                if baru:
                    aturan_aman_ubah(pr, file_asli=list(dict.fromkeys(fa0 + baru)))
                    hasil["tindakan"].append("game memeriksa isi bundle, bukan hanya ukurannya: " + ", ".join(baru[:4]) +
                                             " memakai file asli")
            for kls in _kelas_pemuat(teks):
                if pustaka_macet_tambah("penanda_ukuran", kls):
                    print(f"      Penanda '{kls}' disimpan: game lain dengan pemuat yang sama otomatis dijaga.")
        elif kid == "bundle":
            nm = re.search(r"AssetBundle '([^']+)'", m.group(0))
            if nm:
                rel = _rel_berubah(pr, os.path.basename(nm.group(1)))
                if rel:
                    fa = list(dict.fromkeys((aturan_aman(pr).get("file_asli") or []) + [rel]))
                    aturan_aman_ubah(pr, file_asli=fa)
                    hasil["tindakan"].append(f"{rel} memakai file asli")
            if not aturan_aman(pr).get("ukuran_ketat"):
                aturan_aman_ubah(pr, ukuran_ketat=True)
                hasil["tindakan"].append("ukuran file dijaga sama persis dengan aslinya")
        elif kid == "renpy" and es:
            rel_rpy, no = "game/" + m.group(1), int(m.group(2))
            p = os.path.join(pr.folder, rel_rpy)
            baris = (_teks(p) or "").splitlines() if os.path.isfile(p) else []
            if 0 < no <= len(baris):
                idx = _entri_di_baris(es, pr.rel(p), [baris[no - 1]])
                if idx:
                    _kembalikan(es, idx, "macet")
                    hasil["tindakan"].append(f"{len(idx)} baris di {rel_rpy}:{no} dikembalikan ke asli")
        elif kid == "rpgm_muat" and pr.engine in ("MV", "MZ"):
            _pulih_rpgm_muat(pr, es, teks, hasil)
        elif kid == "rpgm_sintaks" and pr.engine in ("MV", "MZ"):
            _pulih_rpgm_sintaks(pr, hasil)
        elif kid == "rpgm_plugin" and pr.engine in ("MV", "MZ") and not hasil["tindakan"]:
            _pulih_rpgm_sintaks(pr, hasil)
            if not hasil["tindakan"]:
                _pulih_rpgm_plugin(pr, es, teks, hasil)
        elif kid == "json":
            for rel_j in dict.fromkeys(re.findall(r"data/\w+\.json", teks)):
                rel = _rel_berubah(pr, rel_j)
                if rel:
                    fa = list(dict.fromkeys((aturan_aman(pr).get("file_asli") or []) + [rel]))
                    aturan_aman_ubah(pr, file_asli=fa)
                    hasil["tindakan"].append(f"{rel} memakai file asli")
    idx = _entri_dipakai_sebagai_kunci(es, teks) if es else []
    if idx:
        _kembalikan(es, idx, "kunci")
        contoh = ", ".join(f"'{es[i]['original'][:20]}'" for i in idx[:4])
        hasil["tindakan"].append(f"{len(idx)} teks yang ternyata dipakai kode game sebagai nama/kunci dikembalikan ke asli ({contoh})")
        if pr.engine == "UNITY":
            for i in idx:
                jalur = es[i].get("path") or ""
                if re.search(r"[A-Za-z_]\w+\.[A-Za-z_]\w+", jalur) and not jalur.startswith(("m_", "b/")):
                    pustaka_macet_tambah("field_kunci", jalur)      # field kelas yang jelas: berlaku juga di game lain
    if not hasil["tindakan"] and pr.engine == "UNITY" and es and any(t[0] == "unity_kunci" for t in temuan):
        pulih_unity_mulai(pr, es, hasil)
    if not hasil["tindakan"] and hasil.get("luar"):   # jelas bukan karena terjemahan: teks tidak perlu dikembalikan
        hasil["saran"] = "TIDAK_BISA"
        print(f"  {hasil['luar']}\n  Terjemahan tidak diubah.")
        return hasil
    if not hasil["tindakan"]:                         # aturan bawaan tak kenal: pustaka hasil belajar, lalu AI
        try:
            putus = _diagnosa_belajar(pr, es, teks, hasil)
        except Exception:
            catat_galat_diam()
            putus = None
        if putus is False:                            # saran tanpa mengubah file (hapus data / tidak bisa)
            return hasil
    if not hasil["tindakan"]:                         # penyebab tidak terbaca di log: mundur bertahap, yang paling berisiko dulu
        at = aturan_aman(pr)
        k = int(at.get("langkah_aman", 0))
        sidik = _sidik_terjemahan(es)
        if k and at.get("sidik_aman") and at.get("sidik_aman") != sidik:
            k = 0                                     # terjemahan sudah berubah (diterjemahkan ulang / ganti bahasa sumber)
            print("  Terjemahan sudah berubah sejak pemulih terakhir: langkah aman dimulai lagi dari awal.")
        while k < len(_LANGKAH_AMAN):
            langkah, ket = _LANGKAH_AMAN[k]
            k += 1
            idx = _idx_langkah(es, langkah)
            if idx:
                _kembalikan(es, idx, "macet_" + langkah)
                hasil["tindakan"].append(f"{len(idx)} {ket} dikembalikan ke asli (langkah aman {k}/{len(_LANGKAH_AMAN)})")
                hasil["langkah_aman"] = k
                break
        aturan_aman_ubah(pr, langkah_aman=k, sidik_aman=_sidik_terjemahan(es))
        if not hasil["tindakan"]:
            print("  Penyebab tidak ditemukan dan semua langkah aman sudah dicoba. Kirim log ini lewat menu Kirim log, "
                  "atau buka Baca log Porting untuk penjelasan AI.")
            return hasil
    if es:
        simpan_teks(pr, data)
    print("  Tindakan:")
    for t in hasil["tindakan"]:
        print(f"   - {t}")
    print("  Inject ulang…")
    pr._jalankan_semua = True
    try:
        ok = aksi_inject(pr)
    finally:
        pr._jalankan_semua = False
    if ok and kemas and dari_apk(pr):
        print("  Kemas APK ulang…")
        aksi_kemas_apk(pr)
        print("  Pasang APK hasilnya, lalu buka gamenya lagi. Bila masih macet, tekan tombol ini sekali lagi.")
    elif ok:
        print("  Selesai. Buat ulang APK-nya (menu Porting / Buat APK) lalu coba lagi. Bila masih macet, tekan tombol ini lagi.")
    return hasil
