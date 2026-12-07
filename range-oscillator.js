/**
 * Range Oscillator (stripped Zeiierman core) for Market Terminal.
 * Weighted-move MA + osc = 100*(close-ma)/ (ATR*mult). No heatmap.
 * Exposes window.RangeOscillator.
 *
 * Inspired by "Range Oscillator (Zeiierman)" © Zeiierman (CC BY-NC-SA 4.0) — idea/attribution only.
 */
(function (global) {
  "use strict";

  const RO = {
    version: "1.0.0",
    on: false,
    length: 50,
    mult: 2.0,
    atrLen: 100,
    paneChart: null,
    paneSeries: null,
    zeroLine: null,
    upperLine: null,
    lowerLine: null,
    lastPack: null,
    lastExplain: null,
  };

  function pageData() {
    try {
      if (typeof DATA !== "undefined" && DATA) return DATA;
    } catch (_) {}
    return global.DATA || {};
  }

  function activeTicker() {
    try {
      if (typeof currentTicker !== "undefined" && currentTicker) return String(currentTicker);
    } catch (_) {}
    return global.currentTicker || "";
  }

  function activeBars() {
    const ticker = activeTicker();
    const candles = (pageData().candles || {}).bars || {};
    if (ticker && candles[ticker] && candles[ticker].length) return candles[ticker];
    return [];
  }

  function num(v) {
    const n = Number(v);
    return Number.isFinite(n) ? n : null;
  }

  function themeColor(name, fallback) {
    try {
      const v = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
      return v || fallback;
    } catch (_) {
      return fallback;
    }
  }

  function chartBase(height) {
    const LC = global.LightweightCharts;
    if (!LC) return null;
    return {
      height,
      layout: {
        background: { color: themeColor("--chart-bg", "#FCF8E3") },
        textColor: themeColor("--chart-text", "#1C1915"),
        fontSize: 11,
        fontFamily: "JetBrains Mono, Consolas, monospace",
        attributionLogo: false,
      },
      grid: {
        vertLines: { color: themeColor("--chart-grid", "rgba(160,125,58,0.35)") },
        horzLines: { color: themeColor("--chart-grid", "rgba(160,125,58,0.35)") },
      },
      rightPriceScale: { borderColor: themeColor("--rule", "#B89856"), minimumWidth: 56 },
      timeScale: { borderColor: themeColor("--rule", "#B89856"), timeVisible: false, rightOffset: 6 },
    };
  }

  /** Wilder ATR */
  function atrSeries(bars, period) {
    const p = Math.max(1, period | 0);
    const out = new Array(bars.length).fill(null);
    if (bars.length < 2) return out;
    const tr = [];
    for (let i = 0; i < bars.length; i += 1) {
      const h = num(bars[i].high);
      const l = num(bars[i].low);
      const c = num(bars[i].close);
      const prev = i > 0 ? num(bars[i - 1].close) : null;
      if (h == null || l == null) {
        tr.push(null);
        continue;
      }
      let v = h - l;
      if (prev != null) {
        v = Math.max(v, Math.abs(h - prev), Math.abs(l - prev));
      }
      tr.push(v);
    }
    let sum = 0;
    let n = 0;
    for (let i = 0; i < bars.length; i += 1) {
      if (tr[i] == null) continue;
      if (i < p) {
        sum += tr[i];
        n += 1;
        if (i === p - 1 && n > 0) out[i] = sum / n;
        continue;
      }
      if (out[i - 1] == null) {
        sum += tr[i];
        n += 1;
        out[i] = sum / n;
      } else {
        out[i] = (out[i - 1] * (p - 1) + tr[i]) / p;
      }
    }
    return out;
  }

  function computeRangeOscillator(bars, options) {
    const opts = options || {};
    const length = Math.max(2, Number(opts.length) || 50);
    const mult = Math.max(0.1, Number(opts.mult) || 2);
    const atrLen = Math.max(2, Number(opts.atrLen) || 100);
    const atr = atrSeries(bars, atrLen);
    const maPts = [];
    const oscPts = [];
    const upperPts = [];
    const lowerPts = [];
    // Aligned 1:1 with candle times so the pane shares the price time axis.
    const aligned = [];

    for (let i = 0; i < bars.length; i += 1) {
      const t = bars[i].time;
      let oscVal = null;
      if (i >= length) {
        let sumW = 0;
        let sumWC = 0;
        let ok = true;
        for (let k = 0; k < length; k += 1) {
          const idx = i - k;
          const c0 = num(bars[idx].close);
          const c1 = num(bars[idx - 1].close);
          if (c0 == null || c1 == null || c1 === 0) {
            ok = false;
            break;
          }
          const w = Math.abs(c0 - c1) / c1;
          sumW += w;
          sumWC += c0 * w;
        }
        if (ok && sumW !== 0) {
          const ma = sumWC / sumW;
          const a = atr[i];
          const c = num(bars[i].close);
          if (a != null && a > 0 && c != null) {
            const rangeATR = a * mult;
            oscVal = (100 * (c - ma)) / rangeATR;
            maPts.push({ time: t, value: ma });
            oscPts.push({ time: t, value: oscVal });
            upperPts.push({ time: t, value: ma + rangeATR });
            lowerPts.push({ time: t, value: ma - rangeATR });
          }
        }
      }
      // Always push a slot for this candle time (transparent placeholder while warming up).
      aligned.push({
        time: t,
        value: oscVal == null ? 0 : oscVal,
        color: oscVal == null ? "rgba(0,0,0,0)" : null,
        ready: oscVal != null,
      });
    }

    const last = oscPts.length ? oscPts[oscPts.length - 1] : null;
    const lastMa = maPts.length ? maPts[maPts.length - 1].value : null;
    const lastClose = bars.length ? num(bars[bars.length - 1].close) : null;
    return {
      osc: oscPts,
      aligned,
      ma: maPts,
      upper: upperPts,
      lower: lowerPts,
      meta: {
        length,
        mult,
        atrLen,
        lastOsc: last ? last.value : null,
        lastMa,
        lastClose,
        n: oscPts.length,
        bars: bars.length,
      },
    };
  }

  function explainOsc(pack) {
    const empty = {
      tone: "flat",
      headline: "Нет данных",
      detail: "Нужен тикер со свечами",
    };
    if (!pack || !pack.meta || pack.meta.lastOsc == null) return empty;
    const o = pack.meta.lastOsc;
    const txt = o.toFixed(1);
    let tone = "flat";
    let headline;
    let detail;
    if (o >= 100) {
      tone = "up";
      headline = "Пробой вверх · osc " + txt;
      detail = "Цена выше верхней границы ATR-коробки";
    } else if (o <= -100) {
      tone = "down";
      headline = "Пробой вниз · osc " + txt;
      detail = "Цена ниже нижней границы ATR-коробки";
    } else if (o > 20) {
      tone = "up";
      headline = "Выше центра · osc " + txt;
      detail = "Внутри коробки, ближе к верху (±100 = край)";
    } else if (o < -20) {
      tone = "down";
      headline = "Ниже центра · osc " + txt;
      detail = "Внутри коробки, ближе к низу (±100 = край)";
    } else {
      tone = "flat";
      headline = "Около центра · osc " + txt;
      detail = "Цена у взвешенного среднего диапазона";
    }
    return { tone, headline, detail, osc: o };
  }

  function paintVerdict(explain) {
    const el = document.getElementById("roVerdict");
    if (!el) return;
    const ex = explain || { tone: "flat", headline: "—", detail: "" };
    el.className = "ro-verdict ro-" + (ex.tone || "flat");
    el.innerHTML =
      '<div class="ro-verdict-main">' +
      String(ex.headline || "—") +
      '</div><div class="ro-verdict-sub">' +
      String(ex.detail || "") +
      "</div>";
  }

  function colorForOsc(v) {
    if (v == null) return themeColor("--blue", "#1D3E6E");
    if (v >= 100) return themeColor("--up", "#1F7A6C");
    if (v <= -100) return themeColor("--down", "#A62626");
    if (v > 0) return "rgba(31,122,108,0.75)";
    if (v < 0) return "rgba(166,38,38,0.7)";
    return themeColor("--blue", "#1D3E6E");
  }

  function ensurePane() {
    const LC = global.LightweightCharts;
    const el = document.getElementById("roChart");
    if (!LC || !el) return null;
    if (RO.paneChart) return RO.paneChart;
    RO.paneChart = LC.createChart(
      el,
      Object.assign(chartBase(160), {
        height: 160,
        // Locked to price chart — no independent pan/zoom (that made the pane "run away").
        handleScroll: {
          mouseWheel: false,
          pressedMouseMove: false,
          horzTouchDrag: false,
          vertTouchDrag: false,
        },
        handleScale: {
          axisPressedMouseMove: false,
          axisDoubleClickReset: false,
          mouseWheel: false,
          pinch: false,
        },
      })
    );
    RO.paneSeries = RO.paneChart.addHistogramSeries({
      priceFormat: { type: "price", precision: 1, minMove: 0.1 },
      base: 0,
    });
    try {
      RO.zeroLine = RO.paneSeries.createPriceLine({
        price: 0,
        color: "rgba(92,79,56,0.55)",
        lineWidth: 1,
        lineStyle: 2,
        axisLabelVisible: true,
        title: "0",
      });
      RO.upperLine = RO.paneSeries.createPriceLine({
        price: 100,
        color: "rgba(92,79,56,0.45)",
        lineWidth: 1,
        lineStyle: 1,
        axisLabelVisible: true,
        title: "+100",
      });
      RO.lowerLine = RO.paneSeries.createPriceLine({
        price: -100,
        color: "rgba(92,79,56,0.45)",
        lineWidth: 1,
        lineStyle: 1,
        axisLabelVisible: true,
        title: "-100",
      });
    } catch (_) {}
    try {
      if (typeof global.bindCrosshairSync === "function") global.bindCrosshairSync(RO.paneChart);
    } catch (_) {}
    const price = global.priceChart;
    if (price && price.timeScale) {
      try {
        price.timeScale().subscribeVisibleLogicalRangeChange(() => {
          if (!RO.on || !RO.paneChart) return;
          syncPaneRange();
        });
      } catch (_) {}
    }
    return RO.paneChart;
  }

  function syncPaneRange() {
    const price = global.priceChart;
    if (!price || !RO.paneChart) return;
    try {
      const opts = price.timeScale().options ? price.timeScale().options() : null;
      if (opts) {
        RO.paneChart.timeScale().applyOptions({
          barSpacing: opts.barSpacing,
          rightOffset: opts.rightOffset,
        });
      }
      // Aligned series → logical range matches candle indices 1:1.
      const r = price.timeScale().getVisibleLogicalRange();
      if (r) RO.paneChart.timeScale().setVisibleLogicalRange(r);
    } catch (_) {}
  }

  function render(bars) {
    const box = document.getElementById("roBox");
    const hint = document.getElementById("roHint");
    if (!RO.on) {
      if (box) box.style.display = "none";
      return null;
    }
    const src = bars && bars.length ? bars : activeBars();
    if (box) box.style.display = "block";
    if (!src.length) {
      if (hint) hint.textContent = "Нет свечей";
      paintVerdict({ tone: "flat", headline: "Нет данных", detail: "Выберите тикер" });
      return null;
    }
    const pack = computeRangeOscillator(src, {
      length: RO.length,
      mult: RO.mult,
      atrLen: RO.atrLen,
    });
    const explain = explainOsc(pack);
    pack.explain = explain;
    RO.lastPack = pack;
    RO.lastExplain = explain;

    ensurePane();
    if (RO.paneSeries) {
      const rows = pack.aligned && pack.aligned.length ? pack.aligned : pack.osc;
      RO.paneSeries.setData(
        rows.map((p) => ({
          time: p.time,
          value: p.value,
          color: p.color != null ? p.color : colorForOsc(p.value),
        }))
      );
    }
    paintVerdict(explain);
    if (hint) {
      hint.textContent =
        "len " +
        RO.length +
        " · ATR×" +
        RO.mult +
        " · ATR(" +
        RO.atrLen +
        ") · ось = свечи";
    }
    requestAnimationFrame(() => {
      const el = document.getElementById("roChart");
      if (RO.paneChart && el) {
        try {
          RO.paneChart.applyOptions({ width: el.clientWidth, height: el.clientHeight || 160 });
        } catch (_) {}
      }
      syncPaneRange();
      setTimeout(syncPaneRange, 40);
      setTimeout(syncPaneRange, 120);
    });
    try {
      if (typeof global.refreshActiveBadges === "function") global.refreshActiveBadges();
      if (typeof global.refreshExplainVisibility === "function") global.refreshExplainVisibility();
    } catch (_) {}
    return pack;
  }

  function setOn(on) {
    RO.on = !!on;
    const btn = document.getElementById("btnRangeOsc");
    if (btn) btn.classList.toggle("active", RO.on);
    if (!RO.on) {
      const box = document.getElementById("roBox");
      if (box) box.style.display = "none";
    } else {
      render(activeBars());
    }
    try {
      if (typeof global.refreshActiveBadges === "function") global.refreshActiveBadges();
      if (typeof global.refreshExplainVisibility === "function") global.refreshExplainVisibility();
    } catch (_) {}
  }

  function toggle() {
    setOn(!RO.on);
  }

  function isOn() {
    return !!RO.on;
  }

  function resizePane(height) {
    const el = document.getElementById("roChart");
    if (!RO.paneChart || !el) return;
    try {
      RO.paneChart.applyOptions({ width: el.clientWidth, height: el.clientHeight || height || 160 });
    } catch (_) {}
  }

  function wireUi() {
    const btn = document.getElementById("btnRangeOsc");
    if (btn) btn.addEventListener("click", () => toggle());
    const lenEl = document.getElementById("roLength");
    if (lenEl) {
      lenEl.addEventListener("change", () => {
        RO.length = Math.max(2, Number(lenEl.value) || 50);
        if (RO.on) render(activeBars());
      });
    }
    const multEl = document.getElementById("roMult");
    if (multEl) {
      multEl.addEventListener("change", () => {
        RO.mult = Math.max(0.1, Number(multEl.value) || 2);
        if (RO.on) render(activeBars());
      });
    }
    const atrEl = document.getElementById("roAtrLen");
    if (atrEl) {
      atrEl.addEventListener("change", () => {
        RO.atrLen = Math.max(2, Number(atrEl.value) || 200);
        if (RO.on) render(activeBars());
      });
    }
  }

  function runTests() {
    const results = [];
    const check = (name, cond, detail) => {
      results.push({ name, ok: !!cond, detail: detail || "" });
      console.log(`[RangeOsc.test] ${cond ? "PASS" : "FAIL"} ${name}${detail ? " — " + detail : ""}`);
    };
    const bars = [];
    let px = 100;
    for (let i = 0; i < 260; i += 1) {
      px = px * (1 + Math.sin(i / 11) * 0.012 + (i % 17 === 0 ? -0.02 : 0.003));
      const d = new Date(Date.UTC(2024, 0, 2 + i));
      if (d.getUTCDay() === 0 || d.getUTCDay() === 6) continue;
      bars.push({
        time: d.toISOString().slice(0, 10),
        open: px * 0.995,
        high: px * 1.01,
        low: px * 0.99,
        close: px,
      });
    }
    const pack = computeRangeOscillator(bars, { length: 50, mult: 2, atrLen: 50 });
    check("osc points", pack.osc.length > 40, String(pack.osc.length));
    check("last osc finite", Number.isFinite(pack.meta.lastOsc), String(pack.meta.lastOsc));
    const ex = explainOsc(pack);
    check("explain", !!(ex.headline && ex.headline.indexOf("osc") >= 0), ex.headline);
    const summary = {
      pass: results.filter((r) => r.ok).length,
      fail: results.filter((r) => !r.ok).length,
      total: results.length,
      results,
    };
    console.log("[RangeOscillator.runTests]", summary);
    return summary;
  }

  if (typeof document !== "undefined") {
    if (document.readyState === "loading") {
      document.addEventListener("DOMContentLoaded", wireUi);
    } else {
      wireUi();
    }
  }

  global.RangeOscillator = {
    version: RO.version,
    computeRangeOscillator,
    explainOsc,
    render,
    setOn,
    toggle,
    isOn,
    resizePane,
    runTests,
    getPaneChart: () => RO.paneChart,
    getPaneSeries: () => RO.paneSeries,
    getState: () => ({
      on: RO.on,
      length: RO.length,
      mult: RO.mult,
      atrLen: RO.atrLen,
      lastPack: RO.lastPack,
      lastExplain: RO.lastExplain,
    }),
  };
})(typeof window !== "undefined" ? window : globalThis);
