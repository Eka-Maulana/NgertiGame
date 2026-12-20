"""Bahan uji porting Unity: resources.arsc kecil dan assembly .NET dengan kelas SteamManager.
buat_arsc("com.x.y", {"game_view_content_description": "Game view"}) -> bytes resources.arsc (satu paket 0x7f,
tipe 'string'). buat_dll_steam() -> bytes Assembly-CSharp tiruan: SteamManager.Awake memanggil Application.Quit()
dan Application.Quit(int); SteamManager.OnApplicationQuit dan MenuUtama.Keluar juga memanggil Quit() (tidak boleh
diubah)."""
import struct


def _pool(strings):
    """String pool UTF-16 (flags 0)."""
    data, offs = bytearray(), []
    for s in strings:
        offs.append(len(data))
        data += struct.pack("<H", len(s)) + s.encode("utf-16-le") + b"\0\0"
    while len(data) % 4:
        data += b"\0"
    hs = 28
    mulai = hs + 4 * len(strings)
    return struct.pack("<HHIIIIII", 0x0001, hs, mulai + len(data), len(strings), 0, 0, mulai, 0) + \
        struct.pack(f"<{len(strings)}I", *offs) + bytes(data)


def buat_arsc(paket, teks):
    nama = list(teks)
    glob = _pool([teks[n] for n in nama])
    tipe_pool, kunci_pool = _pool(["string"]), _pool(nama)
    spec = struct.pack("<HHIBBHI", 0x0202, 16, 16 + 4 * len(nama), 1, 0, 0, len(nama)) + b"\0" * (4 * len(nama))
    config = struct.pack("<I", 64) + b"\0" * 60
    hs_t = 20 + 64
    entri = b"".join(struct.pack("<HHI", 8, 0, i) + struct.pack("<HBBI", 8, 0, 0x03, i) for i in range(len(nama)))
    offs = b"".join(struct.pack("<I", 16 * i) for i in range(len(nama)))
    mulai_e = hs_t + len(offs)
    tipe = struct.pack("<HHIBBHII", 0x0201, hs_t, mulai_e + len(entri), 1, 0, 0, len(nama), mulai_e) + config + offs + entri
    hs_p = 288
    nama_pk = paket.encode("utf-16-le").ljust(256, b"\0")
    off_tipe = hs_p
    off_kunci = off_tipe + len(tipe_pool)
    isi = tipe_pool + kunci_pool + spec + tipe
    pk = struct.pack("<HHII", 0x0200, hs_p, hs_p + len(isi), 0x7F) + nama_pk + struct.pack("<IIIII", off_tipe, 1, off_kunci, len(nama), 0)
    pk += isi
    return struct.pack("<HHII", 0x0002, 12, 12 + len(glob) + len(pk), 1) + glob + pk


def buat_dll_steam(datapath=False):
    strings = bytearray(b"\0")
    cache = {}

    def s(t):
        if t not in cache:
            cache[t] = len(strings)
            strings.extend(t.encode() + b"\0")
        return cache[t]
    blob = bytearray(b"\0")

    def b(x):
        i = len(blob)
        blob.extend(bytes([len(x)]) + x)
        return i
    sig_void, sig_int = b(b"\x00\x00\x01"), b(b"\x00\x01\x01\x08")
    sig_m = b(b"\x20\x00\x01")
    sig_str = b(b"\x00\x00\x0e")
    tok_q, tok_qi = 0x0A000001, 0x0A000002
    call_q, call_qi = b"\x28" + struct.pack("<I", tok_q), b"\x28" + struct.pack("<I", tok_qi)
    kode = {"Awake": b"\x17\x26" + call_q + b"\x16" + call_qi + b"\x2a",
            "OnApplicationQuit": call_q + b"\x2a",
            "Keluar": call_q + b"\x2a"}
    urutan = [("SteamManager", "Awake"), ("SteamManager", "OnApplicationQuit"), ("MenuUtama", "Keluar")]
    teks_base = 0x2000 + 72
    bodies, rva = bytearray(), []
    for _k, m in urutan:
        while (teks_base + len(bodies)) % 4:
            bodies += b"\0"
        rva.append(teks_base + len(bodies))
        il = kode[m]
        bodies += bytes([len(il) << 2 | 2]) + il
    while (teks_base + len(bodies)) % 4:
        bodies += b"\0"
    tr = struct.pack("<HHH", 1 << 2, s("Application"), s("UnityEngine")) + struct.pack("<HHH", 1 << 2, s("MonoBehaviour"), s("UnityEngine"))
    td = struct.pack("<IHHHHH", 0, s("<Module>"), 0, 0, 1, 1)
    td += struct.pack("<IHHHHH", 0x100001, s("SteamManager"), 0, (2 << 2) | 1, 1, 1)
    td += struct.pack("<IHHHHH", 0x100001, s("MenuUtama"), s("Game"), (2 << 2) | 1, 1, 3)
    md = b"".join(struct.pack("<IHHHHH", rva[i], 0, 0x86, s(m), sig_m, 1) for i, (_k, m) in enumerate(urutan))
    mr = struct.pack("<HHH", (1 << 3) | 1, s("Quit"), sig_void) + struct.pack("<HHH", (1 << 3) | 1, s("Quit"), sig_int)
    if datapath:
        mr += struct.pack("<HHH", (1 << 3) | 1, s("get_dataPath"), sig_str)
    rows = {0: 1, 1: 2, 2: 3, 6: 3, 0x0A: 3 if datapath else 2}
    valid = sum(1 << t for t in rows)
    tbl = struct.pack("<IBBBBQQ", 0, 2, 0, 0, 1, valid, 0) + b"".join(struct.pack("<I", rows[t]) for t in sorted(rows))
    tbl += struct.pack("<HHHHH", 0, s("Assembly-CSharp.dll"), 1, 0, 0) + tr + td + md + mr
    while len(tbl) % 4:
        tbl += b"\0"
    while len(strings) % 4:
        strings += b"\0"
    while len(blob) % 4:
        blob += b"\0"
    streams = [("#~", tbl), ("#Strings", bytes(strings)), ("#US", b"\0\0\0\0"), ("#GUID", bytes(range(16))), ("#Blob", bytes(blob))]
    ver = b"v4.0.30319\0\0"
    hdr_len = 16 + len(ver) + 4 + sum(8 + ((len(n) + 4) & ~3) for n, _ in streams)
    root = bytearray(b"BSJB" + struct.pack("<HHII", 1, 1, 0, len(ver)) + ver + struct.pack("<HH", 0, len(streams)))
    off, isi = hdr_len, bytearray()
    for n, d in streams:
        root += struct.pack("<II", off, len(d)) + n.encode() + b"\0" * (4 - len(n) % 4)
        off += len(d)
        isi += d
    md_bytes = bytes(root) + bytes(isi)
    md_rva = teks_base + len(bodies)
    teks = struct.pack("<IHHIII", 72, 2, 5, md_rva, len(md_bytes), 1) + b"\0" * 52 + bytes(bodies) + md_bytes
    raw_teks = len(teks) + (-len(teks)) % 0x200
    dos = bytearray(0x80)
    dos[:2] = b"MZ"
    struct.pack_into("<I", dos, 0x3C, 0x80)
    coff = struct.pack("<HHIIIHH", 0x14C, 1, 0, 0, 0, 0xE0, 0x2102)
    opt = bytearray(struct.pack("<HBBIIIIIIIIIHHHHHHIIIIHHIIIIII", 0x10B, 8, 0, raw_teks, 0, 0, 0, 0x2000, 0,
                                0x10000000, 0x2000, 0x200, 4, 0, 0, 0, 4, 0, 0, 0x4000 + raw_teks, 0x200, 0, 3,
                                0x8540, 0x100000, 0x1000, 0x100000, 0x1000, 0, 16))
    dd = bytearray(16 * 8)
    struct.pack_into("<II", dd, 14 * 8, 0x2000, 72)
    opt += dd
    sek = b".text\0\0\0" + struct.pack("<IIIIIIHHI", len(teks), 0x2000, raw_teks, 0x200, 0, 0, 0, 0, 0x60000020)
    head = bytes(dos) + b"PE\0\0" + coff + bytes(opt) + sek
    head += b"\0" * (0x200 - len(head))
    return head + teks + b"\0" * (raw_teks - len(teks))


def buat_serialized(target, format_=22, unity="2021.3.17f1", isi=b"data-game"):
    """Kepala SerializedFile Unity (format 17 atau 22) + isi; target = BuildTarget (19 = Windows 64-bit)."""
    meta = unity.encode() + b"\0" + struct.pack("<i", target) + b"\0" + b"\0" * 8
    if format_ >= 22:
        doff = 48 + len(meta)
        total = doff + len(isi)
        kepala = struct.pack(">IIII", 0, 0, format_, 0) + b"\0\0\0\0" + struct.pack(">IQQQ", len(meta), total, doff, 0)
    else:
        doff = 20 + len(meta)
        total = doff + len(isi)
        kepala = struct.pack(">IIII", len(meta), total, format_, doff) + b"\0\0\0\0"
    return kepala + meta + isi


def buat_exe_ikon(ikon):
    """.exe PE32 kecil dengan satu grup ikon. ikon = [(lebar, tinggi, bit, data)] (data PNG atau DIB)."""
    va = 0x1000
    # tata letak .rsrc: dir akar (2 jenis) | dir jenis 3 | dir jenis 14 | dir nama per ikon | dir bahasa | data entry | data
    def dir_(entri):
        return struct.pack("<IIHHHH", 0, 0, 0, 0, 0, len(entri)) + b"".join(struct.pack("<II", a, b) for a, b in entri)
    n = len(ikon)
    grp = struct.pack("<HHH", 0, 1, n) + b"".join(
        struct.pack("<BBBBHHIH", w & 0xFF, h & 0xFF, 0, 0, 1, bit, len(dt), i + 1) for i, (w, h, bit, dt) in enumerate(ikon))
    daun = [dt for _w, _h, _b, dt in ikon] + [grp]          # ikon 1..n lalu grup
    uk_dir = lambda k: 16 + 8 * k
    o_akar = 0
    o_t3 = o_akar + uk_dir(2)
    o_t14 = o_t3 + uk_dir(n)
    o_nama = o_t14 + uk_dir(1)                                  # n+1 dir bahasa (1 entri)
    o_de = o_nama + (n + 1) * uk_dir(1)
    o_data = o_de + 16 * (n + 1)
    data, rva_d = b"", []
    for dt in daun:
        while len(data) % 4:
            data += b"\0"
        rva_d.append(va + o_data + len(data))
        data += dt
    rs = dir_([(3, 0x80000000 | o_t3), (14, 0x80000000 | o_t14)])
    rs += dir_([(i + 1, 0x80000000 | (o_nama + uk_dir(1) * i)) for i in range(n)])
    rs += dir_([(1, 0x80000000 | (o_nama + uk_dir(1) * n))])
    rs += b"".join(dir_([(0x409, o_de + 16 * i)]) for i in range(n + 1))
    rs += b"".join(struct.pack("<IIII", rva_d[i], len(daun[i]), 0, 0) for i in range(n + 1))
    rs += data
    raw = len(rs) + (-len(rs)) % 0x200
    dos = bytearray(0x80)
    dos[:2] = b"MZ"
    struct.pack_into("<I", dos, 0x3C, 0x80)
    coff = struct.pack("<HHIIIHH", 0x14C, 1, 0, 0, 0, 0xE0, 0x0102)
    opt = bytearray(struct.pack("<HBBIIIIIIIIIHHHHHHIIIIHHIIIIII", 0x10B, 8, 0, 0, raw, 0, 0, 0, 0,
                                0x400000, 0x1000, 0x200, 4, 0, 0, 0, 4, 0, 0, 0x1000 + raw + 0x1000, 0x200, 0, 2,
                                0x8540, 0x100000, 0x1000, 0x100000, 0x1000, 0, 16))
    dd = bytearray(16 * 8)
    struct.pack_into("<II", dd, 2 * 8, va, len(rs))
    opt += dd
    sek = b".rsrc\0\0\0" + struct.pack("<IIIIIIHHI", len(rs), va, raw, 0x200, 0, 0, 0, 0, 0x40000040)
    head = bytes(dos) + b"PE\0\0" + coff + bytes(opt) + sek
    head += b"\0" * (0x200 - len(head))
    return head + rs + b"\0" * (raw - len(rs))


def buat_serialized_objek(target, objek, unity="2021.3.17f1"):
    """SerializedFile format 22 tanpa typetree dengan objek [(class_id, data)] (path_id 1, 2, ...)."""
    tipe = []
    for cid, _d in objek:
        if cid not in tipe:
            tipe.append(cid)
    meta = unity.encode() + b"\0" + struct.pack("<i", target) + b"\0" + struct.pack("<i", len(tipe))
    for cid in tipe:
        meta += struct.pack("<iBh", cid, 0, -1) + (b"\0" * 16 if cid == 114 else b"") + b"\0" * 16
    meta += struct.pack("<i", len(objek))
    isi, posisi = bytearray(), []
    for cid, d in objek:
        isi += b"\0" * ((-len(isi)) % 8)
        posisi.append(len(isi))
        isi += d
    for k, (cid, d) in enumerate(objek):
        while (48 + len(meta)) % 4:
            meta += b"\0"
        meta += struct.pack("<qqIi", k + 1, posisi[k], len(d), tipe.index(cid))
    meta += struct.pack("<iii", 0, 0, 0) + b"\0"
    doff = 48 + len(meta)
    doff += (-doff) % 16
    total = doff + len(isi)
    kepala = struct.pack(">IIII", 0, 0, 22, 0) + b"\0\0\0\0" + struct.pack(">IQQQ", len(meta), total, doff, 0)
    return kepala + meta + b"\0" * (doff - 48 - len(meta)) + bytes(isi)


def buat_ufs(nodes, lz4=None):
    """Bundle UnityFS (format 6) dengan node [(nama, data, flags)]. Aliran data dipotong per 64 KB; lz4 = fungsi
    kompresi blok (None = tanpa kompresi). Info blok tanpa kompresi, tepat setelah kepala."""
    aliran, node_info, off = bytearray(), [], 0
    for nama, d, fl in nodes:
        node_info.append((off, len(d), fl, nama))
        aliran += d
        off += len(d)
    blok, data = [], bytearray()
    for k in range(0, len(aliran), 0x10000):
        potong = bytes(aliran[k:k + 0x10000])
        if lz4:
            c = lz4(potong)
            blok.append((len(potong), len(c), 2))
            data += c
        else:
            blok.append((len(potong), len(potong), 0))
            data += potong
    info = b"\0" * 16 + struct.pack(">i", len(blok)) + b"".join(struct.pack(">IIH", *x) for x in blok)
    info += struct.pack(">i", len(node_info)) + b"".join(struct.pack(">qqI", o, z, f) + n.encode() + b"\0"
                                                         for o, z, f, n in node_info)
    kepala = b"UnityFS\0" + struct.pack(">I", 6) + b"5.x.x\0" + b"2021.3.17f1\0"
    total = len(kepala) + 20 + len(info) + len(data)
    return kepala + struct.pack(">qIII", total, len(info), len(info), 0x40) + info + bytes(data)
