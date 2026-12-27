"""Ряды для пошагового разбора рынка Принга.

Стратегия IMOEX по-прежнему считает только свои входы. Этот модуль
добирает валюты, золото, серебро, сырьё и кривую КБД для экранов
«сверху вниз». Сбой одного ряда оставляет предупреждение и запасной ряд.
"""

from __future__ import annotations

import json
import xml.etree.ElementTree as ET
from datetime import date, datetime
from pathlib import Path

import pandas as pd

from scripts.pring_strategy import (
    CANDLES_CSV,
    INDICES_CSV,
    PRICES_CSV,
    START,
    _csv_series,
    _get,
    _iss_history,
    _map_from_series,
    _series_from_map,
    fetch_index,
    overlay_local,
)
from scripts.pring_cycle import FOOD_NAMES, SUMMER_SECTORS, WINTER_SECTORS, calibrate_cycle, splice_alias

ROOT = Path(__file__).resolve().parents[1]
MACRO_CSV = ROOT / "data" / "clean" / "macro_monthly.csv"
OFZ_DAILY_CSV = ROOT / "data" / "clean" / "ofz_daily.csv"
OFZ_CURVE_CSV = ROOT / "data" / "clean" / "ofz_curve_daily.csv"
CREDIT_CSV = ROOT / "data" / "clean" / "credit_indices_daily.csv"

# Корзина Bond Net New High. Коды RUCBITR* из запроса на ISS пустые,
# поэтому рядом лежат живые рейтинговые индексы Мосбиржи.
BNH_DEFAULT = (
    "RUGBITR1Y",
    "RUGBITR3Y",
    "RUGBITR5Y",
    "RUGBITR10Y",
    "RUCBITRAA",
    "RUCBITRBBB",
    "RUCBITRBB",
    "RUABITR",
)
BNH_ALIASES = {
    "RUCBITRAA": ("RUCBITRAA", "RUCBTRAAANS"),
    "RUCBITRBBB": ("RUCBITRBBB", "RUCBTRBBBNS"),
    "RUCBITRBB": ("RUCBITRBB", "RUCBTR2B3B", "RUCBTRB2B"),
}
BNH_KEYS = tuple(code.lower() for code in BNH_DEFAULT) + (
    "rucbtraaans",
    "rucbtrbbbns",
    "rucbtr2b3b",
    "rucbtrb2b",
    "rgbi",
)

# Валютная корзина Ruble Diffusion. Номинал ЦБ нужен, чтобы ряд был рублями за 1 единицу.
RD_PAIRS = (
    ("CNY/RUB", "cnyrub", "R01375", 1.0),
    ("USD/RUB", "usdrub", "R01235", 1.0),
    ("EUR/RUB", "eurrubcbr", "R01239", 1.0),
    ("GBP/RUB", "gbprub", "R01035", 1.0),
    ("JPY/RUB", "jpyrub", "R01820", 100.0),
    ("HKD/RUB", "hkdrub", "R01200", 1.0),
    ("TRY/RUB", "tryrub", "R01700J", 10.0),
    ("KZT/RUB", "kztrub", "R01335", 100.0),
)
RD_KEYS = tuple(item[1] for item in RD_PAIRS)

# Ключи, которые клиент рисует на шагах. Порядок не влияет на веса стратегии.
STEP_KEYS = (
    "usdrub",
    "cnyrub",
    "eurrub",
    "gldrub",
    "slvrub",
    "xau",
    "xag",
    "agro",
    "kbd2y",
    "kbd10y",
    "kbdspread",
)

# Ряды новых шагов цикла, барометров и Food Model. Стратегия их не читает.
CYCLE_INDEX_KEYS = (
    "mcftr",
    "moexcn",
    "moexfn",
    "moextn",
    "moexit",
    "moexeu",
    "moexre",
    "moexch",
    "rucbtrns",
    "rucbhytr",
)
FOOD_KEYS = tuple(item["ticker"].lower() for item in FOOD_NAMES) + ("agroeq", "five")


def _positive(series: pd.Series) -> pd.Series:
    if series.empty:
        return series
    out = series[series > 0]
    return out.sort_index()


def _fetch_path(path: str, start: str, end: str) -> pd.Series:
    rows = _iss_history(path, start, end)
    if not rows:
        return pd.Series(dtype=float)
    series = pd.Series({row["date"]: row["close"] for row in rows}, dtype=float)
    series.index = pd.to_datetime(series.index)
    return _positive(series)


def _fetch_candles(path: str, start: str, end: str) -> pd.Series:
    """Дневные свечи ISS. Страница 500 строк, история акций так грузится быстрее."""
    rows: list[tuple[str, float]] = []
    offset = 0
    while True:
        url = (
            f"https://iss.moex.com/iss{path}.json?from={start}&till={end}"
            f"&interval=24&start={offset}&iss.meta=off"
        )
        payload = json.loads(_get(url, timeout=30).decode("utf-8"))
        block = payload.get("candles") or {}
        cols = block.get("columns") or []
        chunk = block.get("data") or []
        if not chunk:
            break
        for item in chunk:
            rec = dict(zip(cols, item))
            close = rec.get("close")
            stamp = str(rec.get("begin") or "")[:10]
            if close is None or not stamp:
                continue
            rows.append((stamp, float(close)))
        if len(chunk) < 500:
            break
        offset += 500
    if not rows:
        return pd.Series(dtype=float)
    series = pd.Series({stamp: value for stamp, value in rows}, dtype=float)
    series.index = pd.to_datetime(series.index)
    return _positive(series)


def _local_market(ticker: str) -> pd.Series:
    """Склеить индексный CSV и свечи. Более свежее закрытие CSV побеждает."""
    indexed = _csv_series(INDICES_CSV, "index", ticker)
    candles = _csv_series(CANDLES_CSV, "ticker", ticker)
    return _positive(overlay_local(indexed, candles))


def _local_bond(ticker: str) -> pd.Series:
    """Локальная история облигационного индекса: общий CSV и кредитный CSV."""
    indexed = _csv_series(INDICES_CSV, "index", ticker)
    credit = _csv_series(CREDIT_CSV, "index", ticker)
    return _positive(overlay_local(indexed, credit))


def _index_score(series: pd.Series, window: int) -> pd.Series:
    """+1 новый максимум окна, -1 новый минимум, иначе 0. Мало точек — пусто."""
    clean = series.dropna()
    if clean.shape[0] < window:
        return pd.Series(dtype=float)
    roll_max = clean.rolling(window, min_periods=window).max()
    roll_min = clean.rolling(window, min_periods=window).min()
    score = pd.Series(0.0, index=clean.index)
    score = score.mask(clean >= roll_max, 1.0)
    score = score.mask(clean <= roll_min, -1.0)
    # Плоский ряд одновременно и максимум, и минимум: это не широтный сигнал.
    flat = roll_max.eq(roll_min) & roll_max.notna()
    score = score.mask(flat, 0.0)
    return score


def bond_net_new_high(
    basket: dict[str, pd.Series],
    window: int = 252,
    smooth: int = 10,
) -> pd.DataFrame:
    """Bond Net New High = среднее оценок корзины * 100, затем SMA."""
    scores = []
    highs = []
    lows = []
    for name, series in basket.items():
        score = _index_score(series, window)
        if score.empty:
            continue
        scores.append(score.rename(name))
        highs.append((score > 0).astype(float).rename(name))
        lows.append((score < 0).astype(float).rename(name))
    if not scores:
        return pd.DataFrame(columns=["bnh", "sma", "high_share", "low_share", "n"])
    score_frame = pd.concat(scores, axis=1)
    high_frame = pd.concat(highs, axis=1)
    low_frame = pd.concat(lows, axis=1)
    n = score_frame.notna().sum(axis=1)
    bnh = score_frame.sum(axis=1, min_count=1) / n.replace(0, pd.NA) * 100.0
    out = pd.DataFrame(
        {
            "bnh": bnh,
            "sma": bnh.rolling(smooth, min_periods=smooth).mean(),
            "high_share": high_frame.sum(axis=1, min_count=1) / n.replace(0, pd.NA) * 100.0,
            "low_share": low_frame.sum(axis=1, min_count=1) / n.replace(0, pd.NA) * 100.0,
            "n": n,
        }
    )
    return out


def _needs_fetch(series: pd.Series, last_needed: str) -> bool:
    if series.empty or len(series) < 80:
        return True
    last = pd.Timestamp(series.index.max()).strftime("%Y-%m-%d")
    first = pd.Timestamp(series.index.min())
    stale = last < last_needed
    short = first > pd.Timestamp(START) + pd.Timedelta(days=40)
    return stale or short


def _needs_tail(series: pd.Series, last_needed: str) -> bool:
    """Бумага могла выйти на биржу позже 2015 года. Короткий листинг сам по себе не дыра."""
    if series.empty or len(series) < 80:
        return True
    last = pd.Timestamp(series.index.max()).strftime("%Y-%m-%d")
    return last < last_needed


def _merge(base: pd.Series, fresh: pd.Series) -> pd.Series:
    if fresh.empty:
        return base
    if base.empty:
        return fresh
    out = pd.concat([base, fresh])
    return _positive(out[~out.index.duplicated(keep="last")].sort_index())


def _load_one(
    key: str,
    cached: pd.Series,
    local: pd.Series,
    paths: list[str],
    last_needed: str,
    fetch_missing: bool,
    warnings: list[str],
) -> pd.Series:
    series = overlay_local(cached, local)
    if fetch_missing and _needs_fetch(series, last_needed):
        # Короткий локальный ряд догружаем с 2015 года, а не только хвост.
        short = series.empty or len(series) < 80 or pd.Timestamp(series.index.min()) > pd.Timestamp(START) + pd.Timedelta(days=40)
        start = START if short else (
            pd.Timestamp(series.index.max()) - pd.Timedelta(days=12)
        ).strftime("%Y-%m-%d")
        start = max(START, start)
        for path in paths:
            fresh = pd.Series(dtype=float)
            candle_path = path[len("/history"):] + "/candles" if path.startswith("/history/") else ""
            if candle_path:
                try:
                    fresh = _fetch_candles(candle_path, start, date.today().isoformat())
                except Exception as exc:  # noqa: BLE001
                    warnings.append(f"{key} candles: {exc}")
                    fresh = pd.Series(dtype=float)
            # Пустой WHEAT на свечах не добираем медленной историей: ряд часто снят, а запрос висит.
            if fresh.empty and key != "agro":
                try:
                    fresh = _fetch_path(path, start, date.today().isoformat())
                except Exception as exc:  # noqa: BLE001
                    warnings.append(f"{key} ISS: {exc}")
                    fresh = pd.Series(dtype=float)
            if not fresh.empty:
                series = _merge(series, fresh)
                break
    series = overlay_local(series, local)
    return _positive(series)


def _cbr_xml(url: str) -> ET.Element:
    raw = _get(url, timeout=40)
    return ET.fromstring(raw)


def fetch_cbr_fx(val_code: str, start: str = START, end: str | None = None, nominal: float = 1.0) -> pd.Series:
    """Официальный курс ЦБ, руб. за 1 единицу валюты."""
    end = end or date.today().isoformat()
    d1 = datetime.strptime(start, "%Y-%m-%d").strftime("%d/%m/%Y")
    d2 = datetime.strptime(end, "%Y-%m-%d").strftime("%d/%m/%Y")
    root = _cbr_xml(
        "https://www.cbr.ru/scripts/XML_dynamic.asp"
        f"?date_req1={d1}&date_req2={d2}&VAL_NM_RQ={val_code}"
    )
    points: dict[str, float] = {}
    for node in root.iter():
        if not node.tag.endswith("Record"):
            continue
        stamp = node.attrib.get("Date") or ""
        value = None
        node_nominal = nominal
        for child in list(node):
            if child.tag.endswith("Value") and child.text:
                value = float(child.text.replace(",", "."))
            if child.tag.endswith("Nominal") and child.text:
                try:
                    node_nominal = float(child.text.replace(",", "."))
                except ValueError:
                    node_nominal = nominal
        if stamp and value and node_nominal:
            day = datetime.strptime(stamp, "%d.%m.%Y").strftime("%Y-%m-%d")
            points[day] = value / node_nominal
    if not points:
        return pd.Series(dtype=float)
    series = pd.Series(points, dtype=float)
    series.index = pd.to_datetime(series.index)
    return series.sort_index()


def fetch_cbr_usd(start: str = START, end: str | None = None) -> pd.Series:
    """Официальный курс USD ЦБ, руб. за доллар."""
    return fetch_cbr_fx("R01235", start, end, 1.0)


def fetch_cbr_metals(start: str = START, end: str | None = None) -> tuple[pd.Series, pd.Series]:
    """Учётные цены ЦБ: золото и серебро, руб. за грамм. Code 1 / Code 2."""
    end_day = datetime.strptime(end or date.today().isoformat(), "%Y-%m-%d")
    year = datetime.strptime(start, "%Y-%m-%d").year
    gold: dict[str, float] = {}
    silver: dict[str, float] = {}
    while year <= end_day.year:
        d1 = f"01/01/{year}"
        d2 = f"31/12/{year}" if year < end_day.year else end_day.strftime("%d/%m/%Y")
        try:
            root = _cbr_xml(
                f"https://www.cbr.ru/scripts/xml_metall.asp?date_req1={d1}&date_req2={d2}"
            )
        except Exception:
            year += 1
            continue
        for node in root.iter():
            if not node.tag.endswith("Record"):
                continue
            stamp = node.attrib.get("Date") or ""
            code = node.attrib.get("Code") or ""
            buy = None
            for child in list(node):
                if child.tag.endswith("Buy") and child.text:
                    buy = float(child.text.replace(",", "."))
            if not stamp or not buy:
                continue
            day = datetime.strptime(stamp, "%d.%m.%Y").strftime("%Y-%m-%d")
            if code == "1":
                gold[day] = buy
            elif code == "2":
                silver[day] = buy
        year += 1
    def _series(points: dict[str, float]) -> pd.Series:
        if not points:
            return pd.Series(dtype=float)
        series = pd.Series(points, dtype=float)
        series.index = pd.to_datetime(series.index)
        return series.sort_index()
    return _series(gold), _series(silver)


def _monthly_brent() -> pd.Series:
    if not MACRO_CSV.exists():
        return pd.Series(dtype=float)
    frame = pd.read_csv(MACRO_CSV)
    if "month" not in frame.columns or "brent_avg" not in frame.columns:
        return pd.Series(dtype=float)
    points = {}
    for row in frame.itertuples(index=False):
        month = str(getattr(row, "month", "") or "")
        try:
            value = float(getattr(row, "brent_avg"))
        except (TypeError, ValueError):
            continue
        if month and value > 0:
            points[month + "-15"] = value
    if not points:
        return pd.Series(dtype=float)
    series = pd.Series(points, dtype=float)
    series.index = pd.to_datetime(series.index)
    return series.sort_index()


def _interp_curve(years: float) -> pd.Series:
    """Доходность КБД из SU262* и официальных точек кривой."""
    by_date: dict[str, list[tuple[float, float]]] = {}
    if OFZ_DAILY_CSV.exists():
        frame = pd.read_csv(OFZ_DAILY_CSV)
        for row in frame.itertuples(index=False):
            secid = str(getattr(row, "secid", "") or "").upper()
            if not secid.startswith("SU262"):
                continue
            stamp = str(getattr(row, "date", "") or "")
            try:
                ytm = float(getattr(row, "ytm"))
                duration = float(getattr(row, "duration_days"))
            except (TypeError, ValueError):
                continue
            if stamp and ytm > 0 and duration > 0:
                by_date.setdefault(stamp, []).append((duration / 365.0, ytm))
    points: dict[str, float] = {}
    for stamp, pts in by_date.items():
        if len(pts) < 4:
            continue
        ordered = sorted(pts)
        value = None
        if years <= ordered[0][0]:
            value = ordered[0][1]
        elif years >= ordered[-1][0]:
            value = ordered[-1][1]
        else:
            for i in range(1, len(ordered)):
                x0, y0 = ordered[i - 1]
                x1, y1 = ordered[i]
                if x0 <= years <= x1 and x1 != x0:
                    value = y0 + (y1 - y0) * (years - x0) / (x1 - x0)
                    break
        if value is not None:
            points[stamp] = float(value)
    key = {2.0: "t_2y", 10.0: "t_10y"}.get(years)
    if key and OFZ_CURVE_CSV.exists():
        curve = pd.read_csv(OFZ_CURVE_CSV)
        if key in curve.columns:
            for row in curve.itertuples(index=False):
                stamp = str(getattr(row, "date", "") or "")
                try:
                    value = float(getattr(row, key))
                except (TypeError, ValueError):
                    continue
                if stamp:
                    points[stamp] = value
    if not points:
        return pd.Series(dtype=float)
    series = pd.Series(points, dtype=float)
    series.index = pd.to_datetime(series.index)
    return series.sort_index()


def ensure_step_inputs(inputs: dict, fetch_missing: bool = True) -> dict:
    """Догрузить ряды шагов. Уже скачанная история не качается заново целиком."""
    extras = dict(inputs.get("extras") or {})
    warnings = list(inputs.get("warnings") or [])
    notes: list[str] = []
    imoex = inputs.get("imoex") or {}
    last_needed = max(imoex) if imoex else date.today().isoformat()

    specs = {
        "usdrub": {
            "local": ("USD000UTSTOM", "USDRUBF"),
            "paths": [
                "/history/engines/currency/markets/selt/boards/CETS/securities/USD000UTSTOM",
                "/history/engines/futures/markets/forts/securities/USDRUBF",
            ],
        },
        "cnyrub": {
            "local": ("CNYRUB_TOM", "CNYRUBF"),
            "paths": [
                "/history/engines/currency/markets/selt/boards/CETS/securities/CNYRUB_TOM",
                "/history/engines/futures/markets/forts/securities/CNYRUBF",
            ],
        },
        "eurrub": {
            "local": ("EUR_RUB__TOM",),
            "paths": [
                "/history/engines/currency/markets/selt/boards/CETS/securities/EUR_RUB__TOM",
            ],
        },
        "gldrub": {
            "local": ("GLDRUB_TOM", "GLDRUBF", "RUGOLD"),
            "paths": [
                "/history/engines/currency/markets/selt/boards/CETS/securities/GLDRUB_TOM",
                "/history/engines/futures/markets/forts/securities/GLDRUBF",
            ],
        },
        "slvrub": {
            "local": ("SLVRUB_TOM", "SLVRUBF", "RUSILVER"),
            "paths": [
                "/history/engines/currency/markets/selt/boards/CETS/securities/SLVRUB_TOM",
                "/history/engines/futures/markets/forts/securities/SLVRUBF",
            ],
        },
        "agro": {
            "local": (),
            "paths": [
                "/history/engines/futures/markets/forts/securities/WHEAT",
            ],
        },
    }

    loaded: dict[str, pd.Series] = {}
    for key, spec in specs.items():
        local = pd.Series(dtype=float)
        for ticker in spec["local"]:
            local = overlay_local(local, _local_market(ticker))
        cached = _series_from_map(extras.get(key))
        loaded[key] = _load_one(
            key, cached, local, spec["paths"], last_needed, fetch_missing, warnings
        )

    # Brent уже есть в extras, но локальная история короткая.
    brent = overlay_local(_series_from_map(extras.get("brent")), _local_market("BR"))
    if fetch_missing and _needs_fetch(brent, last_needed):
        try:
            fresh = _fetch_path(
                "/history/engines/futures/markets/forts/securities/BR",
                START,
                date.today().isoformat(),
            )
            brent = _merge(brent, fresh)
        except Exception as exc:  # noqa: BLE001
            warnings.append(f"Brent ISS: {exc}")
    brent_short = brent.empty or pd.Timestamp(brent.index.min()) > pd.Timestamp(START) + pd.Timedelta(days=40)
    daily_brent = _local_market("BR")
    if brent_short:
        monthly = _monthly_brent()
        if not monthly.empty:
            brent = _merge(monthly, brent)
            notes.append("Дневной Brent короткий, ряд дополнен среднемесячным Brent.")
    if not daily_brent.empty and not brent.empty and brent.index.min() < daily_brent.index.min():
        anchor = daily_brent.index.min()
        prior = brent[brent.index < anchor]
        if not prior.empty and prior.iloc[-1]:
            # Склеить уровень на первой дневной точке, без скачка CRB.
            scale = float(daily_brent.iloc[0]) / float(prior.iloc[-1])
            scaled = brent.copy()
            scaled.loc[scaled.index < anchor] = scaled.loc[scaled.index < anchor] * scale
            brent = _merge(scaled, daily_brent)
    extras["brent"] = _map_from_series(brent)

    gold_cbr = _series_from_map(extras.get("gldcbr"))
    silver_cbr = _series_from_map(extras.get("slvcbr"))
    usd_cbr = _series_from_map(extras.get("usdcbr"))
    if fetch_missing and (
        _needs_fetch(gold_cbr, last_needed)
        or _needs_fetch(silver_cbr, last_needed)
        or _needs_fetch(usd_cbr, last_needed)
    ):
        try:
            if _needs_fetch(usd_cbr, last_needed):
                start = START if usd_cbr.empty else (
                    pd.Timestamp(usd_cbr.index.max()) - pd.Timedelta(days=12)
                ).strftime("%Y-%m-%d")
                usd_cbr = _merge(usd_cbr, fetch_cbr_usd(max(START, start)))
        except Exception as exc:  # noqa: BLE001
            warnings.append(f"USD ЦБ: {exc}")
        try:
            if _needs_fetch(gold_cbr, last_needed) or _needs_fetch(silver_cbr, last_needed):
                start = START if gold_cbr.empty else (
                    pd.Timestamp(gold_cbr.index.max()) - pd.Timedelta(days=12)
                ).strftime("%Y-%m-%d")
                fresh_gold, fresh_silver = fetch_cbr_metals(max(START, start))
                gold_cbr = _merge(gold_cbr, fresh_gold)
                silver_cbr = _merge(silver_cbr, fresh_silver)
        except Exception as exc:  # noqa: BLE001
            warnings.append(f"Металлы ЦБ: {exc}")

    def _short(series: pd.Series) -> bool:
        return series.empty or pd.Timestamp(series.index.min()) > pd.Timestamp(START) + pd.Timedelta(days=40)

    if _short(loaded["gldrub"]) and not gold_cbr.empty:
        loaded["gldrub"] = _merge(gold_cbr, loaded["gldrub"])
        notes.append("Золото РФ: биржевая история короткая, ранние годы взяты из учётной цены ЦБ.")
    if _short(loaded["slvrub"]) and not silver_cbr.empty:
        loaded["slvrub"] = _merge(silver_cbr, loaded["slvrub"])
        notes.append("Серебро РФ: биржевая история короткая, ранние годы взяты из учётной цены ЦБ.")

    # Мировое золото и серебро: учётная цена ЦБ в рублях / курс USD ЦБ.
    xau = _series_from_map(extras.get("xau"))
    xag = _series_from_map(extras.get("xag"))
    if not gold_cbr.empty and not usd_cbr.empty:
        joined = pd.concat([gold_cbr.rename("g"), usd_cbr.rename("u")], axis=1).sort_index()
        joined["u"] = joined["u"].ffill()
        xau = (joined["g"] / joined["u"] * 31.1034768).dropna()
        notes.append("Мировое золото: прокси XAU = учётная цена ЦБ / курс USD ЦБ, долл./унция.")
    elif loaded["gldrub"].empty is False and not loaded["usdrub"].empty:
        joined = pd.concat(
            [loaded["gldrub"].rename("g"), loaded["usdrub"].rename("u")], axis=1
        ).sort_index()
        joined = joined.ffill()
        xau = (joined["g"] / joined["u"] * 31.1034768).dropna()
        notes.append("Мировое золото: GC=F недоступен, прокси из золота РФ / USD/RUB.")
    if not silver_cbr.empty and not usd_cbr.empty:
        joined = pd.concat([silver_cbr.rename("g"), usd_cbr.rename("u")], axis=1).sort_index()
        joined["u"] = joined["u"].ffill()
        xag = (joined["g"] / joined["u"] * 31.1034768).dropna()
        notes.append("Мировое серебро: прокси XAG = учётная цена ЦБ / курс USD ЦБ.")
    loaded["xau"] = _positive(xau)
    loaded["xag"] = _positive(xag)

    if not usd_cbr.empty:
        # USD000UTSTOM обрывался в 2024–2025. Дыру закрывает официальный курс ЦБ,
        # биржевое закрытие остаётся там, где оно есть.
        loaded["usdrub"] = _merge(usd_cbr, loaded["usdrub"])
        notes.append("USD/RUB: пропуски биржевого ряда закрыты официальным курсом ЦБ.")
    elif _short(loaded["usdrub"]) and not usd_cbr.empty:
        loaded["usdrub"] = _merge(usd_cbr, loaded["usdrub"])
        notes.append("USD/RUB: биржевая история короткая, ранние годы взяты из курса ЦБ.")
    if not loaded["eurrub"].empty:
        eur_last = pd.Timestamp(loaded["eurrub"].index.max()).strftime("%Y-%m-%d")
        if eur_last < last_needed:
            notes.append(f"EUR/RUB обрывается {eur_last}. Для свежего среза запасной ряд — USD/RUB.")
    if loaded["cnyrub"].empty and not loaded["usdrub"].empty:
        notes.append("CNY/RUB недоступен. На шаге валют запасной ряд — USD/RUB и EUR/RUB.")
    if loaded["agro"].empty:
        notes.append("Агро-ряд Мосбиржи недоступен. CRB-прокси собран из Brent и металлов.")

    kbd10 = overlay_local(_series_from_map(extras.get("ofz10y")), _interp_curve(10.0))
    kbd2 = overlay_local(_series_from_map(extras.get("kbd2y")), _interp_curve(2.0))
    spread = (kbd10 - kbd2).dropna() if not kbd10.empty and not kbd2.empty else pd.Series(dtype=float)
    loaded["kbd10y"] = kbd10
    loaded["kbd2y"] = kbd2
    loaded["kbdspread"] = spread
    if kbd10.empty:
        warnings.append("КБД 10Y недоступна для сводки LEI.")
    if spread.empty:
        warnings.append("Спред КБД 10Y−2Y недоступен.")

    for key in STEP_KEYS:
        extras[key] = _map_from_series(loaded.get(key, pd.Series(dtype=float)))
        if key not in ("eurrub", "agro", "kbd2y") and not extras[key]:
            warnings.append(f"{key}: ряда нет, шаг покажет предупреждение")

    bnh_notes, bnh_meta = _load_bnh_basket(extras, last_needed, fetch_missing, warnings)
    notes.extend(bnh_notes)
    rd_notes, rd_meta = _load_ruble_pairs(extras, loaded, last_needed, fetch_missing, warnings)
    notes.extend(rd_notes)

    extras["gldcbr"] = _map_from_series(gold_cbr)
    extras["slvcbr"] = _map_from_series(silver_cbr)
    extras["usdcbr"] = _map_from_series(usd_cbr)
    cycle_notes, cycle_meta = _load_cycle_extras(extras, last_needed, fetch_missing, warnings)
    notes.extend(cycle_notes)
    inputs["extras"] = extras
    inputs["bnh_meta"] = bnh_meta
    inputs["bnh_notes"] = bnh_notes
    inputs["rd_meta"] = rd_meta
    inputs["rd_notes"] = rd_notes
    inputs["cycle_meta"] = cycle_meta
    inputs["cycle_notes"] = cycle_notes
    inputs["cycle_rf"] = _cycle_calibration(inputs)
    # Предупреждения шагов не должны раздувать общий список стратегии.
    inputs["warnings"] = warnings[-40:]
    inputs["step_notes"] = notes[-24:]
    return inputs


def _local_share(ticker: str) -> pd.Series:
    prices = _csv_series(PRICES_CSV, "ticker", ticker)
    candles = _csv_series(CANDLES_CSV, "ticker", ticker)
    return _positive(overlay_local(prices, candles))


def _fetch_share(ticker: str, start: str, end: str) -> pd.Series:
    try:
        candles = _fetch_candles(
            f"/engines/stock/markets/shares/boards/TQBR/securities/{ticker}/candles",
            start,
            end,
        )
        if not candles.empty:
            return candles
    except Exception:
        candles = pd.Series(dtype=float)
    return _fetch_path(
        f"/history/engines/stock/markets/shares/boards/TQBR/securities/{ticker}",
        start,
        end,
    )


def _load_cycle_one(
    key: str,
    cached: pd.Series,
    local: pd.Series,
    last_needed: str,
    fetch_missing: bool,
    warnings: list[str],
    fetch_fn,
) -> pd.Series:
    series = overlay_local(cached, local)
    if fetch_missing and _needs_tail(series, last_needed):
        short = series.empty or len(series) < 80
        start = START if short else (
            pd.Timestamp(series.dropna().index.max()) - pd.Timedelta(days=12)
        ).strftime("%Y-%m-%d")
        try:
            fresh = fetch_fn(max(START, start), date.today().isoformat())
        except Exception as exc:  # noqa: BLE001
            warnings.append(f"{key} ISS: {exc}")
            fresh = pd.Series(dtype=float)
        if not fresh.empty:
            series = _merge(series, fresh)
    return _positive(overlay_local(series, local))


def _load_cycle_extras(
    extras: dict,
    last_needed: str,
    fetch_missing: bool,
    warnings: list[str],
) -> tuple[list[str], dict]:
    """Догрузить индексы цикла, кредит и продовольственную корзину."""
    notes: list[str] = []
    loaded_food: list[str] = []
    missing_food: list[str] = []

    index_names = {
        "mcftr": "MCFTR",
        "moexcn": "MOEXCN",
        "moexfn": "MOEXFN",
        "moextn": "MOEXTN",
        "moexit": "MOEXIT",
        "moexeu": "MOEXEU",
        "moexre": "MOEXRE",
        "moexch": "MOEXCH",
        "rucbtrns": "RUCBTRNS",
        "rucbhytr": "RUCBHYTR",
    }
    for key, secid in index_names.items():
        local = _local_bond(secid) if key.startswith("rucb") else _local_market(secid)
        extras[key] = _map_from_series(
            _load_cycle_one(
                key,
                _series_from_map(extras.get(key)),
                local,
                last_needed,
                fetch_missing,
                warnings,
                lambda start, end, code=secid: (
                    _fetch_candles(f"/engines/stock/markets/index/securities/{code}/candles", start, end)
                    if code not in ("RUCBTRNS", "RUCBHYTR")
                    else fetch_index(code, start, end)
                ),
            )
        )

    food_parts: dict[str, pd.Series] = {}
    for item in FOOD_NAMES:
        ticker = item["ticker"]
        alias = item.get("alias")
        local = _local_share(ticker)
        series = _load_cycle_one(
            ticker.lower(),
            _series_from_map(extras.get(ticker.lower())),
            local,
            last_needed,
            fetch_missing,
            warnings,
            lambda start, end, code=ticker: _fetch_share(code, start, end),
        )
        if alias:
            alias_local = _local_share(alias)
            alias_series = _load_cycle_one(
                alias.lower(),
                _series_from_map(extras.get(alias.lower())),
                alias_local,
                last_needed,
                fetch_missing,
                warnings,
                lambda start, end, code=alias: _fetch_share(code, start, end),
            )
            extras["agroeq" if alias == "AGRO" else alias.lower()] = _map_from_series(alias_series)
            series = splice_alias(alias_series, series)
            if not alias_series.empty and series.index.min() <= alias_series.index.min():
                notes.append(f"{ticker}: ранняя история склеена с {alias}.")
        extras[ticker.lower()] = _map_from_series(series)
        if series.dropna().shape[0] >= 80:
            loaded_food.append(ticker)
            food_parts[ticker] = series
        else:
            missing_food.append(ticker)
            notes.append(f"{ticker}: ряда мало, Food Model считает корзину без этой бумаги.")

    if extras.get("agro"):
        notes.append("Пшеничный фьючерс Мосбиржи доступен и показан рядом с продовольственной корзиной.")
    else:
        notes.append("Пшеничный фьючерс пуст. Зерно в Food Model представляет акция NKHP.")
    if len(loaded_food) < 3:
        notes.append("Продовольственных бумаг меньше трёх, прокси корзины слабый.")
    else:
        notes.append("Food Model: равный вес " + ", ".join(loaded_food) + ".")

    meta = {
        "food": [
            {"ticker": item["ticker"], "role": item["role"], "group": item["group"], "alias": item.get("alias")}
            for item in FOOD_NAMES
        ],
        "loaded": loaded_food,
        "missing": missing_food,
        "summer": list(SUMMER_SECTORS),
        "winter": list(WINTER_SECTORS),
        "n_food": len(loaded_food),
    }
    return notes, meta


def _cycle_calibration(inputs: dict) -> dict:
    extras = inputs.get("extras") or {}
    imoex = _series_from_map(inputs.get("imoex"))
    bonds = _series_from_map(extras.get("rgbitr"))
    if bonds.empty:
        bonds = _series_from_map(extras.get("rgbi"))
    commodities = _series_from_map(extras.get("brent"))
    metal = _series_from_map(extras.get("moexmm"))
    if not commodities.empty and not metal.empty:
        joined = pd.concat({"b": commodities, "m": metal}, axis=1).sort_index().ffill().dropna()
        if not joined.empty:
            commodities = (joined["b"] / joined["b"].iloc[0] * 0.5 + joined["m"] / joined["m"].iloc[0] * 0.5) * 100.0
    cash = _series_from_map((inputs.get("rates") or {}).get("ruonia"))
    total = _series_from_map(extras.get("mcftr"))
    if imoex.empty or bonds.empty or commodities.empty or cash.empty:
        return {"ok": False, "why": "Для калибровки весов не хватает IMOEX, RGBITR, сырья или RUONIA."}
    try:
        fitted = calibrate_cycle(imoex, bonds, commodities, cash, total)
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "why": f"Калибровка весов не собралась: {exc}"}
    fitted["ok"] = True
    return fitted


def _load_bnh_series(
    ticker: str,
    extras: dict,
    last_needed: str,
    fetch_missing: bool,
    warnings: list[str],
    use_cache: bool = True,
) -> pd.Series:
    """Догрузить один облигационный индекс. Короткий ряд качается с 2015 года."""
    key = ticker.lower()
    # Кэш запрошенного кода нельзя брать повторно: туда уже мог лечь ряд алиаса.
    cached = _series_from_map(extras.get(key)) if use_cache else pd.Series(dtype=float)
    local = _local_bond(ticker)
    series = overlay_local(cached, local)
    clean = series.dropna()
    # Индекс может начинаться позже 2015 года. Если хвост свежий и точек хватает
    # на окно 52 недель, полную историю заново не качаем.
    stale = clean.empty or pd.Timestamp(clean.index.max()).strftime("%Y-%m-%d") < last_needed
    short = clean.shape[0] < 260
    if fetch_missing and (stale or short):
        start = START if short or clean.empty else (
            pd.Timestamp(clean.index.max()) - pd.Timedelta(days=12)
        ).strftime("%Y-%m-%d")
        try:
            fresh = _fetch_path(
                f"/history/engines/stock/markets/index/securities/{ticker}",
                max(START, start),
                date.today().isoformat(),
            )
            series = _merge(series, fresh)
        except Exception as exc:  # noqa: BLE001
            warnings.append(f"{key} ISS: {exc}")
    series = overlay_local(series, local)
    return _positive(series)


def _probe_bnh_series(
    ticker: str,
    extras: dict,
    last_needed: str,
    fetch_missing: bool,
    warnings: list[str],
) -> pd.Series:
    """Короткий хвост запрошенного кода: пустой или оборванный ряд не качаем с 2015 года."""
    local = _local_bond(ticker)
    series = local
    if fetch_missing:
        start = (pd.Timestamp(last_needed) - pd.Timedelta(days=40)).strftime("%Y-%m-%d")
        try:
            fresh = _fetch_path(
                f"/history/engines/stock/markets/index/securities/{ticker}",
                start,
                date.today().isoformat(),
            )
            series = _merge(series, fresh)
            if series.dropna().empty:
                # Хвост пуст: смотрим, не оборвался ли код раньше, без истории с 2015 года.
                older = _fetch_path(
                    f"/history/engines/stock/markets/index/securities/{ticker}",
                    "2022-01-01",
                    date.today().isoformat(),
                )
                series = _merge(series, older)
        except Exception as exc:  # noqa: BLE001
            warnings.append(f"{ticker} ISS: {exc}")
    if series.dropna().shape[0] >= 80 and pd.Timestamp(series.dropna().index.max()).strftime("%Y-%m-%d") >= last_needed:
        return _load_bnh_series(ticker, extras, last_needed, fetch_missing, warnings)
    return _positive(series)


def _load_bnh_basket(
    extras: dict,
    last_needed: str,
    fetch_missing: bool,
    warnings: list[str],
) -> tuple[list[str], dict]:
    """Собрать корзину Bond Net New High. Недоступный индекс пропускается."""
    notes: list[str] = []
    resolved: dict[str, str] = {}
    loaded_n = 0
    wanted = list(BNH_DEFAULT) + ["RGBI"]
    for requested in wanted:
        candidates = BNH_ALIASES.get(requested, (requested,))
        chosen = ""
        series = pd.Series(dtype=float)
        stale_name = ""
        for ticker in candidates:
            if ticker == requested and requested in BNH_ALIASES:
                # Сначала проверяем сам запрошенный код коротким хвостом, без полной истории.
                series = _probe_bnh_series(ticker, extras, last_needed, fetch_missing, warnings)
            else:
                series = _load_bnh_series(ticker, extras, last_needed, fetch_missing, warnings)
            extras[ticker.lower()] = _map_from_series(series) if not series.empty else (extras.get(ticker.lower()) or {})
            clean = series.dropna()
            if clean.shape[0] < 80:
                # Короткий хвост пустого или оборванного кода не затирает уже скачанный алиас.
                if ticker != requested:
                    series = _load_bnh_series(ticker, extras, last_needed, fetch_missing, warnings)
                    extras[ticker.lower()] = _map_from_series(series)
                    clean = series.dropna()
                if clean.shape[0] < 80:
                    continue
            last = pd.Timestamp(clean.index.max()).strftime("%Y-%m-%d")
            # Ряд, оборвавшийся раньше последнего закрытия IMOEX, в широту не берём.
            if last < last_needed:
                stale_name = f"{ticker} оборвался {last}"
                continue
            chosen = ticker
            break
        if not chosen:
            extra = f" ({stale_name})" if stale_name else ""
            notes.append(f"{requested}: индекс недоступен{extra}, корзина Bond Net New High его пропускает.")
            extras[requested.lower()] = extras.get(requested.lower()) or {}
            continue
        extras[requested.lower()] = _map_from_series(series)
        resolved[requested] = chosen
        if requested != "RGBI":
            loaded_n += 1
        if chosen != requested:
            why = f"{requested}: {stale_name}, взят {chosen}." if stale_name else f"{requested}: на ISS ряда нет, взят {chosen}."
            notes.append(why)
    if loaded_n < 2:
        notes.append("Индексов облигаций мало, Bond Net New High падает на RGBI.")
        if extras.get("rgbi"):
            extras["rgbi"] = extras.get("rgbi")
    meta = {
        "default": list(BNH_DEFAULT),
        "resolved": resolved,
        "loaded": loaded_n,
        "wanted": len(BNH_DEFAULT),
    }
    return notes, meta


def ruble_diffusion(
    basket: dict[str, pd.Series],
    sma_n: int = 40,
    smooth: int = 10,
) -> pd.DataFrame:
    """Diffusion = доля пар выше своей SMA, затем сглаживание."""
    flags = []
    for name, series in basket.items():
        clean = series.dropna()
        if clean.shape[0] < sma_n:
            continue
        avg = clean.rolling(sma_n, min_periods=sma_n).mean()
        flags.append((clean > avg).astype(float).rename(name))
    if not flags:
        return pd.DataFrame(columns=["diffusion", "sma", "n"])
    frame = pd.concat(flags, axis=1)
    n = frame.notna().sum(axis=1)
    diffusion = frame.sum(axis=1, min_count=1) / n.replace(0, pd.NA) * 100.0
    return pd.DataFrame(
        {
            "diffusion": diffusion,
            "sma": diffusion.rolling(smooth, min_periods=smooth).mean(),
            "n": n,
        }
    )


def _fresh_fx(series: pd.Series, last_needed: str) -> bool:
    clean = series.dropna()
    if clean.shape[0] < 80:
        return False
    return pd.Timestamp(clean.index.max()).strftime("%Y-%m-%d") >= last_needed


def _load_ruble_pairs(
    extras: dict,
    loaded: dict,
    last_needed: str,
    fetch_missing: bool,
    warnings: list[str],
) -> tuple[list[str], dict]:
    """Собрать валютную корзину. CNY и USD берутся из уже загруженных рядов, фон — из ЦБ."""
    notes: list[str] = []
    resolved: dict[str, str] = {}
    for label, key, code, nominal in RD_PAIRS:
        market = loaded.get("eurrub" if key == "eurrubcbr" else key, pd.Series(dtype=float))
        cached = _series_from_map(extras.get(key))
        # CNY и USD оставляем биржевыми, если ряд свежий. Фон и дыры закрывает ЦБ.
        prefer_market = key in ("cnyrub", "usdrub") and _fresh_fx(market, last_needed)
        series = market if prefer_market else overlay_local(cached, market)
        if fetch_missing and not prefer_market and not _fresh_fx(series, last_needed):
            short = series.dropna().shape[0] < 80
            start = START if short else (
                pd.Timestamp(series.dropna().index.max()) - pd.Timedelta(days=12)
            ).strftime("%Y-%m-%d")
            try:
                fresh = fetch_cbr_fx(code, max(START, start), date.today().isoformat(), nominal)
                series = fresh if short else _merge(series, fresh)
            except Exception as exc:  # noqa: BLE001
                warnings.append(f"{label} ЦБ: {exc}")
        if not prefer_market and key not in ("cnyrub", "usdrub") and _fresh_fx(series, last_needed):
            notes.append(f"{label}: официальный курс ЦБ.")
        elif key in ("cnyrub", "usdrub") and not prefer_market and _fresh_fx(series, last_needed):
            notes.append(f"{label}: биржевой ряд недоступен, взят курс ЦБ.")
        extras[key] = _map_from_series(series)
        if series.dropna().shape[0] >= 80:
            resolved[label] = key
        else:
            notes.append(f"{label}: пара недоступна, Ruble Diffusion её пропускает.")
    if "CNY/RUB" not in resolved:
        notes.append("CNY/RUB недоступен, основной сигнал диффузии не строится.")
    if "USD/RUB" not in resolved:
        notes.append("USD/RUB недоступен, подтверждение долларом не строится.")
    meta = {"pairs": [item[0] for item in RD_PAIRS], "resolved": resolved, "loaded": len(resolved)}
    return notes, meta


def align_step_extras(extras: dict, index: pd.DatetimeIndex) -> dict[str, list]:
    """Выровнять ряды шагов на даты IMOEX для браузера."""
    from scripts.pring_strategy import align_rate

    out: dict[str, list] = {}
    keys = list(STEP_KEYS) + [key for key in BNH_KEYS if key not in STEP_KEYS]
    keys += [key for key in RD_KEYS if key not in keys]
    keys += [key for key in CYCLE_INDEX_KEYS if key not in keys]
    keys += [key for key in FOOD_KEYS if key not in keys]
    for key in keys:
        aligned = align_rate(_series_from_map(extras.get(key)), index)
        out[key] = [None if pd.isna(value) else round(float(value), 4) for value in aligned]
    return out
