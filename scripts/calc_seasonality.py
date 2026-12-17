"""Сезонность в стиле StockCharts: 12 месяцев · mean/median · Win Rate %.

По дневным Close: месячная доходность = последний Close месяца /
последний Close предыдущего месяца − 1.

Окна: вся история и последние 5 полных лет. Soft-fail для коротких рядов
(минимум MIN_YEARS лет с данными хотя бы по одному месяцу).
"""
from __future__ import annotations

import csv
import json
import math
import statistics
from collections import defaultdict
from datetime import date
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
CLEAN = ROOT / "data" / "clean"
DERIVED = ROOT / "data" / "derived"

MONTH_RU = (
    "Янв",
    "Фев",
    "Мар",
    "Апр",
    "Май",
    "Июн",
    "Июл",
    "Авг",
    "Сен",
    "Окт",
    "Ноя",
    "Дек",
)

SECTORS = (
    ("IMOEX", "IMOEX", "Индекс Мосбиржи"),
    ("MOEXOG", "Нефтегаз", "Нефтегаз"),
    ("MOEXFN", "Финансы", "Финансы"),
    ("MOEXMM", "Металлы", "Металлы и добыча"),
    ("MOEXCN", "Потреб", "Потребительский"),
    ("MOEXTL", "Телеком", "Телеком"),
    ("MOEXCH", "Химия", "Химия"),
    ("MOEXEU", "Энерго", "Электроэнергетика"),
    ("MOEXTN", "Транспорт", "Транспорт"),
    ("MOEXIT", "IT", "IT"),
)

# Терминал — тот же список, что EQUITY_UNIVERSE в build_dashboard (дублируем, чтобы модуль был автономен).
EQUITY_UNIVERSE = (
    "SBER",
    "SBERP",
    "GAZP",
    "LKOH",
    "ROSN",
    "NVTK",
    "GMKN",
    "PLZL",
    "YDEX",
    "T",
    "TATN",
    "TATNP",
    "SURG",
    "SNGSP",
    "CHMF",
    "NLMK",
    "MAGN",
    "ALRS",
    "MOEX",
    "VTBR",
    "OZON",
    "HEAD",
    "RUAL",
    "MTSS",
    "RTKM",
    "RTKMP",
    "IRAO",
    "HYDR",
    "FEES",
    "RASP",
    "MTLR",
    "AFLT",
    "PIKK",
    "SMLT",
    "LSRG",
    "PHOR",
    "AKRN",
    "FLOT",
    "NMTP",
    "TRNFP",
    "BANEP",
    "BANE",
    "SIBN",
    "POSI",
    "ASTR",
    "DIAS",
    "SOFL",
    "VKCO",
    "MVID",
    "LENT",
    "FIVE",
    "MGNT",
    "BELU",
    "ENPG",
    "UPRO",
    "OGKB",
    "TGKA",
    "MSNG",
)

TICKER_ALIASES = {
    "FIVE": ("FIVE", "X5"),
    "SURG": ("SURG", "SNGS"),
    "YDEX": ("YDEX", "YNDX"),
}

MIN_YEARS = 3
WINDOW_5Y = 5
WIN_FAVORITE = 65.0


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


def _parse_date(raw: str) -> date | None:
    text = str(raw or "").strip()[:10]
    if len(text) < 10:
        return None
    try:
        return date.fromisoformat(text)
    except ValueError:
        return None


def load_equity_closes(tickers: tuple[str, ...] | list[str]) -> dict[str, dict[date, float]]:
    """date → close по тикеру; учитывает aliases (FIVE/X5, YDEX/YNDX)."""
    wanted: dict[str, str] = {}
    for t in tickers:
        for alias in TICKER_ALIASES.get(t, (t,)):
            wanted[alias] = t
    out: dict[str, dict[date, float]] = {t: {} for t in tickers}
    path = CLEAN / "prices_daily.csv"
    if not path.exists():
        return out
    with path.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            canon = wanted.get(str(row.get("ticker") or "").upper())
            if not canon:
                continue
            d = _parse_date(row.get("date") or "")
            close = _num(row.get("close_adj") if row.get("close_adj") not in (None, "") else row.get("close"))
            if d is None or close is None or close <= 0:
                continue
            # Prefer later alias overwrite only if empty or same day refresh
            out[canon][d] = close
    return out


def load_index_closes(codes: tuple[str, ...] | list[str]) -> dict[str, dict[date, float]]:
    wanted = {c.upper() for c in codes}
    out: dict[str, dict[date, float]] = {c: {} for c in codes}
    path = CLEAN / "indices_daily.csv"
    if not path.exists():
        return out
    with path.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            code = str(row.get("index") or row.get("secid") or "").upper()
            if code not in wanted:
                continue
            d = _parse_date(row.get("date") or "")
            close = _num(row.get("close"))
            if d is None or close is None or close <= 0:
                continue
            # map back to requested casing
            for req in codes:
                if req.upper() == code:
                    out[req][d] = close
                    break
    return out


def month_end_closes(series: dict[date, float]) -> dict[tuple[int, int], float]:
    """Последний Close каждого календарного месяца."""
    buckets: dict[tuple[int, int], tuple[date, float]] = {}
    for d, close in series.items():
        key = (d.year, d.month)
        prev = buckets.get(key)
        if prev is None or d > prev[0]:
            buckets[key] = (d, close)
    return {k: v[1] for k, v in buckets.items()}


def monthly_returns(month_closes: dict[tuple[int, int], float]) -> dict[tuple[int, int], float]:
    """Доходность месяца (y, m) относительно конца предыдущего месяца."""
    keys = sorted(month_closes)
    out: dict[tuple[int, int], float] = {}
    for i, key in enumerate(keys):
        if i == 0:
            continue
        y, m = key
        prev_key = keys[i - 1]
        # require contiguous-ish: previous calendar month
        py, pm = prev_key
        if (y - py) * 12 + (m - pm) != 1:
            # still allow if only one month gap? StockCharts uses consecutive months.
            continue
        a = month_closes[prev_key]
        b = month_closes[key]
        if a is None or b is None or a <= 0:
            continue
        out[key] = (b / a - 1.0) * 100.0
    return out


def _stats_for_month(returns: list[float]) -> dict[str, float | int | None]:
    if not returns:
        return {"mean": None, "median": None, "win": None, "n": 0}
    wins = sum(1 for r in returns if r > 0)
    return {
        "mean": round(statistics.fmean(returns), 3),
        "median": round(statistics.median(returns), 3),
        "win": round(100.0 * wins / len(returns), 1),
        "n": len(returns),
    }


def window_stats(
    returns_by_ym: dict[tuple[int, int], float],
    *,
    max_years: int | None,
    as_of: date,
) -> dict[str, Any]:
    """Агрегат по 12 месяцам; max_years=None → вся история."""
    by_month: dict[int, list[float]] = {m: [] for m in range(1, 13)}
    years_seen: set[int] = set()
    cutoff_year = None
    if max_years is not None:
        cutoff_year = as_of.year - max_years
    for (y, m), ret in returns_by_ym.items():
        if cutoff_year is not None and y <= cutoff_year:
            # keep only years strictly after cutoff (last max_years calendar years)
            continue
        if max_years is not None and y > as_of.year:
            continue
        # for current year, only completed months before as_of.month? include through as_of month if finished
        if y == as_of.year and m > as_of.month:
            continue
        by_month[m].append(ret)
        years_seen.add(y)

    mean = []
    median = []
    win = []
    n = []
    for m in range(1, 13):
        st = _stats_for_month(by_month[m])
        mean.append(st["mean"])
        median.append(st["median"])
        win.append(st["win"])
        n.append(st["n"])
    return {
        "mean": mean,
        "median": median,
        "win": win,
        "n": n,
        "years": len(years_seen),
    }


def build_series(
    code: str,
    title: str,
    kind: str,
    closes: dict[date, float],
    *,
    as_of: date,
) -> dict[str, Any] | None:
    if len(closes) < 40:
        return None
    month_closes = month_end_closes(closes)
    rets = monthly_returns(month_closes)
    if len(rets) < MIN_YEARS:
        # soft: still emit if at least one full year of months
        if len(rets) < 6:
            return None
    all_w = window_stats(rets, max_years=None, as_of=as_of)
    y5_w = window_stats(rets, max_years=WINDOW_5Y, as_of=as_of)
    years_span = all_w["years"]
    thin = years_span < MIN_YEARS

    def tip(window: dict[str, Any], month_1based: int) -> dict[str, Any]:
        i = month_1based - 1
        return {
            "month": month_1based,
            "label": MONTH_RU[i],
            "mean": (window["mean"] or [None] * 12)[i],
            "median": (window["median"] or [None] * 12)[i],
            "win": (window["win"] or [None] * 12)[i],
            "n": (window["n"] or [0] * 12)[i],
        }

    curr_m = as_of.month
    next_m = 1 if curr_m == 12 else curr_m + 1
    return {
        "id": code,
        "title": title,
        "kind": kind,
        "thin": thin,
        "years_all": years_span,
        "years_5": y5_w["years"],
        "first": min(closes).isoformat() if closes else None,
        "last": max(closes).isoformat() if closes else None,
        "windows": {"all": all_w, "y5": y5_w},
        "curr": tip(all_w, curr_m),
        "next": tip(all_w, next_m),
        "curr_y5": tip(y5_w, curr_m),
        "next_y5": tip(y5_w, next_m),
    }


def build_seasonality_payload() -> dict[str, Any]:
    sector_codes = [c for c, _short, _title in SECTORS]
    equity_closes = load_equity_closes(EQUITY_UNIVERSE)
    index_closes = load_index_closes(sector_codes)

    # as_of = max date across series
    as_of = date(1970, 1, 1)
    for series in list(equity_closes.values()) + list(index_closes.values()):
        if series:
            as_of = max(as_of, max(series))
    if as_of.year < 2000:
        return {
            "ok": False,
            "as_of": "",
            "note": "Нет дневных Close для сезонности",
            "months": list(MONTH_RU),
            "items": {},
            "sectors": [],
            "equities": [],
            "favorites_next": [],
        }

    items: dict[str, Any] = {}
    sectors_out: list[str] = []
    for code, short, title in SECTORS:
        series = build_series(code, f"{short} · {title}", "sector" if code != "IMOEX" else "index", index_closes.get(code) or {}, as_of=as_of)
        if series:
            items[code] = series
            sectors_out.append(code)

    equities_out: list[str] = []
    for code in EQUITY_UNIVERSE:
        series = build_series(code, code, "equity", equity_closes.get(code) or {}, as_of=as_of)
        if series:
            items[code] = series
            equities_out.append(code)

    curr_m = as_of.month
    next_m = 1 if curr_m == 12 else curr_m + 1

    def favorites(month_1based: int, *, window_key: str = "all") -> list[dict[str, Any]]:
        tip_key = "next" if month_1based == next_m else "curr"
        if window_key == "y5":
            tip_key = tip_key + "_y5"
        rows = []
        for code, item in items.items():
            tip = item.get(tip_key) or {}
            win = tip.get("win")
            n = tip.get("n") or 0
            if win is None or win < WIN_FAVORITE:
                continue
            if n < MIN_YEARS:
                continue
            rows.append(
                {
                    "id": code,
                    "title": item.get("title") or code,
                    "kind": item.get("kind"),
                    "win": win,
                    "mean": tip.get("mean"),
                    "median": tip.get("median"),
                    "n": n,
                    "month": month_1based,
                    "label": MONTH_RU[month_1based - 1],
                }
            )
        rows.sort(key=lambda r: (-float(r["win"]), -float(r["mean"] or 0)))
        return rows

    fav_next = favorites(next_m)
    fav_curr = favorites(curr_m)

    # compact summary for PS table: curr/next win from all-history
    screener: dict[str, dict[str, Any]] = {}
    for code in equities_out:
        item = items[code]
        screener[code] = {
            "curr_win": (item.get("curr") or {}).get("win"),
            "next_win": (item.get("next") or {}).get("win"),
            "curr_mean": (item.get("curr") or {}).get("mean"),
            "next_mean": (item.get("next") or {}).get("mean"),
            "years": item.get("years_all"),
            "thin": item.get("thin"),
        }

    return {
        "ok": True,
        "as_of": as_of.isoformat(),
        "months": list(MONTH_RU),
        "current_month": curr_m,
        "next_month": next_m,
        "current_label": MONTH_RU[curr_m - 1],
        "next_label": MONTH_RU[next_m - 1],
        "win_favorite": WIN_FAVORITE,
        "min_years": MIN_YEARS,
        "sectors": sectors_out,
        "equities": equities_out,
        "items": items,
        "screener": screener,
        "favorites_next": fav_next[:40],
        "favorites_curr": fav_curr[:40],
        "sector_meta": [{"id": c, "short": s, "title": t} for c, s, t in SECTORS],
        "note": (
            "Месячная доходность по последним Close; Win Rate = доля лет с доходом > 0. "
            "Не ИИР."
        ),
        "disclaimer": "Материал не является индивидуальной инвестиционной рекомендацией (не ИИР).",
    }


def write_seasonality_json(payload: dict[str, Any] | None = None) -> Path:
    DERIVED.mkdir(parents=True, exist_ok=True)
    path = DERIVED / "seasonality.json"
    data = payload if payload is not None else build_seasonality_payload()
    # slim: drop nothing critical; file is fine ~200KB
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


if __name__ == "__main__":
    p = build_seasonality_payload()
    out = write_seasonality_json(p)
    print("as_of", p.get("as_of"), "sectors", len(p.get("sectors") or []), "equities", len(p.get("equities") or []), "→", out)
    print("favorites_next", len(p.get("favorites_next") or []))
    for row in (p.get("favorites_next") or [])[:8]:
        print(" ", row["id"], row["win"], row["mean"])
