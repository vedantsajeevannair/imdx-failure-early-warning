"""Score a CSV of jobs:  make predict INPUT=future.csv OUTPUT=pred.csv

Writes job_id, p_fail, decision  (decision: 1 = alert, 0 = ok, -1 = review).
"""
import argparse
import sys

import joblib

from . import config as C
from .features import load_jobs


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--input", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args(argv)

    model = joblib.load(C.ARTIFACT_DIR / "model.joblib")
    df = load_jobs(args.input)
    missing = [c for c in C.INPUT_COLUMNS if c not in df.columns]
    if missing:
        sys.exit(f"Input is missing required columns: {missing}")
    out = model.predict(df)
    out[["job_id", "p_fail", "decision"]].to_csv(args.output, index=False)
    counts = out.decision.value_counts().to_dict()
    print(f"Wrote {len(out):,} rows to {args.output}  "
          f"(alert={counts.get(1, 0)}, ok={counts.get(0, 0)}, review={counts.get(-1, 0)})  "
          f"model={model.version}")


if __name__ == "__main__":
    main()
