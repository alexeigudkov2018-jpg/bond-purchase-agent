/* Авторский Композитный Индекс РФ (0–100) vs IMOEX */
(function (global) {
  "use strict";

  const CI = global.CompositeIndex || {};
  const BLOCKS = ["liquidity", "valuation", "breadth", "commodity", "sentiment"];
  const TITLES = {
    liquidity: "Ликвидность и ставки",
    valuation: "Оценка и долг",
    breadth: "Ширина и импульс",
    commodity: "Сырьё и валюта",
    sentiment: "Сентимент и фандинг",
  };

  function pageData() {
    try {
      if (typeof DATA !== "undefined" && DATA) return DATA;
    } catch (_) {}
    return global.DATA || {};
  }

  function pack() {
    return pageData().compositeIndex || null;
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
    return Number(v).toFixed(d == null ? 1 : d);
  }

  function signed(v, d) {
    if (v == null || !isFinite(Number(v))) return "—";
    const n = Number(v);
    return (n > 0 ? "+" : "") + n.toFixed(d == null ? 1 : d);
  }

  function regimeOf(v) {
    if (v == null || !isFinite(v)) return "na";
    if (v > 65) return "bull";
    if (v < 35) return "bear";
    return "neutral";
  }

  function regimeLabel(code) {
    return {
      bull: "Бычий макро-режим",
      neutral: "Нейтральный режим",
      bear: "Защитный режим",
      na: "Нет данных",
    }[code] || "Нет данных";
  }

  function regimeAction(code) {
    return {
      bull: "Попутный ветер для акций.",
      neutral: "Избирательные покупки / баланс.",
      bear: "Макро-давление, приоритет ОФЗ.",
      na: "Недостаточно рядов.",
    }[code] || "";
  }

  function currentWeights() {
    const p = pack() || {};
    const base = Object.assign(
      { liquidity: 0.3, valuation: 0.25, breadth: 0.25, commodity: 0.1, sentiment: 0.1 },
      p.weights || {}
    );
    const host = document.getElementById("ciWeights");
    if (!host || !host.classList.contains("is-open")) return base;
    const raw = {};
    let sum = 0;
    BLOCKS.forEach(function (key) {
      const input = host.querySelector('input[data-block="' + key + '"]');
      const val = input ? Number(input.value) : base[key] * 100;
      raw[key] = isFinite(val) ? Math.max(0, val) : 0;
      sum += raw[key];
    });
    if (sum <= 0) return base;
    const out = {};
    BLOCKS.forEach(function (key) {
      out[key] = raw[key] / sum;
    });
    return out;
  }

  function compositeAt(row, weights) {
    let num = 0;
    let den = 0;
    BLOCKS.forEach(function (key) {
      const score = row[key];
      const w = weights[key];
      if (score == null || !isFinite(score) || !(w > 0)) return;
      num += w * Number(score);
      den += w;
    });
    if (den <= 0) return null;
    return Math.round((num / den) * 100) / 100;
  }

  function sma20(values) {
    const out = [];
    const buf = [];
    values.forEach(function (v) {
      if (v == null) {
        out.push(null);
        buf.length = 0;
        return;
      }
      buf.push(v);
      if (buf.length < 20) out.push(null);
      else {
        const slice = buf.slice(-20);
        const mean = slice.reduce(function (a, b) { return a + b; }, 0) / 20;
        out.push(Math.round(mean * 100) / 100);
      }
    });
    return out;
  }

  function rebuild(weights) {
    const p = pack();
    const rows = (p && p.series) || [];
    const composite = rows.map(function (row) { return compositeAt(row, weights); });
    const sma = sma20(composite);
    return { rows: rows, composite: composite, sma: sma };
  }

  function divergences(rows, composite, sma) {
    const marks = [];
    let last = -10;
    for (let i = 10; i < rows.length; i += 1) {
      const px = rows[i].imoex;
      const comp = composite[i];
      const ma = sma[i];
      if (px == null || comp == null || ma == null) continue;
      let mn = px;
      for (let j = i - 10; j <= i; j += 1) {
        if (rows[j].imoex != null && rows[j].imoex < mn) mn = rows[j].imoex;
      }
      if (px > mn + 1e-9) continue;
      const prev = composite[i - 5];
      if (prev == null || !(comp > ma && comp > prev)) continue;
      if (i - last < 8) continue;
      marks.push({ i: i, d: rows[i].d, imoex: px, composite: comp });
      last = i;
    }
    return marks;
  }

  function fwd(rows, i, horizon) {
    if (i + horizon >= rows.length) return null;
    const a = rows[i].imoex;
    const b = rows[i + horizon].imoex;
    if (!a || b == null) return null;
    return 100 * (b / a - 1);
  }

  function entries(composite, mode) {
    const hits = [];
    let prev = null;
    composite.forEach(function (v, i) {
      if (v == null) {
        prev = null;
        return;
      }
      if (mode === "green" && v > 65 && (prev == null || prev <= 65)) hits.push(i);
      if (mode === "red" && v < 35 && (prev == null || prev >= 35)) hits.push(i);
      prev = v;
    });
    return hits;
  }

  function avgFwd(rows, hits, horizon) {
    const xs = hits.map(function (i) { return fwd(rows, i, horizon); }).filter(function (v) { return v != null; });
    if (!xs.length) return { avg: null, n: 0 };
    const avg = xs.reduce(function (a, b) { return a + b; }, 0) / xs.length;
    return { avg: Math.round(avg * 100) / 100, n: xs.length };
  }

  function backtest(rows, composite) {
    function packHits(hits) {
      return {
        n: hits.length,
        m1: avgFwd(rows, hits, 21),
        m3: avgFwd(rows, hits, 63),
        m6: avgFwd(rows, hits, 126),
      };
    }
    return { green: packHits(entries(composite, "green")), red: packHits(entries(composite, "red")) };
  }

  function changeVs(values, back) {
    if (values.length <= back) return null;
    const a = values[values.length - 1 - back];
    const b = values[values.length - 1];
    if (a == null || b == null) return null;
    return Math.round((b - a) * 100) / 100;
  }

  const RANGE_KEY = "ci-range";
  const DRAW_KEY = "ci-draw";
  let rangePreset = "1y";
  let drawMode = "cross";
  let pendingLine = null;

  function windowLen(n, preset) {
    if (preset === "all") return n;
    if (preset === "6m") return Math.min(n, 130);
    return Math.min(n, 260);
  }

  function loadDrawings() {
    try {
      const raw = sessionStorage.getItem(DRAW_KEY);
      const parsed = raw ? JSON.parse(raw) : [];
      return Array.isArray(parsed) ? parsed : [];
    } catch (_) {
      return [];
    }
  }

  function saveDrawings(items) {
    try { sessionStorage.setItem(DRAW_KEY, JSON.stringify(items)); } catch (_) {}
  }

  function ensureTools() {
    const svg = document.getElementById("ciChart");
    if (!svg || document.getElementById("ciRangeBar")) return;
    const bar = document.createElement("div");
    bar.className = "ci-range";
    bar.id = "ciRangeBar";
    bar.innerHTML =
      '<button type="button" data-ci-range="6m">6м</button>' +
      '<button type="button" data-ci-range="1y">1г</button>' +
      '<button type="button" data-ci-range="all">всё</button>' +
      '<button type="button" data-ci-range="reset">↺</button>' +
      '<button type="button" data-ci-tool="cross" aria-pressed="true">Перекрестие</button>' +
      '<button type="button" data-ci-tool="line">Линия</button>' +
      '<button type="button" data-ci-tool="vline">Вертикаль</button>' +
      '<button type="button" data-ci-tool="erase">Стереть</button>' +
      '<span>окно истории · наведите курсор, чтобы видеть дату и оба ряда</span>';
    svg.parentNode.insertBefore(bar, svg);
    const reading = document.createElement("div");
    reading.className = "ci-reading";
    reading.id = "ciReading";
    svg.parentNode.insertBefore(reading, svg.nextSibling);
  }

  function markRangeButtons() {
    document.querySelectorAll("[data-ci-range]").forEach(function (btn) {
      const key = btn.getAttribute("data-ci-range");
      btn.classList.toggle("active", key === rangePreset);
    });
    document.querySelectorAll("[data-ci-tool]").forEach(function (btn) {
      btn.setAttribute("aria-pressed", btn.getAttribute("data-ci-tool") === drawMode ? "true" : "false");
    });
  }

  function sliceModel(model, marks) {
    const n = model.rows.length;
    const len = windowLen(n, rangePreset);
    const i0 = Math.max(0, n - len);
    return {
      rows: model.rows.slice(i0),
      composite: model.composite.slice(i0),
      sma: model.sma.slice(i0),
      marks: marks.filter(function (m) { return m.i >= i0; }).map(function (m) {
        return { i: m.i - i0, d: m.d, imoex: m.imoex, composite: m.composite };
      }),
    };
  }

  function readingHtml(last, sma, code) {
    const above = last != null && sma != null && last >= sma;
    let decision = "Режим не определён: ряда мало.";
    if (code === "bull") decision = "Композит выше 65: макро-фон для акций благоприятный.";
    else if (code === "bear") decision = "Композит ниже 35: макро-давление, приоритет у ОФЗ.";
    else if (code === "neutral") decision = "Композит между 35 и 65: фон смешанный, решение только по отдельным бумагам.";
    return (
      "<p><b>Что определяет.</b> Индекс сводит пять контуров в одну шкалу 0–100: ликвидность и ставки, оценку акций против ОФЗ, ширину рынка, сырьё с валютой и фандинг. Каждый ряд переводится в свой процентиль, затем блоки складываются с весами.</p>" +
      "<p><b>Решение.</b> " + esc(decision) + "</p>" +
      "<p><b>Сейчас.</b> Композит " + fmt(last, 1) + ", SMA(20) " + fmt(sma, 1) + ", ряд " + (above ? "выше" : "ниже") + " своей средней.</p>" +
      "<p><b>Подтверждение.</b> Композит выше 65 и выше SMA(20), либо синяя точка: минимум IMOEX при развороте композита вверх.</p>" +
      "<p><b>Отмена.</b> Композит уходит ниже 35 или остаётся ниже SMA(20), пока IMOEX не подтверждает разворот.</p>"
    );
  }

  function draw(svg, model, marks) {
    const rows = model.rows;
    const w = svg.clientWidth || 900;
    const h = svg.clientHeight || 420;
    svg.setAttribute("viewBox", "0 0 " + w + " " + h);
    const padL = 52;
    const padR = 16;
    const topH = Math.round(h * 0.52);
    const gap = 18;
    const botTop = topH + gap;
    const botH = h - botTop - 22;
    const innerW = w - padL - padR;
    const n = Math.max(rows.length - 1, 1);

    function xAt(i) { return padL + (innerW * i) / n; }
    const prices = rows.map(function (r) { return r.imoex; }).filter(function (v) { return v != null; });
    const pMin = Math.min.apply(null, prices);
    const pMax = Math.max.apply(null, prices);
    const pPad = (pMax - pMin) * 0.06 || 1;
    function yPrice(v) {
      return 16 + (topH - 28) * (1 - (v - (pMin - pPad)) / ((pMax + pPad) - (pMin - pPad)));
    }
    function yComp(v) {
      return botTop + 8 + (botH - 16) * (1 - v / 100);
    }

    let bands = "";
    let runStart = 0;
    let runReg = regimeOf(model.composite[0]);
    function flush(end) {
      if (runReg === "na" || end <= runStart) return;
      const color = runReg === "bull" ? "rgba(46,140,78,0.16)" : runReg === "bear" ? "rgba(180,50,40,0.14)" : "rgba(196,150,40,0.12)";
      bands += '<rect x="' + xAt(runStart).toFixed(1) + '" y="8" width="' + Math.max(1, xAt(end) - xAt(runStart)).toFixed(1) + '" height="' + (topH - 10) + '" fill="' + color + '"></rect>';
    }
    for (let i = 1; i < rows.length; i += 1) {
      const reg = regimeOf(model.composite[i]);
      if (reg !== runReg) {
        flush(i);
        runStart = i;
        runReg = reg;
      }
    }
    flush(rows.length - 1);

    function pathOf(getter, yfn) {
      let d = "";
      let pen = false;
      for (let i = 0; i < rows.length; i += 1) {
        const v = getter(i);
        if (v == null) {
          pen = false;
          continue;
        }
        d += (pen ? "L" : "M") + xAt(i).toFixed(1) + " " + yfn(v).toFixed(1) + " ";
        pen = true;
      }
      return d;
    }

    let dots = "";
    marks.forEach(function (m) {
      dots += '<circle cx="' + xAt(m.i).toFixed(1) + '" cy="' + yPrice(m.imoex).toFixed(1) + '" r="3.4" fill="#1d4f91"></circle>';
      dots += '<circle cx="' + xAt(m.i).toFixed(1) + '" cy="' + yComp(m.composite).toFixed(1) + '" r="3.4" fill="#1d4f91"></circle>';
    });

    const y35 = yComp(35).toFixed(1);
    const y65 = yComp(65).toFixed(1);
    svg.innerHTML =
      bands +
      '<text x="8" y="18" font-size="11" fill="currentColor">IMOEX</text>' +
      '<text x="6" y="' + yPrice(pMax).toFixed(1) + '" font-size="10" fill="currentColor">' + Math.round(pMax) + "</text>" +
      '<text x="6" y="' + yPrice(pMin).toFixed(1) + '" font-size="10" fill="currentColor">' + Math.round(pMin) + "</text>" +
      '<path d="' + pathOf(function (i) { return rows[i].imoex; }, yPrice) + '" fill="none" stroke="#1f2933" stroke-width="1.4"></path>' +
      '<text x="' + padL + '" y="' + (botTop - 2) + '" font-size="11" fill="currentColor">Композит 0–100</text>' +
      '<text x="28" y="' + (yComp(100) + 3).toFixed(1) + '" font-size="10" fill="currentColor">100</text>' +
      '<text x="34" y="' + (yComp(0) + 3).toFixed(1) + '" font-size="10" fill="currentColor">0</text>' +
      '<line x1="' + padL + '" x2="' + (w - padR) + '" y1="' + y65 + '" y2="' + y65 + '" stroke="#2e8c4e" stroke-dasharray="4 3"></line>' +
      '<line x1="' + padL + '" x2="' + (w - padR) + '" y1="' + y35 + '" y2="' + y35 + '" stroke="#b43228" stroke-dasharray="4 3"></line>' +
      '<text x="' + (w - padR - 18) + '" y="' + (Number(y65) - 3) + '" font-size="10" fill="#2e8c4e">65</text>' +
      '<text x="' + (w - padR - 18) + '" y="' + (Number(y35) - 3) + '" font-size="10" fill="#b43228">35</text>' +
      '<path d="' + pathOf(function (i) { return model.composite[i]; }, yComp) + '" fill="none" stroke="#0f6e8c" stroke-width="1.6"></path>' +
      '<path d="' + pathOf(function (i) { return model.sma[i]; }, yComp) + '" fill="none" stroke="#c47b12" stroke-width="1.2"></path>' +
      dots +
      '<text x="' + padL + '" y="' + (h - 6) + '" font-size="10" fill="currentColor">' + esc(rows[0] && rows[0].d) + "</text>" +
      '<text x="' + (w - padR - 64) + '" y="' + (h - 6) + '" font-size="10" fill="currentColor">' + esc(rows[rows.length - 1] && rows[rows.length - 1].d) + "</text>" +
      '<g class="ci-draw"></g><g class="ci-cross"></g>';
    svg._ci = {
      rows: rows,
      composite: model.composite,
      sma: model.sma,
      padL: padL,
      padR: padR,
      innerW: innerW,
      n: n,
      w: w,
      h: h,
      topH: topH,
      botTop: botTop,
      xAt: xAt,
      yPrice: yPrice,
      yComp: yComp,
    };
    paintDrawings(svg);
  }

  function dateIndex(rows, date) {
    for (let i = 0; i < rows.length; i += 1) if (rows[i].d === date) return i;
    return -1;
  }

  function paintDrawings(svg) {
    const g = svg.querySelector(".ci-draw");
    const geo = svg._ci;
    if (!g || !geo) return;
    const rows = geo.rows;
    let html = "";
    loadDrawings().forEach(function (item) {
      if (item.type === "vline") {
        const i = dateIndex(rows, item.d);
        if (i < 0) return;
        const x = geo.xAt(i).toFixed(1);
        html += '<line x1="' + x + '" x2="' + x + '" y1="8" y2="' + (geo.h - 18) + '" stroke="#8c2f2f" stroke-dasharray="3 3"></line>';
        return;
      }
      const i0 = dateIndex(rows, item.d0);
      const i1 = dateIndex(rows, item.d1);
      if (i0 < 0 || i1 < 0) return;
      const y0 = item.pane === "comp" ? geo.yComp(item.v0) : geo.yPrice(item.v0);
      const y1 = item.pane === "comp" ? geo.yComp(item.v1) : geo.yPrice(item.v1);
      html += '<line x1="' + geo.xAt(i0).toFixed(1) + '" y1="' + y0.toFixed(1) + '" x2="' + geo.xAt(i1).toFixed(1) + '" y2="' + y1.toFixed(1) + '" stroke="#1a2744" stroke-width="1.4"></line>';
    });
    g.innerHTML = html;
  }

  function chartPoint(svg, ev) {
    const geo = svg._ci;
    if (!geo) return null;
    const rect = svg.getBoundingClientRect();
    const x = ((ev.clientX - rect.left) / Math.max(rect.width, 1)) * geo.w;
    const y = ((ev.clientY - rect.top) / Math.max(rect.height, 1)) * geo.h;
    let i = Math.round(((x - geo.padL) / Math.max(geo.innerW, 1)) * geo.n);
    i = Math.max(0, Math.min(geo.rows.length - 1, i));
    const pane = y >= geo.botTop ? "comp" : "price";
    return { i: i, x: geo.xAt(i), y: y, pane: pane, row: geo.rows[i] };
  }

  function bindChartTools() {
    const svg = document.getElementById("ciChart");
    const bar = document.getElementById("ciRangeBar");
    if (!svg || !bar || bar.dataset.bound === "1") return;
    bar.dataset.bound = "1";
    try {
      const saved = sessionStorage.getItem(RANGE_KEY);
      if (saved === "6m" || saved === "1y" || saved === "all") rangePreset = saved;
    } catch (_) {}
    bar.addEventListener("click", function (ev) {
      const btn = ev.target.closest("button");
      if (!btn) return;
      const preset = btn.getAttribute("data-ci-range");
      if (preset) {
        rangePreset = preset === "reset" ? "1y" : preset;
        try { sessionStorage.setItem(RANGE_KEY, rangePreset); } catch (_) {}
        render();
        return;
      }
      const tool = btn.getAttribute("data-ci-tool");
      if (!tool) return;
      if (tool === "erase") {
        saveDrawings([]);
        pendingLine = null;
        paintDrawings(svg);
        return;
      }
      drawMode = tool;
      pendingLine = null;
      markRangeButtons();
    });
    svg.addEventListener("mousemove", function (ev) {
      const geo = svg._ci;
      const cross = svg.querySelector(".ci-cross");
      if (!geo || !cross) return;
      const pt = chartPoint(svg, ev);
      if (!pt) return;
      const comp = geo.composite[pt.i];
      const sma = geo.sma[pt.i];
      const label = (pt.row && pt.row.d ? pt.row.d : "") +
        " · IMOEX " + fmt(pt.row && pt.row.imoex, 1) +
        " · композит " + fmt(comp, 1) +
        " · SMA " + fmt(sma, 1);
      cross.innerHTML =
        '<line x1="' + pt.x.toFixed(1) + '" x2="' + pt.x.toFixed(1) + '" y1="8" y2="' + (geo.h - 18) + '" stroke="#5c5648" stroke-dasharray="2 3"></line>' +
        '<line x1="' + geo.padL + '" x2="' + (geo.w - geo.padR) + '" y1="' + pt.y.toFixed(1) + '" y2="' + pt.y.toFixed(1) + '" stroke="#5c5648" stroke-dasharray="2 3"></line>' +
        '<text x="' + Math.min(pt.x + 6, geo.w - 250).toFixed(1) + '" y="16" font-size="11" fill="#1a2744">' + esc(label) + "</text>";
    });
    svg.addEventListener("mouseleave", function () {
      const cross = svg.querySelector(".ci-cross");
      if (cross) cross.innerHTML = "";
    });
    svg.addEventListener("click", function (ev) {
      const geo = svg._ci;
      const pt = chartPoint(svg, ev);
      if (!geo || !pt || !pt.row) return;
      const items = loadDrawings();
      if (drawMode === "vline") {
        items.push({ type: "vline", d: pt.row.d });
        saveDrawings(items);
        paintDrawings(svg);
        return;
      }
      if (drawMode !== "line") return;
      const value = pt.pane === "comp" ? geo.composite[pt.i] : pt.row.imoex;
      if (value == null) return;
      if (!pendingLine) {
        pendingLine = { d0: pt.row.d, v0: value, pane: pt.pane };
        return;
      }
      if (pendingLine.pane !== pt.pane) {
        pendingLine = { d0: pt.row.d, v0: value, pane: pt.pane };
        return;
      }
      items.push({ type: "line", d0: pendingLine.d0, v0: pendingLine.v0, d1: pt.row.d, v1: value, pane: pt.pane });
      pendingLine = null;
      saveDrawings(items);
      paintDrawings(svg);
    });
  }

  function renderTable(bt) {
    function cell(pack) {
      return pack && pack.avg != null ? signed(pack.avg, 2) + "%" : "—";
    }
    return (
      '<table class="ci-table"><thead><tr>' +
      "<th>Вход в зону</th><th class=\"num\">Случаев</th><th class=\"num\">IMOEX +1 мес.</th><th class=\"num\">+3 мес.</th><th class=\"num\">+6 мес.</th>" +
      "</tr></thead><tbody>" +
      "<tr><td>🟢 выше 65</td><td class=\"num\">" + bt.green.n + "</td><td class=\"num\">" + cell(bt.green.m1) + "</td><td class=\"num\">" + cell(bt.green.m3) + "</td><td class=\"num\">" + cell(bt.green.m6) + "</td></tr>" +
      "<tr><td>🔴 ниже 35</td><td class=\"num\">" + bt.red.n + "</td><td class=\"num\">" + cell(bt.red.m1) + "</td><td class=\"num\">" + cell(bt.red.m3) + "</td><td class=\"num\">" + cell(bt.red.m6) + "</td></tr>" +
      "</tbody></table>"
    );
  }

  function paintBriefing(latest, chgW, chgM) {
    const v = document.getElementById("mhBriefComposite");
    const s = document.getElementById("mhBriefCompositeSub");
    const card = document.querySelector('#mhBriefing .mh-brief-card[data-brief="composite"]');
    if (!v) return;
    const code = regimeOf(latest);
    v.textContent = latest == null ? "н/д" : fmt(latest, 1) + " · " + regimeLabel(code);
    if (s) s.textContent = "нед. " + signed(chgW, 1) + " · мес. " + signed(chgM, 1);
    if (card) card.dataset.tone = code === "bull" ? "up" : code === "bear" ? "down" : "warn";
  }

  function render() {
    const host = document.getElementById("compositeIndexHost");
    const p = pack();
    if (!host) return;
    if (!p || !p.ok || !(p.series || []).length) {
      host.innerHTML = '<p class="hint">' + esc((p && p.note) || "Нет ряда композитного индекса.") + "</p>";
      return;
    }
    const weights = currentWeights();
    const model = rebuild(weights);
    const marks = divergences(model.rows, model.composite, model.sma);
    const bt = backtest(model.rows, model.composite);
    const last = model.composite[model.composite.length - 1];
    const code = regimeOf(last);
    const chgW = changeVs(model.composite, 5);
    const chgM = changeVs(model.composite, 21);
    paintBriefing(last, chgW, chgM);

    const kpis = document.getElementById("ciKpis");
    if (kpis) {
      kpis.innerHTML =
        '<div class="ci-kpi" data-regime="' + code + '"><div class="k">Композит</div><div class="v">' + fmt(last, 1) + '</div><div class="s">' + esc(regimeLabel(code)) + "</div></div>" +
        '<div class="ci-kpi"><div class="k">SMA(20)</div><div class="v">' + fmt(model.sma[model.sma.length - 1], 1) + '</div><div class="s">сглаживание</div></div>' +
        '<div class="ci-kpi"><div class="k">Неделя / месяц</div><div class="v">' + signed(chgW, 1) + '</div><div class="s">месяц ' + signed(chgM, 1) + "</div></div>" +
        '<div class="ci-kpi"><div class="k">Дивергенции</div><div class="v">' + marks.length + '</div><div class="s">IMOEX low · композит выше SMA</div></div>';
    }
    const note = document.getElementById("ciAction");
    if (note) note.textContent = regimeAction(code) + " Срез " + (p.as_of || "") + ". Синие точки — локальный минимум IMOEX при развороте композита выше SMA(20).";
    ensureTools();
    bindChartTools();
    markRangeButtons();
    const view = sliceModel(model, marks);
    const svg = document.getElementById("ciChart");
    if (svg) draw(svg, view, view.marks);
    const reading = document.getElementById("ciReading");
    if (reading) reading.innerHTML = readingHtml(last, model.sma[model.sma.length - 1], code);
    const table = document.getElementById("ciBacktest");
    if (table) table.innerHTML = renderTable(bt);
    const cov = document.getElementById("ciCoverage");
    if (cov) {
      const c = p.coverage || {};
      cov.textContent =
        "Ряд с " + (c.composite_from || "—") +
        " · веса " + BLOCKS.map(function (k) { return Math.round((weights[k] || 0) * 100) + "%"; }).join(" / ") +
        ". " + (p.method || "");
    }
    BLOCKS.forEach(function (key) {
      const lab = document.querySelector('#ciWeights [data-weight-label="' + key + '"]');
      if (lab) lab.textContent = Math.round((weights[key] || 0) * 100) + "%";
    });
  }

  function bind() {
    const btn = document.getElementById("ciWeightsBtn");
    const panel = document.getElementById("ciWeights");
    if (btn && panel && !btn.dataset.bound) {
      btn.dataset.bound = "1";
      btn.addEventListener("click", function () {
        panel.classList.toggle("is-open");
        render();
      });
      panel.addEventListener("input", function () { render(); });
      const reset = document.getElementById("ciWeightsReset");
      if (reset) {
        reset.addEventListener("click", function () {
          const p = pack() || {};
          const base = p.weights || {};
          BLOCKS.forEach(function (key) {
            const input = panel.querySelector('input[data-block="' + key + '"]');
            if (input) input.value = String(Math.round((base[key] || 0) * 100));
          });
          render();
        });
      }
    }
    window.addEventListener("resize", function () { render(); });
  }

  function renderAlmanac(host) {
    const node = typeof host === "string" ? document.getElementById(host) : host;
    if (!node) return;
    const p = pack();
    if (!p || !p.ok) {
      node.innerHTML = '<p class="hint">' + esc((p && p.note) || "Нет композитного индекса.") + "</p>";
      return;
    }
    const latest = p.latest || {};
    node.innerHTML =
      '<div class="ci-almanac"><strong>Композитный индекс РФ: ' +
      fmt(latest.value, 1) +
      "</strong> · " +
      esc(latest.regime_label || regimeLabel(latest.regime)) +
      " · неделя " +
      signed(latest.chg_week, 1) +
      " · месяц " +
      signed(latest.chg_month, 1) +
      "<div class=\"hint\">" +
      esc(latest.action || "") +
      " Срез " +
      esc(p.as_of || "") +
      ".</div></div>";
  }

  function markdownBlock() {
    const p = pack();
    if (!p || !p.ok) return "";
    const latest = p.latest || {};
    const bt = p.backtest || {};
    const lines = [
      "## Авторский Композитный Индекс РФ (0–100)",
      "",
      "- Срез: " + (p.as_of || "—"),
      "- Значение: **" + fmt(latest.value, 1) + "** · SMA(20) " + fmt(latest.sma20, 1),
      "- Режим: **" + (latest.regime_label || regimeLabel(latest.regime)) + "** — " + (latest.action || ""),
      "- Изменение: неделя " + signed(latest.chg_week, 1) + ", месяц " + signed(latest.chg_month, 1),
      "",
    ];
    if (bt.green && bt.red) {
      lines.push("| Зона входа | Случаев | +1 мес. | +3 мес. | +6 мес. |");
      lines.push("|---|---:|---:|---:|---:|");
      lines.push("| > 65 | " + bt.green.n + " | " + fmt(bt.green.m1, 2) + " | " + fmt(bt.green.m3, 2) + " | " + fmt(bt.green.m6, 2) + " |");
      lines.push("| < 35 | " + bt.red.n + " | " + fmt(bt.red.m1, 2) + " | " + fmt(bt.red.m3, 2) + " | " + fmt(bt.red.m6, 2) + " |");
      lines.push("");
    }
    return lines.join("\n");
  }

  function init() {
    bind();
    render();
    renderAlmanac("almanacCompositeHost");
  }

  CI.render = render;
  CI.renderAlmanac = renderAlmanac;
  CI.markdownBlock = markdownBlock;
  CI.regimeOf = regimeOf;
  global.CompositeIndex = CI;

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})(window);
