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

    def test_openpositions_split_and_positive_shorts(self):
        rows = [
            {
                "tradedate": "2026-12-18",
                "is_fiz": 0,
                "open_position_long": 50590,
                "open_position_short": 42348,
            },
            {
                "tradedate": "2026-12-18",
                "is_fiz": 1,
                "open_position_long": 71599,
                "open_position_short": 79841,
            },
            {
                "tradedate": "2026-12-17",
                "is_fiz": 1,
                "open_position_long": 1,
                "open_position_short": 1,
            },
        ]
        self.assertEqual(fs.latest_open_date(rows), "2026-12-18")
        snap = fs.split_open_day(rows, "2026-12-18")
        self.assertEqual(snap["FIZ"]["open_position_long"], 71599)
        self.assertAlmostEqual(
            fs.long_share(snap["FIZ"]["open_position_long"], snap["FIZ"]["open_position_short"]),
            100.0 * 71599 / (71599 + 79841),
        )

    def test_weighted_long_share_uses_notional(self):
        legs = [
            {"notional": 10.0, "fiz_long": 80.0, "fiz_short": 20.0},
            {"notional": 1.0, "fiz_long": 0.0, "fiz_short": 100.0},
        ]
        # 800 long vs 200+100 short-equivalent gross: long 800 / gross 1100
        self.assertAlmostEqual(fs.weighted_long_share(legs, "FIZ"), 100.0 * 800 / 1100)

    def test_trailing_percentile_ignores_future(self):
        series = [1.0, 2.0, 3.0, 100.0]
        self.assertAlmostEqual(fs.trailing_percentile(series, 2, window=3), 100.0)

    def test_bearish_divergence_price_high_sensor_lower(self):
        history = []
        for i in range(40):
            history.append({"date": f"2026-01-{i+1:02d}", "imoex": 100.0, "aaii": 50.0, "naaim": 40.0})
        # two swing highs: price 110 then 120, AAII 70 then 60
        for i, px, sensor in ((10, 110.0, 70.0), (24, 120.0, 60.0)):
            history[i]["imoex"] = px
            history[i]["aaii"] = sensor
        marks = fs.find_sensor_divergences(history, "aaii")
        self.assertTrue(any(m["kind"] == "bear" and m["date2"] == "2026-01-25" for m in marks))

    def test_bullish_divergence_price_low_sensor_higher(self):
        history = []
        for i in range(40):
            history.append({"date": f"2026-02-{i+1:02d}", "imoex": 100.0, "aaii": 50.0, "naaim": 40.0})
        for i, px, sensor in ((10, 90.0, 30.0), (24, 80.0, 38.0)):
            history[i]["imoex"] = px
            history[i]["naaim"] = sensor
        marks = fs.find_sensor_divergences(history, "naaim")
        self.assertTrue(any(m["kind"] == "bull" and m["date2"] == "2026-02-25" for m in marks))

    def test_no_divergence_when_sensor_confirms_price(self):
        history = []
        for i in range(40):
            history.append({"date": f"2026-03-{i+1:02d}", "imoex": 100.0, "aaii": 50.0, "naaim": 40.0})
        for i, px, sensor in ((10, 110.0, 60.0), (24, 120.0, 68.0)):
            history[i]["imoex"] = px
            history[i]["aaii"] = sensor
        self.assertEqual(fs.find_sensor_divergences(history, "aaii"), [])


if __name__ == "__main__":
    unittest.main()
