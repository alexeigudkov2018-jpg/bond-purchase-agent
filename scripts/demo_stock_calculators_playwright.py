#!/usr/bin/env python3
"""Smoke: калькуляторы по акциям на вкладке 15."""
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
    errors: list[str] = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1280, "height": 900})
        page.goto(f"file://{ROOT / 'index.html'}", wait_until="load", timeout=180_000)
        page.wait_for_timeout(3000)
        page.locator('button[data-tab="calc"]').click()
        page.wait_for_timeout(800)
        page.evaluate("() => window.StockCalculators && StockCalculators.mount()")
        page.wait_for_timeout(300)
        if not page.locator("#stSaleOut").inner_text().strip():
            errors.append("sale calculator empty")
        page.locator('#stCalcTabs button[data-st-calc-tab="iis"]').click()
        page.wait_for_timeout(200)
        if page.locator("#stIisDedToggle").is_checked():
            errors.append("IIS deduction on by default")
        page.locator("#stIisDedToggle").check()
        if not page.locator("#stIisWarn").is_visible():
            errors.append("missing IIS warning")
        page.locator('#stCalcTabs button[data-st-calc-tab="compare"]').click()
        page.wait_for_timeout(200)
        if page.locator("#stCmpDedToggle").is_checked():
            errors.append("compare deduction on by default")
        if not page.locator("#stCmpOut").inner_text().strip():
            errors.append("compare block empty")
        page.screenshot(path=str(ART / "stock-calculators-compare.png"), full_page=False)
        browser.close()

    if errors:
        print("FAIL", *errors, sep="\n")
        return 1
    print("ok stock calculators")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())