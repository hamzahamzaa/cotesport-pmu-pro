from datetime import datetime
from typing import List, Dict
from decision_engine import Pick

MARKET_ODDS = {
    "1X": 1.30, "X2": 1.35, "+2.5": 1.65, "GG": 1.70,
    "1": 2.10, "2": 2.40, "+3.5": 2.65, "X": 3.40,
    "1 & +2.5": 3.20, "2 & +2.5": 3.60, "X & GG": 4.50,
    "X/X": 5.20, "1/X": 12.00, "2/X": 12.00,
}

def build_smart_ticket(picks: List[Pick], stake: float = 5.0, num_matches: int = 3, target_win: float = 1000.0, league_filter: str = "ALL") -> Dict:
    now_str = datetime.now().strftime("%H:%M")
    upcoming = [p for p in picks if (league_filter == "ALL" or "Champions" in p.competition or "Europa" in p.competition) and (p.kickoff >= now_str or not p.kickoff)]
    if not upcoming:
        upcoming = picks
    selected = upcoming[:num_matches]
    if not selected:
        return {"matches": [], "total_odd": 0, "stake": stake, "potential_win": 0}
    req_per_match = (target_win / max(stake, 1.0)) ** (1.0 / len(selected))
    ticket_matches, total_odd = [], 1.0
    for p in selected:
        best_market, best_odd = p.pick_label, MARKET_ODDS.get(p.pick_label, 1.60)
        for m_name, m_odd in sorted(MARKET_ODDS.items(), key=lambda x: x):
            if m_odd >= req_per_match * 0.85:
                best_market, best_odd = m_name, m_odd
                break
        total_odd *= best_odd
        ticket_matches.append({"competition": p.competition, "match": p.match_label, "kickoff": p.kickoff, "market": best_market, "odd": round(best_odd, 2)})
    return {"matches": ticket_matches, "total_odd": round(total_odd, 2), "stake": stake, "potential_win": round(total_odd * stake, 2)}
