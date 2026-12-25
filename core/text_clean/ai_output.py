"""Rapikan balasan penerjemah AI sebelum dipasang (diambil dari logika NgertiGame: buang_gema & buang_pipa).

- remove_echo : AI membalas 'teks asli -> terjemahan' / 'asli | terjemahan' / asli + baris baru + terjemahan
- remove_pipe : AI menyalin format 'nama | asli | terjemahan'
- remove_preamble : 'Berikut terjemahannya:' / 'Translation:' di awal
"""
from __future__ import annotations

import difflib
import re

_PREAMBLE = re.compile(r"^\s*(?:berikut(?: ini)?(?: adalah)? terjemahan(?:nya)?|terjemahan(?:nya)?|translation)"
                       r"\s*[:：]\s*", re.I)


def _core(t: str, pattern: re.Pattern | None = None) -> str:
    t = pattern.sub(" ", t) if pattern is not None else t
    t = re.sub(r"\{[^{}]*\}|\[[^\[\]]*\]|<[^<>]*>|\u27e6\d+\u27e7", " ", t)
    return re.sub(r"[\W_]+", "", t).lower()


def remove_echo(original: str, tl: str) -> str:
    o, t = original.strip(), tl.strip()
    if len(o) < 2 or len(t) <= len(o) or not t.startswith(o):
        return tl
    rest = t[len(o):]
    m = (re.match(r"^[ \t]*(?:->|=>|→|⇒|\|)[ \t]*", rest) or re.match(r"^[ \t]*\n+[ \t]*", rest)
         or re.match(r"^[ \t]+[=:/—–-][ \t]+", rest))
    if not m:
        return tl
    r = rest[m.end():].strip()
    return r if r else tl


def remove_pipe(original: str, tl: str, speaker: str = "", pattern: re.Pattern | None = None) -> str:
    if "|" not in (tl or "") or "|" in (original or ""):
        return tl
    parts = tl.split("|")
    co, cp = _core(original, pattern), _core(speaker or "")
    dropped = 0
    while len(parts) > 1:
        b = parts[0].strip()
        cb = _core(b, pattern)
        if (not cb or re.fullmatch(r"\d+", cb) or (cp and cb == cp)
                or (co and len(cb) >= 2 and (cb == co or difflib.SequenceMatcher(None, cb, co).ratio() >= 0.75))):
            parts.pop(0)
            dropped += 1
            continue
        break
    return "|".join(parts).strip() if dropped else tl


def remove_preamble(tl: str) -> str:
    return _PREAMBLE.sub("", tl, count=1) if _PREAMBLE.match(tl) else tl


def clean_translation(original: str, tl: str, speaker: str = "") -> str:
    """Bersihkan satu terjemahan. `original` boleh teks asli atau masked (bandingkan dengan yang dikirim ke AI)."""
    out = remove_preamble(tl)
    out = remove_echo(original, out)
    out = remove_pipe(original, out, speaker)
    return out
