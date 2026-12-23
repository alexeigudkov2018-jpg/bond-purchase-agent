"""Панель стратегии Принга живёт на вкладке индексов, без новой вкладки."""
from __future__ import annotations

import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class PringDashboardTests(unittest.TestCase):
    def test_payload_matches_imoex_close(self):
        payload = json.loads((ROOT / "data" / "derived" / "pring_strategy.json").read_text(encoding="utf-8"))
        self.assertEqual(payload["as_of"], payload["latest"]["as_of"])
        self.assertIn(payload["latest"]["signal"], {"LONG", "SHORT", "NEUTRAL"})
        weights = payload["weights"]
        self.assertAlmostEqual(weights["w_kst"] + weights["w_mf"] + weights["w_diff"], 1.0)
        self.assertEqual(payload["rate"]["id"], "ruonia")
        self.assertGreaterEqual(len(payload["backtest"]["top10"]), 10)
        self.assertIn("2022", payload["disclaimer"])

    def test_panel_stays_on_indices_tab(self):
        js = (ROOT / "indices-stocks.js").read_text(encoding="utf-8")
        pring = (ROOT / "pring-strategy.js").read_text(encoding="utf-8")
        html = (ROOT / "scripts" / "build_dashboard.py").read_text(encoding="utf-8")
        self.assertIn("Стратегия Мартина Принга", js)
        self.assertIn("isPringPanel", js)
        self.assertIn("Описание стратегии", pring)
        self.assertIn("pringRefresh", pring)
        self.assertIn('chart("IMOEX"', pring)
        self.assertLess(pring.find('chart("IMOEX"'), pring.find('chart("KST"'))
        self.assertIn('data-tab="indices"', html)
        self.assertNotIn('data-tab="pring"', html)
        workflow = (ROOT / ".github" / "workflows" / "update-dashboard.yml").read_text(encoding="utf-8")
        self.assertIn("scripts.pring_strategy --dashboard", workflow)


if __name__ == "__main__":
    unittest.main()
