"""Daily MOEX refresh helpers."""
from __future__ import annotations

import csv
import tempfile
import unittest
from pathlib import Path

from scripts.refresh_moex_daily import (
    DISCONTINUED_INDICES,
    INDICES,
    lagging_indices,
    series_start,
    ticker_last_date,
)


class RefreshMoexDailyTests(unittest.TestCase):
    def test_stale_series_starts_from_its_own_last_date(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "candles.csv"
            with path.open("w", encoding="utf-8", newline="") as handle:
                writer = csv.DictWriter(handle, fieldnames=["date", "ticker", "close"])
                writer.writeheader()
                writer.writerow({"date": "2026-11-24", "ticker": "PLTRUBF", "close": "3384.7"})
                writer.writerow({"date": "2026-12-21", "ticker": "GLDRUBF", "close": "9695"})
            self.assertEqual(ticker_last_date(path, "PLTRUBF"), "2026-11-24")
            self.assertEqual(series_start(path, "PLTRUBF", "2026-12-07"), "2026-11-24")
            self.assertEqual(series_start(path, "GLDRUBF", "2026-12-07"), "2026-12-07")

    def test_daily_index_rule_covers_lagging_dashboard_indices(self):
        for name in ("MOEXBC", "MCXSM", "RTSI", "IMOEXCNY", "MCFTR", "MOEXIT", "MOEXRE", "RVI", "RUSFAR"):
            self.assertIn(name, INDICES)
        self.assertIn("MOEXTL", DISCONTINUED_INDICES)

    def test_lagging_indices_flags_a_series_behind_imoex(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "indices.csv"
            with path.open("w", encoding="utf-8", newline="") as handle:
                writer = csv.DictWriter(handle, fieldnames=["date", "index", "close"])
                writer.writeheader()
                writer.writerow({"date": "2026-12-21", "index": "IMOEX", "close": "2127.74"})
                writer.writerow({"date": "2026-12-11", "index": "MOEXBC", "close": "13909"})
            self.assertEqual(ticker_last_date(path, "MOEXBC"), "2026-12-11")
            self.assertEqual(lagging_indices(path, ["IMOEX", "MOEXBC", "MOEXTL"], "IMOEX"), ["MOEXBC:2026-12-11"])


if __name__ == "__main__":
    unittest.main()
