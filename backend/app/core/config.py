"""Application configuration for SERP AI.

Settings come from environment variables (optionally loaded from backend/.env).
Secrets such as API keys are only ever read on the server; they are never
returned to the frontend in clear text.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[2]

try:  # python-dotenv is optional at import time (tests run without it)
    from dotenv import load_dotenv

    load_dotenv(BACKEND_DIR / ".env")
    load_dotenv(BACKEND_DIR.parent / ".env")
except ImportError:  # pragma: no cover
    pass


def _bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None or raw == "":
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, default))
    except (TypeError, ValueError):
        return default


def _float(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, default))
    except (TypeError, ValueError):
        return default


@dataclass
class Settings:
    app_name: str = "SERP AI"
    version: str = "1.0.0"
    environment: str = field(default_factory=lambda: os.getenv("ENVIRONMENT", "development"))

    database_url: str = field(
        default_factory=lambda: os.getenv(
            "DATABASE_URL", "postgresql+psycopg://serpai:serpai@localhost:5432/serpai"
        )
    )
    embedder: str = field(default_factory=lambda: os.getenv("EMBEDDER", "auto"))  # auto | minilm | hashing
    auto_create_tables: bool = field(default_factory=lambda: _bool("AUTO_CREATE_TABLES", True))
    cors_origins: list[str] = field(
        default_factory=lambda: [
            o.strip()
            for o in os.getenv(
                "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
            ).split(",")
            if o.strip()
        ]
    )

    # AI + performance integrations
    gemini_api_key: str = field(default_factory=lambda: os.getenv("GEMINI_API_KEY", ""))
    gemini_model: str = field(default_factory=lambda: os.getenv("GEMINI_MODEL", "gemini-3.8-flash"))
    gemini_timeout: float = field(default_factory=lambda: _float("GEMINI_TIMEOUT", 60.0))
    gemini_max_explanations: int = field(default_factory=lambda: _int("GEMINI_MAX_EXPLANATIONS", 25))
    pagespeed_api_key: str = field(default_factory=lambda: os.getenv("PAGESPEED_API_KEY", ""))
    lighthouse_path: str = field(default_factory=lambda: os.getenv("LIGHTHOUSE_PATH", "lighthouse"))
    performance_max_pages: int = field(default_factory=lambda: _int("PERFORMANCE_MAX_PAGES", 3))

    # Crawler safety + defaults
    user_agent: str = field(
        default_factory=lambda: os.getenv(
            "CRAWLER_USER_AGENT", "SERP-AI-Bot/1.0 (+local SEO audit; respects robots.txt)"
        )
    )
    request_timeout: float = field(default_factory=lambda: _float("CRAWLER_TIMEOUT", 15.0))
    max_response_bytes: int = field(default_factory=lambda: _int("CRAWLER_MAX_BYTES", 5_000_000))
    max_redirects: int = field(default_factory=lambda: _int("CRAWLER_MAX_REDIRECTS", 10))
    rate_limit_seconds: float = field(default_factory=lambda: _float("CRAWLER_RATE_LIMIT", 0.3))
    crawl_concurrency: int = field(default_factory=lambda: _int("CRAWLER_CONCURRENCY", 4))
    default_max_pages: int = field(default_factory=lambda: _int("DEFAULT_MAX_PAGES", 50))
    default_max_depth: int = field(default_factory=lambda: _int("DEFAULT_MAX_DEPTH", 3))
    hard_max_pages: int = field(default_factory=lambda: _int("HARD_MAX_PAGES", 500))
    # Only enable for auditing a site on your own LAN (disables private-IP blocking).
    allow_private_networks: bool = field(default_factory=lambda: _bool("ALLOW_PRIVATE_NETWORKS", False))
    enable_playwright: bool = field(default_factory=lambda: _bool("ENABLE_PLAYWRIGHT", False))

    # Optimization integration: a local folder holding the site's static HTML that
    # the owner explicitly authorizes SERP AI to edit (after approval).
    local_site_root: str = field(default_factory=lambda: os.getenv("LOCAL_SITE_ROOT", ""))
    local_site_base_url: str = field(default_factory=lambda: os.getenv("LOCAL_SITE_BASE_URL", ""))

    log_level: str = field(default_factory=lambda: os.getenv("LOG_LEVEL", "INFO"))


@lru_cache
def get_settings() -> Settings:
    return Settings()


def mask_secret(value: str | None) -> str:
    if not value:
        return ""
    if len(value) <= 8:
        return "•" * len(value)
    return "•" * 8 + value[-4:]
