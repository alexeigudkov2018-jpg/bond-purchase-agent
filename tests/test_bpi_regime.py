"""BPI regime follows the 50% threshold and the last P&F column."""

from __future__ import annotations

import unittest

from scripts.bullish_percent import REGIME_RU, classify_regime, guide_for
from scripts.indices_stocks_scan import snapshot_verdict


class BpiRegimeTests(unittest.TestCase):
    def test_column_x_zones(self):
        self.assertEqual(classify_regime(signal="buy", column="X", value=71, column_start_box=70, reversed_into=False), "bull_overbought")
        self.assertEqual(classify_regime(signal="buy", column="X", value=50, column_start_box=48, reversed_into=False), "bull_confirmed")
        self.assertEqual(classify_regime(signal="buy", column="X", value=42.1, column_start_box=40, reversed_into=True), "bear_correction")
        self.assertEqual(classify_regime(signal="buy", column="X", value=22, column_start_box=20, reversed_into=True), "bull_alert")

    def test_column_o_zones(self):
        self.assertEqual(classify_regime(signal="sell", column="O", value=74, column_start_box=76, reversed_into=True), "bear_alert")
        self.assertEqual(classify_regime(signal="sell", column="O", value=55, column_start_box=58, reversed_into=False), "bull_correction")
        self.assertEqual(classify_regime(signal="sell", column="O", value=42.1, column_start_box=46, reversed_into=False), "bear_control")
        self.assertEqual(classify_regime(signal="sell", column="O", value=18, column_start_box=22, reversed_into=False), "bear_confirmed")

    def test_bear_control_copy(self):
        self.assertEqual(REGIME_RU["bear_control"], "Медвежий контроль · давление продавцов (<50%)")
        guide = guide_for("bear_control", 42.1)
        self.assertIn("приоритет ОФЗ", guide["bias"])
        self.assertIn("BPI ≥ 60%", guide["bias"])

    def test_snapshot_verdict_uses_dist(self):
        self.assertEqual(
            snapshot_verdict(-16.2, "Не усреднять IMOEX пачками"),
            "Глубокая перепроданность (< -15%) · искать разворот импульса ROC",
        )
        self.assertEqual(
            snapshot_verdict(-8.4, "Не усреднять IMOEX пачками"),
            "Под давлением (-8.4%) · ждать возврата выше MA200",
        )
        self.assertNotIn("пачками", snapshot_verdict(-8.4, "Не усреднять IMOEX пачками"))


if __name__ == "__main__":
    unittest.main()
