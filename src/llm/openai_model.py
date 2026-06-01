from __future__ import annotations

import os
from dataclasses import dataclass

from openai import OpenAI

from src.llm.base_model import BaseLLM, LLMResponse


@dataclass(frozen=True)
class OpenAIConfig:
    api_key_env: str = "OPENAI_API_KEY"
    model: str = "gpt-4.1-mini"


class OpenAIChatModel(BaseLLM):
    def __init__(self, cfg: OpenAIConfig):
        key = os.environ.get(cfg.api_key_env, "")
        if not key:
            raise RuntimeError("OPENAI_API_KEY is not set")
        self._client = OpenAI(api_key=key)
        self._model = cfg.model

    def generate(self, *, system: str, user: str, temperature: float, max_tokens: int, timeout_s: int) -> LLMResponse:
        resp = self._client.chat.completions.create(
            model=self._model,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            temperature=temperature,
            max_tokens=max_tokens,
            timeout=timeout_s,
        )
        text = resp.choices[0].message.content or ""
        raw = resp.model_dump()
        return LLMResponse(text=text, raw=raw)

