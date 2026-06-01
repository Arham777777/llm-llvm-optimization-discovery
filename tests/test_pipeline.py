from __future__ import annotations

from pathlib import Path

from src.utils.config import load_project_config


def test_config_loads():
    cfg = load_project_config(Path("configs/config.yaml"))
    assert cfg.project_name
    assert cfg.db_path.as_posix().endswith("data/results/experiments.sqlite")

