from __future__ import annotations

import json
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

from src.ir.canonicalizer import canonicalize_window
from src.ir.ir_loader import IRModule
from src.ir.ir_parser import BasicBlock, FunctionIR, IRInstruction, ParsedModule, parse_module
from src.utils.file_utils import ensure_dir, sha256_text, write_text


@dataclass(frozen=True)
class Window:
    window_id: str
    module_path: str
    function: str
    block: str
    start_line: int
    end_line: int
    instructions: list[str]
    inputs: list[str]
    outputs: list[str]
    canonical: str
    canonical_hash: str


def _filter_opcode(opcode: str | None, allow: set[str] | None, deny: set[str] | None) -> bool:
    if opcode is None:
        return False
    op = opcode.lower()
    if deny and op in deny:
        return False
    if allow and len(allow) > 0 and op not in allow:
        return False
    return True


def _ssa_deps_for_window(instrs: list[IRInstruction]) -> tuple[list[str], list[str]]:
    defs: set[str] = {i.defines for i in instrs if i.defines}
    uses: set[str] = set()
    for i in instrs:
        uses.update(i.uses)
    inputs = sorted(u for u in uses if u not in defs)
    outputs = sorted(d for d in defs if any(d in i.uses for i in instrs))
    # outputs is conservative; still useful metadata
    return inputs, outputs


def extract_windows(
    module: IRModule,
    *,
    min_insts: int = 3,
    max_insts: int = 8,
    default_insts: int = 6,
    opcode_allowlist: list[str] | None = None,
    opcode_denylist: list[str] | None = None,
    dedupe: bool = True,
    canonicalize: bool = True,
) -> list[Window]:
    parsed = parse_module(module.text)
    allow = set([o.lower() for o in opcode_allowlist or []])
    deny = set([o.lower() for o in opcode_denylist or []])

    seen: set[str] = set()
    windows: list[Window] = []

    for fn in parsed.functions:
        for bb in fn.blocks:
            bb_instrs = list(bb.instructions)
            if not bb_instrs:
                continue

            for idx, ins in enumerate(bb_instrs):
                if not _filter_opcode(ins.opcode, allow, deny):
                    continue

                # SSA-aware expansion: start at idx, then expand left to include local defs for used regs.
                target_size = default_insts
                left = idx
                right = min(len(bb_instrs), idx + target_size)

                def_map: dict[str, int] = {}
                for j, ii in enumerate(bb_instrs):
                    if ii.defines:
                        def_map[ii.defines] = j

                changed = True
                while changed:
                    changed = False
                    window_instrs = bb_instrs[left:right]
                    needed: set[str] = set()
                    defs_in_window: set[str] = {w.defines for w in window_instrs if w.defines}
                    for w in window_instrs:
                        for u in w.uses:
                            if u not in defs_in_window:
                                needed.add(u)
                    # pull in defs from the left if available in this block
                    for u in sorted(needed):
                        if u in def_map:
                            pos = def_map[u]
                            if pos < left and (right - pos) <= max_insts:
                                left = pos
                                changed = True
                    # also cap size
                    if right - left > max_insts:
                        left = max(0, right - max_insts)

                # ensure min size; try to extend right if possible
                if right - left < min_insts:
                    right = min(len(bb_instrs), left + min_insts)
                if right - left > max_insts:
                    continue

                win_instrs = bb_instrs[left:right]
                instructions = [w.text for w in win_instrs]

                canon = canonicalize_window(instructions).text if canonicalize else "\n".join(instructions)
                h = sha256_text(canon)
                if dedupe and h in seen:
                    continue
                seen.add(h)

                inputs, outputs = _ssa_deps_for_window(win_instrs)
                windows.append(
                    Window(
                        window_id=str(uuid.uuid4()),
                        module_path=str(module.path),
                        function=fn.name,
                        block=bb.label,
                        start_line=win_instrs[0].line_start,
                        end_line=win_instrs[-1].line_end,
                        instructions=instructions,
                        inputs=inputs,
                        outputs=outputs,
                        canonical=canon,
                        canonical_hash=h,
                    )
                )

    return windows


def save_windows_jsonl(windows: Iterable[Window], out_path: str | Path) -> Path:
    p = Path(out_path)
    ensure_dir(p.parent)
    lines = []
    for w in windows:
        lines.append(json.dumps(w.__dict__, ensure_ascii=False))
    return write_text(p, "\n".join(lines) + ("\n" if lines else ""))

