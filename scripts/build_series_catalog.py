"""Собирает data/derived/series_catalog.json для Конструктора графиков."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "derived" / "series_catalog.json"


def _entry(
    id_: str,
    label: str,
    *,
    role: str = "line",
    cadence: str = "D",
    data_path: str,
    value_field: str = "value",
    ticker_scoped: bool = False,
    tags: list[str] | None = None,
    series_key: str = "",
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
            data_path="bullishPercent.market.history",
            value_field="bpi",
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
            "macro.lei",
            "Российский LEI",
            cadence="M",
            data_path="macroPulse.blocks",
            value_field="value",
            series_key="lei_rf",
            tags=["macro", "overlay", "panel"],
        ),
        _entry(
            "macro.composite",
            "Композитный индекс РФ",
            cadence="M",
            data_path="compositeIndex.history",
            value_field="index",
            tags=["macro", "overlay"],
        ),
        _entry(
            "macro.yardeni",
            "Yardeni · макро",
            cadence="M",
            data_path="yardeniMacro.history",
            value_field="score",
            tags=["macro", "panel"],
        ),
        _entry(
            "macro.pulse",
            "Macro Pulse",
            cadence="M",
            data_path="macroPulse.verdict",
            value_field="score",
            tags=["macro"],
        ),
        _entry(
            "zweig.rf",
            "Zweig · РФ",
            cadence="D",
            data_path="zweigRf.history",
            value_field="zweig",
            tags=["sentiment", "panel"],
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
    ]
    return {
        "version": 1,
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