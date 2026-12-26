/* Панель Принга по акции: несколько индикаторов и скользящие.
   Живёт на вкладке «Индексы и акции», без новой вкладки.
   Вердикт — чтение модели, не заявка на сделку. */
(function (global) {
  "use strict";

  var SECTOR_OF = {
    LKOH: "MOEXOG", ROSN: "MOEXOG", GAZP: "MOEXOG", NVTK: "MOEXOG", SIBN: "MOEXOG", SURG: "MOEXOG", SNGS: "MOEXOG", SNGSP: "MOEXOG", TATN: "MOEXOG", TATNP: "MOEXOG", BANE: "MOEXOG", BANEP: "MOEXOG",
    SBER: "MOEXFN", SBERP: "MOEXFN", VTBR: "MOEXFN", T: "MOEXFN", MOEX: "MOEXFN",
    GMKN: "MOEXMM", CHMF: "MOEXMM", NLMK: "MOEXMM", MAGN: "MOEXMM", PLZL: "MOEXMM", ALRS: "MOEXMM", RUAL: "MOEXMM", MTLR: "MOEXMM", RASP: "MOEXMM",
    MGNT: "MOEXCN", FIVE: "MOEXCN", X5: "MOEXCN", MVID: "MOEXCN", BELU: "MOEXCN", LENT: "MOEXCN",
    MTSS: "MOEXTL", RTKM: "MOEXTL", RTKMP: "MOEXTL",
    PHOR: "MOEXCH", AKRN: "MOEXCH", ENPG: "MOEXCH",
    IRAO: "MOEXEU", HYDR: "MOEXEU", FEES: "MOEXEU", UPRO: "MOEXEU", OGKB: "MOEXEU", TGKA: "MOEXEU", MSNG: "MOEXEU",
    AFLT: "MOEXTN", NMTP: "MOEXTN", FLOT: "MOEXTN", TRNFP: "MOEXTN",
    YDEX: "MOEXIT", OZON: "MOEXIT", POSI: "MOEXIT", VKCO: "MOEXIT", HEAD: "MOEXIT", ASTR: "MOEXIT", DIAS: "MOEXIT", SOFL: "MOEXIT",
    PIKK: "MOEXRE", SMLT: "MOEXRE", LSRG: "MOEXRE"
  };

  var SECTOR_TITLE = {
    MOEXOG: "нефть и газ", MOEXFN: "финансы", MOEXMM: "металлы и добыча", MOEXCN: "потребительский",
    MOEXTL: "телеком", MOEXCH: "химия", MOEXEU: "электроэнергетика", MOEXTN: "транспорт", MOEXIT: "IT",
    MOEXRE: "недвижимость"
  };

  var SHORT = { roc: [10, 15, 20, 30], sma: [10, 10, 10, 15], signal: 9 };
  var INTER = { roc: [10, 13, 15, 20], sma: [10, 13, 15, 20], signal: 9 };
  var LONG = { roc: [9, 12, 18, 24], sma: [6, 6, 6, 9], signal: 9 };

  var state = { ticker: "SBER", filter: "all", scan: null, scanning: false };

  function pageData() {
    return (typeof DATA !== "undefined" && DATA) || global.DATA || null;
  }

  function num(v) {
    if (v == null || v === "") return null;
    var n = Number(v);
    return Number.isFinite(n) ? n : null;
  }

  function fmt(v, digits) {
    var n = num(v);
    if (n == null) return "—";
    return n.toFixed(digits == null ? 1 : digits);
  }

  function escapeHtml(s) {
    return String(s == null ? "" : s)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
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

  function ema(values, window) {
    var out = new Array(values.length).fill(null);
    if (values.length < window) return out;
    var seed = 0;
    for (var i = 0; i < window; i++) {
      if (values[i] == null) return out;
      seed += values[i];
    }
    var prev = seed / window;
    out[window - 1] = prev;
    var a = 2 / (window + 1);
    for (var j = window; j < values.length; j++) {
      if (values[j] == null) {
        out[j] = prev;
        continue;
      }
      prev = a * values[j] + (1 - a) * prev;
      out[j] = prev;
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

  function kstOf(close, spec) {
    var kst = new Array(close.length).fill(0);
    var ready = new Array(close.length).fill(true);
    spec.roc.forEach(function (rocN, idx) {
      var part = sma(roc(close, rocN), spec.sma[idx]);
      for (var i = 0; i < close.length; i++) {
        if (part[i] == null) ready[i] = false;
        else kst[i] += part[i] * (idx + 1);
      }
    });
    for (var i = 0; i < kst.length; i++) if (!ready[i]) kst[i] = null;
    return { kst: kst, signal: sma(kst, spec.signal) };
  }

  function specialK(close) {
    var spec = [
      [10, 10, 1], [15, 10, 2], [20, 10, 3], [30, 15, 4],
      [40, 50, 1], [65, 65, 2], [75, 75, 3], [100, 100, 4],
      [195, 130, 1], [265, 130, 2], [390, 130, 3], [530, 195, 4]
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
    return { spk: out, signal: sma(sma(out, 100), 100) };
  }

  function sectorLagDays(sectorDate, stockDate) {
    if (!sectorDate || !stockDate || sectorDate >= stockDate) return 0;
    var a = new Date(sectorDate + "T00:00:00Z").getTime();
    var b = new Date(stockDate + "T00:00:00Z").getTime();
    if (!Number.isFinite(a) || !Number.isFinite(b)) return 0;
    return Math.round((b - a) / 86400000);
  }

  function lastFinite(values) {
    for (var i = values.length - 1; i >= 0; i--) {
      if (values[i] != null && Number.isFinite(values[i])) return values[i];
    }
    return null;
  }

  function tail(values, n) {
    if (!values || values.length <= n) return values || [];
    return values.slice(values.length - n);
  }

  function isWeekend(stamp) {
    var day = new Date(stamp + "T00:00:00Z").getUTCDay();
    return day === 0 || day === 6;
  }

  function seriesOf(ticker) {
    var data = pageData() || {};
    var candles = data.candles || {};
    var hist = ((candles.history || {})[ticker] || []).map(function (row) {
      return { time: String(row.time || row.date || ""), close: num(row.close) };
    }).filter(function (row) { return row.time && row.close != null && !isWeekend(row.time); });
    if (hist.length) return hist;
    return ((candles.bars || {})[ticker] || []).map(function (row) {
      return { time: String(row.time || ""), close: num(row.close) };
    }).filter(function (row) { return row.time && row.close != null && !isWeekend(row.time); });
  }

  function volumeOf(ticker) {
    var data = pageData() || {};
    var bars = (((data.candles || {}).bars || {})[ticker] || []);
    var closes = {};
    seriesOf(ticker).forEach(function (row) { closes[row.time] = row.close; });
    var rows = bars.map(function (row) {
      return { time: String(row.time || ""), volume: num(row.volume), close: closes[String(row.time || "")] };
    }).filter(function (row) {
      return row.time && row.volume != null && row.volume > 0 && !isWeekend(row.time);
    });
    var ordered = rows.map(function (row) { return row.volume; }).slice().sort(function (a, b) { return a - b; });
    var median = ordered.length ? ordered[Math.floor(ordered.length / 2)] : null;
    return rows.map(function (row) {
      var volume = row.volume;
      // В ряде объёма иногда смешаны штуки и рубли. Мелкие точки переводим в рубли через цену.
      if (median && volume < median / 25 && row.close) volume = volume * row.close;
      return { time: row.time, volume: volume };
    });
  }

  function align(a, b) {
    var map = {};
    b.forEach(function (row) { map[row.time] = row.close; });
    var dates = [];
    var left = [];
    var right = [];
    a.forEach(function (row) {
      if (map[row.time] == null) return;
      dates.push(row.time);
      left.push(row.close);
      right.push(map[row.time]);
    });
    return { dates: dates, left: left, right: right };
  }

  function ratio(left, right) {
    return left.map(function (v, i) {
      return right[i] ? (v / right[i]) * 100 : null;
    });
  }

  function resample(dates, values, kind) {
    var outD = [];
    var outV = [];
    var key = null;
    for (var i = 0; i < dates.length; i++) {
      var stamp = dates[i];
      var next = kind === "month" ? stamp.slice(0, 7) : weekKey(stamp);
      if (key == null) key = next;
      if (next !== key) {
        key = next;
      }
      if (!outD.length || (kind === "month" ? outD[outD.length - 1].slice(0, 7) : weekKey(outD[outD.length - 1])) !== next) {
        outD.push(stamp);
        outV.push(values[i]);
      } else {
        outD[outD.length - 1] = stamp;
        outV[outV.length - 1] = values[i];
      }
    }
    return { dates: outD, values: outV };
  }

  function weekKey(stamp) {
    var dt = new Date(stamp + "T00:00:00Z");
    var day = dt.getUTCDay() || 7;
    dt.setUTCDate(dt.getUTCDate() + 4 - day);
    var yearStart = new Date(Date.UTC(dt.getUTCFullYear(), 0, 1));
    var week = Math.ceil((((dt - yearStart) / 86400000) + 1) / 7);
    return dt.getUTCFullYear() + "-W" + week;
  }

  function marketGate() {
    var data = pageData() || {};
    var latest = (((data.indicesStocks || {}).pring || {}).latest) || {};
    var signal = latest.signal || "";
    return {
      signal: signal || "нет среза",
      open: signal.indexOf("LONG") === 0,
      asOf: latest.as_of || ((data.indicesStocks || {}).as_of) || ""
    };
  }

  function equityTickers() {
    var data = pageData() || {};
    var group = (((data.candles || {}).groups || {}).equities || {}).tickers || [];
    if (group.length) return group.slice();
    return ((data.candles || {}).tickers || []).filter(function (t) {
      return seriesOf(t).length > 80 && t !== "IMOEX";
    });
  }

  function tone(ok, missing) {
    if (missing) return "wait";
    return ok ? "yes" : "no";
  }

  function analyze(ticker) {
    var stock = seriesOf(ticker);
    var imoex = seriesOf("IMOEX");
    var sector = SECTOR_OF[ticker] || "";
    var sectorSeries = sector ? seriesOf(sector) : [];
    var gate = marketGate();
    if (stock.length < 60 || imoex.length < 60) {
      return { ticker: ticker, error: "мало истории", gate: gate };
    }
    var dates = stock.map(function (r) { return r.time; });
    var close = stock.map(function (r) { return r.close; });
    var sma50 = sma(close, 50);
    var sma200 = sma(close, 200);
    var shortK = kstOf(close, SHORT);
    var weekly = resample(dates, close, "week");
    var monthly = resample(dates, close, "month");
    var interK = kstOf(weekly.values, INTER);
    var longK = kstOf(monthly.values, LONG);
    var sp = specialK(close);

    var vsMkt = align(stock, imoex);
    var rsMkt = ratio(vsMkt.left, vsMkt.right);
    var rsK = kstOf(rsMkt, SHORT);

    var secPack = null;
    if (sectorSeries.length >= 80) {
      var vsSec = align(stock, sectorSeries);
      var weeklyRs = resample(vsSec.dates, ratio(vsSec.left, vsSec.right), "week");
      secPack = {
        id: sector,
        title: SECTOR_TITLE[sector] || sector,
        dates: weeklyRs.dates,
        rs: weeklyRs.values,
        ema10: ema(weeklyRs.values, 10),
        ema65: ema(weeklyRs.values, 65),
        lastDate: weeklyRs.dates.length ? weeklyRs.dates[weeklyRs.dates.length - 1] : ""
      };
    }

    var volRows = volumeOf(ticker);
    var vol = volRows.map(function (r) { return r.volume; });
    var volFast = sma(vol, 10);
    var volSlow = sma(vol, 25);
    var vo = vol.map(function (_, i) {
      if (volFast[i] == null || !volSlow[i]) return null;
      return (volFast[i] / volSlow[i] - 1) * 100;
    });

    var last = {
      date: dates[dates.length - 1],
      px: close[close.length - 1],
      sma50: lastFinite(sma50),
      sma200: lastFinite(sma200),
      short: lastFinite(shortK.kst),
      shortSig: lastFinite(shortK.signal),
      inter: lastFinite(interK.kst),
      interSig: lastFinite(interK.signal),
      long: lastFinite(longK.kst),
      longSig: lastFinite(longK.signal),
      spk: lastFinite(sp.spk),
      spkSig: lastFinite(sp.signal),
      rsKst: lastFinite(rsK.kst),
      rsSig: lastFinite(rsK.signal),
      rs: secPack ? lastFinite(secPack.rs) : null,
      ema10: secPack ? lastFinite(secPack.ema10) : null,
      ema65: secPack ? lastFinite(secPack.ema65) : null,
      vo: lastFinite(vo)
    };

    var checks = [];
    function add(name, ok, missing, text) {
      checks.push({ name: name, ok: !!ok, missing: !!missing, text: text, tone: tone(ok, missing) });
    }
    add("0. Рынок", gate.open, !gate.signal || gate.signal === "нет среза", gate.open ? "акции" : gate.signal);
    var trendMissing = last.sma50 == null || last.sma200 == null;
    add("1. Тренд", last.px > last.sma50 && last.px > last.sma200, trendMissing,
      trendMissing ? "мало истории" : (last.px > last.sma50 && last.px > last.sma200 ? "выше SMA 50 и 200" : "ниже SMA 50 и 200"));
    add("2. Короткий KST", last.short != null && last.shortSig != null && last.short > last.shortSig, last.short == null || last.shortSig == null,
      last.short == null ? "мало истории" : fmt(last.short) + " / " + fmt(last.shortSig));
    add("3. Средний KST", last.inter != null && last.interSig != null && last.inter > last.interSig, last.inter == null || last.interSig == null,
      last.inter == null || last.interSig == null ? "мало истории" : fmt(last.inter) + " / " + fmt(last.interSig));
    add("4. Длинный KST", last.long != null && last.longSig != null && last.long > last.longSig, last.long == null || last.longSig == null,
      last.long == null || last.longSig == null ? "мало истории" : fmt(last.long) + " / " + fmt(last.longSig));
    add("5. Special K", last.spk != null && last.spkSig != null && last.spk > last.spkSig, last.spk == null || last.spkSig == null,
      last.spk == null ? "мало истории" : (last.spkSig == null ? fmt(last.spk) + " / мало истории" : fmt(last.spk) + " / " + fmt(last.spkSig)));
    add("6. KST силы", last.rsKst != null && last.rsSig != null && last.rsKst > last.rsSig, last.rsKst == null || last.rsSig == null,
      last.rsKst == null ? "мало истории" : fmt(last.rsKst) + " / " + fmt(last.rsSig));
    var secMissing = !secPack || last.rs == null || last.ema65 == null || last.ema10 == null;
    var secText = "сектор не задан";
    if (sector && !secPack) secText = "нет ряда " + sector;
    else if (secPack && last.ema65 == null) secText = "EMA 65 ещё нет";
    else if (!secMissing) secText = last.rs > last.ema65 ? "выше EMA 65" : "ниже EMA 65";
    add("7. Сила к сектору", !secMissing && last.rs > last.ema65 && last.ema10 > last.ema65, secMissing, secText);
    add("8. Объём", last.vo != null && last.vo > 0, last.vo == null, last.vo == null ? "мало истории" : fmt(last.vo));

    var known = checks.filter(function (c) { return !c.missing && c.name !== "0. Рынок"; });
    var yes = known.filter(function (c) { return c.ok; }).length;
    var verdict = "ЖДАТЬ";
    var note = "Индикаторы бумаги расходятся, система ждёт совпадения.";
    if (known.length && yes <= Math.floor(known.length / 3)) {
      verdict = "СЛАБОСТЬ";
      note = "Большая часть индикаторов бумаги слабая.";
    } else if (gate.open && known.length >= 6 && yes === known.length) {
      verdict = "СОГЛАСИЕ БУМАГИ";
      note = "Рынок и индикаторы бумаги смотрят в одну сторону.";
    } else if (!gate.open && yes >= Math.ceil(known.length * 0.6)) {
      verdict = "ЖДАТЬ";
      note = "Бумага держится лучше рынка, рыночный фильтр пока закрыт.";
    } else if (!gate.open) {
      note = "Рыночный фильтр закрыт, основной фон бумаги слабый.";
      if (yes <= Math.floor(known.length / 2)) verdict = "СЛАБОСТЬ";
    }

    return {
      ticker: ticker,
      gate: gate,
      sector: sector,
      last: last,
      checks: checks,
      verdict: verdict,
      note: note,
      yes: yes,
      known: known.length,
      charts: {
        dates: dates,
        close: close,
        sma50: sma50,
        sma200: sma200,
        short: shortK.kst,
        shortSig: shortK.signal,
        interDates: weekly.dates,
        inter: interK.kst,
        interSig: interK.signal,
        longDates: monthly.dates,
        long: longK.kst,
        longSig: longK.signal,
        spk: sp.spk,
        spkSig: sp.signal,
        rsDates: vsMkt.dates,
        rsKst: rsK.kst,
        rsSig: rsK.signal,
        sector: secPack,
        voDates: volRows.map(function (r) { return r.time; }),
        vo: vo
      }
    };
  }

  function line(values, color, w, h, pad, ymin, ymax, dash) {
    var n = values.length;
    var pts = [];
    for (var i = 0; i < n; i++) {
      var v = values[i];
      if (v == null || !Number.isFinite(v)) continue;
      var x = pad + (n === 1 ? 0 : i / (n - 1)) * (w - pad * 2);
      var y = pad + (1 - (v - ymin) / (ymax - ymin || 1)) * (h - pad * 2);
      pts.push(x.toFixed(1) + "," + y.toFixed(1));
    }
    return '<polyline fill="none" stroke="' + color + '" stroke-width="1.7" ' +
      (dash ? 'stroke-dasharray="5 4" ' : "") + 'points="' + pts.join(" ") + '"></polyline>';
  }

  function paneSvg(series, zero) {
    var w = 640;
    var h = 148;
    var pad = 12;
    var ymin = Infinity;
    var ymax = -Infinity;
    series.forEach(function (s) {
      (s.values || []).forEach(function (v) {
        if (v != null && Number.isFinite(v)) {
          ymin = Math.min(ymin, v);
          ymax = Math.max(ymax, v);
        }
      });
    });
    if (!Number.isFinite(ymin)) return '<p class="psk-empty">Мало истории для этой панели.</p>';
    var span = ymax - ymin || 1;
    ymin -= span * 0.08;
    ymax += span * 0.08;
    var zeroLine = "";
    if (zero && ymin < 0 && ymax > 0) {
      var y = (pad + (1 - (0 - ymin) / (ymax - ymin)) * (h - pad * 2)).toFixed(1);
      zeroLine = '<line x1="12" x2="628" y1="' + y + '" y2="' + y + '" stroke="#cbb98a" stroke-dasharray="3 3"></line>';
    }
    return '<svg viewBox="0 0 ' + w + " " + h + '" role="img">' + zeroLine +
      series.map(function (s) { return line(s.values, s.color, w, h, pad, ymin, ymax, s.dash); }).join("") +
      "</svg>";
  }

  function scanUniverse() {
    var rows = equityTickers().map(function (ticker) {
      var pack = analyze(ticker);
      return {
        ticker: ticker,
        verdict: pack.error ? "НЕТ ДАННЫХ" : pack.verdict,
        note: pack.error || pack.note,
        px: pack.last ? pack.last.px : null,
        date: pack.last ? pack.last.date : "",
        yes: pack.yes || 0,
        known: pack.known || 0
      };
    });
    rows.sort(function (a, b) {
      var rank = { "СОГЛАСИЕ БУМАГИ": 0, "ЖДАТЬ": 1, "СЛАБОСТЬ": 2, "НЕТ ДАННЫХ": 3 };
      return (rank[a.verdict] - rank[b.verdict]) || a.ticker.localeCompare(b.ticker);
    });
    return rows;
  }

  function renderScan(rows) {
    var filtered = (rows || []).filter(function (r) {
      return state.filter === "all" || r.verdict === state.filter;
    });
    if (!filtered.length) return '<p class="hint">В этом фильтре бумаг нет.</p>';
    return '<div class="psk-scan-wrap"><table class="psk-scan"><thead><tr><th>Бумага</th><th>Вердикт</th><th>Совпало</th><th>Цена</th></tr></thead><tbody>' +
      filtered.map(function (r) {
        return '<tr data-psk-ticker="' + escapeHtml(r.ticker) + '"' + (r.ticker === state.ticker ? ' class="active"' : "") + ">" +
          "<td>" + escapeHtml(r.ticker) + "</td>" +
          "<td>" + escapeHtml(r.verdict) + "</td>" +
          "<td>" + r.yes + " / " + r.known + "</td>" +
          "<td>" + fmt(r.px, 2) + "</td></tr>";
      }).join("") + "</tbody></table></div>";
  }

  function renderBoard(pack) {
    if (!pack || pack.error) {
      return '<p class="hint">' + escapeHtml((pack && pack.error) || "Нет данных") + " · " + escapeHtml(state.ticker) + "</p>";
    }
    var c = pack.charts;
    var last = pack.last;
    var chips = pack.checks.map(function (ch) {
      return '<div class="psk-chip ' + ch.tone + '"><b>' + escapeHtml(ch.name) + "</b>" + escapeHtml(ch.text) + "</div>";
    }).join("");
    var sectorPane = c.sector
      ? paneSvg([
          { values: tail(c.sector.rs, 156), color: "#1D3E6E" },
          { values: tail(c.sector.ema10, 156), color: "#B89856" },
          { values: tail(c.sector.ema65, 156), color: "#a62626", dash: true }
        ])
      : '<p class="psk-empty">' + (pack.sector
        ? ("Ряд индекса " + escapeHtml(pack.sector) + " в срезе дашборда отсутствует.")
        : "Для этой бумаги секторный индекс не задан.") + "</p>";
    var sectorLegend = c.sector
      ? (pack.ticker + " / " + c.sector.id + " · неделя. Синяя — сила, золотая — EMA 10, красный пунктир — EMA 65."
        + (last.ema65 == null ? " EMA 65 появится после 65 недель." : "")
        + (sectorLagDays(c.sector.lastDate, last.date) > 10
          ? (" Индекс " + c.sector.id + " остановился " + c.sector.lastDate + ".")
          : ""))
      : (pack.sector ? ("Сектор " + pack.sector + ".") : "Сектор не задан.");
    return (
      '<div class="psk-chips">' + chips + "</div>" +
      '<div class="psk-verdict psk-verdict--' + (pack.verdict === "СЛАБОСТЬ" ? "weak" : pack.verdict === "СОГЛАСИЕ БУМАГИ" ? "ok" : "wait") + '">' +
      '<div class="psk-badge">' + escapeHtml(pack.verdict) + "</div>" +
      "<div><b>Вердикт системы · " + escapeHtml(pack.ticker) + " " + fmt(last.px, 2) + "</b>" +
      "<div>" + escapeHtml(pack.note) + " Срез " + escapeHtml(last.date) + ". Совпало " + pack.yes + " из " + pack.known + ".</div></div></div>" +
      '<div class="psk-panes">' +
      pane("Цена · SMA 50 и SMA 200", paneSvg([
        { values: tail(c.close, 180), color: "#1D3E6E" },
        { values: tail(c.sma50, 180), color: "#B89856" },
        { values: tail(c.sma200, 180), color: "#a62626", dash: true }
      ]), "Синяя — цена, золотая — SMA 50, красный пунктир — SMA 200.") +
      pane("Короткий KST · день", paneSvg([
        { values: tail(c.short, 180), color: "#1D3E6E" },
        { values: tail(c.shortSig, 180), color: "#a62626" }
      ], true), "KST и сигнальная 9.") +
      pane("Средний KST · неделя", paneSvg([
        { values: tail(c.inter, 80), color: "#1D3E6E" },
        { values: tail(c.interSig, 80), color: "#a62626" }
      ], true), "Недельный KST и сигнальная 9.") +
      pane("Длинный KST · месяц", paneSvg([
        { values: tail(c.long, 48), color: "#1D3E6E" },
        { values: tail(c.longSig, 48), color: "#a62626" }
      ], true), "Месячный KST и сигнальная 9.") +
      pane("Special K", paneSvg([
        { values: tail(c.spk, 180), color: "#1D3E6E" },
        { values: tail(c.spkSig, 180), color: "#a62626" }
      ], true), "Сводный моментум и сигнальная.") +
      pane("KST относительной силы к IMOEX", paneSvg([
        { values: tail(c.rsKst, 180), color: "#1D3E6E" },
        { values: tail(c.rsSig, 180), color: "#a62626" }
      ], true), "KST силы к рынку и сигнальная 9.") +
      pane("Сила к сектору · EMA 10 и EMA 65", sectorPane, sectorLegend) +
      pane("Осциллятор объёма Принга", paneSvg([
        { values: tail(c.vo, 180), color: "#1D3E6E" }
      ], true), "Ноль — SMA 10 объёма равна SMA 25. Отдельная скользящая сверху не ставится.") +
      "</div>" +
      '<p class="psk-foot">Итог собирается, когда совпадают рынок, тренд, короткий, средний и длинный KST, Special K, сила к рынку, сила к сектору и объём. Не является индивидуальной инвестиционной рекомендацией.</p>'
    );
  }

  function pane(title, svg, legend) {
    return '<div class="psk-pane"><h3>' + escapeHtml(title) + "</h3>" + svg +
      '<div class="psk-legend">' + escapeHtml(legend) + "</div></div>";
  }

  function render() {
    var host = document.getElementById("isPringStockHost");
    if (!host) return;
    var tickers = equityTickers();
    if (tickers.indexOf(state.ticker) < 0 && tickers.length) state.ticker = tickers[0];
    var pack = analyze(state.ticker);
    var options = tickers.map(function (t) {
      return '<option value="' + escapeHtml(t) + '"' + (t === state.ticker ? " selected" : "") + ">" + escapeHtml(t) + "</option>";
    }).join("");
    host.innerHTML =
      '<div class="psk-board">' +
      '<div class="psk-controls">' +
      '<label>Бумага <select id="pskTicker">' + options + "</select></label>" +
      '<button type="button" id="pskScanBtn">Сканировать акции</button>' +
      '<span id="pskScanStatus">' + (state.scan ? "Скан: " + state.scan.length + " бумаг" : "Сканер не запускался") + "</span>" +
      "</div>" +
      '<div class="psk-filters" id="pskFilters">' +
      [["all", "Все"], ["СОГЛАСИЕ БУМАГИ", "Согласие"], ["ЖДАТЬ", "Ждать"], ["СЛАБОСТЬ", "Слабость"]].map(function (pair) {
        return '<button type="button" data-psk-filter="' + pair[0] + '"' + (state.filter === pair[0] ? ' class="active"' : "") + ">" + pair[1] + "</button>";
      }).join("") +
      "</div>" +
      '<div id="pskScanHost">' + (state.scan ? renderScan(state.scan) : "") + "</div>" +
      renderBoard(pack) +
      "</div>";
    bindHost(host);
  }

  function bindHost(host) {
    var sel = host.querySelector("#pskTicker");
    if (sel) sel.onchange = function () {
      state.ticker = sel.value;
      render();
    };
    var btn = host.querySelector("#pskScanBtn");
    if (btn) btn.onclick = function () {
      state.scan = scanUniverse();
      render();
    };
    host.querySelectorAll("[data-psk-filter]").forEach(function (el) {
      el.onclick = function () {
        state.filter = el.getAttribute("data-psk-filter") || "all";
        render();
      };
    });
    host.querySelectorAll("[data-psk-ticker]").forEach(function (el) {
      el.onclick = function () {
        state.ticker = el.getAttribute("data-psk-ticker");
        render();
      };
    });
  }

  function mount() {
    render();
  }

  global.PringStocks = { mount: mount, analyze: analyze, scanUniverse: scanUniverse };
})(typeof window !== "undefined" ? window : globalThis);
