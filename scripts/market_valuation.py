#!/usr/bin/env python3
"""Оценка рынка: цена инструмента против собственных квантилей P/E.

График для IMOEX или произвольного тикера Мосбиржи.

Линии:
  чёрная  — фактическая цена закрытия;
  красная — цена при переоценке     = EPS_TTM * P/E 75-го процентиля;
  синяя   — цена при справедливой   = EPS_TTM * P/E 50-го процентиля (медиана);
  зелёная — цена при недооценке     = EPS_TTM * P/E 25-го процентиля.

Квантили считаются по истории P/E самого инструмента за выбранный период.
Американские ориентиры 10/15/20 не используются.

Откуда берутся EPS и как закрываются пропуски
--------------------------------------------
1. Если передан --eps-csv, EPS читается из CSV (колонки date,eps или date,ticker,eps).
2. Иначе для акции EPS берётся со Smart-Lab, страница МСФО
   https://smart-lab.ru/q/<TICKER>/MSFO/eps/
   Квартальный EPS там хранится как прибыль квартала, не LTM. Скрипт суммирует
   четыре подряд идущих квартала и получает EPS TTM. Нулевые и пустые кварталы
   считаются пропусками: у Smart-Lab ноль часто означает «нет данных», а не
   нулевую прибыль. Если четырёх кварталов нет, берётся годовой EPS.
3. Для индекса (IMOEX и другие индексы акций) собственного EPS в ISS нет.
   Скрипт восстанавливает его так:
     P/E бумаги = цена / EPS TTM;
     P/E индекса = взвешенная гармоническая средняя P/E бумаг
                   (вес — доля бумаги в индексе на ближайшую доступную дату ISS);
     EPS индекса = цена индекса / P/E индекса.
   Бумаги без цены или без положительного EPS в этот день исключаются,
   оставшиеся веса нормируются. Если покрыто меньше 60% веса индекса,
   день остаётся без EPS.
4. Прокси --pe-csv: если есть история P/E, EPS = цена / P/E.
5. EPS публикуется позже конца периода. Если дата отчёта есть на странице
   финансовых результатов Smart-Lab, EPS становится доступен с этой даты.
   Иначе используется консервативный лаг 75 дней после конца квартала/года,
   чтобы не подставлять ещё не опубликованную прибыль.
6. Между отчётами EPS протягивается вперёд (forward fill) до следующей публикации.
   Дни до первого доступного EPS остаются пустыми: линии оценки на них не рисуются.
7. Если живой источник недоступен, скрипт печатает предупреждение и берёт
   последний сохранённый ряд из data/raw/valuation/.

Фильтр выбросов при расчёте квантилей: отбрасываются P/E <= 0 и P/E > 100.
Разовые убытки и всплески прибыли иначе сдвигают медиану и края коридора.

Запуск:
  python3 scripts/market_valuation.py
  python3 scripts/market_valuation.py --ticker SBER --years 5
  python3 scripts/market_valuation.py --ticker IMOEX --schedule --interval-hours 24
  python3 scripts/market_valuation.py --spx
  python3 scripts/market_valuation.py --compare

Американский аналог (--spx) строится отдельно и только для сравнения:
S&P 500, коридор P/E 20 / 15 / 10, прибыль Shiller TTM. На IMOEX эти уровни
не переносятся.

Нужны пакеты: pandas, requests, matplotlib. Для HTML ещё plotly.
  pip install pandas requests matplotlib plotly
"""
from __future__ import annotations

import argparse
import json
import math
import sys
import time
import warnings
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import pandas as pd
import requests
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

ROOT = Path(__file__).resolve().parents[1]
CACHE_DIR = ROOT / "data" / "raw" / "valuation"
OUT_DIR = ROOT / "output" / "valuation"
MSK = ZoneInfo("Europe/Moscow")
UA = "Mozilla/5.0 (compatible; bond-purchase-agent/market-valuation; +https://github.com/alexeigudkov2018-jpg/bond-purchase-agent)"

# Индексы акций, для которых EPS восстанавливается по составу.
INDEX_TICKERS = {
    "IMOEX", "IMOEX2", "MOEXBC", "MCXSM", "RTSI", "MOEX10",
    "MOEXOG", "MOEXMM", "MOEXFN", "MOEXCN", "MOEXCH", "MOEXEU",
    "MOEXTN", "MOEXIT", "MOEXRE", "MOEXTL", "IMOEXCNY",
}

# Привилегированные акции часто делят EPS эмитента с обыкновенными.
PREF_TO_ORD = {
    "SBERP": "SBER",
    "SNGSP": "SNGS",
    "TATNP": "TATN",
    "RTKMP": "RTKM",
    "BANEP": "BANE",
    "MTLRP": "MTLR",
}

# Старые тикеры состава индекса → страница Smart-Lab.
SMARTLAB_ALIASES = {
    "FIVE": "X5",
    "YNDX": "YDEX",
    "TCSG": "T",
    "MAIL": "VKCO",
}

PE_MIN = 0.0
PE_MAX = 100.0
REPORT_LAG_DAYS = 75
MIN_INDEX_WEIGHT = 60.0
MIN_PE_OBS = 20

SESSION = requests.Session()
SESSION.headers.update({"User-Agent": UA, "Accept-Language": "ru,en;q=0.8"})
SESSION.verify = False


def warn(message: str) -> None:
    print(f"ПРЕДУПРЕЖДЕНИЕ: {message}", file=sys.stderr)


def now_msk() -> datetime:
    return datetime.now(MSK)


def cache_path(name: str) -> Path:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    return CACHE_DIR / name


def http_get(url: str, timeout: float = 60.0) -> requests.Response:
    last_exc: Exception | None = None
    for attempt in range(4):
        try:
            resp = SESSION.get(url, timeout=timeout)
            if resp.status_code == 200:
                return resp
            last_exc = RuntimeError(f"HTTP {resp.status_code} for {url}")
        except requests.RequestException as exc:
            last_exc = exc
        time.sleep(0.6 * (attempt + 1))
    raise RuntimeError(str(last_exc) if last_exc else f"не удалось скачать {url}")


def iss_json(url: str) -> dict[str, Any]:
    return http_get(url).json()


def quarter_end(label: str) -> date | None:
    text = str(label).strip().upper()
    if len(text) == 6 and text[4] == "Q" and text[:4].isdigit() and text[5] in "1234":
        year = int(text[:4])
        month = int(text[5]) * 3
        if month == 3:
            return date(year, 3, 31)
        if month == 6:
            return date(year, 6, 30)
        if month == 9:
            return date(year, 9, 30)
        return date(year, 12, 31)
    if text.isdigit() and len(text) == 4:
        return date(int(text), 12, 31)
    return None


def parse_ru_date(text: str) -> date | None:
    raw = str(text or "").strip()
    for fmt in ("%d.%m.%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(raw, fmt).date()
        except ValueError:
            continue
    return None


def extract_js_diagram(html: str, marker: str) -> dict[str, Any] | None:
    """Достаёт JSON диаграммы Smart-Lab из блока var aYearData / aQuarterData."""
    start = html.find(marker)
    if start < 0:
        return None
    key = html.find("'diagram'", start)
    if key < 0:
        return None
    brace = html.find("{", key)
    if brace < 0:
        return None
    depth = 0
    for i in range(brace, len(html)):
        ch = html[i]
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                try:
                    return json.loads(html[brace : i + 1])
                except json.JSONDecodeError:
                    return None
    return None


def diagram_points(diagram: dict[str, Any] | None) -> list[tuple[str, float]]:
    if not diagram:
        return []
    cats = diagram.get("categories") or []
    data = diagram.get("data") or []
    out: list[tuple[str, float]] = []
    for cat, item in zip(cats, data):
        label = str(cat).strip()
        if label.upper() == "LTM":
            continue
        value = item.get("y") if isinstance(item, dict) else item
        if value is None:
            continue
        try:
            num = float(value)
        except (TypeError, ValueError):
            continue
        # Ноль на графике Smart-Lab обычно значит пропуск, а не нулевую прибыль.
        if not math.isfinite(num) or num == 0:
            continue
        out.append((label, num))
    return out


def parse_report_dates(html: str) -> dict[str, date]:
    """Читает даты публикации из таблицы финансовых результатов Smart-Lab."""
    import re

    dates: dict[str, date] = {}
    rows = re.findall(r"<tr[^>]*>(.*?)</tr>", html, flags=re.I | re.S)
    periods: list[str] = []
    published: list[str] = []
    for row in rows:
        cells = re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", row, flags=re.I | re.S)
        clean = [" ".join(re.sub(r"<[^>]+>", " ", c).split()) for c in cells]
        labels = [c for c in clean if quarter_end(c) or c.upper().startswith("LTM")]
        if len(labels) >= 3 and not periods:
            periods = clean
        if clean and clean[0].lower().startswith("дата отчета"):
            published = clean
    if not periods or not published:
        return dates
    for period, stamp in zip(periods, published):
        end = quarter_end(period)
        parsed = parse_ru_date(stamp)
        if end and parsed:
            dates[period] = parsed
    return dates


def available_on(period_label: str, report_dates: dict[str, date]) -> date | None:
    end = quarter_end(period_label)
    if end is None:
        return None
    if period_label in report_dates:
        return report_dates[period_label]
    return end + timedelta(days=REPORT_LAG_DAYS)


def ttm_from_quarters(quarters: list[tuple[str, float]]) -> list[tuple[str, float]]:
    """EPS TTM = сумма четырёх подряд идущих кварталов с ненулевым EPS."""
    by_label = {label: value for label, value in quarters}
    ordered = sorted(by_label, key=lambda lab: quarter_end(lab) or date.min)
    out: list[tuple[str, float]] = []
    for i, label in enumerate(ordered):
        end = quarter_end(label)
        if end is None or i < 3:
            continue
        window = ordered[i - 3 : i + 1]
        ends = [quarter_end(x) for x in window]
        if any(x is None for x in ends):
            continue
        # Кварталы должны идти подряд: разрыв больше ~100 дней ломает TTM.
        gaps_ok = all((ends[j] - ends[j - 1]).days <= 100 for j in range(1, 4))
        if not gaps_ok:
            continue
        out.append((label, sum(by_label[x] for x in window)))
    return out


def build_eps_events(
    annual: list[tuple[str, float]],
    quarters: list[tuple[str, float]],
    report_dates: dict[str, date],
) -> pd.DataFrame:
    """Собирает ряд доступного EPS TTM. Годовой EPS закрывает дыры квартального ряда."""
    events: dict[date, float] = {}
    for label, value in annual:
        when = available_on(label, report_dates)
        if when and value > 0:
            events[when] = value
    for label, value in ttm_from_quarters(quarters):
        when = available_on(label, report_dates)
        if when and value > 0:
            # Квартальный TTM точнее годового, если оба пришли в один день.
            events[when] = value
    if not events:
        return pd.DataFrame(columns=["date", "eps"])
    frame = pd.DataFrame(
        [{"date": pd.Timestamp(day), "eps": eps} for day, eps in sorted(events.items())]
    )
    return frame


def smartlab_symbol(ticker: str) -> str:
    symbol = ticker.upper()
    return SMARTLAB_ALIASES.get(symbol, symbol)


def fetch_smartlab_eps(ticker: str) -> pd.DataFrame:
    requested = ticker.upper()
    symbol = smartlab_symbol(requested)
    eps_url = f"https://smart-lab.ru/q/{symbol}/MSFO/eps/"
    try:
        html = http_get(eps_url).text
    except Exception:
        if requested in PREF_TO_ORD:
            warn(f"{requested}: страница EPS недоступна, берём {PREF_TO_ORD[requested]}")
            return fetch_smartlab_eps(PREF_TO_ORD[requested])
        raise
    annual = diagram_points(extract_js_diagram(html, "var aYearData"))
    quarters = diagram_points(extract_js_diagram(html, "var aQuarterData"))
    report_dates: dict[str, date] = {}
    for kind in ("q", "y"):
        try:
            page = http_get(f"https://smart-lab.ru/q/{symbol}/f/{kind}/MSFO/").text
            report_dates.update(parse_report_dates(page))
        except Exception as exc:  # noqa: BLE001
            warn(f"{symbol}: даты отчётов Smart-Lab недоступны ({exc}); лаг {REPORT_LAG_DAYS} дн.")
    events = build_eps_events(annual, quarters, report_dates)
    if events.empty and requested in PREF_TO_ORD:
        warn(f"{requested}: своего EPS нет, берём EPS обыкновенной акции {PREF_TO_ORD[requested]}")
        return fetch_smartlab_eps(PREF_TO_ORD[requested])
    if events.empty:
        raise RuntimeError(f"Smart-Lab не отдал EPS для {requested}")
    events.to_csv(cache_path(f"eps_{requested}.csv"), index=False)
    return events


def load_cached_eps(ticker: str) -> pd.DataFrame | None:
    path = CACHE_DIR / f"eps_{ticker.upper()}.csv"
    if not path.exists():
        return None
    frame = pd.read_csv(path, parse_dates=["date"])
    if frame.empty or "eps" not in frame.columns:
        return None
    return frame


def load_eps_csv(path: Path, ticker: str) -> pd.DataFrame:
    frame = pd.read_csv(path)
    cols = {c.lower(): c for c in frame.columns}
    if "date" not in cols or "eps" not in cols:
        raise RuntimeError("CSV EPS должен содержать колонки date и eps")
    if "ticker" in cols:
        frame = frame[frame[cols["ticker"]].astype(str).str.upper() == ticker.upper()]
    out = pd.DataFrame(
        {
            "date": pd.to_datetime(frame[cols["date"]]),
            "eps": pd.to_numeric(frame[cols["eps"]], errors="coerce"),
        }
    ).dropna()
    out = out[out["eps"] > 0].sort_values("date")
    if out.empty:
        raise RuntimeError(f"в {path} нет положительного EPS для {ticker}")
    return out


def fetch_iss_history(ticker: str, start: date, index: bool) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    offset = 0
    while True:
        if index:
            url = (
                "https://iss.moex.com/iss/history/engines/stock/markets/index/"
                f"securities/{ticker}.json?from={start.isoformat()}&start={offset}&iss.meta=off"
            )
        else:
            url = (
                "https://iss.moex.com/iss/history/engines/stock/markets/shares/"
                f"securities/{ticker}.json?from={start.isoformat()}&start={offset}&iss.meta=off"
            )
        payload = iss_json(url)
        block = payload.get("history") or {}
        cols = block.get("columns") or []
        data = block.get("data") or []
        if not data:
            break
        for item in data:
            rec = dict(zip(cols, item))
            close = rec.get("CLOSE")
            traded = rec.get("TRADEDATE")
            board = rec.get("BOARDID")
            if close in (None, "") or not traded:
                continue
            # Для акций берём основной режим TQBR, иначе возможны дубли досок.
            if not index and board not in (None, "TQBR"):
                continue
            rows.append({"date": pd.Timestamp(traded), "close": float(close)})
        offset += len(data)
        cursor = (payload.get("history.cursor") or {}).get("data") or []
        total = cursor[0][1] if cursor else offset
        if offset >= total or len(data) < 100:
            break
        time.sleep(0.12)
    if not rows:
        raise RuntimeError(f"ISS не вернул историю цен для {ticker}")
    frame = pd.DataFrame(rows).drop_duplicates("date").sort_values("date")
    return frame.reset_index(drop=True)


def fetch_iss_last(ticker: str, index: bool) -> tuple[date, float] | None:
    if index:
        url = (
            "https://iss.moex.com/iss/engines/stock/markets/index/"
            f"securities/{ticker}.json?iss.meta=off"
        )
        payload = iss_json(url)
        md = payload.get("marketdata") or {}
        cols = md.get("columns") or []
        data = md.get("data") or []
        if not data:
            return None
        rec = dict(zip(cols, data[0]))
        stamp = rec.get("TRADEDATE") or rec.get("TRADE_SESSION_DATE")
        price = rec.get("OFFICIAL_CLOSE") or rec.get("CURRENTVALUE") or rec.get("LASTVALUE")
    else:
        url = (
            "https://iss.moex.com/iss/engines/stock/markets/shares/boards/TQBR/"
            f"securities/{ticker}.json?iss.meta=off"
        )
        payload = iss_json(url)
        md = payload.get("marketdata") or {}
        cols = md.get("columns") or []
        data = md.get("data") or []
        if not data:
            return None
        rec = dict(zip(cols, data[0]))
        stamp = rec.get("TRADEDATE") or rec.get("SYSTIME")
        price = rec.get("LAST") or rec.get("LCLOSEPRICE") or rec.get("MARKETPRICE")
    if not stamp or price in (None, ""):
        return None
    day = parse_ru_date(str(stamp)[:10]) or datetime.fromisoformat(str(stamp)[:10]).date()
    return day, float(price)


def append_live_price(prices: pd.DataFrame, ticker: str, index: bool) -> pd.DataFrame:
    try:
        live = fetch_iss_last(ticker, index=index)
    except Exception as exc:  # noqa: BLE001
        warn(f"{ticker}: текущая цена ISS недоступна ({exc})")
        return prices
    if not live:
        return prices
    day, price = live
    stamp = pd.Timestamp(day)
    if prices.empty or stamp > prices["date"].max():
        extra = pd.DataFrame([{"date": stamp, "close": price}])
        prices = pd.concat([prices, extra], ignore_index=True)
    elif stamp == prices["date"].max():
        prices.loc[prices["date"] == stamp, "close"] = price
    return prices.sort_values("date").reset_index(drop=True)


def load_local_prices(ticker: str, index: bool) -> pd.DataFrame | None:
    path = ROOT / "data" / "clean" / ("indices_daily.csv" if index else "prices_daily.csv")
    if not path.exists():
        return None
    frame = pd.read_csv(path, parse_dates=["date"])
    key = "index" if index and "index" in frame.columns else "ticker"
    if key not in frame.columns or "close" not in frame.columns:
        return None
    part = frame[frame[key].astype(str).str.upper() == ticker.upper()].copy()
    # close_adj приводит историю к текущему номиналу после сплитов.
    # Smart-Lab EPS тоже скорректирован на сплиты, поэтому P/E считается по close_adj.
    if not index and "close_adj" in part.columns:
        adj = pd.to_numeric(part["close_adj"], errors="coerce")
        raw = pd.to_numeric(part["close"], errors="coerce")
        part["close"] = adj.where(adj.gt(0), raw)
    else:
        part["close"] = pd.to_numeric(part["close"], errors="coerce")
    part = part[["date", "close"]].dropna().sort_values("date")
    return None if part.empty else part.reset_index(drop=True)


def adjust_splits(prices: pd.DataFrame) -> pd.DataFrame:
    """Склеивает скачки цены из-за сплита или консолидации к текущему номиналу.

    Обычный обвал рынка редко меняет цену в 4 раза за одну сессию, а сплит меняет.
    Более ранние цены умножаются так, чтобы ряд стал непрерывным в сегодняшних акциях.
    """
    if prices.empty:
        return prices
    out = prices.sort_values("date").reset_index(drop=True).copy()
    closes = out["close"].astype(float).tolist()
    factor = 1.0
    adjusted = [0.0] * len(closes)
    adjusted[-1] = closes[-1]
    for i in range(len(closes) - 2, -1, -1):
        prev = closes[i]
        nxt = closes[i + 1]
        if prev > 0 and nxt > 0:
            ratio = nxt / prev
            if ratio >= 4.0 or ratio <= 0.25:
                factor *= ratio
        adjusted[i] = prev * factor
    out["close"] = adjusted
    return out


def fetch_yfinance_prices(ticker: str, start: date) -> pd.DataFrame | None:
    try:
        import yfinance as yf  # type: ignore
    except ImportError:
        return None
    symbol = ticker if ticker.endswith(".ME") else f"{ticker}.ME"
    try:
        hist = yf.Ticker(symbol).history(start=start.isoformat(), auto_adjust=False)
    except Exception as exc:  # noqa: BLE001
        warn(f"yfinance не отдал цены {symbol}: {exc}")
        return None
    if hist is None or hist.empty or "Close" not in hist.columns:
        return None
    frame = hist.reset_index()
    date_col = "Date" if "Date" in frame.columns else frame.columns[0]
    out = pd.DataFrame(
        {
            "date": pd.to_datetime(frame[date_col]).dt.tz_localize(None),
            "close": pd.to_numeric(frame["Close"], errors="coerce"),
        }
    ).dropna()
    return None if out.empty else out


def read_price_cache(ticker: str) -> pd.DataFrame | None:
    path = CACHE_DIR / f"prices_{ticker}.csv"
    if not path.exists():
        return None
    frame = pd.read_csv(path, parse_dates=["date"])
    return None if frame.empty else frame


def merge_prices(base: pd.DataFrame | None, fresh: pd.DataFrame) -> pd.DataFrame:
    parts = [frame for frame in (base, fresh) if frame is not None and not frame.empty]
    out = pd.concat(parts, ignore_index=True)
    out["date"] = as_day(out["date"])
    out["close"] = pd.to_numeric(out["close"], errors="coerce")
    return out.dropna().drop_duplicates("date", keep="last").sort_values("date").reset_index(drop=True)


def load_prices(ticker: str, start: date, index: bool) -> tuple[pd.DataFrame, str]:
    errors: list[str] = []
    cached = read_price_cache(ticker)
    local = load_local_prices(ticker, index=index)
    base = merge_prices(local, cached) if cached is not None or local is not None else None
    # Полную историю берём из кэша/локального CSV, а ISS каждый запуск догружает хвост.
    fetch_from = start
    if base is not None and not base.empty and base["date"].min() <= pd.Timestamp(start) + pd.Timedelta(days=10):
        fetch_from = max(start, base["date"].max().date() - timedelta(days=10))
    try:
        fresh = fetch_iss_history(ticker, fetch_from, index=index)
        prices = merge_prices(base, fresh)
        prices = append_live_price(prices, ticker, index=index)
        prices = prices[prices["date"] >= pd.Timestamp(start)].reset_index(drop=True)
        prices.to_csv(cache_path(f"prices_{ticker}.csv"), index=False)
        if not index:
            prices = adjust_splits(prices)
        return prices, "moex_iss"
    except Exception as exc:  # noqa: BLE001
        errors.append(f"ISS: {exc}")
    yf_prices = fetch_yfinance_prices(ticker, start)
    if yf_prices is not None:
        warn(f"{ticker}: ISS недоступен, цены взяты из yfinance")
        yf_prices.to_csv(cache_path(f"prices_{ticker}.csv"), index=False)
        return yf_prices, "yfinance"
    fallback = merge_prices(local, cached) if local is not None or cached is not None else None
    if fallback is not None and not fallback.empty:
        warn(f"{ticker}: живые цены недоступны ({'; '.join(errors)}). Беру последние доступные данные.")
        fallback = fallback[fallback["date"] >= pd.Timestamp(start)].reset_index(drop=True)
        if not index:
            fallback = adjust_splits(fallback)
        return fallback, "cache" if cached is not None else "local_csv"
    raise RuntimeError(f"нет цен для {ticker}: {'; '.join(errors)}")


def fetch_index_weights(index: str, on_date: date) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    offset = 0
    while True:
        url = (
            "https://iss.moex.com/iss/statistics/engines/stock/markets/index/"
            f"analytics/{index}.json?iss.meta=off&date={on_date.isoformat()}"
            f"&start={offset}&limit=100"
        )
        payload = iss_json(url)
        block = payload.get("analytics") or {}
        cols = block.get("columns") or []
        data = block.get("data") or []
        if not data:
            break
        for item in data:
            rec = dict(zip(cols, item))
            ticker = str(rec.get("ticker") or "").upper()
            weight = rec.get("weight")
            traded = rec.get("tradedate") or on_date.isoformat()
            if ticker and weight not in (None, ""):
                rows.append({"date": pd.Timestamp(traded), "ticker": ticker, "weight": float(weight)})
        offset += len(data)
        if offset > 500:
            break
    if not rows:
        raise RuntimeError(f"ISS не вернул состав {index} на {on_date}")
    return pd.DataFrame(rows).drop_duplicates("ticker")


def fetch_index_weights_near(index: str, on_date: date) -> pd.DataFrame:
    """Состав публикуется в торговый день: с выходного и праздника шагаем назад."""
    last_exc: Exception | None = None
    for back in range(0, 8):
        day = on_date - timedelta(days=back)
        try:
            return fetch_index_weights(index, day)
        except Exception as exc:  # noqa: BLE001
            last_exc = exc
    raise RuntimeError(str(last_exc) if last_exc else f"нет состава {index} около {on_date}")


def month_ends(start: date, end: date) -> list[date]:
    days = pd.date_range(start=start, end=end, freq="ME")
    out = [d.date() for d in days]
    if not out or out[-1] != end:
        out.append(end)
    return out


def load_weight_history(index: str, start: date, end: date) -> pd.DataFrame:
    cache = CACHE_DIR / f"weights_{index}.csv"
    cached = pd.read_csv(cache, parse_dates=["date"]) if cache.exists() else pd.DataFrame()
    frames: list[pd.DataFrame] = []
    for day in month_ends(start, end):
        if not cached.empty:
            window = cached[
                (cached["date"] <= pd.Timestamp(day))
                & (cached["date"] >= pd.Timestamp(day - timedelta(days=7)))
            ]
            if not window.empty:
                last = window["date"].max()
                frames.append(cached[cached["date"] == last])
                continue
        try:
            frames.append(fetch_index_weights_near(index, day))
            time.sleep(0.12)
        except Exception as exc:  # noqa: BLE001
            warn(f"{index}: состав на {day} недоступен ({exc})")
    if not frames and not cached.empty:
        warn(f"{index}: свежий состав недоступен, использую кэш весов")
        return cached
    if not frames:
        raise RuntimeError(f"нет состава индекса {index}")
    hist = pd.concat(frames, ignore_index=True).drop_duplicates(["date", "ticker"])
    hist.to_csv(cache_path(f"weights_{index}.csv"), index=False)
    return hist


def as_day(series: pd.Series) -> pd.Series:
    return pd.to_datetime(series).dt.tz_localize(None).astype("datetime64[ns]")


def align_eps(prices: pd.DataFrame, eps_events: pd.DataFrame) -> pd.Series:
    """Протягивает последний опубликованный EPS на торговые дни. До первой публикации — пусто."""
    left = prices[["date"]].copy()
    right = eps_events[["date", "eps"]].copy()
    left["date"] = as_day(left["date"])
    right["date"] = as_day(right["date"])
    merged = pd.merge_asof(left.sort_values("date"), right.sort_values("date"), on="date", direction="backward")
    return merged["eps"]


def pe_quantiles(pe: pd.Series) -> dict[str, float]:
    clean = pd.to_numeric(pe, errors="coerce")
    clean = clean[(clean > PE_MIN) & (clean <= PE_MAX)].dropna()
    if len(clean) < MIN_PE_OBS:
        raise RuntimeError(
            f"мало наблюдений P/E после фильтра 0 < P/E <= {PE_MAX:.0f}: {len(clean)}"
        )
    return {
        "undervalued": float(clean.quantile(0.25)),
        "fair": float(clean.quantile(0.50)),
        "overvalued": float(clean.quantile(0.75)),
        "n": float(len(clean)),
        "last": float(clean.iloc[-1]),
    }


def load_stock_eps(ticker: str, eps_csv: Path | None) -> tuple[pd.DataFrame, str]:
    if eps_csv is not None:
        return load_eps_csv(eps_csv, ticker), "csv"
    cached = load_cached_eps(ticker)
    cache_file = CACHE_DIR / f"eps_{ticker.upper()}.csv"
    # Цены обновляются каждый запуск. EPS отчётности достаточно перечитывать раз в сутки.
    if cached is not None and cache_file.exists():
        age_h = (time.time() - cache_file.stat().st_mtime) / 3600
        if age_h < 20:
            return cached, "smartlab_cache"
    try:
        return fetch_smartlab_eps(ticker), "smartlab"
    except Exception as exc:  # noqa: BLE001
        if cached is not None:
            warn(f"{ticker}: свежий EPS недоступен ({exc}). Беру кэш.")
            return cached, "cache"
        raise RuntimeError(f"{ticker}: EPS недоступен ({exc})") from exc


def reconstruct_index_eps(
    index: str,
    prices: pd.DataFrame,
    start: date,
    eps_csv: Path | None,
) -> tuple[pd.Series, str]:
    weights = load_weight_history(index, start, prices["date"].max().date())
    tickers = sorted(weights["ticker"].unique())
    stock_eps: dict[str, pd.DataFrame] = {}
    stock_px: dict[str, pd.DataFrame] = {}
    sources: set[str] = set()
    for ticker in tickers:
        try:
            eps_frame, src = load_stock_eps(ticker, eps_csv)
            stock_eps[ticker] = eps_frame
            sources.add(src)
        except Exception as exc:  # noqa: BLE001
            warn(f"{index}: пропускаю {ticker}, EPS нет ({exc})")
            continue
        try:
            px, _ = load_prices(ticker, start, index=False)
            stock_px[ticker] = px
        except Exception as exc:  # noqa: BLE001
            warn(f"{index}: пропускаю {ticker}, цены нет ({exc})")
    if not stock_eps or not stock_px:
        raise RuntimeError(f"{index}: не удалось собрать EPS составляющих")

    # Цена и EPS каждой бумаги протягиваются на календарь индекса один раз.
    aligned: dict[str, pd.DataFrame] = {}
    calendar = prices[["date"]].sort_values("date")
    for ticker, px in stock_px.items():
        if ticker not in stock_eps:
            continue
        px_sorted = px.sort_values("date").copy()
        cal = calendar.copy()
        cal["date"] = as_day(cal["date"])
        px_sorted["date"] = as_day(px_sorted["date"])
        merged_px = pd.merge_asof(cal, px_sorted, on="date", direction="backward")
        merged_eps = align_eps(calendar, stock_eps[ticker])
        aligned[ticker] = pd.DataFrame(
            {"date": calendar["date"].to_numpy(), "close": merged_px["close"].to_numpy(), "eps": merged_eps.to_numpy()}
        )

    weight_dates = sorted(weights["date"].drop_duplicates())
    snaps = {day: weights[weights["date"] == day] for day in weight_dates}
    eps_values: list[float] = []
    for i, row in prices.iterrows():
        day = row["date"]
        eligible = [d for d in weight_dates if d <= day]
        if not eligible:
            eps_values.append(math.nan)
            continue
        snap = snaps[eligible[-1]]
        inv = 0.0
        covered = 0.0
        for rec in snap.itertuples(index=False):
            ticker = rec.ticker
            panel = aligned.get(ticker)
            if panel is None:
                continue
            price = float(panel.at[i, "close"]) if pd.notna(panel.at[i, "close"]) else math.nan
            eps = float(panel.at[i, "eps"]) if pd.notna(panel.at[i, "eps"]) else math.nan
            if not math.isfinite(price) or not math.isfinite(eps) or eps <= 0 or price <= 0:
                continue
            pe = price / eps
            if pe <= PE_MIN or pe > PE_MAX:
                continue
            w = float(rec.weight)
            inv += w / pe
            covered += w
        if covered < MIN_INDEX_WEIGHT or inv <= 0:
            eps_values.append(math.nan)
            continue
        index_pe = covered / inv
        eps_values.append(float(row["close"]) / index_pe)
    source = "index_constituents:" + "+".join(sorted(sources))
    return pd.Series(eps_values, index=prices.index, dtype=float), source


def apply_pe_proxy(prices: pd.DataFrame, pe_csv: Path, ticker: str) -> pd.Series:
    frame = pd.read_csv(pe_csv)
    cols = {c.lower(): c for c in frame.columns}
    if "date" not in cols or "pe" not in cols:
        raise RuntimeError("CSV P/E должен содержать колонки date и pe")
    if "ticker" in cols:
        frame = frame[frame[cols["ticker"]].astype(str).str.upper() == ticker.upper()]
    pe = pd.DataFrame(
        {
            "date": pd.to_datetime(frame[cols["date"]]),
            "pe": pd.to_numeric(frame[cols["pe"]], errors="coerce"),
        }
    ).dropna()
    left = prices[["date"]].copy()
    left["date"] = as_day(left["date"])
    pe = pe.copy()
    pe["date"] = as_day(pe["date"])
    merged = pd.merge_asof(left.sort_values("date"), pe.sort_values("date"), on="date")
    eps = prices["close"].to_numpy() / merged["pe"].to_numpy()
    return pd.Series(eps, index=prices.index)


def build_frame(
    ticker: str,
    years: int,
    eps_csv: Path | None,
    pe_csv: Path | None,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    ticker = ticker.upper()
    index = ticker in INDEX_TICKERS
    end = now_msk().date()
    start = date(end.year - years, end.month, end.day)
    prices, price_source = load_prices(ticker, start, index=index)
    prices = prices[prices["date"] >= pd.Timestamp(start)].copy().reset_index(drop=True)
    if prices.empty:
        raise RuntimeError(f"{ticker}: нет цен за выбранный период")

    if pe_csv is not None:
        eps = apply_pe_proxy(prices, pe_csv, ticker)
        eps_source = "pe_csv_proxy"
    elif index:
        eps, eps_source = reconstruct_index_eps(ticker, prices, start, eps_csv)
    else:
        events, eps_source = load_stock_eps(ticker, eps_csv)
        eps = align_eps(prices, events)

    frame = prices.copy()
    frame["eps"] = pd.to_numeric(eps, errors="coerce")
    frame["pe"] = frame["close"] / frame["eps"]
    frame.loc[~frame["eps"].gt(0), "pe"] = math.nan
    quant = pe_quantiles(frame["pe"])
    frame["overvalued"] = frame["eps"] * quant["overvalued"]
    frame["fair"] = frame["eps"] * quant["fair"]
    frame["undervalued"] = frame["eps"] * quant["undervalued"]
    meta = {
        "ticker": ticker,
        "price_source": price_source,
        "eps_source": eps_source,
        "quantiles": quant,
        "updated_at": now_msk().strftime("%Y-%m-%d %H:%M МСК"),
        "last_date": str(frame["date"].max().date()),
        "last_price": float(frame["close"].iloc[-1]),
        "last_eps": None if pd.isna(frame["eps"].iloc[-1]) else float(frame["eps"].iloc[-1]),
        "last_pe": None if pd.isna(frame["pe"].iloc[-1]) else float(frame["pe"].iloc[-1]),
    }
    frame.to_csv(cache_path(f"series_{ticker}.csv"), index=False)
    (CACHE_DIR / f"meta_{ticker}.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return frame, meta


def load_cached_series(ticker: str) -> tuple[pd.DataFrame, dict[str, Any]] | None:
    series = CACHE_DIR / f"series_{ticker.upper()}.csv"
    meta_path = CACHE_DIR / f"meta_{ticker.upper()}.json"
    if not series.exists() or not meta_path.exists():
        return None
    frame = pd.read_csv(series, parse_dates=["date"])
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    return frame, meta


def render_png(frame: pd.DataFrame, meta: dict[str, Any], path: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.dates as mdates
    import matplotlib.pyplot as plt

    q = meta["quantiles"]
    fig, ax = plt.subplots(figsize=(12.5, 6.8), dpi=140)
    ax.plot(frame["date"], frame["close"], color="black", linewidth=1.6, label="факт. цена")
    ax.plot(
        frame["date"], frame["overvalued"], color="#c0392b", linestyle="--", linewidth=1.3,
        label=f"переоценка (P/E={q['overvalued']:.2f})",
    )
    ax.plot(
        frame["date"], frame["fair"], color="#1f4e79", linestyle="--", linewidth=1.3,
        label=f"справедливая (P/E={q['fair']:.2f})",
    )
    ax.plot(
        frame["date"], frame["undervalued"], color="#1e7a46", linestyle="--", linewidth=1.3,
        label=f"недооценка (P/E={q['undervalued']:.2f})",
    )
    ax.set_title(f"Оценка рынка — {meta['ticker']}")
    ax.set_xlabel("Дата")
    ax.set_ylabel("Цена")
    ax.grid(True, linestyle=":", linewidth=0.6, alpha=0.8)
    ax.legend(loc="upper left", frameon=True)
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y-%m"))
    fig.autofmt_xdate()
    stamp = f"обновлено {meta['updated_at']}\nданные на {meta['last_date']}"
    ax.text(
        0.99, 0.02, stamp, transform=ax.transAxes, ha="right", va="bottom",
        fontsize=8, color="#333333",
        bbox={"facecolor": "white", "edgecolor": "#cccccc", "alpha": 0.9},
    )
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path)
    plt.close(fig)


def render_html(frame: pd.DataFrame, meta: dict[str, Any], path: Path) -> None:
    try:
        import plotly.graph_objects as go
    except ImportError:
        warn("plotly не установлен, HTML не сохранён. pip install plotly")
        return
    q = meta["quantiles"]
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=frame["date"], y=frame["close"], name="факт. цена",
        line={"color": "black", "width": 2},
    ))
    fig.add_trace(go.Scatter(
        x=frame["date"], y=frame["overvalued"],
        name=f"переоценка (P/E={q['overvalued']:.2f})",
        line={"color": "#c0392b", "width": 1.6, "dash": "dash"},
    ))
    fig.add_trace(go.Scatter(
        x=frame["date"], y=frame["fair"],
        name=f"справедливая (P/E={q['fair']:.2f})",
        line={"color": "#1f4e79", "width": 1.6, "dash": "dash"},
    ))
    fig.add_trace(go.Scatter(
        x=frame["date"], y=frame["undervalued"],
        name=f"недооценка (P/E={q['undervalued']:.2f})",
        line={"color": "#1e7a46", "width": 1.6, "dash": "dash"},
    ))
    fig.update_layout(
        title={"text": f"Оценка рынка — {meta['ticker']}", "x": 0.0, "xanchor": "left"},
        xaxis_title="Дата",
        yaxis_title="Цена",
        template="plotly_white",
        hovermode="x unified",
        legend={"orientation": "h", "yanchor": "bottom", "y": 1.02, "x": 0.0},
        annotations=[{
            "text": f"обновлено {meta['updated_at']}<br>данные на {meta['last_date']}",
            "xref": "paper", "yref": "paper", "x": 0.99, "y": 0.02, "showarrow": False,
            "xanchor": "right", "yanchor": "bottom", "font": {"size": 11},
            "bgcolor": "rgba(255,255,255,0.85)",
        }],
        margin={"t": 110, "r": 30, "b": 60, "l": 60},
    )
    fig.update_xaxes(showgrid=True)
    fig.update_yaxes(showgrid=True)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.write_html(path, include_plotlyjs="cdn")


def update_chart(
    ticker: str = "IMOEX",
    years: int = 5,
    out_dir: Path | None = None,
    eps_csv: Path | None = None,
    pe_csv: Path | None = None,
    html: bool = True,
) -> dict[str, Any]:
    """Загружает свежие цены, пересчитывает EPS, P/E и квантили, перерисовывает график."""
    ticker = ticker.upper()
    out = Path(out_dir) if out_dir else OUT_DIR
    try:
        frame, meta = build_frame(ticker, years, eps_csv, pe_csv)
    except Exception as exc:  # noqa: BLE001
        cached = load_cached_series(ticker)
        if cached is None:
            raise
        warn(f"{ticker}: пересчёт не удался ({exc}). Рисую последние доступные данные.")
        frame, meta = cached
        meta = dict(meta)
        meta["stale"] = True
        meta["updated_at"] = now_msk().strftime("%Y-%m-%d %H:%M МСК")
    png = out / f"market_valuation_{ticker}.png"
    render_png(frame, meta, png)
    html_path = None
    if html:
        html_path = out / f"market_valuation_{ticker}.html"
        render_html(frame, meta, html_path)
    meta["png"] = str(png)
    meta["html"] = str(html_path) if html_path and html_path.exists() else None
    q = meta["quantiles"]
    print(
        f"{ticker}: цена {meta['last_price']:.2f} на {meta['last_date']}; "
        f"P/E 25/50/75 = {q['undervalued']:.2f} / {q['fair']:.2f} / {q['overvalued']:.2f}; "
        f"источник цен {meta['price_source']}, EPS {meta['eps_source']}"
    )
    print(f"PNG: {png}")
    if meta["html"]:
        print(f"HTML: {meta['html']}")
    return meta


# Американский эталон StockCharts: фиксированные P/E, не квантили.
SPX_BANDS = {"overvalued": 20.0, "fair": 15.0, "undervalued": 10.0}
SPX_EARNINGS_URL = "https://datahub.io/core/s-and-p-500/r/data.csv"
SPX_START = date(1990, 1, 1)


def load_spx_earnings() -> tuple[pd.DataFrame, str]:
    """Месячная прибыль S&P 500 из ряда Шиллера. Пустые хвосты — ещё не опубликованная прибыль."""
    cache = CACHE_DIR / "spx_shiller.csv"
    source = "shiller_datahub"
    try:
        text = http_get(SPX_EARNINGS_URL, timeout=60).text
        cache_path("spx_shiller.csv").write_text(text, encoding="utf-8")
    except Exception as exc:  # noqa: BLE001
        if not cache.exists():
            raise RuntimeError(f"нет ряда прибыли S&P 500: {exc}") from exc
        warn(f"свежая прибыль S&P 500 недоступна ({exc}). Беру кэш.")
        text = cache.read_text(encoding="utf-8")
        source = "cache"
    frame = pd.read_csv(pd.io.common.StringIO(text))
    if "Date" not in frame.columns or "Earnings" not in frame.columns:
        raise RuntimeError("в ряде Шиллера нет колонок Date и Earnings")
    out = pd.DataFrame(
        {
            "date": pd.to_datetime(frame["Date"]),
            "eps": pd.to_numeric(frame["Earnings"], errors="coerce"),
        }
    )
    out = out.dropna(subset=["eps"])
    out = out[out["eps"] > 0].sort_values("date")
    if out.empty:
        raise RuntimeError("ряд прибыли S&P 500 пуст")
    return out.reset_index(drop=True), source


def load_spx_prices(start: date) -> tuple[pd.DataFrame, str]:
    """Дневные закрытия S&P 500. Yahoo, при сбое — месячные цены Шиллера."""
    cache = CACHE_DIR / "prices_GSPC.csv"
    period1 = int(datetime(start.year, start.month, start.day, tzinfo=MSK).timestamp())
    period2 = int(now_msk().timestamp()) + 86400
    url = (
        "https://query1.finance.yahoo.com/v8/finance/chart/%5EGSPC"
        f"?period1={period1}&period2={period2}&interval=1d"
    )
    try:
        payload = http_get(url, timeout=60).json()
        result = payload["chart"]["result"][0]
        stamps = result["timestamp"]
        closes = result["indicators"]["quote"][0]["close"]
        rows = []
        for stamp, close in zip(stamps, closes):
            if close is None:
                continue
            rows.append(
                {
                    "date": pd.Timestamp(datetime.fromtimestamp(stamp, tz=MSK).date()),
                    "close": float(close),
                }
            )
        if not rows:
            raise RuntimeError("Yahoo не вернул закрытия S&P 500")
        frame = pd.DataFrame(rows).drop_duplicates("date").sort_values("date")
        frame.to_csv(cache_path("prices_GSPC.csv"), index=False)
        return frame.reset_index(drop=True), "yahoo"
    except Exception as exc:  # noqa: BLE001
        warn(f"дневные цены S&P 500 недоступны ({exc}).")
        if cache.exists():
            warn("Беру кэш дневных цен S&P 500.")
            frame = pd.read_csv(cache, parse_dates=["date"])
            return frame, "cache"
        # Месячный ряд Шиллера грубее, но позволяет не останавливать сравнение.
        text = (CACHE_DIR / "spx_shiller.csv").read_text(encoding="utf-8")
        raw = pd.read_csv(pd.io.common.StringIO(text))
        frame = pd.DataFrame(
            {
                "date": pd.to_datetime(raw["Date"]),
                "close": pd.to_numeric(raw["SP500"], errors="coerce"),
            }
        ).dropna()
        warn("Беру месячные цены S&P 500 из ряда Шиллера.")
        return frame[frame["date"] >= pd.Timestamp(start)].reset_index(drop=True), "shiller_monthly"


def build_spx_frame() -> tuple[pd.DataFrame, dict[str, Any]]:
    earnings, eps_source = load_spx_earnings()
    prices, price_source = load_spx_prices(SPX_START)
    prices = prices[prices["date"] >= pd.Timestamp(SPX_START)].copy().reset_index(drop=True)
    eps = align_eps(prices, earnings)
    frame = prices.copy()
    frame["eps"] = pd.to_numeric(eps, errors="coerce")
    # После последней публикации прибыль протягивается вперёд до новой отчётности.
    frame["eps"] = frame["eps"].ffill()
    frame["pe"] = frame["close"] / frame["eps"]
    frame.loc[~frame["eps"].gt(0), "pe"] = math.nan
    frame["overvalued"] = frame["eps"] * SPX_BANDS["overvalued"]
    frame["fair"] = frame["eps"] * SPX_BANDS["fair"]
    frame["undervalued"] = frame["eps"] * SPX_BANDS["undervalued"]
    last_earn = earnings.iloc[-1]
    meta = {
        "ticker": "SPX",
        "price_source": price_source,
        "eps_source": eps_source,
        "quantiles": {
            "undervalued": SPX_BANDS["undervalued"],
            "fair": SPX_BANDS["fair"],
            "overvalued": SPX_BANDS["overvalued"],
            "n": float(frame["pe"].notna().sum()),
            "last": None if pd.isna(frame["pe"].iloc[-1]) else float(frame["pe"].iloc[-1]),
        },
        "band_mode": "fixed_us",
        "earnings_asof": str(pd.Timestamp(last_earn["date"]).date()),
        "updated_at": now_msk().strftime("%Y-%m-%d %H:%M МСК"),
        "last_date": str(frame["date"].max().date()),
        "last_price": float(frame["close"].iloc[-1]),
        "last_eps": None if pd.isna(frame["eps"].iloc[-1]) else float(frame["eps"].iloc[-1]),
        "last_pe": None if pd.isna(frame["pe"].iloc[-1]) else float(frame["pe"].iloc[-1]),
    }
    frame.to_csv(cache_path("series_SPX.csv"), index=False)
    (CACHE_DIR / "meta_SPX.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    return frame, meta


def render_spx_png(frame: pd.DataFrame, meta: dict[str, Any], path: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.dates as mdates
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(13.2, 7.2), dpi=140)
    ax.plot(frame["date"], frame["close"], color="black", linewidth=1.5, label=f"S&P 500  {meta['last_price']:.2f}")
    ax.plot(
        frame["date"], frame["overvalued"], color="#d62728", linestyle="--", linewidth=1.2,
        label=f"P/E=20 переоценка  {meta['last_eps'] * 20:.2f}",
    )
    ax.plot(
        frame["date"], frame["fair"], color="#1f4e79", linestyle="--", linewidth=1.2,
        label=f"P/E=15 справедливая  {meta['last_eps'] * 15:.2f}",
    )
    ax.plot(
        frame["date"], frame["undervalued"], color="#2ca02c", linestyle="--", linewidth=1.2,
        label=f"P/E=10 недооценка  {meta['last_eps'] * 10:.2f}",
    )
    ax.set_title("Оценка рынка — S&P 500")
    ax.set_xlabel("Дата")
    ax.set_ylabel("Цена")
    ax.grid(True, linestyle=":", linewidth=0.6, alpha=0.85)
    ax.legend(loc="upper left", frameon=True)
    ax.xaxis.set_major_locator(mdates.YearLocator(2))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    note = (
        f"прибыль на {meta['earnings_asof']}, EPS {meta['last_eps']:.2f}, "
        f"текущий P/E {meta['last_pe']:.2f}\n"
        f"обновлено {meta['updated_at']}, данные на {meta['last_date']}"
    )
    ax.text(
        0.99, 0.02, note, transform=ax.transAxes, ha="right", va="bottom", fontsize=8,
        bbox={"facecolor": "white", "edgecolor": "#cccccc", "alpha": 0.92},
    )
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path)
    plt.close(fig)


def render_compare_png(
    spx: pd.DataFrame,
    spx_meta: dict[str, Any],
    imoex: pd.DataFrame,
    imoex_meta: dict[str, Any],
    path: Path,
) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.dates as mdates
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(2, 1, figsize=(13.2, 10.4), dpi=140)
    panels = (
        (axes[0], spx, spx_meta, "S&P 500: фиксированные P/E 20 / 15 / 10"),
        (axes[1], imoex, imoex_meta, "IMOEX: собственные квантили P/E 75 / 50 / 25"),
    )
    for ax, frame, meta, title in panels:
        q = meta["quantiles"]
        ax.plot(frame["date"], frame["close"], color="black", linewidth=1.4, label="факт. цена")
        ax.plot(
            frame["date"], frame["overvalued"], color="#d62728", linestyle="--", linewidth=1.15,
            label=f"переоценка (P/E={q['overvalued']:.2f})",
        )
        ax.plot(
            frame["date"], frame["fair"], color="#1f4e79", linestyle="--", linewidth=1.15,
            label=f"справедливая (P/E={q['fair']:.2f})",
        )
        ax.plot(
            frame["date"], frame["undervalued"], color="#2ca02c", linestyle="--", linewidth=1.15,
            label=f"недооценка (P/E={q['undervalued']:.2f})",
        )
        ax.set_title(title)
        ax.set_ylabel("Цена")
        ax.grid(True, linestyle=":", linewidth=0.6, alpha=0.85)
        ax.legend(loc="upper left", frameon=True, fontsize=8)
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
        pe = meta.get("last_pe")
        ax.text(
            0.99, 0.03,
            f"цена {meta['last_price']:.2f} на {meta['last_date']}"
            + (f", P/E {pe:.2f}" if pe is not None else ""),
            transform=ax.transAxes, ha="right", va="bottom", fontsize=8,
            bbox={"facecolor": "white", "edgecolor": "#cccccc", "alpha": 0.9},
        )
    axes[1].set_xlabel("Дата")
    fig.suptitle("Сравнение оценки рынка: США и IMOEX", fontsize=13)
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path)
    plt.close(fig)


def update_spx_chart(out_dir: Path | None = None) -> dict[str, Any]:
    out = Path(out_dir) if out_dir else OUT_DIR
    try:
        frame, meta = build_spx_frame()
    except Exception as exc:  # noqa: BLE001
        cached = load_cached_series("SPX")
        if cached is None:
            raise
        warn(f"SPX: пересчёт не удался ({exc}). Рисую последние доступные данные.")
        frame, meta = cached
    png = out / "market_valuation_SPX.png"
    render_spx_png(frame, meta, png)
    meta["png"] = str(png)
    print(
        f"SPX: цена {meta['last_price']:.2f} на {meta['last_date']}; "
        f"EPS {meta['last_eps']:.2f} на {meta['earnings_asof']}; "
        f"P/E {meta['last_pe']:.2f}; коридор 20/15/10"
    )
    print(f"PNG: {png}")
    return meta


def update_comparison(out_dir: Path | None = None, years: int = 5) -> dict[str, Any]:
    out = Path(out_dir) if out_dir else OUT_DIR
    spx_meta = update_spx_chart(out)
    imoex_cached = load_cached_series("IMOEX")
    if imoex_cached is None:
        update_chart(ticker="IMOEX", years=years, out_dir=out, html=False)
        imoex_cached = load_cached_series("IMOEX")
    if imoex_cached is None:
        raise RuntimeError("нет ряда IMOEX для сравнения")
    imoex, imoex_meta = imoex_cached
    spx, _ = load_cached_series("SPX")
    png = out / "market_valuation_compare_SPX_IMOEX.png"
    render_compare_png(spx, spx_meta, imoex, imoex_meta, png)
    print(f"COMPARE: {png}")
    return {"spx": spx_meta, "imoex": imoex_meta, "png": str(png)}


def run_schedule(args: argparse.Namespace) -> None:
    interval = max(0.25, float(args.interval_hours)) * 3600
    print(f"Расписание: обновление каждые {args.interval_hours} ч. Остановка: Ctrl+C.")
    while True:
        try:
            update_chart(
                ticker=args.ticker,
                years=args.years,
                out_dir=Path(args.out_dir) if args.out_dir else None,
                eps_csv=Path(args.eps_csv) if args.eps_csv else None,
                pe_csv=Path(args.pe_csv) if args.pe_csv else None,
                html=not args.no_html,
            )
        except Exception as exc:  # noqa: BLE001
            warn(f"цикл обновления завершился ошибкой: {exc}")
        time.sleep(interval)


DERIVED_DIR = ROOT / "data" / "derived"
DASHBOARD_JSON = DERIVED_DIR / "market_valuation.json"
DASHBOARD_INPUTS = DERIVED_DIR / "market_valuation_inputs.json"


def _series_rows(frame: pd.DataFrame, value_col: str) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for rec in frame.itertuples(index=False):
        value = getattr(rec, value_col)
        if pd.isna(value):
            continue
        rows.append({"date": str(pd.Timestamp(rec.date).date()), value_col: float(value)})
    return rows


def pack_valuation_inputs() -> dict[str, Any]:
    """Собирает EPS, цены составляющих и веса индекса, чтобы дашборд считался без ручного кэша."""
    eps: dict[str, list[dict[str, Any]]] = {}
    if CACHE_DIR.exists():
        for path in sorted(CACHE_DIR.glob("eps_*.csv")):
            ticker = path.stem.replace("eps_", "").upper()
            frame = pd.read_csv(path, parse_dates=["date"])
            rows = _series_rows(frame, "eps")
            if rows:
                eps[ticker] = rows
    for pref, ordinary in PREF_TO_ORD.items():
        if pref not in eps and ordinary in eps:
            eps[pref] = list(eps[ordinary])
    prices: dict[str, list[dict[str, Any]]] = {}
    tickers = set(eps) | set(PREF_TO_ORD) | set(SMARTLAB_ALIASES) | set(SMARTLAB_ALIASES.values())
    weights_path = CACHE_DIR / "weights_IMOEX.csv"
    weights: list[dict[str, Any]] = []
    if weights_path.exists():
        wframe = pd.read_csv(weights_path, parse_dates=["date"])
        for rec in wframe.itertuples(index=False):
            ticker = str(rec.ticker).upper()
            tickers.add(ticker)
            weights.append(
                {
                    "date": str(pd.Timestamp(rec.date).date()),
                    "ticker": ticker,
                    "weight": float(rec.weight),
                }
            )
    local_path = ROOT / "data" / "clean" / "prices_daily.csv"
    local_all = pd.read_csv(local_path, parse_dates=["date"]) if local_path.exists() else pd.DataFrame()
    if not local_all.empty:
        local_all["ticker"] = local_all["ticker"].astype(str).str.upper()
        local_all["close"] = pd.to_numeric(local_all["close"], errors="coerce")
    for ticker in sorted(tickers):
        cache_path_px = CACHE_DIR / f"prices_{ticker}.csv"
        frame = None
        if cache_path_px.exists():
            frame = pd.read_csv(cache_path_px, parse_dates=["date"])
        if not local_all.empty:
            part = local_all[local_all["ticker"] == ticker][["date", "close"]].dropna()
            if not part.empty:
                # Локальный CSV дашборда дописывает свежие закрытия поверх сохранённой истории.
                frame = part if frame is None or frame.empty else merge_prices(frame, part)
        if frame is None or frame.empty:
            continue
        rows = _series_rows(frame.sort_values("date"), "close")
        if rows:
            prices[ticker] = rows
    payload = {
        "updated_at": now_msk().strftime("%Y-%m-%dT%H:%M:%S%z"),
        "eps": eps,
        "weights": weights,
        "prices": prices,
    }
    if not eps or not weights:
        if DASHBOARD_INPUTS.exists():
            warn("новые входы оценки рынка пустые, оставляю сохранённый файл")
            return json.loads(DASHBOARD_INPUTS.read_text(encoding="utf-8"))
        raise RuntimeError("нечего паковать: нет EPS или весов IMOEX")
    DERIVED_DIR.mkdir(parents=True, exist_ok=True)
    DASHBOARD_INPUTS.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    return payload


def load_valuation_inputs() -> dict[str, Any]:
    if DASHBOARD_INPUTS.exists():
        return json.loads(DASHBOARD_INPUTS.read_text(encoding="utf-8"))
    return pack_valuation_inputs()


def _eps_frame(rows: list[dict[str, Any]]) -> pd.DataFrame:
    frame = pd.DataFrame(rows)
    frame["date"] = pd.to_datetime(frame["date"])
    frame["eps"] = pd.to_numeric(frame["eps"], errors="coerce")
    return frame.dropna().sort_values("date")


def _close_frame(rows: list[dict[str, Any]]) -> pd.DataFrame:
    frame = pd.DataFrame(rows)
    frame["date"] = pd.to_datetime(frame["date"])
    frame["close"] = pd.to_numeric(frame["close"], errors="coerce")
    return frame.dropna().sort_values("date")


def _resolve_eps_rows(ticker: str, eps_map: dict[str, list[dict[str, Any]]]) -> list[dict[str, Any]] | None:
    key = ticker.upper()
    if key in eps_map:
        return eps_map[key]
    ordinary = PREF_TO_ORD.get(key)
    if ordinary and ordinary in eps_map:
        return eps_map[ordinary]
    alias = SMARTLAB_ALIASES.get(key)
    if alias and alias in eps_map:
        return eps_map[alias]
    return None


def recompute_imoex_local(years: int = 5) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Пересчёт IMOEX по локальным CSV дашборда и сохранённым EPS/весам."""
    inputs = load_valuation_inputs()
    prices = load_local_prices("IMOEX", index=True)
    if prices is None or prices.empty:
        raise RuntimeError("нет локальных закрытий IMOEX")
    end = prices["date"].max()
    start = end - pd.DateOffset(years=years)
    prices = prices[prices["date"] >= start].copy().reset_index(drop=True)
    weights = pd.DataFrame(inputs.get("weights") or [])
    if weights.empty:
        raise RuntimeError("нет весов IMOEX для оценки рынка")
    weights["date"] = pd.to_datetime(weights["date"])
    stock_eps: dict[str, pd.DataFrame] = {}
    stock_px: dict[str, pd.DataFrame] = {}
    packed_prices = inputs.get("prices") or {}
    tickers = set(weights["ticker"].astype(str).str.upper()) | set((inputs.get("eps") or {}))
    local_path = ROOT / "data" / "clean" / "prices_daily.csv"
    local_all = pd.read_csv(local_path, parse_dates=["date"]) if local_path.exists() else pd.DataFrame()
    if not local_all.empty:
        local_all["ticker"] = local_all["ticker"].astype(str).str.upper()
        local_all["close"] = pd.to_numeric(local_all["close"], errors="coerce")
    for ticker in sorted(tickers):
        eps_rows = _resolve_eps_rows(ticker, inputs.get("eps") or {})
        if not eps_rows:
            continue
        stock_eps[ticker] = _eps_frame(eps_rows)
        frames: list[pd.DataFrame] = []
        if ticker in packed_prices:
            frames.append(_close_frame(packed_prices[ticker]))
        if not local_all.empty:
            local_raw = local_all[local_all["ticker"] == ticker][["date", "close"]].dropna()
            if not local_raw.empty:
                frames.append(local_raw)
        if not frames:
            continue
        px = frames[0]
        for extra in frames[1:]:
            px = merge_prices(px, extra)
        px = px[px["date"] >= start].copy()
        if px.empty:
            continue
        stock_px[ticker] = adjust_splits(px)

    calendar = prices[["date"]].sort_values("date")
    aligned: dict[str, pd.DataFrame] = {}
    for ticker, px in stock_px.items():
        if ticker not in stock_eps:
            continue
        cal = calendar.copy()
        cal["date"] = as_day(cal["date"])
        px_sorted = px.sort_values("date").copy()
        px_sorted["date"] = as_day(px_sorted["date"])
        merged_px = pd.merge_asof(cal, px_sorted, on="date", direction="backward")
        merged_eps = align_eps(cal, stock_eps[ticker])
        aligned[ticker] = pd.DataFrame(
            {
                "close": merged_px["close"].to_numpy(),
                "eps": merged_eps.to_numpy(),
            }
        )

    weight_dates = sorted(weights["date"].drop_duplicates())
    snaps = {day: weights[weights["date"] == day] for day in weight_dates}
    eps_values: list[float] = []
    for i, row in prices.iterrows():
        day = row["date"]
        eligible = [d for d in weight_dates if d <= day]
        if not eligible:
            eps_values.append(math.nan)
            continue
        snap = snaps[eligible[-1]]
        inv = 0.0
        covered = 0.0
        for rec in snap.itertuples(index=False):
            panel = aligned.get(str(rec.ticker).upper())
            if panel is None:
                continue
            price = float(panel.at[i, "close"]) if pd.notna(panel.at[i, "close"]) else math.nan
            eps = float(panel.at[i, "eps"]) if pd.notna(panel.at[i, "eps"]) else math.nan
            if not math.isfinite(price) or not math.isfinite(eps) or eps <= 0 or price <= 0:
                continue
            pe = price / eps
            if pe <= PE_MIN or pe > PE_MAX:
                continue
            w = float(rec.weight)
            inv += w / pe
            covered += w
        if covered < MIN_INDEX_WEIGHT or inv <= 0:
            eps_values.append(math.nan)
            continue
        eps_values.append(float(row["close"]) / (covered / inv))

    frame = prices.copy()
    frame["eps"] = eps_values
    frame["pe"] = frame["close"] / frame["eps"]
    frame.loc[~frame["eps"].gt(0), "pe"] = math.nan
    quant = pe_quantiles(frame["pe"])
    frame["overvalued"] = frame["eps"] * quant["overvalued"]
    frame["fair"] = frame["eps"] * quant["fair"]
    frame["undervalued"] = frame["eps"] * quant["undervalued"]
    meta = {
        "ticker": "IMOEX",
        "price_source": "indices_daily",
        "eps_source": "dashboard_inputs",
        "quantiles": quant,
        "updated_at": now_msk().strftime("%Y-%m-%d %H:%M МСК"),
        "last_date": str(frame["date"].max().date()),
        "last_price": float(frame["close"].iloc[-1]),
        "last_eps": None if pd.isna(frame["eps"].iloc[-1]) else float(frame["eps"].iloc[-1]),
        "last_pe": None if pd.isna(frame["pe"].iloc[-1]) else float(frame["pe"].iloc[-1]),
    }
    return frame, meta


def frame_to_dashboard_payload(frame: pd.DataFrame, meta: dict[str, Any]) -> dict[str, Any]:
    view = frame.dropna(subset=["close"]).copy()
    last = view.dropna(subset=["eps"]).iloc[-1]
    q = meta["quantiles"]

    def series(col: str) -> list[float | None]:
        out: list[float | None] = []
        for value in view[col].tolist():
            if value is None or (isinstance(value, float) and not math.isfinite(value)) or pd.isna(value):
                out.append(None)
            else:
                out.append(round(float(value), 4))
        return out

    return {
        "ticker": "IMOEX",
        "title": "Оценка рынка — IMOEX",
        "as_of": str(pd.Timestamp(view["date"].max()).date()),
        "updated_at": meta.get("updated_at"),
        "price": round(float(last["close"]), 2),
        "eps": round(float(last["eps"]), 2),
        "pe": round(float(last["pe"]), 2),
        "quantiles": {
            "undervalued": round(float(q["undervalued"]), 2),
            "fair": round(float(q["fair"]), 2),
            "overvalued": round(float(q["overvalued"]), 2),
        },
        "bands": {
            "undervalued": round(float(last["undervalued"]), 2),
            "fair": round(float(last["fair"]), 2),
            "overvalued": round(float(last["overvalued"]), 2),
        },
        "dates": [str(pd.Timestamp(d).date()) for d in view["date"]],
        "close": series("close"),
        "undervalued": series("undervalued"),
        "fair": series("fair"),
        "overvalued": series("overvalued"),
        "note": (
            "Чёрная линия — закрытие IMOEX. Пунктиры — цена при P/E 25-го, 50-го и 75-го "
            "процентиля собственной истории индекса. Коридор США 10/15/20 не используется."
        ),
    }


def write_dashboard_valuation(years: int = 5, refresh_eps: bool = False) -> dict[str, Any]:
    """Пишет data/derived/market_valuation.json для вкладки дашборда."""
    if refresh_eps or not DASHBOARD_INPUTS.exists():
        try:
            # Полный пересчёт обновляет кэш EPS и весов, затем пакует их для следующих сборок.
            update_chart(ticker="IMOEX", years=years, html=False)
        except Exception as exc:  # noqa: BLE001
            warn(f"полное обновление оценки рынка не удалось ({exc})")
        cache_ready = CACHE_DIR.exists() and any(CACHE_DIR.glob("eps_*.csv"))
        if cache_ready or not DASHBOARD_INPUTS.exists():
            pack_valuation_inputs()
    elif CACHE_DIR.exists() and any(CACHE_DIR.glob("eps_*.csv")):
        pack_valuation_inputs()
    frame, meta = recompute_imoex_local(years=years)
    payload = frame_to_dashboard_payload(frame, meta)
    DERIVED_DIR.mkdir(parents=True, exist_ok=True)
    DASHBOARD_JSON.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    print(
        f"dashboard valuation {payload['as_of']}: цена {payload['price']}, "
        f"P/E {payload['pe']}, коридор "
        f"{payload['quantiles']['undervalued']}/{payload['quantiles']['fair']}/{payload['quantiles']['overvalued']}"
    )
    return payload


def load_dashboard_valuation() -> dict[str, Any] | None:
    if not DASHBOARD_JSON.exists():
        return None
    return json.loads(DASHBOARD_JSON.read_text(encoding="utf-8"))


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="График оценки рынка по квантилям P/E")
    parser.add_argument("--ticker", default="IMOEX", help="IMOEX или тикер акции, например SBER")
    parser.add_argument("--years", type=int, default=5, help="глубина истории для квантилей P/E")
    parser.add_argument("--out-dir", default="", help="каталог для PNG/HTML")
    parser.add_argument("--eps-csv", default="", help="CSV с колонками date,eps[,ticker]")
    parser.add_argument("--pe-csv", default="", help="CSV с колонками date,pe[,ticker]; EPS = цена / P/E")
    parser.add_argument("--no-html", action="store_true", help="не сохранять интерактивный HTML")
    parser.add_argument("--schedule", action="store_true", help="обновлять график по кругу")
    parser.add_argument("--interval-hours", type=float, default=24.0, help="шаг расписания в часах")
    parser.add_argument("--spx", action="store_true", help="американский аналог: S&P 500 и P/E 20/15/10")
    parser.add_argument("--compare", action="store_true", help="S&P 500 рядом с IMOEX")
    parser.add_argument("--dashboard", action="store_true", help="пересчитать ряд IMOEX для дашборда")
    parser.add_argument("--refresh-eps", action="store_true", help="вместе с --dashboard заново скачать EPS")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    warnings.filterwarnings("ignore", category=FutureWarning)
    args = parse_args(argv)
    if args.schedule:
        run_schedule(args)
        return 0
    out_dir = Path(args.out_dir) if args.out_dir else None
    if args.dashboard:
        write_dashboard_valuation(years=args.years, refresh_eps=args.refresh_eps)
        return 0
    if args.compare:
        update_comparison(out_dir=out_dir, years=args.years)
        return 0
    if args.spx:
        update_spx_chart(out_dir=out_dir)
        return 0
    update_chart(
        ticker=args.ticker,
        years=args.years,
        out_dir=Path(args.out_dir) if args.out_dir else None,
        eps_csv=Path(args.eps_csv) if args.eps_csv else None,
        pe_csv=Path(args.pe_csv) if args.pe_csv else None,
        html=not args.no_html,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
