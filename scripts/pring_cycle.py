"""Стадии цикла, барометры и Food Model Принга для рынка РФ.

Веса стратегии 0.55 / 0.20 / 0.25 здесь не участвуют. Новые веса барометров
считаются отдельно по истории Мосбиржи с 2015 года: компонента получает
больший вес, если её знак чаще совпадал со следующим кварталом своего актива.
Выборка включает разрыв 2022 года, поэтому веса описывают наш рынок, а не
американскую публикацию Принга, где сами веса барометров не раскрыты.
"""

from __future__ import annotations

from typing import Iterable

import numpy as np
import pandas as pd

MA_YEAR = 252
MA_TWO_MONTH = 42
MA_FORTY_WEEK = 200
ROC_TEN_MONTH = 210
FWD = 63
WEIGHT_FLOOR = 0.08
WEIGHT_CAP = 0.36

# Продовольственная корзина Мосбиржи. Роль нужна экрану, группа — сравнению
# производителей и полки. Поздний листинг не выкидывает бумагу: индекс
# пересчитывается по тем именам, которые уже торгуются.
FOOD_NAMES = (
    {"ticker": "GCHE", "role": "мясо", "group": "producers"},
    {"ticker": "AQUA", "role": "рыба", "group": "producers"},
    {"ticker": "NKHP", "role": "зерно и мука", "group": "producers"},
    {"ticker": "RAGR", "role": "агрохолдинг", "group": "producers", "alias": "AGRO"},
    {"ticker": "MGNT", "role": "бакалея", "group": "grocery"},
    {"ticker": "LENT", "role": "бакалея", "group": "grocery"},
    {"ticker": "X5", "role": "бакалея", "group": "grocery", "alias": "FIVE"},
    {"ticker": "BELU", "role": "напитки", "group": "grocery"},
)

SUMMER_SECTORS = ("MOEXOG", "MOEXMM", "MOEXFN", "MOEXTN", "MOEXCH")
WINTER_SECTORS = ("MOEXCN", "MOEXEU", "MOEXRE", "MOEXIT")

STAGE_TEXT = {
    "I": "Стадия I: растут только облигации. Это раннее восстановление, акции и сырьё ещё слабые.",
    "II": "Стадия II: облигации и акции растут, сырьё ещё слабое. Классическое начало бычьего рынка акций.",
    "III": "Стадия III: растут облигации, акции и сырьё. Широкий рост, инфляционный импульс уже включился.",
    "IV": "Стадия IV: акции и сырьё растут, облигации слабые. Поздний цикл, ставки обычно уже давят.",
    "V": "Стадия V: растёт только сырьё. Акции и облигации слабые, инфляционный шок без поддержки роста.",
    "VI": "Стадия VI: слабые облигации, акции и сырьё. Общий спад, защита важнее поиска лидеров.",
    "VII": "Стадия VII: растут только акции. Узкий рост без облигаций и сырья, цикл ещё не подтверждён широко.",
    "VIII": "Стадия VIII: акции слабые, облигации и сырьё растут. Редкий смешанный режим, акции не подтверждают остальные рынки.",
}

STAGE_LEAD = {
    "I": "облигации",
    "II": "акции",
    "III": "акции и сырьё",
    "IV": "сырьё",
    "V": "сырьё и защита",
    "VI": "кэш и короткие облигации",
    "VII": "акции, но без подтверждения ширины цикла",
    "VIII": "облигации, акции не подтверждают",
}


def splice_alias(old: pd.Series, new: pd.Series) -> pd.Series:
    """Склеить старый тикер с новым без скачка уровня на первой общей дате."""
    if new.empty:
        return old.sort_index()
    if old.empty:
        return new.sort_index()
    old = old.sort_index()
    new = new.sort_index()
    start = new.index.min()
    prior = old[old.index < start]
    if prior.empty or not float(prior.iloc[-1]):
        joined = pd.concat([old[old.index < start], new])
        return joined[~joined.index.duplicated(keep="last")].sort_index()
    scale = float(new.iloc[0]) / float(prior.iloc[-1])
    scaled = old[old.index < start] * scale
    joined = pd.concat([scaled, new])
    return joined[~joined.index.duplicated(keep="last")].sort_index()


def equal_weight_index(parts: dict[str, pd.Series], min_names: int = 1) -> pd.Series:
    """Равный вес доступных рядов. Новое имя входит со своего первого дня без скачка."""
    cleaned = {name: series.dropna().sort_index() for name, series in parts.items() if series is not None and not series.dropna().empty}
    if not cleaned:
        return pd.Series(dtype=float)
    frame = pd.concat(cleaned, axis=1).sort_index()
    rets = frame.pct_change(fill_method=None)
    level = 100.0
    out = []
    index = []
    started = False
    for stamp, row in rets.iterrows():
        live = row.dropna()
        prices = frame.loc[stamp].dropna()
        if not started:
            if prices.shape[0] >= min_names:
                started = True
                index.append(stamp)
                out.append(level)
            continue
        if live.shape[0] >= min_names:
            level *= 1.0 + float(live.mean())
        index.append(stamp)
        out.append(level)
    if not out:
        return pd.Series(dtype=float)
    return pd.Series(out, index=pd.DatetimeIndex(index), dtype=float)


def above_ma(series: pd.Series, window: int = MA_YEAR) -> pd.Series:
    avg = series.rolling(window, min_periods=window).mean()
    flag = pd.Series(np.nan, index=series.index, dtype=float)
    ready = avg.notna() & series.notna()
    flag.loc[ready] = (series.loc[ready] > avg.loc[ready]).astype(float)
    return flag


def roc_positive(series: pd.Series, window: int = MA_YEAR) -> pd.Series:
    prev = series.shift(window)
    flag = pd.Series(np.nan, index=series.index, dtype=float)
    ready = prev.notna() & series.notna() & (prev != 0)
    flag.loc[ready] = (series.loc[ready] > prev.loc[ready]).astype(float)
    return flag


def cycle_stage(bonds_up: bool | None, stocks_up: bool | None, commodities_up: bool | None) -> str | None:
    """Восемь режимов по положению цены относительно 12-месячной средней."""
    if bonds_up is None or stocks_up is None or commodities_up is None:
        return None
    key = (bool(bonds_up), bool(stocks_up), bool(commodities_up))
    mapping = {
        (True, False, False): "I",
        (True, True, False): "II",
        (True, True, True): "III",
        (False, True, True): "IV",
        (False, False, True): "V",
        (False, False, False): "VI",
        (False, True, False): "VII",
        (True, False, True): "VIII",
    }
    return mapping[key]


def stage_series(bonds: pd.Series, stocks: pd.Series, commodities: pd.Series, window: int = MA_YEAR) -> pd.Series:
    frame = pd.concat(
        {
            "b": above_ma(bonds, window),
            "s": above_ma(stocks, window),
            "c": above_ma(commodities, window),
        },
        axis=1,
    ).dropna()
    labels = [
        cycle_stage(bool(row.b), bool(row.s), bool(row.c))
        for row in frame.itertuples()
    ]
    return pd.Series(labels, index=frame.index, dtype=object)


def _clip_weights(raw: dict[str, float]) -> dict[str, float]:
    if not raw:
        return {}
    scaled = {key: max(float(value), 1e-9) for key, value in raw.items()}
    total = sum(scaled.values()) or 1.0
    scaled = {key: value / total for key, value in scaled.items()}
    # Пол и потолок держим уже после нормировки, иначе слабая компонента снова проседает.
    for _ in range(8):
        scaled = {key: min(WEIGHT_CAP, max(WEIGHT_FLOOR, value)) for key, value in scaled.items()}
        total = sum(scaled.values()) or 1.0
        scaled = {key: value / total for key, value in scaled.items()}
        if min(scaled.values()) >= WEIGHT_FLOOR - 1e-9 and max(scaled.values()) <= WEIGHT_CAP + 1e-9:
            break
    total = sum(scaled.values()) or 1.0
    rounded = {key: round(value / total, 4) for key, value in scaled.items()}
    drift = round(1.0 - sum(rounded.values()), 4)
    if rounded and abs(drift) >= 0.0001:
        top = max(rounded, key=rounded.get)
        rounded[top] = round(rounded[top] + drift, 4)
    return rounded


def hit_weights(components: pd.DataFrame, target: pd.Series, forward: int = FWD) -> dict[str, float]:
    """Вес компоненты = насколько её бычий знак совпал с ростом актива через квартал."""
    future = target.shift(-forward) / target - 1.0
    raw: dict[str, float] = {}
    hits: dict[str, float] = {}
    for name in components.columns:
        pair = pd.concat({"c": components[name], "f": future}, axis=1).dropna()
        if pair.shape[0] < 80:
            raw[name] = 1.0
            hits[name] = float("nan")
            continue
        agree = ((pair["c"] >= 0.5) & (pair["f"] > 0)) | ((pair["c"] < 0.5) & (pair["f"] <= 0))
        rate = float(agree.mean())
        hits[name] = rate
        raw[name] = max(rate - 0.45, 0.05)
    weights = _clip_weights(raw)
    return {"weights": weights, "hits": {key: (None if np.isnan(value) else round(value, 4)) for key, value in hits.items()}}


def score_from_components(components: pd.DataFrame, weights: dict[str, float]) -> pd.Series:
    if components.empty:
        return pd.Series(dtype=float)
    acc = pd.Series(0.0, index=components.index)
    mass = pd.Series(0.0, index=components.index)
    for name, weight in weights.items():
        if name not in components.columns:
            continue
        col = components[name]
        ready = col.notna()
        acc.loc[ready] = acc.loc[ready] + col.loc[ready] * float(weight)
        mass.loc[ready] = mass.loc[ready] + float(weight)
    score = acc / mass.replace(0.0, np.nan) * 100.0
    return score


def stock_components(imoex: pd.Series, total_return: pd.Series, cash: pd.Series, bonds: pd.Series, commodities: pd.Series) -> pd.DataFrame:
    equity = total_return if not total_return.dropna().empty else imoex
    cash_ma = cash.rolling(MA_YEAR, min_periods=MA_YEAR).mean()
    stock_bond = (imoex / bonds.replace(0, np.nan)).dropna()
    stock_comm = (imoex / commodities.replace(0, np.nan)).dropna()
    cash_vs = pd.Series(np.nan, index=equity.index, dtype=float)
    eq_roc = equity.pct_change(MA_YEAR)
    # Денежный рынок задан ставкой, не ценой. За год кэш примерно равен средней ставке.
    cash_year = cash.rolling(MA_YEAR, min_periods=MA_YEAR).mean() / 100.0
    ready = eq_roc.notna() & cash_year.reindex(equity.index).notna()
    cash_vs.loc[ready] = (eq_roc.loc[ready] > cash_year.reindex(equity.index).loc[ready]).astype(float)
    rate_fall = pd.Series(np.nan, index=cash.index, dtype=float)
    ready_rate = cash_ma.notna() & cash.notna()
    rate_fall.loc[ready_rate] = (cash.loc[ready_rate] < cash_ma.loc[ready_rate]).astype(float)
    return pd.DataFrame(
        {
            "trend": above_ma(imoex),
            "momentum": roc_positive(imoex),
            "vs_cash": cash_vs,
            "rate": rate_fall.reindex(imoex.index),
            "vs_bonds": above_ma(stock_bond).reindex(imoex.index),
            "vs_commodities": above_ma(stock_comm).reindex(imoex.index),
        }
    )


def bond_components(bonds: pd.Series, imoex: pd.Series, commodities: pd.Series) -> pd.DataFrame:
    bond_stock = (bonds / imoex.replace(0, np.nan)).dropna()
    bond_comm = (bonds / commodities.replace(0, np.nan)).dropna()
    return pd.DataFrame(
        {
            "trend": above_ma(bonds),
            "momentum": roc_positive(bonds),
            "vs_stocks": above_ma(bond_stock).reindex(bonds.index),
            "vs_commodities": above_ma(bond_comm).reindex(bonds.index),
        }
    )


def inflation_components(commodities: pd.Series, imoex: pd.Series, bonds: pd.Series) -> pd.DataFrame:
    comm_stock = (commodities / imoex.replace(0, np.nan)).dropna()
    comm_bond = (commodities / bonds.replace(0, np.nan)).dropna()
    return pd.DataFrame(
        {
            "trend": above_ma(commodities),
            "momentum": roc_positive(commodities),
            "vs_stocks": above_ma(comm_stock).reindex(commodities.index),
            "vs_bonds": above_ma(comm_bond).reindex(commodities.index),
        }
    )


def food_model_signal(market_kst: float | None, food_rs_kst: float | None, market_above_40w: bool | None) -> str:
    """Бычий режим: KST рынка выше KST относительной силы еды и цена выше 40-недельной средней."""
    if market_kst is None or food_rs_kst is None:
        return "нет данных"
    market_leads = market_kst > food_rs_kst
    if market_leads and market_above_40w:
        return "бычий"
    if (not market_leads) and market_above_40w is False:
        return "медвежий"
    return "нейтральный"


def calibrate_cycle(
    imoex: pd.Series,
    bonds: pd.Series,
    commodities: pd.Series,
    cash: pd.Series,
    total_return: pd.Series | None = None,
) -> dict:
    """Подобрать веса трёх барометров и описать доходность стадий на истории РФ."""
    equity_tr = total_return if total_return is not None else pd.Series(dtype=float)
    stocks = stock_components(imoex, equity_tr, cash, bonds, commodities)
    bond_c = bond_components(bonds, imoex, commodities)
    infl_c = inflation_components(commodities, imoex, bonds)
    stock_fit = hit_weights(stocks, imoex)
    bond_fit = hit_weights(bond_c, bonds)
    infl_fit = hit_weights(infl_c, commodities)
    stages = stage_series(bonds, imoex, commodities)
    stage_stats = {}
    fwd_stock = imoex.shift(-FWD) / imoex - 1.0
    fwd_bond = bonds.shift(-FWD) / bonds - 1.0
    fwd_comm = commodities.shift(-FWD) / commodities - 1.0
    for stage in ("I", "II", "III", "IV", "V", "VI", "VII", "VIII"):
        mask = stages == stage
        sample = int(mask.sum())
        def _mean(series: pd.Series) -> float | None:
            part = series.reindex(stages.index)[mask].dropna()
            if part.empty:
                return None
            return round(float(part.mean()) * 100.0, 2)
        stage_stats[stage] = {
            "n": sample,
            "imoex_3m": _mean(fwd_stock),
            "rgbitr_3m": _mean(fwd_bond),
            "crb_3m": _mean(fwd_comm),
        }
    stock_score = score_from_components(stocks, stock_fit["weights"])
    bond_score = score_from_components(bond_c, bond_fit["weights"]).rolling(MA_TWO_MONTH, min_periods=MA_TWO_MONTH).mean()
    infl_score = score_from_components(infl_c, infl_fit["weights"]).rolling(MA_TWO_MONTH, min_periods=MA_TWO_MONTH).mean()
    last_stage = None if stages.dropna().empty else str(stages.dropna().iloc[-1])
    return {
        "sample": "2015–2026, включая разрыв 2022 года",
        "forward_days": FWD,
        "threshold": 50,
        "stock": stock_fit,
        "bond": bond_fit,
        "inflation": infl_fit,
        "stage_stats": stage_stats,
        "latest": {
            "stage": last_stage,
            "stock": None if stock_score.dropna().empty else round(float(stock_score.dropna().iloc[-1]), 1),
            "bond": None if bond_score.dropna().empty else round(float(bond_score.dropna().iloc[-1]), 1),
            "inflation": None if infl_score.dropna().empty else round(float(infl_score.dropna().iloc[-1]), 1),
        },
        "locked_strategy_weights": {"w_kst": 0.55, "w_mf": 0.20, "w_diff": 0.25},
    }


def last_flag(series: pd.Series) -> bool | None:
    clean = series.dropna()
    if clean.empty:
        return None
    return bool(clean.iloc[-1] >= 0.5)


def names_line(names: Iterable[str]) -> str:
    return ", ".join(names)
