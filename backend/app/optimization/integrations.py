"""Authorized website integrations for applying approved changes.

Only one integration ships by default: a local folder of static HTML that the
site owner explicitly configures (LOCAL_SITE_ROOT + LOCAL_SITE_BASE_URL). SERP AI
never edits a live third-party website.
"""
from __future__ import annotations

import shutil
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import unquote, urlsplit

from app.core.config import Settings, get_settings
from app.optimization.patcher import PatchError, apply_operation


class IntegrationUnavailable(RuntimeError):
    pass


class LocalStaticSiteIntegration:
    name = "local_static_site"

    def __init__(self, settings: Settings | None = None, root: str | None = None, base_url: str | None = None):
        s = settings or get_settings()
        self.root = Path(root or s.local_site_root).resolve() if (root or s.local_site_root) else None
        self.base_url = (base_url or s.local_site_base_url or "").rstrip("/")

    @property
    def configured(self) -> bool:
        return bool(self.root and self.root.is_dir() and self.base_url)

    def describe(self) -> dict:
        return {"name": self.name, "configured": self.configured, "base_url": self.base_url,
                "root": str(self.root) if self.root else ""}

    def path_for(self, url: str) -> Path:
        if not self.configured:
            raise IntegrationUnavailable("No authorized integration configured (set LOCAL_SITE_ROOT and LOCAL_SITE_BASE_URL).")
        base = urlsplit(self.base_url)
        target = urlsplit(url)
        if (target.hostname or "").removeprefix("www.") != (base.hostname or "").removeprefix("www."):
            raise IntegrationUnavailable("URL is outside the authorized site.")
        rel = unquote(target.path).lstrip("/")
        candidates = [rel, f"{rel}/index.html" if rel else "index.html", f"{rel}.html"]
        for c in candidates:
            p = (self.root / c).resolve()
            if self.root not in p.parents and p != self.root:
                raise IntegrationUnavailable("Resolved path escapes the authorized folder.")
            if p.is_file():
                return p
        raise IntegrationUnavailable(f"No local file found for {url}")

    def apply(self, url: str, patch: dict) -> dict:
        path = self.path_for(url)
        original = path.read_text(encoding="utf-8")
        try:
            patched = apply_operation(original, patch)
        except PatchError as exc:
            raise IntegrationUnavailable(str(exc)) from exc
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
        backup = path.with_name(f"{path.name}.serpai-{stamp}.bak")
        shutil.copy2(path, backup)
        path.write_text(patched, encoding="utf-8")
        return {"file": str(path), "backup": str(backup), "previous_html": original[:200000]}

    def rollback(self, file: str, backup: str) -> None:
        f, b = Path(file).resolve(), Path(backup).resolve()
        if not self.configured or self.root not in f.parents or self.root not in b.parents:
            raise IntegrationUnavailable("Rollback target is outside the authorized folder.")
        shutil.copy2(b, f)
