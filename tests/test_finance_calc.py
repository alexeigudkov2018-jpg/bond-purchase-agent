"""Finance calculators: averaging example, tax harvest, dashboard wiring."""

from __future__ import annotations

import json
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class FinanceCalcTests(unittest.TestCase):
    def test_markup_and_tab(self):
        html = (ROOT / "scripts" / "build_dashboard.py").read_text(encoding="utf-8")
        self.assertIn('data-tab="calc"', html)
        self.assertIn("13. Калькуляторы", html)
        self.assertIn('id="fcBondHost"', html)
        self.assertIn('id="fcStockHost"', html)
        self.assertIn("finance-calc.js", html)
        js = (ROOT / "finance-calc.js").read_text(encoding="utf-8")
        self.assertIn("Боковик (только дивиденды)", js)
        self.assertIn("ЛДВ 3 года", js)
        self.assertIn("Как пользоваться и простой пример в рублях", js)

    def test_sber_average_example(self):
        script = """
        const calc = require('./finance-calc.js');
        const avg = calc.averagePrice(10, 300, 10, 250);
        const up = (avg / 250 - 1) * 100;
        const save = calc.harvestSave(80000, 50000, 0.13);
        const ded = calc.iisDeduction(400000, 0.13);
        console.log(JSON.stringify({avg, up, net: save.net, refund: ded.refund}));
        """
        raw = subprocess.check_output(["node", "-e", script], cwd=ROOT, text=True)
        out = json.loads(raw)
        self.assertAlmostEqual(out["avg"], 275)
        self.assertAlmostEqual(out["up"], 10)
        self.assertAlmostEqual(out["net"], 6450)
        self.assertAlmostEqual(out["refund"], 52000)

    def test_bond_coupons_and_switch_fee(self):
        script = """
        const calc = require('./finance-calc.js');
        const bond = {
          FACEVALUE: 1000, PRICEPCT: 85.94, ACCRUEDINT: 20.89, LOTSIZE: 1,
          COUPONVALUE: 62.33, COUPONPERIOD: 182, MATDATE: '2033-10-12', EFFECTIVEYIELD: 16.57
        };
        const out = calc.bondInvestment(bond, 100000, 'none');
        const sw = calc.switchResult(100000, 14, 'ndfl13', 16, 1);
        console.log(JSON.stringify({qty: out.qty, coupons: out.couponsNet, nkd: out.nkd, re: out.endRe, fee: sw.fee, months: sw.months}));
        """
        raw = subprocess.check_output(["node", "-e", script], cwd=ROOT, text=True)
        out = json.loads(raw)
        self.assertGreater(out["qty"], 100)
        self.assertGreater(out["coupons"], 1000)
        self.assertAlmostEqual(out["nkd"], 20.89)
        self.assertGreater(out["re"], 100000)
        self.assertAlmostEqual(out["fee"], 50)
        self.assertIsNotNone(out["months"])

    def test_dividend_reinvest_beats_cash_dividends_when_price_is_flat(self):
        script = """
        global.DATA = { candles: { bars: { SBER: [{ close: 250 }] } }, stock_div: { items: { SBER: { forecast_dps_rub: 30, div_yield_pct: 12 } } } };
        const calc = require('./finance-calc.js');
        const out = calc.stockInvestment('SBER', 100000, 3, 'ndfl13', 0);
        const side = out.scenarios.find(s => s.id === 'side');
        console.log(JSON.stringify(side));
        """
        raw = subprocess.check_output(["node", "-e", script], cwd=ROOT, text=True)
        side = json.loads(raw)
        self.assertGreater(side["endRe"], side["endNo"])


if __name__ == "__main__":
    unittest.main()
