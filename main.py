"""نقطة التشغيل: يجلب مباريات اليوم من API-Football ويطبع أفضل التوصيات.

الاستعمال:
    python main.py                    # مباريات اليوم
    python main.py --date 2026-11-15  # تاريخ محدد
    python main.py --min 0.75         # رفع عتبة الثقة
    python main.py --max 6            # تحديد عدد التوصيات
"""
from __future__ import annotations

import argparse
import sys
from datetime import datetime
from typing import Any, Dict, List

import config
from api_client import ApiError, ApiFootballClient
from decision_engine import Pick, analyze
from display import render_picks


def _log(msg: str) -> None:
    print(msg, file=sys.stderr, flush=True)


def _remaining_quota(status: Dict[str, Any]) -> int:
    """يستخرج عدد الطلبات المتبقية اليوم من /status."""
    req = (((status or {}).get("response") or {}).get("requests")) or {}
    try:
        limit = int(req.get("limit_day", config.DAILY_REQUEST_LIMIT))
        used = int(req.get("current", 0))
        return max(0, limit - used)
    except (TypeError, ValueError):
        return config.DAILY_REQUEST_LIMIT


def _select_fixtures(ns_fixtures: List[Dict[str, Any]], limit: int) -> List[Dict[str, Any]]:
    """يفلتر مباريات اليوم للاحتفاظ بالدوريات المهمة أولاً، ثم يكمل من الباقي عند الحاجة."""
    order = {lid: i for i, lid in enumerate(config.PRIORITY_LEAGUES)}

    def league_id(f: Dict[str, Any]) -> Any:
        return (f.get("league") or {}).get("id")

    priority = [f for f in ns_fixtures if league_id(f) in order]
    priority.sort(key=lambda f: (order.get(league_id(f), 999), (f.get("fixture") or {}).get("date", "")))

    if len(priority) >= limit:
        return priority[:limit]

    # Fallback: أكمل العدد من باقي مباريات اليوم (مرتّبة حسب وقت البداية)
    priority_ids = {id(f) for f in priority}
    rest = [f for f in ns_fixtures if id(f) not in priority_ids]
    rest.sort(key=lambda f: (f.get("fixture") or {}).get("date", ""))
    extra = limit - len(priority)
    if extra > 0:
        _log(
            f"• دوريات الأولوية: {len(priority)} مباراة فقط؛ "
            f"إكمال العدد بـ {min(extra, len(rest))} مباراة من باقي مباريات اليوم."
        )
    return (priority + rest)[:limit]


def collect_picks(date_str: str) -> List[Pick]:
    """يجمع كل التوصيات الممكنة للتاريخ المطلوب (قبل الفلترة النهائية)."""
    client = ApiFootballClient()

    # --- حالة الحساب (طلب واحد) لتحديد الرصيد المتاح --- #
    remaining: int | None = None
    try:
        status = client.status()
        remaining = _remaining_quota(status)
        plan = (((status.get("response") or {}).get("subscription")) or {}).get("plan", "Free")
        _log(f"• الحساب: خطة {plan} — الطلبات المتبقية اليوم: {remaining}")
    except ApiError as exc:
        _log(f"• تعذّر قراءة حالة الحساب: {exc}")

    # --- مباريات اليوم (طلب واحد) --- #
    _log(f"• جلب مباريات {date_str} ...")
    ns = client.matches_not_started(date_str)
    _log(f"• مباريات لم تبدأ بعد (NS): {len(ns)}")
    if not ns:
        return []

    # --- الفلترة على أهم الدوريات + احترام الميزانية --- #
    budget = config.MAX_ANALYZE
    if remaining is not None:
        budget = min(budget, max(0, remaining - 1))  # هامش أمان بطلب واحد
    selected = _select_fixtures(ns, budget)
    if not selected:
        _log("• لا يوجد رصيد كافٍ من الطلبات لتحليل المباريات.")
        return []

    _log(f"• تحليل {len(selected)} مباراة عبر /predictions ...")

    picks: List[Pick] = []
    for f in selected:
        fid = (f.get("fixture") or {}).get("id")
        if not fid:
            continue
        try:
            prediction = client.predictions(fid)
        except ApiError as exc:
            _log(f"  ! تعذّر جلب توقّع المباراة {fid}: {exc}")
            continue
        if not prediction:
            continue
        pick = analyze(f, prediction)
        if pick:
            picks.append(pick)

    _log(f"• انتهى التحليل — طلبات مستهلكة في هذه الجلسة: {client.used_requests}")
    picks.sort(key=lambda p: p.confidence, reverse=True)
    return picks


def main() -> int:
    parser = argparse.ArgumentParser(description="Mas\u00e9liseur de paris football quotidiens (API-Football)")
    parser.add_argument("--date", default=datetime.now().strftime("%Y-%m-%d"),
                        help="date au format YYYY-MM-DD (par d'aujourd'hui)")
    parser.add_argument("--min", type=float, default=config.MIN_CONFIDENCE,
                        help=f"limite minimale de confiance (par d\u00e9faut {config.MIN_CONFIDENCE})")
    parser.add_argument("--max", type=int, default=config.MAX_MATCHES,
                        help=f"nombre maximum de recommandations (par d\u00e9faut {config.MAX_MATCHES})")
    parser.add_argument("--book", action="store_true",
                        help="g\u00e9n\u00e9rer un code de pari Cotesport (MDJS)")
    parser.add_argument("--stake", type=float, default=5.0,
                        help="montant en DH \u00e0 parier (par d\u00e9faut 5.0)")
    parser.add_argument("--picks", type=str,
                        help="num\u00e9ros des matchs \u00e0 reserver (ex: '1,2,3' pour les 1ers, 2nds et 3es matchs de la liste)")
    args = parser.parse_args()

    try:
        all_picks = collect_picks(args.date)
    except ApiError as exc:
        _log(f"\u2717 Erreur: {exc}")
        return 1

    threshold = args.min
    picks = [p for p in all_picks if p.confidence >= threshold][:args.max]

    # Si aucun choix ne d\u00e9passe l'\u00e9liminateur, montrer les meilleurs disponibles
    if not picks and all_picks:
        threshold = 0.60
        picks = [p for p in all_picks if p.confidence >= threshold][:args.max]
        if picks:
            _log(f"\u25b6 Aucune recommandation \u00e9gale ou sup\u00e9rieure \u00e0 {args.min:.0%} ; rduit l'\u00e9liminateur \u00e0 {threshold:.0%} pour afficher les meilleurs disponibles.")

    print(render_picks(picks, threshold))

    # Si --book est sp\u00e9cifi\u00e9, lancer le flux de r\u00e9servation Cotesport
    if args.book:
        # Filtrer les picks si --picks est sp\u00e9cifi\u00e9
        selected_picks = picks
        if args.picks:
            try:
                pick_indices = [int(x.strip()) - 1 for x in args.picks.split(",")]
                selected_picks = [picks[i] for i in pick_indices if 0 <= i < len(picks)]
                if not selected_picks:
                    print("⚊ Aucun match valide trouv\u00e9 avec les num\u00e9ros sp\u00e9cifi\u00e9s.")
                    selected_picks = picks[:1]  # Fallback: premier match
                else:
                    print(f"📝 Matchs s\u00e9lectionn\u00e9s pour le booking: {', '.join([p.match_label for p in selected_picks])}")
            except ValueError:
                print("⚊ Format invalide pour --picks, utilisation de tous les matchs.")
                selected_picks = picks

        from booking import run_booking_flow
        result = run_booking_flow(selected_picks, stake=args.stake)
        print(result.message)
        if result.booking_code:
            print(f"Code de r\u00e9servation: {result.booking_code}")
        if result.barcode_path:
            print(f"Code-barres/QR enregistr\u00e9 : {result.barcode_path}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
