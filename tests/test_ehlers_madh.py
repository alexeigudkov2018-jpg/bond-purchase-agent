"""Ehlers MADH basement: Hann windows, zero crosses, and candle-tab wiring."""

from __future__ import annotations

import json
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = (ROOT / "scripts" / "build_dashboard.py").read_text(encoding="utf-8")


def _extract(name: str) -> str:
    token = "function " + name + "("
    start = SRC.index(token)
    depth = 0
    for i, ch in enumerate(SRC[start:], start):
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return SRC[start : i + 1]
    raise AssertionError("unclosed function " + name)


class EhlersMadhTests(unittest.TestCase):
    def test_wiring(self):
        self.assertIn('id="btnMadh"', SRC)
        self.assertIn("Подвал: Ehlers MADH", SRC)
        self.assertIn('id="madhBox"', SRC)
        self.assertIn('id="madhChart"', SRC)
        self.assertIn("madhOn = false;", SRC)
        self.assertIn("donchOn = true; hillOn = true; madhOn = true;", SRC)
        self.assertIn("applyMadhPanel(bars);", SRC)
        self.assertIn('["madhBox", () => !!madhOn]', SRC)
        self.assertIn("madhLine.setData(paneAxisPoints(bars, pack.madh));", SRC)
        self.assertIn("lockPaneToPriceAxis(madhChart)", SRC)
        self.assertIn("#madhChart { height: 152px;", SRC)
        self.assertIn(".chart-workspace.is-fullscreen #madhChart { height: 160px; }", SRC)

    def test_formula_matches_hann_spec(self):
        script = "\n".join([
            _extract("hannWindowFilter"),
            _extract("madhDaysPhrase"),
            _extract("computeMadhPack"),
            """
const closes = [];
for (let i = 0; i < 40; i++) closes.push(100 + i * 0.4 + Math.sin(i / 3) * 2);
const bars = closes.map((close, i) => ({ time: "2026-01-" + String(i + 1).padStart(2, "0"), close, high: close, low: close, open: close }));
const pack = computeMadhPack(bars, { shortLength: 8, dominantCycle: 27 });
function hann(index, length) {
  let filt = 0, coef = 0;
  for (let count = 1; count <= length; count++) {
    const w = 1 - Math.cos(2 * Math.PI * count / (length + 1));
    filt += w * closes[index - (count - 1)];
    coef += w;
  }
  return filt / coef;
}
const i = 30;
const f1 = hann(i, 8);
const f2 = hann(i, 21);
const expect = 100 * (f1 - f2) / f2;
const rising = [];
for (let k = 0; k < 36; k++) rising.push({ time: "d" + k, close: 80 + k, high: 80 + k, low: 80 + k, open: 80 + k });
const up = computeMadhPack(rising);
process.stdout.write(JSON.stringify({
  longLength: pack.longLength,
  warm: pack.madh[19],
  first: pack.madh[20],
  value: pack.madh[i],
  expect,
  live: pack.status.live,
  upSignals: up.signals.filter((s) => s.kind === "cross").length,
  phrase0: madhDaysPhrase(0),
  phrase1: madhDaysPhrase(1),
  phrase4: madhDaysPhrase(4),
  phrase5: madhDaysPhrase(5),
}));
""",
        ])
        raw = subprocess.check_output(["node", "-e", script], text=True)
        got = json.loads(raw)
        self.assertEqual(got["longLength"], 21)
        self.assertIsNone(got["warm"])
        self.assertIsNotNone(got["first"])
        self.assertAlmostEqual(got["value"], got["expect"], places=9)
        self.assertIn("MADH (8/27):", got["live"])
        self.assertEqual(got["phrase0"], "пробой сегодня")
        self.assertEqual(got["phrase1"], "пробой 1 день назад")
        self.assertEqual(got["phrase4"], "пробой 4 дня назад")
        self.assertEqual(got["phrase5"], "пробой 5 дней назад")

    def test_zero_cross_and_extreme_turn(self):
        script = "\n".join([
            _extract("hannWindowFilter"),
            _extract("madhDaysPhrase"),
            _extract("computeMadhPack"),
            """
const bars = [];
for (let i = 0; i < 80; i++) {
  const close = i < 40 ? 120 - i * 0.8 : 88 + (i - 40) * 1.1;
  bars.push({ time: "t" + i, close, high: close, low: close, open: close });
}
const pack = computeMadhPack(bars);
const crosses = pack.signals.filter((s) => s.kind === "cross");
const turns = pack.signals.filter((s) => s.kind === "peak" || s.kind === "trough");
let crossOk = crosses.length > 0;
crosses.forEach((sig) => {
  const prev = pack.madh[sig.index - 1];
  const cur = pack.madh[sig.index];
  if (sig.side === "up" && !(prev <= 0 && cur > 0)) crossOk = false;
  if (sig.side === "down" && !(prev >= 0 && cur < 0)) crossOk = false;
});
let turnOk = true;
turns.forEach((sig) => {
  const a = pack.madh[sig.index - 2];
  const b = pack.madh[sig.index - 1];
  const c = pack.madh[sig.index];
  if (sig.kind === "peak" && !(b > a && c < b && b > 2.5)) turnOk = false;
  if (sig.kind === "trough" && !(b < a && c > b && b < -2.5)) turnOk = false;
});
process.stdout.write(JSON.stringify({ crossOk, turnOk, crosses: crosses.length, turns: turns.length }));
""",
        ])
        raw = subprocess.check_output(["node", "-e", script], text=True)
        got = json.loads(raw)
        self.assertTrue(got["crossOk"])
        self.assertTrue(got["turnOk"])
        self.assertGreater(got["crosses"], 0)


if __name__ == "__main__":
    unittest.main()
