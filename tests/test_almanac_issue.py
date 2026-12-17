"""Almanac monthly issue pipeline: NSI scoring, soft-fail pack."""

from __future__ import annotations

import unittest

from scripts.almanac_issue import (
    ISSUE1_DATE,
    build_almanac_issue,
    current_month_nsi,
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

    def test_build_pack_soft(self):
        pack = build_almanac_issue(series={}, bars={}, kpi={}, stovall={}, sr_moex={})
        self.assertTrue(pack.get("ok"))
        self.assertEqual(pack.get("issue1_date"), ISSUE1_DATE)
        self.assertIn("since_issue", (pack.get("compare") or {}).get("modes") or {})
        self.assertIsInstance(pack.get("table_a"), list)
        self.assertIsInstance(pack.get("table_b"), list)
        self.assertIn("bonds", pack.get("table_c") or {})


if __name__ == "__main__":
    unittest.main()
