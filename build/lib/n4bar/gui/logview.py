"""Log tab: journalctl --user -u n4bar."""
from __future__ import annotations

from gi.repository import GLib, Gtk

from ..i18n import _
from .util import run_async


class LogView(Gtk.Box):
    def __init__(self):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=6, margin_top=8, margin_bottom=8, margin_start=10, margin_end=10)
        bar = Gtk.Box(spacing=8)
        self.lines = Gtk.SpinButton.new_with_range(50, 2000, 50)
        self.lines.set_value(200)
        bar.append(Gtk.Label(label=_("Lines:")))
        bar.append(self.lines)
        self.auto = Gtk.CheckButton(label=_("Auto-refresh (3 s)"), active=True)
        bar.append(self.auto)
        self.errors_only = Gtk.CheckButton(label=_("Warnings/errors only"))
        self.errors_only.connect("toggled", lambda *_: self.refresh())
        bar.append(self.errors_only)
        sp = Gtk.Box(hexpand=True)
        bar.append(sp)
        b = Gtk.Button(icon_name="view-refresh-symbolic", tooltip_text=_("Refresh"))
        b.connect("clicked", lambda *_: self.refresh())
        bar.append(b)
        self.append(bar)
        sw = Gtk.ScrolledWindow(vexpand=True)
        self.text = Gtk.TextView(editable=False, monospace=True, cursor_visible=False, wrap_mode=Gtk.WrapMode.WORD_CHAR)
        self.text.add_css_class("log-view")
        self.text.set_left_margin(6); self.text.set_right_margin(6)
        sw.set_child(self.text)
        self.append(sw)
        self._busy = False
        self._last = ""
        GLib.timeout_add_seconds(3, self._tick)
        self.refresh()

    def _tick(self):
        if self.auto.get_active() and self.get_mapped():
            self.refresh()
        return True

    def refresh(self):
        if self._busy:
            return
        self._busy = True
        n = int(self.lines.get_value())
        cmd = ["journalctl", "--user", "-u", "n4bar", "-n", str(n), "--no-pager", "-o", "short", "--no-hostname"]
        if self.errors_only.get_active():
            cmd += ["-p", "warning"]
        run_async(cmd, self._done, timeout=10)

    def _done(self, rc, out, err):
        self._busy = False
        txt = out if rc == 0 else (out + "\n" + err).strip() or _("journalctl exited with code {rc}").format(rc=rc)
        if txt == self._last:
            return
        self._last = txt
        buf = self.text.get_buffer()
        buf.set_text(txt)
        end = buf.get_end_iter()
        self.text.scroll_to_iter(end, 0.0, False, 0, 1.0)
