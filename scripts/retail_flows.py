"""Месячные и дневные срезы потоков розницы рядом с AAII-РФ и NAAIM-РФ.

AAII-РФ и NAAIM-РФ считаются отдельно в scripts.futoi_sentiment.
Этот модуль собирает соседние материалы:
- месячный релиз Мосбиржи по частным инвесторам;
- месячный обзор рисков Банка России;
- СЧА и оценка притока БПИФов на Investfunds;
- открытые позиции фьючерса RGBI.
"""
from __future__ import annotations

import json
import math
import re
import subprocess
import tempfile
from datetime import datetime, timezone
from html import unescape
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DERIVED = ROOT / "data" / "derived"
OUT = DERIVED / "retail_flows.json"
FLOW_HIST = DERIVED / "retail_flow_series.json"

FUNDS = (
    {"ticker": "LQDT", "id": 5973, "kind": "cash", "label": "LQDT · денежный рынок"},
    {"ticker": "SBMM", "id": 7373, "kind": "cash", "label": "SBMM · денежный рынок"},
    {"ticker": "AKMM", "id": 8181, "kind": "cash", "label": "AKMM · денежный рынок"},
    {"ticker": "SBMX", "id": 5247, "kind": "equity", "label": "SBMX · акции"},
    {"ticker": "TMOS", "id": 6333, "kind": "equity", "label": "TMOS · акции"},
    {"ticker": "EQMX", "id": 6073, "kind": "equity", "label": "EQMX · акции"},
)
FALLBACK_MOEX_NEWS_ID = 106675
SITENEWS_PAGES = 20
RETAIL_TITLE_RE = re.compile(r"частн\w+\s+инвестор|инвестиц\w+\s+физическ", re.I)
MONTHS = {
    "январ": 1,
    "феврал": 2,
    "март": 3,
    "апрел": 4,
    "ма": 5,
    "июн": 6,
    "июл": 7,
    "август": 8,
    "сентябр": 9,
    "октябр": 10,
    "ноябр": 11,
    "декабр": 12,
}
MONTH_NAMES = {
    1: "январь",
    2: "февраль",
    3: "март",
    4: "апрель",
    5: "май",
    6: "июнь",
    7: "июль",
    8: "август",
    9: "сентябрь",
    10: "октябрь",
    11: "ноябрь",
    12: "декабрь",
}


def _num(v: Any) -> float | None:
    if v in (None, ""):
        return None
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(x):
        return None
    return x


def ru_num(raw: str | None) -> float | None:
    if raw is None:
        return None
    text = (
        str(raw)
        .replace("\xa0", "")
        .replace("\u202f", "")
        .replace(" ", "")
        .replace(",", ".")
        .replace("−", "-")
        .replace("–", "-")
        .replace("—", "-")
    )
    return _num(text)


def normalize_text(raw: str) -> str:
    text = unescape(raw or "")
    text = re.sub(r"<[^>]+>", " ", text)
    repl = {
        "\xa0": " ",
        "\u202f": " ",
        "\u2011": "-",
        "\u2013": "-",
        "\u2014": "-",
        "\u2212": "-",
        "&ndash;": "-",
        "&quot;": '"',
    }
    for src, dst in repl.items():
        text = text.replace(src, dst)
    text = re.sub(r"(\w)-\s+(\w)", r"\1-\2", text)
    return re.sub(r"\s+", " ", text).strip()


def _curl(url: str, dest: Path, timeout_s: int = 40, attempts: int = 3) -> None:
    last_err: Exception | None = None
    for i in range(max(1, attempts)):
        try:
            subprocess.run(
                [
                    "curl",
                    "-skL",
                    "--max-time",
                    str(timeout_s),
                    "-A",
                    "Mozilla/5.0 (compatible; bond-purchase-agent/1.0)",
                    "-o",
                    str(dest),
                    url,
                ],
                check=True,
                timeout=timeout_s + 15,
            )
            if dest.stat().st_size < 20:
                raise ValueError(f"empty response: {url}")
            return
        except Exception as exc:  # noqa: BLE001
            last_err = exc
            if i + 1 < attempts:
                import time

                time.sleep(0.8 * (i + 1))
    raise last_err or RuntimeError(f"fetch failed: {url}")


def _get_text(url: str, timeout_s: int = 40, attempts: int = 3) -> str:
    tmp = Path(tempfile.mkstemp(prefix="retail_flows_", suffix=".txt")[1])
    try:
        _curl(url, tmp, timeout_s=timeout_s, attempts=attempts)
        return tmp.read_text(encoding="utf-8", errors="replace")
    finally:
        tmp.unlink(missing_ok=True)


def _get_json(url: str, timeout_s: int = 40, attempts: int = 3) -> dict[str, Any]:
    return json.loads(_get_text(url, timeout_s=timeout_s, attempts=attempts))


def _table(data: dict[str, Any], block: str) -> list[dict[str, Any]]:
    blk = data.get(block) or {}
    cols = blk.get("columns") or []
    if cols and cols[0] == "ERROR_MESSAGE":
        return []
    rows = []
    for row in blk.get("data") or []:
        rows.append({cols[i]: row[i] if i < len(row) else None for i in range(len(cols))})
    return rows


def month_from_text(text: str) -> tuple[int | None, int | None]:
    low = (text or "").lower()
    year_m = re.search(r"(20\d{2})", low)
    year = int(year_m.group(1)) if year_m else None
    month = None
    for stem, num in MONTHS.items():
        if stem == "ма":
            if re.search(r"\bма[йяе]\b", low):
                month = 5
                break
            continue
        if stem in low:
            month = num
            break
    return year, month


def parse_moex_retail_release(title: str, body: str, news_id: int | None = None, published_at: str = "") -> dict[str, Any]:
    text = normalize_text(f"{title} {body}")
    year, month = month_from_text(text)

    def grab(pattern: str) -> float | None:
        m = re.search(pattern, text, re.I)
        return ru_num(m.group(1)) if m else None

    stocks = []
    stock_blob = ""
    m = re.search(r"Народный портфель.*?вошли (.+?)\. Среди БПИФ", text)
    if m:
        stock_blob = m.group(1)
        labels = {
            "Сбербанка": "Сбербанк",
            "ЛУКОЙЛа": "ЛУКОЙЛ",
            "Газпрома": "Газпром",
            "ВТБ": "ВТБ",
            "Т-Технологий": "Т-Технологии",
            "Х5": "Х5",
            "Яндекса": "Яндекс",
            "Роснефти": "Роснефть",
            "Новатэка": "Новатэк",
        }
        pair = re.search(
            r"Сбербанка\s*\(([\d\s,]+)%\s*и\s*([\d\s,]+)%\s*соответственно\)",
            text,
        )
        if pair:
            stocks.append({"name": "Сбербанк", "weight": ru_num(pair.group(1))})
            stocks.append({"name": "Сбербанк ап", "weight": ru_num(pair.group(2))})
        for name, w in re.findall(
            r"(ЛУКОЙЛа|Газпрома|ВТБ|Т-Технологий|Х5|Яндекса|Роснефти|Новатэка)\s*\(([\d\s,]+)%",
            stock_blob,
        ):
            stocks.append({"name": labels.get(name, name), "weight": ru_num(w)})

    funds = []
    for ticker, w in re.findall(r"\b([A-Z]{3,5})\s*\(([\d\s,]+)%\)", text):
        funds.append({"ticker": ticker, "weight": ru_num(w)})

    payload = {
        "ok": False,
        "news_id": news_id,
        "published_at": published_at,
        "title": title,
        "year": year,
        "month": month,
        "period": f"{MONTH_NAMES.get(month or 0, '')} {year}".strip() if year and month else "",
        "invest_bln": grab(r"ценные бумаги на Московской бирже в \w+ 20\d{2} года составил[аи]? ([\d\s,]+) млрд"),
        "bonds_bln": grab(r"вложили в облигации на Московской бирже ([\d\s,]+) млрд"),
        "equities_bln": grab(r"Приток в акции составил ([\d\s,]+) млрд"),
        "funds_bln": grab(r"паевые инвестиционные фонды - ([\d\s,]+) млрд"),
        "investors_mln": grab(r"брокерскими счетами на Московской бирже по итогам \w+ 20\d{2} года составило ([\d\s,]+) млн"),
        "accounts_mln": grab(r"открыто более ([\d\s,]+) млн счетов"),
        "equity_turnover_share": grab(r"Доля физлиц в объеме торгов акциями в \w+ составила ([\d\s,]+)%"),
        "bond_turnover_share": grab(r"в объеме торгов облигациями - ([\d\s,]+)%"),
        "forts_turnover_share": grab(r"на срочном рынке - ([\d\s,]+)%"),
        "iis_mln": grab(r"индивидуальных инвестиционных счетов \(ИИС\) по итогам \w+ составило ([\d\s,]+) млн"),
        "stocks": stocks,
        "bpifs": funds,
        "source": "https://iss.moex.com/iss/sitenews/{id}.json",
    }
    payload["ok"] = payload["invest_bln"] is not None and payload["bonds_bln"] is not None
    return payload


def parse_cbr_orfr(text: str, period_hint: str = "") -> dict[str, Any]:
    blob = normalize_text(text)
    year, month = month_from_text(period_hint or blob[:40])
    if month is None:
        year, month = month_from_text(blob[:80])

    def grab(pattern: str) -> float | None:
        m = re.search(pattern, blob, re.I)
        return ru_num(m.group(1)) if m else None

    retail_net = grab(
        r"Розничные инвесторы поддержали рынок, вернувшись к нетто-покупкам \(([\d\s,]+) млрд"
    )
    if retail_net is None:
        retail_net = grab(r"купили акций на ([\d\s,]+) млрд")
    prev = grab(r"после нетто-продаж в \w+ \((-?[\d\s,]+) млрд")
    if prev is None:
        prev = grab(r"после нетто-покупок в \w+ \((-?[\d\s,]+) млрд")

    payload = {
        "ok": False,
        "year": year,
        "month": month,
        "period": f"{MONTH_NAMES.get(month or 0, '')} {year}".strip() if year and month else period_hint,
        "retail_equity_net_bln": retail_net,
        "retail_equity_prev_bln": prev,
        "retail_equity_ytd_bln": grab(r"с начала года их нетто-\s*покупки составили ([\d\s,]+) млрд"),
        "retail_equity_prev_year_bln": grab(r"в 20\d{2} г\. купили акций на ([\d\s,]+) млрд"),
        "nfo_equity_bln": grab(r"НФО за счет собственных средств купили на ([\d\s,]+) млрд"),
        "szko_equity_bln": grab(r"СЗКО \((-?[\d\s,]+) млрд"),
        "nonfin_equity_bln": grab(r"нефинансовые организации \((-?[\d\s,]+) млрд"),
        "retail_deposits_bln": grab(r"рублевые депозиты уменьшился, составив ([\d\s,]+) млрд"),
        "retail_corp_bonds_bln": grab(r"рублевых корпоративных облигаций на ([\d\s,]+) млрд"),
        "retail_ofz_bln": grab(r"ОФЗ - на ([\d\s,]+) млрд"),
        "retail_equity_primary_secondary_bln": grab(
            r"чистым покупкам акций \(приобрели бумаг на первичном и вторичном рынках на ([\d\s,]+) млрд"
        ),
        "source": "https://www.cbr.ru/analytics/finstab/orfr/",
    }
    payload["ok"] = payload["retail_equity_net_bln"] is not None
    return payload


def parse_investfunds_nav(html: str) -> list[dict[str, Any]]:
    rows = []
    for date_s, unit_s, nav_s in re.findall(
        r"<td[^>]*>\s*(\d{2}\.\d{2}\.\d{4})\s*</td>\s*"
        r"<td[^>]*>\s*([\d\s\xa0]+(?:[.,]\d+)?)\s*</td>\s*"
        r"<td[^>]*>\s*([\d\s\xa0]+(?:[.,]\d+)?)\s*</td>",
        html,
        re.I,
    ):
        unit = ru_num(unit_s)
        nav = ru_num(nav_s)
        if unit is None or nav is None:
            continue
        day, month, year = date_s.split(".")
        rows.append({"date": f"{year}-{month}-{day}", "unit": unit, "nav": nav})
    # Keep the first occurrence of each date; the page repeats the same table.
    seen: set[str] = set()
    uniq = []
    for row in rows:
        if row["date"] in seen:
            continue
        seen.add(row["date"])
        uniq.append(row)
    uniq.sort(key=lambda r: r["date"], reverse=True)
    return uniq


def estimate_flow(latest: dict[str, Any], prev: dict[str, Any] | None) -> float | None:
    if not prev:
        return None
    unit = _num(latest.get("unit"))
    prev_unit = _num(prev.get("unit"))
    nav = _num(latest.get("nav"))
    prev_nav = _num(prev.get("nav"))
    if not unit or not prev_unit or nav is None or prev_nav is None or prev_unit == 0:
        return None
    return nav - prev_nav * (unit / prev_unit)


def parse_rgbi_positions(rows: list[dict[str, Any]]) -> dict[str, Any]:
    if not rows:
        return {"ok": False}
    day = max(str(r.get("tradedate") or "") for r in rows)
    fiz = yur = None
    for row in rows:
        if str(row.get("tradedate") or "") != day:
            continue
        if str(row.get("is_fiz")) in ("1", "1.0", "True", "true"):
            fiz = row
        else:
            yur = row
    if not fiz or not yur:
        return {"ok": False, "as_of": day}

    def share(row: dict[str, Any]) -> float | None:
        long_v = abs(_num(row.get("open_position_long")) or 0.0)
        short_v = abs(_num(row.get("open_position_short")) or 0.0)
        gross = long_v + short_v
        if gross <= 0:
            return None
        return 100.0 * long_v / gross

    return {
        "ok": True,
        "as_of": day,
        "asset": "RGBI",
        "fiz_long": _num(fiz.get("open_position_long")),
        "fiz_short": _num(fiz.get("open_position_short")),
        "yur_long": _num(yur.get("open_position_long")),
        "yur_short": _num(yur.get("open_position_short")),
        "fiz_long_share": share(fiz),
        "yur_long_share": share(yur),
        "fiz_persons": _num(fiz.get("persons_long")),
        "yur_persons": _num(yur.get("persons_long")),
    }


def find_moex_retail_news(cached_id: int | None = None) -> dict[str, Any] | None:
    best: dict[str, Any] | None = None
    start = 0
    floor_id = cached_id or 0
    for _ in range(SITENEWS_PAGES):
        data = _get_json(
            f"https://iss.moex.com/iss/sitenews.json?iss.meta=off&start={start}",
            timeout_s=45,
            attempts=3,
        )
        rows = _table(data, "sitenews")
        if not rows:
            break
        ids = []
        for row in rows:
            nid = int(row.get("id") or 0)
            ids.append(nid)
            title = str(row.get("title") or "")
            if RETAIL_TITLE_RE.search(title):
                if best is None or nid > int(best.get("id") or 0):
                    best = row
        start += len(rows)
        if best and floor_id and min(ids) <= floor_id:
            break
        if best and not floor_id:
            break
    news_id = int((best or {}).get("id") or cached_id or FALLBACK_MOEX_NEWS_ID)
    detail = _get_json(f"https://iss.moex.com/iss/sitenews/{news_id}.json?iss.meta=off")
    content = _table(detail, "content")
    if not content:
        return None
    rec = content[0]
    rec["id"] = news_id
    return rec


def fetch_cbr_review() -> dict[str, Any]:
    index_html = _get_text("https://www.cbr.ru/analytics/finstab/orfr/", timeout_s=45)
    pages = re.findall(r'href="(/analytics/fin_stab/orfr/ORFR_20\d{2}-\d{1,2}/)"', index_html)
    if not pages:
        pages = re.findall(r'href="(/analytics/fin_stab/ORFR_20\d{2}-\d{1,2}/)"', index_html)
    if not pages:
        raise RuntimeError("CBR ORFR index has no monthly page")
    page_url = "https://www.cbr.ru" + pages[0]
    page_html = _get_text(page_url, timeout_s=45)
    pdfs = re.findall(r'href="(/Collection/Collection/File/\d+/ORFR_[^"]+\.pdf)"', page_html, re.I)
    if not pdfs:
        raise RuntimeError("CBR ORFR page has no PDF")
    pdf_url = "https://www.cbr.ru" + pdfs[0]
    tmp = Path(tempfile.mkstemp(prefix="orfr_", suffix=".pdf")[1])
    try:
        _curl(pdf_url, tmp, timeout_s=60, attempts=3)
        try:
            from pypdf import PdfReader
        except ImportError as exc:  # pragma: no cover
            raise RuntimeError("pypdf is required to read the CBR review") from exc
        reader = PdfReader(str(tmp))
        text = "\n".join((page.extract_text() or "") for page in reader.pages)
    finally:
        tmp.unlink(missing_ok=True)
    parsed = parse_cbr_orfr(text, period_hint=text[:40])
    url_m = re.search(r"ORFR_(20\d{2})-(\d{1,2})", pages[0], re.I)
    if url_m:
        parsed["year"] = int(url_m.group(1))
        parsed["month"] = int(url_m.group(2))
        parsed["period"] = f"{MONTH_NAMES.get(parsed['month'], '')} {parsed['year']}".strip()
    parsed["page_url"] = page_url
    parsed["pdf_url"] = pdf_url
    return parsed


def fetch_fund_navs() -> dict[str, Any]:
    items = []
    errors = []
    as_of = ""
    for spec in FUNDS:
        url = f"https://investfunds.ru/funds/{spec['id']}/"
        try:
            html = _get_text(url, timeout_s=45, attempts=3)
            rows = parse_investfunds_nav(html)
            if len(rows) < 1:
                raise RuntimeError("NAV table empty")
            latest = rows[0]
            prev = rows[1] if len(rows) > 1 else None
            flow = estimate_flow(latest, prev)
            items.append(
                {
                    "ticker": spec["ticker"],
                    "kind": spec["kind"],
                    "label": spec["label"],
                    "date": latest["date"],
                    "unit": latest["unit"],
                    "nav": latest["nav"],
                    "prev_date": None if not prev else prev["date"],
                    "flow": flow,
                    "url": url,
                }
            )
            if latest["date"] > as_of:
                as_of = latest["date"]
        except Exception as exc:  # noqa: BLE001
            errors.append(f"{spec['ticker']}: {exc}")
    equity_nav = sum(x["nav"] for x in items if x["kind"] == "equity")
    cash_nav = sum(x["nav"] for x in items if x["kind"] == "cash")
    equity_n = sum(1 for x in items if x["kind"] == "equity")
    cash_n = sum(1 for x in items if x["kind"] == "cash")
    share = None
    if equity_n == 3 and cash_n == 3 and (equity_nav + cash_nav) > 0:
        share = 100.0 * equity_nav / (equity_nav + cash_nav)
    equity_flow = None
    cash_flow = None
    if equity_n == 3 and all(x.get("flow") is not None for x in items if x["kind"] == "equity"):
        equity_flow = sum(x["flow"] for x in items if x["kind"] == "equity")
    if cash_n == 3 and all(x.get("flow") is not None for x in items if x["kind"] == "cash"):
        cash_flow = sum(x["flow"] for x in items if x["kind"] == "cash")
    return {
        "ok": bool(items) and share is not None,
        "as_of": as_of,
        "items": items,
        "equity_nav": equity_nav if equity_n else None,
        "cash_nav": cash_nav if cash_n else None,
        "equity_share": share,
        "equity_flow": equity_flow,
        "cash_flow": cash_flow,
        "errors": errors,
        "source": "https://investfunds.ru/",
    }


def fetch_rgbi() -> dict[str, Any]:
    data = _get_json(
        "https://iss.moex.com/iss/statistics/engines/futures/markets/forts/"
        "openpositions/RGBI.json?iss.meta=off",
        timeout_s=45,
        attempts=4,
    )
    parsed = parse_rgbi_positions(_table(data, "open_positions"))
    parsed["source"] = "moex_openpositions"
    return parsed


def load_cached() -> dict[str, Any] | None:
    if not OUT.exists():
        return None
    try:
        data = json.loads(OUT.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return data if isinstance(data, dict) else None


def write_payload(payload: dict[str, Any] | None = None) -> Path:
    DERIVED.mkdir(parents=True, exist_ok=True)
    data = payload if payload is not None else build_payload()
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return OUT


def _load_flow_series() -> list[dict[str, Any]]:
    if not FLOW_HIST.exists():
        return []
    try:
        data = json.loads(FLOW_HIST.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    rows = data.get("history") if isinstance(data, dict) else data
    return list(rows) if isinstance(rows, list) else []


def _append_flow_series(funds: dict[str, Any], history: list[dict[str, Any]]) -> list[dict[str, Any]]:
    as_of = (funds or {}).get("as_of")
    eq = (funds or {}).get("equity_flow")
    cash = (funds or {}).get("cash_flow")
    share = (funds or {}).get("equity_share")
    if not as_of:
        return history
    ratio = None
    if eq is not None and cash is not None and abs(float(cash)) > 1e-6:
        ratio = float(eq) / abs(float(cash))
    elif share is not None:
        ratio = float(share)
    if ratio is None or not math.isfinite(ratio):
        return history
    row = {"date": str(as_of)[:10], "ratio": round(ratio, 4), "equity_flow": eq, "cash_flow": cash}
    if history and history[-1].get("date") == row["date"]:
        history[-1] = row
    else:
        history.append(row)
    if len(history) > 900:
        history = history[-900:]
    try:
        FLOW_HIST.parent.mkdir(parents=True, exist_ok=True)
        FLOW_HIST.write_text(
            json.dumps({"history": history}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    except OSError:
        pass
    return history


def build_payload() -> dict[str, Any]:
    cached = load_cached() or {}
    errors: list[str] = []
    moex = None
    cbr = None
    funds = None
    rgbi = None

    try:
        cached_id = ((cached.get("moex") or {}).get("news_id")) if cached else None
        rec = find_moex_retail_news(int(cached_id) if cached_id else None)
        if rec:
            moex = parse_moex_retail_release(
                str(rec.get("title") or ""),
                str(rec.get("body") or ""),
                news_id=int(rec.get("id") or 0) or None,
                published_at=str(rec.get("published_at") or ""),
            )
    except Exception as exc:  # noqa: BLE001
        errors.append(f"moex: {exc}")
    if not (moex and moex.get("ok")) and (cached.get("moex") or {}).get("ok"):
        moex = dict(cached["moex"])
        moex["stale"] = True
        errors.append("moex: using cached release")

    try:
        cbr = fetch_cbr_review()
    except Exception as exc:  # noqa: BLE001
        errors.append(f"cbr: {exc}")
    if not (cbr and cbr.get("ok")) and (cached.get("cbr") or {}).get("ok"):
        cbr = dict(cached["cbr"])
        cbr["stale"] = True
        errors.append("cbr: using cached review")

    try:
        funds = fetch_fund_navs()
    except Exception as exc:  # noqa: BLE001
        errors.append(f"funds: {exc}")
        funds = {"ok": False, "errors": [str(exc)]}
    if not (funds and funds.get("ok")) and (cached.get("funds") or {}).get("ok"):
        funds = dict(cached["funds"])
        funds["stale"] = True
        errors.append("funds: using cached NAV")

    try:
        rgbi = fetch_rgbi()
    except Exception as exc:  # noqa: BLE001
        errors.append(f"rgbi: {exc}")
    if not (rgbi and rgbi.get("ok")) and (cached.get("rgbi") or {}).get("ok"):
        rgbi = dict(cached["rgbi"])
        rgbi["stale"] = True
        errors.append("rgbi: using cached positions")

    ok = bool(
        (moex and moex.get("ok"))
        or (cbr and cbr.get("ok"))
        or (funds and funds.get("ok"))
        or (rgbi and rgbi.get("ok"))
    )
    as_of = ""
    for candidate in (
        (funds or {}).get("as_of"),
        (rgbi or {}).get("as_of"),
        (moex or {}).get("published_at"),
    ):
        if candidate:
            as_of = str(candidate)[:10]
            break
    flow_hist = _load_flow_series()
    if funds and funds.get("ok"):
        flow_hist = _append_flow_series(funds, flow_hist)
    return {
        "ok": ok,
        "as_of": as_of,
        "built_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "moex": moex or {"ok": False},
        "cbr": cbr or {"ok": False},
        "funds": funds or {"ok": False},
        "rgbi": rgbi or {"ok": False},
        "flowSeries": flow_hist,
        "errors": errors,
        "note": "Месячные потоки розницы и СЧА фондов. Физики и институционалы считаются отдельно.",
        "disclaimer": "Материал не является индивидуальной инвестиционной рекомендацией (не ИИР).",
    }


if __name__ == "__main__":
    payload = build_payload()
    if not payload.get("ok"):
        cached = load_cached()
        if cached and cached.get("ok"):
            cached["stale"] = True
            payload = cached
    path = write_payload(payload)
    print(
        "ok",
        payload.get("ok"),
        "as_of",
        payload.get("as_of"),
        "moex",
        (payload.get("moex") or {}).get("period"),
        "cbr",
        (payload.get("cbr") or {}).get("retail_equity_net_bln"),
        "equity_share",
        None
        if (payload.get("funds") or {}).get("equity_share") is None
        else round(float(payload["funds"]["equity_share"]), 2),
        "rgbi_yur",
        None
        if (payload.get("rgbi") or {}).get("yur_long_share") is None
        else round(float(payload["rgbi"]["yur_long_share"]), 1),
        "→",
        path,
    )
    for err in payload.get("errors") or []:
        print("warn", err)
