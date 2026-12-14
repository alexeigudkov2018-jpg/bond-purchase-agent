"""Вкладка «Индексы и акции»: скан как StockCharts (MA50/MA200 + ROC37)

+ focus-панель Dist from SMA(200) с авто-метками breakout/breakdown.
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

SMA_FAST = 50
SMA_SLOW = 200
ROC_LEN = 37
LOOKBACK_DAYS = 220  # ~10–11 месяцев на карточке сетки

# 3×3 как SPY/RSP/QQQ… → РФ: широкий / bluechip / mid-small / сектора / акции
DEFAULT_GRID: tuple[dict[str, str], ...] = (
    {"id": "IMOEX", "kind": "index", "title": "IMOEX · широкий рынок", "role": "SPY-аналог"},
    {"id": "MOEXBC", "kind": "index", "title": "MOEXBC · голубые фишки", "role": "крупный кэп"},
    {"id": "MCXSM", "kind": "index", "title": "MCXSM · mid/small", "role": "IWM-аналог"},
    {"id": "MOEXFN", "kind": "index", "title": "MOEXFN · финансы", "role": "сектор"},
    {"id": "MOEXOG", "kind": "index", "title": "MOEXOG · нефтегаз", "role": "сектор"},
    {"id": "MOEXMM", "kind": "index", "title": "MOEXMM · металлы", "role": "сектор"},
    {"id": "SBER", "kind": "stock", "title": "SBER · якорь банков", "role": "акция"},
    {"id": "LKOH", "kind": "stock", "title": "LKOH · нефть", "role": "акция"},
    {"id": "YDEX", "kind": "stock", "title": "YDEX · платформа", "role": "акция"},
)

COMPARE_DEFAULT = ("IMOEX", "SBER")
FOCUS_DEFAULT = "IMOEX"

READING_RULES = (
    "Цена над MA200 и ROC(37) > 0 → бычий режим по тренду/импульсу.",
    "Цена под MA200 и ROC < 0 → медвежий контекст; не усреднять «потому что дёшево».",
    "Сравнивай индекс и акцию: акция сильнее индекса, если выше MA200, а индекс уже сломался (или наоборот).",
    "Dist from SMA200 около 0% — зона решения; глубоко ниже 0 — тренд сломан, ждать разворот.",
    "Это скан режимов, не ИИР и не приказ купить тикер.",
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


def load_closes() -> dict[str, dict[str, float]]:
    out: dict[str, dict[str, float]] = {}

    def ingest(path: Path, key_field: str) -> None:
        if not path.exists():
            return
        with path.open(encoding="utf-8", newline="") as handle:
            for row in csv.DictReader(handle):
                key = (row.get(key_field) or "").strip()
                stamp = (row.get("date") or "")[:10]
                close = _num(row.get("close_adj"))
                if close is None:
                    close = _num(row.get("close"))
                if not key or not stamp or close is None or close <= 0:
                    continue
                out.setdefault(key, {})[stamp] = close

    ingest(CLEAN / "indices_daily.csv", "index")
    ingest(CLEAN / "credit_indices_daily.csv", "index")
    ingest(CLEAN / "breadth_indices_daily.csv", "index")
    ingest(CLEAN / "prices_daily.csv", "ticker")

    # YNDX → YDEX stitch for longer YDEX
    legacy = CLEAN / "yndx_legacy_daily.csv"
    if legacy.exists():
        ydex = out.setdefault("YDEX", {})
        first = min(ydex) if ydex else "9999-99-99"
        with legacy.open(encoding="utf-8", newline="") as handle:
            for row in csv.DictReader(handle):
                stamp = (row.get("date") or "")[:10]
                if not stamp or stamp >= first:
                    continue
                close = _num(row.get("close"))
                if close and close > 0:
                    ydex[stamp] = close
    return out


def sma(vals: list[float | None], window: int) -> list[float | None]:
    out: list[float | None] = [None] * len(vals)
    buf: list[float] = []
    for i, v in enumerate(vals):
        if v is None:
            buf = []
            continue
        buf.append(v)
        if len(buf) > window:
            buf.pop(0)
        if len(buf) == window:
            out[i] = sum(buf) / window
    return out


def roc(vals: list[float | None], length: int) -> list[float | None]:
    out: list[float | None] = [None] * len(vals)
    for i, v in enumerate(vals):
        j = i - length
        if v is None or j < 0 or vals[j] in (None, 0):
            continue
        out[i] = (v / vals[j] - 1.0) * 100.0  # type: ignore[operator]
    return out


def dist_sma(vals: list[float | None], sma_vals: list[float | None]) -> list[float | None]:
    out: list[float | None] = []
    for v, s in zip(vals, sma_vals):
        if v is None or s in (None, 0):
            out.append(None)
        else:
            out.append((v / s - 1.0) * 100.0)  # type: ignore[operator]
    return out


def series_to_lists(daily: dict[str, float]) -> tuple[list[str], list[float]]:
    dates = sorted(daily)
    return dates, [daily[d] for d in dates]


def last_valid(seq: list[float | None] | list[float]) -> float | None:
    for v in reversed(seq):
        if v is not None:
            return float(v)
    return None


def detect_sma_events(
    dates: list[str], close: list[float], sma200: list[float | None]
) -> list[dict[str, Any]]:
    """Простые breakout/breakdown относительно SMA200."""
    events: list[dict[str, Any]] = []
    prev_side: str | None = None
    for i, (d, c, s) in enumerate(zip(dates, close, sma200)):
        if s is None or s == 0:
            continue
        side = "above" if c >= s else "below"
        if prev_side and side != prev_side:
            kind = "breakout" if side == "above" else "breakdown"
            events.append(
                {
                    "date": d,
                    "kind": kind,
                    "label": "breakout ↑ MA200" if kind == "breakout" else "breakdown ↓ MA200",
                    "idx": i,
                    "close": c,
                    "sma200": s,
                }
            )
        prev_side = side
    return events[-3:]  # только свежие пересечения (иначе подписи наезжают)


def _x_map(i: int, n: int, x0: float, x1: float) -> float:
    if n <= 1:
        return (x0 + x1) / 2
    return x0 + (x1 - x0) * i / (n - 1)


def _y_map(v: float, vmin: float, vmax: float, y0: float, y1: float) -> float:
    if vmax <= vmin:
        return (y0 + y1) / 2
    return y1 - (v - vmin) / (vmax - vmin) * (y1 - y0)


def render_scan_card(
    *,
    meta: dict[str, str],
    dates: list[str],
    close: list[float | None],
    ma50: list[float | None],
    ma200: list[float | None],
    roc37: list[float | None],
    as_of: str,
    width: int = 560,
    height: int = 280,
) -> str:
    """Мини-карточка сетки: цена + MA50/MA200 сверху, ROC37 снизу."""
    margin_l, margin_r, margin_t, margin_b = 42, 48, 34, 22
    split = 0.62
    top0 = margin_t
    top1 = margin_t + (height - margin_t - margin_b) * split - 6
    bot0 = top1 + 18
    bot1 = height - margin_b
    x0, x1 = float(margin_l), float(width - margin_r)
    n = len(dates)
    last_c = last_valid(close)
    last_roc = last_valid(roc37)
    last_ma200 = last_valid(ma200)
    above = (
        last_c is not None and last_ma200 is not None and last_c >= last_ma200
    )

    parts = [
        f'<svg viewBox="0 0 {width} {height}" width="100%" height="{height}" class="is-card-svg" '
        f'role="img" aria-label="{_escape(meta["title"])}">'
        f'<rect width="{width}" height="{height}" fill="#f7f5ef"/>'
        f'<text x="{margin_l}" y="14" class="is-card-title">{_escape(meta["id"])}</text>'
        f'<text x="{width - margin_r}" y="14" text-anchor="end" class="is-card-meta">'
        f'last {_fmt(last_c)} · {_escape(as_of)}</text>'
        f'<text x="{margin_l}" y="28" class="is-card-sub">{_escape(meta["title"])}</text>'
    ]

    def panel(y_top: float, y_bot: float, lines: list[dict[str, Any]], zero: bool = False) -> None:
        vals: list[float] = []
        for ln in lines:
            for v in ln["values"]:
                if v is not None:
                    vals.append(float(v))
        if zero:
            vals.append(0.0)
        if not vals:
            return
        vmin, vmax = min(vals), max(vals)
        span = vmax - vmin or abs(vmax) * 0.05 or 1.0
        vmin -= span * 0.08
        vmax += span * 0.08
        parts.append(
            f'<rect x="{x0}" y="{y_top}" width="{x1-x0}" height="{y_bot-y_top}" '
            f'fill="none" stroke="#cfc8b8"/>'
        )
        if zero:
            zy = _y_map(0.0, vmin, vmax, y_top, y_bot)
            parts.append(
                f'<line x1="{x0}" y1="{zy:.1f}" x2="{x1}" y2="{zy:.1f}" '
                f'stroke="#e91e63" stroke-width="1" stroke-dasharray="3 2"/>'
            )
        for ln in lines:
            pts: list[str] = []
            for i, v in enumerate(ln["values"]):
                if v is None:
                    if pts:
                        parts.append(
                            f'<polyline points="{" ".join(pts)}" fill="none" stroke="{ln["color"]}" '
                            f'stroke-width="{ln.get("width", 1.3)}" stroke-linejoin="round"/>'
                        )
                        pts = []
                    continue
                pts.append(
                    f"{_x_map(i, n, x0, x1):.1f},{_y_map(float(v), vmin, vmax, y_top, y_bot):.1f}"
                )
            if pts:
                parts.append(
                    f'<polyline points="{" ".join(pts)}" fill="none" stroke="{ln["color"]}" '
                    f'stroke-width="{ln.get("width", 1.3)}" stroke-linejoin="round"/>'
                )
        # highlight last vs MA200
        if not zero and last_c is not None and last_ma200 is not None and n:
            xx = _x_map(n - 1, n, x0, x1)
            yy = _y_map(last_c, vmin, vmax, y_top, y_bot)
            col = "#2e7d32" if above else "#c62828"
            parts.append(
                f'<circle cx="{xx:.1f}" cy="{yy:.1f}" r="5" fill="none" stroke="{col}" '
                f'stroke-width="1.6" stroke-opacity="0.85"/>'
            )

    panel(
        top0,
        top1,
        [
            {"values": close, "color": "#111", "width": 1.5},
            {"values": ma50, "color": "#ec407a", "width": 1.2},
            {"values": ma200, "color": "#6a1b9a", "width": 1.4},
        ],
    )
    parts.append(
        f'<text x="{margin_l}" y="{bot0 - 4}" class="is-card-sub">ROC({ROC_LEN}) · last {_fmt(last_roc)}%</text>'
    )
    panel(
        bot0,
        bot1,
        [{"values": roc37, "color": "#111", "width": 1.2}],
        zero=True,
    )
    # status pill
    status = "над MA200" if above else "под MA200"
    parts.append(
        f'<text x="{x1}" y="{top0 + 10}" text-anchor="end" class="is-status" '
        f'fill="{"#2e7d32" if above else "#c62828"}">{status}</text>'
    )
    parts.append("</svg>")
    return "".join(parts)


def render_focus_svg(
    *,
    ticker: str,
    title: str,
    dates: list[str],
    close: list[float],
    ma200: list[float | None],
    dist: list[float | None],
    events: list[dict[str, Any]],
    as_of: str,
    width: int = 960,
    height: int = 420,
) -> str:
    margin_l, margin_r, margin_t, margin_b = 56, 72, 36, 28
    split = 0.58
    top0 = margin_t
    top1 = margin_t + (height - margin_t - margin_b) * split - 8
    bot0 = top1 + 24
    bot1 = height - margin_b
    x0, x1 = float(margin_l), float(width - margin_r)
    n = len(dates)
    last_c = close[-1] if close else None
    last_d = last_valid(dist)
    last_s = last_valid(ma200)

    if title.startswith(f"{ticker} ") or title.startswith(f"{ticker}·") or title == ticker:
        head = _escape(title)
    elif ticker in title:
        head = _escape(title)
    else:
        head = f"{_escape(ticker)} · {_escape(title)}"

    parts = [
        f'<svg viewBox="0 0 {width} {height}" width="100%" height="{height}" class="is-focus-svg" '
        f'role="img" aria-label="{_escape(title)}">'
        f'<rect width="{width}" height="{height}" fill="#f7f5ef"/>'
        f'<text x="{margin_l}" y="18" class="is-focus-title">{head}</text>'
        f'<text x="{width - margin_r}" y="18" text-anchor="end" class="is-card-meta">'
        f'выгрузка {_escape(as_of)} · last {_fmt(last_c)}</text>'
        f'<text x="{margin_l}" y="32" class="is-card-sub">Close + SMA{SMA_SLOW} · Dist from SMA({SMA_SLOW})</text>',
    ]

    def draw(y_top: float, y_bot: float, lines: list[dict[str, Any]], *, area_zero: bool = False, label_events: bool = False) -> None:
        vals: list[float] = []
        for ln in lines:
            for v in ln["values"]:
                if v is not None:
                    vals.append(float(v))
        if area_zero:
            vals.extend([0.0, 2.0, -2.0])
        if not vals:
            return
        vmin, vmax = min(vals), max(vals)
        span = vmax - vmin or 1.0
        vmin -= span * 0.08
        vmax += span * 0.08
        parts.append(
            f'<rect x="{x0}" y="{y_top}" width="{x1-x0}" height="{y_bot-y_top}" fill="none" stroke="#bdbdbd"/>'
        )
        # ticks
        for i in sorted({0, n // 4, n // 2, (3 * n) // 4, max(n - 1, 0)}):
            if n == 0:
                break
            xx = _x_map(i, n, x0, x1)
            parts.append(f'<line x1="{xx:.1f}" y1="{y_bot}" x2="{xx:.1f}" y2="{y_bot+4}" stroke="#9e9e9e"/>')
            if y_bot > height * 0.5:
                parts.append(
                    f'<text x="{xx:.1f}" y="{y_bot+16}" text-anchor="middle" class="is-axis">{dates[i][:7]}</text>'
                )

        if area_zero:
            # area fill for dist
            poly = []
            zy = _y_map(0.0, vmin, vmax, y_top, y_bot)
            started = False
            for i, v in enumerate(lines[0]["values"]):
                if v is None:
                    continue
                xx = _x_map(i, n, x0, x1)
                yy = _y_map(float(v), vmin, vmax, y_top, y_bot)
                if not started:
                    poly.append(f"{xx:.1f},{zy:.1f}")
                    started = True
                poly.append(f"{xx:.1f},{yy:.1f}")
            if poly:
                last_x = poly[-1].split(",")[0]
                poly.append(f"{last_x},{zy:.1f}")
                parts.append(
                    f'<polygon points="{" ".join(poly)}" fill="#26a69a" fill-opacity="0.35" stroke="none"/>'
                )
            parts.append(
                f'<line x1="{x0}" y1="{zy:.1f}" x2="{x1}" y2="{zy:.1f}" stroke="#e91e63" '
                f'stroke-width="1.2" stroke-dasharray="4 3"/>'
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
                pts.append(
                    f"{_x_map(i, n, x0, x1):.1f},{_y_map(float(v), vmin, vmax, y_top, y_bot):.1f}"
                )
            if pts:
                parts.append(
                    f'<polyline points="{" ".join(pts)}" fill="none" stroke="{ln["color"]}" '
                    f'stroke-width="{ln.get("width", 1.5)}"/>'
                )

        if label_events:
            for ev in events[-2:]:
                i = int(ev["idx"])
                if i < 0 or i >= n:
                    continue
                xx = _x_map(i, n, x0, x1)
                yy = _y_map(float(ev["close"]), vmin, vmax, y_top, y_bot)
                col = "#2e7d32" if ev["kind"] == "breakout" else "#c62828"
                short = "BO" if ev["kind"] == "breakout" else "BD"
                parts.append(
                    f'<circle cx="{xx:.1f}" cy="{yy:.1f}" r="4" fill="{col}"/>'
                    f'<text x="{xx:.1f}" y="{max(y_top + 10, yy - 10):.1f}" text-anchor="middle" '
                    f'class="is-ev" fill="{col}">{short}</text>'
                )

        if last_c is not None and not area_zero:
            yy = _y_map(last_c, vmin, vmax, y_top, y_bot)
            parts.append(
                f'<line x1="{x0}" y1="{yy:.1f}" x2="{x1}" y2="{yy:.1f}" stroke="#c62828" '
                f'stroke-dasharray="5 4" stroke-width="1.1"/>'
            )
            parts.append(
                f'<rect x="{x1+2}" y="{yy-9:.1f}" width="64" height="16" fill="#c62828" rx="2"/>'
                f'<text x="{x1+34}" y="{yy+3:.1f}" text-anchor="middle" class="is-lastbox">last {_fmt(last_c)}</text>'
            )
        if area_zero and last_d is not None:
            yy = _y_map(last_d, vmin, vmax, y_top, y_bot)
            parts.append(
                f'<rect x="{x1+2}" y="{yy-9:.1f}" width="70" height="16" fill="#00695c" rx="2"/>'
                f'<text x="{x1+37}" y="{yy+3:.1f}" text-anchor="middle" class="is-lastbox">{_fmt(last_d)}%</text>'
            )

    draw(
        top0,
        top1,
        [
            {"values": close, "color": "#111", "width": 1.6},
            {"values": ma200, "color": "#9e9e9e", "width": 1.5},
        ],
        label_events=True,
    )
    parts.append(
        f'<text x="{x1}" y="{bot0 - 6}" text-anchor="end" class="is-card-sub">'
        f'Dist SMA{SMA_SLOW}: {_fmt(last_d)}%'
        f'{" над" if last_d is not None and last_d >= 0 else " под"}</text>'
    )
    draw(
        bot0,
        bot1,
        [{"values": dist, "color": "#00695c", "width": 1.3}],
        area_zero=True,
    )
    parts.append("</svg>")
    return "".join(parts)


def guide_for(
    *,
    ticker: str,
    above_ma200: bool | None,
    roc_last: float | None,
    dist_last: float | None,
    kind: str,
) -> dict[str, str]:
    if above_ma200 is True and (roc_last is None or roc_last >= 0):
        look = f"{ticker}: цена над MA200, импульс ROC не отрицательный — бычий режим."
        bias = (
            f"Смотреть покупки/удержание {ticker} в тренде; для индекса — риск-он по сегменту."
            if kind != "index"
            else f"Сегмент {ticker} в бычьем режиме — можно держать экспозицию к этому рынку/сектору."
        )
        avoid = "Не шортить против тренда только из‑за «дорого»."
    elif above_ma200 is False and (roc_last is None or roc_last <= 0):
        look = f"{ticker}: цена под MA200 и ROC слабый — медвежий/давящий режим."
        bias = (
            f"Не усреднять {ticker} пачками; ждать возврат над MA200 или сужение Dist к 0%."
        )
        avoid = "Не покупать «на дне» без разворота над MA200."
    elif above_ma200 is True and roc_last is not None and roc_last < 0:
        look = f"{ticker}: ещё над MA200, но ROC уже < 0 — импульс остывает."
        bias = "Не догонять; дождаться стабилизации ROC или держать с коротким стопом по идее."
        avoid = "Не наращивать плечо на ослабевающем импульсе."
    elif above_ma200 is False and roc_last is not None and roc_last > 0:
        look = f"{ticker}: ещё под MA200, но ROC уже > 0 — возможный разворот/отскок."
        bias = "Наблюдать за закреплением над MA200; до этого — только осторожные идеи."
        avoid = "Не путать отскок ROC с подтверждённым трендом."
    else:
        look = f"{ticker}: смешанные сигналы."
        bias = "Без резкой смены веса; сверять с индексом-якорем."
        avoid = "Не торговать шум вокруг MA200 без подтверждения."
    if dist_last is not None:
        look += f" Dist SMA200 = {_fmt(dist_last)}%."
    return {"look": look, "bias": bias, "avoid": avoid}


def build_symbol(
    closes: dict[str, dict[str, float]], meta: dict[str, str], *, full: bool = False
) -> dict[str, Any] | None:
    daily = closes.get(meta["id"]) or {}
    if len(daily) < SMA_SLOW + 5:
        return None
    dates, close = series_to_lists(daily)
    if not full and len(dates) > LOOKBACK_DAYS:
        dates = dates[-LOOKBACK_DAYS:]
        close = close[-LOOKBACK_DAYS:]
        # recompute MA on longer series then slice — better warmup
        all_dates, all_close = series_to_lists(daily)
        ma50_all = sma(all_close, SMA_FAST)  # type: ignore[arg-type]
        ma200_all = sma(all_close, SMA_SLOW)  # type: ignore[arg-type]
        roc_all = roc(all_close, ROC_LEN)  # type: ignore[arg-type]
        # map by date
        idx = {d: i for i, d in enumerate(all_dates)}
        ma50 = [ma50_all[idx[d]] for d in dates]
        ma200 = [ma200_all[idx[d]] for d in dates]
        roc37 = [roc_all[idx[d]] for d in dates]
    else:
        ma50 = sma(close, SMA_FAST)  # type: ignore[arg-type]
        ma200 = sma(close, SMA_SLOW)  # type: ignore[arg-type]
        roc37 = roc(close, ROC_LEN)  # type: ignore[arg-type]

    dist = dist_sma(close, ma200)  # type: ignore[arg-type]
    last_c = last_valid(close)
    last_ma50 = last_valid(ma50)
    last_ma200 = last_valid(ma200)
    last_roc = last_valid(roc37)
    last_dist = last_valid(dist)
    above = None if last_c is None or last_ma200 is None else last_c >= last_ma200
    events = detect_sma_events(dates, close, ma200)
    as_of = dates[-1] if dates else ""
    guides = guide_for(
        ticker=meta["id"],
        above_ma200=above,
        roc_last=last_roc,
        dist_last=last_dist,
        kind=meta.get("kind") or "stock",
    )
    svg = render_scan_card(
        meta=meta,
        dates=dates,
        close=close,  # type: ignore[arg-type]
        ma50=ma50,
        ma200=ma200,
        roc37=roc37,
        as_of=as_of,
    )
    return {
        "id": meta["id"],
        "kind": meta.get("kind"),
        "title": meta.get("title"),
        "role": meta.get("role"),
        "as_of": as_of,
        "last": last_c,
        "ma50": last_ma50,
        "ma200": last_ma200,
        "roc37": last_roc,
        "dist_sma200": last_dist,
        "vs_ma200": "над MA200" if above else "под MA200" if above is False else "н/д",
        "phase": guides["look"].split("—")[0].strip() if "—" in guides["look"] else guides["look"][:48],
        "look": guides["look"],
        "bias": guides["bias"],
        "avoid": guides["avoid"],
        "events": events,
        "svg": svg,
        "series": {
            "dates": dates,
            "close": close,
            "ma50": ma50,
            "ma200": ma200,
            "roc37": roc37,
            "dist_sma200": dist,
        },
    }


def build_indices_stocks_payload(
    *,
    grid: tuple[dict[str, str], ...] = DEFAULT_GRID,
    focus_id: str = FOCUS_DEFAULT,
    compare: tuple[str, str] = COMPARE_DEFAULT,
) -> dict[str, Any]:
    closes = load_closes()
    cards: list[dict[str, Any]] = []
    for meta in grid:
        card = build_symbol(closes, meta, full=False)
        if card:
            cards.append(card)
        else:
            cards.append(
                {
                    "id": meta["id"],
                    "kind": meta.get("kind"),
                    "title": meta.get("title"),
                    "role": meta.get("role"),
                    "error": "мало истории для SMA200",
                    "svg": "",
                    "look": f"Нет достаточной истории по {meta['id']}.",
                    "bias": "Пропустить карточку.",
                    "avoid": "Не делать вывод по пустым данным.",
                }
            )

    # Focus (longer history)
    focus_meta = next((m for m in grid if m["id"] == focus_id), {"id": focus_id, "kind": "index", "title": focus_id})
    # allow focus outside grid
    if focus_id not in {m["id"] for m in grid}:
        focus_meta = {"id": focus_id, "kind": "index", "title": focus_id, "role": "focus"}
    focus_full = build_symbol(closes, focus_meta, full=True)
    focus_block: dict[str, Any]
    if focus_full:
        s = focus_full["series"]
        focus_block = {
            **{k: focus_full[k] for k in ("id", "title", "kind", "last", "ma200", "dist_sma200", "vs_ma200", "look", "bias", "avoid", "events")},
            "svg": render_focus_svg(
                ticker=focus_full["id"],
                title=str(focus_full.get("title") or focus_full["id"]),
                dates=s["dates"],
                close=s["close"],
                ma200=s["ma200"],
                dist=s["dist_sma200"],
                events=focus_full.get("events") or [],
                as_of=focus_full.get("as_of") or "",
            ),
        }
    else:
        focus_block = {"id": focus_id, "error": "нет данных focus", "svg": ""}

    # Compare two symbols on Dist SMA200 / status
    compare_rows = []
    for cid in compare:
        meta = next((m for m in grid if m["id"] == cid), {"id": cid, "kind": "stock", "title": cid, "role": "compare"})
        row = build_symbol(closes, meta, full=False)
        if not row:
            compare_rows.append({"id": cid, "error": "нет данных"})
            continue
        compare_rows.append(
            {
                "id": row["id"],
                "title": row["title"],
                "last": row["last"],
                "ma200": row["ma200"],
                "dist_sma200": row["dist_sma200"],
                "roc37": row["roc37"],
                "vs_ma200": row["vs_ma200"],
                "look": row["look"],
                "bias": row["bias"],
            }
        )

    # Relative compare conclusion
    if len(compare_rows) == 2 and all("dist_sma200" in r for r in compare_rows):
        a, b = compare_rows[0], compare_rows[1]
        da, db = a.get("dist_sma200"), b.get("dist_sma200")
        if da is not None and db is not None:
            if da > db + 1:
                compare_verdict = (
                    f"{a['id']} сильнее относительно своего MA200, чем {b['id']} "
                    f"({_fmt(da)}% vs {_fmt(db)}%). Смотреть {a['id']}, осторожнее с {b['id']}."
                )
            elif db > da + 1:
                compare_verdict = (
                    f"{b['id']} сильнее относительно MA200, чем {a['id']} "
                    f"({_fmt(db)}% vs {_fmt(da)}%). Смотреть {b['id']} против {a['id']}."
                )
            else:
                compare_verdict = (
                    f"{a['id']} и {b['id']} примерно одинаково далеки от MA200 — нет явного лидера силы."
                )
        else:
            compare_verdict = "Недостаточно данных для сравнения."
    else:
        compare_verdict = "Сравнение недоступно."

    above_n = sum(1 for c in cards if c.get("vs_ma200") == "над MA200")
    below_n = sum(1 for c in cards if c.get("vs_ma200") == "под MA200")
    if above_n >= 6:
        breadth = "Широкий risk-on: большинство панели над MA200."
        now_do = "Можно держать экспозицию к рынку/сильным секторам; слабые mid-small не усреднять вслепую. Не ИИР."
    elif below_n >= 6:
        breadth = "Широкий pressure: большинство панели под MA200."
        now_do = "Защита / ОФЗ и качество; акции — только после возврата над MA200. Не ИИР."
    else:
        breadth = "Смешанная панель: часть над MA200, часть под."
        now_do = "Выбирать сильнее индекса (над MA200 + ROC>0), слабые не утяжелять. Не ИИР."

    as_of = max((c.get("as_of") or "") for c in cards) if cards else ""

    # Полные Dist-панели для каждого тикера сетки — чтобы Focus-селект работал без пересборки.
    focus_by_id: dict[str, dict[str, Any]] = {}
    for meta in grid:
        full = build_symbol(closes, meta, full=True)
        if not full:
            continue
        s = full["series"]
        focus_by_id[full["id"]] = {
            "id": full["id"],
            "title": full.get("title"),
            "kind": full.get("kind"),
            "last": full.get("last"),
            "ma200": full.get("ma200"),
            "dist_sma200": full.get("dist_sma200"),
            "vs_ma200": full.get("vs_ma200"),
            "look": full.get("look"),
            "bias": full.get("bias"),
            "avoid": full.get("avoid"),
            "svg": render_focus_svg(
                ticker=full["id"],
                title=str(full.get("title") or full["id"]),
                dates=s["dates"],
                close=s["close"],
                ma200=s["ma200"],
                dist=s["dist_sma200"],
                events=full.get("events") or [],
                as_of=full.get("as_of") or "",
            ),
        }
    if focus_block.get("id") and focus_block.get("svg"):
        focus_by_id[str(focus_block["id"])] = focus_block

    snapshot = [
        {
            "id": c.get("id"),
            "title": c.get("title"),
            "last": c.get("last"),
            "ma200": c.get("ma200"),
            "dist_sma200": c.get("dist_sma200"),
            "roc37": c.get("roc37"),
            "vs_ma200": c.get("vs_ma200"),
            "verdict": (c.get("bias") or "")[:80],
        }
        for c in cards
        if not c.get("error")
    ]

    return {
        "as_of": as_of,
        "source": "MOEX ISS",
        "params": {"ma_fast": SMA_FAST, "ma_slow": SMA_SLOW, "roc": ROC_LEN, "lookback_days": LOOKBACK_DAYS},
        "reading_rules": list(READING_RULES),
        "breadth": breadth,
        "now_do": now_do,
        "focus": focus_block,
        "focus_by_id": focus_by_id,
        "grid": cards,
        "compare": {"pair": list(compare), "rows": compare_rows, "verdict": compare_verdict},
        "snapshot": snapshot,
        "universe": list(grid),
        "disclaimer": (
            "Материал не является индивидуальной инвестиционной рекомендацией (не ИИР). "
            "Breakout/breakdown — простые пересечения Close и SMA200, не полный TA-паттерн."
        ),
    }


def write_indices_stocks_json(payload: dict[str, Any] | None = None) -> Path:
    DERIVED.mkdir(parents=True, exist_ok=True)
    path = DERIVED / "indices_stocks_scan.json"
    data = payload if payload is not None else build_indices_stocks_payload()
    slim = {k: v for k, v in data.items() if k not in {"grid", "focus"}}
    slim["grid_meta"] = [
        {k: c.get(k) for k in ("id", "title", "kind", "vs_ma200", "dist_sma200", "roc37", "look", "bias", "avoid")}
        for c in (data.get("grid") or [])
    ]
    slim["focus_meta"] = {
        k: (data.get("focus") or {}).get(k)
        for k in ("id", "title", "vs_ma200", "dist_sma200", "look", "bias", "avoid")
    }
    path.write_text(json.dumps(slim, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


if __name__ == "__main__":
    p = build_indices_stocks_payload()
    out = write_indices_stocks_json(p)
    print("as_of", p["as_of"], "breadth", p["breadth"], "cards", len(p["grid"]), "→", out)
    for c in p["grid"]:
        print(c.get("id"), c.get("vs_ma200"), "dist", c.get("dist_sma200"), "roc", c.get("roc37"))
