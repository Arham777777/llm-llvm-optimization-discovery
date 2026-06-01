from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class SyntaxCheckResult:
    ok: bool
    reason: str


def basic_llvm_window_sanity(lines: list[str]) -> SyntaxCheckResult:
    """
    Fast, local sanity checks on a window rewrite. This is NOT a substitute for llvm-as/opt verification.
    """
    if not lines:
        return SyntaxCheckResult(ok=False, reason="Empty rewrite")
    if any("define " in ln or "declare " in ln or "target " in ln for ln in lines):
        return SyntaxCheckResult(ok=False, reason="Rewrite must be window-only instructions")
    if any(ln.strip().startswith(";") for ln in lines):
        return SyntaxCheckResult(ok=False, reason="Rewrite must not contain comments")
    if any("{" in ln or "}" in ln for ln in lines):
        return SyntaxCheckResult(ok=False, reason="Rewrite must not contain braces")
    return SyntaxCheckResult(ok=True, reason="OK")

