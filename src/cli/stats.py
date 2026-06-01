from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class StatsSummary:
    experiments: int
    windows: int
    candidates: int
    validated_ok: int
    skipped: int
    discoveries: int


def compute_stats(db_path: str | Path) -> StatsSummary:
    dbp = Path(db_path)
    if not dbp.exists():
        return StatsSummary(experiments=0, windows=0, candidates=0, validated_ok=0, skipped=0, discoveries=0)

    with sqlite3.connect(str(dbp)) as conn:
        exp = conn.execute("SELECT COUNT(*) FROM experiments").fetchone()[0]
        win = conn.execute("SELECT COUNT(*) FROM windows").fetchone()[0]
        cand = conn.execute("SELECT COUNT(*) FROM candidates").fetchone()[0]
        ok = conn.execute("SELECT COUNT(*) FROM candidates WHERE validation_ok = 1").fetchone()[0]
        sk = conn.execute("SELECT COUNT(*) FROM candidates WHERE validation_skipped = 1").fetchone()[0]
        disc = conn.execute("SELECT COUNT(*) FROM candidates WHERE validation_ok = 1 AND cost_total_delta IS NOT NULL AND cost_total_delta > 0").fetchone()[0]

    return StatsSummary(
        experiments=int(exp),
        windows=int(win),
        candidates=int(cand),
        validated_ok=int(ok),
        skipped=int(sk),
        discoveries=int(disc),
    )

