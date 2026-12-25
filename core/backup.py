"""Cadangan: <akar game>/.backup/<timestamp>/<rel> + manifest.json per sesi penerapan.

Salinan paling awal sebuah file (sesi tertua yang memuatnya) = isi ASLI game. Ekstraksi dan penerapan
memakai salinan asli itu sebagai dasar, jadi menerapkan ulang (mis. setelah terjemahan bertambah) selalu
dimulai dari teks asli, kunci segmen tetap sama, dan tidak ada terjemahan yang tertumpuk dua kali.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import time
from dataclasses import dataclass, field

from .models import TextSource

BACKUP_DIRNAME = ".backup"


def backup_root_for(source: TextSource, backup_root: str | None = None) -> str:
    return backup_root or source.meta.get("backup_root") or os.path.join(source.root, BACKUP_DIRNAME)


def pristine_path(source: TextSource, backup_root: str | None = None) -> str | None:
    """Salinan asli file ini (dari sesi cadangan tertua), atau None bila belum pernah dicadangkan."""
    root = backup_root_for(source, backup_root)
    if not os.path.isdir(root):
        return None
    for stamp in sorted(os.listdir(root)):
        p = os.path.join(root, stamp, *source.rel.split("/"))
        if os.path.isfile(p):
            return p
    return None


@dataclass
class BackupSession:
    """Satu folder .backup/<timestamp>/ untuk satu kali penerapan (bisa banyak file)."""

    game_root: str
    backup_root: str | None = None
    stamp: str = field(default_factory=lambda: time.strftime("%Y%m%d-%H%M%S") + f"-{int(time.time() * 1000) % 1000:03d}")
    files: list[dict] = field(default_factory=list)

    @property
    def dir(self) -> str:
        return os.path.join(self.backup_root or os.path.join(self.game_root, BACKUP_DIRNAME), self.stamp)

    def save(self, source: TextSource) -> str:
        dst = os.path.join(self.dir, *source.rel.split("/"))
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        if not os.path.exists(dst):                 # salinan pertama di sesi ini = isi asli
            shutil.copy2(source.path, dst)
            with open(dst, "rb") as f:
                digest = hashlib.sha256(f.read()).hexdigest()
            self.files.append({"rel": source.rel, "sha256": digest, "size": os.path.getsize(dst)})
            self._manifest()
        return dst

    def _manifest(self) -> None:
        with open(os.path.join(self.dir, "manifest.json"), "w", encoding="utf-8") as f:
            json.dump({"game_root": os.path.abspath(self.game_root), "created": self.stamp, "files": self.files},
                      f, ensure_ascii=False, indent=1)


def restore_backup(backup_dir: str, game_root: str | None = None) -> list[str]:
    """Kembalikan semua file dari satu folder .backup/<timestamp>/. -> daftar rel yang dipulihkan."""
    with open(os.path.join(backup_dir, "manifest.json"), encoding="utf-8") as f:
        man = json.load(f)
    root = game_root or man["game_root"]
    done = []
    for ent in man["files"]:
        src = os.path.join(backup_dir, *ent["rel"].split("/"))
        with open(src, "rb") as f:
            if hashlib.sha256(f.read()).hexdigest() != ent["sha256"]:
                raise ValueError(f"cadangan {ent['rel']} rusak (sha256 tidak cocok)")
        dst = os.path.join(root, *ent["rel"].split("/"))
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        _atomic_copy(src, dst)
        done.append(ent["rel"])
    return done


def _atomic_copy(src: str, dst: str) -> None:
    tmp = dst + ".ngerti-tmp"
    shutil.copy2(src, tmp)
    os.replace(tmp, dst)
