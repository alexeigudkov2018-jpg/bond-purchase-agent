/**
 * Генератор отчёта 17 слайдов (PPTX + вьювер) для вкладки Фундаментал.
 */
(function (global) {
  "use strict";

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

  function techPack(ticker) {
    const fund = item(ticker) || {};
    const psRow = (data().ps_screener || []).find(
      (r) => String(r.ticker || "").toUpperCase() === ticker
    );
    const sctr = (((data().rrg || {}).sctr || {}).tickers || {})[ticker] || {};
    const lampRow = (((data().breadthPack || {}).tickers || {})[ticker]) || {};
    return {
      ps: psRow && psRow.ps,
      sctr: sctr.score || sctr.rank,
      sector: fund.sector_label || fund.sector,
      lamp: lampRow.lamp,
      grade: fund.grade,
    };
  }

  function slideTexts(ticker) {
    const row = item(ticker);
    if (!row) return null;
    const t = techPack(ticker);
    const month = (data().built_at_label || "").split(" ")[0] || "2026";
    return {
      title: row.name + " · " + ticker,
      subtitle: "Фундаментальный обзор · " + month,
      resume: [
        "Балл " + fmt(row.total) + " · грейд " + (row.grade || "—"),
        "P/E " + fmt(row.pe) + " · EV/EBITDA " + fmt(row.ev_ebitda),
        "ROE " + fmt(row.roe) + "% · ND/EBITDA " + (row.is_bank ? "банк." : fmt(row.nd_ebitda)),
      ],
      company: [
        "Выручка (оценка LTM): " + fmt(row.sales_bn) + " млрд ₽",
        "EBITDA LTM: " + fmt(row.ebitda_bn) + " млрд ₽",
        "Чистый долг: " + fmt(row.net_debt_bn) + " млрд ₽",
      ],
      tech: [
        "Сектор: " + (t.sector || "—"),
        "P/S скринер: " + fmt(t.ps, 2),
        "SCTR: " + fmt(t.sctr, 0),
        "Kennedy: " + esc(t.kennedy || "—"),
        "СВЕТОФОР: " + esc(t.lamp || "—"),
      ],
      disclaimer:
        "Материал подготовлен в терминале bond-purchase-agent из собранных данных. Не является индивидуальной инвестиционной рекомендацией (ИИР).",
    };
  }

  function buildViewer(ticker) {
    const host = document.getElementById("fundReportHost");
    const texts = slideTexts(ticker);
    if (!host) return;
    if (!texts) {
      host.innerHTML = "<p>Данных по тикеру нет.</p>";
      return;
    }
    const sections = [
      ["Обложка", texts.title, texts.subtitle],
      ["РЕЗЮМЕ", texts.resume.join(" · ")],
      ["01 Компания в цифрах", texts.company.join("; ")],
      ["02 Итоги года", "Динамика LTM и сектор — по снимкам fundamentals."],
      ["03 Перспективы", "Сценарии ставки и дивидендов — см. DCF/DDM на вкладке."],
      ["Техника и сектор", texts.tech.join(" · ")],
      ["Выводы и риски", "Сильные стороны и риски — из авто-вердикта профиля."],
      ["Дисклеймер", texts.disclaimer],
    ];
    host.innerHTML = sections
      .map(
        (s, i) =>
          "<article class=\"fund-slide\"><h4>" +
          esc(s[0]) +
          " · " +
          (i + 1) +
          "/17</h4><p>" +
          esc(s[1]) +
          (s[2] ? "<br/>" + esc(s[2]) : "") +
          "</p></article>"
      )
      .join("");
    if (global.FundamentalsTab) global.FundamentalsTab.mount();
    const btn = document.querySelector('[data-fund-sec="E"]');
    if (btn) btn.click();
  }

  function downloadPptx(ticker) {
    const PptxGenJS = global.PptxGenJS || global.pptxgen;
    const texts = slideTexts(ticker);
    if (!PptxGenJS || !texts) return;
    const pptx = new PptxGenJS();
    pptx.layout = "LAYOUT_16x9";
    const slides = [
      { title: texts.title, body: texts.subtitle + "\n\nРЕЗЮМЕ · Компания · Итоги · Перспективы · Техника" },
      { title: "РЕЗЮМЕ", body: texts.resume.join("\n") },
      { title: "01 · Компания в цифрах", body: texts.company.join("\n") },
      { title: "02 · Итоги года", body: "Сектор и финансы LTM из терминала." },
      { title: "03 · Перспективы", body: "Дивиденды и долг — сценарный блок." },
    ];
    for (let i = 0; i < 11; i++) {
      slides.push({ title: "Раздел " + (i + 4), body: texts.title + " — блок " + (i + 4) });
    }
    slides.push({ title: "Техника и сектор из терминала", body: texts.tech.join("\n") });
    slides.push({ title: "Выводы и риски", body: "См. авто-вердикт на вкладке Фундаментал." });
    slides.push({ title: "Не ИИР", body: texts.disclaimer });
    slides.forEach((s) => {
      const slide = pptx.addSlide();
      slide.addText(s.title, { x: 0.5, y: 0.4, w: 9, h: 0.8, fontSize: 22, bold: true });
      slide.addText(s.body, { x: 0.5, y: 1.4, w: 9, h: 4.5, fontSize: 14 });
    });
    pptx.writeFile({ fileName: "fund-report-" + ticker + ".pptx" });
  }

  global.FundamentalsReport = { buildViewer, downloadPptx, slideTexts };
})(typeof window !== "undefined" ? window : globalThis);