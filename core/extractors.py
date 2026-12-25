"""Ekstraksi segmen dari sumber teks polos ke JSONL.

Satu baris JSONL = satu Segment (lihat models.Segment.to_dict). Contoh:
{"id": "data/Map001.json#events/1/pages/0/list/0/dialogue", "source": "data/Map001.json", "format": "rpgmv",
 "key": "events/1/pages/0/list/0/dialogue", "text": "\\C[2]Halo\\C[0]", "masked": "⟦0⟧Halo⟦1⟧",
 "tokens": ["\\C[2]", "\\C[0]"], "kind": "dialog", "speaker": "", "context": "...", "offset": 0, "hash": "..."}
"""
from __future__ import annotations

import json
import os
from typing import Iterable, Iterator

from .backup import pristine_path
from .encoding import read_text
from .formats import get_extractor
from .models import Project, Segment, TextSource
from .text_clean import evaluate, load_rules


def read_base(source: TextSource, from_original: bool = True):
    """Isi dasar file: salinan asli dari .backup bila ada (file sudah pernah diterjemahkan), kalau tidak file sekarang."""
    orig = pristine_path(source) if from_original else None
    if orig:
        return read_text(orig, source.meta.get("encoding")), orig
    dec = read_text(source.path, source.encoding or source.meta.get("encoding") or None)
    source.encoding, source.newline = dec.encoding, dec.newline
    return dec, source.path


def extract_source_detailed(source: TextSource, from_original: bool = True) -> tuple[list[Segment], list[Segment]]:
    """-> (segmen teks pemain, kandidat yang ditolak filter beserta skipped_reason & confidence).

    from_original=True: bila file sudah pernah diterapkan terjemahannya, segmen diambil dari salinan asli di .backup.
    """
    ex = get_extractor(source.format)
    rules = load_rules(source.engine)
    dec, _ = read_base(source, from_original)
    kept: list[Segment] = []
    skipped: list[Segment] = []
    for raw in ex.extract(source, dec.text):
        ev = evaluate(raw.text, raw.field, rules, ex.token_patterns)
        seg = Segment(id=f"{source.rel}#{raw.key}", source=source.rel, format=source.format, key=raw.key,
                      text=raw.text, masked=ev.masked, tokens=ev.tokens, kind=raw.kind, speaker=raw.speaker,
                      context=raw.context, field=raw.field, display=ev.display, confidence=ev.confidence,
                      skipped_reason=ev.reason)
        if ev.keep:
            seg.offset = len(kept)
            kept.append(seg)
        else:
            seg.offset = len(skipped)
            skipped.append(seg)
    return kept, skipped


def extract_source(source: TextSource, include_candidates: bool = False, from_original: bool = True) -> list[Segment]:
    """Segmen satu file (encoding dinormalisasi, token kode dilindungi, non-teks dibuang).

    include_candidates=True: kandidat yang ditolak filter ikut (opsi "Tampilkan kandidat teknis").
    """
    kept, skipped = extract_source_detailed(source, from_original)
    if not include_candidates:
        return kept
    out = kept + skipped
    for i, s in enumerate(out):
        s.offset = i
    return out


def extract_segments(source: TextSource, out_jsonl: str, append: bool = False,
                     skipped_jsonl: str | None = None, include_candidates: bool = False) -> int:
    """Tulis segmen `source` ke `out_jsonl`; kandidat yang ditolak (dengan skipped_reason) ke `skipped_jsonl`.

    -> jumlah segmen yang ditulis ke out_jsonl.
    """
    kept, skipped = extract_source_detailed(source)
    rows = kept + skipped if include_candidates else kept
    write_jsonl(out_jsonl, (s.to_dict() for s in rows), append=append)
    if skipped_jsonl:
        write_jsonl(skipped_jsonl, (s.to_dict() for s in skipped), append=True)
    return len(rows)


def extract_project(project: Project, out_jsonl: str, skipped_jsonl: str | None = None,
                    include_candidates: bool = False) -> dict[str, int]:
    """Semua sumber proyek ke satu JSONL. -> {rel: jumlah segmen}; file yang gagal dicatat di project.notes."""
    counts: dict[str, int] = {}
    write_jsonl(out_jsonl, [])
    if skipped_jsonl:
        write_jsonl(skipped_jsonl, [])
    for src in project.sources:
        try:
            counts[src.rel] = extract_segments(src, out_jsonl, append=True, skipped_jsonl=skipped_jsonl,
                                               include_candidates=include_candidates)
        except (ValueError, UnicodeError, OSError) as e:
            project.notes.append(f"Gagal mengekstrak {src.rel}: {e}")
            counts[src.rel] = 0
    return counts


def write_jsonl(path: str, rows: Iterable[dict], append: bool = False) -> None:
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "a" if append else "w", encoding="utf-8", newline="\n") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def read_jsonl(path: str) -> Iterator[dict]:
    with open(path, encoding="utf-8-sig") as f:
        for no, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            try:
                yield json.loads(line)
            except json.JSONDecodeError as e:
                raise ValueError(f"{path} baris {no}: JSON tidak sah ({e.msg})") from None
