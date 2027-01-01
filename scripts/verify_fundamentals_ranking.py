#!/usr/bin/env python3
"""Проверка: топ-10 фундаментального рейтинга без искусственных 100.0 при sparse-data."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _load_data_fundamentals() -> dict:
    html_path = ROOT / "index.html"
    script = r"""
const fs = require("fs");
const html = fs.readFileSync(process.argv[1], "utf8");
const start = html.indexOf("const DATA = Object.assign(");
if (start < 0) { console.error("no DATA"); process.exit(2); }
const open = html.indexOf("{", start);
let depth = 0, i = open, inStr = false, q = "";
for (; i < html.length; i++) {
  const c = html[i];
  if (inStr) {
    if (c === "\\") { i++; continue; }
    if (c === q) inStr = false;
    continue;
  }
  if (c === '"' || c === "'") { inStr = true; q = c; continue; }
  if (c === "{") depth++;
  else if (c === "}") {
    depth--;
    if (depth === 0) break;
  }
}
let first = html.slice(open, i + 1);
const rest = html.slice(i + 1).trimStart();
let second = null;
if (rest.startsWith(",")) {
  const o2 = rest.indexOf("{");
  depth = 0; inStr = false;
  for (let j = o2; j < rest.length; j++) {
    const c = rest[j];
    if (inStr) {
      if (c === "\\") { j++; continue; }
      if (c === q) inStr = false;
      continue;
    }
    if (c === '"' || c === "'") { inStr = true; q = c; continue; }
    if (c === "{") depth++;
    else if (c === "}") {
      depth--;
      if (depth === 0) { second = rest.slice(o2, j + 1); break; }
    }
  }
}
const DATA = Object.assign(eval("(" + first + ")"), second ? eval("(" + second + ")") : {});
process.stdout.write(JSON.stringify(DATA.fundamentals || {}));
"""
    proc = subprocess.run(
        ["node", "-e", script, str(html_path)],
        capture_output=True,
        text=True,
        cwd=str(ROOT),
        timeout=120,
    )
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr or proc.stdout or "node extract failed")
    return json.loads(proc.stdout)


def main() -> int:
    fund = _load_data_fundamentals()
    items = fund.get("items") or {}
    ranked = fund.get("ranked") or []
    top = ranked[:10]
    lines = []
    errs = []
    for t in top:
        row = items.get(t) or {}
        total = row.get("total")
        filled = row.get("blocks_filled", 0)
        lines.append(f"{t}\t{total}\t{row.get('grade')}\tblocks={filled}\t{row.get('name', '')[:40]}")
        if total is not None and total >= 99.5 and filled < 4:
            errs.append(f"{t} has {total} with only {filled} blocks")
        if row.get("grade") == "A" and filled < 4:
            errs.append(f"{t} grade A with {filled} blocks")
    out = Path("/opt/cursor/artifacts/fundamentals-top10.txt")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("top10 written", out)
    for line in lines:
        print(line)
    if errs:
        print("FAIL", *errs, sep="\n")
        return 1
    print("ok ranking sanity")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())