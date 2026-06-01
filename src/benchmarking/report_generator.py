from __future__ import annotations

import json
import sqlite3
from dataclasses import asdict, dataclass
from pathlib import Path

import pandas as pd

from src.utils.file_utils import ensure_dir, write_text


@dataclass(frozen=True)
class ReportPaths:
    summary_json: Path
    candidates_csv: Path
    experiments_csv: Path


def _fetch_df(conn: sqlite3.Connection, query: str) -> pd.DataFrame:
    return pd.read_sql_query(query, conn)


def generate_reports(db_path: str | Path, *, out_dir: str | Path) -> ReportPaths:
    out = Path(out_dir)
    ensure_dir(out)
    dbp = Path(db_path)

    with sqlite3.connect(str(dbp)) as conn:
        exp = _fetch_df(conn, "SELECT * FROM experiments ORDER BY created_at DESC")
        win = _fetch_df(conn, "SELECT * FROM windows")
        cand = _fetch_df(conn, "SELECT * FROM candidates ORDER BY created_at DESC")

    exp_csv = out / "experiments.csv"
    cand_csv = out / "candidates.csv"
    exp.to_csv(exp_csv, index=False)
    cand.to_csv(cand_csv, index=False)

    summary = {
        "experiments_total": int(len(exp)),
        "windows_total": int(len(win)),
        "candidates_total": int(len(cand)),
        "validated_candidates_total": int((cand["validation_ok"] == 1).sum()) if len(cand) else 0,
        "skipped_candidates_total": int((cand["validation_skipped"] == 1).sum()) if len(cand) else 0,
    }
    summary_path = out / "summary.json"
    write_text(summary_path, json.dumps(summary, indent=2))

    return ReportPaths(summary_json=summary_path, candidates_csv=cand_csv, experiments_csv=exp_csv)

