"""Лестница рисков МОЕХ (SBER → YDEX → OZON → VKCO).

Недельные Close TQBR, сшивка YNDX→YDEX, ratio + SMA(40), фазы, SVG StockCharts-style.
"""
from __future__ import annotations

import csv
import json
import math
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
CLEAN = ROOT / "data" / "clean"
DERIVED = ROOT / "data" / "derived"

DEFAULT_TICKERS = ("SBER", "YDEX", "OZON", "VKCO")
PERF_START_DEFAULT = "2024-08-01"
SMA_WEEKS = 40

# Фазовые зоны (гипотеза чтения, не закон). Цвета — StockCharts-like pastel bands.
PHASE_YDEX_SBER = (
    {"from": "2021-01-01", "to": "2021-10-31", "label": "цифровой бум", "color": "#c8e6c9"},
    {"from": "2021-11-01", "to": "2022-02-18", "label": "шум", "color": "#fff9c4"},
    {"from": "2022-02-19", "to": "2022-09-30", "label": "шок 2022", "color": "#ffcdd2"},
    {"from": "2022-10-01", "to": "2024-06-30", "label": "отскок", "color": "#bbdefb"},
    {"from": "2024-07-01", "to": "2099-12-31", "label": "под SMA", "color": "#e0e0e0"},
)

PHASE_OZON_YDEX = (
    {"from": "2021-01-01", "to": "2021-10-31", "label": "претендент", "color": "#c5e1a5"},
    {"from": "2021-11-01", "to": "2022-10-31", "label": "обвал", "color": "#ef9a9a"},
    {"from": "2022-11-01", "to": "2024-06-30", "label": "риск-он", "color": "#90caf9"},
    {"from": "2024-07-01", "to": "2099-12-31", "label": "ничья", "color": "#e0e0e0"},
)

PHASE_VKCO_SBER = (
    {"from": "2021-12-14", "to": "2022-02-18", "label": "взлёт", "color": "#ce93d8"},
    {"from": "2022-02-19", "to": "2022-09-30", "label": "спуск", "color": "#ffab91"},
    {"from": "2022-10-01", "to": "2024-06-30", "label": "малые всплески", "color": "#ffe082"},
    {"from": "2024-07-01", "to": "2099-12-31", "label": "похмелье", "color": "#b0bec5"},
)

READING_RULES = (
    "Все 3 ratio вверх → широкий risk-on вверх по ступеням.",
    "YDEX/SBER вниз, а OZON/YDEX и VKCO/SBER вверх → асимметрия: якорь + точечная спекуляция.",
    "Только верхние ступени растут → ралли неравномерное.",
    "Совет: низкое/сжатое ratio ≠ сигнал покупки; ждать разворот + катализатор.",
    "Оговорка: фазы — гипотеза, не закон; новости одной бумаги ломают ratio.",
)

PERF_COLORS = {
    "SBER": "#1565c0",
    "YDEX": "#2e7d32",
    "OZON": "#ef6c00",
    "VKCO": "#6a1b9a",
}


def _num(value: Any) -> float | None:
    if value in (None, ""):
        return None
    try:
        out = float(value)
    except (TypeError, ValueError):
        return None
    if math.isnan(out) or math.isinf(out):
        return None
    return out


def _iso_week_key(stamp: str) -> tuple[int, int]:
    d = date.fromisoformat(stamp[:10])
    iso = d.isocalendar()
    return int(iso[0]), int(iso[1])


def load_daily_closes(tickers: tuple[str, ...] = DEFAULT_TICKERS) -> dict[str, dict[str, float]]:
    """Дневные close: prices_daily + сшивка YNDX→YDEX. Дивиденды не учитываем."""
    wanted = set(tickers)
    out: dict[str, dict[str, float]] = {t: {} for t in tickers}

    prices = CLEAN / "prices_daily.csv"
    if prices.exists():
        with prices.open(encoding="utf-8", newline="") as handle:
            for row in csv.DictReader(handle):
                ticker = (row.get("ticker") or "").strip()
                if ticker not in wanted:
                    continue
                stamp = (row.get("date") or "")[:10]
                close = _num(row.get("close_adj"))
                if close is None:
                    close = _num(row.get("close"))
                if stamp and close is not None and close > 0:
                    out[ticker][stamp] = close

    # YNDX → YDEX: история до первой даты YDEX, 1:1 (ренейминг, без сплита).
    if "YDEX" in wanted:
        ydex = out["YDEX"]
        first_ydex = min(ydex) if ydex else "9999-99-99"
        legacy = CLEAN / "yndx_legacy_daily.csv"
        if legacy.exists():
            with legacy.open(encoding="utf-8", newline="") as handle:
                for row in csv.DictReader(handle):
                    stamp = (row.get("date") or "")[:10]
                    if not stamp or stamp >= first_ydex:
                        continue
                    close = _num(row.get("close"))
                    if close is not None and close > 0:
                        ydex[stamp] = close

    return out


def to_weekly(daily: dict[str, float]) -> list[tuple[str, float]]:
    """Недельный Close = последнее доступное Close недели (обычно пятница)."""
    buckets: dict[tuple[int, int], tuple[str, float]] = {}
    for stamp in sorted(daily):
        key = _iso_week_key(stamp)
        buckets[key] = (stamp, daily[stamp])
    return [buckets[k] for k in sorted(buckets)]


def sma(values: list[float | None], window: int) -> list[float | None]:
    out: list[float | None] = [None] * len(values)
    buf: list[float] = []
    for i, v in enumerate(values):
        if v is None:
            buf = []
            out[i] = None
            continue
        buf.append(v)
        if len(buf) > window:
            buf.pop(0)
        if len(buf) == window:
            out[i] = sum(buf) / window
    return out


def align_weekly(
    series: dict[str, list[tuple[str, float]]],
    tickers: tuple[str, ...],
    *,
    how: str = "union",
) -> tuple[list[str], dict[str, list[float | None]]]:
    maps: dict[str, dict[str, float]] = {
        t: {d: v for d, v in series.get(t) or []} for t in tickers
    }
    if how == "inner":
        date_set: set[str] | None = None
        for t in tickers:
            keys = set(maps[t])
            date_set = keys if date_set is None else (date_set & keys)
        dates = sorted(date_set or [])
    else:
        date_set2: set[str] = set()
        for t in tickers:
            date_set2.update(maps[t])
        dates = sorted(date_set2)
    aligned = {t: [maps[t].get(d) for d in dates] for t in tickers}
    return dates, aligned


def pair_ratio(
    num_weekly: list[tuple[str, float]],
    den_weekly: list[tuple[str, float]],
) -> tuple[list[str], list[float], list[float | None]]:
    """Ratio только на пересечении недель (без пустого левого хвоста)."""
    den_map = {d: v for d, v in den_weekly}
    dates: list[str] = []
    values: list[float] = []
    for d, a in num_weekly:
        b = den_map.get(d)
        if b is None or b == 0:
            continue
        dates.append(d)
        values.append(a / b)
    return dates, values, sma(values, SMA_WEEKS)  # type: ignore[arg-type]


def phase_at(stamp: str, zones: tuple[dict[str, str], ...]) -> str:
    for z in zones:
        if z["from"] <= stamp <= z["to"]:
            return z["label"]
    return "—"


def refine_phase(base: str, last: float | None, sma_v: float | None, zones_tail: str) -> str:
    """Текущий вердикт: историческая зона + положение относительно SMA40."""
    if last is None:
        return base
    if sma_v is None:
        return base
    if last >= sma_v:
        if base == zones_tail or base in {"под SMA", "ничья", "похмелье"}:
            return f"{base} · выше SMA40"
        return f"{base} · выше SMA40"
    if base == zones_tail:
        return f"{base} · ниже SMA40"
    return f"{base} · ниже SMA40"


def _x_map(i: int, n: int, x0: float, x1: float) -> float:
    if n <= 1:
        return (x0 + x1) / 2
    return x0 + (x1 - x0) * i / (n - 1)


def _y_map(v: float, vmin: float, vmax: float, y0: float, y1: float) -> float:
    if vmax <= vmin:
        return (y0 + y1) / 2
    return y1 - (v - vmin) / (vmax - vmin) * (y1 - y0)


def _fmt(v: float | None, digits: int = 2) -> str:
    if v is None:
        return "—"
    return f"{v:.{digits}f}"


def _escape(text: str) -> str:
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def render_line_chart(
    *,
    title: str,
    dates: list[str],
    lines: list[dict[str, Any]],
    zones: list[dict[str, str]] | None = None,
    last_hline: float | None = None,
    hline_label: str = "last",
    as_of: str,
    width: int = 920,
    height: int = 360,
    y_pad: float = 0.08,
    dual_top: dict[str, Any] | None = None,
) -> str:
    """StockCharts-like SVG: зоны, чёрная/цветные линии, синяя SMA, красный last."""
    margin_l, margin_r, margin_t, margin_b = 58, 72, 36, 42
    if dual_top:
        split = 0.40
        top_y0 = margin_t
        top_y1 = margin_t + (height - margin_t - margin_b) * split - 10
        bot_y0 = top_y1 + 28
        bot_y1 = height - margin_b
    else:
        top_y0 = top_y1 = 0.0
        bot_y0 = margin_t
        bot_y1 = height - margin_b

    x0, x1 = float(margin_l), float(width - margin_r)
    n = len(dates)

    def collect_vals(series_list: list[list[float | None]]) -> list[float]:
        vals: list[float] = []
        for s in series_list:
            for v in s:
                if v is not None:
                    vals.append(v)
        return vals

    parts: list[str] = [
        f'<svg viewBox="0 0 {width} {height}" width="100%" height="{height}" '
        f'class="rl-svg" role="img" aria-label="{_escape(title)}">'
        f'<rect x="0" y="0" width="{width}" height="{height}" fill="#f7f5ef"/>'
        f'<text x="{margin_l}" y="18" class="rl-title">{_escape(title)}</text>'
        f'<text x="{width - margin_r}" y="18" text-anchor="end" class="rl-meta">'
        f"выгрузка { _escape(as_of) }</text>"
    ]

    def draw_panel(
        y_top: float,
        y_bot: float,
        panel_lines: list[dict[str, Any]],
        panel_zones: list[dict[str, str]] | None,
        hline: float | None,
        label_sma: bool,
        hline_tag: str = "last",
        show_x_labels: bool = True,
    ) -> None:
        vals = collect_vals([ln["values"] for ln in panel_lines])
        if hline is not None:
            vals.append(hline)
        if not vals:
            parts.append(
                f'<text x="{(x0+x1)/2}" y="{(y_top+y_bot)/2}" text-anchor="middle" class="rl-meta">нет данных</text>'
            )
            return
        vmin, vmax = min(vals), max(vals)
        span = vmax - vmin or abs(vmax) * 0.05 or 1.0
        vmin -= span * y_pad
        vmax += span * y_pad

        # Phase bands
        if panel_zones and dates:
            d0, d1 = dates[0], dates[-1]
            for z in panel_zones:
                z0 = max(z["from"], d0)
                z1 = min(z["to"], d1)
                if z0 > z1:
                    continue
                # find index bounds
                i0 = next((i for i, d in enumerate(dates) if d >= z0), None)
                i1 = next((i for i, d in enumerate(reversed(dates)) if d <= z1), None)
                if i0 is None or i1 is None:
                    continue
                i1 = n - 1 - i1
                xa = _x_map(i0, n, x0, x1)
                xb = _x_map(i1, n, x0, x1)
                parts.append(
                    f'<rect x="{xa:.1f}" y="{y_top:.1f}" width="{max(xb - xa, 1):.1f}" '
                    f'height="{y_bot - y_top:.1f}" fill="{z["color"]}" fill-opacity="0.45"/>'
                )
                if (xb - xa) >= 48:
                    parts.append(
                        f'<text x="{(xa+xb)/2:.1f}" y="{y_top + 12:.1f}" text-anchor="middle" '
                        f'class="rl-zone">{_escape(z["label"])}</text>'
                    )

        # Frame + grid
        parts.append(
            f'<rect x="{x0}" y="{y_top}" width="{x1-x0}" height="{y_bot-y_top}" '
            f'fill="none" stroke="#bdbdbd" stroke-width="1"/>'
        )
        for frac in (0.25, 0.5, 0.75):
            yy = y_top + (y_bot - y_top) * frac
            parts.append(
                f'<line x1="{x0}" y1="{yy:.1f}" x2="{x1}" y2="{yy:.1f}" '
                f'stroke="#e0e0e0" stroke-width="1"/>'
            )
            gv = vmax - (vmax - vmin) * frac
            parts.append(
                f'<text x="{x0-6}" y="{yy+3:.1f}" text-anchor="end" class="rl-axis">{_fmt(gv)}</text>'
            )
        parts.append(
            f'<text x="{x0-6}" y="{y_top+4:.1f}" text-anchor="end" class="rl-axis">{_fmt(vmax)}</text>'
        )
        parts.append(
            f'<text x="{x0-6}" y="{y_bot:.1f}" text-anchor="end" class="rl-axis">{_fmt(vmin)}</text>'
        )

        # X ticks
        tick_idx = sorted({0, n // 4, n // 2, (3 * n) // 4, n - 1}) if n else []
        for i in tick_idx:
            if i < 0 or i >= n:
                continue
            xx = _x_map(i, n, x0, x1)
            parts.append(
                f'<line x1="{xx:.1f}" y1="{y_bot}" x2="{xx:.1f}" y2="{y_bot+4}" stroke="#9e9e9e"/>'
            )
            if show_x_labels:
                parts.append(
                    f'<text x="{xx:.1f}" y="{y_bot+16}" text-anchor="middle" class="rl-axis">'
                    f"{dates[i][:7]}</text>"
                )

        for ln in panel_lines:
            pts: list[str] = []
            for i, v in enumerate(ln["values"]):
                if v is None:
                    if pts:
                        parts.append(
                            f'<polyline points="{" ".join(pts)}" fill="none" '
                            f'stroke="{ln["color"]}" stroke-width="{ln.get("width", 1.6)}" '
                            f'stroke-dasharray="{ln.get("dash", "none")}" '
                            f'stroke-linejoin="round" stroke-linecap="round"/>'
                        )
                        pts = []
                    continue
                pts.append(f"{_x_map(i, n, x0, x1):.1f},{_y_map(v, vmin, vmax, y_top, y_bot):.1f}")
            if pts:
                parts.append(
                    f'<polyline points="{" ".join(pts)}" fill="none" '
                    f'stroke="{ln["color"]}" stroke-width="{ln.get("width", 1.6)}" '
                    f'stroke-dasharray="{ln.get("dash", "none")}" '
                    f'stroke-linejoin="round" stroke-linecap="round"/>'
                )

        if hline is not None:
            yy = _y_map(hline, vmin, vmax, y_top, y_bot)
            parts.append(
                f'<line x1="{x0}" y1="{yy:.1f}" x2="{x1}" y2="{yy:.1f}" '
                f'stroke="#c62828" stroke-width="1.2" stroke-dasharray="5 4"/>'
            )
            parts.append(
                f'<text x="{x1+4}" y="{yy+3:.1f}" class="rl-last">'
                f"{_escape(hline_tag)} {_fmt(hline)}</text>"
            )

        if label_sma:
            parts.append(
                f'<text x="{x1}" y="{y_top - 4}" text-anchor="end" class="rl-sma-label">'
                f"SMA 40 недель</text>"
            )

    if dual_top:
        draw_panel(
            top_y0,
            top_y1,
            [dual_top],
            None,
            dual_top.get("last"),
            False,
            "last",
            False,  # no x labels on dual top
        )
        parts.append(
            f'<text x="{x1}" y="{top_y1 - 4}" text-anchor="end" class="rl-meta">'
            f'{_escape(str(dual_top.get("panel_label", "цена")))}</text>'
        )
        parts.append(
            f'<text x="{margin_l}" y="{bot_y0 - 6}" class="rl-meta">ratio</text>'
        )

    draw_panel(bot_y0, bot_y1, lines, zones, last_hline, True, hline_label, True)
    parts.append("</svg>")
    # Fix invalid stroke-dasharray="none"
    return "".join(parts).replace('stroke-dasharray="none"', "")


def plain_perf(snapshot_perf: dict[str, float], as_of: str) -> str:
    order = sorted(snapshot_perf.items(), key=lambda kv: kv[1], reverse=True)
    leaders = ", ".join(f"{t} ({v:+.1f}%)" for t, v in order)
    top, bot = order[0], order[-1]
    return (
        f"Perf ladder с 2024-08-01 (недельные Close, выгрузка {as_of}): {leaders}. "
        f"Лидер ступени — {top[0]}, аутсайдер — {bot[0]}. "
        f"Рост верхней ступени сильнее якоря означает, что капитал тянется вверх по риску; "
        f"если SBER обгоняет спекулятивные имена — ротация вниз по лестнице или в «защиту». "
        f"Это сравнение относительной силы от общей даты, а не сигнал «покупать/продавать». "
        f"Дивиденды не учтены; смотрим ценовой risk appetite."
    )


def plain_ratio(
    name: str,
    last: float | None,
    sma_v: float | None,
    phase: str,
    up_means: str,
    down_means: str,
) -> str:
    vs = "нет SMA"
    if last is not None and sma_v is not None:
        vs = "выше SMA40" if last >= sma_v else "ниже SMA40"
    slope_hint = "сжатие/давление на младшей ступени" if vs == "ниже SMA40" else "младшая ступень сильнее якоря"
    return (
        f"Ratio {name}: last {_fmt(last, 3)}, SMA40 {_fmt(sma_v, 3)} ({vs}). "
        f"Текущая фаза чтения: «{phase}». "
        f"Рост ratio значит: {up_means}. "
        f"Падение ratio значит: {down_means}. "
        f"Сейчас {slope_hint}. "
        f"Фазы — рабочая гипотеза разметки истории; одна новость по эмитенту может сломать ratio без смены «режима рынка»."
    )


def verdict_ratio(
    last: float | None,
    sma_v: float | None,
    *,
    above_tip: str,
    below_tip: str,
) -> str:
    """Одна короткая строка под графиком; полная памятка — в JS под «? Памятка»."""
    if last is None or sma_v is None:
        return "Текущая фаза: н/д — нет last/SMA40"
    vs = "выше SMA40" if last >= sma_v else "ниже SMA40"
    tip = above_tip if last >= sma_v else below_tip
    return f"Текущая фаза: {vs} — {tip}"


def verdict_perf(snapshot_perf: dict[str, float]) -> str:
    if not snapshot_perf:
        return "Perf ladder: нет данных"
    order = sorted(snapshot_perf.items(), key=lambda kv: kv[1], reverse=True)
    top, bot = order[0], order[-1]
    return (
        f"Лидер: {top[0]} ({top[1]:+.1f}%), аутсайдер: {bot[0]} ({bot[1]:+.1f}%) "
        f"— относительно 2024-08-01"
    )


def build_risk_ladder_payload(
    *,
    tickers: tuple[str, ...] = DEFAULT_TICKERS,
    perf_start: str = PERF_START_DEFAULT,
) -> dict[str, Any]:
    daily = load_daily_closes(tickers)
    weekly_map = {t: to_weekly(daily.get(t) or {}) for t in tickers}
    # Полная сетка (для JSON) + пересечение для perf без дыр.
    dates, aligned = align_weekly(weekly_map, tickers, how="union")
    perf_dates, perf_aligned = align_weekly(weekly_map, tickers, how="inner")
    perf_dates = [d for d in perf_dates if d >= perf_start]

    # as-of = last date present in any series
    as_of = dates[-1] if dates else date.today().isoformat()
    fetched_candidates = []
    prices = CLEAN / "prices_daily.csv"
    if prices.exists():
        with prices.open(encoding="utf-8", newline="") as handle:
            for row in csv.DictReader(handle):
                if (row.get("ticker") or "") in tickers and row.get("fetched_at"):
                    fetched_candidates.append(row["fetched_at"])
    fetched_at = max(fetched_candidates) if fetched_candidates else as_of
    fetched_label = str(fetched_at)
    try:
        raw = fetched_at.replace("Z", "+00:00")
        dt = datetime.fromisoformat(raw)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        # Europe/Moscow = UTC+3 (без DST)
        msk = dt.astimezone(timezone.utc).timestamp() + 3 * 3600
        fetched_label = datetime.fromtimestamp(msk, tz=timezone.utc).strftime("%d.%m.%Y %H:%M МСК")
    except Exception:
        fetched_label = str(fetched_at).replace("T", " ").replace("Z", " UTC")

    bases: dict[str, float] = {}
    for t in tickers:
        for v in perf_aligned[t]:
            if v is not None:
                bases[t] = float(v)
                break
    perf_series: dict[str, list[float | None]] = {t: [] for t in tickers}
    for i, _d in enumerate(perf_dates):
        for t in tickers:
            v = perf_aligned[t][i]
            b = bases.get(t)
            if v is None or b in (None, 0):
                perf_series[t].append(None)
            else:
                perf_series[t].append((float(v) / b - 1.0) * 100.0)

    snap_perf = {
        t: (perf_series[t][-1] if perf_series[t] and perf_series[t][-1] is not None else float("nan"))
        for t in tickers
    }
    snap_perf = {t: v for t, v in snap_perf.items() if not math.isnan(v)}

    ys_dates, ydex_sber, ydex_sber_sma = pair_ratio(weekly_map["YDEX"], weekly_map["SBER"])
    oy_dates, ozon_ydex, ozon_ydex_sma = pair_ratio(weekly_map["OZON"], weekly_map["YDEX"])
    vs_dates, vkco_sber, vkco_sber_sma = pair_ratio(weekly_map["VKCO"], weekly_map["SBER"])

    def last_valid(seq: list[float | None] | list[float]) -> float | None:
        for v in reversed(seq):
            if v is not None:
                return float(v)
        return None

    ys_last, ys_sma = last_valid(ydex_sber), last_valid(ydex_sber_sma)
    oy_last, oy_sma = last_valid(ozon_ydex), last_valid(ozon_ydex_sma)
    vs_last, vs_sma = last_valid(vkco_sber), last_valid(vkco_sber_sma)
    ys_phase = refine_phase(phase_at(as_of, PHASE_YDEX_SBER), ys_last, ys_sma, "под SMA")
    oy_phase = refine_phase(phase_at(as_of, PHASE_OZON_YDEX), oy_last, oy_sma, "ничья")
    vs_phase = refine_phase(phase_at(as_of, PHASE_VKCO_SBER), vs_last, vs_sma, "похмелье")

    def vs_sma_label(last: float | None, sma_v: float | None) -> str:
        if last is None or sma_v is None:
            return "н/д"
        return "выше SMA" if last >= sma_v else "ниже SMA"

    snapshot = [
        {
            "id": "ydex_sber",
            "label": "YDEX/SBER",
            "last": ys_last,
            "sma40": ys_sma,
            "vs_sma": vs_sma_label(ys_last, ys_sma),
            "phase": ys_phase,
        },
        {
            "id": "ozon_ydex",
            "label": "OZON/YDEX",
            "last": oy_last,
            "sma40": oy_sma,
            "vs_sma": vs_sma_label(oy_last, oy_sma),
            "phase": oy_phase,
        },
        {
            "id": "vkco_sber",
            "label": "VKCO/SBER",
            "last": vs_last,
            "sma40": vs_sma,
            "vs_sma": vs_sma_label(vs_last, vs_sma),
            "phase": vs_phase,
        },
    ]

    # Clip zones to data range for SVG
    def clip_zones(zones: tuple[dict[str, str], ...], d0: str, d1: str) -> list[dict[str, str]]:
        out = []
        for z in zones:
            if z["to"] < d0 or z["from"] > d1:
                continue
            out.append(z)
        return out

    perf_lines = [
        {
            "name": t,
            "values": perf_series[t],
            "color": PERF_COLORS.get(t, "#111"),
            "width": 1.8,
        }
        for t in tickers
    ]
    svg_perf = render_line_chart(
        title="Perf ladder · % от 2024-08-01 · недельный Close",
        dates=perf_dates,
        lines=perf_lines,
        zones=None,
        last_hline=0.0,
        hline_label="0%",
        as_of=as_of,
        height=380,
    )

    svg_ys = render_line_chart(
        title="Ratio YDEX/SBER · SMA 40 недель",
        dates=ys_dates,
        lines=[
            {"name": "ratio", "values": ydex_sber, "color": "#111", "width": 1.7},
            {
                "name": "sma40",
                "values": ydex_sber_sma,
                "color": "#1565c0",
                "width": 1.5,
            },
        ],
        zones=clip_zones(PHASE_YDEX_SBER, ys_dates[0], ys_dates[-1]) if ys_dates else [],
        last_hline=ys_last,
        as_of=as_of,
    )

    svg_oy = render_line_chart(
        title="Ratio OZON/YDEX · SMA 40 недель",
        dates=oy_dates,
        lines=[
            {"name": "ratio", "values": ozon_ydex, "color": "#111", "width": 1.7},
            {
                "name": "sma40",
                "values": ozon_ydex_sma,
                "color": "#1565c0",
                "width": 1.5,
            },
        ],
        zones=clip_zones(PHASE_OZON_YDEX, oy_dates[0], oy_dates[-1]) if oy_dates else [],
        last_hline=oy_last,
        as_of=as_of,
    )

    # Dual: VKCO price top + ratio bottom (цена на тех же датах, что ratio)
    vk_map = {d: v for d, v in weekly_map["VKCO"]}
    vk_price = [vk_map.get(d) for d in vs_dates]
    vk_last_price = last_valid(vk_price)
    svg_vs = render_line_chart(
        title="VKCO / SBER · dual: цена VKCO + ratio · SMA 40 недель",
        dates=vs_dates,
        lines=[
            {"name": "ratio", "values": vkco_sber, "color": "#111", "width": 1.7},
            {
                "name": "sma40",
                "values": vkco_sber_sma,
                "color": "#1565c0",
                "width": 1.5,
            },
        ],
        zones=clip_zones(PHASE_VKCO_SBER, vs_dates[0], vs_dates[-1]) if vs_dates else [],
        last_hline=vs_last,
        as_of=as_of,
        height=460,
        dual_top={
            "name": "VKCO",
            "values": vk_price,
            "color": "#6a1b9a",
            "width": 1.5,
            "last": vk_last_price,
            "panel_label": "цена VKCO",
        },
    )

    ordered_perf = sorted(snap_perf.items(), key=lambda kv: kv[1], reverse=True)
    top_t = ordered_perf[0][0] if ordered_perf else "—"
    bot_t = ordered_perf[-1][0] if ordered_perf else "—"

    def guide_ratio(
        name: str,
        last: float | None,
        sma_v: float | None,
        *,
        up_bias: str,
        down_bias: str,
        up_avoid: str,
        down_avoid: str,
    ) -> dict[str, str]:
        above = last is not None and sma_v is not None and last >= sma_v
        if above:
            return {
                "look": f"Чёрная линия {name} над синей SMA40 → младшая ступень сильнее.",
                "bias": up_bias,
                "avoid": up_avoid,
            }
        return {
            "look": f"Чёрная линия {name} под синей SMA40 → младшая ступень слабее / сжата.",
            "bias": down_bias,
            "avoid": down_avoid,
        }

    g_ys = guide_ratio(
        "YDEX/SBER",
        ys_last,
        ys_sma,
        up_bias="Смотреть платформы/цифру (YDEX и аналоги), не только банк-якорь.",
        down_bias="Ближе к якорю SBER / финсектору; YDEX не догонять «на слабости» без катализатора.",
        up_avoid="Не покупать YDEX только потому что ratio высоко — нужен разворот+новость.",
        down_avoid="Не шортить платформу вслепую: низкое ratio ≠ автоматическая покупка.",
    )
    g_oy = guide_ratio(
        "OZON/YDEX",
        oy_last,
        oy_sma,
        up_bias="Смотреть крупный risk-growth (OZON и аналоги ступени III).",
        down_bias="Держать акцент на платформе (YDEX), OZON не утяжелять.",
        up_avoid="Не заваливать портфель одним OZON — это уже выше по риску, чем якорь.",
        down_avoid="Не ловить падение OZON без разворота ratio над SMA40.",
    )
    g_vs = guide_ratio(
        "VKCO/SBER",
        vs_last,
        vs_sma,
        up_bias="Только небольшая доля на высокую бету (VKCO) — спекулятивный слой.",
        down_bias="Спекуляцию сжать; база — SBER/якорь, не «собирать VKCO на дне».",
        up_avoid="Не делать VKCO ядром портфеля — ступень IV быстро остывает.",
        down_avoid="Не усреднять VKCO на «похмелье» без катализатора и разворота.",
    )

    charts = [
        {
            "id": "perf",
            "title": "1) Perf ladder",
            "svg": svg_perf,
            "verdict": verdict_perf(snap_perf),
            "plain": plain_perf(snap_perf, as_of),
            "legend": [
                {"ticker": t, "color": PERF_COLORS[t], "last_pct": snap_perf.get(t)}
                for t in tickers
            ],
            "look": "Кто выше нуля и лидирует с 2024-08-01 — туда сейчас течёт относительная сила.",
            "bias": f"Сегмент-лидер сейчас: {top_t}. Аутсайдер: {bot_t}. Смотреть лидера лестницы, не всех сразу.",
            "avoid": f"Не усреднять аутсайдера ({bot_t}) только из‑за отставания — это не сигнал покупки.",
        },
        {
            "id": "ydex_sber",
            "title": "2) Ratio YDEX/SBER",
            "svg": svg_ys,
            "verdict": verdict_ratio(
                ys_last,
                ys_sma,
                above_tip="платформа YDEX сильнее якоря SBER",
                below_tip="якорь SBER сильнее YDEX",
            ),
            "plain": plain_ratio(
                "YDEX/SBER",
                ys_last,
                ys_sma,
                ys_phase,
                "цифровая платформа сильнее банковского якоря — капитал поднимается на ступень II",
                "якорь (SBER) сильнее YDEX — сжатие средней ступени риска",
            ),
            **g_ys,
        },
        {
            "id": "ozon_ydex",
            "title": "3) Ratio OZON/YDEX",
            "svg": svg_oy,
            "verdict": verdict_ratio(
                oy_last,
                oy_sma,
                above_tip="OZON обгоняет платформу YDEX",
                below_tip="платформа YDEX сильнее OZON",
            ),
            "plain": plain_ratio(
                "OZON/YDEX",
                oy_last,
                oy_sma,
                oy_phase,
                "крупный risk-growth (OZON) обгоняет платформу — ступень III в risk-on",
                "платформа сильнее OZON — претендент отстаёт или идёт delever risk",
            ),
            **g_oy,
        },
        {
            "id": "vkco_sber",
            "title": "4) Ratio VKCO/SBER (+ цена VKCO)",
            "svg": svg_vs,
            "verdict": verdict_ratio(
                vs_last,
                vs_sma,
                above_tip="спекулятивный слой VKCO сильнее якоря SBER",
                below_tip="якорь SBER сильнее VKCO",
            ),
            "plain": plain_ratio(
                "VKCO/SBER",
                vs_last,
                vs_sma,
                vs_phase,
                "розничная спекуляция/высокая бета сильнее якоря — ступень IV активна",
                "якорь доминирует — спекулятивный слой сжат (часто «похмелье» после всплесков)",
            ),
            **g_vs,
        },
    ]

    annotations = {
        "ydex_sber": list(PHASE_YDEX_SBER),
        "ozon_ydex": list(PHASE_OZON_YDEX),
        "vkco_sber": list(PHASE_VKCO_SBER),
    }

    payload: dict[str, Any] = {
        "as_of": as_of,
        "fetched_at": fetched_at,
        "fetched_at_label": fetched_label,
        "perf_start": perf_start,
        "sma_weeks": SMA_WEEKS,
        "board": "TQBR",
        "source": "MOEX ISS",
        "tickers": list(tickers),
        "stitch": {"YDEX": "YNDX history until first YDEX session (1:1 rename)"},
        "reading_rules": list(READING_RULES),
        "snapshot": snapshot,
        "charts": charts,
        "series": {
            "weekly_dates": dates,
            "weekly_close": {t: aligned[t] for t in tickers},
            "perf_dates": perf_dates,
            "perf_pct": perf_series,
            "ratios": {
                "ydex_sber": {
                    "dates": ys_dates,
                    "values": ydex_sber,
                    "sma40": ydex_sber_sma,
                },
                "ozon_ydex": {
                    "dates": oy_dates,
                    "values": ozon_ydex,
                    "sma40": ozon_ydex_sma,
                },
                "vkco_sber": {
                    "dates": vs_dates,
                    "values": vkco_sber,
                    "sma40": vkco_sber_sma,
                },
            },
        },
        "annotations": annotations,
        "disclaimer": (
            "Материал не является индивидуальной инвестиционной рекомендацией (не ИИР). "
            "Фазы — гипотеза разметки ротации риска, не торговый сигнал."
        ),
        "note": (
            "Недельные закрытия TQBR (последний Close недели). Дивиденды не учтены. "
            "Сплиты/консолидации — через close_adj/pipeline SHARE_SPLITS при наличии."
        ),
    }
    return payload


def write_risk_ladder_json(payload: dict[str, Any] | None = None) -> Path:
    """Пишет series + annotations (+ snapshot/plain без тяжёлых SVG) для пересборки графиков."""
    DERIVED.mkdir(parents=True, exist_ok=True)
    path = DERIVED / "risk_ladder.json"
    data = payload if payload is not None else build_risk_ladder_payload()
    slim = {
        "as_of": data.get("as_of"),
        "fetched_at": data.get("fetched_at"),
        "fetched_at_label": data.get("fetched_at_label"),
        "perf_start": data.get("perf_start"),
        "sma_weeks": data.get("sma_weeks"),
        "board": data.get("board"),
        "source": data.get("source"),
        "tickers": data.get("tickers"),
        "stitch": data.get("stitch"),
        "reading_rules": data.get("reading_rules"),
        "snapshot": data.get("snapshot"),
        "annotations": data.get("annotations"),
        "series": data.get("series"),
        "charts_meta": [
            {
                "id": c.get("id"),
                "title": c.get("title"),
                "verdict": c.get("verdict"),
                "plain": c.get("plain"),
                "legend": c.get("legend"),
                "look": c.get("look"),
                "bias": c.get("bias"),
                "avoid": c.get("avoid"),
            }
            for c in (data.get("charts") or [])
        ],
        "disclaimer": data.get("disclaimer"),
        "note": data.get("note"),
    }
    path.write_text(json.dumps(slim, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


if __name__ == "__main__":
    p = build_risk_ladder_payload()
    out = write_risk_ladder_json(p)
    print(
        "as_of",
        p["as_of"],
        "snapshot",
        [(r["label"], r["last"], r["sma40"], r["phase"]) for r in p["snapshot"]],
        "→",
        out,
    )
