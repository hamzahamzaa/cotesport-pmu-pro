"""Train compact PMU Top3/Top5 CatBoost models from verified race history.

Requires at least 30 distinct race dates; keeps all runners of a date in the
same chronological partition. No synthetic labels or rows are generated.
"""
from __future__ import annotations
import json
from pathlib import Path
import sys
import pandas as pd

ROOT=Path(__file__).resolve().parent
CSV=ROOT/"pmu_history.csv"
OUT=ROOT/"pmu_models_compact"
FEATURES=["wf","t5f","t3f","cons","dai","mkt_p","g_rat","n_rat","d4","unshod","top_drv","age","f_size"]
TARGETS={"top3":"y_t3","top5":"y_t5"}
MIN_RACES=30


def main():
    if not CSV.exists(): raise SystemExit(f"Historique absent: {CSV}")
    data=pd.read_csv(CSV)
    required=["race_date",*FEATURES,*TARGETS.values()]
    missing=[c for c in required if c not in data.columns]
    if missing: raise SystemExit("Colonnes manquantes: "+", ".join(missing))
    data["race_date"]=pd.to_datetime(data["race_date"],errors="coerce")
    data=data.dropna(subset=["race_date"])
    for col in FEATURES:
        data[col]=pd.to_numeric(data[col],errors="coerce")
    for col in TARGETS.values():
        data[col]=pd.to_numeric(data[col],errors="coerce")
    data=data.dropna(subset=list(TARGETS.values()))
    dates=sorted(data["race_date"].dt.strftime("%Y-%m-%d").unique())
    if len(dates)<MIN_RACES:
        raise SystemExit(f"Entraînement refusé: {len(dates)} dates/courses distinctes; minimum {MIN_RACES}. Collecter davantage de résultats PMU vérifiés.")
    split=max(1,int(len(dates)*0.8)); train_dates=set(dates[:split]); valid_dates=set(dates[split:])
    train=data[data.race_date.dt.strftime("%Y-%m-%d").isin(train_dates)].copy()
    valid=data[data.race_date.dt.strftime("%Y-%m-%d").isin(valid_dates)].copy()
    if len(valid_dates)<5 or len(train_dates)<20: raise SystemExit("Validation chronologique insuffisante.")
    try:
        from catboost import CatBoostClassifier
        from sklearn.metrics import brier_score_loss, log_loss
    except ImportError as exc:
        raise SystemExit(f"Dépendances absentes: {exc}. Installer requirements-ml.txt")
    X_train=train[FEATURES].replace([float("inf"),float("-inf")],pd.NA).fillna(-1)
    X_valid=valid[FEATURES].replace([float("inf"),float("-inf")],pd.NA).fillna(-1)
    OUT.mkdir(exist_ok=True)
    metrics={}
    for target,label in TARGETS.items():
        y_train=train[label].astype(int); y_valid=valid[label].astype(int)
        if y_train.nunique()<2 or y_valid.nunique()<2: raise SystemExit(f"Cible {target}: classes insuffisantes dans train/validation")
        model=CatBoostClassifier(iterations=350,depth=4,learning_rate=0.035,l2_leaf_reg=5,loss_function="Logloss",eval_metric="Logloss",random_seed=42,verbose=False,allow_writing_files=False)
        model.fit(X_train,y_train,eval_set=(X_valid,y_valid),early_stopping_rounds=40,verbose=False)
        probabilities=model.predict_proba(X_valid)[:,1]
        model.save_model(str(OUT/f"{target}.cbm"))
        metrics[target]={"brier":float(brier_score_loss(y_valid,probabilities)),"log_loss":float(log_loss(y_valid,probabilities,labels=[0,1]))}
    manifest={"schema":"cotesport-pmu-compact-v1","features":FEATURES,"targets":TARGETS,"race_count":len(dates),"train_races":len(train_dates),"validation_races":len(valid_dates),"min_races":MIN_RACES,"split":"chronological_by_race_date","metrics":metrics,"warning":"Experimental estimates; validate on additional seasons before production."}
    (OUT/"manifest.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps(manifest,ensure_ascii=False,indent=2))

if __name__=="__main__": main()
