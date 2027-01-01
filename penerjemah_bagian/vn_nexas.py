# Bagian dari penerjemah.py (vn_nexas). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
# ---------------------------------------------------------- NeXAS (Script.pac / .bin)
# Skrip: [kepala "VER" opsional], u32 n_init + 8n, u32 n_kode + kode (u32 op, u32 arg), u32 n_string, string
# (u32 panjang termasuk NUL + byte), ekor. Kode memakai NOMOR string -> panjang bebas. Pembicara: pola
# (0, nama) (5, 1) (0, pesan). Arsip "PAC\0": n, jenis kompresi (0 polos, 1 LZSS, 2 Huffman, 3 zlib,
# 4 zlib-atau-polos); indeks polos di 0xC atau Huffman di ujung arsip (byte dibalik ~).
KODE_NEXAS = re.compile(r"@v[A-Za-z0-9_]*\d|@[A-Za-z]")


def nx_urai(d):
    p = 0
    if d[:3] == b"VER":
        p = 9
        p += 4 + 4 * _u32(d, p)
    elif len(d) > 8 and d[0] == 9 and d[4:7] == b"VER":
        p = 13
        p += 4 + 4 * _u32(d, p)
    ni = _u32(d, p)
    if ni > len(d) // 8:
        return None
    p += 4 + 8 * ni
    nk = _u32(d, p)
    if nk > len(d) // 8:
        return None
    p += 4
    kode = [struct.unpack_from("<II", d, p + 8 * i) for i in range(nk)]
    p += 8 * nk
    kepala = d[:p]
    ns = _u32(d, p)
    p += 4
    if ns > len(d):
        return None
    st = []
    for _ in range(ns):
        ln = _u32(d, p)
        if ln == 0 or p + 4 + ln > len(d):
            return None
        st.append(d[p + 4:p + 3 + ln])
        p += 4 + ln
    return kepala, kode, st, d[p:]


def nx_enc(st):
    try:
        for b in st:
            b.decode("utf-8")
        if any(max(b, default=0) >= 0x80 for b in st):
            return "utf-8"
    except UnicodeDecodeError:
        pass
    return enc_vn()


def _nx_aset(s):
    c = s.strip()
    if not c or not teks_sumber_vn(c) or aset_jp(c):
        return True
    return bool(re.search(r"\.(png|ogg|opus|wav|jpg|bmp|bin|dat|csv|txt|spm|fnt|ttf|ttc)$", c, re.I))


def nx_teks(kode, st, enc):
    """-> ([(i, teks)], {i_pesan: i_nama})"""
    pembicara = {}
    for i in range(len(kode) - 2):
        if kode[i + 1] == (5, 1) and kode[i][0] == 0 and kode[i + 2][0] == 0:
            a, b = kode[i][1], kode[i + 2][1]
            if a < len(st) and b < len(st):
                nm = st[a].decode(enc, "replace").strip()
                if nm and len(nm) <= 20 and not nm.startswith("@") and (JP.search(nm) or nama_latin(nm) or not _nx_aset(nm)):
                    pembicara[b] = a
    nama_idx = set(pembicara.values())
    out = []
    for i, b in enumerate(st):
        s = b.decode(enc, "replace")
        if i in nama_idx and i not in pembicara or _nx_aset(s) and not (i in pembicara and HURUF.search(s)):
            continue
        out.append((i, s))
    return out, pembicara


def _nx_huff_buka(src, n):
    bit = [0]

    def b1():
        i = bit[0]
        bit[0] += 1
        return src[i >> 3] >> (7 - (i & 7)) & 1

    def bn(k):
        v = 0
        for _ in range(k):
            v = v << 1 | b1()
        return v
    kiri, kanan, tok = {}, {}, [256]

    def pohon():
        if b1():
            v = tok[0]
            tok[0] += 1
            kiri[v] = pohon()
            kanan[v] = pohon()
            return v
        return bn(8)
    akar = pohon()
    out = bytearray()
    while len(out) < n:
        s = akar
        while s >= 256:
            s = kanan[s] if b1() else kiri[s]
        out.append(s)
    return bytes(out)


def _nx_huff_kemas(d):
    import heapq
    frek = Counter(d) or Counter({0: 1})
    hp = [(c, i, ("d", s)) for i, (s, c) in enumerate(frek.items())]
    if len(hp) == 1:
        hp.append((0, len(hp), ("d", (hp[0][2][1] + 1) & 0xFF)))
    heapq.heapify(hp)
    k = len(hp)
    while len(hp) > 1:
        a, b = heapq.heappop(hp), heapq.heappop(hp)
        heapq.heappush(hp, (a[0] + b[0], k, ("n", a[2], b[2])))
        k += 1
    kode, bits = {}, []

    def tulis(nd, pref):
        if nd[0] == "d":
            bits.append("0" + format(nd[1], "08b"))
            kode[nd[1]] = pref or "0"
        else:
            bits.append("1")
            tulis(nd[1], pref + "0")
            tulis(nd[2], pref + "1")
    tulis(hp[0][2], "")
    s = "".join(bits) + "".join(kode[c] for c in d)
    s += "0" * (-len(s) % 8)
    return int(s, 2).to_bytes(len(s) // 8, "big") if s else b""


def nx_pac_indeks(path):
    """-> (jenis, posisi('polos', nama_len)|('huff', awal_indeks), [(nama, off, asli, simpan)])"""
    try:
        uk_f = os.path.getsize(path)
        with open(path, "rb") as h:
            k = h.read(12)
            if k[:3] != b"PAC" or k[3] not in (0, 0x4B):
                return None
            n, jenis = _u32(k, 4), _u32(k, 8)
            if not 0 < n < 2000000 or jenis not in (0, 1, 2, 3, 4):
                return None
            for nl in (0x20, 0x40):
                es = nl + 12
                if 12 + n * es <= uk_f:
                    h.seek(12)
                    idx = h.read(n * es)
                    ok, out = True, []
                    for i in range(n):
                        nm = idx[i * es:i * es + nl].split(b"\0")[0]
                        off, asli, simpan = struct.unpack_from("<III", idx, i * es + nl)
                        if not nm.strip() or off + simpan > uk_f:
                            ok = False
                            break
                        out.append((nm.decode("cp932", "replace"), off, asli, simpan))
                    if ok and out and min(e[1] for e in out) >= 12 + n * es:
                        return jenis, ("polos", nl), out
            h.seek(uk_f - 4)
            isz = _u32(h.read(4), 0)
            if isz >= uk_f or isz > n * 0x4C * 2:
                return None
            h.seek(uk_f - 4 - isz)
            idx = _nx_huff_buka(bytes(c ^ 0xFF for c in h.read(isz)), n * 0x4C)
            out = []
            for i in range(n):
                nm = idx[i * 0x4C:i * 0x4C + 0x40].split(b"\0")[0]
                off, asli, simpan = struct.unpack_from("<III", idx, i * 0x4C + 0x40)
                if not nm.strip() or off + simpan > uk_f:
                    return None
                out.append((nm.decode("cp932", "replace"), off, asli, simpan))
            return jenis, ("huff", uk_f - 4 - isz), out
    except (OSError, struct.error, IndexError, KeyError):
        return None


def _nx_buka(jenis, b, asli):
    if jenis == 0 or (jenis == 4 and len(b) == asli):
        return b
    if jenis == 1:
        return _age_lzss(b, 0, len(b))[:asli]
    if jenis == 2:
        return _nx_huff_buka(b, asli)
    return zlib.decompress(b)


def _nx_kemas(jenis, b):
    if jenis in (0, 4):
        return b
    if jenis == 1:
        return _age_lzss_literal(b)
    if jenis == 2:
        return _nx_huff_kemas(b)
    return zlib.compress(b, 9)


def nx_cek(d, isi):
    for f in isi:
        if f.lower().endswith(".pac"):
            r = nx_pac_indeks(os.path.join(d, f))
            if r and any(e[0].lower().endswith(".bin") for e in r[2]):
                return True
    return False


def nx_sumber(pr):
    dibuat = {os.path.abspath(p) for p in pr.daftar_dibuat()}
    out = []
    for f in sorted(os.listdir(pr.root)):
        p = os.path.join(pr.root, f)
        if not f.lower().endswith(".pac") or os.path.abspath(p) in dibuat:
            continue
        r = nx_pac_indeks(p)
        if not r or not any(e[0].lower().endswith(".bin") for e in r[2]):
            continue
        src = pr.cadangkan(p)
        jenis, _pos, ent = nx_pac_indeks(src)
        with open(src, "rb") as h:
            for nm, off, asli, simpan in ent:
                if not nm.lower().endswith(".bin"):
                    continue
                h.seek(off)
                try:
                    b = _nx_buka(jenis, h.read(simpan), asli)
                    u = nx_urai(b)
                except Exception:
                    continue
                if u and u[2]:
                    out.append((f"{f}/{nm}", p, src, nm, u))
    return out


def nx_ekstrak(pr):
    entries, nama_ada = [], {}
    for rel, _p, _s, _n, (_k, kode, st, _e) in nx_sumber(pr):
        enc = nx_enc(st)
        daftar, pemb = nx_teks(kode, st, enc)
        for i, s in daftar:
            e = entri(rel, f"S{i}", s, "dialog")
            if i in pemb:
                nm = st[pemb[i]].decode(enc, "replace").strip()
                e["pembicara"] = nm
                if nm not in nama_ada:
                    nama_ada[nm] = entri("nama tokoh", f"nama:{nm}", nm, "nama")
            e["grup"] = rel
            entries.append(e)
    return entries + list(nama_ada.values())


def nx_inject(pr, entries, lap):
    tl_nama, per_file = {}, {}
    for e in entries:
        if e.get("kind") == "nama" and e["path"].startswith("nama:"):
            tl = terjemahan_valid(e, KODE_NEXAS, lap)
            if tl is not None:
                tl_nama[e["original"]] = tl.replace("\n", " ").strip()
                lap.dipakai += 1
        else:
            per_file.setdefault(e["file"], {})[e["path"]] = e
    per_arc = {}
    for rel, p, src, nm, (kepala, kode, st, ekor) in nx_sumber(pr):
        daftar = per_file.get(rel, {})
        enc = nx_enc(st)
        st2, ubah = list(st), 0
        daftar_t, pemb = nx_teks(kode, st, enc)
        for i, s in daftar_t:
            e = daftar.get(f"S{i}")
            baru = terjemahan_valid(e, KODE_NEXAS, lap) if e else None
            if baru is not None:
                lap.dipakai += 1
                if baru != s:
                    st2[i] = (teks_sjis_aman(baru) if enc != "utf-8" else baru).encode(enc, "replace")
                    ubah += 1
        for i_nama in set(pemb.values()):
            nm_t = st[i_nama].decode(enc, "replace").strip()
            if nm_t in tl_nama:
                st2[i_nama] = (teks_sjis_aman(tl_nama[nm_t]) if enc != "utf-8" else tl_nama[nm_t]).encode(enc, "replace")
                ubah += 1
        if ubah:
            b = bytearray(kepala + struct.pack("<I", len(st2)))
            for s in st2:
                b += struct.pack("<I", len(s) + 1) + s + b"\0"
            per_arc.setdefault((p, src), {})[nm] = bytes(b + ekor)
    for (p, src), baru in per_arc.items():
        jenis, (bentuk, x), ent = nx_pac_indeks(src)
        tmp = p + ".sementara"
        rek = []
        with open(src, "rb") as h, open(tmp, "wb") as o:
            batas = x if bentuk == "huff" else os.path.getsize(src)
            sisa = batas
            while sisa:
                blk = h.read(min(sisa, 1 << 20))
                if not blk:
                    break
                o.write(blk)
                sisa -= len(blk)
            for nm, off, asli, simpan in ent:
                if nm in baru:
                    b = _nx_kemas(jenis, baru[nm])
                    at = o.tell()
                    o.write(b)
                    rek.append((nm, at, len(baru[nm]), len(b)))
                else:
                    rek.append((nm, off, asli, simpan))
            if bentuk == "huff":
                idx = b"".join(n.encode("cp932", "replace").ljust(0x40, b"\0")[:0x40] + struct.pack("<III", a, b_, c)
                               for n, a, b_, c in rek)
                hz = bytes(c ^ 0xFF for c in _nx_huff_kemas(idx))
                o.write(hz + struct.pack("<I", len(hz)))
        if bentuk == "polos":
            with open(tmp, "r+b") as o:
                for i, (nm, a, b_, c) in enumerate(rek):
                    o.seek(12 + i * (x + 12) + x)
                    o.write(struct.pack("<III", a, b_, c))
        os.replace(tmp, p)
        print(f"  {os.path.basename(p)}: {len(baru)} skrip diperbarui (asli aman di _asli/).")
    return sum(len(b) for b in per_arc.values())


