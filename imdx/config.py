"""All fixed settings in one place: paths, costs, feature lists, seeds."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_PATH = ROOT / "data" / "train.csv"
ARTIFACT_DIR = ROOT / "artifacts"
REPORT_DIR = ROOT / "reports"

SEED = 42

# Cost matrix from the brief (cost per job)
COST_MISS = 20          # failed job we did not alert on (false negative)
COST_FALSE_ALARM = 2    # alert on a job that succeeded (false positive)
COST_REVIEW = 4         # job sent to human review (abstain)

TARGET = "failed"

# Columns that only exist after the job has finished -> leakage, never used
LEAKY_COLUMNS = [
    "actual_duration_s",          # duration is only known when the job ends
    "retry_count",                # retries happen during the job, after start
    "partial_bytes_transferred",  # bytes moved is the outcome itself (= full size when it succeeds)
    "error_code",                 # only filled in when the job has already failed
]

# Known at job start but deliberately NOT used as model inputs
DROPPED_SAFE_COLUMNS = [
    "job_id",        # a row counter, carries no information about the job
    "tenant_id",     # an ID: future data has unseen tenants, and it did not help (see decisions.md)
    "job_start_ts",  # raw timestamp: the model must not learn "which month"; hour/day are kept
]

CATEGORICAL = ["file_type", "protocol", "source", "region"]
NUMERIC = [
    "size_mb", "hour_of_day", "day_of_week", "concurrent_jobs",
    "queue_depth", "dest_latency_ms", "chunk_size_mb", "quota_warning",
]
FEATURES = CATEGORICAL + NUMERIC

# All columns the API / future file must contain (the "known at job start" list)
INPUT_COLUMNS = [
    "job_id", "tenant_id", "file_type", "size_mb", "protocol", "source", "region",
    "job_start_ts", "hour_of_day", "day_of_week", "concurrent_jobs", "queue_depth",
    "dest_latency_ms", "chunk_size_mb", "quota_warning",
]

# Validation design (dates are UTC, inclusive start / exclusive end)
FIT_END = "2026-04-01"         # models learn from Jan-Mar
CALIBRATION_END = "2026-05-01"  # April is used for tuning checks and calibration
# May-June is the untouched validation period
N_HELDOUT_TENANTS = 12          # 20% of the 60 tenants never seen in training
