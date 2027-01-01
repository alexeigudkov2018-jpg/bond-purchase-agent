#!/usr/bin/env python3
"""Headless walkthrough Конструктора графиков для guide-constructor."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "notes" / "guide-constructor"
ART = Path("/opt/cursor/artifacts")


def main() -> int:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("playwright missing", file=sys.stderr)
        return 1

    OUT.mkdir(parents=True, exist_ok=True)
    ART.mkdir(parents=True, exist_ok=True)
    url = f"file://{ROOT / 'index.html'}#tab-candles"

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        page.goto(url, wait_until="load", timeout=120_000)
        page.wait_for_timeout(4000)

        def shot(name: str) -> None:
            path = OUT / name
            page.screenshot(path=str(path), full_page=False)
            (ART / name).write_bytes(path.read_bytes())
            print("shot", path)

        page.locator('button[data-tab="candles"]').click()
        page.wait_for_timeout(1500)
        shot("01-candles-tab.png")

        head = page.locator("#chartLabHeadCompact")
        head.wait_for(state="visible", timeout=10_000)
        assert head.locator("#btnChartLab").is_visible()
        assert head.locator("#btnChartLabTemplates").is_visible()
        assert head.locator("#btnChartLabSaveChart").is_visible()
        shot("02-lab-head-visible.png")

        page.locator("#btnChartLab").click()
        page.wait_for_timeout(1000)
        shot("02-lab-open.png")

        page.locator("#chartLabSearch").fill("BPI")
        page.wait_for_timeout(500)
        page.locator("#chartLabCatalog button").first.click()
        page.locator('input[name="chartLabPlace"][value="overlay"]').check()
        page.locator("#btnChartLabAddInd").click()
        page.wait_for_timeout(800)
        shot("03-overlay-ind.png")

        page.locator('input[name="chartLabPlace"][value="panel"]').check()
        page.locator("#chartLabSearch").fill("KST")
        page.wait_for_timeout(400)
        page.locator("#chartLabCatalog button").first.click()
        page.locator("#btnChartLabAddInd").click()
        page.wait_for_timeout(1200)
        shot("04-subpanel.png")

        page.locator("#chartLabInstrument").fill("SBER / IMOEX")
        page.locator("#btnChartLabApplyInstrument").click()
        page.wait_for_timeout(2000)
        shot("05-ratio-formula.png")

        browser.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())