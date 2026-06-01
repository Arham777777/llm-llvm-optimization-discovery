from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from src.utils.file_utils import ensure_dir


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass(frozen=True)
class Database:
    path: Path

    def connect(self) -> sqlite3.Connection:
        ensure_dir(self.path.parent)
        conn = sqlite3.connect(str(self.path))
        conn.execute("PRAGMA foreign_keys = ON;")
        return conn

    def init_schema(self, schema_sql: str) -> None:
        with self.connect() as conn:
            conn.executescript(schema_sql)

    def insert_experiment(self, *, exp: dict) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO experiments(id, created_at, input_ir_path, baseline_available, llvm_tools_available, alive2_available, llm_provider, llm_model, config_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    exp["id"],
                    exp.get("created_at", _now_iso()),
                    exp["input_ir_path"],
                    int(exp["baseline_available"]),
                    int(exp["llvm_tools_available"]),
                    int(exp["alive2_available"]),
                    exp["llm_provider"],
                    exp["llm_model"],
                    json.dumps(exp["config"], ensure_ascii=False),
                ),
            )

    def insert_window(self, *, experiment_id: str, w: dict) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT OR IGNORE INTO windows(window_id, experiment_id, module_path, function, block, start_line, end_line, canonical_hash, instructions_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    w["window_id"],
                    experiment_id,
                    w["module_path"],
                    w["function"],
                    w["block"],
                    int(w["start_line"]),
                    int(w["end_line"]),
                    w["canonical_hash"],
                    json.dumps(w["instructions"], ensure_ascii=False),
                ),
            )

    def insert_candidate(self, *, row: dict) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO candidates(
                    id, experiment_id, window_id, created_at, candidate_rank,
                    llm_raw_json, rewrite_json,
                    validation_ok, validation_skipped, validation_reason,
                    cost_total_delta, cost_opcode_delta, cost_inst_delta
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    row["id"],
                    row["experiment_id"],
                    row["window_id"],
                    row.get("created_at", _now_iso()),
                    int(row["candidate_rank"]),
                    json.dumps(row["llm_raw"], ensure_ascii=False),
                    json.dumps(row["rewrite"], ensure_ascii=False),
                    int(row["validation_ok"]),
                    int(row["validation_skipped"]),
                    row["validation_reason"],
                    row.get("cost_total_delta"),
                    row.get("cost_opcode_delta"),
                    row.get("cost_inst_delta"),
                ),
            )

