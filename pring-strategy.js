/* Стратегия Мартина Принга: KST + Money Flow + Diffusion на IMOEX */
(function () {
  "use strict";

  function num(v) {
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
    const kstRoc = params.kstRoc;
    const kstSma = params.kstSma;
    let kst = new Array(close.length).fill(0);
    let kstReady = new Array(close.length).fill(true);
    kstRoc.forEach(function (rocN, idx) {
      const part = sma(roc(close, rocN), kstSma[idx]);
      for (let i = 0; i < close.length; i++) {
        if (part[i] == null) kstReady[i] = false;
        else kst[i] += part[i] * (idx + 1);
      }
    });
    for (let i = 0; i < kst.length; i++) if (!kstReady[i]) kst[i] = null;
    const kstSignal = sma(kst, params.kstSignal);

    const mf = close.map(function (px, i) {
      return px != null && rate[i] ? px / rate[i] : null;
    });
    const momMf = sma(roc(mf, params.mfRoc), params.mfSma);
    const momPx = sma(roc(close, params.mfRoc), params.mfSma);

    const tickers = params.tickers;
    const flags = [];
    tickers.forEach(function (ticker) {
      const raw = ((inputs.basket || {})[ticker] || []).map(num);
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

  function weightGrid() {
    const out = [];
    for (let k = 30; k <= 60; k += 5) {
      for (let m = 15; m <= 40; m += 5) {
        const d = 100 - k - m;
        if (d >= 10 && d <= 40) out.push([k / 100, m / 100, d / 100]);
      }
    }
    return out;
  }

  function metrics(close, position, dates) {
    const rets = [];
    const pos = [];
    for (let i = 1; i < close.length; i++) {
      const held = position[i - 1];
      const prev = close[i - 1];
      if (held == null || prev == null || close[i] == null) continue;
      const year = dates[i].slice(0, 4);
      rets.push({ year: year, ret: held * (close[i] / prev - 1), pos: held });
    }
    function pack(rows) {
      if (!rows.length) return { cagr: null, sharpe: null, maxdd: null, win_rate: null, trades: 0 };
      let equity = 1;
      let peak = 1;
      let maxdd = 0;
      let sum = 0;
      let sum2 = 0;
      rows.forEach(function (row) {
        equity *= 1 + row.ret;
        peak = Math.max(peak, equity);
        maxdd = Math.min(maxdd, equity / peak - 1);
        sum += row.ret;
        sum2 += row.ret * row.ret;
      });
      const mean = sum / rows.length;
      const variance = Math.max(0, sum2 / rows.length - mean * mean);
      const sharpe = variance > 0 ? (mean / Math.sqrt(variance)) * Math.sqrt(252) : 0;
      const years = rows.length / 252;
      const cagr = equity > 0 ? Math.pow(equity, 1 / years) - 1 : -1;
      let trades = [];
      let prev = 0;
      let startEq = 1;
      let eq = 1;
      rows.forEach(function (row) {
        const before = eq;
        eq *= 1 + row.ret;
        if (row.pos !== prev) {
          if (prev !== 0) trades.push(before / startEq - 1);
          if (row.pos !== 0) startEq = before;
          prev = row.pos;
        }
      });
      if (prev !== 0) trades.push(eq / startEq - 1);
      const wins = trades.filter(function (x) { return x > 0; }).length;
      return {
        cagr: cagr,
        sharpe: sharpe,
        maxdd: maxdd,
        win_rate: trades.length ? wins / trades.length : null,
        trades: trades.length,
      };
    }
    const ins = rets.filter(function (row) { return row.year <= "2020"; });
    const oos = rets.filter(function (row) { return row.year >= "2021"; });
    return { in_sample: pack(ins), out_of_sample: pack(oos) };
  }

  function fit(model, threshold) {
    const grid = weightGrid();
    let best = null;
    const ranked = [];
    grid.forEach(function (weights) {
      const position = model.kstSig.map(function (k, i) {
        if (k == null || model.mfSig[i] == null || model.diffSig[i] == null) return null;
        const score = weights[0] * k + weights[1] * model.mfSig[i] + weights[2] * model.diffSig[i];
        if (score > threshold) return 1;
        if (score < -threshold) return -1;
        return 0;
      });
      const met = metrics(model.close, position, model.dates);
      const row = { w_kst: weights[0], w_mf: weights[1], w_diff: weights[2], in_sample: met.in_sample, out_of_sample: met.out_of_sample };
      ranked.push(row);
      const sharpe = met.in_sample.sharpe == null ? -999 : met.in_sample.sharpe;
      const maxdd = met.in_sample.maxdd == null ? -999 : met.in_sample.maxdd;
      const eligible = maxdd >= -0.25 ? 1 : 0;
      const key = [eligible, sharpe, met.in_sample.cagr || -999, maxdd];
      if (!best || key[0] > best.key[0] || (key[0] === best.key[0] && (key[1] > best.key[1] || (key[1] === best.key[1] && key[2] > best.key[2])))) {
        best = { key: key, row: row };
      }
    });
    ranked.sort(function (a, b) {
      const ae = (a.in_sample.maxdd || -1) >= -0.25 ? 1 : 0;
      const be = (b.in_sample.maxdd || -1) >= -0.25 ? 1 : 0;
      if (be !== ae) return be - ae;
      return (b.in_sample.sharpe || -999) - (a.in_sample.sharpe || -999);
    });
    return {
      selected: best.row,
      top10: ranked.slice(0, 10),
      constraint_met: (best.row.in_sample.maxdd || -1) >= -0.25,
    };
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

  function chart(title, dates, series) {
    const w = 920;
    const h = 220;
    const pad = { l: 46, r: 12, t: 22, b: 22 };
    const vals = [];
    series.forEach(function (s) {
      s.values.forEach(function (v) { if (v != null) vals.push(v); });
    });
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
    const yTicks = [hi, (hi + lo) / 2, lo].map(function (v, i) {
      const y = pad.t + ((hi - v) / (hi - lo)) * (h - pad.t - pad.b);
      return '<text x="4" y="' + (y + 3) + '" class="is-symbol-axis">' + v.toFixed(1) + "</text>";
    }).join("");
    const legend = series.map(function (s) {
      return '<span style="color:' + s.color + '">' + escapeHtml(s.name) + "</span>";
    }).join(" · ");
    return (
      '<div><div class="hint"><b>' + escapeHtml(title) + "</b> · " + legend + "</div>" +
      '<svg class="is-pring-svg" viewBox="0 0 ' + w + " " + h + '" role="img" aria-label="' + escapeHtml(title) + '">' +
      yTicks + lines +
      '<text x="' + pad.l + '" y="' + (h - 6) + '" class="is-symbol-axis">' + escapeHtml(dates[0] || "") + "</text>" +
      '<text x="' + (w - pad.r - 72) + '" y="' + (h - 6) + '" class="is-symbol-axis">' + escapeHtml(dates[dates.length - 1] || "") + "</text>" +
      "</svg></div>"
    );
  }

  function metricRows(label, m) {
    return (
      "<tr><td>" + escapeHtml(label) + "</td><td>" + pct(m.cagr) + "</td><td>" + fmt(m.sharpe, 2) +
      "</td><td>" + pct(m.maxdd) + "</td><td>" + pct(m.win_rate) + "</td><td>" + (m.trades == null ? "—" : m.trades) + "</td></tr>"
    );
  }

  function render(pack, model, fitResult, state) {
    const now = latest(model, fitResult.selected, state.threshold);
    const cls = now ? now.signal.toLowerCase() : "neutral";
    const tail = Math.max(0, model.dates.length - 1300);
    const dates = model.dates.slice(tail);
    const slice = function (arr) { return arr.slice(tail); };
    const rateLabels = { ruonia: "RUONIA", ofz1y: "ОФЗ 1Y", key: "ключевая ставка ЦБ" };
    const w = fitResult.selected;
    const warn = (pack.warnings || []).concat(model.warnings || []);
    return (
      '<div class="is-pring-signal ' + cls + '"><div><div>Сводный сигнал · ' + escapeHtml(now ? now.as_of : "—") +
      '</div><strong>' + escapeHtml(now ? now.signal : "—") + "</strong></div><div>Score " + fmt(now && now.score, 2) +
      " · IMOEX " + fmt(now && now.price, 2) + " · KST " + fmt(now && now.kst, 1) +
      " · Diffusion " + fmt(now && now.diffusion, 1) + "% · MF " + escapeHtml(now ? now.mf_regime : "—") + "</div></div>" +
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
      "<h4>Веса и бэктест</h4>" +
      "<p class=\"hint\">Выбрано на in-sample 2015–2020: KST " + fmt(w.w_kst, 2) +
      " · Money Flow " + fmt(w.w_mf, 2) + " · Diffusion " + fmt(w.w_diff, 2) +
      ". Прокси: " + escapeHtml(rateLabels[state.rate] || state.rate) +
      ". Критерий: максимум Sharpe при MaxDD не хуже −25%" +
      (fitResult.constraint_met ? "." : ". Ограничение −25% на in-sample не выполнено, взят лучший Sharpe.") +
      "</p>" +
      '<table class="is-pring-table"><thead><tr><th>Период</th><th>CAGR</th><th>Sharpe</th><th>MaxDD</th><th>Win rate</th><th>Сделки</th></tr></thead><tbody>' +
      metricRows("2015–2020", w.in_sample) +
      metricRows("2021–2026", w.out_of_sample) +
      "</tbody></table>" +
      "<h4>Топ-10 комбинаций</h4>" +
      '<table class="is-pring-table"><thead><tr><th>KST</th><th>MF</th><th>Diff</th><th>Sharpe IS</th><th>MaxDD IS</th><th>Sharpe OOS</th><th>MaxDD OOS</th></tr></thead><tbody>' +
      fitResult.top10.map(function (row) {
        return "<tr><td>" + fmt(row.w_kst, 2) + "</td><td>" + fmt(row.w_mf, 2) + "</td><td>" + fmt(row.w_diff, 2) +
          "</td><td>" + fmt(row.in_sample.sharpe, 2) + "</td><td>" + pct(row.in_sample.maxdd) +
          "</td><td>" + fmt(row.out_of_sample.sharpe, 2) + "</td><td>" + pct(row.out_of_sample.maxdd) + "</td></tr>";
      }).join("") +
      "</tbody></table>" +
      '<details><summary>Описание стратегии</summary>' +
      "<p><b>Название:</b> Стратегия Мартина Принга (Martin Pring Strategy)</p>" +
      "<p><b>Рынок:</b> РФ (IMOEX + корзина акций Мосбиржи)</p>" +
      "<p><b>Тип:</b> Моментум + межрыночный режим + широта рынка</p>" +
      "<p><b>Суть:</b> стратегия объединяет три индикатора Мартина Принга в единый балл. " +
      "KST (Know Sure Thing) — моментум цены, вес " + fmt(w.w_kst, 2) + ". " +
      "Pring Money Flow — межрыночный режим (IMOEX / " + escapeHtml(rateLabels[state.rate] || state.rate) + "), вес " + fmt(w.w_mf, 2) + ". " +
      "Diffusion — широта рынка (доля акций корзины выше SMA" + state.diffSma + "), вес " + fmt(w.w_diff, 2) + ".</p>" +
      "<p><b>Сигнал:</b> Score = W_kst×KST + W_mf×MF + W_diff×Diff, каждый компонент в [−1; +1]. " +
      "LONG при Score &gt; +" + fmt(state.threshold, 2) + ", SHORT при Score &lt; −" + fmt(state.threshold, 2) + ", иначе NEUTRAL.</p>" +
      "<p><b>Прокси-ставка:</b> " + escapeHtml(pack.rate && pack.rate.why || "") + "</p>" +
      "<p><b>Веса:</b> " + fmt(w.w_kst, 2) + " / " + fmt(w.w_mf, 2) + " / " + fmt(w.w_diff, 2) +
      " подобраны бэктестом на IMOEX 2015–2020 и проверены на 2021–2026.</p>" +
      "<p><b>Метрики бэктеста:</b> in-sample CAGR " + pct(w.in_sample.cagr) + ", Sharpe " + fmt(w.in_sample.sharpe, 2) +
      ", MaxDD " + pct(w.in_sample.maxdd) + ", win rate " + pct(w.in_sample.win_rate) + ", сделок " + w.in_sample.trades +
      ". Out-of-sample CAGR " + pct(w.out_of_sample.cagr) + ", Sharpe " + fmt(w.out_of_sample.sharpe, 2) +
      ", MaxDD " + pct(w.out_of_sample.maxdd) + ", win rate " + pct(w.out_of_sample.win_rate) + ", сделок " + w.out_of_sample.trades + ".</p>" +
      "<p><b>Риски:</b> российский рынок структурно изменился после 2022 года. " +
      "Прокси-ставка может быть ступенчатой — сигнал Money Flow запаздывает. " +
      "Diffusion на корзине меньше 20 акций шумен. " +
      "Веса — результат бэктеста, не гарантия будущей доходности.</p>" +
      "</details>" +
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
    };
  }

  function draw(host, pack, state) {
    if (!pack || !pack.inputs) {
      host.innerHTML = '<p class="hint">Нет рядов стратегии Принга. Пересоберите дашборд.</p>';
      return;
    }
    const model = compute(pack.inputs, state);
    if (!model.kst) {
      host.innerHTML = '<p class="is-pring-warn">' + escapeHtml((model.warnings || []).join(" ")) + "</p>";
      return;
    }
    const result = fit(model, state.threshold);
    host.innerHTML = render(pack, model, result, state);
    const rate = host.querySelector("#pringRate");
    if (rate) rate.value = state.rate;
    const button = host.querySelector("#pringRefresh");
    if (button) {
      button.addEventListener("click", function () {
        draw(host, pack, readState(pack, host));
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
