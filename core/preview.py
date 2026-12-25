"""Pratinjau untuk UI (WebView aplikasi): engine, sumber teks, jumlah segmen, string yang dilewati beserta alasannya.

Dipanggil aplikasi lewat app_api.core_pratinjau. Tidak menulis apa pun ke folder game.
"""
from __future__ import annotations

from .detectors import detect_project
from .encoding import preview as encoding_preview
from .extractors import extract_source_detailed


def preview_project(game_dir: str, include_candidates: bool = False, limit: int = 300,
                    options: dict | None = None) -> dict:
    """-> dict siap-JSON.

    include_candidates=True ("Tampilkan kandidat teknis"): daftar `skipped` berisi string yang ditolak filter
    (path, GUID, identifier, kode, field di luar whitelist) beserta skipped_reason dan confidence.
    """
    proj = detect_project(game_dir, options)
    sources, skipped_rows = [], []
    for s in proj.sources:
        try:
            kept, skipped = extract_source_detailed(s)
        except (ValueError, UnicodeError, OSError) as e:
            sources.append({"rel": s.rel, "format": s.format, "engine": s.engine, "error": str(e)})
            continue
        row = {"rel": s.rel, "format": s.format, "engine": s.engine, "encoding": s.encoding,
               "segments": len(kept), "skipped": len(skipped),
               "sample": [{"id": k.id, "text": k.display or k.text, "confidence": k.confidence} for k in kept[:3]]}
        if s.meta.get("encoding_uncertain"):
            row["encoding_preview"] = encoding_preview(s.path)
        sources.append(row)
        if include_candidates:
            for k in skipped:
                if len(skipped_rows) >= limit:
                    break
                skipped_rows.append({"id": k.id, "text": k.text[:200], "field": k.field,
                                     "reason": k.skipped_reason, "confidence": k.confidence})
    return {"root": proj.root, "id": proj.id, "engine": proj.engine, "notes": proj.notes, "sources": sources,
            "archives": [{"rel": a.rel, "adapter": a.adapter} for a in proj.archives],
            "skipped": skipped_rows, "total_segments": sum(r.get("segments", 0) for r in sources),
            "total_skipped": sum(r.get("skipped", 0) for r in sources)}
