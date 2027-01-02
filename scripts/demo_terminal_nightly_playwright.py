#!/usr/bin/env python3
"""Ночная сквозная диагностика терминала (17 вкладок)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ART = Path("/opt/cursor/artifacts")

TABS = [
    ("macro", "1. Макро-Радар"),
    ("candles", "2. Свечи"),
    ("ofz", "3. ОФЗ"),
    ("ps", "4. P/S"),
    ("fractions", "5. SR MOEX"),
    ("almanac", "6. Альманах"),
    ("larry", "7. Ларри"),
    ("bonds", "8. Облигации"),
    ("rrg", "9. RRG"),
    ("risk", "10. Риск"),
    ("credit", "11. Кредит"),
    ("indices", "12. Индексы"),
    ("sentiment", "13. Ширина"),
    ("chartlab", "14. Конструктор"),
    ("calc", "15. Калькуляторы"),
    ("masters", "16. Мастеры"),
    ("fundamentals", "17. Фундаментал"),
]


def main() -> int:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("playwright missing", file=sys.stderr)
        return 1

    ART.mkdir(parents=True, exist_ok=True)
    errors: list[str] = []
    console_err: list[str] = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1440, "height": 900})

        def on_console(msg):
            if msg.type == "error":
                console_err.append(msg.text)

        page.on("console", on_console)
        page.on("pageerror", lambda exc: errors.append(f"pageerror: {exc}"))
        page.goto(f"file://{ROOT / 'index.html'}", wait_until="load", timeout=240_000)
        page.wait_for_timeout(5000)

        for tab_id, _label in TABS:
            btn = page.locator(f'button[data-tab="{tab_id}"]')
            if not btn.count():
                errors.append(f"missing tab button {tab_id}")
                continue
            btn.click()
            page.wait_for_timeout(1200 if tab_id not in ("candles", "fundamentals", "bonds") else 2000)

        # 2 Свечи
        page.locator('button[data-tab="candles"]').click()
        page.wait_for_timeout(1500)
        if page.locator("#chartWorkspace").count() < 1:
            errors.append("candles: chart workspace missing")

        # 8 Облигации — флоатеры
        page.locator('button[data-tab="bonds"]').click()
        page.wait_for_timeout(1500)
        page.evaluate("() => window.BondCalculators && BondCalculators.mount()")
        page.evaluate(
            """() => {
              const mk = (id, ytm) => ({
                SECID: id, SHORTNAME: 'Ф '+id, typeKey: 'float', type: 'Флоатер',
                EFFECTIVEYIELD: ytm, DURATION: 1.2, GSPREADBP: 200, ZSPREADBP: 200,
                NEXTCOUPON: '2026-09-01', FACEVALUE: 1000, PRICEPCT: 100,
              });
              const bonds = [mk('T1', 18), mk('T2', 17), mk('T3', 16)];
              window.BondAgent.lastScan = { ok: true, bonds, filteredBonds: bonds };
              window.BondAgent.refreshBondViews();
            }"""
        )
        page.wait_for_timeout(500)
        if not page.locator(".ba-row--top-floater").count():
            errors.append("bonds: top floater highlight missing")
        if page.locator("#baIisDedToggle").is_checked():
            errors.append("bonds: IIS deduction on by default")

        # 12 индексы
        page.locator('button[data-tab="indices"]').click()
        page.wait_for_timeout(1500)

        # 13 sentiment
        page.locator('button[data-tab="sentiment"]').click()
        page.wait_for_timeout(1500)
        if not page.locator("#tab-sentiment").count():
            errors.append("sentiment panel missing")

        # 14 chart lab
        page.locator('button[data-tab="chartlab"]').click()
        page.wait_for_timeout(1200)

        # 15 calc + IIS
        page.locator('button[data-tab="calc"]').click()
        page.wait_for_timeout(800)
        page.evaluate("() => window.StockCalculators && StockCalculators.mount()")
        page.locator('#stCalcTabs button[data-st-calc-tab="iis"]').click()
        page.wait_for_timeout(300)
        if page.locator("#stIisDedToggle").is_checked():
            errors.append("calc: IIS deduction on by default")

        # 17 fundamentals
        page.locator('button[data-tab="fundamentals"]').click()
        page.wait_for_timeout(2000)
        if page.locator("#fundRankBody tr").count() > 15:
            errors.append("fundamentals: more than 15 rows in default top15")
        if not page.locator('button[data-fund-rank="top15"].active').count():
            errors.append("fundamentals: top15 not default")

        report = {
            "tabs_checked": len(TABS),
            "console_errors": console_err[:30],
            "errors": errors,
        }
        (ART / "terminal-nightly-report.json").write_text(
            json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        page.screenshot(path=str(ART / "terminal-nightly-last-tab.png"), full_page=False)
        browser.close()

    # filter benign console noise
    bad_console = [
        c
        for c in console_err
        if "favicon" not in c.lower()
        and "404" not in c[:80]
        and "ERR_CERT" not in c
        and "Failed to load resource" not in c
        and "BondAgent.scanBonds" not in c
        and "Failed to fetch" not in c
    ]
    if bad_console:
        errors.append(f"console.error: {bad_console[:5]}")

    if errors:
        print("FAIL", *errors, sep="\n")
        return 1
    print("ok terminal nightly", len(TABS), "tabs", f"console_warn={len(bad_console)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())