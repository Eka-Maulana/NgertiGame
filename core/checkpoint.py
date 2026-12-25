"""Checkpoint SQLite untuk 'Lanjutkan dari posisi terakhir'.

Tabel: projects, files, segments, translations, checkpoints.
checkpoints menyimpan last_file, last_offset dan segment_hash dari segmen terakhir yang selesai,
plus alasan berhenti (kuota habis, dibatalkan pengguna, galat).

Penerjemahnya netral: run_translation() menerima callable translate_batch(list[Segment]) -> list[str]
(terjemahan teks `masked`, placeholder ⟦n⟧ dibiarkan). Bila callable melempar QuotaExhausted,
posisi disimpan dan fungsi kembali dengan status PAUSED_QUOTA; panggil lagi nanti untuk melanjutkan.
"""
from __future__ import annotations

import json
import os
import sqlite3
import time
from typing import Callable, Iterable

from .models import CheckpointState, Project, QuotaExhausted, Result, Segment, Status

SCHEMA = """
CREATE TABLE IF NOT EXISTS projects (
    id TEXT PRIMARY KEY, root TEXT NOT NULL, engine TEXT, created REAL);
CREATE TABLE IF NOT EXISTS files (
    project_id TEXT NOT NULL, rel TEXT NOT NULL, format TEXT, encoding TEXT, ord INTEGER,
    PRIMARY KEY (project_id, rel));
CREATE TABLE IF NOT EXISTS segments (
    project_id TEXT NOT NULL, id TEXT NOT NULL, file_rel TEXT NOT NULL, offset INTEGER NOT NULL,
    key TEXT, text TEXT, masked TEXT, tokens TEXT, kind TEXT, speaker TEXT, context TEXT, hash TEXT,
    PRIMARY KEY (project_id, id));
CREATE INDEX IF NOT EXISTS segments_urut ON segments (project_id, file_rel, offset);
CREATE TABLE IF NOT EXISTS translations (
    project_id TEXT NOT NULL, segment_id TEXT NOT NULL, hash TEXT, translation TEXT, status TEXT,
    error TEXT, attempts INTEGER DEFAULT 0, updated REAL, PRIMARY KEY (project_id, segment_id));
CREATE TABLE IF NOT EXISTS checkpoints (
    project_id TEXT PRIMARY KEY, last_file TEXT, last_offset INTEGER, segment_hash TEXT,
    stopped_reason TEXT, updated REAL);
"""


class CheckpointStore:
    def __init__(self, db_path: str):
        os.makedirs(os.path.dirname(os.path.abspath(db_path)), exist_ok=True)
        self.db = sqlite3.connect(db_path, timeout=30)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.executescript(SCHEMA)
        self.db.commit()

    def close(self) -> None:
        self.db.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    # ---------- isi ----------
    def register_project(self, project: Project) -> str:
        pid = project.id
        with self.db:
            self.db.execute("INSERT OR IGNORE INTO projects VALUES (?,?,?,?)",
                            (pid, project.root, project.engine, time.time()))
            for i, s in enumerate(project.sources):
                self.db.execute("INSERT INTO files VALUES (?,?,?,?,?) ON CONFLICT(project_id, rel) DO UPDATE SET "
                                "format=excluded.format, encoding=excluded.encoding, ord=excluded.ord",
                                (pid, s.rel, s.format, s.encoding, i))
        return pid

    def load_segments(self, project_id: str, segments: Iterable[Segment | dict]) -> int:
        """Masukkan/segarkan segmen. Segmen yang teks aslinya berubah kehilangan terjemahan lamanya."""
        n = 0
        with self.db:
            cur = self.db.execute("SELECT COALESCE(MAX(ord), -1) FROM files WHERE project_id=?", (project_id,))
            next_ord = cur.fetchone()[0] + 1
            for s in segments:
                if isinstance(s, dict):
                    s = Segment.from_dict(s)
                if not self.db.execute("SELECT 1 FROM files WHERE project_id=? AND rel=?",
                                       (project_id, s.source)).fetchone():
                    self.db.execute("INSERT INTO files VALUES (?,?,?,?,?)", (project_id, s.source, s.format, None,
                                                                             next_ord))
                    next_ord += 1
                old = self.db.execute("SELECT hash FROM segments WHERE project_id=? AND id=?",
                                      (project_id, s.id)).fetchone()
                if old and old[0] != s.hash:
                    self.db.execute("DELETE FROM translations WHERE project_id=? AND segment_id=?", (project_id, s.id))
                self.db.execute(
                    "INSERT INTO segments VALUES (?,?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(project_id, id) DO UPDATE SET "
                    "file_rel=excluded.file_rel, offset=excluded.offset, key=excluded.key, text=excluded.text, "
                    "masked=excluded.masked, tokens=excluded.tokens, kind=excluded.kind, speaker=excluded.speaker, "
                    "context=excluded.context, hash=excluded.hash",
                    (project_id, s.id, s.source, s.offset, s.key, s.text, s.masked, json.dumps(s.tokens,
                     ensure_ascii=False), s.kind, s.speaker, s.context, s.hash))
                n += 1
        return n

    # ---------- baca ----------
    def pending(self, project_id: str, limit: int | None = None) -> list[Segment]:
        """Segmen yang belum selesai, urut file lalu offset (mulai dari posisi terakhir)."""
        q = ("SELECT s.id, s.file_rel, f.format, s.key, s.text, s.masked, s.tokens, s.kind, s.speaker, s.context, "
             "s.offset FROM segments s JOIN files f ON f.project_id=s.project_id AND f.rel=s.file_rel "
             "LEFT JOIN translations t ON t.project_id=s.project_id AND t.segment_id=s.id AND t.hash=s.hash "
             "AND t.status='done' WHERE s.project_id=? AND t.segment_id IS NULL ORDER BY f.ord, s.offset")
        if limit:
            q += f" LIMIT {int(limit)}"
        return [Segment(id=r[0], source=r[1], format=r[2] or "", key=r[3], text=r[4], masked=r[5],
                        tokens=json.loads(r[6] or "[]"), kind=r[7], speaker=r[8], context=r[9], offset=r[10])
                for r in self.db.execute(q, (project_id,))]

    def state(self, project_id: str) -> CheckpointState:
        total = self.db.execute("SELECT COUNT(*) FROM segments WHERE project_id=?", (project_id,)).fetchone()[0]
        done = self.db.execute(
            "SELECT COUNT(*) FROM translations t JOIN segments s ON s.project_id=t.project_id AND s.id=t.segment_id "
            "AND s.hash=t.hash WHERE t.project_id=? AND t.status='done'", (project_id,)).fetchone()[0]
        row = self.db.execute("SELECT last_file, last_offset, segment_hash, stopped_reason FROM checkpoints "
                              "WHERE project_id=?", (project_id,)).fetchone()
        st = CheckpointState(done=done, total=total)
        if row:
            st.last_file, st.last_offset, st.segment_hash, st.stopped_reason = row[0] or "", row[1], row[2] or "", \
                row[3] or ""
        return st

    # ---------- tulis ----------
    def save_translations(self, project_id: str, pairs: list[tuple[Segment, str]]) -> None:
        if not pairs:
            return
        now = time.time()
        with self.db:
            for seg, tl in pairs:
                self.db.execute(
                    "INSERT INTO translations VALUES (?,?,?,?,'done',NULL,1,?) ON CONFLICT(project_id, segment_id) "
                    "DO UPDATE SET hash=excluded.hash, translation=excluded.translation, status='done', error=NULL, "
                    "attempts=translations.attempts+1, updated=excluded.updated",
                    (project_id, seg.id, seg.hash, tl, now))
            last = pairs[-1][0]
            self._mark(project_id, last.source, last.offset, last.hash, "")

    def mark_failed(self, project_id: str, seg: Segment, error: str) -> None:
        with self.db:
            self.db.execute(
                "INSERT INTO translations VALUES (?,?,?,NULL,'failed',?,1,?) ON CONFLICT(project_id, segment_id) "
                "DO UPDATE SET status='failed', error=excluded.error, attempts=translations.attempts+1, "
                "updated=excluded.updated", (project_id, seg.id, seg.hash, error, time.time()))

    def set_stopped(self, project_id: str, reason: str) -> None:
        with self.db:
            row = self.db.execute("SELECT 1 FROM checkpoints WHERE project_id=?", (project_id,)).fetchone()
            if row:
                self.db.execute("UPDATE checkpoints SET stopped_reason=?, updated=? WHERE project_id=?",
                                (reason, time.time(), project_id))
            else:
                self._mark(project_id, "", -1, "", reason)

    def _mark(self, pid, last_file, last_offset, seg_hash, reason) -> None:
        self.db.execute("INSERT INTO checkpoints VALUES (?,?,?,?,?,?) ON CONFLICT(project_id) DO UPDATE SET "
                        "last_file=excluded.last_file, last_offset=excluded.last_offset, "
                        "segment_hash=excluded.segment_hash, stopped_reason=excluded.stopped_reason, "
                        "updated=excluded.updated", (pid, last_file, last_offset, seg_hash, reason, time.time()))

    def export_jsonl(self, project_id: str, path: str) -> int:
        """Terjemahan selesai -> JSONL untuk applicators.apply_translation."""
        rows = self.db.execute(
            "SELECT s.id, s.file_rel, s.text, s.hash, t.translation FROM translations t JOIN segments s ON "
            "s.project_id=t.project_id AND s.id=t.segment_id AND s.hash=t.hash JOIN files f ON "
            "f.project_id=s.project_id AND f.rel=s.file_rel WHERE t.project_id=? AND t.status='done' "
            "ORDER BY f.ord, s.offset", (project_id,)).fetchall()
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            for sid, rel, text, h, tl in rows:
                f.write(json.dumps({"id": sid, "source": rel, "text": text, "hash": h, "translation": tl},
                                   ensure_ascii=False) + "\n")
        return len(rows)


TranslateBatch = Callable[[list[Segment]], list[str]]


def run_translation(store: CheckpointStore, project_id: str, translate_batch: TranslateBatch, batch_size: int = 20,
                    should_stop: Callable[[], bool] | None = None,
                    on_progress: Callable[[CheckpointState], None] | None = None,
                    out_jsonl: str | None = None) -> Result:
    """Terjemahkan semua segmen yang belum selesai, batch demi batch, dengan checkpoint setelah tiap batch.

    -> Result(status OK | PAUSED_QUOTA | PARTIAL (dibatalkan) | ERROR, data={"state": CheckpointState})
    """
    status, message = Status.OK, ""
    while True:
        if should_stop and should_stop():
            store.set_stopped(project_id, "dibatalkan")
            status, message = Status.PARTIAL, "dihentikan pengguna"
            break
        batch = store.pending(project_id, batch_size)
        if not batch:
            store.set_stopped(project_id, "")
            break
        try:
            res = translate_batch(batch)
        except QuotaExhausted as e:
            store.set_stopped(project_id, "kuota")
            status, message = Status.PAUSED_QUOTA, str(e) or "kuota API habis"
            break
        except Exception as e:  # noqa: BLE001 - galat penerjemah tidak boleh menghapus kemajuan
            store.set_stopped(project_id, f"galat: {e}")
            status, message = Status.ERROR, f"penerjemah gagal: {e}"
            break
        if not isinstance(res, list) or len(res) != len(batch):
            store.set_stopped(project_id, "galat: jumlah hasil tidak sama")
            status, message = Status.ERROR, f"translate_batch mengembalikan {len(res) if isinstance(res, list) else '?'}" \
                                            f" hasil untuk {len(batch)} segmen"
            break
        ok = [(s, t) for s, t in zip(batch, res) if isinstance(t, str) and t.strip()]
        for s, t in zip(batch, res):
            if not (isinstance(t, str) and t.strip()):
                store.mark_failed(project_id, s, "hasil kosong")
        store.save_translations(project_id, ok)
        if on_progress:
            on_progress(store.state(project_id))
        if not ok:
            store.set_stopped(project_id, "galat: semua hasil batch kosong")
            status, message = Status.ERROR, "semua hasil batch kosong"
            break
    st = store.state(project_id)
    if out_jsonl:
        store.export_jsonl(project_id, out_jsonl)
    return Result(status, message, {"state": st})
