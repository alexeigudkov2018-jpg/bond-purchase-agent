#!/usr/bin/env python3
"""Smoke-тест правок UI дашборда (breadthPack, светофор, флоатеры, McClellan, chart lab)."""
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

        bp = page.evaluate(
            """() => {
              const p = (window.DATA && window.DATA.breadthPack) || {};
              const tk = p.tickers && typeof p.tickers === 'object' ? Object.keys(p.tickers).length : 0;
              const mcc = Array.isArray(p.mcclellan) ? p.mcclellan.length : 0;
              return { ok: !!p.ok, tickers: tk, mcc };
            }"""
        )
        assert bp["tickers"] > 0, bp
        assert bp["mcc"] > 10, bp
        print("breadthPack", bp)

        page.locator('button[data-tab="candles"]').click()
        page.wait_for_timeout(800)
        assert page.locator("#tickerCombo").is_visible()
        assert page.locator("#btnToggleTickerGrid").is_visible()
        assert page.locator("#chartDrawDock").is_visible()
        assert page.locator("#btnDrawUndo").is_visible()
        grid_hidden = page.locator("#tickers").evaluate("el => el.hidden")
        assert grid_hidden, "ticker grid should start collapsed"
        page.screenshot(path=str(ART / "dashboard-ui-candles.png"))

        page.locator('button[data-tab="indices"]').click()
        page.wait_for_timeout(2000)
        stub = page.locator("text=нет breadthPack").count()
        assert stub == 0, "signal board stub visible"
        rows = page.locator(".sb-table tbody tr").count()
        assert rows > 20, rows
        print("signal board rows", rows)
        page.screenshot(path=str(ART / "dashboard-ui-signal-board.png"))

        page.locator('button[data-tab="sentiment"]').click()
        page.wait_for_timeout(4500)
        mcc_hosts = page.locator("#isSentimentAdHost .sb-breadth-charts, .sb-mcc-osc").count()
        assert mcc_hosts > 0, "McClellan panels missing on sentiment breadth"
        page.screenshot(path=str(ART / "dashboard-ui-mcclellan.png"))

        page.locator('button[data-tab="bonds"]').click()
        page.wait_for_timeout(1500)
        page.locator('button[data-ba-agent="floaters_aaa"]').click()
        page.wait_for_timeout(12000)
        status = page.locator("#bfaScanStatus").inner_text()
        print("floaters status", status)
        float_n = page.evaluate(
            """() => {
              const s = window.BondFloatersAaa && window.BondFloatersAaa.lastScan;
              return s && s.bonds ? s.bonds.length : 0;
            }"""
        )
        assert float_n > 0, f"floaters count {float_n} status={status}"
        page.screenshot(path=str(ART / "dashboard-ui-floaters.png"))

        page.locator('button[data-tab="chartlab"]').click()
        page.wait_for_timeout(2500)
        assert page.locator("#chartLabTickerCombo").is_visible()
        page.locator("#chartLabSearch").fill("BPI")
        page.wait_for_timeout(400)
        page.locator("#chartLabCatalog button").first.click()
        page.wait_for_timeout(1500)
        layers = page.locator("#chartLabLayers .chart-lab-layer").count()
        assert layers >= 1, "overlay layer row missing"
        page.locator("#chartLabLayers button[data-layer-remove]").first.click()
        page.wait_for_timeout(1200)
        layers_after = page.locator("#chartLabLayers .chart-lab-layer").count()
        assert layers_after < layers, "layer remove failed"
        page.screenshot(path=str(ART / "dashboard-ui-chartlab-layers.png"))

        browser.close()
    print("dashboard UI smoke OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())