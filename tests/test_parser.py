import unittest

from scrapeweave import parse_html

HTML = """
<html><head><title>Demo</title></head><body>
  <div id="main" class="wrap lead">
    <h1 class="title big">Hello <span>World</span></h1>
    <ul class="items">
      <li class="item" data-sku="a1"><a href="/a">Apple</a></li>
      <li class="item hot" data-sku="b2"><a href="/b">Banana</a></li>
      <li class="item"><a href="/c">Cherry</a></li>
    </ul>
    <p data-note="x">A note</p>
  </div>
  <div class="wrap"><p class="title">Footer title</p></div>
</body></html>
"""


class SelectorTests(unittest.TestCase):
    def setUp(self):
        self.root = parse_html(HTML)

    def test_tag(self):
        self.assertEqual(len(self.root.css("li")), 3)

    def test_class(self):
        self.assertEqual(len(self.root.css(".item")), 3)
        self.assertEqual(len(self.root.css(".wrap")), 2)

    def test_id(self):
        el = self.root.css_first("#main")
        self.assertEqual(el.tag, "div")

    def test_tag_class(self):
        self.assertEqual(self.root.css_first("h1.title").text, "Hello World")
        self.assertEqual(self.root.css_first("p.title").text, "Footer title")

    def test_descendant(self):
        self.assertEqual(self.root.css("#main .title::text"), ["Hello World"])
        self.assertEqual(len(self.root.css("ul.items li a")), 3)

    def test_attribute_presence_and_value(self):
        self.assertEqual(len(self.root.css("[data-sku]")), 2)
        self.assertEqual(self.root.css_first('[data-sku="b2"]').text, "Banana")
        self.assertEqual(self.root.css_first("[data-note=x]").text, "A note")

    def test_text_and_attr_suffixes(self):
        self.assertEqual(self.root.css("li a::text"),
                         ["Apple", "Banana", "Cherry"])
        self.assertEqual(self.root.css("li a::attr(href)"),
                         ["/a", "/b", "/c"])

    def test_css_first_missing(self):
        self.assertIsNone(self.root.css_first(".nope"))

    def test_element_api(self):
        li = self.root.css_first("li.hot")
        self.assertEqual(li.attr("data-sku"), "b2")
        self.assertIsNone(li.attr("missing"))
        self.assertIn('class="item hot"', li.html)
        self.assertIn("Banana", li.html)

    def test_scoped_query(self):
        ul = self.root.css_first("ul")
        self.assertEqual(ul.css("a::text"), ["Apple", "Banana", "Cherry"])

    def test_invalid_selector(self):
        with self.assertRaises(ValueError):
            self.root.css("::text")


if __name__ == "__main__":
    unittest.main()
