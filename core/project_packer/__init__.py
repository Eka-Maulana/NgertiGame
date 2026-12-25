"""Pengemas proyek game MILIKMU SENDIRI menjadi arsip/build siap distribusi.

    from core.project_packer import pack, build_manifest
    man = build_manifest("ProyekSaya")              # lihat daftar file dulu
    man = pack("ProyekSaya", "dist/ProyekSaya.zip", {"generate_key": False})

Engine yang didukung:
- RPG Maker MV/MZ: aset img/ dan audio/ (.png/.ogg/.m4a) dienkripsi dengan encryptionKey dari System.json
  proyek itu sendiri (MV -> .rpgmvp/.rpgmvo/.rpgmvm, MZ -> .png_/.ogg_/.m4a_ kecuali encrypted_ext_style diatur),
  penanda hasEncryptedImages/hasEncryptedAudio diperbarui di System.json hasil kemas. Proyek sumber tidak diubah.
- Godot: godotpcktool (yang kamu sediakan) membuat .pck, atau penulis bawaan membuat .pck polos; key enkripsi
  opsional hanya dari konfigurasi proyekmu.
- APK milikmu (folder APK yang dibongkar): ditulis ulang rata zipalign lalu ditandatangani keystore lokalmu
  (apksig bawaan aplikasi di Android, apksigner di PC/Termux). finalize_apk() melakukan hal yang sama untuk file .apk.
- Loose: zip polos.

Modul ini hanya mengemas. Tidak ada fungsi membaca, membuka, atau mendekripsi arsip pihak ketiga."""
from __future__ import annotations

import os

from .manifest import (ENGINE_APK, ENGINE_GODOT, ENGINE_LOOSE, ENGINE_MV, ENGINE_MZ, ENGINES, Manifest,
                       ManifestFile, PackError, build_manifest, detect_engine)
from .options import PackOptions
from .archive import OutputWriter
from .rpgmaker import pack_rpgmaker
from .godot import pack_godot
from .apk_finalize import SignConfig, build_apk_from_dir, check_alignment, finalize_apk, sign_config_from, _tutup_apk

__all__ = ["pack", "build_manifest", "detect_engine", "finalize_apk", "check_alignment", "Manifest", "ManifestFile",
           "PackOptions", "PackError", "SignConfig",
           "ENGINE_MV", "ENGINE_MZ", "ENGINE_GODOT", "ENGINE_APK", "ENGINE_LOOSE", "ENGINES"]


def _di_dalam(anak: str, induk: str) -> bool:
    anak, induk = os.path.realpath(anak), os.path.realpath(induk)
    return anak == induk or anak.startswith(induk.rstrip(os.sep) + os.sep)


def pack(project_dir: str, out_path: str, options=None) -> Manifest:
    """Kemas project_dir ke out_path. options: PackOptions, dict, atau None. Mengembalikan Manifest
    (daftar file sumber + ringkasan hasil di manifest.summary)."""
    opt = PackOptions.from_any(options)
    project_dir = os.path.abspath(project_dir)
    out_path = os.path.abspath(out_path)
    if _di_dalam(out_path, project_dir):
        raise PackError("Keluaran tidak boleh berada di dalam folder proyek: %s" % out_path)
    exclude = list(opt.exclude or ())
    if opt.encryption_key_file:  # file key di dalam proyek tidak boleh ikut terkemas
        kf = opt.encryption_key_file
        kf = kf if os.path.isabs(kf) else os.path.join(project_dir, kf)
        if _di_dalam(kf, project_dir):
            exclude.append(os.path.relpath(os.path.realpath(kf), os.path.realpath(project_dir)).replace(os.sep, "/"))
    man = build_manifest(project_dir, engine=opt.engine, exclude=exclude, include_hidden=opt.include_hidden)
    if not man.files:
        raise PackError("Tidak ada file untuk dikemas di %s" % project_dir)

    if man.engine == ENGINE_GODOT:
        man.summary = pack_godot(man, out_path, opt)
    elif man.engine == ENGINE_APK:
        man.summary = _pack_apk(man, out_path, opt)
    else:
        w = OutputWriter(out_path, opt.output_format, opt.root_folder, opt.compression_level)
        try:
            if man.engine in (ENGINE_MV, ENGINE_MZ):
                man.summary = pack_rpgmaker(man, w, opt)
            else:
                for f in man.files:
                    w.add_file(f.path, os.path.join(project_dir, *f.path.split("/")))
                man.summary = {}
            w.close()
        except BaseException:
            w.abort()
            raise
    man.output_path = out_path
    man.summary.update({"engine": man.engine, "files": len(man.files), "output_format":
                        {ENGINE_GODOT: "pck", ENGINE_APK: "apk"}.get(man.engine, opt.output_format)})
    return man


def _pack_apk(man: Manifest, out_path: str, opt) -> dict:
    """Folder APK milikmu yang sudah dibongkar -> APK rapi (zipalign) dan bertanda tangan keystore lokalmu."""
    import tempfile
    cfg = sign_config_from(opt)
    if cfg is None and opt.require_signature:
        raise PackError("Isi keystore (dan key_alias, sandi) untuk menandatangani APK")
    induk = os.path.dirname(out_path) or "."
    os.makedirs(induk, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".pack_", suffix=".apk", dir=induk)
    os.close(fd)
    try:
        n = build_apk_from_dir([(f.path, os.path.join(man.project_dir, *f.path.split("/"))) for f in man.files], tmp)
        return _tutup_apk(tmp, out_path, cfg, n)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)
