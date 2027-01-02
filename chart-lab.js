/* Конструктор графиков: отдельная вкладка, наложения, подвалы, формулы, шаблоны и «Мои графики». */
(function (global) {
  "use strict";

  var LS_STYLES = "chartLab.styles.v1";
  var LS_CHARTS = "chartLab.charts.v1";

  var state = {
    labTicker: "IMOEX",
    instrument: "",
    instrumentKind: "ticker",
    overlays: [],
    panelIds: [],
    panelRows: [],
    overlaySeries: [],
    panelId: 0,
    _ratioBars: null,
    rangeWired: false,
  };

  function $(id) {
    return document.getElementById(id);
  }

  function readJson(key, fallback) {
    try {
      var raw = global.localStorage.getItem(key);
      if (!raw) return fallback;
      return JSON.parse(raw);
    } catch (e) {
      return fallback;
    }
  }

  function writeJson(key, val) {
    try {
      global.localStorage.setItem(key, JSON.stringify(val));
    } catch (e) {}
  }

  function ws() {
    return $("chartLabWorkspace");
  }

  function tabActive() {
    var tab = $("tab-chartlab");
    return tab && tab.classList.contains("active");
  }

  function priceChart() {
    return global.chartLabPriceChart || null;
  }

  function priceSeries() {
    return global.chartLabPriceSeries || null;
  }

  function currentTicker() {
    return state.labTicker || global.currentTicker || "IMOEX";
  }

  function labBars() {
    if (state.instrumentKind === "ratio" && state._ratioBars && state._ratioBars.length) {
      return state._ratioBars;
    }
    var tk = currentTicker();
    if (typeof global.chartBars === "function") return global.chartBars(tk) || [];
    var data = global.DATA && global.DATA.candles;
    return (data && data.bars && data.bars[tk]) || [];
  }

  function mainBars() {
    return labBars();
  }

  function setLabLabel(text) {
    var lbl = $("chartLabTickerLabel");
    if (lbl) lbl.textContent = text || currentTicker();
  }

  function candleStyle() {
    if (typeof global.candleOptions === "function") return global.candleOptions(false);
    return {
      upColor: "#1B6B3A",
      downColor: "#A62626",
      borderUpColor: "#1B6B3A",
      borderDownColor: "#A62626",
      wickUpColor: "#1B6B3A",
      wickDownColor: "#A62626",
    };
  }

  function bindLabMainRangeSync() {
    var main = priceChart();
    if (!main || state.rangeWired) return;
    state.rangeWired = true;
    main.timeScale().subscribeVisibleLogicalRangeChange(function (range) {
      if (!range || !tabActive()) return;
      (state.panelRows || []).forEach(function (p) {
        try {
          if (p.chart) p.chart.timeScale().setVisibleLogicalRange(range);
        } catch (e) {}
      });
    });
  }

  function ensureChart() {
    if (priceChart()) return true;
    var el = $("chartLabPrice");
    if (!el || !global.LightweightCharts) return false;
    var h = 480;
    var base = typeof global.chartBase === "function" ? global.chartBase(h) : { height: h };
    var ch = global.LightweightCharts.createChart(el, Object.assign(base, { height: h }));
    var ser = ch.addCandlestickSeries(candleStyle());
    global.chartLabPriceChart = ch;
    global.chartLabPriceSeries = ser;
    if (typeof chartLabPriceChart !== "undefined") {
      try {
        chartLabPriceChart = ch;
        chartLabPriceSeries = ser;
      } catch (e) {}
    }
    bindLabMainRangeSync();
    var bars = mainBars();
    if (bars.length) ser.setData(bars);
    try {
      ch.timeScale().applyOptions({ rightOffset: 10 });
      ch.timeScale().fitContent();
    } catch (e) {}
    try {
      ser.applyOptions({ lastValueVisible: false, priceLineVisible: false });
    } catch (e) {}
    wireLabDrawHost();
    return true;
  }

  function wireLabDrawHost() {
    var labWs = ws();
    if (!labWs || labWs._lwcAnnoWired) return;
    labWs._lwcAnnoWired = true;
    var hostEl = $("chartLabPrice");
    labWs._lwcPickAt = function (ev) {
      if (typeof global.pointFromEvent !== "function" || typeof global.drawSurface !== "function") return null;
      var pt = pointFromEvent(ev, drawSurface("chartlab"));
      if (!pt || !hostEl) return null;
      var w = Math.max(hostEl.clientWidth, 1);
      var h = Math.max(hostEl.clientHeight, 1);
      return { x: pt.x / w, y: pt.y / h, date: String(pt.time), value: pt.price };
    };
  }

  function resizeLabChart() {
    var ch = priceChart();
    var el = $("chartLabPrice");
    if (!ch || !el) return;
    try {
      ch.applyOptions({ width: el.clientWidth, height: Math.max(el.clientHeight, 320) });
    } catch (e) {}
    (state.panelRows || []).forEach(function (p) {
      var pane = p.el && p.el.querySelector(".chart-pane");
      if (!pane || !p.chart) return;
      try {
        p.chart.applyOptions({ width: pane.clientWidth });
      } catch (e) {}
    });
    if (typeof global.syncDrawOverlaySize === "function" && typeof global.drawSurface === "function") {
      try {
        syncDrawOverlaySize(drawSurface("chartlab"));
      } catch (e) {}
    }
  }

  function lineColor(i) {
    var pal = ["#1D3E6E", "#A62626", "#1B6B3A", "#8A5A12", "#5C4F38", "#6B2D8A"];
    return pal[i % pal.length];
  }

  function parseFormula(text) {
    var s = String(text || "").trim();
    if (!s) return null;
    if (s.indexOf("/") < 0) return null;
    var parts = s.split("/").map(function (p) {
      return p.trim().toUpperCase();
    });
    if (parts.length !== 2 || !parts[0] || !parts[1]) return null;
    return { num: parts[0], den: parts[1], label: parts[0] + " / " + parts[1] };
  }

  function operandId(raw) {
    var u = String(raw || "").trim().toUpperCase();
    if (!u) return null;
    var cat = global.SeriesResolver && SeriesResolver.catalog();
    if (cat && (cat.series || []).some(function (r) { return r.id === u; })) return u;
    if (cat && (cat.series || []).some(function (r) { return r.id === "ticker." + u; })) return "ticker." + u;
    return "ticker." + u;
  }

  function resolveOperand(id, ctx) {
    if (!global.SeriesResolver) return null;
    if (String(id).indexOf("ticker.") === 0) {
      var tk = id.slice(7);
      return SeriesResolver.resolve("candle.close", { ticker: tk, bars: ctx.bars, calendar: ctx.calendar });
    }
    return SeriesResolver.resolve(id, ctx);
  }

  function buildRatioBars(formula, bars) {
    var calendar = global.TimeAlign ? TimeAlign.calendarFromBars(bars) : bars.map(function (b) { return b.time; });
    var ctx = { bars: bars, calendar: calendar, ticker: currentTicker() };
    var numId = operandId(formula.num);
    var denId = operandId(formula.den);
    var a = resolveOperand(numId, ctx);
    var b = resolveOperand(denId, ctx);
    if (!a || !a.ok || !b || !b.ok) return { ok: false, error: "не удалось загрузить ряды" };
    var alignedA = global.TimeAlign ? TimeAlign.alignSeries(calendar, { times: a.times, values: a.values, cadence: a.cadence || "D" }) : a.values;
    var alignedB = global.TimeAlign ? TimeAlign.alignSeries(calendar, { times: b.times, values: b.values, cadence: b.cadence || "D" }) : b.values;
    var out = [];
    for (var i = 0; i < bars.length; i++) {
      var x = alignedA[i];
      var y = alignedB[i];
      if (x == null || y == null || !y) continue;
      var v = x / y;
      if (!Number.isFinite(v)) continue;
      out.push({ time: bars[i].time, open: v, high: v, low: v, close: v });
    }
    return { ok: true, bars: out, label: formula.label };
  }

  function computeFromBars(spec, bars) {
    var closes = bars.map(function (b) { return b.close; });
    var kind = spec.compute || "";
    if (kind === "rsi14" && typeof global.rsiWilder === "function") {
      return { values: rsiWilder(closes, 14), label: spec.label || "RSI(14)" };
    }
    if (kind === "rsx14" && typeof global.jurikRsx === "function") {
      return { values: jurikRsx(closes, 14), label: spec.label || "Jurik RSX(14)" };
    }
    if (kind === "mfi14") return { values: mfi14(bars), label: spec.label || "MFI(14)" };
    if (kind === "vixfix") return { values: vixFix(closes, bars), label: spec.label || "VIXFIX" };
    if (kind === "kst") return { values: kstLine(closes), label: spec.label || "KST" };
    return null;
  }

  function mfi14(bars) {
    var n = bars.length;
    var out = new Array(n).fill(null);
    var period = 14;
    if (n <= period) return out;
    var tp = bars.map(function (b) { return (b.high + b.low + b.close) / 3; });
    var rmf = bars.map(function (b, i) {
      var vol = b.volume != null ? b.volume : 0;
      return tp[i] * vol;
    });
    for (var i = period; i < n; i++) {
      var pos = 0;
      var neg = 0;
      for (var j = i - period + 1; j <= i; j++) {
        if (tp[j] > tp[j - 1]) pos += rmf[j];
        else if (tp[j] < tp[j - 1]) neg += rmf[j];
      }
      if (neg === 0) out[i] = 100;
      else {
        var ratio = pos / neg;
        out[i] = 100 - 100 / (1 + ratio);
      }
    }
    return out;
  }

  function vixFix(closes, bars) {
    var n = closes.length;
    var out = new Array(n).fill(null);
    var win = 22;
    for (var i = win; i < n; i++) {
      var mx = -Infinity;
      for (var j = i - win; j < i; j++) mx = Math.max(mx, closes[j]);
      if (!mx) continue;
      out[i] = ((mx - bars[i].low) / mx) * 100;
    }
    return out;
  }

  function sma(arr, win) {
    var out = new Array(arr.length).fill(null);
    for (var i = win - 1; i < arr.length; i++) {
      var sum = 0;
      var ok = true;
      for (var j = i - win + 1; j <= i; j++) {
        if (arr[j] == null) { ok = false; break; }
        sum += arr[j];
      }
      if (ok) out[i] = sum / win;
    }
    return out;
  }

  function roc(close, n) {
    var out = new Array(close.length).fill(null);
    for (var i = n; i < close.length; i++) {
      if (close[i] != null && close[i - n]) out[i] = (close[i] / close[i - n] - 1) * 100;
    }
    return out;
  }

  function kstLine(close) {
    var rocN = [10, 15, 20, 30];
    var smaN = [10, 10, 10, 15];
    var kst = new Array(close.length).fill(0);
    var ready = new Array(close.length).fill(true);
    rocN.forEach(function (rn, idx) {
      var part = sma(roc(close, rn), smaN[idx]);
      for (var i = 0; i < close.length; i++) {
        if (part[i] == null) ready[i] = false;
        else kst[i] += part[i] * (idx + 1);
      }
    });
    for (var k = 0; k < kst.length; k++) if (!ready[k]) kst[k] = null;
    return kst;
  }

  function seriesToLineData(bars, values) {
    var pts = [];
    for (var i = 0; i < bars.length; i++) {
      if (values[i] == null || Number.isNaN(values[i])) continue;
      pts.push({ time: bars[i].time, value: values[i] });
    }
    return pts;
  }

  function clearOverlays() {
    var ch = priceChart();
    (state.overlaySeries || []).forEach(function (row) {
      try {
        if (ch && row.series) ch.removeSeries(row.series);
      } catch (e) {}
    });
    state.overlaySeries = [];
  }

  function destroyPanels() {
    (state.panelRows || []).forEach(function (p) {
      try {
        if (p.chart) p.chart.remove();
      } catch (e) {}
      if (p.el && p.el.parentNode) p.el.parentNode.removeChild(p.el);
    });
    state.panelRows = [];
  }

  function addOverlay(entry) {
    var ch = priceChart();
    var bars = entry.ratioBars || mainBars();
    if (!ch || !bars.length) return;
    var ser = ch.addLineSeries({
      color: entry.color || lineColor(state.overlaySeries.length),
      lineWidth: 2,
      priceScaleId: "left",
      title: entry.label || entry.id,
      lastValueVisible: false,
      priceLineVisible: false,
    });
    try {
      ch.priceScale("left").applyOptions({
        scaleMargins: { top: 0.08, bottom: 0.08 },
        borderVisible: true,
        visible: true,
      });
    } catch (e) {}
    ser.setData(seriesToLineData(bars, entry.values));
    state.overlaySeries.push({ series: ser, id: entry.id, label: entry.label || entry.id, place: "overlay" });
    renderLayersPanel();
  }

  function createSubPanel(entry) {
    var host = $("chartLabPanels");
    if (!host || !global.LightweightCharts) return;
    state.panelId += 1;
    var id = "clp_" + state.panelId;
    var wrap = document.createElement("div");
    wrap.className = "chart-lab-sub";
    wrap.dataset.panelId = id;
    wrap.innerHTML =
      '<div class="chart-lab-sub-head">' +
      '<span class="title"></span>' +
      '<button type="button" data-act="up" title="Выше">↑</button>' +
      '<button type="button" data-act="down" title="Ниже">↓</button>' +
      '<button type="button" data-act="collapse" title="Свернуть">▾</button>' +
      '<button type="button" data-act="remove" title="Удалить">✕</button>' +
      "</div>" +
      '<div class="chart-lab-sub-body"><div class="chart-pane" id="' +
      id +
      '_chart"></div></div>';
    host.appendChild(wrap);
    wrap.querySelector(".title").textContent = entry.label || entry.id;
    var pane = $(id + "_chart");
    var h = typeof global.basementPaneHeight === "number" ? global.basementPaneHeight : 140;
    var chart = LightweightCharts.createChart(pane, Object.assign(
      typeof global.chartBase === "function" ? chartBase(h) : { height: h },
      { height: h }
    ));
    var ser = chart.addLineSeries({
      color: entry.color || lineColor(state.panelRows.length),
      lineWidth: 2,
      title: "",
      lastValueVisible: false,
      priceLineVisible: false,
    });
    var bars = entry.ratioBars || mainBars();
    ser.setData(seriesToLineData(bars, entry.values));
    var titleEl = wrap.querySelector(".title");
    var lastV = null;
    for (var vi = entry.values.length - 1; vi >= 0; vi--) {
      if (entry.values[vi] != null && !Number.isNaN(entry.values[vi])) {
        lastV = entry.values[vi];
        break;
      }
    }
    if (titleEl) {
      var baseTitle = entry.label || entry.id || "";
      titleEl.textContent =
        lastV != null
          ? baseTitle + " · сейчас: " + Number(lastV).toLocaleString("ru-RU", { maximumFractionDigits: 2 })
          : baseTitle;
    }
    var main = priceChart();
    if (main) {
      try {
        var range = main.timeScale().getVisibleLogicalRange();
        if (range) chart.timeScale().setVisibleLogicalRange(range);
      } catch (e) {}
    }
    if (typeof global.lockPaneToPriceAxis === "function") lockPaneToPriceAxis(chart);
    var panel = { id: id, el: wrap, chart: chart, series: ser, entry: entry, label: entry.label || entry.id };
    state.panelRows.push(panel);
    renderLayersPanel();
    wrap.querySelectorAll("button[data-act]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var act = btn.getAttribute("data-act");
        if (act === "remove") {
          var lid = panel.entry && panel.entry.id;
          if (lid) removePanelById(lid);
          else removePanel(panel);
        } else if (act === "collapse") {
          wrap.classList.toggle("collapsed");
        } else if (act === "up" || act === "down") {
          movePanel(panel, act);
        }
      });
    });
  }

  function removePanel(panel) {
    var layerId = panel && panel.entry && panel.entry.id;
    if (layerId) {
      removePanelById(layerId);
      return;
    }
    try {
      if (panel.chart) panel.chart.remove();
    } catch (e) {}
    if (panel.el && panel.el.parentNode) panel.el.parentNode.removeChild(panel.el);
    state.panelRows = state.panelRows.filter(function (p) { return p !== panel; });
    renderLayersPanel();
  }

  function movePanel(panel, dir) {
    var host = $("chartLabPanels");
    if (!host || !panel.el) return;
    var sibs = Array.prototype.slice.call(host.children);
    var idx = sibs.indexOf(panel.el);
    if (idx < 0) return;
    var next = dir === "up" ? idx - 1 : idx + 1;
    if (next < 0 || next >= sibs.length) return;
    if (dir === "up") host.insertBefore(panel.el, sibs[next]);
    else host.insertBefore(sibs[next], panel.el);
  }

  function resolveCatalogEntry(id) {
    var bars = state.instrumentKind === "ratio" && state._ratioBars ? state._ratioBars : mainBars();
    var calendar = global.TimeAlign ? TimeAlign.calendarFromBars(bars) : bars.map(function (b) { return b.time; });
    var ctx = { bars: bars, calendar: calendar, ticker: currentTicker() };
    var cat = global.SeriesResolver && SeriesResolver.catalog();
    var spec = (cat.series || []).find(function (s) { return s.id === id; });
    if (!spec) return null;
    var res = SeriesResolver.resolve(id, ctx);
    if (res.ok && res.compute) {
      var comp = computeFromBars(spec, bars);
      if (!comp) return null;
      return { ok: true, values: comp.values, label: comp.label, ratioBars: bars };
    }
    if (!res.ok) return null;
    var vals = global.TimeAlign
      ? TimeAlign.alignSeries(calendar, { times: res.times, values: res.values, cadence: res.cadence })
      : res.values;
    return { ok: true, values: vals, label: res.label, ratioBars: bars };
  }

  function pushBarsToChart(bars) {
    ensureChart();
    var ser = priceSeries();
    var ch = priceChart();
    if (!ser || !ch || !bars.length) return;
    ser.setData(bars);
    try {
      ch.timeScale().fitContent();
    } catch (e) {}
    if (typeof global.refreshLabStructureOverlay === "function") {
      try { refreshLabStructureOverlay(); } catch (e) {}
    }
  }

  function applyInstrument() {
    var input = $("chartLabInstrument");
    var text = input ? input.value.trim() : "";
    var formula = parseFormula(text);
    if (formula) {
      var anchorBars = typeof global.chartBars === "function"
        ? global.chartBars(currentTicker()) || mainBars()
        : mainBars();
      var pack = buildRatioBars(formula, anchorBars.length ? anchorBars : mainBars());
      if (!pack.ok) {
        alert(pack.error || "ошибка формулы");
        return;
      }
      state.instrumentKind = "ratio";
      state.instrument = formula.label;
      state._ratioBars = pack.bars;
      setLabLabel(formula.label);
      pushBarsToChart(pack.bars);
    } else {
      state.instrumentKind = "ticker";
      state.labTicker = (text.toUpperCase() || currentTicker());
      state.instrument = state.labTicker;
      state._ratioBars = null;
      setLabLabel(state.labTicker);
      pushBarsToChart(mainBars());
    }
    refreshAll();
  }

  function refreshAll() {
    if (!ensureChart()) return;
    clearOverlays();
    destroyPanels();
    (state.overlays || []).forEach(function (id) {
      var row = resolveCatalogEntry(id);
      if (row) addOverlay(Object.assign({ id: id }, row));
    });
    (state.panelIds || []).forEach(function (id) {
      var row = resolveCatalogEntry(id);
      if (row) createSubPanel(Object.assign({ id: id }, row));
    });
    resizeLabChart();
    renderLayersPanel();
  }

  function removeOverlayById(id) {
    state.overlays = (state.overlays || []).filter(function (x) { return x !== id; });
    refreshAll();
  }

  function removePanelById(id) {
    state.panelIds = (state.panelIds || []).filter(function (x) { return x !== id; });
    refreshAll();
  }

  function renderLayersPanel() {
    var host = $("chartLabLayers");
    if (!host) return;
    var rows = [];
    (state.overlaySeries || []).forEach(function (row) {
      rows.push(
        '<div class="chart-lab-layer chart-lab-layer--overlay"><span class="chart-lab-layer-kind">Overlay</span>' +
          '<span class="chart-lab-layer-label">' +
          (row.label || row.id) +
          '</span><button type="button" data-layer-remove="overlay" data-layer-id="' +
          row.id +
          '">✕ Убрать</button></div>'
      );
    });
    (state.panelRows || []).forEach(function (row) {
      rows.push(
        '<div class="chart-lab-layer chart-lab-layer--panel"><span class="chart-lab-layer-kind">Sub-panel</span>' +
          '<span class="chart-lab-layer-label">' +
          (row.label || row.id) +
          '</span><button type="button" data-layer-remove="panel" data-layer-id="' +
          row.id +
          '">✕ Убрать</button></div>'
      );
    });
  if (!rows.length) {
      host.innerHTML =
        '<p class="hint chart-lab-layers-empty">Активные слои графика появятся после добавления Overlay или Sub-panel.</p>';
      return;
    }
    host.innerHTML = "<h4 class=\"chart-lab-layers-h\">Активные слои графика</h4>" + rows.join("");
  }

  function fillChartLabTickerCombo() {
    var combo = $("chartLabTickerCombo");
    var list = $("chartLabTickerDatalist");
    if (!combo || !list || typeof global.tierPickerLabel !== "function") return;
    list.innerHTML = "";
    var tickers = [];
    if (global.DATA && global.DATA.candles && global.DATA.candles.groups) {
      Object.keys(global.DATA.candles.groups).forEach(function (gk) {
        var g = global.DATA.candles.groups[gk];
        (g.tickers || []).forEach(function (t) {
          if (tickers.indexOf(t) < 0) tickers.push(t);
        });
      });
    }
    tickers.forEach(function (t) {
      var opt = document.createElement("option");
      opt.value = global.tierPickerLabel(t);
      list.appendChild(opt);
    });
    if (!combo.value) combo.value = global.tierPickerLabel(state.labTicker || global.currentTicker || "IMOEX");
  }

  function catalogFilter(tag) {
    var all = (global.SeriesResolver && SeriesResolver.catalog().series) || [];
    if (!tag || tag === "all") return all;
    if (tag === "sentiment") return all.filter(function (s) { return (s.tags || []).indexOf("sentiment") >= 0 || (s.tags || []).indexOf("breadth") >= 0; });
    if (tag === "macro") return all.filter(function (s) { return (s.tags || []).indexOf("macro") >= 0; });
    if (tag === "commodity") return all.filter(function (s) { return (s.tags || []).indexOf("fx") >= 0 || (s.tags || []).indexOf("commodity") >= 0; });
    if (tag === "technical") return all.filter(function (s) { return (s.tags || []).indexOf("technical") >= 0 || s.compute; });
    return all;
  }

  function renderCatalog() {
    var list = $("chartLabCatalog");
    if (!list) return;
    var q = ($("chartLabSearch") && $("chartLabSearch").value || "").trim().toLowerCase();
    var tag = list.dataset.filter || "all";
    list.innerHTML = "";
    catalogFilter(tag).forEach(function (spec) {
      var lab = (spec.label || spec.id).toLowerCase();
      if (q && lab.indexOf(q) < 0 && spec.id.toLowerCase().indexOf(q) < 0) return;
      var btn = document.createElement("button");
      btn.type = "button";
      btn.textContent = spec.label || spec.id;
      btn.addEventListener("click", function () {
        list.dataset.picked = spec.id;
        addPickedSeries();
      });
      list.appendChild(btn);
    });
  }

  function pickedPlacement() {
    var place = document.querySelector('input[name="chartLabPlace"]:checked');
    return place ? place.value : "overlay";
  }

  function addPickedSeries() {
    var list = $("chartLabCatalog");
    var id = list && list.dataset.picked;
    if (!id) {
      alert("Выберите ряд в каталоге");
      return;
    }
    if (pickedPlacement() === "overlay") {
      if (state.overlays.indexOf(id) < 0) state.overlays.push(id);
    } else {
      if (state.panelIds.indexOf(id) < 0) state.panelIds.push(id);
    }
    refreshAll();
  }

  function snapshotConfig() {
    return {
      instrument: state.instrument,
      instrumentKind: state.instrumentKind,
      overlays: state.overlays.slice(),
      panels: state.panelIds.slice(),
    };
  }

  function applyConfig(cfg) {
    if (!cfg) return;
    state.overlays = (cfg.overlays || []).slice();
    state.panelIds = (cfg.panels || []).slice();
    var input = $("chartLabInstrument");
    if (input && cfg.instrument) input.value = cfg.instrument;
    if (cfg.instrument) applyInstrument();
    else refreshAll();
  }

  function wireUi() {
    var btnAdd = $("btnChartLabAdd") || $("btnChartLabAddInd");
    if (btnAdd) btnAdd.addEventListener("click", addPickedSeries);
    var btnApplyInst = $("btnChartLabApplyInstrument");
    if (btnApplyInst) btnApplyInst.addEventListener("click", applyInstrument);
    var inst = $("chartLabInstrument");
    if (inst) {
      inst.addEventListener("keydown", function (ev) {
        if (ev.key === "Enter") applyInstrument();
      });
    }
    document.querySelectorAll("[data-chart-lab-filter]").forEach(function (b) {
      b.addEventListener("click", function () {
        document.querySelectorAll("[data-chart-lab-filter]").forEach(function (x) { x.classList.remove("active"); });
        b.classList.add("active");
        var list = $("chartLabCatalog");
        if (list) list.dataset.filter = b.getAttribute("data-chart-lab-filter") || "all";
        renderCatalog();
      });
    });
    var search = $("chartLabSearch");
    if (search) search.addEventListener("input", renderCatalog);

    $("btnChartLabSaveStyle") &&
      $("btnChartLabSaveStyle").addEventListener("click", function () {
        var name = prompt("Имя шаблона индикаторов:", "Акция + BPI + KST");
        if (!name) return;
        var styles = readJson(LS_STYLES, []);
        styles.push({ name: name, config: snapshotConfig() });
        writeJson(LS_STYLES, styles);
      });

    $("btnChartLabTemplates") &&
      $("btnChartLabTemplates").addEventListener("click", function () {
        var styles = readJson(LS_STYLES, []);
        if (!styles.length) {
          alert("Нет сохранённых шаблонов");
          return;
        }
        var names = styles.map(function (s, i) { return i + 1 + ". " + s.name; }).join("\n");
        var pick = prompt("Номер шаблона:\n" + names, "1");
        var n = parseInt(pick, 10) - 1;
        if (n >= 0 && styles[n]) applyConfig(styles[n].config);
      });

    $("btnChartLabSaveChart") &&
      $("btnChartLabSaveChart").addEventListener("click", function () {
        var name = prompt("Имя графика:", "Сбер vs финансы");
        if (!name) return;
        var charts = readJson(LS_CHARTS, []);
        charts.push({ name: name, config: snapshotConfig() });
        writeJson(LS_CHARTS, charts);
      });

    $("btnChartLabChartsList") &&
      $("btnChartLabChartsList").addEventListener("click", function () {
        var charts = readJson(LS_CHARTS, []);
        if (!charts.length) {
          alert("Список «Мои графики» пуст");
          return;
        }
        var names = charts.map(function (s, i) { return i + 1 + ". " + s.name; }).join("\n");
        var pick = prompt("Номер графика:\n" + names, "1");
        var n = parseInt(pick, 10) - 1;
        if (n >= 0 && charts[n]) applyConfig(charts[n].config);
      });

    $("btnChartLabExport") &&
      $("btnChartLabExport").addEventListener("click", function () {
        var blob = new Blob(
          [JSON.stringify({ styles: readJson(LS_STYLES, []), charts: readJson(LS_CHARTS, []) }, null, 2)],
          { type: "application/json" }
        );
        var a = document.createElement("a");
        a.href = URL.createObjectURL(blob);
        a.download = "chart-lab-export.json";
        a.click();
      });

    var labCombo = $("chartLabTickerCombo");
    if (labCombo) {
      labCombo.addEventListener("change", function () {
        if (typeof global.tickerFromComboValue !== "function") return;
        var pick = global.tickerFromComboValue(labCombo.value);
        if (!pick) return;
        state.labTicker = pick;
        state.instrumentKind = "ticker";
        state._ratioBars = null;
        var inst = $("chartLabInstrument");
        if (inst) inst.value = pick;
        setLabLabel(pick);
        pushBarsToChart(mainBars());
        refreshAll();
      });
    }

    var layersHost = $("chartLabLayers");
    if (layersHost && !layersHost.dataset.layerWired) {
      layersHost.dataset.layerWired = "1";
      layersHost.addEventListener("click", function (ev) {
        var btn = ev.target.closest("button[data-layer-remove]");
        if (!btn) return;
        var kind = btn.getAttribute("data-layer-remove");
        var id = btn.getAttribute("data-layer-id");
        if (kind === "overlay" && id) removeOverlayById(id);
        else if (kind === "panel" && id) removePanelById(id);
      });
    }

    $("btnChartLabImport") &&
      $("btnChartLabImport").addEventListener("click", function () {
        var inp = document.createElement("input");
        inp.type = "file";
        inp.accept = "application/json";
        inp.addEventListener("change", function () {
          var file = inp.files && inp.files[0];
          if (!file) return;
          var reader = new FileReader();
          reader.onload = function () {
            try {
              var data = JSON.parse(String(reader.result || "{}"));
              if (data.styles) writeJson(LS_STYLES, data.styles);
              if (data.charts) writeJson(LS_CHARTS, data.charts);
              alert("Импорт завершён");
            } catch (e) {
              alert("Не удалось прочитать JSON");
            }
          };
          reader.readAsText(file);
        });
        inp.click();
      });
  }

  function attach() {
    wireUi();
    fillChartLabTickerCombo();
    var inst = $("chartLabInstrument");
    if (inst && !inst.value) {
      inst.value = global.currentTicker || "IMOEX";
      state.labTicker = inst.value;
    }
    renderCatalog();
    renderLayersPanel();
  }

  function onTabShow() {
    ensureChart();
    var inst = $("chartLabInstrument");
    if (inst && !inst.value.trim()) {
      inst.value = state.labTicker || global.currentTicker || "IMOEX";
    }
    if (!state.instrument) applyInstrument();
    else refreshAll();
    renderCatalog();
    resizeLabChart();
    if (typeof global.setDrawActive === "function") setDrawActive("chartlab");
    if (typeof global.applyInteractionMode === "function") applyInteractionMode("cursor");
  }

  function refresh() {
    if (!tabActive()) return;
    refreshAll();
  }

  global.ChartLab = {
    attach: attach,
    onTabShow: onTabShow,
    isOpen: tabActive,
    refresh: refresh,
    labTicker: function () {
      return state.instrumentKind === "ratio" ? state.instrument : state.labTicker;
    },
    labBars: labBars,
    paneCharts: function () {
      var main = priceChart();
      var subs = state.panelRows.map(function (p) { return p.chart; });
      return (main ? [main] : []).concat(subs).filter(Boolean);
    },
    paneSeriesOf: function (chart) {
      var row = state.panelRows.find(function (p) { return p.chart === chart; });
      if (row) return row.series;
      if (chart === priceChart()) return priceSeries();
      return null;
    },
  };
})(typeof window !== "undefined" ? window : globalThis);