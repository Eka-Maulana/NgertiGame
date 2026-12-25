"""Deteksi & normalisasi encoding teks game (UTF-8/BOM, UTF-16LE/BE, Shift-JIS, CP932, EUC-JP).

Aturan: file ditulis balik memakai encoding dan BOM yang sama seperti aslinya, kecuali
pengguna mengizinkan pindah ke UTF-8 (lihat applicators).
"""
from __future__ import annotations

import codecs
import re
from dataclasses import dataclass

CANDIDATES = ("utf-8", "shift_jis", "cp932", "euc_jp", "utf-16-le")

_JP = re.compile(r"[\u3040-\u30ff\u4e00-\u9fff\uff66-\uff9f\u3000-\u303f]")
_KANA = re.compile(r"[\u3040-\u30ff]")
# huruf yang jarang muncul di teks game Jepang yang benar: tanda salah-baca encoding
_ANEH = re.compile(r"[\ufffd\u0080-\u009f\ue000-\uf8ff]|[\u2460-\u24ff\u2500-\u257f]{2,}")


@dataclass
class Decoded:
    text: str
    encoding: str          # nama codec Python untuk menulis balik (utf-8-sig, utf-16, ...)
    bom: bool
    newline: str
    confidence: float


def _newline(text: str) -> str:
    i = text.find("\n")
    if i > 0 and text[i - 1] == "\r":
        return "\r\n"
    if i < 0 and "\r" in text:
        return "\r"
    return "\n"


def _score(text: str) -> float:
    """Skor 0..1 seberapa 'wajar' hasil decode untuk teks game."""
    if not text:
        return 1.0
    n = len(text)
    aneh = len(_ANEH.findall(text))
    ctrl = sum(1 for c in text if ord(c) < 32 and c not in "\r\n\t")
    jp = len(_JP.findall(text))
    kana = len(_KANA.findall(text))
    s = 1.0 - min(1.0, (aneh * 4 + ctrl * 2) / n)
    if jp:
        # teks Jepang asli hampir selalu memuat kana; kanji tanpa kana sama sekali = curiga salah encoding
        s *= 1.0 if kana else 0.6
    return max(0.0, s)


def _utf16_tanpa_bom(raw: bytes) -> str | None:
    """UTF-16 tanpa BOM: banyak byte nol di posisi ganjil (LE) atau genap (BE)."""
    sample = raw[:4096]
    if len(sample) < 4 or len(sample) % 2:
        return None
    ganjil = sample[1::2].count(0) / (len(sample) // 2)
    genap = sample[0::2].count(0) / (len(sample) // 2)
    if ganjil > 0.1 and genap < ganjil / 4:
        return "utf-16-le"
    if genap > 0.1 and ganjil < genap / 4:
        return "utf-16-be"
    return None


def detect_bytes(raw: bytes, hint: str | None = None) -> Decoded:
    """Decode bytes -> Decoded. `hint` (mis. dari pengguna) dicoba lebih dulu bila valid."""
    if raw.startswith(codecs.BOM_UTF8):
        t = raw[3:].decode("utf-8", "strict")
        return Decoded(t, "utf-8-sig", True, _newline(t), 1.0)
    if raw.startswith(codecs.BOM_UTF16_LE):
        t = raw[2:].decode("utf-16-le", "strict")
        return Decoded(t, "utf-16", True, _newline(t), 1.0)
    if raw.startswith(codecs.BOM_UTF16_BE):
        t = raw[2:].decode("utf-16-be", "strict")
        return Decoded(t, "utf-16-be-bom", True, _newline(t), 1.0)
    if hint:
        try:
            t = raw.decode(_codec(hint), "strict")
            return Decoded(t, hint, False, _newline(t), _score(t))
        except (UnicodeDecodeError, LookupError):
            pass
    u16 = _utf16_tanpa_bom(raw)
    if u16:
        try:
            t = raw.decode(u16, "strict")
            return Decoded(t, u16, False, _newline(t), _score(t))
        except UnicodeDecodeError:
            pass
    try:
        t = raw.decode("utf-8", "strict")
        return Decoded(t, "utf-8", False, _newline(t), 1.0)
    except UnicodeDecodeError:
        pass
    best: Decoded | None = None
    for enc in ("shift_jis", "cp932", "euc_jp"):
        try:
            t = raw.decode(enc, "strict")
        except UnicodeDecodeError:
            continue
        d = Decoded(t, enc, False, _newline(t), _score(t))
        if best is None or d.confidence > best.confidence + 0.01:
            best = d
    if best is not None:
        return best
    # tidak ada yang bersih: cp932 dengan pengganti, keyakinan rendah (preview akan memperlihatkannya)
    t = raw.decode("cp932", "replace")
    return Decoded(t, "cp932", False, _newline(t), 0.0)


def _codec(name: str) -> str:
    return {"utf-16-be-bom": "utf-16-be"}.get(name, name)


def encode_text(text: str, encoding: str) -> bytes:
    """Encode kembali dengan encoding/BOM yang sama seperti hasil deteksi. Bisa melempar UnicodeEncodeError."""
    if encoding == "utf-16":
        return codecs.BOM_UTF16_LE + text.encode("utf-16-le")
    if encoding == "utf-16-be-bom":
        return codecs.BOM_UTF16_BE + text.encode("utf-16-be")
    return text.encode(encoding)


def unencodable_chars(text: str, encoding: str) -> list[str]:
    """Huruf di `text` yang tidak bisa ditulis dalam `encoding` (mis. 'é' atau emoji di Shift-JIS)."""
    enc = _codec(encoding).replace("-sig", "")
    if enc in ("utf-16",):
        enc = "utf-16-le"
    bad = []
    for c in set(text):
        try:
            c.encode(enc)
        except UnicodeEncodeError:
            bad.append(c)
    return sorted(bad)


def read_text(path: str, hint: str | None = None) -> Decoded:
    with open(path, "rb") as f:
        return detect_bytes(f.read(), hint)


def preview(path: str, max_chars: int = 160) -> list[dict]:
    """Pratinjau satu file dalam beberapa encoding, untuk ditampilkan agar pengguna bisa memilih.

    -> [{"encoding", "ok", "confidence", "sample", "chosen"}], yang terpilih otomatis bertanda chosen=True.
    """
    with open(path, "rb") as f:
        raw = f.read(256 * 1024)
    chosen = detect_bytes(raw)
    out = []
    seen = set()
    for enc in (chosen.encoding,) + CANDIDATES:
        if enc in seen:
            continue
        seen.add(enc)
        try:
            body = raw
            if enc == "utf-8-sig" and raw.startswith(codecs.BOM_UTF8):
                body = raw[3:]
            elif enc in ("utf-16", "utf-16-be-bom"):
                body = raw[2:]
            t = body.decode(_codec(enc).replace("utf-16", "utf-16-le") if enc == "utf-16" else _codec(enc), "strict")
            ok = True
        except UnicodeDecodeError:
            t = raw.decode(_codec(enc) if enc not in ("utf-16",) else "utf-16-le", "replace")
            ok = False
        except LookupError:
            continue
        sample = " ".join(t.split())[:max_chars]
        out.append({"encoding": enc, "ok": ok, "confidence": round(_score(t), 3) if ok else 0.0,
                    "sample": sample, "chosen": enc == chosen.encoding})
    return out
