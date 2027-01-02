"""Калькуляторы по акциям (вкладка 15)."""

from __future__ import annotations

import json
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class StockCalculatorsTests(unittest.TestCase):
    def test_tab_wiring(self):
        tpl = (ROOT / "scripts" / "build_dashboard.py").read_text(encoding="utf-8")
        self.assertIn('id="stCalcSuite"', tpl)
        self.assertIn("stock-calculators.js", tpl)
        self.assertIn("Калькуляторы по акциям", tpl)

    def test_ldv_and_iis_toggle(self):
        js = (ROOT / "stock-calculators.js").read_text(encoding="utf-8")
        self.assertIn("stIisDedToggle", js)
        self.assertIn("iisDeduction: false", js)

    def test_sale_ldv_and_progressive(self):
        script = """
        const calc = require('./stock-calculators.js');
        const sale = calc.stockSaleProfit({
          buyPrice: 100, sellPrice: 200, qty: 10, feePct: 0, holdingYears: 4, taxMode: 'ndfl13', onIisEver: false
        });
        const prog = calc.progressiveTax(3000000);
        const iisOff = calc.iis3Projection({ annualContrib: 400000, yieldPct: 10, years: 5, taxRate: '13', useDeduction: false });
        const iisOn = calc.iis3Projection({ annualContrib: 400000, yieldPct: 10, years: 5, taxRate: '13', useDeduction: true });
        console.log(JSON.stringify({
          ndfl: sale.ndfl,
          ldv: sale.ldvApplied,
          progTax: prog.tax,
          eff: prog.effectivePct,
          wealthOn: iisOn.wealthWithDed,
          wealthOff: iisOff.wealthNoDed
        }));
        """
        raw = subprocess.check_output(["node", "-e", script], cwd=ROOT, text=True)
        out = json.loads(raw)
        self.assertEqual(out["ndfl"], 0)
        self.assertEqual(out["ldv"], 1000)
        self.assertGreater(out["progTax"], 360000)
        self.assertGreater(out["wealthOn"], out["wealthOff"])

    def test_dividends(self):
        script = """
        const calc = require('./stock-calculators.js');
        const d = calc.dividendYieldCalc({ invest: 100000, price: 250, dps: 30, taxMode: 'ndfl13' });
        console.log(JSON.stringify({ net: d.net, y: d.yieldNetPct }));
        """
        raw = subprocess.check_output(["node", "-e", script], cwd=ROOT, text=True)
        out = json.loads(raw)
        self.assertGreater(out["net"], 1000)
        self.assertGreater(out["y"], 10)


if __name__ == "__main__":
    unittest.main()