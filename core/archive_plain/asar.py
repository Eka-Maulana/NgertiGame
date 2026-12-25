"""Electron/NW.js .asar (dipakai TyranoScript versi PC). Arsip ini tidak punya enkripsi standar;
header yang bukan JSON sah dianggap dimodifikasi/terenkripsi -> ENCRYPTED_UNSUPPORTED.
File 'unpacked' diambil dari folder <nama>.asar.unpacked/ di sebelahnya.
"""
from __future__ import annotations

import json
import os
import struct

from .base import ArchiveEntry, EncryptedArchive, PlainArchiveAdapter, read_head


class AsarAdapter(PlainArchiveAdapter):
    name = "asar"
    extensions = (".asar",)

    def can_handle(self, path):
        h = read_head(path, 16)
        return path.lower().endswith(".asar") and len(h) == 16 and struct.unpack("<I", h[:4])[0] == 4

    def _index(self, path):
        with open(path, "rb") as f:
            head = f.read(16)
            if len(head) < 16:
                raise ValueError("asar terpotong")
            _four, hsize, _psize, jlen = struct.unpack("<4I", head)
            if jlen > 256 << 20 or jlen > os.path.getsize(path):
                raise ValueError("header asar tidak masuk akal")
            raw = f.read(jlen)
        try:
            header = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise EncryptedArchive("header asar bukan JSON (dimodifikasi/terenkripsi); tidak diproses") from None
        base = 8 + hsize
        out = []

        def walk(node, rel):
            for name, v in (node.get("files") or {}).items():
                p = f"{rel}/{name}" if rel else name
                if "files" in v:
                    walk(v, p)
                elif "link" in v:
                    continue
                else:
                    ent = ArchiveEntry(p, int(v.get("size", 0)), int(v.get("size", 0)),
                                       base + int(v.get("offset", 0) or 0))
                    ent.unpacked = bool(v.get("unpacked"))  # type: ignore[attr-defined]
                    out.append(ent)
        walk(header, "")
        return out

    def _read(self, path, entry, fh):
        if getattr(entry, "unpacked", False):
            side = os.path.join(path + ".unpacked", *entry.name.split("/"))
            if not os.path.exists(side):
                raise ValueError(f"{entry.name} ada di luar arsip (.asar.unpacked) tetapi tidak ditemukan")
            with open(side, "rb") as s:
                return s.read()
        fh.seek(entry.offset)
        data = fh.read(entry.size)
        if len(data) != entry.size:
            raise ValueError(f"{entry.name} terpotong")
        return data
