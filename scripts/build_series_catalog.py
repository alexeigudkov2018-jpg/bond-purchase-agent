"""Собирает data/derived/series_catalog.json для Конструктора графиков."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "derived" / "series_catalog.json"
BPI_PATH = ROOT / "data" / "derived" / "bullish_percent.json"

SECTOR_META = [
    ("MOEXOG", "Нефть и газ"),
    ("MOEXFN", "Финансы"),
    ("MOEXMM", "Металлы и добыча"),
    ("MOEXCN", "Потребительский"),
    ("MOEXTL", "Телеком"),
    ("MOEXCH", "Химия"),
    ("MOEXEU", "Электроэнергетика"),
    ("MOEXTN", "Транспорт"),
    ("MOEXIT", "ИТ"),
]


def _entry(
    id_: str,
    label: str,
    *,
    role: str = "line",
    cadence: str = "D",
    data_path: str = "",
    value_field: str = "value",
    ticker_scoped: bool = False,
    tags: list[str] | None = None,
    series_key: str = "",
    sector_id: str = "",
    format: str = "",
    date_field: str = "dates",
    compute: str = "",
    ticker: str = "",
) -> dict:
    row = {
        "id": id_,
        "label": label,
        "role": role,
        "cadence": cadence,
        "dataPath": data_path,
        "valueField": value_field,
        "tickerScoped": ticker_scoped,
        "tags": tags or [],
    }
    if series_key:
        row["seriesKey"] = series_key
    if sector_id:
        row["sectorId"] = sector_id
    if format:
        row["format"] = format
    if date_field and date_field != "dates":
        row["dateField"] = date_field
    if compute:
        row["compute"] = compute
    if ticker:
        row["ticker"] = ticker
    return row


def build_catalog() -> dict:
    series: list[dict] = [
        _entry(
            "candle.close",
            "Цена закрытия",
            role="price",
            cadence="D",
            data_path="candles.bars.{ticker}",
            value_field="close",
            ticker_scoped=True,
            tags=["price", "candles"],
        ),
        _entry(
            "bpi.market",
            "BPI · рынок терминала",
            cadence="D",
            data_path="bullishPercent.market.series",
            value_field="bpi",
            format="date_arrays",
            date_field="dates",
            tags=["sentiment", "breadth", "overlay"],
        ),
        _entry(
            "sentiment.rvi",
            "RVI · страх",
            cadence="D",
            data_path="sentimentRvi.history",
            value_field="rvi",
            tags=["sentiment", "overlay"],
        ),
        _entry(
            "sentiment.pcr",
            "PCR(10) · MIX",
            cadence="D",
            data_path="sentimentPcr.history",
            value_field="pcr10",
            tags=["sentiment", "panel"],
        ),
        _entry(
            "sentiment.aaii",
            "AAII-РФ",
            cadence="D",
            data_path="futoiSentiment.aaii.history",
            value_field="aaii",
            tags=["sentiment", "overlay"],
        ),
        _entry(
            "sentiment.naaim",
            "NAAIM-РФ",
            cadence="D",
            data_path="futoiSentiment.naaim.history",
            value_field="naaim",
            tags=["sentiment", "overlay"],
        ),
        _entry(
            "sentiment.ad",
            "A/D · линия",
            cadence="D",
            data_path="sentimentAd.history",
            value_field="ad",
            tags=["sentiment", "panel"],
        ),
        _entry(
            "retail.equity_vs_cash",
            "Поток акции vs кэш (розница)",
            cadence="D",
            data_path="retailFlows.flowSeries",
            value_field="ratio",
            format="history",
            tags=["sentiment", "breadth", "panel"],
        ),
        _entry(
            "macro.lei",
            "Российский LEI",
            cadence="M",
            data_path="macroRadar",
            value_field="value",
            format="lei_compute",
            tags=["macro", "overlay", "panel"],
        ),
        _entry(
            "macro.composite",
            "Композитный индекс РФ",
            cadence="M",
            data_path="compositeIndex.series",
            value_field="composite",
            format="dv_rows",
            tags=["macro", "overlay", "panel"],
        ),
        _entry(
            "macro.keyrate",
            "Ключевая ставка ЦБ",
            cadence="D",
            data_path="macroRadar.keyRate",
            value_field="value",
            format="datedict",
            tags=["macro", "overlay", "panel"],
        ),
        _entry(
            "macro.curve_1y",
            "КБД · доходность 1Y",
            cadence="D",
            data_path="curveTenors",
            value_field="t_1y",
            format="date_arrays",
            date_field="dates",
            tags=["macro", "overlay"],
        ),
        _entry(
            "macro.curve_10y",
            "КБД · доходность 10Y",
            cadence="D",
            data_path="curveTenors",
            value_field="t_10y",
            format="date_arrays",
            date_field="dates",
            tags=["macro", "overlay"],
        ),
        _entry(
            "macro.curve_spread_10_2",
            "КБД · спред 10Y−2Y",
            cadence="D",
            data_path="curveTenors",
            value_field="spread_10_2",
            format="date_arrays",
            date_field="dates",
            tags=["macro", "overlay", "panel"],
        ),
        _entry(
            "macro.yardeni",
            "Yardeni · макро",
            cadence="M",
            data_path="yardeniMacro.indicators",
            value_field="v",
            format="macro_indicator_chart",
            series_key="boom_bust",
            tags=["macro", "overlay", "panel"],
        ),
        _entry(
            "macro.pulse",
            "Macro Pulse",
            cadence="M",
            data_path="macroPulse.indicators",
            value_field="v",
            format="macro_indicator_chart",
            series_key="rate_expectations",
            tags=["macro", "overlay", "panel"],
        ),
        _entry(
            "fx.usdrub",
            "USD/RUB",
            cadence="D",
            data_path="macroRadar.usdrub",
            value_field="value",
            format="datedict",
            tags=["macro", "fx", "overlay", "commodity"],
        ),
        _entry(
            "commodity.brent_rub",
            "Brent₽ (нефть × USD/RUB)",
            cadence="D",
            data_path="brentRub",
            value_field="value",
            format="date_arrays",
            date_field="dates",
            tags=["macro", "fx", "commodity", "overlay"],
        ),
        _entry(
            "zweig.rf",
            "Zweig · РФ",
            cadence="D",
            data_path="zweigRf.history",
            value_field="zweig",
            format="dv_rows",
            tags=["macro", "sentiment", "overlay", "panel"],
        ),
        _entry(
            "risk.ladder",
            "Лестница рисков",
            cadence="W",
            data_path="riskLadder.history",
            value_field="score",
            tags=["macro", "panel"],
        ),
        _entry(
            "credit.equity",
            "Кредит vs акции",
            cadence="W",
            data_path="creditEquity.history",
            value_field="ratio",
            tags=["macro", "panel"],
        ),
        _entry(
            "curve.rgbi",
            "RGBI",
            cadence="D",
            data_path="curve",
            value_field="rgbi",
            tags=["macro", "overlay"],
        ),
        _entry(
            "index.imoex",
            "IMOEX",
            cadence="D",
            data_path="candles.bars.IMOEX",
            value_field="close",
            tags=["price", "benchmark"],
        ),
        _entry(
            "tech.rsi14",
            "RSI(14)",
            cadence="D",
            compute="rsi14",
            tags=["technical", "panel"],
        ),
        _entry(
            "tech.mfi14",
            "MFI(14)",
            cadence="D",
            compute="mfi14",
            tags=["technical", "panel"],
        ),
        _entry(
            "tech.rsx14",
            "Jurik RSX(14)",
            cadence="D",
            compute="rsx14",
            tags=["technical", "overlay", "panel"],
        ),
        _entry(
            "tech.kst",
            "KST",
            cadence="D",
            compute="kst",
            tags=["technical", "panel"],
        ),
        _entry(
            "tech.vixfix",
            "VIXFIX",
            cadence="D",
            compute="vixfix",
            tags=["technical", "sentiment", "panel"],
        ),
    ]

    for sec_id, title in SECTOR_META:
        series.append(
            _entry(
                f"bpi.sector.{sec_id}",
                f"BPI · {title}",
                cadence="D",
                data_path="bullishPercent.sectors",
                sector_id=sec_id,
                value_field="bpi",
                format="sector_bpi",
                date_field="dates",
                tags=["sentiment", "breadth", "overlay"],
            )
        )

    for tk in ("SBER", "GAZP", "LKOH", "MOEXFN", "IMOEX", "RGBITR", "USDRUBF", "GLDRUBF"):
        series.append(
            _entry(
                f"ticker.{tk}",
                f"Закрытие · {tk}",
                cadence="D",
                data_path=f"candles.bars.{tk}",
                value_field="close",
                tags=["price", "candles"],
            )
        )

    return {
        "version": 2,
        "built_for": "chart-constructor",
        "series": series,
    }


def write_catalog() -> Path:
    payload = build_catalog()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return OUT


if __name__ == "__main__":
    path = write_catalog()
    print(f"wrote {path} series={len(build_catalog()['series'])}")