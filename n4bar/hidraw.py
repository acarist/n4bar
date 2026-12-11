"""Minimal hidraw erisimi. Harici kutuphane gerektirmez (hidapi yok).

Cihaz: /sys/class/hidraw/hidrawN/device/uevent icindeki HID_ID ile bulunur.
Ayni cihazin birden fazla hidraw dugumu olabilir; uretici koleksiyonu
(usage page 0xFFA0) rapor tanimlayicisindan secilir.
"""
from __future__ import annotations

import fcntl
import os
import select
import glob

VID = 0x5548
PIDS = {0x1021: "Mirabox N4 Pro E", 0x1008: "Mirabox N4 Pro", 0x1023: "VSDInside N4 Pro"}

INPUT_REPORT_SIZE = 512
OUTPUT_REPORT_SIZE = 1024  # + 1 bayt rapor kimligi (0)
VENDOR_USAGE_PAGE = b"\x06\xa0\xff"  # Usage Page (0xFFA0)


def _ioc(direction: int, type_: str, nr: int, size: int) -> int:
    return (direction << 30) | (size << 16) | (ord(type_) << 8) | nr


def _hidiocgfeature(size: int) -> int:
    return _ioc(3, "H", 0x07, size)  # _IOC_READ|_IOC_WRITE


class HidDeviceInfo:
    def __init__(self, node: str, vid: int, pid: int, name: str, serial: str | None):
        self.node = node
        self.vid = vid
        self.pid = pid
        self.name = name
        self.serial = serial

    def __repr__(self) -> str:
        return f"<{self.node} {self.vid:04x}:{self.pid:04x} {PIDS.get(self.pid, self.name)} sn={self.serial}>"


def _read(path: str, default: str = "") -> str:
    try:
        with open(path, "r", errors="replace") as f:
            return f.read().strip()
    except OSError:
        return default


def enumerate_devices() -> list[HidDeviceInfo]:
    """Tanınan N4 Pro ailesi cihazlarini (uretici koleksiyonunu) listeler."""
    found = []
    for sysdir in sorted(glob.glob("/sys/class/hidraw/hidraw*")):
        uevent = _read(f"{sysdir}/device/uevent")
        fields = dict(line.split("=", 1) for line in uevent.splitlines() if "=" in line)
        hid_id = fields.get("HID_ID", "")
        parts = hid_id.split(":")
        if len(parts) != 3:
            continue
        try:
            vid, pid = int(parts[1], 16), int(parts[2], 16)
        except ValueError:
            continue
        if vid != VID or pid not in PIDS:
            continue
        try:
            with open(f"{sysdir}/device/report_descriptor", "rb") as f:
                desc = f.read()
        except OSError:
            desc = b""
        if VENDOR_USAGE_PAGE not in desc:
            continue
        node = "/dev/" + os.path.basename(sysdir)
        serial = fields.get("HID_UNIQ") or None
        found.append(HidDeviceInfo(node, vid, pid, fields.get("HID_NAME", ""), serial))
    return found


class HidRaw:
    """Tek bir hidraw dugumune ham okuma/yazma."""

    def __init__(self, info: HidDeviceInfo):
        self.info = info
        self.fd = os.open(info.node, os.O_RDWR | os.O_NONBLOCK)

    def close(self) -> None:
        if self.fd is not None:
            try:
                os.close(self.fd)
            finally:
                self.fd = None

    def write(self, report: bytes) -> None:
        """1025 baytlik cikis raporu yazar (ilk bayt rapor kimligi 0)."""
        if len(report) != OUTPUT_REPORT_SIZE + 1:
            raise ValueError(f"rapor boyutu {len(report)} != {OUTPUT_REPORT_SIZE + 1}")
        view = memoryview(report)
        while True:
            try:
                n = os.write(self.fd, view)
                if n != len(report):
                    raise OSError(f"kisa yazma: {n}/{len(report)}")
                return
            except BlockingIOError:
                select.select([], [self.fd], [], 1.0)

    def read(self, timeout: float | None = None) -> bytes | None:
        """Bir giris raporu dondurur; zaman asiminda None."""
        r, _, _ = select.select([self.fd], [], [], timeout)
        if not r:
            return None
        try:
            return os.read(self.fd, INPUT_REPORT_SIZE)
        except BlockingIOError:
            return None

    def firmware_version(self) -> str | None:
        buf = bytearray(20)
        buf[0] = 0x01
        try:
            fcntl.ioctl(self.fd, _hidiocgfeature(len(buf)), buf, True)
        except OSError:
            return None
        return bytes(buf).rstrip(b"\x00").decode("utf-8", "replace") or None
