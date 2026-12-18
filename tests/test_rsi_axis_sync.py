"""RSI/Stoch basement keeps the candle time axis, including warmup bars."""

from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = (ROOT / "scripts" / "build_dashboard.py").read_text(encoding="utf-8")


class RsiAxisSyncTests(unittest.TestCase):
    def test_rsi_levels_cover_every_bar(self):
        self.assertIn("const lvl = (level) => bars.map((b) => ({ time: b.time, value: level }));", SRC)
        self.assertIn("rsiStochLvlA.setData(lvl(70));", SRC)
        self.assertIn("rsiStochLvlB.setData(lvl(50));", SRC)
        self.assertIn("rsiStochLvlA.setData(lvl(80));", SRC)
        self.assertIn("rsiStochLvlB.setData(lvl(20));", SRC)
        self.assertNotIn("lvl(rsi, 70)", SRC)
        self.assertNotIn("lvl(stoch.k, 80)", SRC)


if __name__ == "__main__":
    unittest.main()
