"""Komut satiri: n4bar run | events | test-strip | preview | gui"""
from __future__ import annotations

import argparse
import sys
import time


def cmd_list(_a) -> int:
    from .hidraw import enumerate_devices
    devs = enumerate_devices()
    if not devs:
        print("Cihaz bulunamadi (5548:1021/1008/1023, udev kurali ve kablo kontrol edin)")
        return 1
    for d in devs:
        print(d)
    return 0


def cmd_events(a) -> int:
    from .protocol import N4Pro
    dev = N4Pro.open_first()
    if dev is None:
        print("Cihaz bulunamadi"); return 1
    print(f"Bagli: {dev.info}  firmware={dev.firmware}")
    print("Olaylar dinleniyor (Ctrl-C ile cikis)...")
    t_end = time.time() + a.seconds if a.seconds else None
    try:
        while t_end is None or time.time() < t_end:
            ev = dev.read_event(0.5)
            if ev is None:
                continue
            raw = ev.raw[:16].hex(" ") if a.raw or ev.kind == "unknown" else ""
            print(f"{time.strftime('%H:%M:%S')} {ev} {raw}", flush=True)
    except KeyboardInterrupt:
        pass
    finally:
        dev.close()
    return 0


def cmd_test_strip(a) -> int:
    from .protocol import N4Pro, STRIP_SIZE
    from .render import test_pattern
    dev = N4Pro.open_first()
    if dev is None:
        print("Cihaz bulunamadi"); return 1
    print(f"Bagli: {dev.info} firmware={dev.firmware}")
    dev.initialize()
    img = test_pattern(STRIP_SIZE)
    if a.out:
        img.save(a.out); print("onizleme:", a.out)
    dev.set_strip(img)
    print("Serite test deseni gonderildi.")
    dev.close()
    return 0


def cmd_preview(a) -> int:
    from .app import App
    app = App(a.config, headless=True)
    img = app.render_strip()
    img.save(a.out)
    print("yazildi:", a.out)
    return 0


def cmd_gui(a) -> int:
    from .gui import main as gui_main
    return gui_main(a.config, quit_after=a.quit_after, screenshot=a.screenshot)


def cmd_run(a) -> int:
    from .app import App
    app = App(a.config)
    return app.run()


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="n4bar", description="Mirabox N4 Pro bagimsiz dokunmatik serit/tus araci")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list", help="bagli cihazlari listele").set_defaults(fn=cmd_list)
    e = sub.add_parser("events", help="ham olaylari yazdir (hata ayiklama)")
    e.add_argument("--seconds", type=float, default=0, help="bu kadar saniye sonra cik")
    e.add_argument("--raw", action="store_true", help="ham baytlari da goster")
    e.set_defaults(fn=cmd_events)
    t = sub.add_parser("test-strip", help="serite numarali test deseni ciz")
    t.add_argument("--out", help="deseni PNG olarak da kaydet")
    t.set_defaults(fn=cmd_test_strip)
    v = sub.add_parser("preview", help="config'e gore seridi PNG'ye ciz (cihaz gerekmez)")
    v.add_argument("--config", default=None)
    v.add_argument("--out", default="strip-preview.png")
    v.set_defaults(fn=cmd_preview)
    g = sub.add_parser("gui", help="ayar arayuzunu ac (GTK4/libadwaita)")
    g.add_argument("--config", default=None)
    g.add_argument("--quit-after", type=float, default=0, help=argparse.SUPPRESS)   # test: N sn sonra kapan
    g.add_argument("--screenshot", default=None, help=argparse.SUPPRESS)            # test: kapanmadan PNG kaydet
    g.set_defaults(fn=cmd_gui)
    r = sub.add_parser("run", help="servisi calistir")
    r.add_argument("--config", default=None)
    r.set_defaults(fn=cmd_run)
    a = p.parse_args(argv)
    return a.fn(a)
