/**
 * Macro Radar — John Murphy intermarket panel + Russian LEI.
 * Standalone: uses DATA.macroRadar (+ optional MOEX ISS refresh).
 * Exposes window.MacroRadar for the dashboard and tests.
 */
(function (global) {
  "use strict";

  const WEIGHTS = {
    rate: 0.3,
    slope: 0.2,
    rgbi: 0.2,
    imoex: 0.15,
    fx: 0.15,
  };

  const WARN_TEXT =
    "ВНИМАНИЕ: Макро-индикаторы сигнализируют о риске замедления экономики. Рекомендуется снизить долю рисковых активов";

  const MR = {
    version: "1.1.0",
    ready: false,
    data: null,
    lei: null,
    warning: null,
    charts: null,
    dockChart: null,
    dockOpen: false,
    candleSeries: null,
    leiPaneChart: null,
    leiPaneSeries: null,
    leiPaneOn: false,
    leiRangeUnsub: null,
  };

  function pageData() {
    // Main dashboard declares `const DATA = …` (lexical global), not window.DATA.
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

  function themeColor(name, fallback) {
    try {
      const v = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
      return v || fallback;
    } catch (_) {
      return fallback;
    }
  }

  function chartBase(height) {
    const LC = global.LightweightCharts;
    if (!LC) return null;
    return {
      height,
      layout: {
        background: { color: themeColor("--chart-bg", "#FCF8E3") },
        textColor: themeColor("--chart-text", "#1C1915"),
        fontSize: 11,
        fontFamily: "JetBrains Mono, Consolas, monospace",
        attributionLogo: false,
      },
      grid: {
        vertLines: { color: themeColor("--chart-grid", "rgba(160,125,58,0.35)") },
        horzLines: { color: themeColor("--chart-grid", "rgba(160,125,58,0.35)") },
      },
      rightPriceScale: { borderColor: themeColor("--rule", "#B89856"), minimumWidth: 64 },
      timeScale: { borderColor: themeColor("--rule", "#B89856"), timeVisible: false },
      crosshair: { mode: LC.CrosshairMode ? LC.CrosshairMode.Normal : 0 },
    };
  }

  function sortedPairs(map) {
    if (!map || typeof map !== "object") return [];
    return Object.keys(map)
      .filter((k) => num(map[k]) != null)
      .sort()
      .map((k) => ({ time: k, value: Number(map[k]) }));
  }

  function toMap(rows) {
    const out = Object.create(null);
    (rows || []).forEach((r) => {
      const t = r && (r.time || r.date);
      const v = num(r && (r.value != null ? r.value : r.close));
      if (t && v != null) out[t] = v;
    });
    return out;
  }

  function lineData(map) {
    return sortedPairs(map);
  }

  /**
   * Expanding z-score (minPeriods default 60). Returns aligned array of {time,z}.
   */
  function expandingZ(pairs, minPeriods) {
    const need = minPeriods == null ? 60 : minPeriods;
    const out = [];
    let sum = 0;
    let sumSq = 0;
    for (let i = 0; i < pairs.length; i += 1) {
      const v = pairs[i].value;
      sum += v;
      sumSq += v * v;
      const n = i + 1;
      if (n < need) {
        out.push({ time: pairs[i].time, z: null });
        continue;
      }
      const mean = sum / n;
      const var_ = Math.max(0, sumSq / n - mean * mean);
      const std = Math.sqrt(var_);
      const z = std < 1e-12 ? 0 : (v - mean) / std;
      out.push({ time: pairs[i].time, z });
    }
    return out;
  }

  function alignComponent(map, dates) {
    const out = [];
    let last = null;
    dates.forEach((d) => {
      if (map[d] != null) last = map[d];
      out.push(last == null ? null : last);
    });
    return out;
  }

  /**
   * fetchMacroData — assemble series from embedded DATA, with optional ISS refresh.
   * Returns a Promise resolving to the macro pack used by LEI.
   */
  async function fetchMacroData(options) {
    const opts = options || {};
    const embedded = (pageData().macroRadar) || {};
    const pack = {
      asOf: embedded.asOf || null,
      source: embedded.source || "DATA.macroRadar",
      keyRate: Object.assign({}, embedded.keyRate || {}),
      curve: {
        latest: embedded.curve && embedded.curve.latest ? embedded.curve.latest.slice() : [],
        history: Object.assign({}, (embedded.curve && embedded.curve.history) || {}),
        slope: Object.assign({}, (embedded.curve && embedded.curve.slope) || {}),
      },
      rgbi: Object.assign({}, embedded.rgbi || {}),
      imoex: Object.assign({}, embedded.imoex || {}),
      usdrub: Object.assign({}, embedded.usdrub || {}),
      cnyrub: Object.assign({}, embedded.cnyrub || {}),
    };

    if (opts.refresh === false || opts.skipIss) {
      MR.data = pack;
      return pack;
    }

    // Best-effort live refresh when network is available (ignored offline / file://).
    try {
      const controller = new AbortController();
      const timer = setTimeout(() => controller.abort(), opts.timeoutMs || 4500);
      const [idxJson, zcycJson] = await Promise.all([
        fetch(
          "https://iss.moex.com/iss/engines/stock/markets/index/securities/RGBI.json?iss.meta=off&iss.only=marketdata",
          { signal: controller.signal }
        )
          .then((r) => (r.ok ? r.json() : null))
          .catch(() => null),
        fetch("https://iss.moex.com/iss/engines/stock/zcyc.json?iss.meta=off", {
          signal: controller.signal,
        })
          .then((r) => (r.ok ? r.json() : null))
          .catch(() => null),
      ]);
      clearTimeout(timer);

      if (idxJson && idxJson.marketdata && idxJson.marketdata.data) {
        const cols = idxJson.marketdata.columns || [];
        const iLast = cols.indexOf("LAST");
        const iSec = cols.indexOf("SECID");
        const row = (idxJson.marketdata.data || []).find((r) => r[iSec] === "RGBI");
        if (row && iLast >= 0 && num(row[iLast]) != null) {
          const today = new Date();
          const stamp =
            today.getFullYear() +
            "-" +
            String(today.getMonth() + 1).padStart(2, "0") +
            "-" +
            String(today.getDate()).padStart(2, "0");
          pack.rgbi[stamp] = Number(row[iLast]);
          pack.source = (pack.source || "") + "+ISS.RGBI";
        }
      }

      if (zcycJson && zcycJson.yearyields) {
        const cols = zcycJson.yearyields.columns || [];
        const rows = zcycJson.yearyields.data || [];
        const iPer = cols.indexOf("period");
        const iVal = cols.indexOf("value");
        const byYear = Object.create(null);
        rows.forEach((r) => {
          const per = num(r[iPer]);
          const val = num(r[iVal]);
          if (per != null && val != null) byYear[per] = val;
        });
        const pick = (y) => {
          if (byYear[y] != null) return byYear[y];
          const keys = Object.keys(byYear)
            .map(Number)
            .sort((a, b) => a - b);
          if (!keys.length) return null;
          if (y <= keys[0]) return byYear[keys[0]];
          if (y >= keys[keys.length - 1]) return byYear[keys[keys.length - 1]];
          for (let i = 0; i < keys.length - 1; i += 1) {
            if (keys[i] <= y && y <= keys[i + 1]) {
              const w = (y - keys[i]) / (keys[i + 1] - keys[i]);
              return byYear[keys[i]] * (1 - w) + byYear[keys[i + 1]] * w;
            }
          }
          return null;
        };
        const latest = [
          { tenor: "1Y", years: 1, ytm: pick(1) },
          { tenor: "2Y", years: 2, ytm: pick(2) },
          { tenor: "5Y", years: 5, ytm: pick(5) },
          { tenor: "10Y", years: 10, ytm: pick(10) },
        ].filter((p) => p.ytm != null);
        if (latest.length) {
          pack.curve.latest = latest;
          const y2 = pick(2);
          const y10 = pick(10);
          if (y2 != null && y10 != null) {
            const today = new Date();
            const stamp =
              today.getFullYear() +
              "-" +
              String(today.getMonth() + 1).padStart(2, "0") +
              "-" +
              String(today.getDate()).padStart(2, "0");
            pack.curve.slope[stamp] = y10 - y2;
            pack.curve.history[stamp] = {
              t_1y: pick(1),
              t_2y: y2,
              t_5y: pick(5),
              t_10y: y10,
            };
          }
          pack.source = (pack.source || "") + "+ISS.zcyc";
        }
      }
    } catch (_) {
      /* offline — keep embedded */
    }

    MR.data = pack;
    return pack;
  }

  /**
   * calculateRussianLEI(data) — composite 100-centered LEI.
   * Weights: rate 30%, slope 20%, RGBI 20%, IMOEX 15%, USD/RUB 15%.
   * Rising rate / weaker RUB / inverted curve subtract from LEI.
   */
  function calculateRussianLEI(data) {
    const pack = data || MR.data || pageData().macroRadar || {};
    const rateMap = pack.keyRate || {};
    const slopeMap = (pack.curve && pack.curve.slope) || {};
    const rgbiMap = pack.rgbi || {};
    const imoexMap = pack.imoex || {};
    const fxMap = pack.usdrub || {};

    const dateSet = Object.create(null);
    [rateMap, slopeMap, rgbiMap, imoexMap, fxMap].forEach((m) => {
      Object.keys(m || {}).forEach((d) => {
        dateSet[d] = true;
      });
    });
    const dates = Object.keys(dateSet).sort();
    if (dates.length < 30) {
      return {
        series: [],
        components: [],
        last: null,
        change1m: null,
        change6m: null,
        tone: "flat",
        asOf: null,
      };
    }

    const rateVals = alignComponent(rateMap, dates);
    const slopeVals = alignComponent(slopeMap, dates);
    const rgbiVals = alignComponent(rgbiMap, dates);
    const imoexVals = alignComponent(imoexMap, dates);
    const fxVals = alignComponent(fxMap, dates);

    function zSeries(vals) {
      const pairs = [];
      vals.forEach((v, i) => {
        if (v != null) pairs.push({ time: dates[i], value: v, idx: i });
      });
      const zs = expandingZ(
        pairs.map((p) => ({ time: p.time, value: p.value })),
        60
      );
      const byIdx = Object.create(null);
      pairs.forEach((p, j) => {
        byIdx[p.idx] = zs[j] ? zs[j].z : null;
      });
      return dates.map((_, i) => (byIdx[i] == null ? null : byIdx[i]));
    }

    // Bullish orientation: −rate, +slope, +RGBI, +IMOEX, −USD/RUB
    const zRate = zSeries(rateVals).map((z) => (z == null ? null : -z));
    const zSlope = zSeries(slopeVals);
    const zRgbi = zSeries(rgbiVals);
    const zImoex = zSeries(imoexVals);
    const zFx = zSeries(fxVals).map((z) => (z == null ? null : -z));

    const series = [];
    const components = [];
    for (let i = 0; i < dates.length; i += 1) {
      const parts = {
        rate: zRate[i],
        slope: zSlope[i],
        rgbi: zRgbi[i],
        imoex: zImoex[i],
        fx: zFx[i],
      };
      if (
        parts.rate == null ||
        parts.slope == null ||
        parts.rgbi == null ||
        parts.imoex == null ||
        parts.fx == null
      ) {
        continue;
      }
      const score =
        WEIGHTS.rate * parts.rate +
        WEIGHTS.slope * parts.slope +
        WEIGHTS.rgbi * parts.rgbi +
        WEIGHTS.imoex * parts.imoex +
        WEIGHTS.fx * parts.fx;
      const lei = 100 + 10 * score;
      series.push({ time: dates[i], value: lei });
      components.push({
        time: dates[i],
        rate: rateVals[i],
        slope: slopeVals[i],
        rgbi: rgbiVals[i],
        imoex: imoexVals[i],
        usdrub: fxVals[i],
        z: parts,
        lei,
      });
    }

    const last = series.length ? series[series.length - 1] : null;
    const look1m = Math.min(21, series.length - 1);
    const look6m = Math.min(126, series.length - 1);
    const prev1 = look1m > 0 ? series[series.length - 1 - look1m] : null;
    const prev6 = look6m > 0 ? series[series.length - 1 - look6m] : null;
    const change1m =
      last && prev1 && prev1.value ? ((last.value - prev1.value) / prev1.value) * 100 : null;
    const change6m =
      last && prev6 && prev6.value ? ((last.value - prev6.value) / prev6.value) * 100 : null;

    let tone = "flat";
    if (change1m != null) {
      if (change1m > 0.05) tone = "up";
      else if (change1m < -0.05) tone = "down";
    }
    if (change6m != null && change6m <= -4) tone = "alert";

    const result = {
      series,
      components,
      last,
      change1m,
      change6m,
      tone,
      asOf: last ? last.time : null,
      weights: Object.assign({}, WEIGHTS),
    };
    MR.lei = result;
    return result;
  }

  function monthEnds(series) {
    const byMonth = Object.create(null);
    (series || []).forEach((p) => {
      const m = String(p.time).slice(0, 7);
      byMonth[m] = p;
    });
    return Object.keys(byMonth)
      .sort()
      .map((m) => byMonth[m]);
  }

  /**
   * checkMacroWarning — LEI falls 3 months in a row AND RGBI also falls.
   */
  function checkMacroWarning(leiResult, data) {
    const lei = leiResult || MR.lei || calculateRussianLEI(data || MR.data);
    const pack = data || MR.data || pageData().macroRadar || {};
    const months = monthEnds(lei.series || []);
    let leiFalling = false;
    if (months.length >= 4) {
      const a = months[months.length - 4].value;
      const b = months[months.length - 3].value;
      const c = months[months.length - 2].value;
      const d = months[months.length - 1].value;
      leiFalling = b < a && c < b && d < c;
    }

    const rgbiPairs = sortedPairs(pack.rgbi || {});
    let rgbiFalling = false;
    if (rgbiPairs.length >= 2) {
      const rgbiMonths = monthEnds(rgbiPairs);
      if (rgbiMonths.length >= 2) {
        const prev = rgbiMonths[rgbiMonths.length - 2].value;
        const last = rgbiMonths[rgbiMonths.length - 1].value;
        rgbiFalling = last < prev;
      } else {
        const look = Math.min(63, rgbiPairs.length - 1);
        rgbiFalling = rgbiPairs[rgbiPairs.length - 1].value < rgbiPairs[rgbiPairs.length - 1 - look].value;
      }
    }

    const active = !!(leiFalling && rgbiFalling);
    const warning = {
      active,
      leiFalling,
      rgbiFalling,
      text: active ? WARN_TEXT : "",
      asOf: lei.asOf || null,
    };
    MR.warning = warning;
    return warning;
  }

  function destroyCharts() {
    if (MR.charts) {
      Object.keys(MR.charts).forEach((k) => {
        try {
          MR.charts[k].remove();
        } catch (_) {}
      });
    }
    MR.charts = null;
    if (MR.dockChart) {
      try {
        MR.dockChart.remove();
      } catch (_) {}
      MR.dockChart = null;
    }
  }

  function leiColor(tone) {
    if (tone === "alert") return "#c41e1e";
    if (tone === "up") return "#1b6b3a";
    if (tone === "down") return "#a62626";
    return themeColor("--blue", "#1D3E6E");
  }

  function renderKpis(lei, pack, warning) {
    const root = document.getElementById("mrKpis");
    if (!root) return;
    const lastComp = lei.components && lei.components.length ? lei.components[lei.components.length - 1] : null;
    const slope = lastComp ? lastComp.slope : null;
    const rate = lastComp ? lastComp.rate : null;
    const items = [
      {
        k: "Российский LEI",
        v: lei.last ? fmt(lei.last.value, 2) : "—",
        s:
          (lei.change1m != null ? "1м " + (lei.change1m > 0 ? "+" : "") + fmt(lei.change1m, 2) + "%" : "1м —") +
          (lei.change6m != null ? " · 6м " + (lei.change6m > 0 ? "+" : "") + fmt(lei.change6m, 2) + "%" : ""),
        tone: lei.tone || "flat",
      },
      {
        k: "Ставка ЦБ",
        v: rate != null ? fmt(rate, 2) + "%" : "—",
        s: "вес 30% · рост = минус",
        tone: "flat",
      },
      {
        k: "Наклон КБД 10−2",
        v: slope != null ? fmt(slope, 2) + " п.п." : "—",
        s: slope != null && slope < 0 ? "инверсия" : "вес 20%",
        tone: slope != null && slope < 0 ? "alert" : "flat",
      },
      {
        k: "RGBI",
        v: lastComp && lastComp.rgbi != null ? fmt(lastComp.rgbi, 2) : "—",
        s: "вес 20%",
        tone: "flat",
      },
      {
        k: "IMOEX",
        v: lastComp && lastComp.imoex != null ? fmt(lastComp.imoex, 2) : "—",
        s: "вес 15%",
        tone: "flat",
      },
      {
        k: "USD/RUB",
        v: lastComp && lastComp.usdrub != null ? fmt(lastComp.usdrub, 2) : "—",
        s: "вес 15% · рост = минус",
        tone: "flat",
      },
    ];
    root.innerHTML = items
      .map(
        (it) =>
          `<div class="mr-kpi tone-${it.tone}"><span class="k">${it.k}</span><span class="v">${it.v}</span><span class="s">${it.s}</span></div>`
      )
      .join("");

    const warnEl = document.getElementById("mrWarn");
    if (warnEl) {
      warnEl.textContent = warning && warning.active ? warning.text : "";
      warnEl.classList.toggle("visible", !!(warning && warning.active));
    }
  }

  function renderComponentsTable(lei) {
    const body = document.getElementById("mrCompBody");
    if (!body) return;
    const last = lei.components && lei.components.length ? lei.components[lei.components.length - 1] : null;
    if (!last || !last.z) {
      body.innerHTML = "<tr><td colspan='4'>Недостаточно истории для LEI</td></tr>";
      return;
    }
    const rows = [
      ["Ставка ЦБ", WEIGHTS.rate, last.rate, last.z.rate],
      ["Наклон КБД 10−2", WEIGHTS.slope, last.slope, last.z.slope],
      ["RGBI", WEIGHTS.rgbi, last.rgbi, last.z.rgbi],
      ["IMOEX", WEIGHTS.imoex, last.imoex, last.z.imoex],
      ["USD/RUB", WEIGHTS.fx, last.usdrub, last.z.fx],
    ];
    body.innerHTML = rows
      .map((r) => {
        const contrib = r[1] * (r[3] || 0) * 10;
        return `<tr><td>${r[0]}</td><td>${(r[1] * 100).toFixed(0)}%</td><td>${fmt(r[2], 2)}</td><td>${contrib >= 0 ? "+" : ""}${fmt(contrib, 2)}</td></tr>`;
      })
      .join("");
  }

  function ensureCharts() {
    const LC = global.LightweightCharts;
    if (!LC) return null;
    if (MR.charts) return MR.charts;
    const leiEl = document.getElementById("mrLeiChart");
    const curveEl = document.getElementById("mrCurveChart");
    const rgbiEl = document.getElementById("mrRgbiChart");
    if (!leiEl || !curveEl || !rgbiEl) return null;
    const leiCh = LC.createChart(leiEl, chartBase(240));
    const curveCh = LC.createChart(curveEl, chartBase(240));
    const rgbiCh = LC.createChart(rgbiEl, chartBase(240));
    MR.charts = {
      lei: leiCh,
      curve: curveCh,
      rgbi: rgbiCh,
      leiSeries: leiCh.addLineSeries({ lineWidth: 2, color: leiColor("flat"), title: "LEI" }),
      curveSeries: curveCh.addLineSeries({ lineWidth: 2, color: themeColor("--blue", "#1D3E6E"), title: "КБД" }),
      rgbiSeries: rgbiCh.addLineSeries({ lineWidth: 2, color: themeColor("--warn", "#8A5A12"), title: "RGBI" }),
    };
    return MR.charts;
  }

  function renderCharts(lei, pack) {
    const charts = ensureCharts();
    if (!charts) return;
    const color = leiColor(lei.tone);
    charts.leiSeries.applyOptions({ color });
    charts.leiSeries.setData(lei.series || []);
    charts.lei.timeScale().fitContent();

    const latest = (pack.curve && pack.curve.latest) || [];
    const tenorTimes = {
      "1Y": "2020-01-01",
      "2Y": "2020-02-01",
      "5Y": "2020-05-01",
      "10Y": "2020-10-01",
      "15Y": "2021-03-01",
    };
    const timeToTenor = Object.fromEntries(Object.entries(tenorTimes).map(([k, v]) => [v, k]));
    try {
      charts.curve.applyOptions({
        timeScale: {
          borderColor: themeColor("--rule", "#B89856"),
          tickMarkFormatter: (time) => timeToTenor[typeof time === "string" ? time : ""] || "",
        },
        localization: {
          locale: "ru-RU",
          timeFormatter: (time) => timeToTenor[typeof time === "string" ? time : ""] || "",
        },
      });
    } catch (_) {}
    const curvePts = latest
      .filter((p) => p && num(p.ytm) != null)
      .map((p) => ({ time: tenorTimes[p.tenor] || String(p.tenor), value: Number(p.ytm) }));
    if (curvePts.length) {
      charts.curveSeries.setData(curvePts);
      charts.curve.timeScale().fitContent();
    } else {
      charts.curveSeries.setData(lineData((pack.curve && pack.curve.slope) || {}));
      charts.curve.timeScale().fitContent();
    }
    const legend = document.getElementById("mrCurveLegend");
    if (legend) {
      legend.textContent = latest.length
        ? latest.map((p) => `${p.tenor}: ${fmt(p.ytm, 2)}%`).join("   ·   ")
        : "КБД: нет точек";
    }

    charts.rgbiSeries.setData(lineData(pack.rgbi || {}));
    charts.rgbi.timeScale().fitContent();

    const leiMeta = document.getElementById("mrLeiMeta");
    if (leiMeta) {
      const label =
        lei.tone === "alert"
          ? "ярко-красный · падение ≥4% / 6м"
          : lei.tone === "up"
            ? "зелёный · ускорение"
            : lei.tone === "down"
              ? "красный · замедление"
              : "нейтрально";
      leiMeta.textContent = label;
    }
  }

  function lastMapValue(map) {
    const keys = Object.keys(map || {}).sort();
    if (!keys.length) return { date: null, value: null };
    const date = keys[keys.length - 1];
    return { date, value: num(map[date]) };
  }

  function murphyModeLabel() {
    try {
      const agent = global.RrgAgent;
      if (agent && agent.murphyMode === "long") return "Мёрфи · ДОЛГОСРОК (неделя)";
      if (agent && agent.murphyMode) return "Мёрфи · ТАКТИКА (день)";
    } catch (_) {}
    const sel = document.getElementById("murphyMode");
    if (sel && sel.value === "long") return "Мёрфи · ДОЛГОСРОК (неделя)";
    if (sel) return "Мёрфи · ТАКТИКА (день)";
    return "Мёрфи · режим —";
  }

  function renderDock(lei, warning) {
    const safeLei = lei || MR.lei || { series: [], last: null, tone: "flat" };
    const fab = document.getElementById("mrDockFab");
    const meta = document.getElementById("mrDockMeta");
    const stats = document.getElementById("mrDockStats");
    const warn = document.getElementById("mrDockWarn");
    if (fab) {
      fab.classList.toggle("alert", !!(warning && warning.active) || safeLei.tone === "alert");
      fab.textContent =
        "Макро-Радар · LEI " + (safeLei.last ? fmt(safeLei.last.value, 1) : "—");
    }
    if (meta) {
      const toneClass =
        safeLei.tone === "alert"
          ? "tone-alert"
          : safeLei.tone === "up"
            ? "tone-up"
            : safeLei.tone === "down"
              ? "tone-down"
              : "";
      meta.innerHTML =
        `<span class="${toneClass}">LEI ${safeLei.last ? fmt(safeLei.last.value, 2) : "—"}</span>` +
        (safeLei.change1m != null
          ? ` · 1м <span class="${toneClass}">${safeLei.change1m > 0 ? "+" : ""}${fmt(safeLei.change1m, 2)}%</span>`
          : "") +
        (safeLei.change6m != null
          ? ` · 6м ${safeLei.change6m > 0 ? "+" : ""}${fmt(safeLei.change6m, 2)}%`
          : "") +
        (safeLei.asOf ? ` · ${safeLei.asOf}` : "");
    }
    if (stats) {
      const pack = MR.data || pageData().macroRadar || {};
      const rate = lastMapValue(pack.keyRate || {});
      const slope = lastMapValue((pack.curve && pack.curve.slope) || {});
      const latest = (pack.curve && pack.curve.latest) || [];
      const y10 = latest.find((p) => p && p.tenor === "10Y");
      stats.innerHTML =
        `<div><span class="k">Ставка ЦБ</span><span class="v">${rate.value == null ? "—" : fmt(rate.value, 2) + "%"}${rate.date ? " · " + rate.date : ""}</span></div>` +
        `<div><span class="k">Спред КБД 10−2</span><span class="v">${slope.value == null ? "—" : fmt(slope.value, 2) + " п.п."}${slope.date ? " · " + slope.date : ""}</span></div>` +
        `<div><span class="k">КБД 10Y</span><span class="v">${y10 && y10.ytm != null ? fmt(y10.ytm, 2) + "%" : "—"}</span></div>` +
        `<div><span class="k">Режим</span><span class="v">${murphyModeLabel()}</span></div>`;
    }
    if (warn) {
      warn.textContent = warning && warning.active ? warning.text : "";
      warn.classList.toggle("visible", !!(warning && warning.active));
    }

    const spark = document.getElementById("mrDockSpark");
    const LC = global.LightweightCharts;
    if (!spark || !LC || !(safeLei.series && safeLei.series.length)) return;
    // Panel is display:none until open — wait for a real width before creating the chart.
    const width = Math.max(spark.clientWidth || 0, MR.dockOpen ? 280 : 0);
    if (width < 40) return;
    if (!MR.dockChart) {
      MR.dockChart = LC.createChart(spark, Object.assign(chartBase(110), { width, height: 110 }));
      MR.dockSeries = MR.dockChart.addLineSeries({ lineWidth: 2, color: leiColor(safeLei.tone) });
    } else {
      MR.dockSeries.applyOptions({ color: leiColor(safeLei.tone) });
      MR.dockChart.applyOptions({ width, height: 110 });
    }
    MR.dockSeries.setData(safeLei.series);
    MR.dockChart.timeScale().fitContent();
  }

  function setDockOpen(open) {
    MR.dockOpen = !!open;
    const panel = document.getElementById("mrDockPanel");
    if (panel) panel.classList.toggle("open", MR.dockOpen);
    if (!MR.dockOpen) return;
    const paint = () => {
      requestAnimationFrame(() => {
        renderDock(MR.lei, MR.warning);
        requestAnimationFrame(() => {
          const spark = document.getElementById("mrDockSpark");
          if (MR.dockChart && spark) {
            MR.dockChart.applyOptions({ width: Math.max(spark.clientWidth, 280), height: 110 });
            MR.dockChart.timeScale().fitContent();
          }
        });
      });
    };
    if (MR.lei) {
      paint();
      return;
    }
    renderAll({ refresh: false })
      .then(() => paint())
      .catch(() => paint());
  }

  function openMacroTab() {
    const btn = document.querySelector('button[data-tab="macro"]');
    if (btn) btn.click();
    setDockOpen(false);
  }

  function isLeiPaneOn() {
    return !!MR.leiPaneOn;
  }

  function setLeiButtons(on) {
    ["btnMacroLei", "btnLeiBasement"].forEach((id) => {
      const el = document.getElementById(id);
      if (el) el.classList.toggle("active", !!on);
    });
  }

  function resizeLeiPane(height) {
    const el = document.getElementById("leiChart");
    if (!MR.leiPaneChart || !el) return;
    const h = height || 152;
    try {
      MR.leiPaneChart.applyOptions({
        width: el.clientWidth,
        height: el.clientHeight || h,
      });
    } catch (_) {}
  }

  function activeTicker() {
    // Main dashboard uses lexical `let currentTicker`, not window.currentTicker.
    try {
      if (typeof currentTicker !== "undefined" && currentTicker) return String(currentTicker);
    } catch (_) {}
    return global.currentTicker || "";
  }

  function activeBars() {
    const ticker = activeTicker();
    try {
      if (typeof chartBars === "function" && ticker) {
        const cleaned = chartBars(ticker);
        if (cleaned && cleaned.length) return cleaned;
      }
    } catch (_) {}
    const candles = (pageData().candles || {}).bars || {};
    if (ticker && candles[ticker] && candles[ticker].length) return candles[ticker];
    // Fallback: first non-empty equity series in DATA.
    const tickers = (pageData().candles || {}).tickers || [];
    for (let i = 0; i < tickers.length; i += 1) {
      const rows = candles[tickers[i]];
      if (rows && rows.length) return rows;
    }
    return [];
  }

  function syncLeiPaneRange() {
    const price = global.priceChart;
    if (!price || !MR.leiPaneChart) return false;
    try {
      const ts = price.timeScale();
      const leiTs = MR.leiPaneChart.timeScale();
      const spacing = ts.options && ts.options().barSpacing;
      const rightOffset = ts.options && ts.options().rightOffset;
      const opts = {};
      if (spacing) opts.barSpacing = spacing;
      if (rightOffset != null) opts.rightOffset = rightOffset;
      if (Object.keys(opts).length) leiTs.applyOptions(opts);

      // Prefer logical range once series is aligned 1:1 with candle bars.
      const logical = ts.getVisibleLogicalRange();
      if (logical && logical.from != null && logical.to != null) {
        leiTs.setVisibleLogicalRange({ from: logical.from, to: logical.to });
        return true;
      }
      const range = ts.getVisibleRange();
      if (range) {
        leiTs.setVisibleRange(range);
        return true;
      }
    } catch (_) {}
    return false;
  }

  /** Align LEI points onto the active ticker candle times (forward-fill). */
  function leiSeriesForCandles(leiSeries) {
    const bars = activeBars();
    if (!bars.length || !leiSeries || !leiSeries.length) return [];
    const byTime = Object.create(null);
    leiSeries.forEach((p) => {
      byTime[p.time] = p.value;
    });
    // Seed forward-fill with last LEI at/before first candle.
    let last = null;
    const first = bars[0].time;
    for (let i = 0; i < leiSeries.length; i += 1) {
      if (leiSeries[i].time <= first) last = leiSeries[i].value;
      else break;
    }
    const out = [];
    bars.forEach((b) => {
      if (byTime[b.time] != null) last = byTime[b.time];
      if (last != null) out.push({ time: b.time, value: last });
    });
    return out;
  }

  function ensureLeiPaneChart() {
    const LC = global.LightweightCharts;
    const el = document.getElementById("leiChart");
    if (!LC || !el) return null;
    if (MR.leiPaneChart) return MR.leiPaneChart;
    const ch = LC.createChart(
      el,
      Object.assign(chartBase(152), {
        height: 152,
        timeScale: {
          borderColor: themeColor("--rule", "#B89856"),
          timeVisible: false,
          rightOffset: 6,
        },
      })
    );
    MR.leiPaneChart = ch;
    MR.leiPaneSeries = ch.addLineSeries({
      color: leiColor("flat"),
      lineWidth: 2,
      title: "LEI",
      priceFormat: { type: "price", precision: 2, minMove: 0.01 },
    });
    try {
      MR.leiBaseSeries = ch.addLineSeries({
        color: "rgba(92,79,56,0.35)",
        lineWidth: 1,
        lineStyle: 2,
        lastValueVisible: false,
        priceLineVisible: false,
        crosshairMarkerVisible: false,
        autoscaleInfoProvider: () => null,
      });
    } catch (_) {}
    try {
      ch.applyOptions({
        handleScale: {
          axisPressedMouseMove: { time: true, price: true },
          axisDoubleClickReset: true,
          mouseWheel: false,
          pinch: false,
        },
      });
    } catch (_) {}
    const price = global.priceChart;
    if (price && price.timeScale && !MR.leiRangeUnsub) {
      const onRange = () => {
        if (!MR.leiPaneOn) return;
        syncLeiPaneRange();
      };
      try {
        price.timeScale().subscribeVisibleLogicalRangeChange(onRange);
        MR.leiRangeUnsub = true;
      } catch (_) {}
      try {
        price.timeScale().subscribeVisibleTimeRangeChange(onRange);
      } catch (_) {}
    }
    // Join dashboard pane sync (same bar count after alignment → logical sync OK).
    try {
      if (typeof global.bindRangeSync === "function") global.bindRangeSync(ch);
      if (typeof global.bindCrosshairSync === "function") global.bindCrosshairSync(ch);
    } catch (_) {}
    return ch;
  }

  function fitLeiPaneScale(aligned) {
    if (!MR.leiPaneSeries || !aligned || !aligned.length) return;
    let lo = Infinity;
    let hi = -Infinity;
    aligned.forEach((p) => {
      const v = Number(p && p.value);
      if (!Number.isFinite(v)) return;
      if (v < lo) lo = v;
      if (v > hi) hi = v;
    });
    if (!Number.isFinite(lo) || !Number.isFinite(hi)) return;
    lo = Math.min(lo, 100);
    hi = Math.max(hi, 100);
    const pad = Math.max((hi - lo) * 0.14, 0.45);
    try {
      if (MR.leiPaneChart && MR.leiPaneChart.priceScale("right").options().autoScale === false) return;
    } catch (_) {}
    try {
      MR.leiPaneSeries.applyOptions({
        autoscaleInfoProvider: () => ({ priceRange: { minValue: lo - pad, maxValue: hi + pad } }),
      });
      if (MR.leiBaseSeries) MR.leiBaseSeries.applyOptions({ autoscaleInfoProvider: () => null });
      if (MR.leiPaneChart && MR.leiPaneChart.__futureSeries) {
        MR.leiPaneChart.__futureSeries.applyOptions({ autoscaleInfoProvider: () => null });
      }
      if (MR.leiPaneChart) {
        MR.leiPaneChart.priceScale("right").applyOptions({
          autoScale: true,
          scaleMargins: { top: 0.08, bottom: 0.08 },
        });
      }
    } catch (_) {}
  }

  function lockLeiPaneToPrice() {
    resizeLeiPane(152);
    syncLeiPaneRange();
    // showTicker focus() often runs after us — re-lock a few frames later.
    requestAnimationFrame(() => {
      syncLeiPaneRange();
      setTimeout(syncLeiPaneRange, 50);
      setTimeout(syncLeiPaneRange, 200);
    });
  }

  /**
   * Подвал LEI под свечами (как RSI/%R), не на ленте новостей #lower.
   */
  function syncCandleOverlay(enabled) {
    MR.leiPaneOn = !!enabled;
    setLeiButtons(MR.leiPaneOn);
    const box = document.getElementById("leiBox");
    const hint = document.getElementById("leiHint");
    if (!enabled) {
      if (box) box.style.display = "none";
      return;
    }
    const pack = MR.data || pageData().macroRadar || {};
    const lei = MR.lei || calculateRussianLEI(pack);
    if (!lei.series || !lei.series.length) {
      if (box) box.style.display = "block";
      if (hint) hint.textContent = "Недостаточно истории для LEI";
      return;
    }
    if (box) box.style.display = "block";
    ensureLeiPaneChart();
    if (!MR.leiPaneSeries) return;
    const aligned = leiSeriesForCandles(lei.series);
    if (!aligned.length) {
      if (hint) hint.textContent = "Нет пересечения дат LEI со свечами " + (activeTicker() || "—");
      return;
    }
    const color = leiColor(lei.tone);
    MR.leiPaneSeries.applyOptions({ color });
    MR.leiPaneSeries.setData(aligned);
    if (MR.leiBaseSeries) {
      MR.leiBaseSeries.setData(aligned.map((p) => ({ time: p.time, value: 100 })));
    }
    fitLeiPaneScale(aligned);
    MR._alignedLen = aligned.length;
    if (hint) {
      const toneLabel =
        lei.tone === "alert"
          ? "ярко-красный · риск ≥4%/6м"
          : lei.tone === "up"
            ? "зелёный · ускорение"
            : lei.tone === "down"
              ? "красный · замедление"
              : "нейтрально";
      const bars = activeBars();
      hint.textContent =
        "LEI " +
        (lei.last ? fmt(lei.last.value, 2) : "—") +
        (lei.change1m != null ? " · 1м " + (lei.change1m > 0 ? "+" : "") + fmt(lei.change1m, 2) + "%" : "") +
        " · " +
        toneLabel +
        (bars.length
          ? " · синхрон " + bars[0].time.slice(0, 7) + "…" + bars[bars.length - 1].time.slice(0, 7)
          : "");
    }
    lockLeiPaneToPrice();
    try {
      if (typeof global.refreshActiveBadges === "function") global.refreshActiveBadges();
      if (typeof global.refreshExplainVisibility === "function") global.refreshExplainVisibility();
    } catch (_) {}
  }

  function toggleLeiPane() {
    syncCandleOverlay(!MR.leiPaneOn);
  }

  async function renderAll(options) {
    const pack = await fetchMacroData(options || { refresh: false });
    const lei = calculateRussianLEI(pack);
    const warning = checkMacroWarning(lei, pack);
    renderKpis(lei, pack, warning);
    renderComponentsTable(lei);
    renderCharts(lei, pack);
    renderDock(lei, warning);
    const btn = document.getElementById("btnMacroLei");
    if (btn && btn.classList.contains("active")) syncCandleOverlay(true);
    MR.ready = true;
    return { pack, lei, warning };
  }

  function wireUi() {
    const fab = document.getElementById("mrDockFab");
    const closeBtn = document.getElementById("mrDockClose");
    const openTabBtn = document.getElementById("mrDockOpenTab");
    const leiBtn = document.getElementById("btnMacroLei");
    const leiBasement = document.getElementById("btnLeiBasement");
    if (fab) {
      fab.addEventListener("click", () => setDockOpen(!MR.dockOpen));
    }
    if (closeBtn) closeBtn.addEventListener("click", () => setDockOpen(false));
    if (openTabBtn) openTabBtn.addEventListener("click", openMacroTab);
    if (leiBtn) leiBtn.addEventListener("click", () => toggleLeiPane());
    if (leiBasement) leiBasement.addEventListener("click", () => toggleLeiPane());
    document.addEventListener("click", (event) => {
      const btn = event.target && event.target.closest && event.target.closest("button[data-tab]");
      if (!btn) return;
      if (btn.getAttribute("data-tab") === "macro") {
        requestAnimationFrame(() => {
          renderAll({ refresh: false }).then(() => {
            if (MR.charts) {
              Object.values(MR.charts).forEach((ch) => {
                if (ch && ch.applyOptions) {
                  try {
                    ch.applyOptions({ width: ch.chartElement ? undefined : undefined });
                  } catch (_) {}
                }
              });
              ["mrLeiChart", "mrCurveChart", "mrRgbiChart"].forEach((id) => {
                const el = document.getElementById(id);
                const key = id === "mrLeiChart" ? "lei" : id === "mrCurveChart" ? "curve" : "rgbi";
                if (el && MR.charts && MR.charts[key]) {
                  MR.charts[key].applyOptions({ width: el.clientWidth });
                }
              });
            }
          });
        });
      }
    });
    window.addEventListener("resize", () => {
      if (!MR.charts) return;
      ["mrLeiChart", "mrCurveChart", "mrRgbiChart"].forEach((id) => {
        const el = document.getElementById(id);
        const key = id === "mrLeiChart" ? "lei" : id === "mrCurveChart" ? "curve" : "rgbi";
        if (el && MR.charts[key]) MR.charts[key].applyOptions({ width: el.clientWidth });
      });
      if (MR.dockChart) {
        const spark = document.getElementById("mrDockSpark");
        if (spark) MR.dockChart.applyOptions({ width: spark.clientWidth });
      }
    });
  }

  function runTests() {
    const results = [];
    function check(name, cond, detail) {
      results.push({ name, ok: !!cond, detail: detail || "" });
      console.log(`[MacroRadar.test] ${cond ? "PASS" : "FAIL"} ${name}${detail ? " — " + detail : ""}`);
    }
    // Synthetic pack: falling rate, steep curve, rising markets → LEI should rise over time
    const dates = [];
    const start = Date.UTC(2024, 0, 2);
    for (let i = 0; i < 200; i += 1) {
      const d = new Date(start + i * 86400000);
      if (d.getUTCDay() === 0 || d.getUTCDay() === 6) continue;
      dates.push(d.toISOString().slice(0, 10));
    }
    const pack = {
      keyRate: {},
      curve: { slope: {}, latest: [], history: {} },
      rgbi: {},
      imoex: {},
      usdrub: {},
    };
    dates.forEach((d, i) => {
      pack.keyRate[d] = 16 - i * 0.02;
      pack.curve.slope[d] = -0.5 + i * 0.01;
      pack.rgbi[d] = 100 + i * 0.15;
      pack.imoex[d] = 2500 + i * 2;
      pack.usdrub[d] = 100 - i * 0.05;
    });
    const lei = calculateRussianLEI(pack);
    check("lei series length", lei.series.length > 50, String(lei.series.length));
    check("lei near 100 center", lei.last && lei.last.value > 50 && lei.last.value < 200, fmt(lei.last && lei.last.value, 2));
    check("improving macro → non-negative 1m", lei.change1m != null && lei.change1m > -1, fmt(lei.change1m, 3));

    // Alert path: force sharp 6m drop
    const crash = JSON.parse(JSON.stringify(pack));
    const lastN = dates.slice(-130);
    lastN.forEach((d, i) => {
      crash.keyRate[d] = 10 + i * 0.08;
      crash.curve.slope[d] = 1 - i * 0.02;
      crash.rgbi[d] = 140 - i * 0.4;
      crash.imoex[d] = 3200 - i * 8;
      crash.usdrub[d] = 80 + i * 0.25;
    });
    const leiBad = calculateRussianLEI(crash);
    check("stress tone down or alert", leiBad.tone === "down" || leiBad.tone === "alert", leiBad.tone);

    // Warning: 3 down months + RGBI down
    const warnPack = {
      keyRate: {},
      curve: { slope: {} },
      rgbi: {},
      imoex: {},
      usdrub: {},
    };
    const months = ["2025-01", "2025-02", "2025-03", "2025-04", "2025-05", "2025-06"];
    let day = 1;
    months.forEach((m, mi) => {
      for (let d = 1; d <= 20; d += 1) {
        const stamp = m + "-" + String(d).padStart(2, "0");
        warnPack.keyRate[stamp] = 12 + mi;
        warnPack.curve.slope[stamp] = 1 - mi * 0.3;
        warnPack.rgbi[stamp] = 130 - mi * 5 - d * 0.01;
        warnPack.imoex[stamp] = 3000 - mi * 40;
        warnPack.usdrub[stamp] = 90 + mi;
        day += 1;
      }
    });
    // pad history for z-scores
    for (let i = 0; i < 80; i += 1) {
      const stamp = "2024-10-" + String((i % 28) + 1).padStart(2, "0");
      if (warnPack.keyRate[stamp] != null) continue;
      warnPack.keyRate[stamp] = 10;
      warnPack.curve.slope[stamp] = 1.5;
      warnPack.rgbi[stamp] = 140;
      warnPack.imoex[stamp] = 3100;
      warnPack.usdrub[stamp] = 85;
    }
    const leiW = calculateRussianLEI(warnPack);
    const w = checkMacroWarning(leiW, warnPack);
    check("warning detects lei+rgbi drop", w.leiFalling && w.rgbiFalling, JSON.stringify(w));
    check("warning text set", !!(w.active && w.text.indexOf("ВНИМАНИЕ") === 0), w.text.slice(0, 40));

    const summary = {
      pass: results.filter((r) => r.ok).length,
      fail: results.filter((r) => !r.ok).length,
      total: results.length,
      results,
    };
    console.log("[MacroRadar.runTests]", summary);
    return summary;
  }

  async function init() {
    wireUi();
    try {
      await renderAll({ refresh: false });
    } catch (err) {
      console.error("[MacroRadar.init]", err);
    }
  }

  if (typeof document !== "undefined") {
    if (document.readyState === "loading") {
      document.addEventListener("DOMContentLoaded", () => {
        init();
      });
    } else {
      init();
    }
  }

  global.MacroRadar = {
    version: MR.version,
    fetchMacroData,
    calculateRussianLEI,
    checkMacroWarning,
    renderAll,
    openMacroTab,
    setDockOpen,
    syncCandleOverlay,
    toggleLeiPane,
    isLeiPaneOn,
    resizeLeiPane,
    getLeiPaneChart: () => MR.leiPaneChart,
    getLeiPaneSeries: () => MR.leiPaneSeries,
    runTests,
    getState: () => ({
      ready: MR.ready,
      data: MR.data,
      lei: MR.lei,
      warning: MR.warning,
      dockOpen: MR.dockOpen,
      leiPaneOn: MR.leiPaneOn,
    }),
  };
})(typeof window !== "undefined" ? window : globalThis);
