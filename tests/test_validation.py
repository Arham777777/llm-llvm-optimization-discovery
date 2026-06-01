from __future__ import annotations

from src.validation.llvm_validator import LLVMToolchain, validate_module_text


def test_llvm_validation_gracefully_skips_without_tools():
    ll = """
; ModuleID = 'x'
source_filename = "x.c"

define i32 @f(i32 %x) {
entry:
  %1 = add i32 %x, 0
  ret i32 %1
}
"""
    # bogus tool names -> should skip
    res = validate_module_text(ll, tools=LLVMToolchain(opt="__nope__", llvm_as="__nope__", lli="__nope__"))
    assert res.ok is False
    assert res.skipped is True

