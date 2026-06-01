from __future__ import annotations

from pathlib import Path

import typer

from src.ir.ir_generator import IRGenConfig, generate_ir, generate_optimized_ir
from src.ir.ir_loader import load_ir
from src.ir.window_extractor import extract_windows, save_windows_jsonl
from src.utils.config import ProjectConfig
from src.cli.experiment_runner import run_optimize_experiment


app = typer.Typer(add_completion=False)


@app.command("generate-ir")
def cmd_generate_ir(
    input: Path = typer.Option(..., "--input", exists=True, dir_okay=False),
    output: Path = typer.Option(Path("data/raw_ir/out.ll"), "--output"),
):
    cfg = IRGenConfig()
    out = generate_ir(input, output_ll=output, cfg=cfg)
    typer.echo(str(out))


@app.command("optimize-ir")
def cmd_optimize_ir(
    input: Path = typer.Option(..., "--input", exists=True, dir_okay=False),
    output: Path = typer.Option(Path("data/optimized_ir/out_O3.ll"), "--output"),
):
    cfg = IRGenConfig()
    out = generate_optimized_ir(input, output_ll=output, cfg=cfg)
    typer.echo(str(out))


@app.command("extract-windows")
def cmd_extract_windows(
    input: Path = typer.Option(..., "--input", exists=True, dir_okay=False),
    out_jsonl: Path = typer.Option(Path("data/windows/windows.jsonl"), "--out"),
):
    mod = load_ir(input)
    windows = extract_windows(mod)
    save_windows_jsonl(windows, out_jsonl)
    typer.echo(f"{len(windows)} windows -> {out_jsonl}")


@app.command("optimize")
def cmd_optimize(
    input: Path = typer.Option(..., "--input", exists=True, dir_okay=False),
    config: Path = typer.Option(Path("configs/config.yaml"), "--config"),
):
    from src.utils.config import load_project_config

    pcfg: ProjectConfig = load_project_config(config)
    summary = run_optimize_experiment(input, cfg=pcfg)
    typer.echo(str(summary))


@app.command("benchmark")
def cmd_benchmark(
    dataset: Path = typer.Option(Path("data/benchmark_programs"), "--dataset", exists=True, file_okay=False),
    config: Path = typer.Option(Path("configs/config.yaml"), "--config"),
):
    from src.benchmarking.benchmark_runner import BenchmarkConfig, run_benchmark
    from src.utils.config import load_project_config

    pcfg: ProjectConfig = load_project_config(config)
    raw = pcfg.raw
    bcfg = BenchmarkConfig(
        dataset_dir=dataset,
        results_dir=Path(raw["benchmarking"]["results_dir"]),
        max_files=int(raw["benchmarking"]["max_files"]),
        seed=int(raw.get("project", {}).get("seed", 0)),
    )
    out = run_benchmark(pcfg=pcfg, bcfg=bcfg)
    typer.echo(str(out))


@app.command("build-dataset")
def cmd_build_dataset(
    dataset: Path = typer.Option(Path("data/benchmark_programs"), "--dataset", exists=True, file_okay=False),
    out_jsonl: Path = typer.Option(Path("data/datasets/baseline_pairs.jsonl"), "--out"),
    config: Path = typer.Option(Path("configs/config.yaml"), "--config"),
):
    from src.benchmarking.dataset_builder import build_dataset_from_ll
    from src.utils.config import load_project_config

    pcfg: ProjectConfig = load_project_config(config)
    ll_files = sorted([p for p in dataset.rglob("*.ll") if p.is_file()])
    res = build_dataset_from_ll(ll_files, out_jsonl=out_jsonl, opt_path=pcfg.tools.opt)
    typer.echo(str(res))


@app.command("report")
def cmd_report(
    config: Path = typer.Option(Path("configs/config.yaml"), "--config"),
    out_dir: Path = typer.Option(Path("data/results"), "--out-dir"),
):
    from src.benchmarking.report_generator import generate_reports
    from src.utils.config import load_project_config

    pcfg: ProjectConfig = load_project_config(config)
    paths = generate_reports(pcfg.db_path, out_dir=out_dir)
    typer.echo(f"summary={paths.summary_json} experiments={paths.experiments_csv} candidates={paths.candidates_csv}")


@app.command("stats")
def cmd_stats(
    config: Path = typer.Option(Path("configs/config.yaml"), "--config"),
):
    from src.cli.stats import compute_stats
    from src.utils.config import load_project_config

    pcfg: ProjectConfig = load_project_config(config)
    s = compute_stats(pcfg.db_path)
    typer.echo(
        "\n".join(
            [
                f"experiments: {s.experiments}",
                f"windows: {s.windows}",
                f"candidates: {s.candidates}",
                f"validated_ok: {s.validated_ok}",
                f"skipped: {s.skipped}",
                f"discoveries (validated & improved): {s.discoveries}",
            ]
        )
    )

