"""HTTP fetching built on :mod:`urllib` — no third-party dependencies."""
from __future__ import annotations

import itertools
import threading
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import Callable, Iterable, Optional

from .parser import Element, parse_html

DEFAULT_USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 "
    "(KHTML, like Gecko) Version/17.4 Safari/605.1.15",
    "Mozilla/5.0 (X11; Linux x86_64; rv:125.0) Gecko/20100101 Firefox/125.0",
]

RETRYABLE_STATUS = {408, 425, 429, 500, 502, 503, 504}


class FetchError(Exception):
    """Raised when a request fails after all retries."""


@dataclass
class Response:
    url: str
    status: int
    headers: dict
    content: bytes
    _root: Optional[Element] = field(default=None, repr=False)

    @property
    def text(self) -> str:
        charset = "utf-8"
        content_type = self.headers.get("Content-Type", "")
        if "charset=" in content_type:
            charset = content_type.split("charset=", 1)[1].split(";")[0].strip()
        try:
            return self.content.decode(charset, errors="replace")
        except LookupError:
            return self.content.decode("utf-8", errors="replace")

    @property
    def root(self) -> Element:
        if self._root is None:
            self._root = parse_html(self.text)
        return self._root

    def css(self, selector: str) -> list:
        return self.root.css(selector)

    def css_first(self, selector: str):
        return self.root.css_first(selector)


class Fetcher:
    """Fetch pages with retries, User-Agent rotation and proxy rotation.

    Parameters
    ----------
    user_agents: pool rotated round-robin per request (defaults provided).
    proxies: optional list of proxy URLs, e.g. ``"http://user:pass@host:8080"``
        (a bare ``host:port`` is treated as an HTTP proxy). Rotated
        round-robin; each proxy is used for both http and https targets.
    headers: default headers sent with every request.
    timeout: per-request timeout in seconds.
    retries: number of *extra* attempts after the first failure.
    backoff_factor: delay before retry *n* is ``backoff_factor * 2**n``.
    """

    def __init__(
        self,
        user_agents: Optional[Iterable[str]] = None,
        proxies: Optional[Iterable[str]] = None,
        headers: Optional[dict] = None,
        timeout: float = 10.0,
        retries: int = 3,
        backoff_factor: float = 0.5,
        sleep: Callable[[float], None] = time.sleep,
        opener_factory: Optional[Callable[[Optional[str]], object]] = None,
    ):
        self.user_agents = list(user_agents) if user_agents else list(DEFAULT_USER_AGENTS)
        self.proxies = [self._normalise_proxy(p) for p in proxies] if proxies else []
        self.headers = dict(headers or {})
        self.timeout = timeout
        self.retries = retries
        self.backoff_factor = backoff_factor
        self._sleep = sleep
        self._opener_factory = opener_factory or self._default_opener
        self._ua_cycle = itertools.cycle(self.user_agents)
        self._proxy_cycle = itertools.cycle(self.proxies) if self.proxies else None
        self._lock = threading.Lock()

    @staticmethod
    def _normalise_proxy(proxy: str) -> str:
        proxy = proxy.strip()
        return proxy if "://" in proxy else f"http://{proxy}"

    @staticmethod
    def _default_opener(proxy: Optional[str]):
        if proxy:
            handler = urllib.request.ProxyHandler({"http": proxy, "https": proxy})
            return urllib.request.build_opener(handler)
        return urllib.request.build_opener()

    def next_user_agent(self) -> str:
        with self._lock:
            return next(self._ua_cycle)

    def next_proxy(self) -> Optional[str]:
        if self._proxy_cycle is None:
            return None
        with self._lock:
            return next(self._proxy_cycle)

    def get(self, url: str, headers: Optional[dict] = None) -> Response:
        last_error: Optional[Exception] = None
        for attempt in range(self.retries + 1):
            merged = dict(self.headers)
            merged.setdefault("User-Agent", self.next_user_agent())
            if headers:
                merged.update(headers)
            request = urllib.request.Request(url, headers=merged)
            opener = self._opener_factory(self.next_proxy())
            try:
                with opener.open(request, timeout=self.timeout) as resp:
                    return Response(
                        url=resp.geturl(),
                        status=resp.status,
                        headers=dict(resp.headers.items()),
                        content=resp.read(),
                    )
            except urllib.error.HTTPError as exc:
                body = exc.read() if hasattr(exc, "read") else b""
                if exc.code not in RETRYABLE_STATUS:
                    return Response(
                        url=url, status=exc.code,
                        headers=dict(exc.headers.items()) if exc.headers else {},
                        content=body or b"",
                    )
                last_error = exc
            except (urllib.error.URLError, TimeoutError, OSError) as exc:
                last_error = exc
            if attempt < self.retries:
                self._sleep(self.backoff_factor * (2 ** attempt))
        raise FetchError(f"Failed to fetch {url}: {last_error}") from last_error

    # Friendly alias.
    fetch = get
