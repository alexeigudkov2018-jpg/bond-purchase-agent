"""Стратегия Мартина Принга для рынка РФ: KST, Money Flow, Diffusion.

Только IMOEX и ликвидные акции Мосбиржи. Прокси денежного режима — RUONIA:
она публикуется Банком России каждый рабочий день и почти не стоит
ступеньками, в отличие от ключевой ставки. Поэтому отношение IMOEX / RUONIA
успевает развернуться раньше цены и лучше сохраняет опережающий характер
межрыночного сигнала Принга. Если RUONIA недоступна, ряд падает на
доходность 1-летней ОФЗ (КБД Мосбиржи), затем на ключевую ставку ЦБ.
Ключевая ставка остаётся запасным рядом: она доступна целиком, но меняется
только в дни решений и запаздывает относительно денежного рынка.
"""

from __future__ import annotations

import argparse
import json
import math
import ssl
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
INPUTS_PATH = ROOT / "data" / "derived" / "pring_strategy_inputs.json"
OUTPUT_PATH = ROOT / "data" / "derived" / "pring_strategy.json"
INDICES_CSV = ROOT / "data" / "clean" / "indices_daily.csv"
PRICES_CSV = ROOT / "data" / "clean" / "prices_daily.csv"

ISS = "https://iss.moex.com/iss"
CBR_SOAP = "https://www.cbr.ru/DailyInfoWebServ/DailyInfo.asmx"
UA = {"User-Agent": "bond-purchase-agent/pring"}

# Корзина Diffusion: ликвидный первый эшелон. YDEX склеивается с YNDX.
DEFAULT_BASKET = [
    "SBER",
    "GAZP",
    "LKOH",
    "GMKN",
    "YDEX",
    "TATN",
    "NVTK",
    "ROSN",
    "SNGS",
    "MTSS",
    "MGNT",
    "PLZL",
    "CHMF",
    "ALRS",
    "MOEX",
    "VTBR",
]
HISTORY_ALIAS = {"YDEX": "YNDX", "T": "TCSG"}
# Bottom Fisher шумит на короткой корзине. Diffusion и веса стратегии остаются на DEFAULT_BASKET.
BF_BASKET = [
    "SBER", "GAZP", "LKOH", "GMKN", "YDEX", "TATN", "NVTK", "ROSN", "SNGS", "SNGSP",
    "MTSS", "MGNT", "PLZL", "CHMF", "ALRS", "NLMK", "MOEX", "VTBR", "AFLT", "T",
]

START = "2015-01-01"
IN_SAMPLE_END = "2020-12-31"
OUT_SAMPLE_START = "2021-01-01"

KST_ROC = (10, 15, 20, 30)
KST_SMA = (10, 10, 10, 15)
KST_SIGNAL = 9
MF_ROC = 9
MF_SMA = 6
DIFF_SMA = 40
DIFF_SMOOTH = 10
DEFAULT_THRESHOLD = 0.50
MAXDD_FLOOR = -0.25
# Веса зафиксированы прошлым бэктестом 2015–2020. Повторный подбор сетки запрещён.
LOCKED_WEIGHTS = (0.55, 0.20, 0.25)
OFZ_DAILY_CSV = ROOT / "data" / "clean" / "ofz_daily.csv"
OFZ_CURVE_CSV = ROOT / "data" / "clean" / "ofz_curve_daily.csv"
CANDLES_CSV = ROOT / "data" / "clean" / "candles_extra_daily.csv"

RATE_CHOICE = {
    "id": "ruonia",
    "label": "RUONIA",
    "why": (
        "RUONIA — дневная ставка овернайт межбанковского рынка. "
        "Она доступна в архиве Банка России с 2010 года, меняется почти каждый день "
        "и не стоит ступеньками, как ключевая ставка. Поэтому IMOEX / RUONIA "
        "сохраняет опережающий характер Money Flow по Прингу. "
        "Доходность 1-летней ОФЗ — рыночный запасной ряд. "
        "Ключевая ставка ЦБ — последний запасной ряд: она полная, но ступенчатая."
    ),
}


def _ssl_context() -> ssl.SSLContext:
    return ssl._create_unverified_context()


def _get(url: str, timeout: int = 45, data: bytes | None = None, headers: dict | None = None) -> bytes:
    hdrs = dict(UA)
    if headers:
        hdrs.update(headers)
    last_err: Exception | None = None
    for attempt in range(4):
        try:
            req = urllib.request.Request(url, data=data, headers=hdrs)
            with urllib.request.urlopen(req, timeout=timeout, context=_ssl_context()) as resp:
                return resp.read()
        except Exception as exc:  # noqa: BLE001
            last_err = exc
            time.sleep(0.4 * (attempt + 1))
    raise RuntimeError(f"не удалось загрузить {url}: {last_err}")


def _iss_history(path: str, start: str, end: str) -> list[dict]:
    rows: list[dict] = []
    offset = 0
    while True:
        url = (
            f"{ISS}{path}.json?from={start}&till={end}&start={offset}"
            "&iss.meta=off&history.columns=TRADEDATE,CLOSE,LEGALCLOSEPRICE"
        )
        payload = json.loads(_get(url).decode("utf-8"))
        block = payload.get("history") or {}
        cols = block.get("columns") or []
        chunk = block.get("data") or []
        if not chunk:
            break
        for item in chunk:
            rec = dict(zip(cols, item))
            close = rec.get("CLOSE")
            if close is None:
                close = rec.get("LEGALCLOSEPRICE")
            if close is None:
                continue
            rows.append({"date": rec["TRADEDATE"], "close": float(close)})
        if len(chunk) < 100:
            break
        offset += 100
    return rows


def fetch_imoex(start: str = START, end: str | None = None) -> pd.Series:
    end = end or date.today().isoformat()
    rows = _iss_history(
        "/history/engines/stock/markets/index/boards/SNDX/securities/IMOEX",
        start,
        end,
    )
    if not rows:
        raise RuntimeError("MOEX ISS не вернул историю IMOEX")
    s = pd.Series({r["date"]: r["close"] for r in rows}, dtype=float)
    s.index = pd.to_datetime(s.index)
    return s.sort_index()


def fetch_index(secid: str, start: str = START, end: str | None = None) -> pd.Series:
    """История индекса Мосбиржи. Пустой ряд не роняет стратегию."""
    end = end or date.today().isoformat()
    rows = _iss_history(
        f"/history/engines/stock/markets/index/securities/{secid}",
        start,
        end,
    )
    if not rows:
        return pd.Series(dtype=float)
    s = pd.Series({r["date"]: r["close"] for r in rows}, dtype=float)
    s.index = pd.to_datetime(s.index)
    return s.sort_index()


def _interp_ytm(points: list[tuple[float, float]], years: float) -> float | None:
    pts = sorted(points)
    if not pts:
        return None
    if years <= pts[0][0]:
        return pts[0][1]
    if years >= pts[-1][0]:
        return pts[-1][1]
    for i in range(1, len(pts)):
        x0, y0 = pts[i - 1]
        x1, y1 = pts[i]
        if x0 <= years <= x1:
            if x1 == x0:
                return y0
            return y0 + (y1 - y0) * (years - x0) / (x1 - x0)
    return None


def load_ofz_10y() -> pd.Series:
    """Доходность 10-летних ОФЗ: интерполяция SU262* и официальные точки КБД."""
    by_date: dict[str, list[tuple[float, float]]] = {}
    if OFZ_DAILY_CSV.exists():
        df = pd.read_csv(OFZ_DAILY_CSV)
        for row in df.itertuples(index=False):
            secid = str(getattr(row, "secid", "") or "").upper()
            if not secid.startswith("SU262"):
                continue
            ytm = getattr(row, "ytm", None)
            duration = getattr(row, "duration_days", None)
            stamp = str(getattr(row, "date", "") or "")
            try:
                ytm_f = float(ytm)
                dur_f = float(duration)
            except (TypeError, ValueError):
                continue
            if not stamp or ytm_f <= 0 or dur_f <= 0:
                continue
            by_date.setdefault(stamp, []).append((dur_f / 365.0, ytm_f))
    points: dict[str, float] = {}
    for stamp, pts in by_date.items():
        if len(pts) < 4:
            continue
        value = _interp_ytm(pts, 10.0)
        if value is not None:
            points[stamp] = float(value)
    if OFZ_CURVE_CSV.exists():
        curve = pd.read_csv(OFZ_CURVE_CSV)
        for row in curve.itertuples(index=False):
            stamp = str(getattr(row, "date", "") or "")
            value = getattr(row, "t_10y", None)
            try:
                value_f = float(value)
            except (TypeError, ValueError):
                continue
            if stamp:
                points[stamp] = value_f
    if not points:
        return pd.Series(dtype=float)
    s = pd.Series(points, dtype=float)
    s.index = pd.to_datetime(s.index)
    return s.sort_index()


def fetch_share(ticker: str, start: str = START, end: str | None = None) -> pd.Series:
    end = end or date.today().isoformat()
    rows = _iss_history(
        f"/history/engines/stock/markets/shares/boards/TQBR/securities/{ticker}",
        start,
        end,
    )
    if not rows:
        return pd.Series(dtype=float)
    s = pd.Series({r["date"]: r["close"] for r in rows}, dtype=float)
    s.index = pd.to_datetime(s.index)
    return s.sort_index()


def splice_yandex(yndx: pd.Series, ydex: pd.Series) -> pd.Series:
    """Склеить YNDX и YDEX по доходности: уровень после редомициляции другой."""
    yndx = yndx.dropna().sort_index()
    ydex = ydex.dropna().sort_index()
    if yndx.empty:
        return ydex
    if ydex.empty:
        return yndx
    last_old = float(yndx.iloc[-1])
    first_new = float(ydex.iloc[0])
    if first_new == 0:
        return yndx
    scaled = ydex * (last_old / first_new)
    scaled = scaled[scaled.index > yndx.index[-1]]
    return pd.concat([yndx, scaled]).sort_index()


def _cbr_soap(method: str, start: str, end: str) -> str:
    body = f"""<?xml version="1.0" encoding="utf-8"?>
<soap:Envelope xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xmlns:xsd="http://www.w3.org/2001/XMLSchema" xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">
  <soap:Body>
    <{method} xmlns="http://web.cbr.ru/">
      <fromDate>{start}</fromDate>
      <ToDate>{end}</ToDate>
    </{method}>
  </soap:Body>
</soap:Envelope>"""
    raw = _get(
        CBR_SOAP,
        data=body.encode("utf-8"),
        headers={
            "Content-Type": "text/xml; charset=utf-8",
            "SOAPAction": f"http://web.cbr.ru/{method}",
        },
        timeout=60,
    )
    return raw.decode("utf-8", "replace")


def fetch_ruonia(start: str = START, end: str | None = None) -> pd.Series:
    end = end or date.today().isoformat()
    points: dict[str, float] = {}
    year = int(start[:4])
    last_year = int(end[:4])
    while year <= last_year:
        chunk_start = start if year == int(start[:4]) else f"{year}-01-01"
        chunk_end = end if year == last_year else f"{year}-12-31"
        xml = _cbr_soap("RuoniaXML", chunk_start, chunk_end)
        root = ET.fromstring(xml)
        for node in root.iter():
            if node.tag.endswith("ro"):
                d0 = ruo = None
                for child in list(node):
                    if child.tag.endswith("D0"):
                        d0 = (child.text or "")[:10]
                    elif child.tag.endswith("ruo"):
                        ruo = child.text
                if d0 and ruo:
                    points[d0] = float(ruo.replace(",", "."))
        year += 1
    if not points:
        raise RuntimeError("Банк России не вернул RUONIA")
    s = pd.Series(points, dtype=float)
    s.index = pd.to_datetime(s.index)
    return s.sort_index()


def fetch_key_rate(start: str = START, end: str | None = None) -> pd.Series:
    end = end or date.today().isoformat()
    xml = _cbr_soap("KeyRateXML", start, end)
    root = ET.fromstring(xml)
    points: dict[str, float] = {}
    for node in root.iter():
        if node.tag.endswith("KR"):
            dt = rate = None
            for child in list(node):
                if child.tag.endswith("DT"):
                    dt = (child.text or "")[:10]
                elif child.tag.endswith("Rate"):
                    rate = child.text
            if dt and rate:
                points[dt] = float(rate.replace(",", "."))
    if not points:
        raise RuntimeError("Банк России не вернул ключевую ставку")
    s = pd.Series(points, dtype=float)
    s.index = pd.to_datetime(s.index)
    return s.sort_index()


def fetch_ofz_1y_on(day: str) -> float | None:
    url = f"{ISS}/engines/stock/zcyc.json?date={day}&iss.meta=off"
    try:
        payload = json.loads(_get(url, timeout=30).decode("utf-8"))
    except Exception:
        return None
    rows = ((payload.get("yearyields") or {}).get("data")) or []
    for row in rows:
        # columns: tradedate, tradetime, period, value
        if len(row) >= 4 and float(row[2]) == 1.0 and row[3] is not None:
            return float(row[3])
    return None


def fetch_ofz_1y(dates: list[str], cached: dict[str, float] | None = None) -> pd.Series:
    cached = dict(cached or {})
    missing = [d for d in dates if d not in cached]
    if missing:
        with ThreadPoolExecutor(max_workers=8) as pool:
            futs = {pool.submit(fetch_ofz_1y_on, day): day for day in missing}
            for fut in as_completed(futs):
                day = futs[fut]
                try:
                    value = fut.result()
                except Exception:
                    value = None
                if value is not None:
                    cached[day] = value
    if not cached:
        return pd.Series(dtype=float)
    s = pd.Series(cached, dtype=float)
    s.index = pd.to_datetime(s.index)
    return s.sort_index()


def _csv_series(path: Path, key_col: str, key: str, value_col: str = "close") -> pd.Series:
    if not path.exists():
        return pd.Series(dtype=float)
    df = pd.read_csv(path)
    if key_col not in df.columns or value_col not in df.columns:
        return pd.Series(dtype=float)
    part = df[df[key_col].astype(str) == key]
    if part.empty:
        return pd.Series(dtype=float)
    s = pd.Series(part[value_col].astype(float).values, index=pd.to_datetime(part["date"]))
    return s[~s.index.duplicated(keep="last")].sort_index()


def overlay_local(series: pd.Series, local: pd.Series) -> pd.Series:
    if local.empty:
        return series
    out = series.copy()
    for idx, value in local.items():
        if pd.notna(value):
            out.loc[idx] = float(value)
    return out.sort_index()


def load_inputs() -> dict:
    if not INPUTS_PATH.exists():
        return {}
    return json.loads(INPUTS_PATH.read_text(encoding="utf-8"))


def _series_from_map(raw: dict | None) -> pd.Series:
    if not raw:
        return pd.Series(dtype=float)
    s = pd.Series({k: float(v) for k, v in raw.items() if v is not None}, dtype=float)
    if s.empty:
        return s
    s.index = pd.to_datetime(s.index)
    return s.sort_index()


def _map_from_series(series: pd.Series) -> dict[str, float]:
    out = {}
    for idx, value in series.dropna().items():
        out[pd.Timestamp(idx).strftime("%Y-%m-%d")] = round(float(value), 6)
    return out


def refresh_inputs(force: bool = False, fetch_ofz: bool = True) -> dict:
    """Скачать или дописать историю. При сбое сети оставить кэш и локальные CSV."""
    cached = {} if force else load_inputs()
    warnings: list[str] = list(cached.get("warnings") or [])
    today = date.today().isoformat()
    imoex = _series_from_map(cached.get("imoex"))
    basket = {k: _series_from_map(v) for k, v in (cached.get("basket") or {}).items()}
    ruonia = _series_from_map((cached.get("rates") or {}).get("ruonia"))
    key_rate = _series_from_map((cached.get("rates") or {}).get("key"))
    ofz = _series_from_map((cached.get("rates") or {}).get("ofz1y"))

    def _tail_start(series: pd.Series) -> str:
        if series.empty or force:
            return START
        last = pd.Timestamp(series.index.max()) - pd.Timedelta(days=10)
        return max(START, last.strftime("%Y-%m-%d"))

    print("pring: IMOEX", flush=True)
    try:
        fresh = fetch_imoex(_tail_start(imoex), today)
        imoex = fresh if imoex.empty or force else pd.concat([imoex, fresh])
        imoex = imoex[~imoex.index.duplicated(keep="last")].sort_index()
    except Exception as exc:  # noqa: BLE001
        warnings.append(f"IMOEX ISS: {exc}")
    imoex = overlay_local(imoex, _csv_series(INDICES_CSV, "index", "IMOEX"))
    if imoex.empty:
        raise RuntimeError("нет цен IMOEX ни в ISS, ни в локальном CSV")

    # YNDX хранится отдельно и склеивается с YDEX только при расчёте.
    tickers_to_load = list(dict.fromkeys(DEFAULT_BASKET + BF_BASKET + ["YNDX", "TCSG"]))

    def _load_one(ticker: str) -> tuple[str, pd.Series, str | None]:
        current = basket.get(ticker, pd.Series(dtype=float))
        try:
            fresh = fetch_share(ticker, _tail_start(current), today)
        except Exception as exc:  # noqa: BLE001
            return ticker, current, str(exc)
        if current.empty or force:
            merged = fresh
        else:
            merged = pd.concat([current, fresh])
            merged = merged[~merged.index.duplicated(keep="last")].sort_index()
        if ticker != "YNDX":
            merged = overlay_local(merged, _csv_series(PRICES_CSV, "ticker", ticker))
        note = None if not merged.empty else f"{ticker}: нет истории на MOEX ISS"
        return ticker, merged, note

    print("pring: basket", ",".join(tickers_to_load), flush=True)
    with ThreadPoolExecutor(max_workers=4) as pool:
        for ticker, series, note in pool.map(_load_one, tickers_to_load):
            basket[ticker] = series
            print(f"pring: {ticker} {len(series)}", flush=True)
            if note:
                warnings.append(note)

    print("pring: RUONIA", flush=True)
    try:
        fresh = fetch_ruonia(_tail_start(ruonia), today)
        ruonia = fresh if ruonia.empty or force else pd.concat([ruonia, fresh])
        ruonia = ruonia[~ruonia.index.duplicated(keep="last")].sort_index()
    except Exception as exc:  # noqa: BLE001
        warnings.append(f"RUONIA: {exc}")

    try:
        fresh = fetch_key_rate(START if key_rate.empty or force else _tail_start(key_rate), today)
        key_rate = fresh if key_rate.empty or force else pd.concat([key_rate, fresh])
        key_rate = key_rate[~key_rate.index.duplicated(keep="last")].sort_index()
    except Exception as exc:  # noqa: BLE001
        warnings.append(f"ключевая ставка: {exc}")

    if fetch_ofz:
        trade_days = [d.strftime("%Y-%m-%d") for d in imoex.index]
        have = _map_from_series(ofz)
        # Полный архив КБД длинный: качаем только отсутствующие даты.
        need = trade_days if (force or len(have) < len(trade_days) * 0.8) else [
            d for d in trade_days if d not in have
        ]
        if need:
            print(f"ofz1y fetch {len(need)} dates", flush=True)
            ofz = fetch_ofz_1y(need, have)
        if ofz.empty:
            warnings.append("ОФЗ 1Y: кривая КБД недоступна")

    payload = {
        "updated_at": datetime.now(timezone(timedelta(hours=3))).strftime("%Y-%m-%d %H:%M МСК"),
        "imoex": _map_from_series(imoex),
        "basket": {k: _map_from_series(v) for k, v in basket.items()},
        "rates": {
            "ruonia": _map_from_series(ruonia),
            "ofz1y": _map_from_series(ofz),
            "key": _map_from_series(key_rate),
        },
        "warnings": warnings[-30:],
        "extras": cached.get("extras") or {},
    }
    INPUTS_PATH.parent.mkdir(parents=True, exist_ok=True)
    INPUTS_PATH.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    return payload


def sma(series: pd.Series, window: int) -> pd.Series:
    return series.rolling(window, min_periods=window).mean()


def roc(series: pd.Series, window: int) -> pd.Series:
    prev = series.shift(window)
    return (series / prev - 1.0) * 100.0


def kst_frame(close: pd.Series, roc_lens=KST_ROC, sma_lens=KST_SMA, signal=KST_SIGNAL) -> pd.DataFrame:
    parts = []
    for i, (roc_n, sma_n) in enumerate(zip(roc_lens, sma_lens), start=1):
        parts.append(sma(roc(close, roc_n), sma_n) * i)
    kst = parts[0] + parts[1] + parts[2] + parts[3]
    return pd.DataFrame({"kst": kst, "signal": sma(kst, signal)})


def align_rate(rate: pd.Series, index: pd.DatetimeIndex) -> pd.Series:
    if rate.empty:
        return pd.Series(index=index, dtype=float)
    joined = rate.reindex(rate.index.union(index)).sort_index().ffill()
    return joined.reindex(index)


def choose_rate(rates: dict[str, pd.Series], prefer: str = "ruonia") -> tuple[str, pd.Series, list[str]]:
    order = [prefer] + [name for name in ("ruonia", "ofz1y", "key") if name != prefer]
    notes = []
    for name in order:
        series = rates.get(name, pd.Series(dtype=float)).dropna()
        if len(series) >= 60:
            if name != prefer:
                notes.append(f"прокси {prefer} недоступна, взята {name}")
            return name, series, notes
        notes.append(f"прокси {name} короче 60 точек")
    raise RuntimeError("нет ни одной прокси-ставки")


def diffusion_frame(
    basket: dict[str, pd.Series],
    index: pd.DatetimeIndex,
    tickers: list[str],
    sma_len: int = DIFF_SMA,
    smooth: int = DIFF_SMOOTH,
) -> tuple[pd.Series, list[str]]:
    warnings = []
    flags = []
    used = []
    for ticker in tickers:
        series = basket.get(ticker, pd.Series(dtype=float)).dropna()
        if len(series) < sma_len + 5:
            warnings.append(f"{ticker}: мало цен для SMA({sma_len})")
            continue
        aligned = series.reindex(index).ffill()
        # Если бумага молчит дольше 10 сессий к последней дате, не тянем её бесконечно.
        last_real = series.index.max()
        if pd.Timestamp(index.max()) - pd.Timestamp(last_real) > pd.Timedelta(days=20):
            warnings.append(f"{ticker}: последняя цена {pd.Timestamp(last_real).date()}, ряд устарел")
        ma = sma(aligned, sma_len)
        flag = (aligned > ma).astype(float)
        flag[ma.isna() | aligned.isna()] = np.nan
        flags.append(flag)
        used.append(ticker)
    if not flags:
        return pd.Series(index=index, dtype=float), warnings + ["корзина пуста"]
    mat = pd.concat(flags, axis=1)
    raw = mat.mean(axis=1, skipna=True) * 100.0
    return sma(raw, smooth), warnings


def build_indicators(
    imoex: pd.Series,
    rate: pd.Series,
    basket: dict[str, pd.Series],
    tickers: list[str] | None = None,
    params: dict | None = None,
) -> tuple[pd.DataFrame, list[str]]:
    params = params or {}
    tickers = tickers or DEFAULT_BASKET
    roc_lens = tuple(params.get("kst_roc") or KST_ROC)
    sma_lens = tuple(params.get("kst_sma") or KST_SMA)
    signal_n = int(params.get("kst_signal") or KST_SIGNAL)
    mf_roc = int(params.get("mf_roc") or MF_ROC)
    mf_sma = int(params.get("mf_sma") or MF_SMA)
    diff_sma = int(params.get("diff_sma") or DIFF_SMA)
    diff_smooth = int(params.get("diff_smooth") or DIFF_SMOOTH)

    close = imoex.dropna().sort_index()
    rate_aln = align_rate(rate, close.index)
    kst = kst_frame(close, roc_lens, sma_lens, signal_n)
    mf = close / rate_aln.replace(0, np.nan)
    mom_mf = sma(roc(mf, mf_roc), mf_sma)
    mom_px = sma(roc(close, mf_roc), mf_sma)
    diff, warnings = diffusion_frame(basket, close.index, tickers, diff_sma, diff_smooth)
    frame = pd.DataFrame(
        {
            "close": close,
            "rate": rate_aln,
            "kst": kst["kst"],
            "kst_signal": kst["signal"],
            "mf": mf,
            "mom_mf": mom_mf,
            "mom_px": mom_px,
            "diffusion": diff,
        }
    )
    frame["kst_sig"] = np.sign(frame["kst"] - frame["kst_signal"])
    frame["mf_sig"] = np.where(frame["mom_mf"] > frame["mom_px"], 1.0, -1.0)
    frame.loc[frame["mom_mf"].isna() | frame["mom_px"].isna(), "mf_sig"] = np.nan
    frame["diff_sig"] = ((frame["diffusion"] - 50.0) / 50.0).clip(-1.0, 1.0)
    return frame, warnings


def weight_grid() -> list[tuple[float, float, float]]:
    out = []
    for w_kst in np.round(np.arange(0.30, 0.60 + 1e-9, 0.05), 2):
        for w_mf in np.round(np.arange(0.15, 0.40 + 1e-9, 0.05), 2):
            w_diff = round(1.0 - float(w_kst) - float(w_mf), 2)
            if 0.10 - 1e-9 <= w_diff <= 0.40 + 1e-9:
                out.append((float(w_kst), float(w_mf), float(w_diff)))
    return out


def positions_from_score(score: pd.Series, threshold: float) -> pd.Series:
    """Старая двусторонняя схема. В шапке по умолчанию больше не используется."""
    pos = pd.Series(0.0, index=score.index)
    pos[score > threshold] = 1.0
    pos[score < -threshold] = -1.0
    pos[score.isna()] = np.nan
    return pos


def regime_positions(score: pd.Series, threshold: float) -> pd.Series:
    """Фильтр режима: LONG только выше порога, иначе защита. Шорта нет."""
    pos = pd.Series(0.0, index=score.index)
    pos[score > threshold] = 1.0
    pos[score.isna()] = np.nan
    return pos


def _metrics(close: pd.Series, position: pd.Series) -> dict:
    # Сигнал закрытия исполняется на следующей сессии, без заглядывания вперёд.
    held = position.shift(1)
    ret = close.pct_change()
    strat = (held * ret).fillna(0.0)
    valid = held.notna() & ret.notna()
    strat = strat[valid]
    if strat.empty:
        return {
            "cagr": None,
            "sharpe": None,
            "maxdd": None,
            "win_rate": None,
            "trades": 0,
            "days": 0,
        }
    equity = (1.0 + strat).cumprod()
    years = max(len(strat) / 252.0, 1e-9)
    cagr = float(equity.iloc[-1] ** (1.0 / years) - 1.0) if equity.iloc[-1] > 0 else -1.0
    vol = float(strat.std(ddof=0))
    sharpe = float(strat.mean() / vol * math.sqrt(252)) if vol > 0 else 0.0
    maxdd = float((equity / equity.cummax() - 1.0).min())

    trades = []
    current = 0.0
    entry_eq = 1.0
    eq_vals = equity.to_numpy()
    pos_vals = held.fillna(0.0).to_numpy()
    # equity already aligned to strat index; rebuild trade pnl from position changes
    prev = 0.0
    start_i = None
    for i, pos in enumerate(pos_vals):
        if pos != prev:
            if prev != 0.0 and start_i is not None:
                start_eq = eq_vals[start_i - 1] if start_i > 0 else 1.0
                trades.append(eq_vals[i - 1] / start_eq - 1.0)
            if pos != 0.0:
                start_i = i
            else:
                start_i = None
            prev = pos
    if prev != 0.0 and start_i is not None:
        start_eq = eq_vals[start_i - 1] if start_i > 0 else 1.0
        trades.append(eq_vals[-1] / start_eq - 1.0)
    wins = sum(1 for x in trades if x > 0)
    win_rate = (wins / len(trades)) if trades else None
    return {
        "cagr": round(cagr, 4),
        "sharpe": round(sharpe, 3),
        "maxdd": round(maxdd, 4),
        "win_rate": None if win_rate is None else round(win_rate, 4),
        "trades": len(trades),
        "days": int(len(strat)),
    }


def score_series(frame: pd.DataFrame, weights: tuple[float, float, float]) -> pd.Series:
    w_kst, w_mf, w_diff = weights
    return w_kst * frame["kst_sig"] + w_mf * frame["mf_sig"] + w_diff * frame["diff_sig"]


def _regime_metrics(
    close: pd.Series,
    position: pd.Series,
    defense_close: pd.Series | None,
    defense: str,
) -> dict:
    """Доходность режима: в LONG берём IMOEX, в защите — кэш 0% или дневной ход RGBI."""
    held = position.shift(1)
    eq_ret = close.pct_change()
    if defense == "ofz" and defense_close is not None and defense_close.notna().sum() >= 2:
        def_ret = defense_close.reindex(close.index).ffill().pct_change()
    else:
        def_ret = pd.Series(0.0, index=close.index)
    strat = pd.Series(np.nan, index=close.index)
    strat[held == 1.0] = eq_ret[held == 1.0]
    strat[held == 0.0] = def_ret[held == 0.0]
    valid = held.notna() & strat.notna()
    strat = strat[valid]
    held_valid = held[valid]
    empty = {
        "cagr": None, "sharpe": None, "maxdd": None, "win_rate": None,
        "trades": 0, "days": 0, "time_in_stocks": None, "time_in_defense": None,
    }
    if strat.empty:
        return empty
    equity = (1.0 + strat).cumprod()
    years = max(len(strat) / 252.0, 1e-9)
    cagr = float(equity.iloc[-1] ** (1.0 / years) - 1.0) if equity.iloc[-1] > 0 else -1.0
    vol = float(strat.std(ddof=0))
    sharpe = float(strat.mean() / vol * math.sqrt(252)) if vol > 0 else 0.0
    maxdd = float((equity / equity.cummax() - 1.0).min())
    # Сделка — непрерывный отрезок в акциях. Защитные дни в сделки не входят.
    trades = []
    eq_vals = equity.to_numpy()
    pos_vals = held_valid.fillna(0.0).to_numpy()
    prev = 0.0
    start_i = None
    for i, pos in enumerate(pos_vals):
        if pos != prev:
            if prev == 1.0 and start_i is not None:
                start_eq = eq_vals[start_i - 1] if start_i > 0 else 1.0
                trades.append(eq_vals[i - 1] / start_eq - 1.0)
            start_i = i if pos == 1.0 else None
            prev = pos
    if prev == 1.0 and start_i is not None:
        start_eq = eq_vals[start_i - 1] if start_i > 0 else 1.0
        trades.append(eq_vals[-1] / start_eq - 1.0)
    wins = sum(1 for x in trades if x > 0)
    in_stocks = float((held_valid == 1.0).mean())
    return {
        "cagr": round(cagr, 4),
        "sharpe": round(sharpe, 3),
        "maxdd": round(maxdd, 4),
        "win_rate": None if not trades else round(wins / len(trades), 4),
        "trades": len(trades),
        "days": int(len(strat)),
        "time_in_stocks": round(in_stocks, 4),
        "time_in_defense": round(1.0 - in_stocks, 4),
    }


def backtest_regime(
    frame: pd.DataFrame,
    rgbi: pd.Series | None,
    threshold: float = DEFAULT_THRESHOLD,
) -> dict:
    """Метрики фильтра режима на зафиксированных весах. Сетку не перебираем."""
    ready = frame.dropna(subset=["close", "kst_sig", "mf_sig", "diff_sig"]).copy()
    score = score_series(ready, LOCKED_WEIGHTS)
    pos = regime_positions(score, threshold)
    rgbi_aln = None if rgbi is None or rgbi.empty else rgbi.reindex(ready.index).ffill()
    ofz_ok = rgbi_aln is not None and int(rgbi_aln.notna().sum()) >= 60

    def _slice(defense: str, start: str | None, end: str | None) -> dict:
        part = ready
        if start:
            part = part.loc[start:]
        if end:
            part = part.loc[:end]
        px = None if defense != "ofz" or not ofz_ok else rgbi_aln.loc[part.index]
        return _regime_metrics(part["close"], pos.loc[part.index], px, defense if ofz_ok or defense == "cash" else "cash")

    def _pair(defense: str) -> dict:
        return {
            "in_sample": _slice(defense, None, IN_SAMPLE_END),
            "out_of_sample": _slice(defense, OUT_SAMPLE_START, None),
        }

    buy_hold_pos = pd.Series(1.0, index=ready.index)
    threshold_rows = {}
    for level in (0.3, 0.5, 0.6):
        level_pos = regime_positions(score, level)
        threshold_rows[f"{level:.1f}"] = {}
        for defense in ("cash", "ofz"):
            threshold_rows[f"{level:.1f}"][defense] = {}
            for label, start, end in (
                ("in_sample", None, IN_SAMPLE_END),
                ("out_of_sample", OUT_SAMPLE_START, None),
            ):
                part = ready.loc[start:end] if start else ready.loc[:end]
                px = None if defense != "ofz" or not ofz_ok else rgbi_aln.loc[part.index]
                use = defense if ofz_ok or defense == "cash" else "cash"
                threshold_rows[f"{level:.1f}"][defense][label] = _regime_metrics(
                    part["close"], level_pos.loc[part.index], px, use
                )
    return {
        "threshold": threshold,
        "locked": True,
        "mode": "regime",
        "defense_default": "ofz" if ofz_ok else "cash",
        "rgbi_available": ofz_ok,
        "selected": {"w_kst": LOCKED_WEIGHTS[0], "w_mf": LOCKED_WEIGHTS[1], "w_diff": LOCKED_WEIGHTS[2]},
        "cash": _pair("cash"),
        "ofz": _pair("ofz"),
        "thresholds": threshold_rows,
        "buy_hold": {
            "in_sample": _metrics(ready.loc[:IN_SAMPLE_END, "close"], buy_hold_pos.loc[:IN_SAMPLE_END]),
            "out_of_sample": _metrics(ready.loc[OUT_SAMPLE_START:, "close"], buy_hold_pos.loc[OUT_SAMPLE_START:]),
        },
        "metrics_as_of": pd.Timestamp(ready.index.max()).strftime("%Y-%m-%d") if not ready.empty else None,
        "top10": [],
        "grid_size": 0,
    }


def backtest_weights(frame: pd.DataFrame, threshold: float = DEFAULT_THRESHOLD) -> dict:
    """Пересчитать метрики на зафиксированных весах. Сетку больше не перебираем."""
    ready = frame.dropna(subset=["close", "kst_sig", "mf_sig", "diff_sig"]).copy()
    weights = LOCKED_WEIGHTS
    score = score_series(ready, weights)
    pos = positions_from_score(score, threshold)
    ins = ready.loc[:IN_SAMPLE_END]
    oos = ready.loc[OUT_SAMPLE_START:]
    in_sample = _metrics(ins["close"], pos.loc[ins.index])
    out_of_sample = _metrics(oos["close"], pos.loc[oos.index])
    constraint_met = (in_sample["maxdd"] or -1) >= MAXDD_FLOOR
    return {
        "threshold": threshold,
        "constraint": "веса зафиксированы прошлым бэктестом; повторный подбор отключён",
        "constraint_met": constraint_met,
        "locked": True,
        "selected": {
            "w_kst": weights[0],
            "w_mf": weights[1],
            "w_diff": weights[2],
        },
        "in_sample": in_sample,
        "out_of_sample": out_of_sample,
        "metrics_as_of": pd.Timestamp(ready.index.max()).strftime("%Y-%m-%d") if not ready.empty else None,
        "top10": [],
        "grid_size": 0,
    }


def _latest_signal(frame: pd.DataFrame, weights: tuple[float, float, float], threshold: float) -> dict:
    score = score_series(frame, weights)
    pos = regime_positions(score, threshold)
    last = frame.dropna(subset=["kst_sig", "mf_sig", "diff_sig"]).index.max()
    value = float(pos.loc[last]) if pd.notna(pos.loc[last]) else 0.0
    label = "LONG (акции)" if value > 0 else "ЗАЩИТА: ОФЗ"
    return {
        "as_of": pd.Timestamp(last).strftime("%Y-%m-%d"),
        "price": round(float(frame.loc[last, "close"]), 2),
        "score": round(float(score.loc[last]), 4),
        "threshold": threshold,
        "signal": label,
        "kst": round(float(frame.loc[last, "kst"]), 4),
        "kst_signal": round(float(frame.loc[last, "kst_signal"]), 4),
        "diffusion": round(float(frame.loc[last, "diffusion"]), 2),
        "rate": round(float(frame.loc[last, "rate"]), 4),
        "mf_regime": "бычий" if frame.loc[last, "mf_sig"] > 0 else "медвежий",
    }


def _chart_points(frame: pd.DataFrame, score: pd.Series) -> dict:
    view = frame.dropna(subset=["kst", "kst_signal", "diffusion"]).iloc[-1300:]
    dates = [d.strftime("%Y-%m-%d") for d in view.index]
    def col(name):
        return [None if pd.isna(v) else round(float(v), 4) for v in view[name]]
    return {
        "dates": dates,
        "close": col("close"),
        "kst": col("kst"),
        "kst_signal": col("kst_signal"),
        "mom_mf": col("mom_mf"),
        "mom_px": col("mom_px"),
        "diffusion": col("diffusion"),
        "score": [None if pd.isna(score.loc[d]) else round(float(score.loc[d]), 4) for d in view.index],
    }


def prepared_basket(basket: dict[str, pd.Series]) -> dict[str, pd.Series]:
    """YDEX до июля 2024 склеивается с YNDX по доходности, без скачка цены."""
    out = {ticker: basket.get(ticker, pd.Series(dtype=float)) for ticker in DEFAULT_BASKET}
    out["YDEX"] = splice_yandex(
        basket.get("YNDX", pd.Series(dtype=float)),
        basket.get("YDEX", pd.Series(dtype=float)),
    )
    return out


def prepared_bf(basket: dict[str, pd.Series]) -> dict[str, pd.Series]:
    """Корзина Bottom Fisher. T до ноября 2024 склеивается с TCSG, YDEX — с YNDX."""
    out = {ticker: basket.get(ticker, pd.Series(dtype=float)) for ticker in BF_BASKET}
    out["YDEX"] = splice_yandex(
        basket.get("YNDX", pd.Series(dtype=float)),
        basket.get("YDEX", pd.Series(dtype=float)),
    )
    out["T"] = splice_yandex(
        basket.get("TCSG", pd.Series(dtype=float)),
        basket.get("T", pd.Series(dtype=float)),
    )
    return out


def build_payload(inputs: dict | None = None, prefer_rate: str = "ruonia", threshold: float = DEFAULT_THRESHOLD) -> dict:
    inputs = inputs or load_inputs()
    if not inputs.get("imoex"):
        inputs = refresh_inputs()
    extras_now = inputs.get("extras") or {}
    if not extras_now.get("rgbi") or not extras_now.get("moexmm"):
        inputs = ensure_extra_inputs(inputs, fetch_missing=True)
    if any(not (inputs.get("basket") or {}).get(ticker) for ticker in BF_BASKET):
        inputs = ensure_bf_inputs(inputs, fetch_missing=True)
    extras_now = inputs.get("extras") or {}
    if (
        not extras_now.get("usdrub")
        or not extras_now.get("gldrub")
        or not extras_now.get("rugbitr1y")
        or not extras_now.get("ruabitr")
        or not extras_now.get("gbprub")
    ):
        from scripts.pring_steps import ensure_step_inputs

        inputs = ensure_step_inputs(inputs, fetch_missing=True)
    imoex = _series_from_map(inputs.get("imoex"))
    imoex = overlay_local(imoex, _csv_series(INDICES_CSV, "index", "IMOEX"))
    raw_basket = {k: _series_from_map(v) for k, v in (inputs.get("basket") or {}).items()}
    for ticker in list(raw_basket):
        if ticker == "YNDX":
            continue
        raw_basket[ticker] = overlay_local(raw_basket[ticker], _csv_series(PRICES_CSV, "ticker", ticker))
    basket = prepared_basket(raw_basket)
    rates = {
        "ruonia": _series_from_map((inputs.get("rates") or {}).get("ruonia")),
        "ofz1y": _series_from_map((inputs.get("rates") or {}).get("ofz1y")),
        "key": _series_from_map((inputs.get("rates") or {}).get("key")),
    }
    rate_id, rate, rate_notes = choose_rate(rates, prefer_rate)
    frame, warnings = build_indicators(imoex, rate, basket, DEFAULT_BASKET)
    warnings = list(inputs.get("warnings") or []) + rate_notes + warnings
    extras_in = inputs.get("extras") or {}
    rgbi = _series_from_map(extras_in.get("rgbi"))
    bt = backtest_regime(frame, rgbi, threshold)
    weights = (bt["selected"]["w_kst"], bt["selected"]["w_mf"], bt["selected"]["w_diff"])
    latest = _latest_signal(frame, weights, threshold)
    if not bt.get("rgbi_available"):
        latest["signal"] = "ЗАЩИТА: КЭШ" if latest["signal"].startswith("ЗАЩИТА") else latest["signal"]
        warnings.append("RGBI недоступен: защита переключена на кэш.")
    score = score_series(frame, weights)
    # Компактные ряды для пересчёта в браузере после смены параметров.
    aligned_index = imoex.dropna().sort_index().index
    client_basket = {}
    bf_prepared = prepared_bf(raw_basket)
    for ticker in list(dict.fromkeys(DEFAULT_BASKET + BF_BASKET)):
        source = bf_prepared.get(ticker, basket.get(ticker, pd.Series(dtype=float)))
        series = source.reindex(aligned_index)
        client_basket[ticker] = [None if pd.isna(v) else round(float(v), 4) for v in series]
    client_rates = {}
    for name, series in rates.items():
        aligned = align_rate(series, aligned_index)
        client_rates[name] = [None if pd.isna(v) else round(float(v), 4) for v in aligned]
    labels = {"ruonia": "RUONIA", "ofz1y": "ОФЗ 1Y", "key": "ключевая ставка ЦБ"}
    extras_in = inputs.get("extras") or {}
    client_extras = {}
    for name in ("rgbi", "rgbitr", "moexog", "moexmm", "ofz10y", "brent"):
        aligned = align_rate(_series_from_map(extras_in.get(name)), aligned_index)
        client_extras[name] = [None if pd.isna(v) else round(float(v), 4) for v in aligned]
    from scripts.pring_steps import align_step_extras

    client_extras.update(align_step_extras(extras_in, aligned_index))
    payload = {
        "ok": True,
        "title": "Стратегия Мартина Принга",
        "as_of": latest["as_of"],
        "updated_at": datetime.now(timezone(timedelta(hours=3))).strftime("%Y-%m-%d %H:%M МСК"),
        "rate": {
            "id": rate_id,
            "label": labels.get(rate_id, rate_id),
            "why": RATE_CHOICE["why"],
        },
        "basket": DEFAULT_BASKET,
        "bf_basket": BF_BASKET,
        "params": {
            "kst_roc": list(KST_ROC),
            "kst_sma": list(KST_SMA),
            "kst_signal": KST_SIGNAL,
            "mf_roc": MF_ROC,
            "mf_sma": MF_SMA,
            "diff_sma": DIFF_SMA,
            "diff_smooth": DIFF_SMOOTH,
            "threshold": threshold,
        },
        "weights": bt["selected"],
        "backtest": bt,
        "latest": latest,
        "chart": _chart_points(frame, score),
        "warnings": warnings,
        "step_notes": list(inputs.get("step_notes") or []),
        "bnh_notes": list(inputs.get("bnh_notes") or []),
        "bnh_meta": dict(inputs.get("bnh_meta") or {}),
        "rd_notes": list(inputs.get("rd_notes") or []),
        "rd_meta": dict(inputs.get("rd_meta") or {}),
        "cycle_notes": list(inputs.get("cycle_notes") or []),
        "cycle_meta": dict(inputs.get("cycle_meta") or {}),
        "cycle_rf": dict(inputs.get("cycle_rf") or {}),
        "inputs": {
            "dates": [d.strftime("%Y-%m-%d") for d in aligned_index],
            "imoex": [round(float(v), 4) for v in imoex.reindex(aligned_index)],
            "rates": client_rates,
            "basket": client_basket,
            "extras": client_extras,
        },
        "metrics_as_of": bt.get("metrics_as_of"),
        "disclaimer": (
            "Веса — результат бэктеста, а не гарантия будущей доходности. "
            "Рынок РФ структурно изменился после 2022 года. "
            "Не является индивидуальной инвестиционной рекомендацией."
        ),
    }
    return payload


def _tail_start_series(series: pd.Series, force: bool = False) -> str:
    if series.empty or force:
        return START
    last = pd.Timestamp(series.index.max()) - pd.Timedelta(days=10)
    return max(START, last.strftime("%Y-%m-%d"))


def ensure_extra_inputs(inputs: dict, fetch_missing: bool = True) -> dict:
    """Ряды для Confidence Ratio, доходности ОФЗ и сырьевого отношения.

    Локальные CSV дашборда начинаются с 2021 года. Если кэш пуст, добираем
    историю ISS с 2015 года. Сбой сети оставляет предупреждение, не исключение.
    """
    extras = dict(inputs.get("extras") or {})
    warnings = list(inputs.get("warnings") or [])
    today = date.today().isoformat()
    imoex_last = max((inputs.get("imoex") or {"2015-01-01": 0}).keys())

    def _load_index(secid: str) -> pd.Series:
        cached = _series_from_map(extras.get(secid.lower()))
        local = _csv_series(INDICES_CSV, "index", secid)
        series = overlay_local(cached, local)
        stale = series.empty or pd.Timestamp(series.index.max()).strftime("%Y-%m-%d") < imoex_last
        short_history = (not series.empty) and pd.Timestamp(series.index.min()) > pd.Timestamp(START) + pd.Timedelta(days=40)
        if fetch_missing and (series.empty or stale or short_history or len(series) < 400):
            try:
                start = START if (series.empty or short_history) else _tail_start_series(series)
                fresh = fetch_index(secid, start, today)
                if not fresh.empty:
                    series = fresh if series.empty else pd.concat([series, fresh])
                    series = series[~series.index.duplicated(keep="last")].sort_index()
            except Exception as exc:  # noqa: BLE001
                warnings.append(f"{secid} ISS: {exc}")
        series = overlay_local(series, local)
        if series.empty:
            warnings.append(f"{secid}: ряда нет, будет запасной ряд")
        return series

    for secid in ("RGBI", "RGBITR", "MOEXOG", "MOEXMM"):
        extras[secid.lower()] = _map_from_series(_load_index(secid))

    ofz10 = overlay_local(_series_from_map(extras.get("ofz10y")), load_ofz_10y())
    extras["ofz10y"] = _map_from_series(ofz10)
    if ofz10.empty:
        warnings.append("Доходность ОФЗ 10Y недоступна")

    brent = overlay_local(_series_from_map(extras.get("brent")), _csv_series(CANDLES_CSV, "ticker", "BR"))
    brent = brent[brent > 0]
    extras["brent"] = _map_from_series(brent)
    if brent.empty:
        warnings.append("Brent недоступен, сырьевой ряд возьмёт MOEXOG")

    inputs["extras"] = extras
    inputs["warnings"] = warnings[-40:]
    return inputs


def ensure_bf_inputs(inputs: dict, fetch_missing: bool = True) -> dict:
    """Догрузить бумаги Bottom Fisher. Пропуск тикера не роняет стратегию."""
    basket = dict(inputs.get("basket") or {})
    warnings = list(inputs.get("warnings") or [])
    today = date.today().isoformat()
    wanted = list(dict.fromkeys(BF_BASKET + ["YNDX", "TCSG"]))
    for ticker in wanted:
        current = _series_from_map(basket.get(ticker))
        local_name = "YDEX" if ticker == "YNDX" else ticker
        if ticker not in ("YNDX", "TCSG"):
            current = overlay_local(current, _csv_series(PRICES_CSV, "ticker", local_name))
        short_history = current.empty or pd.Timestamp(current.index.min()) > pd.Timestamp(START) + pd.Timedelta(days=40)
        # T и TCSG короче рынка по построению: догружаем только если ряда нет.
        young = ticker in {"T", "TCSG", "YDEX", "YNDX"}
        if fetch_missing and (current.empty or (short_history and not young) or len(current) < 60):
            try:
                fresh = fetch_share(ticker, START, today)
                if not fresh.empty:
                    current = fresh if current.empty else pd.concat([current, fresh])
                    current = current[~current.index.duplicated(keep="last")].sort_index()
            except Exception as exc:  # noqa: BLE001
                warnings.append(f"{ticker} ISS: {exc}")
        if ticker not in ("YNDX", "TCSG"):
            current = overlay_local(current, _csv_series(PRICES_CSV, "ticker", local_name))
        basket[ticker] = _map_from_series(current)
        if current.empty:
            warnings.append(f"{ticker}: нет цен, Bottom Fisher пропустит бумагу")
            print(f"pring bf skip {ticker}", flush=True)
    inputs["basket"] = basket
    inputs["warnings"] = warnings[-40:]
    return inputs


def write_dashboard_payload(refresh: bool = False, fetch_ofz: bool = True, update_tail: bool = False) -> dict:
    if refresh or update_tail or not INPUTS_PATH.exists():
        inputs = refresh_inputs(force=refresh, fetch_ofz=fetch_ofz)
    else:
        inputs = load_inputs()
    # Подтянуть свежие закрытия из CSV дашборда, чтобы срез совпал с IMOEX.
    imoex = overlay_local(_series_from_map(inputs.get("imoex")), _csv_series(INDICES_CSV, "index", "IMOEX"))
    inputs["imoex"] = _map_from_series(imoex)
    basket = inputs.get("basket") or {}
    for ticker, raw in list(basket.items()):
        if ticker == "YNDX":
            continue
        series = overlay_local(_series_from_map(raw), _csv_series(PRICES_CSV, "ticker", ticker))
        basket[ticker] = _map_from_series(series)
    inputs["basket"] = basket
    inputs = ensure_extra_inputs(inputs, fetch_missing=True)
    inputs = ensure_bf_inputs(inputs, fetch_missing=True)
    from scripts.pring_steps import ensure_step_inputs

    inputs = ensure_step_inputs(inputs, fetch_missing=True)
    INPUTS_PATH.write_text(json.dumps(inputs, ensure_ascii=False), encoding="utf-8")
    payload = build_payload(inputs)
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    latest = payload["latest"]
    print(
        f"pring {latest['as_of']}: {latest['signal']} score={latest['score']} "
        f"rate={payload['rate']['label']} w={payload['weights']}",
        flush=True,
    )
    return payload


def load_dashboard_payload() -> dict | None:
    if not OUTPUT_PATH.exists():
        return None
    return json.loads(OUTPUT_PATH.read_text(encoding="utf-8"))


def main() -> None:
    parser = argparse.ArgumentParser(description="Стратегия Мартина Принга для IMOEX")
    parser.add_argument("--dashboard", action="store_true", help="пересчитать payload дашборда")
    parser.add_argument("--refresh", action="store_true", help="заново скачать историю")
    parser.add_argument("--skip-ofz", action="store_true", help="не качать историю КБД 1Y")
    args = parser.parse_args()
    if args.dashboard or args.refresh or not OUTPUT_PATH.exists():
        write_dashboard_payload(
            refresh=args.refresh or not INPUTS_PATH.exists(),
            fetch_ofz=not args.skip_ofz,
            update_tail=True,
        )
    else:
        payload = load_dashboard_payload() or {}
        print(json.dumps(payload.get("latest") or {}, ensure_ascii=False))


if __name__ == "__main__":
    main()
