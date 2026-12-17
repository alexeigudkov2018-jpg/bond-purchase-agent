"""Дивидендный слой для «Радар акций» (P/S скринер).

Тянет ISS /securities/{ticker}/dividends.json (soft-fail), мержит локальный
справочник forecast и считает див. доходность к рыночной цене.
"""
from __future__ import annotations

import csv
import json
import ssl
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
REF = ROOT / "data" / "reference" / "dividend_forecast.csv"
CLEAN_DIV = ROOT / "data" / "clean" / "dividends.csv"
RAW_DIV_DIR = ROOT / "data" / "raw" / "moex_iss" / "dividends"
DERIVED = ROOT / "data" / "derived" / "stock_radar_div.json"
ISS = "https://iss.moex.com"
UA = "bond-purchase-agent/stock-radar (+local soft-fail)"


def _num(value: Any) -> float | None:
    if value is None or value == "":
        return None
    try:
        out = float(value)
    except (TypeError, ValueError):
        return None
    if out != out:  # NaN
        return None
    return out


def _ssl_ctx() -> ssl.SSLContext:
    ctx = ssl.create_default_context()
    # Cloud / corporate MITM: не валим сборку из‑за цепочки сертификатов.
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    return ctx


def load_forecast() -> dict[str, dict]:
    out: dict[str, dict] = {}
    if not REF.exists():
        return out
    with REF.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            ticker = str(row.get("ticker") or "").strip().upper()
            if not ticker:
                continue
            out[ticker] = {
                "forecast_yield_pct": _num(row.get("forecast_yield_pct")),
                "forecast_dps_rub": _num(row.get("forecast_dps_rub")),
                "note": row.get("note") or "",
                "source": row.get("source") or "reference",
            }
    return out


def parse_iss_dividends_payload(payload: Any) -> list[dict] | None:
    """Вернуть список выплат или None, если блока dividends нет / пустой мусор.

    Soft-fail: битый ответ (description/boards вместо dividends) → None.
    """
    if not isinstance(payload, dict):
        return None
    block = payload.get("dividends")
    if not isinstance(block, dict):
        return None
    columns = block.get("columns")
    data = block.get("data")
    if not isinstance(columns, list) or not isinstance(data, list):
        return None
    # Пустой валидный блок — ок (нет выплат), не None.
    rows: list[dict] = []
    for item in data:
        if not isinstance(item, (list, tuple)):
            continue
        row = {str(columns[i]): item[i] if i < len(item) else None for i in range(len(columns))}
        rows.append(row)
    return rows


def fetch_iss_dividends(ticker: str, timeout: float = 12.0) -> tuple[list[dict] | None, str]:
    """(rows|None, status). status: ok | empty | soft_fail | http_error | network."""
    url = f"{ISS}/iss/securities/{ticker}/dividends.json?iss.meta=off"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, context=_ssl_ctx(), timeout=timeout) as resp:
            raw = resp.read()
        payload = json.loads(raw.decode("utf-8", errors="replace"))
    except urllib.error.HTTPError as exc:
        return None, f"http_{exc.code}"
    except Exception:  # noqa: BLE001
        return None, "network"
    rows = parse_iss_dividends_payload(payload)
    if rows is None:
        return None, "soft_fail"
    if not rows:
        return [], "empty"
    return rows, "ok"


def load_cached_raw_dividends(ticker: str) -> list[dict] | None:
    if not RAW_DIV_DIR.exists():
        return None
    paths = sorted(RAW_DIV_DIR.glob(f"{ticker}_*.json"), reverse=True)
    for path in paths[:3]:
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            continue
        rows = parse_iss_dividends_payload(payload)
        if rows is not None:
            return rows
    return None


def load_clean_dividends() -> dict[str, list[dict]]:
    by: dict[str, list[dict]] = {}
    if not CLEAN_DIV.exists():
        return by
    with CLEAN_DIV.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            ticker = str(row.get("ticker") or "").strip().upper()
            if not ticker:
                continue
            by.setdefault(ticker, []).append(
                {
                    "registryclosedate": row.get("record_date"),
                    "value": _num(row.get("amount_rub")),
                    "currencyid": row.get("currency") or "RUB",
                }
            )
    return by


def _row_date(row: dict) -> date | None:
    for key in ("registryclosedate", "record_date", "dividendsrecorddate", "date"):
        raw = row.get(key)
        if not raw:
            continue
        text = str(raw)[:10]
        try:
            return date.fromisoformat(text)
        except ValueError:
            continue
    return None


def _row_amount(row: dict) -> float | None:
    for key in ("value", "amount_rub", "dividendnet", "amount"):
        n = _num(row.get(key))
        if n is not None:
            return n
    return None


def trailing_12m_sum(rows: list[dict], as_of: date | None = None) -> float | None:
    as_of = as_of or date.today()
    start = as_of - timedelta(days=365)
    total = 0.0
    hit = 0
    for row in rows:
        stamp = _row_date(row)
        amount = _row_amount(row)
        if stamp is None or amount is None:
            continue
        if start <= stamp <= as_of:
            total += amount
            hit += 1
    if hit == 0:
        return None
    return total


def yield_pct(dps: float | None, price: float | None) -> float | None:
    if dps is None or price is None or price <= 0:
        return None
    return (dps / price) * 100.0


def build_stock_radar_div(
    tickers: list[str],
    prices: dict[str, float | None],
    *,
    fetch_live: bool = True,
    as_of: date | None = None,
) -> dict:
    """Собрать payload DATA.stock_div.

    fetch_live=False — только кэш/справочник (для тестов и SKIP_ISS).
    """
    as_of = as_of or date.today()
    forecast = load_forecast()
    clean = load_clean_dividends()
    items: dict[str, dict] = {}
    stats = {"ok": 0, "empty": 0, "soft_fail": 0, "forecast": 0, "cache": 0}

    for raw_ticker in tickers:
        ticker = str(raw_ticker or "").strip().upper()
        if not ticker or ticker in items:
            continue
        price = prices.get(ticker)
        # алиасы цены
        if price is None and ticker == "FIVE":
            price = prices.get("X5")
        if price is None and ticker == "X5":
            price = prices.get("FIVE")

        rows: list[dict] | None = None
        status = "none"
        if fetch_live:
            rows, status = fetch_iss_dividends(ticker)
            if status == "ok":
                stats["ok"] += 1
            elif status == "empty":
                stats["empty"] += 1
            elif status == "soft_fail":
                stats["soft_fail"] += 1
        if rows is None:
            cached = load_cached_raw_dividends(ticker)
            if cached is not None:
                rows = cached
                status = "cache"
                stats["cache"] += 1
        if rows is None and ticker in clean:
            rows = clean[ticker]
            status = "clean_csv"

        trailing = trailing_12m_sum(rows or [], as_of=as_of) if rows is not None else None
        fc = forecast.get(ticker) or forecast.get("X5" if ticker == "FIVE" else "") or {}
        trailing_yield = yield_pct(trailing, price)
        forecast_yield = fc.get("forecast_yield_pct")
        if forecast_yield is None and fc.get("forecast_dps_rub") is not None:
            forecast_yield = yield_pct(fc.get("forecast_dps_rub"), price)

        # Текущая див.%: приоритет trailing ISS, иначе прогноз справочника.
        if trailing_yield is not None:
            div_yield = trailing_yield
            div_source = f"iss_12m:{status}"
        elif forecast_yield is not None:
            div_yield = forecast_yield
            div_source = "forecast"
            stats["forecast"] += 1
        else:
            div_yield = None
            div_source = status or "none"

        items[ticker] = {
            "ticker": ticker,
            "price": price,
            "trailing_dps": trailing,
            "trailing_yield_pct": trailing_yield,
            "forecast_yield_pct": forecast_yield,
            "forecast_dps_rub": fc.get("forecast_dps_rub"),
            "div_yield_pct": div_yield,
            "source": div_source,
            "iss_status": status,
            "note": fc.get("note") or "",
        }

    payload = {
        "as_of": as_of.isoformat(),
        "fetched_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "stats": stats,
        "items": items,
        "note": (
            "Див.% = сумма выплат ISS за 12м / цена; при soft-fail ISS — forecast из "
            "data/reference/dividend_forecast.csv. Не совет."
        ),
    }
    DERIVED.parent.mkdir(parents=True, exist_ok=True)
    DERIVED.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return payload


def ticker_sector_map(sector_stocks: dict[str, tuple]) -> dict[str, str]:
    out: dict[str, str] = {}
    for code, members in sector_stocks.items():
        for ticker, _short, _title in members:
            out[str(ticker).upper()] = code
    # алиасы / бумаги скринера вне канона RRG_SECTOR_STOCKS
    aliases = {
        "X5": "FIVE",
        "SNGSP": "SURG",
        "SNGS": "SURG",
        "TATN": "MOEXOG",
        "TATNP": "MOEXOG",
        "BANEP": "MOEXOG",
        "BANE": "MOEXOG",
        "RASP": "MOEXMM",
        "LSRG": "MOEXIT",
        "PIKK": "MOEXIT",
        "SMLT": "MOEXIT",
        "LENT": "MOEXCN",
        "TGKA": "MOEXEU",
        "MSNG": "MOEXEU",
    }
    for alias, target in aliases.items():
        if alias in out:
            continue
        if target in out:
            out[alias] = out[target]
        elif target.startswith("MOEX"):
            out[alias] = target
    if "FIVE" in out:
        out.setdefault("X5", out["FIVE"])
    return out


def compute_rrg_radar_metrics(rrg_payload: dict, rrg_js: Path | None = None) -> dict:
    """Фазы RRG + SCTR (tactical) для радара акций. Soft-fail → пустые карты."""
    import subprocess
    import tempfile

    empty = {"sector_phases": {}, "sctr": {"mode": "tactical", "sectors": {}, "tickers": {}}}
    js_path = rrg_js or (ROOT / "rrg-agent.js")
    if not js_path.exists():
        return empty
    try:
        with tempfile.TemporaryDirectory() as tmp:
            pack_path = Path(tmp) / "rrg.json"
            out_path = Path(tmp) / "radar_metrics.json"
            # Не сериализуем уже посчитанные метрики обратно в node.
            pack = {k: v for k, v in (rrg_payload or {}).items() if k not in ("sector_phases", "sctr")}
            pack_path.write_text(json.dumps(pack, ensure_ascii=False), encoding="utf-8")
            script = f"""
const fs = require("fs");
const vm = require("vm");
const pack = JSON.parse(fs.readFileSync({json.dumps(str(pack_path))}, "utf8"));
const sandbox = {{
  console, Math, Date, Number, String, Object, Array, JSON, Map, Set,
  parseInt, isNaN, setTimeout, clearTimeout,
}};
sandbox.window = sandbox;
sandbox.document = {{
  readyState: "complete",
  getElementById: () => null,
  querySelector: () => null,
  querySelectorAll: () => [],
  addEventListener: () => {{}},
}};
vm.createContext(sandbox);
vm.runInContext(fs.readFileSync({json.dumps(str(js_path))}, "utf8"), sandbox);
const RRG = sandbox.RrgAgent;
const scan = RRG.scanUniverse(pack) || {{}};
const phases = {{}};
for (const r of scan.rows || []) {{
  if (!r || !r.code) continue;
  const phase = r.qW || r.qD || r.qM || null;
  if (phase) phases[r.code] = phase;
}}
function slim(row, extra) {{
  if (!row) return null;
  const o = {{
    sctr: row.sctr == null ? null : Number(row.sctr),
    delta: row.delta == null ? null : Number(row.delta),
    verdict: row.verdict || null,
    trend: row.trend || null,
  }};
  if (extra) Object.assign(o, extra);
  return o;
}}
const secSctr = RRG.computeSctr(pack, "tactical") || {{}};
const sectors = {{}};
for (const r of secSctr.rows || []) {{
  if (!r || !r.code) continue;
  sectors[r.code] = slim(r);
}}
const tickers = {{}};
for (const [code, drill] of Object.entries(pack.drilldowns || {{}})) {{
  const res = RRG.computeSctr(drill, "tactical") || {{}};
  for (const r of res.rows || []) {{
    if (!r || !r.code) continue;
    tickers[r.code] = slim(r, {{ sector: code }});
  }}
}}
fs.writeFileSync(
  {json.dumps(str(out_path))},
  JSON.stringify({{ sector_phases: phases, sctr: {{ mode: "tactical", sectors, tickers }} }})
);
"""
            script_path = Path(tmp) / "scan.js"
            script_path.write_text(script, encoding="utf-8")
            subprocess.run(["node", str(script_path)], check=True, capture_output=True, timeout=90)
            return json.loads(out_path.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return empty


def compute_rrg_sector_phases(rrg_payload: dict, rrg_js: Path | None = None) -> dict[str, str]:
    """Обратная совместимость: только фазы секторов."""
    return compute_rrg_radar_metrics(rrg_payload, rrg_js).get("sector_phases") or {}
