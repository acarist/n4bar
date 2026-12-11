"""Cihaz gorunumu: tus sayfasi secici + 2x5 tus izgarasi, serit sayfasi + 800x148 onizleme, 4 dugme.

Secim: ("key", sayfa, 1..10) | ("strip", sayfa, karo_idx) | ("knob", 1..4) | None
Surukleme verileri: "palette:<id>" (paletten), "key:<idx>" (tus tasima), "strip:<idx>" (karo sirasi).
"""
from __future__ import annotations

import math

from gi.repository import Gdk, GLib, GObject, Gtk

from .icons import icon_texture
from .palette import DND_PALETTE
from .preview import (Previewer, FixedPicture, pil_to_texture, strip_layout, item_width, USABLE, TILE_H, TILE_Y, W, STRIP_SIZE)
from .spec import (ACTIONS, WIDGETS, WIDGET_TYPES, STRIP_ACTION_TYPES, new_action, new_strip_item,
                   palette_entry, summarize, type_label)
from .util import ask_text, confirm, clear_children, hex_to_rgba

DND_KEY = "key:"
DND_STRIP = "strip:"
STRIP_SCALE = 0.8          # 800x148 -> 640x118 (pencereye sigsin diye)


def _drop_target(on_drop, on_enter=None):
    t = Gtk.DropTarget.new(GObject.TYPE_STRING, Gdk.DragAction.COPY | Gdk.DragAction.MOVE)

    def enter(target, x, y):
        w = target.get_widget()
        w.add_css_class("drop-hover")
        return Gdk.DragAction.COPY

    def leave(target):
        target.get_widget().remove_css_class("drop-hover")

    def drop(target, value, x, y):
        target.get_widget().remove_css_class("drop-hover")
        return bool(on_drop(str(value), x, y))
    t.connect("enter", enter)
    t.connect("leave", leave)
    t.connect("drop", drop)
    return t


def _drag_source(value_fn, widget):
    src = Gtk.DragSource(actions=Gdk.DragAction.MOVE)
    src.connect("prepare", lambda s, x, y: Gdk.ContentProvider.new_for_value(value_fn()))
    src.connect("drag-begin", lambda s, d: s.set_icon(Gtk.WidgetPaintable.new(widget), 20, 20))
    return src


# ---------------------------------------------------------------- sayfa cubugu
class PageBar(Gtk.Box):
    """'Tuş sayfası: [▾] + − ✎ ◂ ▸' satiri. `changed` sinyali: secili sayfa indeksi degisti."""
    __gsignals__ = {"changed": (GObject.SignalFlags.RUN_FIRST, None, (int,))}

    def __init__(self, model, kind: str, title: str):
        super().__init__(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self.model, self.kind = model, kind
        self.current = 0
        self._updating = False
        lbl = Gtk.Label(label=title)
        lbl.add_css_class("heading")
        self.append(lbl)
        self.store = Gtk.StringList()
        self.dropdown = Gtk.DropDown(model=self.store)
        self.dropdown.set_size_request(180, -1)
        self.dropdown.connect("notify::selected", self._on_selected)
        self.append(self.dropdown)
        for icon, tip, cb in [("list-add-symbolic", "Yeni sayfa", self._add),
                              ("document-edit-symbolic", "Yeniden adlandır", self._rename),
                              ("go-previous-symbolic", "Sola taşı", lambda *_: self._move(-1)),
                              ("go-next-symbolic", "Sağa taşı", lambda *_: self._move(1)),
                              ("user-trash-symbolic", "Sayfayı sil", self._remove)]:
            b = Gtk.Button(icon_name=icon, tooltip_text=tip)
            b.add_css_class("flat")
            b.connect("clicked", cb)
            self.append(b)
        self.rebuild()

    def _pages(self):
        return self.model.pages if self.kind == "strip" else self.model.keypages

    def rebuild(self, select: int | None = None):
        self._updating = True
        names = [p.get("name", f"Sayfa {i + 1}") for i, p in enumerate(self._pages())]
        self.store.splice(0, self.store.get_n_items(), names)
        if select is not None:
            self.current = select
        self.current = max(0, min(self.current, len(names) - 1))
        self.dropdown.set_selected(self.current)
        self._updating = False

    def _on_selected(self, *_):
        if self._updating:
            return
        sel = self.dropdown.get_selected()
        if sel != Gtk.INVALID_LIST_POSITION and sel != self.current:
            self.current = sel
            self.emit("changed", sel)

    def _add(self, *_):
        def ok(name):
            idx = self.model.add_page(self.kind, name)
            self.rebuild(idx)
            self.emit("changed", idx)
        ask_text(self, "Yeni sayfa", "Sayfa adı:", "Yeni sayfa", ok, "Ekle")

    def _rename(self, *_):
        p = self._pages()[self.current]

        def ok(name):
            self.model.rename_page(self.kind, self.current, name)
            self.rebuild()
        ask_text(self, "Sayfayı yeniden adlandır", "", p.get("name", ""), ok)

    def _move(self, delta):
        j = self.model.move_page(self.kind, self.current, delta)
        self.rebuild(j)
        self.emit("changed", j)

    def _remove(self, *_):
        if len(self._pages()) <= 1:
            return
        p = self._pages()[self.current]

        def ok():
            self.model.remove_page(self.kind, self.current)
            self.rebuild()
            self.emit("changed", self.current)
        confirm(self, "Sayfa silinsin mi?", f"“{p.get('name', '')}” sayfası ve içindekiler silinecek.", "Sil", ok, destructive=True)


# ---------------------------------------------------------------- tus karosu
class KeyTile(Gtk.Button):
    def __init__(self, index: int, view: "DeviceView"):
        super().__init__()
        self.index, self.view = index, view
        self.add_css_class("key-tile")
        self.set_tooltip_text(f"Tuş {index}")
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        self.pic = FixedPicture(112, 112)
        self.pic.add_css_class("key-pic")
        box.append(self.pic)
        num = Gtk.Label(label=str(index))
        num.add_css_class("key-index")
        box.append(num)
        self.set_child(box)
        self.connect("clicked", lambda *_: view.select(("key", view.keypage, index)))
        self.add_controller(_drag_source(lambda: DND_KEY + str(index), self))
        self.add_controller(_drop_target(self._drop))

    def _drop(self, value, x, y):
        return self.view.drop_on_key(self.index, value)


# ---------------------------------------------------------------- serit karosu (overlay dugmesi)
class StripTile(Gtk.Button):
    def __init__(self, idx: int, item: dict, view: "DeviceView", width: int):
        super().__init__()
        self.idx, self.view = idx, view
        self.add_css_class("strip-tile")
        if item.get("type") == "spacer":
            self.add_css_class("spacer")
        self.set_size_request(round(width * STRIP_SCALE), round(TILE_H * STRIP_SCALE))
        self.set_tooltip_text(f"{type_label(item.get('type', ''))} · {item_width(item)} px")
        self.connect("clicked", lambda *_: view.select(("strip", view.page, idx)))
        self.add_controller(_drag_source(lambda: DND_STRIP + str(idx), self))
        self.add_controller(_drop_target(self._drop))

    def _drop(self, value, x, y):
        w = self.get_width() or 1
        pos = self.idx if x < w / 2 else self.idx + 1
        return self.view.drop_on_strip(pos, value)


# ---------------------------------------------------------------- dugme
class KnobTile(Gtk.Button):
    def __init__(self, index: int, view: "DeviceView"):
        super().__init__()
        self.index, self.view = index, view
        self.color = "#ffffff"
        self.add_css_class("knob-tile")
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        self.area = Gtk.DrawingArea(content_width=64, content_height=64, halign=Gtk.Align.CENTER)
        self.area.set_draw_func(self._draw)
        box.append(self.area)
        t = Gtk.Label(label=f"Düğme {index}")
        t.add_css_class("heading")
        box.append(t)
        self.summary = Gtk.Label(label="", justify=Gtk.Justification.CENTER, wrap=True, max_width_chars=22)
        self.summary.add_css_class("caption"); self.summary.add_css_class("dim-label")
        box.append(self.summary)
        self.set_child(box)
        self.connect("clicked", lambda *_: view.select(("knob", index)))

    def _draw(self, area, cr, w, h):
        c = hex_to_rgba(self.color)
        cx, cy, r = w / 2, h / 2, min(w, h) / 2 - 2
        cr.set_source_rgba(c.red, c.green, c.blue, 0.9)
        cr.arc(cx, cy, r, 0, 2 * math.pi); cr.fill()
        cr.set_source_rgba(0.12, 0.13, 0.16, 1)
        cr.arc(cx, cy, r - 5, 0, 2 * math.pi); cr.fill()
        cr.set_source_rgba(0.85, 0.85, 0.88, 1)
        cr.set_line_width(3)
        cr.move_to(cx, cy - r + 10); cr.line_to(cx, cy - r + 20); cr.stroke()

    def update(self, knob: dict | None, color: str):
        self.color = color
        self.area.queue_draw()
        if not knob:
            self.summary.set_text("Atanmamış")
            return
        parts = [f"◂ {summarize(knob.get('rotate_left'))}", f"▸ {summarize(knob.get('rotate_right'))}",
                 f"● {summarize(knob.get('press'))}"]
        self.summary.set_text("\n".join(parts))


# ---------------------------------------------------------------- cihaz gorunumu
class DeviceView(Gtk.Box):
    __gsignals__ = {
        "selection-changed": (GObject.SignalFlags.RUN_FIRST, None, ()),
        "message": (GObject.SignalFlags.RUN_FIRST, None, (str,)),
    }

    def __init__(self, model):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=14,
                         margin_top=12, margin_bottom=12, margin_start=14, margin_end=14)
        self.model = model
        self.previewer = Previewer()
        self.selection = None
        self.keypage = 0
        self.page = 0
        self._refresh_pending = False
        self._strip_tiles: list[StripTile] = []

        # --- tuslar
        self.key_bar = PageBar(model, "keys", "Tuş sayfası")
        self.key_bar.connect("changed", self._on_keypage)
        self.append(self.key_bar)
        grid_wrap = Gtk.Box(halign=Gtk.Align.CENTER)
        grid_wrap.add_css_class("device-bg")
        self.grid = Gtk.Grid(row_spacing=10, column_spacing=10, margin_top=12, margin_bottom=12, margin_start=14, margin_end=14)
        self.key_tiles: dict[int, KeyTile] = {}
        for idx in range(1, 11):
            t = KeyTile(idx, self)
            self.key_tiles[idx] = t
            self.grid.attach(t, (idx - 1) % 5, (idx - 1) // 5, 1, 1)
        grid_wrap.append(self.grid)
        self.append(grid_wrap)

        # --- serit
        self.strip_bar = PageBar(model, "strip", "Şerit sayfası")
        self.strip_bar.connect("changed", self._on_page)
        strip_head = Gtk.Box(spacing=8)
        strip_head.append(self.strip_bar)
        add = Gtk.MenuButton(icon_name="list-add-symbolic", tooltip_text="Şeride karo ekle")
        add.add_css_class("flat")
        add.set_popover(self._build_add_popover())
        strip_head.append(add)
        spacer = Gtk.Box(hexpand=True)
        strip_head.append(spacer)
        self.usage_label = Gtk.Label(label="")
        self.usage_label.add_css_class("caption")
        strip_head.append(self.usage_label)
        self.usage_bar = Gtk.ProgressBar(valign=Gtk.Align.CENTER)
        self.usage_bar.set_size_request(120, -1)
        strip_head.append(self.usage_bar)
        self.append(strip_head)

        self.strip_size = (round(STRIP_SIZE[0] * STRIP_SCALE), round(STRIP_SIZE[1] * STRIP_SCALE))
        self.strip_pic = FixedPicture(*self.strip_size)
        self.strip_pic.add_css_class("strip-frame")
        self.strip_fixed = Gtk.Fixed()
        self.strip_overlay = Gtk.Overlay(child=self.strip_pic, halign=Gtk.Align.CENTER)
        self.strip_overlay.add_overlay(self.strip_fixed)
        self.strip_overlay.add_css_class("strip-overlay")
        self.strip_overlay.add_controller(_drop_target(lambda v, x, y: self.drop_on_strip(None, v)))
        bg_click = Gtk.GestureClick()
        bg_click.connect("released", lambda *_: self.select(("strippage", self.page)))
        self.strip_pic.add_controller(bg_click)
        self.append(self.strip_overlay)

        self.overflow = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, column_spacing=6, row_spacing=4,
                                    halign=Gtk.Align.CENTER, max_children_per_line=6, homogeneous=False)
        self.overflow.set_size_request(-1, 0)
        self.append(self.overflow)

        # --- dugmeler
        knob_row = Gtk.Box(spacing=12, halign=Gtk.Align.CENTER)
        self.knob_tiles: dict[int, KnobTile] = {}
        for i in range(1, 5):
            k = KnobTile(i, self)
            self.knob_tiles[i] = k
            knob_row.append(k)
        self.append(knob_row)

        model.connect("changed", lambda *_: self.schedule_refresh())
        model.connect("reloaded", self._on_reloaded)
        GLib.timeout_add_seconds(2, self._tick)
        self.schedule_refresh()

    # ---------- sayfa degisimi
    def _on_keypage(self, bar, idx):
        self.keypage = idx
        self.select(None)
        self.schedule_refresh()

    def _on_page(self, bar, idx):
        self.page = idx
        self.select(None)
        self.schedule_refresh()

    def _on_reloaded(self, *_):
        self.keypage = self.page = 0
        self.key_bar.rebuild(0)
        self.strip_bar.rebuild(0)
        self.select(None)

    def _build_add_popover(self):
        pop = Gtk.Popover()
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        for cat, ids in (("Bileşenler", list(WIDGETS)), ("Eylemler", STRIP_ACTION_TYPES)):
            h = Gtk.Label(label=cat, xalign=0, margin_top=4, margin_bottom=2)
            h.add_css_class("heading")
            box.append(h)
            for pid in ids:
                spec = palette_entry(pid)
                b = Gtk.Button(child=Gtk.Box(spacing=8))
                b.get_child().append(Gtk.Image.new_from_icon_name(spec["icon"]))
                b.get_child().append(Gtk.Label(label=spec["label"], xalign=0))
                b.add_css_class("flat")
                b.connect("clicked", lambda _b, p=pid: (pop.popdown(), self.drop_on_strip(None, DND_PALETTE + p)))
                box.append(b)
        sw = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, propagate_natural_height=True, max_content_height=480)
        sw.set_child(box)
        pop.set_child(sw)
        return pop

    # ---------- secim
    def select(self, sel):
        self.selection = sel
        for idx, t in self.key_tiles.items():
            t.remove_css_class("selected")
        for t in self._strip_tiles:
            t.remove_css_class("selected")
        for t in self.knob_tiles.values():
            t.remove_css_class("selected")
        if sel and sel[0] == "key":
            self.key_tiles[sel[2]].add_css_class("selected")
        elif sel and sel[0] == "strip":
            for t in self._strip_tiles:
                if t.idx == sel[2]:
                    t.add_css_class("selected")
        elif sel and sel[0] == "knob":
            self.knob_tiles[sel[1]].add_css_class("selected")
        self.emit("selection-changed")

    def reselect(self):
        """Model degistikten sonra secimi (ayni koordinatlarla) tazeler."""
        self.select(self.selection)

    # ---------- surukle-birak hedefleri
    def drop_on_key(self, index: int, value: str) -> bool:
        if value.startswith(DND_PALETTE):
            pid = value[len(DND_PALETTE):]
            if pid not in ACTIONS:
                self.emit("message", "Şerit bileşenleri tuşa atanamaz; şeride bırakın.")
                return False
            self.model.set_key(self.keypage, index, {"action": new_action(pid)})
            self.select(("key", self.keypage, index))
            return True
        if value.startswith(DND_KEY):
            src = int(value[len(DND_KEY):])
            if src != index:
                self.model.swap_keys(self.keypage, src, index)
                self.select(("key", self.keypage, index))
            return True
        if value.startswith(DND_STRIP):
            self.emit("message", "Şerit karosu tuşa taşınamaz.")
        return False

    def drop_on_strip(self, pos: int | None, value: str) -> bool:
        if value.startswith(DND_PALETTE):
            pid = value[len(DND_PALETTE):]
            if pid == "volume":
                self.emit("message", "Şeritte “Ses ±” eylemi yok; “Ses göstergesi” ekleyin (dokununca sessize alır).")
                return False
            if palette_entry(pid) is None:
                return False
            item = new_strip_item(pid)
            i = self.model.insert_strip_item(self.page, pos, item)
            self.select(("strip", self.page, i))
            return True
        if value.startswith(DND_STRIP):
            src = int(value[len(DND_STRIP):])
            n = len(self.model.strip_items(self.page))
            dst = n if pos is None else pos
            j = self.model.move_strip_item(self.page, src, dst)
            self.select(("strip", self.page, j))
            return True
        if value.startswith(DND_KEY):
            src = int(value[len(DND_KEY):])
            k = self.model.key(self.keypage, src)
            if not k or not k.get("action"):
                return False
            a = k["action"]
            if a.get("type") == "volume":
                self.emit("message", "“Ses ±” eylemi şeride konamaz.")
                return False
            item = {"type": a.get("type", "none"), **{x: y for x, y in a.items() if x != "type"}}
            if k.get("label"):
                item["label"] = k["label"]
            if k.get("icon"):
                item["icon"] = k["icon"]
            item["width"] = item_width(item)
            i = self.model.insert_strip_item(self.page, pos, item)
            self.select(("strip", self.page, i))
            return True
        return False

    # ---------- cizim
    def schedule_refresh(self):
        if not self._refresh_pending:
            self._refresh_pending = True
            GLib.idle_add(self._refresh)

    def _tick(self):
        if self.get_mapped():
            self._refresh_strip_picture()
        return True

    def _refresh(self):
        self._refresh_pending = False
        self.keypage = max(0, min(self.keypage, len(self.model.keypages) - 1))
        self.page = max(0, min(self.page, len(self.model.pages) - 1))
        try:
            imgs = self.previewer.render_keys(self.model, self.keypage)
            for idx, img in imgs.items():
                self.key_tiles[idx].pic.set_texture(pil_to_texture(img))
                k = self.model.key(self.keypage, idx)
                self.key_tiles[idx].set_tooltip_text(f"Tuş {idx}: {summarize((k or {}).get('action'))}")
        except Exception as e:  # noqa: BLE001
            self.emit("message", f"Tuş önizlemesi çizilemedi: {e}")
        self._refresh_strip_picture()
        self._rebuild_strip_tiles()
        cols = self.model.led_colors
        for i, t in self.knob_tiles.items():
            t.update(self.model.knob(i), cols[i - 1] if i - 1 < len(cols) else "#ffffff")
        return False

    def _refresh_strip_picture(self):
        try:
            img = self.previewer.render_strip(self.model, self.page)
            if STRIP_SCALE != 1:
                from PIL import Image
                img = img.resize(self.strip_size, Image.LANCZOS)
            self.strip_pic.set_texture(pil_to_texture(img))
        except Exception as e:  # noqa: BLE001
            self.emit("message", f"Şerit önizlemesi çizilemedi: {e}")

    def _rebuild_strip_tiles(self):
        clear_children(self.strip_fixed)
        clear_children(self.overflow)
        self._strip_tiles = []
        items = self.model.strip_items(self.page)
        layout, total = strip_layout(items)
        skipped = 0
        for idx, (it, lo) in enumerate(zip(items, layout)):
            if lo is None:
                skipped += 1
                chip = Gtk.Button(label=f"⚠ {type_label(it.get('type', ''))} ({item_width(it)} px) sığmadı")
                chip.add_css_class("overflow-chip"); chip.add_css_class("error")
                chip.connect("clicked", lambda _b, i=idx: self.select(("strip", self.page, i)))
                chip.idx = idx
                self.overflow.append(chip)
                continue
            x0, x1, w = lo
            tile = StripTile(idx, it, self, w)
            self.strip_fixed.put(tile, round(x0 * STRIP_SCALE), round(TILE_Y * STRIP_SCALE))
            self._strip_tiles.append(tile)
        if skipped:
            lbl = Gtk.Label(label="Sığmayan karolar cihazda gösterilmez; genişlikleri azaltın ya da başka sayfaya taşıyın.",
                            wrap=True, max_width_chars=70, justify=Gtk.Justification.CENTER)
            lbl.add_css_class("caption"); lbl.add_css_class("dim-label")
            self.overflow.append(lbl)
        self.usage_label.set_text(f"{total} / {USABLE} px")
        self.usage_bar.set_fraction(min(1.0, total / USABLE))
        if total > USABLE:
            self.usage_label.add_css_class("error"); self.usage_bar.add_css_class("error")
        else:
            self.usage_label.remove_css_class("error"); self.usage_bar.remove_css_class("error")
        if self.selection and self.selection[0] == "strip":
            for t in self._strip_tiles:
                if t.idx == self.selection[2]:
                    t.add_css_class("selected")
