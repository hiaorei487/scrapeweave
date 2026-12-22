"""Crawl a tiny site with a Spider and export the results.

Self-contained: it serves three pages from a local HTTP server, so it
needs no internet access. Point ``start_urls`` at a real site to crawl
that instead.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # run from a source checkout

import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from scrapeweave import Spider

PAGES = {
    "/": '<title>Home</title><a href="/about">About</a>',
    "/about": "<title>About us</title>",
}


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        data = PAGES.get(self.path, "<title>404</title>").encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass


class TitleSpider(Spider):
    max_depth = 1

    def parse(self, response):
        yield {"url": response.url,
               "title": response.css_first("title::text")}
        yield from response.css("a::attr(href)")


if __name__ == "__main__":
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_address[1]}"
    spider = TitleSpider(start_urls=[base + "/"])
    for item in spider.run():
        print(item)
    spider.export("titles.jsonl")
    print("Wrote titles.jsonl")
    server.shutdown()
