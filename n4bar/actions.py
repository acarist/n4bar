"""Actions: open app, command, URL, shortcut (uinput), audio, page, brightness."""
from __future__ import annotations

import logging
import os
import shutil
import subprocess
import time

log = logging.getLogger("n4bar.actions")

DESKTOP_DIRS = [
    os.path.expanduser("~/.local/share/applications"),
    "/usr/share/applications",
    "/usr/local/share/applications",
    "/var/lib/flatpak/exports/share/applications",
    os.path.expanduser("~/.local/share/flatpak/exports/share/applications"),
]


def find_desktop(name: str) -> dict | None:
    """'firefox' or 'org.mozilla.firefox' -> {path, Name, Icon, Exec}"""
    # Names like "org.telegram.desktop" may already end in ".desktop"; try both
    candidates = [name + ".desktop"] + ([name] if name.endswith(".desktop") else [])
    for d in DESKTOP_DIRS:
        for fn in candidates:
            p = os.path.join(d, fn)
            if os.path.exists(p):
                break
        else:
            continue
        if True:
            info = {"path": p, "id": fn[:-8]}
            try:
                with open(p, errors="replace") as f:
                    in_main = False
                    for line in f:
                        line = line.strip()
                        if line.startswith("["):
                            in_main = line == "[Desktop Entry]"
                            continue
                        if in_main and "=" in line:
                            k, v = line.split("=", 1)
                            if k in ("Name", "Icon", "Exec") and k not in info:
                                info[k] = v
            except OSError:
                pass
            return info
    return None


def spawn(cmd, shell=False):
    try:
        subprocess.Popen(cmd, shell=shell, start_new_session=True,
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception as e:
        log.error("could not run command %r: %s", cmd, e)


class Hotkeys:
    """Virtual keyboard via evdev/uinput. Works on Wayland and X11."""
    MODS = {"ctrl": "KEY_LEFTCTRL", "control": "KEY_LEFTCTRL", "alt": "KEY_LEFTALT",
            "shift": "KEY_LEFTSHIFT", "super": "KEY_LEFTMETA", "meta": "KEY_LEFTMETA", "win": "KEY_LEFTMETA",
            "altgr": "KEY_RIGHTALT"}
    ALIASES = {"enter": "KEY_ENTER", "return": "KEY_ENTER", "esc": "KEY_ESC", "escape": "KEY_ESC",
               "space": "KEY_SPACE", "tab": "KEY_TAB", "backspace": "KEY_BACKSPACE", "delete": "KEY_DELETE",
               "up": "KEY_UP", "down": "KEY_DOWN", "left": "KEY_LEFT", "right": "KEY_RIGHT",
               "home": "KEY_HOME", "end": "KEY_END", "pageup": "KEY_PAGEUP", "pagedown": "KEY_PAGEDOWN",
               "playpause": "KEY_PLAYPAUSE", "play": "KEY_PLAY", "pause": "KEY_PAUSE", "next": "KEY_NEXTSONG",
               "prev": "KEY_PREVIOUSSONG", "previous": "KEY_PREVIOUSSONG", "stop": "KEY_STOPCD",
               "mute": "KEY_MUTE", "volumeup": "KEY_VOLUMEUP", "volumedown": "KEY_VOLUMEDOWN",
               "print": "KEY_SYSRQ", "printscreen": "KEY_SYSRQ", "minus": "KEY_MINUS", "equal": "KEY_EQUAL",
               "plus": "KEY_KPPLUS", "comma": "KEY_COMMA", "dot": "KEY_DOT", "period": "KEY_DOT",
               "slash": "KEY_SLASH", "semicolon": "KEY_SEMICOLON", "apostrophe": "KEY_APOSTROPHE",
               "grave": "KEY_GRAVE", "brightnessup": "KEY_BRIGHTNESSUP", "brightnessdown": "KEY_BRIGHTNESSDOWN",
               "calc": "KEY_CALC", "www": "KEY_WWW", "mail": "KEY_MAIL", "search": "KEY_SEARCH"}

    def __init__(self):
        self.ui = None
        self.err = None

    def _ensure(self):
        if self.ui or self.err:
            return
        try:
            from evdev import UInput, ecodes
            caps = {ecodes.EV_KEY: [v for k, v in ecodes.ecodes.items() if k.startswith("KEY_") and v < 0x2ff]}
            self.ui = UInput(caps, name="n4bar-virtual-keyboard")
            self.ecodes = ecodes
            time.sleep(0.3)  # so the desktop environment notices the new keyboard
        except Exception as e:
            self.err = e
            log.error("could not open uinput keyboard (%s). Is python-evdev installed, is /dev/uinput writable?", e)

    def parse(self, combo: str) -> list[str]:
        out = []
        for part in combo.lower().replace(" ", "").split("+"):
            if part in self.MODS:
                out.append(self.MODS[part])
            elif part in self.ALIASES:
                out.append(self.ALIASES[part])
            elif len(part) == 1:
                out.append("KEY_" + part.upper())
            elif part.startswith("f") and part[1:].isdigit():
                out.append("KEY_" + part.upper())
            else:
                out.append("KEY_" + part.upper())
        return out

    def press(self, combo: str):
        self._ensure()
        if not self.ui:
            return
        e = self.ecodes
        keys = []
        for name in self.parse(combo):
            code = e.ecodes.get(name)
            if code is None:
                log.error("unknown key: %s", name)
                return
            keys.append(code)
        for k in keys:
            self.ui.write(e.EV_KEY, k, 1)
            self.ui.syn()
            time.sleep(0.01)
        for k in reversed(keys):
            self.ui.write(e.EV_KEY, k, 0)
            self.ui.syn()
            time.sleep(0.01)


class Actions:
    def __init__(self, app):
        self.app = app
        self.hotkeys = Hotkeys()

    def run(self, action: dict | None, delta: int = 0):
        if not action:
            return
        t = action.get("type", "")
        try:
            getattr(self, "do_" + t, self.do_unknown)(action, delta)
        except Exception as e:
            log.exception("action error %s: %s", t, e)

    def do_unknown(self, a, _):
        log.error("unknown action type: %r", a)

    def _activate_via_shell(self, desktop_id: str) -> bool:
        """If the GNOME Shell extension (packaging/gnome-extension) exists: raise the app if running, otherwise launch it."""
        try:
            r = subprocess.run(["gdbus", "call", "--session", "--dest", "org.n4bar.Activate",
                                "--object-path", "/org/n4bar/Activate",
                                "--method", "org.n4bar.Activate.Activate", desktop_id],
                               capture_output=True, text=True, timeout=3)
            return r.returncode == 0 and "true" in r.stdout
        except Exception:
            return False

    def do_app(self, a, _):
        name = a.get("desktop") or a.get("app")
        info = find_desktop(name) if name else None
        if info and not a.get("new_window") and self._activate_via_shell(info["id"] + ".desktop"):
            return
        if info and shutil.which("gtk-launch"):
            spawn(["gtk-launch", info["id"]])
        elif info and info.get("Exec"):
            exe = " ".join(p for p in info["Exec"].split() if not p.startswith("%"))
            spawn(exe, shell=True)
        elif a.get("command"):
            spawn(a["command"], shell=True)
        else:
            log.error("app not found: %s", name)

    def do_command(self, a, _):
        spawn(a["command"], shell=True)

    def do_url(self, a, _):
        spawn(["xdg-open", a["url"]])

    def do_hotkey(self, a, _):
        self.hotkeys.press(a["keys"])

    def do_media(self, a, _):
        self.hotkeys.press(a.get("action", "playpause"))

    def do_volume(self, a, delta):
        step = int(a.get("delta", 5))
        if delta:
            step = abs(step) * (1 if delta > 0 else -1)
        if "set" in a:
            self.app.volume.set(int(a["set"]))
        else:
            self.app.volume.change(step)
        self.app.dirty = True

    def do_mute(self, a, _):
        self.app.volume.toggle_mute()
        self.app.dirty = self.app.dirty_keys = True

    def do_page(self, a, delta):
        if "goto" in a:
            self.app.goto_page(int(a["goto"]) - 1)
        else:
            step = int(a.get("delta", 1))
            if delta:
                step = abs(step) * (1 if delta > 0 else -1)
            self.app.goto_page(self.app.page + step)

    def do_keypage(self, a, delta):
        if "goto" in a:
            self.app.goto_keypage(int(a["goto"]) - 1)
        else:
            step = int(a.get("delta", 1))
            if delta:
                step = abs(step) * (1 if delta > 0 else -1)
            self.app.goto_keypage(self.app.keypage + step)

    def do_mic(self, a, _):
        self.app.mic.toggle()
        self.app.dirty = self.app.dirty_keys = True

    def do_camera(self, a, _):
        self.app.camera.toggle()
        if self.app.camera.error:
            log.error("could not toggle camera: %s (see README for the sudo rule)", self.app.camera.error)
        self.app.dirty_keys = True

    def do_dnd(self, a, _):
        self.app.dnd.toggle()
        self.app.dirty_keys = True

    def do_lock(self, a, _):
        spawn(["loginctl", "lock-session"])

    def do_brightness(self, a, delta):
        step = int(a.get("delta", 10))
        if delta:
            step = abs(step) * (1 if delta > 0 else -1)
        if "set" in a:
            self.app.set_brightness(int(a["set"]))
        else:
            self.app.set_brightness(self.app.brightness + step)

    def do_sleep(self, a, _):
        self.app.toggle_sleep()

    def do_none(self, a, _):
        pass
