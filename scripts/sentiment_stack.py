"""Стек Sentiment (Swenlin / DecisionPoint) — MOEX A/D и PCR для хаба."""
from __future__ import annotations

import csv
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
CLEAN = ROOT / "data" / "clean"

PCR_WIN = 10
PCR_LO = 0.8
PCR_HI = 1.2
LOOKBACK_DAYS = 420


def _num(v: Any) -> float | None:
    if v in (None, ""):
        return None
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    if x != x:  # NaN
        return None
    return x


def _load_imoex_ohlc() -> list[dict[str, Any]]:
    path = CLEAN / "prices_daily.csv"
    if not path.exists():
        return []
    out: list[dict[str, Any]] = []
    with path.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            if (row.get("ticker") or "").strip() != "IMOEX":
                continue
            d = (row.get("date") or "")[:10]
            o = _num(row.get("open"))
            c = _num(row.get("close")) or _num(row.get("close_adj"))
            if not d or c is None:
                continue
            if o is None:
                o = c
            vol = _num(row.get("volume_rub"))
            out.append({"date": d, "open": o, "close": c, "volume": vol})
    out.sort(key=lambda r: r["date"])
    return out


def build_moex_ad_pack(series: dict[str, dict[str, float]] | None = None) -> dict[str, Any]:
    """Кумулятивная линия A/D по акциям терминала + IMOEX (как Zweig/Williams на MOEX)."""
    try:
        from scripts.zweig_rf import load_equity_closes
    except ImportError:
        return {"ok": False, "note": "zweig_rf недоступен", "history": []}

    equity = load_equity_closes()
    if len(equity) < 5:
        return {"ok": False, "note": "мало акций для A/D", "history": []}

    all_dates = sorted({d for m in equity.values() for d in m})
    prev: dict[str, float] = {}
    cum = 0
    ad_by_day: dict[str, float] = {}
    net_by_day: dict[str, int] = {}
    for d in all_dates:
        adv = dec = used = 0
        for _t, closes in equity.items():
            c = closes.get(d)
            if c is None:
                continue
            pc = prev.get(_t)
            prev[_t] = c
            if pc is None:
                continue
            used += 1
            if c > pc:
                adv += 1
            elif c < pc:
                dec += 1
        if used >= 5:
            cum += adv - dec
            ad_by_day[d] = float(cum)
            net_by_day[d] = adv - dec

    imoex = dict((series or {}).get("IMOEX") or {})
    if not imoex:
        for path in (CLEAN / "indices_daily.csv",):
            if not path.exists():
                continue
            with path.open(encoding="utf-8", newline="") as handle:
                for row in csv.DictReader(handle):
                    if (row.get("index") or "").strip() != "IMOEX":
                        continue
                    d = (row.get("date") or "")[:10]
                    c = _num(row.get("close"))
                    if d and c:
                        imoex[d] = c

    dates = sorted(set(imoex.keys()) & set(ad_by_day.keys()))
    if len(dates) < 30:
        return {"ok": False, "note": "мало пересечений IMOEX и A/D", "history": []}
    dates = dates[-LOOKBACK_DAYS:]
    hist = [
        {
            "date": d,
            "imoex": float(imoex[d]),
            "ad": ad_by_day[d],
            "net": net_by_day.get(d),
        }
        for d in dates
    ]
    last_net = net_by_day.get(dates[-1])
    return {
        "ok": True,
        "as_of": dates[-1],
        "note": "MOEX A/D — кумулятив advances−declines по вселенной акций терминала. Дивергенции с IMOEX, не абсолют уровня.",
        "universe": len(equity),
        "last_net": last_net,
        "history": hist,
    }


def build_imoex_pcr_pack() -> dict[str, Any]:
    """PCR(10) прокси: объём дней вниз / объём дней вверх по свечам IMOEX (как подвал терминала)."""
    rows = _load_imoex_ohlc()
    if len(rows) < PCR_WIN + 5:
        return {"ok": False, "note": "мало истории IMOEX для PCR", "history": []}
    rows = rows[-LOOKBACK_DAYS:]
    hist: list[dict[str, Any]] = []
    q_c: list[float] = []
    q_p: list[float] = []
    sum_c = 0.0
    sum_p = 0.0
    for row in rows:
        o, c = row["open"], row["close"]
        vol = row.get("volume")
        if vol is None or vol <= 0:
            vol = abs(c - o) * 1000.0
        is_up = c >= o
        call_v = vol if is_up else 0.0
        put_v = 0.0 if is_up else vol
        q_c.append(call_v)
        q_p.append(put_v)
        sum_c += call_v
        sum_p += put_v
        if len(q_c) > PCR_WIN:
            sum_c -= q_c.pop(0)
            sum_p -= q_p.pop(0)
        if len(q_c) < PCR_WIN:
            ratio = None
        elif sum_c > 0:
            ratio = sum_p / sum_c
        else:
            ratio = 2.0 if sum_p > 0 else 1.0
        hist.append(
            {
                "date": row["date"],
                "imoex": c,
                "pcr": ratio,
            }
        )
    last = hist[-1] if hist else {}
    pcr = last.get("pcr")
    zone = "neutral"
    if pcr is not None:
        if pcr > PCR_HI:
            zone = "put_heavy"
        elif pcr < PCR_LO:
            zone = "call_heavy"
    return {
        "ok": True,
        "as_of": rows[-1]["date"],
        "zone": zone,
        "pcr_lo": PCR_LO,
        "pcr_hi": PCR_HI,
        "win": PCR_WIN,
        "note": f"PCR({PCR_WIN}) прокси по свечам IMOEX: Put=объём дней вниз, Call=объём дней вверх. Не биржевой OI опционов.",
        "history": hist,
    }