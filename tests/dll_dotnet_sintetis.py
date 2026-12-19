"""Pembuat assembly .NET sintetis kecil (PE32, metadata ECMA-335) untuk uji teks di kode Unity Mono.
buat_dll({"M0": ["Start Game", "OK"], "M1": [...]}) -> bytes. Setiap method: ldstr <s>; pop ... ret, dengan
beberapa instruksi lain (ldc.i4.s, br.s, switch, call) supaya pembaca IL ikut teruji. Method yang kodenya panjang
memakai header fat."""
import struct


def _us(t):
    b = t.encode("utf-16-le")
    term = 1 if any(ord(c) > 0xFF or 0x01 <= ord(c) <= 0x08 or 0x0E <= ord(c) <= 0x1F or ord(c) in (0x27, 0x2D, 0x7F)
                    for c in t) else 0
    n = len(b) + 1
    pre = bytes([n]) if n < 0x80 else bytes([0x80 | n >> 8, n & 0xFF])
    return pre + b + bytes([term])


def buat_dll(methods, isi_reloc=True):
    names = list(methods)
    # heaps
    strings = bytearray(b"\0")
    def s_idx(t):
        i = len(strings)
        strings.extend(t.encode() + b"\0")
        return i
    n_mod, n_dll, n_cls, n_ns = s_idx("<Module>"), s_idx("test.dll"), s_idx("Teks"), s_idx("Game")
    n_m = [s_idx(n) for n in names]
    us = bytearray(b"\0")
    us_off = {}
    for n in names:
        for t in methods[n]:
            if t not in us_off:
                us_off[t] = len(us)
                us += _us(t)
    while len(us) % 4:
        us += b"\0"
    while len(strings) % 4:
        strings += b"\0"
    guid = bytes(range(16))
    blob = b"\0\x03\x00\x00\x01\0\0\0"                            # sig method: default, 0 param, void
    # badan method
    bodies, rva_body = bytearray(), []
    teks_base = 0x2000 + 72
    for k, n in enumerate(names):
        il = bytearray()
        for i, t in enumerate(methods[n]):
            il += b"\x72" + struct.pack("<I", 0x70000000 | us_off[t]) + b"\x26"     # ldstr ; pop
            if i % 2 == 0:
                il += b"\x1f\x05\x26"                              # ldc.i4.s 5 ; pop
                il += b"\x2b\x00"                                  # br.s +0
            else:
                il += b"\x16\x45" + struct.pack("<I", 1) + struct.pack("<i", 0)   # ldc.i4.0 ; switch(1) +0
                il += b"\xfe\x01\x26" if False else b""
        il += b"\x2a"                                              # ret
        while (teks_base + len(bodies)) % 4:
            bodies += b"\0"
        rva_body.append(teks_base + len(bodies))
        if len(il) < 64 and k % 2 == 0:
            bodies += bytes([len(il) << 2 | 2]) + il
        else:
            bodies += struct.pack("<HHII", 0x3003, 8, len(il), 0) + il
    while (teks_base + len(bodies)) % 4:
        bodies += b"\0"
    # tabel #~
    rows = {0: 1, 2: 2, 6: len(names)}
    valid = sum(1 << t for t in rows)
    tbl = struct.pack("<IBBBBQQ", 0, 2, 0, 0, 1, valid, 0) + b"".join(struct.pack("<I", rows[t]) for t in sorted(rows))
    tbl += struct.pack("<HHHHH", 0, n_dll, 1, 0, 0)                                   # Module
    tbl += struct.pack("<IHHHHH", 0, n_mod, 0, 0, 1, 1)                                # TypeDef <Module>
    tbl += struct.pack("<IHHHHH", 0x100001, n_cls, n_ns, 0, 1, 1)                      # TypeDef Game.Teks
    for k in range(len(names)):
        tbl += struct.pack("<IHHHHH", rva_body[k], 0, 0x96, n_m[k], 1, 1)              # MethodDef
    while len(tbl) % 4:
        tbl += b"\0"
    streams = [("#~", tbl), ("#Strings", bytes(strings)), ("#US", bytes(us)), ("#GUID", guid), ("#Blob", blob)]
    ver = b"v4.0.30319\0\0"
    hdr_len = 16 + len(ver) + 4 + sum(8 + ((len(n) + 4) & ~3) for n, _ in streams)
    root = bytearray(b"BSJB" + struct.pack("<HHII", 1, 1, 0, len(ver)) + ver + struct.pack("<HH", 0, len(streams)))
    off = hdr_len
    isi = bytearray()
    for n, d in streams:
        root += struct.pack("<II", off, len(d)) + n.encode() + b"\0" * (4 - len(n) % 4)
        off += len(d)
        isi += d
    md = bytes(root) + bytes(isi)
    md_rva = teks_base + len(bodies)
    cli = struct.pack("<IHHIII", 72, 2, 5, md_rva, len(md), 1) + b"\0" * 52
    teks = cli + bodies + md
    raw_teks = len(teks) + (-len(teks)) % 0x200
    reloc = (struct.pack("<IIHH", 0x2000, 12, 0x3000, 0) if isi_reloc else b"")
    raw_reloc = 0x200
    rva_reloc = 0x2000 + ((len(teks) + 0x1FFF) & ~0x1FFF)
    # header PE
    dos = bytearray(0x80)
    dos[:2] = b"MZ"
    struct.pack_into("<I", dos, 0x3C, 0x80)
    coff = struct.pack("<HHIIIHH", 0x14C, 2, 0, 0, 0, 0xE0, 0x2102)
    size_img = rva_reloc + 0x2000
    opt = bytearray(struct.pack("<HBBIIIIIIIIIHHHHHHIIIIHHIIIIII", 0x10B, 8, 0, raw_teks, raw_reloc, 0, 0, 0x2000,
                                rva_reloc, 0x10000000, 0x2000, 0x200, 4, 0, 0, 0, 4, 0, 0, size_img, 0x200, 0, 3,
                                0x8540, 0x100000, 0x1000, 0x100000, 0x1000, 0, 16))
    dd = bytearray(16 * 8)
    struct.pack_into("<II", dd, 14 * 8, 0x2000, 72)
    struct.pack_into("<II", dd, 5 * 8, rva_reloc, 12)
    opt += dd
    sek = (b".text\0\0\0" + struct.pack("<IIIIIIHHI", len(teks), 0x2000, raw_teks, 0x200, 0, 0, 0, 0, 0x60000020) +
           b".reloc\0\0" + struct.pack("<IIIIIIHHI", 12, rva_reloc, raw_reloc, 0x200 + raw_teks, 0, 0, 0, 0, 0x42000040))
    head = bytes(dos) + b"PE\0\0" + coff + bytes(opt) + sek
    head += b"\0" * (0x200 - len(head))
    return head + teks + b"\0" * (raw_teks - len(teks)) + reloc + b"\0" * (raw_reloc - len(reloc))


def _ci(n):
    return bytes([n]) if n < 0x80 else bytes([0x80 | n >> 8, n & 0xFF])


def buat_dll_kelas(kelas, typeref):
    """Assembly .NET dengan kelas & field saja (tanpa method), untuk uji tata letak MonoBehaviour tanpa typetree.
    typeref: [(namespace, nama)] -> TypeRef ke-1.. ; kelas: [(namespace, nama, flags, extends, [field])], extends
    ('r', i) TypeRef / ('d', i) TypeDef (i mulai 1, TypeDef 1 = <Module>) / None; field: (nama, flags, sig_bytes,
    serialize_field_bool). Atribut [SerializeField] memakai TypeRef bernama SerializeField."""
    strings = bytearray(b"\0")
    cache = {}
    def s_idx(t):
        if t not in cache:
            cache[t] = len(strings)
            strings.extend(t.encode() + b"\0")
        return cache[t]
    blob = bytearray(b"\0")
    def b_idx(b):
        i = len(blob)
        blob.extend(_ci(len(b)) + b)
        return i
    tbl_tr = b"".join(struct.pack("<HHH", 0, s_idx(n), s_idx(ns)) for ns, n in typeref)
    sf = next(i for i, (ns, n) in enumerate(typeref, 1) if n == "SerializeField")
    td, fl, ca = [struct.pack("<IHHHHH", 0, s_idx("<Module>"), 0, 0, 1, 1)], [], []
    fi = 1
    for ns, nm, flags, ext, fields in kelas:
        e = 0 if not ext else (ext[1] << 2 | (1 if ext[0] == "r" else 0))
        td.append(struct.pack("<IHHHHH", flags, s_idx(nm), s_idx(ns), e, fi, 1))
        for fn, ff, sig, attr in fields:
            fl.append(struct.pack("<HHH", ff, s_idx(fn), b_idx(b"\x06" + sig)))
            if attr:
                ca.append(struct.pack("<HHH", fi << 5 | 1, 1 << 3 | 3, b_idx(b"\x01\x00\x00\x00")))
            fi += 1
    mr = struct.pack("<HHH", sf << 3 | 1, s_idx(".ctor"), b_idx(b"\x20\x00\x01"))
    rows = {0: 1, 1: len(typeref), 2: len(td), 4: len(fl), 0x0A: 1, 0x0C: len(ca)}
    rows = {k: v for k, v in rows.items() if v}
    valid = sum(1 << t for t in rows)
    tbl = struct.pack("<IBBBBQQ", 0, 2, 0, 0, 1, valid, 0) + b"".join(struct.pack("<I", rows[t]) for t in sorted(rows))
    tbl += struct.pack("<HHHHH", 0, s_idx("Assembly-CSharp.dll"), 1, 0, 0) + tbl_tr + b"".join(td) + b"".join(fl)
    tbl += mr + b"".join(ca)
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
    md = bytes(root) + bytes(isi)
    teks = struct.pack("<IHHIII", 72, 2, 5, 0x2000 + 72, len(md), 1) + b"\0" * 52 + md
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
