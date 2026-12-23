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
    START,
    _csv_series,
    _get,
    _iss_history,
    _map_from_series,
    _series_from_map,
    overlay_local,
)

ROOT = Path(__file__).resolve().parents[1]
MACRO_CSV = ROOT / "data" / "clean" / "macro_monthly.csv"
OFZ_DAILY_CSV = ROOT / "data" / "clean" / "ofz_daily.csv"
OFZ_CURVE_CSV = ROOT / "data" / "clean" / "ofz_curve_daily.csv"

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


def _local_market(ticker: str) -> pd.Series:
    """Склеить индексный CSV и свечи. Более свежее закрытие CSV побеждает."""
    indexed = _csv_series(INDICES_CSV, "index", ticker)
    candles = _csv_series(CANDLES_CSV, "ticker", ticker)
    return _positive(overlay_local(indexed, candles))


def _needs_fetch(series: pd.Series, last_needed: str) -> bool:
    if series.empty or len(series) < 80:
        return True
    last = pd.Timestamp(series.index.max()).strftime("%Y-%m-%d")
    first = pd.Timestamp(series.index.min())
    stale = last < last_needed
    short = first > pd.Timestamp(START) + pd.Timedelta(days=40)
    return stale or short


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


def fetch_cbr_usd(start: str = START, end: str | None = None) -> pd.Series:
    """Официальный курс USD ЦБ, руб. за доллар."""
    end = end or date.today().isoformat()
    d1 = datetime.strptime(start, "%Y-%m-%d").strftime("%d/%m/%Y")
    d2 = datetime.strptime(end, "%Y-%m-%d").strftime("%d/%m/%Y")
    root = _cbr_xml(
        "https://www.cbr.ru/scripts/XML_dynamic.asp"
        f"?date_req1={d1}&date_req2={d2}&VAL_NM_RQ=R01235"
    )
    points: dict[str, float] = {}
    for node in root.iter():
        if not node.tag.endswith("Record"):
            continue
        stamp = node.attrib.get("Date") or ""
        value = None
        for child in list(node):
            if child.tag.endswith("Value") and child.text:
                value = float(child.text.replace(",", "."))
        if stamp and value:
            day = datetime.strptime(stamp, "%d.%m.%Y").strftime("%Y-%m-%d")
            points[day] = value
    if not points:
        return pd.Series(dtype=float)
    series = pd.Series(points, dtype=float)
    series.index = pd.to_datetime(series.index)
    return series.sort_index()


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

    extras["gldcbr"] = _map_from_series(gold_cbr)
    extras["slvcbr"] = _map_from_series(silver_cbr)
    extras["usdcbr"] = _map_from_series(usd_cbr)
    inputs["extras"] = extras
    # Предупреждения шагов не должны раздувать общий список стратегии.
    inputs["warnings"] = warnings[-40:]
    inputs["step_notes"] = notes[-12:]
    return inputs


def align_step_extras(extras: dict, index: pd.DatetimeIndex) -> dict[str, list]:
    """Выровнять ряды шагов на даты IMOEX для браузера."""
    from scripts.pring_strategy import align_rate

    out: dict[str, list] = {}
    for key in STEP_KEYS:
        aligned = align_rate(_series_from_map(extras.get(key)), index)
        out[key] = [None if pd.isna(value) else round(float(value), 4) for value in aligned]
    return out
