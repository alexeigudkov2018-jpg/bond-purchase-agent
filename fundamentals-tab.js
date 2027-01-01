/**
 * Вкладка 17 · Фундаментал — скоринг, пиры, профиль, DCF/DDM, отчёт.
 */
(function (global) {
  "use strict";

  const LS_PREFS = "fundCalcPrefs";

  let selectedTicker = "";
  let mounted = false;
  let activeSection = "A";

  function data() {
    return global.DATA || {};
  }
  function pack() {
    return data().fundamentals || {};
  }
  function items() {
    return pack().items || {};
  }
  function num(v) {
    const n = typeof v === "number" ? v : parseFloat(String(v == null ? "" : v).replace(",", "."));
    return Number.isFinite(n) ? n : null;
  }
  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, (ch) => ({
      "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
    }[ch]));
  }
  function fmt(v, d) {
    if (v == null || !Number.isFinite(v)) return "—";
    return Number(v).toFixed(d == null ? 1 : d).replace(".", ",");
  }
  function fmtPct(v) {
    if (v == null || !Number.isFinite(v)) return "—";
    return fmt(v, 1) + "%";
  }
  function lastClose(ticker) {
    const bars = (((data().candles || {}).bars) || {})[ticker] || [];
    if (!bars.length) return null;
    return num(bars[bars.length - 1].close);
  }
  function loadPrefs(ticker) {
    try {
      const all = JSON.parse(global.localStorage.getItem(LS_PREFS) || "{}");
      return all[ticker] || {};
    } catch (_e) {
      return {};
    }
  }
  function savePrefs(ticker, prefs) {
    try {
      const all = JSON.parse(global.localStorage.getItem(LS_PREFS) || "{}");
      all[ticker] = prefs;
      global.localStorage.setItem(LS_PREFS, JSON.stringify(all));
    } catch (_e) {
      /* ignore */
    }
  }

  function setSection(id) {
    activeSection = id;
    const root = document.getElementById("tab-fundamentals");
    if (!root) return;
    root.querySelectorAll(".fund-sections button").forEach((btn) => {
      btn.classList.toggle("active", btn.getAttribute("data-fund-sec") === id);
    });
    root.querySelectorAll(".fund-panel").forEach((panel) => {
      panel.classList.toggle("active", panel.getAttribute("data-fund-panel") === id);
    });
  }

  function selectTicker(ticker) {
    selectedTicker = String(ticker || "").toUpperCase();
    renderRanking();
    renderPeers();
    renderProfile();
    renderCalc();
    const label = document.getElementById("fundSelectedLabel");
    if (label) label.textContent = selectedTicker || "—";
  }

  function filteredRows() {
    const root = document.getElementById("tab-fundamentals");
    const sector = root && root.querySelector("#fundFilterSector") ? root.querySelector("#fundFilterSector").value : "";
    const tier = root && root.querySelector("#fundFilterTier") ? root.querySelector("#fundFilterTier").value : "";
    const minScore = num(root && root.querySelector("#fundFilterMin") ? root.querySelector("#fundFilterMin").value : "") || 0;
    const q = root && root.querySelector("#fundFilterSearch") ? root.querySelector("#fundFilterSearch").value.trim().toLowerCase() : "";
    const ranked = pack().ranked || Object.keys(items());
    const out = [];
    ranked.forEach((ticker) => {
      const row = items()[ticker];
      if (!row || row.total == null) return;
      if (sector && row.sector !== sector) return;
      if (tier && row.tier !== tier) return;
      if (row.total < minScore) return;
      if (q) {
        const hay = (ticker + " " + (row.name || "")).toLowerCase();
        if (!hay.includes(q)) return;
      }
      out.push(row);
    });
    return out;
  }

  function renderRanking() {
    const body = document.getElementById("fundRankBody");
    if (!body) return;
    const rows = filteredRows();
    body.innerHTML = rows
      .map((row) => {
        const t = row.ticker;
        const sel = t === selectedTicker ? " selected" : "";
        const b = row.blocks || {};
        return (
          "<tr data-ticker=\"" + esc(t) + "\"" + sel + ">" +
          "<td class=\"mono\">" + esc(t) + "</td>" +
          "<td>" + esc(row.name || "") + "</td>" +
          "<td>" + esc(row.sector_label || row.sector || "") + "</td>" +
          "<td class=\"num\">" + esc(row.tier || "—") + "</td>" +
          "<td class=\"num\">" + esc(fmt(row.total, 1)) + "</td>" +
          "<td><span class=\"grade-chip grade-" + esc(row.grade) + "\">" + esc(row.grade) + "</span></td>" +
          "<td class=\"num\">" + esc(fmt(b.quality)) + "</td>" +
          "<td class=\"num\">" + esc(fmt(b.debt)) + "</td>" +
          "<td class=\"num\">" + esc(fmt(b.value)) + "</td>" +
          "<td class=\"num\">" + esc(fmt(b.growth)) + "</td>" +
          "<td class=\"num\">" + esc(fmt(b.cash)) + "</td>" +
          "<td class=\"num\">" + esc(String(row.blocks_filled != null ? row.blocks_filled + "/5" : "—")) + "</td>" +
          "<td class=\"num\">" + esc(fmt(row.pe, 1)) + "</td>" +
          "<td class=\"num\">" + esc(fmt(row.ev_ebitda, 1)) + "</td>" +
          "</tr>"
        );
      })
      .join("");
  }

  function peerClass(metric, value, median, higherBetter) {
    if (value == null || median == null) return "";
    const better = higherBetter ? value > median : value < median;
    return better ? "peer-better" : "peer-worse";
  }

  function renderPeers() {
    const body = document.getElementById("fundPeerBody");
    const meta = document.getElementById("fundPeerMeta");
    if (!body) return;
    const row = items()[selectedTicker];
    if (!row) {
      body.innerHTML = "<tr><td colspan=\"11\">Выберите тикер в рейтинге (секция A).</td></tr>";
      if (meta) meta.textContent = "";
      return;
    }
    const sector = row.sector;
    const stats = (pack().sector_stats || {})[sector] || {};
    const peers = Object.values(items()).filter((r) => r.sector === sector && r.total != null);
    peers.sort((a, b) => (b.total || 0) - (a.total || 0));
    const ordered = peers.filter((r) => r.ticker !== selectedTicker);
    ordered.unshift(row);
    const cols = [
      ["pe", false],
      ["ev_ebitda", false],
      ["ps", false],
      ["pb", false],
      ["nd_ebitda", false],
      ["roe", true],
      ["fcf_yield", true],
      ["div_yield", true],
    ];
    if (meta) {
      meta.textContent = (row.sector_label || sector) + " · медианы сектора по доступным метрикам";
    }
    function cell(key, val, higherBetter) {
      const med = stats[key] && stats[key].median;
      const cls = peerClass(key, val, med, higherBetter);
      return "<td class=\"num " + cls + "\">" + esc(key === "div_yield" || key === "roe" || key === "fcf_yield" ? fmtPct(val) : fmt(val, 2)) + "</td>";
    }
  body.innerHTML = ordered
      .map((r) => {
        const pin = r.ticker === selectedTicker ? " ★" : "";
        return (
          "<tr data-ticker=\"" + esc(r.ticker) + "\">" +
          "<td class=\"mono\">" + esc(r.ticker) + pin + "</td>" +
          cols.map(([k, hb]) => cell(k, r[k], hb)).join("") +
          "<td class=\"num\">" + esc(fmt(r.total, 1)) + "</td>" +
          "<td><span class=\"grade-chip grade-" + esc(r.grade) + "\">" + esc(r.grade) + "</span></td>" +
          "</tr>"
        );
      })
      .join("") +
      "<tr class=\"fund-peer-median\"><td>медиана сектора</td>" +
      cols.map(([key]) => {
        const st = stats[key];
        return "<td class=\"num\">" + esc(st ? fmt(st.median, 2) : "—") + "</td>";
      }).join("") +
      "<td colspan=\"2\"></td></tr>";
  }

  function barChartSvg(series, key, label) {
    const dataPts = (series || []).filter((r) => r[key] != null);
    if (!dataPts.length) return "<p class=\"hint\">нет данных</p>";
    const vals = dataPts.map((r) => num(r[key]));
    const maxV = Math.max.apply(null, vals);
    const minV = Math.min(0, Math.min.apply(null, vals));
    const w = 280;
    const h = 100;
    const bars = dataPts
      .map((r, i) => {
        const v = num(r[key]);
        const bh = maxV > minV ? ((v - minV) / (maxV - minV)) * (h - 20) : 10;
        const x = 8 + i * ((w - 16) / dataPts.length);
        const bw = Math.max(6, (w - 16) / dataPts.length - 4);
        return (
          "<rect x=\"" + x + "\" y=\"" + (h - bh - 8) + "\" width=\"" + bw + "\" height=\"" + bh + "\" fill=\"var(--accent, #4a7)\" opacity=\"0.85\" />" +
          "<text x=\"" + (x + bw / 2) + "\" y=\"" + (h - 2) + "\" text-anchor=\"middle\" font-size=\"8\" fill=\"var(--text-muted, #888)\">" +
          esc(String(r.year || (r.period_end || "").slice(0, 4))) + "</text>"
        );
      })
      .join("");
    return "<svg viewBox=\"0 0 " + w + " " + h + "\" width=\"100%\" height=\"" + h + "\" role=\"img\" aria-label=\"" + esc(label) + "\">" + bars + "</svg>";
  }

  function buildVerdict(row) {
    if (!row) return "Нет данных.";
    const parts = [];
    if (row.ebitda_margin != null) {
      parts.push(
        row.ebitda_margin >= 20
          ? "EBITDA-маржа высокая — операционный рычаг силён."
          : "EBITDA-маржа умеренная — следить за себестоимостью."
      );
    }
    if (row.is_bank) {
      parts.push("Финансовый сектор: оценка долга через P/B и ROE, не ND/EBITDA.");
    } else if (row.nd_ebitda != null) {
      parts.push(
        row.nd_ebitda > 2.5
          ? "Долговая нагрузка заметная (ND/EBITDA > 2,5)."
          : "Долг относительно EBITDA под контролем."
      );
    }
    if (row.fcf_yield != null && row.fcf_yield > 6) parts.push("FCF Yield привлекательный относительно рынка РФ.");
    if (row.div_yield != null && row.div_yield > 8) parts.push("Дивидендная доходность высокая — проверить payout и политику.");
    if (row.ni_bn != null && row.ni_bn < 0) parts.push("Убыток LTM — осторожность с мультипликаторами P/E.");
    return parts.length ? parts.join(" ") : "Недостаточно метрик для развёрнутого вердикта.";
  }

  function renderProfile() {
    const host = document.getElementById("fundProfileHost");
    if (!host) return;
    const row = items()[selectedTicker];
    if (!row) {
      host.innerHTML = "<p class=\"hint\">Выберите эмитента в таблице рейтинга.</p>";
      return;
    }
    const hist = row.history_annual || [];
    host.innerHTML =
      "<div class=\"fund-profile-grid\">" +
      "<div class=\"fund-chart-card\"><h4>Выручка, млрд ₽</h4>" + barChartSvg(hist, "revenue_bn", "выручка") + "</div>" +
      "<div class=\"fund-chart-card\"><h4>EBITDA, млрд ₽</h4>" + barChartSvg(hist, "ebitda_bn", "ebitda") + "</div>" +
      "<div class=\"fund-chart-card\"><h4>Чистая прибыль, млрд ₽</h4>" + barChartSvg(hist, "net_income_bn", "чистая прибыль") + "</div>" +
      "<div class=\"fund-chart-card\"><h4>Чистый долг, млрд ₽</h4>" + barChartSvg(hist, "net_debt_bn", "долг") + "</div>" +
      "</div>" +
      "<p class=\"fund-verdict\"><strong>Авто-вердикт:</strong> " + esc(buildVerdict(row)) + "</p>" +
      "<details class=\"fund-method\"><summary>Как читать показатели на рынке РФ</summary>" +
      "<p class=\"hint\">P/E — цена к прибыли LTM; EV/EBITDA учитывает долг. ND/EBITDA &gt; 3 — стресс для небанков. FCF Yield — денежный поток к капитализации (оценка).</p></details>" +
      "<button type=\"button\" class=\"png-btn\" id=\"btnFundBuildReport\">⚙ Собрать отчёт</button>" +
      "<button type=\"button\" class=\"png-btn\" id=\"btnFundPptx\">⤓ PPTX</button>" +
      "<button type=\"button\" class=\"png-btn\" id=\"btnFundReportPng\">📷 PNG слайдов</button>";
    const btnR = document.getElementById("btnFundBuildReport");
    if (btnR) {
      btnR.onclick = () => {
        if (global.FundamentalsReport && global.FundamentalsReport.buildViewer) {
          global.FundamentalsReport.buildViewer(selectedTicker);
          setSection("E");
        }
      };
    }
    const btnP = document.getElementById("btnFundPptx");
    if (btnP) {
      btnP.onclick = () => {
        if (global.FundamentalsReport && global.FundamentalsReport.downloadPptx) {
          global.FundamentalsReport.downloadPptx(selectedTicker);
        }
      };
    }
    const btnN = document.getElementById("btnFundReportPng");
    if (btnN) {
      btnN.onclick = () => {
        if (global.FundamentalsReport && global.FundamentalsReport.downloadPngSlides) {
          global.FundamentalsReport.downloadPngSlides(selectedTicker);
        }
      };
    }
  }

  function runDcf(prefs, row, price) {
    const fcf = num(prefs.fcf_bn) != null ? num(prefs.fcf_bn) : num((row.dcf_inputs || {}).fcf_bn);
    const g1 = num(prefs.g1) != null ? num(prefs.g1) : 8;
    const gTerm = num(prefs.g_term) != null ? num(prefs.g_term) : 3;
    const ofz = num(prefs.ofz10) != null ? num(prefs.ofz10) : num((row.dcf_inputs || {}).ofz10_pct) || 17;
    const prem = num(prefs.risk_prem) != null ? num(prefs.risk_prem) : num((row.dcf_inputs || {}).risk_premium_pct) || 5.5;
    const wacc = ofz + prem;
    const netDebt = num(prefs.net_debt_bn) != null ? num(prefs.net_debt_bn) : num(row.net_debt_bn);
    const mcap = num(row.mcap_bn);
    const sharesBn = mcap && price && price > 0 ? (mcap * 1e9 / price) / 1e9 : null;
    if (fcf == null || fcf <= 0 || wacc <= gTerm) {
      return { fair: null, upside: null, tvShare: 0, explicit: 0, wacc, g1, gTerm };
    }
    let pv = 0;
    let cf = fcf;
    for (let y = 1; y <= 5; y++) {
      cf *= 1 + g1 / 100;
      pv += cf / Math.pow(1 + wacc / 100, y);
    }
    const tv = (cf * (1 + gTerm / 100)) / (wacc / 100 - gTerm / 100);
    const pvTv = tv / Math.pow(1 + wacc / 100, 5);
    const ev = pv + pvTv;
    const equity = netDebt != null ? ev - netDebt : ev;
    const fair = sharesBn && sharesBn > 0 ? (equity / sharesBn) : null;
    const upside = fair != null && price ? ((fair / price - 1) * 100) : null;
    return { fair, upside, tvShare: pvTv, explicit: pv, wacc, g1, gTerm, ev, equity };
  }

  function runDdm(prefs, row, price) {
    const divY = num(row.div_yield);
    const g = num(prefs.ddm_g) != null ? num(prefs.ddm_g) : 5;
    const req = num(prefs.ddm_req) != null ? num(prefs.ddm_req) : num(prefs.ofz10) + 4 || 21;
    if (!divY || divY <= 0 || req <= g) return { fair: null, note: "модель неприменима" };
    const d0 = price * (divY / 100);
    const fair = (d0 * (1 + g / 100)) / (req / 100 - g / 100);
    return { fair, d0, g, req };
  }

  function renderMatrix(result, price, host) {
    if (!host || !result || result.fair == null) {
      if (host) host.innerHTML = "";
      return;
    }
    const waccs = [];
    const gs = [];
    for (let i = -2; i <= 2; i++) waccs.push(result.wacc + i * 0.5);
    for (let j = -2; j <= 2; j++) gs.push(result.g1 + j * 1);
    let html = "<table class=\"fund-matrix\"><tbody>";
    gs.forEach((g) => {
      html += "<tr><td>g=" + fmt(g, 1) + "%</td>";
      waccs.forEach((w) => {
        const r = runDcf({ g1: g, g_term: result.gTerm, ofz10: w - 5.5, risk_prem: 5.5, fcf_bn: document.getElementById("fundFcf") && document.getElementById("fundFcf").value }, items()[selectedTicker], price);
        const fair = r.fair;
        let cls = "";
        if (fair != null && price) cls = fair >= price ? "above" : "below";
        html += "<td class=\"" + cls + "\">" + esc(fmt(fair, 0)) + "</td>";
      });
      html += "</tr>";
    });
    html += "</tbody></table>";
    host.innerHTML = html;
  }

  function renderCalc() {
    const host = document.getElementById("fundCalcHost");
    if (!host) return;
    const row = items()[selectedTicker];
    if (!row) {
      host.innerHTML = "<p class=\"hint\">Выберите тикер.</p>";
      return;
    }
    const price = lastClose(selectedTicker);
    const prefs = loadPrefs(selectedTicker);
    const dcf = runDcf(prefs, row, price);
    const ddm = runDdm(prefs, row, price);
    host.innerHTML =
      "<div class=\"fund-calc-grid\">" +
      "<div class=\"fund-calc-box\">" +
      "<h4>DCF</h4>" +
      "<label>FCF, млрд ₽ <input id=\"fundFcf\" type=\"number\" step=\"0.1\" value=\"" + esc(prefs.fcf_bn != null ? prefs.fcf_bn : (row.dcf_inputs || {}).fcf_bn) + "\" /></label>" +
      "<label>Рост 5 лет, % <input id=\"fundG1\" type=\"range\" min=\"-5\" max=\"25\" value=\"" + esc(num(prefs.g1) != null ? prefs.g1 : 8) + "\" /><span id=\"fundG1Lbl\"></span></label>" +
      "<label>Терминальный рост, % <input id=\"fundGTerm\" type=\"number\" step=\"0.1\" value=\"" + esc(num(prefs.g_term) != null ? prefs.g_term : 3) + "\" /></label>" +
      "<label>Премия к ОФЗ, п.п. <input id=\"fundPrem\" type=\"number\" step=\"0.1\" value=\"" + esc(num(prefs.risk_prem) != null ? prefs.risk_prem : 5.5) + "\" /></label>" +
      "<p class=\"hint\">WACC ≈ ОФЗ 10Y (" + esc(fmt((row.dcf_inputs || {}).ofz10_pct, 1)) + "%) + премия.</p>" +
      "<p><strong>Справедливая цена:</strong> <span class=\"mono\">" + esc(fmt(dcf.fair, 0)) + " ₽</span> · " +
      "потенциал <span class=\"mono\">" + esc(fmtPct(dcf.upside)) + "</span></p>" +
      "</div>" +
      "<div class=\"fund-calc-box\">" +
      "<h4>DDM (Гордон)</h4>" +
      "<label>Рост дивидендов, % <input id=\"fundDdmG\" type=\"number\" value=\"" + esc(num(prefs.ddm_g) != null ? prefs.ddm_g : 5) + "\" /></label>" +
      "<label>Треб. доходность, % <input id=\"fundDdmReq\" type=\"number\" value=\"" + esc(num(prefs.ddm_req) != null ? prefs.ddm_req : 21) + "\" /></label>" +
      "<p>" + (ddm.note ? esc(ddm.note) : "Справедливая цена: <span class=\"mono\">" + esc(fmt(ddm.fair, 0)) + " ₽</span>") + "</p>" +
      "</div>" +
      "</div>" +
      "<h4>Матрица чувствительности (WACC × g)</h4>" +
      "<div id=\"fundMatrix\"></div>";

    function persistAndRender() {
      const p = {
        fcf_bn: document.getElementById("fundFcf") && document.getElementById("fundFcf").value,
        g1: document.getElementById("fundG1") && document.getElementById("fundG1").value,
        g_term: document.getElementById("fundGTerm") && document.getElementById("fundGTerm").value,
        risk_prem: document.getElementById("fundPrem") && document.getElementById("fundPrem").value,
        ddm_g: document.getElementById("fundDdmG") && document.getElementById("fundDdmG").value,
        ddm_req: document.getElementById("fundDdmReq") && document.getElementById("fundDdmReq").value,
      };
      savePrefs(selectedTicker, p);
      renderCalc();
    }
    ["fundFcf", "fundG1", "fundGTerm", "fundPrem", "fundDdmG", "fundDdmReq"].forEach((id) => {
      const el = document.getElementById(id);
      if (el) el.addEventListener("change", persistAndRender);
      if (el && el.type === "range") el.addEventListener("input", () => {
        const lbl = document.getElementById("fundG1Lbl");
        if (lbl) lbl.textContent = el.value + "%";
      });
    });
    const g1lbl = document.getElementById("fundG1Lbl");
    if (g1lbl) g1lbl.textContent = (document.getElementById("fundG1") && document.getElementById("fundG1").value) + "%";
    renderMatrix(dcf, price, document.getElementById("fundMatrix"));
  }

  function wireEvents() {
    const root = document.getElementById("tab-fundamentals");
    if (!root || root.dataset.fundWired === "1") return;
    root.dataset.fundWired = "1";
    root.querySelectorAll(".fund-sections button").forEach((btn) => {
      btn.addEventListener("click", () => setSection(btn.getAttribute("data-fund-sec")));
    });
    ["fundFilterSector", "fundFilterTier", "fundFilterMin", "fundFilterSearch"].forEach((id) => {
      const el = document.getElementById(id);
      if (el) el.addEventListener("input", renderRanking);
      if (el && el.tagName === "SELECT") el.addEventListener("change", renderRanking);
    });
    root.addEventListener("click", (ev) => {
      const tr = ev.target.closest("tr[data-ticker]");
      if (!tr || !root.contains(tr)) return;
      selectTicker(tr.getAttribute("data-ticker"));
      if (ev.detail === 2 && typeof global.openCandlesTicker === "function") {
        global.openCandlesTicker(selectedTicker, "equities");
      }
    });
  }

  function ensureHost() {
    const tab = document.getElementById("tab-fundamentals");
    if (!tab || document.getElementById("fundamentalsHost")) return;
    const sectors = {};
    Object.values(items()).forEach((r) => {
      if (r.sector) sectors[r.sector] = r.sector_label || r.sector;
    });
    const sectorOpts = Object.keys(sectors)
      .sort()
      .map((code) => "<option value=\"" + esc(code) + "\">" + esc(sectors[code]) + "</option>")
      .join("");
    tab.querySelector(".board").innerHTML =
      "<div id=\"fundamentalsHost\" class=\"fund-wrap\">" +
      "<div class=\"fund-head\">" +
      "<div><h2>17. Фундаментал · <span id=\"fundSelectedLabel\">—</span></h2>" +
      "<p class=\"hint\">Скоринг LTM, пиры, DCF/DDM и отчёты. Не является индивидуальной инвестиционной рекомендацией (ИИР).</p></div>" +
      "<div class=\"fund-sections\">" +
      "<button type=\"button\" data-fund-sec=\"A\" class=\"active\">A · Рейтинг</button>" +
      "<button type=\"button\" data-fund-sec=\"B\">B · Пиры</button>" +
      "<button type=\"button\" data-fund-sec=\"C\">C · Профиль</button>" +
      "<button type=\"button\" data-fund-sec=\"D\">D · DCF/DDM</button>" +
      "<button type=\"button\" data-fund-sec=\"E\">E · Отчёт</button>" +
      "</div></div>" +
      "<details class=\"fund-method\"><summary>Методика скоринга (веса 25/20/25/15/15)</summary>" +
      "<p class=\"hint\">" + esc(pack().note || "") + "</p></details>" +
      "<section class=\"fund-panel active\" data-fund-panel=\"A\">" +
      "<div class=\"fund-filters\">" +
      "<select id=\"fundFilterSector\"><option value=\"\">Все сектора</option>" + sectorOpts + "</select>" +
      "<select id=\"fundFilterTier\"><option value=\"\">Все эшелоны</option><option value=\"1\">Эшелон 1</option><option value=\"2\">Эшелон 2</option></select>" +
      "<label>Мин. балл <input id=\"fundFilterMin\" type=\"number\" min=\"0\" max=\"100\" value=\"0\" /></label>" +
      "<input id=\"fundFilterSearch\" type=\"search\" placeholder=\"Тикер или название\" /></div>" +
      "<table class=\"fund-table\"><thead><tr>" +
      "<th>Тикер</th><th>Название</th><th>Сектор</th><th class=\"num\">Эш.</th><th class=\"num\">Балл</th><th>Грейд</th>" +
      "<th class=\"num\">Кач.</th><th class=\"num\">Долг</th><th class=\"num\">Оценка</th><th class=\"num\">Рост</th><th class=\"num\">Деньги</th>" +
      "<th class=\"num\">Полн.</th><th class=\"num\">P/E</th><th class=\"num\">EV/E</th></tr></thead><tbody id=\"fundRankBody\"></tbody></table>" +
      "</section>" +
      "<section class=\"fund-panel\" data-fund-panel=\"B\"><p id=\"fundPeerMeta\" class=\"hint\"></p>" +
      "<table class=\"fund-table\"><thead><tr><th>Тикер</th><th class=\"num\">P/E</th><th class=\"num\">EV/E</th><th class=\"num\">P/S</th><th class=\"num\">P/B</th>" +
      "<th class=\"num\">ND/E</th><th class=\"num\">ROE</th><th class=\"num\">FCF Y</th><th class=\"num\">Див</th><th class=\"num\">Балл</th><th>Грейд</th></tr></thead><tbody id=\"fundPeerBody\"></tbody></table></section>" +
      "<section class=\"fund-panel\" data-fund-panel=\"C\"><div id=\"fundProfileHost\"></div></section>" +
      "<section class=\"fund-panel\" data-fund-panel=\"D\"><div id=\"fundCalcHost\"></div></section>" +
      "<section class=\"fund-panel\" data-fund-panel=\"E\"><div id=\"fundReportHost\" class=\"fund-report-view\"></div>" +
      "<p class=\"fund-disclaimer\">Отчёт собирается из данных терминала. Не является индивидуальной инвестиционной рекомендацией (ИИР).</p></section>" +
      "</div>";
  }

  function mount() {
    ensureHost();
    wireEvents();
    if (!selectedTicker && (pack().ranked || [])[0]) selectTicker(pack().ranked[0]);
    else {
      renderRanking();
      renderPeers();
      renderProfile();
      renderCalc();
    }
    setSection(activeSection);
    mounted = true;
  }

  global.FundamentalsTab = { mount, selectTicker };
})(typeof window !== "undefined" ? window : globalThis);