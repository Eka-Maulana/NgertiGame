"""Interface netral ToolIntegration: can_handle(), list(), extract() — hanya konten tidak terenkripsi.

Semua adapter berjalan di dalam proses Python (di HP lewat Chaquopy), tanpa subprocess/.exe.
Parameter dibaca dari konfigurasi pengguna (JSON); kunci/sandi dekripsi TIDAK diterima:
konfigurasi yang memuat nama seperti key/aes/secret/decrypt ditolak dengan ConfigError.
"""
from __future__ import annotations

import json
import os
import re
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

from ..models import Status
from ..workspace import work_root

FORBIDDEN_CONFIG = re.compile(r"(^|_)(key|keys|aes|secret|password|passwd|decrypt|decryption|cipher|iv|xor)($|_)",
                              re.I)
CONFIG_ENV = "NGERTIGAME_INTEGRATIONS"
CONFIG_FILE = "integrations.json"


class ConfigError(ValueError):
    pass


@dataclass
class IntegrationResult:
    status: Status
    tool: str
    items: list[dict[str, Any]] = field(default_factory=list)
    files: list[str] = field(default_factory=list)
    message: str = ""

    @property
    def ok(self) -> bool:
        return self.status == Status.OK


def _check(obj, path=""):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if FORBIDDEN_CONFIG.search(str(k)):
                raise ConfigError(f"opsi '{path}{k}' tidak didukung: integrasi hanya membaca konten tidak "
                                  "terenkripsi, tanpa kunci dekripsi")
            _check(v, f"{path}{k}.")
    elif isinstance(obj, list):
        for v in obj:
            _check(v, path)


def load_config(path: str | None = None) -> dict[str, dict]:
    """Konfigurasi integrasi: {"unity": {...}, "unreal": {...}, ...}. Kosong bila file tidak ada."""
    p = path or os.environ.get(CONFIG_ENV) or os.path.join(work_root(), CONFIG_FILE)
    if not os.path.exists(p):
        return {}
    with open(p, encoding="utf-8-sig") as f:
        cfg = json.load(f)
    if not isinstance(cfg, dict):
        raise ConfigError("konfigurasi integrasi harus objek JSON")
    _check(cfg)
    return cfg


class ToolIntegration(ABC):
    name: str = ""
    defaults: dict[str, Any] = {}

    def __init__(self, config: dict | None = None):
        cfg = dict(self.defaults)
        sec = config if config is not None else load_config().get(self.name, {})
        _check(sec)
        unknown = set(sec) - set(self.defaults)
        if unknown:
            raise ConfigError(f"opsi tidak dikenal untuk {self.name}: {', '.join(sorted(unknown))}")
        cfg.update(sec)
        self.config = cfg

    def dependency(self) -> str | None:
        """Nama dependensi yang hilang, atau None bila lengkap."""
        return None

    def missing(self) -> IntegrationResult | None:
        dep = self.dependency()
        if dep:
            return IntegrationResult(Status.DEPENDENCY_MISSING, self.name,
                                     message=f"{dep} belum terpasang; fitur {self.name} tidak bisa dipakai")
        return None

    @abstractmethod
    def can_handle(self, path: str) -> bool:
        ...

    @abstractmethod
    def list(self, path: str) -> IntegrationResult:
        ...

    @abstractmethod
    def extract(self, path: str, out_dir: str) -> IntegrationResult:
        ...
