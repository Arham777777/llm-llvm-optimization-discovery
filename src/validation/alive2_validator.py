from __future__ import annotations

import tempfile
from dataclasses import dataclass
from pathlib import Path

from src.utils.subprocess_utils import run_cmd


@dataclass(frozen=True)
class Alive2Result:
    ok: bool
    skipped: bool
    reason: str
    stdout: str = ""
    stderr: str = ""


def _tool_available(tool: str) -> bool:
    try:
        run_cmd([tool, "--help"], timeout_s=10, check=True)
        return True
    except Exception:
        return False


def check_equivalence(
    before_module_text: str,
    after_module_text: str,
    *,
    alive2_path: str,
    timeout_s: int = 60,
) -> Alive2Result:
    if not _tool_available(alive2_path):
        return Alive2Result(ok=False, skipped=True, reason="Alive2 tool not available")

    with tempfile.TemporaryDirectory() as td:
        td_path = Path(td)
        src = td_path / "before.ll"
        tgt = td_path / "after.ll"
        src.write_text(before_module_text, encoding="utf-8", newline="\n")
        tgt.write_text(after_module_text, encoding="utf-8", newline="\n")

        res = run_cmd([alive2_path, str(src), str(tgt)], timeout_s=timeout_s, check=False)
        out = (res.stdout or "") + "\n" + (res.stderr or "")
        ok = "Transformation seems to be correct" in out or "Transformation seems to be correct!" in out
        if res.returncode != 0 and not ok:
            return Alive2Result(ok=False, skipped=False, reason="Alive2 reported failure", stdout=res.stdout, stderr=res.stderr)
        if ok:
            return Alive2Result(ok=True, skipped=False, reason="OK", stdout=res.stdout, stderr=res.stderr)
        return Alive2Result(ok=False, skipped=False, reason="Alive2 inconclusive", stdout=res.stdout, stderr=res.stderr)

