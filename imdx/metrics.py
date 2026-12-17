"""Evaluation helpers: calibration error and a reliability table."""
import numpy as np
import pandas as pd
from sklearn.metrics import brier_score_loss, log_loss, roc_auc_score


def ece(y, p, n_bins: int = 10) -> float:
    """Expected Calibration Error with equal-count bins.

    Sort predictions into 10 bins of equal size; in each bin compare the average
    predicted probability with the real failure rate; average the gaps, weighted
    by bin size. 0 = perfectly calibrated.
    """
    t = reliability_table(y, p, n_bins)
    return float((t["count"] * (t["mean_predicted"] - t["observed_rate"]).abs()).sum() / t["count"].sum())


def reliability_table(y, p, n_bins: int = 10) -> pd.DataFrame:
    df = pd.DataFrame({"y": np.asarray(y), "p": np.asarray(p)})
    df["bin"] = pd.qcut(df["p"].rank(method="first"), n_bins, labels=False)
    return df.groupby("bin").agg(mean_predicted=("p", "mean"), observed_rate=("y", "mean"),
                                 count=("y", "size"))


def score(y, p) -> dict:
    return {
        "auc": round(float(roc_auc_score(y, p)), 4),
        "brier": round(float(brier_score_loss(y, p)), 4),
        "log_loss": round(float(log_loss(y, np.clip(p, 1e-6, 1 - 1e-6))), 4),
        "ece": round(ece(y, p), 4),
    }
