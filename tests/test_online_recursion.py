"""Online Recursion: assets inline + core math via Node."""

from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import build_dashboard as bd  # noqa: E402


class OnlineRecursionTests(unittest.TestCase):
    def test_online_recursion_assets_exist(self):
        self.assertTrue(bd.ONLINE_RECURSION_JS.is_file())
        self.assertTrue(bd.ONLINE_RECURSION_CSS.is_file())
        js = bd.ONLINE_RECURSION_JS.read_text(encoding="utf-8")
        self.assertIn("computeOnlineRecursion", js)
        self.assertTrue(
            "window.OnlineRecursion" in js or "global.OnlineRecursion" in js
        )
        css = bd.ONLINE_RECURSION_CSS.read_text(encoding="utf-8")
        self.assertIn("#orBox", css)
        self.assertIn("#orChart", css)

    def test_inline_online_recursion_assets(self):
        css, js = bd._inline_online_recursion_assets()
        self.assertIn("ONLINE_RECURSION_CSS_BEGIN", css)
        self.assertIn("#orBox", css)
        self.assertIn("ONLINE_RECURSION_SCRIPT_BEGIN", js)
        self.assertIn("computeOnlineRecursion", js)
        body = js.split("<script>", 1)[-1].rsplit("</script>", 1)[0]
        self.assertNotIn("</script>", body)

    def test_html_template_wires_online_recursion(self):
        html = bd.HTML
        self.assertIn("__ONLINE_RECURSION_CSS__", html)
        self.assertIn("__ONLINE_RECURSION_SCRIPT__", html)
        self.assertIn('id="btnOnlineRecursion"', html)
        self.assertIn('id="orBox"', html)
        self.assertIn('id="orChart"', html)
        self.assertIn("OnlineRecursion.isOn", html)
        self.assertIn("OnlineRecursion.render", html)
        self.assertIn("OnlineRecursion.resizePane", html)

    def test_run_tests_via_node(self):
        js_path = bd.ONLINE_RECURSION_JS
        runner = f"""
const fs = require('fs');
const vm = require('vm');
const code = fs.readFileSync({json.dumps(str(js_path))}, 'utf8');
const sandbox = {{ console, Math, Date, Number, String, Object, Array, JSON, globalThis: {{}} }};
sandbox.window = sandbox;
sandbox.global = sandbox;
sandbox.document = {{
  readyState: 'complete',
  getElementById: () => null,
  addEventListener: () => {{}},
}};
vm.createContext(sandbox);
vm.runInContext(code, sandbox);
const summary = sandbox.OnlineRecursion.runTests();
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
        self.assertGreaterEqual(summary["pass"], 8)


if __name__ == "__main__":
    unittest.main()
