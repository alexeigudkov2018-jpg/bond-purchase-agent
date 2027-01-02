#!/usr/bin/env python3
"""
Быстрая проверка, что терминал не «урезан» (как в ветке dashboard-candles-sync).

Не пересобирает dashboard (это долго) — смотрит исходники и, если есть, dashboard.html.
Код выхода 0 = ок, 1 = критичные пропуски.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "scripts" / "build_dashboard.py"
DASH = ROOT / "dashboard.html"

# Урезанная sync-линия ~4k строк; полная masters+интеграция обычно >12k.
MIN_BUILD_LINES = 12_000

BUILD_MARKERS = (
    "_inline_sentiment_hub_assets",
    "_inline_masters_assets",
    "_inline_indices_stocks_assets",
    "PRING_JS",
    "MACRO_PULSE_JS",
    "wireCandlesGannHost",
    "gaJournalSlot",
)

ROOT_ASSETS = (
    "gann-annotations.js",
    "sentiment-hub.js",
    "sentiment-hub.css",
    "masters-rf.js",
    "indices-stocks.js",
    "chart-draw-overlay.js",
    "pring-strategy.js",
    "bond-strategy-constructor.js",
    "bond-strategy-constructor.css",
)

DASH_MARKERS = (
    "PRING_CSS_BEGIN",
    "SENTIMENT_HUB",
    "mastersHost",
    "gaJournalSlot",
    "gann-annotations.js",
    "Архив 1954",
    "btnStratSentiment",
    "bscSuite",
    "Конструктор облигационных стратегий",
)

MIN_DASH_BYTES = 5_000_000


def fail(msg: str) -> None:
    print(f"FAIL: {msg}", file=sys.stderr)


def ok(msg: str) -> None:
    print(f"ok: {msg}")


def main() -> int:
    errors = 0

    if not BUILD.is_file():
        fail(f"нет {BUILD}")
        return 1

    lines = BUILD.read_text(encoding="utf-8", errors="replace").splitlines()
    n = len(lines)
    if n < MIN_BUILD_LINES:
        fail(
            f"scripts/build_dashboard.py слишком короткий ({n} строк, нужно ≥{MIN_BUILD_LINES}). "
            "Похоже на урезанную сборку без Pring/masters/sentiment."
        )
        errors += 1
    else:
        ok(f"build_dashboard.py — {n} строк")

    text = "\n".join(lines)
    if '"SPIN"' in text or "'SPIN'" in text:
        fail("в build_dashboard.py найден фиктивный тикер SPIN — удалите из справочников")
        errors += 1
    else:
        ok("нет фиктивного тикера SPIN в сборке")

    for m in BUILD_MARKERS:
        if m not in text:
            fail(f"в build_dashboard.py нет маркера «{m}»")
            errors += 1
        else:
            ok(f"build marker {m}")

    for rel in ROOT_ASSETS:
        p = ROOT / rel
        if not p.is_file():
            fail(f"нет файла {rel}")
            errors += 1
        else:
            ok(f"asset {rel}")

    if DASH.is_file():
        size = DASH.stat().st_size
        if size < MIN_DASH_BYTES:
            fail(
                f"dashboard.html подозрительно мал ({size} байт). "
                f"Ожидается полный инлайн ≥{MIN_DASH_BYTES}."
            )
            errors += 1
        else:
            ok(f"dashboard.html — {size // 1_000_000} МБ")
        dash = DASH.read_text(encoding="utf-8", errors="replace")
        for m in DASH_MARKERS:
            if m not in dash:
                fail(f"в dashboard.html нет «{m}»")
                errors += 1
            else:
                ok(f"dashboard marker {m}")
    else:
        print("note: dashboard.html нет в рабочей копии — пропускаем HTML-маркеры")

    if errors:
        print(f"\n{errors} проблем(ы). См. docs/TERMINAL_INTEGRATION.md", file=sys.stderr)
        return 1
    print("\nTerminal integrity OK.")
    return 0


if __name__ == "__main__":
    sys.exit(main())