/* Вкладка 13 — Адаптация Мартина Цвейга (MOEX / ЦБ) */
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

  function pageData() {
    return (
      (typeof DATA !== "undefined" && DATA) ||
      (typeof window !== "undefined" && window.DATA) ||
      null
    );
  }

  function renderGuide(obj) {
    return (
      '<div class="zw-guide">' +
      '<div class="zw-guide-row"><span class="zw-guide-k">Что смотреть</span><span>' +
      escapeHtml(obj.look || "—") +
      "</span></div>" +
      '<div class="zw-guide-row zw-guide-bias"><span class="zw-guide-k">Куда смотреть</span><span>' +
      escapeHtml(obj.bias || "—") +
      "</span></div>" +
      '<div class="zw-guide-row zw-guide-avoid"><span class="zw-guide-k">Чего не делать</span><span>' +
      escapeHtml(obj.avoid || "—") +
      "</span></div>" +
      "</div>"
    );
  }

  function renderMoneyParts(parts) {
    return (
      '<div class="zw-money-parts">' +
      (parts || [])
        .map(function (p) {
          const cls =
            p.score > 0 ? "pos" : p.score < 0 ? "neg" : "flat";
          return (
            '<div class="zw-money-part ' +
            cls +
            '"><div class="zw-money-score">' +
            (p.score > 0 ? "+" : "") +
            escapeHtml(String(p.score)) +
            "</div><div><strong>" +
            escapeHtml(p.label) +
            "</strong><div>" +
            escapeHtml(p.note) +
            "</div></div></div>"
          );
        })
        .join("") +
      "</div>"
    );
  }

  function renderThrusts(list) {
    if (!list || !list.length) {
      return '<p class="hint">Свежих Breadth Thrust на окне графика нет.</p>';
    }
    return (
      '<table class="zw-thrusts"><thead><tr>' +
      "<th>Дата BT</th><th>От</th><th>Сессий</th><th>From→To</th><th>Kind</th>" +
      "</tr></thead><tbody>" +
      list
        .slice()
        .reverse()
        .map(function (e) {
          return (
            "<tr><td>" +
            escapeHtml(e.date) +
            "</td><td>" +
            escapeHtml(e.from_date) +
            '</td><td class="num">' +
            escapeHtml(String(e.sessions)) +
            '</td><td class="num">' +
            fmtNum(e.from, 3) +
            " → " +
            fmtNum(e.to, 3) +
            "</td><td>" +
            escapeHtml(e.kind || "moex") +
            "</td></tr>"
          );
        })
        .join("") +
      "</tbody></table>"
    );
  }

  function mount() {
    const root = document.getElementById("zwRoot");
    if (!root) return;
    const data = (pageData() && pageData().zweigRf) || null;
    if (!data) {
      root.innerHTML =
        '<p class="hint">Нет данных «Цвейг РФ». Пересоберите дашборд.</p>';
      return;
    }
    const v = data.verdict || {};
    const b = data.breadth || {};
    const m = data.money || {};
    const t = data.tape || {};
    const rules = (data.reading_rules || [])
      .map(function (r) {
        return "<li>" + escapeHtml(r) + "</li>";
      })
      .join("");

    const snap = (data.snapshot || [])
      .map(function (r) {
        return (
          "<tr><td>" +
          escapeHtml(r.label) +
          '</td><td class="num">' +
          fmtNum(r.last, r.id === "breadth" ? 3 : 2) +
          "</td><td>" +
          escapeHtml(r.extra || "—") +
          "</td><td><strong>" +
          escapeHtml(r.phase || "—") +
          "</strong></td></tr>"
        );
      })
      .join("");

    root.innerHTML =
      '<div class="zw-verdict" data-code="' +
      escapeHtml(v.code || "mixed") +
      '">' +
      '<div class="zw-verdict-code">Коротко: что говорит связка «ширина · деньги · индекс»</div>' +
      "<h3>" +
      escapeHtml(v.title || "—") +
      "</h3>" +
      "<p>" +
      escapeHtml(v.text || "") +
      "</p>" +
      (v.now_do
        ? '<p class="zw-now-do"><strong>Что делать:</strong> ' +
          escapeHtml(v.now_do) +
          "</p>"
        : "") +
      "</div>" +
      '<div class="zw-meta-bar">' +
      "<span>Срез: <b>" +
      escapeHtml(data.as_of || "—") +
      "</b></span>" +
      "<span>" +
      escapeHtml(data.source || "") +
      "</span>" +
      "<span>Идеи Цвейга · данные МОЕХ/ЦБ</span>" +
      "</div>" +
      '<p class="zw-howto"><strong>Как читать:</strong> три светофора ниже. Зелёные вместе — можно риск; красные вместе — защита; разные цвета — ждать.</p>' +
      '<ol class="zw-rules">' +
      rules +
      "</ol>" +
      '<div class="zw-snapshot-wrap"><table class="zw-snapshot">' +
      "<thead><tr><th>Светофор</th><th>Значение</th><th>Детали</th><th>Статус</th></tr></thead><tbody>" +
      snap +
      "</tbody></table></div>" +
      '<article class="zw-block">' +
      "<h3>" +
      escapeHtml(b.title || "Ширина") +
      "</h3>" +
      '<p class="zw-block-text">' +
      escapeHtml(b.text || "") +
      "</p>" +
      '<div class="zw-chart-host">' +
      (b.svg || "") +
      "</div>" +
      '<h4 class="zw-subhead">Когда был рывок ширины (BT)</h4>' +
      renderThrusts(b.thrusts) +
      renderGuide(b) +
      "</article>" +
      '<article class="zw-block">' +
      "<h3>" +
      escapeHtml(m.title || "Деньги") +
      " · балл " +
      escapeHtml(String(m.score != null ? m.score : "—")) +
      "</h3>" +
      renderMoneyParts(m.parts) +
      '<div class="zw-chart-host">' +
      (m.svg || "") +
      "</div>" +
      renderGuide(m) +
      "</article>" +
      '<article class="zw-block">' +
      "<h3>" +
      escapeHtml(t.title || "Индекс") +
      "</h3>" +
      '<p class="zw-block-text">' +
      escapeHtml(t.text || "") +
      "</p>" +
      '<div class="zw-chart-host">' +
      (t.svg || "") +
      "</div>" +
      renderGuide(t) +
      "</article>" +
      '<p class="zw-disclaimer">' +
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
