"""Sistem bilgisi saglayicilari: ses, CPU, RAM, komut ciktisi."""
from __future__ import annotations

import re
import shutil
import subprocess
import time

try:
    import psutil
except ImportError:  # psutil yoksa /proc ile idare et
    psutil = None


def _run(cmd: list[str], timeout: float = 2.0) -> str:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout).stdout
    except Exception:
        return ""


class Volume:
    """PipeWire (wpctl) veya PulseAudio (pactl) uzerinden varsayilan cikis."""

    def __init__(self):
        self.tool = "wpctl" if shutil.which("wpctl") else ("pactl" if shutil.which("pactl") else None)
        self.percent = 0
        self.muted = False
        self._last = 0.0

    def refresh(self, force=False):
        now = time.time()
        if not force and now - self._last < 0.8:
            return
        self._last = now
        if self.tool == "wpctl":
            out = _run(["wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@"])
            m = re.search(r"Volume:\s*([0-9.]+)", out)
            if m:
                self.percent = round(float(m.group(1)) * 100)
            self.muted = "[MUTED]" in out
        elif self.tool == "pactl":
            out = _run(["pactl", "get-sink-volume", "@DEFAULT_SINK@"])
            m = re.search(r"(\d+)%", out)
            if m:
                self.percent = int(m.group(1))
            self.muted = "yes" in _run(["pactl", "get-sink-mute", "@DEFAULT_SINK@"])

    def change(self, delta: int):
        if self.tool == "wpctl":
            arg = f"{abs(delta)}%{'+' if delta > 0 else '-'}"
            _run(["wpctl", "set-volume", "-l", "1.0", "@DEFAULT_AUDIO_SINK@", arg])
        elif self.tool == "pactl":
            _run(["pactl", "set-sink-volume", "@DEFAULT_SINK@", f"{delta:+d}%"])
        self.refresh(force=True)

    def set(self, percent: int):
        percent = max(0, min(100, percent))
        if self.tool == "wpctl":
            _run(["wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", f"{percent}%"])
        elif self.tool == "pactl":
            _run(["pactl", "set-sink-volume", "@DEFAULT_SINK@", f"{percent}%"])
        self.refresh(force=True)

    def toggle_mute(self):
        if self.tool == "wpctl":
            _run(["wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "toggle"])
        elif self.tool == "pactl":
            _run(["pactl", "set-sink-mute", "@DEFAULT_SINK@", "toggle"])
        self.refresh(force=True)


class Stats:
    def __init__(self):
        self.cpu = 0.0
        self.ram = 0.0
        self.ram_used_gb = 0.0
        self._prev = None
        if psutil:
            psutil.cpu_percent(None)

    def refresh(self):
        if psutil:
            self.cpu = psutil.cpu_percent(None)
            vm = psutil.virtual_memory()
            self.ram = vm.percent
            self.ram_used_gb = vm.used / 2**30
            return
        try:
            with open("/proc/stat") as f:
                parts = f.readline().split()[1:]
            vals = list(map(int, parts))
            idle, total = vals[3] + vals[4], sum(vals)
            if self._prev:
                di, dt = idle - self._prev[0], total - self._prev[1]
                self.cpu = 100.0 * (1 - di / dt) if dt else 0.0
            self._prev = (idle, total)
            mem = {}
            with open("/proc/meminfo") as f:
                for line in f:
                    k, v = line.split(":", 1)
                    mem[k] = int(v.split()[0])
            used = mem["MemTotal"] - mem["MemAvailable"]
            self.ram = 100.0 * used / mem["MemTotal"]
            self.ram_used_gb = used / 2**20
        except Exception:
            pass


class CommandText:
    """Bir kabuk komutunun ciktisini belirli araliklarla yenileyen metin."""

    def __init__(self, command: str, interval: float = 5.0):
        self.command = command
        self.interval = interval
        self.text = ""
        self._last = 0.0

    def refresh(self):
        now = time.time()
        if now - self._last < self.interval:
            return
        self._last = now
        try:
            out = subprocess.run(self.command, shell=True, capture_output=True, text=True, timeout=self.interval)
            self.text = out.stdout.strip().splitlines()[0] if out.stdout.strip() else ""
        except Exception:
            self.text = "?"


class Gpu:
    """AMD (sysfs amdgpu) veya NVIDIA (nvidia-smi). card="auto" en buyuk VRAM'li karti secer."""

    def __init__(self, card: str = "auto"):
        self.percent = 0.0
        self.vram_used_gb = 0.0
        self.vram_total_gb = 0.0
        self.temp = 0.0
        self.kind = None
        self.path = None
        self._last = 0.0
        import glob, os
        cards = []
        for c in glob.glob("/sys/class/drm/card[0-9]*/device/gpu_busy_percent"):
            d = os.path.dirname(c)
            try:
                total = int(open(os.path.join(d, "mem_info_vram_total")).read())
            except OSError:
                total = 0
            cards.append((total, d))
        if card != "auto":
            cards = [c for c in cards if c[1].split("/")[-2] == card] or cards
        if cards:
            cards.sort(reverse=True)
            self.path = cards[0][1]
            self.kind = "amd"
            self.vram_total_gb = cards[0][0] / 2**30
            hw = glob.glob(os.path.join(self.path, "hwmon/hwmon*/temp1_input"))
            self._temp_path = hw[0] if hw else None
        elif shutil.which("nvidia-smi"):
            self.kind = "nvidia"

    def refresh(self):
        now = time.time()
        if now - self._last < 0.9:
            return
        self._last = now
        try:
            if self.kind == "amd":
                self.percent = float(open(self.path + "/gpu_busy_percent").read())
                self.vram_used_gb = int(open(self.path + "/mem_info_vram_used").read()) / 2**30
                if self._temp_path:
                    self.temp = int(open(self._temp_path).read()) / 1000
            elif self.kind == "nvidia":
                out = _run(["nvidia-smi", "--query-gpu=utilization.gpu,memory.used,memory.total,temperature.gpu",
                            "--format=csv,noheader,nounits"])
                u, mu, mt, t = [x.strip() for x in out.split(",")]
                self.percent, self.vram_used_gb, self.vram_total_gb, self.temp = float(u), float(mu) / 1024, float(mt) / 1024, float(t)
        except Exception:
            pass


class Mic:
    """Tum mikrofon kaynaklarini (monitor haric) birlikte sessize alir/acar."""

    def __init__(self):
        self.muted = False
        self._last = 0.0

    def _sources(self):
        out = _run(["pactl", "list", "short", "sources"])
        return [line.split("\t")[0] for line in out.splitlines() if line and ".monitor" not in line]

    def refresh(self, force=False):
        now = time.time()
        if not force and now - self._last < 1.0:
            return
        self._last = now
        self.muted = "yes" in _run(["pactl", "get-source-mute", "@DEFAULT_SOURCE@"])

    def toggle(self):
        self.refresh(force=True)
        target = "0" if self.muted else "1"
        for src in self._sources():
            _run(["pactl", "set-source-mute", src, target])
        _run(["pactl", "set-source-mute", "@DEFAULT_SOURCE@", target])
        self.refresh(force=True)


class Camera:
    """uvcvideo modulunu yukleyip kaldirarak kamerayi acar/kapatir.
    sudo sifresiz kural gerekir: packaging/n4bar-sudoers"""

    def __init__(self):
        self.enabled = True
        self.error = ""
        self._last = 0.0

    def refresh(self, force=False):
        now = time.time()
        if not force and now - self._last < 2.0:
            return
        self._last = now
        try:
            with open("/proc/modules") as f:
                self.enabled = any(line.startswith("uvcvideo ") for line in f)
        except OSError:
            pass

    def toggle(self):
        self.refresh(force=True)
        cmd = ["sudo", "-n", "modprobe", "-r", "uvcvideo"] if self.enabled else ["sudo", "-n", "modprobe", "uvcvideo"]
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
            self.error = r.stderr.strip() if r.returncode else ""
        except Exception as e:
            self.error = str(e)
        self.refresh(force=True)


class Dnd:
    """GNOME bildirim afislerini kapatir (rahatsiz etmeyin)."""

    def __init__(self):
        self.enabled = False
        self._last = 0.0

    def refresh(self, force=False):
        now = time.time()
        if not force and now - self._last < 2.0:
            return
        self._last = now
        out = _run(["gsettings", "get", "org.gnome.desktop.notifications", "show-banners"])
        self.enabled = "false" in out

    def toggle(self):
        self.refresh(force=True)
        _run(["gsettings", "set", "org.gnome.desktop.notifications", "show-banners", "true" if self.enabled else "false"])
        self.refresh(force=True)
