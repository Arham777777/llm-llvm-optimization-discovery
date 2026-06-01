from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from src.utils.file_utils import ensure_dir


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass(frozen=True)
class JsonlLogger:
    path: Path

    def log(self, event: str, payload: dict) -> None:
        ensure_dir(self.path.parent)
        rec = {"ts": _now_iso(), "event": event, "payload": payload}
        with self.path.open("a", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

