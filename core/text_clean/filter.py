"""code_vs_text: beri skor 0..1 apakah sebuah string adalah teks untuk pemain, beserta alasan bila bukan."""
from __future__ import annotations

import re

from ..token_guard import PH_CLOSE, PH_OPEN, protect

_CJK = re.compile(r"[\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af\uff66-\uff9f]")
_LETTER = re.compile(r"[^\W\d_]", re.UNICODE)
_PATH = re.compile(r"(^|[\s\"'(])(?:res|uid|user|file|https?)://|(^|/)(Assets|Game|Content|Resources|Packages)/|"
                   r"\.(?:png|jpe?g|ogg|wav|mp3|m4a|webp|asset|uasset|umap|prefab|unity|dll|so|exe|json|txt|csv|"
                   r"tscn|tres|gd|cs|js|lua|ttf|otf|mat|shader|anim|controller|bank|bytes)\b|^[\w.\-]+[/\\][\w./\\\-]+$",
                   re.I)
_GUID = re.compile(r"\b[0-9a-fA-F]{32,}\b|\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b")
_IDENT = re.compile(r"^(?:[mb]_[A-Za-z]\w*|[a-z][a-z0-9]*(?:_[a-z0-9]+)+|[A-Z][A-Z0-9]*(?:_[A-Z0-9]+)+|"
                    r"[a-z]+(?:[A-Z][a-z0-9]*)+|[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)+|[a-z][a-z0-9]*)$")
_CODE = re.compile(r"\b(function|class|var|let|const|return|public|private|static|void|import|extends|func|"
                   r"def|elif|lambda|struct|namespace|using|#include|uniform|varying)\b[^\n]*[(){};=]|[;{}]\s*$|"
                   r"^\s*(if|for|while)\s*\(|=>|\)\s*\{|\w+\([^()]*\)\s*;|==|!=|&&|\|\|")
_PH = re.compile(PH_OPEN + r"\d+" + PH_CLOSE)
_PUNCT_OK = set(" \t\n、。！？…・「」『』（）【】〜～ー,.!?'\"-:;()…")


def score(text: str, field_name: str = "", rules=None, masked: str | None = None) -> tuple[float, str]:
    """-> (confidence, alasan). Alasan kosong bila dianggap teks."""
    t = (text or "").strip()
    if not t:
        return 0.0, "kosong"
    if rules is not None:
        for rx in rules.reject:
            if rx.search(t):
                return 0.0, f"aturan_reject:{rx.pattern[:30]}"
    if masked is None:
        masked = protect(t, rules.protect if rules is not None else ()).masked
    core = _PH.sub(" ", masked).strip()
    if not _LETTER.search(core):
        return 0.0, "tanpa_huruf"
    if _GUID.search(core) and len(_GUID.sub("", core).strip()) < 4:
        return 0.0, "guid_hash"
    if " " not in core and _PATH.search(core):
        return 0.05, "path"
    if _PATH.search(core) and not _CJK.search(core) and len(core.split()) <= 2:
        return 0.1, "path"
    cjk = bool(_CJK.search(core))
    if re.match(r"^\s*#\s*(define|include|macro|region|endregion|pragma|if|ifdef|endif|import)\b", t):
        return 0.1, "kode"
    if not cjk and _CODE.search(core):
        return 0.1, "kode"
    if not cjk and " " not in core and _IDENT.match(core):
        if re.fullmatch(r"[A-Z][a-z]+[!?.]?|[A-Z]{1,3}|[A-Z][a-z]{0,2}", core):
            return 0.6 if len(core) > 2 else 0.5, ""            # "Start", "OK", "HP", "Lv"
        if re.fullmatch(r"[a-z]+", core) and _PH.search(masked):
            return 0.6, ""                                       # "{0} apple": kata biasa di samping token
        return 0.15, "identifier"
    letters = len(_LETTER.findall(core))
    other = sum(1 for c in core if not _LETTER.match(c) and c not in _PUNCT_OK and not c.isdigit())
    digits = sum(1 for c in core if c.isdigit())
    total = max(1, len(core.replace(" ", "")))
    if (other + digits) / total > 0.4 and not cjk:
        return 0.3, "simbol_angka"
    if cjk:
        return 0.95, ""
    if " " in core and letters >= 3:
        return 0.9, ""
    if len(core) <= 2:
        return 0.5, ""
    return 0.7, ""


def field_allowed(field_name: str, rules) -> tuple[bool, str]:
    if not field_name or rules is None:
        return True, ""
    if field_name in rules.field_blacklist or field_name.lower() in {f.lower() for f in rules.field_blacklist}:
        return False, "field_blacklist"
    if rules.field_whitelist and field_name not in rules.field_whitelist:
        return False, "field_tidak_di_whitelist"
    return True, ""


def is_text(text: str, field_name: str = "", rules=None) -> bool:
    ok, _ = field_allowed(field_name, rules)
    if not ok:
        return False
    conf, why = score(text, field_name, rules)
    return not why and conf >= (rules.min_confidence if rules is not None else 0.5)
