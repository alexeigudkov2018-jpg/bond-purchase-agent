/* FORTS базис · вменённая ставка · фандинг вечных — DATA.fortsBasis */
(function (global) {
  "use strict";

  const FB = global.FortsBasis || {};

  function pageData() {
    try {
      if (typeof DATA !== "undefined" && DATA) return DATA;
    } catch (_) {}
    return global.DATA || {};
  }

  function pack() {
    return pageData().fortsBasis || null;
  }

  function esc(v) {
    return String(v == null ? "" : v)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function fmtNum(v, digits) {
    if (v == null || v === "" || Number.isNaN(Number(v))) return "—";
    const n = Number(v);
    const d = digits == null ? 2 : digits;
    return n.toLocaleString("ru-RU", {
      minimumFractionDigits: d,
      maximumFractionDigits: d,
    });
  }

  function fmtPct(v, digits) {
    if (v == null || v === "" || Number.isNaN(Number(v))) return "—";
    const n = Number(v);
    const sign = n > 0 ? "+" : "";
    return sign + fmtNum(n, digits == null ? 2 : digits) + "%";
  }

  function toneClass(v, hot) {
    if (v == null || Number.isNaN(Number(v))) return "fb-na";
    const n = Number(v);
    const thr = hot == null ? 0.12 : hot;
    if (n >= thr) return "fb-pos";
    if (n <= -thr) return "fb-neg";
    return "fb-neu";
  }

  function skewClass(skew) {
    if (skew === "long") return "fb-long";
    if (skew === "short") return "fb-short";
    if (skew === "neutral") return "fb-neutral";
    return "fb-na";
  }

  function howtoHtml() {
    return (
      '<details class="fb-howto" id="fbHowto">' +
      "<summary>? Как работает система базиса и фандинга</summary>" +
      "<div>" +
      "<p>Базис показывает, насколько фьючерс дороже или дешевле спота. " +
      "Это не «прогноз цены», а снимок перекоса плечей и стоимости денег на FORTS.</p>" +
      "<h4>Контанго и бэквордация</h4>" +
      "<ul>" +
      "<li><strong>Контанго</strong> — фьючерс выше спота (базис &gt; 0). Часто норма для carry, " +
      "но сильный плюс у вечного = толпа в лонге с плечом.</li>" +
      "<li><strong>Бэквордация</strong> — фьючерс ниже спота (базис &lt; 0). " +
      "На макро часто хедж крупных игроков; на акциях — топливо для выноса вверх при сигнале покупки.</li>" +
      "</ul>" +
      "<h4>Вменённая ставка и RUSFAR</h4>" +
      "<ul>" +
      "<li>Для квартального: <span class=\"mono\">((Ф/С)−1)×(365/дней)×100%</span>. " +
      "Ближний контракт выбирается динамически по ASSETCODE (MIX / Si / CNY / GOLD) " +
      "и ближайшей LASTTRADEDATE; если до экспирации &lt; 3 торговых дней — берётся следующий квартал.</li>" +
      "<li>Спред к RUSFAR = вменённая − RUSFAR. Если вменённая заметно выше денежного рынка — " +
      "перегрев лонгов, плечи дорогие. Если сильно ниже — хедж-давление / бэквордация.</li>" +
      "</ul>" +
      "<h4>Вечные фьючерсы и фандинг</h4>" +
      "<ul>" +
      "<li>Вечный (однодневный с автопролонгацией) почти не «дотягивает» до экспирации — " +
      "его базис отражает перекос лонг/шорт «здесь и сейчас».</li>" +
      "<li>Годовой эквивалент фандинга ≈ базис% × 365 — удобный масштаб, не обещание доходности.</li>" +
      "<li>На акциях (SBERF, GAZPF и др.): сильный плюс — опасно докупать на хаях; " +
      "сильный минус — фильтр «не мешать» бычьему сигналу.</li>" +
      "</ul>" +
      "<h4>Как использовать как фильтр</h4>" +
      "<ul>" +
      "<li>Сигнал покупки + базис сильно плюс → снизить размер / не брать плечо.</li>" +
      "<li>Сигнал покупки + базис минус → перекос шортов может усилить движение вверх.</li>" +
      "<li>Около нуля → смотрите технику, RRG, дивиденды и качество эмитента.</li>" +
      "</ul>" +
      "<p class=\"fb-disc\">Материал не является индивидуальной инвестиционной рекомендацией (не ИИР).</p>" +
      "</div></details>"
    );
  }

  function macroTableHtml(p) {
    const rows = p.macro || [];
    if (!rows.length) {
      return '<p class="fb-empty">Нет макро-строк FORTS (soft-fail или пустой снимок).</p>';
    }
    const body = rows
      .map(function (r) {
        const spot = (r.spot && r.spot.px) != null ? r.spot.px : null;
        const perp = r.perpetual || {};
        const q = r.quarterly || null;
        const verd = r.verdict || {};
        const futLbl =
          (perp.secid || "—") +
          (q && q.secid ? " / " + q.secid : "");
        const basis =
          perp.basis_pct != null
            ? perp.basis_pct
            : q && q.basis_pct != null
              ? q.basis_pct
              : null;
        const implied = q && q.implied_ann != null ? q.implied_ann : null;
        const spread = q && q.spread_rusfar != null ? q.spread_rusfar : null;
        const code = verd.code || "na";
        return (
          '<tr class="fb-row-' +
          esc(code) +
          '">' +
          '<td class="fb-asset">' +
          esc(r.title || r.id) +
          "</td>" +
          '<td class="num">' +
          esc(fmtNum(spot, 2)) +
          "</td>" +
          "<td>" +
          esc(futLbl) +
          "</td>" +
          '<td class="num ' +
          toneClass(basis) +
          '">' +
          esc(fmtPct(basis, 2)) +
          "</td>" +
          '<td class="num">' +
          esc(fmtPct(implied, 1)) +
          "</td>" +
          '<td class="num ' +
          toneClass(spread, 3) +
          '">' +
          esc(spread == null ? "—" : (spread > 0 ? "+" : "") + fmtNum(spread, 1) + " п.п.") +
          "</td>" +
          '<td class="fb-verdict"><strong>' +
          esc(verd.title || "—") +
          "</strong>" +
          esc(verd.text || "") +
          "</td>" +
          "</tr>"
        );
      })
      .join("");
    return (
      '<div class="fb-table-wrap"><table class="fb-table"><thead><tr>' +
      "<th>Актив</th><th class=\"num\">Спот</th><th>Вечный / Кварт.</th>" +
      "<th class=\"num\">Базис %</th><th class=\"num\">Вменённая (% год.)</th>" +
      "<th class=\"num\">Спред к RUSFAR</th><th>Вердикт / Что делать</th>" +
      "</tr></thead><tbody>" +
      body +
      "</tbody></table></div>"
    );
  }

  function equityTableHtml(p) {
    const rows = p.equities || [];
    if (!rows.length) {
      return (
        '<p class="fb-empty">Активных вечных фьючерсов на акции терминала сейчас нет ' +
        "(или ISS soft-fail). Колонка «Фьюч. базис» появится, когда на FORTS будет *F.</p>"
      );
    }
    const body = rows
      .map(function (r) {
        const verd = r.verdict || {};
        const skew = verd.skew || "na";
        return (
          '<tr class="fb-row-' +
          esc(verd.code || "na") +
          '">' +
          '<td class="fb-asset">' +
          esc(r.ticker) +
          " / " +
          esc(r.fut_secid) +
          "</td>" +
          '<td class="num">' +
          esc(fmtNum(r.spot, 2)) +
          "</td>" +
          '<td class="num">' +
          esc(fmtNum(r.fut, 2)) +
          "</td>" +
          '<td class="num ' +
          toneClass(r.basis_pct) +
          '">' +
          esc(fmtPct(r.basis_pct, 2)) +
          "</td>" +
          "<td>" +
          esc(
            skew === "long"
              ? "лонги"
              : skew === "short"
                ? "шорты"
                : skew === "neutral"
                  ? "нейтрально"
                  : "—"
          ) +
          "</td>" +
          '<td class="fb-verdict">' +
          esc(verd.text || verd.title || "—") +
          "</td>" +
          "</tr>"
        );
      })
      .join("");
    return (
      '<div class="fb-table-wrap"><table class="fb-table"><thead><tr>' +
      "<th>Акция / Фьючерс</th><th class=\"num\">Спот</th><th class=\"num\">Фьючерс</th>" +
      "<th class=\"num\">Базис %</th><th>Перекос</th><th>Что делать</th>" +
      "</tr></thead><tbody>" +
      body +
      "</tbody></table></div>"
    );
  }

  function sentimentPack() {
    return pageData().futoiSentiment || null;
  }

  function fmtShare(v) {
    if (v == null || Number.isNaN(Number(v))) return "—";
    return fmtNum(v, 1) + "%";
  }

  function sensorHtml(block, kind) {
    const value = block && block.value != null ? Number(block.value) : null;
    const zone = (block && block.zone) || {};
    const width = value == null ? 0 : Math.max(0, Math.min(100, value));
    return (
      '<div class="fb-sensor fb-sensor-' +
      esc(kind) +
      " fb-zone-" +
      esc(zone.id || "na") +
      '">' +
      '<div class="fb-sensor-k">' +
      esc((block && block.label) || kind) +
      "</div>" +
      '<div class="fb-sensor-v">' +
      fmtShare(value) +
      "</div>" +
      '<div class="fb-sensor-z">' +
      esc(zone.title || "нет данных") +
      "</div>" +
      '<div class="fb-sensor-bar"><i style="width:' +
      width +
      '%"></i></div>' +
      '<p class="fb-sensor-h">' +
      esc(zone.hint || "") +
      "</p>" +
      '<p class="fb-sensor-w">' +
      esc((block && block.what) || "") +
      "</p>" +
      "</div>"
    );
  }

  function sentimentHtml() {
    const s = sentimentPack();
    if (!s || !s.ok) {
      return (
        '<div class="fb-sentiment"><p class="fb-empty">' +
        esc((s && s.note) || "Нет среза AAII-РФ / NAAIM-РФ.") +
        "</p></div>"
      );
    }
    const naaim = s.naaim || {};
    const extra =
      "Юрлица лонг " +
      fmtShare(naaim.yur_long_share) +
      " · фонды акций / LQDT " +
      (naaim.fund_ratio == null ? "—" : fmtNum(naaim.fund_ratio, 3)) +
      (s.fund_as_of ? " · фонды " + s.fund_as_of : "");
    return (
      '<div class="fb-sentiment" id="fbSentimentRf">' +
      '<div class="fb-head"><h3>Сентимент · AAII-РФ и NAAIM-РФ</h3>' +
      '<span class="fb-meta">позиции ' +
      esc(s.as_of || "—") +
      (s.stale ? " · кэш" : "") +
      "</span></div>" +
      '<div class="fb-sensor-row">' +
      sensorHtml(s.aaii, "aaii") +
      sensorHtml(s.naaim, "naaim") +
      "</div>" +
      '<p class="fb-sensor-w">' +
      esc(extra) +
      "</p>" +
      '<p class="fb-sensor-h">' +
      esc(s.delay_note || "") +
      " AAII-РФ выше 75% — эйфория толпы, ниже 35% — пессимизм. NAAIM-РФ выше 80 — высокая экспозиция, ниже 40 — низкая.</p>" +
      "</div>"
    );
  }

  function fillBriefSensors() {
    const s = sentimentPack();
    const aaii = s && s.aaii ? s.aaii : null;
    const naaim = s && s.naaim ? s.naaim : null;
    const aVal = document.getElementById("mhBriefAaii");
    const aSub = document.getElementById("mhBriefAaiiSub");
    const nVal = document.getElementById("mhBriefNaaim");
    const nSub = document.getElementById("mhBriefNaaimSub");
    if (aVal) aVal.textContent = aaii && aaii.value != null ? fmtShare(aaii.value) : "—";
    if (aSub) {
      aSub.textContent =
        ((aaii && aaii.zone && aaii.zone.title) || "нет данных") +
        (s && s.as_of ? " · позиции " + s.as_of : "");
    }
    if (nVal) nVal.textContent = naaim && naaim.value != null ? fmtNum(naaim.value, 1) : "—";
    if (nSub) {
      nSub.textContent =
        ((naaim && naaim.zone && naaim.zone.title) || "нет данных") +
        (s && s.as_of ? " · позиции " + s.as_of : "");
    }
  }

  function renderMacro(host) {
    const node = typeof host === "string" ? document.getElementById(host) : host;
    if (!node) return;
    fillBriefSensors();
    const p = pack();
    if (!p || !p.ok) {
      node.innerHTML =
        '<div class="fb-card"><div class="fb-head"><h3>Базис фьючерсов и Ликвидность FORTS</h3></div>' +
        sentimentHtml() +
        '<p class="fb-empty">' +
        esc((p && p.note) || "Нет данных FORTS (soft-fail).") +
        "</p>" +
        howtoHtml() +
        "</div>";
      return;
    }
    const rusfar =
      p.rusfar != null
        ? "RUSFAR " + fmtNum(p.rusfar, 2) + "%" + (p.rusfar_asof ? " · " + p.rusfar_asof : "")
        : "RUSFAR н/д";
    node.innerHTML =
      '<div class="fb-card" id="fbMacroCard">' +
      '<div class="fb-head">' +
      "<h3>Базис фьючерсов и Ликвидность FORTS</h3>" +
      '<span class="fb-meta">' +
      esc(p.as_of || "") +
      (p.stale ? " · кэш" : "") +
      " · " +
      esc(rusfar) +
      "</span>" +
      "</div>" +
      sentimentHtml() +
      macroTableHtml(p) +
      howtoHtml() +
      '<p class="fb-disc">' +
      esc(p.disclaimer || "Не является индивидуальной инвестиционной рекомендацией.") +
      "</p>" +
      "</div>";
  }

  function renderEquitySummary(host) {
    const node = typeof host === "string" ? document.getElementById(host) : host;
    if (!node) return;
    const p = pack();
    if (!p || !p.ok) {
      node.innerHTML =
        '<div class="fb-ps-block"><h3>Перекос толпы во фьючерсах на акции</h3>' +
        '<p class="fb-empty">' +
        esc((p && p.note) || "Нет данных.") +
        "</p>" +
        howtoHtml() +
        "</div>";
      return;
    }
    node.innerHTML =
      '<div class="fb-ps-block" id="fbEquityCard">' +
      '<div class="fb-head">' +
      "<h3>Перекос толпы во фьючерсах на акции</h3>" +
      '<span class="fb-meta">' +
      esc(p.as_of || "") +
      " · вечные FORTS</span>" +
      "</div>" +
      equityTableHtml(p) +
      howtoHtml() +
      "</div>";
  }

  function lookupScreener(ticker) {
    const p = pack();
    const map = (p && p.screener) || {};
    const raw = String(ticker || "").trim().toUpperCase();
    if (!raw) return null;
    if (map[raw] && map[raw].basis_pct != null) return map[raw];
    const parts = raw.split(/[\s,/;|+→\-–—]+/).map(function (x) {
      return x.trim();
    }).filter(Boolean);
    for (let i = 0; i < parts.length; i++) {
      const part = parts[i];
      if (map[part] && map[part].basis_pct != null) return map[part];
      if (part.endsWith("P") && map[part.slice(0, -1)] && map[part.slice(0, -1)].basis_pct != null) {
        return map[part.slice(0, -1)];
      }
    }
    return null;
  }

  function cellHtml(ticker) {
    const row = lookupScreener(ticker);
    if (!row || row.basis_pct == null) {
      return '<span class="fb-cell fb-na" title="нет вечного на FORTS">—</span>';
    }
    const skew = row.skew || "na";
    const title =
      (row.fut_secid || "") +
      " · базис " +
      fmtPct(row.basis_pct, 2) +
      (row.funding_ann != null ? " · funding≈" + fmtPct(row.funding_ann, 0) + " год." : "");
    return (
      '<span class="fb-cell ' +
      skewClass(skew) +
      '" title="' +
      esc(title) +
      '">' +
      esc(fmtPct(row.basis_pct, 2)) +
      "</span>"
    );
  }

  function renderAll() {
    fillBriefSensors();
    renderMacro("fbMacroHost");
    renderEquitySummary("fbEquityHost");
  }

  function init() {
    renderAll();
    // Основной скрипт таблицы P/S отрабатывает раньше инлайна FortsBasis —
    // перерисуем колонку «Фьюч. базис» после готовности модуля.
    if (typeof renderPsTable === "function") {
      try {
        renderPsTable();
      } catch (_) {}
    }
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }

  FB.pack = pack;
  FB.renderMacro = renderMacro;
  FB.renderEquitySummary = renderEquitySummary;
  FB.renderAll = renderAll;
  FB.cellHtml = cellHtml;
  FB.howtoHtml = howtoHtml;
  global.FortsBasis = FB;
})(typeof window !== "undefined" ? window : globalThis);
