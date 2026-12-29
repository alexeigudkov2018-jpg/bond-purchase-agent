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
    return '<div class="sentiment-hub-strip" id="isSentimentStrip">' + tiles.join("") + "</div>";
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

  function chartHtml(s) {
    const hist = ((s && s.history) || []).filter(function (p) {
      return p && p.date;
    });
    if (hist.length < 2) return "";
    const W = 720;
    const H = 360;
    const L = 52;
    const R = 12;
    const iw = W - L - R;
    const panes = [
      { key: "imoex", title: "IMOEX", top: 28, bot: 118, lo: null, hi: null },
      { key: "aaii", title: "Физики, %", top: 150, bot: 236, lo: 0, hi: 100, guides: [35, 75] },
      { key: "naaim", title: "Институционалы", top: 268, bot: 340, lo: 0, hi: 100, guides: [40, 80] },
    ];
    const n = hist.length;
    const xAt = function (i) {
      return L + (n <= 1 ? 0 : (i / (n - 1)) * iw);
    };
    const d0 = hist[0].date || "";
    const d1 = hist[n - 1].date || "";
    let svg =
      '<svg class="sh-sent-chart bp-svg bp-dual" viewBox="0 0 ' +
      W +
      " " +
      H +
      '" role="img" aria-label="IMOEX, физики и институционалы" data-lupa-base=\'{"x":0,"y":0,"w":720,"h":360}\'>';
    svg +=
      '<text x="' +
      L +
      '" y="14" class="bp-title">IMOEX · физики · институционалы</text>';
    svg +=
      '<text x="' +
      L +
      '" y="28" class="bp-sub">стек позиционирования · можно рисовать линии</text>';
    svg +=
      '<text x="' +
      (W - R) +
      '" y="14" text-anchor="end" class="bp-asof">срез ' +
      esc(d1) +
      "</text>";
    panes.forEach(function (pane) {
      const vals = hist
        .map(function (p) {
          return p[pane.key] == null ? null : Number(p[pane.key]);
        })
        .filter(function (v) {
          return v != null && Number.isFinite(v);
        });
      let lo = pane.lo;
      let hi = pane.hi;
      if (lo == null || hi == null) {
        lo = vals.length ? Math.min.apply(null, vals) : 0;
        hi = vals.length ? Math.max.apply(null, vals) : 1;
        const pad = (hi - lo) * 0.08 || 1;
        lo -= pad;
        hi += pad;
      }
      const yAt = function (v) {
        return pane.bot - ((v - lo) / (hi - lo || 1)) * (pane.bot - pane.top);
      };
      const ph = pane.bot - pane.top;
      for (let gi = 1; gi < 5; gi++) {
        const gy = pane.top + (ph * gi) / 5;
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
      for (let gi = 1; gi < 8; gi++) {
        const gx = L + (iw * gi) / 8;
        svg +=
          '<line x1="' +
          gx +
          '" y1="' +
          pane.top +
          '" x2="' +
          gx +
          '" y2="' +
          pane.bot +
          '" stroke="#e8e0d0" stroke-width="0.6"/>';
      }
      svg +=
        '<rect x="' +
        L +
        '" y="' +
        pane.top +
        '" width="' +
        iw +
        '" height="' +
        ph +
        '" fill="#fbf8f0" stroke="#d0c6b0"/>';
      svg +=
        '<text x="' +
        L +
        '" y="' +
        (pane.top - 6) +
        '" class="sh-sent-lbl">' +
        esc(pane.title) +
        "</text>";
      (pane.guides || []).forEach(function (g) {
        const y = yAt(g);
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
      if (pane.key === "imoex") {
        let d = "";
        hist.forEach(function (p, i) {
          if (p.imoex == null || !Number.isFinite(Number(p.imoex))) return;
          d += (d ? "L" : "M") + xAt(i).toFixed(1) + "," + yAt(Number(p.imoex)).toFixed(1);
        });
        if (d) svg += '<path d="' + d + '" fill="none" stroke="#111" stroke-width="1.6"/>';
      } else {
        const bw = Math.max(1.1, (iw / n) * 0.72);
        hist.forEach(function (p, i) {
          const v = p[pane.key] == null ? null : Number(p[pane.key]);
          if (v == null || !Number.isFinite(v)) return;
          const clamped = Math.max(lo, Math.min(hi, v));
          const y = yAt(clamped);
          const h = Math.max(0.6, pane.bot - y);
          svg +=
            '<rect x="' +
            (xAt(i) - bw / 2).toFixed(1) +
            '" y="' +
            y.toFixed(1) +
            '" width="' +
            bw.toFixed(1) +
            '" height="' +
            h.toFixed(1) +
            '" fill="' +
            barColor(pane.key, v) +
            '" opacity="0.85"/>';
        });
      }
    });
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
      "</text>";
    svg += "</svg>";
    return (
      '<div id="isSentimentChartHost" class="sh-chart-host chart-draw-host" data-chart-draw="sentimentStack"' +
      DRAW_PLOT +
      ">" +
      svg +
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
      '<p class="hint">Лупа (панель над графиком) — зум по времени. Рисование: тренд и уровни, сохраняются локально под ключом sentimentStack.</p>' +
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