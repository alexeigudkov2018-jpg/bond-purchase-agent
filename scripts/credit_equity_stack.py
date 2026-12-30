"""Кредит vs акции, наш стек для рынка РФ: IMOEX + прокси спредов ВДО/IG.

Прокси (не OAS ICE/BofA):
  HY stress ≈ RGBITR / RUCBHYTR  (рост = ВДО слабее ОФЗ = widening/stress)
  IG stress ≈ RGBITR / RUCBTRNS  (рост = корп. IG слабее ОФЗ = widening/stress)

Сверху вниз: IMOEX+SMA200 → HY-прокси → IG-прокси → ВДО/junk risk (RUCBHYTR + ratio к ОФЗ).
Пояснения и вердикт сразу; панель 4 — аналог JNK / JNK:IEF с выводами risk ON/OFF.
"""
from __future__ import annotations

import csv
import json
import math
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
CLEAN = ROOT / "data" / "clean"
DERIVED = ROOT / "data" / "derived"

SMA_EQ = 200
SMA_SPREAD = 60
LOOKBACK_TREND = 60  # торговых дней для наклона «сужение/расширение»

READING_RULES = (
    "IMOEX выше SMA200 и оба спред-прокси падают (сужаются) → risk-on: акции + кредит в режиме уверенности.",
    "IMOEX растёт, а спреды расширяются → ралли акций без поддержки кредита (хрупкий risk-on).",
    "Спреды сужаются, а IMOEX под SMA200 → кредит уже «дышит», акции ещё догоняют (часто ранняя фаза).",
    "Оба спреда расширяются + IMOEX под SMA → risk-off / stress: не путать с точечной покупкой.",
    "ВДО (RUCBHYTR) — индикатор риска как JNK: деньги уходят из «мусора» при risk-off и возвращаются при risk-on.",
    "Панель 4: RUCBHYTR под SMA200 + ratio RUCBHYTR/RGBITR под SMA200 → continuation risk-off; пробой верха отскока → risk-on.",
    "Прокси ≠ настоящий OAS: это относительная сила TR-индексов МОЕХ; новости эмитента ломают ряд.",
)

JUNK_SMA = 200
JUNK_LOOKBACK = 280  # ~1.1 года на dual-панели как у JNK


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


def _escape(text: str) -> str:
    return (
        str(text)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def _fmt(v: float | None, digits: int = 2) -> str:
    if v is None:
        return "—"
    return f"{v:.{digits}f}"


def load_closes(*paths: Path) -> dict[str, dict[str, float]]:
    out: dict[str, dict[str, float]] = {}
    for path in paths:
        if not path.exists():
            continue
        with path.open(encoding="utf-8", newline="") as handle:
            for row in csv.DictReader(handle):
                key = (row.get("index") or row.get("ticker") or "").strip()
                stamp = (row.get("date") or "")[:10]
                close = _num(row.get("close"))
                if not key or not stamp or close is None or close <= 0:
                    continue
                out.setdefault(key, {})[stamp] = close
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


def last_valid(seq: list[float | None] | list[float]) -> float | None:
    for v in reversed(seq):
        if v is not None:
            return float(v)
    return None


def align_ratio(
    num: dict[str, float], den: dict[str, float]
) -> tuple[list[str], list[float]]:
    out_d: list[str] = []
    out_v: list[float] = []
    for d in sorted(set(num) & set(den)):
        b = den[d]
        if not b:
            continue
        out_d.append(d)
        out_v.append(num[d] / b)
    return out_d, out_v


def rebase(values: list[float], base: float = 100.0) -> list[float]:
    if not values or values[0] == 0:
        return values
    k = base / values[0]
    return [v * k for v in values]


def slope_pct(values: list[float | None], lookback: int) -> float | None:
    clean = [v for v in values if v is not None]
    if len(clean) < lookback + 1:
        return None
    a, b = clean[-(lookback + 1)], clean[-1]
    if a == 0:
        return None
    return (b / a - 1.0) * 100.0


def detect_regimes(
    dates: list[str], values: list[float], *, min_len: int = 25
) -> list[dict[str, Any]]:
    """Простые режимы по 60d наклону: сужение / расширение."""
    if len(values) < LOOKBACK_TREND + 5:
        return []
    labels: list[str] = ["flat"] * len(values)
    for i in range(LOOKBACK_TREND, len(values)):
        a, b = values[i - LOOKBACK_TREND], values[i]
        chg = (b / a - 1.0) if a else 0.0
        if chg <= -0.02:
            labels[i] = "narrow"
        elif chg >= 0.02:
            labels[i] = "wide"
        else:
            labels[i] = "flat"

    regimes: list[dict[str, Any]] = []
    i = LOOKBACK_TREND
    while i < len(labels):
        kind = labels[i]
        j = i
        while j < len(labels) and labels[j] == kind:
            j += 1
        if kind != "flat" and (j - i) >= min_len:
            regimes.append(
                {
                    "from": dates[i],
                    "to": dates[j - 1],
                    "kind": kind,
                    "label": "сужение (уверенность)" if kind == "narrow" else "расширение (стресс)",
                    "color": "#bbdefb" if kind == "narrow" else "#f8bbd0",
                }
            )
        i = j
    return regimes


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
    zones: list[dict[str, Any]] | None,
    last: float | None,
    as_of: str,
    width: int = 960,
    height: int = 280,
    arrows: list[dict[str, Any]] | None = None,
) -> str:
    margin_l, margin_r, margin_t, margin_b = 58, 78, 40, 36
    x0, x1 = float(margin_l), float(width - margin_r)
    y0, y1 = float(margin_t), float(height - margin_b)
    n = len(dates)
    vals: list[float] = []
    for ln in lines:
        for v in ln["values"]:
            if v is not None:
                vals.append(float(v))
    if last is not None:
        vals.append(last)
    if not vals:
        return f'<svg viewBox="0 0 {width} {height}" class="ce-svg"><text x="20" y="40">нет данных</text></svg>'
    vmin, vmax = min(vals), max(vals)
    span = vmax - vmin or abs(vmax) * 0.05 or 1.0
    vmin -= span * 0.08
    vmax += span * 0.08

    parts = [
        f'<svg viewBox="0 0 {width} {height}" width="100%" height="{height}" '
        f'class="ce-svg" role="img" aria-label="{_escape(title)}">'
        f'<rect width="{width}" height="{height}" fill="#f7f5ef"/>'
        f'<text x="{margin_l}" y="16" class="ce-title">{_escape(title)}</text>'
        f'<text x="{margin_l}" y="30" class="ce-sub">{_escape(subtitle)}</text>'
        f'<text x="{width - margin_r}" y="16" text-anchor="end" class="ce-meta">выгрузка {_escape(as_of)}</text>',
    ]

    if zones:
        # Подписи только у последних режимов — иначе старая зона спорит с текущим вердиктом.
        label_from = max(0, len(zones) - 3)
        for zi, z in enumerate(zones):
            d0, d1 = dates[0], dates[-1]
            z0, z1 = max(z["from"], d0), min(z["to"], d1)
            if z0 > z1:
                continue
            i0 = next((i for i, d in enumerate(dates) if d >= z0), None)
            i1r = next((i for i, d in enumerate(reversed(dates)) if d <= z1), None)
            if i0 is None or i1r is None:
                continue
            i1 = n - 1 - i1r
            xa, xb = _x_map(i0, n, x0, x1), _x_map(i1, n, x0, x1)
            parts.append(
                f'<rect x="{xa:.1f}" y="{y0:.1f}" width="{max(xb - xa, 1):.1f}" '
                f'height="{y1 - y0:.1f}" fill="{z["color"]}" fill-opacity="0.35"/>'
            )
            if zi >= label_from and (xb - xa) >= 70:
                short = "сужение" if z.get("kind") == "narrow" else "стресс" if z.get("kind") == "wide" else z["label"]
                parts.append(
                    f'<text x="{(xa + xb) / 2:.1f}" y="{y0 + 12:.1f}" text-anchor="middle" '
                    f'class="ce-zone">{_escape(short)}</text>'
                )

    parts.append(
        f'<rect x="{x0}" y="{y0}" width="{x1 - x0}" height="{y1 - y0}" fill="none" stroke="#bdbdbd"/>'
    )
    for frac in (0.25, 0.5, 0.75):
        yy = y0 + (y1 - y0) * frac
        gv = vmax - (vmax - vmin) * frac
        parts.append(f'<line x1="{x0}" y1="{yy:.1f}" x2="{x1}" y2="{yy:.1f}" stroke="#e0e0e0"/>')
        parts.append(
            f'<text x="{x0 - 6}" y="{yy + 3:.1f}" text-anchor="end" class="ce-axis">{_fmt(gv)}</text>'
        )
    parts.append(
        f'<text x="{x0 - 6}" y="{y0 + 4:.1f}" text-anchor="end" class="ce-axis">{_fmt(vmax)}</text>'
    )
    parts.append(
        f'<text x="{x0 - 6}" y="{y1:.1f}" text-anchor="end" class="ce-axis">{_fmt(vmin)}</text>'
    )

    tick_idx = sorted({0, n // 4, n // 2, (3 * n) // 4, n - 1}) if n else []
    for i in tick_idx:
        xx = _x_map(i, n, x0, x1)
        parts.append(f'<line x1="{xx:.1f}" y1="{y1}" x2="{xx:.1f}" y2="{y1 + 4}" stroke="#9e9e9e"/>')
        parts.append(
            f'<text x="{xx:.1f}" y="{y1 + 16}" text-anchor="middle" class="ce-axis">{dates[i][:7]}</text>'
        )

    for ln in lines:
        pts: list[str] = []
        for i, v in enumerate(ln["values"]):
            if v is None:
                if pts:
                    dash = ln.get("dash")
                    dash_attr = f' stroke-dasharray="{dash}"' if dash else ""
                    parts.append(
                        f'<polyline points="{" ".join(pts)}" fill="none" stroke="{ln["color"]}" '
                        f'stroke-width="{ln.get("width", 1.6)}"{dash_attr} '
                        f'stroke-linejoin="round"/>'
                    )
                    pts = []
                continue
            pts.append(f"{_x_map(i, n, x0, x1):.1f},{_y_map(float(v), vmin, vmax, y0, y1):.1f}")
        if pts:
            dash = ln.get("dash")
            dash_attr = f' stroke-dasharray="{dash}"' if dash else ""
            parts.append(
                f'<polyline points="{" ".join(pts)}" fill="none" stroke="{ln["color"]}" '
                f'stroke-width="{ln.get("width", 1.6)}"{dash_attr} stroke-linejoin="round"/>'
            )

    # Trend arrows for last 2 regimes of opposite kinds
    if arrows:
        for ar in arrows[-4:]:
            i0 = next((i for i, d in enumerate(dates) if d >= ar["from"]), None)
            i1 = next((i for i, d in enumerate(reversed(dates)) if d <= ar["to"]), None)
            if i0 is None or i1 is None:
                continue
            i1 = n - 1 - i1
            mid = (i0 + i1) // 2
            v = lines[0]["values"][mid] if lines and mid < len(lines[0]["values"]) else None
            if v is None:
                continue
            xx = _x_map(mid, n, x0, x1)
            yy = _y_map(float(v), vmin, vmax, y0, y1)
            if ar["kind"] == "narrow":
                # blue down arrow
                parts.append(
                    f'<path d="M{xx:.1f},{yy - 28:.1f} L{xx:.1f},{yy - 8:.1f}" stroke="#1565c0" stroke-width="2"/>'
                    f'<path d="M{xx - 5:.1f},{yy - 14:.1f} L{xx:.1f},{yy - 8:.1f} L{xx + 5:.1f},{yy - 14:.1f}" '
                    f'fill="none" stroke="#1565c0" stroke-width="2"/>'
                )
                parts.append(
                    f'<text x="{xx:.1f}" y="{yy - 32:.1f}" text-anchor="middle" class="ce-arrow-n">'
                    f"сужение</text>"
                )
            else:
                parts.append(
                    f'<path d="M{xx:.1f},{yy + 8:.1f} L{xx:.1f},{yy + 28:.1f}" stroke="#c2185b" '
                    f'stroke-width="2" stroke-dasharray="3 2"/>'
                    f'<path d="M{xx - 5:.1f},{yy + 14:.1f} L{xx:.1f},{yy + 8:.1f} L{xx + 5:.1f},{yy + 14:.1f}" '
                    f'fill="none" stroke="#c2185b" stroke-width="2" stroke-dasharray="3 2"/>'
                )
                parts.append(
                    f'<text x="{xx:.1f}" y="{yy + 40:.1f}" text-anchor="middle" class="ce-arrow-w">'
                    f"стресс</text>"
                )

    if last is not None:
        yy = _y_map(last, vmin, vmax, y0, y1)
        parts.append(
            f'<line x1="{x0}" y1="{yy:.1f}" x2="{x1}" y2="{yy:.1f}" stroke="#c62828" '
            f'stroke-width="1.2" stroke-dasharray="5 4"/>'
        )
        parts.append(
            f'<rect x="{x1 + 2}" y="{yy - 9:.1f}" width="68" height="16" fill="#c62828" rx="2"/>'
            f'<text x="{x1 + 36}" y="{yy + 3:.1f}" text-anchor="middle" class="ce-last-box">'
            f"last {_fmt(last)}</text>"
        )

    parts.append("</svg>")
    return "".join(parts)


def build_junk_risk_block(
    hy_map: dict[str, float],
    ofz_map: dict[str, float],
    *,
    as_of: str,
) -> dict[str, Any] | None:
    """Аналог JNK + JNK:IEF для РФ: RUCBHYTR и RUCBHYTR/RGBITR."""
    dates_full = [d for d in sorted(set(hy_map) & set(ofz_map)) if ofz_map.get(d)]
    if len(dates_full) < JUNK_SMA + 30:
        return None

    close_full = [hy_map[d] for d in dates_full]
    ratio_full = [hy_map[d] / ofz_map[d] for d in dates_full]

    sma_px = sma(close_full, JUNK_SMA)  # type: ignore[arg-type]
    sma_rt = sma(ratio_full, JUNK_SMA)  # type: ignore[arg-type]

    # display window
    disp_n = min(JUNK_LOOKBACK, len(dates_full))
    dates = dates_full[-disp_n:]
    close = close_full[-disp_n:]
    ratio = ratio_full[-disp_n:]
    ma_px = sma_px[-disp_n:]
    ma_rt = sma_rt[-disp_n:]

    last_px = close[-1]
    last_ma = last_valid(ma_px)
    last_rt = ratio[-1]
    last_rt_ma = last_valid(ma_rt)
    below_sma = last_ma is not None and last_px < last_ma
    ratio_below = last_rt_ma is not None and last_rt < last_rt_ma

    # YTD / year change for author-style narrative
    year = (as_of or dates[-1])[:4]
    ytd_idx = next((i for i, d in enumerate(dates) if d.startswith(year)), 0)
    ytd_from = close[ytd_idx] if close[ytd_idx] else close[0]
    ytd_chg = ((last_px / ytd_from) - 1.0) * 100.0 if ytd_from else 0.0

    # Уровни как у автора: recent consolidation high/low после снижения («флаг»)
    flag = close[-60:] if len(close) >= 60 else close[:]
    flag_high = max(flag)
    flag_low = min(flag)
    recent = close[-15:]
    support = min(recent)
    resistance = max(close[-25:]) if len(close) >= 25 else flag_high

    broke_support = last_px <= support * 1.002 and last_px < flag_high
    near_low = last_px <= flag_low * 1.01
    risk_off_level = round(support, 2)
    risk_on_level = round(resistance, 2)

    ytd_phrase = (
        f"с начала {year} индекс ВДО {_fmt(ytd_chg, 1)}%"
        if ytd_chg < -0.5
        else f"с начала {year} индекс ВДО около нуля ({_fmt(ytd_chg, 1)}%)"
        if abs(ytd_chg) <= 0.5
        else f"с начала {year} индекс ВДО {_fmt(ytd_chg, 1)}%"
    )

    if below_sma and (broke_support or near_low) and ratio_below:
        mode = "risk_off"
        mode_title = "Risk OFF продолжается"
        author = (
            f"Индикатор падения на рынке облигаций продолжает снижаться. "
            f"ВДО (RUCBHYTR) — аналог JNK: наиболее рискованный слой кредита, ближайший к дефолту. "
            f"Деньги уходят из ВДО, когда трейдеры избегают риска, и возвращаются при risk-on. "
            f"Уход из «мусора» виден весь год ({ytd_phrase}), и тенденция сохраняется: "
            f"last {_fmt(last_px)} под SMA200 ({_fmt(last_ma)}). "
            f"После снижения сформировался восходящий отскок/флаг; удержание/пробой поддержки "
            f"~{_fmt(risk_off_level)} сигнализирует продолжение падения и подтверждает risk-off. "
            f"Снизу ratio RUCBHYTR/RGBITR (как JNK:IEF) = {_fmt(last_rt, 3)} под SMA200 "
            f"({_fmt(last_rt_ma, 3)}) — ВДО слабее ОФЗ. Возврат risk-on ждали бы выше "
            f"~{_fmt(risk_on_level)}. Не ИИР."
        )
    elif below_sma and ratio_below:
        mode = "risk_off"
        mode_title = "Risk OFF (под SMA200)"
        author = (
            f"Индикатор «мусорного» кредита РФ (RUCBHYTR, аналог JNK) в режиме risk-off: "
            f"{ytd_phrase}; last {_fmt(last_px)} под SMA200 ({_fmt(last_ma)}). "
            f"ВДО — самый рискованный кредит: поток уходит в ОФЗ/качество, когда рынок избегает риска. "
            f"Ratio RUCBHYTR/RGBITR (как JNK:IEF) = {_fmt(last_rt, 3)} тоже под SMA200 "
            f"({_fmt(last_rt_ma, 3)}) — подтверждение flight-to-quality. "
            f"Пока нет закрепления выше ~{_fmt(risk_on_level)}, говорить о возврате risk-on рано; "
            f"пробой ниже ~{_fmt(risk_off_level)} усилил бы продолжение снижения. Не ИИР."
        )
    elif (not below_sma) and (not ratio_below):
        mode = "risk_on"
        mode_title = "Risk ON по ВДО"
        author = (
            f"RUCBHYTR над SMA200 и ratio RUCBHYTR/RGBITR над SMA200 — деньги снова принимают риск в ВДО "
            f"({ytd_phrase}). Это ближе к risk-on по кредитному индикатору (как JNK выше тренда "
            f"и сильнее Treasuries). Слом ниже SMA200 / {_fmt(risk_off_level)} вернул бы режим "
            f"избегания риска. Не ИИР."
        )
    else:
        mode = "mixed"
        mode_title = "Смешанный сигнал ВДО"
        author = (
            f"Цена ВДО и ratio к ОФЗ дают разные сигналы ({ytd_phrase}; цена "
            f"{'под' if below_sma else 'над'} SMA200, ratio {'под' if ratio_below else 'над'} SMA200). "
            f"Ждать согласия двух панелей: risk-off = оба под SMA; risk-on = оба над. "
            f"Ключевые уровни: поддержка ~{_fmt(risk_off_level)}, возврат risk-on ~{_fmt(risk_on_level)}. Не ИИР."
        )

    # SVG dual
    width, height = 960, 440
    margin_l, margin_r, margin_t, margin_b = 56, 78, 40, 30
    split = 0.55
    top0 = margin_t
    top1 = margin_t + (height - margin_t - margin_b) * split - 10
    bot0 = top1 + 26
    bot1 = height - margin_b
    x0, x1 = float(margin_l), float(width - margin_r)
    n = len(dates)

    parts = [
        f'<svg viewBox="0 0 {width} {height}" width="100%" height="{height}" class="ce-svg ce-junk-svg" '
        f'role="img" aria-label="RUCBHYTR junk risk">'
        f'<rect width="{width}" height="{height}" fill="#f7f5ef"/>'
        f'<text x="{margin_l}" y="16" class="ce-title">4) ВДО как индикатор риска · RUCBHYTR (аналог JNK)</text>'
        f'<text x="{margin_l}" y="30" class="ce-sub">Close + SMA200 · уровни risk OFF / risk ON · снизу ratio к ОФЗ (как JNK:IEF)</text>'
        f'<text x="{width - margin_r}" y="16" text-anchor="end" class="ce-meta">выгрузка {_escape(as_of)}</text>',
    ]

    def draw_panel(
        y_top: float,
        y_bot: float,
        lines: list[dict[str, Any]],
        *,
        hlines: list[tuple[float, str, str]] | None = None,
        last_v: float | None = None,
        show_x: bool = False,
    ) -> None:
        vals: list[float] = []
        for ln in lines:
            for v in ln["values"]:
                if v is not None:
                    vals.append(float(v))
        if hlines:
            vals.extend(h for h, _, _ in hlines)
        if last_v is not None:
            vals.append(last_v)
        if not vals:
            return
        vmin, vmax = min(vals), max(vals)
        span = vmax - vmin or abs(vmax) * 0.05 or 1.0
        vmin -= span * 0.1
        vmax += span * 0.12
        parts.append(
            f'<rect x="{x0}" y="{y_top}" width="{x1-x0}" height="{y_bot-y_top}" fill="none" stroke="#bdbdbd"/>'
        )
        for frac in (0.25, 0.5, 0.75):
            yy = y_top + (y_bot - y_top) * frac
            gv = vmax - (vmax - vmin) * frac
            parts.append(f'<line x1="{x0}" y1="{yy:.1f}" x2="{x1}" y2="{yy:.1f}" stroke="#e8e4da"/>')
            parts.append(
                f'<text x="{x0-6}" y="{yy+3:.1f}" text-anchor="end" class="ce-axis">{_fmt(gv)}</text>'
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
        if hlines:
            for hv, label, col in hlines:
                yy = _y_map(hv, vmin, vmax, y_top, y_bot)
                parts.append(
                    f'<line x1="{x0}" y1="{yy:.1f}" x2="{x1}" y2="{yy:.1f}" stroke="{col}" '
                    f'stroke-width="1.2" stroke-dasharray="4 3"/>'
                )
                parts.append(
                    f'<text x="{x0 + 4}" y="{yy - 4:.1f}" class="ce-zone" fill="{col}">{_escape(label)}</text>'
                )
        if last_v is not None:
            yy = _y_map(last_v, vmin, vmax, y_top, y_bot)
            parts.append(
                f'<line x1="{x0}" y1="{yy:.1f}" x2="{x1}" y2="{yy:.1f}" stroke="#c62828" '
                f'stroke-dasharray="5 4" stroke-width="1.1"/>'
            )
            parts.append(
                f'<rect x="{x1+2}" y="{yy-9:.1f}" width="68" height="16" fill="#c62828" rx="2"/>'
                f'<text x="{x1+36}" y="{yy+3:.1f}" text-anchor="middle" class="ce-last-box">last {_fmt(last_v)}</text>'
            )
        if show_x:
            for i in sorted({0, n // 4, n // 2, (3 * n) // 4, n - 1}):
                xx = _x_map(i, n, x0, x1)
                parts.append(
                    f'<text x="{xx:.1f}" y="{y_bot + 14}" text-anchor="middle" class="ce-axis">{dates[i][:7]}</text>'
                )

    draw_panel(
        top0,
        top1,
        [
            {"values": close, "color": "#111", "width": 1.7},
            {"values": ma_px, "color": "#9e9e9e", "width": 1.5},
        ],
        hlines=[
            (risk_off_level, f"ниже {_fmt(risk_off_level)} → continuation risk OFF", "#c2185b"),
            (risk_on_level, f"выше {_fmt(risk_on_level)} → return risk ON", "#ad1457"),
        ],
        last_v=last_px,
        show_x=False,
    )
    parts.append(
        f'<text x="{margin_l}" y="{bot0 - 8}" class="ce-sub">'
        f'RUCBHYTR / RGBITR (как JNK:IEF) · last {_fmt(last_rt, 3)} · '
        f'{"ВДО слабее ОФЗ" if ratio_below else "ВДО сильнее/держит ОФЗ"}</text>'
    )
    draw_panel(
        bot0,
        bot1,
        [
            {"values": ratio, "color": "#0d47a1", "width": 1.6},
            {"values": ma_rt, "color": "#7b1fa2", "width": 1.4},
        ],
        last_v=last_rt,
        show_x=True,
    )
    parts.append("</svg>")

    look = (
        f"Смотри RUCBHYTR vs SMA200 и два уровня: поддержка ~{_fmt(risk_off_level)} "
        f"(продолжение risk-off) и сопротивление ~{_fmt(risk_on_level)} (возврат risk-on). "
        f"Снизу — ratio к ОФЗ: падение = бегство из «мусора»."
    )
    if mode == "risk_off":
        bias = "Сегмент: ОФЗ / короткий качественный корп; ВДО и high-beta акции не утяжелять."
        avoid = "Не ловить дно ВДО «ради купона», пока цена и ratio под SMA200."
    elif mode == "risk_on":
        bias = "Можно точечно смотреть качественное ВДО / risk-on в кредите — только с отбором эмитента."
        avoid = "Не заваливать портфель самым junk-хвостом без стопа по SMA200."
    else:
        bias = "Без резкой смены весов; ждать согласия цены ВДО и ratio к ОФЗ."
        avoid = (
            f"Не торговать шум между уровнями {_fmt(risk_off_level)}–{_fmt(risk_on_level)} как сигнал."
        )

    return {
        "id": "junk",
        "title": "4) ВДО / junk risk (RUCBHYTR)",
        "svg": "".join(parts),
        "mode": mode,
        "mode_title": mode_title,
        "author_story": author,
        "plain": (
            f"Аналог статьи про JNK: last {_fmt(last_px)}, SMA200 {_fmt(last_ma)}; "
            f"ratio HY/ОФЗ {_fmt(last_rt, 3)} vs SMA {_fmt(last_rt_ma, 3)}. "
            f"Режим: {mode_title}."
        ),
        "conclusion": mode_title,
        "look": look,
        "bias": bias,
        "avoid": avoid,
        "levels": {
            "risk_off_below": risk_off_level,
            "risk_on_above": risk_on_level,
            "last": last_px,
            "sma200": last_ma,
            "ratio_last": last_rt,
            "ratio_sma200": last_rt_ma,
        },
        "series": {
            "dates": dates,
            "close": close,
            "sma200": ma_px,
            "ratio": ratio,
            "ratio_sma200": ma_rt,
        },
    }


def _verdict(
    *,
    imoex_above: bool | None,
    hy_slope: float | None,
    ig_slope: float | None,
) -> dict[str, str]:
    hy_n = hy_slope is not None and hy_slope < -1.0
    hy_w = hy_slope is not None and hy_slope > 1.0
    ig_n = ig_slope is not None and ig_slope < -1.0
    ig_w = ig_slope is not None and ig_slope > 1.0

    if imoex_above and hy_n and ig_n:
        code, title = "risk_on", "Широкий risk-on"
        text = (
            "Акции над SMA200, оба кредитных прокси сужаются: рынок акций и кредит "
            "в одном режиме уверенности. Это самый «чистый» risk-on из трёх панелей."
        )
    elif imoex_above and (hy_w or ig_w):
        code, title = "fragile", "Хрупкий risk-on"
        text = (
            "IMOEX держится выше SMA200, но кредит расширяет прокси-спред: ралли акций "
            "без поддержки бондов. Риск резкой коррекции выше, чем при сужающихся спредах."
        )
    elif (not imoex_above) and hy_n and ig_n:
        code, title = "credit_leads", "Кредит опережает"
        text = (
            "Спреды сужаются (уверенность в кредите), а IMOEX ещё под SMA200. "
            "Классическая ранняя фаза: бонды уже «дышат», акции могут догонять — не гарантия."
        )
    elif (not imoex_above) and hy_w and ig_w:
        code, title = "risk_off", "Risk-off / stress"
        text = (
            "Акции под SMA200 и оба кредитных прокси расширяются: режим стресса. "
            "Не читать как сигнал покупки только из‑за «дешёвых» уровней."
        )
    elif (not imoex_above) and hy_w and ig_n:
        code, title = "hy_stress", "Стресс в ВДО, IG спокойнее"
        text = (
            "IMOEX под SMA200: акции слабы. Высокодоходный кредит расширяет прокси-спред, "
            "а IG сужается — давление точечное в high-yield, не полный credit freeze. "
            "Вывод: осторожность по рисковому слою, качество кредита пока держится."
        )
    elif imoex_above and hy_n and ig_w:
        code, title = "mixed", "Акции вверх, IG под давлением"
        text = (
            "IMOEX над SMA200 при сужении HY, но IG-прокси расширяется. "
            "Неравномерный кредит: следить, не перейдёт ли стресс с IG на акции."
        )
    else:
        code, title = "mixed", "Смешанный режим"
        text = (
            "Сигналы панелей разнонаправленны или в боковике. Ждать подтверждения: "
            "согласованность наклона спредов + положение IMOEX относительно SMA200."
        )
    return {"code": code, "title": title, "text": text}


def build_credit_equity_payload() -> dict[str, Any]:
    closes = load_closes(
        CLEAN / "indices_daily.csv",
        CLEAN / "credit_indices_daily.csv",
        CLEAN / "candles_extra_daily.csv",
    )
    imoex = closes.get("IMOEX") or {}
    rgbitr = closes.get("RGBITR") or {}
    hy = closes.get("RUCBHYTR") or {}
    ig = closes.get("RUCBTRNS") or {}

    # Stress proxies: OFZ TR / credit TR — рост = кредит отстаёт = widening
    hy_dates, hy_raw = align_ratio(rgbitr, hy)
    ig_dates, ig_raw = align_ratio(rgbitr, ig)
    hy_vals = rebase(hy_raw, 100.0)
    ig_vals = rebase(ig_raw, 100.0)
    hy_sma = sma(hy_vals, SMA_SPREAD)  # type: ignore[arg-type]
    ig_sma = sma(ig_vals, SMA_SPREAD)  # type: ignore[arg-type]

    eq_dates = sorted(imoex)
    eq_vals = [imoex[d] for d in eq_dates]
    eq_sma = sma(eq_vals, SMA_EQ)  # type: ignore[arg-type]

    as_of = max(
        [eq_dates[-1] if eq_dates else "", hy_dates[-1] if hy_dates else "", ig_dates[-1] if ig_dates else ""]
    )
    fetched_label = as_of

    hy_reg = detect_regimes(hy_dates, hy_vals)
    ig_reg = detect_regimes(ig_dates, ig_vals)

    def last_of(seq: list[float | None] | list[float]) -> float | None:
        for v in reversed(seq):
            if v is not None:
                return float(v)
        return None

    eq_last, eq_sma_last = last_of(eq_vals), last_of(eq_sma)
    hy_last, hy_sma_last = last_of(hy_vals), last_of(hy_sma)
    ig_last, ig_sma_last = last_of(ig_vals), last_of(ig_sma)

    hy_slope = slope_pct(hy_vals, LOOKBACK_TREND)  # type: ignore[arg-type]
    ig_slope = slope_pct(ig_vals, LOOKBACK_TREND)  # type: ignore[arg-type]
    eq_slope = slope_pct(eq_vals, LOOKBACK_TREND)  # type: ignore[arg-type]

    imoex_above = None if eq_last is None or eq_sma_last is None else eq_last >= eq_sma_last
    verdict = _verdict(imoex_above=bool(imoex_above), hy_slope=hy_slope, ig_slope=ig_slope)

    def vs_sma(last: float | None, sma_v: float | None) -> str:
        if last is None or sma_v is None:
            return "н/д"
        return "выше SMA" if last >= sma_v else "ниже SMA"

    def slope_label(slope: float | None, *, invert_good: bool = False) -> str:
        if slope is None:
            return "н/д"
        # for spreads: negative slope = narrowing = good confidence
        if invert_good:
            if slope <= -1:
                return f"сужается ({slope:+.1f}% / {LOOKBACK_TREND}д)"
            if slope >= 1:
                return f"расширяется ({slope:+.1f}% / {LOOKBACK_TREND}д)"
            return f"боковик ({slope:+.1f}% / {LOOKBACK_TREND}д)"
        if slope >= 1:
            return f"растёт ({slope:+.1f}% / {LOOKBACK_TREND}д)"
        if slope <= -1:
            return f"падает ({slope:+.1f}% / {LOOKBACK_TREND}д)"
        return f"боковик ({slope:+.1f}% / {LOOKBACK_TREND}д)"

    snapshot = [
        {
            "id": "imoex",
            "label": "IMOEX",
            "last": eq_last,
            "sma": eq_sma_last,
            "sma_name": "SMA200",
            "vs_sma": vs_sma(eq_last, eq_sma_last),
            "trend": slope_label(eq_slope),
            "phase": "над SMA200" if imoex_above else "под SMA200",
        },
        {
            "id": "hy",
            "label": "HY-прокси (RGBITR/RUCBHYTR)",
            "last": hy_last,
            "sma": hy_sma_last,
            "sma_name": f"SMA{SMA_SPREAD}",
            "vs_sma": vs_sma(hy_last, hy_sma_last),
            "trend": slope_label(hy_slope, invert_good=True),
            "phase": (
                "сужение"
                if hy_slope is not None and hy_slope < -1
                else "расширение"
                if hy_slope is not None and hy_slope > 1
                else "нейтрально"
            ),
        },
        {
            "id": "ig",
            "label": "IG-прокси (RGBITR/RUCBTRNS)",
            "last": ig_last,
            "sma": ig_sma_last,
            "sma_name": f"SMA{SMA_SPREAD}",
            "vs_sma": vs_sma(ig_last, ig_sma_last),
            "trend": slope_label(ig_slope, invert_good=True),
            "phase": (
                "сужение"
                if ig_slope is not None and ig_slope < -1
                else "расширение"
                if ig_slope is not None and ig_slope > 1
                else "нейтрально"
            ),
        },
    ]
    # junk snapshot filled after junk block built — placeholder extended below

    svg_eq = render_panel_svg(
        title="1) IMOEX · якорь акций РФ",
        subtitle=f"Чёрная — Close, фиолетовая — SMA{SMA_EQ}. Наш стек IMOEX для рынка РФ.",
        dates=eq_dates,
        lines=[
            {"name": "IMOEX", "values": eq_vals, "color": "#111", "width": 1.7},
            {"name": "SMA200", "values": eq_sma, "color": "#6a1b9a", "width": 1.5},
        ],
        zones=None,
        last=eq_last,
        as_of=as_of,
        height=300,
    )
    svg_hy = render_panel_svg(
        title="2) Прокси junk-спреда · RGBITR / RUCBHYTR",
        subtitle="Рост = ВДО слабее ОФЗ (widening/stress). Падение = сужение (confidence). Не OAS.",
        dates=hy_dates,
        lines=[
            {"name": "HY stress", "values": hy_vals, "color": "#0d47a1", "width": 1.7},
            {"name": f"SMA{SMA_SPREAD}", "values": hy_sma, "color": "#1565c0", "width": 1.4},
        ],
        zones=[{"from": z["from"], "to": z["to"], "label": z["label"], "color": z["color"]} for z in hy_reg],
        last=hy_last,
        as_of=as_of,
        arrows=hy_reg,
        height=300,
    )
    svg_ig = render_panel_svg(
        title="3) Прокси BBB/IG-спреда · RGBITR / RUCBTRNS",
        subtitle="Рост = корп. IG слабее ОФЗ (stress). Падение = сужение. Аналог нижней панели на образце.",
        dates=ig_dates,
        lines=[
            {"name": "IG stress", "values": ig_vals, "color": "#0d47a1", "width": 1.7},
            {"name": f"SMA{SMA_SPREAD}", "values": ig_sma, "color": "#1565c0", "width": 1.4},
        ],
        zones=[{"from": z["from"], "to": z["to"], "label": z["label"], "color": z["color"]} for z in ig_reg],
        last=ig_last,
        as_of=as_of,
        arrows=ig_reg,
        height=300,
    )

    junk = build_junk_risk_block(hy, rgbitr, as_of=as_of)

    # --- очень простые подсказки под графиками ---
    if imoex_above:
        eq_look = "Чёрная линия над фиолетовой SMA200? Да → тренд акций вверх."
        eq_bias = (
            "Смотреть в сторону широкого рынка / ликвидного 1-го эшелона (IMOEX, голубые фишки), "
            "а не прятаться только в кэш."
        )
        eq_avoid = "Не разгонять плечо, пока не глянули спреды ниже — акции могут расти «в одиночку»."
    else:
        eq_look = "Чёрная линия под фиолетовой SMA200? Да → акции в слабом режиме."
        eq_bias = (
            "Ближе к защите: ОФЗ / короткий качественный долг, меньше агрессивных акций. "
            "Новые покупки акций — точечно и после подтверждения со спредов."
        )
        eq_avoid = "Не усреднять слабые speculative-имена только потому что «уже упало»."

    hy_wide = hy_slope is not None and hy_slope > 1
    hy_narrow = hy_slope is not None and hy_slope < -1
    if hy_narrow:
        hy_look = "Линия HY-прокси идёт вниз (или под своей SMA) → ВДО чувствует себя лучше ОФЗ."
        hy_bias = "Можно смотреть качественные ВДО / фонды high-yield с короткой дюрацией — режим «уверенности»."
        hy_avoid = "Не брать самый мусорный хвост ВДО без отбора эмитента — прокси про рынок в среднем."
    elif hy_wide:
        hy_look = "Линия HY-прокси растёт / выше SMA → ВДО слабее ОФЗ (стресс)."
        hy_bias = "Предпочтительнее ОФЗ и IG-корп, чем «собрать купон» на ВДО."
        hy_avoid = "Не докупать ВДО на расширении спреда «ради доходности» — так ловят ножи."
    else:
        hy_look = "HY-прокси в боковике — нет явного сужения/расширения."
        hy_bias = "Нейтрально: держать то, что уже отобрано, без увеличения доли ВДО."
        hy_avoid = "Не делать ставку «весь портфель в high-yield» из боковика."

    ig_wide = ig_slope is not None and ig_slope > 1
    ig_narrow = ig_slope is not None and ig_slope < -1
    if ig_narrow:
        ig_look = "IG-прокси вниз / под SMA → качественный корп держится лучше ОФЗ."
        ig_bias = "Смотреть корп. облигации 1–2 списка (короткая/средняя дюрация) как базу дохода."
        ig_avoid = "Не путать IG с ВДО: спокойный IG не означает «можно весь риск в junk»."
    elif ig_wide:
        ig_look = "IG-прокси растёт → даже качественный корп отстаёт от ОФЗ."
        ig_bias = "Смещение к ОФЗ / денежному рынку; корп — только короткий и самый ликвидный."
        ig_avoid = "Не наращивать длинный корп и не лезть вниз по рейтингу."
    else:
        ig_look = "IG-прокси без явного тренда."
        ig_bias = "Держать сбалансированный корп/ОФЗ без резкой смены весов."
        ig_avoid = "Не перекладывать весь портфель одной кнопкой."

    # Сводная «что делать сейчас» по вердикту
    vcode = verdict["code"]
    if vcode == "risk_on":
        now_do = (
            "Сейчас режим уверенности: можно держать/наращивать акции 1-го эшелона и нормальный корп; "
            "ВДО — только отобранное. Не ИИР."
        )
    elif vcode == "fragile":
        now_do = (
            "Акции ещё держатся, кредит уже нервничает: не догонять ралли плечом; "
            "новые деньги — скорее в ОФЗ/короткий IG, чем в speculative-акции. Не ИИР."
        )
    elif vcode == "credit_leads":
        now_do = (
            "Кредит уже спокойнее, акции ещё слабые: база — ОФЗ/IG; акции — ждать закрепления над SMA200. Не ИИР."
        )
    elif vcode == "risk_off":
        now_do = (
            "Стресс в акциях и кредите: приоритет ликвидности и ОФЗ; акции/ВДО не усреднять пачками. Не ИИР."
        )
    elif vcode == "hy_stress":
        now_do = (
            "Стресс точечно в ВДО: акции и junk не утяжелять; смотреть ОФЗ и короткий качественный корп (IG). Не ИИР."
        )
    else:
        now_do = (
            "Сигналы смешанные: без резкой смены портфеля; ждать, пока IMOEX и оба спреда начнут соглашаться. Не ИИР."
        )

    plain_eq = (
        f"Цифры: last {_fmt(eq_last)}, SMA200 {_fmt(eq_sma_last)} ({vs_sma(eq_last, eq_sma_last)}), "
        f"за {LOOKBACK_TREND}д {slope_label(eq_slope)}. "
        f"Это «температура» акций РФ целиком."
    )
    plain_hy = (
        f"Цифры: last {_fmt(hy_last)}, SMA{SMA_SPREAD} {_fmt(hy_sma_last)}, "
        f"{slope_label(hy_slope, invert_good=True)}. "
        f"Рост линии = плохо для ВДО; падение = ВДО ок относительно ОФЗ."
    )
    plain_ig = (
        f"Цифры: last {_fmt(ig_last)}, SMA{SMA_SPREAD} {_fmt(ig_sma_last)}, "
        f"{slope_label(ig_slope, invert_good=True)}. "
        f"То же для «нормального» корпората (не junk)."
    )

    eq_verdict = (
        f"Вывод: IMOEX {'над' if imoex_above else 'под'} SMA200 — "
        + ("акции в сильном режиме" if imoex_above else "акции в слабом режиме")
    )
    if hy_wide:
        hy_verdict = f"Вывод: HY-прокси расширяется ({hy_slope:+.1f}%/{LOOKBACK_TREND}д) — стресс в ВДО"
    elif hy_narrow:
        hy_verdict = f"Вывод: HY-прокси сужается ({hy_slope:+.1f}%/{LOOKBACK_TREND}д) — уверенность в ВДО"
    else:
        hy_verdict = (
            f"Вывод: HY-прокси в боковике"
            + (f" ({hy_slope:+.1f}%/{LOOKBACK_TREND}д)" if hy_slope is not None else "")
            + " — без явного сигнала"
        )
    if ig_wide:
        ig_verdict = f"Вывод: IG-прокси расширяется ({ig_slope:+.1f}%/{LOOKBACK_TREND}д) — давление на качественный корп"
    elif ig_narrow:
        ig_verdict = f"Вывод: IG-прокси сужается ({ig_slope:+.1f}%/{LOOKBACK_TREND}д) — IG держится"
    else:
        ig_verdict = (
            f"Вывод: IG-прокси в боковике"
            + (f" ({ig_slope:+.1f}%/{LOOKBACK_TREND}д)" if ig_slope is not None else "")
            + " — без явного сигнала"
        )

    charts = [
        {
            "id": "imoex",
            "title": "1) IMOEX",
            "svg": svg_eq,
            "verdict": eq_verdict,
            "plain": plain_eq,
            "conclusion": snapshot[0]["phase"],
            "look": eq_look,
            "bias": eq_bias,
            "avoid": eq_avoid,
        },
        {
            "id": "hy",
            "title": "2) HY-прокси (ВДО)",
            "svg": svg_hy,
            "verdict": hy_verdict,
            "plain": plain_hy,
            "conclusion": snapshot[1]["phase"],
            "look": hy_look,
            "bias": hy_bias,
            "avoid": hy_avoid,
        },
        {
            "id": "ig",
            "title": "3) IG-прокси (качественный корп)",
            "svg": svg_ig,
            "verdict": ig_verdict,
            "plain": plain_ig,
            "conclusion": snapshot[2]["phase"],
            "look": ig_look,
            "bias": ig_bias,
            "avoid": ig_avoid,
        },
    ]
    if junk:
        junk_verdict = f"Вывод: {junk['mode_title']} — индикатор ВДО (RUCBHYTR) как JNK"
        charts.append(
            {
                "id": "junk",
                "title": junk["title"],
                "svg": junk["svg"],
                "verdict": junk_verdict,
                "plain": junk["plain"],
                "conclusion": junk["conclusion"],
                "look": junk["look"],
                "bias": junk["bias"],
                "avoid": junk["avoid"],
                "author_story": junk["author_story"],
                "mode": junk["mode"],
                "mode_title": junk["mode_title"],
                "levels": junk["levels"],
            }
        )
        lv = junk["levels"]
        snapshot.append(
            {
                "id": "junk",
                "label": "RUCBHYTR (JNK-аналог)",
                "last": lv.get("last"),
                "sma": lv.get("sma200"),
                "sma_name": "SMA200",
                "vs_sma": "ниже SMA" if junk["mode"] == "risk_off" else (
                    "выше SMA" if junk["mode"] == "risk_on" else "смешанно"
                ),
                "trend": junk["mode_title"],
                "phase": junk["mode_title"],
            }
        )
        # Усилить сводку вердикта текстом в стиле автора статьи про JNK
        verdict["junk_story"] = junk["author_story"]
        verdict["junk_mode"] = junk["mode"]
        if junk["mode"] == "risk_off":
            now_do = (
                "По индикатору ВДО (как JNK): risk-off продолжается — приоритет ОФЗ/качества, "
                "не усреднять «мусор» и high-beta. Ждать пробой ~"
                f"{_fmt((junk['levels'] or {}).get('risk_on_above'))} для возврата risk-on. Не ИИР."
            )
        elif junk["mode"] == "risk_on":
            now_do = (
                "По индикатору ВДО: risk-on — можно точечно смотреть качественный high-yield; "
                "ломка ниже SMA200 вернёт режим избегания риска. Не ИИР."
            )

    verdict["now_do"] = now_do

    payload: dict[str, Any] = {
        "as_of": as_of,
        "fetched_at_label": fetched_label,
        "source": "MOEX ISS (индексы)",
        "method": {
            "hy": "stress = rebase(RGBITR/RUCBHYTR), рост = widening",
            "ig": "stress = rebase(RGBITR/RUCBTRNS), рост = widening",
            "equity": f"IMOEX Close + SMA{SMA_EQ}",
            "junk": "RUCBHYTR + SMA200; ratio RUCBHYTR/RGBITR + SMA200 (аналог JNK и JNK:IEF)",
            "note": "Прокси относительной силы TR, не option-adjusted spread.",
        },
        "reading_rules": list(READING_RULES),
        "verdict": verdict,
        "snapshot": snapshot,
        "charts": charts,
        "junkRisk": junk,
        "series": {
            "imoex": {"dates": eq_dates, "close": eq_vals, "sma200": eq_sma},
            "hy_proxy": {"dates": hy_dates, "values": hy_vals, "sma": hy_sma},
            "ig_proxy": {"dates": ig_dates, "values": ig_vals, "sma": ig_sma},
            "junk": (junk or {}).get("series"),
        },
        "annotations": {"hy": hy_reg, "ig": ig_reg},
        "disclaimer": (
            "Материал не является индивидуальной инвестиционной рекомендацией (не ИИР). "
            "Прокси-спреды и уровни risk ON/OFF — гипотеза чтения индексов МОЕХ, не полный TA-паттерн."
        ),
    }
    return payload


def write_credit_equity_json(payload: dict[str, Any] | None = None) -> Path:
    DERIVED.mkdir(parents=True, exist_ok=True)
    path = DERIVED / "credit_equity_stack.json"
    data = payload if payload is not None else build_credit_equity_payload()
    slim = {k: v for k, v in data.items() if k != "charts"}
    slim["charts_meta"] = [
        {
            "id": c["id"],
            "title": c["title"],
            "verdict": c.get("verdict"),
            "plain": c["plain"],
            "conclusion": c.get("conclusion"),
            "look": c.get("look"),
            "bias": c.get("bias"),
            "avoid": c.get("avoid"),
            **(
                {
                    "author_story": c.get("author_story"),
                    "mode": c.get("mode"),
                    "mode_title": c.get("mode_title"),
                    "levels": c.get("levels"),
                }
                if c.get("id") == "junk"
                else {}
            ),
        }
        for c in (data.get("charts") or [])
    ]
    path.write_text(json.dumps(slim, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


if __name__ == "__main__":
    p = build_credit_equity_payload()
    out = write_credit_equity_json(p)
    print("as_of", p["as_of"], "verdict", p["verdict"]["title"], "→", out)
    for s in p["snapshot"]:
        print(s["label"], s["last"], s["trend"], s["phase"])
