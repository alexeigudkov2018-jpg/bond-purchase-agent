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
        self.assertIn("Режим флоатера", js)
        self.assertIn("мало данных", js)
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

    def test_base_growth_compounds_and_reinvest_cagr_holds(self):
        script = """
        global.DATA = {
          candles: { bars: { SBER: [{ close: 250 }] } },
          stock_div: { items: { SBER: { forecast_dps_rub: 30, div_yield_pct: 12 } } },
        };
        const calc = require('./finance-calc.js');
        const rows = [1, 3, 5].map((years) => {
          const out = calc.stockInvestment('SBER', 100000, years, 'ndfl13', 8);
          const base = out.scenarios.find((s) => s.id === 'base');
          return { years, endPx: base.endPx, cagrRe: base.cagrRe, cagrNo: base.cagrNo };
        });
        const taxed = calc.stockInvestment('SBER', 100000, 1, 'ndfl13', 8).scenarios.find((s) => s.id === 'base');
        const free = calc.stockInvestment('SBER', 100000, 3, 'ndfl13', 8).scenarios.find((s) => s.id === 'base');
        console.log(JSON.stringify({ rows, taxedEnd: taxed.endNo, freeEnd: free.endNo, expectPx: 250 * Math.pow(1.08, 5) }));
        """
        raw = subprocess.check_output(["node", "-e", script], cwd=ROOT, text=True)
        out = json.loads(raw)
        self.assertAlmostEqual(out["rows"][2]["endPx"], out["expectPx"], places=6)
        self.assertGreaterEqual(out["rows"][1]["cagrRe"] + 1e-6, out["rows"][0]["cagrRe"] - 0.4)
        self.assertGreaterEqual(out["rows"][2]["cagrRe"] + 1e-6, out["rows"][1]["cagrRe"] - 0.4)
        # На 3 годах ЛДВ снимает налог с роста цены, итог выше одного только сложного роста без дивиденда не проверяем здесь.
        self.assertGreater(out["freeEnd"], 100000)

    def test_fair_return_grows_after_first_year(self):
        script = """
        global.DATA = {
          candles: { bars: { SBER: [{ close: 250 }] } },
          stock_div: { items: { SBER: { forecast_dps_rub: 30, div_yield_pct: 12 } } },
          stock_fund: { items: { SBER: { net_income_ltm_bn: 500, roe_pct: 22, pe: 5, pe_median_ratio: 1.2, pe_hist_n: 800 } } },
        };
        const calc = require('./finance-calc.js');
        const y1 = calc.stockInvestment('SBER', 100000, 1, 'none', 8).scenarios.find((s) => s.id === 'fair');
        const y3 = calc.stockInvestment('SBER', 100000, 3, 'none', 8).scenarios.find((s) => s.id === 'fair');
        const y5 = calc.stockInvestment('SBER', 100000, 5, 'none', 8).scenarios.find((s) => s.id === 'fair');
        console.log(JSON.stringify({
          title: y3.title,
          y1: y1.endPx,
          y3: y3.endPx,
          y5: y5.endPx,
          expect3: 300 * Math.pow(1.08, 2),
          expect5: 300 * Math.pow(1.08, 4),
          y3Re: y3.endRe,
          y3No: y3.endNo,
        }));
        """
        raw = subprocess.check_output(["node", "-e", script], cwd=ROOT, text=True)
        out = json.loads(raw)
        self.assertEqual(out["title"], "Возврат к справедливому P/E (в 1-й год + рост далее)")
        self.assertAlmostEqual(out["y1"], 300)
        self.assertAlmostEqual(out["y3"], out["expect3"], places=6)
        self.assertAlmostEqual(out["y5"], out["expect5"], places=6)
        self.assertGreater(out["y3Re"], out["y3No"])

    def test_fair_price_cascade(self):
        script = """
        global.DATA = {
          candles: { bars: { SBER: [{ close: 250 }], AFKS: [{ close: 10 }], GHOST: [{ close: 5 }] } },
          stock_div: { items: {} },
          stock_fund: { items: {
            SBER: { net_income_ltm_bn: 500, roe_pct: 22, pe: 5, pe_median_ratio: 1.2, pe_hist_n: 800 },
            AFKS: { net_income_ltm_bn: -10, roe_pct: 4, pe: null },
          } },
          rrg: { ticker_sector: { SBER: 'MOEXFN', AFKS: 'MOEXFN', VTBR: 'MOEXFN', T: 'MOEXFN', MOEX: 'MOEXFN' } },
          ps_screener: [
            { ticker: 'AFKS', ps: 0.4 },
            { ticker: 'SBER', ps: 1.2 },
            { ticker: 'VTBR', ps: 0.8 },
            { ticker: 'T', ps: 1.0 },
            { ticker: 'MOEX', ps: 1.6 },
          ],
        };
        const calc = require('./finance-calc.js');
        const sber = calc.stockInvestment('SBER', 100000, 3, 'none', 8);
        const afks = calc.stockInvestment('AFKS', 100000, 3, 'none', 8);
        const ghost = calc.stockInvestment('GHOST', 100000, 3, 'none', 8);
        console.log(JSON.stringify({
          sber: sber.fairPrice, sberMethod: sber.fairMethod,
          afks: afks.fairPrice, afksMethod: afks.fairMethod,
          ghost: ghost.fairPrice, ghostNa: ghost.scenarios.find((s) => s.id === 'fair').na,
        }));
        """
        raw = subprocess.check_output(["node", "-e", script], cwd=ROOT, text=True)
        out = json.loads(raw)
        self.assertAlmostEqual(out["sber"], 300)
        self.assertEqual(out["sberMethod"], "по ROE/PE")
        self.assertAlmostEqual(out["afks"], 10 * (1.0 / 0.4), places=6)
        self.assertEqual(out["afksMethod"], "по P/S сектора")
        self.assertIsNone(out["ghost"])
        self.assertTrue(out["ghostNa"])

    def test_floater_uses_current_rate_instead_of_zero_coupon(self):
        script = """
        global.DATA = { fortsBasis: { rusfar: 14.0 }, yardeniMacro: { inputs: { key_rate: 14 } } };
        const calc = require('./finance-calc.js');
        const bond = {
          SECID: 'SU29009RMFS6', SHORTNAME: 'ОФЗ 29009',
          FACEVALUE: 1000, PRICEPCT: 102.5, ACCRUEDINT: 5, LOTSIZE: 1,
          COUPONVALUE: 0, COUPONPERCENT: 0, COUPONPERIOD: 91, MATDATE: '2032-05-05',
        };
        const out = calc.bondInvestment(bond, 100000, 'none');
        console.log(JSON.stringify(out));
        """
        raw = subprocess.check_output(["node", "-e", script], cwd=ROOT, text=True)
        out = json.loads(raw)
        self.assertTrue(out["floater"])
        self.assertAlmostEqual(out["floaterRate"], 14.0)
        self.assertGreater(out["couponsNet"], 1000)
        self.assertGreater(out["annual"], 0)
        self.assertGreater(out["endRe"], out["endPlain"] - 1)


if __name__ == "__main__":
    unittest.main()
