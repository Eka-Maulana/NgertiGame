"""Ren'Py .rpa (RPA-2.0, RPA-3.0, RPA-3.2) standar.

RPA-3.x menyamarkan offset indeks dengan angka XOR yang tertulis terang di header (bagian dari
format standar, bukan enkripsi). Header lain (mis. turunan modifikasi pembuat game) atau indeks
yang tidak bisa dibuka dianggap terenkripsi: ENCRYPTED_UNSUPPORTED.
Indeks dibaca dengan unpickler terbatas (hanya dict/list/tuple/str/bytes/int), tidak ada kode yang dijalankan.
"""
from __future__ import annotations

import io
import pickle
import zlib

from .base import ArchiveEntry, EncryptedArchive, PlainArchiveAdapter, read_head

STANDARD = ("RPA-2.0", "RPA-3.0", "RPA-3.2")


def _codecs_encode(s, enc="utf-8"):
    return s.encode(enc) if isinstance(s, str) else bytes(s)


class _SafeUnpickler(pickle.Unpickler):
    ALLOWED = {"bytes": bytes, "str": str, "int": int, "tuple": tuple, "list": list, "dict": dict}

    def find_class(self, module, name):
        if (module, name) == ("_codecs", "encode"):
            return _codecs_encode
        if module in ("builtins", "__builtin__") and name in self.ALLOWED:
            return self.ALLOWED[name]
        raise pickle.UnpicklingError(f"objek tidak diizinkan di indeks RPA: {module}.{name}")


class RpaAdapter(PlainArchiveAdapter):
    name = "rpa"
    extensions = (".rpa",)

    def can_handle(self, path):
        return path.lower().endswith(self.extensions) and read_head(path, 4) == b"RPA-"

    def _index(self, path):
        with open(path, "rb") as f:
            head = f.readline(512).decode("latin-1").split()
            if not head or head[0] not in STANDARD:
                raise EncryptedArchive(f"header RPA tidak standar ({head[0] if head else '?'}): kemungkinan "
                                       "dimodifikasi/terenkripsi, tidak diproses")
            try:
                off = int(head[1], 16)
                key = 0
                if head[0] == "RPA-3.2":
                    for k in head[3:]:
                        key ^= int(k, 16)
                elif head[0] == "RPA-3.0":
                    key = int(head[2], 16)
            except (IndexError, ValueError):
                raise ValueError("header RPA rusak") from None
            f.seek(off)
            raw = f.read()
        try:
            idx = _SafeUnpickler(io.BytesIO(zlib.decompress(raw)), encoding="bytes").load()
        except (zlib.error, pickle.UnpicklingError, EOFError, ValueError) as e:
            raise EncryptedArchive(f"indeks RPA tidak bisa dibuka secara standar ({e}); tidak diproses") from None
        if not isinstance(idx, dict):
            raise EncryptedArchive("indeks RPA bukan format standar; tidak diproses")
        out = []
        for name, parts in idx.items():
            if isinstance(name, bytes):
                name = name.decode("utf-8", "replace")
            if not parts:
                continue
            p = parts[0]
            o, n = p[0] ^ key, p[1] ^ key
            prefix = p[2] if len(p) > 2 else b""
            if isinstance(prefix, str):
                prefix = prefix.encode("latin-1")
            ent = ArchiveEntry(name.replace("\\", "/"), n + len(prefix), n, o)
            ent.prefix = prefix  # type: ignore[attr-defined]
            ent.parts = [(q[0] ^ key, q[1] ^ key) for q in parts[1:]]  # type: ignore[attr-defined]
            out.append(ent)
        return out

    def _read(self, path, entry, fh):
        fh.seek(entry.offset)
        data = getattr(entry, "prefix", b"") + fh.read(entry.packed_size)
        for o, n in getattr(entry, "parts", []):
            fh.seek(o)
            data += fh.read(n)
        return data
