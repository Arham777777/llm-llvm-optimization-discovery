from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class BenchmarkStats:
    files_total: int
    files_processed: int
    windows_total: int
    discoveries_total: int
    experiments_total: int

    @property
    def discovery_rate_per_window(self) -> float:
        return (self.discoveries_total / self.windows_total) if self.windows_total else 0.0

