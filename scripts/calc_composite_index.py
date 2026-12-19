"""Авторский Композитный Макро-Рыночный Индекс РФ (0–100).

Собирает доступные даты 2021–2026, нормирует блоки без заглядывания вперёд
и пишет data/derived/composite_index.json. Любой источник — soft-fail:
нет ряда → блок перенормируется, при полном сбое остаётся прошлый кэш.
"""
from __future__ import annotations

import csv
import json
import math
import os
import statistics
import subprocess
import tempfile
import urllib.parse
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
CLEAN = ROOT / "data" / "clean"
DATA = ROOT / "data"
DERIVED = DATA / "derived"
CACHE = DERIVED / "composite_index.json"
RUSFAR_CACHE = DERIVED / "rusfar_daily.csv"

START = "2021-01-01"
END = "2026-12-31"
DEFAULT_WEIGHTS = {
    "liquidity": 0.30,
    "valuation": 0.25,
    "breadth": 0.25,
    "commodity": 0.10,
    "sentiment": 0.10,
}
BLOCK_TITLES = {
    "liquidity": "Ликвидность и ставки",
    "valuation": "Оценка и долг",
    "breadth": "Ширина и импульс",
    "commodity": "Сырьё и валюта",
    "sentiment": "Сентимент и фандинг",
}
MIN_OBS = 40
WINDOW = 252


def _num(v: Any) -> float | None:
    if v in (None, ""):
        return None
    try:
        if isinstance(v, str):
            v = v.replace(",", ".").replace("\xa0", "").replace(" ", "").strip()
        x = float(v)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(x):
        return None
    return x


def _curl(url: str, *, timeout_s: int = 40) -> bytes:
    tmp = Path(tempfile.mkstemp(prefix="composite_", suffix=".bin")[1])
    cmd = ["curl", "-sk", "--max-time", str(timeout_s), "-o", str(tmp), url]
    try:
        subprocess.run(cmd, check=True, timeout=timeout_s + 15)
        raw = tmp.read_bytes()
        if len(raw) < 20:
            raise ValueError("empty response")
        return raw
    finally:
        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            pass


def load_json(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return data if isinstance(data, dict) else None


def read_csv(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        return []
    try:
        with path.open(encoding="utf-8", newline="") as fh:
            return list(csv.DictReader(fh))
    except OSError:
        return []


def load_index(secid: str, *paths: Path) -> list[tuple[str, float]]:
    by: dict[str, float] = {}
    for path in paths:
        for row in read_csv(path):
            if (row.get("index") or "").upper() != secid.upper():
                continue
            d = (row.get("date") or "")[:10]
            v = _num(row.get("close"))
            if d and v is not None and START <= d <= END:
                by[d] = v
    return sorted(by.items())


def load_candle(ticker: str) -> list[tuple[str, float]]:
    by: dict[str, float] = {}
    for row in read_csv(CLEAN / "candles_extra_daily.csv"):
        t = (row.get("ticker") or row.get("secid") or "").upper()
        if t != ticker.upper():
            continue
        d = (row.get("date") or "")[:10]
        v = _num(row.get("close"))
        if d and v is not None and START <= d <= END:
            by[d] = v
    return sorted(by.items())


def chart_series(payload: dict[str, Any] | None, indicator_id: str, key: str = "series") -> list[tuple[str, float]]:
    if not payload:
        return []
    for ind in payload.get("indicators") or []:
        if not isinstance(ind, dict) or ind.get("id") != indicator_id:
            continue
        chart = ind.get("chart") or {}
        rows = chart.get(key) or chart.get("bars") or []
        out: list[tuple[str, float]] = []
        for row in rows:
            if not isinstance(row, dict):
                continue
            d = str(row.get("d") or row.get("month") or "")[:10]
            v = _num(row.get("v"))
            if d and v is not None:
                out.append((d, v))
        out.sort()
        return out
    return []


def asof_map(series: list[tuple[str, float]]) -> dict[str, float]:
    return {d: v for d, v in series}


def forward_fill(dates: list[str], series: list[tuple[str, float]]) -> list[float | None]:
    pts = sorted(series)
    out: list[float | None] = []
    j = 0
    last: float | None = None
    for d in dates:
        while j < len(pts) and pts[j][0] <= d:
            last = pts[j][1]
            j += 1
        out.append(last)
    return out


def month_key(stamp: str) -> str:
    return stamp[:7]


def next_month(month: str) -> str:
    y, m = int(month[:4]), int(month[5:7])
    if m == 12:
        return f"{y + 1}-01"
    return f"{y}-{m + 1:02d}"


def monthly_to_daily_lagged(monthly: list[tuple[str, float]]) -> list[tuple[str, float]]:
    """Месячная статистика доступна со следующего месяца (без заглядывания)."""
    out: list[tuple[str, float]] = []
    for month, value in monthly:
        stamp = month[:7]
        if len(stamp) < 7:
            continue
        out.append((next_month(stamp) + "-01", value))
    out.sort()
    return out


def trailing_percentile(values: list[float | None], *, invert: bool = False) -> list[float | None]:
    """Доля наблюдений окна ≤ текущего, шкала 0–100. Только прошлое и текущее."""
    out: list[float | None] = []
    buf: list[float] = []
    for v in values:
        if v is None or not math.isfinite(v):
            out.append(None)
            continue
        buf.append(v)
        window = buf[-WINDOW:]
        if len(window) < MIN_OBS:
            out.append(None)
            continue
        rank = sum(1 for x in window if x <= v) / len(window)
        score = 100.0 * rank
        if invert:
            score = 100.0 - score
        out.append(round(score, 2))
    return out


def mean_available(parts: list[float | None]) -> float | None:
    xs = [x for x in parts if x is not None]
    if not xs:
        return None
    return round(sum(xs) / len(xs), 2)


def regime_of(value: float | None) -> str:
    if value is None:
        return "na"
    if value > 65:
        return "bull"
    if value < 35:
        return "bear"
    return "neutral"


def regime_label(code: str) -> str:
    return {
        "bull": "Бычий макро-режим",
        "neutral": "Нейтральный режим",
        "bear": "Защитный режим",
        "na": "Нет данных",
    }.get(code, "Нет данных")


def regime_action(code: str) -> str:
    return {
        "bull": "Попутный ветер для акций.",
        "neutral": "Избирательные покупки / баланс.",
        "bear": "Макро-давление, приоритет ОФЗ.",
        "na": "Недостаточно рядов для режима.",
    }.get(code, "")


def sma_series(values: list[float | None], n: int = 20) -> list[float | None]:
    out: list[float | None] = []
    buf: list[float] = []
    for v in values:
        if v is None:
            out.append(None)
            buf = []
            continue
        buf.append(v)
        if len(buf) < n:
            out.append(None)
        else:
            out.append(round(sum(buf[-n:]) / n, 2))
    return out


def weighted_composite(
    blocks: dict[str, float | None],
    weights: dict[str, float] | None = None,
) -> float | None:
    w = weights or DEFAULT_WEIGHTS
    num = 0.0
    den = 0.0
    for key, weight in w.items():
        score = blocks.get(key)
        if score is None or weight is None or weight <= 0:
            continue
        num += float(weight) * float(score)
        den += float(weight)
    if den <= 0:
        return None
    return round(num / den, 2)


def rebase_stress(gov: list[tuple[str, float]], credit: list[tuple[str, float]]) -> list[tuple[str, float]]:
    """stress = rebase(RGBITR / credit TR); рост = расширение спреда."""
    g = dict(gov)
    c = dict(credit)
    dates = sorted(set(g) & set(c))
    raw: list[tuple[str, float]] = []
    for d in dates:
        if c[d]:
            raw.append((d, g[d] / c[d]))
    if not raw or raw[0][1] == 0:
        return []
    base = raw[0][1]
    return [(d, 100.0 * v / base) for d, v in raw]


def ofz_median_yield(lo: float, hi: float) -> list[tuple[str, float]]:
    by: dict[str, list[float]] = {}
    for row in read_csv(CLEAN / "ofz_daily.csv"):
        sec = (row.get("secid") or "").upper()
        if sec.startswith("SU520"):
            continue
        d = (row.get("date") or "")[:10]
        mat = (row.get("maturity") or "")[:10]
        y = _num(row.get("ytm"))
        if not d or not mat or y is None or y <= 0:
            continue
        try:
            years = (date.fromisoformat(mat) - date.fromisoformat(d)).days / 365.25
        except ValueError:
            continue
        if lo <= years <= hi:
            by.setdefault(d, []).append(y)
    return sorted((d, float(statistics.median(vs))) for d, vs in by.items() if vs)


def kbd_series(tenor: str, lo: float, hi: float) -> list[tuple[str, float]]:
    proxy = dict(ofz_median_yield(lo, hi))
    for row in read_csv(CLEAN / "ofz_curve_daily.csv"):
        d = (row.get("date") or "")[:10]
        v = _num(row.get(tenor))
        if d and v is not None:
            proxy[d] = v
    return sorted(proxy.items())


def load_rusfar_cache() -> list[tuple[str, float]]:
    out: list[tuple[str, float]] = []
    for row in read_csv(RUSFAR_CACHE):
        d = (row.get("date") or "")[:10]
        v = _num(row.get("close"))
        if d and v is not None:
            out.append((d, v))
    out.sort()
    return out


def fetch_rusfar_history() -> list[tuple[str, float]]:
    out: list[tuple[str, float]] = []
    start = 0
    while start <= 4000:
        q = urllib.parse.urlencode(
            {
                "from": "2021-01-01",
                "till": "2026-12-31",
                "iss.meta": "off",
                "history.columns": "TRADEDATE,CLOSE",
                "start": start,
            }
        )
        url = (
            "https://iss.moex.com/iss/history/engines/stock/markets/index/securities/"
            f"RUSFAR.json?{q}"
        )
        data = json.loads(_curl(url, timeout_s=30))
        rows = (data.get("history") or {}).get("data") or []
        if not rows:
            break
        for row in rows:
            if len(row) < 2:
                continue
            d, px = str(row[0])[:10], _num(row[1])
            if d and px is not None:
                out.append((d, px))
        if len(rows) < 100:
            break
        start += len(rows)
    by = {d: v for d, v in out}
    return sorted(by.items())


def rusfar_series(errors: list[str], sources: dict[str, str]) -> list[tuple[str, float]]:
    local = load_index(
        "RUSFAR",
        CLEAN / "indices_daily.csv",
        CLEAN / "indices_rotation_daily.csv",
    )
    cached = load_rusfar_cache()
    merged = dict(cached)
    merged.update(dict(local))
    if os.environ.get("COMPOSITE_OFFLINE") == "1" and len(merged) >= 60:
        sources["rusfar"] = f"cache/local n={len(merged)}"
        return sorted(merged.items())
    if len(merged) < 200 and os.environ.get("COMPOSITE_OFFLINE") != "1":
        try:
            remote = fetch_rusfar_history()
            if len(remote) > len(merged):
                merged.update(dict(remote))
                DERIVED.mkdir(parents=True, exist_ok=True)
                with RUSFAR_CACHE.open("w", encoding="utf-8", newline="") as fh:
                    w = csv.writer(fh)
                    w.writerow(["date", "close"])
                    for d, v in sorted(merged.items()):
                        w.writerow([d, v])
                sources["rusfar"] = f"ISS+cache n={len(merged)}"
                return sorted(merged.items())
        except Exception as exc:  # noqa: BLE001
            errors.append(f"rusfar: {exc}")
    sources["rusfar"] = f"local/cache n={len(merged)}"
    return sorted(merged.items())


def monthly_from_pairs(rows: list[dict[str, Any]], month_key_name: str, value_key: str) -> list[tuple[str, float]]:
    out: list[tuple[str, float]] = []
    for row in rows:
        m = str(row.get(month_key_name) or "")[:7]
        v = _num(row.get(value_key))
        if m and v is not None:
            out.append((m, v))
    out.sort()
    return out


def fetch_cpi_long() -> list[tuple[str, float]]:
    """ИПЦ г/г с 2020 года: штатный загрузчик Ярдени режет окно ~30 месяцами."""
    import re

    url = (
        "https://www.cbr.ru/hd_base/infl/?UniDbQuery.Posted=True"
        "&UniDbQuery.From=01.01.2020&UniDbQuery.To=31.12.2026"
    )
    raw = _curl(url, timeout_s=35).decode("utf-8", errors="ignore")
    out: list[tuple[str, float]] = []
    for m in re.finditer(
        r"(\d{2})\.(\d{4})\s*</td>\s*<td[^>]*>\s*([^<]+)\s*</td>\s*<td[^>]*>\s*([^<]+)",
        raw,
        flags=re.I,
    ):
        month = f"{m.group(2)}-{m.group(1)}"
        cpi = _num(m.group(4))
        if cpi is not None:
            out.append((month, cpi))
    by = {m: v for m, v in out}
    return sorted(by.items())


def load_macro_inputs(errors: list[str], sources: dict[str, str]) -> dict[str, list[tuple[str, float]]]:
    yardeni = load_json(DATA / "yardeni_macro.json") or load_json(DERIVED / "yardeni_macro.json")
    pulse = load_json(DATA / "macro_pulse.json") or load_json(DERIVED / "macro_pulse.json")
    m2 = monthly_from_pairs((yardeni or {}).get("history", {}).get("m2") or [], "month", "m2_yoy")
    cpi = monthly_from_pairs((yardeni or {}).get("history", {}).get("cpi") or [], "month", "cpi_yoy")
    fountain = chart_series(yardeni, "money_fountain", "bars")
    impulse = chart_series(pulse, "credit_impulse", "bars")
    dollar = chart_series(pulse, "dollarization", "series")
    sources["m2_cache"] = f"n={len(m2)}"
    sources["cpi_cache"] = f"n={len(cpi)}"
    sources["impulse_cache"] = f"n={len(impulse)}"
    sources["dollar_cache"] = f"n={len(dollar)}"

    if os.environ.get("COMPOSITE_OFFLINE") != "1":
        try:
            from scripts.fetch_yardeni_macro import fetch_cpi_history_html, fetch_m2_yoy_xlsx

            remote_m2 = monthly_from_pairs(fetch_m2_yoy_xlsx(), "month", "m2_yoy")
            if len(remote_m2) > len(m2):
                m2 = remote_m2
                sources["m2_cache"] = f"cbr n={len(m2)}"
        except Exception as exc:  # noqa: BLE001
            errors.append(f"m2: {exc}")
        try:
            from scripts.fetch_yardeni_macro import fetch_cpi_history_html

            remote_cpi = monthly_from_pairs(fetch_cpi_history_html(), "month", "cpi_yoy")
            if len(remote_cpi) > len(cpi):
                cpi = remote_cpi
                sources["cpi_cache"] = f"cbr n={len(cpi)}"
        except Exception as exc:  # noqa: BLE001
            errors.append(f"cpi: {exc}")
        try:
            long_cpi = fetch_cpi_long()
            if len(long_cpi) > len(cpi):
                cpi = long_cpi
                sources["cpi_cache"] = f"cbr-long n={len(cpi)}"
        except Exception as exc:  # noqa: BLE001
            errors.append(f"cpi_long: {exc}")
        try:
            from scripts.fetch_macro_pulse import (
                fetch_corp_debt_levels,
                fetch_m2_m2x_levels,
                fetch_retail_debt_levels,
                merge_credit_levels,
                yoy_and_impulse,
            )

            corp: list[tuple[str, float]] = []
            retail: list[tuple[str, float]] = []
            try:
                corp = fetch_corp_debt_levels()
            except Exception as exc:  # noqa: BLE001
                errors.append(f"corp_debt: {exc}")
            try:
                retail = fetch_retail_debt_levels(months=72)
            except Exception as exc:  # noqa: BLE001
                errors.append(f"retail_debt: {exc}")
            levels = merge_credit_levels(corp, retail)
            remote_imp = yoy_and_impulse(levels)
            if len(remote_imp) > len(impulse):
                impulse = remote_imp
                sources["impulse_cache"] = f"cbr n={len(impulse)}"
            try:
                m2x = fetch_m2_m2x_levels()
                remote_fx = [
                    (str(r.get("month"))[:7], float(r["fx_share"]))
                    for r in m2x
                    if r.get("fx_share") is not None and r.get("month")
                ]
                if len(remote_fx) > len(dollar):
                    dollar = remote_fx
                    sources["dollar_cache"] = f"cbr n={len(dollar)}"
            except Exception as exc:  # noqa: BLE001
                errors.append(f"dollarization: {exc}")
        except Exception as exc:  # noqa: BLE001
            errors.append(f"macro_extend: {exc}")

    fountain_m = [(d[:7], v) for d, v in fountain]
    if m2 and cpi:
        cpi_map = dict(cpi)
        built = [(m, v - cpi_map[m]) for m, v in m2 if m in cpi_map]
        if len(built) >= len(fountain_m):
            fountain_m = built
    return {
        "fountain": fountain_m,
        "impulse": [(d[:7], v) for d, v in impulse],
        "dollar": [(d[:7], v) for d, v in dollar],
        "m2": m2,
        "cpi": cpi,
    }


def brent_rub_daily() -> list[tuple[str, float]]:
    monthly: list[tuple[str, float]] = []
    for row in read_csv(CLEAN / "macro_monthly.csv"):
        month = (row.get("month") or "")[:7]
        brent = _num(row.get("brent_avg") or row.get("brent_last"))
        usd = _num(row.get("usdrub"))
        if month and brent and usd and "2020-12" <= month <= "2026-12":
            monthly.append((month + "-15", brent * usd))
    daily_br = load_candle("BR")
    usd = load_candle("USDRUBF")
    usd_map = dict(usd)
    daily: list[tuple[str, float]] = []
    for d, px in daily_br:
        u = usd_map.get(d)
        if u is None:
            prev = [x for x in usd if x[0] <= d]
            u = prev[-1][1] if prev else None
        if u and px:
            daily.append((d, px * u))
    # Месячный Brent×USD закрывает 2021–2025, дневные свечи перекрывают хвост.
    return sorted({**dict(monthly), **dict(daily)}.items())


def densify_monthly_points(series: list[tuple[str, float]], dates: list[str]) -> list[tuple[str, float]]:
    if not series or not dates:
        return series
    filled = forward_fill(dates, series)
    return [(d, v) for d, v in zip(dates, filled) if v is not None]


def boom_bust_series(brent_rub: list[tuple[str, float]], cpi_monthly: list[tuple[str, float]]) -> list[tuple[str, float]]:
    mm = dict(load_index("MOEXMM", CLEAN / "indices_daily.csv"))
    br = dict(brent_rub)
    dates = sorted(set(mm) & set(br))
    if len(dates) < 30:
        basket = load_index("MOEXMM", CLEAN / "indices_daily.csv")
    else:
        mm0 = mm[dates[0]] or 1.0
        br0 = br[dates[0]] or 1.0
        basket = [(d, 0.5 * (100.0 * mm[d] / mm0) + 0.5 * (100.0 * br[d] / br0)) for d in dates]
    if not cpi_monthly or not basket:
        return basket
    # CPI index from yoy, lagged monthly, then ffill onto basket dates.
    level = 100.0
    cpi_idx: list[tuple[str, float]] = []
    for month, yoy in sorted(cpi_monthly):
        level *= (1.0 + yoy / 100.0) ** (1.0 / 12.0)
        cpi_idx.append((next_month(month) + "-01", level))
    filled = forward_fill([d for d, _ in basket], cpi_idx)
    real: list[tuple[str, float]] = []
    for (d, v), c in zip(basket, filled):
        if c and c > 0:
            real.append((d, 100.0 * v / c))
        else:
            real.append((d, v))
    return real


def median_pe() -> float | None:
    yardeni = load_json(DATA / "yardeni_macro.json") or {}
    for ind in yardeni.get("indicators") or []:
        if isinstance(ind, dict) and ind.get("id") == "fed_model":
            pe = _num(ind.get("pe_median"))
            if pe:
                return pe
    path = DATA / "fundamentals.csv"
    pes: list[float] = []
    for row in read_csv(path):
        pe = _num(row.get("pe"))
        if pe is not None and 1.0 <= pe <= 80.0:
            pes.append(pe)
    if not pes:
        return None
    return float(statistics.median(pes))


def fed_spread_series(imoex: list[tuple[str, float]], kbd10: list[tuple[str, float]], pe_now: float | None) -> list[tuple[str, float]]:
    """E/P путь терминала: pe_t ≈ pe_now × IMOEX_now / IMOEX_t, минус КБД 10Y."""
    if not pe_now or pe_now <= 0 or not imoex or not kbd10:
        return []
    im_now = imoex[-1][1]
    kmap_dates = [d for d, _ in kbd10]
    kvals = [v for _, v in kbd10]
    out: list[tuple[str, float]] = []
    j = 0
    last_k: float | None = None
    for d, px in imoex:
        while j < len(kmap_dates) and kmap_dates[j] <= d:
            last_k = kvals[j]
            j += 1
        if last_k is None or not px or not im_now:
            continue
        pe_t = pe_now * (im_now / px)
        if pe_t <= 0:
            continue
        out.append((d, 100.0 / pe_t - last_k))
    return out


def bpi_series() -> list[tuple[str, float]]:
    payload = load_json(DERIVED / "bullish_percent.json") or load_json(DATA / "bullish_percent.json")
    market = (payload or {}).get("market") or {}
    series = market.get("series") or {}
    dates = series.get("dates") or []
    vals = series.get("bpi") or []
    out: list[tuple[str, float]] = []
    for d, v in zip(dates, vals):
        num = _num(v)
        if d and num is not None:
            out.append((str(d)[:10], num))
    return out


def breadth_ratio() -> list[tuple[str, float]]:
    sm = dict(load_index("MCXSM", CLEAN / "breadth_indices_daily.csv", CLEAN / "indices_daily.csv"))
    bc = dict(load_index("MOEXBC", CLEAN / "breadth_indices_daily.csv", CLEAN / "indices_daily.csv"))
    out = []
    for d in sorted(set(sm) & set(bc)):
        if bc[d]:
            out.append((d, sm[d] / bc[d]))
    return out


def rai_imoex() -> list[tuple[str, float]]:
    out: list[tuple[str, float]] = []
    for row in read_csv(DERIVED / "rai_daily.csv"):
        if (row.get("index") or "") != "IMOEX":
            continue
        d = (row.get("date") or "")[:10]
        v = _num(row.get("rai"))
        if d and v is not None:
            out.append((d, v))
    out.sort()
    return out


def rai_inverse_speed(rai: list[tuple[str, float]], lookback: int = 20) -> list[tuple[str, float]]:
    """Обратная скорость падения RAI: −ΔRAI за lookback. Падение RAI → выше балл."""
    out: list[tuple[str, float]] = []
    for i in range(lookback, len(rai)):
        d, v = rai[i]
        prev = rai[i - lookback][1]
        out.append((d, -(v - prev)))
    return out


def key_rate_map() -> dict[str, float]:
    events = []
    for row in read_csv(CLEAN / "key_rate_events.csv"):
        d = (row.get("date") or "")[:10]
        v = _num(row.get("rate_new"))
        if d and v is not None:
            events.append((d, v))
    events.sort()
    monthly = []
    for row in read_csv(CLEAN / "macro_monthly.csv"):
        m = (row.get("month") or "")[:7]
        v = _num(row.get("key_rate"))
        if m and v is not None:
            monthly.append((m + "-01", v))
    monthly.sort()
    return {"events": events, "monthly": monthly}  # type: ignore[return-value]


def lei_series(imoex: list[tuple[str, float]]) -> list[tuple[str, float]]:
    """Упрощённый Российский LEI: −ставка, +наклон 10–2, +RGBI, +IMOEX, −USD/RUB."""
    if len(imoex) < 80:
        return []
    dates = [d for d, _ in imoex]
    rgbi = forward_fill(dates, load_index("RGBI", CLEAN / "indices_daily.csv"))
    im = [v for _, v in imoex]
    k2 = forward_fill(dates, kbd_series("t_2y", 1.6, 2.6))
    k10 = forward_fill(dates, kbd_series("t_10y", 8.5, 11.5))
    usd_m = []
    for row in read_csv(CLEAN / "macro_monthly.csv"):
        m = (row.get("month") or "")[:7]
        v = _num(row.get("usdrub"))
        if m and v:
            usd_m.append((m + "-15", v))
    usd_daily = load_candle("USDRUBF")
    usd = forward_fill(dates, sorted(usd_m + usd_daily))
    rate_pack = key_rate_map()
    events: list[tuple[str, float]] = rate_pack["events"]  # type: ignore[assignment]
    monthly: list[tuple[str, float]] = rate_pack["monthly"]  # type: ignore[assignment]
    rate = forward_fill(dates, sorted(monthly + events))

    def z_expanding(vals: list[float | None], sign: float) -> list[float | None]:
        out: list[float | None] = []
        buf: list[float] = []
        for v in vals:
            if v is None:
                out.append(None)
                continue
            buf.append(v)
            if len(buf) < 60:
                out.append(None)
                continue
            mu = sum(buf) / len(buf)
            var = sum((x - mu) ** 2 for x in buf) / len(buf)
            sd = math.sqrt(var) if var > 0 else 0.0
            z = 0.0 if sd == 0 else (v - mu) / sd
            out.append(sign * z)
        return out

    slope = [
        None if a is None or b is None else b - a
        for a, b in zip(k2, k10)
    ]
    parts = [
        z_expanding(rate, -1.0),
        z_expanding(slope, 1.0),
        z_expanding(rgbi, 1.0),
        z_expanding(im, 1.0),
        z_expanding(usd, -1.0),
    ]
    weights = [0.30, 0.20, 0.20, 0.15, 0.15]
    out: list[tuple[str, float]] = []
    for i, d in enumerate(dates):
        zs = [p[i] for p in parts]
        if any(z is None for z in zs):
            continue
        score = sum(w * float(z) for w, z in zip(weights, zs))
        out.append((d, 100.0 + 10.0 * score))
    return out


def lei_change(lei: list[tuple[str, float]], lookback: int = 126) -> list[tuple[str, float]]:
    out = []
    for i in range(lookback, len(lei)):
        prev = lei[i - lookback][1]
        if prev:
            out.append((lei[i][0], 100.0 * (lei[i][1] / prev - 1.0)))
    return out


def nsi_score_series(monthly: list[tuple[str, float]]) -> list[tuple[str, float]]:
    """NSI уже знаковый балл; короткую историю кладём на 0–100 без перцентиля."""
    out = []
    for month, value in monthly:
        score = max(0.0, min(100.0, 50.0 + 12.5 * value))
        out.append((month, round(score, 2)))
    return out


def nsi_monthly() -> list[tuple[str, float]]:
    buckets: dict[str, list[float]] = {}
    for row in read_csv(DATA / "radar_events.csv"):
        d = (row.get("date") or "")[:10]
        tone = _num(row.get("tone"))
        if d and tone is not None:
            buckets.setdefault(d[:7], []).append(tone)
    for row in read_csv(DERIVED / "nsi_monthly.csv"):
        m = (row.get("month") or "")[:7]
        v = _num(row.get("nsi"))
        if m and v is not None:
            buckets.setdefault(m, [])
            if not buckets[m]:
                buckets[m].append(v)
    return sorted((m, sum(vs) / len(vs)) for m, vs in buckets.items() if vs)


def forts_snapshot_score() -> tuple[float | None, dict[str, Any]]:
    payload = load_json(DERIVED / "forts_basis.json") or load_json(DATA / "forts_basis.json")
    if not payload:
        return None, {}
    rusfar = _num(payload.get("rusfar"))
    fundings: list[float] = []
    detail: dict[str, Any] = {"as_of": payload.get("today") or payload.get("as_of"), "rusfar": rusfar}
    for item in payload.get("macro") or []:
        if not isinstance(item, dict) or item.get("id") not in {"imoex", "usd", "cny"}:
            continue
        perp = item.get("perpetual") or {}
        funding = _num(perp.get("funding_ann"))
        detail[item.get("id")] = funding
        if funding is not None:
            fundings.append(funding)
    if not fundings:
        return None, detail
    # Перегрев плеча: высокий положительный фандинг относительно RUSFAR снижает балл.
    heat = []
    for f in fundings:
        ref = rusfar if rusfar is not None else 0.0
        heat.append(max(0.0, f - ref))
    avg_heat = sum(heat) / len(heat)
    # 0 п.п. перегрева → 100; 25 п.п. и выше → 0.
    score = max(0.0, min(100.0, 100.0 - avg_heat * 4.0))
    detail["heat"] = round(avg_heat, 2)
    detail["score"] = round(score, 2)
    return round(score, 2), detail


def detect_divergences(
    dates: list[str],
    imoex: list[float | None],
    composite: list[float | None],
    sma: list[float | None],
) -> list[dict[str, Any]]:
    marks: list[dict[str, Any]] = []
    n = len(dates)
    last_mark = -10
    for i in range(10, n):
        px = imoex[i]
        comp = composite[i]
        ma = sma[i]
        if px is None or comp is None or ma is None:
            continue
        window = [imoex[j] for j in range(i - 10, i + 1) if imoex[j] is not None]
        if not window or px > min(window) + 1e-9:
            continue
        prev = composite[i - 5] if i >= 5 else None
        if prev is None:
            continue
        turned_up = comp > ma and comp > prev
        if not turned_up:
            continue
        if i - last_mark < 8:
            continue
        marks.append(
            {
                "d": dates[i],
                "imoex": round(px, 2),
                "composite": round(comp, 2),
                "sma20": round(ma, 2),
            }
        )
        last_mark = i
    return marks


def forward_return(imoex: list[float | None], i: int, horizon: int) -> float | None:
    if i < 0 or i + horizon >= len(imoex):
        return None
    a = imoex[i]
    b = imoex[i + horizon]
    if a is None or b is None or a == 0:
        return None
    return 100.0 * (b / a - 1.0)


def zone_entries(composite: list[float | None], *, above: float | None = None, below: float | None = None) -> list[int]:
    hits: list[int] = []
    prev: float | None = None
    for i, v in enumerate(composite):
        if v is None:
            prev = None
            continue
        if above is not None and v > above and (prev is None or prev <= above):
            hits.append(i)
        if below is not None and v < below and (prev is None or prev >= below):
            hits.append(i)
        prev = v
    return hits


def efficiency_table(imoex: list[float | None], composite: list[float | None]) -> dict[str, Any]:
    def pack(indices: list[int]) -> dict[str, Any]:
        row: dict[str, Any] = {"n": len(indices)}
        for label, horizon in (("m1", 21), ("m3", 63), ("m6", 126)):
            rets = [forward_return(imoex, i, horizon) for i in indices]
            xs = [r for r in rets if r is not None]
            row[label] = None if not xs else round(sum(xs) / len(xs), 2)
            row[label + "_n"] = len(xs)
        return row

    green = zone_entries(composite, above=65)
    red = zone_entries(composite, below=35)
    return {
        "green": pack(green),
        "red": pack(red),
        "rule": "Вход — первый день перехода композита выше 65 или ниже 35. Доходность IMOEX через 21/63/126 сессий.",
    }


def change_vs(values: list[float | None], back: int) -> float | None:
    if len(values) <= back:
        return None
    a = values[-1 - back]
    b = values[-1]
    if a is None or b is None:
        return None
    return round(b - a, 2)


def coverage_of(dates: list[str], series: list[tuple[str, float]]) -> dict[str, Any]:
    if not series:
        return {"n": 0, "from": None, "to": None}
    return {"n": len(series), "from": series[0][0], "to": series[-1][0]}


def build_payload() -> dict[str, Any]:
    errors: list[str] = []
    sources: dict[str, str] = {}
    imoex = load_index("IMOEX", CLEAN / "indices_daily.csv")
    if len(imoex) < MIN_OBS:
        raise RuntimeError("нет истории IMOEX")
    dates = [d for d, _ in imoex]
    imoex_px = [v for _, v in imoex]
    sources["imoex"] = f"n={len(imoex)} {dates[0]}…{dates[-1]}"

    macro = load_macro_inputs(errors, sources)
    rusfar = rusfar_series(errors, sources)
    kbd1 = kbd_series("t_1y", 0.7, 1.4)
    kbd10 = kbd_series("t_10y", 8.5, 11.5)
    sources["kbd_1y"] = f"n={len(kbd1)}"
    sources["kbd_10y"] = f"n={len(kbd10)}"

    rate_spread: list[tuple[str, float]] = []
    rmap = dict(rusfar)
    last_r: float | None = None
    rusfar_sorted = rusfar
    rj = 0
    for d, k in kbd1:
        while rj < len(rusfar_sorted) and rusfar_sorted[rj][0] <= d:
            last_r = rusfar_sorted[rj][1]
            rj += 1
        if last_r is None:
            continue
        # exact or carried RUSFAR
        if d in rmap:
            last_r = rmap[d]
        rate_spread.append((d, k - last_r))

    brent = densify_monthly_points(brent_rub_daily(), dates)
    boom = boom_bust_series(brent, macro["cpi"])
    pe = median_pe()
    fed = fed_spread_series(imoex, kbd10, pe)
    hy = rebase_stress(
        load_index("RGBITR", CLEAN / "indices_daily.csv"),
        load_index("RUCBHYTR", CLEAN / "credit_indices_daily.csv"),
    )
    ig = rebase_stress(
        load_index("RGBITR", CLEAN / "indices_daily.csv"),
        load_index("RUCBTRNS", CLEAN / "credit_indices_daily.csv"),
    )
    hy_m, ig_m = dict(hy), dict(ig)
    credit_gap = [(d, hy_m[d] - ig_m[d]) for d in sorted(set(hy_m) & set(ig_m))]

    bpi = bpi_series()
    ratio = breadth_ratio()
    rai = rai_imoex()
    rai_spd = rai_inverse_speed(rai)
    lei = lei_series(imoex)
    lei_mom = lei_change(lei)
    nsi = nsi_monthly()
    forts_score, forts_detail = forts_snapshot_score()

    aligned = {
        "fountain": forward_fill(dates, monthly_to_daily_lagged(macro["fountain"])),
        "rate": forward_fill(dates, rate_spread),
        "impulse": forward_fill(dates, monthly_to_daily_lagged(macro["impulse"])),
        "fed": forward_fill(dates, fed),
        "credit": forward_fill(dates, credit_gap),
        "bpi": forward_fill(dates, bpi),
        "ratio": forward_fill(dates, ratio),
        "rai": forward_fill(dates, rai_spd),
        "lei": forward_fill(dates, lei_mom),
        "boom": forward_fill(dates, boom),
        "brent": forward_fill(dates, brent),
        "dollar": forward_fill(dates, monthly_to_daily_lagged(macro["dollar"])),
        "nsi": forward_fill(dates, monthly_to_daily_lagged(nsi_score_series(nsi))),
    }
    scores = {
        "fountain": trailing_percentile(aligned["fountain"], invert=False),
        "rate": trailing_percentile(aligned["rate"], invert=True),
        "impulse": trailing_percentile(aligned["impulse"], invert=False),
        "fed": trailing_percentile(aligned["fed"], invert=False),
        "credit": trailing_percentile(aligned["credit"], invert=True),
        "bpi": trailing_percentile(aligned["bpi"], invert=False),
        "ratio": trailing_percentile(aligned["ratio"], invert=False),
        "rai": trailing_percentile(aligned["rai"], invert=False),
        "lei": trailing_percentile(aligned["lei"], invert=False),
        "boom": trailing_percentile(aligned["boom"], invert=False),
        "brent": trailing_percentile(aligned["brent"], invert=False),
        "dollar": trailing_percentile(aligned["dollar"], invert=True),
        "nsi": aligned["nsi"],
    }

    blocks_hist = {k: [] for k in DEFAULT_WEIGHTS}
    composite: list[float | None] = []
    for i, d in enumerate(dates):
        liq = mean_available([scores["fountain"][i], scores["rate"][i], scores["impulse"][i]])
        val = mean_available([scores["fed"][i], scores["credit"][i]])
        br = mean_available([scores["bpi"][i], scores["ratio"][i], scores["rai"][i], scores["lei"][i]])
        com = mean_available([scores["boom"][i], scores["brent"][i], scores["dollar"][i]])
        sent_parts: list[float | None] = [scores["nsi"][i]]
        if forts_score is not None and d == dates[-1]:
            sent_parts.append(forts_score)
        sent = mean_available(sent_parts)
        block = {
            "liquidity": liq,
            "valuation": val,
            "breadth": br,
            "commodity": com,
            "sentiment": sent,
        }
        for k, v in block.items():
            blocks_hist[k].append(v)
        composite.append(weighted_composite(block))

    sma = sma_series(composite, 20)
    last = composite[-1]
    code = regime_of(last)
    divergences = detect_divergences(dates, imoex_px, composite, sma)
    backtest = efficiency_table(imoex_px, composite)

    series = []
    for i, d in enumerate(dates):
        series.append(
            {
                "d": d,
                "imoex": round(imoex_px[i], 2),
                "composite": composite[i],
                "sma20": sma[i],
                "liquidity": blocks_hist["liquidity"][i],
                "valuation": blocks_hist["valuation"][i],
                "breadth": blocks_hist["breadth"][i],
                "commodity": blocks_hist["commodity"][i],
                "sentiment": blocks_hist["sentiment"][i],
            }
        )

    first_comp = next((row["d"] for row in series if row["composite"] is not None), None)
    latest_blocks = {k: blocks_hist[k][-1] for k in DEFAULT_WEIGHTS}
    payload = {
        "ok": last is not None,
        "as_of": dates[-1],
        "built_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "title": "Авторский Композитный Индекс РФ (0–100)",
        "weights": DEFAULT_WEIGHTS,
        "block_titles": BLOCK_TITLES,
        "latest": {
            "value": last,
            "sma20": sma[-1],
            "regime": code,
            "regime_label": regime_label(code),
            "action": regime_action(code),
            "chg_week": change_vs(composite, 5),
            "chg_month": change_vs(composite, 21),
            "blocks": latest_blocks,
            "imoex": round(imoex_px[-1], 2),
        },
        "series": series,
        "divergences": divergences,
        "backtest": backtest,
        "coverage": {
            "composite_from": first_comp,
            "imoex": coverage_of(dates, imoex),
            "fountain": coverage_of(dates, macro["fountain"]),
            "rate_spread": coverage_of(dates, rate_spread),
            "impulse": coverage_of(dates, macro["impulse"]),
            "fed": coverage_of(dates, fed),
            "credit_gap": coverage_of(dates, credit_gap),
            "bpi": coverage_of(dates, bpi),
            "breadth_ratio": coverage_of(dates, ratio),
            "rai": coverage_of(dates, rai),
            "lei": coverage_of(dates, lei),
            "boom": coverage_of(dates, boom),
            "brent_rub": coverage_of(dates, brent),
            "dollarization": coverage_of(dates, macro["dollar"]),
            "nsi": coverage_of(dates, nsi),
            "forts": forts_detail,
            "pe_median": pe,
        },
        "sources": sources,
        "errors": errors,
        "method": (
            "Каждый ряд → скользящий перцентиль 252 сессии (мин. 40) в шкалу 0–100, "
            "знак по смыслу индикатора. Блок = среднее доступных рядов. "
            "Индекс = взвешенное среднее доступных блоков с перенормировкой весов. "
            "Месячные ряды входят со следующего месяца. "
            "E/P — метод Ярдени терминала: текущая медиана P/E, масштабированная IMOEX. "
            "Фандинг FORTS есть только на последнюю дату снимка и не протягивается в историю."
        ),
        "disclaimer": "Материал не является индивидуальной инвестиционной рекомендацией.",
        "note": "Авторский композит терминала, не официальный индекс Мосбиржи.",
    }
    return payload


def write_cache(payload: dict[str, Any]) -> Path:
    DERIVED.mkdir(parents=True, exist_ok=True)
    CACHE.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return CACHE


def build_soft() -> dict[str, Any]:
    try:
        payload = build_payload()
        write_cache(payload)
        return payload
    except Exception as exc:  # noqa: BLE001
        cached = load_json(CACHE)
        if cached:
            cached = dict(cached)
            cached["ok"] = bool(cached.get("ok"))
            cached["note"] = f"soft-fail, оставлен кэш: {exc}"
            errors = list(cached.get("errors") or [])
            errors.append(str(exc))
            cached["errors"] = errors
            return cached
        return {
            "ok": False,
            "series": [],
            "latest": {},
            "note": f"soft-fail: {exc}",
            "errors": [str(exc)],
        }


def main() -> None:
    payload = build_soft()
    latest = payload.get("latest") or {}
    print(
        "composite ok=",
        payload.get("ok"),
        "value=",
        latest.get("value"),
        "regime=",
        latest.get("regime"),
        "as_of=",
        payload.get("as_of"),
        "n=",
        len(payload.get("series") or []),
        "from=",
        (payload.get("coverage") or {}).get("composite_from"),
    )
    for err in payload.get("errors") or []:
        print("soft:", err)


if __name__ == "__main__":
    main()
