/* СВЕТОФОР · сигналы (вкладка 12) */
(function (global) {
  "use strict";

  const SIGNAL_CONFIG = {
    mccGreenAbove: 50,
    mccRedBelow: -50,
    mccRiseDays: 3,
    hlGreenAbove: 70,
    hlRedBelow: 30,
    hlReversalMinDaysBelow30: 10,
    obvDivLookback: 60,
  };

  const LS_PREFS = "signalBoardPrefs.v1";

  function data() {
    return global.DATA || {};
  }

  function pack() {
    return data().breadthPack || {};
  }

  function packReady() {
    const p = pack();
    if (!p || typeof p !== "object") return false;
    if (p.ok) return true;
    const tickers = p.tickers && typeof p.tickers === "object" ? Object.keys(p.tickers) : [];
    return tickers.length > 0;
  }

  function $(id) {
    return document.getElementById(id);
  }

  function readPrefs() {
    try {
      return JSON.parse(localStorage.getItem(LS_PREFS) || "{}") || {};
    } catch (e) {
      return {};
    }
  }

  function writePrefs(p) {
    try {
      localStorage.setItem(LS_PREFS, JSON.stringify(p));
    } catch (e) {}
  }

  function lastN(arr, n) {
    return (arr || []).slice(-n);
  }

  function rising(series, n) {
    const tail = lastN(series, n + 1).filter((x) => x != null);
    if (tail.length < n + 1) return false;
    for (let i = 1; i < tail.length; i++) if (tail[i] <= tail[i - 1]) return false;
    return true;
  }

  function falling(series, n) {
    const tail = lastN(series, n + 1).filter((x) => x != null);
    if (tail.length < n + 1) return false;
    for (let i = 1; i < tail.length; i++) if (tail[i] >= tail[i - 1]) return false;
    return true;
  }

  function lamp(v) {
    if (v === "green") return "🟢";
    if (v === "red") return "🔴";
    return "🟡";
  }

  function mccStatus(hist) {
    const osc = hist.map((r) => r.osc);
    const last = osc[osc.length - 1];
    if (last == null) return { lamp: "yellow", label: "—", detail: "нет McClellan" };
    if (last > SIGNAL_CONFIG.mccGreenAbove || (last > 0 && rising(osc, SIGNAL_CONFIG.mccRiseDays))) {
      return { lamp: "green", label: String(last.toFixed(1)), detail: "> +50 или >0 и растёт 3 дня" };
    }
    if (last < SIGNAL_CONFIG.mccRedBelow || (last < 0 && falling(osc, SIGNAL_CONFIG.mccRiseDays))) {
      return { lamp: "red", label: String(last.toFixed(1)), detail: "< −50 или <0 и падает 3 дня" };
    }
    return { lamp: "yellow", label: String(last.toFixed(1)), detail: "боковик / смена знака" };
  }

  function summStatus(hist) {
    const s = hist.map((r) => r.summ);
    const last = s[s.length - 1];
    if (last == null) return { lamp: "yellow", label: "—", detail: "" };
    if (last > 0 && rising(s, 2)) return { lamp: "green", label: String(last.toFixed(0)), detail: ">0 и растёт" };
    if (last < 0 && falling(s, 2)) return { lamp: "red", label: String(last.toFixed(0)), detail: "<0 и падает" };
    return { lamp: "yellow", label: String(last.toFixed(0)), detail: "боковик / смена" };
  }

  function hlStatus(hist, shortWin) {
    const vals = hist.map((r) => r.hlSma10 != null ? r.hlSma10 : r.hl);
    const last = vals[vals.length - 1];
    if (last == null) return { lamp: "yellow", label: "—", extra: shortWin ? " (укороч. окно)" : "" };
    let extra = shortWin ? " · укороченное окно" : "";
    const below30 = lastN(vals, SIGNAL_CONFIG.hlReversalMinDaysBelow30).filter((v) => v != null && v < 30);
    if (below30.length >= SIGNAL_CONFIG.hlReversalMinDaysBelow30 && vals.length >= 2) {
      const prev = vals[vals.length - 2];
      if (prev != null && prev < 30 && last > prev) extra += " ⭐ возможный разворот";
    }
    if (last > SIGNAL_CONFIG.hlGreenAbove) return { lamp: "green", label: last.toFixed(1), detail: "> 70" + extra };
    if (last < SIGNAL_CONFIG.hlRedBelow) return { lamp: "red", label: last.toFixed(1), detail: "< 30" + extra };
    return { lamp: "yellow", label: last.toFixed(1), detail: "30–70" + extra };
  }

  function reuseBriefSensor(key) {
    const brief = data().sentimentBrief || {};
    const blocks = brief.blocks || brief.sensors || [];
    const hit = Array.isArray(blocks) ? blocks.find((b) => (b.id || b.key || "").toLowerCase() === key) : null;
    if (hit && hit.lamp) return { lamp: hit.lamp === "green" ? "green" : hit.lamp === "red" ? "red" : "yellow", label: hit.value || "—", detail: hit.note || "" };
    if (key === "bpi" && data().bullishPercent) {
      const b = data().bullishPercent;
      const v = b.last_bpi != null ? b.last_bpi : b.bpi;
      return { lamp: v != null && v >= 50 ? "green" : v != null && v < 45 ? "red" : "yellow", label: v != null ? String(v.toFixed(1)) : "—", detail: "BPI" };
    }
    if (key === "ad" && pack().adPack) {
      const n = pack().adPack.last_net;
      return { lamp: n > 0 ? "green" : n < 0 ? "red" : "yellow", label: n != null ? String(n) : "—", detail: "A/D день" };
    }
    if (key === "rvi" && data().sentimentRvi && data().sentimentRvi.history) {
      const h = data().sentimentRvi.history;
      const v = h[h.length - 1] && h[h.length - 1].rvi;
      return { lamp: v > 35 ? "red" : v < 22 ? "green" : "yellow", label: v != null ? v.toFixed(2) : "—", detail: "RVI" };
    }
    return { lamp: "yellow", label: "—", detail: "" };
  }

  function rowSummary(tkRow) {
    const trend = tkRow.obvTrend;
    const bearDiv = tkRow.obvDivBear;
    if (trend === "up" && !bearDiv) return "green";
    if (trend === "down" || bearDiv) return "red";
    return "yellow";
  }

  function atrRisk(tkRow) {
    const v = tkRow.atrPct;
    const p20 = tkRow.atrPctP20;
    const p80 = tkRow.atrPctP80;
    if (v == null) return { lamp: "yellow", text: "—" };
    if (p80 != null && v >= p80) return { lamp: "red", text: v.toFixed(2) + "% · высокий" };
    if (p20 != null && v <= p20) return { lamp: "green", text: v.toFixed(2) + "% · низкий" };
    return { lamp: "yellow", text: v.toFixed(2) + "%" };
  }

  function renderMarketRow() {
    const mcc = mccStatus(pack().mcclellan || []);
    const summ = summStatus(pack().mcclellan || []);
    const hl = hlStatus(pack().highLow || [], !!pack().highLowShortWindow);
    const bpi = reuseBriefSensor("bpi");
    const ad = reuseBriefSensor("ad");
    const rvi = reuseBriefSensor("rvi");
    const cells = [
      ["McClellan Osc", mcc],
      ["Summation", summ],
      ["High-Low", hl],
      ["BPI", bpi],
      ["A/D", ad],
      ["RVI", rvi],
    ];
    return (
      '<div class="sb-market">' +
      cells
        .map(
          ([name, st]) =>
            '<span class="sb-lamp" title="' +
            (st.detail || "") +
            '"><span class="sb-emoji">' +
            lamp(st.lamp) +
            '</span><span class="sb-name">' +
            name +
            '</span><span class="sb-num">' +
            st.label +
            "</span></span>"
        )
        .join("") +
      "</div>"
    );
  }

  function tickerRows(prefs) {
    const tickers = pack().tickers || {};
    const cats = (global.candleData && global.candleData.groups) || (data().candles && data().candles.groups) || {};
    let list = Object.keys(tickers);
    if (prefs.cat && cats[prefs.cat]) {
      const set = new Set(cats[prefs.cat].tickers || []);
      list = list.filter((t) => set.has(t));
    }
    if (prefs.sort === "ticker") list.sort();
    else if (prefs.sort === "atr") {
      list.sort((a, b) => (tickers[b].atrPct || 0) - (tickers[a].atrPct || 0));
    } else {
      list.sort((a, b) => {
        const ga = rowSummary(tickers[a]) === "green" ? 1 : 0;
        const gb = rowSummary(tickers[b]) === "green" ? 1 : 0;
        return gb - ga;
      });
    }
    return list.map((tk) => {
      const r = tickers[tk];
      const atr = atrRisk(r);
      const obvT = r.obvTrend === "up" ? "🟢 рост OBV" : r.obvTrend === "down" ? "🔴 падение OBV" : "🟡";
      const div = r.obvDivBear ? "🔴 медвежья" : r.obvDivBull ? "🟢 бычья" : "—";
      const sum = rowSummary(r);
      return (
        '<tr data-sb-ticker="' +
        tk +
        '" class="sb-row"><td>' +
        tk +
        '</td><td title="OBV vs SMA20">' +
        obvT +
        '</td><td title="60 баров">' +
        div +
        '</td><td title="перцентили истории ATR%">' +
        lamp(atr.lamp) +
        " " +
        atr.text +
        '</td><td class="sb-sum">' +
        lamp(sum) +
        "</td></tr>"
      );
    });
  }

  function ensureControlsWired() {
    const host = $("signalBoard");
    if (!host || host.dataset.sbWired === "1") return;
    host.dataset.sbWired = "1";
    host.addEventListener("change", (ev) => {
      const t = ev.target;
      if (!t || (t.id !== "sbSort" && t.id !== "sbCat")) return;
      const prefs = readPrefs();
      if (t.id === "sbSort") prefs.sort = t.value;
      if (t.id === "sbCat") prefs.cat = t.value;
      writePrefs(prefs);
      render();
    });
  }

  function render() {
    const host = $("signalBoard");
    if (!host) return;
    ensureControlsWired();
    if (!packReady()) {
      host.innerHTML = '<p class="hint">СВЕТОФОР: нет breadthPack — пересоберите дашборд.</p>';
      return;
    }
    const prefs = readPrefs();
    const catOpts = Object.keys((data().candles && data().candles.groups) || {}).map(
      (k) => '<option value="' + k + '"' + (prefs.cat === k ? " selected" : "") + ">" + k + "</option>"
    );
    host.innerHTML =
      '<div class="sb-head"><h3>СВЕТОФОР · сигналы</h3>' +
      '<button type="button" class="png-btn" data-png="signalBoard" data-png-name="signal-board">📷 PNG</button></div>' +
      renderMarketRow() +
      '<div class="sb-controls">' +
      '<label>Сортировка <select id="sbSort"><option value="green">по зелёным</option><option value="ticker">по тикеру</option><option value="atr">по ATR%</option></select></label>' +
      '<label>Категория <select id="sbCat"><option value="">все</option>' +
      catOpts +
      "</select></div>" +
      '<table class="sb-table"><thead><tr><th>Тикер</th><th>OBV-тренд</th><th>OBV-див.</th><th>ATR-риск</th><th>СВОД</th></tr></thead><tbody>' +
      tickerRows(prefs).join("") +
      "</tbody></table>" +
      '<p class="hint sb-legend">СВОД 🟢: OBV-тренд вверх и нет медвежьей дивергенции; 🔴: тренд вниз или медвежья дивергенция. Не является индивидуальной инвестиционной рекомендацией (ИИР).</p>';
    const sortEl = $("sbSort");
    const catEl = $("sbCat");
    if (sortEl) sortEl.value = prefs.sort || "green";
    if (catEl) catEl.value = prefs.cat || "";
    host.querySelectorAll(".sb-row").forEach((tr) => {
      tr.addEventListener("click", () => {
        const tk = tr.getAttribute("data-sb-ticker");
        if (tk && typeof global.showTicker === "function") {
          const btn = document.querySelector('button[data-tab="candles"]');
          if (btn) btn.click();
          global.showTicker(tk);
        }
      });
    });
  }

  function mountBreadthCharts(host) {
    if (!host || !global.LightweightCharts || !packReady()) return;
    const mcc = pack().mcclellan || [];
    if (!mcc.length) return;
    if (host.querySelector(".sb-breadth-charts")) return;
    const wrap = document.createElement("div");
    wrap.className = "sb-breadth-charts";
    wrap.innerHTML =
      '<h4 class="sh-subpane-h">McClellan Oscillator</h4><div class="sb-mcc-osc chart-pane" style="height:120px"></div>' +
      '<h4 class="sh-subpane-h">McClellan Summation · High-Low Index</h4><div class="sb-mcc-summ chart-pane" style="height:120px"></div>';
    host.appendChild(wrap);
    const oscEl = wrap.querySelector(".sb-mcc-osc");
    const summEl = wrap.querySelector(".sb-mcc-summ");
    if (!oscEl || !summEl) return;
    const ch1 = LightweightCharts.createChart(oscEl, { height: 120, layout: { attributionLogo: false } });
    const osc = ch1.addHistogramSeries({
      priceFormat: { type: "price", precision: 2 },
      lastValueVisible: false,
      priceLineVisible: false,
    });
    osc.setData(mcc.filter((r) => r.osc != null).map((r) => ({ time: r.date, value: r.osc, color: r.osc >= 0 ? "#1B6B3A" : "#A62626" })));
    const hl = pack().highLow || [];
    const ch2 = LightweightCharts.createChart(summEl, { height: 120, layout: { attributionLogo: false } });
    const s1 = ch2.addLineSeries({
      color: "#1D3E6E",
      lineWidth: 2,
      lastValueVisible: false,
      priceLineVisible: false,
    });
    s1.setData(mcc.filter((r) => r.summ != null).map((r) => ({ time: r.date, value: r.summ })));
    const s2 = ch2.addLineSeries({
      color: "#8A5A12",
      lineWidth: 1,
      lastValueVisible: false,
      priceLineVisible: false,
    });
    s2.setData(hl.filter((r) => r.hlSma10 != null).map((r) => ({ time: r.date, value: r.hlSma10 })));
  }

  global.SignalBoard = { render, mountBreadthCharts, SIGNAL_CONFIG };
})(typeof window !== "undefined" ? window : globalThis);