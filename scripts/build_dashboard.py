"""Собирает dashboard.html — многовкладочный терминал на миллиметровке Ганна.

Числа только из data/ и reports/. При отсутствии снимков
data/bonds_tuesday_latest.csv, data/ps_screener_latest.csv,
data/macro_ofz_latest.md скрипт собирает их из уже лежащих источников.

Итог — один self-contained HTML: DATA и Lightweight Charts встроены
в файл, страница открывается по file:// без сервера и без сети.
"""

from __future__ import annotations

import csv
import json
import os
import re
import subprocess
import sys
from collections import defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLEAN = ROOT / "data" / "clean"
DERIVED = ROOT / "data" / "derived"
LEGAL_DISCLAIMER = (
    "Информация, графики и расчёты носят исключительно справочно-образовательный характер "
    "и не являются индивидуальной инвестиционной рекомендацией (ИИР) в смысле ст. 6.1-1 "
    "Федерального закона от 22.04.1996 № 39-ФЗ «О рынке ценных бумаг». Все инвестиционные "
    "решения принимаются пользователем самостоятельно на свой риск."
)

OUT = ROOT / "dashboard.html"
OUT_INDEX = ROOT / "index.html"
LARRY_JS = ROOT / "larry-williams.js"
LARRY_CSS = ROOT / "larry-williams.css"
MACRO_RADAR_JS = ROOT / "macro-radar.js"
MACRO_RADAR_CSS = ROOT / "macro-radar.css"
MACRO_HOME_JS = ROOT / "macro-home.js"
MACRO_HOME_CSS = ROOT / "macro-home.css"
TREND_PANEL_JS = ROOT / "trend-panel.js"
TREND_PANEL_CSS = ROOT / "trend-panel.css"
COMPOSITE_JS = ROOT / "composite-index.js"
COMPOSITE_CSS = ROOT / "composite-index.css"
ONLINE_RECURSION_JS = ROOT / "online-recursion.js"
ONLINE_RECURSION_CSS = ROOT / "online-recursion.css"
PHASE_TRAIL_JS = ROOT / "phase-trail.js"
PHASE_TRAIL_CSS = ROOT / "phase-trail.css"
ZONE_CLUSTERS_JS = ROOT / "zone-clusters.js"
ZONE_CLUSTERS_CSS = ROOT / "zone-clusters.css"
RANGE_OSC_JS = ROOT / "range-oscillator.js"
RANGE_OSC_CSS = ROOT / "range-oscillator.css"
VOL_TERRAIN_JS = ROOT / "vol-terrain.js"
VOL_TERRAIN_CSS = ROOT / "vol-terrain.css"
PUBLISH_SCRIPT = ROOT / "scripts" / "publish_github_pages.sh"
BOND_AGENT_JS = ROOT / "bond-agent.js"
BOND_AGENT_CSS = ROOT / "bond-agent.css"
BOND_CALC_JS = ROOT / "bond-calculators.js"
BOND_CALC_CSS = ROOT / "bond-calculators.css"
BOND_FLOATERS_JS = ROOT / "bond-floaters-aaa.js"
BOND_FLOATERS_CSS = ROOT / "bond-floaters-aaa.css"
SIGNAL_BOARD_JS = ROOT / "signal-board.js"
SIGNAL_BOARD_CSS = ROOT / "signal-board.css"
FUNDAMENTALS_TAB_JS = ROOT / "fundamentals-tab.js"
FUNDAMENTALS_TAB_CSS = ROOT / "fundamentals-tab.css"
FUNDAMENTALS_REPORT_JS = ROOT / "fundamentals-report.js"
FUNDAMENTALS_TECH_JS = ROOT / "fundamentals-tech.js"
PPTXGEN_VENDOR = ROOT / "vendor" / "pptxgen.bundle.js"
HTML2CANVAS_VENDOR = ROOT / "vendor" / "html2canvas.min.js"
JSPDF_VENDOR = ROOT / "vendor" / "jspdf.umd.min.js"
FINANCE_CALC_JS = ROOT / "finance-calc.js"
FINANCE_CALC_CSS = ROOT / "finance-calc.css"
STOCK_CALC_JS = ROOT / "stock-calculators.js"
STOCK_CALC_CSS = ROOT / "stock-calculators.css"
BOND_STRATEGY_JS = ROOT / "bond-strategy-constructor.js"
BOND_STRATEGY_CSS = ROOT / "bond-strategy-constructor.css"
LDV_IIS_COMPARE_JS = ROOT / "ldv-iis-compare.js"
RRG_AGENT_JS = ROOT / "rrg-agent.js"
RRG_AGENT_CSS = ROOT / "rrg-agent.css"
RISK_LADDER_JS = ROOT / "risk-ladder.js"
RISK_LADDER_CSS = ROOT / "risk-ladder.css"
CREDIT_EQUITY_JS = ROOT / "credit-equity.js"
CREDIT_EQUITY_CSS = ROOT / "credit-equity.css"
INDICES_STOCKS_JS = ROOT / "indices-stocks.js"
INDICES_STOCKS_CSS = ROOT / "indices-stocks.css"
PRING_JS = ROOT / "pring-strategy.js"
PRING_CSS = ROOT / "pring-strategy.css"
PRING_STEPS_JS = ROOT / "pring-steps.js"
PRING_STEPS_CSS = ROOT / "pring-steps.css"
PRING_STOCKS_JS = ROOT / "pring-stocks.js"
PRING_STOCKS_CSS = ROOT / "pring-stocks.css"
PLOTLY_VENDOR = Path(__file__).resolve().parent / "vendor" / "plotly.min.js"
ZWEIG_RF_JS = ROOT / "zweig-rf.js"
ZWEIG_RF_CSS = ROOT / "zweig-rf.css"
BULLISH_PERCENT_JS = ROOT / "bullish-percent.js"
BULLISH_PERCENT_CSS = ROOT / "bullish-percent.css"
SENTIMENT_HUB_JS = ROOT / "sentiment-hub.js"
SENTIMENT_HUB_CSS = ROOT / "sentiment-hub.css"
PCR_IMOEX_WIDGET_JS = ROOT / "pcr-imoex-widget.js"
CHART_DRAW_JS = ROOT / "chart-draw-overlay.js"
CHART_DRAW_CSS = ROOT / "chart-draw-overlay.css"
SEASONALITY_JS = ROOT / "seasonality.js"
SEASONALITY_CSS = ROOT / "seasonality.css"
FORTS_BASIS_JS = ROOT / "forts-basis.js"
FORTS_BASIS_CSS = ROOT / "forts-basis.css"
YARDENI_JS = ROOT / "yardeni-macro.js"
YARDENI_CSS = ROOT / "yardeni-macro.css"
MASTERS_JS = ROOT / "masters-rf.js"
MASTERS_CSS = ROOT / "masters-rf.css"
MACRO_PULSE_JS = ROOT / "macro-pulse.js"
MACRO_PULSE_CSS = ROOT / "macro-pulse.css"
FINANCIAL_VELOCITY_JS = ROOT / "financial-velocity.js"
FINANCIAL_VELOCITY_CSS = ROOT / "financial-velocity.css"
DALIO_JS = ROOT / "dalio-matrix.js"
DALIO_CSS = ROOT / "dalio-matrix.css"
WYCKOFF_JS = ROOT / "wyckoff.js"
WYCKOFF_CSS = ROOT / "wyckoff.css"
MINERVINI_JS = ROOT / "minervini.js"
MINERVINI_CSS = ROOT / "minervini.css"
ROWLAND_JS = ROOT / "rowland.js"
ROWLAND_CSS = ROOT / "rowland.css"
CANDLE_TIERS_JS = ROOT / "candle-tiers.js"
STRUCTURE_MARKUP_JS = ROOT / "structure-markup.js"
TIME_ALIGN_JS = ROOT / "time-align.js"
SERIES_RESOLVER_JS = ROOT / "series-resolver.js"
CHART_LAB_JS = ROOT / "chart-lab.js"
CHART_LAB_CSS = ROOT / "chart-lab.css"
PIVOTS_JS = ROOT / "pivots.js"
PIVOTS_CSS = ROOT / "pivots.css"
ALMANAC_PUBLISH_JS = ROOT / "almanac-publish.js"
ALMANAC_PUBLISH_CSS = ROOT / "almanac-publish.css"
SITE_META_JS = ROOT / "site-meta.js"
SITE_META_CSS = ROOT / "site-meta.css"
SVG_LUPA_JS = ROOT / "svg-lupa.js"
SVG_LUPA_CSS = ROOT / "svg-lupa.css"

# RRG Multi-TF Confluence — 9 отраслей МОЕХ vs IMOEX (аналог IRUS на TV).
RRG_SECTORS = (
    ("MOEXOG", "OG", "Нефть и газ"),
    ("MOEXFN", "FN", "Финансы"),
    ("MOEXMM", "MM", "Металлы и добыча"),
    ("MOEXCN", "CN", "Потребительский"),
    ("MOEXTL", "TL", "Телеком"),
    ("MOEXCH", "CH", "Химия и нефтехимия"),
    ("MOEXEU", "EU", "Электроэнергетика"),
    ("MOEXTN", "TN", "Транспорт"),
    ("MOEXIT", "IT", "IT"),
)
# Провал внутрь сектора: акции vs индекс сектора (бенчмарк = код сектора).
RRG_SECTOR_STOCKS: dict[str, tuple[tuple[str, str, str], ...]] = {
    "MOEXOG": (
        ("LKOH", "LKOH", "Лукойл"),
        ("ROSN", "ROSN", "Роснефть"),
        ("GAZP", "GAZP", "Газпром"),
        ("NVTK", "NVTK", "Новатэк"),
        ("SIBN", "SIBN", "Газпром нефть"),
        ("SURG", "SURG", "Сургутнефтегаз"),
    ),
    "MOEXFN": (
        ("SBER", "SBER", "Сбер"),
        ("SBERP", "SBERP", "Сбер-п"),
        ("VTBR", "VTBR", "ВТБ"),
        ("T", "T", "Т-Технологии"),
        ("MOEX", "MOEX", "Мосбиржа"),
    ),
    "MOEXMM": (
        ("GMKN", "GMKN", "Норникель"),
        ("CHMF", "CHMF", "Северсталь"),
        ("NLMK", "NLMK", "НЛМК"),
        ("MAGN", "MAGN", "ММК"),
        ("PLZL", "PLZL", "Полюс"),
        ("ALRS", "ALRS", "АЛРОСА"),
        ("RUAL", "RUAL", "РУСАЛ"),
        ("MTLR", "MTLR", "Мечел"),
    ),
    "MOEXCN": (
        ("MGNT", "MGNT", "Магнит"),
        ("FIVE", "FIVE", "X5"),
        ("MVID", "MVID", "М.Видео"),
        ("BELU", "BELU", "НоваБев"),
    ),
    "MOEXTL": (
        ("MTSS", "MTSS", "МТС"),
        ("RTKM", "RTKM", "Ростелеком"),
        ("RTKMP", "RTKMP", "Ростелеком-п"),
    ),
    "MOEXCH": (
        ("PHOR", "PHOR", "ФосАгро"),
        ("AKRN", "AKRN", "Акрон"),
        ("ENPG", "ENPG", "ЭН+"),
    ),
    "MOEXEU": (
        ("IRAO", "IRAO", "Интер РАО"),
        ("HYDR", "HYDR", "РусГидро"),
        ("FEES", "FEES", "ФСК-Россети"),
        ("UPRO", "UPRO", "Юнипро"),
        ("OGKB", "OGKB", "ОГК-2"),
    ),
    "MOEXTN": (
        ("AFLT", "AFLT", "Аэрофлот"),
        ("NMTP", "NMTP", "НМТП"),
        ("FLOT", "FLOT", "Совкомфлот"),
        ("TRNFP", "TRNFP", "Транснефть-п"),
    ),
    "MOEXIT": (
        ("YDEX", "YDEX", "Яндекс"),
        ("OZON", "OZON", "Ozon"),
        ("POSI", "POSI", "Positive"),
        ("VKCO", "VKCO", "VK"),
        ("HEAD", "HEAD", "HeadHunter"),
        ("ASTR", "ASTR", "Астра"),
        ("DIAS", "DIAS", "Диасофт"),
    ),
}
RRG_BENCHMARK = "IMOEX"
RRG_MAX_DAYS = 1600


def now_msk() -> datetime:
    try:
        from zoneinfo import ZoneInfo

        return datetime.now(ZoneInfo("Europe/Moscow"))
    except Exception:  # noqa: BLE001
        return datetime.now()


def read_csv(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def write_csv(path: Path, columns: list[str], rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow({key: "" if row.get(key) is None else row.get(key) for key in columns})
EVENTS = ROOT / "data" / "radar_events.csv"
PS_HISTORY = ROOT / "almanac_ps_history.md"
REPORTS = ROOT / "reports"
ALMANAC = ROOT / "almanac"
NARRATIVE = ROOT / "data" / "narrative"
FINRADAR = ROOT / "data" / "finradar"
BONDS_CSV = ROOT / "data" / "bonds_tuesday_latest.csv"
PS_CSV = ROOT / "data" / "ps_screener_latest.csv"
PS_FLOOR = ROOT / "data" / "ps_floor.json"
MACRO_MD = ROOT / "data" / "macro_ofz_latest.md"
LWC_VENDOR = Path(__file__).resolve().parent / "vendor" / "lightweight-charts.standalone.production.js"
CANDLES_EXTRA = CLEAN / "candles_extra_daily.csv"
ASSET_RACE_CSV = CLEAN / "asset_race_daily.csv"
ASSET_RACE_START = "2024-07-31"
# Акции РФ (канон кнопки) + алиасы ISS, если тикер переименован/не торгуется.
EQUITY_UNIVERSE = (
    "SBER", "SBERP", "GAZP", "LKOH", "ROSN", "NVTK", "GMKN", "PLZL", "YDEX", "T",
    "TATN", "TATNP", "SURG", "SNGSP", "CHMF", "NLMK", "MAGN", "ALRS", "MOEX", "VTBR",
    "OZON", "HEAD", "RUAL", "MTSS", "RTKM", "RTKMP", "IRAO", "HYDR", "FEES", "RASP",
    "MTLR", "AFLT", "PIKK", "SMLT", "LSRG", "PHOR", "AKRN", "FLOT", "NMTP", "TRNFP",
    "BANEP", "BANE", "SIBN", "POSI", "ASTR", "DIAS", "SOFL", "VKCO", "MVID", "LENT",
    "FIVE", "MGNT", "BELU", "ENPG", "UPRO", "OGKB", "TGKA", "MSNG",
)
TICKER_FETCH_ALIASES = {
    "FIVE": ("FIVE", "X5"),
    "SURG": ("SURG", "SNGS"),
    # Нефть BR на FORTS — вечный тикер пустой; фронт-месяц + соседние (код меняется).
    "BR": ("BRF7", "BRG7", "BRH7", "BRJ7", "BRK7", "BRM7", "BRN7", "BR", "BRZ7", "BRZ6"),
    # Платина/палладий: вечные PLTRUBF/PLDRUBF на ISS пустые, рублёвый TOM живой.
    "PLTRUBF": ("PLTRUBF", "PLTRUB_TOM", "PLT", "PLTm", "PLTF7", "PLTG7", "PLTH7"),
    "PLDRUBF": ("PLDRUBF", "PLDRUB_TOM", "PLD", "PLDm", "PLDF7", "PLDG7", "PLDH7"),
    # Образец терминала подписывает RGBITR10Y; SECID на ISS — RUGBITR10Y.
    "RGBITR10Y": ("RGBITR10Y", "RUGBITR10Y"),
}
INDEX_UNIVERSE = ("IMOEX", "RGBI", "RGBITR", "RGBITR10Y", "RVI")
# Полная история OHLC без обрезки ~1г (дневной индекс гос. облигаций 10Y).
FULL_HISTORY_TICKERS = frozenset({"RGBITR10Y"})
METAL_UNIVERSE = ("GLDRUBF", "SLVRUBF", "PLTRUBF", "PLDRUBF")
FX_UNIVERSE = ("USDRUBF", "CNYRUBF")
OIL_UNIVERSE = ("BR",)
TICKER_ORDER = tuple(
    dict.fromkeys(
        list(EQUITY_UNIVERSE)
        + list(INDEX_UNIVERSE)
        + list(METAL_UNIVERSE)
        + list(FX_UNIVERSE)
        + list(OIL_UNIVERSE)
    )
)
TICKER_GROUPS = {
    "equities": {"label": f"Все {len(EQUITY_UNIVERSE)} Акции", "tickers": list(EQUITY_UNIVERSE)},
    "indices": {"label": "Индексы", "tickers": list(INDEX_UNIVERSE)},
    "metals": {"label": "Драгметаллы", "tickers": list(METAL_UNIVERSE)},
    "fx": {"label": "Валюта", "tickers": list(FX_UNIVERSE)},
    "oil": {"label": "Нефть", "tickers": list(OIL_UNIVERSE)},
}
SECTOR_INDICES = (
    ("MOEXOG", "Нефтегаз"),
    ("MOEXMM", "Металлы и добыча"),
    ("MOEXFN", "Финансы"),
    ("MOEXCN", "Потребительский"),
    ("MOEXCH", "Химия"),
    ("MOEXEU", "Энергетика"),
    ("MOEXTN", "Транспорт"),
    ("MOEX10", "MOEX10"),
)
# ─── Legacy Stovall Sector Rotation (прежняя логика терминала) ───────────────
# 9 активных отраслей Стовалла (MOEXTL застыл 19.03.2026 — не используем).
STOVALL_SECTORS = (
    ("MOEXOG", "Нефтегаз"),
    ("MOEXFN", "Финансы"),
    ("MOEXMM", "Металлы и добыча"),
    ("MOEXIT", "ИТ и телеком"),
    ("MOEXTN", "Транспорт"),
    ("MOEXRE", "Недвижимость"),
    ("MOEXCN", "Потребительский"),
    ("MOEXEU", "Электроэнергетика"),
    ("MOEXCH", "Химия и нефтехимия"),
)
STOVALL_HORIZONS = {
    "tactical": {"label": "Тактика 20/10", "rs": 20, "mom": 10},
    "cycle": {"label": "Цикл 60/30", "rs": 60, "mom": 30},
    "long": {"label": "Долгосрок 120/60", "rs": 120, "mom": 60},
}
# Макро-бонус фазы: кто обычно лидирует у Стовалла / на рублевой ставке.
STOVALL_PHASE_BONUS = {
    "ПИК СТАВКИ": {"MOEXEU": 1.0, "MOEXCN": 0.8, "MOEXFN": 0.4},
    "РАННЯЯ ЭКСПАНСИЯ": {"MOEXFN": 1.0, "MOEXRE": 1.0, "MOEXIT": 0.8, "MOEXCN": 0.6, "MOEXTN": 0.4},
    "СРЕДНЯЯ ЭКСПАНСИЯ": {"MOEXTN": 1.0, "MOEXMM": 0.9, "MOEXCH": 0.8, "MOEXIT": 0.5, "MOEXOG": 0.4},
    "ПОЗДНЯЯ ЭКСПАНСИЯ": {"MOEXOG": 1.0, "MOEXCH": 0.8, "MOEXEU": 0.7, "MOEXMM": 0.5},
    "РАННЯЯ КОНТРАКЦИЯ": {"MOEXEU": 1.0, "MOEXCN": 0.9, "MOEXIT": 0.4},
    "СРЕДНЯЯ КОНТРАКЦИЯ": {"MOEXEU": 1.0, "MOEXCN": 0.9, "MOEXIT": 0.5, "MOEXCH": 0.3},
    "ПОЗДНЯЯ КОНТРАКЦИЯ": {"MOEXFN": 0.9, "MOEXRE": 0.8, "MOEXIT": 0.6, "MOEXCN": 0.5},
}
# Бонус направления RUSFAR: выигрывают от снижения / повышения ставки.
STOVALL_RATE_BONUS = {
    "СНИЖЕНИЕ": {"MOEXRE": 0.8, "MOEXFN": 0.7, "MOEXIT": 0.5, "MOEXCN": 0.3, "MOEXTN": 0.2},
    "ПОВЫШЕНИЕ": {"MOEXOG": 0.6, "MOEXMM": 0.5, "MOEXCH": 0.4, "MOEXEU": 0.3, "MOEXFN": 0.2},
    "ПЛАТО": {},
}

# ─── Новая стратегия: Sector Rotation MOEX v1.0 (Pine-скрипт) ────────────────
# Бенчмарк IRUS на TV ≈ широкий рынок; в ISS берём IMOEX.
SR_MOEX_BENCHMARK = "IMOEX"
SR_MOEX_SECTORS = (
    ("MOEXOG", "RUSOG", "Нефтегаз", "LKOH/ROSN/GAZP"),
    ("MOEXFN", "RUSFN", "Финансы", "SBER/VTBR/TCSG"),
    ("MOEXMM", "RUSMM", "Металлы", "GMKN/CHMF/NLMK"),
    ("MOEXIT", "RUSIT", "IT", "YDEX/OZON/POSI"),
    ("MOEXTN", "RUSTN", "Транспорт", "AFLT/FLOT/NMTP"),
    ("MOEXRE", "MERETR", "Девелопмент", "PIKK/SMLT/LSRG"),
    ("MOEXCN", "RUSCN", "Потребсектор", "MGNT/X5/LENT"),
    ("MOEXEU", "RUSEU", "Электроэн.", "IRAO/HYDR/FEES"),
    ("MOEXCH", "RUSCH", "Химия", "PHOR/AKRN/NKNC"),
    ("MOEXTL", "RUSTL", "Телеком", "MTSS/RTKM"),
)
SR_MOEX_HORIZONS = {
    "tactical": {"label": "Тактика (20/10)", "rs": 20, "mom": 10, "accel": 5, "zs": 60},
    "cycle": {"label": "Цикл (60/30)", "rs": 60, "mom": 30, "accel": 10, "zs": 252},
    "long": {"label": "Долгосрок (120/60)", "rs": 120, "mom": 60, "accel": 20, "zs": 252},
    "invest": {"label": "Инвест 2-3 года (252/126)", "rs": 252, "mom": 126, "accel": 30, "zs": 504},
}
SR_MOEX_PHASE_BONUS = {
    "РАННЯЯ ЭКСПАНСИЯ": {"MOEXIT": 1.0, "MOEXTN": 1.0, "MOEXRE": 1.0, "MOEXFN": 0.5},
    "СРЕДНЯЯ ЭКСПАНСИЯ": {"MOEXRE": 1.0, "MOEXCN": 1.0, "MOEXIT": 0.5, "MOEXFN": 0.5},
    "ПОЗДНЯЯ ЭКСПАНСИЯ": {"MOEXOG": 1.0, "MOEXMM": 1.0, "MOEXCH": 1.0},
    "РАННЯЯ КОНТРАКЦИЯ": {"MOEXCN": 1.0, "MOEXEU": 1.0, "MOEXTL": 1.0},
    "СРЕДНЯЯ КОНТРАКЦИЯ": {"MOEXEU": 1.0, "MOEXTL": 1.0, "MOEXCN": 0.5},
    "ПОЗДНЯЯ КОНТРАКЦИЯ": {"MOEXFN": 1.0, "MOEXCN": 1.0},
    "ПИК СТАВКИ": {"MOEXFN": 0.8},
    "БОКОВИК": {},
    "НЕТ ДАННЫХ": {},
}
SR_MOEX_RATE_BONUS_CUT = {
    "СНИЖЕНИЕ": {"MOEXRE": 1.5, "MOEXIT": 0.8, "MOEXFN": 0.6, "MOEXCN": 0.4, "MOEXEU": -0.5},
    "ПОВЫШЕНИЕ": {"MOEXRE": -1.5, "MOEXIT": -0.6, "MOEXEU": 0.8, "MOEXCN": 0.4, "MOEXTL": 0.3},
}
SR_MOEX_PHASE_RECO = {
    "РАННЯЯ ЭКСПАНСИЯ": "BUY: IT + ТРАНСПОРТ + ДЕВЕЛОПМЕНТ | FIX: КОММУНАЛКА",
    "СРЕДНЯЯ ЭКСПАНСИЯ": "BUY: ДЕВЕЛОПМЕНТ + ПОТРЕБСЕКТОР | HOLD: IT",
    "ПОЗДНЯЯ ЭКСПАНСИЯ": "BUY: НЕФТЕГАЗ + МЕТАЛЛЫ + ХИМИЯ | FIX: ДЕВЕЛОПМЕНТ",
    "РАННЯЯ КОНТРАКЦИЯ": "BUY: ПОТРЕБ + КОММУНАЛКА | SELL: МЕТАЛЛЫ, ТРАНСПОРТ",
    "СРЕДНЯЯ КОНТРАКЦИЯ": "DEFENSIVE: КОММУНАЛКА + ТЕЛЕКОМ | CASH+ОФЗ-ИН",
    "ПОЗДНЯЯ КОНТРАКЦИЯ": "BUY: ФИНАНСЫ (готовимся к развороту) | DEFENSIVE: КОММУНАЛКА",
    "ПИК СТАВКИ": "BARBELL: ДЛИННЫЕ ОФЗ + ЛИНКЕРЫ | НЕ ПОКУПАТЬ АКЦИИ ЦИКЛИЧНЫЕ",
    "БОКОВИК": (
        "Ставка почти не движется (плато) — фазового макро-бонуса нет. "
        "Смотрите топ Score с +избытком к IMOEX слева; "
        "при старте снижения ставки обычно выигрывают девелопмент / IT / финансы."
    ),
    "НЕТ ДАННЫХ": "Нет ряда RUSFAR для фазы",
}
ROTATION_CSV = CLEAN / "indices_rotation_daily.csv"
FRACTIONS = (
    ("MOEXOG", "IMOEX", "Нефтегаз / IMOEX"),
    ("MOEXMM", "IMOEX", "Металлы / IMOEX"),
    ("MOEXFN", "IMOEX", "Финансы / IMOEX"),
    ("MOEXCN", "IMOEX", "Потреб / IMOEX"),
    ("MOEXCH", "IMOEX", "Химия / IMOEX"),
    ("MOEXEU", "IMOEX", "Энергетика / IMOEX"),
    ("MOEXTN", "IMOEX", "Транспорт / IMOEX"),
    ("IMOEX", "RGBITR", "IMOEX / RGBITR"),
    ("RGBITR", "RGBI", "RGBITR / RGBI"),
    ("MOEX10", "IMOEX", "MOEX10 / IMOEX"),
)


def _num(value):
    if value in (None, ""):
        return None
    text = str(value).strip().replace("\u00a0", "").replace(" ", "").replace(",", ".")
    try:
        return float(text)
    except ValueError:
        return None


def _fmt(value, digits=2):
    number = _num(value) if not isinstance(value, (int, float)) else value
    if number is None:
        return "нет"
    return f"{float(number):.{digits}f}"


def _pct(value, digits=2):
    number = _num(value) if not isinstance(value, (int, float)) else value
    if number is None:
        return "нет"
    sign = "+" if number > 0 else ""
    return f"{sign}{float(number):.{digits}f}%"


def _json_blob(payload) -> str:
    return json.dumps(payload, ensure_ascii=False).replace("<", "\\u003c")


def _is_index_series_name(name: str) -> bool:
    if not name:
        return False
    # Акция «MOEX» (МосБиржа) — не индексный ряд, несмотря на префикс.
    if name in EQUITY_UNIVERSE:
        return False
    if name in INDEX_UNIVERSE or name in FULL_HISTORY_TICKERS:
        return True
    if name.startswith("MOEX") or name.startswith("RUGBITR") or name in {
        "RGBI", "RGBITR", "RGBITR10Y", "RVI", "RTSI", "RUSFAR", "RUGBITR10Y",
    }:
        return True
    return any(name == code for code, _label in SECTOR_INDICES) or any(
        name == code for code, _label in STOVALL_SECTORS
    )


def _is_forts_secid(secid: str) -> bool:
    """FORTS: вечные металлы/FX/нефть и их месячные алиасы (BRF7, …)."""
    if secid in METAL_UNIVERSE or secid in FX_UNIVERSE or secid in OIL_UNIVERSE:
        return True
    for canon in (*METAL_UNIVERSE, *FX_UNIVERSE, *OIL_UNIVERSE):
        if secid in TICKER_FETCH_ALIASES.get(canon, ()):
            return True
    return False


def load_index_series() -> dict[str, dict[str, float]]:
    series: dict[str, dict[str, float]] = defaultdict(dict)
    for path in (CLEAN / "indices_daily.csv", ROTATION_CSV):
        for row in read_csv(path):
            name = row.get("index") or ""
            stamp = row.get("date") or ""
            close = _num(row.get("close"))
            if name and stamp and close is not None:
                series[name][stamp] = close
    # Overlay ISS candle cache so KPI/rotation track ensure_iss_candles,
    # not only the slower indices_daily.csv path from GHA.
    if CANDLES_EXTRA.exists():
        for row in read_csv(CANDLES_EXTRA):
            name = row.get("ticker") or ""
            if not _is_index_series_name(name):
                continue
            stamp = row.get("date") or ""
            close = _num(row.get("close"))
            if name and stamp and close is not None:
                series[name][stamp] = close
    return series


def _zscores(values: list[float | None]) -> list[float | None]:
    present = [v for v in values if v is not None]
    if len(present) < 2:
        return [0.0 if v is not None else None for v in values]
    mean = sum(present) / len(present)
    var = sum((v - mean) ** 2 for v in present) / len(present)
    std = var ** 0.5
    if std < 1e-12:
        return [0.0 if v is not None else None for v in values]
    return [None if v is None else (v - mean) / std for v in values]


def _session_return(series: dict[str, float], sessions: int) -> float | None:
    return ret_n(series, sessions)


def classify_rusfar_cycle(rusfar: dict[str, float]) -> dict:
    """Legacy-фаза RUSFAR для прежней модели Стовалла."""
    dates = sorted(rusfar)
    if len(dates) < 60:
        return {
            "asof": dates[-1] if dates else None,
            "rate": rusfar.get(dates[-1]) if dates else None,
            "cycle_pos": None,
            "delta_60": None,
            "delta_dir": "нет ряда",
            "phase": "нет ряда",
            "corridor_low": None,
            "corridor_high": None,
            "window_days": 0,
            "favored": [],
        }
    asof = dates[-1]
    rate = rusfar[asof]
    window = dates[-min(len(dates), 504) :]
    lows = [rusfar[d] for d in window]
    lo, hi = min(lows), max(lows)
    cycle_pos = 0.5 if hi <= lo else (rate - lo) / (hi - lo)
    prev_idx = max(0, len(dates) - 1 - 60)
    prev_rate = rusfar[dates[prev_idx]]
    delta_60 = rate - prev_rate
    if abs(delta_60) < 0.15:
        delta_dir = "ПЛАТО"
    elif delta_60 < 0:
        delta_dir = "СНИЖЕНИЕ"
    else:
        delta_dir = "ПОВЫШЕНИЕ"
    if cycle_pos >= 0.85 and delta_dir in ("ПЛАТО", "СНИЖЕНИЕ"):
        phase = "ПИК СТАВКИ"
    elif delta_dir == "ПОВЫШЕНИЕ":
        if cycle_pos < 0.35:
            phase = "РАННЯЯ КОНТРАКЦИЯ"
        elif cycle_pos < 0.70:
            phase = "СРЕДНЯЯ КОНТРАКЦИЯ"
        else:
            phase = "ПОЗДНЯЯ КОНТРАКЦИЯ"
    elif delta_dir == "СНИЖЕНИЕ":
        if cycle_pos >= 0.70:
            phase = "РАННЯЯ ЭКСПАНСИЯ"
        elif cycle_pos >= 0.35:
            phase = "СРЕДНЯЯ ЭКСПАНСИЯ"
        else:
            phase = "ПОЗДНЯЯ ЭКСПАНСИЯ"
    else:
        if cycle_pos >= 0.70:
            phase = "ПОЗДНЯЯ КОНТРАКЦИЯ"
        elif cycle_pos <= 0.30:
            phase = "ПОЗДНЯЯ ЭКСПАНСИЯ"
        else:
            phase = "СРЕДНЯЯ ЭКСПАНСИЯ"
    favored_map = STOVALL_PHASE_BONUS.get(phase, {})
    favored = [code for code, _ in sorted(favored_map.items(), key=lambda item: -item[1])]
    return {
        "asof": asof,
        "rate": rate,
        "cycle_pos": cycle_pos,
        "delta_60": delta_60,
        "delta_dir": delta_dir,
        "phase": phase,
        "corridor_low": lo,
        "corridor_high": hi,
        "window_days": len(window),
        "favored": favored,
    }


def build_stovall_rotation(series: dict[str, dict[str, float]]) -> dict:
    """Прежняя Sector Rotation · Стовалл + RUSFAR (кросс-секционные Z)."""
    cycle = classify_rusfar_cycle(series.get("RUSFAR", {}))
    imoex = series.get("IMOEX", {})
    phase = cycle.get("phase") or ""
    delta_dir = cycle.get("delta_dir") or ""
    title_by = {code: title for code, title in STOVALL_SECTORS}
    favored_codes = cycle.get("favored") or []
    favored_titles = [title_by.get(code, code) for code in favored_codes]
    cycle["favored_titles"] = favored_titles
    if favored_titles:
        cycle["favored_note"] = ", ".join(favored_titles[:4])
    elif delta_dir == "ПЛАТО":
        cut = STOVALL_RATE_BONUS.get("СНИЖЕНИЕ", {})
        if_cut = [
            title_by.get(code, code)
            for code, bonus in sorted(cut.items(), key=lambda item: -item[1])
            if float(bonus) > 0
        ][:3]
        cycle["if_cut_favored"] = if_cut
        cycle["favored_note"] = (
            "нет — ставка в плато, бонус не раздаём"
            + (f"; при снижении: {', '.join(if_cut)}" if if_cut else "")
        )
        cycle["recommendation"] = (
            "Плато RUSFAR: фазового бонуса нет. Смотрите топ Score; "
            "при старте снижения обычно сильнее девелопмент / финансы / IT."
        )
    else:
        cycle["favored_note"] = "нет макро-бонуса для этой фазы"
    if not cycle.get("recommendation") and favored_titles:
        cycle["recommendation"] = f"Фаза «{phase}»: фокус {', '.join(favored_titles[:3])}"
    phase_bonus_map = STOVALL_PHASE_BONUS.get(phase, {})
    rate_bonus_map = STOVALL_RATE_BONUS.get(delta_dir, {})
    horizons_out: dict[str, list[dict]] = {}
    for key, cfg in STOVALL_HORIZONS.items():
        rs_n = cfg["rs"]
        mom_n = cfg["mom"]
        raw_rows = []
        for code, title in STOVALL_SECTORS:
            own = series.get(code, {})
            sec_ret = _session_return(own, rs_n)
            imx_ret = _session_return(imoex, rs_n)
            rs = None if sec_ret is None or imx_ret is None else sec_ret - imx_ret
            mom = _session_return(own, mom_n)
            mom_prev = None
            dates = sorted(own)
            if len(dates) > mom_n * 2:
                truncated = {d: own[d] for d in dates[: -(mom_n)]}
                mom_prev = _session_return(truncated, mom_n)
            accel = None if mom is None or mom_prev is None else mom - mom_prev
            raw_rows.append(
                {
                    "code": code,
                    "title": title,
                    "rs": rs,
                    "momentum": mom,
                    "acceleration": accel,
                    "close": own.get(dates[-1]) if dates else None,
                    "asof": dates[-1] if dates else None,
                    "rate_bonus": float(rate_bonus_map.get(code, 0.0)),
                    "phase_bonus": float(phase_bonus_map.get(code, 0.0)),
                }
            )
        z_rs = _zscores([row["rs"] for row in raw_rows])
        z_mom = _zscores([row["momentum"] for row in raw_rows])
        z_acc = _zscores([row["acceleration"] for row in raw_rows])
        scored = []
        for i, row in enumerate(raw_rows):
            if z_rs[i] is None or z_mom[i] is None:
                score = None
            else:
                acc = z_acc[i] if z_acc[i] is not None else 0.0
                score = z_rs[i] + z_mom[i] + 0.5 * acc + row["rate_bonus"] + row["phase_bonus"]
            scored.append(
                {
                    **row,
                    "z_rs": z_rs[i],
                    "z_momentum": z_mom[i],
                    "z_acceleration": z_acc[i],
                    "score": score,
                    "macro_boost": bool(row["rate_bonus"] or row["phase_bonus"]),
                    "boost_note": (
                        (
                            (f"фаза +{row['phase_bonus']:.1f}" if row["phase_bonus"] else "")
                            + (" · " if row["phase_bonus"] and row["rate_bonus"] else "")
                            + (f"ставка +{row['rate_bonus']:.1f}" if row["rate_bonus"] else "")
                        )
                        or "без макро-бонуса"
                    ),
                }
            )
        scored.sort(key=lambda item: (item["score"] is None, -(item["score"] or 0.0)))
        stocks_map = {code: stocks for code, _alias, _title, stocks in SR_MOEX_SECTORS}
        alias_map = {code: alias for code, alias, _title, _stocks in SR_MOEX_SECTORS}
        for rank, row in enumerate(scored, start=1):
            row["rank"] = rank
            row["signal"] = _signal_for_rank(rank - 1)
            row["top_stocks"] = stocks_map.get(row["code"], "")
            row["alias"] = alias_map.get(row["code"], row["code"])
        horizons_out[key] = scored
    return {
        "model": "Sector Rotation MOEX · Стовалл + RUSFAR",
        "cycle": cycle,
        "horizons": {
            key: {
                "label": STOVALL_HORIZONS[key]["label"],
                "rs": STOVALL_HORIZONS[key]["rs"],
                "mom": STOVALL_HORIZONS[key]["mom"],
                "rows": rows,
                "top3": [
                    {
                        "code": row["code"],
                        "title": row["title"],
                        "alias": row.get("alias") or row["code"],
                        "top_stocks": row.get("top_stocks") or "",
                        "score": row.get("score"),
                    }
                    for row in rows[:3]
                    if row.get("score") is not None
                ],
            }
            for key, rows in horizons_out.items()
        },
        "default_horizon": "cycle",
        "note": "Score = Z(RS) + Z(Momentum) + 0.5·Z(Acceleration) + бонус RUSFAR + бонус фазы. MOEXTL исключён.",
    }


def _sma_last(values: list[float], length: int) -> float | None:
    if length <= 0 or len(values) < length:
        return None
    window = values[-length:]
    return sum(window) / length


def _stdev_last(values: list[float], length: int) -> float | None:
    if length <= 1 or len(values) < length:
        return None
    window = values[-length:]
    mean = sum(window) / length
    var = sum((v - mean) ** 2 for v in window) / length
    return var ** 0.5


def _z_last(values: list[float | None], length: int) -> float | None:
    clean = [v for v in values if v is not None]
    if len(clean) < length:
        return None
    window = clean[-length:]
    val = window[-1]
    avg = sum(window) / length
    sd = _stdev_last(window, length)
    if sd is None or sd <= 1e-12:
        return 0.0
    return (val - avg) / sd


def _align_pair(
    left: dict[str, float], right: dict[str, float]
) -> tuple[list[str], list[float], list[float]]:
    dates = sorted(set(left) & set(right))
    return dates, [left[d] for d in dates], [right[d] for d in dates]


def _signal_for_rank(rank0: int) -> str:
    if rank0 == 0:
        return "BUY+"
    if rank0 in (1, 2):
        return "BUY"
    if rank0 in (7, 8):
        return "SELL"
    if rank0 >= 9:
        return "SELL+"
    return "HOLD"


def classify_rusfar_cycle_sr_moex(rusfar: dict[str, float]) -> dict:
    """Фаза денежного цикла как в Pine SR MOEX v1.0 (RUSFAR)."""
    dates = sorted(rusfar)
    empty = {
        "asof": dates[-1] if dates else None,
        "rate": rusfar.get(dates[-1]) if dates else None,
        "rate_60d": None,
        "cycle_pos": None,
        "delta_60": None,
        "delta_pct_60": None,
        "delta_dir": "НЕТ ДАННЫХ",
        "phase": "НЕТ ДАННЫХ",
        "corridor_low": None,
        "corridor_high": None,
        "rate_max_2y": None,
        "rate_min_3y": None,
        "window_days": 0,
        "favored": [],
        "recommendation": SR_MOEX_PHASE_RECO["НЕТ ДАННЫХ"],
        "curve": {},
    }
    if len(dates) < 60:
        return empty
    asof = dates[-1]
    rate = rusfar[asof]
    idx60 = max(0, len(dates) - 1 - 60)
    rate_60d = rusfar[dates[idx60]]
    delta_60 = rate - rate_60d
    delta_pct_60 = (delta_60 / rate_60d * 100.0) if rate_60d else 0.0
    if delta_60 < -0.1:
        delta_dir = "СНИЖЕНИЕ"
    elif delta_60 > 0.1:
        delta_dir = "ПОВЫШЕНИЕ"
    else:
        delta_dir = "ПЛАТО"
    win_2y = dates[-min(len(dates), 504) :]
    win_3y = dates[-min(len(dates), 756) :]
    rate_max_2y = max(rusfar[d] for d in win_2y)
    rate_min_3y = min(rusfar[d] for d in win_3y)
    span = rate_max_2y - rate_min_3y
    cycle_pos = 0.5 if span <= 0 else (rate - rate_min_3y) / span
    if cycle_pos > 0.85 and delta_dir == "ПЛАТО":
        phase = "ПИК СТАВКИ"
    elif cycle_pos > 0.60 and delta_dir == "СНИЖЕНИЕ":
        phase = "РАННЯЯ ЭКСПАНСИЯ"
    elif cycle_pos > 0.30 and delta_dir == "СНИЖЕНИЕ":
        phase = "СРЕДНЯЯ ЭКСПАНСИЯ"
    elif cycle_pos <= 0.30 and delta_dir == "СНИЖЕНИЕ":
        phase = "ПОЗДНЯЯ ЭКСПАНСИЯ"
    elif cycle_pos < 0.30 and delta_dir == "ПОВЫШЕНИЕ":
        phase = "РАННЯЯ КОНТРАКЦИЯ"
    elif cycle_pos < 0.60 and delta_dir == "ПОВЫШЕНИЕ":
        phase = "СРЕДНЯЯ КОНТРАКЦИЯ"
    elif cycle_pos >= 0.60 and delta_dir == "ПОВЫШЕНИЕ":
        phase = "ПОЗДНЯЯ КОНТРАКЦИЯ"
    else:
        phase = "БОКОВИК"
    favored_map = SR_MOEX_PHASE_BONUS.get(phase, {})
    alias = {code: alias for code, alias, _title, _stocks in SR_MOEX_SECTORS}
    title_by = {code: title for code, _alias, title, _stocks in SR_MOEX_SECTORS}
    favored = [
        alias.get(code, code)
        for code, _ in sorted(favored_map.items(), key=lambda item: -item[1])
    ]
    favored_titles = [
        title_by.get(code, alias.get(code, code))
        for code, _ in sorted(favored_map.items(), key=lambda item: -item[1])
    ]
    # Подсказка «если ставка пойдёт вниз» — полезна при БОКОВИК/ПЛАТО без фазового бонуса.
    cut_map = SR_MOEX_RATE_BONUS_CUT.get("СНИЖЕНИЕ", {})
    if_cut = [
        title_by.get(code, alias.get(code, code))
        for code, bonus in sorted(cut_map.items(), key=lambda item: -item[1])
        if float(bonus) > 0
    ][:3]
    if favored_titles:
        favored_note = ", ".join(favored_titles[:4])
    elif phase == "БОКОВИК" or delta_dir == "ПЛАТО":
        favored_note = (
            "нет — ставка в плато, бонус не раздаём"
            + (f"; при снижении: {', '.join(if_cut)}" if if_cut else "")
        )
    else:
        favored_note = "нет макро-бонуса для этой фазы"
    idx20 = max(0, len(dates) - 1 - 20)
    rusfar_1m = rusfar[dates[idx20]]
    rusfar_3m = rate_60d
    if rate < rusfar_1m < rusfar_3m:
        curve_shape = "↓ ИНВЕРСИЯ"
        curve_signal = "Рынок ждёт снижение → акции роста"
    elif rate > rusfar_1m > rusfar_3m:
        curve_shape = "↑ ВОСХОДЯЩАЯ"
        curve_signal = "Рынок ждёт повышение → защита"
    else:
        curve_shape = "─ БОКОВИК"
        curve_signal = "Нет чёткого сигнала"
    return {
        "asof": asof,
        "rate": rate,
        "rate_60d": rate_60d,
        "cycle_pos": cycle_pos,
        "delta_60": delta_60,
        "delta_pct_60": delta_pct_60,
        "delta_dir": delta_dir,
        "phase": phase,
        "corridor_low": rate_min_3y,
        "corridor_high": rate_max_2y,
        "rate_max_2y": rate_max_2y,
        "rate_min_3y": rate_min_3y,
        "window_days": len(win_3y),
        "favored": favored,
        "favored_titles": favored_titles,
        "favored_note": favored_note,
        "if_cut_favored": if_cut,
        "recommendation": SR_MOEX_PHASE_RECO.get(phase, SR_MOEX_PHASE_RECO["БОКОВИК"]),
        "curve": {
            "now": rate,
            "m1": rusfar_1m,
            "m3": rusfar_3m,
            "shape": curve_shape,
            "signal": curve_signal,
        },
    }


def _rate_bonus_for_sr_moex(code: str, delta_dir: str, rate_speed: float) -> float:
    if delta_dir == "СНИЖЕНИЕ" and rate_speed < -3:
        return float(SR_MOEX_RATE_BONUS_CUT["СНИЖЕНИЕ"].get(code, 0.0))
    if delta_dir == "ПОВЫШЕНИЕ" and rate_speed > 3:
        return float(SR_MOEX_RATE_BONUS_CUT["ПОВЫШЕНИЕ"].get(code, 0.0))
    return 0.0


def _sector_score_series(
    sec: dict[str, float],
    bench: dict[str, float],
    *,
    rs_p: int,
    mom_p: int,
    accel_lb: int,
    zs_lb: int,
) -> dict[str, float | None]:
    """calc_rs / calc_mom / calc_accel / calc_score на последнем баре (Pine)."""
    dates, sec_v, bench_v = _align_pair(sec, bench)
    if len(dates) < max(rs_p, mom_p) + accel_lb + 2:
        return {
            "rs": None,
            "momentum": None,
            "acceleration": None,
            "z_rs": None,
            "z_momentum": None,
            "z_acceleration": None,
            "base_score": None,
            "asof": dates[-1] if dates else None,
            "close": sec_v[-1] if sec_v else None,
        }
    ratio = [s / b if b else None for s, b in zip(sec_v, bench_v)]
    rs_series: list[float | None] = [None] * len(ratio)
    for i in range(len(ratio)):
        if i + 1 < rs_p or ratio[i] is None:
            continue
        window = ratio[i + 1 - rs_p : i + 1]
        if any(r is None for r in window):
            continue
        sma = sum(window) / rs_p  # type: ignore[arg-type]
        rs_series[i] = ((ratio[i] / sma) - 1.0) * 100.0 if sma else 0.0
    mom_series: list[float | None] = [None] * len(sec_v)
    for i in range(len(sec_v)):
        j = i - mom_p
        if j < 0 or not sec_v[j]:
            continue
        mom_series[i] = (sec_v[i] / sec_v[j] - 1.0) * 100.0
    accel_series: list[float | None] = [None] * len(sec_v)
    for i in range(len(sec_v)):
        if mom_series[i] is None:
            continue
        j = i - accel_lb
        if j < 0 or mom_series[j] is None:
            continue
        accel_series[i] = mom_series[i] - mom_series[j]
    z_rs = _z_last(rs_series, zs_lb)
    z_mom = _z_last(mom_series, zs_lb)
    z_acc = _z_last(accel_series, zs_lb)
    if z_rs is None or z_mom is None:
        base = None
    else:
        base = z_rs + z_mom + 0.5 * (z_acc if z_acc is not None else 0.0)
    return {
        "rs": rs_series[-1],
        "momentum": mom_series[-1],
        "acceleration": accel_series[-1],
        "z_rs": z_rs,
        "z_momentum": z_mom,
        "z_acceleration": z_acc,
        "base_score": base,
        "asof": dates[-1],
        "close": sec_v[-1],
    }


def build_sr_moex_rotation(series: dict[str, dict[str, float]]) -> dict:
    """Новая стратегия Sector Rotation MOEX v1.0 — порт Pine-логики на ISS-ряды."""
    cycle = classify_rusfar_cycle_sr_moex(series.get("RUSFAR", {}))
    bench = series.get(SR_MOEX_BENCHMARK, {})
    phase = cycle.get("phase") or "НЕТ ДАННЫХ"
    delta_dir = cycle.get("delta_dir") or "НЕТ ДАННЫХ"
    rate_speed = float(cycle.get("delta_pct_60") or 0.0)
    phase_bonus_map = SR_MOEX_PHASE_BONUS.get(phase, {})
    horizons_out: dict[str, dict] = {}
    for key, cfg in SR_MOEX_HORIZONS.items():
        scored: list[dict] = []
        for code, alias, title, top_stocks in SR_MOEX_SECTORS:
            own = series.get(code, {})
            metrics = _sector_score_series(
                own,
                bench,
                rs_p=cfg["rs"],
                mom_p=cfg["mom"],
                accel_lb=cfg["accel"],
                zs_lb=cfg["zs"],
            )
            rate_bonus = _rate_bonus_for_sr_moex(code, delta_dir, rate_speed)
            phase_bonus = float(phase_bonus_map.get(code, 0.0))
            base = metrics["base_score"]
            score = None if base is None else base + rate_bonus + phase_bonus
            bench_asof = sorted(bench)[-1] if bench else None
            stale = bool(metrics["asof"] and bench_asof and metrics["asof"] < bench_asof)
            scored.append(
                {
                    "code": code,
                    "alias": alias,
                    "title": title,
                    "top_stocks": top_stocks,
                    "rs": metrics["rs"],
                    "momentum": metrics["momentum"],
                    "acceleration": metrics["acceleration"],
                    "z_rs": metrics["z_rs"],
                    "z_momentum": metrics["z_momentum"],
                    "z_acceleration": metrics["z_acceleration"],
                    "close": metrics["close"],
                    "asof": metrics["asof"],
                    "stale": stale,
                    "rate_bonus": rate_bonus,
                    "phase_bonus": phase_bonus,
                    "score": score,
                    "macro_boost": bool(rate_bonus or phase_bonus),
                    "boost_note": (
                        (
                            (f"фаза {phase_bonus:+.1f}" if phase_bonus else "")
                            + (" · " if phase_bonus and rate_bonus else "")
                            + (f"ставка {rate_bonus:+.1f}" if rate_bonus else "")
                        )
                        or "без макро-бонуса"
                    ),
                }
            )
        scored.sort(key=lambda item: (item["score"] is None, -(item["score"] or 0.0)))
        for rank0, row in enumerate(scored):
            row["rank"] = rank0 + 1
            row["signal"] = _signal_for_rank(rank0)
        top3 = [
            {
                "code": row["code"],
                "title": row["title"],
                "alias": row["alias"],
                "top_stocks": row["top_stocks"],
                "score": row["score"],
            }
            for row in scored[:3]
            if row.get("score") is not None
        ]
        horizons_out[key] = {
            "label": cfg["label"],
            "rs": cfg["rs"],
            "mom": cfg["mom"],
            "accel": cfg["accel"],
            "zs": cfg["zs"],
            "rows": scored,
            "top3": top3,
        }
    return {
        "model": "Sector Rotation MOEX v1.0 · Pine / Стовалл + RS + RUSFAR",
        "version": "1.0",
        "benchmark": SR_MOEX_BENCHMARK,
        "cycle": cycle,
        "horizons": horizons_out,
        "default_horizon": "cycle",
        "note": (
            "Наша стратегия SR MOEX для рынка РФ. "
            "Score = Z(RS)+Z(MOM)+0.5·Z(ACC)+rate_bonus+cycle_bonus. "
            f"RS = (сектор/{SR_MOEX_BENCHMARK}) / SMA − 1. "
            "MOEXTL может быть stale."
        ),
    }


def last_two(series: dict[str, float]) -> tuple[str | None, float | None, float | None, float | None]:
    dates = sorted(series)
    if not dates:
        return None, None, None, None
    last = dates[-1]
    prev = dates[-2] if len(dates) > 1 else None
    last_v = series[last]
    prev_v = series[prev] if prev else None
    day_pct = ((last_v / prev_v) - 1.0) * 100.0 if prev_v else None
    return last, last_v, prev_v, day_pct


def _session_cutoff_date() -> str | None:
    """До вечернего клиринга МСК дневной бар «сегодня» с ISS — ход сессии, не EOD."""
    stamp = now_msk()
    if stamp.hour >= 19:
        return None
    return stamp.date().isoformat()


def last_two_settled(series: dict[str, float]) -> tuple[str | None, float | None, float | None, float | None]:
    cut = _session_cutoff_date()
    if not cut:
        return last_two(series)
    trimmed = {d: v for d, v in series.items() if d < cut}
    return last_two(trimmed) if trimmed else last_two(series)


def _drop_incomplete_session_bars(bars: dict[str, list[dict]]) -> dict[str, list[dict]]:
    cut = _session_cutoff_date()
    if not cut:
        return bars
    out: dict[str, list[dict]] = {}
    for ticker, rows in bars.items():
        kept = [r for r in rows if str(r.get("time") or r.get("date") or "")[:10] != cut]
        out[ticker] = kept if kept else rows
    return out


def ret_n(series: dict[str, float], sessions: int) -> float | None:
    dates = sorted(series)
    if len(dates) <= sessions:
        return None
    a = series[dates[-(sessions + 1)]]
    b = series[dates[-1]]
    if not a:
        return None
    return ((b / a) - 1.0) * 100.0


def direction(value: float | None) -> str:
    if value is None:
        return "нет ряда"
    if value > 0.05:
        return "сильнее"
    if value < -0.05:
        return "слабее"
    return "плоско"


def parse_ps_history() -> list[dict]:
    rows = []
    if not PS_HISTORY.exists():
        return rows
    for line in PS_HISTORY.read_text(encoding="utf-8").splitlines():
        if not line.startswith("|") or "Дата" in line or re.match(r"^\|\s*-+", line):
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if len(cells) < 3:
            continue
        stamp = cells[0]
        if not re.match(r"\d{2}\.\d{2}\.\d{4}", stamp):
            continue
        day, month, year = stamp.split(".")
        iso = f"{year}-{month}-{day}"
        rows.append(
            {
                "date": iso,
                "date_ru": stamp,
                "ps": _num(cells[1]),
                "cap_trn": _num(cells[2]),
                "sales_bn": _num(cells[3]) if len(cells) > 3 else None,
                "note": cells[5] if len(cells) > 5 else (cells[4] if len(cells) > 4 else ""),
            }
        )
    rows.sort(key=lambda item: item["date"])
    return rows


def latest_report() -> Path | None:
    files = sorted(REPORTS.glob("imoex_ps_*.md"))
    return files[-1] if files else None


def parse_ps_report_table(path: Path) -> list[dict]:
    rows = []
    if not path.exists():
        return rows
    text = path.read_text(encoding="utf-8")
    in_table = False
    for line in text.splitlines():
        if line.startswith("| Эмитент"):
            in_table = True
            continue
        if in_table and line.startswith("|---"):
            continue
        if in_table and not line.startswith("|"):
            break
        if not in_table or not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if len(cells) < 6:
            continue
        tickers = re.findall(r"[A-Z0-9]+", cells[1].replace("+", " "))
        rows.append(
            {
                "issuer": cells[0],
                "tickers": cells[1],
                "ticker": tickers[0] if tickers else "",
                "weight_pct": _num(cells[2]),
                "mcap_bn": _num(cells[3]),
                "sales_bn": _num(cells[4]),
                "ps": _num(cells[5]),
                "report": cells[6] if len(cells) > 6 else "",
                "delta_ps": _num(cells[7]) if len(cells) > 7 else None,
                "window": cells[8] if len(cells) > 8 else "",
            }
        )
    return rows


def volume_spike_map(tickers: set[str]) -> dict[str, float | None]:
    if not tickers:
        return {}
    by_ticker: dict[str, list[tuple[str, float]]] = defaultdict(list)
    with (CLEAN / "prices_daily.csv").open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            ticker = row.get("ticker") or ""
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
        last = points[-1][1]
        window = [v for _, v in points[-21:-1]]
        avg = sum(window) / len(window) if window else None
        out[ticker] = (last / avg) if avg else None
    return out


def rs_to_imoex(tickers: set[str], sessions: int = 20) -> dict[str, float | None]:
    series = load_index_series()
    imoex = series.get("IMOEX", {})
    imoex_ret = ret_n(imoex, sessions)
    closes: dict[str, dict[str, float]] = defaultdict(dict)
    with (CLEAN / "prices_daily.csv").open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            ticker = row.get("ticker") or ""
            if ticker not in tickers:
                continue
            close = _num(row.get("close"))
            stamp = row.get("date") or ""
            if stamp and close is not None:
                closes[ticker][stamp] = close
    out: dict[str, float | None] = {}
    for ticker in tickers:
        own = ret_n(closes.get(ticker, {}), sessions)
        if own is None or imoex_ret is None:
            out[ticker] = None
        else:
            out[ticker] = own - imoex_ret
    return out


def ensure_ps_screener() -> list[dict]:
    if PS_CSV.exists():
        return read_csv(PS_CSV)
    report = latest_report()
    rows = parse_ps_report_table(report) if report else []
    tickers = {row["ticker"] for row in rows if row.get("ticker")}
    spikes = volume_spike_map(tickers)
    rs_map = rs_to_imoex(tickers)
    as_of = report.stem.replace("imoex_ps_", "") if report else ""
    material = []
    for row in rows:
        ticker = row.get("ticker") or ""
        material.append(
            {
                "as_of": as_of,
                "issuer": row.get("issuer") or "",
                "tickers": row.get("tickers") or "",
                "ticker": ticker,
                "weight_pct": row.get("weight_pct") if row.get("weight_pct") is not None else "",
                "mcap_bn": row.get("mcap_bn") if row.get("mcap_bn") is not None else "",
                "sales_bn": row.get("sales_bn") if row.get("sales_bn") is not None else "",
                "ps": row.get("ps") if row.get("ps") is not None else "",
                "delta_ps": row.get("delta_ps") if row.get("delta_ps") is not None else "",
                "window": row.get("window") or "",
                "volume_spike": "" if spikes.get(ticker) is None else f"{spikes[ticker]:.4f}",
                "rs_imoex_20": "" if rs_map.get(ticker) is None else f"{rs_map[ticker]:.4f}",
                "report": row.get("report") or "",
            }
        )
    write_csv(
        PS_CSV,
        [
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
        material,
    )
    return material


def build_ps_floor(ps_rows: list[dict]) -> dict:
    """P/S к полу годового ряда. Пол зафиксирован срезом 18.11; точка — последний клиринг."""
    empty = {"as_of_floor": "", "as_of_live": "", "scale": {"lo": -50, "hi": 45}, "band": {"lo": -12, "hi": 5}, "note": "", "papers": []}
    if not PS_FLOOR.exists():
        return empty
    raw = json.loads(PS_FLOOR.read_text(encoding="utf-8"))
    live: dict[str, float] = {}
    as_of = ""
    for row in ps_rows:
        ticker = str(row.get("ticker") or "").upper()
        ps = _num(row.get("ps"))
        if ticker and ps is not None:
            live[ticker] = ps
        if row.get("as_of"):
            as_of = str(row.get("as_of"))
    papers = []
    for item in raw.get("papers") or []:
        floor = _num(item.get("floor"))
        ps_snap = _num(item.get("ps"))
        depth_snap = _num(item.get("depth")) if item.get("depth") is not None else None
        ticker = str(item.get("t") or "").upper()
        ps_live = live.get(ticker)
        ps = ps_live if ps_live is not None else ps_snap
        depth = depth_snap
        if floor not in (None, 0) and ps is not None:
            depth = (ps / floor - 1.0) * 100.0
        papers.append(
            {
                "t": ticker,
                "name": item.get("name") or ticker,
                "basket": item.get("basket") or "imoex",
                "kind": item.get("kind") or "none",
                "note": item.get("note") or "",
                "floor": floor,
                "ps": ps,
                "ps_snap": ps_snap,
                "ps_live": ps_live,
                "depth": depth,
                "depth_snap": depth_snap,
                "y0": item.get("y0"),
                "y1": item.get("y1"),
                "w": _num(item.get("w")) if item.get("w") is not None else None,
            }
        )
    return {
        "as_of_floor": raw.get("as_of") or "",
        "as_of_live": as_of,
        "scale": raw.get("scale") or {"lo": -50, "hi": 45},
        "band": raw.get("band") or {"lo": -12, "hi": 5},
        "note": raw.get("source") or "",
        "papers": papers,
    }


def ensure_bonds_tuesday() -> list[dict]:
    if BONDS_CSV.exists():
        return read_csv(BONDS_CSV)
    package_path = ROOT / "data" / "latest_package.json"
    rows: list[dict] = []
    if package_path.exists():
        payload = json.loads(package_path.read_text(encoding="utf-8"))
        asof = payload.get("asof") or ""
        for item in payload.get("package") or []:
            rows.append(
                {
                    "as_of": asof,
                    "status": item.get("verdict") or "package",
                    "bucket": item.get("bucket") or "",
                    "secid": item.get("secid") or "",
                    "isin": item.get("isin") or "",
                    "shortname": item.get("shortname") or "",
                    "issuer": item.get("issuer") or "",
                    "rating": item.get("rating") or "",
                    "ytm": item.get("ytm") if item.get("ytm") is not None else "",
                    "duration_years": item.get("duration_years") if item.get("duration_years") is not None else "",
                    "g_spread_bp": item.get("g_spread_bp") if item.get("g_spread_bp") is not None else "",
                    "price_pct": item.get("price_pct") if item.get("price_pct") is not None else "",
                    "qty": item.get("qty") if item.get("qty") is not None else "",
                    "debit": item.get("debit") if item.get("debit") is not None else "",
                    "reason": item.get("slot_title") or "",
                    "anomaly": "",
                }
            )
        for item in payload.get("waitlist") or []:
            rows.append(
                {
                    "as_of": asof,
                    "status": "wait",
                    "bucket": "corp",
                    "secid": item.get("secid") or "",
                    "isin": item.get("isin") or "",
                    "shortname": item.get("shortname") or "",
                    "issuer": item.get("issuer") or "",
                    "rating": item.get("rating") or "",
                    "ytm": item.get("ytm") if item.get("ytm") is not None else "",
                    "duration_years": item.get("duration_years") if item.get("duration_years") is not None else "",
                    "g_spread_bp": item.get("g_spread_bp") if item.get("g_spread_bp") is not None else "",
                    "price_pct": item.get("price") if item.get("price") is not None else "",
                    "qty": "",
                    "debit": "",
                    "reason": item.get("reason") or "",
                    "anomaly": "waitlist",
                }
            )
        for item in (payload.get("exceptions") or [])[:12]:
            rows.append(
                {
                    "as_of": asof,
                    "status": "exception",
                    "bucket": "corp",
                    "secid": item.get("secid") or "",
                    "isin": item.get("isin") or "",
                    "shortname": item.get("shortname") or "",
                    "issuer": item.get("issuer") or "",
                    "rating": item.get("rating") or "",
                    "ytm": item.get("ytm") if item.get("ytm") is not None else "",
                    "duration_years": item.get("duration_years") if item.get("duration_years") is not None else "",
                    "g_spread_bp": item.get("g_spread_bp") if item.get("g_spread_bp") is not None else "",
                    "price_pct": item.get("price") if item.get("price") is not None else "",
                    "qty": "",
                    "debit": "",
                    "reason": item.get("reason") or "",
                    "anomaly": "short_aaa_aa",
                }
            )
        for item in (payload.get("rejected_examples") or [])[:8]:
            if "ОФЗ" in (item.get("shortname") or ""):
                continue
            rows.append(
                {
                    "as_of": asof,
                    "status": "reject",
                    "bucket": "corp",
                    "secid": item.get("secid") or "",
                    "isin": item.get("isin") or "",
                    "shortname": item.get("shortname") or "",
                    "issuer": item.get("issuer") or "",
                    "rating": item.get("rating") or "",
                    "ytm": item.get("ytm") if item.get("ytm") is not None else "",
                    "duration_years": item.get("duration_years") if item.get("duration_years") is not None else "",
                    "g_spread_bp": item.get("g_spread_bp") if item.get("g_spread_bp") is not None else "",
                    "price_pct": item.get("price") if item.get("price") is not None else "",
                    "qty": "",
                    "debit": "",
                    "reason": item.get("reason") or "",
                    "anomaly": "rejected",
                }
            )
    write_csv(
        BONDS_CSV,
        [
            "as_of",
            "status",
            "bucket",
            "secid",
            "isin",
            "shortname",
            "issuer",
            "rating",
            "ytm",
            "duration_years",
            "g_spread_bp",
            "price_pct",
            "qty",
            "debit",
            "reason",
            "anomaly",
        ],
        rows,
    )
    return rows


def ensure_macro_md(series: dict[str, dict[str, float]], curve: dict) -> str:
    if MACRO_MD.exists():
        return MACRO_MD.read_text(encoding="utf-8")
    imoex = series.get("IMOEX", {})
    imoex_dates = sorted(imoex)
    stamp = imoex_dates[-1] if imoex_dates else None
    prev = imoex_dates[-2] if len(imoex_dates) > 1 else None
    day = ((imoex[stamp] / imoex[prev]) - 1.0) * 100.0 if stamp and prev else None
    lines = [
        "# Макро / ОФЗ / дроби — снимок для dashboard",
        "",
        f"Сессия: {stamp or 'нет'}. Источник: `data/clean/indices_daily.csv`, `data/clean/ofz_curve_daily.csv`.",
        "",
        "## КБД",
        "",
        f"- 1Y: {_fmt(curve.get('t_1y'))}%",
        f"- 2Y: {_fmt(curve.get('t_2y'))}%",
        f"- 5Y: {_fmt(curve.get('t_5y'))}%",
        f"- 10Y: {_fmt(curve.get('t_10y'))}%",
        f"- 15Y: {_fmt(curve.get('t_15y'))}%",
        f"- Спред 10Y−2Y: {_fmt((lambda a, b: None if a is None or b is None else a - b)(_num(curve.get('t_10y')), _num(curve.get('t_2y'))))} п.п.",
        "",
        "## Отрасли: избыток к IMOEX за день",
        "",
        "| Индекс | День, % | Избыток к IMOEX, п.п. |",
        "| --- | ---: | ---: |",
    ]
    for code, title in SECTOR_INDICES:
        own = series.get(code, {})
        if not stamp or not prev or stamp not in own or prev not in own or not own[prev]:
            lines.append(f"| {title} ({code}) | нет | нет |")
            continue
        own_day = ((own[stamp] / own[prev]) - 1.0) * 100.0
        excess = None if day is None else own_day - day
        lines.append(f"| {title} ({code}) | {_fmt(own_day)} | {_fmt(excess)} |")
    lines.extend(["", "## Дроби 5с / 20с", "", "| Дробь | 5 сессий | 20 сессий |", "| --- | --- | --- |"])
    for num, den, label in FRACTIONS:
        ratio = {}
        left = series.get(num, {})
        right = series.get(den, {})
        for day_key in sorted(set(left) & set(right)):
            if right[day_key]:
                ratio[day_key] = left[day_key] / right[day_key]
        r5 = ret_n(ratio, 5)
        r20 = ret_n(ratio, 20)
        lines.append(f"| {label} | {direction(r5)} ({_fmt(r5)}) | {direction(r20)} ({_fmt(r20)}) |")
    text = "\n".join(lines) + "\n"
    MACRO_MD.write_text(text, encoding="utf-8")
    return text


def load_curve() -> dict:
    rows = read_csv(CLEAN / "ofz_curve_daily.csv")
    return rows[-1] if rows else {}


def load_finradar_extras() -> dict:
    files = sorted(FINRADAR.glob("*.md"))
    if not files:
        return {"rvi": None, "cnyrub": None, "source": "", "as_of": ""}
    path = files[-1]
    text = path.read_text(encoding="utf-8")
    rvi = None
    cny = None
    m_rvi = re.search(r"\|\s*RVI\s*\|\s*([0-9]+[.,][0-9]+)", text)
    if m_rvi:
        rvi = _num(m_rvi.group(1))
    m_cny = re.search(r"\|\s*CNYRUB_TOM[^\|]*\|\s*([0-9]+[.,][0-9]+)", text)
    if m_cny:
        cny = _num(m_cny.group(1))
    return {"rvi": rvi, "cnyrub": cny, "source": str(path.relative_to(ROOT)), "as_of": path.stem[:10]}


def _ingest_bar_row(
    store: dict[str, dict[str, dict]],
    ticker: str,
    stamp: str,
    open_: float | None,
    high: float | None,
    low: float | None,
    close: float | None,
    volume: float | None = None,
) -> None:
    if not ticker or not stamp or close is None:
        return
    prev = store.get(ticker, {}).get(stamp)
    # Полный OHLC из ISS/prices имеет приоритет над close-only индексом.
    if prev and prev.get("_full") and not (open_ is not None and high is not None and low is not None):
        return
    full = open_ is not None and high is not None and low is not None and open_ != 0
    store.setdefault(ticker, {})[stamp] = {
        "time": stamp,
        "open": open_,
        "high": high,
        "low": low,
        "close": close,
        "volume": volume,
        "_full": full,
    }


def synthesize_candles(
    raw_rows: list[dict],
    *,
    keep_full_history: bool = False,
    require_full_ohlc: bool = False,
) -> list[dict]:
    """Гарантирует валидные свечи: open=prev close при отсутствии OPEN.

    keep_full_history — не обрезать до ~1г (длинные индексные ряды).
    require_full_ohlc — не синтезировать фитили из одного close (честный OHLC).
    """
    out: list[dict] = []
    prev_close: float | None = None
    for row in raw_rows:
        close = row.get("close")
        if close is None:
            continue
        open_ = row.get("open")
        high = row.get("high")
        low = row.get("low")
        if require_full_ohlc:
            if not row.get("_full"):
                continue
            if open_ is None or high is None or low is None:
                continue
        if open_ is None or open_ == 0:
            open_ = prev_close if prev_close is not None else close
        if high is None or high == 0:
            high = max(float(open_), float(close))
        if low is None or low == 0:
            low = min(float(open_), float(close))
        high = max(float(high), float(open_), float(close))
        low = min(float(low), float(open_), float(close))
        item = {
            "time": row["time"],
            "open": float(open_),
            "high": float(high),
            "low": float(low),
            "close": float(close),
        }
        if row.get("volume") is not None:
            item["volume"] = float(row["volume"])
        out.append(item)
        prev_close = float(close)
    # Окно ~1 год для терминала (если ряд длиннее), кроме FULL_HISTORY_TICKERS.
    if not keep_full_history and len(out) > 270:
        out = out[-270:]
    return out


def synthesize_history_closes(raw_rows: list[dict], max_bars: int = 2600) -> list[dict]:
    """Длинный ряд close-only для Larry Williams True Seasonal (1г vs 10л)."""
    out: list[dict] = []
    for row in raw_rows:
        close = row.get("close")
        if close is None:
            continue
        stamp = row.get("time") or ""
        if not stamp:
            continue
        out.append({"time": stamp, "close": float(close)})
    if len(out) > max_bars:
        out = out[-max_bars:]
    return out


def _iss_history_urls(secid: str) -> list[str]:
    """Кандидаты ISS history для акции / индекса / вечного фьючерса."""
    end = now_msk().date()
    start = end.fromordinal(end.toordinal() - 400)
    window = f"from={start.isoformat()}&till={end.isoformat()}&iss.meta=off"
    if _is_index_series_name(secid):
        return [
            f"https://iss.moex.com/iss/history/engines/stock/markets/index/securities/{secid}.json?{window}",
            f"https://iss.moex.com/iss/history/engines/stock/markets/index/boards/SNDX/securities/{secid}.json?{window}",
            f"https://iss.moex.com/iss/history/engines/stock/markets/index/boards/RTSI/securities/{secid}.json?{window}",
        ]
    if secid in ("PLTRUB_TOM", "PLDRUB_TOM"):
        return [
            f"https://iss.moex.com/iss/history/engines/currency/markets/selt/boards/CETS/securities/{secid}.json?{window}",
        ]
    if _is_forts_secid(secid):
        return [
            f"https://iss.moex.com/iss/history/engines/futures/markets/forts/boards/RFUD/securities/{secid}.json?{window}",
            f"https://iss.moex.com/iss/history/engines/futures/markets/forts/securities/{secid}.json?{window}",
        ]
    return [
        f"https://iss.moex.com/iss/history/engines/stock/markets/shares/boards/TQBR/securities/{secid}.json?{window}",
        f"https://iss.moex.com/iss/history/engines/stock/markets/shares/securities/{secid}.json?{window}",
    ]


def _curl_json(url: str, timeout: int = 40, attempts: int = 3) -> dict | None:
    import subprocess
    import time

    for attempt in range(attempts):
        try:
            proc = subprocess.run(
                [
                    "curl",
                    "-4",
                    "-k",
                    "-sS",
                    "-m",
                    str(timeout),
                    "-A",
                    "AlmanacCollector/0.1",
                    "--resolve",
                    "iss.moex.com:80:85.118.181.24",
                    "--resolve",
                    "iss.moex.com:443:85.118.181.24",
                    url,
                ],
                capture_output=True,
                text=True,
                check=False,
            )
        except OSError:
            proc = None
        if proc and proc.returncode == 0 and (proc.stdout or "").strip():
            try:
                return json.loads(proc.stdout)
            except json.JSONDecodeError:
                pass
        time.sleep(0.4 * (attempt + 1))
    return None


def _http_get_json(url: str) -> dict | None:
    """GET JSON history: curl -k с пагинацией start=. Обрыв страницы не сохраняем как полный ряд."""
    rows_all: list = []
    columns: list = []
    start = 0
    while True:
        page_url = url + (f"&start={start}" if "start=" not in url else "")
        payload = _curl_json(page_url)
        if not payload:
            return None
        hist = payload.get("history") or {}
        if not columns:
            columns = list(hist.get("columns") or [])
        chunk = list(hist.get("data") or [])
        if not chunk:
            break
        rows_all.extend(chunk)
        cursor = (payload.get("history.cursor") or {}).get("data") or []
        if not cursor:
            break
        index, total, page = cursor[0][0], cursor[0][1], cursor[0][2] or 100
        start = int(index) + int(page)
        if start >= int(total):
            break
        if len(chunk) < int(page):
            break
    if not rows_all or not columns:
        return None
    return {"columns": columns, "data": rows_all}


def _iss_candle_url(secid: str, *, full_history: bool = False, start: int = 0) -> str:
    """Дневные свечи. full_history — с 2010 и пагинация start= для длинных индексов."""
    end = now_msk().date()
    if full_history:
        start_date = "2010-01-01"
    else:
        start_date = end.fromordinal(end.toordinal() - 400).isoformat()
    window = (
        f"interval=24&from={start_date}&till={end.isoformat()}"
        f"&start={max(0, int(start))}&iss.meta=off"
    )
    if secid in ("PLTRUB_TOM", "PLDRUB_TOM"):
        return (
            "https://iss.moex.com/iss/engines/currency/markets/selt/boards/CETS/"
            f"securities/{secid}/candles.json?{window}"
        )
    if _is_forts_secid(secid):
        return f"https://iss.moex.com/iss/engines/futures/markets/forts/securities/{secid}/candles.json?{window}"
    if _is_index_series_name(secid) or secid.startswith("RUGBITR"):
        return f"https://iss.moex.com/iss/engines/stock/markets/index/securities/{secid}/candles.json?{window}"
    return (
        f"https://iss.moex.com/iss/engines/stock/markets/shares/boards/TQBR/securities/{secid}/candles.json?{window}"
    )


def _fetch_iss_candles_paged(secid: str, ticker: str, *, full_history: bool = False) -> list[dict]:
    """Собирает дневные OHLC с ISS, страницами по 500 баров при полной истории."""
    rows: list[dict] = []
    start = 0
    while True:
        payload = _curl_json(_iss_candle_url(secid, full_history=full_history, start=start))
        if not payload:
            break
        chunk = _rows_from_iss_candles(ticker, payload)
        if not chunk:
            break
        rows.extend(chunk)
        if not full_history or len(chunk) < 500:
            break
        start += len(chunk)
        if start > 20000:
            break
    return rows


def _rows_from_iss_candles(ticker: str, payload: dict) -> list[dict]:
    block = payload.get("candles") or {}
    cols = block.get("columns") or []
    idx = {name: i for i, name in enumerate(cols)}

    def cell(row, name):
        i = idx.get(name)
        return row[i] if i is not None and i < len(row) else None

    out = []
    for row in block.get("data") or []:
        begin = cell(row, "begin") or ""
        close = _num(cell(row, "close"))
        if not begin or close is None:
            continue
        out.append(
            {
                "ticker": ticker,
                "date": str(begin)[:10],
                "open": _num(cell(row, "open")),
                "high": _num(cell(row, "high")),
                "low": _num(cell(row, "low")),
                "close": close,
                "volume": _num(cell(row, "value") or cell(row, "volume")),
                "source": "iss.moex.com",
            }
        )
    return out


def _bars_fresh(rows: list[dict]) -> bool:
    """True only if we already have today's MSK session bar.

    Older 12-day / multi-day windows skipped ISS and left the terminal
    on a previous close after rebuild/publish. Weekend/holiday: last
    bar date < today → refetch (ISS returns the latest available).
    """
    if len(rows) < 80:
        return False
    last = str(rows[-1].get("time") or rows[-1].get("date") or "")
    try:
        from datetime import date

        last_ord = date.fromisoformat(last[:10]).toordinal()
    except ValueError:
        return False
    return last_ord >= now_msk().date().toordinal()


def _rows_from_iss_history(secid: str, payload: dict) -> list[dict]:
    cols = payload["columns"]
    idx = {name: i for i, name in enumerate(cols)}

    def cell(row, name):
        i = idx.get(name)
        return row[i] if i is not None and i < len(row) else None

    out = []
    for row in payload["data"]:
        stamp = cell(row, "TRADEDATE") or cell(row, "TRADE_SESSION_DATE")
        close = _num(cell(row, "CLOSE") or cell(row, "LEGALCLOSEPRICE"))
        if not stamp or close is None:
            continue
        out.append(
            {
                "ticker": secid,
                "date": str(stamp)[:10],
                "open": _num(cell(row, "OPEN")),
                "high": _num(cell(row, "HIGH")),
                "low": _num(cell(row, "LOW")),
                "close": close,
                "volume": _num(cell(row, "VALUE") or cell(row, "VOLUME")),
                "source": "iss.moex.com",
            }
        )
    return out


def ensure_iss_candles(needed: list[str], min_bars: int = 120) -> dict[str, int]:
    """Добирает недостающие дневные свечи (~1г) с iss.moex.com в candles_extra_daily.csv."""
    existing, _history = load_bars(needed)
    fetched: dict[str, int] = {}
    new_rows: list[dict] = []
    for ticker in needed:
        have_rows = existing.get(ticker, [])
        if _bars_fresh(have_rows) and len(have_rows) >= min_bars:
            continue
        if _bars_fresh(have_rows) and len(have_rows) >= 80:
            continue
        candidates = TICKER_FETCH_ALIASES.get(ticker, (ticker,))
        got: list[dict] = []
        used = ticker
        full_hist = ticker in FULL_HISTORY_TICKERS
        min_ok = 200 if full_hist else 15
        for secid in candidates:
            rows = _fetch_iss_candles_paged(secid, ticker, full_history=full_hist)
            if len(rows) >= min_ok:
                got = rows
                used = secid
                break
            if not full_hist:
                for url in _iss_history_urls(secid):
                    payload = _http_get_json(url)
                    if not payload:
                        continue
                    rows = _rows_from_iss_history(ticker, payload)  # store under button ticker
                    # Короткий листинг тоже кладём: пустой график хуже 15 сессий.
                    if len(rows) >= 15:
                        got = rows
                        used = secid
                        break
            if got:
                break
        if not got:
            print(f"iss skip {ticker}: no history")
            continue
        new_rows.extend(got)
        fetched[ticker] = len(got)
        print(f"iss fetch {ticker} via {used}: {len(got)} bars")
    if new_rows:
        cols = ["date", "ticker", "open", "high", "low", "close", "volume", "source", "fetched_at"]
        stamp = now_msk().strftime("%Y-%m-%dT%H:%M:%S")
        prev = read_csv(CANDLES_EXTRA)
        keep = [row for row in prev if (row.get("ticker") or "") not in fetched]
        merged = []
        for row in keep + new_rows:
            merged.append(
                {
                    "date": row.get("date") or "",
                    "ticker": row.get("ticker") or "",
                    "open": "" if row.get("open") in (None, "") else row.get("open"),
                    "high": "" if row.get("high") in (None, "") else row.get("high"),
                    "low": "" if row.get("low") in (None, "") else row.get("low"),
                    "close": row.get("close") if row.get("close") is not None else "",
                    "volume": "" if row.get("volume") in (None, "") else row.get("volume"),
                    "source": row.get("source") or "iss.moex.com",
                    "fetched_at": row.get("fetched_at") or stamp,
                }
            )
        merged.sort(key=lambda row: (row.get("ticker") or "", row.get("date") or ""))
        with CANDLES_EXTRA.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=cols, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(merged)
    return fetched


# Цены до ex-date делим на factor, чтобы свечи не рвались на дроблении.
# factor > 1 — прямой сплит, factor < 1 — обратный (старую цену умножаем).
SHARE_SPLITS: dict[str, tuple[str, float]] = {
    "T": ("2026-04-17", 10.0),       # Т-Технологии, 10:1
    "PLZL": ("2025-03-27", 10.0),    # Полюс, 10:1
    "GMKN": ("2024-04-08", 100.0),   # Норникель, 100:1
    "TRNFP": ("2024-02-21", 100.0),  # Транснефть-ап, 100:1
    "VTBR": ("2024-07-15", 1 / 5000),  # ВТБ, обратный 1:5000
}


def apply_share_splits(bars: dict[str, dict[str, dict]]) -> None:
    for ticker, (ex_date, factor) in SHARE_SPLITS.items():
        series = bars.get(ticker)
        if not series or not factor:
            continue
        for stamp, row in series.items():
            if stamp >= ex_date:
                continue
            for key in ("open", "high", "low", "close"):
                value = row.get(key)
                if value not in (None, 0):
                    row[key] = float(value) / factor


def load_bars(tickers: list[str]) -> tuple[dict[str, list[dict]], dict[str, list[dict]]]:
    wanted = set(tickers) | set(TICKER_ORDER)
    bars: dict[str, dict[str, dict]] = {}

    def resolve_ticker(raw_ticker: str) -> str | None:
        if raw_ticker in wanted:
            return raw_ticker
        for canon, aliases in TICKER_FETCH_ALIASES.items():
            if raw_ticker in aliases and canon in wanted:
                return canon
        return None

    def read_ohlc_csv(path: Path, ticker_field: str) -> None:
        if not path.exists():
            return
        with path.open(encoding="utf-8", newline="") as handle:
            for row in csv.DictReader(handle):
                ticker = resolve_ticker(row.get(ticker_field) or "")
                if not ticker:
                    continue
                stamp = row.get("date") or ""
                open_, high, low, close = (_num(row.get(name)) for name in ("open", "high", "low", "close"))
                volume = _num(row.get("volume_rub") or row.get("volume"))
                _ingest_bar_row(bars, ticker, stamp, open_, high, low, close, volume)

    read_ohlc_csv(CLEAN / "prices_daily.csv", "ticker")
    read_ohlc_csv(CANDLES_EXTRA, "ticker")
    apply_share_splits(bars)

    indices_path = CLEAN / "indices_daily.csv"
    if indices_path.exists():
        with indices_path.open(encoding="utf-8", newline="") as handle:
            for row in csv.DictReader(handle):
                ticker = row.get("index") or ""
                # Не подмешиваем close-only в FULL_HISTORY_TICKERS (не выдумываем фитили).
                if ticker in FULL_HISTORY_TICKERS:
                    continue
                if ticker not in wanted:
                    continue
                stamp = row.get("date") or ""
                close = _num(row.get("close"))
                open_ = _num(row.get("open"))
                high = _num(row.get("high"))
                low = _num(row.get("low"))
                _ingest_bar_row(bars, ticker, stamp, open_, high, low, close, None)

    result: dict[str, list[dict]] = {}
    history: dict[str, list[dict]] = {}
    for ticker in sorted(bars):
        raw = [bars[ticker][stamp] for stamp in sorted(bars[ticker])]
        full_hist = ticker in FULL_HISTORY_TICKERS
        candles = synthesize_candles(
            raw,
            keep_full_history=full_hist,
            require_full_ohlc=full_hist,
        )
        hist = synthesize_history_closes(raw, max_bars=2600 if not full_hist else 5000)
        if candles:
            result[ticker] = candles
        if hist:
            history[ticker] = hist

    def _order(src: dict[str, list[dict]]) -> dict[str, list[dict]]:
        ordered: dict[str, list[dict]] = {}
        for ticker in TICKER_ORDER:
            if ticker in src:
                ordered[ticker] = src[ticker]
        for ticker in sorted(src):
            if ticker not in ordered:
                ordered[ticker] = src[ticker]
        return ordered

    return _order(result), _order(history)


def load_events() -> list[dict]:
    rows = []
    if not EVENTS.exists():
        return rows
    for row in read_csv(EVENTS):
        heat = _num(row.get("heat"))
        tone = _num(row.get("tone"))
        if not row.get("date") or not row.get("ticker") or heat is None or tone is None:
            continue
        rows.append(
            {
                "date": row["date"],
                "time_msk": row.get("time_msk") or "",
                "ticker": row["ticker"],
                "heat": heat,
                "tone": tone,
                "category": row.get("category") or "",
                "short_label": row.get("short_label") or "",
                "thesis": row.get("thesis") or "",
                "source_channel": row.get("source_channel") or "",
            }
        )
    rows.sort(key=lambda item: (item["date"], item["time_msk"], item["ticker"]))
    return rows


def ticker_list(events: list[dict], bars: dict[str, list[dict]]) -> list[str]:
    available = set(bars)
    ordered = [name for name in TICKER_ORDER if name in available]
    extras = sorted(available - set(ordered))
    # Событийные тикеры без бара не показываем — иначе пустой график.
    return ordered + extras or ["IMOEX"]


def parse_soros_loops() -> list[dict]:
    files = sorted(NARRATIVE.glob("*.md"))
    if not files:
        return []
    fresh = []
    cutoff = date.today() - timedelta(days=14)
    for path in files:
        try:
            stamp = date.fromisoformat(path.name[:10])
        except ValueError:
            continue
        if stamp >= cutoff:
            fresh.append(path)
    if not fresh:
        return []
    path = fresh[-1]
    text = path.read_text(encoding="utf-8")
    loops = []
    section = re.search(
        r"## 3[^\n]*[Пп]етл[^\n]*\n(.*?)(?=\n## |\Z)",
        text,
        flags=re.S,
    )
    block = section.group(1) if section else text
    for match in re.finditer(
        r"(?:^\d+\.\s+\*\*|^\|\s*[A-Z]\s*\|\s*)([^\n|*]+?)(?:\*\*)?(?:\s*\||\s*$)",
        block,
        flags=re.M,
    ):
        title = match.group(1).strip(" |*")
        if len(title) < 8:
            continue
        loops.append({"title": title[:180], "source": path.name})
        if len(loops) >= 6:
            break
    finale = re.search(r"\*\*Главная петля[^*]*\*\*[:：]?\s*([^\n]+)", text)
    if finale:
        loops.insert(0, {"title": "Главная: " + finale.group(1).strip(" ."), "source": path.name})

    def _clean(title: str) -> str:
        return re.sub(r"\*+", "", title).strip(" .|")

    seen = set()
    unique = []
    for item in loops:
        title = _clean(item["title"])
        if len(title) < 8 or title in seen:
            continue
        seen.add(title)
        unique.append({"title": title, "source": item["source"]})
    return unique[:6]


def parse_almanac_diff() -> dict:
    files = sorted(ALMANAC.glob("DIFF_*.md"))
    if not files:
        return {"file": "", "rows": []}
    path = files[-1]
    text = path.read_text(encoding="utf-8")
    rows = []
    current = None
    for line in text.splitlines():
        if line.startswith("## "):
            current = {"metric": line[3:].strip(), "was": "", "became": "", "delta": ""}
            rows.append(current)
            continue
        if not current:
            continue
        if line.startswith("Было:"):
            current["was"] = line.split(":", 1)[1].strip()
        elif line.startswith("Стало:"):
            current["became"] = line.split(":", 1)[1].strip()
        elif line.startswith("Дельта:"):
            current["delta"] = line.split(":", 1)[1].strip()
    return {"file": str(path.relative_to(ROOT)), "rows": rows}


def _series_pair(series: dict[str, float], lookback: int = 20) -> tuple[str | None, float | None, str | None, float | None]:
    dates = sorted(series)
    if not dates:
        return None, None, None, None
    now_d, now_v = dates[-1], series[dates[-1]]
    prev_i = max(0, len(dates) - 1 - lookback)
    was_d, was_v = dates[prev_i], series[dates[prev_i]]
    return was_d, was_v, now_d, now_v


def _signal_from_pct(pct: float | None, *, up_good: bool = True) -> str:
    if pct is None:
        return "нет данных"
    thr = 1.0
    if abs(pct) < thr:
        return "без существенных изменений"
    rising = pct > 0
    if rising == up_good:
        return "бычий импульс" if rising else "защитный спад давления"
    return "давление продавцов" if rising else "осторожный отскок"


def build_almanac_compare(
    series: dict[str, dict[str, float]],
    bars: dict[str, list[dict]],
    kpi: dict,
    stovall: dict,
    sr_moex: dict,
    lookback: int = 20,
) -> dict:
    """Наглядная сводка Было/Стало из data/ для вкладки альманаха."""
    rows: list[dict] = []

    def add_row(metric: str, was_d, was_v, now_d, now_v, *, digits=2, up_good=True, unit=""):
        delta = None if was_v is None or now_v is None else now_v - was_v
        pct = None if was_v in (None, 0) or now_v is None else (now_v / was_v - 1.0) * 100.0
        rows.append(
            {
                "metric": metric,
                "was": None if was_v is None else f"{was_v:.{digits}f}{unit}",
                "was_date": was_d or "",
                "now": None if now_v is None else f"{now_v:.{digits}f}{unit}",
                "now_date": now_d or "",
                "delta": None if delta is None else f"{delta:+.{digits}f}{unit}",
                "delta_pct": pct,
                "signal": _signal_from_pct(pct, up_good=up_good),
            }
        )

    for code, title, up_good in (
        ("IMOEX", "Индекс IMOEX", True),
        ("RGBI", "Индекс RGBI (ОФЗ)", True),
        ("RVI", "Индекс страха RVI", False),
        ("GLDRUBF", "Золото GLDRUBF", True),
        ("SLVRUBF", "Серебро SLVRUBF", True),
        ("CNYRUBF", "Юань CNYRUBF", False),
        ("USDRUBF", "Доллар USDRUBF", False),
        ("BR", "Нефть BR", True),
    ):
        # Свежие закрытия: candles/bars перекрывают устаревший indices_daily.
        src = dict(series.get(code) or {})
        if code in bars:
            for bar in bars[code]:
                stamp = bar.get("time") or bar.get("date")
                close = bar.get("close")
                if stamp and close is not None:
                    src[str(stamp)] = close
        add_row(title, *_series_pair(src, lookback), up_good=up_good)

    # КБД 10Y и спред из kpi (текущие) + ofz_curve_daily если есть история.
    curve_hist: dict[str, float] = {}
    spread_hist: dict[str, float] = {}
    curve_path = CLEAN / "ofz_curve_daily.csv"
    if curve_path.exists():
        for row in read_csv(curve_path):
            stamp = row.get("date") or ""
            y10 = _num(row.get("t_10y") or row.get("y10") or row.get("tenor_10y"))
            y2 = _num(row.get("t_2y") or row.get("y2") or row.get("tenor_2y"))
            if stamp and y10 is not None:
                curve_hist[stamp] = y10
            if stamp and y10 is not None and y2 is not None:
                spread_hist[stamp] = y10 - y2
    if curve_hist:
        add_row("КБД 10Y, %", *_series_pair(curve_hist, lookback), digits=3, up_good=False, unit="%")
    else:
        y10 = ((kpi.get("ofz10") or {}).get("value"))
        add_row(
            "КБД 10Y, %",
            (kpi.get("ofz10") or {}).get("date"),
            y10,
            (kpi.get("ofz10") or {}).get("date"),
            y10,
            digits=3,
            up_good=False,
            unit="%",
        )
    if spread_hist:
        add_row("Спред 10−2, п.п.", *_series_pair(spread_hist, lookback), digits=3, up_good=True, unit=" п.п.")
    else:
        spread = (kpi.get("ofz10") or {}).get("spread_10_2")
        add_row(
            "Спред 10−2, п.п.",
            (kpi.get("ofz10") or {}).get("date"),
            spread,
            (kpi.get("ofz10") or {}).get("date"),
            spread,
            digits=3,
            up_good=True,
            unit=" п.п.",
        )

    ps = kpi.get("ps") or {}
    add_row("P/S корзины", ps.get("date"), ps.get("value"), ps.get("date"), ps.get("value"), digits=4, up_good=False)

    # Лидеры роста/падения — ликвидное ядро + только свежие торги (не приостановленные).
    try:
        from scripts.almanac_issue import LIQUID_EQUITY as _LIQUID_EQ
        from scripts.almanac_issue import is_actively_traded as _is_active
    except Exception:
        _LIQUID_EQ = EQUITY_UNIVERSE[:28]
        _is_active = None
    day_moves = []
    for ticker in _LIQUID_EQ:
        own = bars.get(ticker) or []
        if len(own) < 2 or not own[-2].get("close") or not own[-1].get("close"):
            continue
        if _is_active is not None and not _is_active(bars, ticker, max_lag_sessions=3, series=series):
            continue
        # Skip flat/stale bars where the last two closes share the same session stamp.
        if own[-1].get("time") == own[-2].get("time"):
            continue
        vol = own[-1].get("volume")
        if vol is not None and float(vol) <= 0:
            continue
        pct = (own[-1]["close"] / own[-2]["close"] - 1.0) * 100.0
        day_moves.append((ticker, own[-1]["time"], own[-2]["close"], own[-1]["close"], pct))
    day_moves.sort(key=lambda item: item[4], reverse=True)
    pool_n = len(day_moves)
    for ticker, now_d, was_v, now_v, pct in day_moves[:3]:
        add_row(f"Лидер роста · {ticker}", now_d, was_v, now_d, now_v, digits=2, up_good=True)
        rows[-1]["delta_pct"] = pct
        rows[-1]["signal"] = f"лидер дня · активные {pool_n}"
        rows[-1]["ticker"] = ticker
    for ticker, now_d, was_v, now_v, pct in day_moves[-3:]:
        add_row(f"Лидер падения · {ticker}", now_d, was_v, now_d, now_v, digits=2, up_good=True)
        rows[-1]["delta_pct"] = pct
        rows[-1]["signal"] = f"аутсайдер дня · активные {pool_n}"
        rows[-1]["ticker"] = ticker

    st_phase = ((stovall or {}).get("cycle") or {}).get("phase")
    sr_phase = ((sr_moex or {}).get("cycle") or {}).get("phase")
    rows.append(
        {
            "metric": "Фаза Стовалл (legacy)",
            "was": "—",
            "was_date": "",
            "now": st_phase or "нет",
            "now_date": ((stovall or {}).get("cycle") or {}).get("asof") or "",
            "delta": "",
            "delta_pct": None,
            "signal": ((stovall or {}).get("cycle") or {}).get("delta_dir") or "см. блок Стовалла",
        }
    )
    rows.append(
        {
            "metric": "Фаза SR MOEX v1.0 (Pine)",
            "was": "—",
            "was_date": "",
            "now": sr_phase or "нет",
            "now_date": ((sr_moex or {}).get("cycle") or {}).get("asof") or "",
            "delta": "",
            "delta_pct": None,
            "signal": ((sr_moex or {}).get("cycle") or {}).get("recommendation") or "см. блок SR MOEX",
        }
    )
    return {
        "file": "data/* live snapshot",
        "lookback_sessions": lookback,
        "asof": now_msk().strftime("%Y-%m-%d %H:%M МСК"),
        "rows": rows,
    }


def build_fractions(series: dict[str, dict[str, float]]) -> list[dict]:
    out = []
    for num, den, label in FRACTIONS:
        ratio = {}
        left = series.get(num, {})
        right = series.get(den, {})
        for day in sorted(set(left) & set(right)):
            if right[day]:
                ratio[day] = left[day] / right[day]
        r5 = ret_n(ratio, 5)
        r20 = ret_n(ratio, 20)
        out.append(
            {
                "label": label,
                "num": num,
                "den": den,
                "ret5": r5,
                "ret20": r20,
                "dir5": direction(r5),
                "dir20": direction(r20),
            }
        )
    return out


def build_sectors(series: dict[str, dict[str, float]]) -> list[dict]:
    imoex = series.get("IMOEX", {})
    imoex_dates = sorted(imoex)
    if len(imoex_dates) < 2:
        return []
    stamp = imoex_dates[-1]
    prev = imoex_dates[-2]
    imoex_day = ((imoex[stamp] / imoex[prev]) - 1.0) * 100.0
    rows = []
    for code, title in SECTOR_INDICES:
        own = series.get(code, {})
        if stamp not in own or prev not in own or not own[prev]:
            rows.append(
                {
                    "code": code,
                    "title": title,
                    "date": stamp,
                    "close": own.get(stamp),
                    "day_pct": None,
                    "excess": None,
                }
            )
            continue
        day = ((own[stamp] / own[prev]) - 1.0) * 100.0
        rows.append(
            {
                "code": code,
                "title": title,
                "date": stamp,
                "close": own[stamp],
                "day_pct": day,
                "excess": day - imoex_day,
            }
        )
    rows.sort(key=lambda item: (item["excess"] is None, -(item["excess"] or 0)))
    return rows


def build_kpi(series, curve, ps_history, extras, bars: dict | None = None) -> dict:
    imoex_date, imoex, _, imoex_day = last_two_settled(series.get("IMOEX", {}))
    rgbi_date, rgbitr, _, rgbitr_day = last_two_settled(series.get("RGBITR", {}))
    y10 = _num(curve.get("t_10y"))
    y2 = _num(curve.get("t_2y"))
    spread = None if y10 is None or y2 is None else y10 - y2
    ps_vals = [row["ps"] for row in ps_history if row.get("ps") is not None]
    ps_last = ps_history[-1] if ps_history else {}

    # RVI / CNY: prefer live ISS series+bars; finradar markdown is only a fallback.
    rvi_date, rvi_val, _, rvi_day = last_two_settled(series.get("RVI", {}))
    cny_map = _close_map_from_series_and_bars(series, bars or {}, "CNYRUBF")
    cny_date, cny_val, _, cny_day = last_two_settled(cny_map)
    extras = extras or {}
    if rvi_val is None and extras.get("rvi") is not None:
        rvi_val = extras.get("rvi")
        rvi_date = extras.get("as_of") or rvi_date
        rvi_day = None
    if cny_val is None and extras.get("cnyrub") is not None:
        cny_val = extras.get("cnyrub")
        cny_date = extras.get("as_of") or cny_date
        cny_day = None

    return {
        "updated_at": now_msk().strftime("%Y-%m-%d %H:%M МСК"),
        "imoex": {"date": imoex_date, "value": imoex, "day_pct": imoex_day},
        "rgbitr": {"date": rgbi_date, "value": rgbitr, "day_pct": rgbitr_day},
        "ofz10": {"value": y10, "date": curve.get("date"), "spread_10_2": spread, "y2": y2},
        "ps": {
            "value": ps_last.get("ps"),
            "date": ps_last.get("date_ru") or ps_last.get("date"),
            "min": min(ps_vals) if ps_vals else None,
            "max": max(ps_vals) if ps_vals else None,
        },
        "rvi": {
            "value": rvi_val,
            "date": rvi_date,
            "as_of": rvi_date,
            "day_pct": rvi_day,
            "source": "indices_daily+candles_extra" if series.get("RVI") else extras.get("source"),
        },
        "cnyrub": {
            "value": cny_val,
            "date": cny_date,
            "as_of": cny_date,
            "day_pct": cny_day,
            "source": "candles_extra/CNYRUBF" if cny_map else extras.get("source"),
        },
    }


# Тикеры шкалы P/S, у которых свечи уже лежат под другим кодом кнопки.
PS_BAR_ALIAS = {"X5": "FIVE", "SNGS": "SURG"}


def ps_floor_tickers() -> list[str]:
    if not PS_FLOOR.exists():
        return []
    raw = json.loads(PS_FLOOR.read_text(encoding="utf-8"))
    names: list[str] = []
    seen: set[str] = set()
    for item in raw.get("papers") or []:
        ticker = str(item.get("t") or "").upper()
        if not ticker or ticker in seen:
            continue
        seen.add(ticker)
        names.append(ticker)
    return names


def chart_universe() -> list[str]:
    """Кнопки терминала плюс бумаги шкалы P/S, чтобы у каждой был ряд свечей."""
    names = list(TICKER_ORDER)
    seen = set(names)
    for ticker in ps_floor_tickers():
        canon = PS_BAR_ALIAS.get(ticker, ticker)
        if canon in seen:
            continue
        names.append(canon)
        seen.add(canon)
    # Sector / Stovall indices: keep rotation + KPI overlays fresh via ISS.
    for code, _title in (*SECTOR_INDICES, *STOVALL_SECTORS):
        if code in seen:
            continue
        names.append(code)
        seen.add(code)
    # MOEXTL снят с расчёта 2026-03-19, но ряд нужен панели силы телекомов к сектору.
    if "MOEXTL" not in seen:
        names.append("MOEXTL")
        seen.add("MOEXTL")
    return names


def _interp_ytm(points: list[tuple[float, float]], target_years: float) -> float | None:
    """Linear interpolate YTM vs modified duration (years)."""
    if len(points) < 2:
        return None
    pts = sorted(points, key=lambda item: item[0])
    if target_years <= pts[0][0]:
        return pts[0][1]
    if target_years >= pts[-1][0]:
        return pts[-1][1]
    for i in range(len(pts) - 1):
        x0, y0 = pts[i]
        x1, y1 = pts[i + 1]
        if x0 <= target_years <= x1:
            if x1 == x0:
                return y0
            weight = (target_years - x0) / (x1 - x0)
            return y0 * (1.0 - weight) + y1 * weight
    return None


def build_ofz_curve_history() -> dict[str, dict[str, float]]:
    """Daily КБД tenors from classic fixed OFZ (SU262*) + official zcyc overlays."""
    by_date: dict[str, list[tuple[float, float]]] = defaultdict(list)
    for row in read_csv(CLEAN / "ofz_daily.csv"):
        secid = (row.get("secid") or "").upper()
        if not secid.startswith("SU262"):
            continue
        ytm = _num(row.get("ytm"))
        duration_days = _num(row.get("duration_days"))
        if ytm is None or duration_days is None or ytm <= 0 or duration_days <= 0:
            continue
        by_date[row.get("date") or ""].append((duration_days / 365.0, ytm))

    history: dict[str, dict[str, float]] = {}
    for stamp, pts in by_date.items():
        if not stamp or len(pts) < 4:
            continue
        row_out: dict[str, float] = {}
        for years, key in ((1.0, "t_1y"), (2.0, "t_2y"), (5.0, "t_5y"), (10.0, "t_10y")):
            value = _interp_ytm(pts, years)
            if value is not None:
                row_out[key] = round(value, 4)
        if "t_2y" in row_out and "t_10y" in row_out:
            history[stamp] = row_out

    # Official MOEX zcyc snapshots override interpolated points when present.
    for row in read_csv(CLEAN / "ofz_curve_daily.csv"):
        stamp = row.get("date") or ""
        if not stamp:
            continue
        patched = dict(history.get(stamp) or {})
        for key in ("t_1y", "t_2y", "t_5y", "t_10y"):
            value = _num(row.get(key))
            if value is not None:
                patched[key] = value
        if "t_2y" in patched and "t_10y" in patched:
            history[stamp] = patched
    return history


def build_curve_tenors_payload() -> dict:
    """Параллельные ряды КБД для Конструктора графиков."""
    hist = build_ofz_curve_history()
    stamps = sorted(hist)
    dates: list[str] = []
    t1: list[float] = []
    t10: list[float] = []
    spr: list[float] = []
    for stamp in stamps:
        row = hist[stamp]
        y1 = row.get("t_1y")
        y10 = row.get("t_10y")
        y2 = row.get("t_2y")
        if y1 is None and y10 is None:
            continue
        dates.append(stamp)
        t1.append(float(y1) if y1 is not None else float("nan"))
        t10.append(float(y10) if y10 is not None else float("nan"))
        if y10 is not None and y2 is not None:
            spr.append(float(y10) - float(y2))
        else:
            spr.append(float("nan"))
    return {"dates": dates, "t_1y": t1, "t_10y": t10, "spread_10_2": spr}


def build_brent_rub_series(bars: dict[str, list[dict]], usdrub: dict[str, float]) -> dict:
    """Brent₽ ≈ фьючерс BR × USDRUBF по датам."""
    br_ticker = None
    for candidate in ("BRF7", "BRG7", "BRH7", "BRM7", "BRZ6", "BR"):
        if candidate in bars and bars[candidate]:
            br_ticker = candidate
            break
    dates: list[str] = []
    values: list[float] = []
    if not br_ticker:
        return {"dates": dates, "value": values, "ticker": None}
    br_map = {row["time"]: _num(row.get("close")) for row in bars[br_ticker] if row.get("time")}
    keys = sorted(set(br_map) & set(usdrub))
    for stamp in keys:
        b = br_map.get(stamp)
        u = usdrub.get(stamp)
        if b is None or u is None:
            continue
        dates.append(stamp)
        values.append(round(b * u, 4))
    return {"dates": dates, "value": values, "ticker": br_ticker}


def build_key_rate_series() -> dict[str, float]:
    """Step series of CBR key rate from decision events + monthly backfill."""
    events = sorted(
        (row for row in read_csv(CLEAN / "key_rate_events.csv") if row.get("date")),
        key=lambda row: row["date"],
    )
    monthly: list[tuple[str, float]] = []
    for row in read_csv(CLEAN / "macro_monthly.csv"):
        rate = _num(row.get("key_rate"))
        month = row.get("month") or ""
        if rate is None or not month:
            continue
        monthly.append((month + "-01", rate))
    monthly.sort()

    series: dict[str, float] = {}
    if not events and not monthly:
        return series

    # Seed from monthly, then overlay decision steps.
    cursor = monthly[0][1] if monthly else _num(events[0].get("rate_old")) or _num(events[0].get("rate_new"))
    event_i = 0
    months = [m for m, _ in monthly] or ([events[0]["date"][:7] + "-01"] if events else [])
    # Build daily calendar from earliest month/event to latest known date.
    start = months[0] if months else events[0]["date"]
    end_candidates = [e["date"] for e in events]
    end_candidates.extend(m[0] for m in monthly)
    for row in read_csv(CLEAN / "indices_daily.csv"):
        if row.get("index") == "IMOEX" and row.get("date"):
            end_candidates.append(row["date"])
    end = max(end_candidates) if end_candidates else start

    def parse(stamp: str) -> date:
        return date.fromisoformat(stamp[:10])

    # Only weekdays — LEI aligns to trading calendars of RGBI/IMOEX.
    day = parse(start)
    last = parse(end)
    month_map = {m[:7]: rate for m, rate in monthly}
    while day <= last:
        stamp = day.isoformat()
        while event_i < len(events) and events[event_i]["date"] <= stamp:
            rate_new = _num(events[event_i].get("rate_new"))
            if rate_new is not None:
                cursor = rate_new
            event_i += 1
        if cursor is None:
            cursor = month_map.get(stamp[:7])
        if cursor is not None and day.weekday() < 5:
            series[stamp] = float(cursor)
        day += timedelta(days=1)
    return series


def _close_map_from_series_and_bars(
    series: dict[str, dict[str, float]],
    bars: dict[str, list[dict]],
    code: str,
) -> dict[str, float]:
    out = dict(series.get(code) or {})
    for bar in bars.get(code) or []:
        stamp = bar.get("time") or bar.get("date")
        close = _num(bar.get("close"))
        if stamp and close is not None:
            out[str(stamp)] = close
    return out


def build_macro_radar_payload(
    series: dict[str, dict[str, float]],
    bars: dict[str, list[dict]],
    curve: dict,
) -> dict:
    """Pack for Macro Radar tab / floating dock (Murphy LEI inputs)."""
    curve_hist = build_ofz_curve_history()
    slope = {
        stamp: vals["t_10y"] - vals["t_2y"]
        for stamp, vals in curve_hist.items()
        if vals.get("t_10y") is not None and vals.get("t_2y") is not None
    }
    latest_points = [
        {"tenor": "1Y", "years": 1, "ytm": _num(curve.get("t_1y"))},
        {"tenor": "2Y", "years": 2, "ytm": _num(curve.get("t_2y"))},
        {"tenor": "5Y", "years": 5, "ytm": _num(curve.get("t_5y"))},
        {"tenor": "10Y", "years": 10, "ytm": _num(curve.get("t_10y"))},
    ]
    if not any(p["ytm"] is not None for p in latest_points) and curve_hist:
        last_stamp = max(curve_hist)
        last = curve_hist[last_stamp]
        latest_points = [
            {"tenor": "1Y", "years": 1, "ytm": last.get("t_1y")},
            {"tenor": "2Y", "years": 2, "ytm": last.get("t_2y")},
            {"tenor": "5Y", "years": 5, "ytm": last.get("t_5y")},
            {"tenor": "10Y", "years": 10, "ytm": last.get("t_10y")},
        ]

    usdrub = _close_map_from_series_and_bars(series, bars, "USDRUBF")
    # Monthly USD/RUB backfill before futures history starts.
    for row in read_csv(CLEAN / "macro_monthly.csv"):
        month = row.get("month") or ""
        value = _num(row.get("usdrub"))
        if not month or value is None:
            continue
        stamp = month + "-15"
        if stamp not in usdrub:
            usdrub[stamp] = value

    key_rate = build_key_rate_series()
    rgbi = _close_map_from_series_and_bars(series, bars, "RGBI")
    imoex = _close_map_from_series_and_bars(series, bars, "IMOEX")
    cnyrub = _close_map_from_series_and_bars(series, bars, "CNYRUBF")

    as_of_candidates = []
    for mapping in (rgbi, imoex, slope, key_rate, usdrub):
        if mapping:
            as_of_candidates.append(max(mapping))
    # history kept off the HTML payload (large); JS LEI uses slope + latest only.
    return {
        "asOf": max(as_of_candidates) if as_of_candidates else None,
        "source": "ofz_daily+ofz_curve+key_rate_events+indices+candles_extra+macro_monthly",
        "keyRate": key_rate,
        "curve": {
            "latest": [p for p in latest_points if p["ytm"] is not None],
            "slope": slope,
            "historySize": len(curve_hist),
            "history": {
                stamp: {"t_10y": vals["t_10y"]}
                for stamp, vals in sorted(curve_hist.items())[-40:]
                if vals.get("t_10y") is not None
            },
        },
        "rgbi": rgbi,
        "imoex": imoex,
        "usdrub": usdrub,
        "cnyrub": cnyrub,
        "weights": {"rate": 0.3, "slope": 0.2, "rgbi": 0.2, "imoex": 0.15, "fx": 0.15},
    }


def enrich_bonds_for_calculator(rows: list[dict]) -> list[dict]:
    """Добавляет купон, номинал, НКД и дату погашения для калькулятора вложения."""
    if os.environ.get("SKIP_ISS_CANDLES") == "1":
        return list(rows)
    import ssl
    import time
    import urllib.request

    ctx = ssl.create_default_context()
    loose = ssl._create_unverified_context()

    def load(url: str) -> dict:
        try:
            raw = urllib.request.urlopen(url, timeout=6, context=ctx).read()
        except Exception:
            raw = urllib.request.urlopen(url, timeout=6, context=loose).read()
        return json.loads(raw.decode("utf-8"))

    out = []
    ok = 0
    for row in rows:
        item = dict(row)
        secid = str(item.get("secid") or "").strip()
        if not secid:
            out.append(item)
            continue
        filled = False
        for _attempt in range(3):
            try:
                desc = load(
                    "https://iss.moex.com/iss/securities/"
                    + urllib.request.quote(secid)
                    + ".json?iss.meta=off&iss.only=description"
                )
                cols = (desc.get("description") or {}).get("columns") or []
                by_name = {}
                for rec in (desc.get("description") or {}).get("data") or []:
                    mapped = dict(zip(cols, rec))
                    by_name[str(mapped.get("name") or "").upper()] = mapped.get("value")
                item["facevalue"] = _num(by_name.get("FACEVALUE")) or 1000
                item["coupon_percent"] = _num(by_name.get("COUPONPERCENT"))
                item["coupon_value"] = _num(by_name.get("COUPONVALUE"))
                item["coupon_period"] = _num(by_name.get("COUPONPERIOD"))
                freq = _num(by_name.get("COUPONFREQUENCY"))
                if item.get("coupon_period") in (None, 0) and freq and freq > 0:
                    item["coupon_period"] = round(365.0 / freq)
                item["matdate"] = by_name.get("MATDATE") or ""
                item["offerdate"] = by_name.get("OFFERDATE") or ""
                md = load(
                    "https://iss.moex.com/iss/engines/stock/markets/bonds/securities/"
                    + urllib.request.quote(secid)
                    + ".json?iss.meta=off&iss.only=securities&securities.columns=SECID,COUPONPERIOD,COUPONVALUE,COUPONPERCENT,ACCRUEDINT,LOTSIZE,PREVPRICE,MATDATE,FACEVALUE"
                )
                scols = (md.get("securities") or {}).get("columns") or []
                sdata = (md.get("securities") or {}).get("data") or []
                if sdata:
                    mapped = dict(zip(scols, sdata[0]))
                    if item.get("coupon_period") in (None, 0) and mapped.get("COUPONPERIOD") is not None:
                        item["coupon_period"] = _num(mapped.get("COUPONPERIOD"))
                    if item.get("coupon_value") is None and mapped.get("COUPONVALUE") is not None:
                        item["coupon_value"] = _num(mapped.get("COUPONVALUE"))
                    if item.get("coupon_percent") is None and mapped.get("COUPONPERCENT") is not None:
                        item["coupon_percent"] = _num(mapped.get("COUPONPERCENT"))
                    if not item.get("matdate") and mapped.get("MATDATE"):
                        item["matdate"] = mapped.get("MATDATE")
                    if mapped.get("FACEVALUE") is not None:
                        item["facevalue"] = _num(mapped.get("FACEVALUE")) or item.get("facevalue") or 1000
                    item["accruedint"] = _num(mapped.get("ACCRUEDINT"))
                    item["lotsize"] = _num(mapped.get("LOTSIZE")) or 1
                    if item.get("price_pct") in (None, "") and mapped.get("PREVPRICE") is not None:
                        item["price_pct"] = _num(mapped.get("PREVPRICE"))
                if item.get("coupon_value") is None:
                    raise RuntimeError("coupon missing")
                filled = True
                break
            except Exception:
                time.sleep(0.4 * (_attempt + 1))
                continue
        if filled:
            ok += 1
        else:
            item.setdefault("facevalue", 1000)
            item.setdefault("lotsize", 1)
        out.append(item)
    print(f"bond calc fields {ok}/{len(rows)}")
    return out


def build_payload() -> dict:
    series = load_index_series()
    curve = load_curve()
    extras = load_finradar_extras()
    ps_history = parse_ps_history()
    events = load_events()
    # Сначала читаем локальный кэш, затем добираем дыры с ISS (best-effort).
    universe = chart_universe()
    if os.environ.get("SKIP_ISS_CANDLES") == "1":
        print("iss candles: skip refresh (SKIP_ISS_CANDLES=1)")
    else:
        ensure_iss_candles(universe, min_bars=120)
    bars, history = load_bars(universe)
    bars = _drop_incomplete_session_bars(bars)
    history = _drop_incomplete_session_bars(history)
    ps_names = ps_floor_tickers()
    ps_missing = [name for name in ps_names if PS_BAR_ALIAS.get(name, name) not in bars]
    print(f"ps charts {len(ps_names) - len(ps_missing)}/{len(ps_names)}" + (f" missing={','.join(ps_missing)}" if ps_missing else ""))
    # Порядок кнопок: вселенная TICKER_ORDER, у которых есть свечи.
    tickers = [name for name in TICKER_ORDER if name in bars] or ticker_list(events, bars)
    bonds = enrich_bonds_for_calculator(ensure_bonds_tuesday())
    ps_rows = ensure_ps_screener()
    ensure_macro_md(series, curve)
    kpi = build_kpi(series, curve, ps_history, extras, bars)
    stovall = build_stovall_rotation(series)
    sr_moex = build_sr_moex_rotation(series)
    stock_div = build_stock_div_for_dashboard(ps_rows, bars)
    stock_fund = build_stock_fund_for_dashboard(ps_rows)
    macro_radar = build_macro_radar_payload(series, bars, curve)
    curve_tenors = build_curve_tenors_payload()
    brent_rub = build_brent_rub_series(bars, macro_radar.get("usdrub") or {})
    print(
        "macro radar "
        f"rate={len(macro_radar['keyRate'])} "
        f"slope={len(macro_radar['curve']['slope'])} "
        f"rgbi={len(macro_radar['rgbi'])} "
        f"imoex={len(macro_radar['imoex'])} "
        f"usd={len(macro_radar['usdrub'])} "
        f"curve_tenors={len(curve_tenors.get('dates') or [])} "
        f"brent_rub={len(brent_rub.get('dates') or [])}"
    )
    # Индексы с обязательным OHLC (RGBITR10Y) остаются в пикере даже без ряда —
    # UI покажет «нет OHLC …», а не чужую серию.
    always_list = set(FULL_HISTORY_TICKERS)
    groups = {
        key: {
            "label": cfg["label"],
            "tickers": [
                t for t in cfg["tickers"]
                if t in bars or t in always_list
            ],
        }
        for key, cfg in TICKER_GROUPS.items()
    }
    for name in sorted(always_list):
        if name not in tickers:
            tickers.append(name)
    missing_ohlc = [name for name in sorted(always_list) if name not in bars or not bars.get(name)]
    bond_floaters = build_bond_floaters_for_dashboard()
    bond_floaters_aaa_snapshot: list[dict] = []
    try:
        from engine.moex import load_universe
        from scripts.bond_floaters_data import snapshot_floaters_aaa_rows

        _floaters_uni = load_universe()
        bond_floaters_aaa_snapshot = snapshot_floaters_aaa_rows(_floaters_uni)
    except Exception as exc:  # noqa: BLE001
        print(f"bondFloatersAaaSnapshot: skip ({exc})")
    try:
        from scripts.breadth_indicators import build_breadth_for_dashboard

        breadth_pack = build_breadth_for_dashboard({"tickers": tickers, "bars": bars})
    except Exception as exc:  # noqa: BLE001
        print(f"breadthPack: soft-fail ({exc})")
        breadth_pack = {"ok": False, "note": str(exc), "tickers": {}}
    bullish_percent = build_bullish_percent_for_dashboard()
    futoi_sentiment = build_futoi_sentiment_for_dashboard()
    sentiment_rvi = build_sentiment_rvi_for_dashboard(series)
    sentiment_ad = build_sentiment_ad_for_dashboard(series)
    sentiment_pcr = build_sentiment_pcr_for_dashboard()
    sentiment_brief = build_sentiment_brief_for_dashboard(
        bullish_percent,
        futoi_sentiment,
        sentiment_rvi,
        sentiment_ad,
        sentiment_pcr,
    )
    return {
        "kpi": kpi,
        "candles": {
            "tickers": tickers,
            "bars": bars,
            "history": history,
            "events": events,
            "groups": groups,
            "default_group": "equities",
            "missing_ohlc": missing_ohlc,
            "full_history": sorted(FULL_HISTORY_TICKERS),
        },
        "loops": parse_soros_loops(),
        "macroRadar": macro_radar,
        "curveTenors": curve_tenors,
        "brentRub": brent_rub,
        "curve": {
            "date": curve.get("date"),
            "points": [
                {"tenor": "1Y", "years": 1, "ytm": _num(curve.get("t_1y"))},
                {"tenor": "2Y", "years": 2, "ytm": _num(curve.get("t_2y"))},
                {"tenor": "5Y", "years": 5, "ytm": _num(curve.get("t_5y"))},
                {"tenor": "10Y", "years": 10, "ytm": _num(curve.get("t_10y"))},
                {"tenor": "15Y", "years": 15, "ytm": _num(curve.get("t_15y"))},
            ],
        },

        "bondRatings": bond_floaters.get("ratings") or [],
        "bondRates": bond_floaters.get("rates") or {},
        "bondFloatersMeta": {
            "ok": bond_floaters.get("ok"),
            "note": bond_floaters.get("note") or "",
            "ratings_n": bond_floaters.get("ratings_n"),
        },
        "bondFloatersAaaSnapshot": bond_floaters_aaa_snapshot,
        "breadthPack": breadth_pack,
        "bonds": [
            {
                "status": row.get("status") or "",
                "bucket": row.get("bucket") or "",
                "secid": row.get("secid") or "",
                "shortname": row.get("shortname") or "",
                "issuer": row.get("issuer") or "",
                "rating": row.get("rating") or "",
                "ytm": _num(row.get("ytm")),
                "duration_years": _num(row.get("duration_years")),
                "g_spread_bp": _num(row.get("g_spread_bp")),
                "price_pct": _num(row.get("price_pct")),
                "facevalue": _num(row.get("facevalue")) or 1000,
                "coupon_percent": _num(row.get("coupon_percent")),
                "coupon_value": _num(row.get("coupon_value")),
                "coupon_period": _num(row.get("coupon_period")),
                "matdate": row.get("matdate") or "",
                "offerdate": row.get("offerdate") or "",
                "accruedint": _num(row.get("accruedint")),
                "lotsize": _num(row.get("lotsize")) or 1,
                "qty": row.get("qty") or "",
                "debit": _num(row.get("debit")),
                "reason": row.get("reason") or "",
                "anomaly": row.get("anomaly") or "",
            }
            for row in bonds
        ],
        "ps_screener": [
            {
                "issuer": row.get("issuer") or "",
                "tickers": row.get("tickers") or "",
                "ticker": row.get("ticker") or "",
                "weight_pct": _num(row.get("weight_pct")),
                "mcap_bn": _num(row.get("mcap_bn")),
                "sales_bn": _num(row.get("sales_bn")),
                "ps": _num(row.get("ps")),
                "delta_ps": _num(row.get("delta_ps")),
                "window": row.get("window") or "",
                "volume_spike": _num(row.get("volume_spike")),
                "rs_imoex_20": _num(row.get("rs_imoex_20")),
            }
            for row in ps_rows
        ],
        "ps_history": ps_history,
        "ps_floor": build_ps_floor(ps_rows),
        "stock_div": stock_div,
        "stock_fund": stock_fund,
        "fractions": build_fractions(series),
        "sectors": build_sectors(series),
        "stovall": stovall,
        "sr_moex": sr_moex,
        "rrg": build_rrg_payload(series, history),
        "riskLadder": build_risk_ladder_for_dashboard(),
        "creditEquity": build_credit_equity_for_dashboard(),
        "indicesStocks": build_indices_stocks_for_dashboard(),
        "zweigRf": build_zweig_rf_for_dashboard(),
        "bullishPercent": bullish_percent,
        "seasonality": build_seasonality_for_dashboard(),
        "fortsBasis": build_forts_basis_for_dashboard(),
        "futoiSentiment": futoi_sentiment,
        "sentimentRvi": sentiment_rvi,
        "sentimentAd": sentiment_ad,
        "sentimentPcr": sentiment_pcr,
        "sentimentBrief": sentiment_brief,
        "retailFlows": build_retail_flows_for_dashboard(),
        "yardeniMacro": build_yardeni_macro_for_dashboard(),
        "macroPulse": build_macro_pulse_for_dashboard(),
        "financialVelocity": build_financial_velocity_for_dashboard(),
        "assetRace": build_asset_race_for_dashboard(),
        "compositeIndex": build_composite_index_for_dashboard(),
        "trendPanel": build_trend_panel_for_dashboard(),
        "dalioMatrix": build_dalio_matrix_for_dashboard(),
        "economyRf": build_economy_rf_for_dashboard(),
        "almanac_diff": parse_almanac_diff(),
        "almanac_compare": build_almanac_compare(series, bars, kpi, stovall, sr_moex),
        "almanac_issue": build_almanac_issue_for_dashboard(
            series, bars, kpi, stovall, sr_moex, bonds, stock_div
        ),
        "seriesCatalog": __import__(
            "scripts.build_series_catalog", fromlist=["build_catalog"]
        ).build_catalog(),
        "fundamentals": _build_fundamentals_tab_pack(
            stock_fund=stock_fund,
            stock_div=stock_div,
            ps_rows=ps_rows,
            tickers=tickers,
            kpi=kpi,
        ),
        "disclaimer": LEGAL_DISCLAIMER,
    }


def _build_fundamentals_tab_pack(
    *,
    stock_fund: dict,
    stock_div: dict,
    ps_rows: list[dict],
    tickers: list[str],
    kpi: dict,
) -> dict:
    from scripts.fundamentals_pack import build_fundamentals_pack
    from scripts.stock_radar_div import ticker_sector_map

    ofz10 = _num((kpi.get("ofz10") or {}).get("value"))
    try:
        pack = build_fundamentals_pack(
            stock_fund=stock_fund,
            stock_div=stock_div,
            ps_rows=ps_rows,
            ticker_sector=ticker_sector_map(RRG_SECTOR_STOCKS),
            candle_tickers=tickers,
            ofz10_pct=ofz10,
        )
        print(
            "fundamentals "
            f"ok n={len(pack.get('items') or {})} ranked={len(pack.get('ranked') or [])} "
            f"ofz10={ofz10}"
        )
        pack["ok"] = True
        return pack
    except Exception as exc:  # noqa: BLE001
        print(f"fundamentals soft-fail: {exc}")
        return {"ok": False, "items": {}, "ranked": [], "note": str(exc)}


def _inline_plotly_script() -> str:
    """Plotly нужен шагам Принга: тонкая цена, рисование и кнопка СТЕРЕТЬ."""
    if not PLOTLY_VENDOR.exists():
        raise FileNotFoundError(
            f"нет {PLOTLY_VENDOR.relative_to(ROOT)} — положите plotly.min.js в scripts/vendor/"
        )
    source = PLOTLY_VENDOR.read_text(encoding="utf-8")
    source = source.replace("</script>", "<\\/script>").replace("</Script>", "<\\/Script>")
    return f"<!-- PLOTLY_SCRIPT_BEGIN -->\n<script>\n{source}\n</script>\n<!-- PLOTLY_SCRIPT_END -->"


def _inline_pring_steps(css_block: str, js_block: str) -> tuple[str, str]:
    """Добавить пошаговые экраны к уже собранной панели Принга."""
    if not PRING_STEPS_CSS.exists() or not PRING_STEPS_JS.exists():
        print("pring steps unavailable: нет pring-steps.css / pring-steps.js")
        return css_block, js_block
    css = PRING_STEPS_CSS.read_text(encoding="utf-8")
    js = PRING_STEPS_JS.read_text(encoding="utf-8")
    js = js.replace("</script>", "<\\/script>").replace("</Script>", "<\\/Script>")
    css_block = css_block.replace(
        "/* PRING_CSS_END */",
        css + "\n/* PRING_CSS_END */",
    )
    js_block = js_block.replace(
        "<!-- PRING_SCRIPT_END -->",
        "<script>\n" + js + "\n</script>\n<!-- PRING_SCRIPT_END -->",
    )
    return css_block, js_block


def _inline_lwc_script() -> str:
    """Встраивает standalone Lightweight Charts для file:// без сети."""
    if not LWC_VENDOR.exists():
        raise FileNotFoundError(
            f"нет {LWC_VENDOR.relative_to(ROOT)} — положите lightweight-charts.standalone.production.js в scripts/vendor/"
        )
    source = LWC_VENDOR.read_text(encoding="utf-8")
    # Не дать закрыть HTML-тег script изнутри бандла.
    source = source.replace("</script>", "<\\/script>").replace("</Script>", "<\\/Script>")
    return f"<script>\n{source}\n</script>"


def _inline_larry_williams_assets() -> tuple[str, str]:
    """CSS + JS вкладки Ларри Уильямса (self-contained)."""
    if not LARRY_CSS.exists() or not LARRY_JS.exists():
        raise FileNotFoundError(
            "нет larry-williams.css / larry-williams.js в корне репозитория"
        )
    css = LARRY_CSS.read_text(encoding="utf-8")
    js = LARRY_JS.read_text(encoding="utf-8")
    js = js.replace("</script>", "<\\/script>").replace("</Script>", "<\\/Script>")
    # Placeholder sits inside the page <style> block — inject rules only,
    # never a nested <style>…</style> (that closes the parent and dumps CSS as text).
    css_block = f"/* LARRY_WILLIAMS_CSS_BEGIN */\n{css}\n/* LARRY_WILLIAMS_CSS_END */"
    js_block = f"<!-- LARRY_WILLIAMS_SCRIPT_BEGIN -->\n<script>\n{js}\n</script>\n<!-- LARRY_WILLIAMS_SCRIPT_END -->"
    return css_block, js_block


def _inline_macro_radar_assets() -> tuple[str, str]:
    """CSS + JS вкладки Макро-Радар (Russian LEI)."""
    if not MACRO_RADAR_CSS.exists() or not MACRO_RADAR_JS.exists():
        raise FileNotFoundError(
            "нет macro-radar.css / macro-radar.js в корне репозитория"
        )
    css = MACRO_RADAR_CSS.read_text(encoding="utf-8")
    js = MACRO_RADAR_JS.read_text(encoding="utf-8")
    js = js.replace("</script>", "<\\/script>").replace("</Script>", "<\\/Script>")
    css_block = f"/* MACRO_RADAR_CSS_BEGIN */\n{css}\n/* MACRO_RADAR_CSS_END */"
    js_block = f"<!-- MACRO_RADAR_SCRIPT_BEGIN -->\n<script>\n{js}\n</script>\n<!-- MACRO_RADAR_SCRIPT_END -->"
    return css_block, js_block


def _inline_macro_home_assets() -> tuple[str, str]:
    """CSS + JS главной панели Макро-Радара (матрица / светофоры / narrative)."""
    if not MACRO_HOME_CSS.exists() or not MACRO_HOME_JS.exists():
        raise FileNotFoundError(
            "нет macro-home.css / macro-home.js в корне репозитория"
        )
    css = MACRO_HOME_CSS.read_text(encoding="utf-8")
    js = MACRO_HOME_JS.read_text(encoding="utf-8")
    js = js.replace("</script>", "<\\/script>").replace("</Script>", "<\\/Script>")
    css_block = f"/* MACRO_HOME_CSS_BEGIN */\n{css}\n/* MACRO_HOME_CSS_END */"
    js_block = (
        "<!-- MACRO_HOME_SCRIPT_BEGIN -->\n"
        f"<script>\n{js}\n</script>\n"
        "<!-- MACRO_HOME_SCRIPT_END -->"
    )
    return css_block, js_block


def _inline_online_recursion_assets() -> tuple[str, str]:
    """CSS + JS Online Recursion (XeL IIR + dispersion)."""
    if not ONLINE_RECURSION_CSS.exists() or not ONLINE_RECURSION_JS.exists():
        raise FileNotFoundError(
            "нет online-recursion.css / online-recursion.js в корне репозитория"
        )
    css = ONLINE_RECURSION_CSS.read_text(encoding="utf-8")
    js = ONLINE_RECURSION_JS.read_text(encoding="utf-8")
    js = js.replace("</script>", "<\\/script>").replace("</Script>", "<\\/Script>")
    css_block = f"/* ONLINE_RECURSION_CSS_BEGIN */\n{css}\n/* ONLINE_RECURSION_CSS_END */"
    js_block = (
        "<!-- ONLINE_RECURSION_SCRIPT_BEGIN -->\n"
        f"<script>\n{js}\n</script>\n"
        "<!-- ONLINE_RECURSION_SCRIPT_END -->"
    )
    return css_block, js_block


def _inline_phase_trail_assets() -> tuple[str, str]:
    """CSS + JS Phase Trail (Trail3D-inspired u,v cage)."""
    if not PHASE_TRAIL_CSS.exists() or not PHASE_TRAIL_JS.exists():
        raise FileNotFoundError(
            "нет phase-trail.css / phase-trail.js в корне репозитория"
        )
    css = PHASE_TRAIL_CSS.read_text(encoding="utf-8")
    js = PHASE_TRAIL_JS.read_text(encoding="utf-8")
    js = js.replace("</script>", "<\\/script>").replace("</Script>", "<\\/Script>")
    css_block = f"/* PHASE_TRAIL_CSS_BEGIN */\n{css}\n/* PHASE_TRAIL_CSS_END */"
    js_block = (
        "<!-- PHASE_TRAIL_SCRIPT_BEGIN -->\n"
        f"<script>\n{js}\n</script>\n"
        "<!-- PHASE_TRAIL_SCRIPT_END -->"
    )
    return css_block, js_block


def _inline_zone_clusters_assets() -> tuple[str, str]:
    """CSS + JS Zone Clusters (pivot price shelves)."""
    if not ZONE_CLUSTERS_CSS.exists() or not ZONE_CLUSTERS_JS.exists():
        raise FileNotFoundError(
            "нет zone-clusters.css / zone-clusters.js в корне репозитория"
        )
    css = ZONE_CLUSTERS_CSS.read_text(encoding="utf-8")
    js = ZONE_CLUSTERS_JS.read_text(encoding="utf-8")
    js = js.replace("</script>", "<\\/script>").replace("</Script>", "<\\/Script>")
    css_block = f"/* ZONE_CLUSTERS_CSS_BEGIN */\n{css}\n/* ZONE_CLUSTERS_CSS_END */"
    js_block = (
        "<!-- ZONE_CLUSTERS_SCRIPT_BEGIN -->\n"
        f"<script>\n{js}\n</script>\n"
        "<!-- ZONE_CLUSTERS_SCRIPT_END -->"
    )
    return css_block, js_block


def _inline_range_osc_assets() -> tuple[str, str]:
    """CSS + JS Range Oscillator (stripped Zeiierman core)."""
    if not RANGE_OSC_CSS.exists() or not RANGE_OSC_JS.exists():
        raise FileNotFoundError(
            "нет range-oscillator.css / range-oscillator.js в корне репозитория"
        )
    css = RANGE_OSC_CSS.read_text(encoding="utf-8")
    js = RANGE_OSC_JS.read_text(encoding="utf-8")
    js = js.replace("</script>", "<\\/script>").replace("</Script>", "<\\/Script>")
    css_block = f"/* RANGE_OSC_CSS_BEGIN */\n{css}\n/* RANGE_OSC_CSS_END */"
    js_block = (
        "<!-- RANGE_OSC_SCRIPT_BEGIN -->\n"
        f"<script>\n{js}\n</script>\n"
        "<!-- RANGE_OSC_SCRIPT_END -->"
    )
    return css_block, js_block


def _inline_vol_terrain_assets() -> tuple[str, str]:
    """CSS + JS Vol Terrain 3D (isometric volume landscape).

    Missing assets must not block the daily quote rebuild on Pages: emit empty
    stubs and keep shipping candle HTML.
    """
    if not VOL_TERRAIN_CSS.exists() or not VOL_TERRAIN_JS.exists():
        print("vol-terrain: missing css/js — building without VP 3D panel assets")
        return (
            "/* VOL_TERRAIN_CSS_BEGIN */\n/* missing */\n/* VOL_TERRAIN_CSS_END */",
            "<!-- VOL_TERRAIN_SCRIPT_BEGIN -->\n<script>window.VolTerrain=window.VolTerrain||{render:function(){return null},clear:function(){}};</script>\n<!-- VOL_TERRAIN_SCRIPT_END -->",
        )
    css = VOL_TERRAIN_CSS.read_text(encoding="utf-8")
    js = VOL_TERRAIN_JS.read_text(encoding="utf-8")
    js = js.replace("</script>", "<\\/script>").replace("</Script>", "<\\/Script>")
    css_block = f"/* VOL_TERRAIN_CSS_BEGIN */\n{css}\n/* VOL_TERRAIN_CSS_END */"
    js_block = (
        "<!-- VOL_TERRAIN_SCRIPT_BEGIN -->\n"
        f"<script>\n{js}\n</script>\n"
        "<!-- VOL_TERRAIN_SCRIPT_END -->"
    )
    return css_block, js_block


def _env_file_has_token(path: Path) -> bool:
    if not path.is_file():
        return False
    try:
        for raw in path.read_text(encoding="utf-8", errors="ignore").splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            if key.strip() not in {"PAGES_GITHUB_TOKEN", "GH_TOKEN"}:
                continue
            token = value.strip().strip("'").strip('"')
            if token:
                return True
    except OSError:
        return False
    return False


def _git_credentials_have_github_token() -> bool:
    path = Path.home() / ".git-credentials"
    if not path.is_file():
        return False
    try:
        text = path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return False
    for line in text.splitlines():
        line = line.strip()
        if "github.com" not in line or "@github.com" not in line:
            continue
        # https://user:token@github.com  or  https://token@github.com
        if re.search(r"https?://[^/\s]+@github\.com", line):
            return True
    return False


def _pages_token_available() -> bool:
    if os.environ.get("PAGES_GITHUB_TOKEN") or os.environ.get("GH_TOKEN"):
        return True
    if _env_file_has_token(ROOT / ".env"):
        return True
    return _git_credentials_have_github_token()


def _publish_github_pages_best_effort() -> None:
    """Push dashboard twins to GitHub Pages; never fail the local build."""
    if os.environ.get("SKIP_PAGES_PUBLISH") == "1":
        print("pages: nested build — skip auto-publish")
        return
    if not PUBLISH_SCRIPT.is_file():
        print(f"pages: skip publish ({PUBLISH_SCRIPT.name} missing)")
        return
    if not _pages_token_available():
        print(
            "pages: skip publish "
            "(no PAGES_GITHUB_TOKEN / GH_TOKEN in env, .env, or ~/.git-credentials)"
        )
        return
    try:
        result = subprocess.run(
            ["bash", str(PUBLISH_SCRIPT), "--no-build"],
            cwd=str(ROOT),
            env={**os.environ, "SKIP_PAGES_PUBLISH": "1"},
            capture_output=True,
            text=True,
            # Publish syncs pages/main CSVs, rebuilds HTML, and worktree-pushes —
            # allow enough time for a full dashboard rebuild.
            timeout=900,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        print(f"pages: publish failed (non-fatal): {exc}")
        return
    out = (result.stdout or "").strip()
    err = (result.stderr or "").strip()
    if out:
        print(out)
    if result.returncode == 0:
        print("pages: published → https://alexeigudkov2018-jpg.github.io/bond-purchase-agent/")
        return
    detail = err or out or f"exit {result.returncode}"
    print(f"pages: publish failed (non-fatal): {detail}")


def _inline_finance_calc_assets() -> tuple[str, str]:
    """CSS + JS финансовых калькуляторов."""
    if not FINANCE_CALC_CSS.exists() or not FINANCE_CALC_JS.exists():
        raise FileNotFoundError("нет finance-calc.css / finance-calc.js в корне репозитория")
    css = FINANCE_CALC_CSS.read_text(encoding="utf-8")
    if STOCK_CALC_CSS.exists():
        css = css + "\n/* STOCK_CALC_CSS */\n" + STOCK_CALC_CSS.read_text(encoding="utf-8")
    js = FINANCE_CALC_JS.read_text(encoding="utf-8")
    if LDV_IIS_COMPARE_JS.exists():
        js = js + "\n" + LDV_IIS_COMPARE_JS.read_text(encoding="utf-8")
    if STOCK_CALC_JS.exists():
        js = js + "\n" + STOCK_CALC_JS.read_text(encoding="utf-8")
    if BOND_STRATEGY_CSS.exists():
        css = css + "\n/* BOND_STRATEGY_CSS */\n" + BOND_STRATEGY_CSS.read_text(encoding="utf-8")
    if BOND_STRATEGY_JS.exists():
        js = js + "\n" + BOND_STRATEGY_JS.read_text(encoding="utf-8")
    js = js.replace("</script>", "<\\/script>").replace("</Script>", "<\\/Script>")
    css_block = f"/* FINANCE_CALC_CSS_BEGIN */\n{css}\n/* FINANCE_CALC_CSS_END */"
    js_block = f"<!-- FINANCE_CALC_SCRIPT_BEGIN -->\n<script>\n{js}\n</script>\n<!-- FINANCE_CALC_SCRIPT_END -->"
    return css_block, js_block


def _inline_bond_agent_assets() -> tuple[str, str]:
    """CSS + JS вкладки «Агент по облигациям» (self-contained)."""
    if not BOND_AGENT_CSS.exists() or not BOND_AGENT_JS.exists():
        raise FileNotFoundError("нет bond-agent.css / bond-agent.js в корне репозитория")
    css = BOND_AGENT_CSS.read_text(encoding="utf-8")
    if BOND_CALC_CSS.exists():
        css = css + "\n/* BOND_CALC_CSS */\n" + BOND_CALC_CSS.read_text(encoding="utf-8")
    js = BOND_AGENT_JS.read_text(encoding="utf-8")
    if LDV_IIS_COMPARE_JS.exists():
        js = js + "\n" + LDV_IIS_COMPARE_JS.read_text(encoding="utf-8")
    if BOND_CALC_JS.exists():
        js = js + "\n" + BOND_CALC_JS.read_text(encoding="utf-8")
    js = js.replace("</script>", "<\\/script>").replace("</Script>", "<\\/Script>")
    css_block = f"/* BOND_AGENT_CSS_BEGIN */\n{css}\n/* BOND_AGENT_CSS_END */"
    js_block = f"<!-- BOND_AGENT_SCRIPT_BEGIN -->\n<script>\n{js}\n</script>\n<!-- BOND_AGENT_SCRIPT_END -->"
    return css_block, js_block


def _inline_bond_floaters_assets() -> tuple[str, str]:
    """CSS + JS режима «Флоатеры · AAA/AA»."""
    if not BOND_FLOATERS_CSS.exists() or not BOND_FLOATERS_JS.exists():
        raise FileNotFoundError("нет bond-floaters-aaa.css / bond-floaters-aaa.js в корне репозитория")
    css = BOND_FLOATERS_CSS.read_text(encoding="utf-8")
    js = BOND_FLOATERS_JS.read_text(encoding="utf-8")
    js = js.replace("</script>", "<\\/script>").replace("</Script>", "<\\/Script>")
    css_block = f"/* BOND_FLOATERS_CSS_BEGIN */\n{css}\n/* BOND_FLOATERS_CSS_END */"
    js_block = f"<!-- BOND_FLOATERS_SCRIPT_BEGIN -->\n<script>\n{js}\n</script>\n<!-- BOND_FLOATERS_SCRIPT_END -->"
    return css_block, js_block


def _inline_signal_board_assets() -> tuple[str, str]:
    """CSS + JS экрана СВЕТОФОР."""
    if not SIGNAL_BOARD_CSS.exists() or not SIGNAL_BOARD_JS.exists():
        raise FileNotFoundError("нет signal-board.css / signal-board.js в корне репозитория")
    css = SIGNAL_BOARD_CSS.read_text(encoding="utf-8")
    js = SIGNAL_BOARD_JS.read_text(encoding="utf-8")
    js = js.replace("</script>", "<\\/script>").replace("</Script>", "<\\/Script>")
    css_block = f"/* SIGNAL_BOARD_CSS_BEGIN */\n{css}\n/* SIGNAL_BOARD_CSS_END */"
    js_block = f"<!-- SIGNAL_BOARD_SCRIPT_BEGIN -->\n<script>\n{js}\n</script>\n<!-- SIGNAL_BOARD_SCRIPT_END -->"
    return css_block, js_block


def _inline_fundamentals_assets() -> tuple[str, str]:
    """CSS + JS вкладки 17 (PptxGenJS + отчёт + UI)."""
    missing = [
        p.name
        for p in (
            FUNDAMENTALS_TAB_CSS,
            FUNDAMENTALS_TAB_JS,
            FUNDAMENTALS_TECH_JS,
            FUNDAMENTALS_REPORT_JS,
            PPTXGEN_VENDOR,
            HTML2CANVAS_VENDOR,
            JSPDF_VENDOR,
        )
        if not p.exists()
    ]
    if missing:
        raise FileNotFoundError(f"нет файлов вкладки Фундаментал: {', '.join(missing)}")
    css = FUNDAMENTALS_TAB_CSS.read_text(encoding="utf-8")
    h2c = HTML2CANVAS_VENDOR.read_text(encoding="utf-8").replace("</script>", "<\\/script>").replace(
        "</Script>", "<\\/Script>"
    )
    jspdf_js = JSPDF_VENDOR.read_text(encoding="utf-8").replace("</script>", "<\\/script>").replace(
        "</Script>", "<\\/Script>"
    )
    pptx = PPTXGEN_VENDOR.read_text(encoding="utf-8").replace("</script>", "<\\/script>").replace(
        "</Script>", "<\\/Script>"
    )
    tech = FUNDAMENTALS_TECH_JS.read_text(encoding="utf-8").replace("</script>", "<\\/script>").replace(
        "</Script>", "<\\/Script>"
    )
    report = FUNDAMENTALS_REPORT_JS.read_text(encoding="utf-8").replace(
        "</script>", "<\\/script>"
    ).replace("</Script>", "<\\/Script>")
    tab = FUNDAMENTALS_TAB_JS.read_text(encoding="utf-8").replace("</script>", "<\\/script>").replace(
        "</Script>", "<\\/Script>"
    )
    css_block = f"/* FUNDAMENTALS_CSS_BEGIN */\n{css}\n/* FUNDAMENTALS_CSS_END */"
    js_block = (
        "<!-- FUNDAMENTALS_H2C_BEGIN -->\n<script>\n"
        + h2c
        + "\n</script>\n<!-- FUNDAMENTALS_H2C_END -->\n"
        "<!-- FUNDAMENTALS_PPTX_BEGIN -->\n<script>\n"
        + pptx
        + "\n</script>\n<!-- FUNDAMENTALS_PPTX_END -->\n"
        "<!-- FUNDAMENTALS_JSPDF_BEGIN -->\n<script>\n"
        + jspdf_js
        + "\n</script>\n<!-- FUNDAMENTALS_JSPDF_END -->\n"
        "<!-- FUNDAMENTALS_TECH_BEGIN -->\n<script>\n"
        + tech
        + "\n</script>\n<!-- FUNDAMENTALS_TECH_END -->\n"
        "<!-- FUNDAMENTALS_REPORT_BEGIN -->\n<script>\n"
        + report
        + "\n</script>\n<!-- FUNDAMENTALS_REPORT_END -->\n"
        "<!-- FUNDAMENTALS_TAB_BEGIN -->\n<script>\n"
        + tab
        + "\n</script>\n<!-- FUNDAMENTALS_TAB_END -->"
    )
    return css_block, js_block


def _inline_rrg_agent_assets() -> tuple[str, str]:
    """CSS + JS вкладки «RRG» (self-contained)."""
    if not RRG_AGENT_CSS.exists() or not RRG_AGENT_JS.exists():
        raise FileNotFoundError("нет rrg-agent.css / rrg-agent.js в корне репозитория")
    css = RRG_AGENT_CSS.read_text(encoding="utf-8")
    js = RRG_AGENT_JS.read_text(encoding="utf-8")
    js = js.replace("</script>", "<\\/script>").replace("</Script>", "<\\/Script>")
    css_block = f"/* RRG_AGENT_CSS_BEGIN */\n{css}\n/* RRG_AGENT_CSS_END */"
    js_block = f"<!-- RRG_AGENT_SCRIPT_BEGIN -->\n<script>\n{js}\n</script>\n<!-- RRG_AGENT_SCRIPT_END -->"
    return css_block, js_block


def build_almanac_issue_for_dashboard(series, bars, kpi, stovall, sr_moex, bonds, stock_div) -> dict:
    """Ежемесячный выпуск Альманаха (NSI/RAI/табло/таблицы A–C). Soft-fail."""
    try:
        from scripts.almanac_issue import build_almanac_issue

        bond_rows = []
        for row in bonds or []:
            if isinstance(row, dict) and ("ytm" in row or "secid" in row):
                bond_rows.append(
                    {
                        "secid": row.get("secid") or "",
                        "shortname": row.get("shortname") or "",
                        "bucket": row.get("bucket") or "",
                        "ytm": _num(row.get("ytm")),
                        "g_spread_bp": _num(row.get("g_spread_bp")),
                        "duration_years": _num(row.get("duration_years")),
                        "status": row.get("status") or "",
                    }
                )
        pack = build_almanac_issue(
            series=series,
            bars=bars,
            kpi=kpi,
            stovall=stovall,
            sr_moex=sr_moex,
            bonds=bond_rows,
            stock_div=stock_div,
        )
        # Backward-compatible default compare = since last issue
        modes = ((pack.get("compare") or {}).get("modes") or {})
        default_rows = (modes.get("since_issue") or {}).get("rows") or []
        if default_rows:
            pack["compare_default_rows"] = default_rows
        return pack
    except Exception as exc:  # noqa: BLE001
        print(f"almanac_issue: soft-fail ({exc})")
        return {
            "ok": False,
            "error": str(exc),
            "nsi": {"label": "NSI н/д", "nsi": None, "ok": False, "tooltip": ""},
            "plan": {},
            "compare": {"default_mode": "since_issue", "modes": {}},
            "table_a": [],
            "table_b": [],
            "table_c": {"bonds": [], "dividends": []},
            "month_news": [],
        }


def build_risk_ladder_for_dashboard() -> dict:
    """Лестница рисков МОЕХ: weekly ratios + SVG + snapshot; пишет JSON рядом."""
    from scripts.risk_ladder import build_risk_ladder_payload, write_risk_ladder_json

    payload = build_risk_ladder_payload()
    try:
        write_risk_ladder_json(payload)
    except OSError:
        pass
    return payload


def _inline_risk_ladder_assets() -> tuple[str, str]:
    """CSS + JS вкладки «Лестница рисков»."""
    if not RISK_LADDER_CSS.exists() or not RISK_LADDER_JS.exists():
        raise FileNotFoundError("нет risk-ladder.css / risk-ladder.js в корне репозитория")
    css = RISK_LADDER_CSS.read_text(encoding="utf-8")
    js = RISK_LADDER_JS.read_text(encoding="utf-8")
    js = js.replace("</script>", "<\\/script>").replace("</Script>", "<\\/Script>")
    css_block = f"/* RISK_LADDER_CSS_BEGIN */\n{css}\n/* RISK_LADDER_CSS_END */"
    js_block = f"<!-- RISK_LADDER_SCRIPT_BEGIN -->\n<script>\n{js}\n</script>\n<!-- RISK_LADDER_SCRIPT_END -->"
    return css_block, js_block


def build_credit_equity_for_dashboard() -> dict:
    """Стек кредит vs акции: IMOEX + HY/IG прокси-спреды + junk panel."""
    from scripts.credit_equity_stack import build_credit_equity_payload, write_credit_equity_json

    payload = build_credit_equity_payload()
    try:
        write_credit_equity_json(payload)
    except OSError:
        pass
    # Slim for HTML embed: series already heavy; junk SVG lives in charts[].
    out = dict(payload)
    out.pop("series", None)
    junk = out.get("junkRisk")
    if isinstance(junk, dict):
        slim_junk = {k: v for k, v in junk.items() if k not in {"series", "svg"}}
        out["junkRisk"] = slim_junk
    return out


def _inline_credit_equity_assets() -> tuple[str, str]:
    if not CREDIT_EQUITY_CSS.exists() or not CREDIT_EQUITY_JS.exists():
        raise FileNotFoundError("нет credit-equity.css / credit-equity.js")
    css = CREDIT_EQUITY_CSS.read_text(encoding="utf-8")
    js = CREDIT_EQUITY_JS.read_text(encoding="utf-8")
    js = js.replace("</script>", "<\\/script>").replace("</Script>", "<\\/Script>")
    css_block = f"/* CREDIT_EQUITY_CSS_BEGIN */\n{css}\n/* CREDIT_EQUITY_CSS_END */"
    js_block = (
        "<!-- CREDIT_EQUITY_SCRIPT_BEGIN -->\n<script>\n"
        f"{js}\n</script>\n<!-- CREDIT_EQUITY_SCRIPT_END -->"
    )
    return css_block, js_block


def build_indices_stocks_for_dashboard() -> dict:
    from scripts.indices_stocks_scan import build_indices_stocks_payload, write_indices_stocks_json

    payload = build_indices_stocks_payload()
    try:
        write_indices_stocks_json(payload)
    except OSError:
        pass
    try:
        from scripts.market_valuation import load_dashboard_valuation, write_dashboard_valuation

        try:
            valuation = write_dashboard_valuation(refresh_eps=False)
        except Exception as exc:  # noqa: BLE001
            print(f"market valuation recompute failed: {exc}")
            valuation = load_dashboard_valuation()
        payload["valuation"] = valuation
    except Exception as exc:  # noqa: BLE001
        print(f"market valuation unavailable: {exc}")
        payload["valuation"] = None
    try:
        from scripts.pring_strategy import load_dashboard_payload, write_dashboard_payload

        try:
            payload["pring"] = write_dashboard_payload(refresh=False, fetch_ofz=False)
        except Exception as exc:  # noqa: BLE001
            print(f"pring recompute failed: {exc}")
            payload["pring"] = load_dashboard_payload()
    except Exception as exc:  # noqa: BLE001
        print(f"pring strategy unavailable: {exc}")
        payload["pring"] = None
    # Drop heavy numeric series from grid cards (SVG already inlined).
    out = dict(payload)
    grid = []
    for card in out.get("grid") or []:
        slim_card = {k: v for k, v in card.items() if k != "series"}
        grid.append(slim_card)
    out["grid"] = grid
    return out


def _inline_indices_stocks_assets() -> tuple[str, str]:
    if not INDICES_STOCKS_CSS.exists() or not INDICES_STOCKS_JS.exists():
        raise FileNotFoundError("нет indices-stocks.css / indices-stocks.js")
    css = INDICES_STOCKS_CSS.read_text(encoding="utf-8")
    js = INDICES_STOCKS_JS.read_text(encoding="utf-8")
    js = js.replace("</script>", "<\\/script>").replace("</Script>", "<\\/Script>")
    css_block = f"/* INDICES_STOCKS_CSS_BEGIN */\n{css}\n/* INDICES_STOCKS_CSS_END */"
    js_block = (
        "<!-- INDICES_STOCKS_SCRIPT_BEGIN -->\n<script>\n"
        f"{js}\n</script>\n<!-- INDICES_STOCKS_SCRIPT_END -->"
    )
    return css_block, js_block


def build_zweig_rf_for_dashboard() -> dict:
    try:
        from scripts.zweig_rf import build_zweig_payload, write_zweig_json
    except ImportError as exc:
        print(f"zweig_rf unavailable: {exc}")
        return {
            "ok": False,
            "note": "Нет scripts/zweig_rf.py — модуль не найден при сборке",
            "asOf": None,
            "verdict": "нет данных",
        }

    payload = build_zweig_payload()
    try:
        write_zweig_json(payload)
    except OSError:
        pass
    return payload


def _inline_zweig_rf_assets() -> tuple[str, str]:
    if not ZWEIG_RF_CSS.exists() or not ZWEIG_RF_JS.exists():
        raise FileNotFoundError("нет zweig-rf.css / zweig-rf.js")
    css = ZWEIG_RF_CSS.read_text(encoding="utf-8")
    js = ZWEIG_RF_JS.read_text(encoding="utf-8")
    js = js.replace("</script>", "<\\/script>").replace("</Script>", "<\\/Script>")
    css_block = f"/* ZWEIG_RF_CSS_BEGIN */\n{css}\n/* ZWEIG_RF_CSS_END */"
    js_block = (
        "<!-- ZWEIG_RF_SCRIPT_BEGIN -->\n<script>\n"
        f"{js}\n</script>\n<!-- ZWEIG_RF_SCRIPT_END -->"
    )
    return css_block, js_block


def build_bond_floaters_for_dashboard() -> dict:
    try:
        from scripts.bond_floaters_data import build_bond_floaters_payload
    except ImportError as exc:
        print(f"bond_floaters unavailable: {exc}")
        return {"ok": False, "ratings": [], "rates": {}, "note": "модуль bond_floaters_data не найден"}
    try:
        pack = build_bond_floaters_payload()
        print(
            "bond_floaters "
            f"ratings={pack.get('ratings_n')} "
            f"key_rate={(pack.get('rates') or {}).get('key_rate')} "
            f"ruonia={(pack.get('rates') or {}).get('ruonia_avg')}"
        )
        return pack
    except OSError as exc:
        print(f"bond_floaters soft-fail: {exc}")
        return {"ok": False, "ratings": [], "rates": {}, "note": f"soft-fail: {exc}"}


def build_bullish_percent_for_dashboard() -> dict:
    try:
        from scripts.bullish_percent import build_bpi_payload, write_bpi_json
    except ImportError as exc:
        print(f"bullish_percent unavailable: {exc}")
        return {
            "ok": False,
            "note": "Нет scripts/bullish_percent.py — модуль не найден при сборке",
            "asOf": None,
            "verdict": "нет данных",
        }

    payload = build_bpi_payload()
    try:
        write_bpi_json(payload)
    except OSError:
        pass
    return payload


def build_economy_rf_for_dashboard() -> dict:
    """Сводка economy_rf для подвала Макро-радара (файл data/derived/economy_rf.json)."""
    path = DERIVED / "economy_rf.json"
    if not path.exists():
        return {
            "ok": False,
            "hidden": True,
            "note": "Нет data/derived/economy_rf.json",
            "table": [],
        }
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, dict) and not data.get("ok"):
            data = dict(data)
            data.setdefault("hidden", True)
        return data
    except (OSError, json.JSONDecodeError) as exc:
        return {"ok": False, "hidden": True, "note": f"economy_rf.json: {exc}", "table": []}


TREND_PANEL_START = "2021-01-04"
TREND_PANEL_SMA = 200
TREND_PANEL_YEAR = 252
TREND_PANEL_SPECS = (
    ("IMOEX", "Индекс Мосбиржи", "price", ("IMOEX",), None),
    ("MCFTR", "Полная доходность акций", "price", ("MCFTR",), None),
    ("RGBI", "Индекс гособлигаций", "price", ("RGBI",), "rgbi"),
    ("RUGBITR10Y", "ОФЗ 10 лет, полная доходность", "price", ("RUGBITR10Y", "RGBITR10Y"), "rugbitr10y"),
    ("KBD10Y", "Доходность ОФЗ 10 лет", "yield", (), "kbd10y"),
    ("MOEXFN", "Сектор финансов", "price", ("MOEXFN",), None),
)


def _trend_panel_index_map(aliases: tuple[str, ...]) -> dict[str, float]:
    wanted = {name.upper() for name in aliases}
    out: dict[str, float] = {}
    path = CLEAN / "indices_daily.csv"
    if not path.exists() or not wanted:
        return out
    for row in read_csv(path):
        name = (row.get("index") or "").upper()
        if name not in wanted:
            continue
        stamp = row.get("date") or ""
        value = _num(row.get("close"))
        if stamp and value is not None:
            out[stamp] = float(value)
    return out


def _trend_panel_pring_map(extra_key: str | None) -> dict[str, float]:
    if not extra_key:
        return {}
    path = DERIVED / "pring_strategy_inputs.json"
    if not path.exists():
        return {}
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    extras = payload.get("extras") if isinstance(payload, dict) else None
    series = None
    if extra_key == "imoex" and isinstance(payload, dict):
        series = payload.get("imoex")
    elif isinstance(extras, dict):
        series = extras.get(extra_key)
        if extra_key == "kbd10y" and not series:
            series = extras.get("ofz10y")
    if not isinstance(series, dict):
        return {}
    out: dict[str, float] = {}
    for stamp, raw in series.items():
        value = _num(raw)
        if stamp and value is not None:
            out[str(stamp)[:10]] = float(value)
    return out


def _trend_panel_sma(values: list[float], window: int) -> list[float | None]:
    out: list[float | None] = [None] * len(values)
    if window <= 0:
        return out
    running = 0.0
    for i, value in enumerate(values):
        running += value
        if i >= window:
            running -= values[i - window]
        if i >= window - 1:
            out[i] = running / window
    return out


def _trend_panel_card(
    code: str,
    title: str,
    kind: str,
    aliases: tuple[str, ...],
    extra_key: str | None,
) -> dict | None:
    series = _trend_panel_index_map(aliases)
    if len(series) < TREND_PANEL_SMA:
        fallback = _trend_panel_pring_map(extra_key or ("imoex" if code == "IMOEX" else None))
        if len(fallback) > len(series):
            series = fallback
    if extra_key and code == "KBD10Y":
        series = _trend_panel_pring_map(extra_key)
        curve_path = CLEAN / "ofz_curve_daily.csv"
        if curve_path.exists():
            for row in read_csv(curve_path):
                stamp = row.get("date") or ""
                value = _num(row.get("t_10y"))
                if stamp and value is not None:
                    series[stamp] = float(value)
    dates = sorted(series)
    if len(dates) < TREND_PANEL_SMA:
        return None
    values = [series[stamp] for stamp in dates]
    sma = _trend_panel_sma(values, TREND_PANEL_SMA)
    start_i = 0
    for i, stamp in enumerate(dates):
        if stamp >= TREND_PANEL_START:
            start_i = i
            break
    view_dates = dates[start_i:]
    view_values = values[start_i:]
    view_sma = sma[start_i:]
    if len(view_dates) < 2:
        return None
    last = view_values[-1]
    sma_last = view_sma[-1]
    lookback = min(TREND_PANEL_YEAR, len(view_values) - 1)
    prev = view_values[-1 - lookback]
    if kind == "yield":
        chg = last - prev
    else:
        chg = ((last - prev) / abs(prev) * 100.0) if prev else None
    side = "flat"
    if sma_last is not None:
        if last > sma_last:
            side = "above"
        elif last < sma_last:
            side = "below"
    digits = 4 if kind == "yield" else 2
    return {
        "code": code,
        "title": title,
        "kind": kind,
        "last": round(last, digits),
        "sma_last": None if sma_last is None else round(sma_last, digits),
        "chg_1y": None if chg is None else round(chg, 2),
        "side": side,
        "as_of": view_dates[-1],
        "d": view_dates,
        "v": [round(v, digits) for v in view_values],
        "s": [None if v is None else round(v, digits) for v in view_sma],
    }


def build_trend_panel_for_dashboard() -> dict:
    """Шесть рядов режима: цена/доходность против SMA 200 с 2021 года."""
    cards = []
    missing = []
    as_of = ""
    for code, title, kind, aliases, extra_key in TREND_PANEL_SPECS:
        card = _trend_panel_card(code, title, kind, aliases, extra_key)
        if card is None:
            missing.append(code)
            continue
        cards.append(card)
        if card["as_of"] > as_of:
            as_of = card["as_of"]
    if not cards:
        return {"ok": False, "cards": [], "note": "нет рядов для панели трендов"}
    note = ""
    if missing:
        note = "нет ряда: " + ", ".join(missing)
    return {
        "ok": True,
        "as_of": as_of,
        "from": TREND_PANEL_START,
        "sma": TREND_PANEL_SMA,
        "cards": cards,
        "note": note,
    }


def _inline_trend_panel_assets() -> tuple[str, str]:
    if not TREND_PANEL_CSS.exists() or not TREND_PANEL_JS.exists():
        print("trend panel unavailable: нет trend-panel.css / trend-panel.js")
        return (
            "/* TREND_PANEL_CSS_BEGIN */\n/* missing */\n/* TREND_PANEL_CSS_END */",
            "<!-- TREND_PANEL_SCRIPT_BEGIN -->\n<!-- missing -->\n<!-- TREND_PANEL_SCRIPT_END -->",
        )
    css = TREND_PANEL_CSS.read_text(encoding="utf-8")
    js = TREND_PANEL_JS.read_text(encoding="utf-8")
    js = js.replace("</script>", "<\\/script>").replace("</Script>", "<\\/Script>")
    css_block = f"/* TREND_PANEL_CSS_BEGIN */\n{css}\n/* TREND_PANEL_CSS_END */"
    js_block = (
        "<!-- TREND_PANEL_SCRIPT_BEGIN -->\n<script>\n"
        f"{js}\n</script>\n<!-- TREND_PANEL_SCRIPT_END -->"
    )
    return css_block, js_block


def build_composite_index_for_dashboard() -> dict:
    """Кэш композитного индекса. Пересчёт — scripts/calc_composite_index.py."""
    path = DERIVED / "composite_index.json"
    if not path.exists():
        try:
            from scripts.calc_composite_index import build_soft

            return build_soft()
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "series": [], "note": f"composite soft-fail: {exc}"}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {"ok": False, "series": [], "note": "bad composite json"}
    except (OSError, json.JSONDecodeError) as exc:
        return {"ok": False, "series": [], "note": f"composite_index.json: {exc}"}


def _inline_composite_assets() -> tuple[str, str]:
    if not COMPOSITE_CSS.exists() or not COMPOSITE_JS.exists():
        print("composite unavailable: нет composite-index.css / composite-index.js")
        return (
            "/* COMPOSITE_CSS_BEGIN */\n/* missing */\n/* COMPOSITE_CSS_END */",
            "<!-- COMPOSITE_SCRIPT_BEGIN -->\n<!-- missing -->\n<!-- COMPOSITE_SCRIPT_END -->",
        )
    css = COMPOSITE_CSS.read_text(encoding="utf-8")
    js = COMPOSITE_JS.read_text(encoding="utf-8")
    js = js.replace("</script>", "<\\/script>").replace("</Script>", "<\\/Script>")
    css_block = f"/* COMPOSITE_CSS_BEGIN */\n{css}\n/* COMPOSITE_CSS_END */"
    js_block = (
        "<!-- COMPOSITE_SCRIPT_BEGIN -->\n<script>\n"
        f"{js}\n</script>\n<!-- COMPOSITE_SCRIPT_END -->"
    )
    return css_block, js_block


def build_yardeni_macro_for_dashboard() -> dict:
    """Наш макро-барометр рынка РФ; soft-fail + кэш data/yardeni_macro.json."""
    try:
        from scripts.fetch_yardeni_macro import build_yardeni_payload_soft, write_cache
    except Exception as exc:  # noqa: BLE001
        print(f"yardeniMacro: soft-fail import ({exc})")
        return {"ok": False, "note": f"import: {exc}", "indicators": [], "verdict": {}}
    try:
        payload = build_yardeni_payload_soft()
    except Exception as exc:  # noqa: BLE001
        print(f"yardeniMacro: soft-fail build ({exc})")
        return {"ok": False, "note": f"build: {exc}", "indicators": [], "verdict": {}}
    try:
        write_cache(payload)
    except OSError:
        pass
    return payload


def _inline_masters_assets() -> tuple[str, str]:
    if not MASTERS_CSS.exists() or not MASTERS_JS.exists():
        raise FileNotFoundError("нет masters-rf.css / masters-rf.js")
    css = MASTERS_CSS.read_text(encoding="utf-8")
    js = MASTERS_JS.read_text(encoding="utf-8")
    js = js.replace("</script>", "<\\/script>").replace("</Script>", "<\\/Script>")
    css_block = f"/* MASTERS_CSS_BEGIN */\n{css}\n/* MASTERS_CSS_END */"
    js_block = (
        "<!-- MASTERS_SCRIPT_BEGIN -->\n<script>\n"
        f"{js}\n</script>\n<!-- MASTERS_SCRIPT_END -->"
    )
    return css_block, js_block


def _inline_yardeni_assets() -> tuple[str, str]:
    if not YARDENI_CSS.exists() or not YARDENI_JS.exists():
        print("yardeni unavailable: нет yardeni-macro.css / yardeni-macro.js")
        return (
            "/* YARDENI_CSS_BEGIN */\n/* missing */\n/* YARDENI_CSS_END */",
            "<!-- YARDENI_SCRIPT_BEGIN -->\n<!-- missing -->\n<!-- YARDENI_SCRIPT_END -->",
        )
    css = YARDENI_CSS.read_text(encoding="utf-8")
    js = YARDENI_JS.read_text(encoding="utf-8")
    js = js.replace("</script>", "<\\/script>").replace("</Script>", "<\\/Script>")
    css_block = f"/* YARDENI_CSS_BEGIN */\n{css}\n/* YARDENI_CSS_END */"
    js_block = (
        "<!-- YARDENI_SCRIPT_BEGIN -->\n<script>\n"
        f"{js}\n</script>\n<!-- YARDENI_SCRIPT_END -->"
    )
    return css_block, js_block


def _iss_close_pages(url_base: str) -> dict[str, float]:
    """Дневные close с ISS, страницами по 500."""
    out: dict[str, float] = {}
    start = 0
    while start <= 20000:
        payload = _curl_json(f"{url_base}&start={start}")
        if not payload:
            break
        block = payload.get("candles") or {}
        cols = block.get("columns") or []
        idx = {name: i for i, name in enumerate(cols)}
        chunk = block.get("data") or []
        if not chunk:
            break
        for row in chunk:
            begin_i = idx.get("begin")
            close_i = idx.get("close")
            if begin_i is None or close_i is None:
                continue
            stamp = str(row[begin_i] or "")[:10]
            close = _num(row[close_i])
            if stamp and close is not None:
                out[stamp] = close
        if len(chunk) < 500:
            break
        start += len(chunk)
    return out


def _read_asset_race_cache() -> dict[str, dict[str, float]]:
    series = {"LQDT": {}, "RGBITR": {}, "MCFTR": {}}
    if not ASSET_RACE_CSV.exists():
        return series
    with ASSET_RACE_CSV.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            stamp = str(row.get("date") or "")[:10]
            if not stamp:
                continue
            for key in series:
                value = _num(row.get(key.lower()) or row.get(key))
                if value is not None:
                    series[key][stamp] = value
    return series


def _write_asset_race_cache(series: dict[str, dict[str, float]]) -> None:
    dates = sorted(set(series["LQDT"]) | set(series["RGBITR"]) | set(series["MCFTR"]))
    ASSET_RACE_CSV.parent.mkdir(parents=True, exist_ok=True)
    with ASSET_RACE_CSV.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["date", "lqdt", "rgbitr", "mcftr"])
        writer.writeheader()
        for stamp in dates:
            writer.writerow(
                {
                    "date": stamp,
                    "lqdt": series["LQDT"].get(stamp, ""),
                    "rgbitr": series["RGBITR"].get(stamp, ""),
                    "mcftr": series["MCFTR"].get(stamp, ""),
                }
            )


def build_asset_race_for_dashboard() -> dict:
    """LQDT, RGBITR и MCFTR с одной стартовой даты. Обновляется вместе со свечами ISS."""
    series = _read_asset_race_cache()
    indices_path = CLEAN / "indices_daily.csv"
    if indices_path.exists():
        with indices_path.open(encoding="utf-8", newline="") as handle:
            for row in csv.DictReader(handle):
                name = row.get("index") or ""
                if name not in ("RGBITR", "MCFTR"):
                    continue
                stamp = str(row.get("date") or "")[:10]
                close = _num(row.get("close"))
                if stamp and close is not None and stamp not in series[name]:
                    series[name][stamp] = close

    skip = os.environ.get("SKIP_ISS_CANDLES") == "1" and os.environ.get("FORCE_ASSET_RACE") != "1"
    today = now_msk().date().isoformat()
    last_cached = max((max(vals) for vals in series.values() if vals), default="")
    if (not skip and last_cached < today) or not series["LQDT"]:
        end = today
        lqdt = {}
        lqdt.update(
            _iss_close_pages(
                "https://iss.moex.com/iss/engines/stock/markets/shares/boards/TQTF/securities/LQDT/candles.json"
                f"?interval=24&from=2024-07-01&till=2026-06-21&iss.meta=off"
            )
        )
        lqdt.update(
            _iss_close_pages(
                "https://iss.moex.com/iss/engines/stock/markets/shares/boards/TQBR/securities/LQDT/candles.json"
                f"?interval=24&from=2026-06-22&till={end}&iss.meta=off"
            )
        )
        if lqdt:
            series["LQDT"] = lqdt
        for name in ("RGBITR", "MCFTR"):
            got = _iss_close_pages(
                "https://iss.moex.com/iss/engines/stock/markets/index/securities/"
                f"{name}/candles.json?interval=24&from=2024-07-01&till={end}&iss.meta=off"
            )
            if got:
                series[name].update(got)
        if series["LQDT"] and series["RGBITR"] and series["MCFTR"]:
            _write_asset_race_cache(series)
            print(
                "asset race "
                f"LQDT={len(series['LQDT'])} RGBITR={len(series['RGBITR'])} MCFTR={len(series['MCFTR'])}"
            )

    common = sorted(
        stamp
        for stamp in set(series["LQDT"]) & set(series["RGBITR"]) & set(series["MCFTR"])
        if stamp >= ASSET_RACE_START
    )
    if len(common) < 2:
        return {"ok": False, "note": "Нет общего ряда LQDT, RGBITR и MCFTR.", "points": []}
    base = common[0]
    points = []
    for stamp in common:
        points.append(
            {
                "d": stamp,
                "lq": series["LQDT"][stamp],
                "rg": series["RGBITR"][stamp],
                "mc": series["MCFTR"][stamp],
            }
        )
    last = points[-1]
    return {
        "ok": True,
        "start": base,
        "asOf": last["d"],
        "points": points,
        "last": {
            "lqdt": last["lq"],
            "rgbitr": last["rg"],
            "mcftr": last["mc"],
            "lqdtRet": (last["lq"] / series["LQDT"][base] - 1) * 100,
            "rgbitrRet": (last["rg"] / series["RGBITR"][base] - 1) * 100,
            "mcftrRet": (last["mc"] / series["MCFTR"][base] - 1) * 100,
        },
    }


def build_macro_pulse_for_dashboard() -> dict:
    """Глубокие макро-индикаторы РФ; soft-fail + кэш data/macro_pulse.json."""
    try:
        from scripts.fetch_macro_pulse import build_macro_pulse_soft, write_cache
    except Exception as exc:  # noqa: BLE001
        print(f"macroPulse: soft-fail import ({exc})")
        return {"ok": False, "note": f"import: {exc}", "indicators": [], "verdict": {}}
    try:
        payload = build_macro_pulse_soft()
    except Exception as exc:  # noqa: BLE001
        print(f"macroPulse: soft-fail build ({exc})")
        return {"ok": False, "note": f"build: {exc}", "indicators": [], "verdict": {}}
    try:
        write_cache(payload)
    except OSError:
        pass
    return payload


def build_dalio_matrix_for_dashboard() -> dict:
    """Матрица Далио и поворот Дракенмиллера по уже собранным рядам."""
    try:
        from scripts.dalio_druckenmiller import build_dalio_druckenmiller, load_cached_payloads
    except Exception as exc:  # noqa: BLE001
        print(f"dalioMatrix: soft-fail import ({exc})")
        return {"ok": False, "note": f"import: {exc}"}
    try:
        yardeni, pulse, composite = load_cached_payloads(DERIVED)
        # Сборщики Ярдени и макро-пульса пишут свежий кэш в data/.
        fresh_y, fresh_p, _ = load_cached_payloads(ROOT / "data")
        if fresh_y.get("indicators"):
            yardeni = fresh_y
        if fresh_p.get("indicators"):
            pulse = fresh_p
        return build_dalio_druckenmiller(yardeni, pulse, composite)
    except Exception as exc:  # noqa: BLE001
        print(f"dalioMatrix: soft-fail build ({exc})")
        return {"ok": False, "note": f"build: {exc}"}


def _inline_chart_lab_scripts() -> str:
    chunks: list[str] = []
    for path, tag in (
        (CANDLE_TIERS_JS, "CANDLE_TIERS"),
        (TIME_ALIGN_JS, "TIME_ALIGN"),
        (STRUCTURE_MARKUP_JS, "STRUCTURE_MARKUP"),
        (SERIES_RESOLVER_JS, "SERIES_RESOLVER"),
        (CHART_LAB_JS, "CHART_LAB"),
    ):
        if not path.exists():
            chunks.append(f"<!-- {tag}_MISSING -->")
            continue
        js = path.read_text(encoding="utf-8")
        js = js.replace("</script>", "<\\/script>").replace("</Script>", "<\\/Script>")
        chunks.append(f"<!-- {tag}_SCRIPT_BEGIN -->\n<script>\n{js}\n</script>\n<!-- {tag}_SCRIPT_END -->")
    return "\n".join(chunks)


def _inline_pair(css_path: Path, js_path: Path, tag: str) -> tuple[str, str]:
    if not css_path.exists() or not js_path.exists():
        print(f"{tag.lower()} unavailable: нет {css_path.name} / {js_path.name}")
        return (
            f"/* {tag}_CSS_BEGIN */\n/* missing */\n/* {tag}_CSS_END */",
            f"<!-- {tag}_SCRIPT_BEGIN -->\n<!-- missing -->\n<!-- {tag}_SCRIPT_END -->",
        )
    css = css_path.read_text(encoding="utf-8")
    js = js_path.read_text(encoding="utf-8")
    js = js.replace("</script>", "<\\/script>").replace("</Script>", "<\\/Script>")
    return (
        f"/* {tag}_CSS_BEGIN */\n{css}\n/* {tag}_CSS_END */",
        f"<!-- {tag}_SCRIPT_BEGIN -->\n<script>\n{js}\n</script>\n<!-- {tag}_SCRIPT_END -->",
    )


def _inline_wyckoff_assets() -> tuple[str, str]:
    if not WYCKOFF_CSS.exists() or not WYCKOFF_JS.exists():
        print("wyckoff unavailable: нет wyckoff.css / wyckoff.js")
        return (
            "/* WYCKOFF_CSS_BEGIN */\n/* missing */\n/* WYCKOFF_CSS_END */",
            "<!-- WYCKOFF_SCRIPT_BEGIN -->\n<!-- missing -->\n<!-- WYCKOFF_SCRIPT_END -->",
        )
    css = WYCKOFF_CSS.read_text(encoding="utf-8")
    js = WYCKOFF_JS.read_text(encoding="utf-8")
    js = js.replace("</script>", "<\\/script>").replace("</Script>", "<\\/Script>")
    css_block = f"/* WYCKOFF_CSS_BEGIN */\n{css}\n/* WYCKOFF_CSS_END */"
    js_block = (
        "<!-- WYCKOFF_SCRIPT_BEGIN -->\n<script>\n"
        f"{js}\n</script>\n<!-- WYCKOFF_SCRIPT_END -->"
    )
    return css_block, js_block


def _inline_dalio_assets() -> tuple[str, str]:
    if not DALIO_CSS.exists() or not DALIO_JS.exists():
        print("dalio unavailable: нет dalio-matrix.css / dalio-matrix.js")
        return (
            "/* DALIO_CSS_BEGIN */\n/* missing */\n/* DALIO_CSS_END */",
            "<!-- DALIO_SCRIPT_BEGIN -->\n<!-- missing -->\n<!-- DALIO_SCRIPT_END -->",
        )
    css = DALIO_CSS.read_text(encoding="utf-8")
    js = DALIO_JS.read_text(encoding="utf-8")
    js = js.replace("</script>", "<\\/script>").replace("</Script>", "<\\/Script>")
    css_block = f"/* DALIO_CSS_BEGIN */\n{css}\n/* DALIO_CSS_END */"
    js_block = (
        "<!-- DALIO_SCRIPT_BEGIN -->\n<script>\n"
        f"{js}\n</script>\n<!-- DALIO_SCRIPT_END -->"
    )
    return css_block, js_block


def _inline_macro_pulse_assets() -> tuple[str, str]:
    if not MACRO_PULSE_CSS.exists() or not MACRO_PULSE_JS.exists():
        print("macro-pulse unavailable: нет macro-pulse.css / macro-pulse.js")
        return (
            "/* MACRO_PULSE_CSS_BEGIN */\n/* missing */\n/* MACRO_PULSE_CSS_END */",
            "<!-- MACRO_PULSE_SCRIPT_BEGIN -->\n<!-- missing -->\n<!-- MACRO_PULSE_SCRIPT_END -->",
        )
    css = MACRO_PULSE_CSS.read_text(encoding="utf-8")
    js = MACRO_PULSE_JS.read_text(encoding="utf-8")
    js = js.replace("</script>", "<\\/script>").replace("</Script>", "<\\/Script>")
    css_block = f"/* MACRO_PULSE_CSS_BEGIN */\n{css}\n/* MACRO_PULSE_CSS_END */"
    js_block = (
        "<!-- MACRO_PULSE_SCRIPT_BEGIN -->\n<script>\n"
        f"{js}\n</script>\n<!-- MACRO_PULSE_SCRIPT_END -->"
    )
    return css_block, js_block


def build_financial_velocity_for_dashboard() -> dict:
    """Financial Velocity vs GDP/M2; CSV data/financial_velocity.csv (soft-fail)."""
    fv_csv = ROOT / "data" / "financial_velocity.csv"
    try:
        from scripts.financial_velocity import build_dashboard_payload
    except Exception as exc:  # noqa: BLE001
        print(f"financialVelocity: soft-fail import ({exc})")
        return {"ok": False, "error": f"import: {exc}", "series": [], "verdict": {}}
    try:
        refresh = not fv_csv.exists()
        return build_dashboard_payload(refresh=refresh)
    except Exception as exc:  # noqa: BLE001
        print(f"financialVelocity: soft-fail build ({exc})")
        return {"ok": False, "error": f"build: {exc}", "series": [], "verdict": {}}


def _inline_financial_velocity_assets() -> tuple[str, str]:
    if not FINANCIAL_VELOCITY_CSS.exists() or not FINANCIAL_VELOCITY_JS.exists():
        print("financial-velocity unavailable: нет financial-velocity.css / financial-velocity.js")
        return (
            "/* FINANCIAL_VELOCITY_CSS_BEGIN */\n/* missing */\n/* FINANCIAL_VELOCITY_CSS_END */",
            "<!-- FINANCIAL_VELOCITY_SCRIPT_BEGIN -->\n<!-- missing -->\n<!-- FINANCIAL_VELOCITY_SCRIPT_END -->",
        )
    css = FINANCIAL_VELOCITY_CSS.read_text(encoding="utf-8")
    js = FINANCIAL_VELOCITY_JS.read_text(encoding="utf-8")
    js = js.replace("</script>", "<\\/script>").replace("</Script>", "<\\/Script>")
    css_block = f"/* FINANCIAL_VELOCITY_CSS_BEGIN */\n{css}\n/* FINANCIAL_VELOCITY_CSS_END */"
    js_block = (
        "<!-- FINANCIAL_VELOCITY_SCRIPT_BEGIN -->\n<script>\n"
        f"{js}\n</script>\n<!-- FINANCIAL_VELOCITY_SCRIPT_END -->"
    )
    return css_block, js_block


def _inline_bullish_percent_assets() -> tuple[str, str]:
    if not BULLISH_PERCENT_CSS.exists() or not BULLISH_PERCENT_JS.exists():
        raise FileNotFoundError("нет bullish-percent.css / bullish-percent.js")
    css = BULLISH_PERCENT_CSS.read_text(encoding="utf-8")
    js = BULLISH_PERCENT_JS.read_text(encoding="utf-8")
    js = js.replace("</script>", "<\\/script>").replace("</Script>", "<\\/Script>")
    css_block = f"/* BULLISH_PERCENT_CSS_BEGIN */\n{css}\n/* BULLISH_PERCENT_CSS_END */"
    js_block = (
        "<!-- BULLISH_PERCENT_SCRIPT_BEGIN -->\n<script>\n"
        f"{js}\n</script>\n<!-- BULLISH_PERCENT_SCRIPT_END -->"
    )
    return css_block, js_block


def _inline_sentiment_hub_assets() -> tuple[str, str]:
    if not SENTIMENT_HUB_CSS.exists() or not SENTIMENT_HUB_JS.exists():
        print(
            "sentimentHub: skip inline — нет sentiment-hub.css / sentiment-hub.js "
            "(ветка без хаба: плейсхолдеры останутся пустыми)"
        )
        return "", ""
    css = SENTIMENT_HUB_CSS.read_text(encoding="utf-8")
    js_parts: list[str] = []
    if PCR_IMOEX_WIDGET_JS.exists():
        js_parts.append(PCR_IMOEX_WIDGET_JS.read_text(encoding="utf-8"))
    js_parts.append(SENTIMENT_HUB_JS.read_text(encoding="utf-8"))
    js = "\n".join(js_parts)
    js = js.replace("</script>", "<\\/script>").replace("</Script>", "<\\/Script>")
    css_block = f"/* SENTIMENT_HUB_CSS_BEGIN */\n{css}\n/* SENTIMENT_HUB_CSS_END */"
    js_block = (
        "<!-- SENTIMENT_HUB_SCRIPT_BEGIN -->\n<script>\n"
        f"{js}\n</script>\n<!-- SENTIMENT_HUB_SCRIPT_END -->"
    )
    return css_block, js_block


def _inline_chart_draw_assets() -> tuple[str, str]:
    if not CHART_DRAW_CSS.exists() or not CHART_DRAW_JS.exists():
        print(
            "chartDraw: skip inline — нет chart-draw-overlay.css / chart-draw-overlay.js"
        )
        return "", ""
    css = CHART_DRAW_CSS.read_text(encoding="utf-8")
    js = CHART_DRAW_JS.read_text(encoding="utf-8")
    js = js.replace("</script>", "<\\/script>").replace("</Script>", "<\\/Script>")
    css_block = f"/* CHART_DRAW_CSS_BEGIN */\n{css}\n/* CHART_DRAW_CSS_END */"
    js_block = (
        "<!-- CHART_DRAW_SCRIPT_BEGIN -->\n<script>\n"
        f"{js}\n</script>\n<!-- CHART_DRAW_SCRIPT_END -->"
    )
    return css_block, js_block


def build_seasonality_for_dashboard() -> dict:
    """Сезонность рынка РФ: 12 месяцев; soft-fail при отсутствии истории."""
    try:
        from scripts.calc_seasonality import build_seasonality_payload, write_seasonality_json
    except Exception as exc:  # noqa: BLE001
        print(f"seasonality: soft-fail import ({exc})")
        return {"ok": False, "note": f"import: {exc}", "items": {}, "favorites_next": []}
    try:
        payload = build_seasonality_payload()
    except Exception as exc:  # noqa: BLE001
        print(f"seasonality: soft-fail build ({exc})")
        return {"ok": False, "note": f"build: {exc}", "items": {}, "favorites_next": []}
    try:
        write_seasonality_json(payload)
    except OSError:
        pass
    return payload


def _inline_seasonality_assets() -> tuple[str, str]:
    if not SEASONALITY_CSS.exists() or not SEASONALITY_JS.exists():
        print("seasonality unavailable: нет seasonality.css / seasonality.js")
        return (
            "/* SEASONALITY_CSS_BEGIN */\n/* missing */\n/* SEASONALITY_CSS_END */",
            "<!-- SEASONALITY_SCRIPT_BEGIN -->\n<!-- missing -->\n<!-- SEASONALITY_SCRIPT_END -->",
        )
    css = SEASONALITY_CSS.read_text(encoding="utf-8")
    js = SEASONALITY_JS.read_text(encoding="utf-8")
    js = js.replace("</script>", "<\\/script>").replace("</Script>", "<\\/Script>")
    css_block = f"/* SEASONALITY_CSS_BEGIN */\n{css}\n/* SEASONALITY_CSS_END */"
    js_block = (
        "<!-- SEASONALITY_SCRIPT_BEGIN -->\n<script>\n"
        f"{js}\n</script>\n<!-- SEASONALITY_SCRIPT_END -->"
    )
    return css_block, js_block


def build_sentiment_ad_for_dashboard(series: dict) -> dict:
    try:
        from scripts.sentiment_stack import build_moex_ad_pack

        pack = build_moex_ad_pack(series)
        print(
            f"sentimentAd ok={pack.get('ok')} as_of={pack.get('as_of')} "
            f"n={len(pack.get('history') or [])}"
        )
        return pack
    except Exception as exc:  # noqa: BLE001
        print(f"sentimentAd: soft-fail ({exc})")
        return {"ok": False, "note": str(exc), "history": []}


def build_sentiment_pcr_for_dashboard() -> dict:
    try:
        from scripts.sentiment_stack import build_imoex_pcr_pack

        pack = build_imoex_pcr_pack()
        print(
            f"sentimentPcr ok={pack.get('ok')} as_of={pack.get('as_of')} "
            f"zone={pack.get('zone')}"
        )
        return pack
    except Exception as exc:  # noqa: BLE001
        print(f"sentimentPcr: soft-fail ({exc})")
        return {"ok": False, "note": str(exc), "history": []}


def build_sentiment_brief_for_dashboard(
    bullish_percent: dict,
    futoi: dict,
    rvi_pack: dict,
    ad_pack: dict | None = None,
    pcr_pack: dict | None = None,
) -> dict:
    try:
        from scripts.sentiment_brief import build_sentiment_brief

        return build_sentiment_brief(
            bullish_percent=bullish_percent,
            futoi=futoi,
            rvi_pack=rvi_pack,
            ad_pack=ad_pack,
            pcr_pack=pcr_pack,
        )
    except Exception as exc:  # noqa: BLE001
        print(f"sentimentBrief: soft-fail ({exc})")
        return {"ok": False, "note": str(exc)}


def build_sentiment_rvi_for_dashboard(series: dict) -> dict:
    """IMOEX + RVI (+ SMA20/BB) для вкладки «Страх» в хабе настроения."""
    imoex = series.get("IMOEX") or {}
    rvi_m = series.get("RVI") or {}
    dates = sorted(set(imoex.keys()) & set(rvi_m.keys()))
    if len(dates) < 40:
        return {"ok": False, "note": "мало пересечений RVI и IMOEX", "history": []}
    dates = dates[-420:]
    rvi_vals = [float(rvi_m[d]) for d in dates]
    hist: list[dict] = []
    win = 20
    for i, d in enumerate(dates):
        sl = rvi_vals[max(0, i - win + 1) : i + 1]
        sma = sum(sl) / len(sl)
        var = sum((x - sma) ** 2 for x in sl) / len(sl)
        std = var**0.5
        hist.append(
            {
                "date": d,
                "imoex": float(imoex[d]),
                "rvi": rvi_vals[i],
                "sma20": sma,
                "bb_upper": sma + 2 * std,
                "bb_lower": sma - 2 * std,
            }
        )
    last = hist[-1] if hist else {}
    zone = "neutral"
    if last.get("rvi") is not None:
        if last["rvi"] <= 22:
            zone = "complacency"
        elif last["rvi"] >= 45:
            zone = "fear"
    return {
        "ok": True,
        "as_of": dates[-1],
        "zone": zone,
        "note": "Низкий RVI — самоуспокоение (на графике перевёрнутая шкала). Высокий RVI — страх, контрциклически ближе к дну.",
        "history": hist,
    }


def build_futoi_sentiment_for_dashboard() -> dict:
    """AAII-РФ / NAAIM-РФ; soft-fail + кэш."""
    try:
        from scripts.futoi_sentiment import build_payload, load_cached, write_payload
    except Exception as exc:  # noqa: BLE001
        print(f"futoiSentiment: soft-fail import ({exc})")
        return {"ok": False, "note": f"import: {exc}"}
    try:
        payload = build_payload()
    except Exception as exc:  # noqa: BLE001
        print(f"futoiSentiment: soft-fail build ({exc})")
        payload = {"ok": False, "note": f"build: {exc}"}
    if not payload.get("ok"):
        cached = load_cached()
        if cached and cached.get("ok"):
            cached = dict(cached)
            cached["stale"] = True
            payload = cached
    try:
        write_payload(payload)
    except OSError:
        pass
    aaii = ((payload.get("aaii") or {}).get("value"))
    naaim = ((payload.get("naaim") or {}).get("value"))
    print(
        f"futoiSentiment ok={payload.get('ok')} as_of={payload.get('as_of')} "
        f"aaii={None if aaii is None else round(float(aaii), 1)} "
        f"naaim={None if naaim is None else round(float(naaim), 1)}"
    )
    return payload


def build_retail_flows_for_dashboard() -> dict:
    """Месячные потоки розницы, СЧА фондов и RGBI; soft-fail + кэш."""
    try:
        from scripts.retail_flows import build_payload, load_cached, write_payload
    except Exception as exc:  # noqa: BLE001
        print(f"retailFlows: soft-fail import ({exc})")
        return {"ok": False, "note": f"import: {exc}"}
    try:
        payload = build_payload()
    except Exception as exc:  # noqa: BLE001
        print(f"retailFlows: soft-fail build ({exc})")
        payload = {"ok": False, "note": f"build: {exc}"}
    if not payload.get("ok"):
        cached = load_cached()
        if cached and cached.get("ok"):
            cached = dict(cached)
            cached["stale"] = True
            payload = cached
    try:
        write_payload(payload)
    except OSError:
        pass
    print(
        f"retailFlows ok={payload.get('ok')} as_of={payload.get('as_of')} "
        f"moex={(payload.get('moex') or {}).get('period')} "
        f"cbr={(payload.get('cbr') or {}).get('retail_equity_net_bln')} "
        f"equity_share={(payload.get('funds') or {}).get('equity_share')}"
    )
    return payload


def build_forts_basis_for_dashboard() -> dict:
    """Базис / вменённая ставка / фандинг FORTS; soft-fail + кэш."""
    try:
        from scripts.forts_basis import build_forts_basis_payload, write_forts_basis_json
    except Exception as exc:  # noqa: BLE001
        print(f"fortsBasis: soft-fail import ({exc})")
        return {"ok": False, "note": f"import: {exc}", "macro": [], "equities": [], "screener": {}}
    try:
        payload = build_forts_basis_payload()
    except Exception as exc:  # noqa: BLE001
        print(f"fortsBasis: soft-fail build ({exc})")
        return {"ok": False, "note": f"build: {exc}", "macro": [], "equities": [], "screener": {}}
    try:
        write_forts_basis_json(payload)
    except OSError:
        pass
    return payload


def _inline_forts_basis_assets() -> tuple[str, str]:
    if not FORTS_BASIS_CSS.exists() or not FORTS_BASIS_JS.exists():
        print("forts-basis unavailable: нет forts-basis.css / forts-basis.js")
        return (
            "/* FORTS_BASIS_CSS_BEGIN */\n/* missing */\n/* FORTS_BASIS_CSS_END */",
            "<!-- FORTS_BASIS_SCRIPT_BEGIN -->\n<!-- missing -->\n<!-- FORTS_BASIS_SCRIPT_END -->",
        )
    css = FORTS_BASIS_CSS.read_text(encoding="utf-8")
    js = FORTS_BASIS_JS.read_text(encoding="utf-8")
    js = js.replace("</script>", "<\\/script>").replace("</Script>", "<\\/Script>")
    css_block = f"/* FORTS_BASIS_CSS_BEGIN */\n{css}\n/* FORTS_BASIS_CSS_END */"
    js_block = (
        "<!-- FORTS_BASIS_SCRIPT_BEGIN -->\n<script>\n"
        f"{js}\n</script>\n<!-- FORTS_BASIS_SCRIPT_END -->"
    )
    return css_block, js_block


def _inline_svg_lupa_assets() -> tuple[str, str]:
    if not SVG_LUPA_CSS.exists() or not SVG_LUPA_JS.exists():
        print("svg-lupa unavailable: нет svg-lupa.css / svg-lupa.js — сборка без лупы")
        return (
            "/* SVG_LUPA_CSS_BEGIN */\n/* missing svg-lupa.css */\n/* SVG_LUPA_CSS_END */",
            "<!-- SVG_LUPA_SCRIPT_BEGIN -->\n<!-- missing svg-lupa.js -->\n<!-- SVG_LUPA_SCRIPT_END -->",
        )
    css = SVG_LUPA_CSS.read_text(encoding="utf-8")
    js = SVG_LUPA_JS.read_text(encoding="utf-8")
    js = js.replace("</script>", "<\\/script>").replace("</Script>", "<\\/Script>")
    css_block = f"/* SVG_LUPA_CSS_BEGIN */\n{css}\n/* SVG_LUPA_CSS_END */"
    js_block = (
        "<!-- SVG_LUPA_SCRIPT_BEGIN -->\n<script>\n"
        f"{js}\n</script>\n<!-- SVG_LUPA_SCRIPT_END -->"
    )
    return css_block, js_block


def _rrg_align_closes(
    own: dict[str, float], dates: list[str]
) -> tuple[list[float | None], int]:
    arr: list[float | None] = []
    hit = 0
    for d in dates:
        v = own.get(d)
        if v is None:
            arr.append(None)
        else:
            arr.append(float(v))
            hit += 1
    return arr, hit


def _rrg_stock_series_from_history(
    history: dict[str, list[dict]] | None,
) -> dict[str, dict[str, float]]:
    """time/close из history → {ticker: {date: close}}."""
    out: dict[str, dict[str, float]] = defaultdict(dict)
    for ticker, rows in (history or {}).items():
        for row in rows:
            stamp = str(row.get("time") or row.get("date") or "")[:10]
            close = _num(row.get("close"))
            if stamp and close is not None:
                out[ticker][stamp] = float(close)
    return out


def build_rrg_payload(
    series: dict[str, dict[str, float]],
    history: dict[str, list[dict]] | None = None,
) -> dict:
    """Дневные close для RRG: сектора vs IMOEX + drilldown акций vs индекс сектора."""
    codes = [RRG_BENCHMARK] + [code for code, _short, _title in RRG_SECTORS]
    bench = series.get(RRG_BENCHMARK) or {}
    dates = sorted(bench)[-RRG_MAX_DAYS:]
    closes: dict[str, list[float | None]] = {}
    coverage: dict[str, int] = {}
    for code in codes:
        arr, hit = _rrg_align_closes(series.get(code) or {}, dates)
        closes[code] = arr
        coverage[code] = hit

    stock_series = _rrg_stock_series_from_history(history)
    # Добираем/дополняем акции из prices_daily (длинные ряды).
    needed_stocks = {
        ticker
        for members in RRG_SECTOR_STOCKS.values()
        for ticker, _short, _title in members
    }
    prices_path = CLEAN / "prices_daily.csv"
    # Канон кнопки → тикер в CSV (если переименован).
    price_aliases = {"SURG": ("SURG", "SNGS"), "FIVE": ("FIVE", "X5")}
    wanted_price_names = set(needed_stocks)
    for alts in price_aliases.values():
        wanted_price_names.update(alts)
    if wanted_price_names and prices_path.exists():
        with prices_path.open(encoding="utf-8", newline="") as handle:
            for row in csv.DictReader(handle):
                ticker = row.get("ticker") or ""
                if ticker not in wanted_price_names:
                    continue
                stamp = row.get("date") or ""
                close = _num(row.get("close_adj"))
                if close is None:
                    close = _num(row.get("close"))
                if stamp and close is not None:
                    stock_series[ticker][stamp] = float(close)
    # Прокидываем алиасы в канонические ключи.
    for canon, alts in price_aliases.items():
        if len(stock_series.get(canon) or {}) >= 60:
            continue
        for alt in alts:
            if alt != canon and stock_series.get(alt):
                stock_series[canon] = dict(stock_series[alt])
                break

    drilldowns: dict[str, dict] = {}
    for code, short, title in RRG_SECTORS:
        members = RRG_SECTOR_STOCKS.get(code) or ()
        d_closes: dict[str, list[float | None]] = {code: closes.get(code) or [None] * len(dates)}
        d_cov: dict[str, int] = {code: coverage.get(code) or 0}
        d_sectors = []
        for ticker, t_short, t_title in members:
            arr, hit = _rrg_align_closes(stock_series.get(ticker) or {}, dates)
            # Пропускаем бумаги без ряда — иначе таблица засоряется «нет ряда».
            if hit < 60:
                continue
            d_closes[ticker] = arr
            d_cov[ticker] = hit
            d_sectors.append({"code": ticker, "short": t_short, "title": t_title})
        drilldowns[code] = {
            "parent": "moex_sectors_iss",
            "code": code,
            "short": short,
            "title": title,
            "benchmark": code,
            "sectors": d_sectors,
            "dates": dates,
            "closes": d_closes,
            "coverage": d_cov,
            "label": f"{title} · акции vs {short}",
            "note": (
                f"RRG внутри сектора {title}: бумаги относительно индекса {code}. "
                "Клик «← Сектора» возвращает на рынок."
            ),
        }

    from scripts.stock_radar_div import compute_rrg_radar_metrics, ticker_sector_map

    payload = {
        "universe": "moex_sectors_iss",
        "universes": [
            {
                "id": "moex_sectors_iss",
                "label": "Сектора МОЕХ (ISS)",
                "benchmark": RRG_BENCHMARK,
            }
        ],
        "benchmark": RRG_BENCHMARK,
        "sectors": [
            {"code": code, "short": short, "title": title} for code, short, title in RRG_SECTORS
        ],
        "ticker_sector": ticker_sector_map(RRG_SECTOR_STOCKS),
        "dates": dates,
        "closes": closes,
        "coverage": coverage,
        "drilldowns": drilldowns,
        "params": {"ratio_len": 14, "mom_len": 14, "norm_len": 45, "tail_len": 6},
        "note": (
            "RRG Multi-TF Confluence · порт Pine на ISS. "
            f"Бенчмарк {RRG_BENCHMARK} (аналог IRUS на TV). "
            "Клик по сектору — RRG акций внутри сектора."
        ),
    }
    # Фазы RRG + SCTR для радара: на сборке, без зависимости от порядка <script>.
    metrics = compute_rrg_radar_metrics(payload, RRG_AGENT_JS)
    phases = metrics.get("sector_phases") or {}
    sctr = metrics.get("sctr") or {"mode": "tactical", "sectors": {}, "tickers": {}}
    payload["sector_phases"] = phases
    payload["sctr"] = sctr
    print(
        f"rrg sector_phases n={len(phases)} "
        f"sctr_tickers={len(sctr.get('tickers') or {})} "
        f"sctr_sectors={len(sctr.get('sectors') or {})}"
    )
    return payload


def five_year_price_anchors() -> dict[str, dict]:
    """Своя 5-летняя медиана цены без окна 2022 — якорь медианы P/E при текущей прибыли."""
    path = CLEAN / "prices_daily.csv"
    series: dict[str, list[tuple[str, float]]] = defaultdict(list)
    if not path.exists():
        return {}
    with path.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            ticker = str(row.get("ticker") or "").upper()
            stamp = str(row.get("date") or "")[:10]
            close = _num(row.get("close_adj"))
            if close is None:
                close = _num(row.get("close"))
            if ticker and stamp and close is not None and close > 0:
                series[ticker].append((stamp, float(close)))
    out: dict[str, dict] = {}
    for ticker, rows in series.items():
        rows.sort()
        last_stamp, last_px = rows[-1]
        try:
            start = (date.fromisoformat(last_stamp) - timedelta(days=365 * 5 + 2)).isoformat()
        except ValueError:
            continue
        vals = sorted(px for stamp, px in rows if stamp >= start and not stamp.startswith("2022-"))
        if len(vals) < 200 or last_px <= 0:
            continue
        mid = len(vals) // 2
        med = vals[mid] if len(vals) % 2 else (vals[mid - 1] + vals[mid]) / 2.0
        out[ticker] = {
            "pe_median_ratio": med / last_px,
            "pe_hist_n": len(vals),
            "pe_anchor_asof": last_stamp,
        }
    if "SBER" in out and "SBERP" not in out:
        out["SBERP"] = dict(out["SBER"])
    return out


def build_stock_fund_for_dashboard(ps_rows: list[dict]) -> dict:
    """Фундаментал + дневные P/E, ND/EBITDA, грейд качества для радара акций."""
    from scripts.fetch_fundamentals import (
        OUT as FUND_CSV,
        enrich_with_mcap,
        fetch_and_write,
        load_existing,
    )

    # Опционально обновить CSV (CI/локально). Soft-fail внутри fetch.
    if os.environ.get("SKIP_FUNDAMENTALS_FETCH") != "1":
        try:
            fetch_and_write(keep_on_fail=True)
        except Exception as exc:  # noqa: BLE001
            print(f"fundamentals fetch soft-fail: {exc}")

    raw = load_existing()
    if not raw and FUND_CSV.exists():
        raw = load_existing()
    mcap: dict[str, float | None] = {}
    for row in ps_rows:
        ticker = str(row.get("ticker") or "").upper()
        cap = _num(row.get("mcap_bn"))
        if ticker:
            mcap[ticker] = cap
        # алиасы из поля tickers
        for part in str(row.get("tickers") or "").replace(",", " ").split():
            t = part.strip().upper()
            if t and t not in mcap:
                mcap[t] = cap
    # FIVE/X5
    if mcap.get("FIVE") is None and mcap.get("X5") is not None:
        mcap["FIVE"] = mcap["X5"]
    if mcap.get("X5") is None and mcap.get("FIVE") is not None:
        mcap["X5"] = mcap["FIVE"]

    enriched = enrich_with_mcap(list(raw.values()), mcap)
    items = {row["ticker"]: row for row in enriched if row.get("ticker")}
    anchors = five_year_price_anchors()
    for ticker, row in items.items():
        anchor = anchors.get(ticker)
        if anchor:
            row.update(anchor)
    grades = {"A": 0, "B": 0, "C": 0, "D": 0}
    for row in items.values():
        g = row.get("grade") or "C"
        grades[g] = grades.get(g, 0) + 1
    print(f"stock_fund n={len(items)} grades={grades}")
    return {
        "as_of": now_msk().strftime("%Y-%m-%d"),
        "source": "smart-lab.ru/q/shares_fundamental/ + live mcap",
        "items": items,
        "grades": grades,
        "note": (
            "P/E и EV/EBITDA считаются от свежей капитализации / LTM из fundamentals.csv. "
            "Грейд A: ND/EBITDA<1.5 + ROE>15% + P/E<8. D — убыток или ND/EBITDA≥3.5."
        ),
    }


def build_stock_div_for_dashboard(ps_rows: list[dict], bars: dict) -> dict:
    """Див.% для радара акций: ISS soft-fail + справочник forecast."""
    from scripts.stock_radar_div import build_stock_radar_div

    tickers: list[str] = []
    for row in ps_rows:
        for key in (row.get("ticker"), row.get("tickers")):
            raw = str(key or "")
            for part in raw.replace(",", " ").split():
                t = part.strip().upper()
                if t and t not in tickers:
                    tickers.append(t)
    prices: dict[str, float | None] = {}
    for ticker, series in (bars or {}).items():
        if not series:
            continue
        last = series[-1] if isinstance(series, list) else None
        close = None
        if isinstance(last, dict):
            close = _num(last.get("close"))
        prices[str(ticker).upper()] = close
    # Добираем close из prices_daily, если свечей нет.
    prices_path = CLEAN / "prices_daily.csv"
    if prices_path.exists():
        with prices_path.open(encoding="utf-8", newline="") as handle:
            for row in csv.DictReader(handle):
                t = str(row.get("ticker") or "").upper()
                if t not in tickers:
                    continue
                if prices.get(t) is not None:
                    continue
                close = _num(row.get("close_adj"))
                if close is None:
                    close = _num(row.get("close"))
                prices[t] = close
    fetch_live = os.environ.get("SKIP_ISS_CANDLES") != "1" and os.environ.get("SKIP_ISS_DIV") != "1"
    try:
        pack = build_stock_radar_div(tickers, prices, fetch_live=fetch_live)
        print(
            "stock_div "
            f"n={len(pack.get('items') or {})} "
            f"live={int(fetch_live)} "
            f"stats={pack.get('stats')}"
        )
        return pack
    except Exception as exc:  # noqa: BLE001
        print(f"stock_div soft-fail: {exc}")
        return {"as_of": "", "items": {}, "stats": {}, "note": f"soft-fail: {exc}"}


def build() -> None:
    from scripts.build_series_catalog import write_catalog

    write_catalog()
    payload = build_payload()
    stamp = now_msk()
    payload["built_at"] = stamp.strftime("%Y-%m-%dT%H:%M:%S%z")
    payload["built_at_label"] = stamp.strftime("%d.%m.%Y %H:%M МСК")
    ba_css, ba_js = _inline_bond_agent_assets()
    bfa_css, bfa_js = _inline_bond_floaters_assets()
    sb_css, sb_js = _inline_signal_board_assets()
    fund_css, fund_js = _inline_fundamentals_assets()
    fc_css, fc_js = _inline_finance_calc_assets()
    lw_css, lw_js = _inline_larry_williams_assets()
    mr_css, mr_js = _inline_macro_radar_assets()
    mh_css, mh_js = _inline_macro_home_assets()
    or_css, or_js = _inline_online_recursion_assets()
    pt_css, pt_js = _inline_phase_trail_assets()
    zc_css, zc_js = _inline_zone_clusters_assets()
    ro_css, ro_js = _inline_range_osc_assets()
    vt_css, vt_js = _inline_vol_terrain_assets()
    rrg_css, rrg_js = _inline_rrg_agent_assets()
    rl_css, rl_js = _inline_risk_ladder_assets()
    ce_css, ce_js = _inline_credit_equity_assets()
    is_css, is_js = _inline_indices_stocks_assets()
    pr_css, pr_js = _inline_pair(PRING_CSS, PRING_JS, "PRING")
    pr_css, pr_js = _inline_pring_steps(pr_css, pr_js)
    ps_css, ps_js = _inline_pair(PRING_STOCKS_CSS, PRING_STOCKS_JS, "PRING_STOCKS")
    pr_css = pr_css + "\n" + ps_css
    pr_js = pr_js + "\n" + ps_js
    zw_css, zw_js = _inline_zweig_rf_assets()
    bp_css, bp_js = _inline_bullish_percent_assets()
    sh_css, sh_js = _inline_sentiment_hub_assets()
    cd_css, cd_js = _inline_chart_draw_assets()
    sn_css, sn_js = _inline_seasonality_assets()
    fb_css, fb_js = _inline_forts_basis_assets()
    yd_css, yd_js = _inline_yardeni_assets()
    ms_css, ms_js = _inline_masters_assets()
    mp_css, mp_js = _inline_macro_pulse_assets()
    fv_css, fv_js = _inline_financial_velocity_assets()
    ci_css, ci_js = _inline_composite_assets()
    tp_css, tp_js = _inline_trend_panel_assets()
    dm_css, dm_js = _inline_dalio_assets()
    wy_css, wy_js = _inline_wyckoff_assets()
    mv_css, mv_js = _inline_pair(MINERVINI_CSS, MINERVINI_JS, "MINERVINI")
    cl_css = ""
    if CHART_LAB_CSS.exists():
        cl_css = (
            f"/* CHART_LAB_CSS_BEGIN */\n{CHART_LAB_CSS.read_text(encoding='utf-8')}\n"
            "/* CHART_LAB_CSS_END */"
        )
    else:
        cl_css = "/* CHART_LAB_CSS_BEGIN */\n/* missing */\n/* CHART_LAB_CSS_END */"
    rw_css, rw_js = _inline_pair(ROWLAND_CSS, ROWLAND_JS, "ROWLAND")
    pv_css, pv_js = _inline_pair(PIVOTS_CSS, PIVOTS_JS, "PIVOTS")
    ap_css, ap_js = _inline_pair(ALMANAC_PUBLISH_CSS, ALMANAC_PUBLISH_JS, "ALMANAC_PUBLISH")
    sm_css, sm_js = _inline_pair(SITE_META_CSS, SITE_META_JS, "SITE_META")
    lupa_css, lupa_js = _inline_svg_lupa_assets()
    html = (
        HTML.replace("__DATA__", _json_blob(payload))
        .replace("__LWC_SCRIPT__", _inline_lwc_script())
        .replace("__CHART_LAB_SCRIPTS__", _inline_chart_lab_scripts())
        .replace("__CHART_LAB_CSS__", cl_css)
        .replace("__BOND_AGENT_CSS__", ba_css)
        .replace("__BOND_FLOATERS_CSS__", bfa_css)
        .replace("__SIGNAL_BOARD_CSS__", sb_css)
        .replace("__FUNDAMENTALS_CSS__", fund_css)
        .replace("__BOND_AGENT_SCRIPT__", ba_js)
        .replace("__BOND_FLOATERS_SCRIPT__", bfa_js)
        .replace("__SIGNAL_BOARD_SCRIPT__", sb_js)
        .replace("__FUNDAMENTALS_SCRIPT__", fund_js)
        .replace("__FINANCE_CALC_CSS__", fc_css)
        .replace("__FINANCE_CALC_SCRIPT__", fc_js)
        .replace("__LARRY_WILLIAMS_CSS__", lw_css)
        .replace("__LARRY_WILLIAMS_SCRIPT__", lw_js)
        .replace("__MACRO_RADAR_CSS__", mr_css)
        .replace("__MACRO_RADAR_SCRIPT__", mr_js)
        .replace("__MACRO_HOME_CSS__", mh_css)
        .replace("__MACRO_HOME_SCRIPT__", mh_js)
        .replace("__ONLINE_RECURSION_CSS__", or_css)
        .replace("__ONLINE_RECURSION_SCRIPT__", or_js)
        .replace("__PHASE_TRAIL_CSS__", pt_css)
        .replace("__PHASE_TRAIL_SCRIPT__", pt_js)
        .replace("__ZONE_CLUSTERS_CSS__", zc_css)
        .replace("__ZONE_CLUSTERS_SCRIPT__", zc_js)
        .replace("__RANGE_OSC_CSS__", ro_css)
        .replace("__RANGE_OSC_SCRIPT__", ro_js)
        .replace("__VOL_TERRAIN_CSS__", vt_css)
        .replace("__VOL_TERRAIN_SCRIPT__", vt_js)
        .replace("__RRG_AGENT_CSS__", rrg_css)
        .replace("__RRG_AGENT_SCRIPT__", rrg_js)
        .replace("__RISK_LADDER_CSS__", rl_css)
        .replace("__RISK_LADDER_SCRIPT__", rl_js)
        .replace("__CREDIT_EQUITY_CSS__", ce_css)
        .replace("__CREDIT_EQUITY_SCRIPT__", ce_js)
        .replace("__INDICES_STOCKS_CSS__", is_css)
        .replace("__INDICES_STOCKS_SCRIPT__", is_js)
        .replace("__PRING_CSS__", pr_css)
        .replace("__PRING_SCRIPT__", _inline_plotly_script() + "\n" + pr_js)
        .replace("__ZWEIG_RF_CSS__", zw_css)
        .replace("__ZWEIG_RF_SCRIPT__", zw_js)
        .replace("__BULLISH_PERCENT_CSS__", bp_css)
        .replace("__BULLISH_PERCENT_SCRIPT__", bp_js)
        .replace("__SENTIMENT_HUB_CSS__", sh_css)
        .replace("__SENTIMENT_HUB_SCRIPT__", sh_js)
        .replace("__CHART_DRAW_CSS__", cd_css)
        .replace("__CHART_DRAW_SCRIPT__", cd_js)
        .replace("__SEASONALITY_CSS__", sn_css)
        .replace("__SEASONALITY_SCRIPT__", sn_js)
        .replace("__FORTS_BASIS_CSS__", fb_css)
        .replace("__FORTS_BASIS_SCRIPT__", fb_js)
        .replace("__YARDENI_CSS__", yd_css)
        .replace("__YARDENI_SCRIPT__", yd_js)
        .replace("__MASTERS_CSS__", ms_css)
        .replace("__MASTERS_SCRIPT__", ms_js)
        .replace("__MACRO_PULSE_CSS__", mp_css)
        .replace("__MACRO_PULSE_SCRIPT__", mp_js)
        .replace("__FINANCIAL_VELOCITY_CSS__", fv_css)
        .replace("__FINANCIAL_VELOCITY_SCRIPT__", fv_js)
        .replace("__COMPOSITE_CSS__", ci_css)
        .replace("__COMPOSITE_SCRIPT__", ci_js)
        .replace("__TREND_PANEL_CSS__", tp_css)
        .replace("__TREND_PANEL_SCRIPT__", tp_js)
        .replace("__DALIO_CSS__", dm_css)
        .replace("__DALIO_SCRIPT__", dm_js)
        .replace("__WYCKOFF_CSS__", wy_css)
        .replace("__WYCKOFF_SCRIPT__", wy_js)
        .replace("__MINERVINI_CSS__", mv_css)
        .replace("__MINERVINI_SCRIPT__", mv_js)
        .replace("__ROWLAND_CSS__", rw_css)
        .replace("__ROWLAND_SCRIPT__", rw_js)
        .replace("__PIVOTS_CSS__", pv_css)
        .replace("__PIVOTS_SCRIPT__", pv_js)
        .replace("__ALMANAC_PUBLISH_CSS__", ap_css)
        .replace("__ALMANAC_PUBLISH_SCRIPT__", ap_js)
        .replace("__SITE_META_CSS__", sm_css)
        .replace("__SITE_META_SCRIPT__", sm_js)
        .replace("__SVG_LUPA_CSS__", lupa_css)
        .replace("__SVG_LUPA_SCRIPT__", lupa_js)
    )
    # Единый автономный HTML для localhost и GitHub Pages.
    OUT.write_text(html, encoding="utf-8")
    OUT_INDEX.write_text(html, encoding="utf-8")
    if OUT.read_bytes() != OUT_INDEX.read_bytes():
        raise RuntimeError("dashboard.html and index.html diverged after build")
    kpi = payload["kpi"]
    print(
        f"wrote {OUT.relative_to(ROOT)} + {OUT_INDEX.name} "
        f"tickers={len(payload['candles']['tickers'])} "
        f"events={len(payload['candles']['events'])} "
        f"bonds={len(payload['bonds'])} "
        f"ps_rows={len(payload['ps_screener'])} "
        f"imoex={kpi['imoex']['value']} ps={kpi['ps']['value']} "
        f"built={payload['built_at_label']} "
        f"lwc_inline={LWC_VENDOR.stat().st_size} "
        f"bond_agent_js={BOND_AGENT_JS.stat().st_size} "
        f"larry_js={LARRY_JS.stat().st_size} "
        f"macro_js={MACRO_RADAR_JS.stat().st_size} "
        f"mh_js={MACRO_HOME_JS.stat().st_size} "
        f"or_js={ONLINE_RECURSION_JS.stat().st_size} "
        f"pt_js={PHASE_TRAIL_JS.stat().st_size} "
        f"zc_js={ZONE_CLUSTERS_JS.stat().st_size} "
        f"ro_js={RANGE_OSC_JS.stat().st_size} "
        f"vt_js={VOL_TERRAIN_JS.stat().st_size} "
        f"rrg_js={RRG_AGENT_JS.stat().st_size} "
        f"risk_ladder_js={RISK_LADDER_JS.stat().st_size} "
        f"risk_as_of={(payload.get('riskLadder') or {}).get('as_of')} "
        f"credit_js={CREDIT_EQUITY_JS.stat().st_size} "
        f"credit_verdict={((payload.get('creditEquity') or {}).get('verdict') or {}).get('title')} "
        f"indices_stocks_js={INDICES_STOCKS_JS.stat().st_size} "
        f"is_as_of={(payload.get('indicesStocks') or {}).get('as_of')} "
        f"zweig_js={ZWEIG_RF_JS.stat().st_size} "
        f"zweig_verdict={((payload.get('zweigRf') or {}).get('verdict') or {}).get('title')} "
        f"bpi_js={BULLISH_PERCENT_JS.stat().st_size} "
        f"bpi_verdict={((payload.get('bullishPercent') or {}).get('verdict') or {}).get('title')} "
        f"season_ok={(payload.get('seasonality') or {}).get('ok')} "
        f"season_n={len(((payload.get('seasonality') or {}).get('items') or {}))} "
        f"forts_ok={(payload.get('fortsBasis') or {}).get('ok')} "
        f"aaii={((payload.get('futoiSentiment') or {}).get('aaii') or {}).get('value')} "
        f"forts_eq={len(((payload.get('fortsBasis') or {}).get('equities') or []))} "
        f"yardeni_ok={(payload.get('yardeniMacro') or {}).get('ok')} "
        f"yardeni_bull={((payload.get('yardeniMacro') or {}).get('verdict') or {}).get('bullish')}"
        f"/{((payload.get('yardeniMacro') or {}).get('verdict') or {}).get('total')} "
        f"mpulse_ok={(payload.get('macroPulse') or {}).get('ok')} "
        f"mpulse_bull={((payload.get('macroPulse') or {}).get('verdict') or {}).get('bullish')}"
        f"/{((payload.get('macroPulse') or {}).get('verdict') or {}).get('total')}"
    )
    _publish_github_pages_best_effort()


HTML = r"""<!DOCTYPE html>
<html lang="ru" data-theme="gann">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>TERMINAL · GANN / RADAR</title>
__LWC_SCRIPT__
__CHART_LAB_SCRIPTS__
<style>
:root, [data-theme="gann"] {
  --paper: #F7F1D5;
  --card: #FCF8E3;
  --ink: #1C1915;
  --muted: #5C4F38;
  --rule: #B89856;
  --grid-minor: rgba(184, 152, 86, 0.22);
  --grid-major: rgba(160, 125, 58, 0.42);
  --up: #1B6B3A;
  --down: #A62626;
  --blue: #1D3E6E;
  --warn: #8A5A12;
  --chip: #F3E7B8;
  --shadow: rgba(92, 79, 56, 0.12);
  --chart-bg: #FCF8E3;
  --chart-text: #1C1915;
  --chart-grid: rgba(160, 125, 58, 0.35);
  --bg-color: var(--paper);
  --text-color: var(--ink);
  --accent: var(--blue);
}
[data-theme="archive"] {
  --paper: #EBDBB0;
  --card: #F3E6C4;
  --ink: #3C2C24;
  --muted: #5A4638;
  --rule: #6F5640;
  --grid-minor: rgba(148, 102, 58, 0.26);
  --grid-major: rgba(148, 102, 58, 0.48);
  --up: #4E7A32;
  --down: #A33E34;
  --blue: #3E6A88;
  --warn: #8A6230;
  --chip: #E7D3A4;
  --shadow: rgba(60, 44, 36, 0.16);
  --chart-bg: #F3E6C4;
  --chart-text: #3C2C24;
  --chart-grid: rgba(148, 102, 58, 0.35);
  --bg-color: var(--paper);
  --text-color: var(--ink);
  --accent: var(--blue);
}
[data-theme="dark"] {
  --paper: #0b0f14;
  --card: #121820;
  --ink: #d7e0ea;
  --muted: #8b9aab;
  --rule: #3a4a5c;
  --grid-minor: rgba(80, 110, 140, 0.12);
  --grid-major: rgba(100, 140, 180, 0.22);
  --up: #3dd68c;
  --down: #f07178;
  --blue: #7eb6ff;
  --warn: #e6b84d;
  --chip: #1a2330;
  --shadow: rgba(0,0,0,0.35);
  --chart-bg: #121820;
  --chart-text: #d7e0ea;
  --chart-grid: rgba(100, 140, 180, 0.25);
  --bg-color: var(--paper);
  --text-color: var(--ink);
  --accent: var(--blue);
}
__LARRY_WILLIAMS_CSS__
__MACRO_RADAR_CSS__
__MACRO_HOME_CSS__
__ONLINE_RECURSION_CSS__
__PHASE_TRAIL_CSS__
__ZONE_CLUSTERS_CSS__
__RANGE_OSC_CSS__
__VOL_TERRAIN_CSS__
* { box-sizing: border-box; }
html, body { margin: 0; padding: 0; }
body {
  color: var(--ink);
  font-family: "Libre Baskerville", Georgia, serif;
  background-color: var(--paper);
  background-image:
    linear-gradient(var(--grid-minor) 1px, transparent 1px),
    linear-gradient(90deg, var(--grid-minor) 1px, transparent 1px),
    linear-gradient(var(--grid-major) 1px, transparent 1px),
    linear-gradient(90deg, var(--grid-major) 1px, transparent 1px);
  background-size: 10px 10px, 10px 10px, 50px 50px, 50px 50px;
  background-position: -1px -1px, -1px -1px, -1px -1px, -1px -1px;
  min-height: 100vh;
}
.mono { font-family: "JetBrains Mono", Consolas, monospace; }
header.app {
  display: flex;
  justify-content: space-between;
  gap: 12px;
  align-items: flex-start;
  padding: 16px 18px 8px;
}
header.app h1 {
  margin: 0;
  font-size: 20px;
  letter-spacing: 0.08em;
  text-transform: uppercase;
}
header.app .note { margin: 6px 0 0; font-size: 12px; color: var(--muted); max-width: 720px; }
#themeToggle {
  font-family: "JetBrains Mono", Consolas, monospace;
  font-size: 11px;
  padding: 8px 10px;
  border: 1px solid var(--rule);
  background: var(--card);
  color: var(--ink);
  cursor: pointer;
  white-space: nowrap;
}
.kpi {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
  gap: 8px;
  padding: 8px 18px 12px;
}
.kpi .card {
  background: var(--card);
  border: 1px solid var(--rule);
  padding: 10px 12px;
  box-shadow: 0 1px 0 var(--shadow);
  text-align: left;
  font: inherit;
  color: inherit;
  width: 100%;
}
.kpi button.card { cursor: pointer; }
.kpi button.card:hover,
.kpi button.card.active { border-color: var(--ink); background: rgba(242, 201, 76, 0.35); }
.kpi .label { font-family: "JetBrains Mono", Consolas, monospace; font-size: 10px; color: var(--muted); letter-spacing: 0.04em; text-transform: uppercase; }
.kpi .value { font-family: "JetBrains Mono", Consolas, monospace; font-size: 18px; margin-top: 4px; font-weight: 700; }
.kpi .sub { font-family: "JetBrains Mono", Consolas, monospace; font-size: 11px; color: var(--muted); margin-top: 2px; }
.up { color: var(--up); }
.down { color: var(--down); }
.flat { color: var(--muted); }
.tabs {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
  padding: 0 18px 10px;
}
.tabs button {
  font-family: "JetBrains Mono", Consolas, monospace;
  font-size: 11px;
  padding: 7px 10px;
  border: 1px solid var(--rule);
  background: var(--chip);
  color: var(--ink);
  cursor: pointer;
}
.tabs button.active { background: var(--ink); color: var(--paper); border-color: var(--ink); }
.panel { display: none; padding: 0 18px 28px; }
.panel.active { display: block; }
.board {
  background: var(--card);
  border: 1px solid var(--rule);
  padding: 12px;
  margin-bottom: 12px;
}
.board h2 { margin: 0 0 8px; font-size: 15px; letter-spacing: 0.04em; }
.board .hint { margin: 0 0 10px; font-size: 12px; color: var(--muted); }
.ticker-picker { margin-bottom: 8px; }
.ticker-cats { display: flex; flex-wrap: wrap; gap: 4px; align-items: center; margin-bottom: 6px; }
.ticker-cats button {
  font-family: "JetBrains Mono", Consolas, monospace;
  font-size: 10px;
  padding: 5px 8px;
  border: 1px solid var(--rule);
  background: var(--paper);
  color: var(--ink);
  cursor: pointer;
}
.ticker-cats button.active { background: var(--ink); color: var(--paper); }
.ticker-search {
  flex: 1 1 140px;
  min-width: 120px;
  max-width: 220px;
  font-family: "JetBrains Mono", Consolas, monospace;
  font-size: 11px;
  padding: 5px 8px;
  border: 1px solid var(--rule);
  background: var(--paper);
  color: var(--ink);
}
.ticker-combo {
  flex: 1 1 200px;
  min-width: 160px;
  max-width: 300px;
}
.tickers { display: flex; flex-wrap: wrap; gap: 4px; margin-bottom: 8px; max-height: 120px; overflow: auto; }
.tickers button {
  font-family: "JetBrains Mono", Consolas, monospace;
  font-size: 10px;
  padding: 3px 6px;
  border: 1px solid var(--rule);
  background: var(--paper);
  color: var(--ink);
  cursor: pointer;
}
.tickers button.active { background: var(--ink); color: var(--paper); }
.tickers button.missing { opacity: 0.45; text-decoration: line-through; }
.ticker-grid-toggle { margin: 6px 0 4px; font-size: 11px; }
.chart-draw-dock {
  position: sticky;
  top: 0;
  z-index: 12;
  margin: 6px 0 8px;
  padding: 6px 0;
  background: linear-gradient(var(--card), var(--card));
  border-bottom: 1px solid var(--rule);
}
.chart-draw-dock .interact-toggle { max-width: 100%; }
.chart-active-legend { margin: 4px 0 2px; font-size: 11px; min-height: 1.2em; }
.gann9-card {
  display: none;
  margin-top: 8px;
  border: 1px solid var(--rule);
  background: var(--paper);
  padding: 10px 12px;
}
.gann9-card.is-on { display: block; }
.gann9-card h3 { margin: 0 0 6px; font-size: 13px; }
.chart-pane { position: relative; }
.wrap .gudkoff-mark,
#lower .gudkoff-mark,
#optChart .gudkoff-mark,
#pctRChart .gudkoff-mark,
#pctRChart20 .gudkoff-mark,
#rsiStochChart .gudkoff-mark,
#rsxChart .gudkoff-mark,
#haChart .gudkoff-mark,
#madhChart .gudkoff-mark {
  position: absolute;
  left: 10px;
  bottom: 6px;
  z-index: 6;
  font-family: "JetBrains Mono", Consolas, monospace;
  font-size: 11px;
  font-weight: 600;
  letter-spacing: 0.08em;
  color: rgba(28, 25, 21, 0.30);
  pointer-events: none;
  user-select: none;
}
[data-theme="dark"] .gudkoff-mark { color: rgba(232, 224, 208, 0.28); }
a[href*="tradingview.com"] { display: none !important; }
.chart-toolbar {
  position: relative;
  z-index: 50;
  margin-bottom: 6px;
}
.chart-head { display: flex; flex-wrap: wrap; gap: 10px; align-items: flex-start; justify-content: space-between; margin-bottom: 6px; }
.chart-head h2 { margin: 0 0 4px; }
.chart-head-meta { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; margin-top: 6px; }
.head-badge {
  display: inline-flex;
  flex-wrap: wrap;
  gap: 4px 8px;
  align-items: baseline;
  font-family: "JetBrains Mono", Consolas, monospace;
  font-size: 12px;
  font-weight: 700;
  padding: 5px 10px;
  border: 1px solid var(--rule);
  background: rgba(252, 248, 227, 0.95);
  color: var(--ink);
  line-height: 1.25;
}
.head-badge .k { font-size: 10px; font-weight: 600; color: var(--muted); text-transform: uppercase; letter-spacing: 0.04em; }
.head-badge .v { font-size: 13px; }
.head-actions { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; justify-content: flex-end; }
.interact-toggle {
  display: inline-flex;
  flex-wrap: wrap;
  gap: 0;
  border: 1px solid var(--rule);
  max-width: 760px;
}
.interact-toggle button {
  font-family: "JetBrains Mono", Consolas, monospace;
  font-size: 10px;
  font-weight: 700;
  padding: 6px 8px;
  border: 0;
  border-right: 1px solid var(--rule);
  background: var(--paper);
  color: var(--ink);
  cursor: pointer;
  white-space: nowrap;
}
.interact-toggle button:last-child { border-right: 0; }
.interact-toggle button.active { background: var(--ink); color: var(--paper); }
.fs-btn {
  font-family: "JetBrains Mono", Consolas, monospace;
  font-size: 12px;
  font-weight: 700;
  padding: 8px 14px;
  border: 2px solid var(--ink);
  background: #F2C94C;
  color: var(--ink);
  cursor: pointer;
  letter-spacing: 0.02em;
  box-shadow: 2px 2px 0 rgba(28, 25, 21, 0.18);
  white-space: nowrap;
}
.fs-btn:hover { filter: brightness(0.97); }
.fs-btn.active, .fs-btn.exit-fs {
  background: #E24B3B;
  color: #FFF8F0;
  border-color: #8B1E12;
  box-shadow: 2px 2px 0 rgba(139, 30, 18, 0.25);
}
.mode-block { margin: 8px 0 4px; position: relative; z-index: 50; }
.mode-label {
  font-family: "JetBrains Mono", Consolas, monospace;
  font-size: 10px;
  color: var(--muted);
  text-transform: uppercase;
  letter-spacing: 0.05em;
  margin: 0 0 4px;
}
.active-badges { display: flex; flex-wrap: wrap; gap: 4px; min-height: 0; margin: 2px 0 6px; position: relative; z-index: 50; }
.active-badges .badge {
  font-family: "JetBrains Mono", Consolas, monospace;
  font-size: 10px;
  padding: 2px 7px;
  border: 1px solid var(--rule);
  background: rgba(242, 201, 76, 0.35);
  color: var(--ink);
}
.tickers { position: relative; z-index: 50; }
.chart-workspace { position: relative; }
.chart-workspace.is-fullscreen {
  position: fixed;
  inset: 0;
  z-index: 9999;
  overflow: auto;
  padding: 0 14px 18px;
  background:
    linear-gradient(rgba(184, 152, 86, 0.22) 1px, transparent 1px),
    linear-gradient(90deg, rgba(184, 152, 86, 0.22) 1px, transparent 1px),
    #FCF8E3;
  background-size: 8px 8px, 8px 8px, auto;
}
.chart-workspace.is-fullscreen .chart-toolbar {
  position: sticky;
  top: 0;
  z-index: 10002;
  background: #F7F1D5;
  padding: 10px 0 8px;
  margin: 0 0 8px;
  border-bottom: 1px solid var(--rule);
  box-shadow: 0 2px 8px rgba(28, 25, 21, 0.08);
}
.chart-workspace.is-fullscreen .chart { height: min(52vh, 560px); }
.chart-workspace.is-fullscreen #haChart,
.chart-workspace.is-fullscreen #pctRChart,
.chart-workspace.is-fullscreen #pctRChart20,
.chart-workspace.is-fullscreen #rsiStochChart,
.chart-workspace.is-fullscreen #rsxChart,
.chart-workspace.is-fullscreen #leiChart,
.chart-workspace.is-fullscreen #optChart,
.chart-workspace.is-fullscreen #cciChart,
.chart-workspace.is-fullscreen #orChart,
.chart-workspace.is-fullscreen #ptChart,
.chart-workspace.is-fullscreen #roChart,
.chart-workspace.is-fullscreen #volRocChart,
.chart-workspace.is-fullscreen #madhChart { height: 160px; }
.chart-workspace.mode-magnifier .chart,
.chart-workspace.mode-magnifier #optChart,
.chart-workspace.mode-magnifier #pctRChart,
.chart-workspace.mode-magnifier #pctRChart20,
.chart-workspace.mode-magnifier #rsiStochChart,
.chart-workspace.mode-magnifier #rsxChart,
.chart-workspace.mode-magnifier #haChart,
.chart-workspace.mode-magnifier #madhChart,
.chart-workspace.mode-magnifier #volRocChart,
.chart-workspace.mode-magnifier #volTerrainHost,
.chart-workspace.mode-magnifier #lower { cursor: zoom-in; }
.chart-workspace.mode-draw #price,
.ps-draw-workspace.mode-draw #psCandleChart { cursor: crosshair; }
.draw-overlay {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  z-index: 5;
  display: block;
  pointer-events: none;
}
.hill-band-overlay {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  z-index: 3;
  display: block;
  pointer-events: none;
}
.chart-workspace.mode-draw .draw-overlay,
.chart-workspace.mode-move .draw-overlay,
.chart-workspace.mode-anno .draw-overlay,
.ps-draw-workspace.mode-draw .draw-overlay,
.ps-draw-workspace.mode-move .draw-overlay {
  pointer-events: auto;
}
.chart-workspace.mode-anno #price { cursor: crosshair; }
.candles-journal-slot { margin: 6px 0 2px; }
.candles-sentiment-dock { margin-top: 12px; }
.candles-sentiment-dock[hidden] { display: none !important; }
.ps-draw-workspace { margin: 0 0 4px; }
.ps-draw-toolbar {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: center;
  margin: 0 0 4px;
}
.ps-draw-toolbar .interact-toggle { flex-wrap: wrap; }
.draw-hint {
  margin: 4px 0 0;
  font-family: "JetBrains Mono", Consolas, monospace;
  font-size: 11px;
  color: var(--muted);
}
.sec-title-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
}
.sec-title-row h2 { margin: 0; }
.png-btn {
  font-family: "JetBrains Mono", Consolas, monospace;
  font-size: 11px;
  padding: 3px 8px;
  border: 1px solid var(--rule);
  background: var(--paper);
  color: var(--ink);
  cursor: pointer;
}
.tf-toggle { display: inline-flex; gap: 4px; margin: 6px 0 4px; }
.tf-toggle button {
  font-family: "JetBrains Mono", Consolas, monospace;
  font-size: 11px;
  padding: 3px 8px;
  border: 1px solid var(--rule);
  background: var(--paper);
  cursor: pointer;
}
.tf-toggle button.active { background: var(--ink); color: var(--paper); }
.help-q {
  flex: 0 0 auto;
  width: 22px;
  height: 22px;
  padding: 0;
  border: 1px solid var(--rule);
  border-radius: 50%;
  background: var(--paper);
  color: var(--muted);
  font-family: "JetBrains Mono", Consolas, monospace;
  font-size: 12px;
  font-weight: 700;
  line-height: 20px;
  text-align: center;
  cursor: pointer;
}
.help-q:hover,
.help-q[aria-expanded="true"] {
  background: var(--ink);
  color: var(--paper);
  border-color: var(--ink);
}
.help-panel {
  margin: 8px 0 10px;
  padding: 10px 12px;
  border: 1px solid var(--rule);
  background: var(--paper);
  font-size: 12px;
  line-height: 1.45;
  color: var(--ink);
}
.help-panel[hidden] { display: none !important; }
.help-panel h3 { margin: 0 0 8px; font-size: 13px; }
.help-panel h4 { margin: 10px 0 4px; font-size: 12px; color: var(--muted); text-transform: uppercase; letter-spacing: 0.03em; }
.help-panel p { margin: 0 0 6px; }
.help-panel ul, .help-panel ol { margin: 4px 0 8px 18px; padding: 0; }
.help-panel li { margin: 2px 0; }
.ticker-link,
button.ticker-link {
  appearance: none;
  border: 0;
  background: transparent;
  padding: 0;
  margin: 0;
  color: inherit;
  font: inherit;
  cursor: pointer;
  text-decoration: underline;
  text-decoration-color: color-mix(in srgb, currentColor 35%, transparent);
  text-underline-offset: 2px;
}
.ticker-link:hover,
button.ticker-link:hover { text-decoration-color: currentColor; }
tr[data-open-ticker],
.murphy-lead-ticker[data-open-ticker],
.rl-legend .ticker-link { cursor: pointer; }
tr[data-open-ticker]:hover { filter: brightness(0.97); }
.draw-legend {
  display: inline-flex;
  gap: 10px;
  margin-left: 8px;
  font-size: 10px;
}
.draw-legend .swatch {
  display: inline-block;
  width: 14px;
  height: 3px;
  vertical-align: middle;
  margin-right: 3px;
}
.draw-legend .swatch.res { background: #b91c1c; }
.draw-legend .swatch.sup { background: #15803d; }
.explain-compact { border-style: dashed; }
.wrap { position: relative; overflow: hidden; z-index: 1; }
.chart { height: 520px; border: 1px solid var(--rule); background: var(--chart-bg); }
.study-layout { display: block; gap: 0; align-items: stretch; position: relative; }
.chart-workspace.study-rgb10y .study-layout { display: grid; grid-template-columns: 168px 1fr; }
.chart-workspace.study-rgb10y .wrap.chart-pane { grid-column: 2; position: relative; }
.chart-workspace.study-rgb10y .chart {
  height: min(62vh, 560px);
  background: #ececec;
  border-color: #b0b0b0;
}
.study-ind-dock {
  display: none;
  border: 1px solid #b0b0b0;
  border-right: none;
  background: #f3f3f3;
  padding: 8px 8px 10px;
  font-size: 12px;
  color: #222;
  overflow: auto;
}
.chart-workspace.study-rgb10y .study-ind-dock { display: block; }
.study-ind-dock h4 { margin: 0 0 8px; font-size: 12px; font-weight: 700; }
.study-ind-dock label {
  display: flex; gap: 6px; align-items: flex-start;
  margin: 0 0 6px; cursor: pointer; line-height: 1.25;
}
.study-ind-dock input { margin-top: 2px; }
.study-ohlc-bar {
  display: none;
  flex-wrap: wrap;
  gap: 10px 16px;
  align-items: baseline;
  padding: 6px 8px;
  margin: 0 0 4px;
  border: 1px solid #b0b0b0;
  background: #f7f7f7;
  font-family: "JetBrains Mono", Consolas, monospace;
  font-size: 12px;
}
.chart-workspace.study-rgb10y .study-ohlc-bar { display: flex; }
.study-ohlc-bar .name { font-weight: 700; }
.study-ohlc-bar .tf { color: #666; }
.study-ohlc-bar .chg.up { color: #1B6B3A; }
.study-ohlc-bar .chg.down { color: #A62626; }
.study-scale-labels {
  display: none;
  position: absolute;
  right: 82px;
  top: 12px;
  z-index: 5;
  text-align: right;
  font-family: "JetBrains Mono", Consolas, monospace;
  font-size: 11px;
  pointer-events: none;
  color: #1a1a1a;
}
.chart-workspace.study-rgb10y .study-scale-labels { display: block; }
.study-scale-labels .row { margin: 0 0 4px; background: rgba(255,255,255,0.75); padding: 1px 4px; }
.study-empty {
  display: none;
  position: absolute;
  inset: 0;
  z-index: 6;
  align-items: center;
  justify-content: center;
  background: rgba(236,236,236,0.92);
  font-family: "JetBrains Mono", Consolas, monospace;
  font-size: 16px;
  color: #7a1f1f;
  font-weight: 700;
}
.chart-workspace.study-rgb10y.is-empty .study-empty { display: flex; }
.chart.small { height: 260px; }
#lower { display: none !important; height: 0; margin: 0; border: 0; }
.strategy-bar { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; margin: 8px 0 4px; }
.strategy-bar button { font-family: "JetBrains Mono", Consolas, monospace; font-size: 11px; padding: 6px 8px; border: 1px solid var(--rule); background: var(--paper); color: var(--ink); cursor: pointer; }
.strategy-bar button.active { background: var(--ink); color: var(--paper); }
.strategy-bar button[data-strategy="clear"] { border-style: dashed; }
#manualIndicators { display: none; margin-top: 6px; border: 1px solid var(--rule); background: var(--card); padding: 8px; }
#manualIndicators.is-open { display: block; }
#manualIndicators .mode-label { margin-top: 6px; }
#strategyCard { display: none; margin-top: 8px; border: 1px solid var(--rule); background: var(--card); padding: 10px 12px; }
#strategyCard.is-on { display: block; }
#strategyCard h3 { margin: 0 0 8px; font-size: 14px; }
#strategyCard p { margin: 0 0 4px; font-size: 12px; line-height: 1.4; }
#strategyCard .plan-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; }
#strategyCard .plan-block { border: 1px solid var(--rule); background: var(--paper); padding: 8px 10px; }
#strategyCard .plan-block h4 { margin: 0 0 4px; font-size: 12px; }
#strategyCard .plan-price { display: block; font-size: 18px; font-variant-numeric: tabular-nums; margin: 2px 0 4px; }
#strategyCard .plan-note ul { margin: 4px 0 6px 18px; padding: 0; }
#strategyCard .plan-block .plan-price + p { margin-bottom: 6px; }
@media (max-width: 820px) { #strategyCard .plan-grid { grid-template-columns: 1fr; } }
#explainBoard details { margin-top: 6px; }
#explainBoard details > summary { cursor: pointer; font-size: 12px; color: var(--muted); }
#optChart, #pctRChart, #pctRChart20, #macdChart, #kennedyAdChart, #rsiStochChart, #rsxChart, #haChart, #madhChart { position: relative; }
/* Подвал шире своей рамки на padding 6px + border 1px, чтобы поле свечей совпало с основным графиком. */
#chartWorkspace .chart-pane:not(.wrap) { margin-left: -7px; margin-right: -7px; width: calc(100% + 14px); box-sizing: border-box; }
#optBox, #pctRBox, #macdBox, #kennedyAdBox, #rsiStochBox, #haBox, #rsxBox, #leiBox, #volRocBox,
#orBox, #ptBox, #zcBox, #roBox, #cciBox, #madhBox, #wyckoffVolBox { display: none; margin-top: 4px; border: 1px solid var(--rule); background: var(--card); padding: 4px 6px; }
#macdChart, #kennedyAdChart { height: 152px; border: 1px solid var(--rule); background: var(--chart-bg); }
#kennedyStrategies button.active { font-weight: 700; }
#optBox .pct-head, #pctRBox .pct-head, #macdBox .pct-head, #kennedyAdBox .pct-head, #rsiStochBox .pct-head, #haBox .pct-head, #rsxBox .pct-head, #leiBox .pct-head, #volRocBox .pct-head, #madhBox .pct-head { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; justify-content: space-between; margin-bottom: 6px; }
#optBox .pct-head h3, #pctRBox .pct-head h3, #macdBox .pct-head h3, #kennedyAdBox .pct-head h3, #rsiStochBox .pct-head h3, #haBox .pct-head h3, #rsxBox .pct-head h3, #leiBox .pct-head h3, #volRocBox .pct-head h3, #madhBox .pct-head h3 { margin: 0; font-size: 13px; }
#lower.is-empty { display: none !important; }
#volRocBox .volroc-controls { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; font-size: 12px; color: var(--muted); }
#volRocBox .volroc-controls label { display: inline-flex; gap: 4px; align-items: center; }
#volRocBox .volroc-controls input { width: 56px; font-family: "JetBrains Mono", Consolas, monospace; }
#rsiStochMode { display: flex; gap: 4px; }
#fairMode { display: none; gap: 4px; flex-wrap: wrap; align-items: center; margin: 6px 0 0; }
#rsiStochMode button, #fairMode button { font-family: "JetBrains Mono", Consolas, monospace; font-size: 10px; padding: 4px 8px; border: 1px solid var(--rule); background: var(--paper); color: var(--ink); cursor: pointer; }
#rsiStochMode button.active, #fairMode button.active { background: var(--ink); color: var(--paper); }
#pctRLegend { display: flex; flex-wrap: wrap; gap: 10px; align-items: center; font-family: "JetBrains Mono", Consolas, monospace; font-size: 10px; color: var(--ink); }
#pctRLegend span { display: inline-flex; align-items: center; gap: 4px; }
#pctRLegend i { display: inline-block; width: 14px; height: 3px; }
#pctRLegend .lg-pr5 i { background: var(--up); }
#pctRLegend .lg-sma5 i { background: var(--ink); }
#pctRLegend20 { display: flex; flex-wrap: wrap; gap: 10px; align-items: center; font-family: "JetBrains Mono", Consolas, monospace; font-size: 10px; color: var(--ink); }
#pctRLegend20 span { display: inline-flex; align-items: center; gap: 4px; }
#pctRLegend20 i { display: inline-block; width: 14px; height: 3px; }
#pctRLegend .lg-pr20 i, #pctRLegend20 .lg-pr20 i { background: var(--blue); }
#pctRLegend .lg-sma20 i, #pctRLegend20 .lg-sma20 i { background: var(--ink); }
#rsiStochChart, #rsxChart, #optChart, #leiChart, #cciChart { height: 152px; border: 1px solid var(--rule); background: var(--chart-bg); }
#pctRChart, #pctRChart20 { height: 152px; border: 1px solid var(--rule); background: var(--chart-bg); }
#pctRSlowHead { margin-top: 4px; }
#leiChart { position: relative; }
#haChart { height: 152px; border: 1px solid var(--rule); background: var(--chart-bg); }
#orChart, #ptChart, #roChart, #volRocChart { height: 152px; }
#madhChart { height: 152px; border: 1px solid var(--rule); background: var(--chart-bg); }
#haBox.ha-bull { box-shadow: inset 0 0 0 9999px rgba(27, 107, 58, 0.06); }
#haBox.ha-bear { box-shadow: inset 0 0 0 9999px rgba(166, 38, 38, 0.06); }
.stovall-cycle {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(160px, 1fr));
  gap: 8px;
  margin: 8px 0 4px;
}
.stovall-cycle .cell {
  border: 1px solid var(--rule);
  background: var(--paper);
  padding: 8px 10px;
}
.stovall-cycle .cell .k { display: block; font-size: 10px; color: var(--muted); text-transform: uppercase; letter-spacing: 0.04em; }
.stovall-cycle .cell .v { display: block; margin-top: 4px; font-family: "JetBrains Mono", Consolas, monospace; font-size: 13px; }
.stovall-cycle .phase .v { font-family: "Libre Baskerville", Georgia, serif; font-size: 15px; font-weight: 700; }
.stovall-verdict {
  border: 1px solid var(--rule);
  background: linear-gradient(180deg, rgba(25, 118, 210, 0.08), transparent 70%);
  padding: 10px 12px;
  margin: 8px 0 10px;
}
.stovall-verdict .phase-line {
  font-family: "Libre Baskerville", Georgia, serif;
  font-size: 16px;
  font-weight: 700;
  margin: 2px 0 6px;
}
.stovall-verdict .reco { font-size: 13px; line-height: 1.4; }
.stovall-verdict .top3 { margin-top: 6px; font-family: "JetBrains Mono", Consolas, monospace; font-size: 12px; color: var(--ink); }
.stovall-panels {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
  gap: 10px;
  margin: 8px 0 12px;
}
.stovall-panels .board-mini {
  border: 1px solid var(--rule);
  padding: 8px 10px;
  background: var(--paper);
}
.stovall-panels h3 {
  margin: 0 0 6px;
  font-size: 12px;
  letter-spacing: 0.04em;
  text-transform: uppercase;
  color: var(--muted);
  font-weight: 600;
}
.stovall-panels .kv { display: flex; justify-content: space-between; gap: 8px; font-size: 12px; padding: 2px 0; font-family: "JetBrains Mono", Consolas, monospace; }
.rot-verdict {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 10px;
  margin: 8px 0 12px;
}
.rot-verdict .pane {
  border: 1px solid var(--rule);
  padding: 10px 12px;
  background: var(--paper);
}
.rot-verdict .pane.focus { border-color: rgba(27,107,58,0.45); background: rgba(27,107,58,0.08); }
.rot-verdict .pane.avoid { border-color: rgba(166,38,38,0.4); background: rgba(166,38,38,0.07); }
.rot-verdict .pane.rate { border-color: rgba(25,118,210,0.4); background: rgba(25,118,210,0.07); }
.rot-verdict .k {
  font-size: 11px; letter-spacing: 0.04em; text-transform: uppercase; color: var(--muted); margin-bottom: 4px;
}
.rot-verdict .v { font-size: 13px; line-height: 1.4; }
.rot-verdict .tickers { margin-top: 6px; font-family: "JetBrains Mono", Consolas, monospace; font-size: 12px; }
.rot-verdict .meta-line { margin-top: 6px; font-size: 12px; color: var(--muted); }
#sectorRotationModes, #sectorRotationHorizon { margin: 8px 0 10px; }
.leader-link {
  border: 0; background: transparent; color: #1a4f8b; cursor: pointer;
  font: inherit; font-family: "JetBrains Mono", Consolas, monospace; padding: 0 1px;
  text-decoration: underline; text-underline-offset: 2px;
}
.leader-link:hover { color: #0b2e52; }
.strength-cell { display: flex; align-items: center; gap: 8px; justify-content: flex-end; }
.strength-bar {
  display: inline-block; height: 8px; min-width: 2px; max-width: 72px; border-radius: 2px;
  background: #1b6b3a;
}
.strength-bar.neg { background: #a62626; }
tr.radar-focus { outline: 2px solid #c45c26; outline-offset: -2px; background: rgba(196, 92, 38, 0.12); }
@media (max-width: 900px) {
  .rot-verdict { grid-template-columns: 1fr; }
}
.sig-buyplus, .sig-buy { color: #1b6b3a; font-weight: 700; }
.sig-sell, .sig-sellplus { color: #a62626; font-weight: 700; }
.sig-hold { color: var(--muted); }
.nsi-badge, .head-badge.nsi-badge {
  display: inline-flex; flex-direction: column; gap: 2px;
  border: 1px solid var(--rule); padding: 6px 10px; background: var(--paper);
  font-size: 12px; cursor: help;
}
.nsi-badge[data-tone="up"], .head-badge.nsi-badge[data-tone="up"] { border-color: rgba(27,107,58,0.45); background: rgba(27,107,58,0.08); }
.nsi-badge[data-tone="down"], .head-badge.nsi-badge[data-tone="down"] { border-color: rgba(166,38,38,0.4); background: rgba(166,38,38,0.07); }
.almanac-head { display: flex; flex-wrap: wrap; justify-content: space-between; gap: 12px; align-items: flex-start; margin-bottom: 10px; }
.almanac-actions { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
.almanac-actions button {
  font: inherit; font-size: 12.5px; padding: 6px 10px; cursor: pointer;
  border: 1px solid var(--rule); background: var(--ink); color: var(--paper);
}
.almanac-sub { margin: 18px 0 6px; font-size: 15px; }
.almanac-split { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
@media (max-width: 900px) { .almanac-split { grid-template-columns: 1fr; } }
#almanacBpiTable tr.almanac-bpi-row { cursor: pointer; }
#almanacBpiTable tr.almanac-bpi-row:hover,
#almanacBpiTable tr.almanac-bpi-row:focus { background: rgba(139, 105, 20, 0.1); outline: none; }
.plan-board {
  display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 10px;
  margin: 8px 0 14px;
}
.plan-board .plan-card {
  border: 1px solid var(--rule); padding: 10px 12px; background: var(--paper); font-size: 13px;
}
.plan-board .plan-card .k { font-size: 11px; text-transform: uppercase; letter-spacing: 0.04em; color: var(--muted); margin-bottom: 4px; }
.plan-board .plan-card .v { font-size: 15px; font-weight: 650; line-height: 1.3; }
.plan-board .plan-card .s { margin-top: 6px; font-size: 12px; color: var(--muted); }
.plan-board .plan-card.ok { border-color: rgba(27,107,58,0.45); background: rgba(27,107,58,0.07); }
.plan-board .plan-card.bad { border-color: rgba(166,38,38,0.4); background: rgba(166,38,38,0.07); }
.plan-board .plan-card.warn { border-color: rgba(184,134,11,0.5); background: rgba(184,134,11,0.1); }
.plan-board .plan-verdict { grid-column: 1 / -1; }
.plan-board .plan-verdict .v { font-size: 18px; }
.plan-board .rai-up { color: #a62626; font-weight: 700; }
.plan-board .rai-down { color: #1b6b3a; font-weight: 700; }
@media (max-width: 900px) { .plan-board { grid-template-columns: 1fr; } }
#diffTable .almanac-ticker-link {
  border: 0; background: transparent; color: #1a4f8b; cursor: pointer;
  font: inherit; font-family: "JetBrains Mono", Consolas, monospace;
  text-decoration: underline; text-underline-offset: 2px; padding: 0;
}
#almanacCompareModes { margin: 8px 0 10px; }
tr.macro-boost td:first-child { box-shadow: inset 3px 0 0 var(--blue); }
tr.stale-row { opacity: 0.72; }
#tip {
  display: none; position: absolute; z-index: 2; max-width: 340px;
  background: var(--card); border: 1px solid var(--rule); padding: 8px 10px;
  font-size: 13px; line-height: 1.35; pointer-events: none;
}
#tip .meta, .meta { font-family: "JetBrains Mono", Consolas, monospace; font-size: 11px; color: var(--muted); }
.event-feed-head {
  display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between;
  gap: 8px; margin: 8px 0 4px;
}
#eventList .event-row { border-top: 1px solid var(--rule); padding: 8px 0; }
#eventList .event-head { display: flex; flex-wrap: wrap; gap: 6px 12px; justify-content: space-between; align-items: flex-start; margin-bottom: 4px; }
#eventList .rx-row { display: inline-flex; flex-wrap: wrap; gap: 4px; justify-content: flex-end; }
#eventList .rx-badge {
  font-family: "JetBrains Mono", Consolas, monospace;
  font-size: 10px;
  letter-spacing: 0.02em;
  padding: 2px 6px;
  border: 1px solid var(--rule);
  background: var(--paper);
  white-space: nowrap;
}
#eventList .rx-badge.rx-up { color: var(--up); border-color: color-mix(in srgb, var(--up) 45%, var(--rule)); }
#eventList .rx-badge.rx-down { color: var(--down); border-color: color-mix(in srgb, var(--down) 45%, var(--rule)); }
#eventList .rx-badge.rx-flat, #eventList .rx-badge.rx-na { color: var(--muted); }
table.grid {
  width: 100%;
  border-collapse: collapse;
  font-family: "JetBrains Mono", Consolas, monospace;
  font-size: 11px;
}
table.grid th, table.grid td {
  border-bottom: 1px solid var(--rule);
  padding: 6px 8px;
  text-align: left;
  vertical-align: top;
}
table.grid th { color: var(--muted); font-weight: 600; }
table.grid td.num, table.grid th.num { text-align: right; }
tr.spike { background: rgba(166, 38, 38, 0.10); }
tr.rs-strong { box-shadow: inset 3px 0 0 var(--up); }
tr.radar-idea { box-shadow: inset 3px 0 0 #c45c26; background: rgba(196, 92, 38, 0.08); }
.radar-star {
  border: 0; background: transparent; cursor: pointer; font-size: 16px; line-height: 1;
  color: var(--muted); padding: 2px 4px;
}
.radar-star.on { color: #b8860b; }
.radar-phase, .radar-sig, .radar-gann, .radar-tech {
  display: inline-block; font-size: 11px; line-height: 1.2; padding: 2px 6px; border-radius: 3px;
  font-family: "JetBrains Mono", Consolas, monospace; white-space: nowrap;
}
.radar-phase.Lead { background: #1b6b3a; color: #fff; }
.radar-phase.Improve { background: #2f6fed; color: #fff; }
.radar-phase.Weaken { background: #b8860b; color: #fff; }
.radar-phase.Lag { background: #8b1e12; color: #fff; }
.radar-phase.na { background: rgba(0,0,0,0.08); color: var(--muted); }
.radar-sctr {
  display: inline-flex; flex-direction: column; gap: 2px; align-items: flex-start;
  font-family: "JetBrains Mono", Consolas, monospace; font-size: 11px; line-height: 1.2;
}
.radar-sctr .sctr-score { font-weight: 600; }
.radar-sctr .sctr-verdict {
  display: inline-block; padding: 1px 5px; border-radius: 3px; color: #fff; font-size: 10px;
}
.radar-sctr .sctr-verdict.leader { background: #0e7c3a; }
.radar-sctr .sctr-verdict.strong { background: #2ecc71; color: #123; }
.radar-sctr .sctr-verdict.above { background: #16a085; }
.radar-sctr .sctr-verdict.neutral { background: #7f8c8d; }
.radar-sctr .sctr-verdict.below { background: #e67e22; }
.radar-sctr .sctr-verdict.weak { background: #e74c3c; }
.radar-sctr .sctr-verdict.loser { background: #8b0000; }
.radar-sctr .sctr-verdict.na { background: rgba(0,0,0,0.12); color: var(--muted); }
.radar-sctr .sctr-delta.up { color: #1b6b3a; }
.radar-sctr .sctr-delta.down { color: #8b1e12; }
.radar-fund.good { color: #1b6b3a; font-weight: 600; }
.radar-fund.warn { color: #b8860b; font-weight: 600; }
.radar-fund.bad { color: #8b1e12; font-weight: 600; }
.radar-grade {
  display: inline-block; min-width: 1.6em; text-align: center; font-weight: 700;
  font-family: "JetBrains Mono", Consolas, monospace; padding: 2px 7px; border-radius: 3px;
}
.radar-grade.A { background: #1b6b3a; color: #fff; }
.radar-grade.B { background: #2f6fed; color: #fff; }
.radar-grade.C { background: #b8860b; color: #fff; }
.radar-grade.D { background: #8b1e12; color: #fff; }
.radar-sig.idea { background: #c45c26; color: #fff; }
.radar-sig.hold { background: rgba(0,0,0,0.06); color: var(--muted); }
.radar-gann.support { background: rgba(27,107,58,0.18); color: #1b6b3a; }
.radar-gann.resist { background: rgba(139,30,18,0.16); color: #8b1e12; }
.radar-gann.mid { background: rgba(0,0,0,0.05); color: var(--muted); }
.radar-tech .rsx-low { color: #1b6b3a; font-weight: 600; }
.radar-tech .rsx-high { color: #8b1e12; font-weight: 600; }
.radar-div.hot { color: #1b6b3a; font-weight: 600; }
#stockRadarModes { margin: 8px 0 10px; }
tr.anomaly { background: rgba(138, 90, 18, 0.12); }
.loops { display: grid; gap: 8px; }
.loop {
  border: 1px solid var(--rule);
  padding: 8px 10px;
  background: var(--paper);
}
.loop .meta { margin-bottom: 4px; }
.frac {
  display: inline-block;
  min-width: 72px;
  padding: 2px 6px;
  border: 1px solid var(--rule);
  text-align: center;
}
.scroll { overflow: auto; max-height: 520px; }
.modes { display: flex; flex-wrap: wrap; gap: 4px; margin: 0 0 6px; }
.modes button {
  font-family: "JetBrains Mono", Consolas, monospace;
  font-size: 10px;
  padding: 5px 9px;
  border: 1px solid var(--rule);
  background:
    linear-gradient(rgba(184, 152, 86, 0.12) 1px, transparent 1px),
    linear-gradient(90deg, rgba(184, 152, 86, 0.12) 1px, transparent 1px),
    var(--paper);
  background-size: 6px 6px, 6px 6px, auto;
  color: var(--ink);
  cursor: pointer;
}
.modes button.active { background: var(--ink); color: var(--paper); border-color: var(--ink); }
/* JetBrains Mono рисует «S» как «5»; подпись Хилла должна читаться как S vs 200. */
#btnHill, .study-ind-dock label[data-hill-label] {
  font-family: "IBM Plex Sans", "Segoe UI", sans-serif;
}
.ps-head { display: flex; justify-content: space-between; gap: 12px; align-items: flex-end; flex-wrap: wrap; }
.ps-verdicts { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 8px; margin: 10px 0; }
.ps-verdict {
  text-align: left;
  border: 1px solid var(--rule);
  background: var(--paper);
  color: var(--ink);
  padding: 8px 10px;
  cursor: pointer;
  font-family: inherit;
}
.ps-verdict .k { font-size: 11px; letter-spacing: 0.04em; text-transform: uppercase; color: var(--muted); }
.ps-verdict .n { font-family: "JetBrains Mono", Consolas, monospace; font-size: 22px; line-height: 1.2; margin: 2px 0; }
.ps-verdict.best .n { color: #1b6b3a; }
.ps-verdict.short .n { color: #8b1e12; }
.ps-verdict.active { border-color: var(--ink); background: rgba(242, 201, 76, 0.28); }
.ps-chips { display: flex; flex-wrap: wrap; gap: 4px; margin-top: 4px; }
.ps-chip {
  font-family: "JetBrains Mono", Consolas, monospace;
  font-size: 10px;
  padding: 1px 5px;
  border: 1px solid var(--rule);
  background: var(--paper);
  cursor: pointer;
}
.ps-tickers button.best { border-color: #1b6b3a; }
.ps-tickers button.short { border-color: #8b1e12; }
.ps-screen { margin: 8px 0 14px; }
.ps-screen-label {
  font-family: "JetBrains Mono", Consolas, monospace;
  font-size: 13px;
  font-weight: 700;
  margin: 0 0 6px;
}
#psCandleChart { height: 380px; }
#psStockChart { height: 210px; margin-top: 8px; }
.ps-cross { font-family: "JetBrains Mono", Consolas, monospace; font-size: 12px; margin: 6px 0 0; min-height: 1.2em; }
.ps-study-label { margin: 10px 0 4px; font-size: 11px; letter-spacing: 0.04em; text-transform: uppercase; color: var(--muted); }
.ps-study { margin-top: 8px; border: 1px solid var(--rule); background: var(--card); padding: 8px 0; }
.ps-study h3 { margin: 0 8px 6px; font-size: 13px; }
.ps-study .chart { height: 170px; }
.ps-study .hint { margin: 6px 8px 0; }
.ps-slider {
  display: grid;
  grid-template-columns: 176px minmax(90px, 1fr) 128px;
  gap: 10px;
  align-items: center;
  padding: 7px 8px;
  border-bottom: 1px solid var(--rule);
  cursor: pointer;
}
.ps-slider:hover { background: rgba(184, 152, 86, 0.12); }
.ps-slider.active { background: rgba(242, 201, 76, 0.35); }
.ps-slider .num { text-align: right; font-variant-numeric: tabular-nums; font-family: "JetBrains Mono", Consolas, monospace; font-size: 12px; }
.ps-note { margin: 2px 0 0; font-size: 11px; color: var(--muted); }
.ps-meter { position: relative; height: 18px; }
.ps-meter .track { position: absolute; left: 0; right: 0; top: 6px; height: 6px; background: rgba(184, 152, 86, 0.35); }
.ps-meter .band { position: absolute; top: 6px; height: 6px; background: rgba(27, 107, 58, 0.38); }
.ps-meter .floor { position: absolute; top: 2px; width: 1px; height: 14px; background: var(--ink); }
.ps-meter .dot { position: absolute; top: 2px; width: 8px; height: 14px; background: var(--ink); }
.ps-meter .dot.best { background: #1b6b3a; }
.ps-meter .dot.short { background: #8b1e12; }
.ps-meter .dot.watch { background: var(--ink); }
.ps-book { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; margin: 12px 0 8px; }
.ps-book input {
  font-family: "JetBrains Mono", Consolas, monospace;
  font-size: 12px;
  padding: 6px 8px;
  border: 1px solid var(--rule);
  background: var(--paper);
  color: var(--ink);
  width: 120px;
}
.ps-books { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }
.ps-guide {
  margin: 10px 0 12px;
  padding: 10px 12px;
  border: 1px solid var(--rule);
  background: var(--paper);
  font-size: 12px;
  line-height: 1.45;
}
.ps-guide h3 { margin: 0 0 8px; font-size: 13px; }
.ps-guide h4 { margin: 10px 0 4px; font-size: 12px; color: var(--muted); text-transform: uppercase; letter-spacing: 0.03em; }
.ps-guide p { margin: 0 0 6px; }
.ps-guide ul { margin: 4px 0 8px 18px; padding: 0; }
.ps-guide li { margin: 2px 0; }
.ps-guide .entry-best { border-left: 3px solid #1b6b3a; padding-left: 8px; margin: 8px 0; }
#psScreenVerdict { margin: 8px 0 0; font-size: 12px; line-height: 1.4; }
@media (max-width: 800px) {
  .ps-verdicts, .ps-books { grid-template-columns: 1fr; }
  .ps-slider { grid-template-columns: 1fr; }
  #psCandleChart { height: 280px; }
}
.modes button[data-mode="clear"] { border-style: dashed; }
#explainBoard { margin-top: 10px; }
#explainBoard table.grid td:first-child { color: var(--muted); width: 38%; }
footer { padding: 8px 18px 28px; font-size: 11px; color: var(--muted); }
.site-disclaimer {
  margin: 8px 0 0;
  padding: 12px 14px;
  border: 1px solid var(--rule);
  background: var(--card);
  color: var(--muted);
  line-height: 1.45;
}
.site-disclaimer-k {
  font-family: "JetBrains Mono", Consolas, monospace;
  font-size: 10px;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  color: var(--ink);
  margin-bottom: 6px;
}
.site-disclaimer p { margin: 0; }
__SITE_META_CSS__
@media (max-width: 720px) {
  .chart { height: 400px; }
  header.app { flex-direction: column; }
}
__BOND_AGENT_CSS__
__BOND_FLOATERS_CSS__
__SIGNAL_BOARD_CSS__
__FUNDAMENTALS_CSS__
__FINANCE_CALC_CSS__
__RRG_AGENT_CSS__
__RISK_LADDER_CSS__
__CREDIT_EQUITY_CSS__
__INDICES_STOCKS_CSS__
__PRING_CSS__
__ZWEIG_RF_CSS__
__BULLISH_PERCENT_CSS__
__SENTIMENT_HUB_CSS__
__CHART_DRAW_CSS__
__SEASONALITY_CSS__
__FORTS_BASIS_CSS__
__YARDENI_CSS__
__MASTERS_CSS__
__MACRO_PULSE_CSS__
__FINANCIAL_VELOCITY_CSS__
__COMPOSITE_CSS__
__TREND_PANEL_CSS__
__DALIO_CSS__
__WYCKOFF_CSS__
__MINERVINI_CSS__
__PIVOTS_CSS__
__CHART_LAB_CSS__
__ROWLAND_CSS__
__ALMANAC_PUBLISH_CSS__
__SVG_LUPA_CSS__
</style>
</head>
<body>
<header class="app">
  <div>
    <h1>Market Terminal · Millimeter Gann</h1>
    <p class="note">Справочно-образовательный срез рынка РФ: индексы, ОФЗ, акции и альманах на одной миллиметровке.</p>
  </div>
  <button type="button" id="themeToggle" title="Переключить тему">Миллиметровка</button>
</header>

<section class="kpi" id="kpi"></section>
<nav class="tabs" id="tabs">
  <button type="button" data-tab="macro" class="active">1. Макро-Радар</button>
  <button type="button" data-tab="candles">2. Свечи и Нарративы</button>
  <button type="button" data-tab="ofz">3. ОФЗ и КБД</button>
  <button type="button" data-tab="ps">4. P/S Скринер</button>
  <button type="button" data-tab="fractions">5. SR MOEX · Сектора</button>
  <button type="button" data-tab="almanac">6. Сводка Альманаха</button>
  <button type="button" data-tab="larry">7. Индикаторы по методике Ларри Уильямса</button>
  <button type="button" data-tab="bonds">8. Агент по облигациям</button>
  <button type="button" data-tab="rrg">9. RRG Multi-TF</button>
  <button type="button" data-tab="risk">10. Лестница рисков</button>
  <button type="button" data-tab="credit">11. Кредит vs акции</button>
  <button type="button" data-tab="indices">12. Индексы и акции</button>
  <button type="button" data-tab="sentiment">13. Ширина и настроение</button>
  <button type="button" data-tab="chartlab">14. Конструктор графиков</button>
  <button type="button" data-tab="calc">15. Калькуляторы</button>
  <button type="button" data-tab="masters">16. Эталоны и Мастера</button>
  <button type="button" data-tab="fundamentals">17. Фундаментал</button>
</nav>

<section class="panel" id="tab-candles">
  <div class="board">
    <div id="chartWorkspace" class="chart-workspace chart-draw-host" data-chart-draw="candlesMain" data-chart-engine="lwc" data-draw-plot-l="0" data-draw-plot-r="1" data-draw-value-d="2">
      <div id="chartToolbar" class="chart-toolbar">
        <div class="chart-head">
          <div>
            <h2>Свечи, уровни и индикаторы · <span id="chartTickerLabel">—</span></h2>
            <div class="tf-toggle" id="candleTfToggle" role="group" aria-label="Таймфрейм свечей">
              <button type="button" data-tf="D1" class="active">D1 · День</button>
              <button type="button" data-tf="W1">W1 · Неделя</button>
            </div>
            <p class="hint" id="candleTfHint">Полные дневные свечи (~1 год, ISS). Флажки, новостной индикатор и лента — из ручного <span class="mono">radar_events.csv</span> (отчёты <span class="mono">radar/reports/</span>), не из автообновления котировок.</p>
            <div class="chart-head-meta">
              <div class="head-badge" id="badgeLastCandle"><span class="k">Последняя свеча</span><span class="v" id="badgeLastCandleVal">—</span></div>
              <div class="head-badge" id="badgeBuiltAt"><span class="k">Данные обновлены</span><span class="v" id="badgeBuiltAtVal">—</span></div>
              <div class="head-badge nsi-badge" id="badgeNsiCandles" title=""><span class="k">NSI · Новостной барометр</span><span class="v" id="badgeNsiCandlesVal">—</span></div>
            </div>
          </div>
          <div class="head-actions">
            <button type="button" id="btnMacroLei" class="fs-btn" title="Показать Российский LEI на нижнем графике">LEI</button>
            <button type="button" id="btnToggleRadarNews" class="fs-btn" title="Скрыть или показать флажки и подписи из radar_events.csv на свечах">📰 Новости</button>
            <button type="button" id="btnCandlesJournal" class="fs-btn" title="Журнал меток и заметок на графике свечей">🗂 Журнал</button>
            <button type="button" class="png-btn" data-png="chartWorkspace" data-png-name="candles">📷 PNG</button>
            <button type="button" id="btnFullscreen" class="fs-btn" title="Развернуть график">⛶ На весь экран</button>
          </div>
        </div>
        <div class="help-panel" id="drawHelpPanel" hidden>
          <p class="draw-hint" id="drawHint">Рисование: тренд — 2 клика; канал — 3 клика, внутри пунктир середины; уровень — 1 клик. Сопротивление красное, поддержка зелёная. Несколько каналов отличаются цветом и толщиной.
            <span class="draw-legend"><span><span class="swatch res"></span>сопротивление</span><span><span class="swatch sup"></span>поддержка</span></span>
          </p>
        </div>
        <div class="ticker-picker">
          <div class="ticker-cats" id="tickerCats"></div>
          <button type="button" id="btnToggleTickerGrid" class="fs-btn ticker-grid-toggle">Показать все тикеры списком</button>
          <div class="tickers ticker-grid" id="tickers" hidden></div>
        </div>
        <div class="strategy-bar" id="strategyBar">
          <span class="mode-label">Стратегии в 1 клик</span>
          <button type="button" data-strategy="gann" id="btnStratGann">📐 Стратегия Ганна</button>
          <button type="button" data-strategy="boroden" id="btnStratBoroden">👑 Стратегия Кэролин Бороден</button>
          <button type="button" data-strategy="kennedy" id="btnStratKennedy">🌊 Стратегия Кеннеди (Волны + Дончиан + RSI/%R)</button>
          <button type="button" data-strategy="hatrend" id="btnStratHaTrend">📈 Тренд без шума (Heikin-Ashi + Jurik RSX)</button>
          <button type="button" data-strategy="plummer" id="btnStratPlummer">🌀 Стратегия Тони Пламмера (Циклы, Вибрация и 3-фазный импульс)</button>
          <button type="button" data-strategy="wyckoff" id="btnStratWyckoff">🏛 Стратегия Вайкоффа</button>
          <button type="button" data-strategy="rowland" id="btnStratRowland">Джон Роуленд (John Rowland)</button>
          <button type="button" data-strategy="structure" id="btnStratStructure">Структура · HH/HL и пивоты</button>
          <button type="button" data-strategy="trend" id="btnStratTrend">📊 Тренд и Диапазон</button>
          <button type="button" data-strategy="sentiment" id="btnStratSentiment">🧭 Ширина и настроение</button>
          <button type="button" data-strategy="volume" id="btnStratVolume">🧊 Объёмы и Кластеры</button>
          <button type="button" id="btnFibPivots">Fibonacci Pivot Points</button>
          <button type="button" id="btnDemarkPivots">DeMark Pivot Points</button>
          <button type="button" data-strategy="clear" id="btnClearModes">Очистить всё</button>
          <button type="button" id="btnAllIndicators">⚙ Все индикаторы (ручной выбор)</button>
        </div>
        <div id="gaJournalSlot" class="candles-journal-slot" aria-label="Журнал меток и заметок"></div>
        <div id="rowlandPanel" hidden>
          <div id="rowlandHost"></div>
        </div>
        <div id="pivotPanel" hidden>
          <div id="pivotHost"></div>
        </div>
        <div id="manualIndicators">
          <div class="mode-block">
            <div class="mode-label">Ганн</div>
            <div class="modes" id="modeRowGann">
              <button type="button" data-mode="gannswing" id="btnGannSwing">Свинг 2-bar + стоп</button>
              <button type="button" data-mode="gannfan" id="btnGannFan">Веер 2×1 · 1×1 · 1×2</button>
              <button type="button" data-mode="gann9" id="btnGann9">Квадрат 9 Ганна</button>
              <button type="button" data-mode="gann18" id="btnGann18">Сетка Ганна 1/8 (50%)</button>
              <button type="button" data-mode="gannbox" id="btnGannBox">Коробка Ганна</button>
            </div>
          </div>
          <div class="mode-block">
            <div class="mode-label">Бороден</div>
            <div class="modes" id="modeRowBoroden">
              <button type="button" data-mode="boroden" id="btnBoroden">Бороден · кластер / симметрия / two-step + время</button>
              <button type="button" data-mode="borodenema" id="btnBorodenEma">EMA 8 / 34</button>
              <button type="button" data-mode="cci" id="btnCci">Подвал: CCI(14)</button>
            </div>
          </div>
          <div class="mode-block">
            <div class="mode-label">Genesis Kennedy (неделя W1) · шаблоны</div>
            <div class="modes" id="kennedyStrategies">
              <button type="button" data-ken-strategy="rsi_stoch" id="btnKenStrRsi">Genesis · RSI+Stoch</button>
              <button type="button" data-ken-strategy="candlesticks" id="btnKenStrCandle">Genesis · Candlesticks</button>
              <button type="button" data-ken-strategy="macd" id="btnKenStrMacd">Genesis · MACD</button>
            </div>
            <p class="meta" style="margin:6px 0 0;font-size:11px;color:var(--muted)">Один недельный шаблон за раз: цена и свои подвалы на W1. Дневные кнопки Кеннеди остаются отдельно.</p>
          </div>
          <div class="mode-block">
            <div class="mode-label">Кеннеди</div>
            <div class="modes" id="modeRowKennedy">
              <button type="button" data-mode="elliott" id="btnElliott">Волны Эллиотта (1-2-3-4-5)</button>
              <button type="button" data-mode="kennedy" id="btnKennedy">Kennedy Trend (MA+HA)</button>
              <button type="button" data-mode="kennedyW" id="btnKennedyWeekly">Kennedy W · RSI+Stoch</button>
              <button type="button" data-mode="ha" id="btnHa">Подвал: Heikin-Ashi + EMA9</button>
              <button type="button" data-mode="rsx" id="btnRsx">Подвал: Jurik RSX (14)</button>
              <button type="button" data-mode="pctr" id="btnPctR">Подвал: %R (5 и 20)</button>
              <button type="button" data-mode="rsistoch" id="btnRsiStoch">Подвал: RSI + Stoch</button>
              <label class="ba-debug-label" style="margin-left:8px" title="Фильтр LONG/SHORT по OBV vs SMA20"><input type="checkbox" id="kennedyObvFilter" /> OBV-фильтр сигналов</label>
            </div>
          </div>
          <div class="mode-block">
            <div class="mode-label">Пламмер</div>
            <div class="modes" id="modeRowPlummer">
              <button type="button" data-mode="plummer" id="btnPlummer">Канал вибрации Пламмера</button>
              <button type="button" data-mode="plummer618" id="btnPlummer618">Полоса ±0.618</button>
            </div>
          </div>
          <div class="mode-block">
            <div class="mode-label">Вайкофф</div>
            <div class="modes" id="modeRowWyckoff">
              <button type="button" data-mode="wyckoff" id="btnWyckoff">Фазы рынка + Spring / UTAD</button>
            </div>
          </div>
          <div class="mode-block">
            <div class="mode-label">Тренд и диапазон</div>
            <div class="modes" id="modeRowTrend">
              <button type="button" data-mode="donch" id="btnDonch">Donchian 20 + Поглощения</button>
              <button type="button" data-mode="hill" id="btnHill">S vs 200 (Arthur Hill)</button>
              <button type="button" data-mode="fair" id="btnFair">Средний High/Low</button>
              <button type="button" data-mode="or" id="btnOnlineRecursion">Подвал: Online Recursion</button>
              <button type="button" data-mode="ro" id="btnRangeOsc">Подвал: Range Osc</button>
              <button type="button" data-mode="madh" id="btnMadh">Подвал: Ehlers MADH</button>
              <button type="button" data-mode="pt" id="btnPhaseTrail">Подвал: Режим (след)</button>
            </div>
          </div>
          <div class="mode-block">
            <div class="mode-label">Сентимент</div>
            <div class="modes" id="modeRowSentiment">
              <button type="button" data-mode="opt" id="btnOpt">Подвал: Опционы Put/Call</button>
              <button type="button" data-mode="lei" id="btnLeiBasement">Подвал: Макро LEI</button>
            </div>
          </div>
          <div class="mode-block">
            <div class="mode-label">Объёмы</div>
            <div class="modes" id="modeRowVolume">
              <button type="button" data-mode="volroc" id="btnVolRoc">VP 3D + POC</button>
              <button type="button" data-mode="obv" id="btnObv">OBV · объём по тренду</button>
              <button type="button" data-mode="zc" id="btnZoneClusters">Кластеры цен (Полки POC)</button>
            </div>
          </div>
        </div>
        <div id="activeBadges" class="active-badges"></div>
        <div id="fairMode">
          <span class="meta" style="margin-right:4px">Режим коридора:</span>
          <button type="button" data-fair="cum" class="active">Накопленное среднее (вся история)</button>
          <button type="button" data-fair="sma20">Скользящий конверт SMA(20)</button>
        </div>
        <div class="study-ohlc-bar" id="studyOhlcBar" aria-live="polite">
          <span class="name" id="studyName">RGBITR10Y</span>
          <span class="tf" id="studyTf">D1 · вся история</span>
          <span id="studyOhlcText">OHLC —</span>
          <span class="chg" id="studyChg"></span>
        </div>
        <p class="chart-active-legend hint" id="chartActiveLegend" aria-live="polite"></p>
        <div class="chart-draw-dock" id="chartDrawDock">
          <div class="interact-toggle chart-draw-toolbar" id="interactToggle" title="Режим взаимодействия с графиком">
            <button type="button" data-interact="cursor" id="btnInteractCursor" class="active">🖱 Курсор</button>
            <button type="button" data-interact="magnifier" id="btnInteractMagnifier">🔍 Лупа / Масштаб</button>
            <button type="button" data-interact="trend" id="btnDrawTrend">／ Тренд</button>
            <button type="button" data-interact="channel" id="btnDrawChannel">☰ Канал</button>
            <button type="button" data-interact="level" id="btnDrawLevel">― Уровень</button>
            <button type="button" id="btnStructureOverlay" title="ZigZag HH/HL и пивоты поверх графика">◇ Структура</button>
            <button type="button" data-interact="fibret" id="btnFibRet" title="Коррекция Фибоначчи · 2 клика">Φ Корр.</button>
            <button type="button" data-interact="fibproj" id="btnFibProj" title="Проекция Фибоначчи · 3 клика A–B–C">Φ Проек.</button>
            <button type="button" data-interact="fibtime" id="btnFibTime" title="Проекция времени Фибоначчи · 2 клика">Φ Время</button>
            <button type="button" data-interact="move" id="btnDrawMove" title="Сдвинуть линии мышью · двойной клик — удалить">✥ Двигать</button>
            <button type="button" id="btnDrawUndo" class="fs-btn" title="Удалить последний объект (линии, метки, заметки)">↩ Назад</button>
            <button type="button" id="btnClearAnnos" class="fs-btn" title="Удалить пользовательские метки и заметки на этом графике">✕ Метки</button>
            <button type="button" id="btnClearDraw" class="fs-btn" title="Стереть весь пользовательский слой: линии и метки">✕ Линии</button>
            <button type="button" class="help-q" data-help="drawHelpPanel" title="Как рисовать" aria-expanded="false">?</button>
          </div>
        </div>
      </div>
      <div class="study-layout" id="studyLayout">
        <aside class="study-ind-dock" id="studyIndDock" aria-label="Индикаторы образца">
          <h4>Индикаторы</h4>
          <label><input type="checkbox" data-study-ind="donch" /> DC 20 · Donchian</label>
          <label data-hill-label><input type="checkbox" data-study-ind="hill" /> S vs 200 close SMA</label>
          <label><input type="checkbox" data-study-ind="fair" /> Средний High / Low (накопл.)</label>
          <p class="meta" style="margin:8px 0 0;font-size:11px;color:#666">Kennedy Ch 3 3 5 в коде — это MA+HA Trend, не каналы с образца; не включаем.</p>
        </aside>
        <div class="wrap chart-pane chart-draw-stage">
          <div class="chart" id="price"></div>
          <canvas id="hillBandOverlay" class="hill-band-overlay" aria-hidden="true"></canvas>
          <canvas id="drawOverlay" class="draw-overlay chart-draw-canvas" aria-hidden="true"></canvas>
          <div class="study-scale-labels" id="studyScaleLabels">
            <div class="row" id="studyLastLbl">Last —</div>
            <div class="row" id="studyHighLbl">High —</div>
            <div class="row" id="studyLowLbl">Low —</div>
          </div>
          <div class="study-empty" id="studyEmpty">нет OHLC RGBITR10Y</div>
          <div id="tip"></div>
          <div class="gudkoff-mark" aria-hidden="true">GUDKOFF &amp;</div>
        </div>
      </div>
      <div id="lower" class="chart-pane" hidden><div class="gudkoff-mark" aria-hidden="true">GUDKOFF &amp;</div></div>
      <div id="candlesSentimentDock" class="candles-sentiment-dock" hidden>
        <p class="hint">Сверху свечи выбранного тикера. Ниже — ширина и настроение IMOEX: BPI, A/D, позиционирование, RVI, PCR.</p>
      </div>
      <div id="leiBox">
        <div class="pct-head">
          <h3 id="leiTitle">Подвал · Российский LEI (Макро-Радар)</h3>
          <span class="meta" id="leiHint">зелёный = ускорение · красный = замедление</span>
        </div>
        <div id="leiChart" class="chart-pane"><div class="gudkoff-mark" aria-hidden="true">GUDKOFF &amp;</div></div>
      </div>
      <div id="orBox">
        <div class="pct-head">
          <h3 id="orTitle">Подвал · Online Recursion (XeL)</h3>
          <span class="meta" id="orHint">IIR mean + dispersion bands</span>
        </div>
        <div id="orControls">
          <label>N <input type="number" id="orSpan" min="1" max="500" value="20" /></label>
          <label>Return
            <select id="orReturnModel">
              <option value="logarithmic" selected>Log</option>
              <option value="arithmetic">Arithmetic</option>
            </select>
          </label>
          <label>Dispersion
            <select id="orDispersionModel">
              <option value="realized" selected>Realized</option>
              <option value="meanDisplacement">Mean Displacement</option>
            </select>
          </label>
          <label>Statistic
            <select id="orStatistic">
              <option value="dispersion" selected>Dispersion</option>
              <option value="innovation">Innovation</option>
              <option value="standardized">Std Innovation</option>
              <option value="alpha">Alpha</option>
            </select>
          </label>
        </div>
        <div id="orChart" class="chart-pane"><div class="gudkoff-mark" aria-hidden="true">GUDKOFF &amp;</div></div>
      </div>
      <div id="ptBox">
        <div class="pct-head">
          <h3 id="ptTitle">Подвал · Режим рынка</h3>
          <span class="meta" id="ptHint">читайте строку «Сейчас», не кашу линий</span>
        </div>
        <div id="ptVerdict" class="pt-verdict pt-flat">
          <div class="pt-verdict-main">Сейчас: —</div>
          <div class="pt-verdict-sub">включите режим на тикере со свечами</div>
        </div>
        <p class="pt-howto">Кружок = сегодня. Влево = ниже среднего / минус · вправо = выше / плюс · вверх = шумно · вниз = тихо. Клубок = обычные дни.</p>
        <div id="ptControls">
          <label>Пара
            <select id="ptPair">
              <option value="innov_disp" selected>Сюрприз × Шум</option>
              <option value="ret_vol">Доходность × Вола</option>
              <option value="rsi_pctr">RSI × %R</option>
            </select>
          </label>
          <label>Дней <input type="number" id="ptCapacity" min="20" max="500" value="200" /></label>
          <label>Сглаж. N <input type="number" id="ptSpan" min="1" max="200" value="20" /></label>
          <label><input type="checkbox" id="ptRolling" checked /> авто-шкала</label>
        </div>
        <div id="ptChart" class="chart-pane"><div class="gudkoff-mark" aria-hidden="true">GUDKOFF &amp;</div></div>
      </div>
      <div id="roBox">
        <div class="pct-head">
          <h3 id="roTitle">Подвал · Range Oscillator</h3>
          <span class="meta" id="roHint">позиция в ATR-коробке</span>
        </div>
        <div id="roVerdict" class="ro-verdict ro-flat">
          <div class="ro-verdict-main">Сейчас: —</div>
          <div class="ro-verdict-sub">включите на тикере со свечами</div>
        </div>
        <p class="ro-howto">0 = центр · ±100 = край коробки · за ±100 = пробой. Без heatmap — только осциллятор.</p>
        <div id="roControls">
          <label>Длина <input type="number" id="roLength" min="2" max="300" value="50" /></label>
          <label>ATR× <input type="number" id="roMult" min="0.1" max="10" step="0.1" value="2" /></label>
          <label>ATR N <input type="number" id="roAtrLen" min="10" max="500" value="100" /></label>
        </div>
        <div id="roChart" class="chart-pane"><div class="gudkoff-mark" aria-hidden="true">GUDKOFF &amp;</div></div>
      </div>
      <div id="madhBox">
        <div class="pct-head">
          <h3 id="madhTitle">MADH Джона Элерса (TASC Nov 2021)</h3>
          <span class="meta" id="madhHint">Hann 8/27 · ноль</span>
        </div>
        <div id="madhChart" class="chart-pane"><div class="gudkoff-mark" aria-hidden="true">GUDKOFF &amp;</div></div>
      </div>
      <div id="optBox">
        <div class="pct-head">
          <h3 id="optTitle">Подвал · Опционы Put/Call (прокси потока)</h3>
          <span class="meta" id="optHint">PCR по объёму дня</span>
        </div>
        <div id="optChart" class="chart-pane"><div class="gudkoff-mark" aria-hidden="true">GUDKOFF &amp;</div></div>
      </div>
      <div id="pctRBox">
        <div class="pct-head">
          <h3 id="pctRTitle">Быстрый %R(5)</h3>
          <div id="pctRLegend">
            <span class="lg-pr5"><i></i>%R(5)</span>
            <span class="lg-sma5"><i></i>SMA10(%R5)</span>
          </div>
        </div>
        <div id="pctRChart" class="chart-pane"><div class="gudkoff-mark" aria-hidden="true">GUDKOFF &amp;</div></div>
        <div class="pct-head" id="pctRSlowHead">
          <h3 id="pctRTitle20">Медленный %R(20)</h3>
          <div id="pctRLegend20">
            <span class="lg-pr20"><i></i>%R(20)</span>
            <span class="lg-sma20"><i></i>SMA10(%R20)</span>
          </div>
        </div>
        <div id="pctRChart20" class="chart-pane"><div class="gudkoff-mark" aria-hidden="true">GUDKOFF &amp;</div></div>
      </div>
      <div id="macdBox">
        <div class="pct-head">
          <h3 id="macdTitle">Kennedy · MACD (13, 26) + Signal (9)</h3>
          <span class="meta" id="macdHint">гистограмма выше и ниже нуля</span>
        </div>
        <div id="macdChart" class="chart-pane"><div class="gudkoff-mark" aria-hidden="true">GUDKOFF &amp;</div></div>
      </div>
      <div id="kennedyAdBox">
        <div class="pct-head">
          <h3 id="kennedyAdTitle">Kennedy · A/D + SMA(10) + Bollinger (10, 2)</h3>
        </div>
        <div id="kennedyAdChart" class="chart-pane"><div class="gudkoff-mark" aria-hidden="true">GUDKOFF &amp;</div></div>
      </div>
      <div id="obvBox" hidden>
        <div class="pct-head"><h3 id="obvTitle">OBV · SMA(20)</h3></div>
        <div id="obvChart" class="chart-pane"><div class="gudkoff-mark" aria-hidden="true">GUDKOFF &amp;</div></div>
      </div>
      <div id="volRocBox">
        <div class="pct-head">
          <h3 id="volRocTitle">VP 3D · tilt + ROC</h3>
          <div class="volroc-controls">
            <div class="volroc-lupa" id="volRocLupa" title="Лупа у подвалов — без прокрутки наверх">
              <button type="button" data-interact="cursor" id="btnVolRocCursor">🖱 Курсор</button>
              <button type="button" data-interact="magnifier" id="btnVolRocMagnifier">🔍 Лупа</button>
            </div>
            <label>ROC
              <input type="number" id="volRocPeriod" min="1" max="250" value="12" />
            </label>
            <label>Vol SMA
              <input type="number" id="volSmaPeriod" min="1" max="250" value="20" />
            </label>
            <label class="vt-narrow">Buckets
              <input type="number" id="volBuckets" min="8" max="80" value="24" />
            </label>
            <label class="vt-narrow">Tilt
              <input type="number" id="volTilt" min="-1.5" max="1.5" step="0.05" value="0.55" />
            </label>
            <label class="vt-narrow">Width
              <input type="number" id="volWidth" min="0.25" max="1" step="0.05" value="0.72" />
            </label>
            <label class="vt-narrow">VA%
              <input type="number" id="volVaPct" min="50" max="95" step="5" value="70" />
            </label>
            <label class="vt-check">Bull/Bear
              <input type="checkbox" id="volSplit" checked />
            </label>
            <label class="vt-check">VWAP
              <input type="checkbox" id="volVwap" checked />
            </label>
            <span class="meta" id="volRocHint">синхрон с ценой · лупа у подвала</span>
          </div>
        </div>
        <div class="volroc-subhead" id="volRocPaneLabel">Подвал · ROC + Vol SMA</div>
        <div id="volRocChart" class="chart-pane"><div class="gudkoff-mark" aria-hidden="true">GUDKOFF &amp;</div></div>
        <div class="volroc-subhead">Подвал · 3D объём</div>
        <div id="volTerrainHost"><div class="gudkoff-mark" aria-hidden="true">GUDKOFF &amp;</div></div>
        <div id="volRocStatus"></div>
      </div>
      <div id="zcBox">
        <div class="pct-head">
          <h3 id="zcTitle">Полки · Кластеры цен</h3>
          <span class="meta" id="zcHint">пивоты → корзины по цене</span>
        </div>
        <div id="zcVerdict" class="zc-verdict zc-flat">
          <div class="zc-verdict-main">Сильная полка —</div>
          <div class="zc-verdict-sub">включите на тикере со свечами</div>
        </div>
        <p class="zc-howto">Красная линия = самая сильная полка · зелёная = ближайшая к цене · таблица = топ касаний. Кластер = несколько пивотов в одной ценовой корзине.</p>
        <div id="zcControls">
          <label>Пивот <input type="number" id="zcPivot" min="1" max="30" value="5" /></label>
          <label>Корзина % <input type="number" id="zcBucket" min="0.05" max="5" step="0.05" value="0.35" /></label>
          <label>Мин. касаний <input type="number" id="zcMinCount" min="1" max="10" value="2" /></label>
        </div>
        <div id="zcList"></div>
      </div>
      <div id="rsiStochBox">
        <div class="pct-head">
          <h3 id="rsiStochTitle">Панель RSI (14 / SMA9 / EMA45)</h3>
          <div id="rsiStochMode">
            <button type="button" data-pane="rsi" class="active">RSI (14 / SMA9 / EMA45)</button>
            <button type="button" data-pane="stoch">Stochastic (8, 5, 3)</button>
          </div>
        </div>
        <div id="rsiStochChart" class="chart-pane"><div class="gudkoff-mark" aria-hidden="true">GUDKOFF &amp;</div></div>
      </div>
      <div id="rsxBox">
        <div class="pct-head">
          <h3 id="rsxTitle">Панель Jurik RSX (14) · Ход / Сила / Слом</h3>
          <span class="meta" id="rsxHint">ось 50 · слом наклона</span>
        </div>
        <div id="rsxChart" class="chart-pane"><div class="gudkoff-mark" aria-hidden="true">GUDKOFF &amp;</div></div>
      </div>
      <div id="haBox">
        <div class="pct-head">
          <h3 id="haTitle">Панель Heikin-Ashi + EMA9</h3>
          <span class="meta" id="haRibbonHint">лента EMA9</span>
        </div>
        <div id="haChart" class="chart-pane"><div class="gudkoff-mark" aria-hidden="true">GUDKOFF &amp;</div></div>
      </div>
      <div id="cciBox">
        <div class="pct-head">
          <h3 id="cciTitle">Подвал · CCI(14)</h3>
          <span class="meta">+100 / −100</span>
        </div>
        <div id="cciChart" class="chart-pane"><div class="gudkoff-mark" aria-hidden="true">GUDKOFF &amp;</div></div>
      </div>
      <div id="wyckoffVolBox">
        <div class="pct-head">
          <h3>Подвал · Объём Вайкоффа (SMA 20)</h3>
          <span class="meta" id="wyckoffVolHint">спрос / предложение</span>
        </div>
        <div id="wyckoffVolChart" class="chart-pane"><div class="gudkoff-mark" aria-hidden="true">GUDKOFF &amp;</div></div>
      </div>
      <div id="strategyCard"></div>
      <div id="gann9Card" class="gann9-card"></div>
      <div class="board explain-compact" id="explainBoard" style="display:none;margin-top:10px;padding:10px;">
        <details>
          <summary id="explainTitle">Пояснения · индикаторы</summary>
        <div id="kennedySummary"></div>
        <div id="gannStatus"></div>
        <div id="borodenStatus"></div>
        <div id="elliottStatus"></div>
        <div id="kennedyStatus"></div>
        <div id="donchStatus"></div>
        <div id="optStatus"></div>
        <div id="pctRStatus"></div>
        <div id="rsiStochStatus"></div>
        <div id="rsxStatus"></div>
        <div id="madhStatus"></div>
        <div id="haStatus"></div>
        <div id="hillStatus"></div>
        <div id="fairStatus"></div>
        <div id="plummerStatus"></div>
        </details>
      </div>
    </div>
    <div class="event-feed-head">
      <strong>Лента нарративов</strong>
      <span class="nsi-badge" id="badgeNsiEvents" title="">NSI —</span>
    </div>
    <div id="eventList"></div>
  </div>
  <div class="board" id="loopsBoard" hidden>
    <h2>Петли рефлексивности Сороса</h2>
    <p class="hint">Только narrative-файлы не старше 14 дней.</p>
    <div class="loops" id="loops"></div>
  </div>
</section>

<section class="panel" id="tab-ofz">
  <div class="board">
    <h2>Кривая бескупонной доходности (КБД)</h2>
    <p class="hint" id="curveHint">Точки 1 / 2 / 5 / 10 / 15 лет.</p>
    <div class="chart small" id="curveChart"></div>
  </div>
  <div class="board">
    <h2>Покупки вторника и аномалии корпоратов</h2>
    <p class="hint">Снимок <span class="mono">data/bonds_tuesday_latest.csv</span>.</p>
    <div class="scroll"><table class="grid" id="bondsTable"></table></div>
  </div>
</section>

<section class="panel" id="tab-ps">
  <div class="board" id="psFloorBoard">
    <div class="ps-head">
      <div>
        <div class="sec-title-row">
          <h2>P/S к полу ряда</h2>
          <button type="button" class="help-q" data-help="psGuide" title="Как читать индикатор P/S" aria-expanded="false">?</button>
        </div>
        <p class="hint" id="psFloorHint">P/S каждой бумаги к полу её годового ряда. Срез пола — 18.11.2026, точка — последний клиринг.</p>
      </div>
      <div class="modes" id="psFloorBasket">
        <button type="button" data-basket="imoex" class="active">IMOEX</button>
        <button type="button" data-basket="bmi">Вне IMOEX</button>
      </div>
    </div>
    <div class="help-panel ps-guide" id="psGuide" hidden>
      <h3>Как читать индикатор P/S</h3>
      <p><strong>P/S (Price/Sales)</strong> — капитализация бумаги, делённая на продажи последнего полного года (у банков — ЧОД). Это не «дешевизна» относительно других акций, а <strong>свой</strong> множитель к <strong>своему</strong> минимуму за годовой ряд.</p>
      <p class="entry-best"><strong>Лучший вход (месяц ещё не закрыт):</strong> точка у своего пола, в полосе <strong>−12%…+5%</strong> к полу. Такие бумаги в блоке «Лучшие» (зелёная точка на ползунке).</p>
      <h4>График выбранной бумаги</h4>
      <ul>
        <li>Свечи — дневные.</li>
        <li><strong>Синяя линия</strong> — сегодняшний P/S, протянутый по цене (продажи года стоят на месте, меняется только котировка).</li>
        <li><strong>Чёрный пунктир</strong> — пол ряда (минимум годового P/S на срезе 18.11.2026).</li>
        <li><strong>Зелёные пунктиры</strong> — края полосы входа: −12% и +5% от пола.</li>
      </ul>
      <h4>Ползунки к полу</h4>
      <p>Зелёная полоса на шкале — от 12% под полом до 5% над ним. Чёрная черта — сам пол. Квадрат — текущий P/S. Нажатие на ползунок или тикер открывает бумагу в графике выше.</p>
      <p><strong>Наблюдаем</strong> — глубже −12%, внутри ряда или запрет на долгий вход (например Газпром, ИКС 5). <strong>Шорт</strong> — P/S выше потолка своего ряда; это не покупка, а дорого относительно своей истории.</p>
      <h4>Индикаторы для изучения</h4>
      <p>Кнопки под графиком P/S открывают расчёт по свечам выбранной бумаги. Можно включить несколько сразу. Колёсико и перетаскивание свечей двигают P/S и все открытые индикаторы на тот же отрезок. Перекрестие стоит на одном дне: в строке под свечами видно, что в этот день было на цене, на P/S и на индикаторе.</p>
      <p>На свечах P/S те же инструменты рисования, что и на вкладке «Свечи»: тренд, канал (верх красный / низ зелёный) и горизонтальный уровень (выше цены — сопротивление, ниже — поддержка). Линии общие для тикера и видны на обеих вкладках.</p>
      <ul>
        <li><strong>SMA 20 / 50 / 200</strong> — короткая, средняя и годовая средние на свечах. Цена над всеми тремя — восходящий порядок.</li>
        <li><strong>Jurik RSX</strong> — сглаженный момент. Выше 50 ход вверх, ниже 50 ход вниз. Слом наклона без свечи входом не считается.</li>
        <li><strong>%R (14)</strong> — положение закрытия в диапазоне 14 дней. Около 0 перекуплен, около −100 перепродан.</li>
        <li><strong>RSI (14)</strong> — сила хода. 70 и выше — перекуплен, 30 и ниже — перепродан, 50 — середина.</li>
        <li><strong>Stochastic (8, 5, 3)</strong> — %K и %D. Пересечение снизу у 20 — разворот вверх, сверху у 80 — разворот вниз.</li>
        <li><strong>Heikin-Ashi</strong> — сглаженные свечи. Серия зелёных без нижних теней — ход вверх, красных без верхних — ход вниз.</li>
      </ul>
    </div>
    <div class="ps-verdicts" id="psVerdicts"></div>
    <div class="modes ps-tickers" id="psTickerSwitch"></div>
    <div class="ps-screen" id="psScreen">
      <div class="ps-screen-label" id="psScreenLabel">Выберите тикер</div>
      <div id="psDrawWorkspace" class="ps-draw-workspace">
        <div class="ps-draw-toolbar">
          <div class="interact-toggle" id="psInteractToggle" title="Рисование на свечах P/S">
            <button type="button" data-interact="cursor" class="active">🖱 Курсор</button>
            <button type="button" data-interact="trend">／ Тренд</button>
            <button type="button" data-interact="channel">☰ Канал</button>
            <button type="button" data-interact="level">― Уровень</button>
            <button type="button" data-interact="fibret" title="Коррекция Фибоначчи">Φ Корр.</button>
            <button type="button" data-interact="fibproj" title="Проекция Фибоначчи">Φ Проек.</button>
            <button type="button" data-interact="fibtime" title="Проекция времени Фибоначчи">Φ Время</button>
            <button type="button" data-interact="move" title="Сдвинуть линии мышью · двойной клик — удалить">✥ Двигать</button>
          </div>
          <button type="button" id="btnPsDrawUndo" class="fs-btn" title="Удалить последний нарисованный объект">↩ Назад</button>
          <button type="button" id="btnPsClearDraw" class="fs-btn" title="Стереть всю разметку рисования на P/S">✕ Линии</button>
          <button type="button" class="help-q" data-help="psDrawHelpPanel" title="Как рисовать на P/S" aria-expanded="false">?</button>
        </div>
        <div class="help-panel" id="psDrawHelpPanel" hidden>
          <p class="draw-hint" id="psDrawHint">Рисование на P/S: тренд — 2 клика; канал — 3 клика, внутри пунктир середины; уровень — 1 клик. Сопротивление красное, поддержка зелёная. Несколько каналов отличаются цветом и толщиной.
            <span class="draw-legend"><span><span class="swatch res"></span>сопротивление</span><span><span class="swatch sup"></span>поддержка</span></span>
          </p>
        </div>
        <div class="wrap chart-pane">
          <div class="chart" id="psCandleChart"></div>
          <canvas id="psDrawOverlay" class="draw-overlay" aria-hidden="true"></canvas>
        </div>
      </div>
      <div class="ps-cross" id="psCrossRead">Наведите на свечу — P/S и индикаторы встанут на этот же день.</div>
      <div class="chart" id="psStockChart"></div>
      <div class="ps-study-label">Индикаторы для изучения</div>
      <div class="modes" id="psStudyModes">
        <button type="button" data-study="sma">SMA 20 / 50 / 200</button>
        <button type="button" data-study="rsx">Jurik RSX</button>
        <button type="button" data-study="pctr">%R (14)</button>
        <button type="button" data-study="rsi">RSI (14)</button>
        <button type="button" data-study="stoch">Stochastic</button>
        <button type="button" data-study="ha">Heikin-Ashi</button>
      </div>
      <div id="psStudyStack"></div>
      <p class="hint" id="psScreenVerdict"></p>
    </div>
    <h3 style="margin:4px 0 2px">Ползунки к полу</h3>
    <div id="psFloorList"></div>
    <h3 style="margin:14px 0 6px">Портфель</h3>
    <div class="ps-book">
      <input id="psFloorDraft" type="text" placeholder="Тикер" autocomplete="off">
      <button type="button" id="psFloorBought">Куплено</button>
      <button type="button" id="psFloorPlanned">Собираюсь купить</button>
    </div>
    <div class="ps-books" id="psFloorBooks"></div>
    <div class="scroll" id="psFloorTableWrap"></div>
    <div id="fcStockHost"></div>
  </div>
  <div class="board">
    <h2>Накопленный P/S IMOEX</h2>
    <p class="hint">Ряд из <span class="mono">almanac_ps_history.md</span>. <button type="button" class="png-btn" data-png="psChart" data-png-name="ps-imoex">📷 PNG</button></p>
    <div class="chart small" id="psChart"></div>
  </div>
  <div class="board" id="stockRadarBoard">
    <h2>Радар акций · P/S скринер</h2>
    <p class="hint">Сводная панель: див.%, RRG, SCTR, P/E · долг · ROE (светофор), грейд качества, техника, Ганн, сигнал и ★. Фундаментал — Smart-Lab LTM; P/E обновляется с капитализацией. Грейд A: ND/EBITDA&lt;1.5 + ROE&gt;15% + P/E&lt;8. Сигнал 🔥 не ставится на грейд D.</p>
    <div class="modes" id="stockRadarModes">
      <button type="button" data-radar-mode="all" class="active">Все акции</button>
      <button type="button" data-radar-mode="watch">★ Мои акции</button>
      <button type="button" data-radar-mode="div">Дивидендные ≥8%</button>
      <button type="button" data-radar-mode="sctr">SCTR ≥65</button>
      <button type="button" data-radar-mode="quality">Только надёжные (A/B)</button>
      <button type="button" id="btnMinerviniLeaders">🏆 Только лидеры Минервини (≥6/8 или VCP)</button>
    </div>
    <p class="hint" id="stockRadarNote"></p>
    <div id="fbEquityHost" aria-label="Перекос толпы во фьючерсах на акции"></div>
    <div class="scroll"><table class="grid" id="psTable"></table></div>
    <div id="snPsBoard" class="sn-host" aria-label="Сезонность выбранной акции"></div>
  </div>
</section>

<section class="panel" id="tab-fractions">
  <div class="board" id="sectorRotationBoard">
    <h2>SR MOEX · Сектора <button type="button" class="png-btn" data-png="sectorRotationBoard" data-png-name="sr-moex">📷 PNG</button></h2>
    <p class="hint">Единый вердикт ротации + одна таблица секторов. Режим по умолчанию — SR MOEX v1.0 (Pine, 10 секторов); Стовалл — 9 отраслей. Клик по тикеру лидеров → вкладка P/S (Радар акций). Клик по строке сектора → сезонность ниже.</p>
    <div class="rot-verdict" id="rotationVerdict"></div>
    <div id="sectorRotationCycle" class="stovall-cycle"></div>
    <div class="modes" id="sectorRotationModes">
      <button type="button" data-rot-model="sr_moex" class="active">SR MOEX v1.0 (Pine)</button>
      <button type="button" data-rot-model="stovall">Классика Стовалла</button>
    </div>
    <div class="modes" id="sectorRotationHorizon">
      <button type="button" data-horizon="tactical">Тактика 20/10</button>
      <button type="button" data-horizon="cycle" class="active">Цикл 60/30</button>
      <button type="button" data-horizon="long">Долгосрок 120/60</button>
      <button type="button" data-horizon="invest" data-sr-only="1">Инвест 252/126</button>
    </div>
    <div class="scroll"><table class="grid" id="sectorRotationTable"></table></div>
    <p class="hint" id="sectorRotationNote"></p>
    <div id="snSectorBoard" class="sn-host" aria-label="Сезонность секторов рынка РФ"></div>
    <!-- legacy anchors kept for any external hooks -->
    <div id="stovallCycle" hidden></div>
    <div id="stovallTable" hidden></div>
    <div id="stovallNote" hidden></div>
    <div id="stovallHorizon" hidden></div>
    <div id="srMoexVerdict" hidden></div>
    <div id="srMoexCycle" hidden></div>
    <div id="srMoexRate" hidden></div>
    <div id="srMoexCurve" hidden></div>
    <div id="srMoexTable" hidden></div>
    <div id="srMoexNote" hidden></div>
    <div id="srMoexHorizon" hidden></div>
  </div>
  <div class="board">
    <h2>Межрыночные дроби · 5 и 20 сессий</h2>
    <p class="hint">Направление по закрытиям. Бары — сила 20с (зелёный плюс / красный минус).</p>
    <div class="scroll"><table class="grid" id="fracTable"></table></div>
  </div>
  <div class="board">
    <h2>Рейтинг отраслей по избытку к IMOEX</h2>
    <p class="hint">Дневной избыток к IMOEX с компактным баром силы.</p>
    <div class="scroll"><table class="grid" id="sectorTable"></table></div>
  </div>
</section>

<section class="panel" id="tab-almanac">
  <div class="board almanac-board">
    <div class="almanac-head">
      <div>
        <h2>6. Сводка Альманаха · Выпуск журнала</h2>
        <p class="hint" id="diffHint">Конвейер ежемесячного выпуска: NSI, табло 90/10→30/70, Было/Стало, таблицы A/B/C. Выпуск №1 зафиксирован на 2026-11-20.</p>
      </div>
      <div class="almanac-actions">
        <span class="nsi-badge" id="almanacNsiBadge" title="">NSI —</span>
        <button type="button" id="almanacExportMd">Выгрузить выпуск журнала (.md)</button>
        <button type="button" id="almanacPrintIssue">📰 Открыть выпуск журнала (Печать / PDF)</button>
        <button type="button" id="almanacCopyIssue">📋 Скопировать текст</button>
        <button type="button" id="almanacSocialPost">📱 Пост для соцсетей</button>
        <button type="button" id="almanacCoverGen">🎨 Генератор обложки / инфографики</button>
      </div>
    </div>

    <div id="almanacCompositeHost" aria-label="Композитный индекс РФ в Альманахе"></div>
    <div id="almanacDalioHost" aria-label="Матрица Далио и поворот ликвидности в Альманахе"></div>

    <div class="plan-board" id="almanacPlanBoard" aria-label="Табло торгового плана 2026–2032"></div>

    <div class="modes" id="almanacCompareModes" role="group" aria-label="Окно сравнения">
      <button type="button" data-almanac-mode="since_issue" class="active">С прошлого выпуска (2026-11-20)</button>
      <button type="button" data-almanac-mode="mtd">Текущий месяц (MTD)</button>
      <button type="button" data-almanac-mode="sessions20">За 20 торговых сессий</button>
    </div>
    <div class="scroll"><table class="grid" id="diffTable"></table></div>

    <h3 class="almanac-sub">Таблица А · Помесячный NSI и IMOEX</h3>
    <p class="hint">Продолжение Главы 3: NSI месяца, накопление, закрытие IMOEX и сезонная норма 2021–2026.</p>
    <div class="scroll"><table class="grid" id="almanacTableA"></table></div>

    <h3 class="almanac-sub">Таблица Б · Новые зигзаг-эпизоды RAI (≥ 5% с ноября 2026)</h3>
    <p class="hint">Продолжение Приложения В: волны падения/восстановления IMOEX.</p>
    <div class="scroll"><table class="grid" id="almanacTableB"></table></div>

    <h3 class="almanac-sub">Таблица В · Облигации и дивиденды на дату среза</h3>
    <p class="hint">Топ-5 ОФЗ/корпоратов по YTM и топ-5 дивидендных акций из Радара.</p>
    <div class="almanac-split">
      <div class="scroll"><table class="grid" id="almanacTableCBonds"></table></div>
      <div class="scroll"><table class="grid" id="almanacTableCDivs"></table></div>
    </div>

    <h3 class="almanac-sub">Ширина рынка · Бычий процент (BPI) по рынку и секторам</h3>
    <p class="hint" id="almanacBpiHint">P&amp;F Buy% · MOEX / эшелоны / 9 секторов. Клик по строке — вкладка 12, фокус BPI.</p>
    <div class="scroll"><table class="grid" id="almanacBpiTable"></table></div>

    <h3 class="almanac-sub">Сезонные фавориты на следующий месяц</h3>
    <p class="hint" id="almanacSeasonHint">Сектора и акции с Win Rate ≥ 65% · наш сезонный расчёт для рынка РФ.</p>
    <div class="scroll"><table class="grid" id="almanacSeasonTable"></table></div>

    <h3 class="almanac-sub">Наш макро-барометр рынка РФ</h3>
    <p class="hint">4 индикатора: Бум-Спад · E/P vs КБД · М2−ИПЦ · MCXSM/MOEXBC.</p>
    <div id="ydAlmanacHost" aria-label="Наши макро-индикаторы РФ в Альманахе"></div>

    <h3 class="almanac-sub">Макро-пульс РФ: Ставки, Бюджет, Кредит и Валюта</h3>
    <p class="hint">5 индикаторов: КБД1Y−RUSFAR · Breakeven · Brent₽ · кредит · долларизация.</p>
    <div id="mpAlmanacHost" aria-label="Макро-пульс РФ в Альманахе"></div>
  </div>
</section>

<!-- LARRY_WILLIAMS_TAB_BEGIN -->
<section class="panel" id="tab-larry">
  <div class="lw-board">
    <div class="lw-head">
      <div>
        <div class="sec-title-row">
          <h2>Индикаторы по методике Ларри Уильямса</h2>
          <button type="button" class="help-q" data-help="lwGuide" title="Как читать индикаторы" aria-expanded="false">?</button>
        </div>
        <p class="hint">Сканер + панели по тикеру + MOEX A/D по вселенной акций терминала.</p>
      </div>
      <div class="lw-controls">
        <label for="lwDynamicSelect">5-я панель</label>
        <select id="lwDynamicSelect">
          <option value="vixfix" selected>VIXFIX</option>
          <option value="willtrend">WillTrend (цена)</option>
          <option value="wad">WAD (A/D цены)</option>
          <option value="pinch">Pinch / Paunch</option>
          <option value="willval">WillVal</option>
          <option value="cycle">Cycle Forecast</option>
          <option value="mfi">Money Flow Index</option>
        </select>
      </div>
    </div>
    <div class="help-panel lw-howto" id="lwGuide" hidden>
      <h3>Как читать индикаторы</h3>
      <ul>
        <li><strong>WillTrend</strong> — typical price на шкале цены; смотреть, где close относительно линии.</li>
        <li><strong>True Seasonal DETREND(1г / 10л)</strong> — сезонная волна по календарю после снятия тренда; 10л сглаженнее.</li>
        <li><strong>MFI(14)</strong> — денежный поток 0–100; &lt;20 перепроданность, &gt;80 перекупленность.</li>
        <li><strong>VIXFIX</strong> — (макс. close за 22 − Low) / макс. close × 100; пики = «страх».</li>
        <li><strong>WAD (A/D цены)</strong> — кумулятив Williams Accumulation/Distribution по OHLC тикера (без объёма). Дивергенция с ценой важнее уровня.</li>
        <li><strong>WillVal</strong> — где close в 20-дневном диапазоне хай–лоу (0–100).</li>
        <li><strong>Pinch / Paunch</strong> — сжатие BB внутри KC / импульс после сжатия.</li>
        <li><strong>Cycle Forecast</strong> — доминирующий лаг цикла по цене.</li>
        <li><strong>MOEX A/D</strong> — кумулятив advances−declines по акциям терминала (не NYSE). Дивергенции с индексом/тикером.</li>
      </ul>
    </div>
    <div class="lw-scanner-bar">
      <button type="button" id="lwScanBtn">Сканировать все тикеры</button>
      <span id="lwScanStatus">Сигналы: не сканировано</span>
    </div>
    <div id="lwTickers" class="lw-tickers" hidden></div>
    <div class="lw-signal-filters" id="lwSignalFilters" role="group" aria-label="Фильтр сигналов сканера">
      <button type="button" data-lw-filter="all" class="active">Все</button>
      <button type="button" data-lw-filter="buy">🟢 Покупать</button>
      <button type="button" data-lw-filter="sell">🔴 Продавать</button>
    </div>
    <div class="lw-signal-wrap">
      <table class="lw-signal-table" id="lwSignalTable">
        <thead>
          <tr><th>Тикер</th><th>Сигнал</th><th>Статус</th><th>MFI</th></tr>
        </thead>
        <tbody id="lwSignalBody"></tbody>
      </table>
    </div>
    <div id="lwVerdict" class="lw-verdict lw-verdict--wait" data-tone="wait">
      <div class="lw-verdict-badge" id="lwVerdictBadge">ЖДАТЬ</div>
      <div class="lw-verdict-k" id="lwVerdictTitle">Вердикт системы</div>
      <div class="lw-verdict-v" id="lwVerdictDetail">Выберите тикер — сводка появится здесь.</div>
    </div>
    <div class="lw-pane-toggles" id="lwPaneToggles">
      <span class="lw-pane-toggles-label">Панели:</span>
      <label><input type="checkbox" data-lw-pane="season1" checked> Сезонность 1г</label>
      <label><input type="checkbox" data-lw-pane="season10" checked> Сезонность 10л</label>
      <label><input type="checkbox" data-lw-pane="mfi" checked> Money Flow</label>
      <label><input type="checkbox" data-lw-pane="dynamic" checked> 5-я панель</label>
      <label><input type="checkbox" data-lw-pane="breadth" checked> MOEX A/D</label>
    </div>
    <div class="lw-pane" data-lw-pane="price">
      <div class="lw-pane-h"><span>Цена OHLC</span><span id="lwPriceMeta">панель 1</span></div>
      <div class="lw-chart" id="lwPrice"></div>
    </div>
    <div class="lw-pane" data-lw-pane="season1">
      <div class="lw-pane-h"><span>True Seasonal · DETREND(1г)</span><span>панель 2</span></div>
      <div class="lw-chart" id="lwSeason1"></div>
    </div>
    <div class="lw-pane" data-lw-pane="season10">
      <div class="lw-pane-h"><span>True Seasonal · DETREND(10л)</span><span>панель 3</span></div>
      <div class="lw-chart" id="lwSeason10"></div>
    </div>
    <div class="lw-pane" data-lw-pane="mfi">
      <div class="lw-pane-h"><span>Money Flow Index (14)</span><span>панель 4</span></div>
      <div class="lw-chart" id="lwMfi"></div>
    </div>
    <div class="lw-pane" data-lw-pane="dynamic">
      <div class="lw-pane-h"><span id="lwDynamicLabel">VIXFIX</span><span>панель 5</span></div>
      <div class="lw-chart" id="lwDynamic"></div>
      <p id="lwCycleNote" class="lw-pane-note"></p>
    </div>
    <div class="lw-pane" data-lw-pane="breadth">
      <div class="lw-pane-h"><span>MOEX Advance/Decline</span><span id="lwBreadthMeta">панель 6</span></div>
      <div class="lw-chart" id="lwBreadth"></div>
      <p id="lwBreadthNote" class="lw-pane-note"></p>
    </div>
  </div>
</section>
<!-- LARRY_WILLIAMS_TAB_END -->

<!-- MACRO_RADAR_TAB_BEGIN -->
<section class="panel active" id="tab-macro">
  <div class="mh-home" id="macroHome">
    <div class="mh-home-head">
      <div>
        <h2>Макро-Радар · Главный дашборд</h2>
        <p class="hint">Межрыночная матрица Мерфи, светофоры акций (по методике Ларри Уильямса) и облигаций, Risk Gauge и текстовый вывод. Данные из уже загруженного терминала (без новых запросов, пока не нажмёте «Обновить»).</p>
      </div>
      <div class="mh-actions">
        <button type="button" id="mhRefreshBtn">Обновить</button>
        <span id="mhStatus">—</span>
      </div>
    </div>

    <div class="mh-brief-tools">
      <button type="button" id="mhSocialPost">📱 Пост для соцсетей</button>
      <button type="button" id="mhCoverGen">🎨 Генератор обложки / инфографики</button>
      <button type="button" id="mhTrendPanelBtn" aria-expanded="false" aria-controls="trendPanelHost">Панель трендов</button>
    </div>
    <div class="tp-panel" id="trendPanelHost" hidden aria-label="Панель трендов индексов и ОФЗ"></div>
    <div class="mh-briefing" id="mhBriefing" aria-label="Утренний брифинг">
      <article class="mh-brief-card" data-brief="regime">
        <div class="mh-brief-k">Режим рынка</div>
        <div class="mh-brief-v" id="mhBriefRegime">—</div>
        <div class="mh-brief-s" id="mhBriefRegimeSub">LEI / Мерфи</div>
      </article>
      <article class="mh-brief-card" data-brief="equity">
        <div class="mh-brief-k">Лучшая идея · акции</div>
        <div class="mh-brief-v" id="mhBriefEquity">—</div>
        <div class="mh-brief-s" id="mhBriefEquitySub">сектор RRG + пол P/S</div>
      </article>
      <article class="mh-brief-card" data-brief="bond">
        <div class="mh-brief-k">Лучшая облигация</div>
        <div class="mh-brief-v" id="mhBriefBond">—</div>
        <div class="mh-brief-s" id="mhBriefBondSub">по фильтрам</div>
      </article>
      <article class="mh-brief-card" data-brief="fresh">
        <div class="mh-brief-k">Свежесть данных</div>
        <div class="mh-brief-v" id="mhBriefFresh">—</div>
        <div class="mh-brief-s" id="mhBriefFreshSub">KPI vs IMOEX</div>
      </article>
      <article class="mh-brief-card mh-brief-card--nsi" data-brief="nsi" id="mhBriefNsiCard" title="Шкала балла события: −2 сильный шок, −1 негатив, 0 нейтрально, +1 позитив, +2 сильный позитив. NSI месяца — сумма этих баллов. Покупки акций по плану — при NSI ≥ 0.">
        <div class="mh-brief-k">NSI · Новостной барометр (Глава 3 Альманаха)</div>
        <div class="mh-brief-v" id="mhBriefNsi">—</div>
        <div class="mh-brief-s" id="mhBriefNsiSub">Сумма оценок новостей за месяц (−2…+2) · Негативный фон (покупки акций по плану при NSI ≥ 0)</div>
      </article>
      <article class="mh-brief-card" data-brief="aaii" id="mhBriefAaiiCard" title="Физики: доля лонгов физических лиц во фьючерсах MIX, MXI и IMOEXF. Выше 75% — эйфория, ниже 35% — пессимизм.">
        <div class="mh-brief-k">Физики · настроение</div>
        <div class="mh-brief-v" id="mhBriefAaii">—</div>
        <div class="mh-brief-s" id="mhBriefAaiiSub">лонги физлиц · MIX / MXI / IMOEXF</div>
      </article>
      <article class="mh-brief-card" data-brief="naaim" id="mhBriefNaaimCard" title="Институционалы: доля лонгов юрлиц во фьючерсах на индекс плюс оборот индексных фондов к LQDT.">
        <div class="mh-brief-k">Институционалы · экспозиция</div>
        <div class="mh-brief-v" id="mhBriefNaaim">—</div>
        <div class="mh-brief-s" id="mhBriefNaaimSub">лонги юрлиц + фонды акций / LQDT</div>
      </article>
      <article class="mh-brief-card mh-brief-card--link" data-brief="bpi" id="mhBriefBpiCard" title="Открыть BPI на вкладке 12" role="button" tabindex="0">
        <div class="mh-brief-k">Ширина рынка · BPI MOEX</div>
        <div class="mh-brief-v" id="mhBriefBpi">—</div>
        <div class="mh-brief-s" id="mhBriefBpiSub">P&amp;F · вкладка 12</div>
      </article>
      <article class="mh-brief-card" data-brief="composite" id="mhBriefCompositeCard" title="Авторский композитный индекс РФ">
        <div class="mh-brief-k">Композитный индекс РФ</div>
        <div class="mh-brief-v" id="mhBriefComposite">—</div>
        <div class="mh-brief-s" id="mhBriefCompositeSub">0–100 · неделя / месяц</div>
      </article>
    </div>

    <div class="ci-panel" id="compositeIndexHost" aria-label="Авторский Композитный Индекс РФ">
      <div class="ci-head">
        <div>
          <div class="sec-title-row">
            <h3>Авторский Композитный Индекс РФ (0–100) vs IMOEX</h3>
            <button type="button" class="help-q" data-help="ciGuide" title="Как читать композитный индекс" aria-expanded="false">?</button>
            <button type="button" class="png-btn" data-png="ciChart" data-png-name="composite-imoex">📷 PNG</button>
          </div>
          <p class="hint">Индекс отвечает на один вопрос: какой сейчас макро-фон для акций. Он сводит ликвидность, оценку против ОФЗ, ширину рынка, сырьё и фандинг в шкалу 0–100. Выше 65 — бычий режим, 35–65 — нейтральный, ниже 35 — защитный.</p>
        </div>
        <div class="ci-actions">
          <button type="button" id="ciWeightsBtn">⚙ Настроить веса</button>
        </div>
      </div>
      <div class="help-panel" id="ciGuide" hidden>
        <h3>Как читать Авторский Композитный Индекс РФ</h3>
        <ul>
          <li><strong>Суть:</strong> сводит 5 контуров (ставки и М2, наша модель оценки РФ E/P vs ОФЗ, ширину BPI, рублёвое сырьё и фандинг/NSI) в шкалу 0–100.</li>
          <li><strong>Зоны:</strong> выше 65 — зелёная, бычий режим, фокус на акциях; 35–65 — жёлтая, нейтральный баланс; ниже 35 — красная, защитный режим, приоритет ОФЗ / Ступень 0 альманаха.</li>
          <li><strong>Ранние сигналы:</strong> пересечение синей линией индекса своей скользящей SMA(20) снизу вверх и синие точки дивергенции (минимум IMOEX при развороте композита вверх) — сигнал начинать осторожный набор акций до общего разворота.</li>
        </ul>
      </div>
      <div class="ci-kpis" id="ciKpis"></div>
      <p class="hint" id="ciAction">—</p>
      <svg class="ci-chart" id="ciChart" role="img" aria-label="IMOEX и композитный индекс"></svg>
      <div class="ci-legend">
        <span>Фон IMOEX: зелёный &gt; 65 · жёлтый 35–65 · красный &lt; 35</span>
        <span>Синяя линия — композит · оранжевая — SMA(20)</span>
        <span>Точки — дивергенция: минимум IMOEX и разворот композита выше SMA(20)</span>
      </div>
      <div id="ciBacktest"></div>
      <p class="hint" id="ciCoverage"></p>
      <div class="ci-weights" id="ciWeights">
        <div class="ci-weight-row"><span>Ликвидность и ставки</span><input type="range" min="0" max="100" value="30" data-block="liquidity"><span data-weight-label="liquidity">30%</span></div>
        <div class="ci-weight-row"><span>Оценка и долг</span><input type="range" min="0" max="100" value="25" data-block="valuation"><span data-weight-label="valuation">25%</span></div>
        <div class="ci-weight-row"><span>Ширина и импульс</span><input type="range" min="0" max="100" value="25" data-block="breadth"><span data-weight-label="breadth">25%</span></div>
        <div class="ci-weight-row"><span>Сырьё и валюта</span><input type="range" min="0" max="100" value="10" data-block="commodity"><span data-weight-label="commodity">10%</span></div>
        <div class="ci-weight-row"><span>Сентимент и фандинг</span><input type="range" min="0" max="100" value="10" data-block="sentiment"><span data-weight-label="sentiment">10%</span></div>
        <button type="button" id="ciWeightsReset">Вернуть веса 30/25/25/10/10</button>
      </div>
    </div>

    <div class="dm-panel" id="dalioMatrixHost" aria-label="Матрица 4 макро-режимов (по методике Рэя Далио и С. Дракенмиллера)">
      <div class="dm-head">
        <div>
          <div class="sec-title-row">
            <h3>Матрица 4 макро-режимов (по методике Рэя Далио и С. Дракенмиллера)</h3>
            <button type="button" class="help-q" data-help="dmGuide" title="Как читать матрицу Далио и сигнал Дракенмиллера" aria-expanded="false">?</button>
          </div>
          <p class="hint">Рост — кредитный импульс РФ и наш индекс Бум-Спад. Инфляция — breakeven ОФЗ-ПД−ОФЗ-ИН и ИПЦ г/г. Ликвидность — вторая производная М2−ИПЦ, КБД1Y−RUSFAR и композитного индекса.</p>
        </div>
      </div>
      <div class="help-panel" id="dmGuide" hidden>
        <h3>Как читать режимы Далио и поворот Дракенмиллера</h3>
        <ul>
          <li><strong>Ось роста.</strong> Кредитный импульс РФ сравнивается с прошлым месяцем, наш индекс Бум-Спад — со своей SMA50. Если оба ряда выше базы, рост ускоряется. Если оба ниже — замедляется. При расхождении ось следует за Бум-Спадом относительно значения около месяца назад.</li>
          <li><strong>Ось инфляции.</strong> Рыночный breakeven (ОФЗ-ПД − ОФЗ-ИН) сравнивается с уровнем около месяца назад, годовой ИПЦ — с прошлым месяцем. Рост обоих рядов значит, что инфляция ускоряется.</li>
          <li><strong>Квадрант 1, золотая середина:</strong> рост ↑ и инфляция ↓. Приоритет — акции роста и банки: SBER, T, YDEX, OZON.</li>
          <li><strong>Квадрант 2, инфляционный бум:</strong> рост ↑ и инфляция ↑. Приоритет — сырьевые экспортёры LKOH, ROSN, PLZL, GMKN и линкеры ОФЗ-ИН.</li>
          <li><strong>Квадрант 3, стагфляция:</strong> рост ↓ и инфляция ↑. Приоритет — фонд ликвидности LQDT, флоатеры ОФЗ-ПК, золото GLDRUBF и защитный потребсектор X5.</li>
          <li><strong>Квадрант 4, дефляционное охлаждение:</strong> рост ↓ и инфляция ↓. Приоритет — длинные ОФЗ с фиксированным купоном 26238, 26243 и 26244.</li>
          <li><strong>Дракенмиллер.</strong> Смотрим не только уровень ликвидности, но и ускорение: как изменились Δ(М2 − ИПЦ), Δ(КБД 1Y − RUSFAR) и Δ композитного индекса. Рост спреда КБД1Y−RUSFAR считается сжатием ликвидности. Если макро-фон ещё слабый, а скорость сжатия уже развернулась вверх, это ранний опережающий сигнал. Если ликвидность продолжает сжиматься — режим защиты.</li>
        </ul>
      </div>
      <div data-dm-body></div>
    </div>

    <div id="mhRiskGauge" data-zone="none" aria-label="Risk Gauge">
      <div class="mh-risk-top">
        <span class="mh-risk-score" id="mhRiskScore">—</span>
        <span class="mh-risk-label" id="mhRiskLabel">Композитный риск</span>
      </div>
      <div class="mh-risk-bar"><div id="mhRiskFill" data-zone="none"></div></div>
    </div>

    <div class="mh-section-title">Межрыночная матрица</div>
    <div id="mhMatrixGrid"></div>
    <div id="mhMatrixRegime">—</div>

    <div class="mh-grid-2">
      <div>
        <div class="mh-section-title">Светофор по акциям (по методике Ларри Уильямса)</div>
        <div class="mh-table-wrap">
          <table>
            <thead>
              <tr><th>Тикер</th><th>Сигнал</th><th>MFI</th><th>Тренд</th></tr>
            </thead>
            <tbody id="mhEquityBody"></tbody>
          </table>
        </div>
      </div>
      <div>
        <div class="mh-section-title">Светофор по облигациям · жёсткий фильтр</div>
        <div class="mh-table-wrap">
          <table>
            <thead>
              <tr><th>SECID</th><th>YTM</th><th>Дюрация</th><th>G-спред</th></tr>
            </thead>
            <tbody id="mhBondBody"></tbody>
          </table>
        </div>
      </div>
    </div>

    <div class="mh-section-title">Аналитический вывод</div>
    <div id="narrative-output" data-tone="none">Нет данных</div>

    <div id="ydMacroHost" aria-label="Наш макро-барометр рынка РФ"></div>

    <div id="mpMacroHost" aria-label="Макро-пульс РФ"></div>

    <div id="fvMacroHost" aria-label="Темп рынков — насколько облигации, акции и сырьё растут быстрее экономики"></div>

    <div id="fbMacroHost" aria-label="Базис и фандинг FORTS"></div>
  </div>

  <div class="mr-board">
    <div class="mh-lei-sep">Ниже — детальный Российский LEI (прежняя панель)</div>
    <div class="mr-head">
      <div>
        <div class="sec-title-row">
          <h2>Макро-Радар · Российский LEI</h2>
          <button type="button" class="help-q" data-help="mrGuide" title="Как читать Российский LEI" aria-expanded="false">?</button>
        </div>
        <p class="hint">Межрыночный анализ по Джону Мерфи: ставка ЦБ, наклон КБД, RGBI, IMOEX, USD/RUB. Опережающий композит для раннего сигнала замедления.</p>
      </div>
    </div>
    <div id="mrWarn" class="mr-warn" role="alert"></div>
    <div class="help-panel mr-howto" id="mrGuide" hidden>
      <h3>Как читается Российский LEI</h3>
      <ul>
        <li><strong>Ставка ЦБ (30%)</strong> — рост ставки = минус для кредитования и LEI.</li>
        <li><strong>Наклон КБД 10−2 (20%)</strong> — инверсия (отрицательный спред) = сильный сигнал рецессии.</li>
        <li><strong>RGBI (20%)</strong> — падение гособлигаций = ожидание роста ставок/инфляции.</li>
        <li><strong>IMOEX (15%)</strong> — падение акций = ухудшение ожиданий бизнеса.</li>
        <li><strong>USD/RUB (15%)</strong> — резкое ослабление рубля = инфляционное давление.</li>
        <li><strong>Цвет LEI</strong>: зелёный — ускорение; красный — замедление; ярко-красный — падение ≥4% за ~6 месяцев.</li>
        <li>Плавающая кнопка «Макро-Радар» доступна на всех вкладках; на свечах — кнопка <span class="mono">LEI</span> на нижнем графике.</li>
      </ul>
    </div>
    <div id="mrKpis" class="mr-kpis"></div>
    <div class="mr-grid">
      <div class="mr-pane">
        <div class="mr-pane-h"><span>Российский LEI</span><span id="mrLeiMeta">—</span></div>
        <div class="mr-chart" id="mrLeiChart"></div>
      </div>
      <div class="mr-pane">
        <div class="mr-pane-h"><span>КБД (кривая)</span><span>1Y–10Y</span></div>
        <div class="mr-chart" id="mrCurveChart"></div>
        <div class="mr-legend" id="mrCurveLegend"></div>
      </div>
      <div class="mr-pane">
        <div class="mr-pane-h"><span>RGBI</span><span>гособлигации</span></div>
        <div class="mr-chart" id="mrRgbiChart"></div>
      </div>
    </div>
    <div class="mr-components">
      <table>
        <thead>
          <tr><th>Компонент</th><th>Вес</th><th>Уровень</th><th>Вклад в LEI</th></tr>
        </thead>
        <tbody id="mrCompBody"></tbody>
      </table>
    </div>
    <p class="mr-note">Данные: <span class="mono">DATA.macroRadar</span> (ЦБ / ofz_daily / indices / candles). Live ISS — best-effort при наличии сети. Не является индивидуальной инвестиционной рекомендацией.</p>
  </div>
</section>
<!-- MACRO_RADAR_TAB_END -->

<!-- RRG_TAB_BEGIN -->
<section class="panel" id="tab-rrg">
  <div class="rrg-board">
    <div class="rrg-head">
      <div>
        <div class="sec-title-row">
          <h2 id="rrgTitle">RRG Multi-TF · Сектора МОЕХ</h2>
          <button type="button" class="help-q" data-help="rrgHowTo" title="Как читать эту вкладку" aria-expanded="false">?</button>
        </div>
        <p class="hint" id="rrgHint">Три слоя. Сверху вниз: ① RRG M+W+D → ② Мёрфи → ③ SCTR. Макро SR MOEX — на вкладке «5. SR MOEX · Сектора». Клик по сектору — подвал по акциям.</p>
        <div class="rrg-breadcrumb" id="rrgBreadcrumb" hidden></div>
      </div>
      <div class="rrg-controls">
        <button type="button" id="rrgBackBtn" hidden>← Сектора</button>
        <label for="rrgUniverse">Данные
          <select id="rrgUniverse">
            <option value="moex_sectors_iss">Сектора МОЕХ (ISS)</option>
          </select>
        </label>
        <label for="rrgRatioLen">RS-Ratio
          <input type="number" id="rrgRatioLen" min="5" max="100" value="14" />
        </label>
        <label for="rrgMomLen">RS-Mom
          <input type="number" id="rrgMomLen" min="5" max="100" value="14" />
        </label>
        <label for="rrgNormLen">Norm
          <input type="number" id="rrgNormLen" min="20" max="252" value="45" />
        </label>
        <label for="rrgTailLen">Хвост W
          <input type="number" id="rrgTailLen" min="3" max="20" value="6" />
        </label>
        <label for="rrgPlotScale">Оси ±
          <input type="number" id="rrgPlotScale" min="1" max="5" step="0.5" value="2.5" />
        </label>
        <button type="button" id="rrgScanBtn">Считать RRG</button>
        <span id="rrgStatus">RRG не считался</span>
      </div>
    </div>

    <div class="help-panel rrg-howto" id="rrgHowTo" hidden>
      <h3 class="rrg-howto-title">Как читать эту вкладку</h3>
      <ol class="rrg-howto-steps">
        <li><strong>① RRG M+W+D</strong> — вращение относительной силы: LEAD/IMPR/WEAK/LAG на месяце, неделе и дне. BULL 3/3 = все ТФ за покупку.</li>
        <li><strong>② Мёрфи</strong> — кто реально обгоняет IMOEX (ratio↑) и какие акции внутри сектора сильнее индекса. Клик по тикеру — свечи.</li>
        <li><strong>③ SCTR</strong> — насколько сектор или бумага технически сильнее рынка. Клик по строке — провал в акции: там же SCTR + RRG + Мёрфи по бумагам.</li>
      </ol>
      <p class="rrg-howto-note">Макро-фаза RUSFAR и score секторов — вкладка «5. SR MOEX · Сектора». Если блоки спорят — это нормально: разные окна. Ищем пересечение.</p>
    </div>

    <div class="rrg-layer" id="rrgLayerBlock">
      <div class="rrg-layer-head">
        <h3 class="rrg-layer-title"><span class="rrg-step">①</span> RRG · куда крутится относительная сила</h3>
        <p class="rrg-readas">Что понимаем: «в какой фазе вращения сектор на M / W / D». BULL 3/3 = согласие ТФ. Клик по строке — акции сектора.</p>
      </div>
    <div class="rrg-grid">
      <div>
        <h3 style="margin:0 0 6px;font-size:13px;letter-spacing:0.04em;text-transform:uppercase">Weekly RRG</h3>
        <div class="rrg-chart-wrap" id="rrgChart"></div>
      </div>
      <div>
        <h3 style="margin:0 0 6px;font-size:13px;letter-spacing:0.04em;text-transform:uppercase">Сводка M+W+D</h3>
        <div class="rrg-summary" id="rrgSummary"></div>
      </div>
    </div>
    <div class="rrg-table-wrap">
      <table class="rrg-table" id="rrgTable">
        <thead>
          <tr>
            <th id="rrgColEntity">Сектор</th>
            <th>Код</th>
            <th>M</th>
            <th>W</th>
            <th>D</th>
            <th>Согласие</th>
            <th>Долгосрок</th>
            <th>Неделя</th>
          </tr>
        </thead>
        <tbody id="rrgTableBody"></tbody>
      </table>
    </div>
    <p class="rrg-meta" id="rrgMeta">LEAD / IMPROVE / WEAKEN / LAG — квадранты RRG. MERETR (девелопмент) — во вкладке SR MOEX. Источник: DATA.rrg.</p>
    </div>

    <div class="murphy-block" id="murphyBlock">
      <div class="murphy-head">
        <div>
          <h3 class="murphy-title"><span class="rrg-step">②</span> Мёрфи · кто обгоняет рынок</h3>
          <p class="murphy-sub" id="murphyModeLabel">ТАКТИКА (день)  ·  Перевес на 1–3 мес</p>
          <p class="rrg-readas">Что понимаем: «сектор/IMOEX растёт или падает» + лучшие бумаги внутри. БЫЧИЙ OUT = ratio↑ и цена↑.</p>
        </div>
        <div class="murphy-controls">
          <label for="murphyMode">Режим
            <select id="murphyMode">
              <option value="tactical" selected>ТАКТИКА (день)</option>
              <option value="long">ДОЛГОСРОК (неделя)</option>
            </select>
          </label>
        </div>
      </div>
      <div class="murphy-chart-wrap" id="murphyChart"></div>
      <div class="murphy-table-wrap">
        <table class="murphy-table" id="murphyTable">
          <thead>
            <tr>
              <th>#</th>
              <th id="murphyColEntity">Сектор</th>
              <th>Ratio</th>
              <th id="murphyThS">1М</th>
              <th id="murphyThM">3М</th>
              <th id="murphyThL">6М</th>
              <th>Квадрант</th>
              <th>Действие</th>
            </tr>
          </thead>
          <tbody id="murphyTableBody"></tbody>
        </table>
      </div>
      <div class="murphy-foot">
        <div class="murphy-foot-best" id="murphyBest">СИЛЬНЕЕ РЫНКА: —</div>
        <div class="murphy-foot-worst" id="murphyWorst">СЛАБЕЕ РЫНКА: —</div>
      </div>
      <div class="murphy-leaders" id="murphyLeaders" hidden></div>
      <p class="rrg-meta">Ratio = сектор/бенчмарк, нормировано к 100 на старте окна. Растёт → OUTPERFORM. Квадранты Мёрфи: Ratio↑+Цена↑ БЫЧИЙ OUT · Ratio↑+Цена↓ ЗАЩИТНЫЙ · Ratio↓+Цена↑ ОТСТАЁТ · Ratio↓+Цена↓ МЕДВ UNDER. Лучшие акции — top-3 vs индекс сектора.</p>
    </div>

    <div class="sctr-block" id="sctrBlock">
      <div class="murphy-head">
        <div>
          <h3 class="murphy-title"><span class="rrg-step">③</span> SCTR</h3>
          <p class="murphy-sub" id="sctrModeLabel">ТАКТИКА (день)  ·  Входы 1–3 мес</p>
          <p class="rrg-readas">SCTR — насколько сектор или бумага технически сильнее рынка. Клик по сектору — SCTR акций в подвале вместе с RRG и Мёрфи.</p>
        </div>
        <div class="murphy-controls">
          <label for="sctrMode">Режим
            <select id="sctrMode">
              <option value="tactical" selected>ТАКТИКА (день)</option>
              <option value="long">ДОЛГОСРОК (неделя)</option>
            </select>
          </label>
        </div>
      </div>
      <div class="murphy-chart-wrap" id="sctrChart"></div>
      <div class="murphy-table-wrap">
        <table class="murphy-table sctr-table" id="sctrTable">
          <thead>
            <tr>
              <th>#</th>
              <th id="sctrColEntity">Сектор</th>
              <th>SCTR</th>
              <th id="sctrThDelta">Δ нед</th>
              <th>Тренд</th>
              <th>Вердикт</th>
            </tr>
          </thead>
          <tbody id="sctrTableBody"></tbody>
        </table>
      </div>
      <div class="murphy-foot">
        <div class="murphy-foot-best" id="sctrMoneyIn">ВХОДЯТ ДЕНЬГИ: —</div>
        <div class="murphy-foot-worst" id="sctrMoneyOut">ВЫХОДЯТ ДЕНЬГИ: —</div>
      </div>
      <p class="rrg-meta">SCTR = 30% длинная EMA-дистанция + 15% длинный ROC + 15% средняя EMA + 15% средний ROC + 5% PPO + 5% RSI + 15% RS к бенчмарку. ЛИДЕР ≥80 · АУТСАЙДЕР &lt;20.</p>
    </div>
  </div>
</section>
<!-- RRG_TAB_END -->

<!-- RISK_LADDER_TAB_BEGIN -->
<section class="panel" id="tab-risk">
  <div class="rl-board">
    <div class="rl-head">
      <h2>Лестница рисков · MOEX 1-й эшелон</h2>
      <p class="hint">
        Ротация капитала по ступеням риска (не «цена выросла/упала»):
        SBER (якорь) → YDEX (ex-YNDX, платформа) → OZON (крупный risk-growth) → VKCO (розничная спекуляция / высокая бета).
        Недельные Close TQBR, SMA 40 недель.
      </p>
    </div>
    <div id="rlRoot"></div>
  </div>
</section>
<!-- RISK_LADDER_TAB_END -->

<!-- CREDIT_EQUITY_TAB_BEGIN -->
<section class="panel" id="tab-credit">
  <div class="ce-board">
    <div class="ce-head">
      <h2>Кредит vs акции · наш стек для рынка РФ</h2>
      <p class="hint">
        Три панели с общим смыслом образца SPY + junk OAS + BBB OAS, но на индексах МОЕХ:
        IMOEX + SMA200 сверху; прокси спредов ВДО и корп. IG снизу (RGBITR / RUCB*).
        Вердикт и пояснения — сразу на вкладке.
      </p>
    </div>
    <div id="ceRoot"></div>
  </div>
</section>
<!-- CREDIT_EQUITY_TAB_END -->

<!-- INDICES_STOCKS_TAB_BEGIN -->
<section class="panel" id="tab-indices">
  <div class="is-board">
    <div class="is-head">
      <h2>Индексы и акции · скан + ширина и настроение</h2>
      <button type="button" class="fs-btn" id="btnSignalBoardJump" title="Прокрутить к экрану СВЕТОФОР">СВЕТОФОР · сигналы</button>
      <p class="hint">
        Сетка 3×3: Close + MA50/MA200 + ROC(37) + P/S. Focus — Dist from SMA(200).
        Внизу — BPI (бычий % по секторам, P&amp;F). Галерея акций по эшелонам + Au/Ag.
        Карточка бумаги: график, сводка, техника, SCTR и фундамент.
        Оценка рынка — цена IMOEX против собственных квантилей P/E.
        Стратегия Мартина Принга — KST, Money Flow и Diffusion.
        Принг и KST по акции — несколько индикаторов и скользящие.
        Ширина, BPI и настроение IMOEX — вкладка 13 «Ширина и настроение».
        Прямая ссылка: <code>#sentiment-position</code>.
      </p>
    </div>
    <div id="isRoot"></div>
    <div id="signalBoard" aria-label="СВЕТОФОР · сигналы по вселенной терминала"></div>
  </div>
</section>
<!-- INDICES_STOCKS_TAB_END -->

<!-- SENTIMENT_TAB_BEGIN -->
<section class="panel" id="tab-sentiment">
  <div class="is-board">
    <div class="is-head">
      <h2>Ширина и настроение · IMOEX</h2>
      <p class="hint">
        Срез собирается при ежедневной пересборке: свечи MOEX дают BPI и линию A/D,
        табло FORTS — AAII-РФ и NAAIM-РФ, индекс RVI — страх, опционы MIX — PCR(10).
        Сверху цена, ниже индикаторы. Журнал: «Метка» или «Заметка» на графике, затем кнопка «Журнал».
      </p>
    </div>
    <div id="tabSentimentHome">
      <section id="isSentimentHub" class="sentiment-hub">
        <div class="sentiment-hub-head">
          <h3 class="is-section-title">Настроение · Swenlin (BPI, позиционирование, RVI, PCR)</h3>
          <p class="hint sentiment-hub-lead">Сверху IMOEX, ниже выбранная панель или весь стек сразу. Перекрестие синхронно по дате на всех графиках. «Метка» и «Заметка» на графике, затем «Журнал».</p>
          <button type="button" class="ga-open-inline" data-ga-open="1">Открыть журнал</button>
          <div class="sentiment-hub-tabs" role="tablist">
            <button type="button" class="sentiment-hub-tab active" data-sh-panel="breadth" role="tab" aria-selected="true">BPI · ширина</button>
            <button type="button" class="sentiment-hub-tab" data-sh-panel="position" role="tab" aria-selected="false">Позиционирование</button>
            <button type="button" class="sentiment-hub-tab" data-sh-panel="fear" role="tab" aria-selected="false">Страх · RVI</button>
            <button type="button" class="sentiment-hub-tab" data-sh-panel="pcr" role="tab" aria-selected="false">Опционы MIX · PCR</button>
          </div>
        </div>
        <div class="sentiment-hub-panel" data-sh-panel="breadth" id="isSentimentPanelBreadth">
          <div id="isSentimentBreadthReadout" class="sh-dp-readout-host"></div>
          <div id="isSentimentAdHost" class="sh-ad-host"></div>
          <div id="isBpiHost" class="is-bpi-host"></div>
        </div>
        <div class="sentiment-hub-panel" data-sh-panel="position" id="isSentimentPanelPosition" hidden>
          <div id="isSentimentPositionHost"></div>
        </div>
        <div class="sentiment-hub-panel" data-sh-panel="fear" id="isSentimentPanelFear" hidden>
          <div id="isSentimentFearHost"></div>
        </div>
        <div class="sentiment-hub-panel" data-sh-panel="pcr" id="isSentimentPanelPcr" hidden>
          <div id="isSentimentPcrHost"></div>
        </div>
      </section>
    </div>
  </div>
</section>
<!-- SENTIMENT_TAB_END -->

<section class="panel" id="tab-bonds">
  <div class="board ba-board">
    <div class="bfa-agent-mode" id="baAgentMode" role="group" aria-label="Режим агента по облигациям">
      <span class="ba-presets-label">Режим агента:</span>
      <button type="button" data-ba-agent="classic" class="active" aria-pressed="true">Классический</button>
      <button type="button" data-ba-agent="floaters_aaa" aria-pressed="false">Флоатеры · AAA/AA</button>
    </div>
    <div id="baClassicPanel">
    <div class="ba-head">
      <div>
        <h2>Агент по облигациям</h2>
        <p class="hint">Фильтры MOEX ISS + пресеты тенора; корп. — LISTLEVEL 1|2 и объём ≥ 3 млрд (без рейтинга из API). Клик по строке — график цены и доходности.</p>
      </div>
      <div class="ba-controls">
        <button type="button" id="baScanBtn">Сканировать облигации</button>
        <label class="ba-dur-label" for="baMaxDuration">
          Максимальная дюрация (лет)
          <input type="number" id="baMaxDuration" min="0.5" max="40" step="0.5" value="10" />
        </label>
        <label class="ba-dur-label" for="baYtmMin">
          YTM мин %
          <input type="number" id="baYtmMin" min="0" max="50" step="0.1" value="14" />
        </label>
        <label class="ba-dur-label" for="baYtmMax">
          YTM макс %
          <input type="number" id="baYtmMax" min="0" max="50" step="0.1" value="24" />
        </label>
        <div class="ba-mode" id="baUniverseMode" role="group" aria-label="Вселенная облигаций">
          <span class="ba-presets-label">Режим:</span>
          <button type="button" data-ba-mode="all">Все</button>
          <button type="button" data-ba-mode="ofz" class="active">Только ОФЗ</button>
          <button type="button" data-ba-mode="corp">Только корпораты</button>
        </div>
        <label class="ba-dur-label" for="baTaxMode">
          Налог
          <select id="baTaxMode">
            <option value="none" selected>Без налога</option>
            <option value="ndfl13">НДФЛ 13%</option>
            <option value="ndfl15">НДФЛ 15%</option>
            <option value="iis3">ИИС-3 (ЛДВ)</option>
          </select>
        </label>
        <label class="ba-debug-label" for="baHideNearOffer">
          <input type="checkbox" id="baHideNearOffer" />
          Скрыть оферты &lt; 6 мес
        </label>
        <label class="ba-debug-label" for="baDebugAll">
          <input type="checkbox" id="baDebugAll" />
          Показать все (без фильтров)
        </label>
        <span id="baScanStatus">Сканер не запускался</span>
      </div>
      <div class="ba-presets" id="baTenorPresets">
        <span class="ba-presets-label">Тенор (короткие → средние):</span>
        <button type="button" data-ba-tenor="short2">Короткие ≤2г</button>
        <button type="button" data-ba-tenor="short3">≤3г</button>
        <button type="button" data-ba-tenor="mid5">≤5г</button>
        <button type="button" data-ba-tenor="mid7">Средние ≤7г</button>
        <button type="button" data-ba-tenor="floater">Только флоатеры (ПК)</button>
        <button type="button" data-ba-tenor="strict" class="active">Строгий</button>
      </div>
    </div>
    <div class="ba-warning" id="baRatingWarning"></div>
    <div class="ba-double" id="baDoubleSignal" hidden></div>
    <p class="ba-empty" id="baBondEmpty" hidden></p>
    <details class="ba-scatter" id="baScatterBlock" open>
      <summary>Карта «КБД + облако облигаций» · дюрация × YTM</summary>
      <div class="ba-scatter-body">
        <div class="ba-scatter-legend" id="baScatterLegend">
          <span class="ba-dot ba-dot--ofz"></span> ОФЗ
          <span class="ba-dot ba-dot--aaa"></span> AAA/AA
          <span class="ba-dot ba-dot--a"></span> A
          <span class="ba-dot ba-dot--bbb"></span> BBB/прочие
          <span class="ba-scatter-line"></span> КБД
          <span class="ba-dot ba-dot--picked"></span> В отборе
        </div>
        <div class="ba-scatter-plot" id="baScatterPlot" aria-label="Scatter дюрация vs YTM"></div>
        <p class="hint ba-scatter-hint">Клик по точке — в предварительный отбор / корзину (повторный клик снимает). Линия — бескупонная КБД ОФЗ. Наведите для названия.</p>
      </div>
    </details>
    <div class="ba-select-bar" id="baSelectBar">
      <button type="button" id="baBasketOnly" class="ba-select-toggle" aria-pressed="false">Предварительный отбор (0)</button>
      <button type="button" id="baBasketClearSel">Очистить выбор</button>
      <span class="ba-select-hint hint">Сравнивайте накликанные выпуски между собой</span>
    </div>
    <p class="ba-floater-summary" id="baFloaterSummary" hidden></p>
    <div class="ba-floater-modes" id="baFloaterModes" role="group" aria-label="Фильтр флоатеров">
      <button type="button" data-ba-float-filter="all" class="active" aria-pressed="true">Все</button>
      <button type="button" data-ba-float-filter="floaters" aria-pressed="false">Только флоатеры</button>
      <button type="button" data-ba-float-filter="best_floaters" aria-pressed="false">🏆 Лучшие флоатеры</button>
    </div>
    <div class="ba-table-wrap">
      <table class="ba-table" id="baBondTable">
        <thead>
          <tr>
            <th class="ba-check-col" title="В корзину"><span class="sr-only">Корзина</span></th>
            <th>SECID</th>
            <th>SHORTNAME</th>
            <th>Грейд</th>
            <th>Тип</th>
            <th class="num">YTM</th>
            <th class="num">Чистая YTM</th>
            <th class="num">DURATION</th>
            <th class="num">ZSPREADBP</th>
            <th class="num">YSPREAD</th>
            <th class="num">VALTODAY, млрд</th>
            <th class="num">Ср. оборот 20д (млрд)</th>
            <th class="num">Уровень</th>
            <th class="num">Объём в обращении (млрд)</th>
            <th>Примечание</th>
          </tr>
        </thead>
        <tbody id="baBondBody"></tbody>
      </table>
    </div>
    <div class="ba-basket" id="baBasket" hidden>
      <div class="ba-basket-head">
        <strong>Моя корзина · купонная зарплата</strong>
        <span id="baBasketMeta">—</span>
        <button type="button" id="baBasketClear">Очистить</button>
      </div>
      <div class="ba-basket-stats" id="baBasketStats"></div>
      <div class="ba-basket-bars" id="baBasketBars" aria-label="Купоны по месяцам"></div>
      <p class="hint">Условно по 100 000 ₽ на каждую отмеченную бумагу. Гистограмма — ожидаемые купонные выплаты на 12 мес.</p>
    </div>
    <div class="ba-chart" id="baChart" hidden>
      <div class="ba-chart-head">
        <div>
          <h3 id="baChartTitle">График</h3>
          <p class="ba-chart-params" id="baChartParams"></p>
          <p class="ba-chart-note" id="baChartNote"></p>
          <div class="ba-scenario" id="baScenario">
            <label class="ba-scenario-label" for="baCbdShift">
              Сдвиг КБД через 1 год
              <input type="range" id="baCbdShift" min="-4" max="2" step="0.5" value="0" />
              <span id="baCbdShiftVal">0.0%</span>
            </label>
            <div class="ba-scenario-tr" id="baScenarioTr">TR 12м: —</div>
          </div>
        </div>
        <div class="ba-chart-ranges" id="baChartRanges">
          <button type="button" class="png-btn" data-png="baChart" data-png-name="bond-chart">📷 PNG</button>
          <button type="button" data-ba-range="6m">6м</button>
          <button type="button" data-ba-range="1y" class="active">1г</button>
          <button type="button" data-ba-range="3y">3г</button>
        </div>
      </div>
      <div id="baPrice"></div>
      <p class="ba-chart-scale">Верх: цена, % номинала. Низ: YTM на закрытии; пунктир — КБД ОФЗ на дюрацию бумаги. G/Y-спред — число среза.</p>
      <div id="baYield"></div>
      <p class="ba-chart-status" id="baChartStatus"></p>
    </div>
    <div class="ba-calc-suite" id="baCalcSuite" aria-label="Калькуляторы облигаций"></div>
    <div id="fcBondHost"></div>
    <div id="baScenarioHost" aria-label="Сценарии ОФЗ на 1 год"></div>
    <p class="ba-meta">Ликвидность: средний VALUE за торговые дни с оборотом &gt; 0 (ISS history, кеш 24ч). Корп.: LISTLEVEL 1|2 + объём ≥ 3 млрд ₽. Пресет «Только флоатеры» отключает жёсткую полосу YTM. Рейтинг — белый список (не ACRA API). Чистая YTM — налог на купон (+дисконт к номиналу, кроме ИИС-3/ЛДВ). TR 12м = YTM + (−ModDur×ΔКБД); при НДФЛ база — чистая YTM.</p>
    </div>
    <div id="baFloatersAaaPanel" class="bfa-panel" hidden>
      <div class="bfa-head">
        <div>
          <h2>Флоатеры · AAA / AA</h2>
          <p class="hint">Корпоративные плавающие купоны с рейтингом из <span class="mono">data/bonds/ratings.csv</span>. Спред к ключевой и RUONIA из <span class="mono">DATA.bondRates</span>.</p>
        </div>
        <div class="bfa-controls">
          <button type="button" id="bfaScanBtn">Сканировать флоатеры</button>
          <span id="bfaScanStatus">Сканер не запускался</span>
        </div>
      </div>
      <div class="bfa-filters">
        <label><input type="checkbox" id="bfaHideWide" /> Скрыть широкий спред (&gt; 350 б.п. к ключевой)</label>
      </div>
      <div class="bfa-verdict" id="bfaVerdict"><strong>—</strong><span>Запустите скан.</span></div>
      <div class="bfa-table-wrap">
        <table class="bfa-table" id="bfaTable">
          <thead>
            <tr>
              <th>SECID</th>
              <th>Название</th>
              <th>Эмитент</th>
              <th>ACRA / Эксперт</th>
              <th class="num">YTM</th>
              <th class="num">Спред к ОФЗ-ПК</th>
              <th class="num">Спред к ключ.</th>
              <th class="num">Дата оферты</th>
              <th class="num">Скоринг (0–100)</th>
              <th class="num">Дюрация, лет</th>
              <th class="num">Оборот 20д, млрд</th>
              <th>Прогноз</th>
              <th>Примечание</th>
            </tr>
          </thead>
          <tbody id="bfaBody"></tbody>
        </table>
      </div>
      <div id="baFloaterScenario" aria-label="Сценарий ставки для флоатеров"></div>
      <p class="bfa-disclaimer">Рейтинги и прогнозы — локальный справочник, не официальная отчётность АКРА / Эксперт РА. MOEX ISS best-effort. Не является индивидуальной инвестиционной рекомендацией (ИИР).</p>
    </div>
  </div>
</section>

<section class="panel" id="tab-masters">
  <div class="board">
    <div id="mastersHost" aria-label="Эталоны и Мастера: Экономисты и Трейдеры"></div>
  </div>
</section>

<section class="panel" id="tab-fundamentals">
  <div class="board">
    <p class="hint">Фундаментальный модуль загружается вместе со сборкой дашборда…</p>
  </div>
</section>

<section class="panel" id="tab-chartlab">
  <div class="board">
    <div id="chartLabWorkspace" class="chart-workspace chart-draw-host chart-lab-workspace" data-chart-draw="chartLabMain" data-chart-engine="lwc" data-draw-plot-l="0" data-draw-plot-r="1" data-draw-value-d="2">
      <div class="chart-toolbar chart-lab-toolbar">
        <div class="chart-head">
          <div>
            <h2>Конструктор графиков · <span id="chartLabTickerLabel">—</span></h2>
            <p class="hint">Свечи, соотношения и каталог рядов. Не является индивидуальной инвестиционной рекомендацией (ИИР).</p>
          </div>
          <div class="head-actions">
            <div class="interact-toggle chart-draw-toolbar" id="chartLabInteractToggle" title="Инструменты рисования">
              <button type="button" data-interact="cursor" class="active">🖱 Курсор</button>
              <button type="button" data-interact="trend">／ Тренд</button>
              <button type="button" data-interact="channel">☰ Канал</button>
              <button type="button" data-interact="level">― Уровень</button>
              <button type="button" id="btnLabStructureOverlay" title="ZigZag HH/HL и пивоты">◇ Структура</button>
              <button type="button" data-interact="fibret" title="Коррекция Фибоначчи">Φ Корр.</button>
              <button type="button" data-interact="move" title="Сдвинуть линии">✥ Двигать</button>
            </div>
            <button type="button" id="btnChartLabDrawUndo" class="fs-btn" title="Удалить последний нарисованный объект">↩ Назад</button>
            <button type="button" id="btnChartLabClearDraw" class="fs-btn" title="Стереть всю разметку рисования">✕ Линии</button>
            <button type="button" class="png-btn" data-png="chartLabWorkspace" data-png-name="chart-lab">📷 PNG</button>
          </div>
        </div>
      </div>
      <div class="chart-lab-bar" id="chartLabBar">
        <span class="mode-label">Инструмент</span>
        <input type="search" class="ticker-search ticker-combo" id="chartLabTickerCombo" list="chartLabTickerDatalist" placeholder="Поиск тикера · эшелон…" aria-label="Тикер с эшелоном" />
        <datalist id="chartLabTickerDatalist"></datalist>
        <input type="text" id="chartLabInstrument" placeholder="Тикер или формула · SBER / IMOEX" aria-label="Инструмент или соотношение" />
        <button type="button" id="btnChartLabApplyInstrument" class="fs-btn">Построить</button>
        <button type="button" id="btnChartLabAdd" class="fs-btn" title="Добавить выбранный ряд из каталога">+ Добавить</button>
        <button type="button" id="btnChartLabTemplates" class="fs-btn" title="Применить шаблон индикаторов">Шаблоны</button>
        <button type="button" id="btnChartLabSaveChart" class="fs-btn" title="Сохранить график">Сохранить график</button>
        <button type="button" id="btnChartLabSaveStyle" class="fs-btn" title="Сохранить набор индикаторов">Стиль индикаторов</button>
        <button type="button" id="btnChartLabChartsList" class="fs-btn" title="Открыть сохранённый график">Мои графики</button>
      </div>
      <div id="chartLabPanel">
        <div class="chart-lab-filters">
          <button type="button" class="active" data-chart-lab-filter="all">Все</button>
          <button type="button" data-chart-lab-filter="sentiment">Настроение и ширина</button>
          <button type="button" data-chart-lab-filter="macro">Макро и ставки</button>
          <button type="button" data-chart-lab-filter="commodity">Сырьё и валюта</button>
          <button type="button" data-chart-lab-filter="technical">Технические</button>
        </div>
        <input type="search" class="chart-lab-search" id="chartLabSearch" placeholder="Поиск ряда в каталоге…" />
        <div class="chart-lab-catalog" id="chartLabCatalog" data-filter="all"></div>
        <div class="chart-lab-place">
          <span>Размещение:</span>
          <label><input type="radio" name="chartLabPlace" value="overlay" checked /> Наложить (Overlay)</label>
          <label><input type="radio" name="chartLabPlace" value="panel" /> Подвал (Sub-panel)</label>
        </div>
        <div class="chart-lab-io">
          <button type="button" id="btnChartLabExport">Экспорт в JSON</button>
          <button type="button" id="btnChartLabImport">Импорт из JSON</button>
        </div>
      </div>
      <div id="chartLabLayers" class="chart-lab-layers" aria-label="Активные слои графика"></div>
      <div class="wrap chart-pane chart-draw-stage chart-lab-stage">
        <div class="chart" id="chartLabPrice"></div>
        <canvas id="chartLabDrawOverlay" class="draw-overlay chart-draw-canvas" aria-hidden="true"></canvas>
      </div>
      <div id="chartLabPanels"></div>
    </div>
  </div>
</section>

<section class="panel" id="tab-calc">
  <div class="board">
    <h2>15. Калькуляторы</h2>
    <h3 class="calc-section-k">Акции</h3>
    <p class="hint">Доходность продажи, дивиденды и ИИС-3. Это учебный счёт, не индивидуальная рекомендация (не ИИР).</p>
    <div class="st-calc-suite" id="stCalcSuite" aria-label="Калькуляторы по акциям"></div>
    <p class="fc-legacy-title">Дополнительно: усреднение, перекладка, цель по капиталу</p>
    <div class="fc-switch" id="fcTools">
      <button type="button" data-fc-tool="average" class="active">Усреднение и выход в ноль</button>
      <button type="button" data-fc-tool="switch">Перекладка</button>
      <button type="button" data-fc-tool="tax">Налоги и ИИС-3</button>
      <button type="button" data-fc-tool="goal">Пассивный доход</button>
    </div>
    <div id="fcToolBody"></div>
    <div class="bsc-suite" id="bscSuite" aria-label="Конструктор облигационных стратегий"></div>
  </div>
</section>

<footer id="foot">
  <div class="site-disclaimer" id="siteDisclaimer">
    <div class="site-disclaimer-k">Важное уведомление</div>
    <p>Информация, графики и расчёты носят исключительно справочно-образовательный характер и не являются индивидуальной инвестиционной рекомендацией (ИИР) в смысле ст. 6.1-1 Федерального закона от 22.04.1996 № 39-ФЗ «О рынке ценных бумаг». Все инвестиционные решения принимаются пользователем самостоятельно на свой риск.</p>
  </div>
</footer>

<div id="mrDock" aria-live="polite">
  <div id="mrDockPanel">
    <div class="mr-dock-h">
      <strong>Макро-Радар · LEI</strong>
      <div class="mr-dock-actions">
        <button type="button" id="mrDockOpenTab">Вкладка</button>
        <button type="button" id="mrDockClose">✕</button>
      </div>
    </div>
    <div id="mrDockSpark"></div>
    <div id="mrDockMeta">LEI —</div>
    <div id="mrDockStats"></div>
    <div id="mrDockWarn"></div>
  </div>
  <button type="button" id="mrDockFab" title="Открыть сводку LEI / ставка / КБД">Макро-Радар</button>
</div>

__SITE_META_SCRIPT__
<script>
const DATA = Object.assign({
  kpi: {},
  candles: { tickers: [], bars: {}, events: [] },
  loops: [],
  curve: { date: null, points: [] },
  macroRadar: null,
  bonds: [],
  bondRatings: [],
  bondRates: {},
  bondFloatersMeta: null,
  bondFloatersAaaSnapshot: [],
  breadthPack: null,
  ps_screener: [],
  ps_history: [],
  ps_floor: { papers: [] },
  stock_div: { items: {}, stats: {} },
  stock_fund: { items: {}, grades: {} },
  fundamentals: { items: {}, ranked: [], config: {} },
  fractions: [],
  sectors: [],
  stovall: null,
  sr_moex: null,
  rrg: null,
  riskLadder: null,
  creditEquity: null,
  indicesStocks: null,
  zweigRf: null,
  bullishPercent: null,
  seasonality: null,
  fortsBasis: null,
  futoiSentiment: null,
  retailFlows: null,
  yardeniMacro: null,
  macroPulse: null,
  financialVelocity: null,
  assetRace: null,
  economyRf: null,
  almanac_diff: { file: "", rows: [] },
  almanac_compare: { file: "", rows: [] },
  almanac_issue: null,
  disclaimer: "",
  built_at: "",
  built_at_label: "",
  seriesCatalog: null,
}, __DATA__ || {});
window.DATA = DATA;
window.addEventListener("error", (event) => {
  console.error("[dashboard:window.error]", event.message, event.filename, event.lineno, event.colno, event.error);
});
window.addEventListener("unhandledrejection", (event) => {
  console.error("[dashboard:unhandledrejection]", event.reason);
});
const themeBtn = document.getElementById("themeToggle");
const root = document.documentElement;

function themeLabel() {
  const theme = root.getAttribute("data-theme");
  if (theme === "archive") return "Архив 1954";
  if (theme === "dark") return "Тёмный терминал";
  return "Миллиметровка";
}
if (themeBtn) themeBtn.textContent = themeLabel();
if (themeBtn) themeBtn.addEventListener("click", () => {
  const cur = root.getAttribute("data-theme");
  const next = cur === "gann" ? "archive" : cur === "archive" ? "dark" : "gann";
  root.setAttribute("data-theme", next);
  themeBtn.textContent = themeLabel();
  safeRun("applyChartTheme", applyChartTheme);
  if (currentTicker) safeRun("showTicker:theme", () => showTicker(currentTicker));
  safeRun("drawCurve:theme", drawCurve);
  safeRun("drawPs:theme", drawPs);
});

function clsPct(v) {
  if (v == null || Number.isNaN(v)) return "flat";
  if (v > 0) return "up";
  if (v < 0) return "down";
  return "flat";
}
function fmt(v, d=2) {
  if (v == null || Number.isNaN(v)) return "нет";
  return Number(v).toFixed(d);
}
function fmtPct(v, d=2) {
  if (v == null || Number.isNaN(v)) return "нет";
  const sign = v > 0 ? "+" : "";
  return sign + Number(v).toFixed(d) + "%";
}
function esc(s) {
  return String(s ?? "").replace(/[&<>"']/g, (c) => ({"&":"&amp;","<":"&lt;",">":"&gt;","\"":"&quot;","'":"&#39;"}[c]));
}

function safeRun(label, fn) {
  try { return fn(); }
  catch (err) {
    console.error("[dashboard]", label, err);
    return null;
  }
}
function kpiField(block, key) {
  const src = (block && typeof block === "object") ? block : {};
  const row = (src[key] && typeof src[key] === "object") ? src[key] : {};
  return row;
}
function renderKpi() {
  const k = (DATA && DATA.kpi && typeof DATA.kpi === "object") ? DATA.kpi : {};
  const imoex = kpiField(k, "imoex");
  const rgbitr = kpiField(k, "rgbitr");
  const ofz10 = kpiField(k, "ofz10");
  const ps = kpiField(k, "ps");
  const rvi = kpiField(k, "rvi");
  const cnyrub = kpiField(k, "cnyrub");
  const cards = [
    ["imoex", "IMOEX", fmt(imoex.value, 2), `${fmtPct(imoex.day_pct)} · ${imoex.date || "нет"}`, clsPct(imoex.day_pct)],
    ["rgbitr", "RGBITR", fmt(rgbitr.value, 2), `${fmtPct(rgbitr.day_pct)} · ${rgbitr.date || "нет"}`, clsPct(rgbitr.day_pct)],
    ["ofz", "КБД 10Y", fmt(ofz10.value, 2) + "%", `спред 10−2: ${fmt(ofz10.spread_10_2, 2)} п.п. · ${ofz10.date || "нет"}`, "flat"],
    ["ps", "P/S IMOEX", fmt(ps.value, 5), `коридор ${fmt(ps.min, 5)}–${fmt(ps.max, 5)} · ${ps.date || "нет"}`, "flat"],
    ["rvi", "RVI", fmt(rvi.value, 2), `страх · ${fmtPct(rvi.day_pct)} · ${rvi.date || rvi.as_of || "нет"}`, clsPct(rvi.day_pct)],
    ["cny", "CNY/RUB", fmt(cnyrub.value, 4), `${fmtPct(cnyrub.day_pct)} · ${cnyrub.date || cnyrub.as_of || "нет"}`, clsPct(cnyrub.day_pct)],
  ];
  const host = document.getElementById("kpi");
  if (!host) return;
  host.innerHTML = cards.map(([id, label, value, sub, tone]) => (
    `<button type="button" class="card" data-kpi="${id}"><div class="label">${esc(label)}</div><div class="value ${tone}">${esc(value)}</div><div class="sub">${esc(sub)}</div></button>`
  )).join("") + `<article class="card static"><div class="label">Обновлено</div><div class="value flat">${esc(k.updated_at || (DATA && DATA.built_at_label) || "нет")}</div><div class="sub">локальная сборка</div></article>`;
  if (!host.dataset.bound) {
    host.dataset.bound = "1";
    host.addEventListener("click", (event) => {
      const card = event.target.closest("button[data-kpi]");
      if (!card) return;
      openKpi(card.getAttribute("data-kpi"));
    });
  }
}
function openTabByName(name) {
  const btn = document.querySelector(`button[data-tab="${name}"]`);
  if (btn) btn.click();
}
const TAB_HASH_CANON = {
  "chart-lab": "chartlab",
  chartlab: "chartlab",
  fundamentals: "fundamentals",
  bonds: "bonds",
  sentiment: "sentiment",
  indices: "indices",
  candles: "candles",
  macro: "macro",
  calc: "calc",
  masters: "masters",
  ofz: "ofz",
  ps: "ps",
  fractions: "fractions",
  almanac: "almanac",
  larry: "larry",
  rrg: "rrg",
  risk: "risk",
  credit: "credit",
};
function canonicalTabFromHash() {
  const raw = String(location.hash || "").replace(/^#/, "").trim().toLowerCase();
  if (!raw || raw.indexOf("ps") === 0) return "";
  if (TAB_HASH_CANON[raw]) return TAB_HASH_CANON[raw];
  return document.querySelector('button[data-tab="' + raw + '"]') ? raw : "";
}
function hashSlugForTab(tabId) {
  if (tabId === "chartlab") return "chart-lab";
  return tabId;
}
function applyTabFromHash() {
  const tab = canonicalTabFromHash();
  if (tab) openTabByName(tab);
  if (tab === "fundamentals" && window.FundamentalsTab && typeof FundamentalsTab.mount === "function") {
    requestAnimationFrame(() => safeRun("FundamentalsTab:hash", () => FundamentalsTab.mount()));
  }
  if (tab === "chartlab" && window.ChartLab && typeof ChartLab.onTabShow === "function") {
    requestAnimationFrame(() => safeRun("ChartLab:hash", () => ChartLab.onTabShow()));
  }
}
window.applyTabFromHash = applyTabFromHash;
window.addEventListener("hashchange", () => {
  if (location.hash.indexOf("#ps") === 0) return;
  applyTabFromHash();
});
function bootstrapTabFromHash() {
  if (location.hash.indexOf("#ps") === 0) return;
  applyTabFromHash();
}
window.addEventListener("load", () => safeRun("bootstrapTabFromHash", bootstrapTabFromHash));
function normalizeOpenTicker(raw) {
  const text = String(raw || "").trim().toUpperCase();
  if (!text) return "";
  return text.split(/[\s,/;|→+\-–—]+/).map((p) => p.trim()).filter(Boolean)[0] || "";
}
function groupForTicker(ticker) {
  const groups = (candleData && candleData.groups) || {};
  for (const [key, cfg] of Object.entries(groups)) {
    if ((cfg.tickers || []).includes(ticker)) return key;
  }
  return activeTickerGroup || candleData.default_group || "equities";
}
function openCandlesTicker(ticker, group) {
  const t = normalizeOpenTicker(ticker);
  if (!t) return false;
  activeTickerGroup = group || groupForTicker(t);
  tickerSearchQuery = "";
  if (typeof renderTickerPicker === "function") renderTickerPicker();
  openTabByName("candles");
  if (typeof showTicker === "function") showTicker(t);
  const el = document.getElementById("chartWorkspace") || document.getElementById("price");
  if (el) el.scrollIntoView({ behavior: "smooth", block: "start" });
  return true;
}
window.openCandlesTicker = openCandlesTicker;

const LEADER_TICKER_ALIASES = { TCSG: "T", X5: "FIVE", SNGS: "SURG", YNDX: "YDEX" };
let stockRadarFocusTicker = "";
function canonLeaderTicker(raw) {
  const t = normalizeOpenTicker(raw);
  return LEADER_TICKER_ALIASES[t] || t;
}
function openPsRadarTicker(ticker) {
  const t = canonLeaderTicker(ticker);
  if (!t) return false;
  stockRadarFocusTicker = t;
  stockRadarMode = "all";
  openTabByName("ps");
  if (typeof renderPsTable === "function") renderPsTable();
  if (window.Seasonality && typeof Seasonality.mountPsHost === "function") {
    Seasonality.mountPsHost(t);
  }
  const board = document.getElementById("stockRadarBoard") || document.getElementById("psTable");
  if (board) board.scrollIntoView({ behavior: "smooth", block: "start" });
  // Если бумаги нет в скринере — откроем свечи.
  const inScreener = (DATA.ps_screener || []).some((row) => {
    const raw = row.tickers || row.ticker || "";
    return normalizeOpenTicker(raw) === t || String(row.ticker || "").toUpperCase() === t;
  });
  if (!inScreener) openCandlesTicker(t, "equities");
  return true;
}
window.openPsRadarTicker = openPsRadarTicker;
function wireHelpButtons() {
  if (document.documentElement.dataset.helpWired === "1") return;
  document.documentElement.dataset.helpWired = "1";
  const closeAll = (exceptId) => {
    document.querySelectorAll(".help-panel").forEach((panel) => {
      if (exceptId && panel.id === exceptId) return;
      panel.setAttribute("hidden", "");
    });
    document.querySelectorAll("button.help-q[data-help]").forEach((btn) => {
      if (exceptId && btn.getAttribute("data-help") === exceptId) return;
      btn.setAttribute("aria-expanded", "false");
    });
  };
  document.addEventListener("click", (event) => {
    const btn = event.target.closest("button.help-q[data-help]");
    if (btn) {
      const id = btn.getAttribute("data-help");
      const panel = id ? document.getElementById(id) : null;
      if (!panel) return;
      const willOpen = panel.hasAttribute("hidden");
      closeAll(willOpen ? id : null);
      if (willOpen) {
        panel.removeAttribute("hidden");
        btn.setAttribute("aria-expanded", "true");
      } else {
        panel.setAttribute("hidden", "");
        btn.setAttribute("aria-expanded", "false");
      }
      event.preventDefault();
      event.stopPropagation();
      return;
    }
    if (event.target.closest(".help-panel")) return;
    closeAll(null);
  });
}
wireHelpButtons();
function openKpi(id) {
  document.querySelectorAll("#kpi button[data-kpi]").forEach((el) => {
    el.classList.toggle("active", el.getAttribute("data-kpi") === id);
  });
  if (id === "ofz") {
    openTabByName("ofz");
    const el = document.getElementById("curveChart");
    if (el) el.scrollIntoView({ behavior: "smooth", block: "center" });
    return;
  }
  if (id === "ps") {
    openTabByName("ps");
    const el = document.getElementById("psChart");
    if (el) el.scrollIntoView({ behavior: "smooth", block: "center" });
    return;
  }
  const spec = {
    imoex: ["IMOEX", "indices"],
    rgbitr: ["RGBITR", "indices"],
    rvi: ["RVI", "indices"],
    cny: ["CNYRUBF", "fx"],
  }[id];
  if (!spec) return;
  openCandlesTicker(spec[0], spec[1]);
}
// Ранний рендер KPI: даже если дальше упадёт LWC/индикаторы, шапка не останется пустой.
safeRun("renderKpi:early", renderKpi);

document.getElementById("tabs").addEventListener("click", (event) => {
  const btn = event.target.closest("button[data-tab]");
  if (!btn) return;
  const id = btn.getAttribute("data-tab");
  document.querySelectorAll(".tabs button").forEach((el) => el.classList.toggle("active", el === btn));
  document.querySelectorAll(".panel").forEach((el) => el.classList.toggle("active", el.id === "tab-" + id));
  if (id === "ofz") safeRun("drawCurve:tab", drawCurve);
  if (id === "ps") {
    safeRun("drawPs:tab", drawPs);
    requestAnimationFrame(() => safeRun("drawPsScreen:tab", drawPsScreen));
  }
  if (id === "candles") {
    requestAnimationFrame(() => {
      requestAnimationFrame(() => {
        safeRun("renderTickerPicker:candles-tab", () => {
          if (typeof renderTickerPicker === "function") renderTickerPicker();
        });
        safeRun("showTicker:candles-tab", () => {
          const bars = (ticker) => !!(candleData.bars && candleData.bars[ticker] && candleData.bars[ticker].length);
          if (!currentTicker || !bars(currentTicker)) {
            currentTicker = bars("SBER") ? "SBER" : (bars("IMOEX") ? "IMOEX" : (candleData.tickers || []).find(bars) || currentTicker);
          }
          if (currentTicker) showTicker(currentTicker);
        });
      });
    });
  }
  if (id === "larry" && window.LarryWilliams) {
    requestAnimationFrame(() => {
      LarryWilliams.ensureCharts();
      LarryWilliams.renderTicker(LarryWilliams.currentTicker || currentTicker || "SBER");
      const scanned = Object.keys(LarryWilliams.scanResults || {}).length;
      if (!scanned && !LarryWilliams.scanning && typeof LarryWilliams.scanAllTickers === "function") {
        LarryWilliams.scanAllTickers();
      }
    });
  }
  if (id === "bonds") {
    if (window.BondFloatersAaa && typeof BondFloatersAaa.init === "function") BondFloatersAaa.init();
    if (window.BondAgent) {
      if (window.BondAgent.baFloatersAaaMode) {
        if (window.BondFloatersAaa && typeof BondFloatersAaa.scanFloatersAaa === "function") {
          BondFloatersAaa.scanFloatersAaa().catch(() => {});
        }
      } else if (typeof BondAgent.startDefaultScan === "function") BondAgent.startDefaultScan();
      else BondAgent.init();
    }
  }
  if (id === "rrg" && window.RrgAgent) {
    requestAnimationFrame(() => {
      RrgAgent.ensureRendered();
    });
  }
  if (id === "macro") {
    requestAnimationFrame(() => {
      if (window.MacroHome) MacroHome.refresh({ force: false });
      if (window.MacroRadar) MacroRadar.renderAll({ refresh: false });
    });
  }
  if (id === "ps") safeRun("renderPsTable:tab", renderPsTable);
  if (id === "fractions") safeRun("renderFractions:tab", renderFractions);
  if (id === "almanac") safeRun("renderDiff:tab", renderDiff);
  if (id === "indices") {
    requestAnimationFrame(() => {
      if (window.IndicesStocks && IndicesStocks.mount) IndicesStocks.mount();
      safeRun("SignalBoard:render", () => { if (window.SignalBoard && SignalBoard.render) SignalBoard.render(); });
    });
  }
  if (id === "sentiment") {
    requestAnimationFrame(() => {
      if (typeof parkSentimentHub === "function") parkSentimentHub("home");
      if (window.SentimentHub && SentimentHub.mount) SentimentHub.mount();
      if (window.BullishPercent && BullishPercent.mount) BullishPercent.mount();
      setTimeout(() => {
        const adHost = document.getElementById("isSentimentAdHost");
        try {
          if (adHost && window.SignalBoard && SignalBoard.mountBreadthCharts) SignalBoard.mountBreadthCharts(adHost);
        } catch (e) {}
      }, 200);
    });
  }
  if (id === "chartlab" && window.ChartLab && typeof ChartLab.onTabShow === "function") {
    requestAnimationFrame(() => {
      requestAnimationFrame(() => safeRun("ChartLab:onTab", () => ChartLab.onTabShow()));
    });
  }
  if (id === "fundamentals" && window.FundamentalsTab && typeof FundamentalsTab.mount === "function") {
    requestAnimationFrame(() => safeRun("FundamentalsTab:mount", () => FundamentalsTab.mount()));
  }
  try {
    const slug = hashSlugForTab(id);
    if (slug && location.hash !== "#" + slug) history.replaceState(null, "", "#" + slug);
  } catch (_hashErr) { /* ignore */ }
});

function parkSentimentHub(where) {
  const hub = document.getElementById("isSentimentHub");
  const home = document.getElementById("tabSentimentHome");
  const dock = document.getElementById("candlesSentimentDock");
  if (!hub || !home || !dock) return;
  if (where === "candles") {
    dock.hidden = false;
    if (hub.parentElement !== dock) dock.appendChild(hub);
    if (window.SentimentHub && SentimentHub.mount) SentimentHub.mount();
    if (window.BullishPercent && BullishPercent.mount) BullishPercent.mount();
    const price = document.getElementById("price");
    if (price) price.scrollIntoView({ behavior: "smooth", block: "start" });
  } else {
    dock.hidden = true;
    if (hub.parentElement !== home) home.appendChild(hub);
  }
}

document.getElementById("candleTfToggle") && document.getElementById("candleTfToggle").addEventListener("click", (event) => {
  const btn = event.target.closest("button[data-tf]");
  if (!btn) return;
  candleTf = btn.getAttribute("data-tf") === "W1" ? "W1" : "D1";
  syncCandleTfButtons();
  const hint = document.getElementById("candleTfHint");
  if (hint) {
    hint.textContent = candleTf === "W1"
      ? "Недельные свечи: дневные бары собраны в недели (~52 недели за год). Стратегии пересчитаны по недельному ряду."
      : "Полные дневные свечи (~1 год, ISS). Флажки, новостной индикатор и лента — из ручного radar_events.csv.";
  }
  if (currentTicker) showTicker(currentTicker);
});

function downloadDataUrl(url, name) {
  const a = document.createElement("a");
  a.href = url;
  a.download = name;
  document.body.appendChild(a);
  a.click();
  a.remove();
}

function saveHostPng(hostId, filename) {
  const host = document.getElementById(hostId);
  if (!host) return;
  try { paintHillBand(); } catch (e) {}
  const canvases = Array.from(host.querySelectorAll("canvas")).filter((c) => c.width > 0 && c.height > 0 && c.offsetParent !== null);
  if (canvases.length) {
    const rect = host.getBoundingClientRect();
    const scale = window.devicePixelRatio || 1;
    const out = document.createElement("canvas");
    out.width = Math.max(1, Math.round(rect.width * scale));
    out.height = Math.max(1, Math.round(rect.height * scale));
    const ctx = out.getContext("2d");
    ctx.fillStyle = "#FCF8E3";
    ctx.fillRect(0, 0, out.width, out.height);
    canvases.forEach((canvas) => {
      const box = canvas.getBoundingClientRect();
      ctx.drawImage(
        canvas,
        Math.round((box.left - rect.left) * scale),
        Math.round((box.top - rect.top) * scale),
        Math.round(box.width * scale),
        Math.round(box.height * scale)
      );
    });
    downloadDataUrl(out.toDataURL("image/png"), filename + ".png");
    return;
  }
  const svg = host.tagName && host.tagName.toLowerCase() === "svg" ? host : host.querySelector("svg");
  if (!svg) return;
  const clone = svg.cloneNode(true);
  clone.setAttribute("xmlns", "http://www.w3.org/2000/svg");
  const box = svg.getBoundingClientRect();
  clone.setAttribute("width", String(Math.max(1, Math.round(box.width || svg.clientWidth || 900))));
  clone.setAttribute("height", String(Math.max(1, Math.round(box.height || svg.clientHeight || 420))));
  const xml = new XMLSerializer().serializeToString(clone);
  const blob = new Blob([xml], { type: "image/svg+xml;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const img = new Image();
  img.onload = () => {
    const c = document.createElement("canvas");
    c.width = Math.max(1, img.width || 900);
    c.height = Math.max(1, img.height || 420);
    const ctx = c.getContext("2d");
    ctx.fillStyle = "#FCF8E3";
    ctx.fillRect(0, 0, c.width, c.height);
    ctx.drawImage(img, 0, 0);
    URL.revokeObjectURL(url);
    downloadDataUrl(c.toDataURL("image/png"), filename + ".png");
  };
  img.src = url;
}

document.addEventListener("click", (event) => {
  const btn = event.target.closest("button.png-btn[data-png]");
  if (!btn) return;
  saveHostPng(btn.getAttribute("data-png"), btn.getAttribute("data-png-name") || "chart");
});

window.chartBase = function chartBase(height) {
  const rule = getComputedStyle(root).getPropertyValue("--rule").trim() || "#B89856";
  // По умолчанию режим «Курсор»: без зума колесом/драгом — кнопки не перекрываются жестами графика.
  return {
    height,
    layout: {
      background: { color: getComputedStyle(root).getPropertyValue("--chart-bg").trim() || "#FCF8E3" },
      textColor: getComputedStyle(root).getPropertyValue("--chart-text").trim() || "#1C1915",
      fontSize: 11,
      fontFamily: "JetBrains Mono, Consolas, monospace",
      attributionLogo: false,
    },
    grid: {
      vertLines: { color: getComputedStyle(root).getPropertyValue("--chart-grid").trim() || "rgba(160,125,58,0.35)" },
      horzLines: { color: getComputedStyle(root).getPropertyValue("--chart-grid").trim() || "rgba(160,125,58,0.35)" },
    },
    rightPriceScale: { borderColor: rule, minimumWidth: 75 },
    timeScale: { borderColor: rule, rightOffset: 10 },
    crosshair: { mode: 0 },
    handleScroll: { mouseWheel: false, pressedMouseMove: false, horzTouchDrag: false, vertTouchDrag: false },
    handleScale: { axisPressedMouseMove: { time: true, price: true }, axisDoubleClickReset: true, mouseWheel: false, pinch: false },
  };
};

let chartLabPriceChart = null;
let chartLabPriceSeries = null;
window.chartLabPriceChart = null;
window.chartLabPriceSeries = null;

const priceEl = document.getElementById("price");
const lowerEl = document.getElementById("lower");
const tipEl = document.getElementById("tip");
const listEl = document.getElementById("eventList");
const buttonRow = document.getElementById("tickers");
const chartWorkspace = document.getElementById("chartWorkspace");
function refreshStructureOverlay() {
  if (!chartWorkspace || !structureOverlayOn || !window.StructureMarkup) {
    if (chartWorkspace) chartWorkspace._drawStructureOn = false;
    try { paintDrawOverlay(); } catch (e) {}
    return;
  }
  const bars = mainScreenBars.length ? mainScreenBars : chartBars(currentTicker || "");
  const pack = StructureMarkup.compute(bars.slice(-160), { pivots: true, zzPct: 5 });
  chartWorkspace._drawStructurePack = pack;
  chartWorkspace._drawStructureOn = true;
  try { paintDrawOverlay(); } catch (e) {}
}

function wireCandlesGannHost() {
  if (!chartWorkspace || chartWorkspace._lwcAnnoWired) return;
  chartWorkspace._lwcAnnoWired = true;
  chartWorkspace._drawStructureRefresh = refreshStructureOverlay;
  if (priceEl && !priceEl._drawResizeObs) {
    priceEl._drawResizeObs = true;
    try {
      new ResizeObserver(() => {
        try { paintDrawOverlay(); } catch (e) {}
        try { if (structureOverlayOn) refreshStructureOverlay(); } catch (e2) {}
      }).observe(priceEl);
    } catch (e) {}
  }
  chartWorkspace._lwcPickAt = (ev) => {
    const pt = pointFromEvent(ev, drawSurface("main"));
    if (!pt || !priceEl) return null;
    const w = Math.max(priceEl.clientWidth, 1);
    const h = Math.max(priceEl.clientHeight, 1);
    return { x: pt.x / w, y: pt.y / h, date: String(pt.time), value: pt.price };
  };
  chartWorkspace._annoDateForX = (xNorm) => {
    if (!priceChart || !priceEl) return "";
    try {
      const x = xNorm * priceEl.clientWidth;
      const raw = priceChart.timeScale().coordinateToTime(x);
      const t = normalizeDrawTime(raw, drawSurface("main"), x);
      return t ? String(t) : "";
    } catch (e) { return ""; }
  };
  chartWorkspace._drawYAt = (yNorm) => {
    try {
      if (!priceSeries || !priceEl) return null;
      const y = yNorm * priceEl.clientHeight;
      return priceSeries.coordinateToPrice(y);
    } catch (e) { return null; }
  };
}
wireCandlesGannHost();
const activeBadgesEl = document.getElementById("activeBadges");
const btnFullscreen = document.getElementById("btnFullscreen");
let priceChart = LightweightCharts.createChart(priceEl, chartBase(520));
window.priceChart = priceChart;
window.priceSeries = null;
let lowerChart = LightweightCharts.createChart(lowerEl, Object.assign(chartBase(150), { height: 150 }));
const candleOptions = (studyBlack) => {
  if (studyBlack) {
    return {
      upColor: "#111111",
      downColor: "#111111",
      borderUpColor: "#111111",
      borderDownColor: "#111111",
      wickUpColor: "#111111",
      wickDownColor: "#111111",
      borderVisible: true,
      wickVisible: true,
    };
  }
  return {
    upColor: getComputedStyle(root).getPropertyValue("--up").trim(),
    downColor: getComputedStyle(root).getPropertyValue("--down").trim(),
    borderUpColor: getComputedStyle(root).getPropertyValue("--up").trim(),
    borderDownColor: getComputedStyle(root).getPropertyValue("--down").trim(),
    wickUpColor: getComputedStyle(root).getPropertyValue("--up").trim(),
    wickDownColor: getComputedStyle(root).getPropertyValue("--down").trim(),
  };
};
let priceSeries = priceChart.addCandlestickSeries(candleOptions());
window.priceSeries = priceSeries;
let priceKind = "candle";
const heat = lowerChart.addHistogramSeries({
  priceScaleId: "heat",
  priceFormat: { type: "price", precision: 0, minMove: 1 },
  base: 0,
  autoscaleInfoProvider: () => ({ priceRange: { minValue: 0, maxValue: 5 } }),
});
const tone = lowerChart.addLineSeries({
  priceScaleId: "left",
  color: getComputedStyle(root).getPropertyValue("--blue").trim(),
  lineWidth: 2,
  priceFormat: { type: "price", precision: 0, minMove: 1 },
  autoscaleInfoProvider: () => ({ priceRange: { minValue: -5, maxValue: 5 } }),
});
const axis = lowerChart.addLineSeries({
  priceScaleId: "axis",
  color: "rgba(0,0,0,0)",
  lineWidth: 1,
  lastValueVisible: false,
  priceLineVisible: false,
  crosshairMarkerVisible: false,
});
lowerChart.priceScale("heat").applyOptions({ scaleMargins: { top: 0.12, bottom: 0.12 } });
lowerChart.priceScale("left").applyOptions({ visible: true, scaleMargins: { top: 0.12, bottom: 0.12 } });
lowerChart.priceScale("axis").applyOptions({ visible: false, autoScale: false });

let syncingRange = false;
let syncingCrosshair = false;
function paneCharts() {
  const leiCh = window.MacroRadar && MacroRadar.getLeiPaneChart ? MacroRadar.getLeiPaneChart() : null;
  const orCh = window.OnlineRecursion && OnlineRecursion.getPaneChart ? OnlineRecursion.getPaneChart() : null;
  const roCh = window.RangeOscillator && RangeOscillator.getPaneChart ? RangeOscillator.getPaneChart() : null;
  const wyCh = window.Wyckoff && Wyckoff.getPaneChart ? Wyckoff.getPaneChart() : null;
  return [priceChart, optChart, pctRChart, pctRChart20, macdChart, kennedyAdChart, volRocChart, obvChart, rsiStochChart, rsxChart, haChart, madhChart, cciChart, leiCh, orCh, roCh, wyCh].filter(Boolean);
}
function paneSeriesOf(chart) {
  if (chart === priceChart) return priceSeries;
  if (chart === lowerChart) return heat;
  if (chart === optChart) return optPcrLine || optCallHist;
  if (chart === pctRChart) return pctRHist || pctRSmaLine;
  if (chart === pctRChart20) return pctRHist20 || pctRSma20;
  if (chart === macdChart) return macdLineSeries || macdHistSeries;
  if (chart === kennedyAdChart) return kennedyAdLine || kennedyAdSma10;
  if (chart === volRocChart) return rocLineSeries || volSmaSeries || volHistSeries;
  if (chart === rsiStochChart) return rsiStochMain;
  if (chart === rsxChart) return rsxLine;
  if (chart === madhChart) return madhLine;
  if (chart === haChart) return haCandleSeries;
  if (chart === cciChart) return cciLine;
  if (window.Wyckoff && Wyckoff.getPaneChart && chart === Wyckoff.getPaneChart()) {
    return Wyckoff.getPaneSeries ? Wyckoff.getPaneSeries() : null;
  }
  if (window.MacroRadar && MacroRadar.getLeiPaneChart && chart === MacroRadar.getLeiPaneChart()) {
    return MacroRadar.getLeiPaneSeries ? MacroRadar.getLeiPaneSeries() : null;
  }
  if (window.OnlineRecursion && OnlineRecursion.getPaneChart && chart === OnlineRecursion.getPaneChart()) {
    return OnlineRecursion.getPaneSeries ? OnlineRecursion.getPaneSeries() : null;
  }
  if (window.RangeOscillator && RangeOscillator.getPaneChart && chart === RangeOscillator.getPaneChart()) {
    return RangeOscillator.getPaneSeries ? RangeOscillator.getPaneSeries() : null;
  }
  return null;
}
function matchPanePriceScales() {
  const charts = paneCharts();
  charts.forEach((chart) => {
    try { chart.priceScale("right").applyOptions({ minimumWidth: 75 }); } catch (e) {}
  });
  let width = 75;
  charts.forEach((chart) => {
    try {
      const w = chart.priceScale("right").width();
      if (w > width) width = w;
    } catch (e) {}
  });
  charts.forEach((chart) => {
    try { chart.priceScale("right").applyOptions({ minimumWidth: width }); } catch (e) {}
  });
}
function lockPaneToPriceAxis(chart) {
  if (!chart || !priceChart || chart === priceChart) return;
  try {
    const ts = priceChart.timeScale();
    const opts = ts.options ? ts.options() : null;
    if (opts) {
      chart.timeScale().applyOptions({
        barSpacing: opts.barSpacing,
        rightOffset: opts.rightOffset,
        fixLeftEdge: false,
        fixRightEdge: false,
      });
    }
    const range = ts.getVisibleLogicalRange();
    if (range) chart.timeScale().setVisibleLogicalRange(range);
  } catch (e) {}
}
function syncLogicalRange(source, range) {
  if (syncingRange || !range) return;
  syncingRange = true;
  let srcOpts = null;
  try { srcOpts = source && source.timeScale && source.timeScale().options ? source.timeScale().options() : null; } catch (e) {}
  paneCharts().forEach((chart) => {
    if (chart === source) return;
    try {
      if (srcOpts) {
        chart.timeScale().applyOptions({
          barSpacing: srcOpts.barSpacing,
          rightOffset: srcOpts.rightOffset,
          fixLeftEdge: false,
          fixRightEdge: false,
        });
      }
      chart.timeScale().setVisibleLogicalRange(range);
    } catch (e) {}
  });
  syncingRange = false;
  try { matchPanePriceScales(); } catch (e) {}
  try { fitVisiblePriceScale(chartBars(currentTicker)); } catch (e) {}
  try { paintDrawOverlay(); } catch (e) {}
  try { paintHillBand(); } catch (e) {}
}
function bindRangeSync(chart) {
  if (!chart || chart.__rangeBound) return;
  chart.__rangeBound = true;
  chart.timeScale().subscribeVisibleLogicalRangeChange((range) => syncLogicalRange(chart, range));
}
function syncCrosshair(source, param) {
  if (syncingCrosshair) return;
  const time = param && param.time != null ? param.time : null;
  let price = 0;
  if (param && param.seriesData && priceSeries) {
    try {
      const row = param.seriesData.get(priceSeries);
      if (row && row.close != null) price = Number(row.close) || 0;
      else if (row && row.value != null) price = Number(row.value) || 0;
    } catch (e) {}
  }
  broadcastCrosshair(time, price, source);
}
/** Push one crosshair time to every LWC pane + VolTerrain 3D basement canvas. */
function broadcastCrosshair(time, price, source) {
  if (syncingCrosshair) return;
  syncingCrosshair = true;
  paneCharts().forEach((chart) => {
    if (source && chart === source) return;
    try {
      if (time == null) {
        chart.clearCrosshairPosition();
        return;
      }
      const series = paneSeriesOf(chart);
      if (!series) return;
      chart.setCrosshairPosition(price || 0, time, series);
    } catch (e) {
      try { if (time == null) chart.clearCrosshairPosition(); } catch (e2) {}
    }
  });
  try {
    if (window.VolTerrain) {
      if (time == null) {
        if (VolTerrain.clearCrosshair) VolTerrain.clearCrosshair();
      } else if (VolTerrain.setCrosshairTime) {
        VolTerrain.setCrosshairTime(time);
      }
    }
  } catch (e) {}
  syncingCrosshair = false;
}
window.broadcastCrosshair = broadcastCrosshair;
function bindCrosshairSync(chart) {
  if (!chart || chart.__xhBound) return;
  chart.__xhBound = true;
  chart.subscribeCrosshairMove((param) => syncCrosshair(chart, param));
}
bindRangeSync(priceChart);
bindRangeSync(lowerChart);
bindCrosshairSync(priceChart);
bindCrosshairSync(lowerChart);

const candleData = DATA.candles || { tickers: [], bars: {}, events: [], groups: {} };
function candleTickerHasBars(ticker) {
  return !!(ticker && candleData.bars && candleData.bars[ticker] && candleData.bars[ticker].length);
}
function defaultCandleTicker() {
  if (candleTickerHasBars("SBER")) return "SBER";
  if (candleTickerHasBars("IMOEX")) return "IMOEX";
  const list = candleData.tickers || [];
  for (let i = 0; i < list.length; i++) {
    if (candleTickerHasBars(list[i])) return list[i];
  }
  return list[0] || "";
}
let currentTicker = defaultCandleTicker();
let mainScreenBars = [];
const buttons = {};
const tickerCatsEl = document.getElementById("tickerCats");
let activeTickerGroup = (candleData.default_group || "equities");
let tickerSearchQuery = "";
let tickerGridExpanded = false;
try {
  tickerGridExpanded = localStorage.getItem("tickerGridExpanded") === "1";
} catch (e) { tickerGridExpanded = false; }
function syncTickerGridUi() {
  const grid = document.getElementById("tickers");
  const btn = document.getElementById("btnToggleTickerGrid");
  if (grid) grid.hidden = !tickerGridExpanded;
  if (btn) {
    btn.textContent = tickerGridExpanded ? "Скрыть список тикеров" : "Показать все тикеры списком";
    btn.setAttribute("aria-expanded", tickerGridExpanded ? "true" : "false");
  }
}
(function bindTickerGridToggle() {
  const btn = document.getElementById("btnToggleTickerGrid");
  if (!btn || btn.dataset.bound) return;
  btn.dataset.bound = "1";
  btn.addEventListener("click", () => {
    tickerGridExpanded = !tickerGridExpanded;
    try { localStorage.setItem("tickerGridExpanded", tickerGridExpanded ? "1" : "0"); } catch (e) {}
    syncTickerGridUi();
    if (tickerGridExpanded && typeof renderTickerPicker === "function") renderTickerPicker();
  });
  syncTickerGridUi();
})();

function tierPickerLabel(ticker) {
  if (window.CandleTiers && CandleTiers.pickerLabel) return CandleTiers.pickerLabel(ticker);
  return ticker;
}

function tickerFromComboValue(raw) {
  const q = String(raw || "").trim();
  if (!q) return "";
  const sym = q.split(/[·\s—]/)[0].trim().toUpperCase();
  if (candleTickerHasBars(sym)) return sym;
  const all = allGroupTickers();
  const exact = all.find((t) => tierPickerLabel(t).toLowerCase() === q.toLowerCase());
  if (exact) return exact;
  const partial = all.find((t) => t.toUpperCase().startsWith(sym));
  return partial || sym;
}

function allGroupTickers() {
  const groups = candleData.groups || {};
  const ordered = [];
  const seen = new Set();
  Object.keys(groups).forEach((key) => {
    (groups[key].tickers || []).forEach((t) => {
      if (!seen.has(t)) { seen.add(t); ordered.push(t); }
    });
  });
  (candleData.tickers || []).forEach((t) => {
    if (!seen.has(t)) { seen.add(t); ordered.push(t); }
  });
  return ordered;
}

function renderTickerPicker() {
  if (!buttonRow || !tickerCatsEl) return;
  const ae = document.activeElement;
  let refocus = null;
  let selStart = null;
  let selEnd = null;
  if (ae && ae.classList && ae.classList.contains("ticker-combo")) {
    refocus = "combo";
    if (typeof ae.selectionStart === "number") {
      selStart = ae.selectionStart;
      selEnd = ae.selectionEnd;
    }
  }
  const groups = candleData.groups || {};
  const groupKeys = Object.keys(groups);
  if (!groupKeys.includes(activeTickerGroup)) activeTickerGroup = groupKeys[0] || "equities";
  tickerCatsEl.innerHTML = "";
  groupKeys.forEach((key) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.textContent = (groups[key] && groups[key].label) || key;
    btn.classList.toggle("active", key === activeTickerGroup);
    btn.addEventListener("click", () => {
      activeTickerGroup = key;
      const tickers = (groups[key] && groups[key].tickers) || [];
      const pick = tickers.find((t) => candleTickerHasBars(t) || t === "RGBITR10Y") || tickers[0];
      if (pick) showTicker(pick);
      renderTickerPicker();
    });
    tickerCatsEl.appendChild(btn);
  });
  let combo = tickerCatsEl.querySelector("#tickerCombo");
  if (!combo) {
    combo = document.createElement("input");
    combo.id = "tickerCombo";
    combo.className = "ticker-search ticker-combo";
    combo.setAttribute("list", "tickerDatalist");
    combo.placeholder = "Поиск тикера · эшелон…";
    combo.addEventListener("change", () => {
      const pick = tickerFromComboValue(combo.value);
      if (pick && (candleTickerHasBars(pick) || pick === "RGBITR10Y")) {
        showTicker(pick);
        combo.value = tierPickerLabel(pick);
      }
    });
    combo.addEventListener("keydown", (ev) => {
      if (ev.key !== "Enter") return;
      ev.preventDefault();
      const pick = tickerFromComboValue(combo.value);
      if (pick && (candleTickerHasBars(pick) || pick === "RGBITR10Y")) {
        showTicker(pick);
        combo.value = tierPickerLabel(pick);
      }
    });
    tickerCatsEl.appendChild(combo);
    const datalist = document.createElement("datalist");
    datalist.id = "tickerDatalist";
    tickerCatsEl.appendChild(datalist);
  }
  const datalist = document.getElementById("tickerDatalist");
  if (datalist) {
    datalist.innerHTML = "";
    const groupTickers = (groups[activeTickerGroup] && groups[activeTickerGroup].tickers) || allGroupTickers();
    groupTickers.forEach((t) => {
      const opt = document.createElement("option");
      opt.value = tierPickerLabel(t);
      datalist.appendChild(opt);
    });
  }
  if (combo && document.activeElement !== combo) combo.value = tierPickerLabel(currentTicker);
  syncTickerGridUi();

  buttonRow.innerHTML = "";
  Object.keys(buttons).forEach((key) => { delete buttons[key]; });
  let list = (groups[activeTickerGroup] && groups[activeTickerGroup].tickers) || candleData.tickers || [];
  list.forEach((ticker) => {
    const button = document.createElement("button");
    button.type = "button";
    button.textContent = ticker;
    button.title = tierPickerLabel(ticker);
    const hasBars = !!(candleData.bars && candleData.bars[ticker] && candleData.bars[ticker].length);
    const allowEmptyStudy = ticker === "RGBITR10Y";
    if (!hasBars) button.classList.add("missing");
    button.title = (!hasBars && allowEmptyStudy) ? "нет OHLC RGBITR10Y" : "";
    button.classList.toggle("active", ticker === currentTicker);
    button.addEventListener("click", () => {
      if (!hasBars && !allowEmptyStudy) return;
      showTicker(ticker);
      renderTickerPicker();
    });
    buttonRow.appendChild(button);
    buttons[ticker] = button;
  });
  if (refocus === "combo") {
    const combo = document.getElementById("tickerCombo");
    if (combo) {
      combo.focus();
      if (selStart != null) combo.setSelectionRange(selStart, selEnd);
    }
  }
}
if (typeof renderTickerPicker === "function") renderTickerPicker();

function eventsOf(ticker) {
  return (candleData.events || [])
    .filter((row) => row.ticker === ticker)
    .slice()
    .sort((a, b) => {
      const byDate = String(b.date || "").localeCompare(String(a.date || ""));
      if (byDate) return byDate;
      return String(b.time_msk || "").localeCompare(String(a.time_msk || ""));
    });
}
function dayPanel(rows) {
  const byDay = new Map();
  rows.forEach((row) => {
    const prev = byDay.get(row.date);
    if (!prev || row.heat > prev.heat) byDay.set(row.date, row);
  });
  // Histogram stays chronological left→right on the time axis.
  return Array.from(byDay.values()).sort((a, b) => a.date.localeCompare(b.date));
}
function eventsLagNote(ticker, bars, rows) {
  const lastBar = bars.length ? String(bars[bars.length - 1].time || "") : "";
  const lastEvent = rows.length ? String(rows[0].date || "") : "";
  if (!lastBar) return "";
  if (!lastEvent) {
    return `<p class="hint">Событий в <span class="mono">radar_events.csv</span> для ${esc(ticker)} нет — индикатор пуст. Свечи обновляются с ISS отдельно.</p>`;
  }
  if (lastEvent >= lastBar) {
    return `<p class="hint">События по ${esc(ticker)} до ${esc(lastEvent)} (свечи до ${esc(lastBar)}).</p>`;
  }
  return `<p class="hint">Свечи до <strong>${esc(lastBar)}</strong>, а события/индикатор — только до <strong>${esc(lastEvent)}</strong>: лента не ездит за ISS, её дописывают в <span class="mono">radar_events.csv</span> после отчёта радара.</p>`;
}
/** T0 / T+1 / T+3 % vs previous close from session bars (event ticker, else IMOEX). */
function eventSessionReturns(bars, eventDate) {
  const rows = (Array.isArray(bars) ? bars : []).filter((b) => b && b.time && Number.isFinite(Number(b.close)));
  if (!rows.length || !eventDate) return null;
  let idx = rows.findIndex((b) => String(b.time) === String(eventDate));
  if (idx < 0) {
    idx = rows.findIndex((b) => String(b.time) > String(eventDate));
    if (idx < 0) return null;
  }
  const pct = (a, b) => {
    const prev = Number(a);
    const next = Number(b);
    if (!Number.isFinite(prev) || !Number.isFinite(next) || prev === 0) return null;
    return ((next / prev) - 1) * 100;
  };
  const t0 = idx > 0 ? pct(rows[idx - 1].close, rows[idx].close) : null;
  const t1 = idx + 1 < rows.length ? pct(rows[idx].close, rows[idx + 1].close) : null;
  const t3 = idx + 3 < rows.length ? pct(rows[idx].close, rows[idx + 3].close) : null;
  return { t0, t1, t3, asOf: rows[idx].time, usedIdx: idx };
}
function reactionBadge(label, value) {
  if (value == null || !Number.isFinite(value)) {
    return `<span class="rx-badge rx-na" title="${esc(label)} нет данных">${esc(label)} —</span>`;
  }
  const tone = value > 0.05 ? "up" : value < -0.05 ? "down" : "flat";
  const sign = value > 0 ? "+" : "";
  return `<span class="rx-badge rx-${tone}" title="${esc(label)}">${esc(label)} ${sign}${value.toFixed(2)}%</span>`;
}
function eventReactionHtml(row, tickerBars) {
  const barsAll = (candleData && candleData.bars) || {};
  const eventTicker = String((row && row.ticker) || "").toUpperCase();
  const primary = (tickerBars && tickerBars.length) ? tickerBars : (barsAll[eventTicker] || []);
  const fallback = barsAll.IMOEX || [];
  let pack = eventSessionReturns(primary, row && row.date);
  let src = eventTicker || currentTicker || "";
  if (!pack || (pack.t0 == null && pack.t1 == null && pack.t3 == null)) {
    pack = eventSessionReturns(fallback, row && row.date);
    src = "IMOEX";
  }
  if (!pack) return `<span class="rx-row" title="нет свечей">—</span>`;
  return `<span class="rx-row" title="реакция ${esc(src)}">${reactionBadge("T0", pack.t0)}${reactionBadge("T+1", pack.t1)}${reactionBadge("T+3", pack.t3)}</span>`;
}
function markerColor(toneValue) {
  if (toneValue > 0) return getComputedStyle(root).getPropertyValue("--up").trim();
  if (toneValue < 0) return getComputedStyle(root).getPropertyValue("--down").trim();
  return getComputedStyle(root).getPropertyValue("--muted").trim();
}

let kennedyOn = false;
let kennedyWeeklyOn = false;
/** Genesis Kennedy (W1): "", "rsi_stoch", "candlesticks", "macd" */
let kennedyStrategy = "";
let donchOn = false;
let pctROn = false;
let pctRFastOn = true;
let volRocOn = false;
let wyckoffOn = false;
let volRocPeriod = 12;
let volSmaPeriod = 20;
let volBuckets = 24;
let volTilt = 0.55;
let volWidth = 0.72;
let volVaPct = 0.7;
let volSplit = true;
let volVwapOn = true;
let obvOn = false;
let obvChart = null;
let obvLineSeries = null;
let obvSmaSeries = null;
const obvBox = document.getElementById("obvBox");
const obvChartEl = document.getElementById("obvChart");
let kennedyObvFilter = false;
let volRocChart = null;
let volHistSeries = null;
let volSmaSeries = null;
let rocLineSeries = null;
let rocZeroSeries = null;
const volRocBox = document.getElementById("volRocBox");
const volRocChartEl = document.getElementById("volRocChart");
const volRocStatusEl = document.getElementById("volRocStatus");
const volTerrainHost = document.getElementById("volTerrainHost");
let rsiStochOn = false;
let rsiStochMode = "rsi";
let rsxOn = false;
let madhOn = false;
let haOn = false;
let hillOn = false;
let fairOn = false;
let fairMode = "cum";
let plummerOn = false;
let plummer618On = false;
let gann9On = false;
let gann18On = false;
let gannSwingOn = false;
let gannFanOn = false;
let gannBoxOn = false;
let borodenOn = false;
let borodenEmaOn = false;
let cciOn = false;
let activeStrategy = "";
let elliottOn = false;
let optOn = false;
let fullscreenOn = false;
const kennedySeries = { ema5: null, sma10: null, sma30: null, sma40: null, haOpen: null, haClose: null };
const kennedyMacdPriceSeries = { sma13: null, sma26: null, sma52: null };
const donchSeries = { hh: null, mid: null, ll: null };
const fairSeries = { hi: null, lo: null };
const hillSeries = { sma5: null, sma200: null, clouds: [] };
const plummerSeries = {
  basis: null, upperIn: null, lowerIn: null, upperEx: null, lowerEx: null,
  fillInnerHi: null, fillInnerLo: null, fillUpHi: null, fillUpLo: null, fillDnHi: null, fillDnLo: null,
};
const gann9Series = { lines: [] };
const gann18Series = { lines: [] };
const gannSwingSeries = { lines: [] };
const gannFanSeries = { lines: [] };
const gannBoxSeries = { lines: [] };
const borodenEmaSeries = { ema8: null, ema34: null };
let cciChart = null;
let cciLine = null;
let cciHi = null;
let cciLo = null;
let priceScalePoints = [];
const VIEW_BARS = 160;
const RIGHT_PAD = 10;
const FUTURE_SESSIONS = 30;
const MOEX_CLOSED = new Set([
  "2026-12-31", "2027-01-01", "2027-01-04", "2027-01-05", "2027-01-06", "2027-01-07", "2027-01-08",
  "2027-02-23", "2027-03-08", "2027-05-03", "2027-05-10", "2027-06-14", "2027-11-04", "2027-12-31",
]);
const borodenSeries = { clusters: [], swings: [], timeMarks: [], targets: [] };
const plummerProjSeries = { lines: [] };
let priceFutureSeries = null;
let lastFutureWindows = [];
let lastBorodenTargets = [];
let lastPlummerBand = null;
function projectionPadOn() {
  return !!(gannSwingOn || gannFanOn || gannBoxOn || gann9On || gann18On || borodenOn || plummerOn);
}
function hasFibTimeDrawings(ticker) {
  const tk = ticker || currentTicker || "";
  return (drawingsOf(tk) || []).some((item) => item && item.type === "fibtime");
}
function futurePadCount() {
  if (projectionPadOn()) return FUTURE_SESSIONS;
  if (interactMode === "fibtime") return FUTURE_SESSIONS;
  if (drawDraft && drawDraft.type === "fibtime") return FUTURE_SESSIONS;
  if (hasFibTimeDrawings(currentTicker)) return FUTURE_SESSIONS;
  return 0;
}
function futureSessions(lastIso, count) {
  const out = [];
  if (!lastIso || count <= 0) return out;
  const d = new Date(String(lastIso) + "T12:00:00Z");
  if (Number.isNaN(d.getTime())) return out;
  while (out.length < count) {
    d.setUTCDate(d.getUTCDate() + 1);
    const iso = d.toISOString().slice(0, 10);
    const wd = d.getUTCDay();
    if (wd === 0 || wd === 6 || MOEX_CLOSED.has(iso)) continue;
    out.push(iso);
  }
  return out;
}
function chartTimes(bars) {
  const times = (bars || []).map((bar) => bar.time);
  if (!bars || !bars.length) return times;
  return times.concat(futureSessions(bars[bars.length - 1].time, futurePadCount()));
}
function sessionDateAt(bars, index, future) {
  if (index == null || index < 0) return null;
  if (index < bars.length) return bars[index].time;
  const off = index - bars.length;
  return future && off < future.length ? future[off] : null;
}
function drawTimeWindow(bars, date, lo, hi, color, label) {
  const times = chartTimes(bars);
  const idx = times.indexOf(date);
  if (idx < 0 || !Number.isFinite(lo) || !Number.isFinite(hi)) return null;
  const left = times[Math.max(0, idx - 1)];
  const right = times[Math.min(times.length - 1, idx + 1)];
  const series = priceChart.addLineSeries({
    color, lineWidth: 1, lineStyle: 2,
    lastValueVisible: false, priceLineVisible: false, crosshairMarkerVisible: false,
    title: "",
  });
  const pts = [];
  if (left !== date) pts.push({ time: left, value: lo });
  pts.push({ time: date, value: hi });
  if (right !== date && right !== left) pts.push({ time: right, value: hi });
  series.setData(pts);
  notePricePoint(date, hi);
  notePricePoint(date, lo);
  return series;
}
function rememberWindow(date, price, label) {
  if (!date || price == null || !Number.isFinite(Number(price)) || Number(price) <= 0) return;
  lastFutureWindows.push({ date, price: Number(price), label: label || "" });
}
function windowBand(bars) {
  const slice = (bars || []).slice(-30);
  let lo = Infinity, hi = -Infinity;
  slice.forEach((bar) => {
    if (bar.low < lo) lo = bar.low;
    if (bar.high > hi) hi = bar.high;
  });
  if (!Number.isFinite(lo) || !Number.isFinite(hi)) return { lo: 0, hi: 1 };
  return { lo, hi };
}
function borodenSwingSet(bars) {
  const major = pickMajorSwings(bars, 3);
  if (major.length >= 3) return major;
  const alt = [];
  swing2(bars).forEach((swing) => {
    if (!alt.length || alt[alt.length - 1].kind !== swing.kind) alt.push(swing);
    else alt[alt.length - 1] = swing;
  });
  if (alt.length >= 2) return alt.slice(-3);
  return major;
}
const BORODEN_RETR = [0.382, 0.5, 0.618, 0.786];
const BORODEN_EXT = [1.272, 1.618, 2.618];
const BORODEN_TIME_DAYS = [21, 34, 55, 89, 144];

function borodenClusterTol(price) {
  return Math.max(1e-9, (price || 1) * 0.008);
}
function borodenTrendDir(swings) {
  if (swings.length < 2) return 0;
  const a = swings[swings.length - 2];
  const b = swings[swings.length - 1];
  if (b.kind === "H" && b.price >= a.price) return 1;
  if (b.kind === "L" && b.price <= a.price) return -1;
  return b.price >= a.price ? 1 : -1;
}
function borodenClusterGroups(levels, tol) {
  const used = new Array(levels.length).fill(false);
  const clusters = [];
  for (let i = 0; i < levels.length; i++) {
    if (used[i]) continue;
    const group = [levels[i]];
    used[i] = true;
    for (let j = i + 1; j < levels.length; j++) {
      if (used[j]) continue;
      if (Math.abs(levels[j].value - levels[i].value) <= tol) {
        group.push(levels[j]);
        used[j] = true;
      }
    }
    if (group.length >= 3) {
      const mid = group.reduce((s, g) => s + g.value, 0) / group.length;
      clusters.push({
        mid,
        count: group.length,
        kinds: Array.from(new Set(group.map((g) => g.kind))),
        fibs: group.map((g) => g.fib),
      });
    }
  }
  return clusters;
}
function borodenSymmetryLevel(swings, trend) {
  if (swings.length < 3 || !trend) return null;
  const a = swings[swings.length - 3];
  const b = swings[swings.length - 2];
  const c = swings[swings.length - 1];
  const corr = Math.abs(b.price - a.price);
  if (!corr) return null;
  if (trend > 0 && c.kind === "H") {
    return { value: c.price - corr, label: "symmetry 100%", kind: "sym" };
  }
  if (trend < 0 && c.kind === "L") {
    return { value: c.price + corr, label: "symmetry 100%", kind: "sym" };
  }
  return null;
}
function borodenTwoStepZone(swings, tol) {
  if (swings.length < 4) return null;
  const impA = swings[swings.length - 4];
  const impB = swings[swings.length - 3];
  const zB = swings[swings.length - 2];
  const zC = swings[swings.length - 1];
  const imp = impB.price - impA.price;
  if (!imp) return null;
  const leg1 = zB.price - impB.price;
  const levels = [];
  BORODEN_RETR.forEach((f) => levels.push(impA.price + imp * f));
  levels.push(zB.price + leg1);
  levels.push(impB.price + leg1 * 1.272);
  levels.push(impB.price + leg1 * 1.618);
  const mid = levels.reduce((s, v) => s + v, 0) / levels.length;
  const tight = levels.filter((v) => Math.abs(v - mid) <= tol);
  if (tight.length >= 3) {
    return { mid, hits: tight.length, span: Math.max(...tight) - Math.min(...tight) };
  }
  return null;
}
function borodenTimeClusterHits(bars, swings) {
  const weights = new Map();
  const bump = (idx, w, label) => {
    if (idx < 0 || idx >= bars.length) return;
    const key = bars[idx].time;
    const prev = weights.get(key) || { w: 0, labels: [] };
    prev.w += w;
    if (prev.labels.indexOf(label) < 0) prev.labels.push(label);
    weights.set(key, prev);
  };
  swings.slice(-5).forEach((sw) => {
    BORODEN_TIME_DAYS.forEach((n) => bump(sw.index + n, 1, n + "д"));
    const prev = swings.find((s) => s.index < sw.index);
    if (prev) {
      const dur = Math.max(1, sw.index - prev.index);
      bump(sw.index + Math.round(dur * 0.618), 1, "0.618T");
    }
  });
  return Array.from(weights.entries())
    .filter(([, meta]) => meta.w >= 2)
    .map(([time, meta]) => ({ time, weight: meta.w, labels: meta.labels }));
}
function borodenTriggerPack(bars, swings, zonePrice, trend) {
  const i = bars.length - 1;
  const j = Math.max(1, i - 1);
  const closes = bars.map((b) => b.close);
  const e8 = ema(closes, 8);
  const e34 = ema(closes, 34);
  const e5 = ema(closes, 5);
  const e13 = ema(closes, 13);
  const s50 = sma(closes, 50);
  const s200 = sma(closes, 200);
  const cci = cciSeries(bars, 14);
  const crossUp = e8[j] != null && e34[j] != null && e8[i] != null && e34[i] != null && e8[j] <= e34[j] && e8[i] > e34[i];
  const crossDn = e8[j] != null && e34[j] != null && e8[i] != null && e34[i] != null && e8[j] >= e34[j] && e8[i] < e34[i];
  const aggUp = e5[j] != null && e13[j] != null && e5[i] > e13[i] && e5[j] <= e13[j];
  const aggDn = e5[j] != null && e13[j] != null && e5[i] < e13[i] && e5[j] >= e13[j];
  const royalLong = s50[i] != null && s200[i] != null && closes[i] > s50[i] && closes[i] > s200[i] && e5[i] > e13[i];
  const royalShort = s50[i] != null && s200[i] != null && closes[i] < s50[i] && closes[i] < s200[i] && e5[i] < e13[i];
  const lastSw = swings.length ? swings[swings.length - 1] : null;
  const breakHigh = lastSw && lastSw.kind === "H" && closes[i] > lastSw.price;
  const breakLow = lastSw && lastSw.kind === "L" && closes[i] < lastSw.price;
  const nearZone = zonePrice != null && Math.abs(closes[i] - zonePrice) / closes[i] <= 0.012;
  const cciVal = cci[i];
  const cciLong = cciVal != null && cciVal > -100 && cciVal > (cci[j] || -999);
  const cciShort = cciVal != null && cciVal < 100 && cciVal < (cci[j] || 999);
  const triggerLong = trend >= 0 && nearZone && crossUp && (breakHigh || aggUp) && cciLong;
  const triggerShort = trend <= 0 && nearZone && crossDn && (breakLow || aggDn) && cciShort;
  const overnightRisk = e8[i] != null && e34[i] != null && e8[i] < e34[i];
  return {
    crossUp, crossDn, aggUp, aggDn, royalLong, royalShort, nearZone,
    triggerLong, triggerShort, overnightRisk, cciVal,
    stopLong: zonePrice != null ? zonePrice - Math.max(0.3, closes[i] * 0.003) : null,
    stopShort: zonePrice != null ? zonePrice + Math.max(0.3, closes[i] * 0.003) : null,
  };
}
function futureBorodenDates(bars, swings, future, visibleFuture) {
  const found = [];
  const seen = new Set();
  const push = (date, label) => {
    if (!date || visibleFuture.indexOf(date) < 0 || seen.has(date)) return;
    seen.add(date);
    found.push({ date, label });
  };
  borodenTimeClusterHits(bars, swings).forEach((row) => {
    if (visibleFuture.indexOf(row.time) >= 0) push(row.time, "TC×" + row.weight);
  });
  if (swings.length >= 3) {
    const a = swings[swings.length - 3];
    const b = swings[swings.length - 2];
    const c = swings[swings.length - 1];
    const cycle = Math.max(5, Math.round(((b.index - a.index) + (c.index - b.index)) * 0.5));
    [0.382, 0.5, 0.618, 1.0, 1.618].forEach((f) => {
      let idx = Math.round(c.index + cycle * f);
      let guard = 0;
      while (idx < bars.length && guard < 48) {
        idx += cycle;
        guard += 1;
      }
      push(sessionDateAt(bars, idx, future), "T" + f);
    });
  }
  const anchor = swings.length ? swings[swings.length - 1].index : Math.max(0, bars.length - 1);
  BORODEN_TIME_DAYS.forEach((n) => push(sessionDateAt(bars, anchor + n, future), n + "д"));
  found.sort((left, right) => String(left.date).localeCompare(String(right.date)));
  return found.slice(0, 5);
}
function syncFutureWhitespace(bars) {
  const future = bars && bars.length ? futureSessions(bars[bars.length - 1].time, futurePadCount()) : [];
  const data = future.map((time) => ({ time }));
  if (!priceFutureSeries) {
    priceFutureSeries = priceChart.addLineSeries({
      visible: false, lastValueVisible: false, priceLineVisible: false, crosshairMarkerVisible: false,
    });
  }
  try { priceFutureSeries.applyOptions({ autoscaleInfoProvider: () => null }); } catch (e) {}
  try { priceFutureSeries.setData(data); } catch (e) {}
  paneCharts().forEach((chart) => {
    if (!chart || chart === priceChart) return;
    try {
      if (!chart.__futureSeries) {
        chart.__futureSeries = chart.addLineSeries({
          visible: false, lastValueVisible: false, priceLineVisible: false, crosshairMarkerVisible: false,
          autoscaleInfoProvider: () => null,
        });
        if (typeof bindRangeSync === "function") bindRangeSync(chart);
      }
      chart.__futureSeries.setData(data);
    } catch (e) {}
  });
}
const elliottSeries = { lines: [], labels: [] };
const explainBoard = document.getElementById("explainBoard");
const explainTitle = document.getElementById("explainTitle");
const gannStatusEl = document.getElementById("gannStatus");
const borodenStatusEl = document.getElementById("borodenStatus");
const elliottStatusEl = document.getElementById("elliottStatus");
const optStatusEl = document.getElementById("optStatus");
const optBox = document.getElementById("optBox");
const optChartEl = document.getElementById("optChart");
let optChart = null;
let optPcrLine = null;
let optCallHist = null;
let optPutHist = null;
let optLevel1 = null;
const MODE_BADGES = [
  ["gannswing", () => gannSwingOn, "Свинг 2-bar"],
  ["gannfan", () => gannFanOn, "Веер Ганна"],
  ["gann9", () => gann9On, "Gann Sq9"],
  ["gann18", () => gann18On, "Gann 1/8"],
  ["boroden", () => borodenOn, "Boroden"],
  ["borodenema", () => borodenEmaOn, "EMA 8/34"],
  ["cci", () => cciOn, "CCI"],
  ["elliott", () => elliottOn, "Elliott"],
  ["plummer", () => plummerOn, "Пламмер"],
  ["kennedy", () => kennedyOn, "Kennedy"],
  ["kennedyW", () => kennedyWeeklyOn, "Kennedy W"],
  ["donch", () => donchOn, "Donchian"],
  ["hill", () => hillOn, "S vs 200"],
  ["fair", () => fairOn, "Fair Range"],
  ["opt", () => optOn, "Put/Call"],
  ["pctr", () => pctROn, "%R"],
  ["volroc", () => volRocOn, "VP3D"],
  ["wyckoff", () => wyckoffOn, "Вайкофф"],
  ["rsistoch", () => rsiStochOn, "RSI/Stoch"],
  ["lei", () => !!(window.MacroRadar && MacroRadar.isLeiPaneOn && MacroRadar.isLeiPaneOn()), "Макро LEI"],
  ["or", () => !!(window.OnlineRecursion && OnlineRecursion.isOn && OnlineRecursion.isOn()), "Online Recursion"],
  ["pt", () => !!(window.PhaseTrail && PhaseTrail.isOn && PhaseTrail.isOn()), "Режим (след)"],
  ["zc", () => !!(window.ZoneClusters && ZoneClusters.isOn && ZoneClusters.isOn()), "Кластеры цен"],
  ["ro", () => !!(window.RangeOscillator && RangeOscillator.isOn && RangeOscillator.isOn()), "Range Osc"],
  ["rsx", () => rsxOn, "RSX"],
  ["madh", () => madhOn, "Ehlers MADH"],
  ["ha", () => haOn, "Heikin-Ashi"],
];
function kennedyStrategyLabel() {
  if (kennedyStrategy === "rsi_stoch") return "Genesis·RSI+Stoch";
  if (kennedyStrategy === "candlesticks") return "Genesis·Candles";
  if (kennedyStrategy === "macd") return "Genesis·MACD";
  return "";
}
function refreshActiveBadges() {
  if (!activeBadgesEl) return;
  const badges = MODE_BADGES.filter((row) => row[1]()).map((row) =>
    `<span class="badge">${esc(row[2])}</span>`
  );
  const kl = kennedyStrategyLabel();
  if (kl) badges.push(`<span class="badge">${esc(kl)}</span>`);
  activeBadgesEl.innerHTML = badges.join("");
}
function anyIndicatorOn() {
  return kennedyOn || kennedyWeeklyOn || !!kennedyStrategy || donchOn || pctROn || volRocOn || wyckoffOn || rsiStochOn || rsxOn || madhOn || haOn || hillOn || fairOn || plummerOn
    || !!(window.MacroRadar && MacroRadar.isLeiPaneOn && MacroRadar.isLeiPaneOn())
    || !!(window.OnlineRecursion && OnlineRecursion.isOn && OnlineRecursion.isOn())
    || !!(window.PhaseTrail && PhaseTrail.isOn && PhaseTrail.isOn())
    || !!(window.ZoneClusters && ZoneClusters.isOn && ZoneClusters.isOn())
    || !!(window.RangeOscillator && RangeOscillator.isOn && RangeOscillator.isOn())
    || gann9On || gann18On || gannSwingOn || gannFanOn || gannBoxOn || borodenOn || borodenEmaOn || cciOn || elliottOn || optOn;
}
function toggleFullscreen(force) {
  fullscreenOn = typeof force === "boolean" ? force : !fullscreenOn;
  if (chartWorkspace) chartWorkspace.classList.toggle("is-fullscreen", fullscreenOn);
  if (btnFullscreen) {
    btnFullscreen.classList.toggle("active", fullscreenOn);
    btnFullscreen.classList.toggle("exit-fs", fullscreenOn);
    btnFullscreen.textContent = fullscreenOn ? "✕ Свернуть (Esc)" : "⛶ На весь экран";
    btnFullscreen.title = fullscreenOn ? "Выйти из полноэкранного режима" : "Развернуть график";
  }
  requestAnimationFrame(() => {
    resizeAllCharts();
    window.dispatchEvent(new Event("resize"));
  });
}
if (btnFullscreen) btnFullscreen.addEventListener("click", () => toggleFullscreen());
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && fullscreenOn) toggleFullscreen(false);
});

let interactMode = "cursor"; // cursor | magnifier
const trackedPriceLines = [];
function trackPriceLine(series, line) {
  if (series && line) trackedPriceLines.push({ series, line });
  return line;
}
function clearTrackedPriceLines() {
  while (trackedPriceLines.length) {
    const item = trackedPriceLines.pop();
    try { item.series.removePriceLine(item.line); } catch (e) {}
  }
  // запасной путь: если API отдаёт список линий
  try {
    const lines = typeof priceSeries.priceLines === "function" ? priceSeries.priceLines() : [];
    (lines || []).forEach((line) => { try { priceSeries.removePriceLine(line); } catch (e) {} });
  } catch (e) {}
}
function interactionOptions(enabled) {
  return {
    handleScroll: {
      mouseWheel: enabled,
      pressedMouseMove: enabled,
      horzTouchDrag: enabled,
      vertTouchDrag: false,
    },
    handleScale: {
      axisPressedMouseMove: { time: true, price: true },
      axisDoubleClickReset: true,
      mouseWheel: enabled,
      pinch: enabled,
    },
  };
}
const DRAW_MODES = new Set(["trend", "channel", "level", "move", "fibret", "fibproj", "fibtime"]);
const DRAW_PLACE = new Set(["trend", "channel", "level", "fibret", "fibproj", "fibtime"]);
const DRAW_RES = "#b91c1c";
const DRAW_SUP = "#15803d";
const DRAW_TREND = "#1d4ed8";
const DRAW_FIB = "#7c3aed";
const CHANNEL_COLORS = ["#b91c1c", "#1d4ed8", "#0f766e", "#7c3aed", "#c2410c", "#1a2744"];
const CHANNEL_WIDTHS = [1, 2, 3];
const FIB_RET_RATIOS = [0, 0.236, 0.382, 0.5, 0.618, 0.786, 1];
const FIB_PROJ_RATIOS = [0.618, 1, 1.272, 1.618, 2.618];
const FIB_TIME_RATIOS = [0.382, 0.5, 0.618, 1, 1.618, 2.618];
let drawDraft = null;
let drawDrag = null;
let structureOverlayOn = false;
let drawActiveKey = "main";
const drawSeriesBagByKey = { main: [], ps: [], chartlab: [] };
let drawingsByTicker = {};
try {
  drawingsByTicker = JSON.parse(localStorage.getItem("terminalDrawings") || "{}") || {};
} catch (e) { drawingsByTicker = {}; }
let radarNewsHidden = false;
try {
  radarNewsHidden = localStorage.getItem("terminalRadarNewsHidden") === "1";
} catch (e) { radarNewsHidden = false; }
function syncRadarNewsUi() {
  const btn = document.getElementById("btnToggleRadarNews");
  if (!btn) return;
  btn.classList.toggle("active", radarNewsHidden);
  btn.setAttribute("aria-pressed", radarNewsHidden ? "true" : "false");
  btn.title = radarNewsHidden
    ? "Новости радара скрыты · нажмите, чтобы снова показать флажки на свечах"
    : "Скрыть флажки и подписи из radar_events.csv на свечах";
}
function setRadarNewsHidden(hidden) {
  radarNewsHidden = !!hidden;
  try { localStorage.setItem("terminalRadarNewsHidden", radarNewsHidden ? "1" : "0"); } catch (e) {}
  syncRadarNewsUi();
  if (currentTicker) showTicker(currentTicker);
}
function radarMarkersFromRows(rows, bars) {
  if (radarNewsHidden || !rows.length || !bars.length) return [];
  const barDays = new Set(bars.map((bar) => bar.time));
  return rows.map((row) => {
    const time = chartUsesWeeklyBars() ? weekEndForDate(bars, row.date) : row.date;
    if (!time || !barDays.has(time)) return null;
    return {
      time,
      position: row.tone < 0 ? "aboveBar" : "belowBar",
      color: markerColor(row.tone),
      shape: row.tone < 0 ? "arrowDown" : "circle",
      text: row.short_label,
    };
  }).filter(Boolean);
}

function drawSurface(key) {
  const k = key === "ps" ? "ps" : key === "chartlab" ? "chartlab" : "main";
  if (k === "chartlab") {
    const labBars = () => {
      try {
        if (window.ChartLab && typeof ChartLab.labBars === "function") return ChartLab.labBars() || [];
      } catch (e) {}
      return [];
    };
    return {
      key: "chartlab",
      chart: typeof chartLabPriceChart !== "undefined" ? chartLabPriceChart : null,
      series: typeof chartLabPriceSeries !== "undefined" ? chartLabPriceSeries : null,
      host: document.getElementById("chartLabPrice"),
      overlay: document.getElementById("chartLabDrawOverlay"),
      workspace: document.getElementById("chartLabWorkspace"),
      ticker: () => {
        try { return window.ChartLab && ChartLab.labTicker ? ChartLab.labTicker() : ""; } catch (e) { return ""; }
      },
      bars: labBars,
      bag: drawSeriesBagByKey.chartlab,
    };
  }
  if (k === "ps") {
    let chart = null;
    let series = null;
    let selected = "";
    let screenBars = [];
    try {
      chart = psCandleChart;
      series = psCandleSeries;
      selected = psSelected || "";
      screenBars = psScreenBars || [];
    } catch (e) {}
    return {
      key: "ps",
      chart,
      series,
      host: document.getElementById("psCandleChart"),
      overlay: document.getElementById("psDrawOverlay"),
      workspace: document.getElementById("psDrawWorkspace"),
      ticker: () => {
        try { return psSelected || ""; } catch (e) { return selected || ""; }
      },
      bars: () => {
        try {
          if (psScreenBars && psScreenBars.length) return psScreenBars;
          const t = psSelected || "";
          return (candleData.bars && candleData.bars[t]) || [];
        } catch (e) {
          return screenBars.length ? screenBars : ((candleData.bars && candleData.bars[selected]) || []);
        }
      },
      bag: drawSeriesBagByKey.ps,
    };
  }
  return {
    key: "main",
    chart: priceChart,
    series: priceSeries,
    host: priceEl,
    overlay: document.getElementById("drawOverlay"),
    workspace: chartWorkspace,
    ticker: () => currentTicker || "",
    bars: () => (mainScreenBars.length ? mainScreenBars : (candleData.bars && candleData.bars[currentTicker]) || []),
    bag: drawSeriesBagByKey.main,
  };
}
function activeDraw() { return drawSurface(drawActiveKey); }
function setDrawActive(key) {
  drawActiveKey = key === "ps" ? "ps" : key === "chartlab" ? "chartlab" : "main";
}

function applyInteractionMode(mode) {
  const next = DRAW_MODES.has(mode) || mode === "magnifier" ? mode : "cursor";
  interactMode = next;
  const zoomOn = interactMode === "magnifier";
  const drawOn = DRAW_PLACE.has(interactMode);
  const moveOn = interactMode === "move";
  const labWs = document.getElementById("chartLabWorkspace");
  if (chartWorkspace) {
    chartWorkspace.classList.toggle("mode-magnifier", zoomOn);
    chartWorkspace.classList.toggle("mode-cursor", interactMode === "cursor");
    chartWorkspace.classList.toggle("mode-draw", drawOn || moveOn);
    chartWorkspace.classList.toggle("mode-move", moveOn);
    if (drawOn || moveOn || zoomOn || interactMode !== "cursor") {
      chartWorkspace._annoTool = null;
      chartWorkspace.classList.remove("mode-anno");
      chartWorkspace.querySelectorAll("[data-anno-tool]").forEach((b) => b.classList.remove("active"));
    }
  }
  if (labWs) {
    labWs.classList.toggle("mode-cursor", interactMode === "cursor");
    labWs.classList.toggle("mode-draw", drawOn || moveOn);
    labWs.classList.toggle("mode-move", moveOn);
  }
  const psWs = document.getElementById("psDrawWorkspace");
  if (psWs) {
    psWs.classList.toggle("mode-cursor", interactMode === "cursor");
    psWs.classList.toggle("mode-draw", drawOn || moveOn);
    psWs.classList.toggle("mode-move", moveOn);
  }
  document.querySelectorAll(
    "#interactToggle button[data-interact], #psInteractToggle button[data-interact], #chartLabInteractToggle button[data-interact], #volRocLupa button[data-interact]"
  ).forEach((btn) => {
    btn.classList.toggle("active", btn.getAttribute("data-interact") === interactMode);
  });
  if (!DRAW_MODES.has(interactMode)) {
    drawDraft = null;
    drawDrag = null;
    paintDrawOverlay();
  }
  updateDrawHint();
  const opts = interactionOptions(zoomOn);
  paneCharts().forEach((chart) => {
    try { chart.applyOptions(opts); } catch (e) {}
  });
  try {
    const ps = drawSurface("ps");
    if (ps.chart) {
      const base = typeof psChartHands === "function" ? psChartHands() : {};
      if (DRAW_MODES.has(interactMode)) ps.chart.applyOptions(Object.assign({}, base, interactionOptions(false)));
      else ps.chart.applyOptions(base);
    }
  } catch (e) {}
  syncDrawOverlaySize(drawSurface("main"));
  syncDrawOverlaySize(drawSurface("ps"));
  syncDrawOverlaySize(drawSurface("chartlab"));
  if (interactMode === "fibtime" || hasFibTimeDrawings(currentTicker)) {
    try {
      const bars = chartBars(currentTicker);
      syncFutureWhitespace(bars);
      applyCandleViewport(bars);
    } catch (e) {}
  }
}
document.querySelectorAll("#interactToggle, #psInteractToggle, #chartLabInteractToggle").forEach((toggle) => {
  toggle.addEventListener("click", (event) => {
  if (toggle.id === "interactToggle") {
    const annoBtn = event.target.closest("[data-anno-tool]");
    if (annoBtn) {
      setDrawActive("main");
      applyInteractionMode("cursor");
    }
  }
    const btn = event.target.closest("button[data-interact]");
    if (!btn) return;
    if (toggle.id === "psInteractToggle") setDrawActive("ps");
    else if (toggle.id === "chartLabInteractToggle") setDrawActive("chartlab");
    else setDrawActive("main");
    applyInteractionMode(btn.getAttribute("data-interact"));
  });
});
(function bindVolRocLupa() {
  const box = document.getElementById("volRocBox");
  if (!box) return;
  box.addEventListener("click", (event) => {
    const btn = event.target.closest("button[data-interact]");
    if (!btn || !box.contains(btn)) return;
    setDrawActive("main");
    applyInteractionMode(btn.getAttribute("data-interact"));
  });
})();
function drawHintHtml(prefix) {
  const legend = `<span class="draw-legend"><span><span class="swatch res"></span>сопротивление</span><span><span class="swatch sup"></span>поддержка</span></span>`;
  if (interactMode === "trend") return `${prefix}Тренд: два клика по свечному графику.${legend}`;
  if (interactMode === "channel") return `${prefix}Канал: 1–2 клик — граница, 3-й — параллель. Пунктир — середина. Каждый следующий канал другого цвета и толщины. Проекция короткая и бледная.${legend}`;
  if (interactMode === "level") return `${prefix}Горизонтальный уровень: один клик. Выше цены — красное сопротивление, ниже — зелёная поддержка.${legend}`;
  if (interactMode === "fibret") return `${prefix}Коррекция Фибоначчи: 2 клика (начало → конец волны). Уровни 0…100%.${legend}`;
  if (interactMode === "fibproj") return `${prefix}Проекция Фибоначчи: 3 клика A→B (импульс), C (старт проекции).${legend}`;
  if (interactMode === "fibtime") return `${prefix}Проекция времени Фибоначчи: 2 клика по размаху — вертикали по долям времени.${legend}`;
  if (interactMode === "move") return `${prefix}<strong>Двигать</strong>: зажмите и тяните линию/точку. Двойной клик по объекту — удалить.${legend}`;
  return `${prefix}Рисование: тренд/канал/уровень/Φ. Кнопка «Двигать» — сдвиг и удаление линий.${legend}`;
}
function updateDrawHint() {
  const el = document.getElementById("drawHint");
  if (el) el.innerHTML = drawHintHtml("");
  const psEl = document.getElementById("psDrawHint");
  if (psEl) psEl.innerHTML = drawHintHtml("P/S · ");
}
function drawingsOf(ticker) {
  const key = ticker || "";
  if (!key) return [];
  if (!Array.isArray(drawingsByTicker[key])) drawingsByTicker[key] = [];
  return drawingsByTicker[key];
}
function saveDrawings() {
  try { localStorage.setItem("terminalDrawings", JSON.stringify(drawingsByTicker)); } catch (e) {}
}
function clearDrawSeriesBag(surf) {
  const target = surf || drawSurface("main");
  const bag = target.bag;
  const chart = target.chart;
  while (bag.length) {
    const series = bag.pop();
    try { if (chart) chart.removeSeries(series); } catch (e) {}
  }
}
function lastClosePrice(surf) {
  const bars = (surf || activeDraw()).bars();
  return bars.length ? bars[bars.length - 1].close : null;
}
function barIndex(time, surf) {
  const bars = (surf || activeDraw()).bars();
  let idx = bars.findIndex((bar) => bar.time === time);
  if (idx >= 0) return idx;
  for (let i = 0; i < bars.length; i++) {
    if (bars[i].time >= time) return i;
  }
  return bars.length ? bars.length - 1 : -1;
}
function linePriceAt(a, b, time, surf) {
  const x1 = barIndex(a.time, surf);
  const x2 = barIndex(b.time, surf);
  const x = barIndex(time, surf);
  if (x1 < 0 || x2 < 0 || x < 0 || x1 === x2) return a.price;
  return a.price + (b.price - a.price) * ((x - x1) / (x2 - x1));
}
function extendLinePoints(a, b, surf) {
  const s = surf || activeDraw();
  const bars = s.bars();
  if (!bars.length) return [a, b].filter(Boolean).map((p) => ({ time: p.time, value: p.price }));
  const x1 = barIndex(a.time, s);
  const x2 = barIndex(b.time, s);
  if (x1 < 0 || x2 < 0 || x1 === x2) {
    return [
      { time: bars[Math.max(0, x1)].time, value: a.price },
      { time: bars[Math.min(bars.length - 1, x1 + 8)].time, value: a.price },
    ];
  }
  return [
    { time: bars[x1].time, value: a.price },
    { time: bars[x2].time, value: b.price },
  ];
}
function softEdgeBundle(a, b, surf) {
  const s = surf || activeDraw();
  const bars = s.bars();
  const core = extendLinePoints(a, b, s);
  if (!bars.length) return { core, ghost: [] };
  const x1 = barIndex(a.time, s);
  const x2 = barIndex(b.time, s);
  if (x1 < 0 || x2 < 0 || x1 === x2) return { core, ghost: [] };
  const lo = Math.min(x1, x2);
  const hi = Math.max(x1, x2);
  const span = Math.max(1, hi - lo);
  const pad = Math.max(3, Math.min(12, Math.round(span * 0.18)));
  const left = Math.max(0, lo - pad);
  const right = Math.min(bars.length - 1, hi + pad);
  const priceAt = (i) => a.price + (b.price - a.price) * ((i - x1) / (x2 - x1));
  return {
    core,
    ghost: [
      { time: bars[left].time, value: priceAt(left) },
      { time: bars[right].time, value: priceAt(right) },
    ],
  };
}
function levelPoints(price, surf) {
  const bars = (surf || activeDraw()).bars();
  if (!bars.length) return [];
  return [
    { time: bars[0].time, value: price },
    { time: bars[bars.length - 1].time, value: price },
  ];
}
function roleColor(role) {
  return role === "resistance" ? DRAW_RES : (role === "support" ? DRAW_SUP : DRAW_TREND);
}
function classifyLevel(price, surf) {
  const last = lastClosePrice(surf);
  if (last == null || price == null) return "resistance";
  return price >= last ? "resistance" : "support";
}
function channelStyleForIndex(index) {
  const i = Math.max(0, Number(index) || 0);
  return {
    color: CHANNEL_COLORS[i % CHANNEL_COLORS.length],
    width: CHANNEL_WIDTHS[i % CHANNEL_WIDTHS.length],
  };
}
function channelCountOf(surf) {
  try {
    return drawingsOf((surf || activeDraw()).ticker()).filter((item) => item && item.type === "channel").length;
  } catch (e) {
    return 0;
  }
}
function ensureChannelStyle(item, index) {
  if (!item) return channelStyleForIndex(index);
  const style = channelStyleForIndex(index);
  if (!item.color) item.color = style.color;
  if (!item.width) item.width = style.width;
  return { color: item.color, width: item.width };
}
function channelGhostColor(color) {
  const hex = String(color || "").replace("#", "");
  if (hex.length !== 6) return "rgba(26,39,68,0.22)";
  const r = parseInt(hex.slice(0, 2), 16);
  const g = parseInt(hex.slice(2, 4), 16);
  const b = parseInt(hex.slice(4, 6), 16);
  return `rgba(${r},${g},${b},0.22)`;
}
function buildChannelDrawing(a, b, c, surf) {
  const baseAtC = linePriceAt(a, b, c.time, surf);
  const offset = c.price - baseAtC;
  const a2 = { time: a.time, price: a.price + offset };
  const b2 = { time: b.time, price: b.price + offset };
  const avg1 = (a.price + b.price) / 2;
  const avg2 = (a2.price + b2.price) / 2;
  const upper = avg2 >= avg1 ? { a: a2, b: b2 } : { a, b };
  const lower = avg2 >= avg1 ? { a, b } : { a: a2, b: b2 };
  const style = channelStyleForIndex(channelCountOf(surf));
  return {
    id: "d" + Date.now() + Math.floor(Math.random() * 1000),
    type: "channel",
    upperA: upper.a,
    upperB: upper.b,
    lowerA: lower.a,
    lowerB: lower.b,
    color: style.color,
    width: style.width,
  };
}
function fibPriceLevels(a, b, ratios) {
  return ratios.map((r) => ({
    ratio: r,
    price: a.price + (b.price - a.price) * r,
  }));
}
function fibProjLevels(a, b, c, ratios) {
  const swing = b.price - a.price;
  return ratios.map((r) => ({
    ratio: r,
    price: c.price + swing * r,
  }));
}
function fibTimeIndexes(a, b, surf, ratios) {
  const i0 = barIndex(a.time, surf);
  const i1 = barIndex(b.time, surf);
  if (i0 < 0 || i1 < 0) return [];
  const span = i1 - i0;
  if (!span) return [];
  const bars = surf.bars();
  if (!bars.length) return [];
  const future = futureSessions(bars[bars.length - 1].time, Math.max(FUTURE_SESSIONS, 40));
  return ratios
    .map((r) => {
      const idx = Math.round(i0 + span * r);
      const time = sessionDateAt(bars, idx, future);
      return { ratio: r, index: idx, time, beyond: idx >= bars.length };
    })
    .filter((row) => row.time);
}
function addLineBag(surf, color, width) {
  if (!surf || !surf.chart) return null;
  const series = surf.chart.addLineSeries({
    color,
    lineWidth: width || 2,
    priceLineVisible: false,
    lastValueVisible: false,
    crosshairMarkerVisible: false,
    autoscaleInfoProvider: () => null,
  });
  surf.bag.push(series);
  return series;
}
function paintChannelEdge(surf, a, b, solidColor, ghostColor, width) {
  const pack = softEdgeBundle(a, b, surf);
  if (pack.ghost && pack.ghost.length >= 2) {
    const ghost = addLineBag(surf, ghostColor, 1);
    if (ghost) {
      ghost.applyOptions({ lineStyle: 2 });
      ghost.setData(pack.ghost);
    }
  }
  const solid = addLineBag(surf, solidColor, width || 2);
  if (solid) solid.setData(pack.core);
}
function paintChannel(surf, item, index) {
  const style = ensureChannelStyle(item, index);
  const ghost = channelGhostColor(style.color);
  paintChannelEdge(surf, item.upperA, item.upperB, style.color, ghost, style.width);
  paintChannelEdge(surf, item.lowerA, item.lowerB, style.color, ghost, style.width);
  const midA = {
    time: item.upperA.time,
    price: (Number(item.upperA.price) + Number(item.lowerA.price)) / 2,
  };
  const midB = {
    time: item.upperB.time,
    price: (Number(item.upperB.price) + Number(item.lowerB.price)) / 2,
  };
  const mid = addLineBag(surf, style.color, Math.max(1, (style.width || 2) - 1));
  if (mid) {
    mid.applyOptions({ lineStyle: 2 });
    mid.setData(extendLinePoints(midA, midB, surf));
  }
}
function paintFibHorizontals(surf, levels) {
  levels.forEach((lvl) => {
    const role = classifyLevel(lvl.price, surf);
    const color = roleColor(role);
    const series = addLineBag(surf, color, lvl.ratio === 0.5 || lvl.ratio === 0.618 || lvl.ratio === 1 ? 2 : 1);
    if (!series) return;
    series.applyOptions({ lineStyle: 2, title: String(lvl.ratio) });
    series.setData(levelPoints(lvl.price, surf));
  });
}
function renderDrawingsOn(surf) {
  if (!surf || !surf.chart || !surf.series) return;
  clearDrawSeriesBag(surf);
  const list = drawingsOf(surf.ticker());
  let channelIndex = 0;
  list.forEach((item) => {
    if (item.type === "trend") {
      const series = addLineBag(surf, DRAW_TREND, 2);
      if (series) series.setData(extendLinePoints(item.a, item.b, surf));
    } else if (item.type === "level") {
      const role = item.role || classifyLevel(item.price, surf);
      item.role = role;
      const series = addLineBag(surf, roleColor(role), 2);
      if (series) {
        series.applyOptions({ lineStyle: 2 });
        series.setData(levelPoints(item.price, surf));
      }
    } else if (item.type === "channel") {
      paintChannel(surf, item, channelIndex);
      channelIndex += 1;
    } else if (item.type === "fibret") {
      paintFibHorizontals(surf, fibPriceLevels(item.a, item.b, FIB_RET_RATIOS));
      const base = addLineBag(surf, DRAW_FIB, 1);
      if (base) {
        base.applyOptions({ lineStyle: 2 });
        base.setData(extendLinePoints(item.a, item.b, surf));
      }
    } else if (item.type === "fibproj") {
      paintFibHorizontals(surf, fibProjLevels(item.a, item.b, item.c, FIB_PROJ_RATIOS));
      const impulse = addLineBag(surf, DRAW_FIB, 1);
      if (impulse) impulse.setData(extendLinePoints(item.a, item.b, surf));
    } else if (item.type === "fibtime") {
      // verticals painted on overlay
    }
  });
}
function renderDrawings() {
  renderDrawingsOn(drawSurface("main"));
  try { renderDrawingsOn(drawSurface("ps")); } catch (e) {}
  paintDrawOverlay();
}
function normalizeDrawTime(raw, surf, x) {
  if (raw != null) {
    if (typeof raw === "string") return raw;
    if (typeof raw === "number" && Number.isFinite(raw)) {
      // unix seconds — rare here; fall through to logical if bars are strings
    }
    if (raw.year && raw.month && raw.day) {
      const mm = String(raw.month).padStart(2, "0");
      const dd = String(raw.day).padStart(2, "0");
      return `${raw.year}-${mm}-${dd}`;
    }
  }
  try {
    const logical = surf.chart.timeScale().coordinateToLogical(x);
    const bars = surf.bars();
    if (logical != null && bars.length) {
      const i = Math.max(0, Math.min(bars.length - 1, Math.round(logical)));
      return bars[i].time;
    }
  } catch (e) {}
  return null;
}
function pointFromEvent(event, surf) {
  const s = surf || activeDraw();
  if (!s.host || !s.series || !s.chart) return null;
  const rect = s.host.getBoundingClientRect();
  const x = event.clientX - rect.left;
  const y = event.clientY - rect.top;
  let timeRaw = null;
  let price = null;
  try { timeRaw = s.chart.timeScale().coordinateToTime(x); } catch (e) {}
  try { price = s.series.coordinateToPrice(y); } catch (e) {}
  const time = normalizeDrawTime(timeRaw, s, x);
  if (time == null || price == null || Number.isNaN(price)) return null;
  return { time, price: Number(price), x, y };
}
function syncDrawOverlaySize(surf) {
  const s = surf || activeDraw();
  const canvas = s.overlay;
  if (!canvas || !s.host) return;
  const w = s.host.clientWidth || 0;
  const h = s.host.clientHeight || 0;
  if (canvas.width !== w) canvas.width = w;
  if (canvas.height !== h) canvas.height = h;
}
function toXY(point, surf) {
  const s = surf || activeDraw();
  if (!point || !s.series || !s.chart) return null;
  let x = null;
  let y = null;
  try { x = s.chart.timeScale().timeToCoordinate(point.time); } catch (e) {}
  try { y = s.series.priceToCoordinate(point.price); } catch (e) {}
  if (x == null || y == null || Number.isNaN(x) || Number.isNaN(y)) return null;
  return { x, y };
}
function paintFibTimeOverlay(ctx, canvas, surf, item) {
  const marks = fibTimeIndexes(item.a, item.b, surf, FIB_TIME_RATIOS);
  marks.forEach((mark) => {
    const xy = toXY({ time: mark.time, price: lastClosePrice(surf) || item.a.price }, surf);
    if (!xy) return;
    ctx.strokeStyle = "rgba(124,58,237,0.45)";
    ctx.lineWidth = mark.ratio === 1 ? 1.5 : 1;
    ctx.setLineDash(mark.ratio === 1 ? [] : [3, 4]);
    ctx.beginPath();
    ctx.moveTo(xy.x, 0);
    ctx.lineTo(xy.x, canvas.height);
    ctx.stroke();
    ctx.setLineDash([]);
    ctx.fillStyle = "rgba(124,58,237,0.75)";
    ctx.font = "10px JetBrains Mono, monospace";
    ctx.fillText(String(mark.ratio), xy.x + 3, 12);
  });
  const a = toXY(item.a, surf);
  const b = toXY(item.b, surf);
  if (a && b) {
    ctx.strokeStyle = DRAW_FIB;
    ctx.lineWidth = 1;
    ctx.setLineDash([4, 3]);
    ctx.beginPath();
    ctx.moveTo(a.x, a.y);
    ctx.lineTo(b.x, b.y);
    ctx.stroke();
    ctx.setLineDash([]);
  }
}
function paintDrawOverlay() {
  ["main", "ps", "chartlab"].forEach((key) => {
    const s = drawSurface(key);
    const canvas = s.overlay;
    if (!canvas) return;
    syncDrawOverlaySize(s);
    const ctx = canvas.getContext("2d");
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    // committed fib-time verticals always visible when overlay is shown
    try {
      drawingsOf(s.ticker()).forEach((item) => {
        if (item.type === "fibtime") paintFibTimeOverlay(ctx, canvas, s, item);
      });
    } catch (e) {}
    try {
      if (structureOverlayOn && key === "main" && window.ChartDrawOverlay && ChartDrawOverlay.paintStructureOnCanvas) {
        const bars = s.bars().slice(-160);
        const pack = window.StructureMarkup
          ? StructureMarkup.compute(bars, { pivots: true, zzPct: 5 })
          : (s.workspace && s.workspace._drawStructurePack) || null;
        if (pack && pack.ok) ChartDrawOverlay.paintStructureOnCanvas(ctx, s, pack, canvas);
      }
      if (labStructureOverlayOn && key === "chartlab" && window.ChartDrawOverlay && ChartDrawOverlay.paintStructureOnCanvas) {
        const bars = s.bars().slice(-160);
        const pack = window.StructureMarkup
          ? StructureMarkup.compute(bars, { pivots: true, zzPct: 5 })
          : null;
        if (pack && pack.ok) ChartDrawOverlay.paintStructureOnCanvas(ctx, s, pack, canvas);
      }
    } catch (e) {}
    if (drawActiveKey !== key) return;
    const draft = drawDraft;
    if (!draft || !draft.points || (!draft.points.length && !draft.hover)) return;
    const pts = draft.points.concat(draft.hover ? [draft.hover] : []).map((p) => toXY(p, s)).filter(Boolean);
    ctx.lineWidth = 1.5;
    ctx.setLineDash([5, 4]);
    if (draft.type === "trend" && pts.length >= 1) {
      ctx.strokeStyle = DRAW_TREND;
      ctx.beginPath();
      ctx.moveTo(pts[0].x, pts[0].y);
      if (pts[1]) ctx.lineTo(pts[1].x, pts[1].y);
      ctx.stroke();
    } else if (draft.type === "level") {
      const pricePt = draft.points[0] || draft.hover;
      const xy = pricePt ? toXY(pricePt, s) : null;
      if (xy) {
        const last = lastClosePrice(s);
        ctx.strokeStyle = (last != null && pricePt.price >= last) ? DRAW_RES : DRAW_SUP;
        ctx.beginPath();
        ctx.moveTo(0, xy.y);
        ctx.lineTo(canvas.width, xy.y);
        ctx.stroke();
      }
    } else if (draft.type === "channel") {
      if (pts.length >= 2) {
        ctx.strokeStyle = "#5C4F38";
        ctx.beginPath();
        ctx.moveTo(pts[0].x, pts[0].y);
        ctx.lineTo(pts[1].x, pts[1].y);
        ctx.stroke();
      }
      const third = draft.points[2] || draft.hover;
      if (draft.points.length >= 2 && third) {
        const built = buildChannelDrawing(draft.points[0], draft.points[1], third, s);
        const up = [toXY(built.upperA, s), toXY(built.upperB, s)].filter(Boolean);
        const dn = [toXY(built.lowerA, s), toXY(built.lowerB, s)].filter(Boolean);
        const midA = toXY({ time: built.upperA.time, price: (built.upperA.price + built.lowerA.price) / 2 }, s);
        const midB = toXY({ time: built.upperB.time, price: (built.upperB.price + built.lowerB.price) / 2 }, s);
        ctx.strokeStyle = built.color || DRAW_TREND;
        ctx.lineWidth = built.width || 2;
        if (up.length === 2) {
          ctx.beginPath();
          ctx.moveTo(up[0].x, up[0].y);
          ctx.lineTo(up[1].x, up[1].y);
          ctx.stroke();
        }
        if (dn.length === 2) {
          ctx.beginPath();
          ctx.moveTo(dn[0].x, dn[0].y);
          ctx.lineTo(dn[1].x, dn[1].y);
          ctx.stroke();
        }
        if (midA && midB) {
          ctx.setLineDash([5, 4]);
          ctx.lineWidth = Math.max(1, (built.width || 2) - 1);
          ctx.beginPath();
          ctx.moveTo(midA.x, midA.y);
          ctx.lineTo(midB.x, midB.y);
          ctx.stroke();
          ctx.setLineDash([5, 4]);
        }
      }
    } else if ((draft.type === "fibret" || draft.type === "fibtime") && pts.length >= 1) {
      ctx.strokeStyle = DRAW_FIB;
      ctx.beginPath();
      ctx.moveTo(pts[0].x, pts[0].y);
      if (pts[1]) ctx.lineTo(pts[1].x, pts[1].y);
      ctx.stroke();
      if (draft.type === "fibret" && pts.length >= 2) {
        const a = draft.points[0];
        const b = draft.points[1] || draft.hover;
        if (a && b) {
          fibPriceLevels(a, b, FIB_RET_RATIOS).forEach((lvl) => {
            const y = toXY({ time: b.time, price: lvl.price }, s);
            if (!y) return;
            ctx.strokeStyle = roleColor(classifyLevel(lvl.price, s));
            ctx.beginPath();
            ctx.moveTo(0, y.y);
            ctx.lineTo(canvas.width, y.y);
            ctx.stroke();
          });
        }
      }
      if (draft.type === "fibtime" && draft.points[0] && (draft.points[1] || draft.hover)) {
        paintFibTimeOverlay(ctx, canvas, s, { a: draft.points[0], b: draft.points[1] || draft.hover });
      }
    } else if (draft.type === "fibproj") {
      ctx.strokeStyle = DRAW_FIB;
      if (pts.length >= 2) {
        ctx.beginPath();
        ctx.moveTo(pts[0].x, pts[0].y);
        ctx.lineTo(pts[1].x, pts[1].y);
        ctx.stroke();
      }
      const c = draft.points[2] || draft.hover;
      if (draft.points.length >= 2 && c) {
        fibProjLevels(draft.points[0], draft.points[1], c, FIB_PROJ_RATIOS).forEach((lvl) => {
          const y = toXY({ time: c.time, price: lvl.price }, s);
          if (!y) return;
          ctx.strokeStyle = roleColor(classifyLevel(lvl.price, s));
          ctx.beginPath();
          ctx.moveTo(0, y.y);
          ctx.lineTo(canvas.width, y.y);
          ctx.stroke();
        });
      }
    }
    pts.forEach((p) => {
      ctx.setLineDash([]);
      ctx.fillStyle = "#1C1915";
      ctx.beginPath();
      ctx.arc(p.x, p.y, 3.5, 0, Math.PI * 2);
      ctx.fill();
    });
  });
  try {
    if (window.GannAnnotations && typeof window.GannAnnotations.repaintCandles === "function") {
      window.GannAnnotations.repaintCandles();
    }
  } catch (e) {}
}
function hitDrawing(pt, surf) {
  if (!pt) return null;
  const s = surf || activeDraw();
  const list = drawingsOf(s.ticker());
  let best = null;
  let bestDist = 12;
  const dist = (a, b) => {
    const pa = toXY(a, s);
    const pb = toXY(b, s);
    if (!pa || !pb) return Infinity;
    const x = pt.x, y = pt.y;
    const x1 = pa.x, y1 = pa.y, x2 = pb.x, y2 = pb.y;
    const dx = x2 - x1, dy = y2 - y1;
    const len2 = dx * dx + dy * dy || 1;
    let t = ((x - x1) * dx + (y - y1) * dy) / len2;
    t = Math.max(0, Math.min(1, t));
    const hx = x1 + t * dx, hy = y1 + t * dy;
    return Math.hypot(x - hx, y - hy);
  };
  list.forEach((item, index) => {
    if (item.type === "trend" || item.type === "fibret" || item.type === "fibtime") {
      const d = dist(item.a, item.b);
      if (d < bestDist) { bestDist = d; best = { index, item, kind: item.type }; }
    } else if (item.type === "level") {
      const y = toXY({ time: pt.time, price: item.price }, s);
      if (y) {
        const d = Math.abs(pt.y - y.y);
        if (d < bestDist) { bestDist = d; best = { index, item, kind: "level" }; }
      }
    } else if (item.type === "channel") {
      const d1 = dist(item.upperA, item.upperB);
      const d2 = dist(item.lowerA, item.lowerB);
      if (d1 < bestDist) { bestDist = d1; best = { index, item, kind: "channel", edge: "upper" }; }
      if (d2 < bestDist) { bestDist = d2; best = { index, item, kind: "channel", edge: "lower" }; }
    } else if (item.type === "fibproj") {
      const d = dist(item.a, item.b);
      if (d < bestDist) { bestDist = d; best = { index, item, kind: "fibproj" }; }
      const dc = toXY(item.c, s);
      if (dc && Math.hypot(pt.x - dc.x, pt.y - dc.y) < bestDist) {
        bestDist = Math.hypot(pt.x - dc.x, pt.y - dc.y);
        best = { index, item, kind: "fibproj", handle: "c" };
      }
    }
  });
  return best;
}
function drawAnnotationHostKey(surf) {
  const s = surf || activeDraw();
  if (s.key === "main") return "candlesMain";
  if (s.key === "chartlab") return "chartLabMain";
  return "";
}
function drawingTs(item) {
  if (!item) return 0;
  if (item.ts != null) return Number(item.ts) || 0;
  const id = String(item.id || "");
  const m = /^d(\d+)$/.exec(id);
  return m ? Number(m[1]) || 0 : 0;
}
function finishDraft() {
  if (!drawDraft) return;
  const s = activeDraw();
  const list = drawingsOf(s.ticker());
  const stamp = Date.now();
  if (drawDraft.type === "trend" && drawDraft.points.length >= 2) {
    list.push({ id: "d" + stamp, ts: stamp, type: "trend", a: drawDraft.points[0], b: drawDraft.points[1] });
  } else if (drawDraft.type === "level" && drawDraft.points.length >= 1) {
    const price = drawDraft.points[0].price;
    list.push({ id: "d" + stamp, ts: stamp, type: "level", price, role: classifyLevel(price, s) });
  } else if (drawDraft.type === "channel" && drawDraft.points.length >= 3) {
    const ch = buildChannelDrawing(drawDraft.points[0], drawDraft.points[1], drawDraft.points[2], s);
    if (ch) { ch.ts = stamp; list.push(ch); }
  } else if (drawDraft.type === "fibret" && drawDraft.points.length >= 2) {
    list.push({ id: "d" + stamp, ts: stamp, type: "fibret", a: drawDraft.points[0], b: drawDraft.points[1] });
  } else if (drawDraft.type === "fibproj" && drawDraft.points.length >= 3) {
    list.push({ id: "d" + stamp, ts: stamp, type: "fibproj", a: drawDraft.points[0], b: drawDraft.points[1], c: drawDraft.points[2] });
  } else if (drawDraft.type === "fibtime" && drawDraft.points.length >= 2) {
    list.push({ id: "d" + stamp, ts: stamp, type: "fibtime", a: drawDraft.points[0], b: drawDraft.points[1] });
  } else {
    return;
  }
  const fibAdded = list.length && list[list.length - 1].type === "fibtime";
  drawDraft = null;
  saveDrawings();
  renderDrawings();
  updateDrawHint();
  if (fibAdded) {
    try {
      const bars = s.bars();
      syncFutureWhitespace(bars);
      applyCandleViewport(bars);
    } catch (e) {}
  }
}
function onDrawPointerDown(event) {
  if (!DRAW_MODES.has(interactMode)) return;
  const key = event.currentTarget && event.currentTarget.id === "psDrawOverlay" ? "ps" : "main";
  setDrawActive(key);
  const s = activeDraw();
  const pt = pointFromEvent(event, s);
  if (!pt) return;
  event.preventDefault();
  if (interactMode === "move") {
    const hit = hitDrawing(pt, s);
    if (!hit) return;
    if (event.detail === 2) {
      drawingsOf(s.ticker()).splice(hit.index, 1);
      saveDrawings();
      renderDrawings();
      return;
    }
    drawDrag = { hit, start: pt, snapshot: JSON.parse(JSON.stringify(hit.item)), surface: key };
    return;
  }
  if (!drawDraft || drawDraft.type !== interactMode) {
    drawDraft = { type: interactMode, points: [pt], hover: null };
  } else {
    drawDraft.points.push(pt);
    drawDraft.hover = null;
  }
  paintDrawOverlay();
  if (interactMode === "level" && drawDraft.points.length >= 1) finishDraft();
  else if ((interactMode === "trend" || interactMode === "fibret" || interactMode === "fibtime") && drawDraft.points.length >= 2) finishDraft();
  else if ((interactMode === "channel" || interactMode === "fibproj") && drawDraft.points.length >= 3) finishDraft();
  else updateDrawHint();
}
function onDrawPointerMove(event) {
  if (!DRAW_MODES.has(interactMode)) return;
  const key = event.currentTarget && event.currentTarget.id === "psDrawOverlay" ? "ps" : "main";
  if (!drawDrag) setDrawActive(key);
  const s = activeDraw();
  const pt = pointFromEvent(event, s);
  if (!pt) return;
  if (interactMode === "move" && drawDrag) {
    const dxPrice = pt.price - drawDrag.start.price;
    const item = drawDrag.hit.item;
    const snap = drawDrag.snapshot;
    const bars = s.bars();
    const shiftPoint = (p) => {
      const i0 = barIndex(p.time, s);
      const i1 = barIndex(pt.time, s);
      const iStart = barIndex(drawDrag.start.time, s);
      const shift = i1 - iStart;
      const ni = Math.max(0, Math.min(bars.length - 1, i0 + shift));
      return { time: bars[ni].time, price: p.price + dxPrice };
    };
    if (item.type === "trend" || item.type === "fibret" || item.type === "fibtime") {
      item.a = shiftPoint(snap.a);
      item.b = shiftPoint(snap.b);
    } else if (item.type === "level") {
      item.price = pt.price;
      item.role = classifyLevel(item.price, s);
    } else if (item.type === "channel") {
      item.upperA = shiftPoint(snap.upperA);
      item.upperB = shiftPoint(snap.upperB);
      item.lowerA = shiftPoint(snap.lowerA);
      item.lowerB = shiftPoint(snap.lowerB);
    } else if (item.type === "fibproj") {
      item.a = shiftPoint(snap.a);
      item.b = shiftPoint(snap.b);
      item.c = shiftPoint(snap.c);
    }
    renderDrawings();
    return;
  }
  if (!drawDraft) {
    if (interactMode === "level") {
      drawDraft = { type: "level", points: [], hover: pt };
      paintDrawOverlay();
      drawDraft = null;
    }
    return;
  }
  drawDraft.hover = pt;
  paintDrawOverlay();
}
function onDrawPointerUp() {
  if (drawDrag) {
    drawDrag = null;
    saveDrawings();
    renderDrawings();
  }
}
function clearAnnosForActive() {
  const hostKey = drawAnnotationHostKey();
  if (hostKey && window.GannAnnotations && typeof GannAnnotations.clearForHost === "function") {
    GannAnnotations.clearForHost(hostKey);
  }
}
function clearDrawingsForActive() {
  const s = activeDraw();
  drawingsByTicker[s.ticker() || ""] = [];
  drawDraft = null;
  clearAnnosForActive();
  saveDrawings();
  renderDrawings();
}
function popLastDrawingForActive() {
  const s = activeDraw();
  const ticker = s.ticker() || "";
  const list = drawingsOf(ticker);
  const hostKey = drawAnnotationHostKey(s);
  const lastDraw = list.length ? list[list.length - 1] : null;
  const drawTs = drawingTs(lastDraw);
  const annoPeek = hostKey && window.GannAnnotations && GannAnnotations.peekLastForHost
    ? GannAnnotations.peekLastForHost(hostKey)
    : null;
  const annoTs = annoPeek ? Number(annoPeek.ts) || 0 : 0;
  if (annoTs > drawTs && window.GannAnnotations && GannAnnotations.popLastForHost) {
    GannAnnotations.popLastForHost(hostKey);
    drawDraft = null;
    renderDrawings();
    return true;
  }
  if (!list.length) {
    drawDraft = null;
    renderDrawings();
    return false;
  }
  list.pop();
  drawDraft = null;
  saveDrawings();
  renderDrawings();
  return true;
}
let labStructureOverlayOn = false;
function refreshLabStructureOverlay() {
  const labWs = document.getElementById("chartLabWorkspace");
  if (!labWs || !labStructureOverlayOn || !window.StructureMarkup) {
    if (labWs) labWs._drawStructureOn = false;
    try { paintDrawOverlay(); } catch (e) {}
    return;
  }
  const s = drawSurface("chartlab");
  const bars = (s.bars && s.bars()) || [];
  const pack = StructureMarkup.compute(bars.slice(-160), { pivots: true, zzPct: 5 });
  labWs._drawStructurePack = pack;
  labWs._drawStructureOn = true;
  try { paintDrawOverlay(); } catch (e) {}
}
(function bindDrawOverlay() {
  ["drawOverlay", "psDrawOverlay", "chartLabDrawOverlay"].forEach((id) => {
    const canvas = document.getElementById(id);
    if (!canvas || canvas.dataset.bound) return;
    canvas.dataset.bound = "1";
    canvas.addEventListener("pointerdown", onDrawPointerDown);
    canvas.addEventListener("pointermove", onDrawPointerMove);
  });
  window.addEventListener("pointerup", onDrawPointerUp);
  const undoBtn = document.getElementById("btnDrawUndo");
  if (undoBtn) {
    undoBtn.addEventListener("click", () => {
      setDrawActive("main");
      popLastDrawingForActive();
    });
  }
  const clearAnnosBtn = document.getElementById("btnClearAnnos");
  if (clearAnnosBtn) {
    clearAnnosBtn.addEventListener("click", () => {
      setDrawActive("main");
      clearAnnosForActive();
      renderDrawings();
    });
  }
  const clearBtn = document.getElementById("btnClearDraw");
  if (clearBtn) {
    clearBtn.addEventListener("click", () => {
      setDrawActive("main");
      clearDrawingsForActive();
    });
  }
  const undoPs = document.getElementById("btnPsDrawUndo");
  if (undoPs) {
    undoPs.addEventListener("click", () => {
      setDrawActive("ps");
      popLastDrawingForActive();
    });
  }
  const clearPs = document.getElementById("btnPsClearDraw");
  if (clearPs) {
    clearPs.addEventListener("click", () => {
      setDrawActive("ps");
      clearDrawingsForActive();
    });
  }
  const undoLab = document.getElementById("btnChartLabDrawUndo");
  if (undoLab) {
    undoLab.addEventListener("click", () => {
      setDrawActive("chartlab");
      popLastDrawingForActive();
    });
  }
  const clearLab = document.getElementById("btnChartLabClearDraw");
  if (clearLab) {
    clearLab.addEventListener("click", () => {
      setDrawActive("chartlab");
      clearDrawingsForActive();
    });
  }
  const radarNewsBtn = document.getElementById("btnToggleRadarNews");
  if (radarNewsBtn) {
    radarNewsBtn.addEventListener("click", () => setRadarNewsHidden(!radarNewsHidden));
    syncRadarNewsUi();
  }
  const structOvBtn = document.getElementById("btnStructureOverlay");
  if (structOvBtn) {
    try {
      structureOverlayOn = localStorage.getItem("terminalStructureOverlay") === "1";
    } catch (e) { structureOverlayOn = false; }
    structOvBtn.classList.toggle("active", structureOverlayOn);
    structOvBtn.addEventListener("click", () => {
      structureOverlayOn = !structureOverlayOn;
      structOvBtn.classList.toggle("active", structureOverlayOn);
      try { localStorage.setItem("terminalStructureOverlay", structureOverlayOn ? "1" : "0"); } catch (e) {}
      refreshStructureOverlay();
    });
  }
  const labStructBtn = document.getElementById("btnLabStructureOverlay");
  if (labStructBtn) {
    labStructBtn.addEventListener("click", () => {
      labStructureOverlayOn = !labStructureOverlayOn;
      labStructBtn.classList.toggle("active", labStructureOverlayOn);
      refreshLabStructureOverlay();
    });
  }
  updateDrawHint();
})();
function formatCandleDate(iso) {
  if (!iso || typeof iso !== "string") return "—";
  const m = iso.match(/^(\d{4})-(\d{2})-(\d{2})/);
  if (!m) return iso;
  return m[3] + "." + m[2] + "." + m[1];
}
function refreshHeadBadges(ticker, bars) {
  const label = document.getElementById("chartTickerLabel");
  if (label) {
    const weekly = chartUsesWeeklyBars();
    label.textContent = (ticker || "—") + (weekly ? " · W1" : "");
  }
  const lastEl = document.getElementById("badgeLastCandleVal");
  const builtEl = document.getElementById("badgeBuiltAtVal");
  if (builtEl) builtEl.textContent = DATA.built_at_label || DATA.built_at || "—";
  if (!lastEl) return;
  if (!bars || !bars.length) {
    lastEl.textContent = ticker === "RGBITR10Y" ? "нет OHLC RGBITR10Y" : "—";
    return;
  }
  const last = bars[bars.length - 1];
  lastEl.textContent = formatCandleDate(last.time) + " (Закрытие: " + fmt(last.close, 2) + (ticker === "RGBITR10Y" ? ")" : " ₽)");
}

function isRgb10yStudy(ticker) {
  return ticker === "RGBITR10Y";
}

function syncStudyDockFromFlags() {
  const dock = document.getElementById("studyIndDock");
  if (!dock) return;
  dock.querySelectorAll("input[data-study-ind]").forEach((el) => {
    const key = el.getAttribute("data-study-ind");
    if (key === "donch") el.checked = !!donchOn;
    if (key === "hill") el.checked = !!hillOn;
    if (key === "fair") el.checked = !!fairOn;
  });
}

function bindStudyDockOnce() {
  const dock = document.getElementById("studyIndDock");
  if (!dock || dock.dataset.bound) return;
  dock.dataset.bound = "1";
  dock.addEventListener("change", (ev) => {
    const el = ev.target.closest("input[data-study-ind]");
    if (!el) return;
    const key = el.getAttribute("data-study-ind");
    const on = !!el.checked;
    if (key === "donch") {
      donchOn = on;
      const btn = document.getElementById("btnDonch");
      if (btn) btn.classList.toggle("active", on);
      if (on) enablePctRPane();
    } else if (key === "hill") {
      hillOn = on;
      const btn = document.getElementById("btnHill");
      if (btn) btn.classList.toggle("active", on);
    } else if (key === "fair") {
      fairOn = on;
      fairMode = "cum";
      const btn = document.getElementById("btnFair");
      if (btn) btn.classList.toggle("active", on);
      if (fairModeEl) {
        fairModeEl.style.display = on ? "flex" : "none";
        fairModeEl.querySelectorAll("button[data-fair]").forEach((b) => {
          b.classList.toggle("active", b.getAttribute("data-fair") === "cum");
        });
      }
    }
    refreshActiveBadges();
    if (currentTicker) showTicker(currentTicker);
  });
}

function updateStudyChrome(ticker, bars) {
  const ws = document.getElementById("chartWorkspace");
  const emptyEl = document.getElementById("studyEmpty");
  const ohlcBar = document.getElementById("studyOhlcBar");
  const scale = document.getElementById("studyScaleLabels");
  bindStudyDockOnce();
  const study = isRgb10yStudy(ticker);
  if (ws) {
    ws.classList.toggle("study-rgb10y", study);
    ws.classList.toggle("is-empty", study && (!bars || !bars.length));
  }
  try {
    const paper = study
      ? "#ececec"
      : (getComputedStyle(root).getPropertyValue("--chart-bg").trim() || "#FCF8E3");
    const ink = getComputedStyle(root).getPropertyValue("--chart-text").trim() || "#1C1915";
    const grid = study
      ? "rgba(120,120,120,0.28)"
      : (getComputedStyle(root).getPropertyValue("--chart-grid").trim() || "rgba(160,125,58,0.35)");
    priceChart.applyOptions({
      layout: { background: { color: paper }, textColor: ink },
      grid: { vertLines: { color: grid }, horzLines: { color: grid } },
      rightPriceScale: { visible: true },
      leftPriceScale: { visible: false },
    });
  } catch (e) {}
  if (!study) {
    if (emptyEl) emptyEl.style.display = "";
    return;
  }
  syncStudyDockFromFlags();
  if (emptyEl) {
    emptyEl.textContent = "нет OHLC RGBITR10Y";
  }
  if (!bars || !bars.length) {
    if (ohlcBar) {
      const name = document.getElementById("studyName");
      const tf = document.getElementById("studyTf");
      const txt = document.getElementById("studyOhlcText");
      const chg = document.getElementById("studyChg");
      if (name) name.textContent = "RGBITR10Y · Индекс МосБиржи гос. облигаций 10Y";
      if (tf) tf.textContent = "D1 · вся история";
      if (txt) txt.textContent = "нет OHLC RGBITR10Y";
      if (chg) { chg.textContent = ""; chg.className = "chg"; }
    }
    if (scale) {
      const lastLbl = document.getElementById("studyLastLbl");
      const hiLbl = document.getElementById("studyHighLbl");
      const loLbl = document.getElementById("studyLowLbl");
      if (lastLbl) lastLbl.textContent = "Last —";
      if (hiLbl) hiLbl.textContent = "High —";
      if (loLbl) loLbl.textContent = "Low —";
    }
    return;
  }
  const last = bars[bars.length - 1];
  const prev = bars.length > 1 ? bars[bars.length - 2] : null;
  let hi = -Infinity;
  let lo = Infinity;
  bars.forEach((b) => {
    if (b.high > hi) hi = b.high;
    if (b.low < lo) lo = b.low;
  });
  const delta = prev ? last.close - prev.close : 0;
  const pct = prev && prev.close ? (100 * delta) / prev.close : 0;
  const name = document.getElementById("studyName");
  const tf = document.getElementById("studyTf");
  const txt = document.getElementById("studyOhlcText");
  const chg = document.getElementById("studyChg");
  if (name) name.textContent = "RGBITR10Y · Индекс МосБиржи гос. облигаций 10Y";
  if (tf) tf.textContent = "D1 · " + bars[0].time.slice(0, 4) + "→" + last.time.slice(0, 4);
  if (txt) {
    txt.textContent = last.time + "  O " + fmt(last.open, 2)
      + "  H " + fmt(last.high, 2)
      + "  L " + fmt(last.low, 2)
      + "  C " + fmt(last.close, 2);
  }
  if (chg) {
    const sign = delta > 0 ? "+" : "";
    chg.textContent = sign + fmt(delta, 2) + " (" + sign + fmt(pct, 2) + "%)";
    chg.className = "chg " + (delta > 0 ? "up" : (delta < 0 ? "down" : ""));
  }
  const lastLbl = document.getElementById("studyLastLbl");
  const hiLbl = document.getElementById("studyHighLbl");
  const loLbl = document.getElementById("studyLowLbl");
  if (lastLbl) lastLbl.textContent = "Last " + fmt(last.close, 2);
  if (hiLbl) hiLbl.textContent = "High " + fmt(hi, 2);
  if (loLbl) loLbl.textContent = "Low " + fmt(lo, 2);
}
const OPT_BOOK = {
  IMOEX: { board: "ROPD", title: "Индекс МосБиржи", codes: "IMOEX / MX" },
  GAZP: { board: "ROPD", title: "Газпром", codes: "GAZP" },
  TATN: { board: "ROPD", title: "Татнефть", codes: "TATN" },
  GLDRUBF: { board: "ROPD", title: "Золото", codes: "GOLD / GLDRUBF" },
  SLVRUBF: { board: "ROPD", title: "Серебро", codes: "SILV / SLVRUBF" },
  USDRUBF: { board: "ROPD", title: "Доллар США", codes: "Si / USDRUBF" },
  CNYRUBF: { board: "ROPD", title: "Юань", codes: "CR / CNYRUBF" },
  BR: { board: "ROPD", title: "Нефть Brent", codes: "BR" },
};
function optionsBookLabel(ticker) {
  const book = OPT_BOOK[ticker];
  if (!book) return { hasBook: false, title: "Опционы MOEX: для тикера [" + ticker + "] опционной книги нет", hint: "на выбранный актив нет листинга опционов" };
  return {
    hasBook: true,
    title: "Опционы MOEX (" + book.board + "): " + book.title + " [" + book.codes + "] — Put/Call Ratio",
    hint: "базовый актив " + book.codes + " · прокси PCR по потоку дня",
  };
}
const kennedySummaryEl = document.getElementById("kennedySummary");
const kennedyStatusEl = document.getElementById("kennedyStatus");
const donchStatusEl = document.getElementById("donchStatus");
const pctRStatusEl = document.getElementById("pctRStatus");
const rsiStochStatusEl = document.getElementById("rsiStochStatus");
const rsxStatusEl = document.getElementById("rsxStatus");
const madhStatusEl = document.getElementById("madhStatus");
const haStatusEl = document.getElementById("haStatus");
const hillStatusEl = document.getElementById("hillStatus");
const fairStatusEl = document.getElementById("fairStatus");
const plummerStatusEl = document.getElementById("plummerStatus");
const fairModeEl = document.getElementById("fairMode");
const pctRBox = document.getElementById("pctRBox");
const pctRChartEl = document.getElementById("pctRChart");
const pctRChart20El = document.getElementById("pctRChart20");
const rsiStochBox = document.getElementById("rsiStochBox");
const rsiStochChartEl = document.getElementById("rsiStochChart");
const rsxBox = document.getElementById("rsxBox");
const rsxChartEl = document.getElementById("rsxChart");
const madhBox = document.getElementById("madhBox");
const madhChartEl = document.getElementById("madhChart");
const haBox = document.getElementById("haBox");
const haChartEl = document.getElementById("haChart");
let haChart = null;
let haCandleSeries = null;
let haEmaCloseLine = null;
let haEmaOpenLine = null;
let rsxChart = null;
let rsxLine = null;
let rsxBreakHist = null;
let madhChart = null;
let madhLine = null;
let madhZeroLine = null;
let madhSegSeries = [];
let rsxLevel50 = null;
let pctRChart = null;
let pctRHist = null;
let pctRSmaLine = null;
let pctRLevel80 = null;
let pctRLevel50 = null;
let pctRLevel20 = null;
let pctRChart20 = null;
let pctRHist20 = null;
let pctRSma20 = null;
let pctRLevel80b = null;
let pctRLevel50b = null;
let pctRLevel20b = null;
let macdChart = null;
let macdLineSeries = null;
let macdSignalSeries = null;
let macdHistSeries = null;
let kennedyAdChart = null;
let kennedyAdLine = null;
let kennedyAdSma10 = null;
let kennedyAdBbUp = null;
let kennedyAdBbDn = null;
function enablePctRPane() {
  pctROn = true;
  pctRFastOn = true;
  const btn = document.getElementById("btnPctR");
  if (btn) btn.classList.add("active");
}
function enableDonchianChannel() {
  donchOn = true;
  const btn = document.getElementById("btnDonch");
  if (btn) btn.classList.add("active");
  enablePctRPane();
}
let rsiStochChart = null;
let rsiStochMain = null;
let rsiStochSec = null;
let rsiStochThird = null;
let rsiStochLvlA = null;
let rsiStochLvlB = null;
let rsiStochLvlC = null;
let rsiZoneBullHi = null;
let rsiZoneBullLo = null;
let rsiZoneBearHi = null;
let rsiZoneBearLo = null;
function clearKennedyStrategyUi() {
  document.querySelectorAll("#kennedyStrategies [data-ken-strategy]").forEach((el) => el.classList.remove("active"));
}
function setKennedyStrategy(next) {
  if (kennedyStrategy === next) {
    kennedyStrategy = "";
    clearKennedyStrategyUi();
    if (currentTicker) showTicker(currentTicker);
    return;
  }
  kennedyOn = false;
  kennedyWeeklyOn = false;
  kennedyStrategy = next;
  if (next === "rsi_stoch") { rsiStochOn = true; rsiStochMode = "rsi"; }
  if (next === "macd") { rsiStochOn = true; rsiStochMode = "stoch"; }
  if (next === "candlesticks") { pctROn = true; pctRFastOn = true; }
  document.querySelectorAll("#kennedyStrategies [data-ken-strategy]").forEach((el) => {
    el.classList.toggle("active", el.getAttribute("data-ken-strategy") === next);
  });
  ["btnKennedy", "btnKennedyWeekly"].forEach((id) => {
    const el = document.getElementById(id);
    if (el) el.classList.remove("active");
  });
  syncStudyDockFromFlags();
  if (currentTicker) showTicker(currentTicker);
}
function clearGenesisKennedyIfActive() {
  if (!kennedyStrategy) return;
  kennedyStrategy = "";
  clearKennedyStrategyUi();
}
const kennedyStrategiesEl = document.getElementById("kennedyStrategies");
if (kennedyStrategiesEl) {
  kennedyStrategiesEl.addEventListener("click", (ev) => {
    const btn = ev.target.closest("[data-ken-strategy]");
    if (!btn) return;
    setKennedyStrategy(btn.getAttribute("data-ken-strategy"));
  });
}
document.getElementById("btnKennedy").addEventListener("click", () => {
  clearGenesisKennedyIfActive();
  kennedyOn = !kennedyOn;
  if (kennedyOn) {
    kennedyWeeklyOn = false;
    const w = document.getElementById("btnKennedyWeekly");
    if (w) w.classList.remove("active");
  }
  document.getElementById("btnKennedy").classList.toggle("active", kennedyOn);
  if (kennedyOn) enableDonchianChannel();
  syncStudyDockFromFlags();
  if (currentTicker) showTicker(currentTicker);
});
document.getElementById("btnKennedyWeekly").addEventListener("click", () => {
  clearGenesisKennedyIfActive();
  kennedyWeeklyOn = !kennedyWeeklyOn;
  if (kennedyWeeklyOn) {
    kennedyOn = false;
    rsiStochOn = true;
    rsiStochMode = "rsi";
    document.getElementById("btnKennedy").classList.remove("active");
    document.getElementById("btnRsiStoch").classList.add("active");
  }
  document.getElementById("btnKennedyWeekly").classList.toggle("active", kennedyWeeklyOn);
  syncStudyDockFromFlags();
  if (currentTicker) showTicker(currentTicker);
});
document.getElementById("btnDonch").addEventListener("click", () => {
  donchOn = !donchOn;
  document.getElementById("btnDonch").classList.toggle("active", donchOn);
  syncStudyDockFromFlags();
  if (currentTicker) showTicker(currentTicker);
});
document.getElementById("btnPctR").addEventListener("click", () => {
  pctROn = !pctROn;
  pctRFastOn = true;
  document.getElementById("btnPctR").classList.toggle("active", pctROn);
  if (currentTicker) showTicker(currentTicker);
});
document.getElementById("btnVolRoc").addEventListener("click", () => {
  volRocOn = !volRocOn;
  document.getElementById("btnVolRoc").classList.toggle("active", volRocOn);
  if (currentTicker) showTicker(currentTicker);
});
const btnObv = document.getElementById("btnObv");
if (btnObv) btnObv.addEventListener("click", () => {
  obvOn = !obvOn;
  btnObv.classList.toggle("active", obvOn);
  if (currentTicker) showTicker(currentTicker);
});
const kennedyObvEl = document.getElementById("kennedyObvFilter");
if (kennedyObvEl) kennedyObvEl.addEventListener("change", () => {
  kennedyObvFilter = !!kennedyObvEl.checked;
  if (currentTicker && kennedyOn) showTicker(currentTicker);
});
const btnWyckoff = document.getElementById("btnWyckoff");
if (btnWyckoff) btnWyckoff.addEventListener("click", () => {
  wyckoffOn = !wyckoffOn;
  if (window.Wyckoff && Wyckoff.setOn) Wyckoff.setOn(wyckoffOn);
  btnWyckoff.classList.toggle("active", wyckoffOn);
  if (wyckoffOn) activeStrategy = "wyckoff";
  else if (activeStrategy === "wyckoff") activeStrategy = "";
  document.querySelectorAll("#strategyBar button[data-strategy]").forEach((el) => {
    el.classList.toggle("active", el.getAttribute("data-strategy") === activeStrategy);
  });
  if (currentTicker) showTicker(currentTicker);
});
function readVolRocInputs() {
  const rocEl = document.getElementById("volRocPeriod");
  const smaEl = document.getElementById("volSmaPeriod");
  const buckEl = document.getElementById("volBuckets");
  const tiltEl = document.getElementById("volTilt");
  const widthEl = document.getElementById("volWidth");
  const vaEl = document.getElementById("volVaPct");
  const splitEl = document.getElementById("volSplit");
  const vwapEl = document.getElementById("volVwap");
  const rocN = rocEl ? Number(rocEl.value) : volRocPeriod;
  const smaN = smaEl ? Number(smaEl.value) : volSmaPeriod;
  const buckN = buckEl ? Number(buckEl.value) : volBuckets;
  const tiltN = tiltEl ? Number(tiltEl.value) : volTilt;
  const widthN = widthEl ? Number(widthEl.value) : volWidth;
  const vaN = vaEl ? Number(vaEl.value) : volVaPct * 100;
  if (Number.isFinite(rocN) && rocN >= 1) volRocPeriod = Math.min(250, Math.floor(rocN));
  if (Number.isFinite(smaN) && smaN >= 1) volSmaPeriod = Math.min(250, Math.floor(smaN));
  if (Number.isFinite(buckN) && buckN >= 8) volBuckets = Math.min(80, Math.floor(buckN));
  if (Number.isFinite(tiltN)) volTilt = Math.max(-1.5, Math.min(1.5, tiltN));
  if (Number.isFinite(widthN)) volWidth = Math.max(0.25, Math.min(1, widthN));
  if (Number.isFinite(vaN)) volVaPct = Math.max(0.5, Math.min(0.95, vaN / 100));
  volSplit = !!(splitEl && splitEl.checked);
  volVwapOn = !!(vwapEl && vwapEl.checked);
  if (rocEl) rocEl.value = String(volRocPeriod);
  if (smaEl) smaEl.value = String(volSmaPeriod);
  if (buckEl) buckEl.value = String(volBuckets);
  if (tiltEl) tiltEl.value = String(volTilt);
  if (widthEl) widthEl.value = String(volWidth);
  if (vaEl) vaEl.value = String(Math.round(volVaPct * 100));
}
["volRocPeriod", "volSmaPeriod", "volBuckets", "volTilt", "volWidth", "volVaPct", "volSplit", "volVwap"].forEach((id) => {
  const el = document.getElementById(id);
  if (!el) return;
  el.addEventListener("change", () => {
    readVolRocInputs();
    if (volRocOn && currentTicker) applyVolRocPanel(chartBars(currentTicker));
    if (obvOn && currentTicker) applyObvPanel(chartBars(currentTicker));
  });
});
document.getElementById("btnRsiStoch").addEventListener("click", () => {
  rsiStochOn = !rsiStochOn;
  document.getElementById("btnRsiStoch").classList.toggle("active", rsiStochOn);
  if (currentTicker) showTicker(currentTicker);
});
document.getElementById("btnRsx").addEventListener("click", () => {
  rsxOn = !rsxOn;
  document.getElementById("btnRsx").classList.toggle("active", rsxOn);
  if (currentTicker) showTicker(currentTicker);
});
document.getElementById("btnMadh").addEventListener("click", () => {
  madhOn = !madhOn;
  document.getElementById("btnMadh").classList.toggle("active", madhOn);
  if (currentTicker) showTicker(currentTicker);
});
document.getElementById("btnHa").addEventListener("click", () => {
  haOn = !haOn;
  document.getElementById("btnHa").classList.toggle("active", haOn);
  if (currentTicker) showTicker(currentTicker);
});
document.getElementById("btnHill").addEventListener("click", () => {
  hillOn = !hillOn;
  document.getElementById("btnHill").classList.toggle("active", hillOn);
  syncStudyDockFromFlags();
  if (currentTicker) showTicker(currentTicker);
});
document.getElementById("btnFair").addEventListener("click", () => {
  fairOn = !fairOn;
  document.getElementById("btnFair").classList.toggle("active", fairOn);
  fairModeEl.style.display = fairOn ? "flex" : "none";
  syncStudyDockFromFlags();
  if (currentTicker) showTicker(currentTicker);
});
document.getElementById("btnPlummer").addEventListener("click", () => {
  plummerOn = !plummerOn;
  document.getElementById("btnPlummer").classList.toggle("active", plummerOn);
  if (currentTicker) showTicker(currentTicker);
});
document.getElementById("btnPlummer618").addEventListener("click", () => {
  plummer618On = !plummer618On;
  if (plummer618On) plummerOn = true;
  document.getElementById("btnPlummer618").classList.toggle("active", plummer618On);
  document.getElementById("btnPlummer").classList.toggle("active", plummerOn);
  if (currentTicker) showTicker(currentTicker);
});
document.getElementById("btnGann9").addEventListener("click", () => {
  gann9On = !gann9On;
  document.getElementById("btnGann9").classList.toggle("active", gann9On);
  if (currentTicker) showTicker(currentTicker);
});
document.getElementById("btnGann18").addEventListener("click", () => {
  gann18On = !gann18On;
  document.getElementById("btnGann18").classList.toggle("active", gann18On);
  if (currentTicker) showTicker(currentTicker);
});
document.getElementById("btnBoroden").addEventListener("click", () => {
  borodenOn = !borodenOn;
  document.getElementById("btnBoroden").classList.toggle("active", borodenOn);
  if (currentTicker) showTicker(currentTicker);
});
document.getElementById("btnElliott").addEventListener("click", () => {
  elliottOn = !elliottOn;
  document.getElementById("btnElliott").classList.toggle("active", elliottOn);
  if (currentTicker) showTicker(currentTicker);
});
document.getElementById("btnOpt").addEventListener("click", () => {
  optOn = !optOn;
  document.getElementById("btnOpt").classList.toggle("active", optOn);
  if (currentTicker) showTicker(currentTicker);
});
document.getElementById("fairMode").addEventListener("click", (event) => {
  const btn = event.target.closest("button[data-fair]");
  if (!btn) return;
  fairMode = btn.getAttribute("data-fair") === "sma20" ? "sma20" : "cum";
  document.querySelectorAll("#fairMode button").forEach((el) => el.classList.toggle("active", el === btn));
  if (fairOn && currentTicker) showTicker(currentTicker);
});
document.getElementById("rsiStochMode").addEventListener("click", (event) => {
  const btn = event.target.closest("button[data-pane]");
  if (!btn) return;
  rsiStochMode = btn.getAttribute("data-pane") === "stoch" ? "stoch" : "rsi";
  document.querySelectorAll("#rsiStochMode button").forEach((el) => el.classList.toggle("active", el === btn));
  document.getElementById("rsiStochTitle").textContent = rsiStochMode === "rsi"
    ? "Панель RSI (14 / SMA9 / EMA45)"
    : "Панель Stochastic (8, 5, 3)";
  if (rsiStochOn && currentTicker) applyRsiStochPanel(chartBars(currentTicker));
});
function clearAllIndicators() {
  kennedyOn = false;
  kennedyWeeklyOn = false;
  kennedyStrategy = "";
  clearKennedyStrategyUi();
  donchOn = false;
  pctROn = false;
  pctRFastOn = true;
  volRocOn = false;
  wyckoffOn = false;
  if (window.Wyckoff && Wyckoff.setOn) Wyckoff.setOn(false);
  rsiStochOn = false;
  rsxOn = false;
  madhOn = false;
  haOn = false;
  hillOn = false;
  fairOn = false;
  plummerOn = false;
  plummer618On = false;
  gann9On = false;
  gann18On = false;
  gannSwingOn = false;
  gannFanOn = false;
  gannBoxOn = false;
  borodenOn = false;
  borodenEmaOn = false;
  cciOn = false;
  elliottOn = false;
  optOn = false;
  activeStrategy = "";
  document.querySelectorAll("#strategyBar button[data-strategy]").forEach((el) => el.classList.remove("active"));
  const card = document.getElementById("strategyCard");
  if (card) { card.classList.remove("is-on"); card.innerHTML = ""; }
  ["btnKennedy","btnKennedyWeekly","btnDonch","btnPctR","btnVolRoc","btnWyckoff","btnRsiStoch","btnRsx","btnMadh","btnHa","btnHill","btnFair","btnPlummer","btnPlummer618","btnGann9","btnGann18","btnGannSwing","btnGannFan","btnGannBox","btnBoroden","btnBorodenEma","btnCci","btnElliott","btnOpt","btnLeiBasement","btnMacroLei","btnOnlineRecursion","btnPhaseTrail","btnZoneClusters","btnRangeOsc"].forEach((id) => {
    const el = document.getElementById(id);
    if (el) el.classList.remove("active");
  });
  if (fairModeEl) fairModeEl.style.display = "none";
  clearTrackedPriceLines();
  clearIndicatorOverlays();
  try { if (typeof priceSeries.setMarkers === "function") priceSeries.setMarkers([]); } catch (e) {}
  [optBox, pctRBox, document.getElementById("macdBox"), document.getElementById("kennedyAdBox"), volRocBox, rsiStochBox, rsxBox, madhBox, haBox, document.getElementById("cciBox"), document.getElementById("leiBox"), document.getElementById("orBox"), document.getElementById("ptBox"), document.getElementById("zcBox"), document.getElementById("roBox"), document.getElementById("wyckoffVolBox")].forEach((box) => { if (box) box.style.display = "none"; });
  ["btnMacroLei", "btnLeiBasement"].forEach((id) => {
    const el = document.getElementById(id);
    if (el) el.classList.remove("active");
  });
  if (window.MacroRadar && MacroRadar.syncCandleOverlay) MacroRadar.syncCandleOverlay(false);
  if (window.OnlineRecursion && OnlineRecursion.setOn) OnlineRecursion.setOn(false);
  if (window.PhaseTrail && PhaseTrail.setOn) PhaseTrail.setOn(false);
  if (window.ZoneClusters && ZoneClusters.setOn) ZoneClusters.setOn(false);
  if (window.RangeOscillator && RangeOscillator.setOn) RangeOscillator.setOn(false);
  if (window.VolTerrain && VolTerrain.clear) VolTerrain.clear();
  if (window.Rowland && Rowland.close) Rowland.close();
  if (window.Pivots && Pivots.close) Pivots.close();
  if (typeof parkSentimentHub === "function") parkSentimentHub("home");
  restorePriceLeftScale();
  syncBasementVisibility();
  refreshActiveBadges();
  if (explainBoard) explainBoard.style.display = "none";
  if (currentTicker) showTicker(currentTicker);
  else if (priceSeries) {
    try { priceSeries.setMarkers([]); } catch (e) {}
  }
}
document.getElementById("btnClearModes").addEventListener("click", (event) => {
  event.preventDefault();
  event.stopPropagation();
  clearAllIndicators();
});

function sma(values, period) {
  const out = new Array(values.length).fill(null);
  let sum = 0;
  for (let i = 0; i < values.length; i++) {
    const v = values[i];
    if (v == null || Number.isNaN(v)) { sum = 0; continue; }
    sum += v;
    if (i >= period) {
      const old = values[i - period];
      if (old != null) sum -= old;
    }
    if (i >= period - 1) {
      let ok = true;
      for (let j = i - period + 1; j <= i; j++) if (values[j] == null) { ok = false; break; }
      out[i] = ok ? sum / period : null;
    }
  }
  return out;
}

/** Rate of Change, %: 100 * (close / close[n] - 1). */
function rocSeries(values, period) {
  const out = new Array(values.length).fill(null);
  const n = Math.max(1, Math.floor(period || 1));
  for (let i = n; i < values.length; i++) {
    const cur = values[i];
    const prev = values[i - n];
    if (cur == null || prev == null || !Number.isFinite(cur) || !Number.isFinite(prev) || prev === 0) continue;
    out[i] = 100 * (cur / prev - 1);
  }
  return out;
}

function ema(values, period) {
  const out = new Array(values.length).fill(null);
  const k = 2 / (period + 1);
  let prev = null;
  for (let i = 0; i < values.length; i++) {
    const v = values[i];
    if (v == null || Number.isNaN(v)) continue;
    if (prev == null) {
      if (i < period - 1) continue;
      let sum = 0;
      let ok = true;
      for (let j = i - period + 1; j <= i; j++) {
        if (values[j] == null) { ok = false; break; }
        sum += values[j];
      }
      if (!ok) continue;
      prev = sum / period;
      out[i] = prev;
      continue;
    }
    prev = v * k + prev * (1 - k);
    out[i] = prev;
  }
  return out;
}

function heikinAshi(bars) {
  const ha = [];
  for (let i = 0; i < bars.length; i++) {
    const b = bars[i];
    const haClose = (b.open + b.high + b.low + b.close) / 4;
    const haOpen = i === 0 ? (b.open + b.close) / 2 : (ha[i - 1].open + ha[i - 1].close) / 2;
    ha.push({
      time: b.time,
      open: haOpen,
      close: haClose,
      high: Math.max(b.high, haOpen, haClose),
      low: Math.min(b.low, haOpen, haClose),
    });
  }
  return ha;
}

function jurikRsx(closes, length = 14) {
  // Порт Pine: Jurik RSX — ход, сила, слом (length=14, source=close).
  const n = closes.length;
  const out = new Array(n).fill(null);
  if (n < 2) return out;
  const f18 = 3.0 / (length + 2.0);
  const f20 = 1.0 - f18;
  let f28 = 0.0, f30 = 0.0, f38 = 0.0, f40 = 0.0, f48 = 0.0, f50 = 0.0;
  let f58 = 0.0, f60 = 0.0, f68 = 0.0, f70 = 0.0, f78 = 0.0, f80 = 0.0;
  let f8Prev = 100.0 * closes[0];
  for (let i = 1; i < n; i++) {
    const src = closes[i];
    if (src == null || Number.isNaN(src) || f8Prev == null || Number.isNaN(f8Prev)) {
      if (src != null && !Number.isNaN(src)) f8Prev = 100.0 * src;
      continue;
    }
    const f8 = 100.0 * src;
    const v8 = f8 - f8Prev;
    f28 = f28 * f20 + f18 * v8;
    f30 = f18 * f28 + f20 * f30;
    const vC = 1.5 * f28 - 0.5 * f30;
    f38 = f38 * f20 + f18 * vC;
    f40 = f18 * f38 + f20 * f40;
    const v10 = 1.5 * f38 - 0.5 * f40;
    f48 = f48 * f20 + f18 * v10;
    f50 = f18 * f48 + f20 * f50;
    const v14 = 1.5 * f48 - 0.5 * f50;
    f58 = f58 * f20 + f18 * Math.abs(v8);
    f60 = f18 * f58 + f20 * f60;
    const v18 = 1.5 * f58 - 0.5 * f60;
    f68 = f68 * f20 + f18 * v18;
    f70 = f18 * f68 + f20 * f70;
    const v1C = 1.5 * f68 - 0.5 * f70;
    f78 = f78 * f20 + f18 * v1C;
    f80 = f18 * f78 + f20 * f80;
    const v20 = 1.5 * f78 - 0.5 * f80;
    let raw = v20 === 0.0 ? 50.0 : (v14 / v20 + 1.0) * 50.0;
    if (raw > 100.0) raw = 100.0;
    if (raw < 0.0) raw = 0.0;
    out[i] = raw;
    f8Prev = f8;
  }
  const warm = Math.min(length, n);
  for (let i = 0; i < warm; i++) out[i] = null;
  return out;
}

function rsiWilder(closes, period = 14) {
  const out = new Array(closes.length).fill(null);
  if (closes.length <= period) return out;
  let avgGain = 0;
  let avgLoss = 0;
  for (let i = 1; i <= period; i++) {
    const ch = closes[i] - closes[i - 1];
    if (ch >= 0) avgGain += ch; else avgLoss -= ch;
  }
  avgGain /= period;
  avgLoss /= period;
  out[period] = avgLoss === 0 ? 100 : 100 - (100 / (1 + avgGain / avgLoss));
  for (let i = period + 1; i < closes.length; i++) {
    const ch = closes[i] - closes[i - 1];
    const gain = ch > 0 ? ch : 0;
    const loss = ch < 0 ? -ch : 0;
    avgGain = (avgGain * (period - 1) + gain) / period;
    avgLoss = (avgLoss * (period - 1) + loss) / period;
    out[i] = avgLoss === 0 ? 100 : 100 - (100 / (1 + avgGain / avgLoss));
  }
  return out;
}

function computeObvSeries(bars) {
  const obv = new Array(bars.length).fill(0);
  for (let i = 1; i < bars.length; i++) {
    const c0 = bars[i - 1].close;
    const c1 = bars[i].close;
    const vol = bars[i].volume != null ? Number(bars[i].volume) : 0;
    if (c1 > c0) obv[i] = obv[i - 1] + vol;
    else if (c1 < c0) obv[i] = obv[i - 1] - vol;
    else obv[i] = obv[i - 1];
  }
  return { obv, obvSma20: sma(obv, 20) };
}

function computeAtrWilder(bars, period = 14) {
  const atr = new Array(bars.length).fill(null);
  const atrPct = new Array(bars.length).fill(null);
  if (bars.length <= period) return { atr, atrPct };
  const tr = bars.map((b, i) => {
    if (i === 0) return b.high - b.low;
    const pc = bars[i - 1].close;
    return Math.max(b.high - b.low, Math.abs(b.high - pc), Math.abs(b.low - pc));
  });
  let prev = tr.slice(1, period + 1).reduce((a, b) => a + b, 0) / period;
  atr[period] = prev;
  for (let i = period + 1; i < bars.length; i++) {
    prev = (prev * (period - 1) + tr[i]) / period;
    atr[i] = prev;
  }
  for (let i = 0; i < bars.length; i++) {
    if (atr[i] != null && bars[i].close) atrPct[i] = (atr[i] / bars[i].close) * 100;
  }
  return { atr, atrPct };
}

function stochastic(bars, kPeriod = 8, kSmooth = 5, dPeriod = 3) {
  const rawK = bars.map((_, i) => {
    if (i < kPeriod - 1) return null;
    let hi = -Infinity, lo = Infinity;
    for (let j = i - kPeriod + 1; j <= i; j++) {
      hi = Math.max(hi, bars[j].high);
      lo = Math.min(lo, bars[j].low);
    }
    if (hi === lo) return 50;
    return 100 * ((bars[i].close - lo) / (hi - lo));
  });
  const k = sma(rawK, kSmooth);
  const d = sma(k, dPeriod);
  return { k, d };
}

function linePoints(bars, values) {
  const out = [];
  for (let i = 0; i < bars.length; i++) {
    if (values[i] == null || Number.isNaN(values[i])) continue;
    out.push({ time: bars[i].time, value: values[i] });
  }
  return out;
}
function paneAxisPoints(bars, values) {
  // Один слот на каждую свечу и на правое будущее поле: логический индекс = индекс свечи.
  const out = [];
  for (let i = 0; i < (bars || []).length; i++) {
    const v = values ? values[i] : null;
    if (v == null || Number.isNaN(v)) out.push({ time: bars[i].time });
    else out.push({ time: bars[i].time, value: v });
  }
  if (bars && bars.length) {
    futureSessions(bars[bars.length - 1].time, futurePadCount()).forEach((time) => out.push({ time }));
  }
  return out;
}
function basementPaneHeight() {
  return fullscreenOn ? 160 : 152;
}

function trueRange(bars) {
  const out = new Array(bars.length).fill(null);
  for (let i = 0; i < bars.length; i++) {
    const hi = bars[i].high;
    const lo = bars[i].low;
    if (i === 0) {
      out[i] = hi - lo;
      continue;
    }
    const prevClose = bars[i - 1].close;
    out[i] = Math.max(hi - lo, Math.abs(hi - prevClose), Math.abs(lo - prevClose));
  }
  return out;
}

function rma(values, period) {
  const out = new Array(values.length).fill(null);
  let prev = null;
  let seed = 0;
  let count = 0;
  for (let i = 0; i < values.length; i++) {
    const v = values[i];
    if (v == null || Number.isNaN(v)) continue;
    if (prev == null) {
      seed += v;
      count += 1;
      if (count < period) continue;
      prev = seed / period;
      out[i] = prev;
      continue;
    }
    prev = (prev * (period - 1) + v) / period;
    out[i] = prev;
  }
  return out;
}

function computePlummer(bars, len = 34) {
  const hlc3 = bars.map((b) => (b.high + b.low + b.close) / 3);
  const basis = ema(hlc3, len);
  const vibUnit = rma(trueRange(bars), len);
  const band = (mult) => basis.map((v, i) => (v == null || vibUnit[i] == null ? null : v + vibUnit[i] * mult));
  const upper618 = band(0.618);
  const lower618 = band(-0.618);
  const upper1 = band(1);
  const lower1 = band(-1);
  const upper1618 = band(1.618);
  const lower1618 = band(-1.618);
  let last = bars.length - 1;
  while (last >= 0 && (basis[last] == null || vibUnit[last] == null)) last -= 1;
  let pulsePhase = "нет данных";
  if (last >= 0) {
    const b = bars[last];
    if (b.high >= upper1618[last]) pulsePhase = "Ф3 кульминация у +1.618";
    else if (b.low <= lower1618[last]) pulsePhase = "Ф3 кульминация у −1.618";
    else if (b.close >= upper1[last]) pulsePhase = "Нормальная пульсация выше +1.00";
    else if (b.close <= lower1[last]) pulsePhase = "Нормальная пульсация ниже −1.00";
    else pulsePhase = "Цена у оси равновесия";
  }
  return {
    basis, vibUnit, upper618, lower618, upper1, lower1, upper1618, lower1618,
    status: {
      len,
      vibUnit: last >= 0 ? vibUnit[last] : null,
      basis: last >= 0 ? basis[last] : null,
      upper1: last >= 0 ? upper1[last] : null,
      lower1: last >= 0 ? lower1[last] : null,
      upper1618: last >= 0 ? upper1618[last] : null,
      lower1618: last >= 0 ? lower1618[last] : null,
      pulsePhase,
      close: last >= 0 ? bars[last].close : null,
      time: last >= 0 ? bars[last].time : null,
    },
  };
}

function plummerImpulse(bars, pack) {
  const swings = swing2(bars);
  const fallback = Math.max(0, bars.length - 34);
  const lastSwing = swings.length ? swings[swings.length - 1] : { index: fallback, kind: "L", time: bars[fallback].time, price: bars[fallback].low };
  const from = Math.max(0, Math.min(bars.length - 1, lastSwing.index));
  const up = lastSwing.kind === "L";
  let extreme = from;
  let pullback = -1;
  let f2 = -1;
  for (let i = from + 1; i < bars.length; i++) {
    if (up) {
      if (bars[i].high >= bars[extreme].high) extreme = i;
      if (pullback < 0 && i >= from + 2 && bars[i].low < bars[i - 1].low && bars[i].low < bars[i - 2].low && bars[extreme].high > bars[from].high) pullback = i;
      else if (pullback >= 0 && f2 < 0 && bars[i].close > bars[pullback].high) f2 = i;
    } else {
      if (bars[i].low <= bars[extreme].low) extreme = i;
      if (pullback < 0 && i >= from + 2 && bars[i].high > bars[i - 1].high && bars[i].high > bars[i - 2].high && bars[extreme].low < bars[from].low) pullback = i;
      else if (pullback >= 0 && f2 < 0 && bars[i].close < bars[pullback].low) f2 = i;
    }
  }
  if (f2 < 0) f2 = pullback >= 0 ? pullback : Math.min(bars.length - 1, from + Math.max(1, Math.round((bars.length - 1 - from) / 3)));
  let f3 = -1;
  for (let i = from; i < bars.length; i++) {
    if (!pack || pack.upper1618[i] == null) continue;
    if (up && bars[i].high >= pack.upper1618[i]) { f3 = i; break; }
    if (!up && bars[i].low <= pack.lower1618[i]) { f3 = i; break; }
  }
  if (f3 < 0) f3 = extreme;
  if (f2 <= from) f2 = Math.min(bars.length - 1, from + 1);
  if (f3 <= f2) f3 = Math.min(bars.length - 1, Math.max(f2 + 1, extreme));
  const phases = [
    { id: "Ф1", title: "Шок / Зарождение", index: from },
    { id: "Ф2", title: "Признание / Ускорение", index: f2 },
    { id: "Ф3", title: "Кульминация / Эйфория", index: f3 },
  ].map((row) => ({ ...row, time: bars[Math.min(bars.length - 1, row.index)].time }));
  return { swing: lastSwing, phases };
}

function plummerReversal(bars, pack) {
  const rsi = rsiWilder(bars.map((b) => b.close), 14);
  const st = stochastic(bars, 8, 5, 3);
  let climax = null;
  for (let i = Math.max(1, bars.length - 55); i < bars.length; i++) {
    if (pack.upper1618[i] == null) continue;
    if (bars[i].high >= pack.upper1618[i]) climax = { index: i, side: "up" };
    if (bars[i].low <= pack.lower1618[i]) climax = { index: i, side: "down" };
  }
  if (!climax) return null;
  let returned = false;
  for (let i = climax.index; i < bars.length; i++) {
    if (pack.upper1618[i] == null || pack.lower1618[i] == null) continue;
    if (climax.side === "up" && bars[i].close < pack.upper1618[i]) returned = true;
    if (climax.side === "down" && bars[i].close > pack.lower1618[i]) returned = true;
  }
  const i = bars.length - 1;
  const inside = pack.upper1618[i] != null && pack.lower1618[i] != null
    && bars[i].close < pack.upper1618[i] && bars[i].close > pack.lower1618[i];
  if (!returned || !inside) return null;
  let diverged = false;
  if (climax.side === "up") {
    const nearHigh = bars[i].high >= bars[climax.index].high * 0.995 || bars[i].close >= bars[climax.index].close * 0.99;
    diverged = nearHigh && (
      (rsi[i] != null && rsi[climax.index] != null && rsi[i] < rsi[climax.index])
      || (st.k[i] != null && st.k[climax.index] != null && st.k[i] < st.k[climax.index])
    );
  } else {
    const nearLow = bars[i].low <= bars[climax.index].low * 1.005 || bars[i].close <= bars[climax.index].close * 1.01;
    diverged = nearLow && (
      (rsi[i] != null && rsi[climax.index] != null && rsi[i] > rsi[climax.index])
      || (st.k[i] != null && st.k[climax.index] != null && st.k[i] > st.k[climax.index])
    );
  }
  if (!diverged) return null;
  const axis = pack.basis[i];
  const opposite = climax.side === "up" ? pack.lower1[i] : pack.upper1[i];
  return {
    side: climax.side,
    time: bars[climax.index].time,
    axis,
    opposite,
    diverged,
    text: climax.side === "up" ? "Разворот после кульминации вверх" : "Разворот после кульминации вниз",
  };
}

function applyPlummer(bars, eventMarkers) {
  plummerStatusEl.innerHTML = "";
  if (!plummerOn || !bars.length) return eventMarkers;
  const pack = computePlummer(bars, 34);
  const navy = "rgba(29, 62, 110, 0.55)";
  const blue = "rgba(47, 111, 237, 0.45)";
  const red = "rgba(166, 38, 38, 0.5)";
  const green = "rgba(27, 107, 58, 0.5)";
  const thin = (color) => priceChart.addLineSeries({
    color, lineWidth: 1, priceLineVisible: false, lastValueVisible: false, crosshairMarkerVisible: false,
  });
  plummerSeries.basis = thin(navy);
  plummerSeries.upperIn = thin(blue);
  plummerSeries.lowerIn = thin(blue);
  plummerSeries.upperEx = thin(red);
  plummerSeries.lowerEx = thin(green);
  plummerSeries.basis.setData(linePoints(bars, pack.basis));
  plummerSeries.upperIn.setData(linePoints(bars, pack.upper1));
  plummerSeries.lowerIn.setData(linePoints(bars, pack.lower1));
  plummerSeries.upperEx.setData(linePoints(bars, pack.upper1618));
  plummerSeries.lowerEx.setData(linePoints(bars, pack.lower1618));
  if (plummer618On) {
    plummerSeries.fillInnerHi = thin("rgba(138, 90, 18, 0.35)");
    plummerSeries.fillInnerLo = thin("rgba(138, 90, 18, 0.35)");
    plummerSeries.fillInnerHi.setData(linePoints(bars, pack.upper618));
    plummerSeries.fillInnerLo.setData(linePoints(bars, pack.lower618));
  }
  const future = futureSessions(bars[bars.length - 1].time, Math.max(futurePadCount(), 90));
  const visibleFuture = future.slice(0, futurePadCount());
  const last = bars.length - 1;
  lastPlummerBand = null;
  if (visibleFuture.length && pack.status.basis != null && pack.status.vibUnit != null) {
    const slope = last > 0 && pack.basis[last - 1] != null ? (pack.basis[last] - pack.basis[last - 1]) : 0;
    const ratios = [
      { mult: 0, color: navy },
      { mult: 1, color: blue },
      { mult: -1, color: blue },
      { mult: 1.618, color: red },
      { mult: -1.618, color: green },
    ];
    if (plummer618On) ratios.push({ mult: 0.618, color: "rgba(138, 90, 18, 0.35)" }, { mult: -0.618, color: "rgba(138, 90, 18, 0.35)" });
    ratios.forEach((row) => {
      const data = [{ time: bars[last].time, value: pack.status.basis + pack.status.vibUnit * row.mult }];
      visibleFuture.forEach((time, step) => {
        data.push({ time, value: pack.status.basis + slope * (step + 1) + pack.status.vibUnit * row.mult });
      });
      const series = priceChart.addLineSeries({
        color: row.color, lineWidth: 1, lineStyle: 2,
        lastValueVisible: false, priceLineVisible: false,
      });
      series.setData(data);
      plummerProjSeries.lines.push(series);
    });
  }
  let anchor = Math.max(0, last - 21);
  for (let i = last; i >= 0; i--) {
    if (pack.upper1618[i] == null) continue;
    if (bars[i].high >= pack.upper1618[i] || bars[i].low <= pack.lower1618[i]) { anchor = i; break; }
  }
  [13, 21, 34, 55, 89].forEach((n) => {
    const date = sessionDateAt(bars, anchor + n, future);
    if (!date) return;
    if (date <= bars[last].time) {
      if (!bars.some((bar) => bar.time === date)) return;
    } else if (visibleFuture.indexOf(date) < 0) return;
    const band = windowBand(bars);
    const mark = drawTimeWindow(bars, date, band.lo, band.hi, "rgba(29,62,110,0.55)", n + "д");
    if (mark) plummerProjSeries.lines.push(mark);
    if (date > bars[last].time) rememberWindow(date, pack.status.basis, "Пламмер " + n + "д");
  });
  const impulse = plummerImpulse(bars, pack);
  const reversal = plummerReversal(bars, pack);
  const markers = impulse.phases.map((phase) => ({
    time: phase.time,
    position: "aboveBar",
    color: "#1D3E6E",
    shape: "circle",
    text: phase.id + " " + phase.title.split(" / ")[0],
  }));
  if (reversal && reversal.axis > 0) {
    const times = chartTimes(bars);
    const axisLine = levelLine(times, reversal.axis, "#1D3E6E", 1, 2);
    axisLine.applyOptions({ lastValueVisible: false });
    plummerProjSeries.lines.push(axisLine);
    if (reversal.opposite > 0) {
      const opp = levelLine(times, reversal.opposite, "#8A5A12", 1, 2);
      opp.applyOptions({ lastValueVisible: false });
      plummerProjSeries.lines.push(opp);
    }
    markers.push({
      time: bars[last].time,
      position: reversal.side === "up" ? "aboveBar" : "belowBar",
      color: "#8A5A12",
      shape: "square",
      text: "Цель",
    });
  }
  const st = pack.status;
  plummerStatusEl.innerHTML = `
    <h3 style="font-size:13px;margin:12px 0 6px">Канал вибрации Тони Пламмера</h3>
    <p class="hint">Ось равновесия, нормальная пульсация ±1.00 и кульминация ±1.618. Полоса ±0.618 включается вручную. Проекция канала — 30 сессий.</p>
    <div class="scroll"><table class="grid">
      <tr><th>Параметр</th><th>Статус</th></tr>
      <tr><td>Ось равновесия</td><td class="mono">${fmt(st.basis, 4)}</td></tr>
      <tr><td>±1.00</td><td class="mono">${fmt(st.upper1, 4)} / ${fmt(st.lower1, 4)}</td></tr>
      <tr><td>±1.618</td><td class="mono">${fmt(st.upper1618, 4)} / ${fmt(st.lower1618, 4)}</td></tr>
      <tr><td>Фаза</td><td><strong>${esc(st.pulsePhase)}</strong></td></tr>
      <tr><td>Разворот</td><td>${reversal ? esc(reversal.text) : "паттерн истощения не собран"}</td></tr>
    </table></div>`;
  return eventMarkers.concat(markers).sort((a, b) => String(a.time).localeCompare(String(b.time)));
}

function clearIndicatorOverlays() {
  Object.keys(kennedySeries).forEach((key) => {
    if (kennedySeries[key]) {
      try { priceChart.removeSeries(kennedySeries[key]); } catch (e) {}
      kennedySeries[key] = null;
    }
  });
  Object.keys(kennedyMacdPriceSeries).forEach((key) => {
    if (kennedyMacdPriceSeries[key]) {
      try { priceChart.removeSeries(kennedyMacdPriceSeries[key]); } catch (e) {}
      kennedyMacdPriceSeries[key] = null;
    }
  });
  Object.keys(donchSeries).forEach((key) => {
    if (donchSeries[key]) {
      try { priceChart.removeSeries(donchSeries[key]); } catch (e) {}
      donchSeries[key] = null;
    }
  });
  Object.keys(fairSeries).forEach((key) => {
    if (fairSeries[key]) {
      try { priceChart.removeSeries(fairSeries[key]); } catch (e) {}
      fairSeries[key] = null;
    }
  });
  if (hillSeries.sma5) {
    try { priceChart.removeSeries(hillSeries.sma5); } catch (e) {}
    hillSeries.sma5 = null;
  }
  if (hillSeries.sma200) {
    try { priceChart.removeSeries(hillSeries.sma200); } catch (e) {}
    hillSeries.sma200 = null;
  }
  (hillSeries.clouds || []).forEach((series) => {
    try { priceChart.removeSeries(series); } catch (e) {}
  });
  hillSeries.clouds = [];
  clearHillBand();
  Object.keys(plummerSeries).forEach((key) => {
    if (plummerSeries[key]) {
      try { priceChart.removeSeries(plummerSeries[key]); } catch (e) {}
      plummerSeries[key] = null;
    }
  });
  (gann9Series.lines || []).forEach((series) => { try { priceChart.removeSeries(series); } catch (e) {} });
  gann9Series.lines = [];
  (gann18Series.lines || []).forEach((series) => { try { priceChart.removeSeries(series); } catch (e) {} });
  gann18Series.lines = [];
  ["gannSwingSeries", "gannFanSeries", "gannBoxSeries"].forEach((name) => {
    const bag = name === "gannSwingSeries" ? gannSwingSeries : (name === "gannFanSeries" ? gannFanSeries : gannBoxSeries);
    (bag.lines || []).forEach((series) => { try { priceChart.removeSeries(series); } catch (e) {} });
    bag.lines = [];
  });
  ["ema8", "ema34"].forEach((key) => {
    if (borodenEmaSeries[key]) {
      try { priceChart.removeSeries(borodenEmaSeries[key]); } catch (e) {}
      borodenEmaSeries[key] = null;
    }
  });
  (borodenSeries.clusters || []).forEach((series) => { try { priceChart.removeSeries(series); } catch (e) {} });
  (borodenSeries.swings || []).forEach((series) => { try { priceChart.removeSeries(series); } catch (e) {} });
  (borodenSeries.timeMarks || []).forEach((series) => { try { priceChart.removeSeries(series); } catch (e) {} });
  (borodenSeries.targets || []).forEach((series) => { try { priceChart.removeSeries(series); } catch (e) {} });
  (plummerProjSeries.lines || []).forEach((series) => { try { priceChart.removeSeries(series); } catch (e) {} });
  borodenSeries.clusters = [];
  borodenSeries.swings = [];
  borodenSeries.timeMarks = [];
  borodenSeries.targets = [];
  plummerProjSeries.lines = [];
  lastFutureWindows = [];
  lastBorodenTargets = [];
  lastPlummerBand = null;
  (elliottSeries.lines || []).forEach((series) => { try { priceChart.removeSeries(series); } catch (e) {} });
  elliottSeries.lines = [];
  elliottSeries.labels = [];
  clearTrackedPriceLines();
  try { if (typeof priceSeries.setMarkers === "function") priceSeries.setMarkers([]); } catch (e) {}
  explainBoard.style.display = "none";
  kennedySummaryEl.innerHTML = "";
  kennedyStatusEl.innerHTML = "";
  donchStatusEl.innerHTML = "";
  pctRStatusEl.innerHTML = "";
  rsiStochStatusEl.innerHTML = "";
  rsxStatusEl.innerHTML = "";
  if (madhStatusEl) madhStatusEl.innerHTML = "";
  haStatusEl.innerHTML = "";
  hillStatusEl.innerHTML = "";
  fairStatusEl.innerHTML = "";
  plummerStatusEl.innerHTML = "";
  if (gannStatusEl) gannStatusEl.innerHTML = "";
  const gannCard = document.getElementById("gann9Card");
  if (gannCard && !gann9On) { gannCard.classList.remove("is-on"); gannCard.innerHTML = ""; }
  if (borodenStatusEl) borodenStatusEl.innerHTML = "";
  if (elliottStatusEl) elliottStatusEl.innerHTML = "";
  if (optStatusEl) optStatusEl.innerHTML = "";
  haBox.classList.remove("ha-bull", "ha-bear");
  fairModeEl.style.display = fairOn ? "flex" : "none";
  syncBasementVisibility();
}
function syncBasementVisibility() {
  const pairs = [
    ["pctRBox", () => !!pctROn || kennedyStrategy === "candlesticks"],
    ["macdBox", () => kennedyStrategy === "macd"],
    ["kennedyAdBox", () => kennedyStrategy === "candlesticks"],
    ["rsiStochBox", () => !!rsiStochOn || kennedyWeeklyOn || kennedyStrategy === "rsi_stoch" || kennedyStrategy === "macd"],
    ["rsxBox", () => !!rsxOn],
    ["madhBox", () => !!madhOn],
    ["haBox", () => !!haOn],
    ["cciBox", () => !!cciOn],
    ["optBox", () => !!optOn && optionsBookLabel(currentTicker).hasBook],
    ["volRocBox", () => !!volRocOn],
    ["wyckoffVolBox", () => !!wyckoffOn],
    ["leiBox", () => !!(window.MacroRadar && MacroRadar.isLeiPaneOn && MacroRadar.isLeiPaneOn())],
    ["orBox", () => !!(window.OnlineRecursion && OnlineRecursion.isOn && OnlineRecursion.isOn())],
    ["ptBox", () => !!(window.PhaseTrail && PhaseTrail.isOn && PhaseTrail.isOn())],
    ["zcBox", () => !!(window.ZoneClusters && ZoneClusters.isOn && ZoneClusters.isOn())],
    ["roBox", () => !!(window.RangeOscillator && RangeOscillator.isOn && RangeOscillator.isOn())],
  ];
  pairs.forEach(([id, onFn]) => {
    const el = document.getElementById(id);
    if (!el) return;
    el.style.display = onFn() ? "block" : "none";
  });
  const gannCard = document.getElementById("gann9Card");
  if (gannCard && !gann9On) {
    gannCard.classList.remove("is-on");
    gannCard.style.display = "none";
  }
  if (lowerEl) {
    lowerEl.classList.add("is-empty");
    lowerEl.style.display = "none";
  }
}
window.syncBasementVisibility = syncBasementVisibility;

function refreshExplainVisibility() {
  const any = anyIndicatorOn();
  explainBoard.style.display = any ? "block" : "none";
  const titles = MODE_BADGES.filter((row) => row[1]()).map((row) => row[2]);
  explainTitle.textContent = titles.length ? ("Пояснения · " + titles.join(" · ")) : "Пояснения · индикаторы";
  refreshActiveBadges();
}

function renderKennedySummary(bars) {
  kennedySummaryEl.innerHTML = "";
  if (!bars.length || !anyIndicatorOn()) return;
  if (renderKennedyWeeklySummary(bars)) return;
  const trend = computeKennedy(bars);
  const donch = computeDonch(bars);
  const pr5 = percentR(bars, 5);
  const pr20 = percentR(bars, 20);
  const last = bars.length - 1;
  let active = "нет";
  if (trend && trend.status && trend.status.signal && trend.status.signal !== "Ожидание") active = "Trend: " + trend.status.signal;
  if (donch && donch.signals.length) {
    const lastSig = donch.signals[donch.signals.length - 1];
    if (lastSig.index >= last - 3) active = lastSig.side;
  }
  const maTrend = trend ? trend.status.maTrend : "нет";
  const posPct = donch ? donch.status.posPct : null;
  const zone = donch ? donch.status.zone : "нет";
  kennedySummaryEl.innerHTML = `
    <h3 style="font-size:13px;margin:0 0 6px">Сводка статуса · ${esc(currentTicker)}</h3>
    <div class="scroll"><table class="grid">
      <tr><th>Параметр</th><th>Значение</th></tr>
      <tr><td>Тренд МА</td><td class="${maTrend === "Бычий" ? "up" : (maTrend === "Медвежий" ? "down" : "flat")}">${esc(maTrend)}</td></tr>
      <tr><td>Позиция в Donchian %</td><td class="mono">${fmt(posPct, 1)}% · ${esc(zone)}</td></tr>
      <tr><td>%R(5) / %R(20)</td><td class="mono">${fmt(pr5[last], 2)} / ${fmt(pr20[last], 2)}</td></tr>
      <tr><td>Активный сигнал</td><td><strong>${esc(active)}</strong></td></tr>
    </table></div>`;
}

function ensureRsiStochChart() {
  if (rsiStochChart) return;
  rsiStochChart = LightweightCharts.createChart(rsiStochChartEl, Object.assign(chartBase(basementPaneHeight()), {
    height: basementPaneHeight(),
    rightPriceScale: {
      borderColor: getComputedStyle(root).getPropertyValue("--rule").trim() || "#B89856",
      scaleMargins: { top: 0.08, bottom: 0.08 },
    },
  }));
  const zoneArea = (top, bottom) => rsiStochChart.addAreaSeries({
    lineColor: "rgba(0,0,0,0)",
    topColor: top,
    bottomColor: bottom,
    lineWidth: 1,
    priceLineVisible: false,
    lastValueVisible: false,
    crosshairMarkerVisible: false,
  });
  // Сначала медвежий коридор 20–60, затем бычий 40–80, маски снизу отсекают заливку.
  rsiZoneBearHi = zoneArea("rgba(166, 38, 38, 0.16)", "rgba(166, 38, 38, 0.16)");
  rsiZoneBearLo = zoneArea("rgba(252, 248, 227, 1)", "rgba(252, 248, 227, 1)");
  rsiZoneBullHi = zoneArea("rgba(29, 62, 110, 0.16)", "rgba(29, 62, 110, 0.16)");
  rsiZoneBullLo = zoneArea("rgba(252, 248, 227, 1)", "rgba(252, 248, 227, 1)");
  rsiStochMain = rsiStochChart.addLineSeries({
    color: getComputedStyle(root).getPropertyValue("--blue").trim() || "#1D3E6E",
    lineWidth: 2,
    priceLineVisible: false,
  });
  rsiStochSec = rsiStochChart.addLineSeries({
    color: "#1C1915",
    lineWidth: 1,
    priceLineVisible: false,
  });
  rsiStochThird = rsiStochChart.addLineSeries({
    color: "#1C1915",
    lineWidth: 3,
    priceLineVisible: false,
  });
  const dash = () => rsiStochChart.addLineSeries({
    color: getComputedStyle(root).getPropertyValue("--muted").trim() || "#5C4F38",
    lineWidth: 1,
    lineStyle: 2,
    lastValueVisible: false,
    priceLineVisible: false,
    crosshairMarkerVisible: false,
  });
  rsiStochLvlA = dash();
  rsiStochLvlB = dash();
  rsiStochLvlC = dash();
  bindRangeSync(rsiStochChart); bindCrosshairSync(rsiStochChart);
  try { rsiStochChart.applyOptions(interactionOptions(interactMode === "magnifier")); } catch (e) {}
}

function applyRsiStochPanel(bars) {
  rsiStochStatusEl.innerHTML = "";
  const rsiPaneOn = rsiStochOn || kennedyWeeklyOn || kennedyStrategy === "rsi_stoch" || kennedyStrategy === "macd";
  if (!rsiPaneOn || !bars.length) {
    rsiStochBox.style.display = "none";
    return;
  }
  rsiStochBox.style.display = "block";
  ensureRsiStochChart();
  const blue = getComputedStyle(root).getPropertyValue("--blue").trim() || "#1D3E6E";
  const ink = getComputedStyle(root).getPropertyValue("--ink").trim() || "#1C1915";
  const muted = getComputedStyle(root).getPropertyValue("--muted").trim() || "#5C4F38";
  const paper = getComputedStyle(root).getPropertyValue("--chart-bg").trim() || getComputedStyle(root).getPropertyValue("--card").trim() || "#FCF8E3";
  rsiStochChart.applyOptions(Object.assign(chartBase(basementPaneHeight()), { height: basementPaneHeight() }));
  rsiStochMain.applyOptions({ color: blue, lineWidth: 2 });
  rsiStochSec.applyOptions({ color: ink, lineWidth: 1 });
  rsiStochThird.applyOptions({ color: ink, lineWidth: 3 });
  [rsiStochLvlA, rsiStochLvlB, rsiStochLvlC].forEach((series) => series.applyOptions({ color: muted, lineStyle: 2 }));
  rsiZoneBearHi.applyOptions({ topColor: "rgba(166, 38, 38, 0.16)", bottomColor: "rgba(166, 38, 38, 0.16)", lineColor: "rgba(0,0,0,0)" });
  rsiZoneBullHi.applyOptions({ topColor: "rgba(29, 62, 110, 0.16)", bottomColor: "rgba(29, 62, 110, 0.16)", lineColor: "rgba(0,0,0,0)" });
  rsiZoneBearLo.applyOptions({ topColor: paper, bottomColor: paper, lineColor: "rgba(0,0,0,0)" });
  rsiZoneBullLo.applyOptions({ topColor: paper, bottomColor: paper, lineColor: "rgba(0,0,0,0)" });
  const closes = bars.map((b) => b.close);
  const rsi = rsiWilder(closes, 14);
  const rsiSma9 = sma(rsi, 9);
  const rsiEma45 = ema(rsi, 45);
  const stoch = kennedyStrategy === "macd" ? stochastic(bars, 21, 5, 3) : stochastic(bars, 8, 5, 3);
  const lvl = (level) => bars.map((b) => ({ time: b.time, value: level }));
  let note = "";
  let lastIdx = bars.length - 1;
  const rsiWeek = kennedyStrategy === "rsi_stoch" || kennedyWeeklyOn;
  if (rsiStochMode === "rsi") {
    rsiZoneBearHi.setData(lvl(60));
    rsiZoneBearLo.setData(lvl(20));
    rsiZoneBullHi.setData(lvl(80));
    rsiZoneBullLo.setData(lvl(40));
    rsiStochMain.setData(linePoints(bars, rsi));
    rsiStochSec.setData(linePoints(bars, rsiSma9));
    rsiStochThird.setData(linePoints(bars, rsiEma45));
    rsiStochLvlA.setData(lvl(rsiWeek ? 75 : 70));
    rsiStochLvlB.setData(lvl(50));
    rsiStochLvlC.setData(lvl(25));
    while (lastIdx >= 0 && rsi[lastIdx] == null) lastIdx -= 1;
    const r = lastIdx >= 0 ? rsi[lastIdx] : null;
    const s9 = lastIdx >= 0 ? rsiSma9[lastIdx] : null;
    const e45 = lastIdx >= 0 ? rsiEma45[lastIdx] : null;
    const fan = r != null && s9 != null && e45 != null && r > s9 && s9 > e45;
    if (r == null) note = "RSI ещё не посчитан";
    else if (r > (rsiWeek ? 75 : 70)) note = `перегрев RSI > ${rsiWeek ? 75 : 70} (сейчас ${fmt(r, 1)})`;
    else if (r < 25) note = `перепроданность RSI < 25 (сейчас ${fmt(r, 1)})`;
    else note = `RSI в рабочей зоне (${fmt(r, 1)})`;
    if (fan) note += " · бычий веер RSI > SMA9 > EMA45";
    else if (r != null && s9 != null && e45 != null && r < s9 && s9 < e45) note += " · медвежий веер RSI < SMA9 < EMA45";
    else if (r != null && s9 != null) note += r > s9 ? " · RSI выше SMA9" : " · RSI ниже SMA9";
    let zoneMode = "нет RSI";
    if (r != null && r >= 50) zoneMode = "БЫЧИЙ 40–80";
    else if (r != null && r < 50) zoneMode = "МЕДВЕЖИЙ 20–60";
    rsiStochStatusEl.innerHTML = `
      <h3 style="font-size:13px;margin:12px 0 6px">Панель RSI + Stoch · RSI</h3>
      <p class="hint">Kennedy RSI/Stoch pane: RSI(14), SMA9 и EMA45, уровни 70 / 50 / 25; заливка зон 40–80 (бычья) и 20–60 (медвежья).</p>
      <div class="scroll"><table class="grid">
        <tr><th>Параметр</th><th>Статус</th></tr>
        <tr><td>RSI / SMA9 / EMA45</td><td class="mono">${fmt(r, 2)} / ${fmt(s9, 2)} / ${fmt(e45, 2)}</td></tr>
        <tr><td>Диагностика</td><td>${esc(note)}</td></tr>
        <tr><td>Режим зон RSI</td><td>${esc(zoneMode)}</td></tr>
      </table></div>`;
  } else {
    rsiZoneBearHi.setData([]);
    rsiZoneBearLo.setData([]);
    rsiZoneBullHi.setData([]);
    rsiZoneBullLo.setData([]);
    rsiStochMain.setData(linePoints(bars, stoch.k));
    rsiStochSec.setData(linePoints(bars, stoch.d));
    rsiStochThird.setData([]);
    rsiStochLvlA.setData(lvl(80));
    rsiStochLvlB.setData(lvl(20));
    rsiStochLvlC.setData([]);
    while (lastIdx >= 0 && stoch.k[lastIdx] == null) lastIdx -= 1;
    const k = lastIdx >= 0 ? stoch.k[lastIdx] : null;
    const d = lastIdx >= 0 ? stoch.d[lastIdx] : null;
    const prevK = lastIdx > 0 ? stoch.k[lastIdx - 1] : null;
    const prevD = lastIdx > 0 ? stoch.d[lastIdx - 1] : null;
    if (k == null || d == null) note = "Stochastic ещё не посчитан";
    else if (prevK != null && prevD != null && prevK <= prevD && k > d) note = `%K пересёк %D снизу вверх (${fmt(k, 1)} > ${fmt(d, 1)})`;
    else if (prevK != null && prevD != null && prevK >= prevD && k < d) note = `%K пересёк %D сверху вниз (${fmt(k, 1)} < ${fmt(d, 1)})`;
    else if (k > d) note = `%K выше %D (${fmt(k, 1)} / ${fmt(d, 1)}) — бычий уклон`;
    else if (k < d) note = `%K ниже %D (${fmt(k, 1)} / ${fmt(d, 1)}) — медвежий уклон`;
    else note = `%K и %D совпали (${fmt(k, 1)})`;
    if (k != null && k > 80) note += " · зона перекупленности > 80";
    if (k != null && k < 20) note += " · зона перепроданности < 20";
    rsiStochStatusEl.innerHTML = `
      <h3 style="font-size:13px;margin:12px 0 6px">Панель RSI + Stoch · Stochastic</h3>
      <p class="hint">Kennedy RSI/Stoch pane: Stochastic(8,5,3), %K синий, %D чёрный, уровни 80 / 20.</p>
      <div class="scroll"><table class="grid">
        <tr><th>Параметр</th><th>Статус</th></tr>
        <tr><td>%K / %D</td><td class="mono">${fmt(k, 2)} / ${fmt(d, 2)}</td></tr>
        <tr><td>Диагностика</td><td>${esc(note)}</td></tr>
      </table></div>`;
  }
  try {
    const range = priceChart.timeScale().getVisibleLogicalRange();
    if (range) rsiStochChart.timeScale().setVisibleLogicalRange(range);
  } catch (e) {}
}

function ensureHaChart() {
  if (haChart) return;
  haChart = LightweightCharts.createChart(haChartEl, Object.assign(chartBase(basementPaneHeight()), { height: basementPaneHeight() }));
  haCandleSeries = haChart.addCandlestickSeries(candleOptions());
  haEmaCloseLine = haChart.addLineSeries({
    color: getComputedStyle(root).getPropertyValue("--blue").trim() || "#1D3E6E",
    lineWidth: 2,
    title: "EMA9 HA_Close",
  });
  haEmaOpenLine = haChart.addLineSeries({
    color: "#1C1915",
    lineWidth: 2,
    title: "EMA9 HA_Open",
  });
  bindRangeSync(haChart); bindCrosshairSync(haChart);
  try { haChart.applyOptions(interactionOptions(interactMode === "magnifier")); } catch (e) {}
}

function applyHaPanel(bars) {
  haStatusEl.innerHTML = "";
  haBox.classList.remove("ha-bull", "ha-bear");
  if (!haOn || !bars.length) {
    haBox.style.display = "none";
    return;
  }
  haBox.style.display = "block";
  ensureHaChart();
  const blue = getComputedStyle(root).getPropertyValue("--blue").trim() || "#1D3E6E";
  const ink = getComputedStyle(root).getPropertyValue("--ink").trim() || "#1C1915";
  haChart.applyOptions(Object.assign(chartBase(basementPaneHeight()), { height: basementPaneHeight() }));
  haCandleSeries.applyOptions(candleOptions());
  haEmaCloseLine.applyOptions({ color: blue, lineWidth: 2 });
  haEmaOpenLine.applyOptions({ color: ink, lineWidth: 2 });
  const ha = heikinAshi(bars);
  const haOpen = ha.map((b) => b.open);
  const haClose = ha.map((b) => b.close);
  const emaClose = ema(haClose, 9);
  const emaOpen = ema(haOpen, 9);
  haCandleSeries.setData(ha.map((b) => ({
    time: b.time,
    open: b.open,
    high: b.high,
    low: b.low,
    close: b.close,
  })));
  haEmaCloseLine.setData(linePoints(ha, emaClose));
  haEmaOpenLine.setData(linePoints(ha, emaOpen));
  try {
    const range = priceChart.timeScale().getVisibleLogicalRange();
    if (range) haChart.timeScale().setVisibleLogicalRange(range);
  } catch (e) {}
  const last = ha.length - 1;
  let i = last;
  while (i >= 0 && (emaClose[i] == null || emaOpen[i] == null)) i -= 1;
  const ribbonBull = i >= 0 && emaClose[i] > emaOpen[i];
  const ribbonBear = i >= 0 && emaClose[i] < emaOpen[i];
  if (ribbonBull) haBox.classList.add("ha-bull");
  if (ribbonBear) haBox.classList.add("ha-bear");
  const ribbonText = ribbonBull
    ? "бычья лента: EMA9(HA_Close) > EMA9(HA_Open)"
    : (ribbonBear ? "медвежья лента: EMA9(HA_Close) < EMA9(HA_Open)" : "лента плоская / мало данных");
  document.getElementById("haRibbonHint").textContent = ribbonText;
  haStatusEl.innerHTML = `
    <h3 style="font-size:13px;margin:12px 0 6px">Heikin-Ashi + EMA9</h3>
    <p class="hint">Усреднённые свечи HA_Open/High/Low/Close и лента EMA(9) от HA_Close (синяя) и HA_Open (чёрная).</p>
    <div class="scroll"><table class="grid">
      <tr><th>Параметр</th><th>Статус</th></tr>
      <tr><td>HA close</td><td class="mono">${fmt(i >= 0 ? ha[i].close : null, 4)}</td></tr>
      <tr><td>EMA9 HA_Close / HA_Open</td><td class="mono">${fmt(i >= 0 ? emaClose[i] : null, 4)} / ${fmt(i >= 0 ? emaOpen[i] : null, 4)}</td></tr>
      <tr><td>Режим ленты</td><td class="${ribbonBull ? "up" : (ribbonBear ? "down" : "flat")}">${esc(ribbonText)}</td></tr>
    </table></div>`;
}

function ensureRsxChart() {
  if (rsxChart) return;
  rsxChart = LightweightCharts.createChart(rsxChartEl, Object.assign(chartBase(basementPaneHeight()), {
    height: basementPaneHeight(),
    rightPriceScale: {
      borderColor: getComputedStyle(root).getPropertyValue("--rule").trim() || "#B89856",
      scaleMargins: { top: 0.08, bottom: 0.08 },
    },
  }));
  rsxBreakHist = rsxChart.addHistogramSeries({
    priceFormat: { type: "price", precision: 1, minMove: 0.1 },
    base: 50,
    autoscaleInfoProvider: () => ({ priceRange: { minValue: 0, maxValue: 100 } }),
  });
  rsxLine = rsxChart.addLineSeries({
    color: getComputedStyle(root).getPropertyValue("--blue").trim() || "#1D3E6E",
    lineWidth: 2,
    priceLineVisible: false,
  });
  rsxLevel50 = rsxChart.addLineSeries({
    color: getComputedStyle(root).getPropertyValue("--muted").trim() || "#5C4F38",
    lineWidth: 1,
    lineStyle: 2,
    lastValueVisible: false,
    priceLineVisible: false,
    crosshairMarkerVisible: false,
  });
  window.rsxChart = rsxChart;
  bindRangeSync(rsxChart); bindCrosshairSync(rsxChart);
  try { rsxChart.applyOptions(interactionOptions(interactMode === "magnifier")); } catch (e) {}
}

function computeRsxPack(bars, opts) {
  // Параметры как в Pine: length=14, strongPts=15, markBars=5.
  const length = (opts && opts.length) || 14;
  const strongPts = (opts && opts.strongPts) || 15;
  const markBars = (opts && opts.markBars) || 5;
  const closes = bars.map((b) => b.close);
  const rsx = jurikRsx(closes, length);
  const breaks = [];
  const tint = new Array(bars.length).fill(null);
  let upLeft = 0;
  let dnLeft = 0;
  for (let i = 2; i < bars.length; i++) {
    const r = rsx[i], r1 = rsx[i - 1], r2 = rsx[i - 2];
    if (r == null || r1 == null || r2 == null) {
      if (upLeft > 0) upLeft -= 1;
      if (dnLeft > 0) dnLeft -= 1;
      continue;
    }
    const turnUp = r > r1 && r1 <= r2;
    const turnDn = r < r1 && r1 >= r2;
    if (turnUp) {
      breaks.push({ time: bars[i].time, side: "up", index: i });
      upLeft = markBars;
      dnLeft = 0;
    } else if (turnDn) {
      breaks.push({ time: bars[i].time, side: "down", index: i });
      dnLeft = markBars;
      upLeft = 0;
    } else {
      if (upLeft > 0) upLeft -= 1;
      if (dnLeft > 0) dnLeft -= 1;
    }
    if (upLeft > 0) tint[i] = "up";
    else if (dnLeft > 0) tint[i] = "down";
  }
  let last = bars.length - 1;
  while (last >= 0 && rsx[last] == null) last -= 1;
  const r = last >= 0 ? rsx[last] : null;
  const r1 = last >= 1 ? rsx[last - 1] : null;
  const turnUpNow = r != null && r1 != null && last >= 2 && rsx[last - 2] != null
    && r > r1 && r1 <= rsx[last - 2];
  const turnDnNow = r != null && r1 != null && last >= 2 && rsx[last - 2] != null
    && r < r1 && r1 >= rsx[last - 2];
  let hod = "нет данных";
  let konets = "нет";
  if (r != null && r1 != null) {
    const above = r >= 50;
    const rising = r > r1;
    hod = above && rising ? "рост"
      : above && !rising ? "рост слабеет"
      : !above && !rising ? "падение"
      : "падение слабеет";
    if (turnDnNow && above) konets = "рост может кончаться";
    else if (turnUpNow && !above) konets = "падение может кончаться";
    else konets = "нет";
  }
  const sila = r != null && Math.abs(r - 50) >= strongPts ? "сильный" : "обычный";
  return {
    rsx,
    breaks,
    tint,
    status: {
      value: r,
      hod,
      sila,
      konets,
      length,
      strongPts,
      markBars,
      time: last >= 0 ? bars[last].time : null,
    },
  };
}

function applyRsxPanel(bars, eventMarkers) {
  rsxStatusEl.innerHTML = "";
  if (!rsxOn || !bars.length) {
    rsxBox.style.display = "none";
    return eventMarkers;
  }
  rsxBox.style.display = "block";
  ensureRsxChart();
  // Цвета как в Pine: RSX #1d4ed8, слом вверх #15803d, слом вниз #b91c1c.
  const blue = "#1d4ed8";
  const up = "#15803d";
  const down = "#b91c1c";
  const muted = getComputedStyle(root).getPropertyValue("--muted").trim() || "#5C4F38";
  const rsxH = (rsxChartEl && rsxChartEl.clientHeight) || basementPaneHeight();
  rsxChart.applyOptions(Object.assign(chartBase(rsxH), { height: rsxH }));
  rsxLine.applyOptions({ color: blue, lineWidth: 2 });
  rsxLevel50.applyOptions({ color: muted, lineStyle: 2 });
  const pack = computeRsxPack(bars, { length: 14, strongPts: 15, markBars: 5 });
  rsxLine.setData(paneAxisPoints(bars, pack.rsx));
  rsxLevel50.setData(paneAxisPoints(bars, bars.map(() => 50)));
  const hist = [];
  for (let i = 0; i < bars.length; i++) {
    if (pack.rsx[i] == null || !pack.tint[i]) continue;
    hist.push({
      time: bars[i].time,
      value: pack.rsx[i],
      color: pack.tint[i] === "up" ? "rgba(21, 128, 61, 0.55)" : "rgba(185, 28, 28, 0.55)",
    });
  }
  rsxBreakHist.setData(hist);
  try { lockPaneToPriceAxis(rsxChart); } catch (e) {}
  try { matchPanePriceScales(); } catch (e) {}
  const st = pack.status;
  const hodCls = st.hod.indexOf("рост") >= 0 ? "up" : (st.hod.indexOf("падение") >= 0 ? "down" : "flat");
  const headBg = (st.value != null && st.value >= 50) ? "#1f7a4d" : "#9b2c2c";
  document.getElementById("rsxTitle").textContent = `Панель Jurik RSX (${st.length}) · Ход / Сила / Слом`;
  document.getElementById("rsxHint").textContent = `RSX ${fmt(st.value, 2)} · ${st.hod} · ${st.sila} · strongPts=${st.strongPts} · markBars=${st.markBars}`;
  rsxStatusEl.innerHTML = `
    <h3 style="font-size:13px;margin:12px 0 6px;padding:6px 8px;color:#fff;background:${headBg}">Jurik RSX · ${fmt(st.value, 2)}</h3>
    <p class="hint">Параметры Pine: length=${st.length}, strongPts=${st.strongPts}, markBars=${st.markBars}. Синяя линия — RSX, зелёная/красная черта — слом наклона. <strong>Слом без свечи входом не считается.</strong></p>
    <div class="scroll"><table class="grid">
      <tr><th>Параметр</th><th>Статус</th></tr>
      <tr><td>RSX</td><td class="mono">${fmt(st.value, 2)}</td></tr>
      <tr><td>Ход</td><td class="${hodCls}">${esc(st.hod)}</td></tr>
      <tr><td>Сила</td><td>${esc(st.sila)}</td></tr>
      <tr><td>Конец</td><td>${esc(st.konets)}</td></tr>
      <tr><td>Вход</td><td>слом без свечи не вход</td></tr>
      <tr><td>Сломов ↑ / ↓</td><td class="mono">${pack.breaks.filter((b) => b.side === "up").length} / ${pack.breaks.filter((b) => b.side === "down").length}</td></tr>
    </table></div>`;
  const markers = pack.breaks.map((sig) => ({
    time: sig.time,
    position: sig.side === "up" ? "belowBar" : "aboveBar",
    color: sig.side === "up" ? up : down,
    shape: sig.side === "up" ? "arrowUp" : "arrowDown",
    text: sig.side === "up" ? "RSX↑" : "RSX↓",
  }));
  return eventMarkers.concat(markers).sort((a, b) => String(a.time).localeCompare(String(b.time)));
}

function hannWindowFilter(closes, index, length) {
  if (index < length - 1) return null;
  let filt = 0;
  let coef = 0;
  for (let count = 1; count <= length; count++) {
    const close = closes[index - (count - 1)];
    if (close == null || Number.isNaN(close)) return null;
    const w = 1 - Math.cos(2 * Math.PI * count / (length + 1));
    filt += w * close;
    coef += w;
  }
  if (!(coef > 0)) return null;
  return filt / coef;
}

function madhDaysPhrase(days) {
  if (days == null) return "пробоя ещё не было";
  if (days === 0) return "пробой сегодня";
  const n10 = days % 10;
  const n100 = days % 100;
  const word = (n10 === 1 && n100 !== 11) ? "день" : ((n10 >= 2 && n10 <= 4 && (n100 < 12 || n100 > 14)) ? "дня" : "дней");
  return "пробой " + days + " " + word + " назад";
}

function computeMadhPack(bars, opts) {
  // John F. Ehlers, TASC November 2021: Hann-window MADH.
  const shortLength = (opts && opts.shortLength) || 8;
  const dominantCycle = (opts && opts.dominantCycle) || 27;
  const longLength = Math.floor(shortLength + dominantCycle / 2);
  const closes = (bars || []).map((b) => b.close);
  const madh = new Array(closes.length).fill(null);
  const filt1 = new Array(closes.length).fill(null);
  const filt2 = new Array(closes.length).fill(null);
  for (let i = 0; i < closes.length; i++) {
    const fast = hannWindowFilter(closes, i, shortLength);
    const slow = hannWindowFilter(closes, i, longLength);
    filt1[i] = fast;
    filt2[i] = slow;
    if (fast == null || slow == null || slow === 0) continue;
    madh[i] = 100 * (fast - slow) / slow;
  }
  const signals = [];
  for (let i = 1; i < closes.length; i++) {
    const prev = madh[i - 1];
    const cur = madh[i];
    if (prev == null || cur == null) continue;
    if (prev <= 0 && cur > 0) signals.push({ time: bars[i].time, side: "up", kind: "cross", index: i });
    else if (prev >= 0 && cur < 0) signals.push({ time: bars[i].time, side: "down", kind: "cross", index: i });
    if (i < 2 || madh[i - 2] == null) continue;
    const a = madh[i - 2];
    const b = madh[i - 1];
    const peakTurn = b > a && cur < b && b > 2.5;
    const troughTurn = b < a && cur > b && b < -2.5;
    if (peakTurn) signals.push({ time: bars[i].time, side: "down", kind: "peak", index: i, extreme: b });
    else if (troughTurn) signals.push({ time: bars[i].time, side: "up", kind: "trough", index: i, extreme: b });
  }
  let last = closes.length - 1;
  while (last >= 0 && madh[last] == null) last -= 1;
  const value = last >= 0 ? madh[last] : null;
  const prev = last >= 1 ? madh[last - 1] : null;
  let lastCross = null;
  for (let k = signals.length - 1; k >= 0; k--) {
    if (signals[k].kind === "cross") { lastCross = signals[k]; break; }
  }
  const days = lastCross && last >= 0 ? last - lastCross.index : null;
  let regime = "нет данных";
  if (value != null && value > 0) regime = "Бычий тренд выше 0";
  else if (value != null && value < 0) regime = "Медвежий тренд ниже 0";
  else if (value != null) regime = "MADH на нуле";
  const signed = value == null ? "—" : ((value > 0 ? "+" : "") + value.toFixed(2) + "%");
  const live = "MADH (" + shortLength + "/" + dominantCycle + "): " + signed + " · " + regime
    + (value == null ? "" : " (" + madhDaysPhrase(days) + ")");
  const latest = last >= 0 ? signals.filter((sig) => sig.index === last) : [];
  return {
    shortLength,
    dominantCycle,
    longLength,
    madh,
    filt1,
    filt2,
    signals,
    status: {
      value,
      prev,
      rising: value != null && prev != null && value > prev,
      regime,
      days,
      live,
      latest,
      time: last >= 0 ? bars[last].time : null,
    },
  };
}

function clearMadhSegments() {
  if (!madhChart) { madhSegSeries = []; return; }
  madhSegSeries.forEach((series) => {
    try { madhChart.removeSeries(series); } catch (e) {}
  });
  madhSegSeries = [];
}

function paintMadhSegments(bars, madh) {
  clearMadhSegments();
  const up = "#1B6B3A";
  const down = "#C45C26";
  let start = null;
  let tone = null;
  const flush = (end) => {
    if (start == null || end <= start || !tone) return;
    const series = madhChart.addLineSeries({
      color: tone === "up" ? up : down,
      lineWidth: 2,
      priceLineVisible: false,
      lastValueVisible: false,
      crosshairMarkerVisible: false,
    });
    const pts = [];
    for (let i = start; i <= end; i++) {
      if (madh[i] == null || Number.isNaN(madh[i])) pts.push({ time: bars[i].time });
      else pts.push({ time: bars[i].time, value: madh[i] });
    }
    series.setData(pts);
    madhSegSeries.push(series);
  };
  for (let i = 1; i < bars.length; i++) {
    if (madh[i] == null || madh[i - 1] == null) {
      flush(i - 1);
      start = null;
      tone = null;
      continue;
    }
    const next = (madh[i] > 0 && madh[i] > madh[i - 1]) ? "up" : "down";
    if (tone == null) {
      start = i - 1;
      tone = next;
    } else if (next !== tone) {
      flush(i - 1);
      start = i - 1;
      tone = next;
    }
  }
  flush(bars.length - 1);
}

function ensureMadhChart() {
  if (madhChart) return;
  madhChart = LightweightCharts.createChart(madhChartEl, Object.assign(chartBase(basementPaneHeight()), {
    height: basementPaneHeight(),
    rightPriceScale: {
      borderColor: getComputedStyle(root).getPropertyValue("--rule").trim() || "#B89856",
      scaleMargins: { top: 0.12, bottom: 0.12 },
    },
  }));
  madhLine = madhChart.addLineSeries({
    color: "rgba(28, 25, 21, 0.01)",
    lineWidth: 1,
    priceLineVisible: false,
    lastValueVisible: false,
    priceFormat: { type: "price", precision: 2, minMove: 0.01 },
  });
  madhZeroLine = madhChart.addLineSeries({
    color: getComputedStyle(root).getPropertyValue("--muted").trim() || "#5C4F38",
    lineWidth: 1,
    lineStyle: 2,
    lastValueVisible: false,
    priceLineVisible: false,
    crosshairMarkerVisible: false,
    priceFormat: { type: "price", precision: 2, minMove: 0.01 },
  });
  window.madhChart = madhChart;
  window.madhLine = madhLine;
  bindRangeSync(madhChart); bindCrosshairSync(madhChart);
  try { madhChart.applyOptions(interactionOptions(interactMode === "magnifier")); } catch (e) {}
}

function applyMadhPanel(bars) {
  if (madhStatusEl) madhStatusEl.innerHTML = "";
  if (!madhOn || !bars.length) {
    if (madhBox) madhBox.style.display = "none";
    return;
  }
  madhBox.style.display = "block";
  ensureMadhChart();
  const madhH = (madhChartEl && madhChartEl.clientHeight) || basementPaneHeight();
  madhChart.applyOptions(Object.assign(chartBase(madhH), { height: madhH }));
  const pack = computeMadhPack(bars, { shortLength: 8, dominantCycle: 27 });
  madhLine.setData(paneAxisPoints(bars, pack.madh));
  madhZeroLine.setData(paneAxisPoints(bars, bars.map(() => 0)));
  madhZeroLine.applyOptions({
    color: getComputedStyle(root).getPropertyValue("--muted").trim() || "#5C4F38",
    lineStyle: 2,
  });
  paintMadhSegments(bars, pack.madh);
  const markers = pack.signals.map((sig) => {
    if (sig.kind === "cross" && sig.side === "up") {
      return { time: sig.time, position: "belowBar", color: "#1B6B3A", shape: "arrowUp", text: "0↑" };
    }
    if (sig.kind === "cross" && sig.side === "down") {
      return { time: sig.time, position: "aboveBar", color: "#A62626", shape: "arrowDown", text: "0↓" };
    }
    if (sig.kind === "peak") {
      return { time: sig.time, position: "aboveBar", color: "#C45C26", shape: "circle", text: "⚡пик" };
    }
    return { time: sig.time, position: "belowBar", color: "#1D3E6E", shape: "circle", text: "⚡дно" };
  });
  try { madhLine.setMarkers(markers); } catch (e) {}
  try { lockPaneToPriceAxis(madhChart); } catch (e) {}
  try { matchPanePriceScales(); } catch (e) {}
  const st = pack.status;
  const title = document.getElementById("madhTitle");
  const hint = document.getElementById("madhHint");
  if (title) title.textContent = st.live;
  if (hint) hint.textContent = "Hann " + pack.shortLength + "/" + pack.longLength + " · ноль 0.00%";
  const latestText = st.latest.length
    ? st.latest.map((sig) => sig.kind === "cross"
      ? (sig.side === "up" ? "бычий пробой нуля" : "медвежий пробой нуля")
      : (sig.kind === "peak" ? "разворот пика импульса" : "разворот дна импульса")).join(", ")
    : "на текущем баре нового сигнала нет";
  if (madhStatusEl) {
    madhStatusEl.innerHTML = `
    <h3 style="font-size:13px;margin:12px 0 6px">MADH Элерса · ${esc(st.live)}</h3>
    <p class="hint">Hann-фильтр: ShortLength=${pack.shortLength}, DominantCycle=${pack.dominantCycle}, LongLength=${pack.longLength}. MADH = 100 × (Filt1 − Filt2) / Filt2. Зелёная кривая — MADH выше нуля и растёт, оранжевая — ниже нуля или снижается. 0↑ / 0↓ — пробой нуля. ⚡ — ранний перегиб из зоны дальше ±2.5%.</p>
    <div class="scroll"><table class="grid">
      <tr><th>Параметр</th><th>Статус</th></tr>
      <tr><td>MADH</td><td class="mono">${st.value == null ? "—" : st.value.toFixed(2)}%</td></tr>
      <tr><td>Режим</td><td class="${st.value != null && st.value > 0 ? "up" : (st.value != null && st.value < 0 ? "down" : "flat")}">${esc(st.regime)}</td></tr>
      <tr><td>Сигнал бара</td><td>${esc(latestText)}</td></tr>
      <tr><td>Пробоев 0↑ / 0↓</td><td class="mono">${pack.signals.filter((s) => s.kind === "cross" && s.side === "up").length} / ${pack.signals.filter((s) => s.kind === "cross" && s.side === "down").length}</td></tr>
    </table></div>`;
  }
}
window.computeMadhPack = computeMadhPack;

function findPivotsHill(bars, left = 10, right = 5) {
  const out = [];
  for (let i = left; i < bars.length - right; i++) {
    let isHigh = true;
    let isLow = true;
    for (let j = i - left; j <= i + right; j++) {
      if (j === i) continue;
      if (bars[j].high > bars[i].high) isHigh = false;
      if (bars[j].low < bars[i].low) isLow = false;
      if (!isHigh && !isLow) break;
    }
    if (isHigh) out.push({ time: bars[i].time, price: bars[i].high, side: "H", index: i });
    if (isLow) out.push({ time: bars[i].time, price: bars[i].low, side: "L", index: i });
  }
  return out;
}

let hillBandState = { bars: [], sma200: [] };

function clearHillBand() {
  hillBandState = { bars: [], sma200: [] };
  const canvas = document.getElementById("hillBandOverlay");
  if (!canvas) return;
  const ctx = canvas.getContext("2d");
  if (ctx) ctx.clearRect(0, 0, canvas.width, canvas.height);
}

function hillUsesWeeklyBars() {
  return candleTf === "W1" || (typeof isKennedyWeeklyMode === "function" && isKennedyWeeklyMode());
}

function hillSma200(bars) {
  const hist = (candleData.history && candleData.history[currentTicker]) || [];
  if (!hillUsesWeeklyBars()) {
    const src = hist.length >= 200 ? hist : (bars || []);
    const dailySma = sma(src.map((row) => Number(row.close)), 200);
    const byTime = new Map();
    src.forEach((row, i) => {
      if (row && row.time) byTime.set(String(row.time).slice(0, 10), dailySma[i]);
    });
    return (bars || []).map((bar) => {
      const v = byTime.get(String(bar.time).slice(0, 10));
      return v == null ? null : v;
    });
  }
  const src = hist.length ? hist : (bars || []);
  const weeks = [];
  let cur = null;
  src.forEach((row) => {
    if (!row || !row.time || row.close == null) return;
    const key = weekMonday(row.time);
    if (!cur || cur.key !== key) {
      cur = { key, close: Number(row.close) };
      weeks.push(cur);
    } else {
      cur.close = Number(row.close);
    }
  });
  const weeklySma = sma(weeks.map((w) => w.close), 200);
  const byKey = new Map();
  weeks.forEach((w, i) => byKey.set(w.key, weeklySma[i]));
  return (bars || []).map((bar) => {
    const v = byKey.get(weekMonday(bar.time));
    return v == null ? null : v;
  });
}

function paintHillBand() {
  const canvas = document.getElementById("hillBandOverlay");
  const host = priceEl;
  if (!canvas || !host) return;
  const w = host.clientWidth || 0;
  const h = host.clientHeight || 0;
  if (canvas.width !== w) canvas.width = w;
  if (canvas.height !== h) canvas.height = h;
  const ctx = canvas.getContext("2d");
  if (!ctx) return;
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  if (!hillOn || !priceSeries || !hillBandState.bars.length) return;
  const bars = hillBandState.bars;
  const sma200 = hillBandState.sma200;
  for (let i = 1; i < bars.length; i++) {
    if (sma200[i] == null || sma200[i - 1] == null || bars[i].close == null || bars[i - 1].close == null) continue;
    let x0 = null;
    let x1 = null;
    let yClose0 = null;
    let yClose1 = null;
    let ySma0 = null;
    let ySma1 = null;
    try {
      x0 = priceChart.timeScale().timeToCoordinate(bars[i - 1].time);
      x1 = priceChart.timeScale().timeToCoordinate(bars[i].time);
      yClose0 = priceSeries.priceToCoordinate(Number(bars[i - 1].close));
      yClose1 = priceSeries.priceToCoordinate(Number(bars[i].close));
      ySma0 = priceSeries.priceToCoordinate(sma200[i - 1]);
      ySma1 = priceSeries.priceToCoordinate(sma200[i]);
    } catch (e) {}
    if ([x0, x1, yClose0, yClose1, ySma0, ySma1].some((v) => v == null || Number.isNaN(v))) continue;
    const above = Number(bars[i].close) >= sma200[i];
    ctx.beginPath();
    ctx.moveTo(x0, yClose0);
    ctx.lineTo(x1, yClose1);
    ctx.lineTo(x1, ySma1);
    ctx.lineTo(x0, ySma0);
    ctx.closePath();
    ctx.fillStyle = above ? "rgba(27, 107, 58, 0.12)" : "rgba(166, 38, 38, 0.12)";
    ctx.fill();
  }
}

function applyHillCloud(bars, eventMarkers) {
  hillStatusEl.innerHTML = "";
  clearHillBand();
  if (!hillOn || !bars.length) return eventMarkers;
  const sma200 = hillSma200(bars);
  const muted = getComputedStyle(root).getPropertyValue("--muted").trim() || "#5C4F38";
  const up = getComputedStyle(root).getPropertyValue("--up").trim() || "#1B6B3A";
  const down = getComputedStyle(root).getPropertyValue("--down").trim() || "#A62626";

  hillBandState = { bars, sma200 };
  const hillLine = getComputedStyle(root).getPropertyValue("--blue").trim() || muted;
  hillSeries.sma200 = priceChart.addLineSeries({ color: hillLine, lineWidth: 2, title: "SMA200", lastValueVisible: false, priceLineVisible: false });
  hillSeries.sma200.setData(linePoints(bars, sma200));
  bars.forEach((bar, idx) => { notePricePoint(bar.time, sma200[idx]); });
  paintHillBand();

  const pctAbove = bars.map((bar, i) => {
    if (sma200[i] == null || sma200[i] === 0 || bar.close == null) return null;
    return ((Number(bar.close) - sma200[i]) / sma200[i]) * 100;
  });
  const markers = [];
  for (let i = 1; i < bars.length; i++) {
    if (pctAbove[i] == null) continue;
    const prev = pctAbove[i - 1];
    if (pctAbove[i] >= 1.0 && (prev == null || prev < 1.0)) {
      markers.push({
        time: bars[i].time,
        position: "belowBar",
        color: up,
        shape: "arrowUp",
        text: "ЛОНГ",
      });
    }
    if (pctAbove[i] <= -1.0 && (prev == null || prev > -1.0)) {
      markers.push({
        time: bars[i].time,
        position: "aboveBar",
        color: down,
        shape: "arrowDown",
        text: "ВЫХОД",
      });
    }
  }
  findPivotsHill(bars, 10, 5).forEach((pv) => {
    markers.push({
      time: pv.time,
      position: pv.side === "H" ? "aboveBar" : "belowBar",
      color: pv.side === "H" ? down : up,
      shape: "circle",
      text: fmt(pv.price, 2),
    });
  });

  let last = bars.length - 1;
  while (last >= 0 && sma200[last] == null) last -= 1;
  const s5 = last >= 0 ? Number(bars[last].close) : null;
  const s200 = last >= 0 ? sma200[last] : null;
  const gap = last >= 0 ? pctAbove[last] : null;
  let mode = "нет SMA200";
  let modeCls = "flat";
  if (gap != null) {
    if (gap >= 1.0) {
      mode = "БЫЧИЙ тренд: держать по тренду";
      modeCls = "up";
    } else if (gap <= -1.0) {
      mode = "МЕДВЕЖИЙ тренд: вне рынка";
      modeCls = "down";
    } else {
      mode = "НЕЙТРАЛЬНО ±1%: ждать ясности";
      modeCls = "flat";
    }
  }
  hillStatusEl.innerHTML = `
    <h3 style="font-size:13px;margin:12px 0 6px">S vs 200 · Arthur Hill</h3>
    <p class="hint">Закрытие против SMA(200). Узкая полоса между ценой и SMA200, прозрачность 0.12: зелёная выше средней, красная ниже. На недельном ряду SMA200 считается по длинной истории закрытий. ЛОНГ при разрыве ≥ +1%, ВЫХОД при ≤ −1%.</p>
    <div class="scroll"><table class="grid">
      <tr><th>Параметр</th><th>Статус</th></tr>
      <tr><td>Close / SMA200</td><td class="mono">${fmt(s5, 4)} / ${fmt(s200, 4)}</td></tr>
      <tr><td>Разрыв pctAbove</td><td class="mono">${fmt(gap, 2)}%</td></tr>
      <tr><td>Режим S vs 200</td><td class="${modeCls}"><strong>${esc(mode)}</strong></td></tr>
      <tr><td>Сигналов ЛОНГ / ВЫХОД</td><td class="mono">${markers.filter((m) => m.text === "ЛОНГ").length} / ${markers.filter((m) => m.text === "ВЫХОД").length}</td></tr>
    </table></div>`;
  return eventMarkers.concat(markers).sort((a, b) => String(a.time).localeCompare(String(b.time)));
}

function applyFairRange(bars) {
  fairStatusEl.innerHTML = "";
  if (!fairOn || !bars.length) return;
  const down = getComputedStyle(root).getPropertyValue("--down").trim() || "#A62626";
  const blue = getComputedStyle(root).getPropertyValue("--blue").trim() || "#1D3E6E";
  const highs = bars.map((b) => b.high);
  const lows = bars.map((b) => b.low);
  let avgHi;
  let avgLo;
  let modeLabel;
  if (fairMode === "sma20") {
    avgHi = sma(highs, 20);
    avgLo = sma(lows, 20);
    modeLabel = "SMA(20) High / Low";
  } else {
    avgHi = new Array(bars.length).fill(null);
    avgLo = new Array(bars.length).fill(null);
    let sumH = 0, sumL = 0;
    for (let i = 0; i < bars.length; i++) {
      sumH += highs[i];
      sumL += lows[i];
      avgHi[i] = sumH / (i + 1);
      avgLo[i] = sumL / (i + 1);
    }
    modeLabel = "накопленное среднее cum(High)/N · cum(Low)/N";
  }
  fairSeries.hi = priceChart.addLineSeries({ color: down, lineWidth: 2, title: "", lastValueVisible: false, priceLineVisible: false });
  fairSeries.lo = priceChart.addLineSeries({ color: blue, lineWidth: 2, title: "", lastValueVisible: false, priceLineVisible: false });
  fairSeries.hi.setData(linePoints(bars, avgHi));
  fairSeries.lo.setData(linePoints(bars, avgLo));
  bars.forEach((bar, idx) => { notePricePoint(bar.time, avgHi[idx]); notePricePoint(bar.time, avgLo[idx]); });
  let i = bars.length - 1;
  while (i >= 0 && (avgHi[i] == null || avgLo[i] == null)) i -= 1;
  const close = i >= 0 ? bars[i].close : null;
  const hi = i >= 0 ? avgHi[i] : null;
  const lo = i >= 0 ? avgLo[i] : null;
  let where = "нет данных";
  let whereCls = "flat";
  if (close != null && hi != null && lo != null) {
    if (close > hi) { where = "выше среднего High"; whereCls = "down"; }
    else if (close < lo) { where = "ниже среднего Low"; whereCls = "up"; }
    else { where = "внутри коридора"; whereCls = "flat"; }
  }
  fairStatusEl.innerHTML = `
    <h3 style="font-size:13px;margin:12px 0 6px">Диапазон справедливости · Avg High / Low</h3>
    <p class="hint">Красная — средний High, синяя — средний Low. Режим: ${esc(modeLabel)}.</p>
    <div class="scroll"><table class="grid">
      <tr><th>Параметр</th><th>Статус</th></tr>
      <tr><td>Режим</td><td>${esc(modeLabel)}</td></tr>
      <tr><td>Avg High / Avg Low</td><td class="mono">${fmt(hi, 4)} / ${fmt(lo, 4)}</td></tr>
      <tr><td>Close</td><td class="mono">${fmt(close, 4)}</td></tr>
      <tr><td>Положение цены</td><td class="${whereCls}"><strong>${esc(where)}</strong></td></tr>
    </table></div>`;
}

function pctRPaneHeight() {
  return (pctRChartEl && pctRChartEl.clientHeight) || basementPaneHeight();
}

function lastPctRIndex(values) {
  let i = values.length - 1;
  while (i >= 0 && values[i] == null) i -= 1;
  return i;
}

function pctRZoneNote(period, value) {
  if (value == null) return `%R(${period}) нет данных`;
  if (value > 80) return `%R(${period}) ${fmt(value, 1)} · зона силы`;
  if (value < 20) return `%R(${period}) ${fmt(value, 1)} · зона слабости`;
  if (value >= 50) return `%R(${period}) ${fmt(value, 1)} · выше середины`;
  return `%R(${period}) ${fmt(value, 1)} · ниже середины`;
}

function pctRCrossNote(values, avg, index) {
  if (index <= 0) return "";
  const v = values[index];
  const s = avg[index];
  const prevV = values[index - 1];
  const prevS = avg[index - 1];
  if (v == null || s == null || prevV == null || prevS == null) return "";
  if (prevV <= prevS && v > s) return " · SMA10 снизу вверх";
  if (prevV >= prevS && v < s) return " · SMA10 сверху вниз";
  if (v > s) return " · выше SMA10";
  if (v < s) return " · ниже SMA10";
  return "";
}

function pctRLevelSeries(chart) {
  return chart.addLineSeries({
    color: getComputedStyle(root).getPropertyValue("--muted").trim() || "#5C4F38",
    lineWidth: 1,
    lineStyle: 2,
    lastValueVisible: false,
    priceLineVisible: false,
    crosshairMarkerVisible: false,
  });
}

function ensurePctRChart() {
  if (pctRChart) return;
  const paneH = pctRPaneHeight();
  pctRChart = LightweightCharts.createChart(pctRChartEl, Object.assign(chartBase(paneH), {
    height: paneH,
    rightPriceScale: {
      borderColor: getComputedStyle(root).getPropertyValue("--rule").trim() || "#B89856",
      scaleMargins: { top: 0.08, bottom: 0.08 },
    },
  }));
  pctRHist = pctRChart.addHistogramSeries({
    priceFormat: { type: "price", precision: 1, minMove: 0.1 },
    base: 50,
    autoscaleInfoProvider: () => ({ priceRange: { minValue: 0, maxValue: 100 } }),
  });
  pctRSmaLine = pctRChart.addLineSeries({
    color: "#1C1915",
    lineWidth: 2,
    priceLineVisible: false,
  });
  pctRLevel80 = pctRLevelSeries(pctRChart);
  pctRLevel50 = pctRLevelSeries(pctRChart);
  pctRLevel20 = pctRLevelSeries(pctRChart);
  bindRangeSync(pctRChart); bindCrosshairSync(pctRChart);
  try { pctRChart.applyOptions(interactionOptions(interactMode === "magnifier")); } catch (e) {}
}

function ensurePctRSlowChart() {
  if (pctRChart20 || !pctRChart20El) return;
  const paneH = (pctRChart20El && pctRChart20El.clientHeight) || 122;
  pctRChart20 = LightweightCharts.createChart(pctRChart20El, Object.assign(chartBase(paneH), {
    height: paneH,
    rightPriceScale: {
      borderColor: getComputedStyle(root).getPropertyValue("--rule").trim() || "#B89856",
      scaleMargins: { top: 0.08, bottom: 0.08 },
    },
  }));
  pctRHist20 = pctRChart20.addHistogramSeries({
    priceFormat: { type: "price", precision: 1, minMove: 0.1 },
    base: 50,
    autoscaleInfoProvider: () => ({ priceRange: { minValue: 0, maxValue: 100 } }),
  });
  pctRSma20 = pctRChart20.addLineSeries({
    color: "#1C1915",
    lineWidth: 2,
    priceLineVisible: false,
  });
  pctRLevel80b = pctRLevelSeries(pctRChart20);
  pctRLevel50b = pctRLevelSeries(pctRChart20);
  pctRLevel20b = pctRLevelSeries(pctRChart20);
  bindRangeSync(pctRChart20); bindCrosshairSync(pctRChart20);
  try { pctRChart20.applyOptions(interactionOptions(interactMode === "magnifier")); } catch (e) {}
}

function applyPctRPanel(bars) {
  pctRStatusEl.innerHTML = "";
  if ((!pctROn && kennedyStrategy !== "candlesticks") || !bars.length) {
    pctRBox.style.display = "none";
    return;
  }
  pctRBox.style.display = "block";
  const showFast = pctRFastOn !== false;
  ["pctRTitle", "pctRLegend", "pctRChart"].forEach((id) => {
    const el = document.getElementById(id);
    if (el) el.style.display = showFast ? "" : "none";
  });
  ensurePctRChart();
  ensurePctRSlowChart();
  const up = getComputedStyle(root).getPropertyValue("--up").trim() || "#1B6B3A";
  const down = getComputedStyle(root).getPropertyValue("--down").trim() || "#A62626";
  const ink = getComputedStyle(root).getPropertyValue("--ink").trim() || "#1C1915";
  const muted = getComputedStyle(root).getPropertyValue("--muted").trim() || "#5C4F38";
  const paneH = pctRPaneHeight();
  const paneH20 = (pctRChart20El && pctRChart20El.clientHeight) || basementPaneHeight();
  pctRChart.applyOptions(Object.assign(chartBase(paneH), { height: paneH }));
  pctRChart20.applyOptions(Object.assign(chartBase(paneH20), { height: paneH20 }));
  pctRSmaLine.applyOptions({ color: ink });
  pctRSma20.applyOptions({ color: ink });
  [pctRLevel80, pctRLevel50, pctRLevel20, pctRLevel80b, pctRLevel50b, pctRLevel20b].forEach((series) => series.applyOptions({ color: muted, lineStyle: 2 }));
  const pr5 = percentR(bars, 5);
  const pr20 = percentR(bars, 20);
  const sma5 = sma(pr5, 10);
  const sma20v = sma(pr20, 10);
  const hist = [];
  const sma5Pts = [];
  const hist20 = [];
  const sma20Pts = [];
  const lvlAll = (level) => bars.map((b) => ({ time: b.time, value: level }));
  for (let i = 0; i < bars.length; i++) {
    if (pr5[i] != null) {
      hist.push({ time: bars[i].time, value: pr5[i], color: pr5[i] >= 50 ? up : down });
      if (sma5[i] != null) sma5Pts.push({ time: bars[i].time, value: sma5[i] });
    }
    if (pr20[i] != null) {
      hist20.push({ time: bars[i].time, value: pr20[i], color: pr20[i] >= 50 ? up : down });
      if (sma20v[i] != null) sma20Pts.push({ time: bars[i].time, value: sma20v[i] });
    }
  }
  pctRHist.setData(hist);
  pctRSmaLine.setData(sma5Pts);
  pctRHist20.setData(hist20);
  pctRSma20.setData(sma20Pts);
  pctRLevel80.setData(lvlAll(80));
  pctRLevel50.setData(lvlAll(50));
  pctRLevel20.setData(lvlAll(20));
  pctRLevel80b.setData(lvlAll(80));
  pctRLevel50b.setData(lvlAll(50));
  pctRLevel20b.setData(lvlAll(20));
  try {
    const range = priceChart.timeScale().getVisibleLogicalRange();
    if (range) {
      pctRChart.timeScale().setVisibleLogicalRange(range);
      pctRChart20.timeScale().setVisibleLogicalRange(range);
    }
  } catch (e) {}
  const i5 = lastPctRIndex(pr5);
  const i20 = lastPctRIndex(pr20);
  const v5 = i5 >= 0 ? pr5[i5] : null;
  const s5 = i5 >= 0 ? sma5[i5] : null;
  const v20 = i20 >= 0 ? pr20[i20] : null;
  const s20 = i20 >= 0 ? sma20v[i20] : null;
  let note = "данных %R пока мало";
  if (v5 != null || v20 != null) {
    note = `${pctRZoneNote(5, v5)}${pctRCrossNote(pr5, sma5, i5)} · ${pctRZoneNote(20, v20)}${pctRCrossNote(pr20, sma20v, i20)}`;
  }
  pctRStatusEl.innerHTML = `
    <h3 style="font-size:13px;margin:12px 0 6px">Панель %R · быстрый (5) и медленный (20)</h3>
    <p class="hint">Формула Kennedy PercentR: <span class="mono">100 * (Close − LL(N)) / (HH(N) − LL(N))</span>. Верхняя панель — быстрый %R(5) с SMA(10), нижняя — медленный %R(20) с SMA(10).</p>
    <div class="scroll"><table class="grid">
      <tr><th>Параметр</th><th>Статус</th></tr>
      <tr><td>Режим</td><td>Быстрый %R(5) и медленный %R(20)</td></tr>
      <tr><td>%R(5) / SMA10</td><td class="mono">${fmt(v5, 2)} / ${fmt(s5, 2)}</td></tr>
      <tr><td>%R(20) / SMA10</td><td class="mono">${fmt(v20, 2)} / ${fmt(s20, 2)}</td></tr>
      <tr><td>Интерпретация</td><td>${esc(note)}</td></tr>
    </table></div>`;
}

function ensureVolRocChart() {
  if (volRocChart || !volRocChartEl) return;
  volRocChart = LightweightCharts.createChart(volRocChartEl, Object.assign(chartBase(basementPaneHeight()), {
    height: basementPaneHeight(),
    rightPriceScale: {
      borderColor: getComputedStyle(root).getPropertyValue("--rule").trim() || "#B89856",
      scaleMargins: { top: 0.55, bottom: 0.02 },
    },
    leftPriceScale: {
      visible: true,
      borderColor: getComputedStyle(root).getPropertyValue("--rule").trim() || "#B89856",
      scaleMargins: { top: 0.05, bottom: 0.45 },
    },
  }));
  volHistSeries = volRocChart.addHistogramSeries({
    priceScaleId: "right",
    priceFormat: { type: "volume" },
    base: 0,
  });
  volSmaSeries = volRocChart.addLineSeries({
    priceScaleId: "right",
    color: "#1C1915",
    lineWidth: 2,
    priceLineVisible: false,
    lastValueVisible: false,
  });
  rocLineSeries = volRocChart.addLineSeries({
    priceScaleId: "left",
    color: "#2563eb",
    lineWidth: 2,
    priceLineVisible: false,
    lastValueVisible: false,
    priceFormat: { type: "price", precision: 2, minMove: 0.01 },
  });
  rocZeroSeries = volRocChart.addLineSeries({
    priceScaleId: "left",
    color: getComputedStyle(root).getPropertyValue("--muted").trim() || "#5C4F38",
    lineWidth: 1,
    lineStyle: 2,
    lastValueVisible: false,
    priceLineVisible: false,
    crosshairMarkerVisible: false,
  });
  window.volRocChart = volRocChart;
  bindRangeSync(volRocChart);
  bindCrosshairSync(volRocChart);
  try { volRocChart.applyOptions(interactionOptions(interactMode === "magnifier")); } catch (e) {}
}

function restorePriceLeftScale() {
  try {
    priceChart.applyOptions({
      leftPriceScale: { visible: false, minimumWidth: 0 },
    });
  } catch (e) {}
}

function applyVolRocPanel(bars) {
  if (volRocStatusEl) volRocStatusEl.innerHTML = "";
  if (!volRocOn || !bars.length) {
    if (volRocBox) volRocBox.style.display = "none";
    if (window.VolTerrain && VolTerrain.clear) VolTerrain.clear();
    restorePriceLeftScale();
    return;
  }
  if (volRocBox) volRocBox.style.display = "block";
  readVolRocInputs();
  window.priceSeries = priceSeries;

  // Classic basement: ROC% (left) + volume hist + Vol SMA (right) — keep this pane.
  ensureVolRocChart();
  const up = getComputedStyle(root).getPropertyValue("--up").trim() || "#1B6B3A";
  const down = getComputedStyle(root).getPropertyValue("--down").trim() || "#A62626";
  const ink = getComputedStyle(root).getPropertyValue("--ink").trim() || "#1C1915";
  const muted = getComputedStyle(root).getPropertyValue("--muted").trim() || "#5C4F38";
  const blue = getComputedStyle(root).getPropertyValue("--blue").trim() || "#2563eb";
  if (volRocChart) {
    volRocChart.applyOptions(Object.assign(chartBase(basementPaneHeight()), {
      height: basementPaneHeight(),
      rightPriceScale: {
        borderColor: getComputedStyle(root).getPropertyValue("--rule").trim() || "#B89856",
        scaleMargins: { top: 0.55, bottom: 0.02 },
      },
      leftPriceScale: {
        visible: true,
        borderColor: getComputedStyle(root).getPropertyValue("--rule").trim() || "#B89856",
        scaleMargins: { top: 0.05, bottom: 0.45 },
      },
    }));
    if (volSmaSeries) volSmaSeries.applyOptions({ color: ink });
    if (rocLineSeries) rocLineSeries.applyOptions({ color: blue });
    if (rocZeroSeries) rocZeroSeries.applyOptions({ color: muted, lineStyle: 2 });

    const volumes = bars.map((b) => {
      const v = b && b.volume != null ? Number(b.volume) : null;
      return Number.isFinite(v) && v >= 0 ? v : null;
    });
    const closes = bars.map((b) => (b && b.close != null ? Number(b.close) : null));
    const volAvg = sma(volumes, volSmaPeriod);
    const roc = rocSeries(closes, volRocPeriod);
    const hist = [];
    const smaPts = [];
    const rocPts = [];
    const zeroPts = [];
    for (let i = 0; i < bars.length; i++) {
      const t = bars[i].time;
      if (volumes[i] != null) {
        const bull = bars[i].close >= bars[i].open;
        hist.push({ time: t, value: volumes[i], color: bull ? up : down });
      }
      if (volAvg[i] != null) smaPts.push({ time: t, value: volAvg[i] });
      if (roc[i] != null) {
        rocPts.push({ time: t, value: roc[i] });
        zeroPts.push({ time: t, value: 0 });
      }
    }
    if (volHistSeries) volHistSeries.setData(hist);
    if (volSmaSeries) volSmaSeries.setData(smaPts);
    if (rocLineSeries) rocLineSeries.setData(rocPts);
    if (rocZeroSeries) rocZeroSeries.setData(zeroPts);
    try {
      const range = priceChart.timeScale().getVisibleLogicalRange();
      if (range) {
        volRocChart.timeScale().setVisibleLogicalRange(range);
        // Re-broadcast so every synced pane (and canvas basement) stays locked.
        syncLogicalRange(priceChart, range);
      }
    } catch (e) {}
    try { volRocChart.applyOptions(interactionOptions(interactMode === "magnifier")); } catch (e) {}
    // Match left gutter with ROC pane so main-chart columns share the same plot origin.
    try {
      let leftW = 56;
      try {
        const w = volRocChart.priceScale("left").width();
        if (Number.isFinite(w) && w > leftW) leftW = w;
      } catch (e) {}
      priceChart.applyOptions({
        leftPriceScale: {
          visible: true,
          borderVisible: false,
          minimumWidth: leftW,
        },
      });
    } catch (e) {}
  }

  let meta = null;
  if (window.VolTerrain && VolTerrain.render) {
    meta = VolTerrain.render(bars, {
      rocPeriod: volRocPeriod,
      volSmaPeriod: volSmaPeriod,
      buckets: volBuckets,
      lookback: 400,
      tilt: volTilt,
      widthScale: volWidth,
      vaPct: volVaPct,
      splitBullBear: volSplit,
      showVwap: volVwapOn,
      showProfileOnPrice: false,
      useVisible: true,
    });
  }

  // Prefer classic pane last values when terrain meta is thin on volume.
  let lastRoc = meta && meta.lastRoc != null ? meta.lastRoc : null;
  let lastVol = meta && meta.lastVol != null ? meta.lastVol : null;
  let lastAvg = meta && meta.lastAvg != null ? meta.lastAvg : null;
  if (bars.length) {
    const volumes = bars.map((b) => {
      const v = b && b.volume != null ? Number(b.volume) : null;
      return Number.isFinite(v) && v >= 0 ? v : null;
    });
    const closes = bars.map((b) => (b && b.close != null ? Number(b.close) : null));
    const volAvg = sma(volumes, volSmaPeriod);
    const roc = rocSeries(closes, volRocPeriod);
    let i = bars.length - 1;
    while (i >= 0 && roc[i] == null && volAvg[i] == null) i -= 1;
    if (i >= 0) {
      if (lastRoc == null) lastRoc = roc[i];
      if (lastVol == null) lastVol = volumes[i];
      if (lastAvg == null) lastAvg = volAvg[i];
    }
  }
  const lastVwap = meta && meta.lastVwap != null ? meta.lastVwap : null;
  const pocPrice = meta && meta.pocPrice != null ? meta.pocPrice : null;
  const vahPrice = meta && meta.vahPrice != null ? meta.vahPrice : null;
  const valPrice = meta && meta.valPrice != null ? meta.valPrice : null;
  let note = "Нет данных";
  if (lastRoc != null || lastAvg != null || pocPrice != null || lastVwap != null) {
    const bits = [];
    if (lastRoc != null) {
      bits.push(lastRoc >= 0
        ? `ROC(${volRocPeriod}) ${fmt(lastRoc, 2)}% · импульс вверх`
        : `ROC(${volRocPeriod}) ${fmt(lastRoc, 2)}% · импульс вниз`);
    }
    if (lastVol != null && lastAvg != null) {
      bits.push(lastVol >= lastAvg
        ? `объём выше SMA(${volSmaPeriod})`
        : `объём ниже SMA(${volSmaPeriod})`);
    }
    if (pocPrice != null) bits.push(`POC ${fmt(pocPrice, 2)}`);
    if (valPrice != null && vahPrice != null) bits.push(`VA ${fmt(valPrice, 2)}–${fmt(vahPrice, 2)}`);
    if (volVwapOn && lastVwap != null) bits.push(`VWAP ${fmt(lastVwap, 2)}`);
    note = bits.join(" · ") || note;
  }
  const title = document.getElementById("volRocTitle");
  if (title) {
    title.textContent = `VP 3D · ROC(${volRocPeriod}) + Vol SMA(${volSmaPeriod})${volVwapOn ? " · VWAP" : ""}`;
  }
  const paneLabel = document.getElementById("volRocPaneLabel");
  if (paneLabel) {
    paneLabel.textContent = `Подвал · ROC(${volRocPeriod}) + Vol SMA(${volSmaPeriod})`;
  }
  if (volRocStatusEl) {
    volRocStatusEl.innerHTML = `
      <h3 style="font-size:13px;margin:12px 0 6px">VP 3D + ROC/Vol SMA + VWAP</h3>
      <p class="hint">На цене только VWAP. В подвале — ROC(12) + Vol SMA(20), 3D объём и полки POC.</p>
      <div class="scroll"><table class="grid">
        <tr><th>Параметр</th><th>Значение</th></tr>
        <tr><td>ROC(${volRocPeriod})</td><td class="mono">${fmt(lastRoc, 2)}${lastRoc == null ? "" : "%"}</td></tr>
        <tr><td>VWAP</td><td class="mono">${volVwapOn ? fmt(lastVwap, 2) : "выкл"}</td></tr>
        <tr><td>Объём / SMA(${volSmaPeriod})</td><td class="mono">${fmt(lastVol, 0)} / ${fmt(lastAvg, 0)}</td></tr>
        <tr><td>POC</td><td class="mono">${fmt(pocPrice, 2)}</td></tr>
        <tr><td>Value Area</td><td class="mono">${fmt(valPrice, 2)} – ${fmt(vahPrice, 2)}</td></tr>
        <tr><td>Tilt / Width</td><td class="mono">${fmt(volTilt, 2)} / ${fmt(volWidth, 2)}</td></tr>
        <tr><td>Считывание</td><td>${esc(note)}</td></tr>
      </table></div>`;
  }
}

function ensureObvChart() {
  if (obvChart || !obvChartEl) return;
  obvChart = LightweightCharts.createChart(obvChartEl, Object.assign(chartBase(basementPaneHeight()), { height: basementPaneHeight() }));
  obvLineSeries = obvChart.addLineSeries({ color: "#1D3E6E", lineWidth: 2, title: "OBV" });
  obvSmaSeries = obvChart.addLineSeries({ color: "#8A5A12", lineWidth: 1, title: "SMA20" });
  bindRangeSync(obvChart);
  bindCrosshairSync(obvChart);
}

function applyObvPanel(bars) {
  if (!obvOn || !bars.length) {
    if (obvBox) obvBox.hidden = true;
    return;
  }
  if (obvBox) obvBox.hidden = false;
  ensureObvChart();
  const pack = computeObvSeries(bars);
  if (obvLineSeries) obvLineSeries.setData(linePoints(bars, pack.obv));
  if (obvSmaSeries) obvSmaSeries.setData(linePoints(bars, pack.obvSma20));
}

function refreshVolRocStatus() {
  if (!volRocOn || !volRocStatusEl) return;
  const meta = window.VolTerrain && VolTerrain.getMeta ? VolTerrain.getMeta() : null;
  if (!meta) return;
  const pocPrice = meta.pocPrice;
  const lastRoc = meta.lastRoc;
  const lastVol = meta.lastVol;
  const lastAvg = meta.lastAvg;
  const lastVwap = meta.lastVwap;
  const bits = [];
  if (lastRoc != null) bits.push("ROC(" + volRocPeriod + ") " + fmt(lastRoc, 2) + "%");
  if (lastVol != null && lastAvg != null) bits.push(lastVol >= lastAvg ? "объём выше SMA(" + volSmaPeriod + ")" : "объём ниже SMA(" + volSmaPeriod + ")");
  if (pocPrice != null) bits.push("POC " + fmt(pocPrice, 2));
  if (meta.valPrice != null && meta.vahPrice != null) bits.push("VA " + fmt(meta.valPrice, 2) + "–" + fmt(meta.vahPrice, 2));
  if (volVwapOn && lastVwap != null) bits.push("VWAP " + fmt(lastVwap, 2));
  volRocStatusEl.innerHTML = `
      <h3 style="font-size:13px;margin:12px 0 6px">VP 3D + ROC/Vol SMA + VWAP</h3>
      <p class="hint">На цене только VWAP. В подвале — ROC(12) + Vol SMA(20), 3D объём и полки POC.</p>
      <div class="scroll"><table class="grid">
        <tr><th>Параметр</th><th>Значение</th></tr>
        <tr><td>ROC(${volRocPeriod})</td><td class="mono">${fmt(lastRoc, 2)}${lastRoc == null ? "" : "%"}</td></tr>
        <tr><td>VWAP</td><td class="mono">${volVwapOn ? fmt(lastVwap, 2) : "выкл"}</td></tr>
        <tr><td>Объём / SMA(${volSmaPeriod})</td><td class="mono">${fmt(lastVol, 0)} / ${fmt(lastAvg, 0)}</td></tr>
        <tr><td>POC</td><td class="mono">${fmt(pocPrice, 2)}</td></tr>
        <tr><td>Value Area</td><td class="mono">${fmt(meta.valPrice, 2)} – ${fmt(meta.vahPrice, 2)}</td></tr>
        <tr><td>Tilt / Width</td><td class="mono">${fmt(volTilt, 2)} / ${fmt(volWidth, 2)}</td></tr>
        <tr><td>Считывание</td><td>${esc(bits.join(" · ") || "Нет данных")}</td></tr>
      </table></div>`;
}

function computeKennedy(bars) {
  if (!bars.length) return null;
  const closes = bars.map((b) => b.close);
  const ha = heikinAshi(bars);
  const haOpen = ha.map((b) => b.open);
  const haClose = ha.map((b) => b.close);
  const ema5 = ema(closes, 5);
  const sma10 = sma(closes, 10);
  const sma30 = sma(closes, 30);
  const haEmaOpen = ema(haOpen, 9);
  const haEmaClose = ema(haClose, 9);
  const rsi = rsiWilder(closes, 14);
  const rsiSma9 = sma(rsi, 9);
  const rsiEma45 = ema(rsi, 45);
  const stoch = stochastic(bars, 8, 5, 3);
  const obvPack = computeObvSeries(bars);
  const signals = [];
  for (let i = 1; i < bars.length; i++) {
    const k0 = stoch.k[i - 1], d0 = stoch.d[i - 1], k1 = stoch.k[i], d1 = stoch.d[i];
    if ([k0, d0, k1, d1, sma10[i], haEmaOpen[i], haEmaClose[i], rsi[i]].some((v) => v == null)) continue;
    const crossUp = k0 <= d0 && k1 > d1;
    const crossDown = k0 >= d0 && k1 < d1;
    const obvOkL = !kennedyObvFilter || (obvPack.obvSma20[i] != null && obvPack.obv[i] > obvPack.obvSma20[i]);
    const obvOkS = !kennedyObvFilter || (obvPack.obvSma20[i] != null && obvPack.obv[i] < obvPack.obvSma20[i]);
    if (bars[i].close > sma10[i] && haEmaClose[i] > haEmaOpen[i] && rsi[i] < 70 && crossUp && obvOkL) {
      signals.push({ time: bars[i].time, side: "L", index: i });
    }
    if (bars[i].close < sma10[i] && haEmaClose[i] < haEmaOpen[i] && rsi[i] > 25 && crossDown && obvOkS) {
      signals.push({ time: bars[i].time, side: "S", index: i });
    }
  }
  const last = bars.length - 1;
  let maTrend = "Боковик";
  if (ema5[last] != null && sma10[last] != null && sma30[last] != null) {
    if (ema5[last] > sma10[last] && sma10[last] > sma30[last]) maTrend = "Бычий";
    else if (ema5[last] < sma10[last] && sma10[last] < sma30[last]) maTrend = "Медвежий";
  }
  let priceVsSma10 = "нет";
  if (sma10[last] != null) priceVsSma10 = bars[last].close > sma10[last] ? "выше SMA10" : (bars[last].close < sma10[last] ? "ниже SMA10" : "на SMA10");
  let haBand = "нет";
  if (haEmaClose[last] != null && haEmaOpen[last] != null) {
    haBand = haEmaClose[last] > haEmaOpen[last] ? "HA_EMA_Close > HA_EMA_Open (бычья лента)" : (haEmaClose[last] < haEmaOpen[last] ? "HA_EMA_Close < HA_EMA_Open (медвежья лента)" : "HA лента плоская");
  }
  let signal = "Ожидание";
  const lastSig = signals.length ? signals[signals.length - 1] : null;
  if (lastSig && lastSig.index >= last - 3) signal = lastSig.side === "L" ? "LONG" : "SHORT";
  else if (
    sma10[last] != null && haEmaClose[last] != null && haEmaOpen[last] != null && rsi[last] != null &&
    stoch.k[last] != null && stoch.d[last] != null
  ) {
    if (bars[last].close > sma10[last] && haEmaClose[last] > haEmaOpen[last] && rsi[last] < 70 && stoch.k[last] > stoch.d[last]) signal = "LONG";
    else if (bars[last].close < sma10[last] && haEmaClose[last] < haEmaOpen[last] && rsi[last] > 25 && stoch.k[last] < stoch.d[last]) signal = "SHORT";
  }
  return {
    ema5, sma10, sma30, haEmaOpen, haEmaClose, rsi, rsiSma9, rsiEma45, stoch, signals,
    status: {
      maTrend, priceVsSma10, haBand,
      rsi: rsi[last], rsiSma9: rsiSma9[last], rsiEma45: rsiEma45[last],
      stochK: stoch.k[last], stochD: stoch.d[last],
      signal, close: bars[last].close, time: bars[last].time,
    },
  };
}

function applyKennedy(bars, eventMarkers) {
  if (kennedyStrategy || kennedyWeeklyOn || !kennedyOn || !bars.length) {
    return eventMarkers;
  }
  const pack = computeKennedy(bars);
  if (!pack) return eventMarkers;
  const up = getComputedStyle(root).getPropertyValue("--up").trim();
  const down = getComputedStyle(root).getPropertyValue("--down").trim();
  const blue = getComputedStyle(root).getPropertyValue("--blue").trim();
  const warn = getComputedStyle(root).getPropertyValue("--warn").trim();
  const muted = getComputedStyle(root).getPropertyValue("--muted").trim();
  kennedySeries.ema5 = priceChart.addLineSeries({ color: blue, lineWidth: 2, title: "", lastValueVisible: false, priceLineVisible: false });
  kennedySeries.sma10 = priceChart.addLineSeries({ color: warn, lineWidth: 2, title: "", lastValueVisible: false, priceLineVisible: false });
  kennedySeries.sma30 = priceChart.addLineSeries({ color: muted, lineWidth: 2, title: "", lastValueVisible: false, priceLineVisible: false });
  kennedySeries.haOpen = priceChart.addLineSeries({ color: down, lineWidth: 1, lineStyle: 2, title: "", lastValueVisible: false, priceLineVisible: false });
  kennedySeries.haClose = priceChart.addLineSeries({ color: up, lineWidth: 1, lineStyle: 2, title: "", lastValueVisible: false, priceLineVisible: false });
  kennedySeries.ema5.setData(linePoints(bars, pack.ema5));
  kennedySeries.sma10.setData(linePoints(bars, pack.sma10));
  kennedySeries.sma30.setData(linePoints(bars, pack.sma30));
  kennedySeries.haOpen.setData(linePoints(bars, pack.haEmaOpen));
  kennedySeries.haClose.setData(linePoints(bars, pack.haEmaClose));
  [pack.ema5, pack.sma10, pack.sma30, pack.haEmaOpen, pack.haEmaClose].forEach((arr) => {
    (arr || []).forEach((value, idx) => { if (bars[idx]) notePricePoint(bars[idx].time, value); });
  });
  const sigMarkers = pack.signals.map((sig) => ({
    time: sig.time,
    position: sig.side === "L" ? "belowBar" : "aboveBar",
    color: sig.side === "L" ? up : down,
    shape: sig.side === "L" ? "arrowUp" : "arrowDown",
    text: sig.side,
  }));
  const st = pack.status;
  const toneCls = st.signal === "LONG" ? "up" : (st.signal === "SHORT" ? "down" : "flat");
  kennedyStatusEl.innerHTML = `
    <h3 style="font-size:13px;margin:0 0 6px">Kennedy Trend</h3>
    <p class="hint">Тикер <span class="mono">${esc(currentTicker)}</span> · бар ${esc(st.time)} · close ${fmt(st.close, 4)}. EMA5 / SMA10 / SMA30 + лента EMA(9) Heikin-Ashi. Система «Тренд без шума» входит по смене цвета HA, закрытию выше EMA9 и развороту Jurik RSX.</p>
    <div class="scroll"><table class="grid">
      <tr><th>Параметр</th><th>Статус</th></tr>
      <tr><td>Тренд МА</td><td class="${st.maTrend === "Бычий" ? "up" : (st.maTrend === "Медвежий" ? "down" : "flat")}">${esc(st.maTrend)}</td></tr>
      <tr><td>Цена vs SMA10</td><td>${esc(st.priceVsSma10)}</td></tr>
      <tr><td>HA лента EMA9</td><td>${esc(st.haBand)}</td></tr>
      <tr><td>RSI(14)</td><td class="mono">${fmt(st.rsi, 2)}</td></tr>
      <tr><td>RSI SMA9 / EMA45</td><td class="mono">${fmt(st.rsiSma9, 2)} / ${fmt(st.rsiEma45, 2)}</td></tr>
      <tr><td>Stoch %K / %D</td><td class="mono">${fmt(st.stochK, 2)} / ${fmt(st.stochD, 2)}</td></tr>
      <tr><td>Текущий сигнал</td><td class="${toneCls}"><strong>${esc(st.signal)}</strong></td></tr>
      <tr><td>Сигналов L/S на ряде</td><td class="mono">${pack.signals.filter((s) => s.side === "L").length} / ${pack.signals.filter((s) => s.side === "S").length}</td></tr>
    </table></div>`;
  return eventMarkers.concat(sigMarkers).sort((a, b) => String(a.time).localeCompare(String(b.time)));
}

function highestLowest(bars, i, period) {
  const from = Math.max(0, i - period + 1);
  let hi = -Infinity, lo = Infinity;
  for (let j = from; j <= i; j++) {
    hi = Math.max(hi, bars[j].high);
    lo = Math.min(lo, bars[j].low);
  }
  return { hi, lo };
}

function percentR(bars, period) {
  return bars.map((_, i) => {
    if (i < period - 1) return null;
    const { hi, lo } = highestLowest(bars, i, period);
    if (hi === lo) return 50;
    return 100 * ((bars[i].close - lo) / (hi - lo));
  });
}

function bodyEngulfing(prev, curr) {
  if (!prev || !curr) return null;
  const prevBear = prev.close < prev.open;
  const prevBull = prev.close > prev.open;
  const currBull = curr.close > curr.open;
  const currBear = curr.close < curr.open;
  const prevTop = Math.max(prev.open, prev.close);
  const prevBot = Math.min(prev.open, prev.close);
  const currTop = Math.max(curr.open, curr.close);
  const currBot = Math.min(curr.open, curr.close);
  if (prevBear && currBull && currBot <= prevBot && currTop >= prevTop) return "EB";
  if (prevBull && currBear && currBot <= prevBot && currTop >= prevTop) return "ES";
  return null;
}

function computeDonch(bars) {
  if (!bars.length) return null;
  const period = 20;
  const hh = new Array(bars.length).fill(null);
  const ll = new Array(bars.length).fill(null);
  const mid = new Array(bars.length).fill(null);
  for (let i = 0; i < bars.length; i++) {
    if (i < period - 1) continue;
    const range = highestLowest(bars, i, period);
    hh[i] = range.hi;
    ll[i] = range.lo;
    mid[i] = (range.hi + range.lo) / 2;
  }
  const pr5 = percentR(bars, 5);
  const pr20 = percentR(bars, 20);
  const pr5Sma = sma(pr5, 10);
  const pr20Sma = sma(pr20, 10);
  const signals = [];
  const engulf = [];
  for (let i = 1; i < bars.length; i++) {
    const kind = bodyEngulfing(bars[i - 1], bars[i]);
    if (kind) engulf.push({ time: bars[i].time, side: kind, index: i });
    if (hh[i] == null || ll[i] == null) continue;
    const touchLow = bars[i].low <= ll[i] * 1.002;
    const touchHigh = bars[i].high >= hh[i] * 0.998;
    const crossUp = pr5[i - 1] != null && pr5Sma[i - 1] != null && pr5[i] != null && pr5Sma[i] != null
      && pr5[i - 1] <= pr5Sma[i - 1] && pr5[i] > pr5Sma[i];
    const crossDown = pr5[i - 1] != null && pr5Sma[i - 1] != null && pr5[i] != null && pr5Sma[i] != null
      && pr5[i - 1] >= pr5Sma[i - 1] && pr5[i] < pr5Sma[i];
    if (touchLow && (kind === "EB" || (crossUp && pr20[i] != null && pr20[i] < 50))) {
      signals.push({ time: bars[i].time, side: "DC+", index: i });
    }
    if (touchHigh && (kind === "ES" || (crossDown && pr20[i] != null && pr20[i] > 50))) {
      signals.push({ time: bars[i].time, side: "DC-", index: i });
    }
  }
  const last = bars.length - 1;
  const width = hh[last] != null && ll[last] != null ? (hh[last] - ll[last]) : null;
  const posPct = width && width > 0 ? 100 * ((bars[last].close - ll[last]) / width) : null;
  let zone = "середина канала";
  if (posPct != null) {
    if (posPct >= 80) zone = "верх канала / зона силы";
    else if (posPct <= 20) zone = "низ канала / зона слабости";
    else if (posPct >= 50) zone = "выше середины";
    else zone = "ниже середины";
  }
  return {
    hh, mid, ll, pr5, pr20, pr5Sma, pr20Sma, signals, engulf,
    status: {
      hh: hh[last], mid: mid[last], ll: ll[last], posPct, zone,
      pr5: pr5[last], pr5Sma: pr5Sma[last], pr20: pr20[last], pr20Sma: pr20Sma[last],
      close: bars[last].close, time: bars[last].time,
    },
  };
}

function applyDonch(bars, eventMarkers) {
  if (kennedyStrategy || !donchOn || !bars.length) return eventMarkers;
  const pack = computeDonch(bars);
  if (!pack) return eventMarkers;
  const up = getComputedStyle(root).getPropertyValue("--up").trim();
  const down = getComputedStyle(root).getPropertyValue("--down").trim();
  const blue = getComputedStyle(root).getPropertyValue("--blue").trim();
  const muted = getComputedStyle(root).getPropertyValue("--muted").trim();
  donchSeries.hh = priceChart.addLineSeries({ color: down, lineWidth: 2, title: "", lastValueVisible: false, priceLineVisible: false });
  donchSeries.mid = priceChart.addLineSeries({ color: blue, lineWidth: 1, lineStyle: 2, title: "", lastValueVisible: false, priceLineVisible: false });
  donchSeries.ll = priceChart.addLineSeries({ color: up, lineWidth: 2, title: "", lastValueVisible: false, priceLineVisible: false });
  donchSeries.hh.setData(linePoints(bars, pack.hh));
  donchSeries.mid.setData(linePoints(bars, pack.mid));
  donchSeries.ll.setData(linePoints(bars, pack.ll));
  [pack.hh, pack.mid, pack.ll].forEach((arr) => {
    (arr || []).forEach((value, idx) => { if (bars[idx]) notePricePoint(bars[idx].time, value); });
  });
  [pack.hh, pack.mid, pack.ll].forEach((arr) => {
    (arr || []).forEach((value, idx) => { if (bars[idx]) notePricePoint(bars[idx].time, value); });
  });
  const markers = [];
  pack.engulf.forEach((sig) => {
    markers.push({
      time: sig.time,
      position: sig.side === "EB" ? "belowBar" : "aboveBar",
      color: sig.side === "EB" ? up : down,
      shape: "circle",
      text: sig.side,
    });
  });
  pack.signals.forEach((sig) => {
    markers.push({
      time: sig.time,
      position: sig.side === "DC+" ? "belowBar" : "aboveBar",
      color: sig.side === "DC+" ? up : down,
      shape: sig.side === "DC+" ? "arrowUp" : "arrowDown",
      text: sig.side,
    });
  });
  const st = pack.status;
  donchStatusEl.innerHTML = `
    <h3 style="font-size:13px;margin:12px 0 6px">Donchian + %R</h3>
    <p class="hint">Тикер <span class="mono">${esc(currentTicker)}</span> · бар ${esc(st.time)}. Канал 20 + поглощения EB/ES и сигналы DC± у границ.</p>
    <div class="scroll"><table class="grid">
      <tr><th>Параметр</th><th>Статус</th></tr>
      <tr><td>HH / Mid / LL</td><td class="mono">${fmt(st.hh, 4)} / ${fmt(st.mid, 4)} / ${fmt(st.ll, 4)}</td></tr>
      <tr><td>Позиция в канале</td><td class="mono">${fmt(st.posPct, 1)}% · ${esc(st.zone)}</td></tr>
      <tr><td>%R(5) / SMA10</td><td class="mono">${fmt(st.pr5, 2)} / ${fmt(st.pr5Sma, 2)}</td></tr>
      <tr><td>%R(20) / SMA10</td><td class="mono">${fmt(st.pr20, 2)} / ${fmt(st.pr20Sma, 2)}</td></tr>
      <tr><td>Сигналов DC+ / DC−</td><td class="mono">${pack.signals.filter((s) => s.side === "DC+").length} / ${pack.signals.filter((s) => s.side === "DC-").length}</td></tr>
      <tr><td>Поглощений EB / ES</td><td class="mono">${pack.engulf.filter((s) => s.side === "EB").length} / ${pack.engulf.filter((s) => s.side === "ES").length}</td></tr>
    </table></div>`;
  return eventMarkers.concat(markers).sort((a, b) => String(a.time).localeCompare(String(b.time)));
}


function notePricePoint(time, value) {
  if (value == null || !Number.isFinite(Number(value))) return;
  priceScalePoints.push({ time, value: Number(value) });
}
function levelLine(times, value, color, width, style) {
  const series = priceChart.addLineSeries({
    color,
    lineWidth: width || 1,
    lineStyle: style == null ? 2 : style,
    lastValueVisible: false,
    priceLineVisible: false,
    crosshairMarkerVisible: false,
    title: "",
  });
  series.setData(times.map((time) => ({ time, value })));
  (times || []).forEach((time) => notePricePoint(time, value));
  return series;
}

function findPivotSwings(bars, left, right) {
  const swings = [];
  for (let i = left; i < bars.length - right; i++) {
    let isHigh = true, isLow = true;
    for (let j = i - left; j <= i + right; j++) {
      if (j === i) continue;
      if (bars[j].high >= bars[i].high) isHigh = false;
      if (bars[j].low <= bars[i].low) isLow = false;
    }
    if (isHigh) swings.push({ index: i, time: bars[i].time, price: bars[i].high, kind: "H" });
    if (isLow) swings.push({ index: i, time: bars[i].time, price: bars[i].low, kind: "L" });
  }
  return swings;
}

function pickMajorSwings(bars, count) {
  const raw = findPivotSwings(bars, 3, 3);
  if (!raw.length) return [];
  const span = Math.max(...bars.map((b) => b.high)) - Math.min(...bars.map((b) => b.low)) || 1;
  const scored = raw.map((s) => {
    const neighbors = raw.filter((o) => o !== s).slice(-6);
    let prominence = 0;
    neighbors.forEach((o) => { prominence = Math.max(prominence, Math.abs(s.price - o.price)); });
    return Object.assign({}, s, { score: prominence / span });
  }).sort((a, b) => b.score - a.score);
  const chosen = scored.slice(0, Math.max(count * 2, count)).sort((a, b) => a.index - b.index);
  // keep alternating kinds, take last `count`
  const alt = [];
  chosen.forEach((s) => {
    if (!alt.length || alt[alt.length - 1].kind !== s.kind) alt.push(s);
    else if (Math.abs(s.price - alt[alt.length - 1].price) > Math.abs(alt[alt.length - 1].price) * 0.002) alt[alt.length - 1] = s;
  });
  return alt.slice(-count);
}

function addCalendarDays(iso, days) {
  const d = new Date(String(iso) + "T12:00:00Z");
  if (Number.isNaN(d.getTime())) return String(iso);
  d.setUTCDate(d.getUTCDate() + days);
  return d.toISOString().slice(0, 10);
}

function atr14(bars) {
  const out = new Array(bars.length).fill(null);
  let prev = null;
  const trs = [];
  for (let i = 0; i < bars.length; i++) {
    const b = bars[i];
    const tr = prev == null ? (b.high - b.low) : Math.max(b.high - b.low, Math.abs(b.high - prev), Math.abs(b.low - prev));
    trs.push(tr);
    prev = b.close;
    if (i >= 13) {
      let sum = 0;
      for (let j = i - 13; j <= i; j++) sum += trs[j];
      out[i] = sum / 14;
    }
  }
  return out;
}

function gannFanUnit(bars, start) {
  // 1×1: диапазон окна делится на число свечей от GANN START до последней свечи.
  // ATR на свечу за длинное окно уводит веер к нулю и сжимает сами свечи.
  const from = Math.max(0, bars.length - VIEW_BARS);
  let hi = -Infinity, lo = Infinity;
  for (let i = from; i < bars.length; i++) {
    if (bars[i].high > hi) hi = bars[i].high;
    if (bars[i].low < lo) lo = bars[i].low;
  }
  const spanBars = Math.max(1, bars.length - 1 - start.index);
  const range = hi - lo;
  if (range > 0) return range / spanBars;
  const atr = atr14(bars);
  return atr[bars.length - 1] || atr[start.index] || (bars[bars.length - 1].high - bars[bars.length - 1].low) || 1;
}

function gannStartOf(bars) {
  const from = Math.max(0, bars.length - VIEW_BARS);
  let hi = -Infinity, lo = Infinity, hiI = from, loI = from;
  for (let i = from; i < bars.length; i++) {
    if (bars[i].high >= hi) { hi = bars[i].high; hiI = i; }
    if (bars[i].low <= lo) { lo = bars[i].low; loI = i; }
  }
  const last = bars[bars.length - 1].close;
  const useLow = Math.abs(last - lo) >= Math.abs(hi - last) ? false : true;
  // Главный экстремум цикла: тот, от которого цена ушла дальше.
  if ((hi - last) >= (last - lo)) return { index: hiI, time: bars[hiI].time, price: hi, kind: "H" };
  return { index: loI, time: bars[loI].time, price: lo, kind: "L" };
}

function swing2(bars) {
  const pts = [];
  let dir = 0;
  let extI = 0;
  for (let i = 1; i < bars.length; i++) {
    if (dir >= 0 && bars[i].high >= bars[extI].high) extI = i;
    if (dir <= 0 && bars[i].low <= bars[extI].low) extI = i;
    if (dir >= 0 && i >= 2 && bars[i].low < Math.min(bars[i - 1].low, bars[i - 2].low) && bars[extI].high > bars[i].high) {
      pts.push({ index: extI, time: bars[extI].time, price: bars[extI].high, kind: "H" });
      dir = -1;
      extI = i;
    } else if (dir <= 0 && i >= 2 && bars[i].high > Math.max(bars[i - 1].high, bars[i - 2].high) && bars[extI].low < bars[i].low) {
      pts.push({ index: extI, time: bars[extI].time, price: bars[extI].low, kind: "L" });
      dir = 1;
      extI = i;
    }
  }
  return pts;
}

function applyGannSwingFanBox(bars) {
  if (!bars.length) return;
  const start = gannStartOf(bars);
  const ink = "#5C4F38";
  const blue = "#1D3E6E";
  const gold = "#8A5A12";
  if (gannSwingOn) {
    const pts = swing2(bars).filter((p) => p.index >= start.index);
    if (pts.length >= 2) {
      const series = priceChart.addLineSeries({
        color: blue, lineWidth: 2, lastValueVisible: false, priceLineVisible: false, title: "",
      });
      series.setData(pts.map((p) => ({ time: p.time, value: p.price })));
      pts.forEach((p) => notePricePoint(p.time, p.price));
      gannSwingSeries.lines.push(series);
      const lastSwing = pts[pts.length - 1];
      const atrPack = computeAtrWilder(bars, 14);
      const atrLast = atrPack.atr[bars.length - 1];
      const stopPrice = atrLast != null
        ? (lastSwing.kind === "L" ? lastSwing.price - 1.5 * atrLast : lastSwing.price + 1.5 * atrLast)
        : lastSwing.price;
      const stop = levelLine(bars.map((b) => b.time), stopPrice, gold, 1, 2);
      stop.applyOptions({
        title: atrLast != null ? `ATR 1.5× = ${(1.5 * atrLast).toFixed(2)}` : "",
        lastValueVisible: false,
      });
      gannSwingSeries.lines.push(stop);
    }
  }
  const future = futureSessions(bars[bars.length - 1].time, Math.max(futurePadCount(), 90));
  const visibleFuture = future.slice(0, futurePadCount());
  if (gannFanOn) {
    const unit = gannFanUnit(bars, start);
    const sign = start.kind === "L" ? 1 : -1;
    const fans = [
      { name: "2×1", mult: 2 },
      { name: "1×1", mult: 1 },
      { name: "1×2", mult: 0.5 },
    ];
    fans.forEach((fan) => {
      const data = [];
      for (let i = start.index; i < bars.length; i++) {
        const value = start.price + sign * fan.mult * unit * (i - start.index);
        if (!(value > 0)) continue;
        data.push({ time: bars[i].time, value });
      }
      let lastPositive = null;
      visibleFuture.forEach((time, step) => {
        const value = start.price + sign * fan.mult * unit * (bars.length + step - start.index);
        if (!(value > 0)) return;
        data.push({ time, value });
        lastPositive = { time, value };
      });
      const positive = data.filter((pt) => pt.value > 0);
      const series = priceChart.addLineSeries({
        color: fan.mult === 1 ? blue : ink, lineWidth: fan.mult === 1 ? 2 : 1,
        lastValueVisible: false, priceLineVisible: false, title: "",
      });
      series.setData(positive.length ? positive : data.slice(0, 1));
      gannFanSeries.lines.push(series);
      if (fan.mult === 1 && lastPositive && lastPositive.time > bars[bars.length - 1].time) {
        rememberWindow(lastPositive.time, lastPositive.value, "Ганн 1×1");
      }
    });
  }
  if (gannBoxOn) {
    let hi = -Infinity, lo = Infinity;
    for (let i = start.index; i < bars.length; i++) {
      hi = Math.max(hi, bars[i].high);
      lo = Math.min(lo, bars[i].low);
    }
    const elapsed = Math.max(8, bars.length - 1 - start.index);
    const endIndex = Math.min(bars.length - 1 + futurePadCount(), bars.length - 1 + Math.min(futurePadCount() || 0, Math.max(8, Math.round(elapsed * 0.25))));
    const endTime = sessionDateAt(bars, endIndex, future) || bars[bars.length - 1].time;
    const boxTimes = chartTimes(bars).filter((time) => time >= start.time && time <= endTime);
    gannBoxSeries.lines.push(levelLine(boxTimes, hi, ink, 1, 0));
    gannBoxSeries.lines.push(levelLine(boxTimes, lo, ink, 1, 0));
    gannBoxSeries.lines.push(levelLine(boxTimes, (hi + lo) / 2, gold, 1, 2));
    const diagUp = priceChart.addLineSeries({ color: gold, lineWidth: 1, lineStyle: 2, lastValueVisible: false, priceLineVisible: false, title: "" });
    const diagDn = priceChart.addLineSeries({ color: ink, lineWidth: 1, lineStyle: 2, lastValueVisible: false, priceLineVisible: false });
    diagUp.setData([{ time: start.time, value: lo }, { time: endTime, value: hi }]);
    diagDn.setData([{ time: start.time, value: hi }, { time: endTime, value: lo }]);
    gannBoxSeries.lines.push(diagUp, diagDn);
    const edge = drawTimeWindow(bars, endTime, lo, hi, gold, "Цикл");
    if (edge) gannBoxSeries.lines.push(edge);
    rememberWindow(endTime, (hi + lo) / 2, "Коробка Ганна");
  }
  if (gannSwingOn || gannFanOn || gannBoxOn) {
    const swings = swing2(bars);
    const anchor = swings.length ? swings[swings.length - 1].index : start.index;
    [13, 21, 34, 55, 89].forEach((n) => {
      const date = sessionDateAt(bars, anchor + n, future);
      if (!date || date <= bars[bars.length - 1].time) return;
      if (visibleFuture.indexOf(date) < 0) return;
      const band = windowBand(bars);
      const mark = drawTimeWindow(bars, date, band.lo, band.hi, "rgba(138,90,18,0.7)", String(n) + " " + date.slice(5));
      if (mark) gannBoxSeries.lines.push(mark);
      rememberWindow(date, bars[bars.length - 1].close, "Ганн " + n + "д");
    });
  }
  if (gann9On) {
    const rootPx = Math.sqrt(Math.max(start.price, 1e-9));
    const times = bars.map((b) => b.time);
    const lastPx = bars[bars.length - 1].close;
    [0.25, 0.5, 1].forEach((step) => {
      const up = Math.pow(rootPx + step, 2);
      const dn = Math.pow(Math.max(rootPx - step, 0), 2);
      if (Math.abs(up - lastPx) / lastPx <= 0.25) gann9Series.lines.push(levelLine(times, up, ink, 1, 2));
      if (Math.abs(dn - lastPx) / lastPx <= 0.25) gann9Series.lines.push(levelLine(times, dn, ink, 1, 2));
    });
  }
}

function applyBorodenEma(bars) {
  if (!borodenEmaOn || bars.length < 34) return;
  const closes = bars.map((b) => b.close);
  const e8 = ema(closes, 8);
  const e34 = ema(closes, 34);
  borodenEmaSeries.ema8 = priceChart.addLineSeries({ color: "#1D3E6E", lineWidth: 2, title: "", lastValueVisible: false, priceLineVisible: false });
  borodenEmaSeries.ema34 = priceChart.addLineSeries({ color: "#8A5A12", lineWidth: 2, title: "", lastValueVisible: false, priceLineVisible: false });
  borodenEmaSeries.ema8.setData(linePoints(bars, e8));
  borodenEmaSeries.ema34.setData(linePoints(bars, e34));
  bars.forEach((bar, idx) => { notePricePoint(bar.time, e8[idx]); notePricePoint(bar.time, e34[idx]); });
}

function cciSeries(bars, period) {
  const tp = bars.map((b) => (b.high + b.low + b.close) / 3);
  const out = new Array(bars.length).fill(null);
  for (let i = period - 1; i < bars.length; i++) {
    let sum = 0;
    for (let j = i - period + 1; j <= i; j++) sum += tp[j];
    const mean = sum / period;
    let dev = 0;
    for (let j = i - period + 1; j <= i; j++) dev += Math.abs(tp[j] - mean);
    const md = dev / period;
    out[i] = md === 0 ? 0 : (tp[i] - mean) / (0.015 * md);
  }
  return out;
}

function ensureCciChart() {
  const el = document.getElementById("cciChart");
  if (!el || cciChart) return;
  cciChart = LightweightCharts.createChart(el, Object.assign(chartBase(basementPaneHeight()), { height: basementPaneHeight() }));
  cciLine = cciChart.addLineSeries({ color: "#1D3E6E", lineWidth: 2, priceLineVisible: false });
  cciHi = cciChart.addLineSeries({ color: "#8A5A12", lineWidth: 1, lineStyle: 2, priceLineVisible: false, lastValueVisible: false });
  cciLo = cciChart.addLineSeries({ color: "#8A5A12", lineWidth: 1, lineStyle: 2, priceLineVisible: false, lastValueVisible: false });
  bindRangeSync(cciChart);
  bindCrosshairSync(cciChart);
}

function applyCciPanel(bars) {
  const box = document.getElementById("cciBox");
  if (!cciOn || !bars.length) {
    if (box) box.style.display = "none";
    return;
  }
  if (box) box.style.display = "block";
  ensureCciChart();
  const values = cciSeries(bars, 14);
  cciLine.setData(linePoints(bars, values));
  cciHi.setData(bars.map((b) => ({ time: b.time, value: 100 })));
  cciLo.setData(bars.map((b) => ({ time: b.time, value: -100 })));
  try {
    const range = priceChart.timeScale().getVisibleLogicalRange();
    if (range) cciChart.timeScale().setVisibleLogicalRange(range);
  } catch (e) {}
}

function pctFrom(price, base) {
  if (!(price > 0) || !(base > 0)) return "—";
  const pct = (price / base - 1) * 100;
  return (pct > 0 ? "+" : "") + pct.toFixed(2).replace(".", ",") + "%";
}
function favorablePct(target, price, stop) {
  if (!(target > 0) || !(price > 0)) return "—";
  const short = stop > price;
  const pct = short ? (price - target) / price * 100 : (target - price) / price * 100;
  return (pct > 0 ? "+" : "") + pct.toFixed(2).replace(".", ",") + "%";
}
function nearestLevels(levels, price, dir, count) {
  const rows = levels.filter((v) => v > 0 && (dir > 0 ? v > price : v < price));
  rows.sort((a, b) => dir > 0 ? a - b : b - a);
  return rows.slice(0, count);
}
function elliottFive(bars) {
  if (!bars || bars.length < 40) return null;
  const ranges = bars.map((b) => b.high - b.low);
  const avg = ranges.slice(-40).reduce((s, v) => s + v, 0) / Math.min(40, ranges.length) || 1;
  const thr = avg * 1.8;
  const pivots = [];
  let mode = null;
  let extreme = bars[0];
  let extremeIdx = 0;
  for (let i = 1; i < bars.length; i++) {
    const b = bars[i];
    if (mode == null) {
      if (b.high - extreme.low >= thr) { mode = "H"; extreme = b; extremeIdx = i; }
      else if (extreme.high - b.low >= thr) { mode = "L"; extreme = b; extremeIdx = i; }
      continue;
    }
    if (mode === "H") {
      if (b.high >= extreme.high) { extreme = b; extremeIdx = i; }
      else if (extreme.high - b.low >= thr) {
        pivots.push({ index: extremeIdx, time: extreme.time, price: extreme.high, kind: "H" });
        mode = "L"; extreme = b; extremeIdx = i;
      }
    } else {
      if (b.low <= extreme.low) { extreme = b; extremeIdx = i; }
      else if (b.high - extreme.low >= thr) {
        pivots.push({ index: extremeIdx, time: extreme.time, price: extreme.low, kind: "L" });
        mode = "H"; extreme = b; extremeIdx = i;
      }
    }
  }
  const wave = pivots.slice(-6);
  if (wave.length < 5) return null;
  return wave.slice(-5);
}
function lastSwingLow(bars) {
  const lows = swing2(bars).filter((s) => s.kind === "L" && s.price < bars[bars.length - 1].close);
  return lows.length ? lows[lows.length - 1] : null;
}
function kennedyWavePlan(bars) {
  const i = bars.length - 1;
  const price = bars[i].close;
  const closes = bars.map((b) => b.close);
  const rsi = rsiWilder(closes, 14);
  const rsiSma9 = sma(rsi, 9);
  const rsiEma45 = ema(rsi, 45);
  const pr20 = percentR(bars, 20);
  const donch = computeDonch(bars) || { hh: [], mid: [], ll: [] };
  const engulf = i > 0 ? bodyEngulfing(bars[i - 1], bars[i]) : null;
  const rsiCrossUp = i > 0 && rsi[i - 1] != null && rsiSma9[i - 1] != null && rsi[i] != null && rsiSma9[i] != null
    && rsi[i - 1] <= rsiSma9[i - 1] && rsi[i] > rsiSma9[i];
  const five = elliottFive(bars);
  const lastPivot = five ? five[five.length - 1] : null;
  const corrLowSwing = lastSwingLow(bars);
  const corrLow = Math.min(
    bars[i].low,
    i > 0 ? bars[i - 1].low : bars[i].low,
    corrLowSwing ? corrLowSwing.price : bars[i].low,
    lastPivot && lastPivot.kind === "L" ? lastPivot.price : bars[i].low
  );
  let priorHH = null;
  if (i >= 20) priorHH = highestLowest(bars, i - 1, 20).hi;
  const scenarioA = engulf === "EB" && rsiCrossUp;
  const scenarioB = priorHH != null && price > priorHH
    && rsi[i] != null && rsiEma45[i] != null && rsi[i] > rsiEma45[i]
    && pr20[i] != null && pr20[i] > 50;
  const wave1 = five ? Math.abs(five[1].price - five[0].price) : Math.abs(price - corrLow) || price * 0.03;
  const projBase = corrLow;
  const tWave1 = projBase + wave1;
  const tWave2 = projBase + wave1 * 1.618;
  const mid = donch.mid[i];
  const ll = donch.ll[i];
  const stopB = mid != null && price > mid ? mid : (ll != null ? ll : price * 0.97);
  let entryText = "Сценарий А (ранний разворот волны 2/4/C): бычья свеча поглощения на конце коррекции + пересечение RSI(14) снизу вверх своей SMA(9). "
    + "Сценарий Б (трендовый пробой): закрытие свечи выше верхней границы Donchian 20 при удержании RSI(14) > EMA(45) и %R(20) > 50. "
    + "Выход: фиксация по целевой проекции волны или при обратном пересечении RSI(14) ниже SMA(9).";
  let stop = corrLow;
  let t1 = tWave1 > price ? tWave1 : price + wave1;
  let t2 = tWave2 > t1 ? tWave2 : t1 + wave1 * 0.618;
  if (scenarioA) {
    entryText = "Сейчас сценарий А: бычье поглощение и RSI(14) пересёк SMA(9) вверх. " + entryText;
    stop = corrLow;
  } else if (scenarioB) {
    entryText = "Сейчас сценарий Б: закрытие выше Donchian 20, RSI(14) выше EMA(45), %R(20) выше 50. " + entryText;
    stop = stopB;
    const width = priorHH != null && ll != null ? Math.max(priorHH - ll, price * 0.01) : wave1;
    t1 = price + width * 0.5;
    t2 = price + width;
  } else {
    entryText = "Сигнала входа на текущем баре нет. " + entryText;
  }
  if (!(stop < price)) stop = Math.min(corrLow, price * 0.985);
  return { entry: price, entryText, stop, t1, t2 };
}
function haNoisePlan(bars) {
  const i = bars.length - 1;
  const price = bars[i].close;
  const ha = heikinAshi(bars);
  const haClose = ha.map((b) => b.close);
  const haOpen = ha.map((b) => b.open);
  const emaClose = ema(haClose, 9);
  const emaOpen = ema(haOpen, 9);
  const rsx = jurikRsx(bars.map((b) => b.close), 14);
  const cur = ha[i];
  const prev = i > 0 ? ha[i - 1] : null;
  const turnedGreen = !!(prev && prev.close <= prev.open && cur.close > cur.open);
  const bodyBot = Math.min(cur.open, cur.close);
  const span = Math.max(cur.high - cur.low, Math.abs(price) * 1e-6);
  const noLowerWick = cur.close > cur.open && (bodyBot - cur.low) <= span * 0.02;
  const aboveEma = emaClose[i] != null && cur.close > emaClose[i];
  const bullRibbon = emaClose[i] != null && emaOpen[i] != null && emaClose[i] > emaOpen[i];
  const rsxTurnUp = i >= 2 && rsx[i] != null && rsx[i - 1] != null && rsx[i - 2] != null
    && rsx[i] > rsx[i - 1] && rsx[i - 1] <= rsx[i - 2];
  const live = turnedGreen && noLowerWick && aboveEma && bullRibbon && rsxTurnUp;
  const lows = swing2(bars).filter((s) => s.kind === "L").slice(-2);
  const swingStop = lows.length ? Math.min.apply(null, lows.map((s) => s.price)) : bars[i].low;
  const ribbonLow = emaOpen[i] != null ? emaOpen[i] : swingStop;
  let stop = Math.min(swingStop, ribbonLow);
  if (!(stop < price)) stop = price * 0.985;
  const highs = swing2(bars).filter((s) => s.kind === "H" && s.price > price);
  const t1 = highs.length ? highs[highs.length - 1].price : price + Math.abs(price - stop);
  const t2 = t1 + Math.abs(price - stop);
  const hold = emaClose[i] != null && cur.close >= emaClose[i];
  let entryText = "Вход: смена цвета Heikin-Ashi на зелёный без нижней тени, закрытие выше EMA(9), бычья лента на графике и разворот Jurik RSX(14) вверх. "
    + "Выход: удержание по тренду до первого закрытия свечи Heikin-Ashi обратно ниже EMA(9).";
  if (live) entryText = "Условия входа выполнены на текущем баре. " + entryText;
  else if (!hold) entryText = "HA уже закрылась ниже EMA(9) — позиция по системе не удерживается. " + entryText;
  else entryText = "Полного входа на текущем баре нет, тренд HA ещё выше EMA(9). " + entryText;
  return { entry: price, entryText, stop, t1, t2 };
}
function buildTradePlan(bars) {
  const last = bars[bars.length - 1];
  const price = last.close;
  const swings = swing2(bars);
  const lastSwing = swings.length ? swings[swings.length - 1] : null;
  const up = !lastSwing || lastSwing.kind === "L";
  const dir = up ? 1 : -1;
  const notes = {
    gann: {
      title: "Стратегия Ганна",
      idea: "Ганн ищет точку, где цена и время встречаются. GANN START — главный экстремум текущего окна, от него строятся свинг, веер 1×1 по цене и времени окна, квадрат 9 и сетка 1/8.",
      signs: ["Цена держится по нужную сторону линии 1×1.", "Свинг 2-bar не сломан, стоп стоит за последним свингом.", "Ближайшая цель совпадает с уровнем 1/8 или квадрата 9."],
      avoid: "Не входить против свинга и не двигать стоп внутрь последнего экстремума.",
    },
    boroden: {
      title: "Стратегия Кэролин Бороден",
      idea: "Setup + Trigger = Entry. Три сетапа: price cluster (≥3 Фибо в ~0.8%), symmetry (100% measured move по тренду), two-step (откат + проекция + расширение в одной зоне). Time cluster: 21/34/55/89/144 и 0.618 длительности свинга. Триггер: 8×34 EMA + пробой свинга; ROYAL — выше 50/200 SMA и 5>13 EMA; CCI(14) в согласии.",
      signs: ["Цена в зоне сетапа и time cluster (±1 дн).", "EMA8/34 кросс и пробой предыдущего свинга (или агрессивно 5/13).", "ROYAL и CCI не против сделки.", "Стоп ниже зоны или лоу триггера; цели 1.272 / 1.618 / 2.618."],
      avoid: "Зона без триггера — не сделка. Одиночный 0.618 без кластера — только внимание, не автовход.",
    },
    kennedy: {
      title: "Стратегия Кеннеди (Волны + Дончиан + RSI/%R)",
      idea: "Классика Джеффри Кеннеди: волна Эллиотта задаёт фазу, Donchian 20 и поглощение дают свечной триггер. Рядом с каналом стоят оба %R: быстрый %R(5) и медленный %R(20). Вход не запирается всеми индикаторами сразу — есть два альтернативных сценария. Сценарий А — ранний разворот волны 2/4/C: бычья свеча поглощения на конце коррекции и пересечение RSI(14) снизу вверх своей SMA(9). Сигнал Donchian DC+ смотрит касание нижней границы и либо поглощение, либо пересечение %R(5) вверх через SMA(10) при %R(20) ниже 50. Сценарий Б — трендовый пробой: закрытие выше верхней границы Donchian 20, пока RSI(14) держится выше EMA(45) и %R(20) выше 50.",
      signs: ["Сценарий А: поглощение EB на конце коррекции и RSI пересёк SMA9 вверх.", "Donchian DC+: касание нижней границы канала и пересечение %R(5) вверх через SMA(10), пока %R(20) ниже 50.", "Сценарий Б: закрытие над Donchian 20, RSI выше EMA45, %R(20) выше 50.", "Стоп стоит под минимумом коррекции или за средней/нижней границей Donchian — по выбранному сценарию."],
      avoid: "Не требовать одновременного согласия всех подвалов и не входить в сценарий Б, если RSI уже ниже EMA45 или %R(20) не выше 50.",
    },
    hatrend: {
      title: "Тренд без шума (Heikin-Ashi + Jurik RSX)",
      idea: "Сглаженная трендовая система. На свечах — лента Kennedy MA+HA. В подвалах — Heikin-Ashi с EMA9 и Jurik RSX(14). Вход только когда HA сменила цвет на зелёный без нижней тени, закрылась выше EMA(9), лента на графике бычья и RSX развернулся вверх.",
      signs: ["HA стала зелёной и без нижней тени.", "Закрытие HA выше EMA(9), лента EMA9 бычья.", "Jurik RSX(14) развернулся вверх."],
      avoid: "Не держать позицию после первого закрытия HA обратно ниже EMA(9) и не входить, если у зелёной HA есть нижняя тень.",
    },
    plummer: {
      title: "Стратегия Тони Пламмера",
      idea: "Пламмер описывает рынок как вибрацию вокруг оси равновесия. ±1.00 — нормальная пульсация, ±1.618 — эмоциональная кульминация. Толпа проходит три фазы: Ф1 шок и вход умных денег, Ф2 признание и ускорение после отката, Ф3 эйфория у границы ±1.618. Разворот засчитывается, когда цена вышла за ±1.618, вернулась внутрь канала и импульс в подвале RSI/Stoch сломался. Цель — ось равновесия и противоположная граница ±1.00. Ритм 13, 21, 34, 55 и 89 дней считается от последнего эмоционального пика или дна.",
      signs: ["Цена ушла к ±1.618 и вернулась внутрь канала.", "RSI или Stochastic показывают дивергенцию.", "Ближайшая дата Фибоначчи совпадает с возвратом к оси."],
      avoid: "Не покупать кульминацию у +1.618 и не продавать кульминацию у −1.618 без возврата внутрь канала.",
    },
    trend: {
      title: "Тренд и Диапазон",
      idea: "Сначала режим: Donchian 20 показывает канал, поглощение даёт свечной сигнал, фильтр S vs 200 Артура Хилла отделяет тренд от шума. Подвал Range Osc показывает, где цена внутри диапазона. Подвал Ehlers MADH читает разницу Hann-фильтров 8 и 21 вокруг нуля: пробой нуля вверх или вниз и ранний перегиб из зоны дальше ±2.5%.",
      signs: ["Закрытие за границей Donchian или отбой внутри канала.", "Фильтр S vs 200 не противоречит сделке.", "Range Osc выходит из края диапазона.", "MADH пересекает ноль или разворачивается из зоны дальше ±2.5%."],
      avoid: "Не открывать пробой, если цена закрылась обратно внутрь канала Donchian.",
    },
    sentiment: {
      title: "Сентимент и Макро",
      idea: "Макро LEI задаёт фон. Опционы Put/Call показываются только если у тикера есть книга, например у IMOEX. Для SBER и большинства акций пустой блок опционов скрыт.",
      signs: ["LEI не спорит с направлением цены.", "Если книга опционов есть, Put/Call не перегрет против сделки.", "Цена держит ближайший свинг."],
      avoid: "Не строить сделку на пустой опционной панели.",
    },
    wyckoff: {
      title: "Стратегия Вайкоффа",
      idea: "Вайкофф читает рынок через спрос, предложение и объём: накопление, рост, распределение и падение.",
      signs: ["Диапазон и фаза подписаны.", "Spring или UTAD видны на объёме.", "SOS или SOW закрепились за границей."],
      avoid: "Не входить только из-за прокола границы без возврата закрытия.",
    },
    volume: {
      title: "Объёмы и Кластеры",
      idea: "POC — цена, где прошло больше всего объёма. Полки кластеров — соседние зоны принятия цены. Вход имеет смысл от POC или сильной полки, цель — следующая полка.",
      signs: ["Цена подходит к POC или полке.", "ROC(12) не разворачивается против отбоя.", "Vol SMA(20) подтверждает интерес объёма."],
      avoid: "Не догонять цену в пустоте между полками.",
    },
  };
  let note = notes[activeStrategy];
  if (!note) return null;
  let entry = price;
  let entryText = "Вход по текущей цене после подтверждения сигнала.";
  let stop = lastSwing ? lastSwing.price : price * (up ? 0.97 : 1.03);
  let t1 = price * (up ? 1.03 : 0.97);
  let t2 = price * (up ? 1.06 : 0.94);
  if (activeStrategy === "gann") {
    const start = gannStartOf(bars);
    const gannUp = start.kind === "L";
    const gannDir = gannUp ? 1 : -1;
    const windowBars = bars.slice(-120);
    let gridHi = -Infinity;
    let gridLo = Infinity;
    windowBars.forEach((bar) => {
      if (bar.high > gridHi) gridHi = bar.high;
      if (bar.low < gridLo) gridLo = bar.low;
    });
    const gridSpan = gridHi - gridLo || price * 0.08;
    const levels = [];
    for (let k = 0; k <= 8; k++) levels.push(gridLo + gridSpan * k / 8);
    const pivot = pickMajorSwings(bars, 1)[0] || start;
    const rootPx = Math.sqrt(Math.max(pivot.price, 1e-9));
    [0.125, 0.25, 0.5, 0.75, 1].forEach((step) => {
      levels.push(Math.pow(rootPx + step, 2));
      levels.push(Math.pow(Math.max(rootPx - step, 0), 2));
    });
    const collectGann = (minPct) => {
      const picked = [];
      nearestLevels(levels, price, gannDir, 16).forEach((level) => {
        const farEnough = gannUp ? level >= price * (1 + minPct) : level <= price * (1 - minPct);
        const separated = !picked.length || Math.abs(level - picked[picked.length - 1]) / price >= minPct;
        if (farEnough && separated) picked.push(level);
      });
      return picked;
    };
    const spaced = collectGann(0.012).length >= 2 ? collectGann(0.012) : collectGann(0.004);
    entry = price;
    entryText = (gannUp ? "Лонг" : "Шорт") + " от GANN START " + fmt(start.price, 2) + ": отбой от 1×1 или ближайшего уровня сетки 1/8 и квадрата 9.";
    const protective = swing2(bars).filter((point) => gannUp ? point.kind === "L" && point.price < price : point.kind === "H" && point.price > price);
    stop = protective.length ? protective[protective.length - 1].price : (gannUp ? price * 0.985 : price * 1.015);
    t1 = spaced[0] || (gannUp ? price * 1.02 : price * 0.98);
    t2 = spaced[1] || (gannUp ? t1 * 1.02 : t1 * 0.98);
  } else if (activeStrategy === "boroden") {
    const a = swings.length >= 2 ? swings[swings.length - 2] : null;
    const b = lastSwing;
    entryText = "Вход после касания кластера и пересечения EMA8/EMA34. CCI(14) должен подтвердить импульс.";
    if (a && b) {
      const impulseUp = b.price >= a.price;
      t1 = a.price + (b.price - a.price) * 1.272;
      t2 = a.price + (b.price - a.price) * 1.618;
      stop = a.price;
      entryText = impulseUp
        ? "Импульс вверх от " + fmt(a.price, 2) + ". Вход после касания кластера и пересечения EMA8 выше EMA34. Стоп за началом импульса."
        : "Импульс вниз от " + fmt(a.price, 2) + ". Вход после касания кластера и пересечения EMA8 ниже EMA34. Стоп за началом импульса.";
    }
  } else if (activeStrategy === "kennedy") {
    const planK = kennedyWavePlan(bars);
    entry = planK.entry;
    entryText = planK.entryText;
    stop = planK.stop;
    t1 = planK.t1;
    t2 = planK.t2;
  } else if (activeStrategy === "hatrend") {
    const planH = haNoisePlan(bars);
    entry = planH.entry;
    entryText = planH.entryText;
    stop = planH.stop;
    t1 = planH.t1;
    t2 = planH.t2;
  } else if (activeStrategy === "plummer") {
    const pack = computePlummer(bars, 34);
    const rev = plummerReversal(bars, pack);
    const st = pack.status;
    const unit = st.vibUnit || Math.abs(price) * 0.01;
    if (rev && rev.side === "down" && price < rev.axis) {
      entryText = rev.text + ". Вход в лонг после возврата цены внутрь канала.";
      stop = Math.min(price, st.lower1618) - unit * 0.25;
      t1 = rev.axis;
      t2 = rev.opposite;
    } else if (rev && rev.side === "up" && price > rev.axis) {
      entryText = rev.text + ". Вход в шорт после возврата цены внутрь канала.";
      stop = Math.max(price, st.upper1618) + unit * 0.25;
      t1 = rev.axis;
      t2 = rev.opposite;
    } else if (price <= st.lower1) {
      entryText = "Цена у нижней границы канала. Лонг только после возврата внутрь и слома импульса в RSI/Stoch.";
      stop = Math.min(price, st.lower1618) - unit * 0.25;
      t1 = st.basis;
      t2 = st.upper1;
    } else if (price >= st.upper1) {
      entryText = "Цена у верхней границы канала. Шорт только после возврата внутрь и слома импульса в RSI/Stoch.";
      stop = Math.max(price, st.upper1618) + unit * 0.25;
      t1 = st.basis;
      t2 = st.lower1;
    } else if (price >= st.basis) {
      entryText = "Цена над осью равновесия. Рабочий план — возврат к оси и нижней границе −1.00, стоп за +1.618.";
      stop = st.upper1618;
      t1 = st.basis;
      t2 = st.lower1;
    } else {
      entryText = "Цена под осью равновесия. Рабочий план — возврат к оси и верхней границе +1.00, стоп за −1.618.";
      stop = st.lower1618;
      t1 = st.basis;
      t2 = st.upper1;
    }
  } else if (activeStrategy === "trend") {
    const donch = computeDonch(bars);
    const atrPct = computeAtrWilder(bars, 14).atrPct;
    const atrSma = sma(atrPct, 20);
    const li = bars.length - 1;
    const regime = atrPct[li] != null && atrSma[li] != null
      ? (atrPct[li] > atrSma[li] ? "режим тренда (ATR% > SMA20)" : "режим диапазона (ATR% ≤ SMA20)")
      : "";
    const i = bars.length - 1;
    const hh = donch.hh[i];
    const ll = donch.ll[i];
    const mid = donch.mid[i];
    const width = Math.max(hh - ll, price * 0.01);
    if (price >= hh * 0.998) {
      entryText = "Закрытие у верхней границы Donchian 20. Лонг по пробою, если S vs 200 не против сделки.";
      stop = mid;
      t1 = hh + width * 0.5;
      t2 = hh + width;
    } else if (price <= ll * 1.002) {
      entryText = "Цена у нижней границы Donchian 20. Отбой вверх к середине канала, если поглощение и S vs 200 не против.";
      stop = ll - width * 0.12;
      t1 = mid;
      t2 = hh;
    } else if (price >= mid) {
      entryText = "Цена в верхней половине канала. Лонг, пока закрытие держится над серединой Donchian и S vs 200 не против.";
      stop = ll;
      t1 = hh;
      t2 = hh + width * 0.5;
    } else {
      entryText = "Цена в нижней половине канала. Шорт, пока закрытие держится под серединой Donchian и S vs 200 не против.";
      stop = hh;
      t1 = ll;
      t2 = ll - width * 0.5;
    }
    if (regime) entryText = regime + ". " + entryText;
  } else if (activeStrategy === "sentiment") {
    entryText = optionsBookLabel(currentTicker).hasBook
      ? "Вход только когда Макро LEI и Put/Call смотрят в одну сторону."
      : "Для этой бумаги опционной книги нет. Ориентир — Макро LEI и удержание ближайшего свинга.";
    stop = lastSwing ? lastSwing.price : stop;
  } else if (activeStrategy === "wyckoff") {
    const wy = window.Wyckoff && Wyckoff.tradePlan ? Wyckoff.tradePlan(bars) : null;
    if (wy) {
      entry = wy.entry;
      entryText = wy.entryText;
      stop = wy.stop;
      t1 = wy.t1;
      t2 = wy.t2;
      if (wy.note) note = wy.note;
    }
  } else if (activeStrategy === "volume") {
    const meta = window.VolTerrain && VolTerrain.getMeta && VolTerrain.getMeta();
    const profile = window.VolTerrain && VolTerrain.getProfile && VolTerrain.getProfile();
    const poc = (meta && meta.pocPrice) || (profile && profile.pocPrice);
    const shelves = [];
    try {
      const state = window.ZoneClusters && ZoneClusters.getState && ZoneClusters.getState();
      const packZ = (state && state.lastPack) || (window.ZoneClusters && ZoneClusters.computeZoneClusters ? ZoneClusters.computeZoneClusters(bars, {}) : null);
      ((packZ && packZ.clusters) || []).forEach((row) => { if (row && row.price > 0) shelves.push(row.price); });
    } catch (e) {}
    entry = price;
    if (poc > 0 && price < poc) {
      entryText = "Цена ниже POC " + fmt(poc, 2) + ". Лонг от ближайшей полки к возврату на POC, без погони в пустоте.";
      const below = nearestLevels(shelves, price, -1, 1);
      stop = below[0] || (lastSwing && lastSwing.price < price ? lastSwing.price : price * 0.985);
      t1 = poc;
      const above = nearestLevels(shelves, poc, 1, 1);
      t2 = above[0] || poc * 1.02;
    } else if (poc > 0) {
      entryText = "Цена выше POC " + fmt(poc, 2) + ". Шорт от ближайшей полки к возврату на POC, без погони в пустоте.";
      const above = nearestLevels(shelves, price, 1, 1);
      stop = above[0] || (lastSwing && lastSwing.price > price ? lastSwing.price : price * 1.015);
      t1 = poc;
      const below = nearestLevels(shelves, poc, -1, 1);
      t2 = below[0] || poc * 0.98;
    } else {
      entryText = "Вход от сильной полки кластера, без погони между полками.";
    }
  }
  const rawPlan = { note, entry, entryText, stop, t1, t2, price };
  if (activeStrategy === "wyckoff") return rawPlan;
  return sanitizeTradePlan(rawPlan, bars);
}
function sanitizeTradePlan(plan, bars) {
  const price = plan.price;
  let longSide = plan.t1 > price || (plan.t1 === price && plan.stop < price);
  if (plan.t1 < price) longSide = false;
  if (longSide) {
    if (!(plan.stop < price)) {
      const swingLow = Math.min.apply(null, bars.slice(-15).map((bar) => bar.low));
      plan.stop = swingLow < price ? swingLow : price * 0.985;
    }
    if (!(plan.t1 > price * 1.002)) plan.t1 = price * 1.02;
    if (!(plan.t2 > plan.t1)) plan.t2 = plan.t1 * 1.015;
  } else {
    if (!(plan.stop > price)) {
      const swingHigh = Math.max.apply(null, bars.slice(-15).map((bar) => bar.high));
      plan.stop = swingHigh > price ? swingHigh : price * 1.015;
    }
    if (!(plan.t1 < price * 0.998)) plan.t1 = price * 0.98;
    if (!(plan.t2 < plan.t1)) plan.t2 = plan.t1 * 0.985;
  }
  return plan;
}
function paintPlanLines(plan) {
  clearTrackedPriceLines();
  if (!plan || !priceSeries || typeof priceSeries.createPriceLine !== "function") return;
  const labeled = [];
  [
    { price: plan.stop, title: "Стоп", color: "#A62626" },
    { price: plan.t1, title: "Цель 1", color: "#1B6B3A" },
    { price: plan.t2, title: "Цель 2", color: "#1D3E6E" },
  ].forEach((row) => {
    if (!(row.price > 0)) return;
    let y = null;
    let yPrice = null;
    try { y = priceSeries.priceToCoordinate(row.price); } catch (e) {}
    try { yPrice = priceSeries.priceToCoordinate(plan.price); } catch (e) {}
    const nearPrice = y != null && yPrice != null ? Math.abs(y - yPrice) < 34 : (plan.price > 0 && Math.abs(row.price - plan.price) / plan.price < 0.012);
    const nearOther = labeled.some((prev) => Math.abs(prev - (y == null ? row.price : y)) < 34);
    const showLabel = !nearPrice && !nearOther && labeled.length < 3;
    if (showLabel) labeled.push(y == null ? row.price : y);
    trackPriceLine(priceSeries, priceSeries.createPriceLine({
      price: row.price, color: row.color, lineWidth: 1, lineStyle: 2, axisLabelVisible: showLabel, title: showLabel ? row.title : "",
    }));
  });
}
function renderStrategyCard(bars) {
  const card = document.getElementById("strategyCard");
  if (!card) return;
  if (!activeStrategy || !bars.length) {
    card.classList.remove("is-on");
    card.innerHTML = "";
    clearTrackedPriceLines();
    return;
  }
  const plan = buildTradePlan(bars);
  if (!plan) return;
  const risk = plan.price > 0 && plan.stop > 0 ? Math.abs(plan.price - plan.stop) / plan.price * 100 : null;
  card.classList.add("is-on");
  const planTitle = activeStrategy === "wyckoff"
    ? "Торговый план по стратегии Вайкоффа · " + esc(currentTicker)
    : "Торговый план по активной стратегии · " + esc(plan.note.title) + " · " + esc(currentTicker);
  card.innerHTML = "<h3>" + planTitle + "</h3>"
    + "<div class=\"plan-grid\">"
    + "<div class=\"plan-block\"><h4>🟢 Точка и условие входа</h4><span class=\"plan-price\">" + fmt(plan.entry, 2) + " ₽</span><p>" + esc(plan.entryText) + "</p></div>"
    + "<div class=\"plan-block\"><h4>🛑 Защитный стоп-лосс</h4><span class=\"plan-price\">" + fmt(plan.stop, 2) + " ₽</span><p>Риск от текущей цены: " + (risk == null ? "—" : risk.toFixed(2).replace(".", ",") + "%") + "</p></div>"
    + "<div class=\"plan-block\"><h4>🎯 Цели движения</h4><span class=\"plan-price\">Цель 1 · " + fmt(plan.t1, 2) + " ₽</span><p>Потенциал " + (activeStrategy === "wyckoff" ? favorablePct(plan.t1, plan.price, plan.price - 1) : favorablePct(plan.t1, plan.price, plan.stop)) + "</p><span class=\"plan-price\">Цель 2 · " + fmt(plan.t2, 2) + " ₽</span><p>Потенциал " + (activeStrategy === "wyckoff" ? favorablePct(plan.t2, plan.price, plan.price - 1) : favorablePct(plan.t2, plan.price, plan.stop)) + "</p></div>"
    + "<div class=\"plan-block plan-note\"><h4>📖 Подробное объяснение стратегии</h4><p>" + esc(plan.note.idea) + "</p><p><strong>Три признака на графике</strong></p><ul>"
    + plan.note.signs.map((s) => "<li>" + esc(s) + "</li>").join("")
    + "</ul><p><strong>Чего не делать.</strong> " + esc(plan.note.avoid) + "</p></div>"
    + "</div>"
    + futureWindowsHtml(bars);
  paintPlanLines(plan);
}
function futureWindowsHtml(bars) {
  if (!bars.length || (activeStrategy !== "gann" && activeStrategy !== "boroden" && activeStrategy !== "plummer")) return "";
  const last = bars[bars.length - 1].time;
  const seen = new Set();
  const rows = lastFutureWindows
    .filter((row) => row.date > last && row.price > 0)
    .sort((a, b) => String(a.date).localeCompare(String(b.date)))
    .filter((row) => {
      const key = row.date + "|" + row.label;
      if (seen.has(key)) return false;
      seen.add(key);
      return true;
    });
  const targets = rows.filter((row) => row.label === "Target 1" || row.label === "Target 2");
  const windows = rows.filter((row) => row.label !== "Target 1" && row.label !== "Target 2").slice(0, 3);
  const shown = windows.concat(activeStrategy === "boroden" ? targets : []);
  if (!shown.length) return "<p><strong>Ближайшие окна разворота в будущем:</strong> в ближайшие 30 сессий отдельных дат нет.</p>";
  const text = shown.map((row) => row.date + " · " + row.label + " · " + fmt(row.price, 2)).join("; ");
  return "<p><strong>Ближайшие окна разворота в будущем:</strong> " + esc(text) + "</p>";
}
function setFlagButton(id, on) {
  const el = document.getElementById(id);
  if (el) el.classList.toggle("active", !!on);
}

function applyStrategy(name) {
  if (window.Pivots && Pivots.close) Pivots.close();
  clearAllIndicators();
  activeStrategy = name;
  if (name === "gann") {
    gannSwingOn = true; gannFanOn = true; gann9On = true; gann18On = true;
  } else if (name === "boroden") {
    borodenOn = true; borodenEmaOn = true; cciOn = true;
  } else if (name === "kennedy") {
    elliottOn = true; donchOn = true; rsiStochOn = true; pctROn = true; pctRFastOn = true;
    rsiStochMode = "rsi";
    document.querySelectorAll("#rsiStochMode button").forEach((el) => {
      el.classList.toggle("active", el.getAttribute("data-pane") === "rsi");
    });
    const rsiTitle = document.getElementById("rsiStochTitle");
    if (rsiTitle) rsiTitle.textContent = "Панель RSI (14 / SMA9 / EMA45)";
  } else if (name === "hatrend") {
    kennedyOn = true; haOn = true; rsxOn = true;
  } else if (name === "plummer") {
    plummerOn = true; rsiStochOn = true;
  } else if (name === "wyckoff") {
    wyckoffOn = true;
    if (window.Wyckoff && Wyckoff.setOn) Wyckoff.setOn(true);
  } else if (name === "trend") {
    donchOn = true; hillOn = true; madhOn = true;
    if (window.RangeOscillator && RangeOscillator.setOn) RangeOscillator.setOn(true);
  } else if (name === "sentiment") {
    optOn = !!(currentTicker && optionsBookLabel(currentTicker).hasBook);
    if (window.MacroRadar && MacroRadar.syncCandleOverlay) MacroRadar.syncCandleOverlay(true);
    if (typeof parkSentimentHub === "function") parkSentimentHub("candles");
  } else if (name === "volume") {
    volRocOn = true;
    if (window.ZoneClusters && ZoneClusters.setOn) ZoneClusters.setOn(true);
  } else if (name === "rowland") {
    if (window.Rowland && Rowland.open) Rowland.open();
  } else if (name === "structure") {
    if (window.Rowland && Rowland.openStructure) Rowland.openStructure();
    else if (window.Rowland && Rowland.open) Rowland.open();
  }
  setFlagButton("btnGannSwing", gannSwingOn);
  setFlagButton("btnGannFan", gannFanOn);
  setFlagButton("btnGann9", gann9On);
  setFlagButton("btnGann18", gann18On);
  setFlagButton("btnGannBox", gannBoxOn);
  setFlagButton("btnBoroden", borodenOn);
  setFlagButton("btnBorodenEma", borodenEmaOn);
  setFlagButton("btnCci", cciOn);
  setFlagButton("btnElliott", elliottOn);
  setFlagButton("btnPlummer", plummerOn);
  setFlagButton("btnPlummer618", plummer618On);
  setFlagButton("btnKennedy", kennedyOn);
  setFlagButton("btnKennedyWeekly", kennedyWeeklyOn);
  setFlagButton("btnDonch", donchOn);
  setFlagButton("btnPctR", pctROn);
  setFlagButton("btnRsiStoch", rsiStochOn);
  setFlagButton("btnHill", hillOn);
  setFlagButton("btnFair", fairOn);
  setFlagButton("btnOpt", optOn);
  setFlagButton("btnRsx", rsxOn);
  setFlagButton("btnMadh", madhOn);
  setFlagButton("btnVolRoc", volRocOn);
  setFlagButton("btnWyckoff", wyckoffOn);
  setFlagButton("btnHa", haOn);
  setFlagButton("btnLeiBasement", name === "sentiment");
  setFlagButton("btnOnlineRecursion", false);
  setFlagButton("btnRangeOsc", name === "trend");
  setFlagButton("btnPhaseTrail", false);
  setFlagButton("btnZoneClusters", name === "volume");
  document.querySelectorAll("#strategyBar button[data-strategy]").forEach((el) => {
    el.classList.toggle("active", el.getAttribute("data-strategy") === name);
  });
  if (fairModeEl) fairModeEl.style.display = fairOn ? "flex" : "none";
  if (currentTicker) showTicker(currentTicker);
}
window.rowlandBack = function () { clearAllIndicators(); };
window.pivotBack = function () { clearAllIndicators(); };
function bindPivotButton(id, method) {
  const btn = document.getElementById(id);
  if (!btn) return;
  btn.addEventListener("click", () => {
    const open = btn.classList.contains("active");
    clearAllIndicators();
    if (open) return;
    if (window.Pivots && Pivots.open) Pivots.open(method);
    btn.classList.add("active");
  });
}
bindPivotButton("btnFibPivots", "fib");
bindPivotButton("btnDemarkPivots", "demark");

document.querySelectorAll("#strategyBar button[data-strategy]").forEach((btn) => {
  if (btn.getAttribute("data-strategy") === "clear") return;
  btn.addEventListener("click", () => {
    const name = btn.getAttribute("data-strategy");
    if (activeStrategy === name) clearAllIndicators();
    else applyStrategy(name);
  });
});
const btnAllIndicators = document.getElementById("btnAllIndicators");
if (btnAllIndicators) btnAllIndicators.addEventListener("click", () => {
  const panel = document.getElementById("manualIndicators");
  if (!panel) return;
  panel.classList.toggle("is-open");
  btnAllIndicators.classList.toggle("active", panel.classList.contains("is-open"));
});
function bindManualFlag(id, setter) {
  const el = document.getElementById(id);
  if (!el) return;
  el.addEventListener("click", () => {
    setter();
    if (currentTicker) showTicker(currentTicker);
  });
}
bindManualFlag("btnGannSwing", () => { gannSwingOn = !gannSwingOn; setFlagButton("btnGannSwing", gannSwingOn); });
bindManualFlag("btnGannFan", () => { gannFanOn = !gannFanOn; setFlagButton("btnGannFan", gannFanOn); });
bindManualFlag("btnGannBox", () => { gannBoxOn = !gannBoxOn; setFlagButton("btnGannBox", gannBoxOn); });
bindManualFlag("btnBorodenEma", () => { borodenEmaOn = !borodenEmaOn; setFlagButton("btnBorodenEma", borodenEmaOn); });
bindManualFlag("btnCci", () => { cciOn = !cciOn; setFlagButton("btnCci", cciOn); });

function applyGannSquare9(bars) {
  // Не рисуем диагональные лучи на холсте — только карточка расчёта под графиком.
  if (gannStatusEl) gannStatusEl.innerHTML = "";
  const card = document.getElementById("gann9Card");
  if (card) {
    card.classList.toggle("is-on", !!gann9On);
    if (!gann9On) card.innerHTML = "";
  }
  if (!gann9On || !bars.length) return;
  const pivot = pickMajorSwings(bars, 1)[0] || { price: bars[bars.length - 1].close, time: bars[bars.length - 1].time, kind: "C", index: bars.length - 1 };
  const root = Math.sqrt(Math.max(pivot.price, 1e-9));
  const angles = [
    { deg: 45, step: 0.125 },
    { deg: 90, step: 0.25 },
    { deg: 180, step: 0.5 },
    { deg: 270, step: 0.75 },
    { deg: 360, step: 1.0 },
  ];
  const levelRows = angles.map((ang) => {
    const up = Math.pow(root + ang.step, 2);
    const down = Math.pow(Math.max(root - ang.step, 0), 2);
    return { deg: ang.deg, up, down };
  });
  const revDays = [45, 90, 180, 270, 360];
  const revRows = revDays.map((d) => ({
    deg: d,
    date: addCalendarDays(pivot.time, d),
    bar: (pivot.index != null && pivot.index + d < bars.length) ? bars[pivot.index + d].time : "вне окна",
  }));
  const html = `
    <h3>Квадрат 9 Ганна · уровни (без лучей на графике)</h3>
    <p class="hint">Опорный экстремум <strong>${esc(pivot.kind)}</strong> @ <span class="mono">${fmt(pivot.price, 4)}</span> · ${esc(pivot.time)}. Цены: (√P ± δ)², δ = угол/360.</p>
    <div class="scroll"><table class="grid">
      <tr><th>Угол</th><th class="num">Уровень вверх</th><th class="num">Уровень вниз</th></tr>
      ${levelRows.map((r) => `<tr><td>${r.deg}°</td><td class="num mono">${fmt(r.up, 4)}</td><td class="num mono">${fmt(r.down, 4)}</td></tr>`).join("")}
    </table></div>
    <p class="hint" style="margin-top:8px">Контрольные даты разворота от пивота (календарные дни / бар в окне):</p>
    <div class="scroll"><table class="grid">
      <tr><th>Цикл</th><th>Дата (календ.)</th><th>Бар в ряде</th></tr>
      ${revRows.map((r) => `<tr><td>${r.deg}°</td><td class="mono">${esc(r.date)}</td><td class="mono">${esc(r.bar)}</td></tr>`).join("")}
    </table></div>`;
  if (card) card.innerHTML = html;
  if (gannStatusEl) gannStatusEl.innerHTML = `<h3 style="font-size:13px;margin:12px 0 6px">Квадрат 9 Ганна</h3><p class="hint">Лучи на холсте отключены. Карточка уровней — под графиком свечей.</p>`;
}

function applyGannGrid18(bars) {
  if (!gann18On || !bars.length) {
    if (!gann9On && gannStatusEl && !gannStatusEl.innerHTML) gannStatusEl.innerHTML = "";
    return;
  }
  const windowBars = bars.slice(-120);
  let hi = -Infinity, lo = Infinity, hiT = "", loT = "";
  windowBars.forEach((b) => {
    if (b.high >= hi) { hi = b.high; hiT = b.time; }
    if (b.low <= lo) { lo = b.low; loT = b.time; }
  });
  const times = chartTimes(bars);
  const span = hi - lo || 1;
  const fracs = [0, 0.125, 0.25, 0.375, 0.5, 0.625, 0.75, 0.875, 1];
  fracs.forEach((f) => {
    const v = lo + span * f;
    const isMid = Math.abs(f - 0.5) < 1e-9;
    const isEdge = f === 0 || f === 1;
    gann18Series.lines.push(levelLine(times, v, isMid ? "#A62626" : (isEdge ? "#1C1915" : "#8A5A12"), isMid ? 2 : 1, isMid ? 0 : 2));
  });
  const extra = `
    <h3 style="font-size:13px;margin:12px 0 6px">Сетка Ганна 1/8 (50%)</h3>
    <p class="hint">Диапазон ${esc(loT)}→${esc(hiT)}: Low <span class="mono">${fmt(lo, 4)}</span> … High <span class="mono">${fmt(hi, 4)}</span>. Красная — 4/8 (50%).</p>`;
  if (gannStatusEl) gannStatusEl.innerHTML = (gannStatusEl.innerHTML || "") + extra;
}

function applyBoroden(bars, eventMarkers) {
  if (borodenStatusEl) borodenStatusEl.innerHTML = "";
  if (!borodenOn || bars.length < 30) return eventMarkers;
  const swings = borodenSwingSet(bars);
  if (swings.length < 2) return eventMarkers;
  const times = chartTimes(bars);
  const future = futureSessions(bars[bars.length - 1].time, Math.max(futurePadCount(), 90));
  const visibleFuture = future.slice(0, futurePadCount());
  lastBorodenTargets = [];
  const lastPx = bars[bars.length - 1].close || 1;
  const tol = borodenClusterTol(lastPx);
  const trend = borodenTrendDir(swings);
  const allLevels = [];
  for (let i = 1; i < swings.length; i++) {
    const a = swings[i - 1], b = swings[i];
    const series = priceChart.addLineSeries({
      color: "#1D3E6E", lineWidth: 2, lastValueVisible: false, priceLineVisible: false, crosshairMarkerVisible: false,
    });
    series.setData([{ time: a.time, value: a.price }, { time: b.time, value: b.price }]);
    borodenSeries.swings.push(series);
    BORODEN_RETR.forEach((f) => {
      allLevels.push({ value: a.price + (b.price - a.price) * f, fib: f, kind: "ret" });
    });
    BORODEN_EXT.forEach((f) => {
      allLevels.push({ value: a.price + (b.price - a.price) * f, fib: f, kind: "ext" });
    });
    allLevels.push({ value: a.price + (b.price - a.price) * 1.0, fib: 1, kind: "proj" });
  }
  const sym = borodenSymmetryLevel(swings, trend);
  if (sym) allLevels.push({ value: sym.value, fib: 1, kind: sym.kind });
  const twoStep = borodenTwoStepZone(swings, tol);
  if (twoStep) allLevels.push({ value: twoStep.mid, fib: 0, kind: "2step" });
  const clusters = borodenClusterGroups(allLevels, tol);
  clusters.forEach((c) => {
    borodenSeries.clusters.push(levelLine(times, c.mid, "#A62626", 2, 0));
  });
  if (sym && clusters.every((c) => Math.abs(c.mid - sym.value) > tol)) {
    borodenSeries.clusters.push(levelLine(times, sym.value, "#5C4F38", 2, 2));
  }
  if (twoStep && clusters.every((c) => Math.abs(c.mid - twoStep.mid) > tol)) {
    borodenSeries.clusters.push(levelLine(times, twoStep.mid, "#1D3E6E", 2, 2));
  }
  const zonePrice = clusters.length ? clusters[0].mid : (sym ? sym.value : (twoStep ? twoStep.mid : null));
  const triggers = borodenTriggerPack(bars, swings, zonePrice, trend);
  const timeClusters = borodenTimeClusterHits(bars, swings);
  const pivotalTime = timeClusters.find((t) => t.time >= bars[Math.max(0, bars.length - 5)].time && t.weight >= 2);
  // time clusters from swing durations; past cycles roll forward into the 30-session field
  const markers = [];
  if (swings.length >= 3) {
    const a = swings[swings.length - 3];
    const b = swings[swings.length - 2];
    const c = swings[swings.length - 1];
    const d1 = b.index - a.index;
    const d2 = c.index - b.index;
    [0.382, 0.5, 0.618, 1.0, 1.618].forEach((f) => {
      const idx = Math.round(c.index + (d1 + d2) * 0.5 * f);
      const date = sessionDateAt(bars, idx, future);
      if (!date || date > bars[bars.length - 1].time) return;
      markers.push({
        time: date,
        position: "aboveBar",
        color: "#8A5A12",
        shape: "square",
        text: "T" + f,
      });
    });
  }
  if (visibleFuture.length) {
    const band = windowBand(bars);
    futureBorodenDates(bars, swings, future, visibleFuture).forEach((row) => {
      const mark = drawTimeWindow(bars, row.date, band.lo, band.hi, "rgba(138,90,18,0.85)", "TIME " + row.label + " " + row.date.slice(5));
      if (mark) borodenSeries.timeMarks.push(mark);
      rememberWindow(row.date, bars[bars.length - 1].close, "Бороден " + row.label);
    });
  }
  if (swings.length >= 2 && visibleFuture.length) {
    const a = swings[swings.length - 2];
    const b = swings[swings.length - 1];
    const t1 = a.price + (b.price - a.price) * 1.272;
    const t2 = a.price + (b.price - a.price) * 1.618;
    const targetTimes = [bars[bars.length - 1].time].concat(visibleFuture);
    const line1 = levelLine(targetTimes, t1, "#A62626", 2, 0);
    const line2 = levelLine(targetTimes, t2, "#1D3E6E", 2, 2);
    line1.applyOptions({ title: "", lastValueVisible: false });
    line2.applyOptions({ title: "", lastValueVisible: false });
    borodenSeries.targets.push(line1, line2);
    if (t1 > 0) lastBorodenTargets.push(t1);
    if (t2 > 0) lastBorodenTargets.push(t2);
    rememberWindow(visibleFuture[Math.min(12, visibleFuture.length - 1)], t1, "Target 1");
    rememberWindow(visibleFuture[Math.min(20, visibleFuture.length - 1)], t2, "Target 2");
  }
  const setupBits = [];
  if (clusters.length) setupBits.push("Price cluster ×" + clusters[0].count + " @ " + fmt(clusters[0].mid, 2));
  else if (sym) setupBits.push("Symmetry 100% @ " + fmt(sym.value, 2));
  if (twoStep) setupBits.push("Two-step ×" + twoStep.hits + " @ " + fmt(twoStep.mid, 2));
  const setupOk = clusters.length || sym || twoStep;
  const triggerOk = triggers.triggerLong || triggers.triggerShort;
  const entryOk = setupOk && triggerOk;
  const dirLabel = trend > 0 ? "аптренд" : trend < 0 ? "даунтренд" : "бок";
  if (borodenStatusEl) {
    borodenStatusEl.innerHTML = `
      <h3 style="font-size:13px;margin:12px 0 6px">Бороден · Setup + Trigger = Entry</h3>
      <p class="hint"><strong>Принцип:</strong> зона Фибо без триггера — не сделка. Зона + подтверждение разворота (8/34 EMA, пробой свинга, CCI) = вход; стоп ниже зоны/лоу триггера.</p>
      <p class="hint">Тренд: <span class="mono">${dirLabel}</span>
        · Setup: <span class="mono">${setupOk ? setupBits.join(" · ") : "нет (ждём кластер / симметрию / two-step)"}</span>
        · Trigger: <span class="mono">${triggerOk ? (triggers.triggerLong ? "LONG ✓" : "SHORT ✓") : "нет"}</span>
        · <span class="mono">${entryOk ? "ENTRY OK" : "ждём"}</span></p>
      <div class="scroll"><table class="grid">
        <tr><th>Сетап</th><th>Статус</th><th>Уровень</th></tr>
        <tr><td>1 · Price cluster (≥3 Фибо в ~0.8%)</td><td>${clusters.length ? "да" : "—"}</td><td class="mono">${clusters.length ? fmt(clusters[0].mid, 4) : "—"}</td></tr>
        <tr><td>2 · Symmetry (100% measured move)</td><td>${sym ? "да" : "—"}</td><td class="mono">${sym ? fmt(sym.value, 4) : "—"}</td></tr>
        <tr><td>3 · Two-step (зигзаг + 3 совпадения)</td><td>${twoStep ? "да" : "—"}</td><td class="mono">${twoStep ? fmt(twoStep.mid, 4) : "—"}</td></tr>
        <tr><td colspan="3">Time cluster (±1 дн): <span class="mono">${timeClusters.length ? timeClusters.map((t) => t.time.slice(5) + "×" + t.weight).join(", ") : "—"}</span>
        ${pivotalTime ? " · <strong>pivotal</strong> " + esc(pivotalTime.time) : ""}</td></tr>
        <tr><td>8/34 EMA кросс</td><td>${triggers.crossUp ? "вверх" : triggers.crossDn ? "вниз" : "—"}</td><td class="mono">5/13: ${triggers.aggUp ? "↑" : triggers.aggDn ? "↓" : "—"}</td></tr>
        <tr><td>ROYAL (200/50 SMA + 5/13)</td><td>${triggers.royalLong ? "лонг" : triggers.royalShort ? "шорт" : "—"}</td><td class="mono">CCI(14): ${triggers.cciVal != null ? fmt(triggers.cciVal, 1) : "—"}</td></tr>
        <tr><td>Overnight 30m 8&lt;34</td><td colspan="2">${triggers.overnightRisk ? "лонг на ночь не держать" : "ок"}</td></tr>
        <tr><td>Стоп (черновик)</td><td colspan="2" class="mono">${triggers.triggerLong && triggers.stopLong ? fmt(triggers.stopLong, 2) : triggers.triggerShort && triggers.stopShort ? fmt(triggers.stopShort, 2) : "—"}</td></tr>
      </table></div>
      <div class="scroll"><table class="grid">
        <tr><th>Свинг</th><th>Дата</th><th>Цена</th></tr>
        ${swings.map((s, i) => `<tr><td>${i + 1} · ${s.kind}</td><td class="mono">${esc(s.time)}</td><td class="mono">${fmt(s.price, 4)}</td></tr>`).join("")}
      </table></div>`;
  }
  return eventMarkers.concat(markers).sort((a, b) => String(a.time).localeCompare(String(b.time)));
}

function applyElliott(bars, eventMarkers) {
  if (elliottStatusEl) elliottStatusEl.innerHTML = "";
  if (!elliottOn || bars.length < 40) return eventMarkers;
  const five = elliottFive(bars);
  if (!five) {
    if (elliottStatusEl) elliottStatusEl.innerHTML = `<h3 style="font-size:13px;margin:12px 0 6px">Волны Эллиотта</h3><p class="hint">Недостаточно свингов для 1-2-3-4-5.</p>`;
    return eventMarkers;
  }
  const labels = ["1", "2", "3", "4", "5"];
  const markers = [];
  for (let i = 0; i < five.length; i++) {
    markers.push({
      time: five[i].time,
      position: five[i].kind === "H" ? "aboveBar" : "belowBar",
      color: "#1D3E6E",
      shape: "circle",
      text: labels[i],
    });
    if (i > 0) {
      const series = priceChart.addLineSeries({
        color: i === 3 ? "#A62626" : "#1D3E6E",
        lineWidth: 2,
        lastValueVisible: false,
        priceLineVisible: false,
        crosshairMarkerVisible: false,
      });
      series.setData([
        { time: five[i - 1].time, value: five[i - 1].price },
        { time: five[i].time, value: five[i].price },
      ]);
      elliottSeries.lines.push(series);
    }
  }
  elliottSeries.labels = labels;
  if (elliottStatusEl) {
    elliottStatusEl.innerHTML = `
      <h3 style="font-size:13px;margin:12px 0 6px">Волны Эллиотта (1-2-3-4-5)</h3>
      <p class="hint">Импульс по зигзагу (порог ~1.8×ATR окна). Точки 1…5 на последних свингах.</p>
      <div class="scroll"><table class="grid"><tr><th>Волна</th><th>Дата</th><th>Цена</th></tr>
      ${five.map((p, i) => `<tr><td>${labels[i]} · ${p.kind}</td><td class="mono">${esc(p.time)}</td><td class="mono">${fmt(p.price, 4)}</td></tr>`).join("")}
      </table></div>`;
  }
  return eventMarkers.concat(markers).sort((a, b) => String(a.time).localeCompare(String(b.time)));
}

function ensureOptChart() {
  if (optChart) return;
  optChart = LightweightCharts.createChart(optChartEl, Object.assign(chartBase(basementPaneHeight()), {
    height: basementPaneHeight(),
    rightPriceScale: {
      borderColor: getComputedStyle(root).getPropertyValue("--rule").trim() || "#B89856",
      minimumWidth: 75,
      scaleMargins: { top: 0.08, bottom: 0.08 },
    },
  }));
  optCallHist = optChart.addHistogramSeries({
    priceScaleId: "vol",
    priceFormat: { type: "volume" },
    base: 0,
  });
  optPutHist = optChart.addHistogramSeries({
    priceScaleId: "vol",
    priceFormat: { type: "volume" },
    base: 0,
  });
  optPcrLine = optChart.addLineSeries({
    priceScaleId: "right",
    color: getComputedStyle(root).getPropertyValue("--ink").trim() || "#1C1915",
    lineWidth: 2,
    priceFormat: { type: "price", precision: 2, minMove: 0.01 },
  });
  optLevel1 = optChart.addLineSeries({
    priceScaleId: "right",
    color: getComputedStyle(root).getPropertyValue("--muted").trim() || "#5C4F38",
    lineWidth: 1,
    lineStyle: 2,
    lastValueVisible: false,
    priceLineVisible: false,
    crosshairMarkerVisible: false,
  });
  optChart.priceScale("vol").applyOptions({ scaleMargins: { top: 0.55, bottom: 0.05 } });
  bindRangeSync(optChart);
  bindCrosshairSync(optChart);
  try { optChart.applyOptions(interactionOptions(interactMode === "magnifier")); } catch (e) {}
}

function applyOptPanel(bars) {
  if (optStatusEl) optStatusEl.innerHTML = "";
  const book = optionsBookLabel(currentTicker);
  if (!optOn || !bars.length || !book.hasBook) {
    if (optBox) optBox.style.display = "none";
    return;
  }
  optBox.style.display = "block";
  const titleEl = document.getElementById("optTitle");
  const hintEl = document.getElementById("optHint");
  if (titleEl) titleEl.textContent = book.title;
  if (hintEl) hintEl.textContent = book.hint;
  ensureOptChart();
  const ink = getComputedStyle(root).getPropertyValue("--ink").trim() || "#1C1915";
  optChart.applyOptions(Object.assign(chartBase(basementPaneHeight()), { height: basementPaneHeight() }));
  optPcrLine.applyOptions({ color: ink, title: "PCR · " + book.title });
  // proxy: up-day volume = Call, down-day = Put; PCR = SMA(Put)/SMA(Call)
  const call = [];
  const put = [];
  const pcr = [];
  let sumC = 0, sumP = 0;
  const win = 10;
  const qC = [], qP = [];
  for (let i = 0; i < bars.length; i++) {
    const vol = bars[i].volume != null ? bars[i].volume : Math.abs(bars[i].close - bars[i].open) * 1000;
    const isUp = bars[i].close >= bars[i].open;
    const c = isUp ? vol : 0;
    const p = isUp ? 0 : vol;
    call.push({ time: bars[i].time, value: c, color: "rgba(27,107,58,0.35)" });
    put.push({ time: bars[i].time, value: -p, color: "rgba(166,38,38,0.35)" });
    qC.push(c); qP.push(p); sumC += c; sumP += p;
    if (qC.length > win) { sumC -= qC.shift(); sumP -= qP.shift(); }
    const ratio = sumC > 0 ? sumP / sumC : (sumP > 0 ? 2 : 1);
    pcr.push({ time: bars[i].time, value: ratio });
  }
  optCallHist.setData(call);
  optPutHist.setData(put);
  optPcrLine.setData(pcr);
  optLevel1.setData(bars.map((b) => ({ time: b.time, value: 1 })));
  try {
    const range = priceChart.timeScale().getVisibleLogicalRange();
    if (range) optChart.timeScale().setVisibleLogicalRange(range);
  } catch (e) {}
  const last = pcr[pcr.length - 1];
  let note = "нейтрально";
  if (last) {
    if (last.value > 1.2) note = "Put-перевес (PCR > 1.2) — давление продавцов";
    else if (last.value < 0.8) note = "Call-перевес (PCR < 0.8) — спрос покупателей";
    else note = "баланс Put/Call около 1";
  }
  if (hintEl) hintEl.textContent = book.hint + " · " + note;
  if (optStatusEl) {
    optStatusEl.innerHTML = `
      <h3 style="font-size:13px;margin:12px 0 6px">${esc(book.title)}</h3>
      <p class="hint">Базовый актив: <span class="mono">${esc(OPT_BOOK[currentTicker].codes)}</span>. Прокси потока по свечам базового актива (Call = объём роста, Put = объём падения).</p>
      <div class="scroll"><table class="grid">
        <tr><th>Параметр</th><th>Значение</th></tr>
        <tr><td>Базовый актив</td><td class="mono">${esc(OPT_BOOK[currentTicker].title)} [${esc(OPT_BOOK[currentTicker].codes)}]</td></tr>
        <tr><td>PCR (10)</td><td class="mono">${fmt(last ? last.value : null, 2)}</td></tr>
        <tr><td>Интерпретация</td><td>${esc(note)}</td></tr>
      </table></div>`;
  }
}

function resizeAllCharts() {
  const study = isRgb10yStudy(currentTicker);
  const mainH = fullscreenOn
    ? Math.min(window.innerHeight * 0.52, 560)
    : (study ? Math.min(window.innerHeight * 0.62, 560) : (window.innerWidth <= 720 ? 400 : 520));
  const paneH = fullscreenOn ? 160 : 152;
  const pctRH = fullscreenOn ? 160 : 152;
  const haH = fullscreenOn ? 160 : 152;
  if (priceEl) {
    const base = Object.assign(chartBase(mainH), {
      width: priceEl.clientWidth,
      height: priceEl.clientHeight || mainH,
    });
    if (study) {
      base.layout = Object.assign({}, base.layout, {
        background: { color: "#ececec" },
        textColor: "#1a1a1a",
      });
      base.grid = {
        vertLines: { color: "rgba(120,120,120,0.28)" },
        horzLines: { color: "rgba(120,120,120,0.28)" },
      };
    }
    priceChart.applyOptions(base);
  }
  if (lowerEl) lowerChart.applyOptions(Object.assign(chartBase(150), { width: lowerEl.clientWidth, height: lowerEl.clientHeight || 150 }));
  if (optChart && optChartEl) optChart.applyOptions(Object.assign(chartBase(paneH), { width: optChartEl.clientWidth, height: optChartEl.clientHeight || paneH }));
  if (pctRChart && pctRChartEl) pctRChart.applyOptions(Object.assign(chartBase(pctRH), { width: pctRChartEl.clientWidth, height: pctRChartEl.clientHeight || pctRH }));
  if (pctRChart20 && pctRChart20El) pctRChart20.applyOptions(Object.assign(chartBase(pctRH), { width: pctRChart20El.clientWidth, height: pctRChart20El.clientHeight || pctRH }));
  const macdEl = document.getElementById("macdChart");
  const adEl = document.getElementById("kennedyAdChart");
  if (macdChart && macdEl) macdChart.applyOptions(Object.assign(chartBase(paneH), { width: macdEl.clientWidth, height: macdEl.clientHeight || paneH }));
  if (kennedyAdChart && adEl) kennedyAdChart.applyOptions(Object.assign(chartBase(paneH), { width: adEl.clientWidth, height: adEl.clientHeight || paneH }));
  if (volRocChart && volRocChartEl) volRocChart.applyOptions(Object.assign(chartBase(paneH), {
    width: volRocChartEl.clientWidth,
    height: volRocChartEl.clientHeight || paneH,
    rightPriceScale: { scaleMargins: { top: 0.55, bottom: 0.02 } },
    leftPriceScale: { visible: true, scaleMargins: { top: 0.05, bottom: 0.45 } },
  }));
  if (rsiStochChart && rsiStochChartEl) rsiStochChart.applyOptions(Object.assign(chartBase(paneH), { width: rsiStochChartEl.clientWidth, height: rsiStochChartEl.clientHeight || paneH }));
  if (rsxChart && rsxChartEl) rsxChart.applyOptions(Object.assign(chartBase(paneH), { width: rsxChartEl.clientWidth, height: rsxChartEl.clientHeight || paneH }));
  if (madhChart && madhChartEl) madhChart.applyOptions(Object.assign(chartBase(paneH), { width: madhChartEl.clientWidth, height: madhChartEl.clientHeight || paneH }));
  try { matchPanePriceScales(); } catch (e) {}
  try { if (rsxChart) lockPaneToPriceAxis(rsxChart); } catch (e) {}
  try { if (madhChart) lockPaneToPriceAxis(madhChart); } catch (e) {}
  if (haChart && haChartEl) haChart.applyOptions(Object.assign(chartBase(haH), { width: haChartEl.clientWidth, height: haChartEl.clientHeight || haH }));
  const cciChartEl = document.getElementById("cciChart");
  if (cciChart && cciChartEl) cciChart.applyOptions(Object.assign(chartBase(paneH), { width: cciChartEl.clientWidth, height: cciChartEl.clientHeight || paneH }));
  const leiChartEl = document.getElementById("leiChart");
  if (window.MacroRadar && MacroRadar.resizeLeiPane && leiChartEl && leiChartEl.offsetParent) {
    MacroRadar.resizeLeiPane(paneH);
  }
  const orChartEl = document.getElementById("orChart");
  if (window.OnlineRecursion && OnlineRecursion.resizePane && orChartEl && orChartEl.offsetParent) {
    OnlineRecursion.resizePane(paneH);
  }
  const ptChartEl = document.getElementById("ptChart");
  if (window.PhaseTrail && PhaseTrail.resizePane && ptChartEl && ptChartEl.offsetParent) {
    PhaseTrail.resizePane(paneH);
  }
  const roChartEl = document.getElementById("roChart");
  if (window.RangeOscillator && RangeOscillator.resizePane && roChartEl && roChartEl.offsetParent) {
    RangeOscillator.resizePane(paneH);
  }
  if (window.VolTerrain && VolTerrain.resizePane && volTerrainHost && volTerrainHost.offsetParent) {
    VolTerrain.resizePane();
  }
  try {
    syncDrawOverlaySize(drawSurface("main"));
    syncDrawOverlaySize(drawSurface("ps"));
    paintDrawOverlay();
    paintHillBand();
  } catch (e) {}
}

function muteSeriesScale(series) {
  if (!series || typeof series.applyOptions !== "function") return;
  try { series.applyOptions({ autoscaleInfoProvider: () => null }); } catch (e) {}
}
function mutePriceOverlayScales() {
  const bags = [kennedySeries, donchSeries, fairSeries, hillSeries, plummerSeries, plummerProjSeries, gann9Series, gann18Series, gannSwingSeries, gannFanSeries, gannBoxSeries, borodenSeries, elliottSeries, borodenEmaSeries];
  bags.forEach((bag) => {
    if (!bag) return;
    Object.keys(bag).forEach((key) => {
      const value = bag[key];
      if (Array.isArray(value)) value.forEach(muteSeriesScale);
      else muteSeriesScale(value);
    });
  });
  const clusterSeries = window.ZoneClusters && ZoneClusters.getSeries ? ZoneClusters.getSeries() : [];
  (clusterSeries || []).forEach(muteSeriesScale);
  ["main", "ps"].forEach((key) => {
    const bag = drawSeriesBagByKey[key] || [];
    bag.forEach(muteSeriesScale);
  });
  paneCharts().forEach((chart) => {
    if (chart && chart.__futureSeries) muteSeriesScale(chart.__futureSeries);
  });
}
function candleLogicalRange(bars) {
  return {
    from: Math.max(0, bars.length - VIEW_BARS),
    to: bars.length - 1 + (futurePadCount() || RIGHT_PAD),
  };
}
function applyCandleViewport(bars) {
  if (!bars || !bars.length || !priceChart) return;
  const logical = candleLogicalRange(bars);
  const width = priceEl && priceEl.clientWidth ? priceEl.clientWidth : 0;
  const span = Math.max(8, logical.to - logical.from);
  const spacing = width ? Math.max(2, Math.min(14, width / span)) : 6;
  syncingRange = true;
  try {
    priceChart.timeScale().applyOptions({ barSpacing: spacing, rightOffset: futurePadCount() ? 2 : RIGHT_PAD, fixLeftEdge: false, fixRightEdge: false });
    priceChart.timeScale().setVisibleLogicalRange(logical);
    paneCharts().forEach((chart) => {
      if (!chart || chart === priceChart) return;
      try {
        chart.timeScale().applyOptions({ barSpacing: spacing, rightOffset: futurePadCount() ? 2 : RIGHT_PAD, fixLeftEdge: false, fixRightEdge: false });
        chart.timeScale().setVisibleLogicalRange(logical);
      } catch (e) {}
    });
  } catch (e) {}
  syncingRange = false;
  fitVisiblePriceScale(bars);
}
function priceScaleIsManual(chart) {
  try { return chart.priceScale("right").options().autoScale === false; } catch (e) { return false; }
}
function fitVisiblePriceScale(bars) {
  if (!bars || !bars.length || !priceSeries) return;
  if (priceChart && priceScaleIsManual(priceChart)) return;
  mutePriceOverlayScales();
  let lr = null;
  try { lr = priceChart.timeScale().getVisibleLogicalRange(); } catch (e) {}
  const i0 = lr ? Math.max(0, Math.floor(lr.from)) : Math.max(0, bars.length - VIEW_BARS);
  const i1 = lr ? Math.min(bars.length - 1, Math.ceil(lr.to)) : bars.length - 1;
  let lo = Infinity;
  let hi = -Infinity;
  for (let i = i0; i <= i1; i++) {
    const bar = bars[i];
    if (!bar) continue;
    const low = Number(bar.low);
    const high = Number(bar.high);
    if (!Number.isFinite(low) || !Number.isFinite(high) || low <= 0 || high <= 0) continue;
    if (low < lo) lo = low;
    if (high > hi) hi = high;
  }
  const t0 = bars[i0] && bars[i0].time;
  const t1 = bars[i1] && bars[i1].time;
  (priceScalePoints || []).forEach((pt) => {
    if (!pt || pt.value == null) return;
    const value = Number(pt.value);
    if (!Number.isFinite(value) || value <= 0) return;
    if (t0 && String(pt.time) < String(t0)) return;
    if (t1 && String(pt.time) > String(t1)) return;
    if (value < lo) lo = value;
    if (value > hi) hi = value;
  });
  if (!Number.isFinite(lo) || !Number.isFinite(hi)) return;
  const pad = (hi - lo) * (hillOn ? 0.14 : 0.08) || Math.abs(hi) * 0.08 || 1;
  try {
    priceSeries.applyOptions({
      autoscaleInfoProvider: () => ({ priceRange: { minValue: lo - pad, maxValue: hi + pad } }),
    });
    priceChart.priceScale("right").applyOptions({
      autoScale: true,
      scaleMargins: { top: hillOn ? 0.12 : 0.06, bottom: 0.06 },
    });
  } catch (e) {}
}

let candleTf = "D1";

function weekMonday(iso) {
  const d = new Date(String(iso) + "T00:00:00Z");
  if (Number.isNaN(d.getTime())) return String(iso);
  const day = d.getUTCDay() || 7;
  d.setUTCDate(d.getUTCDate() - day + 1);
  return d.toISOString().slice(0, 10);
}

function toWeeklyBars(daily) {
  const out = [];
  let cur = null;
  (daily || []).forEach((bar) => {
    if (!bar || !bar.time) return;
    const key = weekMonday(bar.time);
    if (!cur || cur.key !== key) {
      cur = {
        key,
        time: bar.time,
        open: Number(bar.open),
        high: Number(bar.high),
        low: Number(bar.low),
        close: Number(bar.close),
        volume: Number(bar.volume) || 0,
      };
      out.push(cur);
    } else {
      cur.time = bar.time;
      cur.high = Math.max(cur.high, Number(bar.high));
      cur.low = Math.min(cur.low, Number(bar.low));
      cur.close = Number(bar.close);
      cur.volume += Number(bar.volume) || 0;
    }
  });
  return out;
}


function isKennedyWeeklyMode() {
  return !!kennedyStrategy || kennedyWeeklyOn;
}

function candlesColoredBySma10(bars, sma10arr) {
  const up = getComputedStyle(root).getPropertyValue("--up").trim();
  const down = getComputedStyle(root).getPropertyValue("--down").trim();
  return bars.map((b, i) => {
    const base = { time: b.time, open: b.open, high: b.high, low: b.low, close: b.close };
    const s10 = sma10arr[i];
    if (s10 == null) return base;
    const color = b.close >= s10 ? up : down;
    return Object.assign(base, { color, borderColor: color, wickColor: color });
  });
}

function kennedyPriceLine(opts) {
  return priceChart.addLineSeries(Object.assign({ lastValueVisible: false, priceLineVisible: false }, opts || {}));
}

function applyGenesisFtPriceMas(bars) {
  if (!bars.length) return null;
  const closes = bars.map((b) => b.close);
  const sma40 = sma(closes, 40);
  const sma10 = sma(closes, 10);
  const ema5v = ema(closes, 5);
  const blue = getComputedStyle(root).getPropertyValue("--blue").trim();
  const ink = getComputedStyle(root).getPropertyValue("--ink").trim() || "#1C1915";
  try { priceSeries.setData(candlesColoredBySma10(bars, sma10)); } catch (e) {}
  kennedySeries.sma40 = kennedyPriceLine({ color: ink, lineWidth: 3, title: "SMA40" });
  kennedySeries.sma10 = kennedyPriceLine({ color: blue, lineWidth: 2, title: "SMA10" });
  kennedySeries.ema5 = kennedyPriceLine({ color: ink, lineWidth: 1, title: "EMA5" });
  kennedySeries.sma40.setData(linePoints(bars, sma40));
  kennedySeries.sma10.setData(linePoints(bars, sma10));
  kennedySeries.ema5.setData(linePoints(bars, ema5v));
  return { sma40, sma10, ema5: ema5v };
}

function computeKennedyWeeklyPrimary(bars) {
  if (!bars.length) return null;
  const closes = bars.map((b) => b.close);
  const sma40 = sma(closes, 40);
  const sma10 = sma(closes, 10);
  const ema5v = ema(closes, 5);
  const rsi = rsiWilder(closes, 14);
  const rsiSma9 = sma(rsi, 9);
  const rsiEma45 = ema(rsi, 45);
  const stoch = stochastic(bars, 8, 5, 3);
  const signals = [];
  for (let i = 1; i < bars.length; i++) {
    const k0 = stoch.k[i - 1], d0 = stoch.d[i - 1], k1 = stoch.k[i], d1 = stoch.d[i];
    if ([k0, d0, k1, d1, sma10[i], rsi[i]].some((v) => v == null)) continue;
    const crossUp = k0 <= d0 && k1 > d1;
    const crossDown = k0 >= d0 && k1 < d1;
    if (bars[i].close > sma10[i] && rsi[i] < 75 && crossUp) signals.push({ time: bars[i].time, side: "L", index: i });
    if (bars[i].close < sma10[i] && rsi[i] > 25 && crossDown) signals.push({ time: bars[i].time, side: "S", index: i });
  }
  const last = bars.length - 1;
  let maTrend = "Боковик";
  if (sma10[last] != null && sma40[last] != null) {
    if (sma10[last] > sma40[last] && closes[last] > sma10[last]) maTrend = "Бычий";
    else if (sma10[last] < sma40[last] && closes[last] < sma10[last]) maTrend = "Медвежий";
  }
  let signal = "Ожидание";
  const lastSig = signals.length ? signals[signals.length - 1] : null;
  if (lastSig && lastSig.index >= last - 2) signal = lastSig.side === "L" ? "LONG" : "SHORT";
  return {
    sma40, sma10, ema5: ema5v, rsi, rsiSma9, rsiEma45, stoch, signals,
    status: {
      maTrend,
      rsi: rsi[last], stochK: stoch.k[last], stochD: stoch.d[last],
      signal, close: bars[last].close, time: bars[last].time,
      sma40: sma40[last], sma10v: sma10[last], ema5: ema5v[last],
      rsiSma9: rsiSma9[last], rsiEma45: rsiEma45[last],
    },
  };
}

function applyKennedyWeekly(bars, eventMarkers) {
  if (!bars.length) return eventMarkers;
  if (kennedyStrategy === "candlesticks" || kennedyStrategy === "macd") return eventMarkers;
  if (!kennedyWeeklyOn && kennedyStrategy !== "rsi_stoch") return eventMarkers;
  const pack = computeKennedyWeeklyPrimary(bars);
  if (!pack) return eventMarkers;
  applyGenesisFtPriceMas(bars);
  const up = getComputedStyle(root).getPropertyValue("--up").trim();
  const down = getComputedStyle(root).getPropertyValue("--down").trim();
  const sigMarkers = pack.signals.map((sig) => ({
    time: sig.time,
    position: sig.side === "L" ? "belowBar" : "aboveBar",
    color: sig.side === "L" ? up : down,
    shape: sig.side === "L" ? "arrowUp" : "arrowDown",
    text: sig.side,
  }));
  const st = pack.status;
  const toneCls = st.signal === "LONG" ? "up" : (st.signal === "SHORT" ? "down" : "flat");
  kennedyStatusEl.innerHTML = `
    <h3 style="font-size:13px;margin:0 0 6px">${kennedyStrategy === "rsi_stoch" ? "Genesis Kennedy · RSI+Stoch" : "Kennedy W · RSI+Stoch"}</h3>
    <p class="hint">Недельный ряд. SMA(40) «медленная средняя», SMA(10) «рабочая средняя», EMA(5) «быстрая средняя», RSI(14) «импульс закрытий», Stochastic(8,5,3) «положение закрытия в диапазоне». Чтение: LONG, если close выше SMA10, RSI ниже 75 и %K пересекает %D вверх.</p>
    <div class="scroll"><table class="grid">
      <tr><th>Параметр</th><th>Статус</th></tr>
      <tr><td>Тренд SMA10 vs SMA40</td><td class="${st.maTrend === "Бычий" ? "up" : (st.maTrend === "Медвежий" ? "down" : "flat")}">${esc(st.maTrend)}</td></tr>
      <tr><td>SMA40 / SMA10 / EMA5</td><td class="mono">${fmt(st.sma40, 4)} / ${fmt(st.sma10v, 4)} / ${fmt(st.ema5, 4)}</td></tr>
      <tr><td>RSI(14) / Stoch %K / %D</td><td class="mono">${fmt(st.rsi, 2)} / ${fmt(st.stochK, 2)} / ${fmt(st.stochD, 2)}</td></tr>
      <tr><td>Текущий сигнал</td><td class="${toneCls}"><strong>${esc(st.signal)}</strong></td></tr>
    </table></div>`;
  return eventMarkers.concat(sigMarkers).sort((a, b) => String(a.time).localeCompare(String(b.time)));
}

function computeMacdPack(closes, fast, slow, signalLen) {
  const ef = ema(closes, fast);
  const es = ema(closes, slow);
  const line = closes.map((_, i) => (ef[i] != null && es[i] != null ? ef[i] - es[i] : null));
  const signal = ema(line, signalLen);
  const hist = line.map((v, i) => (v != null && signal[i] != null ? v - signal[i] : null));
  return { line, signal, hist };
}

function accumulationDistSeries(bars) {
  let ad = 0;
  return bars.map((b) => {
    const span = b.high - b.low;
    const clv = span === 0 ? 0 : ((b.close - b.low) - (b.high - b.close)) / span;
    ad += clv * (b.volume || 0);
    return ad;
  });
}

function bollingerBands(values, period, mult) {
  const mid = sma(values, period);
  const std = new Array(values.length).fill(null);
  for (let i = period - 1; i < values.length; i++) {
    let s = 0;
    for (let j = i - period + 1; j <= i; j++) s += values[j];
    const mean = s / period;
    let varSum = 0;
    for (let j = i - period + 1; j <= i; j++) varSum += (values[j] - mean) * (values[j] - mean);
    std[i] = Math.sqrt(varSum / period);
  }
  return {
    mid,
    upper: mid.map((m, i) => (m != null && std[i] != null ? m + mult * std[i] : null)),
    lower: mid.map((m, i) => (m != null && std[i] != null ? m - mult * std[i] : null)),
  };
}

function applyKennedyCandlesticksPrice(bars, eventMarkers) {
  if (kennedyStrategy !== "candlesticks" || !bars.length) return eventMarkers;
  applyGenesisFtPriceMas(bars);
  const pack = computeDonch(bars);
  if (!pack) return eventMarkers;
  const up = getComputedStyle(root).getPropertyValue("--up").trim();
  const down = getComputedStyle(root).getPropertyValue("--down").trim();
  const blue = getComputedStyle(root).getPropertyValue("--blue").trim();
  donchSeries.hh = kennedyPriceLine({ color: down, lineWidth: 1, title: "Donch HH" });
  donchSeries.mid = kennedyPriceLine({ color: blue, lineWidth: 3, title: "Donch Mid" });
  donchSeries.ll = kennedyPriceLine({ color: up, lineWidth: 1, title: "Donch LL" });
  donchSeries.hh.setData(linePoints(bars, pack.hh));
  donchSeries.mid.setData(linePoints(bars, pack.mid));
  donchSeries.ll.setData(linePoints(bars, pack.ll));
  const markers = pack.engulf.map((sig) => ({
    time: sig.time,
    position: sig.side === "EB" ? "belowBar" : "aboveBar",
    color: sig.side === "EB" ? up : down,
    shape: "circle",
    text: sig.side === "EB" ? "EB" : "ES",
  }));
  kennedyStatusEl.innerHTML = `
    <h3 style="font-size:13px;margin:0 0 6px">Genesis Kennedy · Candlesticks</h3>
    <p class="hint">Недельные свечи, окраска по SMA10 «рабочая средняя», канал Donchian(20) «край диапазона 20 недель», %R(5) и %R(20) «положение закрытия в диапазоне», A/D «накопленный поток закрытия внутри бара».</p>`;
  return eventMarkers.concat(markers).sort((a, b) => String(a.time).localeCompare(String(b.time)));
}

function applyKennedyMacdPrice(bars, eventMarkers) {
  if (kennedyStrategy !== "macd" || !bars.length) return eventMarkers;
  const closes = bars.map((b) => b.close);
  const sma13 = sma(closes, 13);
  const sma26 = sma(closes, 26);
  const sma52 = sma(closes, 52);
  const ink = getComputedStyle(root).getPropertyValue("--ink").trim() || "#1C1915";
  const blue = getComputedStyle(root).getPropertyValue("--blue").trim();
  kennedyMacdPriceSeries.sma13 = kennedyPriceLine({ color: ink, lineWidth: 3, title: "SMA13" });
  kennedyMacdPriceSeries.sma26 = kennedyPriceLine({ color: ink, lineWidth: 2, title: "SMA26" });
  kennedyMacdPriceSeries.sma52 = kennedyPriceLine({ color: blue, lineWidth: 2, title: "SMA52" });
  kennedyMacdPriceSeries.sma13.setData(linePoints(bars, sma13));
  kennedyMacdPriceSeries.sma26.setData(linePoints(bars, sma26));
  kennedyMacdPriceSeries.sma52.setData(linePoints(bars, sma52));
  const macd = computeMacdPack(closes, 13, 26, 9);
  const last = bars.length - 1;
  kennedyStatusEl.innerHTML = `
    <h3 style="font-size:13px;margin:0 0 6px">Kennedy W · MACD</h3>
    <p class="hint">Недельный ряд. SMA(13/26/52) «короткая, средняя и длинная средняя», MACD(13,26,9) «разница средних и сигнальная линия», Stochastic(21,5,3) «медленный осциллятор диапазона».</p>
    <div class="scroll"><table class="grid">
      <tr><th>Параметр</th><th>Статус</th></tr>
      <tr><td>SMA13 / 26 / 52</td><td class="mono">${fmt(sma13[last], 4)} / ${fmt(sma26[last], 4)} / ${fmt(sma52[last], 4)}</td></tr>
      <tr><td>MACD / Signal</td><td class="mono">${fmt(macd.line[last], 4)} / ${fmt(macd.signal[last], 4)}</td></tr>
    </table></div>`;
  return eventMarkers;
}

function applyKennedyGenesisPrice(bars, eventMarkers) {
  if (kennedyStrategy === "rsi_stoch") return applyKennedyWeekly(bars, eventMarkers);
  if (kennedyStrategy === "candlesticks") return applyKennedyCandlesticksPrice(bars, eventMarkers);
  if (kennedyStrategy === "macd") return applyKennedyMacdPrice(bars, eventMarkers);
  return eventMarkers;
}

function ensureMacdChart() {
  const el = document.getElementById("macdChart");
  if (macdChart || !el) return;
  macdChart = LightweightCharts.createChart(el, Object.assign(chartBase(basementPaneHeight()), { height: basementPaneHeight() }));
  macdHistSeries = macdChart.addHistogramSeries({ priceFormat: { type: "price", precision: 4, minMove: 0.0001 } });
  macdLineSeries = macdChart.addLineSeries({ color: getComputedStyle(root).getPropertyValue("--blue").trim(), lineWidth: 2, priceLineVisible: false });
  macdSignalSeries = macdChart.addLineSeries({ color: getComputedStyle(root).getPropertyValue("--ink").trim(), lineWidth: 1, priceLineVisible: false });
  bindRangeSync(macdChart);
  bindCrosshairSync(macdChart);
}

function applyMacdPanel(bars) {
  const box = document.getElementById("macdBox");
  if (kennedyStrategy !== "macd" || !bars.length) {
    if (box) box.style.display = "none";
    return;
  }
  if (box) box.style.display = "block";
  ensureMacdChart();
  const up = getComputedStyle(root).getPropertyValue("--up").trim();
  const down = getComputedStyle(root).getPropertyValue("--down").trim();
  const pack = computeMacdPack(bars.map((b) => b.close), 13, 26, 9);
  macdHistSeries.setData(bars.map((b, i) => pack.hist[i] == null ? { time: b.time } : { time: b.time, value: pack.hist[i], color: pack.hist[i] >= 0 ? up : down }));
  macdLineSeries.setData(linePoints(bars, pack.line));
  macdSignalSeries.setData(linePoints(bars, pack.signal));
}

function ensureKennedyAdChart() {
  const el = document.getElementById("kennedyAdChart");
  if (kennedyAdChart || !el) return;
  kennedyAdChart = LightweightCharts.createChart(el, Object.assign(chartBase(basementPaneHeight()), { height: basementPaneHeight() }));
  const ink = getComputedStyle(root).getPropertyValue("--ink").trim();
  const blue = getComputedStyle(root).getPropertyValue("--blue").trim();
  const muted = getComputedStyle(root).getPropertyValue("--muted").trim();
  kennedyAdLine = kennedyAdChart.addLineSeries({ color: ink, lineWidth: 2, priceLineVisible: false });
  kennedyAdSma10 = kennedyAdChart.addLineSeries({ color: blue, lineWidth: 2, priceLineVisible: false });
  kennedyAdBbUp = kennedyAdChart.addLineSeries({ color: muted, lineWidth: 1, lineStyle: 2, priceLineVisible: false });
  kennedyAdBbDn = kennedyAdChart.addLineSeries({ color: muted, lineWidth: 1, lineStyle: 2, priceLineVisible: false });
  bindRangeSync(kennedyAdChart);
  bindCrosshairSync(kennedyAdChart);
}

function applyKennedyAdPanel(bars) {
  const box = document.getElementById("kennedyAdBox");
  if (kennedyStrategy !== "candlesticks" || !bars.length) {
    if (box) box.style.display = "none";
    return;
  }
  if (box) box.style.display = "block";
  ensureKennedyAdChart();
  const ad = accumulationDistSeries(bars);
  const bb = bollingerBands(ad, 10, 2);
  kennedyAdLine.setData(linePoints(bars, ad));
  kennedyAdSma10.setData(linePoints(bars, bb.mid));
  kennedyAdBbUp.setData(linePoints(bars, bb.upper));
  kennedyAdBbDn.setData(linePoints(bars, bb.lower));
}

function renderKennedyWeeklySummary(bars) {
  if (!bars.length) return false;
  if (!(kennedyWeeklyOn || kennedyStrategy)) return false;
  if (kennedyWeeklyOn || kennedyStrategy === "rsi_stoch") {
    const wk = computeKennedyWeeklyPrimary(bars);
    if (!wk) return true;
    kennedySummaryEl.innerHTML = `
    <h3 style="font-size:13px;margin:0 0 6px">Сводка · ${esc(kennedyStrategyLabel() || "Kennedy W")} · ${esc(currentTicker)}</h3>
    <div class="scroll"><table class="grid">
      <tr><th>Параметр</th><th>Значение</th></tr>
      <tr><td>Тренд SMA10/40</td><td>${esc(wk.status.maTrend)}</td></tr>
      <tr><td>RSI(14)</td><td class="mono">${fmt(wk.status.rsi, 2)}</td></tr>
      <tr><td>Сигнал</td><td><strong>${esc(wk.status.signal)}</strong></td></tr>
    </table></div>`;
    return true;
  }
  return false;
}

function chartUsesWeeklyBars() {
  return candleTf === "W1" || (typeof isKennedyWeeklyMode === "function" && isKennedyWeeklyMode());
}
function syncCandleTfButtons() {
  const weekly = chartUsesWeeklyBars();
  document.querySelectorAll("#candleTfToggle button").forEach((el) => {
    const isWeek = el.getAttribute("data-tf") === "W1";
    el.classList.toggle("active", weekly ? isWeek : !isWeek);
  });
}

function usableCandlePrice(value) {
  const n = Number(value);
  return Number.isFinite(n) && n > 0;
}
function sanitizeCandleBars(bars) {
  const out = [];
  (bars || []).forEach((bar) => {
    if (!bar || !bar.time) return;
    let open = Number(bar.open);
    let high = Number(bar.high);
    let low = Number(bar.low);
    let close = Number(bar.close);
    if (!usableCandlePrice(close)) return;
    if (!usableCandlePrice(open)) open = close;
    if (!usableCandlePrice(high)) high = Math.max(open, close);
    if (!usableCandlePrice(low)) low = Math.min(open, close);
    high = Math.max(high, open, close);
    low = Math.min(low, open, close);
    if (!(low > 0) || !(high >= low)) return;
    out.push(Object.assign({}, bar, { open, high, low, close }));
  });
  return out;
}
function chartBars(ticker) {
  const daily = sanitizeCandleBars((candleData.bars && candleData.bars[ticker]) || []);
  return chartUsesWeeklyBars() ? toWeeklyBars(daily) : daily;
}

function weekEndForDate(bars, iso) {
  const key = weekMonday(iso);
  for (let i = 0; i < bars.length; i++) {
    if (weekMonday(bars[i].time) === key) return bars[i].time;
  }
  return null;
}

function showTicker(ticker) {
  currentTicker = ticker;
  window.currentTicker = ticker;
  try { priceChart.priceScale("right").applyOptions({ autoScale: true }); } catch (e) {}
  if (window.Rowland && typeof Rowland.followTicker === "function") Rowland.followTicker(ticker);
  priceScalePoints = [];
  Object.entries(buttons).forEach(([name, button]) => button.classList.toggle("active", name === ticker));
  clearTrackedPriceLines();
  clearIndicatorOverlays();
  try { clearDrawSeriesBag(drawSurface("main")); drawDraft = null; } catch (e) {}
  const bars = chartBars(ticker);
  mainScreenBars = bars;
  syncCandleTfButtons();
  const study = isRgb10yStudy(ticker);
  refreshHeadBadges(ticker, bars);
  updateStudyChrome(ticker, bars);
  const rows = eventsOf(ticker);
  let markers = radarMarkersFromRows(rows, bars);
  // Всегда свечи: синтез OHLC уже в DATA.
  const cOpts = candleOptions(study);
  if (priceKind !== "candle") {
    priceChart.removeSeries(priceSeries);
    priceSeries = priceChart.addCandlestickSeries(cOpts);
    window.priceSeries = priceSeries;
    priceKind = "candle";
  } else {
    priceSeries.applyOptions(cOpts);
  }
  priceSeries.setData(bars);
  try { priceChart.priceScale("right").applyOptions({ autoScale: true }); } catch (e) {}
  applyGannSquare9(bars);
  applyGannGrid18(bars);
  applyGannSwingFanBox(bars);
  applyBorodenEma(bars);
  markers = applyBoroden(bars, markers);
  markers = applyElliott(bars, markers);
  if (kennedyStrategy) markers = applyKennedyGenesisPrice(bars, markers);
  else {
    markers = applyKennedy(bars, markers);
    markers = applyKennedyWeekly(bars, markers);
  }
  markers = applyDonch(bars, markers);
  markers = applyHillCloud(bars, markers);
  applyFairRange(bars);
  if (gannSwingOn || gannFanOn || gann9On || gann18On) {
    const start = gannStartOf(bars);
    markers.push({
      time: start.time,
      position: start.kind === "H" ? "aboveBar" : "belowBar",
      color: "#8A5A12",
      shape: "circle",
      text: "GANN START",
    });
  }
  markers = applyPlummer(bars, markers);
  if (window.Wyckoff && Wyckoff.apply) {
    if (Wyckoff.bindHost) {
      Wyckoff.bindHost({
        priceChart: () => priceChart,
        priceSeries: () => priceSeries,
        chartBase: chartBase,
        basementHeight: basementPaneHeight,
        bindRangeSync: bindRangeSync,
        bindCrosshairSync: bindCrosshairSync,
      });
    }
    if (Wyckoff.setOn) Wyckoff.setOn(wyckoffOn);
    markers = Wyckoff.apply(bars, markers);
  }
  applyOptPanel(bars);
  applyPctRPanel(bars);
  applyMacdPanel(bars);
  applyKennedyAdPanel(bars);
  applyVolRocPanel(bars);
  applyObvPanel(bars);
  applyRsiStochPanel(bars);
  markers = applyRsxPanel(bars, markers);
  applyMadhPanel(bars);
  applyHaPanel(bars);
  applyCciPanel(bars);
  renderStrategyCard(bars);
  if (window.MacroRadar && MacroRadar.syncCandleOverlay && MacroRadar.isLeiPaneOn && MacroRadar.isLeiPaneOn()) {
    MacroRadar.syncCandleOverlay(true);
  }
  if (window.OnlineRecursion && OnlineRecursion.isOn && OnlineRecursion.isOn() && OnlineRecursion.render) {
    OnlineRecursion.render(bars);
  }
  if (window.PhaseTrail && PhaseTrail.isOn && PhaseTrail.isOn() && PhaseTrail.render) {
    PhaseTrail.render(bars);
  }
  if (window.ZoneClusters && ZoneClusters.isOn && ZoneClusters.isOn() && ZoneClusters.render) {
    ZoneClusters.render(bars);
  }
  if (window.RangeOscillator && RangeOscillator.isOn && RangeOscillator.isOn() && RangeOscillator.render) {
    RangeOscillator.render(bars);
  }
  renderKennedySummary(bars);
  refreshExplainVisibility();
  if (typeof priceSeries.setMarkers === "function") priceSeries.setMarkers(markers);
  let panel = radarNewsHidden ? [] : dayPanel(rows);
  if (!radarNewsHidden && chartUsesWeeklyBars()) {
    const byWeek = new Map();
    panel.forEach((row) => {
      const time = weekEndForDate(bars, row.date);
      if (!time) return;
      const prev = byWeek.get(time);
      if (!prev || row.heat > prev.heat) byWeek.set(time, { ...row, date: time });
    });
    panel = Array.from(byWeek.values()).sort((a, b) => String(a.date).localeCompare(String(b.date)));
  }
  syncBasementVisibility();
  if (radarNewsHidden) {
    heat.setData([]);
    tone.setData([]);
  } else {
    heat.setData(panel.map((row) => ({
      time: row.date,
      value: row.heat,
      color: row.heat >= 4 ? getComputedStyle(root).getPropertyValue("--down").trim() : getComputedStyle(root).getPropertyValue("--warn").trim(),
    })));
    tone.applyOptions({ color: getComputedStyle(root).getPropertyValue("--blue").trim() });
    tone.setData(panel.map((row) => ({ time: row.date, value: row.tone })));
  }
  // Общая временная ось на всех панелях — полный массив time свечей.
  const axisTimes = bars.length ? bars.map((bar) => bar.time) : ["2026-11-01","2026-11-25"];
  axis.setData(axisTimes.map((time) => ({ time, value: 0 })));
  syncFutureWhitespace(bars);
  const focus = () => {
    syncingRange = true;
    if (bars.length) {
      const logical = study
        ? { from: 0, to: bars.length + 2 }
        : { from: Math.max(0, bars.length - VIEW_BARS), to: bars.length - 1 + (futurePadCount() || RIGHT_PAD) };
      const span = Math.max(8, logical.to - logical.from);
      const width = priceEl.clientWidth || 0;
      if (!width) {
        syncingRange = false;
        return;
      }
      const spacing = Math.max(2, Math.min(14, width / span));
      paneCharts().forEach((chart) => {
        try {
          chart.timeScale().applyOptions({ barSpacing: spacing, rightOffset: futurePadCount() ? 2 : RIGHT_PAD, fixLeftEdge: false, fixRightEdge: false });
          chart.timeScale().setVisibleLogicalRange(logical);
        } catch (e) {
          try { chart.timeScale().fitContent(); } catch (e2) {}
        }
      });
    }
    syncingRange = false;
    resizeAllCharts();
    fitVisiblePriceScale(bars);
    try { paintHillBand(); } catch (e) {}
    try {
      if (activeStrategy && bars.length) renderStrategyCard(bars);
    } catch (e) {}
    try { renderDrawings(); } catch (e) {}
    try { if (structureOverlayOn) refreshStructureOverlay(); else paintDrawOverlay(); } catch (e) {}
  };
  focus();
  requestAnimationFrame(() => {
    syncFutureWhitespace(bars);
    focus();
    if (window.MacroRadar && MacroRadar.isLeiPaneOn && MacroRadar.isLeiPaneOn() && MacroRadar.syncCandleOverlay) {
      MacroRadar.syncCandleOverlay(true);
    }
    if (window.OnlineRecursion && OnlineRecursion.isOn && OnlineRecursion.isOn() && OnlineRecursion.render) {
      OnlineRecursion.render(bars);
    }
    if (window.PhaseTrail && PhaseTrail.isOn && PhaseTrail.isOn() && PhaseTrail.render) {
      PhaseTrail.render(bars);
    }
    if (window.ZoneClusters && ZoneClusters.isOn && ZoneClusters.isOn() && ZoneClusters.render) {
      ZoneClusters.render(bars);
    }
    if (window.RangeOscillator && RangeOscillator.isOn && RangeOscillator.isOn() && RangeOscillator.render) {
      RangeOscillator.render(bars);
    }
    try { applyCandleViewport(bars); } catch (e) {}
    try {
      if (volRocOn && window.VolTerrain && VolTerrain.render) {
        VolTerrain.render(bars, { useVisible: true });
        refreshVolRocStatus();
      }
    } catch (e) {}
    try { fitVisiblePriceScale(bars); } catch (e) {}
    try { if (activeStrategy && bars.length) renderStrategyCard(bars); } catch (e) {}
  });
  const feedHidden = radarNewsHidden
    ? `<p class="hint">Новости радара скрыты на свечах. Включите кнопку <span class="mono">📰 Новости</span> над графиком, чтобы снова показать флажки и ленту.</p>`
    : "";
  listEl.innerHTML = `<h2 style="font-size:14px;margin:12px 0 6px">${esc(ticker)}</h2>`
    + (radarNewsHidden ? feedHidden : eventsLagNote(ticker, bars, rows))
    + (radarNewsHidden ? "" : (rows.map((row) => (
    `<article class="event-row"><div class="event-head"><div class="meta">${esc(row.date)} ${esc(row.time_msk)} МСК · жар ${esc(row.heat)} · тон ${esc(row.tone)} · ${esc(row.category)} · ${esc(row.source_channel)}</div>${eventReactionHtml(row, bars)}</div><div>${esc(row.thesis)}</div></article>`
  )).join("") || `<p class="hint">Событий нет.</p>`));
}

priceChart.subscribeCrosshairMove((event) => {
  if (!event.time || !event.point) { tipEl.style.display = "none"; return; }
  if (radarNewsHidden) { tipEl.style.display = "none"; return; }
  const day = typeof event.time === "string" ? event.time : "";
  const rows = eventsOf(currentTicker).filter((row) => row.date === day);
  if (!rows.length) { tipEl.style.display = "none"; return; }
  tipEl.innerHTML = rows.map((row) => (
    `<div class="meta">${esc(row.time_msk)} МСК · ${esc(row.short_label)} · жар ${esc(row.heat)} · тон ${esc(row.tone)}</div><div>${esc(row.thesis)}</div>`
  )).join("<hr>");
  tipEl.style.display = "block";
  const host = priceEl.getBoundingClientRect();
  const tipW = Math.min(340, host.width - 16);
  tipEl.style.maxWidth = tipW + "px";
  let x = event.point.x + 12;
  let y = event.point.y + 12;
  const tipH = tipEl.offsetHeight || 72;
  if (x > host.width - tipW - 8) x = Math.max(8, event.point.x - tipW - 12);
  if (y > host.height - tipH - 8) y = Math.max(8, event.point.y - tipH - 12);
  x = Math.max(4, Math.min(x, host.width - tipW - 4));
  y = Math.max(4, Math.min(y, host.height - tipH - 4));
  tipEl.style.left = x + "px";
  tipEl.style.top = y + "px";
});

safeRun("loops", () => {
const loopsEl = document.getElementById("loops");
if (!loopsEl) return;
const loopsBoard = document.getElementById("loopsBoard");
const loopRows = DATA.loops || [];
if (loopsBoard) loopsBoard.hidden = !loopRows.length;
loopsEl.innerHTML = loopRows.map((loop) => (
  `<article class="loop"><div class="meta">${esc(loop.source)}</div><div>${esc(loop.title)}</div></article>`
)).join("");
});

let curveChart, curveSeries, psChartObj, psSeries;
function applyChartTheme() {
  resizeAllCharts();
  if (curveChart) curveChart.applyOptions(chartBase(260));
  if (psChartObj) psChartObj.applyOptions(chartBase(260));
}
function drawCurve() {
  const el = document.getElementById("curveChart");
  if (!el) return;
  const curve = (DATA && DATA.curve && typeof DATA.curve === "object") ? DATA.curve : {};
  const points = (curve.points || []).filter((p) => p && p.ytm != null);
  const tenorTimes = {
    "1Y": "2020-01-01",
    "2Y": "2020-02-01",
    "5Y": "2020-05-01",
    "10Y": "2020-10-01",
    "15Y": "2021-03-01",
  };
  const timeToTenor = Object.fromEntries(Object.entries(tenorTimes).map(([k, v]) => [v, k]));
  const base = Object.assign(chartBase(260), {
    timeScale: {
      borderColor: getComputedStyle(root).getPropertyValue("--rule").trim() || "#B89856",
      tickMarkFormatter: (time) => {
        const key = typeof time === "string" ? time : "";
        return timeToTenor[key] || "";
      },
    },
    localization: {
      locale: "ru-RU",
      timeFormatter: (time) => timeToTenor[typeof time === "string" ? time : ""] || "",
    },
  });
  if (!curveChart) {
    curveChart = LightweightCharts.createChart(el, base);
    curveSeries = curveChart.addLineSeries({
      color: getComputedStyle(root).getPropertyValue("--blue").trim(),
      lineWidth: 3,
      pointMarkersVisible: true,
      priceFormat: { type: "price", precision: 2, minMove: 0.01 },
    });
  } else {
    curveChart.applyOptions(base);
    curveSeries.applyOptions({ color: getComputedStyle(root).getPropertyValue("--blue").trim() });
  }
  const curveHint = document.getElementById("curveHint");
  if (curveHint) curveHint.textContent = `Срез ${curve.date || "нет"} · точки 1/2/5/10/15 лет.`;
  curveSeries.setData(points.map((p) => ({ time: tenorTimes[p.tenor] || p.tenor, value: p.ytm })));
  curveChart.timeScale().fitContent();
  let legend = document.getElementById("curveLegend");
  if (!legend) {
    legend = document.createElement("div");
    legend.id = "curveLegend";
    legend.className = "meta";
    legend.style.marginTop = "8px";
    el.parentElement.appendChild(legend);
  }
  legend.textContent = points.map((p) => `${p.tenor}: ${fmt(p.ytm, 2)}%`).join("   ·   ");
}
function drawPs() {
  const el = document.getElementById("psChart");
  if (!el) return;
  if (!psChartObj) {
    psChartObj = LightweightCharts.createChart(el, chartBase(260));
    psSeries = psChartObj.addAreaSeries({
      lineColor: getComputedStyle(root).getPropertyValue("--blue").trim(),
      topColor: "rgba(29, 62, 110, 0.28)",
      bottomColor: "rgba(29, 62, 110, 0.02)",
      lineWidth: 2,
    });
  } else {
    psChartObj.applyOptions(chartBase(260));
    psSeries.applyOptions({ lineColor: getComputedStyle(root).getPropertyValue("--blue").trim() });
  }
  const rows = (DATA.ps_history || []).filter((r) => r.ps != null);
  psSeries.setData(rows.map((r) => ({ time: r.date, value: r.ps })));
  psChartObj.timeScale().fitContent();
  const psTab = document.getElementById("tab-ps");
  if (psTab && psTab.classList.contains("active")) drawPsScreen();
}

function renderBonds() {
  const rows = DATA.bonds || [];
  const head = `<tr><th>Статус</th><th>Бумага</th><th>Эмитент</th><th>Рейтинг</th><th class="num">YTM</th><th class="num">Dur</th><th class="num">G, б.п.</th><th class="num">Цена</th><th>Причина / аномалия</th></tr>`;
  const body = rows.map((row) => {
    const cls = row.anomaly ? "anomaly" : "";
    return `<tr class="${cls}"><td>${esc(row.status)}</td><td>${esc(row.shortname || row.secid)}</td><td>${esc(row.issuer)}</td><td>${esc(row.rating)}</td><td class="num">${fmt(row.ytm, 2)}</td><td class="num">${fmt(row.duration_years, 2)}</td><td class="num">${fmt(row.g_spread_bp, 1)}</td><td class="num">${fmt(row.price_pct, 2)}</td><td>${esc(row.reason)}${row.anomaly ? " · " + esc(row.anomaly) : ""}</td></tr>`;
  }).join("");
  document.getElementById("bondsTable").innerHTML = head + (body || `<tr><td colspan="9">Нет строк в bonds_tuesday_latest.csv</td></tr>`);
}

let psFloorBasket = "imoex";
let psVerdictFilter = "";
let psSelected = "";
let psCandleChart = null;
let psCandleSeries = null;
let psStockChart = null;
let psStockLine = null;
let psFloorSeries = null;
let psBandLo = null;
let psBandHi = null;
let psSyncing = false;
let psCrossLock = false;
let psScreenBars = [];
const psStudyOn = { sma: false, rsx: false, pctr: false, rsi: false, stoch: false, ha: false };
const psStudyCharts = {};
const psSmaLines = { s20: null, s50: null, s200: null };

function psChartHands() {
  return {
    handleScroll: { mouseWheel: true, pressedMouseMove: true, horzTouchDrag: true, vertTouchDrag: false },
    handleScale: {
      axisPressedMouseMove: { time: true, price: false },
      axisDoubleClickReset: true,
      mouseWheel: true,
      pinch: true,
    },
  };
}
function psPriceAt(time) {
  const bar = psScreenBars.find((row) => row.time === time);
  return bar ? bar.close : null;
}
function psPsAt(time) {
  const bar = psScreenBars.find((row) => row.time === time);
  const last = psScreenBars.length ? psScreenBars[psScreenBars.length - 1].close : null;
  const paper = psFind(psSelected);
  if (!bar || !last || !paper || paper.ps == null) return null;
  return paper.ps * bar.close / last;
}
function psAllPanes() {
  const list = [];
  if (psCandleChart && psCandleSeries) list.push({ chart: psCandleChart, series: psCandleSeries, crossPrice: psPriceAt });
  if (psStockChart && psStockLine) list.push({ chart: psStockChart, series: psStockLine, crossPrice: psPsAt });
  Object.keys(psStudyCharts).forEach((id) => {
    const pack = psStudyCharts[id];
    const box = document.getElementById("psStudy-" + id);
    if (!pack || !pack.chart || !pack.probe) return;
    if (box && box.style.display === "none") return;
    if (!psStudyOn[id]) return;
    list.push({ chart: pack.chart, series: pack.probe, pack, crossPrice: pack.crossPrice });
  });
  return list;
}
function psPushRange(src) {
  if (psSyncing || !src) return;
  let range = null;
  let spacing = 6;
  try { range = src.timeScale().getVisibleLogicalRange(); } catch (e) { return; }
  if (!range) return;
  try { spacing = src.timeScale().options().barSpacing || spacing; } catch (e) {}
  psSyncing = true;
  psAllPanes().forEach((item) => {
    if (item.chart === src) return;
    try {
      item.chart.timeScale().applyOptions({ barSpacing: spacing, rightOffset: RIGHT_PAD });
      item.chart.timeScale().setVisibleLogicalRange(range);
    } catch (e) {}
  });
  psSyncing = false;
}
function psWatchRange(chart) {
  if (!chart || chart.__psRange) return;
  chart.__psRange = true;
  chart.timeScale().subscribeVisibleLogicalRangeChange(() => psPushRange(chart));
}
function psFmtDay(time) {
  const s = time == null ? "" : String(time);
  const m = s.match(/^(\d{4})-(\d{2})-(\d{2})/);
  return m ? m[3] + "." + m[2] + "." + m[1] : s;
}
function psNum(v, digits) {
  if (v == null || Number.isNaN(Number(v))) return "—";
  return Number(v).toFixed(digits).replace(".", ",");
}
function psIndexAt(time) {
  if (!time) return -1;
  return psScreenBars.findIndex((bar) => bar.time === time);
}
function psAt(values, time) {
  const i = psIndexAt(time);
  if (i < 0 || !values || values[i] == null || Number.isNaN(values[i])) return null;
  return values[i];
}
function psPaintReadout(time) {
  const host = document.getElementById("psCrossRead");
  const i = psIndexAt(time);
  const bar = i >= 0 ? psScreenBars[i] : (psScreenBars[psScreenBars.length - 1] || null);
  const day = bar ? psFmtDay(bar.time) : "";
  if (host) {
    if (!bar) host.textContent = "Наведите на свечу — P/S и индикаторы встанут на этот же день.";
    else {
      const parts = [`${day}`, `O ${psNum(bar.open, 2)}`, `H ${psNum(bar.high, 2)}`, `L ${psNum(bar.low, 2)}`, `C ${psNum(bar.close, 2)}`];
      Object.keys(psStudyCharts).forEach((id) => {
        const pack = psStudyCharts[id];
        const box = document.getElementById("psStudy-" + id);
        if (!pack || !pack.readout || !box || box.style.display === "none") return;
        if (!psStudyOn[id]) return;
        const text = pack.readout(bar.time);
        if (text) parts.push(text);
      });
      host.textContent = parts.join("  ·  ");
    }
  }
  Object.keys(psStudyCharts).forEach((id) => {
    const pack = psStudyCharts[id];
    const box = document.getElementById("psStudy-" + id);
    if (!pack || !box) return;
    const h3 = box.querySelector("h3");
    if (!h3) return;
    if (!bar || !psStudyOn[id] || box.style.display === "none") {
      h3.textContent = pack.title || h3.textContent;
      return;
    }
    const extra = pack.readout ? pack.readout(bar.time) : "";
    h3.textContent = `${pack.title} · ${day}${extra ? " · " + extra : ""}`;
  });
}
function psApplyCrosshair(src, time) {
  if (psCrossLock) return;
  psCrossLock = true;
  psAllPanes().forEach((item) => {
    if (item.chart === src) return;
    try {
      if (!time || !item.series) item.chart.clearCrosshairPosition();
      else {
        const price = item.crossPrice ? item.crossPrice(time) : null;
        if (price == null) item.chart.clearCrosshairPosition();
        else item.chart.setCrosshairPosition(price, time, item.series);
      }
    } catch (e) {}
  });
  psPaintReadout(time);
  psCrossLock = false;
}
function psBindCrosshair(chart, fallback) {
  if (!chart || chart.__psCross) return;
  chart.__psCross = true;
  chart.subscribeCrosshairMove((param) => {
    const time = param && param.time ? param.time : null;
    psApplyCrosshair(chart, time);
  });
  if (fallback != null) chart.__psFallback = fallback;
}
function psStudyBox(id, title) {
  let box = document.getElementById("psStudy-" + id);
  if (!box) {
    const stack = document.getElementById("psStudyStack");
    if (!stack) return null;
    box = document.createElement("div");
    box.className = "ps-study";
    box.id = "psStudy-" + id;
    box.innerHTML = `<h3></h3><div class="chart" id="psStudyChart-${id}"></div><p class="hint"></p>`;
    stack.appendChild(box);
  }
  box.querySelector("h3").textContent = title;
  box.style.display = "block";
  return box;
}
function psStudyChart(id, height) {
  const host = document.getElementById("psStudyChart-" + id);
  if (!host || typeof LightweightCharts === "undefined") return null;
  if (!psStudyCharts[id]) {
    const chart = LightweightCharts.createChart(host, Object.assign(chartBase(height), psChartHands()));
    psStudyCharts[id] = { chart };
    psWatchRange(chart);
    psBindCrosshair(chart);
  }
  const width = Math.max(host.clientWidth || 640, 280);
  psStudyCharts[id].chart.applyOptions(Object.assign(chartBase(height), psChartHands(), { width, height }));
  return psStudyCharts[id];
}
function psAligned(bars, values) {
  return bars.map((bar, i) => {
    const v = values ? values[i] : null;
    if (v == null || Number.isNaN(v)) return { time: bar.time };
    return { time: bar.time, value: v };
  });
}
function psLevelFull(bars, level) {
  return bars.map((bar) => ({ time: bar.time, value: level }));
}
function psMatchScales() {
  const charts = psAllPanes().map((item) => item.chart);
  let width = 86;
  charts.forEach((chart) => {
    try {
      const scale = chart.priceScale("right").width();
      if (scale > width) width = scale;
    } catch (e) {}
  });
  charts.forEach((chart) => {
    try { chart.priceScale("right").applyOptions({ minimumWidth: width }); } catch (e) {}
  });
}
function psWilliamsR(bars, period) {
  const out = new Array(bars.length).fill(null);
  for (let i = period - 1; i < bars.length; i++) {
    let hi = -Infinity;
    let lo = Infinity;
    for (let j = i - period + 1; j <= i; j++) {
      hi = Math.max(hi, bars[j].high);
      lo = Math.min(lo, bars[j].low);
    }
    out[i] = hi === lo ? -50 : -100 * ((hi - bars[i].close) / (hi - lo));
  }
  return out;
}
function psHideStudy(id) {
  const box = document.getElementById("psStudy-" + id);
  if (box) box.style.display = "none";
}
function drawPsStudies() {
  const bars = psScreenBars.length
    ? psScreenBars
    : psBars(psSelected).filter((bar) => bar && bar.time && bar.close != null && bar.high != null && bar.low != null);
  const closes = bars.map((bar) => bar.close);
  if (psSmaLines.s20) {
    if (psStudyOn.sma && bars.length) {
      psSmaLines.s20.setData(psAligned(bars, sma(closes, 20)));
      psSmaLines.s50.setData(psAligned(bars, sma(closes, 50)));
      psSmaLines.s200.setData(psAligned(bars, sma(closes, 200)));
    } else {
      psSmaLines.s20.setData([]);
      psSmaLines.s50.setData([]);
      psSmaLines.s200.setData([]);
    }
  }
  const paint = (id, title, note, setup) => {
    if (!psStudyOn[id] || !bars.length) {
      psHideStudy(id);
      return;
    }
    const box = psStudyBox(id, title);
    if (!box) return;
    const hint = box.querySelector(".hint");
    if (hint) hint.textContent = note;
    const pack = psStudyChart(id, 170);
    if (!pack) return;
    pack.title = title;
    setup(pack);
    try {
      const range = psCandleChart && psCandleChart.timeScale().getVisibleLogicalRange();
      if (range) {
        psSyncing = true;
        pack.chart.timeScale().applyOptions({ rightOffset: RIGHT_PAD });
        pack.chart.timeScale().setVisibleLogicalRange(range);
        psSyncing = false;
      }
    } catch (e) { psSyncing = false; }
  };
  paint("rsx", "Jurik RSX (14)", "Выше 50 — ход вверх, ниже 50 — ход вниз. Слом наклона без свечи входом не считается.", (pack) => {
    if (!pack.line) {
      pack.line = pack.chart.addLineSeries({ color: "#1d4ed8", lineWidth: 2, priceLineVisible: false });
      pack.mid = pack.chart.addLineSeries({ color: "#5C4F38", lineWidth: 1, lineStyle: 2, priceLineVisible: false });
    }
    const rsx = jurikRsx(closes, 14);
    pack.values = rsx;
    pack.probe = pack.line;
    pack.crossPrice = (time) => psAt(rsx, time) == null ? 50 : psAt(rsx, time);
    pack.readout = (time) => `RSX ${psNum(psAt(rsx, time), 1)}`;
    pack.line.setData(psAligned(bars, rsx));
    pack.mid.setData(psLevelFull(bars, 50));
  });
  paint("pctr", "%R (14)", "Около 0 бумага у верхней границы 14 дней, около −100 — у нижней. Пунктир −20 и −80.", (pack) => {
    if (!pack.line) {
      pack.line = pack.chart.addLineSeries({ color: "#1d4ed8", lineWidth: 2, priceLineVisible: false });
      pack.hi = pack.chart.addLineSeries({ color: "#8b1e12", lineWidth: 1, lineStyle: 2, priceLineVisible: false });
      pack.lo = pack.chart.addLineSeries({ color: "#1b6b3a", lineWidth: 1, lineStyle: 2, priceLineVisible: false });
    }
    const wr = psWilliamsR(bars, 14);
    pack.values = wr;
    pack.probe = pack.line;
    pack.crossPrice = (time) => psAt(wr, time) == null ? -50 : psAt(wr, time);
    pack.readout = (time) => `%R ${psNum(psAt(wr, time), 1)}`;
    pack.line.setData(psAligned(bars, wr));
    pack.hi.setData(psLevelFull(bars, -20));
    pack.lo.setData(psLevelFull(bars, -80));
  });
  paint("rsi", "RSI (14)", "70 и выше — перекуплен, 30 и ниже — перепродан, 50 — середина хода.", (pack) => {
    if (!pack.line) {
      pack.line = pack.chart.addLineSeries({ color: "#1d4ed8", lineWidth: 2, priceLineVisible: false });
      pack.hi = pack.chart.addLineSeries({ color: "#8b1e12", lineWidth: 1, lineStyle: 2, priceLineVisible: false });
      pack.mid = pack.chart.addLineSeries({ color: "#5C4F38", lineWidth: 1, lineStyle: 2, priceLineVisible: false });
      pack.lo = pack.chart.addLineSeries({ color: "#1b6b3a", lineWidth: 1, lineStyle: 2, priceLineVisible: false });
    }
    const rsi = rsiWilder(closes, 14);
    pack.values = rsi;
    pack.probe = pack.line;
    pack.crossPrice = (time) => psAt(rsi, time) == null ? 50 : psAt(rsi, time);
    pack.readout = (time) => `RSI ${psNum(psAt(rsi, time), 1)}`;
    pack.line.setData(psAligned(bars, rsi));
    pack.hi.setData(psLevelFull(bars, 70));
    pack.mid.setData(psLevelFull(bars, 50));
    pack.lo.setData(psLevelFull(bars, 30));
  });
  paint("stoch", "Stochastic (8, 5, 3)", "Синяя линия — %K, оранжевая — %D. Пересечение снизу у 20 смотрит вверх, сверху у 80 — вниз.", (pack) => {
    if (!pack.k) {
      pack.k = pack.chart.addLineSeries({ color: "#1d4ed8", lineWidth: 2, priceLineVisible: false });
      pack.d = pack.chart.addLineSeries({ color: "#b45309", lineWidth: 2, priceLineVisible: false });
      pack.hi = pack.chart.addLineSeries({ color: "#8b1e12", lineWidth: 1, lineStyle: 2, priceLineVisible: false });
      pack.lo = pack.chart.addLineSeries({ color: "#1b6b3a", lineWidth: 1, lineStyle: 2, priceLineVisible: false });
    }
    const st = stochastic(bars, 8, 5, 3);
    pack.values = st.k;
    pack.probe = pack.k;
    pack.crossPrice = (time) => psAt(st.k, time) == null ? 50 : psAt(st.k, time);
    pack.readout = (time) => `%K ${psNum(psAt(st.k, time), 1)}  %D ${psNum(psAt(st.d, time), 1)}`;
    pack.k.setData(psAligned(bars, st.k));
    pack.d.setData(psAligned(bars, st.d));
    pack.hi.setData(psLevelFull(bars, 80));
    pack.lo.setData(psLevelFull(bars, 20));
  });
  paint("ha", "Heikin-Ashi", "Сглаженные свечи того же дня, что и основная свеча. Серия зелёных без нижних теней — ход вверх, красных без верхних — ход вниз.", (pack) => {
    if (!pack.candles) pack.candles = pack.chart.addCandlestickSeries(candleOptions());
    const ha = heikinAshi(bars);
    pack.ha = ha;
    pack.probe = pack.candles;
    pack.crossPrice = (time) => {
      const row = ha.find((bar) => bar.time === time);
      return row ? row.close : null;
    };
    pack.readout = (time) => {
      const row = ha.find((bar) => bar.time === time);
      return row ? `HA ${psNum(row.close, 2)}` : "";
    };
    pack.candles.setData(ha);
  });
  psMatchScales();
  if (psCandleChart) psPushRange(psCandleChart);
  psPaintReadout(bars.length ? bars[bars.length - 1].time : null);
  requestAnimationFrame(() => {
    psMatchScales();
    if (psCandleChart) psPushRange(psCandleChart);
  });
}

function psComma(n, digits) {
  if (n == null || Number.isNaN(Number(n))) return "—";
  return Number(n).toFixed(digits).replace(".", ",");
}
function psSigned(n) {
  if (n == null || Number.isNaN(Number(n))) return "нет шкалы";
  const body = Math.abs(Number(n)).toFixed(1).replace(".", ",");
  if (n > 0) return `+${body}%`;
  if (n < 0) return `−${body}%`;
  return "0%";
}
function psBook() {
  try {
    const raw = JSON.parse(localStorage.getItem("psFloorBook") || "");
    return {
      bought: Array.isArray(raw.bought) ? raw.bought : [],
      planned: Array.isArray(raw.planned) ? raw.planned : [],
    };
  } catch (e) {
    return { bought: [], planned: [] };
  }
}
function psSaveBook(book) {
  try { localStorage.setItem("psFloorBook", JSON.stringify(book)); } catch (e) {}
}
function psPlace(depth) {
  const lo = -50;
  const hi = 45;
  const clamped = Math.max(lo, Math.min(hi, depth));
  return ((clamped - lo) / (hi - lo)) * 100;
}
function psVerdict(paper) {
  if (!paper || paper.depth == null) return "none";
  if (paper.kind === "high") return "short";
  if (paper.kind === "ban") return "watch";
  if (paper.kind === "best" && paper.depth >= -12 && paper.depth <= 8) return "best";
  return "watch";
}
function psVerdictWhy(paper, verdict) {
  if (paper && paper.kind === "best" && verdict === "watch") {
    return "18.11 была в лучших. Сейчас глубже 12% под полом — наблюдаем, в лучшие не держим.";
  }
  if (verdict === "best") return "Лучшая: точка у своего пола, в полосе −12%…+5%. Месяц ещё не закрыт.";
  if (verdict === "short") return "Шорт: P/S выше потолка своего ряда.";
  if (verdict === "watch") return "Наблюдаем: глубоко под полом, внутри ряда или запрет на долгий вход. Шорт отсюда не следует.";
  return "Шкалы пола нет.";
}
function psMeter(depth, verdict) {
  const dot = psPlace(depth);
  const bandL = psPlace(-12);
  const bandR = psPlace(5);
  const floor = psPlace(0);
  return `<div class="ps-meter" title="шкала от −50% до +45% к полу">
    <div class="track"></div>
    <div class="band" style="left:${bandL.toFixed(2)}%;width:${(bandR - bandL).toFixed(2)}%"></div>
    <div class="floor" style="left:${floor.toFixed(2)}%"></div>
    <div class="dot ${esc(verdict)}" style="left:calc(${dot.toFixed(2)}% - 4px)"></div>
  </div>`;
}
function psFind(ticker) {
  const key = String(ticker || "").trim().toUpperCase();
  return ((DATA.ps_floor && DATA.ps_floor.papers) || []).find((paper) => paper.t === key);
}
function psPapers() {
  return ((DATA.ps_floor && DATA.ps_floor.papers) || []).filter((paper) => paper.basket === psFloorBasket);
}
function psVisible() {
  return psPapers().filter((paper) => !psVerdictFilter || psVerdict(paper) === psVerdictFilter);
}
function psBars(ticker) {
  const bars = (DATA.candles && DATA.candles.bars) || {};
  if (bars[ticker] && bars[ticker].length) return bars[ticker];
  const alias = { X5: "FIVE", SNGS: "SURG" }[ticker];
  return (alias && bars[alias]) || [];
}
function psFloorAdd(list) {
  const input = document.getElementById("psFloorDraft");
  const ticker = (input && input.value || "").trim().toUpperCase();
  if (!ticker) return;
  const book = psBook();
  if (!book[list].includes(ticker)) book[list].push(ticker);
  psSaveBook(book);
  if (input) input.value = "";
  renderPsFloor();
}
function psFloorRemove(list, ticker) {
  const book = psBook();
  book[list] = book[list].filter((item) => item !== ticker);
  psSaveBook(book);
  renderPsFloor();
}
function ensurePsScreen() {
  const candleEl = document.getElementById("psCandleChart");
  const stockEl = document.getElementById("psStockChart");
  if (!candleEl || !stockEl || typeof LightweightCharts === "undefined") return false;
  if (!psCandleChart) {
    psCandleChart = LightweightCharts.createChart(candleEl, Object.assign(chartBase(380), psChartHands()));
    psCandleSeries = psCandleChart.addCandlestickSeries(candleOptions());
    psSmaLines.s20 = psCandleChart.addLineSeries({ color: "#1d4ed8", lineWidth: 1, priceLineVisible: false, lastValueVisible: false });
    psSmaLines.s50 = psCandleChart.addLineSeries({ color: "#b45309", lineWidth: 1, priceLineVisible: false, lastValueVisible: false });
    psSmaLines.s200 = psCandleChart.addLineSeries({ color: "#1C1915", lineWidth: 2, priceLineVisible: false, lastValueVisible: false });
    psStockChart = LightweightCharts.createChart(stockEl, Object.assign(chartBase(210), psChartHands()));
    const psFmt = { type: "price", precision: 3, minMove: 0.001 };
    psStockLine = psStockChart.addLineSeries({ color: "#1d4ed8", lineWidth: 2, priceFormat: psFmt });
    psFloorSeries = psStockChart.addLineSeries({ color: "#1C1915", lineWidth: 1, lineStyle: 2, priceFormat: psFmt });
    psBandLo = psStockChart.addLineSeries({ color: "rgba(27,107,58,0.95)", lineWidth: 1, lineStyle: 2, priceFormat: psFmt });
    psBandHi = psStockChart.addLineSeries({ color: "rgba(27,107,58,0.95)", lineWidth: 1, lineStyle: 2, priceFormat: psFmt });
    psWatchRange(psCandleChart);
    psWatchRange(psStockChart);
    psBindCrosshair(psCandleChart);
    psBindCrosshair(psStockChart);
    if (!psCandleChart.__drawPaint) {
      psCandleChart.__drawPaint = true;
      psCandleChart.timeScale().subscribeVisibleLogicalRangeChange(() => {
        try {
          syncDrawOverlaySize(drawSurface("ps"));
          paintDrawOverlay();
        } catch (e) {}
      });
    }
  } else {
    psCandleChart.applyOptions(Object.assign(chartBase(380), psChartHands()));
    psStockChart.applyOptions(Object.assign(chartBase(210), psChartHands()));
    psCandleSeries.applyOptions(candleOptions());
  }
  return true;
}
function drawPsScreen() {
  const paper = psFind(psSelected);
  const label = document.getElementById("psScreenLabel");
  const note = document.getElementById("psScreenVerdict");
  if (!paper) {
    if (label) label.textContent = "Выберите тикер";
    drawPsStudies();
    return;
  }
  const verdict = psVerdict(paper);
  const title = { best: "Лучшая", watch: "Наблюдаем", short: "Шорт", none: "Без шкалы" }[verdict] || verdict;
  if (label) {
    label.textContent = `${paper.name} · ${paper.t} · ${title} · P/S ${psComma(paper.ps, 3)} · к полу ${psSigned(paper.depth)}`;
  }
  if (!ensurePsScreen()) return;
  const candleHost = document.getElementById("psCandleChart");
  const stockHost = document.getElementById("psStockChart");
  const width = Math.max(candleHost.clientWidth || stockHost.clientWidth || 640, 280);
  psCandleChart.applyOptions({ width, height: 380 });
  psStockChart.applyOptions({ width: Math.max(stockHost.clientWidth || width, 280), height: 210 });
  const raw = psBars(paper.t);
  const candles = raw.map((bar) => ({
    time: bar.time, open: bar.open, high: bar.high, low: bar.low, close: bar.close,
  })).filter((bar) => bar.time && bar.open != null && bar.close != null);
  psScreenBars = candles;
  psCandleSeries.setData(candles);
  const last = candles.length ? candles[candles.length - 1].close : null;
  const psPoints = (last && paper.ps != null)
    ? candles.map((bar) => ({ time: bar.time, value: paper.ps * bar.close / last })).filter((point) => Number.isFinite(point.value))
    : [];
  psStockLine.setData(psPoints);
  const span = psPoints.length ? psPoints : [];
  const flat = (value) => span.map((point) => ({ time: point.time, value }));
  psFloorSeries.setData(paper.floor != null && span.length ? flat(paper.floor) : []);
  psBandLo.setData(paper.floor != null && span.length ? flat(paper.floor * 0.88) : []);
  psBandHi.setData(paper.floor != null && span.length ? flat(paper.floor * 1.05) : []);
  if (candles.length) {
    const i0 = candles.findIndex((bar) => bar.time >= "2025-01-01");
    const logical = { from: i0 < 0 ? Math.max(0, candles.length - 180) : i0, to: candles.length + 4 };
    psSyncing = true;
    try {
      psCandleChart.timeScale().applyOptions({ barSpacing: 8, rightOffset: RIGHT_PAD });
      psCandleChart.timeScale().setVisibleLogicalRange(logical);
      psStockChart.timeScale().applyOptions({ barSpacing: 8, rightOffset: RIGHT_PAD });
      psStockChart.timeScale().setVisibleLogicalRange(logical);
    } catch (e) {}
    psSyncing = false;
    psPushRange(psCandleChart);
  }
  if (note) {
    const extra = candles.length ? "" : " В кэше свечей этой бумаги нет.";
    const issuer = paper.note ? ` ${paper.note}` : "";
    note.textContent = `${psVerdictWhy(paper, verdict)}${issuer}${extra}`;
  }
    drawPsStudies();
  if (window.FinanceCalc && paper && paper.t) FinanceCalc.showStock(paper.t);
  try {
    syncDrawOverlaySize(drawSurface("ps"));
    renderDrawingsOn(drawSurface("ps"));
    paintDrawOverlay();
  } catch (e) {}
}
function selectPs(ticker, scrollUp) {
  const paper = psFind(ticker);
  if (!paper) return;
  psSelected = paper.t;
  if (paper.basket && paper.basket !== psFloorBasket) {
    psFloorBasket = paper.basket;
    psVerdictFilter = "";
    renderPsFloor();
  }
  document.querySelectorAll("#psFloorBoard [data-ps]").forEach((el) => {
    el.classList.toggle("active", el.getAttribute("data-ps") === psSelected);
  });
  const tab = document.getElementById("tab-ps");
  if (tab && tab.classList.contains("active")) drawPsScreen();
  if (scrollUp) {
    const screen = document.getElementById("psScreen");
    if (screen) screen.scrollIntoView({ behavior: "smooth", block: "start" });
  }
}
function renderPsFloor() {
  const pack = DATA.ps_floor || { papers: [] };
  const hint = document.getElementById("psFloorHint");
  if (hint) {
    const live = pack.as_of_live ? ` Клиринг бумаг IMOEX ${pack.as_of_live}.` : "";
    hint.textContent = `Пол ряда — срез ${pack.as_of_floor || "18.11.2026"}.${live} Ниже — пояснение шкалы и полосы входа.`;
  }
  document.querySelectorAll("#psFloorBasket button").forEach((btn) => {
    btn.classList.toggle("active", btn.getAttribute("data-basket") === psFloorBasket);
  });
  const basketPapers = psPapers();
  if (!psFind(psSelected) || (psFind(psSelected) || {}).basket !== psFloorBasket) {
    const preferred = basketPapers.find((paper) => psVerdict(paper) === "best") || basketPapers.find((paper) => paper.depth != null) || basketPapers[0];
    psSelected = preferred ? preferred.t : "";
  }
  const groups = { best: [], watch: [], short: [] };
  basketPapers.forEach((paper) => {
    const verdict = psVerdict(paper);
    if (groups[verdict]) groups[verdict].push(paper);
  });
  ["best", "watch", "short"].forEach((key) => {
    groups[key].sort((a, b) => (a.depth == null ? 1 : a.depth) - (b.depth == null ? 1 : b.depth));
  });
  const verdictHost = document.getElementById("psVerdicts");
  if (verdictHost) {
    const card = (key, label, blurb) => {
      const rows = groups[key];
      const chips = rows.slice(0, 8).map((paper) => (
        `<span class="ps-chip" data-ps="${esc(paper.t)}">${esc(paper.t)}</span>`
      )).join("");
      const more = rows.length > 8 ? `<span class="meta">+${rows.length - 8}</span>` : "";
      return `<button type="button" class="ps-verdict ${key}${psVerdictFilter === key ? " active" : ""}" data-verdict="${key}">
        <div class="k">${label}</div>
        <div class="n">${rows.length}</div>
        <div class="ps-note">${blurb}</div>
        <div class="ps-chips">${chips}${more}</div>
      </button>`;
    };
    verdictHost.innerHTML = card("best", "Лучшие", "В полосе −12%…+5% к полу — лучший вход месяца")
      + card("watch", "Наблюдаем", "Глубоко под полом, внутри ряда или запрет")
      + card("short", "Шорт", "Выше потолка своего ряда");
  }
  const shown = psVisible().slice().sort((a, b) => {
    if (a.depth == null) return 1;
    if (b.depth == null) return -1;
    return a.depth - b.depth;
  });
  const switches = document.getElementById("psTickerSwitch");
  if (switches) {
    switches.innerHTML = shown.map((paper) => {
      const verdict = psVerdict(paper);
      const on = paper.t === psSelected ? " active" : "";
      return `<button type="button" class="ps-pick ${verdict}${on}" data-ps="${esc(paper.t)}">${esc(paper.t)}</button>`;
    }).join("") || `<span class="hint">Нет тикеров</span>`;
  }
  const list = document.getElementById("psFloorList");
  if (list) {
    list.innerHTML = shown.map((paper) => {
      const verdict = psVerdict(paper);
      const years = paper.y0 && paper.y1 ? `${String(paper.y0).slice(2)}–${String(paper.y1).slice(2)}` : "";
      const meter = paper.depth == null ? `<span class="meta">Шкалы нет</span>` : psMeter(paper.depth, verdict);
      const right = paper.depth == null ? psComma(paper.ps, 2) : `${psSigned(paper.depth)} <span class="meta">${psComma(paper.ps, 2)}${years ? " " + years : ""}</span>`;
      const note = paper.note ? `<div class="ps-note">${esc(paper.note)}</div>` : "";
      return `<div class="ps-slider ${verdict}${paper.t === psSelected ? " active" : ""}" data-ps="${esc(paper.t)}" role="button" tabindex="0">
        <div><strong>${esc(paper.name)}</strong> <span class="meta">${esc(paper.t)}</span>${note}</div>
        <div>${meter}</div>
        <div class="num">${right}</div>
      </div>`;
    }).join("") || `<p class="hint">В этом выводе пусто.</p>`;
  }
  const book = psBook();
  const books = document.getElementById("psFloorBooks");
  if (books) {
    const column = (titleText, key) => {
      if (!book[key].length) return `<div><h3>${titleText}</h3><p class="hint">Пусто</p></div>`;
      const rows = book[key].map((ticker) => {
        const paper = psFind(ticker);
        const label = paper ? `${esc(paper.name)} · ${esc(paper.t)} · ${psSigned(paper.depth)}` : `${esc(ticker)} нет в срезе`;
        return `<div class="ps-slider" data-ps="${esc(ticker)}"><div>${label}</div><div></div><div><button type="button" data-list="${key}" data-remove="${esc(ticker)}">Убрать</button></div></div>`;
      }).join("");
      return `<div><h3>${titleText}</h3>${rows}</div>`;
    };
    books.innerHTML = column("Куплено", "bought") + column("Собираюсь купить", "planned");
  }
  const tableWrap = document.getElementById("psFloorTableWrap");
  if (tableWrap) {
    if (psFloorBasket !== "bmi") {
      tableWrap.innerHTML = "";
    } else {
      const bmi = (pack.papers || []).filter((paper) => paper.basket === "bmi");
      const head = `<tr><th>Бумага</th><th>Тикер</th><th class="num">Вес, %</th><th class="num">P/S</th><th class="num">К полу</th><th>Вывод</th></tr>`;
      const body = bmi.map((paper) => {
        const verdict = psVerdict(paper);
        const name = { best: "лучшая", watch: "наблюдаем", short: "шорт", none: "нет шкалы" }[verdict];
        return `<tr><td>${esc(paper.name)}</td><td>${esc(paper.t)}</td><td class="num">${paper.w == null ? "" : psComma(paper.w, 2)}</td><td class="num">${psComma(paper.ps, 3)}</td><td class="num">${paper.depth == null ? "нет шкалы" : psSigned(paper.depth)}</td><td>${name}</td></tr>`;
      }).join("");
      tableWrap.innerHTML = `<table class="grid">${head}${body}</table>`;
    }
  }
  document.querySelectorAll("#psFloorBoard [data-ps]").forEach((el) => {
    el.classList.toggle("active", el.getAttribute("data-ps") === psSelected);
  });
}
function bindPsFloor() {
  const board = document.getElementById("psFloorBoard");
  if (!board || board.dataset.bound) return;
  board.dataset.bound = "1";
  board.addEventListener("click", (event) => {
    const study = event.target.closest("button[data-study]");
    if (study && psStudyOn[study.getAttribute("data-study")] != null) {
      const key = study.getAttribute("data-study");
      psStudyOn[key] = !psStudyOn[key];
      study.classList.toggle("active", psStudyOn[key]);
      drawPsStudies();
      return;
    }
    const remove = event.target.closest("button[data-remove]");
    if (remove) {
      event.stopPropagation();
      psFloorRemove(remove.getAttribute("data-list"), remove.getAttribute("data-remove"));
      return;
    }
    const pick = event.target.closest("[data-ps]");
    if (pick && pick.getAttribute("data-ps")) {
      selectPs(pick.getAttribute("data-ps"), pick.classList.contains("ps-slider"));
      return;
    }
    const basket = event.target.closest("button[data-basket]");
    if (basket) {
      psFloorBasket = basket.getAttribute("data-basket");
      psVerdictFilter = "";
      psSelected = "";
      renderPsFloor();
      const tab = document.getElementById("tab-ps");
      if (tab && tab.classList.contains("active")) drawPsScreen();
      return;
    }
    const verdict = event.target.closest("button[data-verdict]");
    if (verdict) {
      const key = verdict.getAttribute("data-verdict");
      psVerdictFilter = psVerdictFilter === key ? "" : key;
      renderPsFloor();
    }
  });
  const bought = document.getElementById("psFloorBought");
  const planned = document.getElementById("psFloorPlanned");
  if (bought) bought.addEventListener("click", () => psFloorAdd("bought"));
  if (planned) planned.addEventListener("click", () => psFloorAdd("planned"));
  const draft = document.getElementById("psFloorDraft");
  if (draft) draft.addEventListener("keydown", (event) => {
    if (event.key === "Enter") psFloorAdd("bought");
  });
}

let stockRadarMode = "all";
let minerviniLeadersOnly = false;
const STOCK_RADAR_WATCH_KEY = "stockRadarWatch";
const STOCK_RADAR_DIV_MIN = 8;
const STOCK_RADAR_SCTR_MIN = 65;
const RRG_PHASE_RU = { Lead: "Leading", Improve: "Improving", Weaken: "Weakening", Lag: "Lagging" };

function stockRadarFund(ticker) {
  const pack = (DATA.stock_fund && DATA.stock_fund.items) || {};
  const t = String(ticker || "").toUpperCase();
  return pack[t] || pack[t === "X5" ? "FIVE" : t] || null;
}

function fundTonePe(pe) {
  if (pe == null || !Number.isFinite(pe)) return "";
  if (pe <= 0) return "bad";
  if (pe < 8) return "good";
  if (pe < 15) return "warn";
  return "bad";
}
function fundToneDebt(nd) {
  if (nd == null || !Number.isFinite(nd)) return "";
  if (nd < 1.5) return "good";
  if (nd < 3.5) return "warn";
  return "bad";
}
function fundToneRoe(roe) {
  if (roe == null || !Number.isFinite(roe)) return "";
  if (roe > 15) return "good";
  if (roe > 5) return "warn";
  return "bad";
}

function stockRadarWatch() {
  try {
    const raw = JSON.parse(localStorage.getItem(STOCK_RADAR_WATCH_KEY) || "[]");
    return Array.isArray(raw) ? raw.map((t) => String(t || "").toUpperCase()).filter(Boolean) : [];
  } catch (e) {
    return [];
  }
}
function stockRadarSaveWatch(list) {
  try { localStorage.setItem(STOCK_RADAR_WATCH_KEY, JSON.stringify(list)); } catch (e) {}
}
function stockRadarToggleWatch(ticker) {
  const key = String(ticker || "").toUpperCase();
  if (!key) return;
  const list = stockRadarWatch();
  const i = list.indexOf(key);
  if (i >= 0) list.splice(i, 1);
  else list.push(key);
  stockRadarSaveWatch(list);
}

function stockRadarDivRow(ticker) {
  const pack = (DATA && DATA.stock_div && DATA.stock_div.items) || {};
  return pack[ticker] || pack[String(ticker || "").toUpperCase()] || null;
}

function stockRadarSectorCode(ticker) {
  const map = (DATA.rrg && DATA.rrg.ticker_sector) || {};
  const t = String(ticker || "").toUpperCase();
  return map[t] || map[t === "X5" ? "FIVE" : t] || null;
}

let _radarSectorPhaseCache = null;
let _radarSectorPhaseRetry = false;
function stockRadarSectorPhases() {
  if (_radarSectorPhaseCache && Object.keys(_radarSectorPhaseCache).length) {
    return _radarSectorPhaseCache;
  }
  const out = {};
  try {
    const pack = DATA.rrg || {};
    // 1) Снимок со сборки — не зависит от порядка загрузки RrgAgent.
    const baked = pack.sector_phases || {};
    Object.keys(baked).forEach((code) => {
      if (baked[code]) out[code] = baked[code];
    });
    // 2) Живой пересчёт, если агент уже доступен.
    if (window.RrgAgent && typeof RrgAgent.scanUniverse === "function") {
      const scan = RrgAgent.scanUniverse(pack) || {};
      const rows = scan.rows || [];
      (Array.isArray(rows) ? rows : []).forEach((r) => {
        if (!r || !r.code) return;
        const phase = r.qW || r.qD || r.qM || null;
        if (phase) out[r.code] = phase;
      });
    } else if (!Object.keys(out).length && !_radarSectorPhaseRetry) {
      // RrgAgent грузится позже основного скрипта — один отложенный перерисов.
      _radarSectorPhaseRetry = true;
      setTimeout(() => {
        _radarSectorPhaseCache = null;
        safeRun("renderPsTable:rrg-ready", renderPsTable);
      }, 0);
    }
  } catch (e) {
    console.error("[dashboard] stockRadarSectorPhases", e);
  }
  if (Object.keys(out).length) _radarSectorPhaseCache = out;
  return out;
}

function stockRadarTech(ticker) {
  const bars = ((DATA.candles && DATA.candles.bars) || {})[ticker] || [];
  if (!bars.length) return { ok: false };
  const closes = bars.map((b) => (b && b.close != null ? Number(b.close) : null)).filter((v) => v != null && Number.isFinite(v));
  if (closes.length < 30) return { ok: false };
  const sma200Arr = typeof sma === "function" ? sma(closes, 200) : [];
  let sma200 = null;
  for (let i = sma200Arr.length - 1; i >= 0; i--) {
    if (sma200Arr[i] != null && Number.isFinite(sma200Arr[i])) { sma200 = sma200Arr[i]; break; }
  }
  const last = closes[closes.length - 1];
  const vsSma = sma200 != null && sma200 > 0 ? ((last / sma200) - 1) * 100 : null;
  let rsx = null;
  try {
    if (typeof computeRsxPack === "function") {
      const pack = computeRsxPack(bars);
      rsx = pack && pack.status ? pack.status.value : null;
    } else if (typeof jurikRsx === "function") {
      const arr = jurikRsx(closes, 14);
      for (let i = arr.length - 1; i >= 0; i--) {
        if (arr[i] != null && Number.isFinite(arr[i])) { rsx = arr[i]; break; }
      }
    }
  } catch (e) {}
  return { ok: true, last, sma200, vsSma, rsx };
}

function stockRadarGann(bars) {
  if (!bars || bars.length < 20) return { label: "—", kind: "mid", distPct: null };
  try {
    const pivot = (typeof pickMajorSwings === "function" ? pickMajorSwings(bars, 1)[0] : null)
      || { price: bars[bars.length - 1].close };
    const px = Number(bars[bars.length - 1].close);
    const root = Math.sqrt(Math.max(Number(pivot.price) || px, 1e-9));
    const steps = [0.125, 0.25, 0.5, 0.75, 1.0];
    const levels = [];
    steps.forEach((step) => {
      levels.push(Math.pow(root + step, 2));
      levels.push(Math.pow(Math.max(root - step, 0), 2));
    });
    let best = null;
    levels.forEach((lvl) => {
      if (!Number.isFinite(lvl) || lvl <= 0) return;
      const distPct = ((px - lvl) / lvl) * 100;
      const abs = Math.abs(distPct);
      if (!best || abs < best.abs) best = { lvl, distPct, abs };
    });
    if (!best || best.abs > 2.5) return { label: "вне уровней", kind: "mid", distPct: best ? best.distPct : null };
    if (best.distPct >= 0) return { label: "У поддержки Ганна", kind: "support", distPct: best.distPct };
    return { label: "Сопротивление Ганна", kind: "resist", distPct: best.distPct };
  } catch (e) {
    return { label: "—", kind: "mid", distPct: null };
  }
}

function stockRadarSctr(ticker) {
  const pack = (DATA.rrg && DATA.rrg.sctr && DATA.rrg.sctr.tickers) || {};
  const t = String(ticker || "").toUpperCase();
  return pack[t] || pack[t === "X5" ? "FIVE" : t] || null;
}

function stockRadarSctrSector(sectorCode) {
  const pack = (DATA.rrg && DATA.rrg.sctr && DATA.rrg.sctr.sectors) || {};
  return sectorCode ? pack[sectorCode] || null : null;
}

function sctrVerdictClass(verdict) {
  const v = String(verdict || "");
  if (v === "ЛИДЕР") return "leader";
  if (v === "СИЛЬНЫЙ") return "strong";
  if (v === "ВЫШЕ СРЕДН") return "above";
  if (v === "НЕЙТР") return "neutral";
  if (v === "НИЖЕ СРЕДН") return "below";
  if (v === "СЛАБЫЙ") return "weak";
  if (v === "АУТСАЙДЕР") return "loser";
  return "na";
}

function formatRadarSctr(row, sectorRow) {
  if (!row || row.sctr == null) {
    return `<span class="radar-sctr"><span class="sctr-verdict na">SCTR —</span></span>`;
  }
  const delta = row.delta;
  const deltaCls = delta == null ? "" : delta >= 0.5 ? "up" : delta <= -0.5 ? "down" : "";
  const deltaTxt = delta == null ? "" : ` · Δ${delta >= 0 ? "+" : ""}${fmt(delta, 1)}`;
  const trend = row.trend && row.trend !== "—" ? ` ${esc(row.trend)}` : "";
  const secBit = sectorRow && sectorRow.sctr != null
    ? ` · сек. ${fmt(sectorRow.sctr, 0)}`
    : "";
  return `<span class="radar-sctr" title="SCTR — насколько бумага технически сильнее рынка; сек. — то же для сектора vs IMOEX">
    <span class="sctr-score">${fmt(row.sctr, 1)}</span>
    <span class="sctr-verdict ${sctrVerdictClass(row.verdict)}">${esc(row.verdict || "—")}</span>
    <span class="sctr-delta ${deltaCls}">${esc(deltaTxt)}${trend}${esc(secBit)}</span>
  </span>`;
}

function stockRadarSignal(opts) {
  // Грейд D (убыток / опасный долг) — никогда не даём 🔥.
  if (opts.grade === "D") {
    return { key: "hold", label: "—" };
  }
  const nearFloor = opts.verdict === "best";
  const hiDiv = opts.divYield != null && opts.divYield >= STOCK_RADAR_DIV_MIN;
  const gannSup = opts.gannKind === "support";
  const rsxOversold = opts.rsx != null && opts.rsx < 25;
  const sctrStrong = opts.sctr != null && opts.sctr >= STOCK_RADAR_SCTR_MIN;
  const sctrRising = opts.sctrDelta != null && opts.sctrDelta >= 2;
  const setup = nearFloor || hiDiv || sctrStrong;
  const trigger = gannSup || rsxOversold || sctrRising;
  if (setup && trigger) {
    return { key: "idea", label: "🔥 Идея в лонг" };
  }
  if (sctrStrong && (nearFloor || hiDiv)) {
    return { key: "idea", label: "🔥 Идея в лонг" };
  }
  return { key: "hold", label: "—" };
}

function parseIssDividendsClient(payload) {
  if (!payload || typeof payload !== "object") return null;
  const block = payload.dividends;
  if (!block || !Array.isArray(block.columns) || !Array.isArray(block.data)) return null;
  return block.data.map((item) => {
    const row = {};
    block.columns.forEach((c, i) => { row[c] = item[i]; });
    return row;
  });
}

async function softRefreshStockDivFromIss() {
  // Soft-fail: пустой/битый ответ ISS не ломает таблицу.
  try {
    const items = (DATA.stock_div && DATA.stock_div.items) || {};
    const tickers = Object.keys(items).slice(0, 12);
    if (!tickers.length || typeof fetch !== "function") return;
    let changed = false;
    for (const ticker of tickers) {
      try {
        const url = `https://iss.moex.com/iss/securities/${encodeURIComponent(ticker)}/dividends.json?iss.meta=off`;
        const resp = await fetch(url);
        if (!resp || !resp.ok) continue;
        const payload = await resp.json();
        const rows = parseIssDividendsClient(payload);
        if (!rows) continue; // soft-fail empty/malformed
        const cutoff = Date.now() - 365 * 864e5;
        let sum = 0;
        let hit = 0;
        rows.forEach((r) => {
          const d = Date.parse(String(r.registryclosedate || r.record_date || "").slice(0, 10));
          const v = Number(r.value);
          if (!Number.isFinite(d) || d < cutoff || !Number.isFinite(v)) return;
          sum += v;
          hit += 1;
        });
        if (!hit) continue;
        const price = Number(items[ticker].price);
        if (!Number.isFinite(price) || price <= 0) continue;
        items[ticker].trailing_dps = sum;
        items[ticker].trailing_yield_pct = (sum / price) * 100;
        items[ticker].div_yield_pct = items[ticker].trailing_yield_pct;
        items[ticker].source = "iss_12m:client";
        items[ticker].iss_status = "ok";
        changed = true;
      } catch (e) {
        /* soft-fail per ticker */
      }
    }
    if (changed) renderPsTable();
  } catch (e) {
    console.error("[dashboard] softRefreshStockDivFromIss", e);
  }
}

function renderPsTable() {
  const psTab = document.getElementById("tab-ps");
  if (psTab && !psTab.classList.contains("active") && location.hash.indexOf("#ps") !== 0) return;
  const rows = DATA.ps_screener || [];
  const watch = new Set(stockRadarWatch());
  const phases = stockRadarSectorPhases();
  const note = document.getElementById("stockRadarNote");
  const divStats = (DATA.stock_div && DATA.stock_div.stats) || {};
  if (note) {
    const nWatch = watch.size;
    const nDiv = rows.filter((r) => {
      const t = normalizeOpenTicker(r.tickers || r.ticker || "");
      const d = stockRadarDivRow(t);
      return d && d.div_yield_pct != null && d.div_yield_pct >= STOCK_RADAR_DIV_MIN;
    }).length;
    const nSctr = rows.filter((r) => {
      const t = normalizeOpenTicker(r.tickers || r.ticker || "");
      const s = stockRadarSctr(t);
      return s && s.sctr != null && s.sctr >= STOCK_RADAR_SCTR_MIN;
    }).length;
    const nAB = rows.filter((r) => {
      const t = normalizeOpenTicker(r.tickers || r.ticker || "");
      const f = stockRadarFund(t);
      return f && (f.grade === "A" || f.grade === "B");
    }).length;
    const modeLbl = stockRadarMode === "watch" ? "★ Мои"
      : stockRadarMode === "div" ? "Дивидендные ≥8%"
      : stockRadarMode === "sctr" ? "SCTR ≥65"
      : stockRadarMode === "quality" ? "Надёжные A/B" : "Все";
    const g = (DATA.stock_fund && DATA.stock_fund.grades) || {};
    note.textContent = `Режим: ${modeLbl} · watch ${nWatch} · див≥8% ${nDiv} · SCTR≥65 ${nSctr} · A/B ${nAB}` +
      (g.A != null ? ` · грейды A${g.A||0}/B${g.B||0}/C${g.C||0}/D${g.D||0}` : "") +
      (divStats.soft_fail ? ` · ISS soft-fail ${divStats.soft_fail}` : "") +
      (divStats.forecast ? ` · прогноз ${divStats.forecast}` : "");
  }
  document.querySelectorAll("#stockRadarModes button").forEach((btn) => {
    btn.classList.toggle("active", btn.getAttribute("data-radar-mode") === stockRadarMode);
  });

  const head = `<tr>
    <th title="Watchlist">★</th>
    <th>Эмитент</th><th>Тикер</th>
    <th title="Trend Template 0/8–8/8 и VCP">Минервини (TT / VCP)</th>
    <th class="num">Див. %</th>
    <th>Фаза сектора</th>
    <th>SCTR</th>
    <th class="num" title="Win Rate тек. / след. месяц">Сезон.</th>
    <th class="num" title="Базис вечного фьючерса FORTS">Фьюч. базис</th>
    <th class="num">P/E</th>
    <th class="num">Долг</th>
    <th class="num">ROE %</th>
    <th>Качество</th>
    <th>Техника</th>
    <th>Ганн</th>
    <th>Сигнал</th>
    <th class="num">Вес %</th><th class="num">P/S</th><th class="num">ΔP/S</th>
    <th class="num">Vol spike</th><th class="num">RS IMOEX 20с</th><th>Окно</th>
  </tr>`;

  if (window.Minervini && Minervini.scan) Minervini.scan(DATA);
  const leadFilterBtn = document.getElementById("btnMinerviniLeaders");
  if (leadFilterBtn) leadFilterBtn.classList.toggle("active", !!minerviniLeadersOnly);
  const body = rows.map((row) => {
    const raw = row.tickers || row.ticker || "";
    const openTicker = normalizeOpenTicker(raw);
    const ticker = openTicker || String(row.ticker || "").toUpperCase();
    const div = stockRadarDivRow(ticker);
    const divYield = div && div.div_yield_pct != null ? Number(div.div_yield_pct) : null;
    const sctrRow = stockRadarSctr(ticker);
    const fund = stockRadarFund(ticker);
    const grade = fund && fund.grade ? fund.grade : null;
    if (stockRadarMode === "watch" && !watch.has(ticker)) return "";
    if (stockRadarMode === "div" && !(divYield != null && divYield >= STOCK_RADAR_DIV_MIN)) return "";
    if (stockRadarMode === "sctr" && !(sctrRow && sctrRow.sctr != null && sctrRow.sctr >= STOCK_RADAR_SCTR_MIN)) return "";
    if (stockRadarMode === "quality" && !(grade === "A" || grade === "B")) return "";
    const mv = window.Minervini && Minervini.get ? Minervini.get(ticker) : null;
    if (minerviniLeadersOnly && !(mv && mv.leader)) return "";

    const spike = row.volume_spike != null && row.volume_spike >= 1.8;
    const strong = row.rs_imoex_20 != null && row.rs_imoex_20 > 0;
    const paper = psFind(ticker);
    const verdict = psVerdict(paper);
    const sector = stockRadarSectorCode(ticker);
    const phase = sector ? phases[sector] : null;
    const phaseRu = phase ? (RRG_PHASE_RU[phase] || phase) : "—";
    const tech = stockRadarTech(ticker);
    const bars = ((DATA.candles && DATA.candles.bars) || {})[ticker] || [];
    const gann = stockRadarGann(bars);
    const sectorSctr = stockRadarSctrSector(sector);
    const signal = stockRadarSignal({
      verdict,
      divYield,
      gannKind: gann.kind,
      rsx: tech.rsx,
      sctr: sctrRow && sctrRow.sctr,
      sctrDelta: sctrRow && sctrRow.delta,
      grade,
    });

    const focused = stockRadarFocusTicker && ticker === stockRadarFocusTicker;
    const cls = [
      spike ? "spike" : "",
      strong ? "rs-strong" : "",
      signal.key === "idea" ? "radar-idea" : "",
      focused ? "radar-focus" : "",
    ].filter(Boolean).join(" ");

    const starOn = watch.has(ticker);
    const starBtn = ticker
      ? `<button type="button" class="radar-star${starOn ? " on" : ""}" data-radar-star="${esc(ticker)}" title="Watchlist">★</button>`
      : "";
    const tickerCell = ticker
      ? `<button type="button" class="ticker-link" data-open-ticker="${esc(ticker)}" title="Калькулятор вложения ${esc(ticker)}">${esc(raw)}</button>`
      : esc(raw);
    const trAttr = ticker ? ` data-open-ticker="${esc(ticker)}" title="Калькулятор вложения ${esc(ticker)}"` : "";

    let techHtml = "—";
    if (tech.ok) {
      const smaLbl = tech.vsSma == null ? "SMA200 н/д" : (tech.vsSma >= 0 ? `выше SMA200 ${fmt(tech.vsSma, 1)}%` : `ниже SMA200 ${fmt(tech.vsSma, 1)}%`);
      let rsxLbl = "RSX н/д";
      if (tech.rsx != null) {
        const tone = tech.rsx < 25 ? "rsx-low" : tech.rsx > 75 ? "rsx-high" : "";
        rsxLbl = `<span class="${tone}">RSX ${fmt(tech.rsx, 1)}</span>`;
      }
      techHtml = `<span class="radar-tech">${esc(smaLbl)} · ${rsxLbl}</span>`;
    }
    const divCls = divYield != null && divYield >= STOCK_RADAR_DIV_MIN ? "radar-div hot" : "radar-div";
    const divTitle = div ? `source=${div.source || ""} ${div.note || ""}` : "";
    const phaseCls = phase ? `radar-phase ${phase}` : "radar-phase na";
    const pe = fund && fund.pe != null ? Number(fund.pe) : null;
    const nd = fund && fund.nd_ebitda != null ? Number(fund.nd_ebitda) : null;
    const roe = fund && fund.roe_pct != null ? Number(fund.roe_pct) : null;
    const fundTitle = fund
      ? `отчёт ${fund.report_period || "—"} · ${fund.reason || ""} · ${fund.source || ""}`
      : "нет fundamentals.csv";
    const gradeHtml = grade
      ? `<span class="radar-grade ${esc(grade)}" title="${esc(fundTitle)}">${esc(grade)}</span>`
      : `<span class="radar-grade C" title="нет данных">—</span>`;

    return `<tr class="${cls}"${trAttr}>
      <td>${starBtn}</td>
      <td>${esc(row.issuer)}</td>
      <td>${tickerCell}</td>
      <td>${(window.Minervini && Minervini.cellHtml) ? Minervini.cellHtml(ticker) : "—"}</td>
      <td class="num ${divCls}" title="${esc(divTitle)}">${divYield != null ? fmt(divYield, 2) : "—"}</td>
      <td><span class="${phaseCls}" title="${esc(sector || "")}">${esc(phaseRu)}</span></td>
      <td>${formatRadarSctr(sctrRow, sectorSctr)}</td>
      <td class="num">${(window.Seasonality && typeof Seasonality.cellHtml === "function") ? Seasonality.cellHtml(ticker) : "—"}</td>
      <td class="num">${(window.FortsBasis && typeof FortsBasis.cellHtml === "function") ? FortsBasis.cellHtml(ticker) : "—"}</td>
      <td class="num radar-fund ${fundTonePe(pe)}" title="${esc(fundTitle)}">${pe != null ? fmt(pe, 1) : "—"}</td>
      <td class="num radar-fund ${fundToneDebt(nd)}" title="ND/EBITDA">${nd != null ? fmt(nd, 1) : "—"}</td>
      <td class="num radar-fund ${fundToneRoe(roe)}">${roe != null ? fmt(roe, 1) : "—"}</td>
      <td>${gradeHtml}</td>
      <td>${techHtml}</td>
      <td><span class="radar-gann ${esc(gann.kind)}">${esc(gann.label)}</span></td>
      <td><span class="radar-sig ${esc(signal.key)}">${esc(signal.label)}</span></td>
      <td class="num">${fmt(row.weight_pct, 2)}</td>
      <td class="num">${fmt(row.ps, 3)}</td>
      <td class="num ${clsPct(row.delta_ps)}">${fmt(row.delta_ps, 4)}</td>
      <td class="num">${fmt(row.volume_spike, 2)}</td>
      <td class="num ${clsPct(row.rs_imoex_20)}">${fmt(row.rs_imoex_20, 2)}</td>
      <td>${esc(row.window)}</td>
    </tr>`;
  }).filter(Boolean).join("");

  const table = document.getElementById("psTable");
  if (!table) return;
  table.innerHTML = head + (body || `<tr><td colspan="21">Нет строк радара</td></tr>`);
  if (stockRadarFocusTicker) {
    const focusRow = table.querySelector(`tr[data-open-ticker="${stockRadarFocusTicker}"]`);
    if (focusRow) {
      requestAnimationFrame(() => focusRow.scrollIntoView({ behavior: "smooth", block: "center" }));
    }
    if (window.Seasonality && typeof Seasonality.mountPsHost === "function") {
      Seasonality.mountPsHost(stockRadarFocusTicker);
    }
  }
  if (!table.dataset.radarWired) {
    table.dataset.radarWired = "1";
    table.addEventListener("click", (event) => {
      const star = event.target.closest("[data-radar-star]");
      if (star && table.contains(star)) {
        event.preventDefault();
        event.stopPropagation();
        stockRadarToggleWatch(star.getAttribute("data-radar-star"));
        renderPsTable();
        return;
      }
      const sn = event.target.closest("[data-sn-ps]");
      if (sn && table.contains(sn)) {
        event.preventDefault();
        event.stopPropagation();
        const tk = sn.getAttribute("data-sn-ps");
        if (window.Seasonality && typeof Seasonality.mountPsHost === "function") {
          Seasonality.mountPsHost(tk);
          const board = document.getElementById("snPsBoard");
          if (board) board.scrollIntoView({ behavior: "smooth", block: "nearest" });
        }
        return;
      }
      const hit = event.target.closest("[data-open-ticker]");
      if (!hit || !table.contains(hit)) return;
      const ticker = hit.getAttribute("data-open-ticker");
      if (window.FinanceCalc) FinanceCalc.showStock(ticker);
      if (typeof selectPs === "function") selectPs(ticker, false);
      const host = document.getElementById("fcStockHost");
      if (host) host.scrollIntoView({ behavior: "smooth", block: "start" });
    });
  }
  const modes = document.getElementById("stockRadarModes");
  if (modes && !modes.dataset.wired) {
    modes.dataset.wired = "1";
    modes.addEventListener("click", (event) => {
      const btn = event.target.closest("[data-radar-mode]");
      if (!btn) return;
      stockRadarMode = btn.getAttribute("data-radar-mode") || "all";
      renderPsTable();
    });
  }
  const leadBtn = document.getElementById("btnMinerviniLeaders");
  if (leadBtn && !leadBtn.dataset.wired) {
    leadBtn.dataset.wired = "1";
    leadBtn.addEventListener("click", () => {
      minerviniLeadersOnly = !minerviniLeadersOnly;
      renderPsTable();
    });
  }
}

let sectorRotationModel = "sr_moex";
let sectorRotationHorizon = ((DATA.sr_moex && DATA.sr_moex.default_horizon) || "cycle");
// legacy aliases used by older hooks
let stovallHorizon = sectorRotationHorizon === "invest" ? "cycle" : sectorRotationHorizon;
let srMoexHorizon = sectorRotationHorizon;

function sigClass(signal) {
  const s = String(signal || "");
  if (s === "BUY+") return "sig-buyplus";
  if (s === "BUY") return "sig-buy";
  if (s === "SELL+") return "sig-sellplus";
  if (s === "SELL") return "sig-sell";
  return "sig-hold";
}

function strengthBar(value, scale) {
  if (value == null || !Number.isFinite(Number(value))) return "";
  const v = Number(value);
  const max = Math.max(scale || 5, 0.01);
  const pct = Math.min(100, Math.abs(v) / max * 100);
  const cls = v < 0 ? "strength-bar neg" : "strength-bar";
  return `<span class="${cls}" style="width:${pct.toFixed(0)}%"></span>`;
}

function leaderLinksHtml(raw) {
  const parts = String(raw || "").split(/[\/,|;]+/).map((p) => p.trim()).filter(Boolean);
  if (!parts.length) return "—";
  return parts.map((p) => {
    const canon = canonLeaderTicker(p);
    return `<button type="button" class="leader-link" data-ps-ticker="${esc(canon)}" title="Открыть в Радаре акций ${esc(canon)}">${esc(p)}</button>`;
  }).join(" · ");
}

function sectorExcessMap() {
  const out = {};
  (DATA.sectors || []).forEach((row) => {
    if (row && row.code) out[row.code] = row.excess;
  });
  return out;
}

function activeRotationPack() {
  if (sectorRotationModel === "stovall") {
    return (DATA && DATA.stovall && typeof DATA.stovall === "object") ? DATA.stovall : null;
  }
  return (DATA && DATA.sr_moex && typeof DATA.sr_moex === "object") ? DATA.sr_moex : null;
}

function renderRotationVerdict(pack, horizon) {
  const host = document.getElementById("rotationVerdict");
  if (!host) return;
  if (!pack || !pack.cycle) {
    host.innerHTML = `<div class="pane"><div class="k">Вердикт</div><div class="v">Нет данных ротации</div></div>`;
    return;
  }
  const c = pack.cycle || {};
  const rows = (horizon && horizon.rows) || [];
  const excess = sectorExcessMap();
  const buyRows = rows
    .filter((r) => r && r.score != null)
    .filter((r) => (excess[r.code] == null ? true : Number(excess[r.code]) > 0) || (r.signal || "").startsWith("BUY"))
    .slice(0, 3);
  // Фокус: топ по score с положительным избытком, иначе просто топ-3 BUY/score
  let focus = rows.filter((r) => r && r.score != null && excess[r.code] != null && Number(excess[r.code]) > 0).slice(0, 3);
  if (!focus.length) focus = buyRows.length ? buyRows : rows.filter((r) => r && r.score != null).slice(0, 3);
  const weak = [...rows].filter((r) => r && r.score != null).slice(-3).reverse();
  const dir = c.delta_dir || "";
  const dirWord = dir === "СНИЖЕНИЕ" ? "снижение" : dir === "ПОВЫШЕНИЕ" ? "повышение" : (dir === "ПЛАТО" ? "плато" : String(dir || "—").toLowerCase());
  const favoredList = (c.favored_titles && c.favored_titles.length)
    ? c.favored_titles.slice(0, 4).join(", ")
    : (c.favored || []).slice(0, 4).join(", ");
  const favoredNote = c.favored_note || "";
  let phaseClause;
  if (favoredList) {
    phaseClause = `Фаза «${c.phase || "—"}»: выигрывают ${favoredList}.`;
  } else if (favoredNote) {
    phaseClause = `Фаза «${c.phase || "—"}»: ${favoredNote}.`;
  } else if (c.phase === "БОКОВИК" || dir === "ПЛАТО") {
    const ifCut = (c.if_cut_favored || []).slice(0, 3).join(", ");
    phaseClause = `Фаза «${c.phase || "Боковик"}»: ставка почти не меняется — макро-бонуса нет`
      + (ifCut ? `; при снижении обычно: ${ifCut}` : "")
      + ". Ориентир — топ Score слева.";
  } else {
    phaseClause = `Фаза «${c.phase || "—"}»: макро-бонуса нет.`;
  }
  const rateLine = `RUSFAR ${fmt(c.rate, 2)}% · ${dirWord}` +
    (c.delta_60 != null ? ` (Δ60 ${fmt(c.delta_60, 2)} п.п.)` : "") +
    `. ${phaseClause}`;
  const reco = c.recommendation
    || ((c.phase === "БОКОВИК" || dir === "ПЛАТО")
      ? "Нет фазовых лидеров — смотрите «Фокус на покупку» и таблицу Score."
      : "");
  const focusHtml = focus.length
    ? focus.map((r) => `${esc(r.title)} <span class="meta">${esc(r.alias || r.code)}</span>`).join("<br>")
    : "—";
  const focusTickers = focus.map((r) => leaderLinksHtml(r.top_stocks || "")).join("<br>");
  const weakHtml = weak.length
    ? weak.map((r) => `${esc(r.title)} <span class="meta">${esc(r.signal || "")}</span>`).join("<br>")
    : "—";
  host.innerHTML = `
    <div class="pane focus">
      <div class="k">🟢 Фокус на покупку</div>
      <div class="v">${focusHtml}</div>
      <div class="tickers">${focusTickers || ""}</div>
    </div>
    <div class="pane avoid">
      <div class="k">🔴 Слабые / Избегать</div>
      <div class="v">${weakHtml}</div>
    </div>
    <div class="pane rate">
      <div class="k">RUSFAR · ставка</div>
      <div class="v">${esc(rateLine)}</div>
      <div class="meta-line">${esc(reco)}</div>
    </div>`;
  if (!host.dataset.leaderWired) {
    host.dataset.leaderWired = "1";
    host.addEventListener("click", (event) => {
      const hit = event.target.closest("[data-ps-ticker]");
      if (!hit || !host.contains(hit)) return;
      event.preventDefault();
      openPsRadarTicker(hit.getAttribute("data-ps-ticker"));
    });
  }
}

function renderSectorRotation() {
  const pack = activeRotationPack();
  const cycleEl = document.getElementById("sectorRotationCycle");
  const tableEl = document.getElementById("sectorRotationTable");
  const noteEl = document.getElementById("sectorRotationNote");
  if (!cycleEl || !tableEl) return;

  document.querySelectorAll("#sectorRotationModes button").forEach((btn) => {
    btn.classList.toggle("active", btn.getAttribute("data-rot-model") === sectorRotationModel);
  });
  document.querySelectorAll("#sectorRotationHorizon button").forEach((btn) => {
    const srOnly = btn.getAttribute("data-sr-only") === "1";
    btn.hidden = srOnly && sectorRotationModel !== "sr_moex";
    btn.classList.toggle("active", btn.getAttribute("data-horizon") === sectorRotationHorizon);
  });
  if (sectorRotationModel === "stovall" && sectorRotationHorizon === "invest") {
    sectorRotationHorizon = "cycle";
  }

  if (!pack || !pack.cycle) {
    cycleEl.innerHTML = `<p class="hint">Нет данных ротации секторов.</p>`;
    tableEl.innerHTML = "";
    renderRotationVerdict(null, null);
    if (noteEl) noteEl.textContent = "";
    return;
  }

  const c = pack.cycle || {};
  const horizons = (pack.horizons && typeof pack.horizons === "object") ? pack.horizons : {};
  const horizon = horizons[sectorRotationHorizon] || horizons.cycle || { rows: [], label: "" };
  const favoredList = (c.favored_titles && c.favored_titles.length)
    ? c.favored_titles.join(", ")
    : (c.favored || []).join(", ");
  const favoredCell = favoredList
    || c.favored_note
    || ((c.phase === "БОКОВИК" || c.delta_dir === "ПЛАТО")
      ? ("нет — плато" + ((c.if_cut_favored || []).length
        ? `; при снижении: ${(c.if_cut_favored || []).slice(0, 3).join(", ")}`
        : ""))
      : "нет");
  const posPct = c.cycle_pos == null ? "нет" : (100 * c.cycle_pos).toFixed(0) + "%";
  const dirCls = c.delta_dir === "СНИЖЕНИЕ" ? "up" : (c.delta_dir === "ПОВЫШЕНИЕ" ? "down" : "flat");
  cycleEl.innerHTML = `
    <div class="cell phase"><span class="k">Фаза цикла</span><span class="v">${esc(c.phase || "нет")}</span></div>
    <div class="cell"><span class="k">RUSFAR</span><span class="v mono">${fmt(c.rate, 2)}% · ${esc(c.asof || "")}</span></div>
    <div class="cell"><span class="k">cycle_pos</span><span class="v mono">${esc(posPct)}</span></div>
    <div class="cell"><span class="k">Δ 60 сессий</span><span class="v mono ${dirCls}">${fmt(c.delta_60, 2)} п.п. · ${esc(c.delta_dir || "")}</span></div>
    <div class="cell"><span class="k">Макро-бонус фазы</span><span class="v">${esc(favoredCell)}</span></div>`;

  renderRotationVerdict(pack, horizon);

  const excess = sectorExcessMap();
  const head = `<tr>
    <th>#</th><th>Сектор</th><th>Тикер</th>
    <th class="num">Score</th><th>Сигнал</th><th>Лидеры</th>
    <th class="num">RS %</th><th class="num">Избыток к IMOEX</th>
  </tr>`;
  const body = (horizon.rows || []).map((row) => {
    const boost = row.macro_boost ? "macro-boost" : "";
    const stale = row.stale ? "stale-row" : "";
    const scoreCls = row.score == null ? "flat" : (row.score >= 0 ? "up" : "down");
    const tip = [
      `Z(RS) ${row.z_rs == null ? "—" : Number(row.z_rs).toFixed(2)}`,
      `Z(Mom) ${row.z_momentum == null ? "—" : Number(row.z_momentum).toFixed(2)}`,
      `Z(Acc) ${row.z_acceleration == null ? "—" : Number(row.z_acceleration).toFixed(2)}`,
      row.boost_note || "",
    ].filter(Boolean).join(" · ");
    const ex = excess[row.code];
    const signal = row.signal || "HOLD";
    return `<tr class="${boost} ${stale}" data-sn-sector="${esc(row.code)}" title="Клик — сезонность сектора">
      <td>${esc(row.rank)}</td>
      <td>${esc(row.title)}</td>
      <td>${esc(row.alias || row.code)}</td>
      <td class="num ${scoreCls}" title="${esc(tip)}"><strong>${fmt(row.score, 2)}</strong></td>
      <td class="${sigClass(signal)}">${esc(signal)}</td>
      <td>${leaderLinksHtml(row.top_stocks || "")}</td>
      <td class="num ${clsPct(row.rs)}">${fmt(row.rs, 2)}</td>
      <td class="num ${clsPct(ex)}"><span class="strength-cell">${fmt(ex, 2)}${strengthBar(ex, 2)}</span></td>
    </tr>`;
  }).join("");
  tableEl.innerHTML = head + (body || `<tr><td colspan="8">Нет строк рейтинга</td></tr>`);

  if (!tableEl.dataset.leaderWired) {
    tableEl.dataset.leaderWired = "1";
    tableEl.addEventListener("click", (event) => {
      const hit = event.target.closest("[data-ps-ticker]");
      if (hit && tableEl.contains(hit)) {
        event.preventDefault();
        openPsRadarTicker(hit.getAttribute("data-ps-ticker"));
        return;
      }
      const row = event.target.closest("[data-sn-sector]");
      if (row && tableEl.contains(row)) {
        const code = row.getAttribute("data-sn-sector");
        if (window.Seasonality && typeof Seasonality.selectSector === "function") {
          Seasonality.selectSector(code);
        }
      }
    });
  }

  if (noteEl) {
    const modelName = sectorRotationModel === "stovall" ? (pack.model || "Стовалл") : (pack.model || "SR MOEX v1.0");
    noteEl.textContent = `${modelName} · горизонт ${horizon.label || sectorRotationHorizon}. Наведите на Score — Z(RS)/Z(Mom)/Z(Acc). ${pack.note || ""}`;
  }

  // keep legacy vars in sync
  stovallHorizon = sectorRotationHorizon === "invest" ? "cycle" : sectorRotationHorizon;
  srMoexHorizon = sectorRotationHorizon;
}

function renderStovall() { renderSectorRotation(); }
function renderSrMoex() { renderSectorRotation(); }

const sectorRotationModesEl = document.getElementById("sectorRotationModes");
if (sectorRotationModesEl) sectorRotationModesEl.addEventListener("click", (event) => {
  const btn = event.target.closest("button[data-rot-model]");
  if (!btn) return;
  sectorRotationModel = btn.getAttribute("data-rot-model") || "sr_moex";
  if (sectorRotationModel === "stovall" && sectorRotationHorizon === "invest") sectorRotationHorizon = "cycle";
  safeRun("renderSectorRotation:model", renderSectorRotation);
});

const sectorRotationHorizonEl = document.getElementById("sectorRotationHorizon");
if (sectorRotationHorizonEl) sectorRotationHorizonEl.addEventListener("click", (event) => {
  const btn = event.target.closest("button[data-horizon]");
  if (!btn || btn.hidden) return;
  sectorRotationHorizon = btn.getAttribute("data-horizon") || "cycle";
  safeRun("renderSectorRotation:horizon", renderSectorRotation);
});

function renderFractions() {
  renderSectorRotation();
  const rows = DATA.fractions || [];
  const head = `<tr><th>Дробь</th><th>5 сессий</th><th>20 сессий</th><th class="num">5с %</th><th class="num">20с %</th></tr>`;
  const body = rows.map((row) => (
    `<tr><td>${esc(row.label)}</td><td><span class="frac ${clsPct(row.ret5)}">${esc(row.dir5)}</span></td><td><span class="frac ${clsPct(row.ret20)}">${esc(row.dir20)}</span></td><td class="num ${clsPct(row.ret5)}"><span class="strength-cell">${fmt(row.ret5, 2)}${strengthBar(row.ret5, 4)}</span></td><td class="num ${clsPct(row.ret20)}"><span class="strength-cell">${fmt(row.ret20, 2)}${strengthBar(row.ret20, 6)}</span></td></tr>`
  )).join("");
  const fracTable = document.getElementById("fracTable");
  if (fracTable) fracTable.innerHTML = head + body;
  const sectors = DATA.sectors || [];
  const shead = `<tr><th>#</th><th>Отрасль</th><th>Индекс</th><th class="num">Close</th><th class="num">День %</th><th class="num">Избыток к IMOEX</th></tr>`;
  const sbody = sectors.map((row, i) => (
    `<tr><td>${i + 1}</td><td>${esc(row.title)}</td><td>${esc(row.code)}</td><td class="num">${fmt(row.close, 2)}</td><td class="num ${clsPct(row.day_pct)}">${fmtPct(row.day_pct)}</td><td class="num ${clsPct(row.excess)}"><span class="strength-cell">${fmt(row.excess, 2)}${strengthBar(row.excess, 2)}</span></td></tr>`
  )).join("");
  const sectorTable = document.getElementById("sectorTable");
  if (sectorTable) sectorTable.innerHTML = shead + sbody;
}

let almanacCompareMode = "since_issue";

function almanacIssuePack() {
  return (DATA && DATA.almanac_issue && typeof DATA.almanac_issue === "object") ? DATA.almanac_issue : null;
}

function paintNsiBadges() {
  const pack = almanacIssuePack();
  const nsi = (pack && pack.nsi) || {};
  const label = nsi.label || (nsi.nsi == null ? "NSI н/д" : `NSI ${nsi.month || ""} · ${Number(nsi.nsi) >= 0 ? "+" : ""}${fmt(nsi.nsi, 0)}`);
  const tip = nsi.tooltip || (pack && pack.nsi_tooltip) || "";
  const tone = nsi.nsi == null ? "" : (Number(nsi.nsi) >= 0 ? "up" : "down");
  const apply = (node, valNode) => {
    if (!node) return;
    node.title = tip;
    node.dataset.tone = tone;
    if (valNode) valNode.textContent = label;
    else node.textContent = label;
  };
  apply(document.getElementById("badgeNsiCandles"), document.getElementById("badgeNsiCandlesVal"));
  apply(document.getElementById("badgeNsiEvents"), null);
  apply(document.getElementById("almanacNsiBadge"), null);
  const mhV = document.getElementById("mhBriefNsi");
  const mhS = document.getElementById("mhBriefNsiSub");
  if (mhV) mhV.textContent = nsi.nsi == null ? "н/д" : `${Number(nsi.nsi) >= 0 ? "+" : ""}${fmt(nsi.nsi, 0)}`;
  if (mhS) {
    const scale = "Сумма оценок новостей за месяц (−2…+2)";
    if (nsi.nsi == null) mhS.textContent = scale;
    else if (Number(nsi.nsi) < 0) mhS.textContent = `${scale} · Негативный фон (покупки акций по плану при NSI ≥ 0)`;
    else mhS.textContent = `${scale} · Фон не негативный (покупки акций по плану при NSI ≥ 0)`;
  }
  const mhCard = document.getElementById("mhBriefNsiCard");
  if (mhCard) {
    mhCard.title = tip || "Шкала балла события: −2 сильный шок, −1 негатив, 0 нейтрально, +1 позитив, +2 сильный позитив.";
    mhCard.dataset.tone = tone;
  }
}

function renderAlmanacPlan() {
  const host = document.getElementById("almanacPlanBoard");
  if (!host) return;
  const plan = (almanacIssuePack() || {}).plan || {};
  const c = plan.conditions || {};
  const c1 = c.c1_monetary || {};
  const c2 = c.c2_rai || {};
  const c3 = c.c3_nsi || {};
  const stage = plan.stage || {};
  const stop = plan.stop_cap || {};
  const rai = c2.rai;
  const raiCls = rai == null ? "" : (rai < 1 ? "rai-down" : "rai-up");
  const streak = c2.months_above_1 != null ? c2.months_above_1 : (stop.streak || 0);
  const stopWarn = !!c2.stop_warn || (!!stop.active && stop.reason === "rai_gt1_over_2m");
  host.innerHTML = `
    <div class="plan-card ${c1.ok ? "ok" : "bad"}">
      <div class="k">Условие 1 · ${esc(c1.label || "Монетарный разворот")}</div>
      <div class="v">КС ${fmt(c1.key_rate, 2)}% ${c1.ok ? "≤ 13.5% ✓" : "> 13.5% / рост ✗"}</div>
      <div class="s">КБД 10Y ${fmt(c1.ofz10_ytm, 2)}% · ${esc(c1.ofz10_as_of || c1.key_rate_as_of || "")}</div>
    </div>
    <div class="plan-card ${c2.ok ? "ok" : (stopWarn ? "warn" : "bad")}">
      <div class="k">Условие 2 · ${esc(c2.label || "RAI")}</div>
      <div class="v"><span class="${raiCls}">RAI ${rai == null ? "—" : fmt(rai, 3)}</span> ${c2.ok ? "< 1.0 ✓" : "≥ 1.0"}</div>
      <div class="s">окно ${esc(c2.window || 126)}д · месяцев RAI&gt;1 подряд: <strong>${esc(streak)}</strong>${stopWarn ? " · СТОП-КРАН" : ""}</div>
    </div>
    <div class="plan-card ${c3.ok ? "ok" : "bad"}">
      <div class="k">Условие 3 · ${esc(c3.label || "NSI")}</div>
      <div class="v">NSI ${c3.nsi == null ? "—" : (Number(c3.nsi) >= 0 ? "+" : "") + fmt(c3.nsi, 0)} ${c3.ok ? "≥ 0 ✓" : "< 0 ✗"}</div>
      <div class="s">${esc(c3.month || "")}</div>
    </div>
    <div class="plan-card plan-verdict ${stop.active ? "warn" : (plan.soft_all_ok ? "ok" : "")}">
      <div class="k">Вердикт месяца · табло 90/10 → 30/70</div>
      <div class="v">${esc(stage.title || ("Ступень " + (plan.step == null ? "—" : plan.step)))}</div>
      <div class="s">${esc(stage.rule || "")}<br>Распределение: ОФЗ ${esc(stage.ofz_pct != null ? stage.ofz_pct : "—")}% / Акции ${esc(stage.equity_pct != null ? stage.equity_pct : "—")}% · фокус: ${esc((stage.focus || []).join(", ") || "—")}</div>
    </div>`;
}

function renderAlmanacCompareTable() {
  const pack = almanacIssuePack();
  const compare = (pack && pack.compare) || {};
  const modes = compare.modes || {};
  const mode = modes[almanacCompareMode] ? almanacCompareMode : (compare.default_mode || "since_issue");
  almanacCompareMode = mode;
  document.querySelectorAll("#almanacCompareModes button").forEach((btn) => {
    btn.classList.toggle("active", btn.getAttribute("data-almanac-mode") === mode);
  });
  const rows = (modes[mode] && modes[mode].rows)
    || (DATA.almanac_compare && DATA.almanac_compare.rows)
    || (DATA.almanac_diff && DATA.almanac_diff.rows)
    || [];
  const hint = document.getElementById("diffHint");
  if (hint) {
    const label = (modes[mode] && modes[mode].label) || `lookback ${(DATA.almanac_compare || {}).lookback_sessions || 20}`;
    hint.textContent = `Выпуск №1: ${compare.issue1_date || "2026-11-20"} · окно: ${label} · срез ${(compare.asof || (DATA.almanac_compare || {}).asof || "—")}`;
  }
  const head = `<tr><th>Показатель / Актив</th><th>БЫЛО</th><th>СТАЛО</th><th>Изменение (Δ и %)</th><th>Сигнал</th></tr>`;
  const body = rows.map((row) => {
    const ticker = row.ticker || "";
    const metric = ticker
      ? `<button type="button" class="almanac-ticker-link" data-open-ticker="${esc(ticker)}" title="Открыть свечи ${esc(ticker)}">${esc(row.metric)}</button>`
      : esc(row.metric);
    const was = `${esc(row.was || row.was_value || "—")}${row.was_date ? ` · <span class="meta">${esc(row.was_date)}</span>` : ""}`;
    const now = `${esc(row.now || row.became || "—")}${row.now_date ? ` · <span class="meta">${esc(row.now_date)}</span>` : ""}`;
    const pct = row.delta_pct == null ? "" : ` (${fmt(row.delta_pct, 2)}%)`;
    const chg = `${esc(row.delta || "—")}${pct}`;
    const cls = row.delta_pct == null ? "flat" : (row.delta_pct >= 0 ? "up" : "down");
    return `<tr><td>${metric}</td><td>${was}</td><td>${now}</td><td class="${cls}">${chg}</td><td>${esc(row.signal || "")}</td></tr>`;
  }).join("");
  const table = document.getElementById("diffTable");
  if (table) {
    table.innerHTML = head + (body || `<tr><td colspan="5">Нет строк сравнения</td></tr>`);
    if (!table.dataset.almanacWired) {
      table.dataset.almanacWired = "1";
      table.addEventListener("click", (event) => {
        const hit = event.target.closest("[data-open-ticker]");
        if (!hit || !table.contains(hit)) return;
        event.preventDefault();
        if (typeof openCandlesTicker === "function") openCandlesTicker(hit.getAttribute("data-open-ticker"), "equities");
      });
    }
  }
}

function renderAlmanacTablesABC() {
  const pack = almanacIssuePack() || {};
  const a = pack.table_a || [];
  const aHead = `<tr><th>Месяц</th><th class="num">NSI</th><th class="num">Накопл. NSI</th><th class="num">IMOEX</th><th class="num">IMOEX %</th><th class="num">Норма сезона %</th><th class="num">Δ к норме</th></tr>`;
  const aBody = a.map((row) => {
    const cls = row.imoex_ret_pct == null ? "flat" : (row.imoex_ret_pct >= 0 ? "up" : "down");
    return `<tr>
      <td>${esc(row.month)}</td>
      <td class="num">${row.nsi == null ? "—" : (Number(row.nsi) >= 0 ? "+" : "") + fmt(row.nsi, 0)}</td>
      <td class="num">${fmt(row.nsi_cum, 0)}</td>
      <td class="num">${fmt(row.imoex_close, 2)}</td>
      <td class="num ${cls}">${fmt(row.imoex_ret_pct, 2)}</td>
      <td class="num">${fmt(row.season_norm_pct, 2)}</td>
      <td class="num">${fmt(row.vs_season, 2)}</td>
    </tr>`;
  }).join("");
  const aEl = document.getElementById("almanacTableA");
  if (aEl) aEl.innerHTML = aHead + (aBody || `<tr><td colspan="7">Нет месяцев NSI</td></tr>`);

  const b = pack.table_b || [];
  const bHead = `<tr><th>Пик</th><th>Дно</th><th>Восст.</th><th class="num">Глубина %</th><th class="num">Отскок %</th><th class="num">Дни ↓</th><th class="num">Дни ↑</th><th class="num">asym</th><th>Статус</th></tr>`;
  const bBody = b.map((row) => `<tr>
    <td>${esc(row.peak_date || "")}</td>
    <td>${esc(row.trough_date || "")}</td>
    <td>${esc(row.recovered_date || "—")}</td>
    <td class="num down">${fmt(row.depth_pct, 2)}</td>
    <td class="num up">${fmt(row.rebound_pct, 2)}</td>
    <td class="num">${esc(row.fall_days == null ? "—" : row.fall_days)}</td>
    <td class="num">${esc(row.rec_days == null ? "—" : row.rec_days)}</td>
    <td class="num">${fmt(row.asym, 3)}</td>
    <td>${esc(row.status || "")}</td>
  </tr>`).join("");
  const bEl = document.getElementById("almanacTableB");
  if (bEl) bEl.innerHTML = bHead + (bBody || `<tr><td colspan="9">Нет эпизодов ≥5% с ноября 2026</td></tr>`);

  const bonds = ((pack.table_c || {}).bonds) || [];
  const divs = ((pack.table_c || {}).dividends) || [];
  const cbHead = `<tr><th>#</th><th>Выпуск</th><th>Тип</th><th class="num">YTM %</th><th class="num">G-spread</th><th class="num">Dur</th></tr>`;
  const cbBody = bonds.map((row, i) => `<tr>
    <td>${i + 1}</td>
    <td>${esc(row.shortname || row.secid || "")}</td>
    <td>${esc(row.bucket || "")}</td>
    <td class="num">${fmt(row.ytm, 2)}</td>
    <td class="num">${row.g_spread_bp == null ? "—" : fmt(row.g_spread_bp, 0)}</td>
    <td class="num">${fmt(row.duration_years, 2)}</td>
  </tr>`).join("");
  const cbEl = document.getElementById("almanacTableCBonds");
  if (cbEl) cbEl.innerHTML = cbHead + (cbBody || `<tr><td colspan="6">Нет облигаций</td></tr>`);

  const cdHead = `<tr><th>#</th><th>Тикер</th><th class="num">Див. %</th><th class="num">DPS</th><th>Источник</th></tr>`;
  const cdBody = divs.map((row, i) => `<tr>
    <td>${i + 1}</td>
    <td><button type="button" class="almanac-ticker-link" data-open-ticker="${esc(row.ticker)}">${esc(row.ticker)}</button></td>
    <td class="num">${fmt(row.div_yield_pct, 1)}</td>
    <td class="num">${fmt(row.forecast_dps_rub, 1)}</td>
    <td>${esc(row.source || "")}</td>
  </tr>`).join("");
  const cdEl = document.getElementById("almanacTableCDivs");
  if (cdEl) {
    cdEl.innerHTML = cdHead + (cdBody || `<tr><td colspan="5">Нет дивидендных идей</td></tr>`);
    if (!cdEl.dataset.almanacWired) {
      cdEl.dataset.almanacWired = "1";
      cdEl.addEventListener("click", (event) => {
        const hit = event.target.closest("[data-open-ticker]");
        if (!hit || !cdEl.contains(hit)) return;
        event.preventDefault();
        if (typeof openCandlesTicker === "function") openCandlesTicker(hit.getAttribute("data-open-ticker"), "equities");
      });
    }
  }
}

function almanacBpiRows() {
  const bp = (DATA && DATA.bullishPercent) || {};
  const rows = [];
  if (bp.market && bp.market.id) rows.push(bp.market);
  (bp.tiers || []).forEach((r) => rows.push(r));
  (bp.sectors || []).forEach((r) => rows.push(r));
  return { asOf: bp.as_of || "", verdict: bp.verdict || {}, rows };
}

function renderAlmanacBpiTable() {
  const host = document.getElementById("almanacBpiTable");
  if (!host) return;
  const pack = almanacBpiRows();
  const hint = document.getElementById("almanacBpiHint");
  if (hint) {
    const v = pack.verdict || {};
    hint.textContent = v.title
      ? `Срез ${pack.asOf || "—"} · ${v.title}. Клик по строке — вкладка 12, фокус BPI.`
      : "P&F Buy% · MOEX / эшелоны / 9 секторов. Клик по строке — вкладка 12, фокус BPI.";
  }
  const head = `<tr><th>Группа</th><th class="num">BPI %</th><th class="num">Buy/N</th><th>Режим P&amp;F</th></tr>`;
  if (!pack.rows.length) {
    host.innerHTML = head + `<tr><td colspan="4">Нет данных BPI. Пересоберите дашборд.</td></tr>`;
    return;
  }
  const body = pack.rows.map((r) => {
    const id = r.id || "";
    const bpi = r.bpi == null ? "—" : Number(r.bpi).toFixed(1);
    const buyN = `${r.n_buy != null ? r.n_buy : "—"}/${r.n_used != null ? r.n_used : "—"}`;
    return `<tr class="almanac-bpi-row" data-bp-focus="${esc(id)}" tabindex="0" title="Фокус BPI · ${esc(id)}">
      <td><strong>${esc(id)}</strong> · ${esc(r.title || "")}</td>
      <td class="num">${esc(bpi)}</td>
      <td class="num">${esc(buyN)}</td>
      <td>${esc(r.regime_title || "—")}</td>
    </tr>`;
  }).join("");
  host.innerHTML = head + body;
  if (!host._bpiWired) {
    host._bpiWired = true;
    const open = (ev) => {
      const row = ev.target && ev.target.closest ? ev.target.closest("[data-bp-focus]") : null;
      if (!row || !host.contains(row)) return;
      const id = row.getAttribute("data-bp-focus");
      if (typeof openIndicesBpi === "function") openIndicesBpi(id);
      else if (window.MacroHome && typeof window.MacroHome.openIndicesBpi === "function") {
        window.MacroHome.openIndicesBpi(id);
      }
    };
    host.addEventListener("click", open);
    host.addEventListener("keydown", (ev) => {
      if (ev.key !== "Enter" && ev.key !== " ") return;
      open(ev);
      ev.preventDefault();
    });
  }
}

function exportAlmanacMarkdown() {
  const pack = almanacIssuePack() || {};
  const nsi = pack.nsi || {};
  const plan = pack.plan || {};
  const stage = plan.stage || {};
  const c = plan.conditions || {};
  const month = (nsi.month || new Date().toISOString().slice(0, 7));
  const lines = [];
  const legal = (window.SiteMeta && SiteMeta.legalExport()) || (DATA && DATA.disclaimer) || "Информация, графики и расчёты носят исключительно справочно-образовательный характер и не являются индивидуальной инвестиционной рекомендацией (ИИР) в смысле ст. 6.1-1 Федерального закона от 22.04.1996 № 39-ФЗ «О рынке ценных бумаг». Все инвестиционные решения принимаются пользователем самостоятельно на свой риск.";
  lines.push(`# ${(window.SITE_META && SITE_META.name) || "Альманах"} · выпуск ${month}`);
  lines.push("");
  String(legal).split(/\n+/).filter(Boolean).forEach((para) => lines.push(`> ${para}`));
  lines.push("");
  lines.push(`Дата среза: ${pack.compare && pack.compare.asof ? pack.compare.asof : (DATA.built_at_label || "")}`);
  lines.push(`Выпуск №1 зафиксирован: ${pack.issue1_date || "2026-11-20"}`);
  lines.push("");
  if (window.CompositeIndex && typeof CompositeIndex.markdownBlock === "function") {
    const ci = CompositeIndex.markdownBlock();
    if (ci) lines.push(ci);
  } else {
    lines.push("## Авторский Композитный Индекс РФ (0–100)");
    lines.push("");
    lines.push("Нет модуля композитного индекса.");
    lines.push("");
  }
  if (window.DalioMatrix && typeof DalioMatrix.markdownBlock === "function") {
    const dm = DalioMatrix.markdownBlock();
    if (dm) lines.push(dm);
  } else {
    lines.push("## Матрица 4 макро-режимов (по методике Рэя Далио и С. Дракенмиллера)");
    lines.push("");
    lines.push("Нет модуля матрицы Далио.");
    lines.push("");
  }
  lines.push("## Новостной барометр NSI");
  lines.push("");
  lines.push(`- NSI месяца (${nsi.month || month}): **${nsi.nsi == null ? "н/д" : nsi.nsi}** (${nsi.n_events || 0} событий)`);
  lines.push(`- Методика: ${pack.nsi_tooltip || ""}`);
  lines.push("");
  lines.push("## Табло торгового плана 2026–2032");
  lines.push("");
  lines.push(`- Вердикт: **${stage.title || plan.step || "—"}**`);
  lines.push(`- Правило: ${stage.rule || ""}`);
  lines.push(`- Распределение взносов/купонов: ОФЗ ${stage.ofz_pct != null ? stage.ofz_pct : "—"}% / Акции ${stage.equity_pct != null ? stage.equity_pct : "—"}%`);
  lines.push(`- Фокус: ${(stage.focus || []).join(", ") || "—"}`);
  const c1 = c.c1_monetary || {};
  const c2 = c.c2_rai || {};
  const c3 = c.c3_nsi || {};
  lines.push(`- Условие 1 (КС ≤ 13.5%): ${c1.ok ? "да" : "нет"} · КС ${c1.key_rate != null ? c1.key_rate : "—"}% · КБД10Y ${c1.ofz10_ytm != null ? c1.ofz10_ytm : "—"}%`);
  lines.push(`- Условие 2 (RAI < 1): ${c2.ok ? "да" : "нет"} · RAI ${c2.rai != null ? c2.rai : "—"} · месяцев RAI>1: ${c2.months_above_1 != null ? c2.months_above_1 : "—"}`);
  lines.push(`- Условие 3 (NSI ≥ 0): ${c3.ok ? "да" : "нет"}`);
  lines.push("");
  lines.push("## Было / Стало (с прошлого выпуска)");
  lines.push("");
  lines.push("| Показатель | Было | Стало | Δ% | Сигнал |");
  lines.push("|---|---|---|---|---|");
  const rows = ((((pack.compare || {}).modes || {}).since_issue || {}).rows) || [];
  rows.forEach((row) => {
    const pct = row.delta_pct == null ? "" : Number(row.delta_pct).toFixed(2);
    lines.push(`| ${row.metric || ""} | ${row.was || ""} ${row.was_date || ""} | ${row.now || ""} ${row.now_date || ""} | ${pct} | ${row.signal || ""} |`);
  });
  lines.push("");
  lines.push("## Таблица А · Помесячный NSI и IMOEX");
  lines.push("");
  lines.push("| Месяц | NSI | Накопл. | IMOEX | IMOEX % | Норма % | Δ к норме |");
  lines.push("|---|---:|---:|---:|---:|---:|---:|");
  (pack.table_a || []).forEach((row) => {
    lines.push(`| ${row.month} | ${row.nsi} | ${row.nsi_cum} | ${row.imoex_close != null ? Number(row.imoex_close).toFixed(2) : ""} | ${row.imoex_ret_pct != null ? Number(row.imoex_ret_pct).toFixed(2) : ""} | ${row.season_norm_pct != null ? Number(row.season_norm_pct).toFixed(2) : ""} | ${row.vs_season != null ? Number(row.vs_season).toFixed(2) : ""} |`);
  });
  lines.push("");
  lines.push("## Таблица Б · Зигзаг-эпизоды RAI ≥ 5%");
  lines.push("");
  lines.push("| Пик | Дно | Восст. | Глубина % | Отскок % | Дни↓ | Дни↑ | asym | Статус |");
  lines.push("|---|---|---|---:|---:|---:|---:|---:|---|");
  (pack.table_b || []).forEach((row) => {
    lines.push(`| ${row.peak_date || ""} | ${row.trough_date || ""} | ${row.recovered_date || ""} | ${row.depth_pct != null ? Number(row.depth_pct).toFixed(2) : ""} | ${row.rebound_pct != null ? Number(row.rebound_pct).toFixed(2) : ""} | ${row.fall_days != null ? row.fall_days : ""} | ${row.rec_days != null ? row.rec_days : ""} | ${row.asym != null ? Number(row.asym).toFixed(3) : ""} | ${row.status || ""} |`);
  });
  lines.push("");
  lines.push("## Таблица В · Облигации и дивиденды");
  lines.push("");
  lines.push("### Топ облигаций");
  lines.push("");
  lines.push("| Выпуск | YTM % | G-spread | Dur |");
  lines.push("|---|---:|---:|---:|");
  (((pack.table_c || {}).bonds) || []).forEach((row) => {
    lines.push(`| ${row.shortname || row.secid || ""} | ${row.ytm != null ? Number(row.ytm).toFixed(2) : ""} | ${row.g_spread_bp != null ? row.g_spread_bp : ""} | ${row.duration_years != null ? Number(row.duration_years).toFixed(2) : ""} |`);
  });
  lines.push("");
  lines.push("### Топ дивидендных акций");
  lines.push("");
  lines.push("| Тикер | Див. % | DPS |");
  lines.push("|---|---:|---:|");
  (((pack.table_c || {}).dividends) || []).forEach((row) => {
    lines.push(`| ${row.ticker || ""} | ${row.div_yield_pct != null ? Number(row.div_yield_pct).toFixed(1) : ""} | ${row.forecast_dps_rub != null ? row.forecast_dps_rub : ""} |`);
  });
  lines.push("");
  const bpiPack = almanacBpiRows();
  lines.push("## Ширина рынка · Бычий процент (BPI)");
  lines.push("");
  if (bpiPack.verdict && bpiPack.verdict.title) {
    lines.push(`**Вывод:** ${bpiPack.verdict.title}`);
    if (bpiPack.verdict.text) lines.push("");
    if (bpiPack.verdict.text) lines.push(bpiPack.verdict.text);
    if (bpiPack.verdict.now_do) {
      lines.push("");
      lines.push(`Сейчас: ${bpiPack.verdict.now_do}`);
    }
    lines.push("");
  }
  lines.push(`Срез: ${bpiPack.asOf || "—"}`);
  lines.push("");
  lines.push("| Группа | BPI % | Buy/N | Режим P&F |");
  lines.push("|---|---:|---:|---|");
  (bpiPack.rows || []).forEach((row) => {
    const bpi = row.bpi == null ? "" : Number(row.bpi).toFixed(1);
    const buyN = `${row.n_buy != null ? row.n_buy : "—"}/${row.n_used != null ? row.n_used : "—"}`;
    const label = `${row.id || ""}${row.title ? " · " + row.title : ""}`;
    lines.push(`| ${label} | ${bpi} | ${buyN} | ${row.regime_title || ""} |`);
  });
  lines.push("");
  if (window.Seasonality && typeof Seasonality.markdownSection === "function") {
    lines.push(...Seasonality.markdownSection());
  } else {
    lines.push("## Сезонные фавориты на следующий месяц");
    lines.push("");
    lines.push("Нет модуля сезонности.");
    lines.push("");
  }
  if (window.YardeniMacro && typeof YardeniMacro.markdownBlock === "function") {
    const yd = YardeniMacro.markdownBlock();
    if (yd) lines.push(yd);
  } else {
    lines.push("## Наш макро-барометр рынка РФ");
    lines.push("");
    lines.push("Нет модуля нашего макро-барометра РФ.");
    lines.push("");
  }
  if (window.MacroPulse && typeof MacroPulse.markdownBlock === "function") {
    const mp = MacroPulse.markdownBlock();
    if (mp) lines.push(mp);
  } else {
    lines.push("## Макро-пульс РФ: Ставки, Бюджет, Кредит и Валюта");
    lines.push("");
    lines.push("Нет модуля Макро-пульса.");
    lines.push("");
  }
  lines.push("## Главные новости месяца");
  lines.push("");
  (pack.month_news || []).forEach((ev) => {
    lines.push(`- **${ev.date || ""}** [${ev.nsi_score >= 0 ? "+" : ""}${ev.nsi_score}] ${ev.short_label || ev.ticker || ""} — ${ev.thesis || ""}`);
  });
  lines.push("");
  String((window.SiteMeta && SiteMeta.legalExport()) || (DATA && DATA.disclaimer) || "Информация, графики и расчёты носят исключительно справочно-образовательный характер и не являются индивидуальной инвестиционной рекомендацией (ИИР).").split(/\n+/).filter(Boolean).forEach((para) => lines.push(`> ${para}`));
  lines.push("");
  const blob = new Blob([lines.join("\n")], { type: "text/markdown;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `almanac_issue_${month}.md`;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

function renderDiff() {
  paintNsiBadges();
  renderAlmanacPlan();
  renderAlmanacCompareTable();
  renderAlmanacTablesABC();
  renderAlmanacBpiTable();
  if (window.Seasonality && typeof Seasonality.renderAlmanac === "function") {
    Seasonality.renderAlmanac();
  }
  if (window.YardeniMacro && typeof YardeniMacro.renderAlmanac === "function") {
    YardeniMacro.renderAlmanac("ydAlmanacHost");
  }
  if (window.MacroPulse && typeof MacroPulse.renderAlmanac === "function") {
    MacroPulse.renderAlmanac("mpAlmanacHost");
  }
  if (window.CompositeIndex && typeof CompositeIndex.renderAlmanac === "function") {
    CompositeIndex.renderAlmanac("almanacCompositeHost");
  }
  if (window.DalioMatrix && typeof DalioMatrix.renderAlmanac === "function") {
    DalioMatrix.renderAlmanac("almanacDalioHost");
  }
}

const almanacModesEl = document.getElementById("almanacCompareModes");
if (almanacModesEl) almanacModesEl.addEventListener("click", (event) => {
  const btn = event.target.closest("button[data-almanac-mode]");
  if (!btn) return;
  almanacCompareMode = btn.getAttribute("data-almanac-mode") || "since_issue";
  safeRun("renderAlmanacCompareTable", renderAlmanacCompareTable);
});
const almanacExportBtn = document.getElementById("almanacExportMd");
if (almanacExportBtn) almanacExportBtn.addEventListener("click", () => {
  safeRun("exportAlmanacMarkdown", exportAlmanacMarkdown);
});

safeRun("renderKpi", renderKpi);
safeRun("renderBonds", renderBonds);
safeRun("bindPsFloor", bindPsFloor);
safeRun("renderPsFloor", renderPsFloor);
if (location.hash.indexOf("#ps") === 0) {
  const psHashTicker = (location.hash.match(/^#ps(?:=|-)([A-Za-z0-9]+)$/) || [])[1];
  if (psHashTicker) {
    const psHashPaper = psFind(psHashTicker.toUpperCase());
    if (psHashPaper) {
      psFloorBasket = psHashPaper.basket;
      psSelected = psHashPaper.t;
      renderPsFloor();
    }
  }
  const psTabBtn = document.querySelector('button[data-tab="ps"]');
  if (psTabBtn) psTabBtn.click();
}
safeRun("paintNsiBadges", paintNsiBadges);
safeRun("softRefreshStockDivFromIss", () => { softRefreshStockDivFromIss(); });
if (location.hash.indexOf("#ps") === 0) safeRun("renderPsTable", renderPsTable);
if (window.SiteMeta && SiteMeta.paint) SiteMeta.paint();
window.addEventListener("resize", () => {
  safeRun("resizeAllCharts", resizeAllCharts);
  const curveHost = document.getElementById("curveChart");
  const psHost = document.getElementById("psChart");
  if (curveChart && curveHost) curveChart.applyOptions({ width: curveHost.clientWidth });
  if (psChartObj && psHost) psChartObj.applyOptions({ width: psHost.clientWidth });
  const psCandleHost = document.getElementById("psCandleChart");
  const psStockHost = document.getElementById("psStockChart");
  if (psCandleChart && psCandleHost) psCandleChart.applyOptions({ width: psCandleHost.clientWidth });
  if (psStockChart && psStockHost) psStockChart.applyOptions({ width: psStockHost.clientWidth });
  Object.keys(psStudyCharts).forEach((id) => {
    const host = document.getElementById("psStudyChart-" + id);
    if (host && psStudyCharts[id]) psStudyCharts[id].chart.applyOptions({ width: host.clientWidth });
  });
});
safeRun("resizeAllCharts:boot", resizeAllCharts);
safeRun("applyInteractionMode:cursor", () => applyInteractionMode("cursor"));
if (currentTicker) {
  const candlesTab = document.getElementById("tab-candles");
  if (candlesTab && candlesTab.classList.contains("active")) {
    safeRun("showTicker:boot", () => showTicker(currentTicker));
    requestAnimationFrame(() => {
      safeRun("resizeAllCharts:raf", resizeAllCharts);
      safeRun("applyInteractionMode:raf", () => applyInteractionMode(interactMode));
      safeRun("showTicker:raf", () => showTicker(currentTicker));
    });
  }
} else {
  safeRun("refreshHeadBadges:empty", () => refreshHeadBadges("", []));
}
safeRun("ChartLab.attach", () => {
  if (window.ChartLab && ChartLab.attach) ChartLab.attach();
});
const btnSignalBoardJump = document.getElementById("btnSignalBoardJump");
if (btnSignalBoardJump) btnSignalBoardJump.addEventListener("click", () => {
  const el = document.getElementById("signalBoard");
  if (el) el.scrollIntoView({ behavior: "smooth", block: "start" });
});
</script>
__LARRY_WILLIAMS_SCRIPT__
__MACRO_RADAR_SCRIPT__
__MACRO_HOME_SCRIPT__
__ONLINE_RECURSION_SCRIPT__
__PHASE_TRAIL_SCRIPT__
__ZONE_CLUSTERS_SCRIPT__
__RANGE_OSC_SCRIPT__
__VOL_TERRAIN_SCRIPT__
__BOND_AGENT_SCRIPT__
__BOND_FLOATERS_SCRIPT__
__SIGNAL_BOARD_SCRIPT__
__FUNDAMENTALS_SCRIPT__
__FINANCE_CALC_SCRIPT__
__RRG_AGENT_SCRIPT__
__RISK_LADDER_SCRIPT__
__CREDIT_EQUITY_SCRIPT__
__INDICES_STOCKS_SCRIPT__
__PRING_SCRIPT__
__ZWEIG_RF_SCRIPT__
__SVG_LUPA_SCRIPT__
__CHART_DRAW_SCRIPT__
__BULLISH_PERCENT_SCRIPT__
__SENTIMENT_HUB_SCRIPT__
__SEASONALITY_SCRIPT__
__FORTS_BASIS_SCRIPT__
__YARDENI_SCRIPT__
__MASTERS_SCRIPT__
__MACRO_PULSE_SCRIPT__
__FINANCIAL_VELOCITY_SCRIPT__
__COMPOSITE_SCRIPT__
__TREND_PANEL_SCRIPT__
__DALIO_SCRIPT__
__WYCKOFF_SCRIPT__
__MINERVINI_SCRIPT__
__PIVOTS_SCRIPT__
__ROWLAND_SCRIPT__
__ALMANAC_PUBLISH_SCRIPT__
<script src="gann-annotations.js" defer></script>
</body>
</html>
"""


if __name__ == "__main__":
    build()
