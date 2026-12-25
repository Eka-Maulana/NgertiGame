"""GameMaker: data.win / game.unx / game.droid / game.ios — chunk FORM, GEN8, STRG (data polos).

Parser sendiri (tanpa UndertaleModTool). Hanya membaca: daftar string dan info game.
Data yang tidak diawali 'FORM' padahal bernama data GameMaker dianggap dikemas/terenkripsi:
ENCRYPTED_UNSUPPORTED. Game YYC menyimpan teks di kode mesin, jadi STRG-nya bisa sedikit.
"""
from __future__ import annotations

import csv
import json
import os
import re
import struct

from ..models import Status
from .base import IntegrationResult, ToolIntegration

DATA_NAMES = ("data.win", "game.unx", "game.droid", "game.ios", "data.unx")
_JP = re.compile(r"[\u3040-\u30ff\u4e00-\u9fff]")
_IDENT = re.compile(r"^[A-Za-z_][\w.]*$")


def chunks(b: bytes) -> tuple[dict[str, tuple[int, int]], list[str]]:
    if b[:4] != b"FORM":
        raise ValueError("bukan data GameMaker (FORM)")
    end = min(8 + struct.unpack_from("<I", b, 4)[0], len(b))
    p, out, order = 8, {}, []
    while p + 8 <= end:
        name = b[p:p + 4].decode("latin-1")
        n = struct.unpack_from("<I", b, p + 4)[0]
        if p + 8 + n > len(b):
            raise ValueError(f"chunk {name} terpotong")
        out[name] = (p + 8, n)
        order.append(name)
        p += 8 + n
    return out, order


def _cstr_at(b: bytes, ptr: int) -> str:
    if not 0 < ptr < len(b):
        return ""
    z = b.find(b"\0", ptr)
    return b[ptr:z if z >= 0 else len(b)].decode("utf-8", "replace")


def gen8_info(b: bytes, ch: dict) -> dict:
    if "GEN8" not in ch:
        return {}
    a, n = ch["GEN8"]
    if n < 0x2C:
        return {}
    debug, bytecode = b[a], b[a + 1]
    filename_ptr, = struct.unpack_from("<I", b, a + 4)
    game_id, = struct.unpack_from("<I", b, a + 20)
    name_ptr, = struct.unpack_from("<I", b, a + 40)
    info = {"bytecode_version": bytecode, "debugger_disabled": bool(debug), "game_id": game_id,
            "filename": _cstr_at(b, filename_ptr), "name": _cstr_at(b, name_ptr)}
    if n >= 0x3C:
        info["version"] = list(struct.unpack_from("<4I", b, a + 44))
    return info


def strings(b: bytes, ch: dict) -> list[tuple[int, str]]:
    if "STRG" not in ch:
        return []
    a, _ = ch["STRG"]
    count = struct.unpack_from("<I", b, a)[0]
    out = []
    for i in range(count):
        ptr = struct.unpack_from("<I", b, a + 4 + 4 * i)[0]
        if ptr + 4 > len(b):
            continue
        ln = struct.unpack_from("<I", b, ptr)[0]
        raw = b[ptr + 4:ptr + 4 + ln]
        try:
            out.append((i, raw.decode("utf-8")))
        except UnicodeDecodeError:
            continue
    return out


def textual(t: str) -> bool:
    s = t.strip()
    if len(s) < 2 or "\0" in t:
        return False
    if _JP.search(s):
        return not re.search(r"[/\\]\S*\.\w{2,4}$", s)
    if _IDENT.fullmatch(s) or not re.search(r"[A-Za-z]{2}", s):
        return False
    if re.search(r"[;{}=]|\)\s*\(|^\s*(var|if|return|function|uniform|attribute|varying)\b", s):
        return False
    return bool(re.search(r"\s|[.!?…,:]$", s))


class GameMakerIntegration(ToolIntegration):
    name = "gamemaker"
    defaults = {"only_text": True, "format": "jsonl"}

    def can_handle(self, path):
        if os.path.basename(path).lower() in DATA_NAMES:
            return True
        try:
            with open(path, "rb") as f:
                return f.read(4) == b"FORM" and path.lower().endswith((".win", ".unx", ".droid", ".ios"))
        except OSError:
            return False

    def _load(self, path):
        with open(path, "rb") as f:
            b = f.read()
        if b[:4] != b"FORM":
            return b, None, IntegrationResult(Status.ENCRYPTED_UNSUPPORTED, self.name,
                                              message="data GameMaker tidak diawali FORM (dikemas/terenkripsi); "
                                                      "tidak diproses")
        try:
            ch, _ = chunks(b)
        except (ValueError, struct.error) as e:
            return b, None, IntegrationResult(Status.CORRUPT, self.name, message=str(e))
        return b, ch, None

    def list(self, path):
        b, ch, err = self._load(path)
        if err:
            return err
        items = [{"index": i, "text": t} for i, t in strings(b, ch) if not self.config["only_text"] or textual(t)]
        res = IntegrationResult(Status.OK, self.name, items)
        res.message = json.dumps(gen8_info(b, ch), ensure_ascii=False)
        return res

    def extract(self, path, out_dir):
        lst = self.list(path)
        if not lst.ok:
            return lst
        os.makedirs(out_dir, exist_ok=True)
        if self.config["format"] == "csv":
            dst = os.path.join(out_dir, "strings.csv")
            with open(dst, "w", encoding="utf-8-sig", newline="") as f:
                w = csv.writer(f)
                w.writerow(["index", "text"])
                for it in lst.items:
                    w.writerow([it["index"], it["text"]])
        else:
            dst = os.path.join(out_dir, "strings.jsonl")
            with open(dst, "w", encoding="utf-8", newline="\n") as f:
                for it in lst.items:
                    f.write(json.dumps({"id": f"STRG#{it['index']}", **it}, ensure_ascii=False) + "\n")
        info = os.path.join(out_dir, "gen8.json")
        with open(info, "w", encoding="utf-8") as f:
            f.write(lst.message)
        return IntegrationResult(Status.OK, self.name, lst.items, [dst, info])
