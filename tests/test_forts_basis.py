"""Unit tests for FORTS basis / implied / funding helpers."""
from __future__ import annotations

import unittest
from datetime import date

from scripts import forts_basis as fb


class FortsBasisMathTests(unittest.TestCase):
    def test_basis_and_implied(self):
        self.assertAlmostEqual(fb.basis_pct(110.0, 100.0), 10.0)
        self.assertAlmostEqual(fb.implied_ann(110.0, 100.0, 365), 10.0)
        self.assertAlmostEqual(fb.implied_ann(101.0, 100.0, 36.5), 10.0)
        self.assertIsNone(fb.basis_pct(None, 100.0))
        self.assertIsNone(fb.implied_ann(110.0, 100.0, 0))

    def test_funding_ann(self):
        self.assertAlmostEqual(fb.funding_ann(0.1), 36.5)
        self.assertIsNone(fb.funding_ann(None))

    def test_equity_verdict_thresholds(self):
        hot = fb.verdict_equity(0.5)
        self.assertEqual(hot["skew"], "long")
        cold = fb.verdict_equity(-0.5)
        self.assertEqual(cold["skew"], "short")
        mid = fb.verdict_equity(0.02)
        self.assertEqual(mid["skew"], "neutral")

    def test_trading_days_until(self):
        # Mon 2026-12-14 → Wed 2026-12-16: Tue+Wed = 2
        self.assertEqual(
            fb.trading_days_until(date(2026, 12, 16), date(2026, 12, 14)),
            2,
        )
        # Same day → 0
        self.assertEqual(
            fb.trading_days_until(date(2026, 12, 17), date(2026, 12, 17)),
            0,
        )
        # Fri → Mon: only Monday = 1 (weekend skipped)
        self.assertEqual(
            fb.trading_days_until(date(2026, 12, 21), date(2026, 12, 18)),
            1,
        )

    def test_nearest_rolls_when_under_3_trading_days(self):
        securities = [
            {"SECID": "MXZ6", "ASSETCODE": "MIX", "LASTTRADEDATE": "2026-12-17"},
            {"SECID": "MXH7", "ASSETCODE": "MIX", "LASTTRADEDATE": "2027-03-18"},
            {"SECID": "MXM7", "ASSETCODE": "MIX", "LASTTRADEDATE": "2027-06-17"},
            {"SECID": "IMOEXF", "ASSETCODE": "MIX", "LASTTRADEDATE": "2100-01-01"},
        ]
        md = {
            "MXZ6": {"LAST": 221675, "SETTLEPRICE": 221697},
            "MXH7": {"LAST": 225525, "SETTLEPRICE": 225675},
            "MXM7": {"LAST": 230350, "SETTLEPRICE": 230350},
        }
        # Expiry day: 0 trading days left → roll to MXH7
        pick = fb.nearest_quarterly(securities, md, "MIX", today=date(2026, 12, 17))
        self.assertIsNotNone(pick)
        assert pick is not None
        self.assertEqual(pick["secid"], "MXH7")
        self.assertTrue(pick["rolled"])
        self.assertEqual(pick["asset"], "MIX")

        # MXZ6 expires Thu 2026-12-17. From Tue 15: Wed+Thu = 2 < 3 → roll.
        pick2 = fb.nearest_quarterly(securities, md, "MIX", today=date(2026, 12, 15))
        self.assertEqual(pick2["secid"], "MXH7")
        self.assertTrue(pick2["rolled"])
        # From Mon 14: Tue+Wed+Thu = 3 → ещё держим front.
        pick3 = fb.nearest_quarterly(securities, md, "MIX", today=date(2026, 12, 14))
        self.assertEqual(pick3["secid"], "MXZ6")
        self.assertFalse(pick3["rolled"])

    def test_nearest_keeps_front_with_3_plus_trading_days(self):
        securities = [
            {"SECID": "SiH7", "ASSETCODE": "Si", "LASTTRADEDATE": "2027-03-18"},
            {"SECID": "SiM7", "ASSETCODE": "Si", "LASTTRADEDATE": "2027-06-17"},
        ]
        md = {
            "SiH7": {"LAST": 85160, "SETTLEPRICE": 85160},
            "SiM7": {"LAST": 86685, "SETTLEPRICE": 86685},
        }
        # Far from expiry — keep front; no hardcoded month in picker logic
        pick = fb.nearest_quarterly(securities, md, "Si", today=date(2026, 12, 17))
        self.assertEqual(pick["secid"], "SiH7")
        self.assertFalse(pick["rolled"])
        self.assertGreaterEqual(pick["trading_days_left"], 3)

    def test_nearest_skips_perpetual_by_assetcode(self):
        securities = [
            {"SECID": "CNYRUBF", "ASSETCODE": "CNYRUBTOM", "LASTTRADEDATE": "2100-01-01"},
            {"SECID": "CRH7", "ASSETCODE": "CNY", "LASTTRADEDATE": "2027-03-18"},
            {"SECID": "CRM7", "ASSETCODE": "CNY", "LASTTRADEDATE": "2027-06-17"},
        ]
        md = {
            "CRH7": {"LAST": 12.5, "SETTLEPRICE": 12.5},
            "CRM7": {"LAST": 12.7, "SETTLEPRICE": 12.7},
        }
        pick = fb.nearest_quarterly(securities, md, "CNY", today=date(2026, 12, 17))
        self.assertEqual(pick["secid"], "CRH7")


if __name__ == "__main__":
    unittest.main()
