"""Bahan uji data Unity: kepala SerializedFile dan SerializedFile kecil berisi objek (untuk pelindung nama scene)."""
import struct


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


