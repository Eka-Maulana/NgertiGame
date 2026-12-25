"""GameMaker strings.txt (ekspor string, satu string per baris) — difilter ketat oleh aturan 'gamemaker'."""
from __future__ import annotations

import os

from ..models import TextSource
from .base import Span, SpanExtractor, rel_path, walk_files


class GmStringsExtractor(SpanExtractor):
    format_id = "gm_strings"
    engine = "gamemaker"

    def detect(self, game_dir, claimed):
        out = []
        for p in walk_files(game_dir, max_depth=6):
            ap = os.path.abspath(p)
            name = os.path.basename(p).lower()
            if ap in claimed or not (name == "strings.txt" or name.endswith(".strings.txt")):
                continue
            claimed.add(ap)
            out.append(TextSource(game_dir, rel_path(game_dir, p), self.format_id, self.engine))
        return out

    def spans(self, source, text):
        out, pos = [], 0
        for no, line in enumerate(text.splitlines(keepends=True), 1):
            start = pos
            pos += len(line)
            body = line.rstrip("\r\n")
            if body.strip():
                out.append(Span(f"L{no}", body, start, start + len(body), lambda t: t.replace("\n", "\\n"),
                                "text", context=f"baris {no}", field="string"))
        return out
