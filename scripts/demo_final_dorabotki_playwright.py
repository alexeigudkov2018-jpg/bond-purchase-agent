#!/usr/bin/env python3
"""Проверка: PPTX/PDF фундаментал, единый тикер-поиск, undo меток."""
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

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        page.goto(url, wait_until="load", timeout=180_000)
        page.wait_for_timeout(5000)

        page.locator('button[data-tab="fundamentals"]').click()
        page.wait_for_timeout(2500)
        has_jspdf = page.evaluate("() => !!(window.jspdf && window.jspdf.jsPDF)")
        assert has_jspdf, "jsPDF missing"
        page.locator("#fundFilterSearch").fill("SBER")
        page.wait_for_timeout(400)
        page.locator("table.fund-table tbody tr").first.click()
        page.wait_for_timeout(800)
        page.locator('[data-fund-sec="E"]').click()
        page.wait_for_timeout(500)
        page.locator("#btnFundBuildReport").click()
        page.wait_for_timeout(4000)
        assert page.locator("#frDeck").is_visible()
        with page.expect_download(timeout=120_000) as dl_info:
            page.locator("#frPptx").click()
        pptx = dl_info.value
        pptx_path = ART / pptx.suggested_filename
        pptx.save_as(str(pptx_path))
        assert pptx_path.stat().st_size > 50_000, pptx_path.stat().st_size
        with page.expect_download(timeout=120_000) as dl2:
            page.locator("#frPdf").click()
        pdf = dl2.value
        pdf_path = ART / pdf.suggested_filename
        pdf.save_as(str(pdf_path))
        assert pdf_path.stat().st_size > 30_000, pdf_path.stat().st_size
        page.screenshot(path=str(ART / "final-fundamentals-export.png"))
        print("export sizes", pptx_path.stat().st_size, pdf_path.stat().st_size)

        page.locator('button[data-tab="candles"]').click()
        page.wait_for_timeout(2000)
        assert page.locator(".ticker-search:not(.ticker-combo)").count() == 0
        assert page.locator("#tickerCombo").is_visible()
        assert page.locator("#tickers").evaluate("el => el.hidden")
        page.locator("#tickerCats button").nth(1).click()
        page.wait_for_timeout(1000)
        options = page.locator("#tickerDatalist option").count()
        assert options > 0
        page.screenshot(path=str(ART / "final-candles-ticker-combo.png"))

        page.evaluate(
            """() => {
              localStorage.setItem('gannAnnotations.v1', JSON.stringify({
                markers: [{ id: 1, host: 'candlesMain', x: 0.5, y: 0.5, label: 'тест', ts: Date.now() }],
                notes: [], seq: 2
              }));
            }"""
        )
        page.reload(wait_until="load", timeout=180_000)
        page.wait_for_timeout(4000)
        page.locator('button[data-tab="candles"]').click()
        page.wait_for_timeout(2000)
        before = page.evaluate(
            """() => JSON.parse(localStorage.getItem('gannAnnotations.v1')||'{}').markers.length"""
        )
        assert before >= 1
        page.locator("#btnDrawUndo").click()
        page.wait_for_timeout(800)
        after = page.evaluate(
            """() => JSON.parse(localStorage.getItem('gannAnnotations.v1')||'{}').markers.length"""
        )
        assert after < before, (before, after)
        page.screenshot(path=str(ART / "final-marker-undo.png"))

        browser.close()
    print("final dorabotki playwright OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())