import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from scrapeweave import Fetcher, Spider

PAGES = {
    "/": '<html><head><title>Home</title></head><body>'
         '<a href="/a">A</a><a href="/b">B</a>'
         '<a href="https://example.com/elsewhere">offsite</a></body></html>',
    "/a": '<html><head><title>Page A</title></head><body>'
          '<a href="/c">C</a><a href="/">home again</a></body></html>',
    "/b": "<html><head><title>Page B</title></head><body></body></html>",
    "/c": "<html><head><title>Page C</title></head><body></body></html>",
}


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        body = PAGES.get(self.path)
        if body is None:
            self.send_response(404)
            self.end_headers()
            return
        data = body.encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass


class TitleSpider(Spider):
    def parse(self, response):
        yield {"url": response.url, "title": response.css_first("title::text")}
        yield from response.css("a::attr(href)")


class SpiderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        cls.base = f"http://127.0.0.1:{cls.server.server_address[1]}"
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()

    def test_fetcher_against_local_server(self):
        resp = Fetcher(retries=0).get(self.base + "/")
        self.assertEqual(resp.status, 200)
        self.assertEqual(resp.css_first("title::text"), "Home")

    def test_crawl_depth_domain_and_dedup(self):
        spider = TitleSpider(start_urls=[self.base + "/"], max_depth=2,
                             concurrency=2)
        items = spider.run()
        titles = sorted(i["title"] for i in items)
        self.assertEqual(titles, ["Home", "Page A", "Page B", "Page C"])
        # Offsite link never visited; home visited once despite back-link.
        self.assertTrue(all(u.startswith(self.base) for u in spider.visited))
        self.assertEqual(spider.visited.count(self.base + "/"), 1)

    def test_max_depth_zero(self):
        spider = TitleSpider(start_urls=[self.base + "/"], max_depth=0)
        self.assertEqual([i["title"] for i in spider.run()], ["Home"])


if __name__ == "__main__":
    unittest.main()
