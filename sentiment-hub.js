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

  const SH_DUAL_H = 540;
  const SH_DUAL_W = 720;
  const SH_SEC_H = 250;
  const SH_DUAL_L = 52;
  const SH_DUAL_R = 48;
  const SH_POS_H = 595;
  const SH_POS_L = 52;
  const SH_POS_R = 36;

  function drawPlotAttrs(W, L, R) {
    const xl = L / W;
    const xr = (W - R) / W;
    return (
      ' data-draw-plot-l="' +
      xl.toFixed(4) +
      '" data-draw-plot-r="' +
      xr.toFixed(4) +
      '"'
    );
  }

  function lupaBaseAttr(W, H, L, R) {
    const iw = Math.max(1, W - L - R);
    return (
      " data-lupa-base='" +
      JSON.stringify({ x: L, y: 0, w: iw, h: H, full: W }) +
      "'"
    );
  }

  const DRAW_PLOT = drawPlotAttrs(SH_DUAL_W, SH_DUAL_L, SH_DUAL_R);
  const DRAW_PLOT_CROP = ' data-draw-plot-l="0" data-draw-plot-r="1"';
  const DRAW_PLOT_POS = drawPlotAttrs(SH_DUAL_W, SH_POS_L, SH_POS_R);

  function shPosStackY() {
    return {
      imTop: 26,
      imBot: 216,
      aaTop: 222,
      aaBot: 342,
      naTop: 348,
      naBot: 468,
      ryTop: 474,
      ryBot: 578,
    };
  }

  function shPosStackYFrac() {
    const p = shPosStackY();
    const H = SH_POS_H;
    return {
      priceY0: p.imTop / H,
      priceY1: p.imBot / H,
      aaY0: p.aaTop / H,
      aaY1: p.aaBot / H,
      naY0: p.naTop / H,
      naY1: p.naBot / H,
      ryY0: p.ryTop / H,
      ryY1: p.ryBot / H,
    };
  }
  function shDualPaneY() {
    return { tTop: 44, tBot: 248, bTop: 268, bBot: 512 };
  }
  function shDualYFrac() {
    const p = shDualPaneY();
    const H = SH_DUAL_H;
    return {
      priceY0: p.tTop / H,
      priceY1: p.tBot / H,
      botY0: p.bTop / H,
      botY1: p.bBot / H,
    };
  }
  function shSecYFrac() {
    return { y0: 32 / SH_SEC_H, y1: 228 / SH_SEC_H };
  }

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
    const live = composeContext(bpiMarket(), s, rviSnap());
    if (live && text.indexOf("BPI рынка") < 0) text = (text ? text + ". " : "") + live;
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
      punch: composeContrarianPunch(bpiMarket(), s, rviSnap(), pcrPack()),
    };
  }

  function composeContrarianPunch(mkt, s, rviKpi, pcr) {
    const bpi = mkt && mkt.bpi != null ? Number(mkt.bpi) : null;
    const aaiiZ = s && s.aaii && s.aaii.zone && s.aaii.zone.id;
    const rviZ = (rviPack() || {}).zone;
    const pcrZ = pcr && pcr.zone;
    if (bpi != null && bpi < 45 && (rviZ === "fear" || aaiiZ === "pessimism")) {
      return "Экстремальный пессимизм и страх — контртрендовый контекст: ищите согласование сигналов перед разворотом, а не погоню за падением.";
    }
    if (bpi != null && bpi > 65 && (aaiiZ === "euphoria" || pcrZ === "call_heavy")) {
      return "Эйфория и перекос в коллы — осторожность с новыми лонгами; ширина и опционы часто опережают разворот.";
    }
    if (bpi != null && bpi < 50 && s && s.naaim && s.naaim.zone && s.naaim.zone.id === "low") {
      return "Слабая ширина при осторожных институционалах — рынок без кульминации, но уязвим к негативным новостям.";
    }
    if (pcrZ === "put_heavy" && bpi != null && bpi < 55) {
      return "Put-перевес и слабый BPI — страх в опционах; контрцикл возможен, если ширина перестанет ухудшаться.";
    }
    return "Смешанный режим: читайте BPI, позиционирование FORTS, RVI и PCR вместе — один индикатор не даёт сигнала к сделке.";
  }

  function statusCardsHtml() {
    const mkt = bpiMarket();
    const s = sentimentPack();
    const rvi = rviPack();
    const pcr = pcrPack();
    const plast =
      pcr && pcr.history && pcr.history.length
        ? pcr10Val(pcr.history[pcr.history.length - 1])
        : null;
    const card = function (k, v, sub) {
      return (
        '<div class="sh-stack-card"><div class="sh-stack-k">' +
        esc(k) +
        '</div><div class="sh-stack-v">' +
        esc(v) +
        '</div><div class="sh-stack-s">' +
        esc(sub || "") +
        "</div></div>"
      );
    };
    return (
      '<div class="sh-stack-cards" id="isSentimentStatusCards">' +
      card(
        "BPI MOEX",
        mkt && mkt.bpi != null ? fmtNum(mkt.bpi, 1) + "%" : "—",
        (mkt && mkt.regime) || "P&F buy %"
      ) +
      card(
        "Физлица / Юрлица",
        (s && s.aaii && s.aaii.value != null ? fmtShare(s.aaii.value) : "—") +
          " · " +
          (s && s.naaim && s.naaim.value != null ? fmtNum(s.naaim.value, 1) : "—"),
        ((s && s.aaii && s.aaii.zone && s.aaii.zone.title) || "—") +
          " / " +
          ((s && s.naaim && s.naaim.zone && s.naaim.zone.title) || "—")
      ) +
      card(
        "RVI · страх",
        rvi && rvi.value != null ? fmtNum(rvi.value, 2) : (rviSnap() ? fmtNum(rviSnap().value, 2) : "—"),
        rvi && rvi.zone === "fear"
          ? "зона паники"
          : rvi && rvi.zone === "complacency"
            ? "самоуспокоение"
            : "нейтрально"
      ) +
      card(
        "MIX PCR(10)",
        plast != null ? fmtNum(plast, 2) : "—",
        pcr && pcr.zone === "put_heavy"
          ? "Put-перевес"
          : pcr && pcr.zone === "call_heavy"
            ? "Call-перевес"
            : "поток + OI"
      ) +
      "</div>"
    );
  }

  function verdictHtml(ver) {
    if (!ver) return "";
    return (
      statusCardsHtml() +
      '<div id="isSentimentVerdict" class="sh-verdict" data-code="' +
      esc(ver.code) +
      '">' +
      '<div class="sh-verdict-code">Вердикт сентимента · Swenlin · IMOEX</div>' +
      "<h3>" +
      esc(ver.title) +
      "</h3>" +
      "<p>" +
      esc(ver.text) +
      "</p>" +
      (ver.punch
        ? '<p class="sh-verdict-punch"><strong>Вывод:</strong> ' + esc(ver.punch) + "</p>"
        : "") +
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

  function stripTile(attrs, inner) {
    return (
      '<button type="button" class="sh-tile' +
      (attrs.extraClass ? " " + attrs.extraClass : "") +
      '" data-sh-panel="' +
      esc(attrs.panel) +
      '" title="Открыть график · ' +
      esc(attrs.title || attrs.panel) +
      '" aria-pressed="false">' +
      inner +
      "</button>"
    );
  }

  function stripHtml(mkt, s, rvi) {
    const tiles = [];
    tiles.push(
      stripTile(
        { panel: "breadth", extraClass: "sh-tile--breadth", title: "BPI · ширина" },
        "" +
        '<div class="sh-tile-k">BPI · ширина</div>' +
        '<div class="sh-tile-v">' +
        (mkt && mkt.bpi != null ? fmtNum(mkt.bpi, 1) + "%" : "—") +
        "</div>" +
        '<div class="sh-tile-s">' +
        esc((mkt && mkt.regime) || "P&amp;F buy %") +
        (mkt && mkt.as_of ? " · " + esc(mkt.as_of) : "") +
        "</div>"
      )
    );
    const aaii = s && s.aaii;
    tiles.push(
      stripTile({ panel: "position", title: "Позиционирование · AAII-РФ" }, "" +
        '<div class="sh-tile-k">AAII-РФ · физики</div>' +
        '<div class="sh-tile-v">' +
        (aaii && aaii.value != null ? fmtShare(aaii.value) : "—") +
        "</div>" +
        '<div class="sh-tile-s">' +
        esc((aaii && aaii.zone && aaii.zone.title) || "нет данных") +
        "</div>"
      )
    );
    const naaim = s && s.naaim;
    tiles.push(
      stripTile({ panel: "position", title: "Позиционирование · NAAIM-РФ" }, "" +
        '<div class="sh-tile-k">NAAIM-РФ</div>' +
        '<div class="sh-tile-v">' +
        (naaim && naaim.value != null ? fmtNum(naaim.value, 1) : "—") +
        "</div>" +
        '<div class="sh-tile-s">' +
        esc((naaim && naaim.zone && naaim.zone.title) || "нет данных") +
        "</div>"
      )
    );
    tiles.push(
      stripTile(
        {
          panel: "fear",
          extraClass: rvi ? "" : " sh-tile--soon",
          title: "Страх · RVI",
        },
        "" +
        '<div class="sh-tile-k">RVI · страх</div>' +
        '<div class="sh-tile-v">' +
        (rvi ? fmtNum(rvi.value, 2) : "скоро") +
        "</div>" +
        '<div class="sh-tile-s">' +
        (rvi
          ? esc(rvi.date || "") +
            (rvi.day_pct != null ? " · " + fmtNum(rvi.day_pct, 2) + "%" : "")
          : "панель в этом блоке") +
        "</div>"
      )
    );
    const pcr = pcrPack();
    const plast =
      pcr && pcr.history && pcr.history.length
        ? pcr10Val(pcr.history[pcr.history.length - 1])
        : null;
    tiles.push(
      stripTile({ panel: "pcr", title: "Опционы MIX · PCR" }, "" +
        '<div class="sh-tile-k">PCR(10) · опционы MIX</div>' +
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
        "</div>"
      )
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
      esc(
        kind === "naaim"
          ? "Институционалы (NAAIM-РФ) · доля риска в акциях"
          : "Физики (AAII-РФ) · доля лонгов"
      ) +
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
        const dashCls = it.dash ? " sh-leg-swatch--dash" : "";
        return (
          '<span class="sh-leg-item"><span class="sh-leg-swatch' +
          dashCls +
          '" style="background:' +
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

  function drawGuideLineStyled(L, W, R, y, stroke, dash) {
    return (
      '<line x1="' +
      L +
      '" y1="' +
      y +
      '" x2="' +
      (W - R) +
      '" y2="' +
      y +
      '" stroke="' +
      stroke +
      '" stroke-dasharray="' +
      dash +
      '" stroke-width="1"/>'
    );
  }

  function drawPaneYAxisRight(W, R, top, bot, lo, hi, decimals, suffix) {
    const d = decimals == null ? 0 : decimals;
    const sfx = suffix || "";
    return (
      '<text x="' +
      (W - R + 8) +
      '" y="' +
      (top + 10) +
      '" class="sh-sent-ax sh-sent-ax--right">' +
      fmtNum(hi, d) +
      sfx +
      "</text>" +
      '<text x="' +
      (W - R + 8) +
      '" y="' +
      (bot - 2) +
      '" class="sh-sent-ax sh-sent-ax--right">' +
      fmtNum(lo, d) +
      sfx +
      "</text>"
    );
  }

  function aaiiPaneLimits(hist) {
    let lo = Infinity;
    let hi = -Infinity;
    (hist || []).forEach(function (p) {
      if (p.aaii == null || !Number.isFinite(Number(p.aaii))) return;
      const bull = Number(p.aaii);
      const bear = 100 - bull;
      if (bull < lo) lo = bull;
      if (bear < lo) lo = bear;
      if (bull > hi) hi = bull;
      if (bear > hi) hi = bear;
    });
    if (!Number.isFinite(lo) || !Number.isFinite(hi)) return { lo: 35, hi: 70 };
    const span = hi - lo || 8;
    const pad = Math.max(3.5, span * 0.04);
    lo = Math.max(0, lo - pad);
    hi = Math.min(100, hi + pad);
    if (hi - lo < 8) {
      const mid = (hi + lo) / 2;
      lo = Math.max(0, mid - 4);
      hi = Math.min(100, mid + 4);
    }
    return { lo: lo, hi: hi };
  }

  function aaiiFillSvg(hist, xAt, yAa) {
    const pts = [];
    hist.forEach(function (p, i) {
      if (p.aaii == null || !Number.isFinite(Number(p.aaii))) return;
      const bull = Number(p.aaii);
      const bear = 100 - bull;
      pts.push({
        x: xAt(i),
        yL: yAa(bull),
        yS: yAa(bear),
        dom: bull >= bear ? "g" : "r",
      });
    });
    let out = "";
    let i = 0;
    while (i < pts.length) {
      const dom = pts[i].dom;
      let j = i + 1;
      while (j < pts.length && pts[j].dom === dom) j++;
      const run = pts.slice(i, j);
      if (run.length >= 2) {
        let d = "M" + run[0].x.toFixed(1) + "," + run[0].yL.toFixed(1);
        for (let k = 1; k < run.length; k++) {
          d += "L" + run[k].x.toFixed(1) + "," + run[k].yL.toFixed(1);
        }
        for (let k = run.length - 1; k >= 0; k--) {
          d += "L" + run[k].x.toFixed(1) + "," + run[k].yS.toFixed(1);
        }
        d += "Z";
        const fill = dom === "g" ? "rgba(27, 107, 58, 0.22)" : "rgba(140, 47, 47, 0.2)";
        out += '<path d="' + d + '" fill="' + fill + '" stroke="none"/>';
      }
      i = j;
    }
    return out;
  }

  function hintAaii(bull) {
    const x = Number(bull);
    if (!Number.isFinite(x)) return "";
    if (x < 35) return "ниже 35 — пессимизм физлиц";
    if (x > 75) return "выше 75 — эйфория розницы";
    return "между порогами 35 и 75";
  }

  function hintNaaim(v) {
    const x = Number(v);
    if (!Number.isFinite(x)) return "";
    if (x < 40) return "низкая доля риска в акциях";
    if (x > 80) return "перегрев загрузки";
    return "умеренная загрузка 40–80";
  }

  function hintRydex(v) {
    const x = Number(v);
    if (!Number.isFinite(x)) return "";
    if (x < 30) return "деньги уходят в LQDT";
    if (x > 70) return "перекос в БПИФы на акции";
    return "без сильного перекоса";
  }

  function hintRvi(rvi) {
    const x = Number(rvi);
    if (!Number.isFinite(x)) return "";
    if (x >= 45) return "волатильность высокая — страх";
    if (x <= 32) return "волатильность низкая — спокойствие";
    return "средний уровень волы";
  }

  function kpiBarHtml(items, meta) {
    meta = meta || {};
    const chips = (items || [])
      .map(function (it) {
        const tone = it.tone ? " sh-kpi-chip--" + it.tone : "";
        const fieldAttr = it.field
          ? ' data-kpi-field="' + esc(it.field) + '"'
          : "";
        return (
          '<div class="sh-kpi-chip' +
          tone +
          '"' +
          (it.field ? ' data-kpi-chip="' + esc(it.field) + '"' : "") +
          ">" +
          '<span class="sh-kpi-k">' +
          esc(it.k || "—") +
          "</span>" +
          '<span class="sh-kpi-v"' +
          fieldAttr +
          ">" +
          esc(it.v == null ? "—" : it.v) +
          "</span>" +
          (it.hint
            ? '<span class="sh-kpi-hint" data-kpi-hint="' +
              esc(it.field || "") +
              '">' +
              esc(it.hint) +
              "</span>"
            : "") +
          "</div>"
        );
      })
      .join("");
    const date = meta.asOf
      ? '<span class="sh-kpi-date" data-kpi-date>срез ' +
        esc(String(meta.asOf).slice(0, 10)) +
        "</span>"
      : "";
    const idAttr = meta.barId ? ' id="' + esc(meta.barId) + '"' : "";
    return (
      '<div class="sh-kpi-bar"' +
      idAttr +
      ' role="group" aria-label="текущие значения">' +
      chips +
      date +
      "</div>"
    );
  }

  function chartGraphicBlock(svgOrInner, viewH, stripItems, stripMeta) {
    const graphic =
      String(svgOrInner).indexOf("<svg") === 0
        ? svgOrInner
        : loneSvg(viewH, svgOrInner, viewH);
    return (
      kpiBarHtml(stripItems, stripMeta) +
      '<div class="sh-chart-graphic-wrap chart-draw-stage sh-chart-graphic">' +
      graphic +
      "</div>"
    );
  }

  function movingAvgSeries(hist, key, win) {
    const out = [];
    const buf = [];
    for (let i = 0; i < hist.length; i++) {
      const v = hist[i][key];
      if (v != null && Number.isFinite(Number(v))) {
        buf.push(Number(v));
      }
      if (buf.length > win) buf.shift();
      if (buf.length >= Math.min(win, i + 1)) {
        out.push(buf.reduce(function (a, b) {
          return a + b;
        }, 0) / buf.length);
      } else {
        out.push(null);
      }
    }
    return out;
  }

  function miniCard(
    title,
    lead,
    legendItems,
    svgInner,
    caption,
    stripItems,
    stripMeta,
    drawKey
  ) {
    const asOf = stripMeta && stripMeta.asOf ? String(stripMeta.asOf).slice(0, 10) : "";
    const chartBlock = chartGraphicBlock(svgInner, 132, stripItems || [], stripMeta || {});
    const chartPart = drawKey
      ? '<div class="chart-draw-host sh-mini-draw" data-chart-draw="' +
        esc(drawKey) +
        '"' +
        DRAW_PLOT +
        ">" +
        chartBlock +
        "</div>"
      : chartBlock;
    return (
      '<article class="sh-mini-card"' +
      (drawKey ? ' data-photo-root="1"' : "") +
      (asOf ? ' data-as-of="' + esc(asOf) + '"' : "") +
      ">" +
      '<h4 class="sh-mini-card-h">' +
      esc(title) +
      "</h4>" +
      (lead ? '<p class="sh-mini-card-lead">' + esc(lead) + "</p>" : "") +
      chartLegend(legendItems) +
      chartPart +
      (caption ? '<p class="sh-chart-caption">' + esc(caption) + "</p>" : "") +
      "</article>"
    );
  }

  function loneSvg(H, inner, lupaH) {
    const W = 720;
    return (
      '<svg class="sh-sent-chart sh-mini-chart" viewBox="0 0 ' +
      W +
      " " +
      H +
      '" data-lupa-base=\'{"x":0,"y":0,"w":720,"h":' +
      (lupaH || H) +
      "}\'>" +
      inner +
      "</svg>"
    );
  }

  const PCR_GAUGE_MIN = 0.5;
  const PCR_GAUGE_MAX = 1.85;

  function pcr10Val(row) {
    if (!row) return null;
    if (row.pcr10 != null && row.pcr10 !== "") return Number(row.pcr10);
    if (row.pcr != null && row.pcr !== "") return Number(row.pcr);
    return null;
  }

  function pcrIsProxy(row) {
    if (!row) return true;
    if (row.is_proxy === true || row.is_proxy === "true") return true;
    if (row.is_proxy === false || row.is_proxy === "false") return false;
    return row.source === "imoex_candle_proxy";
  }

  function pcrHistForWidget(hist) {
    return (hist || []).map(function (p) {
      return {
        date: p.date,
        imoex: p.imoex,
        pcr10: pcr10Val(p),
        is_proxy: pcrIsProxy(p),
        put_vol: p.put_vol,
        call_vol: p.call_vol,
        high: p.high,
        low: p.low,
      };
    });
  }

  function mountPcrWidget(pack, opts) {
    opts = opts || {};
    const hostId = opts.chartHostId || "isSentimentPcrChartHost";
    const host = document.getElementById(hostId);
    if (!host || !window.PcrImoexWidget || typeof window.PcrImoexWidget.mount !== "function") {
      return;
    }
    const hist = ((pack && pack.history) || []).filter(function (p) {
      return p && p.date;
    });
    host._pcrWidgetApi = window.PcrImoexWidget.mount(host, {
      rows: pcrHistForWidget(hist),
      hubMode: !opts.showCsvLoad,
    });
  }

  function refreshPcrWidgetLayout() {
    document.querySelectorAll(".sh-pcr-widget-host").forEach(function (host) {
      const api = host._pcrWidgetApi;
      if (!api) return;
      if (typeof api.resetLayout === "function") api.resetLayout();
      if (typeof api.redraw === "function") api.redraw();
    });
  }

  function pcrGaugePct(v) {
    const x = Number(v);
    if (!Number.isFinite(x)) return 50;
    return Math.max(
      0,
      Math.min(100, ((x - PCR_GAUGE_MIN) / (PCR_GAUGE_MAX - PCR_GAUGE_MIN)) * 100)
    );
  }

  function pcrMoodText(v) {
    const x = Number(v);
    if (!Number.isFinite(x)) return { short: "—", long: "нет данных" };
    if (x < 0.85) return { short: "бычий", long: "бычий настрой — перекос в коллы (жадность)" };
    if (x > 1.15) return { short: "медвежий", long: "медвежий настрой — перекос в путы (страх)" };
    return { short: "нейтрально", long: "нейтральный рынок около 1.0" };
  }

  function pcrGaugeHtml(pcr, asOf) {
    const v = pcr == null ? null : Number(pcr);
    const mood = pcrMoodText(v);
    const pct = pcrGaugePct(v);
    const t75 = pcrGaugePct(0.75);
    const t1 = pcrGaugePct(1);
    const t17 = pcrGaugePct(1.7);
    return (
      '<div class="sh-pcr-gauge-card">' +
      '<h4 class="sh-pcr-gauge-title">Коэффициент пут/колл (PCR) · сглаживание 10 дней</h4>' +
      '<div class="sh-pcr-gauge-labels">' +
      '<span class="sh-pcr-g-lbl sh-pcr-g-lbl--bull">Бычий настрой</span>' +
      '<span class="sh-pcr-g-lbl sh-pcr-g-lbl--neut">Нейтральный рынок</span>' +
      '<span class="sh-pcr-g-lbl sh-pcr-g-lbl--bear">Медвежий настрой</span>' +
      "</div>" +
      '<div class="sh-pcr-gauge-track" role="img" aria-label="PCR ' +
      esc(v != null ? fmtNum(v, 2) : "—") +
      '">' +
      '<div class="sh-pcr-gauge-gradient"></div>' +
      '<span class="sh-pcr-gauge-tick" style="left:' +
      t75.toFixed(2) +
      '%"><i></i><em>0,75</em></span>' +
      '<span class="sh-pcr-gauge-tick" style="left:' +
      t1.toFixed(2) +
      '%"><i></i><em>1,0</em></span>' +
      '<span class="sh-pcr-gauge-tick" style="left:' +
      t17.toFixed(2) +
      '%"><i></i><em>1,7</em></span>' +
      (v != null
        ? '<span class="sh-pcr-gauge-needle" style="left:' +
          pct.toFixed(2) +
          '%"><b>' +
          esc(fmtNum(v, 2)) +
          "</b></span>"
        : "") +
      "</div>" +
      '<p class="sh-pcr-gauge-now">Сейчас: <strong>' +
      esc(mood.short) +
      "</strong> — " +
      esc(mood.long) +
      (asOf ? " · срез " + esc(String(asOf).slice(0, 10)) : "") +
      "</p>" +
      '<p class="hint sh-pcr-gauge-hint">Сверху — цена IMOEX, снизу — PCR(10). Цветная шкала здесь — «смысл» уровня; на графике PCR можно включить масштаб по движению.</p>' +
      "</div>"
    );
  }

  function pcrYScale(hist, bTop, bBot) {
    const lo = 0.8;
    const hi = 1.2;
    const recentN = Math.min(hist.length, 140);
    const slice = hist.slice(Math.max(0, hist.length - recentN));
    const vals = slice
      .map(function (p) {
        return p.pcr == null ? null : Number(p.pcr);
      })
      .filter(function (v) {
        return v != null && Number.isFinite(v);
      })
      .sort(function (a, b) {
        return a - b;
      });
    let rLo = 0.7;
    let rHi = 1.35;
    if (vals.length > 8) {
      const q = function (p) {
        return vals[Math.min(vals.length - 1, Math.max(0, Math.floor(p * (vals.length - 1))))];
      };
      rLo = Math.min(0.9, q(0.06));
      rHi = Math.max(1.15, q(0.94));
    }
    rLo = Math.max(0.55, rLo);
    rHi = Math.min(1.8, Math.max(rHi, rLo + 0.22));
    const span = rHi - rLo || 0.5;
    rLo -= span * 0.06;
    rHi += span * 0.06;
    const toY = function (v) {
      return bBot - ((v - rLo) / (rHi - rLo || 1)) * (bBot - bTop);
    };
    return {
      y: toY,
      yClamp: function (v) {
        const c = Math.max(rLo, Math.min(rHi, Number(v)));
        return toY(c);
      },
      rLo: rLo,
      rHi: rHi,
      guides: [lo, 1, hi],
    };
  }

  function drawDivergencePane(divs, xAt, paneScale, paneKey) {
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
      const v1 = paneKey === "aaii" ? mark.fiz1 : mark.inst1;
      const v2 = paneKey === "aaii" ? mark.fiz2 : mark.inst2;
      const scale = paneScale[paneKey];
      if (!scale || v1 == null || v2 == null) return;
      const x1 = xAt(i1);
      const x2 = xAt(i2);
      const y1 = scale.yAt(Number(v1));
      const y2 = scale.yAt(Number(v2));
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
    return out;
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
    const fullHist = ((s && s.history) || []).filter(function (p) {
      return p && p.date;
    });
    const hist = sliceHistByHub(fullHist);
    if (hist.length < 2) return "";
    const W = SH_DUAL_W;
    const H = SH_POS_H;
    const L = SH_POS_L;
    const R = SH_POS_R;
    const iw = W - L - R;
    const pan = shPosStackY();
    const n = hist.length;
    const xAt = function (i) {
      return L + (n <= 1 ? 0 : (i / (n - 1)) * iw);
    };
    const d0 = hist[0].date || "";
    const d1 = hist[n - 1].date || "";
    const divs = Array.isArray(s && s.divergences) ? s.divergences : [];
    const fundSmaRy = movingAvgSeries(hist, "fund_score", 12);

    function paneY(top, bot, v, lo, hi) {
      return bot - ((v - lo) / (hi - lo || 1)) * (bot - top);
    }

    const imVals = hist
      .map(function (p) {
        return Number(p.imoex);
      })
      .filter(function (v) {
        return Number.isFinite(v);
      });
    let imLo = Math.min.apply(null, imVals);
    let imHi = Math.max.apply(null, imVals);
    const imp = (imHi - imLo) * 0.08 || 1;
    imLo -= imp;
    imHi += imp;

    const yIm = function (v) {
      return paneY(pan.imTop, pan.imBot, v, imLo, imHi);
    };
    const aaLim = aaiiPaneLimits(hist);
    const yAa = function (v) {
      return paneY(pan.aaTop, pan.aaBot, v, aaLim.lo, aaLim.hi);
    };
    const yNa = function (v) {
      return paneY(pan.naTop, pan.naBot, v, 0, 100);
    };
    const yRy = function (v) {
      return paneY(pan.ryTop, pan.ryBot, v, 0, 100);
    };

    function paneSep(y) {
      return (
        '<line x1="' +
        L +
        '" y1="' +
        y +
        '" x2="' +
        (W - R) +
        '" y2="' +
        y +
        '" stroke="#d8cdb4" stroke-width="0.8"/>'
      );
    }

    let svg =
      '<svg class="sh-sent-chart bp-svg sh-pos-pring-stack" preserveAspectRatio="xMidYMid meet" viewBox="0 0 ' +
      W +
      " " +
      H +
      '"' +
      lupaBaseAttr(W, H, L, R) +
      ">";

    svg += drawPaneFrame(L, iw, W, R, pan.imTop, pan.imBot, imLo, imHi);
    svg +=
      '<text x="' +
      (L + 4) +
      '" y="' +
      (pan.imTop + 12) +
      '" class="sh-pane-title">IMOEX · цена</text>';
    let imPath = "";
    hist.forEach(function (p, i) {
      if (p.imoex == null || !Number.isFinite(Number(p.imoex))) return;
      imPath +=
        (imPath ? "L" : "M") +
        xAt(i).toFixed(1) +
        "," +
        yIm(Number(p.imoex)).toFixed(1);
    });
    if (imPath) {
      svg += '<path d="' + imPath + '" fill="none" stroke="#2c4a6e" stroke-width="1.8"/>';
    }

    svg += paneSep(pan.aaTop);
    svg += drawPaneFrame(L, iw, W, R, pan.aaTop, pan.aaBot, aaLim.lo, aaLim.hi);
    svg += drawPaneYAxisRight(W, R, pan.aaTop, pan.aaBot, aaLim.lo, aaLim.hi, 1, "%");
    svg +=
      '<text x="' +
      (L + 4) +
      '" y="' +
      (pan.aaTop + 12) +
      '" class="sh-pane-title">Физики (AAII-РФ) · лонги / шорты %</text>';
    if (50 >= aaLim.lo && 50 <= aaLim.hi) {
      svg += drawGuideLineStyled(L, W, R, yAa(50), "#5c6b7a", "6 4");
      svg +=
        '<text x="' +
        (W - R + 8) +
        '" y="' +
        (yAa(50) + 3).toFixed(1) +
        '" class="sh-sent-ax sh-sent-ax--right sh-sent-ax--eq">50%</text>';
    }
    svg += aaiiFillSvg(hist, xAt, yAa);
    let bullPath = "";
    let bearPath = "";
    hist.forEach(function (p, i) {
      const bull = p.aaii == null ? null : Number(p.aaii);
      if (bull == null || !Number.isFinite(bull)) return;
      const bear = 100 - bull;
      const x = xAt(i).toFixed(1);
      bullPath += (bullPath ? "L" : "M") + x + "," + yAa(bull).toFixed(1);
      bearPath += (bearPath ? "L" : "M") + x + "," + yAa(bear).toFixed(1);
    });
    if (bullPath) {
      svg += '<path d="' + bullPath + '" fill="none" stroke="#1b6b3a" stroke-width="2"/>';
    }
    if (bearPath) {
      svg +=
        '<path d="' + bearPath + '" fill="none" stroke="#8c2f2f" stroke-width="2" stroke-dasharray="5 3"/>';
    }
    svg += drawDivergencePane(divs, xAt, { aaii: { yAt: yAa } }, "aaii");

    svg += paneSep(pan.naTop);
    svg += drawPaneFrame(L, iw, W, R, pan.naTop, pan.naBot, 0, 100);
    svg +=
      '<text x="' +
      (L + 4) +
      '" y="' +
      (pan.naTop + 12) +
      '" class="sh-pane-title">Институционалы (NAAIM-РФ) · доля риска %</text>';
    svg += drawGuideLine(L, W, R, yNa(80));
    svg += drawGuideLine(L, W, R, yNa(40));
    const friIdx = [];
    hist.forEach(function (p, i) {
      if (!isFridayISO(p.date) && i !== n - 1) return;
      if (p.naaim == null || !Number.isFinite(Number(p.naaim))) return;
      friIdx.push(i);
    });
    const friN = Math.max(1, friIdx.length);
    const bw = Math.max(2.4, Math.min(12, (iw / friN) * 0.58));
    let friTrend = "";
    friIdx.forEach(function (i) {
      const p = hist[i];
      const v = Math.max(0, Math.min(100, Number(p.naaim)));
      const x = xAt(i);
      const y = yNa(v);
      const h = Math.max(1, pan.naBot - y);
      const col = barColor("naaim", v);
      svg +=
        '<rect x="' +
        (x - bw / 2).toFixed(1) +
        '" y="' +
        y.toFixed(1) +
        '" width="' +
        bw.toFixed(1) +
        '" height="' +
        h.toFixed(1) +
        '" fill="' +
        col +
        '" opacity="0.9" rx="1"><title>' +
        esc(p.date + " · доля риска " + fmtNum(v, 1)) +
        "</title></rect>";
      friTrend += (friTrend ? "L" : "M") + x.toFixed(1) + "," + (y + 1).toFixed(1);
    });
    if (friTrend && friIdx.length > 2) {
      svg +=
        '<path d="' +
        friTrend +
        '" fill="none" stroke="#2c4a6e" stroke-width="1" stroke-dasharray="3 2" opacity="0.55"/>';
    }
    svg += drawDivergencePane(divs, xAt, { naaim: { yAt: yNa } }, "naaim");

    svg += paneSep(pan.ryTop);
    svg += drawPaneFrame(L, iw, W, R, pan.ryTop, pan.ryBot, 0, 100);
    svg +=
      '<text x="' +
      (L + 4) +
      '" y="' +
      (pan.ryTop + 12) +
      '" class="sh-pane-title">Поток акции vs кэш (Rydex-аналог) · сырой + SMA(12)</text>';
    let rawPath = "";
    let smaPath = "";
    hist.forEach(function (p, i) {
      const v = p.fund_score == null ? null : Number(p.fund_score);
      if (v == null || !Number.isFinite(v)) return;
      rawPath +=
        (rawPath ? "L" : "M") + xAt(i).toFixed(1) + "," + yRy(v).toFixed(1);
      const sm = fundSmaRy[i];
      if (sm != null) {
        smaPath +=
          (smaPath ? "L" : "M") + xAt(i).toFixed(1) + "," + yRy(sm).toFixed(1);
      }
    });
    if (rawPath) {
      svg +=
        '<path d="' + rawPath + '" fill="none" stroke="#6b4fa0" stroke-width="0.9" opacity="0.45"/>';
    }
    if (smaPath) {
      svg +=
        '<path d="' + smaPath + '" fill="none" stroke="#6b4fa0" stroke-width="1.7"/>';
    }
    svg +=
      '<text x="' +
      L +
      '" y="' +
      (H - 6) +
      '" class="bp-axis">' +
      esc(d0.slice(0, 10)) +
      '</text><text x="' +
      (W - R - 78) +
      '" y="' +
      (H - 6) +
      '" text-anchor="end" class="bp-axis">' +
      esc(d1.slice(0, 10)) +
      "</text></svg>";

    const asOf = d1.slice(0, 10);
    const rySma =
      fundSmaRy[n - 1] != null ? fundSmaRy[n - 1] : hist[n - 1].fund_score;
    const lastAaii = hist[n - 1].aaii;
    const bearPct =
      lastAaii == null ? null : fmtShare(100 - Number(lastAaii));
    const posStrip = [
      {
        k: "IMOEX",
        field: "imoex",
        v: fmtNum(hist[n - 1].imoex, 0),
        hint: "панель 1",
        tone: "price",
      },
      {
        k: "лонги",
        field: "aaii",
        v: fmtShare(lastAaii),
        hint: hintAaii(lastAaii),
        tone: "aaii",
      },
      {
        k: "шорты",
        field: "bear",
        v: bearPct,
        hint: "дополнение к 100%",
        tone: "aaii-bear",
      },
      {
        k: "риск %",
        field: "naaim",
        v: fmtNum(hist[n - 1].naaim, 1),
        hint: hintNaaim(hist[n - 1].naaim),
        tone: "naaim",
      },
      {
        k: "SMA12",
        field: "rydex",
        v: fmtNum(rySma, 1),
        hint: hintRydex(rySma),
        tone: "rydex",
      },
    ];
    const posLegend = chartLegend([
      { color: "#2c4a6e", label: "IMOEX" },
      { color: "#1b6b3a", label: "лонги %" },
      { color: "#8c2f2f", label: "шорты %" },
      { color: "#6b4fa0", label: "Rydex SMA(12)" },
    ]);

    return (
      '<div id="isSentimentChartHost" class="sh-position-charts">' +
      '<div class="sh-chart-card sh-position-pring-card">' +
      '<h4 class="sh-subpane-h">Позиционирование · стек Принга (IMOEX + AAII + NAAIM + Rydex)</h4>' +
      posLegend +
      '<div class="sh-chart-host chart-draw-host sh-chart-host--pring" data-chart-draw="sentimentPosition" data-draw-slice-native="1" data-photo-root="1" data-kpi-bar-id="isPositionKpiBar" data-as-of="' +
      esc(asOf) +
      '"' +
      DRAW_PLOT_POS +
      ">" +
      chartGraphicBlock(svg, H, posStrip, { asOf: asOf, barId: "isPositionKpiBar" }) +
      "</div>" +
      '<p class="sh-chart-caption sh-position-caption">Единая ось дат и перекрестие на всех четырёх панелях. Инструменты рисования — на панели IMOEX.</p>' +
      "</div></div>"
    );
  }

  function adChartHtml(ad, opts) {
    opts = opts || {};
    const chartHostId = opts.chartHostId || "isSentimentAdChartHost";
    const hist = ((ad && ad.history) || []).filter(function (p) {
      return p && p.date;
    });
    if (hist.length < 2) return "";
    const W = SH_DUAL_W;
    const H = SH_DUAL_H;
    const L = 52;
    const R = 48;
    const iw = W - L - R;
    const n = hist.length;
    const xAt = function (i) {
      return L + (n <= 1 ? 0 : (i / (n - 1)) * iw);
    };
    const dp = shDualPaneY();
    const tTop = dp.tTop;
    const tBot = dp.tBot;
    const bTop = dp.bTop;
    const bBot = dp.bBot;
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
      '<svg class="sh-sent-chart bp-svg bp-dual" preserveAspectRatio="xMidYMid meet" viewBox="0 0 ' +
      W +
      " " +
      H +
      '"' +
      lupaBaseAttr(W, H, L, R) +
      ">";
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
    if (hist.length) {
      const lastP = hist[hist.length - 1];
      const li = hist.length - 1;
      svg +=
        '<circle cx="' +
        xAt(li).toFixed(1) +
        '" cy="' +
        yP(Number(lastP.imoex)).toFixed(1) +
        '" r="3.2" fill="#2c4a6e"/>';
      svg +=
        '<circle cx="' +
        xAt(li).toFixed(1) +
        '" cy="' +
        yA(Number(lastP.ad)).toFixed(1) +
        '" r="3.2" fill="#1b6b3a"/>';
    }
    svg +=
      '<text x="' +
      L +
      '" y="' +
      (H - 6) +
      '" class="bp-axis">' +
      esc(d0.slice(0, 10)) +
      '</text><text x="' +
      (W - R - 78) +
      '" y="' +
      (H - 6) +
      '" text-anchor="end" class="bp-axis">' +
      esc(d1.slice(0, 10)) +
      "</text></svg>";
  const adLegend = chartLegend([
      { color: "#2c4a6e", label: "IMOEX" },
      { color: "#1b6b3a", label: "линия A/D" },
    ]);
    const adLast = hist[hist.length - 1];
    const adStrip = [
      {
        k: "IMOEX",
        v: fmtNum(adLast.imoex, 0),
        hint: "верхняя панель",
        tone: "price",
      },
      {
        k: "A/D",
        v: fmtNum(adLast.ad, 0),
        hint: "кумул. adv−dec",
        tone: "ad",
      },
    ];
    return (
      adLegend +
      '<div id="' +
      chartHostId +
      '" class="sh-chart-host chart-draw-host sh-chart-host--dual" data-chart-draw="sentimentAd"' +
      ' data-photo-root="1" data-as-of="' +
      esc(d1.slice(0, 10)) +
      '"' +
      DRAW_PLOT +
      ">" +
      chartGraphicBlock(svg, H, adStrip, { asOf: d1 }) +
      "</div>"
    );
  }

  function adPressureCaption(ad) {
    const hist = ((ad && ad.history) || []).filter(function (p) {
      return p && p.date;
    });
    if (!hist.length) {
      return "Если IMOEX растёт, а зелёная A/D падает — участие рынка слабое. Сверяйте с BPI ниже.";
    }
    const last = hist[hist.length - 1];
    const net = last.net != null ? Number(last.net) : ad.last_net;
    let who = "поток ровный";
    if (net > 0) who = "в последнюю сессию давят покупатели, чистый поток +" + net;
    else if (net < 0) who = "в последнюю сессию давят продавцы, чистый поток " + net;
    if (last.adv != null && last.dec != null) {
      who += " (выросли " + last.adv + ", упали " + last.dec + ")";
    }
    return (
      who +
      ". Если IMOEX растёт, а зелёная A/D падает — индекс тянут отдельные бумаги, широкий рынок не подтверждает рост. Сверяйте с BPI ниже."
    );
  }

  function adBreadthHtml(ad, opts) {
    if (!ad || !ad.ok) {
      return '<p class="hint">MOEX A/D — нет данных при сборке.</p>';
    }
    return (
      '<div class="sh-ad-block sh-chart-card">' +
      '<h4 class="sh-subpane-h">Ширина Zweig · A/D перед BPI</h4>' +
      adChartHtml(ad, opts) +
      '<p class="sh-chart-caption">' +
      adPressureCaption(ad) +
      "</p>" +
      "</div>"
    );
  }

  function pcrChartHtml(pack, opts) {
    opts = opts || {};
    const chartHostId = opts.chartHostId || "isSentimentPcrChartHost";
    const cardId = opts.cardId || "isSentimentPcrChartCard";
    const hist = ((pack && pack.history) || []).filter(function (p) {
      return p && p.date;
    });
    if (hist.length < 2) return '<p class="hint">Нет истории PCR.</p>';
    const d1 = hist[hist.length - 1].date;
    const lastRow = hist[hist.length - 1];
    const lastPcr = pcr10Val(lastRow);
    const pcrLegend = chartLegend([
      { color: "#2c4a6e", label: "IMOEX" },
      { color: "#5c1a66", label: "PCR(10) прокси", dash: true },
      { color: "#111", label: "PCR(10) MIX" },
    ]);
    const pcrStrip = [
      {
        k: "IMOEX",
        v: fmtNum(lastRow.imoex != null ? lastRow.imoex : lastRow.close_imoex, 0),
        hint: "верхняя панель",
        tone: "price",
      },
      {
        k: "PCR(10)",
        v: lastPcr != null ? fmtNum(lastPcr, 2) : "—",
        hint: pcrMoodText(lastPcr).short,
        tone: "pcr",
      },
    ];
    const cap =
      "Верх — цена IMOEX, низ — PCR(10). Пунктир — прокси, сплошная — MIX. Цветная шкала выше подсказывает смысл уровней.";
    return (
      '<div id="' +
      cardId +
      '" class="sh-chart-card sh-pcr-chart-card chart-draw-host" data-chart-draw="sentimentPcr" data-chart-engine="pcr" data-photo-root="1" data-as-of="' +
      esc(String(d1).slice(0, 10)) +
      '"' +
      DRAW_PLOT +
      ">" +
      '<h4 class="sh-subpane-h sh-pcr-chart-h">IMOEX + PCR(10)</h4>' +
      pcrGaugeHtml(lastPcr, d1) +
      pcrLegend +
      kpiBarHtml(pcrStrip, { asOf: d1 }) +
      '<div class="sh-chart-graphic-wrap chart-draw-stage sh-chart-graphic sh-pcr-stage-wrap">' +
      '<div id="' +
      chartHostId +
      '" class="sh-pcr-widget-host"></div>' +
      "</div>" +
      '<p class="sh-chart-caption">' +
      esc(cap) +
      "</p></div>"
    );
  }

  function pcrPanelHtml(pack, opts) {
    opts = opts || {};
    const readoutId = opts.readoutId || "isSentimentPcrReadout";
    const chartHostId = opts.chartHostId || "isSentimentPcrChartHost";
    const cardId = opts.cardId || "isSentimentPcrChartCard";
    const clipId =
      opts.clipId ||
      (chartHostId === "isSentimentPcrChartHost" ? "shPcrClip" : chartHostId + "Clip");
    if (!pack || !pack.ok) {
      return '<p class="hint">Нет PCR. Пересоберите дашборд.</p>';
    }
    let note = "нейтрально";
    if (pack.zone === "put_heavy") note = "Put-перевес";
    else if (pack.zone === "call_heavy") note = "Call-перевес";
    return (
      '<div class="sh-pcr-wrap">' +
      '<div id="' +
      readoutId +
      '"></div>' +
      '<p class="sh-foot sh-foot--pcr">' +
      esc(pack.note || "") +
      (note ? ' · зона: <strong>' + esc(note) + "</strong>" : "") +
      "</p>" +
      pcrChartHtml(pack, {
        chartHostId: chartHostId,
        clipId: clipId,
        cardId: cardId,
      }) +
      "</div>"
    );
  }

  function fearChartHtml(pack) {
    const hist = ((pack && pack.history) || []).filter(function (p) {
      return p && p.date;
    });
    if (hist.length < 2) return '<p class="hint">Нет истории RVI.</p>';
    const W = SH_DUAL_W;
    const H = SH_DUAL_H;
    const L = 52;
    const R = 48;
    const iw = W - L - R;
    const dpF = shDualPaneY();
    const tTop = dpF.tTop;
    const tBot = dpF.tBot;
    const bTop = dpF.bTop;
    const bBot = dpF.bBot;
    const n = hist.length;
    const d0 = hist[0].date;
    const d1 = hist[n - 1].date;
    const xAt = function (i) {
      return L + (n <= 1 ? 0 : (i / (n - 1)) * iw);
    };

    const px = hist.map(function (p) {
      return Number(p.imoex);
    });
    let pLo = Math.min.apply(null, px);
    let pHi = Math.max.apply(null, px);
    const padP = (pHi - pLo) * 0.08 || 1;
    pLo -= padP;
    pHi += padP;
    const yPx = function (v) {
      return tBot - ((v - pLo) / (pHi - pLo || 1)) * (tBot - tTop);
    };

    const rv = hist.map(function (p) {
      return Number(p.rvi);
    });
    let rLo = Math.min.apply(null, rv);
    let rHi = Math.max.apply(null, rv);
    const padR = (rHi - rLo) * 0.15 || 2;
    const rMin = rLo - padR;
    const rMax = rHi + padR;
    const yRviInv = function (v) {
      return bTop + ((rMax - v) / (rMax - rMin || 1)) * (bBot - bTop);
    };

    let svg =
      '<svg class="sh-sent-chart bp-svg bp-dual" preserveAspectRatio="xMidYMid meet" viewBox="0 0 ' +
      W +
      " " +
      H +
      '"' +
      lupaBaseAttr(W, H, L, R) +
      ">";
    svg += drawPaneFrame(L, iw, W, R, tTop, tBot, pLo, pHi);
    svg +=
      '<text x="' +
      (L + 4) +
      '" y="' +
      (tTop + 12) +
      '" class="sh-pane-title">IMOEX · цена</text>';
    let dPx = "";
    hist.forEach(function (p, i) {
      if (p.imoex == null) return;
      dPx += (dPx ? "L" : "M") + xAt(i).toFixed(1) + "," + yPx(Number(p.imoex)).toFixed(1);
    });
    if (dPx) {
      svg += '<path d="' + dPx + '" fill="none" stroke="#2c4a6e" stroke-width="1.8"/>';
    }
    svg +=
      '<clipPath id="shFearRviClip"><rect x="' +
      L +
      '" y="' +
      bTop +
      '" width="' +
      iw +
      '" height="' +
      (bBot - bTop) +
      '"/></clipPath>';
    svg += drawPaneFrame(L, iw, W, R, bTop, bBot, rMax, rMin);
    svg +=
      '<text x="' +
      (L + 4) +
      '" y="' +
      (bTop + 12) +
      '" class="sh-pane-title">RVI · ↑ самоуспокоение · страх ↓</text>';
    let bbPath = "";
    hist.forEach(function (p, i) {
      if (p.bb_upper == null) return;
      bbPath +=
        (bbPath ? " L" : "M") +
        xAt(i).toFixed(1) +
        "," +
        yRviInv(Number(p.bb_upper)).toFixed(1);
    });
    for (let i = hist.length - 1; i >= 0; i--) {
      const p = hist[i];
      if (p.bb_lower == null) continue;
      bbPath += " L" + xAt(i).toFixed(1) + "," + yRviInv(Number(p.bb_lower)).toFixed(1);
    }
    svg += '<g clip-path="url(#shFearRviClip)">';
    if (bbPath) {
      svg +=
        '<path d="' + bbPath + ' Z" fill="rgba(124,58,237,0.18)" stroke="rgba(124,58,237,0.35)" stroke-width="0.6"/>';
    }
    let dSma = "";
    let dRvi = "";
    hist.forEach(function (p, i) {
      const x = xAt(i).toFixed(1);
      if (p.sma20 != null) {
        dSma += (dSma ? "L" : "M") + x + "," + yRviInv(Number(p.sma20)).toFixed(1);
      }
      if (p.rvi != null) {
        dRvi += (dRvi ? "L" : "M") + x + "," + yRviInv(Number(p.rvi)).toFixed(1);
      }
    });
    if (dSma) {
      svg +=
        '<path d="' +
        dSma +
        '" fill="none" stroke="#7c3aed" stroke-width="1.2" stroke-dasharray="5 3"/>';
    }
    if (dRvi) {
      svg += '<path d="' + dRvi + '" fill="none" stroke="#1565c0" stroke-width="1.8"/>';
    }
    svg += "</g>";
    svg +=
      '<text x="' +
      L +
      '" y="' +
      (H - 6) +
      '" class="bp-axis">' +
      esc(d0.slice(0, 10)) +
      '</text><text x="' +
      (W - R - 78) +
      '" y="' +
      (H - 6) +
      '" text-anchor="end" class="bp-axis">' +
      esc(d1.slice(0, 10)) +
      "</text></svg>";

    const last = hist[n - 1];
    const asOfFear = d1.slice(0, 10);
    const fearMeta = { asOf: asOfFear };
    const fearLegend = chartLegend([
      { color: "#2c4a6e", label: "IMOEX" },
      { color: "#1565c0", label: "RVI" },
      { color: "#7c3aed", label: "SMA(20)" },
      { color: "rgba(124,58,237,0.35)", label: "полосы BB" },
    ]);
    const fearStrip = [
      {
        k: "IMOEX",
        v: fmtNum(last.imoex, 0),
        hint: "верхняя панель",
        tone: "price",
      },
      {
        k: "RVI",
        v: fmtNum(last.rvi, 1),
        hint: hintRvi(last.rvi),
        tone: "rvi",
      },
      {
        k: "SMA20",
        v: last.sma20 != null ? fmtNum(last.sma20, 1) : "—",
        hint: "средняя волатильность",
        tone: "rvi-sma",
      },
    ];

    return (
      '<div class="sh-chart-card sh-fear-chart-card">' +
      '<h4 class="sh-subpane-h">IMOEX + индекс страха RVI</h4>' +
      fearLegend +
      '<div id="isSentimentFearChartHost" class="sh-chart-host chart-draw-host sh-chart-host--dual" data-chart-draw="sentimentFear" data-photo-root="1" data-as-of="' +
      esc(asOfFear) +
      '"' +
      DRAW_PLOT +
      ">" +
      chartGraphicBlock(svg, H, fearStrip, fearMeta) +
      "</div>" +
      '<p class="sh-chart-caption">Низкая волатильность у верха нижней панели — самоуспокоение; если IMOEX на хаях при «спокойном» RVI — рынок уязвим к шоку.</p>' +
      "</div>"
    );
  }

  function fearPanelHtml(pack, opts) {
    opts = opts || {};
    const readoutId = opts.readoutId || "isSentimentFearReadout";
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
      '<div id="' +
      readoutId +
      '"></div>' +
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
      "</div>"
    );
  }

  const HUB_PER_FRAC = { "6m": 0.16, "1y": 0.32, all: 1 };

  function hubPeriodKey() {
    const b = document.querySelector(
      "#shHubPeriod [data-sh-hub-per].active, #isSentimentHub [data-sh-hub-per].active"
    );
    return (b && b.getAttribute("data-sh-hub-per")) || "1y";
  }

  function sliceHistByHub(hist) {
    const rows = (hist || []).filter(function (p) {
      return p && p.date;
    });
    const n = rows.length;
    if (n < 2) return rows;
    const per = hubPeriodKey();
    const frac = HUB_PER_FRAC[per] != null ? HUB_PER_FRAC[per] : HUB_PER_FRAC["1y"];
    const keep = Math.max(2, Math.ceil(n * frac));
    return rows.slice(Math.max(0, n - keep));
  }

  function pivotOhlcFromHist(hist, mode) {
    const slice =
      mode === "month" ? sliceHistByHub(hist).slice(-22) : sliceHistByHub(hist).slice(-5);
    if (!slice.length) return null;
    let hi = -Infinity;
    let lo = Infinity;
    slice.forEach(function (p) {
      const px = Number(p.imoex != null ? p.imoex : p.close_imoex);
      if (!Number.isFinite(px)) return;
      if (px > hi) hi = px;
      if (px < lo) lo = px;
    });
    const c = Number(slice[slice.length - 1].imoex != null ? slice[slice.length - 1].imoex : slice[slice.length - 1].close_imoex);
    if (!Number.isFinite(hi) || !Number.isFinite(lo) || !Number.isFinite(c)) return null;
    return { h: hi, l: lo, c: c };
  }

  function drawPrefPivotMode(key) {
    try {
      const prefs = JSON.parse(localStorage.getItem("sentimentHubDrawPrefs") || "{}");
      return (prefs[key] && prefs[key].pivot) || "week";
    } catch (e) {
      return "week";
    }
  }

  function pricePaneFromImoex(hist, y0, y1) {
    const rows = sliceHistByHub(hist);
    const vals = rows
      .map(function (p) {
        return Number(p.imoex != null ? p.imoex : p.close_imoex);
      })
      .filter(function (v) {
        return Number.isFinite(v);
      });
    if (!vals.length) return null;
    let lo = Math.min.apply(null, vals);
    let hi = Math.max.apply(null, vals);
    const pad = (hi - lo) * 0.08 || 1;
    lo -= pad;
    hi += pad;
    return { y0: y0, y1: y1, lo: lo, hi: hi };
  }

  function wireDrawMeta(host) {
    if (!host) return;
    const key = host.getAttribute("data-chart-draw") || "";
    if (key === "sentimentAd") {
      const ad = adPack();
      const hist = ((ad && ad.history) || []).filter(function (p) {
        return p && p.date;
      });
      const df = shDualYFrac();
      host.setAttribute("data-draw-value-d", "0");
      host._drawPanePrice = pricePaneFromImoex(hist, df.priceY0, df.priceY1);
      host._drawYAt = function (yNorm) {
        const panes = [
          { y0: df.priceY0, y1: df.priceY1, lo: host._drawPanePrice.lo, hi: host._drawPanePrice.hi },
          {
            y0: df.botY0,
            y1: df.botY1,
            lo: (function () {
              const sl = sliceHistByHub(hist);
              const vs = sl.map(function (p) {
                return Number(p.ad);
              });
              let aLo = Math.min.apply(null, vs);
              let aHi = Math.max.apply(null, vs);
              const ap = (aHi - aLo) * 0.06 || 1;
              return aLo - ap;
            })(),
            hi: (function () {
              const sl = sliceHistByHub(hist);
              const vs = sl.map(function (p) {
                return Number(p.ad);
              });
              let aLo = Math.min.apply(null, vs);
              let aHi = Math.max.apply(null, vs);
              const ap = (aHi - aLo) * 0.06 || 1;
              return aHi + ap;
            })(),
          },
        ];
        for (let i = 0; i < panes.length; i++) {
          const p = panes[i];
          if (yNorm >= p.y0 && yNorm <= p.y1) {
            const t = 1 - (yNorm - p.y0) / (p.y1 - p.y0 || 1);
            return p.lo + t * (p.hi - p.lo);
          }
        }
        return null;
      };
      host._drawCrosshairSeries = {
        get n() {
          return sliceHistByHub(hist).length;
        },
        format: function (i) {
          const row = sliceHistByHub(hist)[i];
          if (!row) return "";
          return (
            "<b>" +
            esc(row.date) +
            "</b><br>IMOEX " +
            fmtNum(row.imoex, 0) +
            "<br>A/D " +
            fmtNum(row.ad, 0)
          );
        },
      };
      host._drawPivotOhlc = function () {
        return pivotOhlcFromHist(hist, drawPrefPivotMode(key));
      };
      return;
    }
    if (key === "sentimentPcr") {
      const pack = pcrPack();
      const hist = ((pack && pack.history) || []).filter(function (p) {
        return p && p.date;
      });
      const dfP = shDualYFrac();
      host.setAttribute("data-draw-value-d", "0");
      host._drawPanePrice = pricePaneFromImoex(hist, dfP.priceY0, dfP.priceY1);
      host._drawCrosshairSeries = {
        get n() {
          return sliceHistByHub(hist).length;
        },
        format: function (i) {
          const row = sliceHistByHub(hist)[i];
          if (!row) return "";
          const pcr = pcr10Val(row);
          return (
            "<b>" +
            esc(row.date) +
            "</b><br>IMOEX " +
            fmtNum(row.imoex != null ? row.imoex : row.close_imoex, 0) +
            "<br>PCR(10) " +
            (pcr != null ? fmtNum(pcr, 3) : "—")
          );
        },
      };
      host._drawPivotOhlc = function () {
        return pivotOhlcFromHist(hist, drawPrefPivotMode(key));
      };
      return;
    }
    if (key === "sentimentFear") {
      const pack = rviPack();
      const hist = ((pack && pack.history) || []).filter(function (p) {
        return p && p.date;
      });
      const dfF = shDualYFrac();
      host.setAttribute("data-draw-value-d", "0");
      host._drawPanePrice = pricePaneFromImoex(hist, dfF.priceY0, dfF.priceY1);
      host._drawYAt = function (yNorm) {
        const rv = sliceHistByHub(hist).map(function (p) {
          return Number(p.rvi);
        });
        let rLo = Math.min.apply(null, rv);
        let rHi = Math.max.apply(null, rv);
        const padR = (rHi - rLo) * 0.15 || 2;
        const rMin = rLo - padR;
        const rMax = rHi + padR;
        const panes = [
          {
            y0: dfF.priceY0,
            y1: dfF.priceY1,
            lo: host._drawPanePrice.lo,
            hi: host._drawPanePrice.hi,
          },
          { y0: dfF.botY0, y1: dfF.botY1, lo: rMin, hi: rMax, inv: true },
        ];
        for (let i = 0; i < panes.length; i++) {
          const p = panes[i];
          if (yNorm >= p.y0 && yNorm <= p.y1) {
            const t = 1 - (yNorm - p.y0) / (p.y1 - p.y0 || 1);
            if (p.inv) {
              return p.hi - t * (p.hi - p.lo);
            }
            return p.lo + t * (p.hi - p.lo);
          }
        }
        return null;
      };
      host._drawCrosshairSeries = {
        get n() {
          return sliceHistByHub(hist).length;
        },
        format: function (i) {
          const row = sliceHistByHub(hist)[i];
          if (!row) return "";
          return (
            "<b>" +
            esc(row.date) +
            "</b><br>IMOEX " +
            fmtNum(row.imoex, 0) +
            "<br>RVI " +
            fmtNum(row.rvi, 2) +
            (row.sma20 != null ? "<br>SMA20 " + fmtNum(row.sma20, 2) : "")
          );
        },
      };
      host._drawPivotOhlc = function () {
        return pivotOhlcFromHist(hist, drawPrefPivotMode(key));
      };
      return;
    }
    if (key === "sentimentPosition") {
      const s = sentimentPack();
      const hist = sliceHistByHub(
        ((s && s.history) || []).filter(function (p) {
          return p && p.date;
        })
      );
      const dfPo = shPosStackYFrac();
      const fundSmaRy = movingAvgSeries(hist, "fund_score", 12);
      host.setAttribute("data-draw-value-d", "0");
      host._drawPanePrice = pricePaneFromImoex(hist, dfPo.priceY0, dfPo.priceY1);
      const aaLimMeta = aaiiPaneLimits(hist);
      host._aaiiPaneLimits = aaLimMeta;
      host._drawYAt = function (yNorm) {
        const aaR = host._aaiiPaneLimits || aaLimMeta;
        const panes = [
          {
            y0: dfPo.priceY0,
            y1: dfPo.priceY1,
            lo: host._drawPanePrice.lo,
            hi: host._drawPanePrice.hi,
          },
          { y0: dfPo.aaY0, y1: dfPo.aaY1, lo: aaR.lo, hi: aaR.hi },
          { y0: dfPo.naY0, y1: dfPo.naY1, lo: 0, hi: 100 },
          { y0: dfPo.ryY0, y1: dfPo.ryY1, lo: 0, hi: 100 },
        ];
        for (let i = 0; i < panes.length; i++) {
          const p = panes[i];
          if (yNorm >= p.y0 && yNorm <= p.y1) {
            const t = 1 - (yNorm - p.y0) / (p.y1 - p.y0 || 1);
            return p.lo + t * (p.hi - p.lo);
          }
        }
        return null;
      };
      host._drawCrosshairSeries = {
        get n() {
          return hist.length;
        },
        format: function (i) {
          const row = hist[i];
          if (!row) return "";
          const sm = fundSmaRy[i] != null ? fundSmaRy[i] : row.fund_score;
          const bear =
            row.aaii == null ? null : fmtShare(100 - Number(row.aaii));
          return (
            "<b>" +
            esc(row.date) +
            "</b><br>IMOEX " +
            fmtNum(row.imoex, 0) +
            "<br>лонги " +
            fmtShare(row.aaii) +
            (bear != null ? " · шорты " + bear : "") +
            "<br>риск % " +
            fmtNum(row.naaim, 1) +
            "<br>Rydex " +
            fmtNum(sm, 1)
          );
        },
      };
      host._drawKpiUpdate = function (i) {
        const row = hist[i];
        const barId = host.getAttribute("data-kpi-bar-id");
        const bar = barId ? document.getElementById(barId) : null;
        if (!row || !bar) return;
        const sm = fundSmaRy[i] != null ? fundSmaRy[i] : row.fund_score;
        const bear = row.aaii == null ? null : fmtShare(100 - Number(row.aaii));
        const fields = {
          imoex: fmtNum(row.imoex, 0),
          aaii: fmtShare(row.aaii),
          bear: bear,
          naaim: fmtNum(row.naaim, 1),
          rydex: fmtNum(sm, 1),
        };
        Object.keys(fields).forEach(function (fk) {
          const el = bar.querySelector('[data-kpi-field="' + fk + '"]');
          if (el) el.textContent = fields[fk] == null ? "—" : fields[fk];
        });
        const dEl = bar.querySelector("[data-kpi-date]");
        if (dEl) {
          dEl.textContent = "срез " + String(row.date || "").slice(0, 10);
        }
      };
      host._drawPivotOhlc = function () {
        const full = ((s && s.history) || []).filter(function (p) {
          return p && p.date;
        });
        return pivotOhlcFromHist(full, drawPrefPivotMode(key));
      };
      return;
    }
  }

  function refreshPositionChartHtml() {
    const s = sentimentPack();
    const slot = document.getElementById("isSentimentChartHost");
    if (!slot || !s || !s.ok) return;
    slot.outerHTML = chartHtml(s);
    const root = document.getElementById("isSentimentPositionHost");
    if (root) attachAllChartDraw(root);
    if (window.ChartDrawOverlay && typeof window.ChartDrawOverlay.repaint === "function") {
      const h = document.querySelector(
        ".sh-chart-host--pring[data-chart-draw=\"sentimentPosition\"]"
      );
      if (h) window.ChartDrawOverlay.repaint(h);
    }
  }

  function attachAllChartDraw(root) {
    const scope = root || document;
    scope.querySelectorAll(".chart-draw-host").forEach(function (h) {
      wireDrawMeta(h);
      attachChartDraw(h);
    });
  }

  function hubPeriodBarHtml() {
    return (
      '<div class="sh-hub-period" id="shHubPeriod" role="group" aria-label="Период графиков">' +
      "<span>Период</span>" +
      '<button type="button" data-sh-hub-per="6m">6м</button>' +
      '<button type="button" data-sh-hub-per="1y" class="active">1г</button>' +
      '<button type="button" data-sh-hub-per="all">всё</button>' +
      '<button type="button" data-sh-hub-per="reset" title="Сброс окна">↺</button>' +
      '<label class="sh-stack-toggle"><input type="checkbox" id="shStackAll" /> Показать весь стек сразу</label>' +
      '<button type="button" id="shHubPng" title="PNG всего раздела">📷 PNG</button>' +
      '<span class="sh-hub-period-hint">перекрестие синхронно на всех панелях · значения в заголовке, без плашек на линиях</span>' +
      "</div>"
    );
  }

  function applyStackMode(hub, on) {
    if (!hub) return;
    hub.classList.toggle("sentiment-hub--stack-all", !!on);
    hub._shStackAll = !!on;
    if (on) {
      hub.querySelectorAll(".sentiment-hub-panel").forEach(function (p) {
        p.removeAttribute("hidden");
      });
    } else {
      setPanel(hub, hub._shActivePanel || "breadth");
    }
    requestAnimationFrame(refreshPcrWidgetLayout);
  }

  function exportHubPng() {
    const root =
      document.getElementById("tabSentimentHome") || document.getElementById("isSentimentHub");
    if (!root || !window.html2canvas) {
      if (window.ChartDrawOverlay && window.ChartDrawOverlay.loadHtml2Canvas) {
        /* noop */
      }
      const load = function (cb) {
        if (window.html2canvas) {
          cb();
          return;
        }
        const s = document.createElement("script");
        s.src = "https://cdn.jsdelivr.net/npm/html2canvas@1.4.1/dist/html2canvas.min.js";
        s.onload = cb;
        document.head.appendChild(s);
      };
      load(function () {
        exportHubPng();
      });
      return;
    }
    const themeBg =
      document.documentElement.getAttribute("data-theme") === "dark" ? "#1a1814" : "#fffdf6";
    window
      .html2canvas(root, { scale: 2, backgroundColor: themeBg, useCORS: true })
      .then(function (canvas) {
        const a = document.createElement("a");
        a.download = "swenlin-sentiment-stack.png";
        a.href = canvas.toDataURL("image/png");
        a.click();
      })
      .catch(function () {});
  }

  function wireHubPeriod(hub) {
    if (!hub || hub._shPeriodWired) return;
    hub._shPeriodWired = true;
    const bar = hub.querySelector("#shHubPeriod");
    if (!bar) return;
    const stackCb = bar.querySelector("#shStackAll");
    if (stackCb) {
      stackCb.addEventListener("change", function () {
        applyStackMode(hub, stackCb.checked);
      });
    }
    const pngBtn = bar.querySelector("#shHubPng");
    if (pngBtn) {
      pngBtn.addEventListener("click", function () {
        exportHubPng();
      });
    }
    bar.addEventListener("click", function (ev) {
      const b =
        ev.target && ev.target.closest
          ? ev.target.closest("[data-sh-hub-per]")
          : null;
      if (!b || !bar.contains(b)) return;
      let per = b.getAttribute("data-sh-hub-per");
      if (per === "reset") per = "1y";
      bar.querySelectorAll("[data-sh-hub-per]").forEach(function (el) {
        if (el.getAttribute("data-sh-hub-per") === "reset") return;
        el.classList.toggle("active", el.getAttribute("data-sh-hub-per") === per);
      });
      refreshPositionChartHtml();
      if (window.ChartDrawOverlay && typeof window.ChartDrawOverlay.applyHubPeriod === "function") {
        window.ChartDrawOverlay.applyHubPeriod(per);
      }
      document.querySelectorAll(".sh-pcr-widget-host").forEach(function (h) {
        if (h._pcrWidgetApi && typeof h._pcrWidgetApi.redraw === "function") {
          h._pcrWidgetApi.redraw();
        }
      });
      hub.querySelectorAll(".chart-draw-host").forEach(function (h) {
        wireDrawMeta(h);
        if (window.ChartDrawOverlay) window.ChartDrawOverlay.repaint(h);
      });
    });
  }

  function attachChartDraw(host) {
    if (!host || !window.ChartDrawOverlay) return;
    wireDrawMeta(host);
    window.ChartDrawOverlay.attach(host);
    if (
      host.getAttribute("data-draw-slice-native") === "1" &&
      typeof window.ChartDrawOverlay.applyLupaPreset === "function"
    ) {
      window.ChartDrawOverlay.applyLupaPreset(host, "1y");
    }
  }

  function positionPanelHtml(s, opts) {
    opts = opts || {};
    const readoutId = opts.readoutId || "isSentimentPositionReadout";
    if (!s || !s.ok) {
      return (
        '<p class="hint">Нет данных позиционирования (futoiSentiment). Пересоберите дашборд.</p>'
      );
    }
    return (
      '<div class="sh-position-wrap" id="sentiment-position">' +
      '<div id="' +
      readoutId +
      '"></div>' +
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

  function bpiBriefHtml() {
    const bp = pageData() && pageData().bullishPercent;
    const m = bp && bp.market;
    const v = (bp && bp.verdict) || {};
    if (!m) {
      return '<p class="hint">BPI: нет данных. Пересоберите дашборд.</p>';
    }
    return (
      '<div class="sh-bpi-brief">' +
      '<h4 class="sh-subpane-h">BPI · бычий % по рынку</h4>' +
      '<div class="sh-step-summary sh-bpi-brief-cards">' +
      '<div class="sh-strip-item"><span class="sh-strip-k">BPI</span><span class="sh-strip-v">' +
      esc(fmtNum(m.bpi, 1)) +
      "%</span></div>" +
      '<div class="sh-strip-item"><span class="sh-strip-k">режим</span><span class="sh-strip-v">' +
      esc(m.regime_title || m.regime || "—") +
      "</span></div>" +
      '<div class="sh-strip-item"><span class="sh-strip-k">вердикт</span><span class="sh-strip-hint">' +
      esc(v.title || "—") +
      "</span></div>" +
      "</div>" +
      '<p class="hint">Полная галерея BPI — вкладка «BPI · ширина» внизу страницы 12 или блок «Ширина и настроение».</p>' +
      "</div>"
    );
  }

  function mountPringEmbed(container, kind) {
    if (!container) return;
    const readoutId = "pringSh_" + kind + "_readout";
    const opts = { readoutId: readoutId };
    let html = "";
    if (kind === "breadth") {
      html =
        '<div class="sh-pring-embed">' +
        '<div id="' +
        readoutId +
        '" class="sh-dp-readout-host"></div>' +
        '<div id="pringShAdWrap"></div>' +
        bpiBriefHtml() +
        "</div>";
      container.innerHTML = html;
      fillReadout(readoutId, "breadth");
      const adW = container.querySelector("#pringShAdWrap");
      if (adW) {
        adW.innerHTML = adBreadthHtml(adPack(), { chartHostId: "pringShAdChartHost" });
        attachAllChartDraw(adW);
        try {
          if (window.SignalBoard && SignalBoard.mountBreadthCharts) {
            var attachMccEmbed = function () {
              try {
                SignalBoard.mountBreadthCharts(adW);
              } catch (e) {}
            };
            attachMccEmbed();
            setTimeout(attachMccEmbed, 150);
          }
        } catch (e) {}
      }
    } else if (kind === "position") {
      container.innerHTML = positionPanelHtml(sentimentPack(), opts);
      fillReadout(readoutId, "position");
      attachAllChartDraw(container);
    } else if (kind === "fear") {
      container.innerHTML = fearPanelHtml(rviPack(), opts);
      fillReadout(readoutId, "fear");
      attachAllChartDraw(container);
    } else if (kind === "pcr") {
      const pPack = pcrPack();
      container.innerHTML = pcrPanelHtml(pPack, {
        readoutId: readoutId,
        chartHostId: "pringShPcrChartHost",
        cardId: "pringShPcrChartCard",
      });
      fillReadout(readoutId, "pcr");
      mountPcrWidget(pPack, { chartHostId: "pringShPcrChartHost" });
      attachAllChartDraw(container);
    } else {
      container.innerHTML = '<p class="hint">Неизвестный блок настроения.</p>';
      return;
    }
    if (window.SvgLupa && typeof window.SvgLupa.scan === "function") {
      window.SvgLupa.scan(container);
    }
  }

  function setPanel(hub, id) {
    hub.querySelectorAll("[data-sh-panel]").forEach(function (node) {
      const on = node.getAttribute("data-sh-panel") === id;
      if (node.classList.contains("sentiment-hub-tab")) {
        node.classList.toggle("active", on);
        node.setAttribute("aria-selected", on ? "true" : "false");
      } else if (node.classList.contains("sh-tile")) {
        node.classList.toggle("active", on);
        node.setAttribute("aria-pressed", on ? "true" : "false");
      } else if (node.classList.contains("sentiment-hub-panel")) {
        if (on) node.removeAttribute("hidden");
        else node.setAttribute("hidden", "");
      }
    });
    if (id === "pcr") {
      requestAnimationFrame(function () {
        requestAnimationFrame(refreshPcrWidgetLayout);
      });
    }
  }

  function scrollPanelIntoView(hub, id) {
    const panel = hub.querySelector('.sentiment-hub-panel[data-sh-panel="' + id + '"]');
    if (!panel) return;
    requestAnimationFrame(function () {
      panel.scrollIntoView({ behavior: "smooth", block: "start" });
    });
  }

  function activatePanel(hub, id) {
    if (!hub || !id) return;
    if (!hub.dataset.shReady) mount();
    hub._shActivePanel = id;
    setPanel(hub, id);
    if (typeof history !== "undefined" && history.replaceState) {
      history.replaceState(null, "", "#sentiment-" + id);
    }
    scrollPanelIntoView(hub, id);
  }

  function wireHubNav(hub) {
    if (hub._shNavWired) return;
    hub._shNavWired = true;
    hub.addEventListener("click", function (ev) {
      const btn =
        ev.target && ev.target.closest
          ? ev.target.closest(".sentiment-hub-tab, .sh-tile[data-sh-panel]")
          : null;
      if (!btn || !hub.contains(btn) || btn.disabled) return;
      const id = btn.getAttribute("data-sh-panel");
      if (!id) return;
      ev.preventDefault();
      activatePanel(hub, id);
    });
  }

  function openSentimentTab() {
    if (typeof window.openTabByName === "function") {
      window.openTabByName("sentiment");
      return;
    }
    const btn = document.querySelector('button[data-tab="sentiment"]');
    if (btn) btn.click();
  }

  function panelFromHash(raw) {
    if (!raw) return "";
    if (raw === "sentiment" || raw === "isSentimentHub") return "breadth";
    if (raw === "sentiment-position") return "position";
    if (raw.indexOf("sentiment-") === 0) return raw.slice("sentiment-".length) || "breadth";
    return "";
  }

  function navigateTo(panelId) {
    const panel = panelId || "breadth";
    openSentimentTab();
    if (typeof parkSentimentHub === "function") {
      try {
        parkSentimentHub("home");
      } catch (ePark) {
        /* best-effort */
      }
    }
    const run = function () {
      let hub = document.getElementById("isSentimentHub");
      if (!hub) return;
      mount();
      activatePanel(hub, panel);
    };
    requestAnimationFrame(function () {
      setTimeout(run, 60);
    });
  }

  function applySentimentHash() {
    const raw = (location.hash || "").replace(/^#/, "");
    const panel = panelFromHash(raw);
    if (panel) navigateTo(panel);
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
    const tabsRow = hub.querySelector(".sentiment-hub-tabs");
    if (tabsRow && !hub.querySelector("#shHubPeriod")) {
      tabsRow.insertAdjacentHTML("afterend", hubPeriodBarHtml());
    }
    wireHubPeriod(hub);
    const adHost = document.getElementById("isSentimentAdHost");
    if (adHost) {
      adHost.innerHTML = adBreadthHtml(adPack());
      attachAllChartDraw(adHost);
      try {
        if (window.SignalBoard && SignalBoard.mountBreadthCharts) {
          var attachMcc = function () {
            try {
              SignalBoard.mountBreadthCharts(adHost);
            } catch (e) {}
          };
          attachMcc();
          setTimeout(attachMcc, 150);
        }
      } catch (e) {}
    }
    const posHost = document.getElementById("isSentimentPositionHost");
    fillReadout("isSentimentBreadthReadout", "breadth");
    if (posHost) {
      posHost.innerHTML = positionPanelHtml(s);
      fillReadout("isSentimentPositionReadout", "position");
      attachAllChartDraw(posHost);
    }
    const fearHost = document.getElementById("isSentimentFearHost");
    if (fearHost) {
      fearHost.innerHTML = fearPanelHtml(rviPack());
      fillReadout("isSentimentFearReadout", "fear");
      attachAllChartDraw(fearHost);
    }
    const pcrHost = document.getElementById("isSentimentPcrHost");
    if (pcrHost) {
      const pPack = pcrPack();
      pcrHost.innerHTML = pcrPanelHtml(pPack);
      fillReadout("isSentimentPcrReadout", "pcr");
      mountPcrWidget(pPack, { chartHostId: "isSentimentPcrChartHost" });
      attachAllChartDraw(pcrHost);
    }
    wireHubNav(hub);
    const hashRaw = (location.hash || "").replace(/^#/, "");
    const hashPanel =
      hashRaw.indexOf("sentiment-") === 0 ? hashRaw.slice("sentiment-".length) : "";
    const initial = hashPanel || hub._shActivePanel || "breadth";
    hub._shActivePanel = initial;
    setPanel(hub, initial);
    if (window.BullishPercent && typeof window.BullishPercent.mount === "function") {
      try {
        window.BullishPercent.mount();
      } catch (eBpi) {
        /* best-effort */
      }
    }
    hub.dataset.shReady = "1";
  }

  window.SentimentHub = {
    mount: mount,
    navigateTo: navigateTo,
    mountPringEmbed: mountPringEmbed,
    openPanel: function (id) {
      const hub = document.getElementById("isSentimentHub");
      if (hub && id) activatePanel(hub, id);
    },
  };

  function bootIfVisible() {
    const tab = document.getElementById("tab-sentiment");
    if (tab && tab.classList.contains("active")) mount();
    applySentimentHash();
  }
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", bootIfVisible);
  } else {
    bootIfVisible();
  }
  window.addEventListener("load", function () {
    const raw = (location.hash || "").replace(/^#/, "");
    if (panelFromHash(raw)) navigateTo(panelFromHash(raw));
    else bootIfVisible();
  });
  window.addEventListener("hashchange", applySentimentHash);
})();