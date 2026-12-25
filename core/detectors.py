"""Deteksi sumber teks polos dan arsip polos di folder game."""
from __future__ import annotations

import os

from . import archive_plain
from .encoding import read_text
from .formats import EXTRACTORS
from .formats.base import rel_path, walk_files
from .models import ArchiveSource, Project, TextSource
from .text_clean import load_rules

ENGINE_PRIORITY = ("rpgmz", "rpgmv", "renpy", "tyrano", "kirikiri", "twine", "godot", "unity", "unreal", "gamemaker")


def infer_engine(game_dir: str) -> str:
    """Engine dari penanda di folder (untuk file netral seperti .csv/.json yang tidak punya engine sendiri)."""
    names = set()
    for d, dirs, files in os.walk(game_dir):
        depth = os.path.relpath(d, game_dir).count(os.sep)
        names.update(x.lower() for x in files + dirs)
        if depth >= 2:
            dirs[:] = []
    if "project.godot" in names or any(n.endswith(".pck") for n in names):
        return "godot"
    if "globalgamemanagers" in names or "projectsettings" in names or any(n.endswith("_data") for n in names) \
            or "unityplayer.dll" in names:
        return "unity"
    if any(n.endswith(".uproject") for n in names) or "paks" in names or any(n.endswith(".pak") for n in names):
        return "unreal"
    if names & {"data.win", "game.unx", "game.droid", "game.ios"}:
        return "gamemaker"
    return "generic"


def detect_text_sources(game_dir: str, options: dict | None = None) -> list[TextSource]:
    """Semua file teks polos di game_dir, masing-masing dengan format, engine dan encoding-nya.

    options (opsional) disalin ke TextSource.meta, mis. {"csv_source_column": "ja", "max_lines_per_box": 4,
    "json_keys": "dialog|text", "encoding": "cp932"}.
    """
    game_dir = os.path.abspath(game_dir)
    claimed: set[str] = set()
    sources: list[TextSource] = []
    guessed = None
    for ex in EXTRACTORS:
        for src in ex.detect(game_dir, claimed):
            src.meta.update(options or {})
            if src.engine == "generic":
                if guessed is None:
                    guessed = infer_engine(game_dir)
                src.engine = guessed
            try:
                dec = read_text(src.path, (options or {}).get("encoding"))
                src.encoding, src.newline = dec.encoding, dec.newline
                if dec.confidence < 0.5:
                    src.meta["encoding_uncertain"] = True
            except OSError:
                continue
            sources.append(src)
    # source_priority: tabel lokalisasi resmi (po/csv) didahulukan dari pemindaian bebas (json/ini)
    prio = load_rules("default").source_priority
    rank = {f: i for i, f in enumerate(prio)}
    sources.sort(key=lambda s: rank.get(s.format, len(rank)))
    tables = {s.rel.rsplit("/", 1)[0] for s in sources if s.format in ("po", "csv")}
    for s in sources:
        if s.format in ("json", "ini") and s.rel.rsplit("/", 1)[0] in tables:
            s.meta["secondary"] = True          # di folder yang sama ada tabel lokalisasi resmi
    return sources


def detect_archives(game_dir: str) -> list[ArchiveSource]:
    game_dir = os.path.abspath(game_dir)
    out = []
    for p in walk_files(game_dir, max_depth=6):
        ad = archive_plain.get_adapter(p)
        if ad is not None:
            out.append(ArchiveSource(game_dir, rel_path(game_dir, p), ad.name))
    return out


def detect_project(game_dir: str, options: dict | None = None) -> Project:
    """Deteksi lengkap: engine, sumber teks polos, arsip polos, dan catatan untuk pengguna."""
    sources = detect_text_sources(game_dir, options)
    archives = detect_archives(game_dir)
    if not (options or {}).get("include_secondary"):
        dropped = [s.rel for s in sources if s.meta.get("secondary")]
        sources = [s for s in sources if not s.meta.get("secondary")]
    else:
        dropped = []
    engines = {s.engine for s in sources}
    engine = next((e for e in ENGINE_PRIORITY if e in engines), "generic" if sources else "unknown")
    proj = Project(os.path.abspath(game_dir), engine, sources, archives)
    has_rpyc = any(p.lower().endswith(".rpyc") for p in walk_files(game_dir, max_depth=6))
    if has_rpyc and not any(s.format == "renpy" for s in sources):
        proj.notes.append("Game Ren'Py hanya berisi .rpyc (tanpa .rpy). File .rpyc tidak diubah; ekstrak .rpa "
                          "dulu bila skrip .rpy ada di dalamnya.")
    if dropped:
        proj.notes.append(f"{len(dropped)} file JSON/INI dilewati karena ada tabel lokalisasi resmi di folder yang "
                          "sama (opsi include_secondary untuk tetap mengambilnya).")
    if archives:
        proj.notes.append(f"{len(archives)} arsip ditemukan; buka dulu dengan archive_plain bila teksnya di dalam arsip.")
    for s in sources:
        if s.meta.get("encoding_uncertain"):
            proj.notes.append(f"Encoding {s.rel} kurang pasti ({s.encoding}); cek pratinjau encoding.")
    return proj
