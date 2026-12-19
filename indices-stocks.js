/* Вкладка 12 — Индексы и акции + галерея 1/2 эшелон + P/S под ROC */
(function () {
  "use strict";

  var LOOKBACK = 520; // ~2г на карточке; лупа (SvgLupa) зумит/панорамирует
  var SMA_FAST = 50;
  var SMA_SLOW = 200;
  var ROC_LEN = 37;
  var PS_ALIAS = { FIVE: "X5", X5: "FIVE", SURG: "SNGS", SNGS: "SURG" };

  function escapeHtml(s) {
    return String(s == null ? "" : s)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function fmtNum(v, digits) {
    if (v == null || Number.isNaN(Number(v))) return "—";
    return Number(v).toFixed(digits == null ? 2 : digits);
  }

  function vsClass(label) {
    if (!label) return "";
    if (String(label).indexOf("над") >= 0) return "above";
    if (String(label).indexOf("под") >= 0) return "below";
    return "";
  }

  function pageData() {
    return (
      (typeof DATA !== "undefined" && DATA) ||
      (typeof window !== "undefined" && window.DATA) ||
      null
    );
  }

  function renderGuide(obj) {
    if (!obj || (!obj.look && !obj.bias && !obj.avoid)) return "";
    return (
      '<div class="is-guide">' +
      '<div class="is-guide-row"><span class="is-guide-k">Что смотреть</span><span>' +
      escapeHtml(obj.look || "—") +
      "</span></div>" +
      '<div class="is-guide-row is-guide-bias"><span class="is-guide-k">Куда смотреть</span><span>' +
      escapeHtml(obj.bias || "—") +
      "</span></div>" +
      '<div class="is-guide-row is-guide-avoid"><span class="is-guide-k">Чего не делать</span><span>' +
      escapeHtml(obj.avoid || "—") +
      "</span></div>" +
      "</div>"
    );
  }

  function cardStatsLine(c) {
    if (!c || c.error) return "";
    const vs = c.vs_ma200 || "—";
    const dist = c.dist_sma200 != null ? "Dist " + fmtNum(c.dist_sma200) + "%" : "Dist —";
    const roc =
      c.roc37 != null
        ? "ROC " + fmtNum(c.roc37) + "%"
        : c.roc != null
          ? "ROC " + fmtNum(c.roc) + "%"
          : "ROC —";
    return (
      '<p class="is-card-stats">' +
      escapeHtml(vs) +
      " · " +
      escapeHtml(dist) +
      " · " +
      escapeHtml(roc) +
      "</p>"
    );
  }

  function renderSnapshot(rows) {
    const body = (rows || [])
      .map(function (r) {
        const cls = vsClass(r.vs_ma200);
        return (
          "<tr>" +
          "<td>" +
          escapeHtml(r.id) +
          "</td>" +
          '<td class="num">' +
          fmtNum(r.last) +
          "</td>" +
          '<td class="num">' +
          fmtNum(r.ma200) +
          "</td>" +
          '<td class="num">' +
          fmtNum(r.dist_sma200) +
          "%</td>" +
          '<td class="num">' +
          fmtNum(r.roc37) +
          "%</td>" +
          '<td class="num">' +
          (r.ps != null ? fmtNum(r.ps, 3) : "—") +
          "</td>" +
          '<td class="' +
          cls +
          '">' +
          escapeHtml(r.vs_ma200 || "—") +
          "</td>" +
          "<td>" +
          escapeHtml(r.verdict || "—") +
          "</td>" +
          "</tr>"
        );
      })
      .join("");
    return (
      '<div class="is-snapshot-wrap"><table class="is-snapshot">' +
      "<thead><tr><th>Тикер</th><th>Last</th><th>MA200</th><th>Dist%</th><th>ROC37%</th><th>P/S</th><th>vs MA200</th><th>Вывод</th></tr></thead>" +
      "<tbody>" +
      body +
      "</tbody></table></div>"
    );
  }

  function renderGrid(cards) {
    return (
      '<div class="is-grid">' +
      (cards || [])
        .map(function (c) {
          if (c.error) {
            return (
              '<article class="is-card"><h4>' +
              escapeHtml(c.id) +
              '</h4><p class="hint">' +
              escapeHtml(c.error) +
              "</p></article>"
            );
          }
          return (
            '<article class="is-card" data-id="' +
            escapeHtml(c.id) +
            '">' +
            "<h4>" +
            escapeHtml(c.title || c.id) +
            "</h4>" +
            '<div class="is-card-host">' +
            (c.svg || "") +
            "</div>" +
            cardStatsLine(c) +
            "</article>"
          );
        })
        .join("") +
      "</div>"
    );
  }

  function optionsFromUniverse(universe, selected) {
    return (universe || [])
      .map(function (u) {
        const id = u.id || u;
        return (
          '<option value="' +
          escapeHtml(id) +
          '"' +
          (id === selected ? " selected" : "") +
          ">" +
          escapeHtml(id) +
          "</option>"
        );
      })
      .join("");
  }

  function closesFromHistory(ticker) {
    const data = pageData() || {};
    const candles = data.candles || {};
    const histMap =
      (candles.history && typeof candles.history === "object" && !Array.isArray(candles.history)
        ? candles.history
        : null) ||
      (data.history && typeof data.history === "object" && !Array.isArray(data.history)
        ? data.history
        : null) ||
      {};
    const barsMap = (candles.bars && typeof candles.bars === "object" ? candles.bars : null) ||
      (data.bars && typeof data.bars === "object" ? data.bars : null) ||
      {};
    const aliases = [ticker];
    if (PS_ALIAS[ticker]) aliases.push(PS_ALIAS[ticker]);
    let rows = null;
    for (let a = 0; a < aliases.length; a++) {
      const key = aliases[a];
      if (histMap[key] && histMap[key].length) {
        rows = histMap[key];
        break;
      }
      if (barsMap[key] && barsMap[key].length) {
        rows = barsMap[key];
        break;
      }
    }
    if (!rows || !rows.length) return null;
    const dates = [];
    const close = [];
    for (let i = 0; i < rows.length; i++) {
      const row = rows[i];
      const d = String(row.time || row.date || "").slice(0, 10);
      const c = Number(row.close);
      if (!d || !Number.isFinite(c) || c <= 0) continue;
      dates.push(d);
      close.push(c);
    }
    // Au/Ag may have <200 bars; still show MA50+ROC, MA200 fills when enough history.
    if (dates.length < SMA_FAST + ROC_LEN + 5) return null;
    return { dates: dates, close: close };
  }

  function smaArr(vals, window) {
    const out = new Array(vals.length).fill(null);
    const buf = [];
    for (let i = 0; i < vals.length; i++) {
      const v = vals[i];
      if (v == null) {
        buf.length = 0;
        continue;
      }
      buf.push(v);
      if (buf.length > window) buf.shift();
      if (buf.length === window) {
        let s = 0;
        for (let j = 0; j < buf.length; j++) s += buf[j];
        out[i] = s / window;
      }
    }
    return out;
  }

  function rocArr(vals, length) {
    const out = new Array(vals.length).fill(null);
    for (let i = 0; i < vals.length; i++) {
      const j = i - length;
      if (vals[i] == null || j < 0 || vals[j] == null || vals[j] === 0) continue;
      out[i] = (vals[i] / vals[j] - 1) * 100;
    }
    return out;
  }

  function lastValid(seq) {
    for (let i = seq.length - 1; i >= 0; i--) {
      if (seq[i] != null) return seq[i];
    }
    return null;
  }

  function xMap(i, n, x0, x1) {
    if (n <= 1) return (x0 + x1) / 2;
    return x0 + ((x1 - x0) * i) / (n - 1);
  }

  function yMap(v, vmin, vmax, y0, y1) {
    if (vmax <= vmin) return (y0 + y1) / 2;
    return y1 - ((v - vmin) / (vmax - vmin)) * (y1 - y0);
  }

  function poly(parts, values, color, width, n, x0, x1, vmin, vmax, yTop, yBot) {
    let pts = [];
    function flush() {
      if (!pts.length) return;
      parts.push(
        '<polyline points="' +
          pts.join(" ") +
          '" fill="none" stroke="' +
          color +
          '" stroke-width="' +
          width +
          '" stroke-linejoin="round"/>'
      );
      pts = [];
    }
    for (let i = 0; i < values.length; i++) {
      const v = values[i];
      if (v == null) {
        flush();
        continue;
      }
      pts.push(xMap(i, n, x0, x1).toFixed(1) + "," + yMap(v, vmin, vmax, yTop, yBot).toFixed(1));
    }
    flush();
  }

  function renderClientCard(ticker, title, scale) {
    const src = closesFromHistory(ticker);
    if (!src) {
      return (
        '<article class="is-card is-gallery-card"><h4>' +
        escapeHtml(ticker) +
        '</h4><p class="hint">Мало истории для SMA200</p></article>'
      );
    }
    let dates = src.dates;
    let close = src.close;
    const ma50All = smaArr(close, SMA_FAST);
    const ma200All = smaArr(close, SMA_SLOW);
    const rocAll = rocArr(close, ROC_LEN);
    if (dates.length > LOOKBACK) {
      const cut = dates.length - LOOKBACK;
      dates = dates.slice(cut);
      close = close.slice(cut);
      var ma50 = ma50All.slice(cut);
      var ma200 = ma200All.slice(cut);
      var roc37 = rocAll.slice(cut);
    } else {
      ma50 = ma50All;
      ma200 = ma200All;
      roc37 = rocAll;
    }
    const lastC = lastValid(close);
    const lastMa200 = lastValid(ma200);
    const lastRoc = lastValid(roc37);
    const above = lastC != null && lastMa200 != null && lastC >= lastMa200;
    const psLast = scale && scale.ps != null ? Number(scale.ps) : null;
    const psFloor = scale && scale.floor != null ? Number(scale.floor) : null;
    let psVals = null;
    if (psLast != null && lastC) {
      const k = psLast / lastC;
      psVals = close.map(function (v) {
        return v == null ? null : v * k;
      });
    }
    const hasPs = !!(psVals && psVals.some(function (v) {
      return v != null;
    }));

    const width = 560;
    const height = hasPs ? 340 : 280;
    const marginL = 42;
    const marginR = 48;
    const marginT = 34;
    const marginB = 22;
    const x0 = marginL;
    const x1 = width - marginR;
    const n = dates.length;
    const usable = height - marginT - marginB;
    let top0, top1, roc0, roc1, ps0, ps1;
    if (hasPs) {
      top0 = marginT;
      top1 = marginT + usable * 0.46;
      roc0 = top1 + 16;
      roc1 = roc0 + usable * 0.22;
      ps0 = roc1 + 16;
      ps1 = height - marginB;
    } else {
      top0 = marginT;
      top1 = marginT + usable * 0.62 - 6;
      roc0 = top1 + 18;
      roc1 = height - marginB;
    }

    const parts = [
      '<svg viewBox="0 0 ' +
        width +
        " " +
        height +
        '" width="100%" height="' +
        height +
        '" class="is-card-svg" role="img" aria-label="' +
        escapeHtml(title) +
        '">',
      '<rect width="' + width + '" height="' + height + '" fill="#f7f5ef"/>',
      '<text x="' + marginL + '" y="14" class="is-card-title">' + escapeHtml(ticker) + "</text>",
      '<text x="' +
        (width - marginR) +
        '" y="14" text-anchor="end" class="is-card-meta">last ' +
        fmtNum(lastC) +
        "</text>",
      '<text x="' + marginL + '" y="28" class="is-card-sub">' + escapeHtml(title) + "</text>",
    ];

    function panel(yTop, yBot, lines, opts) {
      opts = opts || {};
      const vals = [];
      lines.forEach(function (ln) {
        ln.values.forEach(function (v) {
          if (v != null) vals.push(v);
        });
      });
      if (opts.zero) vals.push(0);
      if (opts.hline != null) vals.push(opts.hline);
      if (!vals.length) return;
      let vmin = Math.min.apply(null, vals);
      let vmax = Math.max.apply(null, vals);
      const span = vmax - vmin || Math.abs(vmax) * 0.05 || 1;
      vmin -= span * 0.08;
      vmax += span * 0.08;
      parts.push(
        '<rect x="' +
          x0 +
          '" y="' +
          yTop +
          '" width="' +
          (x1 - x0) +
          '" height="' +
          (yBot - yTop) +
          '" fill="none" stroke="#cfc8b8"/>'
      );
      if (opts.zero) {
        const zy = yMap(0, vmin, vmax, yTop, yBot);
        parts.push(
          '<line x1="' +
            x0 +
            '" y1="' +
            zy.toFixed(1) +
            '" x2="' +
            x1 +
            '" y2="' +
            zy.toFixed(1) +
            '" stroke="#e91e63" stroke-width="1" stroke-dasharray="3 2"/>'
        );
      }
      if (opts.hline != null) {
        const hy = yMap(opts.hline, vmin, vmax, yTop, yBot);
        parts.push(
          '<line x1="' +
            x0 +
            '" y1="' +
            hy.toFixed(1) +
            '" x2="' +
            x1 +
            '" y2="' +
            hy.toFixed(1) +
            '" stroke="#1C1915" stroke-width="1.1" stroke-dasharray="4 3"/>'
        );
        parts.push(
          '<text x="' +
            (x0 + 3) +
            '" y="' +
            (hy - 3).toFixed(1) +
            '" class="is-card-sub">пол ' +
            fmtNum(opts.hline, 3) +
            "</text>"
        );
      }
      lines.forEach(function (ln) {
        poly(parts, ln.values, ln.color, ln.width || 1.3, n, x0, x1, vmin, vmax, yTop, yBot);
      });
      if (opts.markLast && lastC != null && n) {
        const xx = xMap(n - 1, n, x0, x1);
        const yy = yMap(lastC, vmin, vmax, yTop, yBot);
        parts.push(
          '<circle cx="' +
            xx.toFixed(1) +
            '" cy="' +
            yy.toFixed(1) +
            '" r="5" fill="none" stroke="' +
            (above ? "#2e7d32" : "#c62828") +
            '" stroke-width="1.6"/>'
        );
      }
    }

    panel(
      top0,
      top1,
      [
        { values: close, color: "#111", width: 1.5 },
        { values: ma50, color: "#ec407a", width: 1.2 },
        { values: ma200, color: "#6a1b9a", width: 1.4 },
      ],
      { markLast: true }
    );
    parts.push(
      '<text x="' +
        marginL +
        '" y="' +
        (roc0 - 4) +
        '" class="is-card-sub">ROC(' +
        ROC_LEN +
        ") · last " +
        fmtNum(lastRoc) +
        "%</text>"
    );
    panel(roc0, roc1, [{ values: roc37, color: "#111", width: 1.2 }], { zero: true });
    if (hasPs) {
      parts.push(
        '<text x="' +
          marginL +
          '" y="' +
          (ps0 - 4) +
          '" class="is-card-sub">P/S · last ' +
          fmtNum(psLast, 3) +
          (psFloor != null ? " · пол " + fmtNum(psFloor, 3) : "") +
          "</text>"
      );
      panel(ps0, ps1, [{ values: psVals, color: "#1565c0", width: 1.3 }], {
        hline: psFloor,
      });
    }
    parts.push(
      '<text x="' +
        x1 +
        '" y="' +
        (top0 + 10) +
        '" text-anchor="end" class="is-status" fill="' +
        (above ? "#2e7d32" : "#c62828") +
        '">' +
        (above ? "над MA200" : "под MA200") +
        "</text>"
    );
    parts.push("</svg>");

    const look =
      ticker +
      ": " +
      (above ? "над MA200" : "под MA200") +
      ", ROC " +
      fmtNum(lastRoc) +
      "%" +
      (hasPs ? ", P/S " + fmtNum(psLast, 3) : "");
    return (
      '<article class="is-card is-gallery-card" data-id="' +
      escapeHtml(ticker) +
      '">' +
      "<h4>" +
      escapeHtml(title) +
      "</h4>" +
      '<div class="is-card-host">' +
      parts.join("") +
      "</div>" +
      '<p class="is-gallery-note">' +
      escapeHtml(look) +
      "</p>" +
      "</article>"
    );
  }

  function resolveScale(gallery, ticker) {
    const scaleMap = (gallery && gallery.ps_scale) || {};
    return scaleMap[ticker] || scaleMap[PS_ALIAS[ticker]] || null;
  }

  function renderGallery(data, tierId) {
    const gallery = data.gallery || {};
    const tier = gallery[tierId] || gallery.tier1 || {};
    const tickers = tier.tickers || [];
    const titles = gallery.titles || {};
    const cards = tickers
      .map(function (t) {
        return renderClientCard(t, titles[t] || t, resolveScale(gallery, t));
      })
      .join("");
    return (
      '<div class="is-gallery-meta">' +
      escapeHtml(tier.label || tierId) +
      " · " +
      tickers.length +
      " шт. · " +
      escapeHtml(tier.hint || "") +
      "</div>" +
      '<div class="is-grid is-gallery-grid">' +
      cards +
      "</div>"
    );
  }

  function rebuildCompareAndFocus(data) {
    const focusSel = document.getElementById("isFocusSel");
    const aSel = document.getElementById("isCompareA");
    const bSel = document.getElementById("isCompareB");
    if (!focusSel || !aSel || !bSel) return;
    const focusId = focusSel.value;
    const a = aSel.value;
    const b = bSel.value;
    const focusHost = document.getElementById("isFocusHost");
    const compareBox = document.getElementById("isCompareBox");
    const focus = data.focus || {};
    const grid = data.grid || [];
    if (focusHost) {
      const byId = data.focus_by_id || {};
      const picked = byId[focusId] || (focus.id === focusId ? focus : null);
      if (picked && picked.svg) {
        focusHost.innerHTML = picked.svg + cardStatsLine(picked);
      } else {
        const card = grid.find(function (c) {
          return c.id === focusId;
        });
        if (card && card.svg) {
          focusHost.innerHTML = card.svg + cardStatsLine(card);
        } else {
          focusHost.innerHTML = '<p class="hint">Нет SVG для ' + escapeHtml(focusId) + "</p>";
        }
      }
    }
    if (compareBox) {
      const ca = grid.find(function (c) {
        return c.id === a;
      });
      const cb = grid.find(function (c) {
        return c.id === b;
      });
      let verdict = data.compare && data.compare.verdict ? data.compare.verdict : "";
      if (ca && cb && ca.dist_sma200 != null && cb.dist_sma200 != null) {
        const da = Number(ca.dist_sma200);
        const db = Number(cb.dist_sma200);
        if (da > db + 1) {
          verdict =
            ca.id +
            " сильнее относительно MA200, чем " +
            cb.id +
            " (" +
            fmtNum(da) +
            "% vs " +
            fmtNum(db) +
            "%). Смотреть " +
            ca.id +
            ".";
        } else if (db > da + 1) {
          verdict =
            cb.id +
            " сильнее относительно MA200, чем " +
            ca.id +
            " (" +
            fmtNum(db) +
            "% vs " +
            fmtNum(da) +
            "%). Смотреть " +
            cb.id +
            ".";
        } else {
          verdict = ca.id + " и " + cb.id + " близки по Dist SMA200 — явного лидера силы нет.";
        }
      }
      compareBox.innerHTML =
        "<strong>Сравнение " +
        escapeHtml(a) +
        " vs " +
        escapeHtml(b) +
        ":</strong> " +
        escapeHtml(verdict) +
        "<br/>" +
        escapeHtml(a) +
        ": " +
        escapeHtml((ca && ca.vs_ma200) || "—") +
        ", Dist " +
        fmtNum(ca && ca.dist_sma200) +
        "%, ROC " +
        fmtNum(ca && ca.roc37) +
        "% · " +
        escapeHtml(b) +
        ": " +
        escapeHtml((cb && cb.vs_ma200) || "—") +
        ", Dist " +
        fmtNum(cb && cb.dist_sma200) +
        "%, ROC " +
        fmtNum(cb && cb.roc37) +
        "%";
    }
  }

  function bindGallery(data) {
    const openBtn = document.getElementById("isGalleryOpen");
    const panel = document.getElementById("isGalleryPanel");
    const host = document.getElementById("isGalleryHost");
    const closeBtn = document.getElementById("isGalleryClose");
    if (!openBtn || !panel || !host) return;
    let activeTier = "tier1";

    function show(tierId) {
      activeTier = tierId || activeTier;
      panel.hidden = false;
      openBtn.setAttribute("aria-expanded", "true");
      document.querySelectorAll("[data-is-tier]").forEach(function (btn) {
        btn.classList.toggle("active", btn.getAttribute("data-is-tier") === activeTier);
      });
      host.innerHTML = renderGallery(data, activeTier);
      if (window.SvgLupa && typeof window.SvgLupa.scan === "function") {
        window.SvgLupa.scan(host);
      }
      panel.scrollIntoView({ behavior: "smooth", block: "start" });
    }

    openBtn.addEventListener("click", function () {
      if (!panel.hidden) {
        panel.hidden = true;
        openBtn.setAttribute("aria-expanded", "false");
        return;
      }
      show(activeTier);
    });
    if (closeBtn) {
      closeBtn.addEventListener("click", function () {
        panel.hidden = true;
        openBtn.setAttribute("aria-expanded", "false");
      });
    }
    document.querySelectorAll("[data-is-tier]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        show(btn.getAttribute("data-is-tier"));
      });
    });
  }

  function mount() {
    const root = document.getElementById("isRoot");
    if (!root) return;
    const data = (pageData() && pageData().indicesStocks) || null;
    if (!data) {
      root.innerHTML =
        '<p class="hint">Нет данных вкладки «Индексы и акции». Пересоберите дашборд.</p>';
      return;
    }
    const universe = data.universe || [];
    const focusId = (data.focus && data.focus.id) || "IMOEX";
    const pair = (data.compare && data.compare.pair) || ["IMOEX", "SBER"];
    const gal = data.gallery || {};
    const counts = gal.counts || {};

    const rules = (data.reading_rules || [])
      .map(function (r) {
        return "<li>" + escapeHtml(r) + "</li>";
      })
      .join("");

    root.innerHTML =
      '<div class="is-verdict">' +
      "<h3>" +
      escapeHtml(data.breadth || "Скан индексов и акций") +
      "</h3>" +
      '<p class="is-now-do"><strong>Сейчас по сегментам:</strong> ' +
      escapeHtml(data.now_do || "") +
      "</p>" +
      "</div>" +
      '<div class="is-meta-bar">' +
      "<span>Срез: <b>" +
      escapeHtml(data.as_of || "—") +
      "</b></span>" +
      "<span>MA50 / MA200 / ROC(37) / P/S · Dist from SMA200</span>" +
      "<span>" +
      escapeHtml(data.source || "MOEX ISS") +
      "</span>" +
      "</div>" +
      '<details class="is-howto">' +
      "<summary>? Памятка</summary>" +
      '<ol class="is-rules">' +
      rules +
      "</ol>" +
      "</details>" +
      '<div class="is-controls">' +
      '<label>Focus <select id="isFocusSel">' +
      optionsFromUniverse(universe, focusId) +
      "</select></label>" +
      '<label>Сравнить A <select id="isCompareA">' +
      optionsFromUniverse(universe, pair[0]) +
      "</select></label>" +
      '<label>B <select id="isCompareB">' +
      optionsFromUniverse(universe, pair[1]) +
      "</select></label>" +
      '<button type="button" class="is-gallery-btn" id="isGalleryOpen" aria-expanded="false">' +
      "Графики акций · " +
      (counts.equity || 58) +
      " + Au/Ag" +
      "</button>" +
      "</div>" +
      '<section class="is-gallery-panel" id="isGalleryPanel" hidden>' +
      '<div class="is-gallery-head">' +
      "<h3>Галерея акций · Close + MA50/MA200 + ROC(37) + P/S</h3>" +
      '<button type="button" class="is-gallery-close" id="isGalleryClose">Закрыть</button>' +
      "</div>" +
      '<div class="is-gallery-tiers" role="tablist">' +
      '<button type="button" data-is-tier="tier1" class="active">1-й эшелон (' +
      (counts.tier1 || "—") +
      ")</button>" +
      '<button type="button" data-is-tier="tier2">2-й эшелон (' +
      (counts.tier2 || "—") +
      ")</button>" +
      '<button type="button" data-is-tier="metals">Золото / серебро (' +
      (counts.metals || 2) +
      ")</button>" +
      "</div>" +
      '<div id="isGalleryHost"></div>' +
      "</section>" +
      renderSnapshot(data.snapshot) +
      '<h3 class="is-section-title">Focus · Dist from SMA(200)</h3>' +
      '<div id="isFocusHost" class="is-focus-host"></div>' +
      '<div id="isCompareBox" class="is-compare"></div>' +
      '<h3 class="is-section-title">Сетка 3×3 · Close + MA50/MA200 + ROC(37) + P/S</h3>' +
      renderGrid(data.grid) +
      '<h3 class="is-section-title">BPI · бычий % по секторам (P&amp;F)</h3>' +
      '<p class="hint is-bpi-lead">BPI под ценой индекса сектора — смотри дивергенции. 30/50/70 · шесть режимов. Блок вкладки 12.</p>' +
      '<div id="isBpiHost" class="is-bpi-host"></div>' +
      '<p class="is-disclaimer">' +
      escapeHtml(data.disclaimer || "Не является ИИР.") +
      "</p>";

    rebuildCompareAndFocus(data);
    ["isFocusSel", "isCompareA", "isCompareB"].forEach(function (id) {
      const el = document.getElementById(id);
      if (el) {
        el.addEventListener("change", function () {
          rebuildCompareAndFocus(data);
        });
      }
    });
    bindGallery(data);
    // BPI script mounts into #isBpiHost (loaded after this file).
    if (window.BullishPercent && typeof window.BullishPercent.mount === "function") {
      window.BullishPercent.mount();
    }
    if (window.SvgLupa && typeof window.SvgLupa.scan === "function") {
      window.SvgLupa.scan(root);
    }
  }

  window.IndicesStocks = { mount: mount };

  function bootIfVisible() {
    const tab = document.getElementById("tab-indices");
    if (tab && tab.classList.contains("active")) mount();
  }
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", bootIfVisible);
  } else {
    bootIfVisible();
  }
})();
