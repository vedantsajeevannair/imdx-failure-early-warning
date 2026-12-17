# IMDX transfer-job failure early warning

When a transfer job starts, predict whether it will fail, using only what is known at that
moment. The output is a calibrated probability, a decision (alert / ok / human review), and the 3
features that pushed that prediction most. It is served as an HTTP API.

* **Live API:** not deployed. The API runs locally with `make serve` or Docker (interactive docs at `/docs`); see the stand-ins table
* **Design decisions and answers to Q1-Q6:** [decisions.md](decisions.md)
* **Full results:** [reports/results.md](reports/results.md)
* **Drift report on the validation weeks:** [reports/drift_validation_weeks.md](reports/drift_validation_weeks.md)

## Quick start

```bash
make install                                   # .venv + pinned libraries
make run                                       # retrain from data/train.csv (about 10 s, fixed seeds)
make predict INPUT=future.csv OUTPUT=pred.csv  # job_id, p_fail, decision (1 / 0 / -1)
make serve                                     # API on http://localhost:8000
make test                                      # 12 tests
```

With Docker:

```bash
docker build -t imdx-failure-warning .         # trains the model inside the image
docker run --rm -p 8000:8000 imdx-failure-warning
```

Settings are in `.env.example`. There are no secrets in this project.

## Results (May-June 2026 validation, later dates and 12 unseen tenants)

| Model | Calibration | AUC | Brier | ECE | Expected cost / job | Alert rate |
|---|---|---|---|---|---|---|
| Trivial: always alert | - | 0.500 | 0.161 | 0.009 | **1.595** | 100% |
| Trivial: never alert | - | 0.500 | 0.161 | 0.009 | 4.047 | 0% |
| Logistic regression (baseline) | sigmoid | 0.596 | 0.158 | 0.010 | 1.596 | 99.97% |
| **XGBoost, tuned (served)** | sigmoid | **0.616** | 0.157 | 0.014 | **1.595** | 100% |
| LightGBM | sigmoid | 0.610 | 0.158 | 0.012 | 1.595 | 99.99% |
| XGBoost with leaky columns (for the leakage demo only) | - | 1.000 | - | - | 0.000 | - |

Cost matrix: a missed failure costs 20, a false alarm 2, and a review 4. Costs above use the
threshold only. Adding the abstain rule raises the cost to 2.07 per job; see decisions.md, Q4.

**What the table says:**
* The signal is weak but real: AUC 0.616 against 0.5, and the same for seen and unseen tenants.
* At a false-alarm cost of 2, the cheapest action is to alert on every job, and the model agrees.
  It starts to save money when false alarms cost more: at a cost of 4, it costs 2.90 per job
  against 3.19 for always-alert.
* A random split would have reported AUC 0.632. The leaky columns report 1.000.

![Reliability plot](reports/reliability.png)

## API

`POST /predict`, with only the columns known at job start:

```json
{
  "job_id": "job_test_1", "tenant_id": "tenant_010", "file_type": "zip", "size_mb": 2500.0,
  "protocol": "sftp", "source": "api", "region": "eu-west-1",
  "job_start_ts": "2026-07-06 03:15:00", "hour_of_day": 3, "day_of_week": 0,
  "concurrent_jobs": 18, "queue_depth": 120, "dest_latency_ms": 300,
  "chunk_size_mb": 16, "quota_warning": 1
}
```

Real response from the served model:

```json
{
  "job_id": "job_test_1",
  "p_fail": 0.6126,
  "decision": 1,
  "decision_label": "alert",
  "reasons": [
    {"feature": "quota_warning", "effect": "raises risk", "value": 1, "contribution_log_odds": 0.5735},
    {"feature": "concurrent_jobs", "effect": "raises risk", "value": 18, "contribution_log_odds": 0.3411},
    {"feature": "size_mb", "effect": "raises risk", "value": 2500.0, "contribution_log_odds": 0.2197}
  ],
  "model_version": "xgboost_tuned-sigmoid-f6a1429e-20261217"
}
```

The same job from a tenant never seen in training goes to review, and the first reason says why:
`{"feature": "input_check", "effect": "sent to review", "detail": "unseen tenant 'tenant_077'"}`.

* `decision`: 1 = alert, 0 = ok, -1 = review. Review rows list the input check that triggered first.
* `reasons` are XGBoost's own per-feature contributions (tree SHAP values in log-odds, from
  `pred_contribs=True`). They are not generated text.
* `POST /predict/batch` takes `{"jobs": [...]}` with up to 5,000 rows. A test checks that
  1,000 rows take under 2 seconds.
* Wrong types, missing fields, impossible values, post-job fields such as `retry_count`, or an
  `hour_of_day` that does not match `job_start_ts` return **422**. A new category value is not an
  error: that job goes to review.

## Project layout

```
imdx/config.py      costs, feature lists, leaky columns, split dates, seed
imdx/features.py    loading, one-hot + log(size) preprocessing
imdx/decision.py    threshold from costs, abstain rule, expected cost
imdx/model.py       served model: calibrated probability, decision, top-3 reasons
imdx/metrics.py     AUC, Brier, log loss, ECE, reliability table
imdx/train.py       leakage demo, honest validation, 3 models, calibration, final model
imdx/predict.py     make predict
drift_report.py     PSI + KS + unseen values for a new batch, or the validation weeks
api/main.py         FastAPI app
tests/              API and logic tests
reports/            generated results, reliability plot, drift report
```

## Requirements table

| # | Requirement | Status | Where |
|---|---|---|---|
| 1 | Data audit, leaky columns excluded with one-sentence reasons, leaky model trained | Done | decisions.md Q1, `imdx/config.py`, `train.py` |
| 2 | Time-based and tenant-grouped validation, plus random split and why it is wrong | Done | decisions.md Q2, `split_honest()` |
| 3 | Trivial baseline, tuned gradient boosting, one more model; compared by cost and AUC | Done (always/never alert, logistic regression, tuned XGBoost, LightGBM) | Results table |
| 4 | Brier, reliability plot, ECE, calibration applied, did it help | Done. It did not improve an already calibrated model, and that is reported. | `reports/reliability.png`, decisions.md |
| 5 | Threshold from the 20:2:4 matrix with maths; abstain for unlike-training inputs | Done | decisions.md Q3, Q4, `imdx/decision.py` |
| 6 | `drift_report.py`: PSI, KS, unseen categories, run on validation weeks | Done | `reports/drift_validation_weeks.md` |
| 7 | Top 3 reasons from real feature contributions | Done (XGBoost tree SHAP) | `imdx/model.py` |
| 8 | `/predict`, `/predict/batch` (1,000 rows < 2 s), 422 on bad input, public URL | Done, except the public URL (not deployed) | `api/main.py`, `tests/test_api.py` |
| 9 | `make predict INPUT= OUTPUT=` writing job_id, p_fail, decision | Done | `imdx/predict.py` |
| - | Fixed seeds, `make run`, Docker, `.env.example`, Makefile | Done | repo root |
| - | decisions.md Q1-Q6 and AI log | Done | decisions.md |

## Stand-ins and assumptions

| Item | Stand-in or assumption | Why |
|---|---|---|
| "Next two weeks" of future data | May-June 2026 used as the future; 12 random tenants held out as new customers | The real future file is hidden |
| Hidden future file | Tested on a file built from June rows shifted 4 weeks later, with fake new tenants and protocols | To prove `make predict` handles unseen values |
| Cost of review | Taken as 4 exactly as in the brief; what a reviewer achieves is not modelled | The data has no record of reviews |
| Calibration method | Sigmoid (Platt), chosen before looking at validation; isotonic reported too | Picking it on validation would leak |
| Final served model | Trained on Jan-May, calibrated on June (all 60 tenants) | Uses the most recent data; validation numbers come from the stricter Jan-Mar / Apr / May-Jun design |
| Training range for the abstain rule | Min-max of each numeric column over all training data | Simple, explainable; anything outside was never seen |
| Hosting | Not deployed to a public URL. `make serve` and `docker run` start the same API locally. | I chose to submit the code only; `make run` and `make predict` work from a clean clone |
| Reproducibility across machines | Seeds are fixed, so `make run` gives identical numbers on the same machine. Across operating systems the model can differ slightly: one test job scored 0.6126 on macOS and 0.6226 in the Linux CI build | XGBoost's floating-point results depend on the CPU and library build |
| Docker | The image is built, started and called (`/health`, `/predict`, a 422 check) by GitHub Actions on every push | Docker is not installed on the development laptop |
