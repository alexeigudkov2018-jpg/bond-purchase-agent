#!/usr/bin/env python3
"""Срез ROPD OI для якорей — окна пагинации ISS (zip securities/marketdata)."""
import json
import re
import subprocess
from collections import defaultdict
from pathlib import Path

TARGETS = {
    "RGBI", "Si", "CNY", "GOLD", "SILV", "MIX", "RTS", "BTC", "X5", "LKOH", "NG", "BR", "WHEAT", "FIXR",
}
WINDOWS = [0, 520_000, 545_000]


def series_key(shortname: str) -> str:
    m = re.search(r"(\d{2}\.\d{2}M\d{6})", shortname or "")
    return m.group(1) if m else (shortname or "?")[:18]


def fetch_window(start: int, limit: int = 2500) -> tuple[list, list, list, list]:
    url = (
        "https://iss.moex.com/iss/engines/futures/markets/options/securities.json"
        f"?iss.meta=off&start={start}&limit={limit}"
        "&securities.columns=SECID,ASSETCODE,OPTIONTYPE,STRIKE,SHORTNAME"
        "&marketdata.columns=OPENPOSITION,VOLTODAY"
    )
    tmp = Path(f"/tmp/op_{start}.json")
    r = subprocess.run(["curl", "-sk", "--max-time", "35", "-o", str(tmp), url], timeout=40)
    if r.returncode != 0 or not tmp.exists():
        return [], [], [], []
    data = json.loads(tmp.read_text(encoding="utf-8"))
    return (
        data.get("securities", {}).get("columns", []),
        data.get("securities", {}).get("data", []),
        data.get("marketdata", {}).get("columns", []),
        data.get("marketdata", {}).get("data", []),
    )


def main() -> None:
    buckets: dict[str, dict[str, dict]] = defaultdict(
        lambda: defaultdict(lambda: {"call_oi": 0, "put_oi": 0, "call_vol": 0, "put_vol": 0})
    )
    for start in WINDOWS:
        sc, rows, mc, md_rows = fetch_window(start)
        if not rows:
            continue
        for row, md in zip(rows, md_rows):
            rec = dict(zip(sc, row))
            asset = rec.get("ASSETCODE")
            if asset not in TARGETS:
                continue
            try:
                strike = float(rec.get("STRIKE") or 0)
            except (TypeError, ValueError):
                strike = 0
            if strike <= 0:
                continue
            mat = series_key(rec.get("SHORTNAME") or "")
            md = dict(zip(mc, md))
            oi = int(md.get("OPENPOSITION") or 0)
            vol = int(md.get("VOLTODAY") or 0)
            opt = (rec.get("OPTIONTYPE") or "").upper()
            slot = buckets[asset][mat]
            if opt.startswith("P"):
                slot["put_oi"] += oi
                slot["put_vol"] += vol
            else:
                slot["call_oi"] += oi
                slot["call_vol"] += vol
    out = []
    for asset in sorted(TARGETS):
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
    Path("/tmp/dr_options_0212.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False))


if __name__ == "__main__":
    main()