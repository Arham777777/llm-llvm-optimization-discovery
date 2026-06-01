from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from src.utils.file_utils import read_text


@dataclass(frozen=True)
class IRModule:
    path: Path
    text: str


def load_ir(path: str | Path) -> IRModule:
    p = Path(path)
    return IRModule(path=p, text=read_text(p))

