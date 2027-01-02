#!/usr/bin/env python3
"""Сквозной smoke соседних вкладок после правок Swenlin."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ART = Path("/opt/cursor/artifacts")


def main() -> int:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("playwright missing", file=sys.stderr)
        return 1

    ART.mkdir(parents=True, exist_ok=True)
    url = f"file://{ROOT / 'index.html'}"
    errors: list[str] = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1280, "height": 900})
        page.goto(url, wait_until="load", timeout=180_000)
        page.wait_for_timeout(2000)

        checks = [
            ("candles", 'button[data-tab="candles"]', "#price"),
            ("bonds", 'button[data-tab="bonds"]', "#baScanBtn"),
            ("indices", 'button[data-tab="indices"]', "#isRoot"),
            ("sentiment", 'button[data-tab="sentiment"]', "#isSentimentHub"),
            ("chartlab", 'button[data-tab="chartlab"]', "#chartLabPrice"),
            ("calc", 'button[data-tab="calc"]', "#bscSuite"),
            ("fundamentals", 'button[data-tab="fundamentals"]', "#tab-fundamentals"),
        ]
        for name, tab_sel, host_sel in checks:
            page.locator(tab_sel).click()
            page.wait_for_timeout(1200)
            if name == "calc":
                page.evaluate(
                    "() => { StockCalculators && StockCalculators.mount(); "
                    "BondStrategyConstructor && BondStrategyConstructor.mount(); }"
                )
                page.wait_for_timeout(4000)
            if name == "sentiment":
                page.evaluate("() => SentimentHub && SentimentHub.mount()")
                page.wait_for_timeout(2000)
            if name == "indices":
                page.evaluate("() => IndicesStocks && IndicesStocks.mount()")
                page.wait_for_timeout(800)
            if name == "fundamentals":
                page.evaluate("() => FundamentalsTab && FundamentalsTab.mount()")
                page.wait_for_timeout(1500)
            if page.locator(host_sel).count() < 1:
                errors.append(f"{name}: missing {host_sel}")

        page.locator('button[data-tab="indices"]').click()
        page.wait_for_timeout(800)
        page.evaluate("() => IndicesStocks && IndicesStocks.mount()")
        if page.locator("#signalBoard").count() < 1:
            errors.append("signal board host missing")

        page.screenshot(path=str(ART / "regression-neighbors-calc.png"), full_page=False)
        browser.close()

    if errors:
        print("FAIL", *errors, sep="\n")
        return 1
    print("ok regression neighbors")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())