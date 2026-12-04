"""ISS candle freshness gate — must not treat multi-day-old bars as current."""

from __future__ import annotations

import unittest
from datetime import date, timedelta
from unittest import mock

from scripts.build_dashboard import _bars_fresh, _is_index_series_name, chart_universe


class IssFreshnessTests(unittest.TestCase):
    def test_bars_fresh_requires_today_msk(self):
        today = date(2026, 12, 4)
        rows_today = [{"time": today.isoformat()}] * 80
        rows_old = [{"time": (today - timedelta(days=2)).isoformat()}] * 80
        with mock.patch("scripts.build_dashboard.now_msk") as now:
            now.return_value.date.return_value = today
            self.assertTrue(_bars_fresh(rows_today))
            self.assertFalse(_bars_fresh(rows_old))
            self.assertFalse(_bars_fresh([{"time": today.isoformat()}] * 79))
            self.assertTrue(_bars_fresh([{"date": today.isoformat()}] * 80))

    def test_index_series_names(self):
        self.assertTrue(_is_index_series_name("IMOEX"))
        self.assertTrue(_is_index_series_name("MOEXFN"))
        self.assertFalse(_is_index_series_name("SBER"))

    def test_chart_universe_includes_sector_indices(self):
        names = set(chart_universe())
        self.assertIn("MOEXFN", names)
        self.assertIn("MOEXIT", names)
        self.assertIn("SBER", names)


if __name__ == "__main__":
    unittest.main()
