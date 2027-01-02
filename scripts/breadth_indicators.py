"""OBV, McClellan, ATR, High-Low по свечам терминала (58 акций)."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]


def _ema(values: list[float | None], period: int) -> list[float | None]:
    out: list[float | None] = [None] * len(values)
    if period <= 0:
        return out
    k = 2 / (period + 1)
    prev: float | None = None
    for i, v in enumerate(values):
        if v is None:
            continue
        if prev is None:
            prev = v
            out[i] = v
            continue
        prev = v * k + prev * (1 - k)
        out[i] = prev
    return out


def _sma(values: list[float | None], period: int) -> list[float | None]:
    out: list[float | None] = [None] * len(values)
    for i in range(period - 1, len(values)):
        sl = values[i - period + 1 : i + 1]
        if any(x is None for x in sl):
            continue
        out[i] = sum(sl) / period  # type: ignore[arg-type]
    return out


def _wilder_atr(bars: list[dict[str, Any]], period: int = 14) -> tuple[list[float | None], list[float | None]]:
    n = len(bars)
    tr = [0.0] * n
    for i in range(n):
        h = float(bars[i].get("high") or 0)
        l = float(bars[i].get("low") or 0)
        c = float(bars[i].get("close") or 0)
        if i == 0:
            tr[i] = h - l
        else:
            pc = float(bars[i - 1].get("close") or c)
            tr[i] = max(h - l, abs(h - pc), abs(l - pc))
    atr: list[float | None] = [None] * n
    if n < period:
        return atr, [None] * n
    seed = sum(tr[:period]) / period
    atr[period - 1] = seed
    prev = seed
    for i in range(period, n):
        prev = (prev * (period - 1) + tr[i]) / period
        atr[i] = prev
    atr_pct = [
        (atr[i] / float(bars[i]["close"]) * 100) if atr[i] is not None and bars[i].get("close") else None
        for i in range(n)
    ]
    return atr, atr_pct


def _obv(bars: list[dict[str, Any]]) -> tuple[list[float | None], list[float | None]]:
    n = len(bars)
    obv = [0.0] * n
    for i in range(1, n):
        c0 = float(bars[i - 1].get("close") or 0)
        c1 = float(bars[i].get("close") or 0)
        vol = float(bars[i].get("volume") or 0)
        if c1 > c0:
            obv[i] = obv[i - 1] + vol
        elif c1 < c0:
            obv[i] = obv[i - 1] - vol
        else:
            obv[i] = obv[i - 1]
    obv_sma = _sma(obv, 20)
    return obv, obv_sma


def build_breadth_pack(candles: dict[str, Any], *, include_series: bool = False) -> dict[str, Any]:
    """candles: {bars: {ticker: [{time, o,h,l,c, volume}]}, tickers: [...]}"""
    bars_map: dict[str, list[dict]] = dict(candles.get("bars") or {})
    tickers = [t for t in (candles.get("tickers") or []) if t in bars_map and bars_map[t]]
    per_ticker: dict[str, Any] = {}

    for tk in tickers:
        bars = bars_map[tk]
        if len(bars) < 3:
            continue
        obv, obv_sma = _obv(bars)
        atr, atr_pct = _wilder_atr(bars, 14)
        atr_hist = [x for x in atr_pct if x is not None]
        atr_hist.sort()
        p20 = atr_hist[int(len(atr_hist) * 0.2)] if len(atr_hist) > 5 else None
        p80 = atr_hist[int(len(atr_hist) * 0.8)] if len(atr_hist) > 5 else None
        last = len(bars) - 1
        obv_trend = "neutral"
        if obv_sma[last] is not None:
            slope_up = last >= 5 and obv[last] is not None and obv[last - 5] is not None and obv[last] > obv[last - 5]
            slope_down = last >= 5 and obv[last] is not None and obv[last - 5] is not None and obv[last] < obv[last - 5]
            if obv[last] > obv_sma[last] and slope_up:
                obv_trend = "up"
            elif obv[last] < obv_sma[last] or slope_down:
                obv_trend = "down"
        row = {
            "obvTrend": obv_trend,
            "obv": obv[last],
            "obvSma20": obv_sma[last],
            "atr14": atr[last],
            "atrPct": atr_pct[last],
            "atrPctP20": p20,
            "atrPctP80": p80,
        }
        if include_series:
            row["series"] = {
                "times": [b["time"] for b in bars],
                "obv": obv,
                "obvSma20": obv_sma,
                "atrPct": atr_pct,
            }
        per_ticker[tk] = row

    try:
        from scripts.sentiment_stack import build_moex_ad_pack

        ad = build_moex_ad_pack()
    except Exception as exc:  # noqa: BLE001
        ad = {"ok": False, "note": str(exc), "history": []}

    mcc_hist: list[dict[str, Any]] = []
    hl_hist: list[dict[str, Any]] = []
    hl_short_window = False

    if ad.get("ok") and ad.get("history"):
        nets = [int(h.get("net") or 0) for h in ad["history"]]
        dates = [h["date"] for h in ad["history"]]
        e19 = _ema([float(x) for x in nets], 19)
        e39 = _ema([float(x) for x in nets], 39)
        osc = [(e19[i] - e39[i]) if e19[i] is not None and e39[i] is not None else None for i in range(len(nets))]
        summ = 0.0
        summ_line: list[float | None] = []
        for o in osc:
            if o is None:
                summ_line.append(None)
            else:
                summ += o
                summ_line.append(summ)
        for i, d in enumerate(dates):
            mcc_hist.append({"date": d, "osc": osc[i], "summ": summ_line[i], "net": nets[i]})

    # High-Low index
    all_dates = sorted({b["time"] for tk in tickers for b in bars_map[tk]})
    win = 252
    min_win = 126
    closes_by_tk: dict[str, dict[str, float]] = {}
    for tk in tickers:
        closes_by_tk[tk] = {b["time"]: float(b["close"]) for b in bars_map[tk]}
    highs_by_day: dict[str, int] = {}
    lows_by_day: dict[str, int] = {}
    for di, d in enumerate(all_dates):
        nh = nl = 0
        for tk in tickers:
            series = bars_map[tk]
            idx = next((j for j, b in enumerate(series) if b["time"] == d), None)
            if idx is None:
                continue
            start = max(0, idx - win + 1)
            if idx - start + 1 < min_win:
                hl_short_window = True
            window = series[start : idx + 1]
            if not window:
                continue
            hi = max(float(b["high"]) for b in window)
            lo = min(float(b["low"]) for b in window)
            c = float(series[idx]["close"])
            if c >= hi:
                nh += 1
            if c <= lo:
                nl += 1
        highs_by_day[d] = nh
        lows_by_day[d] = nl
    raw_hl = []
    for d in all_dates:
        h, l = highs_by_day[d], lows_by_day[d]
        if h + l == 0:
            raw_hl.append(None)
        else:
            raw_hl.append(100.0 * h / (h + l))
    hl_sma = _sma(raw_hl, 10)
    for i, d in enumerate(all_dates):
        hl_hist.append({"date": d, "hl": raw_hl[i], "hlSma10": hl_sma[i], "newHighs": highs_by_day[d], "newLows": lows_by_day[d]})

    for tk, per_ticker_row in per_ticker.items():
        bars = bars_map[tk]
        obv_full, _ = _obv(bars)
        div = _obv_divergence(bars, obv_full, lookback=60)
        per_ticker_row["obvDivBear"] = div.get("bearish", False)
        per_ticker_row["obvDivBull"] = div.get("bullish", False)

    return {
        "ok": True,
        "as_of": all_dates[-1] if all_dates else ad.get("as_of"),
        "tickers": per_ticker,
        "mcclellan": mcc_hist[-420:],
        "highLow": hl_hist[-420:],
        "highLowShortWindow": hl_short_window,
        "adPack": {"ok": ad.get("ok"), "as_of": ad.get("as_of"), "last_net": ad.get("last_net")},
    }


def _obv_divergence(bars: list[dict], obv: list[float], lookback: int = 60) -> dict[str, bool]:
    n = len(bars)
    if n < lookback + 5:
        return {"bearish": False, "bullish": False}
    sl = slice(n - lookback, n)
    closes = [float(b["close"]) for b in bars][sl]
    obv_sl = obv[sl.start : sl.stop]
    i_max_c = max(range(len(closes)), key=lambda i: closes[i])
    i_min_c = min(range(len(closes)), key=lambda i: closes[i])
    bear = closes[-1] > closes[i_max_c] * 0.998 and obv_sl[-1] < obv_sl[i_max_c]
    bull = closes[-1] < closes[i_min_c] * 1.002 and obv_sl[-1] > obv_sl[i_min_c]
    return {"bearish": bear, "bullish": bull}


def build_breadth_for_dashboard(candles: dict[str, Any] | None) -> dict[str, Any]:
    if not candles:
        return {"ok": False, "note": "no candles", "tickers": {}}
    pack = build_breadth_pack(candles)
    print(
        f"breadthPack ok={pack.get('ok')} as_of={pack.get('as_of')} "
        f"tickers={len(pack.get('tickers') or {})} mcc={len(pack.get('mcclellan') or [])}"
    )
    return pack


def main() -> None:
    path = ROOT / "data" / "derived" / "breadth_pack.json"
    # smoke: empty
    print(json.dumps(build_breadth_for_dashboard({"bars": {}, "tickers": []}), ensure_ascii=False)[:200])


if __name__ == "__main__":
    main()