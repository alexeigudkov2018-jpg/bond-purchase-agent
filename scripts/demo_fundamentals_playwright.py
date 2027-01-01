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
        rank_n = page.locator("#fundRankBody tr").count()
        if rank_n > 15:
            errors.append(f"default top15 table has {rank_n} rows")
        if not page.locator('button[data-fund-rank="top15"].active').count():
            errors.append("top15 rank mode not active by default")
        sticky = page.locator("#fundStickyC").inner_text(timeout=3000)
        if "Котировка" not in sticky:
            errors.append("company sticky ribbon missing quote")
        page.locator('button[data-fund-rank="gradeC"]').click()
        page.wait_for_timeout(400)
        page.locator('button[data-fund-rank="top15"]').click()
        page.wait_for_timeout(300)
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
        dcf_checks: list[dict] = []
        for ticker in ("TRNFP", "SBER"):
            page.evaluate("(t) => window.FundamentalsTab && FundamentalsTab.selectTicker(t)", ticker)
            page.wait_for_timeout(500)
            page.locator('button[data-fund-sec="D"]').click()
            page.wait_for_timeout(600)
            snap = page.evaluate(
                """(t) => {
                  const items = (window.DATA.fundamentals || {}).items || {};
                  const row = items[t];
                  const px = window.FundamentalsTech && FundamentalsTech.lastClose(t);
                  const dcf = window.FundamentalsTech && FundamentalsTech.runDcf(row, {}, px);
                  const ddm = window.FundamentalsTech && FundamentalsTech.runDdm({}, row, px);
                  const tech = window.FundamentalsTech && FundamentalsTech.techBundle(t, row);
                  return {
                    ticker: t,
                    price: px,
                    fair: dcf && dcf.fair,
                    upside: dcf && dcf.upside,
                    ddmNote: ddm && ddm.note,
                    ddmFair: ddm && ddm.fair,
                    bpi: tech && tech.bpi,
                    dist200: tech && tech.dist200,
                    lamp: tech && tech.lamp,
                  };
                }""",
                ticker,
            )
            dcf_checks.append(snap)
            fcf_bn = page.evaluate(
                "(t) => ((window.DATA.fundamentals || {}).items || {})[t]?.dcf_inputs?.fcf_bn",
                ticker,
            )
            if fcf_bn is None or fcf_bn <= 0:
                if snap.get("ddmFair") is None:
                    errors.append(f"{ticker} no fcf and ddm fair missing")
            elif snap.get("fair") is None or snap.get("price") is None:
                errors.append(f"{ticker} dcf missing fair/price")
            elif snap["fair"] > snap["price"] * 4:
                errors.append(f"{ticker} dcf fair too high vs spot {snap['fair']} / {snap['price']}")
            ddm_note = snap.get("ddmNote") or ""
            if "неприменима" in ddm_note and snap.get("ddmFair") is None:
                errors.append(f"{ticker} ddm wrongly not applicable: {ddm_note}")
            if snap.get("bpi") is None and snap.get("dist200") is None:
                errors.append(f"{ticker} tech bundle empty (bpi and sma200)")
        (ART / "fundamentals-dcf-trnfp-sber.json").write_text(
            __import__("json").dumps(dcf_checks, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        page.locator("#fundRankBody tr").first.click()
        page.wait_for_timeout(400)
        page.locator("#fundFilterMin").fill("0")
        page.locator('button[data-fund-sec="D"]').click()
        page.wait_for_timeout(800)
        if not page.locator("#fundCalcHost").inner_text().strip():
            errors.append("calc host empty")
        page.locator('button[data-fund-sec="C"]').click()
        page.wait_for_timeout(500)
        ticker_r = top10[0]["t"] if top10 else "SBER"
        page.evaluate("(t) => window.FundamentalsReport && FundamentalsReport.buildViewer(t)", ticker_r)
        page.locator('button[data-fund-sec="E"]').click()
        page.wait_for_timeout(600)
        if not page.locator("#fundReportHost .fr-deck").count():
            errors.append("report viewer empty")
            thumbs = page.locator("#fundReportHost .fr-thumb")
        else:
            slides = page.locator("#fundReportHost .fr-thumb").count()
            if slides != 17:
                errors.append(f"expected 17 slide thumbs, got {slides}")
            thumbs = page.locator("#fundReportHost .fr-thumb")
            if thumbs.count() >= 15:
                thumbs.nth(14).click()
                page.wait_for_timeout(300)
            slide15 = page.locator("#fundReportHost #frActiveSlide").inner_html(timeout=5000)
            if "fr-readout" not in slide15 and "fund-rowland" not in slide15:
                errors.append("slide 15 missing rowland chart/readout")
            if thumbs.count() >= 16:
                thumbs.nth(15).click()
                page.wait_for_timeout(300)
            slide16 = page.locator("#fundReportHost #frActiveSlide").inner_html(timeout=5000)
            if "fund-ps-floor" not in slide16 and "P/S" not in slide16:
                errors.append("slide 16 missing ps floor / sector block")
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

        page.locator('button[data-tab="bonds"]').click()
        page.wait_for_timeout(800)
        page.evaluate(
            """() => {
              const mk = (id, ytm, spread) => ({
                SECID: id,
                SHORTNAME: 'Флоатер ' + id,
                typeKey: 'float',
                type: 'Флоатер',
                EFFECTIVEYIELD: ytm,
                DURATION: 1.4,
                GSPREADBP: spread,
                ZSPREADBP: spread,
                NEXTCOUPON: '2026-08-15',
                FACEVALUE: 1000,
                PRICEPCT: 100,
                COUPONPERIOD: 182,
                VALTODAY_BLN: 2,
              });
              const bonds = [
                mk('FLT1', 17.2, 180),
                mk('FLT2', 18.4, 220),
                mk('FLT3', 16.5, 160),
                { ...mk('FIX1', 19.0, 300), typeKey: 'fixed', type: 'Простая' },
              ];
              const agent = window.BondAgent;
              agent.lastScan = { ok: true, bonds, filteredBonds: bonds, debug: false };
              agent.refreshBondViews();
            }"""
        )
        page.wait_for_timeout(400)
        if not page.locator(".ba-row--top-floater").count():
            errors.append("top floater row highlight missing")
        if page.locator("#baFloaterSummary").is_hidden():
            errors.append("floater summary bar hidden after scan")
        page.locator('button[data-ba-float-filter="floaters"]').click()
        page.wait_for_timeout(300)
        only_float = page.locator("#baBondBody tr").count()
        if only_float != 3:
            errors.append(f"floaters-only filter expected 3 rows got {only_float}")
        page.screenshot(path=str(ART / "bond-floater-highlight.png"), full_page=False)

        context.close()
        browser.close()

    if errors:
        print("FAIL", *errors, sep="\n")
        return 1
    print("ok fundamentals tab", shot)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())