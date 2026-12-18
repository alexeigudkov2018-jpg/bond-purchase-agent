/**
 * Zone Clusters — pivot levels bucketed by price into strength clusters.
 * Overlay lines on price + Russian «Сейчас» strip. Exposes window.ZoneClusters.
 *
 * Idea parallel to OptiPine zone-bucket example; original JS, not a library port.
 */
(function (global) {
  "use strict";

  const ZC = {
    version: "1.0.0",
    on: false,
    pivotLength: 5,
    bucketPct: 0.35, // % of mid price → bucket width
    maxLines: 8,
    minCount: 2,
    series: [],
    lastPack: null,
    lastExplain: null,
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

  /** Classic pivot high/low with left=right lookback. */
  function findPivots(bars, length) {
    const L = Math.max(1, length | 0);
    const out = [];
    for (let i = L; i < bars.length - L; i += 1) {
      const h = num(bars[i].high);
      const l = num(bars[i].low);
      if (h == null || l == null) continue;
      let isHigh = true;
      let isLow = true;
      for (let j = i - L; j <= i + L; j += 1) {
        if (j === i) continue;
        const hj = num(bars[j].high);
        const lj = num(bars[j].low);
        if (hj != null && hj >= h) isHigh = false;
        if (lj != null && lj <= l) isLow = false;
        if (!isHigh && !isLow) break;
      }
      const vol = num(bars[i].volume);
      const strength = vol != null && vol > 0 ? Math.max(vol, 1) : 1;
      if (isHigh) {
        out.push({
          index: i,
          time: bars[i].time,
          price: h,
          kind: "H",
          strength,
        });
      }
      if (isLow) {
        out.push({
          index: i,
          time: bars[i].time,
          price: l,
          kind: "L",
          strength,
        });
      }
    }
    return out;
  }

  function bucketSize(bars, bucketPct) {
    const lasts = bars.slice(-Math.min(60, bars.length));
    let sum = 0;
    let n = 0;
    lasts.forEach((b) => {
      const c = num(b.close);
      if (c != null && c > 0) {
        sum += c;
        n += 1;
      }
    });
    const mid = n ? sum / n : 100;
    const pct = Math.max(0.05, Number(bucketPct) || 0.35) / 100;
    return Math.max(mid * pct, 1e-6);
  }

  /**
   * Group pivots into price buckets; return clusters sorted by strength desc.
   */
  function computeZoneClusters(bars, options) {
    const opts = options || {};
    const pivotLength = Math.max(1, Number(opts.pivotLength) || 5);
    const bucketPct = Number(opts.bucketPct) || 0.35;
    const minCount = Math.max(1, Number(opts.minCount) || 2);
    const pivots = findPivots(bars || [], pivotLength);
    const size = bucketSize(bars || [], bucketPct);
    const map = Object.create(null);

    pivots.forEach((p) => {
      const key = Math.round(p.price / size);
      if (!map[key]) {
        map[key] = {
          key,
          price: key * size,
          count: 0,
          strength: 0,
          highs: 0,
          lows: 0,
          pivots: [],
        };
      }
      const c = map[key];
      c.count += 1;
      c.strength += p.strength;
      if (p.kind === "H") c.highs += 1;
      else c.lows += 1;
      c.pivots.push(p);
      // refine display price as average of members
      const sum = c.pivots.reduce((s, x) => s + x.price, 0);
      c.price = sum / c.pivots.length;
    });

    const clusters = Object.keys(map)
      .map((k) => map[k])
      .filter((c) => c.count >= minCount)
      .sort((a, b) => b.strength - a.strength || b.count - a.count);

    const last = bars && bars.length ? num(bars[bars.length - 1].close) : null;
    let nearest = null;
    let nearestDist = Infinity;
    clusters.forEach((c) => {
      if (last == null) return;
      const d = Math.abs(c.price - last);
      if (d < nearestDist) {
        nearestDist = d;
        nearest = c;
      }
    });

    return {
      pivots,
      clusters,
      bucketSize: size,
      lastPrice: last,
      nearest,
      pivotLength,
      bucketPct,
      minCount,
    };
  }

  function explainClusters(pack) {
    const empty = {
      tone: "flat",
      headline: "Нет кластеров",
      detail: "Мало пивотов или узкая история",
    };
    if (!pack || !pack.clusters || !pack.clusters.length) return empty;
    const top = pack.clusters[0];
    const near = pack.nearest;
    const last = pack.lastPrice;
    const px = (v) => (v == null ? "—" : v.toFixed(v >= 100 ? 2 : 4));

    let tone = "flat";
    let relation = "рядом с ценой";
    if (last != null && top) {
      if (top.price > last * 1.002) {
        relation = "полка выше цены (сопротивление)";
        tone = "down";
      } else if (top.price < last * 0.998) {
        relation = "полка ниже цены (поддержка)";
        tone = "up";
      } else {
        relation = "цена внутри сильной полки";
        tone = "flat";
      }
    }

    const headline =
      "Сильная полка " + px(top.price) + " · " + top.count + " касаний";
    let detail = relation;
    if (near && near !== top) {
      detail +=
        " · ближайшая к цене: " +
        px(near.price) +
        " (" +
        near.count +
        " ур.)";
    } else if (near) {
      detail += " · это же ближайшая к цене";
    }
    detail += " · всего полок: " + pack.clusters.length;
    return { tone, headline, detail, top, near };
  }

  function clearLines() {
    const chart = global.priceChart;
    ZC.series.forEach((s) => {
      if (s && chart) {
        try {
          chart.removeSeries(s);
        } catch (_) {}
      }
    });
    ZC.series = [];
  }

  function drawLines(pack, bars) {
    clearLines();
    const chart = global.priceChart;
    if (!chart || !bars || !bars.length || !pack.clusters.length) return;
    const times = bars.map((b) => b.time);
    const topN = pack.clusters.slice(0, Math.max(1, ZC.maxLines));
    const nearKey = pack.nearest ? pack.nearest.key : null;
    const topKey = topN[0] ? topN[0].key : null;

    topN.forEach((c, idx) => {
      const isTop = c.key === topKey;
      const isNear = c.key === nearKey;
      const color = isTop ? "#A62626" : isNear ? "#1F7A6C" : "rgba(29,62,110,0.55)";
      const width = isTop || isNear ? 2 : 1;
      let series = null;
      try {
        series = chart.addLineSeries({
          color,
          lineWidth: width,
          lastValueVisible: false,
          priceLineVisible: false,
          crosshairMarkerVisible: false,
          title: "",
          autoscaleInfoProvider: () => null,
        });
        series.setData(times.map((t) => ({ time: t, value: c.price })));
      } catch (_) {
        series = null;
      }
      if (series) ZC.series.push(series);
    });
  }

  function paintVerdict(explain) {
    const el = document.getElementById("zcVerdict");
    if (!el) return;
    const ex = explain || { tone: "flat", headline: "—", detail: "" };
    el.className = "zc-verdict zc-" + (ex.tone || "flat");
    el.innerHTML =
      '<div class="zc-verdict-main">' +
      String(ex.headline || "—") +
      '</div><div class="zc-verdict-sub">' +
      String(ex.detail || "") +
      "</div>";
  }

  function paintList(pack) {
    const el = document.getElementById("zcList");
    if (!el) return;
    if (!pack || !pack.clusters || !pack.clusters.length) {
      el.innerHTML = '<p class="hint">Полок нет — мало пивотов.</p>';
      return;
    }
    const rows = pack.clusters.slice(0, 10).map((c, i) => {
      const tag = i === 0 ? " ★" : pack.nearest && c.key === pack.nearest.key ? " ◇" : "";
      const kind =
        c.highs > c.lows ? "сопр." : c.lows > c.highs ? "подд." : "смесь";
      return (
        "<tr><td class=\"mono\">" +
        (i + 1) +
        tag +
        "</td><td class=\"mono\">" +
        c.price.toFixed(c.price >= 100 ? 2 : 4) +
        "</td><td class=\"mono\">" +
        c.count +
        "</td><td>" +
        kind +
        "</td></tr>"
      );
    });
    el.innerHTML =
      '<table class="grid"><tr><th>#</th><th>Цена</th><th>Касаний</th><th>Тип</th></tr>' +
      rows.join("") +
      "</table>";
  }

  function render(bars) {
    const box = document.getElementById("zcBox");
    const hint = document.getElementById("zcHint");
    if (!ZC.on) {
      if (box) box.style.display = "none";
      clearLines();
      return null;
    }
    const src = bars && bars.length ? bars : activeBars();
    if (box) box.style.display = "block";
    if (!src.length) {
      if (hint) hint.textContent = "Нет свечей";
      paintVerdict({ tone: "flat", headline: "Нет данных", detail: "Выберите тикер" });
      paintList(null);
      clearLines();
      return null;
    }
    const pack = computeZoneClusters(src, {
      pivotLength: ZC.pivotLength,
      bucketPct: ZC.bucketPct,
      minCount: ZC.minCount,
    });
    const explain = explainClusters(pack);
    pack.explain = explain;
    ZC.lastPack = pack;
    ZC.lastExplain = explain;
    drawLines(pack, src);
    paintVerdict(explain);
    paintList(pack);
    if (hint) {
      hint.textContent =
        "пивот " +
        ZC.pivotLength +
        " · корзина " +
        ZC.bucketPct +
        "% · линий " +
        Math.min(ZC.maxLines, pack.clusters.length);
    }
    try {
      if (typeof global.refreshActiveBadges === "function") global.refreshActiveBadges();
      if (typeof global.refreshExplainVisibility === "function") global.refreshExplainVisibility();
    } catch (_) {}
    return pack;
  }

  function setOn(on) {
    ZC.on = !!on;
    const btn = document.getElementById("btnZoneClusters");
    if (btn) btn.classList.toggle("active", ZC.on);
    if (!ZC.on) {
      clearLines();
      const box = document.getElementById("zcBox");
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
    setOn(!ZC.on);
  }

  function isOn() {
    return !!ZC.on;
  }

  function wireUi() {
    const btn = document.getElementById("btnZoneClusters");
    if (btn) btn.addEventListener("click", () => toggle());
    const pivotEl = document.getElementById("zcPivot");
    if (pivotEl) {
      pivotEl.addEventListener("change", () => {
        ZC.pivotLength = Math.max(1, Number(pivotEl.value) || 5);
        if (ZC.on) render(activeBars());
      });
    }
    const bucketEl = document.getElementById("zcBucket");
    if (bucketEl) {
      bucketEl.addEventListener("change", () => {
        ZC.bucketPct = Math.max(0.05, Number(bucketEl.value) || 0.35);
        if (ZC.on) render(activeBars());
      });
    }
    const minEl = document.getElementById("zcMinCount");
    if (minEl) {
      minEl.addEventListener("change", () => {
        ZC.minCount = Math.max(1, Number(minEl.value) || 2);
        if (ZC.on) render(activeBars());
      });
    }
  }

  function runTests() {
    const results = [];
    const check = (name, cond, detail) => {
      results.push({ name, ok: !!cond, detail: detail || "" });
      console.log(`[ZoneClusters.test] ${cond ? "PASS" : "FAIL"} ${name}${detail ? " — " + detail : ""}`);
    };
    const bars = [];
    // Synthetic: oscillate between ~100 and ~110 to create repeated pivots
    for (let i = 0; i < 160; i += 1) {
      const wave = Math.sin(i / 5);
      const c = 105 + wave * 8;
      const d = new Date(Date.UTC(2025, 0, 2 + i));
      if (d.getUTCDay() === 0 || d.getUTCDay() === 6) continue;
      bars.push({
        time: d.toISOString().slice(0, 10),
        open: c - 0.3,
        high: c + 1.2,
        low: c - 1.2,
        close: c,
        volume: 1000 + (i % 7) * 50,
      });
    }
    const pack = computeZoneClusters(bars, { pivotLength: 3, bucketPct: 0.5, minCount: 2 });
    check("pivots found", pack.pivots.length > 5, String(pack.pivots.length));
    check("clusters found", pack.clusters.length >= 1, String(pack.clusters.length));
    check("cluster has count", pack.clusters[0].count >= 2);
    const ex = explainClusters(pack);
    check("explain", !!(ex.headline && ex.headline.indexOf("полка") >= 0), ex.headline);
    const summary = {
      pass: results.filter((r) => r.ok).length,
      fail: results.filter((r) => !r.ok).length,
      total: results.length,
      results,
    };
    console.log("[ZoneClusters.runTests]", summary);
    return summary;
  }

  if (typeof document !== "undefined") {
    if (document.readyState === "loading") {
      document.addEventListener("DOMContentLoaded", wireUi);
    } else {
      wireUi();
    }
  }

  global.ZoneClusters = {
    version: ZC.version,
    computeZoneClusters,
    explainClusters,
    findPivots,
    render,
    setOn,
    toggle,
    isOn,
    runTests,
    getSeries: () => ZC.series.slice(),
    getState: () => ({
      on: ZC.on,
      pivotLength: ZC.pivotLength,
      bucketPct: ZC.bucketPct,
      minCount: ZC.minCount,
      lastPack: ZC.lastPack,
      lastExplain: ZC.lastExplain,
    }),
  };
})(typeof window !== "undefined" ? window : globalThis);
