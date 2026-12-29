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

  function renderIndexMap(data) {
    const cards = ((data && data.index_map) || {}).cards || [];
    if (!cards.length) {
      return '<p class="hint">Нет данных карты индексов. Пересоберите дашборд.</p>';
    }
    return (
      '<div class="is-grid is-index-map-grid">' +
      cards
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
          const dist =
            c.dist_52w == null || Number.isNaN(Number(c.dist_52w))
              ? "—"
              : Number(c.dist_52w).toFixed(2) + "%";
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
            '<p class="is-card-stats">last ' +
            fmtNum(c.last) +
            " · от 52-нед. макс. " +
            dist +
            (c.vs_ma200 ? " · " + escapeHtml(c.vs_ma200) : "") +
            "</p>" +
            "</article>"
          );
        })
        .join("") +
      "</div>"
    );
  }

  function bindIndexMap(data) {
    const openBtn = document.getElementById("isIndexMapOpen");
    const panel = document.getElementById("isIndexMapPanel");
    const host = document.getElementById("isIndexMapHost");
    const closeBtn = document.getElementById("isIndexMapClose");
    if (!openBtn || !panel || !host) return;

    function hide() {
      panel.hidden = true;
      openBtn.setAttribute("aria-expanded", "false");
    }

    function show() {
      panel.hidden = false;
      openBtn.setAttribute("aria-expanded", "true");
      host.innerHTML = renderIndexMap(data);
      if (window.SvgLupa && typeof window.SvgLupa.scan === "function") {
        window.SvgLupa.scan(host);
      }
      panel.scrollIntoView({ behavior: "smooth", block: "start" });
    }

    openBtn.addEventListener("click", function () {
      if (!panel.hidden) {
        hide();
        return;
      }
      show();
    });
    if (closeBtn) {
      closeBtn.addEventListener("click", hide);
    }
  }

  function valuationSvg(v) {
    const dates = v.dates || [];
    const close = v.close || [];
    const n = Math.min(dates.length, close.length);
    if (n < 2) return '<p class="hint">Недостаточно точек для графика оценки рынка.</p>';
    const w = 920;
    const h = 380;
    const pad = { l: 58, r: 18, t: 18, b: 36 };
    const keys = ["close", "overvalued", "fair", "undervalued"];
    let lo = Infinity;
    let hi = -Infinity;
    keys.forEach(function (key) {
      (v[key] || []).forEach(function (val) {
        if (val == null || Number.isNaN(Number(val))) return;
        lo = Math.min(lo, Number(val));
        hi = Math.max(hi, Number(val));
      });
    });
    if (!Number.isFinite(lo) || !Number.isFinite(hi) || hi <= lo) {
      return '<p class="hint">Нет шкалы для графика оценки рынка.</p>';
    }
    const span = hi - lo;
    lo -= span * 0.06;
    hi += span * 0.06;
    function xAt(i) {
      return pad.l + (i / (n - 1)) * (w - pad.l - pad.r);
    }
    function yAt(val) {
      return pad.t + ((hi - val) / (hi - lo)) * (h - pad.t - pad.b);
    }
    function pathFor(key) {
      let d = "";
      let started = false;
      for (let i = 0; i < n; i++) {
        const val = (v[key] || [])[i];
        if (val == null || Number.isNaN(Number(val))) {
          started = false;
          continue;
        }
        d += (started ? " L " : "M ") + xAt(i).toFixed(1) + " " + yAt(Number(val)).toFixed(1);
        started = true;
      }
      return d;
    }
    const ticks = 4;
    let grid = "";
    for (let t = 0; t <= ticks; t++) {
      const val = lo + ((hi - lo) * t) / ticks;
      const y = yAt(val);
      grid +=
        '<line x1="' + pad.l + '" y1="' + y.toFixed(1) + '" x2="' + (w - pad.r) + '" y2="' + y.toFixed(1) +
        '" stroke="#e4dcc8" stroke-width="1"/>' +
        '<text x="' + (pad.l - 8) + '" y="' + (y + 4).toFixed(1) + '" text-anchor="end" font-size="11" fill="#5c5648">' +
        fmtNum(val, 0) +
        "</text>";
    }
    const xLabels = [0, Math.floor((n - 1) / 2), n - 1]
      .map(function (i, idx) {
        const anchor = idx === 0 ? "start" : idx === 2 ? "end" : "middle";
        return (
          '<text x="' + xAt(i).toFixed(1) + '" y="' + (h - 12) + '" text-anchor="' + anchor + '" font-size="11" fill="#5c5648">' +
          escapeHtml(dates[i] || "") +
          "</text>"
        );
      })
      .join("");
    return (
      '<svg class="is-valuation-svg" viewBox="0 0 ' + w + " " + h + '" role="img" aria-label="Оценка рынка IMOEX">' +
      grid +
      '<path d="' + pathFor("overvalued") + '" fill="none" stroke="#c0392b" stroke-width="1.6" stroke-dasharray="6 4"/>' +
      '<path d="' + pathFor("fair") + '" fill="none" stroke="#1f4e79" stroke-width="1.6" stroke-dasharray="6 4"/>' +
      '<path d="' + pathFor("undervalued") + '" fill="none" stroke="#1e7a46" stroke-width="1.6" stroke-dasharray="6 4"/>' +
      '<path d="' + pathFor("close") + '" fill="none" stroke="#1a1a1a" stroke-width="2"/>' +
      xLabels +
      "</svg>"
    );
  }

  function renderValuation(data) {
    const v = data && data.valuation;
    if (!v || !v.dates || !v.dates.length) {
      return '<p class="hint">Нет ряда оценки рынка. Пересоберите дашборд.</p>';
    }
    const q = v.quantiles || {};
    const b = v.bands || {};
    return (
      '<p class="is-gallery-note">' +
      escapeHtml(v.note || "") +
      " Срез: <b>" +
      escapeHtml(v.as_of || "—") +
      "</b>.</p>" +
      '<div class="is-valuation-meta">' +
      "<span>Цена <b>" + fmtNum(v.price, 2) + "</b></span>" +
      "<span>P/E <b>" + fmtNum(v.pe, 2) + "</b></span>" +
      "<span>Недооценка P/E " + fmtNum(q.undervalued, 2) + " · " + fmtNum(b.undervalued, 0) + "</span>" +
      "<span>Справедливая P/E " + fmtNum(q.fair, 2) + " · " + fmtNum(b.fair, 0) + "</span>" +
      "<span>Переоценка P/E " + fmtNum(q.overvalued, 2) + " · " + fmtNum(b.overvalued, 0) + "</span>" +
      "</div>" +
      '<div class="is-valuation-legend">' +
      '<span><i class="is-val-swatch is-val-price"></i>факт. цена</span>' +
      '<span><i class="is-val-swatch is-val-over"></i>переоценка (P/E=' + fmtNum(q.overvalued, 2) + ")</span>" +
      '<span><i class="is-val-swatch is-val-fair"></i>справедливая (P/E=' + fmtNum(q.fair, 2) + ")</span>" +
      '<span><i class="is-val-swatch is-val-under"></i>недооценка (P/E=' + fmtNum(q.undervalued, 2) + ")</span>" +
      "</div>" +
      valuationSvg(v) +
      '<p class="hint">Обновлено ' +
      escapeHtml(v.updated_at || "—") +
      ". Не является индивидуальной инвестиционной рекомендацией.</p>"
    );
  }

  function bindPring(data) {
    const openBtn = document.getElementById("isPringOpen");
    const panel = document.getElementById("isPringPanel");
    const closeBtn = document.getElementById("isPringClose");
    if (!openBtn || !panel) return;

    function hide() {
      panel.hidden = true;
      openBtn.setAttribute("aria-expanded", "false");
    }

    function show() {
      panel.hidden = false;
      openBtn.setAttribute("aria-expanded", "true");
      if (window.PringStrategy && typeof window.PringStrategy.mount === "function") {
        window.PringStrategy.mount(data && data.pring);
      }
      panel.scrollIntoView({ behavior: "smooth", block: "start" });
    }

    openBtn.onclick = function () {
      if (panel.hidden) show();
      else hide();
    };
    if (closeBtn) closeBtn.onclick = hide;
  }

  function bindPringStocks() {
    const openBtn = document.getElementById("isPringStockOpen");
    const panel = document.getElementById("isPringStockPanel");
    const closeBtn = document.getElementById("isPringStockClose");
    if (!openBtn || !panel) return;

    function hide() {
      panel.hidden = true;
      openBtn.setAttribute("aria-expanded", "false");
    }

    function show() {
      panel.hidden = false;
      openBtn.setAttribute("aria-expanded", "true");
      if (window.PringStocks && typeof window.PringStocks.mount === "function") {
        window.PringStocks.mount();
      }
      panel.scrollIntoView({ behavior: "smooth", block: "start" });
    }

    openBtn.onclick = function () {
      if (panel.hidden) show();
      else hide();
    };
    if (closeBtn) closeBtn.onclick = hide;
  }

  function bindValuation(data) {
    const openBtn = document.getElementById("isValuationOpen");
    const panel = document.getElementById("isValuationPanel");
    const host = document.getElementById("isValuationHost");
    const closeBtn = document.getElementById("isValuationClose");
    if (!openBtn || !panel || !host) return;

    function hide() {
      panel.hidden = true;
      openBtn.setAttribute("aria-expanded", "false");
    }

    function show() {
      panel.hidden = false;
      openBtn.setAttribute("aria-expanded", "true");
      host.innerHTML = renderValuation(data);
      if (window.SvgLupa && typeof window.SvgLupa.scan === "function") {
        window.SvgLupa.scan(host);
      }
      panel.scrollIntoView({ behavior: "smooth", block: "start" });
    }

    openBtn.addEventListener("click", function () {
      if (!panel.hidden) {
        hide();
        return;
      }
      show();
    });
    if (closeBtn) closeBtn.addEventListener("click", hide);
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
      host.querySelectorAll(".is-gallery-card").forEach(function (card) {
        card.addEventListener("click", function () {
          const id = card.getAttribute("data-id");
          if (id) openSymbolCard(id, data);
        });
      });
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

  function pageRoot() {
    return pageData() || {};
  }

  function barsOf(ticker) {
    const bars = ((pageRoot().candles && pageRoot().candles.bars) || {})[ticker] || [];
    return bars.filter(function (b) {
      return b && b.close != null && Number.isFinite(Number(b.close));
    });
  }

  function historyCloses(ticker) {
    const hist = ((pageRoot().candles && pageRoot().candles.history) || {})[ticker] || [];
    const fromHist = hist
      .map(function (b) {
        return b && b.close != null ? Number(b.close) : null;
      })
      .filter(function (v) {
        return v != null && Number.isFinite(v);
      });
    if (fromHist.length) return fromHist;
    return barsOf(ticker).map(function (b) {
      return Number(b.close);
    });
  }

  function lastFinite(arr) {
    for (let i = arr.length - 1; i >= 0; i--) {
      if (arr[i] != null && Number.isFinite(arr[i])) return arr[i];
    }
    return null;
  }

  function smaLast(closes, len) {
    if (!closes || closes.length < len) return null;
    let sum = 0;
    for (let i = closes.length - len; i < closes.length; i++) sum += closes[i];
    return sum / len;
  }

  function smaSeries(closes, len) {
    const out = [];
    let sum = 0;
    for (let i = 0; i < closes.length; i++) {
      sum += closes[i];
      if (i >= len) sum -= closes[i - len];
      out.push(i >= len - 1 ? sum / len : null);
    }
    return out;
  }

  function rsiLast(closes, len) {
    if (!closes || closes.length <= len) return null;
    let gain = 0;
    let loss = 0;
    for (let i = 1; i <= len; i++) {
      const d = closes[i] - closes[i - 1];
      if (d >= 0) gain += d;
      else loss -= d;
    }
    gain /= len;
    loss /= len;
    for (let i = len + 1; i < closes.length; i++) {
      const d = closes[i] - closes[i - 1];
      gain = (gain * (len - 1) + (d > 0 ? d : 0)) / len;
      loss = (loss * (len - 1) + (d < 0 ? -d : 0)) / len;
    }
    if (loss === 0) return 100;
    return 100 - 100 / (1 + gain / loss);
  }

  function atrLast(bars, len) {
    if (!bars || bars.length <= len) return null;
    const tr = [];
    for (let i = 1; i < bars.length; i++) {
      const h = Number(bars[i].high);
      const l = Number(bars[i].low);
      const pc = Number(bars[i - 1].close);
      if (![h, l, pc].every(Number.isFinite)) continue;
      tr.push(Math.max(h - l, Math.abs(h - pc), Math.abs(l - pc)));
    }
    if (tr.length < len) return null;
    let atr = 0;
    for (let i = 0; i < len; i++) atr += tr[i];
    atr /= len;
    for (let i = len; i < tr.length; i++) atr = (atr * (len - 1) + tr[i]) / len;
    return atr;
  }

  function pctChange(closes, back) {
    if (!closes || closes.length <= back) return null;
    const a = closes[closes.length - 1 - back];
    const b = closes[closes.length - 1];
    if (!a) return null;
    return ((b / a) - 1) * 100;
  }

  function ytdChange(ticker) {
    const hist = ((pageRoot().candles && pageRoot().candles.history) || {})[ticker] || [];
    const rows = hist.length
      ? hist
      : barsOf(ticker).map(function (b) {
          return { time: b.time, close: b.close };
        });
    if (rows.length < 2) return null;
    const year = String(rows[rows.length - 1].time || "").slice(0, 4);
    let base = null;
    for (let i = 0; i < rows.length; i++) {
      if (String(rows[i].time || "").slice(0, 4) === year && rows[i].close != null) {
        base = Number(rows[i].close);
        break;
      }
    }
    const last = Number(rows[rows.length - 1].close);
    if (!base) return null;
    return ((last / base) - 1) * 100;
  }

  function fmtPct(v) {
    if (v == null || !Number.isFinite(v)) return "—";
    const sign = v > 0 ? "+" : "";
    return sign + v.toFixed(2).replace(".", ",") + "%";
  }

  function fmtPx(v) {
    if (v == null || !Number.isFinite(v)) return "—";
    return Number(v).toFixed(2).replace(".", ",");
  }

  function tonePct(v) {
    if (v == null || !Number.isFinite(v) || v === 0) return "";
    return v > 0 ? "up" : "dn";
  }

  function fundOf(ticker) {
    const pack = (pageRoot().stock_fund && pageRoot().stock_fund.items) || {};
    const t = String(ticker || "").toUpperCase();
    return pack[t] || pack[t === "X5" ? "FIVE" : t] || pack[PS_ALIAS[t]] || null;
  }

  function divOf(ticker) {
    const pack = (pageRoot().stock_div && pageRoot().stock_div.items) || {};
    const t = String(ticker || "").toUpperCase();
    return pack[t] || pack[PS_ALIAS[t]] || null;
  }

  function sctrOf(ticker) {
    const pack = (pageRoot().rrg && pageRoot().rrg.sctr && pageRoot().rrg.sctr.tickers) || {};
    const t = String(ticker || "").toUpperCase();
    return pack[t] || pack[t === "X5" ? "FIVE" : t] || null;
  }

  function symbolTickers(data) {
    const gal = (data && data.gallery) || {};
    const out = [];
    ["tier1", "tier2", "metals"].forEach(function (tierId) {
      ((gal[tierId] && gal[tierId].tickers) || []).forEach(function (t) {
        if (t && out.indexOf(t) < 0) out.push(t);
      });
    });
    if (out.indexOf("SBER") < 0) out.unshift("SBER");
    return out;
  }

  function candleChart(ticker) {
    const bars = barsOf(ticker).slice(-90);
    if (bars.length < 5) return '<p class="hint">Нет дневных свечей для графика.</p>';
    const closesAll = barsOf(ticker).map(function (b) {
      return Number(b.close);
    });
    const sma50 = smaSeries(closesAll, 50).slice(-bars.length);
    const sma200 = smaSeries(closesAll, 200).slice(-bars.length);
    const W = 640;
    const H = 280;
    const L = 46;
    const R = 12;
    const T = 16;
    const B = 22;
    let lo = Infinity;
    let hi = -Infinity;
    bars.forEach(function (b, i) {
      lo = Math.min(lo, Number(b.low), sma50[i] == null ? Infinity : sma50[i], sma200[i] == null ? Infinity : sma200[i]);
      hi = Math.max(hi, Number(b.high), sma50[i] == null ? -Infinity : sma50[i], sma200[i] == null ? -Infinity : sma200[i]);
    });
    if (!(hi > lo)) {
      lo = lo * 0.98;
      hi = hi * 1.02;
    }
    const pad = (hi - lo) * 0.06;
    lo -= pad;
    hi += pad;
    const x0 = L;
    const x1 = W - R;
    const y0 = T;
    const y1 = H - B;
    const slot = (x1 - x0) / bars.length;
    function xAt(i) {
      return x0 + slot * i + slot / 2;
    }
    function yAt(v) {
      return y1 - ((v - lo) / (hi - lo)) * (y1 - y0);
    }
    const parts = [
      '<svg viewBox="0 0 ' + W + " " + H + '" class="is-symbol-svg" role="img" aria-label="График ' + escapeHtml(ticker) + '">',
    ];
    for (let g = 0; g < 4; g++) {
      const v = lo + ((hi - lo) * g) / 3;
      const y = yAt(v);
      parts.push('<line x1="' + x0 + '" y1="' + y + '" x2="' + x1 + '" y2="' + y + '" class="is-symbol-grid"/>');
      parts.push('<text x="' + (L - 6) + '" y="' + (y + 3) + '" text-anchor="end" class="is-symbol-axis">' + fmtPx(v) + "</text>");
    }
    function line(series, cls) {
      let d = "";
      series.forEach(function (v, i) {
        if (v == null || !Number.isFinite(v)) return;
        d += (d ? " L" : "M") + xAt(i).toFixed(1) + " " + yAt(v).toFixed(1);
      });
      if (d) parts.push('<path d="' + d + '" class="' + cls + '"/>');
    }
    bars.forEach(function (b, i) {
      const o = Number(b.open);
      const c = Number(b.close);
      const h = Number(b.high);
      const l = Number(b.low);
      const up = c >= o;
      const x = xAt(i);
      const bw = Math.max(1.4, slot * 0.62);
      parts.push(
        '<line x1="' + x + '" y1="' + yAt(h) + '" x2="' + x + '" y2="' + yAt(l) + '" class="' + (up ? "is-wick-up" : "is-wick-dn") + '"/>'
      );
      const top = yAt(Math.max(o, c));
      const bot = yAt(Math.min(o, c));
      parts.push(
        '<rect x="' + (x - bw / 2) + '" y="' + top + '" width="' + bw + '" height="' + Math.max(1, bot - top) + '" class="' + (up ? "is-body-up" : "is-body-dn") + '"/>'
      );
    });
    line(sma50, "is-sma50");
    line(sma200, "is-sma200");
    parts.push('<text x="' + L + '" y="12" class="is-symbol-axis">свечи · SMA50 · SMA200</text>');
    parts.push("</svg>");
    return parts.join("");
  }

  function kv(label, value, cls) {
    return (
      '<div class="is-symbol-kv"><span>' +
      escapeHtml(label) +
      '</span><b class="' +
      (cls || "") +
      '">' +
      value +
      "</b></div>"
    );
  }

  function renderSymbolCard(ticker, data) {
    const host = document.getElementById("isSymbolHost");
    if (!host) return;
    const t = String(ticker || "SBER").toUpperCase();
    const bars = barsOf(t);
    const closes = historyCloses(t);
    const lastBar = bars.length ? bars[bars.length - 1] : null;
    const prevBar = bars.length > 1 ? bars[bars.length - 2] : null;
    const last = lastBar ? Number(lastBar.close) : lastFinite(closes);
    const prev = prevBar ? Number(prevBar.close) : closes.length > 1 ? closes[closes.length - 2] : null;
    const dayPct = last != null && prev ? ((last / prev) - 1) * 100 : null;
    const lookback = closes.slice(-252);
    const hi52 = lookback.length ? Math.max.apply(null, lookback) : null;
    const lo52 = lookback.length ? Math.min.apply(null, lookback) : null;
    const vols = bars.map(function (b) { return Number(b.volume); }).filter(function (v) { return Number.isFinite(v) && v > 0; });
    const volLast = lastBar && Number.isFinite(Number(lastBar.volume)) ? Number(lastBar.volume) : null;
    const volAvg = vols.length >= 20 ? vols.slice(-50).reduce(function (a, b) { return a + b; }, 0) / Math.min(50, vols.length) : null;
    const sma50 = smaLast(closes, 50);
    const sma200 = smaLast(closes, 200);
    const rsi = rsiLast(closes, 14);
    const atr = atrLast(bars, 14);
    const fund = fundOf(t);
    const div = divOf(t);
    const sctr = sctrOf(t);
    const titles = ((data && data.gallery) || {}).titles || {};
    const rawName = (fund && fund.name) || titles[t] || "";
    const name = rawName && rawName !== t ? rawName : "";
    const options = symbolTickers(data)
      .map(function (id) {
        return '<option value="' + escapeHtml(id) + '"' + (id === t ? " selected" : "") + ">" + escapeHtml(id) + "</option>";
      })
      .join("");
    const score = sctr && sctr.sctr != null ? Number(sctr.sctr) : null;
    host.innerHTML =
      '<div class="is-symbol">' +
      '<div class="is-symbol-head">' +
      "<div><h3>" +
      escapeHtml(name ? t + " · " + name : t) +
      "</h3>" +
      '<p class="hint">Карточка бумаги: график, сводка, техника, SCTR и фундамент. Клик по акции в галерее открывает эту карточку.</p></div>' +
      '<label>Бумага <select id="isSymbolSel">' +
      options +
      "</select></label>" +
      "</div>" +
      '<div class="is-symbol-top">' +
      '<div class="is-symbol-chart">' +
      candleChart(t) +
      "</div>" +
      '<div class="is-symbol-side">' +
      '<section class="is-symbol-block"><h4>Сводка</h4>' +
      kv("Закрытие", fmtPx(last)) +
      kv("Пред. закрытие", fmtPx(prev)) +
      kv("День", fmtPct(dayPct), tonePct(dayPct)) +
      kv("Открытие", lastBar ? fmtPx(Number(lastBar.open)) : "—") +
      kv("Диапазон дня", lastBar ? fmtPx(Number(lastBar.low)) + " – " + fmtPx(Number(lastBar.high)) : "—") +
      kv("Диапазон 52 нед.", lo52 != null ? fmtPx(lo52) + " – " + fmtPx(hi52) : "—") +
      kv("Объём, ₽", volLast != null ? Math.round(volLast).toLocaleString("ru-RU") : "—") +
      kv("Ср. объём 50д", volAvg != null ? Math.round(volAvg).toLocaleString("ru-RU") : "—") +
      kv("Дата", lastBar ? escapeHtml(String(lastBar.time || "—")) : "—") +
      "</section>" +
      '<section class="is-symbol-block"><h4>Техника</h4>' +
      kv("SMA50", fmtPx(sma50)) +
      kv("SMA200", fmtPx(sma200)) +
      kv("Цена / SMA200", last != null && sma200 ? fmtPct(((last / sma200) - 1) * 100) : "—", last != null && sma200 ? tonePct(last - sma200) : "") +
      kv("RSI(14)", rsi != null ? rsi.toFixed(1).replace(".", ",") : "—") +
      kv("ATR(14)", atr != null ? fmtPx(atr) : "—") +
      kv("5 дней", fmtPct(pctChange(closes, 5)), tonePct(pctChange(closes, 5))) +
      kv("1 месяц", fmtPct(pctChange(closes, 21)), tonePct(pctChange(closes, 21))) +
      kv("3 месяца", fmtPct(pctChange(closes, 63)), tonePct(pctChange(closes, 63))) +
      kv("С начала года", fmtPct(ytdChange(t)), tonePct(ytdChange(t))) +
      "</section>" +
      "</div></div>" +
      '<div class="is-symbol-bottom">' +
      '<section class="is-symbol-block"><h4>Фундамент</h4>' +
      kv("Капитализация, млрд ₽", fund && fund.mcap_bn != null ? fmtNum(fund.mcap_bn, 1).replace(".", ",") : "—") +
      kv("P/E", fund && fund.pe != null ? fmtNum(fund.pe, 2).replace(".", ",") : "—") +
      kv("ROE", fund && fund.roe_pct != null ? fmtNum(fund.roe_pct, 1).replace(".", ",") + "%" : "—") +
      kv("ND/EBITDA", fund && fund.nd_ebitda != null ? fmtNum(fund.nd_ebitda, 2).replace(".", ",") : "—") +
      kv("EV/EBITDA", fund && fund.ev_ebitda != null ? fmtNum(fund.ev_ebitda, 2).replace(".", ",") : "—") +
      kv("Прибыль LTM, млрд ₽", fund && fund.net_income_ltm_bn != null ? fmtNum(fund.net_income_ltm_bn, 1).replace(".", ",") : "—") +
      kv("Див. доходность", div && div.div_yield_pct != null ? fmtNum(div.div_yield_pct, 1).replace(".", ",") + "%" : "—") +
      kv("Грейд", fund && fund.grade ? escapeHtml(fund.grade) : "—") +
      "</section>" +
      '<section class="is-symbol-block is-symbol-sctr"><h4>SCTR</h4>' +
      '<p class="is-sctr-concept">SCTR — насколько сектор или бумага технически сильнее рынка</p>' +
      '<div class="is-sctr-score">' +
      (score != null ? score.toFixed(1).replace(".", ",") : "—") +
      "</div>" +
      kv("Вердикт", sctr && sctr.verdict ? escapeHtml(sctr.verdict) : "—") +
      kv("Δ", sctr && sctr.delta != null ? fmtNum(sctr.delta, 1).replace(".", ",") : "—", sctr && sctr.delta != null ? tonePct(sctr.delta) : "") +
      kv("Тренд", sctr && sctr.trend ? escapeHtml(sctr.trend) : "—") +
      kv("Сектор", sctr && sctr.sector ? escapeHtml(sctr.sector) : "—") +
      '<div class="is-sctr-bar"><i style="width:' +
      (score != null ? Math.max(0, Math.min(100, score)) : 0) +
      '%"></i></div>' +
      '<p class="hint">SCTR — насколько сектор или бумага технически сильнее рынка (0–100).</p>' +
      "</section>" +
      "</div>" +
      '<p class="is-disclaimer">Не является индивидуальной инвестиционной рекомендацией.</p>' +
      "</div>";
    const sel = document.getElementById("isSymbolSel");
    if (sel) {
      sel.addEventListener("change", function () {
        renderSymbolCard(sel.value, data);
      });
    }
  }

  function openSymbolCard(ticker, data) {
    renderSymbolCard(ticker, data);
    const host = document.getElementById("isSymbolHost");
    if (host) host.scrollIntoView({ behavior: "smooth", block: "start" });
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
      '<nav class="is-sentiment-jumpbar" aria-label="Переход к ширине и настроению">' +
      "<strong>Ширина и настроение · IMOEX</strong>" +
      '<span class="hint">Swenlin: BPI, позиционирование с табло, RVI, PCR</span>' +
      '<div class="is-sentiment-jumpbar-btns">' +
      '<button type="button" class="is-sentiment-jump" data-sh-jump="breadth">BPI · ширина</button>' +
      '<button type="button" class="is-sentiment-jump" data-sh-jump="position">Позиционирование</button>' +
      '<button type="button" class="is-sentiment-jump" data-sh-jump="fear">Страх · RVI</button>' +
      '<button type="button" class="is-sentiment-jump" data-sh-jump="pcr">PCR · MIX</button>' +
      "</div>" +
      '<p class="hint is-sentiment-jumpbar-url">Прямая ссылка: добавьте к адресу <code>#sentiment-position</code></p>' +
      "</nav>" +
      '<details class="is-howto">' +
      "<summary>? Памятка</summary>" +
      '<ol class="is-rules">' +
      rules +
      "</ol>" +
      "</details>" +
      '<div id="isSymbolHost" class="is-symbol-host"></div>' +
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
      '<div class="is-btn-group">' +
      '<button type="button" class="is-gallery-btn is-map-btn" id="isIndexMapOpen" aria-expanded="false">' +
      "Карта индексов · 52 нед." +
      "</button>" +
      '<button type="button" class="is-gallery-btn is-val-btn" id="isValuationOpen" aria-expanded="false">' +
      "Оценка рынка · IMOEX" +
      "</button>" +
      "</div>" +
      '<button type="button" class="is-pring-btn" id="isPringOpen" aria-expanded="false">' +
      "Стратегия Мартина Принга" +
      "</button>" +
      '<button type="button" class="is-pring-stock-btn" id="isPringStockOpen" aria-expanded="false">' +
      "Принг и KST · акции" +
      "</button>" +
      '<div class="is-btn-group">' +
      '<button type="button" class="is-gallery-btn" id="isGalleryOpen" aria-expanded="false">' +
      "Графики акций · " +
      (counts.equity || 58) +
      " + Au/Ag" +
      "</button>" +
      "</div>" +
      "</div>" +
      '<section class="is-gallery-panel is-index-map-panel" id="isIndexMapPanel" hidden>' +
      '<div class="is-gallery-head">' +
      "<h3>Карта индексов · Close + MA50/MA200 · расстояние от 52-нед. максимума</h3>" +
      '<button type="button" class="is-gallery-close" id="isIndexMapClose">Закрыть</button>' +
      "</div>" +
      '<p class="is-gallery-note">' +
      escapeHtml(
        (data.index_map && data.index_map.note) ||
          "0% — индекс на 52-недельном максимуме close. Чем глубже минус, тем дальше цена от пика года."
      ) +
      " Срез: " +
      escapeHtml((data.index_map && data.index_map.as_of) || data.as_of || "—") +
      ".</p>" +
      '<div id="isIndexMapHost"></div>' +
      "</section>" +
      '<section class="is-gallery-panel is-valuation-panel" id="isValuationPanel" hidden>' +
      '<div class="is-gallery-head">' +
      "<h3>Оценка рынка — IMOEX</h3>" +
      '<button type="button" class="is-gallery-close" id="isValuationClose">Закрыть</button>' +
      "</div>" +
      '<div id="isValuationHost"></div>' +
      "</section>" +
      '<section class="is-gallery-panel is-pring-panel" id="isPringPanel" hidden>' +
      '<div class="is-gallery-head">' +
      "<h3>Стратегия Мартина Принга</h3>" +
      '<button type="button" class="is-gallery-close" id="isPringClose">Закрыть</button>' +
      "</div>" +
      '<div id="isPringHost"></div>' +
      "</section>" +
      '<section class="is-gallery-panel is-pring-stock-panel" id="isPringStockPanel" hidden>' +
      '<div class="is-gallery-head">' +
      "<h3>Принг и KST · несколько индикаторов акции</h3>" +
      '<button type="button" class="is-gallery-close" id="isPringStockClose">Закрыть</button>' +
      "</div>" +
      '<p class="is-gallery-note">Одна бумага, несколько панелей: рынок, SMA 50 и SMA 200, короткий, средний и длинный KST, Special K, сила к IMOEX, сила к сектору с EMA 10 и EMA 65, объём. Не является индивидуальной инвестиционной рекомендацией.</p>' +
      '<div id="isPringStockHost"></div>' +
      "</section>" +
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
      '<span id="sentiment" class="is-sentiment-anchor" aria-hidden="true"></span>' +
      '<section id="isSentimentHub" class="sentiment-hub">' +
      '<div class="sentiment-hub-head">' +
      '<h3 class="is-section-title">Ширина и настроение · IMOEX</h3>' +
      '<p class="hint sentiment-hub-lead">Стек Swenlin: BPI + A/D · AAII/NAAIM · RVI · PCR(10). Единая панель: перекрестие, тренд, уровни, Фибо, пивоты, экспорт PNG.</p>' +
      '<div class="sentiment-hub-tabs" role="tablist">' +
      '<button type="button" class="sentiment-hub-tab active" data-sh-panel="breadth" role="tab" aria-selected="true">BPI · ширина</button>' +
      '<button type="button" class="sentiment-hub-tab" data-sh-panel="position" role="tab" aria-selected="false">Позиционирование</button>' +
      '<button type="button" class="sentiment-hub-tab" data-sh-panel="fear" role="tab" aria-selected="false">Страх · RVI</button>' +
      '<button type="button" class="sentiment-hub-tab" data-sh-panel="pcr" role="tab" aria-selected="false">Опционы MIX · PCR</button>' +
      "</div></div>" +
      '<div class="sentiment-hub-panel" data-sh-panel="breadth" id="isSentimentPanelBreadth">' +
      '<div id="isSentimentBreadthReadout" class="sh-dp-readout-host"></div>' +
      '<div id="isSentimentAdHost" class="sh-ad-host"></div>' +
      '<div id="isBpiHost" class="is-bpi-host"></div>' +
      "</div>" +
      '<div class="sentiment-hub-panel" data-sh-panel="position" id="isSentimentPanelPosition" hidden>' +
      '<div id="isSentimentPositionHost"></div>' +
      "</div>" +
      '<div class="sentiment-hub-panel" data-sh-panel="fear" id="isSentimentPanelFear" hidden>' +
      '<div id="isSentimentFearHost"></div>' +
      "</div>" +
      '<div class="sentiment-hub-panel" data-sh-panel="pcr" id="isSentimentPanelPcr" hidden>' +
      '<div id="isSentimentPcrHost"></div>' +
      "</div>" +
      "</section>" +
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
    renderSymbolCard("SBER", data);
    bindIndexMap(data);
    bindValuation(data);
    bindPring(data);
    bindPringStocks();
    bindGallery(data);
    if (window.SentimentHub && typeof window.SentimentHub.mount === "function") {
      window.SentimentHub.mount();
    }
    // BPI mounts into #isBpiHost inside sentiment hub.
    if (window.BullishPercent && typeof window.BullishPercent.mount === "function") {
      window.BullishPercent.mount();
    }
    if (window.SvgLupa && typeof window.SvgLupa.scan === "function") {
      window.SvgLupa.scan(root);
    }
    if (!root._shJumpWired) {
      root._shJumpWired = true;
      root.addEventListener("click", function (ev) {
        const btn =
          ev.target && ev.target.closest
            ? ev.target.closest("[data-sh-jump]")
            : null;
        if (!btn || !root.contains(btn)) return;
        const panel = btn.getAttribute("data-sh-jump");
        if (window.SentimentHub && typeof window.SentimentHub.navigateTo === "function") {
          window.SentimentHub.navigateTo(panel);
        }
      });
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
