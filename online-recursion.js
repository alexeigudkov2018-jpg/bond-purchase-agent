/**
 * XeL OnlineRecursion — port of core Pine streaming primitives for Market Terminal.
 * IIR1 mean + realized / mean-displacement dispersion bands + basement diagnostic.
 * Exposes window.OnlineRecursion.
 *
 * Inspired by TradingView library "onlineRecursion" © xel_arjona (MPL-2.0 concepts).
 */
(function (global) {
  "use strict";

  const MIN_FLOAT = 1e-16;

  const OR = {
    version: "1.0.0",
    on: false,
    span: 20,
    returnModel: "logarithmic", // arithmetic | logarithmic
    dispersionModel: "realized", // realized | meanDisplacement
    statistic: "dispersion", // alpha | innovation | standardized | dispersion
    series: { mean: null, upper: null, lower: null },
    paneChart: null,
    paneSeries: null,
    lastPack: null,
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

  function clamp(v, lo, hi) {
    return Math.max(lo, Math.min(hi, v));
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
      rightPriceScale: { borderColor: themeColor("--rule", "#B89856"), minimumWidth: 64 },
      timeScale: { borderColor: themeColor("--rule", "#B89856"), timeVisible: false, rightOffset: 6 },
    };
  }

  /** DecayModel.exponential → alpha = 2/(N+1) */
  function decayAlpha(span) {
    const n = Math.max(1, Number(span) || 20);
    return clamp(2 / (n + 1), 0, 1);
  }

  function relativeReturn(model, current, reference) {
    if (current == null || reference == null) return null;
    if (model === "logarithmic") {
      if (current <= 0 || reference <= 0) return null;
      return Math.log(current / reference);
    }
    if (reference === 0) return null;
    return current / reference - 1;
  }

  function relativeProjection(model, reference, displacement) {
    if (reference == null || displacement == null) return null;
    if (model === "logarithmic") {
      if (reference <= 0) return null;
      return reference * Math.exp(displacement);
    }
    if (reference === 0) return null;
    return reference * (1 + displacement);
  }

  function rootSecondMoment(mean, sigma) {
    if (mean == null || sigma == null) return null;
    return Math.sqrt(Math.max(mean * mean + sigma * sigma, 0));
  }

  /** Normalized EW central moments (mean + m2) — subset of AdaptiveMomentsState. */
  function Moments() {
    return { mean: null, m2: 0, w2: 1 };
  }

  function momentsUpdate(state, input, alpha) {
    if (input == null || alpha == null) return state;
    const a = clamp(alpha, 0, 1);
    if (state.mean == null) {
      state.mean = input;
      state.m2 = 0;
      state.w2 = 1;
      return state;
    }
    if (a >= 1) {
      state.mean = input;
      state.m2 = 0;
      state.w2 = 1;
      return state;
    }
    if (a <= 0) return state;
    const ret = 1 - a;
    const delta = input - state.mean;
    state.mean = state.mean + a * delta;
    state.m2 = ret * state.m2 + a * ret * delta * delta;
    state.w2 = ret * ret * state.w2 + a * a;
    return state;
  }

  function momentsSigma(state) {
    if (state.mean == null || state.m2 < 0) return null;
    return Math.sqrt(Math.max(state.m2, 0));
  }

  /** First-order IIR: y = a*x + (1-a)*y_prev */
  function iirUpdate(prev, input, alpha, init) {
    if (input == null || alpha == null) return prev;
    const a = clamp(alpha, 0, 1);
    if (prev == null) return init != null ? init : input;
    return a * input + (1 - a) * prev;
  }

  /**
   * Compute online recursion pack for OHLC bars.
   * Returns aligned {mean, upper, lower, dispersion, innovation, standardized, alpha} series.
   */
  function computeOnlineRecursion(bars, options) {
    const opts = options || {};
    const span = Math.max(1, Number(opts.span) || 20);
    const returnModel = opts.returnModel === "arithmetic" ? "arithmetic" : "logarithmic";
    const dispersionModel = opts.dispersionModel === "meanDisplacement" ? "meanDisplacement" : "realized";
    const alphaFixed = decayAlpha(span);

    const meanPts = [];
    const upperPts = [];
    const lowerPts = [];
    const dispPts = [];
    const innovPts = [];
    const stdInnovPts = [];
    const alphaPts = [];

    let meanState = null;
    let returnMoments = Moments();
    let dispMoments = Moments();
    let prevClose = null;
    let prevPublishedDisp = null;

    for (let i = 0; i < bars.length; i += 1) {
      const b = bars[i];
      const time = b.time;
      const o = num(b.open);
      const h = num(b.high);
      const l = num(b.low);
      const c = num(b.close);
      if (c == null) continue;

      const hlc3 = o != null && h != null && l != null ? (h + l + c) / 3 : c;
      const alpha = alphaFixed;
      const previousMean = meanState;

      meanState = iirUpdate(meanState, hlc3, alpha, o != null ? o : hlc3);

      // Realized return (close-to-close)
      let realized = null;
      if (prevClose != null) realized = relativeReturn(returnModel, c, prevClose);

      // Update return distribution (realized model input stream)
      if (realized != null) momentsUpdate(returnMoments, realized, alpha);

      // Mean-displacement: close vs previous mean (Pine timing)
      let displacement = null;
      if (dispersionModel === "meanDisplacement") {
        const ref = previousMean != null ? previousMean : meanState;
        displacement = relativeReturn(returnModel, c, ref);
        if (displacement != null) momentsUpdate(dispMoments, displacement, alpha);
      }

      const useMoments = dispersionModel === "meanDisplacement" ? dispMoments : returnMoments;
      const m = useMoments.mean;
      const s = momentsSigma(useMoments);
      const dispersion = rootSecondMoment(m, s);

      let upper = null;
      let lower = null;
      if (meanState != null && dispersion != null) {
        upper = relativeProjection(returnModel, meanState, dispersion);
        lower = relativeProjection(returnModel, meanState, -dispersion);
      }

      const innovation =
        previousMean != null ? relativeReturn(returnModel, hlc3, previousMean) : null;
      const standardized =
        innovation != null && prevPublishedDisp != null && prevPublishedDisp > MIN_FLOAT
          ? innovation / prevPublishedDisp
          : null;

      if (meanState != null) meanPts.push({ time, value: meanState });
      if (upper != null) upperPts.push({ time, value: upper });
      if (lower != null) lowerPts.push({ time, value: lower });
      if (dispersion != null) dispPts.push({ time, value: dispersion });
      if (innovation != null) innovPts.push({ time, value: innovation });
      if (standardized != null) stdInnovPts.push({ time, value: standardized });
      alphaPts.push({ time, value: alpha });

      if (dispersion != null) prevPublishedDisp = dispersion;
      prevClose = c;
    }

    const lastDisp = dispPts.length ? dispPts[dispPts.length - 1].value : null;
    const lastMean = meanPts.length ? meanPts[meanPts.length - 1].value : null;
    return {
      mean: meanPts,
      upper: upperPts,
      lower: lowerPts,
      dispersion: dispPts,
      innovation: innovPts,
      standardized: stdInnovPts,
      alpha: alphaPts,
      meta: {
        span,
        alpha: alphaFixed,
        returnModel,
        dispersionModel,
        lastMean,
        lastDisp,
        n: meanPts.length,
      },
    };
  }

  function clearPriceSeries() {
    const chart = global.priceChart;
    ["mean", "upper", "lower"].forEach((key) => {
      if (OR.series[key] && chart) {
        try {
          chart.removeSeries(OR.series[key]);
        } catch (_) {}
      }
      OR.series[key] = null;
    });
  }

  function ensurePriceSeries() {
    const chart = global.priceChart;
    const LC = global.LightweightCharts;
    if (!chart || !LC) return;
    if (!OR.series.mean) {
      OR.series.mean = chart.addLineSeries({
        color: "#C47A1A",
        lineWidth: 2,
        title: "OR Mean",
        priceLineVisible: false,
      });
    }
    if (!OR.series.upper) {
      OR.series.upper = chart.addLineSeries({
        color: "#1F7A6C",
        lineWidth: 1,
        title: "OR Upper",
        priceLineVisible: false,
      });
    }
    if (!OR.series.lower) {
      OR.series.lower = chart.addLineSeries({
        color: "#1F7A6C",
        lineWidth: 1,
        title: "OR Lower",
        priceLineVisible: false,
      });
    }
  }

  function ensurePaneChart() {
    const LC = global.LightweightCharts;
    const el = document.getElementById("orChart");
    if (!LC || !el) return null;
    if (OR.paneChart) return OR.paneChart;
    OR.paneChart = LC.createChart(el, Object.assign(chartBase(160), { height: 160 }));
    OR.paneSeries = OR.paneChart.addHistogramSeries({
      priceFormat: { type: "price", precision: 4, minMove: 0.0001 },
      color: themeColor("--blue", "#1D3E6E"),
    });
    try {
      if (typeof global.bindRangeSync === "function") global.bindRangeSync(OR.paneChart);
      if (typeof global.bindCrosshairSync === "function") global.bindCrosshairSync(OR.paneChart);
    } catch (_) {}
    const price = global.priceChart;
    if (price && price.timeScale) {
      try {
        price.timeScale().subscribeVisibleLogicalRangeChange(() => {
          if (!OR.on || !OR.paneChart) return;
          try {
            const r = price.timeScale().getVisibleLogicalRange();
            if (r) OR.paneChart.timeScale().setVisibleLogicalRange(r);
          } catch (_) {}
        });
      } catch (_) {}
    }
    return OR.paneChart;
  }

  function diagnosticSeries(pack) {
    switch (OR.statistic) {
      case "alpha":
        return pack.alpha;
      case "innovation":
        return pack.innovation;
      case "standardized":
        return pack.standardized;
      default:
        return pack.dispersion;
    }
  }

  function syncPaneRange() {
    const price = global.priceChart;
    if (!price || !OR.paneChart) return;
    try {
      const r = price.timeScale().getVisibleLogicalRange();
      if (r) OR.paneChart.timeScale().setVisibleLogicalRange(r);
      const opts = price.timeScale().options ? price.timeScale().options() : null;
      if (opts) {
        OR.paneChart.timeScale().applyOptions({
          barSpacing: opts.barSpacing,
          rightOffset: opts.rightOffset,
        });
      }
    } catch (_) {}
  }

  function render(bars) {
    const box = document.getElementById("orBox");
    const hint = document.getElementById("orHint");
    if (!OR.on) {
      if (box) box.style.display = "none";
      clearPriceSeries();
      return null;
    }
    const src = bars && bars.length ? bars : activeBars();
    if (!src.length) {
      if (box) box.style.display = "block";
      if (hint) hint.textContent = "Нет свечей для Online Recursion";
      return null;
    }
    const pack = computeOnlineRecursion(src, {
      span: OR.span,
      returnModel: OR.returnModel,
      dispersionModel: OR.dispersionModel,
    });
    OR.lastPack = pack;

    ensurePriceSeries();
    if (OR.series.mean) OR.series.mean.setData(pack.mean);
    if (OR.series.upper) OR.series.upper.setData(pack.upper);
    if (OR.series.lower) OR.series.lower.setData(pack.lower);

    if (box) box.style.display = "block";
    ensurePaneChart();
    const diag = diagnosticSeries(pack) || [];
    if (OR.paneSeries) {
      const color = themeColor("--blue", "#1D3E6E");
      OR.paneSeries.setData(
        diag.map((p) => ({
          time: p.time,
          value: p.value,
          color: p.value >= 0 ? "rgba(31,122,108,0.55)" : "rgba(166,38,38,0.45)",
        }))
      );
      try {
        OR.paneSeries.applyOptions({ color });
      } catch (_) {}
    }

    if (hint) {
      const m = pack.meta || {};
      hint.textContent =
        "α=" +
        (m.alpha != null ? m.alpha.toFixed(4) : "—") +
        " · N=" +
        (m.span || OR.span) +
        " · " +
        (m.returnModel || OR.returnModel) +
        " · " +
        (m.dispersionModel || OR.dispersionModel) +
        (m.lastDisp != null ? " · disp " + m.lastDisp.toFixed(4) : "") +
        (m.lastMean != null ? " · mean " + m.lastMean.toFixed(2) : "");
    }

    requestAnimationFrame(() => {
      const el = document.getElementById("orChart");
      if (OR.paneChart && el) {
        try {
          OR.paneChart.applyOptions({ width: el.clientWidth, height: el.clientHeight || 160 });
        } catch (_) {}
      }
      syncPaneRange();
      setTimeout(syncPaneRange, 50);
    });

    try {
      if (typeof global.refreshActiveBadges === "function") global.refreshActiveBadges();
      if (typeof global.refreshExplainVisibility === "function") global.refreshExplainVisibility();
    } catch (_) {}

    return pack;
  }

  function setOn(on) {
    OR.on = !!on;
    const btn = document.getElementById("btnOnlineRecursion");
    if (btn) btn.classList.toggle("active", OR.on);
    if (!OR.on) {
      clearPriceSeries();
      const box = document.getElementById("orBox");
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
    setOn(!OR.on);
  }

  function isOn() {
    return !!OR.on;
  }

  function resizePane(height) {
    const el = document.getElementById("orChart");
    if (!OR.paneChart || !el) return;
    try {
      OR.paneChart.applyOptions({ width: el.clientWidth, height: el.clientHeight || height || 160 });
    } catch (_) {}
  }

  function wireUi() {
    const btn = document.getElementById("btnOnlineRecursion");
    if (btn) btn.addEventListener("click", () => toggle());

    const spanEl = document.getElementById("orSpan");
    if (spanEl) {
      spanEl.addEventListener("change", () => {
        OR.span = Math.max(1, Number(spanEl.value) || 20);
        if (OR.on) render(activeBars());
      });
    }
    const retEl = document.getElementById("orReturnModel");
    if (retEl) {
      retEl.addEventListener("change", () => {
        OR.returnModel = retEl.value === "arithmetic" ? "arithmetic" : "logarithmic";
        if (OR.on) render(activeBars());
      });
    }
    const dispEl = document.getElementById("orDispersionModel");
    if (dispEl) {
      dispEl.addEventListener("change", () => {
        OR.dispersionModel = dispEl.value === "meanDisplacement" ? "meanDisplacement" : "realized";
        if (OR.on) render(activeBars());
      });
    }
    const statEl = document.getElementById("orStatistic");
    if (statEl) {
      statEl.addEventListener("change", () => {
        OR.statistic = statEl.value || "dispersion";
        if (OR.on) render(activeBars());
      });
    }
  }

  function runTests() {
    const results = [];
    const check = (name, cond, detail) => {
      results.push({ name, ok: !!cond, detail: detail || "" });
      console.log(`[OnlineRecursion.test] ${cond ? "PASS" : "FAIL"} ${name}${detail ? " — " + detail : ""}`);
    };

    check("decayAlpha(20)", Math.abs(decayAlpha(20) - 2 / 21) < 1e-12, String(decayAlpha(20)));
    check("log return", Math.abs(relativeReturn("logarithmic", Math.E, 1) - 1) < 1e-12);
    check(
      "log project",
      Math.abs(relativeProjection("logarithmic", 100, Math.log(1.1)) - 110) < 1e-9
    );

    let m = null;
    m = iirUpdate(m, 10, 1);
    m = iirUpdate(m, 20, 0.5);
    check("iir mid", Math.abs(m - 15) < 1e-12, String(m));

    const bars = [];
    let px = 100;
    for (let i = 0; i < 80; i += 1) {
      px = px * (1 + (i % 7 === 0 ? -0.02 : 0.008));
      const d = new Date(Date.UTC(2025, 0, 2 + i));
      if (d.getUTCDay() === 0 || d.getUTCDay() === 6) continue;
      const c = px;
      bars.push({
        time: d.toISOString().slice(0, 10),
        open: c * 0.99,
        high: c * 1.01,
        low: c * 0.98,
        close: c,
      });
    }
    const pack = computeOnlineRecursion(bars, { span: 20, returnModel: "logarithmic", dispersionModel: "realized" });
    check("pack mean len", pack.mean.length > 40, String(pack.mean.length));
    check("pack bands", pack.upper.length > 10 && pack.lower.length > 10);
    check("upper >= mean", pack.upper[pack.upper.length - 1].value >= pack.mean[pack.mean.length - 1].value);
    check("disp positive", pack.meta.lastDisp != null && pack.meta.lastDisp >= 0, String(pack.meta.lastDisp));

    const summary = {
      pass: results.filter((r) => r.ok).length,
      fail: results.filter((r) => !r.ok).length,
      total: results.length,
      results,
    };
    console.log("[OnlineRecursion.runTests]", summary);
    return summary;
  }

  if (typeof document !== "undefined") {
    if (document.readyState === "loading") {
      document.addEventListener("DOMContentLoaded", wireUi);
    } else {
      wireUi();
    }
  }

  global.OnlineRecursion = {
    version: OR.version,
    computeOnlineRecursion,
    decayAlpha,
    relativeReturn,
    relativeProjection,
    render,
    setOn,
    toggle,
    isOn,
    resizePane,
    runTests,
    getState: () => ({
      on: OR.on,
      span: OR.span,
      returnModel: OR.returnModel,
      dispersionModel: OR.dispersionModel,
      statistic: OR.statistic,
      lastPack: OR.lastPack,
    }),
    getPaneChart: () => OR.paneChart,
    getPaneSeries: () => OR.paneSeries,
  };
})(typeof window !== "undefined" ? window : globalThis);
