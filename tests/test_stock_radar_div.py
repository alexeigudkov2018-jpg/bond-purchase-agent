"""Тесты дивидендного слоя радара акций + soft-fail ISS."""
from __future__ import annotations

import unittest
from datetime import date
from pathlib import Path

from scripts.stock_radar_div import (
    build_stock_radar_div,
    compute_rrg_radar_metrics,
    parse_iss_dividends_payload,
    ticker_sector_map,
    trailing_12m_sum,
    yield_pct,
)

ROOT = Path(__file__).resolve().parents[1]


class StockRadarDivTests(unittest.TestCase):
    def test_parse_soft_fail_on_description_payload(self):
        # Актуальный баг ISS: вместо dividends отдаёт description/boards.
        self.assertIsNone(parse_iss_dividends_payload({"description": {}, "boards": {}}))
        self.assertIsNone(parse_iss_dividends_payload(None))
        self.assertIsNone(parse_iss_dividends_payload("x"))

    def test_parse_empty_dividends_ok(self):
        rows = parse_iss_dividends_payload({"dividends": {"columns": ["value"], "data": []}})
        self.assertEqual(rows, [])

    def test_parse_rows(self):
        payload = {
            "dividends": {
                "columns": ["registryclosedate", "value", "currencyid"],
                "data": [["2025-06-01", 12.5, "RUB"], ["2024-01-01", 99.0, "RUB"]],
            }
        }
        rows = parse_iss_dividends_payload(payload)
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["value"], 12.5)

    def test_trailing_12m_filters_old(self):
        rows = [
            {"registryclosedate": "2026-06-01", "value": 10},
            {"registryclosedate": "2024-01-01", "value": 100},
        ]
        total = trailing_12m_sum(rows, as_of=date(2026, 12, 17))
        self.assertEqual(total, 10.0)

    def test_yield_pct(self):
        self.assertAlmostEqual(yield_pct(30.5, 273.38), 30.5 / 273.38 * 100.0, places=4)
        self.assertIsNone(yield_pct(10, 0))
        self.assertIsNone(yield_pct(None, 100))

    def test_build_uses_forecast_without_live(self):
        pack = build_stock_radar_div(
            ["SBER", "YDEX", "UNKNOWNX"],
            {"SBER": 273.38, "YDEX": 4000.0},
            fetch_live=False,
            as_of=date(2026, 12, 17),
        )
        self.assertIn("SBER", pack["items"])
        sber = pack["items"]["SBER"]
        self.assertGreaterEqual(sber["div_yield_pct"], 8.0)
        self.assertEqual(sber["source"], "forecast")
        ydex = pack["items"]["YDEX"]
        self.assertEqual(ydex["div_yield_pct"], 0.0)

    def test_forecast_file_exists(self):
        path = ROOT / "data" / "reference" / "dividend_forecast.csv"
        self.assertTrue(path.exists())
        text = path.read_text(encoding="utf-8")
        self.assertIn("SBER,", text)

    def test_ticker_sector_map(self):
        mapping = ticker_sector_map(
            {
                "MOEXFN": (("SBER", "SBER", "Сбер"),),
                "MOEXOG": (("SURG", "SURG", "Сургут"),),
                "MOEXCN": (("FIVE", "FIVE", "X5"),),
            }
        )
        self.assertEqual(mapping["SBER"], "MOEXFN")
        self.assertEqual(mapping["X5"], "MOEXCN")
        self.assertEqual(mapping["SNGSP"], "MOEXOG")
        self.assertEqual(mapping["TATNP"], "MOEXOG")

    def test_radar_metrics_soft_fail_without_js(self):
        missing = ROOT / "no-such-rrg-agent.js"
        pack = compute_rrg_radar_metrics({"sectors": []}, missing)
        self.assertEqual(pack["sector_phases"], {})
        self.assertEqual(pack["sctr"]["tickers"], {})


if __name__ == "__main__":
    unittest.main()
