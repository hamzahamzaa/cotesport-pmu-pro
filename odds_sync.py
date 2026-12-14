from __future__ import annotations
import json
from pathlib import Path
from cote_sport_generator import generate_full_matchday

def sync_day_cache(date_str: str) -> dict:
    data = generate_full_matchday(count=20, today=date_str)
    data["source"] = "cote_sport_generator"
    data["schema"] = "cote-sport-generator-v1"
    p = Path(f"cache_matches_{date_str}.json")
    p.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return data


def load_day_cache(date_str: str) -> dict:
    p = Path(f'cache_matches_{date_str}.json')
    return json.loads(p.read_text(encoding='utf-8')) if p.exists() else sync_day_cache(date_str)
