from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

from src.utils.file_utils import ensure_dir, read_text, write_text
from src.utils.subprocess_utils import run_cmd


@dataclass(frozen=True)
class BaselineConfig:
    opt: str = "opt"
    flags: tuple[str, ...] = ("-O3",)


def baseline_optimize_ll(input_ll: str | Path, *, output_ll: str | Path, cfg: BaselineConfig, extra_flags: Sequence[str] = ()) -> Path:
    inp = Path(input_ll)
    out = Path(output_ll)
    ensure_dir(out.parent)
    res = run_cmd([cfg.opt, *cfg.flags, *extra_flags, str(inp), "-S", "-o", str(out)], check=False)
    if res.returncode != 0:
        raise RuntimeError(f"opt baseline failed: {res.stderr}")
    return out


def baseline_optimize_text(module_text: str, *, cfg: BaselineConfig) -> str:
    import tempfile

    with tempfile.TemporaryDirectory() as td:
        td_path = Path(td)
        inp = td_path / "in.ll"
        out = td_path / "out.ll"
        inp.write_text(module_text, encoding="utf-8", newline="\n")
        baseline_optimize_ll(inp, output_ll=out, cfg=cfg)
        return read_text(out)

