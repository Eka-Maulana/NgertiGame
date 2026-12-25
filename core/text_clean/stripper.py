"""syntax_stripper: buang markup/kontrol engine untuk TAMPILAN (pratinjau, konteks untuk penerjemah).

File game tidak pernah ditulis dari teks hasil strip; penulisan balik memakai token yang dilindungi.
"""
from __future__ import annotations

import html
import re


def strip_markup(text: str, rules=None) -> str:
    t = text
    if rules is not None:
        for rx in rules.strip:
            t = rx.sub("", t)
    t = html.unescape(t) if "&" in t and ";" in t else t
    t = re.sub(r"\\n", " ", t)
    t = re.sub(r"[ \t]{2,}", " ", t)
    return t.strip()
