/**
 * 17-слайдовый отчёт «Фундаментал» — вьювер 16:9, PPTX, PNG.
 */
(function (global) {
  "use strict";

  const SLIDE_COUNT = 17;
  let deckTicker = "";
  let deckSlides = [];
  let deckIndex = 0;

  function data() {
    return global.DATA || {};
  }
  function item(ticker) {
    return ((data().fundamentals || {}).items || {})[String(ticker || "").toUpperCase()] || null;
  }
  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, (ch) => ({
      "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
    }[ch]));
  }
  function fmt(v, d) {
    if (v == null || !Number.isFinite(v)) return "—";
    return Number(v).toFixed(d == null ? 1 : d).replace(".", ",");
  }
  function fmtPct(v) {
    return v == null || !Number.isFinite(v) ? "—" : fmt(v, 1) + "%";
  }
  function lastClose(ticker) {
    const bars = (((data().candles || {}).bars) || {})[ticker] || [];
    if (!bars.length) return null;
    const c = bars[bars.length - 1].close;
    return typeof c === "number" ? c : parseFloat(c);
  }
  function themePalette() {
    const t = document.documentElement.getAttribute("data-theme") || "gann";
    if (t === "archive") {
      return { bg: "#f4e8d8", ink: "#3d2e1f", accent: "#8a5a12", card: "#ebe0cf", warn: "#a63a26" };
    }
    if (t === "dark") {
      return { bg: "#1a1d24", ink: "#e8e6e1", accent: "#6aa8ff", card: "#252a34", warn: "#ff6b6b" };
    }
    return { bg: "#fffef5", ink: "#2a2824", accent: "#1d3e6e", card: "#f3f0e6", warn: "#a62e2e" };
  }
  function chip(txt) {
    return '<span class="fr-chip">' + esc(txt) + "</span>";
  }
  function kpiCard(label, value, sub) {
    return (
      '<div class="fr-kpi"><div class="fr-kpi-label">' + esc(label) +
      '</div><div class="fr-kpi-value mono">' + esc(value) +
      '</div><div class="fr-kpi-sub">' + esc(sub || "") + "</div></div>"
    );
  }
  function barRow(label, val, maxVal) {
    const w = maxVal > 0 && val != null ? Math.min(100, (val / maxVal) * 100) : 0;
    return (
      '<div class="fr-bar-row"><span class="fr-bar-label">' + esc(label) +
      '</span><div class="fr-bar-track"><span class="fr-bar-fill" style="width:' + w + '%"></span></div><span class="fr-bar-num mono">' +
      esc(fmt(val, 1)) + "</span></div>"
    );
  }
  function effectBoxFixed(text) {
    return '<div class="fr-effect"><span class="fr-effect-tag">ЭФФЕКТ</span> ' + esc(text) + "</div>";
  }
  function warnBoxFixed(text) {
    return '<div class="fr-warn"><span>⚠</span> ' + esc(text) + "</div>";
  }

  function dcfUpside(ticker, row) {
    const price = lastClose(ticker);
    const inp = row.dcf_inputs || {};
    const fcf = inp.fcf_bn;
    const ofz = inp.ofz10_pct || 17;
    const wacc = ofz + (inp.risk_premium_pct || 5.5);
    const g1 = 8;
    const gTerm = 3;
    if (!fcf || fcf <= 0 || !price || wacc <= gTerm) return { fair: null, upside: null };
    const mcap = row.mcap_bn;
    let cf = fcf;
    let pv = 0;
    for (let y = 1; y <= 5; y++) {
      cf *= 1 + g1 / 100;
      pv += cf / Math.pow(1 + wacc / 100, y);
    }
    const tv = (cf * (1 + gTerm / 100)) / (wacc / 100 - gTerm / 100);
    const ev = pv + tv / Math.pow(1 + wacc / 100, 5);
    const nd = row.net_debt_bn || 0;
    const equity = ev - nd;
    const shares = mcap && price ? (mcap * 1e9 / price) / 1e9 : null;
    const fair = shares && shares > 0 ? equity / shares : null;
    const upside = fair != null ? ((fair / price - 1) * 100) : null;
    return { fair, upside, wacc };
  }

  function techBundle(ticker) {
    const row = item(ticker) || {};
    const sec = row.sector;
    const rawGallery = (data().indicesStocks || {}).gallery;
    const scan = Array.isArray(rawGallery)
      ? rawGallery
      : Object.values(rawGallery || {});
    const stock =
      scan.find((r) => r && String(r.ticker || r.id || "").toUpperCase() === ticker) || {};
    const psRow = (data().ps_screener || []).find((r) => String(r.ticker || "").toUpperCase() === ticker);
    const sctr = (((data().rrg || {}).sctr || {}).tickers || {})[ticker] || {};
    const bpiSec = (((data().bullishPercent || {}).sectors || {})[sec]) || {};
    const lamp = (((data().breadthPack || {}).tickers || {})[ticker]) || {};
    const rrgT = (((data().rrg || {}).tickers || {})[ticker]) || {};
    return {
      bpi: bpiSec.pct != null ? bpiSec.pct : bpiSec.value,
      dist200: stock.dist_sma200,
      ps: psRow && psRow.ps,
      murphy: stock.vs_ma200 || stock.bias,
      sctr: sctr.score != null ? sctr.score : sctr.rank,
      kennedy: stock.kennedy || "—",
      rrg: rrgT.phase || rrgT.quadrant || "—",
      lamp: lamp.lamp || "—",
    };
  }

  function buildDeck(ticker) {
    const t = String(ticker || "").toUpperCase();
    const row = item(t);
    if (!row) return null;
    const pal = themePalette();
    const built = data().built_at_label || "";
    const dcf = dcfUpside(t, row);
    const tech = techBundle(t);
    const hist = row.history_annual || [];
    const maxRev = Math.max.apply(null, hist.map((h) => h.revenue_bn || 0).concat([1]));
    const chips = ["Резюме", "01 Цифры", "02 Итоги", "03 Перспективы", "Техника", "Риски"];

    const slides = [];

    slides.push({
      title: "Обложка",
      html:
        '<div class="fr-slide-inner fr-cover" style="--fr-bg:' + pal.bg + ";--fr-ink:" + pal.ink + ";--fr-accent:" + pal.accent + '">' +
        '<h1 class="fr-cover-title">' + esc(row.name) + "</h1>" +
        '<p class="fr-cover-meta mono">' + esc(t) + " · " + esc(row.sector_label || row.sector) + " · эшелон " + esc(row.tier) + "</p>" +
        '<p class="fr-cover-score">Балл <strong class="mono">' + esc(fmt(row.total)) +
        '</strong> · грейд <span class="grade-chip grade-' + esc(row.grade) + '">' + esc(row.grade) + "</span></p>" +
        '<p class="fr-cover-date">' + esc(built) + " · срез LTM</p>" +
        '<div class="fr-chips">' + chips.map(chip).join("") + "</div></div>",
    });

    slides.push({
      title: "РЕЗЮМЕ",
      html:
        '<div class="fr-slide-inner" style="--fr-bg:' + pal.card + '">' +
        '<h2>РЕЗЮМЕ</h2><div class="fr-kpi-grid">' +
        kpiCard("Выручка LTM", fmt(row.sales_bn) + " млрд", "Smart-Lab / P/S") +
        kpiCard("EBITDA", fmt(row.ebitda_bn) + " млрд", "LTM") +
        kpiCard("EBITDA-маржа", fmtPct(row.ebitda_margin), "операционная") +
        kpiCard("ND/EBITDA", row.is_bank ? "банк." : fmt(row.nd_ebitda), "долговая") +
        kpiCard("FCF (оценка)", fmt(row.fcf_proxy_bn) + " млрд", "прокси") +
        kpiCard("DCF апсайд", dcf.upside != null ? fmtPct(dcf.upside) : "—", "к рынку") +
        "</div><p class=\"fr-thesis\"><strong>Тезис:</strong> грейд " + esc(row.grade) +
        ", полнота блоков " + esc(String(row.blocks_filled || "—")) + "/5. " +
        esc(row.sector_label || "") + ".</p></div>",
    });

    slides.push({
      title: "01 · Масштаб",
      html: '<div class="fr-slide-inner"><h2>01 · Компания в цифрах — масштаб</h2>' +
        (hist.length ? hist.map((h) => barRow(String(h.year || ""), h.revenue_bn, maxRev)).join("") : "<p>нет данных</p>") +
        "</div>",
    });
    slides.push({
      title: "01 · Рентабельность",
      html: '<div class="fr-slide-inner"><h2>01 · Рентабельность</h2>' +
        kpiCard("EBITDA-маржа", fmtPct(row.ebitda_margin), "LTM") +
        kpiCard("Чистая маржа", fmtPct(row.net_margin), "LTM") +
        kpiCard("ROE", fmtPct(row.roe), "") +
        "</div>",
    });
    slides.push({
      title: "01 · Операции",
      html: '<div class="fr-slide-inner"><h2>01 · Операционные итоги</h2><table class="fr-mini"><tr><th>ЧП LTM</th><td class="mono">' +
        esc(fmt(row.ni_bn)) + '</td></tr><tr><th>Чистый долг</th><td class="mono">' + esc(fmt(row.net_debt_bn)) +
        "</td></tr></table></div>",
    });
    slides.push({
      title: "01 · Бизнес-модель",
      html: '<div class="fr-slide-inner"><h2>01 · Бизнес-модель</h2>' +
        effectBoxFixed("Маржинальность и рыночная доля определяют устойчивость FCF.") +
        effectBoxFixed("Дивидендная политика — через payout и FCF yield.") +
        '<p class="hint">Сектор: ' + esc(row.sector_label || "—") + "</p></div>",
    });
    slides.push({
      title: "01 · Долг",
      html: '<div class="fr-slide-inner"><h2>01 · Долговая нагрузка</h2>' +
        kpiCard("ND/EBITDA", row.is_bank ? "н/п банк" : fmt(row.nd_ebitda), "компания") +
        kpiCard("Чистый долг", fmt(row.net_debt_bn) + " млрд", "LTM") +
        '<p class="hint">Медиана сектора — см. вкладку «Пиры».</p></div>',
    });

    slides.push({
      title: "02 · Сектор",
      html: '<div class="fr-slide-inner"><h2>02 · Итоги года — контекст сектора</h2><div class="fr-quad">' +
        kpiCard("Сектор", row.sector_label || row.sector, "") +
        kpiCard("P/E", fmt(row.pe), "LTM") +
        kpiCard("EV/EBITDA", fmt(row.ev_ebitda), "") +
        kpiCard("P/S", fmt(row.ps, 2), "") +
        "</div></div>",
    });
    slides.push({
      title: "02 · Финансы",
      html: '<div class="fr-slide-inner"><h2>02 · Финансы LTM / история</h2>' +
        (hist.length ? barRow("EBITDA " + (hist[hist.length - 1].year || ""), hist[hist.length - 1].ebitda_bn, row.ebitda_bn || 1) : "") +
        '<p class="fr-thesis">Финмеханика: выручка → EBITDA → FCF (прокси ' + esc(fmt(row.fcf_proxy_bn)) + " млрд).</p></div>",
    });
    slides.push({
      title: "02 · События",
      html: '<div class="fr-slide-inner"><h2>02 · События и риски</h2>' +
        warnBoxFixed("Ставка ЦБ и кривая ОФЗ влияют на дисконт DCF и мультипликаторы.") +
        warnBoxFixed("Данные LTM — срез Smart-Lab; кварталы могут быть неполными.") +
        "</div>",
    });
    slides.push({
      title: "02 · Механика",
      html: '<div class="fr-slide-inner"><h2>02 · Финансовая механика</h2><p>Рост выручки г/г: ' +
        fmtPct(row.rev_growth_pct) + " · EBITDA г/г: " + fmtPct(row.ebitda_growth_pct) + "</p></div>",
    });

    slides.push({
      title: "03 · Рынок",
      html: '<div class="fr-slide-inner"><h2>03 · Перспективы — сектор</h2><p>Траектория сектора ' +
        esc(row.sector_label || "") + " на год+1 — по макро-пульсу и ширине (см. терминал).</p></div>",
    });
    slides.push({
      title: "03 · Дивиденды",
      html: '<div class="fr-slide-inner"><h2>03 · Дивиденды и долг</h2><table class="fr-scenario"><tr><th>Сценарий</th><th>Ставка</th><th>Комментарий</th></tr>' +
        '<tr><td>База</td><td class="mono">' + fmt((data().kpi || {}).ofz10 && data().kpi.ofz10.value) + '%</td><td>текущая КБД</td></tr>' +
        '<tr><td>Оптимист</td><td class="mono">-1 п.п.</td><td>мультипликаторы ↑</td></tr>' +
        '<tr><td>Стресс</td><td class="mono">+2 п.п.</td><td>DCF ↓</td></tr></table></div>',
    });
    slides.push({
      title: "03 · Сценарии",
      html: '<div class="fr-slide-inner"><h2>03 · Сценарии долга</h2><p>ND/EBITDA сейчас ' +
        esc(row.is_bank ? "н/п" : fmt(row.nd_ebitda)) + " · дивдоходность " + fmtPct(row.div_yield) + "</p></div>",
    });

    slides.push({
      title: "Техника",
      html:
        '<div class="fr-slide-inner"><h2>Техника и сектор из терминала</h2><div class="fr-badge-grid">' +
        kpiCard("BPI сектора", fmtPct(tech.bpi), "") +
        kpiCard("SMA200", fmtPct(tech.dist200), "dist") +
        kpiCard("P/S", fmt(tech.ps, 2), "к полу ряда") +
        kpiCard("Murphy / MA200", esc(String(tech.murphy || "—")), "") +
        kpiCard("SCTR", fmt(tech.sctr, 0), "") +
        kpiCard("Kennedy", esc(String(tech.kennedy)), "") +
        kpiCard("RRG", esc(String(tech.rrg)), "") +
        kpiCard("СВЕТОФОР", esc(String(tech.lamp)), "") +
        "</div></div>",
    });

    slides.push({
      title: "Выводы",
      html: '<div class="fr-slide-inner"><h2>За / Против</h2><div class="fr-cols"><div><h3>За</h3><ul>' +
        (row.blocks && row.blocks.quality > 55 ? "<li>Качество выше медианы</li>" : "<li>—</li>") +
        (dcf.upside > 0 ? "<li>DCF апсайд к рынку</li>" : "") +
        '</ul></div><div><h3>Против</h3><ul><li>Полнота данных ' + esc(String(row.blocks_filled)) + "/5</li>" +
        (row.blocks && row.blocks.debt < 45 ? "<li>Долговой блок слабый</li>" : "") +
        "</ul></div></div></div>",
    });

    slides.push({
      title: "Дисклеймер",
      html:
        '<div class="fr-slide-inner fr-disclaimer"><h2>Методология</h2><p>Скоринг 0–100: качество, долг, оценка, рост, денежный поток. ' +
        "Пустые блоки → 45 баллов, штраф полноты.</p><p><strong>Не является индивидуальной инвестиционной рекомендацией (ИИР).</strong></p></div>",
    });

    while (slides.length < SLIDE_COUNT) {
      slides.push({ title: "Доп.", html: "<div class=\"fr-slide-inner\"><p>—</p></div>" });
    }
    return slides.slice(0, SLIDE_COUNT);
  }

  function renderStage() {
    const stage = document.getElementById("frStage");
    const counter = document.getElementById("frCounter");
    if (!stage || !deckSlides.length) return;
    const slide = deckSlides[deckIndex];
    stage.innerHTML = '<div class="fr-slide-card" id="frActiveSlide">' + slide.html + "</div>";
    if (counter) counter.textContent = deckIndex + 1 + " / " + deckSlides.length;
    document.querySelectorAll(".fr-thumb").forEach((el, i) => {
      el.classList.toggle("active", i === deckIndex);
    });
  }

  function mountViewer(ticker) {
    const host = document.getElementById("fundReportHost");
    deckTicker = String(ticker || "").toUpperCase();
    deckSlides = buildDeck(deckTicker) || [];
    deckIndex = 0;
    if (!host) return;
    if (!deckSlides.length) {
      host.innerHTML = "<p>Данных по тикеру нет.</p>";
      return;
    }
    const thumbs = deckSlides
      .map(
        (s, i) =>
          '<button type="button" class="fr-thumb' + (i === 0 ? " active" : "") + '" data-idx="' + i + '">' +
          esc(s.title) + "</button>"
      )
      .join("");
    host.innerHTML =
      '<div class="fr-deck" id="frDeck">' +
      '<div class="fr-toolbar">' +
      '<button type="button" id="frPrev" aria-label="Назад">←</button>' +
      '<span id="frCounter">1 / ' + deckSlides.length + "</span>" +
      '<button type="button" id="frNext" aria-label="Вперёд">→</button>' +
      '<button type="button" class="png-btn" id="frPptx">⤓ PPTX</button>' +
      '<button type="button" class="png-btn" id="frPng">📷 PNG</button>' +
      "</div>" +
      '<div class="fr-stage" id="frStage"></div>' +
      '<div class="fr-thumbs" id="frThumbs">' + thumbs + "</div>" +
      "</div>";
    renderStage();
    const btn = document.querySelector('[data-fund-sec="E"]');
    if (btn) btn.click();
    document.getElementById("frPrev").onclick = () => {
      deckIndex = Math.max(0, deckIndex - 1);
      renderStage();
    };
    document.getElementById("frNext").onclick = () => {
      deckIndex = Math.min(deckSlides.length - 1, deckIndex + 1);
      renderStage();
    };
    document.getElementById("frPptx").onclick = () => downloadPptx(deckTicker);
    document.getElementById("frPng").onclick = () => downloadPngSlides(deckTicker);
    document.getElementById("frThumbs").onclick = (ev) => {
      const b = ev.target.closest(".fr-thumb");
      if (!b) return;
      deckIndex = parseInt(b.getAttribute("data-idx"), 10) || 0;
      renderStage();
    };
    if (!host.dataset.keyWired) {
      host.dataset.keyWired = "1";
      document.addEventListener("keydown", (ev) => {
        if (!document.getElementById("frDeck")) return;
        if (ev.key === "ArrowLeft") document.getElementById("frPrev") && document.getElementById("frPrev").click();
        if (ev.key === "ArrowRight") document.getElementById("frNext") && document.getElementById("frNext").click();
      });
    }
  }

  function downloadPptx(ticker) {
    const PptxGenJS = global.PptxGenJS || global.pptxgen;
    const slides = buildDeck(ticker);
    if (!PptxGenJS || !slides.length) return;
    const pal = themePalette();
    const pptx = new PptxGenJS();
    pptx.layout = "LAYOUT_16x9";
    slides.forEach((s) => {
      const slide = pptx.addSlide();
      slide.background = { color: pal.bg.replace("#", "") };
      slide.addText(s.title, { x: 0.4, y: 0.25, w: 9, h: 0.6, fontSize: 20, bold: true, color: pal.ink.replace("#", "") });
      slide.addText(s.html.replace(/<[^>]+>/g, " ").replace(/\s+/g, " ").trim().slice(0, 900), {
        x: 0.4, y: 1, w: 9, h: 4.8, fontSize: 11, color: pal.ink.replace("#", ""),
      });
      slide.addText("Не является ИИР · 39-ФЗ", { x: 0.4, y: 5.2, w: 9, h: 0.3, fontSize: 8 });
    });
    pptx.writeFile({ fileName: "fund-report-" + ticker + ".pptx" });
  }

  async function downloadPngSlides(ticker) {
    if (!global.html2canvas) return;
    mountViewer(ticker);
    const zipName = "fund-slides-" + ticker;
    for (let i = 0; i < deckSlides.length; i++) {
      deckIndex = i;
      renderStage();
      await new Promise((r) => setTimeout(r, 120));
      const el = document.getElementById("frActiveSlide");
      if (!el) continue;
      const canvas = await global.html2canvas(el, { backgroundColor: themePalette().bg, scale: 2 });
      const a = document.createElement("a");
      a.download = zipName + "-slide" + String(i + 1).padStart(2, "0") + ".png";
      a.href = canvas.toDataURL("image/png");
      a.click();
      await new Promise((r) => setTimeout(r, 80));
    }
  }

  global.FundamentalsReport = {
    buildDeck,
    mountViewer,
    buildViewer: mountViewer,
    downloadPptx,
    downloadPngSlides,
  };
})(typeof window !== "undefined" ? window : globalThis);