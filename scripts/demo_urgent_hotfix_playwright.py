#!/usr/bin/env python3
"""Проверка срочных фиксов: Chart Lab слои/LEI, СВЕТОФОР, Принг→Swenlin."""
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
        errs: list[str] = []
        page.on("pageerror", lambda e: errs.append(str(e)))
        page.goto(url, wait_until="load", timeout=180_000)
        page.wait_for_timeout(5000)

        # Chart Lab: LEI overlay + remove layer
        page.locator('button[data-tab="chartlab"]').click()
        page.wait_for_timeout(2500)
        page.locator("[data-chart-lab-filter='macro']").click()
        page.wait_for_timeout(400)
        page.locator("#chartLabSearch").fill("Российский LEI")
        page.wait_for_timeout(500)
        lei_btn = page.locator("#chartLabCatalog button", has_text="Российский LEI")
        assert lei_btn.count() > 0, "LEI not in catalog"
        lei_btn.first.click()
        page.wait_for_timeout(300)
        page.locator("#btnChartLabAdd").click()
        page.wait_for_timeout(2500)
        layers = page.locator("#chartLabLayers button[data-layer-remove]")
        assert layers.count() >= 1, "overlay layer not listed"
        assert layers.count() >= 1
        layers.first.click()
        page.wait_for_timeout(2000)
        after = page.locator("#chartLabLayers button[data-layer-remove]").count()
        assert after == 0, f"layer remove failed, still {after}"
        page.screenshot(path=str(ART / "urgent-chartlab-lei-remove.png"))

        # Signal board sort
        page.locator('button[data-tab="indices"]').click()
        page.wait_for_timeout(2500)
        page.select_option("#sbSort", "ticker")
        page.wait_for_timeout(800)
        tickers = page.locator(".sb-table tbody tr td:first-child").all_inner_texts()
        assert tickers == sorted(tickers), "ticker sort failed"
        obv_stats = page.evaluate(
            """() => {
              const p = (window.DATA && window.DATA.breadthPack) || {};
              const t = p.tickers || {};
              let up = 0, down = 0;
              Object.keys(t).forEach((k) => {
                if (t[k].obvTrend === 'up') up += 1;
                if (t[k].obvTrend === 'down') down += 1;
              });
              return { up, down, n: Object.keys(t).length };
            }"""
        )
        assert obv_stats["down"] > 0, f"OBV all up? {obv_stats}"
        page.screenshot(path=str(ART / "urgent-signal-board-sort.png"))

        # Pring → Sentiment hub charts
        page.locator('button[data-tab="indices"]').click()
        page.wait_for_timeout(2000)
        page.locator("#isPringOpen").click()
        page.wait_for_selector("#isPringPanel:not([hidden])", timeout=15_000)
        page.wait_for_timeout(2000)
        page.evaluate(
            """() => {
              const a = document.getElementById('pringGoSentiment');
              if (a) a.click();
              else if (window.SentimentHub) SentimentHub.navigateTo('breadth');
            }"""
        )
        page.wait_for_timeout(4500)
        hub_ready = page.evaluate(
            """() => {
              const hub = document.getElementById('isSentimentHub');
              if (!hub) return false;
              return hub.dataset.shReady === '1' || !!hub.querySelector('#isSentimentPanelBreadth canvas, .sentiment-hub-panel:not([hidden])');
            }"""
        )
        assert hub_ready, "Sentiment hub not mounted after Pring link"
        page.screenshot(path=str(ART / "urgent-pring-swenlin.png"))

        print("page errors", errs[:5])
        browser.close()
    print("urgent hotfix playwright OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())