"""Автосбор фундаментала по акциям РФ (Smart-Lab, soft-fail).

Пишет data/fundamentals.csv: net_income/EBITDA/net_debt (млрд ₽), ROE %, период отчёта.
При недоступности сайта сохраняет предыдущий CSV без падения сборки.
"""
from __future__ import annotations

import argparse
import csv
import re
import ssl
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from html import unescape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "fundamentals.csv"
RAW_DIR = ROOT / "data" / "raw" / "fundamentals"
QUARTERLY = ROOT / "data" / "clean" / "fundamentals_quarterly.csv"

SMARTLAB_TABLE = "https://smart-lab.ru/q/shares_fundamental/"
SMARTLAB_ROE = "https://smart-lab.ru/q/shares_fundamental/?field=roe"
UA = "Mozilla/5.0 (compatible; bond-purchase-agent/fundamentals; +https://github.com/alexeigudkov2018-jpg/bond-purchase-agent)"

COLUMNS = [
    "ticker",
    "name",
    "net_income_ltm_bn",
    "ebitda_ltm_bn",
    "net_debt_bn",
    "roe_pct",
    "report_period",
    "mcap_bn_source",
    "ev_bn_source",
    "source",
    "fetched_at",
]

# Тикеры скринера / алиасы Smart-Lab → канон терминала.
TICKER_ALIASES = {
    "X5": "FIVE",
    "FIVE": "FIVE",
    "SNGS": "SURG",
    "SURG": "SURG",
}


def _ssl_ctx() -> ssl.SSLContext:
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    return ctx


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _num(text: str | None) -> float | None:
    if text is None:
        return None
    raw = unescape(str(text)).replace("\xa0", " ").replace("\u202f", " ").strip()
    if not raw or raw in {"—", "-", "–", "n/a", "N/A"}:
        return None
    raw = raw.replace("%", "").replace(" ", "").replace(",", ".")
    # 1 313.4 → уже без пробелов; иногда 1&nbsp;313
    raw = re.sub(r"[^0-9.\-+eE]", "", raw)
    if not raw or raw in {".", "-", "+", "-."}:
        return None
    try:
        return float(raw)
    except ValueError:
        return None


def _fetch(url: str, timeout: float = 40.0) -> tuple[str | None, str]:
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "ru,en;q=0.8"})
        with urllib.request.urlopen(req, context=_ssl_ctx(), timeout=timeout) as resp:
            raw = resp.read()
        return raw.decode("utf-8", errors="replace"), "ok"
    except urllib.error.HTTPError as exc:
        return None, f"http_{exc.code}"
    except Exception as exc:  # noqa: BLE001
        return None, f"network:{type(exc).__name__}"


def _strip_tags(chunk: str) -> str:
    text = re.sub(r"<script[^>]*>.*?</script>", " ", chunk, flags=re.I | re.S)
    text = re.sub(r"<style[^>]*>.*?</style>", " ", text, flags=re.I | re.S)
    text = re.sub(r"<[^>]+>", " ", text)
    return unescape(text).replace("\xa0", " ")


def _parse_trades_table(html: str) -> tuple[list[str], list[list[str]]]:
    match = re.search(r'<table[^>]*class="[^"]*trades-table[^"]*"[^>]*>(.*?)</table>', html, flags=re.I | re.S)
    if not match:
        return [], []
    rows_html = re.findall(r"<tr[^>]*>(.*?)</tr>", match.group(1), flags=re.I | re.S)
    rows: list[list[str]] = []
    for row in rows_html:
        cells = re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", row, flags=re.I | re.S)
        clean = [" ".join(_strip_tags(c).split()) for c in cells]
        if clean:
            rows.append(clean)
    if not rows:
        return [], []
    return rows[0], rows[1:]


def _canon_ticker(raw: str) -> str:
    t = str(raw or "").strip().upper()
    return TICKER_ALIASES.get(t, t)


def parse_fundamental_table(html: str) -> dict[str, dict]:
    """Парсит сводную таблицу МСФО → млрд ₽ полей."""
    header, data = _parse_trades_table(html)
    if not header or not data:
        return {}
    # Нормализуем имена колонок.
    norm = [" ".join(h.lower().replace("\xa0", " ").split()) for h in header]

    def col(*needles: str) -> int | None:
        for i, name in enumerate(norm):
            if all(n in name for n in needles):
                return i
        return None

    i_ticker = col("тикер")
    i_name = col("название")
    i_mcap = col("капит")
    i_ev = col("ev")
    i_ni = next((i for i, n in enumerate(norm) if "чистая" in n and "прибыл" in n), None)
    if i_ni is None:
        i_ni = next((i for i, n in enumerate(norm) if "чистаяприбыл" in n.replace(" ", "")), None)
    i_rev = col("выручка")
    i_eveb = next((i for i, n in enumerate(norm) if "ev/ebitda" in n.replace(" ", "")), None)
    i_ebmarg = next((i for i, n in enumerate(norm) if "рентаб" in n and "ebitda" in n), None)
    i_debt = next((i for i, n in enumerate(norm) if "долг" in n and "ebitda" in n), None)
    i_report = next((i for i, n in enumerate(norm) if "отчет" in n or "отчёт" in n), None)
    if i_ticker is None:
        return {}

    out: dict[str, dict] = {}
    for row in data:
        if i_ticker >= len(row):
            continue
        ticker = _canon_ticker(row[i_ticker])
        if not ticker or not re.fullmatch(r"[A-Z0-9]{1,12}", ticker):
            continue
        name = row[i_name] if i_name is not None and i_name < len(row) else ticker
        mcap = _num(row[i_mcap]) if i_mcap is not None and i_mcap < len(row) else None
        ev = _num(row[i_ev]) if i_ev is not None and i_ev < len(row) else None
        ni = _num(row[i_ni]) if i_ni is not None and i_ni < len(row) else None
        rev = _num(row[i_rev]) if i_rev is not None and i_rev < len(row) else None
        eveb = _num(row[i_eveb]) if i_eveb is not None and i_eveb < len(row) else None
        ebmarg = _num(row[i_ebmarg]) if i_ebmarg is not None and i_ebmarg < len(row) else None
        debt_eb = _num(row[i_debt]) if i_debt is not None and i_debt < len(row) else None
        report = row[i_report] if i_report is not None and i_report < len(row) else ""

        ebitda = None
        if rev is not None and ebmarg is not None:
            ebitda = rev * (ebmarg / 100.0)
        if ebitda is None and ev is not None and eveb not in (None, 0):
            ebitda = ev / eveb

        net_debt = None
        if mcap is not None and ev is not None:
            net_debt = ev - mcap
        if net_debt is None and debt_eb is not None and ebitda not in (None, 0):
            net_debt = debt_eb * ebitda

        out[ticker] = {
            "ticker": ticker,
            "name": name,
            "net_income_ltm_bn": ni,
            "ebitda_ltm_bn": ebitda,
            "net_debt_bn": net_debt,
            "roe_pct": None,
            "report_period": report,
            "mcap_bn_source": mcap,
            "ev_bn_source": ev,
            "source": "smartlab_table",
        }
    return out


def parse_roe_table(html: str) -> dict[str, float]:
    header, data = _parse_trades_table(html)
    if not header or not data:
        return {}
    norm = [" ".join(h.lower().split()) for h in header]
    i_ticker = next((i for i, n in enumerate(norm) if "тикер" in n), None)
    i_roe = next((i for i, n in enumerate(norm) if "roe" in n), None)
    if i_ticker is None or i_roe is None:
        return {}
    out: dict[str, float] = {}
    for row in data:
        if i_ticker >= len(row) or i_roe >= len(row):
            continue
        ticker = _canon_ticker(row[i_ticker])
        roe = _num(row[i_roe])
        if ticker and roe is not None:
            out[ticker] = roe
    return out


def _ltm_net_income_from_quarterly(tickers: set[str]) -> dict[str, float]:
    """Добор ЧП (млрд) из локального quarterly CSV для банков вне сводной таблицы.

    Smart-Lab / ISS часто кладут нарастающий итог (YTD), поэтому суммировать
    кварталы нельзя — берём последний доступный period_end (предпочтительно annual).
    """
    if not QUARTERLY.exists():
        return {}
    best: dict[str, tuple[str, str, float]] = {}
    with QUARTERLY.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            ticker = _canon_ticker(row.get("ticker") or "")
            if ticker not in tickers:
                continue
            ni = _num(row.get("net_income"))
            period = str(row.get("period_end") or "")[:10]
            if ni is None or not period:
                continue
            ltm = str(row.get("ltm") or "").lower()
            kind = "1annual" if ltm == "annual" or period.endswith("-12-31") else "0interim"
            prev = best.get(ticker)
            # Свежий период; при равенстве дат — annual предпочтительнее.
            cand = (period, kind, ni / 1e9)
            if prev is None or cand[0] > prev[0] or (cand[0] == prev[0] and cand[1] > prev[1]):
                best[ticker] = cand
    return {ticker: val for ticker, (_p, _k, val) in best.items()}


def load_existing() -> dict[str, dict]:
    if not OUT.exists():
        return {}
    out: dict[str, dict] = {}
    with OUT.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            ticker = _canon_ticker(row.get("ticker") or "")
            if not ticker:
                continue
            item = {key: row.get(key) for key in COLUMNS}
            for key in ("net_income_ltm_bn", "ebitda_ltm_bn", "net_debt_bn", "roe_pct", "mcap_bn_source", "ev_bn_source"):
                item[key] = _num(item.get(key))
            out[ticker] = item
    return out


def write_fundamentals(rows: list[dict]) -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS, extrasaction="ignore")
        writer.writeheader()
        for row in sorted(rows, key=lambda r: r.get("ticker") or ""):
            writer.writerow({key: "" if row.get(key) is None else row.get(key) for key in COLUMNS})


def fetch_and_write(*, keep_on_fail: bool = True) -> dict:
    """Скачать Smart-Lab и обновить CSV. Soft-fail → прежние данные."""
    fetched_at = _now_iso()
    existing = load_existing()
    table_html, table_status = _fetch(SMARTLAB_TABLE)
    roe_html, roe_status = _fetch(SMARTLAB_ROE)

    RAW_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    if table_html:
        (RAW_DIR / f"smartlab_table_{stamp}.html").write_text(table_html, encoding="utf-8")
    if roe_html:
        (RAW_DIR / f"smartlab_roe_{stamp}.html").write_text(roe_html, encoding="utf-8")

    parsed = parse_fundamental_table(table_html) if table_html else {}
    roe_map = parse_roe_table(roe_html) if roe_html else {}

    if not parsed and not roe_map:
        msg = f"soft-fail fundamentals: table={table_status} roe={roe_status}; keep={len(existing)}"
        print(msg)
        if keep_on_fail and existing:
            return {"ok": False, "kept": True, "rows": len(existing), "status": msg}
        return {"ok": False, "kept": False, "rows": 0, "status": msg}

    # Объединяем: таблица + ROE; quarterly добор ЧП.
    merged: dict[str, dict] = dict(existing) if keep_on_fail else {}
    for ticker, row in parsed.items():
        prev = merged.get(ticker) or {}
        item = {**prev, **row, "fetched_at": fetched_at, "source": "smartlab_table"}
        merged[ticker] = item
    for ticker, roe in roe_map.items():
        item = merged.get(ticker) or {
            "ticker": ticker,
            "name": ticker,
            "net_income_ltm_bn": None,
            "ebitda_ltm_bn": None,
            "net_debt_bn": None,
            "report_period": "",
            "mcap_bn_source": None,
            "ev_bn_source": None,
            "source": "smartlab_roe",
        }
        item["roe_pct"] = roe
        item["fetched_at"] = fetched_at
        if item.get("source") != "smartlab_table":
            item["source"] = "smartlab_roe"
        merged[ticker] = item

    need_ni = {t for t, r in merged.items() if r.get("net_income_ltm_bn") is None}
    for ticker, ni_bn in _ltm_net_income_from_quarterly(need_ni).items():
        item = merged.get(ticker) or {"ticker": ticker, "name": ticker}
        item["net_income_ltm_bn"] = ni_bn
        item["source"] = (item.get("source") or "quarterly") + "+quarterly_ni"
        item["fetched_at"] = fetched_at
        merged[ticker] = item

    rows = list(merged.values())
    for row in rows:
        row["ticker"] = _canon_ticker(row.get("ticker") or "")
        row.setdefault("fetched_at", fetched_at)
    write_fundamentals(rows)
    status = (
        f"ok table={table_status}:{len(parsed)} roe={roe_status}:{len(roe_map)} "
        f"written={len(rows)}"
    )
    print(status)
    return {
        "ok": True,
        "kept": False,
        "rows": len(rows),
        "table": len(parsed),
        "roe": len(roe_map),
        "status": status,
    }


def quality_grade(pe: float | None, nd_ebitda: float | None, roe: float | None, net_income: float | None) -> dict:
    """Грейд A/B/C/D по трём правилам + запрет убытка/опасного долга."""
    loss = (net_income is not None and net_income <= 0) or (pe is not None and pe <= 0)
    high_debt = nd_ebitda is not None and nd_ebitda >= 3.5
    if loss or high_debt:
        reason = "убыток" if loss else f"долг ND/EBITDA {nd_ebitda:.1f}"
        return {"grade": "D", "score": 0, "low_debt": False, "high_roe": False, "cheap_pe": False, "reason": reason}

    low_debt = nd_ebitda is not None and nd_ebitda < 1.5
    high_roe = roe is not None and roe > 15.0
    cheap_pe = pe is not None and 0 < pe < 8.0
    score = int(low_debt) + int(high_roe) + int(cheap_pe)
    if score >= 3:
        grade = "A"
    elif score == 2:
        grade = "B"
    elif score == 1:
        grade = "C"
    else:
        grade = "C"
    return {
        "grade": grade,
        "score": score,
        "low_debt": low_debt,
        "high_roe": high_roe,
        "cheap_pe": cheap_pe,
        "reason": f"{score}/3",
    }


def enrich_with_mcap(fund_rows: list[dict], mcap_bn_by_ticker: dict[str, float | None]) -> list[dict]:
    """P/E и ND/EBITDA от свежей капитализации; EV/EBITDA при наличии долга."""
    out = []
    for row in fund_rows:
        ticker = _canon_ticker(row.get("ticker") or "")
        mcap = mcap_bn_by_ticker.get(ticker)
        if mcap is None and ticker == "FIVE":
            mcap = mcap_bn_by_ticker.get("X5")
        ni = row.get("net_income_ltm_bn")
        if isinstance(ni, str):
            ni = _num(ni)
        ebitda = row.get("ebitda_ltm_bn")
        if isinstance(ebitda, str):
            ebitda = _num(ebitda)
        net_debt = row.get("net_debt_bn")
        if isinstance(net_debt, str):
            net_debt = _num(net_debt)
        roe = row.get("roe_pct")
        if isinstance(roe, str):
            roe = _num(roe)

        pe = (mcap / ni) if mcap is not None and ni not in (None, 0) else None
        nd_ebitda = (net_debt / ebitda) if net_debt is not None and ebitda not in (None, 0) else None
        ev = (mcap + net_debt) if mcap is not None and net_debt is not None else None
        ev_ebitda = (ev / ebitda) if ev is not None and ebitda not in (None, 0) else None
        grade = quality_grade(pe, nd_ebitda, roe, ni)
        out.append(
            {
                **{k: row.get(k) for k in COLUMNS},
                "ticker": ticker,
                "mcap_bn": mcap,
                "pe": pe,
                "nd_ebitda": nd_ebitda,
                "ev_ebitda": ev_ebitda,
                "roe_pct": roe,
                "net_income_ltm_bn": ni,
                "ebitda_ltm_bn": ebitda,
                "net_debt_bn": net_debt,
                **grade,
            }
        )
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fail-hard", action="store_true", help="exit 1 if fetch empty (default soft-fail)")
    args = parser.parse_args(argv)
    result = fetch_and_write(keep_on_fail=not args.fail_hard)
    if args.fail_hard and not result.get("ok"):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
