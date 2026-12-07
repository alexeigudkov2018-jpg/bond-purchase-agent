"""Phase Trail: assets inline + core samples via Node."""

from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import build_dashboard as bd  # noqa: E402


class PhaseTrailTests(unittest.TestCase):
    def test_assets_exist(self):
        self.assertTrue(bd.PHASE_TRAIL_JS.is_file())
        self.assertTrue(bd.PHASE_TRAIL_CSS.is_file())
        js = bd.PHASE_TRAIL_JS.read_text(encoding="utf-8")
        self.assertIn("buildSamples", js)
        self.assertIn("explainState", js)
        self.assertTrue("window.PhaseTrail" in js or "global.PhaseTrail" in js)
        css = bd.PHASE_TRAIL_CSS.read_text(encoding="utf-8")
        self.assertIn("#ptBox", css)
        self.assertIn("#ptChart", css)
        self.assertIn(".pt-verdict", css)

    def test_inline_assets(self):
        css, js = bd._inline_phase_trail_assets()
        self.assertIn("PHASE_TRAIL_CSS_BEGIN", css)
        self.assertIn("#ptBox", css)
        self.assertIn("PHASE_TRAIL_SCRIPT_BEGIN", js)
        self.assertIn("buildSamples", js)
        body = js.split("<script>", 1)[-1].rsplit("</script>", 1)[0]
        self.assertNotIn("</script>", body)

    def test_html_wires_phase_trail(self):
        html = bd.HTML
        self.assertIn("__PHASE_TRAIL_CSS__", html)
        self.assertIn("__PHASE_TRAIL_SCRIPT__", html)
        self.assertIn('id="btnPhaseTrail"', html)
        self.assertIn('id="ptBox"', html)
        self.assertIn('id="ptChart"', html)
        self.assertIn('id="ptVerdict"', html)
        self.assertIn("PhaseTrail.isOn", html)
        self.assertIn("PhaseTrail.render", html)

    def test_run_tests_via_node(self):
        or_path = bd.ONLINE_RECURSION_JS
        pt_path = bd.PHASE_TRAIL_JS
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
vm.runInContext(fs.readFileSync({json.dumps(str(or_path))}, 'utf8'), sandbox);
vm.runInContext(fs.readFileSync({json.dumps(str(pt_path))}, 'utf8'), sandbox);
const summary = sandbox.PhaseTrail.runTests();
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
        self.assertGreaterEqual(summary["pass"], 7)


if __name__ == "__main__":
    unittest.main()
