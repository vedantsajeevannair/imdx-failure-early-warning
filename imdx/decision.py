"""Turn a calibrated probability into alert / ok / review."""
import os

import numpy as np
import pandas as pd

from .config import CATEGORICAL, COST_FALSE_ALARM, COST_MISS, COST_REVIEW

ALERT, OK, REVIEW = 1, 0, -1

# Numeric columns whose training range we remember for the abstain rule
RANGE_CHECKED = ["size_mb", "concurrent_jobs", "queue_depth", "dest_latency_ms"]


def alert_threshold(cost_miss=COST_MISS, cost_false_alarm=COST_FALSE_ALARM) -> float:
    """Alert when the expected cost of staying quiet is higher than of alerting.

    stay quiet: cost = p * cost_miss
    alert:      cost = (1 - p) * cost_false_alarm
    alert when p * cost_miss > (1 - p) * cost_false_alarm
            => p > cost_false_alarm / (cost_miss + cost_false_alarm)
    With 20 and 2: p > 2 / 22 = 0.0909
    """
    return cost_false_alarm / (cost_miss + cost_false_alarm)


def build_profile(train_df: pd.DataFrame) -> dict:
    """Remember what 'normal' input looked like in training."""
    return {
        "tenants": sorted(train_df["tenant_id"].unique().tolist()),
        "categories": {c: sorted(train_df[c].unique().tolist()) for c in CATEGORICAL},
        "chunk_sizes": sorted(int(v) for v in train_df["chunk_size_mb"].unique()),
        "ranges": {c: [float(train_df[c].min()), float(train_df[c].max())] for c in RANGE_CHECKED},
    }


def review_reasons(df: pd.DataFrame, profile: dict) -> list[list[str]]:
    """For each row, list why it looks unlike the training data (empty list = looks normal)."""
    reasons = [[] for _ in range(len(df))]

    def flag(mask, text_fn):
        for i in np.flatnonzero(np.asarray(mask)):
            reasons[i].append(text_fn(i))

    from .config import FEATURES
    missing = df[FEATURES + ["tenant_id"]].isna()
    flag(missing.any(axis=1), lambda i: "missing or unreadable value in " +
         ", ".join(missing.columns[missing.iloc[i]]))
    # The brief asks for unseen tenants to go to review. decisions.md (Q4) shows this costs
    # money on our validation data, so it can be switched off with REVIEW_UNSEEN_TENANTS=0.
    if os.getenv("REVIEW_UNSEEN_TENANTS", "1") != "0":
        tenants = set(profile["tenants"])
        flag(~df["tenant_id"].isin(tenants), lambda i: f"unseen tenant '{df['tenant_id'].iloc[i]}'")
    for c in CATEGORICAL:
        known = set(profile["categories"][c])
        flag(~df[c].isin(known), lambda i, c=c: f"new {c} value '{df[c].iloc[i]}'")
    flag(~df["chunk_size_mb"].isin(set(profile["chunk_sizes"])),
         lambda i: f"chunk_size_mb {df['chunk_size_mb'].iloc[i]} never seen in training")
    for c in RANGE_CHECKED:
        lo, hi = profile["ranges"][c]
        flag((df[c] < lo) | (df[c] > hi),
             lambda i, c=c, lo=lo, hi=hi: f"{c}={df[c].iloc[i]} outside training range [{lo:g}, {hi:g}]")
    return reasons


def decide(p_fail: np.ndarray, needs_review: np.ndarray, threshold: float) -> np.ndarray:
    """1 = alert, 0 = ok, -1 = review."""
    d = np.where(p_fail > threshold, ALERT, OK)
    return np.where(needs_review, REVIEW, d)


def expected_cost(y_true, decisions) -> float:
    """Average cost per job under the 20 : 2 : 4 cost matrix."""
    y = np.asarray(y_true)
    d = np.asarray(decisions)
    cost = (
        COST_MISS * ((d == OK) & (y == 1))
        + COST_FALSE_ALARM * ((d == ALERT) & (y == 0))
        + COST_REVIEW * (d == REVIEW)
    )
    return float(cost.mean())
