"""General settings page: [general] ve [leds]."""
from __future__ import annotations

from gi.repository import Adw, Gtk

from ..config import DEFAULT_GENERAL
from ..i18n import _
from .util import hex_to_rgba, rgba_to_hex


class SettingsPage(Adw.PreferencesPage):
    def __init__(self, model):
        super().__init__(title=_("General settings"), icon_name="preferences-system-symbolic")
        self.model = model
        self._updating = False
        self._rows = {}
        model.connect("reloaded", lambda *_: self.refresh())
        self._build()

    # ---- helpers
    def _g(self, key, default=None):
        return self.model.general.get(key, DEFAULT_GENERAL.get(key, default))

    def _set(self, key, value):
        if self._updating:
            return
        self.model.general[key] = value
        self.model.touch()

    def _spin(self, group, key, title, subtitle, lo, hi, step, digits=0, default=None):
        row = Adw.SpinRow.new_with_range(lo, hi, step)
        row.set_title(title)
        if subtitle:
            row.set_subtitle(subtitle)
        row.set_digits(digits)
        row.set_value(float(self._g(key, default)))
        row.connect("notify::value", lambda r, _p: self._set(key, round(r.get_value(), digits) if digits else int(r.get_value())))
        group.add(row)
        self._rows[key] = row
        return row

    def _switch(self, group, key, title, subtitle):
        row = Adw.SwitchRow(title=title, subtitle=subtitle, active=bool(self._g(key)))
        row.connect("notify::active", lambda r, _p: self._set(key, r.get_active()))
        group.add(row)
        self._rows[key] = row

    def _combo(self, group, key, title, subtitle, choices):
        row = Adw.ComboRow(title=title, subtitle=subtitle)
        row.set_model(Gtk.StringList.new([c[1] for c in choices]))
        vals = [c[0] for c in choices]
        cur = self._g(key)
        row.set_selected(vals.index(cur) if cur in vals else 0)
        row.connect("notify::selected", lambda r, _p: self._set(key, vals[r.get_selected()]))
        group.add(row)
        self._rows[key] = (row, vals)

    def _entry(self, group, key, title, subtitle):
        row = Adw.EntryRow(title=title)
        row.set_tooltip_text(subtitle)
        row.set_text(str(self._g(key, "")))
        row.connect("changed", lambda r: self._set(key, r.get_text().strip() or DEFAULT_GENERAL.get(key, "")))
        group.add(row)
        self._rows[key] = row

    # ---- setup
    def _build(self):
        g = Adw.PreferencesGroup(title=_("Screen"))
        self._spin(g, "brightness", _("Brightness"), _("Device screen, 0–100"), 0, 100, 5)
        self._spin(g, "idle_seconds", _("Idle dim timeout (s)"), _("0 = never dim"), 0, 7200, 10)
        self._spin(g, "idle_brightness", _("Idle brightness"), _("Brightness used while dimmed"), 0, 100, 5)
        self._combo(g, "theme", _("Theme"), _("Colors of the strip and key images"), [("dark", _("Dark")), ("light", _("Light"))])
        self._spin(g, "full_refresh_seconds", _("Full refresh interval (s)"), _("All images are re-sent at this interval; 0 = off"), 0, 3600, 30, default=300)
        self.add(g)

        g = Adw.PreferencesGroup(title=_("Knob LEDs and vibration"))
        self._spin(g, "led_brightness", _("LED brightness"), "0–60", 0, 60, 5)
        self.led_buttons = []
        for i in range(4):
            row = Adw.ActionRow(title=_("Knob {n} LED color").format(n=i + 1))
            btn = Gtk.ColorDialogButton(valign=Gtk.Align.CENTER)
            btn.set_dialog(Gtk.ColorDialog(with_alpha=False, title=_("Knob {n} LED color").format(n=i + 1)))
            btn.set_rgba(hex_to_rgba(self.model.led_colors[i]))
            btn.connect("notify::rgba", lambda b, _p, idx=i: self._led_changed(idx, b.get_rgba()))
            row.add_suffix(btn)
            g.add(row)
            self.led_buttons.append(btn)
        self._switch(g, "vibration", _("Vibration"), _("Haptic feedback on key press"))
        self.add(g)

        g = Adw.PreferencesGroup(title=_("Behavior"))
        self._combo(g, "swipe_next_page", _("Swipe direction"), _("Swiping this way goes to the next page"),
                    [("left", _("Left ←")), ("right", _("Right →"))])
        self._spin(g, "page_flash_ms", _("Page name display time (ms)"), _("How long the page name stays on screen after switching"), 0, 5000, 100)
        self._spin(g, "tick_seconds", _("Strip refresh interval (s)"), _("How often clock/CPU/volume values are refreshed"), 0.2, 10, 0.1, digits=1)
        self._entry(g, "gpu_card", _("GPU card"), _("auto = card with the most VRAM; or card0, card1 …"))
        self.add(g)

    def _led_changed(self, idx, rgba):
        if self._updating:
            return
        self.model.led_colors[idx] = rgba_to_hex(rgba)
        self.model.touch()

    def refresh(self):
        self._updating = True
        try:
            for key, row in self._rows.items():
                if isinstance(row, tuple):
                    r, vals = row
                    cur = self._g(key)
                    r.set_selected(vals.index(cur) if cur in vals else 0)
                elif isinstance(row, Adw.SpinRow):
                    row.set_value(float(self._g(key, 0)))
                elif isinstance(row, Adw.SwitchRow):
                    row.set_active(bool(self._g(key)))
                elif isinstance(row, Adw.EntryRow):
                    row.set_text(str(self._g(key, "")))
            for i, b in enumerate(self.led_buttons):
                b.set_rgba(hex_to_rgba(self.model.led_colors[i]))
        finally:
            self._updating = False
