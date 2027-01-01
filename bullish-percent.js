(() => {
  function pageData() {
    return (
      (typeof DATA !== "undefined" && DATA) ||
      (typeof window !== "undefined" && window.DATA) ||
      null
    );
  }

  function escapeHtml(s) {
    return String(s == null ? "" : s)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function fmtNum(v, d) {
    if (v == null || v === "" || Number.isNaN(Number(v))) return "—";
    return Number(v).toFixed(d == null ? 2 : d);
  }

  function renderGuide(block) {
    if (!block || (!block.look && !block.bias && !block.avoid)) return "";
    return (
      '<div class="bp-guide">' +
      '<div class="bp-guide-row"><span class="k">Что смотреть</span><span>' +
      escapeHtml(block.look || "—") +
      "</span></div>" +
      '<div class="bp-guide-row bp-guide-bias"><span class="k">Куда смотреть</span><span>' +
      escapeHtml(block.bias || "—") +
      "</span></div>" +
      '<div class="bp-guide-row bp-guide-avoid"><span class="k">Чего не делать</span><span>' +
      escapeHtml(block.avoid || "—") +
      "</span></div>" +
      "</div>"
    );
  }

  function renderMemo(block) {
    const guide = renderGuide(block);
    if (!guide) return "";
    return (
      '<details class="bp-howto">' +
      "<summary>? Памятка</summary>" +
      guide +
      "</details>"
    );
  }

  function sparkSvg(values) {
    if (!values || !values.length) return "";
    const w = 120;
    const h = 36;
    const nums = values.filter(function (v) {
      return v != null;
    });
    if (!nums.length) return "";
    const lo = Math.min.apply(null, nums);
    const hi = Math.max.apply(null, nums);
    const span = hi - lo || 1;
    const pts = [];
    for (let i = 0; i < values.length; i++) {
      const v = values[i];
      if (v == null) continue;
      const x = (i / Math.max(values.length - 1, 1)) * (w - 2) + 1;
      const y = h - 2 - ((v - lo) / span) * (h - 4);
      pts.push(x.toFixed(1) + "," + y.toFixed(1));
    }
    return (
      '<svg class="bp-spark" viewBox="0 0 ' +
      w +
      " " +
      h +
      '" width="' +
      w +
      '" height="' +
      h +
      '"><polyline fill="none" stroke="#111" stroke-width="1.4" points="' +
      pts.join(" ") +
      '"/></svg>'
    );
  }

  function renderTable(rows) {
    if (!rows || !rows.length) return '<p class="hint">Нет групп BPI.</p>';
    return (
      '<div class="bp-table-wrap"><table class="bp-table"><thead><tr>' +
      "<th>Группа</th><th>BPI %</th><th>Buy/N</th><th>Режим P&amp;F</th><th>Спарк</th>" +
      "</tr></thead><tbody>" +
      rows
        .map(function (r) {
          const id = r.id || "";
          return (
            '<tr class="bp-snap-row" data-band="' +
            escapeHtml(r.band || "na") +
            '" data-bp-focus="' +
            escapeHtml(id) +
            '" tabindex="0" title="Фокус · цена над BPI · ' +
            escapeHtml(id) +
            '">' +
            "<td><strong>" +
            escapeHtml(id) +
            "</strong> · " +
            escapeHtml(r.title || "") +
            "</td>" +
            '<td class="num bp-pct">' +
            fmtNum(r.bpi, 1) +
            "%</td>" +
            '<td class="num">' +
            escapeHtml(String(r.n_buy != null ? r.n_buy : "—")) +
            "/" +
            escapeHtml(String(r.n_used != null ? r.n_used : "—")) +
            "</td>" +
            "<td>" +
            escapeHtml(r.regime_title || "—") +
            "</td>" +
            "<td>" +
            sparkSvg(r.spark) +
            "</td></tr>"
          );
        })
        .join("") +
      "</tbody></table></div>"
    );
  }

  function sliceSeries(series, i0, i1) {
    return {
      dates: series.dates.slice(i0, i1),
      price: series.price.slice(i0, i1),
      bpi: series.bpi.slice(i0, i1),
      sma20: (series.sma20 || []).slice(i0, i1),
      sma50: (series.sma50 || []).slice(i0, i1),
    };
  }

  function poly(vals, xm, ym) {
    var pts = [];
    var out = "";
    for (var i = 0; i < vals.length; i++) {
      if (vals[i] == null) {
        if (pts.length) {
          out += '<polyline points="' + pts.join(" ") + '" fill="none" stroke="STRK" stroke-width="WD"/>';
          pts = [];
        }
        continue;
      }
      pts.push(xm(i).toFixed(1) + "," + ym(Number(vals[i])).toFixed(1));
    }
    if (pts.length) {
      out += '<polyline points="' + pts.join(" ") + '" fill="none" stroke="STRK" stroke-width="WD"/>';
    }
    return out;
  }

  function drawDualFromSeries(series, meta) {
    meta = meta || {};
    var dates = series.dates || [];
    var price = series.price || [];
    var bpi = series.bpi || [];
    var n = dates.length;
    if (!n) return '<p class="hint">Нет ряда для окна.</p>';
    var w = 720;
    var h = meta.compact ? 260 : 340;
    var padL = 52;
    var padR = 58;
    var padT = 36;
    var padB = 20;
    var gap = 8;
    var x0 = padL;
    var x1 = w - padR;
    var topH = Math.floor((h - padT - padB - gap) * 0.55);
    var ty0 = padT;
    var ty1 = padT + topH;
    var by0 = ty1 + gap;
    var by1 = h - padB;

    function xm(i) {
      return x0 + ((x1 - x0) * i) / Math.max(n - 1, 1);
    }
    function yScale(vals, yTop, yBot, extras) {
      var nums = vals.filter(function (v) {
        return v != null;
      }).map(Number);
      if (extras) nums = nums.concat(extras);
      if (!nums.length) nums = [0, 1];
      var lo = Math.min.apply(null, nums);
      var hi = Math.max.apply(null, nums);
      if (hi <= lo) hi = lo + 1;
      var pad = (hi - lo) * 0.08;
      lo -= pad;
      hi += pad;
      return function (v) {
        return yBot - ((yBot - yTop) * (v - lo)) / (hi - lo);
      };
    }
    var pym = yScale(price, ty0, ty1);
    var bym = yScale(bpi, by0, by1, [30, 50, 70]);
    var title = meta.title || "";
    var proxy = meta.proxy || "цена";
    var asOf = dates[dates.length - 1] || "";
    var parts = [];
    parts.push(
      '<svg viewBox="0 0 ' +
        w +
        " " +
        h +
        '" class="bp-svg bp-dual" role="img"><text x="' +
        padL +
        '" y="14" class="bp-title">' +
        escapeHtml(title) +
        '</text><text x="' +
        padL +
        '" y="28" class="bp-sub">сверху ' +
        escapeHtml(proxy) +
        " · снизу BPI · окно " +
        escapeHtml((dates[0] || "").slice(0, 7)) +
        "→" +
        escapeHtml((dates[n - 1] || "").slice(0, 7)) +
        '</text><text x="' +
        (w - padR) +
        '" y="14" text-anchor="end" class="bp-asof">срез ' +
        escapeHtml(asOf) +
        "</text>"
    );
    parts.push(
      '<rect x="' +
        x0 +
        '" y="' +
        ty0 +
        '" width="' +
        (x1 - x0) +
        '" height="' +
        (ty1 - ty0) +
        '" fill="#fbf8f0" stroke="#d0c6b0"/>'
    );
    parts.push(
      '<rect x="' +
        x0 +
        '" y="' +
        by0 +
        '" width="' +
        (x1 - x0) +
        '" height="' +
        (by1 - by0) +
        '" fill="#fbf8f0" stroke="#d0c6b0"/>'
    );
    parts.push(
      poly(price, xm, pym)
        .replace(/STRK/g, "#111")
        .replace(/WD/g, "1.6")
    );
    var lastPx = null;
    for (var pi = price.length - 1; pi >= 0; pi--) {
      if (price[pi] != null) {
        lastPx = Number(price[pi]);
        break;
      }
    }
    if (lastPx != null) {
      var yy = pym(lastPx);
      parts.push(
        '<rect x="' +
          (x1 + 2) +
          '" y="' +
          (yy - 9) +
          '" width="54" height="16" fill="#111" rx="2"/><text x="' +
          (x1 + 29) +
          '" y="' +
          (yy + 3) +
          '" text-anchor="middle" class="bp-last">' +
          fmtNum(lastPx) +
          "</text>"
      );
    }
    [
      [70, "#c62828"],
      [50, "#6a1b9a"],
      [30, "#2e7d32"],
    ].forEach(function (row) {
      var yy2 = bym(row[0]);
      parts.push(
        '<line x1="' +
          x0 +
          '" y1="' +
          yy2 +
          '" x2="' +
          x1 +
          '" y2="' +
          yy2 +
          '" stroke="' +
          row[1] +
          '" stroke-width="1.1" stroke-dasharray="4 3"/>'
      );
    });
    parts.push(
      poly(bpi, xm, bym)
        .replace(/STRK/g, "#111")
        .replace(/WD/g, "1.7")
    );
    if (series.sma20 && series.sma20.length) {
      parts.push(
        poly(series.sma20, xm, bym)
          .replace(/STRK/g, "#1565c0")
          .replace(/WD/g, "1.1")
      );
    }
    if (series.sma50 && series.sma50.length) {
      parts.push(
        poly(series.sma50, xm, bym)
          .replace(/STRK/g, "#c62828")
          .replace(/WD/g, "1.1")
      );
    }
    var lastB = null;
    for (var bi = bpi.length - 1; bi >= 0; bi--) {
      if (bpi[bi] != null) {
        lastB = Number(bpi[bi]);
        break;
      }
    }
    if (lastB != null) {
      var yb = bym(lastB);
      parts.push(
        '<rect x="' +
          (x1 + 2) +
          '" y="' +
          (yb - 9) +
          '" width="46" height="16" fill="#1565c0" rx="2"/><text x="' +
          (x1 + 25) +
          '" y="' +
          (yb + 3) +
          '" text-anchor="middle" class="bp-last">' +
          fmtNum(lastB, 1) +
          "</text>"
      );
    }
    parts.push(
      '<text x="' +
        x0 +
        '" y="' +
        (h - 4) +
        '" class="bp-axis">' +
        escapeHtml((dates[0] || "").slice(0, 7)) +
        '</text><text x="' +
        x1 +
        '" y="' +
        (h - 4) +
        '" text-anchor="end" class="bp-axis">' +
        escapeHtml((dates[n - 1] || "").slice(0, 7)) +
        "</text></svg>"
    );
    return parts.join("");
  }

  function windowLen(n, preset) {
    if (preset === "all") return n;
    if (preset === "6m") return Math.min(n, 130);
    if (preset === "1y") return Math.min(n, 260);
    return Math.min(n, 260);
  }

  /** Границы ряда, где BPI уже считается (без пустого левого хвоста). */
  function seriesBounds(series) {
    var bpi = series.bpi || [];
    var n = (series.dates || []).length;
    var lo = 0;
    var hi = n;
    while (lo < hi && bpi[lo] == null) lo++;
    while (hi > lo && bpi[hi - 1] == null) hi--;
    if (lo >= hi) return { lo: 0, hi: n };
    return { lo: lo, hi: hi };
  }

  function mountSeriesLupa(host, group, opts) {
    if (!host || !group || !group.series || !group.series.dates) return false;
    opts = opts || {};
    var hubEmbed = !!opts.hubEmbed;
    host.setAttribute("data-series-lupa", "1");
    host.classList.add("svg-lupa-host");
    if (hubEmbed) host.classList.add("svg-lupa-host--hub");
    var series = group.series;
    var bounds = seriesBounds(series);
    var fullN = bounds.hi - bounds.lo;
    var preset = "1y";
    var len = windowLen(fullN, preset);
    var i1 = bounds.hi;
    var i0 = Math.max(bounds.lo, i1 - len);
    var lupaOn = true;

    function paint() {
      var win = sliceSeries(series, i0, i1);
      var svg = drawDualFromSeries(win, {
        title: group.id + " · " + (group.title || "") + " · цена + BPI",
        proxy: group.price_proxy || "цена",
        compact: !!opts.compact,
      });
      var pane = host.querySelector(".bp-lupa-pane");
      if (pane) pane.innerHTML = svg;
      if (window.ChartDrawOverlay && typeof window.ChartDrawOverlay.repaint === "function") {
        window.ChartDrawOverlay.repaint(host);
      }
    }

    host.innerHTML = hubEmbed
      ? '<div class="bp-lupa-pane"></div>'
      : '<div class="svg-lupa-bar">' +
        '<button type="button" class="svg-lupa-toggle active" data-bp-lupa="toggle">🔍 Лупа</button>' +
        '<button type="button" data-bp-preset="6m">6м</button>' +
        '<button type="button" data-bp-preset="1y">1г</button>' +
        '<button type="button" data-bp-preset="all">всё</button>' +
        '<button type="button" data-bp-preset="reset">↺</button>' +
        '<span class="svg-lupa-hint">окно истории · колесо</span></div>' +
        '<div class="bp-lupa-pane"></div>';
    paint();

    if (hubEmbed && window.addEventListener) {
      window.addEventListener("sentiment-hub-period", function (ev) {
        if (!host.isConnected) return;
        var p = ev && ev.detail && ev.detail.period;
        if (p === "reset") p = "1y";
        if (!p) return;
        preset = p;
        len = windowLen(fullN, preset);
        i1 = bounds.hi;
        i0 = Math.max(bounds.lo, i1 - len);
        paint();
      });
    }

    host.onclick = hubEmbed
      ? null
      : function (ev) {
      var btn = ev.target && ev.target.closest ? ev.target.closest("button") : null;
      if (!btn || !host.contains(btn)) return;
      if (btn.getAttribute("data-bp-lupa") === "toggle") {
        lupaOn = !lupaOn;
        btn.classList.toggle("active", lupaOn);
        host.classList.toggle("svg-lupa-on", lupaOn);
        return;
      }
      var p = btn.getAttribute("data-bp-preset");
      if (!p) return;
      if (p === "reset") p = "1y";
      preset = p;
      len = windowLen(fullN, preset);
      i1 = bounds.hi;
      i0 = Math.max(bounds.lo, i1 - len);
      paint();
      lupaOn = true;
      host.classList.add("svg-lupa-on");
      var tg = host.querySelector(".svg-lupa-toggle");
      if (tg) tg.classList.add("active");
    };

    host.setAttribute("data-chart-draw", "bpi:" + (group.id || "MOEX"));
    if (window.ChartDrawOverlay && typeof window.ChartDrawOverlay.attach === "function") {
      window.ChartDrawOverlay.attach(host);
    }

    host.onwheel = hubEmbed
      ? null
      : function (ev) {
      if (!lupaOn && !ev.altKey) return;
      ev.preventDefault();
      var rect = host.getBoundingClientRect();
      var mx = (ev.clientX - rect.left) / Math.max(rect.width, 1);
      var curLen = i1 - i0;
      var nextLen =
        ev.deltaY < 0
          ? Math.max(40, Math.floor(curLen * 0.82))
          : Math.min(fullN, Math.ceil(curLen * 1.22));
      var center = i0 + curLen * mx;
      i0 = Math.round(center - nextLen * mx);
      i1 = i0 + nextLen;
      if (i0 < bounds.lo) {
        i1 += bounds.lo - i0;
        i0 = bounds.lo;
      }
      if (i1 > bounds.hi) {
        i0 -= i1 - bounds.hi;
        i1 = bounds.hi;
      }
      i0 = Math.max(bounds.lo, i0);
      paint();
    };
    return true;
  }

  function renderCard(c) {
    if (!c) return "";
    const div = c.divergence || null;
    return (
      '<article class="bp-card" data-band="' +
      escapeHtml(c.band || "na") +
      '" data-regime="' +
      escapeHtml(c.regime || "") +
      '" data-id="' +
      escapeHtml(c.id || "") +
      '">' +
      "<h3>" +
      escapeHtml(c.id) +
      " · " +
      escapeHtml(c.title || "") +
      ' <span class="bp-pill">' +
      fmtNum(c.bpi, 1) +
      "%</span></h3>" +
      '<p class="bp-card-regime">' +
      escapeHtml(c.regime_title || "—") +
      " · на Buy " +
      escapeHtml(String(c.n_buy)) +
      "/" +
      escapeHtml(String(c.n_used)) +
      (c.price_proxy
        ? " · цена " + escapeHtml(c.price_proxy)
        : "") +
      "</p>" +
      (div
        ? '<p class="bp-div bp-div-' +
          escapeHtml(div.kind || "") +
          '"><strong>' +
          escapeHtml(div.title || "") +
          "</strong> — " +
          escapeHtml(div.text || "") +
          "</p>"
        : "") +
      '<div class="bp-chart-host bp-chart-dual" data-bp-group="' +
      escapeHtml(c.id || "") +
      '"></div>' +
      renderMemo(c) +
      "</article>"
    );
  }

  function renderFocusDual(groups, focusId) {
    const g =
      (groups || []).find(function (x) {
        return x.id === focusId;
      }) ||
      (groups || [])[0];
    if (!g) return '<p class="hint">Нет группы для dual-графика.</p>';
    const opts = (groups || [])
      .map(function (x) {
        return (
          '<option value="' +
          escapeHtml(x.id) +
          '"' +
          (x.id === g.id ? " selected" : "") +
          ">" +
          escapeHtml(x.id + " · " + (x.title || "")) +
          (x.divergence ? " ★" : "") +
          "</option>"
        );
      })
      .join("");
    const div = g.divergence;
    return (
      '<div class="bp-focus">' +
      '<div class="bp-focus-bar">' +
      "<label>Цена + BPI (дивергенции) " +
      '<select id="bpFocusSel">' +
      opts +
      "</select></label>" +
      (div
        ? '<span class="bp-div-tag bp-div-' +
          escapeHtml(div.kind) +
          '">' +
          escapeHtml(div.title) +
          "</span>"
        : '<span class="bp-div-tag bp-div-none">дивергенции на окне нет</span>') +
      "</div>" +
      (div
        ? '<p class="bp-div bp-div-' +
          escapeHtml(div.kind) +
          '">' +
          escapeHtml(div.text) +
          "</p>"
        : "") +
      '<div class="bp-chart-host bp-chart-dual bp-chart-focus" data-bp-group="' +
      escapeHtml(g.id || "") +
      '"></div>' +
      "</div>"
    );
  }

  function wireBpLupas(root, groups) {
    var map = {};
    (groups || []).forEach(function (g) {
      map[g.id] = g;
    });
    root.querySelectorAll("[data-bp-group]").forEach(function (host) {
      var id = host.getAttribute("data-bp-group");
      var g = map[id];
      if (!g) return;
      var inHub = !!(root.closest && root.closest("#isSentimentHub"));
      var ok = mountSeriesLupa(host, g, {
        compact: !host.classList.contains("bp-chart-focus"),
        hubEmbed: inHub,
      });
      if (!ok && (g.svg_dual || g.svg)) host.innerHTML = g.svg_dual || g.svg;
    });
  }

  function mount() {
    // Встраиваем во вкладку 13 (#isBpiHost) и в док свечей.
    const root =
      document.getElementById("isBpiHost") || document.getElementById("bpRoot");
    if (!root) return;
    const data = (pageData() && pageData().bullishPercent) || null;
    if (!data) {
      root.innerHTML =
        '<p class="hint">Нет данных BPI. Пересоберите дашборд.</p>';
      return;
    }
    const v = data.verdict || {};
    const market = data.market || {};
    const rules = (data.reading_rules || [])
      .map(function (r) {
        return "<li>" + escapeHtml(r) + "</li>";
      })
      .join("");
    const tableRows = []
      .concat(market.id ? [market] : [])
      .concat(data.tiers || [])
      .concat(data.sectors || []);
    const groups = data.groups || tableRows;
    const focusDefault =
      (v.divergences && v.divergences[0] && v.divergences[0].id) ||
      (market && market.id) ||
      "MOEX";

    function bindFocus() {
      const sel = document.getElementById("bpFocusSel");
      const host = document.getElementById("bpFocusHost");
      if (!sel || !host) return;
      sel.onchange = function () {
        host.innerHTML = renderFocusDual(groups, sel.value);
        wireBpLupas(host, groups);
        bindFocus();
      };
    }

    const nCharts =
      (market && market.id ? 1 : 0) +
      (data.tiers || []).length +
      (data.sectors || []).length;

    root.innerHTML =
      '<div class="bp-verdict" data-code="' +
      escapeHtml(v.code || "mixed") +
      '">' +
      '<div class="bp-verdict-code">Bullish Percent · цена + BPI · дивергенции</div>' +
      "<h3>" +
      escapeHtml(v.title || "—") +
      "</h3>" +
      "<p>" +
      escapeHtml(v.text || "") +
      "</p>" +
      (v.now_do
        ? '<p class="bp-now-do"><strong>Что делать:</strong> ' +
          escapeHtml(v.now_do) +
          "</p>"
        : "") +
      "</div>" +
      '<div class="bp-meta-bar">' +
      "<span>Срез: <b>" +
      escapeHtml(data.as_of || "—") +
      "</b></span>" +
      "<span>" +
      escapeHtml(data.source || "") +
      "</span>" +
      "<span>двойной график · MOEX A/D — блок выше BPI</span>" +
      "</div>" +
      '<details class="bp-howto bp-howto--top">' +
      "<summary>? Памятка</summary>" +
      '<p class="bp-howto-body"><strong>Как читать:</strong> сверху цена индекса сектора, снизу BPI. Ищи расхождение вершин/донышек. &gt;50% за быков, &lt;50% за медведей; 30%/70% — крайности.</p>' +
      (v.avoid
        ? '<p class="bp-avoid"><strong>Чего не делать:</strong> ' +
          escapeHtml(v.avoid) +
          "</p>"
        : "") +
      '<ol class="bp-rules">' +
      rules +
      "</ol>" +
      "</details>" +
      '<h4 class="bp-subhead" id="bpFocusAnchor">Фокус · цена над BPI</h4>' +
      '<div id="bpFocusHost">' +
      renderFocusDual(groups, focusDefault) +
      "</div>" +
      '<h4 class="bp-subhead">Сводка по группам</h4>' +
      renderTable(tableRows) +
      '<div class="bp-gallery-bar">' +
      '<button type="button" class="bp-gallery-btn" id="bpGalleryToggle" aria-expanded="true">' +
      "Скрыть графики BPI" +
      "</button>" +
      "</div>" +
      '<div class="bp-gallery-panel" id="bpGalleryPanel">' +
      '<h4 class="bp-subhead">Рынок терминала</h4>' +
      renderCard(market) +
      '<h4 class="bp-subhead">Эшелоны</h4>' +
      '<div class="bp-grid">' +
      (data.tiers || [])
        .map(renderCard)
        .join("") +
      "</div>" +
      '<h4 class="bp-subhead">Сектора МОЕХ</h4>' +
      '<div class="bp-grid">' +
      (data.sectors || [])
        .map(renderCard)
        .join("") +
      "</div>" +
      "</div>" +
      '<p class="bp-disclaimer">' +
      escapeHtml(data.disclaimer || "Не является ИИР.") +
      "</p>";
    bindFocus();

    function focusGroup(id) {
      if (!id) return;
      const host = document.getElementById("bpFocusHost");
      const sel = document.getElementById("bpFocusSel");
      if (host) {
        host.innerHTML = renderFocusDual(groups, id);
        wireBpLupas(host, groups);
        bindFocus();
      }
      if (sel) sel.value = id;
      const anchor = document.getElementById("bpFocusAnchor") || host;
      if (anchor) anchor.scrollIntoView({ behavior: "smooth", block: "start" });
    }

    if (!root._bpNavWired) {
      root._bpNavWired = true;
      root.addEventListener("click", function (ev) {
        const galBtn =
          ev.target && ev.target.closest
            ? ev.target.closest("#bpGalleryToggle")
            : null;
        if (galBtn && root.contains(galBtn)) {
          const panel = document.getElementById("bpGalleryPanel");
          if (!panel) return;
          const open = panel.hasAttribute("hidden");
          if (open) {
            panel.removeAttribute("hidden");
            galBtn.setAttribute("aria-expanded", "true");
            galBtn.textContent = "Скрыть графики BPI";
            wireBpLupas(panel, groups);
          } else {
            panel.setAttribute("hidden", "");
            galBtn.setAttribute("aria-expanded", "false");
            galBtn.textContent = "Показать все " + nCharts + " графиков BPI";
          }
          return;
        }
        const row =
          ev.target && ev.target.closest
            ? ev.target.closest("[data-bp-focus]")
            : null;
        if (row && root.contains(row)) {
          focusGroup(row.getAttribute("data-bp-focus"));
        }
      });
      root.addEventListener("keydown", function (ev) {
        if (ev.key !== "Enter" && ev.key !== " ") return;
        const row =
          ev.target && ev.target.closest
            ? ev.target.closest("[data-bp-focus]")
            : null;
        if (!row || !root.contains(row)) return;
        ev.preventDefault();
        focusGroup(row.getAttribute("data-bp-focus"));
      });
    }

    window.BullishPercent.focusGroup = focusGroup;
    window.BullishPercent._focus = focusGroup;
    // Series-lupa сама рисует панель; SvgLupa.scan здесь даёт вторую полоску.
    wireBpLupas(root, groups);
    const gallery = document.getElementById("bpGalleryPanel");
    if (gallery) wireBpLupas(gallery, groups);
  }

  window.BullishPercent = {
    mount: mount,
    focusGroup: function (id) {
      if (window.BullishPercent._focus) window.BullishPercent._focus(id);
    },
  };

  function bootIfVisible() {
    const tab = document.getElementById("tab-sentiment");
    if (tab && tab.classList.contains("active")) mount();
  }
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", bootIfVisible);
  } else {
    bootIfVisible();
  }
})();
