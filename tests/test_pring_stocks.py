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
        self.assertIn("SCTR — насколько сектор или бумага технически сильнее рынка", host)
        self.assertIn("SCTR — насколько сектор или бумага технически сильнее рынка", build)
        self.assertNotIn("SCTR · технический ранг", build)
        self.assertIn("pring-stocks.js", build)
        self.assertNotIn('data-tab="pring-stocks"', build)
        for ticker, sector in (
            ("SOFL", "MOEXIT"),
            ("BANE", "MOEXOG"),
            ("BANEP", "MOEXOG"),
            ("RASP", "MOEXMM"),
            ("LENT", "MOEXCN"),
            ("TGKA", "MOEXEU"),
            ("MSNG", "MOEXEU"),
            ("PIKK", "MOEXRE"),
            ("SMLT", "MOEXRE"),
            ("LSRG", "MOEXRE"),
        ):
            self.assertIn(ticker + ': "' + sector + '"', js)
        self.assertIn('MOEXRE: "недвижимость"', js)
        self.assertIn("MOEXTL", build)
        self.assertIn("sectorLagDays", js)
        self.assertIn("остановился", js)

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
        self.assertEqual(reading["signal"], payload["indicesStocks"]["pring"]["latest"]["signal"])
        self.assertIn(reading["verdict"], {"СЛАБОСТЬ", "ЖДАТЬ", "СОГЛАСИЕ БУМАГИ"})
        self.assertIsNotNone(reading["sma50"])
        self.assertIsNotNone(reading["ema65"])

    def test_unmapped_names_now_read_sector_strength(self):
        html = (ROOT / "dashboard.html").read_text(encoding="utf-8")
        start = html.find('{"kpi"')
        payload, _ = json.JSONDecoder().raw_decode(html[start:])
        keys = ("SOFL", "PIKK", "LENT", "RASP", "BANE", "TGKA", "MTSS", "IMOEX", "MOEXIT", "MOEXRE", "MOEXCN", "MOEXMM", "MOEXOG", "MOEXEU", "MOEXTL")
        slim = {
            "candles": {
                "history": {key: payload["candles"]["history"].get(key) for key in keys},
                "bars": {key: payload["candles"]["bars"].get(key) for key in ("SOFL", "PIKK", "LENT", "RASP", "BANE", "TGKA", "MTSS")},
                "groups": {"equities": {"tickers": ["SOFL", "PIKK", "LENT", "RASP", "BANE", "TGKA", "MTSS"]}},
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
const want = { SOFL: "MOEXIT", PIKK: "MOEXRE", LENT: "MOEXCN", RASP: "MOEXMM", BANE: "MOEXOG", TGKA: "MOEXEU", MTSS: "MOEXTL" };
const out = {};
for (const ticker of Object.keys(want)) {
  const pack = ctx.PringStocks.analyze(ticker);
  if (!pack || pack.error) {
    console.error(ticker + " " + JSON.stringify(pack));
    process.exit(2);
  }
  if (pack.sector !== want[ticker] || !pack.charts.sector || pack.last.rs == null || pack.last.ema10 == null) {
    console.error(ticker + " sector " + pack.sector + " rs " + (pack.last && pack.last.rs));
    process.exit(3);
  }
  out[ticker] = { sector: pack.sector, ema10: pack.last.ema10, ema65: pack.last.ema65, rs: pack.last.rs };
}
console.log(JSON.stringify(out));
"""
        fixture = ROOT / "tests" / "_pring_stocks_sector_fixture.json"
        runner = ROOT / "tests" / "_pring_stocks_sector_runner.js"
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
        self.assertEqual(reading["SOFL"]["sector"], "MOEXIT")
        self.assertIsNotNone(reading["SOFL"]["ema65"])
        self.assertEqual(reading["PIKK"]["sector"], "MOEXRE")
        self.assertIsNotNone(reading["PIKK"]["ema65"])
        self.assertIsNotNone(reading["LENT"]["ema65"])
        self.assertIsNotNone(reading["BANE"]["ema65"])
        self.assertIsNotNone(reading["TGKA"]["ema65"])
        self.assertEqual(reading["MTSS"]["sector"], "MOEXTL")
        self.assertIsNotNone(reading["MTSS"]["ema65"])

    def test_lent_long_kst_and_special_k_have_history(self):
        html = (ROOT / "dashboard.html").read_text(encoding="utf-8")
        start = html.find('{"kpi"')
        payload, _ = json.JSONDecoder().raw_decode(html[start:])
        slim = {
            "candles": {
                "history": {
                    key: payload["candles"]["history"].get(key)
                    for key in ("LENT", "IMOEX", "MOEXCN")
                },
                "bars": {"LENT": payload["candles"]["bars"].get("LENT")},
                "groups": {"equities": {"tickers": ["LENT"]}},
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
const pack = ctx.PringStocks.analyze("LENT");
if (!pack || pack.error) {
  console.error(JSON.stringify(pack));
  process.exit(2);
}
const last = pack.last;
if (last.long == null || last.longSig == null || last.spk == null || last.spkSig == null) {
  console.error(JSON.stringify({ long: last.long, longSig: last.longSig, spk: last.spk, spkSig: last.spkSig, date: last.date }));
  process.exit(3);
}
console.log(JSON.stringify({ date: last.date, long: last.long, spk: last.spk, first: pack.charts.dates[0] }));
"""
        fixture = ROOT / "tests" / "_pring_stocks_lent_fixture.json"
        runner = ROOT / "tests" / "_pring_stocks_lent_runner.js"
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
        self.assertEqual(reading["date"], payload["indicesStocks"]["as_of"])
        self.assertTrue(reading["first"] <= "2021-12-14")


if __name__ == "__main__":
    unittest.main()
