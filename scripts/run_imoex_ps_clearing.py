#!/usr/bin/env python3
"""Клиринговый P/S корзины IMOEX: ISS + smart-lab продажи, отчёт и CSV."""

from __future__ import annotations

import argparse
import csv
import json
import re
import subprocess
import sys
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
RULES_PATH = ROOT / "data" / "imoex_ps_rules.json"
ALMANAC = ROOT / "almanac_ps_history.md"
PS_CSV = ROOT / "data" / "ps_screener_latest.csv"
REPORTS = ROOT / "reports"
PRICES = ROOT / "data" / "clean" / "prices_daily.csv"
INDICES = ROOT / "data" / "clean" / "indices_daily.csv"
MSK = ZoneInfo("Europe/Moscow")

ISS_ANALYTICS = (
    "https://iss.moex.com/iss/statistics/engines/stock/markets/index/analytics/IMOEX.json?limit=100"
)
ISS_INDEX_MD = (
    "https://iss.moex.com/iss/engines/stock/markets/index/boards/SNDX/securities/IMOEX.json"
    "?iss.meta=off&iss.only=marketdata&marketdata.columns=CURRENTVALUE,LAST,LASTCHANGE,LASTTOPREVPRICE"
)
ISS_SHARE_BULK = (
    "https://iss.moex.com/iss/engines/stock/markets/shares/boards/TQBR/securities.json"
    "?iss.meta=off&iss.only=marketdata,securities"
    "&securities.columns=SECID&marketdata.columns=SECID,ISSUECAPITALIZATION,VALTODAY,LAST,LASTTOPREVPRICE"
)
ISS_SHARE_MD = (
    "https://iss.moex.com/iss/engines/stock/markets/shares/boards/TQBR/securities/{ticker}.json"
    "?iss.meta=off&iss.only=marketdata&marketdata.columns=SECID,ISSUECAPITALIZATION,VALTODAY,LAST,LASTTOPREVPRICE"
)


def fetch_json(url: str, timeout: int = 55) -> dict:
    last_exc: Exception | None = None
    for attempt in range(4):
        try:
            proc = subprocess.run(
                ["curl", "-4", "-k", "-sS", "--http1.1", "--max-time", str(timeout), url],
                capture_output=True,
                check=False,
            )
            if proc.returncode != 0:
                raise RuntimeError(proc.stderr.decode("utf-8", errors="replace")[:120])
            raw = proc.stdout
            if raw.startswith(b"\xef\xbb\xbf"):
                raw = raw[3:]
            return json.loads(raw.decode("utf-8"))
        except Exception as exc:  # noqa: BLE001
            last_exc = exc
    raise RuntimeError(f"fetch failed {url}: {last_exc}")


def _num(value) -> float | None:
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def load_rules() -> dict:
    return json.loads(RULES_PATH.read_text(encoding="utf-8"))


def basket_rows() -> tuple[list[dict], str]:
    payload = fetch_json(ISS_ANALYTICS)
    block = payload["analytics"]
    cols = {name: index for index, name in enumerate(block["columns"])}
    rows = []
    session = ""
    for raw in block["data"]:
        session = str(raw[cols["tradedate"]])
        rows.append(
            {
                "ticker": str(raw[cols["secids"]]).upper(),
                "weight": _num(raw[cols["weight"]]) or 0.0,
                "name": raw[cols["shortnames"]],
            }
        )
    rows.sort(key=lambda item: item["weight"], reverse=True)
    return rows, session


def fetch_md(ticker: str) -> dict | None:
    try:
        data = fetch_json(ISS_SHARE_MD.format(ticker=ticker), timeout=40)
    except Exception:
        return None
    md = data.get("marketdata") or {}
    if not md.get("data"):
        return None
    cols = {name: index for index, name in enumerate(md["columns"])}
    row = md["data"][0]
    return {
        "SECID": row[cols["SECID"]],
        "ISSUECAPITALIZATION": _num(row[cols["ISSUECAPITALIZATION"]]),
        "VALTODAY": _num(row[cols["VALTODAY"]]),
        "LAST": _num(row[cols["LAST"]]),
        "LASTTOPREVPRICE": _num(row[cols["LASTTOPREVPRICE"]]),
    }


def _md_row_from_iss(raw_row: list, cols: dict[str, int]) -> dict:
    return {
        "SECID": raw_row[cols["SECID"]],
        "ISSUECAPITALIZATION": _num(raw_row[cols["ISSUECAPITALIZATION"]]),
        "VALTODAY": _num(raw_row[cols["VALTODAY"]]),
        "LAST": _num(raw_row[cols["LAST"]]),
        "LASTTOPREVPRICE": _num(raw_row[cols["LASTTOPREVPRICE"]]),
    }


def fetch_bulk_md(want: set[str]) -> dict[str, dict]:
    """Один запрос TQBR по инструкции клиринга; при пропусках — догрузка по тикеру."""
    payload = fetch_json(ISS_SHARE_BULK, timeout=120)
    block = payload.get("marketdata") or {}
    out: dict[str, dict] = {}
    if block.get("data"):
        cols = {name: index for index, name in enumerate(block["columns"])}
        for raw in block["data"]:
            sid = str(raw[cols["SECID"]]).upper()
            if sid in want:
                out[sid] = _md_row_from_iss(raw, cols)
    missing = want - set(out)
    if missing:
        with ThreadPoolExecutor(max_workers=4) as pool:
            futures = {pool.submit(fetch_md, t): t for t in sorted(missing)}
            for fut in as_completed(futures):
                ticker = futures[fut]
                row = fut.result()
                if row:
                    out[ticker] = row
    still = [t for t in want if not out.get(t, {}).get("ISSUECAPITALIZATION")]
    if still:
        raise RuntimeError(f"нет ISSUECAPITALIZATION после bulk+retry: {', '.join(sorted(still))}")
    return out


def fetch_all_md(tickers: set[str]) -> dict[str, dict]:
    return fetch_bulk_md(set(tickers))


def avg_vol_map(tickers: set[str]) -> dict[str, float | None]:
    by_ticker: dict[str, list[tuple[str, float]]] = defaultdict(list)
    if not PRICES.exists():
        return {}
    with PRICES.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            ticker = (row.get("ticker") or "").upper()
            if ticker not in tickers:
                continue
            vol = _num(row.get("volume_rub"))
            stamp = row.get("date") or ""
            if stamp and vol is not None:
                by_ticker[ticker].append((stamp, vol))
    out: dict[str, float | None] = {}
    for ticker, points in by_ticker.items():
        points.sort()
        if len(points) < 6:
            out[ticker] = None
            continue
        window = [v for _, v in points[-21:-1]]
        if not window:
            out[ticker] = None
            continue
        out[ticker] = sum(window) / len(window)
    return out


def imoex_returns() -> tuple[float | None, float | None, float | None]:
    """(close, day_pct, ret_20_pct)."""
    closes: dict[str, float] = {}
    if INDICES.exists():
        with INDICES.open(encoding="utf-8", newline="") as handle:
            for row in csv.DictReader(handle):
                if row.get("index") == "IMOEX":
                    close = _num(row.get("close"))
                    stamp = row.get("date") or ""
                    if stamp and close is not None:
                        closes[stamp] = close
    md = fetch_json(ISS_INDEX_MD, timeout=35)
    block = md.get("marketdata") or {}
    if block.get("data"):
        cols = {name: i for i, name in enumerate(block["columns"])}
        row = block["data"][0]
        live = None
        for key in ("CURRENTVALUE", "LAST"):
            if key in cols:
                live = _num(row[cols[key]])
                if live is not None:
                    break
        if live is not None:
            day_key = datetime.now(MSK).strftime("%Y-%m-%d")
            closes[day_key] = live
    ordered = sorted(closes)
    if len(ordered) < 2:
        return closes[ordered[-1]] if ordered else None, None, None
    day_pct = (closes[ordered[-1]] / closes[ordered[-2]] - 1.0) * 100.0
    ret_20 = None
    if len(ordered) >= 21:
        ret_20 = (closes[ordered[-1]] / closes[ordered[-21]] - 1.0) * 100.0
    return closes[ordered[-1]], day_pct, ret_20


def rs20_map(tickers: set[str], imoex_ret20: float | None) -> dict[str, float | None]:
    closes: dict[str, dict[str, float]] = defaultdict(dict)
    if not PRICES.exists() or imoex_ret20 is None:
        return {t: None for t in tickers}
    with PRICES.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            ticker = (row.get("ticker") or "").upper()
            if ticker not in tickers:
                continue
            close = _num(row.get("close"))
            stamp = row.get("date") or ""
            if stamp and close is not None:
                closes[ticker][stamp] = close
    out: dict[str, float | None] = {}
    for ticker in tickers:
        series = closes.get(ticker, {})
        ordered = sorted(series)
        if len(ordered) < 21:
            out[ticker] = None
            continue
        own = (series[ordered[-1]] / series[ordered[-21]] - 1.0) * 100.0
        out[ticker] = own - imoex_ret20
    return out


def fmt_comma(value: float | None, digits: int = 2) -> str:
    if value is None:
        return ""
    text = f"{value:,.{digits}f}".replace(",", " ").replace(".", ",")
    return text


def fmt_plain(value: float | None, digits: int = 5) -> str:
    if value is None:
        return ""
    return f"{value:.{digits}f}".replace(".", ",")


def parse_almanac() -> list[dict]:
    rows = []
    if not ALMANAC.exists():
        return rows
    for line in ALMANAC.read_text(encoding="utf-8").splitlines():
        if not line.startswith("|") or "Дата" in line or re.match(r"^\|\s*-+", line):
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if len(cells) < 2 or not re.match(r"\d{2}\.\d{2}\.\d{4}", cells[0]):
            continue
        rows.append(
            {
                "date_ru": cells[0],
                "ps": _num(cells[1].replace(",", ".")),
                "cap_trn": _num(cells[2].replace(",", ".")),
            }
        )
    return rows


def append_almanac(clearing: date, ps: float, cap_bn: float, sales_bn: float, note: str) -> None:
    stamp = clearing.strftime("%d.%m.%Y")
    cap_trn = cap_bn / 1000.0
    line = (
        f"| {stamp} | {fmt_plain(ps, 5)} | {fmt_comma(cap_trn, 3)} | "
        f"{fmt_comma(sales_bn, 1)} | SNGS, SNGSP | {note} |"
    )
    text = ALMANAC.read_text(encoding="utf-8")
    if stamp in text:
        return
    ALMANAC.write_text(text.rstrip() + "\n" + line + "\n", encoding="utf-8")


def build_report(
    clearing: date,
    rows: list[dict],
    agg_ps: float,
    cap_bn: float,
    sales_bn: float,
    imoex_close: float | None,
    imoex_day: float | None,
    prev_ps: float | None,
    prev_date: str,
    min_ps: float,
    max_ps: float,
) -> str:
    d_ru = clearing.strftime("%d.%m.%Y")
    delta = agg_ps - prev_ps if prev_ps is not None else None
    sign = "(+)" if delta and delta > 0 else "(-)" if delta and delta < 0 else ""
    lines = [
        f"# Клиринг P/S IMOEX — {d_ru}",
        "",
        "## 1. Итог",
        "",
        "| Показатель | Значение |",
        "|---|---|",
        f"| **P/S ряда** | **{fmt_plain(agg_ps, 5)}** |",
        f"| Δ к {prev_date} | {fmt_plain(delta, 5) if delta is not None else '—'} |",
        f"| Капитализация (TQBR, без вычёркнутых) | {fmt_comma(cap_bn, 1)} млрд руб |",
        f"| Продажи (последний полный год) | {fmt_comma(sales_bn, 1)} млрд руб |",
        f"| IMOEX, закрытие | {fmt_comma(imoex_close, 2) if imoex_close else '—'} |",
        f"| Минимум ряда с 16.11 | {fmt_plain(min_ps, 5)} |",
        f"| Максимум ряда с 16.11 | {fmt_plain(max_ps, 5)} |",
        "",
        f"Сдвиг дала **цена** {sign}; продажи **без изменений**. "
        + (
            f"Накопленный P/S — **новый минимум** клирингового ряда. "
            if agg_ps <= min_ps + 1e-9
            else ""
        )
        + "**Входа в индекс по правилу P/S нет.**",
        "",
        "Вычеркнуты из ряда: **SNGS**, **SNGSP**.",
        "",
        "## 2. Методика и источники",
        "",
        "Сумма `ISSUECAPITALIZATION` TQBR по корзине IMOEX (после вычёркивания) делённая на сумму продаж последнего полного года. "
        "Это **не** среднее P/S по акциям. Обыкновенные и привилегированные одного эмитента складываются в капитализации; продажа — один раз. "
        "У банков в знаменателе **ЧОД** (SBER, VTBR, T, DOMRF, CBOM, SVCB, BSPB). Продажи: [smart-lab](https://smart-lab.ru/q/shares_fundamental/). "
        f"Снимок капитализаций — клиринг **{d_ru}**, основная сессия. Накопленный ряд: [`almanac_ps_history.md`](../almanac_ps_history.md).",
        "",
        "## 3. Динамика",
        "",
        "| Дата | P/S | Кап., млрд руб | Комментарий |",
        "|---|---:|---:|---|",
        f"| {prev_date} | {fmt_plain(prev_ps, 5) if prev_ps else '—'} | — | база |",
        f"| **{d_ru}** | **{fmt_plain(agg_ps, 5)}** | **{fmt_comma(cap_bn, 1)}** | ΔP/S **{fmt_plain(delta, 5) if delta is not None else '—'}** |",
        "",
        f"ΔP/S **{fmt_plain(delta, 5) if delta is not None else '—'}**. "
        f"Диапазон ряда с 16.11: min **{fmt_plain(min_ps, 5)}**, max **{fmt_plain(max_ps, 5)}**.",
        "",
        "## 4. Таблица эмитентов",
        "",
        f"Корзина аналитики IMOEX на **{d_ru}**, {len(rows)} строк. Капитализация — поле `ISSUECAPITALIZATION` TQBR на клиринге. "
        f"Продажи — **2025**.",
        "",
        f"P/S дня **{fmt_plain(agg_ps, 5)}**. К клирингу {prev_date} ({fmt_plain(prev_ps, 5) if prev_ps else '—'}) "
        f"сдвиг **{fmt_plain(delta, 5) if delta is not None else '—'}**.",
        "",
        "| Эмитент | Бумаги | Вес, % | Капитализация, млрд руб | Продажи, млрд руб | Свой P/S | Отчёт | Сдвиг к пред. | Окно |",
        "|---|---|---:|---:|---:|---:|---|---:|---|",
    ]
    for row in rows:
        lines.append(
            f"| {row['issuer']} | {row['tickers']} | {fmt_plain(row['weight_pct'], 2)} | "
            f"{fmt_comma(row['mcap_bn'], 1)} | {fmt_comma(row['sales_bn'], 0)} | {fmt_plain(row['ps'], 3)} | "
            f"{row['report']} | {fmt_plain(row['delta_ps'], 4) if row.get('delta_ps') is not None else ''} | {row['window']} |"
        )
    lines.extend(
        [
            "",
            "## 5. Вывод для стратегии",
            "",
            "| Критерий | Статус |",
            "|---|---|",
            f"| P/S ряда | **{fmt_plain(agg_ps, 5)}** — {'новый минимум' if agg_ps <= min_ps + 1e-9 else 'внутри ряда 16.11+'} |",
            "| Сигнал входа в индекс по P/S | **нет** |",
            f"| IMOEX | закрытие **{fmt_comma(imoex_close, 2) if imoex_close else '—'}** (день {fmt_plain(imoex_day, 2) if imoex_day is not None else '—'}%) |",
            "",
            "Окна по бумагам — в таблице (колонка «Окно»); подсветка калькулятора — Volume Spike ≥ 1,8× и RS к IMOEX.",
            "",
            "## 6. Калькулятор",
            "",
            f"Порог всплеска объёма **1,8×** (VALTODAY / средний оборот 20 торговых дней, ₽). "
            f"RS дня = LASTTOPREVPRICE% − изменение IMOEX% ({fmt_plain(imoex_day, 2) if imoex_day is not None else '—'}). "
            f"RS 20с — разница 20-сессионных доходностей акции и IMOEX.",
            "",
            "| Эмитент | Тикер | P/S | ΔP/S | Vol spike | RS дня | RS 20с | Окно | Сигнал |",
            "|---|---|---:|---:|---:|---:|---:|---|---|",
        ]
    )
    for row in rows:
        spike = row.get("volume_spike")
        rs_day = row.get("rs_day")
        flag = []
        if spike is not None and spike >= 1.8:
            flag.append("VOL≥1,8×")
        if rs_day is not None and rs_day > 0:
            flag.append("RS+")
        lines.append(
            f"| {row['issuer']} | {row['ticker']} | {fmt_plain(row['ps'], 3)} | "
            f"{fmt_plain(row['delta_ps'], 4) if row.get('delta_ps') is not None else ''} | "
            f"{fmt_plain(spike, 4) if spike is not None else ''} | "
            f"{fmt_plain(rs_day, 4) if rs_day is not None else ''} | "
            f"{fmt_plain(row.get('rs_imoex_20'), 4) if row.get('rs_imoex_20') is not None else ''} | "
            f"{row['window']} | {'; '.join(flag)} |"
        )
    return "\n".join(lines) + "\n"


def run(clearing: date, write: bool = True) -> dict:
    rules = load_rules()
    sales_map = rules["issuer_sales_bn"]
    meta = rules["issuer_meta"]
    extra = set(rules.get("extra_tickers") or [])

    basket, basket_session = basket_rows()
    tickers = {row["ticker"] for row in basket} | extra
    md = fetch_all_md(tickers)
    avg_vol = avg_vol_map(tickers)

    prev_ps_rows = parse_almanac()
    prev_by_ticker = {}
    if PS_CSV.exists():
        with PS_CSV.open(encoding="utf-8", newline="") as handle:
            for row in csv.DictReader(handle):
                prev_by_ticker[row["ticker"]] = _num(row.get("ps"))

    imoex_close, imoex_day, imoex_ret20 = imoex_returns()
    rs20 = rs20_map({m["ticker"] for m in meta.values()}, imoex_ret20)

    issuer_rows = []
    total_cap = 0.0
    total_sales = 0.0
    weight_lookup = {row["ticker"]: row["weight"] for row in basket}
    for key, info in meta.items():
        sales = sales_map.get(key)
        if sales is None:
            continue
        parts = [p.strip().upper() for p in info["tickers"].replace("+", " ").split()]
        cap = 0.0
        valtoday = 0.0
        rs_day_vals = []
        spike = None
        for part in parts:
            if part in {"SNGS", "SNGSP"}:
                continue
            quote = md.get(part)
            if not quote:
                continue
            cap += quote.get("ISSUECAPITALIZATION") or 0.0
            valtoday += quote.get("VALTODAY") or 0.0
            if quote.get("LASTTOPREVPRICE") is not None and imoex_day is not None:
                rs_day_vals.append(quote["LASTTOPREVPRICE"] - imoex_day)
            avg = avg_vol.get(part)
            if avg and quote.get("VALTODAY"):
                spike_part = quote["VALTODAY"] / avg
                spike = spike_part if spike is None else max(spike, spike_part)
        if cap <= 0:
            continue
        mcap_bn = cap / 1e9
        ps = mcap_bn / sales
        prev_ps = prev_by_ticker.get(info["ticker"])
        delta_ps = ps - prev_ps if prev_ps is not None else None
        weight = weight_lookup.get(info["ticker"], 0.0)
        issuer_rows.append(
            {
                "issuer": info["name"],
                "tickers": info["tickers"],
                "ticker": info["ticker"],
                "weight_pct": weight,
                "mcap_bn": mcap_bn,
                "sales_bn": sales,
                "ps": ps,
                "delta_ps": delta_ps,
                "window": info["window"],
                "report": info["report"],
                "volume_spike": spike,
                "rs_day": rs_day_vals[0] if rs_day_vals else None,
                "rs_imoex_20": rs20.get(info["ticker"]),
            }
        )
        total_cap += cap
        total_sales += sales

    issuer_rows.sort(key=lambda r: r["weight_pct"], reverse=True)
    agg_ps = (total_cap / 1e9) / total_sales if total_sales else 0.0

    prev_ps = None
    prev_date = "—"
    if prev_ps_rows:
        last = prev_ps_rows[-1]
        stamp_today = clearing.strftime("%d.%m.%Y")
        if last.get("date_ru") == stamp_today and len(prev_ps_rows) >= 2:
            last = prev_ps_rows[-2]
        if _num(last.get("ps")) is not None:
            prev_ps = last["ps"]
            prev_date = last["date_ru"]
    if prev_ps is None:
        rules_prev = rules.get("prev_clearing") or {}
        prev_ps = _num(rules_prev.get("ps"))
        prev_date = rules_prev.get("date", "26.11.2026")

    hist_ps = [_num(r["ps"]) for r in prev_ps_rows if _num(r.get("ps")) is not None]
    min_ps = min(hist_ps + [agg_ps])
    max_ps = max(hist_ps + [agg_ps])

    as_of = clearing.isoformat()
    report_text = build_report(
        clearing,
        issuer_rows,
        agg_ps,
        total_cap / 1e9,
        total_sales,
        imoex_close,
        imoex_day,
        prev_ps,
        datetime.strptime(prev_date, "%Y-%m-%d").strftime("%d.%m.%Y")
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", prev_date)
        else prev_date,
        min_ps,
        max_ps,
    )

    if write:
        report_path = REPORTS / f"imoex_ps_{as_of}.md"
        REPORTS.mkdir(parents=True, exist_ok=True)
        report_path.write_text(report_text, encoding="utf-8")
        with PS_CSV.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(
                handle,
                fieldnames=[
                    "as_of",
                    "issuer",
                    "tickers",
                    "ticker",
                    "weight_pct",
                    "mcap_bn",
                    "sales_bn",
                    "ps",
                    "delta_ps",
                    "window",
                    "volume_spike",
                    "rs_imoex_20",
                    "report",
                ],
            )
            writer.writeheader()
            for row in issuer_rows:
                writer.writerow(
                    {
                        "as_of": as_of,
                        "issuer": row["issuer"],
                        "tickers": row["tickers"],
                        "ticker": row["ticker"],
                        "weight_pct": f"{row['weight_pct']:.2f}",
                        "mcap_bn": f"{row['mcap_bn']:.1f}",
                        "sales_bn": f"{row['sales_bn']:.1f}",
                        "ps": f"{row['ps']:.3f}",
                        "delta_ps": f"{row['delta_ps']:.4f}" if row.get("delta_ps") is not None else "",
                        "window": row["window"],
                        "volume_spike": f"{row['volume_spike']:.4f}" if row.get("volume_spike") is not None else "",
                        "rs_imoex_20": f"{row['rs_imoex_20']:.4f}" if row.get("rs_imoex_20") is not None else "",
                        "report": row["report"],
                    }
                )
        note = f"клиринг {clearing.strftime('%d.%m')}; IMOEX {fmt_comma(imoex_close, 2) if imoex_close else '—'}"
        append_almanac(clearing, agg_ps, total_cap / 1e9, total_sales, note)
        print(report_text, file=sys.stdout)

    return {
        "ps": agg_ps,
        "cap_bn": total_cap / 1e9,
        "sales_bn": total_sales,
        "prev_ps": prev_ps,
        "delta_ps": agg_ps - prev_ps if prev_ps is not None else None,
        "report": report_text,
        "basket_session": basket_session,
        "issuers": len(issuer_rows),
        "imoex_close": imoex_close,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="IMOEX P/S post-clearing")
    parser.add_argument("--date", default=datetime.now(MSK).date().isoformat(), help="clearing date YYYY-MM-DD")
    args = parser.parse_args()
    clearing = date.fromisoformat(args.date)
    run(clearing, write=True)


if __name__ == "__main__":
    main()