"""Small helpers: text prompt dialog, running commands in the background, CSS."""
from __future__ import annotations

import subprocess
import threading

from gi.repository import Adw, Gdk, GLib, Gtk

from ..i18n import _

CSS = """
.key-tile { padding: 0; min-width: 0; min-height: 0; border-radius: 12px; border: 3px solid transparent; background: none; box-shadow: none; }
.key-tile:hover { border-color: alpha(@accent_bg_color, 0.55); }
.key-tile.selected { border-color: @accent_bg_color; }
.key-tile.drop-hover { border-color: @accent_bg_color; background: alpha(@accent_bg_color, 0.25); }
.key-pic { border-radius: 9px; }
.key-index { font-size: 0.75em; opacity: 0.6; }

.strip-frame { border-radius: 10px; }
.strip-overlay { border-radius: 10px; }
.strip-tile { padding: 0; min-width: 0; min-height: 0; border-radius: 14px; border: 3px solid transparent; background: transparent; box-shadow: none; }
.strip-tile:hover { border-color: alpha(@accent_bg_color, 0.55); background: alpha(@accent_bg_color, 0.08); }
.strip-tile.selected { border-color: @accent_bg_color; }
.strip-tile.drop-hover { border-color: @accent_bg_color; background: alpha(@accent_bg_color, 0.25); }
.strip-overlay.drop-hover { outline: 3px dashed @accent_bg_color; outline-offset: -3px; border-radius: 10px; }
.strip-tile.spacer { border-style: dashed; border-color: alpha(currentColor, 0.25); }

.knob-tile { padding: 6px 10px; border-radius: 12px; border: 3px solid transparent; background: none; box-shadow: none; }
.knob-tile:hover { border-color: alpha(@accent_bg_color, 0.55); }
.knob-tile.selected { border-color: @accent_bg_color; }

.overflow-chip { padding: 2px 8px; border-radius: 99px; }
.status-dot { font-size: 1.1em; }
.status-ok { color: @success_color; }
.status-bad { color: @error_color; }
.status-warn { color: @warning_color; }
.log-view { font-family: monospace; font-size: 0.9em; }
.icon-cell { padding: 4px; border-radius: 8px; min-width: 0; }
.icon-cell picture { border-radius: 6px; }
.device-bg { background: alpha(currentColor, 0.04); border-radius: 14px; }
.props-title { font-weight: bold; }
"""


def install_css() -> None:
    prov = Gtk.CssProvider()
    prov.load_from_string(CSS)
    Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), prov,
                                              Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)


def ask_text(parent: Gtk.Widget, heading: str, body: str, initial: str, callback, ok_label: str | None = None) -> None:
    """Prompts for a single line of text; callback(text) is called only when confirmed."""
    dlg = Adw.AlertDialog(heading=heading, body=body)
    entry = Gtk.Entry(text=initial, activates_default=True)
    entry.select_region(0, -1)
    dlg.set_extra_child(entry)
    dlg.add_response("cancel", _("Cancel"))
    dlg.add_response("ok", ok_label or _("OK"))
    dlg.set_response_appearance("ok", Adw.ResponseAppearance.SUGGESTED)
    dlg.set_default_response("ok")
    dlg.set_close_response("cancel")

    def on_resp(d, resp):
        if resp == "ok":
            txt = entry.get_text().strip()
            if txt:
                callback(txt)
    dlg.connect("response", on_resp)
    dlg.present(parent.get_root() if parent else None)
    entry.grab_focus()


def confirm(parent: Gtk.Widget, heading: str, body: str, ok_label: str, callback, destructive: bool = False) -> None:
    dlg = Adw.AlertDialog(heading=heading, body=body)
    dlg.add_response("cancel", _("Cancel"))
    dlg.add_response("ok", ok_label)
    dlg.set_response_appearance("ok", Adw.ResponseAppearance.DESTRUCTIVE if destructive else Adw.ResponseAppearance.SUGGESTED)
    dlg.set_default_response("cancel")
    dlg.set_close_response("cancel")
    dlg.connect("response", lambda d, r: callback() if r == "ok" else None)
    dlg.present(parent.get_root() if parent else None)


def run_async(cmd: list[str], callback, timeout: float = 20.0) -> None:
    """Runs the command in the background; callback(returncode, stdout, stderr) is called in the main loop."""
    def work():
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
            rc, out, err = r.returncode, r.stdout, r.stderr
        except Exception as e:  # noqa: BLE001
            rc, out, err = -1, "", str(e)
        GLib.idle_add(lambda: (callback(rc, out, err), False)[1])
    threading.Thread(target=work, daemon=True).start()


def run_quiet(cmd: list[str], timeout: float = 5.0) -> tuple[int, str, str]:
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return r.returncode, r.stdout, r.stderr
    except Exception as e:  # noqa: BLE001
        return -1, "", str(e)


def clear_children(widget: Gtk.Widget) -> None:
    child = widget.get_first_child()
    while child is not None:
        nxt = child.get_next_sibling()
        if isinstance(widget, Gtk.Box) or isinstance(widget, Gtk.Fixed) or isinstance(widget, Gtk.FlowBox) or isinstance(widget, Gtk.ListBox):
            widget.remove(child)
        else:
            child.unparent()
        child = nxt


def hex_to_rgba(h: str) -> Gdk.RGBA:
    c = Gdk.RGBA()
    if not c.parse(h):
        c.parse("#000000")
    return c


def rgba_to_hex(c: Gdk.RGBA) -> str:
    return "#%02x%02x%02x" % (round(c.red * 255), round(c.green * 255), round(c.blue * 255))
