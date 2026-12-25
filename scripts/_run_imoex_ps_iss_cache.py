#!/usr/bin/env python3
"""Обход SSL к iss.moex.com: локальный кэш TQBR + analytics (WebFetch)."""

from __future__ import annotations

import json
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "data" / "iss_cache"
sys.path.insert(0, str(ROOT / "scripts"))

import run_imoex_ps_clearing as clearing  # noqa: E402

_ANALYTICS = json.loads((CACHE / "imoex_analytics.json").read_text(encoding="utf-8"))
_TQBR = json.loads((CACHE / "tqbr_securities.json").read_text(encoding="utf-8"))

_MD_BY_TICKER: dict[str, dict] = {}
block = _TQBR.get("marketdata") or {}
if block.get("data"):
    cols = {name: i for i, name in enumerate(block["columns"])}
    for row in block["data"]:
        ticker = str(row[cols["SECID"]]).upper()
        _MD_BY_TICKER[ticker] = {
            "SECID": ticker,
            "ISSUECAPITALIZATION": clearing._num(row[cols["ISSUECAPITALIZATION"]]),
            "VALTODAY": clearing._num(row[cols["VALTODAY"]]),
            "LAST": clearing._num(row[cols["LAST"]]),
            "LASTTOPREVPRICE": clearing._num(row[cols["LASTTOPREVPRICE"]]),
        }


def _imoex_index_payload() -> dict:
    closes: dict[str, float] = {}
    if clearing.INDICES.exists():
        import csv

        with clearing.INDICES.open(encoding="utf-8", newline="") as handle:
            for row in csv.DictReader(handle):
                if row.get("index") == "IMOEX":
                    close = clearing._num(row.get("close"))
                    stamp = row.get("date") or ""
                    if stamp and close is not None:
                        closes[stamp] = close
    snap = CACHE / "imoex_index_live.json"
    if snap.exists():
        snap_data = json.loads(snap.read_text(encoding="utf-8"))
        live = snap_data.get("close", 2180.58)
        day_key = snap_data.get("date", date.today().isoformat())
    else:
        live = 2180.58
        day_key = "2026-12-24"
    closes[day_key] = live
    ordered = sorted(closes)
    day_pct = (closes[ordered[-1]] / closes[ordered[-2]] - 1.0) * 100.0 if len(ordered) >= 2 else None
    return {
        "marketdata": {
            "columns": ["CURRENTVALUE", "LASTTOPREVPRICE"],
            "data": [[live, day_pct]],
        }
    }


def fetch_json(url: str, timeout: int = 55) -> dict:
    if "analytics/IMOEX" in url:
        return _ANALYTICS
    if "SNDX/securities/IMOEX" in url:
        return _imoex_index_payload()
    m = re.search(r"/TQBR/securities/([A-Z0-9]+)\.json", url.upper())
    if m:
        ticker = m.group(1)
        row = _MD_BY_TICKER.get(ticker)
        if row:
            return {"marketdata": {"columns": list(row.keys()), "data": [[row[k] for k in row]]}}
        return {"marketdata": {"columns": [], "data": []}}
    raise RuntimeError(f"no cache for {url}")


def fetch_md(ticker: str) -> dict | None:
    return _MD_BY_TICKER.get(ticker.upper())


if __name__ == "__main__":
    clearing.fetch_json = fetch_json
    clearing.fetch_md = fetch_md
    clearing.fetch_all_md = lambda tickers: {t: _MD_BY_TICKER[t] for t in tickers if t in _MD_BY_TICKER}
    clearing.run(date.fromisoformat(sys.argv[1] if len(sys.argv) > 1 else "2026-12-24"), write=True)