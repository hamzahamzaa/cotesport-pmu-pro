"""Train PMU ML models from a properly grouped historical race dataset.

Required columns: race_id, race_date, MODEL_FEATURES, y_win, y_t3, y_t5.
At least 30 distinct races are required. Rows from one race are never split
between train and validation. This script does not fabricate race results.
"""
from __future__ import annotations

import json
import pickle
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.calibration import CalibratedClassifierCV
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, log_loss
from sklearn.model_selection import GroupKFold

from pmu_engine import MODEL_FEATURES, MODEL_SCHEMA

ROOT = Path(__file__).resolve().parent
CSV_PATH = ROOT / "pmu_history.csv"
MODEL_PATH = ROOT / "pmu_ml_model.pkl"
MANIFEST_PATH = ROOT / "pmu_ml_model.json"
TARGETS = {"win": "y_win", "top3": "y_t3", "top5": "y_t5"}
MIN_RACES = 30


def _fail(message: str) -> None:
    raise SystemExit(f"ENTRAÎNEMENT ARRÊTÉ: {message}")


def main() -> None:
    if not CSV_PATH.exists():
        _fail(f"fichier absent: {CSV_PATH.name}")
    data = pd.read_csv(CSV_PATH)
    required = {"race_id", "race_date", *MODEL_FEATURES, *TARGETS.values()}
    missing = sorted(required - set(data.columns))
    if missing:
        _fail("colonnes manquantes: " + ", ".join(missing) + ". Ne pas inventer les labels; collecter les arrivées officielles par course.")

    data["race_date"] = pd.to_datetime(data["race_date"], errors="coerce")
    data = data.dropna(subset=["race_id", "race_date"]).sort_values(["race_date", "race_id"]).reset_index(drop=True)
    race_dates = data.groupby("race_id")["race_date"].min().sort_values()
    race_count = int(race_dates.index.nunique())
    if race_count < MIN_RACES:
        _fail(f"seulement {race_count} courses distinctes; minimum requis={MIN_RACES}. Le CSV actuel doit d'abord être enrichi.")

    # Chronological holdout: all runners of a race remain in the same partition.
    ordered_ids = race_dates.index.tolist()
    split_at = max(1, int(len(ordered_ids) * 0.80))
    train_ids, valid_ids = set(ordered_ids[:split_at]), set(ordered_ids[split_at:])
    train = data[data["race_id"].isin(train_ids)].copy()
    valid = data[data["race_id"].isin(valid_ids)].copy()
    if train["race_id"].nunique() < 20 or valid["race_id"].nunique() < 5:
        _fail("séparation temporelle insuffisante: il faut >=20 courses train et >=5 courses validation")

    X_train = train[MODEL_FEATURES].apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan).fillna(0.0)
    X_valid = valid[MODEL_FEATURES].apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan).fillna(0.0)
    groups = train["race_id"].astype(str).to_numpy()

    try:
        import lightgbm as lgb
        from catboost import CatBoostClassifier
    except ImportError as exc:
        _fail(f"dépendance ML manquante ({exc}). Installer requirements-ml.txt")

    models: dict[str, dict] = {}
    metrics: dict[str, dict[str, float]] = {}
    for target, label in TARGETS.items():
        y_train = train[label].astype(int).to_numpy()
        y_valid = valid[label].astype(int).to_numpy()
        if len(np.unique(y_train)) < 2 or len(np.unique(y_valid)) < 2:
            _fail(f"cible {label}: les deux classes doivent être présentes dans train et validation")

        lgb_model = lgb.LGBMClassifier(
            n_estimators=180, learning_rate=0.035, max_depth=3,
            num_leaves=7, reg_lambda=2.0, random_state=42, verbose=-1,
        ).fit(X_train, y_train)
        cat_model = CatBoostClassifier(
            iterations=180, learning_rate=0.035, depth=4,
            l2_leaf_reg=4.0, random_seed=42, verbose=False,
        ).fit(X_train, y_train)
        # Materialize grouped folds explicitly; this keeps each race intact and
        # works across sklearn versions that do not route groups metadata.
        folds = list(GroupKFold(n_splits=3).split(X_train, y_train, groups))
        lr_model = CalibratedClassifierCV(
            estimator=LogisticRegression(max_iter=1500, class_weight="balanced"),
            method="sigmoid", cv=folds,
        )
        lr_model.fit(X_train, y_train)

        models[target] = {"lgb": lgb_model, "cat": cat_model, "lr": lr_model}
        p = (
            0.45 * lgb_model.predict_proba(X_valid)[:, 1]
            + 0.40 * cat_model.predict_proba(X_valid)[:, 1]
            + 0.15 * lr_model.predict_proba(X_valid)[:, 1]
        )
        p = np.clip(p, 1e-6, 1 - 1e-6)
        metrics[target] = {
            "brier": float(brier_score_loss(y_valid, p)),
            "log_loss": float(log_loss(y_valid, p, labels=[0, 1])),
            "validation_races": int(valid["race_id"].nunique()),
        }

    artifact = {
        "schema": MODEL_SCHEMA,
        "features": MODEL_FEATURES,
        "race_count": race_count,
        "trained_until": str(data["race_date"].max().date()),
        "models": models,
        "validation_metrics": metrics,
    }
    with MODEL_PATH.open("wb") as handle:
        pickle.dump(artifact, handle, protocol=pickle.HIGHEST_PROTOCOL)
    manifest = {
        "schema": MODEL_SCHEMA,
        "features": MODEL_FEATURES,
        "race_count": race_count,
        "trained_until": artifact["trained_until"],
        "validation_metrics": metrics,
    }
    MANIFEST_PATH.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Modèles entraînés sur {race_count} courses. Validation temporelle: {metrics}")
    print(f"Artefact: {MODEL_PATH.name} | Manifeste: {MANIFEST_PATH.name}")


if __name__ == "__main__":
    main()
