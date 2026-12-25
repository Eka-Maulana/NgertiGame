"""Pilihan untuk pack()."""
from __future__ import annotations

from dataclasses import dataclass, field, fields


@dataclass
class PackOptions:
    engine: str | None = None          # None = deteksi otomatis (rpgmaker_mv / rpgmaker_mz / godot / apk / loose)
    exclude: list = field(default_factory=list)   # pola glob tambahan (relatif ke folder proyek)
    include_hidden: bool = False       # ikutkan file/folder berawalan titik
    output_format: str = "zip"         # "zip" atau "folder" (RPG Maker & loose); Godot selalu .pck
    root_folder: str | None = None     # nama folder di dalam zip; None = file langsung di akar zip
    compression_level: int = 6

    # RPG Maker MV/MZ
    encrypt_images: bool = True
    encrypt_audio: bool = True
    generate_key: bool = False         # buat encryptionKey baru bila System.json belum punya
    encrypted_ext_style: str | None = None  # None = ikut engine (MV: .rpgmvp, MZ: .png_), atau "mv" / "mz"

    # Godot
    godotpcktool: str = "godotpcktool"  # nama atau path program godotpcktool
    godot_version: str | None = None    # mis. "4.2.0"; None = dibaca dari project.godot
    encryption_key: str | None = None   # key milik proyekmu sendiri (64 hex) untuk enkripsi .pck
    encryption_key_file: str | None = None  # atau: file config proyekmu berisi key itu (tidak ikut terkemas)
    godot_writer: str = "auto"          # "auto" (godotpcktool bila ada, selain itu penulis bawaan), "tool", "builtin"
    godot_key_flag: str = "--encryption-key"  # nama argumen key di versi godotpcktool yang dipakai
    tool_timeout: float = 600.0

    # APK milikmu sendiri (folder APK yang dibongkar, atau finalize_apk): zipalign + tanda tangan ulang
    keystore: str | None = None         # keystore lokalmu (PKCS12 bila ditandatangani di aplikasi Android)
    key_alias: str | None = None
    keystore_password: str | None = None
    keystore_password_env: str | None = None  # atau nama variabel lingkungan berisi sandi
    key_password: str | None = None     # bila beda dari sandi keystore (apksigner di PC/Termux saja)
    sign_v1: bool = False               # skema JAR, hanya perlu untuk Android 5 dan 6
    apksigner: str = "apksigner"        # dipakai di PC/Termux; di aplikasi memakai penanda apksig bawaan
    signer: object = None               # objek penanda sendiri (uji/integrasi); None = otomatis
    require_signature: bool = True      # False = boleh menghasilkan APK rapi tanpa tanda tangan

    @classmethod
    def from_any(cls, options) -> "PackOptions":
        if options is None:
            return cls()
        if isinstance(options, cls):
            return options
        if isinstance(options, dict):
            nama = {f.name for f in fields(cls)}
            asing = set(options) - nama
            if asing:
                raise ValueError("Pilihan tidak dikenal: %s" % ", ".join(sorted(asing)))
            return cls(**options)
        raise TypeError("options harus PackOptions, dict, atau None")
