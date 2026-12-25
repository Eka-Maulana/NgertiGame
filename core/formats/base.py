"""Interface netral TextExtractor: detect() -> extract() -> apply().

Setiap format cukup mengisi tiga langkah itu. Pembacaan file, encoding, token guard,
backup dan diff diurus oleh core.extractors / core.applicators, jadi handler hanya bekerja
dengan teks (str) yang sudah di-decode.
"""
from __future__ import annotations

import os
import re
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Callable, Iterable

from ..models import TextSource

# Folder yang tidak pernah berisi teks game yang perlu diterjemahkan (atau milik NgertiGame sendiri).
SKIP_DIRS = {".git", ".svn", "node_modules", "__pycache__", ".backup", "_game", "_kerja", "_asli", ".godot",
             ".import", ".idea", ".vscode", "cache", "saves", "save", "lib", "libs", "jre", "renpy", "python-packages",
             "swiftshader", "locales"}
MAX_FILE_BYTES = 32 * 1024 * 1024

_HURUF = re.compile(r"[^\W\d_]", re.UNICODE)


def has_letters(s: str) -> bool:
    return bool(_HURUF.search(s or ""))


def rel_path(root: str, path: str) -> str:
    return os.path.relpath(path, root).replace(os.sep, "/")


def walk_files(root: str, max_depth: int = 8, skip_dirs: Iterable[str] = SKIP_DIRS) -> Iterable[str]:
    """Semua file di bawah root (path lengkap), melewati folder SKIP_DIRS dan folder tersembunyi."""
    skip = {d.lower() for d in skip_dirs}
    root = os.path.abspath(root)
    base_depth = root.rstrip(os.sep).count(os.sep)
    for d, dirs, files in os.walk(root):
        depth = d.rstrip(os.sep).count(os.sep) - base_depth
        dirs[:] = sorted(x for x in dirs if x.lower() not in skip and not x.startswith(".") and depth < max_depth)
        for f in sorted(files):
            p = os.path.join(d, f)
            try:
                if os.path.getsize(p) <= MAX_FILE_BYTES:
                    yield p
            except OSError:
                continue


@dataclass
class RawSegment:
    key: str
    text: str
    kind: str = "text"
    speaker: str = ""
    context: str = ""
    field: str = ""


@dataclass
class ApplyOutcome:
    text: str
    applied: list[tuple[str, str, str]] = field(default_factory=list)   # (key, sebelum, sesudah)
    skipped: list[tuple[str, str]] = field(default_factory=list)        # (key, alasan)


class TextExtractor(ABC):
    format_id: str = ""
    engine: str = "generic"
    token_patterns: tuple[str, ...] = ()

    @abstractmethod
    def detect(self, game_dir: str, claimed: set[str]) -> list[TextSource]:
        """File format ini di game_dir. `claimed` = path lengkap yang sudah diambil handler lain."""

    @abstractmethod
    def extract(self, source: TextSource, text: str) -> list[RawSegment]:
        """Segmen dari isi file (teks sudah di-decode)."""

    @abstractmethod
    def apply(self, source: TextSource, text: str, translations: dict[str, str]) -> ApplyOutcome:
        """Isi file baru setelah terjemahan {key: teks} dipasang. Kunci yang tidak ada dilewati dengan alasan."""


@dataclass
class Span:
    key: str
    text: str                       # nilai yang sudah dibuka (unescape)
    start: int                      # posisi isi literal di teks file (tanpa kutip)
    end: int
    encode: Callable[[str], str]    # str terjemahan -> literal yang ditulis di posisi itu
    kind: str = "text"
    speaker: str = ""
    context: str = ""
    field: str = ""


class SpanExtractor(TextExtractor):
    """Format yang teksnya bisa diganti di tempat: hanya potongan literal yang berubah, sisanya utuh byte-per-byte."""

    @abstractmethod
    def spans(self, source: TextSource, text: str) -> list[Span]:
        ...

    def extract(self, source: TextSource, text: str) -> list[RawSegment]:
        return [RawSegment(s.key, s.text, s.kind, s.speaker, s.context, s.field) for s in self.spans(source, text)]

    def apply(self, source: TextSource, text: str, translations: dict[str, str]) -> ApplyOutcome:
        out = ApplyOutcome(text)
        by_key = {s.key: s for s in self.spans(source, text)}
        edits = []
        for key, tl in translations.items():
            s = by_key.get(key)
            if s is None:
                out.skipped.append((key, "lokasi tidak ditemukan di file (file berubah?)"))
                continue
            try:
                lit = s.encode(tl)
            except ValueError as e:
                out.skipped.append((key, str(e)))
                continue
            edits.append((s.start, s.end, lit))
            out.applied.append((key, s.text, tl))
        edits.sort(key=lambda e: e[0], reverse=True)
        res = text
        for a, z, lit in edits:
            res = res[:a] + lit + res[z:]
        out.text = res
        return out
