#!/usr/bin/env python3
"""Smoke: Swenlin sentiment hub — вкладка 13 и переход из Принга."""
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
    console_err: list[str] = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1400, "height": 1200})
        page.on("console", lambda msg: console_err.append(msg.text) if msg.type == "error" else None)
        page.on("pageerror", lambda e: console_err.append(str(e)))
        page.goto(url, wait_until="load", timeout=180_000)
        page.wait_for_timeout(2000)

        panels = ["breadth", "position", "fear", "pcr"]
        page.click('button[data-tab="sentiment"]')
        page.wait_for_timeout(2500)
        for pid in panels:
            page.click(f'.sentiment-hub-tab[data-sh-panel="{pid}"]')
            page.wait_for_timeout(800)
            svg_n = page.locator("#isSentimentHub svg").count()
            if pid == "breadth" and svg_n < 1:
                errors.append("breadth: no svg charts")
            if pid == "position" and page.locator("#isSentimentChartHost svg").count() < 1:
                errors.append("position: missing stack svg")
            if pid == "fear" and page.locator("#isSentimentFearChartHost svg").count() < 1:
                errors.append("fear: missing rvi svg")
            if pid == "pcr" and page.locator("#isSentimentPcrChartHost").count() < 1:
                errors.append("pcr: missing host")

        if not page.locator("#isSentimentStatusCards .sh-stack-card").count():
            errors.append("status cards missing")

        page.check("#shStackAll")
        page.wait_for_timeout(400)
        hidden = page.evaluate(
            """() => document.querySelectorAll('#isSentimentHub .sentiment-hub-panel[hidden]').length"""
        )
        if hidden:
            errors.append("stack-all mode still hides panels")

        page.click('button[data-tab="indices"]')
        page.wait_for_timeout(1500)
        page.evaluate("() => IndicesStocks.mount()")
        page.click("#isPringOpen")
        page.wait_for_timeout(800)
        page.click("#pringGoSentiment")
        page.wait_for_timeout(2500)
        active = page.evaluate(
            """() => document.querySelector('button[data-tab="sentiment"].active') != null"""
        )
        if not active:
            errors.append("pring link did not open sentiment tab")
        if page.locator("#isSentimentHub svg").count() < 1:
            errors.append("hub empty after pring navigation")

        page.screenshot(path=str(ART / "sentiment-hub-swenlin-tab13.png"), full_page=False)
        browser.close()

    hard = [e for e in console_err if "global is not defined" in e.lower()]
    if hard:
        errors.append("console: global is not defined")

    if errors:
        print("FAIL", *errors, sep="\n")
        if console_err[:8]:
            print("console", *console_err[:8], sep="\n")
        return 1
    print("ok sentiment hub swenlin")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())