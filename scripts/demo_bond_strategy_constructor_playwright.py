#!/usr/bin/env python3
"""Smoke: конструктор облигационных стратегий на вкладке 15 (100 000 ₽)."""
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
        page = browser.new_page(viewport={"width": 1280, "height": 1200})
        page.goto(url, wait_until="load", timeout=180_000)
        page.wait_for_timeout(2000)
        page.locator('button[data-tab="calc"]').click()
        page.wait_for_timeout(500)
        page.evaluate("() => window.BondStrategyConstructor && BondStrategyConstructor.mount()")
        page.wait_for_timeout(8000)
        if not page.locator("#bscSuite #bscCards .bsc-metric").count():
            errors.append("summary cards missing")
        table_rows = page.locator("#bscTableBody tr").count()
        if table_rows < 1:
            errors.append("portfolio table empty")
        text = page.locator("#bscVerdict").inner_text()
        if "ИИР" not in text and "индивидуальной" not in text.lower():
            errors.append("verdict missing ИИР disclaimer")
        amt = page.locator("#bscAmount").input_value()
        if amt != "100000":
            errors.append(f"default amount expected 100000, got {amt}")
        page.locator('[data-bsc-strategy="barbell"]').click()
        page.wait_for_timeout(6000)
        if page.locator("#bscTableBody tr").count() < 1:
            errors.append("barbell strategy produced no rows")
        page.screenshot(path=str(ART / "bond-strategy-constructor-100k.png"), full_page=False)
        browser.close()

    if errors:
        print("FAIL", *errors, sep="\n")
        return 1
    print("ok bond strategy constructor")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())