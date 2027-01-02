/* Чтение рядов из DATA по каталогу series_catalog (+ выравнивание TimeAlign). */
(function (global) {
  "use strict";

  function dataRoot() {
    return global.DATA || (global.window && global.window.DATA) || null;
  }

  function catalog() {
    var d = dataRoot();
    return (d && d.seriesCatalog) || { version: 1, series: [] };
  }

  function normalizeDay(stamp) {
    var s = String(stamp || "").trim();
    if (!s) return "";
    if (/^\d{4}-\d{2}$/.test(s)) return s + "-01";
    return s.slice(0, 10);
  }

  function getPath(obj, path) {
    var cur = obj;
    var parts = String(path || "").split(".");
    for (var i = 0; i < parts.length; i++) {
      if (cur == null) return null;
      cur = cur[parts[i]];
    }
    return cur;
  }

  function substitute(path, ctx) {
    return String(path || "").replace(/\{ticker\}/g, (ctx && ctx.ticker) || "IMOEX");
  }

  function pairedArrays(payload, spec) {
    var dateKey = spec.dateField || "dates";
    var valKey = spec.valueField || "value";
    var dates = payload[dateKey] || payload.dates || [];
    var values = payload[valKey] || payload.values || [];
    var times = [];
    var out = [];
    for (var i = 0; i < dates.length; i++) {
      if (dates[i] == null || values[i] == null) continue;
      times.push(normalizeDay(dates[i]));
      out.push(Number(values[i]));
    }
    return { times: times, values: out };
  }

  function datedict(payload) {
    var times = [];
    var values = [];
    if (!payload || typeof payload !== "object" || Array.isArray(payload)) {
      return { times: times, values: values };
    }
    Object.keys(payload)
      .sort()
      .forEach(function (k) {
        if (payload[k] == null) return;
        times.push(normalizeDay(k));
        values.push(Number(payload[k]));
      });
    return { times: times, values: values };
  }

  function rowTimeValue(row, spec) {
    if (!row) return null;
    var vf = spec && spec.valueField ? spec.valueField : "value";
    var t = row.time || row.date || row.t || row.d || row.as_of || row.month;
    var v =
      row[vf] != null
        ? row[vf]
        : row.value != null
          ? row.value
          : row.v != null
            ? row.v
            : row.close != null
              ? row.close
              : null;
    if (t == null || v == null) return null;
    return { time: normalizeDay(t), value: Number(v) };
  }

  function extractPoints(payload, spec) {
    if (!payload) return { times: [], values: [] };
    var times = [];
    var values = [];
    var fmt = (spec && spec.format) || "";
    spec = spec || {};

    if (fmt === "datedict") return datedict(payload);

    if (fmt === "chart_dv" && payload.chart && Array.isArray(payload.chart.series)) {
      return extractPoints(payload.chart.series, { format: "dv_rows", valueField: spec.valueField });
    }

    if (fmt === "macro_indicator_chart" && Array.isArray(payload)) {
      var key = spec.seriesKey || spec.series_key;
      var ind = key
        ? payload.find(function (x) {
            return x && (x.id === key || x.key === key);
          })
        : payload[0];
      if (ind && ind.chart) {
        return extractPoints(ind.chart.series, { format: "dv_rows", valueField: spec.valueField });
      }
      return { times: [], values: [] };
    }

    if (fmt === "date_arrays" || (payload.dates && Array.isArray(payload.dates))) {
      return pairedArrays(payload, spec);
    }

    if (fmt === "history" && Array.isArray(payload)) {
      payload.forEach(function (row) {
        var pv = rowTimeValue(row, spec);
        if (!pv) return;
        times.push(pv.time);
        values.push(pv.value);
      });
      return { times: times, values: values };
    }

    if (fmt === "dv_rows" || Array.isArray(payload)) {
      (payload || []).forEach(function (row) {
        var pv = rowTimeValue(row, spec);
        if (!pv) return;
        times.push(pv.time);
        values.push(pv.value);
      });
      return { times: times, values: values };
    }

    if (payload.history && Array.isArray(payload.history)) {
      return extractPoints(payload.history, spec);
    }
    if (payload.series && Array.isArray(payload.series)) {
      var seriesKey = spec.seriesKey || spec.series_key;
      var row = seriesKey
        ? payload.series.find(function (s) {
            return s && (s.id === seriesKey || s.key === seriesKey || s.name === seriesKey);
          })
        : payload.series[0];
      if (row && row.points) return extractPoints(row.points, spec);
      if (row && row.data) return extractPoints(row.data, spec);
      if (Array.isArray(payload.series) && payload.series[0] && payload.series[0].d != null) {
        return extractPoints(payload.series, { format: "dv_rows", valueField: spec.valueField });
      }
    }
    return { times: [], values: [] };
  }

  function resolveLeiSeries(d) {
    if (global.MacroRadar && typeof global.MacroRadar.calculateRussianLEI === "function") {
      var lei = global.MacroRadar.calculateRussianLEI((d && d.macroRadar) || {});
      if (lei && lei.series && lei.series.length) {
        return {
          times: lei.series.map(function (p) {
            return normalizeDay(p.time);
          }),
          values: lei.series.map(function (p) {
            return Number(p.value);
          }),
        };
      }
    }
    return { times: [], values: [] };
  }

  function resolveSeriesId(id, ctx) {
    var cat = catalog();
    var spec = (cat.series || []).find(function (s) {
      return s && s.id === id;
    });
    if (!spec) return { ok: false, error: "нет в каталоге: " + id };
    if (spec.compute) {
      return {
        ok: true,
        id: id,
        label: spec.label || id,
        role: spec.role || "line",
        cadence: spec.cadence || "D",
        compute: spec.compute,
        spec: spec,
      };
    }
    var d = dataRoot();
    var raw = { times: [], values: [] };

    if (id === "macro.lei" || spec.format === "lei_compute") {
      raw = resolveLeiSeries(d);
    } else {
      var path = substitute(spec.dataPath, ctx);
      var node = getPath(d, path);

      if (spec.format === "sector_bpi" && Array.isArray(node) && spec.sectorId) {
        var sec = node.find(function (s) {
          return s && s.id === spec.sectorId;
        });
        node = sec && sec.series ? sec.series : null;
      }

      if (spec.tickerScoped && ctx && ctx.ticker && node && typeof node === "object" && !Array.isArray(node)) {
        node = node[ctx.ticker] || node[ctx.ticker.toUpperCase()];
      }

      if (spec.format === "macro_indicator_chart" && node && !Array.isArray(node) && node.indicators) {
        node = node.indicators;
      }

      raw = extractPoints(node, spec);
    }

    if (!raw.times.length) return { ok: false, error: "пустой ряд: " + id, spec: spec };
    var calendar =
      ctx && ctx.calendar && ctx.calendar.length
        ? ctx.calendar
        : global.TimeAlign && ctx && ctx.bars
          ? global.TimeAlign.calendarFromBars(ctx.bars)
          : raw.times;
    var aligned =
      global.TimeAlign && calendar.length
        ? global.TimeAlign.alignSeries(calendar, {
            times: raw.times,
            values: raw.values,
            cadence: spec.cadence || "D",
          })
        : raw.values;
    return {
      ok: true,
      id: id,
      label: spec.label || id,
      role: spec.role || "line",
      cadence: spec.cadence || "D",
      times: calendar,
      values: aligned,
    };
  }

  function listSeries(filter) {
    var all = catalog().series || [];
    if (!filter) return all.slice();
    return all.filter(function (s) {
      return (s.tags || []).indexOf(filter) >= 0 || s.role === filter;
    });
  }

  global.SeriesResolver = {
    catalog: catalog,
    resolve: resolveSeriesId,
    list: listSeries,
  };
})(typeof window !== "undefined" ? window : globalThis);