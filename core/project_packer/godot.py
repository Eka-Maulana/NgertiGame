"""Pengemas Godot: menyalin file proyek (sesuai manifest) ke folder sementara lalu memanggil godotpcktool
untuk membuat .pck. Key enkripsi opsional adalah key milik proyekmu sendiri. Modul ini tidak membaca
atau membuka .pck pihak ketiga."""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile

from .manifest import Manifest, PackError
from .pck_writer import write_pck


def validate_godot_key(key: str) -> str:
    key = (key or "").strip()
    if not re.fullmatch(r"[0-9a-fA-F]{64}", key):
        raise PackError("encryption_key Godot harus 64 karakter heksadesimal (256 bit), "
                        "sama seperti key enkripsi di pengaturan export proyekmu")
    return key.lower()


def resolve_godot_key(opt, project_dir: str) -> str | None:
    """Key hanya dari konfigurasi proyekmu: nilai langsung, atau file config (relatif ke folder proyek)."""
    if opt.encryption_key:
        return validate_godot_key(opt.encryption_key)
    if opt.encryption_key_file:
        p = opt.encryption_key_file
        if not os.path.isabs(p):
            p = os.path.join(project_dir, p)
        try:
            with open(p, encoding="utf-8") as f:
                return validate_godot_key(f.read())
        except OSError as e:
            raise PackError("File key tidak bisa dibaca: %s (%s)" % (p, e.strerror))
    return None


def _cari_alat(nama: str) -> str:
    p = shutil.which(nama) if not os.path.sep in nama else (nama if os.path.isfile(nama) else None)
    if not p:
        raise PackError("godotpcktool tidak ditemukan (%s). Pasang godotpcktool dan isi path-nya di pilihan "
                        "'godotpcktool'." % nama)
    return p


def _dukung_flag(alat: str, flag: str, timeout: float) -> bool:
    try:
        r = subprocess.run([alat, "--help"], capture_output=True, text=True, errors="replace", timeout=timeout)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return flag in (r.stdout or "") + (r.stderr or "")


def _alat_ada(nama: str):
    try:
        return _cari_alat(nama)
    except PackError:
        return None


def pack_godot(man: Manifest, out_path: str, opt) -> dict:
    if opt.godot_writer not in ("auto", "tool", "builtin"):
        raise PackError("godot_writer harus 'auto', 'tool' atau 'builtin'")
    versi = opt.godot_version or man.godot_version
    key = resolve_godot_key(opt, man.project_dir)
    alat = None if opt.godot_writer == "builtin" else _alat_ada(opt.godotpcktool)
    if alat is None:
        if key:
            raise PackError("Enkripsi .pck butuh godotpcktool (%s tidak ditemukan); penulis bawaan hanya membuat "
                            ".pck polos." % opt.godotpcktool)
        if opt.godot_writer == "tool":
            _cari_alat(opt.godotpcktool)  # galat dengan pesan lengkap
        if not versi:
            raise PackError("Versi Godot tidak terbaca dari project.godot; isi godot_version, mis. \"4.2.0\"")
        try:
            n = write_pck(out_path, [(f.path, os.path.join(man.project_dir, *f.path.split("/")))
                                     for f in man.files], versi)
        except ValueError as e:
            raise PackError(str(e))
        return {"godot_version": versi, "encrypted": False, "writer": "builtin", "pck_files": n}
    if key and not _dukung_flag(alat, opt.godot_key_flag, min(opt.tool_timeout, 30)):
        raise PackError("godotpcktool ini tidak menyebut argumen %s di --help, jadi .pck tidak bisa dienkripsi. "
                        "Pakai versi godotpcktool yang mendukung enkripsi, atau isi godot_key_flag sesuai "
                        "versi yang kamu pakai." % opt.godot_key_flag)
    out_path = os.path.abspath(out_path)
    induk = os.path.dirname(out_path) or "."
    os.makedirs(induk, exist_ok=True)
    panggung = tempfile.mkdtemp(prefix=".pck_isi_", dir=induk)
    fd, sementara = tempfile.mkstemp(prefix=".pack_", suffix=".pck", dir=induk)
    os.close(fd)
    os.remove(sementara)  # godotpcktool membuat file baru; "add" ke file lama akan menambah isinya
    try:
        for f in man.files:
            tujuan = os.path.join(panggung, *f.path.split("/"))
            os.makedirs(os.path.dirname(tujuan), exist_ok=True)
            shutil.copy2(os.path.join(man.project_dir, *f.path.split("/")), tujuan)
        args = [alat, "--pack", sementara, "--action", "add",
                "--remove-prefix", panggung + os.sep, "--file", panggung]
        if versi:
            args += ["--set-godot-version", versi]
        if key:
            args += [opt.godot_key_flag, key]
        try:
            r = subprocess.run(args, capture_output=True, text=True, errors="replace", timeout=opt.tool_timeout)
        except subprocess.TimeoutExpired:
            raise PackError("godotpcktool tidak selesai dalam %s detik" % opt.tool_timeout)
        log = ((r.stdout or "") + (r.stderr or "")).strip()
        if key:
            log = log.replace(key, "<key>")
        if r.returncode != 0 or not os.path.isfile(sementara):
            raise PackError("godotpcktool gagal (kode %s): %s" % (r.returncode, log[-2000:]))
        os.replace(sementara, out_path)
        return {"godot_version": versi, "encrypted": bool(key), "writer": "godotpcktool", "tool_log": log[-4000:]}
    finally:
        shutil.rmtree(panggung, ignore_errors=True)
        if os.path.exists(sementara):
            os.remove(sementara)
