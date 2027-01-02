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
  function num(v) {
    const n = typeof v === "number" ? v : parseFloat(String(v == null ? "" : v).replace(",", "."));
    return Number.isFinite(n) ? n : null;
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

  function techApi() {
    return global.FundamentalsTech || {};
  }

  function dcfUpside(ticker, row) {
    const T = techApi();
    const px = (T.lastClose || lastClose)(ticker);
    if (T.runDcf) return T.runDcf(row, {}, px);
    return { fair: null, upside: null };
  }

  function techBundle(ticker) {
    const T = techApi();
    const row = item(ticker) || {};
    if (T.techBundle) return T.techBundle(ticker, row);
    return { bpi: null, dist200: null, murphy: "—", sctr: null, kennedy: "—", rrg: "—", lamp: "—" };
  }

  function sectorStats(row) {
    if (!row || !row.sector) return {};
    return ((data().fundamentals || {}).sector_stats || {})[row.sector] || {};
  }

  function fmtBpi(v) {
    const T = techApi();
    const n = T.normalizeBpi ? T.normalizeBpi(v) : v;
    return fmtPct(n);
  }

  function dcfAtCbShift(row, ticker, shiftPp) {
    const T = techApi();
    const px = (T.lastClose || lastClose)(ticker);
    const baseOfz = num((row.dcf_inputs || {}).ofz10_pct) || num(data().kpi && data().kpi.ofz10 && data().kpi.ofz10.value) || 17;
    const prefs = { ofz10: baseOfz + shiftPp, risk_prem: 5.5 };
    if (T.runDcf) return T.runDcf(row, prefs, px);
    return { fair: null, upside: null };
  }

  function buildContraList(row) {
    const lines = [];
    const stats = sectorStats(row);
    const medNd = stats.nd_ebitda && stats.nd_ebitda.median;
    if (!row.is_bank && row.nd_ebitda != null && medNd != null && row.nd_ebitda > medNd * 1.15) {
      lines.push("ND/EBITDA выше медианы сектора (" + fmt(medNd, 1) + "×)");
    }
    if (row.blocks && row.blocks.debt < 45) lines.push("Слабый долговой блок скоринга");
    if ((row.blocks_filled || 0) < 4) lines.push("Неполная отчётность (" + (row.blocks_filled || 0) + "/5)");
    if (row.ni_bn != null && row.ni_bn < 0) lines.push("Убыток LTM");
    const tech = techBundle(row.ticker);
    if (tech.dist200 != null && tech.dist200 < -8) lines.push("Цена заметно ниже SMA200 — слабый тренд");
    if (lines.length === 0) lines.push("Существенных красных флагов по пакету нет — контролируйте макро и ликвидность");
    return lines;
  }

  function buildProList(row, dcf) {
    const lines = [];
    const stats = sectorStats(row);
    if (row.blocks && row.blocks.quality > 55) lines.push("Качество выше медианы сектора");
    if (stats.roe && stats.roe.median != null && row.roe != null && row.roe > stats.roe.median) {
      lines.push("ROE " + fmtPct(row.roe) + " выше медианы " + fmtPct(stats.roe.median));
    }
    if (dcf.upside != null && dcf.upside > 5) lines.push("DCF апсайд " + fmtPct(dcf.upside) + " к рынку");
    if ((row.blocks_filled || 0) >= 4) lines.push("Полная отчётность " + row.blocks_filled + "/5");
    if (lines.length === 0) lines.push("Баланс факторов нейтральный — опирайтесь на сектор и технику");
    return lines;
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
        kpiCard("Выручка", fmt(row.sales_bn) + " млрд ₽", "г/г " + fmtPct(row.rev_growth_pct)) +
        kpiCard("EBITDA", fmt(row.ebitda_bn) + " млрд ₽", "г/г " + fmtPct(row.ebitda_growth_pct)) +
        kpiCard("Чистая прибыль", fmt(row.ni_bn) + " млрд ₽", "г/г " + fmtPct(row.ni_growth_pct)) +
        kpiCard("ND/EBITDA", row.is_bank ? "банк." : fmt(row.nd_ebitda), "долговая нагрузка") +
        kpiCard("FCF (прокси)", fmt(row.fcf_proxy_bn) + " млрд ₽", "свободный поток") +
        kpiCard("Дивиденды", fmtPct(row.div_yield), "доходность LTM") +
        kpiCard("Капитализация", fmt(row.mcap_bn) + " млрд ₽", "рыночная") +
        kpiCard("Справедл. DCF", dcf.fair != null ? fmt(dcf.fair, 0) + " ₽" : "—", dcf.upside != null ? fmtPct(dcf.upside) + " к рынку" : "") +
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
    const stats0 = sectorStats(row);
    slides.push({
      title: "01 · Долг",
      html: '<div class="fr-slide-inner"><h2>01 · Долговая нагрузка</h2>' +
        kpiCard("ND/EBITDA", row.is_bank ? "н/п банк" : fmt(row.nd_ebitda), "компания") +
        kpiCard("Медиана ND/EBITDA", row.is_bank ? "—" : fmt(stats0.nd_ebitda && stats0.nd_ebitda.median, 1), "сектор") +
        kpiCard("ROE LTM", fmtPct(row.roe), "медиана " + fmtPct(stats0.roe && stats0.roe.median)) +
        kpiCard("Чистый долг", fmt(row.net_debt_bn) + " млрд", "LTM") +
        "</div>",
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

    const baseOfz = num((row.dcf_inputs || {}).ofz10_pct) || num(data().kpi && data().kpi.ofz10 && data().kpi.ofz10.value) || 17;
    const dcfBase = dcfAtCbShift(row, t, 0);
    const dcfOpt = dcfAtCbShift(row, t, -1);
    const dcfStress = dcfAtCbShift(row, t, 2);
    slides.push({
      title: "03 · Рынок",
      html: '<div class="fr-slide-inner"><h2>03 · Перспективы — сектор</h2><div class="fr-kpi-grid">' +
        kpiCard("BPI сектора", fmtBpi(tech.bpi), "ширина") +
        kpiCard("RRG", esc(String(tech.rrg)), "фаза") +
        kpiCard("SCTR", fmt(tech.sctr, 0), esc(String(tech.sctrVerdict || ""))) +
        kpiCard("Kennedy", esc(String(tech.kennedy)), "") +
        "</div><p class=\"fr-thesis\">Сектор " + esc(row.sector_label || "") + " · оценка ширины и относительной силы встроена в слайд 16.</p></div>",
    });
    slides.push({
      title: "03 · Ставка ЦБ",
      html: '<div class="fr-slide-inner"><h2>03 · Сценарии ставки и DCF</h2><table class="fr-scenario"><tr><th>Сценарий</th><th>ОФЗ 10Y</th><th>Цена DCF, ₽</th><th>Апсайд</th></tr>' +
        '<tr><td>База</td><td class="mono">' + fmt(baseOfz, 1) + "%</td><td class=\"mono\">" + (dcfBase.fair != null ? fmt(dcfBase.fair, 0) : "—") + '</td><td class="mono">' + fmtPct(dcfBase.upside) + "</td></tr>" +
        '<tr><td>Оптимист −1 п.п.</td><td class="mono">' + fmt(baseOfz - 1, 1) + "%</td><td class=\"mono\">" + (dcfOpt.fair != null ? fmt(dcfOpt.fair, 0) : "—") + '</td><td class="mono">' + fmtPct(dcfOpt.upside) + "</td></tr>" +
        '<tr><td>Стресс +2 п.п.</td><td class="mono">' + fmt(baseOfz + 2, 1) + "%</td><td class=\"mono\">" + (dcfStress.fair != null ? fmt(dcfStress.fair, 0) : "—") + '</td><td class="mono">' + fmtPct(dcfStress.upside) + "</td></tr></table></div>",
    });
    slides.push({
      title: "03 · Сценарии",
      html: '<div class="fr-slide-inner"><h2>03 · Сценарии долга</h2><p>ND/EBITDA сейчас ' +
        esc(row.is_bank ? "н/п" : fmt(row.nd_ebitda)) + " · дивдоходность " + fmtPct(row.div_yield) + "</p></div>",
    });

    const T = techApi();
    const readout = T.techReadoutHtml ? T.techReadoutHtml(t, row) : "";
    const rowland = T.rowlandChartSvg ? T.rowlandChartSvg(t, 140) : tech.chartSvg || "";
    slides.push({
      title: "15 · Техника",
      html:
        '<div class="fr-slide-inner fr-slide-tech"><h2>Технический график и импульс</h2>' +
        '<div class="fr-tech-split">' +
        '<div class="fr-tech-chart">' + rowland + "</div>" +
        '<div class="fr-tech-read"><h3>Как читать график и текущий сигнал</h3>' + readout + "</div></div></div>",
    });

    const psSvg = T.psFloorChartSvg ? T.psFloorChartSvg(t) : "";
    const sectorTxt = T.sectorStrengthHtml ? T.sectorStrengthHtml(t, row) : "";
    slides.push({
      title: "16 · P/S и сила",
      html:
        '<div class="fr-slide-inner"><h2>Относительная сила, P/S к полу и ширина сектора</h2>' +
        '<div class="fr-tech-split">' +
        '<div>' + psSvg + '<div class="fr-badge-grid">' +
        kpiCard("BPI сектора", fmtBpi(tech.bpi), "") +
        kpiCard("P/S", fmt(tech.ps, 2), "к полу") +
        kpiCard("RRG", esc(String(tech.rrg)), "") +
        kpiCard("Kennedy", esc(String(tech.kennedy)), "") +
        "</div></div>" +
        '<div class="fr-tech-read">' + sectorTxt + "</div></div></div>",
    });

    const pro = buildProList(row, dcf);
    const contra = buildContraList(row);
    slides.push({
      title: "17 · Выводы",
      html:
        '<div class="fr-slide-inner"><h2>Выводы, риски и дисклеймер</h2><div class="fr-cols"><div><h3>✓ За</h3><ul>' +
        pro.map((li) => "<li>" + esc(li) + "</li>").join("") +
        '</ul></div><div><h3>✕ Против и риски</h3><ul>' +
        contra.map((li) => "<li>" + esc(li) + "</li>").join("") +
        '</ul></div></div><p class="fr-disclaimer-inline"><strong>Не является индивидуальной инвестиционной рекомендацией (ИИР)</strong> · скоринг 0–100 по блокам качества, долга, оценки, роста и денежного потока.</p></div>',
    });

    while (slides.length < SLIDE_COUNT) {
      slides.push({ title: "—", html: "<div class=\"fr-slide-inner\"><p>—</p></div>" });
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
      '<button type="button" class="png-btn" id="frPdf">⤓ PDF</button>' +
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
    document.getElementById("frPptx").onclick = () => { downloadPptx(deckTicker); };
    const frPdf = document.getElementById("frPdf");
    if (frPdf) frPdf.onclick = () => { downloadPdf(deckTicker); };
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

  async function captureSlideImages(ticker) {
    if (!global.html2canvas) return [];
    mountViewer(ticker);
    const images = [];
    const pal = themePalette();
    for (let i = 0; i < deckSlides.length; i++) {
      deckIndex = i;
      renderStage();
      await new Promise((r) => setTimeout(r, 180));
      const el = document.getElementById("frActiveSlide");
      if (!el) continue;
      const canvas = await global.html2canvas(el, {
        backgroundColor: pal.bg,
        scale: 2,
        useCORS: true,
        logging: false,
      });
      images.push(canvas.toDataURL("image/png"));
    }
    return images;
  }

  async function downloadPptx(ticker) {
    const PptxGenJS = global.PptxGenJS || global.pptxgen;
    if (!PptxGenJS) return;
    const btn = document.getElementById("frPptx") || document.getElementById("btnFundPptx");
    const prev = btn ? btn.textContent : "";
    if (btn) btn.textContent = "⏳ PPTX…";
    try {
      const images = await captureSlideImages(ticker);
      if (!images.length) return;
      const pptx = new PptxGenJS();
      pptx.layout = "LAYOUT_16x9";
      images.forEach((data) => {
        const slide = pptx.addSlide();
        slide.addImage({ data: data, x: 0, y: 0, w: 10, h: 5.625 });
      });
      await pptx.writeFile({ fileName: "fund-report-" + ticker + ".pptx" });
    } finally {
      if (btn) btn.textContent = prev || "⤓ PPTX";
    }
  }

  async function downloadPdf(ticker) {
    const lib = global.jspdf && global.jspdf.jsPDF;
    if (!lib || !global.html2canvas) return;
    const btn = document.getElementById("frPdf") || document.getElementById("btnFundPdf");
    const prev = btn ? btn.textContent : "";
    if (btn) btn.textContent = "⏳ PDF…";
    try {
      const images = await captureSlideImages(ticker);
      if (!images.length) return;
      const pdf = new lib({ orientation: "landscape", unit: "px", format: [1920, 1080] });
      images.forEach((data, idx) => {
        if (idx > 0) pdf.addPage([1920, 1080], "landscape");
        pdf.addImage(data, "PNG", 0, 0, 1920, 1080, undefined, "FAST");
      });
      pdf.save("fund-report-" + ticker + ".pdf");
    } finally {
      if (btn) btn.textContent = prev || "⤓ PDF";
    }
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
    downloadPdf,
    downloadPngSlides,
    captureSlideImages,
  };
})(typeof window !== "undefined" ? window : globalThis);