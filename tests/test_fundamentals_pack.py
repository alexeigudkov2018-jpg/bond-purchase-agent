"""Тесты скоринга DATA.fundamentals."""
from __future__ import annotations

import unittest

from scripts.fundamentals_pack import FUND_CONFIG, _grade_from_score, build_fundamentals_pack


class FundamentalsPackTest(unittest.TestCase):
    def test_bank_skips_nd_ebitda_penalty(self):
        stock_fund = {
            "as_of": "2026-12-30",
            "items": {
                "SBER": {
                    "ticker": "SBER",
                    "name": "Сбербанк",
                    "mcap_bn": 7000.0,
                    "pe": 5.0,
                    "nd_ebitda": 99.0,
                    "ev_ebitda": 4.0,
                    "roe_pct": 22.0,
                    "net_income_ltm_bn": 1500.0,
                    "ebitda_ltm_bn": 2000.0,
                    "net_debt_bn": 5000.0,
                    "pe_median_ratio": 1.0,
                    "pe_hist_n": 400,
                    "pb": 0.9,
                },
                "NLMK": {
                    "ticker": "NLMK",
                    "name": "НЛМК",
                    "mcap_bn": 800.0,
                    "pe": 4.0,
                    "nd_ebitda": 1.2,
                    "ev_ebitda": 3.0,
                    "roe_pct": 18.0,
                    "net_income_ltm_bn": 200.0,
                    "ebitda_ltm_bn": 250.0,
                    "net_debt_bn": 300.0,
                    "pe_median_ratio": 1.0,
                    "pe_hist_n": 400,
                },
            },
        }
        ps_rows = [
            {"ticker": "SBER", "issuer": "Сбербанк", "sales_bn": 5000, "ps": 1.4},
            {"ticker": "NLMK", "issuer": "НЛМК", "sales_bn": 800, "ps": 1.0},
        ]
        pack = build_fundamentals_pack(
            stock_fund=stock_fund,
            stock_div={"items": {}},
            ps_rows=ps_rows,
            ticker_sector={"SBER": "MOEXFN", "NLMK": "MOEXMM"},
            candle_tickers=["SBER", "NLMK"],
            ofz10_pct=17.3,
        )
        sber = pack["items"]["SBER"]
        nlmk = pack["items"]["NLMK"]
        self.assertTrue(sber["is_bank"])
        self.assertIsNotNone(sber["blocks"]["debt"])
        self.assertGreater(sber["blocks"]["debt"], 30.0)
        self.assertFalse(nlmk["is_bank"])
        self.assertIn(sber["grade"], {"A", "B", "C", "D"})
        self.assertGreaterEqual(sber.get("blocks_filled", 0), 1)

    def test_sparse_data_not_perfect_score(self):
        """Два блока из пяти не дают 100 и грейд A."""
        sparse_fund = {
            "as_of": "2026-12-30",
            "items": {
                "ASSB": {
                    "ticker": "ASSB",
                    "name": "Астраханьэнергосбыт",
                    "mcap_bn": 3.0,
                    "pe": None,
                    "nd_ebitda": 0.3,
                    "ev_ebitda": None,
                    "roe_pct": 28.0,
                    "net_income_ltm_bn": 0.1,
                    "ebitda_ltm_bn": 0.2,
                    "net_debt_bn": 0.05,
                },
            },
        }
        pack = build_fundamentals_pack(
            stock_fund=sparse_fund,
            stock_div={"items": {}},
            ps_rows=[],
            ticker_sector={},
            candle_tickers=["ASSB"],
            ofz10_pct=17.0,
        )
        row = pack["items"]["ASSB"]
        self.assertLess(row["total"], 85.0)
        self.assertNotEqual(row["grade"], "A")
        self.assertEqual(row["sector"], "MOEXEU")

    def test_grade_thresholds(self):
        self.assertEqual(_grade_from_score(80), "A")
        self.assertEqual(_grade_from_score(FUND_CONFIG["grade_b"]), "B")
        self.assertEqual(_grade_from_score(40), "D")

    def test_ugld_sector_metals(self):
        pack = build_fundamentals_pack(
            stock_fund={"as_of": "2026-12-30", "items": {"UGLD": {"ticker": "UGLD", "name": "ЮГК", "mcap_bn": 120.0}}},
            stock_div={"items": {}},
            ps_rows=[{"ticker": "UGLD", "sales_bn": 50.0, "ps": 2.4}],
            ticker_sector={},
            candle_tickers=["UGLD"],
            ofz10_pct=17.3,
        )
        row = pack["items"]["UGLD"]
        self.assertEqual(row["sector"], "MOEXMM")
        self.assertEqual(row["sector_label"], "Металлы")

    def test_dcf_flow_attribution_on_pref_mcap(self):
        """Капа преф к плашке источника — FCF/долг для DCF масштабируются."""
        stock_fund = {
            "as_of": "2026-12-30",
            "items": {
                "TRNFP": {
                    "ticker": "TRNFP",
                    "name": "Транснефть",
                    "mcap_bn": 145.7,
                    "mcap_bn_source": 933.0,
                    "net_income_ltm_bn": 292.0,
                    "ebitda_ltm_bn": 590.4,
                    "net_debt_bn": -285.0,
                    "pe": 0.5,
                    "roe_pct": 10.0,
                    "nd_ebitda": -0.48,
                    "ev_ebitda": -0.24,
                    "pe_median_ratio": 1.4,
                    "pe_hist_n": 100,
                }
            },
        }
        ps_rows = [{"ticker": "TRNFP", "sales_bn": 1440.0, "ps": 0.1}]
        pack = build_fundamentals_pack(
            stock_fund=stock_fund,
            stock_div={"items": {}},
            ps_rows=ps_rows,
            ticker_sector={"TRNFP": "MOEXTN"},
            candle_tickers=["TRNFP"],
            ofz10_pct=17.3,
        )
        inp = pack["items"]["TRNFP"]["dcf_inputs"]
        self.assertAlmostEqual(inp["flow_attribution"], 145.7 / 933.0, places=4)
        self.assertLess(inp["fcf_bn"], 50.0)
        self.assertGreater(inp["fcf_bn"], 35.0)
        self.assertGreater(inp["net_debt_bn"], -50.0)


if __name__ == "__main__":
    unittest.main()