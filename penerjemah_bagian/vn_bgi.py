# Bagian dari penerjemah.py (vn_bgi). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
# ---------------------------------------------------------- BGI / Ethornell: arsip .arc + DSC + skrip biner
BGI_ARC1, BGI_ARC2 = b"PackFile    ", b"BURIKO ARC20"
BGI_SKRIP = b"BurikoCompiledScriptVer1.00\0"


def bgi_cek(d, isi):
    for f in isi:
        if f.lower().endswith(".arc"):
            try:
                with open(os.path.join(d, f), "rb") as h:
                    if h.read(12) in (BGI_ARC1, BGI_ARC2):
                        return True
            except OSError:
                pass
    return False


def bgi_arc_indeks(path):
    """-> (jenis 1|2, base_data, [(nama, off_relatif, size, posisi_indeks)])"""
    with open(path, "rb") as f:
        h = f.read(16)
        if h[:12] == BGI_ARC1:
            jenis, lebar, nlen = 1, 0x20, 0x10
        elif h[:12] == BGI_ARC2:
            jenis, lebar, nlen = 2, 0x80, 0x60
        else:
            raise ValueError("bukan arsip BGI")
        cnt = _u32(h, 12)
        if cnt > 0xfffff:
            raise ValueError("jumlah entri arsip BGI tidak wajar")
        idx = f.read(lebar * cnt)
    out = []
    for i in range(cnt):
        p = i * lebar
        nama = idx[p:p + nlen].split(b"\0")[0].decode("cp932", "replace")
        out.append((nama, _u32(idx, p + nlen), _u32(idx, p + nlen + 4), 16 + p))
    return jenis, 16 + lebar * cnt, out


def dsc_buka(b):
    """Dekompresi 'DSC FORMAT 1.00' (Huffman + LZ, tabel kedalaman diacak dengan generator kunci).
    Memakai inti Rust bila ada (hasil identik), selain itu jalur Python."""
    h = pakai_inti("dsc_buka", b)
    return h if h is not None else _dsc_buka_py(b)


def _dsc_buka_py(b):
    magic = (b[0] | (b[1] << 8)) << 16
    kunci, ukuran, jml = _u32(b, 0x10), _u32(b, 0x14), _u32(b, 0x18)
    kodes = []
    for i in range(512):
        v0 = (20021 * (kunci & 0xffff)) & 0xffffffff
        v1 = ((magic | (kunci >> 16)) * 20021 + kunci * 346) & 0xffffffff
        v1 = (v1 + (v0 >> 16)) & 0xffff
        kunci = ((v1 << 16) + (v0 & 0xffff) + 1) & 0xffffffff
        d = (b[0x20 + i] - (v1 & 0xff)) & 0xff
        if d:
            kodes.append((d, i))
    kodes.sort()
    simpul = {}                                  # indeks -> kode (daun) atau (kiri, kanan)
    letak = [[0], []]
    nxt, perlu, kedalaman, sisi, n = 1, 1, 0, 0, 0
    while n < len(kodes):
        cur, sisi = sisi, sisi ^ 1
        ada = 0
        while n < len(kodes) and kodes[n][0] == kedalaman:
            simpul[letak[cur][ada]] = kodes[n][1]
            ada += 1
            n += 1
        if n >= len(kodes):                      # semua kode sudah dapat tempat: tidak perlu cabang baru
            break
        buat = perlu - ada
        if buat * 2 > 2 * (len(kodes) - n) + 512:
            raise ValueError("pohon Huffman DSC rusak")   # cegah tabel kedalaman rusak menghabiskan memori
        letak[sisi] = [0] * (buat * 2)
        for i in range(buat):
            letak[sisi][2 * i], letak[sisi][2 * i + 1] = nxt, nxt + 1
            simpul[letak[cur][ada + i]] = (nxt, nxt + 1)
            nxt += 2
        kedalaman += 1
        perlu = buat * 2
    bits = int.from_bytes(b[0x220:], "big")
    nbit = (len(b) - 0x220) * 8
    pos, out = 0, bytearray()
    for _ in range(jml):
        node = simpul[0]
        while isinstance(node, tuple):
            if pos >= nbit:
                raise ValueError("data DSC terpotong")
            node = simpul[node[(bits >> (nbit - 1 - pos)) & 1]]
            pos += 1
        if node >= 256:
            if pos + 12 > nbit:
                break
            off = ((bits >> (nbit - 12 - pos)) & 0xfff) + 2
            pos += 12
            cnt = (node & 0xff) + 2
            src = len(out) - off
            for k in range(cnt):
                out.append(out[src + k])
        else:
            out.append(node)
    return bytes(out[:ukuran])


def bgi_isi(raw):
    return dsc_buka(raw) if raw[:16] == b"DSC FORMAT 1.00\0" else raw


def bgi_pindai(d):
    """Cari pointer teks di skrip 'BurikoCompiledScriptVer1.00'.
    Perintah push-string = dword 0x03 + alamat (relatif awal kode) yang menunjuk ke AWAL string di kolam string akhir file.
    -> (awal_kode, [(posisi_pointer, alamat, jenis 'M'|'N'|'P')])"""
    if not d.startswith(BGI_SKRIP) or len(d) < 0x24:
        return None, []
    co = 0x1C + _u32(d, 0x1C)
    n = len(d)
    calon = {}
    for p in range(co, n - 7, 4):
        if d[p] == 3 and d[p + 1:p + 4] == b"\0\0\0":
            a = _u32(d, p + 4)
            t = co + a
            if co < t < n and d[t - 1] == 0 and d.find(b"\0", t) > 0:
                calon[p] = a
    if not calon:
        return co, []
    kolam = min((a for p, a in calon.items() if co + a > p), default=None)
    if kolam is None:
        return co, []
    push = {p: a for p, a in calon.items() if p < co + kolam and a >= kolam}

    def op(q):
        return _u32(d, q) if co <= q <= n - 4 else None

    def s(a):
        t = co + a
        return d[t:d.index(b"\0", t)]

    hasil = {}
    for p, a in sorted(push.items()):
        o = op(p + 8)
        if o in (0x140, 0x143):
            hasil[p] = "M"
            if p - 8 in push:
                hasil[p - 8] = "N"
        elif o == 0x145 and p - 8 in push:
            hasil[p] = "N"
            hasil[p - 8] = "M"
        elif o == 0x160 or (o == 0x1C and s(a) in (b"_SelectEx", b"_SelectExtend")):
            q = p if o == 0x160 else p - 8
            while q in push:
                hasil[q] = "P"
                q -= 8
    return co, [(p, push[p], j) for p, j in sorted(hasil.items()) if s(push[p]).strip()]


def bgi_sumber(pr):
    """-> [(nama_arsip, path_arsip_bersih, nama_entri, data_skrip)]"""
    dibuat = {os.path.abspath(p) for p in pr.daftar_dibuat()}
    out = []
    for f in sorted(os.listdir(pr.root)):
        p = os.path.join(pr.root, f)
        if not f.lower().endswith(".arc") or not os.path.isfile(p) or os.path.abspath(p) in dibuat:
            continue
        try:
            with open(p, "rb") as h:
                if h.read(12) not in (BGI_ARC1, BGI_ARC2):
                    continue
            src = pr.cadangkan(p)
            _j, base, ents = bgi_arc_indeks(src)
            with open(src, "rb") as h:
                for nama, off, size, _ip in ents:
                    h.seek(base + off)
                    kepala = h.read(min(size, 32))
                    if not (kepala.startswith(BGI_SKRIP) or kepala.startswith(b"DSC FORMAT 1.00\0")):
                        continue
                    h.seek(base + off)
                    try:
                        data = bgi_isi(h.read(size))
                    except Exception:
                        continue
                    if data.startswith(BGI_SKRIP):
                        out.append((f, src, nama, data))
        except Exception as e:
            lewati_berkas(pr, f, e, "skrip di arsip itu")
    return out


def bgi_ekstrak(pr):
    entries, nama_ada = [], {}
    for arc, _src, nama, d in bgi_sumber(pr):
        co, ptr = bgi_pindai(d)
        rel = f"{arc}/{nama}"
        nm_aktif = None
        for p, a, j in ptr:
            t = co + a
            teks = d[t:d.index(b"\0", t)].decode(enc_vn(), "replace")
            if j == "N":
                nm_aktif = teks
                if teks not in nama_ada:
                    nama_ada[teks] = entri("nama tokoh", f"nama:{teks}", teks, "nama")
                continue
            e = entri(rel, f"{j}{p:x}", teks, "dialog" if j == "M" else "pilihan")
            if j == "M" and nm_aktif:
                e["pembicara"] = nm_aktif
            nm_aktif = None
            e["grup"] = rel
            entries.append(e)
    return entries + list(nama_ada.values())


def bgi_arc_tulis(src, dst, ganti):
    """Bangun ulang arsip BGI: entri di 'ganti' {nama: bytes} diganti (disimpan tanpa kompresi), sisanya disalin apa adanya."""
    jenis, base, ents = bgi_arc_indeks(src)
    with open(src, "rb") as f:
        kepala = bytearray(f.read(base))
    nlen = 0x10 if jenis == 1 else 0x60
    tmp = dst + ".sementara"
    with open(src, "rb") as f, open(tmp, "wb") as o:
        o.write(kepala)
        pos = 0
        for nama, off, size, ip in ents:
            if nama in ganti:
                data = ganti[nama]
                o.write(data)
                n = len(data)
            else:
                f.seek(base + off)
                sisa = size
                while sisa:
                    blok = f.read(min(sisa, 1 << 20))
                    if not blok:
                        break
                    o.write(blok)
                    sisa -= len(blok)
                n = size
            struct.pack_into("<II", kepala, ip + nlen, pos, n)
            pos += n
        o.seek(0)
        o.write(kepala)
    os.replace(tmp, dst)


def bgi_inject(pr, entries, lap):
    tl_nama, per_file = {}, {}
    for e in entries:
        if e.get("kind") == "nama" and e["path"].startswith("nama:"):
            tl = terjemahan_valid(e, KODE_BGI, lap)
            if tl is not None:
                tl_nama[e["original"]] = tl.replace("\n", " ").strip()
                lap.dipakai += 1
        else:
            per_file.setdefault(e["file"], {})[e["path"]] = e
    per_arc = {}
    for arc, src, nama, d in bgi_sumber(pr):
        rel = f"{arc}/{nama}"
        daftar = per_file.get(rel, {})
        if not daftar and not tl_nama:
            continue
        co, ptr = bgi_pindai(d)
        out, ekor, sudah = bytearray(d), bytearray(), {}
        for p, a, j in ptr:
            t = co + a
            asli = d[t:d.index(b"\0", t)].decode(enc_vn(), "replace")
            if j == "N":
                baru = tl_nama.get(asli)
            else:
                e = daftar.get(f"{j}{p:x}")
                baru = terjemahan_valid(e, KODE_BGI, lap) if e else None
                if baru is not None:
                    lap.dipakai += 1
            if baru is None or baru == asli:
                continue
            raw = teks_sjis_aman(baru).encode(enc_vn(), "replace")
            if raw not in sudah:
                sudah[raw] = len(d) + len(ekor) - co
                ekor += raw + b"\0"
            struct.pack_into("<I", out, p + 4, sudah[raw])
        if ekor:
            per_arc.setdefault((arc, src), {})[nama] = bytes(out + ekor)
    for (arc, src), ganti in per_arc.items():
        bgi_arc_tulis(src, os.path.join(pr.root, arc), ganti)
        print(f"  {arc}: {len(ganti)} skrip diperbarui (arsip dibangun ulang; asli aman di _asli/).")
    return sum(len(g) for g in per_arc.values())


