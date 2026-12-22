"""Command line interface: ``python -m scrapeweave ...``"""
from __future__ import annotations

import argparse
import sys

from .client import Fetcher, FetchError
from .parser import Element
from .spider import Spider


class _TitleSpider(Spider):
    def parse(self, response):
        title = response.css_first("title::text")
        yield {"url": response.url, "title": title or ""}
        for href in response.css("a::attr(href)"):
            yield href


def _cmd_fetch(args) -> int:
    fetcher = Fetcher(proxies=args.proxy, timeout=args.timeout)
    try:
        response = fetcher.get(args.url)
    except FetchError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    if args.css:
        for match in response.css(args.css):
            print(match.text if isinstance(match, Element) else match)
    else:
        print(response.text)
    return 0


def _cmd_crawl(args) -> int:
    spider = _TitleSpider(
        start_urls=[args.url], max_depth=args.depth,
        fetcher=Fetcher(proxies=args.proxy, timeout=args.timeout),
    )
    for item in spider.run():
        print(f"{item['title']}\t{item['url']}")
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="scrapeweave",
                                     description="Harvest data from web pages.")
    sub = parser.add_subparsers(dest="command", required=True)

    p_fetch = sub.add_parser("fetch", help="Fetch one page and print matches")
    p_fetch.add_argument("url")
    p_fetch.add_argument("--css", help="CSS selector; prints matched text")
    p_fetch.add_argument("--proxy", action="append", default=None,
                         help="Proxy URL (repeatable, rotated)")
    p_fetch.add_argument("--timeout", type=float, default=10.0)
    p_fetch.set_defaults(func=_cmd_fetch)

    p_crawl = sub.add_parser("crawl", help="Crawl a site and list page titles")
    p_crawl.add_argument("url")
    p_crawl.add_argument("--depth", type=int, default=1)
    p_crawl.add_argument("--proxy", action="append", default=None,
                         help="Proxy URL (repeatable, rotated)")
    p_crawl.add_argument("--timeout", type=float, default=10.0)
    p_crawl.set_defaults(func=_cmd_crawl)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
