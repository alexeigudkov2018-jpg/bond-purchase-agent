"""Сравнение ЛДВ vs ИИС-3."""

from __future__ import annotations

import json
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class LdvIisCompareTests(unittest.TestCase):
    def test_wiring(self):
        tpl = (ROOT / "scripts" / "build_dashboard.py").read_text(encoding="utf-8")
        self.assertIn("ldv-iis-compare.js", tpl)
        self.assertIn("stCmpDedToggle", (ROOT / "stock-calculators.js").read_text(encoding="utf-8"))
        self.assertIn("baCmpDedToggle", (ROOT / "bond-calculators.js").read_text(encoding="utf-8"))

    def test_demo_profit_5m_4y(self):
        script = """
        const m = require('./ldv-iis-compare.js');
        const off = m.compareLdvIis3({ profit: 5000000, fullYears: 4, annualContrib: 400000, taxRate: '13', useDeduction: false });
        const on = m.compareLdvIis3({ profit: 5000000, fullYears: 4, annualContrib: 400000, taxRate: '13', useDeduction: true });
        console.log(JSON.stringify({ taxA: off.taxA, taxB: off.taxB, refund: on.totalRefund, saveC: on.saveC }));
        """
        raw = subprocess.check_output(["node", "-e", script], cwd=ROOT, text=True)
        out = json.loads(raw)
        self.assertEqual(out["taxA"], 0)
        self.assertEqual(out["taxB"], 0)
        self.assertAlmostEqual(out["refund"], 52000 * 4, delta=1)
        self.assertGreater(out["saveC"], out["taxA"])

    def test_deduction_off_by_default_in_ui(self):
        js = (ROOT / "stock-calculators.js").read_text(encoding="utf-8")
        self.assertIn("cmpDed.checked = false", js)


if __name__ == "__main__":
    unittest.main()