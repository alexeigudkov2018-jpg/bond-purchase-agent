"""Unit tests for monthly retail-flow parsers."""
from __future__ import annotations

import unittest

from scripts import retail_flows as rf

MOEX_TITLE = "Частные инвесторы вдвое увеличили вложения в ценные бумаги на Московской бирже в ноябре"
MOEX_BODY = """
Объем инвестиций физических лиц в ценные бумаги на Московской бирже в ноябре 2026 года составил 247,2 млрд рублей.
Лучшую динамику показали долговые бумаги - частные инвесторы в ноябре вложили в облигации на Московской бирже 210,6 млрд рублей.
Приток в акции составил 19,1 млрд рублей, в паевые инвестиционные фонды - 17,6 млрд рублей.
Количество частных инвесторов с брокерскими счетами на Московской бирже по итогам ноября 2026 года составило 43,3 млн.
ими открыто более 83,6 млн счетов.
Доля физлиц в объеме торгов акциями в ноябре составила 67,7%, в объеме торгов облигациями - 12,4%, на срочном рынке - 51,9%.
В ноябре 2026 года в Народный портфель частного инвестора Московской биржи вошли обыкновенные и привилегированные акции Сбербанка (29,8% и 6,7% соответственно), акции ЛУКОЙЛа (15,2%), Газпрома (12,2%), ВТБ (7,3%), Т-Технологий (7,3%), Х5 (5,8%), Яндекса (5,6%), Роснефти (5,1%), Новатэка (5%).
Среди БПИФов в портфеле частного инвестора более 83,1% занимают паи фондов денежного рынка - LQDT (44,3%), SBMM (17,3%), AKMM (17,2%).
Количество индивидуальных инвестиционных счетов (ИИС) по итогам ноября составило 6,5 млн.
"""

CBR_TEXT = """
Ноябрь 2026
В ноябре прирост новых вложений розничных инвесторов в рублевые депозиты уменьшился, составив 82,6 млрд рублей.
купили за месяц рублевых корпоративных облигаций на 186 млрд руб., ОФЗ - на 42,5 млрд рублей.
к чистым покупкам акций (приобрели бумаг на первичном и вторичном рынках на 22,0 млрд руб.).
Розничные инвесторы поддержали рынок, вернувшись к нетто-покупкам (23,4 млрд руб.) после нетто-продаж в октябре (-9,2 млрд руб.).
купили акций на 23,4 млрд руб., в целом с начала года их нетто-
покупки составили 210 млрд руб. (в 2025 г. купили акций на 142 млрд руб.).
НФО за счет собственных средств купили на 12,3 млрд руб. в ноябре.
Основными нетто-продавцами стали СЗКО (-12,8 млрд руб.). Также продавали нефинансовые организации (-9,0 млрд руб.).
"""

NAV_HTML = """
<table class="table table_part table_data">
<tr><td width="33%">17.12.2026</td>
<td width="33%" class="nowrap  rublast">2.158494</td>
<td width="33%" class="nowrap  rublast">1 024 810 929 050.80</td></tr>
<tr><td width="33%">16.12.2026</td>
<td width="33%" class="nowrap  rublast">2.157703</td>
<td width="33%" class="nowrap  rublast">1 009 035 469 270.50</td></tr>
</table>
"""


class RetailFlowTests(unittest.TestCase):
    def test_moex_release_keeps_monthly_flows(self):
        parsed = rf.parse_moex_retail_release(MOEX_TITLE, MOEX_BODY, news_id=106675)
        self.assertTrue(parsed["ok"])
        self.assertEqual(parsed["period"], "ноябрь 2026")
        self.assertAlmostEqual(parsed["invest_bln"], 247.2)
        self.assertAlmostEqual(parsed["bonds_bln"], 210.6)
        self.assertAlmostEqual(parsed["equities_bln"], 19.1)
        self.assertAlmostEqual(parsed["funds_bln"], 17.6)
        self.assertAlmostEqual(parsed["equity_turnover_share"], 67.7)
        names = [row["name"] for row in parsed["stocks"]]
        self.assertEqual(names[:2], ["Сбербанк", "Сбербанк ап"])
        self.assertAlmostEqual(parsed["stocks"][1]["weight"], 6.7)
        self.assertEqual(parsed["bpifs"][0]["ticker"], "LQDT")

    def test_cbr_review_reads_secondary_net_and_ytd(self):
        parsed = rf.parse_cbr_orfr(CBR_TEXT, "Ноябрь 2026")
        self.assertTrue(parsed["ok"])
        self.assertAlmostEqual(parsed["retail_equity_net_bln"], 23.4)
        self.assertAlmostEqual(parsed["retail_equity_prev_bln"], -9.2)
        self.assertAlmostEqual(parsed["retail_equity_ytd_bln"], 210.0)
        self.assertAlmostEqual(parsed["retail_equity_prev_year_bln"], 142.0)
        self.assertAlmostEqual(parsed["szko_equity_bln"], -12.8)
        self.assertAlmostEqual(parsed["retail_ofz_bln"], 42.5)
        self.assertAlmostEqual(parsed["retail_equity_primary_secondary_bln"], 22.0)
        self.assertEqual(parsed["period"], "ноябрь 2026")

    def test_investfunds_nav_and_flow(self):
        rows = rf.parse_investfunds_nav(NAV_HTML)
        self.assertEqual(rows[0]["date"], "2026-12-17")
        self.assertAlmostEqual(rows[0]["nav"], 1024810929050.80)
        flow = rf.estimate_flow(rows[0], rows[1])
        self.assertIsNotNone(flow)
        self.assertGreater(flow, 15_000_000_000)
        self.assertLess(flow, 16_000_000_000)

    def test_rgbi_long_share_uses_raw_columns(self):
        rows = [
            {
                "tradedate": "2026-12-18",
                "is_fiz": 0,
                "open_position_long": 238206,
                "open_position_short": 542963,
            },
            {
                "tradedate": "2026-12-18",
                "is_fiz": 1,
                "open_position_long": 477414,
                "open_position_short": 172657,
            },
        ]
        parsed = rf.parse_rgbi_positions(rows)
        self.assertTrue(parsed["ok"])
        self.assertAlmostEqual(parsed["yur_long_share"], 100.0 * 238206 / (238206 + 542963))
        self.assertAlmostEqual(parsed["fiz_long_share"], 100.0 * 477414 / (477414 + 172657))
        self.assertLess(parsed["yur_long_share"], 40)
        self.assertGreater(parsed["fiz_long_share"], 70)


if __name__ == "__main__":
    unittest.main()
