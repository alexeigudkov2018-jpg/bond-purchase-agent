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

  function valueStripHtml(items, meta) {
    meta = meta || {};
    const rows = (items || [])
      .map(function (it) {
        const tone = it.tone ? " sh-strip-item--" + it.tone : "";
        return (
          '<div class="sh-strip-item' +
          tone +
          '">' +
          '<span class="sh-strip-k">' +
          esc(it.k || "сейчас") +
          "</span>" +
          '<span class="sh-strip-v">' +
          esc(it.v == null ? "—" : it.v) +
          "</span>" +
          (it.hint
            ? '<span class="sh-strip-hint">' + esc(it.hint) + "</span>"
            : "") +
          (it.sub
            ? '<span class="sh-strip-s">' + esc(it.sub) + "</span>"
            : "") +
          "</div>"
        );
      })
      .join("");
    const foot = meta.asOf
      ? '<p class="sh-strip-foot">срез ' + esc(String(meta.asOf).slice(0, 10)) + "</p>"
      : "";
    return (
      '<aside class="sh-value-strip" aria-label="табло значений">' +
      '<p class="sh-strip-title">табло</p>' +
      rows +
      foot +
      "</aside>"
    );
  }

  function chartWithStrip(svgOrInner, H, stripItems, stripMeta) {
    const graphic =
      String(svgOrInner).indexOf("<svg") === 0
        ? svgOrInner
        : loneSvg(H, svgOrInner, H);
    return (
      '<div class="sh-chart-row">' +
      graphic +
      valueStripHtml(stripItems, stripMeta) +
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

  function miniCard(title, lead, legendItems, svgInner, caption, stripItems, stripMeta) {
    return (
      '<article class="sh-mini-card">' +
      '<h4 class="sh-mini-card-h">' +
      esc(title) +
      "</h4>" +
      (lead ? '<p class="sh-mini-card-lead">' + esc(lead) + "</p>" : "") +
      chartLegend(legendItems) +
      chartWithStrip(svgInner, 132, stripItems || [], stripMeta) +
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
      '<p class="hint sh-pcr-gauge-hint">Ниже — динамика PCR и IMOEX; на графике шкала PCR сжата по последним месяцам, чтобы линия была читаемой.</p>' +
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
    const hist = ((s && s.history) || []).filter(function (p) {
      return p && p.date;
    });
    if (hist.length < 2) return "";
    const W = 720;
    const H = 132;
    const L = 56;
    const R = 28;
    const iw = W - L - R;
    const top = 18;
    const bot = 108;
    const n = hist.length;
    const xAt = function (i) {
      return L + (n <= 1 ? 0 : (i / (n - 1)) * iw);
    };
    const d0 = hist[0].date || "";
    const d1 = hist[n - 1].date || "";
    const divs = Array.isArray(s && s.divergences) ? s.divergences : [];
    const axisFoot =
      '<text x="' +
      L +
      '" y="' +
      (H - 4) +
      '" class="bp-axis">' +
      esc(d0.slice(0, 10)) +
      '</text><text x="' +
      (W - R) +
      '" y="' +
      (H - 4) +
      '" text-anchor="end" class="bp-axis">' +
      esc(d1.slice(0, 10)) +
      "</text>";

    function bindPane(lo, hi) {
      return {
        yAt: function (v) {
          return bot - ((v - lo) / (hi - lo || 1)) * (bot - top);
        },
      };
    }

    const imVals = hist.map(function (p) {
      return Number(p.imoex);
    });
    let imLo = Math.min.apply(null, imVals);
    let imHi = Math.max.apply(null, imVals);
    const imp = (imHi - imLo) * 0.08 || 1;
    imLo -= imp;
    imHi += imp;
    const imScale = bindPane(imLo, imHi);
    let imInner = drawPaneFrame(L, iw, W, R, top, bot, imLo, imHi);
    let imPath = "";
    hist.forEach(function (p, i) {
      if (p.imoex == null) return;
      imPath +=
        (imPath ? "L" : "M") +
        xAt(i).toFixed(1) +
        "," +
        imScale.yAt(Number(p.imoex)).toFixed(1);
    });
    if (imPath) {
      imInner += '<path d="' + imPath + '" fill="none" stroke="#2c4a6e" stroke-width="1.8"/>';
    }
    const aaScale = bindPane(0, 100);
    let aaInner = drawPaneFrame(L, iw, W, R, top, bot, 0, 100);
    aaInner += drawGuideLine(L, W, R, aaScale.yAt(75));
    aaInner += drawGuideLine(L, W, R, aaScale.yAt(35));
    let bullPath = "";
    let bearPath = "";
    hist.forEach(function (p, i) {
      const bull = p.aaii == null ? null : Number(p.aaii);
      if (bull == null || !Number.isFinite(bull)) return;
      const bear = 100 - bull;
      const x = xAt(i).toFixed(1);
      bullPath += (bullPath ? "L" : "M") + x + "," + aaScale.yAt(bull).toFixed(1);
      bearPath += (bearPath ? "L" : "M") + x + "," + aaScale.yAt(bear).toFixed(1);
    });
    if (bullPath) {
      aaInner += '<path d="' + bullPath + '" fill="none" stroke="#1b6b3a" stroke-width="1.7"/>';
    }
    if (bearPath) {
      aaInner +=
        '<path d="' + bearPath + '" fill="none" stroke="#8c2f2f" stroke-width="1.2" stroke-dasharray="5 3"/>';
    }
    aaInner += drawDivergencePane(divs, xAt, { aaii: aaScale }, "aaii");
    const naScale = bindPane(0, 100);
    let naInner = drawPaneFrame(L, iw, W, R, top, bot, 0, 100);
    naInner += drawGuideLine(L, W, R, naScale.yAt(80));
    naInner += drawGuideLine(L, W, R, naScale.yAt(40));
    naInner +=
      '<text x="' +
      (L + 4) +
      '" y="' +
      (naScale.yAt(80) - 2) +
      '" class="sh-sent-ax">80 высокая загрузка</text>';
    naInner +=
      '<text x="' +
      (L + 4) +
      '" y="' +
      (naScale.yAt(40) - 2) +
      '" class="sh-sent-ax">40 низкая</text>';
    const friIdx = [];
    hist.forEach(function (p, i) {
      if (!isFridayISO(p.date) && i !== n - 1) return;
      if (p.naaim == null || !Number.isFinite(Number(p.naaim))) return;
      friIdx.push(i);
    });
    const friN = Math.max(1, friIdx.length);
    const bw = Math.max(2.8, Math.min(14, (iw / friN) * 0.62));
    let friTrend = "";
    friIdx.forEach(function (i) {
      const p = hist[i];
      const v = Math.max(0, Math.min(100, Number(p.naaim)));
      const x = xAt(i);
      const y = naScale.yAt(v);
      const h = Math.max(1, bot - y);
      const col = barColor("naaim", v);
      naInner +=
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
      friTrend +=
        (friTrend ? "L" : "M") + x.toFixed(1) + "," + (y + 1).toFixed(1);
    });
    if (friTrend && friIdx.length > 2) {
      naInner +=
        '<path d="' +
        friTrend +
        '" fill="none" stroke="#2c4a6e" stroke-width="1" stroke-dasharray="3 2" opacity="0.55"/>';
    }
    naInner += drawDivergencePane(divs, xAt, { naaim: naScale }, "naaim");
    const ryScale = bindPane(0, 100);
    const fundSmaRy = movingAvgSeries(hist, "fund_score", 12);
    let ryInner = drawPaneFrame(L, iw, W, R, top, bot, 0, 100);
    let rawPath = "";
    let smaPath = "";
    hist.forEach(function (p, i) {
      const v = p.fund_score == null ? null : Number(p.fund_score);
      if (v == null || !Number.isFinite(v)) return;
      rawPath +=
        (rawPath ? "L" : "M") + xAt(i).toFixed(1) + "," + ryScale.yAt(v).toFixed(1);
      const sm = fundSmaRy[i];
      if (sm != null) {
        smaPath +=
          (smaPath ? "L" : "M") + xAt(i).toFixed(1) + "," + ryScale.yAt(sm).toFixed(1);
      }
    });
    if (rawPath) {
      ryInner +=
        '<path d="' + rawPath + '" fill="none" stroke="#6b4fa0" stroke-width="0.9" opacity="0.45"/>';
    }
    if (smaPath) {
      ryInner +=
        '<path d="' + smaPath + '" fill="none" stroke="#6b4fa0" stroke-width="1.8"/>';
    }
    ryInner += axisFoot;

    const asOf = d1.slice(0, 10);
    const rySma =
      fundSmaRy[n - 1] != null ? fundSmaRy[n - 1] : hist[n - 1].fund_score;
    const lastAaii = hist[n - 1].aaii;
    const bearPct =
      lastAaii == null ? null : fmtShare(100 - Number(lastAaii));
    const stripMeta = { asOf: asOf };

    const cards =
      miniCard(
        "Индекс MOEX",
        "Контекст цены для всех слоёв позиционирования.",
        [{ color: "#2c4a6e", label: "закрытие индекса" }],
        imInner + axisFoot,
        "",
        [
          {
            k: "IMOEX",
            v: fmtNum(hist[n - 1].imoex, 0),
            hint: "цена индекса на закрытие",
            tone: "price",
          },
        ],
        stripMeta
      ) +
      miniCard(
        "Физики (AAII-РФ)",
        "Доля лонгов у розничных игроков во фьючерсах на индекс. Зелёная — % лонгов, красный пунктир — % шортов.",
        [
          { color: "#1b6b3a", label: "лонги %" },
          { color: "#8c2f2f", label: "шорты % (пунктир)" },
        ],
        aaInner + axisFoot,
        "Пунктир 35 и 75 — зоны пессимизма и эйфории DecisionPoint.",
        [
          {
            k: "лонги",
            v: fmtShare(lastAaii),
            hint: hintAaii(lastAaii),
            tone: "aaii",
          },
          {
            k: "шорты",
            v: bearPct,
            hint: "дополнение к 100%",
            tone: "aaii-bear",
          },
        ],
        stripMeta
      ) +
      miniCard(
        "Институционалы (NAAIM-РФ)",
        "Недельная гистограмма: доля риска в акциях (0–100). Один столбик = пятница или последний торговый день.",
        [
          { color: "#1b6b3a", label: "< 40 низкая загрузка" },
          { color: "#3d6f8c", label: "40–80 нейтрально" },
          { color: "#8c2f2f", label: "> 80 перегрев" },
        ],
        naInner + axisFoot,
        "Считаем лонги юрлиц в индексных фьючах и оборот БПИФов на акции к LQDT. Цвет столбика подсказывает режим.",
        [
          {
            k: "риск %",
            v: fmtNum(hist[n - 1].naaim, 1),
            hint: hintNaaim(hist[n - 1].naaim),
            tone: "naaim",
          },
        ],
        stripMeta
      ) +
      miniCard(
        "Поток в акции vs кэш (аналог Rydex)",
        "Насколько деньги идут в фонды акций (SBMX, TMOS, EQMX) относительно фонда денежного рынка LQDT.",
        [
          { color: "#6b4fa0", label: "сырой сигнал (бледный)" },
          { color: "#6b4fa0", label: "SMA(12) — основная линия" },
        ],
        ryInner,
        "100 — максимальный перекос в акции за последние ~60 сессий, 0 — в кэш. Сглаживание убирает дневной шум.",
        [
          {
            k: "SMA12",
            v: fmtNum(rySma, 1),
            hint: hintRydex(rySma),
            tone: "rydex",
          },
        ],
        stripMeta
      );

    return (
      '<div id="isSentimentChartHost" class="sh-stack-cards sh-chart-host">' +
      cards +
      "</div>"
    );
  }

  function adChartHtml(ad, opts) {
    opts = opts || {};
    const chartHostId = opts.chartHostId || "isSentimentAdChartHost";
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
      '" class="sh-chart-host chart-draw-host" data-chart-draw="sentimentAd"' +
      DRAW_PLOT +
      ">" +
      chartWithStrip(svg, 280, adStrip, { asOf: d1 }) +
      "</div>"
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
      '<p class="sh-chart-caption">Если IMOEX растёт, а зелёная A/D падает — участие рынка слабое (дивергенция). Сверяйте с BPI ниже.</p>' +
      "</div>"
    );
  }

  function pcrChartHtml(pack, opts) {
    opts = opts || {};
    const chartHostId = opts.chartHostId || "isSentimentPcrChartHost";
    const clipId = opts.clipId || "shPcrClip";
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
    const pcrScale = pcrYScale(hist, bTop, bBot);
    const yR = pcrScale.yClamp;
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
    svg += drawPaneFrame(L, iw, W, R, bTop, bBot, pcrScale.rHi, pcrScale.rLo);
    svg +=
      '<text x="' +
      (L + 4) +
      '" y="' +
      (bTop + 12) +
      '" class="sh-pane-title">PCR(10) · опционы MIX (масштаб по недавним данным)</text>';
    pcrScale.guides.forEach(function (g) {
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
      '<clipPath id="' +
      clipId +
      '"><rect x="' +
      L +
      '" y="' +
      bTop +
      '" width="' +
      iw +
      '" height="' +
      (bBot - bTop) +
      '"/></clipPath>';
    svg += '<g clip-path="url(#' + clipId + ')">';
    let rp = "";
    hist.forEach(function (p, i) {
      if (p.pcr == null) return;
      rp += (rp ? "L" : "M") + xAt(i).toFixed(1) + "," + yR(Number(p.pcr)).toFixed(1);
    });
    svg += '<path d="' + rp + '" fill="none" stroke="#111" stroke-width="1.8"/>';
    svg += "</g>";
    const lastRow = hist[hist.length - 1];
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
    const src = (pack && pack.source) || "";
    const pcrLegend = chartLegend([
      { color: "#2c4a6e", label: "IMOEX" },
      { color: "#111", label: "PCR(10) " + (src === "mix_options" ? "MIX" : "прокси") },
      { color: "#d4c4a0", label: "уровни 0.8 / 1.0 / 1.2" },
    ]);
    const cap =
      src === "mix_options"
        ? "PCR по объёму Put и Call на опционах MIX (ROPD). Линия на графике сжата по недавнему диапазону; смысл уровня — на шкале выше."
        : "Запасной PCR по свечам IMOEX, пока копится история опционов MIX.";
    const lastPcr = lastRow.pcr;
    return (
      '<div class="sh-chart-card">' +
      pcrGaugeHtml(lastPcr, d1) +
      pcrLegend +
      '<div id="' +
      chartHostId +
      '" class="sh-chart-host chart-draw-host" data-chart-draw="sentimentPcr"' +
      DRAW_PLOT +
      ">" +
      chartWithStrip(
        svg,
        380,
        [
          {
            k: "IMOEX",
            v: fmtNum(lastRow.imoex, 0),
            hint: "контекст цены",
            tone: "price",
          },
          {
            k: "PCR10",
            v: lastRow.pcr != null ? fmtNum(lastRow.pcr, 2) : "—",
            hint: pcrMoodText(lastRow.pcr).long,
            tone: "pcr",
          },
        ],
        { asOf: d1 }
      ) +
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
      pcrChartHtml(pack, { chartHostId: chartHostId, clipId: clipId }) +
      "</div>"
    );
  }

  function fearChartHtml(pack) {
    const hist = ((pack && pack.history) || []).filter(function (p) {
      return p && p.date;
    });
    if (hist.length < 2) return '<p class="hint">Нет истории RVI.</p>';
    const W = 720;
    const H = 132;
    const L = 56;
    const R = 28;
    const iw = W - L - R;
    const top = 18;
    const bot = 112;
    const n = hist.length;
    const d0 = hist[0].date;
    const d1 = hist[n - 1].date;
    const xAt = function (i) {
      return L + (n <= 1 ? 0 : (i / (n - 1)) * iw);
    };
    const axisFoot =
      '<text x="' +
      L +
      '" y="' +
      (H - 4) +
      '" class="bp-axis">' +
      esc(d0.slice(0, 10)) +
      '</text><text x="' +
      (W - R) +
      '" y="' +
      (H - 4) +
      '" text-anchor="end" class="bp-axis">' +
      esc(d1.slice(0, 10)) +
      "</text>";

    const px = hist.map(function (p) {
      return Number(p.imoex);
    });
    let pLo = Math.min.apply(null, px);
    let pHi = Math.max.apply(null, px);
    const padP = (pHi - pLo) * 0.08 || 1;
    pLo -= padP;
    pHi += padP;
    const yPx = function (v) {
      return bot - ((v - pLo) / (pHi - pLo || 1)) * (bot - top);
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
      return top + ((rMax - v) / (rMax - rMin || 1)) * (bot - top);
    };

    let imInner = drawPaneFrame(L, iw, W, R, top, bot, pLo, pHi);
    let dPx = "";
    hist.forEach(function (p, i) {
      if (p.imoex == null) return;
      dPx += (dPx ? "L" : "M") + xAt(i).toFixed(1) + "," + yPx(Number(p.imoex)).toFixed(1);
    });
    if (dPx) {
      imInner += '<path d="' + dPx + '" fill="none" stroke="#2c4a6e" stroke-width="1.7"/>';
    }
    let rviInner =
      '<clipPath id="shRviClip"><rect x="' +
      L +
      '" y="' +
      top +
      '" width="' +
      iw +
      '" height="' +
      (bot - top) +
      '"/></clipPath>';
    rviInner += drawPaneFrame(L, iw, W, R, top, bot, rMax, rMin);
    rviInner +=
      '<text x="' +
      (L + 4) +
      '" y="' +
      (top + 11) +
      '" class="sh-sent-ax">↑ самоуспокоение · страх ↓</text>';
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
    rviInner += '<g clip-path="url(#shRviClip)">';
    if (bbPath) {
      rviInner +=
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
      rviInner +=
        '<path d="' +
        dSma +
        '" fill="none" stroke="#7c3aed" stroke-width="1.2" stroke-dasharray="5 3"/>';
    }
    if (dRvi) {
      rviInner += '<path d="' + dRvi + '" fill="none" stroke="#1565c0" stroke-width="1.8"/>';
    }
    rviInner += "</g>";
    rviInner += axisFoot;

    const last = hist[n - 1];
    const asOfFear = d1.slice(0, 10);
    const fearMeta = { asOf: asOfFear };

    const cards =
      miniCard(
        "Индекс MOEX",
        "Сверяйте вершины и просадки с поведением RVI ниже.",
        [{ color: "#2c4a6e", label: "цена индекса" }],
        imInner + axisFoot,
        "",
        [
          {
            k: "IMOEX",
            v: fmtNum(last.imoex, 0),
            hint: "для сравнения с RVI",
            tone: "price",
          },
        ],
        fearMeta
      ) +
      miniCard(
        "Индекс страха RVI (перевёрнутая шкала)",
        "Как на DecisionPoint: низкая волатильность вверху — самоуспокоение, высокая внизу — страх. Полосы Боллинджера 20, 2.",
        [
          { color: "#1565c0", label: "RVI" },
          { color: "#7c3aed", label: "SMA(20)" },
          { color: "rgba(124,58,237,0.35)", label: "полосы BB" },
        ],
        rviInner,
        "Если индекс на хаях, а RVI прижат к верху панели — рынок «спокоен» и уязвим к шоку.",
        [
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
        ],
        fearMeta
      );

    return (
      '<div id="isSentimentFearChartHost" class="sh-stack-cards sh-chart-host">' +
      cards +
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

  function attachChartDraw(host) {
    if (!host || !window.ChartDrawOverlay) return;
    window.ChartDrawOverlay.attach(host);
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
      '<div class="sh-position-wrap">' +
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
        attachChartDraw(container.querySelector("#pringShAdChartHost"));
      }
    } else if (kind === "position") {
      container.innerHTML = positionPanelHtml(sentimentPack(), opts);
      fillReadout(readoutId, "position");
    } else if (kind === "fear") {
      container.innerHTML = fearPanelHtml(rviPack(), opts);
      fillReadout(readoutId, "fear");
    } else if (kind === "pcr") {
      container.innerHTML = pcrPanelHtml(pcrPack(), {
        readoutId: readoutId,
        chartHostId: "pringShPcrChartHost",
      });
      fillReadout(readoutId, "pcr");
      attachChartDraw(container.querySelector("#pringShPcrChartHost"));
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
      if (typeof history !== "undefined" && history.replaceState) {
        history.replaceState(null, "", "#sentiment-" + id);
      }
    });
  }

  function openIndicesTab() {
    if (typeof window.openTabByName === "function") {
      window.openTabByName("indices");
      return;
    }
    const btn = document.querySelector('button[data-tab="indices"]');
    if (btn) btn.click();
  }

  function navigateTo(panelId) {
    const panel = panelId || "breadth";
    openIndicesTab();
    const run = function () {
      if (window.IndicesStocks && typeof window.IndicesStocks.mount === "function") {
        window.IndicesStocks.mount();
      }
      mount();
      const hub = document.getElementById("isSentimentHub");
      if (!hub) return;
      setPanel(hub, panel);
      const anchor = document.getElementById("sentiment") || hub;
      anchor.scrollIntoView({ behavior: "smooth", block: "start" });
    };
    requestAnimationFrame(function () {
      setTimeout(run, 60);
    });
  }

  function applySentimentHash() {
    const raw = (location.hash || "").replace(/^#/, "");
    if (raw === "sentiment") {
      navigateTo("breadth");
      return;
    }
    if (raw.indexOf("sentiment-") === 0) {
      navigateTo(raw.slice("sentiment-".length) || "breadth");
    }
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
      /* стек карточек — несколько SVG, без draw-overlay */
    }
    const fearHost = document.getElementById("isSentimentFearHost");
    if (fearHost) {
      fearHost.innerHTML = fearPanelHtml(rviPack());
      fillReadout("isSentimentFearReadout", "fear");
      /* стек карточек RVI — несколько SVG */
    }
    const pcrHost = document.getElementById("isSentimentPcrHost");
    if (pcrHost) {
      pcrHost.innerHTML = pcrPanelHtml(pcrPack());
      fillReadout("isSentimentPcrReadout", "pcr");
      attachChartDraw(document.getElementById("isSentimentPcrChartHost"));
    }
    wireTabs(hub);
  }

  window.SentimentHub = {
    mount: mount,
    navigateTo: navigateTo,
    mountPringEmbed: mountPringEmbed,
    openPanel: function (id) {
      const hub = document.getElementById("isSentimentHub");
      if (hub && id) setPanel(hub, id);
    },
  };

  function bootIfVisible() {
    const tab = document.getElementById("tab-indices");
    if (tab && tab.classList.contains("active")) mount();
    applySentimentHash();
  }
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", bootIfVisible);
  } else {
    bootIfVisible();
  }
  window.addEventListener("hashchange", applySentimentHash);
})();