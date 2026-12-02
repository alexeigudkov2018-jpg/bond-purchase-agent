/**
 * Larry Williams indicators tab for Market Terminal · Millimeter Gann.
 * Standalone: works with page-global DATA.candles + LightweightCharts.
 * Also exposes window.LarryWilliams for tests and injectors.
 */
(function (global) {
  "use strict";

  const LW = {
    version: "1.0.0",
    charts: null,
    series: null,
    syncing: false,
    ready: false,
    currentTicker: "",
    dynamicMode: "willtrend",
  };

  const DYNAMIC_MODES = {
    willtrend: { label: "WillTrend", kind: "line" },
    willval: { label: "WillVal", kind: "line" },
    vixfix: { label: "VIXFIX", kind: "line" },
    pinch: { label: "Pinch / Paunch", kind: "hist" },
    cycle: { label: "Cycle Forecast", kind: "line" },
    mfi: { label: "Money Flow Index", kind: "line" },
  };

  function num(v) {
    const n = Number(v);
    return Number.isFinite(n) ? n : null;
  }

  function safeDiv(a, b) {
    if (a == null || b == null || !Number.isFinite(a) || !Number.isFinite(b) || b === 0) return null;
    const out = a / b;
    return Number.isFinite(out) ? out : null;
  }

  function avg(arr) {
    const xs = arr.filter((v) => v != null && Number.isFinite(v));
    if (!xs.length) return null;
    return xs.reduce((s, v) => s + v, 0) / xs.length;
  }

  function dayOfYear(iso) {
    if (!iso || typeof iso !== "string") return 0;
    const m = iso.match(/^(\d{4})-(\d{2})-(\d{2})/);
    if (!m) return 0;
    const dt = new Date(Date.UTC(+m[1], +m[2] - 1, +m[3]));
    const start = new Date(Date.UTC(+m[1], 0, 0));
    return Math.floor((dt - start) / 86400000);
  }

  function sma(values, period) {
    const p = Math.max(1, period | 0);
    const out = new Array(values.length).fill(null);
    let sum = 0;
    let count = 0;
    const window = [];
    for (let i = 0; i < values.length; i++) {
      const v = values[i];
      if (v == null || !Number.isFinite(v)) {
        window.push(null);
        if (window.length > p) {
          const old = window.shift();
          if (old != null) {
            sum -= old;
            count -= 1;
          }
        }
        out[i] = null;
        continue;
      }
      window.push(v);
      sum += v;
      count += 1;
      if (window.length > p) {
        const old = window.shift();
        if (old != null) {
          sum -= old;
          count -= 1;
        }
      }
      out[i] = count >= p ? sum / p : null;
    }
    return out;
  }

  function ema(values, period) {
    const p = Math.max(1, period | 0);
    const k = 2 / (p + 1);
    const out = new Array(values.length).fill(null);
    let prev = null;
    let seen = 0;
    for (let i = 0; i < values.length; i++) {
      const v = values[i];
      if (v == null || !Number.isFinite(v)) {
        out[i] = null;
        continue;
      }
      seen += 1;
      if (prev == null) {
        prev = v;
        out[i] = seen >= p ? v : null;
        continue;
      }
      prev = v * k + prev * (1 - k);
      out[i] = seen >= p ? prev : null;
    }
    return out;
  }

  function stdev(values, period) {
    const p = Math.max(2, period | 0);
    const out = new Array(values.length).fill(null);
    for (let i = p - 1; i < values.length; i++) {
      const slice = [];
      for (let j = i - p + 1; j <= i; j++) {
        if (values[j] != null && Number.isFinite(values[j])) slice.push(values[j]);
      }
      if (slice.length < p) continue;
      const m = avg(slice);
      if (m == null) continue;
      const varSum = slice.reduce((s, v) => s + (v - m) * (v - m), 0) / slice.length;
      out[i] = Math.sqrt(varSum);
    }
    return out;
  }

  function atr(bars, period) {
    const p = Math.max(1, period | 0);
    const tr = bars.map((bar, i) => {
      const high = num(bar.high);
      const low = num(bar.low);
      const close = num(bar.close);
      const prev = i > 0 ? num(bars[i - 1].close) : null;
      if (high == null || low == null || close == null) return null;
      const a = high - low;
      const b = prev == null ? a : Math.abs(high - prev);
      const c = prev == null ? a : Math.abs(low - prev);
      return Math.max(a, b, c);
    });
    return sma(tr, p);
  }

  function highest(values, period) {
    const p = Math.max(1, period | 0);
    const out = new Array(values.length).fill(null);
    for (let i = 0; i < values.length; i++) {
      let hi = -Infinity;
      let ok = 0;
      for (let j = Math.max(0, i - p + 1); j <= i; j++) {
        const v = values[j];
        if (v == null || !Number.isFinite(v)) continue;
        hi = Math.max(hi, v);
        ok += 1;
      }
      out[i] = ok >= Math.min(p, i + 1) && hi !== -Infinity ? hi : null;
    }
    return out;
  }

  function lowest(values, period) {
    const p = Math.max(1, period | 0);
    const out = new Array(values.length).fill(null);
    for (let i = 0; i < values.length; i++) {
      let lo = Infinity;
      let ok = 0;
      for (let j = Math.max(0, i - p + 1); j <= i; j++) {
        const v = values[j];
        if (v == null || !Number.isFinite(v)) continue;
        lo = Math.min(lo, v);
        ok += 1;
      }
      out[i] = ok >= Math.min(p, i + 1) && lo !== Infinity ? lo : null;
    }
    return out;
  }

  function lineSeries(bars, values) {
    const out = [];
    for (let i = 0; i < bars.length; i++) {
      const v = values[i];
      if (v == null || !Number.isFinite(v)) continue;
      out.push({ time: bars[i].time, value: v });
    }
    return out;
  }

  function histSeries(bars, values) {
    return bars.map((bar, i) => {
      const v = values[i];
      if (v == null || !Number.isFinite(v)) return { time: bar.time, value: 0, color: "transparent" };
      return {
        time: bar.time,
        value: v,
        color: v >= 0 ? "rgba(29,62,110,0.55)" : "rgba(166,38,38,0.55)",
      };
    }).filter((row) => row.color !== "transparent" || row.value === 0);
  }

  /** True Seasonal after DETREND(period): percent distance from SMA trend, averaged by day-of-year. */
  function trueSeasonal(bars, detrendPeriod) {
    const period = Math.max(1, detrendPeriod | 0);
    const closes = bars.map((b) => num(b.close));
    const trend = sma(closes, period);
    const detrended = closes.map((c, i) => {
      if (c == null || trend[i] == null || trend[i] === 0) return null;
      return safeDiv(c - trend[i], Math.abs(trend[i])) * 100;
    });
    const buckets = Array.from({ length: 367 }, () => []);
    bars.forEach((bar, i) => {
      if (detrended[i] == null) return;
      buckets[dayOfYear(bar.time)].push(detrended[i]);
    });
    const seasonal = buckets.map((arr) => avg(arr));
    // Blend DOY seasonal with current detrended reading for a live oscillator.
    return detrended.map((d, i) => {
      const s = seasonal[dayOfYear(bars[i].time)];
      if (s == null && d == null) return null;
      if (s == null) return d;
      if (d == null) return s;
      return 0.65 * s + 0.35 * d;
    });
  }

  /** Classic Money Flow Index. */
  function moneyFlowIndex(bars, period) {
    const p = Math.max(2, period | 0);
    const tp = bars.map((b) => {
      const h = num(b.high);
      const l = num(b.low);
      const c = num(b.close);
      if (h == null || l == null || c == null) return null;
      return (h + l + c) / 3;
    });
    const rawMf = tp.map((t, i) => {
      const vol = num(bars[i].volume);
      if (t == null || vol == null || vol < 0) return null;
      return t * vol;
    });
    const out = new Array(bars.length).fill(null);
    for (let i = p; i < bars.length; i++) {
      let pos = 0;
      let neg = 0;
      for (let j = i - p + 1; j <= i; j++) {
        const cur = tp[j];
        const prev = tp[j - 1];
        const mf = rawMf[j];
        if (cur == null || prev == null || mf == null) continue;
        if (cur > prev) pos += mf;
        else if (cur < prev) neg += mf;
      }
      if (pos + neg === 0) {
        out[i] = 50;
        continue;
      }
      if (neg === 0) {
        out[i] = 100;
        continue;
      }
      const ratio = safeDiv(pos, neg);
      if (ratio == null) continue;
      out[i] = 100 - 100 / (1 + ratio);
    }
    return out;
  }

  /** WillTrend: short LW momentum of close vs dual SMA ribbon. */
  function willTrend(bars) {
    const closes = bars.map((b) => num(b.close));
    const s5 = sma(closes, 5);
    const s20 = sma(closes, 20);
    return s5.map((a, i) => {
      if (a == null || s20[i] == null || s20[i] === 0) return null;
      return safeDiv(a - s20[i], Math.abs(s20[i])) * 100;
    });
  }

  /** WillVal: 0–100 value position in 20-day range (Williams-style valuation). */
  function willVal(bars, period) {
    const p = Math.max(2, period | 0);
    const closes = bars.map((b) => num(b.close));
    const hi = highest(closes, p);
    const lo = lowest(closes, p);
    return closes.map((c, i) => {
      if (c == null || hi[i] == null || lo[i] == null) return null;
      const span = hi[i] - lo[i];
      if (span === 0) return 50;
      return safeDiv(c - lo[i], span) * 100;
    });
  }

  /** Larry Williams VIX Fix. */
  function vixFix(bars, period) {
    const p = Math.max(2, period | 0);
    const closes = bars.map((b) => num(b.close));
    const hh = highest(closes, p);
    return closes.map((c, i) => {
      if (c == null || hh[i] == null || hh[i] === 0) return null;
      return safeDiv(hh[i] - c, hh[i]) * 100;
    });
  }

  /** Pinch (BB inside KC) / Paunch momentum histogram. */
  function pinchPaunch(bars) {
    const closes = bars.map((b) => num(b.close));
    const mid = sma(closes, 20);
    const sd = stdev(closes, 20);
    const midE = ema(closes, 20);
    const atrVals = atr(bars, 20);
    const mom = new Array(bars.length).fill(null);
    for (let i = 0; i < bars.length; i++) {
      const bbU = mid[i] != null && sd[i] != null ? mid[i] + 2 * sd[i] : null;
      const bbL = mid[i] != null && sd[i] != null ? mid[i] - 2 * sd[i] : null;
      const kcU = midE[i] != null && atrVals[i] != null ? midE[i] + 1.5 * atrVals[i] : null;
      const kcL = midE[i] != null && atrVals[i] != null ? midE[i] - 1.5 * atrVals[i] : null;
      if (bbU == null || bbL == null || kcU == null || kcL == null || closes[i] == null || mid[i] == null) {
        mom[i] = null;
        continue;
      }
      const pinch = bbU <= kcU && bbL >= kcL;
      // Linear-regression-ish momentum proxy: close vs midline, signed; muted in pinch.
      const raw = closes[i] - mid[i];
      mom[i] = pinch ? raw * 0.25 : raw;
    }
    return mom;
  }

  /** Cycle forecast via dominant autocorrelation lag + sine projection. */
  function cycleForecast(bars) {
    const closes = bars.map((b) => num(b.close));
    const trend = sma(closes, 20);
    const det = closes.map((c, i) => (c == null || trend[i] == null ? null : c - trend[i]));
    const clean = det.map((v) => (v == null ? 0 : v));
    let bestLag = 20;
    let bestCorr = -Infinity;
    const maxLag = Math.min(90, Math.floor(clean.length / 3));
    for (let lag = 10; lag <= maxLag; lag++) {
      let n = 0;
      let sx = 0;
      let sy = 0;
      let sxx = 0;
      let syy = 0;
      let sxy = 0;
      for (let i = lag; i < clean.length; i++) {
        const x = clean[i - lag];
        const y = clean[i];
        n += 1;
        sx += x;
        sy += y;
        sxx += x * x;
        syy += y * y;
        sxy += x * y;
      }
      if (n < 20) continue;
      const nume = n * sxy - sx * sy;
      const den = Math.sqrt((n * sxx - sx * sx) * (n * syy - sy * sy));
      if (!den) continue;
      const corr = nume / den;
      if (corr > bestCorr) {
        bestCorr = corr;
        bestLag = lag;
      }
    }
    const amp = (() => {
      const xs = det.filter((v) => v != null);
      if (!xs.length) return 0;
      const m = avg(xs) || 0;
      const v = avg(xs.map((x) => (x - m) * (x - m))) || 0;
      return Math.sqrt(v);
    })();
    const phaseRef = clean.length ? clean[clean.length - 1] : 0;
    const out = new Array(bars.length).fill(null);
    for (let i = 0; i < bars.length; i++) {
      const angle = (2 * Math.PI * (i % bestLag)) / bestLag;
      const wave = amp * Math.sin(angle);
      // Mix observed detrend with projected cycle; keep last third more projected.
      const w = i / Math.max(1, bars.length - 1);
      const obs = det[i];
      if (obs == null) out[i] = wave;
      else out[i] = (1 - w * 0.55) * obs + w * 0.55 * wave + 0.05 * phaseRef;
    }
    out.__cycleLen = bestLag;
    out.__cycleCorr = bestCorr;
    return out;
  }

  function buildMockBars(days) {
    const n = Math.max(30, days | 0);
    const out = [];
    let price = 100;
    const start = new Date(Date.UTC(2025, 0, 2));
    for (let i = 0; i < n; i++) {
      const dt = new Date(start.getTime() + i * 86400000);
      // skip weekends lightly
      const wd = dt.getUTCDay();
      if (wd === 0 || wd === 6) continue;
      const seasonal = Math.sin((2 * Math.PI * i) / 21) * 1.2;
      const drift = 0.03;
      const shock = Math.sin(i * 0.37) * 0.8 + Math.cos(i * 0.11) * 0.4;
      const open = price;
      const close = Math.max(1, open + drift + seasonal + shock);
      const high = Math.max(open, close) + Math.abs(shock) * 0.35 + 0.2;
      const low = Math.min(open, close) - Math.abs(seasonal) * 0.25 - 0.15;
      const volume = Math.max(1000, 8000 + Math.sin(i / 5) * 2500 + (close > open ? 1200 : -800));
      const y = dt.getUTCFullYear();
      const m = String(dt.getUTCMonth() + 1).padStart(2, "0");
      const d = String(dt.getUTCDate()).padStart(2, "0");
      out.push({
        time: `${y}-${m}-${d}`,
        open: +open.toFixed(4),
        high: +high.toFixed(4),
        low: +low.toFixed(4),
        close: +close.toFixed(4),
        volume: Math.round(volume),
      });
      price = close;
    }
    // ensure exactly ~days trading bars
    while (out.length > n) out.pop();
    while (out.length < n) {
      const last = out[out.length - 1];
      const nextClose = last.close * (1 + (out.length % 7 === 0 ? -0.004 : 0.003));
      const t = last.time.split("-").map(Number);
      const dt = new Date(Date.UTC(t[0], t[1] - 1, t[2] + 1));
      while (dt.getUTCDay() === 0 || dt.getUTCDay() === 6) dt.setUTCDate(dt.getUTCDate() + 1);
      out.push({
        time: `${dt.getUTCFullYear()}-${String(dt.getUTCMonth() + 1).padStart(2, "0")}-${String(dt.getUTCDate()).padStart(2, "0")}`,
        open: last.close,
        high: Math.max(last.close, nextClose) * 1.004,
        low: Math.min(last.close, nextClose) * 0.996,
        close: +nextClose.toFixed(4),
        volume: 9000,
      });
    }
    return out;
  }

  function computeAll(bars) {
    const safe = (bars || []).filter(
      (b) => b && b.time && num(b.open) != null && num(b.high) != null && num(b.low) != null && num(b.close) != null
    );
    const seasonal1 = trueSeasonal(safe, 1);
    const seasonal10 = trueSeasonal(safe, 10);
    const mfi = moneyFlowIndex(safe, 14);
    const trend = willTrend(safe);
    const val = willVal(safe, 20);
    const vix = vixFix(safe, 22);
    const pinch = pinchPaunch(safe);
    const cycle = cycleForecast(safe);
    return {
      bars: safe,
      seasonal1,
      seasonal10,
      mfi,
      willtrend: trend,
      willval: val,
      vixfix: vix,
      pinch,
      cycle,
    };
  }

  function lastFinite(arr) {
    if (!arr || !arr.length) return null;
    for (let i = arr.length - 1; i >= 0; i--) {
      if (arr[i] != null && Number.isFinite(arr[i])) return arr[i];
    }
    return null;
  }

  function verdictFrom(pack) {
    const s = lastFinite(pack.seasonal10);
    const money = lastFinite(pack.mfi);
    const val = lastFinite(pack.willval);
    const parts = [];
    let seasonTxt = "нет данных";
    let seasonScore = 0;
    if (s != null) {
      if (s > 1.2) {
        seasonTxt = "сезонность выше тренда";
        seasonScore = 1;
      } else if (s < -1.2) {
        seasonTxt = "сезонность ниже тренда";
        seasonScore = -1;
      } else {
        seasonTxt = "сезонность около нуля";
        seasonScore = 0;
      }
    }
    let moneyTxt = "нет данных";
    let moneyScore = 0;
    if (money != null) {
      if (money >= 70) {
        moneyTxt = "MFI перекуплен";
        moneyScore = -1;
      } else if (money <= 30) {
        moneyTxt = "MFI перепродан";
        moneyScore = 1;
      } else {
        moneyTxt = "MFI нейтрален";
        moneyScore = 0;
      }
    }
    let valTxt = "нет данных";
    let valScore = 0;
    if (val != null) {
      if (val >= 75) {
        valTxt = "WillVal дорого в диапазоне";
        valScore = -1;
      } else if (val <= 25) {
        valTxt = "WillVal дёшево в диапазоне";
        valScore = 1;
      } else {
        valTxt = "WillVal середина диапазона";
        valScore = 0;
      }
    }
    const score = seasonScore + moneyScore + valScore;
    let verdict = "Нейтрально / ждать подтверждения";
    if (score >= 2) verdict = "Бычий перевес (сезонность + деньги/цена)";
    else if (score <= -2) verdict = "Медвежий перевес (дорого / слабая сезонность)";
    else if (score === 1) verdict = "Слабый бычий наклон";
    else if (score === -1) verdict = "Слабый медвежий наклон";
    parts.push(`Сезонность: ${seasonTxt}${s == null ? "" : ` (${s.toFixed(2)})`}`);
    parts.push(`Деньги: ${moneyTxt}${money == null ? "" : ` (${money.toFixed(1)})`}`);
    parts.push(`WillVal: ${valTxt}${val == null ? "" : ` (${val.toFixed(1)})`}`);
    parts.push(`Вердикт: ${verdict}`);
    return { text: parts.join(" · "), score, seasonScore, moneyScore, valScore };
  }

  function themeChart(height) {
    const root = document.documentElement;
    const cs = getComputedStyle(root);
    const pick = (name, fb) => (cs.getPropertyValue(name).trim() || fb);
    return {
      height,
      layout: {
        background: { color: pick("--chart-bg", pick("--bg-color", "#FCF8E3")) },
        textColor: pick("--chart-text", pick("--text-color", "#1C1915")),
        fontSize: 11,
        fontFamily: "JetBrains Mono, Consolas, monospace",
      },
      grid: {
        vertLines: { color: pick("--chart-grid", "rgba(160,125,58,0.35)") },
        horzLines: { color: pick("--chart-grid", "rgba(160,125,58,0.35)") },
      },
      rightPriceScale: { borderColor: pick("--rule", "#B89856"), minimumWidth: 70 },
      timeScale: { borderColor: pick("--rule", "#B89856") },
      crosshair: { mode: 0 },
    };
  }

  function candleOpts() {
    const root = document.documentElement;
    const cs = getComputedStyle(root);
    const up = cs.getPropertyValue("--up").trim() || "#1B6B3A";
    const down = cs.getPropertyValue("--down").trim() || "#A62626";
    return {
      upColor: up,
      downColor: down,
      borderUpColor: up,
      borderDownColor: down,
      wickUpColor: up,
      wickDownColor: down,
    };
  }

  function ensureCharts() {
    if (LW.charts || typeof LightweightCharts === "undefined") return !!LW.charts;
    const ids = ["lwPrice", "lwSeason1", "lwSeason10", "lwMfi", "lwDynamic"];
    if (ids.some((id) => !document.getElementById(id))) return false;
    const heights = [280, 140, 140, 140, 160];
    const charts = {};
    const series = {};
    ids.forEach((id, idx) => {
      const el = document.getElementById(id);
      const chart = LightweightCharts.createChart(el, themeChart(heights[idx]));
      charts[id] = chart;
      if (id === "lwPrice") {
        series.price = chart.addCandlestickSeries(candleOpts());
      } else if (id === "lwDynamic") {
        series.dynamicLine = chart.addLineSeries({
          color: getComputedStyle(document.documentElement).getPropertyValue("--accent").trim() ||
            getComputedStyle(document.documentElement).getPropertyValue("--blue").trim() || "#1D3E6E",
          lineWidth: 2,
          priceLineVisible: false,
          lastValueVisible: true,
        });
        series.dynamicHist = chart.addHistogramSeries({
          priceLineVisible: false,
          lastValueVisible: false,
        });
      } else {
        const color =
          id === "lwMfi"
            ? (getComputedStyle(document.documentElement).getPropertyValue("--warn").trim() || "#8A5A12")
            : (getComputedStyle(document.documentElement).getPropertyValue("--blue").trim() || "#1D3E6E");
        series[id] = chart.addLineSeries({
          color,
          lineWidth: 2,
          priceLineVisible: false,
          lastValueVisible: true,
        });
        if (id === "lwMfi") {
          series.mfiHi = chart.addLineSeries({
            color: "rgba(166,38,38,0.55)",
            lineWidth: 1,
            lineStyle: 2,
            priceLineVisible: false,
            lastValueVisible: false,
          });
          series.mfiLo = chart.addLineSeries({
            color: "rgba(27,107,58,0.55)",
            lineWidth: 1,
            lineStyle: 2,
            priceLineVisible: false,
            lastValueVisible: false,
          });
        }
      }
    });

    const all = ids.map((id) => charts[id]);
    all.forEach((chart) => {
      chart.timeScale().subscribeVisibleLogicalRangeChange((range) => {
        if (LW.syncing || !range) return;
        LW.syncing = true;
        all.forEach((other) => {
          if (other === chart) return;
          try {
            other.timeScale().setVisibleLogicalRange(range);
          } catch (e) {}
        });
        LW.syncing = false;
      });
    });

    LW.charts = charts;
    LW.series = series;
    LW.ready = true;
    return true;
  }

  function resize() {
    if (!LW.charts) return;
    Object.entries(LW.charts).forEach(([id, chart]) => {
      const el = document.getElementById(id);
      if (!el) return;
      try {
        chart.applyOptions({ width: el.clientWidth || 320 });
      } catch (e) {}
    });
  }

  function applyTheme() {
    if (!LW.charts) return;
    const heights = { lwPrice: 280, lwSeason1: 140, lwSeason10: 140, lwMfi: 140, lwDynamic: 160 };
    Object.entries(LW.charts).forEach(([id, chart]) => {
      try {
        chart.applyOptions(themeChart(heights[id] || 140));
      } catch (e) {}
    });
    if (LW.series && LW.series.price) {
      try {
        LW.series.price.applyOptions(candleOpts());
      } catch (e) {}
    }
  }

  function setDynamicMode(mode) {
    if (!DYNAMIC_MODES[mode]) mode = "willtrend";
    LW.dynamicMode = mode;
    const label = document.getElementById("lwDynamicLabel");
    if (label) label.textContent = DYNAMIC_MODES[mode].label;
    if (LW.currentTicker) renderTicker(LW.currentTicker);
  }

  function pageData() {
    // Main dashboard declares `const DATA = …` (lexical global), not window.DATA.
    try {
      if (typeof DATA !== "undefined" && DATA) return DATA;
    } catch (e) {}
    return global.DATA || {};
  }

  function candleUniverse() {
    const candles = pageData().candles || {};
    const tickers = Array.isArray(candles.tickers) ? candles.tickers.slice() : [];
    const barsMap = candles.bars || {};
    Object.keys(barsMap).forEach((t) => {
      if (tickers.indexOf(t) < 0) tickers.push(t);
    });
    return tickers.length ? tickers : ["SBER", "GAZP", "LKOH", "IMOEX"];
  }

  function fillTickers(tickers) {
    const host = document.getElementById("lwTickers");
    if (!host) return;
    const list = tickers && tickers.length ? tickers : candleUniverse();
    host.className = "lw-tickers";
    host.innerHTML = list
      .map(
        (t) =>
          `<button type="button" data-lw-ticker="${t}" class="${t === LW.currentTicker ? "active" : ""}">${t}</button>`
      )
      .join("");
  }

  function getBars(ticker) {
    const candles = pageData().candles || {};
    const bars = (candles.bars && candles.bars[ticker]) || [];
    if (bars.length) return bars;
    // Fallback mock only when this ticker has no OHLC in DATA.
    return buildMockBars(250);
  }

  function renderTicker(ticker) {
    if (!ensureCharts()) return;
    LW.currentTicker = ticker || LW.currentTicker || "SBER";
    fillTickers(candleUniverse());
    const rawBars = getBars(LW.currentTicker);
    const usingMock = !(pageData().candles && pageData().candles.bars && pageData().candles.bars[LW.currentTicker] && pageData().candles.bars[LW.currentTicker].length);
    const pack = computeAll(rawBars);
    const bars = pack.bars;
    if (!bars.length) return;

    const priceMeta = document.getElementById("lwPriceMeta");
    if (priceMeta) {
      const last = bars[bars.length - 1];
      priceMeta.textContent = usingMock
        ? `панель 1 · DEMO ${bars.length} бар`
        : `панель 1 · ${LW.currentTicker} · ${bars.length} свечей · закр. ${Number(last.close).toFixed(2)}`;
    }

    LW.series.price.setData(
      bars.map((b) => ({
        time: b.time,
        open: b.open,
        high: b.high,
        low: b.low,
        close: b.close,
      }))
    );
    LW.series.lwSeason1.setData(lineSeries(bars, pack.seasonal1));
    LW.series.lwSeason10.setData(lineSeries(bars, pack.seasonal10));
    LW.series.lwMfi.setData(lineSeries(bars, pack.mfi));
    LW.series.mfiHi.setData(lineSeries(bars, bars.map(() => 80)));
    LW.series.mfiLo.setData(lineSeries(bars, bars.map(() => 20)));

    const mode = LW.dynamicMode;
    const meta = DYNAMIC_MODES[mode] || DYNAMIC_MODES.willtrend;
    const values =
      mode === "willtrend"
        ? pack.willtrend
        : mode === "willval"
          ? pack.willval
          : mode === "vixfix"
            ? pack.vixfix
            : mode === "pinch"
              ? pack.pinch
              : mode === "cycle"
                ? pack.cycle
                : pack.mfi;

    if (meta.kind === "hist") {
      LW.series.dynamicLine.setData([]);
      LW.series.dynamicHist.setData(histSeries(bars, values));
    } else {
      LW.series.dynamicHist.setData([]);
      LW.series.dynamicLine.setData(lineSeries(bars, values));
    }

    const verdict = verdictFrom(pack);
    const box = document.getElementById("lwVerdict");
    if (box) {
      box.innerHTML = `<div class="lw-verdict-k">Вердикт системы · ${LW.currentTicker}</div><div class="lw-verdict-v">${verdict.text}</div>`;
      box.dataset.score = String(verdict.score);
    }

    const note = document.getElementById("lwCycleNote");
    if (note) {
      const len = pack.cycle && pack.cycle.__cycleLen ? pack.cycle.__cycleLen : "—";
      note.textContent =
        mode === "cycle"
          ? `Cycle Forecast · доминирующий лаг ≈ ${len} сессий`
          : `5-я панель: ${meta.label}`;
    }

    Object.values(LW.charts).forEach((chart) => {
      try {
        chart.timeScale().fitContent();
      } catch (e) {}
    });
    resize();
  }

  function bindUi() {
    const tabs = document.getElementById("tabs");
    if (tabs && !tabs.dataset.lwBound) {
      tabs.dataset.lwBound = "1";
      tabs.addEventListener("click", (event) => {
        const btn = event.target.closest("button[data-tab]");
        if (!btn) return;
        if (btn.getAttribute("data-tab") === "larry") {
          requestAnimationFrame(() => {
            ensureCharts();
            applyTheme();
            const list = candleUniverse();
            renderTicker(LW.currentTicker || list[0] || "SBER");
          });
        }
      });
    }
    const tickers = document.getElementById("lwTickers");
    if (tickers && !tickers.dataset.lwBound) {
      tickers.dataset.lwBound = "1";
      tickers.addEventListener("click", (event) => {
        const btn = event.target.closest("button[data-lw-ticker]");
        if (!btn) return;
        renderTicker(btn.getAttribute("data-lw-ticker"));
      });
    }
    const sel = document.getElementById("lwDynamicSelect");
    if (sel && !sel.dataset.lwBound) {
      sel.dataset.lwBound = "1";
      sel.addEventListener("change", () => setDynamicMode(sel.value));
    }
    const themeBtn = document.getElementById("themeToggle");
    if (themeBtn && !themeBtn.dataset.lwBound) {
      themeBtn.dataset.lwBound = "1";
      themeBtn.addEventListener("click", () => {
        setTimeout(() => {
          applyTheme();
          if (LW.currentTicker) renderTicker(LW.currentTicker);
        }, 0);
      });
    }
    if (!global.__lwResizeBound && typeof global.addEventListener === "function") {
      global.__lwResizeBound = true;
      global.addEventListener("resize", resize);
    }
  }

  function runTests() {
    const results = [];
    const assert = (name, cond, detail) => {
      results.push({ name, ok: !!cond, detail: detail || "" });
    };
    const mock = buildMockBars(250);
    assert("mock_len_250", mock.length === 250, `len=${mock.length}`);
    assert(
      "mock_ohlc_sane",
      mock.every((b) => b.high >= Math.max(b.open, b.close) && b.low <= Math.min(b.open, b.close)),
      "high/low bounds"
    );
    const pack = computeAll(mock);
    assert("season1_finite", pack.seasonal1.some((v) => v != null && Number.isFinite(v)));
    assert("season10_finite", pack.seasonal10.some((v) => v != null && Number.isFinite(v)));
    assert(
      "mfi_bounds",
      pack.mfi.filter((v) => v != null).every((v) => v >= 0 && v <= 100),
      "0..100"
    );
    assert("willval_bounds", pack.willval.filter((v) => v != null).every((v) => v >= 0 && v <= 100));
    assert("vixfix_nonneg", pack.vixfix.filter((v) => v != null).every((v) => v >= 0));
    assert("willtrend_has_values", pack.willtrend.some((v) => v != null));
    assert("pinch_has_values", pack.pinch.some((v) => v != null));
    assert("cycle_has_values", pack.cycle.some((v) => v != null));
    assert("cycle_len", (pack.cycle.__cycleLen || 0) >= 10);
    // NaN / empty guards
    assert("empty_safe", computeAll([]).bars.length === 0);
    assert("bad_bar_safe", computeAll([{ time: "x" }]).bars.length === 0);
    const verdict = verdictFrom(pack);
    assert("verdict_text", typeof verdict.text === "string" && verdict.text.indexOf("Вердикт") >= 0);
    const failed = results.filter((r) => !r.ok);
    const summary = {
      passed: results.length - failed.length,
      failed: failed.length,
      total: results.length,
      results,
    };
    if (typeof console !== "undefined") {
      console.log("[LarryWilliams.runTests]", summary);
    }
    return summary;
  }

  function init() {
    bindUi();
    const tickers = candleUniverse();
    LW.currentTicker = tickers[0] || "SBER";
    fillTickers(tickers);
    const sel = document.getElementById("lwDynamicSelect");
    if (sel) setDynamicMode(sel.value || "willtrend");
  }

  LW.buildMockBars = buildMockBars;
  LW.computeAll = computeAll;
  LW.trueSeasonal = trueSeasonal;
  LW.moneyFlowIndex = moneyFlowIndex;
  LW.willTrend = willTrend;
  LW.willVal = willVal;
  LW.vixFix = vixFix;
  LW.pinchPaunch = pinchPaunch;
  LW.cycleForecast = cycleForecast;
  LW.verdictFrom = verdictFrom;
  LW.renderTicker = renderTicker;
  LW.setDynamicMode = setDynamicMode;
  LW.runTests = runTests;
  LW.init = init;
  LW.ensureCharts = ensureCharts;

  global.LarryWilliams = LW;

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})(typeof window !== "undefined" ? window : globalThis);
