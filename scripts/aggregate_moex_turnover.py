"""Дневные обороты Мосбиржи для Financial Velocity.

Берём history ISS по индексам (VALUE = оборот корзины, CAPITALIZATION = капа):
  IMOEX  → акции TQBR
  RGBITR → ОФЗ TQOB
  RUCBITR / RUCBTRNS → корп. TQCB
LQDT из prices_daily — прокси денежного рынка.

Полный обход всех бумаг борды не делаем: ISS отдаёт доску медленно, а VALUE индекса
уже агрегирован. Инкремент с последней даты в CSV.
"""

from __future__ import annotations

import csv
import json
import ssl
import time
import urllib.request
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLEAN = ROOT / "data" / "clean"
OUT_CSV = CLEAN / "moex_turnover_daily.csv"
PRICES = CLEAN / "prices_daily.csv"
ISS = "https://iss.moex.com/iss"
START = "2021-01-04"
UA = {"User-Agent": "bond-purchase-agent/turnover"}
INDEX_SPECS = (
    ("IMOEX", "imoex_value", "imoex_cap"),
    ("RGBITR", "rgbitr_value", None),
    ("RUCBITR", "rucbitr_value", None),
    ("RUCBTRNS", "rucbtrns_value", None),
    ("MCFTR", "mcftr_value", None),
)
COLS = [
    "date",
    "imoex_value",
    "imoex_cap",
    "rgbitr_value",
    "rucbitr_value",
    "rucbtrns_value",
    "mcftr_value",
    "lqdt_value",
    "tqbr_bn",
    "tqob_bn",
    "tqcb_bn",
    "mm_bn",
    "cap_bn",
    "total_bn",
    "source",
]


def _ssl() -> ssl.SSLContext:
    return ssl._create_unverified_context()


def _get(url: str, timeout: int = 22) -> bytes:
    last: Exception | None = None
    for attempt in range(2):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=timeout, context=_ssl()) as resp:
                return resp.read()
        except Exception as exc:  # noqa: BLE001
            last = exc
            time.sleep(0.3 * (attempt + 1))
    raise RuntimeError(f"ISS {url}: {last}")


def _iss_index_history(secid: str, start: str, end: str) -> list[dict[str, float | str]]:
    rows: list[dict[str, float | str]] = []
    offset = 0
    paths = (
        f"/history/engines/stock/markets/index/boards/SNDX/securities/{secid}",
        f"/history/engines/stock/markets/index/securities/{secid}",
    )
    path = paths[0]
    while offset <= 20000:
        url = (
            f"{ISS}{path}.json?from={start}&till={end}&start={offset}"
            "&iss.meta=off&history.columns=TRADEDATE,VALUE,CAPITALIZATION,CLOSE"
        )
        try:
            payload = json.loads(_get(url).decode("utf-8"))
        except Exception:
            if path == paths[0] and offset == 0:
                path = paths[1]
                continue
            raise
        block = payload.get("history") or {}
        cols = block.get("columns") or []
        chunk = block.get("data") or []
        if not chunk:
            if path == paths[0] and offset == 0:
                path = paths[1]
                continue
            break
        for item in chunk:
            rec = dict(zip(cols, item))
            stamp = str(rec.get("TRADEDATE") or "")[:10]
            if not stamp:
                continue
            rows.append(
                {
                    "date": stamp,
                    "value": _num(rec.get("VALUE")),
                    "cap": _num(rec.get("CAPITALIZATION")),
                    "close": _num(rec.get("CLOSE")),
                }
            )
        if len(chunk) < 100:
            break
        offset += 100
    return rows


def _num(v) -> float | None:
    if v is None or v == "":
        return None
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    return x if x == x else None  # NaN


def _lqdt_by_day(start: str) -> dict[str, float]:
    out: dict[str, float] = {}
    if not PRICES.exists():
        return out
    with PRICES.open(encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            ticker = (row.get("ticker") or "").upper()
            if ticker not in {"LQDT", "SBMM", "AKMM"}:
                continue
            d = (row.get("date") or "")[:10]
            if d < start:
                continue
            try:
                vol = float(row.get("volume_rub") or 0)
            except (TypeError, ValueError):
                vol = 0.0
            if vol > 0:
                out[d] = out.get(d, 0.0) + vol
    return out


def _load_existing() -> dict[str, dict[str, str]]:
    if not OUT_CSV.exists():
        return {}
    by_date: dict[str, dict[str, str]] = {}
    with OUT_CSV.open(encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            d = (row.get("date") or "")[:10]
            if d:
                by_date[d] = row
    return by_date


def _last_date(existing: dict[str, dict[str, str]]) -> str:
    if not existing:
        return ""
    return max(existing)


def ensure_turnover(*, start: str | None = None, end: str | None = None) -> Path:
    """Инкремент CSV. start по умолчанию — день после последней строки или 2021-01-04."""
    CLEAN.mkdir(parents=True, exist_ok=True)
    existing = _load_existing()
    end = end or date.today().isoformat()
    last = _last_date(existing)
    if start:
        fetch_from = start
    elif last:
        nxt = date.fromisoformat(last) + timedelta(days=1)
        fetch_from = nxt.isoformat()
    else:
        fetch_from = START
    if fetch_from > end:
        return OUT_CSV

    by_date: dict[str, dict[str, float]] = {}
    sources: dict[str, set[str]] = {}
    for secid, value_key, cap_key in INDEX_SPECS:
        try:
            rows = _iss_index_history(secid, fetch_from, end)
        except Exception as exc:  # noqa: BLE001
            print(f"turnover {secid}: skip ({exc})")
            continue
        for rec in rows:
            d = str(rec["date"])
            slot = by_date.setdefault(d, {})
            val = rec.get("value")
            if val is not None:
                slot[value_key] = float(val)
            if cap_key and rec.get("cap") is not None:
                slot[cap_key] = float(rec["cap"])  # type: ignore[arg-type]
            sources.setdefault(d, set()).add(secid)
        print(f"turnover {secid}: {len(rows)} days")

    lqdt = _lqdt_by_day(fetch_from)
    for d, vol in lqdt.items():
        by_date.setdefault(d, {})["lqdt_value"] = vol
        sources.setdefault(d, set()).add("LQDT")

    for d, slot in by_date.items():
        tqbr = (slot.get("imoex_value") or 0) / 1e9
        tqob = (slot.get("rgbitr_value") or 0) / 1e9
        tqcb = ((slot.get("rucbitr_value") or slot.get("rucbtrns_value") or 0)) / 1e9
        mm = (slot.get("lqdt_value") or 0) / 1e9
        cap = (slot.get("imoex_cap") or 0) / 1e9
        slot["tqbr_bn"] = tqbr
        slot["tqob_bn"] = tqob
        slot["tqcb_bn"] = tqcb
        slot["mm_bn"] = mm
        slot["cap_bn"] = cap
        slot["total_bn"] = tqbr + tqob + tqcb + mm

    merged = dict(existing)
    for d, slot in by_date.items():
        row = {c: merged.get(d, {}).get(c, "") for c in COLS}
        row["date"] = d
        row["source"] = "+".join(sorted(sources.get(d) or ["iss"]))
        for key in COLS:
            if key in ("date", "source"):
                continue
            if key in slot and slot[key] is not None:
                val = slot[key]
                row[key] = f"{val:.6f}" if isinstance(val, float) else str(val)
        merged[d] = row

    ordered = [merged[k] for k in sorted(merged)]
    with OUT_CSV.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=COLS, extrasaction="ignore")
        w.writeheader()
        w.writerows(ordered)
    print(f"moex_turnover_daily: {len(ordered)} days → {OUT_CSV}")
    return OUT_CSV


def monthly_from_csv() -> dict[str, dict[str, float]]:
    """Сумма оборотов за месяц, капа — последняя точка месяца."""
    path = OUT_CSV if OUT_CSV.exists() else ensure_turnover()
    months: dict[str, dict[str, float]] = {}
    if not path.exists():
        return months
    with path.open(encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            d = (row.get("date") or "")[:10]
            if len(d) < 7:
                continue
            m = d[:7]
            acc = months.setdefault(
                m,
                {
                    "tqbr_bn": 0.0,
                    "tqob_bn": 0.0,
                    "tqcb_bn": 0.0,
                    "mm_bn": 0.0,
                    "total_bn": 0.0,
                    "cap_bn": 0.0,
                },
            )
            for key in ("tqbr_bn", "tqob_bn", "tqcb_bn", "mm_bn", "total_bn"):
                try:
                    acc[key] += float(row.get(key) or 0)
                except (TypeError, ValueError):
                    pass
            try:
                cap = float(row.get("cap_bn") or 0)
            except (TypeError, ValueError):
                cap = 0.0
            if cap > 0:
                acc["cap_bn"] = cap
    return months


def main() -> int:
    ensure_turnover()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
