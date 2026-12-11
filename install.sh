#!/usr/bin/env bash
# n4bar kurulumu: ~/.local/bin/n4bar baslatici, ornek config, systemd user servisi, ayar arayuzu kisayolu.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BIN="$HOME/.local/bin"; CFG="$HOME/.config/n4bar"; UNIT="$HOME/.config/systemd/user"; APPS="$HOME/.local/share/applications"
mkdir -p "$BIN" "$CFG" "$UNIT" "$APPS"

python3 -c "import PIL" 2>/dev/null || { echo "python-pillow gerekli: sudo pacman -S python-pillow"; exit 1; }
python3 -c "import psutil" 2>/dev/null || echo "Not: python-psutil yok, CPU/RAM /proc'tan okunacak (sudo pacman -S python-psutil)"
python3 -c "import evdev" 2>/dev/null || echo "Not: python-evdev yok, hotkey/media eylemleri calismaz (sudo pacman -S python-evdev)"
command -v rsvg-convert >/dev/null || echo "Not: rsvg-convert yok, SVG simgeler yuklenemez (sudo pacman -S librsvg)"
python3 -c "import gi; gi.require_version('Gtk','4.0'); gi.require_version('Adw','1')" 2>/dev/null \
  || echo "Not: GTK4/libadwaita Python baglari yok, 'n4bar gui' acilmaz (sudo pacman -S python-gobject gtk4 libadwaita)"

cat > "$BIN/n4bar" <<EOS
#!/usr/bin/env bash
exec python3 -I "$HERE/run.py" "\$@"
EOS
chmod +x "$BIN/n4bar"

[ -f "$CFG/config.toml" ] || { cp "$HERE/config.example.toml" "$CFG/config.toml"; echo "config olusturuldu: $CFG/config.toml"; }
cp "$HERE/packaging/n4bar.service" "$UNIT/n4bar.service"
systemctl --user daemon-reload

# Uygulama menusu: "n4bar Ayarlari" (dosya adi pencere kimligiyle ayni olmali: org.n4bar.Settings)
sed "s|^Exec=.*|Exec=$BIN/n4bar gui|" "$HERE/packaging/n4bar-settings.desktop" > "$APPS/org.n4bar.Settings.desktop"
command -v update-desktop-database >/dev/null && update-desktop-database "$APPS" 2>/dev/null || true

if [ ! -f /etc/udev/rules.d/40-n4bar.rules ] && ! grep -rqs '"1021"' /etc/udev/rules.d/; then
  echo "udev kurali kuruluyor (sudo gerekli)"
  sudo install -m 644 "$HERE/packaging/40-n4bar.rules" /etc/udev/rules.d/40-n4bar.rules
  sudo udevadm control --reload-rules && sudo udevadm trigger
  echo "Cihazi cikarip tekrar takin."
fi

# GNOME Shell uzantisi: uygulama tusu calisan pencereyi one getirsin (Wayland'da baska yolu yok)
if command -v gnome-extensions >/dev/null; then
  EXT_UUID="n4bar-activate@n4bar"; EXT_DIR="$HOME/.local/share/gnome-shell/extensions/$EXT_UUID"
  mkdir -p "$EXT_DIR" && cp "$HERE/packaging/gnome-extension/$EXT_UUID/"* "$EXT_DIR/"
  gnome-extensions enable "$EXT_UUID" 2>/dev/null && echo "GNOME uzantisi etkin: $EXT_UUID" \
    || echo "GNOME uzantisi kopyalandi; oturumu kapatip acinca etkinlesecek: gnome-extensions enable $EXT_UUID"
fi

echo
echo "Kurulum tamam."
echo "  Deneme:    n4bar run"
echo "  Servis:    systemctl --user enable --now n4bar"
echo "  Config:    $CFG/config.toml   (sonra: systemctl --user restart n4bar)"
echo "  Onizleme:  n4bar preview --out /tmp/strip.png"
echo "  Arayuz:    n4bar gui   (uygulama menusunde: n4bar Ayarlari)"
