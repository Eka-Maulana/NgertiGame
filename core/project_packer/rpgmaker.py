"""Pengemas RPG Maker MV/MZ: aset .png/.ogg/.m4a dienkripsi dengan encryptionKey proyekmu sendiri,
seperti fitur Deployment di editor RPG Maker. Modul ini hanya MENGENKRIPSI file sumber milik proyek;
tidak ada fungsi untuk membuka/mendekripsi aset."""
from __future__ import annotations

import json
import os
import re
import secrets

from .manifest import ENGINE_MZ, RPGM_ENKRIP, Manifest, PackError, find_system_json, rpgm_root

# Kepala file aset terenkripsi RPG Maker MV/MZ: "RPGMV" + padding + versi 0.3.1
HEADER = bytes.fromhex("5250474d560000000003010000000000")


def validate_key(key: str) -> bytes:
    if not isinstance(key, str) or not re.fullmatch(r"[0-9a-fA-F]{32}", key.strip()):
        raise PackError("encryptionKey harus 32 karakter heksadesimal (16 byte)")
    return bytes.fromhex(key.strip())


def new_key() -> str:
    return secrets.token_hex(16)


def encrypt_asset(data: bytes, key: bytes) -> bytes:
    """Kepala RPGMV + 16 byte pertama di-XOR dengan key; sisa file tidak berubah."""
    if len(key) != 16:
        raise PackError("Panjang key harus 16 byte")
    isi = bytearray(data)
    for i in range(min(16, len(isi))):
        isi[i] ^= key[i]
    return HEADER + bytes(isi)


def encrypted_name(rel: str, style: str) -> str:
    dasar, ext = os.path.splitext(rel)
    jenis, ext_mv, ext_mz = RPGM_ENKRIP[ext.lower()]
    return dasar + (ext_mz if style == "mz" else ext_mv)


def pack_rpgmaker(man: Manifest, writer, opt) -> dict:
    """Tulis isi proyek ke writer. Mengembalikan ringkasan (jumlah file terenkripsi, key dibuat atau tidak)."""
    sysj = find_system_json(man.project_dir)
    if not sysj:
        raise PackError("data/System.json tidak ditemukan")
    with open(sysj, encoding="utf-8-sig") as f:
        sys_data = json.load(f)
    rel_sys = os.path.relpath(sysj, man.project_dir).replace(os.sep, "/")
    style = opt.encrypted_ext_style or ("mz" if man.engine == ENGINE_MZ else "mv")
    if style not in ("mv", "mz"):
        raise PackError("encrypted_ext_style harus 'mv' atau 'mz'")

    perlu_key = any(f.action == "encrypt" and
                    ((RPGM_ENKRIP[os.path.splitext(f.path)[1].lower()][0] == "image" and opt.encrypt_images) or
                     (RPGM_ENKRIP[os.path.splitext(f.path)[1].lower()][0] == "audio" and opt.encrypt_audio))
                    for f in man.files)
    key_hex = sys_data.get("encryptionKey") or ""
    key_dibuat = False
    key = None
    if perlu_key:
        if not key_hex:
            if not opt.generate_key:
                raise PackError("System.json belum punya encryptionKey. Isi key proyekmu di editor RPG Maker, "
                                "atau pakai generate_key=True untuk membuat key baru.")
            key_hex = new_key()
            key_dibuat = True
        key = validate_key(key_hex)

    n_gambar = n_audio = 0
    for f in man.files:
        src = os.path.join(man.project_dir, *f.path.split("/"))
        if f.path == rel_sys:
            continue  # ditulis terakhir dengan penanda enkripsi yang sudah diperbarui
        if f.action == "encrypt":
            jenis = RPGM_ENKRIP[os.path.splitext(f.path)[1].lower()][0]
            if (jenis == "image" and opt.encrypt_images) or (jenis == "audio" and opt.encrypt_audio):
                with open(src, "rb") as fh:
                    data = fh.read()
                writer.add_bytes(encrypted_name(f.path, style), encrypt_asset(data, key), os.path.getmtime(src))
                if jenis == "image":
                    n_gambar += 1
                else:
                    n_audio += 1
                continue
        writer.add_file(f.path, src)

    # Penanda di System.json: tetap true bila proyek memang sudah memakai aset terenkripsi sebelumnya
    if n_gambar:
        sys_data["hasEncryptedImages"] = True
    if n_audio:
        sys_data["hasEncryptedAudio"] = True
    if key_hex and (n_gambar or n_audio):
        sys_data["encryptionKey"] = key_hex.strip().lower()
    sys_data.setdefault("hasEncryptedImages", False)
    sys_data.setdefault("hasEncryptedAudio", False)
    writer.add_bytes(rel_sys, json.dumps(sys_data, ensure_ascii=False, separators=(",", ":")).encode("utf-8"),
                     os.path.getmtime(sysj))
    return {"encrypted_images": n_gambar, "encrypted_audio": n_audio, "key_generated": key_dibuat,
            "ext_style": style, "rpgm_root": os.path.relpath(rpgm_root(man.project_dir), man.project_dir)}
