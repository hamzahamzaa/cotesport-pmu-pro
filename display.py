"""عرض النتائج في الطرفية: جدول واضح بأربعة أعمدة مع دعم العربية (RTL)."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import List

from tabulate import tabulate

from decision_engine import Pick

# إعادة تشكيل الحروف العربية لعرضها بشكل صحيح في الطرفية (اختياري)
try:
    import arabic_reshaper
    from bidi.algorithm import get_display

    def _ar(text: str) -> str:
        return get_display(arabic_reshaper.reshape(text))

except Exception:  # pragma: no cover - في حال عدم تثبيت المكتبات
    def _ar(text: str) -> str:
        return text


def _format_kickoff(utc_date: str) -> str:
    """يحوّل تاريخ UTC إلى التوقيت المحلي بصيغة HH:MM."""
    if not utc_date:
        return "--:--"
    try:
        dt = datetime.fromisoformat(utc_date.replace("Z", "+00:00")).astimezone()
    except ValueError:
        return "--:--"
    return dt.strftime("%H:%M")


def render_picks(picks: List[Pick], min_confidence: float) -> str:
    """يبني الجدول النهائي (4 أعمدة)."""
    lines: List[str] = []
    header = _ar("توصيات اليوم — رتّبت من الأكثر أماناً إلى الأقل")
    lines.append("=" * 78)
    lines.append(f"  {header}")
    lines.append("=" * 78)

    if not picks:
        lines.append(_ar("لا توجد مباريات تتجاوز نسبة الثقة المطلوبة اليوم."))
        return "\n".join(lines)

    rows = []
    for p in picks:
        match_cell = f"{p.match_label} - {_format_kickoff(p.kickoff)}"
        if p.competition:
            match_cell = f"[{p.competition}] {match_cell}"
        rows.append(
            [
                _ar(match_cell),
                _ar(p.pick_label),
                f"{p.confidence * 100:.0f}%",
                _ar(p.reason),
            ]
        )

    table = tabulate(
        rows,
        headers=[
            _ar("المباراة والتوقيت"),
            _ar("شنو تلعب"),
            _ar("نسبة الثقة"),
            _ar("السبب باختصار"),
        ],
        tablefmt="fancy_grid",
    )
    lines.append(table)
    lines.append("")
    lines.append(_ar(f"عدد التوصيات: {len(picks)}  |  الحد الأدنى للثقة: {min_confidence * 100:.0f}%"))
    return "\n".join(lines)
