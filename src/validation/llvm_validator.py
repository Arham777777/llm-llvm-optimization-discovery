from __future__ import annotations

import tempfile
from dataclasses import dataclass
from pathlib import Path

from src.utils.subprocess_utils import RunResult, run_cmd


@dataclass(frozen=True)
class LLVMToolchain:
    opt: str
    llvm_as: str
    lli: str


@dataclass(frozen=True)
class LLVMValidationResult:
    ok: bool
    skipped: bool
    reason: str
    verify_stdout: str = ""
    verify_stderr: str = ""
    lli_returncode: int | None = None
    lli_stdout: str = ""
    lli_stderr: str = ""


def _tool_available(tool: str) -> bool:
    try:
        run_cmd([tool, "--version"], timeout_s=10, check=True)
        return True
    except Exception:
        return False


def validate_module_text(
    module_text: str,
    *,
    tools: LLVMToolchain,
    run_lli: bool = True,
    timeout_s: int = 30,
) -> LLVMValidationResult:
    have_opt = _tool_available(tools.opt)
    have_as = _tool_available(tools.llvm_as)
    have_lli = _tool_available(tools.lli) if run_lli else False

    if not (have_opt and have_as):
        return LLVMValidationResult(ok=False, skipped=True, reason="LLVM tools not available (opt/llvm-as)")

    with tempfile.TemporaryDirectory() as td:
        td_path = Path(td)
        ll_path = td_path / "m.ll"
        bc_path = td_path / "m.bc"

        ll_path.write_text(module_text, encoding="utf-8", newline="\n")
        # assemble
        as_res = run_cmd([tools.llvm_as, str(ll_path), "-o", str(bc_path)], timeout_s=timeout_s, check=False)
        if as_res.returncode != 0:
            return LLVMValidationResult(
                ok=False,
                skipped=False,
                reason="llvm-as failed",
                verify_stdout=as_res.stdout,
                verify_stderr=as_res.stderr,
            )
        # LLVM 18+ uses the new pass-manager syntax for opt pipelines.
        ver_res = run_cmd([tools.opt, "-passes=verify", str(bc_path), "-o", str(td_path / "out.bc")], timeout_s=timeout_s, check=False)
        if ver_res.returncode != 0:
            return LLVMValidationResult(
                ok=False,
                skipped=False,
                reason="opt -verify failed",
                verify_stdout=ver_res.stdout,
                verify_stderr=ver_res.stderr,
            )

        if run_lli and have_lli:
            lli_res: RunResult = run_cmd([tools.lli, str(bc_path)], timeout_s=timeout_s, check=False)
            if lli_res.returncode != 0:
                return LLVMValidationResult(
                    ok=False,
                    skipped=False,
                    reason="lli execution failed",
                    verify_stdout=ver_res.stdout,
                    verify_stderr=ver_res.stderr,
                    lli_returncode=lli_res.returncode,
                    lli_stdout=lli_res.stdout,
                    lli_stderr=lli_res.stderr,
                )
            return LLVMValidationResult(
                ok=True,
                skipped=False,
                reason="OK",
                verify_stdout=ver_res.stdout,
                verify_stderr=ver_res.stderr,
                lli_returncode=lli_res.returncode,
                lli_stdout=lli_res.stdout,
                lli_stderr=lli_res.stderr,
            )

        return LLVMValidationResult(ok=True, skipped=False, reason="OK (lli skipped or unavailable)", verify_stdout=ver_res.stdout, verify_stderr=ver_res.stderr)

