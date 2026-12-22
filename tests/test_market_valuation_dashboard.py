"""Dashboard wiring for the IMOEX market valuation chart."""
from __future__ import annotations

import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class MarketValuationDashboardTests(unittest.TestCase):
    def test_payload_matches_imoex_close(self):
        payload = json.loads((ROOT / "data" / "derived" / "market_valuation.json").read_text(encoding="utf-8"))
        self.assertEqual(payload["ticker"], "IMOEX")
        self.assertEqual(payload["as_of"], payload["dates"][-1])
        self.assertAlmostEqual(payload["price"], payload["close"][-1], places=2)
        self.assertLess(payload["quantiles"]["undervalued"], payload["quantiles"]["fair"])
        self.assertLess(payload["quantiles"]["fair"], payload["quantiles"]["overvalued"])
        self.assertEqual(len(payload["dates"]), len(payload["close"]))
        self.assertIn("10/15/20", payload["note"])
        inputs = json.loads((ROOT / "data" / "derived" / "market_valuation_inputs.json").read_text(encoding="utf-8"))
        self.assertIn("SBERP", inputs["eps"])
        self.assertIn("SBER", inputs["prices"])
        self.assertGreaterEqual(len(inputs["weights"]), 40)

    def test_tab_keeps_chart_inside_indices(self):
        js = (ROOT / "indices-stocks.js").read_text(encoding="utf-8")
        html = (ROOT / "scripts" / "build_dashboard.py").read_text(encoding="utf-8")
        self.assertIn("Оценка рынка · IMOEX", js)
        self.assertIn("isValuationPanel", js)
        self.assertIn("valuationSvg", js)
        self.assertIn('data-tab="indices"', html)
        self.assertNotIn('data-tab="valuation"', html)
        workflow = (ROOT / ".github" / "workflows" / "update-dashboard.yml").read_text(encoding="utf-8")
        self.assertIn("scripts.market_valuation --dashboard", workflow)


if __name__ == "__main__":
    unittest.main()
