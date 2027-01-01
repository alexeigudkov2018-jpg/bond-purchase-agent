#!/usr/bin/env python3
"""Smoke вкладки 17: фильтры, DCF, сбор отчёта."""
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
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        page.goto(url, wait_until="load", timeout=180_000)
        page.wait_for_timeout(4000)
        page.locator('button[data-tab="fundamentals"]').click()
        page.wait_for_timeout(2500)
        if not page.locator("#fundRankBody tr").count():
            errors.append("empty ranking table")
        page.locator("#fundFilterMin").fill("0")
        page.locator('button[data-fund-sec="D"]').click()
        page.wait_for_timeout(800)
        if not page.locator("#fundCalcHost").inner_text().strip():
            errors.append("calc host empty")
        page.locator('button[data-fund-sec="C"]').click()
        page.wait_for_timeout(500)
        btn = page.locator("#btnFundBuildReport")
        if btn.count():
            btn.click()
            page.wait_for_timeout(500)
            if not page.locator("#fundReportHost .fund-slide").count():
                errors.append("report viewer empty")
        shot = ART / "fundamentals-tab17-smoke.png"
        page.screenshot(path=str(shot), full_page=False)
        browser.close()

    if errors:
        print("FAIL", *errors, sep="\n")
        return 1
    print("ok fundamentals tab", shot)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())