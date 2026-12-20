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


def buat_dll_steam():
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
    rows = {0: 1, 1: 2, 2: 3, 6: 3, 0x0A: 2}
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
