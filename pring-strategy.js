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

  function scoreAt(model, weights, i) {
    return weights.w_kst * model.kstSig[i] + weights.w_mf * model.mfSig[i] + weights.w_diff * model.diffSig[i];
  }

  function positions(model, weights, threshold, state, riskOn) {
    // По умолчанию стратегия — фильтр режима: LONG выше порога, иначе защита. Шорта нет.
    const longOnly = !state || state.longOnly !== false;
    return model.kstSig.map(function (k, i) {
      if (k == null || model.mfSig[i] == null || model.diffSig[i] == null) return null;
      const score = scoreAt(model, weights, i);
      if (longOnly) {
        const riskOk = !state || !state.crFilter || (riskOn && riskOn[i] > 0);
        return score > threshold && riskOk ? 1 : 0;
      }
      if (score > threshold) return 1;
      if (score < -threshold) return -1;
      return 0;
    });
  }

  function latest(model, weights, threshold, state, riskOn) {
    let i = model.close.length - 1;
    while (i >= 0 && (model.kstSig[i] == null || model.mfSig[i] == null || model.diffSig[i] == null)) i -= 1;
    if (i < 0) return null;
    const score = scoreAt(model, weights, i);
    const longOnly = !state || state.longOnly !== false;
    const defense = state && state.defense === "cash" ? "cash" : "ofz";
    let signal = "NEUTRAL";
    let tone = "neutral";
    if (longOnly) {
      const riskOk = !state || !state.crFilter || (riskOn && riskOn[i] > 0);
      if (score > threshold && riskOk) {
        signal = "LONG (акции)";
        tone = "long";
      } else {
        signal = defense === "cash" ? "ЗАЩИТА: КЭШ" : "ЗАЩИТА: ОФЗ";
        tone = "defense";
      }
    } else if (score > threshold) {
      signal = "LONG";
      tone = "long";
    } else if (score < -threshold) {
      signal = "SHORT";
      tone = "short";
    }
    return {
      as_of: model.dates[i],
      price: model.close[i],
      score: score,
      threshold: threshold,
      signal: signal,
      tone: tone,
      defense: defense,
      kst: model.kst[i],
      kst_signal: model.kstSignal[i],
      diffusion: model.diffusion[i],
      mf_regime: model.mfSig[i] > 0 ? "бычий" : "медвежий",
    };
  }

  function regimeMetrics(close, defensePx, position, dates, defense) {
    // LONG получает дневной ход IMOEX, защита — 0% или дневной ход RGBI.
    function pack(fromDate, toDate) {
      const px = [];
      const dx = [];
      const sig = [];
      for (let i = 0; i < close.length; i++) {
        if (dates[i] < fromDate || dates[i] > toDate) continue;
        if (position[i] == null || close[i] == null) continue;
        px.push(close[i]);
        dx.push(defensePx ? defensePx[i] : null);
        sig.push(position[i]);
      }
      const rets = [];
      const helds = [];
      let lastDef = null;
      for (let i = 1; i < px.length; i++) {
        if (!px[i - 1]) continue;
        const held = sig[i - 1];
        helds.push(held);
        if (held === 1) rets.push(px[i] / px[i - 1] - 1);
        else if (defense === "ofz") {
          const prev = dx[i - 1] != null ? dx[i - 1] : lastDef;
          const cur = dx[i] != null ? dx[i] : prev;
          rets.push(prev && cur ? cur / prev - 1 : 0);
        } else rets.push(0);
        if (dx[i] != null) lastDef = dx[i];
      }
      if (!rets.length) {
        return { cagr: null, sharpe: null, maxdd: null, win_rate: null, trades: 0, time_in_stocks: null, time_in_defense: null };
      }
      let equity = 1;
      let peak = 1;
      let maxdd = 0;
      let sum = 0;
      let sum2 = 0;
      let inStocks = 0;
      const eq = [];
      rets.forEach(function (ret, idx) {
        equity *= 1 + ret;
        eq.push(equity);
        peak = Math.max(peak, equity);
        maxdd = Math.min(maxdd, equity / peak - 1);
        sum += ret;
        sum2 += ret * ret;
        if (helds[idx] === 1) inStocks += 1;
      });
      const mean = sum / rets.length;
      const variance = Math.max(0, sum2 / rets.length - mean * mean);
      const sharpe = variance > 0 ? (mean / Math.sqrt(variance)) * Math.sqrt(252) : 0;
      const years = Math.max(rets.length / 252, 1e-9);
      const cagr = equity > 0 ? Math.pow(equity, 1 / years) - 1 : -1;
      const trades = [];
      let prev = 0;
      let startI = null;
      for (let i = 0; i < helds.length; i++) {
        const pos = helds[i] == null ? 0 : helds[i];
        if (pos !== prev) {
          if (prev === 1 && startI != null) trades.push(eq[i - 1] / (startI > 0 ? eq[startI - 1] : 1) - 1);
          startI = pos === 1 ? i : null;
          prev = pos;
        }
      }
      if (prev === 1 && startI != null) trades.push(eq[eq.length - 1] / (startI > 0 ? eq[startI - 1] : 1) - 1);
      const wins = trades.filter(function (x) { return x > 0; }).length;
      const share = inStocks / rets.length;
      return {
        cagr: cagr,
        sharpe: sharpe,
        maxdd: maxdd,
        win_rate: trades.length ? wins / trades.length : null,
        trades: trades.length,
        time_in_stocks: share,
        time_in_defense: 1 - share,
      };
    }
    return {
      in_sample: pack("2015-01-01", "2020-12-31"),
      out_of_sample: pack("2021-01-01", "2026-12-31"),
    };
  }

  function buyHoldMetrics(close, dates) {
    const ones = close.map(function (px) { return px == null ? null : 1; });
    return regimeMetrics(close, null, ones, dates, "cash");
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

  var legacyPlots = [];
  var legacySeq = 0;

  function chart(title, dates, series, opts) {
    opts = opts || {};
    if (window.PringSteps && typeof window.PringSteps.plotShell === "function") {
      legacySeq += 1;
      const id = "pringLegacy" + legacySeq;
      legacyPlots.push({ id: id, title: title, dates: dates, series: series, opts: opts });
      return window.PringSteps.plotShell(title, id);
    }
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
      // Пунктир Signal/SMA: короткий штрих, тонкая линия и лёгкая прозрачность.
      // Сами значения ряда не меняются.
      const dashed = !!s.dash;
      const dash = dashed ? (s.dash === "5 3" ? "2 2" : s.dash) : "";
      const width = dashed ? 1.0 : (s.width || 1.6);
      const opacity = dashed ? 0.8 : 1;
      return '<path d="' + path(dates, s.values, pad.l, pad.t, w - pad.r, h - pad.b, lo, hi) + '" fill="none" stroke="' + s.color + '" stroke-width="' + width + '" stroke-dasharray="' + dash + '" opacity="' + opacity + '"/>';
    }).join("");
    const guides = (opts.hlines || []).map(function (line) {
      const y = pad.t + ((hi - line.value) / (hi - lo)) * (h - pad.t - pad.b);
      return '<line x1="' + pad.l + '" x2="' + (w - pad.r) + '" y1="' + y.toFixed(1) + '" y2="' + y.toFixed(1) +
        '" stroke="' + (line.color || "#8a8170") + '" stroke-dasharray="' + (line.dash || "4 3") + '" stroke-width="1"/>';
    }).join("");
    // Ratio Composite/RGBI меньше 0.1, поэтому ось не округляем до одного знака.
    const digits = span < 0.05 ? 4 : span < 1 ? 3 : span < 10 ? 2 : 1;
    const yTicks = [hi, (hi + lo) / 2, lo].map(function (v) {
      const y = pad.t + ((hi - v) / (hi - lo)) * (h - pad.t - pad.b);
      return '<text x="4" y="' + (y + 3) + '" class="is-symbol-axis">' + v.toFixed(digits) + "</text>";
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

  function regimeRows(defenseLabel, threshold, period, m) {
    if (!m) {
      return "<tr><td>" + escapeHtml(defenseLabel) + "</td><td>" + fmt(threshold, 1) + "</td><td>" +
        escapeHtml(period) + "</td><td colspan=\"7\">метрики не найдены</td></tr>";
    }
    return (
      "<tr><td>" + escapeHtml(defenseLabel) + "</td><td>" + fmt(threshold, 1) + "</td><td>" + escapeHtml(period) +
      "</td><td>" + pct(m.cagr) + "</td><td>" + fmt(m.sharpe, 3) + "</td><td>" + pct(m.maxdd) +
      "</td><td>" + pct(m.win_rate) + "</td><td>" + (m.trades == null ? "—" : m.trades) +
      "</td><td>" + pct(m.time_in_stocks) + "</td><td>" + pct(m.time_in_defense) + "</td></tr>"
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
    const wanted = extra.bfTickers && extra.bfTickers.length ? extra.bfTickers : extra.tickers;
    let loaded = 0;
    wanted.forEach(function (ticker) {
      const raw = ((inputs.basket || {})[ticker] || []).map(num);
      if (filledCount(raw) < 60) {
        notes.push(ticker + ": мало цен для Bottom Fisher");
        return;
      }
      loaded += 1;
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
    const requested = wanted.length;
    let quality = "ok";
    let qualityText = "Корзина достаточна (" + loaded + " бумаг)";
    if (loaded < 10) {
      quality = "bad";
      qualityText = "Корзина менее 10 бумаг — Bottom Fisher шумен, результаты ненадёжны";
    } else if (loaded < 15) {
      quality = "soft";
      qualityText = "Корзина менее 15 бумаг — возможен повышенный шум";
    }
    return {
      fisher: fisher,
      sma: fisherSma,
      notes: notes,
      buy: buy,
      last: last ? last.v : null,
      loaded: loaded,
      requested: requested,
      quality: quality,
      qualityText: qualityText,
    };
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

  function index100(values) {
    const base = firstBase(values || []);
    return (values || []).map(function (v) { return v && base ? (v / base) * 100 : null; });
  }

  function firstBase(values) {
    for (let i = 0; i < values.length; i++) if (values[i]) return values[i];
    return null;
  }

  function compositeCommodity(inputs, extra) {
    const notes = [];
    const og = seriesOr(inputs, "moexog");
    const mm = seriesOr(inputs, "moexmm");
    const ogOk = filledCount(og) >= 60;
    const mmOk = filledCount(mm) >= 60;
    let wOg = extra.infWOg == null ? 0.5 : extra.infWOg;
    let wMm = extra.infWMm == null ? 0.5 : extra.infWMm;
    const wSum = wOg + wMm;
    if (wSum > 0) {
      wOg /= wSum;
      wMm /= wSum;
    } else {
      wOg = 0.5;
      wMm = 0.5;
    }
    if (!ogOk && !mmOk) return { id: "COMPOSITE", values: og, notes: ["MOEXOG и MOEXMM недоступны."] };
    if (!ogOk) {
      notes.push("MOEXOG недоступен, составной ряд взят по MOEXMM.");
      const base = firstBase(mm);
      return { id: "MOEXMM", values: mm.map(function (v) { return v && base ? v / base : null; }), notes: notes };
    }
    if (!mmOk) {
      notes.push("MOEXMM недоступен, составной ряд взят по MOEXOG.");
      const base = firstBase(og);
      return { id: "MOEXOG", values: og.map(function (v) { return v && base ? v / base : null; }), notes: notes };
    }
    const ogBase = firstBase(og);
    const mmBase = firstBase(mm);
    // Оба сектора входят с равным весом после нормировки к первой дате.
    const values = og.map(function (v, i) {
      if (!v || !mm[i] || !ogBase || !mmBase) return null;
      return wOg * (v / ogBase) + wMm * (mm[i] / mmBase);
    });
    return { id: "COMPOSITE", values: values, notes: notes, rawOg: og, rawMm: mm };
  }

  function inflationModel(inputs, model, extra) {
    const notes = [];
    let commodity;
    if (extra.infNum === "COMPOSITE") {
      commodity = compositeCommodity(inputs, extra);
      notes.push.apply(notes, commodity.notes || []);
    } else {
      commodity = pickSeries([
        { id: extra.infNum, values: extra.infNum === "BRENT" ? seriesOr(inputs, "brent") : seriesOr(inputs, extra.infNum.toLowerCase()) },
        { id: "MOEXOG", values: seriesOr(inputs, "moexog") },
        { id: "MOEXMM", values: seriesOr(inputs, "moexmm") },
        { id: "BRENT", values: seriesOr(inputs, "brent").map(function (v) { return v && v > 0 ? v : null; }) },
      ]);
    }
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
      commodity: commodity.values,
      denom: denom.values,
      title: commodity.id === "COMPOSITE"
        ? "Inflation/Deflation Ratio (Composite: MOEXOG + MOEXMM) / " + denom.id
        : "Inflation/Deflation Ratio (" + commodity.id + ") / " + denom.id,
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
      infNum: state.infNum || "COMPOSITE",
      infDen: state.infDen || "RGBI",
      infWOg: state.infWOg == null ? 0.5 : state.infWOg,
      infWMm: state.infWMm == null ? 0.5 : state.infWMm,
      bfTickers: state.bfTickers || [],
      infRoc: state.infRoc || [10, 15, 20, 30],
      infSma: state.infSma || [10, 10, 10, 15],
      infSignal: state.infSignal || 9,
      infRatioSma: state.infRatioSma || 50,
      infZone: state.infZone == null ? 20 : state.infZone,
      tickers: state.tickers,
      kstRoc: state.infRoc || state.kstRoc,
      kstSma: state.infSma || state.kstSma,
      kstSignal: state.infSignal || state.kstSignal,
    };
  }

  function descriptionBlock(pack, weights, metricsPack, state, metricsDate) {
    const bt = metricsPack || pack.backtest || {};
    const cash = bt.cash || {};
    const ofz = bt.ofz || {};
    const buy = bt.buy_hold || {};
    const thr = bt.thresholds || {};
    const defenseNow = state.defense === "cash" ? "cash" : "ofz";
    let thresholdRows = "";
    ["0.3", "0.5", "0.6"].forEach(function (level) {
      const block = (thr[level] && thr[level][defenseNow]) || {};
      thresholdRows += regimeRows(defenseNow === "cash" ? "Кэш" : "ОФЗ", Number(level), "In-sample (2015–2020)", block.in_sample);
      thresholdRows += regimeRows(defenseNow === "cash" ? "Кэш" : "ОФЗ", Number(level), "Out-of-sample (2021–2026)", block.out_of_sample);
    });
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
      "<p><b>Правило:</b> стратегия используется как фильтр режима: LONG при Score &gt; +порог, иначе защита (кэш или ОФЗ). Шорты отключены. Защитный актив выбирается в UI. Порог редактируется, по умолчанию 0.5. Сейчас " +
      fmt(state.threshold, 2) + ".</p>" +
      "<p><b>Порог:</b> 0.5–0.6 уменьшает число сделок и повышает качество сигналов. Порог 0.3 — более агрессивный режим.</p>" +
      "<p><b>Сырьевой числитель:</b> составной индекс MOEXOG + MOEXMM, а не только нефтегаз. Знаменатель — RGBI.</p>" +
      "<p><b>Прокси-ставка:</b> RUONIA.</p>" +
      "<p><b>Риски:</b> структурный слом рынка РФ после 2022; шум Diffusion на малой корзине; веса — результат ранее проведённого бэктеста, не гарантия доходности.</p>" +
      "<h4>Веса</h4>" +
      '<table class="is-pring-table"><thead><tr><th>Индикатор</th><th>Вес</th><th>Роль</th></tr></thead><tbody>' +
      "<tr><td>KST</td><td>" + fmt(weights.w_kst, 2) + "</td><td>Основной сигнал моментума</td></tr>" +
      "<tr><td>Money Flow</td><td>" + fmt(weights.w_mf, 2) + "</td><td>Фильтр режима</td></tr>" +
      "<tr><td>Diffusion</td><td>" + fmt(weights.w_diff, 2) + "</td><td>Подтверждение широты</td></tr>" +
      "</tbody></table>" +
      "<h4>Метрики фильтра режима</h4>" +
      '<table class="is-pring-table" id="pringMetricsTable"><thead><tr><th>Защита</th><th>Порог</th><th>Период</th><th>CAGR</th><th>Sharpe</th><th>MaxDD</th><th>Win Rate</th><th>Сделок</th><th>% времени в акциях</th><th>% времени в защите</th></tr></thead><tbody>' +
      regimeRows("Кэш", state.threshold, "In-sample (2015–2020)", cash.in_sample) +
      regimeRows("Кэш", state.threshold, "Out-of-sample (2021–2026)", cash.out_of_sample) +
      regimeRows("ОФЗ", state.threshold, "In-sample (2015–2020)", ofz.in_sample) +
      regimeRows("ОФЗ", state.threshold, "Out-of-sample (2021–2026)", ofz.out_of_sample) +
      "</tbody></table>" +
      "<h4>Пороги 0.3 / 0.5 / 0.6</h4>" +
      '<table class="is-pring-table"><thead><tr><th>Защита</th><th>Порог</th><th>Период</th><th>CAGR</th><th>Sharpe</th><th>MaxDD</th><th>Win Rate</th><th>Сделок</th><th>% времени в акциях</th><th>% времени в защите</th></tr></thead><tbody>' +
      thresholdRows +
      "</tbody></table>" +
      "<h4>Buy-and-hold IMOEX</h4>" +
      '<table class="is-pring-table"><thead><tr><th>Период</th><th>CAGR</th><th>Sharpe</th><th>MaxDD</th></tr></thead><tbody>' +
      "<tr><td>In-sample (2015–2020)</td><td>" + pct(buy.in_sample && buy.in_sample.cagr) + "</td><td>" + fmt(buy.in_sample && buy.in_sample.sharpe, 3) + "</td><td>" + pct(buy.in_sample && buy.in_sample.maxdd) + "</td></tr>" +
      "<tr><td>Out-of-sample (2021–2026)</td><td>" + pct(buy.out_of_sample && buy.out_of_sample.cagr) + "</td><td>" + fmt(buy.out_of_sample && buy.out_of_sample.sharpe, 3) + "</td><td>" + pct(buy.out_of_sample && buy.out_of_sample.maxdd) + "</td></tr>" +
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
      '<div class="pring-reading"><p><b>Что значит сигнал.</b> Confidence Ratio сравнивает рисковый актив с защитным. Risk-On — отношение выше своей средней и растёт: капитал идёт в риск. Risk-Off — отношение слабеет: капитал уходит в защиту. Это фильтр фона, веса Score не меняет.</p></div>' +
      (cr.notes.length ? '<p class="is-pring-warn">' + escapeHtml(cr.notes.join(" ")) + "</p>" : "") +
      (cr.divergence ? '<p class="is-pring-warn">' + escapeHtml(cr.divergence) + "</p>" : "") +
      chart("Confidence Ratio", dates, [
        { name: "Ratio", values: slice(cr.ratio), color: "#1a2744" },
        { name: "SMA", values: slice(cr.sma), color: "#d97706", dash: "2 2" },
      ]) +
      chart("ROC Ratio", dates, [
        { name: "ROC", values: slice(cr.roc), color: "#1565c0" },
        { name: "Risk-On/Off", values: slice(cr.signal), color: "#1e7a46" },
      ], { hlines: [{ value: 0 }] }) +
      "</details>" +

      '<details class="is-pring-fold" id="pringBfFold"><summary>Pring Bottom Fisher</summary>' +
      '<div class="is-pring-controls">' +
      '<label>Корзина BF<input id="pringBfBasket" type="text" value="' + escapeHtml((extra.bfTickers || []).join(",")) + '"></label>' +
      '<label>ROC KST<input id="pringBfRoc" type="text" value="' + extra.bfRoc.join(",") + '"></label>' +
      '<label>SMA KST<input id="pringBfSma" type="text" value="' + extra.bfSma.join(",") + '"></label>' +
      '<label>Signal<input id="pringBfSignal" type="number" min="2" value="' + extra.bfSignal + '"></label>' +
      '<label>SMA Fisher<input id="pringBfSmooth" type="number" min="2" value="' + extra.bfSmooth + '"></label>' +
      '<label>Покупка<input id="pringBfBuy" type="number" value="' + extra.bfBuy + '"></label>' +
      '<label>Продажа<input id="pringBfSell" type="number" value="' + extra.bfSell + '"></label>' +
      '<button type="button" class="pringExtraRefresh">Обновить</button></div>' +
      "<p class=\"hint\">Загружено " + bf.loaded + " из " + bf.requested + " · последнее значение " + fmt(bf.last, 1) + " · " + escapeHtml(bf.buy) + "</p>" +
      '<div class="pring-reading"><p><b>Что значит сигнал.</b> Bottom Fisher складывает короткий импульс корзины. Значение ниже зоны покупки — корзина перепродана, разворот вверх ещё нужно подтвердить. Значение выше зоны продажи — корзина перегрета. Середина — нейтральный фон, не вход.</p></div>' +
      '<p class="' + (bf.quality === "ok" ? "is-pring-ok" : bf.quality === "soft" ? "is-pring-soft" : "is-pring-warn") + '">' + escapeHtml(bf.qualityText) + "</p>" +
      (bf.notes.length ? '<p class="is-pring-warn">' + escapeHtml(bf.notes.slice(0, 6).join(" ")) + "</p>" : "") +
      chart("Bottom Fisher", dates, [
        { name: "Bottom Fisher", values: slice(bf.fisher), color: "#1a2744" },
        { name: "SMA", values: slice(bf.sma), color: "#d97706", dash: "2 2" },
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
      '<div class="pring-reading"><p><b>Что значит сигнал.</b> Bond Yield Momentum — скорость изменения доходности ОФЗ. Моментум ниже нуля: доходность замедляется или падает, фон для облигаций и затем для акций мягче. Моментум выше нуля: доходность разгоняется вверх, ставки давят на оценку. Крайние зоны сильнее середины.</p></div>' +
      (ym.notes.length ? '<p class="is-pring-warn">' + escapeHtml(ym.notes.join(" ")) + "</p>" : "") +
      chart("Доходность ОФЗ", dates, [
        { name: ym.source, values: slice(ym.yields), color: "#1a2744" },
      ]) +
      chart("ROC доходности", dates, [
        { name: "ROC", values: slice(ym.mom), color: "#8c2f2f" },
      ], { hlines: [{ value: extra.ymHi, color: "#8c2f2f" }, { value: extra.ymLo, color: "#1e7a46" }, { value: 0 }] }) +
      "</details>" +

      '<details class="is-pring-fold" id="pringInfFold"><summary>' + escapeHtml(inf.title || "Inflation/Deflation Ratio + KST Ratio") + "</summary>" +
      '<div class="is-pring-controls">' +
      '<label>Числитель<select id="pringInfNum"><option value="COMPOSITE">Составной (MOEXOG + MOEXMM)</option><option value="MOEXOG">MOEXOG</option><option value="MOEXMM">MOEXMM</option><option value="BRENT">BRENT</option></select></label>' +
      '<label>Вес MOEXOG<input id="pringInfWOg" type="number" min="0" max="1" step="0.05" value="' + extra.infWOg + '"></label>' +
      '<label>Вес MOEXMM<input id="pringInfWMm" type="number" min="0" max="1" step="0.05" value="' + extra.infWMm + '"></label>' +
      '<label>Знаменатель<input id="pringInfDen" type="text" value="' + escapeHtml(extra.infDen) + '"></label>' +
      '<label>ROC KST<input id="pringInfRoc" type="text" value="' + extra.infRoc.join(",") + '"></label>' +
      '<label>SMA KST<input id="pringInfSma" type="text" value="' + extra.infSma.join(",") + '"></label>' +
      '<label>Signal<input id="pringInfSignal" type="number" min="2" value="' + extra.infSignal + '"></label>' +
      '<label>SMA Ratio<input id="pringInfRatioSma" type="number" min="2" value="' + extra.infRatioSma + '"></label>' +
      '<label>Зона KST<input id="pringInfZone" type="number" min="1" value="' + extra.infZone + '"></label>' +
      '<button type="button" class="pringExtraRefresh">Обновить</button></div>' +
      (inf.notes.length ? '<p class="is-pring-warn">' + escapeHtml(inf.notes.join(" ")) + "</p>" : "") +
      (window.PringSteps && window.PringSteps.plotShell
        ? window.PringSteps.plotShell("Inflation/Deflation Ratio", "pringInfPlot")
        : '<div class="pring-plot-bar"><span class="hint">Три панели: кто обгоняет, само отношение и его моментум.</span><button type="button" class="pring-erase" id="pringInfErase">СТЕРЕТЬ</button></div><div class="pring-plot" id="pringInfPlot"></div>') +
      '<div class="pring-inf-summary" id="pringInfSummary"></div>' +
      '<details class="is-pring-fold" id="pringInfHow"><summary>Как читать</summary>' +
      "<p>Панель A: кто растёт быстрее — сырьё или ОФЗ.</p>" +
      "<p>Панель B: отношение сырьё/ОФЗ. Рост = инфляционный импульс, падение = дезинфляционный.</p>" +
      "<p>Панель C: KST Ratio — скорость изменения отношения. Выше нуля и выше Signal = импульс подтверждён.</p>" +
      "</details>" +
      "</details>"
    );
  }

  function strategyReading(now, weights) {
    if (!now) {
      return '<div class="pring-reading"><p><b>Решение.</b> Сводный сигнал ещё не готов: не хватает ряда KST, Money Flow или Diffusion.</p></div>';
    }
    const kstSide = now.kst == null || now.kst_signal == null
      ? "KST ещё не готов"
      : (now.kst > 0 && now.kst > now.kst_signal
        ? "KST выше нуля и выше Signal"
        : (now.kst < 0 && now.kst < now.kst_signal
          ? "KST ниже нуля и ниже Signal"
          : "KST и Signal расходятся"));
    const scoreTxt = fmt(now.score, 2);
    const thr = fmt(now.threshold, 2);
    let meaning;
    if (now.signal.indexOf("LONG") === 0) {
      meaning = "Score выше порога " + thr + ". Импульс, поток денег и широта вместе дают большинство за акции. Это сводный фон стратегии, не отдельная сделка.";
    } else if (now.defense === "cash") {
      meaning = "Score не выше порога " + thr + ". Стратегия уходит в кэш: рисковая часть не подтверждена.";
    } else {
      meaning = "Score не выше порога " + thr + ". Стратегия уходит в защиту ОФЗ: рисковая часть не подтверждена.";
    }
    const kstMean = now.kst == null
      ? "KST ещё не готов."
      : (now.kst > 0 && now.kst_signal != null && now.kst > now.kst_signal
        ? "KST подтверждает рост цены: импульс в плюсе и выше Signal. Вес в Score 0.55."
        : (now.kst < 0 && now.kst_signal != null && now.kst < now.kst_signal
          ? "KST не подтверждает рост: импульс в минусе и ниже Signal. Вес в Score 0.55."
          : "KST и Signal расходятся: импульс переходный, голос KST слабее чистого бычьего или медвежьего."));
    return (
      '<div class="pring-reading">' +
      "<p><b>Решение.</b> " + escapeHtml(now.signal) + " · Score " + escapeHtml(scoreTxt) + " при пороге " + escapeHtml(thr) + ".</p>" +
      "<p><b>Сейчас.</b> IMOEX " + escapeHtml(fmt(now.price, 2)) +
      ", KST " + escapeHtml(fmt(now.kst, 1)) + " / Signal " + escapeHtml(fmt(now.kst_signal, 1)) +
      " (" + escapeHtml(kstSide) + "), Money Flow " + escapeHtml(now.mf_regime || "—") +
      ", Diffusion " + escapeHtml(fmt(now.diffusion, 1)) + "%.</p>" +
      "<p><b>Что значит сигнал.</b> " + escapeHtml(meaning) + "</p>" +
      "<p><b>KST.</b> " + escapeHtml(kstMean) + "</p>" +
      "<p><b>Money Flow.</b> Режим " + escapeHtml(now.mf_regime || "—") +
      ". Бычий поток значит, что объём поддерживает рост цены. Медвежий — объём не подтверждает рост. Вес 0.20.</p>" +
      "<p><b>Diffusion.</b> " + escapeHtml(fmt(now.diffusion, 1)) +
      "% корзины выше своей средней. Выше 50 широта поддерживает индекс, ниже 50 рост узкий. Вес 0.25.</p>" +
      "<p><b>Подтверждение.</b> Score держится выше порога, KST выше Signal, Diffusion выше 50.</p>" +
      "<p><b>Отмена.</b> Score уходит ниже порога — стратегия переключается в защиту.</p>" +
      "<p><b>Для цикла.</b> Сначала шаги 1–7, затем этот Score. Веса остаются " +
      escapeHtml(String(weights.w_kst)) + " / " + escapeHtml(String(weights.w_mf)) + " / " + escapeHtml(String(weights.w_diff)) +
      ". Масштаб, линия тренда и вертикаль ставятся кнопками над графиком.</p>" +
      '<p class="pring-reading-note">Чтение индикатора, не индивидуальная инвестиционная рекомендация.</p>' +
      "</div>"
    );
  }

  function render(pack, model, weights, metricsPack, state, extra, extras, metricsDate) {
    // Если RGBI нет, защита по умолчанию уходит в кэш, а шапка это показывает.
    const rgbiOk = filledCount(seriesOr(pack.inputs, "rgbi")) >= 60;
    const viewState = Object.assign({}, state);
    const defenseNotes = [];
    if (viewState.defense !== "cash" && !rgbiOk) {
      viewState.defense = "cash";
      defenseNotes.push("RGBI недоступен: защита переключена на кэш.");
    }
    const now = latest(model, weights, state.threshold, viewState, extras.cr.signal);
    const cls = now ? now.tone : "neutral";
    const tail = Math.max(0, model.dates.length - 1300);
    const dates = model.dates.slice(tail);
    const slice = function (arr) { return arr.slice(tail); };
    const warn = (pack.warnings || []).concat(model.warnings || []).concat(defenseNotes);
    return (
      '<p class="pring-question">Что говорит сводный сигнал после шагов 1–7?</p>' +
      '<div class="is-pring-signal ' + cls + '"><div><div>Сводный сигнал · ' + escapeHtml(now ? now.as_of : "—") +
      '</div><strong>' + escapeHtml(now ? now.signal : "—") + "</strong></div><div>Score " + fmt(now && now.score, 2) +
      " · IMOEX " + fmt(now && now.price, 2) + " · KST " + fmt(now && now.kst, 1) +
      " · Порог Score: " + fmt(now && now.threshold, 2) +
      " · защита " + escapeHtml(now && now.defense === "cash" ? "кэш" : "ОФЗ") +
      " · Diffusion " + fmt(now && now.diffusion, 1) + "% · MF " + escapeHtml(now ? now.mf_regime : "—") + "</div></div>" +
      descriptionBlock(pack, weights, metricsPack, state, metricsDate) +
      '<details class="pring-params"><summary>Параметры стратегии</summary>' +
      '<div class="is-pring-controls">' +
      '<label>Прокси-ставка<select id="pringRate"><option value="ruonia">RUONIA</option><option value="ofz1y">ОФЗ 1Y</option><option value="key">Ключевая ставка</option></select></label>' +
      '<label>Порог Score<input id="pringThreshold" type="number" step="0.05" min="0.1" max="0.9" value="' + state.threshold + '"></label>' +
      '<label>Защитный актив<select id="pringDefense"><option value="ofz">ОФЗ (RGBI)</option><option value="cash">Кэш (0%)</option></select></label>' +
      '<label><input id="pringLongOnly" type="checkbox"' + (state.longOnly === false ? "" : " checked") + "> Только LONG / защита (без шортов)</label>" +
      '<label><input id="pringCrFilter" type="checkbox"' + (state.crFilter ? " checked" : "") + "> LONG только при Risk-On</label>" +
      '<p class="hint">Порог 0.5–0.6 уменьшает число сделок и повышает качество сигналов. Порог 0.3 — более агрессивный режим.</p>' +
      '<label>Корзина Diffusion<input id="pringBasket" type="text" value="' + escapeHtml(state.tickers.join(",")) + '"></label>' +
      '<label>ROC KST<input id="pringKstRoc" type="text" value="' + state.kstRoc.join(",") + '"></label>' +
      '<label>SMA KST<input id="pringKstSma" type="text" value="' + state.kstSma.join(",") + '"></label>' +
      '<label>Signal<input id="pringSignal" type="number" min="2" value="' + state.kstSignal + '"></label>' +
      '<label>ROC MF<input id="pringMfRoc" type="number" min="2" value="' + state.mfRoc + '"></label>' +
      '<label>SMA MF<input id="pringMfSma" type="number" min="2" value="' + state.mfSma + '"></label>' +
      '<label>SMA Diffusion<input id="pringDiffSma" type="number" min="2" value="' + state.diffSma + '"></label>' +
      '<label>Сглаживание<input id="pringDiffSmooth" type="number" min="1" value="' + state.diffSmooth + '"></label>' +
      '<button type="button" id="pringRefresh">Обновить</button>' +
      "</div></details>" +
      (warn.length ? '<ul class="pring-notes">' + warn.slice(0, 6).map(function (note) {
        var text = String(note);
        if (/ISS|urlopen|timed out/i.test(text)) {
          var name = text.split(":")[0];
          if (!name || name.length >= 40 || /https?|не удалось/i.test(name)) name = "Ряд";
          text = name + ": свежая загрузка ISS не удалась, показан сохранённый ряд.";
        }
        return "<li>" + escapeHtml(text) + "</li>";
      }).join("") + "</ul>" : "") +
      strategyReading(now, weights) +
      '<div class="is-pring-charts">' +
      chart("IMOEX", dates, [
        { name: "IMOEX", values: slice(model.close), color: "#1a2744", width: 1.8 },
      ]) +
      chart("KST", dates, [
        { name: "KST", values: slice(model.kst), color: "#1a2744" },
        { name: "Signal", values: slice(model.kstSignal), color: "#d97706", dash: "2 2" },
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
      threshold: Math.min(0.9, Math.max(0.1, num(text("pringThreshold", String(defaults.threshold || 0.5))) || 0.5)),
      defense: text("pringDefense", "ofz"),
      longOnly: !(host.querySelector("#pringLongOnly") && !host.querySelector("#pringLongOnly").checked),
      crFilter: !!(host.querySelector("#pringCrFilter") && host.querySelector("#pringCrFilter").checked),
      bfTickers: text("pringBfBasket", (pack.bf_basket || []).join(",")).split(/[^A-Za-z0-9]+/).map(function (t) { return t.toUpperCase(); }).filter(Boolean),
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
      infNum: text("pringInfNum", "COMPOSITE").toUpperCase(),
      infDen: text("pringInfDen", "RGBI").toUpperCase(),
      infWOg: num(text("pringInfWOg", "0.5")),
      infWMm: num(text("pringInfWMm", "0.5")),
      infRoc: ints("pringInfRoc", [10, 15, 20, 30]),
      infSma: ints("pringInfSma", [10, 10, 10, 15]),
      infSignal: num(text("pringInfSignal", "9")) || 9,
      infRatioSma: num(text("pringInfRatioSma", "50")) || 50,
      infZone: num(text("pringInfZone", "20")) || 20,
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

  function pctChangeAt(values, bars) {
    const last = lastFinite(values);
    if (!last || last.i < bars) return null;
    const prev = values[last.i - bars];
    if (prev == null || !prev) return null;
    return (last.v / prev - 1) * 100;
  }

  function inflationSummary(dates, inf, extra) {
    // Сводка читает уже посчитанные ряды. Формулы Ratio и KST не меняются.
    const ratio = inf.ratio || [];
    const last = lastFinite(ratio);
    const ch3 = pctChangeAt(ratio, 63);
    const ch12 = pctChangeAt(ratio, 252);
    let peak = null;
    let peakDate = null;
    for (let i = 0; i < dates.length; i++) {
      if (dates[i] < "2021-01-01" || ratio[i] == null) continue;
      if (peak == null || ratio[i] > peak) {
        peak = ratio[i];
        peakDate = dates[i];
      }
    }
    const drop = last && peak ? (last.v / peak - 1) * 100 : null;
    const kst = lastFinite(inf.kst || []);
    const signal = lastFinite(inf.signalKst || []);
    let crossed = false;
    if (kst && signal && kst.i > 0 && inf.kst[kst.i - 1] != null && inf.signalKst[signal.i - 1] != null) {
      const prev = inf.kst[kst.i - 1] - inf.signalKst[signal.i - 1];
      const now = kst.v - signal.v;
      crossed = prev === 0 || now === 0 || prev * now < 0;
    }
    const ratioSma = sma(ratio, extra.infRatioSma || 50);
    const smaLast = lastFinite(ratioSma);
    const ratioUp = last && last.i > 0 && ratio[last.i - 1] != null && last.v > ratio[last.i - 1];
    let regime = "инфляционный импульс не подтверждён";
    if (kst && signal && kst.v > 0 && kst.v > signal.v) regime = "инфляционный импульс подтверждён";
    // Один дневной отскок при KST ниже нуля ещё не разворот. Нужен Ratio выше своей SMA.
    else if (ratioUp && last && smaLast && last.v > smaLast.v) regime = "разворот вверх";
    const stronger = ch3 != null ? ch3 >= 0 : (last && peak ? last.v >= peak * 0.98 : false);
    const meaning = stronger
      ? "сырьё сильнее ОФЗ; для сырьевых акций (LKOH, GAZP, GMKN) фон благоприятный"
      : "сырьё слабее ОФЗ; для сырьевых акций (LKOH, GAZP, GMKN) фон неблагоприятный";
    const stamp = last ? dates[last.i] : "—";
    return (
      "<p>Ratio сейчас: " + fmt(last && last.v, 4) +
      ", изменение за 3м: " + fmt(ch3, 2) + "%, за 12м: " + fmt(ch12, 2) + "%.</p>" +
      "<p>Максимум с 2021: " + fmt(peak, 4) + (peakDate ? " (" + escapeHtml(peakDate) + ")" : "") +
      ", текущее падение от максимума: " + fmt(drop, 2) + "%.</p>" +
      "<p>KST Ratio: " + fmt(kst && kst.v, 2) + " (" + (kst && kst.v > 0 ? "выше нуля" : "ниже нуля") +
      "), Signal: " + fmt(signal && signal.v, 2) + ", пересечение: " + (crossed ? "да" : "нет") + ".</p>" +
      "<p>Режим: " + regime + ".</p>" +
      "<p>Что это значит: " + meaning + ".</p>" +
      "<p>Как читать KST Ratio: выше нуля и выше Signal — инфляционный импульс подтверждён. Ниже нуля и ниже Signal — импульс слабый. Если линия и Signal расходятся, отношение в переходе. Один дневной отскок Ratio при KST ниже нуля ещё не разворот: нужно Ratio выше своей средней.</p>" +
      "<p>Дата последнего бара: " + escapeHtml(stamp) + ".</p>"
    );
  }

  function mountInflationPlot(host, dates, inf, extra) {
    const summary = host.querySelector("#pringInfSummary");
    if (summary) summary.innerHTML = inflationSummary(dates, inf, extra);
    const el = host.querySelector("#pringInfPlot");
    if (!el) return;
    if (!window.Plotly) {
      el.innerHTML = '<p class="is-pring-warn">Plotly не загружен, график отношения недоступен.</p>';
      return;
    }
    const tail = Math.max(0, dates.length - 1300);
    const x = dates.slice(tail);
    const cut = function (arr) { return (arr || []).slice(tail); };
    const commodity = index100(cut(inf.commodity));
    const bonds = index100(cut(inf.denom));
    const ratio = cut(inf.ratio);
    const ratioSma = sma(ratio, extra.infRatioSma || 50);
    const kst = cut(inf.kst);
    const signal = cut(inf.signalKst);
    const zone = extra.infZone == null ? 20 : extra.infZone;
    // Короткий пунктир не сливается в прямую. Математика рядов та же.
    const dashLine = function (name, values, color) {
      return {
        type: "scatter", mode: "lines", name: name, x: x, y: values,
        opacity: 0.8,
        line: { color: color, width: 1.0, dash: "dot" },
      };
    };
    const solid = function (name, values, color) {
      return {
        type: "scatter", mode: "lines", name: name, x: x, y: values,
        line: { color: color, width: 1.25 },
      };
    };
    let kMax = zone;
    let kMin = -zone;
    kst.concat(signal).forEach(function (v) {
      if (v == null) return;
      if (v > kMax) kMax = v;
      if (v < kMin) kMin = v;
    });
    const traces = [
      Object.assign(solid("Сырьё, база 100", commodity, "#111111"), { xaxis: "x", yaxis: "y" }),
      Object.assign(dashLine(inf.den + ", база 100", bonds, "#d97706"), { xaxis: "x", yaxis: "y" }),
      Object.assign(solid("Ratio", ratio, "#1565c0"), { xaxis: "x", yaxis: "y2" }),
      // SMA остаётся как есть; лёгкая заливка только показывает расстояние до Ratio.
      { type: "scatter", mode: "lines", name: "Ratio для заливки", x: x, y: ratio, yaxis: "y2", line: { width: 0 }, showlegend: false, hoverinfo: "skip" },
      { type: "scatter", mode: "lines", name: "Отклонение от SMA", x: x, y: ratioSma, yaxis: "y2", fill: "tonexty", fillcolor: "rgba(21,101,192,0.08)", line: { width: 0 }, showlegend: false, hoverinfo: "skip" },
      Object.assign(dashLine("SMA(" + (extra.infRatioSma || 50) + ")", ratioSma, "#6b7280"), { xaxis: "x", yaxis: "y2", line: { color: "#6b7280", width: 1.0, dash: "dashdot" } }),
      Object.assign(solid("KST Ratio (моментум отношения)", kst, "#1a2744"), { xaxis: "x", yaxis: "y3" }),
      Object.assign(dashLine("Signal (SMA " + (extra.infSignal || 9) + ")", signal, "#b91c1c"), { xaxis: "x", yaxis: "y3" }),
    ];
    const layout = {
      height: 620,
      margin: { l: 58, r: 16, t: 28, b: 32 },
      paper_bgcolor: "#fff",
      plot_bgcolor: "#fff",
      hovermode: "x unified",
      legend: { orientation: "h", y: 1.08, font: { size: 10 } },
      xaxis: { anchor: "y3" },
      yaxis: { domain: [0.70, 1], title: { text: "База 100", font: { size: 10 } } },
      yaxis2: { domain: [0.36, 0.66], title: { text: "Ratio (сырьё / ОФЗ)", font: { size: 10 } } },
      yaxis3: { domain: [0, 0.32], title: { text: "KST Ratio", font: { size: 10 } }, zeroline: false },
      annotations: [
        { text: "Сырьё (композит) vs ОФЗ (нормировано, база 100) · Кто кого обгоняет", xref: "paper", yref: "paper", x: 0, y: 1.02, showarrow: false, font: { size: 11 } },
        { text: "Отношение Сырьё / ОФЗ (Ratio) + SMA(" + (extra.infRatioSma || 50) + ") · Растёт — инфляционный импульс, падает — дезинфляционный", xref: "paper", yref: "paper", x: 0, y: 0.68, showarrow: false, font: { size: 11 } },
        { text: "KST Ratio + Signal (нулевая линия)", xref: "paper", yref: "paper", x: 0, y: 0.34, showarrow: false, font: { size: 11 } },
      ],
      shapes: [
        { type: "rect", xref: "paper", yref: "y3", x0: 0, x1: 1, y0: zone, y1: kMax, fillcolor: "rgba(30,122,70,0.12)", line: { width: 0 } },
        { type: "rect", xref: "paper", yref: "y3", x0: 0, x1: 1, y0: kMin, y1: -zone, fillcolor: "rgba(185,28,28,0.12)", line: { width: 0 } },
        { type: "line", xref: "paper", yref: "y3", x0: 0, x1: 1, y0: 0, y1: 0, line: { color: "#6b7280", width: 1 } },
        { type: "line", xref: "paper", yref: "y3", x0: 0, x1: 1, y0: zone, y1: zone, line: { color: "#1e7a46", width: 1, dash: "dot" } },
        { type: "line", xref: "paper", yref: "y3", x0: 0, x1: 1, y0: -zone, y1: -zone, line: { color: "#b91c1c", width: 1, dash: "dot" } },
      ],
    };
    layout.height = 760;
    layout.dragmode = "zoom";
    const config = {
      editable: true,
      edits: { axisTitleText: false, titleText: false, annotationText: false, shapePosition: true },
      responsive: true,
      displaylogo: false,
      scrollZoom: true,
      modeBarButtonsToAdd: ["drawline", "eraseshape"],
    };
    window.Plotly.newPlot(el, traces, layout, config).then(function (gd) {
      gd._pringAutoShapes = JSON.parse(JSON.stringify(gd.layout.shapes || []));
      gd._pringAutoAnnotations = JSON.parse(JSON.stringify(gd.layout.annotations || []));
      gd._pringMode = "zoom";
      gd._pringRows = 3;
      if (window.PringSteps && window.PringSteps.applyChartRange) window.PringSteps.applyChartRange(gd);
      if (gd.on) {
        gd.on("plotly_relayout", function (ev) {
          if (window.PringSteps && window.PringSteps.syncRangeFrom) window.PringSteps.syncRangeFrom(gd, ev);
        });
      }
      if (window.PringSteps && window.PringSteps.bindTools) {
        window.PringSteps.bindTools(host);
        window.PringSteps.bindErase(host);
      }
    });
  }

  function mountLegacyPlots(host) {
    const jobs = legacyPlots.slice();
    legacyPlots = [];
    legacySeq = 0;
    if (!window.PringSteps || typeof window.PringSteps.drawPlot !== "function") return;
    jobs.forEach(function (job) {
      const traces = job.series.map(function (s) {
        return {
          type: "scatter",
          mode: "lines",
          name: s.name,
          x: job.dates,
          y: s.values,
          line: { color: s.color, width: s.dash ? 1.1 : (s.width || 1.6), dash: s.dash ? "dot" : "solid" },
        };
      });
      const hlines = (job.opts.hlines || []).map(function (line) { return line.value; });
      window.PringSteps.drawPlot(job.id, [{ title: job.title, traces: traces, hlines: hlines }]);
    });
    window.PringSteps.bindTools(host);
    window.PringSteps.bindErase(host);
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
    const shown = metricsPack || pack.backtest;
    legacyPlots = [];
    legacySeq = 0;
    host.innerHTML = render(pack, model, weights, shown, state, extra, extras, metricsDate || pack.metrics_as_of);
    restoreOpen(host, opened);
    mountLegacyPlots(host);
    mountInflationPlot(host, model.dates, extras.inf, extra);
    if (window.PringSteps && window.PringSteps.checklistHtml && !host.querySelector(".pring-checklist")) {
      host.insertAdjacentHTML("afterbegin", window.PringSteps.checklistHtml(pack));
    }
    const rate = host.querySelector("#pringRate");
    if (rate) rate.value = state.rate;
    const weekly = host.querySelector("#pringYmWeekly");
    if (weekly) weekly.value = extra.ymWeekly ? "1" : "0";
    const defense = host.querySelector("#pringDefense");
    if (defense) defense.value = state.defense === "cash" ? "cash" : "ofz";
    const infNum = host.querySelector("#pringInfNum");
    if (infNum) infNum.value = extra.infNum || "COMPOSITE";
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
          const nextExtra = extraDefaults(nextState);
          const nextCr = confidenceModel(pack.inputs, nextModel, nextExtra);
          const pos = positions(nextModel, nextWeights, nextState.threshold, nextState, nextCr.signal);
          const rgbi = seriesOr(pack.inputs, "rgbi");
          const defense = nextState.defense === "ofz" && filledCount(rgbi) >= 60 ? "ofz" : "cash";
          const nextMetrics = {
            cash: regimeMetrics(nextModel.close, null, pos, nextModel.dates, "cash"),
            ofz: regimeMetrics(nextModel.close, rgbi, pos, nextModel.dates, defense === "ofz" ? "ofz" : "cash"),
            buy_hold: buyHoldMetrics(nextModel.close, nextModel.dates),
            thresholds: {},
          };
          [0.3, 0.5, 0.6].forEach(function (level) {
            const levelPos = positions(nextModel, nextWeights, level, nextState, nextCr.signal);
            nextMetrics.thresholds[level.toFixed(1)] = {
              cash: regimeMetrics(nextModel.close, null, levelPos, nextModel.dates, "cash"),
              ofz: regimeMetrics(nextModel.close, rgbi, levelPos, nextModel.dates, defense === "ofz" ? "ofz" : "cash"),
            };
          });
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
    const initial = {
      rate: (pack.rate && pack.rate.id) || "ruonia",
      threshold: defaults.threshold || 0.5,
      tickers: pack.basket || [],
      bfTickers: pack.bf_basket || [],
      defense: "ofz",
      longOnly: true,
      crFilter: false,
      infNum: "COMPOSITE",
      kstRoc: defaults.kst_roc || [10, 15, 20, 30],
      kstSma: defaults.kst_sma || [10, 10, 10, 15],
      kstSignal: defaults.kst_signal || 9,
      mfRoc: defaults.mf_roc || 9,
      mfSma: defaults.mf_sma || 6,
      diffSma: defaults.diff_sma || 40,
      diffSmooth: defaults.diff_smooth || 10,
    };
    // Шаги открывают отдельные экраны. Исходная панель стратегии остаётся на шаге 8.
    if (window.PringSteps && typeof window.PringSteps.attach === "function") {
      window.PringSteps.attach(host, pack, function (legacyHost) {
        draw(legacyHost, pack, initial);
      });
      return;
    }
    draw(host, pack, initial);
  }

  window.PringStrategy = { mount: mount };
})();
