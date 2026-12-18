import json, sys, tempfile, time, unittest
from pathlib import Path
from unittest import mock
sys.path.insert(0, str(Path(__file__).parent.parent))
import scan

NOW = time.mktime((2026, 12, 18, 12, 0, 0, 0, 0, -1))
DAY = 86400


class ScanTest(unittest.TestCase):
    def test_health(self):
        self.assertEqual(scan.health_for(NOW - DAY, NOW), 1)
        self.assertTrue(0 < scan.health_for(NOW - 4 * DAY, NOW) < 1)
        self.assertEqual(scan.health_for(NOW - 8 * DAY, NOW), 0)

    def test_empty_history(self):
        s = scan.compute([], "2026-12-18", NOW)
        self.assertEqual((s["growth"], s["streak"], s["health"]), (0, 0, 1))

    def test_streak_survives_until_tonight(self):
        s = scan.compute([(NOW - DAY, "a"), (NOW - 2 * DAY, "a"), (NOW - 4 * DAY, "b")], "2026-12-01", NOW)
        self.assertEqual((s["streak"], s["today"], s["total"]), (2, 0, 3))

    def test_github_cache(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(scan, "CACHE", Path(d) / "c.json"):
            with mock.patch.object(scan, "fetch_github", return_value=[[5, "x", "r"]]):
                self.assertEqual(scan.github_events("2026-12-01", NOW), [[5, "x", "r"]])
            with mock.patch.object(scan, "fetch_github", side_effect=RuntimeError("offline")) as f, \
                    mock.patch("sys.stderr"):
                self.assertEqual(scan.github_events("2026-12-01", NOW + 60), [[5, "x", "r"]])
                f.assert_not_called()
                self.assertEqual(scan.github_events("2026-12-01", NOW + 700), [[5, "x", "r"]])
            with mock.patch.object(scan, "fetch_github", return_value=[[9, "y", "r"]]):
                self.assertEqual(len(scan.github_events("2026-12-01", NOW + 1400)), 2)


if __name__ == "__main__":
    unittest.main()
