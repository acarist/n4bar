# n4bar

*Türkçe: [README.tr.md](README.tr.md)*

A standalone Linux tool for the Mirabox Stream Dock **N4 Pro / N4 Pro E** (USB `5548:1021`,
`5548:1008`). There is no vendor software for Linux; n4bar talks to the device directly over
USB-HID and drives the touch strip much like the vendor's "Touch Bar Mode":

- **Pages** on the strip: swipe left/right to switch, the page name flashes briefly.
- Strip tiles: **clock**, date, **CPU**, **GPU**, **RAM**, **volume** (bar + percent), free text /
  command output, and tap-to-run actions (application, command, URL, keyboard shortcut, media).
- 10 physical keys: icon + label + action; **key pages** (e.g. Apps / Meeting) switched with a knob.
- Stateful keys: speaker, microphone, camera and do-not-disturb turn red when muted/disabled.
- Meeting keys: toggle mic / camera inside Google Meet, Zoom, Teams, Slack huddles, Discord, Jitsi or
  Webex by sending the app its own shortcut (the system-level `mic` / `camera` actions are not seen
  by meeting apps, and the camera module cannot be unloaded while a call is using it).
- 4 rotary knobs: rotate left/right and press actions (volume, brightness, page, media...).
- Knob LED colors, screen brightness, vibration, idle dimming.
- A **settings window** (`n4bar gui`, GTK4 + libadwaita) with drag-and-drop editing and live previews.
- Interface languages: English and Turkish (picked from the system locale, see [Languages](#languages)).

It does not need OpenDeck or any other Stream Deck software. **Do not run it alongside OpenDeck**;
both programs would draw to the device and the screen gets garbled.

![Schematic rendering of the N4 Pro showing the strip, the ten keys and the four knobs](docs/images/device.png)

*Schematic rendering of the device: the strip and key images are the real output of the renderer
(`config.example.toml`), not a photo.*

## Screenshots

![Settings window walkthrough](docs/images/demo.gif)

*Walkthrough: selecting a key, dropping a shortcut from the palette, editing a strip tile, adding a
text tile, knob actions, a stateful key page, general settings and the log.
([MP4 version](docs/images/demo.mp4))*

| | |
|---|---|
| ![Device tab (English)](docs/images/gui-device-en.png) *Device tab, English* | ![Device tab (Turkish)](docs/images/gui-device-tr.png) *Device tab, Turkish* |
| ![Key editor](docs/images/gui-key-editor.png) *Key properties: label, icon, application picker* | ![Strip editor](docs/images/gui-strip-editor.png) *Strip tile editor; the 784 px budget bar turns red when a tile does not fit* |
| ![Knob editor](docs/images/gui-knob-editor.png) *Knob rotate / press actions* | ![Stateful key](docs/images/gui-stateful-key-tr.png) *Stateful key (microphone) with on/off icon and label overrides* |
| ![General settings](docs/images/gui-settings.png) *General settings* | ![Strip preview](docs/images/strip-preview.png) *`n4bar preview` output: the 800x148 strip image exactly as sent to the device* |

The images are generated with `tools/capture_screenshots.py` and `tools/device_mockup.py`.

## Requirements (CachyOS / Arch)

```bash
sudo pacman -S python-pillow python-psutil python-evdev librsvg
sudo pacman -S python-gobject gtk4 libadwaita     # settings window (usually present on GNOME)
```

- `python-pillow`: required (rendering)
- `python-psutil`: optional (CPU/RAM; falls back to /proc)
- `python-evdev`: for `hotkey` and `media` actions (uinput virtual keyboard)
- `librsvg` (`rsvg-convert`): SVG icons
- `python-gobject`, `gtk4`, `libadwaita`: the `n4bar gui` settings window

## Installation

### Arch / CachyOS

Pre-built packages come from the project's own pacman repository (hosted on GitHub Pages). Add to
`/etc/pacman.conf`:

```ini
[n4bar]
SigLevel = Optional TrustAll
Server = https://acarist.github.io/n4bar
```

then:

```bash
sudo pacman -Syu n4bar
systemctl --user enable --now n4bar
n4bar gui
```

Alternatives: download `n4bar-X.Y.Z-1-any.pkg.tar.zst` from the
[releases page](https://github.com/acarist/n4bar/releases) and install it with `sudo pacman -U <file>`,
or build from the AUR (`yay -S n4bar`, or `n4bar-git` for the latest commit) once the packages are
published there.

The package installs the launcher, the systemd user unit (`/usr/lib/systemd/user/n4bar.service`),
the udev rule, the app-menu entry and the GNOME extension. Unplug and replug the device once so the
udev rule applies; enable the extension with `gnome-extensions enable n4bar-activate@n4bar`. The
example config is copied to `~/.config/n4bar/config.toml` on the first run. The PKGBUILDs live in
`packaging/aur/`.

### From a checkout

```bash
./install.sh
```

This installs the `~/.local/bin/n4bar` launcher, the example `~/.config/n4bar/config.toml`, the
`n4bar.service` systemd user unit and an **n4bar Settings** entry in the application menu. If the
udev rule for the device is missing it is added with sudo.

```bash
n4bar run                              # try it by hand first, quit with Ctrl-C
systemctl --user enable --now n4bar    # start automatically with the session
```

## Commands

| Command | Purpose |
|---|---|
| `n4bar gui` | graphical settings window (see [Settings window](#settings-window)) |
| `n4bar list` | show connected devices |
| `n4bar events --raw` | print raw events (touch X/Y, swipes, knob codes) |
| `n4bar test-strip` | draw a numbered test pattern on the strip |
| `n4bar preview --out strip.png` | render the strip to a PNG from the config, no device needed |
| `n4bar run` | the service loop |

After suspend the device resets its screen; n4bar detects the resume from the clock jump and
re-initializes the device. All images are also re-sent every `full_refresh_seconds` (default 300).

## Settings window

`n4bar gui` (**n4bar Settings** in the application menu) opens a GTK4 + libadwaita window that
works much like the vendor's Stream Dock app:

- **Device** tab: a 2x5 key grid with a key-page selector, the 800x148 strip preview and the four
  knobs. Images are produced by the **same renderer** as the service (`App.render_key` /
  `render_strip`); the window never touches the device, only the service does.
- The **palette** on the left: actions (application, command, URL, shortcut, media, volume, mute,
  microphone, camera, do not disturb, lock, page, key page, brightness, screen sleep) and strip
  widgets (clock, date, CPU, GPU, RAM, volume meter, text/command output, spacer). **Drag** an entry
  onto a key or the strip, or select the target and **double-click** the palette entry. Strip tiles
  can be reordered by dragging; the 784 px budget is shown as a bar and tiles that do not fit are
  listed in red.
- The **properties** panel on the right: label, icon (search the system icon themes or pick a file),
  fields depending on the action type (installed `.desktop` list, shortcut recorder, media action,
  volume/brightness delta, page target...), and `icon_on/icon_off/label_on/label_off` for stateful
  actions.
- Page bars: add / delete / rename / reorder strip pages and key pages. Click a knob card to edit
  its rotate-left / rotate-right / press actions.
- **General settings**: brightness, LED brightness and the four LED colors, vibration, idle dimming,
  full refresh interval, swipe direction, theme, GPU card, page-name display time.
- **Log**: output of `journalctl --user -u n4bar`.
- Header bar: service status with start/stop/restart; **Save and apply** writes config.toml (after
  taking a `config.toml.bak` backup) and restarts the service. The menu offers import/export and a
  reset to `config.example.toml`. Unsaved changes are confirmed on close.

The TOML is written by `n4bar/tomlwrite.py`; comments are not preserved but every field is kept
(`tests/test_config_roundtrip.py`, `python3 -m unittest`).

## Languages

The window and the texts drawn on the device (e.g. "Muted", "Mic off") follow the system language:
Turkish when the locale is `tr_*`, English otherwise. Override with `N4BAR_LANG=tr n4bar gui` (or
set `Environment=N4BAR_LANG=tr` in the service unit). Translations live in `n4bar/locale/<code>.json`;
see [CONTRIBUTING.md](CONTRIBUTING.md) to add a language.

## Configuration

File: `~/.config/n4bar/config.toml` (example: `config.example.toml`). After editing, run
`systemctl --user restart n4bar` (or use *Save and apply* in `n4bar gui`).

The strip is 800 px wide. Each tile has a `width` (default 150) with a 10 px gap between tiles;
tiles that do not fit are skipped with a warning. Check a page with `n4bar preview` before using it.

Tile types:

| type | fields | description |
|---|---|---|
| `clock` | `format`, `sub` | time (strftime) with the date below |
| `date` | `format` | date |
| `cpu`, `ram`, `gpu` | `label` | percentage and bar; GPU also shows temperature and VRAM (AMD sysfs / nvidia-smi) |
| `volume` | `label`, `on_tap` | default audio output; tap mutes |
| `text` | `text` or `command`, `interval`, `size` | fixed text or the first line of a command's output |
| `spacer` | `width` | gap |
| `app` | `desktop`, `new_window` | `.desktop` name; icon and label come from it. If the app is running its window is raised (needs the GNOME extension); `new_window = true` always opens a new window |
| `command` | `command` | shell command |
| `url` | `url` | `xdg-open` |
| `hotkey` | `keys` | e.g. `ctrl+alt+t`, `super+a` |
| `media` | `action` | `playpause`, `next`, `prev`, `mute`, `volumeup`... |
| `mute` | | toggle speaker mute |
| `page` | `delta` or `goto` | switch strip page |
| `keypage` | `delta` or `goto` | switch key page |
| `mic` | | mute / unmute all microphones (system level, PipeWire) |
| `camera` | | disable / enable the camera (uvcvideo; needs a sudo rule, see packaging/n4bar-sudoers). Fails while an app is streaming from the camera |
| `meeting` | `control` (`mic`, `camera`, `hand`, `leave`), `app` (`auto`, `meet`, `zoom`, `teams`, `slack`, `discord`, `jitsi`, `webex`), `fallback`, `restore_focus` | toggles the control **inside the meeting app**: finds the meeting window through the GNOME extension, focuses it, sends the app's own shortcut (Meet `Ctrl+D`/`Ctrl+E`, Zoom `Alt+A`/`Alt+V`, Teams `Ctrl+Shift+M`/`Ctrl+Shift+O`, Slack huddle `Ctrl+Shift+Space`...) and returns focus. `auto` picks the most recently used meeting window. With no meeting window, `mic` falls back to the system-wide mute (`fallback = "none"` disables that) |
| `dnd` | | turn GNOME notification banners off / on |
| `lock` | | lock the session |

Key pages (`[[keypages]]`, each with `name` and `[[keypages.keys]]`, `index` 1..10 from the top
left; a single legacy `[[keys]]` list still works) and knobs (`[[knobs]]`, `index` 1..4) use the same
types in the form `action = { type = "...", ... }`. Extra actions: `volume` (`delta`/`set`),
`brightness` (`delta`/`set`), `sleep` (screen off/on).

Icons: a theme name (`firefox`, `utilities-terminal`, `media-playback-start`) or a file path
(`~/icons/x.png`). Monochrome symbolic icons are tinted with the theme text color automatically.

## How it works

The panel is a single 800x480 LCD; the touch strip is its 800x148 region. The tool draws the strip
as one JPEG with the `BGPIC` command, uploads 112x112 JPEGs to the keys with `BAT`, and decodes key,
knob, touch (X/Y) and swipe events from the device's `ACK OK` / `ACK ARX` reports. Details are in
`n4bar/protocol.py`. On this device (firmware `V4.N4 Pro E_HJDF.02.015`) horizontal swipes
sometimes arrive as `0x38`/`0x39` and sometimes as `0xB1`/`0xB2`, so the direction is computed
primarily from the finger movement (touch X delta).

Sources: the official Mirabox SDK (`StreamDock-Device-SDK`), `kriomant/mirabox`,
`ambiso/opendeck-akp05` and `mirajazz`.

## Raising a running app (GNOME extension)

On Wayland the only way to focus a window from outside is through GNOME Shell.
`packaging/gnome-extension/n4bar-activate@n4bar` is a tiny extension: it owns the D-Bus name
`org.n4bar.Activate`; `ListWindows()` / `FocusId(id)` back the `meeting` action, and `Activate("firefox.desktop")` does what a Dash click does (focus the most
recent window if running, otherwise launch). `install.sh` copies and enables it; on Wayland a
logout/login is sometimes needed. Without the extension the `app` action falls back to `gtk-launch`.

Manual test:

```bash
gdbus call --session --dest org.n4bar.Activate --object-path /org/n4bar/Activate --method org.n4bar.Activate.Activate firefox.desktop
```

## sudo rule for the camera key

The `camera` action unloads/loads the `uvcvideo` kernel module, which needs root. For a
password-less rule:

```bash
sudo install -m 440 packaging/n4bar-sudoers /etc/sudoers.d/n4bar
```

Replace `USERNAME` in the file with your user name. Without the rule the key logs an error and does nothing.

## Troubleshooting

- `No device found`: check `lsusb | grep 5548`, the udev rule and the permissions of `ls -l /dev/hidraw*`.
- Shortcuts do nothing: is `python-evdev` installed and `/dev/uinput` writable
  (`packaging/40-n4bar.rules` grants uaccess; replug the device or log in again)?
- Strip garbled: is OpenDeck closed? `pgrep -a opendeck`.
- Taps hit the wrong tile: look at the X values with `n4bar events --raw`; tiles are laid out left to
  right in config order.

## License

MIT, see [LICENSE](LICENSE).

## Development

```bash
python3 -m unittest              # all tests (GUI tests are skipped without GTK)
python3 tools/i18n_update.py     # sync translation catalogs with the sources
```

See [CONTRIBUTING.md](CONTRIBUTING.md).
