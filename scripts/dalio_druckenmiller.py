"""Матрица 4 режимов Рэя Далио и поворот ликвидности Дракенмиллера.

Считается только по уже собранным рядам терминала:
yardeni_macro, macro_pulse и composite_index. Новых рыночных запросов нет.
"""

from __future__ import annotations

from typing import Any

QUADRANTS = {
    1: {
        "id": 1,
        "tone": "goldilocks",
        "title": "Золотая середина",
        "growth": "up",
        "inflation": "down",
        "assets": ["SBER", "T", "YDEX", "OZON"],
        "asset_note": "акции роста и банки",
    },
    2: {
        "id": 2,
        "tone": "boom",
        "title": "Инфляционный бум",
        "growth": "up",
        "inflation": "up",
        "assets": ["LKOH", "ROSN", "PLZL", "GMKN", "ОФЗ-ИН"],
        "asset_note": "сырьевые экспортёры и линкеры ОФЗ-ИН",
    },
    3: {
        "id": 3,
        "tone": "stagflation",
        "title": "Стагфляция",
        "growth": "down",
        "inflation": "up",
        "assets": ["LQDT", "ОФЗ-ПК", "GLDRUBF", "X5"],
        "asset_note": "фонд ликвидности, флоатеры ОФЗ-ПК, золото и защитный потребсектор",
    },
    4: {
        "id": 4,
        "tone": "cooling",
        "title": "Дефляционное охлаждение / Цикл снижения ставки",
        "growth": "down",
        "inflation": "down",
        "assets": ["ОФЗ-ПД 26238", "ОФЗ-ПД 26243", "ОФЗ-ПД 26244"],
        "asset_note": "длинные ОФЗ с фиксированным купоном",
    },
}

DRUCK_TURN = "Дракенмиллер: Ликвидность разворачивается вверх (ранний опережающий сигнал)"
DRUCK_SQUEEZE = "Дракенмиллер: Сжатие ликвидности (защита)"
DRUCK_EXPAND = "Дракенмиллер: Ликвидность расширяется"
DRUCK_NA = "Дракенмиллер: недостаточно данных по ликвидности"


def _num(value: Any) -> float | None:
    if value is None or value == "":
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if number != number:  # NaN
        return None
    return number


def _indicator(pack: dict | None, indicator_id: str) -> dict:
    if not isinstance(pack, dict):
        return {}
    for row in pack.get("indicators") or []:
        if isinstance(row, dict) and row.get("id") == indicator_id:
            return row
    return {}


def _points(rows: Any, value_key: str = "v") -> list[dict]:
    out: list[dict] = []
    if not isinstance(rows, list):
        return out
    for row in rows:
        if not isinstance(row, dict):
            continue
        value = _num(row.get(value_key))
        stamp = row.get("d") or row.get("month") or row.get("date")
        if value is None or not stamp:
            continue
        out.append({"d": str(stamp), "v": value})
    return out


def _sign(delta: float | None, eps: float = 1e-9) -> int:
    if delta is None:
        return 0
    if delta > eps:
        return 1
    if delta < -eps:
        return -1
    return 0


def _axis_from_votes(votes: list[int], tie_vote: int) -> str | None:
    usable = [vote for vote in votes if vote != 0]
    if not usable and tie_vote == 0:
        return None
    score = sum(usable)
    if score > 0:
        return "up"
    if score < 0:
        return "down"
    if tie_vote > 0:
        return "up"
    if tie_vote < 0:
        return "down"
    return "down" if usable else None


def _month_pair(points: list[dict]) -> tuple[dict | None, dict | None]:
    if len(points) < 2:
        return (points[-1] if points else None), None
    return points[-1], points[-2]


def _session_pair(points: list[dict], lookback: int = 20) -> tuple[dict | None, dict | None]:
    if not points:
        return None, None
    if len(points) <= lookback:
        return points[-1], points[0] if len(points) > 1 else None
    return points[-1], points[-1 - lookback]


def _delta_pair(points: list[dict], lookback: int) -> dict:
    """Первая и вторая разность: изменение за lookback и ускорение этого изменения."""
    empty = {
        "now": None,
        "ago": None,
        "prev": None,
        "d1": None,
        "d1_prev": None,
        "d2": None,
        "asof": None,
        "ago_asof": None,
        "lookback": lookback,
    }
    if len(points) < 2:
        if points:
            empty["now"] = points[-1]["v"]
            empty["asof"] = points[-1]["d"]
        return empty
    now = points[-1]
    ago_idx = max(0, len(points) - 1 - lookback)
    ago = points[ago_idx]
    prev_idx = max(0, ago_idx - lookback)
    prev = points[prev_idx]
    d1 = now["v"] - ago["v"]
    d1_prev = ago["v"] - prev["v"] if prev_idx != ago_idx else None
    d2 = None if d1_prev is None else d1 - d1_prev
    return {
        "now": now["v"],
        "ago": ago["v"],
        "prev": prev["v"],
        "d1": d1,
        "d1_prev": d1_prev,
        "d2": d2,
        "asof": now["d"],
        "ago_asof": ago["d"],
        "lookback": lookback if ago_idx == len(points) - 1 - lookback else len(points) - 1 - ago_idx,
    }


def excess_liquidity_series(yardeni: dict | None) -> list[dict]:
    """М2 г/г − ИПЦ г/г. Если свежий М2 новее ИПЦ, берём последний доступный ИПЦ."""
    history = (yardeni or {}).get("history") or {}
    m2_rows = history.get("m2") or []
    cpi_rows = history.get("cpi") or []
    m2 = {}
    cpi = {}
    for row in m2_rows:
        if isinstance(row, dict) and row.get("month") is not None and _num(row.get("m2_yoy")) is not None:
            m2[str(row["month"])] = _num(row.get("m2_yoy"))
    for row in cpi_rows:
        if isinstance(row, dict) and row.get("month") is not None and _num(row.get("cpi_yoy")) is not None:
            cpi[str(row["month"])] = _num(row.get("cpi_yoy"))
    series = []
    for month in sorted(set(m2) & set(cpi)):
        series.append({"d": month, "v": m2[month] - cpi[month], "m2": m2[month], "cpi": cpi[month]})
    if m2:
        latest_m2_month = max(m2)
        if latest_m2_month not in cpi and cpi:
            cpi_month = max(cpi)
            series.append(
                {
                    "d": latest_m2_month,
                    "v": m2[latest_m2_month] - cpi[cpi_month],
                    "m2": m2[latest_m2_month],
                    "cpi": cpi[cpi_month],
                    "cpi_month": cpi_month,
                }
            )
    if series:
        return series
    fountain = _indicator(yardeni, "money_fountain")
    bars = ((fountain.get("chart") or {}).get("bars")) or []
    return _points(bars)


def _growth_axis(yardeni: dict | None, pulse: dict | None) -> dict:
    credit = _indicator(pulse, "credit_impulse")
    credit_pts = _points(((credit.get("chart") or {}).get("bars")) or [])
    credit_now, credit_prev = _month_pair(credit_pts)
    credit_delta = None
    if credit_now and credit_prev:
        credit_delta = credit_now["v"] - credit_prev["v"]
    elif _num(credit.get("chg_1m")) is not None:
        credit_delta = _num(credit.get("chg_1m"))

    boom = _indicator(yardeni, "boom_bust")
    boom_pts = _points(((boom.get("chart") or {}).get("series")) or [])
    sma_pts = _points(((boom.get("chart") or {}).get("sma50")) or [])
    boom_now, boom_month = _session_pair(boom_pts, 21)
    boom_vs_sma = _num(boom.get("vs_sma50"))
    if boom_vs_sma is None and boom_now and sma_pts:
        boom_vs_sma = boom_now["v"] - sma_pts[-1]["v"]
    boom_vs_month = None
    if boom_now and boom_month:
        boom_vs_month = boom_now["v"] - boom_month["v"]

    credit_vote = _sign(credit_delta)
    boom_vote = _sign(boom_vs_sma if boom_vs_sma is not None else boom_vs_month)
    tie = _sign(boom_vs_month)
    direction = _axis_from_votes([credit_vote, boom_vote], tie)
    return {
        "direction": direction,
        "label": "Ускоряется ↑" if direction == "up" else ("Замедляется ↓" if direction == "down" else "н/д"),
        "credit_impulse": {
            "value": None if not credit_now else credit_now["v"],
            "prev": None if not credit_prev else credit_prev["v"],
            "delta": credit_delta,
            "asof": None if not credit_now else credit_now["d"],
            "vote": credit_vote,
            "basis": "месяц назад",
        },
        "boom_bust": {
            "value": None if not boom_now else boom_now["v"],
            "sma50": None if not sma_pts else sma_pts[-1]["v"],
            "vs_sma50": boom_vs_sma,
            "month_ago": None if not boom_month else boom_month["v"],
            "vs_month": boom_vs_month,
            "asof": None if not boom_now else boom_now["d"],
            "vote": boom_vote,
            "basis": "SMA50",
        },
    }


def _inflation_axis(yardeni: dict | None, pulse: dict | None) -> dict:
    bei = _indicator(pulse, "breakeven")
    bei_pts = _points(((bei.get("chart") or {}).get("bei")) or [])
    bei_now, bei_month = _session_pair(bei_pts, 21)
    bei_delta = None
    if bei_now and bei_month:
        bei_delta = bei_now["v"] - bei_month["v"]
    elif _num(bei.get("chg_1m")) is not None:
        bei_delta = _num(bei.get("chg_1m"))

    cpi_pts = []
    for row in ((yardeni or {}).get("history") or {}).get("cpi") or []:
        if isinstance(row, dict) and _num(row.get("cpi_yoy")) is not None and row.get("month"):
            cpi_pts.append({"d": str(row["month"]), "v": _num(row.get("cpi_yoy"))})
    cpi_now, cpi_prev = _month_pair(cpi_pts)
    cpi_delta = None
    if cpi_now and cpi_prev:
        cpi_delta = cpi_now["v"] - cpi_prev["v"]

    bei_vote = _sign(bei_delta)
    cpi_vote = _sign(cpi_delta)
    direction = _axis_from_votes([bei_vote, cpi_vote], bei_vote)
    return {
        "direction": direction,
        "label": "Ускоряется ↑" if direction == "up" else ("Замедляется ↓" if direction == "down" else "н/д"),
        "breakeven": {
            "value": None if not bei_now else bei_now["v"],
            "prev": None if not bei_month else bei_month["v"],
            "delta": bei_delta,
            "asof": None if not bei_now else bei_now["d"],
            "vote": bei_vote,
            "basis": "около месяца назад",
        },
        "cpi_yoy": {
            "value": None if not cpi_now else cpi_now["v"],
            "prev": None if not cpi_prev else cpi_prev["v"],
            "delta": cpi_delta,
            "asof": None if not cpi_now else cpi_now["d"],
            "vote": cpi_vote,
            "basis": "месяц назад",
        },
    }


def _quadrant_id(growth: str | None, inflation: str | None) -> int | None:
    if growth == "up" and inflation == "down":
        return 1
    if growth == "up" and inflation == "up":
        return 2
    if growth == "down" and inflation == "up":
        return 3
    if growth == "down" and inflation == "down":
        return 4
    return None


def _druckenmiller(yardeni: dict | None, pulse: dict | None, composite: dict | None, growth_dir: str | None) -> dict:
    excess = excess_liquidity_series(yardeni)
    # Месячный ряд: шаг 1 месяц — ближайший аналог окна ~20 дней.
    m2 = _delta_pair(excess, 1)
    rate = _indicator(pulse, "rate_expectations")
    rate_pts = _points(((rate.get("chart") or {}).get("series")) or [])
    spread = _delta_pair(rate_pts, 20)
    comp_pts = _points((composite or {}).get("series") or [], "composite")
    comp = _delta_pair(comp_pts, 20)

    # Ликвидность: рост М2−ИПЦ и композита улучшает фон; рост КБД1Y−RUSFAR сжимает его.
    legs = [
        {
            "id": "m2_cpi",
            "title": "Δ(М2 − ИПЦ)",
            "window": "1 месяц",
            "raw": m2,
            "liq_d1": m2["d1"],
            "liq_d2": m2["d2"],
        },
        {
            "id": "kbd_rusfar",
            "title": "Δ(КБД 1Y − RUSFAR)",
            "window": "20 сессий",
            "raw": spread,
            "liq_d1": None if spread["d1"] is None else -spread["d1"],
            "liq_d2": None if spread["d2"] is None else -spread["d2"],
        },
        {
            "id": "composite",
            "title": "Δ(Композитный индекс)",
            "window": "20 сессий",
            "raw": comp,
            "liq_d1": comp["d1"],
            "liq_d2": comp["d2"],
        },
    ]
    d1_votes = [_sign(leg["liq_d1"]) for leg in legs if leg["liq_d1"] is not None]
    d2_votes = [_sign(leg["liq_d2"]) for leg in legs if leg["liq_d2"] is not None]
    contracting_n = sum(1 for vote in d1_votes if vote < 0)
    expanding_n = sum(1 for vote in d1_votes if vote > 0)
    accel_up_n = sum(1 for vote in d2_votes if vote > 0)
    accel_down_n = sum(1 for vote in d2_votes if vote < 0)

    latest = (composite or {}).get("latest") or {}
    comp_value = _num(latest.get("value"))
    if comp_value is None and comp_pts:
        comp_value = comp_pts[-1]["v"]
    macro_weak = bool(
        (comp_value is not None and comp_value < 35)
        or growth_dir == "down"
        or (latest.get("regime") == "bear")
    )

    if len(d2_votes) < 2 and len(d1_votes) < 2:
        code = "na"
        label = DRUCK_NA
    elif macro_weak and accel_up_n >= 2 and contracting_n >= 2:
        code = "turn_up"
        label = DRUCK_TURN
    elif contracting_n >= 2 or (accel_down_n >= 2 and expanding_n < 2):
        code = "squeeze"
        label = DRUCK_SQUEEZE
    elif expanding_n >= 2:
        code = "expand"
        label = DRUCK_EXPAND
    elif accel_up_n >= 2 and macro_weak:
        code = "turn_up"
        label = DRUCK_TURN
    else:
        code = "squeeze" if contracting_n >= 1 or accel_down_n >= 2 else "expand"
        label = DRUCK_SQUEEZE if code == "squeeze" else DRUCK_EXPAND

    return {
        "code": code,
        "label": label,
        "macro_weak": macro_weak,
        "composite": comp_value,
        "contracting_n": contracting_n,
        "expanding_n": expanding_n,
        "accel_up_n": accel_up_n,
        "accel_down_n": accel_down_n,
        "legs": [
            {
                "id": leg["id"],
                "title": leg["title"],
                "window": leg["window"],
                "value": leg["raw"]["now"],
                "d1": leg["raw"]["d1"],
                "d2": leg["raw"]["d2"],
                "liq_d1": leg["liq_d1"],
                "liq_d2": leg["liq_d2"],
                "asof": leg["raw"]["asof"],
                "ago_asof": leg["raw"]["ago_asof"],
            }
            for leg in legs
        ],
    }


def build_dalio_druckenmiller(
    yardeni: dict | None,
    pulse: dict | None,
    composite: dict | None,
) -> dict:
    growth = _growth_axis(yardeni, pulse)
    inflation = _inflation_axis(yardeni, pulse)
    qid = _quadrant_id(growth.get("direction"), inflation.get("direction"))
    quadrant = dict(QUADRANTS[qid]) if qid else None
    druck = _druckenmiller(yardeni, pulse, composite, growth.get("direction"))
    ok = bool(qid and druck.get("code") != "na")
    asof_bits = [
        growth["boom_bust"].get("asof"),
        growth["credit_impulse"].get("asof"),
        inflation["breakeven"].get("asof"),
        inflation["cpi_yoy"].get("asof"),
        (composite or {}).get("as_of"),
    ]
    return {
        "ok": ok,
        "as_of": next((bit for bit in asof_bits if bit), None),
        "growth": growth,
        "inflation": inflation,
        "quadrant": quadrant,
        "quadrants": [dict(QUADRANTS[i]) for i in (1, 2, 3, 4)],
        "druckenmiller": druck,
        "note": (
            "Ось роста: кредитный импульс РФ к прошлому месяцу и Бум-Спад Ярдени к SMA50. "
            "Ось инфляции: breakeven ОФЗ-ПД−ОФЗ-ИН примерно за месяц и ИПЦ г/г к прошлому месяцу. "
            "Дракенмиллер: вторая разность М2−ИПЦ, КБД1Y−RUSFAR и композитного индекса. "
            "Не индивидуальная инвестиционная рекомендация."
        ),
    }


def load_cached_payloads(derived_dir) -> tuple[dict, dict, dict]:
    import json
    from pathlib import Path

    root = Path(derived_dir)

    def _read_path(path: Path) -> dict:
        if not path.exists():
            return {}
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return {}
        return data if isinstance(data, dict) else {}

    def _read(name: str) -> dict:
        return _read_path(root / name)

    yardeni = _read("yardeni_macro.json")
    pulse = _read("macro_pulse.json")
    composite = _read("composite_index.json")
    parent = root.parent
    if not yardeni.get("indicators"):
        yardeni = _read_path(parent / "yardeni_macro.json") or yardeni
    if not pulse.get("indicators"):
        pulse = _read_path(parent / "macro_pulse.json") or pulse
    if not composite.get("series"):
        composite = _read_path(parent / "composite_index.json") or composite
    return yardeni, pulse, composite
