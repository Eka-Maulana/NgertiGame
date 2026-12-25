"""Twine: cerita HTML hasil publish Twine 2 (tw-passagedata) dan sumber .twee/.tw.

Satu segmen = satu baris berisi teks di dalam passage. Baris yang hanya berisi makro, variabel
atau tag dilewati. Tujuan tautan ([[Label->Tujuan]]) dilindungi, label tetap diterjemahkan.
"""
from __future__ import annotations

import html
import os
import re

from ..models import TextSource
from ..token_guard import TWINE_PATTERNS, has_translatable_text, protect
from .base import Span, SpanExtractor, rel_path, walk_files

PASSAGE_RE = re.compile(r"<tw-passagedata\b([^>]*)>(.*?)</tw-passagedata>", re.S | re.I)
ATTR_RE = re.compile(r'([\w-]+)\s*=\s*"([^"]*)"')
SKIP_TAGS = {"script", "stylesheet", "widget", "twine.private", "init"}
SKIP_PASSAGES = {"storydata", "storyinit", "storysettings", "storytitle_none"}


def _escape_html(t: str) -> str:
    t = t.replace("\n", " ")
    return (t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            .replace('"', "&quot;").replace("'", "&#39;"))


def _line_spans(body: str, base: int, unesc, enc, prefix: str, ctx: str) -> list[Span]:
    out = []
    pos = 0
    in_block = False
    for k, line in enumerate(body.split("\n")):
        start = base + pos
        pos += len(line) + 1
        val = unesc(line)
        low = val.strip().lower()
        # blok kode panjang di dalam passage
        if re.match(r"^(<<script>>|<script\b|<style\b|<<widget\b)", low):
            in_block = not re.search(r"(<</script>>|</script>|</style>|<</widget>>)\s*$", low)
            continue
        if in_block:
            if re.search(r"(<</script>>|</script>|</style>|<</widget>>)\s*$", low):
                in_block = False
            continue
        stripped = val.strip()
        if not stripped or not has_translatable_text(protect(stripped, TWINE_PATTERNS).masked):
            continue
        lead = len(line) - len(line.lstrip())
        trail = len(line.rstrip())
        out.append(Span(f"{prefix}#L{k + 1}", unesc(line[lead:trail]), start + lead, start + trail, enc,
                        "dialog", context=ctx))
    return out


class TwineHtmlExtractor(SpanExtractor):
    format_id = "twine_html"
    engine = "twine"
    token_patterns = TWINE_PATTERNS

    def detect(self, game_dir, claimed):
        out = []
        for p in walk_files(game_dir, max_depth=4):
            ap = os.path.abspath(p)
            if ap in claimed or not p.lower().endswith((".html", ".htm")):
                continue
            try:
                with open(p, "rb") as f:
                    head = f.read(4 << 20)
            except OSError:
                continue
            if b"<tw-storydata" in head.lower():
                claimed.add(ap)
                out.append(TextSource(game_dir, rel_path(game_dir, p), self.format_id, self.engine))
        return out

    def spans(self, source, text):
        out: list[Span] = []
        for m in PASSAGE_RE.finditer(text):
            attrs = dict(ATTR_RE.findall(m.group(1)))
            name = html.unescape(attrs.get("name", ""))
            tags = set(html.unescape(attrs.get("tags", "")).lower().split())
            if tags & SKIP_TAGS or name.lower() in SKIP_PASSAGES:
                continue
            out += _line_spans(m.group(2), m.start(2), html.unescape, _escape_html, f"P:{name}", f"passage '{name}'")
        return out


class TweeExtractor(SpanExtractor):
    format_id = "twee"
    engine = "twine"
    token_patterns = TWINE_PATTERNS

    def detect(self, game_dir, claimed):
        out = []
        for p in walk_files(game_dir, max_depth=6):
            ap = os.path.abspath(p)
            if ap in claimed or not p.lower().endswith((".twee", ".tw", ".tw2")):
                continue
            claimed.add(ap)
            out.append(TextSource(game_dir, rel_path(game_dir, p), self.format_id, self.engine))
        return out

    def spans(self, source, text):
        out: list[Span] = []
        heads = [m for m in re.finditer(r"^::[ \t]*(.*?)[ \t]*$", text, re.M)]
        for i, h in enumerate(heads):
            header = h.group(1)
            hm = re.match(r"((?:\\.|[^\[{\\])*)\s*(?:\[([^\]]*)\])?\s*(?:\{.*\})?\s*$", header)
            name = (hm.group(1) if hm else header).strip().replace("\\", "")
            tags = set((hm.group(2) or "").lower().split()) if hm else set()
            if tags & SKIP_TAGS or name.lower() in SKIP_PASSAGES:
                continue
            body_start = h.end() + 1 if h.end() < len(text) else h.end()
            body_end = heads[i + 1].start() if i + 1 < len(heads) else len(text)
            body = text[body_start:body_end]
            out += _line_spans(body, body_start, lambda s: s.rstrip("\r"), lambda s: s.replace("\n", " "), f"P:{name}",
                               f"passage '{name}'")
        return out
