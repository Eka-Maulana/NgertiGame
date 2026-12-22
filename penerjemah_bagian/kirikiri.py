# Bagian dari penerjemah.py (kirikiri). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
# ==========================================================
# KIRIKIRI / KAG3  (.ks di folder atau di dalam .xp3)  -> berlaku juga untuk Kirikiroid2
# ==========================================================
XP3_MAGIC = b"XP3\r\n \n\x1a\x8b\x67\x01"


def xp3_indeks(f):
    f.seek(0)
    if f.read(11) != XP3_MAGIC:
        raise ValueError("bukan arsip XP3")
    off = struct.unpack("<Q", f.read(8))[0]
    if off == 0x17:
        _ver, _flag, _tsize, off = struct.unpack("<IBQQ", f.read(21))
    f.seek(off)
    flag = f.read(1)[0]
    if flag & 7 == 1:
        csize, _rsize = struct.unpack("<QQ", f.read(16))
        data = zlib.decompress(f.read(csize))
    else:
        data = f.read(struct.unpack("<Q", f.read(8))[0])
    files, pos = {}, 0
    while pos + 12 <= len(data):
        tag, size = data[pos:pos + 4], struct.unpack("<Q", data[pos + 4:pos + 12])[0]
        chunk = data[pos + 12:pos + 12 + size]
        pos += 12 + size
        if tag != b"File":
            continue
        nama, segs, prot, p = None, [], False, 0
        while p + 12 <= len(chunk):
            t2, s2 = chunk[p:p + 4], struct.unpack("<Q", chunk[p + 4:p + 12])[0]
            c2 = chunk[p + 12:p + 12 + s2]
            p += 12 + s2
            if t2 == b"info":
                fl, _o, _a, nl = struct.unpack("<IQQH", c2[:22])
                nama = c2[22:22 + nl * 2].decode("utf-16-le", "replace").replace("\\", "/")
                prot = bool(fl & 0x80000000)
            elif t2 == b"segm":
                for i in range(0, len(c2) - 27, 28):
                    segs.append(struct.unpack("<IQQQ", c2[i:i + 28]))
        if nama:
            files[nama] = (segs, prot)
    return files


def xp3_baca(f, segs):
    out = bytearray()
    for fl, o, _osz, asz in segs:
        f.seek(o)
        b = f.read(asz)
        out += zlib.decompress(b) if (fl & 7) == 1 else b
    return bytes(out)


def xp3_tulis(path, files):
    """Tulis arsip XP3 sederhana (tanpa enkripsi). files: {nama: bytes}"""
    tmp = path + ".tmp"
    with open(tmp, "wb") as o:
        o.write(XP3_MAGIC + b"\0" * 8)
        daftar = []
        for nama, data in files.items():
            off = o.tell()
            o.write(data)
            daftar.append((nama, off, len(data), zlib.adler32(data) & 0xFFFFFFFF))
        idx = b""
        for nama, off, n, ad in daftar:
            nb = nama.encode("utf-16-le")
            info = struct.pack("<IQQH", 0, n, n, len(nb) // 2) + nb
            segm = struct.pack("<IQQQ", 0, off, n, n)
            body = (b"info" + struct.pack("<Q", len(info)) + info + b"segm" + struct.pack("<Q", len(segm)) + segm +
                    b"adlr" + struct.pack("<Q", 4) + struct.pack("<I", ad))
            idx += b"File" + struct.pack("<Q", len(body)) + body
        zi = zlib.compress(idx)
        ioff = o.tell()
        o.write(b"\x01" + struct.pack("<QQ", len(zi), len(idx)) + zi)
        o.seek(11)
        o.write(struct.pack("<Q", ioff))
    os.replace(tmp, path)


def kiri_buka_teks(raw):
    """Teks KiriKiri yang disamarkan (header FE FE <mode> FF FE): mode 0 XOR, 1 tukar bit, 2 zlib.
    -> bytes UTF-16LE ber-BOM yang bisa dibaca biasa (engine juga membaca teks polos), atau raw bila bukan samaran."""
    if len(raw) < 5 or raw[:2] != b"\xfe\xfe" or raw[3:5] != b"\xff\xfe":
        return raw
    mode, isi = raw[2], raw[5:]
    if mode == 2:
        csz, _usz = struct.unpack_from("<QQ", isi, 0)
        return b"\xff\xfe" + zlib.decompress(isi[16:16 + csz])
    n = len(isi) // 2
    ch = list(struct.unpack(f"<{n}H", isi[:n * 2]))
    if mode == 0:
        ch = [c ^ (((c & 0xFE) << 8) ^ 1) if c >= 0x20 else c for c in ch]
    elif mode == 1:
        ch = [((c & 0xAAAA) >> 1) | ((c & 0x5555) << 1) for c in ch]
    else:
        raise ValueError(f"samaran teks KiriKiri mode {mode} belum dikenal")
    return b"\xff\xfe" + struct.pack(f"<{n}H", *ch)


def _ks_masuk_akal(b):
    """Apakah byte ini terlihat seperti skrip .ks/.tjs polos?"""
    contoh = b[:2048]
    if b[:2] == b"\xff\xfe":
        daftar_enc, contoh = ("utf-16-le",), contoh[2:len(contoh) // 2 * 2]
    elif b[:2] == b"\xfe\xff":
        daftar_enc, contoh = ("utf-16-be",), contoh[2:len(contoh) // 2 * 2]
    else:
        daftar_enc = ("utf-8", "cp932")
        if b[:3] == b"\xef\xbb\xbf":
            contoh = contoh[3:]
    for enc in daftar_enc:
        try:
            t = contoh.decode(enc)
        except UnicodeDecodeError:
            try:
                t = contoh[:-1].decode(enc)
            except UnicodeDecodeError:
                continue
        kontrol = sum(1 for c in t if ord(c) < 32 and c not in "\r\n\t")
        if t and kontrol <= len(t) * 0.01 and re.search(r"[\[@*;]", t) and sum(c.isalpha() for c in t) >= len(t) * 0.2:
            return True
    return False


def kiri_coba_buka(data):
    """Entri XP3 bertanda 'protected': sering tetap polos, kadang disamarkan header FE FE, kadang XOR 1 byte.
    -> (data_polos, kunci_xor_atau_None) atau None bila memang terenkripsi (cxdec dsb.)."""
    if data[:2] == b"\xfe\xfe":
        try:
            return kiri_buka_teks(data), None
        except Exception:
            return None
    if _ks_masuk_akal(data):
        return data, None
    if len(data) >= 2:
        k = data[0] ^ 0xFF
        if data[1] ^ k == 0xFE:                         # XOR konstan: BOM UTF-16 muncul setelah di-XOR
            polos = bytes(x ^ k for x in data)
            if _ks_masuk_akal(polos):
                return polos, k
        contoh = data[:4096]
        def skor(k):           # skrip KAG penuh dengan [ ] @ * ; dan baris baru
            return sum(contoh.count(c ^ k) for c in b"[]@*;\n\r")
        for k in sorted(range(1, 256), key=skor, reverse=True)[:4]:
            polos = bytes(x ^ k for x in data)
            if _ks_masuk_akal(polos):
                return polos, k
    return None


def kiri_sumber(pr):
    """-> {nama_kecil: (nama_relatif, path_sumber_bersih)} untuk semua .ks. Loose asli > patch*.xp3 > xp3 lain."""
    dibuat = {os.path.abspath(p) for p in pr.daftar_dibuat()}
    hasil, terenkripsi, dibuka_xor = {}, 0, 0
    f_kunci = os.path.join(pr.kerja, "xp3_kunci.json")
    kunci_xor = baca_json(f_kunci) if os.path.exists(f_kunci) else {}
    xp3 = sorted((f for f in os.listdir(pr.root) if f.lower().endswith(".xp3")),
                 key=lambda f: (f.lower().startswith("patch"), f.lower()))
    for f in xp3:
        p = os.path.join(pr.root, f)
        if os.path.abspath(p) in dibuat:
            continue
        try:
            with open(p, "rb") as fh:
                for nama, (segs, prot) in xp3_indeks(fh).items():
                    if not nama.lower().endswith((".ks", ".scn")) or ".." in nama.split("/"):
                        continue
                    dst = os.path.join(pr.kerja, "xp3", *nama.split("/"))
                    if not os.path.exists(dst):
                        isi = xp3_baca(fh, segs)
                        if prot or isi[:2] == b"\xfe\xfe":
                            buka = kiri_coba_buka(isi)
                            if buka is None:
                                terenkripsi += 1
                                continue
                            isi, kunci = buka
                            if kunci is not None:
                                kunci_xor[nama] = kunci
                                dibuka_xor += 1
                        os.makedirs(os.path.dirname(dst), exist_ok=True)
                        with open(dst, "wb") as g:
                            g.write(isi)
                    hasil[nama.lower()] = (nama, dst)
        except Exception as e:
            print(f"[SKIP] {f}: {e.__class__.__name__}: {str(e)[:80]}")
    for r, ds, fs in os.walk(pr.root):
        for f in fs:
            if f.lower().endswith((".ks", ".scn")):
                full = os.path.join(r, f)
                if os.path.abspath(full) in dibuat:
                    continue
                rel = os.path.relpath(full, pr.root).replace("\\", "/")
                hasil[rel.lower()] = (rel, pr.cadangkan(full))
    if kunci_xor:
        simpan_json(f_kunci, kunci_xor)
    if dibuka_xor:
        print(f"  [Info] {dibuka_xor} skrip XP3 tersamar XOR berhasil dibuka; patch.xp3 akan disamarkan dengan kunci yang sama.")
    if terenkripsi:
        print(f"[Peringatan] {terenkripsi} file .ks di XP3 terenkripsi khusus (mis. cxdec, kunci beda tiap game) dan "
              f"dilewati. Bongkar dulu dengan alat khusus (mis. GARbro di PC), taruh hasilnya di folder game, lalu ulangi.")
    return hasil


def kiri_ekstrak(pr):
    entries, nama_ada = [], {}
    for key, (rel, src) in sorted(kiri_sumber(pr).items()):
        if key.endswith(".scn"):
            try:
                entries += scn_ekstrak_file(rel, _baca(src, "rb"), nama_ada)
            except Exception as e:
                print(f"[SKIP] {rel}: {e}")
            continue
        try:
            baris, _meta, _nl = baca_ks(src)
        except Exception as e:
            print(f"[SKIP] {rel}: {e}")
            continue
        pem = pembicara_per_baris(baris)
        lbl = label_per_baris(baris)
        for it in klasifikasi_ks(baris, hash_nama=False, tag_attr={}, kag=True):
            if it[0] == "teks":
                entries.append(entri(rel, f"L{it[1]}-{it[2]}", "\n".join(baris[it[1]:it[2] + 1]), "dialog"))
                entries[-1]["grup"] = f"{rel} {lbl[it[1]]}"
                p_ = next((pem[j] for j in range(it[1], it[2] + 1) if pem[j]), "")   # 【nama】 bisa di baris ke-2
                if p_:
                    entries[-1]["pembicara"] = p_
    return entries + list(nama_ada.values())


def kiri_inject(pr, entries, lap):
    sumber = kiri_sumber(pr)
    per_file, tl_nama = {}, {}
    for e in entries:
        if e.get("kind") == "nama" and e["path"].startswith("nama:"):
            tl = terjemahan_valid(e, KODE_TYRANO, lap)
            if tl is not None:
                tl_nama[e["original"]] = tl.replace("\n", " ").strip()
                lap.dipakai += 1
            continue
        per_file.setdefault(e["file"], []).append(e)
    if tl_nama:                                    # .scn tanpa entri teks tetap perlu nama tokoh diterjemahkan
        for key, (rel, _src) in sumber.items():
            if key.endswith(".scn"):
                per_file.setdefault(rel, [])
    ditulis = {}
    for rel, daftar in per_file.items():
        if rel.lower() not in sumber:
            continue
        _nama, src = sumber[rel.lower()]
        if rel.lower().endswith(".scn"):
            try:
                data = scn_inject_file(_baca(src, "rb"), {e["path"]: e for e in daftar}, tl_nama, lap, KODE_TYRANO)
            except Exception as e:
                print(f"[SKIP] {rel}: {e}")
                continue
            if data is None:
                continue
            tujuan = os.path.join(pr.root, *rel.split("/"))
            baru = not os.path.exists(tujuan)
            tulis_atomik(tujuan, data)
            if baru:
                pr.catat_baru(tujuan)
            ditulis[rel] = data
            continue
        baris, meta, nl = baca_ks(src)
        hasil = ks_terapkan(baris, daftar, lap)
        if hasil == baris:
            continue
        tujuan = os.path.join(pr.root, *rel.split("/"))
        baru = not os.path.exists(tujuan)
        os.makedirs(os.path.dirname(tujuan), exist_ok=True)
        tulis_ks(tujuan, hasil, meta, nl)
        if baru:
            pr.catat_baru(tujuan)
        ditulis[rel] = _baca(tujuan, "rb")
    patch = os.path.join(pr.root, "patch.xp3")
    if ditulis and SET["buat_patch_xp3"]:
        if os.path.exists(patch) and os.path.abspath(patch) not in {os.path.abspath(p) for p in pr.daftar_dibuat()}:
            print("  [Info] Game sudah punya patch.xp3 sendiri, jadi patch.xp3 baru tidak dibuat (file .ks lepas tetap ditulis).")
        else:
            f_kunci = os.path.join(pr.kerja, "xp3_kunci.json")
            kunci = baca_json(f_kunci) if os.path.exists(f_kunci) else {}
            kunci_sama = set(kunci.values())
            if kunci and len(kunci_sama) == 1:       # filter XOR konstan arsip game juga dipakai saat membaca patch.xp3
                k = kunci_sama.pop()
                ditulis = {n: bytes(x ^ k for x in d) for n, d in ditulis.items()}
            xp3_tulis(patch, ditulis)
            pr.catat_baru(patch)
            print(f"  patch.xp3 dibuat ({len(ditulis)} file). File .ks lepas juga ditulis di folder game.")
    return len(ditulis)


