from __future__ import annotations

import re
from dataclasses import dataclass


_RE_SSA = re.compile(r"%[\w$._]+")
_RE_WS = re.compile(r"\s+")


@dataclass(frozen=True)
class CanonicalizeResult:
    text: str
    mapping: dict[str, str]


def canonicalize_window(lines: list[str]) -> CanonicalizeResult:
    """
    Deterministically rename SSA registers in order of first appearance to %v0, %v1, ...
    Also normalize whitespace for stable matching/deduping.
    """
    mapping: dict[str, str] = {}
    next_id = 0

    def repl(m: re.Match[str]) -> str:
        nonlocal next_id
        tok = m.group(0)
        if tok not in mapping:
            mapping[tok] = f"%v{next_id}"
            next_id += 1
        return mapping[tok]

    out_lines: list[str] = []
    for line in lines:
        s = line.strip()
        s = _RE_WS.sub(" ", s)
        s = _RE_SSA.sub(repl, s)
        out_lines.append(s)
    return CanonicalizeResult(text="\n".join(out_lines), mapping=mapping)


def strip_ir_wrappers(model_output: str) -> str:
    """
    Remove common markdown/codefence wrappers from LLM output.
    """
    s = model_output.strip()
    if s.startswith("```"):
        # remove first fence line
        parts = s.splitlines()
        if parts and parts[0].startswith("```"):
            parts = parts[1:]
        # remove last fence line if present
        if parts and parts[-1].strip().startswith("```"):
            parts = parts[:-1]
        s = "\n".join(parts).strip()
    return s

