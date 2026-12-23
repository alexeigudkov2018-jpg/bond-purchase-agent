/* Стратегия Мартина Принга: KST + Money Flow + Diffusion на IMOEX.
   Веса 0.55 / 0.20 / 0.25 зафиксированы и на клиенте не подбираются заново. */
(function () {
  "use strict";

  var LOCKED = { w_kst: 0.55, w_mf: 0.20, w_diff: 0.25 };

  function num(v) {
    // Number(null) === 0, поэтому пустые точки ряда нельзя пропускать через Number().
    if (v == null || v === "") return null;
    const n = Number(v);
    return Number.isFinite(n) ? n : null;
  }

  function fmt(v, digits) {
    const n = num(v);
    if (n == null) return "—";
    return n.toFixed(digits == null ? 2 : digits);
  }

  function pct(v) {
    const n = num(v);
    if (n == null) return "—";
    return (n * 100).toFixed(1) + "%";
  }

  function escapeHtml(s) {
    return String(s == null ? "" : s)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;");
  }

  function sma(values, window) {
    const out = new Array(values.length).fill(null);
    let sum = 0;
    let count = 0;
    for (let i = 0; i < values.length; i++) {
      const v = values[i];
      if (v != null) {
        sum += v;
        count += 1;
      }
      if (i >= window) {
        const old = values[i - window];
        if (old != null) {
          sum -= old;
          count -= 1;
        }
      }
      if (i >= window - 1 && count === window) out[i] = sum / window;
    }
    return out;
  }

  function roc(values, window) {
    const out = new Array(values.length).fill(null);
    for (let i = window; i < values.length; i++) {
      const prev = values[i - window];
      if (values[i] != null && prev) out[i] = (values[i] / prev - 1) * 100;
    }
    return out;
  }

  function sign(v) {
    if (v == null || Number.isNaN(v)) return null;
    if (v > 0) return 1;
    if (v < 0) return -1;
    return 0;
  }

  function clip(v, lo, hi) {
    return Math.max(lo, Math.min(hi, v));
  }

  function lastFinite(values) {
    for (let i = values.length - 1; i >= 0; i--) {
      if (values[i] != null && Number.isFinite(values[i])) return { i: i, v: values[i] };
    }
    return null;
  }

  function filledCount(values) {
    let n = 0;
    (values || []).forEach(function (v) { if (v != null && Number.isFinite(Number(v))) n += 1; });
    return n;
  }

  function ffill(values) {
    const out = values.slice();
    let last = null;
    for (let i = 0; i < out.length; i++) {
      if (out[i] != null) last = out[i];
      else if (last != null) out[i] = last;
    }
    return out;
  }

  function kstOf(close, rocLens, smaLens, signalN) {
    let kst = new Array(close.length).fill(0);
    let ready = new Array(close.length).fill(true);
    rocLens.forEach(function (rocN, idx) {
      const part = sma(roc(close, rocN), smaLens[idx]);
      for (let i = 0; i < close.length; i++) {
        if (part[i] == null) ready[i] = false;
        else kst[i] += part[i] * (idx + 1);
      }
    });
    for (let i = 0; i < kst.length; i++) if (!ready[i]) kst[i] = null;
    return { kst: kst, signal: sma(kst, signalN) };
  }

  function compute(inputs, params) {
    const dates = inputs.dates || [];
    const close = (inputs.imoex || []).map(num);
    const rateName = params.rate || "ruonia";
    const rate = ((inputs.rates || {})[rateName] || []).map(num);
    const warnings = [];
    if (rate.filter(function (v) { return v != null; }).length < 60) {
      warnings.push("Прокси-ставка «" + rateName + "» короче 60 точек — пересчёт невозможен.");
      return { warnings: warnings };
    }
    const kstPack = kstOf(close, params.kstRoc, params.kstSma, params.kstSignal);
    const kst = kstPack.kst;
    const kstSignal = kstPack.signal;

    const mf = close.map(function (px, i) {
      return px != null && rate[i] ? px / rate[i] : null;
    });
    const momMf = sma(roc(mf, params.mfRoc), params.mfSma);
    const momPx = sma(roc(close, params.mfRoc), params.mfSma);

    const tickers = params.tickers;
    const flags = [];
    tickers.forEach(function (ticker) {
      const raw = ffill(((inputs.basket || {})[ticker] || []).map(num));
      if (raw.filter(function (v) { return v != null; }).length < params.diffSma + 5) {
        warnings.push(ticker + ": мало цен для SMA(" + params.diffSma + ")");
        return;
      }
      const ma = sma(raw, params.diffSma);
      flags.push(raw.map(function (px, i) {
        if (px == null || ma[i] == null) return null;
        return px > ma[i] ? 1 : 0;
      }));
    });
    const rawDiff = close.map(function (_, i) {
      let sum = 0;
      let count = 0;
      flags.forEach(function (flag) {
        if (flag[i] != null) {
          sum += flag[i];
          count += 1;
        }
      });
      return count ? (sum / count) * 100 : null;
    });
    const diffusion = sma(rawDiff, params.diffSmooth);

    const kstSig = kst.map(function (v, i) {
      if (v == null || kstSignal[i] == null) return null;
      return sign(v - kstSignal[i]);
    });
    const mfSig = momMf.map(function (v, i) {
      if (v == null || momPx[i] == null) return null;
      return v > momPx[i] ? 1 : -1;
    });
    const diffSig = diffusion.map(function (v) {
      return v == null ? null : clip((v - 50) / 50, -1, 1);
    });
    return {
      dates: dates,
      close: close,
      kst: kst,
      kstSignal: kstSignal,
      momMf: momMf,
      momPx: momPx,
      diffusion: diffusion,
      kstSig: kstSig,
      mfSig: mfSig,
      diffSig: diffSig,
      warnings: warnings,
    };
  }

  function lockedWeights(pack) {
    const src = (pack && pack.weights) || LOCKED;
    const w = {
      w_kst: num(src.w_kst),
      w_mf: num(src.w_mf),
      w_diff: num(src.w_diff),
    };
    if (w.w_kst == null || w.w_mf == null || w.w_diff == null) return LOCKED;
    return w;
  }

  function metrics(close, position, dates) {
    // Повтор расчёта scripts/pring_strategy.py::_metrics.
    // Сигнал закрытия исполняется на следующей сессии. Equity считается только
    // по валидным дням, а границы сделок идут по полному held с нулём на первом NaN —
    // так же, как held.fillna(0) в Python. Иначе Win Rate расходится с сохранённым бэктестом.
    function pack(fromDate, toDate) {
      const px = [];
      const sig = [];
      for (let i = 0; i < close.length; i++) {
        if (dates[i] < fromDate || dates[i] > toDate) continue;
        if (position[i] == null || close[i] == null) continue;
        px.push(close[i]);
        sig.push(position[i]);
      }
      const held = [null];
      const ret = [null];
      for (let i = 1; i < px.length; i++) {
        held.push(sig[i - 1]);
        ret.push(px[i - 1] ? px[i] / px[i - 1] - 1 : null);
      }
      const strat = [];
      for (let i = 0; i < px.length; i++) {
        if (held[i] != null && ret[i] != null) strat.push(held[i] * ret[i]);
      }
      if (!strat.length) return { cagr: null, sharpe: null, maxdd: null, win_rate: null, trades: 0, days: 0 };
      let equity = 1;
      let peak = 1;
      let maxdd = 0;
      let sum = 0;
      let sum2 = 0;
      const eq = [];
      strat.forEach(function (value) {
        equity *= 1 + value;
        eq.push(equity);
        peak = Math.max(peak, equity);
        maxdd = Math.min(maxdd, equity / peak - 1);
        sum += value;
        sum2 += value * value;
      });
      const mean = sum / strat.length;
      const variance = Math.max(0, sum2 / strat.length - mean * mean);
      const sharpe = variance > 0 ? (mean / Math.sqrt(variance)) * Math.sqrt(252) : 0;
      const years = Math.max(strat.length / 252, 1e-9);
      const cagr = equity > 0 ? Math.pow(equity, 1 / years) - 1 : -1;
      const posVals = held.map(function (value) { return value == null ? 0 : value; });
      const trades = [];
      let prev = 0;
      let startI = null;
      for (let i = 0; i < posVals.length; i++) {
        const pos = posVals[i];
        if (pos !== prev) {
          if (prev !== 0 && startI != null) {
            const startEq = startI > 0 ? eq[startI - 1] : 1;
            trades.push(eq[i - 1] / startEq - 1);
          }
          startI = pos !== 0 ? i : null;
          prev = pos;
        }
      }
      if (prev !== 0 && startI != null) {
        const startEq = startI > 0 ? eq[startI - 1] : 1;
        trades.push(eq[eq.length - 1] / startEq - 1);
      }
      const wins = trades.filter(function (x) { return x > 0; }).length;
      return {
        cagr: cagr,
        sharpe: sharpe,
        maxdd: maxdd,
        win_rate: trades.length ? wins / trades.length : null,
        trades: trades.length,
        days: strat.length,
      };
    }
    return {
      in_sample: pack("2015-01-01", "2020-12-31"),
      out_of_sample: pack("2021-01-01", "2026-12-31"),
    };
  }

  function positions(model, weights, threshold) {
    return model.kstSig.map(function (k, i) {
      if (k == null || model.mfSig[i] == null || model.diffSig[i] == null) return null;
      const score = weights.w_kst * k + weights.w_mf * model.mfSig[i] + weights.w_diff * model.diffSig[i];
        if (score > threshold) return 1;
        if (score < -threshold) return -1;
      return 0;
    });
  }

  function latest(model, weights, threshold) {
    let i = model.close.length - 1;
    while (i >= 0 && (model.kstSig[i] == null || model.mfSig[i] == null || model.diffSig[i] == null)) i -= 1;
    if (i < 0) return null;
    const score = weights.w_kst * model.kstSig[i] + weights.w_mf * model.mfSig[i] + weights.w_diff * model.diffSig[i];
    let signal = "NEUTRAL";
    if (score > threshold) signal = "LONG";
    else if (score < -threshold) signal = "SHORT";
    return {
      as_of: model.dates[i],
      price: model.close[i],
      score: score,
      signal: signal,
      kst: model.kst[i],
      kst_signal: model.kstSignal[i],
      diffusion: model.diffusion[i],
      mf_regime: model.mfSig[i] > 0 ? "бычий" : "медвежий",
    };
  }

  function path(xs, ys, x0, y0, x1, y1, lo, hi) {
    let d = "";
    for (let i = 0; i < xs.length; i++) {
      if (ys[i] == null) continue;
      const x = x0 + ((x1 - x0) * i) / Math.max(1, xs.length - 1);
      const y = y0 + ((hi - ys[i]) / (hi - lo)) * (y1 - y0);
      d += (d ? "L" : "M") + x.toFixed(1) + " " + y.toFixed(1);
    }
    return d;
  }

  function chart(title, dates, series, opts) {
    opts = opts || {};
    const w = 920;
    const h = 220;
    const pad = { l: 46, r: 12, t: 22, b: 22 };
    const vals = [];
    series.forEach(function (s) {
      s.values.forEach(function (v) { if (v != null) vals.push(v); });
    });
    (opts.hlines || []).forEach(function (line) { vals.push(line.value); });
    if (!vals.length) return "<p class=\"hint\">" + escapeHtml(title) + ": нет точек.</p>";
    let lo = Math.min.apply(null, vals);
    let hi = Math.max.apply(null, vals);
    if (lo === hi) { lo -= 1; hi += 1; }
    const span = hi - lo;
    lo -= span * 0.06;
    hi += span * 0.06;
    const lines = series.map(function (s) {
      return '<path d="' + path(dates, s.values, pad.l, pad.t, w - pad.r, h - pad.b, lo, hi) + '" fill="none" stroke="' + s.color + '" stroke-width="' + (s.width || 1.6) + '" stroke-dasharray="' + (s.dash || "") + '"/>';
    }).join("");
    const guides = (opts.hlines || []).map(function (line) {
      const y = pad.t + ((hi - line.value) / (hi - lo)) * (h - pad.t - pad.b);
      return '<line x1="' + pad.l + '" x2="' + (w - pad.r) + '" y1="' + y.toFixed(1) + '" y2="' + y.toFixed(1) +
        '" stroke="' + (line.color || "#8a8170") + '" stroke-dasharray="' + (line.dash || "4 3") + '" stroke-width="1"/>';
    }).join("");
    const yTicks = [hi, (hi + lo) / 2, lo].map(function (v) {
      const y = pad.t + ((hi - v) / (hi - lo)) * (h - pad.t - pad.b);
      return '<text x="4" y="' + (y + 3) + '" class="is-symbol-axis">' + v.toFixed(1) + "</text>";
    }).join("");
    const legend = series.map(function (s) {
      return '<span style="color:' + s.color + '">' + escapeHtml(s.name) + "</span>";
    }).join(" · ");
    return (
      '<div><div class="hint"><b>' + escapeHtml(title) + "</b> · " + legend + "</div>" +
      '<svg class="is-pring-svg" viewBox="0 0 ' + w + " " + h + '" role="img" aria-label="' + escapeHtml(title) + '">' +
      yTicks + guides + lines +
      '<text x="' + pad.l + '" y="' + (h - 6) + '" class="is-symbol-axis">' + escapeHtml(dates[0] || "") + "</text>" +
      '<text x="' + (w - pad.r - 72) + '" y="' + (h - 6) + '" class="is-symbol-axis">' + escapeHtml(dates[dates.length - 1] || "") + "</text>" +
      "</svg></div>"
    );
  }

  function metricRows(label, m) {
    if (!m) {
      return "<tr><td>" + escapeHtml(label) + "</td><td colspan=\"5\">метрики не найдены</td></tr>";
    }
    return (
      "<tr><td>" + escapeHtml(label) + "</td><td>" + pct(m.cagr) + "</td><td>" + fmt(m.sharpe, 3) +
      "</td><td>" + pct(m.maxdd) + "</td><td>" + pct(m.win_rate) + "</td><td>" + (m.trades == null ? "—" : m.trades) + "</td></tr>"
    );
  }

  function seriesOr(inputs, key) {
    return (((inputs.extras || {})[key]) || []).map(num);
  }

  function pickSeries(candidates) {
    for (let i = 0; i < candidates.length; i++) {
      if (filledCount(candidates[i].values) >= 60) return candidates[i];
    }
    return candidates[candidates.length - 1];
  }

  function localMax(values, i, lookback) {
    if (values[i] == null) return false;
    const start = Math.max(0, i - lookback + 1);
    for (let j = start; j < i; j++) {
      if (values[j] != null && values[j] > values[i]) return false;
    }
    return true;
  }

  function confidenceModel(inputs, model, extra) {
    const notes = [];
    const risk = pickSeries([
      { id: extra.crRisk, values: extra.crRisk === "IMOEX" ? model.close : seriesOr(inputs, extra.crRisk.toLowerCase()) },
      { id: "IMOEX", values: model.close },
    ]);
    if (risk.id !== extra.crRisk) notes.push("Рискованный ряд " + extra.crRisk + " недоступен, взят " + risk.id + ".");
    const yieldInv = seriesOr(inputs, "ofz10y").map(function (v) { return v ? 1 / v : null; });
    const safe = pickSeries([
      { id: extra.crSafe, values: extra.crSafe === "YIELD" ? yieldInv : seriesOr(inputs, extra.crSafe.toLowerCase()) },
      { id: "RGBI", values: seriesOr(inputs, "rgbi") },
      { id: "RGBITR", values: seriesOr(inputs, "rgbitr") },
      { id: "YIELD", values: yieldInv },
    ]);
    if (filledCount(safe.values) < 60) notes.push("RGBI и запасные ряды ОФЗ недоступны.");
    else if (safe.id !== extra.crSafe) notes.push("Безопасный ряд " + extra.crSafe + " недоступен, взят " + safe.id + ".");
    const ratio = risk.values.map(function (px, i) {
      return px != null && safe.values[i] ? px / safe.values[i] : null;
    });
    const ratioRoc = roc(ratio, extra.crRoc);
    const ratioSma = sma(ratio, extra.crSma);
    const signal = ratio.map(function (v, i) {
      if (v == null || ratioSma[i] == null || ratioRoc[i] == null) return null;
      return v > ratioSma[i] && ratioRoc[i] > 0 ? 1 : -1;
    });
    const last = lastFinite(ratio);
    let divergence = "";
    if (last) {
      const i = last.i;
      if (localMax(model.close, i, extra.crLook) && !localMax(ratio, i, extra.crLook)) {
        divergence = "Дивергенция: IMOEX обновил локальный максимум за " + extra.crLook +
          " сессий, а Confidence Ratio этот максимум не подтвердил.";
      }
    }
    const lastSig = lastFinite(signal);
    return {
      ratio: ratio,
      roc: ratioRoc,
      sma: ratioSma,
      signal: signal,
      notes: notes,
      divergence: divergence,
      risk: risk.id,
      safe: safe.id,
      regime: lastSig && lastSig.v > 0 ? "Risk-On" : "Risk-Off",
    };
  }

  function bottomFisherModel(inputs, model, extra) {
    const notes = [];
    const spring = new Array(model.close.length).fill(0);
    const winter = new Array(model.close.length).fill(0);
    const total = new Array(model.close.length).fill(0);
    extra.tickers.forEach(function (ticker) {
      const raw = ((inputs.basket || {})[ticker] || []).map(num);
      if (filledCount(raw) < 60) {
        notes.push(ticker + ": мало цен для Bottom Fisher");
        return;
      }
      const pack = kstOf(raw, extra.bfRoc, extra.bfSma, extra.bfSignal);
      for (let i = 1; i < raw.length; i++) {
        if (pack.kst[i] == null || pack.signal[i] == null || pack.kst[i - 1] == null) continue;
        total[i] += 1;
        if (pack.kst[i] > pack.signal[i] && pack.kst[i] > pack.kst[i - 1]) spring[i] += 1;
        if (pack.kst[i] < pack.signal[i] && pack.kst[i] < pack.kst[i - 1]) winter[i] += 1;
      }
    });
    const raw = total.map(function (n, i) {
      return n ? ((winter[i] - spring[i]) / n) * 100 : null;
    });
    // Шкала инвертируется: много «зимних» бумаг даёт отрицательное значение.
    const fisher = raw.map(function (v) { return v == null ? null : -v; });
    const fisherSma = sma(fisher, extra.bfSmooth);
    const last = lastFinite(fisher);
    let buy = "нет сигнала покупки";
    if (last && last.i > 0 && fisher[last.i - 1] != null) {
      const turnedUp = fisher[last.i] < extra.bfBuy && fisher[last.i] > fisher[last.i - 1];
      const crossUp = fisherSma[last.i] != null && fisherSma[last.i - 1] != null &&
        fisher[last.i - 1] < fisherSma[last.i - 1] && fisher[last.i] >= fisherSma[last.i];
      if (turnedUp || (fisher[last.i] < extra.bfBuy && crossUp) || crossUp && fisher[last.i] < extra.bfBuy) {
        buy = "сигнал покупки Bottom Fisher";
      } else if (crossUp) {
        buy = "пересечение SMA снизу вверх";
      }
    }
    return { fisher: fisher, sma: fisherSma, notes: notes, buy: buy, last: last ? last.v : null };
  }

  function weeklyLast(dates, values) {
    const outD = [];
    const outV = [];
    let prevWeek = "";
    for (let i = 0; i < dates.length; i++) {
      if (values[i] == null) continue;
      const dt = new Date(dates[i] + "T00:00:00Z");
      const week = dt.getUTCFullYear() + "-" + String(Math.ceil((((dt - Date.UTC(dt.getUTCFullYear(), 0, 1)) / 86400000) + 1) / 7));
      if (week !== prevWeek) {
        outD.push(dates[i]);
        outV.push(values[i]);
        prevWeek = week;
      } else {
        outD[outD.length - 1] = dates[i];
        outV[outV.length - 1] = values[i];
      }
    }
    return { dates: outD, values: outV };
  }

  function swingPoints(values, kind) {
    const pts = [];
    for (let i = 2; i < values.length - 2; i++) {
      if (values[i] == null) continue;
      const win = [values[i - 2], values[i - 1], values[i], values[i + 1], values[i + 2]];
      if (win.some(function (v) { return v == null; })) continue;
      if (kind === "low" && values[i] <= Math.min.apply(null, win)) pts.push({ i: i, v: values[i] });
      if (kind === "high" && values[i] >= Math.max.apply(null, win)) pts.push({ i: i, v: values[i] });
    }
    return pts;
  }

  function doublePattern(yields) {
    const lows = swingPoints(yields, "low");
    const highs = swingPoints(yields, "high");
    if (lows.length >= 2) {
      const a = lows[lows.length - 2];
      const b = lows[lows.length - 1];
      const mid = Math.max(a.v, b.v);
      if (mid && Math.abs(a.v - b.v) / mid <= 0.05) {
        let neck = null;
        for (let i = a.i; i <= b.i; i++) if (yields[i] != null) neck = neck == null ? yields[i] : Math.max(neck, yields[i]);
        const last = lastFinite(yields);
        if (neck != null && last && last.i > b.i && last.v > neck) return "двойное дно доходности, шея пробита вверх";
        return "двойное дно доходности, шея ещё не пробита";
      }
    }
    if (highs.length >= 2) {
      const a = highs[highs.length - 2];
      const b = highs[highs.length - 1];
      const mid = Math.max(a.v, b.v);
      if (mid && Math.abs(a.v - b.v) / mid <= 0.05) {
        let neck = null;
        for (let i = a.i; i <= b.i; i++) if (yields[i] != null) neck = neck == null ? yields[i] : Math.min(neck, yields[i]);
        const last = lastFinite(yields);
        if (neck != null && last && last.i > b.i && last.v < neck) return "двойная вершина доходности, шея пробита вниз";
        return "двойная вершина доходности, шея ещё не пробита";
      }
    }
    return "двойное дно/вершина не выделены";
  }

  function yieldModel(inputs, model, extra) {
    const notes = [];
    let yields = seriesOr(inputs, "ofz10y");
    let source = "ОФЗ 10Y";
    if (filledCount(yields) < 60) {
      const rgbi = seriesOr(inputs, "rgbi");
      if (filledCount(rgbi) >= 60) {
        yields = rgbi.map(function (v) { return v ? 10000 / v : null; });
        source = "инверсия RGBI";
        notes.push("Доходности 10Y нет, взят инвертированный RGBI.");
      } else {
        notes.push("Нет доходности ОФЗ 10Y и нет RGBI.");
      }
    }
    let mom;
    let chartYield = yields;
    let chartDates = model.dates;
    if (extra.ymWeekly) {
      const week = weeklyLast(model.dates, yields);
      const weekRoc = roc(week.values, extra.ymRocW);
      mom = model.dates.map(function () { return null; });
      let w = 0;
      for (let i = 0; i < model.dates.length; i++) {
        while (w < week.dates.length && week.dates[w] < model.dates[i]) w += 1;
        if (w < week.dates.length && week.dates[w] === model.dates[i]) mom[i] = weekRoc[w];
        else if (w > 0) mom[i] = weekRoc[w - 1];
      }
    } else {
      mom = roc(yields, extra.ymRocD);
    }
    let signal = 0;
    let label = "нейтрально";
    const last = lastFinite(mom);
    if (last && last.i > 0 && mom[last.i - 1] != null) {
      if (mom[last.i - 1] >= extra.ymHi && mom[last.i] < mom[last.i - 1]) {
        signal = 1;
        label = "разворот ROC из зоны +" + extra.ymHi + " вниз · благоприятно для акций";
      } else if (mom[last.i - 1] <= extra.ymLo && mom[last.i] > mom[last.i - 1]) {
        signal = -1;
        label = "разворот ROC из зоны " + extra.ymLo + " вверх · неблагоприятно для акций";
      }
    }
    return {
      yields: chartYield,
      dates: chartDates,
      mom: mom,
      notes: notes,
      source: source,
      signal: signal,
      label: label,
      pattern: doublePattern(yields),
    };
  }

  function inflationModel(inputs, model, extra) {
    const notes = [];
    const commodity = pickSeries([
      { id: extra.infNum, values: extra.infNum === "BRENT" ? seriesOr(inputs, "brent") : seriesOr(inputs, extra.infNum.toLowerCase()) },
      { id: "MOEXOG", values: seriesOr(inputs, "moexog") },
      { id: "BRENT", values: seriesOr(inputs, "brent").map(function (v) { return v && v > 0 ? v : null; }) },
    ]);
    if (filledCount(commodity.values) < 60) notes.push("Сырьевой ряд недоступен.");
    else if (commodity.id !== extra.infNum) notes.push("Сырьевой ряд " + extra.infNum + " недоступен, взят " + commodity.id + ".");
    const denom = pickSeries([
      { id: extra.infDen, values: extra.infDen === "IMOEX" ? model.close : seriesOr(inputs, extra.infDen.toLowerCase()) },
      { id: "RGBI", values: seriesOr(inputs, "rgbi") },
      { id: "IMOEX", values: model.close },
    ]);
    if (filledCount(denom.values) < 60) notes.push("Знаменатель ОФЗ/IMOEX недоступен.");
    else if (denom.id !== extra.infDen) notes.push("Знаменатель " + extra.infDen + " недоступен, взят " + denom.id + ".");
    const ratio = commodity.values.map(function (px, i) {
      return px != null && denom.values[i] ? px / denom.values[i] : null;
    });
    const kst = kstOf(ratio, extra.kstRoc, extra.kstSma, extra.kstSignal);
    const lastR = lastFinite(ratio);
    let turningUp = false;
    if (lastR && lastR.i > 0 && ratio[lastR.i - 1] != null) turningUp = ratio[lastR.i] > ratio[lastR.i - 1];
    const lastK = lastFinite(kst.kst);
    const signal = turningUp && lastK && lastK.v > 0 ? 1 : -1;
    return {
      ratio: ratio,
      kst: kst.kst,
      signalKst: kst.signal,
      notes: notes,
      num: commodity.id,
      den: denom.id,
      signal: signal,
      label: signal > 0
        ? "Ratio разворачивается вверх и KST Ratio > 0 · инфляционные ожидания растут"
        : "инфляционный импульс не подтверждён",
    };
  }

  function extraDefaults(state) {
    return {
      crRisk: state.crRisk || "IMOEX",
      crSafe: state.crSafe || "RGBI",
      crRoc: state.crRoc || 10,
      crSma: state.crSma || 50,
      crLook: state.crLook || 20,
      bfRoc: state.bfRoc || [10, 15, 20, 30],
      bfSma: state.bfSma || [10, 10, 10, 15],
      bfSignal: state.bfSignal || 9,
      bfSmooth: state.bfSmooth || 10,
      bfBuy: state.bfBuy == null ? -20 : state.bfBuy,
      bfSell: state.bfSell == null ? 20 : state.bfSell,
      ymRocW: state.ymRocW || 52,
      ymRocD: state.ymRocD || 252,
      ymWeekly: state.ymWeekly !== false,
      ymHi: state.ymHi == null ? 40 : state.ymHi,
      ymLo: state.ymLo == null ? -40 : state.ymLo,
      infNum: state.infNum || "MOEXOG",
      infDen: state.infDen || "RGBI",
      infRoc: state.infRoc || [10, 15, 20, 30],
      infSma: state.infSma || [10, 10, 10, 15],
      infSignal: state.infSignal || 9,
      tickers: state.tickers,
      kstRoc: state.infRoc || state.kstRoc,
      kstSma: state.infSma || state.kstSma,
      kstSignal: state.infSignal || state.kstSignal,
    };
  }

  function descriptionBlock(pack, weights, metricsPack, state, metricsDate) {
    const ins = metricsPack && metricsPack.in_sample;
    const oos = metricsPack && metricsPack.out_of_sample;
    return (
      '<details class="is-pring-fold" id="pringDescFold">' +
      "<summary>Описание стратегии и метрики</summary>" +
      "<h4>Описание стратегии</h4>" +
      "<p><b>Название:</b> Стратегия Мартина Принга (Martin Pring Strategy)</p>" +
      "<p><b>Рынок:</b> РФ (IMOEX + корзина акций Мосбиржи)</p>" +
      "<p><b>Тип:</b> Моментум + межрыночный режим + широта рынка</p>" +
      "<p><b>Логика:</b> единый балл Score = w_kst×KST_sig + w_mf×MF_sig + w_diff×Diff_sig, где каждый сигнал нормирован в [−1; +1].</p>" +
      "<p><b>Индикаторы:</b></p><ul>" +
      "<li>KST (ROC 10/15/20/30, SMA 10/10/10/15, Signal 9)</li>" +
      "<li>Pring Money Flow (IMOEX / RUONIA, ROC 9, SMA 6)</li>" +
      "<li>Diffusion (доля акций корзины выше SMA 40, сглаживание 10)</li>" +
      "</ul>" +
      "<p><b>Правило:</b> LONG при Score &gt; +порог, SHORT при Score &lt; −порог, иначе NEUTRAL. Порог редактируется в панели, по умолчанию 0.3. Сейчас " +
      fmt(state.threshold, 2) + ".</p>" +
      "<p><b>Прокси-ставка:</b> RUONIA.</p>" +
      "<p><b>Риски:</b> структурный слом рынка РФ после 2022; шум Diffusion на малой корзине; веса — результат ранее проведённого бэктеста, не гарантия доходности.</p>" +
      "<h4>Веса</h4>" +
      '<table class="is-pring-table"><thead><tr><th>Индикатор</th><th>Вес</th><th>Роль</th></tr></thead><tbody>' +
      "<tr><td>KST</td><td>" + fmt(weights.w_kst, 2) + "</td><td>Основной сигнал моментума</td></tr>" +
      "<tr><td>Money Flow</td><td>" + fmt(weights.w_mf, 2) + "</td><td>Фильтр режима</td></tr>" +
      "<tr><td>Diffusion</td><td>" + fmt(weights.w_diff, 2) + "</td><td>Подтверждение широты</td></tr>" +
      "</tbody></table>" +
      "<h4>Метрики бэктеста</h4>" +
      '<table class="is-pring-table" id="pringMetricsTable"><thead><tr><th>Период</th><th>CAGR</th><th>Sharpe</th><th>MaxDD</th><th>Win Rate</th><th>Сделок</th></tr></thead><tbody>' +
      metricRows("In-sample (2015–2020)", ins) +
      metricRows("Out-of-sample (2021–2026)", oos) +
      "</tbody></table>" +
      '<p class="hint" id="pringMetricsDate">Последний расчёт: ' + escapeHtml(metricsDate || pack.metrics_as_of || pack.updated_at || "—") + "</p>" +
      '<button type="button" id="pringRecalcMetrics">Пересчитать метрики</button>' +
      '<span class="is-pring-spin" id="pringMetricsSpin" hidden>Считаю метрики…</span>' +
      "</details>"
    );
  }

  function extraPanels(dates, slice, cr, bf, ym, inf, extra) {
    return (
      '<details class="is-pring-fold" id="pringCrFold"><summary>Confidence Ratio</summary>' +
      '<div class="is-pring-controls">' +
      '<label>Риск<input id="pringCrRisk" type="text" value="' + escapeHtml(extra.crRisk) + '"></label>' +
      '<label>Защита<input id="pringCrSafe" type="text" value="' + escapeHtml(extra.crSafe) + '"></label>' +
      '<label>ROC<input id="pringCrRoc" type="number" min="2" value="' + extra.crRoc + '"></label>' +
      '<label>SMA<input id="pringCrSma" type="number" min="2" value="' + extra.crSma + '"></label>' +
      '<label>Окно максимума<input id="pringCrLook" type="number" min="5" value="' + extra.crLook + '"></label>' +
      '<button type="button" class="pringExtraRefresh">Обновить</button></div>' +
      "<p class=\"hint\">" + escapeHtml(cr.risk + " / " + cr.safe + " · " + cr.regime) + "</p>" +
      (cr.notes.length ? '<p class="is-pring-warn">' + escapeHtml(cr.notes.join(" ")) + "</p>" : "") +
      (cr.divergence ? '<p class="is-pring-warn">' + escapeHtml(cr.divergence) + "</p>" : "") +
      chart("Confidence Ratio", dates, [
        { name: "Ratio", values: slice(cr.ratio), color: "#1a2744" },
        { name: "SMA", values: slice(cr.sma), color: "#b89856", dash: "5 3" },
      ]) +
      chart("ROC Ratio", dates, [
        { name: "ROC", values: slice(cr.roc), color: "#1565c0" },
        { name: "Risk-On/Off", values: slice(cr.signal), color: "#1e7a46" },
      ], { hlines: [{ value: 0 }] }) +
      "</details>" +

      '<details class="is-pring-fold" id="pringBfFold"><summary>Pring Bottom Fisher</summary>' +
      '<div class="is-pring-controls">' +
      '<label>ROC KST<input id="pringBfRoc" type="text" value="' + extra.bfRoc.join(",") + '"></label>' +
      '<label>SMA KST<input id="pringBfSma" type="text" value="' + extra.bfSma.join(",") + '"></label>' +
      '<label>Signal<input id="pringBfSignal" type="number" min="2" value="' + extra.bfSignal + '"></label>' +
      '<label>SMA Fisher<input id="pringBfSmooth" type="number" min="2" value="' + extra.bfSmooth + '"></label>' +
      '<label>Покупка<input id="pringBfBuy" type="number" value="' + extra.bfBuy + '"></label>' +
      '<label>Продажа<input id="pringBfSell" type="number" value="' + extra.bfSell + '"></label>' +
      '<button type="button" class="pringExtraRefresh">Обновить</button></div>' +
      "<p class=\"hint\">Последнее значение " + fmt(bf.last, 1) + " · " + escapeHtml(bf.buy) + "</p>" +
      (bf.notes.length ? '<p class="is-pring-warn">' + escapeHtml(bf.notes.slice(0, 6).join(" ")) + "</p>" : "") +
      chart("Bottom Fisher", dates, [
        { name: "Bottom Fisher", values: slice(bf.fisher), color: "#1a2744" },
        { name: "SMA", values: slice(bf.sma), color: "#b89856", dash: "5 3" },
      ], { hlines: [{ value: extra.bfBuy, color: "#1e7a46" }, { value: extra.bfSell, color: "#8c2f2f" }, { value: 0 }] }) +
      "</details>" +

      '<details class="is-pring-fold" id="pringYmFold"><summary>Bond Yield Momentum</summary>' +
      '<div class="is-pring-controls">' +
      '<label>ROC недель<input id="pringYmRocW" type="number" min="2" value="' + extra.ymRocW + '"></label>' +
      '<label>ROC дней<input id="pringYmRocD" type="number" min="2" value="' + extra.ymRocD + '"></label>' +
      '<label>Режим<select id="pringYmWeekly"><option value="1">недельный ROC 52</option><option value="0">дневной ROC 252</option></select></label>' +
      '<label>Зона +<input id="pringYmHi" type="number" value="' + extra.ymHi + '"></label>' +
      '<label>Зона −<input id="pringYmLo" type="number" value="' + extra.ymLo + '"></label>' +
      '<button type="button" class="pringExtraRefresh">Обновить</button></div>' +
      "<p class=\"hint\">" + escapeHtml(ym.source + " · " + ym.label) + "</p>" +
      "<p class=\"hint\">" + escapeHtml(ym.pattern) + "</p>" +
      (ym.notes.length ? '<p class="is-pring-warn">' + escapeHtml(ym.notes.join(" ")) + "</p>" : "") +
      chart("Доходность ОФЗ", dates, [
        { name: ym.source, values: slice(ym.yields), color: "#1a2744" },
      ]) +
      chart("ROC доходности", dates, [
        { name: "ROC", values: slice(ym.mom), color: "#8c2f2f" },
      ], { hlines: [{ value: extra.ymHi, color: "#8c2f2f" }, { value: extra.ymLo, color: "#1e7a46" }, { value: 0 }] }) +
      "</details>" +

      '<details class="is-pring-fold" id="pringInfFold"><summary>Inflation/Deflation Ratio + KST Ratio</summary>' +
      '<div class="is-pring-controls">' +
      '<label>Числитель<input id="pringInfNum" type="text" value="' + escapeHtml(extra.infNum) + '"></label>' +
      '<label>Знаменатель<input id="pringInfDen" type="text" value="' + escapeHtml(extra.infDen) + '"></label>' +
      '<label>ROC KST<input id="pringInfRoc" type="text" value="' + extra.infRoc.join(",") + '"></label>' +
      '<label>SMA KST<input id="pringInfSma" type="text" value="' + extra.infSma.join(",") + '"></label>' +
      '<label>Signal<input id="pringInfSignal" type="number" min="2" value="' + extra.infSignal + '"></label>' +
      '<button type="button" class="pringExtraRefresh">Обновить</button></div>' +
      "<p class=\"hint\">" + escapeHtml(inf.num + " / " + inf.den + " · " + inf.label) + "</p>" +
      (inf.notes.length ? '<p class="is-pring-warn">' + escapeHtml(inf.notes.join(" ")) + "</p>" : "") +
      chart("Inflation/Deflation Ratio", dates, [
        { name: "Ratio", values: slice(inf.ratio), color: "#1a2744" },
      ]) +
      chart("KST Ratio", dates, [
        { name: "KST", values: slice(inf.kst), color: "#1a2744" },
        { name: "Signal", values: slice(inf.signalKst), color: "#b89856", dash: "5 3" },
      ], { hlines: [{ value: 0 }] }) +
      "</details>"
    );
  }

  function render(pack, model, weights, metricsPack, state, extra, extras, metricsDate) {
    const now = latest(model, weights, state.threshold);
    const cls = now ? now.signal.toLowerCase() : "neutral";
    const tail = Math.max(0, model.dates.length - 1300);
    const dates = model.dates.slice(tail);
    const slice = function (arr) { return arr.slice(tail); };
    const warn = (pack.warnings || []).concat(model.warnings || []);
    return (
      '<div class="is-pring-signal ' + cls + '"><div><div>Сводный сигнал · ' + escapeHtml(now ? now.as_of : "—") +
      '</div><strong>' + escapeHtml(now ? now.signal : "—") + "</strong></div><div>Score " + fmt(now && now.score, 2) +
      " · IMOEX " + fmt(now && now.price, 2) + " · KST " + fmt(now && now.kst, 1) +
      " · Diffusion " + fmt(now && now.diffusion, 1) + "% · MF " + escapeHtml(now ? now.mf_regime : "—") + "</div></div>" +
      descriptionBlock(pack, weights, metricsPack, state, metricsDate) +
      '<div class="is-pring-controls">' +
      '<label>Прокси-ставка<select id="pringRate"><option value="ruonia">RUONIA</option><option value="ofz1y">ОФЗ 1Y</option><option value="key">Ключевая ставка</option></select></label>' +
      '<label>Порог Score<input id="pringThreshold" type="number" step="0.05" min="0" max="1" value="' + state.threshold + '"></label>' +
      '<label>Корзина<input id="pringBasket" type="text" value="' + escapeHtml(state.tickers.join(",")) + '"></label>' +
      '<label>ROC KST<input id="pringKstRoc" type="text" value="' + state.kstRoc.join(",") + '"></label>' +
      '<label>SMA KST<input id="pringKstSma" type="text" value="' + state.kstSma.join(",") + '"></label>' +
      '<label>Signal<input id="pringSignal" type="number" min="2" value="' + state.kstSignal + '"></label>' +
      '<label>ROC MF<input id="pringMfRoc" type="number" min="2" value="' + state.mfRoc + '"></label>' +
      '<label>SMA MF<input id="pringMfSma" type="number" min="2" value="' + state.mfSma + '"></label>' +
      '<label>SMA Diffusion<input id="pringDiffSma" type="number" min="2" value="' + state.diffSma + '"></label>' +
      '<label>Сглаживание<input id="pringDiffSmooth" type="number" min="1" value="' + state.diffSmooth + '"></label>' +
      '<button type="button" id="pringRefresh">Обновить</button>' +
      "</div>" +
      (warn.length ? '<p class="is-pring-warn">' + escapeHtml(warn.slice(0, 6).join(" ")) + "</p>" : "") +
      '<div class="is-pring-charts">' +
      chart("IMOEX", dates, [
        { name: "IMOEX", values: slice(model.close), color: "#1a2744", width: 1.8 },
      ]) +
      chart("KST", dates, [
        { name: "KST", values: slice(model.kst), color: "#1a2744" },
        { name: "Signal", values: slice(model.kstSignal), color: "#b89856", dash: "5 3" },
      ]) +
      chart("Money Flow · моментум", dates, [
        { name: "Momentum MF", values: slice(model.momMf), color: "#1e7a46" },
        { name: "Momentum IMOEX", values: slice(model.momPx), color: "#8c2f2f" },
      ]) +
      chart("Diffusion · доля корзины выше SMA", dates, [
        { name: "Diffusion", values: slice(model.diffusion), color: "#1565c0" },
      ]) +
      "</div>" +
      extraPanels(dates, slice, extras.cr, extras.bf, extras.ym, extras.inf, extra) +
      '<p class="hint">' + escapeHtml(pack.disclaimer || "") + " Обновлено " + escapeHtml(pack.updated_at || "—") + ".</p>"
    );
  }

  function readState(pack, host) {
    const defaults = pack.params || {};
    const selected = pack.rate && pack.rate.id;
    function text(id, fallback) {
      const el = host.querySelector("#" + id);
      return el && el.value ? el.value : fallback;
    }
    function ints(id, fallback) {
      const raw = text(id, fallback.join(","));
      const parts = raw.split(/[^\d.]+/).map(Number).filter(function (n) { return Number.isFinite(n) && n > 0; });
      return parts.length === fallback.length ? parts : fallback;
    }
    return {
      rate: text("pringRate", selected || "ruonia"),
      threshold: num(text("pringThreshold", String(defaults.threshold || 0.3))) || 0.3,
      tickers: text("pringBasket", (pack.basket || []).join(",")).split(/[^A-Za-z0-9]+/).map(function (t) { return t.toUpperCase(); }).filter(Boolean),
      kstRoc: ints("pringKstRoc", defaults.kst_roc || [10, 15, 20, 30]),
      kstSma: ints("pringKstSma", defaults.kst_sma || [10, 10, 10, 15]),
      kstSignal: num(text("pringSignal", String(defaults.kst_signal || 9))) || 9,
      mfRoc: num(text("pringMfRoc", String(defaults.mf_roc || 9))) || 9,
      mfSma: num(text("pringMfSma", String(defaults.mf_sma || 6))) || 6,
      diffSma: num(text("pringDiffSma", String(defaults.diff_sma || 40))) || 40,
      diffSmooth: num(text("pringDiffSmooth", String(defaults.diff_smooth || 10))) || 10,
      crRisk: text("pringCrRisk", "IMOEX").toUpperCase(),
      crSafe: text("pringCrSafe", "RGBI").toUpperCase(),
      crRoc: num(text("pringCrRoc", "10")) || 10,
      crSma: num(text("pringCrSma", "50")) || 50,
      crLook: num(text("pringCrLook", "20")) || 20,
      bfRoc: ints("pringBfRoc", [10, 15, 20, 30]),
      bfSma: ints("pringBfSma", [10, 10, 10, 15]),
      bfSignal: num(text("pringBfSignal", "9")) || 9,
      bfSmooth: num(text("pringBfSmooth", "10")) || 10,
      bfBuy: num(text("pringBfBuy", "-20")),
      bfSell: num(text("pringBfSell", "20")),
      ymRocW: num(text("pringYmRocW", "52")) || 52,
      ymRocD: num(text("pringYmRocD", "252")) || 252,
      ymWeekly: text("pringYmWeekly", "1") !== "0",
      ymHi: num(text("pringYmHi", "40")),
      ymLo: num(text("pringYmLo", "-40")),
      infNum: text("pringInfNum", "MOEXOG").toUpperCase(),
      infDen: text("pringInfDen", "RGBI").toUpperCase(),
      infRoc: ints("pringInfRoc", [10, 15, 20, 30]),
      infSma: ints("pringInfSma", [10, 10, 10, 15]),
      infSignal: num(text("pringInfSignal", "9")) || 9,
    };
  }

  function openMap(host) {
    const out = {};
    host.querySelectorAll("details.is-pring-fold").forEach(function (el) {
      if (el.id) out[el.id] = el.open;
    });
    return out;
  }

  function restoreOpen(host, opened) {
    Object.keys(opened || {}).forEach(function (id) {
      const el = host.querySelector("#" + id);
      if (el) el.open = opened[id];
    });
  }

  function draw(host, pack, state, metricsPack, metricsDate) {
    if (!pack || !pack.inputs) {
      host.innerHTML = '<p class="hint">Нет рядов стратегии Принга. Пересоберите дашборд.</p>';
      return;
    }
    const opened = openMap(host);
    const model = compute(pack.inputs, state);
    if (!model.kst) {
      host.innerHTML = '<p class="is-pring-warn">' + escapeHtml((model.warnings || []).join(" ")) + "</p>";
      return;
    }
    const weights = lockedWeights(pack);
    const extra = extraDefaults(state);
    const extras = {
      cr: confidenceModel(pack.inputs, model, extra),
      bf: bottomFisherModel(pack.inputs, model, extra),
      ym: yieldModel(pack.inputs, model, extra),
      inf: inflationModel(pack.inputs, model, extra),
    };
    const shown = metricsPack || {
      in_sample: pack.backtest && pack.backtest.in_sample,
      out_of_sample: pack.backtest && pack.backtest.out_of_sample,
    };
    host.innerHTML = render(pack, model, weights, shown, state, extra, extras, metricsDate || pack.metrics_as_of);
    restoreOpen(host, opened);
    const rate = host.querySelector("#pringRate");
    if (rate) rate.value = state.rate;
    const weekly = host.querySelector("#pringYmWeekly");
    if (weekly) weekly.value = extra.ymWeekly ? "1" : "0";
    const button = host.querySelector("#pringRefresh");
    if (button) {
      button.addEventListener("click", function () {
        draw(host, pack, readState(pack, host), metricsPack, metricsDate);
      });
    }
    host.querySelectorAll(".pringExtraRefresh").forEach(function (btn) {
      btn.addEventListener("click", function () {
        draw(host, pack, readState(pack, host), metricsPack, metricsDate);
      });
    });
    const recalc = host.querySelector("#pringRecalcMetrics");
    if (recalc) {
      recalc.addEventListener("click", function () {
        const spin = host.querySelector("#pringMetricsSpin");
        if (spin) spin.hidden = false;
        recalc.disabled = true;
        setTimeout(function () {
          const nextState = readState(pack, host);
          const nextModel = compute(pack.inputs, nextState);
          const nextWeights = lockedWeights(pack);
          const pos = positions(nextModel, nextWeights, nextState.threshold);
          const nextMetrics = metrics(nextModel.close, pos, nextModel.dates);
          const stamp = new Date().toLocaleString("ru-RU", { timeZone: "Europe/Moscow" }) + " МСК";
          draw(host, pack, nextState, nextMetrics, stamp);
          const fold = host.querySelector("#pringDescFold");
          if (fold) fold.open = true;
        }, 30);
      });
    }
  }

  function mount(pack) {
    const host = document.getElementById("isPringHost");
    if (!host || !pack) return;
    const defaults = pack.params || {};
    draw(host, pack, {
      rate: (pack.rate && pack.rate.id) || "ruonia",
      threshold: defaults.threshold || 0.3,
      tickers: pack.basket || [],
      kstRoc: defaults.kst_roc || [10, 15, 20, 30],
      kstSma: defaults.kst_sma || [10, 10, 10, 15],
      kstSignal: defaults.kst_signal || 9,
      mfRoc: defaults.mf_roc || 9,
      mfSma: defaults.mf_sma || 6,
      diffSma: defaults.diff_sma || 40,
      diffSmooth: defaults.diff_smooth || 10,
    });
  }

  window.PringStrategy = { mount: mount };
})();
