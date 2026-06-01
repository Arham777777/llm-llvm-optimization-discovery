from __future__ import annotations

import json
import uuid
from dataclasses import dataclass
from pathlib import Path

from src.optimization.llvm_baseline import BaselineConfig, baseline_optimize_text
from src.utils.file_utils import ensure_dir, read_text, write_text
from src.utils.subprocess_utils import run_cmd


@dataclass(frozen=True)
class DatasetPair:
    id: str
    source_path: str
    before_ir: str
    after_ir: str
    baseline_opt_level: str


def _tool_available(tool: str) -> bool:
    try:
        run_cmd([tool, "--version"], timeout_s=10, check=True)
        return True
    except Exception:
        return False


def build_dataset_from_ll(
    inputs: list[Path],
    *,
    out_jsonl: Path,
    opt_path: str = "opt",
    opt_level_flags: tuple[str, ...] = ("-O3",),
) -> dict:
    ensure_dir(out_jsonl.parent)
    available = _tool_available(opt_path)
    pairs: list[DatasetPair] = []

    for p in inputs:
        before = read_text(p)
        if available:
            after = baseline_optimize_text(before, cfg=BaselineConfig(opt=opt_path, flags=opt_level_flags))
        else:
            # without opt we cannot build true before/after; skip
            continue
        pairs.append(
            DatasetPair(
                id=str(uuid.uuid4()),
                source_path=str(p),
                before_ir=before,
                after_ir=after,
                baseline_opt_level=" ".join(opt_level_flags),
            )
        )

    lines = [json.dumps(pair.__dict__, ensure_ascii=False) for pair in pairs]
    write_text(out_jsonl, "\n".join(lines) + ("\n" if lines else ""))
    return {"pairs_total": len(pairs), "out_jsonl": str(out_jsonl), "opt_available": available}

