/* Пивот-точки StockCharts: Standard, Fibonacci и DeMark.
   Для D1 источник — предыдущий календарный месяц, для W1 — предыдущий календарный год.
   Переключатель периода может заменить это правило на день, неделю, месяц или квартал. */
(function (global) {
  "use strict";

  var state = {
    open: false,
    method: "fib",
    ticker: "IMOEX",
    tf: "D1",
    period: "month",
    show: true,
    fibExtra: false,
    demarkExt: false,
    drawTool: "cursor",
    pending: null
  };

  var cache = {};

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

  function barsOf(ticker) {
    var data = pageData() || {};
    return ((((data.candles || {}).bars || {})[ticker]) || []).map(function (row) {
      var close = num(row.close);
      if (close == null || !row.time) return null;
      var open = num(row.open);
      var high = num(row.high);
      var low = num(row.low);
      if (open == null) open = close;
      if (high == null) high = Math.max(open, close);
      if (low == null) low = Math.min(open, close);
      return { time: String(row.time), open: open, high: Math.max(high, open, close), low: Math.min(low, open, close), close: close };
    }).filter(Boolean);
  }

  function stocks() {
    var data = pageData() || {};
    var group = (((data.candles || {}).groups || {}).equities || {}).tickers || [];
    return ["IMOEX"].concat(group);
  }

  function defaultPeriod(tf) {
    // StockCharts: дневной график берёт прошлый месяц, недельный — прошлый год.
    if (tf === "W1") return "year";
    if (tf === "M60") return "week";
    if (tf === "M15" || tf === "M5" || tf === "M1") return "day";
    return "month";
  }

  function weekKey(stamp) {
    var dt = new Date(stamp + "T00:00:00Z");
    var day = dt.getUTCDay() || 7;
    dt.setUTCDate(dt.getUTCDate() - day + 1);
    return dt.toISOString().slice(0, 10);
  }

  function periodKey(stamp, period) {
    if (period === "day") return stamp;
    if (period === "week") return weekKey(stamp);
    if (period === "month") return stamp.slice(0, 7);
    if (period === "quarter") return stamp.slice(0, 4) + "-Q" + (Math.floor((Number(stamp.slice(5, 7)) - 1) / 3) + 1);
    return stamp.slice(0, 4);
  }

  function aggregate(rows) {
    if (!rows.length) return null;
    var high = -Infinity;
    var low = Infinity;
    rows.forEach(function (b) {
      if (b.high > high) high = b.high;
      if (b.low < low) low = b.low;
    });
    return {
      time: rows[rows.length - 1].time,
      start: rows[0].time,
      open: rows[0].open,
      high: high,
      low: low,
      close: rows[rows.length - 1].close
    };
  }

  function previousPeriod(bars, period) {
    if (!bars.length) return { ok: false, error: "нет свечей" };
    var current = periodKey(bars[bars.length - 1].time, period);
    var groups = [];
    var map = {};
    bars.forEach(function (b) {
      var key = periodKey(b.time, period);
      if (!map[key]) {
        map[key] = [];
        groups.push(key);
      }
      map[key].push(b);
    });
    var idx = groups.indexOf(current);
    if (idx < 1) return { ok: false, error: "нет предыдущего периода " + period, current: current };
    var key = groups[idx - 1];
    var src = aggregate(map[key]);
    var warn = "";
    // Если ряд начинается внутри предыдущего периода, High/Low могут быть неполными.
    if (bars[0].time > src.start && periodKey(bars[0].time, period) === key) {
      warn = "предыдущий период " + key + " покрыт не полностью";
    }
    return { ok: true, key: key, current: current, bar: src, warn: warn };
  }

  function standard(bar) {
    var range = bar.high - bar.low;
    var p = (bar.high + bar.low + bar.close) / 3;
    return {
      p: p,
      r1: 2 * p - bar.low,
      s1: 2 * p - bar.high,
      r2: p + range,
      s2: p - range,
      r3: bar.high + 2 * (p - bar.low),
      s3: bar.low - 2 * (bar.high - p)
    };
  }

  function fibonacci(bar, extra) {
    var range = bar.high - bar.low;
    var p = (bar.high + bar.low + bar.close) / 3;
    var out = {
      p: p,
      r1: p + 0.382 * range,
      r2: p + 0.618 * range,
      r3: p + range,
      s1: p - 0.382 * range,
      s2: p - 0.618 * range,
      s3: p - range
    };
    if (extra) {
      out.r786 = p + 0.786 * range;
      out.s786 = p - 0.786 * range;
      out.r1272 = p + 1.272 * range;
      out.s1272 = p - 1.272 * range;
      out.r1618 = p + 1.618 * range;
      out.s1618 = p - 1.618 * range;
    }
    return out;
  }

  function demark(bar, extend) {
    var x;
    var dir = "Close = Open";
    if (bar.close < bar.open) {
      x = bar.high + 2 * bar.low + bar.close;
      dir = "Close < Open";
    } else if (bar.close > bar.open) {
      x = 2 * bar.high + bar.low + bar.close;
      dir = "Close > Open";
    } else {
      x = bar.high + bar.low + 2 * bar.close;
    }
    var p = x / 4;
    var out = { x: x, p: p, r1: x / 2 - bar.low, s1: x / 2 - bar.high, dir: dir };
    if (extend) {
      // R2/S2 у DeMark не входят в стандарт StockCharts, это только расширение диапазона.
      out.r2 = p + (bar.high - bar.low);
      out.s2 = p - (bar.high - bar.low);
    }
    return out;
  }

  function weeklyBars(bars) {
    var out = [];
    var map = {};
    bars.forEach(function (b) {
      var key = weekKey(b.time);
      if (!map[key]) {
        map[key] = { time: b.time, open: b.open, high: b.high, low: b.low, close: b.close };
        out.push(map[key]);
      } else {
        map[key].high = Math.max(map[key].high, b.high);
        map[key].low = Math.min(map[key].low, b.low);
        map[key].close = b.close;
        map[key].time = b.time;
      }
    });
    return out;
  }

  function compute(ticker, opts) {
    opts = opts || {};
    var tf = opts.tf || "D1";
    var period = opts.period || defaultPeriod(tf);
    var method = opts.method || "standard";
    var bars = barsOf(ticker);
    var key = [ticker, bars.length ? bars[bars.length - 1].time : "", tf, period, method, opts.extra ? 1 : 0, opts.extend ? 1 : 0].join("|");
    if (cache[key]) return cache[key];
    if (bars.length < 5) {
      cache[key] = { ok: false, error: "мало свечей", ticker: ticker };
      return cache[key];
    }
    var prev = previousPeriod(bars, period);
    if (!prev.ok) {
      cache[key] = { ok: false, error: prev.error, ticker: ticker, period: period };
      return cache[key];
    }
    var levels = method === "fib" ? fibonacci(prev.bar, opts.extra) : method === "demark" ? demark(prev.bar, opts.extend) : standard(prev.bar);
    var chart = tf === "W1" ? weeklyBars(bars) : bars;
    var view = chart.slice(-160);
    var from = 0;
    for (var i = 0; i < view.length; i++) {
      if (periodKey(view[i].time, period) === prev.current) {
        from = i;
        break;
      }
    }
    cache[key] = {
      ok: true,
      ticker: ticker,
      tf: tf,
      period: period,
      method: method,
      source: prev.bar,
      sourceKey: prev.key,
      currentKey: prev.current,
      warn: prev.warn,
      levels: levels,
      bars: view,
      from: from,
      last: view[view.length - 1]
    };
    return cache[key];
  }

  function namedLevels(pack, showR3) {
    var lv = pack.levels;
    var rows = [];
    function add(name, value, color) {
      if (value == null) return;
      rows.push({ name: name, y: value, color: color });
    }
    add("R3", lv.r3, "#a62626");
    add("R2", lv.r2, "#a62626");
    add("R1", lv.r1, "#c45c26");
    add("P", lv.p, "#1D3E6E");
    add("S1", lv.s1, "#2f8f55");
    add("S2", lv.s2, "#1d6b3a");
    add("S3", lv.s3, "#1d6b3a");
    if (lv.r1618 != null) {
      add("R1.618", lv.r1618, "#a62626");
      add("R1.272", lv.r1272, "#a62626");
      add("R0.786", lv.r786, "#c45c26");
      add("S0.786", lv.s786, "#2f8f55");
      add("S1.272", lv.s1272, "#1d6b3a");
      add("S1.618", lv.s1618, "#1d6b3a");
    }
    if (!showR3) rows = rows.filter(function (r) { return r.name !== "R3" && r.name !== "S3"; });
    return rows;
  }

  function zoneOf(price, levels) {
    var pts = namedLevels({ levels: levels }, true).slice().sort(function (a, b) { return b.y - a.y; });
    if (!pts.length || price == null) return "нет зоны";
    if (price > pts[0].y) return "выше " + pts[0].name;
    if (price < pts[pts.length - 1].y) return "ниже " + pts[pts.length - 1].name;
    for (var i = 0; i < pts.length - 1; i++) {
      if (price <= pts[i].y && price >= pts[i + 1].y) return "между " + pts[i + 1].name + " и " + pts[i].name;
    }
    return "на уровне";
  }

  function nearest(price, rows, side) {
    var best = null;
    rows.forEach(function (r) {
      if (side === "res" && r.y < price) return;
      if (side === "sup" && r.y > price) return;
      if (!best || Math.abs(r.y - price) < Math.abs(best.y - price)) best = r;
    });
    return best;
  }

  function chartSvg(pack, rows) {
    var bars = pack.bars;
    var w = 760;
    var h = rows.length > 8 ? 280 : 220;
    var padL = 38;
    var padR = 68;
    var padT = 10;
    var padB = 16;
    var n = bars.length;
    var ymin = Infinity;
    var ymax = -Infinity;
    function consider(v) {
      if (v != null && Number.isFinite(v)) {
        ymin = Math.min(ymin, v);
        ymax = Math.max(ymax, v);
      }
    }
    bars.forEach(function (b) { consider(b.high); consider(b.low); });
    rows.forEach(function (r) { consider(r.y); });
    if (!Number.isFinite(ymin) || n < 2) return '<p class="pv-warn">Мало точек для графика.</p>';
    var span = ymax - ymin || 1;
    ymin -= span * 0.06;
    ymax += span * 0.06;
    function X(i) { return padL + (i / (n - 1)) * (w - padL - padR); }
    function Y(v) { return padT + (1 - (v - ymin) / (ymax - ymin)) * (h - padT - padB); }
    var body = "";
    for (var g = 0; g < 4; g++) {
      var gy = padT + g * ((h - padT - padB) / 3);
      body += '<line x1="' + padL + '" x2="' + (w - padR) + '" y1="' + gy.toFixed(1) + '" y2="' + gy.toFixed(1) + '" stroke="#e6dcc4" />';
    }
    var slot = (w - padL - padR) / Math.max(1, n - 1);
    var bodyW = Math.max(1.6, Math.min(7, slot * 0.62));
    bars.forEach(function (c, i) {
      var x = X(i);
      var color = c.close >= c.open ? "#1d6b3a" : "#a62626";
      body += '<line x1="' + x.toFixed(1) + '" x2="' + x.toFixed(1) + '" y1="' + Y(c.high).toFixed(1) + '" y2="' + Y(c.low).toFixed(1) + '" stroke="' + color + '" stroke-width="1" />';
      var top = Y(Math.max(c.open, c.close));
      var bot = Y(Math.min(c.open, c.close));
      body += '<rect x="' + (x - bodyW / 2).toFixed(1) + '" y="' + top.toFixed(1) + '" width="' + bodyW.toFixed(1) + '" height="' + Math.max(1, bot - top).toFixed(1) + '" fill="' + color + '" />';
    });
    var labelYs = [];
    rows.forEach(function (r) {
      var y = Y(r.y);
      var x1 = X(Math.max(0, pack.from));
      body += '<line x1="' + x1.toFixed(1) + '" x2="' + (w - padR) + '" y1="' + y.toFixed(1) + '" y2="' + y.toFixed(1) + '" stroke="' + r.color + '" stroke-width="1" stroke-dasharray="2 3" stroke-opacity="0.7" />';
      var ly = y;
      labelYs.forEach(function (prev) { if (Math.abs(ly - prev) < 11) ly = prev + 11; });
      labelYs.push(ly);
      body += '<text x="' + (w - padR + 3) + '" y="' + (ly + 3).toFixed(1) + '" font-size="9" fill="' + r.color + '">' + esc(r.name + " " + fmt(r.y)) + "</text>";
    });
    body += '<text x="4" y="' + (padT + 8) + '" font-size="10" fill="#666">' + fmt(ymax, 1) + "</text>";
    body += '<text x="4" y="' + (h - 6) + '" font-size="10" fill="#666">' + fmt(ymin, 1) + "</text>";
    return '<svg viewBox="0 0 ' + w + " " + h + '" role="img">' + body + "</svg>";
  }

  function drawKey() {
    return "pivot-draw:" + state.method + ":" + state.ticker + ":" + state.tf;
  }

  function loadDraws() {
    try { return JSON.parse(global.localStorage.getItem(drawKey()) || "[]"); } catch (e) { return []; }
  }

  function saveDraws(items) {
    try { global.localStorage.setItem(drawKey(), JSON.stringify(items)); } catch (e) {}
  }

  function paintDraws(canvas, n) {
    if (!canvas) return;
    var rect = canvas.getBoundingClientRect();
    canvas.width = Math.max(1, Math.round(rect.width));
    canvas.height = Math.max(1, Math.round(rect.height));
    var ctx = canvas.getContext("2d");
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    if (n < 2) return;
    loadDraws().forEach(function (item) {
      ctx.strokeStyle = "rgba(29,62,110,0.85)";
      ctx.fillStyle = "rgba(184,152,86,0.18)";
      ctx.lineWidth = 1;
      if (item.type === "level" && item.a) {
        var y = item.a.yn * canvas.height;
        ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(canvas.width, y); ctx.stroke();
      } else if (item.type === "trend" && item.a && item.b) {
        ctx.beginPath();
        ctx.moveTo((item.a.i / (n - 1)) * canvas.width, item.a.yn * canvas.height);
        ctx.lineTo((item.b.i / (n - 1)) * canvas.width, item.b.yn * canvas.height);
        ctx.stroke();
      } else if (item.type === "zone" && item.a && item.b) {
        var y1 = item.a.yn * canvas.height;
        var y2 = item.b.yn * canvas.height;
        ctx.fillRect(0, Math.min(y1, y2), canvas.width, Math.abs(y2 - y1));
      } else if (item.type === "mark" && item.a) {
        ctx.beginPath();
        ctx.arc((item.a.i / (n - 1)) * canvas.width, item.a.yn * canvas.height, 3, 0, Math.PI * 2);
        ctx.stroke();
      }
    });
  }

  function bindDraw(wrap, n) {
    var canvas = wrap.querySelector("canvas");
    paintDraws(canvas, n);
    canvas.onclick = function (ev) {
      if (state.drawTool === "cursor") return;
      var rect = canvas.getBoundingClientRect();
      var i = Math.round(((ev.clientX - rect.left) / rect.width) * (n - 1));
      var yn = (ev.clientY - rect.top) / rect.height;
      var pt = { i: Math.max(0, Math.min(n - 1, i)), yn: Math.max(0, Math.min(1, yn)) };
      var items = loadDraws();
      if (state.drawTool === "level" || state.drawTool === "mark") {
        items.push({ type: state.drawTool, a: pt });
        saveDraws(items);
      } else if (!state.pending) {
        state.pending = pt;
      } else {
        items.push({ type: state.drawTool, a: state.pending, b: pt });
        state.pending = null;
        saveDraws(items);
      }
      paintDraws(canvas, n);
    };
  }

  function summary(pack, rows) {
    var price = pack.last.close;
    var res = nearest(price, rows, "res");
    var sup = nearest(price, rows, "sup");
    var text = "Цена " + fmt(price) + ". Зона: " + zoneOf(price, pack.levels) + ".";
    text += " Ближайшее сопротивление: " + (res ? res.name + " " + fmt(res.y) : "нет") + ".";
    text += " Ближайшая поддержка: " + (sup ? sup.name + " " + fmt(sup.y) : "нет") + ".";
    text += " Источник " + pack.sourceKey + ": O " + fmt(pack.source.open) + " H " + fmt(pack.source.high) + " L " + fmt(pack.source.low) + " C " + fmt(pack.source.close) + ".";
    if (pack.method === "demark") {
      text += " Свеча периода: " + pack.levels.dir + ". X " + fmt(pack.levels.x) + ". P " + fmt(pack.levels.p) + ", R1 " + fmt(pack.levels.r1) + ", S1 " + fmt(pack.levels.s1) + ".";
    } else {
      text += " P " + fmt(pack.levels.p) + ".";
    }
    return text;
  }

  function render() {
    var host = document.getElementById("pivotHost");
    if (!host) return;
    var title = state.method === "demark" ? "DeMark Pivot Points" : "Fibonacci Pivot Points";
    var pack = compute(state.ticker, { tf: state.tf, period: state.period, method: state.method, extra: state.fibExtra, extend: state.demarkExt });
    var rows = pack.ok && state.show ? namedLevels(pack, true) : [];
    if (state.method === "demark" && !state.demarkExt) rows = rows.filter(function (r) { return r.name === "P" || r.name === "R1" || r.name === "S1"; });
    var opts = stocks().map(function (t) {
      return '<option value="' + esc(t) + '"' + (t === state.ticker ? " selected" : "") + ">" + esc(t) + "</option>";
    }).join("");
    var body = "";
    if (!pack.ok) body = '<p class="pv-warn">' + esc(pack.error || "нет данных") + " · " + esc(state.ticker) + "</p>";
    else {
      body = (pack.warn ? '<p class="pv-warn">' + esc(pack.warn) + "</p>" : "") +
        '<p class="pv-note">' + esc(summary(pack, rows.length ? rows : namedLevels(pack, true))) + "</p>" +
        '<div class="pv-chart" data-pv-n="' + pack.bars.length + '">' + chartSvg(pack, rows) + "<canvas></canvas></div>" +
        '<p class="pv-legend">Свечи и уровни текущего периода, продлённые вправо. Период пивотов: ' + esc(state.period) + ".</p>";
    }
    host.innerHTML =
      '<div class="pv-head"><h3>' + title + '</h3><button type="button" id="pvBack">Назад к панели стратегий</button></div>' +
      '<div class="pv-controls">' +
      '<label>Тикер <select id="pvTicker">' + opts + "</select></label>" +
      '<label>Таймфрейм <select id="pvTf"><option value="D1"' + (state.tf === "D1" ? " selected" : "") + '>D1 · День</option><option value="W1"' + (state.tf === "W1" ? " selected" : "") + ">W1 · Неделя</option></select></label>" +
      '<label>Период пивотов <select id="pvPeriod">' +
      [["day", "День"], ["week", "Неделя"], ["month", "Месяц"], ["quarter", "Квартал"], ["year", "Год"]].map(function (pair) {
        return '<option value="' + pair[0] + '"' + (state.period === pair[0] ? " selected" : "") + ">" + pair[1] + "</option>";
      }).join("") + "</select></label>" +
      '<label><input id="pvShow" type="checkbox"' + (state.show ? " checked" : "") + "> Показать уровни</label>" +
      (state.method === "fib" ? '<label><input id="pvFibExtra" type="checkbox"' + (state.fibExtra ? " checked" : "") + "> Уровни 0.786 / 1.272 / 1.618</label>" : "") +
      (state.method === "demark" ? '<label><input id="pvDemarkExt" type="checkbox"' + (state.demarkExt ? " checked" : "") + "> R2/S2 расширение</label>" : "") +
      "</div>" +
      '<div class="pv-draw">' +
      '<button type="button" data-pv-draw="cursor">Курсор</button>' +
      '<button type="button" data-pv-draw="level">Уровень</button>' +
      '<button type="button" data-pv-draw="trend">Тренд</button>' +
      '<button type="button" data-pv-draw="zone">Зона</button>' +
      '<button type="button" data-pv-draw="mark">Метка</button>' +
      '<button type="button" id="pvErase">СТЕРЕТЬ</button>' +
      "</div>" + body;
    bind(host, pack.ok ? pack.bars.length : 0);
  }

  function bind(host, n) {
    var back = host.querySelector("#pvBack");
    if (back) back.onclick = function () {
      if (typeof global.pivotBack === "function") global.pivotBack();
      else close();
    };
    ["pvTicker", "pvTf", "pvPeriod"].forEach(function (id) {
      var el = host.querySelector("#" + id);
      if (!el) return;
      el.onchange = function () {
        state.ticker = host.querySelector("#pvTicker").value;
        var nextTf = host.querySelector("#pvTf").value;
        if (id === "pvTf" && nextTf !== state.tf) state.period = defaultPeriod(nextTf);
        state.tf = nextTf;
        if (id === "pvPeriod") state.period = host.querySelector("#pvPeriod").value;
        render();
      };
    });
    var show = host.querySelector("#pvShow");
    if (show) show.onchange = function () { state.show = show.checked; render(); };
    var extra = host.querySelector("#pvFibExtra");
    if (extra) extra.onchange = function () { state.fibExtra = extra.checked; render(); };
    var ext = host.querySelector("#pvDemarkExt");
    if (ext) ext.onchange = function () { state.demarkExt = ext.checked; render(); };
    host.querySelectorAll("[data-pv-draw]").forEach(function (btn) {
      btn.classList.toggle("active", btn.getAttribute("data-pv-draw") === state.drawTool);
      btn.onclick = function () {
        state.drawTool = btn.getAttribute("data-pv-draw") || "cursor";
        state.pending = null;
        render();
      };
    });
    var erase = host.querySelector("#pvErase");
    if (erase) erase.onclick = function () { saveDraws([]); state.pending = null; render(); };
    var wrap = host.querySelector(".pv-chart");
    if (wrap) bindDraw(wrap, n);
  }

  function open(method) {
    state.open = true;
    state.method = method === "demark" ? "demark" : "fib";
    state.period = defaultPeriod(state.tf);
    state.drawTool = "cursor";
    state.pending = null;
    if (global.Rowland && Rowland.close) Rowland.close();
    var ws = document.getElementById("chartWorkspace");
    if (ws) {
      ws.classList.remove("rowland-open");
      ws.classList.add("pivots-open");
    }
    var panel = document.getElementById("pivotPanel");
    if (panel) panel.hidden = false;
    render();
  }

  function close() {
    state.open = false;
    var ws = document.getElementById("chartWorkspace");
    if (ws) ws.classList.remove("pivots-open");
    var panel = document.getElementById("pivotPanel");
    if (panel) panel.hidden = true;
    ["btnFibPivots", "btnDemarkPivots"].forEach(function (id) {
      var el = document.getElementById(id);
      if (el) el.classList.remove("active");
    });
  }

  global.Pivots = {
    compute: compute,
    standard: standard,
    fibonacci: fibonacci,
    demark: demark,
    defaultPeriod: defaultPeriod,
    periodKey: periodKey,
    namedLevels: namedLevels,
    open: open,
    close: close,
    render: render
  };
})(typeof window !== "undefined" ? window : globalThis);
