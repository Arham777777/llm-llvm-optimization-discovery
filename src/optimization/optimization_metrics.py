from __future__ import annotations

from dataclasses import dataclass

from src.optimization.cost_model import Cost, compare_costs, compute_cost


@dataclass(frozen=True)
class OptimizationMetrics:
    before: Cost
    after: Cost
    deltas: dict[str, int]


def measure(before_lines: list[str], after_lines: list[str]) -> OptimizationMetrics:
    b = compute_cost(before_lines)
    a = compute_cost(after_lines)
    return OptimizationMetrics(before=b, after=a, deltas=compare_costs(b, a))

