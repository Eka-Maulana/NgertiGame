"""Deteksi jenis proyek dan daftar file yang akan dikemas (Manifest)."""
from __future__ import annotations

import fnmatch
import hashlib
import json
import os
import re
from dataclasses import dataclass, field, asdict

ENGINE_MV = "rpgmaker_mv"
ENGINE_MZ = "rpgmaker_mz"
ENGINE_GODOT = "godot"
ENGINE_APK = "apk"
ENGINE_LOOSE = "loose"
ENGINES = (ENGINE_MV, ENGINE_MZ, ENGINE_GODOT, ENGINE_APK, ENGINE_LOOSE)

# Aset RPG Maker yang dienkripsi saat dikemas -> (jenis, ekstensi MV, ekstensi MZ)
RPGM_ENKRIP = {
    ".png": ("image", ".rpgmvp", ".png_"),
    ".ogg": ("audio", ".rpgmvo", ".ogg_"),
    ".m4a": ("audio", ".rpgmvm", ".m4a_"),
}
# File/folder kerja editor dan alat yang tidak ikut ke arsip distribusi
ABAIKAN_UMUM = (".git", ".git/*", ".svn", ".svn/*", ".hg", ".hg/*", ".DS_Store", "*/.DS_Store", "Thumbs.db",
                "*/Thumbs.db", "__pycache__", "*/__pycache__", "*/__pycache__/*", "__pycache__/*", "*.pyc")
ABAIKAN_RPGM = ("Game.rpgproject", "game.rmmzproject", "*.rpgproject", "*.rmmzproject", "save", "save/*")
ABAIKAN_GODOT = (".godot/editor", ".godot/editor/*", ".godot/shader_cache", ".godot/shader_cache/*",
                 ".import/*.md5", "export_presets.cfg", "*.pck")


class PackError(Exception):
    """Galat saat membuat manifest atau mengemas proyek."""


@dataclass
class ManifestFile:
    path: str            # relatif terhadap folder proyek, pakai '/'
    size: int
    sha256: str
    action: str = "copy"  # "copy" atau "encrypt" (aset RPG Maker yang akan dienkripsi)


@dataclass
class Manifest:
    project_dir: str
    engine: str
    title: str = ""
    files: list = field(default_factory=list)   # list[ManifestFile]
    godot_version: str | None = None
    has_encryption_key: bool = False
    output_path: str | None = None                # diisi oleh pack()
    summary: dict = field(default_factory=dict)   # ringkasan hasil pack()

    @property
    def total_size(self) -> int:
        return sum(f.size for f in self.files)

    def to_dict(self) -> dict:
        d = asdict(self)
        d["total_size"] = self.total_size
        return d

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False, indent=2)


def _baca_json(path):
    with open(path, encoding="utf-8-sig") as f:
        return json.load(f)


def find_system_json(project_dir: str) -> str | None:
    for kand in ("data/System.json", "www/data/System.json"):
        p = os.path.join(project_dir, *kand.split("/"))
        if os.path.isfile(p):
            return p
    return None


def rpgm_root(project_dir: str) -> str:
    """Folder yang berisi data/ (proyek MV kadang memakai subfolder www/)."""
    sysj = find_system_json(project_dir)
    return os.path.dirname(os.path.dirname(sysj)) if sysj else project_dir


def detect_engine(project_dir: str) -> str:
    if not os.path.isdir(project_dir):
        raise PackError("Folder proyek tidak ada: %s" % project_dir)
    if os.path.isfile(os.path.join(project_dir, "project.godot")):
        return ENGINE_GODOT
    if os.path.isfile(os.path.join(project_dir, "AndroidManifest.xml")) and (
            os.path.isfile(os.path.join(project_dir, "classes.dex"))
            or os.path.isfile(os.path.join(project_dir, "resources.arsc"))):
        return ENGINE_APK
    sysj = find_system_json(project_dir)
    if sysj:
        root = os.path.dirname(os.path.dirname(sysj))
        js = os.path.join(root, "js")
        if (os.path.isfile(os.path.join(js, "rmmz_core.js"))
                or any(n.lower().endswith(".rmmzproject") for n in os.listdir(project_dir))):
            return ENGINE_MZ
        if (os.path.isfile(os.path.join(js, "rpg_core.js"))
                or any(n.lower().endswith(".rpgproject") for n in os.listdir(project_dir))):
            return ENGINE_MV
    return ENGINE_LOOSE


def godot_version_hint(project_dir: str) -> str | None:
    """Versi Godot dari project.godot (config/features), mis. "4.2.0"; None bila tidak ketahuan."""
    try:
        with open(os.path.join(project_dir, "project.godot"), encoding="utf-8") as f:
            teks = f.read()
    except OSError:
        return None
    m = re.search(r'config/features\s*=\s*PackedStringArray\(([^)]*)\)', teks)
    if m:
        for v in re.findall(r'"(\d+\.\d+)"', m.group(1)):
            return v + ".0"
    m = re.search(r'^config_version\s*=\s*(\d+)', teks, re.M)
    if m and m.group(1) == "4":
        return "3.5.0"
    return None


def _cocok(rel: str, pola) -> bool:
    return any(fnmatch.fnmatchcase(rel, p) or fnmatch.fnmatchcase(rel.lower(), p.lower()) for p in pola)


def _sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for blok in iter(lambda: f.read(1 << 20), b""):
            h.update(blok)
    return h.hexdigest()


def _daftar_file(base: str, abaikan, include_hidden: bool):
    for akar, dirs, files in os.walk(base):
        rel_akar = os.path.relpath(akar, base).replace(os.sep, "/")
        rel_akar = "" if rel_akar == "." else rel_akar + "/"
        dirs[:] = sorted(d for d in dirs
                         if not _cocok(rel_akar + d, abaikan)
                         and (include_hidden or not d.startswith(".") or (rel_akar + d) == ".godot"))
        for n in sorted(files):
            rel = rel_akar + n
            if _cocok(rel, abaikan) or (not include_hidden and n.startswith(".")):
                continue
            p = os.path.join(akar, n)
            if os.path.islink(p) or not os.path.isfile(p):
                continue  # tautan simbolik tidak diikutkan (bisa menunjuk ke luar proyek)
            yield rel, p


def build_manifest(project_dir: str, engine: str | None = None, exclude=(), include_hidden: bool = False,
                   hash_files: bool = True) -> Manifest:
    """Baca folder proyek milik sendiri dan susun daftar file yang akan dikemas."""
    project_dir = os.path.abspath(project_dir)
    engine = engine or detect_engine(project_dir)
    if engine not in ENGINES:
        raise PackError("Engine tidak dikenal: %s (pilihan: %s)" % (engine, ", ".join(ENGINES)))
    abaikan = list(ABAIKAN_UMUM) + list(exclude or ())
    man = Manifest(project_dir=project_dir, engine=engine, title=os.path.basename(project_dir))
    base = project_dir
    awalan = ""
    if engine in (ENGINE_MV, ENGINE_MZ):
        sysj = find_system_json(project_dir)
        if not sysj:
            raise PackError("data/System.json tidak ditemukan di %s" % project_dir)
        awalan = os.path.relpath(rpgm_root(project_dir), project_dir).replace(os.sep, "/")
        awalan = "" if awalan == "." else awalan + "/"
        abaikan += list(ABAIKAN_RPGM) + [awalan + "save", awalan + "save/*"]
        sys_data = _baca_json(sysj)
        man.title = sys_data.get("gameTitle") or man.title
        man.has_encryption_key = bool(sys_data.get("encryptionKey"))
    elif engine == ENGINE_APK:
        abaikan += ["META-INF/MANIFEST.MF", "META-INF/*.SF", "META-INF/*.RSA", "META-INF/*.DSA", "META-INF/*.EC"]
        include_hidden = True  # isi APK disalin lengkap
    elif engine == ENGINE_GODOT:
        abaikan += list(ABAIKAN_GODOT)
        man.godot_version = godot_version_hint(project_dir)
    for rel, p in _daftar_file(base, abaikan, include_hidden):
        aksi = "copy"
        if engine in (ENGINE_MV, ENGINE_MZ):
            ext = os.path.splitext(rel)[1].lower()
            dalam = rel[len(awalan):] if rel.startswith(awalan) else ""
            if ext in RPGM_ENKRIP and dalam.split("/", 1)[0].lower() in ("img", "audio"):
                aksi = "encrypt"
        man.files.append(ManifestFile(path=rel, size=os.path.getsize(p), sha256=_sha256(p) if hash_files else "",
                                      action=aksi))
    return man
