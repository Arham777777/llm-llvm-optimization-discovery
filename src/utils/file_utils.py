from __future__ import annotations

import hashlib
from pathlib import Path


def ensure_dir(path: str | Path) -> Path:
    p = Path(path)
    p.mkdir(parents=True, exist_ok=True)
    return p


def write_text(path: str | Path, content: str) -> Path:
    p = Path(path)
    ensure_dir(p.parent)
    p.write_text(content, encoding="utf-8", newline="\n")
    return p


def read_text(path: str | Path) -> str:
    return Path(path).read_text(encoding="utf-8")


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()

