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
      times.push(String(dates[i]));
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
        times.push(String(k));
        values.push(Number(payload[k]));
      });
    return { times: times, values: values };
  }

  function extractPoints(payload, spec) {
    if (!payload) return { times: [], values: [] };
    var times = [];
    var values = [];
    var fmt = spec.format || "";

    if (fmt === "datedict") return datedict(payload);

    if (fmt === "date_arrays" || (payload.dates && Array.isArray(payload.dates))) {
      return pairedArrays(payload, spec);
    }

    if (fmt === "history" && Array.isArray(payload)) {
      payload.forEach(function (row) {
        if (!row) return;
        var t = row.date || row.time || row.as_of;
        var v = row[spec.valueField || "value"];
        if (t == null || v == null) return;
        times.push(String(t));
        values.push(Number(v));
      });
      return { times: times, values: values };
    }

    if (Array.isArray(payload)) {
      payload.forEach(function (row) {
        if (!row) return;
        var t = row.time || row.date || row.t || row.as_of;
        var v =
          row[spec.valueField || "value"] != null
            ? row[spec.valueField || "value"]
            : row.close != null
              ? row.close
              : row.v;
        if (t == null || v == null) return;
        times.push(String(t));
        values.push(Number(v));
      });
      return { times: times, values: values };
    }
    if (payload.history && Array.isArray(payload.history)) {
      return extractPoints(payload.history, spec);
    }
    if (payload.series && Array.isArray(payload.series)) {
      var key = spec.seriesKey;
      var row = key
        ? payload.series.find(function (s) {
            return s && (s.id === key || s.key === key || s.name === key);
          })
        : payload.series[0];
      if (row && row.points) return extractPoints(row.points, spec);
      if (row && row.data) return extractPoints(row.data, spec);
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
        spec: spec
      };
    }
    var d = dataRoot();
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
    var raw = extractPoints(node, spec);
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
            cadence: spec.cadence || "D"
          })
        : raw.values;
    return {
      ok: true,
      id: id,
      label: spec.label || id,
      role: spec.role || "line",
      cadence: spec.cadence || "D",
      times: calendar,
      values: aligned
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
    list: listSeries
  };
})(typeof window !== "undefined" ? window : globalThis);