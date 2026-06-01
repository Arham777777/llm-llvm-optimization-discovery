from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from src.ir.canonicalizer import canonicalize_window, strip_ir_wrappers
from src.ir.ir_loader import load_ir
from src.ir.window_extractor import Window, extract_windows
from src.llm.rewrite_engine import RewriteEngine
from src.optimization.optimization_metrics import OptimizationMetrics, measure
from src.validation.equivalence_checker import FullValidationResult, ValidationConfig, validate_before_after
from src.validation.llvm_validator import LLVMToolchain


@dataclass(frozen=True)
class Discovery:
    window: Window
    rewrite_lines: list[str]
    metrics: OptimizationMetrics
    validation: FullValidationResult


@dataclass(frozen=True)
class CandidateEvaluation:
    window: Window
    candidate_rank: int
    llm_raw: dict
    rewrite_lines: list[str]
    validation_ok: bool
    validation_skipped: bool
    validation_reason: str
    missed_by_llvm: bool
    metrics: OptimizationMetrics | None = None


def _tool_available(tool: str) -> bool:
    from src.utils.subprocess_utils import run_cmd

    try:
        run_cmd([tool, "--version"], timeout_s=10, check=True)
        return True
    except Exception:
        return False


def _apply_window_rewrite(module_text: str, window: Window, new_lines: list[str]) -> str:
    lines = module_text.splitlines()
    # line numbers are 1-indexed inclusive
    pre = lines[: window.start_line - 1]
    post = lines[window.end_line :]
    return "\n".join(pre + new_lines + post) + ("\n" if module_text.endswith("\n") else "")


def _parse_rewrite_lines(text: str) -> tuple[list[str], str | None]:
    raw_lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    if not raw_lines:
        return [], "Empty rewrite"
    if len(raw_lines) == 1 and raw_lines[0] == "NO_OPT":
        return [], "NO_OPT"

    filtered = [ln for ln in raw_lines if ln != "NO_OPT"]
    if not filtered:
        return [], "NO_OPT"
    return filtered, None


def detect_and_validate_missed(
    input_ll: str | Path,
    *,
    baseline_opt_path: str,
    rewrite_engine: RewriteEngine,
    llvm_tools: LLVMToolchain,
    alive2_path: str,
    validation_cfg: ValidationConfig,
    window_cfg: dict,
    llm_cfg: dict,
    require_strict_improvement: bool = True,
) -> list[Discovery]:
    """
    Research loop:
    - Extract windows from unoptimized IR
    - Extract windows from LLVM baseline-optimized IR (if opt available)
    - If canonical window still appears after baseline -> candidate "missed"
    - Ask LLM for rewrites, validate, and score improvements
    """
    mod = load_ir(input_ll)
    windows = extract_windows(mod, **window_cfg)

    baseline_text: str | None = None
    baseline_windows_hashes: set[str] = set()
    if _tool_available(baseline_opt_path):
        from src.optimization.llvm_baseline import BaselineConfig, baseline_optimize_text

        baseline_text = baseline_optimize_text(mod.text, cfg=BaselineConfig(opt=baseline_opt_path))
        baseline_mod = type(mod)(path=mod.path, text=baseline_text)
        baseline_windows = extract_windows(baseline_mod, **window_cfg)
        baseline_windows_hashes = {w.canonical_hash for w in baseline_windows}

    discoveries: list[Discovery] = []
    for w in windows:
        # if we couldn't run baseline, treat as "unknown" (don't claim missed)
        if baseline_text is None:
            continue
        if w.canonical_hash not in baseline_windows_hashes:
            # LLVM already changed away this local pattern
            continue

        rr = rewrite_engine.propose_rewrites(
            window_instructions=w.instructions,
            k=int(llm_cfg.get("top_k", 5)),
            temperature=float(llm_cfg.get("temperature", 0.2)),
            max_tokens=int(llm_cfg.get("max_tokens", 512)),
            timeout_s=int(llm_cfg.get("timeout_s", 60)),
        )

        for cand in rr.candidates:
            txt = strip_ir_wrappers(cand.text).strip()
            if txt == "NO_OPT":
                continue
            new_lines, parse_reason = _parse_rewrite_lines(txt)
            if parse_reason is not None:
                continue
            if not new_lines:
                continue

            # quick canonical sanity: same types/SSA cannot be fully checked here; full checks below
            _ = canonicalize_window(new_lines)

            after_text = _apply_window_rewrite(mod.text, w, new_lines)
            val = validate_before_after(
                mod.text,
                after_text,
                llvm_tools=llvm_tools,
                alive2_path=alive2_path,
                cfg=validation_cfg,
            )
            if not val.ok:
                continue

            m = measure(w.instructions, new_lines)
            if require_strict_improvement and m.deltas["total_delta"] <= 0:
                continue

            discoveries.append(Discovery(window=w, rewrite_lines=new_lines, metrics=m, validation=val))
            break  # keep best-first for this window (prototype)

    return discoveries


def detect_and_evaluate_candidates(
    input_ll: str | Path,
    *,
    baseline_opt_path: str,
    rewrite_engine: RewriteEngine,
    llvm_tools: LLVMToolchain,
    alive2_path: str,
    validation_cfg: ValidationConfig,
    window_cfg: dict,
    llm_cfg: dict,
    evaluate_non_missed_windows: bool = False,
    debug_events: list[dict] | None = None,
) -> tuple[list[Window], list[CandidateEvaluation], bool]:
    """
    Returns:
    - extracted windows (from original module)
    - all LLM candidate evaluations for windows considered "missed" (requires baseline)
    - baseline_available flag
    """
    mod = load_ir(input_ll)
    windows = extract_windows(mod, **window_cfg)
    if debug_events is not None:
        debug_events.append(
            {
                "stage": "windows_extracted",
                "count": len(windows),
                "windows": [
                    {
                        "window_id": w.window_id,
                        "function": w.function,
                        "block": w.block,
                        "start_line": w.start_line,
                        "end_line": w.end_line,
                        "canonical_hash": w.canonical_hash,
                        "instructions": w.instructions,
                    }
                    for w in windows
                ],
            }
        )

    baseline_text: str | None = None
    baseline_windows_hashes: set[str] = set()
    baseline_available = _tool_available(baseline_opt_path)
    if baseline_available:
        from src.optimization.llvm_baseline import BaselineConfig, baseline_optimize_text

        baseline_text = baseline_optimize_text(mod.text, cfg=BaselineConfig(opt=baseline_opt_path))
        baseline_mod = type(mod)(path=mod.path, text=baseline_text)
        baseline_windows = extract_windows(baseline_mod, **window_cfg)
        baseline_windows_hashes = {w.canonical_hash for w in baseline_windows}
        if debug_events is not None:
            debug_events.append(
                {
                    "stage": "baseline_optimized",
                    "baseline_windows": len(baseline_windows),
                    "baseline_window_hashes": sorted(baseline_windows_hashes),
                }
            )

    evals: list[CandidateEvaluation] = []
    if baseline_text is None:
        if debug_events is not None:
            debug_events.append({"stage": "baseline_unavailable", "reason": "opt unavailable or failed"})
        return windows, evals, False

    for w in windows:
        missed_by_llvm = w.canonical_hash in baseline_windows_hashes
        if not missed_by_llvm and not evaluate_non_missed_windows:
            if debug_events is not None:
                debug_events.append(
                    {
                        "stage": "window_filtered",
                        "window_id": w.window_id,
                        "reason": "LLVM baseline already removed/changed this canonical window",
                        "canonical_hash": w.canonical_hash,
                    }
                )
            continue
        if debug_events is not None:
            debug_events.append(
                {
                    "stage": "window_sent_to_llm",
                    "window_id": w.window_id,
                    "missed_by_llvm": missed_by_llvm,
                    "instructions": w.instructions,
                }
            )

        rr = rewrite_engine.propose_rewrites(
            window_instructions=w.instructions,
            k=int(llm_cfg.get("top_k", 5)),
            temperature=float(llm_cfg.get("temperature", 0.2)),
            max_tokens=int(llm_cfg.get("max_tokens", 512)),
            timeout_s=int(llm_cfg.get("timeout_s", 60)),
        )

        for rank, cand in enumerate(rr.candidates, start=1):
            txt = strip_ir_wrappers(cand.text).strip()
            prompt_debug = cand.raw.get("_debug_prompt", {}) if isinstance(cand.raw, dict) else {}
            if debug_events is not None:
                debug_events.append(
                    {
                        "stage": "llm_response",
                        "window_id": w.window_id,
                        "candidate_rank": rank,
                        "prompt_user": prompt_debug.get("user"),
                        "raw_output": prompt_debug.get("raw_text", cand.text),
                        "parsed_output": txt,
                    }
                )
            new_lines, parse_reason = _parse_rewrite_lines(txt)
            if parse_reason == "NO_OPT":
                evals.append(
                    CandidateEvaluation(
                        window=w,
                        candidate_rank=rank,
                        llm_raw=cand.raw,
                        rewrite_lines=[],
                        validation_ok=False,
                        validation_skipped=False,
                        validation_reason="NO_OPT",
                        missed_by_llvm=missed_by_llvm,
                        metrics=None,
                    )
                )
                if debug_events is not None:
                    debug_events.append({"stage": "candidate_rejected", "window_id": w.window_id, "candidate_rank": rank, "reason": "NO_OPT"})
                continue

            if parse_reason is not None:
                evals.append(
                    CandidateEvaluation(
                        window=w,
                        candidate_rank=rank,
                        llm_raw=cand.raw,
                        rewrite_lines=[],
                        validation_ok=False,
                        validation_skipped=False,
                        validation_reason=parse_reason,
                        missed_by_llvm=missed_by_llvm,
                        metrics=None,
                    )
                )
                if debug_events is not None:
                    debug_events.append({"stage": "candidate_rejected", "window_id": w.window_id, "candidate_rank": rank, "reason": parse_reason})
                continue

            # quick canonical sanity (doesn't guarantee SSA correctness)
            _ = canonicalize_window(new_lines)

            after_text = _apply_window_rewrite(mod.text, w, new_lines)
            val = validate_before_after(
                mod.text,
                after_text,
                llvm_tools=llvm_tools,
                alive2_path=alive2_path,
                cfg=validation_cfg,
            )
            if val.ok:
                met = measure(w.instructions, new_lines)
                raw = dict(cand.raw)
                raw["_debug_missed_by_llvm"] = missed_by_llvm
                evals.append(
                    CandidateEvaluation(
                        window=w,
                        candidate_rank=rank,
                        llm_raw=raw,
                        rewrite_lines=new_lines,
                        validation_ok=True,
                        validation_skipped=False,
                        validation_reason="OK",
                        missed_by_llvm=missed_by_llvm,
                        metrics=met,
                    )
                )
                if debug_events is not None:
                    debug_events.append(
                        {
                            "stage": "candidate_accepted",
                            "window_id": w.window_id,
                            "candidate_rank": rank,
                            "rewrite_lines": new_lines,
                            "validation": "OK",
                            "metrics": met.deltas,
                            "missed_by_llvm": missed_by_llvm,
                        }
                    )
            else:
                raw = dict(cand.raw)
                raw["_debug_missed_by_llvm"] = missed_by_llvm
                evals.append(
                    CandidateEvaluation(
                        window=w,
                        candidate_rank=rank,
                        llm_raw=raw,
                        rewrite_lines=new_lines,
                        validation_ok=False,
                        validation_skipped=val.skipped,
                        validation_reason=val.reason,
                        missed_by_llvm=missed_by_llvm,
                        metrics=None,
                    )
                )
                if debug_events is not None:
                    debug_events.append(
                        {
                            "stage": "candidate_rejected",
                            "window_id": w.window_id,
                            "candidate_rank": rank,
                            "rewrite_lines": new_lines,
                            "reason": val.reason,
                            "validation_skipped": val.skipped,
                            "missed_by_llvm": missed_by_llvm,
                        }
                    )

    return windows, evals, True

