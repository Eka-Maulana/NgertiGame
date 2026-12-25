"""ZIP standar: .zip, .apk, .xapk, .apks, .obb, package.nw, game TyranoScript/NW.js yang zip-nya menempel di .exe.

Entri ZIP berflag enkripsi (bit 0) -> seluruh arsip ENCRYPTED_UNSUPPORTED.
"""
from __future__ import annotations

import zipfile

from .base import ArchiveEntry, EncryptedArchive, PlainArchiveAdapter

ZIP_EXT = (".zip", ".apk", ".xapk", ".apks", ".obb", ".nw", ".tpk", ".exe", ".pk3")


class ZipAdapter(PlainArchiveAdapter):
    name = "zip"
    extensions = ZIP_EXT

    def can_handle(self, path):
        if not path.lower().endswith(ZIP_EXT) and not path.lower().endswith("package.nw"):
            return False
        try:
            return zipfile.is_zipfile(path)
        except OSError:
            return False

    def _open(self, path):
        return zipfile.ZipFile(path)

    def _index(self, path):
        try:
            with zipfile.ZipFile(path) as z:
                out = []
                for i in z.infolist():
                    if i.is_dir():
                        continue
                    name = i.filename
                    if i.flag_bits & 0x800 == 0:
                        # nama non-UTF-8 dari pembuat ZIP Jepang: coba CP932 (tanpa ini nama jadi acak)
                        try:
                            name = name.encode("cp437").decode("cp932")
                        except (UnicodeEncodeError, UnicodeDecodeError):
                            pass
                    ent = ArchiveEntry(name, i.file_size, i.compress_size, i.header_offset,
                                       i.compress_type != zipfile.ZIP_STORED, bool(i.flag_bits & 0x1))
                    ent.zipname = i.filename  # type: ignore[attr-defined]
                    out.append(ent)
                return out
        except zipfile.BadZipFile as e:
            raise ValueError(f"ZIP rusak: {e}") from None

    def _read(self, path, entry, fh):
        if entry.encrypted:
            raise EncryptedArchive(f"{entry.name} terenkripsi")
        try:
            return fh.read(entry.zipname)  # type: ignore[attr-defined]
        except (zipfile.BadZipFile, NotImplementedError, RuntimeError) as e:
            raise ValueError(f"{entry.name}: {e}") from None
