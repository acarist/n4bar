"""Drawing helpers (Pillow)."""
from __future__ import annotations

import os
import subprocess
from functools import lru_cache

from PIL import Image, ImageDraw, ImageFont

FONT_CANDIDATES = [
    os.path.expanduser("~/.fonts/Inter-VariableFont_opsz,wght.ttf"),
    "/usr/share/fonts/noto/NotoSans-Bold.ttf",
    "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf",
]
FONT_REGULAR_CANDIDATES = [
    "/usr/share/fonts/noto/NotoSans-Regular.ttf",
    "/usr/share/fonts/TTF/DejaVuSans.ttf",
    "/usr/share/fonts/dejavu/DejaVuSans.ttf",
]


@lru_cache(maxsize=64)
def font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont:
    cands = FONT_CANDIDATES if bold else FONT_REGULAR_CANDIDATES
    for path in cands + FONT_CANDIDATES:
        if os.path.exists(path):
            f = ImageFont.truetype(path, size)
            if bold and "Inter" in path:
                try:
                    f.set_variation_by_name("Bold")
                except Exception:
                    pass
            return f
    return ImageFont.load_default()


def text_size(draw: ImageDraw.ImageDraw, txt: str, f) -> tuple[int, int]:
    l, t, r, b = draw.textbbox((0, 0), txt, font=f)
    return r - l, b - t


def draw_centered(draw, box, txt, f, fill, dy=0):
    x0, y0, x1, y1 = box
    w, h = text_size(draw, txt, f)
    draw.text(((x0 + x1 - w) / 2, (y0 + y1 - h) / 2 + dy - 2), txt, font=f, fill=fill)


def test_pattern(size) -> Image.Image:
    """4 numbered regions + direction arrow: to verify orientation on the screen."""
    W, H = size
    img = Image.new("RGB", size, (12, 16, 22))
    d = ImageDraw.Draw(img)
    cols = [(220, 70, 70), (70, 180, 90), (70, 120, 220), (230, 180, 40)]
    for i in range(4):
        x0 = 5 + i * 199
        d.rounded_rectangle((x0, 18, x0 + 176, 18 + 112), 14, fill=cols[i])
        draw_centered(d, (x0, 18, x0 + 176, 130), str(i + 1), font(64), (255, 255, 255))
    d.text((8, 2), "SOL", font=font(14), fill=(200, 200, 200))
    d.text((W - 36, 2), "SAG", font=font(14), fill=(200, 200, 200))
    d.polygon([(W // 2 - 30, 8), (W // 2 + 30, 8), (W // 2, 2)], fill=(255, 255, 255))  # TOP marker
    d.text((W // 2 + 36, 0), "UST", font=font(12), fill=(200, 200, 200))
    return img


@lru_cache(maxsize=256)
def load_icon(path_or_name: str, size: int, color=(240, 242, 246)) -> Image.Image | None:
    """PNG/JPG/SVG file or icon theme name -> RGBA image. Symbolic icons are tinted with `color`."""
    path = resolve_icon(path_or_name)
    if not path:
        return None
    try:
        if path.lower().endswith(".svg"):
            png = subprocess.run(["rsvg-convert", "-w", str(size), "-h", str(size), path],
                                 capture_output=True, check=True, timeout=10).stdout
            import io
            img = Image.open(io.BytesIO(png)).convert("RGBA")
        else:
            img = Image.open(path).convert("RGBA")
    except Exception:
        return None
    img.thumbnail((size, size), Image.LANCZOS)
    if is_symbolic(path) or is_monochrome(img):
        img = tint(img, color)
    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    canvas.paste(img, ((size - img.width) // 2, (size - img.height) // 2), img)
    return canvas


ICON_DIRS = [
    os.path.expanduser("~/.local/share/icons"),
    os.path.expanduser("~/.icons"),
    "/usr/share/icons",
    "/var/lib/flatpak/exports/share/icons",
    os.path.expanduser("~/.local/share/flatpak/exports/share/icons"),
    "/usr/share/pixmaps",
]
ICON_THEMES = ["hicolor", "Papirus", "Papirus-Dark", "Adwaita", "breeze", "breeze-dark"]
ICON_SIZES = ["256x256", "128x128", "scalable", "512x512", "96x96", "64x64", "48x48", "symbolic", "32x32"]
ICON_CTX = ("apps", "categories", "actions", "devices", "places", "status", "mimetypes", "legacy", "emblems", "ui", "")
_icon_index: dict[str, str] | None = None


def _build_index() -> dict[str, str]:
    """Scans all icon directories once: name -> path (larger/colored ones preferred)."""
    rank_size = {s: i for i, s in enumerate(ICON_SIZES)}
    best: dict[str, tuple[int, int, str]] = {}
    for d in ICON_DIRS:
        if not os.path.isdir(d):
            continue
        if d.endswith("pixmaps"):
            for fn in os.listdir(d):
                base, ext = os.path.splitext(fn)
                if ext in (".png", ".svg"):
                    best.setdefault(base, (50, 0, os.path.join(d, fn)))
            continue
        for theme in ICON_THEMES:
            tdir = os.path.join(d, theme)
            if not os.path.isdir(tdir):
                continue
            trank = ICON_THEMES.index(theme)
            for root, _dirs, files in os.walk(tdir):
                rel = os.path.relpath(root, tdir)
                parts = rel.split(os.sep)
                srank = 20
                for prt in parts:
                    if prt in rank_size:
                        srank = rank_size[prt]
                    elif prt.isdigit():
                        srank = 10 - min(9, int(prt) // 32)  # breeze: apps/48
                for fn in files:
                    base, ext = os.path.splitext(fn)
                    if ext not in (".png", ".svg"):
                        continue
                    key = (trank, srank, os.path.join(root, fn))
                    cur = best.get(base)
                    if cur is None or key[:2] < cur[:2]:
                        best[base] = key
    return {k: v[2] for k, v in best.items()}


def resolve_icon(name: str) -> str | None:
    global _icon_index
    if not name:
        return None
    name = os.path.expanduser(name)
    if os.path.isabs(name) and os.path.exists(name):
        return name
    base = os.path.splitext(name)[0] if name.endswith((".png", ".svg")) else name
    if _icon_index is None:
        _icon_index = _build_index()
    for cand in (base, base + "-symbolic", base.replace("-symbolic", "")):
        p = _icon_index.get(cand)
        if p:
            return p
    return None


def is_symbolic(path: str) -> bool:
    return path.endswith("-symbolic.svg") or "/symbolic/" in path or "-symbolic" in os.path.basename(path)


def is_monochrome(img: Image.Image) -> bool:
    """Detects icons (like Breeze) whose opaque pixels are close to a single color."""
    small = img.resize((24, 24))
    px = [p for p in small.getdata() if p[3] > 100]
    if not px:
        return False
    gray = [p for p in px if max(p[:3]) - min(p[:3]) < 40]
    if len(gray) < 0.6 * len(px):
        return False  # colored icon
    vals = [max(p[:3]) for p in gray]
    # Gray pixels of a single dark tone (like Breeze 'muted') are invisible on a dark background: tint.
    # Two-tone icons (like dark square + light arrow) are left as they are.
    return max(vals) - min(vals) < 70 and max(vals) < 120


def tint(img: Image.Image, color) -> Image.Image:
    """Tints low-saturation (gray/black) pixels with the given color; colored accents
    (e.g. Breeze's red 'muted' line) are preserved, alpha is unchanged."""
    px = img.load()
    w, h = img.size
    r, g, b = color
    for y in range(h):
        for x in range(w):
            pr, pg, pb, pa = px[x, y]
            if pa and max(pr, pg, pb) - min(pr, pg, pb) < 40:
                px[x, y] = (r, g, b, pa)
    return img
