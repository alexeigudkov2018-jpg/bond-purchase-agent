"""Daily MOEX refresh helpers."""
from __future__ import annotations

import csv
import tempfile
import unittest
from pathlib import Path

from scripts.refresh_moex_daily import series_start, ticker_last_date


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


if __name__ == "__main__":
    unittest.main()
