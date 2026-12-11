"""Schematic rendering of the N4 Pro using the real strip/key images from the headless renderer.

    python3 tools/device_mockup.py [config.toml] docs/images/device.png
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("N4BAR_LANG", "en")
from PIL import Image, ImageDraw, ImageFilter
from n4bar.app import App
from n4bar import config as cfgmod
from n4bar.render import font, draw_centered
import logging; logging.getLogger("n4bar").setLevel(logging.ERROR)

CFG = sys.argv[1] if len(sys.argv) > 2 else os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "config.example.toml")
app = App(config=cfgmod.load(CFG), headless=True)
app.page = 0
strip = app.render_strip()
keys = {i: app.render_key(app.cfg.keypages[0].keys.get(i)) for i in range(1, 11)}
leds = app.cfg.led_colors

SC = 1.0
W, H = 1100, 760
img = Image.new("RGB", (W, H), (28, 30, 36))
d = ImageDraw.Draw(img)
# subtle background gradient
for y in range(H):
    c = 28 + int(10 * y / H)
    d.line([(0, y), (W, y)], fill=(c, c + 2, c + 8))
# body with shadow
body = (90, 60, W - 90, H - 60)
sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
ImageDraw.Draw(sh).rounded_rectangle((body[0] + 10, body[1] + 18, body[2] + 10, body[3] + 18), 40, fill=(0, 0, 0, 150))
sh = sh.filter(ImageFilter.GaussianBlur(18))
img.paste(sh, (0, 0), sh)
d.rounded_rectangle(body, 40, fill=(38, 40, 46), outline=(70, 72, 80), width=2)
d.rounded_rectangle((body[0] + 6, body[1] + 6, body[2] - 6, body[3] - 6), 36, outline=(52, 54, 62), width=2)
# LCD panel region: strip at top, keys below (one 800x480 panel)
px, py = (W - 800) // 2, 110
d.rounded_rectangle((px - 14, py - 14, px + 814, py + 148 + 24 + 2 * 112 + 24 + 14), 18, fill=(8, 9, 12))
img.paste(strip, (px, py))
ky = py + 148 + 24
for i in range(1, 11):
    col, row = (i - 1) % 5, (i - 1) // 5
    x = px + 40 + col * (112 + 40)
    y = ky + row * (112 + 24)
    d.rounded_rectangle((x - 6, y - 6, x + 118, y + 118), 14, fill=(20, 22, 28), outline=(60, 62, 70), width=2)
    k = keys[i].convert("RGB")
    mask = Image.new("L", k.size, 0); ImageDraw.Draw(mask).rounded_rectangle((0, 0, 111, 111), 10, fill=255)
    img.paste(k, (x, y), mask)
# knobs
kyb = ky + 2 * 112 + 24 + 40
for i in range(4):
    cx = px + 130 + i * 180
    cy = kyb + 46
    d.ellipse((cx - 44, cy - 44, cx + 44, cy + 44), fill=leds[i])
    d.ellipse((cx - 36, cy - 36, cx + 36, cy + 36), fill=(24, 26, 32), outline=(80, 82, 90), width=2)
    d.line([(cx, cy - 30), (cx, cy - 16)], fill=(220, 220, 225), width=4)
    d.text((cx - 6, cy + 50), str(i + 1), font=font(16), fill=(140, 145, 160))
d.text((body[2] - 170, body[3] - 36), "N4 Pro (schematic)", font=font(14, False), fill=(110, 115, 130))
out = sys.argv[-1]
img.save(out)
print("wrote", out, img.size)
