"""Export scraped items to JSON, JSONL or CSV."""
from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Iterable, Mapping, Union

PathLike = Union[str, Path]


def export_json(items: Iterable[Mapping], path: PathLike) -> Path:
    path = Path(path)
    path.write_text(
        json.dumps(list(items), ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return path


def export_jsonl(items: Iterable[Mapping], path: PathLike) -> Path:
    path = Path(path)
    with path.open("w", encoding="utf-8") as fh:
        for item in items:
            fh.write(json.dumps(item, ensure_ascii=False) + "\n")
    return path


def export_csv(items: Iterable[Mapping], path: PathLike) -> Path:
    rows = list(items)
    path = Path(path)
    fieldnames: list[str] = []
    for row in rows:
        for key in row:
            if key not in fieldnames:
                fieldnames.append(key)
    with path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        if fieldnames:
            writer.writeheader()
            writer.writerows(rows)
    return path


_EXPORTERS = {"json": export_json, "jsonl": export_jsonl, "csv": export_csv}


def export_items(items: Iterable[Mapping], path: PathLike,
                 format: str | None = None) -> Path:
    """Export *items*; format is inferred from the file suffix if omitted."""
    fmt = (format or Path(path).suffix.lstrip(".")).lower()
    if fmt not in _EXPORTERS:
        raise ValueError(f"Unsupported export format: {fmt!r} (use json, jsonl or csv)")
    return _EXPORTERS[fmt](items, path)
