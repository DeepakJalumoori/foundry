import ipaddress
import logging
import time
from threading import Lock
from typing import Any
from urllib.parse import urlsplit

import httpx

logger = logging.getLogger(__name__)


def validate_public_http_url(url: str) -> None:
    """Reject non-HTTP(S) schemes and private/loopback/link-local hosts to prevent SSRF."""
    parsed = urlsplit(url.strip())
    if parsed.scheme.lower() not in {"http", "https"}:
        raise HttpSourceError("INVALID_SOURCE_URL", "Only HTTP/HTTPS URLs are permitted.", 400)
    host = (parsed.hostname or "").strip().lower()
    if not host or host in {"localhost", "localhost.localdomain"} or host.endswith((".local", ".internal")):
        raise HttpSourceError("SSRF_BLOCKED", "Requests to internal/local hosts are not permitted.", 400)
    try:
        ip = ipaddress.ip_address(host)
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
            raise HttpSourceError("SSRF_BLOCKED", "Requests to private/loopback IP addresses are not permitted.", 400)
    except ValueError:
        pass


class HttpSourceError(Exception):
    """Structured error raised by PoliteHttpClient without leaking secrets."""

    def __init__(self, code: str, detail: str, status_code: int = 502) -> None:
        super().__init__(detail)
        self.code = code
        self.detail = detail
        self.status_code = status_code


class PoliteHttpClient:
    """Rate-limited HTTP client with explicit User-Agent, timeouts, and bounded retries."""

    def __init__(
        self,
        *,
        user_agent: str = "FoundryResearchAgent/0.1 (research@foundry.local)",
        timeout_seconds: float = 15.0,
        max_retries: int = 1,
        rate_limit_seconds: float = 0.25,
    ) -> None:
        self.user_agent = user_agent
        self.timeout_seconds = timeout_seconds
        self.max_retries = max(0, max_retries)
        self.rate_limit_seconds = max(0.0, rate_limit_seconds)
        self._lock = Lock()
        self._last_request_by_host: dict[str, float] = {}

    def _respect_rate_limit(self, url: str) -> None:
        if self.rate_limit_seconds <= 0:
            return
        host = urlsplit(url).netloc.lower()
        with self._lock:
            last = self._last_request_by_host.get(host)
            now = time.monotonic()
            if last is not None:
                elapsed = now - last
                if elapsed < self.rate_limit_seconds:
                    time.sleep(self.rate_limit_seconds - elapsed)
            self._last_request_by_host[host] = time.monotonic()

    def get(self, url: str, *, params: dict[str, Any] | None = None) -> httpx.Response:
        validate_public_http_url(url)
        headers = {
            "User-Agent": self.user_agent,
            "Accept": "application/json, application/rss+xml, application/xml, text/html;q=0.9, */*;q=0.8",
        }
        last_exc: Exception | None = None
        for attempt in range(self.max_retries + 1):
            self._respect_rate_limit(url)
            try:
                with httpx.Client(
                    timeout=self.timeout_seconds,
                    follow_redirects=True,
                    headers=headers,
                ) as client:
                    response = client.get(url, params=params)
            except httpx.TimeoutException as exc:
                last_exc = exc
                logger.warning("HTTP timeout for host=%s attempt=%s", urlsplit(url).netloc, attempt + 1)
                if attempt < self.max_retries:
                    time.sleep(0.5 * (attempt + 1))
                    continue
                raise HttpSourceError("SOURCE_TIMEOUT", f"Timed out requesting {urlsplit(url).netloc}.", 504) from exc
            except httpx.HTTPError as exc:
                last_exc = exc
                logger.warning("HTTP transport error for host=%s: %s", urlsplit(url).netloc, type(exc).__name__)
                if attempt < self.max_retries:
                    time.sleep(0.5 * (attempt + 1))
                    continue
                raise HttpSourceError("SOURCE_UNAVAILABLE", f"Network error contacting {urlsplit(url).netloc}.", 502) from exc

            if response.status_code == 429:
                if attempt < self.max_retries:
                    time.sleep(1.0 * (attempt + 1))
                    continue
                raise HttpSourceError("RATE_LIMITED", f"Rate limited by {urlsplit(url).netloc} (HTTP 429).", 429)

            if response.status_code in {401, 403}:
                raise HttpSourceError(
                    "SOURCE_FORBIDDEN",
                    f"Access restricted by {urlsplit(url).netloc} (HTTP {response.status_code}).",
                    403,
                )

            if response.status_code == 404:
                raise HttpSourceError(
                    "SOURCE_NOT_FOUND",
                    f"Resource not found at {urlsplit(url).netloc} (HTTP 404).",
                    404,
                )

            if response.status_code >= 500:
                if attempt < self.max_retries:
                    time.sleep(0.5 * (attempt + 1))
                    continue
                raise HttpSourceError(
                    "SOURCE_SERVER_ERROR",
                    f"Upstream server error from {urlsplit(url).netloc} (HTTP {response.status_code}).",
                    502,
                )

            if response.status_code >= 400:
                raise HttpSourceError(
                    "SOURCE_HTTP_ERROR",
                    f"HTTP {response.status_code} from {urlsplit(url).netloc}.",
                    502,
                )

            return response

        raise HttpSourceError("SOURCE_UNAVAILABLE", f"Failed requesting {urlsplit(url).netloc}: {last_exc}", 502)

    def get_json(self, url: str, *, params: dict[str, Any] | None = None) -> Any:
        response = self.get(url, params=params)
        try:
            return response.json()
        except ValueError as exc:
            raise HttpSourceError(
                "MALFORMED_SOURCE_JSON",
                f"Malformed JSON returned by {urlsplit(url).netloc}.",
                502,
            ) from exc

    def get_text(self, url: str, *, params: dict[str, Any] | None = None) -> str:
        response = self.get(url, params=params)
        return response.text
