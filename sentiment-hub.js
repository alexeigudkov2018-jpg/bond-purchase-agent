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

  function chartLegend(items) {
    const row = (items || [])
      .map(function (it) {
        return (
          '<span class="sh-leg-item"><span class="sh-leg-swatch" style="background:' +
          esc(it.color) +
          '"></span>' +
          esc(it.label) +
          "</span>"
        );
      })
      .join("");
    return '<div class="sh-chart-legend" role="list">' + row + "</div>";
  }

  function isFridayISO(dateStr) {
    if (!dateStr || dateStr.length < 10) return false;
    const p = dateStr.split("-");
    const d = new Date(Date.UTC(+p[0], +p[1] - 1, +p[2]));
    return d.getUTCDay() === 5;
  }

  /** Панель без «сетки-клетки» — только рамка и одна средняя линия. */
  function drawPaneFrame(L, iw, W, R, top, bot, lo, hi) {
    const ph = bot - top;
    let g =
      '<rect x="' +
      L +
      '" y="' +
      top +
      '" width="' +
      iw +
      '" height="' +
      ph +
      '" fill="#fffefb" stroke="#c8bda6" stroke-width="1"/>';
    const mid = top + ph / 2;
    g +=
      '<line x1="' +
      L +
      '" y1="' +
      mid +
      '" x2="' +
      (W - R) +
      '" y2="' +
      mid +
      '" stroke="#ebe4d4" stroke-width="0.8"/>';
    if (lo != null && hi != null && hi !== lo) {
      g +=
        '<text x="' +
        (L - 6) +
        '" y="' +
        (top + 10) +
        '" text-anchor="end" class="sh-sent-ax">' +
        fmtNum(hi, 0) +
        "</text>";
      g +=
        '<text x="' +
        (L - 6) +
        '" y="' +
        (bot - 2) +
        '" text-anchor="end" class="sh-sent-ax">' +
        fmtNum(lo, 0) +
        "</text>";
    }
    return g;
  }

  function drawGuideLine(L, W, R, y) {
    return (
      '<line x1="' +
      L +
      '" y1="' +
      y +
      '" x2="' +
      (W - R) +
      '" y2="' +
      y +
      '" stroke="#d4c4a0" stroke-dasharray="4 4" stroke-width="0.9"/>'
    );
  }

  function lastValueTag(W, R, y, text, color) {
    return (
      '<rect x="' +
      (W - R - 44) +
      '" y="' +
      (y - 9) +
      '" width="42" height="14" rx="2" fill="' +
      (color || "#f2ebe0") +
      '" stroke="#c8bda6"/>' +
      '<text x="' +
      (W - R - 4) +
      '" y="' +
      (y + 3) +
      '" text-anchor="end" class="sh-val-tag">' +
      esc(text) +
      "</text>"
    );
  }

  function drawDivergenceMarks(divs, hist, xAt, paneScale) {
    let out = "";
    (divs || []).forEach(function (mark) {
      const i1 = Number(mark.i1);
      const i2 = Number(mark.i2);
      if (!Number.isFinite(i1) || !Number.isFinite(i2)) return;
      const color = mark.kind === "bull" ? "#1b6b3a" : "#8c2f2f";
      const tip =
        (mark.kind === "bull"
          ? "Бычья: физики ниже, юрики выше"
          : "Медвежья: физики выше, юрики ниже") +
        " · " +
        mark.date1 +
        " → " +
        mark.date2;
      [
        { key: "aaii", v1: mark.fiz1, v2: mark.fiz2 },
        { key: "naaim", v1: mark.inst1, v2: mark.inst2 },
      ].forEach(function (leg) {
        const scale = paneScale[leg.key];
        if (!scale || leg.v1 == null || leg.v2 == null) return;
        const x1 = xAt(i1);
        const x2 = xAt(i2);
        const y1 = scale.yAt(Number(leg.v1));
        const y2 = scale.yAt(Number(leg.v2));
        out +=
          '<line x1="' +
          x1.toFixed(1) +
          '" y1="' +
          y1.toFixed(1) +
          '" x2="' +
          x2.toFixed(1) +
          '" y2="' +
          y2.toFixed(1) +
          '" stroke="' +
          color +
          '" stroke-width="1.4" stroke-dasharray="4 3"><title>' +
          esc(tip) +
          "</title></line>";
        out +=
          '<circle cx="' +
          x2.toFixed(1) +
          '" cy="' +
          y2.toFixed(1) +
          '" r="3.5" fill="' +
          color +
          '"><title>' +
          esc(tip) +
          "</title></circle>";
      });
    });
    return out;
  }

  function chartHtml(s) {
    const hist = ((s && s.history) || []).filter(function (p) {
      return p && p.date;
    });
    if (hist.length < 2) return "";
    const W = 720;
    const H = 388;
    const L = 56;
    const R = 54;
    const iw = W - L - R;
    const gap = 6;
    const imTop = 8;
    const imBot = 88;
    const aaTop = imBot + gap;
    const aaBot = 168;
    const naTop = aaBot + gap;
    const naBot = 248;
    const ryTop = naBot + gap;
    const ryBot = 328;
    const n = hist.length;
    const xAt = function (i) {
      return L + (n <= 1 ? 0 : (i / (n - 1)) * iw);
    };
    const d0 = hist[0].date || "";
    const d1 = hist[n - 1].date || "";
    const paneScale = {};
    const divs = Array.isArray(s && s.divergences) ? s.divergences : [];

    function bindPane(top, bot, lo, hi) {
      const yAt = function (v) {
        return bot - ((v - lo) / (hi - lo || 1)) * (bot - top);
      };
      return { yAt: yAt, top: top, bot: bot, lo: lo, hi: hi };
    }

    const imVals = hist.map(function (p) {
      return Number(p.imoex);
    }).filter(Number.isFinite);
    let imLo = Math.min.apply(null, imVals);
    let imHi = Math.max.apply(null, imVals);
    const imp = (imHi - imLo) * 0.08 || 1;
    imLo -= imp;
    imHi += imp;
    paneScale.imoex = bindPane(imTop, imBot, imLo, imHi);
    paneScale.aaii = bindPane(aaTop, aaBot, 0, 100);
    paneScale.naaim = bindPane(naTop, naBot, 0, 100);
    paneScale.fund = bindPane(ryTop, ryBot, 0, 100);

    let svg =
      '<svg class="sh-sent-chart bp-svg bp-dual" viewBox="0 0 ' +
      W +
      " " +
      H +
      '" role="img" data-lupa-base=\'{"x":0,"y":0,"w":720,"h":388}\'>';

    svg += drawPaneFrame(L, iw, W, R, imTop, imBot, imLo, imHi);
    svg +=
      '<text x="' +
      (L + 4) +
      '" y="' +
      (imTop + 12) +
      '" class="sh-pane-title">1 · IMOEX</text>';
    let imPath = "";
    hist.forEach(function (p, i) {
      if (p.imoex == null || !Number.isFinite(Number(p.imoex))) return;
      imPath +=
        (imPath ? "L" : "M") +
        xAt(i).toFixed(1) +
        "," +
        paneScale.imoex.yAt(Number(p.imoex)).toFixed(1);
    });
    if (imPath) {
      svg += '<path d="' + imPath + '" fill="none" stroke="#2c4a6e" stroke-width="1.7"/>';
    }
    const lastIm = hist[hist.length - 1].imoex;
    if (lastIm != null) {
      svg += lastValueTag(
        W,
        R,
        paneScale.imoex.yAt(Number(lastIm)),
        fmtNum(lastIm, 0),
        "#e8eef5"
      );
    }

    svg += drawPaneFrame(L, iw, W, R, aaTop, aaBot, 0, 100);
    svg +=
      '<text x="' +
      (L + 4) +
      '" y="' +
      (aaTop + 12) +
      '" class="sh-pane-title">2 · AAII · % лонгов / % шортов</text>';
    svg += drawGuideLine(L, W, R, paneScale.aaii.yAt(75));
    svg += drawGuideLine(L, W, R, paneScale.aaii.yAt(35));
    let bullPath = "";
    let bearPath = "";
    hist.forEach(function (p, i) {
      const bull = p.aaii == null ? null : Number(p.aaii);
      if (bull == null || !Number.isFinite(bull)) return;
      const bear = 100 - bull;
      const x = xAt(i).toFixed(1);
      bullPath +=
        (bullPath ? "L" : "M") + x + "," + paneScale.aaii.yAt(bull).toFixed(1);
      bearPath +=
        (bearPath ? "L" : "M") + x + "," + paneScale.aaii.yAt(bear).toFixed(1);
    });
    if (bullPath) {
      svg +=
        '<path d="' +
        bullPath +
        '" fill="none" stroke="#1b6b3a" stroke-width="1.6"/><title>Физики · % лонгов</title>';
    }
    if (bearPath) {
      svg +=
        '<path d="' +
        bearPath +
        '" fill="none" stroke="#8c2f2f" stroke-width="1.2" stroke-dasharray="5 3"/>';
    }
    const lastAa = hist[hist.length - 1].aaii;
    if (lastAa != null) {
      svg += lastValueTag(
        W,
        R,
        paneScale.aaii.yAt(Number(lastAa)),
        fmtShare(lastAa),
        "#e6f4eb"
      );
    }

    svg += drawPaneFrame(L, iw, W, R, naTop, naBot, 0, 100);
    svg +=
      '<text x="' +
      (L + 4) +
      '" y="' +
      (naTop + 12) +
      '" class="sh-pane-title">3 · NAAIM · экспозиция (пт · точка)</text>';
    svg += drawGuideLine(L, W, R, paneScale.naaim.yAt(80));
    svg += drawGuideLine(L, W, R, paneScale.naaim.yAt(40));
    let naPath = "";
    hist.forEach(function (p, i) {
      const v = p.naaim == null ? null : Number(p.naaim);
      if (v == null || !Number.isFinite(v)) return;
      naPath +=
        (naPath ? "L" : "M") +
        xAt(i).toFixed(1) +
        "," +
        paneScale.naaim.yAt(v).toFixed(1);
      if (isFridayISO(p.date) || i === n - 1) {
        const y = paneScale.naaim.yAt(v);
        svg +=
          '<circle cx="' +
          xAt(i).toFixed(1) +
          '" cy="' +
          y.toFixed(1) +
          '" r="3.2" fill="#3d6f8c" stroke="#fff" stroke-width="1"/>';
      }
    });
    if (naPath) {
      svg +=
        '<path d="' +
        naPath +
        '" fill="none" stroke="#3d6f8c" stroke-width="1.2" opacity="0.45"/>';
    }
    const lastNa = hist[hist.length - 1].naaim;
    if (lastNa != null) {
      svg += lastValueTag(
        W,
        R,
        paneScale.naaim.yAt(Number(lastNa)),
        fmtNum(lastNa, 1),
        "#e8f0f5"
      );
    }

    svg += drawPaneFrame(L, iw, W, R, ryTop, ryBot, 0, 100);
    svg +=
      '<text x="' +
      (L + 4) +
      '" y="' +
      (ryTop + 12) +
      '" class="sh-pane-title">4 · Rydex · поток в акции vs кэш</text>';
    let ryPath = "";
    const ryPts = [];
    hist.forEach(function (p, i) {
      const v = p.fund_score == null ? null : Number(p.fund_score);
      if (v == null || !Number.isFinite(v)) return;
      const x = xAt(i);
      const y = paneScale.fund.yAt(v);
      ryPts.push({ x: x, y: y });
      ryPath += (ryPath ? "L" : "M") + x.toFixed(1) + "," + y.toFixed(1);
    });
    if (ryPts.length > 1) {
      let area =
        "M" +
        ryPts[0].x.toFixed(1) +
        "," +
        ryBot +
        " L" +
        ryPts.map(function (pt) {
          return pt.x.toFixed(1) + "," + pt.y.toFixed(1);
        }).join(" L") +
        " L" +
        ryPts[ryPts.length - 1].x.toFixed(1) +
        "," +
        ryBot +
        " Z";
      svg +=
        '<path d="' + area + '" fill="rgba(107,79,160,0.12)" stroke="none"/>';
    }
    if (ryPath) {
      svg +=
        '<path d="' +
        ryPath +
        '" fill="none" stroke="#6b4fa0" stroke-width="1.5"/>';
    }

    svg += drawDivergenceMarks(divs, hist, xAt, paneScale);
    svg +=
      '<text x="' +
      L +
      '" y="' +
      (H - 6) +
      '" class="bp-axis">' +
      esc(d0.slice(0, 10)) +
      '</text><text x="' +
      (W - R) +
      '" y="' +
      (H - 6) +
      '" text-anchor="end" class="bp-axis">' +
      esc(d1.slice(0, 10)) +
      "</text></svg>";

    const legend = chartLegend([
      { color: "#2c4a6e", label: "IMOEX" },
      { color: "#1b6b3a", label: "AAII · лонги %" },
      { color: "#8c2f2f", label: "AAII · шорты % (пунктир)" },
      { color: "#3d6f8c", label: "NAAIM · пятницы ●" },
      { color: "#6b4fa0", label: "Rydex score" },
      { color: "#1b6b3a", label: "дивергенция бычья —" },
      { color: "#8c2f2f", label: "медвежья —" },
    ]);

    return (
      '<div class="sh-chart-card">' +
      legend +
      '<div id="isSentimentChartHost" class="sh-chart-host chart-draw-host" data-chart-draw="sentimentStack"' +
      DRAW_PLOT +
      ">" +
      svg +
      "</div>" +
      '<p class="sh-chart-caption">Читать сверху вниз: цена → настроение физиков (2 линии) → юрики (точки по пятницам) → деньги в фондах. Пунктир 35/75 и 40/80 — зоны DecisionPoint.</p></div>'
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
    svg += drawPaneFrame(L, iw, W, R, tTop, tBot, pLo, pHi);
    svg +=
      '<text x="' +
      (L + 4) +
      '" y="' +
      (tTop + 12) +
      '" class="sh-pane-title">IMOEX · цена</text>';
    let ip = "";
    hist.forEach(function (p, i) {
      ip += (ip ? "L" : "M") + xAt(i).toFixed(1) + "," + yP(Number(p.imoex)).toFixed(1);
    });
    svg += '<path d="' + ip + '" fill="none" stroke="#2c4a6e" stroke-width="1.6"/>';
    svg += lastValueTag(W, R, yP(Number(hist[hist.length - 1].imoex)), fmtNum(hist[hist.length - 1].imoex, 0), "#e8eef5");
    svg += drawPaneFrame(L, iw, W, R, bTop, bBot, aLo, aHi);
    svg +=
      '<text x="' +
      (L + 4) +
      '" y="' +
      (bTop + 12) +
      '" class="sh-pane-title">MOEX A/D · кумулятив adv−dec</text>';
    let apath = "";
    hist.forEach(function (p, i) {
      apath += (apath ? "L" : "M") + xAt(i).toFixed(1) + "," + yA(Number(p.ad)).toFixed(1);
    });
    svg += '<path d="' + apath + '" fill="none" stroke="#1b6b3a" stroke-width="1.6"/>';
    svg += lastValueTag(W, R, yA(Number(hist[hist.length - 1].ad)), fmtNum(hist[hist.length - 1].ad, 0), "#e6f4eb");
    svg +=
      '<text x="' +
      L +
      '" y="' +
      (H - 6) +
      '" class="bp-axis">' +
      esc(d0.slice(0, 10)) +
      '</text><text x="' +
      (W - R) +
      '" y="' +
      (H - 6) +
      '" text-anchor="end" class="bp-axis">' +
      esc(d1.slice(0, 10)) +
      "</text></svg>";
  const adLegend = chartLegend([
      { color: "#2c4a6e", label: "IMOEX" },
      { color: "#1b6b3a", label: "линия A/D" },
    ]);
    return (
      adLegend +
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
      '<div class="sh-ad-block sh-chart-card">' +
      '<h4 class="sh-subpane-h">Ширина Zweig · A/D перед BPI</h4>' +
      adChartHtml(ad) +
      '<p class="sh-chart-caption">Если IMOEX растёт, а зелёная A/D падает — участие рынка слабое (дивергенция). Сверяйте с BPI ниже.</p>' +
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
      const pcrVals = hist
        .map(function (p) {
          return p.pcr == null ? null : Number(p.pcr);
        })
        .filter(function (v) {
          return v != null && Number.isFinite(v);
        });
      let rHi = Math.max(1.6, hi, pcrVals.length ? Math.max.apply(null, pcrVals) : 1.6);
      rHi = Math.min(2.8, rHi * 1.08);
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
    svg += drawPaneFrame(L, iw, W, R, tTop, tBot, pLo, pHi);
    svg +=
      '<text x="' +
      (L + 4) +
      '" y="' +
      (tTop + 12) +
      '" class="sh-pane-title">IMOEX</text>';
    let ip = "";
    hist.forEach(function (p, i) {
      ip += (ip ? "L" : "M") + xAt(i).toFixed(1) + "," + yP(Number(p.imoex)).toFixed(1);
    });
    svg += '<path d="' + ip + '" fill="none" stroke="#2c4a6e" stroke-width="1.6"/>';
    svg += drawPaneFrame(L, iw, W, R, bTop, bBot, 0.4, 1.6);
    svg +=
      '<text x="' +
      (L + 4) +
      '" y="' +
      (bTop + 12) +
      '" class="sh-pane-title">PCR(10) · Put/Call прокси</text>';
    [lo, 1, hi].forEach(function (g) {
      const y = yR(g);
      svg += drawGuideLine(L, W, R, y);
      svg +=
        '<text x="' +
        (L + 2) +
        '" y="' +
        (y - 2) +
        '" class="sh-sent-ax">' +
        fmtNum(g, 1) +
        "</text>";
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
      esc(d1.slice(0, 10)) +
      "</text></svg>";
    const pcrLegend = chartLegend([
      { color: "#2c4a6e", label: "IMOEX" },
      { color: "#111", label: "PCR(10)" },
      { color: "#d4c4a0", label: "уровни 0.8 / 1.0 / 1.2" },
    ]);
    return (
      '<div class="sh-chart-card">' +
      pcrLegend +
      '<div id="isSentimentPcrChartHost" class="sh-chart-host chart-draw-host" data-chart-draw="sentimentPcr"' +
      DRAW_PLOT +
      ">" +
      svg +
      "</div>" +
      '<p class="sh-chart-caption">Выше 1.2 — больше «страха» в потоке (Put), ниже 0.8 — перегрев Call. Это прокси по объёму дней IMOEX.</p></div>'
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