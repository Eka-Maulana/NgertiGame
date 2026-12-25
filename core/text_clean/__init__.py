"""Lapisan pembersih teks bersama untuk semua format (dipakai core.extractors dan core.applicators).

Alur per segmen: field_whitelist/blacklist -> code_vs_text (confidence_score, skipped_reason)
-> token_protector (core.token_guard + aturan protect engine) -> syntax_stripper (tampilan pratinjau).
Aturan per engine: rules.load_rules(engine); bisa ditimpa <akar NgertiGame>/rules/<engine>.toml.
"""
from __future__ import annotations

from dataclasses import dataclass

from ..token_guard import has_translatable_text, protect
from .ai_output import clean_translation
from .filter import field_allowed, is_text, score
from .rules import EngineRules, export_rules, load_rules
from .stripper import strip_markup


@dataclass
class Evaluation:
    keep: bool
    masked: str
    tokens: list[str]
    display: str
    confidence: float
    reason: str


def evaluate(text: str, field_name: str, rules: EngineRules, extra_protect: tuple[str, ...] = ()) -> Evaluation:
    p = protect(text, tuple(extra_protect) + tuple(rules.protect))
    display = strip_markup(text, rules)
    ok, why = field_allowed(field_name, rules)
    if not ok:
        return Evaluation(False, p.masked, p.tokens, display, 0.0, why)
    if not has_translatable_text(p.masked):
        return Evaluation(False, p.masked, p.tokens, display, 0.0, "hanya_kode")
    conf, why = score(text, field_name, rules, p.masked)
    if not why and conf < rules.min_confidence:
        why = "skor_rendah"
    return Evaluation(not why, p.masked, p.tokens, display, round(conf, 3), why)


__all__ = ["EngineRules", "Evaluation", "clean_translation", "evaluate", "export_rules", "field_allowed", "is_text",
           "load_rules", "score", "strip_markup"]
