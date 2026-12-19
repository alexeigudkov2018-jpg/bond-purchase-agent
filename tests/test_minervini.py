"""Minervini trend template, VCP, and dashboard wiring."""

from __future__ import annotations

import json
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _trend_bars(n=260, start=100.0, step=0.35):
    bars = []
    price = start
    for i in range(n):
        price += step
        day = i + 1
        month = 1 + (day - 1) // 28
        dom = (day - 1) % 28 + 1
        bars.append({
            "time": f"2026-{month:02d}-{dom:02d}",
            "open": price - 0.2,
            "high": price + 0.6,
            "low": price - 0.5,
            "close": price,
            "volume": 1000,
        })
    return bars


class MinerviniTests(unittest.TestCase):
    def test_dashboard_wires_filter_print_and_post(self):
        src = (ROOT / "scripts" / "build_dashboard.py").read_text(encoding="utf-8")
        self.assertIn('id="btnMinerviniLeaders"', src)
        self.assertIn("Минервини (TT / VCP)", src)
        self.assertIn('id="almanacPrintIssue"', src)
        self.assertIn('id="almanacCopyIssue"', src)
        self.assertIn('id="mhSocialPost"', src)
        self.assertIn('id="almanacSocialPost"', src)

    def test_uptrend_scores_template_and_vcp_needs_contraction(self):
        bars = _trend_bars()
        runner = ROOT / "tests" / "_minervini_runner.js"
        runner.write_text(
            "global.window = global;\n"
            "require('../minervini.js');\n"
            "const bars = " + json.dumps(bars) + ";\n"
            "const row = global.Minervini.analyzeBars(bars);\n"
            "console.log(JSON.stringify({ok: row.ok, score: row.score, vcp: row.vcp, rules: row.rules.map(r => r.ok)}));\n",
            encoding="utf-8",
        )
        try:
            out = subprocess.check_output(["node", str(runner)], cwd=ROOT, text=True)
        finally:
            runner.unlink(missing_ok=True)
        row = json.loads(out)
        self.assertTrue(row["ok"])
        self.assertGreaterEqual(row["score"], 6)
        self.assertFalse(row["vcp"])


if __name__ == "__main__":
    unittest.main()
