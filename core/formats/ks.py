"""TyranoScript / KiriKiri (KAG) .ks: baris dialog, nama pembicara (#nama), teks tombol glink/button.

Dilewati: komentar (;), label (*), baris tag (@...), blok [iscript]..[endscript], [html]..[endhtml],
[macro]..[endmacro]. Tag di dalam baris dialog ([r] [l] [p] [ruby text=..]) dilindungi sebagai token.
Berkas .scn KiriKiri Z (PSB biner) bukan teks polos dan tidak ditangani di sini.
"""
from __future__ import annotations

import os
import re

from ..models import TextSource
from .base import Span, SpanExtractor, has_letters, rel_path, walk_files

TAG = r"\[(?:[^\[\]\n\"']|\"[^\"\n]*\"|'[^'\n]*'|\[[^\[\]\n]*\])*\]"
TAG_RE = re.compile(TAG)
BLOCKS = {"iscript": "endscript", "html": "endhtml", "macro": "endmacro"}
TEXT_ATTR = re.compile(r"\b(text|jname)\s*=\s*(\"([^\"\n]*)\"|'([^'\n]*)')")
ATTR_TAGS = {"glink", "button", "ptext", "mtext", "chara_new", "link"}


def _enc_quote(q: str):
    return lambda t: t.replace(q, "").replace("\n", " ")


class KsExtractor(SpanExtractor):
    format_id = "ks"
    engine = "tyrano"
    token_patterns = (TAG, r"%[^%\s]+%", r"(?<![\w])&?(?:f|sf|tf|mp)\.[A-Za-z_][\w.]*")

    def detect(self, game_dir, claimed):
        out = []
        is_tyrano = any(os.path.isdir(os.path.join(d, "tyrano")) for d in
                        (game_dir, os.path.join(game_dir, "www"), os.path.join(game_dir, "resources", "app")))
        for p in walk_files(game_dir, max_depth=7):
            ap = os.path.abspath(p)
            if ap in claimed or not p.lower().endswith(".ks"):
                continue
            rel = rel_path(game_dir, p)
            if "/tyrano/" in "/" + rel.lower():          # skrip bawaan engine
                continue
            claimed.add(ap)
            eng = "tyrano" if is_tyrano or "data/scenario/" in rel.lower() else "kirikiri"
            out.append(TextSource(game_dir, rel, self.format_id, eng))
        # id karakter (chara_new name=...) tidak boleh diterjemahkan di baris #nama: dipakai untuk wajah/sprite
        ids: set[str] = set()
        for src in out:
            try:
                with open(src.path, "rb") as f:
                    raw = f.read()
            except OSError:
                continue
            from ..encoding import detect_bytes
            for m in re.finditer(r"\[\s*chara_new\b[^\]]*\bname\s*=\s*[\"']?([^\"'\s\]]+)", detect_bytes(raw).text):
                ids.add(m.group(1))
        for src in out:
            src.meta["chara_ids"] = sorted(ids)
        return out

    def spans(self, source, text):
        out: list[Span] = []
        block = None
        speaker = ""
        pos = 0
        for no, line in enumerate(text.splitlines(keepends=True), 1):
            start = pos
            pos += len(line)
            body = line.rstrip("\r\n")
            st = body.strip()
            low = st.lower()
            if block:
                if re.match(r"^\[\s*" + block + r"\b", low) or re.search(r"\[\s*" + block + r"\s*\]\s*$", low):
                    block = None
                continue
            m = re.match(r"^\[\s*(iscript|html|macro)\b", low) or re.match(r"^@(iscript|html|macro)\b", low)
            if m:
                block = BLOCKS[m.group(1)]
                continue
            if not st or st.startswith((";", "*", "@")):
                if st.startswith("*"):
                    speaker = ""
                continue
            lead = len(body) - len(body.lstrip())
            if st.startswith("#"):
                name = st[1:].split(":")[0].strip()
                speaker = name
                if name and has_letters(name) and name not in source.meta.get("chara_ids", ()):
                    a = start + lead + 1
                    out.append(Span(f"L{no}:name", name, a, a + len(name), lambda t: t.replace("\n", " "),
                                    "speaker", context=f"baris {no}", field="name"))
                continue
            rest = TAG_RE.sub("", st)
            if has_letters(rest):
                spk = speaker
                km = re.match(r"^【([^】]+)】", st)
                if km:
                    spk = km.group(1)
                trail = len(body.rstrip())
                out.append(Span(f"L{no}", st, start + lead, start + trail, lambda t: t.replace("\n", "[r]"),
                                "dialog", spk, f"baris {no}", "dialog"))
                continue
            # baris berisi tag saja: ambil atribut text/jname dari glink/button/ptext/chara_new
            for tm in TAG_RE.finditer(body):
                name = re.match(r"\[\s*([\w-]+)", tm.group(0))
                if not name or name.group(1).lower() not in ATTR_TAGS:
                    continue
                for am in TEXT_ATTR.finditer(tm.group(0)):
                    val = am.group(3) if am.group(3) is not None else am.group(4)
                    if not has_letters(val):
                        continue
                    a = start + tm.start() + am.start(2) + 1
                    kind = "name" if am.group(1) == "jname" else "choice"
                    out.append(Span(f"L{no}:{name.group(1)}:{am.group(1)}:{tm.start()}", val, a, a + len(val),
                                    _enc_quote(am.group(2)[0]), kind, context=f"baris {no}", field=am.group(1)))
        return out
