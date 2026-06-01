## LLM-Guided Discovery of Missed Peephole Optimizations in LLVM IR

Research-oriented prototype system to test whether LLMs can discover **semantics-preserving peephole optimizations** in LLVM IR that **LLVM’s standard `opt -O3` pipeline** fails to apply.

### Architecture (end-to-end)

```text
C/C++ Source
    ↓
clang → LLVM IR (.ll)
    ↓
LLVM Baseline Optimization (opt -O3)
    ↓
IR Window Extraction (SSA-aware local neighborhoods)
    ↓
LLM Rewrite Proposal (OpenAI / Ollama)
    ↓
Validation Layer (llvm-as/opt -verify + Alive2)
    ↓
Missed Optimization Detection + Metrics
    ↓
SQLite + JSONL logging
    ↓
Reproducible research outputs
```

### CLI usage flow

```text
1) Generate IR (optional for C/C++ inputs)
   python main.py generate-ir --input data/benchmark_programs/foo.c --output data/raw_ir/foo.ll

2) Extract windows (standalone)
   python main.py extract-windows --input data/raw_ir/foo.ll --out data/windows/foo.windows.jsonl

3) Run discovery on a single module
   python main.py optimize --input data/raw_ir/foo.ll --config configs/config.yaml

4) Run benchmark suite + aggregated reports
   python main.py benchmark --dataset data/benchmark_programs --config configs/config.yaml

5) Build a baseline before/after dataset (requires opt)
   python main.py build-dataset --dataset data/benchmark_programs --out data/datasets/baseline_pairs.jsonl

6) Generate CSV/JSON reports from SQLite
   python main.py report --config configs/config.yaml --out-dir data/results

7) Print clean statistics (terminal)
   python main.py stats --config configs/config.yaml
```

### Status

- **Implemented**: IR parsing + SSA-aware window extraction, canonicalization + dedupe, OpenAI/Ollama backends, prompt templates + top‑k generation, LLVM module validation (skips if tools missing), Alive2 integration (skips if missing), missed-optimization detector (baseline vs original via canonical window hashing), cost model + metrics, SQLite + JSONL logging, **benchmark runner + reports + dataset builder + Streamlit dashboard**, full CLI wiring.

### Installation

```bash
python -m pip install -r requirements.txt
```

Copy env file:

```bash
copy .env.example .env
```

Initialize DB + run checks:

```bash
bash setup.sh
```

### LLVM 17+ toolchain (Windows 10/11)

This project needs these executables available (via PATH or `.env` overrides):

- `clang`, `opt`, `llvm-as`, `llvm-dis`, `lli`

Recommended install options:

- **LLVM official Windows installer**: install LLVM 17+ and add `...\LLVM\bin` to PATH.
- **MSYS2**: install `mingw-w64-ucrt-x86_64-llvm` and add MSYS2 UCRT bin to PATH.
- **Chocolatey**: `choco install llvm` (verify version is 17+).

Concrete steps (official installer):

1. Download LLVM 17+ for Windows (x64) and install it.
2. Add the `bin` directory to PATH, typically:
   - `C:\Program Files\LLVM\bin`
3. Open a new PowerShell and verify:

```powershell
clang --version
opt --version
llvm-as --version
llvm-dis --version
lli --version
```

Then verify:

```powershell
clang --version
opt --version
llvm-as --version
lli --version
```

If tools are not on PATH, set overrides in `.env`:

- `CLANG_PATH`, `OPT_PATH`, `LLVM_AS_PATH`, `LLI_PATH`

### Alive2 (Windows)

Alive2 is mandatory for *formal* correctness claims. The system will **skip equivalence checking** if `alive-tv` is unavailable.

Options:

- Build Alive2 from source (requires CMake + LLVM + Z3), then put `alive-tv.exe` on PATH.
- Or use WSL2 (Ubuntu) and install/build Alive2 there; point `ALIVE2_PATH` at the WSL-exposed path if desired.

Verify:

```powershell
alive-tv --help
```

### Dashboard

```bash
streamlit run dashboard/streamlit_app.py
```

### Quick Demo (copy/paste)

```bash
python main.py --help
python main.py extract-windows --input data/benchmark_programs/sample_add_zero.ll --out data/windows/sample_add_zero.windows.jsonl
python main.py optimize --input data/benchmark_programs/sample_add_zero.ll --config configs/config.yaml
python main.py benchmark --dataset data/benchmark_programs --config configs/config.yaml
python main.py report --config configs/config.yaml --out-dir data/results
python main.py stats --config configs/config.yaml
streamlit run dashboard/streamlit_app.py
```

### Expected outputs (demo day)

- `data/results/experiments.sqlite` (experiments/windows/candidates)
- `data/results/trace.jsonl` (event trace)
- `data/results/summary.json`
- `data/results/experiments.csv`
- `data/results/candidates.csv`

If LLVM/Alive2 are missing, candidates may be empty (baseline/validation skipped). Once tools are installed, the dashboard will show validated improvements and before/after window comparisons.

### Usage

Generate LLVM IR from C:

```bash
python main.py generate-ir --input data/benchmark_programs/test.c --output data/raw_ir/test.ll
```

Extract windows:

```bash
python main.py extract-windows --input data/raw_ir/test.ll --out data/windows/test.windows.jsonl
```

Run the end-to-end “missed optimization discovery” loop:

```bash
python main.py optimize --input data/raw_ir/test.ll --config configs/config.yaml
```

Outputs:

- SQLite DB: `data/results/experiments.sqlite`
- JSONL trace: `data/results/trace.jsonl`

### Research notes / reproducibility

- The system **never declares a rewrite valid** without passing the configured validators.
- If LLVM/Alive2 tools are missing, runs are recorded but marked as **skipped** (not counted as valid discoveries).

