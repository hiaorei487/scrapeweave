import csv
import json
import tempfile
import unittest
from pathlib import Path

from scrapeweave import export_csv, export_items, export_json, export_jsonl

ITEMS = [{"title": "A", "price": 3}, {"title": "B", "price": 5, "tag": "new"}]


class ExportTests(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())

    def test_json(self):
        path = export_json(ITEMS, self.dir / "out.json")
        self.assertEqual(json.loads(path.read_text()), ITEMS)

    def test_jsonl(self):
        path = export_jsonl(ITEMS, self.dir / "out.jsonl")
        lines = path.read_text().strip().splitlines()
        self.assertEqual([json.loads(l) for l in lines], ITEMS)

    def test_csv_union_of_fields(self):
        path = export_csv(ITEMS, self.dir / "out.csv")
        with path.open() as fh:
            rows = list(csv.DictReader(fh))
        self.assertEqual(rows[0], {"title": "A", "price": "3", "tag": ""})
        self.assertEqual(rows[1]["tag"], "new")

    def test_dispatch_by_suffix_and_bad_format(self):
        export_items(ITEMS, self.dir / "auto.jsonl")
        self.assertTrue((self.dir / "auto.jsonl").exists())
        with self.assertRaises(ValueError):
            export_items(ITEMS, self.dir / "out.xml")


if __name__ == "__main__":
    unittest.main()
