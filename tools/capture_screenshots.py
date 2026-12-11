"""Capture README screenshots: drives the settings window in-process and snapshots each state.

    N4BAR_LANG=en python3 tools/capture_screenshots.py config.example.toml /tmp/shots
"""
import sys, os, traceback
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
LANG = os.environ.get("N4BAR_LANG", "en")

import gi
gi.require_version("Gtk", "4.0"); gi.require_version("Adw", "1")
from gi.repository import GLib
from n4bar.gui.window import SettingsApp, _snapshot_window
from n4bar.gui.palette import DND_PALETTE
import logging; logging.getLogger("n4bar").setLevel(logging.ERROR)


OUT = sys.argv[2]; os.makedirs(OUT, exist_ok=True)
app = SettingsApp(config_path=sys.argv[1], quit_after=0)   # use a COPY of your config: the script edits it in memory only, but never point it at the live file
steps, errors = [], []
def step(name, fn): steps.append((name, fn))
def run_steps():
    if not steps:
        app.win.model._set_dirty(False); app.win.close(); return False
    name, fn = steps.pop(0)
    try: fn()
    except Exception: errors.append(name); traceback.print_exc()
    def shot(tries=4):
        try:
            _snapshot_window(app.win, os.path.join(OUT, f"{name}.png"))
        except Exception as e:
            if tries > 1:
                GLib.timeout_add(600, lambda: shot(tries - 1)); return False
            errors.append(name + ": " + str(e))
        run_steps(); return False
    GLib.timeout_add(900, shot)
    return False
w = lambda: app.win
dv = lambda: app.win.device_view
step("01-device", lambda: None)
step("02-key-selected", lambda: dv().select(("key", 0, 2)))
step("03-key-drop-shortcut", lambda: dv().drop_on_key(10, DND_PALETTE + "hotkey"))
step("04-strip-tile", lambda: dv().select(("strip", 0, 3)))
step("05-strip-add-text", lambda: dv().drop_on_strip(2, DND_PALETTE + "text"))
step("06-strip-media-page", lambda: (dv().strip_bar.dropdown.set_selected(1), dv().select(("strip", 1, 1))))
step("07-knob", lambda: dv().select(("knob", 1)))
step("08-key-stateful", lambda: (dv().key_bar.dropdown.set_selected(1), dv().select(("key", 1, 2))))
step("09-settings", lambda: w().stack.set_visible_child_name("settings"))
step("10-log", lambda: w().stack.set_visible_child_name("log"))
app.connect("activate", lambda a: GLib.timeout_add(1800, run_steps))
rc = app.run([]); print("rc", rc, "errors", errors)
