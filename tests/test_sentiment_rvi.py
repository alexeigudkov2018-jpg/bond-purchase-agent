"""Срез RVI для хаба настроения."""
from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class SentimentRviTests(unittest.TestCase):
    def test_build_has_history_and_bb(self):
        from scripts.build_dashboard import build_sentiment_rvi_for_dashboard, load_index_series

        series = load_index_series()
        payload = build_sentiment_rvi_for_dashboard(series)
        self.assertTrue(payload.get("ok"), payload.get("note"))
        hist = payload.get("history") or []
        self.assertGreater(len(hist), 100)
        last = hist[-1]
        self.assertIn("rvi", last)
        self.assertIn("sma20", last)
        self.assertIn("bb_upper", last)
        self.assertIn("bb_lower", last)


if __name__ == "__main__":
    unittest.main()