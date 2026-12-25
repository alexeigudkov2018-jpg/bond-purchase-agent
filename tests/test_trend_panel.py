"""Trend panel payload and dashboard wiring."""

from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class TrendPanelTests(unittest.TestCase):
    def test_dashboard_wires_button_and_host(self):
        src = (ROOT / "scripts" / "build_dashboard.py").read_text(encoding="utf-8")
        self.assertIn('id="mhTrendPanelBtn"', src)
        self.assertIn('id="trendPanelHost"', src)
        self.assertIn("__TREND_PANEL_CSS__", src)
        self.assertIn("__TREND_PANEL_SCRIPT__", src)
        self.assertIn("trendPanel", src)

    def test_payload_has_six_regime_series(self):
        from scripts.build_dashboard import build_trend_panel_for_dashboard

        pack = build_trend_panel_for_dashboard()
        self.assertTrue(pack.get("ok"), pack.get("note"))
        codes = [card["code"] for card in pack["cards"]]
        self.assertEqual(
            codes,
            ["IMOEX", "MCFTR", "RGBI", "RUGBITR10Y", "KBD10Y", "MOEXFN"],
        )
        for card in pack["cards"]:
            self.assertGreaterEqual(len(card["d"]), 200, card["code"])
            self.assertEqual(len(card["d"]), len(card["v"]), card["code"])
            self.assertEqual(len(card["d"]), len(card["s"]), card["code"])
            self.assertIsNotNone(card["last"], card["code"])
            self.assertIn(card["side"], {"above", "below", "flat"}, card["code"])
            self.assertTrue(any(v is not None for v in card["s"]), card["code"])


if __name__ == "__main__":
    unittest.main()
