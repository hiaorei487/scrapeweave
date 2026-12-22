"""A small DOM built on :mod:`html.parser` plus a CSS selector subset.

Supported selectors: ``tag``, ``.class``, ``#id``, ``tag.class``,
descendant combinators (whitespace), ``[attr]`` and ``[attr=value]``.
Two pseudo suffixes are understood: ``::text`` returns the matched
elements' text and ``::attr(name)`` returns an attribute value.
"""
from __future__ import annotations

import html as _html
import re
from html.parser import HTMLParser
from typing import Iterator, Optional, Union

VOID_TAGS = {
    "area", "base", "br", "col", "embed", "hr", "img", "input",
    "link", "meta", "param", "source", "track", "wbr",
}

QueryResult = Union["Element", str]


class Element:
    """One node in the parsed tree."""

    __slots__ = ("tag", "attrs", "children", "parent")

    def __init__(self, tag: str, attrs: Optional[dict] = None,
                 parent: Optional["Element"] = None):
        self.tag = tag.lower()
        self.attrs = dict(attrs or {})
        self.children: list = []  # Element | str
        self.parent = parent

    # -- content -----------------------------------------------------
    @property
    def text(self) -> str:
        """All descendant text, whitespace-normalised."""
        parts: list[str] = []
        self._collect_text(parts)
        return " ".join(" ".join(parts).split())

    def _collect_text(self, parts: list[str]) -> None:
        for child in self.children:
            if isinstance(child, str):
                parts.append(child)
            else:
                child._collect_text(parts)

    def attr(self, name: str, default: Optional[str] = None) -> Optional[str]:
        return self.attrs.get(name.lower(), default)

    @property
    def html(self) -> str:
        """Serialise this element (including itself) back to HTML."""
        attrs = "".join(
            f' {k}="{_html.escape(v, quote=True)}"' if v is not None else f" {k}"
            for k, v in self.attrs.items()
        )
        if self.tag in VOID_TAGS:
            return f"<{self.tag}{attrs}>"
        inner = "".join(
            _html.escape(c) if isinstance(c, str) else c.html
            for c in self.children
        )
        return f"<{self.tag}{attrs}>{inner}</{self.tag}>"

    # -- traversal ---------------------------------------------------
    def iter_elements(self) -> Iterator["Element"]:
        """Yield every descendant element in document order."""
        for child in self.children:
            if isinstance(child, Element):
                yield child
                yield from child.iter_elements()

    def css(self, selector: str) -> list:
        return _query(self, selector)

    def css_first(self, selector: str):
        results = _query(self, selector)
        return results[0] if results else None

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"<Element {self.tag} {self.attrs!r}>"


class _TreeBuilder(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.root = Element("[document]")
        self._stack = [self.root]

    def handle_starttag(self, tag, attrs):
        el = Element(tag, dict(attrs), parent=self._stack[-1])
        self._stack[-1].children.append(el)
        if tag not in VOID_TAGS:
            self._stack.append(el)

    def handle_startendtag(self, tag, attrs):
        el = Element(tag, dict(attrs), parent=self._stack[-1])
        self._stack[-1].children.append(el)

    def handle_endtag(self, tag):
        for i in range(len(self._stack) - 1, 0, -1):
            if self._stack[i].tag == tag:
                del self._stack[i:]
                return

    def handle_data(self, data):
        if data:
            self._stack[-1].children.append(data)


def parse_html(markup: str) -> Element:
    """Parse an HTML string and return the document root element."""
    builder = _TreeBuilder()
    builder.feed(markup)
    builder.close()
    return builder.root


# -- selector engine -------------------------------------------------

_SIMPLE_RE = re.compile(
    r"^(?P<tag>[a-zA-Z][\w-]*|\*)?(?P<rest>(?:[#.][\w-]+|\[[^\]]+\])*)$"
)
_PART_RE = re.compile(r"([#.])([\w-]+)|\[([\w-]+)(?:\s*=\s*(?:\"([^\"]*)\"|'([^']*)'|([^\]\s]+)))?\]")


def _split_descendants(selector: str) -> list[str]:
    parts, buf, depth, quote = [], [], 0, None
    for ch in selector.strip():
        if quote:
            buf.append(ch)
            if ch == quote:
                quote = None
        elif ch in "\"'":
            quote = ch
            buf.append(ch)
        elif ch == "[":
            depth += 1
            buf.append(ch)
        elif ch == "]":
            depth -= 1
            buf.append(ch)
        elif ch.isspace() and depth == 0:
            if buf:
                parts.append("".join(buf))
                buf = []
        else:
            buf.append(ch)
    if buf:
        parts.append("".join(buf))
    return parts


def _parse_simple(selector: str):
    m = _SIMPLE_RE.match(selector)
    if not m or (not m.group("tag") and not m.group("rest")):
        raise ValueError(f"Unsupported selector: {selector!r}")
    tag = m.group("tag")
    tag = None if tag in (None, "*") else tag.lower()
    id_value, classes, attrs = None, [], []
    for part in _PART_RE.finditer(m.group("rest") or ""):
        if part.group(1) == "#":
            id_value = part.group(2)
        elif part.group(1) == ".":
            classes.append(part.group(2))
        else:
            value = part.group(4) or part.group(5) or part.group(6)
            attrs.append((part.group(3).lower(), value))
    return tag, id_value, classes, attrs


def _matches(el: Element, simple) -> bool:
    tag, id_value, classes, attrs = simple
    if tag and el.tag != tag:
        return False
    if id_value is not None and el.attrs.get("id") != id_value:
        return False
    el_classes = (el.attrs.get("class") or "").split()
    if any(c not in el_classes for c in classes):
        return False
    for name, value in attrs:
        if name not in el.attrs:
            return False
        if value is not None and el.attrs.get(name) != value:
            return False
    return True


def _matches_chain(el: Element, chain: list) -> bool:
    if not _matches(el, chain[-1]):
        return False
    ancestor = el.parent
    for simple in reversed(chain[:-1]):
        while ancestor is not None and not _matches(ancestor, simple):
            ancestor = ancestor.parent
        if ancestor is None:
            return False
        ancestor = ancestor.parent
    return True


def _query(root: Element, selector: str) -> list:
    selector = selector.strip()
    mode, attr_name = "element", None
    if selector.endswith("::text"):
        mode, selector = "text", selector[: -len("::text")].strip()
    else:
        m = re.search(r"::attr\(\s*([\w-]+)\s*\)$", selector)
        if m:
            mode, attr_name = "attr", m.group(1).lower()
            selector = selector[: m.start()].strip()
    if not selector:
        raise ValueError("Selector is empty")
    chain = [_parse_simple(p) for p in _split_descendants(selector)]
    matched = [el for el in root.iter_elements() if _matches_chain(el, chain)]
    if mode == "text":
        return [el.text for el in matched]
    if mode == "attr":
        return [el.attrs[attr_name] for el in matched if attr_name in el.attrs]
    return matched
