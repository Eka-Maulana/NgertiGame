"""Handler per format teks polos. Masing-masing turunan TextExtractor (lihat base.py)."""
from .base import ApplyOutcome, RawSegment, SpanExtractor, TextExtractor
from .godot_scene import GodotSceneExtractor
from .gm_strings import GmStringsExtractor
from .ks import KsExtractor
from .neutral import CsvExtractor, IniExtractor, JsonKVExtractor, PoExtractor
from .renpy import RenpyExtractor
from .rpgmv import RpgMakerMVExtractor
from .twine import TweeExtractor, TwineHtmlExtractor
from .unity_yaml import UnityYamlExtractor

# Urutan = prioritas deteksi: handler engine dulu, format netral terakhir (mengambil sisa file).
EXTRACTORS: tuple[TextExtractor, ...] = (
    RpgMakerMVExtractor(),
    RenpyExtractor(),
    TwineHtmlExtractor(),
    TweeExtractor(),
    KsExtractor(),
    GodotSceneExtractor(),
    UnityYamlExtractor(),
    GmStringsExtractor(),
    PoExtractor(),
    CsvExtractor(),
    JsonKVExtractor(),
    IniExtractor(),
)
BY_FORMAT = {e.format_id: e for e in EXTRACTORS}


def get_extractor(format_id: str) -> TextExtractor:
    try:
        return BY_FORMAT[format_id]
    except KeyError:
        raise ValueError(f"format tidak dikenal: {format_id}") from None


__all__ = ["ApplyOutcome", "RawSegment", "SpanExtractor", "TextExtractor", "EXTRACTORS", "BY_FORMAT",
           "get_extractor"]
