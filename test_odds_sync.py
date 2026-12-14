import json
from pathlib import Path
from unittest.mock import patch

import odds_sync


def test_plain_text_parser_never_invents_market_prices():
    sample = "18:00\nTeam Alpha - Team Beta\n1.80\n3.20\n4.10"
    assert odds_sync.parse_mdjs_clipboard(sample, "2026-12-02") == []


def test_sync_fails_closed_even_when_page_is_reachable(tmp_path, monkeypatch):
    monkeypatch.setattr(odds_sync, "_write_cache", lambda day, payload: saved.update(payload))
    saved = {}
    monkeypatch.setattr(odds_sync, "_probe_official_site", lambda day: (True, "reachable"))
    result = odds_sync.sync_day_cache("2026-12-02")
    assert result == []
    assert saved["source"] == "mdjs_unavailable"
    assert saved["matches"] == []
    assert "flux structuré" in saved["error"]


def test_unreachable_page_writes_explicit_status(monkeypatch):
    saved = {}
    monkeypatch.setattr(odds_sync, "_write_cache", lambda day, payload: saved.update(payload))
    monkeypatch.setattr(odds_sync, "_probe_official_site", lambda day: (False, "timeout"))
    assert odds_sync.sync_day_cache("2026-12-02") == []
    assert saved["source"] == "mdjs_unavailable"
    assert saved["matches"] == []
    assert "timeout" in saved["error"]
