"""A tiny breadth-first crawler.

Subclass :class:`Spider`, set ``start_urls`` and implement ``parse``.
``parse`` may yield dicts (collected as items) and/or URL strings
(scheduled for crawling, subject to domain/depth/dedup rules).
"""
from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor
from typing import Iterable, Iterator, Optional, Union
from urllib.parse import urldefrag, urljoin, urlparse

from .client import Fetcher, FetchError, Response
from .export import export_items

Yielded = Union[dict, str]


class Spider:
    start_urls: list[str] = []
    allowed_domains: Optional[list[str]] = None  # default: start URL hosts
    max_depth: int = 2
    concurrency: int = 4
    delay: float = 0.0  # seconds to wait before each request

    def __init__(self, fetcher: Optional[Fetcher] = None, **overrides):
        self.fetcher = fetcher or Fetcher()
        for key, value in overrides.items():
            if not hasattr(type(self), key):
                raise TypeError(f"Unknown spider option: {key}")
            setattr(self, key, value)
        self.items: list[dict] = []
        self.visited: list[str] = []
        self.errors: list[tuple[str, str]] = []

    def parse(self, response: Response) -> Iterable[Yielded]:
        raise NotImplementedError

    # -- helpers -----------------------------------------------------
    def _allowed_hosts(self) -> set[str]:
        if self.allowed_domains:
            return {d.lower() for d in self.allowed_domains}
        return {urlparse(u).hostname or "" for u in self.start_urls}

    @staticmethod
    def _normalise(url: str, base: Optional[str] = None) -> Optional[str]:
        if base:
            url = urljoin(base, url)
        url, _fragment = urldefrag(url)
        parsed = urlparse(url)
        if parsed.scheme not in ("http", "https") or not parsed.hostname:
            return None
        return url

    def _in_scope(self, url: str, allowed: set[str]) -> bool:
        host = (urlparse(url).hostname or "").lower()
        return any(host == d or host.endswith("." + d) for d in allowed)

    def _fetch(self, url: str) -> tuple[str, Optional[Response]]:
        if self.delay:
            time.sleep(self.delay)
        try:
            return url, self.fetcher.get(url)
        except FetchError as exc:
            self.errors.append((url, str(exc)))
            return url, None

    # -- main loop ---------------------------------------------------
    def run(self) -> list[dict]:
        allowed = self._allowed_hosts()
        seen: set[str] = set()
        frontier: list[str] = []
        for url in self.start_urls:
            normalised = self._normalise(url)
            if normalised and normalised not in seen:
                seen.add(normalised)
                frontier.append(normalised)

        depth = 0
        while frontier and depth <= self.max_depth:
            self.visited.extend(frontier)
            next_frontier: list[str] = []
            with ThreadPoolExecutor(max_workers=max(1, self.concurrency)) as pool:
                results = list(pool.map(self._fetch, frontier))
            for url, response in results:
                if response is None:
                    continue
                for yielded in self.parse(response) or []:
                    if isinstance(yielded, dict):
                        self.items.append(yielded)
                    elif isinstance(yielded, str) and depth < self.max_depth:
                        nxt = self._normalise(yielded, base=response.url)
                        if nxt and nxt not in seen and self._in_scope(nxt, allowed):
                            seen.add(nxt)
                            next_frontier.append(nxt)
            frontier = next_frontier
            depth += 1
        return self.items

    def export(self, path, format: Optional[str] = None):
        return export_items(self.items, path, format=format)
