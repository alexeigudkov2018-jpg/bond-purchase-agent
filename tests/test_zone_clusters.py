"""Zone Clusters: assets + pivot bucketing via Node."""

from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import build_dashboard as bd  # noqa: E402


class ZoneClustersTests(unittest.TestCase):
    def test_assets_exist(self):
        self.assertTrue(bd.ZONE_CLUSTERS_JS.is_file())
        self.assertTrue(bd.ZONE_CLUSTERS_CSS.is_file())
        js = bd.ZONE_CLUSTERS_JS.read_text(encoding="utf-8")
        self.assertIn("computeZoneClusters", js)
        self.assertIn("explainClusters", js)
        css = bd.ZONE_CLUSTERS_CSS.read_text(encoding="utf-8")
        self.assertIn("#zcBox", css)
        self.assertIn(".zc-verdict", css)

    def test_inline_assets(self):
        css, js = bd._inline_zone_clusters_assets()
        self.assertIn("ZONE_CLUSTERS_CSS_BEGIN", css)
        self.assertIn("ZONE_CLUSTERS_SCRIPT_BEGIN", js)
        self.assertIn("computeZoneClusters", js)

    def test_html_wires(self):
        html = bd.HTML
        self.assertIn("__ZONE_CLUSTERS_CSS__", html)
        self.assertIn("__ZONE_CLUSTERS_SCRIPT__", html)
        self.assertIn('id="btnZoneClusters"', html)
        self.assertIn('id="zcBox"', html)
        self.assertLess(html.find('id="volRocBox"'), html.find('id="zcBox"'))
        self.assertIn('id="zcVerdict"', html)
        self.assertIn("ZoneClusters.isOn", html)

    def test_run_tests_via_node(self):
        path = bd.ZONE_CLUSTERS_JS
        runner = f"""
const fs = require('fs');
const vm = require('vm');
const sandbox = {{ console, Math, Date, Number, String, Object, Array, JSON, globalThis: {{}} }};
sandbox.window = sandbox;
sandbox.global = sandbox;
sandbox.document = {{
  readyState: 'complete',
  getElementById: () => null,
  addEventListener: () => {{}},
}};
vm.createContext(sandbox);
vm.runInContext(fs.readFileSync({json.dumps(str(path))}, 'utf8'), sandbox);
const summary = sandbox.ZoneClusters.runTests();
if (!summary || summary.fail) {{
  console.error(JSON.stringify(summary, null, 2));
  process.exit(1);
}}
console.log(JSON.stringify({{ pass: summary.pass, fail: summary.fail, total: summary.total }}));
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
        self.assertEqual(summary["fail"], 0)
        self.assertGreaterEqual(summary["pass"], 4)


if __name__ == "__main__":
    unittest.main()
