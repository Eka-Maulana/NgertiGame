"""Godot .tscn / .tres: properti string di node/resource (text, tooltip_text, ...).

Field yang diambil diatur aturan 'godot' (field_whitelist). Path res://, uid://, NodePath dan
ExtResource tidak pernah diambil.
"""
from __future__ import annotations

import os
import re

from ..models import TextSource
from .base import Span, SpanExtractor, rel_path, walk_files

PROP = re.compile(r'^([A-Za-z_][\w/]*)\s*=\s*"((?:[^"\\]|\\.)*)"', re.M | re.S)
SECTION = re.compile(r"^\[(\w+)([^\]\n]*)\]", re.M)


def _unesc(s: str) -> str:
    return re.sub(r"\\(.)", lambda m: {"n": "\n", "t": "\t"}.get(m.group(1), m.group(1)), s, flags=re.S)


def _esc(t: str) -> str:
    return t.replace("\\", "\\\\").replace('"', '\\"')


class GodotSceneExtractor(SpanExtractor):
    format_id = "godot_scene"
    engine = "godot"

    def detect(self, game_dir, claimed):
        out = []
        for p in walk_files(game_dir, max_depth=8):
            ap = os.path.abspath(p)
            if ap in claimed or not p.lower().endswith((".tscn", ".tres")):
                continue
            claimed.add(ap)
            out.append(TextSource(game_dir, rel_path(game_dir, p), self.format_id, self.engine))
        return out

    def spans(self, source, text):
        secs = [(m.start(), m.group(1), m.group(2)) for m in SECTION.finditer(text)]
        out = []
        seen: dict[str, int] = {}
        for m in PROP.finditer(text):
            key, raw = m.group(1), m.group(2)
            if raw.startswith(("res://", "uid://", "user://")):
                continue
            idx = next((i for i in range(len(secs) - 1, -1, -1) if secs[i][0] < m.start()), -1)
            sec = secs[idx] if idx >= 0 else None
            name = ""
            if sec:
                nm = re.search(r'\bname="([^"]*)"', sec[2])
                par = re.search(r'\bparent="([^"]*)"', sec[2])
                sid = re.search(r'\bid="([^"]*)"', sec[2])
                name = (f"{par.group(1)}/{nm.group(1)}" if par else nm.group(1)) if nm else \
                    f"{sec[1]}:{sid.group(1) if sid else idx}"
            base = f"{name}/{key}" if name else key
            n = seen.get(base, 0)
            seen[base] = n + 1
            out.append(Span(base if n == 0 else f"{base}#{n}", _unesc(raw), m.start(2), m.end(2), _esc, "text",
                            context=f"node '{name}'" if name else "", field=key))
        return out
