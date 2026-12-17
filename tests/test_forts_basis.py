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

    def test_nearest_skips_near_expiry(self):
        securities = [
            {"SECID": "MXZ6", "ASSETCODE": "MIX", "LASTTRADEDATE": "2026-12-17"},
            {"SECID": "MXH7", "ASSETCODE": "MIX", "LASTTRADEDATE": "2027-03-18"},
        ]
        md = {
            "MXZ6": {"LAST": 221675, "SETTLEPRICE": 221697},
            "MXH7": {"LAST": 225525, "SETTLEPRICE": 225675},
        }
        pick = fb.nearest_quarterly(securities, md, "MIX", today=date(2026, 12, 17))
        self.assertIsNotNone(pick)
        assert pick is not None
        self.assertEqual(pick["secid"], "MXH7")
        self.assertGreaterEqual(pick["days"], 5)


if __name__ == "__main__":
    unittest.main()
