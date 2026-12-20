#!/usr/bin/env python3
"""Собрать notes/slices/DATE-plummer-journal.md из reports/TICKER_DATE.*"""
from __future__ import annotations

import argparse
import re
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from moex_weekly_plummer_report import NAMES, TIER1, TIER2  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
SLICES = ROOT / "notes" / "slices"


def between(text: str, start: str, end: str) -> str:
    i = text.find(start)
    if i < 0:
        return ""
    i += len(start)
    j = text.find(end, i) if end else len(text)
    return text[i:j].strip()


def build(date: str) -> Path:
    tickers = TIER1 + TIER2
    out = SLICES / f"{date}-plummer-journal.md"
    chunks = [
        f"# Журнал Пламмера MOEX — все тикеры ({date})\n\n",
        f"- [Индекс]({date}-plummer-all-tickers-index.md)\n",
        f"- [PDF](../../docs/plummer-price-pulse-long-short.pdf)\n\n## Оглавление\n\n",
    ]
    chunks += [f"- [{t}](#{t.lower()})\n" for t in tickers]
    chunks.append("\n---\n\n")
    for t in tickers:
        md = REPORTS / f"{t}_{date}.md"
        chunks.append(f"## {t}\n\n**{NAMES.get(t, t)}**\n\n")
        if not md.exists():
            chunks.append("*нет отчёта*\n\n---\n\n")
            continue
        text = md.read_text(encoding="utf-8")
        for key in ("Дата отчёта", "Метод разметки", "Свечей в выборке"):
            m = re.search(rf"\*\*{re.escape(key)}:\*\* (.+)", text)
            if m:
                chunks.append(f"- **{key}:** {m.group(1)}\n")
        chunks.append(f"\n#### Слайд 1\n\n![{t}](../../reports/{t}_{date}_plummer.png)\n\n")
        b1 = between(text, "## Часть 1. Паттерн вибрации Пламмера\n\n", "## Часть 2.")
        chunks.append(re.sub(r"!\[Пламмер\]\([^)]+\)\n\n", "", b1) + "\n\n")
        chunks.append(f"#### Слайд 2\n\n![{t}](../../reports/{t}_{date}_fibo.png)\n\n")
        b2 = between(text, "## Часть 2. Сетка Фибоначчи (тот же цикл, без каналов)\n\n", "## Часть 3.")
        chunks.append(re.sub(r"!\[Фибоначчи\]\([^)]+\)\n\n", "", b2) + "\n\n")
        fund = between(text, "## Часть 3. Фундаментальный обзор\n\n", "---")
        if fund:
            chunks.append("#### Фундаментал (выдержка)\n\n" + "\n".join(fund.splitlines()[:8]) + "\n\n…\n\n")
        chunks.append(f"[`{t}_{date}.md`](../../reports/{t}_{date}.md)\n\n---\n\n")
    chunks.append("\n*Материал не является индивидуальной инвестиционной рекомендацией.*\n")
    out.write_text("".join(chunks), encoding="utf-8")
    return out


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--date", required=True)
    args = p.parse_args()
    path = build(args.date)
    print(path)


if __name__ == "__main__":
    main()