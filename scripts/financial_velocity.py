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
        return 3, "Опережающее торможение: финансовая скорость разворачивается вниз"
    return 4, "Сжатие цикла: ликвидность и рост экономики слабеют"


def build_series() -> tuple[pd.DataFrame, dict[str, Any]]:
    notes: list[str] = []
    m2 = fetch_m2_monthly_bn()
    gdp_a = fetch_gdp_annual_bn()
    if gdp_a.empty:
        notes.append("ВВП: ряд World Bank пуст, макро-velocity недоступна.")
    gdp_m = pd.Series(dtype=float)
    if not gdp_a.empty:
        pts: dict[pd.Timestamp, float] = {}
        for stamp in m2.index:
            match = gdp_a[gdp_a.index.year == stamp.year]
            if not match.empty:
                pts[stamp] = float(match.iloc[-1])
        gdp_m = pd.Series(pts).sort_index()

    stock_to = _monthly_stock_turnover_bn()
    imoex_m = _load_index_monthly("IMOEX")
    rgbitr_m = _load_index_monthly("RGBITR")
    rugold_m = _load_index_monthly("RUGOLD")
    if rugold_m.empty:
        rugold_m = _load_index_monthly("MOEXMM")

    months = sorted(set(m2.index) | set(stock_to.index) | set(imoex_m.index))
    months = [m for m in months if m >= pd.Timestamp(START_MONTH + "-01")]
    if not months:
        raise RuntimeError("no overlapping months from 2021")

    rows: list[dict[str, Any]] = []
    for month in months:
        m2_v = float(m2.get(month, np.nan))
        gdp_bn = float(gdp_m.get(month, np.nan)) if not gdp_m.empty else np.nan
        v_macro = (gdp_bn / m2_v) if np.isfinite(m2_v) and m2_v > 0 and np.isfinite(gdp_bn) else np.nan
        to_bn = float(stock_to.get(month, 0) or 0)
        cap_bn = float(imoex_m.get(month, np.nan))
        if np.isfinite(cap_bn):
            cap_bn = cap_bn / 100.0
        else:
            cap_bn = np.nan
        fin_ratio = ((to_bn + cap_bn) / m2_v) if np.isfinite(m2_v) and m2_v > 0 else np.nan
        rows.append(
            {
                "month": month.strftime("%Y-%m"),
                "m2_bn": round(m2_v, 2) if np.isfinite(m2_v) else "",
                "gdp_nominal_bn": round(gdp_bn, 1) if np.isfinite(gdp_bn) else "",
                "v_macro": round(v_macro, 4) if np.isfinite(v_macro) else "",
                "stock_turnover_bn": round(to_bn, 2),
                "imoex_proxy_bn": round(cap_bn, 2) if np.isfinite(cap_bn) else "",
                "fin_liquidity_ratio": round(fin_ratio, 4) if np.isfinite(fin_ratio) else "",
            }
        )

    frame = pd.DataFrame(rows)
    frame["v_macro_yoy"] = _roc_pct(frame["v_macro"].replace("", np.nan).astype(float), 12)
    frame["v_macro_yoy_smooth"] = _sma(frame["v_macro_yoy"], 3)
    frame["gdp_yoy"] = _roc_pct(frame["gdp_nominal_bn"].replace("", np.nan).astype(float), 12)

    comp_in = {"RGBITR": rgbitr_m, "IMOEX": imoex_m, "RUGOLD": rugold_m}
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

    # фаза на последней полной строке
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

    meta = {
        "updated_at": datetime.now(timezone(timedelta(hours=3))).strftime("%Y-%m-%d %H:%M МСК"),
        "as_of_m2": str(frame["month"].dropna().iloc[-1]) if len(frame) else None,
        "as_of_gdp": str(gdp_a.index.max().year) if not gdp_a.empty else None,
        "phase_id": phase_id,
        "phase_text": phase_text,
        "notes": notes + [
            "V_macro = номинальный ВВП (год, млрд ₽) / M2 (млрд ₽), годовая скорость обращения.",
            "Fin_liquidity = (оборот акций TQBR-универса + proxy кап. IMOEX/100) / M2.",
            "Fin_pring_composite = SMA6(среднее 18м ROC RGBITR, IMOEX, RUGOLD).",
            "Fin_pring_net = Fin_pring_composite − темп ВВП г/г.",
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
        "stock_turnover_bn",
        "imoex_proxy_bn",
        "fin_liquidity_ratio",
        "fin_pring_composite",
        "fin_pring_net",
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
            }
        )
    last = series[-1] if series else {}
    liquidity_hint = (
        "Ликвидность уходит в финансовые рынки (высокий Fin/M2)."
        if (last.get("fin_liquidity_ratio") or 0) > 0.25
        else "Преимущественно реальный сектор / кэш (низкий Fin/M2)."
    )
    return {
        **meta,
        "series": series,
        "verdict": {
            "phase_id": meta.get("phase_id"),
            "phase_text": meta.get("phase_text"),
            "liquidity_hint": liquidity_hint,
            "as_of": last.get("month"),
        },
        "formulas": {
            "v_macro": "GDP_nominal_year_bn / M2_bn",
            "fin_liquidity": "(stock_turnover_bn + IMOEX/100) / M2_bn",
            "fin_pring": "SMA6(mean(ROC18(RGBITR, IMOEX, RUGOLD)))",
            "fin_pring_net": "fin_pring_composite − gdp_yoy",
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