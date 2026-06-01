from __future__ import annotations

from dataclasses import dataclass

from src.ir.canonicalizer import strip_ir_wrappers
from src.llm.base_model import BaseLLM, LLMResponse
from src.llm.prompt_builder import PromptTemplates, build_rewrite_prompt


@dataclass(frozen=True)
class RewriteCandidate:
    text: str
    raw: dict


@dataclass(frozen=True)
class RewriteResult:
    candidates: list[RewriteCandidate]


class RewriteEngine:
    def __init__(self, model: BaseLLM, templates: PromptTemplates):
        self._model = model
        self._templates = templates

    def propose_rewrites(
        self,
        *,
        window_instructions: list[str],
        k: int,
        temperature: float,
        max_tokens: int,
        timeout_s: int,
    ) -> RewriteResult:
        window_ir = "\n".join(window_instructions).strip()
        system, user = build_rewrite_prompt(self._templates, window_ir=window_ir)

        candidates: list[RewriteCandidate] = []
        # Portable: loop k times; OpenAI could do n=k but this keeps interface uniform.
        for _ in range(max(1, k)):
            resp: LLMResponse = self._model.generate(
                system=system,
                user=user,
                temperature=temperature,
                max_tokens=max_tokens,
                timeout_s=timeout_s,
            )
            text = strip_ir_wrappers(resp.text).strip()
            raw = dict(resp.raw)
            raw["_debug_prompt"] = {
                "system": system,
                "user": user,
                "window_ir": window_ir,
                "raw_text": resp.text,
                "parsed_text": text,
            }
            candidates.append(RewriteCandidate(text=text, raw=raw))
        return RewriteResult(candidates=candidates)

