"""Godot .pck (format 1, 2, 3) tanpa enkripsi, berdiri sendiri atau menempel di ujung .exe.

Flag direktori terenkripsi (pack_flags bit 0) atau flag file terenkripsi (bit 0 per file) ->
ENCRYPTED_UNSUPPORTED. Tidak ada jalur kunci.
"""
from __future__ import annotations

import os
import struct

from .base import ArchiveEntry, EncryptedArchive, PlainArchiveAdapter, read_head

MAGIC = b"GDPC"


def pck_start(path: str) -> int | None:
    """Offset awal PCK di file, atau None bila bukan PCK."""
    try:
        with open(path, "rb") as f:
            if f.read(4) == MAGIC:
                return 0
            f.seek(0, 2)
            n = f.tell()
            if n < 16:
                return None
            f.seek(n - 4)
            if f.read(4) != MAGIC:
                return None
            f.seek(n - 12)
            size = struct.unpack("<Q", f.read(8))[0]
            start = n - 12 - size
            if start < 0:
                return None
            f.seek(start)
            return start if f.read(4) == MAGIC else None
    except OSError:
        return None


class PckAdapter(PlainArchiveAdapter):
    name = "pck"
    extensions = (".pck", ".exe", ".x86_64", ".x86_32", ".arm64")

    def can_handle(self, path):
        low = path.lower()
        if read_head(path, 4) == MAGIC:
            return True
        return low.endswith(self.extensions) and pck_start(path) is not None

    def _index(self, path):
        start = pck_start(path)
        if start is None:
            raise ValueError("bukan PCK Godot")
        with open(path, "rb") as f:
            f.seek(start + 4)
            ver, _mj, _mn, _pt = struct.unpack("<4I", f.read(16))
            if ver not in (1, 2, 3):
                raise ValueError(f"format PCK versi {ver} belum dikenal")
            flags = base = dir_ofs = 0
            if ver >= 2:
                flags, base = struct.unpack("<IQ", f.read(12))
            if ver == 3:
                dir_ofs = struct.unpack("<Q", f.read(8))[0]
            if flags & 1:
                raise EncryptedArchive("direktori PCK terenkripsi; tidak diproses")
            if ver == 3:
                f.seek(start + dir_ofs)
            else:
                f.read(64)                       # 16 x u32 cadangan
            if ver >= 3 or (ver == 2 and flags & 2):
                data_base = start + base
            elif ver == 2:
                data_base = base if base >= start else start + base
            else:
                data_base = start
            count = struct.unpack("<I", f.read(4))[0]
            if count > 2_000_000:
                raise ValueError("jumlah file PCK tidak masuk akal")
            size_total = os.path.getsize(path)
            out = []
            for _ in range(count):
                sl = struct.unpack("<I", f.read(4))[0]
                if sl > 4096:
                    raise ValueError("nama file PCK terlalu panjang (rusak)")
                name = f.read(sl).rstrip(b"\0").decode("utf-8", "replace")
                ofs, size = struct.unpack("<QQ", f.read(16))
                f.read(16)                            # md5
                fl = struct.unpack("<I", f.read(4))[0] if ver >= 2 else 0
                if fl & 2:                            # file dihapus (patch)
                    continue
                o = data_base + ofs if ver >= 2 else ofs + (start if start and ofs < start else 0)
                if o + size > size_total:
                    raise ValueError(f"entri PCK di luar file: {name}")
                rel = name[6:] if name.startswith("res://") else name
                out.append(ArchiveEntry(rel, size, size, o, False, bool(fl & 1)))
            return out

    def _read(self, path, entry, fh):
        if entry.encrypted:
            raise EncryptedArchive(f"{entry.name} terenkripsi")
        fh.seek(entry.offset)
        return fh.read(entry.size)
