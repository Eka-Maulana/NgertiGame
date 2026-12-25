"""Interface netral PlainArchiveAdapter: can_handle(), list_entries(), extract().

Hanya arsip tanpa enkripsi. Bila header/flag menunjukkan enkripsi (atau isi tidak bisa dibaca
dengan format standar), adapter mengembalikan Status.ENCRYPTED_UNSUPPORTED dan tidak menulis apa pun.
Tidak ada kunci, tidak ada pencarian kunci.
"""
from __future__ import annotations

import os
import shutil
from abc import ABC, abstractmethod
from dataclasses import dataclass, field

from ..models import Status


@dataclass
class ArchiveEntry:
    name: str                      # path di dalam arsip, pakai '/'
    size: int                      # ukuran asli
    packed_size: int = 0
    offset: int = 0
    compressed: bool = False
    encrypted: bool = False


@dataclass
class ArchiveListing:
    status: Status
    format: str
    entries: list[ArchiveEntry] = field(default_factory=list)
    message: str = ""

    @property
    def ok(self) -> bool:
        return self.status == Status.OK


@dataclass
class ExtractResult:
    status: Status
    format: str
    out_dir: str = ""
    files: list[str] = field(default_factory=list)
    message: str = ""

    @property
    def ok(self) -> bool:
        return self.status == Status.OK


class EncryptedArchive(Exception):
    """Dilempar di dalam adapter saat tanda enkripsi ditemukan."""


class PlainArchiveAdapter(ABC):
    name: str = ""
    extensions: tuple[str, ...] = ()

    @abstractmethod
    def can_handle(self, path: str) -> bool:
        """Cek cepat dari ekstensi + header (tidak membaca seluruh file)."""

    @abstractmethod
    def _index(self, path: str) -> list[ArchiveEntry]:
        """Daftar entri. Lempar EncryptedArchive bila terenkripsi, ValueError bila rusak/tidak dikenal."""

    @abstractmethod
    def _read(self, path: str, entry: ArchiveEntry, fh) -> bytes:
        """Isi satu entri. Lempar EncryptedArchive bila isinya ternyata terenkripsi."""

    def _open(self, path: str):
        return open(path, "rb")

    def list_entries(self, path: str) -> ArchiveListing:
        try:
            entries = self._index(path)
        except EncryptedArchive as e:
            return ArchiveListing(Status.ENCRYPTED_UNSUPPORTED, self.name, message=str(e) or "arsip terenkripsi")
        except (ValueError, OSError, EOFError, IndexError) as e:
            return ArchiveListing(Status.CORRUPT, self.name, message=str(e))
        if any(e.encrypted for e in entries):
            return ArchiveListing(Status.ENCRYPTED_UNSUPPORTED, self.name,
                                  message="sebagian isi arsip ditandai terenkripsi; arsip tidak diproses")
        return ArchiveListing(Status.OK, self.name, entries)

    def extract(self, path: str, out_dir: str, only: list[str] | None = None) -> ExtractResult:
        """Ekstrak semua entri (atau hanya `only`) ke out_dir. Gagal di tengah = file yang sudah ditulis dihapus."""
        listing = self.list_entries(path)
        if not listing.ok:
            return ExtractResult(listing.status, self.name, message=listing.message)
        want = set(only) if only else None
        written: list[str] = []
        created = not os.path.exists(out_dir)
        try:
            with self._open(path) as fh:
                for ent in listing.entries:
                    if want is not None and ent.name not in want:
                        continue
                    dst = safe_join(out_dir, ent.name)
                    data = self._read(path, ent, fh)
                    os.makedirs(os.path.dirname(dst), exist_ok=True)
                    with open(dst, "wb") as o:
                        o.write(data)
                    written.append(ent.name)
        except EncryptedArchive as e:
            _cleanup(out_dir, written, created)
            return ExtractResult(Status.ENCRYPTED_UNSUPPORTED, self.name, message=str(e) or "isi terenkripsi")
        except (ValueError, OSError, EOFError) as e:
            _cleanup(out_dir, written, created)
            return ExtractResult(Status.CORRUPT, self.name, message=str(e))
        return ExtractResult(Status.OK, self.name, out_dir, written)


def safe_join(root: str, name: str) -> str:
    """Gabung path dengan aman: tolak '..', path absolut, dan huruf drive (zip-slip)."""
    name = name.replace("\\", "/").lstrip("/")
    parts = [p for p in name.split("/") if p not in ("", ".")]
    if not parts or any(p == ".." for p in parts) or ":" in parts[0]:
        raise ValueError(f"nama entri tidak aman: {name!r}")
    dst = os.path.abspath(os.path.join(root, *parts))
    if not dst.startswith(os.path.abspath(root) + os.sep):
        raise ValueError(f"nama entri tidak aman: {name!r}")
    return dst


def _cleanup(out_dir: str, written: list[str], created: bool) -> None:
    if created:
        shutil.rmtree(out_dir, ignore_errors=True)
        return
    for n in written:
        try:
            os.remove(safe_join(out_dir, n))
        except OSError:
            pass


def read_head(path: str, n: int = 64) -> bytes:
    try:
        with open(path, "rb") as f:
            return f.read(n)
    except OSError:
        return b""
