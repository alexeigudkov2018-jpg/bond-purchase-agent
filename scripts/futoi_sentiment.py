"""AAII-РФ и NAAIM-РФ по открытым данным MOEX ISS.

AAII-РФ — доля лонгов физических лиц во фьючерсах MIX / MXI / IMOEXF.
NAAIM-РФ — доля лонгов юридических лиц плюс оборот индексных БПИФов к LQDT.

Основной источник — дневная таблица открытых позиций
`/iss/statistics/engines/futures/markets/forts/openpositions/{asset}`:
те же цифры, что на странице Мосбиржи «Открытые позиции», без задержки FUTOI.
Бесплатный FUTOI остаётся запасным срезом, если таблица недоступна.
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
# Таблица Мосбиржи агрегирует все серии актива. IMOEX здесь — вечный IMOEXF.
OPEN_ASSETS = (
    {"asset": "MIX", "label": "MIX", "front": "MIX", "fallback": "MXH7"},
    {"asset": "MXI", "label": "MXI", "front": "MXI", "fallback": "MMH7"},
    {"asset": "IMOEX", "label": "IMOEXF", "front": "IMOEX", "fallback": "IMOEXF"},
)
HISTORY_DAYS = 400
FUND_PCT_WINDOW = 60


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


def fetch_openpositions(asset: str, start: date, end: date) -> list[dict[str, Any]]:
    """Дневные открытые позиции физлиц и юрлиц по всем сериям актива.

    Длинный интервал режется на куски: полный год IMOEX иногда не успевает
    отдаться за один запрос и обрывает JSON.
    """
    rows: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    cursor = start
    while cursor <= end:
        chunk_end = min(end, cursor + timedelta(days=89))
        q = urllib.parse.urlencode(
            {
                "iss.meta": "off",
                "from": cursor.isoformat(),
                "till": chunk_end.isoformat(),
            }
        )
        url = (
            "https://iss.moex.com/iss/statistics/engines/futures/markets/forts/"
            f"openpositions/{asset}.json?{q}"
        )
        chunk = _table(_iss_json(url, timeout_s=70, attempts=4), "open_positions")
        if len(chunk) >= 1000:
            raise RuntimeError(f"{asset}: openpositions truncated at {len(chunk)} rows")
        for row in chunk:
            key = (str(row.get("tradedate") or ""), str(row.get("is_fiz")))
            if key in seen:
                continue
            seen.add(key)
            rows.append(row)
        cursor = chunk_end + timedelta(days=1)
    return rows


def latest_open_date(rows: list[dict[str, Any]]) -> str:
    dates = [str(r.get("tradedate") or "") for r in rows if r.get("tradedate")]
    return max(dates) if dates else ""


def split_open_day(rows: list[dict[str, Any]], day: str) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for row in rows:
        if str(row.get("tradedate") or "") != day:
            continue
        fiz = row.get("is_fiz")
        key = "FIZ" if str(fiz) in ("1", "1.0", "True", "true") else "YUR"
        out[key] = row
    return out


def imoex_closes(start: date, end: date) -> dict[str, float]:
    out: dict[str, float] = {}
    start_i = 0
    while start_i < 2000:
        q = urllib.parse.urlencode(
            {
                "iss.meta": "off",
                "from": start.isoformat(),
                "till": end.isoformat(),
                "start": start_i,
                "history.columns": "TRADEDATE,CLOSE,BOARDID",
            }
        )
        url = (
            "https://iss.moex.com/iss/history/engines/stock/markets/index/"
            f"securities/IMOEX.json?{q}"
        )
        rows = _table(_iss_json(url, timeout_s=70, attempts=4), "history")
        if not rows:
            break
        for row in rows:
            board = str(row.get("BOARDID") or "")
            if board and board != "SNDX":
                continue
            day = str(row.get("TRADEDATE") or "")
            close = _num(row.get("CLOSE"))
            if day and close is not None:
                out[day] = close
        if len(rows) < 100:
            break
        start_i += len(rows)
    return out


def trailing_percentile(series: list[float], idx: int, window: int = FUND_PCT_WINDOW) -> float | None:
    if idx < 0 or idx >= len(series):
        return None
    chunk = series[max(0, idx - window + 1) : idx + 1]
    return percentile_rank(chunk, series[idx])


def weighted_long_share(
    legs: list[dict[str, Any]], group: str
) -> float | None:
    long_n = 0.0
    gross_n = 0.0
    long_key = "fiz_long" if group == "FIZ" else "yur_long"
    short_key = "fiz_short" if group == "FIZ" else "yur_short"
    for leg in legs:
        notion = _num(leg.get("notional")) or 1.0
        long_v = abs(_num(leg.get(long_key)) or 0.0)
        short_v = abs(_num(leg.get(short_key)) or 0.0)
        gross = (long_v + short_v) * notion
        if gross <= 0:
            continue
        long_n += long_v * notion
        gross_n += gross
    if gross_n <= 0:
        return None
    return 100.0 * long_n / gross_n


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
        rows = _table(_iss_json(url, timeout_s=70, attempts=4), "history")
        if not rows:
            break
        for row in rows:
            board = str(row.get("BOARDID") or "")
            if board and board not in ("TQBR", "TQTF"):
                continue
            day = str(row.get("TRADEDATE") or "")
            val = _num(row.get("VALUE"))
            if day and val is not None and val > 0:
                # LQDT с 2026-06-22 торгуется на TQBR; не складываем две площадки.
                prev = out.get(day)
                out[day] = val if prev is None else max(prev, val)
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


def _notionals() -> dict[str, float]:
    out: dict[str, float] = {}
    for spec in OPEN_ASSETS:
        secid = resolve_front_secid(spec["front"], spec["fallback"])
        out[spec["asset"]] = contract_notional(secid) or 1.0
        out[spec["asset"] + "_secid"] = secid  # type: ignore[assignment]
    return out


def _legs_for_day(
    by_asset: dict[str, list[dict[str, Any]]],
    day: str,
    notionals: dict[str, float],
) -> list[dict[str, Any]]:
    legs = []
    for spec in OPEN_ASSETS:
        snap = split_open_day(by_asset.get(spec["asset"]) or [], day)
        fiz = snap.get("FIZ") or {}
        yur = snap.get("YUR") or {}
        if not fiz and not yur:
            continue
        legs.append(
            {
                "label": spec["label"],
                "asset": spec["asset"],
                "secid": notionals.get(spec["asset"] + "_secid") or spec["fallback"],
                "tradedate": day,
                "notional": notionals.get(spec["asset"]) or 1.0,
                "fiz_long_share": long_share(
                    _num(fiz.get("open_position_long")), _num(fiz.get("open_position_short"))
                ),
                "yur_long_share": long_share(
                    _num(yur.get("open_position_long")), _num(yur.get("open_position_short"))
                ),
                "fiz_long": _num(fiz.get("open_position_long")),
                "fiz_short": _num(fiz.get("open_position_short")),
                "yur_long": _num(yur.get("open_position_long")),
                "yur_short": _num(yur.get("open_position_short")),
                "fiz_long_num": _num(fiz.get("persons_long")),
                "fiz_short_num": _num(fiz.get("persons_short")),
                "yur_long_num": _num(yur.get("persons_long")),
                "yur_short_num": _num(yur.get("persons_short")),
                "fiz_long_chg": _num(fiz.get("oichange_long")),
                "fiz_short_chg": _num(fiz.get("oichange_short")),
                "yur_long_chg": _num(yur.get("oichange_long")),
                "yur_short_chg": _num(yur.get("oichange_short")),
            }
        )
    return legs


def build_from_openpositions(today: date) -> dict[str, Any]:
    start = today - timedelta(days=HISTORY_DAYS)
    errors: list[str] = []
    by_asset: dict[str, list[dict[str, Any]]] = {}
    for spec in OPEN_ASSETS:
        try:
            by_asset[spec["asset"]] = fetch_openpositions(spec["asset"], start, today)
        except Exception as exc:  # noqa: BLE001
            errors.append(f"{spec['label']}: {exc}")
            by_asset[spec["asset"]] = []
    dates = sorted(
        {
            str(row.get("tradedate") or "")
            for rows in by_asset.values()
            for row in rows
            if row.get("tradedate")
        }
    )
    if not dates:
        return {"ok": False, "errors": errors or ["openpositions empty"]}

    try:
        notionals = _notionals()
    except Exception as exc:  # noqa: BLE001
        errors.append(f"notional: {exc}")
        notionals = {spec["asset"]: 1.0 for spec in OPEN_ASSETS}

    fund_start = start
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
    missing_funds = [t for t in EQUITY_FUNDS if not equity_hist.get(t)]
    if not cash_hist:
        missing_funds.append(CASH_FUND)
    if missing_funds:
        errors.append("неполный ряд фондов: " + ", ".join(missing_funds))
        ratios = []
    else:
        ratios = fund_ratio_series(equity_hist, cash_hist)
    ratio_by_day = {day: val for day, val in ratios}
    ratio_days = [day for day, _ in ratios]
    ratio_vals = [val for _, val in ratios]

    try:
        closes = imoex_closes(start, today)
    except Exception as exc:  # noqa: BLE001
        errors.append(f"IMOEX: {exc}")
        closes = {}

    history = []
    last_ratio = None
    last_ratio_day = ""
    ratio_i = -1
    last_imoex_close: float | None = None
    for day in dates:
        legs = _legs_for_day(by_asset, day, notionals)
        aaii = weighted_long_share(legs, "FIZ")
        yur_share = weighted_long_share(legs, "YUR")
        while ratio_i + 1 < len(ratio_days) and ratio_days[ratio_i + 1] <= day:
            ratio_i += 1
            last_ratio = ratio_vals[ratio_i]
            last_ratio_day = ratio_days[ratio_i]
        fund_score = (
            trailing_percentile(ratio_vals, ratio_i) if ratio_i >= 0 else None
        )
        if yur_share is not None and fund_score is not None:
            naaim = 0.65 * yur_share + 0.35 * fund_score
        elif yur_share is not None:
            naaim = yur_share
        else:
            naaim = fund_score
        if aaii is None and naaim is None:
            continue
        imoex_px = closes.get(day)
        if imoex_px is not None:
            last_imoex_close = float(imoex_px)
        elif last_imoex_close is not None:
            imoex_px = last_imoex_close
        history.append(
            {
                "date": day,
                "imoex": imoex_px,
                "aaii": aaii,
                "naaim": naaim,
                "yur_long_share": yur_share,
                "fund_ratio": last_ratio,
                "fund_score": fund_score,
            }
        )

    if not history:
        return {"ok": False, "errors": errors or ["openpositions history empty"]}

    last = history[-1]
    as_of = str(last["date"])
    legs = _legs_for_day(by_asset, as_of, notionals)
    aaii = last.get("aaii")
    naaim = last.get("naaim")
    fund_ratio = last.get("fund_ratio")
    fund_score = last.get("fund_score")
    yur_share = last.get("yur_long_share")
    fund_as_of = last_ratio_day or (ratios[-1][0] if ratios else "")

    return {
        "ok": aaii is not None or naaim is not None,
        "source": "moex_openpositions",
        "as_of": as_of,
        "fund_as_of": fund_as_of,
        "built_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "delay_note": (
            "Цифры из дневной таблицы открытых позиций Мосбиржи "
            "(физлица и юрлица, все серии MIX, MXI и IMOEXF). "
            "Срез за последнюю опубликованную сессию."
        ),
        "aaii": {
            "value": aaii,
            "zone": aaii_zone(aaii if isinstance(aaii, float) else None),
            "label": "Физики",
            "what": "Доля лонгов физических лиц во фьючерсах MIX, MXI и IMOEXF.",
        },
        "naaim": {
            "value": naaim,
            "zone": naaim_zone(naaim if isinstance(naaim, float) else None),
            "label": "Институционалы",
            "what": "65% доли лонгов юрлиц в тех же фьючерсах и 35% перцентиля оборота SBMX+TMOS+EQMX к LQDT за 60 сессий.",
            "yur_long_share": yur_share,
            "fund_ratio": fund_ratio,
            "fund_score": fund_score,
        },
        "legs": legs,
        "history": history,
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


DIV_WING = 5
DIV_MIN_GAP = 8
DIV_MIN_SENSOR = 1.5


def local_extrema(values: list[float | None], *, kind: str, wing: int = DIV_WING) -> list[int]:
    out: list[int] = []
    n = len(values)
    for i in range(wing, n - wing):
        v = values[i]
        if v is None:
            continue
        window = values[i - wing : i + wing + 1]
        if any(x is None for x in window):
            continue
        nums = [float(x) for x in window]  # type: ignore[arg-type]
        if kind == "high" and float(v) >= max(nums) and float(v) > min(nums):
            out.append(i)
        elif kind == "low" and float(v) <= min(nums) and float(v) < max(nums):
            out.append(i)
    return out


def find_cross_divergences(history: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Дивергенции физиков и институционалов на соседних экстремумах физиков."""
    fiz = [_num(row.get("aaii")) for row in history]
    inst = [_num(row.get("naaim")) for row in history]
    marks: list[dict[str, Any]] = []

    def add_pairs(idxs: list[int], kind: str) -> None:
        for a, b in zip(idxs, idxs[1:]):
            if b - a < DIV_MIN_GAP:
                continue
            f1, f2 = fiz[a], fiz[b]
            n1, n2 = inst[a], inst[b]
            if f1 is None or f2 is None or n1 is None or n2 is None:
                continue
            if abs(f2 - f1) < DIV_MIN_SENSOR or abs(n2 - n1) < DIV_MIN_SENSOR:
                continue
            hit = (kind == "bear" and f2 > f1 and n2 < n1) or (kind == "bull" and f2 < f1 and n2 > n1)
            if not hit:
                continue
            marks.append(
                {
                    "kind": kind,
                    "i1": a,
                    "i2": b,
                    "date1": history[a].get("date"),
                    "date2": history[b].get("date"),
                    "fiz1": f1,
                    "fiz2": f2,
                    "inst1": n1,
                    "inst2": n2,
                }
            )

    add_pairs(local_extrema(fiz, kind="high"), "bear")
    add_pairs(local_extrema(fiz, kind="low"), "bull")
    marks.sort(key=lambda row: str(row.get("date2") or ""))
    return marks


def attach_divergences(payload: dict[str, Any] | None) -> dict[str, Any]:
    data = dict(payload or {})
    history = data.get("history") or []
    if not isinstance(history, list) or len(history) < 40:
        data["divergences"] = []
        return data
    data["divergences"] = find_cross_divergences(history)
    if isinstance(data.get("aaii"), dict):
        data["aaii"] = dict(data["aaii"])
        data["aaii"]["label"] = "Физики"
    if isinstance(data.get("naaim"), dict):
        data["naaim"] = dict(data["naaim"])
        data["naaim"]["label"] = "Институционалы"
    return data


def build_payload(today: date | None = None) -> dict[str, Any]:
    today = today or date.today()
    try:
        opened = build_from_openpositions(today)
    except Exception as exc:  # noqa: BLE001
        opened = {"ok": False, "errors": [f"openpositions: {exc}"]}
    if opened.get("ok"):
        if (opened.get("naaim") or {}).get("fund_ratio") is None:
            cached = load_cached()
            if (
                cached
                and cached.get("ok")
                and cached.get("as_of") == opened.get("as_of")
                and (cached.get("naaim") or {}).get("fund_ratio") is not None
            ):
                cached = dict(cached)
                cached["stale"] = True
                cached["errors"] = list(opened.get("errors") or []) + [
                    "funds: using cached ratio"
                ]
                return attach_divergences(cached)
        return attach_divergences(opened)
    cached = load_cached()
    if cached and cached.get("ok") and cached.get("source") == "moex_openpositions":
        cached = dict(cached)
        cached["stale"] = True
        cached["errors"] = list(opened.get("errors") or []) + ["openpositions: using cached table"]
        return attach_divergences(cached)
    fallback = build_from_futoi(today)
    if fallback.get("ok"):
        fallback["errors"] = list(opened.get("errors") or []) + list(fallback.get("errors") or [])
        fallback["source"] = "futoi_fallback"
    return attach_divergences(fallback if fallback.get("ok") else opened)


def build_from_futoi(today: date | None = None) -> dict[str, Any]:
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
            "label": "Физики",
            "what": "Доля лонгов физических лиц во фьючерсах MIX, MXI и IMOEXF.",
        },
        "naaim": {
            "value": naaim,
            "zone": naaim_zone(naaim),
            "label": "Институционалы",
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
