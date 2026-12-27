"""Стадии цикла, веса барометров и продовольственная корзина."""
from __future__ import annotations

import unittest

import pandas as pd

from scripts.pring_cycle import (
    calibrate_cycle,
    cycle_stage,
    equal_weight_index,
    food_model_signal,
    splice_alias,
    stage_series,
)
from scripts.pring_strategy import LOCKED_WEIGHTS


class PringCycleTests(unittest.TestCase):
    def test_eight_stages_cover_bond_stock_commodity_flags(self):
        self.assertEqual(cycle_stage(True, False, False), "I")
        self.assertEqual(cycle_stage(True, True, False), "II")
        self.assertEqual(cycle_stage(True, True, True), "III")
        self.assertEqual(cycle_stage(False, True, True), "IV")
        self.assertEqual(cycle_stage(False, False, True), "V")
        self.assertEqual(cycle_stage(False, False, False), "VI")
        self.assertEqual(cycle_stage(False, True, False), "VII")
        self.assertEqual(cycle_stage(True, False, True), "VIII")
        self.assertIsNone(cycle_stage(None, True, True))

    def test_stage_series_reads_twelve_month_average(self):
        idx = pd.bdate_range("2018-01-01", periods=300)
        bonds = pd.Series(range(300), index=idx, dtype=float) + 100
        stocks = pd.Series(range(300), index=idx, dtype=float) + 100
        commodities = pd.Series(list(range(150, 0, -1)) + list(range(150)), index=idx, dtype=float) + 50
        stages = stage_series(bonds, stocks, commodities, window=20)
        self.assertFalse(stages.empty)
        self.assertIn(stages.iloc[-1], {"I", "II", "III", "IV", "V", "VI", "VII", "VIII"})

    def test_food_proxy_equal_weight_and_late_listing(self):
        idx = pd.bdate_range("2024-01-01", periods=6)
        meat = pd.Series([100, 110, 121, 121, 121, 133.1], index=idx)
        grocery = pd.Series([50, 50, 55, 55, 60.5, 60.5], index=idx)
        fish = pd.Series([None, None, None, 10, 11, 12.1], index=idx)
        proxy = equal_weight_index({"GCHE": meat, "MGNT": grocery, "AQUA": fish})
        self.assertAlmostEqual(float(proxy.iloc[0]), 100.0)
        self.assertGreater(float(proxy.iloc[-1]), 100.0)
        # Рыба входит позже и не переписывает стартовый уровень.
        self.assertEqual(proxy.index[0], idx[0])

    def test_alias_splice_keeps_level(self):
        old = pd.Series([100.0, 110.0], index=pd.to_datetime(["2024-07-01", "2024-07-02"]))
        new = pd.Series([400.0, 440.0], index=pd.to_datetime(["2024-07-03", "2024-07-04"]))
        joined = splice_alias(old, new)
        self.assertAlmostEqual(float(joined.iloc[1]), float(joined.iloc[2]))
        self.assertAlmostEqual(float(joined.iloc[-1] / joined.iloc[-2]), 1.1)

    def test_food_model_needs_market_kst_and_forty_week(self):
        self.assertEqual(food_model_signal(1.2, 0.4, True), "бычий")
        self.assertEqual(food_model_signal(0.2, 0.8, False), "медвежий")
        self.assertEqual(food_model_signal(1.2, 0.4, False), "нейтральный")
        self.assertEqual(food_model_signal(None, 0.4, True), "нет данных")

    def test_rf_weights_do_not_touch_locked_strategy(self):
        idx = pd.bdate_range("2016-01-01", periods=520)
        imoex = pd.Series([1800 + i * 0.8 for i in range(len(idx))], index=idx)
        bonds = pd.Series([100 + i * 0.05 for i in range(len(idx))], index=idx)
        commodities = pd.Series([50 + (i % 40) * 0.2 for i in range(len(idx))], index=idx)
        cash = pd.Series([8.0] * len(idx), index=idx)
        fitted = calibrate_cycle(imoex, bonds, commodities, cash, imoex)
        self.assertEqual(LOCKED_WEIGHTS, (0.55, 0.20, 0.25))
        self.assertEqual(fitted["locked_strategy_weights"]["w_kst"], 0.55)
        stock_w = fitted["stock"]["weights"]
        self.assertAlmostEqual(sum(stock_w.values()), 1.0, places=3)
        self.assertEqual(len(stock_w), 6)
        self.assertEqual(len(fitted["bond"]["weights"]), 4)
        self.assertEqual(len(fitted["inflation"]["weights"]), 4)
        self.assertGreaterEqual(min(stock_w.values()), 0.07)


if __name__ == "__main__":
    unittest.main()
