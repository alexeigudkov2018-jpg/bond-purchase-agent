/* IMOEX + PCR(10) · pcr10 из данных без пересчёта; прокси — пунктир */
(function (global) {
  "use strict";

  var Y_PCR_MIN = 0.4;
  var Y_PCR_MAX = 1.8;
  var CLAMP_VIS = 1.8;

  function esc(s) {
    return String(s == null ? "" : s)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;");
  }

  function pcr10Of(row) {
    if (!row) return null;
    if (row.pcr10 != null && row.pcr10 !== "") return Number(row.pcr10);
    if (row.pcr != null && row.pcr !== "") return Number(row.pcr);
    return null;
  }

  function isProxyRow(row) {
    if (!row) return true;
    if (row.is_proxy === true || row.is_proxy === "true") return true;
    if (row.is_proxy === false || row.is_proxy === "false") return false;
    return row.source === "imoex_candle_proxy";
  }

  function parseCsv(text) {
    var lines = String(text || "")
      .trim()
      .split(/\r?\n/);
    if (lines.length < 2) return [];
    var head = lines[0].split(",").map(function (h) {
      return h.trim();
    });
    var out = [];
    for (var i = 1; i < lines.length; i++) {
      var cols = lines[i].split(",");
      if (!cols[0]) continue;
      var o = {};
      head.forEach(function (k, j) {
        o[k] = cols[j] != null ? cols[j].trim() : "";
      });
      out.push(normalizeRow(o));
    }
    return out;
  }

  function normalizeRow(r) {
    return {
      date: (r.date || "").slice(0, 10),
      imoex: r.close_imoex != null ? Number(r.close_imoex) : Number(r.imoex),
      pcr10: pcr10Of(r),
      is_proxy: isProxyRow(r),
      put_vol: Number(r.put_vol) || 0,
      call_vol: Number(r.call_vol) || 0,
      high: r.high != null ? Number(r.high) : undefined,
      low: r.low != null ? Number(r.low) : undefined,
    };
  }

  function demoRows() {
    var rows = [];
    var price = 2800;
    var d0 = new Date();
    d0.setMonth(d0.getMonth() - 12);
    for (var i = 0; i < 260; i++) {
      var d = new Date(d0.getTime());
      d.setDate(d.getDate() + i);
      if (d.getDay() === 0 || d.getDay() === 6) continue;
      var ds = d.toISOString().slice(0, 10);
      var noise = Math.sin(i / 12) * 80 + (Math.random() - 0.5) * 40;
      price = Math.max(1800, price + noise * 0.15);
      var proxy = i !== 45;
      var pcr = proxy
        ? 0.95 + Math.sin(i / 18) * 0.12
        : 1.05 + Math.sin(i / 9) * 0.18;
      if (i === 5) pcr = 2.4;
      rows.push({
        date: ds,
        imoex: Math.round(price),
        pcr10: Math.round(pcr * 1000) / 1000,
        is_proxy: proxy,
        put_vol: proxy ? 0 : 40 + (i % 7) * 5,
        call_vol: proxy ? 0 : 35 + (i % 5) * 4,
      });
    }
    return rows;
  }

  function mount(host, options) {
    if (!host) return null;
    options = options || {};
    var rows = (options.rows || [])
      .map(normalizeRow)
      .filter(function (r) {
        return r.date && r.imoex != null && !Number.isNaN(r.imoex);
      })
      .sort(function (a, b) {
        return a.date < b.date ? -1 : a.date > b.date ? 1 : 0;
      });
    if (!rows.length) rows = demoRows();

    var state = {
      rows: rows,
      period: "1y",
      mode: "osc",
      pcrYMode: "fit",
      tool: "cursor",
      trendA: null,
      drawings: [],
      hover: null,
      range: { i0: 0, i1: rows.length - 1 },
    };

    host.innerHTML =
      '<div class="pcr-w">' +
      '<div class="pcr-w-hud" data-hud></div>' +
      '<div class="pcr-w-toolbar">' +
      '<span class="pcr-w-lbl">Период</span>' +
      '<button type="button" data-per="6m">6м</button>' +
      '<button type="button" data-per="1y" class="active">1г</button>' +
      '<button type="button" data-per="all">Всё</button>' +
      '<span class="pcr-w-sep">|</span>' +
      '<button type="button" data-mode="osc" class="active">Линия PCR</button>' +
      '<button type="button" data-mode="hist">Гистограмма PCR</button>' +
      '<button type="button" data-mode="vol">Объёмы Put/Call</button>' +
      '<span class="pcr-w-sep">|</span>' +
      '<button type="button" data-pcry="fit" class="active">Масштаб: движение</button>' +
      '<button type="button" data-pcry="fixed">Масштаб: 0.4–1.8</button>' +
      '<span class="pcr-w-sep">|</span>' +
      '<button type="button" data-tool="cursor" class="active">Курсор</button>' +
      '<button type="button" data-tool="vline">Вертикаль</button>' +
      '<button type="button" data-tool="hline">Уровень</button>' +
      '<button type="button" data-tool="trend">Тренд</button>' +
      '<button type="button" data-act="undo">Отмена</button>' +
      '<button type="button" data-act="clear">Очистить</button>' +
      "</div>" +
      '<div class="pcr-w-stage"><canvas data-cv></canvas><div class="pcr-w-tip" hidden data-tip></div></div>' +
      '<p class="hint pcr-w-cap" data-cap></p>' +
      (options.showCsvLoad
        ? '<label class="pcr-w-file">CSV <input type="file" accept=".csv,text/csv" data-file></label>'
        : "") +
      "</div>";

    var canvas = host.querySelector("[data-cv]");
    var hud = host.querySelector("[data-hud]");
    var tip = host.querySelector("[data-tip]");
    var capEl = host.querySelector("[data-cap]");
    var ctx = canvas.getContext("2d");
    var PANE_SPLIT = 0.58;
    var fixedLayoutSize = null;

    function paneMetrics(h, padL, padR, padT, padB) {
      var split = Math.floor(h * PANE_SPLIT);
      return {
        split: split,
        priceTop: padT,
        priceBot: split - 20,
        pcrTop: split + 6,
        pcrBot: h - padB,
      };
    }

    function pcrScaleForData(data) {
      if (state.pcrYMode === "fixed") {
        return { lo: Y_PCR_MIN, hi: Y_PCR_MAX, fixed: true };
      }
      var vals = [];
      data.forEach(function (r) {
        var v = pcr10Of(r);
        if (v != null && !Number.isNaN(v)) vals.push(v);
      });
      if (!vals.length) return { lo: Y_PCR_MIN, hi: Y_PCR_MAX, fixed: true };
      var lo = Math.min.apply(null, vals);
      var hi = Math.max.apply(null, vals);
      if (hi - lo < 0.1) {
        var mid = (hi + lo) / 2;
        lo = mid - 0.05;
        hi = mid + 0.05;
      }
      var pad = (hi - lo) * 0.18 || 0.02;
      lo = Math.max(Y_PCR_MIN, lo - pad);
      hi = Math.min(Y_PCR_MAX, hi + pad);
      return { lo: lo, hi: hi, fixed: false };
    }

    function yPcrVal(v, pcrTop, pcrBot, sc) {
      var c = Math.max(sc.lo, Math.min(sc.hi, v));
      return pcrBot - ((c - sc.lo) / (sc.hi - sc.lo || 1)) * (pcrBot - pcrTop);
    }

    function mixVolumeDayCount(data) {
      var n = 0;
      for (var i = 0; i < data.length; i++) {
        if ((data[i].put_vol || 0) + (data[i].call_vol || 0) > 0) n++;
      }
      return n;
    }

    function hasMixVolumes(data) {
      return mixVolumeDayCount(data) > 0;
    }

    function volumeHistNote(data) {
      var n = data.length || 0;
      var volDays = mixVolumeDayCount(data);
      if (!volDays) {
        return "Объёмы MIX пока нет в данных — только прокси PCR.";
      }
      return (
        "Объёмы Put (красный) и Call (зелёный) по дням MIX: " +
        volDays +
        " из " +
        n +
        " дн. остальные дни без сделок в выгрузке."
      );
    }

    function sliceRows() {
      var n = state.rows.length;
      var take =
        state.period === "6m" ? 126 : state.period === "1y" ? 252 : n;
      var i0 = Math.max(0, n - take);
      return state.rows.slice(i0);
    }

    var lastBuffer = { w: 0, h: 0 };

    function layout() {
      var rect = canvas.parentElement.getBoundingClientRect();
      var rw = Math.floor(rect.width);
      var rh = Math.floor(rect.height);
      if (!fixedLayoutSize && rw > 200 && rh > 200) {
        fixedLayoutSize = {
          w: Math.max(320, rw),
          h: Math.max(300, rh),
        };
      }
      var w = fixedLayoutSize ? fixedLayoutSize.w : Math.max(320, rw);
      var h = fixedLayoutSize ? fixedLayoutSize.h : Math.max(300, rh || 400);
      var dpr = Math.min(2, global.devicePixelRatio || 1);
      if (w !== lastBuffer.w || h !== lastBuffer.h) {
        lastBuffer.w = w;
        lastBuffer.h = h;
        canvas.width = w * dpr;
        canvas.height = h * dpr;
      }
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      return { w: w, h: h, padL: 52, padR: 44, padT: 8, padB: 22 };
    }

    function yPrice(v, pLo, pHi, yTop, yBot) {
      return yBot - ((v - pLo) / (pHi - pLo || 1)) * (yBot - yTop);
    }

    function updateHud(data) {
      var last = data[data.length - 1];
      if (!last) {
        hud.textContent = "—";
        return;
      }
      var mood =
        last.pcr10 > 1.15
          ? "Страх / Put-перевес"
          : last.pcr10 < 0.85
            ? "Жадность / Call-перевес"
            : "Нейтрально";
      hud.innerHTML =
        "<span><b>IMOEX</b> " +
        esc(Math.round(last.imoex)) +
        "</span>" +
        "<span><b>PCR(10)</b> " +
        esc(last.pcr10 != null ? last.pcr10.toFixed(2) : "—") +
        "</span>" +
        "<span>" +
        esc(mood) +
        "</span>" +
        "<span class='pcr-w-dt'>срез " +
        esc(last.date) +
        (last.is_proxy ? " · прокси" : " · MIX") +
        "</span>";
    }

    function draw() {
      var data = sliceRows();
      state.range.i0 = 0;
      state.range.i1 = data.length - 1;
      updateHud(data);
      var L = layout();
      var w = L.w;
      var h = L.h;
      var panes = paneMetrics(h, L.padL, L.padR, L.padT, L.padB);
      var priceTop = panes.priceTop;
      var priceBot = panes.priceBot;
      var pcrTop = panes.pcrTop;
      var pcrBot = panes.pcrBot;
      var split = panes.split;
      var pcrSc = pcrScaleForData(data);
      var last = data[data.length - 1];
      var lastIm = last ? Math.round(last.imoex) : "—";
      var lastPcr = last && pcr10Of(last) != null ? pcr10Of(last).toFixed(2) : "—";

      function yPcr(v) {
        return yPcrVal(v, pcrTop, pcrBot, pcrSc);
      }

      if (capEl) {
        var histNote =
          state.mode === "vol"
            ? volumeHistNote(data)
            : state.mode === "hist"
              ? "Гистограмма: столбик от 1.0 до PCR(10) по каждому дню."
              : "Пунктир = прокси, сплошная = реальные MIX.";
        capEl.textContent =
          "Верх — IMOEX (цена). Низ — PCR(10), не цена. " +
          histNote +
          " " +
          (state.pcrYMode === "fit"
            ? "Масштаб PCR по периоду; смысл уровней — на цветной шкале выше."
            : "Ось PCR 0.4–1.8.");
      }
      var x0 = L.padL;
      var x1 = w - L.padR;
      var iw = x1 - x0;
      var n = data.length;

      ctx.fillStyle = "#fffefb";
      ctx.fillRect(0, 0, w, h);

      ctx.fillStyle = "rgba(44, 74, 110, 0.07)";
      ctx.fillRect(x0, priceTop, iw, priceBot - priceTop);
      ctx.fillStyle = "rgba(92, 26, 102, 0.06)";
      ctx.fillRect(x0, pcrTop, iw, pcrBot - pcrTop);

      var imVals = data.map(function (r) {
        return r.imoex;
      });
      var pLo = Math.min.apply(null, imVals);
      var pHi = Math.max.apply(null, imVals);
      var pad = (pHi - pLo) * 0.06 || 1;
      pLo -= pad;
      pHi += pad;

      function xAt(i) {
        return x0 + (n <= 1 ? 0 : (i / (n - 1)) * iw);
      }

      ctx.strokeStyle = "#2c4a6e";
      ctx.lineWidth = 1;
      ctx.strokeRect(x0, priceTop, iw, priceBot - priceTop);
      ctx.strokeStyle = "#5c1a66";
      ctx.strokeRect(x0, pcrTop, iw, pcrBot - pcrTop);

      var bandY = split - 6;
      ctx.fillStyle = "#f0e8d8";
      ctx.fillRect(x0, bandY, iw, 18);
      ctx.fillStyle = "#5c5648";
      ctx.font = "10px IBM Plex Sans, sans-serif";
      ctx.textAlign = "center";
      ctx.fillText(
        "↑ IMOEX (цена)  ·  ↓ PCR (путы ÷ коллы — настроение, не цена)",
        x0 + iw / 2,
        bandY + 12
      );
      ctx.textAlign = "left";

      ctx.fillStyle = "#1a2744";
      ctx.font = "bold 12px IBM Plex Sans, sans-serif";
      ctx.fillText("IMOEX · " + lastIm, x0 + 6, priceTop + 14);

      ctx.fillStyle = "#5c1a66";
      ctx.font = "bold 12px IBM Plex Sans, sans-serif";
      ctx.fillText(
        "PCR(10) · " +
          lastPcr +
          (last && isProxyRow(last) ? " · прокси" : " · MIX"),
        x0 + 6,
        pcrTop + 14
      );

      ctx.fillStyle = "#5c5648";
      ctx.font = "10px JetBrains Mono, monospace";
      ctx.textAlign = "right";
      ctx.fillText(pcrSc.hi.toFixed(2), x0 - 4, pcrTop + 10);
      if (1 >= pcrSc.lo && 1 <= pcrSc.hi) {
        ctx.fillText("1,00", x0 - 4, yPcr(1) + 3);
      }
      ctx.fillText(pcrSc.lo.toFixed(2), x0 - 4, pcrBot);
      ctx.textAlign = "left";

      var guides =
        state.pcrYMode === "fixed"
          ? [0.8, 1, 1.2]
          : [pcrSc.lo, 1, pcrSc.hi].filter(function (g, i, a) {
              return g >= pcrSc.lo && g <= pcrSc.hi && a.indexOf(g) === i;
            });
      guides.forEach(function (g) {
        if (g < pcrSc.lo || g > pcrSc.hi) return;
        var gy = yPcr(g);
        ctx.strokeStyle = g === 1 ? "#9a8f7a" : "#d4c4a0";
        ctx.setLineDash(g === 1 ? [4, 4] : []);
        ctx.lineWidth = 1;
        ctx.beginPath();
        ctx.moveTo(x0, gy);
        ctx.lineTo(x1, gy);
        ctx.stroke();
        ctx.setLineDash([]);
        ctx.fillStyle = "#6a5f4a";
        ctx.font = "9px JetBrains Mono, monospace";
        ctx.textAlign = "right";
        ctx.fillText(g.toFixed(2), x1 + 40, gy + 3);
        ctx.textAlign = "left";
      });

      ctx.strokeStyle = "#2c4a6e";
      ctx.lineWidth = 1.6;
      ctx.beginPath();
      data.forEach(function (r, i) {
        var x = xAt(i);
        var y = yPrice(r.imoex, pLo, pHi, priceTop, priceBot);
        if (i === 0) ctx.moveTo(x, y);
        else ctx.lineTo(x, y);
      });
      ctx.stroke();

      function drawPcrSegments() {
        var seg = [];
        var flush = function () {
          if (seg.length < 2) {
            seg = [];
            return;
          }
          var proxy = seg[0].proxy;
          ctx.strokeStyle = proxy ? "#5c1a66" : "#111";
          ctx.lineWidth = proxy ? 2.2 : 2.4;
          ctx.setLineDash(proxy ? [6, 4] : []);
          ctx.beginPath();
          seg.forEach(function (pt, j) {
            if (j === 0) ctx.moveTo(pt.x, pt.y);
            else ctx.lineTo(pt.x, pt.y);
          });
          ctx.stroke();
          ctx.setLineDash([]);
          seg = [];
        };
        data.forEach(function (r, i) {
          var v = pcr10Of(r);
          if (v == null || Number.isNaN(v)) {
            flush();
            return;
          }
          var proxy = isProxyRow(r);
          if (seg.length && seg[0].proxy !== proxy) flush();
          var y = yPcr(v);
          var clipped = v > pcrSc.hi || v < pcrSc.lo;
          if (clipped) y = pcrTop + 2;
          seg.push({ x: xAt(i), y: y, proxy: proxy, clip: clipped, v: v });
          if (seg.length === 1) return;
        });
        flush();
        data.forEach(function (r, i) {
          var v = pcr10Of(r);
          if (v == null || v <= CLAMP_VIS) return;
          ctx.fillStyle = "#8c2f2f";
          ctx.beginPath();
          ctx.arc(xAt(i), pcrTop + 5, 3, 0, Math.PI * 2);
          ctx.fill();
        });
      }

      function drawVolumeHist() {
        var maxV = 1;
        data.forEach(function (r) {
          maxV = Math.max(maxV, r.put_vol || 0, r.call_vol || 0);
        });
        var midY = (pcrTop + pcrBot) / 2;
        var halfH = (pcrBot - pcrTop) * 0.42;
        var volDays = 0;
        data.forEach(function (r, i) {
          var pv = r.put_vol || 0;
          var cv = r.call_vol || 0;
          if (pv + cv <= 0) return;
          volDays++;
          var x = xAt(i);
          var bw = Math.max(4, Math.min(14, (iw / Math.max(n, 1)) * 0.85));
          var ch = Math.max(4, (cv / maxV) * halfH);
          var ph = Math.max(4, (pv / maxV) * halfH);
          ctx.fillStyle = "rgba(27,107,58,0.65)";
          ctx.fillRect(x - bw / 2, midY - ch, bw, ch);
          ctx.fillStyle = "rgba(140,47,47,0.65)";
          ctx.fillRect(x - bw / 2, midY, bw, ph);
        });
        if (!volDays) {
          ctx.fillStyle = "#5c5648";
          ctx.font = "12px IBM Plex Sans, sans-serif";
          ctx.textAlign = "center";
          ctx.fillText(
            "Нет дней с объёмами Put/Call в выбранном периоде",
            x0 + iw / 2,
            midY
          );
          ctx.textAlign = "left";
        } else if (volDays < Math.max(3, Math.ceil(n * 0.05))) {
          ctx.fillStyle = "#5c5648";
          ctx.font = "11px IBM Plex Sans, sans-serif";
          ctx.fillText(
            "Столбики только в дни с MIX-объёмами (" + volDays + " дн.)",
            x0 + 6,
            pcrTop + 28
          );
        }
      }

      function drawPcrBarHist() {
        var y1 = yPcr(1);
        data.forEach(function (r, i) {
          var v = pcr10Of(r);
          if (v == null || Number.isNaN(v)) return;
          var x = xAt(i);
          var bw = Math.max(2, (iw / n) * 0.55);
          var yv = yPcr(v);
          var top = Math.min(yv, y1);
          var barH = Math.max(2, Math.abs(yv - y1));
          ctx.fillStyle =
            v >= 1 ? "rgba(140,47,47,0.5)" : "rgba(27,107,58,0.5)";
          ctx.fillRect(x - bw / 2, top, bw, barH);
          if (isProxyRow(r)) {
            ctx.strokeStyle = "rgba(92,26,102,0.65)";
            ctx.lineWidth = 1;
            ctx.strokeRect(x - bw / 2, top, bw, barH);
          }
        });
      }

      if (state.mode === "vol") {
        drawVolumeHist();
      } else if (state.mode === "hist") {
        drawPcrBarHist();
      } else {
        drawPcrSegments();
      }

      state.drawings.forEach(function (d) {
        ctx.strokeStyle = "#6b4fa0";
        ctx.lineWidth = 1.2;
        ctx.setLineDash(d.kind === "vline" ? [] : [0]);
        if (d.kind === "vline") {
          var xi = d.i;
          if (xi >= 0 && xi < n) {
            var xv = xAt(xi);
            ctx.beginPath();
            ctx.moveTo(xv, priceTop);
            ctx.lineTo(xv, pcrBot);
            ctx.stroke();
          }
        } else if (d.kind === "hline") {
          var yy =
            d.panel === "pcr"
              ? yPcrVal(d.val, pcrTop, pcrBot, pcrSc)
              : yPrice(d.val, pLo, pHi, priceTop, priceBot);
          ctx.beginPath();
          ctx.moveTo(x0, yy);
          ctx.lineTo(x1, yy);
          ctx.stroke();
        } else if (d.kind === "trend" && d.i1 != null && d.i2 != null) {
          ctx.beginPath();
          ctx.moveTo(xAt(d.i1), d.y1);
          ctx.lineTo(xAt(d.i2), d.y2);
          ctx.stroke();
        }
      });

      if (state.hover != null && state.hover.i >= 0 && state.hover.i < n) {
        var hx = xAt(state.hover.i);
        ctx.strokeStyle = "rgba(26,39,68,0.55)";
        ctx.lineWidth = 1;
        ctx.beginPath();
        ctx.moveTo(hx, priceTop);
        ctx.lineTo(hx, pcrBot);
        ctx.stroke();
        var hr = data[state.hover.i];
        tip.hidden = false;
        tip.style.left = Math.min(x1 - 160, hx + 8) + "px";
        tip.style.top = priceTop + 6 + "px";
        tip.innerHTML =
          "<b>" +
          esc(hr.date) +
          "</b><br>IMOEX " +
          esc(Math.round(hr.imoex)) +
          "<br>PCR(10) " +
          esc(pcr10Of(hr).toFixed(3)) +
          "<br>Put " +
          esc(hr.put_vol) +
          " · Call " +
          esc(hr.call_vol) +
          (isProxyRow(hr) ? "<br><i>прокси</i>" : "");
      } else {
        tip.hidden = true;
      }
    }

    function hitTest(ev) {
      var data = sliceRows();
      var L = layout();
      var rect = canvas.getBoundingClientRect();
      var mx = ev.clientX - rect.left;
      var x0 = L.padL;
      var x1 = L.w - L.padR;
      var iw = x1 - x0;
      var n = data.length;
      if (mx < x0 || mx > x1 || n < 2) return null;
      var i = Math.round(((mx - x0) / iw) * (n - 1));
      return { i: i, row: data[i] };
    }

    var hoverPaintPending = false;
    var lastHoverEv = null;
    canvas.addEventListener("mousemove", function (ev) {
      lastHoverEv = ev;
      if (hoverPaintPending) return;
      hoverPaintPending = true;
      requestAnimationFrame(function () {
        hoverPaintPending = false;
        state.hover = hitTest(lastHoverEv);
        draw();
      });
    });
    canvas.addEventListener("mouseleave", function () {
      state.hover = null;
      draw();
    });

    canvas.addEventListener("click", function (ev) {
      if (state.tool === "cursor") return;
      var h = hitTest(ev);
      if (!h) return;
      var data = sliceRows();
      var L = layout();
      var panes = paneMetrics(L.h, L.padL, L.padR, L.padT, L.padB);
      var pcrTop = panes.pcrTop;
      var pcrBot = panes.pcrBot;
      var pcrScClick = pcrScaleForData(data);
      if (state.tool === "vline") {
        state.drawings.push({ kind: "vline", i: h.i });
      } else if (state.tool === "hline") {
        var rect = canvas.getBoundingClientRect();
        var my = ev.clientY - rect.top;
        var panel = my >= pcrTop - 4 ? "pcr" : "price";
        if (panel === "pcr") {
          var frac = (pcrBot - my) / (pcrBot - pcrTop);
          var val = pcrScClick.lo + frac * (pcrScClick.hi - pcrScClick.lo);
          state.drawings.push({ kind: "hline", panel: "pcr", val: val });
        } else {
          var imVals = data.map(function (r) {
            return r.imoex;
          });
          var pLo = Math.min.apply(null, imVals);
          var pHi = Math.max.apply(null, imVals);
          var padPx = (pHi - pLo) * 0.06 || 1;
          pLo -= padPx;
          pHi += padPx;
          var fracP =
            (panes.priceBot - my) / (panes.priceBot - panes.priceTop);
          state.drawings.push({
            kind: "hline",
            panel: "price",
            val: pLo + fracP * (pHi - pLo),
          });
        }
      } else if (state.tool === "trend") {
        if (!state.trendA) {
          state.trendA = { i: h.i, y: ev.offsetY };
        } else {
          state.drawings.push({
            kind: "trend",
            i1: state.trendA.i,
            y1: state.trendA.y,
            i2: h.i,
            y2: ev.offsetY,
          });
          state.trendA = null;
        }
      }
      draw();
    });

    host.querySelector(".pcr-w-toolbar").addEventListener("click", function (ev) {
      var b = ev.target.closest("button");
      if (!b) return;
      if (b.hasAttribute("data-act")) {
        var act = b.getAttribute("data-act");
        if (act === "undo") state.drawings.pop();
        else if (act === "clear") {
          state.drawings = [];
        }
        state.trendA = null;
        draw();
        return;
      }
      if (b.hasAttribute("data-per")) {
        state.period = b.getAttribute("data-per");
        host.querySelectorAll("[data-per]").forEach(function (el) {
          el.classList.toggle("active", el === b);
        });
      }
      if (b.hasAttribute("data-mode")) {
        state.mode = b.getAttribute("data-mode");
        host.querySelectorAll("[data-mode]").forEach(function (el) {
          el.classList.toggle("active", el === b);
        });
      }
      if (b.hasAttribute("data-pcry")) {
        state.pcrYMode = b.getAttribute("data-pcry");
        host.querySelectorAll("[data-pcry]").forEach(function (el) {
          el.classList.toggle("active", el === b);
        });
      }
      if (b.hasAttribute("data-tool")) {
        var t = b.getAttribute("data-tool");
        state.tool = t;
        state.trendA = null;
        host.querySelectorAll("[data-tool]").forEach(function (el) {
          el.classList.toggle(
            "active",
            el.getAttribute("data-tool") === state.tool
          );
        });
      }
      draw();
    });

    var fin = host.querySelector("[data-file]");
    if (fin) {
      fin.addEventListener("change", function () {
        var file = fin.files && fin.files[0];
        if (!file) return;
        var reader = new FileReader();
        reader.onload = function () {
          var parsed = parseCsv(reader.result);
          if (parsed.length) {
            state.rows = parsed;
            draw();
          }
        };
        reader.readAsText(file, "utf-8");
      });
    }

    function scheduleDraw() {
      if (typeof global.requestAnimationFrame === "function") {
        global.requestAnimationFrame(draw);
      } else {
        draw();
      }
    }

    scheduleDraw();
    return {
      redraw: draw,
      resetLayout: function () {
        fixedLayoutSize = null;
        lastBuffer.w = 0;
        lastBuffer.h = 0;
      },
      setRows: function (r) {
        state.rows = r.map(normalizeRow);
        draw();
      },
    };
  }

  global.PcrImoexWidget = {
    mount: mount,
    parseCsv: parseCsv,
    pcr10Of: pcr10Of,
    isProxyRow: isProxyRow,
  };
})(typeof window !== "undefined" ? window : globalThis);