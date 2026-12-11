"""TOML yazici yuvarlak yolculuk testleri: dumps -> tomllib -> ayni sozluk; config.load ile okunabilir."""
from __future__ import annotations

import datetime
import os
import sys
import tempfile
import tomllib
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from n4bar import config as cfgmod  # noqa: E402
from n4bar.tomlwrite import dumps  # noqa: E402

EXAMPLE = os.path.join(ROOT, "config.example.toml")


class RoundTrip(unittest.TestCase):
    def _rt(self, d):
        text = dumps(d)
        back = tomllib.loads(text)
        self.assertEqual(back, d, msg="\n" + text)
        return text

    def test_example_config(self):
        with open(EXAMPLE, "rb") as f:
            raw = tomllib.load(f)
        text = self._rt(raw)
        # yazilan dosya config.load ile okunup ayni Config'i vermeli
        with tempfile.NamedTemporaryFile("w", suffix=".toml", delete=False) as t:
            t.write(text)
        try:
            a = cfgmod.load(EXAMPLE)
            b = cfgmod.load(t.name)
        finally:
            os.unlink(t.name)
        self.assertEqual(a.general, b.general)
        self.assertEqual(a.led_colors, b.led_colors)
        self.assertEqual(a.theme, b.theme)
        self.assertEqual(a.pages, b.pages)
        self.assertEqual(a.keypages, b.keypages)
        self.assertEqual(a.knobs, b.knobs)
        self.assertEqual(len(b.keypages), 2)
        self.assertEqual(len(b.keypages[0].keys), 10)
        self.assertEqual(b.knobs[1].press, {"type": "mute"})

    def test_scalars_and_strings(self):
        self._rt({
            "s": 'tir"nak\\ters \n yeni \t sekme \x01 kontrol ünïcödé',
            "i": -42, "f": 1.0, "f2": 2.5e-07, "big": 10**15, "b": True, "b2": False,
            "lst": [1, 2, 3], "mixed_nested": [[1, 2], ["a"]], "empty": [],
            "dt": datetime.datetime(2025, 1, 2, 3, 4, 5), "d": datetime.date(2025, 1, 2),
            "quoted key": 1, "ünlü": 2,
        })

    def test_nested_tables_and_arrays(self):
        self._rt({
            "general": {"a": 1, "sub": {"x": "y", "deep": {"z": [1, 2]}}},
            "only_tables": {"inner": {"v": 1}},
            "arr": [{"n": 1, "act": {"type": "app", "flag": True}, "items": [{"t": "a"}, {"t": "b", "w": 3}]},
                    {"n": 2, "items": []}],
            "strip": {"pages": [{"name": "P", "items": [{"type": "clock", "on_tap": {"type": "mute"}}]}]},
            "list_of_tables_in_inline": {"x": [{"a": 1}]},
        })

    def test_empty_dict(self):
        self._rt({"general": {}, "x": {"y": {}}})

    def test_header_comment(self):
        text = dumps({"a": 1}, header="satir 1\n\nsatir 3")
        self.assertTrue(text.startswith("# satir 1\n#\n# satir 3\n"))
        self.assertEqual(tomllib.loads(text), {"a": 1})

    def test_from_dict_matches_load(self):
        with open(EXAMPLE, "rb") as f:
            raw = tomllib.load(f)
        a = cfgmod.load(EXAMPLE)
        b = cfgmod.from_dict(raw, EXAMPLE)
        self.assertEqual(a, b)


if __name__ == "__main__":
    unittest.main()
