"""Калькуляторы облигаций на вкладке агента."""

from __future__ import annotations

import json
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class BondCalculatorsTests(unittest.TestCase):
    def test_wiring_in_build_template(self):
        tpl = (ROOT / "scripts" / "build_dashboard.py").read_text(encoding="utf-8")
        self.assertIn('id="baCalcSuite"', tpl)
        self.assertIn("bond-calculators.js", tpl)

    def test_iis_deduction_toggle_off_by_default(self):
        js = (ROOT / "bond-calculators.js").read_text(encoding="utf-8")
        self.assertIn("baIisDedToggle", js)
        self.assertIn("iisDeduction: false", js)
        self.assertIn("useDeduction: useDed", js)

    def test_net_yield_and_iis_refund(self):
        script = """
        const calc = require('./bond-calculators.js');
        const ytm = calc.netYieldToMaturity({
          face: 1000, pricePct: 95, nkd: 10, couponAnnual: 16, paymentsPerYear: 2,
          days: 365, feePct: 0.05, taxMode: 'ndfl13'
        });
        const iisOff = calc.iis3Projection({
          annualContrib: 400000, yieldPct: 10, years: 5, taxRate: '13', useDeduction: false
        });
        const iisOn = calc.iis3Projection({
          annualContrib: 400000, yieldPct: 10, years: 5, taxRate: '13', useDeduction: true
        });
        console.log(JSON.stringify({
          netY: ytm.netYieldAnnual,
          refund: iisOn.totalRefund,
          wealthOff: iisOff.wealthWithDed,
          wealthOn: iisOn.wealthWithDed
        }));
        """
        raw = subprocess.check_output(["node", "-e", script], cwd=ROOT, text=True)
        out = json.loads(raw)
        self.assertIsNotNone(out["netY"])
        self.assertAlmostEqual(out["refund"], 52000 * 5, delta=1)
        self.assertGreater(out["wealthOn"], out["wealthOff"])

    def test_passive_income(self):
        script = """
        const calc = require('./bond-calculators.js');
        const p = calc.passiveIncomeTarget({
          target: 50000, period: 'month', yieldPct: 14, taxMode: 'ndfl13', avgFace: 1000
        });
        console.log(JSON.stringify({ capital: p.capital, bonds: p.bonds }));
        """
        raw = subprocess.check_output(["node", "-e", script], cwd=ROOT, text=True)
        out = json.loads(raw)
        self.assertGreater(out["capital"], 4_000_000)
        self.assertGreater(out["bonds"], 4000)


if __name__ == "__main__":
    unittest.main()