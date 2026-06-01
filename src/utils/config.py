from __future__ import annotations

import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml


_ENV_PATTERN = re.compile(r"^\$\{([A-Z0-9_]+)(?::([^}]*))?\}$")


def _expand_env(value: Any) -> Any:
    if isinstance(value, str):
        m = _ENV_PATTERN.match(value.strip())
        if not m:
            return value
        key = m.group(1)
        default = m.group(2) if m.group(2) is not None else ""
        return os.environ.get(key, default)
    if isinstance(value, list):
        return [_expand_env(v) for v in value]
    if isinstance(value, dict):
        return {k: _expand_env(v) for k, v in value.items()}
    return value


def load_yaml_config(path: str | Path) -> dict[str, Any]:
    p = Path(path)
    data = yaml.safe_load(p.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"Config root must be a mapping: {p}")
    return _expand_env(data)


@dataclass(frozen=True)
class Toolchain:
    clang: str
    opt: str
    llvm_as: str
    llvm_dis: str
    lli: str
    alive2: str


@dataclass(frozen=True)
class ProjectConfig:
    project_name: str
    data_dir: Path
    db_path: Path
    jsonl_log_path: Path
    tools: Toolchain
    raw: dict[str, Any]


def load_project_config(config_path: str | Path) -> ProjectConfig:
    raw = load_yaml_config(config_path)
    tools = raw.get("tools", {})
    proj = raw.get("project", {})
    data_dir = Path(proj.get("data_dir", "data"))
    db_path = Path(proj.get("db_path", "data/results/experiments.sqlite"))
    jsonl = Path(proj.get("jsonl_log_path", "data/results/trace.jsonl"))
    tc = Toolchain(
        clang=str(tools.get("clang", "clang")),
        opt=str(tools.get("opt", "opt")),
        llvm_as=str(tools.get("llvm_as", "llvm-as")),
        llvm_dis=str(tools.get("llvm_dis", "llvm-dis")),
        lli=str(tools.get("lli", "lli")),
        alive2=str(tools.get("alive2", "alive-tv")),
    )
    return ProjectConfig(
        project_name=str(proj.get("name", "CDEL")),
        data_dir=data_dir,
        db_path=db_path,
        jsonl_log_path=jsonl,
        tools=tc,
        raw=raw,
    )

