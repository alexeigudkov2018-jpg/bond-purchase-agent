/* Привязка рядов с разным шагом (день / неделя / месяц) к календарю свечей. */
(function (global) {
  "use strict";

  function dayKey(stamp) {
    return String(stamp || "").slice(0, 10);
  }

  function mondayKey(stamp) {
    var dt = new Date(dayKey(stamp) + "T12:00:00Z");
    if (Number.isNaN(dt.getTime())) return dayKey(stamp);
    var day = dt.getUTCDay();
    var shift = (day + 6) % 7;
    dt.setUTCDate(dt.getUTCDate() - shift);
    return dt.toISOString().slice(0, 10);
  }

  function monthKey(stamp) {
    return String(stamp || "").slice(0, 7);
  }

  function toMap(times, values) {
    var map = Object.create(null);
    (times || []).forEach(function (t, i) {
      var k = dayKey(t);
      if (!k) return;
      map[k] = values[i];
    });
    return map;
  }

  function toWeekMap(times, values) {
    var map = Object.create(null);
    (times || []).forEach(function (t, i) {
      var k = mondayKey(t);
      if (!k) return;
      map[k] = values[i];
    });
    return map;
  }

  function toMonthMap(times, values) {
    var map = Object.create(null);
    (times || []).forEach(function (t, i) {
      var k = monthKey(t);
      if (!k) return;
      map[k] = values[i];
    });
    return map;
  }

  /**
   * @param {string[]} targetTimes — календарь якоря (даты свечей)
   * @param {object} source — { times, values, cadence: D|W|M }
   */
  function alignSeries(targetTimes, source) {
    var cadence = (source && source.cadence) || "D";
    var values = source && source.values ? source.values : [];
    var times = source && source.times ? source.times : [];
    var map;
    if (cadence === "W") map = toWeekMap(times, values);
    else if (cadence === "M") map = toMonthMap(times, values);
    else map = toMap(times, values);
    var out = new Array(targetTimes.length).fill(null);
    var last = null;
    targetTimes.forEach(function (t, i) {
      var key =
        cadence === "W" ? mondayKey(t) : cadence === "M" ? monthKey(t) : dayKey(t);
      if (map[key] != null) last = map[key];
      out[i] = last;
    });
    return out;
  }

  function calendarFromBars(bars) {
    return (bars || []).map(function (b) {
      return b.time || b.t || b.date;
    });
  }

  global.TimeAlign = {
    dayKey: dayKey,
    mondayKey: mondayKey,
    monthKey: monthKey,
    alignSeries: alignSeries,
    calendarFromBars: calendarFromBars
  };
})(typeof window !== "undefined" ? window : globalThis);