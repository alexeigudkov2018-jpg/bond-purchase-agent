"""Bullish Percent Index (BPI) по акциям терминала и секторам МОЕХ.

Наш Bullish Percent для рынка РФ. Общая идея ширины P&F:
  • по каждой акции — P&F (close, % box, 3-box reversal) → Buy/Sell;
  • BPI = 100 × (число на Buy) / N;
  • по ряду BPI — P&F 2.0 п.п. / 3-box → 6 режимов.

A/D Цвейга здесь не используем (отложено). Не ИИР.
"""
from __future__ import annotations

import csv
import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

ROOT = Path(__file__).resolve().parents[1]
CLEAN = ROOT / "data" / "clean"
DERIVED = ROOT / "data" / "derived"

STOCK_BOX_PCT = 0.02  # 2% ячейка по акции
STOCK_REVERSAL = 3
BPI_BOX = 2.0  # п.п. на ячейку самого BPI
BPI_REVERSAL = 3
LOOKBACK = 900  # ~3.5г — лупа листает историю на dual-графике
SMA_FAST = 20
SMA_SLOW = 50
MIN_MEMBERS = 2  # тонкие сектора (TL/CH) иначе годами без BPI

Column = Literal["X", "O"]
Signal = Literal["buy", "sell"]
Regime = Literal[
    "bull_alert",
    "bear_alert",
    "bull_confirmed",
    "bear_confirmed",
    "bull_correction",
    "bear_correction",
]

REGIME_RU: dict[str, str] = {
    "bull_overbought": "Бычье подтверждение · зона перекупленности (>70%)",
    "bull_confirmed": "Бычье подтверждение · спрос контролирует сектор",
    "bear_correction": "Медвежья коррекция · отскок на слабом рынке (<50%)",
    "bull_alert": "Бычий алерт · разворот снизу из перепроданности",
    "bear_alert": "Медвежий алерт · разворот с перекупленной вершины",
    "bull_correction": "Бычья коррекция · откат на сильном рынке (>50%)",
    "bear_control": "Медвежий контроль · давление продавцов (<50%)",
    "bear_confirmed": "Медведь подтверждён · глубокая перепроданность (<30%)",
}

READING_RULES = (
    "BPI — процент акций сектора на P&F-покупке (не adv/dec Цвейга).",
    "Общее правило: BPI > 50% за быков, < 50% за медведей; зоны 30% / 70% — крайности.",
    "Двойной график: сверху цена индекса сектора, снизу BPI — так ищут дивергенции.",
    "Медвежья дивергенция: цена делает более высокий максимум, а BPI — более низкий (участие сжимается).",
    "Бычья дивергенция: цена делает более низкий минимум, а BPI — более высокий (давление продаж слабеет).",
    "Алерт ≠ подтверждение; не торгуй BPI без подтверждения ценой. Не ИИР.",
)

# Какой ценовой ряд кладём над BPI
PRICE_PROXY: dict[str, str] = {
    "MOEX": "IMOEX",
    "TIER1": "MOEXBC",
    "TIER2": "MCXSM",
    "MOEXOG": "MOEXOG",
    "MOEXFN": "MOEXFN",
    "MOEXMM": "MOEXMM",
    "MOEXCN": "MOEXCN",
    "MOEXTL": "MOEXTL",
    "MOEXCH": "MOEXCH",
    "MOEXEU": "MOEXEU",
    "MOEXTN": "MOEXTN",
    "MOEXIT": "MOEXIT",
}

SECTOR_LABELS: dict[str, str] = {
    "MOEX": "Рынок терминала",
    "TIER1": "1-й эшелон",
    "TIER2": "2-й эшелон",
    "MOEXOG": "Нефтегаз",
    "MOEXFN": "Финансы",
    "MOEXMM": "Металлы и добыча",
    "MOEXCN": "Потребительский",
    "MOEXTL": "Телеком",
    "MOEXCH": "Химия",
    "MOEXEU": "Электроэнергетика",
    "MOEXTN": "Транспорт",
    "MOEXIT": "IT",
}

# Узкие сектора: берём ликвидные имена с длинной историей в prices_daily
# (иначе BPI пустой до осени 2025, а MOEXTL-индекс застыл с 19.03.2026).
BPI_SECTOR_MEMBERS: dict[str, tuple[str, ...]] = {
    "MOEXTL": ("MTSS", "RTKM", "MGTS"),
    "MOEXCH": ("PHOR", "KZOS", "AKRN", "ENPG"),
    "MOEXCN": ("MGNT", "OZON", "FIVE", "MVID", "BELU", "LENT"),
}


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


def _universes() -> dict[str, tuple[str, ...]]:
    try:
        from scripts.build_dashboard import EQUITY_UNIVERSE, RRG_SECTOR_STOCKS
        from scripts.indices_stocks_scan import TIER1_EQUITY

        equity = tuple(EQUITY_UNIVERSE)
        tier1 = tuple(TIER1_EQUITY)
        tier2 = tuple(t for t in equity if t not in set(tier1))
        out: dict[str, tuple[str, ...]] = {
            "MOEX": equity,
            "TIER1": tier1,
            "TIER2": tier2,
        }
        for code, members in RRG_SECTOR_STOCKS.items():
            out[code] = tuple(m[0] for m in members)
        out.update(BPI_SECTOR_MEMBERS)
        return out
    except Exception:
        base = {"MOEX": ("SBER", "GAZP", "LKOH", "ROSN", "NVTK", "YDEX", "T", "MOEX")}
        base.update(BPI_SECTOR_MEMBERS)
        return base


def load_closes(tickers: set[str]) -> dict[str, dict[str, float]]:
    out: dict[str, dict[str, float]] = {}
    path = CLEAN / "prices_daily.csv"
    if not path.exists():
        return out
    with path.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            t = (row.get("ticker") or "").strip()
            if t not in tickers:
                continue
            d = (row.get("date") or "")[:10]
            c = _num(row.get("close_adj"))
            if c is None:
                c = _num(row.get("close"))
            if not d or c is None or c <= 0:
                continue
            out.setdefault(t, {})[d] = c
    legacy = CLEAN / "yndx_legacy_daily.csv"
    if legacy.exists() and "YDEX" in tickers:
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


def load_index_closes(names: set[str]) -> dict[str, dict[str, float]]:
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


def sma(vals: list[float | None], n: int) -> list[float | None]:
    out: list[float | None] = [None] * len(vals)
    window: list[float] = []
    for i, v in enumerate(vals):
        if v is None:
            window = []
            continue
        window.append(float(v))
        if len(window) > n:
            window.pop(0)
        if len(window) == n:
            out[i] = sum(window) / n
    return out


def last_valid(vals: list[float | None]) -> float | None:
    for v in reversed(vals):
        if v is not None:
            return float(v)
    return None


# ─── Point & Figure ────────────────────────────────────────────────────────────


@dataclass
class PFState:
    column: Column = "X"
    box: float = 0.0  # current extreme box level (top for X, bottom for O)
    prev_x_high: float | None = None
    prev_o_low: float | None = None
    signal: Signal = "buy"
    column_start_box: float = 0.0
    started: bool = False


@dataclass
class PFStep:
    date: str
    column: Column
    box: float
    signal: Signal
    buy_now: bool = False
    sell_now: bool = False
    reversed: bool = False


def _pct_box_floor(price: float, box_pct: float) -> float:
    """Нижняя граница %-ячейки (логарифмическая шкала)."""
    if price <= 0 or box_pct <= 0:
        return 0.0
    step = math.log1p(box_pct)
    k = math.floor(math.log(price) / step)
    return math.exp(k * step)


def _pct_box_ceil(price: float, box_pct: float) -> float:
    if price <= 0 or box_pct <= 0:
        return 0.0
    step = math.log1p(box_pct)
    k = math.ceil(math.log(price) / step)
    return math.exp(k * step)


def _abs_box_floor(value: float, box: float) -> float:
    return math.floor(value / box) * box


def _abs_box_ceil(value: float, box: float) -> float:
    return math.ceil(value / box) * box


def walk_pf_percent(
    dates: list[str],
    closes: list[float | None],
    *,
    box_pct: float = STOCK_BOX_PCT,
    reversal: int = STOCK_REVERSAL,
) -> list[PFStep | None]:
    """Close-only P&F с процентной ячейкой. Возвращает шаг на каждую дату."""
    st = PFState()
    out: list[PFStep | None] = []
    for d, c in zip(dates, closes):
        if c is None or c <= 0:
            out.append(None)
            continue
        buy_now = sell_now = reversed_now = False
        if not st.started:
            st.started = True
            st.column = "X"
            st.box = _pct_box_floor(c, box_pct)
            st.column_start_box = st.box
            st.signal = "buy"
            out.append(
                PFStep(date=d, column="X", box=st.box, signal=st.signal)
            )
            continue

        if st.column == "X":
            up = _pct_box_floor(c, box_pct)
            if up > st.box:
                st.box = up
                if st.prev_x_high is not None and st.box > st.prev_x_high and st.signal != "buy":
                    st.signal = "buy"
                    buy_now = True
                elif st.prev_x_high is None:
                    # first X column establishes reference when we reverse later
                    pass
                if st.signal == "buy" and st.prev_x_high is not None and st.box > st.prev_x_high:
                    buy_now = buy_now or False
                # breakout buy: exceed prior X high
                if st.prev_x_high is not None and st.box > st.prev_x_high:
                    if st.signal != "buy":
                        st.signal = "buy"
                        buy_now = True
                    elif not buy_now:
                        # already buy; mark first break only once per column via buy_now on cross
                        pass
            # reversal down
            rev_level = st.box / ((1.0 + box_pct) ** reversal)
            if c <= rev_level:
                st.prev_x_high = st.box
                st.column = "O"
                st.box = _pct_box_ceil(c, box_pct)
                st.column_start_box = st.box
                reversed_now = True
                if st.prev_o_low is not None and st.box < st.prev_o_low:
                    st.signal = "sell"
                    sell_now = True
        else:  # O
            dn = _pct_box_ceil(c, box_pct)
            if dn < st.box:
                st.box = dn
                if st.prev_o_low is not None and st.box < st.prev_o_low:
                    if st.signal != "sell":
                        st.signal = "sell"
                        sell_now = True
            rev_level = st.box * ((1.0 + box_pct) ** reversal)
            if c >= rev_level:
                st.prev_o_low = st.box
                st.column = "X"
                st.box = _pct_box_floor(c, box_pct)
                st.column_start_box = st.box
                reversed_now = True
                if st.prev_x_high is not None and st.box > st.prev_x_high:
                    st.signal = "buy"
                    buy_now = True

        # ensure buy signal on X breakout even without prior sell
        if st.column == "X" and st.prev_x_high is not None and st.box > st.prev_x_high:
            if st.signal != "buy":
                st.signal = "buy"
                buy_now = True
        if st.column == "O" and st.prev_o_low is not None and st.box < st.prev_o_low:
            if st.signal != "sell":
                st.signal = "sell"
                sell_now = True

        out.append(
            PFStep(
                date=d,
                column=st.column,
                box=st.box,
                signal=st.signal,
                buy_now=buy_now,
                sell_now=sell_now,
                reversed=reversed_now,
            )
        )
    return out


def walk_pf_absolute(
    dates: list[str],
    values: list[float | None],
    *,
    box: float = BPI_BOX,
    reversal: int = BPI_REVERSAL,
) -> list[PFStep | None]:
    """P&F с абсолютной ячейкой (для BPI 0–100)."""
    st = PFState()
    out: list[PFStep | None] = []
    for d, v in zip(dates, values):
        if v is None:
            out.append(None)
            continue
        buy_now = sell_now = reversed_now = False
        if not st.started:
            st.started = True
            st.column = "X"
            st.box = _abs_box_floor(v, box)
            st.column_start_box = st.box
            st.signal = "buy"
            out.append(PFStep(date=d, column="X", box=st.box, signal=st.signal))
            continue

        if st.column == "X":
            up = _abs_box_floor(v, box)
            if up > st.box:
                st.box = up
                if st.prev_x_high is not None and st.box > st.prev_x_high and st.signal != "buy":
                    st.signal = "buy"
                    buy_now = True
            if v <= st.box - box * reversal:
                st.prev_x_high = st.box
                st.column = "O"
                st.box = _abs_box_ceil(v, box)
                st.column_start_box = st.box
                reversed_now = True
                if st.prev_o_low is not None and st.box < st.prev_o_low:
                    st.signal = "sell"
                    sell_now = True
        else:
            dn = _abs_box_ceil(v, box)
            if dn < st.box:
                st.box = dn
                if st.prev_o_low is not None and st.box < st.prev_o_low and st.signal != "sell":
                    st.signal = "sell"
                    sell_now = True
            if v >= st.box + box * reversal:
                st.prev_o_low = st.box
                st.column = "X"
                st.box = _abs_box_floor(v, box)
                st.column_start_box = st.box
                reversed_now = True
                if st.prev_x_high is not None and st.box > st.prev_x_high:
                    st.signal = "buy"
                    buy_now = True

        if st.column == "X" and st.prev_x_high is not None and st.box > st.prev_x_high:
            if st.signal != "buy":
                st.signal = "buy"
                buy_now = True
        if st.column == "O" and st.prev_o_low is not None and st.box < st.prev_o_low:
            if st.signal != "sell":
                st.signal = "sell"
                sell_now = True

        out.append(
            PFStep(
                date=d,
                column=st.column,
                box=st.box,
                signal=st.signal,
                buy_now=buy_now,
                sell_now=sell_now,
                reversed=reversed_now,
            )
        )
    return out


def classify_regime(
    *,
    signal: Signal,
    column: Column,
    value: float,
    column_start_box: float,
    reversed_into: bool,
) -> Regime:
    """Режим по порогу 50% и направлению последнего столбца P&F.

    Столбец X — шаг вверх, столбец O — шаг вниз.
    Зоны: >70, 50–70, 30–50, <30. Ровно 50% относится к зоне 50–70.
    """
    _ = (signal, column_start_box, reversed_into)
    if column == "X":
        if value > 70:
            return "bull_overbought"
        if value >= 50:
            return "bull_confirmed"
        if value >= 30:
            return "bear_correction"
        return "bull_alert"
    if value > 70:
        return "bear_alert"
    if value >= 50:
        return "bull_correction"
    if value >= 30:
        return "bear_control"
    return "bear_confirmed"


# ─── BPI series ───────────────────────────────────────────────────────────────


def build_bpi_series(
    dates: list[str],
    members: tuple[str, ...],
    closes: dict[str, dict[str, float]],
) -> tuple[list[float | None], list[int], list[int]]:
    """Для каждой даты: BPI%, n_buy, n_used."""
    # Precompute signal path per ticker on its own dates, then map to calendar
    signal_on: dict[str, dict[str, Signal]] = {}
    for t in members:
        series = closes.get(t) or {}
        if len(series) < 40:
            continue
        td = sorted(series)
        tc = [series[d] for d in td]
        steps = walk_pf_percent(td, tc)
        m: dict[str, Signal] = {}
        last: Signal | None = None
        for d, step in zip(td, steps):
            if step is None:
                if last is not None:
                    m[d] = last
                continue
            last = step.signal
            m[d] = last
        signal_on[t] = m

    bpi: list[float | None] = []
    n_buy: list[int] = []
    n_used: list[int] = []
    # carry-forward last known signal per ticker
    last_sig: dict[str, Signal] = {}
    for d in dates:
        buys = 0
        used = 0
        for t, m in signal_on.items():
            if d in m:
                last_sig[t] = m[d]
            sig = last_sig.get(t)
            if sig is None:
                continue
            used += 1
            if sig == "buy":
                buys += 1
        if used < MIN_MEMBERS:
            bpi.append(None)
            n_buy.append(0)
            n_used.append(used)
        else:
            bpi.append(100.0 * buys / used)
            n_buy.append(buys)
            n_used.append(used)
    return bpi, n_buy, n_used


def regime_series(
    dates: list[str], bpi: list[float | None]
) -> tuple[list[str | None], list[PFStep | None]]:
    steps = walk_pf_absolute(dates, bpi)
    # track column_start from steps
    regimes: list[str | None] = []
    col_start = 0.0
    for i, step in enumerate(steps):
        v = bpi[i]
        if step is None or v is None:
            regimes.append(None)
            continue
        if step.reversed or i == 0:
            col_start = step.box
        regimes.append(
            classify_regime(
                signal=step.signal,
                column=step.column,
                value=float(v),
                column_start_box=col_start,
                reversed_into=step.reversed,
            )
        )
    return regimes, steps


def color_band(bpi: float | None) -> str:
    if bpi is None:
        return "na"
    if bpi > 70:
        return "very_bull"
    if bpi >= 50:
        return "bull"
    if bpi >= 30:
        return "bear"
    return "very_bear"


def guide_for(regime: str | None, bpi: float | None) -> dict[str, str]:
    ru = REGIME_RU.get(regime or "", "Нет режима")
    if regime == "bull_overbought":
        return {
            "look": f"{ru}. BPI≈{_fmt(bpi, 1)}%, столбец X.",
            "bias": "Спрос широкий, но зона перекупленности: не наращивать риск пачкой, держать сильные сектора.",
            "avoid": "Не считать >70% автоматическим сигналом новой покупки.",
        }
    if regime == "bull_confirmed":
        return {
            "look": f"{ru}. BPI≈{_fmt(bpi, 1)}%, столбец X.",
            "bias": "Спрос контролирует сектор: покупки на откатах сильных имён.",
            "avoid": "Не продавать только потому что BPI уже выше 50%.",
        }
    if regime == "bear_correction":
        return {
            "look": f"{ru}. BPI≈{_fmt(bpi, 1)}%, столбец X при уровне ниже 50%.",
            "bias": "Отскок на слабом рынке: не принимать его за смену режима, пока BPI не вернётся выше 50%.",
            "avoid": "Не наращивать акции на первом отскоке столбца X ниже 50%.",
        }
    if regime == "bull_alert":
        return {
            "look": f"{ru}. BPI≈{_fmt(bpi, 1)}%, столбец X из зоны ниже 30%.",
            "bias": "Разворот снизу: осторожный набор только лидеров, без all-in.",
            "avoid": "Не считать алерт подтверждённым дном без возврата BPI выше 50%.",
        }
    if regime == "bear_alert":
        return {
            "look": f"{ru}. BPI≈{_fmt(bpi, 1)}%, столбец O с зоны выше 70%.",
            "bias": "Разворот с вершины: подтянуть стопы и сократить слабые имена.",
            "avoid": "Не игнорировать разворот вниз только потому что индекс ещё высок.",
        }
    if regime == "bull_correction":
        return {
            "look": f"{ru}. BPI≈{_fmt(bpi, 1)}%, столбец O при уровне выше 50%.",
            "bias": "Откат на сильном рынке: держать ядро и смотреть покупки сильных секторов.",
            "avoid": "Не закрывать весь риск на обычной коррекции выше 50%.",
        }
    if regime == "bear_control":
        return {
            "look": f"{ru}. BPI≈{_fmt(bpi, 1)}%, столбец O.",
            "bias": "Держать приоритет ОФЗ и выбирать акции только в сильных секторах (BPI ≥ 60%).",
            "avoid": "Не усреднять широкий рынок, пока BPI ниже 50% и столбец O.",
        }
    if regime == "bear_confirmed":
        return {
            "look": f"{ru}. BPI≈{_fmt(bpi, 1)}%, столбец O.",
            "bias": "Глубокая перепроданность: приоритет ОФЗ, акции только после разворота столбца вверх.",
            "avoid": "Не объявлять дно, пока столбец остаётся O ниже 30%.",
        }
    return {
        "look": "Смотри уровень 30/50/70 и направление последнего столбца.",
        "bias": "Сначала режим BPI, потом отдельные акции.",
        "avoid": "Не торговать BPI в одиночку без цены сектора.",
    }


def _local_extrema(
    values: list[float | None], *, kind: str, wing: int = 5
) -> list[tuple[int, float]]:
    """Простые локальные max/min с окном wing."""
    out: list[tuple[int, float]] = []
    n = len(values)
    for i in range(wing, n - wing):
        v = values[i]
        if v is None:
            continue
        window = [values[j] for j in range(i - wing, i + wing + 1)]
        if any(x is None for x in window):
            continue
        nums = [float(x) for x in window]  # type: ignore[arg-type]
        if kind == "high" and float(v) >= max(nums):
            out.append((i, float(v)))
        elif kind == "low" and float(v) <= min(nums):
            out.append((i, float(v)))
    return out


def detect_divergence(
    price: list[float | None], bpi: list[float | None], *, lookback: int = 160
) -> dict[str, Any] | None:
    """Последняя явная дивергенция на окне lookback (swing highs/lows)."""
    if len(price) < 40 or len(bpi) < 40:
        return None
    sl = slice(-min(lookback, len(price)), None)
    p = list(price[sl])
    b = list(bpi[sl])
    ph = _local_extrema(p, kind="high")
    bh = _local_extrema(b, kind="high")
    pl = _local_extrema(p, kind="low")
    bl = _local_extrema(b, kind="low")

    def last_two(xs: list[tuple[int, float]]) -> tuple[tuple[int, float], tuple[int, float]] | None:
        if len(xs) < 2:
            return None
        return xs[-2], xs[-1]

    # bearish: price HH, BPI LH
    pp = last_two(ph)
    bb = last_two(bh)
    if pp and bb:
        (i1, pv1), (i2, pv2) = pp
        (j1, bv1), (j2, bv2) = bb
        # roughly aligned swings (same order)
        if i2 > i1 and j2 > j1 and pv2 > pv1 and bv2 < bv1:
            return {
                "kind": "bear",
                "title": "Медвежья дивергенция",
                "text": (
                    f"Цена: более высокий максимум ({_fmt(pv1)} → {_fmt(pv2)}), "
                    f"BPI: более низкий ({_fmt(bv1, 1)}% → {_fmt(bv2, 1)}%). "
                    f"Участие сжимается при росте цены."
                ),
                "price_idx": [i1, i2],
                "bpi_idx": [j1, j2],
            }
    # bullish: price LL, BPI HL
    pp = last_two(pl)
    bb = last_two(bl)
    if pp and bb:
        (i1, pv1), (i2, pv2) = pp
        (j1, bv1), (j2, bv2) = bb
        if i2 > i1 and j2 > j1 and pv2 < pv1 and bv2 > bv1:
            return {
                "kind": "bull",
                "title": "Бычья дивергенция",
                "text": (
                    f"Цена: более низкий минимум ({_fmt(pv1)} → {_fmt(pv2)}), "
                    f"BPI: более высокий ({_fmt(bv1, 1)}% → {_fmt(bv2, 1)}%). "
                    f"Продажи слабеют при падении цены."
                ),
                "price_idx": [i1, i2],
                "bpi_idx": [j1, j2],
            }
    return None


def render_line_svg(
    *,
    title: str,
    subtitle: str,
    dates: list[str],
    series: list[dict[str, Any]],
    hlines: list[tuple[float, str, str]] | None = None,
    as_of: str,
    height: int = 220,
) -> str:
    w, h = 720, height
    pad_l, pad_r, pad_t, pad_b = 48, 56, 36, 28
    x0, x1 = pad_l, w - pad_r
    y0, y1 = pad_t, h - pad_b
    vals: list[float] = []
    for ln in series:
        vals.extend(v for v in ln["values"] if v is not None)
    if hlines:
        vals.extend(hv for hv, _, _ in hlines)
    if not vals:
        vals = [0.0, 100.0]
    vmin, vmax = min(vals), max(vals)
    if vmax <= vmin:
        vmax = vmin + 1
    pad = (vmax - vmin) * 0.08
    vmin, vmax = vmin - pad, vmax + pad
    n = max(len(dates), 1)

    def xm(i: int) -> float:
        return x0 + (x1 - x0) * (i / max(n - 1, 1))

    def ym(v: float) -> float:
        return y1 - (y1 - y0) * ((v - vmin) / (vmax - vmin))

    parts = [
        f'<svg viewBox="0 0 {w} {h}" class="bp-svg" role="img" aria-label="{_escape(title)}">',
        f'<text x="{pad_l}" y="14" class="bp-title">{_escape(title)}</text>',
        f'<text x="{pad_l}" y="28" class="bp-sub">{_escape(subtitle)}</text>',
        f'<text x="{w - pad_r}" y="14" text-anchor="end" class="bp-asof">срез {_escape(as_of)}</text>',
        f'<rect x="{x0}" y="{y0}" width="{x1 - x0}" height="{y1 - y0}" fill="#fbf8f0" stroke="#d0c6b0"/>',
    ]
    for frac in (0.0, 0.5, 1.0):
        yy = y0 + (y1 - y0) * frac
        gv = vmax - (vmax - vmin) * frac
        parts.append(f'<line x1="{x0}" y1="{yy:.1f}" x2="{x1}" y2="{yy:.1f}" stroke="#e8e4da"/>')
        parts.append(
            f'<text x="{x0 - 6}" y="{yy + 3:.1f}" text-anchor="end" class="bp-axis">{_fmt(gv, 1)}</text>'
        )
    if hlines:
        for hi, (hv, label, col) in enumerate(hlines):
            yy = ym(hv)
            parts.append(
                f'<line x1="{x0}" y1="{yy:.1f}" x2="{x1}" y2="{yy:.1f}" stroke="{col}" '
                f'stroke-width="1.2" stroke-dasharray="4 3"/>'
            )
            tx = x0 + 4 + (hi % 3) * 90
            parts.append(
                f'<text x="{tx:.1f}" y="{yy - 4:.1f}" class="bp-zone" fill="{col}">{_escape(label)}</text>'
            )
    for ln in series:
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
            pts.append(f"{xm(i):.1f},{ym(float(v)):.1f}")
        if pts:
            parts.append(
                f'<polyline points="{" ".join(pts)}" fill="none" stroke="{ln["color"]}" '
                f'stroke-width="{ln.get("width", 1.5)}"/>'
            )
    last = last_valid(series[0]["values"]) if series else None
    if last is not None:
        yy = ym(last)
        parts.append(
            f'<rect x="{x1 + 2}" y="{yy - 9:.1f}" width="50" height="16" fill="#1565c0" rx="2"/>'
            f'<text x="{x1 + 27}" y="{yy + 3:.1f}" text-anchor="middle" class="bp-last">{_fmt(last, 1)}</text>'
        )
    parts.append("</svg>")
    return "".join(parts)


def _polyline(
    parts: list[str],
    *,
    values: list[float | None],
    n: int,
    xm,
    ym,
    color: str,
    width: float,
) -> None:
    pts: list[str] = []
    for i, v in enumerate(values):
        if v is None:
            if pts:
                parts.append(
                    f'<polyline points="{" ".join(pts)}" fill="none" stroke="{color}" '
                    f'stroke-width="{width}"/>'
                )
                pts = []
            continue
        pts.append(f"{xm(i):.1f},{ym(float(v)):.1f}")
    if pts:
        parts.append(
            f'<polyline points="{" ".join(pts)}" fill="none" stroke="{color}" '
            f'stroke-width="{width}"/>'
        )


def render_dual_svg(
    *,
    title: str,
    price_label: str,
    dates: list[str],
    price: list[float | None],
    bpi: list[float | None],
    bpi_sma20: list[float | None] | None = None,
    bpi_sma50: list[float | None] | None = None,
    divergence: dict[str, Any] | None = None,
    as_of: str,
    height: int = 360,
) -> str:
    """Два поля: цена сверху, BPI снизу — для дивергенций как XLK / $BPINFO."""
    w, h = 720, height
    pad_l, pad_r, pad_t, pad_b = 52, 58, 40, 22
    gap = 10
    x0, x1 = pad_l, w - pad_r
    top_h = int((h - pad_t - pad_b - gap) * 0.55)
    bot_h = h - pad_t - pad_b - gap - top_h
    ty0, ty1 = pad_t, pad_t + top_h
    by0, by1 = ty1 + gap, ty1 + gap + bot_h
    n = max(len(dates), 1)

    def xm(i: int) -> float:
        return x0 + (x1 - x0) * (i / max(n - 1, 1))

    def scale(vals: list[float | None], y_top: float, y_bot: float, extra: list[float] | None = None):
        nums = [float(v) for v in vals if v is not None]
        if extra:
            nums.extend(extra)
        if not nums:
            nums = [0.0, 1.0]
        vmin, vmax = min(nums), max(nums)
        if vmax <= vmin:
            vmax = vmin + 1
        pad = (vmax - vmin) * 0.08
        vmin, vmax = vmin - pad, vmax + pad

        def ym(v: float) -> float:
            return y_bot - (y_bot - y_top) * ((v - vmin) / (vmax - vmin))

        return vmin, vmax, ym

    _, _, pym = scale(price, ty0, ty1)
    _, _, bym = scale(bpi, by0, by1, extra=[30.0, 50.0, 70.0])

    div_note = ""
    if divergence:
        div_note = f" · {divergence.get('title')}"
    parts = [
        f'<svg viewBox="0 0 {w} {h}" class="bp-svg bp-dual" role="img" aria-label="{_escape(title)}">',
        f'<text x="{pad_l}" y="14" class="bp-title">{_escape(title)}</text>',
        f'<text x="{pad_l}" y="28" class="bp-sub">сверху {_escape(price_label)} · снизу BPI'
        f"{_escape(div_note)}</text>",
        f'<text x="{w - pad_r}" y="14" text-anchor="end" class="bp-asof">срез {_escape(as_of)}</text>',
        f'<rect x="{x0}" y="{ty0}" width="{x1 - x0}" height="{ty1 - ty0}" fill="#fbf8f0" stroke="#d0c6b0"/>',
        f'<rect x="{x0}" y="{by0}" width="{x1 - x0}" height="{by1 - by0}" fill="#fbf8f0" stroke="#d0c6b0"/>',
        f'<text x="{x0 + 4}" y="{ty0 + 12}" class="bp-zone" fill="#333">цена</text>',
        f'<text x="{x0 + 4}" y="{by0 + 12}" class="bp-zone" fill="#333">BPI %</text>',
    ]
    _polyline(parts, values=price, n=n, xm=xm, ym=pym, color="#111", width=1.6)
    last_px = last_valid(price)
    if last_px is not None:
        yy = pym(last_px)
        parts.append(
            f'<rect x="{x1 + 2}" y="{yy - 9:.1f}" width="54" height="16" fill="#111" rx="2"/>'
            f'<text x="{x1 + 29}" y="{yy + 3:.1f}" text-anchor="middle" class="bp-last">{_fmt(last_px)}</text>'
        )

    for hv, label, col in (
        (70.0, "70", "#c62828"),
        (50.0, "50", "#6a1b9a"),
        (30.0, "30", "#2e7d32"),
    ):
        yy = bym(hv)
        parts.append(
            f'<line x1="{x0}" y1="{yy:.1f}" x2="{x1}" y2="{yy:.1f}" stroke="{col}" '
            f'stroke-width="1.1" stroke-dasharray="4 3"/>'
        )
        parts.append(
            f'<text x="{x0 + 4}" y="{yy - 3:.1f}" class="bp-zone" fill="{col}">{label}</text>'
        )
    _polyline(parts, values=bpi, n=n, xm=xm, ym=bym, color="#111", width=1.7)
    if bpi_sma20:
        _polyline(parts, values=bpi_sma20, n=n, xm=xm, ym=bym, color="#1565c0", width=1.1)
    if bpi_sma50:
        _polyline(parts, values=bpi_sma50, n=n, xm=xm, ym=bym, color="#c62828", width=1.1)
    last_b = last_valid(bpi)
    if last_b is not None:
        yy = bym(last_b)
        parts.append(
            f'<rect x="{x1 + 2}" y="{yy - 9:.1f}" width="46" height="16" fill="#1565c0" rx="2"/>'
            f'<text x="{x1 + 25}" y="{yy + 3:.1f}" text-anchor="middle" class="bp-last">{_fmt(last_b, 1)}</text>'
        )

    # divergence markers on both panes
    if divergence:
        col = "#c62828" if divergence.get("kind") == "bear" else "#2e7d32"
        for i in divergence.get("price_idx") or []:
            if 0 <= int(i) < n and price[int(i)] is not None:
                parts.append(
                    f'<circle cx="{xm(int(i)):.1f}" cy="{pym(float(price[int(i)])):.1f}" '
                    f'r="4" fill="{col}" fill-opacity="0.85"/>'
                )
        for i in divergence.get("bpi_idx") or []:
            if 0 <= int(i) < n and bpi[int(i)] is not None:
                parts.append(
                    f'<circle cx="{xm(int(i)):.1f}" cy="{bym(float(bpi[int(i)])):.1f}" '
                    f'r="4" fill="{col}" fill-opacity="0.85"/>'
                )
        # connect last two swings lightly
        pi = divergence.get("price_idx") or []
        bi = divergence.get("bpi_idx") or []
        if len(pi) == 2 and all(price[int(i)] is not None for i in pi):
            parts.append(
                f'<line x1="{xm(int(pi[0])):.1f}" y1="{pym(float(price[int(pi[0])])):.1f}" '
                f'x2="{xm(int(pi[1])):.1f}" y2="{pym(float(price[int(pi[1])])):.1f}" '
                f'stroke="{col}" stroke-width="1" stroke-dasharray="3 2" opacity="0.7"/>'
            )
        if len(bi) == 2 and all(bpi[int(i)] is not None for i in bi):
            parts.append(
                f'<line x1="{xm(int(bi[0])):.1f}" y1="{bym(float(bpi[int(bi[0])])):.1f}" '
                f'x2="{xm(int(bi[1])):.1f}" y2="{bym(float(bpi[int(bi[1])])):.1f}" '
                f'stroke="{col}" stroke-width="1" stroke-dasharray="3 2" opacity="0.7"/>'
            )

    # date ends
    if dates:
        parts.append(
            f'<text x="{x0}" y="{h - 6}" class="bp-axis">{_escape(dates[0][:7])}</text>'
        )
        parts.append(
            f'<text x="{x1}" y="{h - 6}" text-anchor="end" class="bp-axis">{_escape(dates[-1][:7])}</text>'
        )
    parts.append("</svg>")
    return "".join(parts)


def equal_weight_rebased(
    dates: list[str],
    members: tuple[str, ...],
    closes: dict[str, dict[str, float]],
    min_n: int = 2,
) -> list[float | None]:
    """Равновесный индекс: каждая акция = 100 на первом своём дне в окне."""
    base: dict[str, float] = {}
    out: list[float | None] = []
    for day in dates:
        xs: list[float] = []
        for t in members:
            v = (closes.get(t) or {}).get(day)
            if v is None or v <= 0:
                continue
            if t not in base:
                base[t] = float(v)
            xs.append(100.0 * float(v) / base[t])
        out.append((sum(xs) / len(xs)) if len(xs) >= min_n else None)
    return out


def build_group_card(
    code: str,
    members: tuple[str, ...],
    dates: list[str],
    closes: dict[str, dict[str, float]],
    index_closes: dict[str, dict[str, float]],
) -> dict[str, Any]:
    bpi, n_buy, n_used = build_bpi_series(dates, members, closes)
    regimes, pf_steps = regime_series(dates, bpi)
    # display window
    if len(dates) > LOOKBACK:
        sl = slice(-LOOKBACK, None)
    else:
        sl = slice(None)
    d = dates[sl]
    b = bpi[sl]
    r = regimes[sl]
    nb = n_buy[sl]
    nu = n_used[sl]
    sma20 = sma(b, SMA_FAST)
    sma50 = sma(b, SMA_SLOW)
    as_of = d[-1] if d else ""
    last_bpi = last_valid(b)
    last_reg = None
    for x in reversed(r):
        if x:
            last_reg = x
            break
    last_n_buy = nb[-1] if nb else 0
    last_n = nu[-1] if nu else 0
    proxy = PRICE_PROXY.get(code, "IMOEX")
    idx_map = index_closes.get(proxy) or index_closes.get(code) or index_closes.get("IMOEX") or {}
    idx_vals = [idx_map.get(x) for x in d]
    # if sector index too short / stale (MOEXTL застыл), equal-weight rebased index
    valid_idx = sum(1 for v in idx_vals if v is not None)
    last_idx_i = -1
    for i, v in enumerate(idx_vals):
        if v is not None:
            last_idx_i = i
    stale_tail = last_idx_i >= 0 and (len(idx_vals) - 1 - last_idx_i) > 40
    if valid_idx < 40 or stale_tail:
        idx_vals = equal_weight_rebased(d, members, closes, min_n=max(2, MIN_MEMBERS // 2))
        proxy = f"EW:{code}"

    div = detect_divergence(idx_vals, b)
    svg = render_line_svg(
        title=f"{code} · BPI",
        subtitle=f"P&F Buy% · N≈{last_n} · SMA{SMA_FAST}/{SMA_SLOW} · {REGIME_RU.get(last_reg or '', '—')}",
        dates=d,
        series=[
            {"values": b, "color": "#111", "width": 1.8},
            {"values": sma20, "color": "#1565c0", "width": 1.2},
            {"values": sma50, "color": "#c62828", "width": 1.2},
        ],
        hlines=[
            (70.0, "70%", "#c62828"),
            (50.0, "50%", "#6a1b9a"),
            (30.0, "30%", "#2e7d32"),
        ],
        as_of=as_of,
        height=180,
    )
    svg_dual = render_dual_svg(
        title=f"{code} · {SECTOR_LABELS.get(code, code)} · цена + BPI",
        price_label=proxy,
        dates=d,
        price=idx_vals,
        bpi=b,
        bpi_sma20=sma20,
        bpi_sma50=sma50,
        divergence=div,
        as_of=as_of,
        height=340,
    )
    guide = guide_for(last_reg, last_bpi)
    if div:
        guide = {
            **guide,
            "look": f"{div['title']}: {div['text']} Режим: {REGIME_RU.get(last_reg or '', '—')}.",
            "bias": (
                "Ждать подтверждения ценой (пробой/отбой). "
                + (guide.get("bias") or "")
            ),
        }
    spark_n = min(60, len(b))
    spark = [None if v is None else round(float(v), 2) for v in b[-spark_n:]]

    return {
        "id": code,
        "title": SECTOR_LABELS.get(code, code),
        "members": list(members),
        "n_members": len(members),
        "as_of": as_of,
        "bpi": None if last_bpi is None else round(last_bpi, 2),
        "n_buy": last_n_buy,
        "n_used": last_n,
        "regime": last_reg,
        "regime_title": REGIME_RU.get(last_reg or "", "—"),
        "band": color_band(last_bpi),
        "sma20": None if last_valid(sma20) is None else round(last_valid(sma20) or 0, 2),
        "sma50": None if last_valid(sma50) is None else round(last_valid(sma50) or 0, 2),
        "column": None if not pf_steps else (pf_steps[sl][-1].column if pf_steps[sl][-1] else None),
        "signal": None if not pf_steps else (pf_steps[sl][-1].signal if pf_steps[sl][-1] else None),
        "spark": spark,
        "svg": svg,
        "svg_dual": svg_dual,
        "price_proxy": proxy,
        "index_last": last_valid(idx_vals),
        # Ряды для клиентской лупы (окно истории без viewBox-хаков).
        "series": {
            "dates": d,
            "price": [None if v is None else round(float(v), 2) for v in idx_vals],
            "bpi": [None if v is None else round(float(v), 2) for v in b],
            "sma20": [None if v is None else round(float(v), 2) for v in sma20],
            "sma50": [None if v is None else round(float(v), 2) for v in sma50],
        },
        "divergence": (
            None
            if not div
            else {
                "kind": div["kind"],
                "title": div["title"],
                "text": div["text"],
            }
        ),
        **guide,
    }


def build_verdict(
    market: dict[str, Any],
    sectors: list[dict[str, Any]],
    *,
    all_groups: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    reg = market.get("regime")
    bpi = market.get("bpi")
    title = market.get("regime_title") or "Нет режима"
    ranked = sorted(
        [s for s in sectors if s.get("bpi") is not None],
        key=lambda s: float(s["bpi"]),
        reverse=True,
    )
    strong = ", ".join(f"{s['id']} {_fmt(s['bpi'], 0)}%" for s in ranked[:3]) if ranked else "—"
    weak = ", ".join(f"{s['id']} {_fmt(s['bpi'], 0)}%" for s in ranked[-3:][::-1]) if ranked else "—"
    guide = guide_for(reg, bpi)
    divs = [
        g
        for g in (all_groups or sectors)
        if g.get("divergence")
    ]
    div_txt = ""
    if divs:
        bits = [
            f"{g['id']} ({g['divergence']['title']})"
            for g in divs[:4]
        ]
        div_txt = " Дивергенции цена↔BPI: " + ", ".join(bits) + "."
    text = (
        f"Рынок терминала: BPI {_fmt(bpi, 1)}% ({market.get('n_buy')}/{market.get('n_used')} на P&F Buy). "
        f"Сильнее по участию: {strong}. Слабее: {weak}.{div_txt}"
    )
    now_do = guide["bias"]
    if market.get("divergence"):
        now_do = market["divergence"]["text"] + " " + now_do
    if reg in ("bull_confirmed", "bull_overbought", "bull_alert"):
        code = "bullish"
    elif reg in ("bear_control", "bear_correction"):
        code = "caution"
    elif reg in ("bear_confirmed", "bear_alert", "bull_correction"):
        code = "bearish" if reg != "bull_correction" else "mixed"
    else:
        code = "mixed"
    return {
        "code": code,
        "title": title,
        "text": text,
        "now_do": now_do + " Не ИИР.",
        "avoid": guide["avoid"],
        "divergences": [
            {"id": g["id"], **g["divergence"]} for g in divs
        ],
    }


def build_bpi_payload() -> dict[str, Any]:
    universes = _universes()
    all_tickers: set[str] = set()
    for mem in universes.values():
        all_tickers.update(mem)
    closes = load_closes(all_tickers)
    # calendar = sorted union of MOEX members dates
    cal: set[str] = set()
    for t in universes.get("MOEX", ()):
        cal.update((closes.get(t) or {}).keys())
    dates = sorted(cal)
    if not dates:
        return {
            "as_of": "",
            "reading_rules": list(READING_RULES),
            "verdict": {"code": "mixed", "title": "Нет данных", "text": "Нет цен.", "now_do": "—"},
            "market": {},
            "groups": [],
            "disclaimer": "Не ИИР.",
        }

    idx_names = set(PRICE_PROXY.values()) | {
        c for c in universes if c.startswith("MOEX")
    } | {"IMOEX", "MOEXBC", "MCXSM"}
    index_closes = load_index_closes(idx_names)

    order = (
        "MOEX",
        "TIER1",
        "TIER2",
        "MOEXOG",
        "MOEXFN",
        "MOEXMM",
        "MOEXCN",
        "MOEXTL",
        "MOEXCH",
        "MOEXEU",
        "MOEXTN",
        "MOEXIT",
    )
    cards: list[dict[str, Any]] = []
    for code in order:
        mem = universes.get(code)
        if not mem:
            continue
        cards.append(build_group_card(code, mem, dates, closes, index_closes))

    market = next((c for c in cards if c["id"] == "MOEX"), cards[0] if cards else {})
    sectors = [c for c in cards if c["id"] not in ("MOEX", "TIER1", "TIER2")]
    tiers = [c for c in cards if c["id"] in ("TIER1", "TIER2")]
    verdict = build_verdict(market, sectors, all_groups=cards)

    return {
        "as_of": market.get("as_of") or (dates[-1] if dates else ""),
        "source": "MOEX daily closes · наш P&F Buy% для рынка РФ",
        "method": {
            "stock_pf": f"close-only, box {STOCK_BOX_PCT:.0%}, reversal {STOCK_REVERSAL}",
            "bpi_pf": f"box {BPI_BOX} п.п., reversal {BPI_REVERSAL} (≥{BPI_BOX * BPI_REVERSAL:.0f}% разворот)",
            "note": "Наш процентный бокс P&F для акций РФ, не классический фиксированный бокс. A/D Цвейга отложено.",
        },
        "reading_rules": list(READING_RULES),
        "verdict": verdict,
        "market": market,
        "tiers": tiers,
        "sectors": sectors,
        "groups": cards,
        "regime_legend": [{"id": k, "title": v} for k, v in REGIME_RU.items()],
        "disclaimer": (
            "Не является индивидуальной инвестиционной рекомендацией (не ИИР). "
            "Наш Bullish Percent для рынка РФ: формулы, окна и пропорции наши; общая идея ширины P&F."
        ),
    }


def write_bpi_json(payload: dict[str, Any] | None = None) -> Path:
    DERIVED.mkdir(parents=True, exist_ok=True)
    path = DERIVED / "bullish_percent.json"
    data = payload if payload is not None else build_bpi_payload()
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


if __name__ == "__main__":
    p = build_bpi_payload()
    write_bpi_json(p)
    print("as_of", p.get("as_of"))
    print("verdict", (p.get("verdict") or {}).get("title"))
    m = p.get("market") or {}
    print("MOEX BPI", m.get("bpi"), m.get("regime"), f"{m.get('n_buy')}/{m.get('n_used')}")
    for s in p.get("sectors") or []:
        print(f"  {s['id']:7} {s.get('bpi')}  {s.get('regime')}  n={s.get('n_used')}")
