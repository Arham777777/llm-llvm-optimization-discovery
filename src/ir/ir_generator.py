from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

from src.utils.file_utils import ensure_dir
from src.utils.subprocess_utils import RunResult, run_cmd


class IRGenerationError(RuntimeError):
    pass


@dataclass(frozen=True)
class IRGenConfig:
    clang: str = "clang"
    opt: str = "opt"
    lli: str = "lli"
    clang_flags: tuple[str, ...] = (
        "-S",
        "-emit-llvm",
        "-O0",
        "-Xclang",
        "-disable-O0-optnone",
    )
    opt_O3_flags: tuple[str, ...] = ("-O3",)


def generate_ir(
    input_source: str | Path,
    *,
    output_ll: str | Path,
    cfg: IRGenConfig,
    extra_clang_flags: Sequence[str] = (),
) -> Path:
    src = Path(input_source)
    out = Path(output_ll)
    ensure_dir(out.parent)

    cmd = [cfg.clang, *cfg.clang_flags, *extra_clang_flags, str(src), "-o", str(out)]
    try:
        run_cmd(cmd)
    except Exception as e:  # noqa: BLE001 - wrap with details
        raise IRGenerationError(f"Failed to generate LLVM IR for {src}") from e
    return out


def generate_optimized_ir(
    input_ll: str | Path,
    *,
    output_ll: str | Path,
    cfg: IRGenConfig,
    extra_opt_flags: Sequence[str] = (),
) -> Path:
    inp = Path(input_ll)
    out = Path(output_ll)
    ensure_dir(out.parent)

    cmd = [cfg.opt, *cfg.opt_O3_flags, *extra_opt_flags, str(inp), "-S", "-o", str(out)]
    try:
        run_cmd(cmd)
    except Exception as e:  # noqa: BLE001
        raise IRGenerationError(f"Failed to optimize LLVM IR for {inp}") from e
    return out


def compile_to_executable(
    input_source: str | Path,
    *,
    output_exe: str | Path,
    cfg: IRGenConfig,
    extra_clang_flags: Sequence[str] = (),
) -> Path:
    src = Path(input_source)
    out = Path(output_exe)
    ensure_dir(out.parent)
    cmd = [cfg.clang, str(src), "-O3", *extra_clang_flags, "-o", str(out)]
    try:
        run_cmd(cmd)
    except Exception as e:  # noqa: BLE001
        raise IRGenerationError(f"Failed to compile executable for {src}") from e
    return out


def run_with_lli(input_ll: str | Path, *, cfg: IRGenConfig, args: Sequence[str] = ()) -> RunResult:
    inp = Path(input_ll)
    cmd = [cfg.lli, str(inp), *args]
    return run_cmd(cmd, check=False)

