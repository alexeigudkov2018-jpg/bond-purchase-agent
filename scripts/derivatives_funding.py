#!/usr/bin/env python3
"""MOEX perpetual funding (SWAPRATE) + basis «фандинг+» ideas for DERIVATIVES RADAR."""
from __future__ import annotations

import re
from collections.abc import Callable
from typing import Any

# MOEX: SWAPRATE > 0 → лонги платят шортам на вечном контракте (спецификация вечных фьючерсов).
PERP_MONTH = re.compile(r".*[FGHJKMNQUVXZ]\d$", re.I)


def is_perpetual_secid(secid: str) -> bool:
    if secid.endswith("USDF"):
        return True
    if not secid.endswith("F"):
        return False
    if PERP_MONTH.match(secid):
        return False
    return True


def funding_short_rub(swaprate: float | None) -> float | None:
    """RUB на контракт, получает SHORT при положительном SWAPRATE."""
    if swaprate is None:
        return None
    try:
        return float(swaprate)
    except (TypeError, ValueError):
        return None


def funding_long_rub(swaprate: float | None) -> float | None:
    s = funding_short_rub(swaprate)
    return -s if s is not None else None


def daily_rate_from_md(md: dict) -> float | None:
    """Дневная ставка фандинга для SHORT вечного (доля номинала), грубо по OPENPOSITIONVALUE."""
    swap = funding_short_rub(md.get("SWAPRATE"))
    if swap is None:
        return None
    oi = int(md.get("OPENPOSITION") or 0)
    opv = md.get("OPENPOSITIONVALUE")
    if not oi or not opv:
        last_rub = md.get("LAST_RUB")
        lot = float(md.get("LOTVOLUME") or 1)
        px = md.get("SETTLEPRICE") or md.get("LAST")
        if last_rub and float(last_rub) > 0:
            nom = float(last_rub)
        elif px and float(px) > 0:
            nom = float(px) * lot
        else:
            return None
    else:
        nom = float(opv) / oi
    if nom <= 0:
        return None
    return swap / nom


def scan_perpetuals(spec: dict[str, dict], md: dict[str, dict]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for sid, meta in spec.items():
        if not is_perpetual_secid(sid):
            continue
        m = md.get(sid, {})
        swap = m.get("SWAPRATE")
        if swap is None or (isinstance(swap, (int, float)) and swap == 0 and m.get("SETTLEPRICE") in (None, 0)):
            continue
        dr = daily_rate_from_md({**m, "LOTVOLUME": meta.get("LOTVOLUME", 1)})
        out.append(
            {
                "secid": sid,
                "asset": meta.get("ASSETCODE", sid),
                "swaprate": funding_short_rub(swap),
                "daily_short_pct": round(dr * 100, 4) if dr is not None else None,
                "oi": m.get("OPENPOSITION", 0),
                "systime": m.get("SYSTIME"),
            }
        )
    out.sort(
        key=lambda x: (0 if (x["swaprate"] or 0) != 0 else 1, -abs(x["swaprate"] or 0), -int(x["oi"] or 0)),
    )
    return out


def _calendar_long_short(near: str, far: str, basis_pct: float) -> tuple[str, str]:
    """Календарь: near — ближний контракт в таблице пары."""
    if basis_pct >= 0:
        return str(near), str(far)
    return str(far), str(near)


def _funding_on_perp_leg(long_sid: str, short_sid: str, perp_sid: str, swap: float) -> tuple[float | None, str | None]:
    if short_sid == perp_sid and swap > 0:
        return swap, "SHORT_PERP"
    if long_sid == perp_sid and swap < 0:
        return -swap, "LONG_PERP"
    return None, None


def _nearest_dated_sid(asset: str, spec: dict[str, dict], md: dict[str, dict], *, min_oi: int) -> str | None:
    best: tuple[str, str, int] | None = None
    for sid, meta in spec.items():
        if meta.get("ASSETCODE") != asset or is_perpetual_secid(sid):
            continue
        oi = int(md.get(sid, {}).get("OPENPOSITION") or 0)
        if oi < min_oi:
            continue
        mat = meta.get("LASTTRADEDATE") or "9999-99-99"
        if best is None or mat < best[0]:
            best = (mat, sid, oi)
    return best[1] if best else None


def build_funding_plus(
    pairs: list[dict],
    spec: dict[str, dict],
    md: dict[str, dict],
    *,
    min_oi: int = 1000,
    min_funding_rub: float = 0.01,
    basis_lookup: Callable[[str, str], float | None] | None = None,
) -> list[dict[str, Any]]:
    """Базисные пары, где вечная нога получает положительный фандинг при рекомендуемых LONG/SHORT."""
    perps_by_asset: dict[str, str] = {}
    for sid, meta in spec.items():
        if is_perpetual_secid(sid):
            a = meta.get("ASSETCODE") or ""
            if a:
                perps_by_asset[a] = sid

    ideas: list[dict[str, Any]] = []
    seen: set[tuple[str, str, str]] = set()

    def add_idea(asset: str, near: str, far: str, basis: float, oi: int, mode: str | None, perp_sid: str) -> None:
        pm = md.get(perp_sid, {})
        swap = funding_short_rub(pm.get("SWAPRATE"))
        if swap is None:
            return
        long_sid, short_sid = _calendar_long_short(near, far, basis)
        fund_rub, fund_side = _funding_on_perp_leg(long_sid, short_sid, perp_sid, swap)
        if fund_rub is None or fund_rub < min_funding_rub:
            return
        key = (long_sid, short_sid, perp_sid)
        if key in seen:
            return
        seen.add(key)
        dr = daily_rate_from_md({**pm, "LOTVOLUME": spec.get(perp_sid, {}).get("LOTVOLUME", 1)})
        ideas.append(
            {
                "asset": asset,
                "long": long_sid,
                "short": short_sid,
                "basis_pct": basis,
                "mode": mode,
                "oi": oi,
                "perp": perp_sid,
                "swaprate_short_rub": round(swap, 4),
                "funding_rub_per_lot": round(fund_rub, 4),
                "daily_short_pct": round(dr * 100, 4) if dr is not None else None,
                "fund_side": fund_side,
                "score": abs(basis) * 0.35 + fund_rub * 0.65,
            }
        )

    for p in pairs:
        near, far = p.get("near"), p.get("far")
        asset = p.get("asset", "")
        basis = p.get("basis")
        if basis is None or not near or not far:
            continue
        oi = int(p.get("oi") or 0)
        if oi < min_oi:
            continue
        b = float(basis)

        if is_perpetual_secid(str(near)) or is_perpetual_secid(str(far)):
            perp = str(near) if is_perpetual_secid(str(near)) else str(far)
            add_idea(asset, str(near), str(far), b, oi, p.get("mode"), perp)

    if basis_lookup:
        for asset, perp_sid in perps_by_asset.items():
            dated = _nearest_dated_sid(asset, spec, md, min_oi=min_oi)
            if not dated:
                continue
            b = basis_lookup(dated, perp_sid)
            if b is None:
                b = basis_lookup(perp_sid, dated)
            if b is None:
                continue
            oi = max(int(md.get(dated, {}).get("OPENPOSITION") or 0), int(md.get(perp_sid, {}).get("OPENPOSITION") or 0))
            if oi < min_oi:
                continue
            add_idea(asset, dated, perp_sid, float(b), oi, "вечный↔датир.", perp_sid)

    ideas.sort(key=lambda x: x["score"], reverse=True)
    return ideas


def format_funding_section(
    perps: list[dict],
    ideas: list[dict],
    *,
    systime: str = "",
    preliminary: bool = True,
) -> str:
    lines: list[str] = []
    tag = "[B предварительный]" if preliminary else "history"
    lines.append("## 2.6 Фандинг+ (вечные, SWAPRATE ISS)\n\n")
    lines.append(
        f"Источник: ISS `marketdata.SWAPRATE` {tag}"
        + (f" · SYSTIME {systime}" if systime else "")
        + ". **Знак:** SWAPRATE>0 → шорт вечного **получает** ₽/контракт за сессию; лонг платит. "
        "Идеи ниже — базис + нога с **положительным** фандингом на вечном. ГО не считаю.\n\n"
    )
    lines.append("### Вечные контракты (топ по |SWAPRATE|)\n\n")
    lines.append("| SECID | ASSET | SWAPRATE шорт, ₽/конт | ~дневная % шорт | ОИ |\n")
    lines.append("|---|---|---:|---:|---:|\n")
    for row in perps[:25]:
        lines.append(
            f"| {row['secid']} | {row['asset']} | {row['swaprate']} | "
            f"{row.get('daily_short_pct') or '—'} | {row['oi']} |\n"
        )
    if not perps:
        lines.append("| — | нет данных SWAPRATE в срезе | — | — | — |\n")

    lines.append("\n### Идеи «базис + фандинг+»\n\n")
    lines.append("| ASSET | ЛОНГ | ШОРТ | Базис_% | Фандинг | ₽/конт | ~дн% шорт | ОИ |\n")
    lines.append("|---|---|---|---:|---|---:|---:|---:|\n")
    for row in ideas[:20]:
        lines.append(
            f"| {row['asset']} | {row['long']} | {row['short']} | {row['basis_pct']} | "
            f"{row['fund_side']} | {row['funding_rub_per_lot']} | {row.get('daily_short_pct') or '—'} | {row['oi']} |\n"
        )
    if not ideas:
        lines.append(
            "| — | — | — | — | — | — | — | — |\n\n"
            "Нет связки с положительным фандингом при текущем пороге (|базис|+ликвидность+SWAPRATE).\n"
        )
    else:
        lines.append(
            "\nПолный скан базиса — §1; здесь только вечная нога с **положительным** фандингом на стороне позиции.\n"
        )
    return "".join(lines)