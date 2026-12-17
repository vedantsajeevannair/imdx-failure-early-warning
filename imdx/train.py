"""Train, validate and save the failure early-warning model.

Run with:  make run   (or  python -m imdx.train)

What it does, in order:
 1. Leakage demo: train once WITH the post-job columns to show how fake-good it looks.
 2. Honest validation: train on Jan-Mar, calibrate on April, test on May-June.
    12 of the 60 tenants are held out completely, to mimic unseen customers.
 3. Random-split comparison: what a plain shuffled split would have claimed.
 4. Three models (logistic regression baseline, tuned XGBoost, LightGBM) compared
    by AUC and by expected cost under the 20:2:4 cost matrix.
 5. Calibration (sigmoid vs isotonic), reliability plot, abstain-rule numbers.
 6. Final model: refit on Jan-May (all tenants), calibrate on June, save to artifacts/.
"""
import hashlib
import itertools
import json
from datetime import datetime, timezone

import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from lightgbm import LGBMClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import log_loss, roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from xgboost import XGBClassifier

from . import config as C
from .decision import (ALERT, OK, REVIEW, alert_threshold, build_profile, decide,
                       expected_cost, review_reasons)
from .features import load_jobs, make_preprocessor, select_features
from .metrics import reliability_table, score
from .model import Calibrator, FailureModel

np.random.seed(C.SEED)


# ---------------------------------------------------------------- models
def make_logreg():
    return Pipeline([("pre", make_preprocessor(scale_numeric=True)),
                     ("clf", LogisticRegression(max_iter=2000, C=1.0))])


def make_xgb(max_depth=3, learning_rate=0.05, n_estimators=300, min_child_weight=20):
    return Pipeline([("pre", make_preprocessor(scale_numeric=False)),
                     ("clf", XGBClassifier(max_depth=max_depth, learning_rate=learning_rate,
                                           n_estimators=n_estimators, min_child_weight=min_child_weight,
                                           subsample=0.8, colsample_bytree=0.8, eval_metric="logloss",
                                           random_state=C.SEED, n_jobs=4))])


def make_lgbm():
    return Pipeline([("pre", make_preprocessor(scale_numeric=False)),
                     ("clf", LGBMClassifier(n_estimators=300, learning_rate=0.03, num_leaves=15,
                                            min_child_samples=100, subsample=0.8, subsample_freq=1,
                                            colsample_bytree=0.8, random_state=C.SEED, verbose=-1))])


def tune_xgb(df_fit):
    """Small grid search, still respecting time: learn on Jan-Feb, score on March (log loss)."""
    inner_train = df_fit[df_fit.job_start_ts < "2026-03-01"]
    inner_val = df_fit[df_fit.job_start_ts >= "2026-03-01"]
    grid = {"max_depth": [2, 3, 5], "learning_rate": [0.03, 0.1],
            "n_estimators": [150, 400], "min_child_weight": [20, 100]}
    results = []
    for values in itertools.product(*grid.values()):
        params = dict(zip(grid.keys(), values))
        m = make_xgb(**params).fit(select_features(inner_train), inner_train[C.TARGET])
        p = m.predict_proba(select_features(inner_val))[:, 1]
        results.append({**params, "log_loss": round(log_loss(inner_val[C.TARGET], p), 5),
                        "auc": round(roc_auc_score(inner_val[C.TARGET], p), 4)})
    table = pd.DataFrame(results).sort_values("log_loss")
    best = table.iloc[0][list(grid.keys())].to_dict()
    best = {k: (int(v) if k != "learning_rate" else float(v)) for k, v in best.items()}
    return best, table


# ---------------------------------------------------------------- helpers
def split_honest(df):
    rng = np.random.RandomState(C.SEED)
    tenants = np.array(sorted(df.tenant_id.unique()))
    held_out = sorted(rng.choice(tenants, C.N_HELDOUT_TENANTS, replace=False).tolist())
    seen = ~df.tenant_id.isin(held_out)
    fit = df[seen & (df.job_start_ts < C.FIT_END)]
    cal = df[seen & (df.job_start_ts >= C.FIT_END) & (df.job_start_ts < C.CALIBRATION_END)]
    val = df[df.job_start_ts >= C.CALIBRATION_END]
    return fit, cal, val, held_out


def cost_row(name, y, decisions):
    d = np.asarray(decisions)
    return {"policy": name, "expected_cost_per_job": round(expected_cost(y, d), 4),
            "alert_rate": round(float((d == ALERT).mean()), 4),
            "review_rate": round(float((d == REVIEW).mean()), 4),
            "missed_failures": int(((d == OK) & (np.asarray(y) == 1)).sum())}


def md_table(df: pd.DataFrame) -> str:
    cols = list(df.columns)
    lines = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    for _, r in df.iterrows():
        lines.append("| " + " | ".join(str(r[c]) for c in cols) + " |")
    return "\n".join(lines)


# ---------------------------------------------------------------- main
def main():
    C.ARTIFACT_DIR.mkdir(exist_ok=True)
    C.REPORT_DIR.mkdir(exist_ok=True)
    df = load_jobs(C.DATA_PATH)
    y_all = df[C.TARGET]
    print(f"Loaded {len(df):,} jobs, failure rate {y_all.mean():.3f}")
    thr = alert_threshold()
    report = {"threshold": thr}

    fit, cal, val, held_out = split_honest(df)
    report["split"] = {"fit_rows": len(fit), "calibration_rows": len(cal), "validation_rows": len(val),
                       "held_out_tenants": held_out}
    unseen_mask = val.tenant_id.isin(held_out).to_numpy()
    y_val = val[C.TARGET].to_numpy()

    # 1. leakage demo -----------------------------------------------------
    leaky_feats = C.FEATURES + ["actual_duration_s", "retry_count", "partial_bytes_transferred"]
    leaky = Pipeline([("pre", make_preprocessor(False)), ("clf", XGBClassifier(
        max_depth=3, n_estimators=200, random_state=C.SEED, n_jobs=4))])
    from sklearn.compose import ColumnTransformer  # leaky model needs the extra numeric columns
    leaky.set_params(pre=ColumnTransformer(
        [("base", make_preprocessor(False), C.FEATURES),
         ("leak", "passthrough", ["actual_duration_s", "retry_count", "partial_bytes_transferred"])]))
    leaky.fit(fit[leaky_feats], fit[C.TARGET])
    p_leaky = leaky.predict_proba(val[leaky_feats])[:, 1]
    leaky_dec = decide(p_leaky, np.zeros(len(val), bool), thr)
    report["leakage_demo"] = {"auc": round(float(roc_auc_score(y_val, p_leaky)), 4),
                              "expected_cost": round(expected_cost(y_val, leaky_dec), 4),
                              "note": "error_code alone also gives AUC 1.0: it is empty for every success"}
    print("Leaky model AUC:", report["leakage_demo"]["auc"])

    # 2. three models, honest validation ------------------------------------
    best_xgb, tuning = tune_xgb(fit)
    tuning.to_csv(C.REPORT_DIR / "xgb_tuning.csv", index=False)
    report["xgb_best_params"] = best_xgb
    print("Best XGBoost params:", best_xgb)
    makers = {"logistic_regression": make_logreg, "xgboost_tuned": lambda: make_xgb(**best_xgb),
              "lightgbm": make_lgbm}

    rows, cost_rows, fitted = [], [], {}
    base_rate = fit[C.TARGET].mean()
    rows.append({"model": "trivial (training failure rate)", "calibration": "-",
                 **score(y_val, np.full(len(val), base_rate))})
    cost_rows.append({"model": "trivial", **cost_row("always alert", y_val, np.full(len(val), ALERT))})
    cost_rows.append({"model": "trivial", **cost_row("never alert", y_val, np.full(len(val), OK))})

    val_review = np.array([len(r) > 0 for r in review_reasons(val.reset_index(drop=True), build_profile(fit))])
    for name, make in makers.items():
        pipe = make().fit(select_features(fit), fit[C.TARGET])
        raw_cal = pipe.predict_proba(select_features(cal))[:, 1]
        raw_val = pipe.predict_proba(select_features(val))[:, 1]
        fitted[name] = (pipe, raw_cal, raw_val)
        for method in ["none", "sigmoid", "isotonic"]:
            calib = Calibrator(method).fit(raw_cal, cal[C.TARGET])
            p = calib.transform(raw_val)
            s = score(y_val, p)
            s["auc_seen_tenants"] = round(float(roc_auc_score(y_val[~unseen_mask], p[~unseen_mask])), 4)
            s["auc_unseen_tenants"] = round(float(roc_auc_score(y_val[unseen_mask], p[unseen_mask])), 4)
            rows.append({"model": name, "calibration": method, **s})
            if method == "sigmoid":
                d_plain = decide(p, np.zeros(len(val), bool), thr)
                d_review = decide(p, val_review, thr)
                cost_rows.append({"model": name, **cost_row("threshold only", y_val, d_plain)})
                cost_rows.append({"model": name, **cost_row("threshold + abstain rule", y_val, d_review)})
    results = pd.DataFrame(rows)
    costs = pd.DataFrame(cost_rows)
    print(results.to_string(index=False))
    print(costs.to_string(index=False))

    # pick the final model by expected cost (threshold only, sigmoid calibration).
    # Costs within 0.01 per job are treated as a tie (that is 1 job in ~13,000):
    # the tie is broken by the lowest log loss, i.e. the most trustworthy probabilities.
    plain = costs[costs.policy == "threshold only"].set_index("model")
    tied = plain.index[plain.expected_cost_per_job <= plain.expected_cost_per_job.min() + 0.01]
    sig = results[(results.calibration == "sigmoid") & results.model.isin(tied)]
    chosen = sig.sort_values("log_loss").iloc[0]["model"]
    report["chosen_model"] = chosen
    print("Chosen:", chosen)

    # 3. random split comparison -----------------------------------------
    tr, te = train_test_split(df, test_size=0.25, random_state=C.SEED, stratify=df[C.TARGET])
    rnd = makers[chosen]().fit(select_features(tr), tr[C.TARGET])
    p_rnd = rnd.predict_proba(select_features(te))[:, 1]
    rnd_leaky = Pipeline([("pre", ColumnTransformer(
        [("base", make_preprocessor(False), C.FEATURES),
         ("leak", "passthrough", ["actual_duration_s", "retry_count", "partial_bytes_transferred"])])),
        ("clf", XGBClassifier(max_depth=3, n_estimators=200, random_state=C.SEED, n_jobs=4))]
    ).fit(tr[leaky_feats], tr[C.TARGET])
    # the honest number for the same model, from section 2
    honest = results[(results.model == chosen) & (results.calibration == "sigmoid")].iloc[0]
    # random split also needs calibration-free comparison: use raw AUC
    report["random_vs_honest"] = {
        "random_split_auc": round(float(roc_auc_score(te[C.TARGET], p_rnd)), 4),
        "random_split_leaky_auc": round(float(roc_auc_score(te[C.TARGET], rnd_leaky.predict_proba(te[leaky_feats])[:, 1])), 4),
        "honest_auc_all": float(honest["auc"]),
        "honest_auc_seen_tenants": float(honest["auc_seen_tenants"]),
        "honest_auc_unseen_tenants": float(honest["auc_unseen_tenants"]),
        "random_split_cost": round(expected_cost(te[C.TARGET], decide(p_rnd, np.zeros(len(te), bool), thr)), 4),
    }
    # random split where the same tenant-day appears on both sides: how many test rows share
    # a tenant with training? (all of them) - that is the second reason random flatters
    report["random_vs_honest"]["random_test_rows_with_tenant_in_train"] = float(te.tenant_id.isin(set(tr.tenant_id)).mean())
    report["random_vs_honest"]["random_test_rows_dated_before_last_train_row"] = float((te.job_start_ts < tr.job_start_ts.max()).mean())

    # 4. calibration plot for the chosen model ---------------------------
    pipe, raw_cal, raw_val = fitted[chosen]
    fig, ax = plt.subplots(figsize=(6, 6))
    ax.plot([0, 0.6], [0, 0.6], "k--", label="perfect calibration")
    for method, style in [("none", "o-"), ("sigmoid", "s-"), ("isotonic", "^-")]:
        p = Calibrator(method).fit(raw_cal, cal[C.TARGET]).transform(raw_val)
        t = reliability_table(y_val, p)
        r = results[(results.model == chosen) & (results.calibration == method)].iloc[0]
        ax.plot(t.mean_predicted, t.observed_rate, style,
                label=f"{method} (Brier {r.brier}, ECE {r.ece})")
    ax.set_xlabel("Predicted failure probability (bin average)")
    ax.set_ylabel("Observed failure rate")
    ax.set_title(f"Reliability on May-June validation - {chosen}")
    ax.legend(loc="upper left", fontsize=8)
    fig.tight_layout()
    fig.savefig(C.REPORT_DIR / "reliability.png", dpi=120)

    # 5. abstain rule & threshold sensitivity ----------------------------
    p_val = Calibrator("sigmoid").fit(raw_cal, cal[C.TARGET]).transform(raw_val)
    report["abstain"] = {
        "review_share_validation": round(float(val_review.mean()), 4),
        "review_share_seen_tenants": round(float(val_review[~unseen_mask].mean()), 4),
        "review_share_unseen_tenants": round(float(val_review[unseen_mask].mean()), 4),
        "cost_unseen_if_reviewed": round(expected_cost(y_val[unseen_mask], np.full(unseen_mask.sum(), REVIEW)), 4),
        "cost_unseen_if_model_decides": round(expected_cost(
            y_val[unseen_mask], decide(p_val[unseen_mask], np.zeros(unseen_mask.sum(), bool), thr)), 4),
    }
    report["threshold_sensitivity"] = {}
    for fa in [1, 2, 4, 8]:
        t = alert_threshold(C.COST_MISS, fa)
        d = decide(p_val, np.zeros(len(val), bool), t)
        y = y_val
        cost = (C.COST_MISS * ((d == OK) & (y == 1)) + fa * ((d == ALERT) & (y == 0))).mean()
        report["threshold_sensitivity"][f"false_alarm_cost_{fa}"] = {
            "threshold": round(t, 4), "alert_rate": round(float((d == ALERT).mean()), 4),
            "expected_cost": round(float(cost), 4),
            "always_alert_cost": round(float(fa * (1 - y.mean())), 4)}
    report["p_val_quantiles"] = {str(q): round(float(np.quantile(p_val, q)), 4)
                                 for q in [0.01, 0.05, 0.1, 0.25, 0.5, 0.75, 0.9, 0.99]}

    # 6. final model on Jan-May, calibrated on June ----------------------
    final_fit = df[df.job_start_ts < "2026-06-01"]
    final_cal = df[df.job_start_ts >= "2026-06-01"]
    final_pipe = makers[chosen]().fit(select_features(final_fit), final_fit[C.TARGET])
    final_calib = Calibrator("sigmoid").fit(final_pipe.predict_proba(select_features(final_cal))[:, 1],
                                            final_cal[C.TARGET])
    data_hash = hashlib.sha256(C.DATA_PATH.read_bytes()).hexdigest()[:8]
    version = f"{chosen}-sigmoid-{data_hash}-{datetime.now(timezone.utc):%Y%m%d}"
    model = FailureModel(final_pipe, final_calib, build_profile(df), thr, version)
    if chosen == "logistic_regression":
        model.train_means_ = final_pipe.named_steps["pre"].transform(select_features(final_fit)).mean(axis=0)
    joblib.dump(model, C.ARTIFACT_DIR / "model.joblib")
    report["model_version"] = version

    # write reports --------------------------------------------------------
    results.to_csv(C.REPORT_DIR / "results.csv", index=False)
    costs.to_csv(C.REPORT_DIR / "costs.csv", index=False)
    (C.REPORT_DIR / "metrics.json").write_text(json.dumps(report, indent=2, default=str))
    (C.REPORT_DIR / "results.md").write_text(
        "# Results (generated by `make run`)\n\n"
        "Validation = May-June 2026. Models learned from Jan-Mar, calibrated on April. "
        f"{C.N_HELDOUT_TENANTS} tenants were held out of training completely.\n\n"
        "## Model quality\n\n" + md_table(results) +
        "\n\n## Expected cost per job (20 : 2 : 4), sigmoid-calibrated probabilities\n\n" + md_table(costs) +
        "\n\n## Other numbers\n\n```json\n" + json.dumps(
            {k: report[k] for k in ["leakage_demo", "random_vs_honest", "abstain",
                                    "threshold_sensitivity", "p_val_quantiles", "chosen_model",
                                    "xgb_best_params", "model_version"]}, indent=2) + "\n```\n")
    print("Saved", C.ARTIFACT_DIR / "model.joblib", "version", version)


if __name__ == "__main__":
    main()
