"""Unity YAML teks (.prefab, .asset, .unity, .yaml dengan header %YAML + !u!): field UI seperti m_Text.

Field yang diambil diatur aturan 'unity' (field_whitelist: m_Text, m_text, m_Caption, ...).
Nilai ditulis balik sebagai string YAML berkutip ganda.
"""
from __future__ import annotations

import json
import os
import re

from ..models import TextSource
from .base import Span, SpanExtractor, rel_path, walk_files

KEYLINE = re.compile(r"^([ \t]*(?:- )?)([A-Za-z_][\w]*):[ \t]?(.*)$")


def _dq_end(text: str, i: int) -> int:
    """Indeks kutip penutup string YAML "..." yang dimulai di i."""
    j = i + 1
    while j < len(text):
        c = text[j]
        if c == "\\":
            j += 2
            continue
        if c == '"':
            return j
        j += 1
    raise ValueError("string YAML tidak ditutup")


def _sq_end(text: str, i: int) -> int:
    j = i + 1
    while j < len(text):
        if text[j] == "'":
            if text[j + 1:j + 2] == "'":
                j += 2
                continue
            return j
        j += 1
    raise ValueError("string YAML tidak ditutup")


def _fold(s: str) -> str:
    """Lipatan baris YAML: baris baru tunggal = spasi, baris kosong = baris baru."""
    parts = re.split(r"[ \t]*\n[ \t]*", s)
    out, buf = [], []
    for p in parts:
        if p == "":
            out.append(" ".join(buf))
            buf = []
            continue
        buf.append(p)
    out.append(" ".join(buf))
    return "\n".join(out)


def _dq_value(raw: str) -> str:
    folded = re.sub(r"\\\n[ \t]*", "", raw)                         # "\" di akhir baris: sambung tanpa spasi
    folded = _fold(folded)
    try:
        return json.loads('"' + folded.replace("\t", "\\t").replace("\\/", "/") + '"')
    except json.JSONDecodeError:
        return re.sub(r"\\(.)", lambda m: {"n": "\n", "t": "\t"}.get(m.group(1), m.group(1)), folded)


def _encode(t: str) -> str:
    return json.dumps(t, ensure_ascii=False)                       # string JSON = string YAML berkutip ganda sah


class UnityYamlExtractor(SpanExtractor):
    format_id = "unity_yaml"
    engine = "unity"

    def detect(self, game_dir, claimed):
        out = []
        for p in walk_files(game_dir, max_depth=10):
            ap = os.path.abspath(p)
            if ap in claimed or not p.lower().endswith((".prefab", ".asset", ".unity", ".yaml", ".yml")):
                continue
            try:
                with open(p, "rb") as f:
                    head = f.read(256)
            except OSError:
                continue
            if head.startswith(b"%YAML") and b"!u!" in head:
                claimed.add(ap)
                out.append(TextSource(game_dir, rel_path(game_dir, p), self.format_id, self.engine))
        return out

    def spans(self, source, text):
        out = []
        lines = text.splitlines(keepends=True)
        offs, pos = [], 0
        for ln in lines:
            offs.append(pos)
            pos += len(ln)
        obj = ""
        seen: dict[str, int] = {}
        i = 0
        while i < len(lines):
            ln = lines[i].rstrip("\r\n")
            if ln.startswith("--- !u!"):
                obj = ln[4:].strip()
                i += 1
                continue
            m = KEYLINE.match(ln)
            if not m or not m.group(3).strip():
                i += 1
                continue
            key, val = m.group(2), m.group(3)
            vstart = offs[i] + m.start(3)
            indent = len(m.group(1))
            if val.startswith('"'):
                end = _dq_end(text, vstart)
                value, a, z = _dq_value(text[vstart + 1:end]), vstart, end + 1
                i = text.count("\n", 0, end) + 1
            elif val.startswith("'"):
                end = _sq_end(text, vstart)
                value, a, z = _fold(text[vstart + 1:end]).replace("''", "'"), vstart, end + 1
                i = text.count("\n", 0, end) + 1
            elif val[:1] in "{[|>&*!":
                i += 1
                continue
            else:
                # skalar polos, bisa berlanjut ke baris yang lebih menjorok
                j = i + 1
                parts = [val.rstrip()]
                while j < len(lines):
                    nxt = lines[j].rstrip("\r\n")
                    ind = len(nxt) - len(nxt.lstrip())
                    if nxt.strip() and (ind <= indent or KEYLINE.match(nxt) and ind <= indent + 2):
                        break
                    parts.append(nxt.strip())
                    j += 1
                while len(parts) > 1 and parts[-1] == "":
                    parts.pop()
                    j -= 1
                value = _fold("\n".join(parts))
                a = vstart
                z = offs[j - 1] + len(lines[j - 1].rstrip("\r\n"))
                i = j
            base = f"{obj}/{key}"
            n = seen.get(base, 0)
            seen[base] = n + 1
            out.append(Span(base if n == 0 else f"{base}#{n}", value, a, z, _encode, "text", context=obj, field=key))
        return out
