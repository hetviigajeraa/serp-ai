"""Runtime settings: environment defaults overridden by values saved from the Settings page.

Secret values are stored server-side only and are always masked in API responses.
"""
from __future__ import annotations

from dataclasses import replace
from typing import Any

from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings, mask_secret
from app.diagnosis.scoring import DEFAULT_WEIGHTS, validate_weights
from app.models.entities import AppSetting

SECRET_KEYS = {"gemini_api_key", "pagespeed_api_key"}
EDITABLE = {
    "gemini_api_key": str, "gemini_model": str, "pagespeed_api_key": str,
    "default_max_pages": int, "default_max_depth": int, "default_respect_robots": bool,
    "default_run_performance": bool, "default_analyze_content": bool, "default_ai_enabled": bool,
    "rate_limit_seconds": float, "priority_weights": dict, "theme": str,
}


def _stored(db: Session) -> dict[str, Any]:
    return {row.key: row.value for row in db.query(AppSetting).all()}


def effective_settings(db: Session | None) -> Settings:
    base = get_settings()
    if db is None:
        return base
    stored = _stored(db)
    overrides = {}
    for k in ("gemini_api_key", "gemini_model", "pagespeed_api_key", "default_max_pages", "default_max_depth", "rate_limit_seconds"):
        if stored.get(k) not in (None, ""):
            overrides[k] = stored[k]
    return replace(base, **overrides) if overrides else base


def priority_weights(db: Session | None) -> dict[str, float]:
    if db is None:
        return dict(DEFAULT_WEIGHTS)
    stored = _stored(db).get("priority_weights")
    if stored:
        try:
            return validate_weights(stored)
        except ValueError:
            pass
    return dict(DEFAULT_WEIGHTS)


def public_settings(db: Session) -> dict[str, Any]:
    s = effective_settings(db)
    stored = _stored(db)
    from app.database.session import check_connection
    from app.optimization.integrations import LocalStaticSiteIntegration
    from app.services.pagespeed import PerformanceService

    db_status = check_connection()
    url = s.database_url
    safe_url = url.split("@")[-1] if "@" in url else url
    return {
        "gemini": {"configured": bool(s.gemini_api_key), "api_key_masked": mask_secret(s.gemini_api_key),
                   "model": s.gemini_model, "source": "app" if stored.get("gemini_api_key") else ("env" if s.gemini_api_key else None)},
        "pagespeed": {"configured": bool(s.pagespeed_api_key), "api_key_masked": mask_secret(s.pagespeed_api_key),
                      **PerformanceService(s).describe()},
        "database": {"dialect": db_status.get("dialect"), "connected": db_status["ok"], "location": safe_url,
                     "error": db_status.get("error")},
        "crawl": {"default_max_pages": s.default_max_pages, "default_max_depth": s.default_max_depth,
                  "hard_max_pages": s.hard_max_pages, "rate_limit_seconds": s.rate_limit_seconds,
                  "user_agent": s.user_agent, "timeout": s.request_timeout,
                  "allow_private_networks": s.allow_private_networks},
        "defaults": {"respect_robots": stored.get("default_respect_robots", True),
                     "run_performance": stored.get("default_run_performance", True),
                     "analyze_content": stored.get("default_analyze_content", True),
                     "ai_enabled": stored.get("default_ai_enabled", True)},
        "priority_weights": priority_weights(db),
        "theme": stored.get("theme", "dark"),
        "integration": LocalStaticSiteIntegration(s).describe(),
        "application": {"name": s.app_name, "version": s.version, "environment": s.environment},
    }


def update_settings(db: Session, values: dict[str, Any]) -> None:
    for key, value in values.items():
        if key not in EDITABLE:
            raise ValueError(f"Setting '{key}' cannot be changed")
        if value is None:
            row = db.get(AppSetting, key)
            if row:
                db.delete(row)
            continue
        typ = EDITABLE[key]
        if typ is dict:
            value = validate_weights(value)
        elif typ is int:
            value = int(value)
            if key == "default_max_pages" and not 1 <= value <= get_settings().hard_max_pages:
                raise ValueError("default_max_pages out of range")
            if key == "default_max_depth" and not 0 <= value <= 10:
                raise ValueError("default_max_depth out of range")
        elif typ is float:
            value = float(value)
            if value < 0 or value > 10:
                raise ValueError(f"{key} out of range")
        elif typ is bool:
            value = bool(value)
        else:
            value = str(value).strip()
            if key == "theme" and value not in ("dark", "light"):
                raise ValueError("theme must be 'dark' or 'light'")
        row = db.get(AppSetting, key)
        if row is None:
            db.add(AppSetting(key=key, value=value, is_secret=key in SECRET_KEYS))
        else:
            row.value = value
    db.commit()
