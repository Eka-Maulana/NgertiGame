"""Ruang kerja: NgertiGame/_game/<id>/ untuk input folder, .apk, .xapk, .apks.

Di HP, akar NgertiGame = folder yang dipilih pengguna di aplikasi (izin "Akses semua file",
MANAGE_EXTERNAL_STORAGE); aplikasi mengirimnya ke Python lewat env PENERJEMAH_ROOT.
Di PC/Termux: env NGERTIGAME_ROOT, atau folder kerja saat ini.
"""
from __future__ import annotations

import hashlib
import os
import re
import shutil

from . import archive_plain
from .models import Result, Status

APK_EXT = (".apk",)
BUNDLE_EXT = (".xapk", ".apks", ".apkm")


def work_root() -> str:
    return os.path.abspath(os.environ.get("NGERTIGAME_ROOT") or os.environ.get("PENERJEMAH_ROOT") or os.getcwd())


def game_id(path: str) -> str:
    base = os.path.splitext(os.path.basename(os.path.normpath(path)))[0] or "game"
    base = re.sub(r"[^\w.-]+", "_", base, flags=re.UNICODE)[:48].strip("._") or "game"
    try:
        st = os.stat(path)
        sig = f"{os.path.abspath(path)}|{st.st_size}|{int(st.st_mtime)}"
    except OSError:
        sig = os.path.abspath(path)
    return f"{base}-{hashlib.sha1(sig.encode('utf-8')).hexdigest()[:8]}"


def game_work_dir(path: str, root: str | None = None) -> str:
    return os.path.join(root or work_root(), "_game", game_id(path))


def prepare_input(path: str, root: str | None = None, refresh: bool = False) -> Result:
    """Siapkan input agar bisa dideteksi.

    - folder game (mis. disalin dari PC): dipakai langsung, tidak disalin
    - .apk: diekstrak ke _game/<id>/
    - .xapk/.apks/.apkm: diekstrak, lalu base.apk (atau APK terbesar) diekstrak ke _game/<id>/; OBB ikut disalin
    -> Result(data={"game_dir", "work_dir", "kind"})
    """
    path = os.path.abspath(path)
    if os.path.isdir(path):
        return Result(Status.OK, "", {"game_dir": path, "work_dir": path, "kind": "folder"})
    if not os.path.isfile(path):
        return Result(Status.ERROR, f"tidak ditemukan: {path}")
    low = path.lower()
    work = game_work_dir(path, root)
    done_flag = os.path.join(work, ".siap")
    if os.path.exists(done_flag) and not refresh:
        return Result(Status.OK, "memakai hasil ekstrak sebelumnya", {"game_dir": work, "work_dir": work,
                                                                       "kind": "apk"})
    if os.path.exists(work):
        shutil.rmtree(work)
    if low.endswith(APK_EXT):
        res = archive_plain.ZipAdapter().extract(path, work)
        if not res.ok:
            return Result(res.status, res.message)
    elif low.endswith(BUNDLE_EXT):
        tmp = work + ".paket"
        shutil.rmtree(tmp, ignore_errors=True)
        res = archive_plain.ZipAdapter().extract(path, tmp)
        if not res.ok:
            shutil.rmtree(tmp, ignore_errors=True)
            return Result(res.status, res.message)
        apks = [f for f in res.files if f.lower().endswith(".apk")]
        if not apks:
            shutil.rmtree(tmp, ignore_errors=True)
            return Result(Status.UNSUPPORTED_FORMAT, "paket tidak berisi APK")
        base = next((a for a in apks if os.path.basename(a).lower() in ("base.apk", "base-master.apk")), None)
        if base is None:
            base = max(apks, key=lambda a: os.path.getsize(os.path.join(tmp, *a.split("/"))))
        res = archive_plain.ZipAdapter().extract(os.path.join(tmp, *base.split("/")), work)
        if not res.ok:
            shutil.rmtree(tmp, ignore_errors=True)
            return Result(res.status, res.message)
        # split APK aset (mis. install-time asset pack) ikut diekstrak ke folder yang sama tanpa menimpa
        for a in apks:
            if a == base:
                continue
            sub = archive_plain.ZipAdapter().list_entries(os.path.join(tmp, *a.split("/")))
            if sub.ok and any(e.name.startswith("assets/") for e in sub.entries):
                names = [e.name for e in sub.entries if e.name.startswith("assets/")
                         and not os.path.exists(os.path.join(work, *e.name.split("/")))]
                archive_plain.ZipAdapter().extract(os.path.join(tmp, *a.split("/")), work, names)
        for rel in [f for f in _walk_rel(tmp) if f.lower().endswith(".obb")]:
            dst = os.path.join(work, "obb", os.path.basename(rel))
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.move(os.path.join(tmp, *rel.split("/")), dst)
        shutil.rmtree(tmp, ignore_errors=True)
    else:
        return Result(Status.UNSUPPORTED_FORMAT, "input harus folder, .apk, .xapk atau .apks")
    with open(done_flag, "w", encoding="utf-8") as f:
        f.write(path)
    return Result(Status.OK, "", {"game_dir": work, "work_dir": work, "kind": "apk"})


def _walk_rel(root: str):
    for d, _dirs, files in os.walk(root):
        for f in files:
            yield os.path.relpath(os.path.join(d, f), root).replace(os.sep, "/")
