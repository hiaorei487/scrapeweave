import io
import unittest
import urllib.error

from scrapeweave import Fetcher, FetchError


class FakeResponse(io.BytesIO):
    def __init__(self, body=b"<title>ok</title>", status=200, url="http://x.test/"):
        super().__init__(body)
        self.status = status
        self._url = url
        self.headers = {"Content-Type": "text/html; charset=utf-8"}

    def geturl(self):
        return self._url

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


class FakeOpener:
    def __init__(self, outcomes, seen):
        self.outcomes = outcomes
        self.seen = seen

    def open(self, request, timeout=None):
        self.seen.append(request)
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


def make_fetcher(outcomes, seen, **kw):
    kw.setdefault("sleep", lambda s: seen.append(("sleep", s)))
    return Fetcher(opener_factory=lambda proxy: FakeOpener(outcomes, seen), **kw)


class RotationTests(unittest.TestCase):
    def test_user_agent_rotation(self):
        f = Fetcher(user_agents=["UA-1", "UA-2"])
        self.assertEqual([f.next_user_agent() for _ in range(3)],
                         ["UA-1", "UA-2", "UA-1"])

    def test_proxy_rotation_and_normalisation(self):
        f = Fetcher(proxies=["proxy-a:8080", "https://proxy-b:8443"])
        self.assertEqual([f.next_proxy() for _ in range(3)],
                         ["http://proxy-a:8080", "https://proxy-b:8443",
                          "http://proxy-a:8080"])

    def test_no_proxies(self):
        self.assertIsNone(Fetcher().next_proxy())

    def test_proxy_passed_to_opener(self):
        seen, proxies = [], []
        outcomes = [FakeResponse(), FakeResponse()]
        f = Fetcher(proxies=["p1:80", "p2:80"], sleep=lambda s: None,
                    opener_factory=lambda p: (proxies.append(p),
                                              FakeOpener(outcomes, seen))[1])
        f.get("http://x.test/")
        f.get("http://x.test/")
        self.assertEqual(proxies, ["http://p1:80", "http://p2:80"])


class RetryTests(unittest.TestCase):
    def test_retries_then_succeeds_with_backoff(self):
        seen = []
        outcomes = [urllib.error.URLError("boom"),
                    urllib.error.URLError("boom"),
                    FakeResponse()]
        f = make_fetcher(outcomes, seen, retries=3, backoff_factor=0.5)
        resp = f.get("http://x.test/")
        self.assertEqual(resp.status, 200)
        self.assertEqual(resp.css_first("title::text"), "ok")
        sleeps = [entry[1] for entry in seen if isinstance(entry, tuple)]
        self.assertEqual(sleeps, [0.5, 1.0])

    def test_gives_up_after_retries(self):
        seen = []
        outcomes = [urllib.error.URLError("down")] * 3
        f = make_fetcher(outcomes, seen, retries=2, backoff_factor=0)
        with self.assertRaises(FetchError):
            f.get("http://x.test/")

    def test_non_retryable_http_error_returned(self):
        seen = []
        err = urllib.error.HTTPError(
            "http://x.test/missing", 404, "Not Found", {}, io.BytesIO(b"nope"))
        f = make_fetcher([err], seen, retries=3)
        resp = f.get("http://x.test/missing")
        self.assertEqual(resp.status, 404)
        self.assertEqual(resp.text, "nope")

    def test_retryable_http_error_retried(self):
        seen = []
        err = urllib.error.HTTPError(
            "http://x.test/", 503, "Busy", {}, io.BytesIO(b""))
        f = make_fetcher([err, FakeResponse()], seen, retries=1,
                         backoff_factor=0)
        self.assertEqual(f.get("http://x.test/").status, 200)

    def test_custom_headers(self):
        seen = []
        f = make_fetcher([FakeResponse()], seen,
                         headers={"X-Test": "1"}, user_agents=["UA-X"])
        f.get("http://x.test/", headers={"X-Extra": "2"})
        req = seen[0]
        self.assertEqual(req.get_header("X-test"), "1")
        self.assertEqual(req.get_header("X-extra"), "2")
        self.assertEqual(req.get_header("User-agent"), "UA-X")


if __name__ == "__main__":
    unittest.main()
