"""Формулы KST, Money Flow, Diffusion и сетка весов Принга."""
from __future__ import annotations

import unittest

import numpy as np
import pandas as pd

from scripts.pring_steps import bond_net_new_high, ruble_diffusion
from scripts.pring_strategy import (
    DEFAULT_BASKET,
    LOCKED_WEIGHTS,
    backtest_weights,
    build_indicators,
    kst_frame,
    positions_from_score,
    regime_positions,
    splice_yandex,
    weight_grid,
)


class PringFormulaTests(unittest.TestCase):
    def test_kst_uses_pring_weights(self):
        idx = pd.bdate_range("2018-01-01", periods=120)
        close = pd.Series(np.linspace(100, 160, len(idx)), index=idx)
        frame = kst_frame(close)
        roc = lambda n: (close / close.shift(n) - 1.0) * 100.0
        rcma1 = roc(10).rolling(10).mean()
        rcma2 = roc(15).rolling(10).mean()
        rcma3 = roc(20).rolling(10).mean()
        rcma4 = roc(30).rolling(15).mean()
        expected = rcma1 + 2 * rcma2 + 3 * rcma3 + 4 * rcma4
        self.assertTrue(np.allclose(frame["kst"].dropna(), expected.dropna(), equal_nan=True))
        self.assertTrue(frame["signal"].dropna().iloc[-1] == expected.rolling(9).mean().dropna().iloc[-1])

    def test_money_flow_and_diffusion_signs(self):
        idx = pd.bdate_range("2016-01-01", periods=180)
        imoex = pd.Series(np.linspace(1800, 2200, len(idx)), index=idx)
        rate = pd.Series(np.linspace(12, 8, len(idx)), index=idx)
        basket = {}
        for i, ticker in enumerate(DEFAULT_BASKET):
            drift = 1 if i < 12 else -1
            basket[ticker] = pd.Series(100 + drift * np.linspace(0, 30, len(idx)), index=idx)
        frame, warnings = build_indicators(imoex, rate, basket, DEFAULT_BASKET)
        self.assertFalse(warnings)
        last = frame.dropna().iloc[-1]
        self.assertGreater(last["mom_mf"], last["mom_px"])
        self.assertEqual(last["mf_sig"], 1.0)
        self.assertGreater(last["diffusion"], 50)
        self.assertGreater(last["diff_sig"], 0)

    def test_weight_grid_and_position_rule(self):
        grid = weight_grid()
        self.assertTrue(grid)
        for w_kst, w_mf, w_diff in grid:
            self.assertAlmostEqual(w_kst + w_mf + w_diff, 1.0)
            self.assertGreaterEqual(w_kst, 0.30)
            self.assertLessEqual(w_kst, 0.60)
            self.assertGreaterEqual(w_mf, 0.15)
            self.assertLessEqual(w_mf, 0.40)
            self.assertGreaterEqual(w_diff, 0.10)
            self.assertLessEqual(w_diff, 0.40)
        score = pd.Series([0.5, 0.3, 0.0, -0.31, np.nan])
        pos = positions_from_score(score, 0.30)
        self.assertEqual(list(pos.fillna(9)), [1.0, 0.0, 0.0, -1.0, 9.0])

    def test_locked_weights_are_not_reoptimized(self):
        self.assertEqual(LOCKED_WEIGHTS, (0.55, 0.20, 0.25))
        idx = pd.bdate_range("2016-01-01", periods=400)
        imoex = pd.Series(np.linspace(1800, 2200, len(idx)), index=idx)
        rate = pd.Series(np.linspace(12, 8, len(idx)), index=idx)
        basket = {ticker: pd.Series(np.linspace(100, 140, len(idx)), index=idx) for ticker in DEFAULT_BASKET}
        frame, _warnings = build_indicators(imoex, rate, basket, DEFAULT_BASKET)
        result = backtest_weights(frame, 0.30)
        self.assertTrue(result["locked"])
        self.assertEqual(result["selected"]["w_kst"], 0.55)
        self.assertEqual(result["selected"]["w_mf"], 0.20)
        self.assertEqual(result["selected"]["w_diff"], 0.25)
        self.assertEqual(result["top10"], [])

    def test_regime_filter_has_no_short(self):
        score = pd.Series([0.8, 0.5, 0.2, -0.9, np.nan])
        pos = regime_positions(score, 0.5)
        self.assertEqual(list(pos.fillna(9)), [1.0, 0.0, 0.0, 0.0, 9.0])
        self.assertNotIn(-1.0, set(pos.dropna()))

    def test_yandex_splice_has_no_price_jump(self):
        yndx = pd.Series([100.0, 110.0], index=pd.to_datetime(["2024-07-01", "2024-07-02"]))
        ydex = pd.Series([400.0, 440.0], index=pd.to_datetime(["2024-07-24", "2024-07-25"]))
        joined = splice_yandex(yndx, ydex)
        self.assertEqual(list(joined.round(6)), [100.0, 110.0, 110.0, 121.0])

    def test_bond_net_new_high_counts_extremes(self):
        idx = pd.bdate_range("2024-01-01", periods=8)
        up = pd.Series([1, 2, 3, 4, 5, 6, 7, 8], index=idx, dtype=float)
        down = pd.Series([8, 7, 6, 5, 4, 3, 2, 1], index=idx, dtype=float)
        flat = pd.Series([5, 5, 5, 5, 6, 4, 5, 5], index=idx, dtype=float)
        frame = bond_net_new_high({"UP": up, "DOWN": down, "FLAT": flat}, window=4, smooth=2)
        # На последнем баре UP даёт +1, DOWN даёт -1, FLAT внутри окна даёт 0.
        self.assertAlmostEqual(float(frame["bnh"].iloc[-1]), 0.0)
        self.assertAlmostEqual(float(frame["high_share"].iloc[-1]), 100.0 / 3.0)
        self.assertAlmostEqual(float(frame["low_share"].iloc[-1]), 100.0 / 3.0)

    def test_ruble_diffusion_counts_pairs_above_sma(self):
        idx = pd.bdate_range("2024-01-01", periods=6)
        up = pd.Series([1, 2, 3, 4, 5, 6], index=idx, dtype=float)
        down = pd.Series([6, 5, 4, 3, 2, 1], index=idx, dtype=float)
        frame = ruble_diffusion({"CNY/RUB": up, "USD/RUB": down}, sma_n=3, smooth=2)
        # На последнем баре юань выше SMA, доллар ниже, diffusion = 50.
        self.assertAlmostEqual(float(frame["diffusion"].iloc[-1]), 50.0)


if __name__ == "__main__":
    unittest.main()
