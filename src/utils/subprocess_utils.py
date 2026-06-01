from __future__ import annotations

import os
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence


class SubprocessError(RuntimeError):
    def __init__(self, message: str, *, cmd: Sequence[str], returncode: int, stdout: str, stderr: str):
        super().__init__(message)
        self.cmd = list(cmd)
        self.returncode = returncode
        self.stdout = stdout
        self.stderr = stderr


@dataclass(frozen=True)
class RunResult:
    cmd: list[str]
    returncode: int
    stdout: str
    stderr: str


def run_cmd(
    cmd: Sequence[str],
    *,
    cwd: str | Path | None = None,
    env: dict[str, str] | None = None,
    timeout_s: int | None = None,
    check: bool = True,
) -> RunResult:
    cwd_path = str(cwd) if cwd is not None else None
    merged_env = os.environ.copy()
    if env:
        merged_env.update(env)

    proc = subprocess.run(
        list(cmd),
        cwd=cwd_path,
        env=merged_env,
        text=True,
        capture_output=True,
        timeout=timeout_s,
    )
    res = RunResult(cmd=list(cmd), returncode=proc.returncode, stdout=proc.stdout, stderr=proc.stderr)
    if check and proc.returncode != 0:
        raise SubprocessError(
            f"Command failed (exit {proc.returncode}): {' '.join(cmd)}",
            cmd=cmd,
            returncode=proc.returncode,
            stdout=proc.stdout,
            stderr=proc.stderr,
        )
    return res

