#!/usr/bin/env python3
"""Aggregate ROPD options from ISS JSON dump (offline)."""
from __future__ import annotations

import json
import re
import sys
from collections import defaultdict
from pathlib import Path

def main() -> int:
    if len(sys.argv) < 3:
        print("usage: run_evening_options_offline.py <iss_options.json> <asset1,asset2,...>")
        return 1
    path = Path(sys.argv[1])
    targets = set(sys.argv[2].split(","))
    raw = json.loads(path.read_text(encoding="utf-8"))
    sec_rows = raw["securities"]["data"]
    sec_cols = raw["securities"]["columns"]
    md_cols = raw["marketdata"]["columns"]
    md_rows = raw["marketdata"]["data"]
    buckets: dict[str, dict[str, dict]] = defaultdict(
        lambda: defaultdict(lambda: {"call_oi": 0, "put_oi": 0, "call_vol": 0, "put_vol": 0})
    )
    for row, md_row in zip(sec_rows, md_rows):
        rec = dict(zip(sec_cols, row))
        asset = rec.get("ASSETCODE")
        if asset not in targets:
            continue
        try:
            strike = float(rec.get("STRIKE") or 0)
        except (TypeError, ValueError):
            strike = 0
        if strike <= 0:
            continue
        sn = rec.get("SHORTNAME") or rec.get("SECID") or ""
        mat_m = re.search(r"(\d{2}\.\d{2}\.\d{2})", sn)
        mat = mat_m.group(1) if mat_m else sn.split("-")[-1][:6]
        md = dict(zip(md_cols, md_row))
        oi = int(md.get("OPENPOSITION") or 0)
        vol = int(md.get("VOLTODAY") or 0)
        opt = (rec.get("OPTIONTYPE") or "").upper()
        slot = buckets[asset][mat]
        if opt.startswith("C"):
            slot["call_oi"] += oi
            slot["call_vol"] += vol
        elif opt.startswith("P"):
            slot["put_oi"] += oi
            slot["put_vol"] += vol
    out = []
    for asset in sorted(targets):
        series = buckets.get(asset, {})
        best = None
        for mat, v in series.items():
            tot = v["call_oi"] + v["put_oi"]
            if tot == 0:
                continue
            if best is None or tot > best[0]:
                best = (tot, mat, v)
        if not best:
            out.append({"asset": asset, "series": "—", "call_oi": 0, "put_oi": 0, "pc": None, "pc_vol": None})
            continue
        _, mat, v = best
        pc = v["put_oi"] / v["call_oi"] if v["call_oi"] else None
        pcv = v["put_vol"] / v["call_vol"] if v["call_vol"] else None
        out.append(
            {
                "asset": asset,
                "series": mat,
                "call_oi": v["call_oi"],
                "put_oi": v["put_oi"],
                "pc": round(pc, 2) if pc is not None else None,
                "pc_vol": round(pcv, 2) if pcv is not None else None,
            }
        )
    Path("/tmp/dr_options_agg.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())