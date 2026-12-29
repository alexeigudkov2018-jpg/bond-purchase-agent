(() => {
  function pageData() {
    return (
      (typeof DATA !== "undefined" && DATA) ||
      (typeof window !== "undefined" && window.DATA) ||
      null
    );
  }

  function esc(s) {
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

  function fmtShare(v) {
    if (v == null || Number.isNaN(Number(v))) return "—";
    return fmtNum(v, 1) + "%";
  }

  function sentimentPack() {
    const d = pageData();
    return (d && d.futoiSentiment) || null;
  }

  function rviPack() {
    const d = pageData();
    return (d && d.sentimentRvi) || null;
  }

  function adPack() {
    const d = pageData();
    return (d && d.sentimentAd) || null;
  }

  function pcrPack() {
    const d = pageData();
    return (d && d.sentimentPcr) || null;
  }

  function briefPack() {
    const d = pageData();
    return (d && d.sentimentBrief) || null;
  }

  function readoutHtml(panelKey) {
    const b = briefPack();
    const p = b && b.panels && b.panels[panelKey];
    if (!p) return "";
    const items = (p.bullets || [])
      .map(function (row) {
        const lv = row.level || "neutral";
        return (
          '<li class="sh-dp-b sh-dp-b--' +
          esc(lv) +
          '"><span class="sh-dp-dot"></span>' +
          esc(row.text || "") +
          "</li>"
        );
      })
      .join("");
    return (
      '<div class="sh-dp-readout" data-panel="' +
      esc(panelKey) +
      '">' +
      '<div class="sh-dp-readout-k">' +
      esc(p.label || panelKey) +
      "</div>" +
      (p.dp_ref
        ? '<div class="sh-dp-readout-ref">DecisionPoint: ' + esc(p.dp_ref) + "</div>"
        : "") +
      '<ul class="sh-dp-readout-list">' +
      items +
      "</ul></div>"
    );
  }

  function fillReadout(hostId, panelKey) {
    const el = document.getElementById(hostId);
    if (el) el.innerHTML = readoutHtml(panelKey);
  }

  const DRAW_PLOT = ' data-draw-plot-l="0.072" data-draw-plot-r="0.983"';

  function bpiMarket() {
    const bp = pageData() && pageData().bullishPercent;
    const m = bp && bp.market;
    if (!m) return null;
    return {
      bpi: m.bpi,
      regime: m.regime_title || m.regime || "",
      as_of: bp.as_of || "",
      verdict: (bp.verdict && bp.verdict.title) || "",
    };
  }

  function rviSnap() {
    const rvi = pageData() && pageData().kpi && pageData().kpi.rvi;
    if (!rvi || rvi.value == null) return null;
    return {
      value: rvi.value,
      date: rvi.date || rvi.as_of || "",
      day_pct: rvi.day_pct,
    };
  }

  function buildHubVerdict() {
    const bp = (pageData() && pageData().bullishPercent) || {};
    const v = bp.verdict || {};
    const s = sentimentPack();
    const b = briefPack();
    const c = (b && b.composite) || {};
    let code = c.code || v.code || "mixed";
    let title = c.title || v.title || "Ширина и настроение · IMOEX";
    let text = c.summary || v.text || "";
    let focus = c.watch || "";
    if (b && b.ok && c.watch) {
      if (!text && v.text) text = v.text;
    } else {
      const m = bp.market || {};
      const bpi = m.bpi != null ? Number(m.bpi) : null;
      const na = s && s.naaim && s.naaim.zone ? s.naaim.zone.id : "";
      if (bpi != null && bpi < 50 && na === "low") {
        code = "caution";
        title = "Ширина слабая · институционалы осторожны";
        text = composeContext(bpiMarket(), s, rviSnap());
      } else if (!text) {
        text = composeContext(bpiMarket(), s, rviSnap());
      }
      focus =
        "Читайте вкладки BPI → позиционирование → RVI; контрцикл: экстремум оптимизма — осторожность.";
    }

    return {
      code: code,
      title: title,
      text: text,
      focus: focus,
      now_do: v.now_do || "",
      avoid: v.avoid || "",
      as_of: b && b.as_of ? b.as_of : bp.as_of || (s && s.as_of) || "",
    };
  }

  function verdictHtml(ver) {
    if (!ver) return "";
    return (
      '<div id="isSentimentVerdict" class="sh-verdict" data-code="' +
      esc(ver.code) +
      '">' +
      '<div class="sh-verdict-code">Вердикт · ширина + настроение · IMOEX</div>' +
      "<h3>" +
      esc(ver.title) +
      "</h3>" +
      "<p>" +
      esc(ver.text) +
      "</p>" +
      (ver.focus
        ? '<p class="sh-verdict-focus"><strong>Как читать (DP-style):</strong> ' +
          esc(ver.focus) +
          "</p>"
        : "") +
      (ver.now_do
        ? '<p class="sh-now-do"><strong>Контекст BPI:</strong> ' + esc(ver.now_do) + "</p>"
        : "") +
      (ver.avoid
        ? '<p class="sh-avoid"><strong>Чего не делать:</strong> ' + esc(ver.avoid) + "</p>"
        : "") +
      (ver.as_of ? '<p class="sh-verdict-meta">Срез: ' + esc(ver.as_of) + "</p>" : "") +
      "</div>"
    );
  }

  function composeContext(mkt, s, rvi) {
    const parts = [];
    if (mkt && mkt.bpi != null) {
      parts.push(
        "BPI рынка " +
          fmtNum(mkt.bpi, 1) +
          "%" +
          (mkt.regime ? " · " + mkt.regime : "")
      );
    }
    if (s && s.aaii && s.aaii.value != null) {
      parts.push(
        "физики " +
          fmtShare(s.aaii.value) +
          " (" +
          ((s.aaii.zone && s.aaii.zone.title) || "—") +
          ")"
      );
    }
    if (s && s.naaim && s.naaim.value != null) {
      parts.push(
        "институционалы " +
          fmtNum(s.naaim.value, 1) +
          " (" +
          ((s.naaim.zone && s.naaim.zone.title) || "—") +
          ")"
      );
    }
    if (rvi) {
      parts.push("RVI " + fmtNum(rvi.value, 2) + (rvi.date ? " · " + rvi.date : ""));
    }
    if (!parts.length) return "Ширина (BPI) и позиционирование (FORTS) — контекст, не сигнал к сделке.";
    const rp = rviPack();
    let tail =
      " Ширина и позиционирование читаем раздельно: слабый BPI при нейтральных физиках и осторожных юриках — рынок без кульминации, но уязвим.";
    if (rp && rp.zone === "fear") {
      tail =
        " RVI высокий — страх на рынке; контрциклически ищите согласование с низким BPI и дном IMOEX.";
    } else if (rp && rp.zone === "complacency") {
      tail =
        " RVI низкий — самоуспокоение; на перевёрнутом графике смотрите пробой верхней полосы BB.";
    } else if (s && s.aaii && s.aaii.zone && s.aaii.zone.id === "euphoria") {
      tail = " Эйфория физиков во фьючах — контрциклический перегрев, сверяйте с BPI.";
    } else if (s && s.naaim && s.naaim.zone && s.naaim.zone.id === "low") {
      tail = " Низкая экспозиция юриков и фондов — осторожность позиций, как у NAAIM на падении.";
    }
    return parts.join(" · ") + "." + tail;
  }

  function stripHtml(mkt, s, rvi) {
    const tiles = [];
    tiles.push(
      '<div class="sh-tile sh-tile--breadth">' +
        '<div class="sh-tile-k">BPI · ширина</div>' +
        '<div class="sh-tile-v">' +
        (mkt && mkt.bpi != null ? fmtNum(mkt.bpi, 1) + "%" : "—") +
        "</div>" +
        '<div class="sh-tile-s">' +
        esc((mkt && mkt.regime) || "P&amp;F buy %") +
        (mkt && mkt.as_of ? " · " + esc(mkt.as_of) : "") +
        "</div></div>"
    );
    const aaii = s && s.aaii;
    tiles.push(
      '<div class="sh-tile">' +
        '<div class="sh-tile-k">AAII-РФ · физики</div>' +
        '<div class="sh-tile-v">' +
        (aaii && aaii.value != null ? fmtShare(aaii.value) : "—") +
        "</div>" +
        '<div class="sh-tile-s">' +
        esc((aaii && aaii.zone && aaii.zone.title) || "нет данных") +
        "</div></div>"
    );
    const naaim = s && s.naaim;
    tiles.push(
      '<div class="sh-tile">' +
        '<div class="sh-tile-k">NAAIM-РФ</div>' +
        '<div class="sh-tile-v">' +
        (naaim && naaim.value != null ? fmtNum(naaim.value, 1) : "—") +
        "</div>" +
        '<div class="sh-tile-s">' +
        esc((naaim && naaim.zone && naaim.zone.title) || "нет данных") +
        "</div></div>"
    );
    tiles.push(
      '<div class="sh-tile' +
        (rvi ? "" : " sh-tile--soon") +
        '">' +
        '<div class="sh-tile-k">RVI · страх</div>' +
        '<div class="sh-tile-v">' +
        (rvi ? fmtNum(rvi.value, 2) : "скоро") +
        "</div>" +
        '<div class="sh-tile-s">' +
        (rvi
          ? esc(rvi.date || "") +
            (rvi.day_pct != null ? " · " + fmtNum(rvi.day_pct, 2) + "%" : "")
          : "панель в этом блоке") +
        "</div></div>"
    );
    const pcr = pcrPack();
    const plast =
      pcr && pcr.history && pcr.history.length
        ? pcr.history[pcr.history.length - 1].pcr
        : null;
    tiles.push(
      '<div class="sh-tile">' +
        '<div class="sh-tile-k">PCR(10) · IMOEX</div>' +
        '<div class="sh-tile-v">' +
        (plast != null ? fmtNum(plast, 2) : "—") +
        "</div>" +
        '<div class="sh-tile-s">' +
        esc(
          pcr && pcr.zone === "put_heavy"
            ? "Put-перевес"
            : pcr && pcr.zone === "call_heavy"
              ? "Call-перевес"
              : "прокси потока"
        ) +
        (pcr && pcr.as_of ? " · " + esc(pcr.as_of) : "") +
        "</div></div>"
    );
    return '<div class="sentiment-hub-strip" id="isSentimentStrip">' + tiles.join("") + "</div>";
  }

  function histIndex(hist, dateStr) {
    if (!dateStr) return -1;
    for (let i = 0; i < hist.length; i++) {
      if (hist[i].date === dateStr) return i;
    }
    return -1;
  }

  function sensorHtml(block, kind) {
    const value = block && block.value != null ? Number(block.value) : null;
    const zone = (block && block.zone) || {};
    return (
      '<div class="sh-sensor sh-sensor-' +
      esc(kind) +
      '">' +
      '<div class="sh-sensor-k">' +
      esc(kind === "naaim" ? "Институционалы (NAAIM-РФ)" : "Физики (AAII-РФ)") +
      "</div>" +
      '<div class="sh-sensor-v">' +
      (kind === "naaim" ? fmtNum(value, 1) : fmtShare(value)) +
      "</div>" +
      '<div class="sh-sensor-z">' +
      esc(zone.title || "нет данных") +
      "</div>" +
      '<p class="sh-sensor-h">' +
      esc(zone.hint || (block && block.what) || "") +
      "</p></div>"
    );
  }

  function barColor(key, v) {
    const n = Number(v);
    if (!Number.isFinite(n)) return "#b89856";
    if (key === "aaii") {
      if (n >= 75) return "#8c2f2f";
      if (n <= 35) return "#1b6b3a";
    }
    if (key === "naaim") {
      if (n >= 80) return "#8c2f2f";
      if (n <= 40) return "#1b6b3a";
    }
    return "#3d6f8c";
  }

  function drawPaneGrid(L, iw, W, R, top, bot) {
    const ph = bot - top;
    let g = "";
    for (let gi = 1; gi < 5; gi++) {
      const gy = top + (ph * gi) / 5;
      g +=
        '<line x1="' +
        L +
        '" y1="' +
        gy +
        '" x2="' +
        (W - R) +
        '" y2="' +
        gy +
        '" stroke="#e8e0d0" stroke-width="0.6"/>';
    }
    for (let gi = 1; gi < 8; gi++) {
      const gx = L + (iw * gi) / 8;
      g +=
        '<line x1="' +
        gx +
        '" y1="' +
        top +
        '" x2="' +
        gx +
        '" y2="' +
        bot +
        '" stroke="#e8e0d0" stroke-width="0.6"/>';
    }
    g +=
      '<rect x="' +
      L +
      '" y="' +
      top +
      '" width="' +
      iw +
      '" height="' +
      ph +
      '" fill="#fbf8f0" stroke="#d0c6b0"/>';
    return g;
  }

  function chartHtml(s) {
    const hist = ((s && s.history) || []).filter(function (p) {
      return p && p.date;
    });
    if (hist.length < 2) return "";
    const W = 720;
    const H = 430;
    const L = 52;
    const R = 12;
    const iw = W - L - R;
    const imTop = 32;
    const imBot = 100;
    const aaTop = 112;
    const aaBot = 188;
    const naTop = 200;
    const naBot = 276;
    const ryTop = 288;
    const ryBot = 364;
    const n = hist.length;
    const xAt = function (i) {
      return L + (n <= 1 ? 0 : (i / (n - 1)) * iw);
    };
    const d0 = hist[0].date || "";
    const d1 = hist[n - 1].date || "";
    const imVals = hist
      .map(function (p) {
        return Number(p.imoex);
      })
      .filter(function (v) {
        return Number.isFinite(v);
      });
    let imLo = Math.min.apply(null, imVals);
    let imHi = Math.max.apply(null, imVals);
    const pad = (imHi - imLo) * 0.06 || 1;
    imLo -= pad;
    imHi += pad;
    const yIm = function (v) {
      return imBot - ((v - imLo) / (imHi - imLo || 1)) * (imBot - imTop);
    };
    const yPct = function (v, top, bot) {
      return bot - (v / 100) * (bot - top);
    };

    let svg =
      '<svg class="sh-sent-chart bp-svg bp-dual" viewBox="0 0 ' +
      W +
      " " +
      H +
      '" role="img" aria-label="IMOEX AAII NAAIM Rydex" data-lupa-base=\'{"x":0,"y":0,"w":720,"h":430}\'>';
    svg +=
      '<text x="' +
      L +
      '" y="14" class="bp-title">IMOEX · AAII bull/bear · NAAIM · Rydex</text>';
    svg +=
      '<text x="' +
      L +
      '" y="28" class="bp-sub">Swenlin stack · вертикали — smart/dumb дивергенции</text>';
    svg +=
      '<text x="' +
      (W - R) +
      '" y="14" text-anchor="end" class="bp-asof">срез ' +
      esc(d1) +
      "</text>";

    svg += drawPaneGrid(L, iw, W, R, imTop, imBot);
    svg += '<text x="' + L + '" y="' + (imTop + 10) + '" class="sh-sent-lbl">IMOEX</text>';
    let imPath = "";
    hist.forEach(function (p, i) {
      if (p.imoex == null || !Number.isFinite(Number(p.imoex))) return;
      imPath += (imPath ? "L" : "M") + xAt(i).toFixed(1) + "," + yIm(Number(p.imoex)).toFixed(1);
    });
    if (imPath) svg += '<path d="' + imPath + '" fill="none" stroke="#111" stroke-width="1.6"/>';

    ((s && s.divergences) || []).forEach(function (div) {
      const i2 = histIndex(hist, div.date2);
      if (i2 < 0) return;
      const x = xAt(i2).toFixed(1);
      const col = div.kind === "bear" ? "#8c2f2f" : "#1b6b3a";
      svg +=
        '<line x1="' +
        x +
        '" y1="' +
        imTop +
        '" x2="' +
        x +
        '" y2="' +
        imBot +
        '" stroke="' +
        col +
        '" stroke-width="1" stroke-dasharray="4 3" opacity="0.9"/>';
      svg +=
        '<circle cx="' +
        x +
        '" cy="' +
        (imTop + 8) +
        '" r="3" fill="' +
        col +
        '"/>';
    });

    svg += drawPaneGrid(L, iw, W, R, aaTop, aaBot);
    svg +=
      '<text x="' +
      L +
      '" y="' +
      (aaTop - 6) +
      '" class="sh-sent-lbl">AAII · bull (низ) / bear (верх)</text>';
    [35, 75].forEach(function (g) {
      const y = yPct(g, aaTop, aaBot);
      svg +=
        '<line x1="' +
        L +
        '" y1="' +
        y +
        '" x2="' +
        (W - R) +
        '" y2="' +
        y +
        '" stroke="#c8bda6" stroke-dasharray="3 3"/>';
    });
    const bw = Math.max(1.1, (iw / n) * 0.72);
    hist.forEach(function (p, i) {
      const bull = p.aaii == null ? null : Number(p.aaii);
      if (bull == null || !Number.isFinite(bull)) return;
      const bear = 100 - bull;
      const x = xAt(i) - bw / 2;
      const yB = yPct(bull, aaTop, aaBot);
      const hB = aaBot - yB;
      const yBear = yPct(bull + bear, aaTop, aaBot);
      const hBear = Math.max(0.5, yB - yBear);
      svg +=
        '<rect x="' +
        x.toFixed(1) +
        '" y="' +
        yB.toFixed(1) +
        '" width="' +
        bw.toFixed(1) +
        '" height="' +
        hB.toFixed(1) +
        '" fill="#1b6b3a" opacity="0.75"/>';
      svg +=
        '<rect x="' +
        x.toFixed(1) +
        '" y="' +
        yBear.toFixed(1) +
        '" width="' +
        bw.toFixed(1) +
        '" height="' +
        hBear.toFixed(1) +
        '" fill="#8c2f2f" opacity="0.7"/>';
    });

    svg += drawPaneGrid(L, iw, W, R, naTop, naBot);
    svg += '<text x="' + L + '" y="' + (naTop - 6) + '" class="sh-sent-lbl">NAAIM · неделя (точки)</text>';
    [40, 80].forEach(function (g) {
      const y = yPct(g, naTop, naBot);
      svg +=
        '<line x1="' +
        L +
        '" y1="' +
        y +
        '" x2="' +
        (W - R) +
        '" y2="' +
        y +
        '" stroke="#c8bda6" stroke-dasharray="3 3"/>';
    });
    let naPath = "";
    hist.forEach(function (p, i) {
      const v = p.naaim == null ? null : Number(p.naaim);
      if (v == null || !Number.isFinite(v)) return;
      naPath += (naPath ? "L" : "M") + xAt(i).toFixed(1) + "," + yPct(v, naTop, naBot).toFixed(1);
      if (i % 5 === 0 || i === n - 1) {
        const y = yPct(v, naTop, naBot);
        svg +=
          '<circle cx="' +
          xAt(i).toFixed(1) +
          '" cy="' +
          y.toFixed(1) +
          '" r="2.8" fill="#3d6f8c" stroke="#fff" stroke-width="0.6"/>';
      }
    });
    if (naPath) svg += '<path d="' + naPath + '" fill="none" stroke="#3d6f8c" stroke-width="1.3" opacity="0.85"/>';

    svg += drawPaneGrid(L, iw, W, R, ryTop, ryBot);
    svg +=
      '<text x="' +
      L +
      '" y="' +
      (ryTop - 6) +
      '" class="sh-sent-lbl">Rydex · fund flow score (LQDT)</text>';
    let ryPath = "";
    hist.forEach(function (p, i) {
      const v = p.fund_score == null ? null : Number(p.fund_score);
      if (v == null || !Number.isFinite(v)) return;
      ryPath += (ryPath ? "L" : "M") + xAt(i).toFixed(1) + "," + yPct(v, ryTop, ryBot).toFixed(1);
    });
    if (ryPath) svg += '<path d="' + ryPath + '" fill="none" stroke="#6b4fa0" stroke-width="1.4"/>';

    svg +=
      '<text x="' +
      L +
      '" y="' +
      (H - 4) +
      '" class="bp-axis">' +
      esc(d0.slice(0, 7)) +
      '</text><text x="' +
      (W - R) +
      '" y="' +
      (H - 4) +
      '" text-anchor="end" class="bp-axis">' +
      esc(d1.slice(0, 7)) +
      "</text></svg>";

    return (
      '<div id="isSentimentChartHost" class="sh-chart-host chart-draw-host" data-chart-draw="sentimentStack"' +
      DRAW_PLOT +
      ">" +
      svg +
      "</div>"
    );
  }

  function adChartHtml(ad) {
    const hist = ((ad && ad.history) || []).filter(function (p) {
      return p && p.date;
    });
    if (hist.length < 2) return "";
    const W = 720;
    const H = 280;
    const L = 52;
    const R = 48;
    const iw = W - L - R;
    const n = hist.length;
    const xAt = function (i) {
      return L + (n <= 1 ? 0 : (i / (n - 1)) * iw);
    };
    const tTop = 36;
    const tBot = 132;
    const bTop = 148;
    const bBot = 260;
    const imVals = hist.map(function (p) {
      return Number(p.imoex);
    });
    let pLo = Math.min.apply(null, imVals);
    let pHi = Math.max.apply(null, imVals);
    const pad = (pHi - pLo) * 0.06 || 1;
    pLo -= pad;
    pHi += pad;
    const yP = function (v) {
      return tBot - ((v - pLo) / (pHi - pLo || 1)) * (tBot - tTop);
    };
    const adVals = hist.map(function (p) {
      return Number(p.ad);
    });
    let aLo = Math.min.apply(null, adVals);
    let aHi = Math.max.apply(null, adVals);
    const ap = (aHi - aLo) * 0.06 || 1;
    aLo -= ap;
    aHi += ap;
    const yA = function (v) {
      return bBot - ((v - aLo) / (aHi - aLo || 1)) * (bBot - bTop);
    };
  const d0 = hist[0].date;
  const d1 = hist[n - 1].date;
    let svg =
      '<svg class="sh-sent-chart bp-svg bp-dual" viewBox="0 0 ' +
      W +
      " " +
      H +
      '" data-lupa-base=\'{"x":0,"y":0,"w":720,"h":280}\'>';
    svg +=
      '<text x="' +
      L +
      '" y="16" class="bp-title">IMOEX · MOEX A/D (Zweig)</text>';
    svg += drawPaneGrid(L, iw, W, R, tTop, tBot);
    let ip = "";
    hist.forEach(function (p, i) {
      ip += (ip ? "L" : "M") + xAt(i).toFixed(1) + "," + yP(Number(p.imoex)).toFixed(1);
    });
    svg += '<path d="' + ip + '" fill="none" stroke="#111" stroke-width="1.6"/>';
    svg += drawPaneGrid(L, iw, W, R, bTop, bBot);
    svg += '<text x="' + L + '" y="' + (bTop - 6) + '" class="sh-sent-lbl">A/D линия</text>';
    let apath = "";
    hist.forEach(function (p, i) {
      apath += (apath ? "L" : "M") + xAt(i).toFixed(1) + "," + yA(Number(p.ad)).toFixed(1);
    });
    svg += '<path d="' + apath + '" fill="none" stroke="#1b6b3a" stroke-width="1.5"/>';
    svg +=
      '<text x="' +
      L +
      '" y="' +
      (H - 6) +
      '" class="bp-axis">' +
      esc(d0.slice(0, 7)) +
      '</text><text x="' +
      (W - R) +
      '" y="' +
      (H - 6) +
      '" text-anchor="end" class="bp-axis">' +
      esc(d1.slice(0, 7)) +
      "</text></svg>";
    return (
      '<div id="isSentimentAdChartHost" class="sh-chart-host chart-draw-host" data-chart-draw="sentimentAd"' +
      DRAW_PLOT +
      ">" +
      svg +
      "</div>"
    );
  }

  function adBreadthHtml(ad) {
    if (!ad || !ad.ok) {
      return '<p class="hint">MOEX A/D — нет данных при сборке.</p>';
    }
    return (
      '<div class="sh-ad-block">' +
      adChartHtml(ad) +
      '<p class="hint">Под BPI — классическая линия A/D по акциям терминала. Ищите расхождения с IMOEX (как на стеке DecisionPoint).</p>' +
      "</div>"
    );
  }

  function pcrChartHtml(pack) {
    const hist = ((pack && pack.history) || []).filter(function (p) {
      return p && p.date;
    });
    if (hist.length < 2) return '<p class="hint">Нет истории PCR.</p>';
    const W = 720;
    const H = 380;
    const L = 52;
    const R = 48;
    const iw = W - L - R;
    const n = hist.length;
    const xAt = function (i) {
      return L + (n <= 1 ? 0 : (i / (n - 1)) * iw);
    };
    const tTop = 36;
    const tBot = 160;
    const bTop = 178;
    const bBot = 352;
    const lo = 0.8;
    const hi = 1.2;
    const imVals = hist.map(function (p) {
      return Number(p.imoex);
    });
    let pLo = Math.min.apply(null, imVals);
    let pHi = Math.max.apply(null, imVals);
    const pad = (pHi - pLo) * 0.06 || 1;
    pLo -= pad;
    pHi += pad;
    const yP = function (v) {
      return tBot - ((v - pLo) / (pHi - pLo || 1)) * (tBot - tTop);
    };
    const yR = function (v) {
      const rLo = 0.4;
      const rHi = 1.6;
      return bBot - ((v - rLo) / (rHi - rLo || 1)) * (bBot - bTop);
    };
    const d0 = hist[0].date;
    const d1 = hist[n - 1].date;
    let svg =
      '<svg class="sh-sent-chart bp-svg bp-dual" viewBox="0 0 ' +
      W +
      " " +
      H +
      '" data-lupa-base=\'{"x":0,"y":0,"w":720,"h":380}\'>';
    svg += '<text x="' + L + '" y="16" class="bp-title">IMOEX · PCR(10) прокси</text>';
    svg += drawPaneGrid(L, iw, W, R, tTop, tBot);
    let ip = "";
    hist.forEach(function (p, i) {
      ip += (ip ? "L" : "M") + xAt(i).toFixed(1) + "," + yP(Number(p.imoex)).toFixed(1);
    });
    svg += '<path d="' + ip + '" fill="none" stroke="#111" stroke-width="1.6"/>';
    svg += drawPaneGrid(L, iw, W, R, bTop, bBot);
    [lo, 1, hi].forEach(function (g) {
      const y = yR(g);
      svg +=
        '<line x1="' +
        L +
        '" y1="' +
        y +
        '" x2="' +
        (W - R) +
        '" y2="' +
        y +
        '" stroke="#c8bda6" stroke-dasharray="3 3"/>';
    });
    svg +=
      '<clipPath id="shPcrClip"><rect x="' +
      L +
      '" y="' +
      bTop +
      '" width="' +
      iw +
      '" height="' +
      (bBot - bTop) +
      '"/></clipPath>';
    svg += '<g clip-path="url(#shPcrClip)">';
    let rp = "";
    hist.forEach(function (p, i) {
      if (p.pcr == null) return;
      rp += (rp ? "L" : "M") + xAt(i).toFixed(1) + "," + yR(Number(p.pcr)).toFixed(1);
    });
    svg += '<path d="' + rp + '" fill="none" stroke="#111" stroke-width="1.8"/>';
    svg += "</g>";
    const last = hist[hist.length - 1].pcr;
    if (last != null) {
      const ly = Math.min(bBot - 4, Math.max(bTop + 10, yR(Number(last))));
      svg +=
        '<text x="' +
        (W - R) +
        '" y="' +
        ly.toFixed(1) +
        '" text-anchor="end" class="sh-pcr-tag">' +
        fmtNum(last, 2) +
        "</text>";
    }
    svg +=
      '<text x="' +
      L +
      '" y="' +
      (H - 6) +
      '" class="bp-axis">' +
      esc(d0.slice(0, 7)) +
      '</text><text x="' +
      (W - R) +
      '" y="' +
      (H - 6) +
      '" text-anchor="end" class="bp-axis">' +
      esc(d1.slice(0, 7)) +
      "</text></svg>";
    return (
      '<div id="isSentimentPcrChartHost" class="sh-chart-host chart-draw-host" data-chart-draw="sentimentPcr"' +
      DRAW_PLOT +
      ">" +
      svg +
      "</div>"
    );
  }

  function pcrPanelHtml(pack) {
    if (!pack || !pack.ok) {
      return '<p class="hint">Нет PCR. Пересоберите дашборд.</p>';
    }
    let note = "нейтрально";
    if (pack.zone === "put_heavy") note = "Put-перевес";
    else if (pack.zone === "call_heavy") note = "Call-перевес";
    return (
      '<div class="sh-pcr-wrap">' +
      '<div id="isSentimentPcrReadout"></div>' +
      '<p class="sh-foot">' +
      esc(pack.note || "") +
      ' Сейчас: <strong>' +
      esc(note) +
      "</strong> · срез " +
      esc(pack.as_of || "") +
      ".</p>" +
      pcrChartHtml(pack) +
      '<p class="hint">Пунктир 0.8 / 1.0 / 1.2 — ориентиры DecisionPoint Put/Call 10-DMA.</p>' +
      "</div>"
    );
  }

  function fearChartHtml(pack) {
    const hist = ((pack && pack.history) || []).filter(function (p) {
      return p && p.date;
    });
    if (hist.length < 2) return '<p class="hint">Нет истории RVI.</p>';
    const W = 720;
    const H = 400;
    const L = 52;
    const R = 58;
    const iw = W - L - R;
    const n = hist.length;
    const d0 = hist[0].date;
    const d1 = hist[n - 1].date;
    const xAt = function (i) {
      return L + (n <= 1 ? 0 : (i / (n - 1)) * iw);
    };
    const tTop = 40;
    const tBot = 168;
    const bTop = 188;
    const bBot = 368;

    function yPrice(v, lo, hi) {
      return tBot - ((v - lo) / (hi - lo || 1)) * (tBot - tTop);
    }
    function yRviInv(v, lo, hi) {
      return bTop + ((hi - v) / (hi - lo || 1)) * (bBot - bTop);
    }

    const px = hist.map(function (p) {
      return Number(p.imoex);
    });
    const rv = hist.map(function (p) {
      return Number(p.rvi);
    });
    const pLo = Math.min.apply(null, px);
    const pHi = Math.max.apply(null, px);
    const padP = (pHi - pLo) * 0.06 || 1;
    const rLo = Math.min.apply(null, rv);
    const rHi = Math.max.apply(null, rv);
    const padR = (rHi - rLo) * 0.12 || 1;
    const rMin = rLo - padR;
    const rMax = rHi + padR;

    let svg =
      '<svg class="sh-sent-chart bp-svg bp-dual" viewBox="0 0 ' +
      W +
      " " +
      H +
      '" role="img" data-lupa-base=\'{"x":0,"y":0,"w":720,"h":400}\'>';
    svg +=
      '<text x="' +
      L +
      '" y="16" class="bp-title">IMOEX · RVI (перевёрнутый) · BB(20,2)</text>';
    svg +=
      '<text x="' +
      L +
      '" y="30" class="bp-sub">низкий RVI вверху панели = самоуспокоение · высокий внизу = страх</text>';
    svg +=
      '<text x="' +
      (W - R) +
      '" y="16" text-anchor="end" class="bp-asof">срез ' +
      esc(d1) +
      "</text>";

    [[tTop, tBot], [bTop, bBot]].forEach(function (band) {
      const ph = band[1] - band[0];
      for (let gi = 1; gi < 5; gi++) {
        const gy = band[0] + (ph * gi) / 5;
        svg +=
          '<line x1="' +
          L +
          '" y1="' +
          gy +
          '" x2="' +
          (W - R) +
          '" y2="' +
          gy +
          '" stroke="#e8e0d0" stroke-width="0.6"/>';
      }
    });
    svg +=
      '<rect x="' +
      L +
      '" y="' +
      tTop +
      '" width="' +
      iw +
      '" height="' +
      (tBot - tTop) +
      '" fill="#fbf8f0" stroke="#d0c6b0"/>';
    svg +=
      '<text x="' +
      (L + 4) +
      '" y="' +
      (tTop + 12) +
      '" class="sh-sent-lbl">IMOEX</text>';
    svg +=
      '<rect x="' +
      L +
      '" y="' +
      bTop +
      '" width="' +
      iw +
      '" height="' +
      (bBot - bTop) +
      '" fill="#fbf8f0" stroke="#d0c6b0"/>';
    svg +=
      '<text x="' +
      (L + 4) +
      '" y="' +
      (bTop + 12) +
      '" class="sh-sent-lbl">RVI · инверсия</text>';

    let dPx = "";
    hist.forEach(function (p, i) {
      if (p.imoex == null) return;
      dPx +=
        (dPx ? "L" : "M") +
        xAt(i).toFixed(1) +
        "," +
        yPrice(Number(p.imoex), pLo - padP, pHi + padP).toFixed(1);
    });
    if (dPx) svg += '<path d="' + dPx + '" fill="none" stroke="#111" stroke-width="1.6"/>';

    let bbPath = "";
    hist.forEach(function (p, i) {
      if (p.bb_upper == null) return;
      const x = xAt(i).toFixed(1);
      const yu = yRviInv(Number(p.bb_upper), rMin, rMax).toFixed(1);
      bbPath += (bbPath ? " L" : "M") + x + "," + yu;
    });
    for (let i = hist.length - 1; i >= 0; i--) {
      const p = hist[i];
      if (p.bb_lower == null) continue;
      bbPath +=
        " L" +
        xAt(i).toFixed(1) +
        "," +
        yRviInv(Number(p.bb_lower), rMin, rMax).toFixed(1);
    }
    if (bbPath) {
      svg += '<path d="' + bbPath + ' Z" fill="rgba(124,58,237,0.12)" stroke="none"/>';
    }

    let dSma = "";
    let dRvi = "";
    hist.forEach(function (p, i) {
      const x = xAt(i).toFixed(1);
      if (p.sma20 != null) {
        dSma +=
          (dSma ? "L" : "M") +
          x +
          "," +
          yRviInv(Number(p.sma20), rMin, rMax).toFixed(1);
      }
      if (p.rvi != null) {
        dRvi +=
          (dRvi ? "L" : "M") +
          x +
          "," +
          yRviInv(Number(p.rvi), rMin, rMax).toFixed(1);
      }
    });
    if (dSma) {
      svg +=
        '<path d="' +
        dSma +
        '" fill="none" stroke="#7c3aed" stroke-width="1.1" stroke-dasharray="4 3"/>';
    }
    if (dRvi) {
      svg += '<path d="' + dRvi + '" fill="none" stroke="#1565c0" stroke-width="1.7"/>';
    }

    const last = hist[n - 1];
    if (last && last.rvi != null) {
      const yr = yRviInv(Number(last.rvi), rMin, rMax);
      svg +=
        '<rect x="' +
        (W - R + 2) +
        '" y="' +
        (yr - 9) +
        '" width="50" height="16" fill="#1565c0" rx="2"/><text x="' +
        (W - R + 27) +
        '" y="' +
        (yr + 3) +
        '" text-anchor="middle" class="bp-last">' +
        fmtNum(last.rvi, 2) +
        "</text>";
    }

    svg +=
      '<text x="' +
      L +
      '" y="' +
      (H - 6) +
      '" class="bp-axis">' +
      esc(d0.slice(0, 7)) +
      '</text><text x="' +
      (W - R) +
      '" y="' +
      (H - 6) +
      '" text-anchor="end" class="bp-axis">' +
      esc(d1.slice(0, 7)) +
      "</text></svg>";

    return (
      '<div id="isSentimentFearChartHost" class="sh-chart-host chart-draw-host" data-chart-draw="sentimentRvi"' +
      DRAW_PLOT +
      ">" +
      svg +
      "</div>"
    );
  }

  function fearPanelHtml(pack) {
    if (!pack || !pack.ok) {
      return (
        '<p class="hint">Нет стека RVI. Пересоберите дашборд.</p>'
      );
    }
    const zone =
      pack.zone === "fear"
        ? "зона страха (RVI высокий)"
        : pack.zone === "complacency"
          ? "зона самоуспокоения (RVI низкий)"
          : "нейтрально";
    const snap = rviSnap();
    return (
      '<div class="sh-fear-wrap">' +
      '<div id="isSentimentFearReadout"></div>' +
      '<p class="sh-foot">' +
      esc(pack.note || "") +
      " Сейчас: <strong>" +
      esc(zone) +
      "</strong>" +
      (snap ? " · RVI " + fmtNum(snap.value, 2) : "") +
      " · срез " +
      esc(pack.as_of || "") +
      ". Не является ИИР.</p>" +
      fearChartHtml(pack) +
      '<p class="hint">Синяя линия — RVI, фиолетовая пунктир — SMA(20), заливка — полосы Боллинджера. Отмечайте вершины IMOEX, когда RVI вверху панели (низкий страх).</p>' +
      "</div>"
    );
  }

  function attachChartDraw(host) {
    if (!host || !window.ChartDrawOverlay) return;
    window.ChartDrawOverlay.attach(host);
  }

  function positionPanelHtml(s) {
    if (!s || !s.ok) {
      return (
        '<p class="hint">Нет данных позиционирования (futoiSentiment). Пересоберите дашборд.</p>'
      );
    }
    return (
      '<div class="sh-position-wrap">' +
      '<div id="isSentimentPositionReadout"></div>' +
      '<p class="sh-foot">' +
      esc(s.delay_note || "") +
      " Пороги: физики &gt;75% эйфория, &lt;35% пессимизм; институционалы &gt;80 высокая экспозиция, &lt;40 низкая. Не является ИИР.</p>" +
      '<div class="sh-sensors">' +
      sensorHtml(s.aaii, "aaii") +
      sensorHtml(s.naaim, "naaim") +
      "</div>" +
      chartHtml(s) +
      '<p class="hint">AAII: зелёный bull %, красный bear % (100−long). NAAIM: линия + точки ~неделя. Фиолетовая линия — Rydex fund score. Вертикали — smart/dumb дивергенции.</p>' +
      "</div>"
    );
  }

  function setPanel(hub, id) {
    hub.querySelectorAll("[data-sh-panel]").forEach(function (node) {
      const on = node.getAttribute("data-sh-panel") === id;
      if (node.classList.contains("sentiment-hub-tab")) {
        node.classList.toggle("active", on);
        node.setAttribute("aria-selected", on ? "true" : "false");
      } else if (node.classList.contains("sentiment-hub-panel")) {
        if (on) node.removeAttribute("hidden");
        else node.setAttribute("hidden", "");
      }
    });
  }

  function wireTabs(hub) {
    if (hub._shTabsWired) return;
    hub._shTabsWired = true;
    hub.addEventListener("click", function (ev) {
      const btn =
        ev.target && ev.target.closest
          ? ev.target.closest(".sentiment-hub-tab")
          : null;
      if (!btn || !hub.contains(btn) || btn.disabled) return;
      const id = btn.getAttribute("data-sh-panel");
      if (!id) return;
      setPanel(hub, id);
    });
  }

  function mount() {
    const hub = document.getElementById("isSentimentHub");
    if (!hub) return;
    const mkt = bpiMarket();
    const s = sentimentPack();
    const rvi = rviSnap();
    const ver = buildHubVerdict();
    let vEl = document.getElementById("isSentimentVerdict");
    if (!vEl) {
      const head = hub.querySelector(".sentiment-hub-head");
      if (head) head.insertAdjacentHTML("beforebegin", verdictHtml(ver));
    } else {
      vEl.outerHTML = verdictHtml(ver);
    }
    let strip = hub.querySelector("#isSentimentStrip");
    if (!strip) {
      const tabs = hub.querySelector(".sentiment-hub-tabs");
      if (tabs) tabs.insertAdjacentHTML("beforebegin", stripHtml(mkt, s, rvi));
    } else {
      strip.outerHTML = stripHtml(mkt, s, rvi);
    }
    const adHost = document.getElementById("isSentimentAdHost");
    if (adHost) {
      adHost.innerHTML = adBreadthHtml(adPack());
      attachChartDraw(document.getElementById("isSentimentAdChartHost"));
    }
    const posHost = document.getElementById("isSentimentPositionHost");
    fillReadout("isSentimentBreadthReadout", "breadth");
    if (posHost) {
      posHost.innerHTML = positionPanelHtml(s);
      fillReadout("isSentimentPositionReadout", "position");
      attachChartDraw(document.getElementById("isSentimentChartHost"));
    }
    const fearHost = document.getElementById("isSentimentFearHost");
    if (fearHost) {
      fearHost.innerHTML = fearPanelHtml(rviPack());
      fillReadout("isSentimentFearReadout", "fear");
      attachChartDraw(document.getElementById("isSentimentFearChartHost"));
    }
    const pcrHost = document.getElementById("isSentimentPcrHost");
    if (pcrHost) {
      pcrHost.innerHTML = pcrPanelHtml(pcrPack());
      fillReadout("isSentimentPcrReadout", "pcr");
      attachChartDraw(document.getElementById("isSentimentPcrChartHost"));
    }
    wireTabs(hub);
  }

  window.SentimentHub = { mount: mount, openPanel: function (id) {
    const hub = document.getElementById("isSentimentHub");
    if (hub && id) setPanel(hub, id);
  }};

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