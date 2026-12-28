/* Financial Velocity vs GDP/M2 — DATA.financialVelocity + SVG */
(function (global) {
  "use strict";

  const FV = global.FinancialVelocity || {};

  function pageData() {
    try {
      if (typeof DATA !== "undefined" && DATA) return DATA;
    } catch (_) {}
    return global.DATA || {};
  }

  function pack() {
    return pageData().financialVelocity || null;
  }

  function esc(v) {
    return String(v == null ? "" : v)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function fmtSigned(v, digits) {
    if (v == null || Number.isNaN(Number(v))) return "—";
    const n = Number(v);
    const s = n > 0 ? "+" : "";
    return s + n.toLocaleString("ru-RU", { minimumFractionDigits: digits, maximumFractionDigits: digits }) + "%";
  }

  function nicePad(min, max) {
    if (!(isFinite(min) && isFinite(max))) return { min: -1, max: 1 };
    if (min === max) {
      const d = Math.abs(min) * 0.1 || 1;
      return { min: min - d, max: max + d };
    }
    const pad = (max - min) * 0.1;
    return { min: min - pad, max: max + pad };
  }

  function pathFrom(pts, xAt, yAt) {
    if (!pts.length) return "";
    let d = "M" + xAt(0) + "," + yAt(pts[0].v);
    for (let i = 1; i < pts.length; i++) d += "L" + xAt(i) + "," + yAt(pts[i].v);
    return d;
  }

  const PHASE_LABEL = {
    1: "Фаза I · импульс ликвидности",
    2: "Фаза II · синхронное расширение",
    3: "Фаза III · опережающее торможение",
    4: "Фаза IV · сжатие цикла",
  };

  const PHASE_FILL = { 1: "#7e57c2", 2: "#43a047", 3: "#ffb300", 4: "#e53935" };

  function dualAxisChart(series, phaseId) {
    const rows = (series || []).filter(function (r) {
      return r.fin_pring_net != null || r.v_macro_yoy_smooth != null || r.gdp_yoy != null;
    });
    if (rows.length < 3) {
      return '<div class="fv-empty">Недостаточно истории для графика (нужен ряд с 2021 г.).</div>';
    }
    const tail = rows.slice(-36);
    const finPts = [];
    const macroPts = [];
    const gdpPts = [];
    tail.forEach(function (r) {
      const d = r.month;
      if (r.fin_pring_net != null) finPts.push({ d: d, v: Number(r.fin_pring_net) });
      if (r.v_macro_yoy_smooth != null) macroPts.push({ d: d, v: Number(r.v_macro_yoy_smooth) });
      if (r.gdp_yoy != null) gdpPts.push({ d: d, v: Number(r.gdp_yoy) });
    });
    const w = 640;
    const h = 200;
    const pad = { l: 44, r: 44, t: 14, b: 22 };
    const iw = w - pad.l - pad.r;
    const ih = h - pad.t - pad.b;
    const n = tail.length;
    const xAt = function (i) {
      return pad.l + (n <= 1 ? 0 : (i / (n - 1)) * iw);
    };
    const finVals = finPts.map(function (p) {
      return p.v;
    });
    const rightVals = macroPts.map(function (p) {
      return p.v;
    }).concat(
      gdpPts.map(function (p) {
        return p.v;
      })
    );
    const rngL = nicePad(Math.min.apply(null, finVals), Math.max.apply(null, finVals));
    const rngR = nicePad(Math.min.apply(null, rightVals), Math.max.apply(null, rightVals));
    const yL = function (v) {
      return pad.t + ih - ((v - rngL.min) / (rngL.max - rngL.min || 1)) * ih;
    };
    const yR = function (v) {
      return pad.t + ih - ((v - rngR.min) / (rngR.max - rngR.min || 1)) * ih;
    };
    const finPath = finPts.map(function (p, i) {
      const idx = tail.findIndex(function (r) {
        return r.month === p.d;
      });
      return { i: idx, v: p.v };
    });
    const macroPath = macroPts.map(function (p) {
      const idx = tail.findIndex(function (r) {
        return r.month === p.d;
      });
      return { i: idx, v: p.v };
    });
    const gdpPath = gdpPts.map(function (p) {
      const idx = tail.findIndex(function (r) {
        return r.month === p.d;
      });
      return { i: idx, v: p.v };
    });
    const bandW = iw * 0.22;
    const bandX = pad.l + iw - bandW;
    const fill = PHASE_FILL[phaseId] || "#90a4ae";
    let svg =
      '<svg class="fv-chart" viewBox="0 0 ' +
      w +
      " " +
      h +
      '" role="img" aria-label="Темп рынков — насколько облигации, акции и сырьё растут быстрее экономики">' +
      '<rect class="fv-phase-band" x="' +
      bandX +
      '" y="' +
      pad.t +
      '" width="' +
      bandW +
      '" height="' +
      ih +
      '" fill="' +
      fill +
      '"/>' +
      '<line class="fv-axis" x1="' +
      pad.l +
      '" y1="' +
      (pad.t + ih) +
      '" x2="' +
      (pad.l + iw) +
      '" y2="' +
      (pad.t + ih) +
      '"/>' +
      '<line class="fv-zero" x1="' +
      pad.l +
      '" y1="' +
      yL(0) +
      '" x2="' +
      (pad.l + iw) +
      '" y2="' +
      yL(0) +
      '"/>';
    if (finPath.length >= 2) {
      svg +=
        '<path class="fv-line-fin" d="' +
        pathFrom(
          finPath,
          function (j) {
            return xAt(finPath[j].i);
          },
          function (v) {
            return yL(v);
          }
        ) +
        '"/>';
    }
    if (macroPath.length >= 2) {
      svg +=
        '<path class="fv-line-macro" d="' +
        pathFrom(
          macroPath,
          function (j) {
            return xAt(macroPath[j].i);
          },
          function (v) {
            return yR(v);
          }
        ) +
        '"/>';
    }
    if (gdpPath.length >= 2) {
      svg +=
        '<path class="fv-line-gdp" d="' +
        pathFrom(
          gdpPath,
          function (j) {
            return xAt(gdpPath[j].i);
          },
          function (v) {
            return yR(v);
          }
        ) +
        '"/>';
    }
    svg +=
      '<text class="fv-ylabel" x="4" y="' +
      (pad.t + 8) +
      '">темп %</text>' +
      '<text class="fv-ylabel-r" x="' +
      (w - 4) +
      '" y="' +
      (pad.t + 8) +
      '" text-anchor="end">экономика %</text>' +
      '<text class="fv-xlab" x="' +
      pad.l +
      '" y="' +
      (h - 4) +
      '">' +
      esc(tail[0].month) +
      "</text>" +
      '<text class="fv-xlab" x="' +
      (pad.l + iw) +
      '" y="' +
      (h - 4) +
      '" text-anchor="end">' +
      esc(tail[tail.length - 1].month) +
      "</text></svg>";
    return (
      '<div class="fv-chart-wrap">' +
      svg +
      '<div class="fv-chart-leg">' +
      '<span class="fv-leg-fin">Темп рынков — насколько облигации, акции и сырьё растут быстрее экономики</span>' +
      '<span class="fv-leg-macro">Оборот денег в экономике г/г</span>' +
      '<span class="fv-leg-gdp">Рост экономики г/г (ВВП)</span>' +
      "</div></div>"
    );
  }

  function howtoHtml() {
    return (
      '<details class="fv-howto"><summary>? Модель Мартина Принга и цепочка инфляции (РФ)</summary><div>' +
      "<p><strong>A. Темп рынков vs экономика</strong> — насколько облигации, акции и сырьё растут быстрее экономики. Это ранний фильтр цикла, не вес стратегии 0.55/0.20/0.25.</p>" +
      "<p><strong>B. Оборот денег в экономике</strong> — сколько раз деньги «прокручиваются»: экономика к денежной массе, на графике изменение за год.</p>" +
      "<p><strong>C. Цепочка инфляции</strong>: золото → сырьё → оптовые цены → цены в магазинах. Кто растёт первым — тот раньше в цикле.</p>" +
      "<p><strong>D. Сырьё vs инфляция</strong> — сырьё минус рост цен. Если сырьё сильно отстало, инфляция часто потом ускоряется.</p>" +
      "<p><strong>E. Денежная масса как тормоз</strong> — подпись, не отдельный вес: если денег в стране прибывает медленнее, чем растут цены, волна инфляции душится.</p>" +
      "<p>Обороты: акции, ОФЗ, корп. облигации, денежный рынок. Фазы: (I) рынки вверх при слабой экономике; (II) оба в плюсе; (III) рынки уже вниз; (IV) сжатие.</p>" +
      '<p class="fv-disc">Не ИИР.</p></div></details>'
    );
  }

  function tableHtml(p) {
    const rows = p.table || [];
    if (!rows.length) return "";
    return (
      '<div class="fv-grid">' +
      rows
        .map(function (r) {
          return (
            '<div class="fv-item"><b>' +
            esc(r.id) +
            " · " +
            esc(r.title || "") +
            "</b>" +
            esc(r.text || "") +
            "</div>"
          );
        })
        .join("") +
      "</div>"
    );
  }

  function splitHtml(v) {
    const s = (v && v.split) || {};
    const fmtBn = function (x) {
      if (x == null || Number.isNaN(Number(x))) return "—";
      return Number(x).toLocaleString("ru-RU", { maximumFractionDigits: 1 }) + " млрд";
    };
    return (
      '<div class="fv-split">' +
      "<span>акции " +
      fmtBn(s.tqbr) +
      "</span><span>ОФЗ " +
      fmtBn(s.tqob) +
      "</span><span>корп. облигации " +
      fmtBn(s.tqcb) +
      "</span><span>денежный рынок " +
      fmtBn(s.mm) +
      "</span>" +
      (s.as_of ? "<span>оборот " + esc(s.as_of) + "</span>" : "") +
      "</div>"
    );
  }

  function renderMacro(hostId) {
    const node = typeof hostId === "string" ? document.getElementById(hostId) : hostId;
    if (!node) return;
    const p = pack();
    if (!p || (!p.series || !p.series.length) && !p.ok) {
      node.innerHTML =
        '<p class="fv-empty">' + esc((p && p.error) || (p && p.note) || "Нет данных по темпу рынков.") + "</p>";
      return;
    }
    const v = p.verdict || {};
    const phase = Number(v.phase_id || p.phase_id || 0);
    const asOf = v.as_of || p.as_of_m2 || "—";
    const gdpYear = p.as_of_gdp ? "ВВП до " + p.as_of_gdp : "ВВП с лагом";
    const last = (p.series && p.series[p.series.length - 1]) || {};
    node.innerHTML =
      '<div class="fv-card">' +
      '<div class="fv-head"><h3>Темп рынков и оборот денег в экономике (Принг)</h3>' +
      '<span class="fv-meta">срез денежной массы: ' +
      esc(asOf) +
      " · " +
      esc(gdpYear) +
      (p.updated_at ? " · " + esc(p.updated_at) : "") +
      (p.ok === false ? " · кэш" : "") +
      "</span></div>" +
      '<p class="fv-concept">Темп рынков — насколько облигации, акции и сырьё растут быстрее экономики</p>' +
      '<div class="fv-verdict" data-phase="' +
      phase +
      '"><strong>' +
      esc(v.headline || PHASE_LABEL[phase] || "Фаза —") +
      "</strong>" +
      esc(v.phase_text || p.phase_text || "") +
      '<p class="fv-hint"><b>Где больше торгуют:</b> ' +
      esc(v.destination || "—") +
      " — " +
      esc(v.liquidity_hint || "") +
      " · темп рынков " +
      esc(fmtSigned(last.fin_pring_net, 1)) +
      " · оборот денег " +
      esc(fmtSigned(last.v_macro_yoy_smooth, 1)) +
      "</p></div>" +
      splitHtml(v) +
      dualAxisChart(p.series, phase) +
      tableHtml(p) +
      howtoHtml() +
      "</div>";
  }

  function renderAll() {
    renderMacro("fvMacroHost");
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", renderAll);
  } else {
    renderAll();
  }

  FV.pack = pack;
  FV.renderMacro = renderMacro;
  FV.renderAll = renderAll;
  global.FinancialVelocity = FV;
})(typeof window !== "undefined" ? window : globalThis);