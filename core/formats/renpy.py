"""Ren'Py: file .rpy polos (dialog `say` dan pilihan `menu`).

File .rpyc (hasil kompilasi) TIDAK pernah dibaca atau diubah. Setelah .rpy diubah, Ren'Py
mengompilasi ulang .rpyc sendiri saat game dijalankan.
"""
from __future__ import annotations

import os
import re

from ..token_guard import RENPY_PATTERNS
from .base import Span, SpanExtractor, has_letters, rel_path, walk_files
from ..models import TextSource

STR = r'(?:"(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)*\')'
SAY = re.compile(
    r"(?P<who>(?:[A-Za-z_][\w.]*)(?:\s+[A-Za-z_@][\w.]*)*\s+|(?P<whos>" + STR + r")\s+)?"
    r"(?P<s>" + STR + r")(?P<rest>\s*(?:\(.*\))?\s*(?:(?:with|id|if|nointeract)\b.*)?:?\s*(?:#.*)?)$", re.S)
KEYWORDS = {
    "define", "default", "image", "init", "python", "label", "jump", "call", "return", "show", "scene", "hide",
    "play", "stop", "queue", "voice", "pause", "window", "with", "if", "elif", "else", "while", "for", "pass",
    "screen", "style", "transform", "translate", "old", "new", "camera", "nvl", "menu", "renpy", "config",
    "gui", "layeredimage", "at", "testcase", "rpy", "early", "import", "from", "$", "show_screen", "text",
    "textbutton", "add", "use", "vbox", "hbox", "frame", "key", "timer", "action", "attribute", "group",
}
# blok yang isinya kode/UI, bukan dialog: dilewati seluruhnya
SKIP_BLOCKS = re.compile(r"^(?:init(?:\s+[-\d]+)?\s+python|python(?:\s+early)?|init(?:\s+[-\d]+)?|screen|style|"
                         r"transform|image|layeredimage|translate|testcase)\b.*:\s*(?:#.*)?$")


def _quote_open(s: str) -> bool:
    if '"""' in s or "'''" in s:
        return False
    q, i = None, 0
    while i < len(s):
        c = s[i]
        if q:
            if c == "\\":
                i += 2
                continue
            if c == q:
                q = None
        elif c in "\"'":
            q = c
        elif c == "#":
            break
        i += 1
    return q is not None


def logical_lines(text: str, max_join: int = 40):
    """-> [(nomor_baris, offset_awal, isi)] baris fisik digabung selama string belum ditutup."""
    phys = text.splitlines(keepends=True)
    offs, pos = [], 0
    for p in phys:
        offs.append(pos)
        pos += len(p)
    i, out = 0, []
    while i < len(phys):
        start, s, k = i, phys[i].rstrip("\r\n"), 0
        while _quote_open(s) and i + 1 < len(phys) and k < max_join:
            i += 1
            k += 1
            s += "\n" + phys[i].rstrip("\r\n")
        out.append((start + 1, offs[start], s))
        i += 1
    return out


def unescape(lit: str) -> str:
    lit = re.sub(r"[ \t]*\r?\n[ \t]*", " ", lit)        # baris baru mentah di dalam string = satu spasi (aturan Ren'Py)
    return re.sub(r"\\(.)", lambda m: "\n" if m.group(1) == "n" else m.group(1), lit, flags=re.S)


def make_encoder(quote: str):
    def enc(t: str) -> str:
        return t.replace("\\", "\\\\").replace(quote, "\\" + quote).replace("\n", "\\n")
    return enc


class RenpyExtractor(SpanExtractor):
    format_id = "renpy"
    engine = "renpy"
    token_patterns = RENPY_PATTERNS

    def detect(self, game_dir, claimed):
        out = []
        for p in walk_files(game_dir, max_depth=6):
            ap = os.path.abspath(p)
            if ap in claimed or not p.lower().endswith(".rpy"):
                continue
            rel = rel_path(game_dir, p)
            parts = [x.lower() for x in rel.split("/")]
            if "tl" in parts[:-1]:          # game/tl/<bahasa>/: file terjemahan, bukan sumber
                continue
            claimed.add(ap)
            out.append(TextSource(game_dir, rel, self.format_id, self.engine))
        return out

    def spans(self, source, text):
        out: list[Span] = []
        skip_indent = None
        menu_indent = None
        # \r\n: offset dihitung dari teks yang sudah di-decode apa adanya (newline asli tetap)
        for no, off, raw in logical_lines(text):
            s = raw.expandtabs(4)
            st = s.strip()
            if not st or st.startswith("#"):
                continue
            indent = len(s) - len(s.lstrip())
            if skip_indent is not None:
                if indent > skip_indent:
                    continue
                skip_indent = None
            if menu_indent is not None and indent <= menu_indent:
                menu_indent = None
            if SKIP_BLOCKS.match(st):
                skip_indent = indent
                continue
            if re.match(r"menu\b.*:\s*(?:#.*)?$", st):
                menu_indent = indent
                continue
            if st.startswith("$") or '"""' in st or "'''" in st:
                continue
            m = SAY.match(st)
            if not m:
                continue
            who = (m.group("who") or "").strip()
            first = who.split()[0] if who else ""
            if first and (first.lower() in KEYWORDS or first.split(".")[0].lower() in KEYWORDS):
                continue
            is_choice = m.group("rest").rstrip().split("#")[0].rstrip().endswith(":")
            if is_choice and menu_indent is None:
                continue
            lead = len(raw) - len(raw.lstrip())         # posisi st di raw (expandtabs tidak mengubah isi st)
            base = off + lead
            ctx = f"baris {no}"
            if m.group("whos"):
                ws = m.group("whos")
                a = base + m.start("whos") + 1
                spk = unescape(ws[1:-1])
                if has_letters(spk):
                    out.append(Span(f"L{no}:who", spk, a, a + len(ws) - 2, make_encoder(ws[0]), "speaker",
                                    context=ctx))
            lit = m.group("s")
            val = unescape(lit[1:-1])
            if not has_letters(val):
                continue
            a = base + m.start("s") + 1
            speaker = "" if is_choice or first == "extend" else (unescape(m.group("whos")[1:-1]) if m.group("whos")
                                                                  else first)
            out.append(Span(f"L{no}", val, a, a + len(lit) - 2, make_encoder(lit[0]),
                            "choice" if is_choice else "dialog", speaker, ctx))
        return out
