"""Ежемесячный конвейер выпуска Альманаха: NSI, RAI, табло плана, Было/Стало, таблицы A/B/C."""

from __future__ import annotations

import csv
import json
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
CLEAN = ROOT / "data" / "clean"
DERIVED = ROOT / "data" / "derived"
RADAR_EVENTS = ROOT / "data" / "radar_events.csv"
SEASONALITY = DERIVED / "seasonality.csv"
ISSUE1_DATE = "2026-11-20"
ZIGZAG_FROM = "2026-11-01"
RATE_STEP0 = 13.5

# Ликвидное ядро для лидеров/аутсайдеров альманаха (без мусорных тикеров).
LIQUID_EQUITY = (
    "SBER", "SBERP", "GAZP", "LKOH", "ROSN", "NVTK", "GMKN", "PLZL", "YDEX", "T",
    "TATN", "TATNP", "SURG", "SNGSP", "CHMF", "NLMK", "MAGN", "ALRS", "MOEX", "VTBR",
    "MGNT", "MTSS", "FIVE", "IRAO", "OZON", "PHOR", "RUAL", "HEAD", "PIKK", "AFLT",
)

STAGE_RULES = {
    "STOP": {
        "id": "STOP",
        "title": "СТОП-КРАН",
        "ofz_pct": 100,
        "equity_pct": 0,
        "rule": "Все еженедельные взносы и купоны — только в ОФЗ; докупку акций остановить до сброса стоп-крана.",
        "focus": ["ОФЗ 26238", "ОФЗ 26207", "ОФЗ 26212"],
    },
    0: {
        "id": "0",
        "title": "Ступень 0",
        "ofz_pct": 90,
        "equity_pct": 10,
        "rule": "База 90/10: 90% взносов и купонов → ОФЗ, до 10% → акции (защитное ядро Главы 7).",
        "focus": ["PLZL", "MOEX", "ASTR"],
    },
    1: {
        "id": "1",
        "title": "Ступень 1",
        "ofz_pct": 70,
        "equity_pct": 30,
        "rule": "70% → ОФЗ, 30% → акции 1-го эшелона (после монетарного разворота и RAI < 1).",
        "focus": ["SBER", "T", "VTBR", "IRAO", "FEES"],
    },
    2: {
        "id": "2",
        "title": "Ступень 2",
        "ofz_pct": 50,
        "equity_pct": 50,
        "rule": "50/50 взносов: ОФЗ и акции; купоны — поровну или с лёгким перекосом в акции при NSI ≥ 0.",
        "focus": ["ROSN", "LKOH", "TATN", "SNGS"],
    },
    3: {
        "id": "3",
        "title": "Ступень 3",
        "ofz_pct": 30,
        "equity_pct": 70,
        "rule": "Цель 30/70: 30% взносов/купонов → ОФЗ, 70% → акции (широкий риск-он при ставке ≤ 9.5% и RAI < 1).",
        "focus": ["SBER", "YDEX", "T", "OZON", "HEAD", "PIKK"],
    },
}

NSI_TOOLTIP = (
    "Шкала балла события: −2 сильный шок, −1 негатив, 0 нейтрально, "
    "+1 позитив, +2 сильный позитив. "
    "NSI месяца — сумма баллов событий radar_events.csv за календарный месяц. "
    "Балл: позитив+жар5 → +2; позитив+жар3–4 → +1; нейтрально или жар1–2 → 0; "
    "негатив+жар3–4 → −1; негатив+жар5 → −2. "
    "Покупки акций по плану — при NSI ≥ 0."
)


def _num(value: Any) -> float | None:
    if value in (None, ""):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _read_csv(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        return []
    try:
        with path.open(encoding="utf-8", newline="") as fh:
            return list(csv.DictReader(fh))
    except Exception:
        return []


def radar_nsi_score(tone: Any, heat: Any) -> int:
    """Шкала журнала: −2…+2 по тональности и жару события."""
    t = _num(tone)
    h = _num(heat)
    if t is None or h is None:
        return 0
    heat_i = int(round(h))
    if heat_i <= 2:
        return 0
    if t == 0:
        return 0
    if t > 0:
        return 2 if heat_i >= 5 else 1
    return -2 if heat_i >= 5 else -1


def load_radar_events(path: Path = RADAR_EVENTS) -> list[dict]:
    rows = []
    for row in _read_csv(path):
        stamp = (row.get("date") or "").strip()
        if not stamp:
            continue
        tone = _num(row.get("tone"))
        heat = _num(row.get("heat"))
        score = radar_nsi_score(tone, heat)
        rows.append(
            {
                "date": stamp,
                "month": stamp[:7],
                "time_msk": row.get("time_msk") or "",
                "ticker": row.get("ticker") or "",
                "heat": heat,
                "tone": tone,
                "nsi_score": score,
                "category": row.get("category") or "",
                "short_label": row.get("short_label") or "",
                "thesis": row.get("thesis") or "",
                "source_channel": row.get("source_channel") or "",
            }
        )
    rows.sort(key=lambda item: (item["date"], item.get("time_msk") or ""))
    return rows


def nsi_monthly_from_radar(events: list[dict] | None = None) -> list[dict]:
    events = events if events is not None else load_radar_events()
    by_month: dict[str, list[dict]] = defaultdict(list)
    for event in events:
        by_month[event["month"]].append(event)
    months = sorted(by_month)
    rows = []
    running = 0.0
    for month in months:
        score = sum(float(e["nsi_score"]) for e in by_month[month])
        running += score
        rows.append(
            {
                "month": month,
                "nsi": score,
                "nsi_cum": running,
                "n_events": len(by_month[month]),
            }
        )
    return rows


def current_month_nsi(events: list[dict] | None = None, as_of: str | None = None) -> dict:
    events = events if events is not None else load_radar_events()
    as_of = as_of or (events[-1]["date"] if events else date.today().isoformat())
    month = as_of[:7]
    month_events = [e for e in events if e["month"] == month]
    score = sum(float(e["nsi_score"]) for e in month_events)
    return {
        "month": month,
        "as_of": as_of,
        "nsi": score,
        "n_events": len(month_events),
        "ok": score >= 0,
        "tooltip": NSI_TOOLTIP,
        "label": f"NSI {month} · {score:+.0f}",
    }


def _imoex_closes(series: dict[str, dict[str, float]] | None, bars: dict | None) -> dict[str, float]:
    out: dict[str, float] = {}
    if series and series.get("IMOEX"):
        out.update(series["IMOEX"])
    if bars and bars.get("IMOEX"):
        for bar in bars["IMOEX"]:
            stamp = bar.get("time") or bar.get("date")
            close = _num(bar.get("close"))
            if stamp and close is not None:
                out[str(stamp)] = close
    # indices_daily fallback
    for row in _read_csv(CLEAN / "indices_daily.csv"):
        if (row.get("index") or "") != "IMOEX":
            continue
        stamp = row.get("date") or ""
        close = _num(row.get("close"))
        if stamp and close is not None:
            out[stamp] = close
    return out


def _month_end_close(closes: dict[str, float], month: str) -> float | None:
    days = sorted(d for d in closes if d.startswith(month))
    if not days:
        return None
    return closes[days[-1]]


def _month_return_pct(closes: dict[str, float], month: str) -> float | None:
    days = sorted(d for d in closes if d.startswith(month))
    if len(days) < 2:
        # vs last close before month
        before = sorted(d for d in closes if d < f"{month}-01")
        if not before or not days:
            return None
        base, last = closes[before[-1]], closes[days[-1]]
    else:
        # first session of month vs last — use prior close if available
        before = sorted(d for d in closes if d < days[0])
        base = closes[before[-1]] if before else closes[days[0]]
        last = closes[days[-1]]
    if not base:
        return None
    return (last / base - 1.0) * 100.0


def seasonality_norm(month: str) -> float | None:
    """Историческая норма IMOEX для календарного месяца (сезонность 2021–2026)."""
    rows = _read_csv(SEASONALITY)
    imoex = next((r for r in rows if (r.get("asset") or "") == "IMOEX"), None)
    if not imoex:
        return None
    try:
        m = int(month.split("-")[1])
    except (IndexError, ValueError):
        return None
    key = f"m{m:02d}"
    # предпочтительно среднее без 2022
    ex = _num(imoex.get(f"avg_ex2022_{key}"))
    if ex is not None:
        return ex
    return _num(imoex.get(key))


def build_table_a(events: list[dict] | None, series, bars) -> list[dict]:
    nsi_rows = nsi_monthly_from_radar(events)
    closes = _imoex_closes(series, bars)
    out = []
    for row in nsi_rows:
        month = row["month"]
        if month < "2026-11":
            continue
        imoex_close = _month_end_close(closes, month)
        imoex_ret = _month_return_pct(closes, month)
        norm = seasonality_norm(month)
        out.append(
            {
                **row,
                "imoex_close": imoex_close,
                "imoex_ret_pct": imoex_ret,
                "season_norm_pct": norm,
                "vs_season": None
                if imoex_ret is None or norm is None
                else imoex_ret - norm,
            }
        )
    return out


def _zigzag_from_closes(closes: dict[str, float], threshold_pct: float = 5.0) -> list[dict]:
    try:
        from scripts.formulas import zigzag_episodes
    except Exception:
        from formulas import zigzag_episodes  # type: ignore

    dates = sorted(closes)
    if len(dates) < 5:
        return []
    prices = [closes[d] for d in dates]
    # formulas expects date-like; ISO strings work via _as_iso
    episodes = zigzag_episodes(dates, prices, threshold_pct=threshold_pct)
    out = []
    for ep in episodes:
        peak = ep.get("peak_date") or ""
        trough = ep.get("trough_date") or ""
        recovered = ep.get("recovered_date") or ""
        # Эпизоды, пересекающие окно журнала с ноября 2026.
        if max(peak, trough, recovered) < ZIGZAG_FROM:
            continue
        if trough and trough < ZIGZAG_FROM and (not recovered or recovered < ZIGZAG_FROM) and peak < ZIGZAG_FROM:
            continue
        out.append(
            {
                "peak_date": peak,
                "trough_date": trough or None,
                "recovered_date": recovered or None,
                "peak_pts": ep.get("peak_pts"),
                "trough_pts": ep.get("trough_pts"),
                "depth_pct": ep.get("depth_pct"),
                "rebound_pct": ep.get("rebound_pct"),
                "fall_days": ep.get("fall_days"),
                "rec_days": ep.get("rec_days"),
                "asym": ep.get("asym"),
                "status": "завершён" if ep.get("completed") == "да" else "идёт",
            }
        )
    return out


def _rolling_rai_126(closes: dict[str, float], window: int = 126) -> dict:
    try:
        from scripts.formulas import zigzag_episodes, rolling_rai
    except Exception:
        from formulas import zigzag_episodes, rolling_rai  # type: ignore

    dates = sorted(closes)
    if len(dates) < window + 5:
        return {"rai": None, "as_of": dates[-1] if dates else None, "window": window}
    prices = [closes[d] for d in dates]
    episodes = zigzag_episodes(dates, prices, threshold_pct=5.0)
    values = rolling_rai(len(dates), episodes, window=window)
    rai = None
    as_of = None
    for i in range(len(values) - 1, -1, -1):
        if values[i] is not None:
            rai = values[i]
            as_of = dates[i]
            break
    return {"rai": rai, "as_of": as_of, "window": window}


def _monthly_rai_series(closes: dict[str, float]) -> list[float | None]:
    """Месячные RAI (последнее доступное значение rolling 126d в месяце) для стрика."""
    roll = []
    try:
        from scripts.formulas import zigzag_episodes, rolling_rai
    except Exception:
        from formulas import zigzag_episodes, rolling_rai  # type: ignore

    dates = sorted(closes)
    if len(dates) < 130:
        # fallback file
        rows = _read_csv(DERIVED / "rai_monthly.csv")
        out = []
        for row in rows:
            out.append(_num(row.get("IMOEX")))
        return out
    prices = [closes[d] for d in dates]
    episodes = zigzag_episodes(dates, prices, threshold_pct=5.0)
    daily = rolling_rai(len(dates), episodes, window=126)
    by_month: dict[str, float] = {}
    for stamp, value in zip(dates, daily):
        if value is None:
            continue
        by_month[stamp[:7]] = value
    return [by_month[m] for m in sorted(by_month)]


def _key_rate() -> dict:
    daily = _read_csv(CLEAN / "key_rate_daily.csv") if (CLEAN / "key_rate_daily.csv").exists() else []
    events = _read_csv(CLEAN / "key_rate_events.csv")
    rate = None
    trend = "flat"
    as_of = None
    if daily:
        # optional daily file
        last = daily[-1]
        rate = _num(last.get("rate") or last.get("key_rate"))
        as_of = last.get("date")
        if len(daily) >= 2:
            prev = _num(daily[-2].get("rate") or daily[-2].get("key_rate"))
            if rate is not None and prev is not None:
                trend = "up" if rate > prev else ("down" if rate < prev else "flat")
    if rate is None and events:
        last = events[-1]
        rate = _num(last.get("rate_new"))
        as_of = last.get("date")
        decision = (last.get("decision") or "").lower()
        trend = "up" if decision == "hike" else ("down" if decision == "cut" else "flat")
    return {"rate": rate, "trend": trend, "as_of": as_of, "ok": rate is not None and rate <= RATE_STEP0 and trend != "up"}


def _ofz10(series, kpi: dict | None) -> dict:
    y10 = None
    as_of = None
    curve_path = CLEAN / "ofz_curve_daily.csv"
    rows = _read_csv(curve_path)
    if rows:
        last = rows[-1]
        y10 = _num(last.get("t_10y") or last.get("y10"))
        as_of = last.get("date")
    if y10 is None and kpi:
        ofz = kpi.get("ofz10") or {}
        y10 = _num(ofz.get("value"))
        as_of = ofz.get("date")
    return {"ytm": y10, "as_of": as_of}


def build_plan_board(series, bars, kpi: dict | None, events: list[dict] | None) -> dict:
    try:
        from scripts.formulas import instant_step, stop_cap, rai_streak_above
    except Exception:
        from formulas import instant_step, stop_cap, rai_streak_above  # type: ignore

    events = events if events is not None else load_radar_events()
    closes = _imoex_closes(series, bars)
    rate_pack = _key_rate()
    ofz10 = _ofz10(series, kpi)
    rai_pack = _rolling_rai_126(closes)
    monthly = _monthly_rai_series(closes)
    streak = rai_streak_above(monthly, 1.0) if monthly else 0
    stop = stop_cap(rate_pack.get("trend") or "flat", monthly, months_limit=2)
    nsi = current_month_nsi(events)
    rai = rai_pack.get("rai")
    c1 = bool(rate_pack.get("ok"))
    c2 = rai is not None and rai < 1.0
    c3 = bool(nsi.get("ok"))
    step = instant_step(rate_pack.get("rate"), rate_pack.get("trend") or "flat", rai)
    if stop.get("active"):
        stage = STAGE_RULES["STOP"]
        step_out = "STOP"
    elif step is None:
        stage = STAGE_RULES[0]
        step_out = 0
    else:
        stage = STAGE_RULES.get(int(step), STAGE_RULES[0])
        step_out = int(step)
    warn_stop = streak > 2
    return {
        "as_of": nsi.get("as_of"),
        "conditions": {
            "c1_monetary": {
                "ok": c1,
                "key_rate": rate_pack.get("rate"),
                "key_rate_trend": rate_pack.get("trend"),
                "key_rate_as_of": rate_pack.get("as_of"),
                "threshold": RATE_STEP0,
                "ofz10_ytm": ofz10.get("ytm"),
                "ofz10_as_of": ofz10.get("as_of"),
                "label": "Монетарный разворот",
            },
            "c2_rai": {
                "ok": c2,
                "rai": rai,
                "rai_as_of": rai_pack.get("as_of"),
                "window": 126,
                "months_above_1": streak,
                "stop_warn": warn_stop,
                "label": "Скорость рынка RAI",
            },
            "c3_nsi": {
                "ok": c3,
                "nsi": nsi.get("nsi"),
                "month": nsi.get("month"),
                "label": "Новостной фон NSI",
            },
        },
        "stop_cap": {
            "active": bool(stop.get("active")),
            "reason": stop.get("reason"),
            "months_to_trigger": stop.get("months_to_trigger"),
            "streak": streak,
        },
        "step": step_out,
        "stage": stage,
        "soft_all_ok": c1 and c2 and c3 and not stop.get("active"),
    }


def _merge_closes(series, bars, code: str) -> dict[str, float]:
    """Свежайшие закрытия: bars перекрывают series (металлы/FX/нефть живут в candles_extra)."""
    out: dict[str, float] = {}
    if series and series.get(code):
        out.update(series[code])
    # candles_extra direct
    for row in _read_csv(CLEAN / "candles_extra_daily.csv"):
        if (row.get("ticker") or "") != code:
            continue
        stamp = row.get("date") or ""
        close = _num(row.get("close"))
        if stamp and close is not None:
            out[stamp] = close
    if bars and bars.get(code):
        for bar in bars[code]:
            stamp = bar.get("time") or bar.get("date")
            close = _num(bar.get("close"))
            if stamp and close is not None:
                out[str(stamp)] = close
    return out


def _session_calendar(bars: dict | None, series: dict | None = None) -> list[str]:
    """Торговый календарь по IMOEX (fallback — SBER)."""
    closes = _imoex_closes(series, bars)
    if closes:
        return sorted(closes)
    for ticker in ("SBER", "GAZP", "LKOH"):
        own = (bars or {}).get(ticker) or []
        dates = [str(b.get("time") or b.get("date") or "") for b in own if b.get("time") or b.get("date")]
        if dates:
            return sorted(set(dates))
    return []


def _asof_session(bars: dict | None, series: dict | None = None) -> str | None:
    cal = _session_calendar(bars, series)
    return cal[-1] if cal else None


def is_actively_traded(
    bars: dict | None,
    ticker: str,
    *,
    asof: str | None = None,
    max_lag_sessions: int = 3,
    series: dict | None = None,
) -> bool:
    """Свежие торги: последняя сессия с volume>0 не старше max_lag_sessions от даты среза."""
    own = list((bars or {}).get(ticker) or [])
    if not own:
        return False
    traded = []
    for bar in own:
        stamp = str(bar.get("time") or bar.get("date") or "")
        if not stamp:
            continue
        vol = _num(bar.get("volume"))
        if vol is None or vol <= 0:
            continue
        traded.append(stamp)
    if not traded:
        return False
    last_trade = traded[-1]
    asof = asof or _asof_session(bars, series) or last_trade
    cal = _session_calendar(bars, series)
    if not cal:
        return last_trade >= asof
    # Индекс asof в календаре; бумага ок, если last_trade среди последних max_lag_sessions сессий.
    if asof not in cal:
        # ближайшая сессия ≤ asof
        earlier = [d for d in cal if d <= asof]
        if not earlier:
            return False
        asof = earlier[-1]
    asof_i = cal.index(asof)
    window = set(cal[max(0, asof_i - (max_lag_sessions - 1)) : asof_i + 1])
    return last_trade in window


def _pair_for_mode(closes: dict[str, float], mode: str) -> tuple[str | None, float | None, str | None, float | None]:
    dates = sorted(closes)
    if not dates:
        return None, None, None, None
    now_d, now_v = dates[-1], closes[dates[-1]]
    if mode == "sessions20":
        prev_i = max(0, len(dates) - 1 - 20)
        was_d, was_v = dates[prev_i], closes[dates[prev_i]]
    elif mode == "mtd":
        ym = now_d[:7]
        month_days = [d for d in dates if d.startswith(ym)]
        if not month_days:
            was_d, was_v = dates[0], closes[dates[0]]
        else:
            first = month_days[0]
            idx = dates.index(first)
            was_d = dates[idx - 1] if idx > 0 else first
            was_v = closes[was_d]
    else:  # since_issue
        was_d = max((d for d in dates if d <= ISSUE1_DATE), default=dates[0])
        was_v = closes[was_d]
    return was_d, was_v, now_d, now_v


def _signal_from_pct(pct: float | None, *, up_good: bool = True) -> str:
    if pct is None:
        return "нет данных"
    if abs(pct) < 1.0:
        return "без существенных изменений"
    rising = pct > 0
    if rising == up_good:
        return "бычий импульс" if rising else "защитный спад давления"
    return "давление продавцов" if rising else "осторожный отскок"


def build_compare_windows(series, bars, kpi: dict | None, stovall: dict | None, sr_moex: dict | None) -> dict:
    modes = ("since_issue", "mtd", "sessions20")
    mode_labels = {
        "since_issue": f"С прошлого выпуска ({ISSUE1_DATE}) → Сегодня",
        "mtd": "Текущий календарный месяц (MTD)",
        "sessions20": "За 20 торговых сессий",
    }
    assets = (
        ("IMOEX", "Индекс IMOEX", True),
        ("RGBI", "Индекс RGBI (ОФЗ)", True),
        ("RVI", "Индекс страха RVI", False),
        ("GLDRUBF", "Золото GLDRUBF", True),
        ("SLVRUBF", "Серебро SLVRUBF", True),
        ("CNYRUBF", "Юань CNYRUBF", False),
        ("USDRUBF", "Доллар USDRUBF", False),
        ("BR", "Нефть BR", True),
    )
    windows = {}
    for mode in modes:
        rows: list[dict] = []

        def add_row(metric: str, was_d, was_v, now_d, now_v, *, digits=2, up_good=True, unit="", signal=None, ticker=None):
            delta = None if was_v is None or now_v is None else now_v - was_v
            pct = None if was_v in (None, 0) or now_v is None else (now_v / was_v - 1.0) * 100.0
            rows.append(
                {
                    "metric": metric,
                    "ticker": ticker or "",
                    "was": None if was_v is None else f"{was_v:.{digits}f}{unit}",
                    "was_date": was_d or "",
                    "now": None if now_v is None else f"{now_v:.{digits}f}{unit}",
                    "now_date": now_d or "",
                    "delta": None if delta is None else f"{delta:+.{digits}f}{unit}",
                    "delta_pct": pct,
                    "signal": signal if signal is not None else _signal_from_pct(pct, up_good=up_good),
                }
            )

        for code, title, up_good in assets:
            closes = _merge_closes(series, bars, code)
            add_row(title, *_pair_for_mode(closes, mode), up_good=up_good, ticker=code)

        # КБД 10Y
        curve_hist: dict[str, float] = {}
        spread_hist: dict[str, float] = {}
        for row in _read_csv(CLEAN / "ofz_curve_daily.csv"):
            stamp = row.get("date") or ""
            y10 = _num(row.get("t_10y") or row.get("y10"))
            y2 = _num(row.get("t_2y") or row.get("y2"))
            if stamp and y10 is not None:
                curve_hist[stamp] = y10
            if stamp and y10 is not None and y2 is not None:
                spread_hist[stamp] = y10 - y2
        if curve_hist:
            add_row("КБД 10Y, %", *_pair_for_mode(curve_hist, mode), digits=3, up_good=False, unit="%")
        elif kpi:
            y10 = _num((kpi.get("ofz10") or {}).get("value"))
            d = (kpi.get("ofz10") or {}).get("date")
            add_row("КБД 10Y, %", d, y10, d, y10, digits=3, up_good=False, unit="%")
        if spread_hist:
            add_row("Спред 10−2, п.п.", *_pair_for_mode(spread_hist, mode), digits=3, up_good=True, unit=" п.п.")

        # Лидеры/аутсайдеры — ликвидное ядро + только свежие торги (не приостановленные).
        asof = _asof_session(bars, series)
        active = [
            t for t in LIQUID_EQUITY
            if is_actively_traded(bars, t, asof=asof, max_lag_sessions=3, series=series)
        ]
        moves = []
        for ticker in active:
            closes = _merge_closes(series, bars, ticker)
            was_d, was_v, now_d, now_v = _pair_for_mode(closes, mode)
            if was_v in (None, 0) or now_v is None:
                continue
            # Исключить «плоские» приостановки с нулевым изменением в окне.
            if now_d and was_d and now_d == was_d:
                continue
            pct = (now_v / was_v - 1.0) * 100.0
            moves.append((ticker, was_d, was_v, now_d, now_v, pct))
        moves.sort(key=lambda item: item[5], reverse=True)
        pool_n = len(active)
        for ticker, was_d, was_v, now_d, now_v, pct in moves[:3]:
            add_row(
                f"Лидер роста · {ticker}",
                was_d,
                was_v,
                now_d,
                now_v,
                ticker=ticker,
                signal=f"топ роста · активные {pool_n}",
            )
            rows[-1]["delta_pct"] = pct
        for ticker, was_d, was_v, now_d, now_v, pct in moves[-3:]:
            add_row(
                f"Лидер падения · {ticker}",
                was_d,
                was_v,
                now_d,
                now_v,
                ticker=ticker,
                signal=f"топ падения · активные {pool_n}",
            )
            rows[-1]["delta_pct"] = pct

        st_phase = ((stovall or {}).get("cycle") or {}).get("phase")
        sr_phase = ((sr_moex or {}).get("cycle") or {}).get("phase")
        rows.append(
            {
                "metric": "Фаза Стовалл (legacy)",
                "ticker": "",
                "was": "—",
                "was_date": "",
                "now": st_phase or "нет",
                "now_date": ((stovall or {}).get("cycle") or {}).get("asof") or "",
                "delta": "",
                "delta_pct": None,
                "signal": ((stovall or {}).get("cycle") or {}).get("delta_dir") or "",
            }
        )
        rows.append(
            {
                "metric": "Фаза SR MOEX v1.0",
                "ticker": "",
                "was": "—",
                "was_date": "",
                "now": sr_phase or "нет",
                "now_date": ((sr_moex or {}).get("cycle") or {}).get("asof") or "",
                "delta": "",
                "delta_pct": None,
                "signal": ((sr_moex or {}).get("cycle") or {}).get("recommendation") or "",
            }
        )
        windows[mode] = {
            "label": mode_labels[mode],
            "rows": rows,
        }
    return {
        "issue1_date": ISSUE1_DATE,
        "default_mode": "since_issue",
        "modes": windows,
        "asof": datetime.now().strftime("%Y-%m-%d %H:%M"),
    }


def build_table_c_bonds(bonds_rows: list[dict] | None = None) -> list[dict]:
    rows = bonds_rows
    if rows is None:
        path = ROOT / "data" / "bonds_tuesday_latest.csv"
        raw = _read_csv(path)
        rows = []
        for row in raw:
            rows.append(
                {
                    "secid": row.get("secid") or "",
                    "shortname": row.get("shortname") or "",
                    "bucket": row.get("bucket") or "",
                    "ytm": _num(row.get("ytm")),
                    "g_spread_bp": _num(row.get("g_spread_bp")),
                    "duration_years": _num(row.get("duration_years")),
                    "status": row.get("status") or "",
                }
            )
    scored = [r for r in rows if r.get("ytm") is not None]
    scored.sort(key=lambda r: (-(r.get("ytm") or 0), -(r.get("g_spread_bp") or 0)))
    return scored[:5]


def build_table_c_divs(stock_div: dict | None = None) -> list[dict]:
    items = {}
    if stock_div and isinstance(stock_div.get("items"), dict):
        items = stock_div["items"]
    else:
        path = DERIVED / "stock_radar_div.json"
        if path.exists():
            try:
                payload = json.loads(path.read_text(encoding="utf-8"))
                items = payload.get("items") or {}
            except Exception:
                items = {}
    rows = []
    for ticker, row in items.items():
        if ticker not in LIQUID_EQUITY and ticker not in {
            "LKOH", "SBER", "GAZP", "NVTK", "GMKN", "MTSS", "CHMF", "NLMK", "MAGN", "TATN",
        }:
            # всё равно берём хорошую доходность, но предпочитаем ликвидных
            pass
        yld = _num((row or {}).get("div_yield_pct"))
        if yld is None:
            continue
        rows.append(
            {
                "ticker": ticker,
                "div_yield_pct": yld,
                "forecast_dps_rub": _num((row or {}).get("forecast_dps_rub")),
                "price": _num((row or {}).get("price")),
                "source": (row or {}).get("source") or "",
                "note": (row or {}).get("note") or "",
            }
        )
    rows.sort(key=lambda r: -(r.get("div_yield_pct") or 0))
    # предпочесть ликвидных при равной доходности — уже отсортировано; отфильтруем топ с приоритетом liquid
    liquid_first = [r for r in rows if r["ticker"] in LIQUID_EQUITY]
    rest = [r for r in rows if r["ticker"] not in LIQUID_EQUITY]
    return (liquid_first + rest)[:5]


def top_month_news(events: list[dict], limit: int = 8) -> list[dict]:
    if not events:
        return []
    month = events[-1]["month"]
    month_events = [e for e in events if e["month"] == month]
    month_events.sort(key=lambda e: (-abs(e.get("nsi_score") or 0), -(e.get("heat") or 0)))
    return month_events[:limit]


def build_almanac_issue(
    series: dict | None = None,
    bars: dict | None = None,
    kpi: dict | None = None,
    stovall: dict | None = None,
    sr_moex: dict | None = None,
    bonds: list | None = None,
    stock_div: dict | None = None,
) -> dict:
    """Полный пакет для вкладки 6 и бейджей NSI. Soft-fail: никогда не роняет сборку."""
    try:
        events = load_radar_events()
        nsi = current_month_nsi(events)
        nsi_history = nsi_monthly_from_radar(events)
        plan = build_plan_board(series, bars, kpi, events)
        compare = build_compare_windows(series, bars, kpi, stovall, sr_moex)
        table_a = build_table_a(events, series, bars)
        closes = _imoex_closes(series, bars)
        table_b = _zigzag_from_closes(closes)
        table_c = {
            "bonds": build_table_c_bonds(bonds),
            "dividends": build_table_c_divs(stock_div),
        }
        return {
            "ok": True,
            "issue1_date": ISSUE1_DATE,
            "nsi": nsi,
            "nsi_history": nsi_history,
            "nsi_tooltip": NSI_TOOLTIP,
            "plan": plan,
            "compare": compare,
            "table_a": table_a,
            "table_b": table_b,
            "table_c": table_c,
            "month_news": top_month_news(events),
            "error": None,
        }
    except Exception as exc:  # noqa: BLE001 — soft-fail для дашборда
        return {
            "ok": False,
            "issue1_date": ISSUE1_DATE,
            "nsi": {"month": "", "nsi": None, "ok": False, "label": "NSI н/д", "tooltip": NSI_TOOLTIP},
            "nsi_history": [],
            "nsi_tooltip": NSI_TOOLTIP,
            "plan": {},
            "compare": {"default_mode": "since_issue", "modes": {}, "issue1_date": ISSUE1_DATE},
            "table_a": [],
            "table_b": [],
            "table_c": {"bonds": [], "dividends": []},
            "month_news": [],
            "error": str(exc),
        }
