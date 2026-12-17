/* Сезонность StockCharts-style — DATA.seasonality */
(function (global) {
  "use strict";

  const SN = { version: "1.0.0", window: "y5", mode: "mean" };

  function pageData() {
    try {
      if (typeof DATA !== "undefined" && DATA) return DATA;
    } catch (_) {}
    return global.DATA || {};
  }

  function pack() {
    return pageData().seasonality || null;
  }

  function escapeHtml(s) {
    return String(s == null ? "" : s)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function fmt(v, d) {
    if (v == null || Number.isNaN(Number(v))) return "—";
    const n = Number(v);
    const sign = n > 0 ? "+" : "";
    return sign + n.toFixed(d == null ? 1 : d);
  }

  function fmtWin(v) {
    if (v == null || Number.isNaN(Number(v))) return "—";
    return Number(v).toFixed(0) + "%";
  }

  function item(id) {
    const p = pack();
    if (!p || !p.items) return null;
    return p.items[id] || null;
  }

  function windowBlock(series, winKey) {
    const windows = (series && series.windows) || {};
    return windows[winKey] || windows.y5 || windows.all || null;
  }

  function renderSvg(series, opts) {
    opts = opts || {};
    const p = pack() || {};
    const winKey = opts.window || SN.window || "y5";
    const mode = opts.mode || SN.mode || "mean";
    const w = windowBlock(series, winKey);
    if (!w) {
      return '<p class="hint">Нет окна сезонности.</p>';
    }
    const values = mode === "median" ? w.median || [] : w.mean || [];
    const wins = w.win || [];
    const months = p.months || [
      "Янв",
      "Фев",
      "Мар",
      "Апр",
      "Май",
      "Июн",
      "Июл",
      "Авг",
      "Сен",
      "Окт",
      "Ноя",
      "Дек",
    ];
    const curr = p.current_month || new Date().getMonth() + 1;
    const nums = values.filter(function (v) {
      return v != null && Number.isFinite(Number(v));
    }).map(Number);
    const peak = nums.length ? Math.max.apply(null, nums.map(Math.abs)) : 1;
    const yMax = Math.max(peak * 1.25, 1);

    const width = 720;
    const height = 280;
    const padL = 44;
    const padR = 16;
    const padT = 36;
    const padB = 36;
    const x0 = padL;
    const x1 = width - padR;
    const y0 = padT;
    const y1 = height - padB;
    const midY = (y0 + y1) / 2;
    const slot = (x1 - x0) / 12;
    const barW = slot * 0.62;

    function yScale(v) {
      return midY - (Number(v) / yMax) * ((y1 - y0) / 2);
    }

    const parts = [];
    parts.push(
      '<svg class="sn-svg" viewBox="0 0 ' +
        width +
        " " +
        height +
        '" role="img">'
    );
    parts.push(
      '<text x="' +
        padL +
        '" y="16" class="sn-title">' +
        escapeHtml((series.id || "") + " · " + (series.title || "")) +
        "</text>"
    );
    parts.push(
      '<text x="' +
        padL +
        '" y="30" class="sn-sub">' +
        escapeHtml(
          (winKey === "y5" ? "5 лет" : "вся история") +
            " · " +
            (mode === "median" ? "медиана %" : "среднее %") +
            " · лет " +
            (winKey === "y5" ? series.years_5 : series.years_all) +
            (series.thin ? " · короткая история" : "")
        ) +
        "</text>"
    );
    parts.push(
      '<line class="sn-zero" x1="' +
        x0 +
        '" x2="' +
        x1 +
        '" y1="' +
        midY +
        '" y2="' +
        midY +
        '"/>'
    );

    for (let i = 0; i < 12; i++) {
      const v = values[i];
      const win = wins[i];
      const cx = x0 + slot * i + slot / 2;
      const label = months[i] || String(i + 1);
      if (v == null || !Number.isFinite(Number(v))) {
        parts.push(
          '<text x="' +
            cx.toFixed(1) +
            '" y="' +
            (y1 + 14) +
            '" text-anchor="middle" class="sn-axis">' +
            escapeHtml(label) +
            "</text>"
        );
        continue;
      }
      const y = yScale(v);
      const top = Math.min(y, midY);
      const bot = Math.max(y, midY);
      const h = Math.max(bot - top, 1.5);
      const up = Number(v) >= 0;
      const fill = up ? "#2e7d32" : "#c62828";
      const bx = cx - barW / 2;
      parts.push(
        '<rect x="' +
          bx.toFixed(1) +
          '" y="' +
          top.toFixed(1) +
          '" width="' +
          barW.toFixed(1) +
          '" height="' +
          h.toFixed(1) +
          '" fill="' +
          fill +
          '" opacity="0.88"/>'
      );
      if (i + 1 === curr) {
        parts.push(
          '<rect class="sn-curr-box" x="' +
            (bx - 2).toFixed(1) +
            '" y="' +
            (top - 2).toFixed(1) +
            '" width="' +
            (barW + 4).toFixed(1) +
            '" height="' +
            (h + 4).toFixed(1) +
            '"/>'
        );
      }
      const tall = h >= 22;
      const winY = tall
        ? (up ? top + Math.min(h * 0.55, 18) : bot - Math.min(h * 0.45, 14))
        : (up ? top - 14 : bot + 22);
      const retY = up ? (tall ? top - 4 : top - 26) : (tall ? bot + 11 : bot + 34);
      parts.push(
        '<text x="' +
          cx.toFixed(1) +
          '" y="' +
          winY.toFixed(1) +
          '" text-anchor="middle" class="sn-win"' +
          (tall ? ' fill="#fff"' : "") +
          ">" +
          escapeHtml(fmtWin(win)) +
          "</text>"
      );
      parts.push(
        '<text x="' +
          cx.toFixed(1) +
          '" y="' +
          retY.toFixed(1) +
          '" text-anchor="middle" class="sn-ret">' +
          escapeHtml(fmt(v, 1) + "%") +
          "</text>"
      );
      parts.push(
        '<text x="' +
          cx.toFixed(1) +
          '" y="' +
          (y1 + 14) +
          '" text-anchor="middle" class="sn-axis"' +
          (i + 1 === curr ? ' font-weight="700" fill="#1565c0"' : "") +
          ">" +
          escapeHtml(label) +
          (i + 1 === curr ? " ●" : "") +
          "</text>"
      );
    }
    parts.push("</svg>");
    return parts.join("");
  }

  function controlsHtml(prefix, selectedId, ids) {
    const p = pack() || {};
    const opts = (ids || [])
      .map(function (id) {
        const it = item(id);
        return (
          '<option value="' +
          escapeHtml(id) +
          '"' +
          (id === selectedId ? " selected" : "") +
          ">" +
          escapeHtml(id + (it && it.title && it.title !== id ? " · " + it.title : "")) +
          "</option>"
        );
      })
      .join("");
    return (
      '<div class="sn-controls" data-sn-prefix="' +
      escapeHtml(prefix) +
      '">' +
      "<label>Инструмент <select data-sn-select>" +
      opts +
      "</select></label>" +
      '<button type="button" data-sn-window="y5"' +
      (SN.window === "y5" ? ' class="active"' : "") +
      ">За 5 лет</button>" +
      '<button type="button" data-sn-window="all"' +
      (SN.window === "all" ? ' class="active"' : "") +
      ">Вся история</button>" +
      '<button type="button" data-sn-mode="mean"' +
      (SN.mode === "mean" ? ' class="active"' : "") +
      ">Среднее %</button>" +
      '<button type="button" data-sn-mode="median"' +
      (SN.mode === "median" ? ' class="active"' : "") +
      ">Медиана %</button>" +
      '<span class="sn-meta">срез ' +
      escapeHtml(p.as_of || "—") +
      " · тек. " +
      escapeHtml(p.current_label || "") +
      " · след. " +
      escapeHtml(p.next_label || "") +
      "</span>" +
      "</div>"
    );
  }

  function paintHost(host, id) {
    if (!host) return;
    const series = item(id);
    if (!series) {
      host.innerHTML = '<p class="hint">Нет сезонности для ' + escapeHtml(id) + "</p>";
      return;
    }
    const chart = host.querySelector("[data-sn-chart]") || host;
    if (chart.getAttribute && chart.getAttribute("data-sn-chart") != null) {
      chart.innerHTML = renderSvg(series, { window: SN.window, mode: SN.mode });
    } else {
      const box = host.querySelector(".sn-chart-host");
      if (box) box.innerHTML = renderSvg(series, { window: SN.window, mode: SN.mode });
      else host.innerHTML = '<div class="sn-chart-host" data-sn-chart>' + renderSvg(series, { window: SN.window, mode: SN.mode }) + "</div>";
    }
  }

  function wireControls(root, onSelect) {
    if (!root || root._snWired) return;
    root._snWired = true;
    root.addEventListener("click", function (ev) {
      const winBtn =
        ev.target && ev.target.closest ? ev.target.closest("[data-sn-window]") : null;
      if (winBtn && root.contains(winBtn)) {
        SN.window = winBtn.getAttribute("data-sn-window") || "y5";
        root.querySelectorAll("[data-sn-window]").forEach(function (b) {
          b.classList.toggle("active", b.getAttribute("data-sn-window") === SN.window);
        });
        const sel = root.querySelector("[data-sn-select]");
        paintHost(root, sel ? sel.value : null);
        return;
      }
      const modeBtn =
        ev.target && ev.target.closest ? ev.target.closest("[data-sn-mode]") : null;
      if (modeBtn && root.contains(modeBtn)) {
        SN.mode = modeBtn.getAttribute("data-sn-mode") || "mean";
        root.querySelectorAll("[data-sn-mode]").forEach(function (b) {
          b.classList.toggle("active", b.getAttribute("data-sn-mode") === SN.mode);
        });
        const sel = root.querySelector("[data-sn-select]");
        paintHost(root, sel ? sel.value : null);
      }
    });
    root.addEventListener("change", function (ev) {
      const sel = ev.target && ev.target.closest ? ev.target.closest("[data-sn-select]") : null;
      if (!sel || !root.contains(sel)) return;
      paintHost(root, sel.value);
      if (typeof onSelect === "function") onSelect(sel.value);
    });
  }

  function favoritesTable(rows, title) {
    const body = (rows || [])
      .map(function (r) {
        return (
          '<tr data-sn-id="' +
          escapeHtml(r.id) +
          '"><td>' +
          escapeHtml(r.id) +
          "</td><td>" +
          escapeHtml(r.title || "") +
          "</td><td>" +
          escapeHtml(r.kind || "") +
          '</td><td class="num">' +
          escapeHtml(fmtWin(r.win)) +
          '</td><td class="num">' +
          escapeHtml(fmt(r.mean, 1) + "%") +
          '</td><td class="num">' +
          escapeHtml(String(r.n != null ? r.n : "—")) +
          "</td></tr>"
        );
      })
      .join("");
    return (
      '<div class="sn-fav-wrap"><table class="sn-fav" aria-label="' +
      escapeHtml(title || "Фавориты") +
      '"><thead><tr><th>Код</th><th>Название</th><th>Тип</th><th>Win %</th><th>Mean %</th><th>Лет</th></tr></thead><tbody>' +
      (body || '<tr><td colspan="6">Нет фаворитов с Win ≥ порога</td></tr>') +
      "</tbody></table></div>"
    );
  }

  function mountSectorBoard() {
    const host = document.getElementById("snSectorBoard");
    if (!host) return;
    const p = pack();
    if (!p || !p.ok) {
      host.innerHTML =
        '<p class="hint">Нет данных сезонности секторов. Пересоберите дашборд.</p>';
      return;
    }
    const ids = p.sectors || [];
    const selected = ids[0] || "IMOEX";
    const nextRows = (p.favorites_next || []).filter(function (r) {
      return r.kind === "sector" || r.kind === "index";
    });
    const currRows = (p.favorites_curr || []).filter(function (r) {
      return r.kind === "sector" || r.kind === "index";
    });
    host.innerHTML =
      '<div class="sn-board">' +
      '<div class="sn-head"><h3>Сезонность секторов (StockCharts)</h3></div>' +
      controlsHtml("sector", selected, ids) +
      '<div class="sn-chart-host" data-sn-chart></div>' +
      "<h4>Топ-сектора · текущий месяц (" +
      escapeHtml(p.current_label || "") +
      ")</h4>" +
      favoritesTable(currRows.slice(0, 6), "Топ текущего") +
      "<h4>Топ-сектора · следующий месяц (" +
      escapeHtml(p.next_label || "") +
      ")</h4>" +
      favoritesTable(nextRows.slice(0, 6), "Топ следующего") +
      "</div>";
    wireControls(host, null);
    paintHost(host, selected);

    host.querySelectorAll("tr[data-sn-id]").forEach(function (tr) {
      tr.addEventListener("click", function () {
        const id = tr.getAttribute("data-sn-id");
        const sel = host.querySelector("[data-sn-select]");
        if (sel) {
          sel.value = id;
          paintHost(host, id);
        }
      });
    });
  }

  function selectSector(id) {
    const host = document.getElementById("snSectorBoard");
    if (!host) return;
    const sel = host.querySelector("[data-sn-select]");
    if (sel && id) {
      sel.value = id;
      paintHost(host, id);
      host.scrollIntoView({ behavior: "smooth", block: "nearest" });
    }
  }

  function mountPsHost(ticker) {
    const host = document.getElementById("snPsBoard");
    if (!host) return;
    const p = pack();
    if (!p || !p.ok) {
      host.innerHTML = '<p class="hint">Нет сезонности.</p>';
      return;
    }
    const ids = p.equities || [];
    const selected = ticker && ids.indexOf(ticker) >= 0 ? ticker : ids[0];
    if (!host.dataset.mounted) {
      host.dataset.mounted = "1";
      host.innerHTML =
        '<div class="sn-board">' +
        '<div class="sn-head"><h3>Сезонность акции</h3></div>' +
        controlsHtml("ps", selected, ids) +
        '<div class="sn-chart-host" data-sn-chart></div>' +
        "</div>";
      wireControls(host, null);
    } else {
      const sel = host.querySelector("[data-sn-select]");
      if (sel && selected) sel.value = selected;
    }
    paintHost(host, selected);
  }

  function cellHtml(ticker) {
    const p = pack();
    const row = p && p.screener ? p.screener[ticker] : null;
    if (!row) return '<span class="sn-cell sn-na" title="нет истории">—</span>';
    const c = row.curr_win;
    const n = row.next_win;
    const cCls = c == null ? "sn-na" : Number(c) >= 65 ? "sn-up" : Number(c) < 45 ? "sn-down" : "";
    const nCls = n == null ? "sn-na" : Number(n) >= 65 ? "sn-up" : Number(n) < 45 ? "sn-down" : "";
    return (
      '<button type="button" class="sn-cell" data-sn-ps="' +
      escapeHtml(ticker) +
      '" title="Сезонность: тек / след мес (Win %). Клик — гистограмма">' +
      '<span class="' +
      cCls +
      '">' +
      escapeHtml(fmtWin(c)) +
      "</span>" +
      " / " +
      '<span class="' +
      nCls +
      '">' +
      escapeHtml(fmtWin(n)) +
      "</span>" +
      (row.thin ? ' <span class="sn-thin">thin</span>' : "") +
      "</button>"
    );
  }

  function renderAlmanac() {
    const table = document.getElementById("almanacSeasonTable");
    const hint = document.getElementById("almanacSeasonHint");
    if (!table) return;
    const p = pack();
    if (hint) {
      hint.textContent = p && p.ok
        ? `Срез ${p.as_of || "—"} · следующий месяц ${p.next_label || ""} · Win Rate ≥ ${p.win_favorite || 65}%`
        : "Нет данных сезонности.";
    }
    if (!p || !p.ok) {
      table.innerHTML =
        "<thead><tr><th>Код</th><th>Название</th><th>Тип</th><th>Win %</th><th>Mean %</th><th>Лет</th></tr></thead>" +
        "<tbody><tr><td colspan=\"6\">Нет данных</td></tr></tbody>";
      return;
    }
    const rows = p.favorites_next || [];
    table.innerHTML =
      "<thead><tr><th>Код</th><th>Название</th><th>Тип</th><th>Win %</th><th>Mean %</th><th>Лет</th></tr></thead><tbody>" +
      (rows
        .map(function (r) {
          return (
            '<tr data-sn-id="' +
            escapeHtml(r.id) +
            '"><td><strong>' +
            escapeHtml(r.id) +
            "</strong></td><td>" +
            escapeHtml(r.title || "") +
            "</td><td>" +
            escapeHtml(r.kind || "") +
            '</td><td class="num">' +
            escapeHtml(fmtWin(r.win)) +
            '</td><td class="num">' +
            escapeHtml(fmt(r.mean, 1) + "%") +
            '</td><td class="num">' +
            escapeHtml(String(r.n != null ? r.n : "—")) +
            "</td></tr>"
          );
        })
        .join("") ||
        '<tr><td colspan="6">Нет фаворитов с Win ≥ порога</td></tr>') +
      "</tbody>";
    if (!table._snWired) {
      table._snWired = true;
      table.addEventListener("click", function (ev) {
        const tr =
          ev.target && ev.target.closest ? ev.target.closest("[data-sn-id]") : null;
        if (!tr || !table.contains(tr)) return;
        const id = tr.getAttribute("data-sn-id");
        const it = item(id);
        if (it && it.kind === "equity" && typeof global.openCandlesTicker === "function") {
          global.openCandlesTicker(id);
        } else if (typeof global.openTabByName === "function") {
          global.openTabByName("fractions");
          setTimeout(function () {
            selectSector(id);
          }, 50);
        }
      });
    }
  }

  function markdownSection() {
    const p = pack();
    const lines = [];
    lines.push("## Сезонные фавориты на следующий месяц");
    lines.push("");
    if (!p || !p.ok) {
      lines.push("Нет данных сезонности.");
      lines.push("");
      return lines;
    }
    lines.push(
      `Срез ${p.as_of || "—"} · месяц ${p.next_label || ""} · порог Win Rate ≥ ${p.win_favorite || 65}%`
    );
    lines.push("");
    lines.push("| Код | Название | Тип | Win % | Mean % | Лет |");
    lines.push("|---|---|---|---:|---:|---:|");
    (p.favorites_next || []).forEach(function (r) {
      lines.push(
        `| ${r.id || ""} | ${r.title || ""} | ${r.kind || ""} | ${r.win != null ? Number(r.win).toFixed(0) : ""} | ${r.mean != null ? Number(r.mean).toFixed(1) : ""} | ${r.n != null ? r.n : ""} |`
      );
    });
    lines.push("");
    return lines;
  }

  function mountAll() {
    mountSectorBoard();
    mountPsHost(null);
    renderAlmanac();
  }

  SN.renderSvg = renderSvg;
  SN.cellHtml = cellHtml;
  SN.mountSectorBoard = mountSectorBoard;
  SN.mountPsHost = mountPsHost;
  SN.selectSector = selectSector;
  SN.renderAlmanac = renderAlmanac;
  SN.markdownSection = markdownSection;
  SN.mountAll = mountAll;
  SN.paint = paintHost;
  global.Seasonality = SN;

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", mountAll);
  } else {
    mountAll();
  }
})(typeof window !== "undefined" ? window : globalThis);
