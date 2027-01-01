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
      bpi: bpiForRow(r || {}),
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
      chartSvg: miniPriceChartSvg(t, 100),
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
    bpiForRow,
    trafficLamp,
  };
})(typeof window !== "undefined" ? window : globalThis);