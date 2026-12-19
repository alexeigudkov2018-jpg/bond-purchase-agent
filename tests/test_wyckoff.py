"""Wyckoff range, Spring/UTAD markers, and dashboard wiring."""

from __future__ import annotations

import json
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _bars_range():
    bars = []
    for i in range(60):
        base = 100 + (i % 6)
        bars.append({
            "time": f"2026-01-{(i % 28) + 1:02d}" if i < 28 else f"2026-02-{(i - 28) % 28 + 1:02d}",
            "open": base,
            "high": base + 1.2,
            "low": base - 1.1,
            "close": base + 0.3,
            "volume": 1000,
        })
    # Unique ISO dates so markers stay ordered.
    for i, bar in enumerate(bars):
        month = 1 + i // 28
        day = i % 28 + 1
        bar["time"] = f"2026-{month:02d}-{day:02d}"
    return bars


class WyckoffTests(unittest.TestCase):
    def test_dashboard_wires_strategy_and_fx_notes(self):
        src = (ROOT / "scripts" / "build_dashboard.py").read_text(encoding="utf-8")
        home = (ROOT / "macro-home.js").read_text(encoding="utf-8")
        self.assertIn('data-strategy="wyckoff"', src)
        self.assertIn("Стратегия Вайкоффа", src)
        self.assertIn('id="btnWyckoff"', src)
        self.assertIn('id="wyckoffVolBox"', src)
        self.assertIn("Wyckoff.apply", src)
        self.assertIn("Давление на ЦБ · Плюс экспортёрам", home)
        self.assertIn("Поддержка ЦБ и ОФЗ · Минус экспортёрам", home)

    def test_spring_and_utad_on_synthetic_range(self):
        bars = _bars_range()
        bars[-3] = {
            "time": bars[-3]["time"],
            "open": 100.2,
            "high": 101.0,
            "low": 96.4,
            "close": 100.4,
            "volume": 2600,
        }
        bars[-1] = {
            "time": bars[-1]["time"],
            "open": 104.8,
            "high": 108.6,
            "low": 104.2,
            "close": 103.4,
            "volume": 2400,
        }
        runner = ROOT / "tests" / "_wyckoff_runner.js"
        runner.write_text(
            "global.window = global;\n"
            "require('../wyckoff.js');\n"
            "const bars = " + json.dumps(bars) + ";\n"
            "const pack = global.Wyckoff.analyze(bars);\n"
            "const plan = global.Wyckoff.tradePlan(bars);\n"
            "console.log(JSON.stringify({phase: pack.phase, kinds: pack.events.map(e => e.kind), "
            "support: pack.range && pack.range.support, resistance: pack.range && pack.range.resistance, "
            "stop: plan && plan.stop, t1: plan && plan.t1, t2: plan && plan.t2}));\n",
            encoding="utf-8",
        )
        try:
            out = subprocess.check_output(["node", str(runner)], cwd=ROOT, text=True)
        finally:
            runner.unlink(missing_ok=True)
        pack = json.loads(out)
        self.assertIn(pack["phase"], ("accumulation", "distribution", "markup", "markdown"))
        self.assertIn("SPRING", pack["kinds"])
        self.assertIn("UTAD", pack["kinds"])
        self.assertLess(pack["stop"], pack["support"])
        self.assertGreater(pack["t2"], pack["t1"])


if __name__ == "__main__":
    unittest.main()
