"""Вкладка «Индексы и акции»: наш скан рынка РФ (MA50/MA200 + ROC37 + P/S)

+ focus-панель Dist from SMA(200) с авто-метками breakout/breakdown.
+ галерея всех акций терминала (1/2 эшелон) + золото/серебро.
+ карта индексов: цена + MA50/MA200 и расстояние от 52-недельного максимума.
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
PS_FLOOR_PATH = ROOT / "data" / "ps_floor.json"
PS_SCREENER_PATH = ROOT / "data" / "ps_screener_latest.csv"
PS_RULES_PATH = ROOT / "data" / "imoex_ps_rules.json"

SMA_FAST = 50
SMA_SLOW = 200
ROC_LEN = 37
LOOKBACK_DAYS = 220  # ~10–11 месяцев на карточке сетки
HIGH_52W = 252  # торговых сессий ≈ 52 недели
MAP_LOOKBACK_DAYS = 260  # ~1 год на карте индексов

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

# Наша карта индексов рынка РФ: широкий рынок / размер / RTS / сектора
INDEX_MAP: tuple[dict[str, str], ...] = (
    {"id": "MOEX10", "kind": "index", "title": "MOEX10 · самые ликвидные"},
    {"id": "IMOEX", "kind": "index", "title": "IMOEX · широкий рынок"},
    {"id": "MOEXBC", "kind": "index", "title": "MOEXBC · голубые фишки"},
    {"id": "MCXSM", "kind": "index", "title": "MCXSM · mid/small"},
    {"id": "RTSI", "kind": "index", "title": "RTSI · долларовый индекс"},
    {"id": "MOEXOG", "kind": "index", "title": "MOEXOG · нефтегаз"},
    {"id": "MOEXFN", "kind": "index", "title": "MOEXFN · финансы"},
    {"id": "MOEXMM", "kind": "index", "title": "MOEXMM · металлы"},
    {"id": "MOEXCN", "kind": "index", "title": "MOEXCN · потребление"},
)

# Все акции терминала + Au/Ag. 1-й эшелон ≈ ликвидные голубые / IMOEX-ядро.
GALLERY_EQUITY: tuple[str, ...] = (
    "SBER", "SBERP", "GAZP", "LKOH", "ROSN", "NVTK", "GMKN", "PLZL", "YDEX", "T",
    "TATN", "TATNP", "SURG", "SNGSP", "CHMF", "NLMK", "MAGN", "ALRS", "MOEX", "VTBR",
    "OZON", "HEAD", "RUAL", "MTSS", "RTKM", "RTKMP", "IRAO", "HYDR", "FEES", "RASP",
    "MTLR", "AFLT", "PIKK", "SMLT", "LSRG", "PHOR", "AKRN", "FLOT", "NMTP", "TRNFP",
    "BANEP", "BANE", "SIBN", "POSI", "ASTR", "DIAS", "SOFL", "VKCO", "MVID", "LENT",
    "FIVE", "MGNT", "BELU", "ENPG", "UPRO", "OGKB", "TGKA", "MSNG",
)
TIER1_EQUITY: tuple[str, ...] = (
    "SBER", "SBERP", "GAZP", "LKOH", "ROSN", "NVTK", "GMKN", "PLZL", "YDEX", "T",
    "TATN", "TATNP", "SURG", "SNGSP", "CHMF", "NLMK", "MAGN", "ALRS", "MOEX", "VTBR",
    "MGNT", "MTSS", "FIVE", "IRAO", "OZON", "PHOR", "RUAL", "HEAD",
)
GALLERY_METALS: tuple[str, ...] = ("GLDRUBF", "SLVRUBF")
PS_TICKER_ALIAS = {"FIVE": "X5", "X5": "FIVE", "SURG": "SNGS", "SNGS": "SURG"}

READING_RULES = (
    "Цена над MA200 и ROC(37) > 0 → бычий режим по тренду/импульсу.",
    "Цена под MA200 и ROC < 0 → медвежий контекст; не усреднять «потому что дёшево».",
    "Сравнивай индекс и акцию: акция сильнее индекса, если выше MA200, а индекс уже сломался (или наоборот).",
    "Dist from SMA200 около 0% — зона решения; глубоко ниже 0 — тренд сломан, ждать разворот.",
    "P/S под ROC: линия = цена×(P/S_last/Close_last); чёрный пунктир — пол годового ряда (если есть).",
    "Галерея акций: 1-й эшелон = ликвидное ядро; 2-й = остальной терминал; отдельно Au/Ag (без P/S).",
    "Карта индексов: нижняя панель — расстояние close от 52-недельного максимума. 0% = на пике года; −10% = на 10% ниже этого пика.",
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


def dist_from_52w_high(
    vals: list[float | None], window: int = HIGH_52W
) -> list[float | None]:
    """(close / max close за window сессий − 1) × 100. На пике = 0, ниже пика < 0."""
    out: list[float | None] = [None] * len(vals)
    if window <= 0:
        return out
    for i, v in enumerate(vals):
        if v is None or i + 1 < window:
            continue
        chunk = vals[i + 1 - window : i + 1]
        if any(x is None for x in chunk):
            continue
        hi = max(float(x) for x in chunk)  # type: ignore[arg-type]
        if hi <= 0:
            continue
        out[i] = (float(v) / hi - 1.0) * 100.0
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


def load_ps_scale() -> dict[str, dict[str, Any]]:
    """Справочник P/S для акций: last P/S, floor, sales (если есть)."""
    out: dict[str, dict[str, Any]] = {}

    def upsert(ticker: str, **fields: Any) -> None:
        key = ticker.upper()
        slot = out.setdefault(key, {"ticker": key})
        for k, v in fields.items():
            if v is not None:
                slot[k] = v
        alias = PS_TICKER_ALIAS.get(key)
        if alias:
            other = out.setdefault(alias, {"ticker": alias})
            for k, v in fields.items():
                if v is not None and k not in other:
                    other[k] = v

    if PS_RULES_PATH.exists():
        rules = json.loads(PS_RULES_PATH.read_text(encoding="utf-8"))
        for ticker, sales in (rules.get("issuer_sales_bn") or {}).items():
            upsert(str(ticker).upper(), sales_bn=_num(sales))

    if PS_SCREENER_PATH.exists():
        with PS_SCREENER_PATH.open(encoding="utf-8", newline="") as handle:
            for row in csv.DictReader(handle):
                ticker = (row.get("ticker") or "").strip().upper()
                if not ticker:
                    continue
                upsert(
                    ticker,
                    ps=_num(row.get("ps")),
                    sales_bn=_num(row.get("sales_bn")),
                    mcap_bn=_num(row.get("mcap_bn")),
                    as_of=(row.get("as_of") or "")[:10] or None,
                )

    if PS_FLOOR_PATH.exists():
        raw = json.loads(PS_FLOOR_PATH.read_text(encoding="utf-8"))
        for item in raw.get("papers") or []:
            ticker = str(item.get("t") or "").upper()
            if not ticker:
                continue
            upsert(
                ticker,
                floor=_num(item.get("floor")),
                ps=out.get(ticker, {}).get("ps") or _num(item.get("ps")),
                name=item.get("name") or ticker,
                basket=item.get("basket"),
            )

    # Prefs: наследовать sales от обыкновенных, если своих нет
    for pref, common in (("SBERP", "SBER"), ("TATNP", "TATN"), ("RTKMP", "RTKM"), ("SNGSP", "SURG")):
        if pref in out and common in out:
            if out[pref].get("sales_bn") is None and out[common].get("sales_bn") is not None:
                out[pref]["sales_bn"] = out[common]["sales_bn"]
    return out


def ps_series_from_close(
    close: list[float | None],
    *,
    last_ps: float | None,
    last_close: float | None,
) -> list[float | None]:
    """P/S(t) ≈ Close(t) * (P/S_last / Close_last) при фиксированных продажах/акциях."""
    if last_ps is None or last_close in (None, 0):
        return [None] * len(close)
    k = last_ps / last_close  # type: ignore[operator]
    return [None if v is None else float(v) * k for v in close]


def gallery_tiers() -> dict[str, Any]:
    tier1 = [t for t in TIER1_EQUITY if t in GALLERY_EQUITY]
    tier1_set = set(tier1)
    tier2 = [t for t in GALLERY_EQUITY if t not in tier1_set]
    metals = list(GALLERY_METALS)
    return {
        "tier1": {
            "id": "tier1",
            "label": "1-й эшелон",
            "hint": "Ликвидное ядро / голубые фишки",
            "tickers": tier1,
        },
        "tier2": {
            "id": "tier2",
            "label": "2-й эшелон",
            "hint": "Остальные акции терминала",
            "tickers": tier2,
        },
        "metals": {
            "id": "metals",
            "label": "Золото / серебро",
            "hint": "GLDRUBF · SLVRUBF (без P/S)",
            "tickers": metals,
        },
        "all_tickers": list(GALLERY_EQUITY) + metals,
        "counts": {
            "equity": len(GALLERY_EQUITY),
            "tier1": len(tier1),
            "tier2": len(tier2),
            "metals": len(metals),
        },
    }


def render_scan_card(
    *,
    meta: dict[str, str],
    dates: list[str],
    close: list[float | None],
    ma50: list[float | None],
    ma200: list[float | None],
    roc37: list[float | None],
    as_of: str,
    ps: list[float | None] | None = None,
    ps_floor: float | None = None,
    width: int = 560,
    height: int = 340,
) -> str:
    """Мини-карточка: цена + MA50/MA200 · ROC37 · P/S (если есть)."""
    has_ps = bool(ps) and any(v is not None for v in (ps or []))
    margin_l, margin_r, margin_t, margin_b = 42, 48, 34, 22
    x0, x1 = float(margin_l), float(width - margin_r)
    n = len(dates)
    last_c = last_valid(close)
    last_roc = last_valid(roc37)
    last_ma200 = last_valid(ma200)
    last_ps = last_valid(ps) if has_ps else None
    above = last_c is not None and last_ma200 is not None and last_c >= last_ma200

    # layout: price / roc [/ ps]
    usable = height - margin_t - margin_b
    if has_ps:
        top0 = margin_t
        top1 = margin_t + usable * 0.46
        roc0 = top1 + 16
        roc1 = roc0 + usable * 0.22
        ps0 = roc1 + 16
        ps1 = height - margin_b
    else:
        top0 = margin_t
        top1 = margin_t + usable * 0.62 - 6
        roc0 = top1 + 18
        roc1 = height - margin_b
        ps0 = ps1 = 0.0

    parts = [
        f'<svg viewBox="0 0 {width} {height}" width="100%" height="{height}" class="is-card-svg" '
        f'role="img" aria-label="{_escape(meta["title"])}">'
        f'<rect width="{width}" height="{height}" fill="#f7f5ef"/>'
        f'<text x="{margin_l}" y="14" class="is-card-title">{_escape(meta["id"])}</text>'
        f'<text x="{width - margin_r}" y="14" text-anchor="end" class="is-card-meta">'
        f'last {_fmt(last_c)} · {_escape(as_of)}</text>'
        f'<text x="{margin_l}" y="28" class="is-card-sub">{_escape(meta["title"])}</text>'
    ]

    def panel(
        y_top: float,
        y_bot: float,
        lines: list[dict[str, Any]],
        *,
        zero: bool = False,
        hlines: list[tuple[float, str, str]] | None = None,
        mark_last_price: bool = False,
    ) -> None:
        vals: list[float] = []
        for ln in lines:
            for v in ln["values"]:
                if v is not None:
                    vals.append(float(v))
        if zero:
            vals.append(0.0)
        if hlines:
            vals.extend(h for h, _, _ in hlines)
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
        if hlines:
            for hv, label, col in hlines:
                yy = _y_map(hv, vmin, vmax, y_top, y_bot)
                parts.append(
                    f'<line x1="{x0}" y1="{yy:.1f}" x2="{x1}" y2="{yy:.1f}" stroke="{col}" '
                    f'stroke-width="1.1" stroke-dasharray="4 3"/>'
                )
                parts.append(
                    f'<text x="{x0 + 3}" y="{yy - 3:.1f}" class="is-card-sub" fill="{col}">'
                    f"{_escape(label)}</text>"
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
        if mark_last_price and last_c is not None and last_ma200 is not None and n:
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
        mark_last_price=True,
    )
    parts.append(
        f'<text x="{margin_l}" y="{roc0 - 4}" class="is-card-sub">ROC({ROC_LEN}) · last {_fmt(last_roc)}%</text>'
    )
    panel(roc0, roc1, [{"values": roc37, "color": "#111", "width": 1.2}], zero=True)

    if has_ps and ps is not None:
        floor_lines: list[tuple[float, str, str]] = []
        if ps_floor is not None:
            floor_lines.append((ps_floor, f"пол {_fmt(ps_floor, 3)}", "#1C1915"))
        parts.append(
            f'<text x="{margin_l}" y="{ps0 - 4}" class="is-card-sub">'
            f"P/S · last {_fmt(last_ps, 3)}"
            f"{' · пол ' + _fmt(ps_floor, 3) if ps_floor is not None else ''}</text>"
        )
        panel(
            ps0,
            ps1,
            [{"values": ps, "color": "#1565c0", "width": 1.3}],
            hlines=floor_lines or None,
        )

    status = "над MA200" if above else "под MA200"
    parts.append(
        f'<text x="{x1}" y="{top0 + 10}" text-anchor="end" class="is-status" '
        f'fill="{"#2e7d32" if above else "#c62828"}">{status}</text>'
    )
    parts.append("</svg>")
    return "".join(parts)


def render_index_map_card(
    *,
    meta: dict[str, str],
    dates: list[str],
    close: list[float | None],
    ma50: list[float | None],
    ma200: list[float | None],
    dist_52w: list[float | None],
    as_of: str,
    width: int = 560,
    height: int = 340,
) -> str:
    """Карточка карты: цена + MA50/MA200 сверху, расстояние от 52-нед. максимума снизу."""
    margin_l, margin_r, margin_t, margin_b = 42, 48, 34, 22
    x0, x1 = float(margin_l), float(width - margin_r)
    n = len(dates)
    last_c = last_valid(close)
    last_ma200 = last_valid(ma200)
    last_dist = last_valid(dist_52w)
    above = last_c is not None and last_ma200 is not None and last_c >= last_ma200

    usable = height - margin_t - margin_b
    top0 = margin_t
    top1 = margin_t + usable * 0.58 - 4
    dist0 = top1 + 18
    dist1 = height - margin_b

    parts = [
        f'<svg viewBox="0 0 {width} {height}" width="100%" height="{height}" class="is-card-svg" '
        f'role="img" aria-label="{_escape(meta["title"])}">'
        f'<rect width="{width}" height="{height}" fill="#f7f5ef"/>'
        f'<text x="{margin_l}" y="14" class="is-card-title">{_escape(meta["id"])}</text>'
        f'<text x="{width - margin_r}" y="14" text-anchor="end" class="is-card-meta">'
        f'last {_fmt(last_c)} · {_escape(as_of)}</text>'
        f'<text x="{margin_l}" y="28" class="is-card-sub">{_escape(meta["title"])}</text>'
    ]

    def panel(
        y_top: float,
        y_bot: float,
        lines: list[dict[str, Any]],
        *,
        zero: bool = False,
        fill_to_zero: bool = False,
        mark_last_price: bool = False,
    ) -> None:
        vals: list[float] = []
        for ln in lines:
            for v in ln["values"]:
                if v is not None:
                    vals.append(float(v))
        if zero or fill_to_zero:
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
        zy = _y_map(0.0, vmin, vmax, y_top, y_bot) if (zero or fill_to_zero) else None
        if fill_to_zero and zy is not None:
            fill_pts: list[str] = [f"{x0:.1f},{zy:.1f}"]
            started = False
            last_x = x0
            for i, v in enumerate(lines[0]["values"] if lines else []):
                if v is None:
                    continue
                xx = _x_map(i, n, x0, x1)
                yy = _y_map(float(v), vmin, vmax, y_top, y_bot)
                if not started:
                    fill_pts[0] = f"{xx:.1f},{zy:.1f}"
                    started = True
                fill_pts.append(f"{xx:.1f},{yy:.1f}")
                last_x = xx
            if started:
                fill_pts.append(f"{last_x:.1f},{zy:.1f}")
                parts.append(
                    f'<polygon points="{" ".join(fill_pts)}" fill="#5d6d7e" fill-opacity="0.55" stroke="none"/>'
                )
        if zero and zy is not None:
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
        if mark_last_price and last_c is not None and last_ma200 is not None and n:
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
        mark_last_price=True,
    )
    dist_label = f"{_fmt(last_dist)}%" if last_dist is not None else "—"
    parts.append(
        f'<text x="{margin_l}" y="{dist0 - 4}" class="is-card-sub">'
        f"от 52-нед. макс. · last {dist_label}</text>"
    )
    panel(
        dist0,
        dist1,
        [{"values": dist_52w, "color": "#1c2833", "width": 1.2}],
        zero=True,
        fill_to_zero=True,
    )

    status = "над MA200" if above else "под MA200"
    parts.append(
        f'<text x="{x1}" y="{top0 + 10}" text-anchor="end" class="is-status" '
        f'fill="{"#2e7d32" if above else "#c62828"}">{status}</text>'
    )
    parts.append("</svg>")
    return "".join(parts)


def build_index_map_card(
    closes: dict[str, dict[str, float]], meta: dict[str, str]
) -> dict[str, Any] | None:
    daily = closes.get(meta["id"]) or {}
    if len(daily) < SMA_SLOW + 5:
        return None
    dates, close = series_to_lists(daily)
    close_opt: list[float | None] = list(close)
    ma50 = sma(close_opt, SMA_FAST)
    ma200 = sma(close_opt, SMA_SLOW)
    dist = dist_from_52w_high(close_opt, HIGH_52W)
    as_of = dates[-1]
    if len(dates) > MAP_LOOKBACK_DAYS:
        dates = dates[-MAP_LOOKBACK_DAYS:]
        close_opt = close_opt[-MAP_LOOKBACK_DAYS:]
        ma50 = ma50[-MAP_LOOKBACK_DAYS:]
        ma200 = ma200[-MAP_LOOKBACK_DAYS:]
        dist = dist[-MAP_LOOKBACK_DAYS:]
    last_c = last_valid(close_opt)
    last_ma200 = last_valid(ma200)
    last_dist = last_valid(dist)
    svg = render_index_map_card(
        meta=meta,
        dates=dates,
        close=close_opt,
        ma50=ma50,
        ma200=ma200,
        dist_52w=dist,
        as_of=as_of,
    )
    vs = None
    if last_c is not None and last_ma200 is not None:
        vs = "над MA200" if last_c >= last_ma200 else "под MA200"
    return {
        "id": meta["id"],
        "kind": meta.get("kind") or "index",
        "title": meta.get("title") or meta["id"],
        "as_of": as_of,
        "last": last_c,
        "ma200": last_ma200,
        "dist_52w": last_dist,
        "vs_ma200": vs,
        "svg": svg,
    }


def build_index_map(closes: dict[str, dict[str, float]]) -> dict[str, Any]:
    cards: list[dict[str, Any]] = []
    as_of = ""
    for meta in INDEX_MAP:
        card = build_index_map_card(closes, meta)
        if card:
            cards.append(card)
            if card.get("as_of") and str(card["as_of"]) > as_of:
                as_of = str(card["as_of"])
        else:
            cards.append(
                {
                    "id": meta["id"],
                    "kind": "index",
                    "title": meta.get("title") or meta["id"],
                    "error": "мало истории для карты 52-нед. максимума",
                    "svg": "",
                }
            )
    return {
        "as_of": as_of,
        "window": HIGH_52W,
        "lookback_days": MAP_LOOKBACK_DAYS,
        "note": (
            "0% — индекс на 52-недельном максимуме close. "
            "Чем глубже минус, тем дальше цена от пика года."
        ),
        "cards": cards,
    }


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
    roc37: list[float | None] | None = None,
    width: int = 960,
    height: int = 540,
) -> str:
    margin_l, margin_r, margin_t, margin_b = 56, 72, 36, 28
    usable = height - margin_t - margin_b
    top0 = margin_t
    top1 = margin_t + usable * 0.46
    bot0 = top1 + 22
    bot1 = bot0 + usable * 0.26
    roc0 = bot1 + 22
    roc1 = height - margin_b
    x0, x1 = float(margin_l), float(width - margin_r)
    n = len(dates)
    last_c = close[-1] if close else None
    last_d = last_valid(dist)
    last_s = last_valid(ma200)
    last_roc = last_valid(roc37 or [])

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
        f'<text x="{margin_l}" y="32" class="is-card-sub">Close + SMA{SMA_SLOW} · Dist from SMA({SMA_SLOW}) · ROC({ROC_LEN})</text>',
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
    parts.append(
        f'<text x="{x1}" y="{roc0 - 6}" text-anchor="end" class="is-card-sub">'
        f'ROC({ROC_LEN}): {_fmt(last_roc)}%</text>'
    )
    draw(
        roc0,
        roc1,
        [{"values": roc37 or [], "color": "#1a2744", "width": 1.3}],
        area_zero=True,
    )
    parts.append("</svg>")
    return "".join(parts)


def snapshot_verdict(dist_last: float | None, bias: str | None = None) -> str:
    """Короткий вывод колонки Dist% без копипасты длинного bias."""
    if dist_last is None:
        return (bias or "—")[:80]
    if dist_last <= -15:
        return "Глубокая перепроданность (< -15%) · искать разворот импульса ROC"
    if dist_last < 0:
        return f"Под давлением ({_fmt(dist_last, 1)}%) · ждать возврата выше MA200"
    return "Над MA200 · удерживать, пока цена не уйдёт под среднюю"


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
    closes: dict[str, dict[str, float]],
    meta: dict[str, str],
    *,
    full: bool = False,
    ps_scale: dict[str, dict[str, Any]] | None = None,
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

    scale = (ps_scale or {}).get(meta["id"]) or {}
    # alias lookup (FIVE↔X5)
    if not scale and meta["id"] in PS_TICKER_ALIAS:
        scale = (ps_scale or {}).get(PS_TICKER_ALIAS[meta["id"]]) or {}
    ps_last = _num(scale.get("ps"))
    ps_floor = _num(scale.get("floor"))
    ps_vals = ps_series_from_close(close, last_ps=ps_last, last_close=last_c)  # type: ignore[arg-type]
    has_ps = any(v is not None for v in ps_vals)

    guides = guide_for(
        ticker=meta["id"],
        above_ma200=above,
        roc_last=last_roc,
        dist_last=last_dist,
        kind=meta.get("kind") or "stock",
    )
    if has_ps and ps_last is not None:
        guides["look"] += f" P/S last {_fmt(ps_last, 3)}"
        if ps_floor not in (None, 0):
            depth = (ps_last / ps_floor - 1.0) * 100.0
            guides["look"] += f" ({_fmt(depth, 1)}% к полу {_fmt(ps_floor, 3)})."
        else:
            guides["look"] += "."

    svg = render_scan_card(
        meta=meta,
        dates=dates,
        close=close,  # type: ignore[arg-type]
        ma50=ma50,
        ma200=ma200,
        roc37=roc37,
        as_of=as_of,
        ps=ps_vals if has_ps else None,
        ps_floor=ps_floor,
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
        "ps": ps_last if has_ps else None,
        "ps_floor": ps_floor if has_ps else None,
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
            "ps": ps_vals if has_ps else None,
        },
    }


def build_indices_stocks_payload(
    *,
    grid: tuple[dict[str, str], ...] = DEFAULT_GRID,
    focus_id: str = FOCUS_DEFAULT,
    compare: tuple[str, str] = COMPARE_DEFAULT,
) -> dict[str, Any]:
    closes = load_closes()
    ps_scale = load_ps_scale()
    cards: list[dict[str, Any]] = []
    for meta in grid:
        card = build_symbol(closes, meta, full=False, ps_scale=ps_scale)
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
    focus_full = build_symbol(closes, focus_meta, full=True, ps_scale=ps_scale)
    focus_block: dict[str, Any]
    if focus_full:
        s = focus_full["series"]
        focus_block = {
            **{k: focus_full[k] for k in ("id", "title", "kind", "last", "ma200", "dist_sma200", "roc37", "vs_ma200", "look", "bias", "avoid", "events")},
            "svg": render_focus_svg(
                ticker=focus_full["id"],
                title=str(focus_full.get("title") or focus_full["id"]),
                dates=s["dates"],
                close=s["close"],
                ma200=s["ma200"],
                dist=s["dist_sma200"],
                roc37=s["roc37"],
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
        row = build_symbol(closes, meta, full=False, ps_scale=ps_scale)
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
        breadth = "Широкое давление продавцов: большинство панели под MA200."
        now_do = "Защита / ОФЗ и качество; акции — только после возврата над MA200. Не ИИР."
    else:
        breadth = "Смешанная панель: часть над MA200, часть под."
        now_do = "Выбирать сильнее индекса (над MA200 + ROC>0), слабые не утяжелять. Не ИИР."

    as_of = max((c.get("as_of") or "") for c in cards) if cards else ""

    # Полные Dist-панели для каждого тикера сетки — чтобы Focus-селект работал без пересборки.
    focus_by_id: dict[str, dict[str, Any]] = {}
    for meta in grid:
        full = build_symbol(closes, meta, full=True, ps_scale=ps_scale)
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
            "roc37": full.get("roc37"),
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
                roc37=s["roc37"],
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
            "ps": c.get("ps"),
            "vs_ma200": c.get("vs_ma200"),
            "verdict": snapshot_verdict(c.get("dist_sma200"), c.get("bias")),
        }
        for c in cards
        if not c.get("error")
    ]

    # Slim ps_scale for client gallery (no heavy series)
    ps_scale_slim = {
        t: {
            "ps": (ps_scale.get(t) or {}).get("ps"),
            "floor": (ps_scale.get(t) or {}).get("floor"),
            "sales_bn": (ps_scale.get(t) or {}).get("sales_bn"),
            "name": (ps_scale.get(t) or {}).get("name"),
        }
        for t in list(GALLERY_EQUITY) + list(GALLERY_METALS)
        if t in ps_scale or PS_TICKER_ALIAS.get(t, "") in ps_scale
    }
    for t in list(ps_scale_slim):
        if ps_scale_slim[t].get("ps") is None and PS_TICKER_ALIAS.get(t) in ps_scale:
            alt = ps_scale[PS_TICKER_ALIAS[t]]
            ps_scale_slim[t] = {
                "ps": alt.get("ps"),
                "floor": alt.get("floor") or ps_scale_slim[t].get("floor"),
                "sales_bn": alt.get("sales_bn") or ps_scale_slim[t].get("sales_bn"),
                "name": alt.get("name") or ps_scale_slim[t].get("name"),
            }

    gallery = gallery_tiers()
    gallery["ps_scale"] = ps_scale_slim
    gallery["titles"] = {
        **{t: t for t in GALLERY_EQUITY},
        "GLDRUBF": "Золото · GLDRUBF",
        "SLVRUBF": "Серебро · SLVRUBF",
        "FIVE": "FIVE / X5",
        "SURG": "SURG / SNGS",
    }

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
        "gallery": gallery,
        "index_map": build_index_map(closes),
        "disclaimer": (
            "Материал не является индивидуальной инвестиционной рекомендацией (не ИИР). "
            "Breakout/breakdown — простые пересечения Close и SMA200, не полный TA-паттерн. "
            "P/S на карточке — прокси от цены при фиксированных продажах года."
        ),
    }


def write_indices_stocks_json(payload: dict[str, Any] | None = None) -> Path:
    DERIVED.mkdir(parents=True, exist_ok=True)
    path = DERIVED / "indices_stocks_scan.json"
    data = payload if payload is not None else build_indices_stocks_payload()
    slim = {
        k: v
        for k, v in data.items()
        if k not in {"grid", "focus", "focus_by_id", "index_map"}
    }
    index_map = data.get("index_map") or {}
    slim["index_map_meta"] = {
        "as_of": index_map.get("as_of"),
        "window": index_map.get("window"),
        "cards": [
            {
                k: c.get(k)
                for k in ("id", "title", "as_of", "last", "dist_52w", "vs_ma200", "error")
            }
            for c in (index_map.get("cards") or [])
        ],
    }
    slim["grid_meta"] = [
        {
            k: c.get(k)
            for k in (
                "id",
                "title",
                "kind",
                "vs_ma200",
                "dist_sma200",
                "roc37",
                "ps",
                "ps_floor",
                "look",
                "bias",
                "avoid",
            )
        }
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
