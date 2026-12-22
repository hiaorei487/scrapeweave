"""Parse a page and pull fields out with CSS selectors.

Runs fully offline against a bundled HTML snippet. To fetch a live page
instead, swap the snippet for:

    from scrapeweave import Fetcher
    page = Fetcher().get("https://example.com")
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # run from a source checkout

from scrapeweave import parse_html

HTML = """
<html><body>
  <article class="post"><h2>First post</h2><a href="/1">Read</a></article>
  <article class="post"><h2>Second post</h2><a href="/2">Read</a></article>
</body></html>
"""

page = parse_html(HTML)
for title, href in zip(page.css(".post h2::text"),
                       page.css(".post a::attr(href)")):
    print(title, "->", href)
