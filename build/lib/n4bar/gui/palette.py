"""Action palette on the left: categorized list, drag-and-drop source, double-click to assign."""
from __future__ import annotations

from gi.repository import Adw, Gdk, GObject, Gtk

from ..i18n import _
from .spec import PALETTE

DND_PALETTE = "palette:"   # drag payload: "palette:<id>"


class PaletteRow(Gtk.ListBoxRow):
    def __init__(self, pid: str, spec: dict):
        super().__init__()
        self.pid = pid
        self.spec = spec
        box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10,
                      margin_top=6, margin_bottom=6, margin_start=10, margin_end=8)
        img = Gtk.Image.new_from_icon_name(spec["icon"])
        img.set_pixel_size(22)
        box.append(img)
        vb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1, hexpand=True)
        lbl = Gtk.Label(label=spec["label"], xalign=0)
        vb.append(lbl)
        sub = Gtk.Label(label=spec.get("desc", ""), xalign=0, wrap=True, wrap_mode=2)
        sub.add_css_class("caption"); sub.add_css_class("dim-label")
        vb.append(sub)
        box.append(vb)
        grip = Gtk.Image.new_from_icon_name("list-drag-handle-symbolic")
        grip.add_css_class("dim-label")
        box.append(grip)
        self.set_child(box)
        self.set_tooltip_text(_("Drag onto a key or the strip; double-click to assign to the selected target"))

        src = Gtk.DragSource(actions=Gdk.DragAction.COPY)
        src.connect("prepare", self._prepare)
        src.connect("drag-begin", self._begin)
        self.add_controller(src)

    def _prepare(self, src, x, y):
        return Gdk.ContentProvider.new_for_value(DND_PALETTE + self.pid)

    def _begin(self, src, drag):
        paintable = Gtk.WidgetPaintable.new(self)
        src.set_icon(paintable, 20, 20)


class ActionPalette(Gtk.Box):
    """`assign` signal: the user double-clicked an entry (click-to-assign fallback)."""
    __gsignals__ = {"assign": (GObject.SignalFlags.RUN_FIRST, None, (str,))}

    def __init__(self):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.search = Gtk.SearchEntry(placeholder_text=_("Search actions…"), margin_start=8, margin_end=8, margin_top=8, margin_bottom=4)
        self.search.connect("search-changed", lambda *_: self.listbox.invalidate_filter())
        self.append(self.search)
        hint = Gtk.Label(label=_("Drag onto a key or the strip"), xalign=0, margin_start=12, margin_bottom=4)
        hint.add_css_class("caption"); hint.add_css_class("dim-label")
        self.append(hint)
        sw = Gtk.ScrolledWindow(vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER)
        self.listbox = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE, activate_on_single_click=False)
        self.listbox.add_css_class("navigation-sidebar")
        self.listbox.set_header_func(self._header)
        self.listbox.set_filter_func(self._filter)
        self.listbox.connect("row-activated", lambda lb, row: self.emit("assign", row.pid))
        for cat, entries in PALETTE:
            for pid, spec in entries:
                row = PaletteRow(pid, spec)
                row.category = cat
                self.listbox.append(row)
        sw.set_child(self.listbox)
        self.append(sw)

    def _header(self, row, before):
        if before is None or before.category != row.category:
            lbl = Gtk.Label(label=row.category, xalign=0, margin_start=12, margin_top=10, margin_bottom=4)
            lbl.add_css_class("heading")
            row.set_header(lbl)
        else:
            row.set_header(None)

    def _filter(self, row):
        q = self.search.get_text().strip().lower()
        if not q:
            return True
        return q in row.spec["label"].lower() or q in row.spec.get("desc", "").lower() or q in row.pid

