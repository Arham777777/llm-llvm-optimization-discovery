PRAGMA journal_mode=WAL;

CREATE TABLE IF NOT EXISTS experiments (
  id TEXT PRIMARY KEY,
  created_at TEXT NOT NULL,
  input_ir_path TEXT NOT NULL,
  baseline_available INTEGER NOT NULL,
  llvm_tools_available INTEGER NOT NULL,
  alive2_available INTEGER NOT NULL,
  llm_provider TEXT NOT NULL,
  llm_model TEXT NOT NULL,
  config_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS windows (
  window_id TEXT PRIMARY KEY,
  experiment_id TEXT NOT NULL,
  module_path TEXT NOT NULL,
  function TEXT NOT NULL,
  block TEXT NOT NULL,
  start_line INTEGER NOT NULL,
  end_line INTEGER NOT NULL,
  canonical_hash TEXT NOT NULL,
  instructions_json TEXT NOT NULL,
  FOREIGN KEY(experiment_id) REFERENCES experiments(id)
);

CREATE TABLE IF NOT EXISTS candidates (
  id TEXT PRIMARY KEY,
  experiment_id TEXT NOT NULL,
  window_id TEXT NOT NULL,
  created_at TEXT NOT NULL,
  candidate_rank INTEGER NOT NULL,
  llm_raw_json TEXT NOT NULL,
  rewrite_json TEXT NOT NULL,
  validation_ok INTEGER NOT NULL,
  validation_skipped INTEGER NOT NULL,
  validation_reason TEXT NOT NULL,
  cost_total_delta INTEGER,
  cost_opcode_delta INTEGER,
  cost_inst_delta INTEGER,
  FOREIGN KEY(experiment_id) REFERENCES experiments(id),
  FOREIGN KEY(window_id) REFERENCES windows(window_id)
);

