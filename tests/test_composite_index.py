"""Unit tests for the authorial RF composite macro index."""
from __future__ import annotations

import unittest

from scripts import calc_composite_index as ci


class CompositeIndexTests(unittest.TestCase):
    def test_regime_thresholds(self):
        self.assertEqual(ci.regime_of(65.01), "bull")
        self.assertEqual(ci.regime_of(65.0), "neutral")
        self.assertEqual(ci.regime_of(35.0), "neutral")
        self.assertEqual(ci.regime_of(34.99), "bear")
        self.assertEqual(ci.regime_of(None), "na")

    def test_percentile_uses_only_past_and_present(self):
        values = [float(i) for i in range(50)]
        scores = ci.trailing_percentile(values)
        self.assertIsNone(scores[ci.MIN_OBS - 2])
        self.assertEqual(scores[-1], 100.0)
        inverted = ci.trailing_percentile(values, invert=True)
        self.assertEqual(inverted[-1], 0.0)
        # A later spike must not change an earlier score.
        spiked = values + [1000.0]
        self.assertEqual(ci.trailing_percentile(spiked)[49], scores[49])

    def test_missing_block_renormalizes_weights(self):
        full = ci.weighted_composite(
            {
                "liquidity": 80,
                "valuation": 40,
                "breadth": 40,
                "commodity": 40,
                "sentiment": 40,
            }
        )
        partial = ci.weighted_composite(
            {
                "liquidity": 80,
                "valuation": 40,
                "breadth": 40,
                "commodity": 40,
                "sentiment": None,
            }
        )
        self.assertEqual(full, 52.0)
        self.assertEqual(partial, 53.33)

    def test_monthly_release_is_lagged(self):
        lagged = ci.monthly_to_daily_lagged([("2024-12", 4.5), ("2025-01", 3.0)])
        self.assertEqual(lagged[0][0], "2025-01-01")
        self.assertEqual(lagged[1][0], "2025-02-01")

    def test_sma_and_zone_entry(self):
        values = [50.0] * 19 + [50.0, 70.0]
        sma = ci.sma_series(values, 20)
        self.assertIsNone(sma[18])
        self.assertEqual(sma[19], 50.0)
        entries = ci.zone_entries([60.0, 66.0, 70.0, 64.0, 30.0], above=65, below=35)
        self.assertEqual(entries, [1, 4])

    def test_cached_payload_has_history(self):
        payload = ci.load_json(ci.CACHE)
        self.assertIsNotNone(payload)
        self.assertTrue(payload.get("ok"))
        self.assertGreater(len(payload.get("series") or []), 200)
        self.assertIsNotNone((payload.get("latest") or {}).get("value"))
        self.assertIn(payload["latest"]["regime"], {"bull", "neutral", "bear"})
        self.assertTrue(str((payload.get("coverage") or {}).get("composite_from") or "").startswith("2021"))


if __name__ == "__main__":
    unittest.main()
