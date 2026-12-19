/* Матрица 4 режимов Далио и поворот ликвидности Дракенмиллера */
(function (global) {
  "use strict";

  const DM = global.DalioMatrix || {};

  function pageData() {
    try {
      if (typeof DATA !== "undefined" && DATA) return DATA;
    } catch (_) {}
    return global.DATA || {};
  }

  function pack() {
    return pageData().dalioMatrix || null;
  }

  function esc(v) {
    return String(v == null ? "" : v)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function fmt(v, d) {
    if (v == null || !isFinite(Number(v))) return "—";
    return Number(v).toFixed(d == null ? 2 : d);
  }

  function signed(v, d) {
    if (v == null || !isFinite(Number(v))) return "—";
    const n = Number(v);
    const body = n.toFixed(d == null ? 2 : d);
    return (n > 0 ? "+" : "") + body;
  }

  function arrow(dir) {
    if (dir === "up") return "↑";
    if (dir === "down") return "↓";
    return "·";
  }

  function cellHtml(q, activeId) {
    const active = q && q.id === activeId;
    return (
      '<article class="dm-cell' + (active ? " is-active" : "") + '" data-q="' + esc(q.id) + '">' +
      '<div class="dm-k">Квадрант ' + esc(q.id) + " · Рост " + arrow(q.growth) +
      " · Инфляция " + arrow(q.inflation) + "</div>" +
      '<div class="dm-title">' + esc(q.title) + "</div>" +
      '<div class="dm-assets">' + esc((q.assets || []).join(" · ")) + "</div>" +
      "</article>"
    );
  }

  function legsHtml(druck) {
    const legs = (druck && druck.legs) || [];
    if (!legs.length) return "";
    return (
      '<ul class="dm-legs">' +
      legs.map(function (leg) {
        return (
          "<li>" + esc(leg.title) + " · " + esc(leg.window) +
          ": уровень " + fmt(leg.value) +
          ", Δ " + signed(leg.d1) +
          ", ускорение " + signed(leg.d2) +
          "</li>"
        );
      }).join("") +
      "</ul>"
    );
  }

  function bodyHtml(p, compact) {
    if (!p || !p.ok || !p.quadrant) {
      return '<p class="hint">Матрица Далио недоступна: нет рядов Ярдени, макро-пульса или композита.</p>';
    }
    const q = p.quadrant;
    const g = p.growth || {};
    const inf = p.inflation || {};
    const d = p.druckenmiller || {};
    const order = [1, 2, 4, 3];
    const byId = {};
    (p.quadrants || []).forEach(function (row) { byId[row.id] = row; });
    const grid = order.map(function (id) { return cellHtml(byId[id] || { id: id }, q.id); }).join("");
    const axes =
      '<p class="dm-axes">Рост ' + esc(g.label || "н/д") +
      " · кредитный импульс " + fmt((g.credit_impulse || {}).value) +
      " (" + signed((g.credit_impulse || {}).delta) + " к прошлому месяцу)" +
      " · Бум-Спад " + fmt((g.boom_bust || {}).value) +
      " vs SMA50 " + signed((g.boom_bust || {}).vs_sma50) +
      "<br>Инфляция " + esc(inf.label || "н/д") +
      " · breakeven " + fmt((inf.breakeven || {}).value) +
      " (" + signed((inf.breakeven || {}).delta) + ")" +
      " · ИПЦ г/г " + fmt((inf.cpi_yoy || {}).value) +
      " (" + signed((inf.cpi_yoy || {}).delta) + ")</p>";
    const side =
      '<aside class="dm-side">' +
      '<div class="dm-k">Поворот ликвидности</div>' +
      '<div class="dm-druck" data-code="' + esc(d.code || "") + '">' + esc(d.label || "—") + "</div>" +
      axes +
      (compact ? "" : legsHtml(d)) +
      "</aside>";
    return (
      '<div class="dm-layout"><div class="dm-grid">' + grid + "</div>" + side + "</div>" +
      '<p class="dm-verdict"><strong>Квадрант ' + esc(q.id) + " · " + esc(q.title) +
      ".</strong> Приоритет: " + esc(q.asset_note || "") + " — " +
      esc((q.assets || []).join(", ")) + ".</p>"
    );
  }

  function render(hostId) {
    const host = document.getElementById(hostId || "dalioMatrixHost");
    if (!host) return;
    const p = pack();
    const body = host.querySelector("[data-dm-body]") || host;
    body.innerHTML = bodyHtml(p, false);
  }

  function renderAlmanac(hostId) {
    const host = document.getElementById(hostId || "almanacDalioHost");
    if (!host) return;
    const p = pack();
    if (!p || !p.ok || !p.quadrant) {
      host.innerHTML = "";
      return;
    }
    const q = p.quadrant;
    const d = p.druckenmiller || {};
    host.innerHTML =
      '<div class="dm-almanac">' +
      "<strong>Далио · квадрант " + esc(q.id) + " · " + esc(q.title) + "</strong>" +
      " · Рост " + esc((p.growth || {}).label || "н/д") +
      " · Инфляция " + esc((p.inflation || {}).label || "н/д") +
      '<div class="hint">Рекомендуемые активы: ' + esc((q.assets || []).join(", ")) +
      ". " + esc(d.label || "") + "</div></div>";
  }

  function markdownBlock() {
    const p = pack();
    if (!p || !p.ok || !p.quadrant) return "";
    const q = p.quadrant;
    const g = p.growth || {};
    const inf = p.inflation || {};
    const d = p.druckenmiller || {};
    const lines = [
      "## Матрица 4 макро-режимов (по методике Рэя Далио и С. Дракенмиллера)",
      "",
      "- Квадрант: **" + q.id + " · " + q.title + "**",
      "- Рост: " + (g.label || "н/д") + " · Инфляция: " + (inf.label || "н/д"),
      "- Рекомендуемые активы: " + ((q.assets || []).join(", ") || "—"),
      "- " + (d.label || "Дракенмиллер: н/д"),
      "",
    ];
    (d.legs || []).forEach(function (leg) {
      lines.push(
        "- " + leg.title + " (" + leg.window + "): уровень " + fmt(leg.value) +
        ", изменение " + signed(leg.d1) + ", ускорение " + signed(leg.d2)
      );
    });
    lines.push("");
    return lines.join("\n");
  }

  function init() {
    render("dalioMatrixHost");
    renderAlmanac("almanacDalioHost");
  }

  DM.render = render;
  DM.renderAlmanac = renderAlmanac;
  DM.markdownBlock = markdownBlock;
  global.DalioMatrix = DM;

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})(window);
