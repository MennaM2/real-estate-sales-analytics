"""Offer-acceptance experiment.

Question: can the outcome of an offer (accepted vs rejected) be predicted from information that was
available when the offer was made?

Design choices (all documented in reports/model_evaluation.md)
--------------------------------------------------------------
* Target: ``accepted`` = 1, ``rejected`` = 0. Offers that are countered, still submitted or withdrawn have
  no final seller decision, so they are excluded from modelling (not guessed).
* Features: only information known at offer time. History features (prior offers, latest inspection /
  appraisal, repair cost to date) use records dated strictly BEFORE the offer date.
  ``status`` (the outcome), IDs, and the data-quality flag columns are never used as features.
* Split: chronological 80/20 hold-out (train = earlier offers, test = latest offers), the way a model would be
  used in practice. Model selection uses stratified 5-fold CV inside the training set only; the test set
  is evaluated once.
* All preprocessing sits inside the sklearn Pipeline, so it is re-fitted inside every CV fold (no leakage).
* A label-permutation test checks whether the cross-validated score is distinguishable from chance.
"""
from __future__ import annotations

import logging
from pathlib import Path

import joblib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (average_precision_score, balanced_accuracy_score, confusion_matrix, f1_score,
                             roc_auc_score, roc_curve, accuracy_score)
from sklearn.model_selection import StratifiedKFold, cross_validate, permutation_test_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from . import config, database
from .plotting import ACCENT, MUTED, PRIMARY, save, set_style

log = logging.getLogger(__name__)

NUMERIC = ["log_offer_amount", "log_property_price", "log_offer_to_price_ratio", "days_since_property_created",
           "client_prior_offers", "property_prior_offers", "log_prior_repair_cost",
           "latest_appraisal_to_offer_ratio"]
CATEGORICAL = ["property_type", "city", "offer_month", "offer_dow", "latest_inspection_result"]
FEATURES = NUMERIC + CATEGORICAL
SCORING = {"roc_auc": "roc_auc", "average_precision": "average_precision",
           "balanced_accuracy": "balanced_accuracy", "f1": "f1", "accuracy": "accuracy"}


# -----------------------------------------------------------------------------
# Dataset
# -----------------------------------------------------------------------------
def _prior_count(df: pd.DataFrame, key: str) -> pd.Series:
    """Number of offers with the same ``key`` dated strictly before this one (min-rank minus one)."""
    return df.groupby(key)["offer_date"].rank(method="min").astype(int) - 1


def _asof_latest(offers: pd.DataFrame, events: pd.DataFrame, date_col: str, value_cols: list[str]) -> pd.DataFrame:
    """Attach the most recent event of the same property dated strictly before the offer date."""
    left = offers[["offer_id", "property_id", "offer_date"]].sort_values("offer_date")
    right = events[["property_id", date_col] + value_cols].sort_values(date_col)
    merged = pd.merge_asof(left, right, left_on="offer_date", right_on=date_col, by="property_id", allow_exact_matches=False)
    return merged.set_index("offer_id")[value_cols]


def build_offer_dataset(db_path: Path = config.DB_PATH) -> pd.DataFrame:
    """One row per offer with leakage-safe features; includes ``status`` and ``accepted`` for target building."""
    with database.connect(db_path) as conn:
        offers = pd.read_sql_query("SELECT * FROM v_offers_enriched", conn, parse_dates=["offer_date"])
        created = pd.read_sql_query("SELECT property_id, created_at FROM properties", conn, parse_dates=["created_at"])
        insp = pd.read_sql_query("SELECT property_id, inspection_date, result FROM inspections", conn, parse_dates=["inspection_date"])
        appr = pd.read_sql_query("SELECT property_id, appraisal_date, appraised_value FROM appraisals", conn, parse_dates=["appraisal_date"])
        rep = pd.read_sql_query("SELECT property_id, repair_date, cost FROM repairs", conn, parse_dates=["repair_date"])

    df = offers.merge(created, on="property_id")
    df["days_since_property_created"] = (df.offer_date - df.created_at.dt.normalize()).dt.days
    df["log_offer_amount"] = np.log(df.offer_amount)
    df["log_property_price"] = np.log(df.property_price)
    df["log_offer_to_price_ratio"] = np.log(df.offer_to_property_price_ratio)
    df["offer_month"] = df.offer_date.dt.month.astype(str)
    df["offer_dow"] = df.offer_date.dt.dayofweek.astype(str)

    # history features – strictly earlier records only
    df["client_prior_offers"] = _prior_count(df, "client_id")
    df["property_prior_offers"] = _prior_count(df, "property_id")
    ins = _asof_latest(df, insp, "inspection_date", ["result"]).rename(columns={"result": "latest_inspection_result"})
    ap = _asof_latest(df, appr, "appraisal_date", ["appraised_value"])
    df = df.join(ins, on="offer_id").join(ap, on="offer_id")
    df["latest_inspection_result"] = df.latest_inspection_result.fillna("none_before_offer")
    df["latest_appraisal_to_offer_ratio"] = df.appraised_value / df.offer_amount          # NaN if no earlier appraisal
    r = rep.sort_values("repair_date").assign(cum_cost=lambda d: d.groupby("property_id").cost.cumsum())
    rp = _asof_latest(df, r, "repair_date", ["cum_cost"])
    df = df.join(rp, on="offer_id")
    df["log_prior_repair_cost"] = np.log1p(df.cum_cost.fillna(0))
    df["accepted"] = (df.status == "accepted").astype(int)
    return df


def make_target_frame(df: pd.DataFrame) -> pd.DataFrame:
    """Keep only offers with a final accept / reject decision, ordered chronologically."""
    d = df[df.status.isin(["accepted", "rejected"])].copy()
    return d.sort_values(["offer_date", "offer_id"]).reset_index(drop=True)


def chronological_split(d: pd.DataFrame, test_size: float = 0.2) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Earlier offers -> train, latest offers -> test. Input must already be sorted by date."""
    cut = int(round(len(d) * (1 - test_size)))
    return d.iloc[:cut].copy(), d.iloc[cut:].copy()


# -----------------------------------------------------------------------------
# Models
# -----------------------------------------------------------------------------
def make_preprocessor() -> ColumnTransformer:
    num = Pipeline([("impute", SimpleImputer(strategy="median", add_indicator=True)), ("scale", StandardScaler())])
    cat = Pipeline([("impute", SimpleImputer(strategy="constant", fill_value="missing")),
                    ("onehot", OneHotEncoder(handle_unknown="ignore", min_frequency=20, sparse_output=False))])
    return ColumnTransformer([("num", num, NUMERIC), ("cat", cat, CATEGORICAL)])


def candidate_models(seed: int = config.RANDOM_STATE) -> dict[str, Pipeline]:
    models = {
        "Baseline (class prior)": DummyClassifier(strategy="prior"),
        "Logistic regression": LogisticRegression(max_iter=2000, C=0.5),
        "Random forest": RandomForestClassifier(n_estimators=300, min_samples_leaf=25, n_jobs=-1, random_state=seed),
        "Gradient boosting": HistGradientBoostingClassifier(max_depth=3, learning_rate=0.05, max_iter=150, random_state=seed),
    }
    return {n: Pipeline([("prep", make_preprocessor()), ("model", m)]) for n, m in models.items()}


def univariate_screen(train: pd.DataFrame) -> pd.DataFrame:
    """Per-feature association with the target on the TRAIN set only."""
    rows = []
    y = train.accepted
    for c in NUMERIC:
        x = train[c]; m = x.notna()
        auc = roc_auc_score(y[m], x[m]) if m.sum() > 50 and y[m].nunique() == 2 else np.nan
        p = stats.mannwhitneyu(x[m][y[m] == 1], x[m][y[m] == 0]).pvalue
        rows.append({"feature": c, "type": "numeric", "statistic": "ROC-AUC of the raw feature", "value": auc, "p_value": p})
    for c in CATEGORICAL:
        ct = pd.crosstab(train[c], y)
        chi2, p, _, _ = stats.chi2_contingency(ct)
        v = np.sqrt(chi2 / (ct.values.sum() * (min(ct.shape) - 1)))
        rows.append({"feature": c, "type": "categorical", "statistic": "Cramér's V", "value": v, "p_value": p})
    out = pd.DataFrame(rows)
    out["significant_at_5pct_uncorrected"] = out.p_value < 0.05
    out["significant_after_bonferroni"] = out.p_value < 0.05 / len(out)
    return out


def bootstrap_auc_ci(y, score, n_boot: int = 2000, seed: int = config.RANDOM_STATE) -> tuple[float, float]:
    rng = np.random.default_rng(seed); y = np.asarray(y); score = np.asarray(score); n = len(y); aucs = []
    for _ in range(n_boot):
        i = rng.integers(0, n, n)
        if y[i].min() != y[i].max():
            aucs.append(roc_auc_score(y[i], score[i]))
    return tuple(np.percentile(aucs, [2.5, 97.5]))


def run_experiment(db_path: Path = config.DB_PATH, n_permutations: int = 50, seed: int = config.RANDOM_STATE) -> dict:
    full = build_offer_dataset(db_path)
    d = make_target_frame(full)
    train, test = chronological_split(d)
    X_tr, y_tr, X_te, y_te = train[FEATURES], train.accepted, test[FEATURES], test.accepted
    log.info("Offers: total %d, modelled %d (train %d / test %d); positive rate train %.3f test %.3f",
             len(full), len(d), len(train), len(test), y_tr.mean(), y_te.mean())

    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=seed)
    models = candidate_models(seed)
    cv_rows, cv_folds = [], {}
    for name, pipe in models.items():
        res = cross_validate(pipe, X_tr, y_tr, cv=cv, scoring=SCORING, n_jobs=1)
        cv_folds[name] = res["test_roc_auc"]
        cv_rows.append({"model": name, **{f"cv_{m}_mean": res[f"test_{m}"].mean() for m in SCORING},
                        **{f"cv_{m}_std": res[f"test_{m}"].std() for m in SCORING}})
    cv_df = pd.DataFrame(cv_rows)

    # model selection on TRAIN-CV only (never on the test set)
    real = cv_df[cv_df.model != "Baseline (class prior)"].sort_values("cv_roc_auc_mean", ascending=False)
    best_name = real.iloc[0].model

    # single evaluation on the hold-out set for every model (for transparency); best chosen above
    test_rows, test_scores = [], {}
    for name, pipe in models.items():
        pipe.fit(X_tr, y_tr)
        proba = pipe.predict_proba(X_te)[:, 1]; pred = (proba >= 0.5).astype(int)
        test_scores[name] = proba
        lo, hi = bootstrap_auc_ci(y_te, proba) if name != "Baseline (class prior)" else (0.5, 0.5)
        test_rows.append({"model": name, "test_roc_auc": roc_auc_score(y_te, proba), "test_auc_ci_low": lo, "test_auc_ci_high": hi,
                          "test_average_precision": average_precision_score(y_te, proba),
                          "test_balanced_accuracy": balanced_accuracy_score(y_te, pred),
                          "test_f1": f1_score(y_te, pred, zero_division=0), "test_accuracy": accuracy_score(y_te, pred)})
    test_df = pd.DataFrame(test_rows)

    perm_score, perm_null, perm_p = permutation_test_score(
        candidate_models(seed)[best_name], X_tr, y_tr, cv=cv, scoring="roc_auc", n_permutations=n_permutations, n_jobs=-1, random_state=seed)

    best = models[best_name]; best_proba = test_scores[best_name]
    best_test = test_df[test_df.model == best_name].iloc[0]
    majority = max(y_te.mean(), 1 - y_te.mean())
    univ = univariate_screen(train)
    if best_test.test_auc_ci_low <= 0.5 <= best_test.test_auc_ci_high and perm_p > 0.05:
        verdict = "no_reliable_signal"
    elif best_test.test_roc_auc < 0.60:
        verdict = "very_weak_signal"
    else:
        verdict = "some_signal"

    return {
        "dataset_summary": {"offers_total": len(full), "offers_modelled": len(d), "excluded_by_status": full.status.value_counts().drop(["accepted", "rejected"]).to_dict(),
                            "train_rows": len(train), "test_rows": len(test), "train_period": (str(train.offer_date.min().date()), str(train.offer_date.max().date())),
                            "test_period": (str(test.offer_date.min().date()), str(test.offer_date.max().date())),
                            "positive_rate_train": float(y_tr.mean()), "positive_rate_test": float(y_te.mean()), "majority_class_accuracy_test": float(majority)},
        "cv": cv_df, "cv_fold_auc": cv_folds, "test": test_df, "best_model": best_name, "best_pipeline": best,
        "permutation": {"cv_auc": float(perm_score), "null_mean": float(perm_null.mean()), "null_std": float(perm_null.std()),
                        "null_95pct": float(np.percentile(perm_null, 95)), "p_value": float(perm_p), "n_permutations": n_permutations, "null": perm_null},
        "univariate": univ, "y_test": y_te.values, "test_scores": test_scores, "verdict": verdict,
        "features": {"numeric": NUMERIC, "categorical": CATEGORICAL},
    }


# -----------------------------------------------------------------------------
# Artifacts
# -----------------------------------------------------------------------------
def make_figures(res: dict) -> list[Path]:
    set_style(); out = []
    y = res["y_test"]
    fig, axes = plt.subplots(1, 3, figsize=(17, 4.8)); fig.subplots_adjust(wspace=0.28)
    for name, s in res["test_scores"].items():
        fpr, tpr, _ = roc_curve(y, s); axes[0].plot(fpr, tpr, label=f"{name} (AUC {roc_auc_score(y, s):.3f})", lw=2 if name == res["best_model"] else 1.2)
    axes[0].plot([0, 1], [0, 1], color=MUTED, ls="--"); axes[0].set_xlabel("False positive rate"); axes[0].set_ylabel("True positive rate"); axes[0].set_title("ROC curves – hold-out test set"); axes[0].legend(fontsize=8, loc="lower right")
    data = [res["cv_fold_auc"][m] for m in res["cv_fold_auc"]]
    axes[1].boxplot(data, tick_labels=[m.replace(" ", "\n") for m in res["cv_fold_auc"]], showmeans=True); axes[1].axhline(0.5, color=ACCENT, ls="--", label="chance (0.5)")
    axes[1].set_ylim(0.4, 0.6); axes[1].set_ylabel("ROC-AUC (5 folds)"); axes[1].set_title("CV ROC-AUC (training period)"); axes[1].legend(loc="upper right")
    p = res["permutation"]; axes[2].hist(p["null"], bins=20, color=MUTED, label="shuffled labels"); axes[2].axvline(p["cv_auc"], color=PRIMARY, lw=2, label=f"real labels {p['cv_auc']:.3f}")
    axes[2].set_title(f"Permutation test (p = {p['p_value']:.2f})"); axes[2].set_xlabel(f"CV ROC-AUC – {res['best_model']}"); axes[2].legend()
    out.append(save(fig, config.MODEL_FIG_DIR / "01_model_evaluation.png"))

    best_s = res["test_scores"][res["best_model"]]; cm = confusion_matrix(y, (best_s >= .5).astype(int))
    fig, ax = plt.subplots(figsize=(4.8, 4.4)); ax.imshow(cm, cmap="Blues")
    for i in range(2):
        for j in range(2): ax.text(j, i, f"{cm[i, j]:,}", ha="center", va="center", fontsize=14, color="white" if cm[i, j] > cm.max() / 2 else "black")
    ax.set_xticks([0, 1]); ax.set_xticklabels(["rejected", "accepted"]); ax.set_yticks([0, 1]); ax.set_yticklabels(["rejected", "accepted"]); ax.set_xlabel("Predicted"); ax.set_ylabel("Actual"); ax.grid(False)
    ax.set_title(f"Confusion matrix – {res['best_model']}\n(threshold 0.5, test set)", fontsize=11)
    out.append(save(fig, config.MODEL_FIG_DIR / "02_confusion_matrix.png"))

    u = res["univariate"]; fig, ax = plt.subplots(figsize=(9, 4.8)); uu = u.sort_values("p_value", ascending=False)
    ax.barh(uu.feature, -np.log10(uu.p_value), color=[PRIMARY if s else MUTED for s in uu.significant_at_5pct_uncorrected]); ax.axvline(-np.log10(.05), color=ACCENT, ls="--", label="p = 0.05 (uncorrected)")
    ax.axvline(-np.log10(.05 / len(u)), color="black", ls=":", label="Bonferroni threshold"); ax.set_xlabel("-log10(p-value)  (higher = stronger association)"); ax.set_title("Univariate association of each feature with acceptance (training period)"); ax.legend()
    out.append(save(fig, config.MODEL_FIG_DIR / "03_univariate_screen.png"))
    return out


def save_model(res: dict, path: Path | None = None) -> Path:
    path = path or config.MODEL_DIR / "offer_acceptance_experiment.joblib"
    path.parent.mkdir(parents=True, exist_ok=True)
    meta = {"WARNING": "Experimental artefact. Verdict: %s. NOT suitable for any business decision." % res["verdict"],
            "target": "accepted (1) vs rejected (0)", "features": FEATURES, "best_model": res["best_model"],
            "test_metrics": res["test"].to_dict("records"), "random_state": config.RANDOM_STATE}
    joblib.dump({"pipeline": res["best_pipeline"], "metadata": meta}, path)
    return path
