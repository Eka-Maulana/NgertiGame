"""RPG Maker MV/MZ: data/*.json.

Diambil: dialog (101 + 401), teks gulir (105 + 405), pilihan (102), nama pembicara MZ (101 parameter 4),
ganti nama/julukan/profil (320/324/325), database (Actors, Classes, Skills, Items, Weapons, Armors, Enemies,
States) dan istilah System. Struktur JSON dijaga: file dimuat, hanya string yang berubah (dan jumlah baris
401/405 bila terjemahan lebih panjang), lalu ditulis dengan tata letak yang sama seperti editor RPG Maker.
"""
from __future__ import annotations

import copy
import json
import os
import re

from ..models import TextSource
from .base import ApplyOutcome, RawSegment, TextExtractor, has_letters, rel_path, walk_files

DB_FILES = ("actors", "classes", "skills", "items", "weapons", "armors", "enemies", "states")
DB_ATTRS = ("name", "nickname", "profile", "description", "message1", "message2", "message3", "message4")
SKIP_FILES = {"animations.json", "mapinfos.json", "tilesets.json", "plugins.json"}
SYSTEM_LISTS = ("elements", "skillTypes", "weaponTypes", "armorTypes", "equipTypes")
MAP_RE = re.compile(r"map\d+\.json$", re.I)


def textual(v) -> bool:
    return isinstance(v, str) and bool(v.strip()) and not v.strip().isdigit() and has_letters(v)


def find_data_dirs(game_dir: str) -> list[str]:
    """Folder data/ yang berisi System.json (di akar, www/, atau assets/www/ hasil ekstrak APK)."""
    found = []
    for p in walk_files(game_dir, max_depth=5):
        if os.path.basename(p).lower() == "system.json" and os.path.basename(os.path.dirname(p)).lower() == "data":
            try:
                with open(p, "rb") as f:
                    head = f.read(1 << 20)
                if b'"gameTitle"' in head or b'"terms"' in head:
                    found.append(os.path.dirname(p))
            except OSError:
                continue
    return found


def _resolve(data, tokens):
    cur = data
    for t in tokens:
        cur = cur[int(t)] if isinstance(cur, list) else cur[t]
    return cur


class RpgMakerMVExtractor(TextExtractor):
    format_id = "rpgmv"
    engine = "rpgmv"
    # \C[n] \N[n] \V[n] \I[n] \{ \} \! \. \| \> \< \^ \$ \G sudah ada di pola dasar token_guard

    def detect(self, game_dir, claimed):
        out = []
        for d in find_data_dirs(game_dir):
            js = os.path.join(os.path.dirname(d), "js")
            engine = "rpgmz" if os.path.exists(os.path.join(js, "rmmz_core.js")) else "rpgmv"
            for f in sorted(os.listdir(d)):
                p = os.path.join(d, f)
                if not f.lower().endswith(".json") or f.lower() in SKIP_FILES or not os.path.isfile(p):
                    continue
                low = f.lower()
                if not (low == "system.json" or low[:-5] in DB_FILES or MAP_RE.match(low)
                        or low in ("commonevents.json", "troops.json")):
                    continue
                claimed.add(os.path.abspath(p))
                out.append(TextSource(game_dir, rel_path(game_dir, p), self.format_id, engine))
        return out

    # ---------- ekstrak ----------
    def extract(self, source, text):
        data = json.loads(text)
        name = os.path.basename(source.rel).lower()
        out: list[RawSegment] = []
        if name == "system.json":
            for k in ("gameTitle", "currencyUnit"):
                if textual(data.get(k)):
                    out.append(RawSegment(k, data[k], "system", field=k))
            for k in SYSTEM_LISTS:
                for i, v in enumerate(data.get(k) or []):
                    if textual(v):
                        out.append(RawSegment(f"{k}/{i}", v, "system", field=k))
            terms = data.get("terms") or {}
            for k in ("basic", "commands", "params"):
                for i, v in enumerate(terms.get(k) or []):
                    if textual(v):
                        out.append(RawSegment(f"terms/{k}/{i}", v, "system", field=k))
            for k, v in (terms.get("messages") or {}).items():
                if textual(v):
                    out.append(RawSegment(f"terms/messages/{k}", v, "system", field="messages"))
        elif name[:-5] in DB_FILES:
            for i, o in enumerate(data):
                if isinstance(o, dict):
                    for a in DB_ATTRS:
                        if textual(o.get(a)):
                            out.append(RawSegment(f"{i}/{a}", o[a], "database", context=f"{name[:-5]} #{i}", field=a))
        elif MAP_RE.match(name):
            if textual(data.get("displayName")):
                out.append(RawSegment("displayName", data["displayName"], "system", field="displayName"))
            for ei, ev in enumerate(data.get("events") or []):
                for pi, pg in enumerate((ev or {}).get("pages") or []):
                    self._commands(pg.get("list") or [], f"events/{ei}/pages/{pi}/list", out,
                                   f"event {ei} '{(ev or {}).get('name', '')}' halaman {pi + 1}")
        elif name == "commonevents.json":
            for i, ce in enumerate(data):
                if isinstance(ce, dict):
                    self._commands(ce.get("list") or [], f"{i}/list", out, f"common event {i} '{ce.get('name', '')}'")
        elif name == "troops.json":
            for i, tr in enumerate(data):
                for pi, pg in enumerate((tr or {}).get("pages") or []):
                    self._commands(pg.get("list") or [], f"{i}/pages/{pi}/list", out, f"troop {i} halaman {pi + 1}")
        return out

    @staticmethod
    def _commands(lst, path, out, ctx):
        i, n = 0, len(lst)
        while i < n:
            c = lst[i]
            if not isinstance(c, dict):
                i += 1
                continue
            code, par = c.get("code"), c.get("parameters") or []
            if code in (101, 105):
                body = 401 if code == 101 else 405
                j, lines = i + 1, []
                while j < n and isinstance(lst[j], dict) and lst[j].get("code") == body:
                    lines.append(str((lst[j].get("parameters") or [""])[0]))
                    j += 1
                speaker = par[4].strip() if code == 101 and len(par) > 4 and isinstance(par[4], str) else ""
                joined = "\n".join(lines)
                if textual(joined):
                    out.append(RawSegment(f"{path}/{i}/{'dialogue' if code == 101 else 'scroll'}", joined,
                                          "dialog" if code == 101 else "scroll", speaker, ctx, str(body)))
                if speaker and textual(speaker):
                    out.append(RawSegment(f"{path}/{i}/speaker", speaker, "speaker", context=ctx, field="101"))
                i = j
                continue
            if code == 102 and par and isinstance(par[0], list):
                for k, p in enumerate(par[0]):
                    if textual(p):
                        out.append(RawSegment(f"{path}/{i}/choices/{k}", p, "choice", context=ctx, field="102"))
            elif code in (320, 324, 325) and len(par) > 1 and textual(par[1]):
                out.append(RawSegment(f"{path}/{i}/name", par[1], "name", context=ctx, field=str(code)))
            i += 1

    # ---------- terapkan ----------
    def apply(self, source, text, translations):
        out = ApplyOutcome(text)
        if not translations:
            return out
        data = json.loads(text)
        current = {s.key: s.text for s in self.extract(source, text)}
        max_lines = int(source.meta.get("max_lines_per_box", 4) or 0)
        blocks = {}   # id(list) -> (list, [(index, jenis, teks)])
        for key, tl in translations.items():
            if key not in current:
                out.skipped.append((key, "lokasi tidak ditemukan di file (file berubah?)"))
                continue
            tok = key.split("/")
            try:
                last = tok[-1]
                if last in ("dialogue", "scroll"):
                    lst = _resolve(data, tok[:-2])
                    blocks.setdefault(id(lst), (lst, []))[1].append((int(tok[-2]), last, tl))
                elif last == "speaker":
                    _resolve(data, tok[:-1])["parameters"][4] = tl.replace("\n", " ")
                elif last == "name" and len(tok) >= 3 and tok[-3] == "list":
                    _resolve(data, tok[:-1])["parameters"][1] = tl.replace("\n", " ")
                elif len(tok) >= 2 and tok[-2] == "choices":
                    _resolve(data, tok[:-3])[int(tok[-3])]["parameters"][0][int(last)] = tl.replace("\n", " ")
                else:
                    parent = _resolve(data, tok[:-1])
                    k = int(last) if isinstance(parent, list) else last
                    keep_nl = last in ("description", "profile")
                    parent[k] = tl if keep_nl else tl.replace("\n", " ")
                out.applied.append((key, current[key], tl))
            except (KeyError, IndexError, TypeError, ValueError):
                out.skipped.append((key, "lokasi tidak ditemukan di file (file berubah?)"))
        for lst, mods in blocks.values():
            for i, kind, tl in sorted(mods, key=lambda m: -m[0]):
                body = 401 if kind == "dialogue" else 405
                j = i + 1
                while j < len(lst) and isinstance(lst[j], dict) and lst[j].get("code") == body:
                    j += 1
                head = lst[i]
                indent = head.get("indent", 0)
                lines = tl.split("\n")
                boxes = [lines]
                if kind == "dialogue" and max_lines > 0 and len(lines) > max_lines:
                    boxes = [lines[k:k + max_lines] for k in range(0, len(lines), max_lines)]
                new = []
                for b, box in enumerate(boxes):
                    new.append(head if b == 0 else copy.deepcopy(head))
                    new.extend({"code": body, "indent": indent, "parameters": [ln]} for ln in box)
                lst[i:j] = new
        out.text = dumps_like(data, text) if out.applied else text
        return out


def dumps_like(data, original: str) -> str:
    """Tulis JSON dengan tata letak seperti file aslinya.

    Editor RPG Maker MV/MZ menulis: satu baris per elemen tingkat atas, dan untuk peta satu baris per event.
    File yang aslinya satu baris tetap satu baris.
    """
    c = lambda v: json.dumps(v, ensure_ascii=False, separators=(",", ":"))
    head = original.lstrip("\ufeff")[:2]
    nl = "\r\n" if "\r\n" in original[:4096] else "\n"
    if head not in ("[" + nl[0], "{" + nl[0]):
        return c(data)
    if isinstance(data, list):
        return "[" + nl + ("," + nl).join(c(v) for v in data) + nl + "]"
    parts = []
    for k, v in data.items():
        if k == "events" and isinstance(v, list):
            parts.append(c(k) + ":[" + nl + ("," + nl).join(c(e) for e in v) + nl + "]")
        else:
            parts.append(c(k) + ":" + c(v))
    return "{" + nl + ("," + nl).join(parts) + nl + "}"
