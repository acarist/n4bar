"""Properties panel: fields for the selected key / strip tile / knob; icon, app and hotkey pickers."""
from __future__ import annotations

import os

from gi.repository import Adw, Gdk, Gio, GLib, Gtk

from ..app import STATEFUL
from ..config import THEMES
from ..i18n import _
from .icons import desktop_apps, find_app, icon_texture, idle_batch, search_icons
from .preview import item_width
from .spec import (ACTIONS, WIDGETS, WIDGET_TYPES, KEY_ACTION_TYPES, KNOB_ACTION_TYPES, STRIP_ACTION_TYPES,
                   new_action, new_strip_item, strip_spec_for, type_label)
from .util import confirm


def _device_text_color(model):
    th = THEMES.get(model.gen("theme"), THEMES["dark"])
    return th["text"]


# ====================================================================== dialogs
class IconPicker(Adw.Dialog):
    """Search in system icon themes (same index as render._build_index) + file chooser."""

    def __init__(self, model, current: str, callback):
        super().__init__(title=_("Choose icon"), content_width=680, content_height=560)
        self.model, self.callback = model, callback
        self._timer = 0
        self._gen = 0
        tv = Adw.ToolbarView()
        tv.add_top_bar(Adw.HeaderBar())
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, margin_top=6, margin_bottom=10, margin_start=12, margin_end=12)
        self.search = Gtk.SearchEntry(placeholder_text=_("Search icon names (e.g. firefox, audio, media-playback)"))
        self.search.connect("search-changed", self._on_search)
        box.append(self.search)
        self.info = Gtk.Label(label=_("Rendered as it will look on the device: monochrome icons are tinted with the theme text color."), xalign=0, wrap=True)
        self.info.add_css_class("caption"); self.info.add_css_class("dim-label")
        box.append(self.info)
        sw = Gtk.ScrolledWindow(vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER)
        self.flow = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, max_children_per_line=8, min_children_per_line=4,
                                column_spacing=4, row_spacing=4, valign=Gtk.Align.START, homogeneous=True)
        sw.set_child(self.flow)
        box.append(sw)
        bottom = Gtk.Box(spacing=8)
        self.entry = Gtk.Entry(text=current, hexpand=True, placeholder_text=_("name or file path"))
        self.entry.connect("activate", lambda e: self._pick(e.get_text().strip()))
        bottom.append(self.entry)
        fb = Gtk.Button(label=_("Choose file…"))
        fb.connect("clicked", self._file)
        bottom.append(fb)
        clr = Gtk.Button(label=_("Clear"))
        clr.connect("clicked", lambda *_: self._pick(""))
        bottom.append(clr)
        ok = Gtk.Button(label=_("Use"))
        ok.add_css_class("suggested-action")
        ok.connect("clicked", lambda *_: self._pick(self.entry.get_text().strip()))
        bottom.append(ok)
        box.append(bottom)
        tv.set_content(box)
        self.set_child(tv)
        if current and not os.path.sep in current:
            self.search.set_text(current.split("-")[0])
        else:
            self.search.set_text("")
            self._on_search(self.search)

    def _on_search(self, entry):
        if self._timer:
            GLib.source_remove(self._timer)
        self._timer = GLib.timeout_add(220, self._do_search)

    def _do_search(self):
        self._timer = 0
        self._gen += 1
        gen = self._gen
        q = self.search.get_text()
        child = self.flow.get_first_child()
        while child:
            nxt = child.get_next_sibling()
            self.flow.remove(child)
            child = nxt
        names = search_icons(q) if len(q.strip()) >= 2 else []
        if not names:
            self.info.set_text(_("Type at least two characters to search.") if len(q.strip()) < 2 else _("No matching icons."))
            return False
        self.info.set_text(_("{n} results").format(n=len(names)) + (_(" (first 160)") if len(names) >= 160 else ""))
        color = _device_text_color(self.model)

        def add(name):
            if gen != self._gen:
                return
            b = Gtk.Button()
            b.add_css_class("icon-cell"); b.add_css_class("flat")
            vb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            tex = icon_texture(name, 40, color)
            pic = Gtk.Picture(can_shrink=False, content_fit=Gtk.ContentFit.CONTAIN, halign=Gtk.Align.CENTER)
            pic.set_size_request(40, 40)
            if tex:
                pic.set_paintable(tex)
            vb.append(pic)
            lbl = Gtk.Label(label=name, ellipsize=3, max_width_chars=12)
            lbl.add_css_class("caption")
            vb.append(lbl)
            b.set_child(vb)
            b.set_tooltip_text(name)
            b.connect("clicked", lambda *_: self._pick(name))
            self.flow.append(b)
        idle_batch(names, add, batch=5)
        return False

    def _file(self, *_):
        dlg = Gtk.FileDialog(title=_("Icon file"))
        f = Gtk.FileFilter(name=_("Images (png, svg, jpg)"))
        for pat in ("*.png", "*.svg", "*.jpg", "*.jpeg"):
            f.add_pattern(pat)
        store = Gio.ListStore.new(Gtk.FileFilter)
        store.append(f)
        dlg.set_filters(store)

        def done(d, res):
            try:
                gf = d.open_finish(res)
            except GLib.Error:
                return
            self._pick(gf.get_path())
        dlg.open(self.get_root(), None, done)

    def _pick(self, name):
        self.callback(name)
        self.close()


class AppPicker(Adw.Dialog):
    def __init__(self, callback):
        super().__init__(title=_("Choose application"), content_width=560, content_height=600)
        self.callback = callback
        tv = Adw.ToolbarView()
        tv.add_top_bar(Adw.HeaderBar())
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, margin_top=6, margin_bottom=8, margin_start=12, margin_end=12)
        self.search = Gtk.SearchEntry(placeholder_text=_("Search applications…"))
        self.search.connect("search-changed", lambda *_: self.listbox.invalidate_filter())
        box.append(self.search)
        sw = Gtk.ScrolledWindow(vexpand=True)
        self.listbox = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
        self.listbox.add_css_class("boxed-list")
        self.listbox.set_filter_func(self._filter)
        for app in desktop_apps():
            row = Adw.ActionRow(title=GLib.markup_escape_text(app.get("Name", app["id"])), subtitle=app["id"], activatable=True)
            icon = app.get("Icon", "")
            img = Gtk.Image.new_from_file(icon) if icon.startswith("/") and os.path.exists(icon) else Gtk.Image.new_from_icon_name(icon or "application-x-executable")
            img.set_pixel_size(28)
            row.add_prefix(img)
            row.app = app
            row.connect("activated", lambda r: self._pick(r.app["id"]))
            self.listbox.append(row)
        sw.set_child(self.listbox)
        box.append(sw)
        tv.set_content(box)
        self.set_child(tv)

    def _filter(self, row):
        q = self.search.get_text().strip().lower()
        if not q:
            return True
        a = row.app
        return q in a.get("Name", "").lower() or q in a["id"].lower() or q in a.get("Comment", "").lower()

    def _pick(self, app_id):
        self.callback(app_id)
        self.close()


_NAME_MAP = {"return": "enter", "kp_enter": "enter", "escape": "esc", "page_up": "pageup", "page_down": "pagedown",
             "period": "dot", "print": "print", "bracketleft": "leftbrace", "bracketright": "rightbrace",
             "kp_add": "kpplus", "xf86audioplay": "playpause", "xf86audionext": "next", "xf86audioprev": "prev",
             "xf86audiostop": "stop", "xf86audiomute": "mute", "xf86audioraisevolume": "volumeup",
             "xf86audiolowervolume": "volumedown", "xf86monbrightnessup": "brightnessup",
             "xf86monbrightnessdown": "brightnessdown", "xf86calculator": "calc", "xf86www": "www",
             "xf86mail": "mail", "xf86search": "search", "iso_left_tab": "tab"}
_MODIFIER_KEYS = {"control_l", "control_r", "shift_l", "shift_r", "alt_l", "alt_r", "super_l", "super_r",
                  "meta_l", "meta_r", "iso_level3_shift", "caps_lock", "num_lock", "hyper_l", "hyper_r"}


def keyevent_to_combo(keyval: int, keycode: int, state: Gdk.ModifierType, display: Gdk.Display) -> str | None:
    """GTK key event -> 'ctrl+alt+t' (compatible with n4bar.actions.Hotkeys.parse). None if only a modifier."""
    base = keyval
    try:
        ok, keys, keyvals = display.map_keycode(keycode)
        if ok:
            for k, kv in zip(keys, keyvals):
                if k.level == 0 and k.group == 0:
                    base = kv
                    break
    except Exception:  # noqa: BLE001
        pass
    name = (Gdk.keyval_name(Gdk.keyval_to_lower(base)) or "").lower()
    if not name or name in _MODIFIER_KEYS:
        return None
    name = _NAME_MAP.get(name, name)
    mods = []
    if state & Gdk.ModifierType.CONTROL_MASK:
        mods.append("ctrl")
    if state & Gdk.ModifierType.ALT_MASK:
        mods.append("alt")
    if state & Gdk.ModifierType.SHIFT_MASK:
        mods.append("shift")
    if state & Gdk.ModifierType.SUPER_MASK:
        mods.append("super")
    return "+".join(mods + [name])


class HotkeyRecorder(Adw.Dialog):
    def __init__(self, callback):
        super().__init__(title=_("Capture shortcut"), content_width=420, content_height=220)
        self.callback = callback
        tv = Adw.ToolbarView()
        tv.add_top_bar(Adw.HeaderBar())
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10, margin_top=10, margin_bottom=16, margin_start=16, margin_end=16, valign=Gtk.Align.CENTER)
        lbl = Gtk.Label(label=_("Press a key combination\n(Esc: cancel)"), justify=Gtk.Justification.CENTER)
        lbl.add_css_class("dim-label")
        box.append(lbl)
        self.big = Gtk.Label(label="…")
        self.big.add_css_class("title-1")
        box.append(self.big)
        note = Gtk.Label(label=_("Shortcuts reserved by GNOME (such as Super+…) may not be captured here; you can type them into the field instead."), wrap=True, justify=Gtk.Justification.CENTER)
        note.add_css_class("caption"); note.add_css_class("dim-label")
        box.append(note)
        tv.set_content(box)
        self.set_child(tv)
        ctl = Gtk.EventControllerKey(propagation_phase=Gtk.PropagationPhase.CAPTURE)
        ctl.connect("key-pressed", self._pressed)
        self.add_controller(ctl)
        self.set_focus(self.big)

    def _pressed(self, ctl, keyval, keycode, state):
        if keyval == Gdk.KEY_Escape and not (state & (Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.ALT_MASK | Gdk.ModifierType.SUPER_MASK)):
            self.close()
            return True
        combo = keyevent_to_combo(keyval, keycode, state, Gdk.Display.get_default())
        if combo is None:
            return True
        self.big.set_text(combo)
        GLib.timeout_add(350, lambda: (self.callback(combo), self.close(), False)[2])
        return True


# ====================================================================== rows
class IconRow(Adw.ActionRow):
    """Icon preview + name + 'Choose…' / 'Clear'."""

    def __init__(self, model, title: str, getter, setter, subtitle_empty=None):
        super().__init__(title=title)
        self.model, self.getter, self.setter, self.empty = model, getter, setter, subtitle_empty or _("Automatic (based on action type)")
        self.pic = Gtk.Picture(can_shrink=False, content_fit=Gtk.ContentFit.CONTAIN, valign=Gtk.Align.CENTER)
        self.pic.set_size_request(32, 32)
        self.add_prefix(self.pic)
        b = Gtk.Button(label=_("Choose…"), valign=Gtk.Align.CENTER)
        b.connect("clicked", self._choose)
        self.add_suffix(b)
        c = Gtk.Button(icon_name="edit-clear-symbolic", valign=Gtk.Align.CENTER, tooltip_text=_("Clear"))
        c.add_css_class("flat")
        c.connect("clicked", lambda *_: self._set(""))
        self.add_suffix(c)
        self.refresh()

    def refresh(self):
        name = self.getter() or ""
        self.set_subtitle(GLib.markup_escape_text(name) if name else self.empty)
        tex = icon_texture(name, 32, _device_text_color(self.model)) if name else None
        self.pic.set_paintable(tex)

    def _choose(self, *_):
        IconPicker(self.model, self.getter() or "", self._set).present(self.get_root())

    def _set(self, name):
        self.setter(name)
        self.refresh()


class AppRow(Adw.ActionRow):
    def __init__(self, getter, setter):
        super().__init__(title=_("Application"))
        self.getter, self.setter = getter, setter
        self.img = Gtk.Image(pixel_size=28)
        self.add_prefix(self.img)
        b = Gtk.Button(label=_("Choose…"), valign=Gtk.Align.CENTER)
        b.connect("clicked", lambda *_: AppPicker(self._set).present(self.get_root()))
        self.add_suffix(b)
        self.refresh()

    def refresh(self):
        app_id = self.getter() or ""
        app = find_app(app_id) if app_id else None
        if app:
            self.set_subtitle(GLib.markup_escape_text(f"{app.get('Name', '')}  ·  {app_id}"))
            icon = app.get("Icon", "") or "application-x-executable"
            if icon.startswith("/"):
                self.img.set_from_file(icon)
            else:
                self.img.set_from_icon_name(icon)
        else:
            self.set_subtitle(GLib.markup_escape_text(app_id) if app_id else _("Not selected"))
            self.img.set_from_icon_name("application-x-executable")

    def _set(self, app_id):
        self.setter(app_id)
        self.refresh()


# ====================================================================== action editor
class ActionEditor(Adw.PreferencesGroup):
    """Edits an action dict. `get_action()` returns the dict (or None), `set_action(d)` replaces it.
    kind: "key" | "knob" | "on_tap" (action dict: {type, ...}) | "strip" (the tile itself; label/icon/width are preserved)."""

    def __init__(self, model, get_action, set_action, kind: str, title: str = "", allow_none: bool = True, on_type_changed=None):
        super().__init__(title=title)
        self.model, self.get_action, self.set_action, self.kind = model, get_action, set_action, kind
        self.allow_none = allow_none
        self.on_type_changed = on_type_changed
        self._rows: list[Gtk.Widget] = []
        self._updating = False
        if kind == "strip":
            self.type_ids = list(WIDGETS) + STRIP_ACTION_TYPES
            self.type_labels = [WIDGETS[k]["label"] for k in WIDGETS] + [ACTIONS[t]["label"] for t in STRIP_ACTION_TYPES]
        else:
            ids = KNOB_ACTION_TYPES if kind == "knob" else KEY_ACTION_TYPES
            self.type_ids = list(ids)
            self.type_labels = [ACTIONS[t]["label"] for t in ids]
        if allow_none:
            self.type_ids.insert(0, None)
            self.type_labels.insert(0, _("None"))
        self.type_row = Adw.ComboRow(title=_("Action type") if kind != "strip" else _("Tile type"))
        self.type_row.set_model(Gtk.StringList.new(self.type_labels))
        self.type_row.connect("notify::selected", self._type_changed)
        self.add(self.type_row)
        self.rebuild()

    # ---- type
    def _current_type_id(self):
        a = self.get_action()
        if not a:
            return None
        t = a.get("type")
        if self.kind == "strip":
            for k, v in WIDGETS.items():
                if v.get("type", k) == t:
                    return k
        return t

    def rebuild(self):
        self._updating = True
        tid = self._current_type_id()
        try:
            self.type_row.set_selected(self.type_ids.index(tid))
        except ValueError:
            self.type_row.set_selected(0)
        self._updating = False
        self._build_fields()

    def _type_changed(self, *_):
        if self._updating:
            return
        tid = self.type_ids[self.type_row.get_selected()]
        old = self.get_action() or {}
        if tid is None:
            self.set_action(None)
        elif self.kind == "strip":
            new = new_strip_item(tid)
            for k in ("label", "icon", "width"):
                if k in old:
                    new[k] = old[k]
            if tid in ("app",) and "label" in new and not new["label"]:
                new.pop("label", None)
            self.set_action(new)
        else:
            self.set_action(new_action(tid))
        self.model.touch()
        self._build_fields()
        if self.on_type_changed:
            self.on_type_changed()

    # ---- fields
    def _build_fields(self):
        for r in self._rows:
            self.remove(r)
        self._rows = []
        a = self.get_action()
        if not a:
            return
        t = a.get("type", "")
        spec = strip_spec_for(t) if self.kind == "strip" else ACTIONS.get(t, {"fields": []})
        for f in spec.get("fields", []):
            self._add_field(f)
        if self.kind == "key" and t in STATEFUL:
            self._stateful_rows(t)

    def _add(self, row):
        self.add(row)
        self._rows.append(row)

    def _a(self) -> dict:
        return self.get_action() or {}

    def _set(self, key, value, remove_if_empty=True):
        a = self._a()
        if remove_if_empty and (value == "" or value is None):
            a.pop(key, None)
        else:
            a[key] = value
        self.model.touch()

    def _add_field(self, f):
        kind = f[0]
        a = self._a()
        if kind == "entry":
            _kind, key, title, default, hint = f
            row = Adw.EntryRow(title=title)
            row.set_text(str(a.get(key, "")))
            if hint:
                row.set_tooltip_text(hint)
            row.connect("changed", lambda r, k=key: self._set(k, r.get_text()))
            self._add(row)
        elif kind == "spin":
            _kind, key, title, default, (lo, hi, step, digits) = f
            row = Adw.SpinRow.new_with_range(lo, hi, step)
            row.set_title(title)
            row.set_digits(digits)
            row.set_value(float(a.get(key, default)))
            row.connect("notify::value", lambda r, _p, k=key, d=digits: self._set(k, round(r.get_value(), d) if d else int(r.get_value())))
            self._add(row)
        elif kind == "switch":
            _kind, key, title, default = f
            row = Adw.SwitchRow(title=title, active=bool(a.get(key, default)))
            row.connect("notify::active", lambda r, _p, k=key: self._set(k, r.get_active() or None))
            self._add(row)
        elif kind == "combo":
            _kind, key, title, default, choices = f
            row = Adw.ComboRow(title=title)
            row.set_model(Gtk.StringList.new([c[1] for c in choices]))
            vals = [c[0] for c in choices]
            cur = a.get(key, default)
            row.set_selected(vals.index(cur) if cur in vals else 0)
            row.connect("notify::selected", lambda r, _p, k=key, v=vals: self._set(k, v[r.get_selected()]))
            self._add(row)
        elif kind == "app":
            _kind, key, title = f
            row = AppRow(lambda k=key: self._a().get(k, ""), lambda v, k=key: self._set(k, v, remove_if_empty=False))
            self._add(row)
        elif kind == "hotkey":
            _kind, key, title = f
            row = Adw.EntryRow(title=title)
            row.set_text(str(a.get(key, "")))
            row.set_tooltip_text(_("e.g. ctrl+alt+t, super+a, playpause"))
            row.connect("changed", lambda r, k=key: self._set(k, r.get_text(), remove_if_empty=False))
            b = Gtk.Button(icon_name="input-keyboard-symbolic", valign=Gtk.Align.CENTER, tooltip_text=_("Capture by pressing"))
            b.add_css_class("flat")
            b.connect("clicked", lambda *_: HotkeyRecorder(lambda c: row.set_text(c)).present(self.get_root()))
            row.add_suffix(b)
            self._add(row)
        elif kind == "mode":
            _kind, keys, title, modes = f
            cur_mode = next((m for m in modes if m[0] in a), modes[0])
            mode_row = Adw.ComboRow(title=title)
            mode_row.set_model(Gtk.StringList.new([m[1] for m in modes]))
            mode_row.set_selected(modes.index(cur_mode))
            val_row = Adw.SpinRow.new_with_range(*cur_mode[3])
            val_row.set_title(_("Value"))
            val_row.set_value(float(a.get(cur_mode[0], cur_mode[2])))

            def mode_changed(r, _p):
                m = modes[r.get_selected()]
                act = self._a()
                for other in modes:
                    act.pop(other[0], None)
                act[m[0]] = m[2]
                adj = val_row.get_adjustment()
                adj.set_lower(m[3][0]); adj.set_upper(m[3][1])
                val_row.set_value(float(m[2]))
                self.model.touch()

            def val_changed(r, _p):
                m = modes[mode_row.get_selected()]
                self._set(m[0], int(r.get_value()))
            mode_row.connect("notify::selected", mode_changed)
            val_row.connect("notify::value", val_changed)
            self._add(mode_row)
            self._add(val_row)

    def _stateful_rows(self, t):
        on_icon, off_icon, on_label, off_label = STATEFUL[t]
        hdr = Adw.ActionRow(title=_("State appearance (optional)"),
                            subtitle=_("On: “{on}” / Off: “{off}”; leave empty to use the default icon and label").format(on=on_label, off=off_label))
        hdr.add_css_class("dim-label")
        self._add(hdr)
        for key, title in (("label_on", _("Label (on)")), ("label_off", _("Label (off)"))):
            row = Adw.EntryRow(title=title)
            row.set_text(str(self._a().get(key, "")))
            row.connect("changed", lambda r, k=key: self._set(k, r.get_text()))
            self._add(row)
        for key, title, dflt in (("icon_on", _("Icon (on)"), on_icon), ("icon_off", _("Icon (off)"), off_icon)):
            row = IconRow(self.model, title, lambda k=key: self._a().get(k, ""), lambda v, k=key: self._set(k, v),
                          subtitle_empty=_("Default: {icon}").format(icon=dflt))
            self._add(row)


# ====================================================================== panel
class PropertyPanel(Gtk.Box):
    """Right-hand panel; rebuilds its content according to the selection."""

    def __init__(self, model, device_view):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.model, self.view = model, device_view
        self.scroller = Gtk.ScrolledWindow(vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER)
        self.append(self.scroller)
        self.page = None
        self.rebuild()

    def _set_content(self, widget):
        self.scroller.set_child(widget)

    def rebuild(self):
        sel = self.view.selection
        if sel is None:
            self._set_content(Adw.StatusPage(icon_name="input-touchpad-symbolic", title=_("Properties"),
                                             description=_("Click a key, a strip tile or a knob to edit it.\nDrag entries from the palette on the left to assign actions.")))
            return
        kind = sel[0]
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18, margin_top=12, margin_bottom=18, margin_start=12, margin_end=12)
        if kind == "key":
            self._build_key(box, sel[1], sel[2])
        elif kind == "strip":
            self._build_strip(box, sel[1], sel[2])
        elif kind == "knob":
            self._build_knob(box, sel[1])
        elif kind == "strippage":
            page = self.model.pages[sel[1]]
            self._set_content(Adw.StatusPage(icon_name="view-list-symbolic", title=_("Strip page: {name}").format(name=page.get("name", "")),
                                             description=_("{n} tiles. Drag from the palette or use + to add;\ndrag tiles to reorder them.").format(n=len(page.get("items", [])))))
            return
        self._set_content(box)

    # ---- key
    def _build_key(self, box, page_idx, index):
        model = self.model
        pname = model.keypages[page_idx].get("name", "")
        g = Adw.PreferencesGroup(title=_("Key {n}").format(n=index), description=_("Page: {name}").format(name=pname))
        key = model.key(page_idx, index)

        def ensure():
            k = model.key(page_idx, index)
            if k is None:
                k = {"index": index}
                model.keypages[page_idx]["keys"].append(k)
                model.keypages[page_idx]["keys"].sort(key=lambda x: int(x.get("index", 0)))
            return k

        def set_field(k, v):
            d = ensure()
            if v == "" or v is None:
                d.pop(k, None)
            else:
                d[k] = v
            model.touch()
        lab = Adw.EntryRow(title=_("Label"))
        lab.set_text((key or {}).get("label", ""))
        lab.set_tooltip_text(_("If empty, the application or action name is shown"))
        lab.connect("changed", lambda r: set_field("label", r.get_text()))
        g.add(lab)
        g.add(IconRow(model, _("Icon"), lambda: (model.key(page_idx, index) or {}).get("icon", ""), lambda v: set_field("icon", v)))
        box.append(g)

        def get_action():
            return (model.key(page_idx, index) or {}).get("action")

        def set_action(a):
            d = ensure()
            if a is None:
                d.pop("action", None)
            else:
                d["action"] = a
        box.append(ActionEditor(model, get_action, set_action, "key", title=_("Action")))
        btn = Gtk.Button(label=_("Clear key"), halign=Gtk.Align.END)
        btn.add_css_class("destructive-action")

        def clear():
            model.set_key(page_idx, index, None)
            self.view.reselect()
        btn.connect("clicked", lambda *_: clear())
        box.append(btn)

    # ---- strip tile
    def _build_strip(self, box, page_idx, idx):
        model = self.model
        items = model.strip_items(page_idx)
        if idx >= len(items):
            self.view.select(None)
            return
        item = items[idx]
        t = item.get("type", "")
        pname = model.pages[page_idx].get("name", "")
        g = Adw.PreferencesGroup(title=_("Tile {n}: {type}").format(n=idx + 1, type=type_label(t)), description=_("Page: {name}").format(name=pname))
        wrow = Adw.SpinRow.new_with_range(20, 784, 1)
        wrow.set_title(_("Width (px)"))
        wrow.set_subtitle(_("The strip is 800 px wide with a 10 px gap between tiles"))
        wrow.set_value(item_width(item))
        wrow.connect("notify::value", lambda r, _p: (items[idx].__setitem__("width", int(r.get_value())), model.touch()))
        g.add(wrow)
        box.append(g)

        def get_item():
            its = model.strip_items(page_idx)
            return its[idx] if idx < len(its) else None

        def set_item(d):
            its = model.strip_items(page_idx)
            if d is None:
                return
            its[idx] = d

        def on_type_changed():
            self.view.schedule_refresh()
            self.rebuild()
        box.append(ActionEditor(model, get_item, set_item, "strip", title=_("Type and settings"), allow_none=False, on_type_changed=on_type_changed))

        if t not in WIDGET_TYPES:
            g2 = Adw.PreferencesGroup(title=_("Appearance"))
            lab = Adw.EntryRow(title=_("Label"))
            lab.set_text(item.get("label", ""))
            lab.connect("changed", lambda r: (self._setk(get_item(), "label", r.get_text()), model.touch()))
            g2.add(lab)
            g2.add(IconRow(model, _("Icon"), lambda: (get_item() or {}).get("icon", ""), lambda v: (self._setk(get_item(), "icon", v), model.touch())))
            box.append(g2)
        if t == "volume":
            def get_tap():
                return (get_item() or {}).get("on_tap")

            def set_tap(a):
                it = get_item()
                if a is None:
                    it.pop("on_tap", None)
                else:
                    it["on_tap"] = a
            box.append(ActionEditor(model, get_tap, set_tap, "on_tap", title=_("On tap (on_tap)")))

        row = Gtk.Box(spacing=6, halign=Gtk.Align.END)
        for label, icon, cb in ((_("Left"), "go-previous-symbolic", lambda: self._move_item(page_idx, idx, -1)),
                                (_("Right"), "go-next-symbolic", lambda: self._move_item(page_idx, idx, 1))):
            b = Gtk.Button(label=label, icon_name=icon)
            b.set_child(Gtk.Box(spacing=4))
            b.get_child().append(Gtk.Image.new_from_icon_name(icon)); b.get_child().append(Gtk.Label(label=label))
            b.connect("clicked", lambda _b, f=cb: f())
            row.append(b)
        d = Gtk.Button(label=_("Delete tile"))
        d.add_css_class("destructive-action")

        def remove():
            model.remove_strip_item(page_idx, idx)
            self.view.select(None)
        d.connect("clicked", lambda *_: remove())
        row.append(d)
        box.append(row)

    @staticmethod
    def _setk(d, k, v):
        if d is None:
            return
        if v == "" or v is None:
            d.pop(k, None)
        else:
            d[k] = v

    def _move_item(self, page_idx, idx, delta):
        n = len(self.model.strip_items(page_idx))
        dst = idx + delta if delta < 0 else idx + 2
        if idx + delta < 0 or idx + delta >= n:
            return
        j = self.model.move_strip_item(page_idx, idx, dst)
        self.view.select(("strip", page_idx, j))

    # ---- knob
    def _build_knob(self, box, index):
        model = self.model
        hints = {1: _("Default: volume"), 2: _("Default: brightness"), 3: _("Default: strip pages"), 4: _("Default: key pages")}
        g = Adw.PreferencesGroup(title=_("Knob {n}").format(n=index), description=hints.get(index, ""))
        box.append(g)
        for key, title in (("rotate_left", _("Rotate left")), ("rotate_right", _("Rotate right")), ("press", _("Press"))):
            def get_a(k=key):
                kn = model.knob(index)
                return kn.get(k) if kn else None

            def set_a(a, k=key):
                kn = model.knob(index, create=True)
                if a is None:
                    kn.pop(k, None)
                else:
                    kn[k] = a
            box.append(ActionEditor(model, get_a, set_a, "knob", title=title))
        btn = Gtk.Button(label=_("Clear knob"), halign=Gtk.Align.END)
        btn.add_css_class("destructive-action")

        def clear():
            model.knobs[:] = [k for k in model.knobs if int(k.get("index", 0)) != index]
            model.touch()
            self.view.reselect()
        btn.connect("clicked", lambda *_: confirm(self, _("Clear this knob?"), _("The actions of knob {n} will be removed.").format(n=index), _("Clear"), clear, destructive=True))
        box.append(btn)
