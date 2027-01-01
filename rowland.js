/* Джон Роуленд: Trend Seeker, конфлюэнс, недельный Heikin Ashi, TTM Squeeze, Phoenix, ZigZag.
   Живёт на вкладке «Свечи и Нарративы», в строке «Стратегии в 1 клик».
   Вердикт — чтение модели, не заявка на сделку. Опционные конструкции сюда не входят. */
(function (global) {
  "use strict";

  var state = {
    open: false,
    tab: "R0",
    ticker: "IMOEX",
    tier: "all",
    chartTf: "D1",
    r3View: "W1_HA",
    atrN: 10,
    atrMult: 2.5,
    dojiThr: 0.25,
    haConfirm: "high",
    zzMode: "pct",
    zzPct: 5,
    zzAtr: 1.5,
    dropPct: 22,
    minHits: 3,
    volMult: 1.5,
    pivotTf: "D1",
    pivotPeriod: "month",
    pivotR3: false,
    pivotShow: true,
    drawTool: "cursor",
    pending: null
  };

  var cache = {};
  var scanCache = null;

  function pageData() {
    return (typeof DATA !== "undefined" && DATA) || global.DATA || null;
  }

  function num(v) {
    if (v == null || v === "") return null;
    var n = Number(v);
    return Number.isFinite(n) ? n : null;
  }

  function fmt(v, d) {
    var n = num(v);
    if (n == null) return "—";
    return n.toFixed(d == null ? 2 : d);
  }

  function esc(s) {
    return String(s == null ? "" : s)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function lastFinite(values) {
    for (var i = values.length - 1; i >= 0; i--) {
      if (values[i] != null && Number.isFinite(values[i])) return values[i];
    }
    return null;
  }

  function sma(values, window) {
    var out = new Array(values.length).fill(null);
    var sum = 0;
    var count = 0;
    for (var i = 0; i < values.length; i++) {
      var v = values[i];
      if (v != null) { sum += v; count += 1; }
      if (i >= window) {
        var old = values[i - window];
        if (old != null) { sum -= old; count -= 1; }
      }
      if (i >= window - 1 && count === window) out[i] = sum / window;
    }
    return out;
  }

  function ema(values, window) {
    var out = new Array(values.length).fill(null);
    if (values.length < window) return out;
    var seed = 0;
    var n = 0;
    var start = -1;
    for (var i = 0; i < values.length; i++) {
      if (values[i] == null) continue;
      seed += values[i];
      n += 1;
      if (n === window) { start = i; break; }
    }
    if (start < 0) return out;
    var prev = seed / window;
    out[start] = prev;
    var a = 2 / (window + 1);
    for (var j = start + 1; j < values.length; j++) {
      if (values[j] == null) { out[j] = prev; continue; }
      prev = a * values[j] + (1 - a) * prev;
      out[j] = prev;
    }
    return out;
  }

  function rsi(close, window) {
    var out = new Array(close.length).fill(null);
    if (close.length <= window) return out;
    var gain = 0;
    var loss = 0;
    for (var i = 1; i <= window; i++) {
      var d = close[i] - close[i - 1];
      if (d >= 0) gain += d; else loss -= d;
    }
    gain /= window;
    loss /= window;
    out[window] = loss === 0 ? 100 : 100 - 100 / (1 + gain / loss);
    for (var j = window + 1; j < close.length; j++) {
      var ch = close[j] - close[j - 1];
      var g = ch > 0 ? ch : 0;
      var l = ch < 0 ? -ch : 0;
      gain = (gain * (window - 1) + g) / window;
      loss = (loss * (window - 1) + l) / window;
      out[j] = loss === 0 ? 100 : 100 - 100 / (1 + gain / loss);
    }
    return out;
  }

  function trueRange(bars) {
    var out = new Array(bars.length).fill(null);
    for (var i = 0; i < bars.length; i++) {
      var h = bars[i].high;
      var l = bars[i].low;
      if (i === 0) { out[i] = h - l; continue; }
      var pc = bars[i - 1].close;
      out[i] = Math.max(h - l, Math.abs(h - pc), Math.abs(l - pc));
    }
    return out;
  }

  function atr(bars, window) {
    return sma(trueRange(bars), window);
  }

  function macd(close) {
    var fast = ema(close, 12);
    var slow = ema(close, 26);
    var line = close.map(function (_, i) {
      return fast[i] == null || slow[i] == null ? null : fast[i] - slow[i];
    });
    var signal = ema(line, 9);
    var hist = line.map(function (v, i) {
      return v == null || signal[i] == null ? null : v - signal[i];
    });
    return { line: line, signal: signal, hist: hist };
  }

  function bollinger(close, window, k) {
    var mid = sma(close, window);
    var upper = new Array(close.length).fill(null);
    var lower = new Array(close.length).fill(null);
    var width = new Array(close.length).fill(null);
    for (var i = window - 1; i < close.length; i++) {
      if (mid[i] == null) continue;
      var sum = 0;
      var ok = true;
      for (var j = i - window + 1; j <= i; j++) {
        if (close[j] == null) { ok = false; break; }
        var d = close[j] - mid[i];
        sum += d * d;
      }
      if (!ok) continue;
      var sd = Math.sqrt(sum / window);
      upper[i] = mid[i] + k * sd;
      lower[i] = mid[i] - k * sd;
      width[i] = mid[i] ? (upper[i] - lower[i]) / mid[i] : null;
    }
    return { mid: mid, upper: upper, lower: lower, width: width };
  }

  function keltner(bars, close, window, mult, atrArr) {
    var mid = ema(close, window);
    var upper = new Array(close.length).fill(null);
    var lower = new Array(close.length).fill(null);
    for (var i = 0; i < close.length; i++) {
      if (mid[i] == null || atrArr[i] == null) continue;
      upper[i] = mid[i] + mult * atrArr[i];
      lower[i] = mid[i] - mult * atrArr[i];
    }
    return { mid: mid, upper: upper, lower: lower };
  }

  /* Аппроксимация Trend Seeker: SuperTrend на ATR. */
  function trendSeeker(bars, period, mult) {
    var a = atr(bars, period);
    var n = bars.length;
    var dir = new Array(n).fill(0);
    var stop = new Array(n).fill(null);
    var upper = new Array(n).fill(null);
    var lower = new Array(n).fill(null);
    var trend = 1;
    for (var i = 0; i < n; i++) {
      if (a[i] == null) continue;
      var mid = (bars[i].high + bars[i].low) / 2;
      var bu = mid + mult * a[i];
      var bl = mid - mult * a[i];
      if (i === 0 || upper[i - 1] == null) {
        upper[i] = bu;
        lower[i] = bl;
      } else {
        upper[i] = (bu < upper[i - 1] || bars[i - 1].close > upper[i - 1]) ? bu : upper[i - 1];
        lower[i] = (bl > lower[i - 1] || bars[i - 1].close < lower[i - 1]) ? bl : lower[i - 1];
      }
      if (i > 0 && dir[i - 1] !== 0) trend = dir[i - 1];
      if (trend === 1 && bars[i].close < lower[i]) trend = -1;
      else if (trend === -1 && bars[i].close > upper[i]) trend = 1;
      dir[i] = trend;
      stop[i] = trend === 1 ? lower[i] : upper[i];
    }
    return { dir: dir, stop: stop, atr: a };
  }

  function fridayKey(stamp) {
    var dt = new Date(stamp + "T00:00:00Z");
    var day = dt.getUTCDay();
    var add = (5 - day + 7) % 7;
    dt.setUTCDate(dt.getUTCDate() + add);
    return dt.toISOString().slice(0, 10);
  }

  function resampleWeekly(bars) {
    var out = [];
    bars.forEach(function (b) {
      var key = fridayKey(b.time);
      var last = out[out.length - 1];
      if (!last || last.key !== key) {
        out.push({
          key: key,
          time: b.time,
          open: b.open,
          high: b.high,
          low: b.low,
          close: b.close,
          volume: b.volume || 0
        });
      } else {
        last.time = b.time;
        last.high = Math.max(last.high, b.high);
        last.low = Math.min(last.low, b.low);
        last.close = b.close;
        last.volume += b.volume || 0;
      }
    });
    return out;
  }

  function heikinAshi(bars) {
    var out = [];
    for (var i = 0; i < bars.length; i++) {
      var haClose = (bars[i].open + bars[i].high + bars[i].low + bars[i].close) / 4;
      var haOpen = i === 0 ? (bars[i].open + bars[i].close) / 2 : (out[i - 1].open + out[i - 1].close) / 2;
      out.push({
        time: bars[i].time,
        open: haOpen,
        close: haClose,
        high: Math.max(bars[i].high, haOpen, haClose),
        low: Math.min(bars[i].low, haOpen, haClose),
        realClose: bars[i].close
      });
    }
    return out;
  }

  function isDoji(bar, thr) {
    var range = bar.high - bar.low;
    if (!(range > 0)) return false;
    var body = Math.abs(bar.close - bar.open);
    var upper = bar.high - Math.max(bar.open, bar.close);
    var lower = Math.min(bar.open, bar.close) - bar.low;
    return body / range <= thr && upper > 0 && lower > 0;
  }

  function linregMom(close, window) {
    var out = new Array(close.length).fill(null);
    for (var i = window - 1; i < close.length; i++) {
      var sumX = 0, sumY = 0, sumXY = 0, sumXX = 0, ok = true;
      for (var k = 0; k < window; k++) {
        var y = close[i - window + 1 + k];
        if (y == null) { ok = false; break; }
        sumX += k;
        sumY += y;
        sumXY += k * y;
        sumXX += k * k;
      }
      if (!ok) continue;
      var den = window * sumXX - sumX * sumX;
      if (!den) continue;
      var slope = (window * sumXY - sumX * sumY) / den;
      var intercept = (sumY - slope * sumX) / window;
      out[i] = intercept + slope * (window - 1) - close[i - Math.floor(window / 2)];
    }
    return out;
  }

  function zigzag(bars, thresholdFn) {
    var swings = [];
    if (bars.length < 3) return swings;
    var dir = 0;
    var extIdx = 0;
    var extPrice = bars[0].close;
    for (var i = 1; i < bars.length; i++) {
      var thr = thresholdFn(i);
      if (!(thr > 0)) continue;
      if (dir >= 0 && bars[i].high >= extPrice) {
        extPrice = bars[i].high;
        extIdx = i;
        dir = 1;
      } else if (dir <= 0 && bars[i].low <= extPrice) {
        extPrice = bars[i].low;
        extIdx = i;
        dir = -1;
      }
      if (dir === 1 && (extPrice - bars[i].low) / extPrice >= thr) {
        swings.push({ i: extIdx, time: bars[extIdx].time, price: extPrice, kind: "H" });
        dir = -1;
        extIdx = i;
        extPrice = bars[i].low;
      } else if (dir === -1 && (bars[i].high - extPrice) / extPrice >= thr) {
        swings.push({ i: extIdx, time: bars[extIdx].time, price: extPrice, kind: "L" });
        dir = 1;
        extIdx = i;
        extPrice = bars[i].high;
      }
    }
    if (dir !== 0) {
      swings.push({
        i: extIdx,
        time: bars[extIdx].time,
        price: extPrice,
        kind: dir === 1 ? "H" : "L"
      });
    }
    return swings;
  }

  function pivotsFrom(bar) {
    var p = (bar.high + bar.low + bar.close) / 3;
    return {
      p: p,
      r1: 2 * p - bar.low,
      s1: 2 * p - bar.high,
      r2: p + (bar.high - bar.low),
      s2: p - (bar.high - bar.low)
    };
  }

  function allStocks() {
    var data = pageData() || {};
    var candles = data.candles || {};
    var group = (((candles.groups || {}).equities || {}).tickers || []);
    if (group.length) return group.slice();
    if ((candles.tickers || []).length) {
      return candles.tickers.filter(function (t) {
        return t && t !== "IMOEX" && !String(t).startsWith("MOEX");
      });
    }
    var bars = candles.bars || {};
    return Object.keys(bars).filter(function (t) {
      return t !== "IMOEX" && !String(t).startsWith("MOEX") && (bars[t] || []).length > 40;
    });
  }

  function tierOf(ticker) {
    if (global.CandleTiers && CandleTiers.tierOf) return CandleTiers.tierOf(ticker);
    if (ticker === "IMOEX") return "индекс";
    return "2";
  }

  function chartBars(pack) {
    var bars = (pack && pack.bars) || [];
    if (state.chartTf === "W1") return resampleWeekly(bars);
    return bars;
  }

  function chartWindow(bars, n) {
    var b = bars || [];
    return b.slice(-Math.min(n || 160, b.length));
  }

  function barsOf(ticker) {
    var data = pageData() || {};
    var rows = (((data.candles || {}).bars || {})[ticker] || []).map(function (row) {
      var close = num(row.close);
      var open = num(row.open);
      var high = num(row.high);
      var low = num(row.low);
      if (close == null) return null;
      if (open == null) open = close;
      if (high == null) high = Math.max(open, close);
      if (low == null) low = Math.min(open, close);
      return {
        time: String(row.time || ""),
        open: open,
        high: Math.max(high, open, close),
        low: Math.min(low, open, close),
        close: close,
        volume: num(row.volume)
      };
    }).filter(function (row) { return row && row.time; });
    return rows;
  }

  function paramsKey() {
    return [state.chartTf, state.atrN, state.atrMult, state.dojiThr, state.haConfirm, state.zzMode, state.zzPct, state.zzAtr, state.dropPct, state.volMult, state.pivotTf, state.pivotPeriod].join("|");
  }

  function mark(ok, missing) {
    if (missing) return "➖";
    return ok ? "✅" : "❌";
  }

  function analyze(ticker, params) {
    params = params || state;
    var bars = barsOf(ticker);
    if (bars.length < 60) {
      return { ticker: ticker, ok: false, error: "мало истории", bars: bars, asOf: bars.length ? bars[bars.length - 1].time : "" };
    }
    var close = bars.map(function (b) { return b.close; });
    var volume = bars.map(function (b) { return b.volume; });
    var i = bars.length - 1;
    var atrN = Math.max(10, Math.min(14, Math.round(params.atrN || 10)));
    var atrMult = Math.max(2, Math.min(3, Number(params.atrMult) || 2.5));
    var ts = trendSeeker(bars, atrN, atrMult);
    var ema20 = ema(close, 20);
    var ema50 = ema(close, 50);
    var ema100 = ema(close, 100);
    var ema200 = ema(close, 200);
    var ema8 = ema(close, 8);
    var ema21 = ema(close, 21);
    var ema34 = ema(close, 34);
    var rsi14 = rsi(close, 14);
    var md = macd(close);
    var bb = bollinger(close, 20, 2);
    var atr14 = atr(bars, 14);
    var volSma = sma(volume.map(function (v) { return v == null ? null : v; }), 20);
    var ma20 = sma(close, 20);
    var ma50 = sma(close, 50);
    var ma200 = sma(close, 200);

    var tsDir = ts.dir[i] || 0;
    var tsPrev = ts.dir[i - 1] || 0;
    var hold = false;
    if (tsPrev && tsDir && tsPrev !== tsDir) hold = true;
    if (i >= 2 && ts.dir[i - 2] && ts.dir[i - 1] && ts.dir[i - 2] !== ts.dir[i - 1]) hold = true;
    var tsSignal = "WAIT";
    if (hold) tsSignal = "WAIT";
    else if (tsDir === 1) tsSignal = "LONG";
    else if (tsDir === -1) tsSignal = "EXIT";
    var stop = ts.stop[i];
    var dist = stop && close[i] ? ((close[i] - stop) / close[i]) * 100 : null;

    var bearGate = tsDir === -1 || (ema20[i] != null && ema50[i] != null && ema200[i] != null && ema20[i] < ema50[i] && close[i] < ema200[i]);

    var momTrend = ema20[i] != null && ema50[i] != null && ema100[i] != null && ema200[i] != null
      && ema20[i] > ema50[i] && ema50[i] > ema100[i] && close[i] > ema50[i] && tsDir === 1;
    var momTrendBad = bearGate;
    var rsiUp = rsi14[i] != null && rsi14[i - 1] != null && rsi14[i] > 50 && rsi14[i] > rsi14[i - 1];
    var macdUp = md.line[i] != null && md.signal[i] != null && md.line[i] > md.signal[i];
    var secondCross = false;
    var crosses = 0;
    for (var c = 2; c < md.line.length; c++) {
      if (md.line[c] == null || md.signal[c] == null || md.line[c - 1] == null || md.signal[c - 1] == null) continue;
      if (md.line[c - 1] <= md.signal[c - 1] && md.line[c] > md.signal[c]) crosses += 1;
    }
    if (macdUp && crosses >= 2) secondCross = true;
    var bbSqueezeThenExpand = false;
    if (bb.width[i] != null) {
      var recent = [];
      for (var w = Math.max(0, i - 30); w <= i; w++) if (bb.width[w] != null) recent.push(bb.width[w]);
      if (recent.length >= 10) {
        var minW = Math.min.apply(null, recent.slice(0, -3));
        bbSqueezeThenExpand = bb.width[i] > minW * 1.15 && recent[recent.length - 4] <= minW * 1.05;
      }
    }
    var impulse = atr14[i] != null && (bars[i].high - bars[i].low) > 1.5 * atr14[i];
    var structBars = bars;
    var structAtr = atr14;
    if ((params.chartTf || state.chartTf) === "W1") {
      structBars = chartWindow(chartBars({ bars: bars }), 120);
      structAtr = atr(structBars, 14);
    }
    var zzThr = function (idx) {
      if ((params.zzMode || state.zzMode) === "atr") {
        var a = structAtr[idx];
        var c = structBars[idx] && structBars[idx].close;
        return a && c ? ((params.zzAtr || state.zzAtr) * a) / c : 0.05;
      }
      return (params.zzPct || state.zzPct) / 100;
    };
    var swings = zigzag(structBars, zzThr);
    var lows = swings.filter(function (s) { return s.kind === "L"; });
    var highs = swings.filter(function (s) { return s.kind === "H"; });
    var higherLow = lows.length >= 2 && lows[lows.length - 1].price > lows[lows.length - 2].price;
    var lastHigh = highs.length ? highs[highs.length - 1] : null;
    var breakSwing = lastHigh && close[i] > lastHigh.price;
    var volOk = volume[i] != null && volSma[i] != null && volume[i] > (params.volMult || state.volMult) * volSma[i];

    var layers = [
      { id: "trend", ok: momTrend, bad: momTrendBad, text: momTrend ? "EMA и Trend Seeker вверх" : (momTrendBad ? "медвежий тренд" : "тренд смешанный") },
      { id: "mom", ok: rsiUp && macdUp, bad: rsi14[i] != null && rsi14[i] < 50 && !macdUp, text: "RSI " + fmt(rsi14[i], 1) + (secondCross ? " · второй кросс MACD" : "") },
      { id: "volty", ok: bbSqueezeThenExpand && impulse, bad: !bbSqueezeThenExpand && !impulse, text: bbSqueezeThenExpand ? "BB расширяется" : "сжатие BB не подтверждено" },
      { id: "struct", ok: higherLow && breakSwing, bad: !higherLow, text: higherLow ? "higher low" : "higher low нет" },
      { id: "volume", ok: volOk, bad: volume[i] != null && volSma[i] != null && volume[i] < volSma[i], text: volOk ? "объём выше порога" : "объём без всплеска" }
    ];
    var score = 0;
    layers.forEach(function (layer) {
      if (layer.ok) score += 1;
      else if (layer.bad) score -= 1;
    });
    var confSignal = "WAIT";
    var confVerdict = "ЖДАТЬ";
    if (bearGate) {
      confSignal = "НЕ ВХОДИТЬ";
      confVerdict = "НЕ ВХОДИТЬ";
    } else if (score >= 3 && momTrend) {
      confSignal = "LONG";
      confVerdict = score >= 4 ? "СИЛЬНЫЙ LONG" : "ЖДАТЬ";
      if (score >= 4) confSignal = "LONG";
    }
    var blockers = layers.filter(function (layer) { return !layer.ok; }).map(function (layer) { return layer.text; });

    var weekly = resampleWeekly(bars);
    var ha = heikinAshi(weekly);
    var dojiThr = params.dojiThr || state.dojiThr;
    var lastDoji = -1;
    for (var h = ha.length - 2; h >= 0; h--) {
      if (isDoji(ha[h], dojiThr)) { lastDoji = h; break; }
    }
    var haStatus = "нет доджи";
    var haSignal = "ЖДАТЬ";
    if (lastDoji >= 0 && lastDoji < ha.length - 1) {
      var d = ha[lastDoji];
      var nxt = ha[lastDoji + 1];
      var bodyTop = Math.max(d.open, d.close);
      var bull = (params.haConfirm || state.haConfirm) === "body" ? nxt.close > bodyTop : nxt.close > d.high;
      var bear = nxt.close < d.low;
      if (lastDoji === ha.length - 2) {
        if (bull) { haStatus = "подтверждён вверх"; haSignal = "LONG"; }
        else if (bear) { haStatus = "подтверждён вниз"; haSignal = "EXIT"; }
        else haStatus = "ожидание";
      } else if (bull) {
        haStatus = "подтверждён вверх";
        haSignal = ha[ha.length - 1].close >= ha[ha.length - 1].open ? "LONG" : "ЖДАТЬ";
      } else if (bear) {
        haStatus = "подтверждён вниз";
        haSignal = "EXIT";
      } else haStatus = "ожидание";
    } else if (lastDoji === ha.length - 1) {
      haStatus = "ожидание";
    }

    var kc = keltner(bars, close, 20, 1.5, atr14);
    var squeeze = new Array(bars.length).fill(false);
    for (var s = 0; s < bars.length; s++) {
      squeeze[s] = bb.upper[s] != null && kc.upper[s] != null && bb.upper[s] < kc.upper[s] && bb.lower[s] > kc.lower[s];
    }
    var fired = squeeze[i - 1] && !squeeze[i];
    var mom = linregMom(close, 20);
    var stackUp = ema8[i] != null && ema21[i] != null && ema34[i] != null && ema8[i] > ema21[i] && ema21[i] > ema34[i] && close[i] > ema8[i];
    var stackDn = ema8[i] != null && ema21[i] != null && ema34[i] != null && ema8[i] < ema21[i] && ema21[i] < ema34[i] && close[i] < ema8[i];
    var ttmSignal = "WAIT";
    if (fired && mom[i] > 0 && stackUp) ttmSignal = "LONG";
    else if ((mom[i] != null && mom[i] < 0 && stackDn) || (squeeze[i - 1] && !squeeze[i] && mom[i] < 0)) ttmSignal = "EXIT";

    var look = Math.min(252, bars.length);
    var hi52 = -Infinity;
    for (var q = bars.length - look; q < bars.length; q++) if (bars[q].high > hi52) hi52 = bars[q].high;
    var drop = hi52 > 0 ? (1 - close[i] / hi52) * 100 : null;
    var yearAgo = close[Math.max(0, i - Math.min(252, i))];
    var yearMom = yearAgo ? (close[i] / yearAgo - 1) * 100 : null;
    var broken = (drop != null && drop >= (params.dropPct || state.dropPct)) || (yearMom != null && yearMom <= -20);
    var phoenixHits = [];
    if (tsDir === 1) phoenixHits.push("Trend Seeker Buy");
    if (higherLow) phoenixHits.push("higher low");
    if (ma20[i] != null && ma50[i] != null && close[i] > ma20[i] && close[i] > ma50[i]) phoenixHits.push("выше MA20/50");
    if (rsi14[i] != null && rsi14[i - 1] != null && rsi14[i] > rsi14[i - 1]) phoenixHits.push("RSI вверх");
    if (md.line[i] != null && md.line[i - 1] != null && md.line[i] > md.line[i - 1]) phoenixHits.push("MACD вверх");
    if (volOk) phoenixHits.push("объём");
    if (bbSqueezeThenExpand) phoenixHits.push("BB расширение");
    var phoenixSignal = broken && phoenixHits.length >= 3 ? "КАНДИДАТ" : "НЕТ";

    var lowerHigh = highs.length >= 2 && highs[highs.length - 1].price < highs[highs.length - 2].price;
    var breakCount = 0;
    if (lastHigh) {
      for (var b = lastHigh.i + 1; b <= i; b++) {
        if (bars[b].close > lastHigh.price && (b === lastHigh.i + 1 || bars[b - 1].close <= lastHigh.price)) breakCount += 1;
      }
    }
    var structSignal = breakCount >= 2 && higherLow ? "ПОДТВЕРЖДЕНО" : "РИСК";
    // R6: Standard/Floor Trader. D1 берёт прошлый месяц, W1 — прошлый год, пока период не сменили в UI.
    var pivTf = params.pivotTf || state.pivotTf || "D1";
    var pivPack = global.Pivots && Pivots.compute ? Pivots.compute(ticker, { tf: pivTf, period: params.pivotPeriod || state.pivotPeriod || "month", method: "standard" }) : null;
    var piv = pivPack && pivPack.ok ? pivPack.levels : null;
    var pivBar = pivPack && pivPack.ok ? pivPack.source : null;
    var pattern = "нет";
    if (lows.length >= 2) {
      var l1 = lows[lows.length - 2];
      var l2 = lows[lows.length - 1];
      if (Math.abs(l1.price - l2.price) / l1.price <= 0.03 && l2.i > l1.i) pattern = "Double Bottom";
    }
    if (highs.length >= 2 && lows.length >= 2) {
      var h1 = highs[highs.length - 2];
      var h2 = highs[highs.length - 1];
      if (Math.abs(h1.price - h2.price) / h1.price <= 0.02 && lows[lows.length - 1].price > lows[lows.length - 2].price) {
        pattern = "Ascending Triangle";
      }
    }

    var rows = [
      { name: "Trend Seeker", status: mark(tsSignal === "LONG", tsDir === 0), signal: tsSignal, comment: (tsDir === 1 ? "точки под ценой" : tsDir === -1 ? "точки над ценой" : "нет режима") + (hold ? " · HOLD" : "") },
      { name: "Конфлюэнс", status: mark(confSignal === "LONG", false), signal: confSignal, comment: "score " + score + (bearGate ? " · ворота тренда закрыты" : "") },
      { name: "Heikin Ashi (неделя)", status: mark(haSignal === "LONG", ha.length < 8), signal: haSignal, comment: haStatus },
      { name: "TTM Squeeze", status: mark(ttmSignal === "LONG", mom[i] == null), signal: ttmSignal, comment: (squeeze[i] ? "squeeze ON" : fired ? "squeeze fired" : "squeeze OFF") + " · стек " + (stackUp ? "вверх" : stackDn ? "вниз" : "смешан") },
      { name: "Phoenix Rising", status: mark(phoenixSignal === "КАНДИДАТ", false), signal: phoenixSignal, comment: (drop == null ? "нет max" : ("от max " + fmt(drop, 1) + "%")) + " · подтверждений " + phoenixHits.length },
      { name: "ZigZag/Структура", status: mark(structSignal === "ПОДТВЕРЖДЕНО", swings.length < 3), signal: structSignal, comment: (higherLow ? "higher low" : "структура слабая") + " · пробой " + (breakCount || 0) }
    ];

    var active = rows.filter(function (r) {
      return r.signal === "LONG" || r.signal === "КАНДИДАТ" || r.signal === "ПОДТВЕРЖДЕНО";
    }).map(function (r) { return r.name; });
    var verdict = "WAIT";
    if (tsSignal === "EXIT" || haSignal === "EXIT" || bearGate) verdict = tsSignal === "EXIT" || haSignal === "EXIT" ? "EXIT" : "WAIT";
    var longCount = rows.filter(function (r) { return r.signal === "LONG"; }).length;
    if (!bearGate && tsSignal === "LONG" && longCount >= 2) verdict = "LONG";
    if (bearGate && verdict === "LONG") verdict = "WAIT";

    return {
      ticker: ticker,
      ok: true,
      asOf: bars[i].time,
      bars: bars,
      close: close,
      verdict: verdict,
      bearGate: bearGate,
      active: active,
      rows: rows,
      r1: { dir: ts.dir, stop: ts.stop, signal: tsSignal, mode: tsDir === 1 ? "вверх" : tsDir === -1 ? "вниз" : "нет", dist: dist, hold: hold, ema50: ema50 },
      r2: { ema20: ema20, ema50: ema50, ema100: ema100, ema200: ema200, rsi: rsi14, macd: md, bb: bb, atr: atr14, volume: volume, volSma: volSma, layers: layers, score: score, verdict: confVerdict, signal: confSignal, blockers: blockers, secondCross: secondCross, bearGate: bearGate },
      r3: { weekly: weekly, ha: ha, dojiThr: dojiThr, lastDoji: lastDoji, status: haStatus, signal: haSignal, rsi: rsi14, bb: bb },
      r4: { bb: bb, kc: kc, squeeze: squeeze, fired: fired, mom: mom, ema8: ema8, ema21: ema21, ema34: ema34, stackUp: stackUp, stackDn: stackDn, signal: ttmSignal },
      r5: { drop: drop, yearMom: yearMom, broken: broken, hits: phoenixHits, signal: phoenixSignal, ma20: ma20, ma50: ma50, ma200: ma200, rsi: rsi14[i], macd: md.line[i], volOk: volOk },
      r6: { swings: swings, higherLow: higherLow, lowerHigh: lowerHigh, breakCount: breakCount, signal: structSignal, pivots: piv, pivotPack: pivPack, pivotBar: pivBar ? { time: pivBar.time, start: pivBar.start, high: pivBar.high, low: pivBar.low, close: pivBar.close, open: pivBar.open } : null, pattern: pattern, lastSwing: swings.length ? swings[swings.length - 1] : null }
    };
  }

  function cachedAnalyze(ticker) {
    var bars = barsOf(ticker);
    var asOf = bars.length ? bars[bars.length - 1].time : "";
    var key = ticker + "|" + asOf + "|" + paramsKey();
    if (!cache[key]) cache[key] = analyze(ticker, state);
    return cache[key];
  }

  function scanUniverse() {
    var key = paramsKey() + "|" + state.minHits;
    if (scanCache && scanCache.key === key) return scanCache;
    var missing = [];
    var rows = allStocks().map(function (ticker) {
      var pack = cachedAnalyze(ticker);
      if (!pack.ok) {
        missing.push(ticker);
        return { ticker: ticker, tier: tierOf(ticker), ok: false, error: pack.error };
      }
      return {
        ticker: ticker,
        tier: tierOf(ticker),
        ok: true,
        drop: pack.r5.drop,
        ma20: lastFinite(pack.r5.ma20) != null && pack.close[pack.close.length - 1] > lastFinite(pack.r5.ma20),
        ma50: lastFinite(pack.r5.ma50) != null && pack.close[pack.close.length - 1] > lastFinite(pack.r5.ma50),
        rsi: pack.r5.rsi,
        macd: pack.r5.macd,
        volOk: pack.r5.volOk,
        hits: pack.r5.hits.length,
        broken: pack.r5.broken,
        phoenix: pack.r5.signal,
        ts: pack.r1.signal,
        conf: pack.r2.signal,
        ttm: pack.r4.signal,
        asOf: pack.asOf
      };
    });
    scanCache = { key: key, rows: rows, missing: missing };
    return scanCache;
  }

  function drawKey(pane) {
    var tf = state.chartTf === "W1" ? "W" : "D";
    if (state.tab === "R3" && state.r3View === "W1_HA" && String(pane).indexOf("r3") === 0) tf = "W";
    return "rowland-draw:" + state.ticker + ":" + tf + ":" + pane;
  }

  function loadDraws(pane) {
    try {
      return JSON.parse(global.localStorage.getItem(drawKey(pane)) || "[]");
    } catch (e) {
      return [];
    }
  }

  function saveDraws(pane, items) {
    try { global.localStorage.setItem(drawKey(pane), JSON.stringify(items)); } catch (e) {}
  }

  function chartSvg(spec) {
    var w = 720;
    var h = spec.h || 168;
    var padL = 36;
    var padR = (spec.hlines || []).some(function (hl) { return hl.label; }) ? 64 : 8;
    var padT = 10;
    var padB = 16;
    var xs = spec.x || [];
    var n = xs.length;
    var ymin = Infinity;
    var ymax = -Infinity;
    function consider(v) {
      if (v != null && Number.isFinite(v)) {
        ymin = Math.min(ymin, v);
        ymax = Math.max(ymax, v);
      }
    }
    (spec.lines || []).forEach(function (ln) { (ln.values || []).forEach(consider); });
    (spec.dots || []).forEach(function (d) { consider(d.y); });
    (spec.candles || []).forEach(function (c) { consider(c.high); consider(c.low); });
    (spec.hlines || []).forEach(function (hl) { consider(hl.y); });
    (spec.hist || []).forEach(consider);
    // Ноль нужен только гистограмме моментума, иначе шкала цены схлопывается к нулю.
    if (spec.hist && spec.hist.length) consider(0);
    if (!Number.isFinite(ymin) || n < 2) return '<p class="rw-note">Мало точек для графика.</p>';
    var span = ymax - ymin || 1;
    ymin -= span * 0.06;
    ymax += span * 0.06;
    function X(i) { return padL + (i / (n - 1)) * (w - padL - padR); }
    function Y(v) { return padT + (1 - (v - ymin) / (ymax - ymin)) * (h - padT - padB); }
    var grid = "";
    for (var g = 0; g < 4; g++) {
      var gy = padT + g * ((h - padT - padB) / 3);
      grid += '<line x1="' + padL + '" x2="' + (w - padR) + '" y1="' + gy.toFixed(1) + '" y2="' + gy.toFixed(1) + '" stroke="#e6dcc4" />';
    }
    var body = grid;
    var slot = (w - padL - padR) / Math.max(1, n - 1);
    var bodyW = Math.max(1.6, Math.min(7, slot * 0.62));
    (spec.candles || []).forEach(function (c, i) {
      if (c.high == null) return;
      var x = X(i);
      var color = c.close >= c.open ? "#1d6b3a" : "#a62626";
      if (c.doji) color = "#8a6a12";
      if (c.confirm) color = "#1D3E6E";
      body += '<line x1="' + x.toFixed(1) + '" x2="' + x.toFixed(1) + '" y1="' + Y(c.high).toFixed(1) + '" y2="' + Y(c.low).toFixed(1) + '" stroke="' + color + '" stroke-width="1" />';
      var top = Y(Math.max(c.open, c.close));
      var bot = Y(Math.min(c.open, c.close));
      body += '<rect x="' + (x - bodyW / 2).toFixed(1) + '" y="' + top.toFixed(1) + '" width="' + bodyW.toFixed(1) + '" height="' + Math.max(1, bot - top).toFixed(1) + '" fill="' + color + '" />';
    });
    (spec.lines || []).forEach(function (ln) {
      var pts = [];
      (ln.values || []).forEach(function (v, i) {
        if (v == null || !Number.isFinite(v)) return;
        pts.push(X(i).toFixed(1) + "," + Y(v).toFixed(1));
      });
      var dash = ln.dash ? ' stroke-dasharray="2 3" stroke-opacity="0.7"' : "";
      body += '<polyline fill="none" stroke="' + (ln.color || "#1D3E6E") + '" stroke-width="' + (ln.width || 1.2) + '"' + dash + ' points="' + pts.join(" ") + '" />';
    });
    (spec.hist || []).forEach(function (v, i) {
      if (v == null) return;
      var y0 = Y(0);
      var y1 = Y(v);
      var color = v >= 0 ? "rgba(29,107,58,0.55)" : "rgba(166,38,38,0.55)";
      body += '<rect x="' + (X(i) - 1.4).toFixed(1) + '" y="' + Math.min(y0, y1).toFixed(1) + '" width="2.8" height="' + Math.max(1, Math.abs(y1 - y0)).toFixed(1) + '" fill="' + color + '" />';
    });
    (spec.dots || []).forEach(function (d) {
      body += '<circle cx="' + X(d.i).toFixed(1) + '" cy="' + Y(d.y).toFixed(1) + '" r="2.1" fill="' + d.color + '" />';
    });
    var labelYs = [];
    (spec.hlines || []).forEach(function (hl) {
      var y = Y(hl.y);
      // Пивоты сессии рисуем только у правого края: на всей истории узкий день сливается в одну полосу.
      var x1 = hl.from != null ? X(Math.max(0, Math.min(n - 1, hl.from))) : (hl.recent ? X(Math.max(0, n - 16)) : padL);
      body += '<line x1="' + x1.toFixed(1) + '" x2="' + (w - padR) + '" y1="' + y.toFixed(1) + '" y2="' + y.toFixed(1) + '" stroke="' + (hl.color || "#8a6a12") + '" stroke-dasharray="2 3" stroke-opacity="0.75" />';
      if (hl.label) {
        var ly = y;
        labelYs.forEach(function (prev) {
          if (Math.abs(ly - prev) < 9) ly = prev + 9;
        });
        labelYs.push(ly);
        body += '<text x="' + (w - padR + 3) + '" y="' + (ly + 3).toFixed(1) + '" font-size="9" fill="' + (hl.color || "#8a6a12") + '">' + esc(hl.label) + "</text>";
      }
    });
    body += '<text x="4" y="' + (padT + 8) + '" font-size="10" fill="#666">' + fmt(ymax, 1) + '</text>';
    body += '<text x="4" y="' + (h - 6) + '" font-size="10" fill="#666">' + fmt(ymin, 1) + '</text>';
    return '<svg viewBox="0 0 ' + w + " " + h + '" role="img">' + body + "</svg>";
  }

  function paintDraws(canvas, pane, spec) {
    if (!canvas) return;
    var rect = canvas.getBoundingClientRect();
    canvas.width = Math.max(1, Math.round(rect.width));
    canvas.height = Math.max(1, Math.round(rect.height));
    var ctx = canvas.getContext("2d");
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    var items = loadDraws(pane);
    var n = (spec.x || []).length;
    if (n < 2) return;
    function xy(pt) {
      var x = (pt.i / (n - 1)) * canvas.width;
      var y = pt.yn * canvas.height;
      return [x, y];
    }
    items.forEach(function (item) {
      ctx.strokeStyle = "rgba(29,62,110,0.85)";
      ctx.fillStyle = "rgba(184,152,86,0.18)";
      ctx.lineWidth = 1;
      if (item.type === "level" && item.a) {
        var y = item.a.yn * canvas.height;
        ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(canvas.width, y); ctx.stroke();
      } else if (item.type === "trend" && item.a && item.b) {
        var p1 = xy(item.a); var p2 = xy(item.b);
        ctx.beginPath(); ctx.moveTo(p1[0], p1[1]); ctx.lineTo(p2[0], p2[1]); ctx.stroke();
      } else if (item.type === "zone" && item.a && item.b) {
        var y1 = item.a.yn * canvas.height;
        var y2 = item.b.yn * canvas.height;
        ctx.fillRect(0, Math.min(y1, y2), canvas.width, Math.abs(y2 - y1));
      } else if (item.type === "mark" && item.a) {
        var p = xy(item.a);
        ctx.beginPath(); ctx.arc(p[0], p[1], 3, 0, Math.PI * 2); ctx.stroke();
      }
    });
  }

  function bindDraw(wrap, pane, spec) {
    var canvas = wrap.querySelector("canvas");
    paintDraws(canvas, pane, spec);
    canvas.onclick = function (ev) {
      if (state.drawTool === "cursor" || state.drawTool === "erase") return;
      var rect = canvas.getBoundingClientRect();
      var n = (spec.x || []).length;
      if (n < 2) return;
      var i = Math.round(((ev.clientX - rect.left) / rect.width) * (n - 1));
      var yn = (ev.clientY - rect.top) / rect.height;
      var pt = { i: Math.max(0, Math.min(n - 1, i)), yn: Math.max(0, Math.min(1, yn)) };
      var items = loadDraws(pane);
      if (state.drawTool === "level" || state.drawTool === "mark") {
        items.push({ type: state.drawTool, a: pt });
        saveDraws(pane, items);
      } else if (state.drawTool === "trend" || state.drawTool === "zone") {
        if (!state.pending) state.pending = pt;
        else {
          items.push({ type: state.drawTool, a: state.pending, b: pt });
          state.pending = null;
          saveDraws(pane, items);
        }
      }
      paintDraws(canvas, pane, spec);
    };
  }

  function chartBlock(pane, title, spec, legend) {
    return '<div class="rw-chart" data-rw-pane="' + esc(pane) + '" data-rw-n="' + ((spec.x || []).length) + '">' + chartSvg(spec) + '<canvas></canvas></div>' +
      '<p class="rw-legend">' + esc(title) + " · " + esc(legend) + "</p>";
  }

  function tail(values, n) {
    if (!values || values.length <= n) return values || [];
    return values.slice(values.length - n);
  }

  function ohlcCandles(bars) {
    // На ценовой панели рисуем дневные OHLC, а не линию close.
    return (bars || []).map(function (b) {
      return { open: b.open, high: b.high, low: b.low, close: b.close };
    });
  }

  function renderR0(pack, scan) {
    var opts = tickerOptions();
    var longTs = 0, longCf = 0, longTtm = 0, phen = 0, okN = 0;
    scan.rows.forEach(function (r) {
      if (!r.ok) return;
      okN += 1;
      if (r.ts === "LONG") longTs += 1;
      if (r.conf === "LONG") longCf += 1;
      if (r.ttm === "LONG") longTtm += 1;
      if (r.phoenix === "КАНДИДАТ") phen += 1;
    });
    var table = pack.ok ? (
      "<table><thead><tr><th>Стратегия</th><th>Статус</th><th>Сигнал</th><th>Комментарий</th></tr></thead><tbody>" +
      pack.rows.map(function (r) {
        return "<tr><td>" + esc(r.name) + "</td><td>" + r.status + "</td><td>" + esc(r.signal) + "</td><td>" + esc(r.comment) + "</td></tr>";
      }).join("") + "</tbody></table>"
    ) : '<p class="rw-warn">' + esc(pack.error || "нет данных") + " · " + esc(pack.ticker) + "</p>";
    var active = pack.ok && pack.active.length ? ("Сейчас сигнал есть по стратегиям: " + pack.active.join(", ")) : "Активных сигналов нет";
    var tone = pack.ok ? pack.verdict.toLowerCase() : "wait";
    return controlsHtml(opts) +
      '<div class="rw-verdict ' + tone + '"><b>' + esc(pack.ok ? pack.verdict : "WAIT") + "</b>" +
      "<div>" + esc(active) + ". Срез " + esc(pack.asOf || "—") + ". Жёсткие ворота тренда: " + (pack.bearGate ? "закрыты, LONG запрещён" : "открыты") + ".</div></div>" +
      table +
      '<p class="rw-note">Рыночная сводка по ' + allStocks().length + " акциям платформы: Trend Seeker LONG " + longTs +
      ", Конфлюэнс LONG " + longCf + ", TTM Squeeze LONG " + longTtm + ", Phoenix Rising " + phen +
      ". Посчитано " + okN + ". Дата последнего бара: " + esc(pack.asOf || "—") + ".</p>" +
      (scan.missing.length ? '<p class="rw-warn">Пропущены недоступные тикеры: ' + esc(scan.missing.join(", ")) + "</p>" : "") +
      '<p class="rw-note">Не является индивидуальной инвестиционной рекомендацией.</p>';
  }

  function tickerOptions() {
    var list = ["IMOEX"].concat(allStocks());
    if (state.tier === "1") list = ["IMOEX"].concat(allStocks().filter(function (t) { return tierOf(t) === "1"; }));
    if (state.tier === "2") list = allStocks().filter(function (t) { return tierOf(t) === "2"; });
    if (list.indexOf(state.ticker) < 0 && list.length) state.ticker = list[0];
    return list.map(function (t) {
      var label =
        global.CandleTiers && CandleTiers.pickerLabel
          ? CandleTiers.pickerLabel(t)
          : t === "IMOEX"
            ? "IMOEX"
            : t + " · эшелон " + tierOf(t);
      return '<option value="' + esc(t) + '"' + (t === state.ticker ? " selected" : "") + ">" + esc(label) + "</option>";
    }).join("");
  }

  function controlsHtml(opts) {
    return '<div class="rw-controls">' +
      '<label>Таймфрейм <select id="rwChartTf"><option value="D1"' + (state.chartTf === "D1" ? " selected" : "") + '>D1 · День</option><option value="W1"' + (state.chartTf === "W1" ? " selected" : "") + ">W1 · Неделя</option></select></label>" +
      (state.tab === "R3"
        ? '<label>R3 график <select id="rwR3View"><option value="W1_HA"' + (state.r3View === "W1_HA" ? " selected" : "") + ">W1 · Heikin-Ashi</option><option value=\"D1\"" + (state.r3View === "D1" ? " selected" : "") + ">D1 · свечи</option></select></label>"
        : "") +
      '<label>Эшелон <select id="rwTier"><option value="all"' + (state.tier === "all" ? " selected" : "") + '>все</option><option value="1"' + (state.tier === "1" ? " selected" : "") + '>1</option><option value="2"' + (state.tier === "2" ? " selected" : "") + ">2</option></select></label>" +
      '<label>Тикер <select id="rwTicker">' + opts + "</select></label>" +
      '<label>ATR <input id="rwAtrN" type="number" min="10" max="14" step="1" value="' + state.atrN + '"></label>' +
      '<label>Множитель <input id="rwAtrMult" type="number" min="2" max="3" step="0.1" value="' + state.atrMult + '"></label>' +
      '<label>Доджи <input id="rwDoji" type="number" min="0.05" max="0.6" step="0.05" value="' + state.dojiThr + '"></label>' +
      '<label>HA порог <select id="rwHaConfirm"><option value="high"' + (state.haConfirm === "high" ? " selected" : "") + '>выше high доджи</option><option value="body"' + (state.haConfirm === "body" ? " selected" : "") + ">выше тела доджи</option></select></label>" +
      '<label>ZigZag <select id="rwZzMode"><option value="pct"' + (state.zzMode === "pct" ? " selected" : "") + '>%</option><option value="atr"' + (state.zzMode === "atr" ? " selected" : "") + ">ATR</option></select></label>" +
      '<label>% <input id="rwZzPct" type="number" min="1" max="15" step="0.5" value="' + state.zzPct + '"></label>' +
      '<label>ATR k <input id="rwZzAtr" type="number" min="0.5" max="4" step="0.1" value="' + state.zzAtr + '"></label>' +
      '<label>Падение % <input id="rwDrop" type="number" min="20" max="25" step="1" value="' + state.dropPct + '"></label>' +
      '<label>Объём x <input id="rwVol" type="number" min="1" max="3" step="0.1" value="' + state.volMult + '"></label>' +
      '<label>Мин. подтверждений <input id="rwHits" type="number" min="3" max="4" step="1" value="' + state.minHits + '"></label>' +
      "</div>" +
      '<div class="rw-draw">' +
      '<button type="button" data-rw-draw="cursor">Курсор</button>' +
      '<button type="button" data-rw-draw="level">Уровень</button>' +
      '<button type="button" data-rw-draw="trend">Тренд</button>' +
      '<button type="button" data-rw-draw="zone">Зона</button>' +
      '<button type="button" data-rw-draw="mark">Метка</button>' +
      '<button type="button" id="rwUndoDraw">Шаг назад</button>' +
      '<button type="button" id="rwErase">СТЕРЕТЬ</button>' +
      "</div>";
  }

  function syncDrawToolbar(host) {
    if (!host) return;
    host.querySelectorAll("[data-rw-draw]").forEach(function (btn) {
      btn.classList.toggle("active", btn.getAttribute("data-rw-draw") === state.drawTool);
    });
  }

  function repaintDrawings(host) {
    if (!host) return;
    host.querySelectorAll("[data-rw-pane]").forEach(function (wrap) {
      var pane = wrap.getAttribute("data-rw-pane");
      var n = Number(wrap.getAttribute("data-rw-n") || 0);
      bindDraw(wrap, pane, { x: new Array(Math.max(2, n)) });
    });
  }

  function renderR1(pack) {
    if (!pack.ok) return '<p class="rw-warn">' + esc(pack.error) + "</p>";
    var n = state.chartTf === "W1" ? 80 : 160;
    var bars = chartWindow(chartBars(pack), n);
    var lines = [];
    var dots = [];
    if (state.chartTf === "D1") {
      var dir = pack.r1.dir.slice(-n);
      var stop = pack.r1.stop.slice(-n);
      var ema50 = pack.r1.ema50.slice(-n);
      var holdAt = {};
      for (var hi = 1; hi < dir.length; hi++) {
        if (dir[hi] && dir[hi - 1] && dir[hi] !== dir[hi - 1]) {
          holdAt[hi] = true;
          if (hi + 1 < dir.length) holdAt[hi + 1] = true;
        }
      }
      bars.forEach(function (b, i) {
        if (!dir[i] || stop[i] == null) return;
        dots.push({ i: i, y: stop[i], color: dir[i] === 1 ? "#1d6b3a" : "#a62626" });
        if (holdAt[i]) {
          dots.push({ i: i, y: b.high, color: "#8a6a12" });
          dots.push({ i: i, y: b.low, color: "#8a6a12" });
        }
      });
      lines.push({ values: ema50, color: "#B89856", dash: true, width: 1 });
    }
    return '<p class="rw-note">Режим ' + esc(pack.r1.mode) + ". Стоп " + fmt(lastFinite(pack.r1.stop), 2) +
      ". Дистанция " + fmt(pack.r1.dist, 2) + "%. Сигнал " + esc(pack.r1.signal) + (pack.r1.hold ? " · HOLD" : "") + ".</p>" +
      chartBlock("r1", "Trend Seeker", {
        x: bars.map(function (b) { return b.time; }),
        candles: ohlcCandles(bars),
        lines: lines,
        dots: dots
      }, state.chartTf === "W1" ? "Недельные свечи; Trend Seeker — на D1." : "Свечи, точки Trend Seeker, EMA50 пунктиром.");
  }

  function renderR2(pack) {
    if (!pack.ok) return '<p class="rw-warn">' + esc(pack.error) + "</p>";
    var n = state.chartTf === "W1" ? 80 : 160;
    var bars = state.chartTf === "W1" ? chartWindow(chartBars(pack), n) : pack.bars.slice(-n);
    var indN = 160;
    var daily = pack.bars.slice(-indN);
    var dots = [];
    if (state.chartTf === "D1") {
      pack.r1.dir.slice(-n).forEach(function (d, i) {
        if (!d || pack.r1.stop.slice(-n)[i] == null) return;
        dots.push({ i: i, y: pack.r1.stop.slice(-n)[i], color: d === 1 ? "#1d6b3a" : "#a62626" });
      });
    }
    var checks = pack.r2.layers.map(function (layer) {
      return "<li>" + mark(layer.ok, false) + " " + esc(layer.text) + "</li>";
    }).join("");
    return '<p class="rw-note">Score ' + pack.r2.score + " · " + esc(pack.r2.verdict) +
      (pack.r2.bearGate ? " · медвежий тренд, LONG запрещён" : "") +
      (pack.r2.blockers.length ? " · мешает: " + esc(pack.r2.blockers.join("; ")) : "") + ".</p>" +
      '<ul class="rw-check">' + checks + "</ul>" +
      chartBlock("r2p", "Цена, EMA и Trend Seeker", {
        x: bars.map(function (b) { return b.time; }),
        candles: ohlcCandles(bars),
        lines: state.chartTf === "D1" ? [
          { values: pack.r2.ema20.slice(-n), color: "#1d6b3a", width: 1 },
          { values: pack.r2.ema50.slice(-n), color: "#B89856", dash: true, width: 1 },
          { values: pack.r2.ema100.slice(-n), color: "#8a6a12", dash: true, width: 1 },
          { values: pack.r2.ema200.slice(-n), color: "#a62626", dash: true, width: 1 }
        ] : [],
        dots: dots
      }, state.chartTf === "W1" ? "Недельные свечи; EMA — на D1." : "Свечи, EMA 20/50/100/200 и точки Trend Seeker.") +
      chartBlock("r2rsi", "RSI", {
        x: daily.map(function (b) { return b.time; }),
        h: 110,
        lines: [{ values: pack.r2.rsi.slice(-indN), color: "#1D3E6E", width: 1.1 }],
        hlines: [{ y: 50, color: "#8a6a12" }]
      }, "RSI(14) и уровень 50.") +
      chartBlock("r2macd", "MACD", {
        x: daily.map(function (b) { return b.time; }),
        h: 110,
        lines: [
          { values: pack.r2.macd.line.slice(-indN), color: "#1d6b3a", width: 1 },
          { values: pack.r2.macd.signal.slice(-indN), color: "#a62626", dash: true, width: 1 }
        ]
      }, "MACD и сигнальная, пунктир.") +
      chartBlock("r2bb", "Bollinger", {
        x: daily.map(function (b) { return b.time; }),
        h: 130,
        candles: ohlcCandles(daily),
        lines: [
          { values: pack.r2.bb.upper.slice(-indN), color: "#8a6a12", dash: true, width: 1 },
          { values: pack.r2.bb.mid.slice(-indN), color: "#B89856", dash: true, width: 1 },
          { values: pack.r2.bb.lower.slice(-indN), color: "#8a6a12", dash: true, width: 1 }
        ]
      }, "Свечи и полосы Боллинджера 20, 2.") +
      chartBlock("r2atr", "ATR", {
        x: daily.map(function (b) { return b.time; }),
        h: 100,
        lines: [{ values: pack.r2.atr.slice(-indN), color: "#8a6a12", width: 1.1 }]
      }, "ATR(14).") +
      chartBlock("r2vol", "Объём", {
        x: daily.map(function (b) { return b.time; }),
        h: 100,
        hist: pack.r2.volume.slice(-indN),
        lines: [{ values: pack.r2.volSma.slice(-indN), color: "#1D3E6E", dash: true, width: 1 }]
      }, "Объём и SMA(20) пунктиром.");
  }

  function renderR3(pack) {
    if (!pack.ok) return '<p class="rw-warn">' + esc(pack.error) + "</p>";
    var daily = pack.bars.slice(-160);
    var mainBlock = "";
    if (state.r3View === "D1") {
      var dBars = chartWindow(pack.bars, 160);
      mainBlock = chartBlock("r3w", "Дневные свечи", {
        x: dBars.map(function (b) { return b.time; }),
        candles: ohlcCandles(dBars)
      }, "Дневной OHLC (подтверждение HA).");
    } else {
      var ha = pack.r3.ha.slice(-48);
      var candles = ha.map(function (b, idx) {
        var abs = pack.r3.ha.length - ha.length + idx;
        return {
          open: b.open, high: b.high, low: b.low, close: b.close,
          doji: isDoji(b, pack.r3.dojiThr),
          confirm: pack.r3.lastDoji >= 0 && abs === pack.r3.lastDoji + 1
        };
      });
      mainBlock = chartBlock("r3w", "Недельный Heikin Ashi", {
        x: ha.map(function (b) { return b.time; }),
        candles: candles,
        lines: [{ values: ha.map(function (b) { return b.realClose; }), color: "#1D3E6E", width: 1 }]
      }, "Недельные HA, тонкая реальная цена, доджи и свеча подтверждения.");
    }
    return '<p class="rw-note">Последняя доджи: ' + esc(pack.r3.lastDoji >= 0 ? pack.r3.ha[pack.r3.lastDoji].time : "нет") +
      ". Статус: " + esc(pack.r3.status) + ". Сигнал " + esc(pack.r3.signal) + ".</p>" +
      mainBlock +
      chartBlock("r3rsi", "Дневное подтверждение · RSI", {
        x: daily.map(function (b) { return b.time; }),
        h: 110,
        lines: [{ values: pack.r3.rsi.slice(-160), color: "#1D3E6E", width: 1.1 }],
        hlines: [{ y: 50 }]
      }, "Дневной RSI(14).") +
      chartBlock("r3bb", "Дневное подтверждение · Bollinger", {
        x: daily.map(function (b) { return b.time; }),
        h: 120,
        candles: ohlcCandles(daily),
        lines: [
          { values: pack.r3.bb.upper.slice(-160), color: "#8a6a12", dash: true, width: 1 },
          { values: pack.r3.bb.mid.slice(-160), color: "#B89856", dash: true, width: 1 },
          { values: pack.r3.bb.lower.slice(-160), color: "#8a6a12", dash: true, width: 1 }
        ]
      }, "Дневные полосы Боллинджера.");
  }

  function renderR4(pack) {
    if (!pack.ok) return '<p class="rw-warn">' + esc(pack.error) + "</p>";
    var n = state.chartTf === "W1" ? 80 : 160;
    var bars = state.chartTf === "W1" ? chartWindow(chartBars(pack), n) : pack.bars.slice(-n);
    return '<p class="rw-note">Squeeze ' + (pack.r4.squeeze[pack.r4.squeeze.length - 1] ? "ON" : pack.r4.fired ? "fired" : "OFF") +
      ". Моментум " + fmt(lastFinite(pack.r4.mom), 2) + ". Стек " + (pack.r4.stackUp ? "вверх" : pack.r4.stackDn ? "вниз" : "смешан") +
      ". Сигнал " + esc(pack.r4.signal) + ".</p>" +
      chartBlock("r4p", "Цена, BB, KC, EMA stack", {
        x: bars.map(function (b) { return b.time; }),
        candles: ohlcCandles(bars),
        lines: [
          { values: pack.r4.bb.upper.slice(-n), color: "#8a6a12", dash: true, width: 1 },
          { values: pack.r4.bb.lower.slice(-n), color: "#8a6a12", dash: true, width: 1 },
          { values: pack.r4.kc.upper.slice(-n), color: "#1d6b3a", dash: true, width: 1 },
          { values: pack.r4.kc.lower.slice(-n), color: "#1d6b3a", dash: true, width: 1 },
          { values: pack.r4.ema8.slice(-n), color: "#1D3E6E", width: 1 },
          { values: pack.r4.ema21.slice(-n), color: "#B89856", width: 1 },
          { values: pack.r4.ema34.slice(-n), color: "#a62626", width: 1 }
        ]
      }, "BB пунктир золотой, Keltner пунктир зелёный, EMA 8/21/34.") +
      chartBlock("r4m", "Моментум и squeeze", {
        x: bars.map(function (b) { return b.time; }),
        h: 120,
        hist: pack.r4.mom.slice(-n),
        dots: pack.r4.squeeze.slice(-n).map(function (on, i) { return on ? { i: i, y: 0, color: "#8a6a12" } : null; }).filter(Boolean)
      }, "Гистограмма моментума. Точки — squeeze ON.");
  }

  function renderR5(pack, scan) {
    var rows = scan.rows.filter(function (r) {
      if (state.tier === "1" && r.tier !== "1") return false;
      if (state.tier === "2" && r.tier !== "2") return false;
      return true;
    }).slice().sort(function (a, b) { return (b.hits || 0) - (a.hits || 0); });
    var passed = rows.filter(function (r) { return r.ok && r.broken && r.hits >= state.minHits; });
    var table = "<table><thead><tr><th>Тикер</th><th>Эшелон</th><th>% от max</th><th>MA20</th><th>MA50</th><th>RSI</th><th>MACD</th><th>Объём</th><th>Подтв.</th></tr></thead><tbody>" +
      rows.map(function (r) {
        if (!r.ok) return "<tr><td>" + esc(r.ticker) + "</td><td>" + esc(r.tier) + '</td><td colspan="7">' + esc(r.error) + "</td></tr>";
        var hot = r.broken && r.hits >= state.minHits ? ' class="rw-hot"' : "";
        return "<tr" + hot + " data-rw-pick=\"" + esc(r.ticker) + "\"><td>" + esc(r.ticker) + "</td><td>" + esc(r.tier) + "</td><td>" + fmt(r.drop, 1) +
          "</td><td>" + (r.ma20 ? "да" : "нет") + "</td><td>" + (r.ma50 ? "да" : "нет") + "</td><td>" + fmt(r.rsi, 1) +
          "</td><td>" + fmt(r.macd, 2) + "</td><td>" + (r.volOk ? "да" : "нет") + "</td><td>" + r.hits + "</td></tr>";
      }).join("") + "</tbody></table>";
    var chart = "";
    if (pack.ok) {
      var n = state.chartTf === "W1" ? 80 : 160;
      var bars = state.chartTf === "W1" ? chartWindow(chartBars(pack), n) : pack.bars.slice(-n);
      var dots = [];
      pack.r1.dir.slice(-n).forEach(function (d, i) {
        if (!d || pack.r1.stop.slice(-n)[i] == null) return;
        dots.push({ i: i, y: pack.r1.stop.slice(-n)[i], color: d === 1 ? "#1d6b3a" : "#a62626" });
      });
      var offset = pack.bars.length - bars.length;
      var zz = new Array(bars.length).fill(null);
      (pack.r6.swings || []).forEach(function (s) {
        var i = s.i - offset;
        if (i >= 0 && i < zz.length) zz[i] = s.price;
      });
      chart = chartBlock("r5", "Phoenix · " + pack.ticker, {
        x: bars.map(function (b) { return b.time; }),
        candles: ohlcCandles(bars),
        lines: [
          { values: pack.r5.ma20.slice(-n), color: "#1d6b3a", width: 1 },
          { values: pack.r5.ma50.slice(-n), color: "#B89856", dash: true, width: 1 },
          { values: pack.r5.ma200.slice(-n), color: "#a62626", dash: true, width: 1 },
          { values: zz, color: "#8a6a12", width: 1 }
        ],
        dots: dots
      }, "Свечи, MA20/50/200, точки Trend Seeker и ZigZag.");
    }
    return '<p class="rw-note">Из ' + allStocks().length + " акций фильтр прошли " + passed.length +
      ". Топ: " + esc(passed.slice(0, 5).map(function (r) { return r.ticker; }).join(", ") || "нет") + ".</p>" +
      chart + table +
      (scan.missing.length ? '<p class="rw-warn">Пропущены: ' + esc(scan.missing.join(", ")) + "</p>" : "");
  }

  function renderR6(pack) {
    if (!pack.ok) return '<p class="rw-warn">' + esc(pack.error) + "</p>";
    var n = state.chartTf === "W1" ? 80 : 160;
    var bars = chartWindow(chartBars(pack), n);
    var offset = pack.bars.length - bars.length;
    var zz = new Array(bars.length).fill(null);
    pack.r6.swings.forEach(function (s) {
      var i = s.i - offset;
      if (i >= 0 && i < zz.length) zz[i] = s.price;
    });
    var hlines = [];
    var near = "нет";
    var pivotText = pack.r6.pivotPack && !pack.r6.pivotPack.ok ? (pack.r6.pivotPack.error || "нет пивотов") : "нет";
    var from = Math.max(0, bars.length - 16);
    if (pack.r6.pivots && state.pivotShow) {
      var pv = pack.r6.pivots;
      var rows = global.Pivots && Pivots.namedLevels ? Pivots.namedLevels({ levels: pv }, state.pivotR3) : [];
      var srcPack = pack.r6.pivotPack;
      if (srcPack && srcPack.ok) {
        var current = srcPack.currentKey;
        for (var fi = 0; fi < bars.length; fi++) {
          if (global.Pivots && Pivots.periodKey && Pivots.periodKey(bars[fi].time, state.pivotPeriod) === current) {
            from = fi;
            break;
          }
        }
      }
      hlines = rows.map(function (r) {
        return { y: r.y, color: r.color, label: r.name + " " + fmt(r.y), from: from };
      });
      var lastClose = bars.length ? bars[bars.length - 1].close : null;
      var res = null;
      var sup = null;
      rows.forEach(function (r) {
        if (lastClose == null) return;
        if (r.y >= lastClose && (!res || r.y < res.y)) res = r;
        if (r.y <= lastClose && (!sup || r.y > sup.y)) sup = r;
      });
      near = (res ? "сопр. " + res.name + " " + fmt(res.y) : "сопр. нет") + ", " + (sup ? "подд. " + sup.name + " " + fmt(sup.y) : "подд. нет");
      var src = pack.r6.pivotBar;
      function dist(level) {
        if (lastClose == null || level == null || !lastClose) return "—";
        return fmt(((lastClose - level) / lastClose) * 100, 2) + "%";
      }
      pivotText = "P " + fmt(pv.p) +
        ". До P " + dist(pv.p) + ", до R1 " + dist(pv.r1) + ", до S1 " + dist(pv.s1) +
        ". Источник " + (srcPack && srcPack.sourceKey ? srcPack.sourceKey : "—") +
        " H " + fmt(src && src.high) + " L " + fmt(src && src.low) + " C " + fmt(src && src.close);
      if (srcPack && srcPack.warn) pivotText += ". " + srcPack.warn;
    } else if (pack.r6.pivots && !state.pivotShow) {
      pivotText = "уровни скрыты";
    }
    var last = pack.r6.lastSwing;
    return '<p class="rw-note">Последний свинг: ' + esc(last ? (last.kind + " " + fmt(last.price, 2) + " " + last.time) : "нет") +
      ". Higher low: " + (pack.r6.higherLow ? "да" : "нет") +
      ". Пробой: " + (pack.r6.breakCount >= 2 ? "2-й" : pack.r6.breakCount === 1 ? "1-й" : "нет") +
      ". Паттерн: " + esc(pack.r6.pattern) +
      ". Ближайший уровень: " + esc(near) +
      ". Сигнал " + esc(pack.r6.signal) +
      ".</p>" +
      '<div class="rw-controls">' +
      '<label>Пивоты (Standard/Floor Trader) <select id="rwPivotTf"><option value="D1"' + (state.pivotTf === "D1" ? " selected" : "") + '>D1 · День</option><option value="W1"' + (state.pivotTf === "W1" ? " selected" : "") + ">W1 · Неделя</option></select></label>" +
      '<label>Период <select id="rwPivotPeriod">' +
      [["day", "День"], ["week", "Неделя"], ["month", "Месяц"], ["quarter", "Квартал"], ["year", "Год"]].map(function (pair) {
        return '<option value="' + pair[0] + '"' + (state.pivotPeriod === pair[0] ? " selected" : "") + ">" + pair[1] + "</option>";
      }).join("") + "</select></label>" +
      '<label><input id="rwPivotShow" type="checkbox"' + (state.pivotShow ? " checked" : "") + "> Показать уровни</label>" +
      '<label><input id="rwPivotR3" type="checkbox"' + (state.pivotR3 ? " checked" : "") + "> R3/S3</label>" +
      "</div>" +
      '<p class="rw-note">Standard pivots: ' + esc(pivotText) + ". Ближайшие: " + esc(near) + ".</p>" +
      chartBlock("r6", "ZigZag, свинги и pivots", {
        x: bars.map(function (b) { return b.time; }),
        candles: ohlcCandles(bars),
        lines: [
          { values: zz, color: "#B89856", width: 1.1 }
        ],
        dots: pack.r6.swings.map(function (s) {
          var i = s.i - offset;
          return i >= 0 && i < bars.length ? { i: i, y: s.price, color: s.kind === "H" ? "#a62626" : "#1d6b3a" } : null;
        }).filter(Boolean),
        hlines: hlines
      }, "Пунктир — Standard pivots текущего периода, линии продлены вправо.");
  }

  function render() {
    var host = document.getElementById("rowlandHost");
    if (!host) return;
    var pack = cachedAnalyze(state.ticker);
    var scan = scanUniverse();
    var body = "";
    if (state.tab === "R0") body = renderR0(pack, scan);
    else if (state.tab === "R1") body = controlsHtml(tickerOptions()) + renderR1(pack);
    else if (state.tab === "R2") body = controlsHtml(tickerOptions()) + renderR2(pack);
    else if (state.tab === "R3") body = controlsHtml(tickerOptions()) + renderR3(pack);
    else if (state.tab === "R4") body = controlsHtml(tickerOptions()) + renderR4(pack);
    else if (state.tab === "R5") body = controlsHtml(tickerOptions()) + renderR5(pack, scan);
    else body = controlsHtml(tickerOptions()) + renderR6(pack);
    host.innerHTML =
      '<div class="rw-head"><h3>Джон Роуленд (John Rowland)</h3>' +
      '<button type="button" id="rwBack">Назад к панели стратегий</button></div>' +
      '<div class="rw-tabs">' +
      [["R0", "R0 · Сводный светофор"], ["R1", "R1 · Trend Seeker"], ["R2", "R2 · Конфлюэнс"], ["R3", "R3 · Heikin Ashi"], ["R4", "R4 · TTM Squeeze"], ["R5", "R5 · Phoenix Rising"], ["R6", "R6 · Структура"]].map(function (pair) {
        return '<button type="button" data-rw-tab="' + pair[0] + '"' + (state.tab === pair[0] ? ' class="active"' : "") + ">" + pair[1] + "</button>";
      }).join("") +
      "</div>" + body;
    bind(host);
    host.querySelectorAll("[data-rw-pane]").forEach(function (wrap) {
      var pane = wrap.getAttribute("data-rw-pane");
      var n = Number(wrap.getAttribute("data-rw-n") || 0);
      bindDraw(wrap, pane, { x: new Array(Math.max(2, n)) });
    });
  }

  function readInputs(host) {
    function val(id, fallback) {
      var el = host.querySelector("#" + id);
      if (!el) return fallback;
      var n = Number(el.value);
      return Number.isFinite(n) ? n : fallback;
    }
    state.atrN = Math.max(10, Math.min(14, Math.round(val("rwAtrN", state.atrN))));
    state.atrMult = Math.max(2, Math.min(3, val("rwAtrMult", state.atrMult)));
    state.dojiThr = Math.max(0.05, Math.min(0.6, val("rwDoji", state.dojiThr)));
    state.zzPct = Math.max(1, Math.min(15, val("rwZzPct", state.zzPct)));
    state.zzAtr = Math.max(0.5, Math.min(4, val("rwZzAtr", state.zzAtr)));
    state.dropPct = Math.max(20, Math.min(25, val("rwDrop", state.dropPct)));
    state.volMult = Math.max(1, Math.min(3, val("rwVol", state.volMult)));
    state.minHits = Math.max(3, Math.min(4, Math.round(val("rwHits", state.minHits))));
    var tier = host.querySelector("#rwTier");
    if (tier) state.tier = tier.value;
    var ticker = host.querySelector("#rwTicker");
    if (ticker) state.ticker = ticker.value;
    var ha = host.querySelector("#rwHaConfirm");
    if (ha) state.haConfirm = ha.value;
    var zz = host.querySelector("#rwZzMode");
    if (zz) state.zzMode = zz.value;
    var pivTf = host.querySelector("#rwPivotTf");
    var tfChanged = false;
    if (pivTf) {
      var nextTf = pivTf.value;
      // Смена D1/W1 подставляет наше правило окон: месяц или год.
      if (nextTf !== state.pivotTf && global.Pivots && Pivots.defaultPeriod) {
        state.pivotPeriod = Pivots.defaultPeriod(nextTf);
        tfChanged = true;
      }
      state.pivotTf = nextTf;
    }
    var pivPeriod = host.querySelector("#rwPivotPeriod");
    if (pivPeriod && !tfChanged) state.pivotPeriod = pivPeriod.value;
    var pivShow = host.querySelector("#rwPivotShow");
    if (pivShow) state.pivotShow = pivShow.checked;
    var pivR3 = host.querySelector("#rwPivotR3");
    if (pivR3) state.pivotR3 = pivR3.checked;
    var ctf = host.querySelector("#rwChartTf");
    if (ctf) state.chartTf = ctf.value === "W1" ? "W1" : "D1";
    var r3v = host.querySelector("#rwR3View");
    if (r3v) state.r3View = r3v.value === "D1" ? "D1" : "W1_HA";
    cache = {};
    scanCache = null;
  }

  function bind(host) {
    var back = host.querySelector("#rwBack");
    if (back) back.onclick = function () {
      if (typeof global.rowlandBack === "function") global.rowlandBack();
      else close();
    };
    host.querySelectorAll("[data-rw-tab]").forEach(function (btn) {
      btn.onclick = function () {
        state.tab = btn.getAttribute("data-rw-tab") || "R0";
        render();
      };
    });
    ["rwChartTf", "rwR3View", "rwTier", "rwTicker", "rwAtrN", "rwAtrMult", "rwDoji", "rwHaConfirm", "rwZzMode", "rwZzPct", "rwZzAtr", "rwDrop", "rwVol", "rwHits", "rwPivotTf", "rwPivotPeriod", "rwPivotShow", "rwPivotR3"].forEach(function (id) {
      var el = host.querySelector("#" + id);
      if (!el) return;
      el.onchange = function () { readInputs(host); render(); };
    });
    syncDrawToolbar(host);
    host.querySelectorAll("[data-rw-draw]").forEach(function (btn) {
      btn.onclick = function () {
        state.drawTool = btn.getAttribute("data-rw-draw") || "cursor";
        state.pending = null;
        syncDrawToolbar(host);
      };
    });
    var undo = host.querySelector("#rwUndoDraw");
    if (undo) undo.onclick = function () {
      host.querySelectorAll("[data-rw-pane]").forEach(function (wrap) {
        var pane = wrap.getAttribute("data-rw-pane");
        var items = loadDraws(pane);
        if (items.length) {
          items.pop();
          saveDraws(pane, items);
        }
      });
      state.pending = null;
      repaintDrawings(host);
    };
    var erase = host.querySelector("#rwErase");
    if (erase) erase.onclick = function () {
      host.querySelectorAll("[data-rw-pane]").forEach(function (wrap) {
        saveDraws(wrap.getAttribute("data-rw-pane"), []);
      });
      state.pending = null;
      repaintDrawings(host);
    };
    host.querySelectorAll("[data-rw-pick]").forEach(function (row) {
      row.onclick = function () {
        state.ticker = row.getAttribute("data-rw-pick");
        render();
      };
    });
  }

  function workspace() {
    return document.getElementById("chartWorkspace");
  }

  function adoptMainTicker() {
    var t = global.currentTicker;
    if (!t) return;
    if (t === "IMOEX" || allStocks().indexOf(t) >= 0) state.ticker = t;
  }

  function followTicker(ticker) {
    if (!state.open || !ticker) return;
    if (ticker !== "IMOEX" && allStocks().indexOf(ticker) < 0) return;
    if (state.ticker === ticker) return;
    state.ticker = ticker;
    cache = {};
    render();
  }

  function openStructure() {
    state.tab = "R6";
    open();
  }

  function open() {
    state.open = true;
    if (global.Pivots && Pivots.close) Pivots.close();
    adoptMainTicker();
    if (state.ticker !== "IMOEX" && allStocks().indexOf(state.ticker) < 0) state.ticker = "IMOEX";
    var ws = workspace();
    if (ws) ws.classList.remove("pivots-open");
    if (ws) ws.classList.add("rowland-open");
    var panel = document.getElementById("rowlandPanel");
    if (panel) panel.hidden = false;
    render();
  }

  function close() {
    state.open = false;
    var ws = workspace();
    if (ws) ws.classList.remove("rowland-open");
    var panel = document.getElementById("rowlandPanel");
    if (panel) panel.hidden = true;
    if (typeof global.clearAllIndicators === "function") {
      /* Назад возвращает общую панель; индикаторы чужих стратегий не трогаем повторно, если уже очищены. */
    }
    var buttons = document.querySelectorAll("#strategyBar button[data-strategy]");
    buttons.forEach(function (el) {
      if (el.getAttribute("data-strategy") === "rowland") el.classList.remove("active");
    });
  }

  function mount() {
    if (!document.getElementById("rowlandPanel")) return;
    render();
  }

  global.Rowland = {
    mount: mount,
    open: open,
    openStructure: openStructure,
    followTicker: followTicker,
    isOpen: function () { return !!state.open; },
    close: close,
    analyze: analyze,
    scanUniverse: scanUniverse,
    allStocks: allStocks,
    tierOf: tierOf
  };
})(typeof window !== "undefined" ? window : globalThis);
