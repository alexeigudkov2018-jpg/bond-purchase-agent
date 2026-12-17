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
        const chartId = r.id ? String(r.id) : "";
        const rowAttrs = chartId
          ? ' class="ce-snap-row" data-ce-chart="' +
            escapeHtml(chartId) +
            '" tabindex="0" title="К графику ' +
            escapeHtml(r.label || chartId) +
            '"'
          : "";
        return (
          "<tr" +
          rowAttrs +
          ">" +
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
    if (!c.look && !c.bias && !c.avoid) return "";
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

  function renderChartMemo(c) {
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
    const plainHtml = c.plain
      ? '<p class="ce-plain"><strong>Простыми словами.</strong> ' +
        escapeHtml(c.plain) +
        "</p>"
      : "";
    const guideHtml = renderGuide(c);
    if (!levelsHtml && !storyHtml && !plainHtml && !guideHtml) return "";
    return (
      '<details class="ce-howto">' +
      "<summary>? Памятка</summary>" +
      levelsHtml +
      storyHtml +
      plainHtml +
      guideHtml +
      "</details>"
    );
  }

  function renderCharts(charts) {
    return (charts || [])
      .map(function (c) {
        const modeBadge = c.mode
          ? '<span class="ce-mode-badge" data-mode="' +
            escapeHtml(c.mode) +
            '">' +
            escapeHtml(c.mode_title || c.mode) +
            "</span>"
          : "";
        const verdict =
          c.verdict ||
          (c.conclusion ? "Вывод: " + c.conclusion : "");
        return (
          '<article class="ce-chart-block" id="ce-chart-' +
          escapeHtml(c.id) +
          '">' +
          '<div class="ce-chart-head"><h3>' +
          escapeHtml(c.title || "") +
          "</h3>" +
          modeBadge +
          "</div>" +
          '<div class="ce-chart-host">' +
          (c.svg || "") +
          "</div>" +
          (verdict ? '<p class="ce-verdict-line">' + escapeHtml(verdict) + "</p>" : "") +
          renderChartMemo(c) +
          "</article>"
        );
      })
      .join("");
  }

  function renderTopMemo(rules, junkStory) {
    const rulesHtml = (rules || []).length
      ? "<ol class=\"ce-rules\">" +
        rules.map(function (r) {
          return "<li>" + escapeHtml(r) + "</li>";
        }).join("") +
        "</ol>"
      : "";
    const junkHtml = junkStory
      ? '<p class="ce-junk-story"><strong>Индикатор ВДО (как JNK):</strong> ' +
        escapeHtml(junkStory) +
        "</p>"
      : "";
    if (!rulesHtml && !junkHtml) return "";
    return (
      '<details class="ce-howto ce-howto--top">' +
      "<summary>? Памятка</summary>" +
      rulesHtml +
      junkHtml +
      "</details>"
    );
  }

  function scrollToChart(chartId) {
    if (!chartId) return;
    const el = document.getElementById("ce-chart-" + chartId);
    if (el) el.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  function openBondAgentQuality() {
    if (typeof openTabByName === "function") {
      openTabByName("bonds");
    } else {
      const btn = document.querySelector('button[data-tab="bonds"]');
      if (btn) btn.click();
    }
    const BA = typeof window !== "undefined" ? window.BondAgent : null;
    const run = function () {
      if (!BA) return;
      const presetDone = function () {
        if (typeof BA.applyTenorPreset === "function") {
          return BA.applyTenorPreset("strict", true);
        }
        return Promise.resolve(null);
      };
      // ОФЗ + качественный корп: вселенная «Все» + пресет «Строгий» (whitelist).
      if (typeof BA.setUniverseMode === "function") {
        return Promise.resolve(BA.setUniverseMode("all", false)).then(presetDone);
      }
      return presetDone();
    };
    Promise.resolve(run()).catch(function () {});
    const board =
      document.getElementById("baBoard") ||
      document.querySelector("#tab-bonds .ba-board") ||
      document.getElementById("tab-bonds");
    if (board) {
      requestAnimationFrame(function () {
        board.scrollIntoView({ behavior: "smooth", block: "start" });
      });
    }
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
      '<div class="ce-verdict-actions">' +
      '<button type="button" class="ce-bond-cta" data-ce-bonds>' +
      "Подобрать ОФЗ и качественный корп →" +
      "</button>" +
      "</div>" +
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
      '<div class="ce-snapshot-wrap">' +
      renderSnapshot(data.snapshot) +
      "</div>" +
      renderTopMemo(data.reading_rules, v.junk_story) +
      renderCharts(data.charts) +
      '<p class="ce-disclaimer">' +
      escapeHtml(data.disclaimer || "Не является ИИР.") +
      "</p>";

    if (!root._ceNavWired) {
      root._ceNavWired = true;
      root.addEventListener("click", function (ev) {
        const cta =
          ev.target && ev.target.closest ? ev.target.closest("[data-ce-bonds]") : null;
        if (cta && root.contains(cta)) {
          ev.preventDefault();
          openBondAgentQuality();
          return;
        }
        const hitRow =
          ev.target && ev.target.closest ? ev.target.closest("[data-ce-chart]") : null;
        if (hitRow && root.contains(hitRow)) {
          scrollToChart(hitRow.getAttribute("data-ce-chart"));
        }
      });
      root.addEventListener("keydown", function (ev) {
        if (ev.key !== "Enter" && ev.key !== " ") return;
        const hitRow =
          ev.target && ev.target.closest ? ev.target.closest("[data-ce-chart]") : null;
        if (!hitRow || !root.contains(hitRow)) return;
        ev.preventDefault();
        scrollToChart(hitRow.getAttribute("data-ce-chart"));
      });
    }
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
