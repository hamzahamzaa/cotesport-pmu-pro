"""PMU ranking, probability simulation and ticket diversification.

Scores are heuristic unless a compatible, sufficiently trained model artifact is
available. They are not betting guarantees or calibrated probabilities by default.
"""
from __future__ import annotations

import itertools
import json
import math
import os
import pickle
import random
import re
from pathlib import Path
from typing import Any

import pandas as pd
import numpy as np

_NR = {
    "NP", "NONPARTANT", "FORFAIT", "RETIRE", "RETIR", "SCRATCHED",
    "WITHDRAWN", "NONCOURANT", "NONCOURRANT", "ABANDON",
}
_FAULT_CODES = {"da", "dm", "a", "t", "ar", "0"}
_TD = {
    "BAZIRE", "RAFFIN", "ABRIVARD", "NIVARD", "ROCHARD", "THOMAIN",
    "BONNE", "BARRIER", "MOTTIER", "PLOQUIN", "GELORMINI",
    "LEBOURGEOIS", "LAGADEUC", "VERVA", "OUVRIE", "SOUMILLON",
    "GUYON", "BARZALONA", "DEMURO", "PASQUIER",
}
MODEL_SCHEMA = "cotesport-pmu-v2"
MODEL_FEATURES = [
    "wf", "t5f", "t3f", "cons", "dai", "mkt_p", "g_rat", "n_rat",
    "d4", "unshod", "top_drv", "age", "f_size", "speed_norm",
    "odds_move", "data_quality",
]


def _norm(value: Any) -> str:
    return re.sub(r"[^A-Z0-9]", "", str(value or "").upper())


def _num(value: Any) -> float | None:
    if value is None or value == "":
        return None
    if isinstance(value, dict):
        value = value.get("valeur", value.get("value", value.get("libelle")))
    try:
        result = float(str(value).replace(" ", "").replace(",", ".").replace("€", ""))
        return result if math.isfinite(result) else None
    except (TypeError, ValueError):
        return None


def parse_music(music: Any, lim: int = 10) -> list[dict[str, Any]]:
    """Parse PMU music; year markers such as (25) are not race results."""
    clean = re.sub(r"\(\d{2,4}\)", " ", str(music or ""))
    tokens = re.findall(r"\d+\s*[a-zA-Z]*|[a-zA-Z]+", clean)[:lim]
    parsed = []
    for token in tokens:
        match = re.fullmatch(r"\s*(\d+)\s*([a-zA-Z]*)\s*", token)
        if match:
            parsed.append({"place": int(match.group(1)), "code": match.group(2).lower()})
        else:
            parsed.append({"place": None, "code": token.lower()})
    return parsed


def _get_odds(row: dict[str, Any], *keys: str) -> float | None:
    for key in keys:
        value = _num(row.get(key))
        if value is not None and value > 1.0:
            return value
    return None


def _is_non_runner(row: dict[str, Any]) -> bool:
    status = row.get("statut", row.get("statutParticipant", "PARTANT"))
    if isinstance(status, dict):
        status = status.get("libelle", status.get("value", "PARTANT"))
    status_norm = _norm(status)
    driver_norm = _norm(row.get("jockey", row.get("driver", "")))
    return status_norm in _NR or any(code in status_norm for code in ("NONPARTANT", "FORFAIT")) or "NONPARTANT" in driver_norm


def _record_seconds(value: Any) -> float | None:
    """Parse common trotting records such as 1'10" or 1'12'3."""
    text = str(value or "").strip().replace(",", ".")
    match = re.search(r"(\d+)\s*['’:]\s*(\d{1,2})(?:[.,](\d))?", text)
    if not match:
        return None
    minutes, seconds, tenth = match.groups()
    return int(minutes) * 60 + int(seconds) + (int(tenth) / 10 if tenth else 0.0)


def _consistency(places: list[float]) -> float:
    if len(places) < 2:
        return 0.5 if places else 0.0
    mean = sum(places) / len(places)
    variance = sum((x - mean) ** 2 for x in places) / len(places)
    # A bounded consistency indicator; lower dispersion means higher score.
    return max(0.0, min(1.0, 1.0 - math.sqrt(variance) / 8.0))


def _load_compatible_model() -> tuple[dict[str, Any] | None, str]:
    """Load only versioned artifacts with the exact inference schema."""
    path = Path(__file__).resolve().with_name("pmu_ml_model.pkl")
    manifest_path = Path(__file__).resolve().with_name("pmu_ml_model.json")
    if not path.exists():
        return None, "Modèle ML absent"
    # Validate a plain JSON manifest before deserializing pickle. Legacy artifacts
    # without a manifest are deliberately not loaded.
    if not manifest_path.exists():
        return None, "Ancien modèle ignoré : manifeste de compatibilité absent"
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        if manifest.get("schema") != MODEL_SCHEMA:
            return None, "Modèle ML ignoré : version de schéma incompatible"
        if manifest.get("features") != MODEL_FEATURES:
            return None, "Modèle ML ignoré : liste de variables différente"
        if int(manifest.get("race_count", 0)) < 30:
            return None, "Modèle ML ignoré : moins de 30 courses d'entraînement"
        with path.open("rb") as handle:
            artifact = pickle.load(handle)
        if not isinstance(artifact, dict) or artifact.get("schema") != MODEL_SCHEMA:
            return None, "Artefact ML incompatible avec son manifeste"
        if artifact.get("features") != MODEL_FEATURES:
            return None, "Artefact ML : liste de variables différente"
        if int(artifact.get("race_count", 0)) < 30:
            return None, "Artefact ML : moins de 30 courses d'entraînement"
        models = artifact.get("models", {})
        if not all(k in models for k in ("win", "top3", "top5")):
            return None, "Modèle ML ignoré : cibles Win/Top3/Top5 incomplètes"
        return artifact, "Modèle ML compatible"
    except Exception as exc:
        return None, f"Modèle ML ignoré : {type(exc).__name__}: {exc}"


def _model_features(rows: list[dict[str, Any]], market: dict[int, float], field_size: int) -> pd.DataFrame:
    frame = pd.DataFrame(rows)
    frame["mkt_p"] = [market.get(int(r["N"]), 0.0) for r in rows]
    gains = [_num(r.get("gains", r.get("gainsCarriere"))) or 0.0 for r in rows]
    max_gains = max(gains, default=0.0)
    frame["g_rat"] = [g / max_gains if max_gains > 0 else 0.0 for g in gains]
    max_n = max((int(r["N"]) for r in rows), default=1)
    frame["n_rat"] = [int(r["N"]) / max_n for r in rows]
    frame["f_size"] = field_size
    for key in MODEL_FEATURES:
        if key not in frame:
            frame[key] = 0.0
    return frame[MODEL_FEATURES].apply(pd.to_numeric, errors="coerce").fillna(0.0)


def _normalize_expected(values: list[float], total: float) -> list[float]:
    vals = [max(0.0, float(v)) for v in values]
    s = sum(vals)
    if s <= 0:
        return [total / len(vals)] * len(vals) if vals else []
    return [v * total / s for v in vals]


def _project_bounded(values: list[float], total: float, lower: list[float] | None = None,
                     upper: float = 100.0) -> list[float]:
    """Project values to a fixed sum while respecting per-runner probability bounds."""
    if not values:
        return []
    lo = [max(0.0, float(x)) for x in (lower or [0.0] * len(values))]
    if len(lo) != len(values) or sum(lo) > total + 1e-8 or total > upper * len(values) + 1e-8:
        return _normalize_expected(values, total)
    raw = [float(x) for x in values]
    left, right = -upper * 2.0, upper * 2.0
    for _ in range(80):
        shift = (left + right) / 2.0
        current = sum(min(upper, max(lo[i], raw[i] + shift)) for i in range(len(raw)))
        if current < total:
            left = shift
        else:
            right = shift
    shift = (left + right) / 2.0
    return [min(upper, max(lo[i], raw[i] + shift)) for i in range(len(raw))]


def rank_pmu_horses(data, race_date=None, n_sims: int = 5000, seed: int = 42) -> pd.DataFrame:
    """Rank valid runners and estimate Win/Top3/Top5 via Plackett-Luce simulation."""
    source = data.to_dict(orient="records") if isinstance(data, pd.DataFrame) else list(data or [])
    runners: list[dict[str, Any]] = []
    seen: set[int] = set()
    for original in source:
        if not isinstance(original, dict) or _is_non_runner(original):
            continue
        number = _num(original.get("N", original.get("numPmu", original.get("numero"))))
        if number is None or not number.is_integer() or number <= 0 or int(number) in seen:
            continue
        number = int(number)
        seen.add(number)
        odds = _get_odds(original, "Cote", "cote", "rapportDirect", "coteProbable")
        runners.append({**original, "N": number, "Cote": odds,
                        "Musique": str(original.get("musique", "") or ""),
                        "_status": str(original.get("statut", original.get("statutParticipant", "PARTANT")) or "PARTANT")})
    if not runners:
        result = pd.DataFrame()
        result.attrs["diagnostics"] = ["Aucun partant valide après filtrage des NP/Forfaits"]
        return result

    field_size = len(runners)
    # Apply discipline-specific rules only when the race metadata identifies it.
    race_meta = " ".join(str(r.get(k, "") or "") for r in runners[:1] for k in (
        "discipline", "typeCourse", "type_course", "specialite", "specialité",
        "libelleDiscipline", "genreCourse", "courseType", "type",
        "_race_discipline"
    )).upper()
    is_trot = any(tag in race_meta for tag in ("TROT", "ATTEL", "MONTE"))
    is_galop = any(tag in race_meta for tag in ("GALOP", "PLAT", "HAIES", "OBSTACLE"))
    odds_rows = [(r["N"], r["Cote"]) for r in runners if r["Cote"] is not None]
    # Market probabilities are comparable only when at least two real quotes
    # exist. A single quote must not become an artificial 100% market favorite.
    inv_sum = sum(1.0 / odds for _, odds in odds_rows)
    market = {n: (1.0 / odds) / inv_sum for n, odds in odds_rows} if inv_sum and len(odds_rows) >= 2 else {}
    gains_values = [_num(r.get("gains", r.get("gainsCarriere"))) for r in runners]
    valid_gains = [g for g in gains_values if g is not None and g >= 0]
    max_gains = max(valid_gains, default=0.0)
    records = [_record_seconds(r.get("record", r.get("reductionKilometrique"))) for r in runners]
    valid_records = [x for x in records if x is not None]
    best_record = min(valid_records, default=None)
    worst_record = max(valid_records, default=None)

    preliminary: list[dict[str, Any]] = []
    for idx, row in enumerate(runners):
        number, odds = row["N"], row["Cote"]
        music = parse_music(row["Musique"], 10)
        recent = music[:5]
        places = [float(x["place"]) for x in music if x["place"] is not None and 1 <= x["place"] <= 30]
        points = {1: 10.0, 2: 8.8, 3: 8.0, 4: 7.0, 5: 6.0}
        form_values = [
            (1.5 if x["code"] in _FAULT_CODES else 4.0) if x["place"] is None
            else points.get(x["place"], 4.2 if x["place"] <= 8 else 2.2)
            for x in recent
        ]
        weights = [0.82 ** i for i in range(len(form_values))]
        has_music = bool(music)
        weighted_form = sum(v * w for v, w in zip(form_values, weights)) / sum(weights) if weights else None
        t3f = (sum(1 for x in music if x["place"] is not None and x["place"] <= 3) / len(music)) if has_music else None
        t5f = (sum(1 for x in music if x["place"] is not None and x["place"] <= 5) / len(music)) if has_music else None
        fault_count = sum(1 for x in music[:8] if x["place"] is None and x["code"] in _FAULT_CODES)
        age_value = _num(row.get("age"))
        age = int(age_value) if age_value is not None and age_value > 0 else None
        dai = min(1.0, fault_count / max(1, min(8, len(music))) * (1.25 if age is not None and age <= 4 else 1.0)) if has_music else None
        consistency = _consistency(places[:8]) if places else None
        momentum = (0.55 if any(x["place"] == 1 for x in music[:2]) else (0.25 if any(x["place"] in (2, 3) for x in music[:2]) else 0.0)) if has_music else None
        # Recent acceleration is available only when at least two results exist.
        recent_mean = sum(form_values[:2]) / len(form_values[:2]) if form_values else None
        previous_values = form_values[2:4]
        previous_mean = sum(previous_values) / len(previous_values) if previous_values else recent_mean
        form_acceleration = max(-1.0, min(1.0, (recent_mean - previous_mean) / 5.0)) if recent_mean is not None and previous_mean is not None and len(form_values) >= 3 else None
        best_recent = max(form_values) if form_values else None
        regression_penalty = max(0.0, -form_acceleration) if form_acceleration is not None else 0.0
        form_score = (max(0.0, min(10.0,
            0.62 * weighted_form + 1.8 * t5f + (momentum or 0.0)
            + 0.45 * (form_acceleration or 0.0) + 0.20 * ((best_recent or weighted_form) - weighted_form)
            - 0.45 * regression_penalty)) if has_music else None)

        # Only actual available odds enter the market; missing odds remain unknown, not invented.
        market_p = market.get(number)
        market_score = max(0.0, min(10.0, (market_p or 0.0) * field_size * 5.5)) if market_p is not None else None
        # Keep both compact and raw forms: _norm removes punctuation but not digits.
        shoe_raw = str(row.get("deferre", row.get("ferrure", "")) or "").upper()
        shoe_text = _norm(shoe_raw)
        is_d4 = any(tag in shoe_text for tag in ("D4", "QUATRE", "4PIEDS", "4P"))
        is_dp = any(tag in shoe_text for tag in ("DP", "POSTERIEURS"))
        is_da = any(tag in shoe_text for tag in ("DA", "ANTERIEURS"))
        shoe_bonus = 0.65 if is_d4 else (0.35 if is_dp or is_da else 0.0)
        driver = _norm(row.get("jockey", row.get("driver", "")))
        top_driver = any(name in driver for name in _TD)
        driver_bonus = 0.45 if top_driver else 0.0

        gains = gains_values[idx]
        gains_ratio = gains / max_gains if gains is not None and max_gains > 0 else 0.0

        # A raw race number is not a class measure; class is neutral unless explicit data exists.
        class_drop = _num(row.get("class_drop_score"))
        class_bonus = max(-0.5, min(0.5, class_drop or 0.0))
        weight = _num(row.get("handicap_poids", row.get("poids", row.get("poids_porte"))))
        draw = _num(row.get("place_corde", row.get("corde")))
        # Small, discipline-aware priors. They are deliberately bounded and
        # disabled when the race type is not explicitly known.
        discipline_bonus = 0.0
        handicap_bonus = 0.0
        if is_trot:
            if 12 <= number <= 18:
                discipline_bonus += 0.35
            if gains_ratio >= 0.75:
                discipline_bonus += 0.30
            elif gains_ratio >= 0.50:
                discipline_bonus += 0.15
        elif is_galop:
            if 1 <= number <= 9:
                discipline_bonus += 0.20
            if weight is not None:
                weights_in_race = [
                    _num(r.get("handicap_poids", r.get("poids", r.get("poids_porte"))))
                    for r in runners
                ]
                weights_in_race = [v for v in weights_in_race if v is not None]
                if len(weights_in_race) >= 2 and max(weights_in_race) > min(weights_in_race):
                    handicap_bonus = 0.35 * (max(weights_in_race) - weight) / (max(weights_in_race) - min(weights_in_race))
        speed_seconds = records[idx]
        speed_norm = 0.5
        if speed_seconds is not None and best_record is not None and worst_record is not None:
            speed_norm = 1.0 if best_record == worst_record else 1.0 - (speed_seconds - best_record) / (worst_record - best_record)
        speed_bonus = 0.45 * speed_norm if speed_seconds is not None else 0.0

        morning_odds = _get_odds(row, "coteMatin", "CoteMatin", "coteOuverture", "CoteOuverture", "coteOuvertureMatin")
        odds_move = 0.0
        if odds is not None and morning_odds is not None:
            odds_move = max(-1.0, min(1.0, (morning_odds - odds) / morning_odds))
        odds_move_bonus = 0.45 if odds_move >= 0.20 else (-0.35 if odds_move <= -0.20 else 0.0)

        # Data quality is a confidence descriptor, not a fabricated performance bonus.
        quality_parts = [odds is not None, len(music) >= 3, speed_seconds is not None,
                         age is not None, bool(row.get("jockey") or row.get("driver")),
                         bool(row.get("deferre") or row.get("ferrure"))]
        data_quality = sum(quality_parts) / len(quality_parts)

        # Missing inputs are excluded from the score, then the remaining weights
        # are renormalized. No synthetic market/form/driver values are introduced.
        components: list[tuple[float, float]] = []
        if form_score is not None: components.append((0.42, form_score))
        if market_score is not None: components.append((0.22, market_score))
        if consistency is not None: components.append((0.10, consistency * 10.0))
        if row.get("jockey") or row.get("driver"):
            components.append((0.06, 10.0 if top_driver else 5.0))
        if row.get("deferre") or row.get("ferrure"):
            components.append((0.05, 10.0 if is_d4 else (7.0 if is_dp or is_da else 5.0)))
        if speed_seconds is not None: components.append((0.05, speed_norm * 10.0))
        if odds is not None and morning_odds is not None:
            components.append((0.04, 10.0 if odds_move >= 0.20 else (0.0 if odds_move <= -0.20 else 5.0)))
        if class_drop is not None: components.append((0.03, max(0.0, min(10.0, 5.0 + class_bonus * 10.0))))
        if is_trot or is_galop: components.append((0.03, max(0.0, min(10.0, 5.0 + (discipline_bonus + handicap_bonus) * 2.0))))
        weight_sum = sum(w for w, _ in components)
        base_score = (sum(w * value for w, value in components) / weight_sum) if weight_sum else 5.0
        # Fault risk is penalized only when a usable music history exists.
        if dai is not None:
            base_score -= 1.9 * dai
        base_score = max(0.0, min(10.0, base_score))

        # Surprise score requires independent signals; high odds alone never create a bonus.
        surprise_signals = {
            "ferrure": bool(is_d4 or is_dp or is_da),
            "vitesse": speed_seconds is not None and speed_norm >= 0.75,
            "discipline": bool(music and music[0]["place"] is not None),
            "forme": t5f is not None and t5f >= 0.40,
            "driver": top_driver,
            "mouvement_marche": odds_move >= 0.20,
        }
        signal_count = sum(surprise_signals.values())
        is_longshot = odds is not None and odds >= 14.0
        surprise_score = min(10.0, signal_count * 1.35 + (1.0 if t5f is not None and t5f >= 0.4 else 0.0)) if is_longshot else 0.0
        outsider_profile = "Outsider qualifié" if is_longshot and signal_count >= 3 and (dai is None or dai <= 0.25) else ("Outsider à surveiller" if is_longshot and signal_count >= 2 else "Standard")
        longshot_bonus = 0.45 if outsider_profile == "Outsider qualifié" else 0.0
        score = max(0.0, min(10.0, base_score + longshot_bonus))

        preliminary.append({
            **row, "N": number, "Cote": odds, "Musique": row["Musique"],
            "Forme/10": round(form_score, 2) if form_score is not None else None,
            "Accélération forme": round(form_acceleration, 3) if form_acceleration is not None else None,
            "Meilleure forme récente": round(best_recent, 2) if best_recent is not None else None,
            "Marché/10": round(market_score, 2) if market_score is not None else None,
            "RisqueFaute%": int(round(dai * 100)) if dai is not None else None,
            "Consistency/10": round(consistency * 10, 2) if consistency is not None else None,
            "Top3 fréquence%": round(t3f * 100, 1) if t3f is not None else None,
            "Top5 fréquence%": round(t5f * 100, 1) if t5f is not None else None,
            "Surprise/10": round(surprise_score, 2), "Profil outsider": outsider_profile,
            "Confiance données/10": round(data_quality * 10, 2), "Score/10": round(score, 2),
            "_wf": weighted_form, "_t3f": t3f, "_t5f": t5f, "_cons": consistency,
            "_dai": dai, "_mkt_p": market_p,
            "_g_rat": (gains_ratio if gains is not None and max_gains > 0 else None),
            "_n_rat": None,
            "_d4": int(is_d4), "_unshod": int(is_d4 or is_dp or is_da),
            "_top_drv": (int(top_driver) if row.get("jockey") or row.get("driver") else None),
            "_age": age, "_f_size": field_size,
            "_speed_norm": speed_norm, "_odds_move": odds_move,
            "_data_quality": data_quality, "_discipline_bonus": discipline_bonus,
            "_handicap_bonus": handicap_bonus, "_weight": max(0.01, score) ** 2.0,
            "_market_odds": odds,
        })

    diagnostics = []
    ml_win = ml_top3 = ml_top5 = None
    feature_coverage = None
    # First use a compact PMU-native model built only from features calculated
    # by this engine. This avoids gating the live PMU model on unavailable ELO/
    # 90-day/Turf.bzh fields belonging to the separate 49-feature model.
    try:
        from pmu_compact_adapter import predict_compact
        compact_preds, compact_status, compact_coverage = predict_compact(preliminary)
        diagnostics.append(compact_status)
        if compact_preds is not None:
            ml_top3 = compact_preds["top3"]
            ml_top5 = compact_preds["top5"]
    except Exception as exc:
        diagnostics.append(f"Modèle PMU compact indisponible : {type(exc).__name__}: {exc}")

    # Optional external 49-feature CatBoost models remain a separate fallback.
    if ml_top3 is None or ml_top5 is None:
        try:
            from pmu_catboost_adapter import predict_catboost
            catboost_preds, catboost_status, feature_coverage = predict_catboost(runners)
            diagnostics.append(catboost_status)
            if catboost_preds is not None:
                ml_win = catboost_preds["win"]
                ml_top3 = catboost_preds["top3"]
                ml_top5 = catboost_preds["top5"]
        except Exception as exc:
            diagnostics.append(f"CatBoost 49 variables désactivé : {type(exc).__name__}: {exc}")

    # Backward-compatible legacy ensemble, only if neither modern model supplied predictions.
    if ml_top3 is None or ml_top5 is None:
        artifact, legacy_status = _load_compatible_model()
        diagnostics.append(legacy_status)
        if artifact is not None:
            try:
                features = pd.DataFrame({
                    "wf": [r["_wf"] for r in preliminary], "t5f": [r["_t5f"] for r in preliminary],
                    "t3f": [r["_t3f"] for r in preliminary], "cons": [r["_cons"] for r in preliminary],
                    "dai": [r["_dai"] for r in preliminary], "mkt_p": [r["_mkt_p"] for r in preliminary],
                    "g_rat": [r["_g_rat"] for r in preliminary], "n_rat": [r["_n_rat"] for r in preliminary],
                    "d4": [r["_d4"] for r in preliminary], "unshod": [r["_unshod"] for r in preliminary],
                    "top_drv": [r["_top_drv"] for r in preliminary], "age": [r["_age"] for r in preliminary],
                    "f_size": [r["_f_size"] for r in preliminary], "speed_norm": [r["_speed_norm"] for r in preliminary],
                    "odds_move": [r["_odds_move"] for r in preliminary], "data_quality": [r["_data_quality"] for r in preliminary],
                })[MODEL_FEATURES]
                preds = {}
                for target in ("win", "top3", "top5"):
                    ensemble = artifact["models"][target]
                    ps = []
                    for name, weight in (("lgb", 0.45), ("cat", 0.40), ("lr", 0.15)):
                        model = ensemble.get(name)
                        if model is not None:
                            ps.append((weight, model.predict_proba(features)[:, 1]))
                    if not ps: raise ValueError(f"aucun estimateur disponible pour {target}")
                    total_w = sum(w for w, _ in ps)
                    preds[target] = [sum(w * float(p[i]) for w, p in ps) / total_w for i in range(len(preliminary))]
                ml_win, ml_top3, ml_top5 = preds["win"], preds["top3"], preds["top5"]
                diagnostics.append("Ancien modèle ML compatible actif")
            except Exception as exc:
                diagnostics.append(f"Ancien ML désactivé : {type(exc).__name__}: {exc}")

    # Rules-based win weights; blend only with a compatible Win model.
    rule_weights = [r["_weight"] for r in preliminary]
    rule_total = sum(rule_weights) or 1.0
    rule_win = [w / rule_total for w in rule_weights]
    if ml_win is not None:
        raw_win = [0.55 * rule_win[i] + 0.45 * max(0.0, ml_win[i]) for i in range(len(preliminary))]
        win_probs = [p / sum(raw_win) for p in raw_win]
    else:
        win_probs = rule_win

    # Plackett-Luce exponential-race simulation (ranking without replacement).
    sims = max(500, int(n_sims))
    rng = random.Random(seed)
    win_counts = [0] * field_size
    top3_counts = [0] * field_size
    top4_counts = [0] * field_size
    top5_counts = [0] * field_size
    for _ in range(sims):
        order = sorted(range(field_size), key=lambda i: -math.log(max(1e-12, rng.random())) / max(1e-12, win_probs[i]))
        win_counts[order[0]] += 1
        for i in order[:3]:
            top3_counts[i] += 1
        for i in order[:4]:
            top4_counts[i] += 1
        for i in order[:5]:
            top5_counts[i] += 1
    sim_win = [100.0 * x / sims for x in win_counts]
    sim_top3 = [100.0 * x / sims for x in top3_counts]
    sim_top4 = [100.0 * x / sims for x in top4_counts]
    sim_top5 = [100.0 * x / sims for x in top5_counts]

    if ml_top3 is not None and ml_top5 is not None:
        # Blend per-horse outputs, then project to coherent race-wide totals and
        # enforce Win <= Top3 <= Top5 for every runner.
        win_pct = [100.0 * p for p in win_probs]
        top3_target = min(3, field_size) * 100.0
        top5_target = min(5, field_size) * 100.0
        raw_top3 = [0.55 * sim_top3[i] + 0.45 * 100.0 * ml_top3[i] for i in range(field_size)]
        top3_values = _project_bounded(raw_top3, top3_target, lower=win_pct)
        top4_values = _project_bounded(sim_top4, min(4, field_size) * 100.0, lower=top3_values)
        raw_top5 = [0.55 * sim_top5[i] + 0.45 * 100.0 * ml_top5[i] for i in range(field_size)]
        top5_values = _project_bounded(raw_top5, top5_target, lower=top4_values)
    else:
        top3_values, top4_values, top5_values = sim_top3, sim_top4, sim_top5

    output = []
    for i, row in enumerate(preliminary):
        output.append({
            "N": row["N"], "Cheval": row.get("nom", row.get("Cheval", f"Cheval {row['N']}")),
            "Cote": row["Cote"], "Musique": row["Musique"], "Forme/10": row["Forme/10"],
            "Accélération forme": row["Accélération forme"],
            "Meilleure forme récente": row["Meilleure forme récente"], "Marché/10": row["Marché/10"], "RisqueFaute%": row["RisqueFaute%"],
            "Consistency/10": row["Consistency/10"], "Top3 fréquence%": row["Top3 fréquence%"],
            "Top5 fréquence%": row["Top5 fréquence%"], "Surprise/10": row["Surprise/10"],
            "Profil outsider": row["Profil outsider"], "Confiance données/10": row["Confiance données/10"],
            "Win%": round((100.0 * win_probs[i]) if ml_win is not None else sim_win[i], 2), "Top3%": round(top3_values[i], 2),
            "Top4%": round(top4_values[i], 2), "Top5%": round(top5_values[i], 2), "Score/10": row["Score/10"],
            "Bonus discipline": round(row.get("_discipline_bonus", 0.0), 2),
            "Bonus poids handicap": round(row.get("_handicap_bonus", 0.0), 2),
            "Jockey": row.get("jockey", row.get("driver", "")),
            "Entraîneur": row.get("entraineur", row.get("trainer", "")),
            "Statut": row["_status"],
        })
    result = pd.DataFrame(output).sort_values(["Score/10", "Top5%", "N"], ascending=[False, False, True]).reset_index(drop=True)
    mean_quality = sum(r.get("_data_quality", 0) for r in preliminary) / max(1, len(preliminary))
    if mean_quality <= 0:
        diagnostics.append(f"Moteur hybride actif · {len(preliminary)} partants · aucune variable de performance exploitable : classement neutre, à ne pas interpréter comme une prédiction")
    else:
        diagnostics.append(f"Moteur hybride actif · {len(preliminary)} partants · complétude moyenne des 6 signaux suivis {mean_quality:.0%} · variables absentes ignorées")
    result.attrs["diagnostics"] = diagnostics
    result.attrs["race_date"] = race_date
    result.attrs["n_simulations"] = sims
    result.attrs["feature_coverage"] = feature_coverage
    result.attrs["probability_source"] = ("CatBoost WIN/TOP3/TOP5 entraîné + règles" if ml_win is not None else ("CatBoost PMU compact TOP3/TOP5 + simulation WIN" if ml_top3 is not None and ml_top5 is not None else ("Simulation neutre faute de données exploitables" if mean_quality <= 0 else "Simulation Plackett-Luce sur scores heuristiques")))
    return result


def generate_pmu_tickets(ranked, horses_per_ticket: int, ticket_count: int) -> list[dict[str, Any]]:
    """Optimize a ticket portfolio against simulated Top-N race scenarios.

    The model's Top-N values are treated as relative runner-inclusion signals,
    not calibrated probabilities. Greedy portfolio selection maximizes the
    expected best-ticket overlap across sampled race outcomes, encouraging
    strong contenders to appear together while retaining useful diversity.
    """
    hpt, count = int(horses_per_ticket), int(ticket_count)
    if hpt < 1 or count < 1 or ranked is None or len(ranked) < hpt:
        return []

    df = ranked.dropna(subset=["N", "Score/10"]).drop_duplicates(subset=["N"]).copy()
    df["N"] = pd.to_numeric(df["N"], errors="coerce")
    df = df.dropna(subset=["N"]).reset_index(drop=True)
    if len(df) < hpt:
        return []

    def value(row, key, default=0.0):
        parsed = _num(row.get(key))
        return float(default if parsed is None else parsed)

    df = df.sort_values(["Score/10"] + (["Top5%"] if "Top5%" in df.columns else []),
                        ascending=False, kind="stable").reset_index(drop=True)
    numbers = [int(x) for x in df["N"].tolist()]
    score_map = {int(r["N"]): max(0.01, value(r, "Score/10")) for _, r in df.iterrows()}
    target_col = {3: "Top3%", 4: "Top4%", 5: "Top5%"}.get(hpt, "Top5%")
    target_map = {
        int(r["N"]): max(0.0, value(r, target_col, value(r, "Top5%")))
        for _, r in df.iterrows()
    }
    win_map = {int(r["N"]): max(0.0, value(r, "Win%")) for _, r in df.iterrows()}
    odds_map = {int(r["N"]): _num(r.get("Cote")) for _, r in df.iterrows()}
    # Missing fault history is unknown, never a zero-risk horse.
    risk_map = {int(r["N"]): (_num(r.get("RisqueFaute%")) / 100.0
                               if _num(r.get("RisqueFaute%")) is not None else None)
                for _, r in df.iterrows()}

    utility = {
        n: (0.78 * target_map[n] / 100.0
            + 0.12 * score_map[n] / 10.0
            + 0.10 * win_map[n] / 100.0
            - 0.30 * (risk_map[n] if risk_map[n] is not None else 0.0))
        for n in numbers
    }
    candidates = list(itertools.combinations(numbers, hpt))
    if not candidates:
        return []

    # Sample plausible unordered Top-N outcomes without replacement, weighted
    # by the model's actual Top-N inclusion signals. A fixed seed makes runs
    # reproducible for the same field and predictions.
    weights = np.asarray([max(0.0, target_map[n]) for n in numbers], dtype=float)
    if not np.isfinite(weights).all() or weights.sum() <= 0:
        weights = np.asarray([max(0.001, utility[n]) for n in numbers], dtype=float)
    weights = weights / weights.sum()
    utility_weights = np.asarray([max(0.001, utility[n]) for n in numbers], dtype=float)
    utility_weights = utility_weights / utility_weights.sum()
    weights = 0.70 * weights + 0.30 * utility_weights
    weights = weights / weights.sum()
    seed = 20261207 + hpt * 101 + count * 17 + sum(numbers)
    rng = np.random.default_rng(seed)
    scenario_count = 1400
    scenarios = np.asarray([
        rng.choice(np.asarray(numbers), size=hpt, replace=False, p=weights)
        for _ in range(scenario_count)
    ], dtype=int)

    # Reward partial hits, with a strong premium for 4/5 and especially 5/5.
    hit_reward = np.asarray([(i / hpt) ** 4 for i in range(hpt + 1)], dtype=float)
    hit_matrix = np.empty((len(candidates), scenario_count), dtype=np.uint8)
    for i, combo in enumerate(candidates):
        hit_matrix[i] = np.isin(scenarios, combo).sum(axis=1)

    selected_indices: list[int] = []
    best_rewards = np.zeros(scenario_count, dtype=float)
    remaining = np.ones(len(candidates), dtype=bool)
    quality_tiebreak = np.asarray([
        np.mean([utility[n] for n in combo]) for combo in candidates
    ], dtype=float)
    qmax = float(quality_tiebreak.max()) if len(quality_tiebreak) else 1.0
    if qmax > 0:
        quality_tiebreak = quality_tiebreak / qmax

    selected_numbers: set[int] = set()
    max_overlap = max(1, hpt - 3) if count >= 5 else max(1, hpt - 2)
    for _ in range(min(count, len(candidates))):
        best_idx, best_gain = None, -1.0
        available = [int(i) for i in np.flatnonzero(remaining)
                     if all(len(set(candidates[int(i)]) & set(candidates[old])) <= max_overlap
                             for old in selected_indices)]
        if not available:
            available = [int(i) for i in np.flatnonzero(remaining)]
        for idx in available:
            candidate_rewards = hit_reward[hit_matrix[idx]]
            marginal_gain = float(np.maximum(best_rewards, candidate_rewards).mean() - best_rewards.mean())
            novelty = len(set(candidates[idx]) - selected_numbers)
            objective = marginal_gain + 0.15 * float(quality_tiebreak[idx]) + 0.015 * novelty
            if objective > best_gain:
                best_gain, best_idx = objective, int(idx)
        if best_idx is None:
            break
        selected_indices.append(best_idx)
        selected_numbers.update(candidates[best_idx])
        remaining[best_idx] = False
        best_rewards = np.maximum(best_rewards, hit_reward[hit_matrix[best_idx]])

    tickets = []
    for index, candidate_idx in enumerate(selected_indices, 1):
        combo = candidates[candidate_idx]
        combo = tuple(sorted(combo, key=lambda n: (-utility[n], -target_map[n], n)))
        tickets.append({
            "chevaux": list(combo),
            "score": round((sum(utility[n] for n in combo)
                             + 0.30 * sum(utility[a] * utility[b]
                                          for a, b in itertools.combinations(combo, 2))) * 100.0, 4),
            "objectif": f"Objectif Top{hpt}" if hpt in (3, 4, 5) else f"Objectif {hpt} chevaux",
            "signal_cible": round(sum(target_map[n] for n in combo), 2),
            "risque_faute_moyen": (round(100.0 * sum(risk_map[n] for n in combo if risk_map[n] is not None)
                                               / sum(risk_map[n] is not None for n in combo), 2)
                                   if any(risk_map[n] is not None for n in combo) else None),
            "risque_faute_partants_renseignes": sum(risk_map[n] is not None for n in combo),
            "type": "Couverture optimisée" if index == 1 else "Diversification optimisée",
            "favori_exclu": False,
            "portfolio_objective": "scénarios simulés Top-N; score non probabiliste; sans backtest historique",
            "simulation_count": scenario_count,
        })
    return tickets


def evaluate_metrics(actual_top5, predicted_top5, actual_top3=None, predicted_top3=None,
                     y_true=None, probabilities=None, actual_top4=None,
                     predicted_top4=None) -> dict[str, float | int | None]:
    """Evaluate Top3/Top4/Top5 recall and precision plus probability scores."""
    actual5, predicted5 = set(actual_top5 or []), set(predicted_top5 or [])
    result: dict[str, float | int | None] = {
        "Top5 Recall": len(actual5 & predicted5) / len(actual5) if actual5 else 0.0,
        "Top5 Hits": len(actual5 & predicted5),
        "Top5 Actual": len(actual5),
        "Top5 Precision": len(actual5 & predicted5) / len(predicted5) if predicted5 else 0.0,
    }
    if actual_top3 is not None and predicted_top3 is not None:
        a3, p3 = set(actual_top3), set(predicted_top3)
        result["Top3 Recall"] = len(a3 & p3) / len(a3) if a3 else 0.0
        result["Top3 Hits"] = len(a3 & p3)
        result["Top3 Precision"] = len(a3 & p3) / len(p3) if p3 else 0.0
    if actual_top4 is not None and predicted_top4 is not None:
        a4, p4 = set(actual_top4), set(predicted_top4)
        result["Top4 Recall"] = len(a4 & p4) / len(a4) if a4 else 0.0
        result["Top4 Hits"] = len(a4 & p4)
        result["Top4 Precision"] = len(a4 & p4) / len(p4) if p4 else 0.0
    if y_true is not None and probabilities is not None:
        labels = [int(v) for v in y_true]
        probs = [min(1.0 - 1e-12, max(1e-12, float(v))) for v in probabilities]
        if len(labels) != len(probs) or not labels:
            raise ValueError("y_true et probabilities doivent avoir la même longueur non nulle")
        result["Brier Score"] = sum((p - y) ** 2 for y, p in zip(labels, probs)) / len(labels)
        result["Log Loss"] = -sum(y * math.log(p) + (1 - y) * math.log(1 - p) for y, p in zip(labels, probs)) / len(labels)
    return result
