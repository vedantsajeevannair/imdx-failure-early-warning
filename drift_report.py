"""Drift report: compare a new batch of jobs (no labels needed) with the training data.

Usage:
    python drift_report.py --batch new_jobs.csv [--reference data/train.csv] [--out reports/drift.md]
    python drift_report.py --weekly-validation      # runs it on each May-June week vs Jan-April

For every feature it reports:
  * PSI (Population Stability Index): < 0.1 stable, 0.1-0.25 moderate shift, > 0.25 major shift
  * KS test (numeric columns): the largest gap between the two distributions, with a p-value
  * unseen values: categories / tenants / chunk sizes that never appeared in the reference
"""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import ks_2samp

NUMERIC = ["size_mb", "concurrent_jobs", "queue_depth", "dest_latency_ms", "hour_of_day"]
CATEGORICAL = ["tenant_id", "file_type", "protocol", "source", "region", "chunk_size_mb",
               "quota_warning", "day_of_week"]
PSI_MODERATE, PSI_MAJOR = 0.10, 0.25
EPS = 1e-4


def psi(ref_share: np.ndarray, new_share: np.ndarray) -> float:
    ref = np.clip(ref_share, EPS, None)
    new = np.clip(new_share, EPS, None)
    return float(np.sum((new - ref) * np.log(new / ref)))


def numeric_psi(ref: pd.Series, new: pd.Series, bins: int = 10) -> float:
    # bin edges = deciles of the reference, so each reference bin holds 10% of jobs
    edges = np.unique(np.quantile(ref, np.linspace(0, 1, bins + 1)))
    edges[0], edges[-1] = -np.inf, np.inf
    r = np.histogram(ref, edges)[0] / len(ref)
    n = np.histogram(new, edges)[0] / len(new)
    return psi(r, n)


def categorical_psi(ref: pd.Series, new: pd.Series) -> float:
    cats = sorted(set(ref.astype(str)) | set(new.astype(str)))
    r = ref.astype(str).value_counts(normalize=True).reindex(cats, fill_value=0).to_numpy()
    n = new.astype(str).value_counts(normalize=True).reindex(cats, fill_value=0).to_numpy()
    return psi(r, n)


def level(v: float) -> str:
    return "MAJOR" if v > PSI_MAJOR else ("moderate" if v > PSI_MODERATE else "stable")


def drift_table(reference: pd.DataFrame, batch: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for c in NUMERIC:
        ks = ks_2samp(reference[c], batch[c])
        v = numeric_psi(reference[c], batch[c])
        rows.append({"feature": c, "type": "numeric", "psi": round(v, 4), "status": level(v),
                     "ks_stat": round(float(ks.statistic), 4), "ks_p": float(f"{ks.pvalue:.3g}"),
                     "ref_median": round(float(reference[c].median()), 2),
                     "batch_median": round(float(batch[c].median()), 2), "unseen_values": ""})
    for c in CATEGORICAL:
        v = categorical_psi(reference[c], batch[c])
        unseen = sorted(set(batch[c].astype(str)) - set(reference[c].astype(str)))
        share = float((~batch[c].astype(str).isin(set(reference[c].astype(str)))).mean())
        status = level(v)
        if unseen:
            status += f" + {len(unseen)} unseen ({share:.1%} of rows)"
        rows.append({"feature": c, "type": "categorical", "psi": round(v, 4), "status": status,
                     "ks_stat": "", "ks_p": "", "ref_median": "", "batch_median": "",
                     "unseen_values": ", ".join(unseen[:8]) + (" ..." if len(unseen) > 8 else "")})
    t = pd.DataFrame(rows)
    t["flagged"] = t.status.str.contains("MAJOR|moderate|unseen")
    return t


def to_markdown(t: pd.DataFrame, title: str) -> str:
    cols = ["feature", "psi", "status", "ks_stat", "ks_p", "ref_median", "batch_median", "unseen_values"]
    lines = [f"## {title}", "", "| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    for _, r in t.iterrows():
        mark = "**" if r.flagged else ""
        lines.append("| " + " | ".join(f"{mark}{r[c]}{mark}" if c == "feature" else str(r[c]) for c in cols) + " |")
    flagged = t[t.flagged].feature.tolist()
    lines += ["", f"Flagged: {', '.join(flagged) if flagged else 'nothing'}", ""]
    return "\n".join(lines)


def load(path):
    df = pd.read_csv(path)
    df["job_start_ts"] = pd.to_datetime(df["job_start_ts"])
    return df


def weekly_validation(reference_path: Path, out: Path):
    df = load(reference_path)
    ref = df[df.job_start_ts < "2026-05-01"]
    val = df[df.job_start_ts >= "2026-05-01"]
    # the same 12 tenants the training script held out are "new customers" here too
    from imdx.train import split_honest
    _, _, _, held_out = split_honest(df)
    ref = ref[~ref.tenant_id.isin(held_out)]
    parts = ["# Drift report: each May-June week vs Jan-April training data",
             "", f"Reference: {len(ref):,} jobs (Jan-Apr, 48 tenants). "
             "The 12 held-out tenants appear only in the weekly batches.", ""]
    summary = []
    for week_start, batch in val.groupby(pd.Grouper(key="job_start_ts", freq="W-MON", label="left", closed="left")):
        # only full Monday-Sunday weeks: a 2-day "week" has only 2 weekdays, which makes
        # day_of_week look like a huge shift when nothing changed
        if batch.job_start_ts.dt.normalize().nunique() < 7:
            continue
        t = drift_table(ref, batch)
        name = f"Week of {week_start:%Y-%m-%d} ({len(batch):,} jobs)"
        parts.append(to_markdown(t, name))
        summary.append({"week": f"{week_start:%Y-%m-%d}", "jobs": len(batch),
                        "max_psi": t.psi.max(), "max_psi_feature": t.loc[t.psi.idxmax(), "feature"],
                        "flagged": ", ".join(t[t.flagged].feature)})
    s = pd.DataFrame(summary)
    head = ["## Summary", "", "| week | jobs | max PSI | feature | flagged |", "|---|---|---|---|---|"]
    head += [f"| {r.week} | {r.jobs} | {r.max_psi:.4f} | {r.max_psi_feature} | {r.flagged} |" for r in s.itertuples()]
    out.write_text("\n".join(parts[:4] + head + [""] + parts[4:]))
    print(s.to_string(index=False))
    print("Wrote", out)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--batch", help="CSV of new jobs (labels not needed)")
    ap.add_argument("--reference", default="data/train.csv")
    ap.add_argument("--out", default=None)
    ap.add_argument("--weekly-validation", action="store_true")
    a = ap.parse_args()
    if a.weekly_validation:
        weekly_validation(Path(a.reference), Path(a.out or "reports/drift_validation_weeks.md"))
        return
    if not a.batch:
        ap.error("give --batch FILE or --weekly-validation")
    t = drift_table(load(a.reference), load(a.batch))
    md = to_markdown(t, f"Drift: {a.batch} vs {a.reference}")
    print(md)
    if a.out:
        Path(a.out).write_text("# Drift report\n\n" + md)


if __name__ == "__main__":
    main()
