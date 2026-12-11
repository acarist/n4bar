"""Main loop: device events, strip drawing, key images, actions."""
from __future__ import annotations

import logging
import queue
import signal
import subprocess
import threading
import time
from datetime import datetime

from PIL import Image, ImageDraw

from . import config as cfgmod
from .i18n import _
from .actions import Actions, find_desktop
from .protocol import N4Pro, STRIP_SIZE, KEY_IMAGE_SIZE, KEY_IMAGE_SLOT, encode_jpeg
from .render import draw_centered, font, load_icon, text_size
from .widgets import Camera, CommandText, Dnd, Gpu, Mic, Stats, Volume

log = logging.getLogger("n4bar")

W, H = STRIP_SIZE
MARGIN, GAP, TILE_Y, TILE_H = 8, 10, 8, 124
DEFAULT_WIDTHS = {"clock": 230, "date": 200, "cpu": 150, "gpu": 150, "ram": 150, "volume": 190, "text": 180,
                  "app": 150, "command": 150, "url": 150, "hotkey": 150, "media": 150,
                  "page": 110, "mute": 130, "spacer": 40}
WIDGETS = {"clock", "date", "cpu", "gpu", "ram", "volume", "text", "spacer"}
# Stateful actions: (on icon, off icon, on label, off label). "off" = muted/disabled.
STATEFUL = {
    "mute":   ("audio-volume-high", "audio-volume-muted", _("Volume"), _("Muted")),
    "mic":    ("microphone-sensitivity-high", "microphone-sensitivity-muted", _("Microphone"), _("Mic off")),
    "camera": ("camera-web", "camera-disabled", _("Camera"), _("Cam off")),
    "dnd":    ("preferences-system-notifications", "notifications-disabled", _("Notifications"), _("Do not disturb")),
    "sleep":  ("video-display", "video-display", _("Screen"), _("Screen off")),
}
TAP_WIDGET_DEFAULT = {"volume": {"type": "mute"}}
ICON_FALLBACK = {"command": "utilities-terminal", "url": "web-browser", "hotkey": "input-keyboard",
                 "media": "multimedia-player", "page": "go-next", "mute": "audio-volume-muted", "app": "application-x-executable"}


class LayoutItem:
    def __init__(self, item, x0, x1):
        self.item, self.x0, self.x1 = item, x0, x1
        self.pressed_until = 0.0
        self.text_src = None
        if item.type == "text" and item.opts.get("command"):
            self.text_src = CommandText(item.opts["command"], float(item.opts.get("interval", 5)))

    def contains(self, x):
        return self.x0 <= x < self.x1


class App:
    def __init__(self, config_path=None, headless=False, config: cfgmod.Config | None = None):
        self.cfg = config if config is not None else cfgmod.load(config_path)
        self.theme = self.cfg.theme
        self.headless = headless
        self.dev: N4Pro | None = None
        self.volume = Volume()
        self.stats = Stats()
        self.gpu = Gpu(str(self.cfg.general.get("gpu_card", "auto")))
        self.mic = Mic()
        self.camera = Camera()
        self.dnd = Dnd()
        self.keypage = 0
        self.dirty_keys = False
        self._key_state = None
        self.flash_text = ""
        self.actions = Actions(self)
        self.page = 0
        self.layouts = [self._layout(p) for p in self.cfg.pages]
        self.flash_until = 0.0
        self.dirty = True
        self.brightness = int(self.cfg.general["brightness"])
        self.sleeping = False
        self.last_input = time.time()
        self.dimmed = False
        self.events: queue.Queue = queue.Queue()
        self.stop = threading.Event()
        self._last_strip_jpeg = b""
        self.touch_start_x = None
        self.touch_last_x = None
        self.swiped = False
        self._icon_cache = {}

    # ---------- layout -------------------------------------------------
    def _layout(self, page):
        out, x = [], MARGIN
        for it in page.items:
            w = it.width or DEFAULT_WIDTHS.get(it.type, 150)
            if x + w > W - MARGIN + 1:
                log.warning("page %r: %r does not fit (x=%d, w=%d), skipped", page.name, it.label or it.type, x, w)
                continue
            out.append(LayoutItem(it, x, x + w))
            x += w + GAP
        return out

    def goto_page(self, idx):
        n = len(self.cfg.pages)
        if n == 0:
            return
        self.page = idx % n
        self.flash("▸ " + self.cfg.pages[self.page].name)

    def goto_keypage(self, idx):
        n = len(self.cfg.keypages)
        if n == 0:
            return
        self.keypage = idx % n
        self.dirty_keys = True
        self.flash("⌨ " + self.cfg.keypages[self.keypage].name)

    def flash(self, text):
        self.flash_text = text
        self.flash_until = time.time() + self.cfg.general["page_flash_ms"] / 1000.0
        self.dirty = True

    # ---------- drawing ---------------------------------------------------
    def _icon(self, item, size):
        name = item.icon
        if not name and item.type == "app":
            info = find_desktop(item.opts.get("desktop") or item.opts.get("app") or "")
            name = (info or {}).get("Icon", "")
        if not name:
            name = ICON_FALLBACK.get(item.type, "")
        key = (name, size)
        if key not in self._icon_cache:
            self._icon_cache[key] = load_icon(name, size, self.theme["text"]) if name else None
        return self._icon_cache[key]

    def _label(self, item):
        if item.label:
            return item.label
        if item.type == "app":
            info = find_desktop(item.opts.get("desktop") or item.opts.get("app") or "")
            return (info or {}).get("Name", item.opts.get("desktop", ""))
        return item.opts.get("command", item.opts.get("url", item.opts.get("keys", item.type)))[:18]

    def _bar(self, d, box, frac, color):
        x0, y0, x1, y1 = box
        d.rounded_rectangle(box, 5, fill=self.theme["bar_bg"])
        if frac > 0:
            d.rounded_rectangle((x0, y0, x0 + max(10, int((x1 - x0) * min(1.0, frac))), y1), 5, fill=color)

    def _level_color(self, pct):
        return self.theme["good"] if pct < 60 else self.theme["warn"] if pct < 85 else self.theme["bad"]

    def render_strip(self) -> Image.Image:
        th = self.theme
        img = Image.new("RGB", STRIP_SIZE, th["bg"])
        d = ImageDraw.Draw(img)
        now = time.time()
        layout = self.layouts[self.page] if self.layouts else []
        self.stats.refresh()
        self.volume.refresh()
        for li in layout:
            it = li.item
            box = (li.x0, TILE_Y, li.x1, TILE_Y + TILE_H)
            active = li.pressed_until > now
            if it.type == "spacer":
                continue
            d.rounded_rectangle(box, 16, fill=th["tile_active"] if active else th["tile"])
            cx = (li.x0 + li.x1) // 2
            if it.type == "clock":
                fmt = it.opts.get("format", "%H:%M")
                draw_centered(d, (li.x0, TILE_Y, li.x1, TILE_Y + 84), datetime.now().strftime(fmt), font(54), th["text"])
                sub = datetime.now().strftime(it.opts.get("sub", "%d %b %A"))
                draw_centered(d, (li.x0, TILE_Y + 84, li.x1, TILE_Y + TILE_H), sub, font(18, False), th["muted"])
            elif it.type == "date":
                draw_centered(d, (li.x0, TILE_Y, li.x1, TILE_Y + 70), datetime.now().strftime(it.opts.get("format", "%d.%m")), font(40), th["text"])
                draw_centered(d, (li.x0, TILE_Y + 66, li.x1, TILE_Y + TILE_H), datetime.now().strftime("%A"), font(18, False), th["muted"])
            elif it.type in ("cpu", "ram", "gpu"):
                if it.type == "gpu":
                    self.gpu.refresh()
                    pct = self.gpu.percent
                    txt = f"{pct:.0f}%"
                    sub = f"{self.gpu.temp:.0f}°C  {self.gpu.vram_used_gb:.1f} GB" if self.gpu.kind else _("n/a")
                elif it.type == "cpu":
                    pct = self.stats.cpu
                    txt, sub = f"{pct:.0f}%", ""
                else:
                    pct = self.stats.ram
                    txt, sub = f"{self.stats.ram_used_gb:.1f} GB", f"{pct:.0f}%"
                d.text((li.x0 + 14, TILE_Y + 10), it.label or it.type.upper(), font=font(16), fill=th["muted"])
                if sub:
                    sw, _h = text_size(d, sub, font(13, False))
                    d.text((li.x1 - 14 - sw, TILE_Y + 12), sub, font=font(13, False), fill=th["muted"])
                draw_centered(d, (li.x0, TILE_Y + 22, li.x1, TILE_Y + 86), txt, font(36), th["text"])
                self._bar(d, (li.x0 + 14, TILE_Y + 96, li.x1 - 14, TILE_Y + 108), pct / 100, self._level_color(pct))
            elif it.type == "volume":
                v = self.volume
                icon = self._icon_named("audio-volume-muted" if v.muted else "audio-volume-high", 40)
                if icon:
                    img.paste(icon, (li.x0 + 14, TILE_Y + 12), icon)
                d.text((li.x0 + 62, TILE_Y + 10), it.label or _("Volume"), font=font(16), fill=th["muted"])
                txt = _("MUTED") if v.muted else f"{v.percent}%"
                d.text((li.x0 + 62, TILE_Y + 30), txt, font=font(34), fill=th["bad"] if v.muted else th["text"])
                self._bar(d, (li.x0 + 14, TILE_Y + 96, li.x1 - 14, TILE_Y + 108), v.percent / 100, th["accent"])
            elif it.type == "text":
                if li.text_src:
                    li.text_src.refresh()
                    txt = li.text_src.text
                else:
                    txt = it.opts.get("text", "")
                if it.label:
                    d.text((li.x0 + 14, TILE_Y + 10), it.label, font=font(16), fill=th["muted"])
                draw_centered(d, (li.x0, TILE_Y + (18 if it.label else 0), li.x1, TILE_Y + TILE_H), txt, font(int(it.opts.get("size", 28))), th["text"])
            else:  # action tile: icon + label
                icon = self._icon(it, 60)
                label = self._label(it)
                if icon:
                    img.paste(icon, (cx - 30, TILE_Y + 14), icon)
                    draw_centered(d, (li.x0, TILE_Y + 80, li.x1, TILE_Y + TILE_H), label, font(17), th["text"])
                else:
                    draw_centered(d, box, label, font(22), th["text"])
        # page dots
        n = len(self.cfg.pages)
        if n > 1:
            for i in range(n):
                x = W // 2 - (n - 1) * 7 + i * 14
                d.ellipse((x - 3, H - 8, x + 3, H - 2), fill=th["accent"] if i == self.page else th["bar_bg"])
        # page name flash
        if self.flash_until > now and self.flash_text:
            name = self.flash_text
            tw, _h = text_size(d, name, font(30))
            bx0, bx1 = W // 2 - tw // 2 - 24, W // 2 + tw // 2 + 24
            d.rounded_rectangle((bx0, 34, bx1, 112), 18, fill=(0, 0, 0))
            draw_centered(d, (bx0, 34, bx1, 112), name, font(30), th["text"])
        return img

    def _icon_named(self, name, size):
        key = (name, size)
        if key not in self._icon_cache:
            self._icon_cache[key] = load_icon(name, size, self.theme["text"])
        return self._icon_cache[key]

    def _state_of(self, atype):
        """For a stateful action: True = on/normal, False = off/muted, None = stateless."""
        if atype == "mute":
            return not self.volume.muted
        if atype == "mic":
            self.mic.refresh(); return not self.mic.muted
        if atype == "camera":
            self.camera.refresh(); return self.camera.enabled
        if atype == "dnd":
            self.dnd.refresh(); return not self.dnd.enabled
        if atype == "sleep":
            return not self.sleeping
        return None

    def key_states(self):
        page = self.cfg.keypages[self.keypage] if self.cfg.keypages else None
        if not page:
            return ()
        return tuple(self._state_of((k.action or {}).get("type")) for k in page.keys.values())

    def render_key(self, k: cfgmod.KeyCfg | None) -> Image.Image:
        th = self.theme
        if k is None:
            return Image.new("RGB", KEY_IMAGE_SIZE, th["bg"])
        atype = (k.action or {}).get("type", "none")
        state = self._state_of(atype)
        label, icon_name = k.label, k.icon
        if atype in STATEFUL:
            on_icon, off_icon, on_label, off_label = STATEFUL[atype]
            a = k.action or {}
            icon_name = icon_name or (on_icon if state else off_icon)
            if state:
                icon_name = a.get("icon_on", icon_name)
                label = a.get("label_on", label or on_label)
            else:
                icon_name = a.get("icon_off", icon_name)
                label = a.get("label_off", label or off_label)
        elif atype == "meeting":
            from .actions import MEETING_ICONS, MEETING_LABELS
            ctl = (k.action or {}).get("control", "mic")
            icon_name = icon_name or MEETING_ICONS.get(ctl, "")
            label = label or MEETING_LABELS.get(ctl, ctl)
        tile = th["tile"] if state is None or state else (120, 40, 44)
        img = Image.new("RGB", KEY_IMAGE_SIZE, tile)
        d = ImageDraw.Draw(img)
        item = cfgmod.Item(atype, label, icon_name, 0, dict(k.action or {}))
        icon = self._icon(item, 64 if label else 84)
        if icon:
            img.paste(icon, ((112 - icon.width) // 2, 8 if label else 14), icon)
        if label:
            draw_centered(d, (0, 78, 112, 108), label, font(15), th["text"])
        elif not icon:
            draw_centered(d, (0, 0, 112, 112), atype, font(18), th["text"])
        return img

    # ---------- device ---------------------------------------------------
    def push_strip(self, force=False):
        if self.dev is None or self.sleeping:
            return
        jpeg = encode_jpeg(self.render_strip(), 88)
        if force or jpeg != self._last_strip_jpeg:
            self._last_strip_jpeg = jpeg
            self.dev.set_background(jpeg)

    def push_keys(self):
        if self.dev is None:
            return
        page = self.cfg.keypages[self.keypage] if self.cfg.keypages else None
        images = {}
        for idx in range(1, 11):
            k = page.keys.get(idx) if page else None
            images[KEY_IMAGE_SLOT[idx]] = encode_jpeg(self.render_key(k))
        self.dev.set_slot_images(images)
        self._key_state = self.key_states()
        self.dirty_keys = False

    def set_brightness(self, v):
        self.brightness = max(0, min(100, int(v)))
        if self.dev:
            self.dev.set_brightness(self.brightness)

    def toggle_sleep(self):
        self.sleeping = not self.sleeping
        if not self.dev:
            return
        if self.sleeping:
            self.dev.sleep()
        else:
            self.dev.wake()
            self.dev.set_brightness(self.brightness)
            self.push_keys()
            self.push_strip(force=True)

    def reinit_device(self):
        """Full restart after the device returns from sleep/suspend."""
        self.dev._initialized = False
        self._last_strip_jpeg = b""
        self.sleeping = False
        self.dimmed = False
        self._init_device()

    def _init_device(self):
        d = self.dev
        d.initialize()
        d.clear_all()
        d.set_brightness(self.brightness)
        d.set_led_brightness(int(self.cfg.general["led_brightness"]))
        d.set_led_colors(self.cfg.led_colors)
        if self.cfg.general.get("vibration") is not None:
            d.set_vibration(bool(self.cfg.general["vibration"]))
        self.push_keys()
        self.push_strip(force=True)

    def _reader(self):
        while not self.stop.is_set():
            try:
                ev = self.dev.read_event(0.5)
            except OSError as e:
                self.events.put(("error", e))
                return
            if ev is not None:
                self.events.put(("event", ev))

    # ---------- events -------------------------------------------------
    def _item_at(self, x):
        for li in self.layouts[self.page] if self.layouts else []:
            if li.contains(x):
                return li
        return None

    def _tap(self, x):
        li = self._item_at(x)
        if not li:
            return
        it = li.item
        li.pressed_until = time.time() + 0.15
        self.dirty = True
        if it.type in WIDGETS:
            action = it.on_tap or TAP_WIDGET_DEFAULT.get(it.type)
        else:
            action = {"type": it.type, **it.opts}
        log.info("tap x=%d -> %s %r", x, it.type, it.label or it.opts.get("desktop") or "")
        self.actions.run(action)

    def _swipe(self, code_dir):
        dx = (self.touch_last_x - self.touch_start_x) if (self.touch_last_x is not None and self.touch_start_x is not None) else 0
        if abs(dx) >= 30:
            direction = "right" if dx > 0 else "left"
        else:
            # On this firmware horizontal scrolling arrives as 0xB1/0xB2; the mapping comes from the config
            direction = "right" if code_dir in ("swipe_up", "swipe_a") else "left"
        nxt = self.cfg.general.get("swipe_next_page", "left")
        log.info("swipe dx=%d direction=%s code=%s", dx, direction, code_dir)
        self.goto_page(self.page + (1 if direction == nxt else -1))

    def handle(self, ev):
        self.last_input = time.time()
        if ev.kind != "touch_move":
            log.info("event: %s", ev)
        if self.dimmed:
            self.dimmed = False
            self.set_brightness(self.brightness)
        k = ev.kind
        if k == "touch_start":
            self.touch_start_x, self.touch_last_x, self.swiped = ev.x, ev.x, False
        elif k == "touch_move":
            self.touch_last_x = ev.x
        elif k == "touch_end":
            if not self.swiped:
                self._tap(ev.x)
            self.touch_start_x = None
        elif k == "swipe":
            self.swiped = True
            self._swipe(ev.direction)
        elif k == "key" and ev.value == 1:
            kc = self.cfg.keys.get(ev.index)
            if kc:
                self.actions.run(kc.action)
        elif k == "knob_rotate":
            kn = self.cfg.knobs.get(ev.index + 1)
            if kn:
                self.actions.run(kn.rotate_right if ev.value > 0 else kn.rotate_left, ev.value)
        elif k == "knob_press":
            kn = self.cfg.knobs.get(ev.index + 1)
            if kn and kn.press:
                self.actions.run(kn.press)

    # ---------- loop ---------------------------------------------------
    def run(self) -> int:
        logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
        if _opendeck_running():
            log.warning("OpenDeck appears to be running; two programs drawing at once garble the screen. Close OpenDeck.")
        signal.signal(signal.SIGTERM, lambda *_: self.stop.set())
        signal.signal(signal.SIGINT, lambda *_: self.stop.set())
        while not self.stop.is_set():
            self.dev = N4Pro.open_first()
            if self.dev is None:
                log.info("waiting for device...")
                self.stop.wait(2.0)
                continue
            log.info("connected: %s firmware=%s", self.dev.info, self.dev.firmware)
            try:
                self._session()
            except OSError as e:
                log.warning("device connection lost: %s", e)
            finally:
                try:
                    if not self.stop.is_set():
                        self.dev.close()
                except Exception:
                    pass
            if not self.stop.is_set():
                self.stop.wait(1.5)
        self._shutdown()
        return 0

    def _session(self):
        self._init_device()
        t = threading.Thread(target=self._reader, daemon=True)
        t.start()
        tick = float(self.cfg.general["tick_seconds"])
        last_tick = last_keepalive = last_full = time.time()
        idle_s = float(self.cfg.general.get("idle_seconds", 0))
        full_every = float(self.cfg.general.get("full_refresh_seconds", 300))
        last_boot, last_mono = time.clock_gettime(time.CLOCK_BOOTTIME), time.monotonic()
        while not self.stop.is_set():
            try:
                kind, payload = self.events.get(timeout=0.1)
                if kind == "error":
                    raise payload
                self.handle(payload)
            except queue.Empty:
                pass
            now = time.time()
            # Suspend: BOOTTIME keeps advancing during suspend, MONOTONIC does not. If they diverge, we woke up.
            boot, mono = time.clock_gettime(time.CLOCK_BOOTTIME), time.monotonic()
            if (boot - last_boot) - (mono - last_mono) > 3.0:
                log.info("resume from suspend detected, re-initializing device")
                time.sleep(1.5)  # let USB recover
                self.reinit_device()
                last_full = now
            last_boot, last_mono = boot, mono
            if full_every and now - last_full > full_every:
                self.push_keys()
                self.push_strip(force=True)
                last_full = now
            if now - last_keepalive > 5:
                self.dev.keep_alive()
                last_keepalive = now
            if idle_s and not self.dimmed and now - self.last_input > idle_s:
                self.dimmed = True
                self.dev.set_brightness(int(self.cfg.general["idle_brightness"]))
            if self.dirty or now - last_tick >= tick or self.flash_until > now:
                self.push_strip()
                self.dirty = False
                last_tick = now
                if not self.dirty_keys and self.key_states() != self._key_state:
                    self.dirty_keys = True
            if self.dirty_keys and not self.sleeping:
                self.push_keys()
        self.events = queue.Queue()

    def _shutdown(self):
        if self.dev:
            try:
                self.dev.clear_all()
                self.dev.set_brightness(0)
                self.dev.sleep()
                self.dev.close()
            except Exception:
                pass


def _opendeck_running() -> bool:
    try:
        out = subprocess.run(["pgrep", "-x", "opendeck"], capture_output=True, text=True)
        return out.returncode == 0
    except Exception:
        return False
