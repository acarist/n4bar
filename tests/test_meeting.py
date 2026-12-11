import unittest

from n4bar.actions import MEETING_APPS, MEETING_CONTROLS, match_meeting_window


class MeetingMatch(unittest.TestCase):
    WINS = [
        (1, "(50) Some video - YouTube — Mozilla Firefox", "firefox"),
        (2, "Google Meet — Mozilla Firefox", "firefox"),              # landing page: not a call
        (3, "#general (Channel) - Acme - Slack", "slack"),
        (4, "Meet – abc-defg-hij — Mozilla Firefox", "firefox"),
        (5, "Zoom Meeting", "zoom"),
    ]

    def test_auto_prefers_most_recent_meeting_window(self):
        self.assertEqual(match_meeting_window(self.WINS), (3, "slack"))

    def test_specific_app(self):
        self.assertEqual(match_meeting_window(self.WINS, "meet"), (4, "meet"))
        self.assertEqual(match_meeting_window(self.WINS, "zoom"), (5, "zoom"))
        self.assertIsNone(match_meeting_window(self.WINS, "teams"))

    def test_meet_landing_page_is_not_a_call(self):
        self.assertIsNone(match_meeting_window([self.WINS[1]], "meet"))

    def test_table_shape(self):
        for name, spec in MEETING_APPS.items():
            for c in MEETING_CONTROLS:
                self.assertIn(c, spec, f"{name} missing {c}")
            self.assertTrue(spec["title"] or spec["wm_class"])


if __name__ == "__main__":
    unittest.main()
