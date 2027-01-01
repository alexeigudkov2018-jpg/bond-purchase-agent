/**
 * Рисование, перекрестие, пивоты, экспорт PNG поверх SVG/canvas графиков.
 * localStorage: sentimentHubDrawings (+ sentimentHubDrawPrefs)
 */
(function () {
  "use strict";

  var STORE = "sentimentHubDrawings";
  var PREF = "sentimentHubDrawPrefs";
  var store = {};
  var prefs = {};
  try {
    store = JSON.parse(localStorage.getItem(STORE) || "{}") || {};
    prefs = JSON.parse(localStorage.getItem(PREF) || "{}") || {};
  } catch (e) {
    store = {};
    prefs = {};
  }

  var LUPA_FRAC = { "6m": 0.16, "1y": 0.32, all: 1 };
  var FIB_LEVELS = [0, 0.236, 0.382, 0.5, 0.618, 0.786, 1];

  function save() {
    try {
      localStorage.setItem(STORE, JSON.stringify(store));
      localStorage.setItem(PREF, JSON.stringify(prefs));
    } catch (e) {}
  }

  function linesOf(key) {
    if (!key) return [];
    if (!Array.isArray(store[key])) store[key] = [];
    return store[key];
  }

  function prefOf(key) {
    if (!prefs[key]) prefs[key] = { pivot: "week", crosshair: true };
    return prefs[key];
  }

  function modeClass(mode) {
    if (mode === "trend" || mode === "level" || mode === "fib" || mode === "ray") {
      return "mode-" + mode;
    }
    return "mode-draw";
  }

  var TOOLBAR_HTML =
    '<div class="chart-draw-toolbar">' +
    '<button type="button" class="chart-draw-ico" data-draw-crosshair="1" title="Перекрестие">⊹ Перекр.</button>' +
    '<span class="chart-draw-sep">|</span>' +
    '<button type="button" data-draw-mode="cursor" class="active" title="Курсор">↖ Курсор</button>' +
    '<button type="button" data-draw-mode="ray" title="Луч">↗ Луч</button>' +
    '<button type="button" data-draw-mode="trend" title="Тренд">╱ Тренд</button>' +
    '<button type="button" data-draw-mode="level" title="Уровень">─ Уровень</button>' +
    '<button type="button" data-draw-mode="fib" title="Фибоначчи">Fib Фибо</button>' +
    '<span class="chart-draw-sep">|</span>' +
    '<button type="button" data-draw-structure="1" title="ZigZag HH/HL и пивоты">◇ Структура</button>' +
    '<button type="button" data-draw-action="undo" title="Шаг назад">↺ Назад</button>' +
    '<button type="button" data-draw-action="clear" title="Очистить">✕ Очистить</button>' +
    '<button type="button" data-draw-action="photo" class="chart-draw-ico" title="Фото PNG">📷 Фото PNG</button>' +
    "</div>";

  function isPcrEngine(host) {
    return host.getAttribute("data-chart-engine") === "pcr";
  }

  function resolveStage(host) {
    if (isPcrEngine(host)) {
      return host.querySelector(".pcr-w-stage");
    }
    return host.querySelector(".chart-draw-stage");
  }

  function ensureStructure(host) {
    if (!host) return null;
    var oldLupa = host.querySelector(":scope > .svg-lupa-bar");
    if (oldLupa) oldLupa.remove();
    var syncFollow =
      host.getAttribute("data-draw-sync-group") && !host.getAttribute("data-draw-sync-lead");
    if (!syncFollow && !host.querySelector(".chart-draw-toolbar")) {
      host.insertAdjacentHTML("afterbegin", TOOLBAR_HTML);
    }
    var stage = host.querySelector(".chart-draw-stage");
    if (!stage) {
      stage = document.createElement("div");
      stage.className = "chart-draw-stage";
      var row = host.querySelector(".sh-chart-row");
      if (row) {
        var graphic = row.querySelector(".sh-chart-graphic");
        if (graphic && graphic.parentElement === row) {
          stage = graphic;
          stage.classList.add("chart-draw-stage", "sh-chart-graphic");
        } else {
          while (row.firstElementChild && !row.firstElementChild.classList.contains("sh-value-strip")) {
            stage.appendChild(row.firstElementChild);
          }
          row.insertBefore(stage, row.firstElementChild || null);
        }
      } else {
        var pane = host.querySelector(".bp-lupa-pane");
        if (pane && !pane.closest(".chart-draw-stage")) {
          host.insertBefore(stage, pane);
          stage.appendChild(pane);
        } else {
          var svg = host.querySelector("svg");
          if (svg && !svg.closest(".chart-draw-stage")) {
            if (svg.parentElement) svg.parentElement.insertBefore(stage, svg);
            else host.appendChild(stage);
            stage.appendChild(svg);
          } else if (!stage.parentElement) {
            host.appendChild(stage);
          }
        }
      }
    }
    if (isPcrEngine(host)) {
      var pstage = stage.querySelector(".pcr-w-stage") || host.querySelector(".pcr-w-stage");
      if (!pstage) pstage = stage;
      if (pstage && !pstage.querySelector(".chart-draw-canvas")) {
        var c0 = document.createElement("canvas");
        c0.className = "chart-draw-canvas";
        c0.setAttribute("aria-hidden", "true");
        pstage.appendChild(c0);
      }
      if (!host.querySelector(".chart-draw-tip")) {
        var tip = document.createElement("div");
        tip.className = "chart-draw-tip";
        tip.hidden = true;
        host.appendChild(tip);
      }
      host.classList.add("chart-draw-host", "chart-draw-host--pcr");
      return pstage || stage;
    }
    var canvas = stage.querySelector(".chart-draw-canvas");
    if (!canvas) {
      canvas = document.createElement("canvas");
      canvas.className = "chart-draw-canvas";
      canvas.setAttribute("aria-hidden", "true");
      stage.appendChild(canvas);
    }
    if (!host.querySelector(".chart-draw-tip")) {
      var tip2 = document.createElement("div");
      tip2.className = "chart-draw-tip";
      tip2.hidden = true;
      host.appendChild(tip2);
    }
    host.classList.add("chart-draw-host");
    return stage;
  }

  function stagePlotBox(stage, host) {
    if (!stage) {
      return { w: 720, h: 360, offX: 0, offY: 0 };
    }
    if (isPcrEngine(host)) {
      var cv = stage.querySelector("canvas[data-cv]");
      var el = cv || stage;
      var sr = stage.getBoundingClientRect();
      var r = el.getBoundingClientRect();
      return {
        w: Math.max(1, r.width),
        h: Math.max(1, r.height),
        offX: r.left - sr.left,
        offY: r.top - sr.top,
      };
    }
    var sr2 = stage.getBoundingClientRect();
    var svg = stage.querySelector("svg");
    if (host.getAttribute("data-draw-slice-native") === "1" && svg) {
      var rSvg = svg.getBoundingClientRect();
      return {
        w: Math.max(1, rSvg.width),
        h: Math.max(1, rSvg.height),
        offX: Math.max(0, rSvg.left - sr2.left),
        offY: Math.max(0, rSvg.top - sr2.top),
      };
    }
    if (!svg) {
      return {
        w: stage.clientWidth || 720,
        h: stage.clientHeight || 360,
        offX: 0,
        offY: 0,
      };
    }
    var r2 = svg.getBoundingClientRect();
    return {
      w: Math.max(1, r2.width),
      h: Math.max(1, r2.height),
      offX: r2.left - sr2.left,
      offY: r2.top - sr2.top,
    };
  }

  function plotFrac(host) {
    return {
      xl: parseFloat(host.getAttribute("data-draw-plot-l") || "0.072"),
      xr: parseFloat(host.getAttribute("data-draw-plot-r") || "0.983"),
    };
  }

  function resizeCanvas(host) {
    var stage = resolveStage(host);
    if (!stage) return;
    var canvas = stage.querySelector(".chart-draw-canvas");
    if (!canvas) return;
    var box = stagePlotBox(stage, host);
    var w = box.w;
    var h = box.h;
    canvas.style.left = box.offX + "px";
    canvas.style.top = box.offY + "px";
    canvas.style.right = "auto";
    canvas.style.bottom = "auto";
    var dpr = Math.min(2.5, window.devicePixelRatio || 1);
    canvas.width = Math.max(1, Math.floor(w * dpr));
    canvas.height = Math.max(1, Math.floor(h * dpr));
    canvas.style.width = w + "px";
    canvas.style.height = h + "px";
    var ctx = canvas.getContext("2d");
    if (ctx) ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  }

  function yNormToValue(host, yNorm) {
    if (typeof host._drawYAt === "function") {
      return host._drawYAt(yNorm);
    }
    var pane = host._drawPanePrice;
    if (pane && yNorm >= pane.y0 && yNorm <= pane.y1) {
      var t = (yNorm - pane.y0) / (pane.y1 - pane.y0 || 1);
      return pane.lo + (1 - t) * (pane.hi - pane.lo);
    }
    return null;
  }

  function formatLabel(host, yNorm) {
    var v = yNormToValue(host, yNorm);
    if (v == null || Number.isNaN(v)) return "";
    var dec = host.getAttribute("data-draw-value-d") || "1";
    return Number(v).toFixed(Number(dec));
  }

  function drawHLine(ctx, x0, x1, y, style) {
    ctx.strokeStyle = style.color || "#b91c1c";
    ctx.lineWidth = style.width || 1.8;
    ctx.setLineDash(style.dash || []);
    ctx.beginPath();
    ctx.moveTo(x0, y);
    ctx.lineTo(x1, y);
    ctx.stroke();
    ctx.setLineDash([]);
  }

  function drawLevelBadge(ctx, xRight, y, text, color) {
    if (!text) return;
    var col = color || "#1a2744";
    ctx.font = "11px JetBrains Mono, monospace";
    var tw = ctx.measureText(text).width;
    var pad = 5;
    var bw = tw + pad * 2;
    var bh = 16;
    var bx = xRight - bw - 8;
    var by = y - bh / 2;
    ctx.fillStyle = col;
    ctx.globalAlpha = 0.93;
    ctx.beginPath();
    ctx.rect(bx, by, bw, bh);
    ctx.fill();
    ctx.globalAlpha = 1;
    ctx.fillStyle = "#fffefb";
    ctx.textAlign = "left";
    ctx.fillText(text, bx + pad, y + 4);
  }

  function drawLevelLabel(ctx, x1, y, text, color) {
    drawLevelBadge(ctx, x1, y, text, color);
  }

  function pivotWindowX0(host, x0, x1) {
    var ch = host._drawCrosshairSeries;
    var n = ch && ch.n ? ch.n : 0;
    var days = 30;
    if (n < 2) return x0;
    var iStart = Math.max(0, n - days);
    var frac = iStart / (n - 1);
    return x0 + frac * (x1 - x0);
  }

  function syncCrosshairPeers(leader, p, ev) {
    var g = leader.getAttribute("data-draw-sync-lead");
    if (!g) return;
    var root = leader.closest("#isSentimentChartHost");
    if (!root) return;
    root.querySelectorAll('[data-draw-sync-group="' + g + '"]').forEach(function (h) {
      h._drawCrosshair = { x: p.x, y: 0.5, syncOnly: true };
      paint(h);
    });
  }

  function clearSyncPeers(leader) {
    var g = leader.getAttribute("data-draw-sync-lead");
    if (!g) return;
    var root = leader.closest("#isSentimentChartHost");
    if (!root) return;
    root.querySelectorAll('[data-draw-sync-group="' + g + '"]').forEach(function (h) {
      h._drawCrosshair = null;
      paint(h);
    });
  }

  function classicPivots(h, l, c) {
    var P = (h + l + c) / 3;
    return {
      P: P,
      R1: 2 * P - l,
      S1: 2 * P - h,
      R2: P + (h - l),
      S2: P - (h - l),
      R3: h + 2 * (P - l),
      S3: l - 2 * (h - P),
    };
  }

  function pivotOhlc(host) {
    if (typeof host._drawPivotOhlc === "function") {
      return host._drawPivotOhlc();
    }
    return null;
  }

  function priceToYNorm(host, price) {
    var pane = host._drawPanePrice;
    if (!pane || price == null) return 0.5;
    var t = 1 - (price - pane.lo) / (pane.hi - pane.lo || 1);
    return pane.y0 + t * (pane.y1 - pane.y0);
  }

  function paintPivots(ctx, host, xPivot0, x1, hPx) {
    var key = host.getAttribute("data-chart-draw") || "default";
    var pr = prefOf(key);
    if (!host._drawPivotShow && !pr.pivotOn) return;
    var ohlc = pivotOhlc(host);
    if (!ohlc) return;
    var lv = classicPivots(ohlc.h, ohlc.l, ohlc.c);
    var cols = {
      P: "#1d4ed8",
      R1: "#b91c1c",
      R2: "#dc2626",
      R3: "#991b1b",
      S1: "#15803d",
      S2: "#16a34a",
      S3: "#14532d",
    };
    Object.keys(lv).forEach(function (name) {
      var val = lv[name];
      var yn = priceToYNorm(host, val);
      var y = yn * hPx;
      drawHLine(ctx, xPivot0, x1, y, {
        color: cols[name] || "#6b7280",
        width: 1,
        dash: [5, 4],
      });
      drawLevelBadge(ctx, Math.min(x1, xPivot0 + (x1 - xPivot0) * 0.92), y, name + " " + Math.round(val), cols[name]);
    });
  }

  function paintFib(ctx, ln, xl, xr, w, h) {
    var yTop = Math.min(ln.y1, ln.y2);
    var yBot = Math.max(ln.y1, ln.y2);
    var xa = Math.min(ln.x1, ln.x2);
    var xb = Math.max(ln.x1, ln.x2) + 0.02;
    var x0 = (xl + xa * (xr - xl)) * w;
    var x1 = (xl + Math.min(xr, xb) * (xr - xl)) * w;
    var loVal = ln.priceLo;
    var hiVal = ln.priceHi;
    var zoneCols = [
      "rgba(234, 88, 12, 0.07)",
      "rgba(234, 88, 12, 0.05)",
      "rgba(29, 78, 216, 0.06)",
      "rgba(29, 78, 216, 0.08)",
      "rgba(29, 78, 216, 0.06)",
      "rgba(234, 88, 12, 0.05)",
    ];
    for (var zi = 0; zi < FIB_LEVELS.length - 1; zi++) {
      var f0 = FIB_LEVELS[zi];
      var f1 = FIB_LEVELS[zi + 1];
      var yA = (yTop + (yBot - yTop) * f0) * h;
      var yB = (yTop + (yBot - yTop) * f1) * h;
      ctx.fillStyle = zoneCols[zi] || "rgba(154, 52, 18, 0.05)";
      ctx.fillRect(x0, Math.min(yA, yB), x1 - x0, Math.abs(yB - yA));
    }
    FIB_LEVELS.forEach(function (f) {
      var y = (yTop + (yBot - yTop) * f) * h;
      var col = f === 0.5 ? "#1d4ed8" : "#9a3412";
      drawHLine(ctx, x0, x1, y, { color: col, width: 1.1, dash: f === 0 || f === 1 ? [] : [4, 3] });
      var pct = (f * 100).toFixed(1).replace(/\.0$/, "") + "%";
      var priceTxt = "";
      if (loVal != null && hiVal != null) {
        var pv = hiVal - (hiVal - loVal) * f;
        priceTxt = " · " + Math.round(pv);
      }
      drawLevelBadge(ctx, x0, y, pct + priceTxt, col);
    });
    ctx.strokeStyle = "#c2410c";
    ctx.lineWidth = 1.4;
    ctx.setLineDash([5, 4]);
    ctx.beginPath();
    ctx.moveTo(xl + ln.x1 * (xr - xl) * w, ln.y1 * h);
    ctx.lineTo(xl + ln.x2 * (xr - xl) * w, ln.y2 * h);
    ctx.stroke();
    ctx.setLineDash([]);
  }

  function paint(host) {
    resizeCanvas(host);
    var stage = resolveStage(host);
    var canvas = stage && stage.querySelector(".chart-draw-canvas");
    if (!canvas) return;
    var ctx = canvas.getContext("2d");
    if (!ctx) return;
    var box = stagePlotBox(stage, host);
    var w = box.w;
    var h = box.h;
    var fr = plotFrac(host);
    var xl = fr.xl;
    var xr = fr.xr;
    var x0 = w * xl;
    var x1 = w * xr;
    ctx.clearRect(0, 0, w, h);
    var key = host.getAttribute("data-chart-draw") || "default";
    var lines = linesOf(key);
    lines.forEach(function (ln) {
      if (!ln) return;
      if (ln.type === "level") {
        var yL = (ln.y != null ? ln.y : 0.5) * h;
        drawHLine(ctx, x0, x1, yL, {
          color: ln.color || (ln.y < 0.55 ? "#15803d" : "#b91c1c"),
          width: 1.8,
          dash: ln.dashed ? [5, 4] : [],
        });
        drawLevelLabel(ctx, x1, yL, formatLabel(host, ln.y), ln.color);
        return;
      }
      if (ln.type === "fib" && ln.x1 != null) {
        paintFib(ctx, ln, xl, xr, w, h);
        return;
      }
      if (ln.type === "trend" && ln.x1 != null) {
        ctx.strokeStyle = ln.color || "#1d4ed8";
        ctx.lineWidth = 1.6;
        ctx.setLineDash([]);
        ctx.beginPath();
        ctx.moveTo(xl + ln.x1 * (xr - xl) * w, ln.y1 * h);
        ctx.lineTo(xl + ln.x2 * (xr - xl) * w, ln.y2 * h);
        ctx.stroke();
      }
      if (ln.type === "ray" && ln.x1 != null) {
        var dx = ln.x2 - ln.x1;
        var dy = ln.y2 - ln.y1;
        var slope = dy / (dx || 1e-6);
        var xStart = xl + ln.x1 * (xr - xl);
        var yStart = ln.y1;
        var yEnd = yStart + slope * (xr - xStart);
        ctx.strokeStyle = ln.color || "#0f766e";
        ctx.lineWidth = 1.6;
        ctx.setLineDash([]);
        ctx.beginPath();
        ctx.moveTo(xStart * w, yStart * h);
        ctx.lineTo(xr * w, Math.min(1, Math.max(0, yEnd)) * h);
        ctx.stroke();
      }
    });
    var draft = host._drawDraft;
    if (draft && draft.type === "trend" && draft.x1 != null && draft.mx != null) {
      ctx.strokeStyle = "rgba(29, 78, 216, 0.55)";
      ctx.setLineDash([4, 3]);
      ctx.beginPath();
      ctx.moveTo(xl + draft.x1 * (xr - xl) * w, draft.y1 * h);
      ctx.lineTo(xl + draft.mx * (xr - xl) * w, draft.my * h);
      ctx.stroke();
      ctx.setLineDash([]);
    }
    if (draft && draft.type === "fib" && draft.x1 != null && draft.mx != null) {
      paintFib(
        ctx,
        {
          x1: draft.x1,
          y1: draft.y1,
          x2: draft.mx,
          y2: draft.my,
          priceLo: draft.priceLo,
          priceHi: draft.priceHi,
        },
        xl,
        xr,
        w,
        h
      );
    }
    var ch = host._drawCrosshair;
    var syncFollow =
      host.getAttribute("data-draw-sync-group") &&
      !host.getAttribute("data-draw-sync-lead");
    if (host._drawStructureOn && host._drawStructurePack && window.StructureMarkup) {
      paintStructureLayer(ctx, host, x0, x1, h);
    }
    if (ch && ch.x != null && host._crosshairOn !== false) {
      var cx = xl + ch.x * (xr - xl) * w;
      var cy = ch.y * h;
      ctx.strokeStyle = "rgba(26,39,68,0.55)";
      ctx.lineWidth = 1.1;
      ctx.setLineDash([5, 4]);
      ctx.beginPath();
      ctx.moveTo(cx, 0);
      ctx.lineTo(cx, h);
      ctx.stroke();
      if (!syncFollow && !ch.syncOnly) {
        ctx.beginPath();
        ctx.moveTo(x0, cy);
        ctx.lineTo(x1, cy);
        ctx.stroke();
      }
      ctx.setLineDash([]);
    }
  }

  function xNormInPlot(host, xFull) {
    var fr = plotFrac(host);
    var t = (xFull - fr.xl) / (fr.xr - fr.xl || 1);
    return Math.min(1, Math.max(0, t));
  }

  function normFromEvent(host, ev) {
    var stage = resolveStage(host);
    if (!stage) return { x: 0.5, y: 0.5 };
    var sr = stage.getBoundingClientRect();
    var plot = stagePlotBox(stage, host);
    var xFull = (ev.clientX - sr.left - plot.offX) / Math.max(plot.w, 1);
    var y = (ev.clientY - sr.top - plot.offY) / Math.max(plot.h, 1);
  var x = xNormInPlot(host, xFull);
    return {
      x: x,
      y: Math.min(1, Math.max(0, y)),
      xFull: Math.min(1, Math.max(0, xFull)),
    };
  }

  function crosshairIndex(host, xNorm) {
    var ch = host._drawCrosshairSeries;
    if (!ch || !ch.n) return -1;
    return Math.round(xNorm * Math.max(ch.n - 1, 0));
  }

  function updateCrosshairTip(host, ev, p) {
    var tip = host.querySelector(".chart-draw-tip");
    if (!tip) return;
    var key = host.getAttribute("data-chart-draw") || "default";
    var pr = prefOf(key);
    if (host._crosshairOn === false || pr.crosshair === false) {
      tip.hidden = true;
      return;
    }
    var idx = crosshairIndex(host, p.x);
    var rows = host._drawCrosshairSeries;
    if (!rows || idx < 0 || !rows.format) {
      tip.hidden = true;
      return;
    }
    tip.hidden = false;
    tip.innerHTML = rows.format(idx);
    if (typeof host._drawKpiUpdate === "function") {
      host._drawKpiUpdate(idx);
    }
    var rect = host.getBoundingClientRect();
    var left = ev.clientX - rect.left + 12;
    var top = ev.clientY - rect.top + 12;
    tip.style.left = "0px";
    tip.style.top = "0px";
    tip.style.visibility = "hidden";
    var tipW = tip.offsetWidth || 180;
    var tipH = tip.offsetHeight || 48;
    if (left + tipW > rect.width - 8) {
      left = ev.clientX - rect.left - tipW - 12;
    }
    if (top + tipH > rect.height - 8) {
      top = ev.clientY - rect.top - tipH - 12;
    }
    tip.style.visibility = "";
    tip.style.left = Math.max(8, left) + "px";
    tip.style.top = Math.max(8, top) + "px";
  }

  function paintStructureLayer(ctx, host, x0, x1, h) {
    var pack = host._drawStructurePack;
    if (!pack || !pack.ok) return;
    var labels = pack.labels || [];
    var lastTime = pack.bars && pack.bars.length ? pack.bars[pack.bars.length - 1].time : null;
    function xy(time, price) {
      if (host.getAttribute("data-chart-engine") === "lwc") {
        try {
          var surf = host._drawLwcSurf;
          var chart = surf && surf.chart;
          var series = surf && surf.series;
          if (chart && series) {
            var xL = chart.timeScale().timeToCoordinate(time);
            var yL = series.priceToCoordinate(price);
            if (xL != null && yL != null && !Number.isNaN(xL) && !Number.isNaN(yL)) {
              return { x: xL, y: yL };
            }
          }
        } catch (eLwc) {}
      }
      if (host._drawPanePrice && price != null) {
        var yn = 1 - (price - host._drawPanePrice.lo) / (host._drawPanePrice.hi - host._drawPanePrice.lo || 1);
        yn = host._drawPanePrice.y0 + yn * (host._drawPanePrice.y1 - host._drawPanePrice.y0);
        var ch = host._drawCrosshairSeries;
        var n = ch && ch.n ? ch.n : labels.length;
        var idx = 0;
        for (var i = 0; i < (pack.bars || []).length; i++) {
          if (pack.bars[i].time === time) {
            idx = i;
            break;
          }
        }
        var xn = n > 1 ? idx / (n - 1) : 0;
        return { x: x0 + xn * (x1 - x0), y: yn * h };
      }
      return null;
    }
    ctx.lineWidth = 1.2;
    ctx.strokeStyle = "#B89856";
    for (var li = 1; li < labels.length; li++) {
      var a = xy(labels[li - 1].time, labels[li - 1].price);
      var b = xy(labels[li].time, labels[li].price);
      if (!a || !b) continue;
      ctx.beginPath();
      ctx.moveTo(a.x, a.y);
      ctx.lineTo(b.x, b.y);
      ctx.stroke();
    }
    labels.forEach(function (s) {
      var p = xy(s.time, s.price);
      if (!p) return;
      ctx.fillStyle = s.kind === "H" ? "#a62626" : "#1d6b3a";
      ctx.beginPath();
      ctx.arc(p.x, p.y, 3, 0, Math.PI * 2);
      ctx.fill();
      ctx.font = "10px JetBrains Mono, monospace";
      ctx.fillStyle = "#1C1915";
      ctx.fillText(s.tag || s.kind, p.x + 4, p.y - 4);
    });
    (pack.hlines || []).forEach(function (hl) {
      var yPt = xy(lastTime, hl.y);
      if (!yPt) return;
      ctx.strokeStyle = hl.color || "#8a6a12";
      ctx.setLineDash([4, 3]);
      ctx.beginPath();
      ctx.moveTo(x0, yPt.y);
      ctx.lineTo(x1, yPt.y);
      ctx.stroke();
      ctx.setLineDash([]);
      drawLevelBadge(ctx, x1, yPt.y, hl.name + " " + Math.round(hl.y), hl.color);
    });
  }

  function paintStructureOnCanvas(ctx, surf, pack, canvas) {
    if (!ctx || !surf || !pack || !pack.ok) return;
    var host = surf.workspace;
    if (!host) return;
    var prev = host._drawStructurePack;
    host._drawStructurePack = pack;
    host._drawStructureOn = true;
    host._drawLwcSurf = surf;
    var fakeHost = host;
    var w = canvas.width;
    var h = canvas.height;
    var fr = plotFrac(fakeHost);
    var x0 = w * fr.xl;
    var x1 = w * fr.xr;
    paintStructureLayer(ctx, fakeHost, x0, x1, h);
    delete host._drawLwcSurf;
    host._drawStructurePack = prev;
  }

  function syncToolbarState(host) {
    var key = host.getAttribute("data-chart-draw") || "default";
    var pr = prefOf(key);
    var tb = host.querySelector(".chart-draw-toolbar");
    if (!tb) return;
    var chBtn = tb.querySelector("[data-draw-crosshair]");
    if (chBtn) {
      chBtn.classList.toggle("active", pr.crosshair !== false);
    }
    tb.querySelectorAll("[data-draw-pivot-period]").forEach(function (b) {
      b.classList.toggle("active", b.getAttribute("data-draw-pivot-period") === (pr.pivot || "week"));
    });
    var pt = tb.querySelector(".chart-draw-pivot-toggle");
    if (pt) pt.classList.toggle("active", !!host._drawPivotShow || !!pr.pivotOn);
    var st = tb.querySelector("[data-draw-structure]");
    if (st) st.classList.toggle("active", !!host._drawStructureOn);
  }

  function loadHtml2Canvas(cb) {
    if (window.html2canvas) {
      cb();
      return;
    }
    var s = document.createElement("script");
    s.src = "https://cdn.jsdelivr.net/npm/html2canvas@1.4.1/dist/html2canvas.min.js";
    s.onload = function () {
      cb();
    };
    s.onerror = function () {
      cb(new Error("html2canvas load failed"));
    };
    document.head.appendChild(s);
  }

  function photoRoot(host) {
    return (
      host.closest("[data-photo-root]") ||
      host.closest(".sh-mini-card") ||
      host.closest(".sh-chart-card") ||
      host.closest(".sh-ad-block") ||
      host
    );
  }

  function exportPhoto(host) {
    var root = photoRoot(host);
    var asOf =
      root.getAttribute("data-as-of") ||
      host.getAttribute("data-as-of") ||
      new Date().toISOString().slice(0, 10);
    var slug = host.getAttribute("data-chart-draw") || "chart";
    loadHtml2Canvas(function (err) {
      if (err || !window.html2canvas) {
        window.alert("Экспорт PNG недоступен: не удалось загрузить html2canvas.");
        return;
      }
      var tb = root.querySelector(".chart-draw-toolbar");
      if (tb) tb.classList.add("chart-draw-export-hide");
      window
        .html2canvas(root, {
          scale: 2,
          backgroundColor: "#ffffff",
          useCORS: true,
          ignoreElements: function (el) {
            return (
              el.classList &&
              (el.classList.contains("chart-draw-export-hide") ||
                el.classList.contains("chart-draw-tip"))
            );
          },
        })
        .then(function (canvas) {
          if (tb) tb.classList.remove("chart-draw-export-hide");
          canvas.toBlob(function (blob) {
            if (!blob) return;
            var a = document.createElement("a");
            a.download = "swenlin-" + slug + "-" + String(asOf).slice(0, 10) + ".png";
            a.href = URL.createObjectURL(blob);
            a.click();
            setTimeout(function () {
              URL.revokeObjectURL(a.href);
            }, 4000);
          }, "image/png");
        })
        .catch(function () {
          if (tb) tb.classList.remove("chart-draw-export-hide");
        });
    });
  }

  function applyLupaPreset(host, periodKey) {
    if (host.getAttribute("data-draw-slice-native") === "1") {
      var stageNative = resolveStage(host);
      if (!stageNative) return;
      var svgNative = stageNative.querySelector("svg[data-lupa-base], svg.bp-dual, svg.sh-pos-pring-stack");
      if (svgNative) {
        var baseNative;
        try {
          baseNative = JSON.parse(svgNative.getAttribute("data-lupa-base") || "");
        } catch (eN) {
          baseNative = null;
        }
        if (baseNative && baseNative.w) {
          var fullNative = baseNative.full || baseNative.x + baseNative.w;
          svgNative.setAttribute(
            "viewBox",
            "0 " +
              baseNative.y.toFixed(2) +
              " " +
              fullNative.toFixed(2) +
              " " +
              baseNative.h.toFixed(2)
          );
        } else {
          var vb = svgNative.viewBox.baseVal;
          if (vb && vb.width) {
            svgNative.setAttribute(
              "viewBox",
              vb.x + " " + vb.y + " " + vb.width + " " + vb.height
            );
          }
        }
      }
      paint(host);
      return;
    }
    var stage = resolveStage(host);
    if (!stage) return;
    var svg = stage.querySelector("svg[data-lupa-base], svg.bp-dual");
    if (!svg) return;
    var base;
    try {
      base = JSON.parse(svg.getAttribute("data-lupa-base") || "");
    } catch (e) {
      base = null;
    }
    if (!base || !base.w) return;
    var frac = LUPA_FRAC[periodKey];
    if (frac == null) frac = LUPA_FRAC["1y"];
    var w = base.w * frac;
    var x = base.x + base.w - w;
    var right = x + w;
    var full = base.full || base.x + base.w;
    var vbW = right >= base.x + base.w - 0.6 ? full : right;
    svg.setAttribute(
      "viewBox",
      "0 " +
        base.y.toFixed(2) +
        " " +
        vbW.toFixed(2) +
        " " +
        base.h.toFixed(2)
    );
    paint(host);
  }

  function applyHubPeriod(periodKey) {
    var hub = document.getElementById("isSentimentHub");
    if (hub) {
      hub.querySelectorAll(".chart-draw-host").forEach(function (h) {
        if (h.getAttribute("data-draw-slice-native") === "1") return;
        applyLupaPreset(h, periodKey);
      });
    }
    try {
      window.dispatchEvent(
        new CustomEvent("sentiment-hub-period", { detail: { period: periodKey } })
      );
    } catch (e) {}
  }

  function attach(host, opts) {
    if (!host) return;
    opts = opts || {};
    var key = opts.key || host.getAttribute("data-chart-draw");
    if (key) host.setAttribute("data-chart-draw", key);
    ensureStructure(host);
    var pr = prefOf(key || "default");
    host._drawMode = host._drawMode || "cursor";
    host._drawDraft = null;
    host._crosshairOn = pr.crosshair !== false;
    syncToolbarState(host);

    if (!host._drawWired) {
      host._drawWired = true;
      var stageEl = resolveStage(host);
      if (stageEl) {
        stageEl.addEventListener("mousemove", function (ev) {
          var p = normFromEvent(host, ev);
          var snapI = crosshairIndex(host, p.x);
          var snapN = host._drawCrosshairSeries && host._drawCrosshairSeries.n;
          if (snapN > 1 && snapI >= 0) {
            p = { x: snapI / (snapN - 1), y: p.y, xFull: p.xFull };
          }
          host._drawCrosshair = { x: p.x, y: p.y };
          updateCrosshairTip(host, ev, p);
          paint(host);
          syncCrosshairPeers(host, p, ev);
          if (isPcrEngine(host)) {
            try {
              window.dispatchEvent(
                new CustomEvent("chart-draw-pcr-hover", {
                  detail: { hostId: host.id, x: p.x, clientX: ev.clientX },
                })
              );
            } catch (e2) {}
          }
        });
        stageEl.addEventListener("mouseleave", function () {
          host._drawCrosshair = null;
          var tip = host.querySelector(".chart-draw-tip");
          if (tip) tip.hidden = true;
          if (typeof host._drawKpiUpdate === "function" && host._drawCrosshairSeries) {
            var lastI = Math.max(0, host._drawCrosshairSeries.n - 1);
            host._drawKpiUpdate(lastI);
          }
          paint(host);
          clearSyncPeers(host);
          if (isPcrEngine(host)) {
            try {
              window.dispatchEvent(
                new CustomEvent("chart-draw-pcr-hover", {
                  detail: { hostId: host.id, clear: true },
                })
              );
            } catch (e3) {}
          }
        });
      }

      host.addEventListener("click", function (ev) {
        var tb = ev.target && ev.target.closest ? ev.target.closest(".chart-draw-toolbar") : null;
        if (tb && host.contains(tb)) {
          var chT = ev.target.closest("[data-draw-crosshair]");
          if (chT) {
            var k0 = host.getAttribute("data-chart-draw") || "default";
            var p0 = prefOf(k0);
            p0.crosshair = p0.crosshair === false;
            host._crosshairOn = p0.crosshair !== false;
            chT.classList.toggle("active", host._crosshairOn);
            save();
            paint(host);
            return;
          }
          var pivT = ev.target.closest("[data-draw-pivot]");
          if (pivT) {
            var kP = host.getAttribute("data-chart-draw") || "default";
            var pP = prefOf(kP);
            host._drawPivotShow = !host._drawPivotShow;
            pP.pivotOn = host._drawPivotShow;
            save();
            syncToolbarState(host);
            paint(host);
            return;
          }
          var pivPer = ev.target.closest("[data-draw-pivot-period]");
          if (pivPer) {
            var kpp = host.getAttribute("data-chart-draw") || "default";
            var ppp = prefOf(kpp);
            ppp.pivot = pivPer.getAttribute("data-draw-pivot-period") || "week";
            host._drawPivotShow = true;
            ppp.pivotOn = true;
            save();
            syncToolbarState(host);
            paint(host);
            return;
          }
          var structBtn = ev.target.closest("[data-draw-structure]");
          if (structBtn) {
            host._drawStructureOn = !host._drawStructureOn;
            if (host._drawStructureOn && window.StructureMarkup && typeof host._drawStructureRefresh === "function") {
              host._drawStructureRefresh();
            }
            syncToolbarState(host);
            paint(host);
            return;
          }
          var modeBtn = ev.target.closest("button[data-draw-mode]");
          if (modeBtn) {
            host._drawMode = modeBtn.getAttribute("data-draw-mode") || "cursor";
            host._drawDraft = null;
            host.classList.remove("mode-draw", "mode-trend", "mode-level", "mode-fib", "mode-ray");
            host.querySelectorAll(".chart-draw-toolbar button[data-draw-mode]").forEach(function (b) {
              b.classList.toggle("active", b === modeBtn);
            });
            if (host._drawMode !== "cursor") {
              host.classList.add(modeClass(host._drawMode));
            }
            paint(host);
            return;
          }
          var act = ev.target.closest("button[data-draw-action]");
          if (act) {
            var k = host.getAttribute("data-chart-draw") || "default";
            var arr = linesOf(k);
            var action = act.getAttribute("data-draw-action");
            if (action === "undo" && arr.length) {
              arr.pop();
              save();
            }
            if (action === "clear") {
              store[k] = [];
              save();
            }
            if (action === "photo") {
              exportPhoto(host);
              return;
            }
            paint(host);
          }
          return;
        }
        if (host._drawMode === "cursor") return;
        var stage = resolveStage(host);
        if (!stage || !stage.contains(ev.target)) return;
        if (ev.target.closest && ev.target.closest(".chart-draw-toolbar")) return;
        var p = normFromEvent(host, ev);
        var k2 = host.getAttribute("data-chart-draw") || "default";
        var list = linesOf(k2);
        if (host._drawMode === "level") {
          list.push({
            type: "level",
            y: p.y,
            color: p.y < 0.55 ? "#15803d" : "#b91c1c",
          });
          save();
          paint(host);
          return;
        }
        if (host._drawMode === "fib") {
          if (!host._drawDraft) {
            var pane = host._drawPanePrice;
            var pl = pane ? yNormToValue(host, p.y) : null;
            host._drawDraft = {
              type: "fib",
              x1: p.x,
              y1: p.y,
              priceLo: pl,
              priceHi: pl,
            };
          } else {
            var pane2 = host._drawPanePrice;
            var lo = host._drawDraft.priceLo;
            var hi = yNormToValue(host, p.y);
            if (pane2 && lo != null && hi != null) {
              if (lo > hi) {
                var t = lo;
                lo = hi;
                hi = t;
              }
            }
            list.push({
              type: "fib",
              x1: host._drawDraft.x1,
              y1: host._drawDraft.y1,
              x2: p.x,
              y2: p.y,
              priceLo: lo,
              priceHi: hi,
            });
            host._drawDraft = null;
            save();
          }
          paint(host);
          return;
        }
        if (host._drawMode === "trend") {
          if (!host._drawDraft) {
            host._drawDraft = { type: "trend", x1: p.x, y1: p.y };
          } else {
            list.push({
              type: "trend",
              x1: host._drawDraft.x1,
              y1: host._drawDraft.y1,
              x2: p.x,
              y2: p.y,
              color: "#1d4ed8",
            });
            host._drawDraft = null;
            save();
          }
          paint(host);
          return;
        }
        if (host._drawMode === "ray") {
          if (!host._drawDraft) {
            host._drawDraft = { type: "ray", x1: p.x, y1: p.y };
          } else {
            list.push({
              type: "ray",
              x1: host._drawDraft.x1,
              y1: host._drawDraft.y1,
              x2: p.x,
              y2: p.y,
              color: "#0f766e",
            });
            host._drawDraft = null;
            save();
          }
          paint(host);
        }
      });

      host.addEventListener("mousemove", function (ev) {
        if (host._drawMode !== "trend" && host._drawMode !== "fib" && host._drawMode !== "ray") return;
        if (!host._drawDraft) return;
        var p = normFromEvent(host, ev);
        host._drawDraft.mx = p.x;
        host._drawDraft.my = p.y;
        if (host._drawMode === "fib" && host._drawPanePrice) {
          host._drawDraft.priceHi = yNormToValue(host, p.y);
        }
        paint(host);
      });

      host.addEventListener("dblclick", function (ev) {
        if (host._drawMode === "cursor") return;
        var p = normFromEvent(host, ev);
        var k3 = host.getAttribute("data-chart-draw") || "default";
        var list = linesOf(k3);
        var best = -1;
        var bestD = 0.04;
        list.forEach(function (ln, i) {
          if (ln.type === "level") {
            var d = Math.abs(ln.y - p.y);
            if (d < bestD) {
              bestD = d;
              best = i;
            }
          } else if (ln.type === "fib") {
            var yT = Math.min(ln.y1, ln.y2);
            var yB = Math.max(ln.y1, ln.y2);
            if (p.y >= yT - 0.02 && p.y <= yB + 0.02) {
              best = i;
              bestD = 0.01;
            }
          } else if (ln.type === "trend") {
            var dx = ln.x2 - ln.x1;
            var dy = ln.y2 - ln.y1;
            var t = ((p.x - ln.x1) * dx + (p.y - ln.y1) * dy) / (dx * dx + dy * dy + 1e-9);
            t = Math.min(1, Math.max(0, t));
            var px = ln.x1 + t * dx;
            var py = ln.y1 + t * dy;
            var d2 = Math.hypot(px - p.x, py - p.y);
            if (d2 < bestD) {
              bestD = d2;
              best = i;
            }
          }
        });
        if (best >= 0) {
          list.splice(best, 1);
          save();
          paint(host);
        }
      });

      if (typeof ResizeObserver !== "undefined") {
        var ro = new ResizeObserver(function () {
          paint(host);
        });
        var st = resolveStage(host);
        if (st) ro.observe(st);
      }
    }

    var pr2 = prefOf(key || "default");
    host._drawPivotShow = false;
    pr2.pivotOn = false;
    syncToolbarState(host);
    paint(host);
  }

  function afterBpPaint(host, groupId) {
    if (!host) return;
    attach(host, { key: "bpi:" + (groupId || host.getAttribute("data-bp-group") || "MOEX") });
  }

  window.ChartDrawOverlay = {
    attach: attach,
    afterBpPaint: afterBpPaint,
    repaint: paint,
    paintStructureOnCanvas: paintStructureOnCanvas,
    applyHubPeriod: applyHubPeriod,
    applyLupaPreset: applyLupaPreset,
    exportPhoto: exportPhoto,
  };
})();