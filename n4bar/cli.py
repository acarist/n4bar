"""Command line: n4bar run | events | test-strip | preview | gui"""
from __future__ import annotations

import argparse
import locale
import sys
import time


def cmd_list(_a) -> int:
    from .hidraw import enumerate_devices
    devs = enumerate_devices()
    if not devs:
        print("No device found (5548:1021/1008/1023; check the udev rule and the cable)")
        return 1
    for d in devs:
        print(d)
    return 0


def cmd_events(a) -> int:
    from .protocol import N4Pro
    dev = N4Pro.open_first()
    if dev is None:
        print("No device found"); return 1
    print(f"Connected: {dev.info}  firmware={dev.firmware}")
    print("Listening for events (Ctrl-C to quit)...")
    t_end = time.time() + a.seconds if a.seconds else None
    try:
        while t_end is None or time.time() < t_end:
            ev = dev.read_event(0.5)
            if ev is None:
                continue
            raw = ev.raw[:16].hex(" ") if a.raw or ev.kind == "unknown" else ""
            print(f"{time.strftime('%H:%M:%S')} {ev} {raw}", flush=True)
    except KeyboardInterrupt:
        pass
    finally:
        dev.close()
    return 0


def cmd_test_strip(a) -> int:
    from .protocol import N4Pro, STRIP_SIZE
    from .render import test_pattern
    dev = N4Pro.open_first()
    if dev is None:
        print("No device found"); return 1
    print(f"Connected: {dev.info} firmware={dev.firmware}")
    dev.initialize()
    img = test_pattern(STRIP_SIZE)
    if a.out:
        img.save(a.out); print("preview:", a.out)
    dev.set_strip(img)
    print("Test pattern sent to the strip.")
    dev.close()
    return 0


def cmd_preview(a) -> int:
    from .app import App
    app = App(a.config, headless=True)
    img = app.render_strip()
    img.save(a.out)
    print("written:", a.out)
    return 0


def _first_run(a) -> None:
    """Copy the example config to ~/.config/n4bar/ when no config was given and none exists yet."""
    if getattr(a, "config", None):
        return
    from .config import DEFAULT_PATH, ensure_default_config
    if ensure_default_config():
        print(f"created {DEFAULT_PATH} from the example config", file=sys.stderr)


def cmd_gui(a) -> int:
    _first_run(a)
    from .gui import main as gui_main
    return gui_main(a.config, quit_after=a.quit_after, screenshot=a.screenshot)


def cmd_run(a) -> int:
    _first_run(a)
    from .app import App
    app = App(a.config)
    return app.run()


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="n4bar", description="Standalone touch strip / key tool for the Mirabox Stream Dock N4 Pro")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list", help="list connected devices").set_defaults(fn=cmd_list)
    e = sub.add_parser("events", help="print raw events (debugging)")
    e.add_argument("--seconds", type=float, default=0, help="exit after this many seconds")
    e.add_argument("--raw", action="store_true", help="also show raw bytes")
    e.set_defaults(fn=cmd_events)
    t = sub.add_parser("test-strip", help="draw a numbered test pattern on the strip")
    t.add_argument("--out", help="also save the pattern as PNG")
    t.set_defaults(fn=cmd_test_strip)
    v = sub.add_parser("preview", help="render the strip to PNG from the config (no device needed)")
    v.add_argument("--config", default=None)
    v.add_argument("--out", default="strip-preview.png")
    v.set_defaults(fn=cmd_preview)
    g = sub.add_parser("gui", help="open the settings window (GTK4/libadwaita)")
    g.add_argument("--config", default=None)
    g.add_argument("--quit-after", type=float, default=0, help=argparse.SUPPRESS)   # testing: quit after N seconds
    g.add_argument("--screenshot", default=None, help=argparse.SUPPRESS)            # testing: save a PNG before quitting
    g.set_defaults(fn=cmd_gui)
    r = sub.add_parser("run", help="run the service")
    r.add_argument("--config", default=None)
    r.set_defaults(fn=cmd_run)
    a = p.parse_args(argv)
    try:
        locale.setlocale(locale.LC_TIME, "")   # localized month/weekday names in strftime
    except locale.Error:
        pass
    return a.fn(a)
