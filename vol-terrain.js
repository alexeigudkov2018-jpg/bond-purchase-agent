/**
 * Vol Profile 3D — Market Terminal volume + VWAP helpers.
 *
 * Price overlay: VWAP only (no volume planks — keeps candles readable).
 * Basement: candlesticks + 3D volume bars + ROC / VWAP ribbons.
 *
 * Classic VP math (buckets / POC / VA) is public-domain TA.
 * Visuals are original canvas (not a port of any TradingView CC BY-NC-SA script).
 * Exposes window.VolTerrain.
 */
(function (global) {
  "use strict";

  const VT = {
    version: "2.5.0",
    zoomBound: false,
    crosshairBound: false,
    crosshairTime: null,
    _basementArgs: null,
    _barXs: null,
    buckets: 24,
    lookback: 120,
    rocPeriod: 12,
    volSmaPeriod: 20,
    tilt: 0.55,
    widthScale: 0.72,
    vaPct: 0.7,
    splitBullBear: true,
    showVwap: true,
    showProfileOnPrice: false,
    useVisible: true,
    canvas: null,
    ctx: null,
    overlay: null,
    overlayCtx: null,
    lastMeta: null,
    lastBars: null,
    lastProfile: null,
    rangeBound: false,
    raf: 0,
  };

  function themeColor(name, fallback) {
    try {
      const v = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
      return v || fallback;
    } catch (e) {
      return fallback;
    }
  }

  function clamp(v, lo, hi) {
    return Math.max(lo, Math.min(hi, v));
  }

  function sma(values, period) {
    const out = new Array(values.length).fill(null);
    const n = Math.max(1, Math.floor(period || 1));
    let sum = 0;
    let count = 0;
    for (let i = 0; i < values.length; i++) {
      const v = values[i];
      if (v != null && Number.isFinite(v)) {
        sum += v;
        count += 1;
      }
      if (i >= n) {
        const old = values[i - n];
        if (old != null && Number.isFinite(old)) {
          sum -= old;
          count -= 1;
        }
      }
      if (i >= n - 1 && count === n) out[i] = sum / n;
    }
    return out;
  }

  function rocSeries(values, period) {
    const out = new Array(values.length).fill(null);
    const n = Math.max(1, Math.floor(period || 1));
    for (let i = n; i < values.length; i++) {
      const cur = values[i];
      const prev = values[i - n];
      if (cur == null || prev == null || !Number.isFinite(cur) || !Number.isFinite(prev) || prev === 0) {
        continue;
      }
      out[i] = 100 * (cur / prev - 1);
    }
    return out;
  }

  /** Session/window VWAP from typical price (H+L+C)/3 × volume. */
  function vwapSeries(bars) {
    const out = new Array((bars || []).length).fill(null);
    let cumPV = 0;
    let cumV = 0;
    for (let i = 0; i < out.length; i++) {
      const bar = bars[i];
      const h = Number(bar && bar.high);
      const l = Number(bar && bar.low);
      const c = Number(bar && bar.close);
      const v = Number(bar && bar.volume);
      if (![h, l, c, v].every(Number.isFinite) || v <= 0) continue;
      const tp = (h + l + c) / 3;
      cumPV += tp * v;
      cumV += v;
      if (cumV > 0) out[i] = cumPV / cumV;
    }
    return out;
  }

  function hexAlpha(hex, a) {
    const h = (hex || "#888888").replace("#", "");
    if (h.length !== 6) return "rgba(100,100,100," + a + ")";
    const r = parseInt(h.slice(0, 2), 16);
    const g = parseInt(h.slice(2, 4), 16);
    const b = parseInt(h.slice(4, 6), 16);
    return "rgba(" + r + "," + g + "," + b + "," + a + ")";
  }

  function sliceBars(bars, opts) {
    const options = opts || {};
    const lookback = clamp(Math.floor(options.lookback || VT.lookback), 10, 800);
    let slice = bars || [];
    let fromVisible = false;
    if (options.useVisible !== false && VT.useVisible) {
      try {
        const chart = global.priceChart;
        if (chart && chart.timeScale && slice.length) {
          const range = chart.timeScale().getVisibleLogicalRange();
          if (range && Number.isFinite(range.from) && Number.isFinite(range.to)) {
            const from = clamp(Math.floor(range.from), 0, slice.length - 1);
            const to = clamp(Math.ceil(range.to), from, slice.length - 1);
            if (to - from >= 8) {
              slice = slice.slice(from, to + 1);
              fromVisible = true;
            }
          }
        }
      } catch (e) {}
    }
    // Visible window wins — do not truncate synced panes with lookback.
    if (!fromVisible && slice.length > lookback) slice = slice.slice(slice.length - lookback);
    return slice;
  }

  /**
   * Classic volume profile: each bar's volume goes to the bucket of its typical price
   * (or is spread across [low,high] when spread=true).
   */
  function buildProfile(bars, opts) {
    const options = opts || {};
    const bucketCount = clamp(Math.floor(options.buckets || VT.buckets), 8, 80);
    const spread = options.spread !== false;
    const vaPct = clamp(Number(options.vaPct != null ? options.vaPct : VT.vaPct), 0.5, 0.95);
    const slice = Array.isArray(bars) ? bars : [];
    const empty = {
      rows: [],
      bucketCount,
      priceMin: 0,
      priceMax: 1,
      step: 1,
      maxVol: 0,
      totalVol: 0,
      pocIdx: 0,
      vahIdx: 0,
      valIdx: 0,
      pocPrice: 0,
      vahPrice: 0,
      valPrice: 0,
      bars: slice,
    };
    if (!slice.length) return empty;

    let priceMin = Infinity;
    let priceMax = -Infinity;
    for (let i = 0; i < slice.length; i++) {
      const lo = Number(slice[i].low);
      const hi = Number(slice[i].high);
      if (Number.isFinite(lo)) priceMin = Math.min(priceMin, lo);
      if (Number.isFinite(hi)) priceMax = Math.max(priceMax, hi);
    }
    if (!(priceMax > priceMin)) {
      const c = Number(slice[slice.length - 1].close) || 1;
      priceMin = c * 0.99;
      priceMax = c * 1.01;
    }
    const step = (priceMax - priceMin) / bucketCount;
    const bull = new Float64Array(bucketCount);
    const bear = new Float64Array(bucketCount);
    const total = new Float64Array(bucketCount);

    for (let i = 0; i < slice.length; i++) {
      const bar = slice[i];
      const vol = Number(bar.volume);
      if (!Number.isFinite(vol) || vol <= 0) continue;
      const op = Number(bar.open);
      const cl = Number(bar.close);
      const lo = Number(bar.low);
      const hi = Number(bar.high);
      const isBull = Number.isFinite(cl) && Number.isFinite(op) ? cl >= op : true;
      let i0;
      let i1;
      if (spread && Number.isFinite(lo) && Number.isFinite(hi) && hi > lo) {
        i0 = clamp(Math.floor((lo - priceMin) / step), 0, bucketCount - 1);
        i1 = clamp(Math.floor((hi - priceMin) / step), 0, bucketCount - 1);
      } else {
        const typ =
          Number.isFinite(hi) && Number.isFinite(lo) && Number.isFinite(cl)
            ? (hi + lo + cl) / 3
            : Number.isFinite(cl)
              ? cl
              : (priceMin + priceMax) / 2;
        i0 = i1 = clamp(Math.floor((typ - priceMin) / step), 0, bucketCount - 1);
      }
      if (i1 < i0) {
        const tmp = i0;
        i0 = i1;
        i1 = tmp;
      }
      const share = vol / (i1 - i0 + 1);
      for (let r = i0; r <= i1; r++) {
        if (isBull) bull[r] += share;
        else bear[r] += share;
        total[r] += share;
      }
    }

    let maxVol = 0;
    let totalVol = 0;
    let pocIdx = 0;
    for (let r = 0; r < bucketCount; r++) {
      totalVol += total[r];
      if (total[r] > maxVol) {
        maxVol = total[r];
        pocIdx = r;
      }
    }

    // Value area: expand from POC until vaPct of volume covered
    let covered = total[pocIdx];
    let lo = pocIdx;
    let hi = pocIdx;
    const target = totalVol * vaPct;
    while (covered < target && (lo > 0 || hi < bucketCount - 1)) {
      const nextLo = lo > 0 ? total[lo - 1] : -1;
      const nextHi = hi < bucketCount - 1 ? total[hi + 1] : -1;
      if (nextHi > nextLo) {
        hi += 1;
        covered += total[hi];
      } else if (nextLo >= 0) {
        lo -= 1;
        covered += total[lo];
      } else break;
    }

    const rows = [];
    for (let r = 0; r < bucketCount; r++) {
      rows.push({
        idx: r,
        priceLo: priceMin + r * step,
        priceHi: priceMin + (r + 1) * step,
        mid: priceMin + (r + 0.5) * step,
        bull: bull[r],
        bear: bear[r],
        total: total[r],
        inVA: r >= lo && r <= hi,
      });
    }

    return {
      rows,
      bucketCount,
      priceMin,
      priceMax,
      step,
      maxVol: maxVol || 1,
      totalVol,
      pocIdx,
      vahIdx: hi,
      valIdx: lo,
      pocPrice: priceMin + (pocIdx + 0.5) * step,
      vahPrice: priceMin + (hi + 1) * step,
      valPrice: priceMin + lo * step,
      bars: slice,
    };
  }

  /**
   * Time×price grid for basement isometric terrain.
   */
  function buildVolumeGrid(bars, opts) {
    const options = opts || {};
    const bucketCount = clamp(Math.floor(options.buckets || VT.buckets), 8, 64);
    const lookback = clamp(Math.floor(options.lookback || VT.lookback), 20, 400);
    const slice = bars && bars.length > lookback ? bars.slice(bars.length - lookback) : bars || [];
    const empty = {
      cols: 0,
      rows: bucketCount,
      bull: [],
      bear: [],
      total: [],
      priceMin: 0,
      priceMax: 1,
      step: 1,
      maxCell: 0,
      pocRow: 0,
      pocVol: 0,
      bars: slice,
    };
    if (!slice.length) return empty;

    let priceMin = Infinity;
    let priceMax = -Infinity;
    for (let i = 0; i < slice.length; i++) {
      const lo = Number(slice[i].low);
      const hi = Number(slice[i].high);
      if (Number.isFinite(lo)) priceMin = Math.min(priceMin, lo);
      if (Number.isFinite(hi)) priceMax = Math.max(priceMax, hi);
    }
    if (!(priceMax > priceMin)) {
      const c = Number(slice[slice.length - 1].close) || 1;
      priceMin = c * 0.99;
      priceMax = c * 1.01;
    }
    const step = (priceMax - priceMin) / bucketCount;
    const cols = slice.length;
    const bull = Array.from({ length: cols }, () => new Float64Array(bucketCount));
    const bear = Array.from({ length: cols }, () => new Float64Array(bucketCount));
    const total = Array.from({ length: cols }, () => new Float64Array(bucketCount));
    let maxCell = 0;
    for (let t = 0; t < cols; t++) {
      const bar = slice[t];
      const vol = Number(bar.volume);
      if (!Number.isFinite(vol) || vol <= 0) continue;
      const lo = Number(bar.low);
      const hi = Number(bar.high);
      const cl = Number(bar.close);
      const op = Number(bar.open);
      const isBull = Number.isFinite(cl) && Number.isFinite(op) ? cl >= op : true;
      let i0;
      let i1;
      if (Number.isFinite(lo) && Number.isFinite(hi) && hi > lo) {
        i0 = clamp(Math.floor((lo - priceMin) / step), 0, bucketCount - 1);
        i1 = clamp(Math.floor((hi - priceMin) / step), 0, bucketCount - 1);
      } else {
        const typ = Number.isFinite(cl) ? cl : (priceMin + priceMax) / 2;
        i0 = i1 = clamp(Math.floor((typ - priceMin) / step), 0, bucketCount - 1);
      }
      if (i1 < i0) {
        const tmp = i0;
        i0 = i1;
        i1 = tmp;
      }
      const share = vol / (i1 - i0 + 1);
      for (let r = i0; r <= i1; r++) {
        if (isBull) bull[t][r] += share;
        else bear[t][r] += share;
        total[t][r] += share;
        if (total[t][r] > maxCell) maxCell = total[t][r];
      }
    }
    const profile = new Float64Array(bucketCount);
    for (let t = 0; t < cols; t++) {
      for (let r = 0; r < bucketCount; r++) profile[r] += total[t][r];
    }
    let pocRow = 0;
    let pocVol = 0;
    for (let r = 0; r < bucketCount; r++) {
      if (profile[r] > pocVol) {
        pocVol = profile[r];
        pocRow = r;
      }
    }
    return {
      cols,
      rows: bucketCount,
      bull,
      bear,
      total,
      profile,
      priceMin,
      priceMax,
      step,
      maxCell: maxCell || 1,
      pocRow,
      pocVol,
      bars: slice,
    };
  }

  function project(t, row, h, layout) {
    const x = layout.originX + t * layout.dxTime + row * layout.dxPrice;
    const y = layout.originY - row * layout.dyPrice - h * layout.dzVol + t * layout.dyTime;
    return { x, y };
  }

  function ensureBasementCanvas(host) {
    if (!host) return null;
    let canvas = host.querySelector("canvas.vt-canvas");
    if (!canvas) {
      canvas = document.createElement("canvas");
      canvas.className = "vt-canvas";
      canvas.setAttribute("aria-label", "Volume terrain 3D");
      host.appendChild(canvas);
    }
    VT.canvas = canvas;
    VT.ctx = canvas.getContext("2d");
    return canvas;
  }

  function resizeBasement(host) {
    const canvas = ensureBasementCanvas(host);
    if (!host || !canvas) return;
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const w = Math.max(160, host.clientWidth || 480);
    const h = Math.max(180, host.clientHeight || 280);
    canvas.width = Math.round(w * dpr);
    canvas.height = Math.round(h * dpr);
    canvas.style.width = w + "px";
    canvas.style.height = h + "px";
    if (VT.ctx) VT.ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  }

  function ensureOverlay() {
    const wrap = document.querySelector(".wrap.chart-pane") || document.getElementById("price")?.parentElement;
    if (!wrap) return null;
    let canvas = document.getElementById("vp3dOverlay");
    if (!canvas) {
      canvas = document.createElement("canvas");
      canvas.id = "vp3dOverlay";
      canvas.className = "vp3d-overlay";
      canvas.setAttribute("aria-hidden", "true");
      wrap.appendChild(canvas);
    }
    VT.overlay = canvas;
    VT.overlayCtx = canvas.getContext("2d");
    return canvas;
  }

  function resizeOverlay() {
    const canvas = ensureOverlay();
    const host = canvas && canvas.parentElement;
    if (!canvas || !host) return;
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const w = Math.max(120, host.clientWidth || 400);
    const h = Math.max(120, host.clientHeight || 420);
    canvas.width = Math.round(w * dpr);
    canvas.height = Math.round(h * dpr);
    canvas.style.width = w + "px";
    canvas.style.height = h + "px";
    if (VT.overlayCtx) VT.overlayCtx.setTransform(dpr, 0, 0, dpr, 0, 0);
  }

  function clearOverlay() {
    if (!VT.overlay || !VT.overlayCtx) return;
    const w = VT.overlay.clientWidth || 0;
    const h = VT.overlay.clientHeight || 0;
    VT.overlayCtx.clearRect(0, 0, w, h);
  }

  function priceY(series, price) {
    try {
      const y = series.priceToCoordinate(price);
      return y == null || Number.isNaN(y) ? null : y;
    } catch (e) {
      return null;
    }
  }

  function timeX(chart, time) {
    try {
      const x = chart.timeScale().timeToCoordinate(time);
      return x == null || Number.isNaN(x) ? null : x;
    } catch (e) {
      return null;
    }
  }

  /** Prefer ROC basement chart (same width / left scale) so 3D strip matches the pane above. */
  function syncXChart() {
    return global.volRocChart || global.priceChart || null;
  }

  function chartElFor(chart) {
    if (chart && global.volRocChart && chart === global.volRocChart) {
      return document.getElementById("volRocChart");
    }
    return document.getElementById("price");
  }

  function priceScaleWidth(chart, id) {
    try {
      if (!chart || !chart.priceScale) return 0;
      const w = chart.priceScale(id).width();
      return Number.isFinite(w) && w > 0 ? w : 0;
    } catch (e) {
      return 0;
    }
  }

  /**
   * Map LWC time → canvas X on a full-width host.
   * timeToCoordinate is relative to the plot (after left scale); shift by left
   * scale width so columns line up with the ROC pane above.
   */
  function timeXOnHost(chart, time, hostWidth) {
    const x = timeX(chart, time);
    if (x == null) return null;
    const left = priceScaleWidth(chart, "left");
    let xx = x + left;
    const el = chartElFor(chart);
    const srcW = el && el.clientWidth ? el.clientWidth : 0;
    if (srcW > 0 && hostWidth > 0 && Math.abs(srcW - hostWidth) > 1.5) {
      xx = xx * (hostWidth / srcW);
    }
    return xx;
  }

  function fillPlank(ctx, x0, yT, x1, yT2, x1b, yB2, x0b, yB, fill, stroke) {
    ctx.beginPath();
    ctx.moveTo(x0, yT);
    ctx.lineTo(x1, yT2);
    ctx.lineTo(x1b, yB2);
    ctx.lineTo(x0b, yB);
    ctx.closePath();
    ctx.fillStyle = fill;
    ctx.fill();
    if (stroke) {
      ctx.strokeStyle = stroke;
      ctx.lineWidth = 1;
      ctx.stroke();
    }
  }

  /**
   * Price overlay: VWAP only (volume planks stay off so candles stay readable).
   */
  function drawOverlayProfile(profile) {
    resizeOverlay();
    const ctx = VT.overlayCtx;
    const canvas = VT.overlay;
    const chart = global.priceChart;
    const series = global.priceSeries;
    if (!ctx || !canvas || !chart || !series || !profile || !profile.bars || !profile.bars.length) {
      clearOverlay();
      return;
    }
    const cssW = canvas.clientWidth || 400;
    const cssH = canvas.clientHeight || 420;
    ctx.clearRect(0, 0, cssW, cssH);

    const slice = profile.bars || [];
    if (slice.length < 2) return;
    const muted = themeColor("--muted", "#5C4F38");
    let lastVwap = null;

    if (VT.showVwap) {
      const warn = themeColor("--warn", "#C47A1A");
      const vw = vwapSeries(slice);
      ctx.beginPath();
      let started = false;
      let lastPt = null;
      for (let i = 0; i < slice.length; i++) {
        if (vw[i] == null) continue;
        const x = timeX(chart, slice[i].time);
        const y = priceY(series, vw[i]);
        if (x == null || y == null) continue;
        if (!started) {
          ctx.moveTo(x, y);
          started = true;
        } else {
          ctx.lineTo(x, y);
        }
        lastPt = { x: x, y: y, v: vw[i] };
        lastVwap = vw[i];
      }
      if (started) {
        ctx.strokeStyle = hexAlpha(warn, 0.95);
        ctx.lineWidth = 2.2;
        ctx.stroke();
      }
      if (lastPt) {
        ctx.fillStyle = warn;
        ctx.font = '11px "JetBrains Mono", Consolas, monospace';
        ctx.textAlign = "left";
        ctx.fillText("VWAP " + lastPt.v.toFixed(2), lastPt.x + 6, lastPt.y - 4);
      }
    }
    profile.lastVwap = lastVwap;

    ctx.fillStyle = muted;
    ctx.font = '10px "JetBrains Mono", Consolas, monospace';
    ctx.textAlign = "left";
    ctx.fillText(VT.showVwap ? "VWAP · объём в подвале" : "объём в подвале", 10, 14);
  }

  /**
   * Basement: OHLC candles + 3D volume, X locked to ROC/price LWC timeToCoordinate
   * so the strip stays in sync with the pane above and the main chart (by time).
   */
  function drawBasementCandles3D(bars, profile, meta) {
    const host = document.getElementById("volTerrainHost");
    const ctx = VT.ctx;
    const canvas = VT.canvas;
    const chart = syncXChart();
    if (!host || !ctx || !canvas || !bars || !bars.length) return;
    VT._basementArgs = { bars: bars, profile: profile, meta: meta || {} };
    resizeBasement(host);
    bindBasementCrosshair();
    const cssW = canvas.clientWidth || 480;
    const cssH = canvas.clientHeight || 320;
    const paper = themeColor("--chart-bg", themeColor("--paper", "#FCF8E3"));
    const ink = themeColor("--ink", "#1C1915");
    const muted = themeColor("--muted", "#5C4F38");
    const rule = themeColor("--rule", "#B89856");
    const up = themeColor("--up", "#1B6B3A");
    const down = themeColor("--down", "#A62626");
    const blue = themeColor("--blue", "#1D3E6E");
    const warn = themeColor("--warn", "#C47A1A");

    ctx.clearRect(0, 0, cssW, cssH);
    ctx.fillStyle = paper;
    ctx.fillRect(0, 0, cssW, cssH);

    const padT = 20;
    const padB = 10;
    const gap = 8;
    const usableH = cssH - padT - padB;
    if (usableH < 100) return;
    const candleH = Math.floor(usableH * 0.62);
    const volH = usableH - candleH - gap;
    const candleTop = padT;
    const volTop = padT + candleH + gap;
    const n = bars.length;

    // X from ROC pane (fallback: price) — matches left/right scale gutters of the strip above.
    const xs = new Array(n);
    let prevX = null;
    let gapSum = 0;
    let gapCount = 0;
    for (let i = 0; i < n; i++) {
      const x = chart ? timeXOnHost(chart, bars[i].time, cssW) : null;
      xs[i] = x;
      if (x != null && prevX != null) {
        gapSum += Math.abs(x - prevX);
        gapCount += 1;
      }
      if (x != null) prevX = x;
    }
    VT._barXs = xs;
    const slot = gapCount ? gapSum / gapCount : Math.max(4, cssW / Math.max(1, n));
    const bodyW = Math.max(2, Math.min(10, slot * 0.55));

    let pMin = Infinity;
    let pMax = -Infinity;
    let vMax = 0;
    for (let i = 0; i < n; i++) {
      const hi = Number(bars[i].high);
      const lo = Number(bars[i].low);
      const v = Number(bars[i].volume);
      if (Number.isFinite(hi)) pMax = Math.max(pMax, hi);
      if (Number.isFinite(lo)) pMin = Math.min(pMin, lo);
      if (Number.isFinite(v) && v > vMax) vMax = v;
    }
    if (!(pMax > pMin)) {
      pMin = 0;
      pMax = 1;
    }
    const pPad = (pMax - pMin) * 0.06 || 0.01;
    pMin -= pPad;
    pMax += pPad;
    vMax = vMax || 1;

    const yPrice = (p) => candleTop + ((pMax - p) / (pMax - pMin)) * candleH;
    const xAt = (i) => xs[i];

    ctx.fillStyle = muted;
    ctx.font = '10px "JetBrains Mono", Consolas, monospace';
    ctx.textAlign = "left";
    ctx.fillText("свечи · ROC · VWAP · sync X", 8, candleTop + 12);
    ctx.fillText("3D объём", 8, volTop + 12);

    // Candles
    for (let i = 0; i < n; i++) {
      const x = xAt(i);
      if (x == null) continue;
      const o = Number(bars[i].open);
      const h = Number(bars[i].high);
      const l = Number(bars[i].low);
      const c = Number(bars[i].close);
      if (![o, h, l, c].every(Number.isFinite)) continue;
      const bull = c >= o;
      const col = bull ? up : down;
      const yH = yPrice(h);
      const yL = yPrice(l);
      const yO = yPrice(o);
      const yC = yPrice(c);
      ctx.strokeStyle = col;
      ctx.lineWidth = 1;
      ctx.beginPath();
      ctx.moveTo(x, yH);
      ctx.lineTo(x, yL);
      ctx.stroke();
      const top = Math.min(yO, yC);
      const bot = Math.max(yO, yC);
      ctx.fillStyle = col;
      ctx.fillRect(x - bodyW / 2, top, bodyW, Math.max(1, bot - top));
    }

    // ROC
    const closes = bars.map((b) => (b && b.close != null ? Number(b.close) : null));
    const roc = rocSeries(closes, (meta && meta.rocPeriod) || VT.rocPeriod);
    let rocMin = 0;
    let rocMax = 0;
    let hasRoc = false;
    for (let i = 0; i < roc.length; i++) {
      if (roc[i] == null) continue;
      hasRoc = true;
      rocMin = Math.min(rocMin, roc[i]);
      rocMax = Math.max(rocMax, roc[i]);
    }
    if (!hasRoc || !(rocMax > rocMin)) {
      rocMin = -1;
      rocMax = 1;
    }
    const yRoc = (v) => candleTop + (1 - (v - rocMin) / (rocMax - rocMin)) * candleH;
    ctx.beginPath();
    let rocStarted = false;
    let lastRocPt = null;
    for (let i = 0; i < n; i++) {
      if (roc[i] == null || xAt(i) == null) continue;
      const x = xAt(i);
      const y = yRoc(roc[i]);
      if (!rocStarted) {
        ctx.moveTo(x, y);
        rocStarted = true;
      } else ctx.lineTo(x, y);
      lastRocPt = { x: x, y: y, v: roc[i] };
    }
    if (rocStarted) {
      ctx.strokeStyle = hexAlpha(blue, 0.9);
      ctx.lineWidth = 1.8;
      ctx.stroke();
    }
    if (lastRocPt) {
      ctx.fillStyle = blue;
      ctx.font = '11px "JetBrains Mono", Consolas, monospace';
      ctx.textAlign = "left";
      ctx.fillText(
        "ROC " + (lastRocPt.v >= 0 ? "+" : "") + lastRocPt.v.toFixed(2) + "%",
        Math.min(lastRocPt.x + 4, cssW - 90),
        Math.max(candleTop + 14, lastRocPt.y - 4)
      );
    }

    // VWAP
    if (VT.showVwap) {
      const vw = vwapSeries(bars);
      ctx.beginPath();
      let started = false;
      let lastPt = null;
      for (let i = 0; i < n; i++) {
        if (vw[i] == null || xAt(i) == null) continue;
        const x = xAt(i);
        const y = yPrice(vw[i]);
        if (!started) {
          ctx.moveTo(x, y);
          started = true;
        } else ctx.lineTo(x, y);
        lastPt = { x: x, y: y, v: vw[i] };
      }
      if (started) {
        ctx.strokeStyle = hexAlpha(warn, 0.95);
        ctx.lineWidth = 2;
        ctx.stroke();
      }
      if (lastPt) {
        ctx.fillStyle = warn;
        ctx.font = '11px "JetBrains Mono", Consolas, monospace';
        ctx.textAlign = "left";
        ctx.fillText(
          "VWAP " + lastPt.v.toFixed(2),
          Math.min(lastPt.x + 4, cssW - 90),
          Math.max(candleTop + 28, lastPt.y - 4)
        );
      }
    }

    // 3D volume — same X columns as candles / main chart
    const tilt = clamp(Number(VT.tilt), -1.5, 1.5);
    const depth = Math.max(4, Math.min(14, slot * 0.35));
    for (let i = 0; i < n; i++) {
      const x = xAt(i);
      if (x == null) continue;
      const v = Number(bars[i].volume);
      if (!Number.isFinite(v) || v <= 0) continue;
      const o = Number(bars[i].open);
      const c = Number(bars[i].close);
      const bull = Number.isFinite(c) && Number.isFinite(o) ? c >= o : true;
      const col = bull ? up : down;
      const strength = v / vMax;
      const barH = Math.max(2, strength * (volH - 16));
      const x0 = x - bodyW / 2;
      const yBase = volTop + volH - 4;
      const yTop = yBase - barH;
      const tiltPx = tilt * 4 * (1.1 - 0.4 * strength);
      fillPlank(
        ctx,
        x0,
        yTop,
        x0 + bodyW,
        yTop + tiltPx,
        x0 + bodyW,
        yBase + tiltPx * 0.2,
        x0,
        yBase,
        hexAlpha(col, 0.55 + 0.3 * strength),
        hexAlpha(col, 0.85)
      );
      fillPlank(
        ctx,
        x0 + bodyW,
        yTop + tiltPx,
        x0 + bodyW + depth,
        yTop + tiltPx * 0.4,
        x0 + bodyW + depth,
        yBase + tiltPx * 0.1,
        x0 + bodyW,
        yBase + tiltPx * 0.2,
        hexAlpha(col, 0.7 + 0.2 * strength),
        hexAlpha(ink, 0.25)
      );
    }

    const volumes = bars.map((b) => {
      const v = Number(b && b.volume);
      return Number.isFinite(v) ? v : null;
    });
    const volAvg = sma(volumes, (meta && meta.volSmaPeriod) || VT.volSmaPeriod);
    ctx.beginPath();
    let smaStarted = false;
    for (let i = 0; i < n; i++) {
      if (volAvg[i] == null || xAt(i) == null) continue;
      const x = xAt(i);
      const y = volTop + volH - 4 - (volAvg[i] / vMax) * (volH - 16);
      if (!smaStarted) {
        ctx.moveTo(x, y);
        smaStarted = true;
      } else ctx.lineTo(x, y);
    }
    if (smaStarted) {
      ctx.strokeStyle = hexAlpha(ink, 0.9);
      ctx.lineWidth = 1.6;
      ctx.stroke();
    }

    const poc = profile && profile.pocPrice != null ? profile.pocPrice : null;
    ctx.fillStyle = ink;
    ctx.font = '11px "JetBrains Mono", Consolas, monospace';
    ctx.textAlign = "left";
    ctx.fillText(
      (poc != null ? "POC " + poc.toFixed(2) + " · " : "") + "подвал: свечи + 3D объём",
      8,
      12
    );

    // Synced crosshair (vertical + horizontal through candles + 3D volume)
    if (VT.crosshairTime != null) {
      let xLine =
        chart != null ? timeXOnHost(chart, VT.crosshairTime, cssW) : null;
      let crossBar = null;
      for (let i = 0; i < n; i++) {
        if (!bars[i] || !timesEqual(bars[i].time, VT.crosshairTime)) continue;
        crossBar = bars[i];
        if (xLine == null && xs[i] != null) xLine = xs[i];
        break;
      }
      if (xLine != null) {
        ctx.save();
        ctx.strokeStyle = hexAlpha(ink, 0.6);
        ctx.lineWidth = 1;
        ctx.setLineDash([4, 3]);
        ctx.beginPath();
        ctx.moveTo(xLine, 0);
        ctx.lineTo(xLine, cssH);
        ctx.stroke();
        if (crossBar) {
          const c = Number(crossBar.close);
          if (Number.isFinite(c)) {
            const y = yPrice(c);
            ctx.beginPath();
            ctx.moveTo(0, y);
            ctx.lineTo(cssW, y);
            ctx.stroke();
          }
        }
        ctx.setLineDash([]);
        ctx.restore();
      }
    }
  }

  function timesEqual(a, b) {
    if (a == null || b == null) return a === b;
    if (a === b) return true;
    return String(a) === String(b);
  }

  function setCrosshairTime(time) {
    const next = time == null ? null : time;
    if (timesEqual(VT.crosshairTime, next)) return;
    VT.crosshairTime = next;
    if (VT._basementArgs) {
      drawBasementCandles3D(
        VT._basementArgs.bars,
        VT._basementArgs.profile,
        VT._basementArgs.meta
      );
    }
  }

  function clearCrosshair() {
    setCrosshairTime(null);
  }

  function bindBasementCrosshair() {
    if (VT.crosshairBound) return;
    const host = document.getElementById("volTerrainHost");
    if (!host) return;
    VT.crosshairBound = true;

    function nearestBar(clientX) {
      const args = VT._basementArgs;
      const xs = VT._barXs;
      if (!args || !xs || !args.bars || !args.bars.length) return null;
      const rect = host.getBoundingClientRect();
      const x = clientX - rect.left;
      let best = -1;
      let bestDist = Infinity;
      for (let i = 0; i < xs.length; i++) {
        if (xs[i] == null) continue;
        const d = Math.abs(xs[i] - x);
        if (d < bestDist) {
          bestDist = d;
          best = i;
        }
      }
      if (best < 0 || bestDist > 48) return null;
      return args.bars[best];
    }

    function broadcast(bar) {
      if (typeof global.broadcastCrosshair === "function") {
        try {
          if (!bar) global.broadcastCrosshair(null);
          else {
            const price = Number(bar.close);
            global.broadcastCrosshair(
              bar.time,
              Number.isFinite(price) ? price : 0
            );
          }
        } catch (e) {}
        return;
      }
      const chart = global.priceChart;
      const series = global.priceSeries;
      if (!bar) {
        clearCrosshair();
        try {
          if (chart) chart.clearCrosshairPosition();
        } catch (e) {}
        return;
      }
      setCrosshairTime(bar.time);
      try {
        if (chart && series) {
          const price = Number(bar.close);
          chart.setCrosshairPosition(
            Number.isFinite(price) ? price : 0,
            bar.time,
            series
          );
        }
      } catch (e) {}
    }

    host.addEventListener("pointermove", function (ev) {
      broadcast(nearestBar(ev.clientX));
    });
    host.addEventListener("pointerleave", function () {
      broadcast(null);
    });
  }

  function bindRangeSync() {
    if (VT.rangeBound) return;
    const chart = global.priceChart;
    if (!chart || !chart.timeScale) return;
    try {
      chart.timeScale().subscribeVisibleLogicalRangeChange(function () {
        if (!VT.lastBars || !VT.lastBars.length) return;
        if (VT.raf) cancelAnimationFrame(VT.raf);
        VT.raf = requestAnimationFrame(function () {
          render(VT.lastBars, { fromRange: true });
        });
      });
      VT.rangeBound = true;
    } catch (e) {}
    bindBasementZoom();
  }

  /** Wheel on basement canvas zooms the main price time scale (keeps panes synced). */
  function bindBasementZoom() {
    if (VT.zoomBound) return;
    const host = document.getElementById("volTerrainHost");
    if (!host) return;
    VT.zoomBound = true;
    host.addEventListener(
      "wheel",
      function (ev) {
        const chart = global.priceChart;
        if (!chart || !chart.timeScale) return;
        // Only while loupe/magnifier mode is on (same as LWC panes).
        const magnifierOn =
          document.getElementById("chartWorkspace") &&
          document.getElementById("chartWorkspace").classList.contains("mode-magnifier");
        if (!magnifierOn) return;
        ev.preventDefault();
        try {
          const range = chart.timeScale().getVisibleLogicalRange();
          if (!range || !Number.isFinite(range.from) || !Number.isFinite(range.to)) return;
          const span = range.to - range.from;
          if (!(span > 2)) return;
          const factor = ev.deltaY < 0 ? 0.85 : 1.18;
          const mid = (range.from + range.to) / 2;
          const next = Math.max(8, span * factor);
          chart.timeScale().setVisibleLogicalRange({
            from: mid - next / 2,
            to: mid + next / 2,
          });
        } catch (e) {}
      },
      { passive: false }
    );
  }

  function render(bars, opts) {
    const options = opts || {};
    VT.buckets = clamp(Math.floor(options.buckets || VT.buckets), 8, 80);
    VT.lookback = clamp(Math.floor(options.lookback || VT.lookback), 10, 800);
    VT.rocPeriod = clamp(Math.floor(options.rocPeriod || VT.rocPeriod), 1, 250);
    VT.volSmaPeriod = clamp(Math.floor(options.volSmaPeriod || VT.volSmaPeriod), 1, 250);
    if (options.tilt != null && Number.isFinite(Number(options.tilt))) VT.tilt = clamp(Number(options.tilt), -1.5, 1.5);
    if (options.widthScale != null && Number.isFinite(Number(options.widthScale))) {
      VT.widthScale = clamp(Number(options.widthScale), 0.25, 1);
    }
    if (options.vaPct != null && Number.isFinite(Number(options.vaPct))) {
      VT.vaPct = clamp(Number(options.vaPct), 0.5, 0.95);
    }
    if (typeof options.splitBullBear === "boolean") VT.splitBullBear = options.splitBullBear;
    if (typeof options.showVwap === "boolean") VT.showVwap = options.showVwap;
    if (typeof options.showProfileOnPrice === "boolean") VT.showProfileOnPrice = options.showProfileOnPrice;
    if (typeof options.useVisible === "boolean") VT.useVisible = options.useVisible;

    VT.lastBars = bars || [];
    bindRangeSync();

    const slice = sliceBars(VT.lastBars, {
      lookback: VT.lookback,
      useVisible: VT.useVisible,
    });
    const profile = buildProfile(slice, {
      buckets: VT.buckets,
      vaPct: VT.vaPct,
      spread: true,
    });
    VT.lastProfile = profile;
    drawOverlayProfile(profile);
    const vwaps = VT.showVwap ? vwapSeries(slice) : [];
    let lastVwap = profile.lastVwap != null ? profile.lastVwap : null;
    if (lastVwap == null && vwaps.length) {
      for (let i = vwaps.length - 1; i >= 0; i--) {
        if (vwaps[i] != null) {
          lastVwap = vwaps[i];
          break;
        }
      }
    }

    const host = document.getElementById("volTerrainHost");
    if (host) {
      ensureBasementCanvas(host);
      drawBasementCandles3D(slice, profile, {
        rocPeriod: VT.rocPeriod,
        volSmaPeriod: VT.volSmaPeriod,
      });
    }

    const closes = slice.map((b) => (b && b.close != null ? Number(b.close) : null));
    const roc = rocSeries(closes, VT.rocPeriod);
    let lastRoc = null;
    for (let i = roc.length - 1; i >= 0; i--) {
      if (roc[i] != null) {
        lastRoc = roc[i];
        break;
      }
    }
    const volumes = slice.map((b) => {
      const v = b && b.volume != null ? Number(b.volume) : null;
      return Number.isFinite(v) ? v : null;
    });
    const volAvg = sma(volumes, VT.volSmaPeriod);
    const lastVol = volumes.length ? volumes[volumes.length - 1] : null;
    const lastAvg = volAvg.length ? volAvg[volAvg.length - 1] : null;

    VT.lastMeta = {
      lastRoc,
      lastVol,
      lastAvg,
      lastVwap,
      showVwap: VT.showVwap,
      pocPrice: profile.pocPrice,
      pocVol: profile.rows[profile.pocIdx] ? profile.rows[profile.pocIdx].total : 0,
      vahPrice: profile.vahPrice,
      valPrice: profile.valPrice,
      totalVol: profile.totalVol,
      cols: slice.length,
      rows: profile.bucketCount,
      maxCell: profile.maxVol,
      tilt: VT.tilt,
      widthScale: VT.widthScale,
      vaPct: VT.vaPct,
    };
    return VT.lastMeta;
  }

  function resizePane() {
    if (!VT.lastBars) return;
    render(VT.lastBars, {});
  }

  function clear() {
    VT.crosshairTime = null;
    VT._basementArgs = null;
    VT._barXs = null;
    clearOverlay();
    const host = document.getElementById("volTerrainHost");
    if (host && VT.ctx && VT.canvas) {
      VT.ctx.clearRect(0, 0, VT.canvas.clientWidth || 0, VT.canvas.clientHeight || 0);
    }
  }

  global.VolTerrain = {
    version: VT.version,
    buildProfile: buildProfile,
    buildVolumeGrid: buildVolumeGrid,
    rocSeries: rocSeries,
    vwapSeries: vwapSeries,
    sma: sma,
    render: render,
    resizePane: resizePane,
    clear: clear,
    setCrosshairTime: setCrosshairTime,
    clearCrosshair: clearCrosshair,
    getMeta: function () {
      return VT.lastMeta;
    },
    getProfile: function () {
      return VT.lastProfile;
    },
  };
})(typeof window !== "undefined" ? window : globalThis);
