"""Penerjemah netral untuk checkpoint.run_translation().

Modul ini sengaja tidak memanggil API apa pun. Aplikasi memasang penerjemahnya sendiri
(modul AI NgertiGame yang sudah ada, DeepL, dsb.) lewat LLMTranslateStub(send=...).
"""
from __future__ import annotations

import json
from typing import Callable

from .models import QuotaExhausted, Segment

PROMPT = ("Terjemahkan setiap teks berikut ke Bahasa Indonesia yang alami. Placeholder ⟦n⟧ adalah kode game: "
          "pertahankan persis, jangan diterjemahkan, jangan dihapus. Balas JSON array string dengan urutan sama.\n")


def echo_translate_batch(segments: list[Segment]) -> list[str]:
    """Mengembalikan teks masked apa adanya (untuk uji alur tanpa API)."""
    return [s.masked for s in segments]


class LLMTranslateStub:
    """translate_batch berbasis LLM. `send(prompt) -> str` disediakan aplikasi.

    send boleh melempar QuotaExhausted saat kuota habis; run_translation menyimpan posisi dan berhenti.
    """

    def __init__(self, send: Callable[[str], str] | None = None, prompt: str = PROMPT):
        self.send, self.prompt = send, prompt

    def build_prompt(self, segments: list[Segment]) -> str:
        items = [{"n": i, "teks": s.masked, **({"pembicara": s.speaker} if s.speaker else {})}
                 for i, s in enumerate(segments)]
        return self.prompt + json.dumps(items, ensure_ascii=False)

    def __call__(self, segments: list[Segment]) -> list[str]:
        if self.send is None:
            raise NotImplementedError("pasang fungsi send(prompt) -> str dari modul AI aplikasi")
        raw = self.send(self.build_prompt(segments))
        try:
            data = json.loads(raw[raw.index("["):raw.rindex("]") + 1])
        except ValueError as e:
            raise ValueError(f"balasan penerjemah bukan JSON array: {e}") from None
        if len(data) != len(segments):
            raise ValueError(f"balasan berisi {len(data)} teks untuk {len(segments)} segmen")
        return [str(x.get("teks", "")) if isinstance(x, dict) else str(x) for x in data]


__all__ = ["echo_translate_batch", "LLMTranslateStub", "QuotaExhausted", "PROMPT"]
