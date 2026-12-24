"""Unit tests for Yardeni RF indicator thresholds."""
from __future__ import annotations

import unittest

from scripts import fetch_yardeni_macro as yd


class YardeniThresholdTests(unittest.TestCase):
    def test_fed_model_zones(self):
        cheap = yd.indicator_fed_model(pe=8.0, kbd10=10.0)  # E/P=12.5 → spread +2.5 neutral
        self.assertEqual(cheap["zone"], "neutral")
        very = yd.indicator_fed_model(pe=5.0, kbd10=10.0)  # E/P=20 → +10 bull
        self.assertEqual(very["zone"], "bull")
        rich = yd.indicator_fed_model(pe=20.0, kbd10=10.0)  # E/P=5 → -5 bear
        self.assertEqual(rich["zone"], "bear")

    def test_money_fountain_zones(self):
        self.assertEqual(yd.indicator_money_fountain(12.0, 5.0)["zone"], "bull")
        self.assertEqual(yd.indicator_money_fountain(8.0, 5.0)["zone"], "neutral")
        self.assertEqual(yd.indicator_money_fountain(3.0, 5.0)["zone"], "bear")

    def test_chart_payloads(self):
        # boom-bust with synthetic 80 sessions
        basket = [(f"2025-{(i // 28) + 1:02d}-{(i % 28) + 1:02d}", 100 + i * 0.2) for i in range(80)]
        cpi = [(d, 100.0) for d, _ in basket]
        bb = yd.indicator_boom_bust(basket, cpi)
        self.assertEqual(bb["chart"]["kind"], "line_sma")
        self.assertGreaterEqual(len(bb["chart"]["series"]), 55)
        from datetime import date, timedelta
        start = date(2020, 1, 1)
        long_basket = [((start + timedelta(days=i)).isoformat(), 100 + i * 0.05) for i in range(400)]
        long_cpi = [(d, 100.0) for d, _ in long_basket]
        long_bb = yd.indicator_boom_bust(long_basket, long_cpi)
        self.assertEqual(len(long_bb["chart"]["series"]), 400)
        self.assertEqual(long_bb["value"], round(long_basket[-1][1], 2))

        m2_hist = [{"month": f"2024-{(i % 12) + 1:02d}", "m2_yoy": 10.0 + i * 0.1} for i in range(24)]
        # fix months to sortable YYYY-MM
        m2_hist = [{"month": f"2024-{m:02d}" if m <= 12 else f"2025-{m - 12:02d}", "m2_yoy": 8.0 + i}
                   for i, m in enumerate(range(1, 25))]
        cpi_hist = [{"month": h["month"], "cpi_yoy": 5.0} for h in m2_hist]
        mf = yd.indicator_money_fountain(12.0, 5.0, m2_hist=m2_hist, cpi_hist=cpi_hist)
        self.assertEqual(mf["chart"]["kind"], "bars")
        self.assertGreaterEqual(len(mf["chart"]["bars"]), 12)
        self.assertEqual(mf["chart"]["bars"][-1]["tone"], "bull")

        fed = yd.indicator_fed_model(pe=5.0, kbd10=10.0)
        self.assertIn("chart", fed)
        self.assertEqual(fed["zone"], "bull")

    def test_summary_counts(self):
        inds = [
            {"ok": True, "zone": "bull"},
            {"ok": True, "zone": "bull"},
            {"ok": True, "zone": "bear"},
            {"ok": True, "zone": "neutral"},
        ]
        v = yd.summary_verdict(inds)
        self.assertEqual(v["bullish"], 2)
        self.assertEqual(v["total"], 4)
        self.assertIn("смешанный макро-фон", v["title"])
        self.assertNotIn("избирательные", v["title"])
        bear = yd.summary_verdict([
            {"ok": True, "zone": "bear"},
            {"ok": True, "zone": "bear"},
            {"ok": True, "zone": "neutral"},
            {"ok": True, "zone": "bull"},
        ])
        self.assertEqual(
            bear["text"],
            "Режим модели: защитный макро-фон — исторически приоритет ОФЗ и жёсткая фильтрация акций",
        )
        self.assertNotIn("снижайте", bear["text"])

    def test_rusfar_phrase_sign(self):
        from scripts import forts_basis as fb

        self.assertIn("выше", fb._rusfar_compare_phrase(4.5))
        self.assertIn("ниже", fb._rusfar_compare_phrase(-4.5))
        hot = fb.verdict_macro(basis_perp=0.0, implied=20.0, spread=4.5, basis_q=1.0)
        self.assertIn("выше RUSFAR", hot["text"])
        cold = fb.verdict_macro(basis_perp=0.0, implied=5.0, spread=-4.5, basis_q=-1.0)
        self.assertIn("ниже RUSFAR", cold["text"])
        self.assertNotIn("выше RUSFAR", cold["text"])


if __name__ == "__main__":
    unittest.main()
