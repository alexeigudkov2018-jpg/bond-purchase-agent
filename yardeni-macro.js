/* Наш макро-барометр рынка РФ — DATA.yardeniMacro + SVG charts. Общая идея — Эдвард Ярдени. */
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
      "<summary>? Как читать наши 4 макро-индикатора рынка РФ</summary>" +
      "<div>" +
      "<p>Это наши индикаторы для рынка РФ: формулы, веса, окна и пропорции разработаны и откалиброваны нами. " +
      "У Эдварда Ярдени взята только общая макро-идея: сырьевой цикл, оценка акций против облигаций, избыточная ликвидность и ширина участия. " +
      "Данные — ЦБ и Мосбиржа. В каждой карточке график переключается: 6м, 1г или вся доступная история. Сигнал считается по нашей шкале РФ.</p>" +
      "<h4>1. Индекс Бум-Спада (реальное сырьё / ИПЦ)</h4>" +
      "<ul>" +
      "<li><strong>Что:</strong> корзина 0.5·MOEXMM + 0.5·Brent₽, делённая на индекс ИПЦ; кривая + SMA50.</li>" +
      "<li><strong>Почему в РФ:</strong> экспортёры и бюджет чувствительны к реальной цене сырья.</li>" +
      "<li><strong>Сигнал:</strong> выше SMA50 и растёт — промышленный бум / опережающий рост прибылей; ниже — охлаждение спроса.</li>" +
      "</ul>" +
      "<h4>2. Модель оценки РФ (E/P vs КБД 10Y)</h4>" +
      "<ul>" +
      "<li><strong>Что:</strong> доходность прибыли рынка (E/P = 1/P/E) против ставки КБД 10Y; на графике — две кривые или спред.</li>" +
      "<li><strong>Пороги:</strong> спред &gt; +3.5% — акции дёшевы vs ОФЗ; 0…+3.5% — паритет; &lt; 0 — ОФЗ математически выгоднее.</li>" +
      "</ul>" +
      "<h4>3. Денежный фонтан (М2 − ИПЦ)</h4>" +
      "<ul>" +
      "<li><strong>Что:</strong> Excess Liquidity = М2 г/г − ИПЦ г/г; столбцы по месяцам за 2 года.</li>" +
      "<li><strong>Цвета:</strong> зелёные &gt; +5%; жёлтые 0…+5%; красные &lt; 0%.</li>" +
      "<li><strong>Сигнал:</strong> &gt; +5% — фонтан открыт; &lt; 0 — денежный голод / жёсткость ЦБ.</li>" +
      "</ul>" +
      "<h4>4. Широта (MCXSM / MOEXBC)</h4>" +
      "<ul>" +
      "<li><strong>Что:</strong> второй эшелон против голубых фишек + SMA50.</li>" +
      "<li><strong>Сигнал:</strong> выше SMA50 и растёт — здоровый широкий рынок; падает — узкий рынок, риск коррекции.</li>" +
      "</ul>" +
      "<h4>Как сочетать</h4>" +
      "<ul>" +
      "<li>3–4 бычьих — режим модели: конструктивный макро-фон.</li>" +
      "<li>2 бычьих — режим модели: смешанный макро-фон.</li>" +
      "<li>0–1 бычий при 2+ медвежьих — режим модели: защитный макро-фон — исторически приоритет ОФЗ и жёсткая фильтрация акций.</li>" +
      "</ul>" +
      "<p class=\"yd-disc\">Не является индивидуальной инвестиционной рекомендацией (не ИИР).</p>" +
      "</div></details>"
    );
  }

  /* ─── SVG helpers ─────────────────────────────────────────────────────── */

  function nicePad(min, max) {
    if (!(isFinite(min) && isFinite(max))) return { min: 0, max: 1 };
    if (min === max) {
      const d = Math.abs(min) * 0.05 || 1;
      return { min: min - d, max: max + d };
    }
    const pad = (max - min) * 0.08;
    return { min: min - pad, max: max + pad };
  }

  function pathFrom(pts, xAt, yAt) {
    if (!pts.length) return "";
    let d = "M" + xAt(0) + "," + yAt(pts[0].v);
    for (let i = 1; i < pts.length; i++) d += "L" + xAt(i) + "," + yAt(pts[i].v);
    return d;
  }

  function chartFrame(w, h, pad) {
    return { w: w, h: h, l: pad.l, r: pad.r, t: pad.t, b: pad.b, iw: w - pad.l - pad.r, ih: h - pad.t - pad.b };
  }

  function svgOpen(f, title) {
    return (
      '<svg class="yd-chart" viewBox="0 0 ' +
      f.w +
      " " +
      f.h +
      '" role="img" aria-label="' +
      esc(title || "график") +
      '">'
    );
  }

  function axisBaseline(f) {
    return (
      '<line class="yd-axis" x1="' +
      f.l +
      '" y1="' +
      (f.t + f.ih) +
      '" x2="' +
      (f.l + f.iw) +
      '" y2="' +
      (f.t + f.ih) +
      '"/>'
    );
  }

  function chartLineSma(ch) {
    const series = (ch && ch.series) || [];
    const sma = (ch && ch.sma50) || [];
    if (series.length < 2) {
      return '<div class="yd-chart-empty">Нет ряда для графика</div>';
    }
    const f = chartFrame(320, 110, { l: 6, r: 6, t: 8, b: 16 });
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
    // Align SMA to series dates (SMA shorter)
    let smaPath = "";
    if (sma.length >= 2) {
      const dateIx = {};
      series.forEach(function (p, i) {
        dateIx[p.d] = i;
      });
      const aligned = [];
      sma.forEach(function (p) {
        if (dateIx[p.d] != null) aligned.push({ i: dateIx[p.d], v: Number(p.v) });
      });
      if (aligned.length >= 2) {
        smaPath =
          '<path class="yd-sma" d="M' +
          xAt(aligned[0].i) +
          "," +
          yAt(aligned[0].v) +
          aligned
            .slice(1)
            .map(function (p) {
              return "L" + xAt(p.i) + "," + yAt(p.v);
            })
            .join("") +
          '"/>';
      }
    }
    const main = '<path class="yd-line" d="' + pathFrom(series, xAt, yAt) + '"/>';
    const last = series[series.length - 1];
    const firstD = series[0].d || "";
    const lastD = last.d || "";
    return (
      '<div class="yd-chart-wrap">' +
      svgOpen(f, ch.label || "линия + SMA50") +
      axisBaseline(f) +
      smaPath +
      main +
      '<circle class="yd-dot" cx="' +
      xAt(n - 1) +
      '" cy="' +
      yAt(last.v) +
      '" r="2.5"/>' +
      '<text class="yd-xlab" x="' +
      f.l +
      '" y="' +
      (f.h - 3) +
      '">' +
      esc(firstD.slice(0, 7)) +
      "</text>" +
      '<text class="yd-xlab yd-xlab-r" x="' +
      (f.l + f.iw) +
      '" y="' +
      (f.h - 3) +
      '">' +
      esc(lastD.slice(0, 7)) +
      "</text>" +
      "</svg>" +
      '<div class="yd-chart-leg"><span class="yd-leg-line"></span> ряд · <span class="yd-leg-sma"></span> SMA50</div>' +
      "</div>"
    );
  }

  function chartDualOrSpread(ch) {
    const ep = (ch && ch.ep) || [];
    const kbd = (ch && ch.kbd) || [];
    const spread = (ch && ch.spread) || [];
    // Prefer dual lines if both present; else spread with zero
    if (ep.length >= 2 && kbd.length >= 2) {
      const f = chartFrame(320, 110, { l: 6, r: 6, t: 8, b: 16 });
      const n = Math.min(ep.length, kbd.length);
      const epU = ep.slice(-n);
      const kbdU = kbd.slice(-n);
      const vals = epU.concat(kbdU).map(function (p) {
        return Number(p.v);
      });
      const rng = nicePad(Math.min.apply(null, vals), Math.max.apply(null, vals));
      const xAt = function (i) {
        return f.l + (n <= 1 ? 0 : (i / (n - 1)) * f.iw);
      };
      const yAt = function (v) {
        return f.t + f.ih - ((v - rng.min) / (rng.max - rng.min || 1)) * f.ih;
      };
      return (
        '<div class="yd-chart-wrap">' +
        svgOpen(f, "E/P vs КБД 10Y") +
        axisBaseline(f) +
        '<path class="yd-line yd-line-ep" d="' +
        pathFrom(epU, xAt, yAt) +
        '"/>' +
        '<path class="yd-line yd-line-kbd" d="' +
        pathFrom(kbdU, xAt, yAt) +
        '"/>' +
        '<text class="yd-xlab" x="' +
        f.l +
        '" y="' +
        (f.h - 3) +
        '">' +
        esc((epU[0].d || "").slice(0, 7)) +
        "</text>" +
        '<text class="yd-xlab yd-xlab-r" x="' +
        (f.l + f.iw) +
        '" y="' +
        (f.h - 3) +
        '">' +
        esc((epU[n - 1].d || "").slice(0, 7)) +
        "</text>" +
        "</svg>" +
        '<div class="yd-chart-leg"><span class="yd-leg-ep"></span> E/P% · <span class="yd-leg-kbd"></span> КБД 10Y%</div>' +
        "</div>"
      );
    }
    if (spread.length < 2) {
      return '<div class="yd-chart-empty">Нет ряда E/P / КБД</div>';
    }
    const f = chartFrame(320, 110, { l: 6, r: 6, t: 8, b: 16 });
    const vals = spread.map(function (p) {
      return Number(p.v);
    });
    const zero = ch.zero != null ? Number(ch.zero) : 0;
    const band = ch.band_hi != null ? Number(ch.band_hi) : 3.5;
    const rng = nicePad(Math.min(zero, Math.min.apply(null, vals)), Math.max(band, Math.max.apply(null, vals)));
    const n = spread.length;
    const xAt = function (i) {
      return f.l + (n <= 1 ? 0 : (i / (n - 1)) * f.iw);
    };
    const yAt = function (v) {
      return f.t + f.ih - ((v - rng.min) / (rng.max - rng.min || 1)) * f.ih;
    };
    return (
      '<div class="yd-chart-wrap">' +
      svgOpen(f, "спред E/P − КБД") +
      '<line class="yd-zero" x1="' +
      f.l +
      '" y1="' +
      yAt(zero) +
      '" x2="' +
      (f.l + f.iw) +
      '" y2="' +
      yAt(zero) +
      '"/>' +
      '<line class="yd-band" x1="' +
      f.l +
      '" y1="' +
      yAt(band) +
      '" x2="' +
      (f.l + f.iw) +
      '" y2="' +
      yAt(band) +
      '"/>' +
      '<path class="yd-line" d="' +
      pathFrom(spread, xAt, yAt) +
      '"/>' +
      axisBaseline(f) +
      "</svg>" +
      '<div class="yd-chart-leg">спред · ноль · порог +3.5</div>' +
      "</div>"
    );
  }

  function chartBars(ch) {
    const bars = (ch && ch.bars) || [];
    if (!bars.length) {
      return '<div class="yd-chart-empty">Нет месячного ряда М2−ИПЦ</div>';
    }
    const f = chartFrame(320, 110, { l: 6, r: 6, t: 8, b: 16 });
    const vals = bars.map(function (b) {
      return Number(b.v);
    });
    const vmin = Math.min(0, Math.min.apply(null, vals));
    const vmax = Math.max(0, Math.max.apply(null, vals));
    const rng = nicePad(vmin, vmax);
    const n = bars.length;
    const gap = 1.5;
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
      const tone = b.tone || (v > 5 ? "bull" : v >= 0 ? "neutral" : "bear");
      rects +=
        '<rect class="yd-bar yd-bar-' +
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
        esc(b.d + ": " + v.toFixed(1) + " п.п.") +
        "</title></rect>";
    });
    return (
      '<div class="yd-chart-wrap">' +
      svgOpen(f, "М2−ИПЦ по месяцам") +
      '<line class="yd-zero" x1="' +
      f.l +
      '" y1="' +
      y0 +
      '" x2="' +
      (f.l + f.iw) +
      '" y2="' +
      y0 +
      '"/>' +
      rects +
      '<text class="yd-xlab" x="' +
      f.l +
      '" y="' +
      (f.h - 3) +
      '">' +
      esc((bars[0].d || "").slice(0, 7)) +
      "</text>" +
      '<text class="yd-xlab yd-xlab-r" x="' +
      (f.l + f.iw) +
      '" y="' +
      (f.h - 3) +
      '">' +
      esc((bars[n - 1].d || "").slice(0, 7)) +
      "</text>" +
      "</svg>" +
      '<div class="yd-chart-leg"><span class="yd-leg-bull"></span> &gt;+5 · <span class="yd-leg-neu"></span> 0…+5 · <span class="yd-leg-bear"></span> &lt;0</div>' +
      "</div>"
    );
  }

  let ydRange = "1y";

  function ydWindow(n, monthly) {
    if (ydRange === "all") return n;
    if (monthly) return Math.min(n, ydRange === "6m" ? 6 : 12);
    return Math.min(n, ydRange === "6m" ? 130 : 260);
  }

  function slicePoints(points, monthly) {
    const rows = points || [];
    return rows.slice(Math.max(0, rows.length - ydWindow(rows.length, monthly)));
  }

  function sliceChart(ch) {
    const chart = Object.assign({}, ch || {});
    if (chart.series) {
      chart.series = slicePoints(chart.series, false);
      const from = chart.series.length ? chart.series[0].d : "";
      chart.sma50 = (chart.sma50 || []).filter(function (p) { return !from || p.d >= from; });
    }
    if (chart.ep) chart.ep = slicePoints(chart.ep, false);
    if (chart.kbd) chart.kbd = slicePoints(chart.kbd, false);
    if (chart.spread) chart.spread = slicePoints(chart.spread, false);
    if (chart.bars) chart.bars = slicePoints(chart.bars, true);
    return chart;
  }

  function chartHtml(ind) {
    const ch = sliceChart(ind.chart || {});
    const kind = ch.kind || "";
    if (kind === "line_sma") return chartLineSma(ch);
    if (kind === "dual_line" || kind === "spread") return chartDualOrSpread(ch);
    if (kind === "bars") return chartBars(ch);
    return '<div class="yd-chart-empty">—</div>';
  }

  function rangeBarHtml() {
    return (
      '<div class="yd-range" id="ydRangeBar">' +
      '<button type="button" data-yd-range="6m">6м</button>' +
      '<button type="button" data-yd-range="1y">1г</button>' +
      '<button type="button" data-yd-range="all">всё</button>' +
      '<button type="button" data-yd-range="reset">↺</button>' +
      "<span>окно истории на всех четырёх графиках · наведите курсор для даты</span>" +
      "</div>"
    );
  }

  function bindYardeniCharts(node) {
    const bar = node.querySelector("#ydRangeBar");
    if (bar) {
      bar.querySelectorAll("[data-yd-range]").forEach(function (btn) {
        const key = btn.getAttribute("data-yd-range");
        btn.classList.toggle("active", key === ydRange);
        btn.addEventListener("click", function () {
          ydRange = key === "reset" ? "1y" : key;
          renderMacro(node);
        });
      });
    }
    node.querySelectorAll("svg.yd-chart").forEach(function (svg) {
      svg.addEventListener("mousemove", function (ev) {
        const rect = svg.getBoundingClientRect();
        const vb = (svg.getAttribute("viewBox") || "0 0 320 110").split(/\s+/).map(Number);
        const x = ((ev.clientX - rect.left) / Math.max(rect.width, 1)) * vb[2];
        let line = svg.querySelector(".yd-cross");
        if (!line) {
          line = document.createElementNS("http://www.w3.org/2000/svg", "line");
          line.setAttribute("class", "yd-cross");
          line.setAttribute("y1", "4");
          line.setAttribute("y2", String(vb[3] - 12));
          line.setAttribute("stroke", "#5c5648");
          line.setAttribute("stroke-dasharray", "2 2");
          svg.appendChild(line);
        }
        line.setAttribute("x1", x.toFixed(1));
        line.setAttribute("x2", x.toFixed(1));
      });
      svg.addEventListener("mouseleave", function () {
        const line = svg.querySelector(".yd-cross");
        if (line) line.remove();
      });
    });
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
      '" data-id="' +
      esc(ind.id || "") +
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
      chartHtml(ind) +
      '<p class="yd-ind-act"><strong>Вывод модели:</strong> ' +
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
        '<div class="yd-card"><div class="yd-head"><h3>Наш макро-барометр рынка РФ</h3></div>' +
        '<p class="yd-empty">' +
        esc((p && p.note) || "Нет данных нашего макро-барометра РФ (soft-fail).") +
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
      "<h3>Наш макро-барометр рынка РФ</h3>" +
      '<span class="yd-meta">' +
      esc(p.as_of || "") +
      (p.stale ? " · кэш" : "") +
      " · " +
      esc(v.bullish != null ? v.bullish + "/" + v.total + " бычьих" : "") +
      "</span>" +
      "</div>" +
      '<div class="yd-verdict" data-tone="' +
      esc(v.tone || "neutral") +
      '"><strong>' +
      esc(v.title || "—") +
      "</strong>" +
      esc(v.text || "") +
      "</div>" +
      rangeBarHtml() +
      '<div class="yd-grid">' +
      cards +
      "</div>" +
      howtoHtml() +
      '<p class="yd-disc">' +
      esc(p.disclaimer || "Не ИИР.") +
      "</p>" +
      "</div>";
    bindYardeniCharts(node);
  }

  function renderAlmanac(host) {
    const node = typeof host === "string" ? document.getElementById(host) : host;
    if (!node) return;
    const p = pack();
    if (!p || !p.ok) {
      node.innerHTML = '<p class="yd-empty">' + esc((p && p.note) || "Нет данных нашего макро-барометра РФ.") + "</p>";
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
      '<th>Индикатор</th><th class="num">Значение</th><th>Зона</th><th>Вывод модели</th>' +
      "</tr></thead><tbody>" +
      body +
      "</tbody></table></div>";
  }

  function markdownBlock() {
    const p = pack();
    if (!p || !p.ok) return "";
    const v = p.verdict || {};
    const lines = [
      "## Наш макро-барометр рынка РФ",
      "",
      `- Срез: ${p.as_of || "—"}`,
      `- Вердикт: **${v.title || "—"}** — ${v.text || ""}`,
      "",
      "| Индикатор | Значение | Зона | Вывод модели |",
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
