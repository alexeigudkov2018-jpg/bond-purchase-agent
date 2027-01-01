/* Ричард Вайкофф: торговый диапазон, 4 фазы, Spring / UTAD / SOS / SOW */
(function (global) {
  "use strict";

  const WY = global.Wyckoff || {};
  const PHASES = {
    accumulation: "Накопление (Accumulation)",
    markup: "Рост (Markup)",
    distribution: "Распределение (Distribution)",
    markdown: "Падение (Markdown)",
  };

  let on = false;
  let host = null;
  let volChart = null;
  let volHist = null;
  let volSma = null;
  let volObv = null;
  let supportLine = null;
  let resistLine = null;
  let priceLines = [];
  let lastPack = null;

  function num(v) {
    const n = Number(v);
    return Number.isFinite(n) ? n : null;
  }

  function sma(values, period) {
    const out = new Array(values.length).fill(null);
    let sum = 0;
    let count = 0;
    const queue = [];
    for (let i = 0; i < values.length; i++) {
      const v = values[i];
      queue.push(v);
      if (v != null) {
        sum += v;
        count += 1;
      }
      if (queue.length > period) {
        const old = queue.shift();
        if (old != null) {
          sum -= old;
          count -= 1;
        }
      }
      if (queue.length === period && count === period) out[i] = sum / period;
    }
    return out;
  }

  function percentile(sorted, p) {
    if (!sorted.length) return null;
    const idx = Math.min(sorted.length - 1, Math.max(0, Math.round((sorted.length - 1) * p)));
    return sorted[idx];
  }

  function detectRange(bars) {
    const n = bars.length;
    if (n < 20) return null;
    const looks = [];
    for (let look = 40; look <= 80; look += 10) {
      if (n >= look) looks.push(look);
    }
    if (!looks.length) looks.push(n);
    let best = null;
    for (let endBack = 0; endBack <= 12; endBack++) {
      const end = n - endBack;
      looks.forEach((look) => {
        if (end < look) return;
        const start = end - look;
        const win = bars.slice(start, end);
        const lows = win.map((b) => b.low).slice().sort((a, b) => a - b);
        const highs = win.map((b) => b.high).slice().sort((a, b) => a - b);
        const support = percentile(lows, 0.10);
        const resistance = percentile(highs, 0.90);
        if (!(resistance > support)) return;
        const width = resistance - support;
        const inside = win.filter((b) => b.close >= support && b.close <= resistance).length / win.length;
        const drift = Math.abs(win[win.length - 1].close - win[0].close) / width;
        const score = inside - 0.22 * Math.min(drift, 2.5) - endBack * 0.004;
        if (!best || score > best.score) {
          best = {
            startIndex: start,
            endIndex: end - 1,
            look: look,
            support: support,
            resistance: resistance,
            width: width,
            inside: inside,
            score: score,
            startTime: win[0].time,
            endTime: win[win.length - 1].time,
          };
        }
      });
    }
    return best;
  }

  function phaseOf(bars, range) {
    const last = bars[bars.length - 1];
    const recent = bars.slice(-3);
    const holdUp = recent.filter((b) => b.close > range.resistance).length >= 2;
    const holdDn = recent.filter((b) => b.close < range.support).length >= 2;
    if (holdUp || last.close > range.resistance) return "markup";
    if (holdDn || last.close < range.support) return "markdown";
    const before = bars[Math.max(0, range.startIndex - 12)] || bars[0];
    const start = bars[range.startIndex] || before;
    if (before && start && before.close > start.close) return "accumulation";
    if (before && start && before.close < start.close) return "distribution";
    return last.close >= (range.support + range.resistance) / 2 ? "distribution" : "accumulation";
  }

  function analyze(bars) {
    const rows = (bars || []).filter((b) => b && num(b.close) != null && num(b.high) != null && num(b.low) != null);
    const empty = { ok: false, phase: null, phaseLabel: "н/д", range: null, events: [], volume: [], volSma: [] };
    if (rows.length < 20) return empty;
    const range = detectRange(rows);
    if (!range) return empty;
    const volumes = rows.map((b) => {
      const v = num(b.volume);
      return v != null && v >= 0 ? v : null;
    });
    const volAvg = sma(volumes, 20);
    const phase = phaseOf(rows, range);
    const events = [];
    const from = Math.max(1, range.startIndex);
    for (let i = from; i < rows.length; i++) {
      const bar = rows[i];
      const span = Math.max(bar.high - bar.low, 1e-9);
      const vol = volumes[i];
      const avg = volAvg[i];
      const volUp = avg != null && vol != null && vol >= avg * 1.15;
      const volSpike = avg != null && vol != null && vol >= avg * 1.5;
      if (bar.low < range.support && bar.close > range.support) {
        const wick = (Math.min(bar.open, bar.close) - bar.low) / span;
        if (volUp || wick >= 0.45 || bar.close >= range.support) {
          events.push({
            kind: "SPRING",
            index: i,
            time: bar.time,
            low: bar.low,
            close: bar.close,
            volume: vol,
            volSma: avg,
            confirmed: !!(volUp || wick >= 0.45),
          });
        }
      }
      if (bar.high > range.resistance && bar.close < range.resistance) {
        events.push({
          kind: "UTAD",
          index: i,
          time: bar.time,
          high: bar.high,
          close: bar.close,
          volume: vol,
          volSma: avg,
          confirmed: !!volUp,
        });
      }
      const next = rows[i + 1];
      const heldUp = bar.close > range.resistance && (!next || next.close > range.resistance || bar.close >= range.resistance + range.width * 0.08);
      const heldDn = bar.close < range.support && (!next || next.close < range.support || bar.close <= range.support - range.width * 0.08);
      if (heldUp && volUp) {
        events.push({ kind: "SOS", index: i, time: bar.time, close: bar.close, volume: vol, volSma: avg });
      }
      if (heldDn && volUp) {
        events.push({ kind: "SOW", index: i, time: bar.time, close: bar.close, volume: vol, volSma: avg });
      }
    }
    let lastSos = null;
    events.forEach((ev) => {
      if (ev.kind === "SOS") lastSos = ev;
      if (lastSos && ev.index > lastSos.index) return;
    });
    if (lastSos) {
      for (let i = lastSos.index + 1; i < rows.length; i++) {
        const bar = rows[i];
        const nearCreek = bar.low <= range.resistance + range.width * 0.18 && bar.low >= range.resistance - range.width * 0.12;
        if (nearCreek && bar.close > range.resistance) {
          events.push({ kind: "LPS", index: i, time: bar.time, low: bar.low, close: bar.close });
          break;
        }
      }
    }
    events.sort((a, b) => a.index - b.index);
    return {
      ok: true,
      phase: phase,
      phaseLabel: PHASES[phase] || phase,
      range: range,
      events: events,
      volume: volumes,
      volSma: volAvg,
      bars: rows,
    };
  }

  function lastOf(events, kind) {
    for (let i = events.length - 1; i >= 0; i--) {
      if (events[i].kind === kind) return events[i];
    }
    return null;
  }

  function tradePlan(bars) {
    const pack = analyze(bars);
    lastPack = pack;
    if (!pack.ok) return null;
    const last = pack.bars[pack.bars.length - 1];
    const price = last.close;
    const range = pack.range;
    const spring = lastOf(pack.events, "SPRING");
    const sos = lastOf(pack.events, "SOS");
    const lps = lastOf(pack.events, "LPS");
    const utad = lastOf(pack.events, "UTAD");
    let entry = spring ? spring.close : (lps ? lps.close : range.support);
    let entryText;
    if (spring && spring.index >= pack.bars.length - 8) {
      entryText = "Покупка при Spring: свеча проколола поддержку " + range.support.toFixed(2)
        + " и закрылась обратно выше, на " + spring.close.toFixed(2) + " ₽."
        + (spring.confirmed ? " Объём или нижний хвост подтвердили выкуп." : " Объём пока без явного всплеска — ждать подтверждения.");
    } else if (lps && sos && lps.index > sos.index) {
      entry = lps.close;
      entryText = "Покупка на откате LPS после SOS: цена закрепилась над сопротивлением "
        + range.resistance.toFixed(2) + " и вернулась к бывшей крыше диапазона.";
    } else if (sos) {
      entryText = "SOS уже был: ждать откат LPS к верхней границе диапазона, без погони за пробоем.";
    } else {
      entryText = "Входа ещё нет. Ждать Spring — ложный прокол поддержки с закрытием обратно в диапазон — или LPS после пробоя SOS на объёме.";
    }
    if (pack.phase === "distribution" || pack.phase === "markdown") {
      entryText += " Сейчас фаза «" + pack.phaseLabel + "», лонг по Вайкоффу не активен, пока не появится новый Spring.";
    }
    if (utad && utad.index >= pack.bars.length - 6) {
      entryText += " Рядом UTAD: ложный вынос над сопротивлением, это признак распределения, а не вход в лонг.";
    }
    const stop = spring ? spring.low : Math.min(range.support, last.low);
    const t1 = range.resistance;
    const t2 = range.resistance + range.width;
    return {
      entry: entry,
      entryText: entryText,
      stop: stop,
      t1: t1,
      t2: t2,
      price: price,
      note: {
        title: "Стратегия Вайкоффа",
        idea: "Вайкофф читает рынок через спрос, предложение и объём. В накоплении «умные деньги» набирают позицию, пока толпа продаёт. Spring — ложный прокол дна: цена на миг уходит под поддержку, собирает стопы и закрывается обратно в диапазон. После этого начинается рост. В распределении схема зеркальная: UTAD — ложный вынос над крышей, после которого крупный продавец сбрасывает позицию, и рынок переходит в падение. SOS — признак силы: уверенный выход вверх на повышенном объёме. SOW — признак слабости: закрепление под диапазоном на объёме.",
        signs: [
          "Диапазон держит поддержку и сопротивление, фаза подписана на графике.",
          "Spring закрылся обратно выше поддержки, объём не пустой.",
          "SOS вышел за крышу на объёме выше SMA(20), откат LPS удержал бывшую крышу.",
        ],
        avoid: "Не покупать UTAD и не продавать Spring только потому, что цена на миг вышла за границу. Без возврата закрытия и без объёма это ещё не сигнал Вайкоффа.",
      },
      pack: pack,
    };
  }

  function markersFrom(pack) {
    if (!pack || !pack.ok) return [];
    const out = [];
    const keep = { SPRING: 4, UTAD: 4, SOS: 2, SOW: 2, LPS: 2 };
    const seen = { SPRING: 0, UTAD: 0, SOS: 0, SOW: 0, LPS: 0 };
    const recent = pack.events.slice().reverse().filter((ev) => {
      if (!keep[ev.kind]) return false;
      if (seen[ev.kind] >= keep[ev.kind]) return false;
      seen[ev.kind] += 1;
      return true;
    }).reverse();
    recent.forEach((ev) => {
      if (ev.kind === "SPRING") {
        out.push({ time: ev.time, position: "belowBar", color: "#1B6B3A", shape: "arrowUp", text: "SPRING" });
      } else if (ev.kind === "UTAD") {
        out.push({ time: ev.time, position: "aboveBar", color: "#A62626", shape: "arrowDown", text: "UTAD" });
      } else if (ev.kind === "SOS") {
        out.push({ time: ev.time, position: "aboveBar", color: "#1B6B3A", shape: "circle", text: "SOS" });
      } else if (ev.kind === "SOW") {
        out.push({ time: ev.time, position: "belowBar", color: "#A62626", shape: "circle", text: "SOW" });
      } else if (ev.kind === "LPS") {
        out.push({ time: ev.time, position: "belowBar", color: "#1D3E6E", shape: "circle", text: "LPS" });
      }
    });
    const last = pack.bars[pack.bars.length - 1];
    if (last) {
      out.push({
        time: last.time,
        position: pack.phase === "markdown" || pack.phase === "distribution" ? "aboveBar" : "belowBar",
        color: "#8A5A12",
        shape: "square",
        text: pack.phaseLabel,
      });
    }
    return out;
  }

  function clearPriceLines() {
    const series = host && host.priceSeries ? host.priceSeries() : null;
    priceLines.forEach((line) => {
      try { if (series && series.removePriceLine) series.removePriceLine(line); } catch (e) {}
    });
    priceLines = [];
  }

  function clearSeries() {
    const chart = host && host.priceChart ? host.priceChart() : null;
    [supportLine, resistLine].forEach((series) => {
      if (series && chart) {
        try { chart.removeSeries(series); } catch (e) {}
      }
    });
    supportLine = null;
    resistLine = null;
    clearPriceLines();
  }

  function drawRange(pack) {
    clearSeries();
    if (!on || !pack || !pack.ok || !host) return;
    const chart = host.priceChart();
    const series = host.priceSeries();
    if (!chart || !series) return;
    const bars = pack.bars;
    const supportPts = [];
    const resistPts = [];
    for (let i = pack.range.startIndex; i < bars.length; i++) {
      supportPts.push({ time: bars[i].time, value: pack.range.support });
      resistPts.push({ time: bars[i].time, value: pack.range.resistance });
    }
    supportLine = chart.addLineSeries({
      color: "#1B6B3A",
      lineWidth: 2,
      priceLineVisible: false,
      lastValueVisible: true,
      title: "Поддержка",
    });
    resistLine = chart.addLineSeries({
      color: "#A62626",
      lineWidth: 2,
      priceLineVisible: false,
      lastValueVisible: true,
      title: "Сопротивление",
    });
    supportLine.setData(supportPts);
    resistLine.setData(resistPts);
  }

  function ensureVolumeChart() {
    if (volChart || !host) return;
    const el = document.getElementById("wyckoffVolChart");
    if (!el || typeof LightweightCharts === "undefined") return;
    const height = host.basementHeight ? host.basementHeight() : 152;
    volChart = LightweightCharts.createChart(el, Object.assign(host.chartBase(height), { height: height }));
    volHist = volChart.addHistogramSeries({
      priceFormat: { type: "volume" },
      base: 0,
    });
    volSma = volChart.addLineSeries({
      color: "#1C1915",
      lineWidth: 2,
      priceLineVisible: false,
      lastValueVisible: true,
    });
    volObv = volChart.addLineSeries({
      color: "#1D3E6E",
      lineWidth: 1,
      priceScaleId: "left",
      priceLineVisible: false,
      lastValueVisible: true,
    });
    if (host.bindRangeSync) host.bindRangeSync(volChart);
    if (host.bindCrosshairSync) host.bindCrosshairSync(volChart);
    host.volChart = volChart;
  }

  function renderVolume(pack) {
    const box = document.getElementById("wyckoffVolBox");
    if (!box) return;
    if (!on || !pack || !pack.ok) {
      box.style.display = "none";
      return;
    }
    box.style.display = "block";
    ensureVolumeChart();
    if (!volChart || !volHist) return;
    const up = "#1B6B3A";
    const down = "#A62626";
    const spikeUp = "#0E8A3A";
    const spikeDn = "#C2410C";
    const hist = [];
    const smaPts = [];
    pack.bars.forEach((bar, i) => {
      const vol = pack.volume[i];
      const avg = pack.volSma[i];
      if (vol == null) return;
      const bull = bar.close >= bar.open;
      const spike = avg != null && vol >= avg * 1.5;
      hist.push({
        time: bar.time,
        value: vol,
        color: spike ? (bull ? spikeUp : spikeDn) : (bull ? up : down),
      });
      if (avg != null) smaPts.push({ time: bar.time, value: avg });
    });
    volHist.setData(hist);
    if (volSma) volSma.setData(smaPts);
    if (volObv && pack.bars.length) {
      let cum = 0;
      const obvPts = [];
      pack.bars.forEach((bar, i) => {
        if (i === 0) { obvPts.push({ time: bar.time, value: 0 }); return; }
        const c0 = pack.bars[i - 1].close;
        const c1 = bar.close;
        const vol = pack.volume[i] != null ? pack.volume[i] : 0;
        if (c1 > c0) cum += vol;
        else if (c1 < c0) cum -= vol;
        obvPts.push({ time: bar.time, value: cum });
      });
      volObv.setData(obvPts);
    }
    const hint = document.getElementById("wyckoffVolHint");
    if (hint) {
      hint.textContent = pack.phaseLabel + " · поддержка " + pack.range.support.toFixed(2)
        + " · сопротивление " + pack.range.resistance.toFixed(2)
        + " · яркий столбец = объём ≥ 1.5× SMA20";
    }
    try {
      const priceChart = host.priceChart();
      const range = priceChart && priceChart.timeScale().getVisibleLogicalRange();
      if (range) volChart.timeScale().setVisibleLogicalRange(range);
    } catch (e) {}
  }

  function apply(bars, eventMarkers) {
    const markers = eventMarkers || [];
    if (!on) {
      clearSeries();
      renderVolume(null);
      lastPack = null;
      return markers;
    }
    const pack = analyze(bars);
    lastPack = pack;
    drawRange(pack);
    renderVolume(pack);
    return markers.concat(markersFrom(pack)).sort((a, b) => String(a.time).localeCompare(String(b.time)));
  }

  function clear() {
    clearSeries();
    const box = document.getElementById("wyckoffVolBox");
    if (box) box.style.display = "none";
    lastPack = null;
  }

  WY.analyze = analyze;
  WY.tradePlan = tradePlan;
  WY.apply = apply;
  WY.clear = clear;
  WY.setOn = function (value) { on = !!value; if (!on) clear(); };
  WY.isOn = function () { return on; };
  WY.getPack = function () { return lastPack; };
  WY.getPaneChart = function () { return volChart; };
  WY.getPaneSeries = function () { return volSma || volHist; };
  WY.bindHost = function (next) { host = next || null; };
  WY.PHASES = PHASES;
  global.Wyckoff = WY;
})(typeof window !== "undefined" ? window : global);
