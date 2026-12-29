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
    let tail =
      " Ширина и позиционирование читаем раздельно: слабый BPI при нейтральных физиках и осторожных юриках — рынок без кульминации, но уязвим.";
    if (s && s.aaii && s.aaii.zone && s.aaii.zone.id === "euphoria") {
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
    let svg =
      '<svg class="sh-sent-chart" viewBox="0 0 ' +
      W +
      " " +
      H +
      '" role="img" aria-label="IMOEX, физики и институционалы">';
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
      svg +=
        '<rect x="' +
        L +
        '" y="' +
        pane.top +
        '" width="' +
        iw +
        '" height="' +
        (pane.bot - pane.top) +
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
        if (d) svg += '<path d="' + d + '" fill="none" stroke="#2c4a6e" stroke-width="1.4"/>';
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
    svg += "</svg>";
    return svg;
  }

  function positionPanelHtml(s) {
    if (!s || !s.ok) {
      return (
        '<p class="hint">Нет данных позиционирования (futoiSentiment). Пересоберите дашборд.</p>'
      );
    }
    return (
      '<div class="sh-position-wrap">' +
      '<p class="sh-foot">' +
      esc(s.delay_note || "") +
      " Пороги: физики &gt;75% эйфория, &lt;35% пессимизм; институционалы &gt;80 высокая экспозиция, &lt;40 низкая. Не является ИИР.</p>" +
      '<div class="sh-sensors">' +
      sensorHtml(s.aaii, "aaii") +
      sensorHtml(s.naaim, "naaim") +
      "</div>" +
      chartHtml(s) +
      '<p class="hint">Дальше в этом блоке: перевёрнутый RVI + BB, Put/Call IMOEX — тот же стек, что DecisionPoint.</p>' +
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
    let strip = hub.querySelector("#isSentimentStrip");
    const ctxId = "isSentimentContext";
    let ctx = document.getElementById(ctxId);
    if (!strip) {
      const head = hub.querySelector(".sentiment-hub-head");
      const tabs = hub.querySelector(".sentiment-hub-tabs");
      const frag = stripHtml(mkt, s, rvi);
      if (head && tabs) {
        tabs.insertAdjacentHTML("beforebegin", frag);
        tabs.insertAdjacentHTML(
          "beforebegin",
          '<p class="sentiment-hub-context" id="' + ctxId + '">' + esc(composeContext(mkt, s, rvi)) + "</p>"
        );
      }
    } else {
      strip.outerHTML = stripHtml(mkt, s, rvi);
      ctx = document.getElementById(ctxId);
      if (ctx) ctx.textContent = composeContext(mkt, s, rvi);
    }
    const posHost = document.getElementById("isSentimentPositionHost");
    if (posHost) posHost.innerHTML = positionPanelHtml(s);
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