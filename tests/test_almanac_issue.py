"""Almanac monthly issue pipeline: NSI scoring, soft-fail pack."""

from __future__ import annotations

import unittest

from scripts.almanac_issue import (
    ISSUE1_DATE,
    STAGE_RULES,
    build_almanac_issue,
    build_compare_windows,
    current_month_nsi,
    is_actively_traded,
    load_radar_events,
    radar_nsi_score,
)


class AlmanacIssueTests(unittest.TestCase):
    def test_radar_nsi_score_scale(self):
        self.assertEqual(radar_nsi_score(2, 5), 2)
        self.assertEqual(radar_nsi_score(1, 4), 1)
        self.assertEqual(radar_nsi_score(3, 2), 0)
        self.assertEqual(radar_nsi_score(0, 5), 0)
        self.assertEqual(radar_nsi_score(-2, 4), -1)
        self.assertEqual(radar_nsi_score(-4, 5), -2)

    def test_load_radar_and_month_nsi(self):
        events = load_radar_events()
        self.assertGreater(len(events), 10)
        self.assertIn("nsi_score", events[0])
        nsi = current_month_nsi(events)
        self.assertIn("month", nsi)
        self.assertIn("nsi", nsi)
        self.assertTrue(nsi.get("tooltip"))
        self.assertIn("−2 сильный шок", nsi["tooltip"])
        self.assertIn("+2 сильный позитив", nsi["tooltip"])

    def test_build_pack_soft(self):
        pack = build_almanac_issue(series={}, bars={}, kpi={}, stovall={}, sr_moex={})
        self.assertTrue(pack.get("ok"))
        self.assertEqual(pack.get("issue1_date"), ISSUE1_DATE)
        self.assertIn("since_issue", (pack.get("compare") or {}).get("modes") or {})
        self.assertIsInstance(pack.get("table_a"), list)
        self.assertIsInstance(pack.get("table_b"), list)
        self.assertIn("bonds", pack.get("table_c") or {})

    def test_stage_focus_chapter7(self):
        self.assertEqual(STAGE_RULES[0]["focus"], ["PLZL", "MOEX", "ASTR"])
        self.assertEqual(STAGE_RULES[1]["focus"], ["SBER", "T", "VTBR", "IRAO", "FEES"])
        self.assertEqual(STAGE_RULES[2]["focus"], ["ROSN", "LKOH", "TATN", "SNGS"])

    def test_is_actively_traded_excludes_stale_zero_volume(self):
        bars = {
            "IMOEX": [
                {"time": "2026-12-15", "close": 100.0, "volume": 1},
                {"time": "2026-12-16", "close": 101.0, "volume": 1},
                {"time": "2026-12-17", "close": 102.0, "volume": 1},
            ],
            "SBER": [
                {"time": "2026-12-15", "close": 300.0, "volume": 1000},
                {"time": "2026-12-16", "close": 301.0, "volume": 1100},
                {"time": "2026-12-17", "close": 302.0, "volume": 1200},
            ],
            "PIKK": [
                {"time": "2026-11-24", "close": 500.0, "volume": 0},
                {"time": "2026-11-24", "close": 500.0, "volume": 0},
            ],
        }
        self.assertTrue(is_actively_traded(bars, "SBER", asof="2026-12-17", max_lag_sessions=3))
        self.assertFalse(is_actively_traded(bars, "PIKK", asof="2026-12-17", max_lag_sessions=3))

    def test_compare_leaders_skip_suspended(self):
        bars = {
            "IMOEX": [
                {"time": "2026-11-20", "close": 2500.0, "volume": 1},
                {"time": "2026-12-15", "close": 2550.0, "volume": 1},
                {"time": "2026-12-16", "close": 2560.0, "volume": 1},
                {"time": "2026-12-17", "close": 2570.0, "volume": 1},
            ],
            "SBER": [
                {"time": "2026-11-20", "close": 280.0, "volume": 100},
                {"time": "2026-12-15", "close": 290.0, "volume": 100},
                {"time": "2026-12-16", "close": 295.0, "volume": 100},
                {"time": "2026-12-17", "close": 310.0, "volume": 100},
            ],
            "GAZP": [
                {"time": "2026-11-20", "close": 120.0, "volume": 100},
                {"time": "2026-12-15", "close": 110.0, "volume": 100},
                {"time": "2026-12-16", "close": 105.0, "volume": 100},
                {"time": "2026-12-17", "close": 100.0, "volume": 100},
            ],
            "LKOH": [
                {"time": "2026-11-20", "close": 7000.0, "volume": 100},
                {"time": "2026-12-15", "close": 7100.0, "volume": 100},
                {"time": "2026-12-16", "close": 7050.0, "volume": 100},
                {"time": "2026-12-17", "close": 7200.0, "volume": 100},
            ],
            "PIKK": [
                {"time": "2026-11-24", "close": 500.0, "volume": 0},
            ],
        }
        windows = build_compare_windows(None, bars, {}, {}, {})
        since = ((windows.get("modes") or {}).get("since_issue") or {}).get("rows") or []
        leaders = [r for r in since if str(r.get("metric") or "").startswith("Лидер")]
        tickers = {r.get("ticker") for r in leaders}
        self.assertNotIn("PIKK", tickers)
        self.assertTrue(any(r.get("ticker") == "SBER" for r in leaders))
        self.assertTrue(any("активные" in str(r.get("signal") or "") for r in leaders))


if __name__ == "__main__":
    unittest.main()
