"""Index map: distance from the 52-week high."""
from __future__ import annotations

import unittest

from scripts.indices_stocks_scan import (
    HIGH_52W,
    INDEX_MAP,
    build_index_map,
    dist_from_52w_high,
    load_closes,
)


class DistFrom52wHighTests(unittest.TestCase):
    def test_new_high_is_zero_and_drop_is_negative(self):
        vals = [100.0] * (HIGH_52W - 1) + [110.0, 99.0]
        dist = dist_from_52w_high(vals)
        self.assertIsNone(dist[HIGH_52W - 2])
        self.assertAlmostEqual(dist[HIGH_52W - 1], 0.0)
        self.assertAlmostEqual(dist[-1], (99.0 / 110.0 - 1.0) * 100.0)

    def test_window_uses_trailing_closes_only(self):
        vals = [200.0] + [100.0] * HIGH_52W
        dist = dist_from_52w_high(vals)
        self.assertAlmostEqual(dist[-1], 0.0)


class IndexMapPayloadTests(unittest.TestCase):
    def test_map_covers_nine_live_indices_on_imoex_close(self):
        closes = load_closes()
        payload = build_index_map(closes)
        ids = [c["id"] for c in payload["cards"]]
        self.assertEqual(ids, [m["id"] for m in INDEX_MAP])
        self.assertEqual(len(payload["cards"]), 9)
        imoex_as_of = max(closes["IMOEX"])
        self.assertEqual(payload["as_of"], imoex_as_of)
        for card in payload["cards"]:
            self.assertFalse(card.get("error"), card)
            self.assertEqual(card["as_of"], imoex_as_of)
            self.assertIsNotNone(card["last"])
            self.assertIsNotNone(card["dist_52w"])
            self.assertLessEqual(card["dist_52w"], 0.0)
            self.assertIn("от 52-нед. макс.", card["svg"])
            self.assertIn("<svg", card["svg"])


if __name__ == "__main__":
    unittest.main()
