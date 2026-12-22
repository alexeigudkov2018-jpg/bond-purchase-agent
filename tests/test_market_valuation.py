"""Market valuation: EPS TTM, P/E quantiles, outlier filter."""
from __future__ import annotations

import unittest
from datetime import date

import pandas as pd

from scripts.market_valuation import (
    SPX_BANDS,
    adjust_splits,
    align_eps,
    build_eps_events,
    diagram_points,
    pe_quantiles,
    ttm_from_quarters,
)


class EpsReconstructionTests(unittest.TestCase):
    def test_zero_quarter_is_treated_as_gap(self):
        points = diagram_points(
            {
                "categories": ["2024Q1", "2024Q2", "LTM"],
                "data": [{"y": 10.0}, {"y": 0}, {"y": 40.0}],
            }
        )
        self.assertEqual(points, [("2024Q1", 10.0)])

    def test_ttm_sums_four_consecutive_quarters(self):
        quarters = [
            ("2024Q1", 10.0),
            ("2024Q2", 11.0),
            ("2024Q3", 12.0),
            ("2024Q4", 13.0),
            ("2025Q1", 14.0),
        ]
        ttm = ttm_from_quarters(quarters)
        self.assertEqual(ttm[0], ("2024Q4", 46.0))
        self.assertEqual(ttm[1], ("2025Q1", 50.0))

    def test_ttm_skips_broken_window(self):
        quarters = [("2024Q1", 10.0), ("2024Q2", 11.0), ("2024Q4", 13.0), ("2025Q1", 14.0)]
        self.assertEqual(ttm_from_quarters(quarters), [])

    def test_report_date_is_used_when_known(self):
        events = build_eps_events(
            annual=[("2024", 40.0)],
            quarters=[],
            report_dates={"2024": date(2025, 3, 2)},
        )
        self.assertEqual(str(events.iloc[0]["date"].date()), "2025-03-02")
        self.assertAlmostEqual(float(events.iloc[0]["eps"]), 40.0)


class QuantileTests(unittest.TestCase):
    def test_outliers_are_excluded_from_quantiles(self):
        pe = pd.Series([5.0] * 10 + [6.0] * 10 + [7.0] * 10 + [-2.0, 0.0, 140.0])
        q = pe_quantiles(pe)
        self.assertGreater(q["undervalued"], 0)
        self.assertLessEqual(q["overvalued"], 100)
        self.assertAlmostEqual(q["fair"], 6.0)
        self.assertEqual(q["n"], 30)

    def test_split_jump_is_scaled_to_current_share(self):
        prices = pd.DataFrame(
            {
                "date": pd.to_datetime(["2024-07-12", "2024-07-15", "2024-07-16"]),
                "close": [0.02, 100.0, 101.0],
            }
        )
        adjusted = adjust_splits(prices)
        self.assertAlmostEqual(float(adjusted.iloc[0]["close"]), 100.0)
        self.assertAlmostEqual(float(adjusted.iloc[-1]["close"]), 101.0)

    def test_us_bands_use_fixed_pe_20_15_10(self):
        eps = 200.0
        self.assertEqual(SPX_BANDS["overvalued"], 20.0)
        self.assertEqual(SPX_BANDS["fair"], 15.0)
        self.assertEqual(SPX_BANDS["undervalued"], 10.0)
        self.assertAlmostEqual(eps * SPX_BANDS["overvalued"], 4000.0)
        self.assertAlmostEqual(eps * SPX_BANDS["fair"], 3000.0)
        self.assertAlmostEqual(eps * SPX_BANDS["undervalued"], 2000.0)

    def test_eps_is_forward_filled_only_after_publication(self):
        prices = pd.DataFrame(
            {
                "date": pd.to_datetime(["2025-03-01", "2025-03-03", "2025-03-04"]),
                "close": [100.0, 101.0, 102.0],
            }
        )
        events = pd.DataFrame({"date": pd.to_datetime(["2025-03-03"]), "eps": [10.0]})
        aligned = align_eps(prices, events)
        self.assertTrue(pd.isna(aligned.iloc[0]))
        self.assertAlmostEqual(float(aligned.iloc[1]), 10.0)
        self.assertAlmostEqual(float(aligned.iloc[2]), 10.0)


if __name__ == "__main__":
    unittest.main()
