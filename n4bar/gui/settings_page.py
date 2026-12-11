"""Genel ayarlar sayfasi: [general] ve [leds]."""
from __future__ import annotations

from gi.repository import Adw, Gtk

from ..config import DEFAULT_GENERAL
from .util import hex_to_rgba, rgba_to_hex


class SettingsPage(Adw.PreferencesPage):
    def __init__(self, model):
        super().__init__(title="Genel ayarlar", icon_name="preferences-system-symbolic")
        self.model = model
        self._updating = False
        self._rows = {}
        model.connect("reloaded", lambda *_: self.refresh())
        self._build()

    # ---- yardimcilar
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

    # ---- kurulum
    def _build(self):
        g = Adw.PreferencesGroup(title="Ekran")
        self._spin(g, "brightness", "Parlaklık", "Cihaz ekranı, 0–100", 0, 100, 5)
        self._spin(g, "idle_seconds", "Boşta karartma süresi (sn)", "0 = hiç karartma", 0, 7200, 10)
        self._spin(g, "idle_brightness", "Boşta parlaklık", "Karartıldığında kullanılacak değer", 0, 100, 5)
        self._combo(g, "theme", "Tema", "Şerit ve tuş görsellerinin renkleri", [("dark", "Koyu"), ("light", "Açık")])
        self._spin(g, "full_refresh_seconds", "Tam yenileme aralığı (sn)", "Tüm görseller bu aralıkla yeniden gönderilir; 0 = kapalı", 0, 3600, 30, default=300)
        self.add(g)

        g = Adw.PreferencesGroup(title="Düğme LED'leri ve titreşim")
        self._spin(g, "led_brightness", "LED parlaklığı", "0–60", 0, 60, 5)
        self.led_buttons = []
        for i in range(4):
            row = Adw.ActionRow(title=f"Düğme {i + 1} LED rengi")
            btn = Gtk.ColorDialogButton(valign=Gtk.Align.CENTER)
            btn.set_dialog(Gtk.ColorDialog(with_alpha=False, title=f"Düğme {i + 1} LED rengi"))
            btn.set_rgba(hex_to_rgba(self.model.led_colors[i]))
            btn.connect("notify::rgba", lambda b, _p, idx=i: self._led_changed(idx, b.get_rgba()))
            row.add_suffix(btn)
            g.add(row)
            self.led_buttons.append(btn)
        self._switch(g, "vibration", "Titreşim", "Tuşa basınca titreşim geri bildirimi")
        self.add(g)

        g = Adw.PreferencesGroup(title="Davranış")
        self._combo(g, "swipe_next_page", "Kaydırma yönü", "Parmak bu yöne kayınca sonraki sayfa",
                    [("left", "Sola ←"), ("right", "Sağa →")])
        self._spin(g, "page_flash_ms", "Sayfa adı gösterim süresi (ms)", "Sayfa değişince adın ekranda kalma süresi", 0, 5000, 100)
        self._spin(g, "tick_seconds", "Şerit yenileme aralığı (sn)", "Saat/CPU/ses değerlerinin tazelenme sıklığı", 0.2, 10, 0.1, digits=1)
        self._entry(g, "gpu_card", "GPU kartı", "auto = en büyük VRAM'li kart; ya da card0, card1 …")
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
