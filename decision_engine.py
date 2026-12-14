"""محرك اتخاذ القرار: يدمج توقعات API-Football مع نموذج بواسون لاختيار أفضل رهان."""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Dict, Optional, Tuple

import config

# قيم احتياطية للأهداف عند غياب بيانات آخر 5 مباريات
DEFAULT_HOME_FOR = 1.50
DEFAULT_HOME_AGAINST = 1.20
DEFAULT_AWAY_FOR = 1.10
DEFAULT_AWAY_AGAINST = 1.50


@dataclass
class Pick:
    """توصية نهائية لمباراة واحدة."""

    kickoff: str
    match_label: str
    competition: str
    pick_label: str        # 1 / 2 / 1X / X2 / +2.5 / -2.5 / GG
    confidence: float      # 0-1
    reason: str
    probability: float = 0.0  # الاحتمال الخام للسوق المختار قبل تعديلات الثقة
    stats: Dict[str, float] = field(default_factory=dict)
    probabilities: Dict[str, float] = field(default_factory=dict)


# ---------------------------------------------------------------------- #
# نموذج بواسون
# ---------------------------------------------------------------------- #


def _poisson_pmf(k: int, lam: float) -> float:
    return math.exp(-lam) * (lam ** k) / math.factorial(k)


def outcome_probabilities(lam_home: float, lam_away: float, max_goals: Optional[int] = None) -> Dict[str, float]:
    """يحسب احتمالات 1/X/2 والأهداف والـGG انطلاقاً من معدلات بواسون."""
    max_goals = max_goals or config.MAX_GOALS
    home_pmf = [_poisson_pmf(i, lam_home) for i in range(max_goals + 1)]
    away_pmf = [_poisson_pmf(j, lam_away) for j in range(max_goals + 1)]
    # Normalize the truncated distributions so the score matrix sums to 1.
    home_total, away_total = sum(home_pmf), sum(away_pmf)
    home_pmf = [p / home_total for p in home_pmf]
    away_pmf = [p / away_total for p in away_pmf]

    p_home = p_draw = p_away = 0.0
    p_over = p_btts = 0.0
    for i, ph in enumerate(home_pmf):
        for j, pa in enumerate(away_pmf):
            p = ph * pa
            if i > j:
                p_home += p
            elif i == j:
                p_draw += p
            else:
                p_away += p
            if i + j > 2.5:
                p_over += p
            if i >= 1 and j >= 1:
                p_btts += p

    return {
        "1": p_home,
        "X": p_draw,
        "2": p_away,
        "+2.5": p_over,
        "-2.5": 1.0 - p_over,
        "GG": p_btts,
        "NG": 1.0 - p_btts,
        "lambda_home": lam_home,
        "lambda_away": lam_away,
    }


# ---------------------------------------------------------------------- #
# استخراج بيانات API-Football
# ---------------------------------------------------------------------- #


def _pct(value: Any, default: float = 0.0) -> float:
    """يحوّل '45%' أو 45 أو 0.45 إلى احتمال بين 0 و1."""
    if value is None:
        return default
    if isinstance(value, str):
        v_str = value.strip().replace("%", "").replace(",", ".")
        try:
            v = float(v_str)
        except ValueError:
            return default
    else:
        try:
            v = float(value)
        except (TypeError, ValueError):
            return default
    if v > 1.0:
        v /= 100.0
    return max(0.0, min(1.0, v))


def _avg_node(node: Any) -> Optional[float]:
    """يستخرج المعدل من بنية {'total':.., 'average':..}."""
    if not isinstance(node, dict):
        return None
    avg = node.get("average")
    if avg is not None:
        try:
            return float(avg)
        except (TypeError, ValueError):
            pass
    total = node.get("total")
    try:
        if total is not None and node.get("played"):
            return float(total) / float(node["played"])
    except (TypeError, ValueError, ZeroDivisionError):
        pass
    return None


def _played(team_block: Dict[str, Any]) -> int:
    """عدد مباريات آخر 5 المتوفرة فعلياً لفريق."""
    l5 = (team_block or {}).get("last_5") or {}
    try:
        return int(l5.get("played") or 0)
    except (TypeError, ValueError):
        return 0


def _node_total(node: Any) -> float:
    if isinstance(node, dict):
        try:
            return float(node.get("total") or 0)
        except (TypeError, ValueError):
            return 0.0
    return 0.0


def _last5(team_block: Dict[str, Any]) -> Tuple[Optional[float], Optional[float], str]:
    """يعيد (متوسط الأهداف المسجلة، المستقبلة، سلسلة الفورم). None إذا لا توجد بيانات."""
    l5 = (team_block or {}).get("last_5") or {}
    played = _played(team_block)
    form = "".join(c for c in str(l5.get("form") or "").upper() if c in "WDL")
    if played <= 0:
        return None, None, ""  # لا توجد بيانات كافية (تجنّب ثقة زائفة)
    goals = l5.get("goals") or {}
    gf = _avg_node(goals.get("for"))
    ga = _avg_node(goals.get("against"))
    if gf is None:
        gf = _node_total(goals.get("for")) / played
    if ga is None:
        ga = _node_total(goals.get("against")) / played
    return gf, ga, form


def _api_1x2(prediction: Dict[str, Any]) -> Optional[Dict[str, float]]:
    """احتمالات 1X2 التي يعطيها /predictions (predictions.percent)."""
    pct = ((prediction or {}).get("predictions") or {}).get("percent") or {}
    h, d, a = _pct(pct.get("home")), _pct(pct.get("draw")), _pct(pct.get("away"))
    total = h + d + a
    if total <= 0:
        return None
    return {"1": h / total, "X": d / total, "2": a / total}


def expected_goals(prediction: Dict[str, Any]) -> Tuple[float, float]:
    """يحسب معدل الأهداف المتوقع لكل فريق (lambda) من بيانات آخر 5 مباريات."""
    teams = (prediction or {}).get("teams") or {}
    h_gf, h_ga, _ = _last5(teams.get("home"))
    a_gf, a_ga, _ = _last5(teams.get("away"))

    h_gf = h_gf if h_gf is not None else DEFAULT_HOME_FOR
    a_ga = a_ga if a_ga is not None else DEFAULT_AWAY_AGAINST
    a_gf = a_gf if a_gf is not None else DEFAULT_AWAY_FOR
    h_ga = h_ga if h_ga is not None else DEFAULT_HOME_AGAINST

    lam_home = ((h_gf + a_ga) / 2.0) * config.HOME_ADVANTAGE
    lam_away = ((a_gf + h_ga) / 2.0) / config.HOME_ADVANTAGE

    clamp = lambda x: max(0.2, min(4.0, x))  # noqa: E731
    return clamp(lam_home), clamp(lam_away)


def _form_points(form_str: str) -> int:
    return sum(3 if c == "W" else 1 if c == "D" else 0 for c in form_str.upper())


def _unbeaten(form_str: str) -> int:
    n = 0
    for c in form_str.upper():
        if c == "L":
            break
        n += 1
    return n


def _form_bonus(form_points: int, has_form: bool = True) -> float:
    """تعديل بسيط على الثقة حسب الفورم (من -3% إلى +3%). لا أثر إذا غاب الفورم."""
    if not has_form:
        return 0.0
    return (form_points / 15.0 - 0.5) * 0.06


def _agreement_bonus(prediction: Dict[str, Any], pick_label: str, home_id: Any, away_id: Any) -> float:
    """مكافأة صغيرة عندما يتوافق اختيارنا مع نصيحة الذكاء الاصطناعي في /predictions."""
    pred = (prediction or {}).get("predictions") or {}
    winner = pred.get("winner") or {}
    wid = winner.get("id")
    win_or_draw = bool(pred.get("win_or_draw"))
    under_over = str(pred.get("under_over") or "")

    bonus = 0.0
    if pick_label in ("1", "1X") and wid == home_id:
        bonus += 0.03
    if pick_label in ("2", "X2") and wid == away_id:
        bonus += 0.03
    if pick_label in ("1X", "X2") and win_or_draw:
        bonus += 0.02
    if pick_label == "+2.5" and under_over.startswith("+"):
        bonus += 0.02
    if pick_label == "-2.5" and under_over.startswith("-"):
        bonus += 0.02
    return bonus


# ---------------------------------------------------------------------- #
# التحليل واختيار الرهان
# ---------------------------------------------------------------------- #


def _goals_reason(pick_label: str, expected_total: float, p_over: float, p_gg: float) -> str:
    if pick_label == "+2.5":
        return f"معدل أهداف مرتفع: المتوقع {expected_total:.2f} هدف ({p_over:.0%} فوق 2.5)"
    if pick_label == "-2.5":
        return f"مباراة مغلقة: المتوقع {expected_total:.2f} هدف فقط ({1 - p_over:.0%} تحت 2.5)"
    return f"هجوم الطرفين فعّال: {p_gg:.0%} أن يسجّل الفريقان (GG)"


def analyze(fixture: Dict[str, Any], prediction: Dict[str, Any]) -> Optional[Pick]:
    """يحلّل مباراة (بيانات المباراة + توقعات API) ويعيد أفضل توصية."""
    home = (fixture.get("teams") or {}).get("home") or {}
    away = (fixture.get("teams") or {}).get("away") or {}
    home_id, away_id = home.get("id"), away.get("id")
    home_name = home.get("name") or "الفريق الأول"
    away_name = away.get("name") or "الفريق الثاني"
    if not home_id or not away_id:
        return None

    # --- التحقق من كفاية البيانات (تجنّب ثقة زائفة) --- #
    teams = (prediction or {}).get("teams") or {}
    home_played = _played(teams.get("home"))
    away_played = _played(teams.get("away"))
    if home_played <= 0 and away_played <= 0:
        return None  # لا توجد بيانات موثوقة لكلا الفريقين
    data_penalty = -0.04 if min(home_played, away_played) < 3 else 0.0

    # --- دمج احتمالات API (1X2) مع نموذج بواسون --- #
    lam_home, lam_away = expected_goals(prediction)
    pos = outcome_probabilities(lam_home, lam_away)
    api = _api_1x2(prediction)

    if api:
        w = max(0.0, min(1.0, config.API_WEIGHT))
        p1 = w * api["1"] + (1 - w) * pos["1"]
        px = w * api["X"] + (1 - w) * pos["X"]
        p2 = w * api["2"] + (1 - w) * pos["2"]
        total = p1 + px + p2 or 1.0
        p1, px, p2 = p1 / total, px / total, p2 / total
    else:
        p1, px, p2 = pos["1"], pos["X"], pos["2"]

    p_over, p_under, p_gg = pos["+2.5"], pos["-2.5"], pos["GG"]
    expected_total = lam_home + lam_away

    # --- تحديد المرشح الأقوى للفوز --- #
    if p1 >= p2:
        fav_side, fav_p = "1", p1
        fav_name, dog_name = home_name, away_name
        fav_form = _last5(teams.get("home"))[2]
    else:
        fav_side, fav_p = "2", p2
        fav_name, dog_name = away_name, home_name
        fav_form = _last5(teams.get("away"))[2]

    has_form = bool(fav_form)
    form_bonus = _form_bonus(_form_points(fav_form), has_form)

    # --- أفضل خيار في سوق الأهداف --- #
    goals_options = [("+2.5", p_over), ("-2.5", p_under), ("GG", p_gg)]
    goals_pick, goals_conf = max(goals_options, key=lambda o: o[1])

    # --- شجرة القرار --- #
    if fav_p >= 0.65:
        pick_label = fav_side
        selected_probability = fav_p
        confidence = fav_p + form_bonus
        form_txt = f"، آخر 5: {fav_form}" if has_form else ""
        reason = f"{fav_name} مرشح قوي ({fav_p:.0%}) أمام {dog_name}{form_txt}"
    elif fav_p >= 0.50:
        pick_label = "1X" if fav_side == "1" else "X2"
        selected_probability = fav_p + px
        confidence = selected_probability + form_bonus
        if has_form:
            reason = (
                f"{fav_name} أفضل لكن التعادل وارد ({px:.0%})؛ "
                f"بلا خسارة في {_unbeaten(fav_form)} من آخر 5 ({fav_form})"
            )
        else:
            reason = f"{fav_name} أفضل لكن التعادل وارد ({px:.0%})؛ الفرصة المزدوجة أأمن من الفوز المباشر"
    else:
        pick_label = goals_pick
        selected_probability = goals_conf
        confidence = goals_conf
        reason = _goals_reason(pick_label, expected_total, p_over, p_gg)

    # --- استثناء: سوق الأهداف أضمن بفارق واضح --- #
    if pick_label in ("1", "2", "1X", "X2") and goals_conf >= confidence + 0.05:
        pick_label = goals_pick
        selected_probability = goals_conf
        confidence = goals_conf
        reason = _goals_reason(pick_label, expected_total, p_over, p_gg)

    # --- مكافأة توافق النصيحة + خصم نقص البيانات --- #
    confidence += _agreement_bonus(prediction, pick_label, home_id, away_id)
    confidence += data_penalty
    confidence = max(0.0, min(0.92, confidence))

    return Pick(
        kickoff=(fixture.get("fixture") or {}).get("date", ""),
        match_label=f"{home_name} - {away_name}",
        competition=(fixture.get("league") or {}).get("name", ""),
        pick_label=pick_label,
        confidence=confidence,
        reason=reason,
        probability=max(0.0, min(1.0, selected_probability)),
        stats={"avg_goals": round(expected_total, 3), "lambda_home": round(lam_home, 3), "lambda_away": round(lam_away, 3), "btts_prob": round(p_gg * 100, 1)},
        probabilities={"1": round(p1, 5), "X": round(px, 5), "2": round(p2, 5), "+2.5": round(p_over, 5), "-2.5": round(p_under, 5), "GG": round(p_gg, 5)},
    )
