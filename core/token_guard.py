"""Pelindung token kode: placeholder, escape, tag HTML/bbcode, makro Twine.

protect("Halo {0}\\n<b>dunia</b>") -> Protected(masked="Halo ⟦0⟧⟦1⟧⟦2⟧dunia⟦3⟧", tokens=[...])
Penerjemah (AI atau manusia) hanya melihat `masked`. restore() mengembalikan token dan
menolak terjemahan yang kehilangan atau menambah token, agar game tidak rusak.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

PH_OPEN, PH_CLOSE = "\u27e6", "\u27e7"     # ⟦ ⟧ : hampir tidak pernah muncul di teks game
_PH = re.compile(r"\u27e6\s*(\d+)\s*\u27e7")

# Urutan penting: yang lebih spesifik dulu.
BASE_PATTERNS: tuple[str, ...] = (
    r"\[\[[^\[\]\n]*\]\]",                                         # [[...]] (tautan Twine / wiki)
    r"\\[A-Z][A-Za-z]*\[[^\]\n]*\]",                                # \C[1] \N[2] \V[3] (RPG Maker)
    r"\\[A-Z][A-Za-z]*<[^>\n]*>",                                   # \FS<24> dsb.
    r"\\(?:[nrt\"'\\]|[{}!.|><^$])",                               # \n \t (literal), \{ \! \. \| dsb.
    r"%\([A-Za-z_]\w*\)[sdif]",                                     # %(name)s
    r"%(?:\d+\$)?[-+ #0]*\d*(?:\.\d+)?[sdifuxXeEgGcoq@]",          # %s %d %1$s %.2f
    r"%\d+",                                                         # %1 (gaya Windows/RPG Maker VX)
    r"\{\{[^{}\n]*\}\}",                                            # {{var}}
    r"\{[^{}\s][^{}\n]*\}",                                         # {0} {name} {color=#f00} {/i}
    r"</?[A-Za-z][\w:-]*(?:\s[^<>\n]*?)?/?>",                      # <b> </i> <br/> <color=red>
    r"\[/?[A-Za-z_][\w.\-]*(?:=[^\]\n]*)?(?:\s[^\]\n]*)?\]",      # [b] [/color] [color=red] [player]
)

TWINE_PATTERNS: tuple[str, ...] = (
    r"\[\[(?=[^\]\n]*(?:->|\|))",                                     # "[[" tautan berlabel: label tetap diterjemahkan
    r"(?:->|\|)[^\]\n]*\]\]",                                         # "->Tujuan]]" / "|Tujuan]]"
    r"\[\[[^\]\n]*?<-",                                                # "[[Tujuan<-" (gaya terbalik)
    r"(?<!\])\]\](?!\])",                                              # "]]" penutup tautan terbalik
    r"<<[^<>]*(?:<(?!<)[^<>]*)*>>",                                 # <<macro ...>> (SugarCube)
    r"\([a-z][\w-]*:[^()\n]*(?:\([^()\n]*\)[^()\n]*)*\)",          # (set: $x to 1) (Harlowe)
    r"\$[A-Za-z_][\w.]*",                                           # $variabel
    r"\b_[A-Za-z][\w]*\b",                                          # _variabel sementara
)

RENPY_PATTERNS: tuple[str, ...] = (
    r"\[[^\[\]\n]*\]",                                              # [nama_variabel] interpolasi
)


@dataclass
class Protected:
    masked: str
    tokens: list[str] = field(default_factory=list)


class TokenError(ValueError):
    pass


def _compile(extra: tuple[str, ...] = ()) -> re.Pattern:
    return re.compile("|".join(f"(?:{p})" for p in tuple(extra) + BASE_PATTERNS))


_DEFAULT = _compile()
_CACHE: dict[tuple[str, ...], re.Pattern] = {(): _DEFAULT}


def pattern_for(extra: tuple[str, ...] = ()) -> re.Pattern:
    extra = tuple(extra)
    if extra not in _CACHE:
        _CACHE[extra] = _compile(extra)
    return _CACHE[extra]


def protect(text: str, extra: tuple[str, ...] = ()) -> Protected:
    """Ganti setiap token kode dengan ⟦n⟧. Placeholder yang sudah ada di teks asli juga dianggap token."""
    pat = pattern_for(extra)
    tokens: list[str] = []
    out: list[str] = []
    pos = 0
    for m in pat.finditer(text):
        out.append(_escape_existing(text[pos:m.start()], tokens))
        out.append(f"{PH_OPEN}{len(tokens)}{PH_CLOSE}")
        tokens.append(m.group(0))
        pos = m.end()
    out.append(_escape_existing(text[pos:], tokens))
    return Protected("".join(out), tokens)


def _escape_existing(chunk: str, tokens: list[str]) -> str:
    # teks asli yang kebetulan memuat ⟦ atau ⟧ ikut diamankan sebagai token
    if PH_OPEN not in chunk and PH_CLOSE not in chunk:
        return chunk
    res = []
    for c in chunk:
        if c in (PH_OPEN, PH_CLOSE):
            res.append(f"{PH_OPEN}{len(tokens)}{PH_CLOSE}")
            tokens.append(c)
        else:
            res.append(c)
    return "".join(res)


def has_translatable_text(masked: str) -> bool:
    """False bila setelah token dibuang tidak ada huruf yang perlu diterjemahkan."""
    rest = _PH.sub("", masked)
    return any(c.isalpha() for c in rest)


def restore(translated: str, tokens: list[str], original: str | None = None) -> str:
    """Kembalikan token ke terjemahan.

    - Terjemahan berplaceholder (⟦n⟧): tiap placeholder harus muncul tepat sekali, tidak boleh ada nomor asing.
    - Terjemahan tanpa placeholder: dianggap ditulis dengan token mentah; semua token asli harus tetap ada.
    Melempar TokenError bila token hilang/bertambah.
    """
    found = [int(m.group(1)) for m in _PH.finditer(translated)]
    if found:
        if sorted(found) != list(range(len(tokens))):
            hilang = sorted(set(range(len(tokens))) - set(found))
            asing = sorted(set(found) - set(range(len(tokens))))
            ganda = sorted({i for i in found if found.count(i) > 1})
            raise TokenError(_pesan(tokens, hilang, asing, ganda))
        return _PH.sub(lambda m: tokens[int(m.group(1))], translated)
    if not tokens:
        return translated
    missing = check_raw_tokens(translated, tokens)
    if missing:
        raise TokenError("token hilang: " + ", ".join(repr(t) for t in missing[:5]))
    return translated


def check_raw_tokens(translated: str, tokens: list[str]) -> list[str]:
    """Token mentah yang jumlahnya berkurang di terjemahan (urutan boleh berubah)."""
    sisa = translated
    missing = []
    for t in tokens:
        i = sisa.find(t)
        if i < 0:
            missing.append(t)
        else:
            sisa = sisa[:i] + sisa[i + len(t):]
    return missing


def _pesan(tokens, hilang, asing, ganda) -> str:
    bag = []
    if hilang:
        bag.append("token hilang: " + ", ".join(repr(tokens[i]) for i in hilang[:5]))
    if asing:
        bag.append("placeholder asing: " + ", ".join(f"⟦{i}⟧" for i in asing[:5]))
    if ganda:
        bag.append("placeholder ganda: " + ", ".join(f"⟦{i}⟧" for i in ganda[:5]))
    return "; ".join(bag)
