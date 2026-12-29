# Bagian dari penerjemah.py (kemasan_arsip). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
# ==========================================================
# KEMASAN: arsip RGSS (.rgss3a/.rgssad), package.nw (zip), app.asar
# ==========================================================
M32 = 0xFFFFFFFF


def rgss_dekripsi(data, key):
    return _rgss_dekripsi_k(data, key)[0]


def _rgss_dekripsi_k(data, key):
    """-> (hasil, kunci_setelahnya) agar dekripsi bisa dilanjutkan per potongan."""
    inti = inti_rust()
    if inti and inti.ada("rgss_dekripsi"):
        k2 = key
        for _ in range(len(data) // 4):
            k2 = (k2 * 7 + 3) & M32
        return inti.rgss_dekripsi(data, key), k2
    import array
    n4 = len(data) // 4
    w = array.array("I")
    if w.itemsize != 4:
        w = array.array("L")
    w.frombytes(bytes(data[:n4 * 4]))
    if sys.byteorder != "little":
        w.byteswap()
    for i in range(n4):                       # per kata 4 byte (4x lebih cepat dari per byte)
        w[i] ^= key
        key = (key * 7 + 3) & M32
    if sys.byteorder != "little":
        w.byteswap()
    sisa = bytearray(data[n4 * 4:])
    for j in range(len(sisa)):
        sisa[j] ^= (key >> (8 * j)) & 0xFF
    return w.tobytes() + bytes(sisa), key


def rgss_indeks(buf):
    """Daftar isi arsip RGSS (buf: bytes atau mmap). -> [(nama, offset, ukuran, kunci)]"""
    if buf[:6] != b"RGSSAD":
        raise ValueError("Bukan arsip RGSS yang valid")
    ver = buf[7]
    daftar = []
    if ver == 3:
        key = (struct.unpack_from("<I", buf, 8)[0] * 9 + 3) & M32
        pos = 12
        while True:
            off = struct.unpack_from("<I", buf, pos)[0] ^ key
            if off == 0:
                break
            size = struct.unpack_from("<I", buf, pos + 4)[0] ^ key
            fkey = struct.unpack_from("<I", buf, pos + 8)[0] ^ key
            nl = struct.unpack_from("<I", buf, pos + 12)[0] ^ key
            nb = bytearray(buf[pos + 16:pos + 16 + nl])
            for i in range(nl):
                nb[i] ^= (key >> (8 * (i % 4))) & 0xFF
            pos += 16 + nl
            daftar.append((nb.decode("utf-8", "replace"), off, size, fkey))
    else:
        key = 0xDEADCAFE
        pos = 8
        while pos < len(buf):
            nl = struct.unpack_from("<I", buf, pos)[0] ^ key
            key = (key * 7 + 3) & M32
            pos += 4
            nb = bytearray(buf[pos:pos + nl])
            for i in range(nl):
                nb[i] ^= key & 0xFF
                key = (key * 7 + 3) & M32
            pos += nl
            size = struct.unpack_from("<I", buf, pos)[0] ^ key
            key = (key * 7 + 3) & M32
            pos += 4
            daftar.append((nb.decode("utf-8", "replace"), pos, size, key))
            pos += size
    return daftar


def tulis_rgss_arsip(src, dst, ganti):
    """Arsip RGSS yang sama dengan isi beberapa file diganti {nama di arsip: path file baru}: urutan, nama, dan sandi
    bawaannya tetap, file lain disalin apa adanya. Ditulis bertahap (aman untuk arsip besar di HP)."""
    import mmap
    with open(src, "rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as buf, open(dst, "wb") as o:
        daftar = rgss_indeks(buf)
        ukuran = [os.path.getsize(ganti[n]) if n in ganti else uk for n, _o, uk, _k in daftar]

        def isi(i):
            nama, off, uk, k = daftar[i]
            if nama not in ganti:
                for a in range(off, off + uk, 1 << 20):
                    o.write(buf[a:min(a + (1 << 20), off + uk)])
                return
            with open(ganti[nama], "rb") as h:
                while True:
                    b = h.read(65536)
                    if not b:
                        break
                    b, k = _rgss_dekripsi_k(b, k)
                    o.write(b)
        if buf[7] == 3:
            kunci = (struct.unpack_from("<I", buf, 8)[0] * 9 + 3) & M32
            awal = min((x[1] for x in daftar), default=len(buf))
            kepala, pos, p = bytearray(buf[:awal]), awal, 12
            for uk in ukuran:
                nl = struct.unpack_from("<I", buf, p + 12)[0] ^ kunci
                struct.pack_into("<II", kepala, p, pos ^ kunci, uk ^ kunci)
                p += 16 + nl
                pos += uk
            o.write(kepala)
            for i in range(len(daftar)):
                isi(i)
        else:
            o.write(buf[:8])
            akhir = 8
            for i, (_n, off, uk, k) in enumerate(daftar):
                o.write(buf[akhir:off - 4])                    # panjang nama + nama
                lama = struct.unpack_from("<I", buf, off - 4)[0]
                o.write(struct.pack("<I", lama ^ uk ^ ukuran[i]))
                isi(i)
                akhir = off + uk
            o.write(buf[akhir:])


def buka_rgss_arsip(path, tujuan):
    """Ekstrak Game.rgss3a (VX Ace) atau Game.rgssad/.rgss2a (XP/VX) ke folder tujuan.
    Arsip dibaca lewat mmap (tidak dimuat utuh ke RAM) dan isi ditulis bertahap: aman untuk arsip besar di HP."""
    inti = inti_rust()
    if inti and inti.ada("rgss_ekstrak"):
        try:
            return inti.rgss_ekstrak(path, tujuan)
        except ValueError as e:
            print(f"  [Info] {e}; dicoba lewat Python.")
    import mmap
    n = 0
    with open(path, "rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as buf:
        for nama, off, size, fkey in rgss_indeks(buf):
            dst = path_aman(tujuan, nama)
            if not dst:
                continue
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            with open(dst, "wb") as o:
                pos, k = off, fkey
                while pos < off + size:                  # potongan 64 KB (kelipatan 4: kunci tetap sinkron)
                    step = min(65536, off + size - pos)
                    isi, k = _rgss_dekripsi_k(buf[pos:pos + step], k)
                    o.write(isi)
                    pos += step
            n += 1
    return n


def path_aman(akar, nama):
    """Path tujuan aman di bawah akar: tolak '..'/path absolut, ganti karakter yang tidak sah di Android dengan '_'."""
    rel = re.sub(r'[:*?"<>|\x00-\x1f]', "_", nama.replace("\\", "/")).lstrip("/")
    bagian = [b for b in rel.split("/") if b not in ("", ".")]
    if not bagian or ".." in bagian:
        return None
    return os.path.join(akar, *bagian)


def nama_zip_benar(m):
    """Nama entri zip yang benar. Zip buatan Windows Jepang (package.nw/app.nw) sering menyimpan nama berhuruf Jepang
    dalam Shift-JIS tanpa tanda UTF-8; Python membacanya sebagai cp437 sehingga jadi huruf acak dan file yang dipakai
    game (latar judul, CG) 'hilang'. Dicoba UTF-8 lalu Shift-JIS (cp932); selain itu nama dibiarkan."""
    n = m.filename
    if m.flag_bits & 0x800 or n.isascii():
        return n
    try:
        mentah = n.encode("cp437")
    except UnicodeEncodeError:
        return n
    for kode in ("utf-8", "cp932"):
        try:
            return mentah.decode(kode)
        except UnicodeDecodeError:
            pass
    return n


def buka_zip(path, tujuan):
    dasar = os.path.abspath(tujuan)
    with zipfile.ZipFile(path) as z:
        for m in z.infolist():
            nama = nama_zip_benar(m)
            alvo = os.path.normpath(os.path.join(dasar, nama))
            if not alvo.startswith(dasar + os.sep):
                continue   # cegah path berbahaya
            if nama.endswith("/"):
                os.makedirs(alvo, exist_ok=True)
                continue
            os.makedirs(os.path.dirname(alvo), exist_ok=True)
            with z.open(m) as src, open(alvo, "wb") as dst:
                shutil.copyfileobj(src, dst, 1 << 20)
    return True


def perbaiki_nama_paket(zip_path, isi):
    """Hasil bongkaran lama (sebelum nama Shift-JIS dibaca benar): ganti nama file berhuruf acak ke nama aslinya,
    di tempat, tanpa membongkar ulang (file yang sudah di-inject tetap). -> jumlah file yang diganti namanya."""
    n = 0
    try:
        with zipfile.ZipFile(zip_path) as z:
            for m in z.infolist():
                benar = nama_zip_benar(m)
                if benar == m.filename or benar.endswith("/"):
                    continue
                salah = os.path.join(isi, *m.filename.rstrip("/").split("/"))
                tepat = os.path.join(isi, *benar.split("/"))
                if os.path.isfile(salah) and not os.path.exists(tepat):
                    os.renames(salah, tepat)
                    n += 1
    except (OSError, zipfile.BadZipFile):
        catat_galat_diam()
    return n


_ZIP_MEDIA = (".png", ".jpg", ".jpeg", ".webp", ".gif", ".ogg", ".m4a", ".mp3", ".opus", ".mp4", ".webm", ".zip", ".woff", ".woff2")


def buat_zip(sumber, path):
    tmp = path + ".tmp"
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
        for r, _, fs in os.walk(sumber):
            for f in fs:
                full = os.path.join(r, f)
                z.write(full, os.path.relpath(full, sumber).replace("\\", "/"),      # media sudah terkompresi: disalin apa adanya
                        zipfile.ZIP_STORED if f.lower().endswith(_ZIP_MEDIA) else zipfile.ZIP_DEFLATED)
    os.replace(tmp, path)


def awal_zip_exe(path):
    """Letak awal zip yang ditempel di belakang program .exe (NW.js: 'copy /b nw.exe+package.nw game.exe'), atau 0."""
    with zipfile.ZipFile(path) as z:
        return min((m.header_offset for m in z.infolist()), default=0)


def buat_zip_exe(sumber, path):
    """Bungkus ulang game NW.js satu .exe: bagian program aslinya tetap, zip isi game di belakangnya diganti."""
    awal = awal_zip_exe(path)
    with open(path, "rb") as f:
        program = f.read(awal)
    tmp_zip = path + ".zip.tmp"
    buat_zip(sumber, tmp_zip)
    tmp = path + ".tmp"
    with open(tmp, "wb") as out, open(tmp_zip, "rb") as z:
        out.write(program)
        shutil.copyfileobj(z, out, 1 << 20)
    os.remove(tmp_zip)
    os.replace(tmp, path)


def bungkus_kemasan(sumber, path, tipe):
    """Tulis ulang kemasan dari folder: package.nw/app.nw (zip), app.asar (asar), atau .exe NW.js berisi zip (zipexe)."""
    if tipe == "zipexe":
        buat_zip_exe(sumber, path)
    elif tipe == "zip":
        buat_zip(sumber, path)
    else:
        buat_asar(sumber, path)


def nama_isi_kemasan(path, tipe):
    """Daftar nama berkas di dalam kemasan (pemisah '/'), tanpa membongkar."""
    if tipe in ("zip", "zipexe"):
        with zipfile.ZipFile(path) as z:
            return [nama_zip_benar(m) for m in z.infolist()]
    return sorted(daftar_asar(path))


def _asar_aman(p):
    return not os.path.isabs(p) and ".." not in p.replace("\\", "/").split("/")


def buka_asar(path, tujuan):
    with open(path, "rb") as f:
        head = f.read(16)
        jlen = struct.unpack("<I", head[12:16])[0]
        header = json.loads(f.read(jlen).decode("utf-8"))
        base = 16 + ((jlen + 3) & ~3)

        def walk(node, rel):
            for nama, v in node.get("files", {}).items():
                p = os.path.join(rel, nama)
                if "files" in v:
                    walk(v, p)
                elif not v.get("unpacked") and "link" not in v and _asar_aman(p):
                    f.seek(base + int(v["offset"]))
                    dst = os.path.join(tujuan, p)
                    os.makedirs(os.path.dirname(dst), exist_ok=True)
                    with open(dst, "wb") as o:
                        sisa = int(v["size"])
                        while sisa > 0:
                            b = f.read(min(sisa, 1 << 20))
                            if not b:
                                raise ValueError(f"app.asar terpotong di {p}")
                            o.write(b)
                            sisa -= len(b)
        walk(header, "")
    return True


def daftar_asar(path):
    """Daftar path relatif (pakai /) semua file di dalam sebuah .asar, tanpa mengekstrak."""
    with open(path, "rb") as f:
        head = f.read(16)
        jlen = struct.unpack("<I", head[12:16])[0]
        header = json.loads(f.read(jlen).decode("utf-8"))
    hasil = set()

    def walk(node, rel):
        for nama, v in node.get("files", {}).items():
            p = rel + "/" + nama if rel else nama
            if "files" in v:
                walk(v, p)
            elif not v.get("unpacked") and "link" not in v:
                hasil.add(p)
    walk(header, "")
    return hasil


def lengkapi_dari_asar(path, tujuan):
    """Ekstrak dari .asar HANYA file yang belum ada di folder tujuan (tidak menimpa apa pun). -> jumlah file."""
    n = 0
    with open(path, "rb") as f:
        head = f.read(16)
        jlen = struct.unpack("<I", head[12:16])[0]
        header = json.loads(f.read(jlen).decode("utf-8"))
        base = 16 + ((jlen + 3) & ~3)

        def walk(node, rel):
            nonlocal n
            for nama, v in node.get("files", {}).items():
                p = os.path.join(rel, nama)
                if "files" in v:
                    walk(v, p)
                elif not v.get("unpacked") and "link" not in v and _asar_aman(p):
                    dst = os.path.join(tujuan, p)
                    if os.path.exists(dst):
                        continue
                    f.seek(base + int(v["offset"]))
                    os.makedirs(os.path.dirname(dst), exist_ok=True)
                    with open(dst, "wb") as o:
                        left = int(v["size"])
                        while left > 0:
                            b = f.read(min(left, 1 << 20))
                            if not b:
                                break
                            o.write(b)
                            left -= len(b)
                    n += 1
        walk(header, "")
    return n


def _asar_kepala(path):
    """Kepala .asar -> dict pohon berkas ({} bila bukan asar yang utuh)."""
    try:
        with open(path, "rb") as f:
            jlen = struct.unpack("<I", f.read(16)[12:16])[0]
            return json.loads(f.read(jlen).decode("utf-8"))
    except (OSError, ValueError, struct.error, MemoryError):
        return {}


def _asar_integritas(path, blok=4 << 20):
    """Catatan SHA-256 per berkas seperti yang ditulis alat asar resmi."""
    semua, per = hashlib.sha256(), []
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(blok), b""):
            semua.update(b)
            per.append(hashlib.sha256(b).hexdigest())
    return {"algorithm": "SHA256", "hash": semua.hexdigest(), "blockSize": blok, "blocks": per or [hashlib.sha256(b"").hexdigest()]}


def buat_asar(sumber, path):
    """Tulis app.asar dari folder. Bila di `path` sudah ada asar lama, catatannya dipertahankan: berkas di luar arsip
    ("unpacked", mis. modul .node), tautan, tanda bisa dijalankan, dan catatan integritas per berkas (dihitung ulang)."""
    isi, offset = [], 0
    lama = _asar_kepala(path) if os.path.isfile(path) else {}

    def scan(d, dulu):
        nonlocal offset
        node = {"files": {}}
        dulu = dulu.get("files", {}) if isinstance(dulu, dict) else {}
        nama_semua = set(os.listdir(d)) if os.path.isdir(d) else set()
        for nama in sorted(nama_semua | {n for n, v in dulu.items() if "link" in v or v.get("unpacked") or "files" in v}):
            full, v = os.path.join(d, nama), dulu.get(nama, {})
            if nama not in nama_semua and ("link" in v or v.get("unpacked")):
                node["files"][nama] = v
            elif os.path.isdir(full) or nama not in nama_semua:
                node["files"][nama] = scan(full, v)
                if v.get("unpacked"):
                    node["files"][nama]["unpacked"] = True
            else:
                size = os.path.getsize(full)
                e = node["files"][nama] = {"size": size, "offset": str(offset)}
                if v.get("executable"):
                    e["executable"] = True
                if "integrity" in v:
                    e["integrity"] = _asar_integritas(full)
                isi.append(full)
                offset += size
        return node
    hdr = json.dumps(scan(sumber, lama), separators=(",", ":")).encode("utf-8")
    pad = (-len(hdr)) % 4
    tmp = path + ".tmp"
    with open(tmp, "wb") as o:
        o.write(struct.pack("<IIII", 4, len(hdr) + pad + 8, len(hdr) + pad + 4, len(hdr)))
        o.write(hdr + b"\0" * pad)
        for full in isi:
            with open(full, "rb") as f:
                shutil.copyfileobj(f, o, 1 << 20)
    os.replace(tmp, path)
    if "integrity" in json.dumps(lama)[:200000]:
        akar = os.path.dirname(os.path.dirname(os.path.abspath(path)))
        for f in sorted(os.listdir(akar)) if os.path.isdir(akar) else []:
            if f.lower().endswith(".exe") and _berisi(os.path.join(akar, f), "ELECTRONASAR".encode("utf-16-le")):
                print(f"  [!] {f} mencatat sidik app.asar miliknya. Kalau pemeriksaan itu diaktifkan pembuat game, game menolak "
                      "app.asar yang diubah; NgertiGame tidak melewati pemeriksaan itu.")
                break


def _berisi(path, cari):
    """Apakah berkas besar memuat potongan byte (dibaca bertahap)."""
    try:
        with open(path, "rb") as f:
            ekor = b""
            for b in iter(lambda: f.read(4 << 20), b""):
                if cari in ekor + b:
                    return True
                ekor = b[-len(cari):]
    except OSError:
        pass
    return False


