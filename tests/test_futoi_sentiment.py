"""Unit tests for AAII-RF / NAAIM-RF helpers."""
from __future__ import annotations

import unittest

from scripts import futoi_sentiment as fs


class FutoiSentimentTests(unittest.TestCase):
    def test_long_share(self):
        self.assertAlmostEqual(fs.long_share(75, -25), 75.0)
        self.assertAlmostEqual(fs.long_share(30, -70), 30.0)
        self.assertIsNone(fs.long_share(0, 0))

    def test_aaii_zones(self):
        self.assertEqual(fs.aaii_zone(80)["id"], "euphoria")
        self.assertEqual(fs.aaii_zone(20)["id"], "pessimism")
        self.assertEqual(fs.aaii_zone(54)["id"], "neutral")

    def test_latest_snapshot_takes_last_time(self):
        rows = [
            {"tradedate": "2026-12-06", "tradetime": "10:00:00", "clgroup": "FIZ", "pos_long": 1},
            {"tradedate": "2026-12-06", "tradetime": "19:00:00", "clgroup": "FIZ", "pos_long": 9},
            {"tradedate": "2026-12-05", "tradetime": "23:50:00", "clgroup": "FIZ", "pos_long": 3},
        ]
        snap = fs.latest_snapshot(rows)
        self.assertEqual(snap["FIZ"]["pos_long"], 9)

    def test_percentile_rank(self):
        self.assertAlmostEqual(fs.percentile_rank([1, 2, 3, 4], 3), 75.0)


if __name__ == "__main__":
    unittest.main()
