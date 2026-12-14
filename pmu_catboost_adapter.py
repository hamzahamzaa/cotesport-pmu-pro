"""Adapter for the experimental 49-feature CatBoost PMU models."""
from __future__ import annotations
import json
from pathlib import Path
from typing import Any
import math
import os
import re
import pandas as pd

ROOT = Path(__file__).resolve().parent
MODEL_DIR = ROOT / "pmu_models"
SCHEMA = "cotesport-pmu-v2"

NUMERIC = [
    "num", "age", "distance", "allocation", "Poids", "Valeur", "Place_Corde",
    "Taux_Victoire", "Taux_Place", "ELO_Cheval", "ELO_Jockey", "ELO_Entraineur",
    "ELO_Proprio", "ELO_Eleveur", "Sigma_Horse", "IMDC", "Turf_Points", "TPch_90",
    "Moy_TPch_90", "Rang_J", "TPJ_90", "Synergie_JCh", "distanceRecord_sec",
    "Taux_Incident", "nombre_victoire", "nombre_place", "Gains_Totaux", "Courses_courues",
    "Repos", "Moy_Alloc", "Moy_TPch_365", "TPJ_365", "Moy_TPJ_365", "Moy_TPJ_90",
    "PC", "delta_poids", "delta_valeur", "poids_prec", "valeur_prec"
]
CATEGORICAL = [
    "Sexe", "jockey_driver", "trainer", "idjockey", "identraineur", "ferrure",
    "discipline", "hippodrome", "breeder", "Classe_Groupe"
]
FEATURES = NUMERIC + CATEGORICAL
MODEL_FILES = {"win":"Y_WIN_model.cbm", "top3":"Y_TOP3_model.cbm", "top5":"Y_TOP5_model.cbm"}

ALIASES = {
    "num": ("N", "num", "numPmu", "numero"),
    "age": ("age", "ageCheval"),
    "distance": ("_race_distance", "distance", "distanceCourse"),
    "allocation": ("_race_allocation", "allocation", "montantPrix", "prix"),
    "Poids": ("handicap_poids", "poids", "Poids"),
    "Valeur": ("handicap_valeur", "valeurHandicap", "Valeur"),
    "Place_Corde": ("place_corde", "placeCorde", "corde", "Place_Corde"),
    "Taux_Victoire": ("Taux_Victoire", "tauxVictoire", "taux_victoire"),
    "Taux_Place": ("Taux_Place", "tauxPlace", "taux_place"),
    "ELO_Cheval": ("ELO_Cheval", "eloCheval", "elo_cheval"),
    "ELO_Jockey": ("ELO_Jockey", "eloJockey", "elo_jockey", "elo_driver"),
    "ELO_Entraineur": ("ELO_Entraineur", "eloEntraineur", "elo_entraineur", "elo_trainer"),
    "ELO_Proprio": ("ELO_Proprio", "eloProprietaire", "elo_proprio", "elo_proprietaire"),
    "ELO_Eleveur": ("ELO_Eleveur", "eloEleveur", "elo_eleveur"),
    "Sigma_Horse": ("Sigma_Horse", "sigmaHorse", "sigma_horse"),
    "IMDC": ("IMDC", "imdc"),
    "Turf_Points": ("Turf_Points", "turfPoints", "turf_points"),
    "TPch_90": ("TPch_90", "tpch90", "tpch_90"),
    "Moy_TPch_90": ("Moy_TPch_90", "moyTpch90", "moy_tpch_90"),
    "Rang_J": ("Rang_J", "rangJockey", "rang_j", "rang_jockey"),
    "TPJ_90": ("TPJ_90", "tpj90", "tpj_90"),
    "Synergie_JCh": ("Synergie_JCh", "synergieJockeyCheval", "synergie_jch", "synergie_jockey_cheval"),
    "distanceRecord_sec": ("distanceRecord_sec", "record_distance_sec", "record", "reductionKilometrique"),
    "Taux_Incident": ("Taux_Incident", "tauxIncident", "taux_incident"),
    "nombre_victoire": ("nombre_victoire", "nombreVictoires", "nombre_victoires"),
    "nombre_place": ("nombre_place", "nombrePlaces", "nombre_places"),
    "Gains_Totaux": ("gains", "gainsCarriere", "Gains_Totaux", "gains_totaux"),
    "Courses_courues": ("Courses_courues", "coursesCourues", "nombreCourses", "courses_courues"),
    "Repos": ("Repos", "repos", "joursRepos", "jours_repos"),
    "Moy_Alloc": ("Moy_Alloc", "moyenneAllocation", "moy_alloc"),
    "Moy_TPch_365": ("Moy_TPch_365", "moyTpch365", "moy_tpch_365"),
    "TPJ_365": ("TPJ_365", "tpj365", "tpj_365"),
    "Moy_TPJ_365": ("Moy_TPJ_365", "moyTpj365", "moy_tpj_365"),
    "Moy_TPJ_90": ("Moy_TPJ_90", "moyTpj90", "moy_tpj_90"),
    "PC": ("PC", "pc"),
    "delta_poids": ("delta_poids", "deltaPoids"),
    "delta_valeur": ("delta_valeur", "deltaValeur"),
    "poids_prec": ("poids_prec", "poidsPrecedent"),
    "valeur_prec": ("valeur_prec", "valeurPrecedente"),
    "Sexe": ("sexe", "Sexe"),
    "jockey_driver": ("jockey", "driver", "jockey_driver"),
    "trainer": ("entraineur", "trainer"),
    "idjockey": ("idjockey", "idJockey", "id_jockey"),
    "identraineur": ("identraineur", "idEntraineur", "id_entraineur"),
    "ferrure": ("ferrure", "deferre"),
    "discipline": ("_race_discipline", "discipline"),
    "hippodrome": ("_race_hippodrome", "hippodrome"),
    "breeder": ("breeder", "eleveur", "nomEleveur"),
    "Classe_Groupe": ("Classe_Groupe", "classeGroupe", "classe_groupe", "groupe"),
}

def _get(row: dict[str, Any], names: tuple[str, ...]):
    def unwrap(value):
        if isinstance(value, dict):
            for nested in ("valeur", "value", "libelle", "nom", "points", "score"):
                if value.get(nested) not in (None, ""):
                    return value[nested]
        return value

    for key in names:
        value = unwrap(row.get(key))
        if value is not None and value != "":
            return value
    # Accept documented snake_case/case variants without requiring exact spelling.
    normalized = {re.sub(r"[^a-z0-9]", "", str(k).lower()): v for k, v in row.items()}
    for key in names:
        value = unwrap(normalized.get(re.sub(r"[^a-z0-9]", "", key.lower())))
        if value is not None and value != "":
            return value
    return None

def _record_seconds(value):
    if value is None: return None
    import re
    s = str(value).strip().replace(',', '.')
    m = re.search(r"(\d+)\s*['’:](\d{1,2})(?:[.,](\d))?", s)
    if m:
        a,b,c=m.groups(); return int(a)*60+int(b)+(int(c)/10 if c else 0)
    try: return float(s)
    except (TypeError, ValueError): return None

def _music_places(value: Any) -> list[int]:
    """Extract only numeric finishing positions from the published music."""
    import re
    clean = re.sub(r"\(\d{2,4}\)", " ", str(value or ""))
    found = []
    for token in re.findall(r"(\d+)\s*[a-zA-Z]", clean):
        try:
            place = int(token)
            if 1 <= place <= 30:
                found.append(place)
        except ValueError:
            pass
    return found


def _first_number(row: dict[str, Any], *names: str):
    for name in names:
        value = row.get(name)
        if isinstance(value, dict):
            value = value.get("valeur", value.get("value", value.get("libelle")))
        try:
            if value is not None and str(value).strip() != "":
                number = float(str(value).replace(" ", "").replace(",", ".").replace("€", ""))
                if math.isfinite(number):
                    return number
        except (TypeError, ValueError):
            continue
    return None


def _derive(row: dict[str, Any]) -> dict[str, Any]:
    """Derive only transparent statistics from live fields; never fabricate ELOs."""
    out = dict(row)
    wins = _first_number(row, "nombre_victoire", "nombreVictoires", "victoires")
    places = _first_number(row, "nombre_place", "nombrePlaces", "places")
    races = _first_number(row, "Courses_courues", "coursesCourues", "nombreCourses")
    if races is not None and races > 0:
        if wins is not None and "Taux_Victoire" not in out:
            out["Taux_Victoire"] = wins / races
        if places is not None and "Taux_Place" not in out:
            out["Taux_Place"] = places / races
    music = row.get("musique", row.get("Musique", ""))
    places_music = _music_places(music)
    if places_music:
        if "Sigma_Horse" not in out:
            mean = sum(places_music) / len(places_music)
            out["Sigma_Horse"] = math.sqrt(sum((x - mean) ** 2 for x in places_music) / len(places_music))
        # This is explicitly a rate over the available music window, not a 90-day rate.
        if "Taux_Incident" not in out:
            import re
            tokens = re.findall(r"[0-9]+\s*[a-zA-Z]*|[a-zA-Z]+", re.sub(r"\(\d{2,4}\)", " ", str(music)))
            incidents = sum(1 for token in tokens if re.fullmatch(r"(?:Da|Dm|A|T|Ar|0)", token.strip(), re.I))
            if tokens:
                out["Taux_Incident"] = incidents / len(tokens)
    return out


def build_features(rows: list[dict[str, Any]], manifest: dict) -> tuple[pd.DataFrame, float, int]:
    features = manifest.get("features")
    cats = manifest.get("categorical_features")
    if features != FEATURES or cats != CATEGORICAL:
        raise ValueError("Le manifeste ne correspond pas au schéma de 49 variables attendu.")
    records=[]; observed=0; total=len(rows)*len(features)
    for original in rows:
        row = _derive(original)
        rec={}
        for col in NUMERIC:
            val = _get(row, ALIASES[col])
            if col == "distanceRecord_sec": val = _record_seconds(val)
            try:
                val = float(str(val).replace(',', '.')) if val is not None else float('nan')
                if not math.isfinite(val): val=float('nan')
            except (TypeError, ValueError): val=float('nan')
            rec[col]=val
            if not math.isnan(val): observed += 1
        for col in CATEGORICAL:
            val=_get(row, ALIASES[col])
            if val is not None and str(val).strip():
                rec[col]=str(val).strip(); observed += 1
            else:
                # CatBoost needs a string for categorical columns. UNKNOWN is a
                # safe sentinel but is NOT counted as observed coverage.
                rec[col]="UNKNOWN"
        records.append(rec)
    frame=pd.DataFrame(records, columns=features)
    coverage=(observed/total) if total else 0.0
    return frame, coverage, total


def feature_coverage_report(rows: list[dict[str, Any]], manifest: dict) -> dict[str, Any]:
    frame, coverage, total = build_features(rows, manifest)
    missing = [name for name in FEATURES if name not in frame.columns or
               (frame[name].isna().all() if name in NUMERIC else (frame[name] == "UNKNOWN").all())]
    per_feature = {}
    for name in FEATURES:
        if name in NUMERIC:
            per_feature[name] = float(frame[name].notna().mean()) if len(frame) else 0.0
        else:
            per_feature[name] = float((frame[name] != "UNKNOWN").mean()) if len(frame) else 0.0
    return {"coverage": coverage, "observed": int(round(coverage * total)),
            "total": total, "missing_features": missing, "per_feature": per_feature}

def predict_catboost(rows: list[dict[str, Any]]) -> tuple[dict[str, list[float]] | None, str, float]:
    manifest_path=MODEL_DIR/"feature_manifest.json"
    if not manifest_path.exists(): return None, "Manifeste CatBoost absent", 0.0
    try:
        manifest=json.loads(manifest_path.read_text(encoding="utf-8"))
        if manifest.get("schema") != SCHEMA or manifest.get("model_family") != "CatBoostClassifier":
            return None, "Manifeste CatBoost incompatible", 0.0
        frame, coverage, total=build_features(rows, manifest)
        # CatBoost n'exige pas une couverture complète : il traite nativement
        # les NaN numériques. Les catégories absentes sont représentées par
        # UNKNOWN dans build_features(). Ne jamais bloquer l'inférence sur un
        # seuil global arbitraire de couverture.
        from catboost import CatBoostClassifier
        preds={}
        for target, filename in MODEL_FILES.items():
            path=MODEL_DIR/filename
            if not path.exists(): raise FileNotFoundError(filename)
            model=CatBoostClassifier()
            model.load_model(str(path))
            if list(model.feature_names_) != FEATURES:
                raise ValueError(f"Ordre/noms des variables incompatibles dans {filename}")
            preds[target]=model.predict_proba(frame)[:,1].astype(float).tolist()
        report = feature_coverage_report(rows, manifest)
        missing_count = len(report["missing_features"])
        note = f" · {missing_count} variables totalement absentes" if missing_count else ""
        quality_note = " · couverture faible: interprétation très prudente" if coverage < 0.50 else ""
        training_rows = int(manifest.get("training_rows", 0) or 0)
        training_note = f" · entraîné sur {training_rows} observations" if training_rows else " · historique d'entraînement non documenté"
        return preds, (f"CatBoost WIN/TOP3/TOP5 entraîné et chargé{training_note} · "
                       f"couverture réelle {coverage:.0%}{note}{quality_note}"), coverage
    except Exception as exc:
        return None, f"CatBoost indisponible : {type(exc).__name__}: {exc}", 0.0
