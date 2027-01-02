/**
 * Техника и DCF для вкладки «17. Фундаментал» (источники DATA терминала).
 */
(function (global) {
  "use strict";

  function data() {
    return global.DATA || {};
  }
  function num(v) {
    const n = typeof v === "number" ? v : parseFloat(String(v == null ? "" : v).replace(",", "."));
    return Number.isFinite(n) ? n : null;
  }

  function candleBars(ticker) {
    const t = String(ticker || "").toUpperCase();
    return (((data().candles || {}).bars || {})[t] || []);
  }

  function lastClose(ticker) {
    const bars = candleBars(ticker);
    if (!bars.length) return null;
    return num(bars[bars.length - 1].close);
  }

  function smaSeries(closes, period) {
    const out = [];
    let sum = 0;
    for (let i = 0; i < closes.length; i++) {
      sum += closes[i];
      if (i >= period) sum -= closes[i - period];
      out.push(i >= period - 1 ? sum / period : null);
    }
    return out;
  }

  function emaSeries(closes, period) {
    const out = [];
    let ema = null;
    const k = 2 / (period + 1);
    for (let i = 0; i < closes.length; i++) {
      const c = closes[i];
      if (c == null) {
        out.push(null);
        continue;
      }
      if (ema == null) {
        let seed = 0;
        let cnt = 0;
        for (let j = Math.max(0, i - period + 1); j <= i; j++) {
          if (closes[j] != null) {
            seed += closes[j];
            cnt += 1;
          }
        }
        ema = cnt ? seed / cnt : c;
      } else {
        ema = c * k + ema * (1 - k);
      }
      out.push(ema);
    }
    return out;
  }

  function normalizeBpi(v) {
    const n = num(v);
    if (n == null) return null;
    if (n >= 0 && n <= 1.05) return n * 100;
    return n;
  }

  function psFloorPaper(ticker) {
    const t = String(ticker || "").toUpperCase();
    let paper = ((data().ps_floor && data().ps_floor.papers) || []).find((p) => p && p.t === t);
    if (paper) return paper;
    const scan = data().ps_screener;
    if (!Array.isArray(scan)) return null;
    const row =
      scan.find((r) => String(r.ticker || "").toUpperCase() === t) ||
      scan.find((r) => String(r.tickers || "").toUpperCase().split(/[\s,;/]+/).includes(t));
    if (!row) return null;
    return {
      t,
      ps: row.ps,
      floor: row.ps_floor != null ? row.ps_floor : null,
      depth: row.window || row.depth || "",
    };
  }

  function atrSeries(bars, period) {
    const tr = bars.map((b, i) => {
      const h = num(b.high);
      const l = num(b.low);
      const c0 = i > 0 ? num(bars[i - 1].close) : num(b.close);
      if (h == null || l == null) return null;
      const a = h - l;
      const b2 = c0 != null ? Math.abs(h - c0) : a;
      const c3 = c0 != null ? Math.abs(l - c0) : a;
      return Math.max(a, b2, c3);
    });
    return smaSeries(tr.map((x) => (x == null ? 0 : x)), period);
  }

  function rowlandChartSvg(ticker, nBars) {
    const all = candleBars(ticker);
    const bars = all.slice(-(nBars || 140));
    if (bars.length < 24) return "";
    const closes = bars.map((b) => num(b.close));
    const ema8 = emaSeries(closes, 8);
    const ema21 = emaSeries(closes, 21);
    const ema34 = emaSeries(closes, 34);
    const sma200All = smaSeries(all.map((b) => num(b.close)), 200);
    const sma200 = sma200All.slice(-bars.length);
    const bbMid = smaSeries(closes, 20);
    const atr20 = atrSeries(bars, 20);
    const bbUp = [];
    const bbDn = [];
    const kcUp = [];
    const kcDn = [];
    for (let i = 0; i < bars.length; i++) {
      const mid = bbMid[i];
      let sd = 0;
      if (mid != null && i >= 19) {
        const sl = closes.slice(i - 19, i + 1).filter((x) => x != null);
        const m = sl.reduce((a, x) => a + x, 0) / sl.length;
        sd = Math.sqrt(sl.reduce((a, x) => a + (x - m) * (x - m), 0) / sl.length);
      }
      bbUp.push(mid != null ? mid + 2 * sd : null);
      bbDn.push(mid != null ? mid - 2 * sd : null);
      const ema20 = ema21[i];
      const atr = atr20[i];
      kcUp.push(ema20 != null && atr != null ? ema20 + 1.5 * atr : null);
      kcDn.push(ema20 != null && atr != null ? ema20 - 1.5 * atr : null);
    }
    const roc = closes.map((c, i) => {
      if (i < 10 || closes[i - 10] == null || c == null || !closes[i - 10]) return null;
      return ((c / closes[i - 10] - 1) * 100);
    });
    let lo = Infinity;
    let hi = -Infinity;
    for (let i = 0; i < bars.length; i++) {
      const vals = [num(bars[i].low), num(bars[i].high), closes[i], sma200[i], bbUp[i], bbDn[i], kcUp[i], kcDn[i]];
      vals.forEach((v) => {
        if (v != null) {
          lo = Math.min(lo, v);
          hi = Math.max(hi, v);
        }
      });
    }
    if (!(hi > lo)) return "";
    const W = 520;
    const H = 280;
    const momH = 52;
    const mainH = H - momH - 8;
    const pad = 6;
    function yAt(v, hTop, hBot) {
      return hBot - ((v - lo) / (hi - lo)) * (hBot - hTop);
    }
    function xAt(i) {
      return pad + (i / (bars.length - 1)) * (W - 2 * pad);
    }
    let sqOn = false;
    const shapes = [];
    for (let i = 0; i < bars.length; i++) {
      const x = xAt(i);
      const o = num(bars[i].open);
      const c = closes[i];
      const h = num(bars[i].high);
      const l = num(bars[i].low);
      if (c != null && h != null && l != null) {
        const yh = yAt(h, pad, mainH);
        const yl = yAt(l, pad, mainH);
        const col = c >= (o != null ? o : c) ? "#1b6b3a" : "#a62e2e";
        shapes.push('<line x1="' + x.toFixed(1) + '" y1="' + yh.toFixed(1) + '" x2="' + x.toFixed(1) + '" y2="' + yl.toFixed(1) + '" stroke="' + col + '" stroke-width="1"/>');
        const yo = yAt(Math.max(o != null ? o : c, c), pad, mainH);
        const yc = yAt(Math.min(o != null ? o : c, c), pad, mainH);
        shapes.push('<line x1="' + x.toFixed(1) + '" y1="' + yo.toFixed(1) + '" x2="' + x.toFixed(1) + '" y2="' + yc.toFixed(1) + '" stroke="' + col + '" stroke-width="2.5"/>');
      }
      if (bbUp[i] != null && kcUp[i] != null && bbDn[i] != null && kcDn[i] != null) {
        if (bbUp[i] < kcUp[i] && bbDn[i] > kcDn[i]) sqOn = true;
      }
    }
    function pathFrom(series, stroke, width, opacity) {
      let d = "";
      for (let i = 0; i < series.length; i++) {
        if (series[i] == null) continue;
        d += (d ? " L " : "M ") + xAt(i).toFixed(1) + " " + yAt(series[i], pad, mainH).toFixed(1);
      }
      return d ? '<path d="' + d + '" fill="none" stroke="' + stroke + '" stroke-width="' + (width || 1.2) + '" opacity="' + (opacity == null ? 1 : opacity) + '"/>' : "";
    }
    let momPaths = "";
    const rocVals = roc.filter((r) => r != null);
    if (rocVals.length > 3) {
      const rLo = Math.min(-5, Math.min.apply(null, rocVals));
      const rHi = Math.max(5, Math.max.apply(null, rocVals));
      let d = "";
      for (let i = 0; i < roc.length; i++) {
        if (roc[i] == null) continue;
        const y = mainH + 8 + (momH - 4) - ((roc[i] - rLo) / (rHi - rLo)) * (momH - 8);
        d += (d ? " L " : "M ") + xAt(i).toFixed(1) + " " + y.toFixed(1);
      }
      momPaths = '<path d="' + d + '" fill="none" stroke="var(--accent,#1d3e6e)" stroke-width="1.3"/>';
      const zy = mainH + 8 + (momH - 4) - ((0 - rLo) / (rHi - rLo)) * (momH - 8);
      momPaths += '<line x1="' + pad + '" y1="' + zy.toFixed(1) + '" x2="' + (W - pad) + '" y2="' + zy.toFixed(1) + '" stroke="var(--text-muted,#999)" stroke-dasharray="3 3"/>';
    }
    const squeezeTag = sqOn ? "TTM Squeeze ON" : "нет сжатия";
    return (
      '<svg class="fund-rowland-chart" viewBox="0 0 ' + W + " " + H + '" width="100%" role="img" aria-label="Свечи Rowland">' +
      '<rect x="0" y="' + (mainH + 4) + '" width="' + W + '" height="' + momH + '" fill="var(--surface-2,rgba(0,0,0,0.04))"/>' +
      pathFrom(bbUp, "#7a6a9a", 0.9, 0.55) +
      pathFrom(bbDn, "#7a6a9a", 0.9, 0.55) +
      pathFrom(kcUp, "#5a8aa8", 1, 0.7) +
      pathFrom(kcDn, "#5a8aa8", 1, 0.7) +
      pathFrom(sma200, "#888", 1.4, 0.9) +
      pathFrom(ema8, "#c9a227", 1.1, 0.95) +
      pathFrom(ema21, "#1d3e6e", 1.1, 0.95) +
      pathFrom(ema34, "#6b4a9a", 1.1, 0.95) +
      shapes.join("") +
      momPaths +
      '<text x="' + pad + '" y="12" font-size="9" fill="var(--text-muted,#666)">EMA 8/21/34 · BB/KC · ' + squeezeTag + "</text>" +
      "</svg>"
    );
  }

  function psFloorChartSvg(ticker) {
    const paper = psFloorPaper(ticker);
    const band = (data().ps_floor && data().ps_floor.band) || { lo: -12, hi: 5 };
    if (!paper || paper.floor == null) return "";
    const floor = num(paper.floor);
    const ps = num(paper.ps);
    const depth = num(paper.depth);
    const W = 360;
    const H = 120;
    const lo = -55;
    const hi = 50;
    const yMid = H / 2;
    function xDepth(d) {
      const v = d == null ? 0 : d;
      return 24 + ((v - lo) / (hi - lo)) * (W - 48);
    }
    const x0 = xDepth(band.lo);
    const x1 = xDepth(band.hi);
    const xP = depth != null ? xDepth(depth) : W / 2;
    return (
      '<svg class="fund-ps-floor-chart" viewBox="0 0 ' + W + " " + H + '" width="100%" height="' + H + '" role="img">' +
      '<line x1="24" y1="' + yMid + '" x2="' + (W - 24) + '" y2="' + yMid + '" stroke="var(--border,#ccc)"/>' +
      '<rect x="' + Math.min(x0, x1) + '" y="' + (yMid - 14) + '" width="' + Math.abs(x1 - x0) + '" height="28" fill="rgba(27,107,58,0.15)" stroke="rgba(27,107,58,0.35)"/>' +
      '<circle cx="' + xP + '" cy="' + yMid + '" r="7" fill="var(--accent,#1d3e6e)"/>' +
      '<text x="24" y="18" font-size="9">P/S ' + (ps != null ? ps.toFixed(2) : "—") + " · пол " + (floor != null ? floor.toFixed(2) : "—") + "</text>" +
      '<text x="24" y="' + (H - 8) + '" font-size="9" fill="var(--text-muted,#777)">к полу: ' +
      (depth != null ? depth.toFixed(1).replace(".", ",") + "%" : "—") + " · зона входа " + band.lo + "…" + band.hi + "%</text></svg>"
    );
  }

  function techReadoutHtml(ticker, row) {
    const t = String(ticker || "").toUpperCase();
    const r = row || {};
    const bars = candleBars(t);
    const vs = priceVsSma200(bars);
    const murphy = murphySmf(t, r.sector);
    const sctr = sctrRow(t);
    const lamp = trafficLamp(t);
    const all = candleBars(t);
    const closes = all.map((b) => num(b.close));
    const ema8 = emaSeries(closes, 8);
    const ema21 = emaSeries(closes, 21);
    const e8 = ema8[ema8.length - 1];
    const e21 = ema21[ema21.length - 1];
    const px = closes[closes.length - 1];
    let fan = "нейтральный веер EMA";
    if (e8 != null && e21 != null && px != null) {
      if (e8 > e21 && px > e8) fan = "бычий порядок EMA 8>21 и цена выше";
      else if (e8 < e21 && px < e8) fan = "медвежий порядок EMA 8<21 и цена ниже";
    }
    const dist = vs.distPct != null ? vs.distPct.toFixed(1).replace(".", ",") + "% к SMA200" : "нет SMA200";
    const bpi = normalizeBpi(bpiForRow(r));
    const bpiTxt = bpi != null ? bpi.toFixed(1).replace(".", ",") + "% ширина сектора (BPI)" : "BPI сектора недоступен";
    return (
      "<ul class=\"fr-readout\">" +
      "<li><strong>SMA200:</strong> " + dist + "</li>" +
      "<li><strong>Веер EMA:</strong> " + fan + "</li>" +
      "<li><strong>TTM Squeeze (Rowland):</strong> сжатие BB внутри KC — подготовка импульса; смотрите метку на графике.</li>" +
      "<li><strong>Тренд Мёрфи:</strong> " + murphy.label + " (" + murphy.S + "/" + murphy.M + "/" + murphy.L + ")</li>" +
      "<li><strong>SCTR:</strong> " + (sctr && sctr.sctr != null ? Math.round(sctr.sctr) + " · " + (sctr.verdict || "") : "—") + "</li>" +
      "<li><strong>Светофор:</strong> " + lamp.emoji + " " + (lamp.summary || "") + "</li>" +
      "<li><strong>Сектор:</strong> " + bpiTxt + " · RRG " + rrgQuadrant(t, r.sector) + " · Kennedy " + kennedyHint(bars) + "</li></ul>"
    );
  }

  function sectorStrengthHtml(ticker, row) {
    const r = row || {};
    const bpi = normalizeBpi(bpiForRow(r));
    const paper = psFloorPaper(ticker);
    const depth = paper && paper.depth != null ? num(paper.depth) : null;
    const band = (data().ps_floor && data().ps_floor.band) || { lo: -12, hi: 5 };
    let psNote = "P/S к полу годового ряда: ";
    if (depth != null) {
      const inBand = depth >= band.lo && depth <= band.hi;
      psNote += depth.toFixed(1).replace(".", ",") + "% " + (inBand ? "— в зоне входа (−12…+5%)" : depth < band.lo ? "— ниже зоны (дешевле пола)" : "— выше зоны (премия к полу)");
    } else {
      psNote += "нет ряда для тикера";
    }
    const bpiNote =
      bpi != null
        ? "Ширина сектора BPI " + bpi.toFixed(1).replace(".", ",") + "%: " + (bpi >= 55 ? "бычья ширина" : bpi >= 45 ? "нейтрально" : "узкий сектор / осторожность")
        : "BPI: оценка по карте ширины сектора";
  const murphy = murphySmf(ticker, r.sector);
    return "<p class=\"fr-thesis\">" + psNote + "</p><p class=\"fr-thesis\">" + bpiNote + " · квадрант RRG " + rrgQuadrant(ticker, r.sector) + " · сигнал Kennedy " + kennedyHint(candleBars(ticker)) + " · тренд Мёрфи " + murphy.label + ".</p>";
  }

  function flowScale(row) {
    const inp = (row && row.dcf_inputs) || {};
    if (inp.flow_attribution != null && Number.isFinite(inp.flow_attribution)) {
      return inp.flow_attribution;
    }
    const mcap = num(row && row.mcap_bn) || num(inp.mcap_bn);
    let src = num(row && row.mcap_bn_source) || num(inp.mcap_bn_source);
    if (!src) {
      const t = String((row && row.ticker) || "").toUpperCase();
      const sf = (((data().stock_fund || data().stockFund || {}).items) || {})[t];
      if (sf) src = num(sf.mcap_bn_source);
    }
    if (mcap && src && src > mcap * 1.08) return mcap / src;
    return 1;
  }

  function resolveShares(row, price) {
    if (!row) return null;
    let shares = num(row.shares_out);
    const mcapBn = num(row.mcap_bn);
    const px = num(price);
    if (shares && shares > 0) return shares;
    if (mcapBn && px && px > 0) return (mcapBn * 1e9) / px;
    return null;
  }

  function bpiForRow(row) {
    const bp = data().bullishPercent || {};
    const sectors = bp.sectors || [];
    const title = row && (row.sector_label || row.sector);
    const code = row && row.sector;
    let hit = sectors.find((s) => s && (s.id === code || s.code === code));
    if (!hit && title) {
      hit = sectors.find((s) => s && String(s.title || "").toLowerCase() === String(title).toLowerCase());
    }
    if (!hit && code) {
      const short = String(code).replace(/^MOEX/, "");
      hit = sectors.find((s) => s && String(s.id || "").endsWith(short));
    }
    if (hit && hit.bpi != null) return num(hit.bpi);
    const secMurphy = (((data().rrg || {}).sctr || {}).sectors || {})[code || ""];
    if (secMurphy && secMurphy.bpi != null) return num(secMurphy.bpi);
    return null;
  }

  function obvFromBars(bars) {
    const n = bars.length;
    const obv = new Array(n).fill(0);
    for (let i = 1; i < n; i++) {
      const c0 = num(bars[i - 1].close) || 0;
      const c1 = num(bars[i].close) || 0;
      const vol = num(bars[i].volume) || 0;
      if (c1 > c0) obv[i] = obv[i - 1] + vol;
      else if (c1 < c0) obv[i] = obv[i - 1] - vol;
      else obv[i] = obv[i - 1];
    }
    const closes = bars.map((b) => num(b.close));
    const obvSma20 = smaSeries(obv, 20);
    return { obv, obvSma20, closes };
  }

  function obvDivergence(bars, obv, lookback) {
    const lb = lookback || 60;
    const n = bars.length;
    if (n < lb + 5) return { bearish: false, bullish: false };
    const start = n - lb;
    const closes = bars.slice(start).map((b) => num(b.close) || 0);
    const obvSl = obv.slice(start);
    let iMax = 0;
    let iMin = 0;
    for (let i = 1; i < closes.length; i++) {
      if (closes[i] > closes[iMax]) iMax = i;
      if (closes[i] < closes[iMin]) iMin = i;
    }
    return {
      bearish: closes[closes.length - 1] > closes[iMax] * 0.998 && obvSl[obvSl.length - 1] < obvSl[iMax],
      bullish: closes[closes.length - 1] < closes[iMin] * 1.002 && obvSl[obvSl.length - 1] > obvSl[iMin],
    };
  }

  function breadthRowForTicker(ticker) {
    const t = String(ticker || "").toUpperCase();
    const pack = data().breadthPack || {};
    const hit = (pack.tickers || {})[t];
    if (hit) return hit;
    const bars = candleBars(t);
    if (bars.length < 25) return null;
    const { obv, obvSma20 } = obvFromBars(bars);
    const last = bars.length - 1;
    let obvTrend = "neutral";
    if (obvSma20[last] != null) {
      if (obv[last] > obvSma20[last]) obvTrend = "up";
      else if (obv[last] < obvSma20[last]) obvTrend = "down";
    }
    const div = obvDivergence(bars, obv, 60);
    return {
      obvTrend,
      obvDivBear: div.bearish,
      obvDivBull: div.bullish,
      _fromCandles: true,
    };
  }

  function lampSummaryFromRow(tkRow) {
    const trend = tkRow.obvTrend;
    const bear = tkRow.obvDivBear;
    const bull = tkRow.obvDivBull;
    let emoji = "🟡";
    if (trend === "up" && !bear) emoji = "🟢";
    else if (trend === "down" || bear) emoji = "🔴";
    const parts = [];
    if (trend === "up") parts.push("OBV↑");
    else if (trend === "down") parts.push("OBV↓");
    else parts.push("OBV боковик");
    if (bear) parts.push("медв. дивергенция");
    else if (bull) parts.push("быч. дивергенция");
    else if (emoji === "🟢") parts.push("без дивергенции");
    return { emoji, summary: parts.join(", ") };
  }

  function trafficLamp(ticker) {
    const tk = breadthRowForTicker(ticker);
    if (!tk) return { emoji: "—", summary: "нет свечей" };
    return lampSummaryFromRow(tk);
  }

  function murphySmf(ticker, sector) {
    const R = global.RrgAgent;
    if (!R || !R.computeMurphy) return { S: "—", M: "—", L: "—", label: "—" };
    const drill = ((data().rrg || {}).drilldowns || {})[sector];
    const pack = drill || data().rrg;
    if (!pack) return { S: "—", M: "—", L: "—", label: "—" };
    const t = String(ticker || "").toUpperCase();
    try {
      const tac = R.computeMurphy(pack, "tactical");
      const lng = R.computeMurphy(pack, "long");
      const rowT = (tac.rows || []).find((r) => r && String(r.code).toUpperCase() === t);
      const rowL = (lng.rows || []).find((r) => r && String(r.code).toUpperCase() === t);
      const fmtD = (v) => (v == null || !Number.isFinite(v) ? "—" : (v > 0 ? "↑" : "↓"));
      const S = rowT ? fmtD(rowT.diffS) : "—";
      const M = rowT ? fmtD(rowT.diffM) : "—";
      const L = rowL ? fmtD(rowL.diffL) : rowL && rowL.diffL != null ? fmtD(rowL.diffL) : rowT ? fmtD(rowT.diffL) : "—";
      const label = rowT && rowT.verdict ? rowT.verdict : "—";
      return { S, M, L, label };
    } catch (_e) {
      return { S: "—", M: "—", L: "—", label: "—" };
    }
  }

  function rrgQuadrant(ticker, sector) {
    const R = global.RrgAgent;
    const drill = ((data().rrg || {}).drilldowns || {})[sector];
    if (R && R.scanUniverse && drill) {
      try {
        const scan = R.scanUniverse(drill, R.DEFAULTS || undefined);
        const row = (scan.rows || []).find((r) => r && String(r.code).toUpperCase() === String(ticker).toUpperCase());
        if (row) {
          const q = row.qW || row.qD || row.qM;
          if (q) return q;
        }
      } catch (_e) {
        /* soft-fail */
      }
    }
    const phases = (data().rrg || {}).sector_phases || {};
    return phases[sector] || "—";
  }

  function sctrRow(ticker) {
    const pack = ((data().rrg || {}).sctr || {}).tickers || {};
    const t = String(ticker || "").toUpperCase();
    return pack[t] || pack[t === "X5" ? "FIVE" : t] || null;
  }

  function kennedyHint(bars) {
    if (!bars || bars.length < 40) return "—";
    const closes = bars.map((b) => num(b.close)).filter((c) => c != null);
    if (closes.length < 40) return "—";
    const sma10 = smaSeries(closes, 10);
    const sma30 = smaSeries(closes, 30);
    const c = closes[closes.length - 1];
    const s10 = sma10[sma10.length - 1];
    const s30 = sma30[sma30.length - 1];
    if (c == null || s10 == null || s30 == null) return "—";
    if (c > s30 && c > s10) return "LONG";
    if (c < s30 && c < s10) return "SHORT";
    return "нейтр.";
  }

  function priceVsSma200(bars) {
    if (!bars || bars.length < 30) return { distPct: null, sma200: null };
    const closes = bars.map((b) => num(b.close));
    const sma200 = smaSeries(closes, Math.min(200, closes.length));
    const px = closes[closes.length - 1];
    const s = sma200[sma200.length - 1];
    if (px == null || s == null || !s) return { distPct: null, sma200: s };
    return { distPct: ((px / s - 1) * 100), sma200: s };
  }

  function miniPriceChartSvg(ticker, nBars) {
    const bars = candleBars(ticker).slice(-(nBars || 90));
    if (bars.length < 8) return "";
    const closes = bars.map((b) => num(b.close));
    const sma200 = smaSeries(
      candleBars(ticker).map((b) => num(b.close)),
      200
    ).slice(-bars.length);
    let lo = Infinity;
    let hi = -Infinity;
    for (let i = 0; i < bars.length; i++) {
      const c = closes[i];
      const s = sma200[i];
      if (c != null) {
        lo = Math.min(lo, c);
        hi = Math.max(hi, c);
      }
      if (s != null) {
        lo = Math.min(lo, s);
        hi = Math.max(hi, s);
      }
    }
    if (!(hi > lo)) return "";
    const W = 300;
    const H = 72;
    const pad = 4;
    const x0 = pad;
    const x1 = W - pad;
    const y0 = pad;
    const y1 = H - pad;
    function yAt(v) {
      return y1 - ((v - lo) / (hi - lo)) * (y1 - y0);
    }
    function xAt(i) {
      return x0 + (i / (bars.length - 1)) * (x1 - x0);
    }
    let path = "";
    for (let i = 0; i < bars.length; i++) {
      if (closes[i] == null) continue;
      path += (path ? " L " : "M ") + xAt(i).toFixed(1) + " " + yAt(closes[i]).toFixed(1);
    }
    let smaPath = "";
    for (let i = 0; i < bars.length; i++) {
      if (sma200[i] == null) continue;
      smaPath += (smaPath ? " L " : "M ") + xAt(i).toFixed(1) + " " + yAt(sma200[i]).toFixed(1);
    }
    return (
      '<svg class="fund-tech-chart" viewBox="0 0 ' + W + " " + H + '" width="100%" height="' + H + '" role="img" aria-label="Цена и SMA200">' +
      '<path d="' + smaPath + '" fill="none" stroke="var(--text-muted,#888)" stroke-width="1.2" opacity="0.85"/>' +
      '<path d="' + path + '" fill="none" stroke="var(--accent,#1d3e6e)" stroke-width="1.5"/>' +
      "</svg>"
    );
  }

  function techBundle(ticker, row) {
    const t = String(ticker || "").toUpperCase();
    const r = row || (((data().fundamentals || {}).items || {})[t]);
    const sector = r && r.sector;
    const bars = candleBars(t);
    const vs = priceVsSma200(bars);
    const murphy = murphySmf(t, sector);
    const sctr = sctrRow(t);
    const lamp = trafficLamp(t);
    const psRow = (data().ps_screener || []).find((x) => String(x.ticker || "").toUpperCase() === t);
    return {
      bpi: normalizeBpi(bpiForRow(r || {})),
      dist200: vs.distPct,
      sma200: vs.sma200,
      ps: psRow && psRow.ps,
      murphy: murphy.label,
      murphySmf: murphy.S + " / " + murphy.M + " / " + murphy.L,
      sctr: sctr && sctr.sctr != null ? sctr.sctr : null,
      sctrVerdict: sctr && sctr.verdict,
      kennedy: kennedyHint(bars),
      rrg: rrgQuadrant(t, sector),
      lamp: lamp.emoji,
      lampDetail: lamp.summary,
      chartSvg: rowlandChartSvg(t, 140),
      chartMini: miniPriceChartSvg(t, 100),
    };
  }

  function runDcf(row, prefs, price) {
    const inp = row.dcf_inputs || {};
    const scale = flowScale(row);
    const mcapBn = num(row.mcap_bn);
    let fcf = num(prefs.fcf_bn);
    if (fcf == null) fcf = num(inp.fcf_bn);
    if (fcf == null) fcf = num(row.fcf_proxy_bn);
    if (fcf != null && scale < 1 && mcapBn && fcf > mcapBn * 0.35) fcf *= scale;
    const g1 = num(prefs.g1) != null ? num(prefs.g1) : 8;
    const gTerm = num(prefs.g_term) != null ? num(prefs.g_term) : 3;
    const ofz = num(prefs.ofz10) != null ? num(prefs.ofz10) : num(inp.ofz10_pct) || 17;
    const prem = num(prefs.risk_prem) != null ? num(prefs.risk_prem) : num(inp.risk_premium_pct) || 5.5;
    const wacc = ofz + prem;
    let netDebtBn = num(prefs.net_debt_bn);
    if (netDebtBn == null) netDebtBn = num(inp.net_debt_bn);
    if (netDebtBn == null) netDebtBn = num(row.net_debt_bn);
    if (netDebtBn != null && scale < 1 && mcapBn && Math.abs(netDebtBn) > mcapBn * 1.2) {
      netDebtBn *= scale;
    }
    const px = num(price);
    const shares = resolveShares(row, px);
    if (fcf == null || fcf <= 0 || wacc <= gTerm || !shares || shares <= 0 || !px) {
      return { fair: null, upside: null, wacc, g1, gTerm, shares, sanity: null };
    }
    let pv = 0;
    let cf = fcf;
    for (let y = 1; y <= 5; y++) {
      cf *= 1 + g1 / 100;
      pv += cf / Math.pow(1 + wacc / 100, y);
    }
    const tv = (cf * (1 + gTerm / 100)) / (wacc / 100 - gTerm / 100);
    const pvTv = tv / Math.pow(1 + wacc / 100, 5);
    const evBn = pv + pvTv;
    const equityBn = netDebtBn != null ? evBn - netDebtBn : evBn;
    const fair = (equityBn * 1e9) / shares;
    const upside = ((fair / px - 1) * 100);
    const sanity = mcapBn && px && shares ? Math.abs(mcapBn * 1e9 - px * shares) / (mcapBn * 1e9) : null;
    return { fair, upside, wacc, g1, gTerm, evBn, equityBn, shares, sanity, flowScale: scale };
  }

  function runDdm(prefs, row, price) {
    const divY = num(row.div_yield);
    const g = num(prefs.ddm_g) != null ? num(prefs.ddm_g) : 5;
    const req =
      num(prefs.ddm_req) != null
        ? num(prefs.ddm_req)
        : (num(prefs.ofz10) || num((row.dcf_inputs || {}).ofz10_pct) || 17) + 4;
    if (!divY || divY <= 0) return { fair: null, note: "нет дивдоходности" };
    if (g >= req) return { fair: null, note: "модель неприменима (нужно g < r)" };
    const px = num(price);
    if (!px || px <= 0) return { fair: null, note: "нет цены" };
    const d0 = px * (divY / 100);
    const fair = (d0 * (1 + g / 100)) / (req / 100 - g / 100);
    return { fair, d0, g, req, note: null };
  }

  global.FundamentalsTech = {
    techBundle,
    runDcf,
    runDdm,
    resolveShares,
    lastClose,
    miniPriceChartSvg,
    rowlandChartSvg,
    psFloorChartSvg,
    techReadoutHtml,
    sectorStrengthHtml,
    normalizeBpi,
    bpiForRow,
    trafficLamp,
  };
})(typeof window !== "undefined" ? window : globalThis);