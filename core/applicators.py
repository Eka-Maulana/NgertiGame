"""Tulis balik terjemahan: dry-run diff, backup otomatis, tulis atomik, verifikasi.

Alur apply_translation():
1. ambil isi dasar: salinan ASLI dari .backup bila file pernah diterapkan, kalau tidak file sekarang; ekstrak segmennya
2. cocokkan dengan JSONL terjemahan; lewati yang teks aslinya sudah berubah, kosong, atau tokennya rusak
3. bangun isi baru + diff (unified diff dan daftar perubahan per segmen)
4. dry_run=True: berhenti di sini, tidak ada yang ditulis
5. salin file asli ke <akar game>/.backup/<timestamp>/<rel> (+ manifest.json), tulis file baru secara atomik
6. baca ulang & ekstrak ulang file baru; bila gagal, file asli dikembalikan dari backup
"""
from __future__ import annotations

import difflib
import os

from .backup import BackupSession, _atomic_copy, pristine_path, restore_backup  # noqa: F401 (diekspor ulang)
from .encoding import encode_text, read_text, unencodable_chars
from .extractors import extract_source, read_base, read_jsonl
from .formats import get_extractor
from .models import DiffReport, Project, SegmentChange, Status, TextSource
from .text_clean import clean_translation
from .token_guard import TokenError, restore

TL_FIELDS = ("translation", "tl", "text_tl", "target")
MAX_DIFF_LINES = 400


def load_translations(translated_jsonl: str) -> dict[str, dict]:
    """JSONL terjemahan -> {segment_id: baris}. Baris wajib punya 'id' dan salah satu: translation/tl/text_tl/target."""
    out = {}
    for row in read_jsonl(translated_jsonl):
        sid = row.get("id")
        if not sid:
            continue
        tl = next((row[k] for k in TL_FIELDS if isinstance(row.get(k), str)), None)
        if tl is None:
            continue
        out[sid] = dict(row, translation=tl)
    return out


def apply_translation(source: TextSource, translated_jsonl: str | dict, backup_dir: str | None = None,
                      dry_run: bool = False, options: dict | None = None,
                      session: BackupSession | None = None) -> DiffReport:
    """Pasang terjemahan ke satu file.

    translated_jsonl : path JSONL (atau dict hasil load_translations untuk banyak file sekaligus)
    backup_dir       : akar folder cadangan; bawaan <akar game>/.backup (sub-folder <timestamp> dibuat otomatis)
    dry_run          : True = hanya hasilkan diff, file tidak diubah
    options          : {"from_original": bool (bawaan True), "allow_utf8_fallback": bool, "max_diff_lines": int, "allow_candidates": bool,
                        "clean_ai_output": bool (bawaan True)}
    """
    opts = options or {}
    rep = DiffReport(source=source.rel, status=Status.OK, dry_run=dry_run)
    trs = translated_jsonl if isinstance(translated_jsonl, dict) else load_translations(translated_jsonl)
    mine = {sid: r for sid, r in trs.items() if r.get("source", sid.split("#", 1)[0]) == source.rel}
    if not mine:
        rep.status, rep.message = Status.NO_CHANGES, "tidak ada terjemahan untuk file ini"
        return rep
    from_original = opts.get("from_original", True)
    try:
        cur = read_text(source.path, source.encoding or None)
        base, base_path = read_base(source, from_original)
        current = {s.id: s for s in extract_source(source, include_candidates=bool(opts.get("allow_candidates")),
                                                   from_original=from_original)}
    except (ValueError, UnicodeError, OSError) as e:
        rep.status, rep.message = Status.ERROR, f"file tidak bisa dibaca: {e}"
        return rep

    mapping: dict[str, str] = {}
    for sid, row in mine.items():
        seg = current.get(sid)
        if seg is None:
            rep.skipped.append((sid, "segmen tidak ditemukan atau bukan teks pemain (lolos whitelist/filter)"))
            continue
        if ("hash" in row and row["hash"] != seg.hash) or ("text" in row and row["text"] != seg.text):
            rep.skipped.append((sid, "teks asli sudah berubah sejak diekstrak"))
            continue
        tl = row["translation"]
        if not tl.strip():
            rep.skipped.append((sid, "terjemahan kosong"))
            continue
        if opts.get("clean_ai_output", True):
            tl = clean_translation(seg.masked, tl, seg.speaker)
        try:
            final = restore(tl, seg.tokens)
        except TokenError as e:
            rep.skipped.append((sid, str(e)))
            continue
        if final != seg.text:
            mapping[seg.key] = final

    ex = get_extractor(source.format)
    try:
        outcome = ex.apply(source, base.text, mapping)
    except (ValueError, KeyError, IndexError) as e:
        rep.status, rep.message = Status.ERROR, f"gagal menyusun file baru: {e}"
        return rep
    prefix = source.rel + "#"
    rep.skipped += [(prefix + k, why) for k, why in outcome.skipped]
    rep.changes = [SegmentChange(k, a, b) for k, a, b in outcome.applied]
    rep.applied = len(outcome.applied)
    new_text = outcome.text
    if new_text == cur.text:
        rep.status = Status.NO_CHANGES if not rep.skipped else Status.PARTIAL
        rep.message = rep.message or "tidak ada perubahan"
        return rep

    encoding = base.encoding
    try:
        data = encode_text(new_text, encoding)
    except UnicodeEncodeError:
        bad = unencodable_chars(new_text, encoding)
        if not opts.get("allow_utf8_fallback"):
            rep.status = Status.ENCODING_ERROR
            rep.message = (f"huruf {''.join(bad[:10])!r} tidak bisa ditulis dalam {encoding}; ganti hurufnya atau "
                           f"izinkan simpan sebagai UTF-8 (allow_utf8_fallback)")
            return rep
        encoding = "utf-8"
        data = new_text.encode("utf-8")
        rep.message = f"disimpan sebagai UTF-8 (huruf {''.join(bad[:10])!r} tidak ada di {base.encoding})"

    rep.unified_diff = _diff(cur.text, new_text, source.rel, opts.get("max_diff_lines", MAX_DIFF_LINES))
    if dry_run:
        rep.status = Status.DRY_RUN
        return rep

    sess = session or BackupSession(source.root, backup_dir)
    rep.backup_path = sess.save(source)
    tmp = source.path + ".ngerti-tmp"
    with open(tmp, "wb") as f:
        f.write(data)
    os.replace(tmp, source.path)
    # verifikasi: file baru harus bisa dibaca dan diekstrak lagi
    try:
        check = TextSource(source.root, source.rel, source.format, source.engine, encoding, source.newline,
                           dict(source.meta))
        extract_source(check, include_candidates=True, from_original=False)
        source.encoding = encoding
    except Exception as e:  # noqa: BLE001 - apa pun yang gagal, file asli dikembalikan
        _atomic_copy(rep.backup_path, source.path)
        rep.status, rep.message = Status.ERROR, f"hasil tidak lolos verifikasi, file asli dikembalikan: {e}"
        return rep
    rep.status = Status.PARTIAL if rep.skipped else Status.OK
    return rep


def apply_project(project: Project, translated_jsonl: str, backup_dir: str | None = None, dry_run: bool = False,
                  options: dict | None = None) -> list[DiffReport]:
    """Pasang terjemahan ke semua sumber proyek; semua cadangan masuk satu folder .backup/<timestamp>/."""
    trs = load_translations(translated_jsonl)
    sess = BackupSession(project.root, backup_dir)
    return [apply_translation(s, trs, dry_run=dry_run, options=options, session=sess) for s in project.sources]


def _diff(a: str, b: str, rel: str, limit: int) -> str:
    lines = list(difflib.unified_diff(a.splitlines(), b.splitlines(), f"a/{rel}", f"b/{rel}", lineterm="", n=1))
    if len(lines) > limit:
        lines = lines[:limit] + [f"... ({len(lines) - limit} baris diff lagi)"]
    return "\n".join(lines)
