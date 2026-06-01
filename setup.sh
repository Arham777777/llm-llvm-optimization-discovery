#!/usr/bin/env bash
set -euo pipefail

echo "== Python deps =="
python -m pip install -r requirements.txt || python -m pip install --user -r requirements.txt

echo "== Tool checks =="
TOOLS=(clang opt llvm-as llvm-dis lli)
missing=0
for t in "${TOOLS[@]}"; do
  if command -v "$t" >/dev/null 2>&1; then
    echo "  OK: $t -> $("$t" --version | head -n 1)"
  else
    echo "  MISSING: $t"
    missing=1
  fi
done

if command -v alive-tv >/dev/null 2>&1; then
  echo "  OK: alive-tv"
else
  echo "  MISSING: alive-tv (Alive2)"
fi

echo "== Init database =="
python - <<'PY'
from pathlib import Path
from src.storage.database import Database

schema = Path("src/storage/schema.sql").read_text(encoding="utf-8")
db = Database(path=Path("data/results/experiments.sqlite"))
db.init_schema(schema)
print("DB initialized at data/results/experiments.sqlite")
PY

if [[ "$missing" -eq 1 ]]; then
  echo
  echo "WARNING: LLVM tools missing. The framework will still run, but validation/baseline steps will be skipped."
  echo "See README.md for Windows LLVM 17+ installation instructions."
fi
