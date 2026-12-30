/* Макро-пульс РФ — DATA.macroPulse + SVG charts */
(function (global) {
  "use strict";

  const MP = global.MacroPulse || {};

  function pageData() {
    try {
      if (typeof DATA !== "undefined" && DATA) return DATA;
    } catch (_) {}
    return global.DATA || {};
  }

  function pack() {
    return pageData().macroPulse || null;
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
      '<details class="mp-howto" id="mpHowto">' +
      "<summary>? Как читать эти 5 макро-индикаторов РФ</summary>" +
      "<div>" +
      "<p>Это наши макро-индикаторы для рынка РФ: формулы, окна и пороги подобраны нами. " +
      "Блок смотрит на ставки, инфляционные ожидания долгового рынка, бюджетный поток от нефти, " +
      "кредитный цикл и долларизацию сбережений. В каждой карточке — график за 12–24 месяца / ~250 сессий.</p>" +
      "<h4>1. Ожидания ставки ЦБ (КБД 1Y − RUSFAR)</h4>" +
      "<ul>" +
      "<li><strong>Что:</strong> спред годовой ОФЗ к ставке денежного рынка.</li>" +
      "<li><strong>Пороги:</strong> &lt; −1 п.п. — рынок заложил смягчение; &gt; +0.5 — ждёт ужесточения.</li>" +
      "</ul>" +
      "<h4>2. Реальная доходность и Breakeven (ОФЗ-ПД vs ОФЗ-ИН)</h4>" +
      "<ul>" +
      "<li><strong>Что:</strong> breakeven = номинал сопоставимой дюрации − реальный YTM линкеров.</li>" +
      "<li><strong>Сигнал:</strong> реальная ставка &gt; +5% — исторически сильная точка входа в ОФЗ-ИН.</li>" +
      "</ul>" +
      "<h4>3. Рублёвая цена барреля (Brent × USD/RUB)</h4>" +
      "<ul>" +
      "<li><strong>Ориентиры:</strong> &lt; 6 000 ₽ — зона риска бюджета; &gt; 7 500 ₽ — комфортный поток.</li>" +
      "</ul>" +
      "<h4>4. Кредитный импульс</h4>" +
      "<ul>" +
      "<li><strong>Что:</strong> изменение годового темпа прироста кредитного портфеля (ЦБ).</li>" +
      "<li><strong>Сигнал:</strong> разворот вверх из минуса — опережающий спрос на 6–9 мес.; падение — охлаждение циклов.</li>" +
      "</ul>" +
      "<h4>5. Долларизация сбережений ((M2X − M2) / M2X)</h4>" +
      "<ul>" +
      "<li><strong>Рост доли FX:</strong> давление на рубль; <strong>снижение:</strong> переток в рублёвые вклады/ОФЗ.</li>" +
      "</ul>" +
      "<p class=\"mp-disc\">Не является индивидуальной инвестиционной рекомендацией (не ИИР).</p>" +
      "</div></details>"
    );
  }

  function nicePad(min, max) {
    if (!(isFinite(min) && isFinite(max))) return { min: 0, max: 1 };
    if (min === max) {
      const d = Math.abs(min) * 0.05 || 1;
      return { min: min - d, max: max + d };
    }
    const pad = (max - min) * 0.1;
    return { min: min - pad, max: max + pad };
  }

  function chartFrame(w, h, pad) {
    return { w: w, h: h, l: pad.l, r: pad.r, t: pad.t, b: pad.b, iw: w - pad.l - pad.r, ih: h - pad.t - pad.b };
  }

  function pathFrom(pts, xAt, yAt) {
    if (!pts.length) return "";
    let d = "M" + xAt(0) + "," + yAt(pts[0].v);
    for (let i = 1; i < pts.length; i++) d += "L" + xAt(i) + "," + yAt(pts[i].v);
    return d;
  }

  function svgOpen(f, title) {
    return (
      '<svg class="mp-chart" viewBox="0 0 ' +
      f.w +
      " " +
      f.h +
      '" role="img" aria-label="' +
      esc(title || "график") +
      '">'
    );
  }

  function chartLineZero(ch) {
    const series = (ch && ch.series) || [];
    if (series.length < 2) return '<div class="mp-chart-empty">Нет ряда</div>';
    const f = chartFrame(300, 96, { l: 4, r: 4, t: 6, b: 14 });
    const vals = series.map(function (p) {
      return Number(p.v);
    });
    const lo = ch.lo != null ? Number(ch.lo) : null;
    const hi = ch.hi != null ? Number(ch.hi) : null;
    const zero = ch.zero != null ? Number(ch.zero) : 0;
    let vmin = Math.min(zero, Math.min.apply(null, vals));
    let vmax = Math.max(zero, Math.max.apply(null, vals));
    if (lo != null) vmin = Math.min(vmin, lo);
    if (hi != null) vmax = Math.max(vmax, hi);
    const rng = nicePad(vmin, vmax);
    const n = series.length;
    const xAt = function (i) {
      return f.l + (n <= 1 ? 0 : (i / (n - 1)) * f.iw);
    };
    const yAt = function (v) {
      return f.t + f.ih - ((v - rng.min) / (rng.max - rng.min || 1)) * f.ih;
    };
    let guides = "";
    guides +=
      '<line class="mp-zero" x1="' +
      f.l +
      '" y1="' +
      yAt(zero) +
      '" x2="' +
      (f.l + f.iw) +
      '" y2="' +
      yAt(zero) +
      '"/>';
    if (lo != null) {
      guides +=
        '<line class="mp-band" x1="' +
        f.l +
        '" y1="' +
        yAt(lo) +
        '" x2="' +
        (f.l + f.iw) +
        '" y2="' +
        yAt(lo) +
        '"/>';
    }
    if (hi != null) {
      guides +=
        '<line class="mp-band" x1="' +
        f.l +
        '" y1="' +
        yAt(hi) +
        '" x2="' +
        (f.l + f.iw) +
        '" y2="' +
        yAt(hi) +
        '"/>';
    }
    return (
      '<div class="mp-chart-wrap">' +
      svgOpen(f, ch.label || "линия") +
      guides +
      '<path class="mp-line" d="' +
      pathFrom(series, xAt, yAt) +
      '"/>' +
      '<text class="mp-xlab" x="' +
      f.l +
      '" y="' +
      (f.h - 2) +
      '">' +
      esc((series[0].d || "").slice(0, 7)) +
      "</text>" +
      '<text class="mp-xlab mp-xlab-r" x="' +
      (f.l + f.iw) +
      '" y="' +
      (f.h - 2) +
      '">' +
      esc((series[n - 1].d || "").slice(0, 7)) +
      "</text>" +
      "</svg></div>"
    );
  }

  function chartLineBands(ch) {
    return chartLineZero(ch);
  }

  function chartAreaLine(ch) {
    const series = (ch && ch.series) || [];
    if (series.length < 2) return '<div class="mp-chart-empty">Нет ряда</div>';
    const f = chartFrame(300, 96, { l: 4, r: 4, t: 6, b: 14 });
    const vals = series.map(function (p) {
      return Number(p.v);
    });
    const rng = nicePad(Math.min.apply(null, vals), Math.max.apply(null, vals));
    const n = series.length;
    const xAt = function (i) {
      return f.l + (n <= 1 ? 0 : (i / (n - 1)) * f.iw);
    };
    const yAt = function (v) {
      return f.t + f.ih - ((v - rng.min) / (rng.max - rng.min || 1)) * f.ih;
    };
    const line = pathFrom(series, xAt, yAt);
    const area =
      line +
      "L" +
      xAt(n - 1) +
      "," +
      (f.t + f.ih) +
      "L" +
      xAt(0) +
      "," +
      (f.t + f.ih) +
      "Z";
    return (
      '<div class="mp-chart-wrap">' +
      svgOpen(f, ch.label || "доля FX") +
      '<path class="mp-area" d="' +
      area +
      '"/>' +
      '<path class="mp-line" d="' +
      line +
      '"/>' +
      '<text class="mp-xlab" x="' +
      f.l +
      '" y="' +
      (f.h - 2) +
      '">' +
      esc((series[0].d || "").slice(0, 7)) +
      "</text>" +
      '<text class="mp-xlab mp-xlab-r" x="' +
      (f.l + f.iw) +
      '" y="' +
      (f.h - 2) +
      '">' +
      esc((series[n - 1].d || "").slice(0, 7)) +
      "</text>" +
      "</svg></div>"
    );
  }

  function chartDual(ch) {
    const bei = (ch && ch.bei) || [];
    const real = (ch && ch.real) || [];
    if (bei.length < 2) return '<div class="mp-chart-empty">Нет ряда breakeven</div>';
    const f = chartFrame(300, 96, { l: 4, r: 4, t: 6, b: 14 });
    const n = Math.min(bei.length, real.length || bei.length);
    const beiU = bei.slice(-n);
    const realU = real.length ? real.slice(-n) : [];
    const vals = beiU.concat(realU).map(function (p) {
      return Number(p.v);
    });
    const rng = nicePad(Math.min.apply(null, vals), Math.max.apply(null, vals));
    const xAt = function (i) {
      return f.l + (n <= 1 ? 0 : (i / (n - 1)) * f.iw);
    };
    const yAt = function (v) {
      return f.t + f.ih - ((v - rng.min) / (rng.max - rng.min || 1)) * f.ih;
    };
    let extra = "";
    if (realU.length >= 2) {
      extra = '<path class="mp-line mp-line-real" d="' + pathFrom(realU, xAt, yAt) + '"/>';
    }
    if (ch.real_hi != null) {
      extra +=
        '<line class="mp-band" x1="' +
        f.l +
        '" y1="' +
        yAt(Number(ch.real_hi)) +
        '" x2="' +
        (f.l + f.iw) +
        '" y2="' +
        yAt(Number(ch.real_hi)) +
        '"/>';
    }
    return (
      '<div class="mp-chart-wrap">' +
      svgOpen(f, "breakeven / real") +
      extra +
      '<path class="mp-line" d="' +
      pathFrom(beiU, xAt, yAt) +
      '"/>' +
      "</svg>" +
      '<div class="mp-chart-leg"><span class="mp-leg-bei"></span> breakeven · <span class="mp-leg-real"></span> real YTM</div>' +
      "</div>"
    );
  }

  function chartBarsZero(ch) {
    const bars = (ch && ch.bars) || [];
    if (!bars.length) return '<div class="mp-chart-empty">Нет импульса</div>';
    const f = chartFrame(300, 96, { l: 4, r: 4, t: 6, b: 14 });
    const vals = bars.map(function (b) {
      return Number(b.v);
    });
    const vmin = Math.min(0, Math.min.apply(null, vals));
    const vmax = Math.max(0, Math.max.apply(null, vals));
    const rng = nicePad(vmin, vmax);
    const n = bars.length;
    const gap = 1.2;
    const bw = Math.max(2, (f.iw - gap * (n - 1)) / n);
    const y0 = f.t + f.ih - ((0 - rng.min) / (rng.max - rng.min || 1)) * f.ih;
    const yAt = function (v) {
      return f.t + f.ih - ((v - rng.min) / (rng.max - rng.min || 1)) * f.ih;
    };
    let rects = "";
    bars.forEach(function (b, i) {
      const v = Number(b.v);
      const y = yAt(v);
      const top = Math.min(y, y0);
      const hh = Math.max(1, Math.abs(y - y0));
      const x = f.l + i * (bw + gap);
      const tone = b.tone || (v > 0 ? "bull" : v < 0 ? "bear" : "neutral");
      rects +=
        '<rect class="mp-bar mp-bar-' +
        tone +
        '" x="' +
        x +
        '" y="' +
        top +
        '" width="' +
        bw +
        '" height="' +
        hh +
        '"><title>' +
        esc(b.d + ": " + v.toFixed(2)) +
        "</title></rect>";
    });
    return (
      '<div class="mp-chart-wrap">' +
      svgOpen(f, "кредитный импульс") +
      '<line class="mp-zero" x1="' +
      f.l +
      '" y1="' +
      y0 +
      '" x2="' +
      (f.l + f.iw) +
      '" y2="' +
      y0 +
      '"/>' +
      rects +
      "</svg></div>"
    );
  }

  function chartHtml(ind) {
    const ch = ind.chart || {};
    const kind = ch.kind || "";
    if (kind === "line_zero" || kind === "line_bands") return chartLineZero(ch);
    if (kind === "area_line") return chartAreaLine(ch);
    if (kind === "dual_line") return chartDual(ch);
    if (kind === "bars_zero") return chartBarsZero(ch);
    return '<div class="mp-chart-empty">—</div>';
  }

  function cardHtml(ind) {
    const tone = ind.tone || "na";
    const digits = ind.unit === "₽/барр." ? 0 : ind.unit === "%" ? 2 : 2;
    const unit =
      ind.unit === "п.п."
        ? " п.п."
        : ind.unit === "₽/барр."
          ? " ₽"
          : ind.unit === "%"
            ? "%"
            : ind.unit
              ? " " + ind.unit
              : "";
    const chg =
      ind.chg_1m == null
        ? ""
        : '<span class="mp-chg">Δ1м ' +
          esc(fmtSigned(ind.chg_1m, ind.unit === "₽/барр." ? 0 : 2)) +
          (ind.unit === "п.п." ? " п.п." : ind.unit === "%" ? " п.п." : "") +
          "</span>";
    const sub = ind.subtitle ? '<div class="mp-ind-sub">' + esc(ind.subtitle) + "</div>" : "";
    const extra =
      ind.real_yield != null
        ? '<div class="mp-ind-extra">real ' + esc(fmt(ind.real_yield, 2)) + "%</div>"
        : "";
    return (
      '<article class="mp-ind" data-tone="' +
      esc(tone) +
      '" data-id="' +
      esc(ind.id || "") +
      '">' +
      '<div class="mp-ind-k">' +
      esc(ind.title || ind.id) +
      "</div>" +
      sub +
      '<div class="mp-ind-v">' +
      esc(ind.value == null ? "—" : fmtSigned(ind.value, digits) + unit) +
      "</div>" +
      chg +
      extra +
      chartHtml(ind) +
      '<p class="mp-ind-act"><strong>Что делать:</strong> ' +
      esc(ind.action || "—") +
      "</p>" +
      "</article>"
    );
  }

  function assetRacePack() {
    return pageData().assetRace || null;
  }

  function assetRaceHtml() {
    const race = assetRacePack();
    if (!race || !race.ok || !(race.points || []).length) {
      return (
        '<article class="mp-ind mp-race" data-tone="na">' +
        '<div class="mp-ind-k">Деньги, облигации и акции</div>' +
        '<p class="mp-empty">Нет ряда LQDT, RGBITR и MCFTR.</p>' +
        "</article>"
      );
    }
    const last = race.last || {};
    function ret(v) {
      if (v == null || Number.isNaN(Number(v))) return "—";
      const n = Number(v);
      return (n > 0 ? "+" : "") + fmt(n, 2) + "%";
    }
    return (
      '<article class="mp-ind mp-race" data-tone="neutral" data-id="asset-race">' +
      '<div class="mp-ind-k">Деньги, облигации и акции</div>' +
      '<div class="mp-ind-sub">Полная доходность от ' +
      esc(race.start || "") +
      " · закрытия Мосбиржи</div>" +
      '<div class="mp-race-legend">' +
      '<span><i class="mp-race-lq"></i>LQDT ' +
      esc(ret(last.lqdtRet)) +
      "</span>" +
      '<span><i class="mp-race-rg"></i>RGBITR ' +
      esc(ret(last.rgbitrRet)) +
      "</span>" +
      '<span><i class="mp-race-mc"></i>MCFTR ' +
      esc(ret(last.mcftrRet)) +
      "</span>" +
      "</div>" +
      assetRaceChart(race) +
      '<p class="mp-ind-act">LQDT — денежный рынок, RGBITR — ОФЗ с купонами, MCFTR — акции с дивидендами. Срез ' +
      esc(race.asOf || "") +
      ".</p>" +
      "</article>"
    );
  }

  function assetRaceChart(race) {
    const pts = race.points || [];
    const base = pts[0];
    const rows = pts.map(function (p) {
      return {
        d: p.d,
        lq: (Number(p.lq) / Number(base.lq) - 1) * 100,
        rg: (Number(p.rg) / Number(base.rg) - 1) * 100,
        mc: (Number(p.mc) / Number(base.mc) - 1) * 100,
      };
    });
    const f = chartFrame(320, 132, { l: 8, r: 8, t: 8, b: 18 });
    let ymin = 0;
    let ymax = 0;
    rows.forEach(function (r) {
      ymin = Math.min(ymin, r.lq, r.rg, r.mc);
      ymax = Math.max(ymax, r.lq, r.rg, r.mc);
    });
    const rng = nicePad(ymin, ymax);
    const xAt = function (i) {
      return f.l + (rows.length === 1 ? 0 : (i / (rows.length - 1)) * f.iw);
    };
    const yAt = function (v) {
      return f.t + f.ih - ((v - rng.min) / (rng.max - rng.min || 1)) * f.ih;
    };
    function path(key) {
      return rows
        .map(function (r, i) {
          return (i ? "L" : "M") + xAt(i).toFixed(1) + " " + yAt(r[key]).toFixed(1);
        })
        .join(" ");
    }
    const y0 = yAt(0);
    const first = rows[0] ? rows[0].d : "";
    const last = rows.length ? rows[rows.length - 1].d : "";
    return (
      '<div class="mp-chart-wrap">' +
      svgOpen(f, "доходность LQDT RGBITR MCFTR") +
      '<line class="mp-zero" x1="' +
      f.l +
      '" y1="' +
      y0 +
      '" x2="' +
      (f.l + f.iw) +
      '" y2="' +
      y0 +
      '"/>' +
      '<path class="mp-race-line mp-race-mc" d="' +
      path("mc") +
      '"/>' +
      '<path class="mp-race-line mp-race-rg" d="' +
      path("rg") +
      '"/>' +
      '<path class="mp-race-line mp-race-lq" d="' +
      path("lq") +
      '"/>' +
      '<text class="mp-xlab" x="' +
      f.l +
      '" y="' +
      (f.h - 3) +
      '">' +
      esc(first) +
      "</text>" +
      '<text class="mp-xlab mp-xlab-r" x="' +
      (f.l + f.iw) +
      '" y="' +
      (f.h - 3) +
      '">' +
      esc(last) +
      "</text>" +
      "</svg></div>"
    );
  }

  function renderMacro(host) {
    const node = typeof host === "string" ? document.getElementById(host) : host;
    if (!node) return;
    const p = pack();
    if (!p || !p.ok) {
      node.innerHTML =
        '<div class="mp-card"><div class="mp-head"><h3>Макро-пульс РФ: Ставки, Бюджет, Кредит и Валюта</h3></div>' +
        '<p class="mp-empty">' +
        esc((p && p.note) || "Нет данных Макро-пульса (soft-fail).") +
        "</p>" +
        '<div class="mp-grid">' +
        assetRaceHtml() +
        "</div>" +
        howtoHtml() +
        "</div>";
      return;
    }
    const v = p.verdict || {};
    const cards = (p.indicators || []).map(cardHtml).join("") + assetRaceHtml();
    node.innerHTML =
      '<div class="mp-card" id="mpMacroCard">' +
      '<div class="mp-head">' +
      "<h3>Макро-пульс РФ: Ставки, Бюджет, Кредит и Валюта</h3>" +
      '<span class="mp-meta">' +
      esc(p.as_of || "") +
      (p.stale ? " · кэш" : "") +
      " · " +
      esc(v.title || "") +
      "</span>" +
      "</div>" +
      '<div class="mp-verdict" data-tone="' +
      esc(v.tone || "neutral") +
      '"><strong>' +
      esc(v.title || "—") +
      "</strong>" +
      esc(v.text || "") +
      "</div>" +
      '<div class="mp-grid">' +
      cards +
      "</div>" +
      howtoHtml() +
      '<p class="mp-disc">' +
      esc(p.disclaimer || "Не ИИР.") +
      "</p>" +
      "</div>";
  }

  function renderAlmanac(host) {
    const node = typeof host === "string" ? document.getElementById(host) : host;
    if (!node) return;
    const p = pack();
    if (!p || !p.ok) {
      node.innerHTML = '<p class="mp-empty">' + esc((p && p.note) || "Нет данных Макро-пульса.") + "</p>";
      return;
    }
    const v = p.verdict || {};
    const body = (p.indicators || [])
      .map(function (ind) {
        return (
          '<tr data-tone="' +
          esc(ind.tone || "na") +
          '">' +
          "<td>" +
          esc(ind.title || ind.id) +
          "</td>" +
          '<td class="num">' +
          esc(ind.value == null ? "—" : fmtSigned(ind.value, 2)) +
          "</td>" +
          "<td>" +
          esc(ind.zone || "—") +
          "</td>" +
          '<td class="mp-act">' +
          esc(ind.action || "—") +
          "</td>" +
          "</tr>"
        );
      })
      .join("");
    node.innerHTML =
      '<div class="mp-almanac-wrap">' +
      '<p class="hint">Макро-пульс: <strong>' +
      esc(v.title || "—") +
      "</strong> — " +
      esc(v.text || "") +
      " · срез " +
      esc(p.as_of || "") +
      "</p>" +
      '<table class="mp-almanac-table"><thead><tr>' +
      '<th>Индикатор</th><th class="num">Значение</th><th>Зона</th><th>Что делать</th>' +
      "</tr></thead><tbody>" +
      body +
      "</tbody></table></div>";
  }

  function markdownBlock() {
    const p = pack();
    if (!p || !p.ok) return "";
    const v = p.verdict || {};
    const lines = [
      "## Макро-пульс РФ: Ставки, Бюджет, Кредит и Валюта",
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
    renderMacro("mpMacroHost");
    renderAlmanac("mpAlmanacHost");
  }

  function init() {
    renderAll();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }

  MP.pack = pack;
  MP.renderMacro = renderMacro;
  MP.renderAlmanac = renderAlmanac;
  MP.renderAll = renderAll;
  MP.markdownBlock = markdownBlock;
  global.MacroPulse = MP;
})(typeof window !== "undefined" ? window : globalThis);
