from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml


@dataclass(frozen=True)
class PromptTemplates:
    rewrite_system: str
    rewrite_user: str


def load_prompt_templates(path: str | Path) -> PromptTemplates:
    p = Path(path)
    data = yaml.safe_load(p.read_text(encoding="utf-8"))
    return PromptTemplates(
        rewrite_system=str(data["rewrite_system"]),
        rewrite_user=str(data["rewrite_user"]),
    )


def build_rewrite_prompt(t: PromptTemplates, *, window_ir: str) -> tuple[str, str]:
    user = t.rewrite_user.replace("{{window_ir}}", window_ir)
    return t.rewrite_system, user

