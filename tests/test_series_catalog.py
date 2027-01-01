"""Каталог рядов и модули TimeAlign / SeriesResolver."""

from __future__ import annotations

import json
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class SeriesCatalogTests(unittest.TestCase):
    def test_catalog_build_writes_json(self):
        out = ROOT / "data" / "derived" / "series_catalog.json"
        subprocess.check_call(["python3", "-m", "scripts.build_series_catalog"], cwd=ROOT)
        data = json.loads(out.read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(data.get("series") or []), 30)
        ids = {row["id"] for row in data["series"]}
        self.assertIn("bpi.market", ids)
        self.assertIn("candle.close", ids)
        self.assertIn("macro.curve_spread_10_2", ids)
        self.assertIn("bpi.sector.MOEXFN", ids)
        self.assertIn("tech.kst", ids)

    def test_time_align_and_resolver_sources(self):
        for name in ("time-align.js", "series-resolver.js", "candle-tiers.js", "structure-markup.js", "chart-lab.js"):
            text = (ROOT / name).read_text(encoding="utf-8")
            self.assertNotIn("StockCharts", text)
            self.assertNotIn("TradingView", text)
        ta = (ROOT / "time-align.js").read_text(encoding="utf-8")
        self.assertIn("alignSeries", ta)
        sr = (ROOT / "series-resolver.js").read_text(encoding="utf-8")
        self.assertIn("seriesCatalog", sr)


if __name__ == "__main__":
    unittest.main()