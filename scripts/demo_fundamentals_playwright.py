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
        context = browser.new_context(accept_downloads=True, viewport={"width": 1440, "height": 900})
        page = context.new_page()
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        page.goto(url, wait_until="load", timeout=180_000)
        page.wait_for_timeout(4000)
        page.locator('button[data-tab="fundamentals"]').click()
        page.wait_for_timeout(2500)
        if not page.locator("#fundRankBody tr").count():
            errors.append("empty ranking table")
        top10 = page.evaluate(
            """() => {
              const f = (window.DATA && DATA.fundamentals) || {};
              const ranked = f.ranked || [];
              const items = f.items || {};
              return ranked.slice(0, 10).map(t => {
                const r = items[t] || {};
                return {t, total: r.total, grade: r.grade, blocks: r.blocks_filled};
              });
            }"""
        )
        (ART / "fundamentals-top10-playwright.json").write_text(
            __import__("json").dumps(top10, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        for row in top10:
            if row.get("total") is not None and row["total"] >= 99.5 and (row.get("blocks") or 0) < 4:
                errors.append(f"top10 {row['t']} score {row['total']} with blocks={row.get('blocks')}")
            if row.get("grade") == "A" and (row.get("blocks") or 0) < 4:
                errors.append(f"top10 {row['t']} grade A with blocks={row.get('blocks')}")
        page.locator("#fundRankBody tr").first.click()
        page.wait_for_timeout(400)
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
            if not page.locator("#fundReportHost .fr-deck, #fundReportHost .fr-slide-card").count():
                errors.append("report viewer empty")
            slides = page.locator("#fundReportHost .fr-thumb").count()
            if slides and slides != 17:
                errors.append(f"expected 17 slide thumbs, got {slides}")
            pptx_len = page.evaluate(
                """() => {
                  const t = (document.querySelector('#fundRankBody tr') || {}).dataset
                    || {};
                  const ticker = t.ticker || 'SBER';
                  const slides = window.FundamentalsReport.buildDeck(ticker);
                  if (!slides || slides.length !== 17) return -slides.length;
                  const pptx = new PptxGenJS();
                  pptx.layout = 'LAYOUT_16x9';
                  slides.forEach(s => {
                    const slide = pptx.addSlide();
                    slide.addText(s.title || '', { x: 0.4, y: 0.3, w: 9, h: 0.5, fontSize: 18 });
                  });
                  return pptx.write({ outputType: 'base64' }).then(b => (b || '').length);
                }"""
            )
            if pptx_len is None or pptx_len < 2000:
                errors.append(f"pptx base64 export failed len={pptx_len}")
            else:
                print("pptx base64 ok", pptx_len)
        for theme, fname in (("gann", "fundamentals-report-gann.png"), ("archive", "fundamentals-report-archive.png")):
            page.evaluate(f"() => document.documentElement.setAttribute('data-theme', '{theme}')")
            page.wait_for_timeout(200)
            ticker = top10[0]["t"] if top10 else "SBER"
            page.evaluate(
                "(t) => window.FundamentalsReport && FundamentalsReport.buildViewer(t)",
                ticker,
            )
            page.locator('button[data-fund-sec="E"]').click()
            page.wait_for_timeout(800)
            page.locator("#frStage .fr-slide-card").screenshot(path=str(ART / fname))
        shot = ART / "fundamentals-tab17-smoke.png"
        page.screenshot(path=str(shot), full_page=False)
        context.close()
        browser.close()

    if errors:
        print("FAIL", *errors, sep="\n")
        return 1
    print("ok fundamentals tab", shot)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())