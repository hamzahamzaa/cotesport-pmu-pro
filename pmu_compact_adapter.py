"""Compact PMU CatBoost adapter using 13 live features derived by pmu_engine.

This model is deliberately separate from the 49-feature external-data model.
It never fills missing features with fabricated values and only loads models
trained from the project's chronological PMU history.
"""
from __future__ import annotations
import json
from pathlib import Path
from typing import Any
import math
import pandas as pd

ROOT = Path(__file__).resolve().parent
MODEL_DIR = ROOT / "pmu_models_compact"
FEATURES = ["wf", "t5f", "t3f", "cons", "dai", "mkt_p", "g_rat", "n_rat", "d4", "unshod", "top_drv", "age", "f_size"]
TARGETS = {"top3": "y_t3", "top5": "y_t5"}
SCHEMA = "cotesport-pmu-compact-v1"


def build_live_features(rows: list[dict[str, Any]]) -> tuple[pd.DataFrame, float]:
    mapping = {
        "wf": "_wf", "t5f": "_t5f", "t3f": "_t3f", "cons": "_cons",
        "dai": "_dai", "mkt_p": "_mkt_p", "g_rat": "_g_rat", "n_rat": "_n_rat",
        "d4": "_d4", "unshod": "_unshod", "top_drv": "_top_drv", "age": "_age", "f_size": "_f_size",
    }
    data=[]; observed=0; total=len(rows)*len(FEATURES)
    for row in rows:
        record={}
        for feature, key in mapping.items():
            value=row.get(key)
            try:
                value=float(value)
                if not math.isfinite(value): raise ValueError
                observed += 1
            except (TypeError, ValueError):
                value=float("nan")
            record[feature]=value
        data.append(record)
    frame=pd.DataFrame(data, columns=FEATURES)
    return frame, (observed/total if total else 0.0)


def predict_compact(rows: list[dict[str, Any]]) -> tuple[dict[str, list[float]] | None, str, float]:
    frame, coverage = build_live_features(rows)
    manifest_path=MODEL_DIR/"manifest.json"
    if not manifest_path.exists():
        observed = int(round(coverage * len(rows) * len(FEATURES)))
        total = len(rows) * len(FEATURES)
        return None, (f"Modèle compact non entraîné (manifeste absent) · disponibilité live "
                      f"{observed}/{total} valeurs ({coverage:.0%}) · schéma de {len(FEATURES)} variables"), coverage
    try:
        manifest=json.loads(manifest_path.read_text(encoding="utf-8"))
        if manifest.get("schema") != SCHEMA or manifest.get("features") != FEATURES:
            raise ValueError("manifeste compact incompatible")
        if int(manifest.get("race_count", 0)) < int(manifest.get("min_races", 30)):
            return None, (f"Modèle compact non activé · historique vérifié insuffisant "
                          f"({manifest.get('race_count', 0)}/{manifest.get('min_races', 30)} courses)"), coverage
        if coverage < 0.999:
            observed = int(round(coverage * len(rows) * len(FEATURES)))
            total = len(rows) * len(FEATURES)
            return None, (f"Modèle compact entraîné mais non utilisé · disponibilité live "
                          f"{observed}/{total} valeurs ({coverage:.0%}); seuil requis 100%"), coverage
        from catboost import CatBoostClassifier
        preds={}
        for target in TARGETS:
            path=MODEL_DIR/f"{target}.cbm"
            if not path.exists(): raise FileNotFoundError(path.name)
            model=CatBoostClassifier(); model.load_model(str(path))
            if list(model.feature_names_) != FEATURES: raise ValueError(f"variables incompatibles: {target}")
            preds[target]=model.predict_proba(frame)[:,1].astype(float).tolist()
        quality_note = " · prudence : couverture live faible" if coverage < 0.50 else ""
        return preds, f"CatBoost PMU compact TOP3/TOP5 actif · couverture live {coverage:.0%} · {manifest['race_count']} courses historiques{quality_note}", coverage
    except Exception as exc:
        return None, f"Modèle PMU compact indisponible : {type(exc).__name__}: {exc}", coverage
