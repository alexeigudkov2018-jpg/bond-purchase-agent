"""Сборка DATA.fundamentals: скоринг 0–100, секторные медианы, история из quarterly."""
from __future__ import annotations

import csv
import math
import statistics
from collections import defaultdict
from datetime import date
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
QUARTERLY = ROOT / "data" / "clean" / "fundamentals_quarterly.csv"

FUND_CONFIG: dict[str, Any] = {
    "weights": {
        "quality": 0.25,
        "debt": 0.20,
        "value": 0.25,
        "growth": 0.15,
        "cash": 0.15,
    },
    "grade_a": 75,
    "grade_b": 60,
    "grade_c": 45,
    "missing_block_neutral_score": 45,
    "grade_a_min_blocks_filled": 4,
    "coverage_blend": 0.45,
    "bank_sector": "MOEXFN",
    "bank_tickers": [
        "SBER",
        "SBERP",
        "VTBR",
        "MOEX",
        "T",
        "CBOM",
        "BSPB",
        "SVCB",
        "DOMRF",
    ],
    "wacc_risk_premium_default": 5.5,
    "method_note": (
        "Скоринг LTM Smart-Lab + капитализация терминала. Банки (MOEXFN): P/B и ROE вместо ND/EBITDA. "
        "Пустой блок → нейтральные 45 баллов (вес сохраняется); итог × полнота данных. "
        "Грейд A: балл ≥75 и ≥4 блоков с фактическими метриками."
    ),
}

# Доп. сопоставление тикеров вне RRG → сектор MOEX (сбыт, IT, телеком и т.д.)
FUND_SECTOR_OVERRIDES: dict[str, str] = {
    "ASSB": "MOEXEU",
    "KRSB": "MOEXEU",
    "LPSB": "MOEXEU",
    "MRKC": "MOEXEU",
    "MRKP": "MOEXEU",
    "MRKU": "MOEXEU",
    "MRKV": "MOEXEU",
    "MRKY": "MOEXEU",
    "MRSB": "MOEXEU",
    "MSRS": "MOEXEU",
    "MSNG": "MOEXEU",
    "OGKB": "MOEXEU",
    "RTSB": "MOEXEU",
    "TGKA": "MOEXEU",
    "TGKB": "MOEXEU",
    "TGKJ": "MOEXEU",
    "LSNG": "MOEXEU",
    "LSNGP": "MOEXEU",
    "DVEC": "MOEXEU",
    "ELFV": "MOEXEU",
    "ENPG": "MOEXEU",
    "FEES": "MOEXEU",
    "HYDR": "MOEXEU",
    "IRAO": "MOEXEU",
    "UPRO": "MOEXEU",
    "BAZA": "MOEXIT",
    "DATA": "MOEXIT",
    "SOFL": "MOEXIT",
    "YDEX": "MOEXIT",
    "HEAD": "MOEXIT",
    "OZON": "MOEXIT",
    "POSI": "MOEXIT",
    "ASTR": "MOEXIT",
    "DIAS": "MOEXIT",
    "HHRD": "MOEXCN",
    "CNTL": "MOEXCN",
    "CNTLP": "MOEXCN",
    "MGNT": "MOEXCN",
    "LENT": "MOEXCN",
    "FIXP": "MOEXCN",
    "RTKM": "MOEXTL",
    "RTKMP": "MOEXTL",
    "AFLT": "MOEXTN",
    "FLOT": "MOEXTN",
    "NMTP": "MOEXTN",
    "GLTR": "MOEXMM",
    "RUAL": "MOEXMM",
    "TRMK": "MOEXMM",
    "SELG": "MOEXMM",
    "UGLD": "MOEXMM",
    "VSMO": "MOEXMM",
    "PHOR": "MOEXCH",
    "AKRN": "MOEXCH",
    "KZOS": "MOEXCH",
    "NKNC": "MOEXCH",
    "NKNCP": "MOEXCH",
    "ETLN": "MOEXIT",
    "SFTL": "MOEXCN",
}

SECTOR_LABELS: dict[str, str] = {
    "MOEXOG": "Нефтегаз",
    "MOEXMM": "Металлы",
    "MOEXCH": "Химия",
    "MOEXEU": "Электроэнергетика",
    "MOEXIT": "IT / Технологии",
    "MOEXTL": "Телекоммуникации",
    "MOEXRE": "Недвижимость",
    "MOEXFN": "Финансы",
    "MOEXTN": "Транспорт",
    "MOEXCN": "Потребительский",
}


def _num(v: Any) -> float | None:
    if v is None or v == "":
        return None
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    if not (x == x):  # NaN
        return None
    return x


def _clamp(x: float, lo: float = 0.0, hi: float = 100.0) -> float:
    return max(lo, min(hi, x))


def _pct_score_higher(value: float | None, lo: float, hi: float) -> float | None:
    if value is None:
        return None
    if hi <= lo:
        return 50.0
    return _clamp((value - lo) / (hi - lo) * 100.0)


def _pct_score_lower(value: float | None, lo: float, hi: float) -> float | None:
    if value is None:
        return None
    if hi <= lo:
        return 50.0
    return _clamp((hi - value) / (hi - lo) * 100.0)


def _weighted_block(scores: dict[str, float | None], weights: dict[str, float]) -> tuple[float | None, list[str]]:
    missing: list[str] = []
    num = 0.0
    den = 0.0
    for key, w in weights.items():
        s = scores.get(key)
        if s is None:
            missing.append(key)
            continue
        num += s * w
        den += w
    if den <= 0:
        return None, missing
    return num / den, missing


def _grade_from_score(score: float | None, *, blocks_filled: int = 5) -> str:
    if score is None:
        return "—"
    cfg = FUND_CONFIG
    min_a = int(cfg.get("grade_a_min_blocks_filled") or 4)
    if score >= cfg["grade_a"] and blocks_filled >= min_a:
        return "A"
    if score >= cfg["grade_a"] and blocks_filled < min_a:
        return "B"
    if score >= cfg["grade_b"]:
        return "B"
    if score >= cfg["grade_c"]:
        return "C"
    return "D"


def _market_percentile_score(
    value: float | None,
    universe: list[float],
    *,
    higher_better: bool = True,
) -> float | None:
    """Перцентиль по рынку РФ + мягкая сигмоида (редкие 100)."""
    if value is None:
        return None
    clean = sorted(v for v in universe if v is not None and math.isfinite(v))
    if len(clean) < 2:
        return None
    below = sum(1 for v in clean if v < value)
    pct = (below + 0.5) / len(clean)
    if not higher_better:
        pct = 1.0 - pct
    if len(clean) < 8:
        return _clamp(50.0 + 70.0 * (pct - 0.5), 15.0, 85.0)
    z = (pct - 0.5) * 3.2
    return _clamp(50.0 + 38.0 * math.tanh(z), 12.0, 88.0)


def _resolve_sector(ticker: str, ticker_sector: dict[str, str]) -> str:
    t = ticker.upper()
    if t in FUND_SECTOR_OVERRIDES:
        return FUND_SECTOR_OVERRIDES[t]
    sec = ticker_sector.get(t) or ticker_sector.get(t.replace("P", ""))
    if sec:
        return sec
    if t.endswith("SB") or t in {"MSRS", "OGKB"}:
        return "MOEXEU"
    return "OTHER"


def _tier(ticker: str) -> str:
    t1 = {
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
        "MGNT",
        "MTSS",
        "FIVE",
        "IRAO",
        "OZON",
        "PHOR",
        "RUAL",
        "HEAD",
    }
    if ticker in t1:
        return "1"
    return "2"


def _load_quarterly() -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = defaultdict(list)
    if not QUARTERLY.exists():
        return out
    with QUARTERLY.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            ticker = str(row.get("ticker") or "").upper()
            if not ticker:
                continue
            period = str(row.get("period_end") or "")[:10]
            item = {
                "period_end": period,
                "ltm": str(row.get("ltm") or "").lower(),
                "revenue_bn": _num(row.get("revenue")) and (_num(row.get("revenue")) / 1e9),
                "ebitda_bn": _num(row.get("ebitda")) and (_num(row.get("ebitda")) / 1e9),
                "net_income_bn": _num(row.get("net_income")) and (_num(row.get("net_income")) / 1e9),
                "net_debt_bn": _num(row.get("net_debt")) and (_num(row.get("net_debt")) / 1e9),
                "equity_bn": _num(row.get("equity")) and (_num(row.get("equity")) / 1e9),
                "shares_out": _num(row.get("shares_out")),
            }
            if period:
                out[ticker].append(item)
    for ticker in out:
        out[ticker].sort(key=lambda r: r["period_end"])
    return out


def _annual_history(rows: list[dict]) -> list[dict]:
    by_year: dict[int, dict] = {}
    for row in rows:
        pe = row.get("period_end") or ""
        if len(pe) < 4:
            continue
        year = int(pe[:4])
        kind = row.get("ltm") == "annual" or pe.endswith("-12-31")
        prev = by_year.get(year)
        cand = {**row, "year": year}
        if prev is None or (kind and prev.get("ltm") != "annual") or pe > prev.get("period_end", ""):
            by_year[year] = cand
    return [by_year[y] for y in sorted(by_year)]


def _growth_pct(cur: float | None, prev: float | None) -> float | None:
    if cur is None or prev is None or prev == 0:
        return None
    return (cur / prev - 1.0) * 100.0


def _sector_percentiles(values: list[float | None]) -> tuple[float, float]:
    clean = [v for v in values if v is not None]
    if len(clean) < 2:
        med = clean[0] if clean else 1.0
        return med * 0.7, med * 1.3
    clean.sort()
    q1 = clean[len(clean) // 4]
    q3 = clean[(3 * len(clean)) // 4]
    if q1 == q3:
        q3 = q1 * 1.2 or 1.0
        q1 = q1 * 0.8
    return q1, q3


def build_fundamentals_pack(
    *,
    stock_fund: dict,
    stock_div: dict,
    ps_rows: list[dict],
    ticker_sector: dict[str, str],
    candle_tickers: list[str],
    ofz10_pct: float | None,
) -> dict:
    items_src = (stock_fund or {}).get("items") or {}
    div_items = (stock_div or {}).get("items") or {}
    ps_by_ticker: dict[str, dict] = {}
    for row in ps_rows or []:
        t = str(row.get("ticker") or "").upper()
        if t:
            ps_by_ticker[t] = row

    quarterly = _load_quarterly()
    universe = sorted(
        {
            str(t).upper()
            for t in candle_tickers
            if str(t).upper() not in ("IMOEX", "RGBITR10Y")
        }
        | set(items_src)
        | set(ps_by_ticker)
    )

    metrics_rows: list[dict] = []
    for ticker in universe:
        fund = items_src.get(ticker) or {}
        ps = ps_by_ticker.get(ticker) or {}
        name = str(fund.get("name") or ps.get("issuer") or ticker)
        sector = _resolve_sector(ticker, ticker_sector)
        sector_label = SECTOR_LABELS.get(sector, sector)
        mcap = _num(fund.get("mcap_bn"))
        mcap_bn_source = _num(fund.get("mcap_bn_source"))
        flow_attribution = 1.0
        if mcap and mcap_bn_source and mcap_bn_source > mcap * 1.08:
            flow_attribution = mcap / mcap_bn_source
        pe = _num(fund.get("pe"))
        ev_ebitda = _num(fund.get("ev_ebitda"))
        nd_ebitda = _num(fund.get("nd_ebitda"))
        roe = _num(fund.get("roe_pct"))
        sales_bn = _num(ps.get("sales_bn"))
        ps_ratio = _num(ps.get("ps"))
        ni = _num(fund.get("net_income_ltm_bn"))
        ebitda = _num(fund.get("ebitda_ltm_bn"))
        net_debt = _num(fund.get("net_debt_bn"))
        pe_med_ratio = _num(fund.get("pe_median_ratio"))

        hist = _annual_history(quarterly.get(ticker, []))
        last_hist = hist[-1] if hist else None
        equity_bn = last_hist.get("equity_bn") if last_hist else None
        pb = (mcap / equity_bn) if mcap and equity_bn and equity_bn > 0 else None
        if pb is None:
            pb = _num(fund.get("pb"))
        roa = (ni / equity_bn * 100.0) if ni is not None and equity_bn and equity_bn > 0 else None
        ebitda_margin = (ebitda / sales_bn * 100.0) if ebitda and sales_bn and sales_bn > 0 else None
        net_margin = (ni / sales_bn * 100.0) if ni is not None and sales_bn and sales_bn > 0 else None

        div = div_items.get(ticker) or {}
        div_yield = _num(div.get("div_yield_pct"))
        rev_g = None
        ebitda_g = None
        ni_g = None
        if len(hist) >= 2:
            prev_y, cur_y = hist[-2], hist[-1]
            rev_g = _growth_pct(cur_y.get("revenue_bn"), prev_y.get("revenue_bn"))
            ebitda_g = _growth_pct(cur_y.get("ebitda_bn"), prev_y.get("ebitda_bn"))
            ni_g = _growth_pct(cur_y.get("net_income_bn"), prev_y.get("net_income_bn"))

        fcf_proxy_bn = None
        if ebitda is not None:
            fcf_proxy_bn = ebitda * 0.65 - (sales_bn or 0) * 0.08
        fcf_yield = (fcf_proxy_bn / mcap * 100.0) if fcf_proxy_bn is not None and mcap and mcap > 0 else None
        payout = None
        dps = _num(div.get("forecast_dps_rub"))
        shares_out = _num(last_hist.get("shares_out")) if last_hist else None
        price_hint = (mcap * 1e9 / shares_out) if mcap and shares_out and shares_out > 0 else None
        if dps and price_hint and price_hint > 0 and ni and mcap:
            shares = mcap * 1e9 / price_hint
            total_div = dps * shares / 1e9
            payout = (total_div / ni * 100.0) if ni > 0 else None

        value_pe_hist = None
        if pe is not None and pe_med_ratio and pe_med_ratio > 0:
            hist_pe = pe * pe_med_ratio
            value_pe_hist = _pct_score_lower(pe, hist_pe * 0.85, hist_pe * 1.15)

        metrics_rows.append(
            {
                "ticker": ticker,
                "name": name,
                "sector": sector,
                "sector_label": sector_label,
                "tier": _tier(ticker),
                "pe": pe,
                "ev_ebitda": ev_ebitda,
                "ps": ps_ratio,
                "pb": pb,
                "nd_ebitda": nd_ebitda,
                "roe": roe,
                "roa": roa,
                "ebitda_margin": ebitda_margin,
                "net_margin": net_margin,
                "rev_growth_pct": rev_g,
                "ebitda_growth_pct": ebitda_g,
                "ni_growth_pct": ni_g,
                "fcf_yield": fcf_yield,
                "div_yield": div_yield,
                "payout_ratio": payout,
                "value_pe_hist": value_pe_hist,
                "mcap_bn": mcap,
                "mcap_bn_source": mcap_bn_source,
                "flow_attribution": flow_attribution,
                "net_debt_bn": net_debt,
                "ni_bn": ni,
                "ebitda_bn": ebitda,
                "sales_bn": sales_bn,
                "fcf_proxy_bn": fcf_proxy_bn,
                "pe_median_ratio": pe_med_ratio,
                "pe_hist_n": fund.get("pe_hist_n"),
                "history_annual": hist[-8:],
                "shares_out": shares_out,
                "report_period": fund.get("report_period"),
            }
        )

    by_sector: dict[str, list[dict]] = defaultdict(list)
    for row in metrics_rows:
        by_sector[row["sector"]].append(row)

    sector_stats: dict[str, dict] = {}
    metric_keys = ("pe", "ev_ebitda", "ps", "pb", "nd_ebitda", "roe", "fcf_yield", "div_yield")
    for sec, rows in by_sector.items():
        block: dict[str, dict] = {}
        for key in metric_keys:
            vals = [_num(r.get(key)) for r in rows]
            clean = [v for v in vals if v is not None]
            if not clean:
                continue
            block[key] = {
                "median": statistics.median(clean),
                "mean": statistics.fmean(clean),
                "n": len(clean),
            }
        sector_stats[sec] = block

    roe_univ = [_num(r.get("roe")) for r in metrics_rows]
    roa_univ = [_num(r.get("roa")) for r in metrics_rows]
    em_univ = [_num(r.get("ebitda_margin")) for r in metrics_rows]
    nm_univ = [_num(r.get("net_margin")) for r in metrics_rows]
    nd_univ = [_num(r.get("nd_ebitda")) for r in metrics_rows]
    pb_univ = [_num(r.get("pb")) for r in metrics_rows]

    out_items: dict[str, dict] = {}
    for row in metrics_rows:
        ticker = row["ticker"]
        sector = row["sector"]
        sec_stat = sector_stats.get(sector, {})
        is_bank = sector == FUND_CONFIG["bank_sector"] or ticker in FUND_CONFIG["bank_tickers"]

        def sector_score(key: str, higher_better: bool) -> float | None:
            v = _num(row.get(key))
            stat = sec_stat.get(key)
            if v is None or not stat:
                return None
            med = stat["median"]
            lo, hi = med * 0.6, med * 1.4
            return _pct_score_higher(v, lo, hi) if higher_better else _pct_score_lower(v, lo, hi)

        quality_scores = {
            "roe": _market_percentile_score(row.get("roe"), roe_univ, higher_better=True),
            "roa": _market_percentile_score(row.get("roa"), roa_univ, higher_better=True),
            "ebitda_margin": _market_percentile_score(
                row.get("ebitda_margin"), em_univ, higher_better=True
            ),
            "net_margin": _market_percentile_score(row.get("net_margin"), nm_univ, higher_better=True),
        }
        quality, miss_q = _weighted_block(
            quality_scores,
            {"roe": 0.35, "roa": 0.15, "ebitda_margin": 0.25, "net_margin": 0.25},
        )

        if is_bank:
            debt_scores = {
                "pb": _market_percentile_score(row.get("pb"), pb_univ, higher_better=False),
                "roe": _market_percentile_score(row.get("roe"), roe_univ, higher_better=True),
            }
            debt, miss_d = _weighted_block(debt_scores, {"pb": 0.45, "roe": 0.55})
        else:
            debt_scores = {
                "nd_ebitda": _market_percentile_score(row.get("nd_ebitda"), nd_univ, higher_better=False),
                "interest_cover": None,
            }
            if row.get("ebitda_bn") and row.get("net_debt_bn") is not None and row["net_debt_bn"] > 0:
                # Грубое покрытие: EBITDA / (ставка 14% × долг)
                cover = row["ebitda_bn"] / (0.14 * row["net_debt_bn"])
                debt_scores["interest_cover"] = _pct_score_higher(cover, 1.5, 6.0)
            debt, miss_d = _weighted_block(
                debt_scores,
                {"nd_ebitda": 0.55, "interest_cover": 0.45},
            )

        value_scores = {
            "pe": sector_score("pe", False),
            "ev_ebitda": sector_score("ev_ebitda", False),
            "ps": sector_score("ps", False),
            "pb": sector_score("pb", False),
            "pe_hist": row.get("value_pe_hist"),
        }
        value, miss_v = _weighted_block(
            value_scores,
            {"pe": 0.25, "ev_ebitda": 0.25, "ps": 0.2, "pb": 0.15, "pe_hist": 0.15},
        )

        growth_scores = {
            "revenue": _pct_score_higher(row.get("rev_growth_pct"), -5.0, 25.0),
            "ebitda": _pct_score_higher(row.get("ebitda_growth_pct"), -5.0, 25.0),
            "ni": _pct_score_higher(row.get("ni_growth_pct"), -10.0, 30.0),
        }
        growth, miss_g = _weighted_block(growth_scores, {"revenue": 0.4, "ebitda": 0.35, "ni": 0.25})

        cash_scores = {
            "fcf_yield": _pct_score_higher(row.get("fcf_yield"), 2.0, 12.0),
            "div_yield": _pct_score_higher(row.get("div_yield"), 2.0, 12.0),
            "payout": _pct_score_lower(row.get("payout_ratio"), 30.0, 90.0),
        }
        cash, miss_c = _weighted_block(cash_scores, {"fcf_yield": 0.45, "div_yield": 0.35, "payout": 0.2})

        blocks = {
            "quality": round(quality, 1) if quality is not None else None,
            "debt": round(debt, 1) if debt is not None else None,
            "value": round(value, 1) if value is not None else None,
            "growth": round(growth, 1) if growth is not None else None,
            "cash": round(cash, 1) if cash is not None else None,
        }
        neutral = float(FUND_CONFIG.get("missing_block_neutral_score") or 45)
        w = FUND_CONFIG["weights"]
        blocks_filled = sum(1 for b in blocks.values() if b is not None)
        missing_all: list[str] = []
        total_num = 0.0
        for key, weight in w.items():
            b = blocks.get(key)
            if b is None:
                missing_all.extend(
                    {
                        "quality": miss_q,
                        "debt": miss_d,
                        "value": miss_v,
                        "growth": miss_g,
                        "cash": miss_c,
                    }[key]
                )
                total_num += neutral * weight
            else:
                total_num += b * weight
        coverage = blocks_filled / 5.0
        blend = float(FUND_CONFIG.get("coverage_blend") or 0.45)
        total = round(total_num * (1.0 - blend + blend * coverage), 1)
        data_coverage = round(coverage, 3)
        grade = _grade_from_score(total, blocks_filled=blocks_filled)

        out_items[ticker] = {
            **{k: row.get(k) for k in row if k != "history_annual"},
            "blocks": blocks,
            "blocks_filled": blocks_filled,
            "data_coverage": data_coverage,
            "block_missing": {
                "quality": miss_q,
                "debt": miss_d,
                "value": miss_v,
                "growth": miss_g,
                "cash": miss_c,
            },
            "total": total,
            "grade": grade,
            "is_bank": is_bank,
            "history_annual": row.get("history_annual") or [],
            "dcf_inputs": {
                "fcf_bn": (
                    row.get("fcf_proxy_bn") * (row.get("flow_attribution") or 1.0)
                    if row.get("fcf_proxy_bn") is not None
                    else None
                ),
                "ebitda_bn": row.get("ebitda_bn"),
                "ni_bn": row.get("ni_bn"),
                "net_debt_bn": (
                    row.get("net_debt_bn") * (row.get("flow_attribution") or 1.0)
                    if row.get("net_debt_bn") is not None
                    else None
                ),
                "mcap_bn": row.get("mcap_bn"),
                "mcap_bn_source": row.get("mcap_bn_source"),
                "flow_attribution": row.get("flow_attribution"),
                "ofz10_pct": ofz10_pct,
                "risk_premium_pct": FUND_CONFIG["wacc_risk_premium_default"],
            },
            "missing_metrics": sorted(set(missing_all)),
        }

    ranked = sorted(
        [t for t in out_items if out_items[t].get("total") is not None],
        key=lambda t: out_items[t]["total"],
        reverse=True,
    )

    return {
        "as_of": (stock_fund or {}).get("as_of") or date.today().isoformat(),
        "config": FUND_CONFIG,
        "sector_stats": sector_stats,
        "items": out_items,
        "ranked": ranked,
        "ofz10_pct": ofz10_pct,
        "source": (stock_fund or {}).get("source"),
        "note": FUND_CONFIG["method_note"],
    }