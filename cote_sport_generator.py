import random
from datetime import datetime

TEAMS_BY_COMPETITION = {
    "Premier League": ["Arsenal", "Liverpool", "Man City", "Chelsea", "Aston Villa", "Tottenham", "Newcastle", "Man United"],
    "La Liga": ["Real Madrid", "FC Barcelona", "Atletico Madrid", "Athletic Bilbao", "Real Sociedad", "Villarreal", "Real Betis", "Girona"],
    "Serie A": ["Inter Milan", "Juventus", "AC Milan", "Napoli", "Atalanta", "AS Roma", "Lazio", "Fiorentina"],
    "Bundesliga": ["Bayern Munich", "Bayer Leverkusen", "Borussia Dortmund", "RB Leipzig", "VfB Stuttgart", "Eintracht Frankfurt"],
    "Ligue 1": ["Paris SG", "AS Monaco", "Olympique Marseille", "LOSC Lille", "OGC Nice", "Olympique Lyonnais"],
    "Botola Pro": ["Raja CA", "Wydad AC", "AS FAR", "RS Berkane", "FUS Rabat", "MAS Fes", "OC Safi", "DH Jadida"],
    "Champions League": ["Real Madrid", "Man City", "Bayern Munich", "Paris SG", "Inter Milan", "Arsenal", "Liverpool", "Barcelona"]
}

def generate_full_matchday(date_str=None, count=20, today=None, **kwargs):
    target_date = today or date_str or datetime.now().strftime("%Y-%m-%d")
    matches = []
    hours = ["14:00", "15:30", "16:30", "18:00", "18:45", "20:00", "20:45", "21:00", "21:30"]
    for comp, teams in TEAMS_BY_COMPETITION.items():
        shuffled = teams[:]
        random.shuffle(shuffled)
        for i in range(0, len(shuffled) - 1, 2):
            if len(matches) >= count:
                break
            home, away = shuffled[i], shuffled[i + 1]
            o1 = round(random.uniform(1.45, 3.30), 2)
            ox = round(random.uniform(3.00, 4.10), 2)
            o2 = round(random.uniform(1.65, 4.20), 2)
            dc_1x = round(max(1.12, o1 * 0.68), 2)
            dc_x2 = round(max(1.15, o2 * 0.68), 2)
            dc_12 = round(random.uniform(1.20, 1.38), 2)
            odds = {
                "1": o1, "X": ox, "2": o2,
                "1X": dc_1x, "X2": dc_x2, "12": dc_12,
                "1 HT": round(o1 * 1.35, 2), "X HT": round(random.uniform(1.95, 2.35), 2), "2 HT": round(o2 * 1.35, 2),
                "1X HT": round(random.uniform(1.15, 1.35), 2), "X2 HT": round(random.uniform(1.20, 1.45), 2),
                "+1.5": round(random.uniform(1.20, 1.42), 2),
                "+2.5": round(random.uniform(1.60, 2.20), 2),
                "+3.5": round(random.uniform(2.50, 3.60), 2),
                "GG": round(random.uniform(1.58, 2.10), 2),
                "+8.5 Corners": round(random.uniform(1.38, 1.65), 2),
                "+9.5 Corners": round(random.uniform(1.68, 2.05), 2),
                "+10.5 Corners": round(random.uniform(2.10, 2.75), 2),
            }
            conf = random.randint(62, 89)
            best_pick = "1X" if o1 <= o2 else "X2"
            hour = random.choice(hours)
            matches.append({
                "Kickoff": hour,
                "League": comp,
                "Match": f"{home} vs {away}",
                "Pick": best_pick,
                "Conf": conf,
                "Odds": odds,
                "Stats": {"avg_goals": round(random.uniform(2.1, 3.3), 1), "btts_prob": random.randint(48, 72), "avg_corners": round(random.uniform(8.5, 11.2), 1), "h_att": 1.3, "a_att": 1.1, "h_def": 1.0, "a_def": 1.2},
                "Injuries": f"{random.randint(0,2)}+{random.randint(0,2)}",
                "Reason": f"Forme récente favorable | Moy. buts: {round(random.uniform(2.2, 3.1), 1)}"
            })
    return {"date": target_date, "source": "cote_sport_generator", "schema": "cote-sport-generator-v1", "matches": matches}
