"""n4bar settings GUI (GTK4 + libadwaita). Entry point: `n4bar gui`."""
from __future__ import annotations

import logging
import sys


def main(config_path: str | None = None, quit_after: float = 0, screenshot: str | None = None) -> int:
    try:
        import gi
        gi.require_version("Gtk", "4.0")
        gi.require_version("Adw", "1")
        from gi.repository import Adw  # noqa: F401
    except (ImportError, ValueError) as e:
        print("GTK4 / libadwaita Python bindings not found:", e, file=sys.stderr)
        print("Install: sudo pacman -S python-gobject gtk4 libadwaita", file=sys.stderr)
        return 2
    # Keep the preview from logging a "does not fit" warning on every draw
    logging.getLogger("n4bar").setLevel(logging.ERROR)
    from .window import SettingsApp
    app = SettingsApp(config_path=config_path, quit_after=quit_after, screenshot=screenshot)
    return app.run([sys.argv[0]])
