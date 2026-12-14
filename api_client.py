"""طبقة الاتصال بـ API-Football (api-sports.io) مع تخزين مؤقت واقتصاد في الطلبات."""
from __future__ import annotations

import hashlib
import json
import os
import time
from typing import Any, Dict, List, Optional

import requests

import config


class ApiError(RuntimeError):
    """خطأ في الاتصال بـ API."""


class QuotaError(ApiError):
    """تم استهلاك حد الطلبات المسموح به."""


class ApiFootballClient:
    """عميل بسيط لـ API-Football v3 (api-sports.io)."""

    def __init__(self) -> None:
        if not config.API_FOOTBALL_KEY:
            raise ApiError(
                "مفتاح API غير موجود. أضف API_FOOTBALL_KEY في ملف .env "
                "(احصل عليه من https://dashboard.api-football.com)"
            )
        self.session = requests.Session()
        self.session.headers.update(
            {
                "x-apisports-key": config.API_FOOTBALL_KEY,
                "Accept": "application/json",
            }
        )
        self._last_request_at = 0.0
        self.used_requests = 0  # عدد الطلبات الحقيقية المستهلكة من الكوتا

    # ------------------------------------------------------------------ #
    # آليات داخلية
    # ------------------------------------------------------------------ #
    def _cache_path(self, url: str, params: Optional[Dict[str, Any]]) -> str:
        key_raw = url + "|" + json.dumps(params or {}, sort_keys=True)
        key = hashlib.md5(key_raw.encode("utf-8")).hexdigest()[:16]
        day = time.strftime("%Y-%m-%d")
        folder = os.path.join(config.CACHE_DIR, day)
        os.makedirs(folder, exist_ok=True)
        return os.path.join(folder, f"{key}.json")

    def _throttle(self) -> None:
        """يضمن عدم تجاوز حد الطلبات المسموح به في الدقيقة."""
        elapsed = time.time() - self._last_request_at
        if elapsed < config.REQUEST_INTERVAL:
            time.sleep(config.REQUEST_INTERVAL - elapsed)
        self._last_request_at = time.time()

    @staticmethod
    def _error_message(errors: Any) -> str:
        if isinstance(errors, dict):
            return "; ".join(f"{k}: {v}" for k, v in errors.items() if v)
        if isinstance(errors, list):
            return "; ".join(str(e) for e in errors if e)
        return str(errors)

    def _get(self, path: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """يجلب مساراً من API-Football مع التخزين المؤقت (لتوفير الكوتا)."""
        url = f"{config.API_BASE_URL.rstrip('/')}/{path.lstrip('/')}"
        cache_file = self._cache_path(url, params)
        if os.path.exists(cache_file):
            try:
                with open(cache_file, "r", encoding="utf-8") as fh:
                    return json.load(fh)
            except (OSError, json.JSONDecodeError):
                pass

        for attempt in range(2):
            self._throttle()
            self.used_requests += 1
            try:
                resp = self.session.get(url, params=params, timeout=config.REQUEST_TIMEOUT)
            except requests.RequestException as exc:
                raise ApiError(f"تعذر الاتصال بـ API: {exc}") from exc

            if resp.status_code == 429 and attempt == 0:
                time.sleep(config.RATE_LIMIT_WAIT)
                continue
            if resp.status_code == 429:
                raise QuotaError("تم تجاوز حد الطلبات (429). انتظر دقيقة ثم أعد المحاولة.")
            if resp.status_code >= 400:
                raise ApiError(f"خطأ من API ({resp.status_code}) على {path}: {resp.text[:200]}")

            try:
                data = resp.json()
            except ValueError as exc:
                raise ApiError(f"رد غير صالح من API على {path}") from exc

            # API-Football يعيد الأخطاء داخل الحقل errors دائماً بالرمز 200
            errors = data.get("errors")
            if errors:
                msg = self._error_message(errors)
                low = msg.lower()
                if "limit" in low or "requests" in (errors if isinstance(errors, dict) else {}):
                    raise QuotaError(msg)
                raise ApiError(msg)

            try:
                with open(cache_file, "w", encoding="utf-8") as fh:
                    json.dump(data, fh, ensure_ascii=False)
            except OSError:
                pass
            return data

        raise ApiError(f"فشل الطلب بعد إعادة المحاولة على {path}")

    # ------------------------------------------------------------------ #
    # واجهات عامة
    # ------------------------------------------------------------------ #
    def status(self) -> Dict[str, Any]:
        """حالة الحساب: الخطة والطلبات المتبقية اليوم."""
        return self._get("status")

    def fixtures_on_date(self, date_str: str) -> List[Dict[str, Any]]:
        """كل مباريات تاريخ معيّن (YYYY-MM-DD)."""
        data = self._get("fixtures", {"date": date_str})
        return data.get("response", []) or []

    def matches_not_started(self, date_str: str) -> List[Dict[str, Any]]:
        """مباريات اليوم التي لم تبدأ بعد (status = NS)."""
        return [
            f
            for f in self.fixtures_on_date(date_str)
            if ((f.get("fixture") or {}).get("status") or {}).get("short") == "NS"
        ]

    def predictions(self, fixture_id: int) -> Optional[Dict[str, Any]]:
        """توقعات مباراة واحدة عبر /predictions (طلب واحد يعطي 1X2 + نصيحة + قوة + آخر 5)."""
        try:
            data = self._get("predictions", {"fixture": fixture_id})
        except ApiError:
            return None
        response = data.get("response") or []
        return response[0] if response else None
