/* Макро-барометр Эдварда Ярдени (РФ) — DATA.yardeniMacro */
(function (global) {
  "use strict";

  const YD = global.YardeniMacro || {};

  function pageData() {
    try {
      if (typeof DATA !== "undefined" && DATA) return DATA;
    } catch (_) {}
    return global.DATA || {};
  }

  function pack() {
    return pageData().yardeniMacro || null;
  }

  function esc(v) {
    return String(v == null ? "" : v)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function fmt(v, digits) {
    if (v == null || v === "" || Number.isNaN(Number(v))) return "—";
    return Number(v).toLocaleString("ru-RU", {
      minimumFractionDigits: digits == null ? 2 : digits,
      maximumFractionDigits: digits == null ? 2 : digits,
    });
  }

  function fmtSigned(v, digits) {
    if (v == null || Number.isNaN(Number(v))) return "—";
    const n = Number(v);
    const s = n > 0 ? "+" : "";
    return s + fmt(n, digits);
  }

  function howtoHtml() {
    return (
      '<details class="yd-howto" id="ydHowto">' +
      "<summary>? Как читать все 4 индикатора Ярдени</summary>" +
      "<div>" +
      "<p>Эдвард Ярдени смотрит на рынок через ликвидность, оценку относительно облигаций, " +
      "сырьевой цикл и ширину участия. Ниже — адаптация под РФ (ЦБ + Мосбиржа).</p>" +
      "<h4>1. Индекс Бум-Спада</h4>" +
      "<ul>" +
      "<li><strong>Что:</strong> корзина MOEXMM + Brent в ₽ против накопленного ИПЦ, динамика 20/60 сессий и SMA50.</li>" +
      "<li><strong>Почему в РФ:</strong> экспортёры и бюджет чувствительны к реальной цене сырья.</li>" +
      "<li><strong>Сигнал:</strong> рост выше SMA50 при положительных 20/60 — бум прибылей; падение — охлаждение маржи.</li>" +
      "</ul>" +
      "<h4>2. Модель ФРС / Ярдени (E/P vs КБД 10Y)</h4>" +
      "<ul>" +
      "<li><strong>Что:</strong> доходность прибыли рынка (E/P = 1/P/E) минус КБД 10Y.</li>" +
      "<li><strong>Пороги:</strong> &gt; +3.5% — акции дёшевы vs ОФЗ; 0…+3.5% — паритет; &lt; 0 — ОФЗ математически выгоднее.</li>" +
      "</ul>" +
      "<h4>3. Денежный фонтан (М2 − ИПЦ)</h4>" +
      "<ul>" +
      "<li><strong>Что:</strong> Excess Liquidity = М2 г/г − ИПЦ г/г.</li>" +
      "<li><strong>Пороги:</strong> &gt; +5% — фонтан открыт; 0…+5% — нейтрально; &lt; 0 — денежный голод.</li>" +
      "</ul>" +
      "<h4>4. Широта (MCXSM / MOEXBC)</h4>" +
      "<ul>" +
      "<li><strong>Что:</strong> второй эшелон против голубых фишек.</li>" +
      "<li><strong>Сигнал:</strong> рост ratio — здоровый широкий рынок; падение при росте IMOEX — узкий рынок / риск коррекции.</li>" +
      "</ul>" +
      "<h4>Как сочетать</h4>" +
      "<ul>" +
      "<li>3–4 бычьих — можно наращивать риск в сильных сетапах.</li>" +
      "<li>2 бычьих — только избирательные покупки.</li>" +
      "<li>0–1 бычий при 2+ медвежьих — снижать плечо, кэш/ОФЗ.</li>" +
      "</ul>" +
      "<p class=\"yd-disc\">Не является индивидуальной инвестиционной рекомендацией (не ИИР).</p>" +
      "</div></details>"
    );
  }

  function cardHtml(ind) {
    const tone = ind.tone || "na";
    const chgBits = [];
    if (ind.chg_20 != null) chgBits.push("20с " + fmtSigned(ind.chg_20, 1) + "%");
    if (ind.chg_60 != null) chgBits.push("60с " + fmtSigned(ind.chg_60, 1) + "%");
    if (ind.ep_pct != null) chgBits.push("E/P " + fmt(ind.ep_pct, 1) + "%");
    if (ind.kbd_10y != null) chgBits.push("КБД10 " + fmt(ind.kbd_10y, 1) + "%");
    if (ind.m2_yoy != null) chgBits.push("М2 " + fmtSigned(ind.m2_yoy, 1) + "%");
    if (ind.cpi_yoy != null) chgBits.push("ИПЦ " + fmt(ind.cpi_yoy, 1) + "%");
    if (ind.vs_sma50 != null) chgBits.push("vs SMA50 " + fmtSigned(ind.vs_sma50, 2));
    const unit = ind.unit === "п.п." ? " п.п." : ind.unit === "ratio" ? "" : ind.unit ? " " + ind.unit : "";
    return (
      '<article class="yd-ind" data-tone="' +
      esc(tone) +
      '">' +
      '<div class="yd-ind-k">' +
      esc(ind.title || ind.id) +
      "</div>" +
      '<div class="yd-ind-v">' +
      esc(ind.value == null ? "—" : fmtSigned(ind.value, ind.unit === "ratio" ? 4 : 2) + unit) +
      "</div>" +
      '<div class="yd-ind-chg">' +
      esc(chgBits.join(" · ") || "—") +
      "</div>" +
      '<p class="yd-ind-act"><strong>Что делать:</strong> ' +
      esc(ind.action || "—") +
      "</p>" +
      "</article>"
    );
  }

  function renderMacro(host) {
    const node = typeof host === "string" ? document.getElementById(host) : host;
    if (!node) return;
    const p = pack();
    if (!p || !p.ok) {
      node.innerHTML =
        '<div class="yd-card"><div class="yd-head"><h3>Макро-барометр Эдварда Ярдени (РФ)</h3></div>' +
        '<p class="yd-empty">' +
        esc((p && p.note) || "Нет данных Ярдени (soft-fail).") +
        "</p>" +
        howtoHtml() +
        "</div>";
      return;
    }
    const v = p.verdict || {};
    const cards = (p.indicators || []).map(cardHtml).join("");
    node.innerHTML =
      '<div class="yd-card" id="ydMacroCard">' +
      '<div class="yd-head">' +
      "<h3>Макро-барометр Эдварда Ярдени (РФ)</h3>" +
      '<span class="yd-meta">' +
      esc(p.as_of || "") +
      (p.stale ? " · кэш" : "") +
      " · " +
      esc((v.bullish != null ? v.bullish + "/" + v.total + " бычьих" : "")) +
      "</span>" +
      "</div>" +
      '<div class="yd-verdict" data-tone="' +
      esc(v.tone || "neutral") +
      '"><strong>' +
      esc(v.title || "—") +
      "</strong>" +
      esc(v.text || "") +
      "</div>" +
      '<div class="yd-grid">' +
      cards +
      "</div>" +
      howtoHtml() +
      '<p class="yd-disc">' +
      esc(p.disclaimer || "Не ИИР.") +
      "</p>" +
      "</div>";
  }

  function renderAlmanac(host) {
    const node = typeof host === "string" ? document.getElementById(host) : host;
    if (!node) return;
    const p = pack();
    if (!p || !p.ok) {
      node.innerHTML = '<p class="yd-empty">' + esc((p && p.note) || "Нет данных Ярдени.") + "</p>";
      return;
    }
    const v = p.verdict || {};
    const body = (p.indicators || [])
      .map(function (ind) {
        return (
          "<tr data-tone=\"" +
          esc(ind.tone || "na") +
          "\">" +
          "<td>" +
          esc(ind.title || ind.id) +
          "</td>" +
          '<td class="num">' +
          esc(ind.value == null ? "—" : fmtSigned(ind.value, 2)) +
          "</td>" +
          "<td>" +
          esc(ind.zone || "—") +
          "</td>" +
          '<td class="yd-act">' +
          esc(ind.action || "—") +
          "</td>" +
          "</tr>"
        );
      })
      .join("");
    node.innerHTML =
      '<div class="yd-almanac-wrap">' +
      '<p class="hint">Сводный вердикт: <strong>' +
      esc(v.title || "—") +
      "</strong> — " +
      esc(v.text || "") +
      " · срез " +
      esc(p.as_of || "") +
      "</p>" +
      '<table class="yd-almanac-table"><thead><tr>' +
      "<th>Индикатор</th><th class=\"num\">Значение</th><th>Зона</th><th>Что делать</th>" +
      "</tr></thead><tbody>" +
      body +
      "</tbody></table></div>";
  }

  function markdownBlock() {
    const p = pack();
    if (!p || !p.ok) return "";
    const v = p.verdict || {};
    const lines = [
      "## Макро-барометр Эдварда Ярдени (РФ)",
      "",
      `- Срез: ${p.as_of || "—"}`,
      `- Вердикт: **${v.title || "—"}** — ${v.text || ""}`,
      "",
      "| Индикатор | Значение | Зона | Что делать |",
      "|---|---:|---|---|",
    ];
    (p.indicators || []).forEach(function (ind) {
      lines.push(
        `| ${ind.title || ind.id} | ${ind.value == null ? "—" : ind.value} | ${ind.zone || "—"} | ${(ind.action || "").replace(/\|/g, "/")} |`
      );
    });
    lines.push("");
    return lines.join("\n");
  }

  function renderAll() {
    renderMacro("ydMacroHost");
    renderAlmanac("ydAlmanacHost");
  }

  function init() {
    renderAll();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }

  YD.pack = pack;
  YD.renderMacro = renderMacro;
  YD.renderAlmanac = renderAlmanac;
  YD.renderAll = renderAll;
  YD.markdownBlock = markdownBlock;
  global.YardeniMacro = YD;
})(typeof window !== "undefined" ? window : globalThis);
