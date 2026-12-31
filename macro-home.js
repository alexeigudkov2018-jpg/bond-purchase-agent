/**
 * Macro Home Dashboard — Murphy intermarket matrix + Larry/Bond lights + Risk Gauge + Narrative.
 * Uses only already-loaded DATA / LarryWilliams / BondAgent / MacroRadar (no new ISS required).
 * Exposes window.MacroHome.
 */
(function (global) {
  "use strict";

  const MH = {
    version: "1.1.0",
    ready: false,
    last: null,
    refreshing: false,
  };

  function el(id) {
    return typeof document !== "undefined" ? document.getElementById(id) : null;
  }

  function pageData() {
    try {
      if (typeof DATA !== "undefined" && DATA) return DATA;
    } catch (_) {}
    return global.DATA || {};
  }

  function num(v) {
    const n = Number(v);
    return Number.isFinite(n) ? n : null;
  }

  function fmt(v, d) {
    const n = num(v);
    if (n == null) return "—";
    return n.toFixed(d == null ? 2 : d);
  }

  function pct(v) {
    const n = num(v);
    if (n == null) return "—";
    const sign = n > 0 ? "+" : "";
    return `${sign}${n.toFixed(2)}%`;
  }

  function sortedDateKeys(map) {
    if (!map || typeof map !== "object") return [];
    return Object.keys(map)
      .filter((k) => /^\d{4}-\d{2}-\d{2}/.test(k) && num(map[k]) != null)
      .sort();
  }

  function seriesChangeFromMap(map, lookback) {
    const keys = sortedDateKeys(map);
    if (keys.length < 2) return { ok: false, last: null, prev: null, chgPct: null, asOf: null };
    const i1 = keys.length - 1;
    const i0 = Math.max(0, keys.length - 1 - (lookback || 5));
    const last = num(map[keys[i1]]);
    const prev = num(map[keys[i0]]);
    if (last == null || prev == null || prev === 0) {
      return { ok: false, last, prev, chgPct: null, asOf: keys[i1] };
    }
    return {
      ok: true,
      last,
      prev,
      chgPct: ((last - prev) / Math.abs(prev)) * 100,
      asOf: keys[i1],
      from: keys[i0],
    };
  }

  function seriesChangeFromBars(bars, lookback) {
    const rows = Array.isArray(bars) ? bars.filter((b) => b && num(b.close) != null) : [];
    if (rows.length < 2) return { ok: false, last: null, prev: null, chgPct: null, asOf: null };
    const i1 = rows.length - 1;
    const i0 = Math.max(0, rows.length - 1 - (lookback || 5));
    const last = num(rows[i1].close);
    const prev = num(rows[i0].close);
    if (last == null || prev == null || prev === 0) {
      return { ok: false, last, prev, chgPct: null, asOf: rows[i1].time || null };
    }
    return {
      ok: true,
      last,
      prev,
      chgPct: ((last - prev) / Math.abs(prev)) * 100,
      asOf: rows[i1].time || null,
      from: rows[i0].time || null,
    };
  }

  function tenor10yChange(macro) {
    const latest = (((macro || {}).curve || {}).latest || []).find((p) => p && p.tenor === "10Y");
    const ytm = num(latest && latest.ytm);
    const data = pageData();
    const kpi = (data.kpi && (data.kpi.ofz10 || data.kpi.ofz_10 || data.kpi.kb10)) || null;
    const kpiVal = num(kpi && (kpi.value != null ? kpi.value : kpi.ytm));
    const hist = ((macro || {}).curve || {}).history || {};
    const stamps = Object.keys(hist).sort();
    const points = stamps
      .map((stamp) => ({ stamp, ytm: num(hist[stamp] && hist[stamp].t_10y) }))
      .filter((row) => row.ytm != null);
    const last = ytm != null ? ytm : points.length ? points[points.length - 1].ytm : kpiVal;
    if (last == null) return { ok: false, last: null, chgPct: null, asOf: null, levelOnly: true };
    const lookback = 5;
    if (points.length > lookback) {
      const prev = points[points.length - 1 - lookback].ytm;
      const chgPct = prev ? ((last - prev) / Math.abs(prev)) * 100 : 0;
      return {
        ok: true,
        last,
        prev,
        chgPct,
        asOf: points[points.length - 1].stamp,
        levelOnly: false,
      };
    }
    return { ok: true, last, prev: last, chgPct: 0, asOf: (macro && macro.asOf) || null, levelOnly: true };
  }

  function directionFromChg(chgPct, invert) {
    if (chgPct == null || !Number.isFinite(chgPct)) return { dir: "flat", up: false, down: false };
    const eps = 0.15; // %
    let up = chgPct > eps;
    let down = chgPct < -eps;
    if (invert) {
      const t = up;
      up = down;
      down = t;
    }
    return { dir: up ? "up" : down ? "down" : "flat", up, down };
  }

  function buildMatrix() {
    const data = pageData();
    const macro = (data && data.macroRadar) || {};
    const bars = (((data || {}).candles || {}).bars) || {};
    const lookback = 5;

    const imoex = seriesChangeFromMap(macro.imoex, lookback).ok
      ? seriesChangeFromMap(macro.imoex, lookback)
      : seriesChangeFromBars(bars.IMOEX, lookback);
    const rgbi = seriesChangeFromMap(macro.rgbi, lookback).ok
      ? seriesChangeFromMap(macro.rgbi, lookback)
      : seriesChangeFromBars(bars.RGBI, lookback);
    const usd = seriesChangeFromMap(macro.usdrub, lookback).ok
      ? seriesChangeFromMap(macro.usdrub, lookback)
      : seriesChangeFromBars(bars.USDRUBF, lookback);
    const cny = seriesChangeFromMap(macro.cnyrub, lookback).ok
      ? seriesChangeFromMap(macro.cnyrub, lookback)
      : seriesChangeFromBars(bars.CNYRUBF, lookback);
    const ofz10 = tenor10yChange(macro);
    const rvi = seriesChangeFromBars(bars.RVI, lookback);

    const cells = [
      { id: "imoex", name: "IMOEX", sub: "Индекс акций", series: imoex },
      { id: "rgbi", name: "RGBI", sub: "Гособлигации", series: rgbi },
      { id: "usd", name: "USD/RUB", sub: "Доллар", series: usd },
      { id: "cny", name: "CNY/RUB", sub: "Юань", series: cny },
      { id: "ofz10", name: "КБД 10Y", sub: "Доходность ОФЗ", series: ofz10 },
      { id: "rvi", name: "RVI", sub: "Индекс страха", series: rvi },
    ].map((c) => {
      const chg = c.series.chgPct;
      const raw = directionFromChg(chg, false);
      const stress = c.id === "usd" || c.id === "cny" || c.id === "ofz10" || c.id === "rvi";
      // Рост USD/RUB, CNY/RUB, КБД 10Y и RVI — стресс для акций РФ.
      const d = stress ? directionFromChg(chg, true) : raw;
      const emoji = !c.series.ok && c.series.last == null ? "⚪" : d.up ? "🟢" : d.down ? "🔴" : "🟡";
      const stateLabel =
        !c.series.ok && c.series.last == null
          ? "Нет данных"
          : raw.up
            ? "Рост"
            : raw.down
              ? "Падение"
              : c.series.levelOnly
                ? "Уровень"
                : "Боковик";
      return {
        ...c,
        emoji,
        stateLabel,
        stress,
        dir: d.dir,
        up: d.up,
        down: d.down,
        chgPct: chg,
        last: c.series.last,
        asOf: c.series.asOf,
      };
    });

    const by = Object.fromEntries(cells.map((c) => [c.id, c]));
    const riskOff =
      by.imoex && by.imoex.down && by.rgbi && by.rgbi.up && by.usd && by.usd.up;
    const riskOn =
      by.imoex && by.imoex.up && by.rgbi && by.rgbi.up && by.usd && by.usd.down;
    let regime = "mixed";
    let regimeText = "Режим: Смешанный. Рынок в поиске направления.";
    if (riskOff) {
      regime = "risk_off";
      regimeText = "Режим: Risk-Off. Давление на акции";
    } else if (riskOn) {
      regime = "risk_on";
      regimeText = "Режим: Risk-On. Аппетит к риску растёт";
    } else if (by.imoex && by.imoex.down && (by.usd && by.usd.up || by.rgbi && by.rgbi.up)) {
      regime = "risk_off";
      regimeText = "Режим: Risk-Off. Давление на акции";
    }

    return { cells, by, regime, regimeText, riskOff, riskOn };
  }

  function calculateRiskGauge(matrix) {
    const m = matrix || buildMatrix();
    const by = m.by || {};
    let score = 50;
    // IMOEX down → risk up
    if (by.imoex) {
      if (by.imoex.down) score += 18;
      else if (by.imoex.up) score -= 14;
    }
    // RGBI down (bond selloff) → risk up; RGBI up → risk down
    if (by.rgbi) {
      if (by.rgbi.down) score += 14;
      else if (by.rgbi.up) score -= 10;
    }
    // USD up → risk up
    if (by.usd) {
      if (by.usd.up) score += 16;
      else if (by.usd.down) score -= 12;
    }
    // RVI up → risk up
    if (by.rvi) {
      if (by.rvi.up) score += 12;
      else if (by.rvi.down) score -= 8;
    }
    // CNY up mild risk
    if (by.cny) {
      if (by.cny.up) score += 6;
      else if (by.cny.down) score -= 4;
    }
    // Classic high-risk combo
    if (by.imoex && by.imoex.down && by.rgbi && by.rgbi.down && by.usd && by.usd.up) {
      score = Math.max(score, 82);
    }
    // Classic low-risk combo
    if (by.imoex && by.imoex.up && by.rgbi && by.rgbi.up && by.usd && !(by.usd.up)) {
      score = Math.min(score, 28);
    }
    score = Math.max(0, Math.min(100, Math.round(score)));
    let zone = "yellow";
    let zoneLabel = "Средний риск";
    if (score >= 65) {
      zone = "red";
      zoneLabel = "Высокий риск";
    } else if (score <= 35) {
      zone = "green";
      zoneLabel = "Низкий риск";
    }
    return { score, zone, zoneLabel };
  }

  function collectEquitySignals() {
    const LW = global.LarryWilliams;
    const out = [];
    if (!LW) return out;
    const results = LW.scanResults || {};
    Object.keys(results).forEach((t) => {
      const s = results[t];
      if (!s || (s.tone !== "buy" && s.tone !== "sell")) return;
      out.push({
        ticker: t,
        tone: s.tone,
        label: s.label,
        emoji: s.emoji,
        mfi: s.mfi,
        trendUp: s.trendUp,
        detail: s.detail,
        score: Math.abs(num(s.score) || 0) + (s.tone === "buy" || s.tone === "sell" ? 1 : 0),
      });
    });
    out.sort((a, b) => {
      if (a.tone !== b.tone) return a.tone === "buy" ? -1 : 1;
      const ma = a.mfi == null ? 50 : a.mfi;
      const mb = b.mfi == null ? 50 : b.mfi;
      if (a.tone === "buy") return ma - mb;
      return mb - ma;
    });
    return out.slice(0, 10);
  }

  function collectBondRows() {
    const BA = global.BondAgent;
    if (BA && BA.lastScan && Array.isArray(BA.lastScan.filteredBonds) && BA.lastScan.filteredBonds.length) {
      return BA.lastScan.filteredBonds.slice(0, 5).map((row) => ({
        secid: row.SECID || row.secid || "—",
        ytm: num(row.EFFECTIVEYIELD != null ? row.EFFECTIVEYIELD : row.YIELD),
        duration: num(row.DURATION) != null ? num(row.DURATION) / 365 : num(row.duration_years),
        gSpread: num(row.ZSPREADBP != null ? row.ZSPREADBP : row.g_spread_bp),
        source: "BondAgent.lastScan",
      }));
    }
    // Static Tuesday pack — apply hard filters available offline.
    // TODO: fetch AVG_VOLUME_20D from BondAgent.scanBonds() for live liquidity > 1 млрд.
    const bonds = Array.isArray((pageData() || {}).bonds) ? pageData().bonds : [];
    const filtered = bonds
      .map((row) => ({
        secid: row.secid || "—",
        ytm: num(row.ytm),
        duration: num(row.duration_years),
        gSpread: num(row.g_spread_bp),
        source: "DATA.bonds",
      }))
      .filter((row) => {
        if (row.ytm == null || row.ytm < 14 || row.ytm > 24) return false;
        if (row.gSpread == null || row.gSpread <= 0) return false;
        return true;
      })
      .sort((a, b) => (b.ytm || 0) - (a.ytm || 0));
    return filtered.slice(0, 5);
  }

  function stocksWord(n) {
    const n10 = n % 10;
    const n100 = n % 100;
    if (n10 === 1 && n100 !== 11) return "акция";
    if (n10 >= 2 && n10 <= 4 && (n100 < 12 || n100 > 14)) return "акции";
    return "акций";
  }

  function equityTrafficLine(rows) {
    const buys = (rows || []).filter((r) => r && r.tone === "buy" && num(r.mfi) != null && num(r.mfi) < 20);
    if (!buys.length) {
      return "В текущих строках светофора нет акций в зоне сильной перепроданности (MFI < 20) с сигналом Купить.";
    }
    const above = buys.filter((r) => r.trendUp === true).map((r) => r.ticker);
    const below = buys.filter((r) => r.trendUp === false).map((r) => r.ticker);
    const unknown = buys.filter((r) => r.trendUp !== true && r.trendUp !== false).map((r) => r.ticker);
    const parts = [
      "В текущих строках светофора " + buys.length + " " + stocksWord(buys.length)
        + " в зоне сильной перепроданности (MFI < 20) с сигналом Купить.",
    ];
    if (above.length) {
      parts.push("Уже закрепились выше WillTrend: " + above.join(", ")
        + " — более надёжный разворотный сигнал по тренду.");
    } else {
      parts.push("Ни одна из них пока не закрепилась выше WillTrend.");
    }
    if (below.length) {
      parts.push("Ниже WillTrend остаются: " + below.join(", ")
        + " — контртрендовый отскок, входить только от поддержек и без плеча.");
    }
    if (unknown.length) {
      parts.push("Положение относительно WillTrend не определено: " + unknown.join(", ") + ".");
    }
    return parts.join(" ");
  }

  function generateNarrative(ctx) {
    const matrix = (ctx && ctx.matrix) || buildMatrix();
    const equities = (ctx && ctx.equities) || collectEquitySignals();
    const bonds = (ctx && ctx.bonds) || collectBondRows();
    const by = matrix.by || {};

    const imoexUp = !!(by.imoex && by.imoex.up);
    const imoexDown = !!(by.imoex && by.imoex.down);
    const rgbiUp = !!(by.rgbi && by.rgbi.up);
    const rgbiDown = !!(by.rgbi && by.rgbi.down);
    const usdUp = !!(by.usd && by.usd.up);
    const usdDown = !!(by.usd && by.usd.down);

    let macroLine;
    if (imoexUp && rgbiUp && usdDown) {
      macroLine = "Фон: Risk-On. Деньги идут в рисковые активы, доллар слабеет.";
    } else if (imoexDown && rgbiDown && usdUp) {
      macroLine = "Фон: Risk-Off. Инвесторы уходят в защиту, рынок под давлением.";
    } else {
      macroLine = "Фон: Смешанный. Рынок в поиске направления.";
    }

    const buyN = equities.filter((e) => e.tone === "buy").length;
    const sellN = equities.filter((e) => e.tone === "sell").length;
    // Counts from full scan, not just table slice
    let buyAll = buyN;
    let sellAll = sellN;
    const LW = global.LarryWilliams;
    if (LW && LW.scanResults) {
      buyAll = Object.keys(LW.scanResults).filter((t) => LW.scanResults[t].tone === "buy").length;
      sellAll = Object.keys(LW.scanResults).filter((t) => LW.scanResults[t].tone === "sell").length;
    }

    const equityLine = equityTrafficLine(equities);

    const richBonds = bonds.filter((b) => (b.ytm || 0) > 16 && (b.gSpread || 0) > 0);
    let bondLine;
    if (richBonds.length) {
      bondLine =
        "На рынке облигаций есть интересные бумаги (YTM > 16%, G-спред > 0). Это хорошая безрисковая альтернатива акциям.";
    } else if (!bonds.length) {
      bondLine = "На рынке облигаций нет бумаг, проходящих жесткие фильтры. Рекомендуется ждать.";
    } else {
      bondLine = `На рынке облигаций ${bonds.length} бумаг(и) в жёстком фильтре (YTM 14–24%, G-спред > 0).`;
    }

    const riskOn = matrix.regime === "risk_on" || (imoexUp && rgbiUp && usdDown);
    const riskOff =
      matrix.regime === "risk_off" || (imoexDown && (rgbiDown || usdUp));
    const hasBuys = buyAll > 0;
    const hasRichBonds = richBonds.length > 0;

    let verdict = "wait";
    let verdictLine;
    let verdictTone = "mixed";
    if (riskOn && hasBuys && hasRichBonds) {
      verdict = "aggressive";
      verdictTone = "aggressive";
      verdictLine =
        "Итог: Агрессивная стратегия. Покупайте перепроданные акции, но держите облигации как подушку безопасности.";
    } else if (riskOff && !hasBuys) {
      verdict = "defensive";
      verdictTone = "defensive";
      verdictLine = "Итог: Защитная стратегия. Сидите в облигациях или кэше, не покупайте акции.";
    } else if (riskOff && hasBuys) {
      verdict = "tactical";
      verdictTone = "tactical";
      verdictLine = `Итог: Точечный вход. Рынок слаб, но есть отдельные идеи (${buyAll} бумаг). Покупайте только их, с коротким стопом.`;
    } else {
      verdict = "mixed";
      verdictTone = "mixed";
      verdictLine = "Итог: Смешанный режим. Держите базу в облигациях, акции — только точечно.";
    }

    return {
      macroLine,
      equityLine,
      bondLine,
      verdictLine,
      verdict,
      verdictTone,
      buyAll,
      sellAll,
      text: [macroLine, equityLine, bondLine, verdictLine].join("\n\n"),
    };
  }

  function pickBestEquityIdea() {
    const data = pageData();
    let sectorLabel = null;
    let sectorCode = null;
    const RA = global.RrgAgent;
    const bestFromAgent =
      (RA && RA.lastMurphy && RA.lastMurphy.best) ||
      (RA && RA.lastScan && RA.lastScan.best) ||
      null;
    if (bestFromAgent) {
      sectorCode = bestFromAgent.code || bestFromAgent.secid || null;
      sectorLabel = bestFromAgent.short || bestFromAgent.title || sectorCode;
    } else {
      // Offline fallback: 20-session relative strength vs IMOEX from DATA.rrg closes.
      const pack = data.rrg || {};
      const closes = pack.closes || {};
      const bench = closes.IMOEX || [];
      const sectors = Array.isArray(pack.sectors) ? pack.sectors : [];
      let best = null;
      for (const sec of sectors) {
        const arr = closes[sec.code] || [];
        if (arr.length < 25 || bench.length < 25) continue;
        const i1 = arr.length - 1;
        const i0 = i1 - 20;
        const b1 = bench.length - 1;
        const b0 = b1 - 20;
        const a0 = num(arr[i0]);
        const a1 = num(arr[i1]);
        const c0 = num(bench[b0]);
        const c1 = num(bench[b1]);
        if (a0 == null || a1 == null || c0 == null || c1 == null || a0 === 0 || c0 === 0) continue;
        const rel = (a1 / a0 - 1) * 100 - (c1 / c0 - 1) * 100;
        if (!best || rel > best.rel) best = { code: sec.code, short: sec.short || sec.code, rel };
      }
      if (best) {
        sectorCode = best.code;
        sectorLabel = `${best.short} (${best.rel >= 0 ? "+" : ""}${best.rel.toFixed(1)}%)`;
      }
    }
    // P/S floor: deepest below annual floor (imoex basket preferred).
    const papers = ((data.ps_floor || {}).papers) || [];
    let bestPaper = null;
    for (const p of papers) {
      const depth = num(p.depth);
      if (depth == null) continue;
      if (p.basket && p.basket !== "imoex") continue;
      if (!bestPaper || depth < num(bestPaper.depth)) bestPaper = p;
    }
    if (!bestPaper) {
      for (const p of papers) {
        const depth = num(p.depth);
        if (depth == null) continue;
        if (!bestPaper || depth < num(bestPaper.depth)) bestPaper = p;
      }
    }
    const buys = collectEquitySignals().filter((e) => e.tone === "buy");
    const buyTicker = buys.length ? buys[0].ticker : null;
    const floorTicker = bestPaper && bestPaper.t ? String(bestPaper.t).toUpperCase() : null;
    const ticker = floorTicker || buyTicker;
    if (!ticker && !sectorLabel) return null;
    const depthTxt =
      bestPaper && num(bestPaper.depth) != null
        ? `P/S ${fmt(bestPaper.ps, 2)} · к полу ${fmt(bestPaper.depth, 1)}%`
        : buyTicker
          ? `Larry · ${buys[0].label || "Купить"}`
          : "нет сигнала у пола";
    return {
      title: [sectorLabel, ticker].filter(Boolean).join(" · ") || "—",
      sub: depthTxt,
      ticker,
      sector: sectorLabel,
      sectorCode,
    };
  }

  function pickBestBondIdea(bonds) {
    const rows = Array.isArray(bonds) && bonds.length ? bonds : collectBondRows();
    if (!rows.length) return null;
    const best = rows[0];
    return {
      title: best.secid || "—",
      sub: `YTM ${best.ytm == null ? "—" : fmt(best.ytm, 2) + "%"} · G ${
        best.gSpread == null ? "—" : fmt(best.gSpread, 0) + " б.п."
      }`,
    };
  }

  function dataFreshnessStatus() {
    const kpi = (pageData() || {}).kpi || {};
    const imoex = (kpi.imoex && kpi.imoex.date) || "";
    const ofz = (kpi.ofz10 && kpi.ofz10.date) || "";
    const rvi = (kpi.rvi && (kpi.rvi.date || kpi.rvi.as_of)) || "";
    const cny = (kpi.cnyrub && (kpi.cnyrub.date || kpi.cnyrub.as_of)) || "";
    const dates = [ofz, rvi, cny].filter(Boolean);
    const lag = dates.filter((d) => imoex && d < imoex);
    if (!imoex) return { title: "нет IMOEX", sub: "проверьте сборку", tone: "warn" };
    if (!lag.length) {
      return { title: "синхрон", sub: `IMOEX ${imoex}`, tone: "up" };
    }
    const bits = [];
    if (ofz && ofz < imoex) bits.push(`КБД ${ofz}`);
    if (rvi && rvi < imoex) bits.push(`RVI ${rvi}`);
    if (cny && cny < imoex) bits.push(`CNY ${cny}`);
    return {
      title: `отстаёт ${lag.length}`,
      sub: bits.join(" · ") || `IMOEX ${imoex}`,
      tone: "warn",
    };
  }

  function renderBriefing(ctx) {
    const matrix = (ctx && ctx.matrix) || buildMatrix();
    const bonds = (ctx && ctx.bonds) || collectBondRows();
    const regimeEl = el("mhBriefRegime");
    const regimeSub = el("mhBriefRegimeSub");
    const equityEl = el("mhBriefEquity");
    const equitySub = el("mhBriefEquitySub");
    const bondEl = el("mhBriefBond");
    const bondSub = el("mhBriefBondSub");
    const freshEl = el("mhBriefFresh");
    const freshSub = el("mhBriefFreshSub");
    const card = (id) => {
      const node = document.querySelector(`#mhBriefing .mh-brief-card[data-brief="${id}"]`);
      return node;
    };

    if (regimeEl) {
      const text = matrix.regimeText || "—";
      regimeEl.textContent = text.replace(/^Режим:\s*/i, "") || "—";
      if (regimeSub) {
        const lei = (((pageData() || {}).macroRadar || {}).lei) || {};
        const leiVal = num(lei.value != null ? lei.value : lei.last);
        regimeSub.textContent =
          leiVal != null ? `LEI ${fmt(leiVal, 2)} · Мерфи` : "LEI / Мерфи";
      }
      const tone =
        matrix.regime === "risk_on" ? "up" : matrix.regime === "risk_off" ? "down" : "";
      const c = card("regime");
      if (c) c.dataset.tone = tone;
    }

    const equity = pickBestEquityIdea();
    if (equityEl) equityEl.textContent = equity ? equity.title : "нет идеи";
    if (equitySub) equitySub.textContent = equity ? equity.sub : "RRG + пол P/S";
    const ec = card("equity");
    if (ec) ec.dataset.tone = equity ? "up" : "";

    const bond = pickBestBondIdea(bonds);
    if (bondEl) bondEl.textContent = bond ? bond.title : "нет бумаг";
    if (bondSub) bondSub.textContent = bond ? bond.sub : "жёсткий фильтр пуст";
    const bc = card("bond");
    if (bc) bc.dataset.tone = bond ? "up" : "warn";

    const fresh = dataFreshnessStatus();
    if (freshEl) freshEl.textContent = fresh.title;
    if (freshSub) freshSub.textContent = fresh.sub;
    const fc = card("fresh");
    if (fc) fc.dataset.tone = fresh.tone || "";

    const nsiPack = (((pageData() || {}).almanac_issue) || {}).nsi || {};
    const nsiEl = el("mhBriefNsi");
    const nsiSub = el("mhBriefNsiSub");
    const nsiCard = card("nsi") || document.getElementById("mhBriefNsiCard");
    if (nsiEl) {
      nsiEl.textContent =
        nsiPack.nsi == null ? "н/д" : `${Number(nsiPack.nsi) >= 0 ? "+" : ""}${Number(nsiPack.nsi).toFixed(0)}`;
    }
    if (nsiSub) {
      const scale = "Сумма оценок новостей за месяц (−2…+2)";
      if (nsiPack.nsi == null) nsiSub.textContent = scale;
      else if (Number(nsiPack.nsi) < 0) {
        nsiSub.textContent = `${scale} · Негативный фон (покупки акций по плану при NSI ≥ 0)`;
      } else {
        nsiSub.textContent = `${scale} · Фон не негативный (покупки акций по плану при NSI ≥ 0)`;
      }
    }
    if (nsiCard) {
      nsiCard.title =
        nsiPack.tooltip ||
        "Шкала балла события: −2 сильный шок, −1 негатив, 0 нейтрально, +1 позитив, +2 сильный позитив.";
      nsiCard.dataset.tone =
        nsiPack.nsi == null ? "" : Number(nsiPack.nsi) >= 0 ? "up" : "down";
    }

    const bpiPack = (pageData() || {}).bullishPercent || {};
    const market = bpiPack.market || {};
    const sectors = bpiPack.sectors || [];
    const bpiEl = el("mhBriefBpi");
    const bpiSub = el("mhBriefBpiSub");
    const bpiCard = card("bpi") || document.getElementById("mhBriefBpiCard");
    if (bpiEl) {
      if (market.bpi == null) {
        bpiEl.textContent = "н/д";
      } else {
        bpiEl.textContent =
          `${Number(market.bpi).toFixed(1)}% (${market.n_buy != null ? market.n_buy : "—"}/${market.n_used != null ? market.n_used : "—"})`;
      }
    }
    if (bpiSub) {
      const ranked = sectors
        .filter((s) => s && s.bpi != null)
        .slice()
        .sort((a, b) => Number(b.bpi) - Number(a.bpi));
      const strong = ranked
        .slice(0, 2)
        .map((s) => `${s.id} ${Number(s.bpi).toFixed(0)}%`)
        .join(", ");
      const weak = ranked
        .slice(-2)
        .reverse()
        .map((s) => `${s.id} ${Number(s.bpi).toFixed(0)}%`)
        .join(", ");
      const regime =
        market.regime_title ||
        (bpiPack.verdict && bpiPack.verdict.title) ||
        "BPI";
      bpiSub.textContent = strong
        ? `${regime} · ↑ ${strong} · ↓ ${weak}`
        : regime;
    }
    const ciPack = (pageData() || {}).compositeIndex || {};
    const ciLatest = ciPack.latest || {};
    const ciEl = el("mhBriefComposite");
    const ciSub = el("mhBriefCompositeSub");
    const ciCard = card("composite") || document.getElementById("mhBriefCompositeCard");
    if (ciEl) {
      if (ciLatest.value == null) ciEl.textContent = "н/д";
      else {
        ciEl.textContent =
          Number(ciLatest.value).toFixed(1) +
          " · " +
          (ciLatest.regime_label || "режим");
      }
    }
    if (ciSub) {
      const w = ciLatest.chg_week;
      const m = ciLatest.chg_month;
      const fmtChg = (x) =>
        x == null || !isFinite(Number(x))
          ? "—"
          : (Number(x) > 0 ? "+" : "") + Number(x).toFixed(1);
      ciSub.textContent = `нед. ${fmtChg(w)} · мес. ${fmtChg(m)}`;
    }
    if (ciCard) {
      const reg = ciLatest.regime || "";
      ciCard.dataset.tone = reg === "bull" ? "up" : reg === "bear" ? "down" : reg === "neutral" ? "warn" : "";
      ciCard.title = ciLatest.action || "Авторский композитный индекс РФ";
    }

    if (bpiCard) {
      const code = (bpiPack.verdict && bpiPack.verdict.code) || "";
      const regime = market.regime || "";
      bpiCard.dataset.tone =
        code === "bullish" || regime === "bull_confirmed" || regime === "bull_overbought" || regime === "bull_alert"
          ? "up"
          : code === "caution" || regime === "bear_control" || regime === "bear_correction"
            ? "warn"
            : code === "bearish" || regime === "bear_confirmed" || regime === "bear_alert"
              ? "down"
              : "";
      bpiCard.title = "Открыть BPI на вкладке 12 · Индексы и акции";
    }
  }

  function renderGauge(gauge) {
    const fill = el("mhRiskFill");
    const label = el("mhRiskLabel");
    const scoreEl = el("mhRiskScore");
    if (scoreEl) scoreEl.textContent = gauge ? String(gauge.score) : "—";
    if (label) label.textContent = gauge ? gauge.zoneLabel : "Нет данных";
    if (fill) {
      fill.style.width = `${gauge ? gauge.score : 0}%`;
      fill.dataset.zone = gauge ? gauge.zone : "none";
    }
    const wrap = el("mhRiskGauge");
    if (wrap) wrap.dataset.zone = gauge ? gauge.zone : "none";
  }

  function renderMatrix(matrix) {
    const grid = el("mhMatrixGrid");
    const regime = el("mhMatrixRegime");
    if (!grid) return;
    if (!matrix || !matrix.cells || !matrix.cells.length) {
      grid.innerHTML = `<div class="mh-empty">Нет данных</div>`;
      if (regime) regime.textContent = "Нет данных";
      return;
    }
    grid.innerHTML = matrix.cells
      .map((c) => {
        const chg = c.chgPct == null ? "—" : pct(c.chgPct);
        const lvl = c.last == null ? "—" : fmt(c.last, c.id === "ofz10" ? 2 : 2);
        let fxNote = "";
        if ((c.id === "usd" || c.id === "cny") && c.chgPct != null) {
          if (c.chgPct > 0) fxNote = `<div class="mh-fx-note">Давление на ЦБ · Плюс экспортёрам</div>`;
          else if (c.chgPct < 0) fxNote = `<div class="mh-fx-note">Поддержка ЦБ и ОФЗ · Минус экспортёрам</div>`;
        }
        return `<div class="mh-cell mh-${c.dir}${c.stress ? " mh-stress" : ""}" data-id="${c.id}">
          <div class="mh-cell-top"><span class="mh-emoji">${c.emoji}</span><span class="mh-name">${c.name}</span></div>
          <div class="mh-sub">${c.sub}</div>
          <div class="mh-state">${c.stateLabel}</div>
          <div class="mh-meta"><span>${lvl}</span><span>${chg}</span></div>
          ${fxNote}
        </div>`;
      })
      .join("");
    if (regime) {
      regime.textContent = matrix.regimeText || "—";
      regime.dataset.regime = matrix.regime || "mixed";
    }
  }

  function renderEquityTable(rows) {
    const body = el("mhEquityBody");
    if (!body) return;
    if (!rows.length) {
      body.innerHTML = `<tr><td colspan="4" class="mh-empty">Нет данных / нет сигналов Купить·Продавать</td></tr>`;
      return;
    }
    body.innerHTML = rows
      .map((r) => {
        const trend =
          r.trendUp == null ? "—" : r.trendUp ? "Выше WillTrend" : "Ниже WillTrend";
        const sig =
          r.tone === "buy" ? "🟢 Купить" : r.tone === "sell" ? "🔴 Продавать" : r.label || "—";
        return `<tr class="mh-${r.tone}">
          <td class="mono">${r.ticker}</td>
          <td>${sig}</td>
          <td>${r.mfi == null ? "—" : fmt(r.mfi, 1)}</td>
          <td>${trend}</td>
        </tr>`;
      })
      .join("");
  }

  function renderBondTable(rows) {
    const body = el("mhBondBody");
    if (!body) return;
    if (!rows.length) {
      body.innerHTML = `<tr><td colspan="4" class="mh-empty">Нет данных</td></tr>`;
      return;
    }
    body.innerHTML = rows
      .map(
        (r) => `<tr>
          <td class="mono">${r.secid}</td>
          <td>${r.ytm == null ? "—" : fmt(r.ytm, 2) + "%"}</td>
          <td>${r.duration == null ? "—" : fmt(r.duration, 2)}</td>
          <td>${r.gSpread == null ? "—" : fmt(r.gSpread, 0)}</td>
        </tr>`
      )
      .join("");
  }

  function renderNarrative(narrative) {
    const box = el("narrative-output");
    if (!box) return;
    if (!narrative) {
      box.textContent = "Нет данных";
      box.dataset.tone = "none";
      return;
    }
    box.dataset.tone = narrative.verdictTone || "mixed";
    const escLine = (line) => String(line == null ? "" : line).replace(/[&<>"']/g, (ch) => ({
      "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
    }[ch]));
    box.innerHTML = [
      narrative.equityLine,
      narrative.macroLine,
      narrative.bondLine,
      `<strong>${escLine(narrative.verdictLine)}</strong>`,
    ]
      .map((line, idx) => `<p>${idx === 3 ? line : escLine(line)}</p>`)
      .join("");
  }

  function fmtCell(v, unit) {
    if (v == null || Number.isNaN(v)) return "—";
    const n = typeof v === "number" ? v : Number(v);
    if (Number.isNaN(n)) return "—";
    const abs = Math.abs(n);
    const digits = abs >= 100 ? 1 : 2;
    return `${n.toFixed(digits)}${unit ? " " + unit : ""}`;
  }

  function renderEconomyPanel() {
    const host = el("mhEconomyPanel");
    if (!host) return;
    const title = el("mhEconomyTitle");
    const data = (pageData() && pageData().economyRf) || null;
    if (!data || !data.ok || data.hidden) {
      host.dataset.ok = "0";
      host.dataset.hidden = "1";
      if (title) title.dataset.hidden = "1";
      host.innerHTML = "";
      return;
    }
    host.dataset.ok = "1";
    host.dataset.hidden = "0";
    if (title) title.dataset.hidden = "0";
    const tableRows = (data.table || [])
      .map((r) => {
        const trend = r.trend || "—";
        return `<tr data-trend="${trend}">
          <td>${r.name || r.id || "—"}</td>
          <td class="mono">${fmtCell(r.now, r.unit)}</td>
          <td class="mono">${fmtCell(r.month_ago, r.unit)}</td>
          <td class="mh-eco-trend">${trend}</td>
          <td>${r.meaning || "—"}</td>
        </tr>`;
      })
      .join("");
    const idx = data.indices_text || {};
    const sig = data.signals || {};
    const missing = (data.missing || [])
      .map((m) => `<li>${m}</li>`)
      .join("");
    const checks = (data.check_soon || [])
      .map((m) => `<li>${m}</li>`)
      .join("");
    const chg = data.changes_20d || {};
    host.innerHTML = `
      <div class="mh-economy-meta">Срез: <b>${data.as_of || "—"}</b> · ${data.source || ""}</div>
      <p class="mh-economy-summary">${data.summary || ""}</p>
      <div class="mh-economy-chg">
        <span>20д IMOEX: <b>${fmtCell(chg.IMOEX, "%")}</b></span>
        <span>RGBI: <b>${fmtCell(chg.RGBI, "%")}</b></span>
        <span>USD/RUB: <b>${fmtCell(chg.USDRUB, "%")}</b></span>
      </div>
      <div class="mh-table-wrap mh-economy-table-wrap">
        <table>
          <thead>
            <tr><th>Показатель</th><th>Сейчас</th><th>Месяц назад</th><th>Тренд</th><th>Что значит</th></tr>
          </thead>
          <tbody>${tableRows || `<tr><td colspan="5" class="mh-empty">Пусто</td></tr>`}</tbody>
        </table>
      </div>
      <div class="mh-economy-block">
        <h4>Индексы</h4>
        <ul>
          <li><strong>STRESS</strong> — ${idx.STRESS_INDEX || "—"}</li>
          <li><strong>FIN_COND</strong> — ${idx.FIN_COND_INDEX || "—"}</li>
          <li><strong>OVERHEAT</strong> — ${idx.OVERHEAT_INDEX || "—"}</li>
          <li><strong>LEADING_INFL</strong> — ${idx.LEADING_INFLATION || "—"}</li>
          <li><strong>FEAR&amp;GREED</strong> — ${idx.FEAR_GREED || "—"}</li>
          <li><strong>DIFFUSION</strong> — ${idx.DIFFUSION_INDEX || "—"}</li>
          <li><strong>MCI</strong> — ${idx.MCI || "—"}</li>
          <li><strong>FMI</strong> — ${idx.FMI || "—"}</li>
          <li><strong>РЕЖИМ</strong> — ${idx.REGIME || "—"}</li>
        </ul>
      </div>
      ${
        (data.report_preview || []).length
          ? `<div class="mh-economy-block"><h4>Краткие выводы</h4><ul>${(data.report_preview || [])
              .slice(0, 12)
              .map(
                (r) =>
                  `<li><strong>${r.title || r.id}</strong>: ${r.verdict || "—"}</li>`
              )
              .join("")}</ul></div>`
          : ""
      }
      <div class="mh-economy-block">
        <h4>Сигналы</h4>
        <ul>
          <li><strong>RGBI_SIGNAL</strong> — ${sig.RGBI_SIGNAL || "—"}</li>
          <li><strong>REAL_RATE</strong> — ${sig.REAL_RATE_SIGN || "—"}</li>
          <li><strong>CASH_SHARE</strong> — ${sig.CASH_SHARE_TEXT || "—"}</li>
          <li><strong>DEPOSIT_REAL</strong> — ${
            sig.DEPOSIT_REAL_TEXT ||
            (sig.DEPOSIT_REAL_RATE != null
              ? fmtCell(sig.DEPOSIT_REAL_RATE, "п.п.")
              : "—")
          }</li>
        </ul>
      </div>
      ${
        data.leading_note
          ? `<p class="mh-economy-lead"><strong>Опережение:</strong> ${data.leading_note}</p>`
          : ""
      }
      <div class="mh-economy-block">
        <h4>Люди</h4>
        <p>${data.people || "—"}</p>
      </div>
      <div class="mh-economy-block">
        <h4>Что проверить</h4>
        <ul>${checks || "<li>—</li>"}</ul>
      </div>
      ${
        missing
          ? `<div class="mh-economy-block mh-economy-missing"><h4>Не хватает данных</h4><ul>${missing}</ul></div>`
          : ""
      }
      <p class="mh-economy-disc">${data.disclaimer || ""}</p>
    `;
  }

  async function ensureLarryScan() {
    const LW = global.LarryWilliams;
    if (!LW || typeof LW.scanAllTickers !== "function") return;
    const keys = Object.keys(LW.scanResults || {});
    const actionable = keys.filter((t) => {
      const tone = LW.scanResults[t] && LW.scanResults[t].tone;
      return tone === "buy" || tone === "sell" || tone === "wait";
    });
    if (actionable.length >= 8) return;
    try {
      await LW.scanAllTickers();
    } catch (err) {
      console.warn("[MacroHome] Larry scan failed", err);
    }
  }

  async function ensureBondScan(force) {
    const BA = global.BondAgent;
    if (!BA) return;
    if (!force && BA.lastScan && Array.isArray(BA.lastScan.filteredBonds) && BA.lastScan.filteredBonds.length) {
      return;
    }
    // Live ISS bond scan is optional; keep offline DATA.bonds fallback.
    // TODO: call BondAgent.scanBonds() when network/ISS available for liquidity filter.
    if (force && typeof BA.scanBonds === "function") {
      try {
        await Promise.resolve(BA.scanBonds());
      } catch (err) {
        console.warn("[MacroHome] Bond scan failed — using DATA.bonds", err);
      }
    }
  }

  async function refresh(opts) {
    if (MH.refreshing) return MH.last;
    MH.refreshing = true;
    const status = el("mhStatus");
    if (status) status.textContent = "Обновление…";
    try {
      const force = !!(opts && opts.force);
      if (force && global.MacroRadar && typeof global.MacroRadar.renderAll === "function") {
        try {
          await global.MacroRadar.renderAll({ refresh: true });
        } catch (_) {}
      }
      await ensureLarryScan();
      await ensureBondScan(force);

      const matrix = buildMatrix();
      const gauge = calculateRiskGauge(matrix);
      const equities = collectEquitySignals();
      const bonds = collectBondRows();
      const narrative = generateNarrative({ matrix, equities, bonds });

      renderBriefing({ matrix, equities, bonds, narrative });
      renderGauge(gauge);
      renderMatrix(matrix);
      renderEquityTable(equities);
      renderBondTable(bonds);
      renderNarrative(narrative);
      renderEconomyPanel();
      if (global.YardeniMacro && typeof global.YardeniMacro.renderMacro === "function") {
        try {
          global.YardeniMacro.renderMacro("ydMacroHost");
        } catch (err) {
          console.warn("[MacroHome] YardeniMacro render failed", err);
        }
      }
      if (global.MacroPulse && typeof global.MacroPulse.renderMacro === "function") {
        try {
          global.MacroPulse.renderMacro("mpMacroHost");
        } catch (err) {
          console.warn("[MacroHome] MacroPulse render failed", err);
        }
      }
      if (global.FinancialVelocity && typeof global.FinancialVelocity.renderMacro === "function") {
        try {
          global.FinancialVelocity.renderMacro("fvMacroHost");
        } catch (err) {
          console.warn("[MacroHome] FinancialVelocity render failed", err);
        }
      }
      if (global.FortsBasis && typeof global.FortsBasis.renderMacro === "function") {
        try {
          global.FortsBasis.renderMacro("fbMacroHost");
        } catch (err) {
          console.warn("[MacroHome] FortsBasis render failed", err);
        }
      }

      MH.last = { matrix, gauge, equities, bonds, narrative, at: Date.now() };
      MH.ready = true;
      if (status) {
        const asOf = (pageData().built_at_label) || "—";
        status.textContent = `Готово · данные ${asOf}`;
      }
      return MH.last;
    } catch (err) {
      console.error("[MacroHome] refresh failed", err);
      if (status) status.textContent = "Ошибка обновления";
      const box = el("narrative-output");
      if (box) {
        box.textContent = "Нет данных";
        box.dataset.tone = "none";
      }
      return null;
    } finally {
      MH.refreshing = false;
    }
  }

  function openIndicesBpi(groupId) {
    if (typeof global.openTabByName === "function") {
      global.openTabByName("sentiment");
    } else {
      const btn = document.querySelector('button[data-tab="indices"]');
      if (btn) btn.click();
    }
    const go = function () {
      if (groupId && global.BullishPercent && typeof global.BullishPercent.focusGroup === "function") {
        global.BullishPercent.focusGroup(groupId);
      }
      const host =
        document.getElementById("isSentimentHub") ||
        document.getElementById("isBpiHost") ||
        document.getElementById("bpFocusHost");
      if (host) host.scrollIntoView({ behavior: "smooth", block: "start" });
    };
    requestAnimationFrame(function () {
      setTimeout(go, 40);
    });
  }

  function bindUi() {
    const btn = el("mhRefreshBtn");
    if (btn && !btn.dataset.bound) {
      btn.dataset.bound = "1";
      btn.addEventListener("click", () => {
        refresh({ force: true });
      });
    }
    const briefing = el("mhBriefing");
    if (briefing && !briefing.dataset.bpiBound) {
      briefing.dataset.bpiBound = "1";
      const open = function (ev) {
        const hit =
          ev.target && ev.target.closest
            ? ev.target.closest('[data-brief="bpi"]')
            : null;
        if (!hit || !briefing.contains(hit)) return;
        ev.preventDefault();
        openIndicesBpi();
      };
      briefing.addEventListener("click", open);
      briefing.addEventListener("keydown", function (ev) {
        if (ev.key !== "Enter" && ev.key !== " ") return;
        open(ev);
      });
    }
  }

  function init() {
    bindUi();
    refresh({ force: false });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }

  MH.buildMatrix = buildMatrix;
  MH.calculateRiskGauge = calculateRiskGauge;
  MH.generateNarrative = generateNarrative;
  MH.collectEquitySignals = collectEquitySignals;
  MH.collectBondRows = collectBondRows;
  MH.openIndicesBpi = openIndicesBpi;
  MH.refresh = refresh;
  MH.renderAll = refresh;
  global.MacroHome = MH;
  global.openIndicesBpi = openIndicesBpi;
})(typeof window !== "undefined" ? window : globalThis);
