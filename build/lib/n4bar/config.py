"""config.toml loading and defaults."""
from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass, field
from typing import Any

from .i18n import _

DEFAULT_PATH = os.path.expanduser("~/.config/n4bar/config.toml")
EXAMPLE_NAME = "config.example.toml"


def example_path() -> str:
    """config.example.toml: next to the sources in a checkout, or under share/n4bar when installed."""
    here = os.path.dirname(os.path.abspath(__file__))
    candidates = [os.path.join(os.path.dirname(here), EXAMPLE_NAME)]
    for d in os.environ.get("XDG_DATA_DIRS", "/usr/local/share:/usr/share").split(":"):
        if d:
            candidates.append(os.path.join(d, "n4bar", EXAMPLE_NAME))
    candidates += ["/usr/share/n4bar/" + EXAMPLE_NAME, "/usr/local/share/n4bar/" + EXAMPLE_NAME]
    for c in candidates:
        if os.path.exists(c):
            return c
    return candidates[0]


def ensure_default_config() -> bool:
    """Create ~/.config/n4bar/config.toml from the example on first run. Returns True if created."""
    if os.path.exists(DEFAULT_PATH):
        return False
    src = example_path()
    if not os.path.exists(src):
        return False
    os.makedirs(os.path.dirname(DEFAULT_PATH), exist_ok=True)
    with open(src, "rb") as f, open(DEFAULT_PATH, "wb") as out:
        out.write(f.read())
    return True

DEFAULT_GENERAL = {
    "brightness": 60,          # screen 0..100
    "led_brightness": 30,      # button LED 0..60
    "vibration": False,
    "page_flash_ms": 700,
    "tick_seconds": 1.0,
    "idle_seconds": 0,         # 0 = never dim
    "idle_brightness": 10,
    "swipe_next_page": "left", # next page when finger swipes left
    "theme": "dark",
}

THEMES = {
    "dark": {
        "bg": (14, 17, 23), "tile": (27, 34, 48), "tile_active": (52, 66, 94),
        "text": (240, 242, 246), "muted": (150, 160, 180), "accent": (88, 166, 255),
        "bar_bg": (40, 48, 64), "good": (63, 185, 80), "warn": (227, 179, 65), "bad": (248, 81, 73),
    },
    "light": {
        "bg": (236, 238, 242), "tile": (255, 255, 255), "tile_active": (205, 220, 245),
        "text": (20, 24, 32), "muted": (90, 98, 115), "accent": (9, 105, 218),
        "bar_bg": (210, 214, 222), "good": (26, 127, 55), "warn": (154, 103, 0), "bad": (207, 34, 46),
    },
}


@dataclass
class Item:
    type: str
    label: str = ""
    icon: str = ""
    width: int = 0
    opts: dict[str, Any] = field(default_factory=dict)   # type-specific fields
    on_tap: dict[str, Any] | None = None


@dataclass
class Page:
    name: str
    items: list[Item]


@dataclass
class KeyCfg:
    index: int
    label: str = ""
    icon: str = ""
    action: dict[str, Any] | None = None


@dataclass
class KeyPage:
    name: str
    keys: dict[int, KeyCfg]


@dataclass
class KnobCfg:
    index: int
    rotate_left: dict | None = None
    rotate_right: dict | None = None
    press: dict | None = None


@dataclass
class Config:
    general: dict
    theme: dict
    led_colors: list[tuple[int, int, int]]
    pages: list[Page]
    keypages: list[KeyPage]
    knobs: dict[int, KnobCfg]
    path: str

    @property
    def keys(self) -> dict[int, KeyCfg]:
        return self.keypages[0].keys if self.keypages else {}


def _hex(c: str) -> tuple[int, int, int]:
    c = c.lstrip("#")
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))  # type: ignore


def _item(d: dict) -> Item:
    d = dict(d)
    t = d.pop("type", "text")
    return Item(t, d.pop("label", ""), d.pop("icon", ""), int(d.pop("width", 0)), d, d.pop("on_tap", None))


def load(path: str | None = None) -> Config:
    path = path or DEFAULT_PATH
    raw: dict = {}
    if os.path.exists(path):
        with open(path, "rb") as f:
            raw = tomllib.load(f)
    return from_dict(raw, path)


def from_dict(raw: dict, path: str = DEFAULT_PATH) -> Config:
    """tomllib output (raw dict) -> Config. The GUI preview uses this too."""
    general = {**DEFAULT_GENERAL, **raw.get("general", {})}
    theme = dict(THEMES.get(general.get("theme", "dark"), THEMES["dark"]))
    for k, v in raw.get("theme", {}).items():
        theme[k] = _hex(v) if isinstance(v, str) else tuple(v)
    leds = raw.get("leds", {}).get("colors", ["#ff6a00", "#1e90ff", "#2ecc71", "#ffffff"])
    led_colors = [_hex(c) for c in leds][:4]
    while len(led_colors) < 4:
        led_colors.append((0, 0, 0))
    pages = [Page(p.get("name", _("Page {n}").format(n=i + 1)), [_item(it) for it in p.get("items", [])])
             for i, p in enumerate(raw.get("strip", {}).get("pages", []))]
    if not pages:
        pages = [Page(_("Main"), [Item("clock", width=240), Item("cpu"), Item("ram"), Item("volume", width=190)])]
    def _keys(lst):
        out = {}
        for k in lst:
            idx = int(k["index"])
            out[idx] = KeyCfg(idx, k.get("label", ""), k.get("icon", ""), k.get("action"))
        return out
    keypages = [KeyPage(p.get("name", _("Keys {n}").format(n=i + 1)), _keys(p.get("keys", [])))
                for i, p in enumerate(raw.get("keypages", []))]
    if not keypages:
        keypages = [KeyPage(_("Keys"), _keys(raw.get("keys", [])))]
    knobs = {}
    for k in raw.get("knobs", []):
        idx = int(k["index"])
        knobs[idx] = KnobCfg(idx, k.get("rotate_left"), k.get("rotate_right"), k.get("press"))
    if not knobs:
        knobs[1] = KnobCfg(1, {"type": "volume", "delta": -5}, {"type": "volume", "delta": 5}, {"type": "mute"})
        knobs[4] = KnobCfg(4, {"type": "page", "delta": -1}, {"type": "page", "delta": 1}, None)
    return Config(general, theme, led_colors, pages, keypages, knobs, path)
