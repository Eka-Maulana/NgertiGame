"""Integrasi engine (konten tidak terenkripsi saja): Unity, Unreal, Godot, Ren'Py, GameMaker.

    from core.integrations import get_integration
    it = get_integration(path)                 # None bila tidak ada yang cocok
    res = it.list(path)                        # .status OK / ENCRYPTED_UNSUPPORTED / DEPENDENCY_MISSING / CORRUPT
    res = it.extract(path, out_dir)
"""
from __future__ import annotations

from .base import ConfigError, IntegrationResult, ToolIntegration, load_config
from .gamemaker_adapter import GameMakerIntegration
from .godot_adapter import GodotIntegration
from .renpy_adapter import RenpyIntegration
from .unity_adapter import UnityIntegration
from .unreal_adapter import UnrealIntegration

INTEGRATIONS = (RenpyIntegration, GodotIntegration, UnrealIntegration, GameMakerIntegration, UnityIntegration)


def get_integration(path: str, config: dict | None = None) -> ToolIntegration | None:
    cfg = load_config() if config is None else config
    for cls in INTEGRATIONS:
        it = cls(cfg.get(cls.name, {}))
        if it.can_handle(path):
            return it
    return None


__all__ = ["ConfigError", "GameMakerIntegration", "GodotIntegration", "INTEGRATIONS", "IntegrationResult",
           "RenpyIntegration", "ToolIntegration", "UnityIntegration", "UnrealIntegration", "get_integration",
           "load_config"]
