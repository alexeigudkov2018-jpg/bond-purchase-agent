/* Пошаговый разбор рынка: макро → деньги → валюты → металлы → сырьё →
   облигации против акций → широта → стратегия Принга.
   Веса 0.55 / 0.20 / 0.25 здесь не меняются. */
(function () {
  "use strict";

  var STEPS = [
    { id: "1", title: "1. Макро и LEI", question: "Растёт ли опережающий индикатор?" },
    { id: "1b", title: "1б. Шесть стадий цикла", question: "На какой стадии цикла сейчас облигации, акции и сырьё?" },
    { id: "1c", title: "1в. Барометры Принга", question: "Барометры акций, облигаций и инфляции выше 50?" },
    { id: "1g", title: "1г. Темп рынков vs экономика", question: "Рынки уже обгоняют экономику или ещё отстают?" },
    { id: "2", title: "2. Деньги и ставки", question: "Куда смотрят ставки и доходность ОФЗ?" },
    { id: "2b", title: "2б. Bond Net New High (РФ)", question: "Широта облигаций улучшается или ухудшается?" },
    { id: "3", title: "3. Валюты", question: "Рубль слабеет или крепнет к юаню и доллару?" },
    { id: "3b", title: "3б. Ruble Diffusion (РФ)", question: "Сколько валютных пар подтверждают движение рубля?" },
    { id: "4", title: "4. Золото и серебро", question: "Металлы подтверждают защитный или рисковый фон?" },
    { id: "5", title: "5. Сырьё и инфляция (CRB)", question: "Сырьё сильнее облигаций?" },
    { id: "5b", title: "5б. Три KST цикла", question: "Длинный KST подтверждает ход акций, ОФЗ и сырья?" },
    { id: "5c", title: "5в. Food Model", question: "Продовольственная корзина подтверждает или спорит с IMOEX?" },
    { id: "6", title: "6. Облигации vs Акции", question: "Акции сильнее облигаций?" },
    { id: "6b", title: "6б. Кредитный спред", question: "Кредитные облигации сильнее ОФЗ?" },
    { id: "7", title: "7. Широта рынка", question: "Широта подтверждает движение IMOEX?" },
    { id: "7b", title: "7б. Сезон секторов", question: "Летние или зимние сектора ведут длинный тренд?" },
    { id: "7c", title: "7в. Total Return", question: "Полная доходность акций обгоняет денежный рынок?" },
    { id: "8", title: "8. Итог: Стратегия Мартина Принга", question: "Что говорит сводный сигнал после шагов 1–7?" },
  ];

  var SENTIMENT_STEPS = [
    { id: "sh-breadth", title: "BPI · A/D", question: "Ширина рынка: Zweig A/D и сводка BPI (Swenlin / DecisionPoint)." },
    { id: "sh-position", title: "Позиционирование", question: "AAII-РФ, NAAIM-РФ, Rydex — табло значений справа от графиков." },
    { id: "sh-fear", title: "Страх · RVI", question: "Перевёрнутый RVI, SMA(20) и полосы Боллинджера." },
    { id: "sh-pcr", title: "PCR · MIX", question: "Put/Call по опционам MIX, сглаживание 10 дней." },
  ];

  var BNH_DEFAULT = "RUGBITR1Y, RUGBITR3Y, RUGBITR5Y, RUGBITR10Y, RUCBITRAA, RUCBITRBBB, RUCBITRBB, RUABITR";
  var BNH_ALIASES = {
    RUCBITRAA: ["RUCBITRAA", "RUCBTRAAANS"],
    RUCBITRBBB: ["RUCBITRBBB", "RUCBTRBBBNS"],
    RUCBITRBB: ["RUCBITRBB", "RUCBTR2B3B", "RUCBTRB2B"],
  };

  var state = {
    step: "1",
    sma: 50,
    roc: 52,
    kstRoc: [10, 15, 20, 30],
    kstSma: [10, 10, 10, 15],
    kstSignal: 9,
    lookback: 20,
    rangePreset: "1y",
    wBrent: 0.4,
    wMetal: 0.4,
    wAgro: 0.2,
    fxUsd: "usdrub",
    fxCny: "cnyrub",
    goldWorld: "xau",
    goldRf: "gldrub",
    silver: "xag",
    bnhBasket: BNH_DEFAULT,
    bnhWindow: 252,
    bnhSma: 10,
    bnhHi: 20,
    bnhLo: -20,
    bnhQuantile: false,
    bnhBench: "rgbi",
    bnhBenchSma: 50,
    bnhBottom: true,
    rdBasket: "CNY/RUB, USD/RUB, EUR/RUB, GBP/RUB, JPY/RUB, HKD/RUB, TRY/RUB, KZT/RUB",
    rdSma: 40,
    rdSmooth: 10,
    rdHi: 80,
    rdLo: 20,
    rdBack: false,
    rdRoc: 52,
  };

  var RD_KEYS = {
    "CNY/RUB": "cnyrub",
    "USD/RUB": "usdrub",
    "EUR/RUB": "eurrubcbr",
    "GBP/RUB": "gbprub",
    "JPY/RUB": "jpyrub",
    "HKD/RUB": "hkdrub",
    "TRY/RUB": "tryrub",
    "KZT/RUB": "kztrub",
  };
  var RD_CORE = { "CNY/RUB": true, "USD/RUB": true };

  var plotSeq = 0;

  function num(v) {
    if (v == null || v === "") return null;
    var n = Number(v);
    return Number.isFinite(n) ? n : null;
  }

  function sma(values, window) {
    var out = new Array(values.length).fill(null);
    var sum = 0;
    var count = 0;
    for (var i = 0; i < values.length; i++) {
      var v = values[i];
      if (v != null) {
        sum += v;
        count += 1;
      }
      if (i >= window) {
        var old = values[i - window];
        if (old != null) {
          sum -= old;
          count -= 1;
        }
      }
      if (i >= window - 1 && count === window) out[i] = sum / window;
    }
    return out;
  }

  function roc(values, window) {
    var out = new Array(values.length).fill(null);
    for (var i = window; i < values.length; i++) {
      var prev = values[i - window];
      if (values[i] != null && prev) out[i] = (values[i] / prev - 1) * 100;
    }
    return out;
  }

  function kstOf(close) {
    var kst = new Array(close.length).fill(0);
    var ready = new Array(close.length).fill(true);
    state.kstRoc.forEach(function (rocN, idx) {
      var part = sma(roc(close, rocN), state.kstSma[idx] || 10);
      for (var i = 0; i < close.length; i++) {
        if (part[i] == null) ready[i] = false;
        else kst[i] += part[i] * (idx + 1);
      }
    });
    for (var i = 0; i < kst.length; i++) if (!ready[i]) kst[i] = null;
    return { kst: kst, signal: sma(kst, state.kstSignal) };
  }

  function specialK(close) {
    // Дневная формула Special K Мартина Принга. Нужно не меньше 725 точек.
    var spec = [
      [10, 10, 1], [15, 10, 2], [20, 10, 3], [30, 15, 4],
      [40, 50, 1], [65, 65, 2], [75, 75, 3], [100, 100, 4],
      [195, 130, 1], [265, 130, 2], [390, 130, 3], [530, 195, 4],
    ];
    var out = new Array(close.length).fill(0);
    var ready = new Array(close.length).fill(true);
    spec.forEach(function (row) {
      var part = sma(roc(close, row[0]), row[1]);
      for (var i = 0; i < close.length; i++) {
        if (part[i] == null) ready[i] = false;
        else out[i] += part[i] * row[2];
      }
    });
    for (var i = 0; i < out.length; i++) if (!ready[i]) out[i] = null;
    var signal = sma(sma(out, 100), 100);
    return { spk: out, signal: signal };
  }

  function lastFinite(values) {
    for (var i = values.length - 1; i >= 0; i--) {
      if (values[i] != null && Number.isFinite(values[i])) return { i: i, v: values[i] };
    }
    return null;
  }

  function filled(values) {
    var n = 0;
    (values || []).forEach(function (v) { if (num(v) != null) n += 1; });
    return n;
  }

  function ffill(values) {
    var out = (values || []).map(num);
    var last = null;
    for (var i = 0; i < out.length; i++) {
      if (out[i] != null) last = out[i];
      else if (last != null) out[i] = last;
    }
    return out;
  }

  function extra(pack, key) {
    var raw = (((pack || {}).inputs || {}).extras || {})[key] || [];
    return ffill(raw);
  }

  function datesOf(pack) {
    return (((pack || {}).inputs || {}).dates) || [];
  }

  function fmt(v, digits) {
    if (v == null || !Number.isFinite(v)) return "—";
    return v.toFixed(digits == null ? 2 : digits);
  }

  function pctChange(values, bars) {
    var last = lastFinite(values);
    if (!last || last.i < bars) return null;
    var prev = values[last.i - bars];
    if (prev == null || !prev) return null;
    return (last.v / prev - 1) * 100;
  }

  function escapeHtml(text) {
    return String(text == null ? "" : text)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;");
  }

  function card(label, value) {
    return '<article><span class="label">' + escapeHtml(label) + '</span><span class="value">' +
      escapeHtml(value) + "</span></article>";
  }

  function leiPack() {
    var radar = window.MacroRadar;
    var data = (window.DATA && window.DATA.macroRadar) || {};
    if (radar && typeof radar.calculateRussianLEI === "function") {
      try {
        return radar.calculateRussianLEI(data);
      } catch (err) {
        return { series: [], last: null, change1m: null, change6m: null, error: String(err) };
      }
    }
    return { series: [], last: null, change1m: null, change6m: null, error: "MacroRadar недоступен" };
  }

  function alignLei(lei, dates) {
    var map = Object.create(null);
    (lei.series || []).forEach(function (p) { map[p.time] = p.value; });
    var last = null;
    return dates.map(function (d) {
      if (map[d] != null) last = map[d];
      return last;
    });
  }

  function murphyRegime(lei) {
    if (!lei || lei.change6m == null) return "нет данных";
    if (lei.change6m <= -4) return "Мёрфи: риск замедления";
    if (lei.change1m != null && lei.change1m > 0 && lei.change6m > 0) return "Мёрфи: рост LEI";
    if (lei.change6m < 0) return "Мёрфи: LEI слабеет";
    return "Мёрфи: нейтрально";
  }

  function tacticRegime(pack) {
    var latest = (pack && pack.latest) || {};
    return latest.signal ? ("тактика: " + latest.signal) : "тактика: нет сигнала";
  }

  function turns(values, dates, rocValues) {
    // Разворот ROC через ноль: вверх — зелёная стрелка, вниз — красная.
    var marks = [];
    for (var i = 1; i < rocValues.length; i++) {
      var a = rocValues[i - 1];
      var b = rocValues[i];
      if (a == null || b == null) continue;
      if (a <= 0 && b > 0) marks.push({ i: i, up: true, date: dates[i], y: values[i] });
      if (a >= 0 && b < 0) marks.push({ i: i, up: false, date: dates[i], y: values[i] });
    }
    return marks.slice(-18);
  }

  function swingPoints(values, wing) {
    var highs = [];
    var lows = [];
    for (var i = wing; i < values.length - wing; i++) {
      if (values[i] == null) continue;
      var isHigh = true;
      var isLow = true;
      for (var k = 1; k <= wing; k++) {
        if (values[i - k] == null || values[i + k] == null) { isHigh = false; isLow = false; break; }
        if (values[i] < values[i - k] || values[i] < values[i + k]) isHigh = false;
        if (values[i] > values[i - k] || values[i] > values[i + k]) isLow = false;
      }
      if (isHigh) highs.push(i);
      if (isLow) lows.push(i);
    }
    return { highs: highs, lows: lows };
  }

  function studyMarks(values, dates) {
    // Учебные метки Принга: ложный пробой и тест минимума.
    var wing = 8;
    var swings = swingPoints(values, wing);
    var annotations = [];
    var shapes = [];
    var lastHigh = swings.highs.length ? swings.highs[swings.highs.length - 1] : null;
    var prevHigh = swings.highs.length > 1 ? swings.highs[swings.highs.length - 2] : null;
    var lastLow = swings.lows.length ? swings.lows[swings.lows.length - 1] : null;
    var prevLow = swings.lows.length > 1 ? swings.lows[swings.lows.length - 2] : null;
    if (prevHigh != null) {
      shapes.push({
        type: "line", xref: "x", yref: "y",
        x0: dates[prevHigh], x1: dates[dates.length - 1],
        y0: values[prevHigh], y1: values[prevHigh],
        line: { color: "#8a8170", width: 1, dash: "dot" },
      });
    }
    if (prevLow != null) {
      shapes.push({
        type: "line", xref: "x", yref: "y",
        x0: dates[prevLow], x1: dates[dates.length - 1],
        y0: values[prevLow], y1: values[prevLow],
        line: { color: "#8a8170", width: 1, dash: "dot" },
      });
    }
    var falseAt = null;
    for (var h = swings.highs.length - 1; h >= 1; h--) {
      var hi = swings.highs[h];
      var prev = swings.highs[h - 1];
      if (values[hi] == null || values[prev] == null || values[hi] <= values[prev]) continue;
      var failed = false;
      for (var i = hi; i < Math.min(values.length, hi + 30); i++) {
        if (values[i] != null && values[i] < values[prev]) failed = true;
      }
      if (failed) { falseAt = hi; break; }
    }
    if (falseAt != null) {
      annotations.push({
        x: dates[falseAt], y: values[falseAt], xref: "x", yref: "y",
        text: "False breaks", showarrow: true, arrowhead: 2, ax: 0, ay: -28,
        font: { size: 11, color: "#8c2f2f" },
      });
    }
    var testAt = null;
    for (var L = swings.lows.length - 1; L >= 1; L--) {
      var lo = swings.lows[L];
      var prevLo = swings.lows[L - 1];
      if (values[lo] == null || values[prevLo] == null) continue;
      var near = Math.abs(values[lo] - values[prevLo]) / Math.abs(values[prevLo] || 1) < 0.06;
      if (near && values[lo] >= values[prevLo] * 0.98) { testAt = lo; break; }
    }
    if (testAt != null) {
      annotations.push({
        x: dates[testAt], y: values[testAt], xref: "x", yref: "y",
        text: "test of low", showarrow: true, arrowhead: 2, ax: 0, ay: 28,
        font: { size: 11, color: "#1a3f66" },
      });
    }
    if (prevLow != null && lastLow != null) {
      shapes.push({
        type: "line", xref: "x", yref: "y",
        x0: dates[prevLow], y0: values[prevLow],
        x1: dates[lastLow], y1: values[lastLow],
        line: { color: "#1a2744", width: 1 },
      });
    }
    return { annotations: annotations, shapes: shapes, highs: swings.highs, lows: swings.lows };
  }

  function trace(name, dates, values, color, width, dash, opts) {
    opts = opts || {};
    var dashed = !!dash && dash !== "solid";
    var tr = {
      type: "scatter",
      mode: "lines",
      name: name,
      x: dates,
      y: values,
      opacity: dashed ? 0.8 : 1,
      visible: opts.hidden ? "legendonly" : true,
      line: {
        color: dashed ? (color === "#b89856" ? "#d97706" : color) : color,
        width: dashed ? 1.0 : (width == null ? 1.25 : width),
        dash: dashed ? "dot" : "solid",
      },
      hovertemplate: "%{x}<br>" + name + ": %{y:.4f}<extra></extra>",
    };
    if (opts.fill) {
      tr.fill = opts.fill;
      tr.fillcolor = opts.fillcolor || "rgba(27, 107, 58, 0.18)";
      tr.line.width = opts.lineWidth != null ? opts.lineWidth : tr.line.width;
    }
    return tr;
  }

  var BARO_W_LABELS = {
    trend: "тренд",
    momentum: "моментум",
    vs_cash: "к денежному рынку",
    rate: "падение ставки",
    vs_bonds: "к облигациям",
    vs_commodities: "к сырью",
    vs_stocks: "к акциям",
  };

  function formatWeightsRu(weights) {
    return Object.keys(weights || {})
      .map(function (key) {
        var pct = Number(weights[key]) * 100;
        if (!Number.isFinite(pct)) return "";
        return (
          (BARO_W_LABELS[key] || key) +
          " " +
          pct.toFixed(1).replace(/\.0$/, "") +
          "%"
        );
      })
      .filter(Boolean)
      .join(", ");
  }

  function kstPanelTraces(label, dates, kst, signal, color) {
    function mask(values, pick) {
      return values.map(function (v, i) {
        return pick(i) ? v : null;
      });
    }
    function pickBull(i) {
      return kst[i] != null && signal[i] != null && kst[i] >= signal[i];
    }
    function pickBear(i) {
      return kst[i] != null && signal[i] != null && kst[i] < signal[i];
    }
    function fillPair(baseY, topY, fillColor) {
      var base = trace("", dates, baseY, color, 0, "solid");
      base.showlegend = false;
      base.hoverinfo = "skip";
      base.line.width = 0;
      base.connectgaps = false;
      var top = trace("", dates, topY, color, 0, "solid", {
        fill: "tonexty",
        fillcolor: fillColor,
      });
      top.showlegend = false;
      top.hoverinfo = "skip";
      top.line.width = 0;
      top.connectgaps = false;
      return [base, top];
    }
    var out = [
      trace(label + " Signal", dates, signal, "#d97706", 1, "dot"),
      trace(label + " KST", dates, kst, color, 1.25, "solid"),
    ];
    out = out.concat(fillPair(mask(signal, pickBull), mask(kst, pickBull), "rgba(27, 107, 58, 0.2)"));
    out = out.concat(fillPair(mask(signal, pickBear), mask(kst, pickBear), "rgba(140, 47, 47, 0.17)"));
    return out;
  }

  function lastPlotDate(traces) {
    var max = null;
    (traces || []).forEach(function (tr) {
      (tr.x || []).forEach(function (x, i) {
        if (tr.y && tr.y[i] != null && isFinite(tr.y[i])) {
          if (max == null || String(x) > String(max)) max = x;
        }
      });
    });
    return max;
  }

  function yAxisLayout(panel) {
    var axis = {
      title: { text: panel.title || "", font: { size: 12 } },
      tickfont: { size: 11 },
      zeroline: false,
      fixedrange: false,
      automargin: true,
      tickformat: panel.yPercent ? ",.1f" : ",.2f",
      exponentformat: "none",
      separatethousands: true,
    };
  if ((panel.hlines || []).indexOf(0) >= 0 || panel.kstRibbon) {
      axis.zeroline = true;
      axis.zerolinecolor = "#9a8f7a";
      axis.zerolinewidth = 1.2;
    }
    return axis;
  }

  function plotShell(title, id, concept) {
    return (
      '<section class="pring-plot-card"><div class="pring-plot-bar"><h4>' + escapeHtml(title) + "</h4>" +
      '<div class="pring-plot-tools chart-draw-toolbar">' +
      '<button type="button" class="pring-tool" data-plot="' + id + '" data-tool="cursor" aria-pressed="true" title="Курсор">↖</button>' +
      '<button type="button" class="pring-tool" data-plot="' + id + '" data-tool="zoom" aria-pressed="false" title="Масштаб">⤢</button>' +
      '<button type="button" class="pring-tool" data-plot="' + id + '" data-tool="drawline" aria-pressed="false" title="Тренд">╱</button>' +
      '<button type="button" class="pring-tool" data-plot="' + id + '" data-tool="hline" aria-pressed="false" title="Уровень">─</button>' +
      '<button type="button" class="pring-tool" data-plot="' + id + '" data-tool="fib" aria-pressed="false" title="Фибо">Fib</button>' +
      '<button type="button" class="pring-tool" data-plot="' + id + '" data-tool="pivot" aria-pressed="false" title="Пивоты">PV</button>' +
      '<button type="button" class="pring-tool" data-plot="' + id + '" data-tool="grow" title="Увеличить">⊞</button>' +
      '<button type="button" class="pring-erase" data-plot="' + id + '" title="Стереть">СТЕРЕТЬ</button>' +
      '<button type="button" class="pring-tool pring-tool-photo" data-plot="' + id + '" data-tool="photo" title="PNG">📷</button>' +
      "</div></div>" +
      (concept ? '<p class="pring-plot-concept">' + escapeHtml(concept) + "</p>" : "") +
      '<p class="pring-plot-hint">Курсор и масштаб: перетаскивание и колесо. Тренд — две точки. Уровень — клик по панели. Легенда кликабельна. Двойной щелчок сбрасывает масштаб.</p>' +
      '<div class="pring-plot" id="' + id + '"></div></section>'
    );
  }

  function plotCard(title, fixedId, concept) {
    plotSeq += 1;
    var id = fixedId || ("pringPlot" + plotSeq);
    return { id: id, html: plotShell(title, id, concept) };
  }

  function isSentimentStep(id) {
    return String(id || "").indexOf("sh-") === 0;
  }

  function stepMeta(id) {
    var j;
    for (j = 0; j < SENTIMENT_STEPS.length; j++) {
      if (SENTIMENT_STEPS[j].id === id) return SENTIMENT_STEPS[j];
    }
    for (j = 0; j < STEPS.length; j++) if (STEPS[j].id === id) return STEPS[j];
    return STEPS[0];
  }

  function reading(now, confirm, cancel, verdict, extra) {
    extra = extra || {};
    var html = '<div class="pring-reading">';
    if (verdict) html += "<p><b>Решение.</b> " + escapeHtml(verdict) + "</p>";
    html += "<p><b>Сейчас.</b> " + escapeHtml(now) + "</p>";
    if (extra.numbers) html += "<p><b>Цифры.</b> " + escapeHtml(extra.numbers) + "</p>";
    if (extra.meaning) html += "<p><b>Что значит сигнал.</b> " + escapeHtml(extra.meaning) + "</p>";
    (extra.markets || []).forEach(function (row) {
      html += "<p><b>" + escapeHtml(row.title) + ".</b> " + escapeHtml(row.text) + "</p>";
    });
    html += "<p><b>Подтверждение.</b> " + escapeHtml(confirm) + "</p>";
    html += "<p><b>Отмена.</b> " + escapeHtml(cancel) + "</p>";
    if (extra.cycle) html += "<p><b>Для цикла.</b> " + escapeHtml(extra.cycle) + "</p>";
    html += '<p class="pring-reading-note">Чтение индикатора, не индивидуальная инвестиционная рекомендация.</p>';
    html += "</div>";
    return html;
  }

  function indexedTogether(values, baseSeries) {
    // Цена и её средняя индексируются от одной базы, иначе SMA уезжает относительно цены.
    var base = null;
    for (var i = 0; i < baseSeries.length; i++) {
      if (baseSeries[i]) { base = baseSeries[i]; break; }
    }
    return values.map(function (v) { return v != null && base ? (v / base) * 100 : null; });
  }

  function kstAgrees(pack, up) {
    var k = lastFinite(pack && pack.kst);
    var s = lastFinite(pack && pack.signal);
    if (!k || !s) return false;
    return up ? (k.v > 0 && k.v > s.v) : (k.v < 0 && k.v < s.v);
  }

  function diffusionFast(basket, names, dates, window) {
    // SMA каждой бумаги считается один раз, а не заново на каждой дате.
    var prepared = names.map(function (ticker) {
      var series = ffill(basket[ticker] || []);
      return { series: series, avg: sma(series, window) };
    });
    return dates.map(function (_, i) {
      var up = 0;
      var n = 0;
      prepared.forEach(function (row) {
        if (row.series[i] != null && row.avg[i] != null) {
          n += 1;
          if (row.series[i] > row.avg[i]) up += 1;
        }
      });
      return n ? (up / n) * 100 : null;
    });
  }

  function sideOf(values, avg) {
    var last = lastFinite(values);
    if (!last || !avg || avg[last.i] == null) return "нет данных";
    return last.v >= avg[last.i] ? "выше своей средней" : "ниже своей средней";
  }

  function kstSide(pack) {
    var k = lastFinite(pack && pack.kst);
    var s = lastFinite(pack && pack.signal);
    if (!k || !s) return "KST ещё не готов";
    if (k.v > 0 && k.v > s.v) return "KST выше нуля и выше Signal";
    if (k.v < 0 && k.v < s.v) return "KST ниже нуля и ниже Signal";
    return "KST и Signal расходятся";
  }

  function kstNums(pack) {
    var k = lastFinite(pack && pack.kst);
    var s = lastFinite(pack && pack.signal);
    if (!k || !s) return { ready: false, k: null, s: null, side: "KST ещё не готов" };
    return { ready: true, k: k.v, s: s.v, side: kstSide(pack) };
  }

  function kstExplain(name, pack, assetWord) {
    var n = kstNums(pack);
    var who = assetWord || name;
    if (!n.ready) return name + ": KST ещё не готов, истории мало для чтения.";
    var head = name + ": KST " + fmt(n.k, 1) + ", Signal " + fmt(n.s, 1) + ". " + n.side + ". ";
    if (n.side === "KST выше нуля и выше Signal") {
      return head + "Долгий импульс " + who + " в плюсе и ещё разгоняется. Длинный тренд бычий.";
    }
    if (n.side === "KST ниже нуля и ниже Signal") {
      return head + "Долгий импульс " + who + " в минусе и ещё слабеет. Длинный тренд медвежий.";
    }
    if (n.k > 0 && n.k <= n.s) {
      return head + "Линия ещё выше нуля, но уже не выше Signal: плюс есть, разгона нет. Это остывание внутри положительного фона.";
    }
    if (n.k < 0 && n.k >= n.s) {
      return head + "Линия ещё ниже нуля, но уже не ниже Signal: минус есть, падение импульса замедлилось. Это отскок внутри слабого фона.";
    }
    if (n.k > 0 && n.s < 0) {
      return head + "KST уже в плюсе, Signal ещё в минусе: импульс разворачивается вверх, подтверждение ещё неполное.";
    }
    if (n.k < 0 && n.s > 0) {
      return head + "KST уже в минусе, Signal ещё в плюсе: импульс разворачивается вниз, слом ещё неполный.";
    }
    return head + "Нуль и Signal смотрят в разные стороны. Это переход, не чистый бычий и не чистый медвежий сигнал.";
  }

  function kstCard(pack) {
    var n = kstNums(pack);
    if (!n.ready) return n.side;
    return n.side + " · " + fmt(n.k, 0) + " / " + fmt(n.s, 0);
  }

  function drawPlot(id, panels) {
    var el = document.getElementById(id);
    if (!el || !window.Plotly) {
      if (el) el.innerHTML = '<p class="is-pring-warn">Plotly не загружен, график шага недоступен.</p>';
      return;
    }
    var traces = [];
    var shapes = [];
    var annotations = [];
    var layout = {
      margin: { l: 58, r: 18, t: 28, b: 36 },
      paper_bgcolor: "#fff",
      plot_bgcolor: "#fff",
      showlegend: true,
      legend: {
        orientation: "h",
        y: 1.08,
        font: { size: 12 },
        itemclick: "toggle",
        itemdoubleclick: "toggleothers",
      },
      hovermode: "x unified",
      dragmode: "pan",
      font: { size: 12, color: "#1a2744" },
      newshape: { line: { color: "#1a2744", width: 1.6 } },
    };
    var rows = panels.length;
    panels.forEach(function (panel, idx) {
      var axis = idx === 0 ? "" : String(idx + 1);
      var yref = "y" + axis;
      (panel.traces || []).forEach(function (tr) {
        tr.xaxis = "x";
        tr.yaxis = yref;
        traces.push(tr);
      });
      panel.kstRibbon = (panel.hlines || []).indexOf(0) >= 0;
      var yLay = yAxisLayout(panel);
      yLay.domain = [1 - (idx + 1) / rows + 0.03, 1 - idx / rows - 0.02];
      layout["yaxis" + axis] = yLay;
      (panel.hlines || []).forEach(function (level) {
        shapes.push({
          type: "line", xref: "paper", yref: yref,
          x0: 0, x1: 1, y0: level, y1: level,
          line: { color: "#b0a48c", width: 1, dash: "dot" },
        });
      });
      (panel.shapes || []).forEach(function (shape) {
        var copy = Object.assign({}, shape);
        copy.yref = shape.yref === "paper" ? "paper" : yref;
        shapes.push(copy);
      });
      (panel.annotations || []).forEach(function (note) {
        var copy = Object.assign({}, note);
        copy.yref = yref;
        annotations.push(copy);
      });
    });
    layout.xaxis = {
      anchor: "y" + (rows > 1 ? String(rows) : ""),
      showgrid: false,
      tickfont: { size: 11 },
      fixedrange: false,
      tickformat: "%Y-%m-%d",
    };
    var xMax = lastPlotDate(traces);
    layout.shapes = shapes;
    layout.annotations = annotations;
    layout.height = Math.max(460, rows * 250);
    var config = {
      editable: true,
      edits: {
        annotationPosition: false,
        annotationTail: false,
        annotationText: false,
        axisTitleText: false,
        colorbarPosition: false,
        colorbarTitleText: false,
        legendPosition: false,
        legendText: false,
        shapePosition: true,
        titleText: false,
      },
      responsive: true,
      displaylogo: false,
      scrollZoom: true,
      modeBarButtonsToAdd: ["drawline", "eraseshape"],
    };
    window.Plotly.newPlot(el, traces, layout, config).then(function (gd) {
      gd._pringAutoShapes = JSON.parse(JSON.stringify(gd.layout.shapes || []));
      gd._pringAutoAnnotations = JSON.parse(JSON.stringify(gd.layout.annotations || []));
      gd._pringMode = "cursor";
      gd._pringRows = rows;
      gd._pringPlotId = id;
      gd._pringXMax = xMax;
      restoreDrawings(gd, id);
      applyChartRange(gd);
      if (gd.on) {
        gd.on("plotly_relayout", function (ev) {
          saveDrawings(gd, id);
          syncRangeFrom(gd, ev);
        });
        gd.on("plotly_click", function (ev) {
          if (gd._pringMode === "vline") placeVertical(gd, id, ev);
          else if (gd._pringMode === "hline") placeHorizontal(gd, id, ev);
          else if (gd._pringMode === "fib") placeFib(gd, id, ev);
        });
        gd.on("plotly_hover", function (ev) {
          drawCrosshair(gd, ev);
        });
        gd.on("plotly_unhover", function () {
          clearCrosshair(gd);
        });
      }
    });
  }

  function drawStoreKey(plotId) {
    // Рисунки шага живут в сессии браузера и привязаны к шагу и панели.
    return "pring-draw:" + state.step + ":" + plotId;
  }

  function saveDrawings(gd, plotId) {
    if (!gd) return;
    try {
      sessionStorage.setItem(drawStoreKey(plotId), JSON.stringify(userShapesOnly(gd)));
    } catch (err) {}
  }

  function restoreDrawings(gd, plotId) {
    if (!gd || !window.Plotly) return;
    try {
      var raw = sessionStorage.getItem(drawStoreKey(plotId));
      if (!raw) return;
      var extra = JSON.parse(raw);
      if (!extra || !extra.length) return;
      window.Plotly.relayout(gd, { shapes: (gd._pringAutoShapes || []).concat(extra) });
    } catch (err) {}
  }

  function userShapesOnly(gd) {
    var all = gd.layout.shapes || [];
    var autoN = (gd._pringAutoShapes || []).length;
    var user = all.slice(autoN);
    if (gd._pringCrosshair) {
      user = user.filter(function (s) {
        return !s || s._pringCrosshair !== true;
      });
    }
    return user;
  }

  function mergedShapes(gd) {
    return (gd._pringAutoShapes || [])
      .concat(gd._pringPivotShapes || [])
      .concat(userShapesOnly(gd))
      .concat(gd._pringCrosshair || []);
  }

  var FIB_LEVELS = [0, 0.236, 0.382, 0.5, 0.618, 0.786, 1];

  function placeFib(gd, plotId, ev) {
    if (!gd || gd._pringMode !== "fib" || !ev || !ev.points || !ev.points.length || !window.Plotly) return;
    var pt = ev.points[0];
    var yref = pt.yaxis ? pt.yaxis._id || pt.yaxis : "y";
    if (!gd._pringFibPts) gd._pringFibPts = [];
    gd._pringFibPts.push({ y: pt.y, yref: yref });
    if (gd._pringFibPts.length < 2) return;
    var a = gd._pringFibPts[0];
    var b = gd._pringFibPts[1];
    gd._pringFibPts = [];
    var lo = Math.min(a.y, b.y);
    var hi = Math.max(a.y, b.y);
    var span = hi - lo;
    var shapes = mergedShapes(gd);
    FIB_LEVELS.forEach(function (lv) {
      var y = hi - span * lv;
      shapes.push({
        type: "line",
        xref: "paper",
        yref: a.yref || yref,
        x0: 0,
        x1: 1,
        y0: y,
        y1: y,
        line: { color: "#7c6fa8", width: 1, dash: lv === 0.5 ? "solid" : "dot" },
      });
    });
    window.Plotly.relayout(gd, { shapes: shapes }).then(function () {
      saveDrawings(gd, plotId);
    });
  }

  function pivotShapes(gd) {
    var tr = gd && gd.data && gd.data[0];
    if (!tr || !tr.x || !tr.y) return [];
    var n = tr.x.length;
    var start = Math.max(0, n - 6);
    var hi = null;
    var lo = null;
    var close = null;
    var i;
    for (i = start; i < n; i++) {
      var y = tr.y[i];
      if (y == null || !isFinite(y)) continue;
      if (hi == null || y > hi) hi = y;
      if (lo == null || y < lo) lo = y;
      close = y;
    }
    if (hi == null || lo == null || close == null) return [];
    var pp = (hi + lo + close) / 3;
    var r1 = 2 * pp - lo;
    var s1 = 2 * pp - hi;
    var yref = tr.yaxis || "y";
    var levels = [
      { y: pp, c: "#1a2744", dash: "solid" },
      { y: r1, c: "#8c2f2f", dash: "dot" },
      { y: s1, c: "#1b6b3a", dash: "dot" },
    ];
    return levels.map(function (item) {
      return {
        type: "line",
        xref: "paper",
        yref: yref,
        x0: 0,
        x1: 1,
        y0: item.y,
        y1: item.y,
        _pringPivot: true,
        line: { color: item.c, width: 1.1, dash: item.dash },
      };
    });
  }

  function togglePivot(gd, plotId, on) {
    if (!gd || !window.Plotly) return;
    gd._pringPivotOn = !!on;
    gd._pringPivotShapes = gd._pringPivotOn ? pivotShapes(gd) : [];
    window.Plotly.relayout(gd, { shapes: mergedShapes(gd) }).then(function () {
      saveDrawings(gd, plotId);
    });
  }

  function placeVertical(gd, plotId, ev) {
    if (!gd || gd._pringMode !== "vline" || !ev || !ev.points || !ev.points.length || !window.Plotly) return;
    var x = ev.points[0].x;
    if (x == null) return;
    var shapes = mergedShapes(gd).concat([{
      type: "line",
      xref: "x",
      yref: "paper",
      x0: x,
      x1: x,
      y0: 0,
      y1: 1,
      line: { color: "#8c2f2f", width: 1.3, dash: "dot" },
    }]);
    window.Plotly.relayout(gd, { shapes: shapes }).then(function () { saveDrawings(gd, plotId); });
  }

  function placeHorizontal(gd, plotId, ev) {
    if (!gd || gd._pringMode !== "hline" || !ev || !ev.points || !ev.points.length || !window.Plotly) return;
    var pt = ev.points[0];
    var yref = pt.yaxis ? pt.yaxis._id || pt.yaxis : "y";
    var y = pt.y;
    if (y == null) return;
    var shapes = mergedShapes(gd).concat([{
      type: "line",
      xref: "paper",
      yref: yref,
      x0: 0,
      x1: 1,
      y0: y,
      y1: y,
      line: { color: "#1d4ed8", width: 1.4 },
    }]);
    window.Plotly.relayout(gd, { shapes: shapes }).then(function () { saveDrawings(gd, plotId); });
  }

  function crosshairShapes(gd, x) {
    var rows = gd._pringRows || 1;
    var out = [];
    var i;
    for (i = 0; i < rows; i++) {
      var yref = i === 0 ? "y" : "y" + (i + 1);
      out.push({
        type: "line",
        xref: "x",
        yref: yref,
        x0: x,
        x1: x,
        y0: 0,
        y1: 1,
        _pringCrosshair: true,
        line: { color: "rgba(26,39,68,0.42)", width: 1, dash: "dot" },
      });
    }
    return out;
  }

  function drawCrosshair(gd, ev) {
    if (!gd || !ev || !ev.points || !ev.points.length || !window.Plotly) return;
    var x = ev.points[0].x;
    if (x == null) return;
    gd._pringCrosshair = crosshairShapes(gd, x);
    window.Plotly.relayout(gd, { shapes: mergedShapes(gd) });
  }

  function clearCrosshair(gd) {
    if (!gd || !gd._pringCrosshair || !window.Plotly) return;
    gd._pringCrosshair = null;
    window.Plotly.relayout(gd, { shapes: mergedShapes(gd) });
  }

  function exportStepPhoto(card) {
    var root =
      (card && card.closest(".pring-step-export-root")) ||
      (card && card.closest(".pring-step-view")) ||
      card;
    if (!root) return;
    var asOf =
      (window.DATA && window.DATA.pringStrategy && window.DATA.pringStrategy.as_of) ||
      new Date().toISOString().slice(0, 10);
    var step = root.getAttribute("data-step") || state.step || "step";
    function go() {
      if (!window.html2canvas) {
        window.alert("Экспорт PNG недоступен.");
        return;
      }
      var hide = root.querySelectorAll(".pring-plot-tools, .chart-draw-toolbar");
      hide.forEach(function (el) {
        el.classList.add("pring-export-hide");
      });
      window
        .html2canvas(root, {
          scale: 2,
          backgroundColor: "#ffffff",
          useCORS: true,
          ignoreElements: function (el) {
            return el.classList && el.classList.contains("pring-export-hide");
          },
        })
        .then(function (canvas) {
          hide.forEach(function (el) {
            el.classList.remove("pring-export-hide");
          });
          canvas.toBlob(function (blob) {
            if (!blob) return;
            var a = document.createElement("a");
            a.download = "pring-" + step + "-" + String(asOf).slice(0, 10) + ".png";
            a.href = URL.createObjectURL(blob);
            a.click();
          }, "image/png");
        })
        .catch(function () {
          hide.forEach(function (el) {
            el.classList.remove("pring-export-hide");
          });
        });
    }
    if (window.html2canvas) go();
    else {
      var s = document.createElement("script");
      s.src = "https://cdn.jsdelivr.net/npm/html2canvas@1.4.1/dist/html2canvas.min.js";
      s.onload = go;
      document.head.appendChild(s);
    }
  }

  function setPlotMode(gd, mode) {
    if (!gd || !window.Plotly) return;
    gd._pringMode = mode;
    var drag = "zoom";
    if (mode === "drawline") drag = "drawline";
    else if (mode === "cursor") drag = "pan";
    else if (mode === "hline" || mode === "vline" || mode === "fib") drag = false;
    window.Plotly.relayout(gd, { dragmode: drag });
  }

  function resetPlot(gd) {
    if (!gd || !window.Plotly) return;
    applyChartRange(gd);
  }

  var rangeLock = false;

  function presetLen(n, preset) {
    if (preset === "all") return n;
    if (preset === "6m") return Math.min(n, 130);
    return Math.min(n, 260);
  }

  function plotDates(gd) {
    var trace = gd && gd.data && gd.data[0];
    return (trace && trace.x) || [];
  }

  function rangeFor(gd) {
    var dates = plotDates(gd);
    if (!dates.length) return null;
    var len = presetLen(dates.length, state.rangePreset || "1y");
    var r0 = dates[Math.max(0, dates.length - len)];
    var r1 = dates[dates.length - 1];
    if (gd && gd._pringXMax && String(gd._pringXMax) < String(r1)) r1 = gd._pringXMax;
    return [r0, r1];
  }

  function axisName(i) {
    return "y" + (i ? String(i + 1) : "");
  }

  function visibleYRange(gd, axis, x0, x1) {
    var lo = null;
    var hi = null;
    (gd.data || []).forEach(function (tr) {
      if ((tr.yaxis || "y") !== axis) return;
      (tr.x || []).forEach(function (x, i) {
        if (x < x0 || x > x1) return;
        var v = tr.y ? tr.y[i] : null;
        if (v == null || !isFinite(v)) return;
        if (lo == null || v < lo) lo = v;
        if (hi == null || v > hi) hi = v;
      });
    });
    if (lo == null || hi == null) return null;
    if (lo === hi) {
      lo -= 1;
      hi += 1;
    }
    var pad = (hi - lo) * 0.08;
    return [lo - pad, hi + pad];
  }

  function yRangeUpdate(gd, x0, x1) {
    var next = {};
    var rows = (gd && gd._pringRows) || 1;
    for (var i = 0; i < rows; i++) {
      var axis = axisName(i);
      var range = visibleYRange(gd, axis, x0, x1);
      if (!range) continue;
      var key = axis === "y" ? "yaxis" : "yaxis" + axis.slice(1);
      next[key + ".range"] = range;
      next[key + ".autorange"] = false;
    }
    return next;
  }

  function applyChartRange(gd) {
    if (!gd || !window.Plotly) return;
    var range = rangeFor(gd);
    if (!range) return;
    var next = yRangeUpdate(gd, range[0], range[1]);
    next["xaxis.range"] = range;
    next["xaxis.autorange"] = false;
    rangeLock = true;
    window.Plotly.relayout(gd, next).then(function () { rangeLock = false; }, function () { rangeLock = false; });
  }

  function visiblePlots() {
    var host = document.getElementById("isPringHost") || document;
    return [].slice.call(host.querySelectorAll(".pring-plot")).filter(function (el) {
      return el && el.data && el.offsetParent !== null;
    });
  }

  function applyRangeAll() {
    visiblePlots().forEach(applyChartRange);
  }

  function syncRangeFrom(gd, ev) {
    if (rangeLock || !ev || !window.Plotly) return;
    var r0 = ev["xaxis.range[0]"];
    var r1 = ev["xaxis.range[1]"];
    if ((r0 == null || r1 == null) && ev["xaxis.range"]) {
      r0 = ev["xaxis.range"][0];
      r1 = ev["xaxis.range"][1];
    }
    if (r0 == null || r1 == null) {
      if (ev["xaxis.autorange"]) applyRangeAll();
      return;
    }
    rangeLock = true;
    var jobs = visiblePlots().filter(function (other) { return other !== gd; }).map(function (other) {
      var next = yRangeUpdate(other, r0, r1);
      next["xaxis.range"] = [r0, r1];
      next["xaxis.autorange"] = false;
      return window.Plotly.relayout(other, next);
    });
    var self = yRangeUpdate(gd, r0, r1);
    jobs.push(window.Plotly.relayout(gd, self));
    Promise.all(jobs).then(function () { rangeLock = false; }, function () { rangeLock = false; });
  }

  function markRangeButtons(root) {
    if (!root) return;
    root.querySelectorAll("[data-pring-range]").forEach(function (btn) {
      var preset = btn.getAttribute("data-pring-range");
      btn.classList.toggle("active", preset === (state.rangePreset || "1y"));
    });
  }

  function bindRange(host) {
    try {
      var saved = sessionStorage.getItem("pring-range");
      if (saved === "6m" || saved === "1y" || saved === "all") state.rangePreset = saved;
    } catch (err) {}
    markRangeButtons(host);
    host.querySelectorAll("[data-pring-range]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var preset = btn.getAttribute("data-pring-range");
        state.rangePreset = preset === "reset" ? "1y" : preset;
        try { sessionStorage.setItem("pring-range", state.rangePreset); } catch (err) {}
        markRangeButtons(host);
        applyRangeAll();
      });
    });
  }

  function growPlot(btn) {
    var card = btn.closest(".pring-plot-card");
    var gd = document.getElementById(btn.getAttribute("data-plot"));
    if (!card || !gd || !window.Plotly) return;
    var grown = card.classList.toggle("is-grown");
    btn.textContent = grown ? "Свернуть" : "Увеличить";
    var rows = gd._pringRows || 1;
    var height = grown ? Math.max(520, window.innerHeight - 120) : Math.max(460, rows * 250);
    window.Plotly.relayout(gd, { height: height }).then(function () { window.Plotly.Plots.resize(gd); });
  }

  function bindTools(root) {
    if (!root) return;
    root.querySelectorAll(".pring-tool").forEach(function (btn) {
      if (btn.getAttribute("data-bound") === "1") return;
      btn.setAttribute("data-bound", "1");
      btn.addEventListener("click", function () {
        var plotId = btn.getAttribute("data-plot");
        var tool = btn.getAttribute("data-tool");
        var gd = document.getElementById(plotId);
        if (tool === "grow") {
          growPlot(btn);
          return;
        }
        if (tool === "reset") {
          resetPlot(gd);
          return;
        }
        if (tool === "photo") {
          exportStepPhoto(btn.closest(".pring-plot-card"));
          return;
        }
        if (tool === "pivot") {
          var on = btn.getAttribute("aria-pressed") !== "true";
          btn.setAttribute("aria-pressed", on ? "true" : "false");
          togglePivot(gd, plotId, on);
          return;
        }
        var card = btn.closest(".pring-plot-card");
        if (card) {
          card
            .querySelectorAll(
              ".pring-tool[data-tool='cursor'], .pring-tool[data-tool='zoom'], .pring-tool[data-tool='drawline'], .pring-tool[data-tool='hline'], .pring-tool[data-tool='vline'], .pring-tool[data-tool='fib']"
            )
            .forEach(function (other) {
              other.setAttribute("aria-pressed", other === btn ? "true" : "false");
            });
        }
        if (tool === "fib" && gd) gd._pringFibPts = [];
        setPlotMode(gd, tool);
      });
    });
  }

  function bindErase(root) {
    root.querySelectorAll(".pring-erase").forEach(function (btn) {
      if (btn.getAttribute("data-bound") === "1") return;
      btn.setAttribute("data-bound", "1");
      btn.addEventListener("click", function () {
        var plotId = btn.getAttribute("data-plot");
        var gd = document.getElementById(plotId);
        if (!gd || !window.Plotly) return;
        try { sessionStorage.removeItem(drawStoreKey(plotId)); } catch (err) {}
        window.Plotly.relayout(gd, {
          shapes: gd._pringAutoShapes || [],
          annotations: gd._pringAutoAnnotations || [],
        });
      });
    });
  }

  function controlsHtml(fields) {
    return '<details class="pring-params"><summary>Параметры шага</summary><div class="is-pring-controls">' + fields +
      '<button type="button" id="pringStepRefresh">Обновить шаг</button></div></details>';
  }

  function readControls(root) {
    function val(id, fallback) {
      var el = root.querySelector("#" + id);
      return el && el.value !== "" ? el.value : fallback;
    }
    state.sma = Math.max(2, num(val("pringStepSma", state.sma)) || state.sma);
    state.roc = Math.max(2, num(val("pringStepRoc", state.roc)) || state.roc);
    state.lookback = Math.max(2, num(val("pringStepLook", state.lookback)) || state.lookback);
    state.wBrent = num(val("pringStepWBrent", state.wBrent));
    state.wMetal = num(val("pringStepWMetal", state.wMetal));
    state.wAgro = num(val("pringStepWAgro", state.wAgro));
    state.fxUsd = val("pringStepUsd", state.fxUsd);
    state.fxCny = val("pringStepCny", state.fxCny);
    state.goldWorld = val("pringStepXau", state.goldWorld);
    state.goldRf = val("pringStepGold", state.goldRf);
    state.silver = val("pringStepSilver", state.silver);
    state.bnhBasket = val("pringBnhBasket", state.bnhBasket);
    state.bnhWindow = Math.max(20, num(val("pringBnhWindow", state.bnhWindow)) || state.bnhWindow);
    state.bnhSma = Math.max(2, num(val("pringBnhSma", state.bnhSma)) || state.bnhSma);
    state.bnhHi = num(val("pringBnhHi", state.bnhHi));
    state.bnhLo = num(val("pringBnhLo", state.bnhLo));
    state.bnhBench = val("pringBnhBench", state.bnhBench);
    state.bnhBenchSma = Math.max(2, num(val("pringBnhBenchSma", state.bnhBenchSma)) || state.bnhBenchSma);
    var q = root.querySelector("#pringBnhQuantile");
    state.bnhQuantile = !!(q && q.checked);
    var bottom = root.querySelector("#pringBnhBottom");
    state.bnhBottom = !bottom || bottom.checked;
    state.rdBasket = val("pringRdBasket", state.rdBasket);
    state.rdSma = Math.max(2, num(val("pringRdSma", state.rdSma)) || state.rdSma);
    state.rdSmooth = Math.max(2, num(val("pringRdSmooth", state.rdSmooth)) || state.rdSmooth);
    state.rdHi = num(val("pringRdHi", state.rdHi));
    state.rdLo = num(val("pringRdLo", state.rdLo));
    state.rdRoc = Math.max(2, num(val("pringRdRoc", state.rdRoc)) || state.rdRoc);
    var back = root.querySelector("#pringRdBack");
    state.rdBack = !!(back && back.checked);
  }

  function commonInputs() {
    return (
      '<label>SMA<input id="pringStepSma" type="number" min="2" value="' + state.sma + '"></label>' +
      '<label>ROC<input id="pringStepRoc" type="number" min="2" value="' + state.roc + '"></label>' +
      '<label>Окно пробоя<input id="pringStepLook" type="number" min="2" value="' + state.lookback + '"></label>'
    );
  }

  function shortNote(note) {
    var text = String(note || "");
    if (/ISS|urlopen|timed out/i.test(text)) {
      var name = text.split(":")[0];
      if (!name || name.length >= 40 || /https?|не удалось/i.test(name)) name = "Ряд";
      return name + ": свежая загрузка ISS не удалась, показан сохранённый ряд.";
    }
    if (text.length > 180) text = text.slice(0, 170) + "…";
    return text;
  }

  function warn(notes) {
    if (!notes || !notes.length) return "";
    return '<ul class="pring-notes">' + notes.map(function (note) {
      return "<li>" + escapeHtml(shortNote(note)) + "</li>";
    }).join("") + "</ul>";
  }

  function pricePanels(dates, close, title) {
    var kst = kstOf(close);
    return [
      { title: title, traces: [
        trace(title, dates, close, "#1a2744", 1.25),
        trace("SMA " + state.sma, dates, sma(close, state.sma), "#b89856", 1, "dot"),
      ] },
      { title: "KST", traces: [
        trace("KST", dates, kst.kst, "#1a2744", 1.2),
        trace("Signal", dates, kst.signal, "#d97706", 1, "dot"),
      ], hlines: [0] },
      { title: "ROC " + state.roc, traces: [
        trace("ROC", dates, roc(close, state.roc), "#8c2f2f", 1.15),
      ], hlines: [0] },
    ];
  }

  function indexed(values) {
    var base = null;
    for (var i = 0; i < values.length; i++) {
      if (values[i]) { base = values[i]; break; }
    }
    return values.map(function (v) { return v && base ? (v / base) * 100 : null; });
  }

  function crbSeries(pack) {
    var notes = [];
    var brent = extra(pack, "brent");
    var metal = extra(pack, "moexmm");
    var agro = extra(pack, "agro");
    var gold = extra(pack, "gldrub");
    if (filled(metal) < 60) metal = gold;
    var parts = [];
    var weights = [];
    if (filled(brent) >= 40) { parts.push(indexed(brent)); weights.push(state.wBrent == null ? 0.4 : state.wBrent); }
    else notes.push("Brent недоступен.");
    if (filled(metal) >= 40) { parts.push(indexed(metal)); weights.push(state.wMetal == null ? 0.4 : state.wMetal); }
    else notes.push("Металлы недоступны.");
    if (filled(agro) >= 40) { parts.push(indexed(agro)); weights.push(state.wAgro == null ? 0.2 : state.wAgro); }
    else notes.push("Агро-ряд недоступен, вес ушёл в остальные части CRB-прокси.");
    if (!parts.length) {
      var og = extra(pack, "moexog");
      notes.push("CRB-прокси пуст, взят MOEXOG.");
      return { values: og, notes: notes };
    }
    var sumW = weights.reduce(function (a, b) { return a + (b || 0); }, 0) || 1;
    var out = brent.map(function (_, i) {
      var acc = 0;
      var ok = true;
      parts.forEach(function (part, idx) {
        if (part[i] == null) ok = false;
        else acc += part[i] * ((weights[idx] || 0) / sumW);
      });
      return ok ? acc : null;
    });
    return { values: ffill(out), notes: notes };
  }

  function ratio(a, b) {
    return a.map(function (v, i) {
      if (v == null || b[i] == null || !b[i]) return null;
      return v / b[i];
    });
  }

  function seriesFresh(series) {
    // Оборванный ряд нельзя считать новым максимумом на последнем баре.
    var last = lastFinite(series);
    return !!(last && last.i >= series.length - 8);
  }

  function extraSeries(pack, ticker) {
    // Сначала запрошенный код, затем живой алиас Мосбиржи.
    var names = BNH_ALIASES[ticker] || [ticker];
    for (var i = 0; i < names.length; i++) {
      var series = extra(pack, String(names[i]).toLowerCase());
      if (filled(series) >= 80 && seriesFresh(series)) return { ticker: names[i], values: series };
    }
    return { ticker: ticker, values: extra(pack, String(ticker).toLowerCase()) };
  }

  function indexScore(series, i, window) {
    // +1 новый максимум окна, -1 новый минимум, иначе 0.
    if (series[i] == null || i < window - 1) return null;
    var hi = null;
    var lo = null;
    var n = 0;
    for (var j = i - window + 1; j <= i; j++) {
      if (series[j] == null) continue;
      n += 1;
      if (hi == null || series[j] > hi) hi = series[j];
      if (lo == null || series[j] < lo) lo = series[j];
    }
    if (n < window) return null;
    if (hi === lo) return 0;
    if (series[i] >= hi) return 1;
    if (series[i] <= lo) return -1;
    return 0;
  }

  function bondNetNewHigh(pack, dates) {
    var notes = [];
    var names = String(state.bnhBasket || BNH_DEFAULT).split(/[,\s]+/).filter(Boolean);
    var loaded = [];
    names.forEach(function (name) {
      var got = extraSeries(pack, name.toUpperCase());
      if (filled(got.values) < state.bnhWindow || !seriesFresh(got.values)) {
        notes.push(name.toUpperCase() + ": индекс недоступен, оборван или короче окна, пропущен.");
        return;
      }
      if (got.ticker !== name.toUpperCase()) {
        notes.push(name.toUpperCase() + ": на ISS ряда нет, взят " + got.ticker + ".");
      }
      loaded.push(got);
    });
    if (loaded.length < 2) {
      var rgbi = extra(pack, "rgbi");
      if (filled(rgbi) >= state.bnhWindow) {
        notes.push("Индексов облигаций мало, Bond Net New High падает на RGBI.");
        loaded = [{ ticker: "RGBI", values: rgbi }];
      }
    }
    var bnh = dates.map(function () { return null; });
    var highShare = dates.map(function () { return null; });
    var lowShare = dates.map(function () { return null; });
    for (var i = 0; i < dates.length; i++) {
      var sum = 0;
      var hiN = 0;
      var loN = 0;
      var n = 0;
      loaded.forEach(function (item) {
        var score = indexScore(item.values, i, state.bnhWindow);
        if (score == null) return;
        sum += score;
        n += 1;
        if (score > 0) hiN += 1;
        if (score < 0) loN += 1;
      });
      if (!n) continue;
      bnh[i] = (sum / n) * 100;
      highShare[i] = (hiN / n) * 100;
      lowShare[i] = (loN / n) * 100;
    }
    return {
      bnh: bnh,
      sma: sma(bnh, state.bnhSma),
      highShare: highShare,
      lowShare: lowShare,
      roc: bnh.map(function (v, i) {
        // Для осциллятора около нуля процентный ROC взрывается, поэтому нижняя панель
        // показывает изменение Bond Net New High за 52 сессии в пунктах.
        if (i < 52 || v == null || bnh[i - 52] == null) return null;
        return v - bnh[i - 52];
      }),
      loaded: loaded,
      wanted: names.length,
      notes: notes,
    };
  }

  function quantileOf(values, q) {
    var xs = [];
    (values || []).forEach(function (v) { if (v != null && Number.isFinite(v)) xs.push(v); });
    if (!xs.length) return null;
    xs.sort(function (a, b) { return a - b; });
    var i = Math.min(xs.length - 1, Math.max(0, Math.round((xs.length - 1) * q)));
    return xs[i];
  }

  function bnhZones(bnh) {
    if (state.bnhQuantile) {
      var lo = quantileOf(bnh, 0.2);
      var hi = quantileOf(bnh, 0.8);
      return { lo: lo == null ? state.bnhLo : lo, hi: hi == null ? state.bnhHi : hi };
    }
    return { lo: state.bnhLo == null ? -20 : state.bnhLo, hi: state.bnhHi == null ? 20 : state.bnhHi };
  }

  function bnhSignal(bnh, smooth, zones) {
    var last = lastFinite(bnh);
    if (!last || last.i < 2) return "нет сигнала";
    var prev = null;
    for (var i = last.i - 1; i >= 0; i--) {
      if (bnh[i] != null) { prev = { i: i, v: bnh[i] }; break; }
    }
    if (!prev) return "нет сигнала";
    var wasLow = false;
    var wasHigh = false;
    for (var k = Math.max(0, last.i - 15); k < last.i; k++) {
      if (bnh[k] != null && bnh[k] <= zones.lo) wasLow = true;
      if (bnh[k] != null && bnh[k] >= zones.hi) wasHigh = true;
    }
    var smaNow = smooth[last.i];
    var smaPrev = smooth[prev.i];
    var crossUp = smaNow != null && smaPrev != null && prev.v <= smaPrev && last.v > smaNow;
    var crossDown = smaNow != null && smaPrev != null && prev.v >= smaPrev && last.v < smaNow;
    if (wasLow && last.v > prev.v && crossUp) return "разворот вверх из -20 (покупка)";
    if (wasHigh && last.v < prev.v && crossDown) return "разворот вниз из +20";
    return "нет сигнала";
  }

  function bnhZoneLabel(value, zones) {
    if (value == null) return "нет данных";
    if (value <= zones.lo) return "перепроданность";
    if (value >= zones.hi) return "перекупленность";
    return "нейтрально";
  }

  function rdPairName(raw) {
    var text = String(raw || "").toUpperCase().replace(/\s+/g, "");
    if (text.indexOf("/") < 0 && text.slice(-3) === "RUB") text = text.slice(0, -3) + "/RUB";
    return text;
  }

  function rdAbove(series, avg, i) {
    if (series[i] == null || avg[i] == null) return null;
    return series[i] > avg[i] ? 1 : 0;
  }

  function rubleDiffusion(pack, dates) {
    var notes = [];
    var names = String(state.rdBasket || "").split(",").map(rdPairName).filter(Boolean);
    if (!names.length) names = ["CNY/RUB", "USD/RUB"];
    var loaded = [];
    names.forEach(function (name) {
      if (!state.rdBack && !RD_CORE[name]) return;
      var key = RD_KEYS[name];
      if (!key) {
        notes.push(name + ": пара не входит в загруженную корзину, пропущена.");
        return;
      }
      var series = extra(pack, key);
      if (filled(series) < state.rdSma) {
        notes.push(name + ": пара недоступна, пропущена.");
        return;
      }
      loaded.push({ name: name, key: key, values: series, sma: sma(series, state.rdSma) });
    });
    if (filled(extra(pack, "cnyrub")) < state.rdSma) notes.push("CNY/RUB недоступен.");
    if (filled(extra(pack, "usdrub")) < state.rdSma) notes.push("USD/RUB недоступен.");
    if (loaded.length < 2) notes.push("Для Ruble Diffusion нужно минимум две пары, использованы доступные.");
    var diffusion = dates.map(function () { return null; });
    for (var i = 0; i < dates.length; i++) {
      var up = 0;
      var n = 0;
      loaded.forEach(function (pair) {
        var flag = rdAbove(pair.values, pair.sma, i);
        if (flag == null) return;
        up += flag;
        n += 1;
      });
      if (n) diffusion[i] = (up / n) * 100;
    }
    return {
      pairs: loaded,
      diffusion: diffusion,
      sma: sma(diffusion, state.rdSmooth),
      wanted: state.rdBack ? names.length : names.filter(function (name) { return RD_CORE[name]; }).length,
      notes: notes,
    };
  }

  function rdSignal(diff) {
    var last = lastFinite(diff);
    if (!last || last.i < 1) return "нет сигнала";
    var prev = null;
    for (var i = last.i - 1; i >= 0; i--) {
      if (diff[i] != null) { prev = { i: i, v: diff[i] }; break; }
    }
    if (!prev) return "нет сигнала";
    // Разворот только с предыдущего бара внутри зоны: выход из <20 вверх или из >80 вниз.
    if (prev.v < state.rdLo && last.v > prev.v) return "разворот вверх";
    if (prev.v > state.rdHi && last.v < prev.v) return "разворот вниз";
    return "нет сигнала";
  }

  function rdZone(value) {
    if (value == null) return "нет данных";
    if (value < state.rdLo) return "перепроданность";
    if (value > state.rdHi) return "перекупленность";
    return "нейтрально";
  }

  function rdSide(pair) {
    if (!pair) return null;
    var last = lastFinite(pair.values);
    if (!last || pair.sma[last.i] == null) return null;
    return pair.values[last.i] > pair.sma[last.i];
  }

  function bnhMeaning(bnh, smooth) {
    var last = lastFinite(bnh);
    var avg = lastFinite(smooth);
    if (!last) return "Что это значит: данных мало, вывод по широте облигаций не строится.";
    var improving = avg ? last.v >= avg.v : last.v >= 0;
    if (improving) {
      return "Что это значит: широта облигаций улучшается → давление на ставки вниз → для акций благоприятно.";
    }
    return "Что это значит: широта облигаций ухудшается → давление на ставки вверх → для акций неблагоприятно.";
  }

  function breakoutLabel(close, kst) {
    var last = lastFinite(close);
    var k = lastFinite(kst);
    if (!last || last.i < state.lookback) return "пробой: мало данных";
    var prior = null;
    for (var i = last.i - state.lookback; i < last.i; i++) {
      if (close[i] != null && (prior == null || close[i] > prior)) prior = close[i];
    }
    var broke = prior != null && last.v > prior;
    var kstUp = k && k.v > 0;
    if (broke && kstUp) return "пробой уровня и KST > 0";
    if (broke) return "пробой есть, KST не подтверждает";
    return "пробоя нет";
  }

  function bottomFisherStep(pack, dates) {
    // Та же шкала, что на шаге 8: много зимних бумаг даёт отрицательное значение.
    var basket = ((pack.inputs || {}).basket) || {};
    var names = pack.bf_basket || pack.basket || Object.keys(basket);
    var spring = dates.map(function () { return 0; });
    var winter = dates.map(function () { return 0; });
    var total = dates.map(function () { return 0; });
    names.forEach(function (ticker) {
      var series = ffill(basket[ticker] || []);
      if (filled(series) < 60) return;
      var packK = kstOf(series);
      for (var i = 1; i < dates.length; i++) {
        if (packK.kst[i] == null || packK.signal[i] == null || packK.kst[i - 1] == null) continue;
        total[i] += 1;
        if (packK.kst[i] > packK.signal[i] && packK.kst[i] > packK.kst[i - 1]) spring[i] += 1;
        if (packK.kst[i] < packK.signal[i] && packK.kst[i] < packK.kst[i - 1]) winter[i] += 1;
      }
    });
    var fisher = total.map(function (n, i) {
      return n ? -((winter[i] - spring[i]) / n) * 100 : null;
    });
    return { fisher: fisher, sma: sma(fisher, 10) };
  }

  var FOOD_BOOK = [
    { key: "gche", ticker: "GCHE", role: "мясо", group: "producers" },
    { key: "aqua", ticker: "AQUA", role: "рыба", group: "producers" },
    { key: "nkhp", ticker: "NKHP", role: "зерно и мука", group: "producers" },
    { key: "ragr", ticker: "RAGR", role: "агрохолдинг", group: "producers" },
    { key: "mgnt", ticker: "MGNT", role: "бакалея", group: "grocery" },
    { key: "lent", ticker: "LENT", role: "бакалея", group: "grocery" },
    { key: "x5", ticker: "X5", role: "бакалея", group: "grocery" },
    { key: "belu", ticker: "BELU", role: "напитки", group: "grocery" },
  ];
  var SUMMER_KEYS = ["moexog", "moexmm", "moexfn", "moextn", "moexch"];
  var WINTER_KEYS = ["moexcn", "moexeu", "moexre", "moexit"];
  var STAGE_TEXT = {
    I: "Стадия I: растут только облигации. Это раннее восстановление, акции и сырьё ещё слабые.",
    II: "Стадия II: облигации и акции растут, сырьё ещё слабое. Классическое начало бычьего рынка акций.",
    III: "Стадия III: растут облигации, акции и сырьё. Широкий рост, инфляционный импульс уже включился.",
    IV: "Стадия IV: акции и сырьё растут, облигации слабые. Поздний цикл, ставки обычно уже давят.",
    V: "Стадия V: растёт только сырьё. Акции и облигации слабые, инфляционный шок без поддержки роста.",
    VI: "Стадия VI: слабые облигации, акции и сырьё. Общий спад, защита важнее поиска лидеров.",
    VII: "Стадия VII: растут только акции. Узкий рост без облигаций и сырья, цикл ещё не подтверждён широко.",
    VIII: "Стадия VIII: акции слабые, облигации и сырьё растут. Редкий смешанный режим, акции не подтверждают остальные рынки.",
  };

  function meaning(text) {
    return '<p class="pring-meaning"><b>Что это.</b> ' + escapeHtml(text) + "</p>";
  }

  function kstWith(close, rocN, smaN, signalN) {
    var kst = new Array(close.length).fill(0);
    var ready = new Array(close.length).fill(true);
    rocN.forEach(function (n, idx) {
      var part = sma(roc(close, n), smaN[idx] || 10);
      for (var i = 0; i < close.length; i++) {
        if (part[i] == null) ready[i] = false;
        else kst[i] += part[i] * (idx + 1);
      }
    });
    for (var i = 0; i < kst.length; i++) if (!ready[i]) kst[i] = null;
    return { kst: kst, signal: sma(kst, signalN) };
  }

  function kstLong(close) {
    var n = filled(close);
    if (n >= 650) {
      return kstWith(close, [189, 252, 378, 504], [126, 126, 126, 189], 189);
    }
    if (n >= 400) {
      return kstWith(close, [126, 168, 252, 336], [84, 84, 84, 126], 84);
    }
    if (n >= 260) {
      return kstWith(close, [63, 84, 126, 168], [42, 42, 42, 63], 42);
    }
    return kstWith(close, [189, 252, 378, 504], [126, 126, 126, 189], 189);
  }

  function kstMid(close) {
    // Промежуточный KST фондовой панели: ROC 10/13/15/20.
    return kstWith(close, [10, 13, 15, 20], [10, 13, 15, 20], 9);
  }

  function aboveMaFlag(values, window) {
    var avg = sma(values, window);
    return values.map(function (v, i) {
      if (v == null || avg[i] == null) return null;
      return v > avg[i] ? 1 : 0;
    });
  }

  function rocFlag(values, window) {
    var out = new Array(values.length).fill(null);
    for (var i = window; i < values.length; i++) {
      if (values[i] != null && values[i - window]) out[i] = values[i] > values[i - window] ? 1 : 0;
    }
    return out;
  }

  function cycleStageOf(bondUp, stockUp, commUp) {
    if (bondUp == null || stockUp == null || commUp == null) return null;
    var key = (bondUp ? "1" : "0") + (stockUp ? "1" : "0") + (commUp ? "1" : "0");
    return { "100": "I", "110": "II", "111": "III", "011": "IV", "001": "V", "000": "VI", "010": "VII", "101": "VIII" }[key] || null;
  }

  function stagePack(pack) {
    var bonds = extra(pack, "rgbitr");
    if (filled(bonds) < 260) bonds = extra(pack, "rgbi");
    var stocks = ffill(((pack.inputs || {}).imoex) || []);
    var comm = crbSeries(pack).values;
    var b = aboveMaFlag(bonds, 252);
    var s = aboveMaFlag(stocks, 252);
    var c = aboveMaFlag(comm, 252);
    var stages = stocks.map(function (_, i) {
      if (b[i] == null || s[i] == null || c[i] == null) return null;
      return cycleStageOf(b[i] === 1, s[i] === 1, c[i] === 1);
    });
    var last = null;
    for (var i = stages.length - 1; i >= 0; i--) {
      if (stages[i]) { last = { i: i, v: stages[i] }; break; }
    }
    return { bonds: bonds, stocks: stocks, comm: comm, stages: stages, last: last, b: b, s: s, c: c };
  }

  function rfWeights(pack, side, names) {
    var fitted = (((pack || {}).cycle_rf || {})[side] || {}).weights || {};
    var out = {};
    var missing = false;
    names.forEach(function (name) {
      if (fitted[name] == null) missing = true;
      out[name] = fitted[name] == null ? 1 / names.length : Number(fitted[name]);
    });
    if (missing) names.forEach(function (name) { out[name] = 1 / names.length; });
    return out;
  }

  function weightedScore(flags, weights) {
    var n = 0;
    flags[Object.keys(flags)[0]].forEach(function () { n += 1; });
    var out = new Array(n).fill(null);
    for (var i = 0; i < n; i++) {
      var acc = 0;
      var mass = 0;
      Object.keys(weights).forEach(function (name) {
        var flag = flags[name] ? flags[name][i] : null;
        if (flag == null) return;
        acc += flag * weights[name];
        mass += weights[name];
      });
      if (mass) out[i] = (acc / mass) * 100;
    }
    return out;
  }

  function barometerPack(pack) {
    var imoex = ffill(((pack.inputs || {}).imoex) || []);
    var mcftr = extra(pack, "mcftr");
    if (filled(mcftr) < 260) mcftr = imoex;
    var bonds = extra(pack, "rgbitr");
    if (filled(bonds) < 260) bonds = extra(pack, "rgbi");
    var comm = crbSeries(pack).values;
    var cash = ffill((((pack.inputs || {}).rates || {}).ruonia) || []);
    var cashAvg = sma(cash, 252);
    var vsCash = mcftr.map(function (v, i) {
      if (i < 252 || v == null || !mcftr[i - 252] || cashAvg[i] == null) return null;
      return (v / mcftr[i - 252] - 1) > (cashAvg[i] / 100) ? 1 : 0;
    });
    var rateFall = cash.map(function (v, i) {
      if (v == null || cashAvg[i] == null) return null;
      return v < cashAvg[i] ? 1 : 0;
    });
    var stockFlags = {
      trend: aboveMaFlag(imoex, 252),
      momentum: rocFlag(imoex, 252),
      vs_cash: vsCash,
      rate: rateFall,
      vs_bonds: aboveMaFlag(ratio(imoex, bonds), 252),
      vs_commodities: aboveMaFlag(ratio(imoex, comm), 252),
    };
    var bondFlags = {
      trend: aboveMaFlag(bonds, 252),
      momentum: rocFlag(bonds, 252),
      vs_stocks: aboveMaFlag(ratio(bonds, imoex), 252),
      vs_commodities: aboveMaFlag(ratio(bonds, comm), 252),
    };
    var inflFlags = {
      trend: aboveMaFlag(comm, 252),
      momentum: rocFlag(comm, 252),
      vs_stocks: aboveMaFlag(ratio(comm, imoex), 252),
      vs_bonds: aboveMaFlag(ratio(comm, bonds), 252),
    };
    var stockW = rfWeights(pack, "stock", Object.keys(stockFlags));
    var bondW = rfWeights(pack, "bond", Object.keys(bondFlags));
    var inflW = rfWeights(pack, "inflation", Object.keys(inflFlags));
    var stock = weightedScore(stockFlags, stockW);
    var bond = sma(weightedScore(bondFlags, bondW), 42);
    var infl = sma(weightedScore(inflFlags, inflW), 42);
    return {
      stock: stock, bond: bond, infl: infl,
      stockW: stockW, bondW: bondW, inflW: inflW,
      stockFlags: stockFlags, bondFlags: bondFlags, inflFlags: inflFlags,
    };
  }

  function foodProxy(pack, group) {
    var parts = [];
    FOOD_BOOK.forEach(function (item) {
      if (group && item.group !== group) return;
      var series = extra(pack, item.key);
      if (item.key === "ragr" && filled(series) < 80) series = extra(pack, "agroeq");
      if (item.key === "x5" && filled(series) < 80) series = extra(pack, "five");
      if (filled(series) >= 40) parts.push(series);
    });
    if (!parts.length) return [];
    var n = parts[0].length;
    var out = new Array(n).fill(null);
    var level = 100;
    var started = false;
    for (var i = 0; i < n; i++) {
      var live = [];
      parts.forEach(function (series) {
        if (series[i] != null) live.push(series[i]);
      });
      if (!started) {
        if (live.length) {
          started = true;
          out[i] = level;
        }
        continue;
      }
      var rets = [];
      parts.forEach(function (series) {
        if (series[i] != null && series[i - 1]) rets.push(series[i] / series[i - 1] - 1);
      });
      if (rets.length) {
        var avg = rets.reduce(function (a, b) { return a + b; }, 0) / rets.length;
        level *= 1 + avg;
      }
      out[i] = level;
    }
    return out;
  }

  function foodNamesUsed(pack) {
    return FOOD_BOOK.filter(function (item) {
      var series = extra(pack, item.key);
      if (item.key === "ragr" && filled(series) < 80) series = extra(pack, "agroeq");
      if (item.key === "x5" && filled(series) < 80) series = extra(pack, "five");
      return filled(series) >= 40;
    });
  }

  function sectorBreadth(pack, keys) {
    var flags = keys.map(function (key) {
      var series = extra(pack, key);
      var n = filled(series);
      if (n < 260) return null;
      var kst = kstLong(series);
      return kst.kst.map(function (v, i) {
        if (v == null || kst.signal[i] == null) return null;
        return v > kst.signal[i] ? 1 : 0;
      });
    }).filter(Boolean);
    if (!flags.length) return [];
    return flags[0].map(function (_, i) {
      var up = 0;
      var n = 0;
      flags.forEach(function (flag) {
        if (flag[i] == null) return;
        n += 1;
        if (flag[i] === 1) up += 1;
      });
      return n ? (up / n) * 100 : null;
    });
  }

  function cashReturn(cash, bars) {
    var out = new Array(cash.length).fill(null);
    for (var i = bars; i < cash.length; i++) {
      var acc = 1;
      var n = 0;
      for (var j = i - bars + 1; j <= i; j++) {
        if (cash[j] == null) continue;
        acc *= 1 + cash[j] / 100 / 252;
        n += 1;
      }
      if (n >= bars * 0.8) out[i] = (acc - 1) * 100;
    }
    return out;
  }

  function renderStep(pack, root) {
    var dates = datesOf(pack);
    var meta = stepMeta(state.step);
    var notes = (pack.step_notes || []).filter(function (note) {
      var text = String(note || "");
      if (state.step === "3") return /USD\/RUB|CNY\/RUB|EUR\/RUB/i.test(text);
      if (state.step === "4") return /Золото|Серебро|золот|серебр|XAU|XAG/.test(text);
      if (state.step === "5") return /Brent|CRB|Агро|металл/i.test(text);
      if (state.step === "5c") {
        return /Food|пшен|GCHE|AQUA|NKHP|RAGR|MGNT|LENT|X5|BELU|склеен/i.test(text);
      }
      if (state.step === "6b") return /кредит|RUCB/i.test(text);
      if (state.step === "7b") return /сектор|калибр|MOEXOG|MOEXCN/i.test(text);
      if (state.step === "1c" || state.step === "1g" || state.step === "5b" || state.step === "7c") {
        return /калибр|MCFTR/i.test(text);
      }
      return false;
    });
    var html =
      '<div class="pring-step-export-root" data-step="' +
      escapeHtml(state.step) +
      '">';
    html += '<p class="pring-question">' + escapeHtml(meta.question || "") + "</p>";
    var jobs = [];

    if (state.step === "1") {
      var lei = leiPack();
      var leiValues = alignLei(lei, dates);
      var key = extra(pack, "kbd10y");
      var spread = extra(pack, "kbdspread");
      var rate = ffill((((pack.inputs || {}).rates || {}).key) || []);
      var lastLei = lei.last || lastFinite(leiValues);
      html += controlsHtml(commonInputs());
      html += meaning("LEI — опережающий ряд экономики. Он смотрит вперёд относительно ВВП и прибыли. Если LEI растёт за 6 месяцев и его KST выше нуля и выше Signal, макрофон для рисковых активов благоприятный. Если LEI ниже своей средней и KST ниже Signal, опережающий фон слабый.");
      html += '<div class="pring-step-summary" id="pringLeiSummary">' +
        card("LEI", fmt(lastLei && (lastLei.value != null ? lastLei.value : lastLei.v), 2)) +
        card("1m", fmt(lei.change1m, 2) + "%") +
        card("6m", fmt(lei.change6m, 2) + "%") +
        card("Ставка ЦБ", fmt(lastFinite(rate) && lastFinite(rate).v, 2)) +
        card("Спред КБД", fmt(lastFinite(spread) && lastFinite(spread).v, 2)) +
        card("КБД 10Y", fmt(lastFinite(key) && lastFinite(key).v, 2)) +
        card("Режим", murphyRegime(lei) + " · " + tacticRegime(pack)) +
        "</div>";
      if (lei.error) notes.push(lei.error);
      if (filled(leiValues) < 40) notes.push("Ряд LEI короткий: проверьте Макро-Радар.");
      html += warn(notes);
      var leiChart = plotCard("LEI и его моментум");
      var leiAvg = sma(leiValues, state.sma);
      var leiKst = kstOf(leiValues);
      html += leiChart.html;
      html += reading(
        "LEI " + fmt(lastLei && (lastLei.value != null ? lastLei.value : lastLei.v), 2) +
          ", за месяц " + fmt(lei.change1m, 2) + "%, за 6 месяцев " + fmt(lei.change6m, 2) +
          "%. Ряд " + sideOf(leiValues, leiAvg) + ". " + kstSide(leiKst) + ".",
        "Рост LEI за 6 месяцев и KST выше нуля и выше Signal.",
        "LEI ниже своей средней и KST ниже Signal.",
        lei.change6m > 0 && kstAgrees(leiKst, true)
          ? "Опережающий фон благоприятный: LEI растёт за 6 месяцев, KST подтверждает."
          : (sideOf(leiValues, leiAvg) === "ниже своей средней" && kstAgrees(leiKst, false)
            ? "Опережающий фон неблагоприятный: LEI ниже средней, KST не подтверждает рост."
            : "Опережающий фон смешанный: LEI и KST ещё не смотрят в одну сторону."),
        {
          numbers: "Ставка ЦБ " + fmt(lastFinite(rate) && lastFinite(rate).v, 2) +
            ", КБД 10Y " + fmt(lastFinite(key) && lastFinite(key).v, 2) +
            ", спред КБД " + fmt(lastFinite(spread) && lastFinite(spread).v, 2) +
            ". " + kstExplain("KST LEI", leiKst, "опережающего ряда"),
          meaning: lei.change6m > 0 && kstAgrees(leiKst, true)
            ? "Экономика по опережающим данным ещё набирает ход. Для акций это попутный ветер, не вход сам по себе."
            : (sideOf(leiValues, leiAvg) === "ниже своей средней" && kstAgrees(leiKst, false)
              ? "Опережающий ряд слабеет. Цикл чаще сначала бьёт по акциям, облигации и кэш смотрятся спокойнее."
              : "Месячный ход, полугодовой ход и KST ещё спорят. Ждать, пока LEI и KST совпадут."),
          cycle: "Шаг 1 задаёт макрофон. Дальше ставки, валюта, сырьё и ширина рынка либо подтверждают этот фон, либо спорят с ним.",
        }
      );
      jobs.push(function () {
        drawPlot(leiChart.id, [
          { title: "LEI", traces: [
            trace("LEI", dates, leiValues, "#1a2744", 1.4),
            trace("SMA " + state.sma, dates, leiAvg, "#b89856", 1.1, "dot"),
          ] },
          {
            title: "KST",
            traces: kstPanelTraces("LEI", dates, leiKst.kst, leiKst.signal, "#1a2744"),
            hlines: [0],
          },
        ]);
      });
    }

    if (state.step === "2") {
      var ruonia = ffill((((pack.inputs || {}).rates || {}).ruonia) || []);
      var keyRate = ffill((((pack.inputs || {}).rates || {}).key) || []);
      var ofz = extra(pack, "ofz10y");
      if (filled(ofz) < 40) {
        ofz = extra(pack, "kbd10y");
        notes.push("Доходность ОФЗ 10Y взята из кривой КБД.");
      }
      html += controlsHtml(commonInputs());
      html += meaning("Шаг ставок смотрит доходность ОФЗ и её моментум. Когда доходность ниже своей средней и моментум ниже нуля, деньги дешевеют — фон для акций мягче. Когда доходность выше средней и моментум выше нуля, ставки давят на оценку акций.");
      [["RUONIA", ruonia], ["Ключевая ставка ЦБ", keyRate], ["Доходность ОФЗ", ofz]].forEach(function (pair) {
        if (filled(pair[1]) < 30) notes.push(pair[0] + ": ряда нет.");
      });
      html += warn(notes);
      var rateChart = plotCard("Ставки и Bond Yield Momentum");
      var ofzMom = roc(ofz, state.roc);
      var lastOfz = lastFinite(ofz);
      var lastMom = lastFinite(ofzMom);
      html += rateChart.html;
      html += reading(
        "Доходность ОФЗ " + fmt(lastOfz && lastOfz.v, 2) +
          ", изменение за " + state.roc + " сессий " + fmt(lastMom && lastMom.v, 2) + "%.",
        "Доходность ниже своей средней и моментум доходности ниже нуля.",
        "Доходность выше своей средней и моментум доходности выше нуля.",
        lastOfz && sma(ofz, state.sma)[lastOfz.i] != null && lastOfz.v < sma(ofz, state.sma)[lastOfz.i] && lastMom && lastMom.v < 0
          ? "Ставки помогают акциям: доходность ОФЗ ниже средней, моментум доходности отрицательный."
          : (lastOfz && sma(ofz, state.sma)[lastOfz.i] != null && lastOfz.v > sma(ofz, state.sma)[lastOfz.i] && lastMom && lastMom.v > 0
            ? "Ставки давят на акции: доходность ОФЗ выше средней, моментум доходности положительный."
            : "Ставки не дают однозначного фона: доходность и её моментум расходятся."),
        {
          numbers: "RUONIA " + fmt(lastFinite(ruonia) && lastFinite(ruonia).v, 2) +
            ", ключевая ставка " + fmt(lastFinite(keyRate) && lastFinite(keyRate).v, 2) +
            ", ОФЗ " + sideOf(ofz, sma(ofz, state.sma)) + ".",
          meaning: lastOfz && sma(ofz, state.sma)[lastOfz.i] != null && lastOfz.v < sma(ofz, state.sma)[lastOfz.i] && lastMom && lastMom.v < 0
            ? "Доходность снижается. Облигации уже могли отыграть смягчение, акции получают более дешёвые деньги."
            : (lastOfz && sma(ofz, state.sma)[lastOfz.i] != null && lastOfz.v > sma(ofz, state.sma)[lastOfz.i] && lastMom && lastMom.v > 0
              ? "Доходность растёт. Для акций это встречный ветер: ставка дисконта выше, облигации тоже под давлением цены."
              : "Уровень доходности и её скорость ещё не совпали. Ставочный фон переходный."),
          cycle: "В цикле Принга облигации обычно разворачиваются раньше акций. Падение доходности часто опережает рост IMOEX.",
        }
      );
      jobs.push(function () {
        drawPlot(rateChart.id, [
          { title: "Ставки, %", traces: [
            trace("RUONIA", dates, ruonia, "#1a2744", 1.25),
            trace("Ключевая ставка", dates, keyRate, "#8c2f2f", 1.15),
            trace("Доходность ОФЗ", dates, ofz, "#1565c0", 1.35),
            trace("SMA ОФЗ " + state.sma, dates, sma(ofz, state.sma), "#b89856", 1.05, "dot"),
          ] },
          { title: "Bond Yield Momentum", traces: [
            trace("ROC доходности", dates, ofzMom, "#1a3f66", 1.2),
          ], hlines: [0] },
        ]);
      });
    }

    if (state.step === "2b") {
      (pack.bnh_notes || []).forEach(function (note) {
        if (notes.indexOf(note) < 0) notes.push(note);
      });
      var packBnh = bondNetNewHigh(pack, dates);
      packBnh.notes.forEach(function (note) {
        if (notes.indexOf(note) < 0) notes.push(note);
      });
      var zones = bnhZones(packBnh.bnh);
      var lastBnh = lastFinite(packBnh.bnh);
      var lastSma = lastFinite(packBnh.sma);
      var zoneName = bnhZoneLabel(lastBnh && lastBnh.v, zones);
      var signal = bnhSignal(packBnh.bnh, packBnh.sma, zones);
      var benchKey = state.bnhBench === "ruabitr" ? "ruabitr" : "rgbi";
      var bench = extra(pack, benchKey);
      if (filled(bench) < 40) {
        bench = extra(pack, "rgbi");
        notes.push("Бенчмарк недоступен, показан RGBI.");
      }
      html += controlsHtml(
        '<label>Корзина<input id="pringBnhBasket" type="text" value="' + escapeHtml(state.bnhBasket) + '"></label>' +
        '<label>Окно, сессий<input id="pringBnhWindow" type="number" min="20" value="' + state.bnhWindow + '"></label>' +
        '<label>SMA<input id="pringBnhSma" type="number" min="2" value="' + state.bnhSma + '"></label>' +
        '<label>Зона +<input id="pringBnhHi" type="number" step="1" value="' + state.bnhHi + '"></label>' +
        '<label>Зона -<input id="pringBnhLo" type="number" step="1" value="' + state.bnhLo + '"></label>' +
        '<label>Бенчмарк<select id="pringBnhBench"><option value="rgbi"' + (state.bnhBench === "rgbi" ? " selected" : "") +
        '>RGBI</option><option value="ruabitr"' + (state.bnhBench === "ruabitr" ? " selected" : "") + '>RUABITR</option></select></label>' +
        '<label>SMA бенчмарка<input id="pringBnhBenchSma" type="number" min="2" value="' + state.bnhBenchSma + '"></label>' +
        '<label><input id="pringBnhQuantile" type="checkbox"' + (state.bnhQuantile ? " checked" : "") + '> Зоны по квантилям</label>' +
        '<label><input id="pringBnhBottom" type="checkbox"' + (state.bnhBottom ? " checked" : "") + '> Нижняя панель</label>'
      );
      html += meaning("Bond Net New High считает, сколько облигационных индексов обновляют максимум минус сколько обновляют минимум. Выход вверх из нижней зоны при цене выше средней — широта облигаций оживает. Уход вниз из верхней зоны — широта облигаций слабеет.");
      html += warn(notes);
      var bnhChart = plotCard("Bond Net New High (РФ)", "pringBnhPlot");
      html += bnhChart.html;
      html += reading(
        "Bond Net New High " + fmt(lastBnh && lastBnh.v, 1) + ", зона: " + zoneName + ". Сигнал: " + signal + ".",
        "Индикатор выходит вверх из нижней зоны, а цена облигаций держится выше своей средней.",
        "Индикатор уходит вниз из верхней зоны, а цена облигаций остаётся ниже своей средней.",
        bnhMeaning(packBnh.bnh, packBnh.sma).replace("Что это значит: ", ""),
        {
          numbers: "SMA(" + state.bnhSma + ") " + fmt(lastSma && lastSma.v, 1) +
            ", загружено индексов " + packBnh.loaded.length + " из " + packBnh.wanted + ".",
          meaning: "Плюс значит, что новых максимумов больше, чем минимумов: облигационная корзина расширяется вверх. Минус — корзина сыплется. Крайние зоны важнее середины: сигнал сильнее на выходе из края.",
          cycle: "Оживление широты ОФЗ часто бывает ранней стадией цикла, ещё до устойчивого роста акций.",
        }
      );
      html += '<div class="pring-bnh-summary">'
        "<p>Bond Net New High: " + fmt(lastBnh && lastBnh.v, 1) +
        ", SMA(" + state.bnhSma + "): " + fmt(lastSma && lastSma.v, 1) +
        ", зона: " + zoneName + ".</p>" +
        "<p>Сигнал: " + escapeHtml(signal) + ".</p>" +
        "<p>" + escapeHtml(bnhMeaning(packBnh.bnh, packBnh.sma)) + "</p>" +
        "<p>Дата последнего бара: " + escapeHtml(dates[dates.length - 1] || "—") +
        ". Загружено индексов: " + packBnh.loaded.length + " из " + packBnh.wanted + ".</p>" +
        "</div>";
      jobs.push(function () {
        var panels = [
          {
            title: benchKey.toUpperCase(),
            traces: [
              trace(benchKey.toUpperCase(), dates, bench, "#1a2744", 1.15),
              trace("SMA " + state.bnhBenchSma, dates, sma(bench, state.bnhBenchSma), "#b89856", 1, "dot"),
            ],
          },
          {
            title: "Bond Net New High",
            traces: [
              trace("Bond Net New High", dates, packBnh.bnh, "#1565c0", 1.2),
              trace("SMA " + state.bnhSma, dates, packBnh.sma, "#1a2744", 1, "dot"),
            ],
            hlines: [0],
            shapes: [
              { type: "rect", xref: "paper", x0: 0, x1: 1, y0: zones.hi, y1: 100, fillcolor: "rgba(140,47,47,0.12)", line: { width: 0 } },
              { type: "rect", xref: "paper", x0: 0, x1: 1, y0: -100, y1: zones.lo, fillcolor: "rgba(30,122,70,0.12)", line: { width: 0 } },
            ],
          },
        ];
        if (state.bnhBottom) {
          panels.push({
            title: "Компоненты / изменение за 52",
            traces: [
              trace("Доля новых максимумов", dates, packBnh.highShare, "#1e7a46", 1.1),
              trace("Доля новых минимумов", dates, packBnh.lowShare, "#8c2f2f", 1.1),
              trace("Изменение за 52", dates, packBnh.roc, "#1a3f66", 1.05, "dot"),
            ],
            hlines: [0],
          });
        }
        drawPlot(bnhChart.id, panels);
      });
    }

    if (state.step === "3") {
      var usd = extra(pack, state.fxUsd === "usdrub" ? "usdrub" : state.fxUsd);
      var cny = extra(pack, "cnyrub");
      var eur = extra(pack, "eurrub");
      if (filled(cny) < 40) {
        notes.push("CNY/RUB недоступен, показан запасной ряд.");
        cny = filled(eur) >= 40 ? eur : usd;
      }
      if (filled(usd) < 40) notes.push("USD/RUB недоступен.");
      var usdLast = pctChange(usd, 21);
      var trend = usdLast == null ? "нет данных" : (usdLast > 0.4 ? "рубль слабеет" : (usdLast < -0.4 ? "рубль крепнет" : "рубль без явного тренда"));
      var risk = usdLast == null ? "нет данных" : (usdLast > 0.4 ? "Risk-Off" : (usdLast < -0.4 ? "Risk-On" : "нейтрально"));
      html += controlsHtml(
        commonInputs() +
        '<label>USD ряд<input id="pringStepUsd" type="text" value="' + escapeHtml(state.fxUsd) + '"></label>' +
        '<label>CNY ряд<input id="pringStepCny" type="text" value="' + escapeHtml(state.fxCny) + '"></label>'
      );
      html += meaning("Шаг валют смотрит CNY/RUB и USD/RUB. Рост пары значит ослабление рубля. Если обе пары выше своих средних и оба KST выше нуля и выше Signal, рубль слабеет широко. Для рублёвой цены сырья и экспортёров такой фон мягче.");
      html += '<div class="pring-step-summary">' + card("Тренд рубля", trend) + card("Валютный режим", risk) + "</div>";
      html += warn(notes);
      var fxChart = plotCard("CNY/RUB и USD/RUB, база 100");
      var cnyAvg = sma(cny, state.sma);
      var usdAvg = sma(usd, state.sma);
      var cnyKst = kstOf(cny);
      var usdKst = kstOf(usd);
      var cnyUp = sideOf(cny, cnyAvg) === "выше своей средней";
      var usdUpFx = sideOf(usd, usdAvg) === "выше своей средней";
      html += fxChart.html;
      html += reading(
        "За 21 сессию USD/RUB изменился на " + fmt(usdLast, 2) + "%. " + trend + ". CNY/RUB " + sideOf(cny, cnyAvg) + ", " + kstSide(cnyKst) + ". USD/RUB " + sideOf(usd, usdAvg) + ", " + kstSide(usdKst) + ".",
        "Обе пары выше своих средних, и KST обеих пар выше нуля и выше Signal: рубль слабеет сразу к юаню и к доллару.",
        "Пары расходятся или обе уходят ниже своих средних, а KST не подтверждает ослабление рубля.",
        cnyUp && usdUpFx && kstAgrees(cnyKst, true) && kstAgrees(usdKst, true)
          ? "Рубль слабеет к юаню и к доллару, KST подтверждает. Для рублёвого сырья и экспортёров фон мягче."
          : (!cnyUp && !usdUpFx && kstAgrees(cnyKst, false) && kstAgrees(usdKst, false)
            ? "Рубль крепнет к юаню и к доллару, KST подтверждает. Для рублёвого сырья фон жёстче."
            : "Валютный сигнал смешанный: CNY/RUB и USD/RUB или их KST расходятся."),
        {
          numbers: kstExplain("CNY/RUB", cnyKst, "пары") + " " + kstExplain("USD/RUB", usdKst, "пары"),
          meaning: cnyUp && usdUpFx && kstAgrees(cnyKst, true) && kstAgrees(usdKst, true)
            ? "Ослабление рубля подтверждено и ценой, и импульсом. Рублёвые цены сырья и экспортная выручка получают поддержку."
            : (!cnyUp && !usdUpFx && kstAgrees(cnyKst, false) && kstAgrees(usdKst, false)
              ? "Укрепление рубля подтверждено. Импорт дешевеет, рублёвая цена сырья слабее."
              : "Юань и доллар или их KST ещё не смотрят в одну сторону. Валютный фон не даёт чистого вывода."),
          cycle: "Слабый рубль часто сопровождает сырьевую и инфляционную фазу. Крепкий рубль чаще совпадает с более спокойным внутренним фоном.",
        }
      );
      jobs.push(function () {
        drawPlot(fxChart.id, [
          { title: "База 100", traces: [
            trace("CNY/RUB", dates, indexedTogether(cny, cny), "#0b57d0", 1.6),
            trace("SMA CNY", dates, indexedTogether(cnyAvg, cny), "#d97706", 1.05, "dot"),
            trace("USD/RUB", dates, indexedTogether(usd, usd), "#1a2744", 1.2, "dot"),
            trace("SMA USD", dates, indexedTogether(usdAvg, usd), "#b89856", 1, "dot"),
          ] },
          { title: "KST валют", traces: [
            trace("KST CNY/RUB", dates, cnyKst.kst, "#0b57d0", 1.25),
            trace("Signal CNY", dates, cnyKst.signal, "#d97706", 1, "dot"),
            trace("KST USD/RUB", dates, usdKst.kst, "#1a2744", 1.15),
            trace("Signal USD", dates, usdKst.signal, "#b89856", 1, "dot"),
          ], hlines: [0] },
        ]);
      });
    }

    if (state.step === "3b") {
      (pack.rd_notes || []).forEach(function (note) {
        // Фоновые пары по умолчанию скрыты, их служебные подписи тоже.
        if (!state.rdBack && /EUR\/RUB|GBP\/RUB|JPY\/RUB|HKD\/RUB|TRY\/RUB|KZT\/RUB/.test(note) && note.indexOf("недоступна") < 0) return;
        if (notes.indexOf(note) < 0) notes.push(note);
      });
      var rd = rubleDiffusion(pack, dates);
      rd.notes.forEach(function (note) {
        if (notes.indexOf(note) < 0) notes.push(note);
      });
      var lastDiff = lastFinite(rd.diffusion);
      var lastSmooth = lastFinite(rd.sma);
      var cnyPair = null;
      var usdPair = null;
      rd.pairs.forEach(function (pair) {
        if (pair.name === "CNY/RUB") cnyPair = pair;
        if (pair.name === "USD/RUB") usdPair = pair;
      });
      var cnyUp = rdSide(cnyPair);
      var usdUp = rdSide(usdPair);
      var diverged = cnyUp != null && usdUp != null && cnyUp !== usdUp;
      var signal = rdSignal(rd.diffusion);
      var weak = lastDiff && lastSmooth ? lastDiff.v >= lastSmooth.v : cnyUp;
      html += controlsHtml(
        '<label>Корзина<input id="pringRdBasket" type="text" value="' + escapeHtml(state.rdBasket) + '"></label>' +
        '<label>SMA пар<input id="pringRdSma" type="number" min="2" value="' + state.rdSma + '"></label>' +
        '<label>SMA diffusion<input id="pringRdSmooth" type="number" min="2" value="' + state.rdSmooth + '"></label>' +
        '<label>Зона +<input id="pringRdHi" type="number" step="1" value="' + state.rdHi + '"></label>' +
        '<label>Зона -<input id="pringRdLo" type="number" step="1" value="' + state.rdLo + '"></label>' +
        '<label>ROC<input id="pringRdRoc" type="number" min="2" value="' + state.rdRoc + '"></label>' +
        '<label><input id="pringRdBack" type="checkbox"' + (state.rdBack ? " checked" : "") + '> Показывать фоновые пары</label>'
      );
      html += meaning("Ruble Diffusion считает, какая доля валютных пар стоит выше своей средней. Высокое значение — рубль слабеет к корзине. Низкое — рубль крепнет. CNY/RUB основная пара, USD/RUB проверка. Если они смотрят в разные стороны, широта не подтверждена.");
      html += warn(notes);
      var rdChart = plotCard("Ruble Diffusion (РФ)", "pringRdPlot");
      html += rdChart.html;
      html += reading(
        "Ruble Diffusion " + fmt(lastDiff && lastDiff.v, 1) + ", SMA " + fmt(lastSmooth && lastSmooth.v, 1) +
          ", зона: " + rdZone(lastDiff && lastDiff.v) + ". Сигнал: " + signal + ".",
        "CNY/RUB и USD/RUB смотрят в одну сторону, а diffusion выходит из крайней зоны.",
        "Пары расходятся, и diffusion остаётся внутри зоны 20–80.",
        diverged
          ? "Валютная широта не подтверждена: CNY/RUB и USD/RUB смотрят в разные стороны."
          : (weak
            ? "Большинство пар подтверждают ослабление рубля: diffusion не ниже своей средней."
            : "Большинство пар подтверждают укрепление рубля: diffusion ниже своей средней."),
        {
          numbers: "CNY/RUB " + (cnyUp == null ? "нет данных" : (cnyUp ? "выше SMA" : "ниже SMA")) +
            ", USD/RUB " + (usdUp == null ? "нет данных" : (usdUp ? "выше SMA" : "ниже SMA")) +
            ", дивергенция: " + (cnyUp == null || usdUp == null ? "нет данных" : (diverged ? "есть" : "нет")) + ".",
          meaning: diverged
            ? "Главные пары спорят. Корзина может быть высокой или низкой, но вывод по рублю ещё сырой."
            : (weak
              ? "Большинство пар выше своих средних: рубль слабеет широко, не только к одной валюте."
              : "Большинство пар ниже своих средних: рубль крепнет широко."),
          cycle: weak
            ? "Широкое ослабление рубля поддерживает рублёвую цену сырья и экспортёров."
            : "Широкое укрепление рубля снижает рублёвую цену сырья и удешевляет импорт.",
        }
      );
      html += '<div class="pring-rd-summary">'
        "<p>Ruble Diffusion: " + fmt(lastDiff && lastDiff.v, 1) +
        ", SMA(" + state.rdSmooth + "): " + fmt(lastSmooth && lastSmooth.v, 1) +
        ", зона: " + rdZone(lastDiff && lastDiff.v) + ".</p>" +
        "<p>CNY/RUB (основная): " + (cnyUp == null ? "нет данных" : (cnyUp ? "выше" : "ниже")) +
        " SMA(" + state.rdSma + ") → рубль " + (cnyUp == null ? "без оценки" : (cnyUp ? "слабеет" : "укрепляется")) + " к юаню.</p>" +
        "<p>USD/RUB (дополнительная): " + (usdUp == null ? "нет данных" : (usdUp ? "выше" : "ниже")) +
        " SMA(" + state.rdSma + ") → " + (usdUp == null || cnyUp == null ? "нет сравнения" : (diverged ? "дивергенция с CNY/RUB" : "подтверждает CNY/RUB")) + ".</p>" +
        "<p>Дивергенция CNY/RUB vs USD/RUB: " + (cnyUp == null || usdUp == null ? "нет данных" : (diverged ? "есть" : "нет")) + ".</p>" +
        "<p>Сигнал: " + escapeHtml(signal) + ".</p>" +
        "<p>Что это значит для акций/сырья: " + (weak
          ? "рубль слабеет к корзине → рублёвая цена сырья выше, экспортёрам легче."
          : "рубль укрепляется к корзине → рублёвая цена сырья ниже, импорт дешевле.") + "</p>" +
        "<p>Дата последнего бара: " + escapeHtml(dates[dates.length - 1] || "—") +
        ". Загружено пар: " + rd.pairs.length + " из " + rd.wanted + ".</p>" +
        "</div>";
      jobs.push(function () {
        var priceTraces = [];
        rd.pairs.forEach(function (pair) {
          var main = pair.name === "CNY/RUB";
          var usd = pair.name === "USD/RUB";
          // Пары разного масштаба, поэтому верхняя панель показывает базу 100.
          var base = null;
          for (var b = 0; b < pair.values.length; b++) {
            if (pair.values[b]) { base = pair.values[b]; break; }
          }
          var px = pair.values.map(function (v) { return v && base ? (v / base) * 100 : null; });
          var avg = pair.sma.map(function (v) { return v && base ? (v / base) * 100 : null; });
          priceTraces.push(trace(pair.name, dates, px, main ? "#0b57d0" : (usd ? "#1a2744" : "#6b6254"), main ? 1.7 : 1.05, usd ? "dot" : "solid"));
          priceTraces.push(trace("SMA " + pair.name, dates, avg, main ? "#d97706" : "#b89856", 1, "dot"));
        });
        // Процентный ROC и KST на ступенчатой diffusion 0–100 взрываются у нуля.
        // Моментум широты — изменение diffusion в пунктах за выбранное окно.
        var diffChange = rd.diffusion.map(function (v, i) {
          if (i < state.rdRoc || v == null || rd.diffusion[i - state.rdRoc] == null) return null;
          return v - rd.diffusion[i - state.rdRoc];
        });
        drawPlot(rdChart.id, [
          { title: "Валюты к рублю, база 100", traces: priceTraces },
          {
            title: "Ruble Diffusion",
            traces: [
              trace("Ruble Diffusion", dates, rd.diffusion, "#1565c0", 1.25),
              trace("SMA " + state.rdSmooth, dates, rd.sma, "#1a2744", 1, "dot"),
            ],
            hlines: [50],
            shapes: [
              { type: "rect", xref: "paper", x0: 0, x1: 1, y0: state.rdHi, y1: 100, fillcolor: "rgba(140,47,47,0.12)", line: { width: 0 } },
              { type: "rect", xref: "paper", x0: 0, x1: 1, y0: 0, y1: state.rdLo, fillcolor: "rgba(30,122,70,0.12)", line: { width: 0 } },
            ],
          },
          {
            title: "Изменение diffusion за " + state.rdRoc,
            traces: [
              trace("Изменение за " + state.rdRoc, dates, diffChange, "#1a2744", 1.15),
            ],
            hlines: [0],
          },
        ]);
      });
    }

    if (state.step === "4") {
      var xau = extra(pack, "xau");
      var gld = extra(pack, "gldrub");
      var xag = extra(pack, "xag");
      var slv = extra(pack, "slvrub");
      if (filled(xau) < 40) { xau = gld; notes.push("Мировое золото заменено золотом РФ."); }
      if (filled(xag) < 40) { xag = slv; notes.push("Мировое серебро заменено серебром РФ."); }
      if (filled(gld) < 40) notes.push("Золото РФ недоступно.");
      var goldKst = kstOf(xau);
      var silverKst = kstOf(filled(xag) >= 40 ? xag : slv);
      html += controlsHtml(
        commonInputs() +
        '<label>Мировое золото<input id="pringStepXau" type="text" value="' + escapeHtml(state.goldWorld) + '"></label>' +
        '<label>Золото РФ<input id="pringStepGold" type="text" value="' + escapeHtml(state.goldRf) + '"></label>' +
        '<label>Серебро<input id="pringStepSilver" type="text" value="' + escapeHtml(state.silver) + '"></label>'
      );
      html += meaning("Золото — защитный металл. Если цена выше своей средней и KST выше нуля и выше Signal, защитный фон жив. Серебро и отношение золото/серебро проверяют, это защита или уже рисковый спрос на металлы.");
      html += '<div class="pring-step-summary">' +
        card("Золото", breakoutLabel(xau, goldKst.kst)) +
        card("Серебро", breakoutLabel(filled(xag) >= 40 ? xag : slv, silverKst.kst)) +
        "</div>";
      html += warn(notes);
      var metalChart = plotCard("Золото, серебро и их отношение");
      var silver = filled(xag) >= 40 ? xag : slv;
      var gs = ratio(xau, silver);
      var goldAvg = sma(xau, state.sma);
      var silverAvg = sma(silver, state.sma);
      var gsAvg = sma(gs, state.sma);
      var gsKst = kstOf(ffill(gs));
      html += metalChart.html;
      html += reading(
        "Золото: " + breakoutLabel(xau, goldKst.kst) + ", " + sideOf(xau, goldAvg) + ", " + kstSide(goldKst) +
          ". Серебро: " + breakoutLabel(silver, silverKst.kst) + ", " + kstSide(silverKst) +
          ". Золото/серебро " + sideOf(gs, gsAvg) + ".",
        "Золото выше своей средней, KST золота выше нуля и выше Signal, отношение золото/серебро не ломает этот фон.",
        "Золото ниже своей средней, KST золота ниже Signal, а серебро не подтверждает пробой.",
        sideOf(xau, goldAvg) === "выше своей средней" && kstAgrees(goldKst, true)
          ? "Металлы держат защитный фон: золото выше средней, KST золота подтверждает."
          : (sideOf(xau, goldAvg) === "ниже своей средней" && kstAgrees(goldKst, false)
            ? "Защитный фон металлов ослаб: золото ниже средней, KST золота не подтверждает рост."
            : "Фон металлов смешанный: цена золота и его KST ещё не совпали."),
        {
          numbers: kstExplain("Золото", goldKst, "золота") + " " + kstExplain("Серебро", silverKst, "серебра"),
          meaning: sideOf(xau, goldAvg) === "выше своей средней" && kstAgrees(goldKst, true)
            ? "Золото держит тренд и импульс. Это защитный фон: капитал ещё готов платить за металл."
            : (sideOf(xau, goldAvg) === "ниже своей средней" && kstAgrees(goldKst, false)
              ? "Золото ниже средней и импульс слабый. Защитный спрос на металл остыл."
              : "Цена золота и его KST ещё не совпали. Защитный вывод рано считать чистым."),
          cycle: sideOf(gs, gsAvg) === "выше своей средней"
            ? "Отношение золото/серебро выше средней: рынок больше платит за защиту, чем за промышленный металл."
            : "Отношение золото/серебро ниже средней: серебро сильнее золота, в металлах больше рискового спроса.",
        }
      );
      jobs.push(function () {
        drawPlot(metalChart.id, [
          { title: "Золото, база 100", traces: [
            trace("Золото", dates, indexedTogether(xau, xau), "#1a2744", 1.4),
            trace("SMA золота", dates, indexedTogether(goldAvg, xau), "#b89856", 1.05, "dot", { hidden: true }),
            trace("Золото РФ", dates, indexedTogether(gld, gld), "#8a6d1b", 1.05, "dot", { hidden: true }),
          ] },
          { title: "Серебро, база 100", traces: [
            trace("Серебро", dates, indexedTogether(silver, silver), "#5c5648", 1.3),
            trace("SMA серебра", dates, indexedTogether(silverAvg, silver), "#b89856", 1.05, "dot", { hidden: true }),
          ] },
          { title: "Золото / серебро", traces: [
            trace("Gold/Silver", dates, gs, "#1565c0", 1.25),
            trace("SMA отношения", dates, gsAvg, "#b89856", 1.05, "dot", { hidden: true }),
          ] },
          { title: "KST металлов", traces: kstPanelTraces("Золото", dates, goldKst.kst, goldKst.signal, "#1a2744").concat(
            kstPanelTraces("Серебро", dates, silverKst.kst, silverKst.signal, "#5c5648").map(function (t) {
              t.showlegend = true;
              return t;
            })
          ).concat([
            trace("KST золото/серебро", dates, gsKst.kst, "#1565c0", 1.05, "solid", { hidden: true }),
          ]), hlines: [0] },
        ]);
      });
    }

    if (state.step === "5") {
      var crb = crbSeries(pack);
      notes = notes.concat(crb.notes);
      var rgbi = extra(pack, "rgbi");
      var infl = ratio(crb.values, rgbi);
      var inflKst = kstOf(ffill(infl));
      var cmdtyRoc = roc(ffill(infl), state.roc);
      html += controlsHtml(
        commonInputs() +
        '<label>Вес Brent<input id="pringStepWBrent" type="number" min="0" max="1" step="0.05" value="' + state.wBrent + '"></label>' +
        '<label>Вес металлов<input id="pringStepWMetal" type="number" min="0" max="1" step="0.05" value="' + state.wMetal + '"></label>' +
        '<label>Вес агро<input id="pringStepWAgro" type="number" min="0" max="1" step="0.05" value="' + state.wAgro + '"></label>'
      );
      html += meaning("Отношение сырьевого прокси CRB к облигациям RGBI показывает, кто сильнее: сырьё или ОФЗ. Рост отношения и KST выше нуля и выше Signal — инфляционный импульс. Падение отношения и слабый KST — дезинфляционный фон, облигации сильнее сырья.");
      html += warn(notes);
      var infChart = plotCard("CRB / Inflation-Deflation Ratio / KST Ratio");
      var lastInfl = lastFinite(infl);
      html += infChart.html;
      html += reading(
        "Отношение сырьё/облигации " + fmt(lastInfl && lastInfl.v, 4) + ". " + kstSide(inflKst) + ".",
        "Отношение растёт, KST выше нуля и выше Signal.",
        "Отношение падает, KST ниже нуля и ниже Signal.",
        lastInfl && sma(ffill(infl), state.sma)[lastInfl.i] != null && lastInfl.v > sma(ffill(infl), state.sma)[lastInfl.i] && kstAgrees(inflKst, true)
          ? "Сырьё сильнее облигаций: инфляционный импульс подтверждён KST отношения."
          : (lastInfl && sma(ffill(infl), state.sma)[lastInfl.i] != null && lastInfl.v < sma(ffill(infl), state.sma)[lastInfl.i] && kstAgrees(inflKst, false)
            ? "Облигации сильнее сырья: дезинфляционный фон подтверждён KST отношения."
            : "Сырьё и облигации пока не дают одного сигнала."),
        {
          numbers: kstExplain("KST отношения CRB/RGBI", inflKst, "отношения") +
            " CRB " + sideOf(crb.values, sma(crb.values, state.sma)) + ".",
          meaning: lastInfl && sma(ffill(infl), state.sma)[lastInfl.i] != null && lastInfl.v > sma(ffill(infl), state.sma)[lastInfl.i] && kstAgrees(inflKst, true)
            ? "Сырьё обгоняет ОФЗ, импульс отношения подтверждён. Это инфляционная фаза цикла."
            : (lastInfl && sma(ffill(infl), state.sma)[lastInfl.i] != null && lastInfl.v < sma(ffill(infl), state.sma)[lastInfl.i] && kstAgrees(inflKst, false)
              ? "ОФЗ обгоняют сырьё, импульс отношения слабый. Это дезинфляционный фон."
              : "Цена отношения и его KST ещё спорят. Инфляционный вывод рано считать чистым."),
          cycle: "Сырьё в цикле Принга обычно включается позже облигаций и акций. Сильное сырьё при слабых акциях — поздняя или инфляционная фаза.",
        }
      );
      jobs.push(function () {
        var marks = studyMarks(ffill(infl), dates);
        drawPlot(infChart.id, [
          { title: "CRB", traces: [
            trace("CRB", dates, crb.values, "#1a2744", 1.3),
            trace("SMA " + state.sma, dates, sma(crb.values, state.sma), "#b89856", 1.05, "dot"),
          ] },
          {
            title: "Commodity/Bond Ratio",
            traces: [
              trace("CRB/RGBI", dates, infl, "#1565c0", 1.3),
              trace("SMA отношения", dates, sma(ffill(infl), state.sma), "#b89856", 1.05, "dot"),
            ],
            shapes: marks.shapes,
            annotations: marks.annotations,
          },
          {
            title: "KST Ratio",
            traces: [
              trace("KST", dates, inflKst.kst, "#1a2744", 1.25),
              trace("Signal", dates, inflKst.signal, "#b91c1c", 1, "dot"),
            ],
            hlines: [0],
          },
        ]);
      });
    }

    if (state.step === "6") {
      var imoex = ffill(((pack.inputs || {}).imoex) || []);
      var bonds = extra(pack, "rgbi");
      var conf = ratio(imoex, bonds);
      var confKst = kstOf(ffill(conf));
      var spk = specialK(imoex);
      html += controlsHtml(commonInputs());
      html += meaning("Confidence Ratio — отношение IMOEX к RGBI. Рост отношения значит, что акции сильнее облигаций. KST отношения и Special K проверяют, держится ли этот перевес. Падение отношения — облигации сильнее акций.");
      if (filled(bonds) < 40) notes.push("RGBI недоступен, отношение акций к облигациям не построено.");
      html += warn(notes);
      var bondChart = plotCard("Акции, облигации и Special K");
      var lastConf = lastFinite(conf);
      html += bondChart.html;
      html += reading(
        "IMOEX/RGBI " + fmt(lastConf && lastConf.v, 4) + ". " + kstSide(confKst) + ".",
        "Отношение выше своей средней и Special K выше своей сигнальной.",
        "Отношение ниже своей средней и Special K ниже сигнальной.",
        lastConf && sma(ffill(conf), state.sma)[lastConf.i] != null && lastConf.v > sma(ffill(conf), state.sma)[lastConf.i] && kstAgrees(confKst, true)
          ? "Акции сильнее облигаций: Confidence Ratio выше средней, KST отношения подтверждает."
          : (lastConf && sma(ffill(conf), state.sma)[lastConf.i] != null && lastConf.v < sma(ffill(conf), state.sma)[lastConf.i] && kstAgrees(confKst, false)
            ? "Облигации сильнее акций: Confidence Ratio ниже средней, KST отношения подтверждает."
            : "Акции и облигации пока спорят: отношение и его KST не совпали."),
        {
          numbers: kstExplain("KST IMOEX/RGBI", confKst, "отношения") +
            " Special K " + fmt(lastFinite(spk.spk) && lastFinite(spk.spk).v, 1) +
            ", Signal " + fmt(lastFinite(spk.signal) && lastFinite(spk.signal).v, 1) + ".",
          meaning: lastConf && sma(ffill(conf), state.sma)[lastConf.i] != null && lastConf.v > sma(ffill(conf), state.sma)[lastConf.i] && kstAgrees(confKst, true)
            ? "Капитал предпочитает акции облигациям, импульс отношения подтверждён."
            : (lastConf && sma(ffill(conf), state.sma)[lastConf.i] != null && lastConf.v < sma(ffill(conf), state.sma)[lastConf.i] && kstAgrees(confKst, false)
              ? "Капитал предпочитает облигации акциям, импульс отношения слабый."
              : "Отношение и его KST ещё не совпали. Перевес акций или облигаций пока спорный."),
          cycle: "Переход лидерства от облигаций к акциям — середина бычьей фазы. Обратный переход — защита.",
        }
      );
      jobs.push(function () {
        drawPlot(bondChart.id, [
          { title: "База 100", traces: [
            trace("IMOEX", dates, indexed(imoex), "#1a2744", 1.4),
            trace("RGBI", dates, indexed(bonds), "#b89856", 1.2, "dot"),
          ] },
          { title: "Confidence Ratio", traces: [
            trace("IMOEX/RGBI", dates, conf, "#1565c0", 1.3),
            trace("SMA " + state.sma, dates, sma(ffill(conf), state.sma), "#b89856", 1.05, "dot"),
          ] },
          { title: "Special K", traces: [
            trace("Special K", dates, spk.spk, "#1a2744", 1.25),
            trace("Signal", dates, spk.signal, "#d97706", 1, "dot"),
          ], hlines: [0] },
        ]);
      });
    }

    if (state.step === "7") {
      html += controlsHtml(commonInputs());
      html += meaning("Широта рынка считает, какая доля корзины стоит выше своей средней. Если IMOEX выше средней, diffusion выше 50 и KST подтверждает, рост индекса широкий. Если индекс ниже средней и diffusion ниже 50, слабость тоже широкая. Bottom Fisher ищет разворот из низкой зоны.");
      html += '<p class="hint">Diffusion считается по корзине из 16 бумаг. Bottom Fisher — по корзине из 20 бумаг. Полные панели остаются на шаге 8. Макро-радар открывается кнопкой ниже.</p>';
      html += '<p><button type="button" id="pringOpenRadar">Открыть макро-радар</button></p>';
      html += warn(notes);
      var basket = ((pack.inputs || {}).basket) || {};
      var names = pack.basket || Object.keys(basket);
      var diff = diffusionFast(basket, names, dates, state.sma);
      var imoex7 = ffill(((pack.inputs || {}).imoex) || []);
      var imoexAvg7 = sma(imoex7, state.sma);
      var imoexKst7 = kstOf(imoex7);
      var diffSma = sma(diff, 10);
      var fisherPack = bottomFisherStep(pack, dates);
      var lastDiff7 = lastFinite(diffSma);
      var lastBf = lastFinite(fisherPack.fisher);
      var lastImoex7 = lastFinite(imoex7);
      var d1 = plotCard("IMOEX, Diffusion и Bottom Fisher");
      html += d1.html;
      html += reading(
        "Diffusion SMA " + fmt(lastDiff7 && lastDiff7.v, 1) + "%. Bottom Fisher " + fmt(lastBf && lastBf.v, 1) + ".",
        "IMOEX выше своей средней, diffusion выше 50, Bottom Fisher разворачивается вверх из низкой зоны.",
        "IMOEX ниже своей средней, а diffusion остаётся ниже 50.",
        lastImoex7 && imoexAvg7[lastImoex7.i] != null && lastImoex7.v > imoexAvg7[lastImoex7.i] && lastDiff7 && lastDiff7.v > 50 && kstAgrees(imoexKst7, true)
          ? "Широта подтверждает рост IMOEX: индекс выше средней, diffusion выше 50, KST подтверждает."
          : (lastImoex7 && imoexAvg7[lastImoex7.i] != null && lastImoex7.v < imoexAvg7[lastImoex7.i] && lastDiff7 && lastDiff7.v < 50
            ? "Широта подтверждает слабость IMOEX: индекс ниже средней, diffusion ниже 50."
            : "Широта пока не подтверждает движение IMOEX: индекс, diffusion и KST расходятся."),
        {
          numbers: "IMOEX " + sideOf(imoex7, imoexAvg7) + ". " + kstExplain("KST IMOEX", imoexKst7, "индекса") +
            " Bottom Fisher " + fmt(lastBf && lastBf.v, 1) + ".",
          meaning: lastImoex7 && imoexAvg7[lastImoex7.i] != null && lastImoex7.v > imoexAvg7[lastImoex7.i] && lastDiff7 && lastDiff7.v > 50 && kstAgrees(imoexKst7, true)
            ? "Рост индекса широкий: больше половины корзины выше своих средних, импульс подтверждён."
            : (lastImoex7 && imoexAvg7[lastImoex7.i] != null && lastImoex7.v < imoexAvg7[lastImoex7.i] && lastDiff7 && lastDiff7.v < 50
              ? "Слабость индекса широкая: большинство бумаг ниже средних. Узкий отскок индекса этого не отменяет."
              : "Индекс, доля бумаг выше средней и KST ещё спорят. Широта не подтверждает ход IMOEX."),
          cycle: lastBf && lastBf.v < -20
            ? "Bottom Fisher в низкой зоне: рынок перепродан по корзине, разворот ещё нужно дождаться."
            : "Bottom Fisher вне крайней низкой зоны. Для входа важнее совпадение ширины и KST, чем один осциллятор.",
        }
      );
      jobs.push(function () {
        drawPlot(d1.id, [
          { title: "IMOEX", traces: [
            trace("IMOEX", dates, imoex7, "#1a2744", 1.4),
            trace("SMA " + state.sma, dates, imoexAvg7, "#b89856", 1.05, "dot"),
          ] },
          { title: "KST IMOEX", traces: [
            trace("KST", dates, imoexKst7.kst, "#1a2744", 1.25),
            trace("Signal", dates, imoexKst7.signal, "#d97706", 1, "dot"),
          ], hlines: [0] },
          { title: "Diffusion, %", traces: [
            trace("Diffusion", dates, diff, "#1565c0", 1.05),
            trace("SMA 10", dates, diffSma, "#1a2744", 1.25),
          ], hlines: [50], shapes: [
            { type: "rect", xref: "paper", x0: 0, x1: 1, y0: 80, y1: 100, fillcolor: "rgba(140,47,47,0.10)", line: { width: 0 } },
            { type: "rect", xref: "paper", x0: 0, x1: 1, y0: 0, y1: 20, fillcolor: "rgba(30,122,70,0.10)", line: { width: 0 } },
          ] },
          { title: "Bottom Fisher", traces: [
            trace("Bottom Fisher", dates, fisherPack.fisher, "#1a2744", 1.25),
            trace("SMA 10", dates, fisherPack.sma, "#d97706", 1, "dot"),
          ], hlines: [-20, 0] },
        ]);
      });
    }

    if (state.step === "1b") {
      var stage = stagePack(pack);
      var stats = ((pack.cycle_rf || {}).stage_stats || {})[stage.last && stage.last.v] || {};
      html += meaning("Стадия цикла Принга смотрит, какие из трёх рынков стоят выше своей 12-месячной средней: облигации RGBITR, акции IMOEX и сырьевой прокси CRB. Порядок включения рынков задаёт фазу: сначала облигации, потом акции, потом сырьё. Стадии VII и VIII закрывают две комбинации, которых нет в короткой шестиступенчатой схеме.");
      html += '<div class="pring-step-summary">' +
        card("Стадия", stage.last ? stage.last.v : "—") +
        card("ОФЗ", stage.last && stage.b[stage.last.i] === 1 ? "выше 12м" : "ниже 12м") +
        card("IMOEX", stage.last && stage.s[stage.last.i] === 1 ? "выше 12м" : "ниже 12м") +
        card("Сырьё", stage.last && stage.c[stage.last.i] === 1 ? "выше 12м" : "ниже 12м") +
        card("IMOEX 3м на истории", stats.imoex_3m == null ? "—" : fmt(stats.imoex_3m, 2) + "%") +
        card("RGBITR 3м на истории", stats.rgbitr_3m == null ? "—" : fmt(stats.rgbitr_3m, 2) + "%") +
        "</div>";
      if (!stage.last) notes.push("Для стадии нужны 252 точки RGBITR, IMOEX и CRB.");
      (pack.cycle_notes || []).forEach(function (note) {
        if (/Food|RAGR|X5|склеен/i.test(String(note || ""))) return;
        if (notes.indexOf(note) < 0) notes.push(note);
      });
      html += warn(notes);
      var stageChart = plotCard("Стадии цикла и три рынка");
      html += stageChart.html;
      html += reading(
        (stage.last ? STAGE_TEXT[stage.last.v] : "Стадия ещё не определена.") +
          " На истории этой стадии средний ход IMOEX за квартал " + fmt(stats.imoex_3m, 2) +
          "%, RGBITR " + fmt(stats.rgbitr_3m, 2) + "%, сырья " + fmt(stats.crb_3m, 2) + "%.",
        "Стадия держится несколько недель, и следующий рынок в цепочке тоже поднимается над 12-месячной средней.",
        "Рынок, который задаёт стадию, снова уходит под свою 12-месячную среднюю.",
        stage.last
          ? (STAGE_TEXT[stage.last.v] + " Для решения это фон, веса стратегии 0.55 / 0.20 / 0.25 не меняются.")
          : "Стадию пока нельзя назвать: не хватает 12-месячной истории.",
        {
          numbers: "ОФЗ " + (stage.last && stage.b[stage.last.i] === 1 ? "выше" : "ниже") +
            " 12м, IMOEX " + (stage.last && stage.s[stage.last.i] === 1 ? "выше" : "ниже") +
            " 12м, сырьё " + (stage.last && stage.c[stage.last.i] === 1 ? "выше" : "ниже") + " 12м.",
          meaning: stage.last
            ? STAGE_TEXT[stage.last.v]
            : "Без 12-месячной истории трёх рынков стадию не называют.",
          cycle: "Классическая цепочка: сначала оживают облигации, потом акции, потом сырьё. Стадия говорит, какое звено сейчас выше своей годовой средней.",
        }
      );
      jobs.push(function () {
        var stageNum = stage.stages.map(function (name) {
          return name ? "I II III IV V VI VII VIII".split(" ").indexOf(name) + 1 : null;
        });
        drawPlot(stageChart.id, [
          { title: "База 100", traces: [
            trace("RGBITR", dates, indexed(stage.bonds), "#b89856", 1.2),
            trace("IMOEX", dates, indexed(stage.stocks), "#1a2744", 1.35),
            trace("CRB", dates, indexed(stage.comm), "#1565c0", 1.15, "dot"),
          ] },
          { title: "Стадия, 1=I … 8=VIII", traces: [
            trace("Стадия", dates, stageNum, "#1a2744", 1.3),
          ] },
        ]);
      });
    }

    if (state.step === "1c") {
      var bars = barometerPack(pack);
      var lastStock = lastFinite(bars.stock);
      var lastBond = lastFinite(bars.bond);
      var lastInflB = lastFinite(bars.infl);
      var rf = pack.cycle_rf || {};
      html += meaning("Барометр Принга — оценка от 0 до 100. Каждая компонента даёт бычий или медвежий голос: тренд, моментум, сравнение с другим активом, ставка. Выше 50 фон считается благоприятным для этого актива. У облигаций и инфляции берётся 2-месячная средняя, чтобы оценка не дёргалась. Веса Принг не публикует, поэтому здесь они подобраны по Мосбирже: компонента весит больше, если чаще совпадала со следующим кварталом.");
      html += '<div class="pring-step-summary">' +
        card("Акции", fmt(lastStock && lastStock.v, 1)) +
        card("Облигации", fmt(lastBond && lastBond.v, 1)) +
        card("Инфляция", fmt(lastInflB && lastInflB.v, 1)) +
        card("Порог", "50") +
        card("Выборка", (rf.sample || "равные веса")) +
        "</div>";
      html +=
        '<details class="pring-params"><summary>Параметры шага · веса барометров</summary><p class="hint">Акции: ' +
        escapeHtml(formatWeightsRu(bars.stockW)) +
        ". Облигации: " +
        escapeHtml(formatWeightsRu(bars.bondW)) +
        ". Инфляция: " +
        escapeHtml(formatWeightsRu(bars.inflW)) +
        ". Веса стратегии остаются 0.55 / 0.20 / 0.25.</p></details>";
      if (!rf.ok) notes.push(rf.why || "Калибровка весов РФ недоступна, взяты равные веса.");
      html += warn(notes);
      var barChart = plotCard("Барометры акций, облигаций и инфляции");
      html += barChart.html;
      var stockOk = lastStock && lastStock.v >= 50;
      var bondOk = lastBond && lastBond.v >= 50;
      var inflOk = lastInflB && lastInflB.v >= 50;
      html += reading(
        "Барометр акций " + fmt(lastStock && lastStock.v, 1) +
          ", облигаций " + fmt(lastBond && lastBond.v, 1) +
          ", инфляции " + fmt(lastInflB && lastInflB.v, 1) + ".",
        "Нужный барометр держится выше 50, а соседний не спорит с ним.",
        "Барометр уходит ниже 50 и остаётся там после сглаживания.",
        stockOk && !inflOk
          ? "Фон для акций благоприятный: барометр акций выше 50, инфляционный барометр не перегрет."
          : (!stockOk && bondOk
            ? "Фон для облигаций лучше, чем для акций: барометр акций ниже 50, облигационный выше 50."
            : (inflOk && !stockOk
              ? "Инфляционный фон сильный, акции барометр не поддерживает."
              : "Барометры смешанные: ни один актив не получил чистого большинства.")),
        {
          numbers: "Порог 50. Акции " + (stockOk ? "выше порога" : "не выше порога") +
            ", облигации " + (bondOk ? "выше порога" : "не выше порога") +
            ", инфляция " + (inflOk ? "выше порога" : "не выше порога") + ".",
          meaning: stockOk && !inflOk
            ? "Большинство голосов за акции, инфляционный перегрев не подтверждён."
            : (!stockOk && bondOk
              ? "Акции не набрали большинства, облигации набрали. Защитный фон сильнее рискового."
              : (inflOk && !stockOk
                ? "Инфляционный барометр высокий, акции без большинства. Сырьё и защита важнее роста индекса."
                : "Ни один барометр не дал чистого большинства. Фон смешанный.")),
          cycle: "Барометры не заменяют Score стратегии. Они показывают, какой актив цикл сейчас поддерживает.",
        }
      );
      jobs.push(function () {
        drawPlot(barChart.id, [
          { title: "Барометры, 0–100", traces: [
            trace("Акции", dates, bars.stock, "#1a2744", 1.35),
            trace("Облигации SMA 42", dates, bars.bond, "#b89856", 1.2),
            trace("Инфляция SMA 42", dates, bars.infl, "#8c2f2f", 1.15),
          ], hlines: [50] },
        ]);
      });
    }

    if (state.step === "1g") {
      var fv = (window.DATA && window.DATA.financialVelocity) || {};
      var vv = fv.verdict || {};
      var ser = fv.series || [];
      html += meaning("Темп рынков (Принг) — насколько облигации, акции и сырьё растут быстрее, чем экономика. Рядом оборот денег в экономике: ВВП к денежной массе. Цепочка золото→сырьё→оптовые цены→ИПЦ и подпись «денежная масса тормозит инфляцию» не входят в веса стратегии 0.55/0.20/0.25.");
      html += '<div class="pring-step-summary">' +
        card("Фаза", String(vv.phase_id || "—")) +
        card("Куда течёт", vv.destination || "—") +
        card("Цепочка", (vv.inflation_chain && vv.inflation_chain.stage) || "—") +
        card("Деньги тормозят инфляцию", (vv.m2_brake && vv.m2_brake.braking) ? "да" : ((vv.m2_brake && vv.m2_brake.braking === false) ? "нет" : "—")) +
        "</div>";
      if (fv.error) notes.push(String(fv.error));
      (fv.notes || []).forEach(function (n) { notes.push(String(n)); });
      html += warn(notes);
      var fvChart = plotCard(
        "Темп рынков и оборот денег в экономике",
        null,
        "Темп рынков — насколько облигации, акции и сырьё растут быстрее экономики"
      );
      html += fvChart.html;
      html += reading(
        (vv.headline || vv.phase_text || "Ряд ещё копится.") + " " + (vv.liquidity_hint || ""),
        "Темп рынков идёт вверх при слабой экономике — импульс (фаза I) или оба в плюсе (фаза II).",
        "Темп рынков ломается вниз, а экономика ещё жива — опережающее торможение (фаза III).",
        (vv.inflation_chain && vv.inflation_chain.text) || "Цепочка инфляции без полного ряда.",
        {
          numbers: "Фаза " + String(vv.phase_id || "—") +
            ", куда течёт: " + (vv.destination || "—") +
            ", цепочка: " + ((vv.inflation_chain && vv.inflation_chain.stage) || "—") + ".",
          meaning: vv.phase_text || vv.headline || "Ряд темпа рынков ещё копится, фазу рано называть.",
          cycle: "Темп рынков сравнивает биржу с экономикой. Рынки часто разворачиваются раньше ВВП. Этот шаг не входит в веса 0.55 / 0.20 / 0.25.",
        }
      );
      var months = ser.map(function (r) { return r.month; });
      var finN = ser.map(function (r) { return r.fin_pring_net; });
      var macN = ser.map(function (r) { return r.v_macro_yoy_smooth; });
      jobs.push(function () {
        if (!months.length) return;
        drawPlot(fvChart.id, [
          { title: "Темп рынков и оборот денег, % г/г", traces: [
            trace("Темп рынков (облигации, акции, сырьё vs экономика)", months, finN, "#5c6bc0", 1.35),
            trace("Оборот денег в экономике г/г", months, macN, "#00897b", 1.15, "dot"),
          ], hlines: [0] },
        ]);
      });
    }

    if (state.step === "5b") {
      var imoexK = ffill(((pack.inputs || {}).imoex) || []);
      var ofzK = extra(pack, "rgbitr");
      if (filled(ofzK) < 520) ofzK = extra(pack, "rgbi");
      var crbK = crbSeries(pack).values;
      var kImoex = kstLong(imoexK);
      var kOfz = kstLong(ofzK);
      var kCrb = kstLong(crbK);
      html += meaning("Длинный KST («сводный импульс цены» на окне около 9–24 месяцев) складывает четыре медленных момента. Нуль отделяет плюс от минуса. Signal показывает, разгоняется импульс или остывает. Бычий длинный тренд — только когда линия выше нуля и выше Signal. Три панели рядом показывают, какой рынок цикл ведёт сейчас: облигации, акции или сырьё.");
      html += '<div class="pring-step-summary">' +
        card("IMOEX", kstCard(kImoex)) +
        card("RGBITR", kstCard(kOfz)) +
        card("CRB", kstCard(kCrb)) +
        "</div>";
      if (filled(kImoex.kst) < 20) notes.push("Длинный KST ещё не готов: нужно около трёх лет истории.");
      html += warn(notes);
      var kstChart = plotCard("Три длинных KST");
      html += kstChart.html;
      var lead = kstAgrees(kImoex, true) ? "акции" : (kstAgrees(kOfz, true) ? "облигации" : (kstAgrees(kCrb, true) ? "сырьё" : "ни один рынок"));
      var nImoex = kstNums(kImoex);
      var nOfz = kstNums(kOfz);
      var nCrb = kstNums(kCrb);
      html += reading(
        "IMOEX: " + kstSide(kImoex) + ". RGBITR: " + kstSide(kOfz) + ". CRB: " + kstSide(kCrb) + ".",
        "Длинный KST выбранного рынка выше нуля и выше Signal.",
        "KST пересекает Signal вниз и уходит ниже нуля.",
        lead === "ни один рынок"
          ? "Длинный KST не подтверждает бычий ход ни акций, ни ОФЗ, ни сырья."
          : ("Длинный тренд сейчас ведёт: " + lead + "."),
        {
          numbers: "IMOEX KST " + fmt(nImoex.k, 1) + " / Signal " + fmt(nImoex.s, 1) +
            ". RGBITR KST " + fmt(nOfz.k, 1) + " / Signal " + fmt(nOfz.s, 1) +
            ". CRB KST " + fmt(nCrb.k, 1) + " / Signal " + fmt(nCrb.s, 1) + ".",
          meaning: "Карточка «выше нуля и выше Signal» — долгий тренд бычий. «Ниже нуля и ниже Signal» — долгий тренд медвежий. «Расходятся» — переход: плюс уже остывает или минус уже отскакивает. Это не отдельный сигнал на вход.",
          markets: [
            { title: "IMOEX · акции", text: kstExplain("IMOEX", kImoex, "акций") },
            { title: "RGBITR · ОФЗ", text: kstExplain("RGBITR", kOfz, "облигаций") },
            { title: "CRB · сырьё", text: kstExplain("CRB", kCrb, "сырья") },
          ],
          cycle: lead === "акции"
            ? "Длинный импульс подтверждает акции. Для цикла это рисковая фаза, если ширина рынка не спорит."
            : (lead === "облигации"
              ? "Длинный импульс подтверждает ОФЗ, акции ещё не взяли эстафету. Чаще это ранняя или защитная фаза."
              : (lead === "сырьё"
                ? "Длинный импульс подтверждает сырьё. Акции и ОФЗ этот шаг сейчас не ведут. Это поздняя или инфляционная фаза."
                : "Ни один из трёх рынков не держит полный бычий длинный KST. Цикл без явного лидера по этому шагу.")),
        }
      );
      jobs.push(function () {
        drawPlot(kstChart.id, [
          { title: "KST IMOEX", traces: kstPanelTraces("IMOEX", dates, kImoex.kst, kImoex.signal, "#1a2744"), hlines: [0] },
          { title: "KST RGBITR", traces: kstPanelTraces("RGBITR", dates, kOfz.kst, kOfz.signal, "#b89856"), hlines: [0] },
          { title: "KST CRB", traces: kstPanelTraces("CRB", dates, kCrb.kst, kCrb.signal, "#1565c0"), hlines: [0] },
        ]);
      });
    }

    if (state.step === "5c") {
      var food = foodProxy(pack);
      var producers = foodProxy(pack, "producers");
      var grocery = foodProxy(pack, "grocery");
      var imoexF = ffill(((pack.inputs || {}).imoex) || []);
      var foodRs = ratio(food, imoexF);
      var used = foodNamesUsed(pack);
      var mktK = kstMid(imoexF);
      var foodK = kstMid(ffill(foodRs));
      var ma40 = sma(imoexF, 200);
      var lastM = lastFinite(mktK.kst);
      var lastF = lastFinite(foodK.kst);
      var lastPx = lastFinite(imoexF);
      var above40 = lastPx && ma40[lastPx.i] != null ? lastPx.v > ma40[lastPx.i] : null;
      var signal = "нет данных";
      if (lastM && lastF) {
        if (lastM.v > lastF.v && above40) signal = "бычий";
        else if (lastM.v < lastF.v && above40 === false) signal = "медвежий";
        else signal = "нейтральный";
      }
      var moexcn = extra(pack, "moexcn");
      var wheat = extra(pack, "agro");
      html += meaning("Food Model Принга сравнивает промежуточный KST рынка с промежуточным KST относительной силы продовольствия. Если рынок сильнее еды и IMOEX выше 40-недельной средней, фон для акций бычий. Если еда сильнее рынка и индекс ниже средней, фон медвежий. Когда сигналы спорят, модель нейтральна. У Принга еда — отдельный индекс. На Мосбирже такого индекса нет, поэтому собран равновзвешенный прокси: мясо GCHE, рыба AQUA, зерно и мука NKHP, агрохолдинг RAGR, бакалея MGNT, LENT и X5, напитки BELU.");
      html += '<div class="pring-step-summary">' +
        card("Модель", signal) +
        card("Бумаг", String(used.length)) +
        card("KST IMOEX", fmt(lastM && lastM.v, 2)) +
        card("KST еда/IMOEX", fmt(lastF && lastF.v, 2)) +
        card("40 недель", above40 == null ? "—" : (above40 ? "IMOEX выше" : "IMOEX ниже")) +
        "</div>";
      html += '<p class="hint">В корзине сейчас: ' + escapeHtml(used.map(function (item) { return item.ticker + " · " + item.role; }).join(", ") || "нет рядов") +
        ". Рядом стоят MOEXCN, отношение бакалеи к производителям и пшеница, если ряд есть.</p>";
      if (used.length < 3) notes.push("Продовольственных рядов мало, прокси Food Model слабый.");
      (pack.cycle_notes || []).forEach(function (note) {
        if (!/Food|RAGR|X5|склеен|пшен/i.test(String(note || ""))) return;
        if (notes.indexOf(note) < 0) notes.push(note);
      });
      html += warn(notes);
      var foodChart = plotCard("Food Model и продовольственная корзина");
      html += foodChart.html;
      html += reading(
        "Сигнал " + signal + ". KST IMOEX " + fmt(lastM && lastM.v, 2) +
          ", KST отношения еда/IMOEX " + fmt(lastF && lastF.v, 2) + ".",
        "KST IMOEX выше KST отношения еда/рынок, и IMOEX выше 40-недельной средней.",
        "KST еды обгоняет KST рынка, а IMOEX уходит ниже 40-недельной средней.",
        signal === "бычий"
          ? "Food Model бычья: рынок сильнее продовольственной корзины, 40-недельная средняя подтверждает."
          : (signal === "медвежий"
            ? "Food Model медвежья: продовольствие сильнее рынка, индекс ниже 40-недельной средней."
            : "Food Model нейтральна: моментум рынка, еды и 40-недельная средняя не совпали."),
        {
          numbers: "IMOEX " + (above40 == null ? "без оценки 40 недель" : (above40 ? "выше 40-недельной средней" : "ниже 40-недельной средней")) +
            ". Корзина " + used.length + " бумаг.",
          meaning: signal === "бычий"
            ? "Рынок сильнее еды, индекс выше длинной средней. Защитный спрос на продовольствие не перебивает акции."
            : (signal === "медвежий"
              ? "Еда сильнее рынка, индекс ниже длинной средней. Защитный и продовольственный спрос перебивает акции."
              : "Моментум рынка, еды и 40-недельная средняя не совпали. Модель не даёт чистого фона."),
          cycle: "Food Model — фильтр фона для акций. Бычий сигнал не заменяет Score стратегии, медвежий предупреждает о защитном рынке.",
        }
      );
      jobs.push(function () {
        var tracesFood = [trace("Food proxy", dates, indexed(food), "#1a2744", 1.35)];
        if (filled(producers) >= 40) {
          tracesFood.push(trace("Производители", dates, indexed(producers), "#8c2f2f", 1.1, "solid", { hidden: true }));
        }
        if (filled(grocery) >= 40) {
          tracesFood.push(trace("Бакалея", dates, indexed(grocery), "#b89856", 1.1, "dot", { hidden: true }));
        }
        if (filled(moexcn) >= 40) {
          tracesFood.push(trace("MOEXCN", dates, indexed(moexcn), "#1565c0", 1.05, "dot", { hidden: true }));
        }
        var panels = [
          {
            title: "База 100",
            traces: tracesFood.concat([
              trace("IMOEX", dates, indexed(imoexF), "#5c5648", 1.05, "dot", { hidden: true }),
            ]),
          },
          { title: "Еда / IMOEX", traces: [
            trace("Food/IMOEX", dates, foodRs, "#1565c0", 1.25),
            trace("SMA 40н", dates, sma(ffill(foodRs), 200), "#b89856", 1, "dot", { hidden: true }),
          ] },
          {
            title: "KST рынка и еды",
            traces: kstPanelTraces("IMOEX", dates, mktK.kst, mktK.signal, "#1a2744").concat([
              trace("KST еда/IMOEX", dates, foodK.kst, "#8c2f2f", 1.15),
              trace("Signal еда/IMOEX", dates, foodK.signal, "#d97706", 1, "dot"),
            ]),
            hlines: [0],
          },
          { title: "Бакалея / производители", traces: [
            trace("Бакалея/производители", dates, ratio(grocery, producers), "#1a2744", 1.2, "solid", { hidden: true }),
          ] },
        ];
        if (filled(wheat) >= 40) {
          panels.push({
            title: "Пшеница",
            traces: [trace("WHEAT", dates, wheat, "#b89856", 1.2, "solid", { hidden: true })],
          });
        }
        drawPlot(foodChart.id, panels);
      });
    }

    if (state.step === "6b") {
      var credit = extra(pack, "rucbtrns");
      var hy = extra(pack, "rucbhytr");
      var ofzC = extra(pack, "rgbitr");
      if (filled(ofzC) < 80) ofzC = extra(pack, "rgbi");
      var spread = ratio(credit, ofzC);
      var spreadK = kstOf(ffill(spread));
      html += meaning("Кредитный спред здесь — отношение корпоративного индекса RUCBTRNS к ОФЗ RGBITR. Рост отношения значит, что кредитный риск берут охотнее, чем чистый госдолг. KST отношения показывает, ускоряется этот аппетит или гаснет. Это шаг внутри облигационного блока, не отдельная вкладка.");
      html += '<div class="pring-step-summary">' +
        card("RUCBTRNS/RGBITR", fmt(lastFinite(spread) && lastFinite(spread).v, 4)) +
        card("KST", kstSide(spreadK)) +
        card("HY", filled(hy) >= 40 ? "есть" : "нет") +
        "</div>";
      if (filled(credit) < 80) notes.push("RUCBTRNS короткий, кредитный шаг может быть пустым.");
      html += warn(notes);
      var credChart = plotCard("Кредит против ОФЗ");
      html += credChart.html;
      var lastSpread = lastFinite(spread);
      var spreadAvg = sma(ffill(spread), state.sma);
      html += reading(
        "RUCBTRNS/RGBITR " + fmt(lastSpread && lastSpread.v, 4) + ". " + kstSide(spreadK) + ".",
        "Отношение выше своей средней и KST выше Signal.",
        "Отношение ниже средней и KST ниже Signal.",
        lastSpread && spreadAvg[lastSpread.i] != null && lastSpread.v > spreadAvg[lastSpread.i] && kstAgrees(spreadK, true)
          ? "Кредитный риск подтверждают: корпоративные бумаги сильнее ОФЗ, KST отношения растёт."
          : (lastSpread && spreadAvg[lastSpread.i] != null && lastSpread.v < spreadAvg[lastSpread.i] && kstAgrees(spreadK, false)
            ? "Кредитный риск не подтверждают: ОФЗ сильнее корпоративных бумаг."
            : "Кредитный спред смешанный: отношение и KST не смотрят в одну сторону."),
        {
          numbers: kstExplain("KST кредита/ОФЗ", spreadK, "спреда") +
            " HY ряд: " + (filled(hy) >= 40 ? "есть" : "нет") + ".",
          meaning: lastSpread && spreadAvg[lastSpread.i] != null && lastSpread.v > spreadAvg[lastSpread.i] && kstAgrees(spreadK, true)
            ? "Корпоративные бумаги сильнее госдолга, аппетит к кредитному риску растёт. Это более рисковый облигационный фон."
            : (lastSpread && spreadAvg[lastSpread.i] != null && lastSpread.v < spreadAvg[lastSpread.i] && kstAgrees(spreadK, false)
              ? "ОФЗ сильнее корпоративных бумаг. Рынок уходит в качество, кредитный риск не берут."
              : "Отношение и KST спреда ещё спорят. Кредитный вывод переходный."),
          cycle: "Рост кредита относительно ОФЗ чаще совпадает с рисковой фазой. Бегство в ОФЗ — защита внутри облигаций.",
        }
      );
      jobs.push(function () {
        var tracesC = [
          trace("RUCBTRNS", dates, indexed(credit), "#1a2744", 1.3),
          trace("RGBITR", dates, indexed(ofzC), "#b89856", 1.15, "dot"),
        ];
        if (filled(hy) >= 40) tracesC.push(trace("RUCBHYTR", dates, indexed(hy), "#8c2f2f", 1.05));
        drawPlot(credChart.id, [
          { title: "База 100", traces: tracesC },
          { title: "Кредит / ОФЗ", traces: [
            trace("Отношение", dates, spread, "#1565c0", 1.25),
            trace("SMA " + state.sma, dates, spreadAvg, "#b89856", 1, "dot"),
          ] },
          { title: "KST спреда", traces: [
            trace("KST", dates, spreadK.kst, "#1a2744", 1.2),
            trace("Signal", dates, spreadK.signal, "#d97706", 1, "dot"),
          ], hlines: [0] },
        ]);
      });
    }

    if (state.step === "7b") {
      var summer = sectorBreadth(pack, SUMMER_KEYS);
      var winter = sectorBreadth(pack, WINTER_KEYS);
      var lastSum = lastFinite(summer);
      var lastWin = lastFinite(winter);
      var month = dates.length ? Number(String(dates[dates.length - 1]).slice(5, 7)) : 0;
      var season = month >= 5 && month <= 10 ? "лето" : "зима";
      html += meaning("Сезонная широта считает долю секторов, где длинный KST выше Signal (бычий моментум длинного цикла). Летняя корзина — нефть, металлы, финансы, транспорт и химия. Зимняя — потребительский сектор, электроэнергетика, недвижимость и IT. При короткой истории индекса используется укороченное окно KST.");
      html += '<div class="pring-step-summary">' +
        card("Сезон", season) +
        card("Летние, %", fmt(lastSum && lastSum.v, 1)) +
        card("Зимние, %", fmt(lastWin && lastWin.v, 1)) +
        "</div>";
      if (!lastSum || !lastWin) notes.push("Для длинного KST секторов нужна история примерно с 2018 года.");
      html += warn(notes);
      var seaChart = plotCard("Летняя и зимняя широта секторов");
      html += seaChart.html;
      html += reading(
        "Сейчас " + season + ". Летняя широта " + fmt(lastSum && lastSum.v, 1) +
          "%, зимняя " + fmt(lastWin && lastWin.v, 1) + "%.",
        "В свой сезон ведущая группа держит широту выше 50 и выше другой группы.",
        "Сезонная группа теряет большинство секторов с бычьим длинным KST.",
        season === "лето" && lastSum && lastWin && lastSum.v >= 50 && lastSum.v >= lastWin.v
          ? "Летние сектора подтверждают сезон: их длинный KST шире зимнего."
          : (season === "зима" && lastSum && lastWin && lastWin.v >= 50 && lastWin.v >= lastSum.v
            ? "Зимние сектора подтверждают сезон: их длинный KST шире летнего."
            : "Сезон и широта секторов пока не совпали."),
        {
          numbers: "Порог широты 50%. Летние " + fmt(lastSum && lastSum.v, 1) +
            "%, зимние " + fmt(lastWin && lastWin.v, 1) + "%.",
          meaning: season === "лето" && lastSum && lastWin && lastSum.v >= 50 && lastSum.v >= lastWin.v
            ? "В летние месяцы большинство летних секторов держат бычий длинный KST, и эта группа шире зимней."
            : (season === "зима" && lastSum && lastWin && lastWin.v >= 50 && lastWin.v >= lastSum.v
              ? "В зимние месяцы большинство зимних секторов держат бычий длинный KST, и эта группа шире летней."
              : "Календарный сезон и фактическая широта длинного KST ещё не совпали. Секторный фон смешанный."),
          cycle: "Сезон не заменяет цикл Принга. Он показывает, какие сектора внутри акций сейчас несут длинный импульс.",
        }
      );
      jobs.push(function () {
        drawPlot(seaChart.id, [
          { title: "Доля секторов с бычьим длинным KST, %", traces: [
            trace("Летние", dates, summer, "#8c2f2f", 1.25),
            trace("Зимние", dates, winter, "#1565c0", 1.25),
          ], hlines: [50] },
        ]);
      });
    }

    if (state.step === "7c") {
      var mcftr = extra(pack, "mcftr");
      var imoexT = ffill(((pack.inputs || {}).imoex) || []);
      var usedTr = filled(mcftr) >= 260 ? mcftr : imoexT;
      var cashT = ffill((((pack.inputs || {}).rates || {}).ruonia) || []);
      var trRoc = roc(usedTr, 210);
      var cashR = cashReturn(cashT, 210);
      var excess = trRoc.map(function (v, i) {
        if (v == null || cashR[i] == null) return null;
        return v - cashR[i];
      });
      var lastEx = lastFinite(excess);
      html += meaning("Total Return Принга — изменение полной доходности акций примерно за 10 месяцев минус доходность денежного рынка за тот же срок. MCFTR уже включает дивиденды. Если ряд короткий, берётся IMOEX и это прямо пишется в предупреждении. Плюс значит, что акции за 10 месяцев обогнали кэш.");
      html += '<div class="pring-step-summary">' +
        card("Ряд", filled(mcftr) >= 260 ? "MCFTR" : "IMOEX") +
        card("TR 10м", fmt(lastFinite(trRoc) && lastFinite(trRoc).v, 2) + "%") +
        card("Кэш 10м", fmt(lastFinite(cashR) && lastFinite(cashR).v, 2) + "%") +
        card("Избыток", fmt(lastEx && lastEx.v, 2) + "%") +
        "</div>";
      if (filled(mcftr) < 260) notes.push("MCFTR короткий, Total Return посчитан по IMOEX без дивидендов.");
      html += warn(notes);
      var trChart = plotCard("Total Return против кэша");
      html += trChart.html;
      html += reading(
        "Избыточная доходность за 10 месяцев " + fmt(lastEx && lastEx.v, 2) + "%.",
        "Избыток выше нуля и не разворачивается вниз.",
        "Избыток уходит ниже нуля: кэш обогнал полную доходность акций.",
        lastEx && lastEx.v > 0
          ? "Акции за 10 месяцев обогнали денежный рынок."
          : "Денежный рынок за 10 месяцев не слабее полной доходности акций.",
        {
          numbers: "Ряд " + (filled(mcftr) >= 260 ? "MCFTR" : "IMOEX") +
            ", полная доходность " + fmt(lastFinite(trRoc) && lastFinite(trRoc).v, 2) +
            "%, кэш " + fmt(lastFinite(cashR) && lastFinite(cashR).v, 2) + "%.",
          meaning: lastEx && lastEx.v > 0
            ? "За 10 месяцев акции с дивидендами обогнали денежный рынок. Держать акции имело смысл относительно кэша."
            : "За 10 месяцев кэш не слабее полной доходности акций. Премия за риск акций не подтверждена.",
          cycle: "Положительный Total Return поддерживает рисковую фазу. Отрицательный — аргумент в пользу защиты и кэша.",
        }
      );
      jobs.push(function () {
        drawPlot(trChart.id, [
          { title: "База 100", traces: [
            trace(filled(mcftr) >= 260 ? "MCFTR" : "IMOEX", dates, indexed(usedTr), "#1a2744", 1.35),
          ] },
          { title: "10 месяцев, %", traces: [
            trace("Полная доходность", dates, trRoc, "#1a2744", 1.2),
            trace("Кэш RUONIA", dates, cashR, "#b89856", 1.1, "dot"),
            trace("Избыток", dates, excess, "#1565c0", 1.25),
          ], hlines: [0] },
        ]);
      });
    }

    html += "</div>";
    root.innerHTML = html;
    bindErase(root);
    bindTools(root);
    var refresh = root.querySelector("#pringStepRefresh");
    if (refresh) {
      refresh.addEventListener("click", function () {
        readControls(root);
        renderStep(pack, root);
      });
    }
    var radarBtn = root.querySelector("#pringOpenRadar");
    if (radarBtn) {
      radarBtn.addEventListener("click", function () {
        if (window.MacroRadar && typeof window.MacroRadar.openMacroTab === "function") {
          window.MacroRadar.openMacroTab();
        }
      });
    }
    jobs.forEach(function (job) { job(); });
  }

  function checklistHtml(pack) {
    var dates = datesOf(pack);
    var rows = [];
    function add(step, text) {
      rows.push("<tr><td>" + escapeHtml(step) + "</td><td>" + escapeHtml(text) + "</td></tr>");
    }
    var lei = leiPack();
    var leiValues = alignLei(lei, dates);
    var leiKst = kstOf(leiValues);
    add("1. Макро и LEI", lei.change6m > 0 && kstAgrees(leiKst, true)
      ? "благоприятно: LEI растёт за 6 месяцев, KST выше нуля и выше Signal — опережающий фон поддерживает риск"
      : (sideOf(leiValues, sma(leiValues, state.sma)) === "ниже своей средней" && kstAgrees(leiKst, false)
        ? "неблагоприятно: LEI ниже средней, KST ниже нуля и ниже Signal — опережающий фон слабый"
        : "смешанно: LEI и KST ещё не смотрят в одну сторону"));
    var stageNow = stagePack(pack);
    add("1б. Стадии цикла", stageNow.last
      ? ("стадия " + stageNow.last.v + ": " + (STAGE_TEXT[stageNow.last.v] || ""))
      : "стадия ещё не определена");
    var barsNow = barometerPack(pack);
    var lastBarS = lastFinite(barsNow.stock);
    var lastBarB = lastFinite(barsNow.bond);
    var lastBarI = lastFinite(barsNow.infl);
    add("1в. Барометры", "акции " + fmt(lastBarS && lastBarS.v, 1) +
      ", облигации " + fmt(lastBarB && lastBarB.v, 1) +
      ", инфляция " + fmt(lastBarI && lastBarI.v, 1) +
      (lastBarS && lastBarS.v >= 50 ? "; акции выше 50" : "; акции не выше 50"));
    var fvNow = (window.DATA && window.DATA.financialVelocity) || {};
    var fvV = fvNow.verdict || {};
    add("1г. Темп рынков", fvV.headline
      ? (fvV.headline + (fvV.destination ? " · где торгуют: " + fvV.destination : ""))
      : "ряд темпа рынков ещё не готов");
    var ofz = extra(pack, "ofz10y");
    if (filled(ofz) < 40) ofz = extra(pack, "kbd10y");
    var ofzAvg = sma(ofz, state.sma);
    var ofzMom = roc(ofz, state.roc);
    var lastOfz = lastFinite(ofz);
    var lastMom = lastFinite(ofzMom);
    add("2. Деньги и ставки", lastOfz && ofzAvg[lastOfz.i] != null && lastMom && lastOfz.v < ofzAvg[lastOfz.i] && lastMom.v < 0
      ? "благоприятно: доходность ОФЗ снижается"
      : (lastOfz && ofzAvg[lastOfz.i] != null && lastMom && lastOfz.v > ofzAvg[lastOfz.i] && lastMom.v > 0
        ? "неблагоприятно: доходность ОФЗ растёт"
        : "смешанно: доходность и моментум расходятся"));
    var bnh = bondNetNewHigh(pack, dates);
    add("2б. Bond Net New High", bnhMeaning(bnh.bnh, bnh.sma).replace("Что это значит: ", ""));
    var cny = extra(pack, "cnyrub");
    var usd = extra(pack, "usdrub");
    var cnyKst = kstOf(cny);
    var usdKst = kstOf(usd);
    add("3. Валюты", sideOf(cny, sma(cny, state.sma)) === "выше своей средней" && sideOf(usd, sma(usd, state.sma)) === "выше своей средней" && kstAgrees(cnyKst, true) && kstAgrees(usdKst, true)
      ? "рубль слабеет к юаню и доллару, KST подтверждает"
      : "валютный сигнал смешанный или рубль крепнет");
    var rd = rubleDiffusion(pack, dates);
    var lastDiff = lastFinite(rd.diffusion);
    var lastRdSma = lastFinite(rd.sma);
    add("3б. Ruble Diffusion", lastDiff && lastRdSma && lastDiff.v >= lastRdSma.v
      ? "корзина подтверждает ослабление рубля"
      : "корзина не подтверждает ослабление рубля");
    var xau = extra(pack, "xau");
    if (filled(xau) < 40) xau = extra(pack, "gldrub");
    var goldKst = kstOf(xau);
    add("4. Золото", sideOf(xau, sma(xau, state.sma)) === "выше своей средней" && kstAgrees(goldKst, true)
      ? "защитный фон: золото выше средней, KST подтверждает"
      : "защитный фон золота не подтверждён");
    var crb = crbSeries(pack);
    var infl = ratio(crb.values, extra(pack, "rgbi"));
    var inflKst = kstOf(ffill(infl));
    var lastInfl = lastFinite(infl);
    var imoex = ffill(((pack.inputs || {}).imoex) || []);
    add("5. Сырьё и инфляция", lastInfl && sma(ffill(infl), state.sma)[lastInfl.i] != null && lastInfl.v > sma(ffill(infl), state.sma)[lastInfl.i] && kstAgrees(inflKst, true)
      ? "сырьё сильнее облигаций"
      : "сырьё не сильнее облигаций");
    var kLeadImoex = kstLong(imoex);
    var kLeadOfz = kstLong(extra(pack, "rgbitr"));
    var kLeadCrb = kstLong(crb.values);
    add("5б. Три KST", "акции: " + kstSide(kLeadImoex) + "; ОФЗ: " + kstSide(kLeadOfz) + "; сырьё: " + kstSide(kLeadCrb) +
      (kstAgrees(kLeadImoex, true)
        ? ". Ведёт длинный KST акций"
        : (kstAgrees(kLeadOfz, true)
          ? ". Ведёт длинный KST облигаций"
          : (kstAgrees(kLeadCrb, true) ? ". Ведёт длинный KST сырья" : ". Ни один рынок не держит полный бычий длинный KST"))));
    var foodNow = foodProxy(pack);
    var foodRsNow = ratio(foodNow, imoex);
    var mktMid = kstMid(imoex);
    var foodMid = kstMid(ffill(foodRsNow));
    var lastMidM = lastFinite(mktMid.kst);
    var lastMidF = lastFinite(foodMid.kst);
    var lastImoexMa = lastFinite(imoex);
    var ma40Now = sma(imoex, 200);
    var foodSignal = "нейтральный";
    if (lastMidM && lastMidF && lastImoexMa && ma40Now[lastImoexMa.i] != null) {
      if (lastMidM.v > lastMidF.v && lastImoexMa.v > ma40Now[lastImoexMa.i]) foodSignal = "бычий";
      else if (lastMidM.v < lastMidF.v && lastImoexMa.v < ma40Now[lastImoexMa.i]) foodSignal = "медвежий";
    }
    add("5в. Food Model", "сигнал " + foodSignal + ", корзина " + foodNamesUsed(pack).length + " бумаг");
    var conf = ratio(imoex, extra(pack, "rgbi"));
    var confKst = kstOf(ffill(conf));
    var lastConf = lastFinite(conf);
    add("6. Облигации vs акции", lastConf && sma(ffill(conf), state.sma)[lastConf.i] != null && lastConf.v > sma(ffill(conf), state.sma)[lastConf.i] && kstAgrees(confKst, true)
      ? "акции сильнее облигаций"
      : "акции не сильнее облигаций");
    var credNow = ratio(extra(pack, "rucbtrns"), extra(pack, "rgbitr"));
    var credKst = kstOf(ffill(credNow));
    add("6б. Кредитный спред", kstAgrees(credKst, true)
      ? "кредит сильнее ОФЗ, KST подтверждает"
      : "кредит не сильнее ОФЗ");
    var basket = ((pack.inputs || {}).basket) || {};
    var names = pack.basket || Object.keys(basket);
    var diff = diffusionFast(basket, names, dates, state.sma);
    var diffSma = sma(diff, 10);
    var lastDiff7 = lastFinite(diffSma);
    var lastImoex = lastFinite(imoex);
    var imoexAvg = sma(imoex, state.sma);
    add("7. Широта рынка", lastImoex && imoexAvg[lastImoex.i] != null && lastDiff7 && lastImoex.v > imoexAvg[lastImoex.i] && lastDiff7.v > 50
      ? "широта подтверждает IMOEX"
      : "широта не подтверждает рост IMOEX");
    var sumNow = lastFinite(sectorBreadth(pack, SUMMER_KEYS));
    var winNow = lastFinite(sectorBreadth(pack, WINTER_KEYS));
    add("7б. Сезон секторов", "лето " + fmt(sumNow && sumNow.v, 1) + "%, зима " + fmt(winNow && winNow.v, 1) + "%");
    var trNow = extra(pack, "mcftr");
    if (filled(trNow) < 260) trNow = imoex;
    var cashNow = ffill((((pack.inputs || {}).rates || {}).ruonia) || []);
    var exNow = lastFinite(roc(trNow, 210).map(function (v, i) {
      var cashPart = cashReturn(cashNow, 210)[i];
      return v == null || cashPart == null ? null : v - cashPart;
    }));
    add("7в. Total Return", exNow && exNow.v > 0
      ? "акции за 10 месяцев обогнали кэш"
      : "кэш не слабее полной доходности акций");
    return (
      '<div class="pring-checklist">' +
      "<p><b>Сводка шагов 1–7.</b> Сначала эта цепочка, затем сводный Score. Веса остаются 0.55 / 0.20 / 0.25. Каждая строка — автоматический вывод шага: что сейчас говорит индикатор и как это читать для цикла.</p>" +
      '<table><thead><tr><th>Шаг</th><th>Вывод для решения</th></tr></thead><tbody>' +
      rows.join("") +
      "</tbody></table></div>"
    );
  }

  function stepIndex(id) {
    for (var i = 0; i < STEPS.length; i++) if (STEPS[i].id === id) return i;
    return 0;
  }

  function showStep(host, pack, renderLegacy, step) {
    state.step = step;
    try { sessionStorage.setItem("pring-step", step); } catch (err) {}
    host.querySelectorAll(".pring-step-btn").forEach(function (btn) {
      btn.setAttribute(
        "aria-current",
        btn.getAttribute("data-step") === step ? "true" : "false"
      );
    });
    var now = host.querySelector("#pringStepNow");
    if (now) now.textContent = stepIndex(step) + 1 + " / " + STEPS.length;
    var prev = host.querySelector("#pringStepPrev");
    var next = host.querySelector("#pringStepNext");
    if (prev) prev.disabled = stepIndex(step) === 0;
    if (next) next.disabled = stepIndex(step) === STEPS.length - 1;
    var rangeBar = host.querySelector("#pringRangeBar");
    if (rangeBar) rangeBar.hidden = step === "8";
    var leiBtn = host.querySelector("#pringLeiKey");
    if (leiBtn) leiBtn.setAttribute("aria-pressed", step === "1" ? "true" : "false");
    var view = host.querySelector("#pringStepView");
    var legacy = host.querySelector("#pringLegacyHost");
    if (step === "8") {
      if (view) view.hidden = true;
      if (legacy) {
        legacy.hidden = false;
        if (!legacy.getAttribute("data-ready")) {
          renderLegacy(legacy);
          legacy.setAttribute("data-ready", "1");
        } else {
          applyRangeAll();
        }
        if (!legacy.querySelector(".pring-checklist")) {
          legacy.insertAdjacentHTML("afterbegin", checklistHtml(pack));
        }
      }
      return;
    }
    if (legacy) legacy.hidden = true;
    if (view) {
      view.hidden = false;
      renderStep(pack, view);
    }
  }

  function attach(host, pack, renderLegacy) {
    if (!host || !pack) return;
    var nav = STEPS.map(function (step) {
      return '<button type="button" class="pring-step-btn" data-step="' + step.id + '">' + escapeHtml(step.title) + "</button>";
    }).join("");
    try {
      var saved = sessionStorage.getItem("pring-step");
      if (saved && isSentimentStep(saved)) {
        try {
          sessionStorage.removeItem("pring-step");
        } catch (err2) {}
        state.step = "1";
      } else if (saved && stepIndex(saved) >= 0 && STEPS[stepIndex(saved)].id === saved) {
        state.step = saved;
      }
    } catch (err) {}
    host.innerHTML =
      '<div class="pring-steps">' +
      '<div class="pring-steps-head">' +
      '<p class="pring-steps-title">Разбор рынка сверху вниз</p>' +
      '<div class="pring-step-walk">' +
      '<button type="button" id="pringStepPrev">Назад</button>' +
      '<span id="pringStepNow">1 / 10</span>' +
      '<button type="button" id="pringStepNext">Далее</button>' +
      "</div></div>" +
      '<div class="pring-step-rail">' +
      '<button type="button" class="pring-lei-btn" id="pringLeiKey">LEI</button>' +
      nav +
      "</div>" +
      '<p class="pring-sentiment-link hint">Настроение · Swenlin (BPI, позиционирование, RVI, PCR) — ' +
      '<a href="#sentiment-breadth" id="pringGoSentiment">открыть вкладку 13 «Ширина и настроение»</a>.</p>' +
      '<div class="pring-range" id="pringRangeBar">' +
      '<button type="button" data-pring-range="6m">6м</button>' +
      '<button type="button" data-pring-range="1y">1г</button>' +
      '<button type="button" data-pring-range="all">всё</button>' +
      '<button type="button" data-pring-range="reset">↺</button>' +
      '<span>окно истории · оси цены и индикаторов вместе</span>' +
      "</div></div>" +
      '<div class="pring-step-view" id="pringStepView"></div>' +
      '<div class="pring-legacy" id="pringLegacyHost" hidden></div>';
    host.querySelectorAll(".pring-step-btn").forEach(function (btn) {
      btn.addEventListener("click", function () {
        showStep(host, pack, renderLegacy, btn.getAttribute("data-step"));
      });
    });
    var goSh = host.querySelector("#pringGoSentiment");
    if (goSh) {
      goSh.addEventListener("click", function (ev) {
        ev.preventDefault();
        if (window.SentimentHub && typeof window.SentimentHub.navigateTo === "function") {
          window.SentimentHub.navigateTo("breadth");
          return;
        }
        var hub = document.getElementById("isSentimentHub");
        if (hub) hub.scrollIntoView({ behavior: "smooth", block: "start" });
      });
    }
    var prevBtn = host.querySelector("#pringStepPrev");
    var nextBtn = host.querySelector("#pringStepNext");
    if (prevBtn) {
      prevBtn.addEventListener("click", function () {
        var i = stepIndex(state.step);
        if (i > 0) showStep(host, pack, renderLegacy, STEPS[i - 1].id);
      });
    }
    if (nextBtn) {
      nextBtn.addEventListener("click", function () {
        var i = stepIndex(state.step);
        if (i < STEPS.length - 1) showStep(host, pack, renderLegacy, STEPS[i + 1].id);
      });
    }
    var leiBtn = host.querySelector("#pringLeiKey");
    if (leiBtn) {
      leiBtn.addEventListener("click", function () {
        showStep(host, pack, renderLegacy, "1");
        var summary = host.querySelector("#pringLeiSummary");
        if (summary) summary.scrollIntoView({ behavior: "smooth", block: "start" });
      });
    }
    bindRange(host);
    showStep(host, pack, renderLegacy, state.step || "1");
  }

  window.PringSteps = {
    attach: attach,
    plotShell: plotShell,
    drawPlot: drawPlot,
    bindTools: bindTools,
    bindErase: bindErase,
    applyChartRange: applyChartRange,
    syncRangeFrom: syncRangeFrom,
    checklistHtml: checklistHtml,
  };
})();
