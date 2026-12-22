#!/usr/bin/env python3
"""Refresh MOEX daily OHLC into data/clean CSVs (equities / indices / futures).

Designed for the GitHub Actions daily job: short lookback, retries, and
correct merge targets (do not dump every board into every CSV).
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import sys
import time
from pathlib import Path

import requests
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

ROOT = Path(__file__).resolve().parents[1]
CLEAN = ROOT / "data" / "clean"

EQUITIES = [
    "SBER", "SBERP", "GAZP", "LKOH", "ROSN", "NVTK", "GMKN", "PLZL", "YDEX", "T",
    "TATN", "TATNP", "SURG", "SNGSP", "CHMF", "NLMK", "MAGN", "ALRS", "MOEX", "VTBR",
    "OZON", "HEAD", "RUAL", "MTSS", "RTKM", "RTKMP", "IRAO", "HYDR", "FEES", "RASP",
    "MTLR", "AFLT", "PIKK", "SMLT", "LSRG", "PHOR", "AKRN", "FLOT", "NMTP", "TRNFP",
    "BANEP", "BANE", "SIBN", "POSI", "ASTR", "DIAS", "SOFL", "VKCO", "MVID", "LENT",
    "FIVE", "X5", "MGNT", "BELU", "ENPG", "UPRO", "OGKB", "TGKA", "MSNG",
    "RAGR", "AFKS", "SVCB", "UGLD", "RENI", "DOMRF", "CNRU", "CBOM", "BSPB", "MDMG",
    "WUSH", "GLRX", "AQUA", "SELG", "OZPH", "NKHP", "PRMD", "APTK", "FIXR", "ETLN",
    "BTBR", "VSMO", "DATA", "VSEH", "ELFV", "MSRS", "TRMK", "BAZA", "RNFT", "MRKP",
    "MRKC", "FESH", "GEMC", "SVAV", "MRKU", "SFIN", "MRKZ", "SGZH", "SPBE", "MRKV",
    "UWGN", "LSNGP", "MBNK", "NKNCP",
]
INDICES = [
    "IMOEX", "RGBI", "RGBITR", "RGBITR10Y", "RUGBITR10Y", "RVI",
    "MOEXOG", "MOEXMM", "MOEXFN", "MOEXCN", "MOEXCH", "MOEXEU", "MOEXTN",
    "MOEX10", "MOEXIT", "MOEXRE", "MOEXTL",
]
# refresh пишет close в indices_daily; полный OHLC RGBITR10Y живёт в candles_extra.
FUTURES = ["GLDRUBF", "SLVRUBF", "PLTRUBF", "PLDRUBF", "USDRUBF", "CNYRUBF", "BR"]

TICKER_ALIASES = {
    "SURG": ["SNGS"],
    "FIVE": ["X5"],
    "X5": ["FIVE"],
    "BR": ["BRG7", "BRH7", "BRF7", "BRN7", "BRZ6", "BRZ7", "BRM7"],
    "PLTRUBF": ["PLT", "PLTm", "PLTRUB_TOM"],
    "PLDRUBF": ["PLD", "PLDm", "PLDRUB_TOM"],
}
# Вечные PLTRUBF/PLDRUBF на ISS пустые после 2026-11-24.
# Рублёвый TOM совпадает с прежним рядом и продолжает торговаться.
CURRENCY_SECIDS = {
    "PLTRUB_TOM": ("currency", "selt", "CETS"),
    "PLDRUB_TOM": ("currency", "selt", "CETS"),
}


def _session() -> requests.Session:
    s = requests.Session()
    s.headers.update({"User-Agent": "bond-purchase-agent/daily-refresh"})
    return s


def _max_date(path: Path, date_col: str = "date") -> str:
    if not path.exists():
        return ""
    latest = ""
    with path.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            value = (row.get(date_col) or "").strip()
            if value > latest:
                latest = value
    return latest


def fetch_history(
    session: requests.Session,
    engine: str,
    market: str,
    board: str,
    secid: str,
    start_date: str,
    end_date: str,
    retries: int = 3,
) -> list[dict]:
    url = (
        f"https://iss.moex.com/iss/history/engines/{engine}/markets/{market}"
        f"/boards/{board}/securities/{secid}.json"
    )
    rows: list[dict] = []
    start = 0
    while True:
        params = {"from": start_date, "till": end_date, "start": start}
        payload = None
        last_err: Exception | None = None
        for attempt in range(retries):
            try:
                resp = session.get(url, params=params, timeout=45)
                if resp.status_code == 200:
                    payload = resp.json()
                    break
                last_err = RuntimeError(f"HTTP {resp.status_code}")
            except requests.exceptions.SSLError:
                try:
                    resp = session.get(url, params=params, timeout=45, verify=False)
                    if resp.status_code == 200:
                        payload = resp.json()
                        break
                    last_err = RuntimeError(f"HTTP {resp.status_code}")
                except requests.RequestException as exc:
                    last_err = exc
            except requests.RequestException as exc:
                last_err = exc
            time.sleep(1.2 * (attempt + 1))
        if payload is None:
            print(f"iss skip {secid}: {last_err}")
            break
        block = payload.get("history") or {}
        cols = block.get("columns") or []
        chunk = block.get("data") or []
        if not chunk:
            break
        idx = {c: i for i, c in enumerate(cols)}
        for item in chunk:
            trade_date = item[idx["TRADEDATE"]] if "TRADEDATE" in idx else None
            close = item[idx["CLOSE"]] if "CLOSE" in idx else None
            if not trade_date or close is None:
                continue
            open_ = item[idx["OPEN"]] if "OPEN" in idx and item[idx["OPEN"]] is not None else close
            high = item[idx["HIGH"]] if "HIGH" in idx and item[idx["HIGH"]] is not None else max(open_, close)
            low = item[idx["LOW"]] if "LOW" in idx and item[idx["LOW"]] is not None else min(open_, close)
            volume = item[idx["VOLUME"]] if "VOLUME" in idx and item[idx["VOLUME"]] is not None else 0
            rows.append(
                {
                    "date": trade_date,
                    "ticker": secid,
                    "open": open_,
                    "high": high,
                    "low": low,
                    "close": close,
                    "volume": volume,
                }
            )
        if len(chunk) < 100:
            break
        start += len(chunk)
    return rows


def fetch_with_aliases(
    session: requests.Session,
    engine: str,
    market: str,
    board: str,
    ticker: str,
    start_date: str,
    end_date: str,
) -> list[dict]:
    candidates = [ticker] + TICKER_ALIASES.get(ticker, [])
    for secid in candidates:
        if secid in CURRENCY_SECIDS:
            eng, mkt, brd = CURRENCY_SECIDS[secid]
            rows = fetch_history(session, eng, mkt, brd, secid, start_date, end_date)
        else:
            rows = fetch_history(session, engine, market, board, secid, start_date, end_date)
        if rows:
            if secid != ticker:
                for row in rows:
                    row["ticker"] = ticker
            print(f"iss ok {ticker} via {secid}: {len(rows)} rows")
            return rows
    print(f"iss empty {ticker}")
    return []


def merge_csv(path: Path, new_rows: list[dict], tick_field: str = "ticker") -> int:
    if not path.exists():
        print(f"merge skip missing {path}")
        return 0
    if not new_rows:
        return 0
    with path.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        fieldnames = list(reader.fieldnames or [])
        existing = list(reader)
    if not fieldnames:
        return 0
    date_col = next((c for c in fieldnames if c.lower() in ("date", "tradedate", "time")), fieldnames[0])
    tick_col = next(
        (c for c in fieldnames if c.lower() in ("ticker", "secid", "symbol", "index")),
        fieldnames[1] if len(fieldnames) > 1 else fieldnames[0],
    )
    by_key = {(r.get(tick_col), r.get(date_col)): r for r in existing}
    now = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    added = 0
    for nr in new_rows:
        ticker = "FIVE" if nr["ticker"] == "X5" else nr["ticker"]
        key = (ticker, nr["date"])
        row = {c: "" for c in fieldnames}
        if key in by_key:
            row.update(by_key[key])
        else:
            added += 1
        row[date_col] = nr["date"]
        row[tick_col] = ticker
        for c in fieldnames:
            cl = c.lower()
            if cl == "open":
                row[c] = nr["open"]
            elif cl == "high":
                row[c] = nr["high"]
            elif cl == "low":
                row[c] = nr["low"]
            elif cl == "close":
                row[c] = nr["close"]
            elif cl in ("volume", "vol"):
                row[c] = nr["volume"]
            elif cl == "volume_rub" and not row.get(c):
                row[c] = nr["volume"]
            elif cl == "source" and not row.get(c):
                row[c] = "iss.moex"
            elif cl == "fetched_at":
                row[c] = now
        by_key[key] = row
    merged = sorted(by_key.values(), key=lambda x: (x.get(tick_col, ""), x.get(date_col, "")))
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(merged)
    print(f"merge {path.name}: +{added} new / {len(new_rows)} fetched → {len(merged)} rows")
    return added


def ticker_last_date(path: Path, ticker: str, tick_field: str = "ticker") -> str:
    if not path.exists():
        return ""
    latest = ""
    with path.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            if (row.get(tick_field) or "") != ticker:
                continue
            value = (row.get("date") or "").strip()
            if value > latest:
                latest = value
    return latest


def series_start(path: Path, ticker: str, default_start: str) -> str:
    """Если ряд отстал от общего окна, добираем с его последней даты."""
    last = ticker_last_date(path, ticker)
    if last and last[:10] < default_start:
        return last[:10]
    return default_start


def lookback_start(paths: list[Path], days: int) -> str:
    today = dt.date.today()
    latest = ""
    for path in paths:
        latest = max(latest, _max_date(path))
    if latest:
        try:
            base = dt.date.fromisoformat(latest[:10]) - dt.timedelta(days=max(3, days // 4))
        except ValueError:
            base = today - dt.timedelta(days=days)
    else:
        base = today - dt.timedelta(days=days)
    floor = today - dt.timedelta(days=days)
    return max(base, floor).isoformat()


def fetch_zcyc_row(session: requests.Session, trade_date: str | None = None) -> dict | None:
    """Fetch official MOEX КБД (zcyc yearyields) for KPI / curve CSV."""
    tenors = {
        1.0: "t_1y",
        2.0: "t_2y",
        3.0: "t_3y",
        5.0: "t_5y",
        7.0: "t_7y",
        10.0: "t_10y",
        15.0: "t_15y",
        20.0: "t_20y",
    }
    params: dict[str, str] = {"iss.meta": "off", "iss.only": "yearyields"}
    if trade_date:
        params["date"] = trade_date
    url = "https://iss.moex.com/iss/engines/stock/zcyc.json"
    payload = None
    last_err: Exception | None = None
    for attempt in range(4):
        for verify in (True, False):
            try:
                resp = session.get(url, params=params, timeout=45, verify=verify)
                if resp.status_code == 200:
                    payload = resp.json()
                    break
                last_err = RuntimeError(f"HTTP {resp.status_code}")
            except requests.RequestException as exc:
                last_err = exc
        if payload is not None:
            break
        time.sleep(1.5 * (attempt + 1))
    if payload is None:
        print(f"zcyc skip: {last_err}")
        return None
    block = payload.get("yearyields") or {}
    cols = block.get("columns") or []
    data = block.get("data") or []
    if not cols or not data:
        print("zcyc skip: empty yearyields")
        return None
    record = {name: None for name in (
        "date", "t_1y", "t_2y", "t_3y", "t_5y", "t_7y", "t_10y", "t_15y", "t_20y", "source", "fetched_at"
    )}
    record["source"] = "S1"
    record["fetched_at"] = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    for raw in data:
        row = dict(zip(cols, raw))
        try:
            period = float(row.get("period"))
        except (TypeError, ValueError):
            continue
        field = tenors.get(period)
        if not field:
            continue
        try:
            record[field] = float(row.get("value"))
        except (TypeError, ValueError):
            continue
        tradedate = row.get("tradedate") or row.get("TRADEDATE")
        if tradedate:
            record["date"] = str(tradedate)[:10]
    if not record.get("date") or record.get("t_10y") is None:
        print(f"zcyc skip: incomplete row date={record.get('date')} t10={record.get('t_10y')}")
        return None
    return record


def merge_ofz_curve(row: dict | None) -> int:
    """Upsert one zcyc snapshot into ofz_curve_daily.csv. Returns 1 if written."""
    if not row or not row.get("date"):
        return 0
    path = CLEAN / "ofz_curve_daily.csv"
    fieldnames = [
        "date", "t_1y", "t_2y", "t_3y", "t_5y", "t_7y", "t_10y", "t_15y", "t_20y", "source", "fetched_at"
    ]
    by_date: dict[str, dict] = {}
    if path.exists():
        with path.open(encoding="utf-8", newline="") as handle:
            for old in csv.DictReader(handle):
                stamp = (old.get("date") or "").strip()
                if stamp:
                    by_date[stamp] = {k: old.get(k) for k in fieldnames}
    stamp = str(row["date"])[:10]
    by_date[stamp] = {k: row.get(k) for k in fieldnames}
    merged = [by_date[k] for k in sorted(by_date)]
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(merged)
    print(f"merge ofz_curve_daily.csv: upsert {stamp} → {len(merged)} rows (t_10y={row.get('t_10y')})")
    return 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--days", type=int, default=45, help="Max lookback window in days")
    args = parser.parse_args(argv)

    prices = CLEAN / "prices_daily.csv"
    candles = CLEAN / "candles_extra_daily.csv"
    indices = CLEAN / "indices_daily.csv"
    start_date = lookback_start([prices, candles, indices], args.days)
    end_date = dt.date.today().isoformat()
    print(f"refresh window {start_date} → {end_date}")

    session = _session()
    eq_rows: list[dict] = []
    for ticker in EQUITIES:
        eq_rows.extend(
            fetch_with_aliases(session, "stock", "shares", "TQBR", ticker, start_date, end_date)
        )
    idx_rows: list[dict] = []
    for ticker in INDICES:
        idx_rows.extend(
            fetch_with_aliases(session, "stock", "index", "SNDX", ticker, start_date, end_date)
        )
    fut_rows: list[dict] = []
    for ticker in FUTURES:
        fut_start = series_start(candles, ticker, start_date)
        fut_rows.extend(
            fetch_with_aliases(session, "futures", "forts", "RFUD", ticker, fut_start, end_date)
        )

    merge_csv(prices, eq_rows)
    # Extra candles hold futures + extras; also keep equity overlays for tickers not in prices.
    merge_csv(candles, fut_rows + eq_rows)
    merge_csv(indices, idx_rows)

    # КБД (zcyc) — иначе KPI «КБД 10Y» застревает на старом ofz_curve_daily.csv.
    zcyc = fetch_zcyc_row(session)
    merge_ofz_curve(zcyc)

    print(
        f"Fetched MOEX rows: eq={len(eq_rows)}, idx={len(idx_rows)}, fut={len(fut_rows)}; "
        f"prices_max={_max_date(prices)} candles_max={_max_date(candles)} "
        f"indices_max={_max_date(indices)} curve_max={_max_date(CLEAN / 'ofz_curve_daily.csv')}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
