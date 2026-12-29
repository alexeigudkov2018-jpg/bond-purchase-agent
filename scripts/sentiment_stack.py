"""Стек Sentiment (Swenlin / DecisionPoint) — MOEX A/D и PCR для хаба."""
from __future__ import annotations

import csv
import json
import os
import re
import subprocess
import time
import urllib.error
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
CLEAN = ROOT / "data" / "clean"
MIX_PCR_CSV = CLEAN / "mix_options_pcr_daily.csv"
MIX_SECID_RE = re.compile(r"^MX\d+(BC|BF|BO|BR)", re.I)

PCR_WIN = 10
PCR_LO = 0.8
PCR_HI = 1.2
LOOKBACK_DAYS = 420
MIX_PCR_BACKFILL_PER_BUILD = int(os.environ.get("MIX_PCR_BACKFILL", "14"))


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


def _iss_json(url: str, timeout_s: int = 40, attempts: int = 3) -> dict[str, Any]:
    tmp = Path(f"/tmp/sentiment_stack_{abs(hash(url)) % 10**9}.json")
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
        except (OSError, subprocess.SubprocessError, json.JSONDecodeError, ValueError) as exc:
            last_err = exc
            if i + 1 < attempts:
                time.sleep(0.6 * (i + 1))
    raise last_err or RuntimeError("ISS fetch failed")


def _load_mix_pcr_csv() -> dict[str, tuple[int, int]]:
    if not MIX_PCR_CSV.exists():
        return {}
    out: dict[str, tuple[int, int]] = {}
    with MIX_PCR_CSV.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            d = (row.get("date") or "")[:10]
            if not d:
                continue
            try:
                put_v = int(float(row.get("put_vol") or 0))
                call_v = int(float(row.get("call_vol") or 0))
            except (TypeError, ValueError):
                continue
            out[d] = (put_v, call_v)
    return out


def _write_mix_pcr_csv(rows: dict[str, tuple[int, int]]) -> None:
    CLEAN.mkdir(parents=True, exist_ok=True)
    dates = sorted(rows.keys())
    with MIX_PCR_CSV.open("w", encoding="utf-8", newline="") as handle:
        w = csv.writer(handle)
        w.writerow(["date", "put_vol", "call_vol"])
        for d in dates:
            put_v, call_v = rows[d]
            w.writerow([d, put_v, call_v])


def _mix_side_from_secid(secid: str) -> str | None:
    """Тип опциона MIX по коду MOEX (BC/BF=Call, BO/BR=Put)."""
    m = MIX_SECID_RE.match(secid or "")
    if not m:
        return None
    code = m.group(1).upper()
    return "P" if code in ("BO", "BR") else "C"


def _history_contract_volume(rec: dict[str, Any]) -> int:
    for key in ("VOLUME", "QTY", "VALUE"):
        v = rec.get(key)
        if v is None:
            continue
        try:
            return int(float(v))
        except (TypeError, ValueError):
            continue
    return 0


def fetch_mix_option_volumes_on_date(trade_date: str) -> tuple[int, int]:
    """Суммарный объём Put/Call по опционам MIX за дату (ISS history, коды MX…)."""
    put_vol = 0
    call_vol = 0
    start = 0
    limit = 500
    for _ in range(120):
        url = (
            "https://iss.moex.com/iss/history/engines/futures/markets/options/securities.json"
            f"?date={trade_date}&iss.meta=off&start={start}&limit={limit}"
            "&history.columns=SECID,VOLUME,QTY,VALUE"
        )
        try:
            data = _iss_json(url)
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError):
            break
        block = data.get("history") or {}
        hd = block.get("data") or []
        hc = block.get("columns") or []
        if not hd:
            break
        for row in hd:
            rec = dict(zip(hc, row, strict=False))
            secid = str(rec.get("SECID") or "")
            side = _mix_side_from_secid(secid)
            if not side:
                continue
            vol = _history_contract_volume(rec)
            if side == "P":
                put_vol += vol
            else:
                call_vol += vol
        if len(hd) < limit:
            break
        start += len(hd)
    return put_vol, call_vol


def fetch_mix_option_volumes_live() -> tuple[int, int]:
    """Текущий снимок ROPD: VOLTODAY по опционам MIX (узкое окно пагинации ISS)."""
    put_vol = 0
    call_vol = 0
    for start in (118_500, 121_000):
        url = (
            "https://iss.moex.com/iss/engines/futures/markets/options/securities.json"
            f"?iss.meta=off&start={start}&limit=2500"
            "&securities.columns=SECID"
            "&marketdata.columns=VOLTODAY"
        )
        try:
            data = _iss_json(url, timeout_s=35)
        except (OSError, subprocess.SubprocessError, json.JSONDecodeError, ValueError, RuntimeError):
            continue
        sec_rows = data.get("securities", {}).get("data", [])
        md_rows = data.get("marketdata", {}).get("data", [])
        for row, md_row in zip(sec_rows, md_rows, strict=False):
            secid = str(row[0] if row else "")
            side = _mix_side_from_secid(secid)
            if not side:
                continue
            try:
                vol = int(md_row[0] or 0)
            except (TypeError, ValueError, IndexError):
                vol = 0
            if side == "P":
                put_vol += vol
            else:
                call_vol += vol
    return put_vol, call_vol


def _refresh_mix_pcr_store(trading_dates: list[str]) -> dict[str, tuple[int, int]]:
    if os.environ.get("SKIP_MIX_PCR", "").strip() in ("1", "true", "yes"):
        return _load_mix_pcr_csv()
    store = _load_mix_pcr_csv()
    missing = [d for d in trading_dates if d not in store]
    if not missing:
        return store
    # Сегодняшняя сессия может отсутствовать в history — берём live.
    last_date = trading_dates[-1] if trading_dates else ""
    todo = (
        []
        if MIX_PCR_BACKFILL_PER_BUILD <= 0
        else missing[-MIX_PCR_BACKFILL_PER_BUILD:]
    )
    for d in todo:
        if d == last_date:
            put_v, call_v = fetch_mix_option_volumes_live()
        else:
            put_v, call_v = fetch_mix_option_volumes_on_date(d)
        if put_v + call_v > 0:
            store[d] = (put_v, call_v)
    if store:
        _write_mix_pcr_csv(store)
    return store


def _candle_pcr_raw_series(rows: list[dict[str, Any]]) -> dict[str, float]:
    """Дневной «сырой» PCR-прокси по свечам IMOEX (для доначисления истории)."""
    out: dict[str, float] = {}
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
        if len(q_c) > 1:
            sum_c -= q_c.pop(0)
            sum_p -= q_p.pop(0)
        if sum_c > 0:
            out[row["date"]] = sum_p / sum_c
        elif sum_p > 0:
            out[row["date"]] = 2.0
        else:
            out[row["date"]] = 1.0
    return out


def build_mix_options_pcr_pack() -> dict[str, Any]:
    """PCR(10): объём Put/Call опционов MIX (ROPD) + накопление в CSV; прокси IMOEX для старых дней."""
    rows = _load_imoex_ohlc()
    if len(rows) < PCR_WIN + 5:
        return {"ok": False, "note": "мало истории IMOEX", "history": []}
    rows = rows[-LOOKBACK_DAYS:]
    dates = [r["date"] for r in rows]
    vols = _refresh_mix_pcr_store(dates)
    last_date = dates[-1]
    live_put, live_call = fetch_mix_option_volumes_live()
    if live_put + live_call > 0:
        vols[last_date] = (live_put, live_call)
        _write_mix_pcr_csv(vols)

    proxy_raw = _candle_pcr_raw_series(rows)
    mix_day_count = 0
    daily: list[dict[str, Any]] = []
    raw_series: list[float | None] = []
    for row in rows:
        d = row["date"]
        put_v, call_v = vols.get(d, (0, 0))
        src_row = "mix_options"
        if call_v > 0:
            raw = put_v / call_v
            mix_day_count += 1
        elif put_v > 0:
            raw = 2.0
            mix_day_count += 1
        else:
            raw = proxy_raw.get(d)
            src_row = "imoex_candle_proxy"
        raw_series.append(raw)
        daily.append(
            {
                "date": d,
                "imoex": row["close"],
                "put_vol": put_v,
                "call_vol": call_v,
                "pcr_raw": raw,
                "row_source": src_row,
            }
        )

    win_q: list[float | None] = []
    buf: list[float] = []
    for raw in raw_series:
        if raw is not None and raw == raw:
            buf.append(float(raw))
        if len(buf) > PCR_WIN:
            buf.pop(0)
        if len(buf) >= PCR_WIN:
            win_q.append(sum(buf) / len(buf))
        else:
            win_q.append(None)

    hist: list[dict[str, Any]] = []
    for i, row in enumerate(daily):
        pcr = win_q[i]
        if pcr is None:
            continue
        hist.append(
            {
                "date": row["date"],
                "imoex": row["imoex"],
                "pcr": pcr,
                "pcr_raw": row["pcr_raw"],
                "put_vol": row["put_vol"],
                "call_vol": row["call_vol"],
                "source": row["row_source"],
            }
        )

    if len(hist) < 15:
        return {"ok": False, "note": "не хватает точек PCR(10)", "history": []}

    mix_in_hist = sum(
        1
        for h in hist
        if h.get("source") == "mix_options" and (h.get("put_vol") or 0) + (h.get("call_vol") or 0) > 0
    )
    pack_source = "mix_options" if mix_in_hist >= 1 else "imoex_candle_proxy"
    pcr = hist[-1].get("pcr")
    zone = "neutral"
    if pcr is not None:
        if pcr > PCR_HI:
            zone = "put_heavy"
        elif pcr < PCR_LO:
            zone = "call_heavy"
    note = (
        f"PCR({PCR_WIN}) по опционам MIX (Put/Call объём ROPD), SMA {PCR_WIN} дн. "
        f"Дней с живыми MIX-объёмами: {mix_in_hist} (накопление в {MIX_PCR_CSV.name})."
    )
    if mix_in_hist < PCR_WIN:
        note += " Для старых дат без MIX в CSV — временно прокси по свечам IMOEX."
    return {
        "ok": True,
        "as_of": hist[-1]["date"],
        "zone": zone,
        "pcr_lo": PCR_LO,
        "pcr_hi": PCR_HI,
        "win": PCR_WIN,
        "source": pack_source,
        "mix_days": mix_in_hist,
        "note": note,
        "history": hist,
    }


def build_imoex_candle_pcr_pack() -> dict[str, Any]:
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
        "source": "imoex_candle_proxy",
        "note": f"PCR({PCR_WIN}) прокси по свечам IMOEX: Put=объём дней вниз, Call=объём дней вверх. Не биржевой OI опционов.",
        "history": hist,
    }


def build_imoex_pcr_pack() -> dict[str, Any]:
    """Сначала опционы MIX (ROPD), иначе прокси по свечам IMOEX."""
    if os.environ.get("SKIP_MIX_PCR", "").strip() not in ("1", "true", "yes"):
        mix = build_mix_options_pcr_pack()
        if mix.get("ok"):
            return mix
    return build_imoex_candle_pcr_pack()