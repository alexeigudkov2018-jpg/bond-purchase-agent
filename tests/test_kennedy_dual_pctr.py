"""Kennedy Trend paints Donchian and both %R(5) and %R(20) together."""

from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = (ROOT / "scripts" / "build_dashboard.py").read_text(encoding="utf-8")


class KennedyDualPctRTests(unittest.TestCase):
    def test_kennedy_button_connects_donchian_and_dual_pct_r(self):
        self.assertIn("Kennedy Trend (MA+HA · Donchian · %R5/%R20)", SRC)
        self.assertIn("Donchian 20 + %R", SRC)
        self.assertIn("Подвал: %R (5 и 20)", SRC)
        self.assertIn("if (kennedyOn) enableDonchianChannel();", SRC)
        self.assertIn("if (donchOn) enablePctRPane();", SRC)
        self.assertIn("if (on) enablePctRPane();", SRC)

    def test_pct_r_pane_draws_both_periods(self):
        self.assertIn('id="pctRChart20"', SRC)
        self.assertIn("Быстрый %R(5)", SRC)
        self.assertIn("Медленный %R(20)", SRC)
        self.assertIn("const pr5 = percentR(bars, 5);", SRC)
        self.assertIn("const pr20 = percentR(bars, 20);", SRC)
        self.assertIn("pctRHist.setData(hist);", SRC)
        self.assertIn("pctRHist20.setData(hist20);", SRC)
        self.assertIn("const lvlAll = (level) => bars.map((b) => ({ time: b.time, value: level }));", SRC)
        self.assertIn("pctRSma20.setData(sma20Pts);", SRC)
        self.assertIn("%R(5) / SMA10", SRC)
        self.assertIn("%R(20) / SMA10", SRC)
        self.assertNotIn("pctRPeriod", SRC)
        self.assertNotIn("pctRSpeed", SRC)
        self.assertEqual(SRC.count("const pctRH = fullscreenOn ? 210 : 190;"), 1)


if __name__ == "__main__":
    unittest.main()
