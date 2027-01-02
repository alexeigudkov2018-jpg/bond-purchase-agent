/**
 * Вкладка 17 · Фундаментал — скоринг, пиры, профиль, DCF/DDM, отчёт.
 */
(function (global) {
  "use strict";

  const LS_PREFS = "fundCalcPrefs";

  let selectedTicker = "";
  let mounted = false;
  let activeSection = "A";
  /** top15 | gradeC | gradeD | all */
  let rankMode = "top15";
  let rankPage = 0;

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
  function fmtPctSigned(v, d) {
    if (v == null || !Number.isFinite(v)) return "—";
    const dec = d == null ? 1 : d;
    const s = v > 0 ? "+" : "";
    return s + Number(v).toFixed(dec).replace(".", ",") + "%";
  }
  function fmtFcfBn(v) {
    const n = num(v);
    if (n == null) return "";
    return n.toFixed(2);
  }
  function fcfDefaultValue(prefs, row) {
    if (prefs.fcf_bn != null && prefs.fcf_bn !== "") return fmtFcfBn(prefs.fcf_bn);
    return fmtFcfBn((row.dcf_inputs || {}).fcf_bn);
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
    const panel = root.querySelector('.fund-panel[data-fund-panel="' + id + '"]');
    if (panel) {
      panel.scrollIntoView({ behavior: "smooth", block: "start" });
    }
  }

  function selectTicker(ticker) {
    selectedTicker = String(ticker || "").toUpperCase();
    renderRanking();
    renderPeers();
    renderProfile();
    renderCalc();
    updateCompanySticky();
    const label = document.getElementById("fundSelectedLabel");
    if (label) label.textContent = selectedTicker || "—";
  }

  function sortedByScore(rows) {
    return rows.slice().sort((a, b) => (b.total || 0) - (a.total || 0));
  }

  function rankingRowsForView() {
    let rows = filteredRows();
    if (rankMode === "top15") {
      let leaders = sortedByScore(
        rows.filter((r) => (r.grade === "A" || r.grade === "B") && (r.blocks_filled || 0) >= 4)
      );
      if (leaders.length < 8) {
        leaders = sortedByScore(rows.filter((r) => r.grade === "A" || r.grade === "B"));
      }
      return leaders.slice(0, 15);
    }
    if (rankMode === "gradeC") return sortedByScore(rows.filter((r) => r.grade === "C"));
    if (rankMode === "gradeD") return sortedByScore(rows.filter((r) => r.grade === "D"));
    const per = 20;
    const sorted = sortedByScore(rows);
    return sorted.slice(rankPage * per, rankPage * per + per);
  }

  function rankingTotalPages() {
    if (rankMode !== "all") return 1;
    const per = 20;
    return Math.max(1, Math.ceil(filteredRows().length / per));
  }

  function companyStickyText(row) {
    if (!row) return "Компания не выбрана";
    const px = lastClose(row.ticker);
    return (
      (row.name || row.ticker) +
      " (" +
      row.ticker +
      ") · Котировка: " +
      (px != null ? fmt(px, 0) + " ₽" : "—") +
      " · Балл " +
      fmt(row.total, 1) +
      " (" +
      (row.grade || "—") +
      ")"
    );
  }

  function updateCompanySticky() {
    const row = items()[selectedTicker];
    const txt = companyStickyText(row);
    ["fundStickyC", "fundStickyD", "fundStickyE"].forEach((id) => {
      const el = document.getElementById(id);
      if (el) {
        el.textContent = txt;
        el.hidden = !row;
      }
    });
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

  function renderRankModeButtons() {
    const host = document.getElementById("fundRankModes");
    if (!host) return;
    host.querySelectorAll("button[data-fund-rank]").forEach((btn) => {
      btn.classList.toggle("active", btn.getAttribute("data-fund-rank") === rankMode);
    });
    const pager = document.getElementById("fundRankPager");
    if (pager) {
      const pages = rankingTotalPages();
      pager.hidden = rankMode !== "all";
      if (!pager.hidden) {
        pager.querySelector(".fund-rank-page-lbl").textContent = "Стр. " + (rankPage + 1) + " / " + pages;
        const prev = pager.querySelector("[data-fund-page=prev]");
        const next = pager.querySelector("[data-fund-page=next]");
        if (prev) prev.disabled = rankPage <= 0;
        if (next) next.disabled = rankPage >= pages - 1;
      }
    }
    const meta = document.getElementById("fundRankMeta");
    if (meta) {
      const rows = rankingRowsForView();
      const labels = {
        top15: "Топ-15 лидеров A/B",
        gradeC: "Грейд C",
        gradeD: "Грейд D",
        all: "Все компании",
      };
      meta.textContent = (labels[rankMode] || "") + " · показано " + rows.length;
    }
  }

  function renderRanking() {
    const body = document.getElementById("fundRankBody");
    if (!body) return;
    const rows = rankingRowsForView();
    renderRankModeButtons();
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
          "<td class=\"num\"><button type=\"button\" class=\"fund-candles-link\" data-ticker=\"" + esc(t) + "\" title=\"Свечи\">📈</button></td>" +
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
      renderTechMini(selectedTicker, row) +
      "<p class=\"fund-verdict\"><strong>Авто-вердикт:</strong> " + esc(buildVerdict(row)) + "</p>" +
      "<details class=\"fund-method\"><summary>Как читать показатели на рынке РФ</summary>" +
      "<p class=\"hint\">P/E — цена к прибыли LTM; EV/EBITDA учитывает долг. ND/EBITDA &gt; 3 — стресс для небанков. FCF Yield — денежный поток к капитализации (оценка).</p></details>" +
      "<button type=\"button\" class=\"png-btn\" id=\"btnFundBuildReport\">⚙ Собрать отчёт</button>" +
      "<button type=\"button\" class=\"png-btn\" id=\"btnFundPptx\">⤓ PPTX</button>" +
      "<button type=\"button\" class=\"png-btn\" id=\"btnFundPdf\">⤓ PDF</button>" +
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
    const btnPdf = document.getElementById("btnFundPdf");
    if (btnPdf) {
      btnPdf.onclick = () => {
        if (global.FundamentalsReport && global.FundamentalsReport.downloadPdf) {
          global.FundamentalsReport.downloadPdf(selectedTicker);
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

  function techApi() {
    return global.FundamentalsTech || {};
  }

  function runDcf(prefs, row, price) {
    if (techApi().runDcf) return techApi().runDcf(row, prefs, price);
    return { fair: null, upside: null };
  }

  function runDdm(prefs, row, price) {
    if (techApi().runDdm) return techApi().runDdm(prefs, row, price);
    return { fair: null, note: "нет модуля" };
  }

  function renderTechMini(ticker, row) {
  const T = techApi();
    if (!T.techBundle) return "";
    const tech = T.techBundle(ticker, row);
    return (
      "<div class=\"fund-tech-mini\">" +
      "<h4>Техника и сектор</h4>" +
      (tech.chartMini || tech.chartSvg || "") +
      "<div class=\"fund-tech-grid\">" +
      "<span>BPI сектора</span><span class=\"mono\">" + esc(fmtPct(tech.bpi)) + "</span>" +
      "<span>SMA200</span><span class=\"mono\">" + esc(fmtPct(tech.dist200)) + "</span>" +
      "<span>Мёрфи S/M/L</span><span class=\"mono\">" + esc(tech.murphySmf || tech.murphy) + "</span>" +
      "<span>SCTR</span><span class=\"mono\">" + esc(fmt(tech.sctr, 0)) + "</span>" +
      "<span>Kennedy</span><span class=\"mono\">" + esc(tech.kennedy) + "</span>" +
      "<span>RRG</span><span class=\"mono\">" + esc(String(tech.rrg)) + "</span>" +
      "<span>Светофор</span><span class=\"mono\">" + esc(tech.lamp) + " " + esc(tech.lampDetail || "") + "</span>" +
      "</div></div>"
    );
  }

  function renderMatrix(result, price, host, prefs, row) {
    if (!host || !result || result.fair == null || !price) {
      if (host) host.innerHTML = "<p class=\"hint\">Матрица появится после расчёта DCF.</p>";
      return;
    }
    const waccs = [];
    const gs = [];
    for (let i = -2; i <= 2; i++) waccs.push(result.wacc + i * 0.5);
    for (let j = -2; j <= 2; j++) gs.push(result.g1 + j * 1);
    const fcfVal = document.getElementById("fundFcf") ? document.getElementById("fundFcf").value : prefs.fcf_bn;
    const ncol = waccs.length + 1;
    let html =
      "<div class=\"fund-matrix-shell\">" +
      "<p class=\"fund-matrix-col-axis\">Ставка дисконтирования WACC (%) →</p>" +
      "<div class=\"fund-matrix-layout\">" +
      "<p class=\"fund-matrix-row-axis\">Темп роста FCF (g) ↓</p>" +
      "<table class=\"fund-matrix\"><thead><tr><th class=\"fund-matrix-corner\"></th>";
    waccs.forEach((w) => {
      const base = Math.abs(w - result.wacc) < 0.01;
      html += "<th class=\"" + (base ? "base-axis" : "") + "\">" + esc(fmt(w, 1)) + "</th>";
    });
    html += "</tr></thead><tbody>";
    gs.forEach((g) => {
      const growBase = Math.abs(g - result.g1) < 0.01;
      html += "<tr><th class=\"" + (growBase ? "base-axis" : "") + "\">" + esc(fmt(g, 1)) + "</th>";
      waccs.forEach((w) => {
        const r = runDcf(
          {
            g1: g,
            g_term: result.gTerm,
            ofz10: w - (num(prefs.risk_prem) || 5.5),
            risk_prem: num(prefs.risk_prem) || 5.5,
            fcf_bn: fcfVal,
            net_debt_bn: prefs.net_debt_bn,
          },
          row,
          price
        );
        const fair = r.fair;
        let cls = "flat";
        let upside = null;
        if (fair != null && price) {
          upside = ((fair / price - 1) * 100);
          cls = fair > price ? "above" : fair < price ? "below" : "flat";
        }
        const isBase = growBase && Math.abs(w - result.wacc) < 0.01;
        const tip = upside != null ? fmtPctSigned(upside) + " к котировке " + fmt(price, 0) + " ₽" : "";
        html +=
          "<td class=\"" +
          cls +
          (isBase ? " base-cell" : "") +
          "\"" +
          (tip ? " title=\"" + esc(tip) + "\"" : "") +
          ">" +
          "<span class=\"fund-matrix-price\">" +
          esc(fmt(fair, 0)) +
          "</span>" +
          (upside != null ? "<span class=\"fund-matrix-pct\">" + esc(fmtPctSigned(upside, 0)) + "</span>" : "") +
          "</td>";
      });
      html += "</tr>";
    });
    html +=
      "</tbody></table></div></div>" +
      "<p class=\"fund-matrix-legend\">В центре в рамке — ваш базовый сценарий. Влево-вниз — ставка ниже и рост выше (цена выше); вправо-вверх — ставка выше и рост ниже (цена ниже).</p>";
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
    const price = (techApi().lastClose || lastClose)(selectedTicker);
    const prefs = loadPrefs(selectedTicker);
    const dcf = runDcf(prefs, row, price);
    const ddm = runDdm(prefs, row, price);
    host.innerHTML =
      "<div class=\"fund-calc-grid\">" +
      "<div class=\"fund-calc-box\">" +
      "<h4>DCF</h4>" +
      "<label>FCF, млрд ₽ <input id=\"fundFcf\" type=\"number\" step=\"0.01\" value=\"" + esc(fcfDefaultValue(prefs, row)) + "\" /></label>" +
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
      (dcf.sanity != null && dcf.sanity > 0.05
        ? "<p class=\"hint\">Сверка кап.: расхождение mcap vs price×shares " + esc(fmtPct(dcf.sanity * 100)) + "</p>"
        : "") +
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
    renderMatrix(dcf, price, document.getElementById("fundMatrix"), prefs, row);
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
      if (el) el.addEventListener("input", () => {
        rankPage = 0;
        renderRanking();
      });
      if (el && el.tagName === "SELECT") el.addEventListener("change", () => {
        rankPage = 0;
        renderRanking();
      });
    });
    const rankModes = document.getElementById("fundRankModes");
    if (rankModes) {
      rankModes.addEventListener("click", (ev) => {
        const btn = ev.target.closest("button[data-fund-rank]");
        if (!btn || !root.contains(btn)) return;
        rankMode = btn.getAttribute("data-fund-rank") || "top15";
        rankPage = 0;
        renderRanking();
      });
    }
    const pager = document.getElementById("fundRankPager");
    if (pager) {
      pager.addEventListener("click", (ev) => {
        const btn = ev.target.closest("[data-fund-page]");
        if (!btn) return;
        const dir = btn.getAttribute("data-fund-page");
        const pages = rankingTotalPages();
        if (dir === "prev") rankPage = Math.max(0, rankPage - 1);
        if (dir === "next") rankPage = Math.min(pages - 1, rankPage + 1);
        renderRanking();
      });
    }
    root.addEventListener("click", (ev) => {
      const candleBtn = ev.target.closest(".fund-candles-link");
      if (candleBtn && root.contains(candleBtn)) {
        ev.preventDefault();
        ev.stopPropagation();
        const tk = candleBtn.getAttribute("data-ticker");
        if (tk && typeof global.openCandlesTicker === "function") {
          global.openCandlesTicker(tk, "equities");
        }
        return;
      }
      const tr = ev.target.closest("#fundRankBody tr[data-ticker]");
      if (!tr || !root.contains(tr)) return;
      ev.preventDefault();
      selectTicker(tr.getAttribute("data-ticker"));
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
      "<div class=\"fund-panels-stack\">" +
      "<section class=\"fund-panel active\" data-fund-panel=\"A\">" +
      "<h3 class=\"fund-panel-title\">A · Рейтинг</h3>" +
      "<div class=\"fund-filters\">" +
      "<select id=\"fundFilterSector\"><option value=\"\">Все сектора</option>" + sectorOpts + "</select>" +
      "<select id=\"fundFilterTier\"><option value=\"\">Все эшелоны</option><option value=\"1\">Эшелон 1</option><option value=\"2\">Эшелон 2</option></select>" +
      "<label>Мин. балл <input id=\"fundFilterMin\" type=\"number\" min=\"0\" max=\"100\" value=\"0\" /></label>" +
      "<input id=\"fundFilterSearch\" type=\"search\" placeholder=\"Тикер или название\" /></div>" +
      "<div class=\"fund-rank-modes\" id=\"fundRankModes\" role=\"group\" aria-label=\"Группа рейтинга\">" +
      "<button type=\"button\" data-fund-rank=\"top15\" class=\"active\">🏆 Топ-15 лидеров (A / B)</button>" +
      "<button type=\"button\" data-fund-rank=\"gradeC\">⚖ Середняки (грейд C)</button>" +
      "<button type=\"button\" data-fund-rank=\"gradeD\">⚠ Слабые / недооценённые (грейд D)</button>" +
      "<button type=\"button\" data-fund-rank=\"all\">📋 Все компании (по 20)</button></div>" +
      "<p class=\"hint fund-rank-meta\" id=\"fundRankMeta\"></p>" +
      "<div class=\"fund-rank-table-wrap\"><table class=\"fund-table fund-table-compact\"><thead><tr>" +
      "<th>Тикер</th><th>Название</th><th>Сектор</th><th class=\"num\">Эш.</th><th class=\"num\">Балл</th><th>Грейд</th>" +
      "<th class=\"num\">Кач.</th><th class=\"num\">Долг</th><th class=\"num\">Оценка</th><th class=\"num\">Рост</th><th class=\"num\">Деньги</th>" +
      "<th class=\"num\">Полн.</th><th class=\"num\">P/E</th><th class=\"num\">EV/E</th><th></th></tr></thead><tbody id=\"fundRankBody\"></tbody></table></div>" +
      "<div class=\"fund-rank-pager\" id=\"fundRankPager\" hidden>" +
      "<button type=\"button\" data-fund-page=\"prev\">←</button>" +
      "<span class=\"fund-rank-page-lbl\">Стр. 1</span>" +
      "<button type=\"button\" data-fund-page=\"next\">→</button></div>" +
      "</section>" +
      "<section class=\"fund-panel\" data-fund-panel=\"B\"><h3 class=\"fund-panel-title\">B · Пиры</h3><p id=\"fundPeerMeta\" class=\"hint\"></p>" +
      "<table class=\"fund-table\"><thead><tr><th>Тикер</th><th class=\"num\">P/E</th><th class=\"num\">EV/E</th><th class=\"num\">P/S</th><th class=\"num\">P/B</th>" +
      "<th class=\"num\">ND/E</th><th class=\"num\">ROE</th><th class=\"num\">FCF Y</th><th class=\"num\">Див</th><th class=\"num\">Балл</th><th>Грейд</th></tr></thead><tbody id=\"fundPeerBody\"></tbody></table></section>" +
      "<section class=\"fund-panel\" data-fund-panel=\"C\"><h3 class=\"fund-panel-title\">C · Профиль</h3>" +
      "<div class=\"fund-company-sticky\" id=\"fundStickyC\" hidden></div><div id=\"fundProfileHost\"></div></section>" +
      "<section class=\"fund-panel\" data-fund-panel=\"D\"><h3 class=\"fund-panel-title\">D · DCF/DDM</h3>" +
      "<div class=\"fund-company-sticky\" id=\"fundStickyD\" hidden></div><div id=\"fundCalcHost\"></div></section>" +
      "<section class=\"fund-panel\" data-fund-panel=\"E\"><h3 class=\"fund-panel-title\">E · Отчёт</h3>" +
      "<div class=\"fund-company-sticky\" id=\"fundStickyE\" hidden></div><div id=\"fundReportHost\" class=\"fund-report-view\"></div>" +
      "<p class=\"fund-disclaimer\">Отчёт собирается из данных терминала. Не является индивидуальной инвестиционной рекомендацией (ИИР).</p></section>" +
      "</div></div>";
  }

  function mount() {
    ensureHost();
    wireEvents();
    if (!selectedTicker) {
      const pick = rankingRowsForView()[0] || items()[(pack().ranked || [])[0]];
      if (pick) selectTicker(pick.ticker || pick);
    } else {
      renderRanking();
      renderPeers();
      renderProfile();
      renderCalc();
      updateCompanySticky();
    }
    setSection(activeSection);
    mounted = true;
  }

  global.FundamentalsTab = { mount, selectTicker };
})(typeof window !== "undefined" ? window : globalThis);