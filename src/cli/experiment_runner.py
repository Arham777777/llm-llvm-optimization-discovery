from __future__ import annotations

import json
import random
import uuid
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

from src.ir.ir_loader import load_ir
from src.ir.window_extractor import extract_windows
from src.llm.ollama_model import OllamaConfig, OllamaModel
from src.llm.openai_model import OpenAIChatModel, OpenAIConfig
from src.llm.prompt_builder import load_prompt_templates
from src.llm.rewrite_engine import RewriteEngine
from src.optimization.missed_optimizer_detector import detect_and_evaluate_candidates
from src.storage.database import Database
from src.storage.json_logger import JsonlLogger
from src.utils.config import ProjectConfig
from src.validation.equivalence_checker import ValidationConfig
from src.validation.llvm_validator import LLVMToolchain


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _tool_available(tool: str) -> bool:
    from src.utils.subprocess_utils import run_cmd

    try:
        run_cmd([tool, "--version"], timeout_s=10, check=True)
        return True
    except Exception:
        return False


def run_optimize_experiment(input_ll: str | Path, *, cfg: ProjectConfig) -> dict:
    raw = cfg.raw
    tools = cfg.tools

    # Reproducibility: seed all local RNG usage in pipeline.
    seed = int(raw.get("project", {}).get("seed", 0))
    random.seed(seed)

    prompt_templates = load_prompt_templates("configs/prompt_templates.yaml")
    llm_cfg = raw["llm"]
    provider = llm_cfg["provider"]
    model_name = llm_cfg["model"]
    if provider == "openai":
        model = OpenAIChatModel(OpenAIConfig(model=model_name))
    elif provider == "ollama":
        model = OllamaModel(OllamaConfig(model=model_name))
    else:
        raise ValueError(f"Unknown LLM provider: {provider}")

    engine = RewriteEngine(model=model, templates=prompt_templates)

    llvm_tools = LLVMToolchain(opt=tools.opt, llvm_as=tools.llvm_as, lli=tools.lli)
    val_cfg = ValidationConfig(
        llvm_verify=bool(raw["validation"]["llvm_verify"]),
        llvm_run_with_lli=bool(raw["validation"]["llvm_run_with_lli"]),
        alive2_equivalence=bool(raw["validation"]["alive2_equivalence"]),
        alive2_timeout_s=int(raw["validation"]["alive2_timeout_s"]),
    )

    window_cfg = {
        "min_insts": int(raw["ir"]["window"]["min_instructions"]),
        "max_insts": int(raw["ir"]["window"]["max_instructions"]),
        "default_insts": int(raw["ir"]["window"]["default_instructions"]),
        "opcode_allowlist": list(raw["ir"]["window"]["opcode_allowlist"] or []),
        "opcode_denylist": list(raw["ir"]["window"]["opcode_denylist"] or []),
        "dedupe": bool(raw["ir"]["window"]["dedupe"]),
        "canonicalize": bool(raw["ir"]["window"]["canonicalize"]),
    }

    exp_id = str(uuid.uuid4())
    baseline_ok = _tool_available(tools.opt)
    llvm_ok = _tool_available(tools.opt) and _tool_available(tools.llvm_as)
    alive_ok = _tool_available(tools.alive2)

    db = Database(path=cfg.db_path)
    schema = Path("src/storage/schema.sql").read_text(encoding="utf-8")
    db.init_schema(schema)

    jlog = JsonlLogger(path=cfg.jsonl_log_path)
    exp_row = {
        "id": exp_id,
        "created_at": _now_iso(),
        "input_ir_path": str(input_ll),
        "baseline_available": baseline_ok,
        "llvm_tools_available": llvm_ok,
        "alive2_available": alive_ok,
        "llm_provider": provider,
        "llm_model": model_name,
        "config": raw,
    }
    db.insert_experiment(exp=exp_row)
    jlog.log("experiment_started", {"experiment": exp_row})

    debug_events: list[dict] = []
    windows, evals, baseline_available = detect_and_evaluate_candidates(
        input_ll,
        baseline_opt_path=tools.opt,
        rewrite_engine=engine,
        llvm_tools=llvm_tools,
        alive2_path=tools.alive2,
        validation_cfg=val_cfg,
        window_cfg=window_cfg,
        llm_cfg=llm_cfg,
        evaluate_non_missed_windows=bool(raw["optimization"].get("evaluate_non_missed_windows_for_demo", False)),
        debug_events=debug_events,
    )

    for event in debug_events:
        jlog.log("debug_candidate_trace", {"experiment_id": exp_id, **event})

    for w in windows:
        db.insert_window(experiment_id=exp_id, w=w.__dict__)

    discoveries_total = 0
    for ev in evals:
        cost_total = None
        cost_opcode = None
        cost_inst = None
        if ev.metrics is not None:
            cost_total = int(ev.metrics.deltas["total_delta"])
            cost_opcode = int(ev.metrics.deltas["opcode_cost_delta"])
            cost_inst = int(ev.metrics.deltas["instruction_count_delta"])
            if ev.validation_ok and cost_total > 0 and ev.missed_by_llvm:
                discoveries_total += 1

        row = {
            "id": str(uuid.uuid4()),
            "experiment_id": exp_id,
            "window_id": ev.window.window_id,
            "created_at": _now_iso(),
            "candidate_rank": int(ev.candidate_rank),
            "llm_raw": ev.llm_raw,
            "rewrite": ev.rewrite_lines,
            "validation_ok": bool(ev.validation_ok),
            "validation_skipped": bool(ev.validation_skipped),
            "validation_reason": str(ev.validation_reason),
            "cost_total_delta": cost_total,
            "cost_opcode_delta": cost_opcode,
            "cost_inst_delta": cost_inst,
        }
        db.insert_candidate(row=row)
        jlog.log(
            "candidate_evaluated",
            {
                "experiment_id": exp_id,
                "window_id": ev.window.window_id,
                "candidate_rank": ev.candidate_rank,
                "validation_ok": ev.validation_ok,
                "validation_skipped": ev.validation_skipped,
                "validation_reason": ev.validation_reason,
                "missed_by_llvm": ev.missed_by_llvm,
                "cost_total_delta": cost_total,
            },
        )

    jlog.log(
        "experiment_finished",
        {
            "experiment_id": exp_id,
            "windows_total": len(windows),
            "baseline_available": baseline_available,
            "candidates_total": len(evals),
            "discoveries_total": discoveries_total,
            "debug_events_total": len(debug_events),
        },
    )

    return {
        "experiment_id": exp_id,
        "windows_total": len(windows),
        "candidates_total": len(evals),
        "discoveries_total": discoveries_total,
    }

