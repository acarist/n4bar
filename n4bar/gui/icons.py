"""Simge dizini, simge dokulari ve kurulu .desktop uygulamalari (arayuz yardimcilari)."""
from __future__ import annotations

import os
import threading

from gi.repository import Gdk, GLib

from .. import render
from ..actions import DESKTOP_DIRS
from .preview import pil_to_texture

_names: list[str] | None = None
_lock = threading.Lock()
_tex_cache: dict[tuple, Gdk.Texture | None] = {}


def icon_names() -> list[str]:
    """Simge temalarindaki tum adlar (render._build_index ile ayni kaynak), sirali."""
    global _names
    with _lock:
        if _names is None:
            if render._icon_index is None:
                render._icon_index = render._build_index()
            _names = sorted(render._icon_index.keys())
        return _names


def warm_up_async() -> None:
    threading.Thread(target=icon_names, daemon=True).start()


def icon_texture(name: str, size: int = 48, color=(240, 242, 246)) -> Gdk.Texture | None:
    key = (name, size, color)
    if key not in _tex_cache:
        img = render.load_icon(name, size, color) if name else None
        _tex_cache[key] = pil_to_texture(img) if img is not None else None
    return _tex_cache[key]


def search_icons(query: str, limit: int = 160) -> list[str]:
    q = query.strip().lower()
    if not q:
        return []
    names = icon_names()
    starts = [n for n in names if n.lower().startswith(q)]
    contains = [n for n in names if q in n.lower() and not n.lower().startswith(q)]
    return (starts + contains)[:limit]


# ---------- .desktop uygulamalari -----------------------------------------
_apps: list[dict] | None = None


def _parse_desktop(path: str) -> dict | None:
    info = {"path": path}
    try:
        with open(path, errors="replace") as f:
            in_main = False
            for line in f:
                line = line.strip()
                if line.startswith("["):
                    in_main = line == "[Desktop Entry]"
                    continue
                if in_main and "=" in line:
                    k, v = line.split("=", 1)
                    k = k.strip()
                    if k in ("Name", "Icon", "Exec", "NoDisplay", "Hidden", "Comment", "GenericName", "Type") and k not in info:
                        info[k] = v.strip()
    except OSError:
        return None
    if info.get("Type", "Application") != "Application":
        return None
    if info.get("NoDisplay", "").lower() == "true" or info.get("Hidden", "").lower() == "true":
        return None
    return info


def desktop_apps() -> list[dict]:
    """Kurulu uygulamalar: [{id, Name, Icon, Comment, path}], ada gore sirali, id'ye gore tekil."""
    global _apps
    if _apps is None:
        seen: dict[str, dict] = {}
        for d in DESKTOP_DIRS:
            if not os.path.isdir(d):
                continue
            for fn in sorted(os.listdir(d)):
                if not fn.endswith(".desktop"):
                    continue
                app_id = fn[:-8]
                if app_id in seen:
                    continue
                info = _parse_desktop(os.path.join(d, fn))
                if info:
                    info["id"] = app_id
                    seen[app_id] = info
        _apps = sorted(seen.values(), key=lambda a: a.get("Name", a["id"]).lower())
    return _apps


def find_app(app_id: str) -> dict | None:
    for a in desktop_apps():
        if a["id"] == app_id:
            return a
    return None


def idle_batch(items, fn, batch: int = 6):
    """Uzun listeleri ana donguyu kilitlemeden parca parca isler."""
    it = iter(items)

    def step():
        for _ in range(batch):
            try:
                fn(next(it))
            except StopIteration:
                return False
        return True
    GLib.idle_add(step)
