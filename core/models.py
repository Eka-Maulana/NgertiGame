"""Tipe data bersama modul inti NgertiGame.

Semua modul di core/ memakai tipe di sini, jadi aplikasi (Android/Termux/PC) cukup
mengenal satu set nama: Status, Project, TextSource, ArchiveSource, Segment,
CheckpointState, Result, DiffReport.
"""
from __future__ import annotations

import enum
import hashlib
import os
from dataclasses import asdict, dataclass, field
from typing import Any


class Status(str, enum.Enum):
    """Status hasil operasi. Nilainya string agar mudah ditulis ke JSON/log."""

    OK = "OK"
    PARTIAL = "PARTIAL"                          # sebagian berhasil, sisanya ada di laporan
    DRY_RUN = "DRY_RUN"                          # hanya pratinjau, tidak ada yang ditulis
    NO_CHANGES = "NO_CHANGES"
    PAUSED_QUOTA = "PAUSED_QUOTA"                # penerjemahan berhenti karena kuota API habis
    ENCRYPTED_UNSUPPORTED = "ENCRYPTED_UNSUPPORTED"
    DEPENDENCY_MISSING = "DEPENDENCY_MISSING"
    UNSUPPORTED_FORMAT = "UNSUPPORTED_FORMAT"
    CORRUPT = "CORRUPT"
    ENCODING_ERROR = "ENCODING_ERROR"
    ERROR = "ERROR"

    def __str__(self) -> str:  # pragma: no cover - kenyamanan
        return self.value


class QuotaExhausted(Exception):
    """Dilempar oleh translate_batch bila kuota API habis. Pipeline menyimpan posisi lalu berhenti."""


@dataclass
class Result:
    """Hasil umum: status + pesan yang bisa dibaca pengguna + data tambahan."""

    status: Status
    message: str = ""
    data: dict[str, Any] = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return self.status in (Status.OK, Status.DRY_RUN, Status.NO_CHANGES)

    def to_dict(self) -> dict[str, Any]:
        return {"status": self.status.value, "message": self.message, "data": self.data}


@dataclass
class TextSource:
    """Satu file teks polos yang bisa diekstrak.

    rel      : path relatif dari akar game, selalu pakai '/'
    format   : id format handler (rpgmv, renpy, twine_html, twee, po, csv, json, ini)
    engine   : nama engine yang terdeteksi (atau 'generic')
    encoding : encoding hasil deteksi (utf-8, utf-8-sig, utf-16-le, shift_jis, cp932, euc_jp)
    """

    root: str
    rel: str
    format: str
    engine: str = "generic"
    encoding: str | None = None
    newline: str = "\n"
    meta: dict[str, Any] = field(default_factory=dict)

    @property
    def path(self) -> str:
        return os.path.join(self.root, *self.rel.split("/"))

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ArchiveSource:
    """Arsip yang ditemukan di folder game, dengan nama adapter yang sanggup membukanya."""

    root: str
    rel: str
    adapter: str

    @property
    def path(self) -> str:
        return os.path.join(self.root, *self.rel.split("/"))


@dataclass
class Project:
    """Hasil deteksi satu folder game."""

    root: str
    engine: str
    sources: list[TextSource] = field(default_factory=list)
    archives: list[ArchiveSource] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    @property
    def id(self) -> str:
        base = os.path.basename(os.path.normpath(self.root)) or "game"
        return f"{base}-{hashlib.sha1(os.path.abspath(self.root).encode('utf-8')).hexdigest()[:8]}"


def segment_hash(text: str) -> str:
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:16]


@dataclass
class Segment:
    """Satu potong teks yang perlu diterjemahkan.

    id      : '<rel>#<key>', unik di satu game dan stabil antar-ekstraksi
    key     : lokasi di dalam file (format bergantung handler)
    text    : teks asli (sudah di-decode, escape dibuka)
    masked  : teks dengan token kode diganti placeholder ⟦n⟧ (yang dikirim ke penerjemah)
    tokens  : isi asli tiap placeholder, urut sesuai n
    offset  : urutan segmen di dalam file (0, 1, 2, ...) - dipakai checkpoint
    """

    id: str
    source: str
    format: str
    key: str
    text: str
    masked: str = ""
    tokens: list[str] = field(default_factory=list)
    kind: str = "text"
    speaker: str = ""
    context: str = ""
    offset: int = 0
    field: str = ""                 # nama field/kolom/perintah asal (untuk whitelist)
    display: str = ""               # teks tanpa markup engine, untuk pratinjau
    confidence: float = 1.0         # 0..1: seberapa yakin ini teks untuk pemain
    skipped_reason: str = ""        # terisi bila segmen ditolak filter (kandidat non-teks)

    @property
    def hash(self) -> str:
        return segment_hash(self.text)

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["hash"] = self.hash
        return d

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "Segment":
        names = {f for f in cls.__dataclass_fields__}
        return cls(**{k: v for k, v in d.items() if k in names})


@dataclass
class CheckpointState:
    """Posisi terakhir penerjemahan (untuk 'Lanjutkan dari posisi terakhir')."""

    last_file: str = ""
    last_offset: int = -1
    segment_hash: str = ""
    done: int = 0
    total: int = 0
    stopped_reason: str = ""

    @property
    def finished(self) -> bool:
        return self.total > 0 and self.done >= self.total


@dataclass
class SegmentChange:
    key: str
    before: str
    after: str


@dataclass
class DiffReport:
    """Hasil apply_translation: apa yang (akan) berubah, apa yang dilewati dan kenapa."""

    source: str
    status: Status
    dry_run: bool
    applied: int = 0
    skipped: list[tuple[str, str]] = field(default_factory=list)   # (key/id, alasan)
    changes: list[SegmentChange] = field(default_factory=list)
    unified_diff: str = ""
    backup_path: str = ""
    message: str = ""

    def summary(self) -> str:
        mode = "pratinjau (dry-run)" if self.dry_run else "ditulis"
        s = f"{self.source}: {self.applied} segmen {mode}, {len(self.skipped)} dilewati"
        if self.backup_path:
            s += f", cadangan di {self.backup_path}"
        if self.message:
            s += f" ({self.message})"
        return s
