"""SSRF-safe HTTP fetcher.

* Redirects are followed manually so each hop is re-validated.
* Responses are streamed and capped at a maximum size.
* Recoverable transport errors are retried with backoff.
"""
from __future__ import annotations

import asyncio
import time
from urllib.parse import urljoin

from app.core.config import Settings, get_settings
from app.core.security import UnsafeURLError, normalize_url, validate_public_url
from app.crawler.models import FetchResult

REDIRECT_CODES = {301, 302, 303, 307, 308}


class SafeFetcher:
    def __init__(self, settings: Settings | None = None, *, resolver=None, allow_private: bool | None = None):
        import httpx  # imported lazily so pure-logic modules work without it

        self._httpx = httpx
        self.settings = settings or get_settings()
        self.resolver = resolver
        self.allow_private = self.settings.allow_private_networks if allow_private is None else allow_private
        self.max_bytes = self.settings.max_response_bytes
        self.max_redirects = self.settings.max_redirects
        self._client = httpx.AsyncClient(
            follow_redirects=False,
            timeout=httpx.Timeout(self.settings.request_timeout),
            headers={
                "User-Agent": self.settings.user_agent,
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                "Accept-Language": "en;q=0.9,*;q=0.5",
            },
        )

    async def aclose(self) -> None:
        await self._client.aclose()

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        await self.aclose()

    async def _validate(self, url: str) -> str:
        return await asyncio.to_thread(
            validate_public_url, url, resolver=self.resolver, allow_private=self.allow_private
        )

    async def fetch(self, url: str, *, method: str = "GET", retries: int = 2, max_bytes: int | None = None) -> FetchResult:
        started = time.perf_counter()
        chain: list[dict] = []
        seen: set[str] = set()
        try:
            current = normalize_url(url)
        except UnsafeURLError as exc:
            return FetchResult(requested_url=url, final_url=url, error=f"invalid_url: {exc}")
        limit = max_bytes or self.max_bytes
        for _ in range(self.max_redirects + 1):
            try:
                current = await self._validate(current)
            except UnsafeURLError as exc:
                return FetchResult(url, current, redirect_chain=chain, error=f"blocked: {exc}",
                                   elapsed_ms=int((time.perf_counter() - started) * 1000))
            if current in seen:
                return FetchResult(url, current, redirect_chain=chain, error="redirect_loop",
                                   elapsed_ms=int((time.perf_counter() - started) * 1000))
            seen.add(current)
            try:
                status, headers, body, truncated = await self._request(method, current, retries, limit)
            except Exception as exc:  # network errors after retries
                return FetchResult(url, current, redirect_chain=chain, error=f"request_failed: {type(exc).__name__}: {exc}"[:500],
                                   elapsed_ms=int((time.perf_counter() - started) * 1000))
            if status in REDIRECT_CODES and headers.get("location"):
                chain.append({"url": current, "status": status})
                try:
                    current = normalize_url(urljoin(current, headers["location"]))
                except UnsafeURLError as exc:
                    return FetchResult(url, current, status_code=status, headers=headers, redirect_chain=chain,
                                       error=f"invalid_redirect: {exc}")
                if method == "POST" or status == 303:
                    method = "GET"
                continue
            return FetchResult(
                requested_url=url, final_url=current, status_code=status, headers=headers, content=body,
                redirect_chain=chain, elapsed_ms=int((time.perf_counter() - started) * 1000), truncated=truncated,
            )
        return FetchResult(url, current, redirect_chain=chain, error="too_many_redirects",
                           elapsed_ms=int((time.perf_counter() - started) * 1000))

    async def _request(self, method: str, url: str, retries: int, limit: int):
        httpx = self._httpx
        attempt = 0
        while True:
            try:
                async with self._client.stream(method, url) as resp:
                    headers = {k.lower(): v for k, v in resp.headers.items()}
                    if resp.status_code == 429 and attempt < retries:
                        delay = min(float(headers.get("retry-after", "2") or 2), 10.0)
                        attempt += 1
                        await asyncio.sleep(delay)
                        continue
                    chunks: list[bytes] = []
                    size = 0
                    truncated = False
                    if method != "HEAD":
                        async for chunk in resp.aiter_bytes():
                            size += len(chunk)
                            if size > limit:
                                chunks.append(chunk[: max(0, limit - (size - len(chunk)))])
                                truncated = True
                                break
                            chunks.append(chunk)
                    return resp.status_code, headers, b"".join(chunks), truncated
            except (httpx.TransportError, httpx.TimeoutException):
                if attempt >= retries:
                    raise
                attempt += 1
                await asyncio.sleep(0.5 * (2 ** attempt))

    async def head_or_get(self, url: str) -> FetchResult:
        """Cheap status check for link validation (HEAD, falling back to small GET)."""
        res = await self.fetch(url, method="HEAD", retries=1)
        if res.error or res.status_code in (405, 403, 501) or res.status_code is None:
            res = await self.fetch(url, method="GET", retries=1, max_bytes=65536)
        return res
