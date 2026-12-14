/* Кредит vs акции — рендер вкладки из DATA.creditEquity */
(function () {
  "use strict";

  function escapeHtml(s) {
    return String(s == null ? "" : s)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function fmtNum(v, digits) {
    if (v == null || Number.isNaN(Number(v))) return "—";
    return Number(v).toFixed(digits == null ? 2 : digits);
  }

  function vsClass(label) {
    if (!label) return "";
    if (String(label).indexOf("выше") >= 0) return "above";
    if (String(label).indexOf("ниже") >= 0) return "below";
    return "";
  }

  function renderSnapshot(rows) {
    const body = (rows || [])
      .map(function (r) {
        const cls = vsClass(r.vs_sma);
        return (
          "<tr>" +
          "<td>" +
          escapeHtml(r.label) +
          "</td>" +
          '<td class="num">' +
          fmtNum(r.last, 2) +
          "</td>" +
          '<td class="num">' +
          fmtNum(r.sma, 2) +
          "</td>" +
          "<td>" +
          escapeHtml(r.sma_name || "SMA") +
          "</td>" +
          '<td class="' +
          cls +
          '">' +
          escapeHtml(r.vs_sma || "—") +
          "</td>" +
          "<td>" +
          escapeHtml(r.trend || "—") +
          "</td>" +
          "<td><strong>" +
          escapeHtml(r.phase || "—") +
          "</strong></td>" +
          "</tr>"
        );
      })
      .join("");
    return (
      '<table class="ce-snapshot" aria-label="Снимок кредит vs акции">' +
      "<thead><tr>" +
      "<th>Ряд</th><th>Last</th><th>SMA</th><th>Окно</th><th>vs SMA</th><th>Тренд</th><th>Вывод</th>" +
      "</tr></thead><tbody>" +
      body +
      "</tbody></table>"
    );
  }

  function renderGuide(c) {
    return (
      '<div class="ce-guide">' +
      '<div class="ce-guide-row"><span class="ce-guide-k">Что смотреть</span><span>' +
      escapeHtml(c.look || "—") +
      "</span></div>" +
      '<div class="ce-guide-row ce-guide-bias"><span class="ce-guide-k">Куда смотреть (сегмент)</span><span>' +
      escapeHtml(c.bias || "—") +
      "</span></div>" +
      '<div class="ce-guide-row ce-guide-avoid"><span class="ce-guide-k">Чего не делать</span><span>' +
      escapeHtml(c.avoid || "—") +
      "</span></div>" +
      "</div>"
    );
  }

  function renderCharts(charts) {
    return (charts || [])
      .map(function (c) {
        const levels = c.levels || null;
        const levelsHtml = levels
          ? '<div class="ce-levels">' +
            "<div><strong>Risk OFF</strong> ниже ~" +
            fmtNum(levels.risk_off_below) +
            " — продолжение снижения риска-аппетита</div>" +
            "<div><strong>Risk ON</strong> выше ~" +
            fmtNum(levels.risk_on_above) +
            " — возврат готовности к риску</div>" +
            "</div>"
          : "";
        const storyHtml = c.author_story
          ? '<p class="ce-author-story"><strong>Вывод как в разборе JNK.</strong> ' +
            escapeHtml(c.author_story) +
            "</p>"
          : "";
        const modeBadge = c.mode
          ? '<span class="ce-mode-badge" data-mode="' +
            escapeHtml(c.mode) +
            '">' +
            escapeHtml(c.mode_title || c.mode) +
            "</span>"
          : "";
        return (
          '<article class="ce-chart-block" id="ce-chart-' +
          escapeHtml(c.id) +
          '">' +
          '<div class="ce-chart-head"><h3>' +
          escapeHtml(c.title || "") +
          "</h3>" +
          modeBadge +
          "</div>" +
          '<p class="ce-conclusion">Вывод панели: ' +
          escapeHtml(c.conclusion || "—") +
          "</p>" +
          '<div class="ce-chart-host">' +
          (c.svg || "") +
          "</div>" +
          levelsHtml +
          storyHtml +
          '<p class="ce-plain"><strong>Простыми словами.</strong> ' +
          escapeHtml(c.plain || "") +
          "</p>" +
          renderGuide(c) +
          "</article>"
        );
      })
      .join("");
  }

  function mount() {
    const root = document.getElementById("ceRoot");
    if (!root) return;
    const pageData =
      (typeof DATA !== "undefined" && DATA) ||
      (typeof window !== "undefined" && window.DATA) ||
      null;
    const data = (pageData && pageData.creditEquity) || null;
    if (!data) {
      root.innerHTML =
        '<p class="hint">Нет данных «Кредит vs акции». Пересоберите дашборд.</p>';
      return;
    }

    const v = data.verdict || {};
    const rules = (data.reading_rules || [])
      .map(function (r) {
        return "<li>" + escapeHtml(r) + "</li>";
      })
      .join("");

    root.innerHTML =
      '<div class="ce-verdict" data-code="' +
      escapeHtml(v.code || "mixed") +
      '">' +
      '<div class="ce-verdict-code">Вердикт сейчас</div>' +
      "<h3>" +
      escapeHtml(v.title || "—") +
      "</h3>" +
      "<p>" +
      escapeHtml(v.text || "") +
      "</p>" +
      (v.now_do
        ? '<p class="ce-now-do"><strong>Сейчас по сегментам:</strong> ' +
          escapeHtml(v.now_do) +
          "</p>"
        : "") +
      (v.junk_story
        ? '<p class="ce-junk-story"><strong>Индикатор ВДО (как JNK):</strong> ' +
          escapeHtml(v.junk_story) +
          "</p>"
        : "") +
      "</div>" +
      '<div class="ce-meta-bar">' +
      "<span>Срез: <b>" +
      escapeHtml(data.as_of || "—") +
      "</b></span>" +
      "<span>" +
      escapeHtml(data.source || "MOEX ISS") +
      "</span>" +
      "<span>Прокси: RGBITR/RUCBHYTR · RGBITR/RUCBTRNS · junk=RUCBHYTR</span>" +
      "</div>" +
      '<ol class="ce-rules">' +
      rules +
      "</ol>" +
      '<div class="ce-snapshot-wrap">' +
      renderSnapshot(data.snapshot) +
      "</div>" +
      renderCharts(data.charts) +
      '<p class="ce-disclaimer">' +
      escapeHtml(data.disclaimer || "Не является ИИР.") +
      "</p>";
    if (window.SvgLupa && typeof window.SvgLupa.scan === "function") {
      window.SvgLupa.scan(root);
    }
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", mount);
  } else {
    mount();
  }
})();
