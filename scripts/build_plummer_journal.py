#!/usr/bin/env python3
"""Собрать выпуск журнала Пламмера: макро-разворот и разметка 58 бумаг.

Альманах сюда не входит. Источник разметки — data/plummer/*-source.html,
графики бумаг достаются из уже собранного PDF, если исходных PNG нет.
"""
from __future__ import annotations

import csv
import html
import json
import math
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ISSUE = "2026-12-20"
SOURCE = ROOT / "data" / "plummer" / f"{ISSUE}-source.html"
OUT_HTML = ROOT / "notes" / "slices" / f"{ISSUE}-plummer-journal.html"
OUT_PDF = ROOT / "notes" / "slices" / f"{ISSUE}-plummer-journal.pdf"
ASSET_DIR = ROOT / "notes" / "slices" / f"plummer-{ISSUE}"
DASHBOARD = ROOT / "dashboard.html"

FORBIDDEN = (
    "MOEX ISS",
    "iss.moex",
    "FRED",
    "SILSO",
    "Meteostat",
    "эталон PDF",
    "file://",
    ".json",
    "парсер",
    "https://",
    "http://",
)


def esc(value) -> str:
    return html.escape("" if value is None else str(value), quote=True)


def ru_num(value, digits=2) -> str:
    if value is None or value == "":
        return "н/д"
    try:
        number = float(value)
    except (TypeError, ValueError):
        return esc(value)
    sign = "−" if number < 0 else ""
    number = abs(number)
    formatted = f"{number:.{digits}f}"
    if digits:
        whole, frac = formatted.split(".")
    else:
        whole, frac = formatted, ""
    groups = []
    while whole:
        groups.append(whole[-3:])
        whole = whole[:-3]
    body = " ".join(reversed(groups))
    if digits:
        body += "," + frac
    return sign + body


def ru_pct(value, digits=2) -> str:
    if value is None:
        return "н/д"
    return ru_num(value, digits) + "%"


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def read_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def series_index(name: str) -> list[tuple[str, float]]:
    rows = []
    for row in read_csv(ROOT / "data" / "clean" / "indices_daily.csv"):
        if row.get("index") != name:
            continue
        try:
            rows.append((row["date"], float(row["close"])))
        except (TypeError, ValueError):
            continue
    rows.sort()
    return rows


def series_curve(field: str) -> list[tuple[str, float]]:
    rows = []
    for row in read_csv(ROOT / "data" / "clean" / "ofz_curve_daily.csv"):
        try:
            rows.append((row["date"], float(row[field])))
        except (TypeError, ValueError, KeyError):
            continue
    rows.sort()
    return rows


def series_extra(ticker: str) -> list[tuple[str, float]]:
    rows = []
    for row in read_csv(ROOT / "data" / "clean" / "candles_extra_daily.csv"):
        if row.get("ticker") != ticker:
            continue
        try:
            rows.append((row["date"], float(row["close"])))
        except (TypeError, ValueError):
            continue
    rows.sort()
    return rows


def last_point(series: list[tuple[str, float]]):
    return series[-1] if series else (None, None)


def change_pct(series: list[tuple[str, float]], lookback: int):
    if len(series) <= lookback:
        return None
    prev = series[-1 - lookback][1]
    last = series[-1][1]
    if not prev:
        return None
    return (last / prev - 1.0) * 100.0


def sparkline(series: list[tuple[str, float]], width=220, height=46, color="#8a5a12") -> str:
    pts = [v for _, v in series if v is not None]
    if len(pts) < 2:
        return ""
    step = max(1, len(pts) // 80)
    pts = pts[::step]
    if pts[-1] != series[-1][1]:
        pts.append(series[-1][1])
    lo, hi = min(pts), max(pts)
    span = hi - lo or 1.0
    coords = []
    for i, value in enumerate(pts):
        x = 2 + i * (width - 4) / (len(pts) - 1)
        y = height - 3 - (value - lo) / span * (height - 8)
        coords.append(f"{x:.1f},{y:.1f}")
    return (
        f'<svg class="spark" viewBox="0 0 {width} {height}" width="{width}" height="{height}" '
        f'aria-hidden="true"><polyline fill="none" stroke="{color}" stroke-width="1.8" '
        f'points="{" ".join(coords)}"/></svg>'
    )


def line_chart(series: list[tuple[str, float]], title: str, color="#3d4a3a") -> str:
    pts = series[-180:] if len(series) > 180 else series
    if len(pts) < 2:
        return f'<div class="chart"><h3>{esc(title)}</h3><p>Недостаточно точек для графика.</p></div>'
    width, height = 640, 210
    left, right, top, bottom = 46, 12, 16, 28
    values = [v for _, v in pts]
    lo, hi = min(values), max(values)
    pad = (hi - lo) * 0.08 or 1.0
    lo -= pad
    hi += pad
    span = hi - lo
    coords = []
    for i, (_, value) in enumerate(pts):
        x = left + i * (width - left - right) / (len(pts) - 1)
        y = top + (hi - value) / span * (height - top - bottom)
        coords.append(f"{x:.1f},{y:.1f}")
    y0 = top + (hi - values[-1]) / span * (height - top - bottom)
    return f"""
    <figure class="chart">
      <figcaption>{esc(title)}</figcaption>
      <svg viewBox="0 0 {width} {height}" role="img" aria-label="{esc(title)}">
        <rect x="0" y="0" width="{width}" height="{height}" fill="#f7f1e4"/>
        <line x1="{left}" y1="{top}" x2="{left}" y2="{height-bottom}" stroke="#cbbfa8"/>
        <line x1="{left}" y1="{height-bottom}" x2="{width-right}" y2="{height-bottom}" stroke="#cbbfa8"/>
        <text x="4" y="{top+8}" font-size="10" fill="#5c564c">{esc(ru_num(hi, 1))}</text>
        <text x="4" y="{height-bottom}" font-size="10" fill="#5c564c">{esc(ru_num(lo, 1))}</text>
        <polyline fill="none" stroke="{color}" stroke-width="2" points="{" ".join(coords)}"/>
        <circle cx="{coords[-1].split(',')[0]}" cy="{y0:.1f}" r="3.2" fill="#8a5a12"/>
        <text x="{left}" y="{height-8}" font-size="10" fill="#5c564c">{esc(pts[0][0])}</text>
        <text x="{width-right-62}" y="{height-8}" font-size="10" fill="#5c564c">{esc(pts[-1][0])}</text>
      </svg>
    </figure>
    """


def bar_chart(items: list[tuple[str, float]], title: str, unit="") -> str:
    if not items:
        return ""
    width, height = 640, 230
    left, right, top, bottom = 36, 10, 18, 52
    values = [v for _, v in items]
    lo = min(0.0, min(values))
    hi = max(values)
    span = (hi - lo) or 1.0
    slot = (width - left - right) / len(items)
    bars = []
    for i, (label, value) in enumerate(items):
        x = left + i * slot + slot * 0.18
        w = slot * 0.64
        y_zero = top + (hi - 0) / span * (height - top - bottom)
        y_val = top + (hi - value) / span * (height - top - bottom)
        y = min(y_zero, y_val)
        h = abs(y_zero - y_val)
        color = "#8a5a12" if value >= (sum(values) / len(values)) else "#5c6b58"
        bars.append(
            f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{max(h, 1):.1f}" fill="{color}"/>'
            f'<text x="{x + w/2:.1f}" y="{height-28}" font-size="9" text-anchor="middle" fill="#3f3a32" '
            f'transform="rotate(-35 {x + w/2:.1f} {height-28})">{esc(label)}</text>'
            f'<text x="{x + w/2:.1f}" y="{y - 3:.1f}" font-size="9" text-anchor="middle" fill="#3f3a32">{esc(ru_num(value, 1))}{esc(unit)}</text>'
        )
    return f"""
    <figure class="chart">
      <figcaption>{esc(title)}</figcaption>
      <svg viewBox="0 0 {width} {height}" role="img" aria-label="{esc(title)}">
        <rect width="{width}" height="{height}" fill="#f7f1e4"/>
        {''.join(bars)}
      </svg>
    </figure>
    """


def thermometer(value: float, title: str, lo=0.0, hi=100.0) -> str:
    value = 0.0 if value is None else float(value)
    clamped = min(hi, max(lo, value))
    frac = (clamped - lo) / (hi - lo)
    fill_h = 150 * frac
    y = 18 + (150 - fill_h)
    return f"""
    <div class="thermo">
      <div class="thermo-title">{esc(title)}</div>
      <svg viewBox="0 0 92 196" width="92" height="196" aria-hidden="true">
        <rect x="34" y="16" width="24" height="154" rx="12" fill="#efe6d4" stroke="#8a8172"/>
        <rect x="38" y="{y:.1f}" width="16" height="{fill_h:.1f}" rx="8" fill="#c4842a"/>
        <circle cx="46" cy="176" r="14" fill="#c4842a"/>
        <text x="46" y="14" text-anchor="middle" font-size="10" fill="#5c564c">{esc(ru_num(hi, 0))}</text>
      </svg>
      <div class="thermo-value">{esc(ru_num(value, 1))}</div>
    </div>
    """


def extract_object(blob: str, key: str):
    token = f'"{key}":'
    start = blob.find(token)
    if start < 0:
        return None
    i = start + len(token)
    while i < len(blob) and blob[i].isspace():
        i += 1
    decoder = json.JSONDecoder()
    obj, _ = decoder.raw_decode(blob[i:])
    return obj


def dalio_matrix() -> dict:
    text = DASHBOARD.read_text(encoding="utf-8", errors="replace")
    return extract_object(text, "dalioMatrix") or {}


def clean_text(raw: str) -> str:
    text = html.unescape(raw or "")
    text = text.replace("\xa0", " ")
    text = re.sub(r"\s*\(эталон PDF→ISS\)", "", text)
    text = re.sub(r"\s*\(допущение: последняя свеча как C\)", " · последняя свеча принята как C", text)
    text = re.sub(r"\s*—\s*источник:\s*https?://\S+", "", text)
    text = re.sub(r",?\s*снимок smart-lab в репозитории от \d{4}-\d{2}-\d{2}", "", text)
    text = re.sub(r"\s*\(https?://[^)]+\)", "", text)
    text = re.sub(r"https?://\S+", "", text)
    text = text.replace(
        "нет данных в снимке smart-lab для этого тикера (или неприменимо для банка).",
        "нет данных smart-lab по этой строке.",
    )
    text = text.replace("Недельные свечи MOEX ISS · ", "Недельные свечи · ")
    text = text.replace("MOEX ISS", "рынок")
    text = re.sub(r"2025:\s*(?:&nbsp;|нет данных)?\s*$", "2025: нет данных", text)
    text = text.replace("&nbsp;", "нет данных")
    text = re.sub(r":\s*;", ": нет данных;", text)
    text = re.sub(r":\s*нет данных;\s*", ": нет данных; ", text)
    text = re.sub(r"\s{2,}", " ", text)
    return text.strip(" ·,")


def md_inline(text: str) -> str:
    text = esc(text)
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    return text


def parse_source(path: Path) -> list[dict]:
    raw = path.read_text(encoding="utf-8")
    sections = re.findall(r'<section class="ticker" id="([^"]+)">(.*?)</section>', raw, flags=re.S)
    tickers = []
    for sid, body in sections:
        title_m = re.search(r"<h2>(.*?)</h2>", body)
        title = clean_text(re.sub("<[^>]+>", "", title_m.group(1))) if title_m else sid
        ticker = title.split("—", 1)[0].strip()
        imgs = re.findall(r'src="([^"]+)"', body)
        names = [Path(src).name for src in imgs]
        table = re.search(r"<table>.*?</table>", body, flags=re.S)
        table_html = table.group(0) if table else ""
        table_html = clean_text(table_html)
        # clean_text escaped nothing; table is html. Re-clean cell text only.
        def _cell(match):
            inner = clean_text(re.sub("<[^>]+>", "", match.group(1)))
            return f"<td>{esc(inner)}</td>"

        table_html = re.sub(r"<td>(.*?)</td>", _cell, table.group(0) if table else "", flags=re.S)
        blocks = []
        for kind, chunk in re.findall(r"<(p|li)>(.*?)</\1>", body, flags=re.S):
            plain = clean_text(re.sub(r"<br\s*/?>", "\n", chunk))
            plain = re.sub(r"<[^>]+>", "", plain)
            plain = clean_text(plain)
            if not plain or plain == "---":
                continue
            blocks.append((kind, plain))
        paragraphs = [text for kind, text in blocks if kind == "p"]
        tickers.append(
            {
                "id": sid,
                "ticker": ticker,
                "title": title,
                "images": names,
                "table": table_html,
                "paragraphs": paragraphs,
                "blocks": blocks,
            }
        )
    return tickers


def clean_chart_captions() -> None:
    from PIL import Image, ImageDraw, ImageFont

    font_path = Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")
    font = ImageFont.truetype(str(font_path), 28) if font_path.exists() else ImageFont.load_default()
    for path in sorted(ASSET_DIR.glob("*.png")):
        image = Image.open(path).convert("RGB")
        draw = ImageDraw.Draw(image)
        # The source charts print a technical subtitle under the ticker name.
        draw.rectangle((0, 58, image.width, 84), fill="white")
        caption = "Недельные свечи · сетка Фибоначчи" if path.name.endswith("_fibo.png") else "Недельные свечи · разметка 0–C"
        box = draw.textbbox((0, 0), caption, font=font)
        x = (image.width - (box[2] - box[0])) / 2
        draw.text((x, 60), caption, fill="#222222", font=font)
        image.save(path)


def extract_charts(tickers: list[dict]) -> None:
    ASSET_DIR.mkdir(parents=True, exist_ok=True)
    needed = [name for row in tickers for name in row["images"]]
    if needed and all((ASSET_DIR / name).exists() for name in needed):
        return
    import fitz

    doc = fitz.open(OUT_PDF)
    images = []
    for page in doc:
        for img in page.get_images():
            info = doc.extract_image(img[0])
            images.append(info["image"])
    if len(images) != len(needed):
        raise SystemExit(f"chart count mismatch: pdf {len(images)} html {len(needed)}")
    for name, blob in zip(needed, images):
        (ASSET_DIR / name).write_bytes(blob)


def load_bars() -> dict[str, list[dict]]:
    bars: dict[str, list[dict]] = {}

    def add(ticker, date, high, low, close, volume):
        try:
            row = {
                "time": date,
                "high": float(high),
                "low": float(low),
                "close": float(close),
                "volume": float(volume) if volume not in (None, "") else None,
            }
        except (TypeError, ValueError):
            return
        bars.setdefault(ticker, []).append(row)

    for row in read_csv(ROOT / "data" / "clean" / "prices_daily.csv"):
        add(row["ticker"], row["date"], row["high"], row["low"], row["close"], row.get("volume_rub"))
    for row in read_csv(ROOT / "data" / "clean" / "candles_extra_daily.csv"):
        add(row["ticker"], row["date"], row["high"], row["low"], row["close"], row.get("volume"))
    for ticker, rows in list(bars.items()):
        by_date = {}
        for row in rows:
            by_date[row["time"]] = row
        bars[ticker] = [by_date[k] for k in sorted(by_date)]
    imoex = series_index("IMOEX")
    bars["IMOEX"] = [
        {"time": d, "high": v, "low": v, "close": v, "volume": None} for d, v in imoex
    ]
    return bars


def sma_at(values, period, index):
    if index < period - 1:
        return None
    window = values[index - period + 1 : index + 1]
    if any(v is None for v in window):
        return None
    return sum(window) / period


def detect_vcp(rows):
    if len(rows) < 40:
        return False, None
    win = rows[-25:]
    mid = len(win) // 2
    early, late = win[:mid], win[mid:]

    def amp(part):
        return max(b["high"] for b in part) - min(b["low"] for b in part)

    early_amp, late_amp = amp(early), amp(late)
    base = [b["volume"] for b in rows[-30:-10] if b.get("volume") is not None]
    late_vols = [b["volume"] for b in rows[-10:] if b.get("volume") is not None]
    sma_vol = sum(base) / len(base) if len(base) >= 10 else None
    late_vol = sum(late_vols) / len(late_vols) if late_vols else None
    pivot = max(b["high"] for b in win)
    price = rows[-1]["close"]
    contracted = early_amp > 0 and late_amp * 2 <= early_amp
    dry = sma_vol is not None and late_vol is not None and late_vol < sma_vol
    near = pivot > 0 and price >= pivot * 0.92
    return bool(contracted and dry and near), pivot


def relative_strength(stock, bench):
    if len(stock) < 40 or len(bench) < 40:
        return None
    by_date = {b["time"]: b["close"] for b in bench}
    aligned = [(b["close"], by_date[b["time"]]) for b in stock if b["time"] in by_date and by_date[b["time"]]]
    look = min(120, len(aligned) - 1)
    if look < 20:
        return None
    a_s, a_i = aligned[-1 - look]
    b_s, b_i = aligned[-1]
    if a_s <= 0 or a_i <= 0:
        return None
    return (b_s / a_s) / (b_i / a_i) - 1


def analyze_minervini(ticker, rows, imoex):
    empty = {"ticker": ticker, "ok": False, "score": 0, "vcp": False, "leader": False, "label": "н/д", "rs": None}
    if len(rows) < 200:
        return empty
    closes = [b["close"] for b in rows]
    i = len(rows) - 1
    price = closes[i]
    sma50 = sma_at(closes, 50, i)
    sma150 = sma_at(closes, 150, i)
    sma200 = sma_at(closes, 200, i)
    sma200_prev = sma_at(closes, 200, i - 22)
    rising = sma200 is not None and sma200_prev is not None and sma200 > sma200_prev
    if rising:
        up_days = 0
        for k in range(i - 21, i + 1):
            a = sma_at(closes, 200, k)
            b = sma_at(closes, 200, k - 1)
            if a is not None and b is not None and a >= b:
                up_days += 1
        rising = up_days >= 20
    win = rows[-min(252, len(rows)) :]
    hi52 = max(b["high"] for b in win)
    lo52 = min(b["low"] for b in win)
    rules = [
        sma150 is not None and sma200 is not None and price > sma150 and price > sma200,
        sma150 is not None and sma200 is not None and sma150 > sma200,
        bool(rising),
        sma50 is not None and sma150 is not None and sma200 is not None and sma50 > sma150 and sma50 > sma200,
        sma50 is not None and price > sma50,
        lo52 > 0 and price >= lo52 * 1.25,
        hi52 > 0 and price >= hi52 * 0.75,
        False,
    ]
    vcp, pivot = detect_vcp(rows)
    return {
        "ticker": ticker,
        "ok": True,
        "score": sum(1 for ok in rules if ok),
        "rules": rules,
        "vcp": vcp,
        "pivot": pivot,
        "price": price,
        "rs_raw": relative_strength(rows, imoex),
        "leader": False,
        "label": "",
    }


def minervini_leaders(tickers: list[str]) -> list[dict]:
    bars = load_bars()
    imoex = bars.get("IMOEX") or []
    rows = [analyze_minervini(t, bars.get(t) or [], imoex) for t in tickers]
    ranked = [r for r in rows if r.get("rs_raw") is not None]
    ranked.sort(key=lambda r: r["rs_raw"])
    for idx, row in enumerate(ranked):
        row["rs"] = 50 if len(ranked) <= 1 else idx / (len(ranked) - 1) * 100
        row["rules"][7] = row["rs"] >= 70
        row["score"] = sum(1 for ok in row["rules"] if ok)
    leaders = []
    for row in rows:
        if not row.get("ok"):
            continue
        row["leader"] = row["score"] >= 6 or row["vcp"]
        if row["score"] >= 6 and row["vcp"]:
            row["label"] = f"{row['score']}/8 · VCP"
        elif row["score"] >= 6:
            row["label"] = f"{row['score']}/8 · тренд"
        else:
            row["label"] = f"{row['score']}/8"
        if row["leader"]:
            leaders.append(row)
    leaders.sort(key=lambda r: (r["score"], 1 if r["vcp"] else 0, r.get("rs") or 0), reverse=True)
    return leaders


def metric_card(label, value, note, series, color="#3d4a3a") -> str:
    return f"""
    <article class="card">
      <div class="card-label">{esc(label)}</div>
      <div class="card-value">{value}</div>
      <div class="card-note">{esc(note)}</div>
      {sparkline(series, color=color)}
    </article>
    """


def callout(kind: str, text: str) -> str:
    return f'<aside class="callout"><strong>{esc(kind)}</strong><p>{text}</p></aside>'


def dalio_board(matrix: dict) -> str:
    quad = (matrix.get("quadrant") or {})
    active = quad.get("id")
    cells = [
        (1, "Рост ↑ · цены ↓", "Спокойный рост"),
        (2, "Рост ↑ · цены ↑", "Перегрев спроса"),
        (4, "Рост ↓ · цены ↓", "Охлаждение"),
        (3, "Рост ↓ · цены ↑", "Стагфляция"),
    ]
    # visual order: top-left q1, top-right q2, bottom-left q4, bottom-right q3
    html_cells = []
    for qid, title, note in cells:
        on = " on" if qid == active else ""
        html_cells.append(
            f'<div class="quad{on}"><b>{esc(title)}</b><span>{esc(note)}</span>'
            f'{"<em>текущий режим</em>" if on else ""}</div>'
        )
    growth = ((matrix.get("growth") or {}).get("label")) or "н/д"
    infl = ((matrix.get("inflation") or {}).get("label")) or "н/д"
    return f"""
    <div class="dalio">
      <div class="quad-grid">{''.join(html_cells)}</div>
      <p>Рост: <strong>{esc(growth)}</strong>. Инфляция: <strong>{esc(infl)}</strong>.
      Срез режима на {esc(matrix.get("as_of") or "н/д")}.</p>
    </div>
    """


def macro_pages() -> str:
    imoex = series_index("IMOEX")
    rgbi = series_index("RGBI")
    kbd = series_curve("t_10y")
    usd = series_extra("USDRUBF")
    gold = series_extra("GLDRUBF")
    composite = load_json(ROOT / "data" / "derived" / "composite_index.json")
    bpi = load_json(ROOT / "data" / "derived" / "bullish_percent.json")
    yardeni = load_json(ROOT / "data" / "derived" / "yardeni_macro.json")
    curve_rows = read_csv(ROOT / "data" / "clean" / "ofz_curve_daily.csv")
    curve = curve_rows[-1]
    matrix = dalio_matrix()

    comp_series = [(r["d"], r["composite"]) for r in composite["series"] if r.get("composite") is not None]
    bpi_series_raw = bpi["market"]["series"]
    bpi_series = list(zip(bpi_series_raw["dates"], bpi_series_raw["bpi"]))
    cpi_hist = yardeni["history"]["cpi"]
    cpi_series = [(r["month"], r["cpi_yoy"]) for r in cpi_hist]
    key_series = [(r["month"], r["key_rate"]) for r in cpi_hist]

    imoex_d, imoex_v = last_point(imoex)
    rgbi_d, rgbi_v = last_point(rgbi)
    kbd_d, kbd_v = last_point(kbd)
    usd_d, usd_v = last_point(usd)
    gold_d, gold_v = last_point(gold)
    latest = composite["latest"]
    inputs = yardeni["inputs"]

    cards = "".join(
        [
            metric_card("IMOEX", ru_num(imoex_v), f"{imoex_d} · неделя {ru_pct(change_pct(imoex, 5))}", imoex),
            metric_card("RGBI", ru_num(rgbi_v), f"{rgbi_d} · неделя {ru_pct(change_pct(rgbi, 5))}", rgbi, "#3f5c4a"),
            metric_card("КБД 10 лет", ru_pct(kbd_v, 3), f"{kbd_d}", kbd, "#8a5a12"),
            metric_card("Инфляция г/г", ru_pct(inputs.get("cpi_yoy")), f"месяц {inputs.get('cpi_date')}", cpi_series, "#7a3b32"),
            metric_card("Ключевая ставка", ru_pct(inputs.get("key_rate"), 2), f"с {inputs.get('key_rate_date')}", key_series, "#3d4a3a"),
            metric_card("USD/RUB", ru_num(usd_v), f"{usd_d}", usd, "#5c564c"),
            metric_card("Золото, руб.", ru_num(gold_v, 1), f"{gold_d}", gold, "#8a5a12"),
            metric_card("Ширина рынка", ru_pct(bpi["market"]["bpi"], 1), bpi["market"]["regime_title"], bpi_series, "#3f5c4a"),
        ]
    )

    blocks = latest["blocks"]
    block_items = [
        ("Ликвидность", blocks["liquidity"]),
        ("Оценка", blocks["valuation"]),
        ("Ширина", blocks["breadth"]),
        ("Сырьё", blocks["commodity"]),
        ("Сентимент", blocks["sentiment"]),
    ]
    sector_items = [(s["title"], s["bpi"]) for s in bpi.get("sectors") or []]
    curve_items = []
    for label, field in (
        ("1г", "t_1y"),
        ("2г", "t_2y"),
        ("3г", "t_3y"),
        ("5л", "t_5y"),
        ("7л", "t_7y"),
        ("10л", "t_10y"),
        ("15л", "t_15y"),
        ("20л", "t_20y"),
    ):
        curve_items.append((label, float(curve[field])))

    leaders = minervini_leaders(
        [t["ticker"] for t in parse_source(SOURCE)]
    )
    if leaders:
        leader_rows = "".join(
            f"<tr><td>{esc(r['ticker'])}</td><td>{esc(r['label'])}</td>"
            f"<td>{esc(ru_num(r.get('price')))}</td>"
            f"<td>{esc(ru_num(r.get('rs'), 0))}</td>"
            f"<td>{'да' if r['vcp'] else 'нет'}</td></tr>"
            for r in leaders
        )
        leader_html = (
            "<table><thead><tr><th>Бумага</th><th>Шаблон</th><th>Цена</th>"
            "<th>Сила к рынку</th><th>Сжатие</th></tr></thead>"
            f"<tbody>{leader_rows}</tbody></table>"
        )
    else:
        leader_html = "<p>На этом срезе нет бумаг с шаблоном 6/8 и выше и нет полного сжатия диапазона.</p>"

    return f"""
    <section class="sheet cover">
      <p class="kicker">Журнал циклов · выпуск {ISSUE}</p>
      <h1>Журнал Пламмера</h1>
      <p class="deck">Экономические показатели рынка РФ и недельная разметка 58 бумаг.</p>
      <div class="plaques">
        <div><b>{esc(ru_num(imoex_v))}</b><span>IMOEX · {esc(imoex_d)}</span></div>
        <div><b>{esc(ru_num(latest['value']))}</b><span>композитный индекс · {esc(latest['regime_label'])}</span></div>
        <div><b>{esc(ru_pct(kbd_v, 2))}</b><span>КБД 10 лет · {esc(kbd_d)}</span></div>
        <div><b>{esc((matrix.get('quadrant') or {}).get('title') or 'н/д')}</b><span>режим роста и цен</span></div>
      </div>
      {callout("Как читать график (простым языком)", "Сначала смотрите четыре плашки: рынок акций, сводный индекс 0–100, длинную ставку ОФЗ и режим экономики. Ниже — те же ряды линиями и столбиками. Разметка Пламмера начинается после макро-разворота.")}
      {callout("Важно знать", "Цифры описывают уже случившийся срез. Они не задают сделку и не заменяют решение читателя.")}
    </section>

    <section class="sheet">
      <h2>Экономический пульт</h2>
      <div class="cards">{cards}</div>
      <div class="thermos">
        {thermometer(latest["value"], "Композитный индекс")}
        {thermometer(bpi["market"]["bpi"], "Ширина рынка, %")}
      </div>
      {callout("Как читать график (простым языком)", "Карточка показывает последнее значение и тонкую линию за доступную историю. Термометр композитного индекса: ближе к нулю — защитный фон, ближе к ста — более свободный фон для риска.")}
    </section>

    <section class="sheet">
      <h2>Рынок акций, облигаций и ставки</h2>
      <div class="chart-grid">
        {line_chart(imoex, "IMOEX, закрытие")}
        {line_chart(rgbi, "RGBI, закрытие", "#3f5c4a")}
        {line_chart(kbd, "Доходность КБД 10 лет, %", "#8a5a12")}
        {line_chart(comp_series, "Композитный индекс, 0–100", "#7a3b32")}
      </div>
      {bar_chart(block_items, "Блоки композитного индекса")}
      {callout("Как читать график (простым языком)", "Линия вверх значит, что показатель вырос относительно своей недавней истории. Столбики блоков показывают, какая часть сводного индекса сейчас слабее остальных.")}
    </section>

    <section class="sheet">
      <h2>Цены, ставка и кривая ОФЗ</h2>
      <div class="chart-grid">
        {line_chart(cpi_series, "Инфляция, % г/г", "#7a3b32")}
        {line_chart(key_series, "Ключевая ставка, %", "#3d4a3a")}
        {line_chart(usd, "USD/RUB", "#5c564c")}
        {line_chart(gold, "Золото в рублях", "#8a5a12")}
      </div>
      {bar_chart(curve_items, f"Кривая КБД на {curve['date']}, %", "")}
      {callout("Важно знать", "Инфляция и ставка меняются реже биржевых цен. На карточке указан месяц или дата решения, а не сегодняшний биржевой тик.")}
    </section>

    <section class="sheet">
      <h2>Ширина рынка и режим экономики</h2>
      <div class="chart-grid">
        {line_chart(bpi_series, "Доля бумаг в фазе покупки, %", "#3f5c4a")}
        {bar_chart(sector_items, "Ширина по секторам, %")}
      </div>
      {dalio_board(matrix)}
      {callout("Как читать график (простым языком)", "Ширина около 50% — граница между широким участием покупателей и продавцов. На матрице подсвечен один квадрант: куда сейчас смотрят рост и инфляция.")}
    </section>

    <section class="sheet">
      <h2>Лидеры тренда</h2>
      <p>В список попадают бумаги журнала с шаблоном тренда не ниже 6 из 8 или с сжатием диапазона. Это наблюдение, не заявка.</p>
      {leader_html}
      {callout("Важно знать", "Короткой истории недостаточно для шаблона: такая бумага в список лидеров не входит. Сжатие само по себе не означает продолжение роста.")}
    </section>
    """


CSS = """
@page { size: A4 landscape; margin: 10mm 12mm 12mm; }
* { box-sizing: border-box; }
body {
  margin: 0;
  color: #2c2822;
  background: #f3ead7;
  font-family: "Iowan Old Style", "Palatino Linotype", Palatino, "Times New Roman", serif;
  font-size: 11.5pt;
  line-height: 1.35;
}
.toolbar {
  position: sticky; top: 0; z-index: 5;
  display: flex; gap: 12px; align-items: center;
  padding: 10px 16px;
  background: #2f3330; color: #f6efe2;
  font-family: "Segoe UI", sans-serif;
}
.toolbar button, .toolbar a {
  background: #c4842a; color: #1d1a16; border: 0; border-radius: 4px;
  padding: 8px 12px; font-weight: 700; text-decoration: none; cursor: pointer;
}
.sheet { page-break-after: always; padding: 8px 4px 18px; }
h1 { font-size: 32pt; margin: 6px 0 8px; letter-spacing: 0.02em; }
h2 { font-size: 18pt; margin: 0 0 10px; border-bottom: 2px solid #2f3330; padding-bottom: 4px; }
h3 { font-size: 13pt; margin: 12px 0 6px; color: #3d4a3a; }
.kicker { text-transform: uppercase; letter-spacing: 0.14em; font-size: 9.5pt; color: #6d6254; }
.deck { font-size: 13pt; max-width: 46em; }
.plaques, .cards { display: grid; grid-template-columns: repeat(4, 1fr); gap: 8px; margin: 12px 0; }
.plaques div, .card, .thermo, .quad {
  background: #f7f1e4;
  border: 1px solid #d9cdb6;
  border-top: 4px solid #2f3330;
  padding: 8px 10px;
}
.plaques b, .card-value, .thermo-value { display: block; font-size: 16pt; color: #8a5a12; }
.plaques span, .card-note, .card-label, .thermo-title { display: block; font-size: 9pt; color: #5c564c; }
.card-label { text-transform: uppercase; letter-spacing: 0.06em; }
.spark { display: block; margin-top: 4px; width: 100%; height: 42px; }
.thermos { display: flex; gap: 18px; margin: 8px 0 12px; }
.chart-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
.chart { margin: 0; background: #f7f1e4; border: 1px solid #d9cdb6; padding: 6px; }
.chart figcaption, .chart h3 { font-size: 10.5pt; margin: 0 0 4px; }
.chart svg { width: 100%; height: auto; }
.callout { margin: 10px 0; padding: 8px 10px; border-left: 4px solid #c4842a; background: #f7f1e4; }
.callout strong { display: block; font-size: 9.5pt; letter-spacing: 0.04em; text-transform: uppercase; color: #8a5a12; }
.callout p { margin: 4px 0 0; }
.source-note { font-size: 9.5pt; color: #5c564c; margin: 6px 0; }
.quad-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
.quad.on { border-top-color: #c4842a; background: #f3e2c4; }
.quad em { display: block; font-style: normal; color: #8a5a12; font-size: 9pt; }
nav ol { columns: 6; font-size: 9.5pt; padding-left: 18px; }
table { border-collapse: collapse; width: 100%; margin: 8px 0; font-size: 10pt; background: #f7f1e4; }
th, td { border: 1px solid #d9cdb6; padding: 3px 6px; text-align: left; }
th { background: #2f3330; color: #f6efe2; font-weight: 600; }
figure.mark { margin: 8px 0; text-align: center; }
figure.mark img { max-width: 100%; max-height: 88mm; object-fit: contain; background: #fff; }
figure.chart, .chart-grid, table, .callout, ul { break-inside: avoid; page-break-inside: avoid; }
.ticker-head { display: flex; justify-content: space-between; align-items: baseline; gap: 12px; }
.status { font-size: 10pt; }
footer.legal { font-size: 8.5pt; color: #5c564c; page-break-before: always; }
@media print {
  body { background: #f3ead7; }
  .toolbar { display: none; }
  .sheet, section.ticker { break-after: page; }
}
"""


def parse_year_series(text: str):
    if ":" not in text:
        return None
    label, rest = text.split(":", 1)
    points = []
    for year, raw in re.findall(r"(20\d{2}):\s*([^;]+)", rest):
        token = raw.replace("%", "").replace(" ", "").replace(",", ".").strip()
        if not token or token == "нетданных" or "нет" in raw:
            continue
        try:
            points.append((year, float(token)))
        except ValueError:
            continue
    if len(points) < 2:
        return None
    return label.strip(), points


def fundamental_charts(blocks: list[tuple[str, str]]) -> str:
    preferred = ("выручка", "операционный доход", "чистая прибыль", "roe")
    picked = []
    for kind, text in blocks:
        if kind != "li":
            continue
        parsed = parse_year_series(text)
        if not parsed:
            continue
        label, points = parsed
        low = label.lower()
        if any(key in low for key in preferred):
            picked.append((label, points))
        if len(picked) == 3:
            break
    note = '<p class="source-note">Годовые цифры отчётности на этой странице взяты из smart-lab.</p>'
    if not picked:
        return note
    charts = []
    for label, points in picked:
        charts.append(bar_chart([(year, value) for year, value in points], label))
    return note + '<div class="chart-grid">' + "".join(charts) + "</div>"


def ticker_pages(tickers: list[dict]) -> str:
    nav = "".join(f'<li><a href="#{esc(t["id"])}">{esc(t["ticker"])}</a></li>' for t in tickers)
    parts = [
        f'<section class="sheet"><h2>Содержание разметки</h2><nav><ol>{nav}</ol></nav>'
        + callout(
            "Как читать график (простым языком)",
            "На первом графике бумаги отмечены точки цикла 0–C. На втором те же точки стоят рядом с уровнями отката. Таблица повторяет цены этих точек.",
        )
        + "</section>"
    ]
    for row in tickers:
        imgs = row["images"]
        cycle = imgs[0] if imgs else ""
        fibo = imgs[1] if len(imgs) > 1 else ""
        paras = row["paragraphs"]
        status = next((p for p in paras if p.replace("*", "").startswith("Статус:")), "")
        cycle_paras = []
        rest_paras = []
        seen_fibo = False
        open_list = False
        for kind, text in row["blocks"]:
            plain = text.replace("*", "")
            if plain.startswith("Те же буквы"):
                seen_fibo = True
            target = rest_paras if seen_fibo else cycle_paras
            if kind == "li":
                if not open_list:
                    target.append("<ul>")
                    open_list = True
                target.append(f"<li>{md_inline(text)}</li>")
                continue
            if open_list:
                target.append("</ul>")
                open_list = False
            if text.startswith("###"):
                target.append(f"<h3>{md_inline(text.lstrip('# ').strip())}</h3>")
            else:
                target.append("<p>" + md_inline(text).replace("\n", "<br>") + "</p>")
        if open_list:
            (rest_paras if seen_fibo else cycle_paras).append("</ul>")
        cycle_img = (
            f'<figure class="mark"><img src="plummer-{ISSUE}/{esc(cycle)}" alt="{esc(row["ticker"])} — цикл"></figure>'
            if cycle
            else ""
        )
        fibo_img = (
            f'<figure class="mark"><img src="plummer-{ISSUE}/{esc(fibo)}" alt="{esc(row["ticker"])} — откат"></figure>'
            if fibo
            else ""
        )
        parts.append(
            f"""
            <section class="ticker sheet" id="{esc(row['id'])}">
              <div class="ticker-head"><h2>{esc(row['title'])}</h2><div class="status">{md_inline(status.replace('*', ''))}</div></div>
              <h3>Цикл 0–C</h3>
              {cycle_img}
              {row['table']}
              {''.join(cycle_paras)}
            </section>
            <section class="ticker sheet">
              <h2>{esc(row['ticker'])} · уровни отката и отчётность</h2>
              {fibo_img}
              {fundamental_charts(row['blocks'])}
              {''.join(rest_paras)}
              {callout("Важно знать", "Буквы цикла — учебная разметка прошлой траектории. Статус описывает, выполнено ли недельное условие из памятки, и не является поручением.")}
            </section>
            """
        )
    return "".join(parts)


def legal_footer() -> str:
    return """
    <footer class="legal">
      <p>Информация, графики и расчёты носят исключительно справочно-образовательный характер и не являются индивидуальной инвестиционной рекомендацией (ИИР) в смысле ст. 6.1-1 Федерального закона от 22.04.1996 № 39-ФЗ «О рынке ценных бумаг». Все инвестиционные решения принимаются пользователем самостоятельно на свой риск.</p>
      <p>Упоминаемые имена и методики, включая разметку Пламмера, матрицу режимов и шаблон тренда, используются только для обозначения расчётных моделей. Права на имена принадлежат их правообладателям.</p>
      <p>Годовые показатели отчётности бумаг взяты из smart-lab. Котировки, кривые и статистика приводятся в справочно-образовательных целях и могут запаздывать относительно биржевого потока.</p>
    </footer>
    """


def build_html(tickers: list[dict]) -> str:
    return f"""<!DOCTYPE html>
<html lang="ru">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Журнал Пламмера {ISSUE}</title>
  <style>{CSS}</style>
</head>
<body>
  <div class="toolbar">
    <button type="button" onclick="window.print()">📰 Открыть выпуск журнала (Печать / PDF)</button>
    <a href="{ISSUE}-plummer-journal.pdf">Скачать PDF</a>
  </div>
  {macro_pages()}
  {ticker_pages(tickers)}
  {legal_footer()}
</body>
</html>
"""


def assert_clean(text: str) -> None:
    lowered = text
    hits = [token for token in FORBIDDEN if token.lower() in lowered.lower()]
    # dates and ordinary words should not trip; report exact leftovers
    if hits:
        raise SystemExit("forbidden tokens in journal: " + ", ".join(hits))


def render_pdf() -> None:
    chrome = "google-chrome"
    profile = Path("/tmp/chrome-plummer-journal")
    profile.mkdir(parents=True, exist_ok=True)
    cmd = [
        chrome,
        "--headless=new",
        "--disable-gpu",
        "--no-pdf-header-footer",
        "--user-data-dir=" + str(profile),
        "--print-to-pdf=" + str(OUT_PDF),
        OUT_HTML.resolve().as_uri(),
    ]
    tmp_pdf = OUT_PDF.with_suffix(".tmp.pdf")
    if tmp_pdf.exists():
        tmp_pdf.unlink()
    cmd[-2] = "--print-to-pdf=" + str(tmp_pdf)
    proc = subprocess.Popen(cmd, cwd=str(OUT_HTML.parent))
    try:
        proc.wait(timeout=90)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait(timeout=10)
    if not tmp_pdf.exists() or tmp_pdf.stat().st_size < 100000:
        raise SystemExit("PDF print failed")
    tmp_pdf.replace(OUT_PDF)


def main() -> None:
    if not SOURCE.exists():
        raise SystemExit(f"missing source {SOURCE}")
    tickers = parse_source(SOURCE)
    if len(tickers) != 58:
        raise SystemExit(f"expected 58 tickers, got {len(tickers)}")
    extract_charts(tickers)
    clean_chart_captions()
    html_text = build_html(tickers)
    assert_clean(html_text)
    OUT_HTML.write_text(html_text, encoding="utf-8")
    render_pdf()
    print(f"wrote {OUT_HTML} and {OUT_PDF}")


if __name__ == "__main__":
    main()
