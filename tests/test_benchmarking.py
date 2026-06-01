from __future__ import annotations

from pathlib import Path

from src.benchmarking.report_generator import generate_reports
from src.storage.database import Database


def test_report_generation_empty_db(tmp_path: Path):
    dbp = tmp_path / "t.sqlite"
    schema = Path("src/storage/schema.sql").read_text(encoding="utf-8")
    Database(path=dbp).init_schema(schema)
    out = tmp_path / "out"
    paths = generate_reports(dbp, out_dir=out)
    assert paths.summary_json.exists()

