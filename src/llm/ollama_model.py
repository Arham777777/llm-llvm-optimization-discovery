from __future__ import annotations

import os
from dataclasses import dataclass

import requests

from src.llm.base_model import BaseLLM, LLMResponse


@dataclass(frozen=True)
class OllamaConfig:
    host_env: str = "OLLAMA_HOST"
    model: str = "llama3.1:8b"


class OllamaModel(BaseLLM):
    def __init__(self, cfg: OllamaConfig):
        self._host = os.environ.get(cfg.host_env, "http://localhost:11434").rstrip("/")
        self._model = cfg.model

    def generate(self, *, system: str, user: str, temperature: float, max_tokens: int, timeout_s: int) -> LLMResponse:
        url = f"{self._host}/api/generate"
        payload = {
            "model": self._model,
            "prompt": f"{system}\n\n{user}",
            "stream": False,
            "options": {"temperature": temperature, "num_predict": max_tokens},
        }
        r = requests.post(url, json=payload, timeout=timeout_s)
        r.raise_for_status()
        data = r.json()
        return LLMResponse(text=str(data.get("response", "")), raw=data)

