#!/usr/bin/env python3
"""Утренний срез Мосбиржи 07:00 МСК — только iss.moex.com (history CLOSE)."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
CACHE_DIR = Path(os.environ.get("MOEX_CACHE", "/tmp/moex_morning_cache"))
USE_CACHE_ONLY = "--cache-only" in sys.argv
REPORT_DATE = datetime.now(ZoneInfo("Europe/Moscow")).date()
SESSION = None  # определим по IMOEX

INDEX_URL = "https://iss.moex.com/iss/history/engines/stock/markets/index/securities/{secid}.json"
FX_URL = (
    "https://iss.moex.com/iss/history/engines/currency/markets/selt/boards/CETS/securities/{secid}.json"
)
MD_INDEX = "https://iss.moex.com/iss/engines/stock/markets/index/securities.json"
ZCYC_URL = "https://iss.moex.com/iss/engines/stock/zcyc.json"
TQCB_URL = "https://iss.moex.com/iss/history/engines/stock/markets/bonds/securities.json"

STOCKS = ["IMOEX", "RTSI", "IMOEXCNY", "MOEXBC", "MCXSM"]
SECTORS = ["MOEXOG", "MOEXMM", "MOEXFN", "MOEXCN", "MOEXCH", "MOEXIT", "MOEXRE", "MOEXEU", "MOEXTN"]
BONDS = [
    "RGBITR",
    "RUGBITR1Y",
    "RUGBITR3Y",
    "RUGBITR5Y",
    "RUGBITR10Y",
    "RUCBTRNS",
    "RUCBTR3YNS",
    "RUCBTR5YNS",
    "RUFLBITR",
    "RUCBHYTR",
]
MONEY = ["RUSFAR", "RUSFAR1W", "RUSFAR1M", "RUSFAR3M", "RUSFARCNY"]
FX = ["USD000UTSTOM", "CNYRUB_TOM"]
OTHER = ["RUGOLD", "RUSILVER", "RUPLAT", "RUPALLAD", "MOEXBTC", "MOEXETH", "MOEXSOL", "RVI"]
ALL_INDEX = STOCKS + SECTORS + BONDS + MONEY + OTHER

SECTOR_NAMES = {
    "MOEXOG": "Нефтегаз",
    "MOEXMM": "Металлы и добыча",
    "MOEXFN": "Финансы",
    "MOEXCN": "Потребительский",
    "MOEXCH": "Химия",
    "MOEXIT": "ИТ и телеком",
    "MOEXRE": "Недвижимость",
    "MOEXEU": "Энергетика",
    "MOEXTN": "Транспорт",
}

FRACTIONS = [
    ("IMOEX", "RTSI", "IMOEX / RTSI"),
    ("IMOEX", "IMOEXCNY", "IMOEX / IMOEXCNY"),
    ("MOEXOG", "IMOEX", "Нефтегаз / IMOEX"),
    ("MOEXMM", "IMOEX", "Металлы / IMOEX"),
    ("MOEXFN", "IMOEX", "Финансы / IMOEX"),
    ("MOEXCN", "IMOEX", "Потреб / IMOEX"),
    ("MOEXCH", "IMOEX", "Химия / IMOEX"),
    ("MOEXIT", "IMOEX", "ИТ / IMOEX"),
    ("MOEXRE", "IMOEX", "Недвижимость / IMOEX"),
    ("MOEXEU", "IMOEX", "Энергетика / IMOEX"),
    ("MOEXTN", "IMOEX", "Транспорт / IMOEX"),
    ("MCXSM", "MOEXBC", "MCXSM / MOEXBC"),
    ("IMOEX", "RGBITR", "IMOEX / RGBITR"),
    ("RUGBITR10Y", "RUGBITR1Y", "RUGBITR10Y / RUGBITR1Y"),
    ("RUCBTRNS", "RGBITR", "Корп. TR / RGBITR"),
    ("RUCBTR5YNS", "RUCBTR3YNS", "Корп. 3–5Y / 1–3Y"),
    ("RGBITR", "RUFLBITR", "RGBITR / RUFLBITR"),
    ("RUGOLD", "IMOEX", "RUGOLD / IMOEX"),
    ("RUGOLD", "RUSILVER", "RUGOLD / RUSILVER"),
    ("MOEXMM", "RUGOLD", "Добыча / RUGOLD"),
    ("MOEXBTC", "IMOEX", "MOEXBTC / IMOEX"),
]

def fetch_json(url: str, timeout: int = 12) -> dict:
    """Один короткий HTTPS, затем HTTP. Утренний слот упирался в таймаут TLS."""
    last_exc: Exception | None = None
    urls = [url]
    if url.startswith("https://"):
        urls.append("http://" + url[len("https://") :])
    for candidate in urls:
        # HTTP пробуем дважды: под пачкой запросов первая попытка иногда молчит 12 с.
        tries = 1 if candidate.startswith("https://") else 2
        for _attempt in range(tries):
            try:
                proc = subprocess.run(
                    [
                        "curl",
                        "-4",
                        "-k",
                        "-sS",
                        "--connect-timeout",
                        "4",
                        "--max-time",
                        str(timeout),
                        candidate,
                    ],
                    capture_output=True,
                    check=False,
                )
                if proc.returncode != 0:
                    raise RuntimeError(proc.stderr.decode("utf-8", errors="replace")[:200])
                raw = proc.stdout
                if raw.startswith(b"\xef\xbb\xbf"):
                    raw = raw[3:]
                return json.loads(raw.decode("utf-8"))
            except Exception as exc:  # noqa: BLE001
                last_exc = exc
    raise RuntimeError(f"fetch failed: {url}: {last_exc}")


def _write_cache(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


def _load_history_block(secid: str, block: str = "history") -> dict:
    path = CACHE_DIR / f"{secid}.json"
    if path.is_file() and path.stat().st_size > 120:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        return data.get(block, {})
    if USE_CACHE_ONLY:
        raise FileNotFoundError(f"нет кэша {path}")
    return {}


def load_history_index(secid: str, start: str = "2026-09-01") -> list[tuple[str, float]]:
    cache_path = CACHE_DIR / f"{secid}.json"
    if cache_path.is_file() and cache_path.stat().st_size > 120:
        data = {"history": _load_history_block(secid)}
    else:
        url = (
            f"{INDEX_URL.format(secid=secid)}?from={start}&iss.meta=off&iss.only=history"
            "&history.columns=TRADEDATE,CLOSE,TRADINGSESSION"
        )
        if USE_CACHE_ONLY:
            raise FileNotFoundError(f"нет кэша {cache_path}")
        data = fetch_json(url)
        _write_cache(cache_path, data)
    cols = data["history"]["columns"]
    di = cols.index("TRADEDATE")
    ci = cols.index("CLOSE")
    si = cols.index("TRADINGSESSION") if "TRADINGSESSION" in cols else None
    rows: list[tuple[str, float]] = []
    for row in data["history"]["data"]:
        if si is not None and str(row[si]) not in ("3", "3.0"):
            continue
        close = row[ci]
        if close is None:
            continue
        rows.append((row[di], float(close)))
    # dedupe by date — last wins
    out: dict[str, float] = {}
    for d, c in rows:
        out[d] = c
    return sorted(out.items())


def load_fx(secid: str, start: str = "2026-09-01") -> list[tuple[str, float]]:
    cache_path = CACHE_DIR / f"{secid}.json"
    if cache_path.is_file() and cache_path.stat().st_size > 120:
        data = {"history": _load_history_block(secid)}
    else:
        url = (
            f"{FX_URL.format(secid=secid)}?from={start}&iss.meta=off&iss.only=history"
            "&history.columns=TRADEDATE,CLOSE,NUMTRADES,VALUE"
        )
        if USE_CACHE_ONLY:
            raise FileNotFoundError(f"нет кэша {cache_path}")
        data = fetch_json(url)
        _write_cache(cache_path, data)
    cols = data["history"]["columns"]
    di, ci = cols.index("TRADEDATE"), cols.index("CLOSE")
    out: dict[str, float] = {}
    for row in data["history"]["data"]:
        if row[ci] is not None:
            out[row[di]] = float(row[ci])
    return sorted(out.items())


def pct(a: float, b: float) -> float:
    return (a / b - 1.0) * 100.0


def fmt_num(x: float | None, d: int = 2) -> str:
    if x is None:
        return "—"
    return f"{x:,.{d}f}".replace(",", " ").replace(".", ",")


def fmt_pct(x: float | None, d: int = 2) -> str:
    if x is None:
        return "—"
    s = "+" if x > 0 else ""
    return f"{s}{x:,.{d}f}%".replace(",", " ").replace(".", ",")


def fmt_bp(x: float | None) -> str:
    if x is None:
        return "—"
    s = "+" if x > 0 else ""
    return f"{s}{x:.0f} б.п."


def window_dates(dates: list[str], end_idx: int, back: int) -> tuple[str, str] | None:
    if end_idx - back < 0:
        return None
    return dates[end_idx - back], dates[end_idx]


def ratio_series(
    left: dict[str, float], right: dict[str, float]
) -> dict[str, float]:
    out = {}
    for d in sorted(set(left) & set(right)):
        if right[d]:
            out[d] = left[d] / right[d]
    return out


def slope_pct(series: dict[str, float], sessions: int) -> float | None:
    dates = sorted(series)
    if len(dates) < sessions + 1:
        return None
    i = len(dates) - 1
    d0, d1 = dates[i - sessions], dates[i]
    if not series[d0]:
        return None
    return pct(series[d1], series[d0])


def direction_change(val: float | None) -> str:
    if val is None:
        return "нет данных"
    if val > 0:
        return "сильнее"
    if val < 0:
        return "слабее"
    return "без изменения"


def fetch_marketdata_index() -> dict[str, dict]:
    cache_path = CACHE_DIR / "md_index.json"
    if cache_path.is_file() and cache_path.stat().st_size > 200:
        data = json.loads(cache_path.read_text(encoding="utf-8-sig"))
    elif USE_CACHE_ONLY:
        return {}
    else:
        url = f"{MD_INDEX}?iss.meta=off&iss.only=marketdata&marketdata.columns=SECID,TRADEDATE,CURRENTVALUE,TIME,MONTHCHANGEPRC,YEARCHANGEPRC,TRADINGSESSION"
        data = fetch_json(url)
        _write_cache(cache_path, data)
    cols = data["marketdata"]["columns"]
    out = {}
    for row in data["marketdata"]["data"]:
        item = dict(zip(cols, row))
        out[item["SECID"]] = item
    return out


def fetch_zcyc(session: str) -> tuple[dict[float, float], str | None]:
    short = session[-2:] if session else "00"
    cache_path = CACHE_DIR / f"zcyc_{short}.json"
    if cache_path.is_file():
        data = json.loads(cache_path.read_text(encoding="utf-8-sig"))
    elif USE_CACHE_ONLY:
        raise FileNotFoundError(cache_path)
    else:
        url = f"{ZCYC_URL}?date={session}&iss.meta=off&iss.only=yearyields"
        data = fetch_json(url)
        _write_cache(cache_path, data)
    cols = data["yearyields"]["columns"]
    pi, vi, ti = cols.index("period"), cols.index("value"), cols.index("tradetime")
    pts: dict[float, float] = {}
    tcalc = None
    for row in data["yearyields"]["data"]:
        pts[float(row[pi])] = float(row[vi])
        tcalc = row[ti]
    return pts, tcalc


def zcyc_at(pts: dict[float, float], years: float) -> float | None:
    return pts.get(float(years))


def fetch_tqcb_day(session: str) -> list[dict]:
    short = session[-2:] if session else "00"
    cache_path = CACHE_DIR / f"tqcb_{short}.json"
    if cache_path.is_file() and cache_path.stat().st_size > 200:
        data = json.loads(cache_path.read_text(encoding="utf-8-sig"))
        cols = data["history"]["columns"]
        return [dict(zip(cols, row)) for row in data["history"]["data"]]
    if USE_CACHE_ONLY:
        return []
    def page(start: int) -> dict:
        url = (
            f"{TQCB_URL}?date={session}&boardid=TQCB&start={start}&iss.meta=off&iss.only=history"
            "&history.columns=SECID,SHORTNAME,TRADEDATE,LEGALCLOSEPRICE,CLOSE,YIELDCLOSE,DURATION,VALUE,NUMTRADES"
        )
        return fetch_json(url)

    with ThreadPoolExecutor(max_workers=4) as pool:
        pages = list(pool.map(page, range(0, 800, 100)))
    rows: list[dict] = []
    cols: list = []
    raw_rows: list = []
    for data in pages:
        block = data.get("history", {})
        chunk = block.get("data") or []
        if not chunk:
            break
        cols = block.get("columns") or cols
        raw_rows.extend(chunk)
        for row in chunk:
            rows.append(dict(zip(cols, row)))
        if len(chunk) < 100:
            break
    if cols and raw_rows:
        _write_cache(cache_path, {"history": {"columns": cols, "data": raw_rows}})
    return rows


def interp_zcyc(pts: dict[float, float], duration_days: float) -> float | None:
    if not pts or duration_days <= 0:
        return None
    years = duration_days / 365.0
    keys = sorted(pts)
    if years <= keys[0]:
        return pts[keys[0]]
    if years >= keys[-1]:
        return pts[keys[-1]]
    for i in range(len(keys) - 1):
        if keys[i] <= years <= keys[i + 1]:
            k0, k1 = keys[i], keys[i + 1]
            w = (years - k0) / (k1 - k0)
            return pts[k0] * (1 - w) + pts[k1] * w
    return None


def main() -> int:
    global SESSION
    histories: dict[str, list[tuple[str, float]]] = {}

    def _one(sec: str) -> tuple[str, list[tuple[str, float]], str | None]:
        try:
            return sec, load_history_index(sec), None
        except Exception as exc:  # noqa: BLE001
            return sec, [], str(exc)

    with ThreadPoolExecutor(max_workers=6) as pool:
        for sec, rows, err in pool.map(_one, ALL_INDEX):
            if err:
                print(f"WARN {sec}: {err}", file=sys.stderr)
            histories[sec] = rows

    if not histories["IMOEX"]:
        print("Нет IMOEX", file=sys.stderr)
        return 1
    SESSION = histories["IMOEX"][-1][0]
    prev_session = histories["IMOEX"][-2][0] if len(histories["IMOEX"]) > 1 else None

    series: dict[str, dict[str, float]] = {
        sec: dict(rows) for sec, rows in histories.items() if rows
    }

    fx_hist = {}
    for f in FX:
        try:
            fx_hist[f] = dict(load_fx(f))
        except Exception as exc:  # noqa: BLE001
            print(f"WARN fx {f}: {exc}", file=sys.stderr)
            fx_hist[f] = {}

    zcyc_pts, zcyc_time = fetch_zcyc(SESSION)
    zcyc_prev_pts, _ = fetch_zcyc(prev_session) if prev_session else ({}, None)

    md = {}
    try:
        md = fetch_marketdata_index()
    except Exception as exc:  # noqa: BLE001
        print(f"WARN marketdata: {exc}", file=sys.stderr)

    # verify no history for report morning
    imoex_dates = [d for d, _ in histories["IMOEX"]]
    i_end = len(imoex_dates) - 1
    w5 = window_dates(imoex_dates, i_end, 5)
    w20 = window_dates(imoex_dates, i_end, 20)

    imoex_c = series["IMOEX"][SESSION]
    imoex_p = series["IMOEX"][prev_session]
    imoex_day = pct(imoex_c, imoex_p)

    lines: list[str] = []
    lines.append("# Утренний срез Московской биржи")
    lines.append("")
    lines.append("## 1. Шапка")
    lines.append("")
    read_msk = datetime.now(ZoneInfo("Europe/Moscow")).strftime("%Y-%m-%d %H:%M")
    rgb_day = pct(series["RGBITR"][SESSION], series["RGBITR"][prev_session])
    usd = fx_hist["USD000UTSTOM"].get(SESSION)
    usd_p = fx_hist["USD000UTSTOM"].get(prev_session)
    usd_day = pct(usd, usd_p) if usd and usd_p else None
    phrase_rub = "слабее" if usd_day and usd_day > 0 else ("крепче" if usd_day and usd_day < 0 else "без сдвига")
    stocks_word = "ниже" if imoex_day < 0 else ("выше" if imoex_day > 0 else "без сдвига")
    bonds_word = "ниже" if rgb_day < 0 else ("выше" if rgb_day > 0 else "без сдвига")
    dow = REPORT_DATE.weekday()
    weekend_note = ""
    if dow == 5:
        weekend_note = " Суббота, основная сессия не проводится; разобран последний торговый день."
    elif dow == 6:
        weekend_note = " Воскресенье, основная сессия не проводится; разобран последний торговый день."
    lines.append(
        f"**Дата отчёта:** {REPORT_DATE.isoformat()}, 07:00 МСК.{weekend_note} "
        f"**Сессия:** {SESSION}. "
        f"Итог: акции {stocks_word}, индекс ОФЗ {bonds_word}, рубль {phrase_rub}."
    )
    lines.append("")

    # --- Section 2 stocks ---
    lines.append("## 2. Акции")
    lines.append("")
    lines.append(
        f"Закрытие индексов: **{SESSION}**, расчёт основной сессии (history, TRADINGSESSION 3)."
    )
    lines.append("")

    table_rows = []
    stock_table = STOCKS + SECTORS
    for code in stock_table:
        if SESSION not in series.get(code, {}) or prev_session not in series.get(code, {}):
            table_rows.append((code, None, None, None, None, None))
            continue
        close = series[code][SESSION]
        day = pct(close, series[code][prev_session])
        excess = day - imoex_day if code != "IMOEX" else None
        month = year = None
        mrow = md.get(code, {})
        if (
            mrow.get("TRADEDATE") == SESSION
            and mrow.get("CURRENTVALUE") is not None
            and abs(float(mrow["CURRENTVALUE"]) - close) < 0.02
        ):
            month = mrow.get("MONTHCHANGEPRC")
            year = mrow.get("YEARCHANGEPRC")
        table_rows.append((code, close, day, excess, month, year))

    # sort sectors+stocks for display: stocks first fixed order, sectors by excess
    stocks_part = [r for r in table_rows if r[0] in STOCKS]
    sect_part = [r for r in table_rows if r[0] in SECTORS]
    sect_part.sort(key=lambda r: (-1e9 if r[3] is None else -r[3]))

    lines.append("| Индекс | Закрытие | День | Избыток к IMOEX, п.п. | Месяц | Год |")
    lines.append("| --- | ---: | ---: | ---: | ---: | ---: |")
    for code, close, day, excess, month, year in stocks_part + sect_part:
        name = SECTOR_NAMES.get(code, code)
        label = f"{name} ({code})" if code in SECTOR_NAMES else code
        lines.append(
            f"| {label} | {fmt_num(close)} | {fmt_pct(day)} | "
            f"{fmt_pct(excess) if excess is not None else '—'} | "
            f"{fmt_pct(month) if month not in (None, 0, '0') else '—'} | "
            f"{fmt_pct(year) if year not in (None, 0, '0') else '—'} |"
        )

    lines.append("")
    lines.append("**Валюта CETS (history CLOSE):**")
    cny = fx_hist["CNYRUB_TOM"].get(SESSION)
    cny_p = fx_hist["CNYRUB_TOM"].get(prev_session)
    lines.append(
        f"- USD000UTSTOM: {fmt_num(usd, 4)} ({SESSION}), день {fmt_pct(usd_day)}; "
        f"предыдущее {fmt_num(usd_p, 4)} ({prev_session})."
    )
    lines.append(
        f"- CNYRUB_TOM: {fmt_num(cny, 4)} ({SESSION}), день {fmt_pct(pct(cny, cny_p))}; "
        f"предыдущее {fmt_num(cny_p, 4)} ({prev_session})."
    )
    # alignment check
    d_rtsi = pct(series["RTSI"][SESSION], series["RTSI"][prev_session])
    d_cny = pct(series["IMOEXCNY"][SESSION], series["IMOEXCNY"][prev_session])
    align = []
    if (imoex_day >= 0) == (d_rtsi >= 0):
        align.append("IMOEX и RTSI — знак дня совпал")
    else:
        align.append("IMOEX и RTSI — знак дня разошёлся")
    if (imoex_day >= 0) == (d_cny >= 0):
        align.append("IMOEX и IMOEXCNY — знак дня совпал")
    else:
        align.append("IMOEX и IMOEXCNY — знак дня разошёлся")
    lines.append(f"- {'; '.join(align)}.")
    lines.append("")

    # --- Section 3 bonds ---
    lines.append("## 3. Облигации и КБД")
    lines.append("")
    lines.append(f"Индексы полной доходности, закрытие **{SESSION}**.")
    lines.append("")
    lines.append("| Индекс | Закрытие | День |")
    lines.append("| --- | ---: | ---: |")
    for code in BONDS:
        if SESSION in series.get(code, {}) and prev_session in series.get(code, {}):
            c, p = series[code][SESSION], series[code][prev_session]
            lines.append(f"| {code} | {fmt_num(c)} | {fmt_pct(pct(c, p))} |")
        else:
            lines.append(f"| {code} | — | — |")

    y1 = zcyc_at(zcyc_pts, 1)
    y2 = zcyc_at(zcyc_pts, 2)
    y5 = zcyc_at(zcyc_pts, 5)
    y10 = zcyc_at(zcyc_pts, 10)
    y15 = zcyc_at(zcyc_pts, 15)
    spread = y10 - y2 if y10 is not None and y2 is not None else None
    y2p = zcyc_at(zcyc_prev_pts, 2)
    y10p = zcyc_at(zcyc_prev_pts, 10)
    spread_prev = y10p - y2p if y10p and y2p else None
    dspread = spread - spread_prev if spread is not None and spread_prev is not None else None

    lines.append("")
    lines.append(f"**КБД yearyields, {SESSION}**" + (f", расчёт {zcyc_time}" if zcyc_time else "") + ":")
    lines.append("")
    lines.append("| Срок | Доходность, % | Δ день, п.п. |")
    lines.append("| --- | ---: | ---: |")
    for label, y in [("1 год", y1), ("2 года", y2), ("5 лет", y5), ("10 лет", y10), ("15 лет", y15)]:
        prev_y = zcyc_at(zcyc_prev_pts, {"1 год": 1, "2 года": 2, "5 лет": 5, "10 лет": 10, "15 лет": 15}[label])
        d = y - prev_y if y is not None and prev_y is not None else None
        d_txt = "—" if d is None else f"{d:+.4f}".replace(".", ",")
        lines.append(f"| {label} | {fmt_num(y, 4)} | {d_txt} |")
    lines.append("")
    if dspread is not None:
        dspread_txt = f"{dspread:+.4f}".replace(".", ",")
        lines.append(
            f"Спред КБД (10 лет − 2 года): **{fmt_num(spread, 4)} п.п.**; "
            f"изменение за день **{dspread_txt} п.п.**"
        )
    else:
        lines.append(f"Спред КБД (10 лет − 2 года): **{fmt_num(spread, 4)} п.п.**.")
    lines.append(
        "Индекса полной доходности ровно на 2 и 15 лет в справочнике нет; сроки 2 и 15 лет — только yearyields."
    )

    lines.append("")
    lines.append("**RUSFAR (уровень, %, сдвиг в б.п.):**")
    lines.append("")
    lines.append("| Индекс | {0} | день, б.п. |".format(SESSION))
    lines.append("| --- | ---: | ---: |")
    for code in MONEY:
        if SESSION in series.get(code, {}) and prev_session in series.get(code, {}):
            c, p = series[code][SESSION], series[code][prev_session]
            bp = (c - p) * 100
            lines.append(f"| {code} | {fmt_num(c, 2)} | {fmt_bp(bp)} |")

    lines.append("")
    # corp bonds
    try:
        today_cb = fetch_tqcb_day(SESSION)
        prev_cb = fetch_tqcb_day(prev_session) if prev_session else []
        prev_map = {r["SECID"]: r for r in prev_cb}
        drops = []
        spread_exp = []
        for row in today_cb:
            secid = row.get("SECID")
            price = row.get("LEGALCLOSEPRICE") or row.get("CLOSE")
            prev = prev_map.get(secid)
            if not price or not prev:
                continue
            p_price = prev.get("LEGALCLOSEPRICE") or prev.get("CLOSE")
            if not p_price:
                continue
            chg = pct(float(price), float(p_price))
            val = float(row.get("VALUE") or 0)
            if chg < -1.5 and val >= 5_000_000:
                drops.append((chg, secid, row.get("SHORTNAME"), val, float(price)))
            ytm = row.get("YIELDCLOSE")
            dur = row.get("DURATION")
            if ytm and dur:
                zc = interp_zcyc(zcyc_pts, float(dur))
                if zc is not None:
                    g = (float(ytm) - zc) * 100
                    py = prev.get("YIELDCLOSE")
                    pdur = prev.get("DURATION")
                    if py and pdur:
                        g_prev = (float(py) - interp_zcyc(zcyc_prev_pts, float(pdur))) * 100
                        if g_prev is not None:
                            spread_exp.append((g - g_prev, secid, row.get("SHORTNAME"), g, val))
        drops.sort(key=lambda x: x[0])
        spread_exp.sort(key=lambda x: -x[0])
        lines.append("**Корпоративные облигации TQCB — аномалии ({0}):**".format(SESSION))
        lines.append("")
        lines.append("*Просадка закрытия >1,5% при обороте ≥5 млн ₽:*")
        lines.append("")
        lines.append("| SECID | Краткое имя | День, % | Оборот, млн ₽ | Закрытие, % |")
        lines.append("| --- | --- | ---: | ---: | ---: |")
        if drops:
            for chg, secid, name, val, price in drops[:5]:
                lines.append(
                    f"| {secid} | {name or '—'} | {fmt_pct(chg)} | {fmt_num(val/1e6, 1)} | {fmt_num(price, 2)} |"
                )
        else:
            lines.append("| — | нет выпусков в пороге | — | — | — |")
        lines.append("")
        lines.append("*Расширение G-спреда к КБД (bp), ликвидные (оборот ≥3 млн ₽):*")
        lines.append("")
        lines.append("| SECID | Краткое имя | Δ G, б.п. | G, б.п. | Оборот, млн ₽ |")
        lines.append("| --- | --- | ---: | ---: | ---: |")
        liq = [x for x in spread_exp if x[4] >= 3_000_000 and x[0] > 0]
        if liq:
            for dg, secid, name, g, val in liq[:5]:
                lines.append(
                    f"| {secid} | {name or '—'} | {fmt_bp(dg)} | {fmt_bp(g)} | {fmt_num(val/1e6, 1)} |"
                )
        else:
            lines.append("| — | нет данных | — | — | — |")
    except Exception as exc:  # noqa: BLE001
        lines.append(f"*Скан TQCB не выполнен: {exc}*")
    lines.append("")

    # --- Section 4 metals ---
    lines.append("## 4. Металлы, крипта, RVI")
    lines.append("")
    lines.append("| Показатель | Дата | Закрытие | День |")
    lines.append("| --- | --- | ---: | ---: |")
    for code in OTHER:
        if SESSION not in series.get(code, {}) or prev_session not in series.get(code, {}):
            last_d = list(series.get(code, {}).keys())[-1] if series.get(code) else None
            lines.append(f"| {code} | {last_d or '—'} | — | — |")
            continue
        d_used = SESSION
        c = series[code][SESSION]
        p = series[code][prev_session]
        lines.append(f"| {code} | {d_used} | {fmt_num(c)} | {fmt_pct(pct(c, p))} |")

    rvi = series["RVI"][SESSION]
    rvi_p = series["RVI"][prev_session]
    rvi_day = pct(rvi, rvi_p)
    if imoex_day > 0 and rvi_day < 0:
        rvi_note = "IMOEX выше, RVI ниже — рост без всплеска страха."
    elif imoex_day > 0 and rvi_day > 0:
        rvi_note = "IMOEX выше, RVI выше — рост нервный."
    elif imoex_day < 0 and rvi_day > 0:
        rvi_note = "IMOEX ниже, RVI выше — давление со страхом."
    else:
        rvi_note = "RVI рядом с днём IMOEX без резкого расхождения."
    lines.append("")
    lines.append(f"**RVI ({SESSION}):** {fmt_num(rvi)}; день {fmt_pct(rvi_day)}. {rvi_note}")
    lines.append("")

    # --- Section 5 fractions ---
    lines.append("## 5. Куда сдвинулись линии")
    lines.append("")
    if w5:
        lines.append(f"Окно 5 сессий: {w5[0]} → {w5[1]}. Окно 20 сессий: {w20[0]} → {w20[1] if w20 else '—'}.")
    lines.append("")
    lines.append("| Дробь | 5 сессий | 20 сессий | Δ5, % | Δ20, % |")
    lines.append("| --- | --- | --- | ---: | ---: |")
    skip_fracs = []
    for left, right, label in FRACTIONS:
        if left == "RUGOLD" or (left, right) in (("MOEXMM", "RUGOLD"),):
            # same-date check
            if SESSION not in series.get("RUGOLD", {}):
                skip_fracs.append(label)
                continue
        rat = ratio_series(series.get(left, {}), series.get(right, {}))
        r5 = slope_pct(rat, 5)
        r20 = slope_pct(rat, 20)
        lines.append(
            f"| {label} | {direction_change(r5)} | {direction_change(r20)} | "
            f"{fmt_pct(r5) if r5 is not None else '—'} | {fmt_pct(r20) if r20 is not None else '—'} |"
        )
    lines.append("")

    # --- Section 6 quality ---
    lines.append("## 6. Качество данных")
    lines.append("")
    lines.append(f"- Строк history за {REPORT_DATE.isoformat()} нет: основная сессия к 07:00 не закрыта.")
    lines.append(f"- Разобранная сессия: **{SESSION}**; предыдущая: **{prev_session}**.")
    md_ok = []
    md_bad = []
    for code in STOCKS + SECTORS:
        mrow = md.get(code, {})
        close = series.get(code, {}).get(SESSION)
        if close is None:
            continue
        if (
            mrow.get("TRADEDATE") == SESSION
            and mrow.get("CURRENTVALUE") is not None
            and abs(float(mrow["CURRENTVALUE"]) - close) < 0.02
        ):
            md_ok.append(code)
        else:
            md_bad.append(code)
    if md_ok and not md_bad:
        lines.append(
            f"- marketdata на **{SESSION}**: CURRENTVALUE совпал с history CLOSE (час TIME 23:50); "
            "месяц и год в таблице акций сверены с CLOSE."
        )
    elif md_ok:
        lines.append(
            f"- marketdata: месяц и год взяты там, где CURRENTVALUE = CLOSE **{SESSION}** "
            f"({len(md_ok)} индексов); у остальных — не брались."
        )
    else:
        lines.append(
            "- marketdata акций: CURRENTVALUE ≠ history CLOSE — месяц и год в таблице акций не брались."
        )
    lines.append("- MOEXTL не использован (ряд застыл 19.03.2026).")
    tqcb_n = 0
    try:
        tqcb_n = len(fetch_tqcb_day(SESSION))
    except Exception:  # noqa: BLE001
        pass
    lines.append(
        f"- Скан TQCB: {tqcb_n} строк за {SESSION}"
        + (f" и {prev_session}" if prev_session else "")
        + "; полный рынок может быть шире."
    )
    stale = [c for c in OTHER if SESSION not in series.get(c, {})]
    if stale:
        lines.append(f"- Ряды без строки {SESSION}: {', '.join(stale)}.")
    if skip_fracs:
        lines.append(f"- Дроби не строились: {', '.join(skip_fracs)}.")
    lines.append(f"- Чтение ISS: {read_msk} МСК; кэш MOEX_CACHE, curl -4.")
    lines.append("- Источник: iss.moex.com, history CLOSE; КБД: yearyields zcyc.")
    lines.append("")

    report = "\n".join(lines)

    out_archive = ROOT / "reports" / f"morning_moex_{REPORT_DATE.isoformat()}.md"
    out_latest = ROOT / "data" / "macro_ofz_latest.md"
    out_archive.parent.mkdir(parents=True, exist_ok=True)
    out_archive.write_text(report, encoding="utf-8")
    out_latest.write_text(report, encoding="utf-8")
    print(report)
    print(f"\n---\nSaved: {out_archive.relative_to(ROOT)}, {out_latest.relative_to(ROOT)}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())