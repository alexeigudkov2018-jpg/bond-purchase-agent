#!/usr/bin/env python3
"""Smoke: калькуляторы на вкладке «Агент по облигациям»."""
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
        page.wait_for_timeout(3000)
        page.locator('button[data-tab="bonds"]').click()
        page.wait_for_timeout(1500)
        page.evaluate("() => window.BondCalculators && BondCalculators.mount()")
        page.wait_for_timeout(400)
        if not page.locator("#baCalcSuite #baYtmOut").count():
            errors.append("YTM calculator not mounted")
        page.locator('#baCalcTabs button[data-ba-calc-tab="iis"]').click()
        page.wait_for_timeout(300)
        if page.locator("#baIisDedToggle").is_checked():
            errors.append("IIS deduction toggle should be off by default")
        page.locator("#baIisDedToggle").check()
        page.wait_for_timeout(200)
        if not page.locator("#baIisWarn").is_visible():
            errors.append("IIS warning hidden when deduction on")
        text = page.locator("#baIisOut").inner_text()
        if "52" not in text and "60" not in text and "возврат" not in text.lower():
            errors.append("IIS output missing refund hint")
        page.locator('[data-ba-calc-tab="compare"]').click()
        page.wait_for_timeout(200)
        if page.locator("#baCmpDedToggle").is_checked():
            errors.append("compare deduction on by default")
        if "Сценарий А" not in page.locator("#baCmpOut").inner_text():
            errors.append("compare output missing")
        page.screenshot(path=str(ART / "bond-calculators-compare.png"), full_page=False)
        browser.close()

    if errors:
        print("FAIL", *errors, sep="\n")
        return 1
    print("ok bond calculators")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())