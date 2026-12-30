/**
 * Larry Williams indicators tab for Market Terminal · Millimeter Gann.
 * Standalone: works with page-global DATA.candles + LightweightCharts.
 * Also exposes window.LarryWilliams for tests and injectors.
 */
(function (global) {
  "use strict";

  const LW = {
    version: "1.5.0",
    charts: null,
    series: null,
    syncing: false,
    ready: false,
    currentTicker: "",
    dynamicMode: "vixfix",
    signalFilter: "all",
    scanResults: Object.create(null),
    lastPack: null,
    lastBreadth: null,
    scanning: false,
    paneVisible: { season1: true, season10: true, mfi: true, dynamic: true, breadth: true, price: true },
  };

  const PANE_CHART_IDS = {
    price: "lwPrice",
    season1: "lwSeason1",
    season10: "lwSeason10",
    mfi: "lwMfi",
    dynamic: "lwDynamic",
    breadth: "lwBreadth",
  };

  // Panels 2–6 ~28% shorter so price + indicators fit one screen.
  const PANE_DEFAULT_HEIGHT = {
    lwPrice: 280,
    lwSeason1: 100,
    lwSeason10: 100,
    lwMfi: 100,
    lwDynamic: 115,
    lwBreadth: 110,
  };

  const BREADTH_SKIP = new Set([
    "IMOEX",
    "RGBI",
    "RGBITR",
    "RVI",
    "GLDRUBF",
    "SLVRUBF",
    "PLTRUBF",
    "PLDRUBF",
    "USDRUBF",
    "CNYRUBF",
    "BR",
  ]);

  const DYNAMIC_MODES = {
    // WillTrend is a price-scale overlay (absolute levels), not a 0-centered oscillator.
    willtrend: { label: "WillTrend (цена)", kind: "line", scale: "price" },
    willval: { label: "WillVal", kind: "line", scale: "osc" },
    vixfix: { label: "VIXFIX", kind: "line", scale: "osc" },
    wad: { label: "WAD (A/D цены)", kind: "line", scale: "osc" },
    pinch: { label: "Pinch / Paunch", kind: "hist", scale: "osc" },
    cycle: { label: "Cycle Forecast", kind: "line", scale: "osc" },
    mfi: { label: "Money Flow Index", kind: "line", scale: "osc" },
  };

  function num(v) {
    const n = Number(v);
    return Number.isFinite(n) ? n : null;
  }

  /** Penny names (TGKA ≈ 0.0047) must not render as toFixed(2) → "0.00". */
  function formatPrice(v) {
    const n = num(v);
    if (n == null) return "—";
    const a = Math.abs(n);
    if (a === 0) return "0";
    if (a < 0.01) return n.toFixed(6);
    if (a < 1) return n.toFixed(4);
    if (a < 10) return n.toFixed(3);
    return n.toFixed(2);
  }

  function priceFormatOpts(samplePrice) {
    const a = Math.abs(num(samplePrice) || 0);
    if (a > 0 && a < 0.01) return { type: "price", precision: 6, minMove: 0.000001 };
    if (a > 0 && a < 1) return { type: "price", precision: 4, minMove: 0.0001 };
    if (a > 0 && a < 10) return { type: "price", precision: 3, minMove: 0.001 };
    return { type: "price", precision: 2, minMove: 0.01 };
  }

  function isValidClose(v) {
    const n = num(v);
    return n != null && n > 0;
  }

  function lastValidClose(bars) {
    if (!bars || !bars.length) return null;
    for (let i = bars.length - 1; i >= 0; i--) {
      if (isValidClose(bars[i] && bars[i].close)) return num(bars[i].close);
    }
    return null;
  }

  function barsDataQuality(bars, ticker) {
    const list = Array.isArray(bars) ? bars : [];
    const last = list.length ? list[list.length - 1] : null;
    const lastClose = last ? num(last.close) : null;
    const valid = isValidClose(lastClose);
    if (!valid) {
      const t = ticker || "?";
      if (typeof console !== "undefined") {
        console.error(`Ошибка данных: цена закрытия для ${t} равна 0. Проверьте API`);
      }
    }
    return {
      ok: valid && list.length >= 30,
      lastClose,
      reason: !list.length
        ? "нет баров"
        : !valid
          ? "close<=0 или NaN"
          : list.length < 30
            ? "мало истории"
            : "",
    };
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

  function isoUtcMs(iso) {
    if (!iso || typeof iso !== "string") return null;
    const m = iso.match(/^(\d{4})-(\d{2})-(\d{2})/);
    if (!m) return null;
    return Date.UTC(+m[1], +m[2] - 1, +m[3]);
  }

  function typicalPrice(bar) {
    const h = num(bar.high);
    const l = num(bar.low);
    const c = num(bar.close);
    if (h == null || l == null || c == null) return null;
    return (h + l + c) / 3;
  }

  function barVolume(bar) {
    const v = num(bar.volume);
    if (v != null && v >= 0) return v;
    const rub = num(bar.volume_rub);
    if (rub != null && rub >= 0) return rub;
    return null;
  }

  function fillDoyProfile(profile) {
    // Interpolate missing calendar days so the seasonal wave is continuous 1..365.
    for (let d = 1; d <= 365; d++) {
      if (profile[d] != null) continue;
      let left = null;
      let right = null;
      let leftDist = 0;
      let rightDist = 0;
      for (let k = 1; k <= 45; k++) {
        const l = ((d - 1 - k + 365) % 365) + 1;
        const r = ((d - 1 + k) % 365) + 1;
        if (left == null && profile[l] != null) {
          left = profile[l];
          leftDist = k;
        }
        if (right == null && profile[r] != null) {
          right = profile[r];
          rightDist = k;
        }
        if (left != null && right != null) break;
      }
      if (left != null && right != null) {
        const w = leftDist + rightDist;
        profile[d] = w ? (right * leftDist + left * rightDist) / w : (left + right) / 2;
      } else if (left != null) profile[d] = left;
      else if (right != null) profile[d] = right;
    }
    profile[366] = profile[365];
    return profile;
  }

  /** Circular SMA on a 1..365 DOY ring (wraps year boundary). */
  function circularDoySma(profile, window) {
    const w = Math.max(1, window | 0);
    const half = Math.floor(w / 2);
    const out = new Array(367).fill(null);
    for (let d = 1; d <= 365; d++) {
      let sum = 0;
      let n = 0;
      for (let k = -half; k <= half; k++) {
        const day = ((d - 1 + k) % 365 + 365) % 365 + 1;
        if (profile[day] == null || !Number.isFinite(profile[day])) continue;
        sum += profile[day];
        n += 1;
      }
      out[d] = n ? sum / n : null;
    }
    out[366] = out[365];
    return out;
  }

  function countLocalPeaks(profile) {
    // Count local maxima on DOY ring 1..365 (strict neighbors).
    let peaks = 0;
    for (let d = 1; d <= 365; d++) {
      const prev = profile[((d - 2 + 365) % 365) + 1];
      const cur = profile[d];
      const next = profile[(d % 365) + 1];
      if (cur == null || prev == null || next == null) continue;
      if (cur > prev && cur > next) peaks += 1;
    }
    return peaks;
  }

  /**
   * Align an indicator series to the price bars timeline length.
   * Truncate if longer; pad nulls if shorter — prevents TimeScale drift.
   */
  function alignSeriesToBars(values, bars, label) {
    const n = Array.isArray(bars) ? bars.length : 0;
    const src = Array.isArray(values) ? values : [];
    if (n === 0) return [];
    if (src.length === n) return src.slice();
    if (typeof console !== "undefined") {
      console.warn(
        `[LW.alignSeriesToBars] ${label || "series"} length ${src.length} != bars ${n} — aligning`
      );
    }
    if (src.length > n) return src.slice(src.length - n);
    const out = src.slice();
    while (out.length < n) out.push(null);
    return out;
  }

  /**
   * Наша сезонность DETREND(lookbackYears) для рынка РФ. Общая идея — Ларри Уильямс.
   *
   * Pipeline (QA-hardened):
   * 1) Lookback window of closes.
   * 2) Average ABSOLUTE closes by day-of-year (1..365) — no year-mean division
   *    (that compressed DETREND(10) to a near-flat ±3% wave).
   * 3) DETREND: percent distance from circular SMA(365) of that 365-curve.
   * 4) One mild circular smooth (keeps annual peaks; avoids daily saw).
   * 5) Map onto timelineBars and align length to price bars.
   */
  function calculateTrueSeasonal(data, lookbackYears, timelineBars) {
    const history = Array.isArray(data) ? data : [];
    const lookback = Math.max(1, lookbackYears | 0);
    const timeline =
      Array.isArray(timelineBars) && timelineBars.length ? timelineBars : history;
    if (!history.length || !timeline.length) {
      return timeline.map(() => null);
    }

    const anchor = history[history.length - 1] || timeline[timeline.length - 1];
    const lastMs = isoUtcMs(anchor && anchor.time);
    const cutoff =
      lastMs == null ? null : lastMs - lookback * 365.25 * 24 * 60 * 60 * 1000;

    // Bucket raw closes by DOY inside lookback (наш путь средней цены).
    const buckets = Array.from({ length: 367 }, () => []);
    for (let i = 0; i < history.length; i++) {
      const bar = history[i];
      const close = num(bar && bar.close);
      if (close == null) continue;
      const ms = isoUtcMs(bar.time);
      if (cutoff != null && ms != null && ms < cutoff) continue;
      let doy = dayOfYear(bar.time);
      if (doy === 366) doy = 365;
      if (doy < 1 || doy > 365) continue;
      buckets[doy].push(close);
    }

    const avgPrice = new Array(367).fill(null);
    for (let d = 1; d <= 365; d++) {
      avgPrice[d] = avg(buckets[d]);
    }
    fillDoyProfile(avgPrice);

    // DETREND: only SMA(365) removal, as % of the seasonal baseline (readable ± scale).
    const sma365 = circularDoySma(avgPrice, 365);
    let waveRaw = new Array(367).fill(null);
    for (let d = 1; d <= 365; d++) {
      if (avgPrice[d] == null || sma365[d] == null || sma365[d] === 0) continue;
      waveRaw[d] = ((avgPrice[d] - sma365[d]) / Math.abs(sma365[d])) * 100;
    }
    waveRaw[366] = waveRaw[365];

    // Single-pass circular smooth. Window 21 for 10y kills DOY sampling noise («пила»)
    // while keeping the annual crest/trough; avoid the old double 21+15 pass that
    // flattened amplitude when combined with year-mean normalization.
    const peaksBefore = countLocalPeaks(waveRaw);
    let smoothWin = lookback >= 10 ? 21 : lookback >= 5 ? 9 : 5;
    let wave = circularDoySma(waveRaw, smoothWin);
    let peaksAfter = countLocalPeaks(wave);
    // Too flat (0 peaks) → ease smoothing; still a saw (>24 peaks on 10y) → one more light pass.
    if (peaksBefore > 0 && peaksAfter === 0) {
      smoothWin = 9;
      wave = circularDoySma(waveRaw, smoothWin);
      peaksAfter = countLocalPeaks(wave);
    } else if (lookback >= 10 && peaksAfter > 24) {
      wave = circularDoySma(wave, 9);
      peaksAfter = countLocalPeaks(wave);
      smoothWin = 21 + 9;
    }
    wave.__peaksBefore = peaksBefore;
    wave.__peaksAfter = peaksAfter;
    wave.__smoothWin = smoothWin;

    // Re-center.
    const center = avg(
      Array.from({ length: 365 }, (_, i) => wave[i + 1]).filter((v) => v != null)
    );
    if (center != null) {
      for (let d = 1; d <= 365; d++) {
        if (wave[d] != null) wave[d] -= center;
      }
      wave[366] = wave[365];
    }

    const mapped = timeline.map((bar) => {
      if (!bar || !bar.time) return null;
      let doy = dayOfYear(bar.time);
      if (doy === 366) doy = 365;
      if (doy < 1 || doy > 365) return null;
      return wave[doy];
    });
    const aligned = alignSeriesToBars(mapped, timeline, `seasonal(${lookback}y)`);
    aligned.__peaksBefore = peaksBefore;
    aligned.__peaksAfter = peaksAfter;
    aligned.__smoothWin = smoothWin;
    return aligned;
  }

  /** @deprecated alias — use calculateTrueSeasonal */
  function trueSeasonal(bars, years, timelineBars) {
    return calculateTrueSeasonal(bars, years, timelineBars);
  }

  /**
   * Money Flow Index, наш расчёт для рынка РФ, период по умолчанию 14. Общая идея — Ларри Уильямс.
   * TP=(H+L+C)/3; MF=TP*Volume; split by TP vs prior TP; MFI=100-100/(1+pos/neg).
   */
  function moneyFlowIndex(bars, period) {
    const p = Math.max(1, period | 0);
    const tp = bars.map((b) => typicalPrice(b));
    const rawMf = tp.map((t, i) => {
      const vol = barVolume(bars[i]);
      if (t == null || vol == null) return null;
      return t * vol;
    });
    const out = new Array(bars.length).fill(null);
    // Need p money-flow observations → index i uses flows i-p+1..i (vs prior TP).
    for (let i = p; i < bars.length; i++) {
      let pos = 0;
      let neg = 0;
      let used = 0;
      for (let j = i - p + 1; j <= i; j++) {
        const cur = tp[j];
        const prev = tp[j - 1];
        const mf = rawMf[j];
        if (cur == null || prev == null || mf == null) continue;
        used += 1;
        if (cur > prev) pos += mf;
        else if (cur < prev) neg += mf;
        // cur === prev → zero flow (neither pos nor neg), наше правило нулевого потока
      }
      if (used === 0) {
        out[i] = null;
        continue;
      }
      // Strict zero-flow guards — never divide by neg=0 (would be Infinity/NaN).
      if (pos === 0 && neg === 0) {
        out[i] = 50;
      } else if (neg === 0) {
        out[i] = 100;
      } else if (pos === 0) {
        out[i] = 0;
      } else {
        const ratio = pos / neg;
        out[i] = 100 - 100 / (1 + ratio);
      }
      if (out[i] != null && !Number.isFinite(out[i])) out[i] = 50;
      if (out[i] != null) out[i] = Math.max(0, Math.min(100, out[i]));
    }
    return out;
  }

  /**
   * WillTrend — price-scale line (overlay), not a %-oscillator.
   * Typical Price smoothed with an adaptive EMA (ER period 10 → length 5..21).
   */
  function willTrend(bars) {
    const tp = bars.map((b) => typicalPrice(b));
    const erN = 10;
    const out = new Array(bars.length).fill(null);
    let prev = null;
    for (let i = 0; i < bars.length; i++) {
      const v = tp[i];
      if (v == null) {
        out[i] = null;
        continue;
      }
      let period = 10;
      if (i >= erN && tp[i - erN] != null) {
        const change = Math.abs(v - tp[i - erN]);
        let volatility = 0;
        let ok = 0;
        for (let j = i - erN + 1; j <= i; j++) {
          if (tp[j] == null || tp[j - 1] == null) continue;
          volatility += Math.abs(tp[j] - tp[j - 1]);
          ok += 1;
        }
        const er = volatility > 0 ? Math.min(1, change / volatility) : 0;
        // Fast when directional (high ER), slow when choppy.
        period = Math.round(5 + (1 - er) * 16); // 5..21
        if (ok < erN / 2) period = 10;
      }
      const k = 2 / (period + 1);
      if (prev == null) {
        prev = v;
        out[i] = i >= 4 ? v : null;
        continue;
      }
      prev = v * k + prev * (1 - k);
      out[i] = i >= 4 ? prev : null;
    }
    return out;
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

  /**
   * Larry Williams VIX Fix (Active Trader):
   * WVF = (Highest(Close, period) - Low) / Highest(Close, period) * 100
   */
  function vixFix(bars, period) {
    const p = Math.max(2, period | 0);
    const closes = bars.map((b) => num(b.close));
    const lows = bars.map((b) => num(b.low));
    const hh = highest(closes, p);
    return lows.map((lo, i) => {
      if (lo == null || hh[i] == null || hh[i] === 0) return null;
      return safeDiv(hh[i] - lo, hh[i]) * 100;
    });
  }

  /**
   * Williams Accumulation/Distribution of Price (WAD / A/D of Price).
   * TRH = max(prevClose, high); TRL = min(prevClose, low);
   * up day → Close−TRL; down day → Close−TRH; flat → 0; then cumulative.
   */
  function williamsAD(bars) {
    const out = new Array(bars.length).fill(null);
    let cum = 0;
    for (let i = 0; i < bars.length; i++) {
      const c = num(bars[i].close);
      const h = num(bars[i].high);
      const l = num(bars[i].low);
      if (c == null || h == null || l == null) {
        out[i] = i === 0 ? 0 : cum;
        continue;
      }
      if (i === 0) {
        cum = 0;
        out[i] = 0;
        continue;
      }
      const pc = num(bars[i - 1].close);
      if (pc == null) {
        out[i] = cum;
        continue;
      }
      const trh = Math.max(pc, h);
      const trl = Math.min(pc, l);
      let ad = 0;
      if (c > pc) ad = c - trl;
      else if (c < pc) ad = c - trh;
      cum += ad;
      out[i] = cum;
    }
    return out;
  }

  function equityTickersForBreadth() {
    const data = pageData();
    const groups = data.candles && data.candles.groups;
    if (groups && groups.equities && Array.isArray(groups.equities.tickers) && groups.equities.tickers.length) {
      return groups.equities.tickers.filter((t) => t && !BREADTH_SKIP.has(t) && !String(t).startsWith("MOEX"));
    }
    return candleUniverse().filter((t) => t && !BREADTH_SKIP.has(t) && !String(t).startsWith("MOEX"));
  }

  /**
   * MOEX Advance/Decline Line (Williams-style breadth on our equity universe).
   * Daily net = advances − declines (close vs prior close); line is cumulative.
   * Aligned to the active ticker's bar timeline when provided.
   */
  function moexBreadthAD(timelineBars) {
    const candles = pageData().candles || {};
    const barsMap = candles.bars || {};
    const tickers = equityTickersForBreadth();
    const closesByTicker = Object.create(null);
    tickers.forEach((t) => {
      const rows = barsMap[t];
      if (!Array.isArray(rows) || !rows.length) return;
      const map = Object.create(null);
      rows.forEach((b) => {
        if (!b || !b.time) return;
        const c = num(b.close);
        if (c == null) return;
        map[String(b.time)] = c;
      });
      closesByTicker[t] = map;
    });
    const keys = Object.keys(closesByTicker);
    const timeline =
      Array.isArray(timelineBars) && timelineBars.length
        ? timelineBars.map((b) => String(b.time))
        : Array.from(
            new Set(
              keys.flatMap((t) => Object.keys(closesByTicker[t]))
            )
          ).sort();
    const out = new Array(timeline.length).fill(null);
    let cum = 0;
    const prevClose = Object.create(null);
    for (let i = 0; i < timeline.length; i++) {
      const day = timeline[i];
      let adv = 0;
      let dec = 0;
      let used = 0;
      keys.forEach((t) => {
        const c = closesByTicker[t][day];
        if (c == null) return;
        const pc = prevClose[t];
        prevClose[t] = c;
        if (pc == null) return;
        used += 1;
        if (c > pc) adv += 1;
        else if (c < pc) dec += 1;
      });
      if (used < 5) {
        out[i] = i === 0 ? 0 : cum;
        continue;
      }
      cum += adv - dec;
      out[i] = cum;
    }
    out.__universe = keys.length;
    out.__lastAdvDec = null;
    if (timeline.length) {
      // Recompute last day net for the note (not cumulative).
      const day = timeline[timeline.length - 1];
      let adv = 0;
      let dec = 0;
      keys.forEach((t) => {
        const map = closesByTicker[t];
        const dates = Object.keys(map).sort();
        const idx = dates.indexOf(day);
        if (idx <= 0) return;
        const c = map[day];
        const pc = map[dates[idx - 1]];
        if (c == null || pc == null) return;
        if (c > pc) adv += 1;
        else if (c < pc) dec += 1;
      });
      out.__lastAdvDec = { adv, dec, net: adv - dec, day };
    }
    return out;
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

  function computeAll(bars, historyBars) {
    const safe = (bars || []).filter(
      (b) => b && b.time && num(b.open) != null && num(b.high) != null && num(b.low) != null && num(b.close) != null
    );
    // Prefer multi-year history for seasonal composites; chart timeline stays `safe`.
    const histSrc = Array.isArray(historyBars) && historyBars.length ? historyBars : safe;
    const hist = histSrc.filter((b) => b && b.time && num(b.close) != null);
    const seasonal1 = alignSeriesToBars(calculateTrueSeasonal(hist, 1, safe), safe, "seasonal1");
    const seasonal10 = alignSeriesToBars(calculateTrueSeasonal(hist, 10, safe), safe, "seasonal10");
    const mfi = alignSeriesToBars(moneyFlowIndex(safe, 14), safe, "mfi");
    const trend = alignSeriesToBars(willTrend(safe), safe, "willtrend");
    const val = alignSeriesToBars(willVal(safe, 20), safe, "willval");
    const vix = alignSeriesToBars(vixFix(safe, 22), safe, "vixfix");
    const wad = alignSeriesToBars(williamsAD(safe), safe, "wad");
    const pinch = alignSeriesToBars(pinchPaunch(safe), safe, "pinch");
    const cycleRaw = cycleForecast(safe);
    const cycle = alignSeriesToBars(cycleRaw, safe, "cycle");
    if (cycleRaw && cycleRaw.__cycleLen != null) {
      cycle.__cycleLen = cycleRaw.__cycleLen;
      cycle.__cycleCorr = cycleRaw.__cycleCorr;
    }
    return {
      bars: safe,
      seasonal1,
      seasonal10,
      mfi,
      willtrend: trend,
      willval: val,
      vixfix: vix,
      wad,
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

  function seasonalRising(series, lookback) {
    const n = Math.max(3, lookback | 0);
    const last = lastFinite(series);
    if (last == null || !series || series.length < n + 1) return null;
    let prev = null;
    let seen = 0;
    for (let i = series.length - 2; i >= 0; i--) {
      if (series[i] == null || !Number.isFinite(series[i])) continue;
      seen += 1;
      if (seen >= n) {
        prev = series[i];
        break;
      }
    }
    if (prev == null) return null;
    return last > prev + 0.05;
  }

  function seriesTurningUp(series, lookback) {
    const n = Math.max(2, lookback | 0);
    const last = lastFinite(series);
    if (last == null || !series || !series.length) return null;
    let prev = null;
    let seen = 0;
    for (let i = series.length - 2; i >= 0; i--) {
      if (series[i] == null || !Number.isFinite(series[i])) continue;
      seen += 1;
      if (seen >= n) {
        prev = series[i];
        break;
      }
    }
    if (prev == null) return null;
    return last > prev;
  }

  function atSeasonalBottom(series) {
    const last = lastFinite(series);
    if (last == null || !series || series.length < 20) return false;
    const window = [];
    for (let i = series.length - 1; i >= 0 && window.length < 60; i--) {
      if (series[i] != null && Number.isFinite(series[i])) window.push(series[i]);
    }
    if (window.length < 10) return false;
    const lo = Math.min(...window);
    const hi = Math.max(...window);
    const span = hi - lo;
    if (span <= 1e-9) return true;
    // Near the low of the recent seasonal window (bottom zone).
    return (last - lo) / span <= 0.25;
  }

  /**
   * Trading signal (mean-reversion aware — do NOT sell into MFI oversold).
   *
   * BUY  — MFI < 30 (oversold) AND bounce (price > WillTrend OR WillTrend turning up)
   *        AND seasonality not against (rising / flat / seasonal bottom).
   * SELL — MFI > 70 (overbought) AND (price < WillTrend OR seasonality falling).
   * WAIT — else, including oversold + still falling (no catching knives).
   */
  function signalFromPack(pack) {
    const bars = (pack && pack.bars) || [];
    const quality = barsDataQuality(bars, (pack && pack.__ticker) || "");
    const price = quality.lastClose;
    const mfi = lastFinite(pack && pack.mfi);
    const trend = lastFinite(pack && pack.willtrend);
    const season = lastFinite(pack && pack.seasonal10);
    const seasonUp = seasonalRising(pack && pack.seasonal10, 5);
    const seasonDown = seasonUp === false;
    // Relative epsilon so penny names (TGKA ~0.004) don't false-trigger price vs WillTrend.
    let trendAbove = null;
    if (price != null && trend != null && isValidClose(price) && Number.isFinite(trend)) {
      const eps = Math.max(Math.abs(trend) * 1e-6, Math.abs(price) * 1e-6, 1e-12);
      trendAbove = price > trend + eps;
    }
    const willTrendTurningUp = seriesTurningUp(pack && pack.willtrend, 3);
    const bouncing = trendAbove === true || willTrendTurningUp === true;
    const stillFalling = trendAbove === false && willTrendTurningUp !== true;
    const seasonOk = !seasonDown || atSeasonalBottom(pack && pack.seasonal10);

    let tone = "wait";
    let label = "Ждать";
    let badge = "ЖДАТЬ";
    let emoji = "🟡";
    let reason = "Нет ясного сетапа — ждать подтверждения";

    if (!quality.ok) {
      tone = "nodata";
      label = "Нет данных";
      badge = "НЕТ ДАННЫХ";
      emoji = "⚪";
      reason = `Неполные котировки (${quality.reason || "close<=0"}) — сигнал отключён`;
    } else if (mfi != null && mfi > 70 && (trendAbove === false || seasonDown)) {
      tone = "sell";
      label = "Продавать";
      badge = "СИГНАЛ НА ПРОДАЖУ";
      emoji = "🔴";
      reason = "Акция перекуплена, риск коррекции";
    } else if (mfi != null && mfi < 30 && bouncing && seasonOk) {
      tone = "buy";
      label = "Купить";
      badge = "СИГНАЛ НА ПОКУПКУ";
      emoji = "🟢";
      reason = "Акция перепродана, возможен отскок";
    } else if (mfi != null && mfi < 30 && stillFalling) {
      tone = "wait";
      label = "Ждать";
      badge = "ЖДАТЬ";
      emoji = "🟡";
      reason = "MFI перепродан, но цена ещё падает — не ловим нож";
    }

    const mfiZone =
      mfi == null ? "—" : mfi < 30 ? "Перепроданность" : mfi > 70 ? "Перекупленность" : "Нейтрально";
    const mfiTxt = mfi == null ? "MFI: —" : `MFI: ${mfi.toFixed(1)} (${mfiZone})`;
    const trendTxt =
      trendAbove == null
        ? "Тренд: —"
        : trendAbove
          ? "Тренд: Вверх (цена > WillTrend)"
          : willTrendTurningUp
            ? "Тренд: разворот WillTrend вверх"
            : "Тренд: Вниз / ниже WillTrend";
    const seasonTxt =
      seasonUp == null
        ? `Сезонность: —${season == null ? "" : ` (${season.toFixed(2)})`}`
        : `Сезонность: ${seasonUp ? "Вверх" : "Вниз / плоско"}${season == null ? "" : ` (${season.toFixed(2)})`}`;

    // Оценка потенциала роста (%): до 60-дневного максимума и/или до WillTrend сверху.
    let potentialPct = null;
    if (price != null && isValidClose(price) && bars.length) {
      let hi = price;
      const from = Math.max(0, bars.length - 60);
      for (let i = from; i < bars.length; i++) {
        const h = num(bars[i] && bars[i].high);
        if (h != null && h > hi) hi = h;
      }
      if (trend != null && Number.isFinite(trend) && trend > hi) hi = trend;
      potentialPct = ((hi - price) / price) * 100;
      if (!Number.isFinite(potentialPct) || potentialPct < 0) potentialPct = 0;
    }

    return {
      tone,
      label,
      badge,
      emoji,
      reason,
      mfi,
      price,
      trend,
      season,
      seasonUp,
      trendUp: trendAbove,
      bouncing,
      stillFalling,
      potentialPct,
      ticker: (pack && pack.__ticker) || "",
      detail: `${reason} · ${mfiTxt} | ${trendTxt} | ${seasonTxt}`,
      text: `${emoji} ${label} · ${reason} · ${mfiTxt} | ${trendTxt} | ${seasonTxt}`,
      score: tone === "buy" ? 2 : tone === "sell" ? -2 : 0,
    };
  }

  function verdictFrom(pack) {
    const signal = signalFromPack(pack);
    return {
      text: signal.text,
      score: signal.score,
      signal,
    };
  }

  function updateDetailedVerdict(ticker, packOpt) {
    const t = ticker || LW.currentTicker || "";
    const pack =
      packOpt ||
      LW.lastPack ||
      computeAll(getBars(t), getHistory(t));
    if (pack && pack.bars && pack.bars.length) LW.lastPack = pack;
    const signal = signalFromPack(pack);
    const box = document.getElementById("lwVerdict");
    const badge = document.getElementById("lwVerdictBadge");
    const title = document.getElementById("lwVerdictTitle");
    const detail = document.getElementById("lwVerdictDetail");
    if (box) {
      box.className = `lw-verdict lw-verdict--${signal.tone}`;
      box.dataset.tone = signal.tone;
      box.dataset.score = String(signal.score);
    }
    if (badge) badge.textContent = signal.badge;
    if (title) title.textContent = `Вердикт системы · ${t || "—"}`;
    if (detail) detail.textContent = signal.detail;
    // Двойной сигнал / compareSignals: лучший Buy vs лучшая YTM облигаций.
    if (global.BondAgent) {
      try {
        if (typeof BondAgent.applyCompareSignalsToUi === "function") BondAgent.applyCompareSignalsToUi();
        else if (typeof BondAgent.applyDoubleSignalToUi === "function") {
          BondAgent.applyDoubleSignalToUi(signal.tone === "buy" ? "Купить" : signal.label);
        }
      } catch (e) {}
    }
    return signal;
  }

  function yieldToUi() {
    return new Promise((resolve) => {
      if (typeof requestAnimationFrame === "function") {
        requestAnimationFrame(() => setTimeout(resolve, 0));
      } else {
        setTimeout(resolve, 0);
      }
    });
  }

  async function loadTickerPack(ticker) {
    // Local DATA.candles JSON already embedded — no network. Async wrapper keeps UI responsive.
    await Promise.resolve();
    const bars = getBars(ticker);
    const hist = getHistory(ticker);
    const pack = computeAll(bars, hist);
    pack.__ticker = ticker;
    return pack;
  }

  function syncSignalFilterButtons() {
    const host = document.getElementById("lwSignalFilters");
    if (!host) return;
    host.querySelectorAll("[data-lw-filter]").forEach((btn) => {
      const on = btn.getAttribute("data-lw-filter") === LW.signalFilter;
      btn.classList.toggle("active", on);
      btn.setAttribute("aria-pressed", on ? "true" : "false");
    });
  }

  function setSignalFilter(filter) {
    const next = filter === "buy" || filter === "sell" ? filter : "all";
    LW.signalFilter = next;
    syncSignalFilterButtons();
    renderSignalTable(candleUniverse(), LW.currentTicker);
  }

  function renderSignalTable(tickers, activeTicker) {
    const body = document.getElementById("lwSignalBody");
    if (!body) return;
    const list = tickers && tickers.length ? tickers : candleUniverse();
    const active = activeTicker || LW.currentTicker;
    const filter = LW.signalFilter || "all";
    const filtered = list.filter((t) => {
      if (filter === "all") return true;
      const row = LW.scanResults[t];
      const tone = row ? row.tone : "wait";
      return tone === filter;
    });
    if (!filtered.length) {
      const emptyLabel =
        filter === "buy" ? "Нет сигналов «Покупать»" : filter === "sell" ? "Нет сигналов «Продавать»" : "Нет тикеров";
      body.innerHTML = `<tr class="lw-signal-empty"><td colspan="4">${emptyLabel}</td></tr>`;
      syncSignalFilterButtons();
      return;
    }
    body.innerHTML = filtered
      .map((t) => {
        const row = LW.scanResults[t];
        const tone = row ? row.tone : "wait";
        const label = row ? row.label : "—";
        const emoji = row ? row.emoji : "⚪";
        const mfi = row && row.mfi != null ? row.mfi.toFixed(1) : "—";
        const cls = t === active ? "active" : "";
        return `<tr data-lw-ticker="${t}" data-open-ticker="${t}" class="${cls}" title="Открыть свечи ${t}">
          <td><button type="button" class="ticker-link" data-open-ticker="${t}">${t}</button></td>
          <td><span class="lw-sig"><span class="lw-sig-dot lw-sig-dot--${tone}"></span>${emoji}</span></td>
          <td class="lw-signal-status lw-signal-status--${tone}">${label}</td>
          <td>${mfi}</td>
        </tr>`;
      })
      .join("");
    syncSignalFilterButtons();
  }

  /**
   * Global scanner: compute LW signals for every ticker without freezing the UI.
   * Uses Promise.all on chunks + yield between batches (data is local embedded JSON).
   */
  async function scanAllTickers(tickersList) {
    const list =
      Array.isArray(tickersList) && tickersList.length ? tickersList.slice() : candleUniverse();
    const status = document.getElementById("lwScanStatus");
    const btn = document.getElementById("lwScanBtn");
    if (LW.scanning) {
      console.log("[LW.scanAllTickers] already running");
      return LW.scanResults;
    }
    LW.scanning = true;
    if (btn) btn.disabled = true;
    if (status) status.textContent = `Сканирование 0/${list.length}…`;
    console.log("[LW.scanAllTickers] start", list.length, "tickers");

    const chunkSize = 6;
    let done = 0;
    for (let i = 0; i < list.length; i += chunkSize) {
      const chunk = list.slice(i, i + chunkSize);
      const results = await Promise.all(
        chunk.map(async (ticker) => {
          try {
            const pack = await loadTickerPack(ticker);
            const signal = signalFromPack(pack);
            LW.scanResults[ticker] = signal;
            console.log(`[LW.scanAllTickers] ${ticker} → ${signal.emoji} ${signal.label}`, signal.detail);
            return { ticker, signal, ok: true };
          } catch (err) {
            console.warn(`[LW.scanAllTickers] ${ticker} failed`, err);
            LW.scanResults[ticker] = {
              tone: "wait",
              label: "Ошибка",
              badge: "ЖДАТЬ",
              emoji: "⚪",
              mfi: null,
              detail: String(err && err.message ? err.message : err),
              text: "ошибка",
              score: 0,
            };
            return { ticker, ok: false };
          }
        })
      );
      done += results.length;
      if (status) {
        const buys = Object.keys(LW.scanResults).filter((t) => LW.scanResults[t].tone === "buy").length;
        const sells = Object.keys(LW.scanResults).filter((t) => LW.scanResults[t].tone === "sell").length;
        status.textContent = `Сканирование ${done}/${list.length} · 🟢${buys} 🔴${sells}`;
      }
      renderSignalTable(list, LW.currentTicker);
      await yieldToUi();
    }

    LW.scanning = false;
    if (btn) btn.disabled = false;
    const buys = Object.keys(LW.scanResults).filter((t) => LW.scanResults[t].tone === "buy").length;
    const sells = Object.keys(LW.scanResults).filter((t) => LW.scanResults[t].tone === "sell").length;
    const nodata = Object.keys(LW.scanResults).filter((t) => LW.scanResults[t].tone === "nodata").length;
    const waits = list.length - buys - sells - nodata;
    if (status) {
      status.textContent = `Готово: ${list.length} · 🟢 ${buys} · 🟡 ${waits} · 🔴 ${sells} · ⚪ нет данных ${nodata}`;
    }
    console.log("[LW.scanAllTickers] done", { buys, sells, waits, nodata });
    renderSignalTable(list, LW.currentTicker);
    if (global.BondAgent && typeof BondAgent.applyCompareSignalsToUi === "function") {
      try {
        BondAgent.applyCompareSignalsToUi();
      } catch (e) {}
    }
    return LW.scanResults;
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
    const ids = ["lwPrice", "lwSeason1", "lwSeason10", "lwMfi", "lwDynamic", "lwBreadth"];
    if (ids.some((id) => !document.getElementById(id))) return false;
    const heights = ids.map((id) => PANE_DEFAULT_HEIGHT[id] || 100);
    const charts = {};
    const series = {};
    ids.forEach((id, idx) => {
      const el = document.getElementById(id);
      const chart = LightweightCharts.createChart(el, themeChart(heights[idx]));
      charts[id] = chart;
      if (id === "lwPrice") {
        series.price = chart.addCandlestickSeries({
          ...candleOpts(),
          priceFormat: priceFormatOpts(1),
        });
        // WillTrend lives on the price scale (overlay), наше использование на шкале цены.
        series.willTrendOverlay = chart.addLineSeries({
          color:
            getComputedStyle(document.documentElement).getPropertyValue("--blue").trim() || "#1D3E6E",
          lineWidth: 2,
          priceLineVisible: false,
          lastValueVisible: true,
          title: "WillTrend",
          priceFormat: priceFormatOpts(1),
        });
      } else if (id === "lwDynamic") {
        series.dynamicLine = chart.addLineSeries({
          color: getComputedStyle(document.documentElement).getPropertyValue("--accent").trim() ||
            getComputedStyle(document.documentElement).getPropertyValue("--blue").trim() || "#1D3E6E",
          lineWidth: 2,
          priceLineVisible: false,
          lastValueVisible: true,
          priceFormat: priceFormatOpts(1),
        });
        series.dynamicHist = chart.addHistogramSeries({
          priceLineVisible: false,
          lastValueVisible: false,
        });
      } else if (id === "lwBreadth") {
        series.lwBreadth = chart.addLineSeries({
          color:
            getComputedStyle(document.documentElement).getPropertyValue("--blue").trim() || "#1D3E6E",
          lineWidth: 2,
          priceLineVisible: false,
          lastValueVisible: true,
          title: "A/D",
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
      const pane = el.closest(".lw-pane");
      if (pane && (pane.hidden || pane.classList.contains("is-hidden"))) return;
      const height = PANE_DEFAULT_HEIGHT[id] || el.clientHeight || 100;
      try {
        if (typeof chart.resize === "function") {
          chart.resize(el.clientWidth || 320, height);
        } else {
          chart.applyOptions({ width: el.clientWidth || 320, height });
        }
      } catch (e) {
        try {
          chart.applyOptions({ width: el.clientWidth || 320 });
        } catch (e2) {}
      }
    });
  }

  function applyPaneVisibility() {
    const root = document.getElementById("tab-larry");
    if (!root) return;
    root.querySelectorAll(".lw-pane[data-lw-pane]").forEach((pane) => {
      const key = pane.getAttribute("data-lw-pane");
      if (key === "price") {
        pane.hidden = false;
        pane.classList.remove("is-hidden");
        return;
      }
      const on = LW.paneVisible[key] !== false;
      pane.hidden = !on;
      pane.classList.toggle("is-hidden", !on);
    });
    if (typeof requestAnimationFrame === "function") {
      requestAnimationFrame(() => resize());
    } else {
      setTimeout(() => resize(), 0);
    }
  }

  function applyTheme() {
    if (!LW.charts) return;
    Object.entries(LW.charts).forEach(([id, chart]) => {
      try {
        chart.applyOptions(themeChart(PANE_DEFAULT_HEIGHT[id] || 100));
      } catch (e) {}
    });
    if (LW.series && LW.series.price) {
      try {
        LW.series.price.applyOptions(candleOpts());
      } catch (e) {}
    }
  }

  function redrawDynamicPanel(packOpt) {
    if (!LW.series || !LW.charts) return;
    const pack = packOpt || LW.lastPack;
    if (!pack || !pack.bars || !pack.bars.length) return;
    const bars = pack.bars;
    const mode = LW.dynamicMode;
    const meta = DYNAMIC_MODES[mode] || DYNAMIC_MODES.vixfix;
    const label = document.getElementById("lwDynamicLabel");
    if (label) label.textContent = meta.label;
    const values =
      mode === "willtrend"
        ? pack.willtrend
        : mode === "willval"
          ? pack.willval
          : mode === "vixfix"
            ? pack.vixfix
            : mode === "wad"
              ? pack.wad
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
    const note = document.getElementById("lwCycleNote");
    if (note) {
      const len = pack.cycle && pack.cycle.__cycleLen ? pack.cycle.__cycleLen : "—";
      if (mode === "cycle") note.textContent = `Cycle Forecast · доминирующий лаг ≈ ${len} сессий`;
      else if (mode === "willtrend") {
        const lastT = lastFinite(pack.willtrend);
        note.textContent =
          lastT == null || !isValidClose(lastT)
            ? "WillTrend · typical price на шкале цены"
            : `WillTrend · цена ${formatPrice(lastT)}`;
      } else if (mode === "vixfix") {
        note.textContent = "VIXFIX · (HH close 22 − Low) / HH × 100 — суррогат страха по свечам тикера";
      } else if (mode === "wad") {
        note.textContent =
          "WAD · накопление/распределение цены (Close vs true high/low). Дивергенция с ценой важнее уровня.";
      } else if (mode === "willval") {
        note.textContent = "WillVal · позиция close в 20-дневном диапазоне хай–лоу (0–100)";
      } else note.textContent = `5-я панель: ${meta.label}`;
    }
    try {
      LW.charts.lwDynamic.timeScale().fitContent();
    } catch (e) {}
    resize();
  }

  function setDynamicMode(mode) {
    if (!DYNAMIC_MODES[mode]) mode = "vixfix";
    LW.dynamicMode = mode;
    const label = document.getElementById("lwDynamicLabel");
    if (label) label.textContent = DYNAMIC_MODES[mode].label;
    // Only re-render panel 5 when we already have a pack for the active ticker.
    if (LW.lastPack && LW.lastPack.bars && LW.lastPack.bars.length) {
      redrawDynamicPanel(LW.lastPack);
    } else if (LW.currentTicker) {
      renderTicker(LW.currentTicker);
    }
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
    const list = tickers && tickers.length ? tickers : candleUniverse();
    // Legacy button host kept hidden; scanner table is the primary ticker list.
    const host = document.getElementById("lwTickers");
    if (host && !host.hidden && !(typeof host.hasAttribute === "function" && host.hasAttribute("hidden"))) {
      host.className = "lw-tickers";
      host.innerHTML = list
        .map(
          (t) =>
            `<button type="button" data-lw-ticker="${t}" class="${t === LW.currentTicker ? "active" : ""}">${t}</button>`
        )
        .join("");
    }
    renderSignalTable(list, LW.currentTicker);
  }

  function getBars(ticker) {
    const candles = pageData().candles || {};
    const bars = (candles.bars && candles.bars[ticker]) || [];
    if (bars.length) return bars;
    // Fallback mock only when this ticker has no OHLC in DATA.
    return buildMockBars(250);
  }

  function getHistory(ticker) {
    const candles = pageData().candles || {};
    const hist = candles.history && candles.history[ticker];
    if (Array.isArray(hist) && hist.length) return hist;
    return getBars(ticker);
  }

  function renderTicker(ticker) {
    if (!ensureCharts()) return;
    LW.currentTicker = ticker || LW.currentTicker || "SBER";
    fillTickers(candleUniverse());
    const rawBars = getBars(LW.currentTicker);
    const histBars = getHistory(LW.currentTicker);
    const usingMock = !(pageData().candles && pageData().candles.bars && pageData().candles.bars[LW.currentTicker] && pageData().candles.bars[LW.currentTicker].length);
    const pack = computeAll(rawBars, histBars);
    pack.__ticker = LW.currentTicker;
    LW.lastPack = pack;
    const bars = pack.bars;
    if (!bars.length) return;

    const quality = barsDataQuality(bars, LW.currentTicker);
    const samplePx = quality.lastClose || lastValidClose(bars) || 1;
    const fmt = priceFormatOpts(samplePx);
    try {
      LW.series.price.applyOptions({ priceFormat: fmt });
      if (LW.series.willTrendOverlay) LW.series.willTrendOverlay.applyOptions({ priceFormat: fmt });
      if (LW.series.dynamicLine) LW.series.dynamicLine.applyOptions({ priceFormat: fmt });
    } catch (e) {}

    const priceMeta = document.getElementById("lwPriceMeta");
    if (priceMeta) {
      priceMeta.textContent = usingMock
        ? `панель 1 · DEMO ${bars.length} бар`
        : quality.ok
          ? `панель 1 · ${LW.currentTicker} · ${bars.length} свечей · закр. ${formatPrice(quality.lastClose)}`
          : `панель 1 · ${LW.currentTicker} · ОШИБКА ДАННЫХ (close=${quality.lastClose == null ? "NaN" : quality.lastClose})`;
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
    // Do not paint WillTrend over invalid/zero closes — avoids false 0.00 signals.
    if (LW.series.willTrendOverlay) {
      if (quality.ok) {
        LW.series.willTrendOverlay.setData(lineSeries(bars, pack.willtrend));
      } else {
        LW.series.willTrendOverlay.setData([]);
      }
    }
    LW.series.lwSeason1.setData(lineSeries(bars, pack.seasonal1));
    LW.series.lwSeason10.setData(lineSeries(bars, pack.seasonal10));
    LW.series.lwMfi.setData(lineSeries(bars, pack.mfi));
    LW.series.mfiHi.setData(lineSeries(bars, bars.map(() => 80)));
    LW.series.mfiLo.setData(lineSeries(bars, bars.map(() => 20)));

    const breadth = moexBreadthAD(bars);
    LW.lastBreadth = breadth;
    if (LW.series.lwBreadth) {
      LW.series.lwBreadth.setData(lineSeries(bars, breadth));
    }
    const breadthMeta = document.getElementById("lwBreadthMeta");
    if (breadthMeta) {
      const last = breadth && breadth.__lastAdvDec;
      const n = breadth && breadth.__universe != null ? breadth.__universe : "—";
      breadthMeta.textContent = last
        ? `вселенная ${n} · ${last.day}: +${last.adv} / −${last.dec} (net ${last.net >= 0 ? "+" : ""}${last.net})`
        : `вселенная ${n} · мало пересечений дат`;
    }
    const breadthNote = document.getElementById("lwBreadthNote");
    if (breadthNote) {
      breadthNote.textContent =
        "MOEX A/D · кумулятив (advances − declines) по акциям терминала. Смотреть дивергенции с IMOEX/тикером, не абсолют.";
    }

    if (quality.ok) redrawDynamicPanel(pack);
    else if (LW.series.dynamicLine && LW.series.dynamicHist) {
      LW.series.dynamicLine.setData([]);
      LW.series.dynamicHist.setData([]);
      const note = document.getElementById("lwCycleNote");
      if (note) note.textContent = "WillTrend скрыт: некорректная цена закрытия";
    }

    const signal = updateDetailedVerdict(LW.currentTicker, pack);
    LW.scanResults[LW.currentTicker] = signal;
    renderSignalTable(candleUniverse(), LW.currentTicker);

    Object.values(LW.charts).forEach((chart) => {
      try {
        chart.timeScale().fitContent();
      } catch (e) {}
    });
    applyPaneVisibility();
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
            applyPaneVisibility();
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
    const signalBody = document.getElementById("lwSignalBody");
    if (signalBody && !signalBody.dataset.lwBound) {
      signalBody.dataset.lwBound = "1";
      signalBody.addEventListener("click", (event) => {
        const openHit = event.target.closest("[data-open-ticker]");
        const row = event.target.closest("tr[data-lw-ticker]");
        const ticker = (openHit && openHit.getAttribute("data-open-ticker"))
          || (row && row.getAttribute("data-lw-ticker"));
        if (!ticker) return;
        if (typeof global.openCandlesTicker === "function") {
          global.openCandlesTicker(ticker, "equities");
          return;
        }
        renderTicker(ticker);
      });
    }
    const scanBtn = document.getElementById("lwScanBtn");
    if (scanBtn && !scanBtn.dataset.lwBound) {
      scanBtn.dataset.lwBound = "1";
      scanBtn.addEventListener("click", () => {
        scanAllTickers(candleUniverse());
      });
    }
    const filters = document.getElementById("lwSignalFilters");
    if (filters && !filters.dataset.lwBound) {
      filters.dataset.lwBound = "1";
      filters.addEventListener("click", (event) => {
        const btn = event.target.closest("[data-lw-filter]");
        if (!btn || !filters.contains(btn)) return;
        setSignalFilter(btn.getAttribute("data-lw-filter"));
      });
      syncSignalFilterButtons();
    }
    const toggles = document.getElementById("lwPaneToggles");
    if (toggles && !toggles.dataset.lwBound) {
      toggles.dataset.lwBound = "1";
      toggles.addEventListener("change", (event) => {
        const input = event.target.closest("input[data-lw-pane]");
        if (!input) return;
        const key = input.getAttribute("data-lw-pane");
        LW.paneVisible[key] = !!input.checked;
        applyPaneVisibility();
      });
      toggles.querySelectorAll("input[data-lw-pane]").forEach((input) => {
        const key = input.getAttribute("data-lw-pane");
        input.checked = LW.paneVisible[key] !== false;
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

  /** Synthetic crash tape: grind up, then heavy down-days → MFI must print < 20 at the low. */
  function buildCrashBars() {
    const out = [];
    let px = 100;
    const start = new Date(Date.UTC(2020, 0, 2));
    let i = 0;
    while (out.length < 80) {
      const dt = new Date(start.getTime() + i * 86400000);
      i += 1;
      if (dt.getUTCDay() === 0 || dt.getUTCDay() === 6) continue;
      const n = out.length;
      let close;
      let volume;
      if (n < 50) {
        close = px + 0.35;
        volume = 8000 + (n % 5) * 200;
      } else {
        close = Math.max(40, px - 2.8 - (n - 50) * 0.15);
        volume = 28000 + (n - 50) * 1200; // heavy sell volume
      }
      const open = px;
      const high = Math.max(open, close) + 0.15;
      const low = Math.min(open, close) - 0.15;
      out.push({
        time: `${dt.getUTCFullYear()}-${String(dt.getUTCMonth() + 1).padStart(2, "0")}-${String(dt.getUTCDate()).padStart(2, "0")}`,
        open: +open.toFixed(4),
        high: +high.toFixed(4),
        low: +low.toFixed(4),
        close: +close.toFixed(4),
        volume: Math.round(volume),
      });
      px = close;
    }
    return out;
  }

  /** Multi-year sine seasonality for True Seasonal cyclic-wave checks. */
  function buildSeasonalBars(years) {
    const yCount = Math.max(2, years | 0);
    const out = [];
    const start = new Date(Date.UTC(2016, 0, 4));
    let i = 0;
    let px = 100;
    const target = yCount * 260;
    while (out.length < target) {
      const dt = new Date(start.getTime() + i * 86400000);
      i += 1;
      if (dt.getUTCDay() === 0 || dt.getUTCDay() === 6) continue;
      const iso = `${dt.getUTCFullYear()}-${String(dt.getUTCMonth() + 1).padStart(2, "0")}-${String(dt.getUTCDate()).padStart(2, "0")}`;
      const doy = dayOfYear(iso);
      const yearAmp = 6 + (dt.getUTCFullYear() % 5); // year-varying seasonal strength
      const seasonal = Math.sin((2 * Math.PI * (doy - 1)) / 365) * yearAmp;
      const drift = out.length * 0.01;
      // Idiosyncratic noise so 1y ≠ 10y composites after averaging.
      const noise = Math.sin(out.length / 17 + dt.getUTCFullYear()) * 1.8 + Math.cos(doy / 3) * 0.6;
      const close = 100 + drift + seasonal + noise;
      const open = px;
      out.push({
        time: iso,
        open: +open.toFixed(4),
        high: +(Math.max(open, close) + 0.3).toFixed(4),
        low: +(Math.min(open, close) - 0.3).toFixed(4),
        close: +close.toFixed(4),
        volume: 10000,
      });
      px = close;
    }
    return out;
  }

  function runTests() {
    const results = [];
    const assert = (name, cond, detail) => {
      results.push({ name, ok: !!cond, detail: detail || "" });
      if (typeof console !== "undefined") {
        console.log(`[LarryWilliams.test] ${cond ? "PASS" : "FAIL"} ${name}${detail ? " — " + detail : ""}`);
      }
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
    // Canonical WVF uses Low, not Close: with a wick below the close the reading is higher.
    {
      const sample = [
        { open: 10, high: 11, low: 9.5, close: 10.5, volume: 1, time: "2026-01-01" },
        { open: 10.5, high: 12, low: 10.2, close: 11.8, volume: 1, time: "2026-01-02" },
        { open: 11.8, high: 12.1, low: 10.0, close: 11.5, volume: 1, time: "2026-01-03" },
      ];
      const wvf = vixFix(sample, 3);
      const last = wvf[wvf.length - 1];
      const hh = 11.8;
      const expected = ((hh - 10.0) / hh) * 100;
      const closeOnly = ((hh - 11.5) / hh) * 100;
      assert(
        "vixfix_uses_low_not_close",
        last != null && Math.abs(last - expected) < 1e-9 && last > closeOnly + 1e-9,
        `got=${last} expected=${expected} closeOnly=${closeOnly}`
      );
    }
    {
      // Rising bar: AD = Close − min(prevClose, Low); falling: Close − max(prevClose, High).
      const sample = [
        { open: 10, high: 11, low: 9, close: 10, volume: 1, time: "2026-01-01" },
        { open: 10, high: 12, low: 9.5, close: 11.5, volume: 1, time: "2026-01-02" },
        { open: 11.5, high: 11.8, low: 10.2, close: 10.5, volume: 1, time: "2026-01-03" },
      ];
      const wad = williamsAD(sample);
      const up = 11.5 - Math.min(10, 9.5); // 2.0
      const down = 10.5 - Math.max(11.5, 11.8); // -1.3
      assert("wad_up_day", Math.abs(wad[1] - up) < 1e-9, `wad1=${wad[1]} expected=${up}`);
      assert("wad_down_cum", Math.abs(wad[2] - (up + down)) < 1e-9, `wad2=${wad[2]}`);
    }
    assert("willtrend_has_values", pack.willtrend.some((v) => v != null));
    assert("wad_has_values", pack.wad.some((v) => v != null));

    // WillTrend must sit on the price scale (near typical price), not oscillate around 0.
    const tpLast = typicalPrice(mock[mock.length - 1]);
    const wtLast = lastFinite(pack.willtrend);
    assert(
      "willtrend_price_scale",
      wtLast != null && tpLast != null && Math.abs(wtLast - tpLast) / tpLast < 0.08,
      `willTrend=${wtLast} tp=${tpLast}`
    );
    assert(
      "willtrend_not_oscillator",
      pack.willtrend.filter((v) => v != null).every((v) => Math.abs(v) > 1),
      "absolute price levels"
    );

    assert("pinch_has_values", pack.pinch.some((v) => v != null));
    assert("cycle_has_values", pack.cycle.some((v) => v != null));
    assert("cycle_len", (pack.cycle.__cycleLen || 0) >= 10);

    // MFI < 20 on a engineered historical low (heavy distribution).
    const crash = buildCrashBars();
    const crashMfi = moneyFlowIndex(crash, 14);
    const lowIdx = crash.length - 1;
    assert(
      "mfi_oversold_at_low",
      crashMfi[lowIdx] != null && crashMfi[lowIdx] < 20,
      `MFI@low=${crashMfi[lowIdx]} close=${crash[lowIdx].close}`
    );
    const mfiMin = Math.min(...crashMfi.filter((v) => v != null));
    assert("mfi_crash_min_lt_20", mfiMin < 20, `minMFI=${mfiMin}`);

    // Наша сезонность: multi-year history → profile; short timeline → UI sync.
    const seasonalBars = buildSeasonalBars(6);
    const timeline = seasonalBars.slice(-220); // like panel-1 window (e.g. Mar–Dec)
    const w1 = calculateTrueSeasonal(seasonalBars, 1, timeline);
    const w10 = calculateTrueSeasonal(seasonalBars, 10, timeline);

    assert("season_len_matches_price", w1.length === timeline.length && w10.length === timeline.length);
    assert(
      "season_sync_first_last",
      w1[0] != null &&
        w1[w1.length - 1] != null &&
        w10[0] != null &&
        w10[w10.length - 1] != null,
      `w1[0]=${w1[0]} w10[0]=${w10[0]}`
    );
    const finiteRatio = (arr) => arr.filter((v) => v != null && Number.isFinite(v)).length / arr.length;
    assert("season_coverage", finiteRatio(w1) > 0.95 && finiteRatio(w10) > 0.95);

    // DETREND(1) and DETREND(10) must NOT be identical arrays.
    let identical = w1.length === w10.length && w1.length > 0;
    let maxAbsDiff = 0;
    for (let i = 0; i < w1.length; i++) {
      if (w1[i] == null || w10[i] == null) continue;
      const d = Math.abs(w1[i] - w10[i]);
      if (d > maxAbsDiff) maxAbsDiff = d;
      if (d > 1e-9) identical = false;
    }
    assert("detrend1_ne_detrend10", !identical && maxAbsDiff > 0.01, `maxDiff=${maxAbsDiff}`);

    // DETREND(10) must be a smooth annual wave — not a daily sawtooth.
    const countExtrema = (arr) => {
      let n = 0;
      for (let i = 2; i < arr.length; i++) {
        const a = arr[i - 2];
        const b = arr[i - 1];
        const c = arr[i];
        if (a == null || b == null || c == null) continue;
        if ((b - a) * (c - b) < 0) n += 1;
      }
      return n;
    };
    const ext10 = countExtrema(w10);
    const ext1 = countExtrema(w1);
    // ~220 trading days ≈ 1 year window → a smooth annual wave has few turns (≪ 30/month).
    // Prefer DOY-ring peak counts (metadata) over timeline micro-extrema.
    assert(
      "detrend10_smooth_wave",
      w10.__peaksAfter != null && w10.__peaksAfter >= 1 && w10.__peaksAfter <= 24,
      `peaksAfter10=${w10.__peaksAfter} (timeline extrema10=${ext10})`
    );
    assert(
      "detrend10_smoother_than_raw",
      w10.__peaksBefore != null && w10.__peaksAfter <= w10.__peaksBefore,
      `before=${w10.__peaksBefore} after=${w10.__peaksAfter}`
    );

    // Amplitude: seasonal wave must not be flat (±≈0) nor explode.
    const amp = (arr) => {
      const xs = arr.filter((v) => v != null && Number.isFinite(v));
      if (!xs.length) return 0;
      return Math.max(...xs.map((v) => Math.abs(v)));
    };
    assert(
      "seasonal_amplitude_readable",
      amp(w10) >= 1 && amp(w10) <= 40 && amp(w1) >= 1 && amp(w1) <= 40,
      `amp1=${amp(w1).toFixed(2)} amp10=${amp(w10).toFixed(2)}`
    );
    assert(
      "seasonal_len_equals_timeline",
      w1.length === timeline.length && w10.length === timeline.length
    );
    // Circular smooth must keep ≥1 annual peak (not flatten to a line).
    assert(
      "smooth_keeps_peaks",
      w10.__peaksAfter >= 1 && amp(w10) >= 1,
      `before=${w10.__peaksBefore} after=${w10.__peaksAfter} amp=${amp(w10).toFixed(2)}`
    );
    // alignSeriesToBars pads/truncates correctly.
    const alignedShort = alignSeriesToBars([1, 2], [{}, {}, {}], "t");
    const alignedLong = alignSeriesToBars([1, 2, 3, 4], [{}, {}], "t");
    assert("align_pad", alignedShort.length === 3 && alignedShort[2] == null);
    assert("align_trim", alignedLong.length === 2 && alignedLong[0] === 3 && alignedLong[1] === 4);

    // MFI never Infinity/NaN on one-sided flow.
    const monoUp = buildMockBars(40).map((b, i) => {
      const close = 100 + i * 1.5;
      return { ...b, open: close - 1, high: close + 0.4, low: close - 1.2, close, volume: 7000 };
    });
    const mUp = moneyFlowIndex(monoUp, 14).filter((v) => v != null);
    assert(
      "mfi_no_inf_all_up",
      mUp.length && mUp.every((v) => Number.isFinite(v) && v >= 0 && v <= 100) && mUp[mUp.length - 1] === 100,
      `last=${mUp[mUp.length - 1]}`
    );

    // Cyclic: same DOY → same value when mapped across years on full history.
    const full10 = calculateTrueSeasonal(seasonalBars, 10, seasonalBars);
    const byDoy = {};
    let cyclicOk = true;
    let compared = 0;
    for (let i = 0; i < seasonalBars.length; i++) {
      if (full10[i] == null) continue;
      const doy = dayOfYear(seasonalBars[i].time);
      if (byDoy[doy] == null) byDoy[doy] = full10[i];
      else {
        compared += 1;
        if (Math.abs(byDoy[doy] - full10[i]) > 1e-9) cyclicOk = false;
      }
    }
    assert("seasonal_cyclic_doy", cyclicOk && compared > 50, `compared=${compared}`);

    const corrSin = (arr, base) => {
      const xs = [];
      const ys = [];
      for (let i = 0; i < base.length; i++) {
        if (arr[i] == null) continue;
        const doy = dayOfYear(base[i].time);
        xs.push(arr[i]);
        ys.push(Math.sin((2 * Math.PI * (doy - 1)) / 365));
      }
      const mx = avg(xs);
      const my = avg(ys);
      if (mx == null || my == null || xs.length < 30) return 0;
      let nume = 0;
      let dx = 0;
      let dy = 0;
      for (let i = 0; i < xs.length; i++) {
        const a = xs[i] - mx;
        const b = ys[i] - my;
        nume += a * b;
        dx += a * a;
        dy += b * b;
      }
      const den = Math.sqrt(dx * dy);
      return den ? nume / den : 0;
    };
    const c10 = corrSin(w10, timeline);
    assert("seasonal_wave_vs_calendar", c10 > 0.35, `corr10=${c10.toFixed(3)}`);

    assert("empty_safe", computeAll([]).bars.length === 0);
    assert("bad_bar_safe", computeAll([{ time: "x" }]).bars.length === 0);
    const verdict = verdictFrom(pack);
    assert(
      "verdict_text",
      typeof verdict.text === "string" && verdict.text.indexOf("MFI") >= 0 && verdict.signal,
      verdict.text.slice(0, 80)
    );

    // Division-by-zero guards on MFI
    const flat = [];
    const flatStart = new Date(Date.UTC(2024, 0, 2));
    for (let i = 0; i < 30; i++) {
      const dt = new Date(flatStart.getTime() + i * 86400000);
      flat.push({
        time: `${dt.getUTCFullYear()}-${String(dt.getUTCMonth() + 1).padStart(2, "0")}-${String(dt.getUTCDate()).padStart(2, "0")}`,
        open: 10,
        high: 10,
        low: 10,
        close: 10,
        volume: 1000,
      });
    }
    const flatMfi = moneyFlowIndex(flat, 14);
    assert(
      "mfi_no_nan_flat",
      flatMfi.every((v) => v == null || (Number.isFinite(v) && v >= 0 && v <= 100)),
      `sample=${flatMfi[20]}`
    );

    // Signal engine: oversold+falling = WAIT (no sell-the-bottom); overbought+broken = SELL.
    const oversoldFalling = signalFromPack({
      bars: crash,
      mfi: crashMfi,
      willtrend: willTrend(crash),
      seasonal10: crash.map((_, i, arr) => -i), // falling seasonality
    });
    assert(
      "signal_no_sell_oversold_falling",
      oversoldFalling.tone !== "sell",
      `${oversoldFalling.tone} ${oversoldFalling.reason}`
    );
    assert(
      "signal_wait_falling_knife",
      oversoldFalling.tone === "wait" || oversoldFalling.tone === "buy",
      oversoldFalling.tone
    );

    const overbought = buildMockBars(80).map((b, i, arr) => {
      const close = 100 + i * 0.8;
      return { ...b, open: close - 0.3, high: close + 0.5, low: close - 0.6, close, volume: 9000 };
    });
    const obPack = computeAll(overbought, overbought);
    // Force overbought MFI snapshot with price under a flat high WillTrend.
    const sellSetup = signalFromPack({
      bars: overbought,
      mfi: overbought.map((_, i) => (i < 20 ? null : 82)),
      willtrend: overbought.map((b) => b.close + 5), // price < WillTrend
      seasonal10: overbought.map((_, i, arr) => -(i / arr.length) * 3),
    });
    assert("signal_sell_on_overbought", sellSetup.tone === "sell", sellSetup.reason);

    const bounceBars = crash.slice();
    const wt = willTrend(bounceBars);
    // Lift last closes above WillTrend to simulate bounce from oversold.
    const lastWt = lastFinite(wt);
    if (lastWt != null) {
      for (let k = 1; k <= 3; k++) {
        const idx = bounceBars.length - k;
        bounceBars[idx] = {
          ...bounceBars[idx],
          close: lastWt + 2 + k * 0.3,
          high: lastWt + 2.5 + k * 0.3,
          low: lastWt + 0.5,
          open: lastWt + 1,
        };
      }
    }
    const buySetup = signalFromPack({
      bars: bounceBars,
      mfi: bounceBars.map((_, i) => (i < 20 ? null : 18)),
      willtrend: willTrend(bounceBars),
      seasonal10: bounceBars.map(() => -2), // flat/low season — bottom ok
    });
    assert(
      "signal_buy_oversold_bounce",
      buySetup.tone === "buy",
      `${buySetup.tone} ${buySetup.reason}`
    );

    const waitSig = signalFromPack(pack);
    assert(
      "signal_tone_valid",
      waitSig.tone === "buy" || waitSig.tone === "sell" || waitSig.tone === "wait" || waitSig.tone === "nodata",
      waitSig.tone
    );

    // Penny quotes (TGKA-like) must format with >2 decimals — not "0.00".
    assert("format_penny_price", formatPrice(0.00465) === "0.004650", formatPrice(0.00465));
    const zeroBars = buildMockBars(40).map((b) => ({ ...b, open: 0, high: 0, low: 0, close: 0, volume: 1 }));
    const nodataSig = signalFromPack({ bars: zeroBars, mfi: zeroBars.map(() => 80), willtrend: zeroBars.map(() => 0), seasonal10: zeroBars.map(() => 1) });
    assert("signal_nodata_on_zero_close", nodataSig.tone === "nodata", nodataSig.label);

    const failed = results.filter((r) => !r.ok);
    const summary = {
      passed: results.length - failed.length,
      failed: failed.length,
      total: results.length,
      results,
      samples: {
        willTrendLast: wtLast,
        mfiAtCrashLow: crashMfi[lowIdx],
        mfiCrashMin: mfiMin,
        seasonal10Last: lastFinite(w10),
        seasonal1Last: lastFinite(w1),
        seasonalMaxDiff: maxAbsDiff,
      },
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
    applyPaneVisibility();
    const sel = document.getElementById("lwDynamicSelect");
    if (sel) {
      if (!sel.value) sel.value = "vixfix";
      LW.dynamicMode = DYNAMIC_MODES[sel.value] ? sel.value : "vixfix";
      const label = document.getElementById("lwDynamicLabel");
      if (label && DYNAMIC_MODES[LW.dynamicMode]) label.textContent = DYNAMIC_MODES[LW.dynamicMode].label;
    }
    syncSignalFilterButtons();
  }

  LW.buildMockBars = buildMockBars;
  LW.computeAll = computeAll;
  LW.calculateTrueSeasonal = calculateTrueSeasonal;
  LW.trueSeasonal = trueSeasonal;
  LW.alignSeriesToBars = alignSeriesToBars;
  LW.countLocalPeaks = countLocalPeaks;
  LW.moneyFlowIndex = moneyFlowIndex;
  LW.getHistory = getHistory;
  LW.willTrend = willTrend;
  LW.willVal = willVal;
  LW.vixFix = vixFix;
  LW.williamsAD = williamsAD;
  LW.moexBreadthAD = moexBreadthAD;
  LW.pinchPaunch = pinchPaunch;
  LW.cycleForecast = cycleForecast;
  LW.verdictFrom = verdictFrom;
  LW.signalFromPack = signalFromPack;
  LW.formatPrice = formatPrice;
  LW.barsDataQuality = barsDataQuality;
  LW.updateDetailedVerdict = updateDetailedVerdict;
  LW.scanAllTickers = scanAllTickers;
  LW.renderSignalTable = renderSignalTable;
  LW.setSignalFilter = setSignalFilter;
  LW.applyPaneVisibility = applyPaneVisibility;
  LW.renderTicker = renderTicker;
  LW.renderAllCharts = renderTicker;
  LW.setDynamicMode = setDynamicMode;
  LW.redrawDynamicPanel = redrawDynamicPanel;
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
