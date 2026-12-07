/**
 * Phase Trail — Trail3D-inspired (u,v) path for Market Terminal.
 * Two correlated series in a normalized cage with wall projections.
 * Canvas (not LWC time axis). Exposes window.PhaseTrail.
 *
 * Concepts inspired by Pine3D Trail3D (Alien_Algorithms) — original JS port,
 * not a copy of that library (CC BY-NC-SA). Attribution for the idea only.
 */
(function (global) {
  "use strict";

  const PT = {
    version: "1.1.0",
    on: false,
    pair: "innov_disp", // innov_disp | ret_vol | rsi_pctr
    capacity: 200,
    span: 20,
    rollingBounds: true,
    samples: [],
    lastMeta: null,
    lastExplain: null,
    canvas: null,
    ctx: null,
  };

  const PAIR_LABELS = {
    innov_disp: {
      u: "ниже ← · → выше среднего",
      v: "шум",
      title: "Сюрприз × Шум",
      uShort: "сюрприз",
      vShort: "шум",
    },
    ret_vol: {
      u: "падение ← · → рост",
      v: "вола",
      title: "Доходность × Вола",
      uShort: "день",
      vShort: "вола",
    },
    rsi_pctr: {
      u: "RSI слабо ← · → сильно",
      v: "%R",
      title: "RSI × %R",
      uShort: "RSI",
      vShort: "%R",
    },
  };

  function median(arr) {
    if (!arr.length) return 0;
    const a = arr.slice().sort((x, y) => x - y);
    const m = (a.length - 1) / 2;
    return (a[Math.floor(m)] + a[Math.ceil(m)]) / 2;
  }

  function percentile(arr, p) {
    if (!arr.length) return 0;
    const a = arr.slice().sort((x, y) => x - y);
    const i = clamp(p, 0, 1) * (a.length - 1);
    const lo = Math.floor(i);
    const hi = Math.ceil(i);
    if (lo === hi) return a[lo];
    return a[lo] + (a[hi] - a[lo]) * (i - lo);
  }

  /**
   * Plain-Russian readout of the latest (u,v) vs the trail cloud.
   * This is the primary UX — the canvas is supporting context.
   */
  function explainState(samples, pair) {
    const empty = {
      tone: "flat",
      headline: "Нет данных",
      detail: "Выберите тикер со свечами",
      direction: "—",
      noise: "—",
      place: "—",
    };
    if (!samples || samples.length < 5) return empty;

    const last = samples[samples.length - 1];
    const us = samples.map((s) => s.u);
    const vs = samples.map((s) => s.v);
    const uMed = median(us);
    const vMed = median(vs);
    const uP30 = percentile(us, 0.3);
    const uP70 = percentile(us, 0.7);
    const vP30 = percentile(vs, 0.3);
    const vP70 = percentile(vs, 0.7);

    let direction;
    let tone;
    if (pair === "rsi_pctr") {
      if (last.u >= 70) {
        direction = "RSI сильный (зона силы)";
        tone = "up";
      } else if (last.u <= 30) {
        direction = "RSI слабый (зона слабости)";
        tone = "down";
      } else {
        direction = "RSI в середине";
        tone = "flat";
      }
    } else {
      // innov / return: sign first, then strength vs cloud
      const neg = last.u < -1e-6;
      const pos = last.u > 1e-6;
      const strongDown = last.u <= uP30;
      const strongUp = last.u >= uP70;
      if (pair === "ret_vol") {
        if (strongDown || (neg && last.u < uMed)) {
          direction = strongDown ? "день сильно в минусе" : "день в минусе";
          tone = "down";
        } else if (strongUp || (pos && last.u > uMed)) {
          direction = strongUp ? "день сильно в плюсе" : "день в плюсе";
          tone = "up";
        } else {
          direction = "день около нуля";
          tone = "flat";
        }
      } else if (strongDown || (neg && last.u < uMed)) {
        direction = strongDown ? "ниже своего среднего" : "чуть ниже среднего";
        tone = "down";
      } else if (strongUp || (pos && last.u > uMed)) {
        direction = strongUp ? "выше своего среднего" : "чуть выше среднего";
        tone = "up";
      } else {
        direction = "около своего среднего";
        tone = "flat";
      }
    }

    let noise;
    if (last.v <= vP30) noise = "тихо";
    else if (last.v >= vP70) noise = "шумно";
    else noise = "шум обычный";

    // Where is head vs cloud centroid
    let su = 0;
    let sv = 0;
    samples.forEach((s) => {
      su += s.u;
      sv += s.v;
    });
    const cu = su / samples.length;
    const cv = sv / samples.length;
    const dists = samples.map((s) => {
      const du = s.u - cu;
      const dv = s.v - cv;
      return Math.sqrt(du * du + dv * dv);
    });
    const dLast = Math.sqrt((last.u - cu) * (last.u - cu) + (last.v - cv) * (last.v - cv));
    const dP80 = percentile(dists, 0.8);
    const dP50 = percentile(dists, 0.5);
    let place;
    if (dLast >= dP80) place = "у края облака (нетипичный день)";
    else if (dLast <= dP50) place = "внутри облака (обычный день)";
    else place = "в облаке";

    const headline = "Сейчас: " + direction + " · " + noise;
    let detail;
    if (place.indexOf("края") >= 0) {
      detail = place + " · режим может меняться";
    } else {
      detail = place + " · режим как у последних " + samples.length + " дней";
    }

    return {
      tone,
      headline,
      detail,
      direction,
      noise,
      place,
      u: last.u,
      v: last.v,
      n: samples.length,
    };
  }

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

  function themeColor(name, fallback) {
    try {
      const v = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
      return v || fallback;
    } catch (_) {
      return fallback;
    }
  }

  function decayAlpha(span) {
    const n = Math.max(1, Number(span) || 20);
    return clamp(2 / (n + 1), 0, 1);
  }

  function rsiSeries(closes, period) {
    const p = Math.max(1, period | 0);
    const out = new Array(closes.length).fill(null);
    if (closes.length < p + 1) return out;
    let gain = 0;
    let loss = 0;
    for (let i = 1; i <= p; i += 1) {
      const d = closes[i] - closes[i - 1];
      if (d >= 0) gain += d;
      else loss -= d;
    }
    let avgGain = gain / p;
    let avgLoss = loss / p;
    out[p] = avgLoss === 0 ? 100 : 100 - 100 / (1 + avgGain / avgLoss);
    for (let i = p + 1; i < closes.length; i += 1) {
      const d = closes[i] - closes[i - 1];
      const g = d > 0 ? d : 0;
      const l = d < 0 ? -d : 0;
      avgGain = (avgGain * (p - 1) + g) / p;
      avgLoss = (avgLoss * (p - 1) + l) / p;
      out[i] = avgLoss === 0 ? 100 : 100 - 100 / (1 + avgGain / avgLoss);
    }
    return out;
  }

  function percentRSeries(bars, period) {
    const p = Math.max(1, period | 0);
    const out = new Array(bars.length).fill(null);
    for (let i = 0; i < bars.length; i += 1) {
      if (i + 1 < p) continue;
      let hi = -Infinity;
      let lo = Infinity;
      for (let j = i - p + 1; j <= i; j += 1) {
        const h = num(bars[j].high);
        const l = num(bars[j].low);
        if (h != null) hi = Math.max(hi, h);
        if (l != null) lo = Math.min(lo, l);
      }
      const c = num(bars[i].close);
      if (c == null || !Number.isFinite(hi) || !Number.isFinite(lo) || hi === lo) continue;
      out[i] = ((hi - c) / (hi - lo)) * -100;
    }
    return out;
  }

  /** Build (u,v) samples from OHLC bars for the selected pair. */
  function buildSamples(bars, options) {
    const opts = options || {};
    const pair = opts.pair || "innov_disp";
    const span = Math.max(1, Number(opts.span) || 20);
    const capacity = Math.max(20, Math.min(500, Number(opts.capacity) || 200));
    const samples = [];

    if (!bars || !bars.length) {
      return { samples, pair, labels: PAIR_LABELS[pair] || PAIR_LABELS.innov_disp, capacity };
    }

    if (pair === "innov_disp") {
      const OR = global.OnlineRecursion;
      if (OR && typeof OR.computeOnlineRecursion === "function") {
        const pack = OR.computeOnlineRecursion(bars, {
          span,
          returnModel: "logarithmic",
          dispersionModel: "realized",
        });
        const byT = Object.create(null);
        (pack.dispersion || []).forEach((p) => {
          byT[p.time] = byT[p.time] || {};
          byT[p.time].v = p.value;
        });
        (pack.innovation || []).forEach((p) => {
          byT[p.time] = byT[p.time] || {};
          byT[p.time].u = p.value;
        });
        Object.keys(byT)
          .sort()
          .forEach((t) => {
            const row = byT[t];
            if (row.u == null || row.v == null) return;
            samples.push({ time: t, u: row.u, v: row.v });
          });
      }
    } else if (pair === "ret_vol") {
      const alpha = decayAlpha(span);
      let ew = null;
      let prev = null;
      for (let i = 0; i < bars.length; i += 1) {
        const c = num(bars[i].close);
        if (c == null || c <= 0) continue;
        if (prev != null && prev > 0) {
          const ret = Math.log(c / prev);
          const abs = Math.abs(ret);
          ew = ew == null ? abs : alpha * abs + (1 - alpha) * ew;
          samples.push({ time: bars[i].time, u: ret, v: ew });
        }
        prev = c;
      }
    } else if (pair === "rsi_pctr") {
      const closes = bars.map((b) => num(b.close));
      const rsi = rsiSeries(
        closes.map((c) => (c == null ? NaN : c)),
        14
      );
      const pctr = percentRSeries(bars, 14);
      for (let i = 0; i < bars.length; i += 1) {
        if (rsi[i] == null || pctr[i] == null || !Number.isFinite(closes[i])) continue;
        samples.push({ time: bars[i].time, u: rsi[i], v: pctr[i] });
      }
    }

    const trimmed = samples.length > capacity ? samples.slice(samples.length - capacity) : samples;
    return {
      samples: trimmed,
      pair,
      labels: PAIR_LABELS[pair] || PAIR_LABELS.innov_disp,
      capacity,
      span,
    };
  }

  function boundsOf(samples, rolling) {
    if (!samples.length) return { uMin: -1, uMax: 1, vMin: -1, vMax: 1 };
    let uMin = Infinity;
    let uMax = -Infinity;
    let vMin = Infinity;
    let vMax = -Infinity;
    samples.forEach((s) => {
      uMin = Math.min(uMin, s.u);
      uMax = Math.max(uMax, s.u);
      vMin = Math.min(vMin, s.v);
      vMax = Math.max(vMax, s.v);
    });
    if (!rolling) {
      // keep as-is; still pad
    }
    if (!(uMax > uMin)) {
      uMin -= 1;
      uMax += 1;
    }
    if (!(vMax > vMin)) {
      vMin -= 1;
      vMax += 1;
    }
    const uPad = (uMax - uMin) * 0.06 || 0.01;
    const vPad = (vMax - vMin) * 0.06 || 0.01;
    return { uMin: uMin - uPad, uMax: uMax + uPad, vMin: vMin - vPad, vMax: vMax + vPad };
  }

  function ensureCanvas() {
    const host = document.getElementById("ptChart");
    if (!host) return null;
    let canvas = host.querySelector("canvas.pt-canvas");
    if (!canvas) {
      canvas = document.createElement("canvas");
      canvas.className = "pt-canvas";
      canvas.setAttribute("aria-label", "Phase trail");
      host.appendChild(canvas);
    }
    PT.canvas = canvas;
    PT.ctx = canvas.getContext("2d");
    return canvas;
  }

  function resizeCanvas() {
    const host = document.getElementById("ptChart");
    const canvas = ensureCanvas();
    if (!host || !canvas) return;
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const w = Math.max(120, host.clientWidth || 400);
    const h = Math.max(120, host.clientHeight || 220);
    canvas.width = Math.round(w * dpr);
    canvas.height = Math.round(h * dpr);
    canvas.style.width = w + "px";
    canvas.style.height = h + "px";
    if (PT.ctx) PT.ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  }

  function drawCage(ctx, box, ink, muted) {
    ctx.save();
    ctx.strokeStyle = muted;
    ctx.lineWidth = 1;
    ctx.setLineDash([4, 3]);
    ctx.strokeRect(box.x, box.y, box.w, box.h);
    ctx.setLineDash([]);
    // mid crosshair
    ctx.globalAlpha = 0.35;
    ctx.beginPath();
    ctx.moveTo(box.x + box.w / 2, box.y);
    ctx.lineTo(box.x + box.w / 2, box.y + box.h);
    ctx.moveTo(box.x, box.y + box.h / 2);
    ctx.lineTo(box.x + box.w, box.y + box.h / 2);
    ctx.stroke();
    ctx.restore();
  }

  function mapPoint(s, b, box) {
    const nx = (s.u - b.uMin) / (b.uMax - b.uMin);
    const ny = (s.v - b.vMin) / (b.vMax - b.vMin);
    return {
      x: box.x + nx * box.w,
      y: box.y + (1 - ny) * box.h,
    };
  }

  function paintVerdict(explain) {
    const el = document.getElementById("ptVerdict");
    if (!el) return;
    const ex = explain || { tone: "flat", headline: "—", detail: "" };
    el.className = "pt-verdict pt-" + (ex.tone || "flat");
    el.innerHTML =
      '<div class="pt-verdict-main">' +
      String(ex.headline || "—") +
      '</div><div class="pt-verdict-sub">' +
      String(ex.detail || "") +
      "</div>";
  }

  function drawScene(pack) {
    resizeCanvas();
    const ctx = PT.ctx;
    const canvas = PT.canvas;
    if (!ctx || !canvas) return;
    const cssW = canvas.clientWidth || 400;
    const cssH = canvas.clientHeight || 220;
    const paper = themeColor("--chart-bg", "#FCF8E3");
    const ink = themeColor("--ink", "#1C1915");
    const muted = themeColor("--muted", "#5C4F38");
    const rule = themeColor("--rule", "#B89856");
    const trailCol = themeColor("--warn", "#C47A1A");

    ctx.clearRect(0, 0, cssW, cssH);
    ctx.fillStyle = paper;
    ctx.fillRect(0, 0, cssW, cssH);

    const padL = 52;
    const padR = 14;
    const padT = 18;
    const padB = 30;
    const box = { x: padL, y: padT, w: cssW - padL - padR, h: cssH - padT - padB };
    if (box.w < 40 || box.h < 40) return;

    const samples = pack.samples || [];
    const b = boundsOf(samples, PT.rollingBounds);
    drawCage(ctx, box, ink, rule);

    // Quadrant corner hints (readable map of the cage)
    ctx.fillStyle = muted;
    ctx.globalAlpha = 0.55;
    ctx.font = '10px "JetBrains Mono", Consolas, monospace';
    ctx.textAlign = "left";
    ctx.fillText("↑ шумно", box.x + 6, box.y + 12);
    ctx.textAlign = "right";
    ctx.fillText("↑ шумно", box.x + box.w - 6, box.y + 12);
    ctx.textAlign = "left";
    ctx.fillText("← ниже", box.x + 6, box.y + box.h - 8);
    ctx.textAlign = "right";
    ctx.fillText("выше →", box.x + box.w - 6, box.y + box.h - 8);
    ctx.globalAlpha = 1;

    const labels = pack.labels || PAIR_LABELS.innov_disp;
    ctx.fillStyle = muted;
    ctx.font = '10px "JetBrains Mono", Consolas, monospace';
    ctx.textAlign = "center";
    ctx.fillText(labels.u, box.x + box.w / 2, cssH - 8);
    ctx.save();
    ctx.translate(14, box.y + box.h / 2);
    ctx.rotate(-Math.PI / 2);
    ctx.fillText("↑ " + labels.v + " · ↓ тихо", 0, 0);
    ctx.restore();

    if (samples.length < 2) {
      ctx.fillStyle = muted;
      ctx.textAlign = "center";
      ctx.fillText("Мало точек — нужен тикер со свечами", box.x + box.w / 2, box.y + box.h / 2);
      return;
    }

    const pts = samples.map((s) => mapPoint(s, b, box));

    // Soft trail (context only)
    for (let i = 1; i < pts.length; i += 1) {
      const age = i / (pts.length - 1);
      ctx.strokeStyle = trailCol;
      ctx.globalAlpha = 0.12 + 0.45 * age;
      ctx.lineWidth = 1 + 0.6 * age;
      ctx.beginPath();
      ctx.moveTo(pts[i - 1].x, pts[i - 1].y);
      ctx.lineTo(pts[i].x, pts[i].y);
      ctx.stroke();
    }
    ctx.globalAlpha = 1;

    // Head — large and obvious
    const head = pts[pts.length - 1];
    const explain = pack.explain || explainState(samples, pack.pair || PT.pair);
    const headCol =
      explain.tone === "up"
        ? themeColor("--up", "#1F7A6C")
        : explain.tone === "down"
          ? themeColor("--down", "#A62626")
          : themeColor("--blue", "#1D3E6E");
    ctx.fillStyle = "rgba(28,25,21,0.12)";
    ctx.beginPath();
    ctx.arc(head.x, head.y, 14, 0, Math.PI * 2);
    ctx.fill();
    ctx.fillStyle = headCol;
    ctx.beginPath();
    ctx.arc(head.x, head.y, 6, 0, Math.PI * 2);
    ctx.fill();
    ctx.strokeStyle = ink;
    ctx.lineWidth = 1.5;
    ctx.stroke();

    ctx.fillStyle = ink;
    ctx.font = '11px "JetBrains Mono", Consolas, monospace';
    ctx.textAlign = "left";
    const tagX = Math.min(head.x + 10, box.x + box.w - 48);
    const tagY = Math.max(head.y - 10, box.y + 14);
    ctx.fillText("СЕЙЧАС", tagX, tagY);
  }

  function render(bars) {
    const box = document.getElementById("ptBox");
    const hint = document.getElementById("ptHint");
    if (!PT.on) {
      if (box) box.style.display = "none";
      return null;
    }
    const src = bars && bars.length ? bars : activeBars();
    if (box) box.style.display = "block";
    if (!src.length) {
      if (hint) hint.textContent = "Нет свечей";
      paintVerdict({
        tone: "flat",
        headline: "Нет данных",
        detail: "Выберите тикер со свечами",
      });
      return null;
    }
    const pack = buildSamples(src, {
      pair: PT.pair,
      capacity: PT.capacity,
      span: PT.span,
    });
    const explain = explainState(pack.samples, PT.pair);
    pack.explain = explain;
    PT.samples = pack.samples;
    PT.lastMeta = pack;
    PT.lastExplain = explain;
    drawScene(pack);
    paintVerdict(explain);
    if (hint) {
      const lab = pack.labels || PAIR_LABELS[PT.pair];
      hint.textContent = (lab.title || PT.pair) + " · смотри зелёный/красный кружок «СЕЙЧАС»";
    }
    try {
      if (typeof global.refreshActiveBadges === "function") global.refreshActiveBadges();
      if (typeof global.refreshExplainVisibility === "function") global.refreshExplainVisibility();
    } catch (_) {}
    return pack;
  }

  function setOn(on) {
    PT.on = !!on;
    const btn = document.getElementById("btnPhaseTrail");
    if (btn) btn.classList.toggle("active", PT.on);
    if (!PT.on) {
      const box = document.getElementById("ptBox");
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
    setOn(!PT.on);
  }

  function isOn() {
    return !!PT.on;
  }

  function resizePane() {
    if (!PT.on) return;
    drawScene(PT.lastMeta || { samples: PT.samples, labels: PAIR_LABELS[PT.pair] });
  }

  function wireUi() {
    const btn = document.getElementById("btnPhaseTrail");
    if (btn) btn.addEventListener("click", () => toggle());

    const pairEl = document.getElementById("ptPair");
    if (pairEl) {
      pairEl.addEventListener("change", () => {
        PT.pair = pairEl.value || "innov_disp";
        if (PT.on) render(activeBars());
      });
    }
    const capEl = document.getElementById("ptCapacity");
    if (capEl) {
      capEl.addEventListener("change", () => {
        PT.capacity = Math.max(20, Math.min(500, Number(capEl.value) || 200));
        if (PT.on) render(activeBars());
      });
    }
    const spanEl = document.getElementById("ptSpan");
    if (spanEl) {
      spanEl.addEventListener("change", () => {
        PT.span = Math.max(1, Number(spanEl.value) || 20);
        if (PT.on) render(activeBars());
      });
    }
    const rollEl = document.getElementById("ptRolling");
    if (rollEl) {
      rollEl.addEventListener("change", () => {
        PT.rollingBounds = !!rollEl.checked;
        if (PT.on) render(activeBars());
      });
    }
    if (typeof window !== "undefined" && typeof window.addEventListener === "function") {
      window.addEventListener("resize", () => {
        if (PT.on) resizePane();
      });
    }
  }

  function runTests() {
    const results = [];
    const check = (name, cond, detail) => {
      results.push({ name, ok: !!cond, detail: detail || "" });
      console.log(`[PhaseTrail.test] ${cond ? "PASS" : "FAIL"} ${name}${detail ? " — " + detail : ""}`);
    };

    const bars = [];
    let px = 100;
    for (let i = 0; i < 120; i += 1) {
      px = px * (1 + Math.sin(i / 7) * 0.01 + (i % 11 === 0 ? -0.015 : 0.004));
      const d = new Date(Date.UTC(2025, 0, 2 + i));
      if (d.getUTCDay() === 0 || d.getUTCDay() === 6) continue;
      bars.push({
        time: d.toISOString().slice(0, 10),
        open: px * 0.99,
        high: px * 1.01,
        low: px * 0.98,
        close: px,
      });
    }

    // ret_vol does not need OnlineRecursion
    const packRet = buildSamples(bars, { pair: "ret_vol", capacity: 80, span: 20 });
    check("ret_vol samples", packRet.samples.length > 30, String(packRet.samples.length));
    check("ret_vol capacity", packRet.samples.length <= 80);

    const packRsi = buildSamples(bars, { pair: "rsi_pctr", capacity: 100, span: 14 });
    check("rsi_pctr samples", packRsi.samples.length > 20, String(packRsi.samples.length));
    check(
      "rsi range",
      packRsi.samples.every((s) => s.u >= 0 && s.u <= 100)
    );

    if (global.OnlineRecursion && global.OnlineRecursion.computeOnlineRecursion) {
      const packOr = buildSamples(bars, { pair: "innov_disp", capacity: 100, span: 20 });
      check("innov_disp samples", packOr.samples.length > 10, String(packOr.samples.length));
    } else {
      check("innov_disp skipped (no OR)", true, "OnlineRecursion absent in node");
    }

    const b = boundsOf(packRet.samples, true);
    check("bounds finite", Number.isFinite(b.uMin) && b.uMax > b.uMin);

    const ex = explainState(packRet.samples, "ret_vol");
    check("explain headline", !!(ex && ex.headline && ex.headline.indexOf("Сейчас:") === 0), ex.headline);
    check("explain tone", ["up", "down", "flat"].indexOf(ex.tone) >= 0, ex.tone);

    const summary = {
      pass: results.filter((r) => r.ok).length,
      fail: results.filter((r) => !r.ok).length,
      total: results.length,
      results,
    };
    console.log("[PhaseTrail.runTests]", summary);
    return summary;
  }

  if (typeof document !== "undefined") {
    if (document.readyState === "loading") {
      document.addEventListener("DOMContentLoaded", wireUi);
    } else {
      wireUi();
    }
  }

  global.PhaseTrail = {
    version: PT.version,
    buildSamples,
    explainState,
    render,
    setOn,
    toggle,
    isOn,
    resizePane,
    runTests,
    getState: () => ({
      on: PT.on,
      pair: PT.pair,
      capacity: PT.capacity,
      span: PT.span,
      rollingBounds: PT.rollingBounds,
      n: PT.samples.length,
      lastMeta: PT.lastMeta,
      lastExplain: PT.lastExplain,
    }),
  };
})(typeof window !== "undefined" ? window : globalThis);
