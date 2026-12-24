"""Макро-барометр Эдварда Ярдени (адаптация под РФ).

Soft-fail + кэш data/yardeni_macro.json.
Источники: CBR MainInfoXML / monetary_agg.xlsx, MOEX ISS / локальные CSV, fundamentals.
"""
from __future__ import annotations

import csv
import json
import math
import statistics
import subprocess
import tempfile
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
CLEAN = ROOT / "data" / "clean"
DATA = ROOT / "data"
CACHE = DATA / "yardeni_macro.json"
DERIVED = DATA / "derived"

CBR_SOAP = "https://www.cbr.ru/DailyInfoWebServ/DailyInfo.asmx"
M2_XLSX = "https://www.cbr.ru/vfs/statistics/credit_statistics/monetary_agg.xlsx"
INFL_PAGE = "https://www.cbr.ru/hd_base/infl/"


def _num(v: Any) -> float | None:
    if v in (None, ""):
        return None
    try:
        if isinstance(v, str):
            v = v.replace(",", ".").replace("\xa0", "").replace(" ", "").strip()
        x = float(v)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(x):
        return None
    return x


def _curl(url: str, *, timeout_s: int = 45, data: bytes | None = None, headers: list[str] | None = None) -> bytes:
    tmp = Path(tempfile.mkstemp(prefix="yardeni_", suffix=".bin")[1])
    cmd = ["curl", "-sk", "--max-time", str(timeout_s), "-o", str(tmp)]
    if headers:
        for h in headers:
            cmd.extend(["-H", h])
    if data is not None:
        cmd.extend(["--data-binary", "@-"])
    cmd.append(url)
    try:
        subprocess.run(
            cmd,
            input=data,
            check=True,
            timeout=timeout_s + 20,
        )
        raw = tmp.read_bytes()
        if len(raw) < 40:
            raise ValueError("empty response")
        return raw
    finally:
        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            pass


def load_cache() -> dict[str, Any] | None:
    if not CACHE.exists():
        return None
    try:
        data = json.loads(CACHE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return data if isinstance(data, dict) else None


def write_cache(payload: dict[str, Any]) -> Path:
    DATA.mkdir(parents=True, exist_ok=True)
    CACHE.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    try:
        DERIVED.mkdir(parents=True, exist_ok=True)
        (DERIVED / "yardeni_macro.json").write_text(
            json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    except OSError:
        pass
    return CACHE


# ─── CBR ─────────────────────────────────────────────────────────────────────


def fetch_main_info() -> dict[str, Any]:
    body = (
        b'<?xml version="1.0" encoding="utf-8"?>'
        b'<soap:Envelope xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" '
        b'xmlns:xsd="http://www.w3.org/2001/XMLSchema" '
        b'xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">'
        b'<soap:Body><MainInfoXML xmlns="http://web.cbr.ru/" /></soap:Body>'
        b"</soap:Envelope>"
    )
    raw = _curl(
        CBR_SOAP,
        data=body,
        headers=[
            "Content-Type: text/xml; charset=utf-8",
            'SOAPAction: "http://web.cbr.ru/MainInfoXML"',
        ],
        timeout_s=30,
    )
    root = ET.fromstring(raw)
    out: dict[str, Any] = {}
    for tag, key in (("keyRate", "key_rate"), ("Inflation", "cpi_yoy")):
        node = None
        for el in root.iter():
            if el.tag.endswith(tag) or el.tag == tag:
                node = el
                break
        if node is None or node.text is None:
            continue
        out[key] = _num(node.text)
        out[f"{key}_date"] = node.attrib.get("Date") or node.attrib.get("date")
    return out


def fetch_cpi_history_html() -> list[dict[str, Any]]:
    """Таблица «Инфляция и ключевая ставка» на cbr.ru/hd_base/infl/ (запрос ≥24 мес.)."""
    import re
    from html.parser import HTMLParser

    class TableParser(HTMLParser):
        def __init__(self) -> None:
            super().__init__()
            self.rows: list[list[str]] = []
            self._row: list[str] | None = None
            self._cell: str | None = None

        def handle_starttag(self, tag: str, attrs):  # noqa: ANN001
            if tag == "tr":
                self._row = []
            if tag in ("td", "th") and self._row is not None:
                self._cell = ""

        def handle_endtag(self, tag: str) -> None:
            if tag in ("td", "th") and self._cell is not None and self._row is not None:
                self._row.append(re.sub(r"\s+", " ", self._cell).strip())
                self._cell = None
            if tag == "tr" and self._row is not None:
                if self._row:
                    self.rows.append(self._row)
                self._row = None

        def handle_data(self, data: str) -> None:
            if self._cell is not None:
                self._cell += data

    def _parse(raw: str) -> list[dict[str, Any]]:
        p = TableParser()
        p.feed(raw)
        out: list[dict[str, Any]] = []
        for row in p.rows:
            if len(row) < 3 or row[0].lower().startswith("дата"):
                continue
            m = re.match(r"(\d{2})\.(\d{4})", row[0].strip())
            if not m:
                continue
            month = f"{m.group(2)}-{m.group(1)}"
            out.append(
                {
                    "month": month,
                    "key_rate": _num(row[1]),
                    "cpi_yoy": _num(row[2]),
                }
            )
        out.sort(key=lambda r: r["month"])
        return out

    today = date.today()
    # ~30 календарных месяцев назад, чтобы закрыть 24 торговых месяца ИПЦ
    y, m = today.year, today.month - 30
    while m <= 0:
        m += 12
        y -= 1
    from_s = f"01.{m:02d}.{y}"
    to_s = today.strftime("%d.%m.%Y")
    urls = [
        (
            f"{INFL_PAGE}?UniDbQuery.Posted=True"
            f"&UniDbQuery.From={urllib.parse.quote(from_s)}"
            f"&UniDbQuery.To={urllib.parse.quote(to_s)}"
        ),
        INFL_PAGE,
    ]
    best: list[dict[str, Any]] = []
    for url in urls:
        try:
            raw = _curl(url, timeout_s=35).decode("utf-8", errors="ignore")
        except Exception:
            continue
        rows = _parse(raw)
        if len(rows) > len(best):
            best = rows
    return best


def fetch_m2_yoy_xlsx() -> list[dict[str, Any]]:
    """Лист «Годовые темпы прироста» → ряд М2 г/г %."""
    try:
        import openpyxl  # type: ignore
    except ImportError:
        # best-effort install in CI/local
        try:
            subprocess.run(
                ["python3", "-m", "pip", "install", "-q", "openpyxl"],
                check=False,
                timeout=120,
            )
            import openpyxl  # type: ignore
        except Exception as exc:  # noqa: BLE001
            raise RuntimeError(f"openpyxl unavailable: {exc}") from exc

    raw = _curl(M2_XLSX, timeout_s=60)
    tmp = Path(tempfile.mkstemp(prefix="m2_", suffix=".xlsx")[1])
    try:
        tmp.write_bytes(raw)
        wb = openpyxl.load_workbook(tmp, read_only=True, data_only=True)
        if "Годовые темпы прироста" not in wb.sheetnames:
            raise ValueError("sheet missing")
        ws = wb["Годовые темпы прироста"]
        rows = list(ws.iter_rows(values_only=True))
        if not rows:
            return []
        header = rows[0]
        m2_row = None
        for row in rows[1:]:
            label = str(row[0] or "")
            if "М2" in label and "M2X" not in label and "агрегат" in label.lower():
                m2_row = row
                break
        if m2_row is None:
            raise ValueError("M2 row not found")
        out: list[dict[str, Any]] = []
        for d, v in zip(header[1:], m2_row[1:]):
            if d is None or v is None:
                continue
            if hasattr(d, "strftime"):
                month = d.strftime("%Y-%m")
            else:
                month = str(d)[:7]
            val = _num(v)
            if val is None:
                continue
            out.append({"month": month, "m2_yoy": val})
        out.sort(key=lambda r: r["month"])
        return out
    finally:
        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            pass


# ─── MOEX / local series ─────────────────────────────────────────────────────


def _load_index_csv(secid: str) -> list[tuple[str, float]]:
    path = CLEAN / "indices_daily.csv"
    out: list[tuple[str, float]] = []
    if not path.exists():
        return out
    with path.open(encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            if (row.get("index") or "").upper() != secid.upper():
                continue
            px = _num(row.get("close"))
            d = (row.get("date") or "")[:10]
            if px and d:
                out.append((d, px))
    out.sort()
    return out


def _load_candle_csv(ticker: str) -> list[tuple[str, float]]:
    path = CLEAN / "candles_extra_daily.csv"
    out: list[tuple[str, float]] = []
    if not path.exists():
        return out
    with path.open(encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            t = (row.get("ticker") or row.get("secid") or "").upper()
            if t != ticker.upper():
                continue
            px = _num(row.get("close") or row.get("CLOSE"))
            d = (row.get("date") or "")[:10]
            if px and d:
                out.append((d, px))
    out.sort()
    return out


def fetch_iss_index_history(secid: str, *, from_date: str = "2023-01-01") -> list[tuple[str, float]]:
    out: list[tuple[str, float]] = []
    start = 0
    while True:
        q = urllib.parse.urlencode(
            {
                "from": from_date,
                "iss.meta": "off",
                "history.columns": "TRADEDATE,CLOSE",
                "start": start,
            }
        )
        url = (
            "https://iss.moex.com/iss/history/engines/stock/markets/index/securities/"
            f"{secid}.json?{q}"
        )
        try:
            data = json.loads(_curl(url, timeout_s=40))
        except Exception:
            break
        rows = (data.get("history") or {}).get("data") or []
        if not rows:
            break
        for row in rows:
            if len(row) < 2:
                continue
            d, px = str(row[0])[:10], _num(row[1])
            if d and px:
                out.append((d, px))
        if len(rows) < 100:
            break
        start += len(rows)
        if start > 5000:
            break
    out.sort()
    # dedupe keep last
    best: dict[str, float] = {}
    for d, px in out:
        best[d] = px
    return sorted(best.items())


def series_for(secid: str, *, prefer_iss_if_short: int = 60) -> list[tuple[str, float]]:
    local = _load_index_csv(secid)
    if len(local) >= prefer_iss_if_short:
        return local
    try:
        remote = fetch_iss_index_history(secid)
    except Exception:
        remote = []
    if len(remote) > len(local):
        return remote
    return local


def brent_rub_series() -> list[tuple[str, float]]:
    """Brent (MOEX BR) × USD/RUB → рубли за баррель."""
    br = _load_candle_csv("BR")
    if len(br) < 40:
        try:
            # ISS futures history for BR continuous is awkward; keep local + soft-fail
            pass
        except Exception:
            pass
    usd = _load_candle_csv("USDRUBF")
    if len(usd) < 40:
        # fallback CETS via index? use USDRUBF from candles only
        pass
    usd_map = dict(usd)
    out: list[tuple[str, float]] = []
    for d, px in br:
        u = usd_map.get(d)
        if u is None:
            # nearest previous
            prev = [x for x in usd if x[0] <= d]
            u = prev[-1][1] if prev else None
        if u and px:
            out.append((d, px * u))
    return out


def kbd_10y_from_ofz_bonds() -> list[tuple[str, float]]:
    """Прокси КБД 10Y: медиана YTM ОФЗ с остаточным сроком 8.5–11.5 лет."""
    path = CLEAN / "ofz_daily.csv"
    if not path.exists():
        return []
    by_date: dict[str, list[float]] = {}
    with path.open(encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            d = (row.get("date") or "")[:10]
            mat = (row.get("maturity") or "")[:10]
            y = _num(row.get("ytm"))
            if not d or not mat or y is None or y <= 0:
                continue
            try:
                t0 = date.fromisoformat(d)
                t1 = date.fromisoformat(mat)
            except ValueError:
                continue
            years = (t1 - t0).days / 365.25
            if 8.5 <= years <= 11.5:
                by_date.setdefault(d, []).append(y)
    out = [(d, float(statistics.median(vs))) for d, vs in by_date.items() if vs]
    out.sort()
    return out


def kbd_10y_series() -> list[tuple[str, float]]:
    """Кривая ofz_curve_daily (t_10y) + длинный прокси из ofz_daily."""
    curve: dict[str, float] = {}
    path = CLEAN / "ofz_curve_daily.csv"
    if path.exists():
        with path.open(encoding="utf-8", newline="") as fh:
            for row in csv.DictReader(fh):
                d = (row.get("date") or "")[:10]
                v = _num(row.get("t_10y"))
                if d and v is not None:
                    curve[d] = v
    proxy = dict(kbd_10y_from_ofz_bonds())
    # curve имеет приоритет в дни пересечения
    merged = dict(proxy)
    merged.update(curve)
    return sorted(merged.items())


def kbd_10y_latest() -> tuple[float | None, str]:
    series = kbd_10y_series()
    if not series:
        return None, ""
    return series[-1][1], series[-1][0]


def median_pe_market() -> tuple[float | None, int]:
    path = DATA / "fundamentals.csv"
    if not path.exists():
        return None, 0
    pes: list[float] = []
    with path.open(encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            pe = _num(row.get("pe"))
            if pe is None:
                mcap = _num(row.get("mcap_bn_source"))
                ni = _num(row.get("net_income_ltm_bn"))
                if mcap and ni and ni > 0:
                    pe = mcap / ni
            if pe is not None and 1.0 <= pe <= 80.0:
                pes.append(pe)
    if not pes:
        return None, 0
    return round(statistics.median(pes), 2), len(pes)


# ─── Math helpers ────────────────────────────────────────────────────────────


def align_ratio(
    a: list[tuple[str, float]],
    b: list[tuple[str, float]],
) -> list[tuple[str, float]]:
    mb = dict(b)
    out = []
    for d, va in a:
        vb = mb.get(d)
        if vb and vb != 0:
            out.append((d, va / vb))
    return out


def normalize100(series: list[tuple[str, float]]) -> list[tuple[str, float]]:
    if not series:
        return []
    base = series[0][1]
    if not base:
        return []
    return [(d, 100.0 * v / base) for d, v in series]


def sma(series: list[tuple[str, float]], window: int) -> float | None:
    if len(series) < window:
        return None
    vals = [v for _, v in series[-window:]]
    return sum(vals) / window


def sma_series(series: list[tuple[str, float]], window: int) -> list[tuple[str, float]]:
    if len(series) < window:
        return []
    out: list[tuple[str, float]] = []
    vals = [v for _, v in series]
    for i in range(window - 1, len(series)):
        chunk = vals[i - window + 1 : i + 1]
        out.append((series[i][0], sum(chunk) / window))
    return out


def tail_n(series: list[tuple[str, float]], n: int) -> list[tuple[str, float]]:
    if n <= 0:
        return []
    return series[-n:] if len(series) > n else list(series)


def pack_xy(series: list[tuple[str, float]], *, digits: int = 4) -> list[dict[str, Any]]:
    """Компактный ряд для SVG: [{d,v}, …]."""
    out = []
    for d, v in series:
        if v is None:
            continue
        out.append({"d": d, "v": round(float(v), digits)})
    return out


def pct_change(series: list[tuple[str, float]], sessions: int) -> float | None:
    if len(series) <= sessions:
        return None
    a = series[-(sessions + 1)][1]
    b = series[-1][1]
    if not a:
        return None
    return round((b / a - 1.0) * 100.0, 3)


def commodity_basket(
    moexmm: list[tuple[str, float]],
    brent_rub: list[tuple[str, float]],
) -> list[tuple[str, float]]:
    """Равная корзина нормированных к 100 рядов на общих датах."""
    mm = dict(moexmm)
    br = dict(brent_rub)
    dates = sorted(set(mm) & set(br))
    if len(dates) < 30:
        # soft: only MOEXMM
        return normalize100(moexmm[-120:]) if moexmm else []
    raw = [(d, 0.5 * mm[d] + 0.5 * br[d]) for d in dates]
    return normalize100(raw)


def cpi_index_from_yoy(history: list[dict[str, Any]], dates: list[str]) -> list[tuple[str, float]]:
    """Грубая дневная интерполяция ИПЦ-индекса из месячных г/г (база 100)."""
    if not history or not dates:
        return []
    # Build monthly CPI level from yoy: level_t = level_{t-12} * (1+yoy/100)
    # Simpler: use latest yoy as constant daily inflation rate for short windows —
    # for boom-bust we compare commodity vs a slow CPI index grown at latest yoy/252.
    hist = sorted([h for h in history if h.get("cpi_yoy") is not None], key=lambda h: h["month"])
    if not hist:
        return []
    # Approximate cumulative index: start 100, each month multiply by (1+yoy/100)^(1/12) using that month's yoy
    level_by_month: dict[str, float] = {}
    level = 100.0
    for h in hist:
        yoy = float(h["cpi_yoy"])
        # monthly factor consistent with that yoy
        factor = (1.0 + yoy / 100.0) ** (1.0 / 12.0)
        level *= factor
        level_by_month[h["month"]] = level
    out = []
    last = 100.0
    for d in dates:
        m = d[:7]
        if m in level_by_month:
            last = level_by_month[m]
        out.append((d, last))
    return out


# ─── Indicators ──────────────────────────────────────────────────────────────


def indicator_boom_bust(
    basket: list[tuple[str, float]],
    cpi_idx: list[tuple[str, float]],
) -> dict[str, Any]:
    if len(basket) < 55:
        return {
            "id": "boom_bust",
            "title": "Индекс Бум-Спада (по методу Ярдени)",
            "ok": False,
            "tone": "na",
            "value": None,
            "action": "Недостаточно истории сырьевой корзины / ИПЦ.",
            "chart": {"kind": "line_sma", "series": [], "sma50": []},
        }
    cpi_map = dict(cpi_idx)
    real = []
    for d, v in basket:
        c = cpi_map.get(d)
        if c and c > 0:
            real.append((d, 100.0 * v / c))
    if len(real) < 55:
        real = basket
    real_full = real
    real = tail_n(real_full, 250)
    s50_full = sma_series(real, 50)
    chart_real = tail_n(real_full, 1260)
    chart_sma = sma_series(chart_real, 50)
    chg20 = pct_change(real, 20)
    chg60 = pct_change(real, 60)
    last = real[-1][1]
    s50 = sma(real, 50)
    above = s50 is not None and last > s50
    bull = (chg20 is not None and chg20 > 0) and (chg60 is not None and chg60 > 0) and above
    bear = (chg20 is not None and chg20 < 0) and (chg60 is not None and chg60 < 0) and (s50 is not None and last < s50)
    if bull:
        tone, zone = "bull", "bull"
        action = (
            "Промышленный бум: опережающий сигнал роста прибылей экспортёров — "
            "сырьё обгоняет инфляцию и выше SMA50."
        )
    elif bear:
        tone, zone = "bear", "bear"
        action = "Охлаждение спроса: давление на сырьевой сектор — корзина слабее инфляции/SMA50."
    else:
        tone, zone = "neutral", "neutral"
        action = "Смешанный сырьевой фон по методу Ярдени: нет чистого бума или спада."
    return {
        "id": "boom_bust",
        "title": "Индекс Бум-Спада (по методу Ярдени)",
        "ok": True,
        "tone": tone,
        "zone": zone,
        "value": round(last, 2),
        "unit": "индекс",
        "chg_20": chg20,
        "chg_60": chg60,
        "vs_sma50": None if s50 is None else round(last - s50, 2),
        "above_sma50": above,
        "action": action,
        "detail": "Корзина 0.5·MOEXMM + 0.5·Brent₽ / индекс ИПЦ · сигнал по 250 сессиям, график до 5 лет + SMA50.",
        "chart": {
            "kind": "line_sma",
            "label": "Реальное сырьё / ИПЦ",
            "series": pack_xy(chart_real, digits=2),
            "sma50": pack_xy(chart_sma, digits=2),
        },
    }


def ep_kbd_history(
    pe_now: float,
    imoex: list[tuple[str, float]],
    kbd: list[tuple[str, float]],
) -> tuple[list[tuple[str, float]], list[tuple[str, float]], list[tuple[str, float]]]:
    """E/P путь: pe_t ≈ pe_now × IMOEX_now / IMOEX_t; спред к КБД 10Y."""
    if pe_now <= 0 or not imoex or not kbd:
        return [], [], []
    imoex = tail_n(imoex, 1270)
    im_now = imoex[-1][1]
    if not im_now:
        return [], [], []
    kmap = dict(kbd)
    ep_s: list[tuple[str, float]] = []
    kbd_s: list[tuple[str, float]] = []
    spread_s: list[tuple[str, float]] = []
    last_k = None
    for d, px in imoex:
        if d in kmap:
            last_k = kmap[d]
        if last_k is None:
            continue
        pe_t = pe_now * (im_now / px) if px else None
        if not pe_t or pe_t <= 0:
            continue
        ep = 100.0 / pe_t
        ep_s.append((d, ep))
        kbd_s.append((d, last_k))
        spread_s.append((d, ep - last_k))
    return tail_n(ep_s, 1260), tail_n(kbd_s, 1260), tail_n(spread_s, 1260)


def indicator_fed_model(
    pe: float | None,
    kbd10: float | None,
    *,
    imoex: list[tuple[str, float]] | None = None,
    kbd_series: list[tuple[str, float]] | None = None,
) -> dict[str, Any]:
    if pe is None or pe <= 0 or kbd10 is None:
        return {
            "id": "fed_model",
            "title": "Модель ФРС (E/P vs КБД 10Y, по методу Ярдени)",
            "ok": False,
            "tone": "na",
            "value": None,
            "action": "Нет медианы P/E или КБД 10Y.",
            "chart": {"kind": "spread", "spread": [], "zero": 0},
        }
    ep = 100.0 / pe
    spread = ep - kbd10
    if spread > 3.5:
        tone, zone = "bull", "bull"
        action = f"По модели акции относительно дешевле ОФЗ: спред E/P−КБД {spread:+.1f} п.п."
    elif spread >= 0:
        tone, zone = "neutral", "neutral"
        action = f"Паритет: спред E/P−КБД {spread:+.1f} п.п. (0…+3.5)."
    else:
        tone, zone = "bear", "bear"
        action = f"ОФЗ математически выгоднее акций (спред E/P−КБД {spread:+.1f} п.п.)."
    ep_s, kbd_s, spread_s = ep_kbd_history(pe, imoex or [], kbd_series or [])
    return {
        "id": "fed_model",
        "title": "Модель ФРС (E/P vs КБД 10Y, по методу Ярдени)",
        "ok": True,
        "tone": tone,
        "zone": zone,
        "value": round(spread, 2),
        "unit": "п.п.",
        "ep_pct": round(ep, 2),
        "pe_median": pe,
        "kbd_10y": kbd10,
        "action": action,
        "detail": "E/P≈1/P/E по медиане fundamentals, масштабированной IMOEX; vs КБД 10Y.",
        "chart": {
            "kind": "dual_line",
            "ep": pack_xy(ep_s, digits=2),
            "kbd": pack_xy(kbd_s, digits=2),
            "spread": pack_xy(spread_s, digits=2),
            "zero": 0,
            "band_hi": 3.5,
        },
    }


def money_fountain_bars(
    m2_hist: list[dict[str, Any]],
    cpi_hist: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    cpi_map = {h["month"]: h.get("cpi_yoy") for h in cpi_hist if h.get("cpi_yoy") is not None}
    bars: list[dict[str, Any]] = []
    for row in m2_hist:
        m = row.get("month")
        m2 = row.get("m2_yoy")
        cpi = cpi_map.get(m)
        if m is None or m2 is None or cpi is None:
            continue
        excess = float(m2) - float(cpi)
        if excess > 5:
            tone = "bull"
        elif excess >= 0:
            tone = "neutral"
        else:
            tone = "bear"
        bars.append(
            {
                "d": m,
                "v": round(excess, 2),
                "m2": round(float(m2), 2),
                "cpi": round(float(cpi), 2),
                "tone": tone,
            }
        )
    return bars[-24:]


def indicator_money_fountain(
    m2_yoy: float | None,
    cpi_yoy: float | None,
    *,
    m2_hist: list[dict[str, Any]] | None = None,
    cpi_hist: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    if m2_yoy is None or cpi_yoy is None:
        return {
            "id": "money_fountain",
            "title": "Денежный фонтан (М2 − ИПЦ, по методу Ярдени)",
            "ok": False,
            "tone": "na",
            "value": None,
            "action": "Нет М2 г/г или ИПЦ г/г от ЦБ.",
            "chart": {"kind": "bars", "bars": []},
        }
    excess = m2_yoy - cpi_yoy
    if excess > 5:
        tone, zone = "bull", "bull"
        action = (
            f"Денежный фонтан открыт: избыток рублей сверх инфляции ({excess:+.1f} п.п.) "
            "толкает активы вверх."
        )
    elif excess >= 0:
        tone, zone = "neutral", "neutral"
        action = f"Нейтральная ликвидность: Excess Liquidity {excess:+.1f} п.п. (0…+5)."
    else:
        tone, zone = "bear", "bear"
        action = f"Денежный голод: жёсткость ЦБ сжимает ликвидность (Excess {excess:+.1f} п.п.)."
    bars = money_fountain_bars(m2_hist or [], cpi_hist or [])
    return {
        "id": "money_fountain",
        "title": "Денежный фонтан (М2 − ИПЦ, по методу Ярдени)",
        "ok": True,
        "tone": tone,
        "zone": zone,
        "value": round(excess, 2),
        "unit": "п.п.",
        "m2_yoy": m2_yoy,
        "cpi_yoy": cpi_yoy,
        "action": action,
        "detail": "Excess Liquidity = М2 г/г − ИПЦ г/г · 24 месяца.",
        "chart": {"kind": "bars", "bars": bars, "hi": 5.0, "zero": 0.0},
    }


def indicator_breadth(ratio: list[tuple[str, float]]) -> dict[str, Any]:
    if len(ratio) < 55:
        return {
            "id": "breadth",
            "title": "Широта рынка (MCXSM / MOEXBC, по методу Ярдени)",
            "ok": False,
            "tone": "na",
            "value": None,
            "action": "Недостаточно истории MCXSM/MOEXBC.",
            "chart": {"kind": "line_sma", "series": [], "sma50": []},
        }
    ratio_full = ratio
    ratio = tail_n(ratio_full, 250)
    s50_full = sma_series(ratio, 50)
    chart_ratio = tail_n(ratio_full, 1260)
    chart_sma = sma_series(chart_ratio, 50)
    chg20 = pct_change(ratio, 20)
    chg60 = pct_change(ratio, 60)
    last = ratio[-1][1]
    s50 = sma(ratio, 50)
    above = s50 is not None and last > s50
    rising = (chg20 is not None and chg20 > 0) and (chg60 is not None and chg60 > 0)
    falling = (chg20 is not None and chg20 < 0) and (chg60 is not None and chg60 < 0)
    if rising and above:
        tone, zone = "bull", "bull"
        action = "Здоровый широкий рынок: деньги идут во все эшелоны (MCXSM/MOEXBC растёт)."
    elif falling:
        tone, zone = "bear", "bear"
        action = (
            "Узкий рынок: индекс держат 2–3 гиганта, риск коррекции "
            "(второй эшелон отстаёт от голубых фишек)."
        )
    else:
        tone, zone = "neutral", "neutral"
        action = "Широта без явного тренда — рынок не подтверждает ни широкого, ни узкого режима."
    return {
        "id": "breadth",
        "title": "Широта рынка (MCXSM / MOEXBC, по методу Ярдени)",
        "ok": True,
        "tone": tone,
        "zone": zone,
        "value": round(last, 4),
        "unit": "ratio",
        "chg_20": chg20,
        "chg_60": chg60,
        "vs_sma50": None if s50 is None else round(last - s50, 4),
        "above_sma50": above,
        "action": action,
        "detail": "MCXSM/MOEXBC · сигнал по 250 сессиям, график до 5 лет + SMA50.",
        "chart": {
            "kind": "line_sma",
            "label": "MCXSM / MOEXBC",
            "series": pack_xy(chart_ratio, digits=4),
            "sma50": pack_xy(chart_sma, digits=4),
        },
    }


def summary_verdict(indicators: list[dict[str, Any]]) -> dict[str, Any]:
    zones = [i.get("zone") for i in indicators if i.get("ok")]
    bull = sum(1 for z in zones if z == "bull")
    bear = sum(1 for z in zones if z == "bear")
    n = len(zones)
    if n == 0:
        return {
            "bullish": 0,
            "total": 0,
            "title": "Нет данных",
            "text": "Индикаторы Ярдени недоступны (soft-fail).",
            "tone": "na",
        }
    if bull >= 3:
        title, tone, text = (
            f"{bull} из {n} бычьих — конструктивный макро-фон",
            "bull",
            "Режим модели: конструктивный макро-фон — большинство индикаторов по методу Ярдени в бычьей зоне.",
        )
    elif bull == 2:
        title, tone, text = (
            f"{bull} из {n} бычьих — смешанный макро-фон",
            "neutral",
            "Режим модели: смешанный макро-фон — исторически чаще рассматривались только сильные сетапы при ограниченном плече.",
        )
    elif bull <= 1 and bear >= 2:
        title, tone, text = (
            f"{bull} из {n} бычьих — защитный макро-фон",
            "bear",
            "Режим модели: защитный макро-фон — исторически приоритет ОФЗ и жёсткая фильтрация акций",
        )
    else:
        title, tone, text = (
            f"{bull} из {n} бычьих — нейтральный макро-фон",
            "neutral",
            "Режим модели: нейтральный макро-фон — доминирующего сигнала по методу Ярдени нет.",
        )
    return {"bullish": bull, "bearish": bear, "total": n, "title": title, "text": text, "tone": tone}


# ─── Payload ─────────────────────────────────────────────────────────────────


def build_yardeni_payload() -> dict[str, Any]:
    as_of = datetime.now(timezone.utc).astimezone().strftime("%Y-%m-%d %H:%M %Z")
    errors: list[str] = []
    sources: dict[str, str] = {}

    main: dict[str, Any] = {}
    try:
        main = fetch_main_info()
        sources["cbr_maininfo"] = "MainInfoXML"
    except Exception as exc:  # noqa: BLE001
        errors.append(f"MainInfoXML: {exc}")

    cpi_hist: list[dict[str, Any]] = []
    try:
        cpi_hist = fetch_cpi_history_html()
        sources["cbr_infl"] = INFL_PAGE
    except Exception as exc:  # noqa: BLE001
        errors.append(f"infl_html: {exc}")

    m2_hist: list[dict[str, Any]] = []
    try:
        m2_hist = fetch_m2_yoy_xlsx()
        sources["cbr_m2"] = M2_XLSX
    except Exception as exc:  # noqa: BLE001
        errors.append(f"m2_xlsx: {exc}")

    cpi_yoy = main.get("cpi_yoy")
    if cpi_yoy is None and cpi_hist:
        cpi_yoy = cpi_hist[-1].get("cpi_yoy")
    key_rate = main.get("key_rate")
    m2_yoy = m2_hist[-1]["m2_yoy"] if m2_hist else None

    moexmm = series_for("MOEXMM")
    mcxsm = series_for("MCXSM")
    moexbc = series_for("MOEXBC")
    imoex = series_for("IMOEX")
    br_rub = brent_rub_series()
    sources["moex"] = "indices_daily / candles_extra / ISS soft-fill"

    kbd_series = kbd_10y_series()
    kbd10, kbd_asof = kbd_10y_latest()
    pe, pe_n = median_pe_market()
    sources["kbd"] = f"ofz_curve_daily:{kbd_asof}"
    sources["pe"] = f"fundamentals.csv n={pe_n}"

    basket = commodity_basket(moexmm, br_rub)
    dates = [d for d, _ in basket]
    cpi_idx = cpi_index_from_yoy(cpi_hist or [{"month": "2026-11", "cpi_yoy": cpi_yoy}], dates)
    ratio = align_ratio(mcxsm, moexbc)

    indicators = [
        indicator_boom_bust(basket, cpi_idx),
        indicator_fed_model(pe, kbd10, imoex=imoex, kbd_series=kbd_series),
        indicator_money_fountain(m2_yoy, cpi_yoy, m2_hist=m2_hist, cpi_hist=cpi_hist),
        indicator_breadth(ratio),
    ]
    verdict = summary_verdict(indicators)
    ok = any(i.get("ok") for i in indicators)

    return {
        "ok": ok,
        "as_of": as_of,
        "inputs": {
            "key_rate": key_rate,
            "key_rate_date": main.get("key_rate_date"),
            "cpi_yoy": cpi_yoy,
            "cpi_date": main.get("cpi_yoy_date"),
            "m2_yoy": m2_yoy,
            "m2_month": m2_hist[-1]["month"] if m2_hist else None,
            "kbd_10y": kbd10,
            "kbd_asof": kbd_asof,
            "pe_median": pe,
            "pe_n": pe_n,
            "moexmm_n": len(moexmm),
            "mcxsm_n": len(mcxsm),
            "moexbc_n": len(moexbc),
            "imoex_n": len(imoex),
            "brent_rub_n": len(br_rub),
            "kbd_n": len(kbd_series),
            "m2_hist_n": len(m2_hist),
            "cpi_hist_n": len(cpi_hist),
        },
        "history": {
            "m2": m2_hist[-24:] if m2_hist else [],
            "cpi": cpi_hist[-24:] if cpi_hist else [],
        },
        "indicators": indicators,
        "verdict": verdict,
        "sources": sources,
        "errors": errors,
        "disclaimer": "Материал не является индивидуальной инвестиционной рекомендацией (не ИИР).",
        "note": (
            "Адаптация Yardeni Research под РФ: Boom-Bust (MOEXMM+Brent₽ vs ИПЦ), "
            "Fed Model (E/P vs КБД 10Y), Excess Liquidity (М2−ИПЦ), Breadth (MCXSM/MOEXBC). "
            "Сигнал считается по ~250 сессиям, график можно открыть на 6м, 1г или всей доступной истории."
        ),
    }


def build_yardeni_payload_soft() -> dict[str, Any]:
    try:
        payload = build_yardeni_payload()
    except Exception as exc:  # noqa: BLE001
        cached = load_cache()
        if cached and cached.get("ok"):
            cached = dict(cached)
            cached["stale"] = True
            cached["note"] = f"soft-fail ({exc}); показан кэш {cached.get('as_of') or ''}"
            return cached
        return {
            "ok": False,
            "as_of": datetime.now(timezone.utc).astimezone().strftime("%Y-%m-%d %H:%M %Z"),
            "indicators": [],
            "verdict": {
                "bullish": 0,
                "total": 0,
                "title": "Нет данных",
                "text": str(exc),
                "tone": "na",
            },
            "errors": [str(exc)],
            "note": f"soft-fail: {exc}",
        }
    if not payload.get("ok"):
        cached = load_cache()
        if cached and cached.get("ok") and not any(i.get("ok") for i in payload.get("indicators") or []):
            cached = dict(cached)
            cached["stale"] = True
            cached["note"] = "частичный soft-fail; показан предыдущий кэш"
            return cached
    return payload


def main() -> None:
    payload = build_yardeni_payload_soft()
    path = write_cache(payload)
    v = payload.get("verdict") or {}
    print(
        "ok",
        payload.get("ok"),
        "as_of",
        payload.get("as_of"),
        "bull",
        f"{v.get('bullish')}/{v.get('total')}",
        "→",
        path,
    )
    for ind in payload.get("indicators") or []:
        print(
            ind.get("id"),
            "ok=",
            ind.get("ok"),
            "val=",
            ind.get("value"),
            "zone=",
            ind.get("zone"),
            "→",
            (ind.get("action") or "")[:80],
        )
    if payload.get("errors"):
        print("errors:", "; ".join(payload["errors"][:5]))


if __name__ == "__main__":
    main()
