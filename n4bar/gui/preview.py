"""Cihaz onizlemesi: servisle ayni cizici (App.render_strip / render_key), cihaza dokunmaz."""
from __future__ import annotations

from gi.repository import Gdk, GLib, Graphene, Gtk
from PIL import Image

from ..app import App, DEFAULT_WIDTHS, GAP, MARGIN, W, TILE_H, TILE_Y
from ..protocol import KEY_IMAGE_SIZE, STRIP_SIZE

USABLE = W - 2 * MARGIN   # 784 px: karolar + aralar buraya sigmali


def pil_to_texture(img: Image.Image) -> Gdk.Texture:
    rgba = img.convert("RGBA")
    w, h = rgba.size
    return Gdk.MemoryTexture.new(w, h, Gdk.MemoryFormat.R8G8B8A8, GLib.Bytes.new(rgba.tobytes()), w * 4)


class FixedPicture(Gtk.Widget):
    """Dokuyu tam olarak (w, h) piksel boyutunda cizer; Gtk.Picture gibi en-boy oranina gore buyumez."""

    def __init__(self, w: int, h: int):
        super().__init__()
        self._w, self._h = w, h
        self._tex: Gdk.Texture | None = None
        self.set_overflow(Gtk.Overflow.HIDDEN)

    def set_texture(self, tex: Gdk.Texture | None):
        self._tex = tex
        self.queue_draw()

    def get_texture(self):
        return self._tex

    def do_get_request_mode(self):
        return Gtk.SizeRequestMode.CONSTANT_SIZE

    def do_measure(self, orientation, for_size):
        v = self._w if orientation == Gtk.Orientation.HORIZONTAL else self._h
        return v, v, -1, -1

    def do_snapshot(self, snapshot):
        if self._tex is not None:
            snapshot.append_texture(self._tex, Graphene.Rect().init(0, 0, self.get_width(), self.get_height()))


def item_width(item: dict) -> int:
    return int(item.get("width") or DEFAULT_WIDTHS.get(item.get("type", "text"), 150))


def strip_layout(items: list[dict]) -> tuple[list[tuple[int, int, int] | None], int]:
    """App._layout ile ayni kural. Donus: her karo icin (x0, x1, w) ya da None (sigmadi), toplam genislik."""
    out, x, total = [], MARGIN, 0
    for i, it in enumerate(items):
        w = item_width(it)
        total += w + (GAP if i else 0)
        if x + w > W - MARGIN + 1:
            out.append(None)
            continue
        out.append((x, x + w, w))
        x += w + GAP
    return out, total


class Previewer:
    """Headless App uretir; ses/CPU/mikrofon gibi sistem saglayicilari paylasir ki her cizimde
    yeniden sorgulanmasin (icerideki zaman esikleri korunur)."""

    def __init__(self):
        self._shared = None

    def app_for(self, model) -> App:
        app = App(config=model.build_config(), headless=True)
        if self._shared is None:
            self._shared = (app.volume, app.stats, app.mic, app.camera, app.dnd)
        else:
            app.volume, app.stats, app.mic, app.camera, app.dnd = self._shared
        return app

    def render_strip(self, model, page: int) -> Image.Image:
        app = self.app_for(model)
        if not app.layouts:
            return Image.new("RGB", STRIP_SIZE, app.theme["bg"])
        app.page = max(0, min(page, len(app.layouts) - 1))
        return app.render_strip()

    def render_keys(self, model, keypage: int) -> dict[int, Image.Image]:
        app = self.app_for(model)
        page = app.cfg.keypages[keypage] if 0 <= keypage < len(app.cfg.keypages) else None
        out = {}
        for idx in range(1, 11):
            k = page.keys.get(idx) if page else None
            out[idx] = app.render_key(k)
        return out

    def render_key(self, model, keypage: int, index: int) -> Image.Image:
        app = self.app_for(model)
        page = app.cfg.keypages[keypage] if 0 <= keypage < len(app.cfg.keypages) else None
        return app.render_key(page.keys.get(index) if page else None)


__all__ = ["Previewer", "FixedPicture", "pil_to_texture", "strip_layout", "item_width", "USABLE",
           "KEY_IMAGE_SIZE", "STRIP_SIZE", "TILE_H", "TILE_Y", "GAP", "MARGIN", "W"]
