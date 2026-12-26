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
    out = {}
    for o in env.objects:
        try:
            out[(nama_sf(o), o.path_id)] = hashlib.md5(o.get_raw_data()).digest()
        except Exception:
            out[(nama_sf(o), o.path_id)] = None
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
