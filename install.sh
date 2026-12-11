#!/usr/bin/env bash
# n4bar installer: ~/.local/bin/n4bar launcher, example config, systemd user service, settings UI shortcut.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BIN="$HOME/.local/bin"; CFG="$HOME/.config/n4bar"; UNIT="$HOME/.config/systemd/user"; APPS="$HOME/.local/share/applications"
mkdir -p "$BIN" "$CFG" "$UNIT" "$APPS"

python3 -c "import PIL" 2>/dev/null || { echo "python-pillow is required: sudo pacman -S python-pillow"; exit 1; }
python3 -c "import psutil" 2>/dev/null || echo "Note: python-psutil is missing, CPU/RAM will be read from /proc (sudo pacman -S python-psutil)"
python3 -c "import evdev" 2>/dev/null || echo "Note: python-evdev is missing, hotkey/media actions will not work (sudo pacman -S python-evdev)"
command -v rsvg-convert >/dev/null || echo "Note: rsvg-convert is missing, SVG icons cannot be loaded (sudo pacman -S librsvg)"
python3 -c "import gi; gi.require_version('Gtk','4.0'); gi.require_version('Adw','1')" 2>/dev/null \
  || echo "Note: GTK4/libadwaita Python bindings are missing, 'n4bar gui' will not open (sudo pacman -S python-gobject gtk4 libadwaita)"

cat > "$BIN/n4bar" <<EOS
#!/usr/bin/env bash
exec python3 -I "$HERE/run.py" "\$@"
EOS
chmod +x "$BIN/n4bar"

[ -f "$CFG/config.toml" ] || { cp "$HERE/config.example.toml" "$CFG/config.toml"; echo "config created: $CFG/config.toml"; }
cp "$HERE/packaging/n4bar.service" "$UNIT/n4bar.service"
systemctl --user daemon-reload

# Application menu entry: "n4bar Settings" (file name must match the window ID: org.n4bar.Settings)
sed "s|^Exec=.*|Exec=$BIN/n4bar gui|" "$HERE/packaging/n4bar-settings.desktop" > "$APPS/org.n4bar.Settings.desktop"
command -v update-desktop-database >/dev/null && update-desktop-database "$APPS" 2>/dev/null || true

if [ ! -f /etc/udev/rules.d/40-n4bar.rules ] && ! grep -rqs '"1021"' /etc/udev/rules.d/; then
  echo "Installing udev rule (sudo required)"
  sudo install -m 644 "$HERE/packaging/40-n4bar.rules" /etc/udev/rules.d/40-n4bar.rules
  sudo udevadm control --reload-rules && sudo udevadm trigger
  echo "Unplug and replug the device."
fi

# GNOME Shell extension: lets an app key raise the running window (no other way on Wayland)
if command -v gnome-extensions >/dev/null; then
  EXT_UUID="n4bar-activate@n4bar"; EXT_DIR="$HOME/.local/share/gnome-shell/extensions/$EXT_UUID"
  mkdir -p "$EXT_DIR" && cp "$HERE/packaging/gnome-extension/$EXT_UUID/"* "$EXT_DIR/"
  gnome-extensions enable "$EXT_UUID" 2>/dev/null && echo "GNOME extension enabled: $EXT_UUID" \
    || echo "GNOME extension copied; it will be enabled after you log out and back in: gnome-extensions enable $EXT_UUID"
fi

echo
echo "Installation complete."
echo "  Try it:    n4bar run"
echo "  Service:   systemctl --user enable --now n4bar"
echo "  Config:    $CFG/config.toml   (then: systemctl --user restart n4bar)"
echo "  Preview:   n4bar preview --out /tmp/strip.png"
echo "  UI:        n4bar gui   (in the app menu: n4bar Settings)"
