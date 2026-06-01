from __future__ import annotations

from src.ir.ir_parser import parse_module
from src.ir.window_extractor import extract_windows
from src.ir.ir_loader import IRModule


def test_parse_and_extract_windows():
    ll = """
; ModuleID = 'x'
source_filename = "x.c"

define i32 @f(i32 %x, i32 %y) {
entry:
  %1 = add i32 %x, 0
  %2 = add i32 %1, %y
  %3 = sub i32 %2, %y
  ret i32 %3
}
"""
    mod = parse_module(ll)
    assert len(mod.functions) == 1
    assert mod.functions[0].name == "f"

    windows = extract_windows(IRModule(path=__import__("pathlib").Path("mem.ll"), text=ll), min_insts=2, max_insts=5, default_insts=3)
    assert len(windows) >= 1
    w = windows[0]
    assert w.function == "f"
    assert any("add i32" in x for x in w.instructions)

