"""GUI model and preview tests (need GTK; skipped otherwise, no display required)."""
from __future__ import annotations

import os
import sys
import tempfile
import tomllib
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
EXAMPLE = os.path.join(ROOT, "config.example.toml")
os.environ["N4BAR_LANG"] = "en"   # assertions below use the English source strings

try:
    import gi
    gi.require_version("Gtk", "4.0")
    gi.require_version("Adw", "1")
    from gi.repository import Gtk  # noqa: F401
    HAVE_GTK = True
except Exception:  # noqa: BLE001
    HAVE_GTK = False
else:
    from n4bar import i18n
    i18n.set_language("en")


@unittest.skipUnless(HAVE_GTK, "GTK4/libadwaita not available")
class ModelTests(unittest.TestCase):
    def setUp(self):
        from n4bar.gui.model import ConfigModel
        self.tmp = tempfile.NamedTemporaryFile("w", suffix=".toml", delete=False)
        self.tmp.write(open(EXAMPLE).read()); self.tmp.close()
        self.m = ConfigModel(self.tmp.name)

    def tearDown(self):
        for p in (self.tmp.name, self.tmp.name + ".bak", self.tmp.name + ".tmp"):
            if os.path.exists(p):
                os.unlink(p)

    def test_load_not_dirty(self):
        self.assertFalse(self.m.dirty)
        self.assertEqual(len(self.m.pages), 2)
        self.assertEqual(len(self.m.keypages), 2)

    def test_key_ops_and_save_roundtrip(self):
        from n4bar.gui.spec import new_action
        self.m.set_key(0, 1, {"action": new_action("hotkey")})
        self.m.swap_keys(0, 1, 2)
        self.assertTrue(self.m.dirty)
        self.assertEqual(self.m.key(0, 2)["action"]["type"], "hotkey")
        self.assertEqual(self.m.key(0, 1)["action"]["desktop"], "com.anthropic.Claude")
        self.m.save()
        self.assertFalse(self.m.dirty)
        with open(self.tmp.name, "rb") as f:
            back = tomllib.load(f)
        self.assertEqual(back, self.m.data)
        self.assertTrue(os.path.exists(self.tmp.name + ".bak"))
        from n4bar import config as cfgmod
        cfg = cfgmod.load(self.tmp.name)
        self.assertEqual(cfg.keypages[0].keys[2].action, {"type": "hotkey", "keys": ""})

    def test_strip_ops(self):
        from n4bar.gui.spec import new_strip_item
        n = len(self.m.strip_items(0))
        i = self.m.insert_strip_item(0, 1, new_strip_item("text"))
        self.assertEqual(i, 1)
        self.assertEqual(self.m.strip_items(0)[1]["type"], "text")
        j = self.m.move_strip_item(0, 1, n + 1)         # to the end
        self.assertEqual(j, n)
        self.assertEqual(self.m.strip_items(0)[-1]["type"], "text")
        self.m.remove_strip_item(0, n)
        self.assertEqual(len(self.m.strip_items(0)), n)
        vol = new_strip_item("volume_widget")
        self.assertEqual(vol["type"], "volume")
        self.assertEqual(vol["on_tap"], {"type": "mute"})

    def test_pages_and_knobs(self):
        idx = self.m.add_page("strip", "Yeni")
        self.assertEqual(self.m.pages[idx]["name"], "Yeni")
        self.m.rename_page("strip", idx, "Yeni2")
        self.assertEqual(self.m.move_page("strip", idx, -1), idx - 1)
        self.m.remove_page("strip", idx - 1)
        self.assertEqual(len(self.m.pages), 2)
        self.assertIsNone(self.m.knob(9))
        k = self.m.knob(9, create=True)
        k["press"] = {"type": "lock"}
        self.assertEqual(self.m.knob(9)["press"]["type"], "lock")

    def test_legacy_keys_converted(self):
        from n4bar.gui.model import ConfigModel
        with open(self.tmp.name, "w") as f:
            f.write('[[keys]]\nindex = 1\naction = { type = "lock" }\n')
        m = ConfigModel(self.tmp.name)
        self.assertEqual(len(m.keypages), 1)
        self.assertEqual(m.key(0, 1)["action"]["type"], "lock")
        self.assertNotIn("keys", m.data)


@unittest.skipUnless(HAVE_GTK, "GTK4/libadwaita not available")
class PreviewTests(unittest.TestCase):
    def test_uses_app_renderer(self):
        """The GUI preview must go through the same App.render_strip / render_key as 'n4bar preview'."""
        from n4bar.app import App
        from n4bar.gui.model import ConfigModel
        from n4bar.gui.preview import Previewer, strip_layout
        m = ConfigModel(EXAMPLE)
        pv = Previewer()
        with mock.patch.object(App, "render_strip", wraps=App.render_strip, autospec=True) as rs, \
             mock.patch.object(App, "render_key", wraps=App.render_key, autospec=True) as rk:
            img = pv.render_strip(m, 1)
            keys = pv.render_keys(m, 0)
        self.assertEqual(rs.call_count, 1)
        self.assertEqual(rk.call_count, 10)
        self.assertEqual(img.size, (800, 148))
        self.assertEqual(keys[1].size, (112, 112))
        layout, total = strip_layout(m.strip_items(0))
        self.assertEqual(len(layout), 5)
        self.assertTrue(all(lo is not None for lo in layout))
        self.assertEqual(total, 141 * 4 + 180 + 10 * 4)
        app = App(config=m.build_config(), headless=True)
        self.assertEqual([(li.x0, li.x1) for li in app.layouts[0]], [(lo[0], lo[1]) for lo in layout])

    def test_texture(self):
        from PIL import Image
        from n4bar.gui.preview import pil_to_texture
        tex = pil_to_texture(Image.new("RGB", (12, 7), (1, 2, 3)))
        self.assertEqual((tex.get_width(), tex.get_height()), (12, 7))


@unittest.skipUnless(HAVE_GTK, "GTK4/libadwaita not available")
class SpecTests(unittest.TestCase):
    def test_summaries_and_labels(self):
        from n4bar.gui.spec import summarize, type_label, action_label, new_action, ACTIONS, WIDGETS
        self.assertEqual(summarize({"type": "volume", "delta": -5}), "Volume ± -5")
        self.assertEqual(summarize({"type": "page", "goto": 2}), "Strip page → 2")
        self.assertEqual(type_label("volume"), "Volume meter")
        self.assertEqual(action_label("volume"), "Volume ±")
        for t in ACTIONS:
            a = new_action(t)
            self.assertEqual(a["type"], t)
        self.assertEqual(WIDGETS["volume_widget"]["type"], "volume")

    def test_hotkey_combo(self):
        from gi.repository import Gdk
        from n4bar.gui.editors import keyevent_to_combo
        disp = Gdk.Display.get_default()
        if disp is None:
            self.skipTest("no display")
        st = Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.ALT_MASK
        self.assertEqual(keyevent_to_combo(Gdk.KEY_t, 0, st, disp), "ctrl+alt+t")
        self.assertEqual(keyevent_to_combo(Gdk.KEY_Return, 0, Gdk.ModifierType(0), disp), "enter")
        self.assertIsNone(keyevent_to_combo(Gdk.KEY_Control_L, 0, st, disp))
        from n4bar.actions import Hotkeys
        self.assertEqual(Hotkeys().parse("ctrl+alt+t"), ["KEY_LEFTCTRL", "KEY_LEFTALT", "KEY_T"])


if __name__ == "__main__":
    unittest.main()
