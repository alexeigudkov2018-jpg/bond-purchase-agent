"""Адаптация логики Мартина Цвейга под РФ (МОЕХ + ЦБ).

Блоки:
  1) Breadth Thrust — EMA10 доли advances/(adv+dec) по акциям терминала.
     Основной сигнал калиброван под МОЕХ: 0.40 → 0.65 за ≤10 сессий (+ cooldown).
     Классика Zweig 0.40 → 0.615 остаётся на графике как ориентир.
  2) Monetary / «не спорь с ЦБ» — ключевая ставка + тренд ОФЗ (RGBITR)
     + стресс USD/RUB как прокси денежно-финансовых условий.
  3) Tape — IMOEX vs SMA200 / ROC.

Это адаптация логики, не оригинал Super Model Zweig (нет US Fed/M2/installment debt).
"""
from __future__ import annotations

import csv
import json
import math
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
CLEAN = ROOT / "data" / "clean"
DERIVED = ROOT / "data" / "derived"

EMA_LEN = 10
# Классика Zweig (ориентир на графике)
THRUST_CLASSIC_FROM = 0.40
THRUST_CLASSIC_TO = 0.615
# Калибровка МОЕХ по forward IMOEX (~+2% /20д, ~+7% /60д на истории 2021–2026)
THRUST_FROM = 0.40
THRUST_TO = 0.65
THRUST_WINDOW = 10
THRUST_COOLDOWN = 15  # сессий между BT, чтобы не плодить кластеры
LOOKBACK = 400
SMA_TAPE = 200
ROC_TAPE = 37

# Пороги «смягчение / ужесточение» для денежного блока (адаптация).
RATE_EASE_6M = -0.5  # ставка снизилась ≥0.5 п.п. за ~6м
RATE_TIGHT_6M = 0.5
BOND_ROC_BULL = 0.5  # RGBITR чуть в плюсе за 60д — уже «крепнут»
BOND_ROC_BEAR = -1.0
USD_ROC_STRESS = 3.0  # USD/RUB +3% / 60д → стресс
USD_ROC_EASE = -1.5  # чуть мягче порог «спокойной» валюты

READING_RULES = (
    "Идея Цвейга в трёх вопросах: (1) много ли акций растёт вместе? "
    "(2) ЦБ смягчает или ужесточает? (3) индекс в тренде вверх или вниз?",
    f"Ширина (вопрос 1): редкий «рывок» — когда доля растущих за ≤{THRUST_WINDOW} дней "
    f"взлетает с ниже {THRUST_FROM:.0%} до выше {THRUST_TO:.0%}. "
    f"Зелёная линия {THRUST_TO:.0%} — наш порог для МОЕХ; бледная {THRUST_CLASSIC_TO:.1%} — классика Цвейга.",
    "Деньги (вопрос 2): ставка ЦБ вниз и ОФЗ вверх = мягче; ставка вверх и ОФЗ вниз = жёстче. "
    "Резкий рост USD/RUB тоже ухудшает фон для риска.",
    "Лента (вопрос 3): IMOEX над длинной средней и ROC>0 — тренд вверх; "
    "под средней и ROC<0 — не ловить падение.",
    "Итог: действуют, когда два-три блока смотрят в одну сторону. Один зелёный блок — мало. Не ИИР.",
)


def _num(v: Any) -> float | None:
    if v in (None, ""):
        return None
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    if math.isnan(x) or math.isinf(x):
        return None
    return x


def _fmt(v: float | None, d: int = 2) -> str:
    if v is None:
        return "—"
    return f"{v:.{d}f}"


def _escape(text: str) -> str:
    return (
        str(text)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def _equity_universe() -> tuple[str, ...]:
    try:
        from scripts.build_dashboard import EQUITY_UNIVERSE

        return tuple(EQUITY_UNIVERSE)
    except Exception:
        return (
            "SBER",
            "GAZP",
            "LKOH",
            "ROSN",
            "NVTK",
            "GMKN",
            "YDEX",
            "T",
            "VTBR",
            "MOEX",
        )


def load_equity_closes() -> dict[str, dict[str, float]]:
    wanted = set(_equity_universe())
    out: dict[str, dict[str, float]] = {}
    path = CLEAN / "prices_daily.csv"
    if not path.exists():
        return out
    with path.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            t = (row.get("ticker") or "").strip()
            if t not in wanted:
                continue
            d = (row.get("date") or "")[:10]
            c = _num(row.get("close_adj"))
            if c is None:
                c = _num(row.get("close"))
            if not d or c is None or c <= 0:
                continue
            out.setdefault(t, {})[d] = c
    # YNDX → YDEX stitch
    legacy = CLEAN / "yndx_legacy_daily.csv"
    if legacy.exists() and "YDEX" in wanted:
        ydex = out.setdefault("YDEX", {})
        first = min(ydex) if ydex else "9999-99-99"
        with legacy.open(encoding="utf-8", newline="") as handle:
            for row in csv.DictReader(handle):
                d = (row.get("date") or "")[:10]
                if not d or d >= first:
                    continue
                c = _num(row.get("close"))
                if c and c > 0:
                    ydex[d] = c
    return out


def load_index_closes(*names: str) -> dict[str, dict[str, float]]:
    out: dict[str, dict[str, float]] = {n: {} for n in names}
    for path in (CLEAN / "indices_daily.csv", CLEAN / "breadth_indices_daily.csv"):
        if not path.exists():
            continue
        with path.open(encoding="utf-8", newline="") as handle:
            for row in csv.DictReader(handle):
                key = (row.get("index") or "").strip()
                if key not in out:
                    continue
                d = (row.get("date") or "")[:10]
                c = _num(row.get("close"))
                if d and c and c > 0:
                    out[key][d] = c
    return out


def load_key_rate_daily() -> dict[str, float]:
    """Ступенчатый ряд ключевой ставки по датам."""
    try:
        from scripts.build_dashboard import build_key_rate_series

        return dict(build_key_rate_series())
    except Exception:
        pass
    events: list[tuple[str, float]] = []
    ep = CLEAN / "key_rate_events.csv"
    if ep.exists():
        with ep.open(encoding="utf-8", newline="") as handle:
            for row in csv.DictReader(handle):
                d = (row.get("date") or "")[:10]
                r = _num(row.get("rate_new"))
                if d and r is not None:
                    events.append((d, r))
    monthly: list[tuple[str, float]] = []
    mp = CLEAN / "macro_monthly.csv"
    if mp.exists():
        with mp.open(encoding="utf-8", newline="") as handle:
            for row in csv.DictReader(handle):
                month = (row.get("month") or "")[:7]
                r = _num(row.get("key_rate"))
                if month and r is not None:
                    monthly.append((f"{month}-01", r))
    # Prefer events; fill gaps from monthly
    by_date: dict[str, float] = {}
    for d, r in sorted(monthly):
        by_date[d] = r
    for d, r in sorted(events):
        by_date[d] = r
    if not by_date:
        return {}
    # Expand to calendar step using IMOEX dates if available
    return by_date


def expand_step_series(steps: dict[str, float], dates: list[str]) -> list[float | None]:
    if not steps or not dates:
        return [None] * len(dates)
    keys = sorted(steps)
    out: list[float | None] = []
    j = -1
    cur: float | None = None
    for d in dates:
        while j + 1 < len(keys) and keys[j + 1] <= d:
            j += 1
            cur = steps[keys[j]]
        out.append(cur)
    return out


def ema(values: list[float | None], length: int) -> list[float | None]:
    out: list[float | None] = [None] * len(values)
    k = 2.0 / (length + 1.0)
    prev: float | None = None
    for i, v in enumerate(values):
        if v is None:
            out[i] = None
            continue
        if prev is None:
            # seed with SMA of first `length` valid if possible
            buf = [x for x in values[max(0, i - length + 1) : i + 1] if x is not None]
            if len(buf) < length:
                out[i] = None
                continue
            prev = sum(buf) / length
            out[i] = prev
            continue
        prev = v * k + prev * (1.0 - k)
        out[i] = prev
    return out


def sma(values: list[float | None], window: int) -> list[float | None]:
    out: list[float | None] = [None] * len(values)
    buf: list[float] = []
    for i, v in enumerate(values):
        if v is None:
            buf = []
            continue
        buf.append(v)
        if len(buf) > window:
            buf.pop(0)
        if len(buf) == window:
            out[i] = sum(buf) / window
    return out


def roc(values: list[float | None], length: int) -> list[float | None]:
    out: list[float | None] = [None] * len(values)
    for i, v in enumerate(values):
        j = i - length
        if v is None or j < 0 or values[j] in (None, 0):
            continue
        out[i] = (v / values[j] - 1.0) * 100.0  # type: ignore[operator]
    return out


def last_valid(seq: list[float | None] | list[float]) -> float | None:
    for v in reversed(seq):
        if v is not None:
            return float(v)
    return None


def build_breadth_series(
    equity: dict[str, dict[str, float]],
) -> tuple[list[str], list[float | None], list[int], list[int], list[int]]:
    """dates, ratio adv/(adv+dec), adv, dec, universe_used."""
    all_dates = sorted({d for m in equity.values() for d in m})
    if len(all_dates) < EMA_LEN + 5:
        return [], [], [], [], []
    prev: dict[str, float] = {}
    ratios: list[float | None] = []
    advs: list[int] = []
    decs: list[int] = []
    useds: list[int] = []
    for d in all_dates:
        adv = dec = used = 0
        for t, series in equity.items():
            c = series.get(d)
            if c is None:
                continue
            pc = prev.get(t)
            prev[t] = c
            if pc is None:
                continue
            used += 1
            if c > pc:
                adv += 1
            elif c < pc:
                dec += 1
        advs.append(adv)
        decs.append(dec)
        useds.append(used)
        den = adv + dec
        ratios.append((adv / den) if den >= 8 else None)
    return all_dates, ratios, advs, decs, useds


def detect_thrusts(
    dates: list[str],
    ema_vals: list[float | None],
    *,
    thrust_from: float = THRUST_FROM,
    thrust_to: float = THRUST_TO,
    window: int = THRUST_WINDOW,
    cooldown: int = THRUST_COOLDOWN,
) -> list[dict[str, Any]]:
    """Breadth Thrust на EMA ряде с cooldown между сигналами."""
    events: list[dict[str, Any]] = []
    last_i = -10_000
    for i, v in enumerate(ema_vals):
        if v is None or v < thrust_to:
            continue
        if i - last_i < cooldown:
            continue
        lo = None
        lo_i = None
        for j in range(i, max(-1, i - window), -1):
            u = ema_vals[j]
            if u is None:
                continue
            if u < thrust_from:
                lo = u
                lo_i = j
                break
        if lo is None or lo_i is None:
            continue
        prev = ema_vals[i - 1] if i > 0 else None
        if prev is not None and prev >= thrust_to:
            continue
        events.append(
            {
                "date": dates[i],
                "from_date": dates[lo_i],
                "from": round(lo, 4),
                "to": round(float(v), 4),
                "sessions": i - lo_i,
                "idx": i,
                "kind": "moex" if thrust_to == THRUST_TO else "classic",
            }
        )
        last_i = i
    return events


def score_money(
    *,
    rate_now: float | None,
    rate_6m: float | None,
    last_decision: str | None,
    bond_roc60: float | None,
    usd_roc60: float | None,
) -> dict[str, Any]:
    """Баллы −1/0/+1 по трём прокси → сумма −3…+3."""
    parts: list[dict[str, Any]] = []

    # 1) Ключевая ставка
    rate_score = 0
    rate_note = "нет данных по ставке"
    if rate_now is not None and rate_6m is not None:
        delta = rate_now - rate_6m
        if delta <= RATE_EASE_6M or last_decision == "cut":
            rate_score = 1
            rate_note = f"смягчение: ставка {_fmt(rate_now)} (Δ6м {_fmt(delta, 2)} п.п., last={last_decision or '—'})"
        elif delta >= RATE_TIGHT_6M or last_decision == "hike":
            rate_score = -1
            rate_note = f"ужесточение: ставка {_fmt(rate_now)} (Δ6м {_fmt(delta, 2)} п.п., last={last_decision or '—'})"
        else:
            rate_score = 0
            rate_note = f"нейтрально: ставка {_fmt(rate_now)} (Δ6м {_fmt(delta, 2)} п.п.)"
    parts.append({"id": "cbr", "label": "Ключевая ставка ЦБ", "score": rate_score, "note": rate_note})

    # 2) ОФЗ / RGBITR
    bond_score = 0
    bond_note = "нет RGBITR"
    if bond_roc60 is not None:
        if bond_roc60 >= BOND_ROC_BULL:
            bond_score = 1
            bond_note = f"ОФЗ крепнут: RGBITR ROC60 {_fmt(bond_roc60)}% (ставки вниз / risk-on для кредита)"
        elif bond_roc60 <= BOND_ROC_BEAR:
            bond_score = -1
            bond_note = f"ОФЗ слабеют: RGBITR ROC60 {_fmt(bond_roc60)}% (давление ставок)"
        else:
            bond_score = 0
            bond_note = f"ОФЗ боком: RGBITR ROC60 {_fmt(bond_roc60)}%"
    parts.append({"id": "ofz", "label": "ОФЗ (RGBITR)", "score": bond_score, "note": bond_note})

    # 3) USD/RUB stress
    usd_score = 0
    usd_note = "нет USD/RUB"
    if usd_roc60 is not None:
        if usd_roc60 >= USD_ROC_STRESS:
            usd_score = -1
            usd_note = f"стресс валюты: USD/RUB ROC60 {_fmt(usd_roc60)}%"
        elif usd_roc60 <= USD_ROC_EASE:
            usd_score = 1
            usd_note = f"спокойнее валюта: USD/RUB ROC60 {_fmt(usd_roc60)}%"
        else:
            usd_score = 0
            usd_note = f"валюта без крайностей: USD/RUB ROC60 {_fmt(usd_roc60)}%"
    parts.append({"id": "usdrub", "label": "USD/RUB стресс", "score": usd_score, "note": usd_note})

    total = rate_score + bond_score + usd_score
    if total >= 2:
        regime, title = "ease", "Деньги мягче (ЦБ смягчает / ОФЗ крепче)"
    elif total <= -2:
        regime, title = "tight", "Деньги жёстче"
    else:
        regime, title = "mixed", "Денежные условия смешанные"

    return {
        "score": total,
        "regime": regime,
        "title": title,
        "parts": parts,
        "rate_now": rate_now,
        "rate_6m_ago": rate_6m,
        "last_decision": last_decision,
        "bond_roc60": bond_roc60,
        "usd_roc60": usd_roc60,
    }


def _x_map(i: int, n: int, x0: float, x1: float) -> float:
    if n <= 1:
        return (x0 + x1) / 2
    return x0 + (x1 - x0) * i / (n - 1)


def _y_map(v: float, vmin: float, vmax: float, y0: float, y1: float) -> float:
    if vmax <= vmin:
        return (y0 + y1) / 2
    return y1 - (v - vmin) / (vmax - vmin) * (y1 - y0)


def render_panel_svg(
    *,
    title: str,
    subtitle: str,
    dates: list[str],
    lines: list[dict[str, Any]],
    hlines: list[tuple[float, str, str]] | None = None,
    markers: list[dict[str, Any]] | None = None,
    as_of: str,
    width: int = 960,
    height: int = 320,
) -> str:
    margin_l, margin_r, margin_t, margin_b = 54, 72, 40, 28
    x0, x1 = float(margin_l), float(width - margin_r)
    y0, y1 = float(margin_t), float(height - margin_b)
    n = len(dates)
    vals: list[float] = []
    for ln in lines:
        for v in ln["values"]:
            if v is not None:
                vals.append(float(v))
    if hlines:
        vals.extend(h for h, _, _ in hlines)
    if not vals:
        return f'<svg viewBox="0 0 {width} {height}" class="zw-svg"><text x="20" y="40">нет данных</text></svg>'
    vmin, vmax = min(vals), max(vals)
    span = vmax - vmin or abs(vmax) * 0.05 or 1.0
    vmin -= span * 0.1
    vmax += span * 0.12

    parts = [
        f'<svg viewBox="0 0 {width} {height}" width="100%" height="{height}" class="zw-svg" '
        f'role="img" aria-label="{_escape(title)}">'
        f'<rect width="{width}" height="{height}" fill="#f7f5ef"/>'
        f'<text x="{margin_l}" y="18" class="zw-title">{_escape(title)}</text>'
        f'<text x="{margin_l}" y="32" class="zw-sub">{_escape(subtitle)}</text>'
        f'<text x="{width - margin_r}" y="18" text-anchor="end" class="zw-meta">выгрузка {_escape(as_of)}</text>'
        f'<rect x="{x0}" y="{y0}" width="{x1-x0}" height="{y1-y0}" fill="none" stroke="#bdbdbd"/>'
    ]
    for frac in (0.25, 0.5, 0.75):
        yy = y0 + (y1 - y0) * frac
        gv = vmax - (vmax - vmin) * frac
        parts.append(f'<line x1="{x0}" y1="{yy:.1f}" x2="{x1}" y2="{yy:.1f}" stroke="#e8e4da"/>')
        parts.append(
            f'<text x="{x0-6}" y="{yy+3:.1f}" text-anchor="end" class="zw-axis">{_fmt(gv, 3 if abs(gv) < 2 else 2)}</text>'
        )
    if hlines:
        for hi, (hv, label, col) in enumerate(hlines):
            yy = _y_map(hv, vmin, vmax, y0, y1)
            parts.append(
                f'<line x1="{x0}" y1="{yy:.1f}" x2="{x1}" y2="{yy:.1f}" stroke="{col}" '
                f'stroke-width="1.2" stroke-dasharray="4 3"/>'
            )
            # stagger labels so close thresholds (0.615 / 0.65) do not overlap
            tx = x0 + 4 + (hi % 3) * 118
            ty = yy - 4 if hi % 2 == 0 else yy + 12
            parts.append(
                f'<text x="{tx:.1f}" y="{ty:.1f}" class="zw-zone" fill="{col}">{_escape(label)}</text>'
            )
    for ln in lines:
        pts: list[str] = []
        for i, v in enumerate(ln["values"]):
            if v is None:
                if pts:
                    parts.append(
                        f'<polyline points="{" ".join(pts)}" fill="none" stroke="{ln["color"]}" '
                        f'stroke-width="{ln.get("width", 1.5)}"/>'
                    )
                    pts = []
                continue
            pts.append(f"{_x_map(i, n, x0, x1):.1f},{_y_map(float(v), vmin, vmax, y0, y1):.1f}")
        if pts:
            parts.append(
                f'<polyline points="{" ".join(pts)}" fill="none" stroke="{ln["color"]}" '
                f'stroke-width="{ln.get("width", 1.5)}"/>'
            )
    if markers:
        for mk in markers[-6:]:
            i = int(mk["idx"])
            if i < 0 or i >= n:
                continue
            xx = _x_map(i, n, x0, x1)
            yy = _y_map(float(mk["to"]), vmin, vmax, y0, y1)
            parts.append(f'<circle cx="{xx:.1f}" cy="{yy:.1f}" r="4.5" fill="#2e7d32"/>')
            parts.append(
                f'<text x="{xx:.1f}" y="{max(y0 + 12, yy - 10):.1f}" text-anchor="middle" '
                f'class="zw-mark">BT</text>'
            )
    for i in sorted({0, n // 4, n // 2, (3 * n) // 4, max(n - 1, 0)}):
        if n == 0:
            break
        xx = _x_map(i, n, x0, x1)
        parts.append(
            f'<text x="{xx:.1f}" y="{y1 + 16}" text-anchor="middle" class="zw-axis">{dates[i][:7]}</text>'
        )
    last = last_valid(lines[0]["values"]) if lines else None
    if last is not None:
        yy = _y_map(last, vmin, vmax, y0, y1)
        parts.append(
            f'<rect x="{x1+2}" y="{yy-9:.1f}" width="70" height="16" fill="#1565c0" rx="2"/>'
            f'<text x="{x1+37}" y="{yy+3:.1f}" text-anchor="middle" class="zw-last">'
            f"{_fmt(last, 3 if abs(last) < 2 else 2)}</text>"
        )
    parts.append("</svg>")
    return "".join(parts)


def build_zweig_payload() -> dict[str, Any]:
    equity = load_equity_closes()
    dates_b, ratios, advs, decs, useds = build_breadth_series(equity)
    ema_b = ema(ratios, EMA_LEN)
    thrusts_all = detect_thrusts(dates_b, ema_b)

    # display window
    if len(dates_b) > LOOKBACK:
        dates = dates_b[-LOOKBACK:]
        ratio = ratios[-LOOKBACK:]
        ema_disp = ema_b[-LOOKBACK:]
        adv = advs[-LOOKBACK:]
        dec = decs[-LOOKBACK:]
        used = useds[-LOOKBACK:]
        offset = len(dates_b) - LOOKBACK
        thrusts = [
            {**e, "idx": e["idx"] - offset}
            for e in thrusts_all
            if e["idx"] >= offset
        ]
    else:
        dates, ratio, ema_disp, adv, dec, used = dates_b, ratios, ema_b, advs, decs, useds
        thrusts = thrusts_all
        offset = 0

    as_of = dates[-1] if dates else ""
    last_ema = last_valid(ema_disp)
    last_ratio = last_valid(ratio)
    last_adv = adv[-1] if adv else 0
    last_dec = dec[-1] if dec else 0
    last_used = used[-1] if used else 0

    # recent thrust: «свежий» ≤15 сессий; «на окне» ≤60
    fresh_thrust = None
    window_thrust = None
    for e in reversed(thrusts):
        age = len(dates) - 1 - int(e["idx"])
        if age <= 15 and fresh_thrust is None:
            fresh_thrust = e
        if age <= 60 and window_thrust is None:
            window_thrust = e
        if fresh_thrust and window_thrust:
            break
    recent_thrust = fresh_thrust or window_thrust

    if fresh_thrust:
        breadth_mode = "thrust"
        breadth_title = f"Рывок ширины · {fresh_thrust['date']}"
        breadth_text = (
            f"Много акций разом пошли вверх: доля растущих за {fresh_thrust['sessions']} дней "
            f"взлетела с {_fmt(fresh_thrust['from'], 3)} до {_fmt(fresh_thrust['to'], 3)}. "
            f"Это редкий бычий сигнал по «ширине рынка». Сейчас доля ≈ {_fmt(last_ema, 3)}. Не ИИР."
        )
    elif window_thrust:
        breadth_mode = "thrust_memory"
        breadth_title = f"Рывок был · {window_thrust['date']} (уже не свежий)"
        breadth_text = (
            f"Недавно (около {window_thrust['date']}) был рывок ширины "
            f"({_fmt(window_thrust['from'], 3)}→{_fmt(window_thrust['to'], 3)}), "
            f"но сейчас доля растущих ≈ {_fmt(last_ema, 3)} — импульс остыл. "
            f"Для «что делать сейчас» смотри деньги и ленту."
        )
    elif last_ema is not None and last_ema >= THRUST_TO:
        breadth_mode = "strong"
        breadth_title = "Ширина сильная — много акций растут"
        breadth_text = (
            f"Доля растущих ≈ {_fmt(last_ema, 3)} (выше {THRUST_TO:.0%}). "
            f"Рынок широкий, но свежего «рывка снизу» не было."
        )
    elif last_ema is not None and last_ema <= THRUST_FROM:
        breadth_mode = "weak"
        breadth_title = "Ширина слабая — растут единицы"
        breadth_text = (
            f"Доля растущих ≈ {_fmt(last_ema, 3)} (ниже {THRUST_FROM:.0%}): "
            f"вверх идут немногие бумаги. Бычий «рывок» — это когда за ≤{THRUST_WINDOW} дней "
            f"доля быстро поднимается выше {THRUST_TO:.0%}."
        )
    else:
        breadth_mode = "mid"
        breadth_title = "Ширина средняя"
        breadth_text = (
            f"Доля растущих ≈ {_fmt(last_ema, 3)} — ни слабо, ни в зоне рывка. "
            f"Смотри деньги и ленту."
        )

    # Monetary inputs
    steps = load_key_rate_daily()
    rate_on_dates = expand_step_series(steps, dates_b if dates_b else dates)
    # align rate to display dates
    if dates_b and len(rate_on_dates) == len(dates_b) and len(dates_b) > LOOKBACK:
        rate_disp = rate_on_dates[-LOOKBACK:]
    else:
        rate_disp = expand_step_series(steps, dates)

    rate_now = last_valid(rate_disp)
    rate_6m = None
    if rate_disp:
        # ~126 торговых дней ≈ 6м
        idx6 = max(0, len(rate_disp) - 126)
        rate_6m = rate_disp[idx6]
        # walk to nearest non-null
        if rate_6m is None:
            for j in range(idx6, len(rate_disp)):
                if rate_disp[j] is not None:
                    rate_6m = rate_disp[j]
                    break

    last_decision = None
    ep = CLEAN / "key_rate_events.csv"
    if ep.exists():
        rows = list(csv.DictReader(ep.open(encoding="utf-8")))
        if rows:
            last_decision = (rows[-1].get("decision") or "").strip() or None

    idx_maps = load_index_closes("IMOEX", "RGBITR", "RGBI")
    # USD from macro monthly + candles if needed
    usd_map: dict[str, float] = {}
    # Prefer futures/spot from candles_extra / prices if present as USDRUBF
    for path, key_field, ticker in (
        (CLEAN / "candles_extra_daily.csv", "ticker", "USDRUBF"),
        (CLEAN / "prices_daily.csv", "ticker", "USDRUBF"),
    ):
        if not path.exists():
            continue
        with path.open(encoding="utf-8", newline="") as handle:
            for row in csv.DictReader(handle):
                if (row.get(key_field) or "").strip() != ticker:
                    continue
                d = (row.get("date") or "")[:10]
                c = _num(row.get("close"))
                if d and c:
                    usd_map[d] = c

    def series_on(dates_src: list[str], mapping: dict[str, float]) -> list[float | None]:
        return [mapping.get(d) for d in dates_src]

    imoex_full = series_on(dates_b or dates, idx_maps.get("IMOEX") or {})
    rgbitr_full = series_on(dates_b or dates, idx_maps.get("RGBITR") or {})
    usd_full = series_on(dates_b or dates, usd_map)

    if dates_b and len(dates_b) > LOOKBACK:
        imoex = imoex_full[-LOOKBACK:]
        rgbitr = rgbitr_full[-LOOKBACK:]
        usd = usd_full[-LOOKBACK:]
    else:
        imoex, rgbitr, usd = imoex_full, rgbitr_full, usd_full

    bond_roc = roc(rgbitr, 60)
    usd_roc = roc(usd, 60)
    bond_roc60 = last_valid(bond_roc)
    usd_roc60 = last_valid(usd_roc)

    money = score_money(
        rate_now=rate_now,
        rate_6m=rate_6m,
        last_decision=last_decision,
        bond_roc60=bond_roc60,
        usd_roc60=usd_roc60,
    )

    # Tape
    imoex_sma = sma(imoex, SMA_TAPE)
    imoex_roc = roc(imoex, ROC_TAPE)
    last_px = last_valid(imoex)
    last_sma = last_valid(imoex_sma)
    last_roc = last_valid(imoex_roc)
    above = last_px is not None and last_sma is not None and last_px >= last_sma
    if above and (last_roc is None or last_roc >= 0):
        tape_mode, tape_title = "bull", "Индекс в аптренде"
        tape_text = (
            f"IMOEX {_fmt(last_px)} выше длинной средней ({_fmt(last_sma)}), "
            f"импульс ROC{ROC_TAPE}={_fmt(last_roc)}%. Тренд за ростом."
        )
    elif (not above) and (last_roc is None or last_roc <= 0):
        tape_mode, tape_title = "bear", "Индекс в даунтренде"
        tape_text = (
            f"IMOEX {_fmt(last_px)} ниже длинной средней ({_fmt(last_sma)}), "
            f"импульс ROC{ROC_TAPE}={_fmt(last_roc)}%. Не спорить с падением."
        )
    else:
        tape_mode, tape_title = "mixed", "Индекс без ясного тренда"
        tape_text = (
            f"IMOEX {_fmt(last_px)} vs средняя {_fmt(last_sma)}, "
            f"ROC{ROC_TAPE}={_fmt(last_roc)}% — цена и импульс не совпадают."
        )

    # Composite Zweig-style reading
    bull_pts = 0
    bear_pts = 0
    if money["regime"] == "ease":
        bull_pts += 2
    elif money["regime"] == "tight":
        bear_pts += 2
    if tape_mode == "bull":
        bull_pts += 2
    elif tape_mode == "bear":
        bear_pts += 2
    if breadth_mode == "thrust":
        bull_pts += 2
    elif breadth_mode == "strong":
        bull_pts += 1
    elif breadth_mode == "weak":
        bear_pts += 1

    if fresh_thrust and money["regime"] != "tight":
        verdict_code = "thrust_buy"
        verdict_title = "Рывок ширины при мягких/нейтральных деньгах"
        verdict_text = (
            f"{breadth_text} "
            f"Деньги: {money['title']} ({money['score']:+d}). Лента: {tape_title}. "
            f"Имеет смысл смотреть, подтверждает ли индекс. Не ИИР."
        )
    elif bull_pts >= 4 and bear_pts == 0:
        verdict_code = "risk_on"
        verdict_title = "Согласие вверх: деньги, лента и ширина"
        verdict_text = (
            f"{money['title']}; {tape_title}; ширина ок (доля ≈ {_fmt(last_ema, 3)}). "
            f"Три блока не спорят. Не ИИР."
        )
    elif bear_pts >= 4 and bull_pts == 0:
        verdict_code = "risk_off"
        verdict_title = "Согласие вниз: жёсткий фон и/или слабый индекс"
        verdict_text = (
            f"{money['title']}; {tape_title}; ширина (доля ≈ {_fmt(last_ema, 3)}). "
            f"Не усреднять риск без разворота. Не ИИР."
        )
    else:
        verdict_code = "mixed"
        verdict_title = "Сигналы спорят — ждать согласия"
        verdict_text = (
            f"Сейчас: деньги «{money['title']}» ({money['score']:+d}), "
            f"лента «{tape_title}», ширина «{breadth_title}» (доля ≈ {_fmt(last_ema, 3)}). "
            f"Действовать, когда хотя бы два из трёх смотрят в одну сторону. Не ИИР."
        )

    now_do = {
        "thrust_buy": "Рывок ширины: не игнорировать; смотри, подтверждает ли индекс и мягкие деньги. Не ИИР.",
        "risk_on": "Деньги + лента + ширина согласны вверх — можно держать риск / 1-й эшелон. Не ИИР.",
        "risk_off": "Фон жёсткий или лента вниз — защита / ОФЗ, акции не усреднять. Не ИИР.",
        "mixed": "Блоки спорят друг с другом — не менять веса резко, ждать согласия двух из трёх. Не ИИР.",
    }.get(verdict_code, "Не ИИР.")

    svg_breadth = render_panel_svg(
        title="1) Сколько акций растёт вместе (ширина рынка)",
        subtitle=(
            f"Синяя = сглаженная доля растущих · порог рывка {THRUST_TO:.0%} "
            f"(классика Цвейга {THRUST_CLASSIC_TO:.1%}) · красная = зона слабости {THRUST_FROM:.0%}"
        ),
        dates=dates,
        lines=[
            {"values": ema_disp, "color": "#0d47a1", "width": 1.8},
            {"values": ratio, "color": "#90a4ae", "width": 1.0},
        ],
        hlines=[
            (THRUST_TO, f"рывок {THRUST_TO:.0%}", "#2e7d32"),
            (THRUST_CLASSIC_TO, f"Цвейг {THRUST_CLASSIC_TO:.1%}", "#81c784"),
            (THRUST_FROM, f"слабость {THRUST_FROM:.0%}", "#c62828"),
        ],
        markers=thrusts,
        as_of=as_of,
    )
    svg_money = render_panel_svg(
        title="2) Деньги · ключевая ставка ЦБ",
        subtitle="Ступени вниз = смягчение; вверх = ужесточение",
        dates=dates,
        lines=[{"values": rate_disp, "color": "#6a1b9a", "width": 1.8}],
        as_of=as_of,
        height=260,
    )
    svg_tape = render_panel_svg(
        title="3) Лента · индекс IMOEX и длинная средняя",
        subtitle=f"Над средней + ROC>0 = аптренд · сейчас ROC{ROC_TAPE}={_fmt(last_roc)}%",
        dates=dates,
        lines=[
            {"values": imoex, "color": "#111", "width": 1.6},
            {"values": imoex_sma, "color": "#6a1b9a", "width": 1.4},
        ],
        as_of=as_of,
    )

    history = [
        {"d": dates[i], "zweig": ema_disp[i]}
        for i in range(len(dates))
        if i < len(ema_disp) and ema_disp[i] is not None
    ]

    return {
        "as_of": as_of,
        "history": history,
        "source": "MOEX prices + CBR key rate + RGBITR/USDRUBF",
        "method": {
            "breadth": (
                f"EMA{EMA_LEN}(adv/(adv+dec)); MOEX thrust {THRUST_FROM}→{THRUST_TO} "
                f"≤{THRUST_WINDOW}d cooldown={THRUST_COOLDOWN}; "
                f"classic ref {THRUST_CLASSIC_FROM}→{THRUST_CLASSIC_TO}"
            ),
            "money": (
                f"CBR key-rate 6m Δ + RGBITR ROC60 (bull≥{BOND_ROC_BULL}) "
                f"+ USDRUBF ROC60 (ease≤{USD_ROC_EASE}) scores −1/0/+1"
            ),
            "tape": f"IMOEX vs SMA{SMA_TAPE}, ROC{ROC_TAPE}",
            "note": "Адаптация логики Martin Zweig под РФ, не оригинал US Super Model. Thrust калиброван по forward IMOEX.",
        },
        "reading_rules": list(READING_RULES),
        "verdict": {
            "code": verdict_code,
            "title": verdict_title,
            "text": verdict_text,
            "now_do": now_do,
            "bull_pts": bull_pts,
            "bear_pts": bear_pts,
        },
        "breadth": {
            "mode": breadth_mode,
            "title": breadth_title,
            "text": breadth_text,
            "ema": last_ema,
            "ratio": last_ratio,
            "adv": last_adv,
            "dec": last_dec,
            "universe": last_used,
            "thrusts": thrusts[-8:],
            "recent_thrust": recent_thrust,
            "params": {
                "ema": EMA_LEN,
                "from": THRUST_FROM,
                "to": THRUST_TO,
                "window": THRUST_WINDOW,
                "cooldown": THRUST_COOLDOWN,
                "classic_from": THRUST_CLASSIC_FROM,
                "classic_to": THRUST_CLASSIC_TO,
            },
            "svg": svg_breadth,
            "look": "Синяя линия — сглаженная доля растущих акций. BT = день рывка. Серая — сырой день.",
            "bias": "Рывок / сильная ширина → смотри, подтверждает ли индекс и деньги.",
            "avoid": "Один зелёный день по акциям — ещё не рывок.",
        },
        "money": {
            **money,
            "svg": svg_money,
            "look": "Ставка вниз + ОФЗ вверх + спокойный доллар → мягче для риска.",
            "bias": "При смягчении ЦБ не спорить с фоном в сторону качества / 1-го эшелона.",
            "avoid": "Не игнорировать цикл повышения ставки только из‑за отскока индекса.",
        },
        "tape": {
            "mode": tape_mode,
            "title": tape_title,
            "text": tape_text,
            "last": last_px,
            "sma200": last_sma,
            "roc37": last_roc,
            "vs_sma": "над SMA200" if above else "под SMA200" if last_sma is not None else "н/д",
            "svg": svg_tape,
            "look": "Чёрная IMOEX vs фиолетовая SMA200; ROC в подписи.",
            "bias": "Над SMA200 — тренд; под — защита, пока нет возврата.",
            "avoid": "Не шортить/лонговать против явного tape без денежного согласия.",
        },
        "snapshot": [
            {
                "id": "breadth",
                "label": "1. Ширина рынка",
                "last": last_ema,
                "extra": f"растёт {last_adv} / падает {last_dec}",
                "phase": breadth_title,
            },
            {
                "id": "money",
                "label": "2. Деньги",
                "last": money["score"],
                "extra": f"ставка {_fmt(rate_now)}%",
                "phase": money["title"],
            },
            {
                "id": "tape",
                "label": "3. Индекс IMOEX",
                "last": last_px,
                "extra": f"импульс {_fmt(last_roc)}%",
                "phase": tape_title,
            },
        ],
        "disclaimer": (
            "Не является индивидуальной инвестиционной рекомендацией (не ИИР). "
            "Три блока по идеям Мартина Цвейга, переложенные на МОЕХ и ЦБ РФ."
        ),
    }


def write_zweig_json(payload: dict[str, Any] | None = None) -> Path:
    DERIVED.mkdir(parents=True, exist_ok=True)
    path = DERIVED / "zweig_rf.json"
    data = payload if payload is not None else build_zweig_payload()
    slim = {k: v for k, v in data.items()}
    # drop svgs from derived file to keep it small? keep for debug — strip series only
    path.write_text(json.dumps(slim, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


if __name__ == "__main__":
    p = build_zweig_payload()
    out = write_zweig_json(p)
    print("as_of", p["as_of"], "verdict", p["verdict"]["title"], "→", out)
    print("breadth", p["breadth"]["title"], "ema", p["breadth"]["ema"])
    print("money", p["money"]["title"], "score", p["money"]["score"])
    print("tape", p["tape"]["title"])
    print("thrusts", len(p["breadth"]["thrusts"]))
