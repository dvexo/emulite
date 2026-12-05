"""The screen's UI elements, read from Android's own `uiautomator dump`.

    tree = phone.ui()
    node = tree.find(text="Sign in")
    if node:
        phone.tap(*node.center)
"""

import re
import xml.etree.ElementTree as ET

_BOUNDS = re.compile(r"\[(-?\d+),(-?\d+)\]\[(-?\d+),(-?\d+)\]")


class Node:
    """One element on the screen (a button, a text, a field ...)."""

    __slots__ = ("text", "resource_id", "desc", "cls", "package", "bounds", "clickable", "enabled", "checked", "focused", "scrollable", "password")

    def __init__(self, attrs):
        self.text = attrs.get("text", "")
        self.resource_id = attrs.get("resource-id", "")
        self.desc = attrs.get("content-desc", "")
        self.cls = attrs.get("class", "")
        self.package = attrs.get("package", "")
        self.bounds = parse_bounds(attrs.get("bounds", ""))
        flag = lambda k: attrs.get(k) == "true"  # noqa: E731
        self.clickable = flag("clickable")
        self.enabled = flag("enabled")
        self.checked = flag("checked")
        self.focused = flag("focused")
        self.scrollable = flag("scrollable")
        self.password = flag("password")

    @property
    def center(self):
        """(x, y) in the middle of the element: where a tap lands."""
        x1, y1, x2, y2 = self.bounds
        return (x1 + x2) // 2, (y1 + y2) // 2

    @property
    def label(self):
        """What the element shows: its text, else its description, else its id."""
        return self.text or self.desc or self.resource_id

    def matches(self, text=None, id=None, desc=None, cls=None, contains=False):
        """True if every given field matches. Text and desc compare without case;
        `contains=True` accepts a part of them. `id` may be the full resource id
        ("com.app:id/login") or just its last part ("login")."""

        def same(have, want):
            if want is None:
                return True
            have, want = have.casefold(), str(want).casefold()
            return want in have if contains else have == want

        if id is not None and self.resource_id != id and not self.resource_id.endswith(":id/" + id):
            return False
        if cls is not None and self.cls != cls and not self.cls.endswith("." + cls):
            return False
        return same(self.text, text) and same(self.desc, desc)

    def __repr__(self):
        return f"<Node {self.cls.rsplit('.', 1)[-1]} {self.label!r} {self.bounds}>"


def parse_bounds(s):
    """'[0,0][720,1184]' -> (0, 0, 720, 1184); (0, 0, 0, 0) if it cannot be read."""
    m = _BOUNDS.search(s or "")
    return tuple(int(v) for v in m.groups()) if m else (0, 0, 0, 0)


class UiTree:
    """All elements on the screen at the moment of the dump, in screen order."""

    def __init__(self, xml_text):
        self.xml = xml_text
        start = xml_text.find("<?xml")
        if start < 0:
            start = xml_text.find("<hierarchy")
        if start < 0:
            raise ValueError("not a uiautomator dump: " + xml_text[:200])
        root = ET.fromstring(xml_text[start:].strip())
        self.nodes = [Node(n.attrib) for n in root.iter("node")]

    def find_all(self, text=None, id=None, desc=None, cls=None, contains=False, clickable=None):
        """Every element that matches (see Node.matches)."""
        return [n for n in self.nodes if n.matches(text, id, desc, cls, contains) and (clickable is None or n.clickable == clickable)]

    def find(self, text=None, id=None, desc=None, cls=None, contains=False, clickable=None):
        """The first element that matches, or None."""
        found = self.find_all(text, id, desc, cls, contains, clickable)
        return found[0] if found else None

    def texts(self):
        """Every text and description shown, in screen order (handy to see what is there)."""
        return [n.label for n in self.nodes if n.text or n.desc]

    def __len__(self):
        return len(self.nodes)

    def __iter__(self):
        return iter(self.nodes)
