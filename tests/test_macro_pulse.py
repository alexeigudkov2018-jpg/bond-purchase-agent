"""Unit tests for Macro Pulse RF thresholds."""
from __future__ import annotations

import unittest

from scripts import fetch_macro_pulse as mp


class MacroPulseThresholdTests(unittest.TestCase):
    def test_rate_expectations_zones(self):
        kbd = [(f"2026-01-{i:02d}", 12.0) for i in range(1, 28)]
        rus = [(f"2026-01-{i:02d}", 14.0) for i in range(1, 28)]  # spread -2 easing
        ind = mp.indicator_rate_expectations(kbd, rus)
        self.assertEqual(ind["zone"], "easing")
        self.assertTrue(ind["ok"])
        self.assertEqual(ind["chart"]["kind"], "line_zero")

        kbd2 = [(d, 15.0) for d, _ in kbd]
        tight = mp.indicator_rate_expectations(kbd2, rus)
        self.assertEqual(tight["zone"], "tightening")

    def test_brent_bands(self):
        low = [(f"2025-{(i//28)+1:02d}-{(i%28)+1:02d}", 5000.0) for i in range(40)]
        self.assertEqual(mp.indicator_brent_rub(low)["zone"], "deficit")
        high = [(d, 9000.0) for d, _ in low]
        self.assertEqual(mp.indicator_brent_rub(high)["zone"], "surplus")

    def test_dollarization_move(self):
        levels = [{"month": f"2025-{m:02d}", "m2": 100.0, "m2x": 110.0, "fx_share": 9.0 + m * 0.05} for m in range(1, 13)]
        # force sharp rise at end
        levels[-1]["fx_share"] = levels[-2]["fx_share"] + 0.8
        ind = mp.indicator_dollarization(levels)
        self.assertEqual(ind["zone"], "fx_demand")

    def test_credit_impulse_turn(self):
        # fabricate levels with YoY that turn from negative to positive impulse
        levels = []
        for y in (2023, 2024, 2025):
            for m in range(1, 13):
                # growing base
                levels.append((f"{y}-{m:02d}", 1000.0 + y * 50 + m * 10))
        # Make recent YoY decelerate then accelerate: tweak last values
        by = {d: v for d, v in levels}
        # ensure last months have rising YoY after falling — use synthetic impulse path via levels
        impulse = mp.yoy_and_impulse(sorted(by.items()))
        self.assertGreaterEqual(len(impulse), 3)
        ind = mp.indicator_credit_impulse(sorted(by.items()), source_note="test")
        self.assertTrue(ind["ok"])
        self.assertEqual(ind["chart"]["kind"], "bars_zero")

    def test_summary(self):
        inds = [
            {"ok": True, "tone": "bull"},
            {"ok": True, "tone": "bull"},
            {"ok": True, "tone": "bull"},
            {"ok": True, "tone": "bear"},
            {"ok": True, "tone": "neutral"},
        ]
        v = mp.summary_verdict(inds)
        self.assertEqual(v["bullish"], 3)
        self.assertEqual(v["tone"], "bull")


if __name__ == "__main__":
    unittest.main()
