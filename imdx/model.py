"""The served model: preprocessing + classifier + calibrator + abstain rule + explanations."""
import numpy as np
import pandas as pd
import xgboost as xgb
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline

from .decision import REVIEW, decide, review_reasons
from .features import original_feature_of, select_features


class Calibrator:
    """Maps a raw model score to a probability that 'means what it says'.

    sigmoid  = Platt scaling: a 1-feature logistic regression on the raw log-odds
    isotonic = a step function that only goes up, fitted to the observed failure rate
    """

    def __init__(self, method: str):
        self.method = method

    @staticmethod
    def _logit(p):
        p = np.clip(p, 1e-6, 1 - 1e-6)
        return np.log(p / (1 - p)).reshape(-1, 1)

    def fit(self, raw_p, y):
        if self.method == "sigmoid":
            self.model = LogisticRegression().fit(self._logit(raw_p), y)
        elif self.method == "isotonic":
            self.model = IsotonicRegression(out_of_bounds="clip").fit(raw_p, y)
        elif self.method != "none":
            raise ValueError(self.method)
        return self

    def transform(self, raw_p):
        if self.method == "sigmoid":
            return self.model.predict_proba(self._logit(raw_p))[:, 1]
        if self.method == "isotonic":
            return self.model.predict(raw_p)
        return np.asarray(raw_p)


class FailureModel:
    def __init__(self, pipeline: Pipeline, calibrator: Calibrator, profile: dict,
                 threshold: float, version: str):
        self.pipeline = pipeline
        self.calibrator = calibrator
        self.profile = profile
        self.threshold = threshold
        self.version = version

    # ---- probabilities -------------------------------------------------
    def raw_proba(self, df: pd.DataFrame) -> np.ndarray:
        return self.pipeline.predict_proba(select_features(df))[:, 1]

    def proba(self, df: pd.DataFrame) -> np.ndarray:
        return np.clip(self.calibrator.transform(self.raw_proba(df)), 0.0, 1.0)

    # ---- explanations --------------------------------------------------
    def contributions(self, df: pd.DataFrame) -> pd.DataFrame:
        """Per-row contribution of each raw feature to the model's log-odds.

        Gradient boosting: exact tree SHAP values computed by XGBoost/LightGBM itself.
        Logistic regression: coefficient x (value - training average).
        One-hot columns are summed back to their original feature (e.g. protocol).
        """
        pre = self.pipeline.named_steps["pre"]
        clf = self.pipeline.named_steps["clf"]
        Xt = pre.transform(select_features(df))
        names = pre.get_feature_names_out()
        if isinstance(clf, xgb.XGBClassifier):
            contrib = clf.get_booster().predict(xgb.DMatrix(Xt, feature_names=list(names)),
                                                pred_contribs=True)[:, :-1]
        elif isinstance(clf, LogisticRegression):
            contrib = clf.coef_[0] * (Xt - self.train_means_)
        else:  # LightGBM
            contrib = clf.predict(Xt, pred_contrib=True)[:, :-1]
        out = pd.DataFrame(contrib, columns=names)
        return out.T.groupby([original_feature_of(n) for n in names]).sum().T

    def top_reasons(self, df: pd.DataFrame, k: int = 3) -> list[list[dict]]:
        contrib = self.contributions(df)
        reasons = []
        for i in range(len(df)):
            row = contrib.iloc[i]
            top = row.reindex(row.abs().sort_values(ascending=False).index[:k])
            reasons.append([
                {
                    "feature": f,
                    "value": _jsonable(df[f].iloc[i]),
                    "effect": "raises risk" if v > 0 else "lowers risk",
                    "contribution_log_odds": round(float(v), 4),
                }
                for f, v in top.items()
            ])
        return reasons

    # ---- full prediction -----------------------------------------------
    def predict(self, df: pd.DataFrame) -> pd.DataFrame:
        df = df.reset_index(drop=True)
        p = self.proba(df)
        ood = review_reasons(df, self.profile)
        needs_review = np.array([len(r) > 0 for r in ood])
        decision = decide(p, needs_review, self.threshold)
        reasons = self.top_reasons(df)
        for i in np.flatnonzero(decision == REVIEW):
            reasons[i] = [{"feature": "input_check", "effect": "sent to review", "detail": t}
                          for t in ood[i]] + reasons[i]
        return pd.DataFrame({
            "job_id": df["job_id"],
            "p_fail": np.round(p, 4),
            "decision": decision,
            "reasons": reasons,
        })


def _jsonable(v):
    if isinstance(v, (np.integer,)):
        return int(v)
    if isinstance(v, (np.floating,)):
        return float(v)
    return v
