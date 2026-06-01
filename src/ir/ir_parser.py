from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Iterable


@dataclass(frozen=True)
class IRInstruction:
    text: str
    line_start: int  # 1-indexed
    line_end: int  # 1-indexed
    opcode: str | None
    defines: str | None  # e.g. "%3"
    uses: tuple[str, ...]  # e.g. ("%x", "%y")


@dataclass(frozen=True)
class BasicBlock:
    label: str
    instructions: tuple[IRInstruction, ...]
    line_start: int
    line_end: int


@dataclass(frozen=True)
class FunctionIR:
    name: str
    header: str
    blocks: tuple[BasicBlock, ...]
    line_start: int
    line_end: int


@dataclass(frozen=True)
class ParsedModule:
    functions: tuple[FunctionIR, ...]


_RE_FUNC_HDR = re.compile(r"^\s*define\b.*@([A-Za-z$._][\w$._]*)\s*\(.*\)\s*\{")
_RE_BLOCK = re.compile(r"^\s*([A-Za-z$._][\w$._]*):\s*(?:;.*)?$")
_RE_COMMENT_ONLY = re.compile(r"^\s*;\s*.*$")
_RE_EMPTY = re.compile(r"^\s*$")
_RE_META = re.compile(r"^\s*!\d+\s*=\s*.*$")

_RE_SSA_DEF = re.compile(r"^\s*(%[\w$._]+)\s*=\s*(.+)$")
_RE_OPCODE = re.compile(r"^\s*([a-zA-Z][a-zA-Z0-9_.-]*)\b")
_RE_SSA_USE = re.compile(r"(%[\w$._]+)")


def _is_non_instruction(line: str) -> bool:
    return bool(_RE_EMPTY.match(line) or _RE_COMMENT_ONLY.match(line) or _RE_META.match(line))


def _parse_instruction(line: str, line_no: int) -> IRInstruction | None:
    if _is_non_instruction(line):
        return None
    stripped = line.strip()
    if stripped.startswith("attributes ") or stripped.startswith("declare ") or stripped.startswith("source_filename"):
        return None
    if stripped.startswith("target "):
        return None
    if stripped == "}" or stripped.endswith("{"):
        return None
    if _RE_BLOCK.match(line):
        return None

    defines: str | None = None
    rhs = stripped
    mdef = _RE_SSA_DEF.match(stripped)
    if mdef:
        defines = mdef.group(1)
        rhs = mdef.group(2).strip()

    mop = _RE_OPCODE.match(rhs)
    opcode = mop.group(1) if mop else None

    uses = tuple(u for u in _RE_SSA_USE.findall(rhs) if u != defines)
    return IRInstruction(
        text=stripped,
        line_start=line_no,
        line_end=line_no,
        opcode=opcode,
        defines=defines,
        uses=uses,
    )


def parse_module(text: str) -> ParsedModule:
    lines = text.splitlines()
    functions: list[FunctionIR] = []

    in_func = False
    func_name = ""
    func_header = ""
    func_start = 0
    blocks: list[BasicBlock] = []
    cur_block_label = "entry"
    cur_block_start = 0
    cur_instrs: list[IRInstruction] = []

    def flush_block(end_line: int) -> None:
        nonlocal cur_instrs, cur_block_start, cur_block_label, blocks
        if cur_block_start == 0:
            return
        blocks.append(
            BasicBlock(
                label=cur_block_label,
                instructions=tuple(cur_instrs),
                line_start=cur_block_start,
                line_end=end_line,
            )
        )
        cur_instrs = []
        cur_block_start = 0

    def flush_func(end_line: int) -> None:
        nonlocal blocks, func_name, func_header, func_start
        if not in_func:
            return
        flush_block(end_line)
        functions.append(
            FunctionIR(
                name=func_name,
                header=func_header,
                blocks=tuple(blocks),
                line_start=func_start,
                line_end=end_line,
            )
        )
        blocks = []

    for i, line in enumerate(lines, start=1):
        mfunc = _RE_FUNC_HDR.match(line)
        if mfunc and not in_func:
            in_func = True
            func_name = mfunc.group(1)
            func_header = line.rstrip("\n")
            func_start = i
            cur_block_label = "entry"
            cur_block_start = i + 1
            cur_instrs = []
            continue

        if in_func:
            if line.strip() == "}":
                flush_func(i)
                in_func = False
                func_name = ""
                func_header = ""
                func_start = 0
                cur_block_label = "entry"
                cur_block_start = 0
                cur_instrs = []
                continue

            mblk = _RE_BLOCK.match(line)
            if mblk:
                # close previous block at line-1
                flush_block(i - 1)
                cur_block_label = mblk.group(1)
                cur_block_start = i + 1
                cur_instrs = []
                continue

            ins = _parse_instruction(line, i)
            if ins:
                cur_instrs.append(ins)

    return ParsedModule(functions=tuple(functions))


def iter_instructions(mod: ParsedModule) -> Iterable[tuple[FunctionIR, BasicBlock, IRInstruction]]:
    for fn in mod.functions:
        for bb in fn.blocks:
            for ins in bb.instructions:
                yield fn, bb, ins

