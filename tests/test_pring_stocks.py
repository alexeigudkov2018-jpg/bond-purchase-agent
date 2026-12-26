"""Панель Принга по акции остаётся на вкладке индексов и держит скользящие."""
from __future__ import annotations

import json
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class PringStocksPanelTests(unittest.TestCase):
    def test_panel_stays_on_indices_tab(self):
        js = (ROOT / "pring-stocks.js").read_text(encoding="utf-8")
        host = (ROOT / "indices-stocks.js").read_text(encoding="utf-8")
        build = (ROOT / "scripts" / "build_dashboard.py").read_text(encoding="utf-8")
        self.assertIn("PringStocks", js)
        self.assertIn("SMA 50", js)
        self.assertIn("SMA 200", js)
        self.assertIn("EMA 10", js)
        self.assertIn("EMA 65", js)
        self.assertIn("Special K", js)
        self.assertIn("Осциллятор объёма Принга", js)
        self.assertIn("СОГЛАСИЕ БУМАГИ", js)
        self.assertIn("СЛАБОСТЬ", js)
        self.assertIn("ЖДАТЬ", js)
        self.assertNotIn("ПОКУПАЙ", js)
        self.assertNotIn("ШОРТ", js)
        self.assertIn("isPringStockOpen", host)
        self.assertIn("Принг и KST · акции", host)
        self.assertIn("pring-stocks.js", build)
        self.assertNotIn('data-tab="pring-stocks"', build)

    def test_sber_reading_uses_history_and_moving_averages(self):
        html = (ROOT / "dashboard.html").read_text(encoding="utf-8")
        start = html.find('{"kpi"')
        payload, _ = json.JSONDecoder().raw_decode(html[start:])
        slim = {
            "candles": {
                "history": {
                    key: payload["candles"]["history"].get(key)
                    for key in ("SBER", "IMOEX", "MOEXFN")
                },
                "bars": {"SBER": payload["candles"]["bars"].get("SBER")},
                "groups": {"equities": {"tickers": ["SBER"]}},
            },
            "indicesStocks": {
                "as_of": payload["indicesStocks"]["as_of"],
                "pring": {"latest": payload["indicesStocks"]["pring"]["latest"]},
            },
        }
        node = r"""
const fs = require("fs");
const vm = require("vm");
const data = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
const src = fs.readFileSync("pring-stocks.js", "utf8");
const ctx = { DATA: data, window: {}, console };
ctx.window = ctx;
vm.createContext(ctx);
vm.runInContext(src, ctx);
const pack = ctx.PringStocks.analyze("SBER");
if (!pack || pack.error) {
  console.error(JSON.stringify(pack));
  process.exit(2);
}
const last = pack.last;
const need = ["sma50", "sma200", "short", "shortSig", "ema10", "ema65", "vo", "spk"];
for (const key of need) {
  if (last[key] == null) {
    console.error("missing " + key);
    process.exit(3);
  }
}
if (!(last.sma50 > last.px)) {
  console.error("SBER expected below SMA50 on this slice");
  process.exit(4);
}
console.log(JSON.stringify({ verdict: pack.verdict, px: last.px, sma50: last.sma50, ema65: last.ema65, vo: last.vo, signal: pack.gate.signal }));
"""
        fixture = ROOT / "tests" / "_pring_stocks_fixture.json"
        runner = ROOT / "tests" / "_pring_stocks_runner.js"
        try:
            fixture.write_text(json.dumps(slim), encoding="utf-8")
            runner.write_text(node, encoding="utf-8")
            proc = subprocess.run(
                ["node", str(runner), str(fixture)],
                cwd=ROOT,
                check=False,
                capture_output=True,
                text=True,
            )
        finally:
            if fixture.exists():
                fixture.unlink()
            if runner.exists():
                runner.unlink()
        self.assertEqual(proc.returncode, 0, proc.stderr or proc.stdout)
        reading = json.loads(proc.stdout.strip().splitlines()[-1])
        self.assertEqual(reading["signal"], "ЗАЩИТА: ОФЗ")
        self.assertIn(reading["verdict"], {"СЛАБОСТЬ", "ЖДАТЬ", "СОГЛАСИЕ БУМАГИ"})
        self.assertIsNotNone(reading["sma50"])
        self.assertIsNotNone(reading["ema65"])


if __name__ == "__main__":
    unittest.main()
