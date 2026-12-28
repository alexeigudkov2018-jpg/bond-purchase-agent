"""Financial Velocity vs GDP/M2 (РФ) — макро V = GDP/M2 и финансовая ликвидность по Прингу.

Пишет data/financial_velocity.csv и отдаёт компактный JSON для дашборда.
Источники: ЦБ M2 (xlsx), World Bank GDP (LCU), Мосбиржа (indices, prices_daily).
"""

from __future__ import annotations

import csv
import json
import subprocess
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CLEAN = ROOT / "data" / "clean"
DATA = ROOT / "data"
OUT_CSV = DATA / "financial_velocity.csv"
INDICES = CLEAN / "indices_daily.csv"
PRICES = CLEAN / "prices_daily.csv"
GDP_CACHE = CLEAN / "gdp_nominal_annual.csv"
M2_XLSX_URL = "https://www.cbr.ru/vfs/statistics/credit_statistics/monetary_agg.xlsx"
WB_GDP_URL = (
    "https://api.worldbank.org/v2/country/RUS/indicator/NY.GDP.MKTP.CN.AD"
    "?format=json&per_page=80&date=2010:2030"
)
START_MONTH = "2021-01"


def _curl(url: str, timeout_s: int = 60) -> bytes:
    tmp = Path(tempfile.mkstemp(prefix="fv_", suffix=".bin")[1])
    try:
        subprocess.run(
            ["curl", "-sk", "--max-time", str(timeout_s), "-o", str(tmp), url],
            check=True,
            timeout=timeout_s + 15,
        )
        raw = tmp.read_bytes()
        if len(raw) < 40:
            raise RuntimeError("empty response")
        return raw
    finally:
        tmp.unlink(missing_ok=True)


def fetch_m2_monthly_bn() -> pd.Series:
    """M2, млрд руб., конец месяца (ЦБ)."""
    try:
        import openpyxl  # type: ignore
    except ImportError:
        subprocess.run(
            ["python3", "-m", "pip", "install", "-q", "openpyxl"],
            check=False,
            timeout=120,
        )
        import openpyxl  # type: ignore

    raw = _curl(M2_XLSX_URL)
    tmp = Path(tempfile.mkstemp(prefix="m2_", suffix=".xlsx")[1])
    try:
        tmp.write_bytes(raw)
        wb = openpyxl.load_workbook(tmp, read_only=True, data_only=True)
        ws = wb["Денежные агрегаты"]
        header = None
        m2_row = None
        for row in ws.iter_rows(values_only=True):
            if header is None:
                header = list(row)
                continue
            label = str(row[0] or "")
            if label.strip() == "Денежный агрегат М2":
                m2_row = row
                break
        if header is None or m2_row is None:
            raise ValueError("M2 row missing in CBR xlsx")
        dates = [d for d in header[1:] if d is not None]
        vals = list(m2_row[1 : 1 + len(dates)])
        points: dict[pd.Timestamp, float] = {}
        for d, v in zip(dates, vals):
            if v is None:
                continue
            if hasattr(d, "strftime"):
                stamp = pd.Timestamp(d.year, d.month, 1)
            else:
                stamp = pd.Timestamp(str(d)[:7] + "-01")
            points[stamp] = float(v)
        if not points:
            raise ValueError("M2 series empty")
        return pd.Series(points).sort_index()
    finally:
        tmp.unlink(missing_ok=True)


def fetch_gdp_annual_bn() -> pd.Series:
    """Номинальный ВВП, млрд руб. (World Bank LCU → /1e9)."""
    if GDP_CACHE.exists():
        rows = list(csv.DictReader(GDP_CACHE.open(encoding="utf-8")))
        if rows:
            pts = {}
            for row in rows:
                y = int(row["year"])
                bn = float(row["gdp_bn"])
                pts[pd.Timestamp(f"{y}-01-01")] = bn
            return pd.Series(pts).sort_index()
    payload = json.loads(_curl(WB_GDP_URL, 45).decode("utf-8"))
    rows = payload[1] if isinstance(payload, list) and len(payload) > 1 else []
    out_rows: list[dict[str, Any]] = []
    pts: dict[pd.Timestamp, float] = {}
    for row in rows:
        if not row or row.get("value") is None:
            continue
        year = int(row["date"])
        bn = float(row["value"]) / 1e9
        pts[pd.Timestamp(f"{year}-01-01")] = bn
        out_rows.append({"year": year, "gdp_bn": round(bn, 3), "source": "worldbank"})
    out_rows.sort(key=lambda r: r["year"])
    CLEAN.mkdir(parents=True, exist_ok=True)
    with GDP_CACHE.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["year", "gdp_bn", "source"])
        w.writeheader()
        w.writerows(out_rows)
    return pd.Series(pts).sort_index()


def _load_index_monthly(secid: str) -> pd.Series:
    if not INDICES.exists():
        return pd.Series(dtype=float)
    frame = pd.read_csv(INDICES, usecols=["date", "index", "close"])
    frame = frame[frame["index"].str.upper() == secid.upper()]
    if frame.empty:
        return pd.Series(dtype=float)
    frame["date"] = pd.to_datetime(frame["date"])
    frame = frame.sort_values("date")
    frame["month"] = frame["date"].dt.to_period("M").dt.to_timestamp()
    return frame.groupby("month")["close"].last()


def _monthly_stock_turnover_bn() -> pd.Series:
    if not PRICES.exists():
        return pd.Series(dtype=float)
    acc: dict[pd.Timestamp, float] = {}
    with PRICES.open(encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            d = (row.get("date") or "")[:10]
            if d < "2021-01-01":
                continue
            try:
                vol = float(row.get("volume_rub") or 0)
            except (TypeError, ValueError):
                vol = 0.0
            if vol <= 0:
                continue
            month = pd.Timestamp(d[:7] + "-01")
            acc[month] = acc.get(month, 0.0) + vol
    if not acc:
        return pd.Series(dtype=float)
    return pd.Series({k: v / 1e9 for k, v in acc.items()}).sort_index()


def _monthly_boards() -> dict[str, pd.Series]:
    """Обороты TQBR/TQOB/TQCB/ДР и капа IMOEX; fallback — prices_daily."""
    empty = {
        "tqbr": pd.Series(dtype=float),
        "tqob": pd.Series(dtype=float),
        "tqcb": pd.Series(dtype=float),
        "mm": pd.Series(dtype=float),
        "total": pd.Series(dtype=float),
        "cap": pd.Series(dtype=float),
    }
    try:
        from scripts.aggregate_moex_turnover import monthly_from_csv

        months = monthly_from_csv()
    except Exception as exc:  # noqa: BLE001
        print(f"turnover csv: {exc}")
        months = {}
    if months:
        def col(name: str) -> pd.Series:
            pts = {
                pd.Timestamp(f"{k}-01"): float(v.get(name) or 0)
                for k, v in months.items()
            }
            return pd.Series(pts).sort_index()

        return {
            "tqbr": col("tqbr_bn"),
            "tqob": col("tqob_bn"),
            "tqcb": col("tqcb_bn"),
            "mm": col("mm_bn"),
            "total": col("total_bn"),
            "cap": col("cap_bn"),
        }
    stock = _monthly_stock_turnover_bn()
    empty["tqbr"] = stock
    empty["total"] = stock
    return empty


def _cpi_yoy_series() -> pd.Series:
    try:
        from scripts.fetch_yardeni_macro import fetch_cpi_history_html

        rows = fetch_cpi_history_html()
    except Exception as exc:  # noqa: BLE001
        print(f"cpi: {exc}")
        return pd.Series(dtype=float)
    pts = {}
    for row in rows:
        m = row.get("month")
        v = row.get("cpi_yoy")
        if m and v is not None:
            pts[pd.Timestamp(str(m) + "-01")] = float(v)
    return pd.Series(pts).sort_index()


def _ppi_yoy_series() -> pd.Series:
    """PPI г/г, World Bank wholesale prices; soft-fail."""
    cache = CLEAN / "ppi_yoy_annual.csv"
    pts: dict[pd.Timestamp, float] = {}
    if cache.exists():
        for row in csv.DictReader(cache.open(encoding="utf-8")):
            try:
                y = int(row["year"])
                pts[pd.Timestamp(f"{y}-01-01")] = float(row["ppi_yoy"])
            except (KeyError, TypeError, ValueError):
                continue
        if pts:
            return pd.Series(pts).sort_index()
    url = (
        "https://api.worldbank.org/v2/country/RUS/indicator/FP.WPI.TOTL.ZG"
        "?format=json&per_page=80&date=2010:2030"
    )
    try:
        payload = json.loads(_curl(url, 40).decode("utf-8"))
        rows = payload[1] if isinstance(payload, list) and len(payload) > 1 else []
    except Exception as exc:  # noqa: BLE001
        print(f"ppi: {exc}")
        return pd.Series(dtype=float)
    out_rows = []
    for row in rows:
        if not row or row.get("value") is None:
            continue
        year = int(row["date"])
        val = float(row["value"])
        pts[pd.Timestamp(f"{year}-01-01")] = val
        out_rows.append({"year": year, "ppi_yoy": round(val, 3), "source": "worldbank_wpi"})
    if out_rows:
        CLEAN.mkdir(parents=True, exist_ok=True)
        with cache.open("w", encoding="utf-8", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=["year", "ppi_yoy", "source"])
            w.writeheader()
            w.writerows(sorted(out_rows, key=lambda r: r["year"]))
    return pd.Series(pts).sort_index()


def _ffill_annual_to_months(annual: pd.Series, months: list[pd.Timestamp]) -> pd.Series:
    if annual.empty:
        return pd.Series(dtype=float)
    pts = {}
    for stamp in months:
        match = annual[annual.index.year <= stamp.year]
        if not match.empty:
            pts[stamp] = float(match.iloc[-1])
    return pd.Series(pts).sort_index()


def _roc_pct(series: pd.Series, months: int) -> pd.Series:
    prev = series.shift(months)
    out = (series / prev - 1.0) * 100.0
    return out.replace([np.inf, -np.inf], np.nan)


def _sma(series: pd.Series, window: int) -> pd.Series:
    return series.rolling(window, min_periods=max(1, window // 2)).mean()


def _pring_composite_roc(monthly: dict[str, pd.Series]) -> pd.Series:
    """18m ROC по рынкам → среднее → SMA 6м (Financial Velocity Index, Wayback)."""
    rocs = []
    for name, ser in monthly.items():
        if ser.dropna().empty:
            continue
        rocs.append(_roc_pct(ser, 18))
    if not rocs:
        return pd.Series(dtype=float)
    frame = pd.concat(rocs, axis=1).dropna(how="all")
    comp = frame.mean(axis=1)
    return _sma(comp, 6)


def _classify_phase(fin_slope: float | None, gdp_yoy: float | None, fin_level_slope: float | None) -> tuple[int, str]:
    if fin_slope is None or gdp_yoy is None:
        return 0, "нет данных"
    weak_gdp = gdp_yoy < 2.0
    if fin_slope > 0.15 and weak_gdp:
        return 1, "Импульс ликвидности: финансовая скорость растёт при слабом ВВП"
    if fin_slope > 0.05 and gdp_yoy >= 0:
        return 2, "Синхронное расширение: ликвидность и экономика в плюсе"
    if (fin_slope < -0.05 or (fin_level_slope is not None and fin_level_slope < -0.05)) and gdp_yoy > -1:
        return 3, "Опережающее торможение: Financial Velocity разворачивается вниз"
    return 4, "Сжатие цикла: ликвидность и рост экономики слабеют"


def _destination(tqbr: float, tqob: float, tqcb: float, mm: float, fin_ratio: float | None) -> tuple[str, str]:
    parts = [
        ("акции", "акциями", tqbr),
        ("ОФЗ", "ОФЗ", tqob),
        ("корп. облигации", "корп. облигациями", tqcb),
        ("денежный рынок", "на денежном рынке", mm),
    ]
    parts = [(n, inst, v) for n, inst, v in parts if v and v > 0]
    mix = "акции, ОФЗ, корп. облигации, денежный рынок"
    if not parts:
        if fin_ratio is not None and fin_ratio > 0.25:
            return "финрынки", (
                "Обороты ещё не подтянулись; по доле биржи в деньгах страны "
                "деньги уже на финансовых рынках."
            )
        return "реальный сектор / кэш", (
            "Обороты слабые относительно всех денег в стране — деньги скорее в банках, кэше и реальном секторе."
        )
    top_n, top_inst, top_v = max(parts, key=lambda x: x[2])
    total = sum(v for _, _, v in parts) or 1.0
    share = 100.0 * top_v / total
    if fin_ratio is not None and fin_ratio < 0.02:
        return "реальный сектор / кэш", (
            f"Доля биржи в деньгах страны низкая. На бирже больше всего торгуют {top_inst} ({share:.0f}%), "
            "но относительно всех денег страны это всё ещё кэш и реальный сектор."
        )
    ratio_clause = (
        "Доля биржи в деньгах страны высокая: деньги перетекают на финансовые рынки."
        if (fin_ratio or 0) > 0.25
        else "Доля биржи в деньгах страны умеренная: часть денег остаётся в банках и вне биржи."
    )
    return top_n, (
        f"На бирже больше всего торгуют {top_inst} ({share:.0f}% оборота: {mix}). " + ratio_clause
    )


def _inflation_chain(gold_roc: float | None, comm_roc: float | None, ppi: float | None, cpi: float | None) -> dict[str, Any]:
    """Pring Turner: золото → сырьё → PPI → CPI."""
    out: dict[str, Any] = {
        "gold_roc6": gold_roc,
        "comm_roc6": comm_roc,
        "ppi_yoy": ppi,
        "cpi_yoy": cpi,
        "stage": "нет данных",
        "text": "Не хватает золота, сырья или ИПЦ, чтобы прочитать цепочку.",
    }
    if gold_roc is None or comm_roc is None or cpi is None:
        return out
    gold_up = gold_roc > 2
    comm_up = comm_roc > 2
    cpi_up = cpi > 6
    ppi_up = ppi is not None and ppi > cpi
    if gold_up and not comm_up and not cpi_up:
        out["stage"] = "золото ведёт"
        out["text"] = (
            "Цепочка инфляции: золото уже разогналось, сырьё и ИПЦ ещё тихие. "
            "По Прингу-Тёрнеру это ранний инфляционный импульс — ещё не в потребительских ценах."
        )
    elif gold_up and comm_up and not cpi_up:
        out["stage"] = "сырьё догоняет"
        out["text"] = (
            "Золото и сырьевая корзина в плюсе, ИПЦ ещё не догнал. "
            "Инфляционное давление идёт по цепочке в реальный сектор."
        )
    elif comm_up and cpi_up:
        out["stage"] = "ИПЦ догоняет"
        out["text"] = (
            "Сырьё и ИПЦ уже высокие"
            + (" PPI выше ИПЦ — производители ещё передают цены." if ppi_up else ".")
            + " Поздняя фаза инфляционной волны."
        )
    elif not gold_up and not comm_up:
        out["stage"] = "охлаждение"
        out["text"] = "Золото и сырьё без импульса — инфляционная цепочка остывает."
    else:
        out["stage"] = "смешанно"
        out["text"] = "Звенья цепочки спорят: золото / сырьё / ИПЦ не в одном направлении."
    return out


def _commodity_cpi(comm_roc12: float | None, cpi: float | None) -> dict[str, Any]:
    if comm_roc12 is None or cpi is None:
        return {"spread": None, "text": "Нет ряда сырьё vs ИПЦ."}
    spread = comm_roc12 - cpi
    if spread < -8:
        text = (
            f"Momentum сырья ({comm_roc12:+.1f}%) сильно ниже ИПЦ ({cpi:+.1f}%). "
            "По Chart 5 Принга такой низ часто предшествует подъёму инфляции."
        )
    elif spread > 8:
        text = (
            f"Сырьё ({comm_roc12:+.1f}%) обгоняет ИПЦ ({cpi:+.1f}%) — инфляционное давление уже в ценах активов, "
            "потребительская инфляция может ещё догнать."
        )
    else:
        text = f"Сырьё и ИПЦ рядом (спред {spread:+.1f} п.п.) — инфляционный импульс не выделен."
    return {"spread": round(spread, 2), "text": text}


def _m2_brake(m2_yoy: float | None, cpi: float | None) -> dict[str, Any]:
    if m2_yoy is None or cpi is None:
        return {"m2_yoy": m2_yoy, "cpi_yoy": cpi, "braking": None, "text": "Нет денежной массы г/г или инфляции."}
    gap = m2_yoy - cpi
    if gap < 0:
        text = (
            f"Денежная масса г/г {m2_yoy:+.1f}% ниже инфляции {cpi:+.1f}%: денег прибывает медленнее, чем растут цены — "
            "волна душится (подпись, не вес стратегии)."
        )
        braking = True
    elif gap < 5:
        text = f"Денежная масса г/г {m2_yoy:+.1f}% почти вровень с инфляцией {cpi:+.1f}% — тормоз слабый."
        braking = False
    else:
        text = f"Денежная масса г/г {m2_yoy:+.1f}% заметно выше инфляции {cpi:+.1f}% — фонтан открыт, тормоза нет."
        braking = False
    return {"m2_yoy": round(m2_yoy, 2), "cpi_yoy": round(cpi, 2), "gap": round(gap, 2), "braking": braking, "text": text}


def build_series() -> tuple[pd.DataFrame, dict[str, Any]]:
    notes: list[str] = []
    try:
        from scripts.aggregate_moex_turnover import ensure_turnover

        ensure_turnover()
    except Exception as exc:  # noqa: BLE001
        notes.append(f"ISS обороты: {exc}")

    m2 = fetch_m2_monthly_bn()
    gdp_a = fetch_gdp_annual_bn()
    if gdp_a.empty:
        notes.append("ВВП: ряд World Bank пуст, макро-velocity недоступна.")
    gdp_m = pd.Series(dtype=float)
    if not gdp_a.empty:
        pts: dict[pd.Timestamp, float] = {}
        for stamp in m2.index:
            match = gdp_a[gdp_a.index.year <= stamp.year]
            if not match.empty:
                pts[stamp] = float(match.iloc[-1])
        gdp_m = pd.Series(pts).sort_index()

    boards = _monthly_boards()
    stock_fb = _monthly_stock_turnover_bn()
    imoex_m = _load_index_monthly("IMOEX")
    mcftr_m = _load_index_monthly("MCFTR")
    rgbitr_m = _load_index_monthly("RGBITR")
    moexmm_m = _load_index_monthly("MOEXMM")
    rugold_m = _load_index_monthly("RUGOLD")
    if rugold_m.empty:
        rugold_m = _load_index_monthly("MOEXMM")

    stocks_m = mcftr_m if not mcftr_m.empty else imoex_m
    comm_m = moexmm_m if not moexmm_m.empty else rugold_m
    cpi = _cpi_yoy_series()
    ppi_a = _ppi_yoy_series()

    months = sorted(
        set(m2.index)
        | set(boards["total"].index)
        | set(stock_fb.index)
        | set(imoex_m.index)
    )
    months = [m for m in months if m >= pd.Timestamp(START_MONTH + "-01")]
    if not months:
        raise RuntimeError("no overlapping months from 2021")
    ppi_m = _ffill_annual_to_months(ppi_a, months)

    used_iss_cap = bool(len(boards["cap"].dropna()))
    rows: list[dict[str, Any]] = []
    for month in months:
        m2_v = float(m2.get(month, np.nan))
        gdp_bn = float(gdp_m.get(month, np.nan)) if not gdp_m.empty else np.nan
        v_macro = (gdp_bn / m2_v) if np.isfinite(m2_v) and m2_v > 0 and np.isfinite(gdp_bn) else np.nan
        tqbr = float(boards["tqbr"].get(month, 0) or 0)
        if tqbr <= 0:
            tqbr = float(stock_fb.get(month, 0) or 0)
        tqob = float(boards["tqob"].get(month, 0) or 0)
        tqcb = float(boards["tqcb"].get(month, 0) or 0)
        mm = float(boards["mm"].get(month, 0) or 0)
        to_bn = tqbr + tqob + tqcb + mm
        if to_bn <= 0:
            to_bn = tqbr
        cap_bn = float(boards["cap"].get(month, np.nan))
        if not np.isfinite(cap_bn) or cap_bn <= 0:
            px = float(imoex_m.get(month, np.nan))
            cap_bn = px / 100.0 if np.isfinite(px) else np.nan
        fin_ratio = ((to_bn + (cap_bn if np.isfinite(cap_bn) else 0)) / m2_v) if np.isfinite(m2_v) and m2_v > 0 else np.nan
        rows.append(
            {
                "month": month.strftime("%Y-%m"),
                "m2_bn": round(m2_v, 2) if np.isfinite(m2_v) else "",
                "gdp_nominal_bn": round(gdp_bn, 1) if np.isfinite(gdp_bn) else "",
                "v_macro": round(v_macro, 4) if np.isfinite(v_macro) else "",
                "stock_turnover_bn": round(tqbr, 2),
                "tqbr_bn": round(tqbr, 2),
                "tqob_bn": round(tqob, 2),
                "tqcb_bn": round(tqcb, 2),
                "mm_bn": round(mm, 2),
                "imoex_proxy_bn": round(cap_bn, 2) if np.isfinite(cap_bn) else "",
                "fin_liquidity_ratio": round(fin_ratio, 4) if np.isfinite(fin_ratio) else "",
                "cpi_yoy": round(float(cpi.get(month)), 2) if month in cpi.index and np.isfinite(cpi.get(month)) else "",
                "ppi_yoy": round(float(ppi_m.get(month)), 2) if month in ppi_m.index else "",
            }
        )

    frame = pd.DataFrame(rows)
    frame["v_macro_yoy"] = _roc_pct(frame["v_macro"].replace("", np.nan).astype(float), 12)
    frame["v_macro_yoy_smooth"] = _sma(frame["v_macro_yoy"], 3)
    frame["gdp_yoy"] = _roc_pct(frame["gdp_nominal_bn"].replace("", np.nan).astype(float), 12)
    frame["m2_yoy"] = _roc_pct(frame["m2_bn"].replace("", np.nan).astype(float), 12)

    stocks_label = "MCFTR" if not mcftr_m.empty else "IMOEX"
    comp_in = {"RGBITR": rgbitr_m, stocks_label: stocks_m, "MOEXMM": comm_m}
    pring = _pring_composite_roc(comp_in)
    pring_net = pring.copy()
    if not frame.empty and not pring.empty:
        aligned_gdp_y = frame.set_index("month")["gdp_yoy"]
        for idx in pring.index:
            key = idx.strftime("%Y-%m")
            gy = aligned_gdp_y.get(key)
            if gy is not None and np.isfinite(gy):
                pring_net.loc[idx] = pring.loc[idx] - gy
    pring_map = {idx.strftime("%Y-%m"): round(float(v), 3) for idx, v in pring.dropna().items()}
    pring_net_map = {idx.strftime("%Y-%m"): round(float(v), 3) for idx, v in pring_net.dropna().items()}
    frame["fin_pring_composite"] = frame["month"].map(pring_map)
    frame["fin_pring_net"] = frame["month"].map(pring_net_map)
    gold_roc = _sma(_roc_pct(rugold_m, 6), 3)
    comm_roc6 = _sma(_roc_pct(comm_m, 6), 3)
    comm_roc12 = _roc_pct(comm_m, 12)
    gold_map = {idx.strftime("%Y-%m"): round(float(v), 2) for idx, v in gold_roc.dropna().items()}
    comm6_map = {idx.strftime("%Y-%m"): round(float(v), 2) for idx, v in comm_roc6.dropna().items()}
    comm12_map = {idx.strftime("%Y-%m"): round(float(v), 2) for idx, v in comm_roc12.dropna().items()}
    frame["gold_roc6"] = frame["month"].map(gold_map)
    frame["comm_roc6"] = frame["month"].map(comm6_map)
    frame["comm_roc12"] = frame["month"].map(comm12_map)

    last = frame.dropna(subset=["fin_pring_composite"], how="all").iloc[-1] if len(frame) else None
    phase_id, phase_text = 0, "нет данных"
    if last is not None and len(frame) >= 4:
        fin = pd.to_numeric(frame["fin_pring_composite"], errors="coerce")
        fin_slope = float(fin.iloc[-1] - fin.iloc[-4]) if fin.notna().sum() >= 4 else None
        fin_lvl = pd.to_numeric(frame["fin_liquidity_ratio"], errors="coerce")
        fin_lvl_slope = float(fin_lvl.iloc[-1] - fin_lvl.iloc[-4]) if fin_lvl.notna().sum() >= 4 else None
        gdp_s = pd.to_numeric(frame["gdp_yoy"], errors="coerce").dropna()
        gy = float(gdp_s.iloc[-1]) if not gdp_s.empty else None
        phase_id, phase_text = _classify_phase(fin_slope, gy, fin_lvl_slope)

    if not used_iss_cap:
        notes.append("Капа IMOEX: ISS CAPITALIZATION пуста, proxy close/100.")
    if boards["tqob"].sum() == 0:
        notes.append("Обороты ОФЗ ещё не в кэше — в сумме пока только акции.")

    meta = {
        "updated_at": datetime.now(timezone(timedelta(hours=3))).strftime("%Y-%m-%d %H:%M МСК"),
        "as_of_m2": str(frame["month"].dropna().iloc[-1]) if len(frame) else None,
        "as_of_gdp": str(gdp_a.index.max().year) if not gdp_a.empty else None,
        "phase_id": phase_id,
        "phase_text": phase_text,
        "stocks_leg": stocks_label,
        "notes": notes + [
            "A. Financial Velocity — насколько облигации, акции и сырьё растут быстрее экономики.",
            "B. Оборот денег в экономике — номинальный ВВП к денежной массе, на графике изменение за год.",
            "C. Цепочка: золото → сырьё → оптовые цены → ИПЦ.",
            "D. Сырьё vs ИПЦ — годовой ход сырья минус инфляция.",
            "E. Денежная масса как тормоз: если она растёт медленнее инфляции, волна душится. Не входит в веса 0.55/0.20/0.25.",
            "Доля биржи в деньгах страны = оборот (акции + ОФЗ + корп. облигации + денежный рынок) + капитализация IMOEX, делённые на денежную массу.",
        ],
    }
    return frame, meta


def write_csv(frame: pd.DataFrame, meta: dict[str, Any]) -> Path:
    DATA.mkdir(parents=True, exist_ok=True)
    cols = [
        "month",
        "m2_bn",
        "gdp_nominal_bn",
        "v_macro",
        "v_macro_yoy",
        "v_macro_yoy_smooth",
        "gdp_yoy",
        "m2_yoy",
        "stock_turnover_bn",
        "tqbr_bn",
        "tqob_bn",
        "tqcb_bn",
        "mm_bn",
        "imoex_proxy_bn",
        "fin_liquidity_ratio",
        "fin_pring_composite",
        "fin_pring_net",
        "cpi_yoy",
        "ppi_yoy",
        "gold_roc6",
        "comm_roc6",
        "comm_roc12",
    ]
    with OUT_CSV.open("w", encoding="utf-8", newline="") as fh:
        fh.write(f"# updated_at={meta.get('updated_at')} phase={meta.get('phase_id')}\n")
        w = csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        for _, row in frame.iterrows():
            w.writerow({c: row.get(c, "") for c in cols})
    return OUT_CSV


def _meta_from_csv_header() -> dict[str, Any]:
    meta: dict[str, Any] = {"updated_at": None, "phase_id": 0}
    if not OUT_CSV.exists():
        return meta
    first = OUT_CSV.read_text(encoding="utf-8").splitlines()[0]
    if not first.startswith("#"):
        return meta
    for part in first.lstrip("# ").split():
        if part.startswith("updated_at="):
            meta["updated_at"] = part.split("=", 1)[1]
        if part.startswith("phase="):
            try:
                meta["phase_id"] = int(part.split("=", 1)[1])
            except ValueError:
                pass
    return meta


def _phase_from_frame(frame: pd.DataFrame) -> tuple[int, str]:
    if frame.empty or "fin_pring_composite" not in frame.columns:
        return 0, "нет данных"
    fin = pd.to_numeric(frame["fin_pring_composite"], errors="coerce")
    fin_lvl = pd.to_numeric(frame.get("fin_liquidity_ratio"), errors="coerce")
    gdp = pd.to_numeric(frame.get("gdp_yoy"), errors="coerce")
    if fin.notna().sum() < 4:
        return 0, "нет данных"
    fin_slope = float(fin.iloc[-1] - fin.iloc[-4])
    fin_lvl_slope = float(fin_lvl.iloc[-1] - fin_lvl.iloc[-4]) if fin_lvl.notna().sum() >= 4 else None
    gdp_ok = gdp.dropna()
    gy = float(gdp_ok.iloc[-1]) if not gdp_ok.empty else None
    return _classify_phase(fin_slope, gy, fin_lvl_slope)


def load_frame_from_csv() -> pd.DataFrame:
    return pd.read_csv(OUT_CSV, comment="#")


def build_dashboard_payload(*, refresh: bool | None = None) -> dict[str, Any]:
    import os

    if refresh is None:
        refresh = os.environ.get("FINANCIAL_VELOCITY_REFRESH") == "1"
    meta: dict[str, Any] = {}
    frame: pd.DataFrame
    if not refresh and OUT_CSV.exists():
        frame = load_frame_from_csv()
        meta = _meta_from_csv_header()
        phase_id, phase_text = _phase_from_frame(frame)
        meta.update({"phase_id": phase_id, "phase_text": phase_text, "ok": True, "error": None})
    else:
        try:
            frame, meta = build_series()
            write_csv(frame, meta)
        except Exception as exc:  # noqa: BLE001
            if OUT_CSV.exists():
                frame = load_frame_from_csv()
                meta = _meta_from_csv_header()
                phase_id, phase_text = _phase_from_frame(frame)
                meta.update(
                    {
                        "ok": False,
                        "error": str(exc),
                        "phase_id": phase_id,
                        "phase_text": phase_text or "кэш CSV, пересчёт не удался",
                        "notes": [str(exc)],
                    }
                )
            else:
                return {
                    "ok": False,
                    "error": str(exc),
                    "series": [],
                    "verdict": {},
                    "notes": [str(exc)],
                }
        else:
            meta["ok"] = True
            meta["error"] = None

    series = []
    for _, row in frame.iterrows():
        series.append(
            {
                "month": row["month"],
                "v_macro_yoy_smooth": _f(row.get("v_macro_yoy_smooth")),
                "gdp_yoy": _f(row.get("gdp_yoy")),
                "fin_pring_net": _f(row.get("fin_pring_net")),
                "fin_liquidity_ratio": _f(row.get("fin_liquidity_ratio")),
                "fin_pring_composite": _f(row.get("fin_pring_composite")),
                "tqbr_bn": _f(row.get("tqbr_bn") or row.get("stock_turnover_bn")),
                "tqob_bn": _f(row.get("tqob_bn")),
                "tqcb_bn": _f(row.get("tqcb_bn")),
                "mm_bn": _f(row.get("mm_bn")),
                "gold_roc6": _f(row.get("gold_roc6")),
                "comm_roc6": _f(row.get("comm_roc6")),
                "comm_roc12": _f(row.get("comm_roc12")),
                "cpi_yoy": _f(row.get("cpi_yoy")),
                "ppi_yoy": _f(row.get("ppi_yoy")),
                "m2_yoy": _f(row.get("m2_yoy")),
            }
        )
    last = series[-1] if series else {}
    last_to = last
    for row in reversed(series):
        if (row.get("tqbr_bn") or 0) + (row.get("tqob_bn") or 0) + (row.get("tqcb_bn") or 0) + (row.get("mm_bn") or 0) > 0:
            last_to = row
            break
    dest_id, dest_text = _destination(
        last_to.get("tqbr_bn") or 0,
        last_to.get("tqob_bn") or 0,
        last_to.get("tqcb_bn") or 0,
        last_to.get("mm_bn") or 0,
        last.get("fin_liquidity_ratio"),
    )
    last_cpi = last
    for row in reversed(series):
        if row.get("cpi_yoy") is not None:
            last_cpi = row
            break
    gold_v = last_cpi.get("gold_roc6")
    if gold_v is None:
        gold_v = last_cpi.get("comm_roc6")
    chain = _inflation_chain(gold_v, last_cpi.get("comm_roc6"), last_cpi.get("ppi_yoy"), last_cpi.get("cpi_yoy"))
    comm_cpi = _commodity_cpi(last_cpi.get("comm_roc12"), last_cpi.get("cpi_yoy"))
    brake = _m2_brake(last.get("m2_yoy") if last.get("m2_yoy") is not None else last_cpi.get("m2_yoy"), last_cpi.get("cpi_yoy"))
    phase_id = int(meta.get("phase_id") or 0)
    headlines = {
        1: "Фаза I: ликвидность уже в рынках, экономика ещё слабая — опережающий импульс по Прингу.",
        2: "Фаза II: рынки и ВВП вместе в плюсе — синхронное расширение цикла.",
        3: "Фаза III: Financial Velocity уже вниз, экономика ещё держится — рынки тормозят раньше ВВП.",
        4: "Фаза IV: сжатие — и ликвидность, и рост слабые.",
        0: "Фазы пока нет: не хватает ВВП или моментума рынков.",
    }
    return {
        **meta,
        "series": series,
        "verdict": {
            "phase_id": phase_id,
            "phase_text": meta.get("phase_text"),
            "headline": headlines.get(phase_id, headlines[0]),
            "liquidity_hint": dest_text,
            "destination": dest_id,
            "as_of": last.get("month"),
            "split": {
                "tqbr": last_to.get("tqbr_bn"),
                "tqob": last_to.get("tqob_bn"),
                "tqcb": last_to.get("tqcb_bn"),
                "mm": last_to.get("mm_bn"),
                "as_of": last_to.get("month"),
            },
            "inflation_chain": chain,
            "commodity_cpi": comm_cpi,
            "m2_brake": brake,
        },
        "table": [
            {
                "id": "A",
                "title": "Financial Velocity — рынки vs экономика",
                "text": meta.get("phase_text") or "",
            },
            {
                "id": "B",
                "title": "Оборот денег в экономике (ВВП / денежная масса)",
                "text": f"Изменение за год: {last.get('v_macro_yoy_smooth') if last.get('v_macro_yoy_smooth') is not None else '—'} (срез {last.get('month')}).",
            },
            {"id": "C", "title": "Цепочка инфляции", "text": chain.get("text") or ""},
            {"id": "D", "title": "Сырьё vs инфляция", "text": comm_cpi.get("text") or ""},
            {"id": "E", "title": "Денежная масса как тормоз инфляции", "text": brake.get("text") or ""},
        ],
        "formulas": {
            "v_macro": "GDP_nominal_year_bn / M2_bn",
            "fin_liquidity": "(TQBR+TQOB+TQCB+LQDT + IMOEX_cap) / M2_bn",
            "fin_pring": "SMA6(mean(ROC18(RGBITR, MCFTR|IMOEX, MOEXMM)))",
            "fin_pring_net": "fin_pring_composite − gdp_yoy",
            "chain": "ROC6(RUGOLD) → ROC6(MOEXMM) → PPI → CPI",
            "comm_cpi": "ROC12(MOEXMM) − CPI_yoy",
            "m2_brake": "M2_yoy − CPI_yoy",
        },
    }


def _f(v: Any) -> float | None:
    if v is None or v == "":
        return None
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    if not np.isfinite(x):
        return None
    return round(x, 4)


def main() -> int:
    frame, meta = build_series()
    path = write_csv(frame, meta)
    print(f"financial_velocity: {len(frame)} months → {path}")
    print(f"phase={meta.get('phase_id')} {meta.get('phase_text')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())