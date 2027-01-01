/* ZigZag, подписи HH/HL/LH/LL и вспомогательные пивоты для оверлея на LWC/SVG. */
(function (global) {
  "use strict";

  function num(v) {
    var n = Number(v);
    return Number.isFinite(n) ? n : null;
  }

  function zigzag(bars, thresholdFn) {
    var swings = [];
    if (!bars || bars.length < 3) return swings;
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

  function labelSwings(swings) {
    var out = [];
    var prevH = null;
    var prevL = null;
    swings.forEach(function (s) {
      var tag = s.kind;
      if (s.kind === "H") {
        tag = prevH == null ? "H" : s.price > prevH.price ? "HH" : "LH";
        prevH = s;
      } else {
        tag = prevL == null ? "L" : s.price > prevL.price ? "HL" : "LL";
        prevL = s;
      }
      out.push(Object.assign({}, s, { tag: tag }));
    });
    return out;
  }

  function thresholdPct(bars, pct) {
    var p = num(pct) || 5;
    return function () {
      return p / 100;
    };
  }

  function pivotHlines(bar, showR3) {
    if (!bar) return [];
    var h = bar.high;
    var l = bar.low;
    var c = bar.close;
    var P = (h + l + c) / 3;
    var rows = [
      { name: "R2", y: P + (h - l), color: "#b91c1c" },
      { name: "R1", y: 2 * P - l, color: "#dc2626" },
      { name: "P", y: P, color: "#1d4ed8" },
      { name: "S1", y: 2 * P - h, color: "#15803d" },
      { name: "S2", y: P - (h - l), color: "#16a34a" }
    ];
    if (showR3) {
      rows.unshift({ name: "R3", y: h + 2 * (P - l), color: "#991b1b" });
      rows.push({ name: "S3", y: l - 2 * (h - P), color: "#14532d" });
    }
    return rows;
  }

  function normalizeBars(raw) {
    return (raw || [])
      .map(function (row) {
        var close = num(row.close);
        if (close == null) return null;
        var open = num(row.open);
        var high = num(row.high);
        var low = num(row.low);
        if (open == null) open = close;
        if (high == null) high = Math.max(open, close);
        if (low == null) low = Math.min(open, close);
        return {
          time: String(row.time || ""),
          open: open,
          high: Math.max(high, open, close),
          low: Math.min(low, open, close),
          close: close
        };
      })
      .filter(function (b) {
        return b && b.time;
      });
  }

  function compute(bars, opts) {
    opts = opts || {};
    var list = normalizeBars(bars);
    if (list.length < 5) {
      return { ok: false, error: "мало баров", swings: [], labels: [], hlines: [] };
    }
    var zzPct = num(opts.zzPct) != null ? num(opts.zzPct) : 5;
    var swings = zigzag(list, thresholdPct(list, zzPct));
    var labels = labelSwings(swings);
    var pivotBar = list[list.length - 2] || list[list.length - 1];
    var hlines = opts.pivots === false ? [] : pivotHlines(pivotBar, !!opts.showR3);
    return {
      ok: true,
      bars: list,
      swings: swings,
      labels: labels,
      hlines: hlines,
      pivotBar: pivotBar
    };
  }

  global.StructureMarkup = {
    zigzag: zigzag,
    labelSwings: labelSwings,
    compute: compute,
    pivotHlines: pivotHlines
  };
})(typeof window !== "undefined" ? window : globalThis);