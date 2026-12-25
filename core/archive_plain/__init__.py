"""Arsip polos (tanpa enkripsi): Ren'Py .rpa, KiriKiri .xp3, Godot .pck, .asar, ZIP/APK.

    from core import archive_plain
    ad = archive_plain.get_adapter(path)          # None bila tidak ada yang sanggup
    listing = ad.list_entries(path)               # .status OK / ENCRYPTED_UNSUPPORTED / CORRUPT
    res = ad.extract(path, out_dir)               # .files = entri yang ditulis
"""
from __future__ import annotations

from ..models import Status
from .asar import AsarAdapter
from .base import ArchiveEntry, ArchiveListing, ExtractResult, PlainArchiveAdapter, safe_join
from .pck import PckAdapter
from .rpa import RpaAdapter
from .xp3 import Xp3Adapter
from .zip_plain import ZipAdapter

ArchiveAdapter = PlainArchiveAdapter          # nama lama di spesifikasi
ADAPTERS: tuple[PlainArchiveAdapter, ...] = (RpaAdapter(), Xp3Adapter(), AsarAdapter(), PckAdapter(), ZipAdapter())


def get_adapter(path: str) -> PlainArchiveAdapter | None:
    for ad in ADAPTERS:
        try:
            if ad.can_handle(path):
                return ad
        except OSError:
            continue
    return None


def list_entries(path: str) -> ArchiveListing:
    ad = get_adapter(path)
    if ad is None:
        return ArchiveListing(Status.UNSUPPORTED_FORMAT, "", message="format arsip tidak dikenal")
    return ad.list_entries(path)


def extract(path: str, out_dir: str, only: list[str] | None = None) -> ExtractResult:
    ad = get_adapter(path)
    if ad is None:
        return ExtractResult(Status.UNSUPPORTED_FORMAT, "", message="format arsip tidak dikenal")
    return ad.extract(path, out_dir, only)


__all__ = ["ADAPTERS", "ArchiveAdapter", "ArchiveEntry", "ArchiveListing", "AsarAdapter", "ExtractResult",
           "PckAdapter", "PlainArchiveAdapter", "RpaAdapter", "Xp3Adapter", "ZipAdapter", "extract", "get_adapter",
           "list_entries", "safe_join"]
