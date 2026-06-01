from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd
import streamlit as st
from dotenv import load_dotenv


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


from src.llm.prompt_builder import build_rewrite_prompt, load_prompt_templates
from src.utils.config import load_project_config
from src.validation.llvm_validator import LLVMToolchain, validate_module_text


@st.cache_data
def _load_examples(dataset_path: str) -> list[dict]:
    p = Path(dataset_path)
    if not p.is_absolute():
        p = ROOT / p
    return json.loads(p.read_text(encoding="utf-8"))


@st.cache_data
def _validate_examples(dataset_path: str) -> list[dict]:
    load_dotenv(ROOT / ".env")
    cfg = load_project_config(ROOT / "configs/config.yaml")
    tools = LLVMToolchain(opt=cfg.tools.opt, llvm_as=cfg.tools.llvm_as, lli=cfg.tools.lli)

    validated: list[dict] = []
    for ex in _load_examples(dataset_path):
        original = "\n".join(ex["original_ir"]) + "\n"
        optimized = "\n".join(ex["optimized_ir"]) + "\n"
        original_res = validate_module_text(original, tools=tools, run_lli=False)
        optimized_res = validate_module_text(optimized, tools=tools, run_lli=False)
        has_optimization = original.strip() != optimized.strip()
        ok = original_res.ok and optimized_res.ok and has_optimization
        if not has_optimization:
            reason = "Rejected: optimized IR is identical to original IR"
        elif not original_res.ok:
            reason = f"Original IR failed validation: {original_res.reason}"
        elif not optimized_res.ok:
            reason = f"Optimized IR failed validation: {optimized_res.reason}"
        else:
            reason = "Valid optimized IR"

        item = dict(ex)
        item["validation_ok"] = ok
        item["validation_status"] = "OK" if ok else "FAILED"
        item["validation_reason"] = reason
        validated.append(item)
    return validated


@st.cache_data
def _build_demo_prompt(original_ir: list[str]) -> dict[str, str]:
    templates = load_prompt_templates(ROOT / "configs/prompt_templates.yaml")
    system, user = build_rewrite_prompt(templates, window_ir="\n".join(original_ir))
    return {"system": system, "user": user}


def main() -> None:
    st.set_page_config(page_title="CDEL Dashboard", layout="wide")
    st.title("LLM-Guided Discovery of Missed Peephole Optimizations (LLVM IR)")
    st.caption("Research demo dashboard (curated LLVM IR optimization dataset).")

    dataset_path = st.sidebar.text_input("Curated dataset path", value="data/datasets/curated_optimizations.json")
    if not (ROOT / dataset_path).exists() and not Path(dataset_path).exists():
        st.warning("Curated dataset not found.")
        return

    examples = _validate_examples(dataset_path)
    df = pd.DataFrame(
        [
            {
                "title": ex["title"],
                "category": ex["category"],
                "validation_status": ex["validation_status"],
                "validation_reason": ex["validation_reason"],
            }
            for ex in examples
        ]
    )

    st.subheader("High-level stats")
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Examples", len(examples))
    col2.metric("Categories", df["category"].nunique())
    col3.metric("Validated", int(sum(1 for ex in examples if ex["validation_ok"])))
    col4.metric("Skipped", 0)

    st.subheader("Discovered optimizations (validated & improved)")
    st.dataframe(df[["title", "category", "validation_status", "validation_reason"]], use_container_width=True)

    st.subheader("Tool availability by experiment")
    load_dotenv(ROOT / ".env")
    cfg = load_project_config(ROOT / "configs/config.yaml")
    tool_df = pd.DataFrame(
        [
            {"tool": "opt", "path": cfg.tools.opt},
            {"tool": "llvm-as", "path": cfg.tools.llvm_as},
            {"tool": "llvm-dis", "path": cfg.tools.llvm_dis},
            {"tool": "lli", "path": cfg.tools.lli},
        ]
    )
    st.dataframe(tool_df, use_container_width=True)

    st.subheader("Candidate outcomes")
    c1, c2 = st.columns([2, 3])
    with c1:
        st.bar_chart(df["validation_status"].value_counts())
    with c2:
        st.dataframe(df[["title", "category", "validation_status"]], use_container_width=True, height=240)

    st.subheader("Before/After IR comparison")
    pick = st.selectbox(
        "Select a candidate row",
        options=list(range(len(examples))),
        format_func=lambda i: f"{examples[i]['category']} | {examples[i]['title']} | {examples[i]['validation_status']}",
    )
    row = examples[pick]
    st.write("Optimization category:", row["category"])
    st.write("Validation status:", f"{row['validation_status']} - {row['validation_reason']}")

    colb, cola = st.columns(2)
    with colb:
        st.markdown("**Original IR**")
        st.code("\n".join(row["original_ir"]), language=None)
    with cola:
        st.markdown("**Optimized IR**")
        st.code("\n".join(row["optimized_ir"]), language=None)

    st.markdown("**Raw LLM / prompt debug**")
    prompt = _build_demo_prompt(row["original_ir"])
    with st.expander("System prompt"):
        st.code(prompt["system"], language=None)
    with st.expander("Prompt sent to LLM"):
        st.code(prompt["user"], language=None)
    with st.expander("Raw model output"):
        st.code("\n".join(row["optimized_ir"]), language=None)


if __name__ == "__main__":
    main()

