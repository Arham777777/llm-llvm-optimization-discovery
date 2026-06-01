from __future__ import annotations

from dataclasses import dataclass

from src.validation.alive2_validator import Alive2Result, check_equivalence
from src.validation.llvm_validator import LLVMToolchain, LLVMValidationResult, validate_module_text


@dataclass(frozen=True)
class ValidationConfig:
    llvm_verify: bool = True
    llvm_run_with_lli: bool = True
    alive2_equivalence: bool = True
    alive2_timeout_s: int = 60
    llvm_timeout_s: int = 30


@dataclass(frozen=True)
class FullValidationResult:
    ok: bool
    skipped: bool
    reason: str
    llvm: LLVMValidationResult | None = None
    alive2: Alive2Result | None = None


def validate_before_after(
    before_module_text: str,
    after_module_text: str,
    *,
    llvm_tools: LLVMToolchain,
    alive2_path: str,
    cfg: ValidationConfig,
) -> FullValidationResult:
    llvm_res: LLVMValidationResult | None = None
    if cfg.llvm_verify:
        llvm_res = validate_module_text(
            after_module_text,
            tools=llvm_tools,
            run_lli=cfg.llvm_run_with_lli,
            timeout_s=cfg.llvm_timeout_s,
        )
        if not llvm_res.ok:
            return FullValidationResult(ok=False, skipped=llvm_res.skipped, reason=f"LLVM validation failed: {llvm_res.reason}", llvm=llvm_res)

    alive_res: Alive2Result | None = None
    if cfg.alive2_equivalence:
        alive_res = check_equivalence(
            before_module_text,
            after_module_text,
            alive2_path=alive2_path,
            timeout_s=cfg.alive2_timeout_s,
        )
        if not alive_res.ok:
            return FullValidationResult(ok=False, skipped=alive_res.skipped, reason=f"Alive2 failed: {alive_res.reason}", llvm=llvm_res, alive2=alive_res)

    return FullValidationResult(ok=True, skipped=False, reason="OK", llvm=llvm_res, alive2=alive_res)

