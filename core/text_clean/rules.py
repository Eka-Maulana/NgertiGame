"""Muat aturan per engine: bawaan (default_rules.py) ditimpa file pengguna <akar>/rules/<engine>.toml."""
from __future__ import annotations

import os
import re
from dataclasses import dataclass, field

try:
    import tomllib
except ModuleNotFoundError:  # pragma: no cover - Python < 3.11
    tomllib = None  # type: ignore[assignment]

from ..workspace import work_root
from .default_rules import COMMON, RULES

ENGINE_ALIAS = {"rpgmz": "rpgmv", "kirikiri": "kirikiri", "tyrano": "tyrano", "generic": "default"}


@dataclass
class EngineRules:
    engine: str
    min_confidence: float = 0.5
    source_priority: list[str] = field(default_factory=list)
    field_whitelist: list[str] = field(default_factory=list)
    field_blacklist: list[str] = field(default_factory=list)
    protect: tuple[str, ...] = ()
    strip: list[re.Pattern] = field(default_factory=list)
    reject: list[re.Pattern] = field(default_factory=list)
    origin: list[str] = field(default_factory=list)          # dari mana aturan dimuat (untuk ditampilkan)


def _parse(text: str) -> dict:
    if not text.strip():
        return {}
    if tomllib is None:
        raise RuntimeError("tomllib tidak tersedia (perlu Python 3.11+)")
    return tomllib.loads(text)


def user_rules_dir(root: str | None = None) -> str:
    return os.path.join(root or work_root(), "rules")


_CACHE: dict[tuple[str, str], tuple[float, EngineRules]] = {}


def load_rules(engine: str, root: str | None = None) -> EngineRules:
    eng = ENGINE_ALIAS.get(engine, engine) or "default"
    udir = user_rules_dir(root)
    upath = os.path.join(udir, f"{eng}.toml")
    mtime = os.path.getmtime(upath) if os.path.exists(upath) else 0.0
    ck = (eng, udir)
    if ck in _CACHE and _CACHE[ck][0] == mtime:
        return _CACHE[ck][1]
    data = _parse(COMMON)
    origin = ["bawaan"]
    eng_data = _parse(RULES.get(eng, ""))
    _merge(data, eng_data)
    if eng in RULES and RULES[eng]:
        origin.append(f"bawaan:{eng}")
    if mtime:
        with open(upath, "rb") as f:
            _merge(data, tomllib.load(f) if tomllib else {})
        origin.append(upath)
    r = EngineRules(
        engine=eng,
        min_confidence=float(data.get("min_confidence", 0.5)),
        source_priority=list(data.get("source_priority", [])),
        field_whitelist=[str(x) for x in data.get("field_whitelist", [])],
        field_blacklist=[str(x) for x in data.get("field_blacklist", [])],
        protect=tuple(data.get("protect", [])),
        strip=[re.compile(p) for p in data.get("strip", [])],
        reject=[re.compile(p) for p in data.get("reject", [])],
        origin=origin,
    )
    for p in r.protect:
        re.compile(p)                 # pola rusak -> error jelas saat dimuat, bukan di tengah ekstraksi
    _CACHE[ck] = (mtime, r)
    return r


def _merge(base: dict, over: dict) -> None:
    """Daftar 'protect/strip/reject/field_blacklist' digabung; nilai lain ditimpa."""
    for k, v in over.items():
        if k in ("protect", "strip", "reject", "field_blacklist") and isinstance(v, list):
            base[k] = list(base.get(k, [])) + [x for x in v if x not in base.get(k, [])]
        elif k.endswith("_replace") and isinstance(v, list):           # field_blacklist_replace = [...] mengganti total
            base[k[:-8]] = v
        else:
            base[k] = v


def export_rules(dest_dir: str | None = None, overwrite: bool = False) -> list[str]:
    """Tulis templat aturan bawaan ke <akar>/rules/*.toml agar bisa diubah pengguna. -> path yang ditulis."""
    d = dest_dir or user_rules_dir()
    os.makedirs(d, exist_ok=True)
    out = []
    for eng, txt in RULES.items():
        p = os.path.join(d, f"{eng}.toml")
        if os.path.exists(p) and not overwrite:
            continue
        with open(p, "w", encoding="utf-8") as f:
            f.write(f"# Aturan NgertiGame untuk {eng}. Isi di sini ditambahkan ke aturan bawaan.\n")
            f.write("# Daftar protect/strip/reject/field_blacklist DIGABUNG; kunci lain MENGGANTI nilai bawaan.\n")
            f.write(txt.strip() + "\n" if txt.strip() else "# (belum ada aturan khusus)\n")
        out.append(p)
    return out
