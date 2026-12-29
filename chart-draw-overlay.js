/**
 * Рисование линий поверх SVG (нормализованные координаты 0–1).
 * localStorage: sentimentHubDrawings
 */
(function () {
  "use strict";

  var STORE = "sentimentHubDrawings";
  var store = {};
  try {
    store = JSON.parse(localStorage.getItem(STORE) || "{}") || {};
  } catch (e) {
    store = {};
  }

  function save() {
    try {
      localStorage.setItem(STORE, JSON.stringify(store));
    } catch (e) {}
  }

  function linesOf(key) {
    if (!key) return [];
    if (!Array.isArray(store[key])) store[key] = [];
    return store[key];
  }

  function modeClass(mode) {
    if (mode === "trend" || mode === "level") return "mode-" + mode;
    return "mode-draw";
  }

  var LUPA_FRAC = { "6m": 0.16, "1y": 0.32, all: 1 };

  var TOOLBAR_HTML =
    '<div class="chart-draw-toolbar">' +
    '<button type="button" class="chart-draw-lupa-toggle" title="Лупа по времени">🔍</button>' +
    '<button type="button" data-lupa-preset="6m">6м</button>' +
    '<button type="button" data-lupa-preset="1y">1г</button>' +
    '<button type="button" data-lupa-preset="all">всё</button>' +
    '<button type="button" data-lupa-preset="reset">↺</button>' +
    '<span class="chart-draw-sep">|</span>' +
    '<button type="button" data-draw-mode="cursor" class="active">Курсор</button>' +
    '<button type="button" data-draw-mode="trend">Тренд</button>' +
    '<button type="button" data-draw-mode="level">Уровень</button>' +
    '<button type="button" data-draw-action="undo">↺ шаг</button>' +
    '<button type="button" data-draw-action="clear">Очистить</button>' +
    '<span class="chart-draw-hint">лупа · тренд 2 кл · уровень 1 кл</span>' +
    "</div>";

  function ensureStructure(host) {
    if (!host) return null;
    var oldLupa = host.querySelector(":scope > .svg-lupa-bar");
    if (oldLupa) oldLupa.remove();
    if (!host.querySelector(".chart-draw-toolbar")) {
      host.insertAdjacentHTML("afterbegin", TOOLBAR_HTML);
    }
    var stage = host.querySelector(".chart-draw-stage");
    if (!stage) {
      stage = document.createElement("div");
      stage.className = "chart-draw-stage";
      var pane = host.querySelector(".bp-lupa-pane");
      if (pane) {
        host.insertBefore(stage, pane);
        stage.appendChild(pane);
      } else {
        var svg = host.querySelector("svg");
        if (svg && !svg.closest(".chart-draw-stage")) {
          host.appendChild(stage);
          stage.appendChild(svg);
        } else {
          host.appendChild(stage);
        }
      }
    }
    var canvas = stage.querySelector(".chart-draw-canvas");
    if (!canvas) {
      canvas = document.createElement("canvas");
      canvas.className = "chart-draw-canvas";
      canvas.setAttribute("aria-hidden", "true");
      stage.appendChild(canvas);
    }
    host.classList.add("chart-draw-host");
    return stage;
  }

  function stagePlotBox(stage) {
    var svg = stage.querySelector("svg");
    if (!svg) {
      return {
        w: stage.clientWidth || 720,
        h: stage.clientHeight || 360,
        offX: 0,
        offY: 0,
      };
    }
    var sr = stage.getBoundingClientRect();
    var r = svg.getBoundingClientRect();
    return {
      w: Math.max(1, r.width),
      h: Math.max(1, r.height),
      offX: r.left - sr.left,
      offY: r.top - sr.top,
    };
  }

  function resizeCanvas(host) {
    var stage = host.querySelector(".chart-draw-stage");
    if (!stage) return;
    var canvas = stage.querySelector(".chart-draw-canvas");
    if (!canvas) return;
    var box = stagePlotBox(stage);
    var w = box.w;
    var h = box.h;
    canvas.style.left = box.offX + "px";
    canvas.style.top = box.offY + "px";
    var dpr = window.devicePixelRatio || 1;
    canvas.width = Math.max(1, Math.floor(w * dpr));
    canvas.height = Math.max(1, Math.floor(h * dpr));
    canvas.style.width = w + "px";
    canvas.style.height = h + "px";
    var ctx = canvas.getContext("2d");
    if (ctx) ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  }

  function paint(host) {
    resizeCanvas(host);
    var stage = host.querySelector(".chart-draw-stage");
    var canvas = stage && stage.querySelector(".chart-draw-canvas");
    if (!canvas) return;
    var ctx = canvas.getContext("2d");
    if (!ctx) return;
    var box = stagePlotBox(stage);
    var w = box.w;
    var h = box.h;
    var xl = parseFloat(host.getAttribute("data-draw-plot-l") || "0.072");
    var xr = parseFloat(host.getAttribute("data-draw-plot-r") || "0.983");
    var x0 = w * xl;
    var x1 = w * xr;
    ctx.clearRect(0, 0, w, h);
    var key = host.getAttribute("data-chart-draw") || "default";
    var lines = linesOf(key);
    lines.forEach(function (ln) {
      if (!ln || ln.type === "level") {
        var y = (ln.y != null ? ln.y : 0.5) * h;
        ctx.strokeStyle = ln.color || (ln.y < 0.5 ? "#15803d" : "#b91c1c");
        ctx.lineWidth = 1.8;
        ctx.setLineDash(ln.dashed ? [5, 4] : []);
        ctx.beginPath();
        ctx.moveTo(x0, y);
        ctx.lineTo(x1, y);
        ctx.stroke();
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
    });
    var draft = host._drawDraft;
    if (draft && draft.type === "trend" && draft.x1 != null && draft.mx != null) {
      ctx.strokeStyle = "rgba(29, 78, 216, 0.55)";
      ctx.setLineDash([4, 3]);
      ctx.beginPath();
      ctx.moveTo(xl + draft.x1 * (xr - xl) * w, draft.y1 * h);
      ctx.lineTo(xl + draft.mx * (xr - xl) * w, draft.my * h);
      ctx.stroke();
    }
  }

  function normFromEvent(host, ev) {
    var stage = host.querySelector(".chart-draw-stage");
    var sr = stage.getBoundingClientRect();
    var plot = stagePlotBox(stage);
    var x = (ev.clientX - sr.left - plot.offX) / Math.max(plot.w, 1);
    var y = (ev.clientY - sr.top - plot.offY) / Math.max(plot.h, 1);
    return {
      x: Math.min(1, Math.max(0, x)),
      y: Math.min(1, Math.max(0, y)),
    };
  }

  function attach(host, opts) {
    if (!host) return;
    opts = opts || {};
    var key = opts.key || host.getAttribute("data-chart-draw");
    if (key) host.setAttribute("data-chart-draw", key);
    ensureStructure(host);
    host._drawMode = host._drawMode || "cursor";
    host._drawDraft = null;

    if (!host._drawWired) {
      host._drawWired = true;
      host.addEventListener("click", function (ev) {
        var tb = ev.target && ev.target.closest ? ev.target.closest(".chart-draw-toolbar") : null;
        if (tb && host.contains(tb)) {
          var modeBtn = ev.target.closest("button[data-draw-mode]");
          if (modeBtn) {
            host._drawMode = modeBtn.getAttribute("data-draw-mode") || "cursor";
            host._drawDraft = null;
            host.classList.remove("mode-draw", "mode-trend", "mode-level");
            host.querySelectorAll(".chart-draw-toolbar button[data-draw-mode]").forEach(function (b) {
              b.classList.toggle("active", b === modeBtn);
            });
            if (host._drawMode === "trend" || host._drawMode === "level") {
              host.classList.add(modeClass(host._drawMode));
            }
            paint(host);
            return;
          }
          var act = ev.target.closest("button[data-draw-action]");
          if (act) {
            var k = host.getAttribute("data-chart-draw") || "default";
            var arr = linesOf(k);
            if (act.getAttribute("data-draw-action") === "undo" && arr.length) {
              arr.pop();
              save();
            }
            if (act.getAttribute("data-draw-action") === "clear") {
              store[k] = [];
              save();
            }
            paint(host);
          }
          return;
        }
        if (host._drawMode === "cursor") return;
        var stage = host.querySelector(".chart-draw-stage");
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
        }
      });

      host.addEventListener("mousemove", function (ev) {
        if (host._drawMode !== "trend" || !host._drawDraft) return;
        var p = normFromEvent(host, ev);
        host._drawDraft.mx = p.x;
        host._drawDraft.my = p.y;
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
        var st = host.querySelector(".chart-draw-stage");
        if (st) ro.observe(st);
      }
    }

    wireLupa(host);
    paint(host);
  }

  function wireLupa(host) {
    var stage = host.querySelector(".chart-draw-stage");
    var svg = stage && stage.querySelector("svg[data-lupa-base], svg.bp-dual");
    var bar = host.querySelector(".chart-draw-toolbar");
    if (!svg || !bar || bar.dataset.lupaWired === "1") return;
    bar.dataset.lupaWired = "1";
    var base;
    try {
      base = JSON.parse(svg.getAttribute("data-lupa-base") || "");
    } catch (e) {
      base = null;
    }
    if (!base || !base.w) return;
    var cur = { x: base.x, y: base.y, w: base.w, h: base.h };
    var lupaOn = false;

    function clampX(vb) {
      var w = Math.min(Math.max(vb.w, base.w * 0.06), base.w);
      var x = Math.min(Math.max(vb.x, base.x), base.x + base.w - w);
      return { x: x, y: base.y, w: w, h: base.h };
    }
    function apply(vb) {
      cur = clampX(vb);
      svg.setAttribute(
        "viewBox",
        cur.x.toFixed(2) +
          " " +
          cur.y.toFixed(2) +
          " " +
          cur.w.toFixed(2) +
          " " +
          cur.h.toFixed(2)
      );
      paint(host);
    }
    function preset(key) {
      var frac = LUPA_FRAC[key];
      if (frac == null) frac = LUPA_FRAC["1y"];
      var w = base.w * frac;
      apply({ x: base.x + base.w - w, y: base.y, w: w, h: base.h });
    }

    bar.addEventListener("click", function (ev) {
      var lp = ev.target && ev.target.closest ? ev.target.closest("[data-lupa-preset]") : null;
      if (lp && bar.contains(lp)) {
        var key = lp.getAttribute("data-lupa-preset");
        if (key === "reset") preset("1y");
        else preset(key);
        lupaOn = true;
        host.classList.add("svg-lupa-on");
        var tg = bar.querySelector(".chart-draw-lupa-toggle");
        if (tg) tg.classList.add("active");
        ev.stopPropagation();
        return;
      }
      if (ev.target && ev.target.closest && ev.target.closest(".chart-draw-lupa-toggle")) {
        lupaOn = !lupaOn;
        host.classList.toggle("svg-lupa-on", lupaOn);
        ev.target.classList.toggle("active", lupaOn);
        ev.stopPropagation();
      }
    });

    svg.addEventListener(
      "wheel",
      function (ev) {
        if (!lupaOn && !ev.altKey) return;
        ev.preventDefault();
        var rect = svg.getBoundingClientRect();
        var mx = (ev.clientX - rect.left) / Math.max(rect.width, 1);
        var nextLen =
          ev.deltaY < 0 ? Math.max(base.w * 0.06, cur.w * 0.82) : Math.min(base.w, cur.w * 1.22);
        var nx = cur.x + cur.w * mx - nextLen * mx;
        apply({ x: nx, y: base.y, w: nextLen, h: base.h });
        lupaOn = true;
        host.classList.add("svg-lupa-on");
      },
      { passive: false }
    );
  }

  function afterBpPaint(host, groupId) {
    if (!host) return;
    attach(host, { key: "bpi:" + (groupId || host.getAttribute("data-bp-group") || "MOEX") });
  }

  window.ChartDrawOverlay = { attach: attach, afterBpPaint: afterBpPaint, repaint: paint };
})();