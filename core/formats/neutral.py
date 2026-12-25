"""Format lokalisasi netral: .po, .csv, .json (key-value), .ini.

Dipakai engine apa pun yang menyimpan teks di file seperti ini (Godot, Unity versi lepas,
game HTML5, dsb.). Hanya file yang belum diambil handler engine yang diproses.
"""
from __future__ import annotations

import csv
import io
import json
import os
import re

from ..models import TextSource
from .base import ApplyOutcome, RawSegment, Span, SpanExtractor, TextExtractor, has_letters, rel_path, walk_files

_IDENT = re.compile(r"^[A-Za-z0-9_.:\-#$@/\\]+$")
SKIP_JSON = {"package.json", "package-lock.json", "manifest.json", "tsconfig.json", "jsconfig.json",
             "composer.json", "bower.json", "project.json", "appsettings.json", "plugins.json"}


def looks_textual(s: str, key: str = "") -> bool:
    """Teks untuk pemain? (aturan bersama core.text_clean, aturan 'default')."""
    from ..text_clean import is_text, load_rules
    return isinstance(s, str) and is_text(s, key, load_rules("default"))


# ====================================================================== PO
def _po_unquote(s: str) -> str:
    return re.sub(r'\\(.)', lambda m: {"n": "\n", "t": "\t", "r": "\r"}.get(m.group(1), m.group(1)), s)


def _po_quote(t: str) -> str:
    return t.replace("\\", "\\\\").replace('"', '\\"').replace("\t", "\\t").replace("\r", "\\r").replace("\n", "\\n")


def _po_field_lines(field: str, value: str, nl: str) -> str:
    if "\n" in value.rstrip("\n") or len(value) > 70:
        parts = re.findall(r"[^\n]*\n|[^\n]+$", value) or [""]
        return f'{field} ""' + "".join(f'{nl}"{_po_quote(p)}"' for p in parts)
    return f'{field} "{_po_quote(value)}"'


def po_entries(text: str) -> list[dict]:
    """-> daftar entri: {fields: {nama: (nilai, baris_awal, baris_akhir_eksklusif)}, start, end}"""
    lines = text.splitlines()
    entries, cur, field = [], None, None
    for i, ln in enumerate(lines):
        st = ln.strip()
        if not st:
            if cur:
                entries.append(cur)
                cur, field = None, None
            continue
        if st.startswith("#"):
            if cur and "msgid" in cur["fields"]:
                entries.append(cur)
                cur, field = None, None
            if cur is None:
                cur = {"fields": {}, "start": i, "comments": []}
            cur["comments"].append(st)
            continue
        m = re.match(r'^(msgctxt|msgid_plural|msgid|msgstr(?:\[\d+\])?)\s+"(.*)"\s*$', st)
        if m:
            if cur is None or (m.group(1) in ("msgid", "msgctxt") and "msgid" in cur["fields"]):
                if cur:
                    entries.append(cur)
                cur = {"fields": {}, "start": i, "comments": []}
            field = m.group(1)
            cur["fields"][field] = [_po_unquote(m.group(2)), i, i + 1]
            continue
        m = re.match(r'^"(.*)"\s*$', st)
        if m and cur and field:
            f = cur["fields"][field]
            f[0] += _po_unquote(m.group(1))
            f[2] = i + 1
    if cur:
        entries.append(cur)
    return [e for e in entries if "msgid" in e["fields"]]


class PoExtractor(TextExtractor):
    format_id = "po"

    def detect(self, game_dir, claimed):
        return _detect_ext(self, game_dir, claimed, (".po", ".pot"))

    def _source_field(self, e) -> str:
        f = e["fields"]
        mid = f["msgid"][0]
        mstr = f.get("msgstr", [""])[0]
        # msgid berupa kunci (MENU_START, ui.title) dan teks aslinya ada di msgstr
        if mstr and _IDENT.match(mid) and ("_" in mid or "." in mid) and not looks_textual(mid):
            return "msgstr"
        return "msgid"

    def extract(self, source, text):
        out = []
        for n, e in enumerate(po_entries(text)):
            f = e["fields"]
            if not f["msgid"][0]:
                continue                                  # header
            src_field = self._source_field(e)
            val = f[src_field][0]
            if not val.strip():
                continue
            ctx = f.get("msgctxt", [""])[0]
            out.append(RawSegment(f"E{n}", val, "text", context=ctx))
            if "msgid_plural" in f and f["msgid_plural"][0].strip():
                out.append(RawSegment(f"E{n}:plural", f["msgid_plural"][0], "text", context=ctx))
        return out

    def apply(self, source, text, translations):
        out = ApplyOutcome(text)
        if not translations:
            return out
        nl = source.newline or "\n"
        lines = text.splitlines()
        ents = po_entries(text)
        current = {s.key: s.text for s in self.extract(source, text)}
        repl = []   # (awal, akhir, teks baru)
        for key, tl in translations.items():
            if key not in current:
                out.skipped.append((key, "entri tidak ditemukan di file (file berubah?)"))
                continue
            n = int(key[1:].split(":")[0])
            e = ents[n]
            f = e["fields"]
            if key.endswith(":plural"):
                continue                                   # ditulis bersama bentuk tunggal di bawah
            plural_tl = translations.get(key + ":plural", tl)
            if "msgid_plural" in f:
                idx = sorted((k for k in f if k.startswith("msgstr[")), key=lambda k: int(k[7:-1]))
                if not idx:
                    out.skipped.append((key, "entri jamak tanpa msgstr[n]"))
                    continue
                for k in idx:
                    a, z = f[k][1], f[k][2]
                    repl.append((a, z, _po_field_lines(k, tl if k == "msgstr[0]" else plural_tl, nl)))
                out.applied.append((key, current[key], tl))
                if key + ":plural" in translations:
                    out.applied.append((key + ":plural", current.get(key + ":plural", ""), plural_tl))
                continue
            if "msgstr" in f:
                a, z = f["msgstr"][1], f["msgstr"][2]
                repl.append((a, z, _po_field_lines("msgstr", tl, nl)))
            else:
                z = f["msgid"][2]
                repl.append((z, z, _po_field_lines("msgstr", tl, nl)))
            out.applied.append((key, current[key], tl))
        for a, z, new in sorted(repl, key=lambda r: -r[0]):
            lines[a:z] = new.split(nl)
        trailing = nl if text.endswith(("\n", "\r")) else ""
        out.text = nl.join(lines) + trailing
        return out


# ====================================================================== CSV
SOURCE_HEADERS = ("ja", "ja_jp", "ja-jp", "jp", "japanese", "jpn", "source", "original", "text", "en", "en_us",
                  "en-us", "english", "eng", "zh", "zh_cn", "chinese", "ko", "korean")
TARGET_HEADERS = ("id", "id_id", "id-id", "in", "indonesian", "indonesia", "bahasa", "translation", "target")


def _sniff(text: str) -> str:
    sample = text[:16384]
    try:
        return csv.Sniffer().sniff(sample, delimiters=",;\t").delimiter
    except csv.Error:
        return ","


class CsvExtractor(TextExtractor):
    format_id = "csv"

    def detect(self, game_dir, claimed):
        return _detect_ext(self, game_dir, claimed, (".csv", ".tsv"))

    def _table(self, source, text):
        delim = "\t" if source.rel.lower().endswith(".tsv") else _sniff(text)
        rows = list(csv.reader(io.StringIO(text, newline=""), delimiter=delim))
        return delim, rows

    def _columns(self, source, rows):
        """-> (kolom_sumber, kolom_tujuan, ada_header)"""
        if not rows:
            return None, None, False
        header = [h.strip().lower() for h in rows[0]]
        opt_src = source.meta.get("csv_source_column")
        opt_tgt = source.meta.get("csv_target_column")

        def col(v):
            if v is None:
                return None
            if isinstance(v, int) or str(v).isdigit():
                return int(v)
            return header.index(str(v).lower()) if str(v).lower() in header else None
        has_header = any(h in SOURCE_HEADERS + TARGET_HEADERS + ("key", "keys", "name", "id_key") for h in header)
        src = col(opt_src)
        if src is None:
            for h in SOURCE_HEADERS:
                if h in header and h not in TARGET_HEADERS:
                    src = header.index(h)
                    break
        body = rows[1:] if has_header else rows
        if src is None:
            best, best_n = None, 0
            for c in range(max(len(r) for r in rows)):
                n = sum(1 for r in body if c < len(r) and looks_textual(r[c]))
                if n > best_n:
                    best, best_n = c, n
            src = best
        tgt = col(opt_tgt)
        if tgt is None:
            tgt = next((header.index(h) for h in TARGET_HEADERS if h in header and has_header), src)
        return src, tgt, has_header

    def extract(self, source, text):
        _, rows = self._table(source, text)
        src, _, has_header = self._columns(source, rows)
        if src is None:
            return []
        out = []
        start = 1 if has_header else 0
        name = rows[0][src] if has_header and src < len(rows[0]) else f"kolom {src}"
        for r in range(start, len(rows)):
            row = rows[r]
            if src < len(row) and row[src].strip():
                ctx = row[0] if src != 0 and row else ""
                out.append(RawSegment(f"R{r}:C{src}", row[src], "text", context=f"{name} {ctx}".strip(),
                                      field=str(name)))
        return out

    def apply(self, source, text, translations):
        out = ApplyOutcome(text)
        if not translations:
            return out
        delim, rows = self._table(source, text)
        src, tgt, _ = self._columns(source, rows)
        current = {s.key: s.text for s in self.extract(source, text)}
        for key, tl in translations.items():
            if key not in current:
                out.skipped.append((key, "baris tidak ditemukan di file (file berubah?)"))
                continue
            r = int(key[1:].split(":")[0])
            row = rows[r]
            while len(row) <= tgt:
                row.append("")
            row[tgt] = tl
            out.applied.append((key, current[key], tl))
        buf = io.StringIO(newline="")
        csv.writer(buf, delimiter=delim, lineterminator=source.newline or "\n").writerows(rows)
        res = buf.getvalue()
        if not text.endswith(("\n", "\r")):
            res = res.rstrip("\r\n")
        out.text = res
        return out


# ====================================================================== JSON
class _JsonScan:
    """Parser JSON kecil yang mencatat posisi setiap nilai string (agar bisa diganti di tempat)."""

    def __init__(self, text: str):
        self.t, self.i, self.out = text, 0, []

    def ws(self):
        t, n = self.t, len(self.t)
        while self.i < n and t[self.i] in " \t\r\n\ufeff":
            self.i += 1

    def run(self):
        self.ws()
        self.value([], "")
        self.ws()
        if self.i != len(self.t):
            raise ValueError("sisa data setelah JSON")
        return self.out

    def value(self, path, key):
        self.ws()
        c = self.t[self.i:self.i + 1]
        if c == "{":
            self.i += 1
            self.ws()
            if self.t[self.i] == "}":
                self.i += 1
                return
            while True:
                self.ws()
                k, _, _ = self.string()
                self.ws()
                if self.t[self.i] != ":":
                    raise ValueError("':' hilang")
                self.i += 1
                self.value(path + [k], k)
                self.ws()
                if self.t[self.i] == ",":
                    self.i += 1
                    continue
                if self.t[self.i] == "}":
                    self.i += 1
                    return
                raise ValueError("',' atau '}' hilang")
        if c == "[":
            self.i += 1
            self.ws()
            if self.t[self.i] == "]":
                self.i += 1
                return
            n = 0
            while True:
                self.value(path + [str(n)], key)
                n += 1
                self.ws()
                if self.t[self.i] == ",":
                    self.i += 1
                    continue
                if self.t[self.i] == "]":
                    self.i += 1
                    return
                raise ValueError("',' atau ']' hilang")
        if c == '"':
            s, a, z = self.string()
            self.out.append((path, key, s, a, z))
            return
        m = re.compile(r"-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?|true|false|null").match(self.t, self.i)
        if not m:
            raise ValueError(f"JSON tidak sah di posisi {self.i}")
        self.i = m.end()

    def string(self):
        if self.t[self.i] != '"':
            raise ValueError("string diharapkan")
        a = self.i
        m = re.compile(r'"((?:[^"\\]|\\.)*)"', re.S).match(self.t, self.i)
        if not m:
            raise ValueError("string tidak ditutup")
        self.i = m.end()
        return json.loads(m.group(0)), a + 1, m.end() - 1


def _json_path(path) -> str:
    return "/".join(p.replace("~", "~0").replace("/", "~1") for p in path)


def _json_encoder(ascii_only: bool):
    def enc(t: str) -> str:
        return json.dumps(t, ensure_ascii=ascii_only)[1:-1]
    return enc


class JsonKVExtractor(SpanExtractor):
    format_id = "json"

    def detect(self, game_dir, claimed):
        out = []
        for p in walk_files(game_dir, max_depth=8):
            ap = os.path.abspath(p)
            name = os.path.basename(p).lower()
            if ap in claimed or not name.endswith(".json") or name in SKIP_JSON or name.endswith(".map.json"):
                continue
            src = TextSource(game_dir, rel_path(game_dir, p), self.format_id)
            try:
                from ..encoding import read_text
                dec = read_text(p)
                if not any(looks_textual(sp.text, sp.field) for sp in self.spans(src, dec.text)):
                    continue
            except (ValueError, IndexError, UnicodeError, OSError):
                continue
            claimed.add(ap)
            out.append(src)
        return out

    def spans(self, source, text):
        keys = source.meta.get("json_keys")
        rx = re.compile(keys) if keys else None
        out = []
        for path, key, s, a, z in _JsonScan(text).run():
            jp = _json_path(path)
            if rx is not None and not rx.search(jp):
                continue
            if not s.strip():
                continue
            raw = text[a:z]
            out.append(Span(jp, s, a, z, _json_encoder("\\u" in raw and not any(ord(c) > 127 for c in raw)),
                            "text", context=jp, field=key))
        return out


# ====================================================================== INI
class IniExtractor(SpanExtractor):
    format_id = "ini"

    def detect(self, game_dir, claimed):
        out = []
        for p in walk_files(game_dir, max_depth=8):
            ap = os.path.abspath(p)
            if ap in claimed or not p.lower().endswith((".ini", ".cfg", ".lang")):
                continue
            src = TextSource(game_dir, rel_path(game_dir, p), self.format_id)
            try:
                from ..encoding import read_text
                if not any(looks_textual(sp.text, sp.field) for sp in self.spans(src, read_text(p).text)):
                    continue
            except (OSError, UnicodeError):
                continue
            claimed.add(ap)
            out.append(src)
        return out

    def spans(self, source, text):
        out = []
        section = ""
        pos = 0
        for no, line in enumerate(text.splitlines(keepends=True), 1):
            start = pos
            pos += len(line)
            body = line.rstrip("\r\n")
            st = body.strip()
            if not st or st[0] in ";#":
                continue
            m = re.match(r"^\[(.+)\]$", st)
            if m:
                section = m.group(1).strip()
                continue
            m = re.match(r"^(\s*)([^=:]+?)(\s*[=:]\s*)(.*?)\s*$", body)
            if not m:
                continue
            key, val = m.group(2).strip(), m.group(4)
            a = start + m.start(4)
            if len(val) >= 2 and val[0] == val[-1] and val[0] in "\"'":
                q = val[0]
                inner = val[1:-1]
                enc = (lambda qq: lambda t: t.replace(qq, "\\" + qq).replace("\n", "\\n"))(q)
                a += 1
                val = inner
                shown = inner.replace("\\" + q, q)
            else:
                enc = lambda t: t.replace("\n", "\\n")
                shown = val
            if not shown.strip():
                continue
            out.append(Span(f"{section}/{key}" if section else key, shown, a, a + len(val), enc, "text",
                            context=f"baris {no}", field=key))
        return out


# ====================================================================== bantu
def _detect_ext(handler, game_dir, claimed, exts):
    out = []
    for p in walk_files(game_dir, max_depth=8):
        ap = os.path.abspath(p)
        if ap in claimed or not p.lower().endswith(exts):
            continue
        claimed.add(ap)
        out.append(TextSource(game_dir, rel_path(game_dir, p), handler.format_id))
    return out
