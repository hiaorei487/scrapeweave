"""ScrapeWeave — a small, dependency-free web scraping toolkit."""
from .client import Fetcher, FetchError, Response
from .export import export_csv, export_items, export_json, export_jsonl
from .parser import Element, parse_html
from .spider import Spider

__version__ = "0.1.0"
__all__ = [
    "Fetcher", "FetchError", "Response",
    "Element", "parse_html", "Spider",
    "export_items", "export_json", "export_jsonl", "export_csv",
    "__version__",
]
