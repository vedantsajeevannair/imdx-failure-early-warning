"""Turn raw job rows into model inputs."""
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import FunctionTransformer, OneHotEncoder, StandardScaler

from .config import CATEGORICAL, FEATURES, NUMERIC


def load_jobs(path) -> pd.DataFrame:
    """Read a jobs CSV and parse the start timestamp."""
    df = pd.read_csv(path, dtype={c: "string" for c in ["job_id", "tenant_id", *CATEGORICAL]})
    for c in CATEGORICAL + ["job_id", "tenant_id"]:
        if c in df.columns:
            df[c] = df[c].astype(object)
    df["job_start_ts"] = pd.to_datetime(df["job_start_ts"], errors="coerce")
    # a broken value in a number column becomes NaN (and that row goes to review), not a crash
    for c in NUMERIC:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce")
    return df


def _log_size(x):
    # size_mb is very skewed (0.1 MB to 50,000 MB): log makes it usable for a linear model
    return np.log1p(np.clip(x, 0, None))


def make_preprocessor(scale_numeric: bool) -> ColumnTransformer:
    """One-hot the text columns; log-transform size; optionally scale numbers.

    unknown categories are ignored here (all zeros) - the abstain rule in
    decision.py is what sends those rows to human review.
    """
    numeric_steps = [("num", StandardScaler() if scale_numeric else "passthrough",
                      [c for c in NUMERIC if c != "size_mb"])]
    size_step = FunctionTransformer(_log_size, feature_names_out="one-to-one")
    return ColumnTransformer(
        [
            ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), CATEGORICAL),
            ("size", size_step, ["size_mb"]),
            *numeric_steps,
        ],
        verbose_feature_names_out=False,
    )


def original_feature_of(column_name: str) -> str:
    """Map a transformed column (e.g. 'protocol_sftp') back to its raw feature ('protocol')."""
    for c in CATEGORICAL:
        if column_name.startswith(c + "_"):
            return c
    return column_name


def select_features(df: pd.DataFrame) -> pd.DataFrame:
    return df[FEATURES]
