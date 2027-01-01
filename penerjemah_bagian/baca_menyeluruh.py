# Bagian dari penerjemah.py (baca_menyeluruh). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
# ==========================================================
# PEMBACAAN MENYELURUH -> PEMILAHAN -> KEMAS ULANG (mulai dari Unity)
# ==========================================================
# Tiga tahap saat Ambil teks, supaya Inject tidak lagi bergantung pada tebakan:
#  1. Baca semua: setiap string di setiap TextAsset & MonoBehaviour (bertypetree maupun biner) dicatat ke
#     peta teks (unity_isi_aset.txt) bersama asal (file, file serial, path_id, kelas, jalur field) dan statusnya:
#     diambil, calon AI, atau dilewati + alasan. Bundle tanpa teks (gambar/suara/shader saja) tetap dihitung.
#  2. Pilah: aturan engine + kamus jangan diterjemahkan + AI pemilah (ai_pilah.py) memutuskan kalimat vs kode.
#  3. Kemas ulang aman: sebelum ada terjemahan, file berisi teks dicoba dibuka-simpan-buka lagi tanpa perubahan.
#     Semua objek harus sama persis; file yang gagal dicatat supaya Inject ke file itu tidak diam-diam merusak game.
#     Pemeriksaan bawaan game yang ikut menentukan apakah hasil Inject diterima dicatat di integritas.txt:
#     CRC katalog Addressables, CRC di <bundle>.manifest, berkas .hash, angka ukuran bundle di data/kode game, dan
#     pesan pemeriksaan di kode game (mis. "Content unpack was incomplete").
# Batas: data terenkripsi tidak dibuka; teks yang ditulis langsung di kode IL2CPP hanya bisa diganti bila ada di
# tabel string literal; angka ukuran/CRC yang tertanam di kode game hanya dilaporkan, tidak diubah.
REL_INTEGRITAS = "integritas.txt"
_RE_PESAN_CEK = re.compile(r"unpack|incomplete|checksum|\bcrc\b|hash|corrupt|integrity|tamper|size mismatch|"
                           r"verif", re.I)
_RE_PESAN_OBJEK = re.compile(r"bundle|asset|content|catalog|unpack|archive", re.I)
UJI_KEMAS_MAKS = 64 * 2 ** 20


def daun_tree(tree):
    """Semua string di typetree -> [(jalur, teks, nama_field)], tanpa referensi objek dan m_Script."""
    out = []

    def jalan(v, jalur, kunci):
        if isinstance(v, str):
            out.append((jalur, v, kunci))
        elif isinstance(v, dict):
            for k, x in v.items():
                if k not in ("m_Script", "m_GameObject", "m_PathID", "m_FileID", "m_EditorClassIdentifier"):
                    jalan(x, jalur + [k], k)
        elif isinstance(v, list) and len(v) <= 20000:
            for i, x in enumerate(v):
                jalan(x, jalur + [i], kunci)
    jalan(tree, [], "")
    return out


def catat_tree_aset(daftar, berkas, tree, diambil, calon=(), kelas=""):
    """Peta teks: semua string MonoBehaviour bertypetree + status. diambil/calon: set jalur json."""
    try:
        calon = set(calon)
        for jalur, t, kunci in daun_tree(tree):
            if not re.search(r"[^\W\d_]", t) or kunci == "m_Name":
                continue
            j = json.dumps(jalur, ensure_ascii=False)
            if j in diambil:
                st = "diambil"
            elif j in calon:
                st = "calon AI"
            elif teks_kode_unity(t):
                st = "dilewati: kode/teks contoh"
            else:
                st = f"dilewati: field {kunci or '?'} tidak dikenal sebagai teks"
            daftar.append(f"{berkas} | t/{j[:200]} | {st} | " + json.dumps(t, ensure_ascii=False)[1:-1][:300]
                          + (f" | {kelas}" if kelas else ""))
    except Exception:
        catat_galat_diam()


def ringkas_peta(daftar):
    """Statistik peta teks -> (jumlah, Counter status ringkas)."""
    c = Counter()
    for b in daftar:
        bag = b.split(" | ")
        if len(bag) >= 3:
            st = bag[2]
            c["diambil" if st == "diambil" else "calon AI" if st == "calon AI" else "dilewati"] += 1
    return sum(c.values()), c


def _hash_objek(env):
    """{(urutan file serial, path_id): md5}. Urutan, bukan nama: file aset lepas (nama hash, bukan bundle) yang dibuka
    lagi dari bytes mendapat nama bawaan lain, sehingga dulu semua objeknya dianggap berbeda ("9 -> 9")."""
    out, urut = {}, {}
    for o in env.objects:
        k = (urut.setdefault(nama_sf(o), len(urut)), o.path_id)
        try:
            out[k] = hashlib.md5(o.get_raw_data()).digest()
        except Exception:
            out[k] = None
    return out


def _uji_env(U, data):
    """Buka -> simpan tanpa perubahan -> buka lagi; -> None bila semua objek sama, atau alasan singkat."""
    env = U.load(data)
    awal = _hash_objek(env)
    if not awal:
        return None
    for o in env.objects:                              # tandai berubah supaya file benar-benar ditulis ulang
        if getattr(o.type, "name", "") in ("MonoBehaviour", "TextAsset"):
            o.set_raw_data(o.get_raw_data())
            break
    baru = _simpan_env(env)
    env = None
    akhir = _hash_objek(U.load(baru))
    if set(akhir) != set(awal):
        return f"jumlah objek berubah ({len(awal)} -> {len(akhir)})"
    beda = [k for k in awal if awal[k] != akhir[k]]
    return f"{len(beda)} objek tidak sama setelah disimpan ulang" if beda else None


def uji_kemas_ulang_unity(pr, src, rel_teks):
    """Tahap 3: file aset berisi teks dibuka-simpan-buka tanpa perubahan. -> {rel: alasan} untuk yang gagal."""
    if not SET.get("unity_uji_kemas_ulang", True) or not rel_teks:
        return {}
    U = unitypy()
    peta = dict(src.daftar)
    gagal, n_ok, dilewati = {}, 0, []
    for rel in rel_teks:
        bagian = peta.get(rel)
        if not bagian:
            continue
        try:
            bersih = src.bagian_bersih(bagian)
            besar = sum(os.path.getsize(p) for p in bersih)
            if besar <= UJI_KEMAS_MAKS:
                data, _ = webgl_buka(xor_buka(_gabung(bersih), os.path.join(pr.root, rel), "bundle", pr))
                r = _uji_env(U, data)
                data = None
            elif len(bersih) == 1 and bundle_ringan_cocok(bersih):
                ub = UfsBundle(bersih[0])
                r, diuji = None, 0
                for i in ub.node_serial():
                    if ub.node[i][1] > UJI_KEMAS_MAKS:
                        continue
                    r = _uji_env(U, ub.baca_node(i))
                    diuji += 1
                    if r:
                        r = f"{ub.node[i][3]}: {r}"
                        break
                if not diuji:
                    dilewati.append(rel)
                    continue
            else:
                dilewati.append(rel)
                continue
        except MemoryError:
            gc.collect()
            dilewati.append(rel)
            continue
        except Exception as ex:
            r = f"tidak bisa disimpan ulang ({ex.__class__.__name__}: {str(ex)[:50]})"
        gc.collect()
        if r:
            gagal[rel] = r
        else:
            n_ok += 1
    if n_ok or gagal:
        print(f"  Uji kemas ulang: {n_ok} file aset berisi teks bisa dibuka-simpan tanpa perubahan"
              + (f"; {len(gagal)} file TIDAK: " + "; ".join(f"{os.path.basename(k)} ({v})" for k, v in
                                                          list(gagal.items())[:3]) if gagal else "") + ".")
    if dilewati:
        print(f"  [Info] Uji kemas ulang dilewati untuk {len(dilewati)} file besar (memori HP).")
    return gagal


def cari_rujukan_ukuran(pr, src, ukuran, lewati=()):
    """Cari angka ukuran berkas (int64/int32 rata 4 byte) di MonoBehaviour file aset kecil, berkas teks,
    global-metadata.dat dan libil2cpp.so (MOVZ/MOVK). Hanya membaca. -> {nilai: [tempat]}"""
    hasil = {n: [] for n in ukuran}
    if not ukuran:
        return hasil
    pola = [(n, struct.pack("<q", n)) for n in ukuran] + [(n, struct.pack("<i", n)) for n in ukuran if n < 2 ** 31]
    U = None
    for rel, bagian in (src.daftar if src else []):
        if any(p in lewati for p in bagian):
            continue
        try:
            bersih = src.bagian_bersih(bagian)
            if sum(os.path.getsize(p) for p in bersih) > UJI_KEMAS_MAKS:
                continue
            U = U or unitypy()
            env = U.load(xor_buka(_gabung(bersih), os.path.join(pr.root, rel), "bundle", pr))
            for o in env.objects:
                if getattr(o.type, "name", "") != "MonoBehaviour":
                    continue
                raw = o.get_raw_data()
                for n, p in pola:
                    i = raw.find(p)
                    while i >= 0:
                        if i % 4 == 0:
                            hasil[n].append(f"{rel}::{o.path_id}")
                            break
                        i = raw.find(p, i + 1)
        except Exception:
            continue
    for r, _, fs in os.walk(pr.root):
        for f in fs:
            pf = os.path.join(r, f)
            low = f.lower()
            try:
                if low == "global-metadata.dat":
                    with open(pf, "rb") as fh:
                        meta = fh.read()
                    for n in ukuran:
                        if struct.pack("<q", n) in meta or str(n).encode() in meta:
                            hasil[n].append("global-metadata.dat")
                elif low.endswith((".json", ".txt", ".xml", ".cfg", ".ini", ".yaml", ".yml", ".csv")) and \
                        os.path.getsize(pf) <= 2 ** 20 and f != APK_INFO:
                    with open(pf, "rb") as fh:
                        isi = fh.read()
                    for n in ukuran:
                        if re.search(rb"(?<![0-9])%d(?![0-9])" % n, isi):
                            hasil[n].append(os.path.relpath(pf, pr.root))
            except OSError:
                continue
    try:
        f_info = os.path.join(pr.folder, APK_INFO)
        apk = baca_json(f_info).get("apk") if os.path.exists(f_info) else None
        if apk and os.path.exists(apk) and zipfile.is_zipfile(apk):
            with zipfile.ZipFile(apk) as z:
                so = sorted((n for n in z.namelist() if n.endswith("/libil2cpp.so")), key=lambda n: "arm64" not in n)
            if so:
                for n in ukuran:
                    k = _hitung_movz_movk(apk, so[0], n)
                    if k:
                        hasil[n].append(f"kode game libil2cpp.so ({k}x)")
    except Exception:
        catat_galat_diam()
    return hasil


def cek_integritas_unity(pr, src):
    """Catat pemeriksaan bawaan game yang menentukan apakah file hasil Inject diterima. -> [baris temuan]"""
    if not SET.get("unity_cek_integritas", True):
        return []
    temuan, bundle = [], []
    for r, _, fs in os.walk(pr.root):
        for f in sorted(fs):
            pf = os.path.join(r, f)
            rel = os.path.relpath(pf, pr.root)
            low = f.lower()
            if re.fullmatch(r"catalog.*\.(json|bin)", low):
                temuan.append(f"Katalog Addressables {rel}: CRC bundle dinolkan saat Inject.")
            elif low.endswith(".manifest") and os.path.isfile(pf[:-9]):
                try:
                    with open(pf, encoding="utf-8", errors="replace") as fh:
                        if _RE_CRC_MANIFEST.search(fh.read(4096)):
                            temuan.append(f"{rel}: berisi CRC bundle; diperbarui saat Inject.")
                except OSError:
                    pass
            elif low.endswith(".hash"):
                temuan.append(f"{rel}: berisi hash; diperbarui bila isinya MD5 katalog.")
            try:
                with open(pf, "rb") as fh:
                    if fh.read(8) == b"UnityFS\0" and os.path.getsize(pf) >= 4 * 2 ** 20:
                        bundle.append(pf)
            except OSError:
                pass
    meta = il2cpp_cari_metadata(pr.root)
    if meta:
        try:
            with open(meta, "rb") as fh:
                data = xor_buka(fh.read(), meta, "metadata", pr)
            _, lit = il2cpp_literal_baca(data)
            pesan = sorted({t for _, t in lit if 6 <= len(t) <= 120 and _RE_PESAN_CEK.search(t)
                            and _RE_PESAN_OBJEK.search(t) and " " in t.strip()})
            for t in pesan[:12]:
                temuan.append(f"Pesan pemeriksaan di kode game: \"{t}\"")
        except Exception:
            catat_galat_diam()
    if bundle and SET.get("unity_cek_ukuran_bundle", True):
        ukuran = {os.path.getsize(p): os.path.relpath(p, pr.root) for p in bundle[:6]}
        for n, tempat in cari_rujukan_ukuran(pr, src, list(ukuran), set(bundle)).items():
            if tempat:
                temuan.append(f"Ukuran {ukuran[n]} ({n} byte) tercatat di: {', '.join(tempat[:4])}.")
    f = os.path.join(pr.kerja, REL_INTEGRITAS)
    try:
        os.makedirs(pr.kerja, exist_ok=True)
        if temuan:
            with open(f, "w", encoding="utf-8") as o:
                o.write("Pemeriksaan bawaan game yang ikut menentukan apakah hasil Inject diterima.\n"
                        f"Ditulis NgertiGame {VERSI} saat Ambil teks, {time.strftime('%Y-%m-%d %H:%M:%S')}.\n\n")
                o.write("\n".join(temuan) + "\n")
            print(f"  Pemeriksaan bawaan game: {len(temuan)} temuan -> {f}")
            for t in temuan:
                if t.startswith(("Ukuran ", "Pesan pemeriksaan")):
                    print(f"    {t}")
        elif os.path.exists(f):
            os.remove(f)
    except OSError:
        pass
    return temuan


# ---------- inti bersama untuk engine lain: peta cakupan & pemeriksaan bawaan game ----------
# Engine yang punya pembaca khusus menyeluruh sendiri (Unity) atau berbasis teks biasa (web) tidak dipindai ulang.
ENGINE_TANPA_PINDAI_UMUM = ("UNITY", "MV", "MZ", "TYRANO")
EKS_TANPA_TEKS = (".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".tga", ".dds", ".ktx", ".ktx2", ".astc", ".pvr",
                  ".ogg", ".mp3", ".wav", ".m4a", ".opus", ".flac", ".aac", ".mp4", ".webm", ".ogv", ".avi", ".mkv",
                  ".wmv", ".mpg", ".usm", ".ttf", ".otf", ".woff", ".woff2", ".so", ".dll", ".exe", ".dylib", ".jar",
                  ".dex", ".apk", ".obb", ".zip", ".7z", ".rar", ".gz", ".bz2", ".xz", ".ress", ".ress", ".bank",
                  ".fsb", ".wem", ".bnk", ".awb", ".acb", ".mo", ".pyc", ".rpgmvp", ".rpgmvo", ".png_", ".ogg_")
CAKUPAN_MAKS_FILE = 256 * 2 ** 20
CAKUPAN_MAKS_TOTAL = 1024 * 2 ** 20
REL_CAKUPAN = "cakupan_teks.txt"
ARSIP_DIBACA_ENGINE = {"GODOT": (".pck",), "KIRIKIRI": (".xp3",), "WOLF": (".wolf",), "UNREAL": (".pak",)}
_RE_UTF8_RUN = re.compile(rb"(?:[\x20-\x7e]|[\xc2-\xf4][\x80-\xbf]{1,3}){8,}")
_RE_U16_RUN = re.compile(rb"(?:[\x20-\x7e]\x00){8,}")
_RE_KANA = re.compile(r"[\u3041-\u3096\u30a1-\u30fa]")
_RE_SJIS_RUN = re.compile(rb"(?:[\x81-\x9f\xe0-\xef][\x40-\x7e\x80-\xfc]|[\x20-\x7e]){6,}")


def _norm_cakupan(t):
    return re.sub(r"\s+", " ", t or "").strip()


def _kalimat_terlihat(t):
    """String di dalam file yang jelas berbentuk kalimat tampilan (Latin >= 3 kata, atau >= 4 huruf Jepang/Cina)."""
    if len(JP.findall(t)) >= 4:
        return not re.search(r"[\\/]\w+\.\w{2,4}\b", t)
    return mirip_kalimat(t)


def _entropi(b):
    if not b:
        return 0.0
    c = Counter(b)
    n = len(b)
    return -sum(k / n * math.log2(k / n) for k in c.values())


def _deretan_teks(data):
    """Deretan byte yang mungkin kalimat: (jenis, bytes), jenis 0 UTF-8, 1 UTF-16LE, 2 Shift-JIS. Inti Rust hanya
    membuang deretan yang pasti bukan kalimat; tanpa inti, semua deretan dicari dengan regex. Kalimatnya sama."""
    inti = inti_rust()
    if inti is not None and inti.ada("pindai_kalimat"):
        try:
            return inti.pindai_kalimat(data)
        except ValueError:
            catat_galat_diam()
    return _deretan_regex(data)


def _deretan_regex(data):
    for m in _RE_UTF8_RUN.finditer(data):
        yield 0, m.group()
    for m in _RE_U16_RUN.finditer(data):
        yield 1, m.group()
    if re.search(rb"[\x81-\x9f\xe0-\xef][\x40-\xfc]", data):
        for m in _RE_SJIS_RUN.finditer(data):
            yield 2, m.group()


def kalimat_di_data(data):
    """Kalimat yang terbaca dari data mentah (UTF-8, UTF-16LE, Shift-JIS) -> set teks."""
    out = set()
    for jenis, b in _deretan_teks(data):
        if jenis == 2:
            try:
                t = b.decode("cp932")
            except UnicodeDecodeError:
                continue
            if len(JP.findall(t)) < 4 or len(_RE_KANA.findall(t)) < 2:
                continue
        else:
            t = b.decode("utf-16-le" if jenis else "utf-8", "ignore")
        if _kalimat_terlihat(t):
            out.add(_norm_cakupan(t))
    return out


def _indeks_diambil(entries):
    utuh, awal = set(), set()
    for e in entries:
        for t in [e.get("original") or ""] + (e.get("original") or "").split("\n"):
            n = _norm_cakupan(t)
            if len(n) >= 4:
                utuh.add(n)
                awal.add(n[:24])
    return utuh, awal


_RE_KUTIP_BARIS = re.compile(r'"((?:[^"\\]|\\.)+)"|\'((?:[^\'\\]|\\.)+)\'')


def _sudah_diambil(t, utuh, awal):
    """Baris data mentah ini sudah ikut diambil? Di skrip (Ren'Py dll.) barisnya memuat kode juga (m "Halo."): yang dicocokkan
    kalimat di dalam kutipnya, dan semuanya harus sudah diambil."""
    ada = lambda x: x in utuh or x[:24] in awal
    if ada(t):
        return True
    isi = [_norm_cakupan(re.sub(r"\\(.)", lambda k: " " if k[1] == "n" else k[1], m[1] or m[2])) for m in _RE_KUTIP_BARIS.finditer(t)]
    isi = [x for x in isi if _kalimat_terlihat(x)]
    return bool(isi) and all(map(ada, isi))


def peta_cakupan_umum(pr, entries):
    """Baca semua file game (selain gambar/suara/video/pustaka), kumpulkan kalimat yang terlihat di data mentahnya,
    lalu bandingkan dengan teks yang diambil engine. Hanya membaca. -> (terlihat, diambil, belum)"""
    if pr.engine in ENGINE_TANPA_PINDAI_UMUM or not SET.get("pindai_cakupan", True):
        return None
    utuh, awal = _indeks_diambil(entries)
    per_file, padat, total_baca, n_file = [], [], 0, 0
    akar = pr.folder
    for r, ds, fs in os.walk(akar):
        ds[:] = [d for d in ds if not d.startswith(("_ngerti", ".")) and os.path.join(r, d) not in (pr.kerja, pr.asli)]
        for f in sorted(fs):
            low = f.lower()
            pf = os.path.join(r, f)
            if low.endswith(EKS_TANPA_TEKS) or f == APK_INFO or low.endswith(ARSIP_DIBACA_ENGINE.get(pr.engine, ())):
                continue                               # arsip yang isinya dibaca pembaca engine di bawah
            try:
                ukuran = os.path.getsize(pf)
            except OSError:
                continue
            if ukuran < 16 or ukuran > CAKUPAN_MAKS_FILE or total_baca + ukuran > CAKUPAN_MAKS_TOTAL:
                continue
            total_baca += ukuran
            n_file += 1
            terlihat, sisa = set(), b""
            try:
                with open(pf, "rb") as fh:
                    if ukuran >= 2 ** 20 and _entropi(fh.read(65536)) > 7.5:
                        padat.append(os.path.relpath(pf, akar))      # terkompresi/terenkripsi: tidak dipindai
                        continue
                    fh.seek(0)
                    while True:
                        blok = fh.read(8 << 20)
                        if not blok:
                            break
                        data = sisa + blok
                        terlihat |= kalimat_di_data(data)
                        sisa = data[-4096:]
            except OSError:
                continue
            if not terlihat:
                continue
            belum = sorted(t for t in terlihat if not _sudah_diambil(t, utuh, awal))
            per_file.append((os.path.relpath(pf, akar), len(terlihat), belum))
    n_arsip = 0
    try:
        for nama, data in isi_arsip_engine(pr):
            if total_baca + len(data) > CAKUPAN_MAKS_TOTAL:
                break
            total_baca += len(data)
            n_arsip += 1
            terlihat = kalimat_di_data(data)
            if terlihat:
                belum = sorted(t for t in terlihat if not _sudah_diambil(t, utuh, awal))
                per_file.append((nama, len(terlihat), belum))
    except Exception:
        catat_galat_diam()
    n_file += n_arsip
    n_lihat = sum(x[1] for x in per_file)
    n_belum = sum(len(x[2]) for x in per_file)
    f_out = os.path.join(pr.kerja, REL_CAKUPAN)
    try:
        os.makedirs(pr.kerja, exist_ok=True)
        with open(f_out, "w", encoding="utf-8") as o:
            o.write("Peta cakupan: kalimat yang terbaca langsung dari data mentah file game, dibandingkan dengan teks yang "
                    "diambil.\nKalimat 'belum' bisa berupa dialog yang terlewat, atau teks yang memang tidak tampil "
                    "(komentar, nama file, teks pustaka).\n"
                    f"Ditulis NgertiGame {VERSI} saat Ambil teks, {time.strftime('%Y-%m-%d %H:%M:%S')}.\n\n")
            for rel, n, belum in sorted(per_file, key=lambda x: -len(x[2])):
                o.write(f"{rel} | terlihat {n} | belum {len(belum)}\n")
                for t in belum[:8]:
                    o.write(f"    - {t[:160]}\n")
            if padat:
                o.write("\nTerkompresi/terenkripsi (tidak bisa dibaca langsung): " + ", ".join(padat[:40]) + "\n")
    except OSError:
        pass
    print(f"  Pembacaan menyeluruh: {n_file} file game dibaca, {n_lihat} kalimat terlihat di data mentah; "
          f"{n_lihat - n_belum} sudah ikut diambil, {n_belum} belum (lihat {REL_CAKUPAN}).")
    if pr.engine in VN_ENGINE:                                 # arsip yang isinya sudah dibuka pembaca engine-nya bukan "tidak terbaca"
        f_ada = {str(e.get("file") or "").split("/")[0].lower() for e in entries}
        if pr.engine in ("SIGLUS", "ARTEMIS") and entries:
            f_ada |= {os.path.basename(x).lower() for x in padat if re.search(r"(?i)(^|[\\/])scene\.pck$|\.pfs(\.\d{3})?$", x)}
        padat = [x for x in padat if os.path.basename(x).lower() not in f_ada and x.replace(os.sep, "/").lower() not in
                 {str(e.get("file") or "").rpartition("/")[0].lower() for e in entries}]
    if padat:
        print(f"  [Info] {len(padat)} file terkompresi/terenkripsi tidak bisa dibaca langsung "
              f"(mis. {', '.join(os.path.basename(x) for x in padat[:3])}).")
    return n_lihat, n_lihat - n_belum, n_belum


_RE_HEX_DIGEST = re.compile(rb"(?<![0-9a-fA-F])(?:[0-9a-fA-F]{64}|[0-9a-fA-F]{40}|[0-9a-fA-F]{32})(?![0-9a-fA-F])")
EKS_INDEKS = (".json", ".txt", ".xml", ".ini", ".cfg", ".csv", ".yaml", ".yml", ".lst", ".list", ".md5", ".sha1",
              ".sha256", ".crc", ".hash", ".sig", ".info", ".dat_list")


def _sidik(path):
    md5, sha1, sha256, crc = hashlib.md5(), hashlib.sha1(), hashlib.sha256(), 0
    with open(path, "rb") as fh:
        for b in iter(lambda: fh.read(4 << 20), b""):
            md5.update(b)
            sha1.update(b)
            sha256.update(b)
            crc = zlib.crc32(b, crc)
    return {"md5": md5.hexdigest(), "sha1": sha1.hexdigest(), "sha256": sha256.hexdigest(),
            "crc32": "%08x" % (crc & 0xFFFFFFFF)}


def perbarui_integritas_umum(pr):
    """Setelah Inject (semua engine): berkas indeks kecil yang berisi hash (MD5/SHA1/SHA256) atau ukuran (>= 6 digit)
    berkas game ASLI yang sekarang berubah diperbarui ke nilai berkas baru, supaya pemeriksaan bawaan game tidak
    menolak hasil Inject. Hanya angka/hash yang persis sama dengan milik berkas asli yang diganti. -> jumlah berkas."""
    if not SET.get("perbarui_integritas", True):
        return 0
    indeks = []
    for r, ds, fs in os.walk(pr.folder):
        ds[:] = [d for d in ds if not d.startswith(".") and os.path.join(r, d) not in (pr.kerja, pr.asli)]
        for f in fs:
            pf = os.path.join(r, f)
            try:
                if f.lower().endswith(EKS_INDEKS) and os.path.getsize(pf) <= 2 ** 20 and f != APK_INFO:
                    indeks.append(pf)
            except OSError:
                continue
    if not indeks:
        return 0
    isi = {}
    for pf in indeks:
        try:
            with open(pf, "rb") as fh:
                isi[pf] = fh.read()
        except OSError:
            continue
    ada_hex = any(_RE_HEX_DIGEST.search(b) for b in isi.values())
    ganti = []
    for src, dst, rel in _pasangan_asli(pr):
        if not os.path.isfile(dst) or dst in isi or _sama_file(src, dst):
            continue
        try:
            ua, ub = os.path.getsize(src), os.path.getsize(dst)
            if ada_hex and max(ua, ub) <= 1024 * 2 ** 20:
                sa, sb = _sidik(src), _sidik(dst)
                if sa["md5"] == sb["md5"]:
                    continue
                for k in ("sha256", "sha1", "md5"):
                    ganti.append((re.compile(rb"(?<![0-9a-fA-F])" + sa[k].encode() + rb"(?![0-9a-fA-F])", re.I),
                                  sb[k], None))
            if ua != ub and ua >= 100000:                # angka ukuran hanya di berkas yang juga menyebut nama berkasnya
                ganti.append((re.compile(rb"(?<![0-9])%d(?![0-9])" % ua), str(ub),
                              os.path.basename(dst).encode("utf-8")))
        except OSError:
            continue
    if not ganti:
        return 0
    n = 0
    for pf, lama in isi.items():
        baru = lama
        for pola, nilai, nama in ganti:
            if nama is not None and nama not in baru:
                continue

            def ke(m, nilai=nilai):
                s = m.group().decode("ascii")
                return (nilai.upper() if s.isupper() else nilai).encode("ascii")
            baru = pola.sub(ke, baru)
        if baru != lama:
            pr.cadangkan(pf)
            with open(pf, "wb") as fh:
                fh.write(baru)
            n += 1
            print(f"  {os.path.relpath(pf, pr.folder)}: hash/ukuran berkas game yang berubah diperbarui "
                  "(pemeriksaan bawaan game tetap lolos).")
    return n


# ---------- pembaca isi arsip per engine (peta cakupan) & uji kemas ulang per engine ----------
EKS_TEKS_KIRI = (".ks", ".tjs", ".csv", ".txt", ".ini", ".asd", ".func", ".sli")
EKS_TEKS_UE = (".xml", ".tsv", ".locres", ".uasset", ".json", ".csv", ".txt", ".ini", ".umap")
ARSIP_MAKS_ENTRI = 20000


def _cari_berkas(root, akhiran, kedalaman=4):
    out = []
    for r, ds, fs in os.walk(root):
        if r[len(root):].count(os.sep) >= kedalaman:
            ds[:] = []
        ds[:] = [d for d in ds if not d.startswith(("_", "."))]
        out += [os.path.join(r, f) for f in sorted(fs) if f.lower().endswith(akhiran)]
    return out


def _teks_kiri_utf8(raw):
    b = kiri_buka_teks(raw)
    if b[:2] == b"\xff\xfe":
        return b[2:].decode("utf-16-le", "replace").encode("utf-8")
    if b[:3] == b"\xef\xbb\xbf":
        return b[3:]
    try:
        return b.decode("utf-8").encode("utf-8")
    except UnicodeDecodeError:
        return b.decode("cp932", "replace").encode("utf-8")


def isi_arsip_engine(pr):
    """Isi arsip yang dibuka pembaca engine -> iterator (nama 'arsip::isi', bytes). Data terenkripsi dilewati."""
    e, n = pr.engine, 0
    if e == "GODOT":
        src = GdSumber(pr)
        for rel, (jenis, pk, nama) in src.peta.items():
            if jenis != "pck" or rel.lower().endswith(EKS_TANPA_TEKS + (".ctex", ".stex", ".import", ".oggvorbisstr",
                                                                         ".sample", ".mp3str", ".md5")):
                continue
            try:
                d = pk.baca(nama)
                if d[:4] == b"RSCC":
                    d = gd_buka_rscc(d)
            except Exception:
                continue
            n += 1
            yield f"{os.path.basename(pk.lokasi)}::{rel}", d
            if n >= ARSIP_MAKS_ENTRI:
                return
    elif e == "KIRIKIRI":
        for p in _cari_berkas(pr.root, (".xp3",)):
            try:
                with open(pr.cadangkan(p) if os.path.exists(pr._dest(p)) else p, "rb") as f:
                    for nama, (segs, prot) in xp3_indeks(f).items():
                        if prot or not nama.lower().endswith(EKS_TEKS_KIRI):
                            continue
                        try:
                            d = _teks_kiri_utf8(xp3_baca(f, segs))
                        except Exception:
                            continue
                        n += 1
                        yield f"{os.path.basename(p)}::{nama}", d
            except (OSError, ValueError, zlib.error):
                continue
    elif e == "WOLF":
        for a in wolf_arsip(pr.root):
            rel_a = os.path.relpath(a, pr.root).replace(os.sep, "/")
            try:
                isi = _wolf_isi_arsip(pr, rel_a)
            except Exception:
                continue
            for nama, (_, d) in isi.items():
                n += 1
                yield f"{os.path.basename(a)}::{nama}", d
    elif e == "UNREAL":
        for akar, f in _ue_jalan(pr.root):
            if not f.lower().endswith((".pak", ".pak.octref")) or "_oct_p.pak" in f.lower():
                continue
            try:
                j = _ue_buka(pr, os.path.join(akar, f))
            except Exception:
                continue
            try:
                pk = UePak(j, f)
                for path in list(pk.entri):
                    if not path.lower().endswith(EKS_TEKS_UE):
                        continue
                    try:
                        d = pk.baca(path)
                    except Exception:
                        continue
                    n += 1
                    yield f"{f}::{path}", d
                    if n >= ARSIP_MAKS_ENTRI:
                        return
            except Exception:
                pass
            finally:
                try:
                    j.tutup()
                except Exception:
                    pass


def _sama(a, b):
    return hashlib.md5(a).digest() == hashlib.md5(b).digest()


def uji_kemas_ulang_engine(pr):
    """Tahap kemas ulang aman untuk engine selain Unity: bangun ulang arsip/berkas TANPA perubahan memakai penulis
    yang dipakai Inject, buka lagi, dan bandingkan isinya. -> {nama: alasan} untuk yang gagal (lainnya lolos)."""
    if not SET.get("uji_kemas_ulang", True):
        return {}
    e, gagal, lolos, lewat = pr.engine, {}, [], []
    tmp_dir = os.path.join(pr.kerja, "_uji_kemas")
    try:
        if e == "GODOT":
            src = GdSumber(pr)
            for pk in src.pck:
                nama = os.path.basename(pk.lokasi)
                if pk.terenkripsi:
                    lewat.append(f"{nama} (terenkripsi)")
                    continue
                besar = os.path.getsize(pk.path)
                if besar > 512 * 2 ** 20 or (ruang_bebas(pr.kerja) or 0) < besar * 1.5:
                    lewat.append(f"{nama} (besar)")
                    continue
                os.makedirs(tmp_dir, exist_ok=True)
                t = os.path.join(tmp_dir, "uji.pck")
                pk.tulis_ulang(t, {})
                baru = Pck(t)
                a, b = pk.daftar(), baru.daftar()
                if set(a) != set(b):
                    gagal[nama] = f"jumlah berkas berubah ({len(a)} -> {len(b)})"
                elif any(not _sama(pk.baca(a[r]), baru.baca(b[r])) for r in a):
                    gagal[nama] = "isi berkas berubah setelah dibangun ulang"
                else:
                    lolos.append(nama)
                os.remove(t)
        elif e == "KIRIKIRI":
            os.makedirs(tmp_dir, exist_ok=True)
            contoh = {}
            for nama, d in isi_arsip_engine(pr):
                if len(contoh) < 30:
                    contoh[nama.split("::", 1)[1]] = d
            if contoh:
                t = os.path.join(tmp_dir, "uji.xp3")
                xp3_tulis(t, contoh)
                with open(t, "rb") as f:
                    idx = xp3_indeks(f)
                    beda = [k for k, d in contoh.items() if k not in idx or not _sama(xp3_baca(f, idx[k][0]), d)]
                os.remove(t)
                if beda:
                    gagal["patch .xp3"] = f"{len(beda)} berkas tidak sama setelah ditulis ulang"
                else:
                    lolos.append("patch .xp3")
        elif e == "WOLF":
            inti = inti_rust()
            for a in wolf_arsip(pr.root):
                nama = os.path.basename(a)
                if not (inti and inti.ada("wolf_arsip_ganti")):
                    lewat.append(f"{nama} (butuh inti Rust)")
                    continue
                raw = _baca(pr.cadangkan(a), "rb")
                try:
                    asli = dict(inti.wolf_arsip_buka(raw))
                    baru = dict(inti.wolf_arsip_buka(inti.wolf_arsip_ganti(raw, {})))
                except ValueError as ex:
                    lewat.append(f"{nama} ({str(ex)[:40]})")
                    continue
                if set(asli) != set(baru) or any(not _sama(asli[k], baru[k]) for k in asli):
                    gagal[nama] = "isi arsip berubah setelah dibangun ulang"
                else:
                    lolos.append(nama)
        elif e == "UNREAL":
            locres = {}
            for nama, d in isi_arsip_engine(pr):
                if nama.lower().endswith(".locres"):
                    locres[nama] = d
            for akar, f in _ue_jalan(pr.root):
                if f.lower().endswith(".locres"):
                    p = os.path.join(akar, f)
                    locres[os.path.relpath(p, pr.root)] = _baca(p, "rb")
            for nama, d in list(locres.items())[:40]:
                try:
                    lr = ue_locres_baca(d)
                    d2 = ue_locres_tulis(lr)
                    if ue_locres_baca(d2) != lr:
                        gagal[nama] = "isi .locres berubah setelah ditulis ulang"
                    else:
                        lolos.append(os.path.basename(nama.split("::")[-1]))
                except Exception as ex:
                    gagal[nama] = f"tidak bisa ditulis ulang ({ex.__class__.__name__})"
            if locres:
                os.makedirs(tmp_dir, exist_ok=True)
                t = os.path.join(tmp_dir, "uji_P.pak")
                isi = {f"uji/{i}.locres": d for i, d in enumerate(list(locres.values())[:10])}
                ue_pak_tulis(t, "../../../", isi)
                with open(t, "rb") as fh:
                    pk = UePak(_UeJendela(fh, 0, os.path.getsize(t)), "uji_P.pak")
                    beda = [k for k, d in isi.items() if not _sama(pk.baca(k), d)]
                os.remove(t)
                if beda:
                    gagal["patch .pak"] = f"{len(beda)} berkas tidak sama setelah ditulis"
                else:
                    lolos.append("patch .pak")
        elif e == "GAMEMAKER":
            p = gm_file(pr.root)
            if p:
                b = _baca_peta(pr.cadangkan(p))
                ch, urut = gm_chunk(b)
                aw, uk = ch[urut[-1]]
                rusak = [i for i, ptr, _ in gm_teks(b) if ptr + 4 > len(b)]
                if aw + uk != len(b):
                    gagal[os.path.basename(p)] = ("data tidak berakhir di chunk terakhir: terjemahan yang lebih panjang "
                                                  "dari aslinya tidak bisa ditambahkan")
                elif rusak:
                    gagal[os.path.basename(p)] = f"{len(rusak)} penunjuk STRG di luar file"
                else:
                    lolos.append(os.path.basename(p))
    except Exception as ex:
        catat_galat_diam()
        print(f"  [Info] Uji kemas ulang {e} dilewati ({ex.__class__.__name__}).")
        return {}
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)
    if lolos or gagal:
        print(f"  Uji kemas ulang ({e}): {len(lolos)} lolos" + (f"; {len(gagal)} TIDAK: " + "; ".join(
            f"{k} ({v})" for k, v in list(gagal.items())[:3]) if gagal else "") + ".")
    if lewat:
        print(f"  [Info] Uji kemas ulang dilewati: {', '.join(lewat[:4])}.")
    return gagal
