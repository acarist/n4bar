"""Action and strip widget definitions: palette entries, default values, field lists.

Field types: ("entry", key, title, default, description)
              ("spin",  key, title, default, (min, max, step, digits))
              ("switch", key, title, default)
              ("combo", key, title, default, [(value, label), ...])
              ("app", key, title)           -> .desktop picker
              ("hotkey", key, title)        -> hotkey recorder
              ("mode", (key1, key2), title, [(key, label, default, range)])  -> single-choice, like delta/goto
"""
from __future__ import annotations

from ..app import DEFAULT_WIDTHS, STATEFUL
from ..i18n import _

MEDIA_ACTIONS = [("playpause", _("Play / Pause")), ("next", _("Next track")), ("prev", _("Previous track")),
                 ("stop", _("Stop")), ("play", _("Play")), ("pause", _("Pause")),
                 ("mute", _("Mute (key)")), ("volumeup", _("Volume up (key)")), ("volumedown", _("Volume down (key)"))]

# ---- actions (key, knob, strip tile, on_tap) ----
ACTIONS: dict[str, dict] = {
    "app": dict(label=_("Application"), icon="application-x-executable",
                desc=_("Launches an installed application; raises its window if already running"),
                defaults={"desktop": ""},
                fields=[("app", "desktop", _("Application")),
                        ("switch", "new_window", _("Always open a new window"), False)]),
    "command": dict(label=_("Command"), icon="utilities-terminal", desc=_("Runs a shell command"),
                    defaults={"command": ""},
                    fields=[("entry", "command", _("Command"), "", _("e.g. flatpak run org.gimp.GIMP"))]),
    "url": dict(label="URL", icon="web-browser", desc=_("Opens the link in the default browser"),
                defaults={"url": "https://"},
                fields=[("entry", "url", _("Address"), "https://", "")]),
    "hotkey": dict(label=_("Keyboard shortcut"), icon="input-keyboard", desc=_("Sends a key combination (uinput)"),
                   defaults={"keys": ""},
                   fields=[("hotkey", "keys", _("Shortcut"))]),
    "media": dict(label=_("Media"), icon="multimedia-player", desc=_("Play/pause, next, previous..."),
                  defaults={"action": "playpause"},
                  fields=[("combo", "action", _("Media action"), "playpause", MEDIA_ACTIONS)]),
    "volume": dict(label=_("Volume ±"), icon="audio-volume-high", desc=_("Raises/lowers the volume or sets a fixed level"),
                   defaults={"delta": 5},
                   fields=[("mode", ("delta", "set"), _("Volume"),
                            [("delta", _("Change (±%)"), 5, (-100, 100, 1)), ("set", _("Set (%)"), 50, (0, 100, 1))])]),
    "mute": dict(label=_("Mute"), icon="audio-volume-muted", desc=_("Mutes / unmutes the speaker (stateful)"), defaults={}, fields=[]),
    "mic": dict(label=_("Microphone"), icon="microphone-sensitivity-high", desc=_("Mutes / unmutes all microphones (stateful)"), defaults={}, fields=[]),
    "camera": dict(label=_("Camera"), icon="camera-web", desc=_("Disables / enables the camera (uvcvideo, needs a sudo rule)"), defaults={}, fields=[]),
    "meeting": dict(label=_("Meeting control"), icon="microphone-sensitivity-high",
                    desc=_("Toggles mic / camera inside the running meeting app (Meet, Zoom, Teams, Slack...) via its own shortcut"),
                    defaults={"control": "mic", "app": "auto"},
                    fields=[("combo", "control", _("Control"), "mic",
                             [("mic", _("Microphone")), ("camera", _("Camera")), ("hand", _("Raise hand")), ("leave", _("Leave"))]),
                            ("combo", "app", _("Meeting app"), "auto",
                             [("auto", _("Auto (most recent meeting window)")), ("meet", "Google Meet"), ("zoom", "Zoom"),
                              ("teams", "Microsoft Teams"), ("slack", "Slack"), ("discord", "Discord"),
                              ("jitsi", "Jitsi"), ("webex", "Webex")]),
                            ("combo", "fallback", _("If no meeting window"), "system",
                             [("system", _("Mic: mute system microphones")), ("none", _("Do nothing"))]),
                            ("switch", "restore_focus", _("Return focus to the previous window"), True)]),
    "dnd": dict(label=_("Do not disturb"), icon="notifications-disabled", desc=_("Turns GNOME notification banners off / on"), defaults={}, fields=[]),
    "lock": dict(label=_("Lock"), icon="system-lock-screen", desc=_("Locks the session"), defaults={}, fields=[]),
    "page": dict(label=_("Strip page"), icon="go-next", desc=_("Switches the touch strip page"),
                 defaults={"delta": 1},
                 fields=[("mode", ("delta", "goto"), _("Page"),
                          [("delta", _("Forward / back (steps)"), 1, (-10, 10, 1)), ("goto", _("Specific page (number)"), 1, (1, 50, 1))])]),
    "keypage": dict(label=_("Key page"), icon="input-keyboard", desc=_("Switches the key page"),
                    defaults={"delta": 1},
                    fields=[("mode", ("delta", "goto"), _("Key page"),
                             [("delta", _("Forward / back (steps)"), 1, (-10, 10, 1)), ("goto", _("Specific page (number)"), 1, (1, 50, 1))])]),
    "brightness": dict(label=_("Brightness"), icon="display-brightness", desc=_("Device screen brightness"),
                       defaults={"delta": 10},
                       fields=[("mode", ("delta", "set"), _("Brightness"),
                                [("delta", _("Change (±)"), 10, (-100, 100, 1)), ("set", _("Set"), 60, (0, 100, 1))])]),
    "sleep": dict(label=_("Screen sleep"), icon="video-display", desc=_("Turns the device screen off / on (stateful)"), defaults={}, fields=[]),
}

# ---- strip components (widgets) ----
WIDGETS: dict[str, dict] = {
    "clock": dict(label=_("Clock"), icon="preferences-system-time", desc=_("Time with the date below (strftime)"),
                  defaults={"format": "%H:%M", "sub": "%d %b %a"},
                  fields=[("entry", "format", _("Time format"), "%H:%M", _("strftime, e.g. %H:%M")),
                          ("entry", "sub", _("Second line"), "%d %b %A", _("strftime, e.g. %d %b %a"))]),
    "date": dict(label=_("Date"), icon="x-office-calendar", desc=_("Date and weekday"),
                 defaults={"format": "%d.%m"},
                 fields=[("entry", "format", _("Date format"), "%d.%m", "strftime")]),
    "cpu": dict(label="CPU", icon="utilities-system-monitor", desc=_("CPU usage with a bar"),
                defaults={}, fields=[("entry", "label", _("Title"), "CPU", "")]),
    "gpu": dict(label="GPU", icon="video-display", desc=_("GPU usage, temperature, VRAM"),
                defaults={}, fields=[("entry", "label", _("Title"), "GPU", "")]),
    "ram": dict(label="RAM", icon="drive-harddisk", desc=_("Memory usage"),
                defaults={}, fields=[("entry", "label", _("Title"), "RAM", "")]),
    "volume_widget": dict(label=_("Volume meter"), icon="audio-volume-high", type="volume",
                          desc=_("Volume percentage and bar; tap to mute"),
                          defaults={"on_tap": {"type": "mute"}},
                          fields=[("entry", "label", _("Title"), _("Volume"), "")]),
    "text": dict(label=_("Text / command output"), icon="text-x-generic", desc=_("Fixed text or the first line of a command's output"),
                 defaults={"text": "Hello"},
                 fields=[("entry", "label", _("Title"), "", _("optional small title")),
                         ("entry", "text", _("Text"), "", _("fixed text (used when command is empty)")),
                         ("entry", "command", _("Command"), "", _("first line of its output is shown")),
                         ("spin", "interval", _("Refresh (s)"), 5, (1, 3600, 1, 0)),
                         ("spin", "size", _("Font size"), 28, (10, 90, 1, 0))]),
    "spacer": dict(label=_("Spacer"), icon="view-more-horizontal", desc=_("Invisible gap"), defaults={}, fields=[]),
}

WIDGET_TYPES = {v.get("type", k) for k, v in WIDGETS.items()}       # type values in the config
STRIP_ACTION_TYPES = [t for t in ACTIONS if t != "volume"]           # "volume" is an indicator on the strip
KEY_ACTION_TYPES = list(ACTIONS)
KNOB_ACTION_TYPES = list(ACTIONS)

PALETTE = [
    (_("Actions"), [(t, ACTIONS[t]) for t in ACTIONS]),
    (_("Strip widgets"), [(k, WIDGETS[k]) for k in WIDGETS]),
]


def palette_entry(pid: str) -> dict | None:
    return ACTIONS.get(pid) or WIDGETS.get(pid)


def type_label(t: str) -> str:
    for k, v in WIDGETS.items():
        if v.get("type", k) == t:
            return v["label"]
    if t in ACTIONS:
        return ACTIONS[t]["label"]
    return t or _("None")


def action_label(t: str) -> str:
    """Label in an action context (key/knob): 'volume' -> 'Ses ±'."""
    if t in ACTIONS:
        return ACTIONS[t]["label"]
    return type_label(t)


def type_icon(t: str) -> str:
    for k, v in WIDGETS.items():
        if v.get("type", k) == t:
            return v["icon"]
    return ACTIONS.get(t, {}).get("icon", "image-missing")


def new_action(pid: str) -> dict:
    """New action dict for key/knob/on_tap."""
    spec = ACTIONS[pid]
    return {"type": pid, **{k: (dict(v) if isinstance(v, dict) else v) for k, v in spec["defaults"].items()}}


def new_strip_item(pid: str) -> dict:
    """Strip tile from a palette entry."""
    spec = palette_entry(pid)
    t = spec.get("type", pid)
    item = {"type": t}
    item.update({k: (dict(v) if isinstance(v, dict) else v) for k, v in spec["defaults"].items()})
    item["width"] = DEFAULT_WIDTHS.get(t, 150)
    if pid in ACTIONS:
        item["label"] = spec["label"] if pid not in ("app",) else ""
        if pid not in STATEFUL and pid != "app":
            item["icon"] = spec["icon"]
    return item


def strip_spec_for(t: str) -> dict:
    """Strip tile type -> field definition (widget or action)."""
    for k, v in WIDGETS.items():
        if v.get("type", k) == t:
            return v
    return ACTIONS.get(t, dict(label=t, icon="", desc="", defaults={}, fields=[]))


def summarize(action: dict | None) -> str:
    """Short summary of an action (knob cards, lists)."""
    if not action:
        return "—"
    t = action.get("type", "")
    lab = action_label(t)
    if t == "app":
        return f"{lab}: {action.get('desktop') or action.get('app') or '?'}"
    if t == "command":
        return f"{lab}: {action.get('command', '')[:24]}"
    if t == "url":
        return f"{lab}: {action.get('url', '')[:24]}"
    if t == "hotkey":
        return f"{lab}: {action.get('keys', '')}"
    if t == "media":
        return f"{lab}: {dict(MEDIA_ACTIONS).get(action.get('action'), action.get('action'))}"
    if t in ("volume", "brightness"):
        return f"{lab} {action['set']}" if "set" in action else f"{lab} {int(action.get('delta', 0)):+d}"
    if t in ("page", "keypage"):
        return f"{lab} → {action['goto']}" if "goto" in action else f"{lab} {int(action.get('delta', 1)):+d}"
    return lab
