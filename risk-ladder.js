/* Лестница рисков МОЕХ — рендер вкладки из DATA.riskLadder */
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
    return Number(v).toFixed(digits == null ? 3 : digits);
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
          ? ' class="rl-snap-row" data-rl-chart="' +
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
          fmtNum(r.last, 3) +
          "</td>" +
          '<td class="num">' +
          fmtNum(r.sma40, 3) +
          "</td>" +
          '<td class="' +
          cls +
          '">' +
          escapeHtml(r.vs_sma || "—") +
          "</td>" +
          "<td>" +
          escapeHtml(r.phase || "—") +
          "</td>" +
          "</tr>"
        );
      })
      .join("");
    return (
      '<table class="rl-snapshot" aria-label="Снимок лестницы рисков">' +
      "<thead><tr>" +
      "<th>Ratio</th><th>Last</th><th>SMA40</th><th>vs SMA</th><th>Фаза</th>" +
      "</tr></thead><tbody>" +
      body +
      "</tbody></table>"
    );
  }

  function renderLegend(legend) {
    if (!legend || !legend.length) return "";
    return (
      '<div class="rl-legend">' +
      legend
        .map(function (item) {
          const pct =
            item.last_pct == null || Number.isNaN(Number(item.last_pct))
              ? "—"
              : (Number(item.last_pct) >= 0 ? "+" : "") + Number(item.last_pct).toFixed(1) + "%";
          return (
            "<span style=\"color:" +
            escapeHtml(item.color || "#111") +
            '"><i class="rl-swatch" style="background:' +
            escapeHtml(item.color || "#111") +
            '"></i>' +
            '<button type="button" class="ticker-link" data-open-ticker="' +
            escapeHtml(item.ticker) +
            '" title="Открыть свечи ' +
            escapeHtml(item.ticker) +
            '">' +
            escapeHtml(item.ticker) +
            "</button> " +
            pct +
            "</span>"
          );
        })
        .join("") +
      "</div>"
    );
  }

  function renderGuide(c) {
    if (!c.look && !c.bias && !c.avoid) return "";
    return (
      '<div class="rl-guide">' +
      '<div class="rl-guide-row"><span class="rl-guide-k">Что смотреть</span><span>' +
      escapeHtml(c.look || "—") +
      "</span></div>" +
      '<div class="rl-guide-row rl-guide-bias"><span class="rl-guide-k">Куда смотреть</span><span>' +
      escapeHtml(c.bias || "—") +
      "</span></div>" +
      '<div class="rl-guide-row rl-guide-avoid"><span class="rl-guide-k">Чего не делать</span><span>' +
      escapeHtml(c.avoid || "—") +
      "</span></div>" +
      "</div>"
    );
  }

  function renderMemo(c) {
    if (!c.plain && !c.look && !c.bias && !c.avoid) return "";
    return (
      '<details class="rl-howto">' +
      "<summary>? Памятка</summary>" +
      (c.plain
        ? '<p class="rl-plain"><strong>Простыми словами.</strong> ' +
          escapeHtml(c.plain) +
          "</p>"
        : "") +
      renderGuide(c) +
      "</details>"
    );
  }

  function renderCharts(charts) {
    return (charts || [])
      .map(function (c) {
        const verdict =
          c.verdict ||
          (c.plain ? String(c.plain).split(". ").slice(0, 1).join(". ") : "");
        return (
          '<article class="rl-chart-block" id="rl-chart-' +
          escapeHtml(c.id) +
          '">' +
          "<h3>" +
          escapeHtml(c.title || "") +
          "</h3>" +
          renderLegend(c.legend) +
          '<div class="rl-chart-host">' +
          (c.svg || "") +
          "</div>" +
          (verdict ? '<p class="rl-verdict">' + escapeHtml(verdict) + "</p>" : "") +
          renderMemo(c) +
          "</article>"
        );
      })
      .join("");
  }

  function scrollToChart(chartId) {
    if (!chartId) return;
    const el = document.getElementById("rl-chart-" + chartId);
    if (el) el.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  function mount() {
    const root = document.getElementById("rlRoot");
    if (!root) return;
    // В dashboard DATA объявлен как const — не свойство window.
    const pageData =
      (typeof DATA !== "undefined" && DATA) ||
      (typeof window !== "undefined" && window.DATA) ||
      null;
    const data = (pageData && pageData.riskLadder) || null;
    if (!data) {
      root.innerHTML =
        '<p class="hint">Нет данных лестницы рисков. Пересоберите дашборд (`python -m scripts.build_dashboard`).</p>';
      return;
    }

    const rules = (data.reading_rules || [])
      .map(function (r) {
        return "<li>" + escapeHtml(r) + "</li>";
      })
      .join("");

    root.innerHTML =
      '<div class="rl-meta-bar">' +
      "<span>Срез ISS: <b>" +
      escapeHtml(data.as_of || "—") +
      "</b></span>" +
      "<span>Выгрузка: " +
      escapeHtml(data.fetched_at_label || data.fetched_at || "—") +
      "</span>" +
      "<span>Старт perf: " +
      escapeHtml(data.perf_start || "2024-08-01") +
      "</span>" +
      "<span>Board " +
      escapeHtml(data.board || "TQBR") +
      " · SMA " +
      escapeHtml(String(data.sma_weeks || 40)) +
      " нед.</span>" +
      "<span>Ступени: " +
      (data.tickers || [])
        .map(function (tk) {
          return (
            '<button type="button" class="ticker-link" data-open-ticker="' +
            escapeHtml(tk) +
            '" title="Открыть свечи ' +
            escapeHtml(tk) +
            '">' +
            escapeHtml(tk) +
            "</button>"
          );
        })
        .join(" → ") +
      "</span>" +
      "</div>" +
      '<ol class="rl-rules" aria-label="Правила чтения лестницы">' +
      rules +
      "</ol>" +
      '<div class="rl-snapshot-wrap">' +
      renderSnapshot(data.snapshot) +
      "</div>" +
      renderCharts(data.charts) +
      '<p class="rl-disclaimer">' +
      escapeHtml(data.disclaimer || "Не является ИИР.") +
      " " +
      escapeHtml(data.note || "") +
      "</p>";
    if (!root._rlNavWired) {
      root._rlNavWired = true;
      root.addEventListener("click", function (ev) {
        const hitTk =
          ev.target && ev.target.closest ? ev.target.closest("[data-open-ticker]") : null;
        if (hitTk && root.contains(hitTk)) {
          const tk = hitTk.getAttribute("data-open-ticker");
          if (tk && typeof window.openCandlesTicker === "function") {
            window.openCandlesTicker(tk);
            ev.preventDefault();
          }
          return;
        }
        const hitRow =
          ev.target && ev.target.closest ? ev.target.closest("[data-rl-chart]") : null;
        if (hitRow && root.contains(hitRow)) {
          scrollToChart(hitRow.getAttribute("data-rl-chart"));
        }
      });
      root.addEventListener("keydown", function (ev) {
        if (ev.key !== "Enter" && ev.key !== " ") return;
        const hitRow =
          ev.target && ev.target.closest ? ev.target.closest("[data-rl-chart]") : null;
        if (!hitRow || !root.contains(hitRow)) return;
        ev.preventDefault();
        scrollToChart(hitRow.getAttribute("data-rl-chart"));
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
