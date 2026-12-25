"""Penulis keluaran: zip atau folder, ditulis aman (file sementara lalu diganti)."""
from __future__ import annotations

import os
import shutil
import tempfile
import time
import zipfile


class OutputWriter:
    """Kumpulkan file ke zip atau folder. Hasil baru muncul di out_path setelah close() berhasil."""

    def __init__(self, out_path: str, fmt: str = "zip", root_folder: str | None = None, compression_level: int = 6):
        if fmt not in ("zip", "folder"):
            raise ValueError("output_format harus 'zip' atau 'folder'")
        self.out_path = os.path.abspath(out_path)
        self.fmt = fmt
        self.root = (root_folder.strip("/") + "/") if root_folder else ""
        self.names = set()
        induk = os.path.dirname(self.out_path) or "."
        os.makedirs(induk, exist_ok=True)
        if fmt == "zip":
            fd, self.tmp = tempfile.mkstemp(prefix=".pack_", suffix=".zip.tmp", dir=induk)
            os.close(fd)
            self.zf = zipfile.ZipFile(self.tmp, "w", zipfile.ZIP_DEFLATED, compresslevel=compression_level)
        else:
            self.tmp = tempfile.mkdtemp(prefix=".pack_", dir=induk)
            self.zf = None

    def _nama(self, rel: str) -> str:
        rel = rel.replace("\\", "/").lstrip("/")
        if not rel or any(b in ("", ".", "..") for b in rel.split("/")):
            raise ValueError("Nama file tidak sah di arsip: %r" % rel)
        nama = self.root + rel
        if nama.lower() in self.names:
            raise FileExistsError("Dua file akan ditulis dengan nama sama di arsip: %s" % nama)
        self.names.add(nama.lower())
        return nama

    def add_bytes(self, rel: str, data: bytes, mtime: float | None = None):
        nama = self._nama(rel)
        if self.zf:
            info = zipfile.ZipInfo(nama, time.localtime(mtime or time.time())[:6])
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            self.zf.writestr(info, data)
        else:
            p = os.path.join(self.tmp, *nama.split("/"))
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "wb") as f:
                f.write(data)

    def add_file(self, rel: str, src: str):
        nama = self._nama(rel)
        if self.zf:
            self.zf.write(src, nama)
        else:
            p = os.path.join(self.tmp, *nama.split("/"))
            os.makedirs(os.path.dirname(p), exist_ok=True)
            shutil.copy2(src, p)

    def close(self):
        if self.zf:
            self.zf.close()
            os.replace(self.tmp, self.out_path)
        else:
            if os.path.exists(self.out_path):
                if not os.path.isdir(self.out_path) or os.listdir(self.out_path):
                    self.abort()
                    raise FileExistsError("Folder keluaran sudah ada dan tidak kosong: %s" % self.out_path)
                os.rmdir(self.out_path)
            os.replace(self.tmp, self.out_path)

    def abort(self):
        if self.zf:
            try:
                self.zf.close()
            finally:
                if os.path.exists(self.tmp):
                    os.remove(self.tmp)
        elif os.path.isdir(self.tmp):
            shutil.rmtree(self.tmp, ignore_errors=True)
