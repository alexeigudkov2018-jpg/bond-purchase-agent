"""Тесты парсера Smart-Lab fundamentals + грейда качества."""
from __future__ import annotations

import unittest
from pathlib import Path

from scripts.fetch_fundamentals import (
    enrich_with_mcap,
    parse_fundamental_table,
    parse_roe_table,
    quality_grade,
)

ROOT = Path(__file__).resolve().parents[1]

SAMPLE_TABLE = """
<table class="trades-table">
<tr><th>№</th><th>Название</th><th>Тикер</th><th></th><th></th>
<th>Капит-я млрд руб</th><th>EV млрд руб</th><th>Выручка</th><th>Чистаяприбыль</th>
<th>ДД ао, %</th><th>ДД ап, %</th><th>ДД/ЧП, %</th><th>P/E</th><th>P/S</th><th>P/B</th>
<th>EV/EBITDA</th><th>Рентаб.EBITDA</th><th>долг/EBITDA</th><th>отчет</th></tr>
<tr><td>1</td><td>Мосбиржа</td><td>MOEX</td><td></td><td></td>
<td>358</td><td>358</td><td>129</td><td>57.7</td><td></td><td></td><td></td><td>6.2</td><td>2.8</td><td>1.6</td>
<td>4.2</td><td>66%</td><td>0.0</td><td>2025-МСФО</td></tr>
<tr><td>2</td><td>X5</td><td>X5</td><td></td><td></td>
<td>540</td><td>769</td><td>4200</td><td>94.8</td><td></td><td></td><td></td><td>6.0</td><td></td><td></td>
<td>2.8</td><td>6.63%</td><td>0.8</td><td>2025-МСФО</td></tr>
</table>
"""

SAMPLE_ROE = """
<table class="trades-table">
<tr><th>№</th><th>Название</th><th>Тикер</th><th></th><th></th><th>ROE, %</th><th>Изм. %, г/г</th></tr>
<tr><td>1</td><td>Мосбиржа</td><td>MOEX</td><td></td><td></td><td>21.4%</td><td>-1%</td></tr>
<tr><td>2</td><td>Sber</td><td>SBER</td><td></td><td></td><td>22.7%</td><td>0%</td></tr>
</table>
"""


class FetchFundamentalsTests(unittest.TestCase):
    def test_parse_fundamental_table(self):
        rows = parse_fundamental_table(SAMPLE_TABLE)
        self.assertIn("MOEX", rows)
        self.assertIn("FIVE", rows)  # X5 → FIVE
        moex = rows["MOEX"]
        self.assertAlmostEqual(moex["net_income_ltm_bn"], 57.7)
        self.assertIsNotNone(moex["ebitda_ltm_bn"])
        self.assertEqual(moex["report_period"], "2025-МСФО")

    def test_parse_roe_table(self):
        roe = parse_roe_table(SAMPLE_ROE)
        self.assertAlmostEqual(roe["MOEX"], 21.4)
        self.assertAlmostEqual(roe["SBER"], 22.7)

    def test_quality_grade_a(self):
        g = quality_grade(pe=6.0, nd_ebitda=0.5, roe=20.0, net_income=50.0)
        self.assertEqual(g["grade"], "A")
        self.assertEqual(g["score"], 3)

    def test_quality_grade_d_loss(self):
        g = quality_grade(pe=-5.0, nd_ebitda=0.2, roe=30.0, net_income=-10.0)
        self.assertEqual(g["grade"], "D")

    def test_quality_grade_d_debt(self):
        g = quality_grade(pe=5.0, nd_ebitda=4.2, roe=20.0, net_income=10.0)
        self.assertEqual(g["grade"], "D")

    def test_enrich_with_mcap_updates_pe(self):
        rows = [
            {
                "ticker": "MOEX",
                "net_income_ltm_bn": 50.0,
                "ebitda_ltm_bn": 80.0,
                "net_debt_bn": 0.0,
                "roe_pct": 22.0,
            }
        ]
        out = enrich_with_mcap(rows, {"MOEX": 300.0})
        self.assertEqual(len(out), 1)
        self.assertAlmostEqual(out[0]["pe"], 6.0)
        self.assertEqual(out[0]["grade"], "A")

    def test_real_csv_present_after_fetch(self):
        path = ROOT / "data" / "fundamentals.csv"
        self.assertTrue(path.exists(), "data/fundamentals.csv must exist for dual-main")
        text = path.read_text(encoding="utf-8")
        self.assertIn("LKOH", text)
        self.assertIn("net_income_ltm_bn", text)


if __name__ == "__main__":
    unittest.main()
