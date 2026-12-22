# ScrapeWeave

ScrapeWeave is a small web scraping toolkit for Python that does the
common jobs — fetching pages, querying them with CSS selectors, crawling
a site, and exporting what you found — using nothing but the standard
library. If you can run Python 3.10+, you can run ScrapeWeave; there is
nothing else to install and nothing to compile.

It is deliberately modest in scope. It will not execute JavaScript or
pretend to be a browser. What it does, it does plainly: readable code,
predictable behaviour, and an API you can hold in your head.

## Features

- **Zero dependencies** — built entirely on `urllib`, `html.parser` and
  friends from the Python standard library.
- **Resilient fetching** — per-request timeouts, automatic retries with
  exponential backoff, and sensible handling of HTTP error statuses.
- **Rotation built in** — User-Agent strings and proxies rotate
  round-robin across requests.
- **CSS selector subset** — `tag`, `.class`, `#id`, `tag.class`,
  descendant selectors, `[attr]`, `[attr=value]`, plus `::text` and
  `::attr(name)` suffixes for pulling values straight out.
- **A tiny crawler** — subclass `Spider`, yield items and follow-up
  URLs, and get same-domain restriction, depth limits, deduplication,
  a polite request delay and thread-pool concurrency for free.
- **Easy export** — write items to JSON, JSONL or CSV in one call.
- **Command line** — fetch a page and print selector matches, or crawl
  a site and list its page titles, without writing a script.

## Installation

```bash
pip install scrapeweave
```

From source:

```bash
git clone https://github.com/hiaorei487/scrapeweave.git
cd scrapeweave
pip install .
```

Or skip installation entirely and run from the repository root — the
package is plain Python with no build step.

## Quick start

Fetch one page and query it:

```python
from scrapeweave import Fetcher

page = Fetcher().get("https://example.com")
print(page.status)                       # 200
print(page.css_first("h1::text"))        # first <h1> text
print(page.css("a::attr(href)"))         # every link target
```

Crawl a site with a spider. `parse` yields dicts (your items) and URL
strings (pages to visit next):

```python
from scrapeweave import Spider

class TitleSpider(Spider):
    start_urls = ["https://example.com"]
    max_depth = 1

    def parse(self, response):
        yield {"url": response.url,
               "title": response.css_first("title::text")}
        yield from response.css("a::attr(href)")

spider = TitleSpider()
items = spider.run()
spider.export("titles.jsonl")   # or .json / .csv
print(items)
```

## Proxies and User-Agents

Pass a list of proxies and ScrapeWeave rotates through them, one per
request. Bare `host:port` entries are treated as HTTP proxies; full
URLs (including credentials) work too:

```python
from scrapeweave import Fetcher

fetcher = Fetcher(
    proxies=[
        "http://user:pass@proxy-a.example:8080",
        "proxy-b.example:8080",
    ],
    user_agents=["MyBot/1.0 (+https://example.com/bot)"],
    timeout=15,
    retries=4,
)
page = fetcher.get("https://example.com")
```

A `Spider` accepts the same configuration through its `fetcher`
argument: `TitleSpider(fetcher=fetcher)`.

## Command line

```bash
# Print the text of every element matching a selector
python -m scrapeweave fetch https://example.com --css "h1::text"

# Crawl one level deep and list page titles
python -m scrapeweave crawl https://example.com --depth 1

# Route requests through rotating proxies
python -m scrapeweave fetch https://example.com \
    --proxy http://proxy-a.example:8080 \
    --proxy http://proxy-b.example:8080
```

## Selector reference

| Selector          | Matches                                  |
| ----------------- | ---------------------------------------- |
| `div`             | elements with that tag                   |
| `.price`          | elements with that class                 |
| `#main`           | the element with that id                 |
| `div.price`       | tag and class combined                   |
| `ul li a`         | descendants, at any depth                |
| `[data-sku]`      | elements carrying the attribute          |
| `[data-sku="a1"]` | attribute with an exact value            |
| `h1::text`        | text of each match (strings, not nodes)  |
| `a::attr(href)`   | attribute value of each match            |

`page.css(sel)` returns a list; `page.css_first(sel)` returns the first
match or `None`. Elements expose `.text`, `.attr(name)` and `.html`,
and can be queried further with their own `.css()`.

## Sponsors

This space is reserved for project sponsors.

> **Your logo here** — interested in supporting ScrapeWeave?
> Reach out to the maintainers to reserve this spot.

## Roadmap

- Cookie handling and simple session support
- `robots.txt` awareness in the crawler
- More selector coverage (child combinator, `:nth-of-type`)
- Optional response caching for repeat crawls

## License

MIT — see [LICENSE](LICENSE). Copyright (c) 2026 ScrapeWeave
Contributors.
