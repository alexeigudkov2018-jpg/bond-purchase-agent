#!/usr/bin/env python3
"""Недельный отчёт: Пламмер + KCT + фундаментал (MOEX ISS + smart-lab кэш)."""
from __future__ import annotations

import argparse
import json
import re
import ssl
import urllib.request
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
FUND_CACHE = ROOT / "data" / "raw" / "fundamentals"
UA = "bond-purchase-agent/1.0"

TIER1 = [
    "SBER", "GAZP", "LKOH", "ROSN", "NVTK", "GMKN", "PLZL", "TATN", "SNGS", "MTSS",
    "CHMF", "MGNT", "PHOR", "TRNFP", "YDEX", "X5", "OZON", "MOEX", "AFLT", "VTBR",
    "ALRS", "RTKM", "RUAL", "CBOM", "T",
]
TIER2 = [
    "NLMK", "MAGN", "MTLR", "SIBN", "BANE", "HYDR", "MSRS", "MRKC", "MRKV", "MRKU",
    "MRKP", "MRKZ", "LSNG", "MSNG", "OGKB", "FEES", "UPRO", "ENPG", "UGLD", "CNRU",
    "AKRN", "APTK", "BSPB", "DOMRF", "RAGR", "KMAZ", "NMTP", "RASP", "PIKK", "SMLT",
    "ASTR", "SOFL", "NKNC",
]

NAMES = {
    "SBER": "ПАО Сбербанк",
    "GAZP": "ПАО «Газпром»",
    "LKOH": "ПАО «ЛУКОЙЛ»",
    "ROSN": "ПАО «НК «Роснефть»",
    "NVTK": "ПАО «НОВАТЭК»",
    "GMKN": "ПАО «ГМК «Норильский никель»",
    "PLZL": "ПАО «Полюс»",
    "TATN": "ПАО «Татнефть»",
    "SNGS": "ПАО «Сургутнефтегаз»",
    "MTSS": "ПАО «МТС»",
    "CHMF": "ПАО «Северсталь»",
    "MGNT": "ПАО «Магнит»",
    "PHOR": "ПАО «ФосАгро»",
    "TRNFP": "ПАО «Транснефть» (прив.)",
    "YDEX": "МКПАО «Яндекс»",
    "X5": "Корпоративный Центр ИКС 5",
    "OZON": "МКПАО «Озон»",
    "MOEX": "ПАО «Московская Биржа»",
    "AFLT": "ПАО «Аэрофлот»",
    "VTBR": "Банк ВТБ (ПАО)",
    "ALRS": "АК «АЛРОСА»",
    "RTKM": "ПАО «Ростелеком»",
    "RUAL": "МКПАО «РУСАЛ»",
    "CBOM": "МКБ",
    "T": "МКПАО «Т-Технологии»",
}

# Эталонные даты из памятки «Ценовой пульс Пламмера — правила лонга и шорта» (визуальное сопоставление → snap к ISS).
PDF_REFERENCE_WEEKS: dict[str, dict[str, str]] = {
    "SBER": {
        "0": "2018-08-24",
        "1": "2019-12-27",
        "2": "2020-03-13",
        "3": "2021-10-15",
        "a": "2022-04-01",
        "b": "2022-10-07",
        "B": "2024-06-28",
        "C": "2026-07-19",
    },
    "GAZP": {
        "0": "2018-04-06",
        "1": "2019-11-08",
        "2": "2020-10-30",
        "3": "2021-10-01",
        "a": "2022-06-17",
        "b": "2024-12-13",
        "B": "2025-02-14",
        "C": "2026-07-19",
    },
    "ROSN": {
        "0": "2020-03-13",
        "1": "2020-06-05",
        "2": "2020-10-30",
        "3": "2021-10-15",
        "a": "2022-04-01",
        "b": "2022-09-30",
        "B": "2024-01-05",
        "C": "2026-07-19",
    },
}

# Ручная донастройка якорей (индекс свечи) при необходимости: ticker -> {letter: idx}
MANUAL_ANCHORS: dict[str, dict[str, int]] = {}

# Какая цена берётся в таблице (экстремум недели)
ANCHOR_SIDE: dict[str, str] = {
    "0": "low",
    "1": "high",
    "2": "low",
    "3": "high",
    "a": "shock",  # первый шок после 3: low или high по контексту
    "b": "low",
    "B": "high",
    "C": "low",
}

FIB_LEVELS = [0.236, 0.382, 0.5, 0.618, 0.786]
LETTERS_IMPULSE = ["0", "1", "2", "3"]
LETTERS_CORR = ["a", "b", "B", "C"]


@dataclass
class Bar:
    begin: datetime
    open: float
    high: float
    low: float
    close: float


def ssl_ctx():
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    return ctx


def fetch_weekly(ticker: str, from_date: str = "2016-01-01") -> list[Bar]:
    rows: list[dict] = []
    start = 0
    while True:
        url = (
            f"https://iss.moex.com/iss/engines/stock/markets/shares/securities/{ticker}/candles.json"
            f"?interval=7&from={from_date}&iss.meta=off&iss.only=candles&start={start}"
        )
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        last_err: Exception | None = None
        data = None
        for attempt in range(4):
            try:
                with urllib.request.urlopen(req, timeout=90, context=ssl_ctx()) as resp:
                    data = json.loads(resp.read().decode())
                break
            except Exception as exc:  # noqa: BLE001 — retry ISS
                last_err = exc
                if attempt < 3:
                    import time

                    time.sleep(2**attempt)
        if data is None:
            raise last_err or RuntimeError("ISS candles fetch failed")
        block = data.get("candles", {})
        cols = block.get("columns", [])
        batch = block.get("data", [])
        if not batch:
            break
        for row in batch:
            rows.append(dict(zip(cols, row)))
        if len(batch) < 500:
            break
        start += 500
    bars = []
    for r in rows:
        bars.append(
            Bar(
                begin=datetime.fromisoformat(r["begin"][:19]),
                open=float(r["open"]),
                high=float(r["high"]),
                low=float(r["low"]),
                close=float(r["close"]),
            )
        )
    return bars


def fetch_last_price_tqbr(ticker: str) -> tuple[float, str]:
    url = (
        f"https://iss.moex.com/iss/engines/stock/markets/shares/boards/TQBR/securities/{ticker}.json"
        "?iss.only=marketdata&iss.meta=off"
    )
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60, context=ssl_ctx()) as resp:
        data = json.loads(resp.read().decode())
    md = data.get("marketdata", {})
    cols = md.get("columns", [])
    rows = md.get("data", [])
    if not rows:
        raise RuntimeError(f"no marketdata for {ticker}")
    row = dict(zip(cols, rows[0]))
    price = float(row.get("LAST") or row.get("LCURRENTPRICE") or row.get("LEGALCLOSEPRICE"))
    ts = str(row.get("UPDATETIME") or row.get("SYSTIME") or "")
    return price, ts


def local_extrema(indices: list[int], values: list[float], order: int, kind: str) -> list[int]:
    out = []
    for i in range(order, len(values) - order):
        window = values[i - order : i + order + 1]
        if kind == "min" and values[i] == min(window):
            out.append(i)
        if kind == "max" and values[i] == max(window):
            out.append(i)
    return out


def snap_week(bars: list[Bar], iso_date: str) -> int:
    target = datetime.fromisoformat(iso_date)
    return min(
        range(len(bars)),
        key=lambda i: abs((bars[i].begin.date() - target.date()).days),
    )


def anchors_from_pdf_reference(bars: list[Bar], ticker: str) -> dict[str, int] | None:
    ref = PDF_REFERENCE_WEEKS.get(ticker)
    if not ref:
        return None
    return {letter: snap_week(bars, ds) for letter, ds in ref.items()}


def pick_plummer_anchors(bars: list[Bar], ticker: str) -> dict[str, int]:
    if ticker in MANUAL_ANCHORS:
        return MANUAL_ANCHORS[ticker]
    pdf = anchors_from_pdf_reference(bars, ticker)
    if pdf:
        return pdf

    lows = [b.low for b in bars]
    highs = [b.high for b in bars]
    dates = [b.begin for b in bars]

    # Импульс 0–3: капитуляция → 1 → проверка 2 (выше 0) → вершина 3 (~2021 для MOEX)
    peak_window = [
        i
        for i, d in enumerate(dates)
        if datetime(2021, 6, 1).date() <= d.date() <= datetime(2022, 6, 1).date()
    ]
    if peak_window:
        i3 = max(peak_window, key=lambda i: highs[i])
    else:
        i3 = max(range(len(bars)), key=lambda i: highs[i])

    pre3 = [i for i in range(len(bars)) if i < i3]
    if not pre3:
        return {"3": i3}

    mins_pre = [i for i in local_extrema(pre3, lows, 8, "min")]
    maxs_pre = [i for i in local_extrema(pre3, highs, 8, "max")]

    i2_candidates = [i for i in mins_pre if i < i3]
    i2 = max(i2_candidates, key=lambda i: i) if i2_candidates else min(pre3, key=lambda i: lows[i])
    i0_candidates = [i for i in mins_pre if i < i2 and lows[i] < lows[i2]]
    i0 = min(i0_candidates, key=lambda i: lows[i]) if i0_candidates else min(pre3, key=lambda i: lows[i])
    if lows[i2] <= lows[i0]:
        i0 = min(pre3, key=lambda i: lows[i])

    between_02 = [i for i in maxs_pre if i0 < i < i2]
    if between_02:
        i1 = max(between_02, key=lambda i: highs[i])
    else:
        between_03 = [i for i in maxs_pre if i0 < i < i3]
        i1 = max(between_03, key=lambda i: highs[i]) if between_03 else i0

    anchors: dict[str, int] = {"0": i0, "1": i1, "2": i2, "3": i3}

    # После 3: a — шок, b — основание (LOW), B — вторичная вершина (HIGH), C — страх (LOW)
    post = list(range(i3 + 1, len(bars)))
    if not post:
        return anchors

    swing_min = [i for i in local_extrema(post, lows, 8, "min")]
    swing_max = [i for i in local_extrema(post, highs, 8, "max")]

    # b — глубочайший минимум после 3 до последнего крупного подъёма
    iB = max(swing_max, key=lambda i: highs[i]) if swing_max else None
    if iB is None:
        return anchors
    anchors["B"] = iB
    before_B = [i for i in post if i < iB]
    if before_B:
        anchors["b"] = min(before_B, key=lambda i: lows[i])
    else:
        anchors["b"] = min(post, key=lambda i: lows[i])

    ib, iB_idx = anchors["b"], anchors["B"]
    between_3b = [i for i in post if i3 < i < ib]
    if between_3b:
        first_pivot = min(between_3b)
        shock_low = min(between_3b, key=lambda i: lows[i])
        shock_high = max(between_3b, key=lambda i: highs[i])
        # если до b был заметный отскок — a как high (как GAZP), иначе low шока (как SBER/ROSN)
        if highs[shock_high] > highs[i3] * 0.85 and shock_high < ib:
            anchors["a"] = shock_high
        else:
            anchors["a"] = shock_low
    elif swing_min:
        anchors["a"] = swing_min[0]

    after_B = [i for i in post if i > iB_idx]
    if after_B:
        anchors["C"] = min(after_B, key=lambda i: lows[i])
    else:
        anchors["C"] = len(bars) - 1

    return anchors


def anchor_price(
    letter: str,
    bar: Bar,
    ticker: str = "",
    *,
    last_bar: bool = False,
) -> float:
    if last_bar and letter == "C":
        return bar.close
    if letter == "a" and ticker == "GAZP":
        return bar.high
    if letter == "a":
        return bar.low
    side = ANCHOR_SIDE.get(letter, "close")
    if side == "high":
        return bar.high
    if side == "low":
        return bar.low
    return bar.close


def chart_window(bars: list[Bar], anchors: dict[str, int]) -> tuple[list[Bar], int]:
    if not bars:
        return bars, 0
    start = max(0, anchors["0"] - 12) if "0" in anchors else 0
    return bars[start:], start


def plot_weekly_candles(ax, bars: list[Bar]) -> None:
    width = 4.5
    for bar in bars:
        x = mdates.date2num(bar.begin)
        up = bar.close >= bar.open
        color = "#1b5e20" if up else "#b71c1c"
        ax.vlines(x, bar.low, bar.high, color=color, linewidth=0.9, zorder=1)
        bottom = min(bar.open, bar.close)
        height = abs(bar.close - bar.open)
        if height < 1e-6:
            height = max(0.15, (bar.high - bar.low) * 0.15)
        rect = plt.Rectangle(
            (x - width / 2, bottom),
            width,
            height,
            facecolor=color,
            edgecolor=color,
            linewidth=0.6,
            zorder=2,
        )
        ax.add_patch(rect)


def letter_xy_offset(letter: str, ticker: str) -> int:
    if letter in {"1", "3", "B"}:
        return 14
    if letter == "a" and ticker == "GAZP":
        return 14
    return -16


def build_chart(
    bars: list[Bar],
    anchors: dict[str, int],
    out_path: Path,
    mode: str,
    ticker: str = "",
):
    view, base = chart_window(bars, anchors)
    if not view:
        view, base = bars, 0
    local_anchors = {k: v - base for k, v in anchors.items() if v >= base}

    dates = [b.begin for b in view]
    highs = np.array([b.high for b in view])
    lows = np.array([b.low for b in view])

    fig, ax = plt.subplots(figsize=(15, 7.5))
    fig.patch.set_facecolor("white")
    ax.set_facecolor("#fafafa")
    plot_weekly_candles(ax, view)

    sequence = LETTERS_IMPULSE + LETTERS_CORR
    path_x: list[datetime] = []
    path_y: list[float] = []
    for letter in sequence:
        if letter not in local_anchors:
            continue
        idx = local_anchors[letter]
        bar = view[idx]
        price = anchor_price(
            letter,
            bar,
            ticker=ticker,
            last_bar=(letter == "C" and idx == len(view) - 1),
        )
        path_x.append(bar.begin)
        path_y.append(price)

    if len(path_x) >= 2:
        ax.plot(
            path_x,
            path_y,
            color="#1565c0",
            linewidth=1.4,
            linestyle="-",
            alpha=0.85,
            zorder=3,
            marker="o",
            markersize=4,
            markerfacecolor="white",
            markeredgecolor="#1565c0",
        )

    for letter in sequence:
        if letter not in local_anchors:
            continue
        idx = local_anchors[letter]
        bar = view[idx]
        price = anchor_price(
            letter,
            bar,
            ticker=ticker,
            last_bar=(letter == "C" and idx == len(view) - 1),
        )
        dy = letter_xy_offset(letter, ticker)
        ax.scatter([bar.begin], [price], s=120, zorder=6, color="#c62828", edgecolors="white", linewidths=1.2)
        ax.annotate(
            f"{letter}\n{price:.2f}",
            (bar.begin, price),
            textcoords="offset points",
            xytext=(0, dy),
            ha="center",
            va="bottom" if dy > 0 else "top",
            fontsize=11,
            fontweight="bold",
            color="#b71c1c",
            bbox=dict(boxstyle="round,pad=0.25", fc="white", ec="#ef9a9a", alpha=0.92),
            zorder=7,
        )

    if mode == "fibo":
        fib_range = None
        if "0" in local_anchors and "3" in local_anchors:
            lo = anchor_price("0", view[local_anchors["0"]], ticker=ticker)
            hi = anchor_price("3", view[local_anchors["3"]], ticker=ticker)
            fib_range = ("0→3", lo, hi)
        elif "3" in local_anchors and "C" in local_anchors:
            iC = local_anchors["C"]
            hi = anchor_price("3", view[local_anchors["3"]], ticker=ticker)
            lo = anchor_price(
                "C",
                view[iC],
                ticker=ticker,
                last_bar=(iC == len(view) - 1),
            )
            fib_range = ("3→C", hi, lo)

        if fib_range:
            label, start_p, end_p = fib_range
            diff = end_p - start_p
            for lvl in FIB_LEVELS:
                price_lvl = end_p - diff * lvl if label == "0→3" else start_p - diff * lvl
                ax.axhline(price_lvl, color="#78909c", linewidth=0.9, linestyle=(0, (4, 3)), alpha=0.9, zorder=0)
                ax.text(
                    dates[0],
                    price_lvl,
                    f" {lvl:.3f}  {price_lvl:.2f} ",
                    va="center",
                    ha="left",
                    fontsize=8,
                    color="#455a64",
                    bbox=dict(fc="white", ec="none", alpha=0.75),
                )
            ax.text(
                0.99,
                0.02,
                f"Фибо {label}: {min(start_p, end_p):.2f} – {max(start_p, end_p):.2f}",
                transform=ax.transAxes,
                fontsize=9,
                ha="right",
                color="#455a64",
            )

    name = NAMES.get(ticker, ticker)
    subtitle = "сетка Фибоначчи" if mode == "fibo" else "разметка 0–3–a–b–B–C"
    ax.set_title(f"{ticker} · {name}\nНедельные свечи, MOEX ISS · {subtitle}", fontsize=13, pad=12)
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y-%m"))
    ax.xaxis.set_major_locator(mdates.YearLocator())
    ax.grid(True, color="#e0e0e0", linewidth=0.6, alpha=0.9)
    ax.set_ylabel("Цена, ₽")
    ymin, ymax = ax.get_ylim()
    pad = (ymax - ymin) * 0.08
    ax.set_ylim(ymin - pad, ymax + pad)
    fig.autofmt_xdate()
    fig.tight_layout()
    fig.savefig(out_path, dpi=160, facecolor="white")
    plt.close(fig)


def parse_smartlab_y(ticker: str) -> tuple[dict[str, list[str]], list[str]]:
    path = FUND_CACHE / f"smartlab_{ticker}_IFRS_y_2026-11-23.html"
    if not path.exists():
        # newest glob
        paths = sorted(FUND_CACHE.glob(f"smartlab_{ticker}_IFRS_y_*.html"))
        if not paths:
            return {}, []
        path = paths[-1]
    html = path.read_text(encoding="utf-8", errors="replace")
    years = re.findall(r"<td ><strong>(\d{4})</strong></td>", html)
    fields: dict[str, list[str]] = {}
    for m in re.finditer(r'<tr field="([^"]+)">(.*?)</tr>', html, re.S):
        field = m.group(1)
        tds = re.findall(r"<td[^>]*>(.*?)</td>", m.group(2), re.S)
        vals = []
        for t in tds:
            text = re.sub(r"<[^>]+>", "", t).strip().replace("\xa0", " ")
            if text or vals:
                vals.append(text)
        # первая колонка — chartrow, далее годы
        if len(vals) >= len(years) + 1:
            fields[field] = vals[1 : 1 + len(years)]
        elif len(vals) >= len(years):
            fields[field] = vals[: len(years)]
    return fields, years


def fundamental_section(ticker: str, price: float, price_date: str) -> str:
    fields, years = parse_smartlab_y(ticker)
    src_url = f"https://smart-lab.ru/q/{ticker}/f/y/MSFO/"
    src_date = "снимок smart-lab в репозитории от 2026-11-23"

    def row(field: str, label: str, unit: str = "") -> str:
        if field not in fields or not years:
            return f"- {label}: нет данных"
        pairs = [f"{years[i]}: {fields[field][i]}" for i in range(len(years))]
        return f"- {label}{(' (' + unit + ')') if unit else ''}: {'; '.join(pairs)} — источник: {src_url}, {src_date}"

    lines = []
    name = NAMES.get(ticker, ticker)
    lines.append(f"### 1) Профиль\n{name}. Детальный профиль — на сайте эмитента и в отчётах МСФО ({src_url}).")
    banks = ticker in {"SBER", "VTBR", "CBOM", "BSPB", "DOMRF", "MOEX"}
    lines.append("\n### 2) Финансы (годовые МСФО)")
    if banks or "net_operating_income" in fields:
        lines.append(row("net_operating_income", "Чистый операционный доход (банк)", "млрд руб"))
    if "revenue" in fields:
        lines.append(row("revenue", "Выручка", "млрд руб"))
    if "ebitda" in fields:
        lines.append(row("ebitda", "EBITDA", "млрд руб"))
        lines.append(row("ebitda_margin", "EBITDA margin", "%"))
    lines.append(row("net_income", "Чистая прибыль", "млрд руб"))
    lines.append(row("ocf", "Операционный денежный поток", "млрд руб"))
    if "bank_margin" in fields:
        lines.append(row("bank_margin", "Банковская маржа", "%"))
    lines.append(row("roe", "ROE", "%"))

    lines.append("\n### 3) Долговая нагрузка")
    if "net_debt" in fields:
        lines.append(row("net_debt", "Чистый долг", "млрд руб"))
    if "net_debt_ebitda" in fields:
        lines.append(row("net_debt_ebitda", "Чистый долг / EBITDA", "x"))
    lines.append(row("capital", "Капитал", "млрд руб"))
    lines.append(row("bank_assets", "Активы", "млрд руб"))
    if "net_debt_ebitda" not in fields:
        lines.append(
            "- Чистый долг / EBITDA: нет данных в снимке smart-lab для этого тикера (или неприменимо для банка)."
        )

    lines.append("\n### 4) Дивиденды")
    lines.append(row("dividend", "Дивиденд на акцию", "руб"))
    lines.append(row("div_yield", "Дивидендная доходность", "%"))
    lines.append(row("div_payout_ratio", "Payout ratio", "%"))

    lines.append("\n### 5) Мультипликаторы")
    lines.append(row("p_e", "P/E"))
    lines.append(row("p_b", "P/B"))
    if "p_e" in fields and years:
        lines.append(
            f"- Цена для пересчёта: {price:.2f} руб (MOEX TQBR, {price_date}) — источник: ISS MOEX."
        )

    lines.append("\n### 6) События и риски")
    lines.append(
        "- Ближайшие события: публикация годовой отчётности МСФО (даты в строке `date` таблицы smart-lab); дивидендные решения — в календаре эмитента / e-disclosure."
    )
    lines.append(
        "- Риски (общие для сектора РФ): геополитика и санкционные ограничения; ключевая ставка и макро; валютные колебания; регуляторные изменения; ликвидность ADR/GDR при наличии."
    )

    lines.append("\n### 7) Вывод")
    lines.append(
        "Техническая картина на недельном графике описана в частях 1–2. "
        "Фундаментальные ряды приведены по снимку агрегатора smart-lab с отсылкой к PDF МСФО эмитента; "
        "для инвестиционных решений нужна актуальная отчётность на дату анализа. "
        "Прямых рекомендаций «покупать/продавать» не даётся."
    )
    return "\n".join(lines)


def trading_section(ticker: str, bars: list[Bar], anchors: dict[str, int]) -> str:
    """Правила из памятки: лонг 2→3, лонг b→B, шорт B→C (подтверждение закрытием ниже b)."""
    need = {"1", "2", "b", "B"}
    if not need.issubset(anchors.keys()):
        return (
            "**Торговые сценарии (Пламмер):** неполная разметка — уровни 1/2 или b/B не заданы; "
            "входы по памятке не активируются."
        )

    def px(letter: str) -> float:
        idx = anchors[letter]
        return anchor_price(
            letter,
            bars[idx],
            ticker=ticker,
            last_bar=(letter == "C" and idx == len(bars) - 1),
        )

    p1, p2, pb, pB = px("1"), px("2"), px("b"), px("B")
    lines = [
        "**Торговые сценарии (по памятке, не сигнал к сделке):**",
        f"- Лонг 2→3: подтверждение — недельное закрытие **выше {p1:.2f}** (уровень 1); стоп — **ниже {p2:.2f}** (минимум 2); отмена — закрепление ниже 2.",
        f"- Лонг b→B: после удержания b — вход выше локальной вершины a; стоп **ниже {pb:.2f}** (b); размер позиции сниженный.",
        f"- Шорт B→C: только после **недельного закрытия ниже {pb:.2f}** (b); стоп **выше {pB:.2f}** (B). Продажа в B без пробоя b — агрессивный вариант.",
    ]
    return "\n".join(lines)


def status_sentence(ticker: str, anchors: dict[str, int], bars: list[Bar]) -> str:
    have = set(anchors.keys())
    missing = [c for c in LETTERS_IMPULSE + LETTERS_CORR if c not in have]
    if missing:
        return f"Статус: неполная восьмиточечная структура на одном таймфрейме — не хватает якорей: {', '.join(missing)}."

    pb = anchor_price("b", bars[anchors["b"]], ticker=ticker)
    last = bars[-1]
    broke_b = last.close < pb
    pC = anchor_price(
        "C",
        bars[anchors["C"]],
        ticker=ticker,
        last_bar=(anchors["C"] == len(bars) - 1),
    )

    if broke_b and pC < pb:
        return (
            "Статус: модель завершена по критерию пробоя b недельным закрытием; "
            f"зона C ({pC:.2f}) ниже основания b ({pb:.2f}). Шорт по строгому правилу (ниже b, стоп выше B) был в зоне активации."
        )
    if not broke_b:
        return (
            "Статус: виден аналог зоны C, но **недельного подтверждения ниже b нет** — "
            f"последнее закрытие {last.close:.2f} выше b ({pb:.2f}). **Шорт по строгому правилу не активирован.**"
        )
    return (
        f"Статус: было закрытие ниже b, но минимум C ({pC:.2f}) не ниже b ({pb:.2f}) — "
        "картина смешанная; нужна сверка с объёмом и последними неделями."
    )


def render_report(ticker: str, report_date: str) -> Path:
    bars = fetch_weekly(ticker)
    if len(bars) < 50:
        raise RuntimeError(f"{ticker}: недостаточно недельных свечей ({len(bars)})")

    anchors = pick_plummer_anchors(bars, ticker)
    img1 = REPORTS / f"{ticker}_{report_date}_plummer.png"
    img2 = REPORTS / f"{ticker}_{report_date}_fibo.png"
    build_chart(bars, anchors, img1, "plummer", ticker=ticker)
    build_chart(bars, anchors, img2, "fibo", ticker=ticker)

    try:
        price, pts = fetch_last_price_tqbr(ticker)
        price_note = pts or report_date
    except Exception:
        price = bars[-1].close
        price_note = bars[-1].begin.strftime("%Y-%m-%d")

    table_rows = []
    for letter in LETTERS_IMPULSE + LETTERS_CORR:
        if letter in anchors:
            bar = bars[anchors[letter]]
            last_c = letter == "C" and anchors[letter] == len(bars) - 1
            p = anchor_price(letter, bar, ticker=ticker, last_bar=last_c)
            note = " (допущение: последняя свеча как C)" if last_c else ""
            ref = " (эталон PDF→ISS)" if ticker in PDF_REFERENCE_WEEKS else ""
            table_rows.append(f"| {letter} | {bar.begin.year} | {p:.2f}{note}{ref} |")
        else:
            table_rows.append(f"| {letter} | ? | ? |")

    st = status_sentence(ticker, anchors, bars)
    trade = trading_section(ticker, bars, anchors)
    name = NAMES.get(ticker, ticker)
    method = (
        "эталонные даты из памятки «Ценовой пульс Пламмера», привязка к ближайшей неделе ISS"
        if ticker in PDF_REFERENCE_WEEKS
        else "автоматическая структурная разметка по правилам памятки (0–3 + b LOW / B HIGH)"
    )

    md = f"""# {ticker} — {name}

**Дата отчёта:** {report_date}  
**Таймфрейм:** недельный (interval=7)  
**Режим данных:** (Б) самостоятельная загрузка — [MOEX ISS](https://iss.moex.com/iss/engines/stock/markets/shares/securities/{ticker}/candles.json?interval=7)  
**Метод разметки:** {method}  
**Свечей в выборке:** {len(bars)} ({bars[0].begin.date()} — {bars[-1].begin.date()})

---

## Часть 1. Паттерн вибрации Пламмера

![Пламмер]({img1.name})

| Буква | Год | Цена |
|-------|-----|------|
{chr(10).join(table_rows)}

**Как читать пример:** 0–1–2–3 — капитуляция, первый импульс, проверка основания (2 выше 0), вершина импульса. 3–a–b — потеря энергии после 3; **b — основание (минимум)**. b–B — последняя попытка роста; **B — вторичная вершина (максимум)**. B–C — фаза страха; **строгий шорт по памятке — только после недельного закрытия ниже b**, стоп выше B.

{trade}

**Статус:** {st.replace('Статус: ', '')}

---

## Часть 2. Сетка Фибоначчи (тот же цикл, без каналов)

![Фибоначчи]({img2.name})

Те же буквы и ломаная цикла; горизонтали — уровни 0.236–0.786 от диапазона 0→3 (или 3→C, если импульс не задан). Каналы KCT на график **не** наносятся.

---

## Часть 3. Фундаментальный обзор

{fundamental_section(ticker, price, price_note)}

---

**Итоговый статус:** {st}

*Материал не является индивидуальной инвестиционной рекомендацией.*
"""
    out = REPORTS / f"{ticker}_{report_date}.md"
    out.write_text(md, encoding="utf-8")
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("tickers", nargs="*", help="Тикеры для обработки")
    parser.add_argument("--date", default=datetime.utcnow().strftime("%Y-%m-%d"))
    args = parser.parse_args()
    REPORTS.mkdir(parents=True, exist_ok=True)
    for t in args.tickers:
        print(f"Processing {t}...")
        try:
            p = render_report(t.upper(), args.date)
            print(f"  -> {p}")
        except Exception as e:
            print(f"  ERROR {t}: {e}")


if __name__ == "__main__":
    main()