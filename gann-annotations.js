/**
 * GANN ANNOTATIONS v1.1 — метки, заметки, журнал, история индикаторов и вердиктов
 * Drop-in модуль для dashboard.html (TERMINAL · GANN / RADAR).
 *
 * УСТАНОВКА:
 *   1) положите файл рядом с dashboard.html (или в папку сайта);
 *   2) добавьте перед ПОСЛЕДНИМ </body> (первый </body> в файле — внутри JS-строки!):
 *        <script src="gann-annotations.js" defer></script>
 *      Модуль сам найдёт все графики с рисованием (.chart-draw-host),
 *      добавит в их тулбары кнопки «Метка» и «Заметка», повесит свой слой
 *      поверх .chart-draw-canvas и создаст плавающий Журнал (слева внизу).
 *
 * ЧТО ДЕЛАЕТ:
 *   • 📍 Метка — флажок-событие на (дата, значение): клик по графику → форма;
 *   • 📝 Заметка — нумерованный квадрат + запись в Журнале;
 *   • Журнал — все метки/заметки, поиск, клик = подсветить на графике;
 *     кнопка «⇄» — колоночный режим справа (на всю высоту) / плавающий слева;
 *   • История индикаторов — при каждом открытии/пересборе дашборда сегодняшние
 *     значения (IMOEX, RVI, AAII, NAAIM, BPI, PCR) дописываются в накопитель
 *     → ряд собирается даже у «текущих» метрик;
 *   • История вердиктов — заголовок вердикта сентимент-хаба («Ширина слабая · …»)
 *     по дням: сначала из открытой панели (#isSentimentVerdict), иначе из
 *     DATA.bullishPercent.verdict; лента дней + список с цветовыми кодами;
 *   • Экспорт/импорт JSON (разметка + история + вердикты), экспорт CSV;
 *   • Хранение: localStorage (gannAnnotations.v1, gannIndHistory.v1).
 *
 * Не ломает существующий ChartDrawOverlay: рисует поверх его canvas,
 * перехватывает клики только когда активен свой инструмент.
 */
(function () {
  "use strict";
  if (window.__gannAnnotations) return;
  window.__gannAnnotations = true;

  /* ============ хранилище ============ */
  var ANN_KEY = "gannAnnotations.v1";
  var HIST_KEY = "gannIndHistory.v1";
  var ann = { markers: [], notes: [], seq: 1 };
  var hist = { v: 1, data: {}, verdicts: [] };
  var storageOk = true;
  try {
    var a = JSON.parse(localStorage.getItem(ANN_KEY) || "null");
    if (a && a.markers) ann = a;
    var h = JSON.parse(localStorage.getItem(HIST_KEY) || "null");
    if (h && h.data) hist = h;
  } catch (e) { storageOk = false; }
  if (!Array.isArray(hist.verdicts)) hist.verdicts = [];
  if (!ann.ui) ann.ui = { side: "left" };
  var saveT = null;
  function save() {
    if (!storageOk) return;
    clearTimeout(saveT);
    saveT = setTimeout(function () {
      try {
        localStorage.setItem(ANN_KEY, JSON.stringify(ann));
        localStorage.setItem(HIST_KEY, JSON.stringify(hist));
      } catch (e) { storageOk = false; }
    }, 200);
  }

  /* ============ утилиты ============ */
  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"]/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c];
    });
  }
  function cssVar(name, fb) {
    try {
      var v = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
      return v || fb;
    } catch (e) { return fb; }
  }
  function resolveStage(host) {
    if (host.getAttribute("data-chart-engine") === "pcr") return host.querySelector(".pcr-w-stage");
    if (host.getAttribute("data-chart-engine") === "lwc") {
      return host.querySelector(".chart-draw-stage") || host.querySelector("#price");
    }
    return host.querySelector(".chart-draw-stage");
  }
  function plotFrac(host) {
    return {
      xl: parseFloat(host.getAttribute("data-draw-plot-l") || "0.072"),
      xr: parseFloat(host.getAttribute("data-draw-plot-r") || "0.983")
    };
  }
  /* копия stagePlotBox из ChartDrawOverlay — геометрия графика */
  function stagePlotBox(host) {
    var stage = resolveStage(host);
    if (!stage) return { w: 720, h: 360, offX: 0, offY: 0 };
    if (host.getAttribute("data-chart-engine") === "pcr") {
      var cv = stage.querySelector("canvas[data-cv]") || stage;
      var sr = stage.getBoundingClientRect(), r = cv.getBoundingClientRect();
      return { w: Math.max(1, r.width), h: Math.max(1, r.height), offX: r.left - sr.left, offY: r.top - sr.top };
    }
    var sr2 = stage.getBoundingClientRect();
    var svg = stage.querySelector("svg");
    if (host.getAttribute("data-draw-slice-native") === "1" && svg) {
      var rS = svg.getBoundingClientRect();
      return { w: Math.max(1, rS.width), h: Math.max(1, rS.height), offX: Math.max(0, rS.left - sr2.left), offY: Math.max(0, rS.top - sr2.top) };
    }
    if (!svg) return { w: stage.clientWidth || 720, h: stage.clientHeight || 360, offX: 0, offY: 0 };
    var r2 = svg.getBoundingClientRect();
    return { w: Math.max(1, r2.width), h: Math.max(1, r2.height), offX: r2.left - sr2.left, offY: r2.top - sr2.top };
  }
  /* событие → нормализованные координаты (как normFromEvent в ChartDrawOverlay) */
  function normFromEvent(host, ev) {
    var stage = resolveStage(host);
    if (!stage) return { x: 0.5, y: 0.5 };
    var sr = stage.getBoundingClientRect();
    var plot = stagePlotBox(host);
    var xFull = (ev.clientX - sr.left - plot.offX) / Math.max(plot.w, 1);
    var y = (ev.clientY - sr.top - plot.offY) / Math.max(plot.h, 1);
    var fr = plotFrac(host);
    var t = (xFull - fr.xl) / (fr.xr - fr.xl || 1);
    return { x: Math.min(1, Math.max(0, t)), y: Math.min(1, Math.max(0, y)) };
  }
  /* y-нормаль → значение (как yNormToValue) */
  function yNormToValue(host, yNorm) {
    try {
      if (typeof host._drawYAt === "function") return host._drawYAt(yNorm);
      var pane = host._drawPanePrice;
      if (pane && yNorm >= pane.y0 && yNorm <= pane.y1) {
        var t = (yNorm - pane.y0) / (pane.y1 - pane.y0 || 1);
        return pane.lo + (1 - t) * (pane.hi - pane.lo);
      }
    } catch (e) {}
    return null;
  }
  function decOf(host) {
    return parseInt(host.getAttribute("data-draw-value-d") || "1", 10) || 1;
  }
  function fmtVal(host, v) {
    if (v == null || isNaN(Number(v))) return "—";
    return Number(v).toFixed(decOf(host));
  }
  /* дата под кликом: из _drawCrosshairSeries.format(idx) — первый <b>…</b> */
  function dateForX(host, xNorm) {
    try {
      if (typeof host._annoDateForX === "function") {
        var d0 = host._annoDateForX(xNorm);
        if (d0) return d0;
      }
      var s = host._drawCrosshairSeries;
      if (!s || !s.n) return "";
      var idx = Math.round(xNorm * Math.max(s.n - 1, 0));
      var html = s.format(idx);
      var m = /<b>\s*([^<]+?)\s*<\/b>/.exec(html);
      if (m) return m[1];
    } catch (e) {}
    return "";
  }
  var HOST_TITLES = {
    candlesMain: "Свечи · стратегии",
    sentimentAd: "Ширина · A/D",
    sentimentFear: "Страх · RVI",
    sentimentPcr: "Опционы · PCR",
    sentimentPosition: "Позиционирование · IMOEX"
  };
  function hostTitle(key) {
    if (HOST_TITLES[key]) return HOST_TITLES[key];
    if (key && key.indexOf("bpi:") === 0) return "BPI · " + key.slice(4);
    return key || "график";
  }

  /* ============ отрисовка поверх canvas ============ */
  var ICONS = ["⚠", "★", "◉", "▲", "▼", "✱"];
  function MCOLORS() {
    return {
      up: cssVar("--up", "#1B6B3A"),
      down: cssVar("--down", "#A62626"),
      warn: cssVar("--warn", "#8A5A12"),
      blue: cssVar("--blue", "#1D3E6E")
    };
  }
  function noteOrder(id) {
    var n = 0;
    for (var i = 0; i < ann.notes.length; i++) if (ann.notes[i].id === id) return i + 1;
    return n;
  }
  function paintAnnotations(host) {
    var stage = resolveStage(host);
    var canvas = stage && (stage.querySelector(".chart-draw-canvas") || stage.querySelector("canvas[data-cv]"));
    if (!canvas) return;
    var ctx = canvas.getContext("2d");
    if (!ctx) return;
    var key = host.getAttribute("data-chart-draw") || "default";
    var w = parseFloat(canvas.style.width) || canvas.clientWidth || 720;
    var h = parseFloat(canvas.style.height) || canvas.clientHeight || 360;
    var fr = plotFrac(host);
    var PALC = {
      ink: cssVar("--ink", "#1C1915"),
      card: cssVar("--card", "#FCF8E3"),
      rule: cssVar("--rule", "#B89856"),
      chip: cssVar("--chip", "#F3E7B8"),
      muted: cssVar("--muted", "#5C4F38")
    };
    var MC = MCOLORS();
    var mono = '"JetBrains Mono",Consolas,monospace';
    function pxOf(xn) { return (fr.xl + xn * (fr.xr - fr.xl)) * w; }

    /* метки: флажок сверху + точка + пунктирный вынос */
    ann.markers.forEach(function (m) {
      if (m.host !== key) return;
      var x = pxOf(m.x), y = m.y * h;
      if (x < -60 || x > w + 60) return;
      var col = MC[m.color] || PALC.ink;
      ctx.save();
      ctx.font = "10px " + mono;
      var label = (m.icon || "⚠") + " " + (m.label || "");
      var tw = ctx.measureText(label).width + 10;
      var fx = Math.max(2, Math.min(w - tw - 2, x - tw / 2));
      ctx.strokeStyle = col; ctx.setLineDash([2, 3]); ctx.lineWidth = 1;
      ctx.beginPath(); ctx.moveTo(x, 16); ctx.lineTo(x, y); ctx.stroke(); ctx.setLineDash([]);
      ctx.fillStyle = col; ctx.fillRect(fx, 2, tw, 14);
      ctx.fillStyle = PALC.card; ctx.textAlign = "left"; ctx.textBaseline = "middle";
      ctx.fillText(label, fx + 5, 9.5);
      ctx.beginPath(); ctx.arc(x, y, 4.5, 0, 7); ctx.fill();
      ctx.strokeStyle = PALC.card; ctx.lineWidth = 2; ctx.stroke();
      ctx.restore();
    });
    /* заметки: нумерованный квадрат */
    ann.notes.forEach(function (nt, ord) {
      if (nt.host !== key) return;
      var x = pxOf(nt.x), y = nt.y * h;
      if (x < -30 || x > w + 30) return;
      ctx.save();
      ctx.fillStyle = PALC.chip; ctx.strokeStyle = PALC.rule; ctx.lineWidth = 1.4;
      ctx.fillRect(x - 7, y - 7, 14, 14); ctx.strokeRect(x - 7, y - 7, 14, 14);
      ctx.fillStyle = PALC.ink; ctx.font = "bold 9px " + mono;
      ctx.textAlign = "center"; ctx.textBaseline = "middle";
      ctx.fillText(String(ord + 1), x, y + 0.5);
      ctx.restore();
    });
    /* подсветка «показать из журнала» */
    if (host._annoPulse && Date.now() < host._annoPulse.until) {
      var p = host._annoPulse;
      var px = pxOf(p.x), py = p.y * h;
      var t = (host._annoPulse.until - Date.now()) / 1600;
      ctx.save();
      ctx.strokeStyle = PALC.rule; ctx.globalAlpha = Math.max(0, t);
      ctx.lineWidth = 2.5;
      ctx.beginPath(); ctx.arc(px, py, 6 + (1 - t) * 22, 0, 7); ctx.stroke();
      ctx.restore();
    } else if (host._annoPulse) host._annoPulse = null;
  }

  /* перехват repaint: свой слой — после их отрисовки */
  function patchOverlay() {
    if (!window.ChartDrawOverlay) return false;
    var orig = window.ChartDrawOverlay.repaint;
    if (orig && !orig.__ga) {
      var wrapped = function (host) {
        var r = orig.call(window.ChartDrawOverlay, host);
        try { paintAnnotations(host); } catch (e) {}
        return r;
      };
      wrapped.__ga = true;
      window.ChartDrawOverlay.repaint = wrapped;
    }
    var origBp = window.ChartDrawOverlay.afterBpPaint;
    if (origBp && !origBp.__ga) {
      var wBp = function (host) {
        var r = origBp.call(window.ChartDrawOverlay, host);
        try { paintAnnotations(host); } catch (e) {}
        return r;
      };
      wBp.__ga = true;
      window.ChartDrawOverlay.afterBpPaint = wBp;
    }
    return true;
  }

  /* ============ скан хостов + кнопки в тулбар ============ */
  function injectToolbar(host) {
    var tb = host.querySelector(".chart-drow-toolbar, .chart-draw-toolbar");
    if (!tb) return;
    if (tb.querySelector("[data-anno-tool]")) return;
    var sep = document.createElement("span");
    sep.className = "chart-draw-sep";
    sep.textContent = "|";
    tb.appendChild(sep);
    ["mark", "note"].forEach(function (t) {
      var b = document.createElement("button");
      b.type = "button";
      b.setAttribute("data-anno-tool", t);
      b.title = t === "mark" ? "Метка-событие: клик по графику" : "Заметка: клик по графику";
      b.textContent = t === "mark" ? "📍 Метка" : "📝 Заметка";
      b.addEventListener("click", function (ev) {
        ev.stopPropagation();
        toggleTool(host, t);
      });
      tb.appendChild(b);
    });
  }
  function syncGroupPeers(host) {
    var g = host.getAttribute("data-draw-sync-group");
    if (!g) return [host];
    return Array.prototype.slice.call(document.querySelectorAll('[data-draw-sync-group="' + g + '"]'));
  }
  function toggleTool(host, tool) {
    var peers = syncGroupPeers(host);
    var already = host._annoTool === tool;
    peers.forEach(function (ph) { ph._annoTool = already ? null : tool; });
    /* гасим режим рисования их оверлея на всей группе */
    peers.forEach(function (ph) {
      ph._drawDraft = null;
      ph._drawMode = "cursor";
      ph.classList.toggle("mode-anno", !!ph._annoTool);
      ph.classList.remove("mode-draw", "mode-trend", "mode-level", "mode-fib", "mode-ray");
      ph.querySelectorAll(".chart-draw-toolbar button[data-draw-mode]").forEach(function (b) {
        b.classList.toggle("active", b.getAttribute("data-draw-mode") === "cursor");
      });
      ph.querySelectorAll(".chart-draw-toolbar [data-anno-tool]").forEach(function (b) {
        b.classList.toggle("active", !already && b.getAttribute("data-anno-tool") === tool);
      });
      try { if (window.ChartDrawOverlay) window.ChartDrawOverlay.repaint(ph); } catch (e) {}
    });
  }
  function wireHost(host) {
    if (host._annoWired) { injectToolbar(host); return; }
    host._annoWired = true;
    injectToolbar(host);
    /* клики: перехват в capture-фазе, пока активен наш инструмент */
    host.addEventListener("click", function (ev) {
      if (!host._annoTool) return;
      if (ev.target.closest && ev.target.closest(".chart-draw-toolbar, .ga-pop, .ga-dock")) return;
      var stage = resolveStage(host);
      if (!stage || !stage.contains(ev.target)) return;
      ev.stopPropagation();
      ev.preventDefault();
      var p = normFromEvent(host, ev);
      var date = dateForX(host, p.x);
      var value = yNormToValue(host, p.y);
      if (host.getAttribute("data-chart-engine") === "lwc" && typeof host._lwcPickAt === "function") {
        var pick = host._lwcPickAt(ev);
        if (pick) {
          p = { x: pick.x, y: pick.y };
          if (pick.date) date = pick.date;
          if (pick.value != null) value = pick.value;
        }
      }
      openPopover(host._annoTool === "mark" ? "marker" : "note", host, p, date, value, ev.clientX, ev.clientY);
    }, true);
  }
  var vDomSeen = false;
  function scanHosts() {
    try { patchOverlay(); } catch (e) {}
    document.querySelectorAll(".chart-draw-host").forEach(wireHost);
    /* вердикт хаба появился на экране — фиксируем показанный заголовок (1 раз за сессию) */
    if (!vDomSeen && document.querySelector("#isSentimentVerdict")) {
      vDomSeen = true;
      try { if (verdictSnapshot()) renderDock(); } catch (e) {}
    }
  }
  /* наблюдатели: хосты появляются при открытии вкладок/панелей */
  var scanT = null;
  function queueScan() {
    clearTimeout(scanT);
    scanT = setTimeout(scanHosts, 300);
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", queueScan);
  else queueScan();
  try {
    var mo = new MutationObserver(queueScan);
    mo.observe(document.documentElement, { childList: true, subtree: true });
  } catch (e) {}
  setInterval(scanHosts, 4000);

  /* ============ поповер метки/заметки ============ */
  var pop = null;
  function ensurePop() {
    if (pop) return pop;
    pop = document.createElement("div");
    pop.className = "ga-pop";
    document.body.appendChild(pop);
    return pop;
  }
  var popCtx = null;
  function openPopover(kind, host, p, date, value, cx, cy) {
    ensurePop();
    popCtx = { kind: kind, host: host, p: p, date: date, value: value, editing: null };
    var title = hostTitle(host.getAttribute("data-chart-draw") || "");
    var anchor = (date ? date + " · " : "") + fmtVal(host, value) + " · " + title;
    var html = '<div class="ga-cap">' + (kind === "marker" ? "Метка" : "Заметка") + " · " + esc(anchor) + "</div>";
    var icSel = "⚠", colSel = "down";
    if (kind === "marker") {
      html += '<label>значок</label><div class="ga-icons">';
      ICONS.forEach(function (ic) { html += '<button type="button" data-ic="' + ic + '">' + ic + "</button>"; });
      html += "</div>";
      html += '<label>цвет</label><div class="ga-colors">';
      ["down", "up", "warn", "blue"].forEach(function (c) {
        html += '<button type="button" data-col="' + c + '" data-c="' + c + '"></button>';
      });
      html += "</div>";
      html += '<label>подпись (до 24 симв.)</label><input type="text" maxlength="24" id="gaLabel" placeholder="например: пробой уровня">';
    } else {
      html += '<label>текст заметки</label><textarea id="gaText" rows="4" placeholder="что вы видите на этой дате…"></textarea>';
    }
    html += '<div class="ga-btns"><button type="button" class="ga-btn ga-del" id="gaDel" style="display:none">✕ удалить</button><span><button type="button" class="ga-btn" id="gaCancel">отмена</button> <button type="button" class="ga-btn ga-save" id="gaSave">сохранить</button></span></div>';
    pop.innerHTML = html;
    pop.classList.add("open");
    var x = Math.min((cx || 200) + 8, window.innerWidth - 300);
    var y = Math.min((cy || 200) + 8, window.innerHeight - 240);
    pop.style.left = Math.max(8, x) + "px";
    pop.style.top = Math.max(8, y) + "px";
    pop.querySelectorAll(".ga-icons button").forEach(function (b) {
      b.addEventListener("click", function () {
        icSel = b.getAttribute("data-ic");
        pop.querySelectorAll(".ga-icons button").forEach(function (x2) { x2.classList.toggle("sel", x2 === b); });
      });
    });
    pop.querySelectorAll(".ga-colors button").forEach(function (b) {
      b.addEventListener("click", function () {
        colSel = b.getAttribute("data-col");
        pop.querySelectorAll(".ga-colors button").forEach(function (x2) { x2.classList.toggle("sel", x2 === b); });
      });
    });
    pop.querySelector("#gaCancel").addEventListener("click", closePopover);
    pop.querySelector("#gaSave").addEventListener("click", function () {
      if (!popCtx) return;
      var c = popCtx;
      if (c.kind === "marker") {
        var lab = (pop.querySelector("#gaLabel").value || "").trim() || "событие";
        if (c.editing) {
          c.editing.icon = icSel; c.editing.color = colSel;
          c.editing.label = lab; c.editing.date = c.date; c.editing.value = c.value;
        } else {
          ann.markers.push({ id: ann.seq++, host: c.host.getAttribute("data-chart-draw") || "default", x: c.p.x, y: c.p.y, date: c.date, value: c.value, icon: icSel, color: colSel, label: lab, ts: Date.now() });
        }
      } else {
        var txt = (pop.querySelector("#gaText").value || "").trim();
        if (!txt) { closePopover(); return; }
        if (c.editing) { c.editing.text = txt; c.editing.date = c.date; c.editing.value = c.value; }
        else ann.notes.push({ id: ann.seq++, host: c.host.getAttribute("data-chart-draw") || "default", x: c.p.x, y: c.p.y, date: c.date, value: c.value, text: txt, ts: Date.now() });
      }
      save();
      closePopover();
      repaintHost(c.host);
      renderDock();
    });
    var focusEl = pop.querySelector(kind === "marker" ? "#gaLabel" : "#gaText");
    if (focusEl) focusEl.focus();
  }
  function openEditPopover(item) {
    var host = document.querySelector('[data-chart-draw="' + item.host + '"]');
    if (!host) { alert("Панель «" + hostTitle(item.host) + "» сейчас не открыта — откройте её и кликните по метке."); return; }
    openPopover(item.text != null ? "note" : "marker", host, { x: item.x, y: item.y }, item.date, item.value, window.innerWidth - 320, 120);
    popCtx.editing = item;
    if (item.text != null) {
      pop.querySelector("#gaText").value = item.text;
    } else {
      pop.querySelector("#gaLabel").value = item.label;
      pop.querySelector(".ga-icons [data-ic='" + item.icon + "']").classList.add("sel");
      pop.querySelector(".ga-colors [data-col='" + item.color + "']").classList.add("sel");
      popCtx.icSel = item.icon; popCtx.colSel = item.color;
    }
    pop.querySelector("#gaDel").style.display = "";
    pop.querySelector("#gaDel").onclick = function () {
      if (item.text != null) ann.notes = ann.notes.filter(function (x) { return x !== item; });
      else ann.markers = ann.markers.filter(function (x) { return x !== item; });
      save(); closePopover(); repaintHost(host); renderDock();
    };
  }
  function closePopover() { if (pop) pop.classList.remove("open"); popCtx = null; }
  document.addEventListener("keydown", function (ev) {
    var tag = (ev.target.tagName || "").toLowerCase();
    if (tag === "input" || tag === "textarea") { if (ev.key === "Escape") closePopover(); return; }
    if (ev.key === "Escape") {
      closePopover();
      document.querySelectorAll(".chart-draw-host").forEach(function (h) {
        if (h._annoTool) toggleTool(h, h._annoTool); /* выключит */
      });
    }
  });
  function repaintHost(host) {
    try { if (window.ChartDrawOverlay) window.ChartDrawOverlay.repaint(host); else paintAnnotations(host); } catch (e) {}
  }

  /* ============ история индикаторов ============ */
  function dataRoot() {
    return (typeof DATA !== "undefined" && DATA) || (window.DATA) || null;
  }
  var INDICATORS = [
    { id: "imoex", name: "IMOEX", dec: 0, get: function (D) { var x = D && D.kpi && D.kpi.imoex; return x && { d: x.date, v: x.value }; } },
    { id: "rvi", name: "RVI · страх", dec: 2, get: function (D) { var x = D && D.kpi && D.kpi.rvi; return x && { d: x.date || x.as_of, v: x.value }; } },
    { id: "aaii", name: "AAII · лонги %", dec: 1, get: function (D) { var s = D && D.futoiSentiment; var x = s && s.aaii; return x && { d: s.as_of, v: x.value }; } },
    { id: "naaim", name: "NAAIM · экспозиция", dec: 1, get: function (D) { var s = D && D.futoiSentiment; var x = s && s.naaim; return x && { d: s.as_of, v: x.value }; } },
    { id: "bpi", name: "BPI · ширина", dec: 1, get: function (D) { var b = D && D.bullishPercent; var m = b && b.market; return m && { d: b.as_of, v: m.bpi }; } },
    { id: "pcr", name: "PCR(10) · MIX", dec: 2, get: function (D) { var p = D && D.sentimentPcr; if (!p) return null; var h = p.history || []; var last = h[h.length - 1]; return last && { d: p.as_of || last.date, v: last.pcr10 != null ? last.pcr10 : last.pcr }; } }
  ];
  function histSeries(id) { return hist.data[id] || (hist.data[id] = []); }
  function appendHistory(id, date, value) {
    if (!id || !date || value == null || isNaN(Number(value))) return false;
    var arr = histSeries(id);
    for (var i = 0; i < arr.length; i++) {
      if (arr[i].d === date) { arr[i].v = Number(value); return true; }
      if (arr[i].d > date) break;
    }
    arr.push({ d: date, v: Number(value) });
    arr.sort(function (a, b) { return a.d < b.d ? -1 : a.d > b.d ? 1 : 0; });
    if (arr.length > 3000) arr.splice(0, arr.length - 3000);
    save();
    return true;
  }
  function autoSnapshot() {
    var D = dataRoot();
    var n = 0;
    if (D) {
      INDICATORS.forEach(function (ind) {
        try { var r = ind.get(D); if (r && appendHistory(ind.id, r.d, r.v)) n++; } catch (e) {}
      });
    }
    try { if (verdictSnapshot()) n++; } catch (e) {}
    if (n) renderDock();
    return n;
  }
  /* ---- вердикты сентимент-хаба: заголовок по дням ---- */
  function verdictSnapshot() {
    var code = "", title = "", text = "", d = "";
    /* 1) что реально показано на экране (если хаб открыт) */
    var el = document.querySelector("#isSentimentVerdict");
    if (el) {
      var h3 = el.querySelector("h3");
      title = h3 ? h3.textContent.trim() : "";
      code = el.getAttribute("data-code") || "";
      var p = el.querySelector("p");
      text = p ? p.textContent.trim() : "";
    }
    /* 2) данные из DATA */
    var D = dataRoot();
    if (!title && D) {
      var v = D.bullishPercent && D.bullishPercent.verdict;
      if (v) { title = v.title || ""; code = code || v.code || ""; text = text || v.text || ""; }
    }
    if (!title) return false;
    if (D) {
      d = (D.bullishPercent && D.bullishPercent.as_of) ||
          (D.kpi && D.kpi.updated_at || "").slice(0, 10) || "";
    }
    if (!d || !/^\d{4}-\d{2}-\d{2}$/.test(d)) d = new Date().toISOString().slice(0, 10);
    return appendVerdict(d, code, title, text);
  }
  function appendVerdict(d, code, title, text) {
    if (!d || !title) return false;
    for (var i = 0; i < hist.verdicts.length; i++) {
      if (hist.verdicts[i].d === d) {
        if (hist.verdicts[i].title === title && hist.verdicts[i].code === code) return false;
        hist.verdicts[i].code = code; hist.verdicts[i].title = title; hist.verdicts[i].text = text || "";
        save();
        return true;
      }
    }
    hist.verdicts.push({ d: d, code: code, title: title, text: text || "" });
    hist.verdicts.sort(function (a, b) { return a.d < b.d ? -1 : a.d > b.d ? 1 : 0; });
    if (hist.verdicts.length > 900) hist.verdicts.splice(0, hist.verdicts.length - 900);
    save();
    return true;
  }
  window.GannHistory = {
    append: appendHistory,
    series: function (id) { return (hist.data[id] || []).slice(); },
    indicators: INDICATORS.map(function (i) { return i.id; }),
    snapshot: autoSnapshot,
    clear: function () { hist.data = {}; save(); renderDock(); }
  };
  window.GannAnnotations = {
    repaintHost: repaintHost,
    repaintCandles: function () {
      var h = document.querySelector('[data-chart-draw="candlesMain"]');
      if (h) paintAnnotations(h);
    },
    openJournal: function () {
      ensureDock();
      dockOpen = true;
      dock.classList.add("open");
      renderDock();
    }
  };

  /* ============ журнал-док (FAB + панель) ============ */
  var dock = null, dockBody = null, dockOpen = false;
  function ensureDock() {
    if (dock) return;
    dock = document.createElement("div");
    dock.className = "ga-dock";
    var fab = document.createElement("button");
    fab.type = "button";
    fab.className = "ga-fab";
    fab.id = "gaFab";
    fab.title = "Журнал меток и заметок";
    fab.innerHTML = "🗂 <span>Журнал</span> <b id='gaFabCount'></b>";
    function toggleDock(force) {
      dockOpen = typeof force === "boolean" ? force : !dockOpen;
      dock.classList.toggle("open", dockOpen);
      if (dockOpen) renderDock();
      try { window.dispatchEvent(new Event("resize")); } catch (e) {}
    }
    fab.addEventListener("click", function () { toggleDock(); });
    var journalSlot = document.getElementById("gaJournalSlot");
    dock.appendChild(fab);
    var panel = document.createElement("div");
    panel.className = "ga-panel";
    panel.innerHTML =
      '<div class="ga-panel-head"><b>ЖУРНАЛ · метки и заметки</b><span id="gaJCount" class="ga-muted"></span><button type="button" id="gaSide" class="ga-hbtn" title="Журнал слева внизу ⇄ колонкой справа">⇄</button><button type="button" id="gaClose" class="ga-hbtn" title="Свернуть">✕</button></div>' +
      '<div class="ga-controls"><input type="text" id="gaSearch" placeholder="поиск по тексту…"><button type="button" id="gaUndo" title="Удалить последнюю метку/заметку">↺</button></div>' +
      '<div class="ga-jlist" id="gaJList"></div>' +
      '<div class="ga-panel-head" style="margin-top:8px"><b>ВЕРДИКТЫ · по дням</b><span class="ga-muted" id="gaVNote"></span></div>' +
      '<div class="ga-vstrip" id="gaVStrip"></div>' +
      '<div class="ga-vlist" id="gaVList"></div>' +
      '<div class="ga-panel-head" style="margin-top:8px"><b>ИСТОРИЯ ИНДИКАТОРОВ</b><span class="ga-muted" id="gaHistNote"></span></div>' +
      '<div class="ga-hist" id="gaHist"></div>' +
      '<div class="ga-exp">' +
      '<button type="button" id="gaSnap" title="Дописать текущие значения и вердикт">＋ срез</button>' +
      '<button type="button" id="gaCsv" title="История в CSV">⤓ CSV</button>' +
      '<button type="button" id="gaJson" title="Разметка + история в JSON">⤓ JSON</button>' +
      '<button type="button" id="gaImport" title="Импорт JSON">⤒ импорт</button>' +
      "</div>";
    dock.appendChild(panel);
    document.body.appendChild(dock);
    if (journalSlot && !journalSlot.querySelector("[data-ga-open]")) {
      journalSlot.innerHTML = '<button type="button" class="ga-open-inline" data-ga-open="1">Журнал меток и заметок</button>';
    }
    ["btnCandlesJournal"].forEach(function (id) {
      var extJournal = document.getElementById(id);
      if (extJournal && !extJournal._gaWired) {
        extJournal._gaWired = true;
        extJournal.addEventListener("click", function () { toggleDock(); });
      }
    });
    document.querySelectorAll("[data-ga-open]").forEach(function (btn) {
      if (btn._gaWired) return;
      btn._gaWired = true;
      btn.addEventListener("click", function () { toggleDock(true); });
    });
    applySide();
    panel.querySelector("#gaSide").addEventListener("click", function () {
      ann.ui.side = ann.ui.side === "right" ? "left" : "right";
      save();
      applySide();
    });
    panel.querySelector("#gaClose").addEventListener("click", function () {
      dockOpen = false; dock.classList.remove("open");
    });
    panel.querySelector("#gaSearch").addEventListener("input", function (ev) {
      renderDock(ev.target.value.trim().toLowerCase());
    });
    panel.querySelector("#gaUndo").addEventListener("click", function () {
      var last = ann.notes.length ? ann.notes[ann.notes.length - 1] : (ann.markers.length ? ann.markers[ann.markers.length - 1] : null);
      if (!last) return;
      if (last.text != null) ann.notes.pop(); else ann.markers.pop();
      save(); renderDock();
      var host = document.querySelector('[data-chart-draw="' + last.host + '"]');
      if (host) repaintHost(host);
    });
    panel.querySelector("#gaSnap").addEventListener("click", function () {
      var n = autoSnapshot();
      this.textContent = n ? "＋ готово (" + n + ")" : "＋ срез";
      var self = this;
      setTimeout(function () { self.textContent = "＋ срез"; }, 2000);
    });
    panel.querySelector("#gaCsv").addEventListener("click", exportCSV);
    panel.querySelector("#gaJson").addEventListener("click", exportJSON);
    panel.querySelector("#gaImport").addEventListener("click", function () {
      var inp = document.createElement("input");
      inp.type = "file"; inp.accept = "application/json";
      inp.addEventListener("change", function (ev) {
        var f = ev.target.files[0];
        if (!f) return;
        var rd = new FileReader();
        rd.onload = function () {
          try {
            var p = JSON.parse(rd.result);
            if (p && p.annotations) {
              (p.annotations.markers || []).forEach(function (m) {
                if (ann.markers.every(function (x) { return x.id !== m.id; })) ann.markers.push(m);
              });
              (p.annotations.notes || []).forEach(function (n2) {
                if (ann.notes.every(function (x) { return x.id !== n2.id; })) ann.notes.push(n2);
              });
              ann.seq = Math.max(ann.seq, (p.annotations.seq || 1));
            }
            if (p && p.history && p.history.data) {
              Object.keys(p.history.data).forEach(function (id) {
                (p.history.data[id] || []).forEach(function (r) { appendHistory(id, r.d, r.v); });
              });
            }
            if (p && p.history && Array.isArray(p.history.verdicts)) {
              p.history.verdicts.forEach(function (v) { appendVerdict(v.d, v.code, v.title, v.text); });
            }
            save(); renderDock(); scanHosts();
            document.querySelectorAll(".chart-draw-host").forEach(repaintHost);
          } catch (e) { alert("Не удалось прочитать файл."); }
        };
        rd.readAsText(f);
      });
      inp.click();
    });
    dockBody = panel;
  }
  function applySide() {
    if (!dock) return;
    dock.classList.toggle("ga-right", ann.ui.side === "right");
    var b = dock.querySelector("#gaSide");
    if (b) b.title = ann.ui.side === "right"
      ? "Сейчас: колонка справа — вернуть плавающий слева внизу"
      : "Сейчас: плавающий слева внизу — сделать колонкой справа";
  }
  function entries() {
    var out = [];
    ann.notes.forEach(function (n) { out.push({ it: n, kind: "note" }); });
    ann.markers.forEach(function (m) { out.push({ it: m, kind: "marker" }); });
    out.sort(function (a, b) {
      var da = a.it.date || "", db = b.it.date || "";
      if (da !== db) return da < db ? 1 : -1;
      return (a.it.ts || 0) < (b.it.ts || 0) ? 1 : -1;
    });
    return out;
  }
  var searchQ = "";
  function renderDock(q) {
    ensureDock();
    if (typeof q === "string") searchQ = q;
    var all = entries();
    document.getElementById("gaFabCount").textContent = all.length || "";
    if (!dockOpen) return;
    document.getElementById("gaJCount").textContent = "записей: " + all.length;
    var list = document.getElementById("gaJList");
    var shown = all;
    if (searchQ) shown = shown.filter(function (x) {
      var t = x.kind === "note" ? x.it.text : x.it.icon + " " + x.it.label;
      return t.toLowerCase().indexOf(searchQ) >= 0;
    });
    list.innerHTML = "";
    if (!shown.length) {
      list.innerHTML = '<div class="ga-empty">Журнал пуст. Откройте вкладку с графиком, нажмите «📍 Метка» или «📝 Заметка» в тулбаре графика и кликните по нему.</div>';
    }
    shown.forEach(function (x) {
      var row = document.createElement("div");
      row.className = "ga-row";
      var icon = x.kind === "note" ? "📝" : (x.it.icon || "📍");
      var iconBg = x.kind === "marker" ? (MCOLORS()[x.it.color] || "#888") : cssVar("--chip", "#F3E7B8");
      var iconFg = x.kind === "marker" ? cssVar("--card", "#FCF8E3") : cssVar("--ink", "#1C1915");
      row.innerHTML =
        '<span class="ga-row-ico" style="background:' + iconBg + ";color:" + iconFg + '">' + icon + "</span>" +
        '<span class="ga-row-meta"><b>' + esc(x.it.date || "—") + "</b>" + esc(hostTitle(x.it.host)) + (x.it.value != null && !isNaN(Number(x.it.value)) ? " · " + Number(x.it.value).toFixed(x.kind === "note" ? 1 : 1) : "") + "</span>" +
        '<span class="ga-row-text">' + esc(x.kind === "note" ? x.it.text : x.it.label) + "</span>" +
        '<span class="ga-row-act"><button type="button" title="Показать на графике" class="ga-mini">⌖</button><button type="button" title="Удалить" class="ga-mini ga-del">✕</button></span>';
      row.querySelector(".ga-mini").addEventListener("click", function (ev) { ev.stopPropagation(); showEntry(x.it); });
      row.querySelector(".ga-del").addEventListener("click", function (ev) {
        ev.stopPropagation();
        if (x.kind === "note") ann.notes = ann.notes.filter(function (y) { return y !== x.it; });
        else ann.markers = ann.markers.filter(function (y) { return y !== x.it; });
        save(); renderDock();
        var host = document.querySelector('[data-chart-draw="' + x.it.host + '"]');
        if (host) repaintHost(host);
      });
      row.addEventListener("click", function () { showEntry(x.it); });
      row.addEventListener("dblclick", function () { openEditPopover(x.it); });
      list.appendChild(row);
    });
    renderHistSection();
    renderVerdicts();
  }
  /* ---- секция вердиктов ---- */
  function verdictColor(code) {
    if (code === "bullish") return cssVar("--up", "#1B6B3A");
    if (code === "bearish") return cssVar("--down", "#A62626");
    if (code === "caution") return cssVar("--warn", "#8A5A12");
    return cssVar("--muted", "#5C4F38");
  }
  function renderVerdicts() {
    var strip = document.getElementById("gaVStrip");
    var list = document.getElementById("gaVList");
    if (!strip || !list) return;
    var vs = hist.verdicts || [];
    var note = document.getElementById("gaVNote");
    if (note) note.textContent = vs.length ? "дней: " + vs.length + (vs.length > 1 ? " · с " + vs[0].d : "") : "";
    strip.innerHTML = "";
    list.innerHTML = "";
    if (!vs.length) {
      list.innerHTML = '<div class="ga-empty">Вердикты пока не записаны. Нажмите «＋ срез» (или откройте вкладку 12 «Индексы и акции» — заголовок вердикта запишется сам).</div>';
      return;
    }
    /* лента дней: хронология слева направо, цвет = код вердикта */
    vs.slice(-90).forEach(function (v) {
      var cell = document.createElement("i");
      cell.style.background = verdictColor(v.code);
      cell.title = v.d + " · " + v.title;
      strip.appendChild(cell);
    });
    /* список: свежие сверху */
    vs.slice().reverse().slice(0, 40).forEach(function (v) {
      var row = document.createElement("div");
      row.className = "ga-vrow";
      row.title = v.text || v.title;
      row.innerHTML =
        '<span class="ga-vchip" style="background:' + verdictColor(v.code) + '"></span>' +
        '<span class="ga-vd">' + esc(v.d) + "</span>" +
        '<span class="ga-vt">' + esc(v.title) + "</span>";
      list.appendChild(row);
    });
  }
  function showEntry(item) {
    var host = document.querySelector('[data-chart-draw="' + item.host + '"]');
    if (!host) { alert("Панель «" + hostTitle(item.host) + "» сейчас не открыта. Откройте её — запись останется в журнале."); return; }
    try {
      host.scrollIntoView({ block: "center", behavior: "smooth" });
    } catch (e) { host.scrollIntoView(); }
    host._annoPulse = { x: item.x, y: item.y, until: Date.now() + 1600 };
    repaintHost(host);
    var t0 = Date.now();
    var iv = setInterval(function () {
      if (Date.now() - t0 > 1700 || !document.contains(host)) { clearInterval(iv); return; }
      repaintHost(host);
    }, 130);
  }
  function renderHistSection() {
    var box = document.getElementById("gaHist");
    if (!box) return;
    box.innerHTML = "";
    var total = 0;
    INDICATORS.forEach(function (ind) {
      var arr = histSeries(ind.id);
      total += arr.length;
      var row = document.createElement("div");
      row.className = "ga-hist-row";
      var cur = arr.length ? arr[arr.length - 1].v : null;
      var first = arr.length ? arr[0].v : null;
      var delta = cur != null && first != null ? cur - first : null;
      row.innerHTML =
        '<span class="ga-hist-k">' + esc(ind.name) + "</span>" +
        '<span class="ga-hist-v">' + (cur != null ? cur.toFixed(ind.dec) : "—") + "</span>" +
        '<canvas width="96" height="24" class="ga-spark"></canvas>' +
        '<span class="ga-hist-n">' + arr.length + " дн" + (delta != null ? " · Δ" + (delta >= 0 ? "+" : "") + delta.toFixed(ind.dec) : "") + "</span>";
      box.appendChild(row);
      var cv = row.querySelector(".ga-spark");
      drawSpark(cv, arr, ind.dec);
    });
    document.getElementById("gaHistNote").textContent = total ? "точек: " + total + " · с " + minHistDate() : "";
  }
  function minHistDate() {
    var m = "";
    Object.keys(hist.data).forEach(function (id) {
      var a = hist.data[id];
      if (a.length && (!m || a[0].d < m)) m = a[0].d;
    });
    return m || "";
  }
  function drawSpark(cv, arr, dec) {
    var ctx = cv.getContext("2d");
    if (!ctx) return;
    var W = cv.width, H = cv.height;
    ctx.clearRect(0, 0, W, H);
    if (!arr.length) {
      ctx.fillStyle = "#999"; ctx.font = "9px monospace"; ctx.textAlign = "center";
      ctx.fillText("нет данных", W / 2, H / 2 + 3);
      return;
    }
    var vs = arr.map(function (r) { return r.v; });
    var lo = Math.min.apply(null, vs), hi = Math.max.apply(null, vs);
    if (hi === lo) { hi = lo + 1; }
    var up = cssVar("--up", "#1B6B3A"), down = cssVar("--down", "#A62626");
    var lastChange = vs.length > 1 ? vs[vs.length - 1] - vs[vs.length - 2] : 0;
    ctx.strokeStyle = lastChange >= 0 ? up : down;
    ctx.lineWidth = 1.2;
    ctx.beginPath();
    arr.forEach(function (r, i) {
      var x = (i / Math.max(1, arr.length - 1)) * (W - 2) + 1;
      var y = H - 2 - ((r.v - lo) / (hi - lo)) * (H - 4);
      if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
    });
    ctx.stroke();
    var lx = (arr.length - 1) / Math.max(1, arr.length - 1) * (W - 2) + 1;
    var ly = H - 2 - ((vs[vs.length - 1] - lo) / (hi - lo)) * (H - 4);
    ctx.fillStyle = ctx.strokeStyle;
    ctx.beginPath(); ctx.arc(lx, ly, 2, 0, 7); ctx.fill();
  }

  /* ============ экспорт ============ */
  function download(name, text, mime) {
    var a = document.createElement("a");
    a.download = name;
    a.href = URL.createObjectURL(new Blob([text], { type: mime || "text/plain" }));
    a.click();
    setTimeout(function () { URL.revokeObjectURL(a.href); }, 2000);
  }
  function stamp() {
    var d = new Date();
    function p2(n) { return (n < 10 ? "0" : "") + n; }
    return d.getFullYear() + p2(d.getMonth() + 1) + p2(d.getDate());
  }
  function exportCSV() {
    var rows = ["indicator,date,value"];
    INDICATORS.forEach(function (ind) {
      (hist.data[ind.id] || []).forEach(function (r) {
        rows.push(ind.id + "," + r.d + "," + r.v);
      });
    });
    (hist.verdicts || []).forEach(function (v) {
      var t = String(v.title || "").replace(/"/g, '""');
      rows.push("verdict," + v.d + "," + (v.code || "") + ',"' + t + '"');
    });
    download("gann-history-" + stamp() + ".csv", rows.join("\n"), "text/csv");
  }
  function exportJSON() {
    download("gann-annotations-" + stamp() + ".json", JSON.stringify({ v: 1, exported: new Date().toISOString(), annotations: ann, history: hist }, null, 1), "application/json");
  }

  /* ============ стили ============ */
  function injectStyles() {
    var css =
      ".ga-pop{position:fixed;z-index:9990;width:280px;padding:10px 12px;display:none;" +
      "border:1px solid var(--rule,#B89856);background:var(--card,#FCF8E3);box-shadow:0 6px 18px rgba(0,0,0,.35);" +
      "font:12px 'JetBrains Mono',Consolas,monospace;color:var(--ink,#1C1915)}" +
      ".ga-pop.open{display:block}" +
      ".ga-pop .ga-cap{font-size:10px;text-transform:uppercase;letter-spacing:.05em;color:var(--muted,#5C4F38);margin-bottom:6px}" +
      ".ga-pop label{display:block;font-size:10px;text-transform:uppercase;color:var(--muted,#5C4F38);margin:6px 0 2px}" +
      ".ga-pop input[type=text],.ga-pop textarea{width:100%;font:12px 'JetBrains Mono',Consolas,monospace;color:var(--ink,#1C1915);" +
      "border:1px solid var(--rule,#B89856);background:var(--paper,#F7F1D5);padding:5px 7px;box-sizing:border-box}" +
      ".ga-pop textarea{resize:vertical;min-height:64px}" +
      ".ga-icons{display:flex;gap:4px;flex-wrap:wrap}" +
      ".ga-icons button{font:14px monospace;width:30px;height:26px;cursor:pointer;border:1px solid var(--rule,#B89856);background:var(--card,#FCF8E3);color:var(--ink,#1C1915)}" +
      ".ga-icons button.sel{background:var(--ink,#1C1915);color:var(--paper,#F7F1D5)}" +
      ".ga-colors{display:flex;gap:5px}" +
      ".ga-colors button{width:26px;height:20px;cursor:pointer;border:1px solid var(--rule,#B89856)}" +
      ".ga-colors button.sel{outline:2px solid var(--ink,#1C1915);outline-offset:1px}" +
      ".ga-colors button[data-c=down]{background:var(--down,#A62626)}" +
      ".ga-colors button[data-c=up]{background:var(--up,#1B6B3A)}" +
      ".ga-colors button[data-c=warn]{background:var(--warn,#8A5A12)}" +
      ".ga-colors button[data-c=blue]{background:var(--blue,#1D3E6E)}" +
      ".ga-btns{display:flex;justify-content:space-between;margin-top:10px}" +
      ".ga-btn{font:11px 'JetBrains Mono',Consolas,monospace;padding:5px 10px;cursor:pointer;" +
      "border:1px solid var(--rule,#B89856);background:var(--card,#FCF8E3);color:var(--ink,#1C1915)}" +
      ".ga-btn:hover{background:var(--chip,#F3E7B8)}" +
      ".ga-btn.ga-save{background:var(--ink,#1C1915);color:var(--paper,#F7F1D5);border-color:var(--ink,#1C1915)}" +
      ".ga-btn.ga-del{border-color:var(--down,#A62626);color:var(--down,#A62626)}" +
      ".ga-fab{position:fixed;left:14px;bottom:14px;z-index:9980;cursor:pointer;" +
      "font:11px 'JetBrains Mono',Consolas,monospace;padding:7px 12px;display:flex;gap:6px;align-items:center;" +
      "border:1px solid var(--rule,#B89856);background:var(--ink,#1C1915);color:var(--paper,#F7F1D5);" +
      "box-shadow:0 3px 10px rgba(0,0,0,.3)}" +
      ".ga-fab:hover{background:var(--muted,#5C4F38)}" +
      ".ga-fab b{background:var(--chip,#F3E7B8);color:var(--ink,#1C1915);padding:0 6px;border-radius:8px;font-size:10px}" +
      ".ga-panel{position:fixed;left:14px;bottom:52px;z-index:9985;display:none;width:min(430px,calc(100vw - 28px));" +
      "max-height:70vh;overflow:auto;padding:10px 12px;box-sizing:border-box;" +
      "border:1px solid var(--rule,#B89856);background:var(--card,#FCF8E3);color:var(--ink,#1C1915);" +
      "box-shadow:0 10px 28px rgba(0,0,0,.35);font:12px 'JetBrains Mono',Consolas,monospace}" +
      ".ga-dock.open .ga-panel{display:block}" +
      /* колоночный режим справа */
      ".ga-dock.ga-right .ga-fab{left:auto;right:14px}" +
      ".ga-dock.ga-right .ga-panel{left:auto;right:14px;top:14px;bottom:14px;max-height:none;" +
      "display:flex;flex-direction:column;width:min(410px,calc(100vw - 28px))}" +
      ".ga-dock.ga-right .ga-jlist{flex:1;min-height:80px;max-height:none}" +
      ".ga-dock.ga-right .ga-vlist{max-height:170px}" +
      ".ga-dock.ga-right .ga-hist{max-height:250px;overflow:auto}" +
      /* вердикты */
      ".ga-vstrip{display:flex;gap:2px;flex-wrap:wrap;margin:6px 0 4px}" +
      ".ga-vstrip i{width:9px;height:14px;display:block;border:1px solid rgba(0,0,0,.18);cursor:default}" +
      ".ga-vlist{max-height:140px;overflow:auto}" +
      ".ga-vrow{display:flex;gap:6px;align-items:center;padding:4px 2px;border-bottom:1px dashed var(--rule,#B89856);cursor:default}" +
      ".ga-vrow:hover{background:var(--chip,#F3E7B8)}" +
      ".ga-vchip{flex:0 0 auto;width:9px;height:9px;border-radius:2px}" +
      ".ga-vd{flex:0 0 auto;width:84px;color:var(--muted,#5C4F38);font-size:10px}" +
      ".ga-vt{flex:1;font-size:11px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}" +
      ".ga-hbtn{margin-left:0!important;cursor:pointer;border:1px solid var(--rule,#B89856);background:var(--card,#FCF8E3);color:var(--ink,#1C1915);font:11px monospace;padding:2px 6px}" +
      ".ga-hbtn:hover{background:var(--chip,#F3E7B8)}" +
      ".ga-panel-head{display:flex;gap:8px;align-items:baseline;border-bottom:1px solid var(--rule,#B89856);padding-bottom:4px}" +
      ".ga-panel-head b{font-size:12px;letter-spacing:.05em}" +
      ".ga-muted{color:var(--muted,#5C4F38);font-size:10px;flex:1}" +
      ".ga-panel-head button{margin-left:auto;cursor:pointer;border:1px solid var(--rule,#B89856);background:var(--card,#FCF8E3);color:var(--ink,#1C1915);font:11px monospace}" +
      ".ga-controls{display:flex;gap:6px;margin:8px 0}" +
      ".ga-controls input{flex:1;font:11px 'JetBrains Mono',Consolas,monospace;padding:5px 8px;" +
      "border:1px solid var(--rule,#B89856);background:var(--paper,#F7F1D5);color:var(--ink,#1C1915)}" +
      ".ga-controls button{font:11px monospace;cursor:pointer;border:1px solid var(--rule,#B89856);background:var(--card,#FCF8E3);color:var(--ink,#1C1915)}" +
      ".ga-jlist{max-height:220px;overflow:auto}" +
      ".ga-row{display:flex;gap:8px;align-items:center;padding:6px 4px;border-bottom:1px dashed var(--rule,#B89856);cursor:pointer}" +
      ".ga-row:hover{background:var(--chip,#F3E7B8)}" +
      ".ga-row-ico{flex:0 0 auto;width:22px;height:22px;display:flex;align-items:center;justify-content:center;font-size:12px;border:1px solid var(--rule,#B89856)}" +
      ".ga-row-meta{flex:0 0 auto;width:150px;color:var(--muted,#5C4F38);font-size:10px;text-transform:uppercase;letter-spacing:.03em}" +
      ".ga-row-meta b{display:block;color:var(--ink,#1C1915);font-size:11px;text-transform:none}" +
      ".ga-row-text{flex:1;font-size:11px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}" +
      ".ga-row-act{display:flex;gap:3px}" +
      ".ga-mini{font:10px monospace;cursor:pointer;border:1px solid var(--rule,#B89856);background:var(--card,#FCF8E3);color:var(--ink,#1C1915);padding:2px 5px}" +
      ".ga-mini.ga-del{color:var(--down,#A62626)}" +
      ".ga-empty{padding:14px 4px;color:var(--muted,#5C4F38);font-size:11px}" +
      ".ga-hist{margin:6px 0}" +
      ".ga-hist-row{display:flex;gap:8px;align-items:center;padding:4px 0;border-bottom:1px dashed var(--rule,#B89856)}" +
      ".ga-hist-k{flex:1;font-size:11px}" +
      ".ga-hist-v{font-weight:700;font-size:12px}" +
      ".ga-hist-n{color:var(--muted,#5C4F38);font-size:10px;white-space:nowrap}" +
      ".ga-spark{flex:0 0 auto}" +
      ".ga-exp{display:flex;gap:6px;margin-top:10px;flex-wrap:wrap}" +
      ".ga-exp button{font:11px 'JetBrains Mono',Consolas,monospace;padding:5px 9px;cursor:pointer;" +
      "border:1px solid var(--rule,#B89856);background:var(--card,#FCF8E3);color:var(--ink,#1C1915)}" +
      ".ga-exp button:hover{background:var(--chip,#F3E7B8)}" +
      ".chart-draw-toolbar [data-anno-tool].active{background:rgba(242,201,76,.55);color:#1a1a1a;border-color:var(--ink,#1C1915)}" +
      ".chart-draw-toolbar [data-anno-tool]:hover{background:var(--chip,#F3E7B8);color:var(--ink,#1C1915)}" +
      ".chart-draw-host.mode-anno #price{cursor:crosshair}" +
      ".ga-dock.ga-inline{position:relative;margin:10px 0 0;z-index:4}" +
      ".ga-dock.ga-inline .ga-fab{display:none}" +
      ".ga-dock.ga-inline .ga-panel{position:relative;left:auto;right:auto;top:auto;bottom:auto;max-height:none;" +
      "width:100%;display:none;box-shadow:none;border:1px solid var(--rule,#B89856);flex-direction:column;gap:6px;padding:8px 10px 10px}" +
      ".ga-dock.ga-inline.open .ga-panel{display:flex}" +
      ".ga-dock.ga-inline .ga-controls{width:100%}" +
      ".ga-dock.ga-inline .ga-controls input{min-width:0}" +
      ".ga-dock.ga-inline .ga-jlist{max-height:min(42vh,320px);width:100%}" +
      ".ga-dock.ga-inline .ga-hist{max-height:200px;overflow:auto;width:100%}" +
      ".ga-dock.ga-inline .ga-exp{width:100%}";
    var st = document.createElement("style");
    st.id = "ga-styles";
    st.textContent = css;
    document.head.appendChild(st);
  }

  function entriesForHost(hostKey) {
    var out = [];
    ann.markers.forEach(function (m) {
      if (m.host === hostKey) out.push({ kind: "marker", item: m, ts: m.ts || 0 });
    });
    ann.notes.forEach(function (n) {
      if (n.host === hostKey) out.push({ kind: "note", item: n, ts: n.ts || 0 });
    });
    out.sort(function (a, b) { return a.ts - b.ts; });
    return out;
  }
  function peekLastForHost(hostKey) {
    var ents = entriesForHost(hostKey);
    return ents.length ? ents[ents.length - 1] : null;
  }
  function popLastForHost(hostKey) {
    var ents = entriesForHost(hostKey);
    if (!ents.length) return false;
    var last = ents[ents.length - 1];
    if (last.kind === "marker") ann.markers = ann.markers.filter(function (x) { return x !== last.item; });
    else ann.notes = ann.notes.filter(function (x) { return x !== last.item; });
    save();
    renderDock();
    var host = document.querySelector('[data-chart-draw="' + hostKey + '"]');
    if (host) repaintHost(host);
    return true;
  }
  function clearForHost(hostKey) {
    ann.markers = ann.markers.filter(function (m) { return m.host !== hostKey; });
    ann.notes = ann.notes.filter(function (n) { return n.host !== hostKey; });
    save();
    renderDock();
    var host = document.querySelector('[data-chart-draw="' + hostKey + '"]');
    if (host) repaintHost(host);
  }
  window.GannAnnotations = {
    peekLastForHost: peekLastForHost,
    popLastForHost: popLastForHost,
    clearForHost: clearForHost,
  };

  /* ============ запуск ============ */
  injectStyles();
  ensureDock();
  renderDock();
  setTimeout(autoSnapshot, 2500);
  setInterval(function () { if (dockOpen) renderDock(); }, 5000);
})();
