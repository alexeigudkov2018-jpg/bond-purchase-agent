/* Марк Минервини: Trend Template 8 правил + VCP */
(function (global) {
  "use strict";

  const MV = global.Minervini || {};
  let cache = null;

  function num(v) {
    const n = Number(v);
    return Number.isFinite(n) ? n : null;
  }

  function smaAt(values, period, index) {
    if (index < period - 1) return null;
    let sum = 0;
    for (let i = index - period + 1; i <= index; i++) {
      if (values[i] == null) return null;
      sum += values[i];
    }
    return sum / period;
  }

  function closesOf(bars) {
    return (bars || []).map((b) => num(b && b.close));
  }

  function analyzeBars(bars) {
    const rows = (bars || []).filter((b) => b && num(b.close) != null && num(b.high) != null && num(b.low) != null);
    const empty = { ok: false, score: 0, rules: [], vcp: false, pivot: null, rsRaw: null, label: "н/д", tone: "na", tip: "Недостаточно свечей" };
    if (rows.length < 200) return empty;
    const closes = closesOf(rows);
    const i = rows.length - 1;
    const price = closes[i];
    const sma50 = smaAt(closes, 50, i);
    const sma150 = smaAt(closes, 150, i);
    const sma200 = smaAt(closes, 200, i);
    const sma200Prev = smaAt(closes, 200, i - 22);
    let rising = sma200 != null && sma200Prev != null && sma200 > sma200Prev;
    if (rising) {
      let upDays = 0;
      for (let k = i - 21; k <= i; k++) {
        const a = smaAt(closes, 200, k);
        const b = smaAt(closes, 200, k - 1);
        if (a != null && b != null && a >= b) upDays += 1;
      }
      rising = upDays >= 20;
    }
    const win = rows.slice(-Math.min(252, rows.length));
    let hi52 = -Infinity;
    let lo52 = Infinity;
    win.forEach((b) => {
      if (b.high > hi52) hi52 = b.high;
      if (b.low < lo52) lo52 = b.low;
    });
    const rules = [
      { id: 1, ok: sma150 != null && sma200 != null && price > sma150 && price > sma200, text: "Цена выше SMA 150 и SMA 200" },
      { id: 2, ok: sma150 != null && sma200 != null && sma150 > sma200, text: "SMA 150 выше SMA 200" },
      { id: 3, ok: !!rising, text: "SMA 200 растёт не меньше 20 торговых дней" },
      { id: 4, ok: sma50 != null && sma150 != null && sma200 != null && sma50 > sma150 && sma50 > sma200, text: "SMA 50 выше SMA 150 и SMA 200" },
      { id: 5, ok: sma50 != null && price > sma50, text: "Цена выше SMA 50" },
      { id: 6, ok: lo52 > 0 && price >= lo52 * 1.25, text: "Цена выше 52-недельного минимума минимум на 25%" },
      { id: 7, ok: hi52 > 0 && price >= hi52 * 0.75, text: "Цена не ниже −25% от 52-недельного максимума" },
      { id: 8, ok: false, text: "RS против IMOEX выше 70" },
    ];
    const vcp = detectVcp(rows);
    return {
      ok: true,
      score: rules.filter((r) => r.ok).length,
      rules: rules,
      vcp: vcp.ok,
      pivot: vcp.pivot,
      vcpNote: vcp.note,
      rsRaw: null,
      price: price,
      sma50: sma50,
      sma150: sma150,
      sma200: sma200,
      hi52: hi52,
      lo52: lo52,
    };
  }

  function detectVcp(rows) {
    const none = { ok: false, pivot: null, note: "Сжатия нет" };
    if (rows.length < 40) return none;
    const win = rows.slice(-25);
    const mid = Math.floor(win.length / 2);
    const early = win.slice(0, mid);
    const late = win.slice(mid);
    const amp = (part) => Math.max.apply(null, part.map((b) => b.high)) - Math.min.apply(null, part.map((b) => b.low));
    const earlyAmp = amp(early);
    const lateAmp = amp(late);
    const vols = rows.map((b) => num(b.volume));
    const baseVols = vols.slice(-30, -10).filter((v) => v != null);
    const smaVol = baseVols.length >= 10 ? baseVols.reduce((a, b) => a + b, 0) / baseVols.length : null;
    const lateVols = rows.slice(-10).map((b) => num(b.volume)).filter((v) => v != null);
    const lateVol = lateVols.length ? lateVols.reduce((a, b) => a + b, 0) / lateVols.length : null;
    const pivot = Math.max.apply(null, win.map((b) => b.high));
    const price = rows[rows.length - 1].close;
    const contracted = earlyAmp > 0 && lateAmp * 2 <= earlyAmp;
    const dry = smaVol != null && lateVol != null && lateVol < smaVol;
    const near = pivot > 0 && price >= pivot * 0.92;
    const ok = contracted && dry && near;
    return {
      ok: ok,
      pivot: pivot,
      note: ok
        ? "Амплитуда сжалась минимум вдвое, объём ниже SMA 20, цена у сопротивления"
        : "Нет полного сжатия: амплитуда, объём или близость к pivot не совпали",
    };
  }

  function relativeStrength(bars, imoex) {
    const stock = (bars || []).filter((b) => b && num(b.close) != null);
    const bench = (imoex || []).filter((b) => b && num(b.close) != null);
    if (stock.length < 40 || bench.length < 40) return null;
    const byDate = {};
    bench.forEach((b) => { byDate[String(b.time).slice(0, 10)] = num(b.close); });
    const aligned = [];
    stock.forEach((b) => {
      const px = byDate[String(b.time).slice(0, 10)];
      if (px > 0) aligned.push({ s: num(b.close), i: px });
    });
    const series = aligned.length >= 40 ? aligned : null;
    const look = Math.min(120, (series ? series.length : Math.min(stock.length, bench.length)) - 1);
    if (look < 20) return null;
    if (series) {
      const a = series[series.length - 1 - look];
      const b = series[series.length - 1];
      if (!(a.s > 0) || !(a.i > 0)) return null;
      return (b.s / a.s) / (b.i / a.i) - 1;
    }
    const s0 = stock[stock.length - 1 - look].close;
    const s1 = stock[stock.length - 1].close;
    const i0 = bench[bench.length - 1 - look].close;
    const i1 = bench[bench.length - 1].close;
    if (!(s0 > 0) || !(i0 > 0)) return null;
    return (s1 / s0) / (i1 / i0) - 1;
  }

  function finish(row, rsRank) {
    if (!row || !row.ok) return row;
    row.rsRank = rsRank;
    row.rules[7].ok = rsRank != null && rsRank >= 70;
    row.score = row.rules.filter((r) => r.ok).length;
    row.leader = row.score >= 6 || row.vcp;
    if (row.score >= 6 && row.vcp) {
      row.label = row.score + "/8 · 🔥 VCP";
      row.tone = "lead";
    } else if (row.score >= 8) {
      row.label = "8/8 · Тренд";
      row.tone = "lead";
    } else if (row.score >= 6) {
      row.label = row.score + "/8 · Тренд";
      row.tone = "trend";
    } else {
      row.label = row.score + "/8";
      row.tone = "weak";
    }
    const passed = row.rules.filter((r) => r.ok).map((r) => r.id).join(", ") || "нет";
    row.tip = "Trend Template " + row.score + "/8. Выполнены правила: " + passed
      + (row.rsRank == null ? "" : ". RS " + Math.round(row.rsRank))
      + (row.vcp ? ". VCP, pivot " + Number(row.pivot).toFixed(2) : ". VCP нет");
    return row;
  }

  function scan(data) {
    const src = data || {};
    const barsMap = ((src.candles || {}).bars) || {};
    const imoex = barsMap.IMOEX || [];
    const tickers = ((src.ps_screener) || []).map((row) => String(row.tickers || row.ticker || "").toUpperCase()).filter(Boolean);
    const uniq = [];
    tickers.forEach((t) => { if (uniq.indexOf(t) < 0) uniq.push(t); });
    const raw = uniq.map((ticker) => {
      const row = analyzeBars(barsMap[ticker] || []);
      row.ticker = ticker;
      row.rsRaw = relativeStrength(barsMap[ticker] || [], imoex);
      return row;
    });
    const ranked = raw.filter((r) => r.rsRaw != null).slice().sort((a, b) => a.rsRaw - b.rsRaw);
    ranked.forEach((row, idx) => {
      row.rsRank = ranked.length <= 1 ? 50 : (idx / (ranked.length - 1)) * 100;
    });
    const byTicker = {};
    raw.forEach((row) => {
      byTicker[row.ticker] = finish(row, row.rsRank == null ? null : row.rsRank);
    });
    const leaders = raw.filter((r) => r.leader).sort((a, b) => (b.score - a.score) || ((b.vcp ? 1 : 0) - (a.vcp ? 1 : 0)));
    cache = { byTicker: byTicker, leaders: leaders };
    return cache;
  }

  function get(ticker) {
    if (!cache) scan(global.DATA || {});
    return (cache && cache.byTicker && cache.byTicker[String(ticker || "").toUpperCase()]) || null;
  }

  function cellHtml(ticker) {
    const row = get(ticker);
    if (!row || !row.ok) return '<span class="mv-cell na" title="Недостаточно истории для шаблона Минервини">н/д</span>';
    const pivot = row.vcp && row.pivot != null ? ' <span class="mv-pivot">pivot ' + Number(row.pivot).toFixed(2) + "</span>" : "";
    return '<span class="mv-cell ' + row.tone + '" title="' + String(row.tip).replace(/"/g, "&quot;") + '">' + row.label + pivot + "</span>";
  }

  MV.analyzeBars = analyzeBars;
  MV.detectVcp = detectVcp;
  MV.scan = scan;
  MV.get = get;
  MV.cellHtml = cellHtml;
  MV.leaders = function () { return (cache && cache.leaders) || []; };
  global.Minervini = MV;
})(typeof window !== "undefined" ? window : global);
