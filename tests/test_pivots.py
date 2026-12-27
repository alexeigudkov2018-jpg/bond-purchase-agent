"""Пивоты Standard, Fibonacci и DeMark: формулы и правило предыдущего месяца."""

from __future__ import annotations

import json
import subprocess
import unittest
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _bars() -> list[dict]:
    rows = []
    start = date(2026, 10, 1)
    price = 100.0
    for i in range(80):
        day = start + timedelta(days=i)
        price += 0.2
        rows.append(
            {
                "time": day.isoformat(),
                "open": price - 0.4,
                "high": price + 1.0,
                "low": price - 1.2,
                "close": price,
                "volume": 1000,
            }
        )
    return rows


class PivotTests(unittest.TestCase):
    def test_buttons_and_formulas(self):
        src = (ROOT / "scripts" / "build_dashboard.py").read_text(encoding="utf-8")
        self.assertIn('id="btnFibPivots"', src)
        self.assertIn('id="btnDemarkPivots"', src)
        self.assertIn("Fibonacci Pivot Points", src)
        self.assertIn("DeMark Pivot Points", src)
        bars = _bars()
        payload = {"candles": {"bars": {"IMOEX": bars}, "groups": {"equities": {"tickers": ["SBER"]}}}}
        script = f"""
        const fs = require('fs');
        const vm = require('vm');
        const ctx = {{ console, localStorage: {{ store: {{}}, getItem() {{ return null; }}, setItem() {{}} }} }};
        ctx.DATA = {json.dumps(payload)};
        ctx.globalThis = ctx;
        vm.createContext(ctx);
        vm.runInContext(fs.readFileSync({json.dumps(str(ROOT / "pivots.js"))}, 'utf8'), ctx);
        const std = ctx.Pivots.compute('IMOEX', {{ tf: 'D1', period: 'month', method: 'standard' }});
        const fib = ctx.Pivots.compute('IMOEX', {{ tf: 'D1', period: 'month', method: 'fib' }});
        const dem = ctx.Pivots.compute('IMOEX', {{ tf: 'D1', period: 'month', method: 'demark' }});
        const week = ctx.Pivots.compute('IMOEX', {{ tf: 'W1', method: 'standard' }});
        process.stdout.write(JSON.stringify({{
          std, fib, dem,
          weekPeriod: week.period,
          weekOk: week.ok,
          weekError: week.error || '',
          d1: ctx.Pivots.defaultPeriod('D1'),
          w1: ctx.Pivots.defaultPeriod('W1')
        }}));
        """
        proc = subprocess.run(["node", "-e", script], check=True, capture_output=True, text=True)
        out = json.loads(proc.stdout)
        self.assertEqual(out["d1"], "month")
        self.assertEqual(out["w1"], "year")
        self.assertTrue(out["std"]["ok"])
        self.assertEqual(out["std"]["sourceKey"], "2026-11")
        src = out["std"]["source"]
        p = (src["high"] + src["low"] + src["close"]) / 3
        self.assertAlmostEqual(out["std"]["levels"]["p"], p, places=6)
        self.assertAlmostEqual(out["fib"]["levels"]["r1"], p + 0.382 * (src["high"] - src["low"]), places=6)
        self.assertAlmostEqual(out["fib"]["levels"]["s2"], p - 0.618 * (src["high"] - src["low"]), places=6)
        x = (2 * src["high"] + src["low"] + src["close"]) if src["close"] > src["open"] else (
            src["high"] + 2 * src["low"] + src["close"] if src["close"] < src["open"] else src["high"] + src["low"] + 2 * src["close"]
        )
        self.assertAlmostEqual(out["dem"]["levels"]["x"], x, places=6)
        self.assertAlmostEqual(out["dem"]["levels"]["p"], x / 4, places=6)
        self.assertEqual(out["weekPeriod"], "year")
        self.assertFalse(out["weekOk"])
        self.assertIn("предыдущего", out["weekError"])


if __name__ == "__main__":
    unittest.main()
