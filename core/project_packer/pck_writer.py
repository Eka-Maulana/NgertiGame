"""Penulis .pck Godot polos (tanpa enkripsi) dalam Python murni, dipakai bila godotpcktool tidak tersedia.

Format mengikuti PCKPacker milik Godot: versi format 1 untuk Godot 3.x, versi 2 untuk Godot 4.x.
Hanya MENULIS; modul ini tidak membaca .pck."""
from __future__ import annotations

import hashlib
import os
import shutil
import struct
import tempfile

MAGIC = 0x43504447  # "GDPC"
ALIGN = 32


def _pad(n: int, align: int = ALIGN) -> int:
    sisa = n % align
    return align - sisa if sisa else 0


def parse_version(v: str):
    bag = [int(x) for x in str(v).split(".") if x.strip().isdigit()]
    if not bag or bag[0] not in (3, 4):
        raise ValueError("versi Godot harus 3.x atau 4.x, mis. \"4.2.0\"")
    while len(bag) < 3:
        bag.append(0)
    return tuple(bag[:3])


def _md5(path: str) -> bytes:
    h = hashlib.md5()
    with open(path, "rb") as f:
        for blok in iter(lambda: f.read(1 << 20), b""):
            h.update(blok)
    return h.digest()


def write_pck(out_path: str, files, godot_version: str) -> int:
    """files: [(path_relatif_proyek, path_sumber)]. Menulis out_path (via file sementara). -> jumlah file."""
    major, minor, patch = parse_version(godot_version)
    versi_format = 1 if major == 3 else 2
    daftar = []
    for rel, src in files:
        daftar.append(("res://" + rel.replace("\\", "/").lstrip("/"), src, os.path.getsize(src), _md5(src)))
    induk = os.path.dirname(os.path.abspath(out_path)) or "."
    fd, tmp = tempfile.mkstemp(prefix=".pack_", suffix=".pck", dir=induk)
    try:
        with os.fdopen(fd, "wb") as o:
            o.write(struct.pack("<5I", MAGIC, versi_format, major, minor, patch))
            pos_base = None
            if versi_format == 2:
                o.write(struct.pack("<I", 0))          # pack_flags: tanpa enkripsi direktori
                pos_base = o.tell()
                o.write(struct.pack("<Q", 0))          # file_base, diisi setelah indeks
            o.write(b"\0" * 64)                        # 16 x uint32 cadangan
            o.write(struct.pack("<I", len(daftar)))
            # ukuran indeks diperlukan untuk offset absolut (format 1)
            uk_entri = []
            for nama, _, _, _ in daftar:
                nb = nama.encode("utf-8")
                uk_entri.append(4 + len(nb) + _pad(len(nb), 4) + 8 + 8 + 16 + (4 if versi_format == 2 else 0))
            akhir_indeks = o.tell() + sum(uk_entri)
            file_base = akhir_indeks + _pad(akhir_indeks)
            rel_ofs, ofs = [], 0
            for _, _, uk, _ in daftar:
                rel_ofs.append(ofs)
                ofs += uk + _pad(uk)
            for (nama, _, uk, md5), r in zip(daftar, rel_ofs):
                nb = nama.encode("utf-8")
                o.write(struct.pack("<I", len(nb) + _pad(len(nb), 4)) + nb + b"\0" * _pad(len(nb), 4))
                o.write(struct.pack("<QQ", r if versi_format == 2 else file_base + r, uk) + md5)
                if versi_format == 2:
                    o.write(struct.pack("<I", 0))      # flags file: tidak terenkripsi
            o.write(b"\0" * (file_base - o.tell()))
            if pos_base is not None:
                o.seek(pos_base)
                o.write(struct.pack("<Q", file_base))
                o.seek(file_base)
            for (_, src, uk, _) in daftar:
                with open(src, "rb") as f:
                    shutil.copyfileobj(f, o, 1 << 20)
                o.write(b"\0" * _pad(uk))
        os.replace(tmp, out_path)
    except BaseException:
        if os.path.exists(tmp):
            os.remove(tmp)
        raise
    return len(daftar)
