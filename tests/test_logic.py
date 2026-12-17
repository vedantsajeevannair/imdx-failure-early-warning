import numpy as np
import pandas as pd

from imdx.decision import ALERT, OK, REVIEW, alert_threshold, decide, expected_cost
from drift_report import drift_table


def test_threshold_from_costs():
    assert abs(alert_threshold(20, 2) - 2 / 22) < 1e-12
    assert abs(alert_threshold(20, 4) - 4 / 24) < 1e-12


def test_expected_cost():
    y = [1, 0, 1, 0]
    d = [OK, ALERT, ALERT, REVIEW]       # miss=20, false alarm=2, hit=0, review=4
    assert expected_cost(y, d) == (20 + 2 + 0 + 4) / 4


def test_review_overrides_probability():
    d = decide(np.array([0.5, 0.01]), np.array([True, False]), 0.09)
    assert list(d) == [REVIEW, OK]


def test_drift_detects_a_real_shift():
    rng = np.random.RandomState(0)
    n = 3000
    base = pd.DataFrame({
        "size_mb": rng.lognormal(4, 1.5, n), "concurrent_jobs": rng.randint(0, 21, n),
        "queue_depth": rng.randint(0, 151, n), "dest_latency_ms": rng.lognormal(4, 1, n).astype(int),
        "hour_of_day": rng.randint(0, 24, n), "tenant_id": rng.choice(["a", "b", "c"], n),
        "file_type": rng.choice(["csv", "zip"], n), "protocol": rng.choice(["s3", "sftp"], n),
        "source": "api", "region": "eu-west-1", "chunk_size_mb": 16, "quota_warning": 0, "day_of_week": 1,
    })
    same = drift_table(base, base.sample(1000, random_state=1))
    assert not same.flagged.any()
    shifted = base.sample(1000, random_state=2).copy()
    shifted["queue_depth"] += 60                       # system got busier
    shifted.loc[shifted.index[:100], "protocol"] = "ftp"  # new protocol appears
    t = drift_table(base, shifted).set_index("feature")
    assert t.loc["queue_depth", "flagged"] and t.loc["protocol", "flagged"]
