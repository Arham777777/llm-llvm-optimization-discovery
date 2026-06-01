from __future__ import annotations

import json
import random
from dataclasses import asdict, dataclass
from pathlib import Path

from src.benchmarking.report_generator import generate_reports
from src.benchmarking.statistics import BenchmarkStats
from src.cli.experiment_runner import run_optimize_experiment
from src.ir.ir_generator import IRGenConfig, generate_ir
from src.utils.config import ProjectConfig
from src.utils.file_utils import ensure_dir, write_text


@dataclass(frozen=True)
class BenchmarkConfig:
    dataset_dir: Path
    results_dir: Path
    max_files: int = 0  # 0 = no limit
    seed: int = 0


def _list_inputs(dataset_dir: Path) -> list[Path]:
    exts = {".ll", ".c", ".cpp", ".cc"}
    files = [p for p in dataset_dir.rglob("*") if p.is_file() and p.suffix.lower() in exts]
    return sorted(files)


def run_benchmark(*, pcfg: ProjectConfig, bcfg: BenchmarkConfig) -> dict:
    random.seed(bcfg.seed)
    ensure_dir(bcfg.results_dir)

    inputs = _list_inputs(bcfg.dataset_dir)
    if bcfg.max_files and bcfg.max_files > 0:
        inputs = inputs[: bcfg.max_files]

    files_processed = 0
    windows_total = 0
    discoveries_total = 0
    experiment_ids: list[str] = []

    for p in inputs:
        ll_path = p
        if p.suffix.lower() in {".c", ".cpp", ".cc"}:
            # compile source to IR if tool exists
            out_ll = Path("data/raw_ir") / f"{p.stem}.ll"
            try:
                ll_path = generate_ir(p, output_ll=out_ll, cfg=IRGenConfig(clang=pcfg.tools.clang))
            except Exception:
                continue

        try:
            summary = run_optimize_experiment(ll_path, cfg=pcfg)
        except Exception:
            continue

        files_processed += 1
        windows_total += int(summary.get("windows_total", 0))
        discoveries_total += int(summary.get("discoveries_total", 0))
        experiment_ids.append(str(summary.get("experiment_id")))

    stats = BenchmarkStats(
        files_total=len(inputs),
        files_processed=files_processed,
        windows_total=windows_total,
        discoveries_total=discoveries_total,
        experiments_total=len(experiment_ids),
    )

    reports = generate_reports(pcfg.db_path, out_dir=bcfg.results_dir)
    bench_summary = {
        "stats": asdict(stats),
        "experiment_ids": experiment_ids,
        "reports": {"summary_json": str(reports.summary_json), "experiments_csv": str(reports.experiments_csv), "candidates_csv": str(reports.candidates_csv)},
    }
    write_text(Path(bcfg.results_dir) / "benchmark_summary.json", json.dumps(bench_summary, indent=2))
    return bench_summary

