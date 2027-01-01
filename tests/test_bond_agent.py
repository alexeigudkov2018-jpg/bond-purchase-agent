"""Bond agent: price/yield series from ISS history rows, no network."""

from __future__ import annotations

import json
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class BondAgentTests(unittest.TestCase):
    def test_chart_markup_and_series(self):
        html = (ROOT / "scripts" / "build_dashboard.py").read_text(encoding="utf-8")
        self.assertIn('id="baChart"', html)
        self.assertIn('id="baPrice"', html)
        self.assertIn('id="baYield"', html)
        self.assertIn('id="baCbdShift"', html)
        self.assertIn('id="baScatterPlot"', html)
        self.assertIn('id="baScatterBlock" open', html)
        self.assertIn('id="baBasketOnly"', html)
        self.assertIn('id="baBasketClearSel"', html)
        self.assertIn('id="baTaxMode"', html)
        self.assertIn('id="baBasket"', html)
        self.assertIn('id="baAgentMode"', html)
        self.assertIn("Флоатеры · AAA/AA", html)
        self.assertIn('id="baFloatersAaaPanel"', html)
        self.assertIn('id="baFloaterScenario"', html)
        self.assertIn("Чистая YTM", html)
        self.assertNotIn("Акция интереснее ОФЗ по потенциалу", html)
        js = (ROOT / "bond-agent.js").read_text(encoding="utf-8")
        self.assertIn("paintBondSeries", js)
        self.assertIn("syncBondVisibleRange", js)
        self.assertIn("Купон флоатера", js)
        self.assertIn("bondCbdSeries", js)
        self.assertIn("setVisibleRange", js)
        self.assertIn("YIELDCLOSE", js)
        self.assertIn("totalReturn12m", js)
        self.assertIn("netYtm", js)
        self.assertIn("renderScatterPlot", js)
        self.assertIn("renderBasketPanel", js)
        self.assertIn("ba-sc-pt--on", js)
        self.assertIn("basketOnly", js)
        self.assertIn("BA.loadBoardUniverse = loadBoardUniverse", js)
        bfa = (ROOT / "bond-floaters-aaa.js").read_text(encoding="utf-8")
        self.assertIn("scanFloatersAaa", bfa)
        self.assertIn("baFloatersAaaMode", bfa)
        self.assertNotIn("Акция интереснее ОФЗ по потенциалу", js)
        css = (ROOT / "bond-agent.css").read_text(encoding="utf-8")
        self.assertIn(".ba-row--active", css)
        self.assertIn(".ba-scenario", css)
        self.assertIn(".ba-basket", css)
        self.assertIn(".ba-select-bar", css)
        self.assertIn(".ba-sc-pt--on", css)

    def test_run_tests_via_node(self):
        path = ROOT / "bond-agent.js"
        runner = f"""
const fs = require('fs');
const vm = require('vm');
const sandbox = {{
  console, Math, Date, Number, String, Object, Array, JSON, Map,
  encodeURIComponent, parseInt, isNaN, setTimeout, clearTimeout,
}};
sandbox.window = sandbox;
sandbox.global = sandbox;
sandbox.globalThis = sandbox;
sandbox.document = {{
  readyState: 'loading',
  getElementById: () => null,
  addEventListener: () => {{}},
  querySelectorAll: () => [],
}};
vm.createContext(sandbox);
vm.runInContext(fs.readFileSync({json.dumps(str(path))}, 'utf8'), sandbox);
const summary = sandbox.BondAgent.runTests();
if (!summary || summary.failed) {{
  console.error(JSON.stringify(summary, null, 2));
  process.exit(1);
}}
console.log(JSON.stringify({{ passed: summary.passed, failed: summary.failed, total: summary.total }}));
"""
        proc = subprocess.run(
            ["node", "-e", runner],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr or proc.stdout)
        summary = json.loads(proc.stdout.strip().splitlines()[-1])
        self.assertEqual(summary["failed"], 0)
        self.assertGreaterEqual(summary["passed"], 5)


if __name__ == "__main__":
    unittest.main()
