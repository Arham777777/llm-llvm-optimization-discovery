from __future__ import annotations

from dataclasses import dataclass


DEFAULT_OPCODE_COST: dict[str, int] = {
    "add": 1,
    "sub": 1,
    "and": 1,
    "or": 1,
    "xor": 1,
    "shl": 1,
    "lshr": 1,
    "ashr": 1,
    "icmp": 1,
    "select": 2,
    "mul": 3,
    "sdiv": 12,
    "udiv": 12,
    "srem": 14,
    "urem": 14,
}


@dataclass(frozen=True)
class Cost:
    instruction_count: int
    opcode_cost: int

    @property
    def total(self) -> int:
        return self.instruction_count + self.opcode_cost


def _opcode_of(line: str) -> str | None:
    s = line.strip()
    if not s or s.startswith(";"):
        return None
    if "=" in s:
        s = s.split("=", 1)[1].strip()
    op = s.split(" ", 1)[0].strip()
    return op.lower() if op else None


def compute_cost(lines: list[str], *, opcode_costs: dict[str, int] | None = None) -> Cost:
    costs = opcode_costs or DEFAULT_OPCODE_COST
    ops = [_opcode_of(ln) for ln in lines]
    ops = [o for o in ops if o]
    opcode_cost = sum(costs.get(o, 2) for o in ops)
    return Cost(instruction_count=len(ops), opcode_cost=opcode_cost)


def compare_costs(before: Cost, after: Cost) -> dict[str, int]:
    return {
        "instruction_count_delta": before.instruction_count - after.instruction_count,
        "opcode_cost_delta": before.opcode_cost - after.opcode_cost,
        "total_delta": before.total - after.total,
    }

