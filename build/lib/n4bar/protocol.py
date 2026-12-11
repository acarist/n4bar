"""Mirabox N4 Pro (E) USB-HID protocol.

Sources: MiraboxSpace/StreamDock-Device-SDK (streamdockN4Pro.cpp),
kriomant/mirabox (captured traffic), ambiso/mirajazz and opendeck-akp05
(BGPIC strip path verified on this device).

Panel: single 800x480 LCD, rotated 180 degrees. Key area 798x298 @ (2,187),
touch strip area 798x148 @ (2,2). Key images 112x112, strip virtual
keys 176x112 (slots 1..4). All images are rotated 180 degrees
before sending.
"""
from __future__ import annotations

import io
import threading
import time
from dataclasses import dataclass
from typing import Iterable

from PIL import Image

from .hidraw import HidDeviceInfo, HidRaw, OUTPUT_REPORT_SIZE, enumerate_devices

CRT = b"\x00CRT\x00\x00"

KEY_IMAGE_SIZE = (112, 112)
STRIP_SLOT_SIZE = (176, 112)
PANEL_SIZE = (800, 480)
STRIP_SIZE = (800, 148)
STRIP_REGION = (0, 0, 800, 148)  # x, y, w, h  (BGPIC)
KEY_AREA_REGION = (2, 187, 798, 298)

# User key number 1..10 (top-left to right, then bottom row) -> image slot
KEY_IMAGE_SLOT = {1: 11, 2: 12, 3: 13, 4: 14, 5: 15, 6: 6, 7: 7, 8: 8, 9: 9, 10: 10}
# Hardware input code -> user key number (1..10). Codes 1..5 top row, 6..10 bottom row.
KEY_INPUT_CODE = {c: c for c in range(1, 11)}

KNOB_ROTATE = {
    0xA0: (0, -1), 0xA1: (0, +1),
    0x50: (1, -1), 0x51: (1, +1),
    0x90: (2, -1), 0x91: (2, +1),
    0x70: (3, -1), 0x71: (3, +1),
}
KNOB_PRESS = {0x37: 0, 0x35: 1, 0x33: 2, 0x36: 3}
# Strip virtual key end codes (release only): 0x40..0x43, or 0x00 with coordinates
TOUCH_SEGMENT = {0x40: 0, 0x41: 1, 0x42: 2, 0x43: 3}
SWIPE_CODES = {0x38: "swipe_a", 0x39: "swipe_b", 0xB1: "swipe_up", 0xB2: "swipe_down"}


@dataclass
class Event:
    kind: str           # key, knob_rotate, knob_press, knob_release, touch_start, touch_move, touch_end, swipe
    index: int = 0      # key no (1..10), knob (0..3), segment (0..3) or -1
    value: int = 0      # key: 1 pressed/0 released; knob_rotate: +1/-1
    x: int = 0
    y: int = 0
    raw: bytes = b""
    direction: str = ""

    def __repr__(self) -> str:
        parts = [self.kind]
        if self.kind in ("key", "knob_rotate", "knob_press", "knob_release", "touch_end"):
            parts.append(f"idx={self.index}")
        if self.kind in ("key", "knob_rotate"):
            parts.append(f"val={self.value}")
        if self.kind.startswith("touch"):
            parts.append(f"x={self.x} y={self.y}")
        if self.direction:
            parts.append(self.direction)
        return "Event(" + " ".join(parts) + ")"


def decode_report(report: bytes) -> Event | None:
    """Converts a 512-byte input report to an event; unknown -> None."""
    if report.startswith(b"ACK\x00ARX\x00\x00") and len(report) >= 14:
        x = (report[10] << 8) | report[11]
        y = (report[12] << 8) | report[13]
        return Event("touch_move", -1, 0, x, y, report)
    if not report.startswith(b"ACK\x00\x00OK\x00\x00") or len(report) < 11:
        return None
    code, state = report[9], report[10]
    x = ((report[11] << 8) | report[12]) if len(report) >= 13 else 0
    if 1 <= code <= 10 and state in (0, 1):
        return Event("key", KEY_INPUT_CODE[code], state, raw=report)
    if code == 0 and state == 1:
        return Event("touch_start", -1, 0, x, 0, report)
    if (code == 0 or code in TOUCH_SEGMENT) and state == 0:
        seg = TOUCH_SEGMENT.get(code, -1)
        return Event("touch_end", seg, 0, x, 0, report)
    if code in KNOB_ROTATE and state == 0:
        knob, d = KNOB_ROTATE[code]
        return Event("knob_rotate", knob, d, raw=report)
    if code in KNOB_PRESS:
        return Event("knob_press" if state == 1 else "knob_release", KNOB_PRESS[code], state, raw=report)
    if code in SWIPE_CODES and state == 0:
        return Event("swipe", -1, 0, x, 0, report, SWIPE_CODES[code])
    return None


def _cmd(payload: bytes) -> bytes:
    body = CRT + payload
    if len(body) > OUTPUT_REPORT_SIZE + 1:
        raise ValueError("command too long")
    return body + bytes(OUTPUT_REPORT_SIZE + 1 - len(body))


def encode_jpeg(img: Image.Image, quality: int = 90, rotate: bool = True) -> bytes:
    if img.mode != "RGB":
        img = img.convert("RGB")
    if rotate:
        img = img.rotate(180)
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=quality, subsampling=0)
    return buf.getvalue()


class N4Pro:
    """Device connection. Writes are done under a lock, so two simultaneous
    image uploads do not get interleaved."""

    def __init__(self, info: HidDeviceInfo):
        self.info = info
        self.hid = HidRaw(info)
        self._lock = threading.Lock()
        self.firmware = self.hid.firmware_version()
        self.serial = info.serial
        self._initialized = False

    # --- connection ---------------------------------------------------------
    @classmethod
    def open_first(cls) -> "N4Pro | None":
        devs = enumerate_devices()
        return cls(devs[0]) if devs else None

    def close(self) -> None:
        self.hid.close()

    def _write(self, report: bytes) -> None:
        self.hid.write(report)

    def _send(self, payload: bytes) -> None:
        with self._lock:
            self._write(_cmd(payload))

    def initialize(self) -> None:
        if self._initialized:
            return
        self._initialized = True
        with self._lock:
            self._write(_cmd(b"DIS"))
            self._write(_cmd(b"LIG\x00\x00\x00\x00"))

    # --- simple commands ----------------------------------------------------
    def set_brightness(self, percent: int) -> None:
        percent = max(0, min(100, int(percent)))
        self._send(b"LIG\x00\x00" + bytes([percent]))

    def set_led_brightness(self, value: int) -> None:
        """Button LED brightness, captured range 0..60."""
        self._send(b"LBLIG" + bytes([max(0, min(60, int(value)))]))

    def set_led_colors(self, colors: Iterable[tuple[int, int, int]]) -> None:
        cols = list(colors)
        if len(cols) != 4:
            raise ValueError("4 colors required")
        payload = b"SETLB" + b"".join(bytes(c) for c in cols)
        self._send(payload)

    def set_vibration(self, enabled: bool) -> None:
        vib = 0x11 if enabled else 0xFF
        self._send(b"QUCMD" + bytes([0x1F, 0x11, 0x00, vib, 0x00, 0x11]))

    def keep_alive(self) -> None:
        self._send(b"CONNECT")

    def sleep(self) -> None:
        self._send(b"HAN")

    def wake(self) -> None:
        self._send(b"DIS")

    def clear_all(self) -> None:
        with self._lock:
            self._write(_cmd(b"CLE\x00\x00\x00\xff"))
            self._write(_cmd(b"STP"))

    def clear_slot(self, slot: int) -> None:
        with self._lock:
            self._write(_cmd(b"CLE\x00\x00\x00" + bytes([slot])))
            self._write(_cmd(b"STP"))

    def clear_background(self) -> None:
        self._send(b"BGCLE\x03\x00")

    def shutdown(self) -> None:
        with self._lock:
            self._write(_cmd(b"CLE\x00\x00DC"))
            self._write(_cmd(b"HAN"))

    # --- images --------------------------------------------------------
    def _write_chunks(self, data: bytes) -> None:
        for i in range(0, len(data), OUTPUT_REPORT_SIZE):
            chunk = data[i:i + OUTPUT_REPORT_SIZE]
            self._write(b"\x00" + chunk + bytes(OUTPUT_REPORT_SIZE - len(chunk)))

    def set_slot_images(self, images: dict[int, bytes]) -> None:
        """Writes JPEGs to several image slots and applies them with STP.
        slot: 1..4 strip virtual keys, 6..15 physical keys (see KEY_IMAGE_SLOT)."""
        if not images:
            return
        with self._lock:
            for slot, jpeg in images.items():
                if len(jpeg) > 0xFFFF:
                    raise ValueError(f"slot {slot}: JPEG too large ({len(jpeg)} bytes)")
                hdr = b"BAT\x00\x00" + len(jpeg).to_bytes(2, "big") + bytes([slot])
                self._write(_cmd(hdr))
                self._write_chunks(jpeg)
            self._write(_cmd(b"STP"))

    def set_key_image(self, key: int, img: Image.Image) -> None:
        self.set_slot_images({KEY_IMAGE_SLOT[key]: encode_jpeg(img.resize(KEY_IMAGE_SIZE))})

    def set_background(self, jpeg: bytes, region=STRIP_REGION, layer: int = 0) -> None:
        """BGPIC: writes a background JPEG to a region of the panel (applied immediately)."""
        x, y, w, h = region
        hdr = (b"BGPIC" + len(jpeg).to_bytes(4, "big")
               + x.to_bytes(2, "big") + y.to_bytes(2, "big")
               + w.to_bytes(2, "big") + h.to_bytes(2, "big")
               + bytes([layer, 0]))
        with self._lock:
            self._write(_cmd(hdr))
            self._write_chunks(jpeg)
            self._write(_cmd(b"STP"))

    def set_strip(self, img: Image.Image, quality: int = 88) -> None:
        """Draws the 800x148 strip image at full width."""
        if img.size != STRIP_SIZE:
            img = img.resize(STRIP_SIZE)
        self.set_background(encode_jpeg(img, quality), STRIP_REGION, 0)

    # --- reading -------------------------------------------------------------
    def read_event(self, timeout: float | None = 1.0) -> Event | None:
        rep = self.hid.read(timeout)
        if rep is None:
            return None
        return decode_report(rep) or Event("unknown", raw=rep)
