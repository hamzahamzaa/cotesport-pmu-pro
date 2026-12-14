
"""Accès aux données hippiques PMU via l'API publique.
Aucune clé API n'est requise.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List
import requests
from dotenv import load_dotenv

load_dotenv()


_BASES = (
    "https://online.turfinfo.api.pmu.fr/rest/client/61",
    "https://online.turfinfo.api.pmu.fr/rest/client/1",
    "https://offline.turfinfo.api.pmu.fr/rest/client/7",
)

_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36",
    "Accept": "application/json, text/plain, */*",
    "Origin": "https://www.pmu.fr",
    "Referer": "https://www.pmu.fr/",
}

_SESSION = requests.Session()
_SESSION.headers.update(_HEADERS)


class PMUApiError(RuntimeError):
    """Erreur de disponibilité ou de format de l'API PMU."""


def _first(data: Any, *keys: str, default=None):
    """Récupère la première valeur disponible."""
    if isinstance(data, dict):
        for key in keys:
            value = data.get(key)
            if value is not None and value != "":
                return value

    elif isinstance(data, (str, int, float)):
        return data

    return default


def _get_json(paths: List[str]) -> Dict[str, Any]:
    """Essaie plusieurs endpoints et plusieurs serveurs PMU."""
    errors = []

    for base in _BASES:
        for path in paths:
            url = f"{base}/{path.lstrip('/')}"

            try:
                response = _SESSION.get(url, timeout=15)
                response.raise_for_status()

                payload = response.json()

                if isinstance(payload, dict):
                    return payload

                if isinstance(payload, list):
                    return {"participants": payload}

                errors.append(f"{url}: format JSON inattendu")

            except (requests.RequestException, ValueError) as exc:
                errors.append(f"{url}: {exc}")

    detail = "\n".join(errors[-5:])
    raise PMUApiError(
        "Impossible de récupérer les données PMU.\n" + detail
    )


def _course_rows(payload: Dict[str, Any]) -> List[Dict[str, Any]]:
    programme = payload.get("programme") or payload

    if not isinstance(programme, dict):
        return []

    reunions = programme.get("reunions") or payload.get("reunions") or []
    rows = []

    for reunion in reunions:
        if not isinstance(reunion, dict):
            continue

        r_num = _first(reunion, "numOfficiel", "numReunion", "numero")
        hippo_obj = reunion.get("hippodrome") or {}

        hippo = _first(
            hippo_obj,
            "libelleCourt",
            "libelleLong",
            "nom",
            default="Hippodrome inconnu",
        )

        for course in reunion.get("courses") or []:
            if not isinstance(course, dict):
                continue

            c_num = _first(course, "numOrdre", "numCourse", "numero")

            if r_num is None or c_num is None:
                continue

            count = _first(
                course,
                "nombreDeclaresPartants",
                "nombrePartants",
                "nbPartants",
                default=0,
            )

            try:
                count = int(count or 0)
            except (TypeError, ValueError):
                count = 0

            ts = _first(course, "heureDepart", "heureDepartTheorique")

            try:
                if isinstance(ts, str) and ":" in ts:
                    kickoff = ts[:5]
                elif ts:
                    kickoff = datetime.fromtimestamp(
                        float(ts) / 1000
                    ).strftime("%H:%M")
                else:
                    kickoff = "--:--"
            except (TypeError, ValueError, OSError):
                kickoff = "--:--"

            label = _first(
                course,
                "libelle",
                "nom",
                "prix",
                default=f"Course {c_num}",
            )

            discipline = _first(
                course,
                "discipline",
                "specialite",
                default="",
            )

            paris = course.get("paris") or []
            is_quinte = any(
                isinstance(item, dict)
                and str(item.get("typePari", "")).upper() == "QUINTE_PLUS"
                for item in paris
            )

            rows.append({
                "label": (
                    f"[{kickoff}] R{r_num}C{c_num} — "
                    f"{hippo} — {label} ({count} partants)"
                ),
                "r": int(r_num),
                "c": int(c_num),
                "d": None,
                "partants": count,
                "is_quinte": is_quinte,
                "kickoff": kickoff,
                "hippodrome": hippo,
                "course": str(label),
                "discipline": str(discipline),
                "distance": _first(course, "distance", "distanceCourse"),
                "allocation": _first(course, "allocation", "montantPrix", "prix"),
            })

    return sorted(
        rows,
        key=lambda item: (
            item["kickoff"],
            item["r"],
            item["c"],
        ),
    )


def get_default_race_index(races: List[Dict[str, Any]]) -> int:
    """Index de la première course explicitement marquée QUINTE+.

    Si aucune course ne porte le marqueur officiel, retourne la première course
    sans inventer un Quinté+ à partir du nombre de partants.
    """
    for index, race in enumerate(races or []):
        if isinstance(race, dict) and race.get("is_quinte") is True:
            return index
    return 0


def get_pmu_races(date_obj: datetime) -> List[Dict[str, Any]]:
    """Retourne les courses d'une journée."""
    d_str = date_obj.strftime("%d%m%Y")

    payload = _get_json([
        f"programme/{d_str}",
    ])

    races = _course_rows(payload)

    for race in races:
        race["d"] = d_str

    return races


def _extract_participants(payload: Dict[str, Any]) -> List[Dict[str, Any]]:
    raw = (
        payload.get("participants")
        or payload.get("partants")
        or payload.get("chevaux")
        or []
    )

    if not raw and isinstance(payload.get("course"), dict):
        course = payload["course"]
        raw = course.get("participants") or course.get("partants") or []

    result = []

    for item in raw:
        if not isinstance(item, dict):
            continue

        number = _first(
            item,
            "numPmu",
            "numero",
            "num",
            "numeroCheval",
        )

        if number is None:
            continue

        try:
            number = int(number)
        except (TypeError, ValueError):
            continue

        direct = item.get("dernierRapportDirect") or {}
        reference = item.get("dernierRapportReference") or {}

        cote = _first(
            direct,
            "rapport",
            "rapportProbable",
            default=None,
        )

        if isinstance(cote, dict):
            cote = _first(cote, "valeur", "rapport", "montant")

        if cote is None:
            cote = _first(
                reference,
                "rapport",
                "rapportProbable",
                default=None,
            )

        if isinstance(cote, dict):
            cote = _first(cote, "valeur", "rapport", "montant")

        try:
            cote = float(cote) if cote not in (None, "") else None
        except (TypeError, ValueError):
            cote = None

        jockey = _first(
            item.get("driver") or item.get("jockey"),
            "nom",
            "libelle",
            default=_first(item, "nomJockey", default=""),
        )

        entraineur = _first(
            item.get("entraineur"),
            "nom",
            "libelle",
            default=_first(item, "nomEntraineur", default=""),
        )

        horse = {
            # Preserve the complete public PMU participant payload: newer PMU
            # fields can feed the feature adapter without being discarded here.
            **item,
            "N": number,
            "nom": _first(
                item,
                "nom",
                "nomCheval",
                "libelle",
                default=f"Cheval {number}",
            ),
            "musique": _first(
                item,
                "musique",
                "musiqueCheval",
                default="",
            ),
            "Cote": cote,
            "jockey": jockey,
            "entraineur": entraineur,
            "place_corde": _first(item, "placeCorde", "corde"),
            "handicap_valeur": _first(
                item,
                "handicapValeur",
                "valeurHandicap",
            ),
            "handicap_poids": _first(
                item,
                "handicapPoids",
                "poids",
            ),
            "gains": _first(item, "gainsCarriere", "gains"),
            "statut": _first(
                item,
                "statut",
                "statutParticipant",
                default="PARTANT",
            ),
            # Keep verified pre-race participant attributes when PMU supplies them.
            "age": _first(item, "age", "ageCheval"),
            "sexe": _first(item, "sexe", "sexeCheval"),
            "ferrure": _first(item, "ferrure", "deferre"),
            "idjockey": _first(item, "idJockey", "idjockey"),
            "identraineur": _first(item, "idEntraineur", "identraineur"),
            "breeder": _first(item, "eleveur", "nomEleveur"),
            "proprietaire": _first(item.get("proprietaire") or item.get("owner"), "nom", "libelle", default=_first(item, "nomProprietaire", "proprietaire")),
            "nombre_victoire": _first(item, "nombreVictoires", "nombre_victoire"),
            "nombre_place": _first(item, "nombrePlaces", "nombre_place"),
            "Courses_courues": _first(item, "nombreCourses", "coursesCourues"),
            "repos": _first(item, "joursRepos", "repos"),
            "record": _first(item, "reductionKilometrique", "record"),
            "Taux_Victoire": _first(item, "Taux_Victoire", "tauxVictoire"),
            "Taux_Place": _first(item, "Taux_Place", "tauxPlace"),
            "ELO_Cheval": _first(item, "ELO_Cheval", "eloCheval"),
            "ELO_Jockey": _first(item, "ELO_Jockey", "eloJockey"),
            "ELO_Entraineur": _first(item, "ELO_Entraineur", "eloEntraineur"),
            "ELO_Proprio": _first(item, "ELO_Proprio", "eloProprietaire"),
            "ELO_Eleveur": _first(item, "ELO_Eleveur", "eloEleveur"),
            "Repos": _first(item, "Repos", "joursRepos", "repos"),
            "Moy_Alloc": _first(item, "Moy_Alloc", "moyenneAllocation"),
            "delta_poids": _first(item, "delta_poids", "deltaPoids"),
            "delta_valeur": _first(item, "delta_valeur", "deltaValeur"),
            "poids_prec": _first(item, "poids_prec", "poidsPrecedent"),
            "valeur_prec": _first(item, "valeur_prec", "valeurPrecedente"),
            "Classe_Groupe": _first(item, "Classe_Groupe", "classeGroupe", "groupe"),
        }

        result.append(horse)

    return sorted(result, key=lambda item: item["N"])


def get_race_participants(
    d_str: str,
    r_num: int,
    c_num: int,
) -> List[Dict[str, Any]]:
    """Récupère les partants d'une course."""

    paths = [
        f"programme/{d_str}/R{r_num}/C{c_num}/participants",
        f"programme/{d_str}/R{r_num}/C{c_num}",
    ]

    payload = _get_json(paths)
    participants = _extract_participants(payload)

    if not participants:
        raise PMUApiError(
            "L'API a répondu, mais aucun partant n'a été trouvé."
        )

    return participants


def get_race_odds(
    d_str: str,
    r_num: int,
    c_num: int,
) -> Dict[int, float]:
    """Renvoie uniquement les cotes connues."""
    try:
        return {
            p["N"]: p["Cote"]
            for p in get_race_participants(d_str, r_num, c_num)
            if p.get("Cote") is not None
        }
    except PMUApiError:
        return {}


def enrich_with_turfbzh(
    participants: List[Dict[str, Any]],
    d_str: str,
    r_num: int,
    c_num: int,
    hippodrome: str | None = None,
    api_key: str | None = None,
) -> tuple[List[Dict[str, Any]], str]:
    """Optionally enrich PMU runners with licensed Turf.bzh pre-race indicators.

    PMU remains the primary source. External values only fill missing fields;
    they never overwrite a value already supplied by PMU. Without a key the
    free PMU workflow is unchanged.
    """
    import os
    from datetime import datetime as _datetime

    key = (api_key or os.getenv("TURFBZH_API_KEY") or "").strip()
    if not key:
        return participants, "Turf.bzh non configuré (clé API absente)"
    try:
        iso_date = _datetime.strptime(str(d_str), "%d%m%Y").strftime("%Y-%m-%d")
    except ValueError:
        return participants, "Turf.bzh ignoré : format de date PMU invalide"

    code = f"R{int(r_num)}C{int(c_num)}"
    url = f"https://www.turf.bzh/api/v1/courses/{iso_date}/{code}"
    try:
        response = _SESSION.get(
            url, headers={"Authorization": f"Bearer {key}"},
            params={"hippodrome": hippodrome} if hippodrome else None, timeout=18,
        )
        if response.status_code in (401, 403):
            return participants, "Turf.bzh : clé/licence/abonnement non autorisé"
        response.raise_for_status()
        payload = response.json()
        data = payload.get("data", payload) if isinstance(payload, dict) else {}
        external = data.get("partants", []) if isinstance(data, dict) else []
        if not isinstance(external, list) or not external:
            return participants, "Turf.bzh : aucun indicateur reçu pour cette course"

        by_number = {}
        for item in external:
            if not isinstance(item, dict):
                continue
            number = _first(item, "num", "numero", "N", "numPmu")
            try:
                by_number[int(number)] = item
            except (TypeError, ValueError):
                continue

        merged = []
        filled = 0
        for runner in participants:
            row = dict(runner)
            ext = by_number.get(int(row.get("N", -1)), {})
            for name, value in ext.items():
                if name in {"num", "numero", "N", "cheval", "name", "nom", "Cote", "cote"}:
                    continue
                current = row.get(name)
                if current is None or current == "" or current == []:
                    row[name] = value
                    filled += 1
            if ext:
                row["_turfbzh_enriched"] = True
            merged.append(row)
        matched = sum(1 for r in merged if r.get("_turfbzh_enriched"))
        return merged, f"Turf.bzh : {matched}/{len(participants)} chevaux enrichis ({filled} champs ajoutés)"
    except (requests.RequestException, ValueError, TypeError) as exc:
        return participants, f"Turf.bzh indisponible : {type(exc).__name__}"
