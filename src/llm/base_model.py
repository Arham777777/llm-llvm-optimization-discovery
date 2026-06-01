from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class LLMResponse:
    text: str
    raw: dict


class BaseLLM:
    def generate(self, *, system: str, user: str, temperature: float, max_tokens: int, timeout_s: int) -> LLMResponse:
        raise NotImplementedError

