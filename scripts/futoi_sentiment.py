"""AAII-РФ и NAAIM-РФ по открытым данным MOEX ISS.

AAII-РФ — доля лонгов физических лиц во фьючерсах MIX / MXI / IMOEXF.
NAAIM-РФ — доля лонгов юридических лиц плюс оборот индексных БПИФов к LQDT.

Бесплатный FUTOI на ISS отдаёт данные с задержкой около 14 дней.
Скрипт берёт последнюю доступную дату и пишет её в payload.
"""
from __future__ import annotations

import json
import math
import subprocess
import urllib.parse
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DERIVED = ROOT / "data" / "derived"
OUT = DERIVED / "futoi_sentiment.json"

# FUTOI ticker → контракт для цены и стоимости шага.
INDEX_FUTURES = (
    {"futoi": "MX", "secid": "MXH7", "label": "MIX", "asset": "MIX"},
    {"futoi": "MM", "secid": "MMH7", "label": "MXI", "asset": "MXI"},
    {"futoi": "IMOEXF", "secid": "IMOEXF", "label": "IMOEXF", "asset": "IMOEX"},
)


def resolve_front_secid(asset: str, fallback: str) -> str:
    if asset == "IMOEX":
        return "IMOEXF"
    try:
        url = (
            "https://iss.moex.com/iss/engines/futures/markets/forts/securities.json"
            "?iss.meta=off&iss.only=securities&securities.columns=SECID,ASSETCODE,LASTTRADEDATE"
        )
        rows = _table(_iss_json(url), "securities")
    except Exception:  # noqa: BLE001
        return fallback
    today = date.today().isoformat()
    cands = []
    for row in rows:
        if str(row.get("ASSETCODE") or "") != asset:
            continue
        last = str(row.get("LASTTRADEDATE") or "")
        secid = str(row.get("SECID") or "")
        if secid and last >= today:
            cands.append((last, secid))
    if not cands:
        return fallback
    cands.sort()
    return cands[0][1]
EQUITY_FUNDS = ("SBMX", "TMOS", "EQMX")
CASH_FUND = "LQDT"
FREE_LAG_DAYS = 14
FUND_LOOKBACK_DAYS = 40

AAII_EUPHORIA = 75.0
AAII_PESSIMISM = 35.0
NAAIM_HIGH = 80.0
NAAIM_LOW = 40.0


def _num(v: Any) -> float | None:
    if v in (None, ""):
        return None
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(x):
        return None
    return x


def _iss_json(url: str, timeout_s: int = 40, attempts: int = 3) -> dict[str, Any]:
    tmp = Path(f"/tmp/futoi_sentiment_{abs(hash(url)) % 10**9}.json")
    last_err: Exception | None = None
    for i in range(max(1, attempts)):
        try:
            subprocess.run(
                ["curl", "-sk", "--max-time", str(timeout_s), "-o", str(tmp), url],
                check=True,
                timeout=timeout_s + 15,
            )
            if tmp.stat().st_size < 20:
                raise ValueError("empty ISS response")
            return json.loads(tmp.read_text(encoding="utf-8"))
        except Exception as exc:  # noqa: BLE001
            last_err = exc
            if i + 1 < attempts:
                import time

                time.sleep(0.7 * (i + 1))
    raise last_err or RuntimeError("ISS fetch failed")


def _table(data: dict[str, Any], block: str) -> list[dict[str, Any]]:
    blk = data.get(block) or {}
    cols = blk.get("columns") or []
    if cols and cols[0] == "ERROR_MESSAGE":
        return []
    rows = []
    for row in blk.get("data") or []:
        rows.append({cols[i]: row[i] if i < len(row) else None for i in range(len(cols))})
    return rows


def long_share(pos_long: float | None, pos_short: float | None) -> float | None:
    """Доля лонга в гросс-позиции, 0–100. pos_short на ISS отрицательный."""
    long_v = abs(pos_long or 0.0)
    short_v = abs(pos_short or 0.0)
    gross = long_v + short_v
    if gross <= 0:
        return None
    return 100.0 * long_v / gross


def aaii_zone(value: float | None) -> dict[str, str]:
    if value is None:
        return {"id": "na", "title": "нет данных", "hint": "Нет среза открытых позиций."}
    if value > AAII_EUPHORIA:
        return {
            "id": "euphoria",
            "title": "эйфория толпы",
            "hint": "Доля лонгов физиков выше 75%. Контртрендовый риск.",
        }
    if value < AAII_PESSIMISM:
        return {
            "id": "pessimism",
            "title": "пессимизм",
            "hint": "Доля лонгов физиков ниже 35%. Потенциал отскока.",
        }
    return {
        "id": "neutral",
        "title": "нейтрально",
        "hint": "Доля лонгов физиков между 35% и 75%.",
    }


def naaim_zone(value: float | None) -> dict[str, str]:
    if value is None:
        return {"id": "na", "title": "нет данных", "hint": "Нет среза экспозиции."}
    if value >= NAAIM_HIGH:
        return {
            "id": "high",
            "title": "высокая экспозиция",
            "hint": "Юрлица и фонды акций держат высокую долю риска.",
        }
    if value <= NAAIM_LOW:
        return {
            "id": "low",
            "title": "низкая экспозиция",
            "hint": "Юрлица и фонды акций держат низкую долю риска.",
        }
    return {
        "id": "mid",
        "title": "средняя экспозиция",
        "hint": "Экспозиция юрлиц и фондов между 40 и 80.",
    }


def latest_snapshot(rows: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    if not rows:
        return {}
    last_date = max(str(r.get("tradedate") or "") for r in rows)
    day = [r for r in rows if str(r.get("tradedate") or "") == last_date]
    last_time = max(str(r.get("tradetime") or "") for r in day)
    out: dict[str, dict[str, Any]] = {}
    for row in day:
        if str(row.get("tradetime") or "") != last_time:
            continue
        group = str(row.get("clgroup") or "")
        if group:
            out[group] = row
    return out


def contract_notional(secid: str) -> float | None:
    """Рублёвый номинал одного контракта: цена × стоимость пункта × лот."""
    url = (
        "https://iss.moex.com/iss/engines/futures/markets/forts/securities/"
        f"{secid}.json?iss.meta=off&iss.only=securities,marketdata"
        "&securities.columns=SECID,LOTVOLUME,STEPPRICE,MINSTEP"
        "&marketdata.columns=SECID,LAST,SETTLEPRICE,PREVSETTLEPRICE"
    )
    data = _iss_json(url)
    sec = (_table(data, "securities") or [{}])[0]
    md = (_table(data, "marketdata") or [{}])[0]
    px = None
    for key in ("LAST", "SETTLEPRICE", "PREVSETTLEPRICE"):
        px = _num(md.get(key))
        if px and px > 0:
            break
    step = _num(sec.get("STEPPRICE"))
    minst = _num(sec.get("MINSTEP"))
    lot = _num(sec.get("LOTVOLUME")) or 1.0
    if not px or not step or not minst or minst == 0:
        return None
    return px * (step / minst) * lot


def fetch_futoi(ticker: str, start: date, end: date) -> list[dict[str, Any]]:
    q = urllib.parse.urlencode(
        {"iss.meta": "off", "from": start.isoformat(), "till": end.isoformat()}
    )
    url = f"https://iss.moex.com/iss/analyticalproducts/futoi/securities/{ticker}.json?{q}"
    return _table(_iss_json(url), "futoi")


def free_window(today: date | None = None) -> tuple[date, date]:
    end = (today or date.today()) - timedelta(days=FREE_LAG_DAYS)
    start = end - timedelta(days=10)
    return start, end


def fund_turnover_history(secid: str, start: date, end: date) -> dict[str, float]:
    out: dict[str, float] = {}
    start_i = 0
    while start_i < 500:
        q = urllib.parse.urlencode(
            {
                "iss.meta": "off",
                "from": start.isoformat(),
                "till": end.isoformat(),
                "start": start_i,
                "history.columns": "TRADEDATE,VALUE,BOARDID",
            }
        )
        url = (
            "https://iss.moex.com/iss/history/engines/stock/markets/shares/"
            f"securities/{secid}.json?{q}"
        )
        rows = _table(_iss_json(url), "history")
        if not rows:
            break
        for row in rows:
            board = str(row.get("BOARDID") or "")
            if board and board not in ("TQBR", "TQTF"):
                continue
            day = str(row.get("TRADEDATE") or "")
            val = _num(row.get("VALUE"))
            if day and val is not None and val > 0:
                out[day] = out.get(day, 0.0) + val
        if len(rows) < 100:
            break
        start_i += len(rows)
    return out


def fund_ratio_series(
    equity: dict[str, dict[str, float]], cash: dict[str, float]
) -> list[tuple[str, float]]:
    equity_days: set[str] = set()
    for hist in equity.values():
        equity_days |= set(hist)
    days = sorted(set(cash) & equity_days)
    series = []
    for day in days:
        eq = sum(equity[t].get(day, 0.0) for t in equity)
        lq = cash.get(day) or 0.0
        if eq > 0 and lq > 0:
            series.append((day, eq / lq))
    return series


def percentile_rank(series: list[float], value: float) -> float | None:
    if not series:
        return None
    below = sum(1 for x in series if x <= value)
    return 100.0 * below / len(series)


def build_payload(today: date | None = None) -> dict[str, Any]:
    today = today or date.today()
    start, end = free_window(today)
    legs = []
    fiz_long_n = fiz_gross_n = 0.0
    yur_long_n = yur_gross_n = 0.0
    as_of = ""
    errors: list[str] = []

    for spec in INDEX_FUTURES:
        try:
            rows = fetch_futoi(spec["futoi"], start, end)
            snap = latest_snapshot(rows)
            if not snap:
                errors.append(f"{spec['label']}: пустой FUTOI")
                continue
            secid = resolve_front_secid(spec["asset"], spec["secid"])
            notion = contract_notional(secid) or 1.0
            fiz = snap.get("FIZ") or {}
            yur = snap.get("YUR") or {}
            tradedate = str((fiz or yur).get("tradedate") or "")
            if tradedate > as_of:
                as_of = tradedate
            fiz_share = long_share(_num(fiz.get("pos_long")), _num(fiz.get("pos_short")))
            yur_share = long_share(_num(yur.get("pos_long")), _num(yur.get("pos_short")))
            fiz_gross = (abs(_num(fiz.get("pos_long")) or 0) + abs(_num(fiz.get("pos_short")) or 0)) * notion
            yur_gross = (abs(_num(yur.get("pos_long")) or 0) + abs(_num(yur.get("pos_short")) or 0)) * notion
            if fiz_share is not None and fiz_gross > 0:
                fiz_long_n += fiz_gross * fiz_share / 100.0
                fiz_gross_n += fiz_gross
            if yur_share is not None and yur_gross > 0:
                yur_long_n += yur_gross * yur_share / 100.0
                yur_gross_n += yur_gross
            legs.append(
                {
                    "label": spec["label"],
                    "futoi": spec["futoi"],
                    "secid": secid,
                    "tradedate": tradedate,
                    "tradetime": str((fiz or yur).get("tradetime") or ""),
                    "notional": notion,
                    "fiz_long_share": fiz_share,
                    "yur_long_share": yur_share,
                    "fiz_long": _num(fiz.get("pos_long")),
                    "fiz_short": _num(fiz.get("pos_short")),
                    "yur_long": _num(yur.get("pos_long")),
                    "yur_short": _num(yur.get("pos_short")),
                }
            )
        except Exception as exc:  # noqa: BLE001
            errors.append(f"{spec['label']}: {exc}")

    aaii = (100.0 * fiz_long_n / fiz_gross_n) if fiz_gross_n > 0 else None
    yur_share = (100.0 * yur_long_n / yur_gross_n) if yur_gross_n > 0 else None

    fund_start = today - timedelta(days=FUND_LOOKBACK_DAYS)
    equity_hist: dict[str, dict[str, float]] = {}
    for ticker in EQUITY_FUNDS:
        try:
            equity_hist[ticker] = fund_turnover_history(ticker, fund_start, today)
        except Exception as exc:  # noqa: BLE001
            errors.append(f"{ticker}: {exc}")
            equity_hist[ticker] = {}
    try:
        cash_hist = fund_turnover_history(CASH_FUND, fund_start, today)
    except Exception as exc:  # noqa: BLE001
        errors.append(f"{CASH_FUND}: {exc}")
        cash_hist = {}
    ratios = fund_ratio_series(equity_hist, cash_hist)
    fund_ratio = ratios[-1][1] if ratios else None
    fund_score = percentile_rank([v for _, v in ratios], fund_ratio) if fund_ratio is not None else None
    fund_as_of = ratios[-1][0] if ratios else ""

    if yur_share is not None and fund_score is not None:
        naaim = 0.65 * yur_share + 0.35 * fund_score
    elif yur_share is not None:
        naaim = yur_share
    else:
        naaim = fund_score

    ok = aaii is not None or naaim is not None
    return {
        "ok": ok,
        "as_of": as_of,
        "fund_as_of": fund_as_of,
        "built_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "delay_note": (
            "Открытые позиции физлиц и юрлиц на ISS доступны с задержкой около 14 дней. "
            "Обороты фондов — по последней торговой сессии."
        ),
        "aaii": {
            "value": aaii,
            "zone": aaii_zone(aaii),
            "label": "AAII-РФ",
            "what": "Доля лонгов физических лиц во фьючерсах MIX, MXI и IMOEXF.",
        },
        "naaim": {
            "value": naaim,
            "zone": naaim_zone(naaim),
            "label": "NAAIM-РФ",
            "what": "65% доли лонгов юрлиц в тех же фьючерсах и 35% перцентиля оборота SBMX+TMOS+EQMX к LQDT.",
            "yur_long_share": yur_share,
            "fund_ratio": fund_ratio,
            "fund_score": fund_score,
        },
        "legs": legs,
        "funds": {
            "equity": list(EQUITY_FUNDS),
            "cash": CASH_FUND,
            "ratio": fund_ratio,
            "score": fund_score,
            "as_of": fund_as_of,
            "n": len(ratios),
        },
        "errors": errors,
        "disclaimer": "Материал не является индивидуальной инвестиционной рекомендацией (не ИИР).",
    }


def load_cached() -> dict[str, Any] | None:
    if not OUT.exists():
        return None
    try:
        data = json.loads(OUT.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return data if isinstance(data, dict) else None


def write_payload(payload: dict[str, Any] | None = None) -> Path:
    DERIVED.mkdir(parents=True, exist_ok=True)
    data = payload if payload is not None else build_payload()
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return OUT


if __name__ == "__main__":
    payload = build_payload()
    if not payload.get("ok"):
        cached = load_cached()
        if cached and cached.get("ok"):
            cached["stale"] = True
            payload = cached
    path = write_payload(payload)
    aaii = (payload.get("aaii") or {}).get("value")
    naaim = (payload.get("naaim") or {}).get("value")
    print(
        "ok",
        payload.get("ok"),
        "as_of",
        payload.get("as_of"),
        "AAII",
        None if aaii is None else round(aaii, 1),
        "NAAIM",
        None if naaim is None else round(naaim, 1),
        "→",
        path,
    )
    for err in payload.get("errors") or []:
        print("warn", err)
