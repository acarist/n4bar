"""Arayuzun duzenledigi ham config sozlugu (tomllib ciktisi) ve degisiklik bildirimi.

Config dosyasi oldugu gibi (tum alanlariyla) bir sozlukte tutulur; arayuz bu sozlugu yerinde
degistirir ve `touch()` ile dinleyicilere haber verir. Kaydederken tomlwrite.dumps ile yazilir.
"""
from __future__ import annotations

import copy
import os
import tomllib

from gi.repository import GObject

from .. import config as cfgmod
from ..tomlwrite import dumps

HEADER = ("n4bar yapilandirmasi  ->  ~/.config/n4bar/config.toml\n"
          "Bu dosya 'n4bar gui' ile yazildi; elle de duzenlenebilir.\n"
          "Degisiklikten sonra: systemctl --user restart n4bar")

DEFAULT_LEDS = ["#ff6a00", "#1e90ff", "#2ecc71", "#ffffff"]


def example_path() -> str:
    return os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
                        "config.example.toml")


class ConfigModel(GObject.Object):
    __gsignals__ = {
        "changed": (GObject.SignalFlags.RUN_FIRST, None, ()),        # veri degisti (yeniden ciz)
        "dirty-changed": (GObject.SignalFlags.RUN_FIRST, None, (bool,)),
        "reloaded": (GObject.SignalFlags.RUN_FIRST, None, ()),       # tum veri degisti (arayuzu yeniden kur)
    }

    def __init__(self, path: str | None = None):
        super().__init__()
        self.path = path or cfgmod.DEFAULT_PATH
        self.data: dict = {}
        self.dirty = False
        self.load_file(self.path)

    # ---------- yukleme / kaydetme ---------------------------------------
    def load_file(self, path: str | None = None) -> None:
        path = path or self.path
        raw: dict = {}
        if os.path.exists(path):
            with open(path, "rb") as f:
                raw = tomllib.load(f)
        self.set_data(raw)

    def set_data(self, raw: dict, dirty: bool = False) -> None:
        self.data = raw
        self._normalize()
        self._set_dirty(dirty)
        self.emit("reloaded")
        self.emit("changed")

    def _normalize(self) -> None:
        d = self.data
        d.setdefault("general", {})
        d.setdefault("strip", {}).setdefault("pages", [])
        if "keypages" not in d:
            d["keypages"] = [{"name": "Tuslar", "keys": d.pop("keys", [])}]
        d.setdefault("knobs", [])
        if not d["strip"]["pages"]:
            d["strip"]["pages"].append({"name": "Ana", "items": []})
        if not d["keypages"]:
            d["keypages"].append({"name": "Tuslar", "keys": []})
        for p in d["strip"]["pages"]:
            p.setdefault("items", [])
        for p in d["keypages"]:
            p.setdefault("keys", [])

    def to_toml(self) -> str:
        return dumps(self.data, header=HEADER)

    def save(self, path: str | None = None, backup: bool = True) -> str:
        path = path or self.path
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        if backup and os.path.exists(path):
            try:
                with open(path, "rb") as src, open(path + ".bak", "wb") as dst:
                    dst.write(src.read())
            except OSError:
                pass
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(self.to_toml())
        os.replace(tmp, path)
        if path == self.path:
            self._set_dirty(False)
        return path

    def build_config(self) -> cfgmod.Config:
        return cfgmod.from_dict(copy.deepcopy(self.data), self.path)

    # ---------- degisiklik -------------------------------------------------
    def touch(self) -> None:
        self._set_dirty(True)
        self.emit("changed")

    def _set_dirty(self, v: bool) -> None:
        if v != self.dirty:
            self.dirty = v
            self.emit("dirty-changed", v)

    # ---------- erisim -----------------------------------------------------
    @property
    def general(self) -> dict:
        return self.data.setdefault("general", {})

    def gen(self, key: str):
        return self.general.get(key, cfgmod.DEFAULT_GENERAL.get(key))

    @property
    def led_colors(self) -> list[str]:
        leds = self.data.setdefault("leds", {})
        cols = leds.setdefault("colors", list(DEFAULT_LEDS))
        while len(cols) < 4:
            cols.append("#000000")
        return cols

    @property
    def pages(self) -> list[dict]:
        return self.data["strip"]["pages"]

    @property
    def keypages(self) -> list[dict]:
        return self.data["keypages"]

    @property
    def knobs(self) -> list[dict]:
        return self.data["knobs"]

    def knob(self, index: int, create: bool = False) -> dict | None:
        for k in self.knobs:
            if int(k.get("index", 0)) == index:
                return k
        if create:
            k = {"index": index}
            self.knobs.append(k)
            self.knobs.sort(key=lambda x: int(x.get("index", 0)))
            return k
        return None

    def key(self, page: int, index: int) -> dict | None:
        for k in self.keypages[page]["keys"]:
            if int(k.get("index", 0)) == index:
                return k
        return None

    def set_key(self, page: int, index: int, value: dict | None) -> None:
        keys = self.keypages[page]["keys"]
        keys[:] = [k for k in keys if int(k.get("index", 0)) != index]
        if value is not None:
            value["index"] = index
            keys.append(value)
            keys.sort(key=lambda x: int(x.get("index", 0)))
        self.touch()

    def swap_keys(self, page: int, a: int, b: int) -> None:
        ka, kb = self.key(page, a), self.key(page, b)
        keys = self.keypages[page]["keys"]
        keys[:] = [k for k in keys if int(k.get("index", 0)) not in (a, b)]
        if ka is not None:
            ka = dict(ka); ka["index"] = b; keys.append(ka)
        if kb is not None:
            kb = dict(kb); kb["index"] = a; keys.append(kb)
        keys.sort(key=lambda x: int(x.get("index", 0)))
        self.touch()

    # ---------- sayfa listeleri -------------------------------------------
    def add_page(self, kind: str, name: str) -> int:
        lst = self.pages if kind == "strip" else self.keypages
        lst.append({"name": name, "items": []} if kind == "strip" else {"name": name, "keys": []})
        self.touch()
        return len(lst) - 1

    def remove_page(self, kind: str, idx: int) -> None:
        lst = self.pages if kind == "strip" else self.keypages
        if len(lst) <= 1:
            return
        del lst[idx]
        self.touch()

    def rename_page(self, kind: str, idx: int, name: str) -> None:
        lst = self.pages if kind == "strip" else self.keypages
        lst[idx]["name"] = name
        self.touch()

    def move_page(self, kind: str, idx: int, delta: int) -> int:
        lst = self.pages if kind == "strip" else self.keypages
        j = idx + delta
        if not 0 <= j < len(lst):
            return idx
        lst[idx], lst[j] = lst[j], lst[idx]
        self.touch()
        return j

    # ---------- serit karolari --------------------------------------------
    def strip_items(self, page: int) -> list[dict]:
        return self.pages[page]["items"]

    def insert_strip_item(self, page: int, pos: int | None, item: dict) -> int:
        items = self.strip_items(page)
        if pos is None or pos >= len(items):
            items.append(item)
            pos = len(items) - 1
        else:
            items.insert(pos, item)
        self.touch()
        return pos

    def move_strip_item(self, page: int, src: int, dst: int) -> int:
        items = self.strip_items(page)
        if src == dst or not 0 <= src < len(items):
            return src
        it = items.pop(src)
        if dst > src:
            dst -= 1
        dst = max(0, min(dst, len(items)))
        items.insert(dst, it)
        self.touch()
        return dst

    def remove_strip_item(self, page: int, idx: int) -> None:
        del self.strip_items(page)[idx]
        self.touch()
