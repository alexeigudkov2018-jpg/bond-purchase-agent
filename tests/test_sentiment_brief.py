"""Автопояснения хаба настроения."""
from __future__ import annotations

import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class SentimentBriefTests(unittest.TestCase):
    def test_build_from_live_fixtures(self):
        from scripts.build_dashboard import (
            build_bullish_percent_for_dashboard,
            build_futoi_sentiment_for_dashboard,
            build_sentiment_ad_for_dashboard,
            build_sentiment_brief_for_dashboard,
            build_sentiment_pcr_for_dashboard,
            build_sentiment_rvi_for_dashboard,
            load_index_series,
        )

        series = load_index_series()
        bp = build_bullish_percent_for_dashboard()
        fut = build_futoi_sentiment_for_dashboard()
        rvi = build_sentiment_rvi_for_dashboard(series)
        ad = build_sentiment_ad_for_dashboard(series)
        pcr = build_sentiment_pcr_for_dashboard()
        brief = build_sentiment_brief_for_dashboard(bp, fut, rvi, ad, pcr)
        self.assertTrue(brief.get("ok"))
        panels = brief.get("panels") or {}
        for key in ("breadth", "position", "fear", "pcr"):
            self.assertIn(key, panels)
            self.assertGreaterEqual(len(panels[key].get("bullets") or []), 1)
        comp = brief.get("composite") or {}
        self.assertTrue(comp.get("title"))
        self.assertTrue(comp.get("summary"))

    def test_rvi_detects_sma_cross_bullet(self):
        from scripts.sentiment_brief import build_sentiment_brief

        hist = []
        for i in range(30):
            hist.append(
                {
                    "date": f"2026-01-{i+1:02d}",
                    "imoex": 2500 + i,
                    "rvi": 28.0 if i < 28 else 24.0,
                    "sma20": 27.0,
                    "bb_upper": 35,
                    "bb_lower": 20,
                }
            )
        hist[-2]["rvi"] = 28.5
        hist[-1]["rvi"] = 25.0
        brief = build_sentiment_brief(
            bullish_percent={"market": {"bpi": 31}},
            futoi={"ok": True, "aaii": {"value": 55, "zone": {"id": "neutral"}}, "naaim": {"value": 20, "zone": {"id": "low"}}},
            rvi_pack={"ok": True, "history": hist, "zone": "neutral"},
        )
        fear = (brief.get("panels") or {}).get("fear") or {}
        texts = " ".join(b["text"] for b in fear.get("bullets") or [])
        self.assertIn("SMA", texts)


if __name__ == "__main__":
    unittest.main()