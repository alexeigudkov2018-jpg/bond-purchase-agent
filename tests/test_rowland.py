"""Панель Джона Роуленда: кнопка, вкладки R0–R6 и расчёт без опционов."""

from __future__ import annotations

import json
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _bars(n: int = 260, start: float = 100.0, drift: float = 0.15) -> list[dict]:
    rows = []
    price = start
    for i in range(n):
        price = price + drift + ((i % 7) - 3) * 0.05
        stamp = f"2025-{(i // 28) % 12 + 1:02d}-{(i % 28) + 1:02d}"
        # Даты выше условные: движку нужна только упорядоченная метка и OHLC.
        rows.append(
            {
                "time": f"2025-01-{(i % 28) + 1:02d}" if i < 28 else stamp,
                "open": price - 0.2,
                "high": price + 0.8,
                "low": price - 0.7,
                "close": price,
                "volume": 1000 + (i % 9) * 80,
            }
        )
    # Уникальные даты, чтобы недельная агрегация не схлопнула весь ряд.
    for i, row in enumerate(rows):
        day = i + 1
        year = 2024 + day // 365
        rows[i]["time"] = f"{year}-01-01"
    from datetime import date, timedelta

    base = date(2024, 1, 2)
    for i, row in enumerate(rows):
        rows[i]["time"] = (base + timedelta(days=i)).isoformat()
    return rows


class RowlandPanelTests(unittest.TestCase):
    def test_strategy_button_and_assets(self):
        src = (ROOT / "scripts" / "build_dashboard.py").read_text(encoding="utf-8")
        self.assertIn('data-strategy="rowland"', src)
        self.assertIn("Джон Роуленд (John Rowland)", src)
        self.assertIn('data-strategy="gann"', src)
        self.assertIn('data-strategy="wyckoff"', src)
        self.assertIn('id="rowlandPanel"', src)
        self.assertIn("ROWLAND_JS", src)
        js = (ROOT / "rowland.js").read_text(encoding="utf-8")
        for label in ("R0", "R1", "R2", "R3", "R4", "R5", "R6", "Назад к панели стратегий", "СТЕРЕТЬ", "Шаг назад", "rwChartTf"):
            self.assertIn(label, js)
        self.assertIn("syncDrawToolbar", js)
        self.assertNotIn("Covered Call", js)
        self.assertNotIn("Long Calls", js)
        self.assertIn("ohlcCandles", js)
        self.assertGreaterEqual(js.count("candles: ohlcCandles"), 6)

    def test_engine_reads_platform_universe_and_scores(self):
        bars = _bars()
        payload = {
            "candles": {
                "groups": {"equities": {"tickers": ["SBER", "LENT", "HEAD"]}},
                "bars": {"IMOEX": bars, "SBER": bars, "LENT": bars, "HEAD": bars[:20]},
            }
        }
        script = f"""
        const fs = require('fs');
        const vm = require('vm');
        const ctx = {{ console, localStorage: {{ store: {{}}, getItem(k) {{ return this.store[k] || null; }}, setItem(k,v) {{ this.store[k]=String(v); }} }} }};
        ctx.DATA = {json.dumps(payload)};
        ctx.globalThis = ctx;
        vm.createContext(ctx);
        vm.runInContext(fs.readFileSync({json.dumps(str(ROOT / "candle-tiers.js"))}, 'utf8'), ctx);
        vm.runInContext(fs.readFileSync({json.dumps(str(ROOT / "pivots.js"))}, 'utf8'), ctx);
        vm.runInContext(fs.readFileSync({json.dumps(str(ROOT / "rowland.js"))}, 'utf8'), ctx);
        const pack = ctx.Rowland.analyze('SBER');
        const scan = ctx.Rowland.scanUniverse();
        const out = {{
          stocks: ctx.Rowland.allStocks(),
          tierSber: ctx.Rowland.tierOf('SBER'),
          tierLent: ctx.Rowland.tierOf('LENT'),
          ok: pack.ok,
          verdict: pack.verdict,
          rows: pack.rows.map(r => r.name),
          r1: pack.r1.signal,
          r3: pack.r3.signal,
          pivotBar: pack.r6.pivotBar,
          pivots: pack.r6.pivots,
          sourceKey: pack.r6.pivotPack && pack.r6.pivotPack.sourceKey,
          last: pack.bars[pack.bars.length - 1],
          missing: scan.missing,
          scanN: scan.rows.length
        }};
        process.stdout.write(JSON.stringify(out));
        """
        proc = subprocess.run(["node", "-e", script], check=True, capture_output=True, text=True)
        out = json.loads(proc.stdout)
        self.assertEqual(out["stocks"], ["SBER", "LENT", "HEAD"])
        self.assertEqual(out["tierSber"], "1")
        self.assertEqual(out["tierLent"], "2")
        self.assertTrue(out["ok"])
        self.assertIn(out["verdict"], ("LONG", "WAIT", "EXIT"))
        self.assertEqual(
            out["rows"],
            ["Trend Seeker", "Конфлюэнс", "Heikin Ashi (неделя)", "TTM Squeeze", "Phoenix Rising", "ZigZag/Структура"],
        )
        self.assertIn("HEAD", out["missing"])
        self.assertEqual(out["scanN"], 3)
        last = out["last"]
        self.assertNotEqual(out["sourceKey"], last["time"][:7])
        src = out["pivotBar"]
        pivot = (src["high"] + src["low"] + src["close"]) / 3
        self.assertAlmostEqual(out["pivots"]["p"], pivot, places=6)
        self.assertAlmostEqual(out["pivots"]["r1"], 2 * pivot - src["low"], places=6)
        self.assertAlmostEqual(out["pivots"]["s1"], 2 * pivot - src["high"], places=6)
        self.assertAlmostEqual(out["pivots"]["r3"], src["high"] + 2 * (pivot - src["low"]), places=6)
        self.assertAlmostEqual(out["pivots"]["s3"], src["low"] - 2 * (src["high"] - pivot), places=6)


if __name__ == "__main__":
    unittest.main()
