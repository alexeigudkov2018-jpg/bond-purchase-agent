/* Панель трендов на главном дашборде: 6 рядов против SMA 200. */
(function (global) {
  "use strict";

  const TP = global.TrendPanel || {};

  function pageData() {
    try {
      if (typeof DATA !== "undefined" && DATA) return DATA;
    } catch (_) {}
    return global.DATA || {};
  }

  function pack() {
    return pageData().trendPanel || null;
  }

  function esc(v) {
    return String(v == null ? "" : v)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function fmt(v, digits) {
    if (v == null || !isFinite(Number(v))) return "—";
    return Number(v).toLocaleString("ru-RU", {
      minimumFractionDigits: digits == null ? 2 : digits,
      maximumFractionDigits: digits == null ? 2 : digits,
    });
  }

  function signed(v, digits) {
    if (v == null || !isFinite(Number(v))) return "—";
    const n = Number(v);
    return (n > 0 ? "+" : "") + fmt(n, digits);
  }

  function niceRange(min, max) {
    if (!isFinite(min) || !isFinite(max)) return { min: 0, max: 1 };
    if (min === max) {
      const pad = Math.abs(min) * 0.05 || 1;
      return { min: min - pad, max: max + pad };
    }
    const pad = (max - min) * 0.08;
    return { min: min - pad, max: max + pad };
  }

  function yearTicks(dates) {
    const ticks = [];
    let prev = "";
    dates.forEach(function (d, i) {
      const year = String(d || "").slice(0, 4);
      if (year && year !== prev) {
        ticks.push({ i: i, year: year });
        prev = year;
      }
    });
    return ticks;
  }

  function chartSvg(card) {
    const dates = card.d || [];
    const values = card.v || [];
    const sma = card.s || [];
    const n = Math.min(dates.length, values.length);
    if (n < 2) {
      return '<p class="tp-empty">Нет ряда для графика</p>';
    }
    const w = 360;
    const h = 168;
    const pad = { l: 38, r: 8, t: 8, b: 22 };
    const iw = w - pad.l - pad.r;
    const ih = h - pad.t - pad.b;
    let lo = Infinity;
    let hi = -Infinity;
    for (let i = 0; i < n; i += 1) {
      const v = values[i] == null || values[i] === "" ? NaN : Number(values[i]);
      if (isFinite(v)) {
        if (v < lo) lo = v;
        if (v > hi) hi = v;
      }
      const s = sma[i] == null || sma[i] === "" ? NaN : Number(sma[i]);
      if (isFinite(s)) {
        if (s < lo) lo = s;
        if (s > hi) hi = s;
      }
    }
    const rng = niceRange(lo, hi);
    const xAt = function (i) {
      return pad.l + (n <= 1 ? 0 : (i / (n - 1)) * iw);
    };
    const yAt = function (v) {
      return pad.t + ih - ((v - rng.min) / (rng.max - rng.min || 1)) * ih;
    };
    const pathOf = function (arr) {
      let d = "";
      let started = false;
      for (let i = 0; i < n; i += 1) {
        const v = arr[i] == null || arr[i] === "" ? NaN : Number(arr[i]);
        if (!isFinite(v)) {
          started = false;
          continue;
        }
        d += (started ? "L" : "M") + xAt(i).toFixed(1) + "," + yAt(v).toFixed(1);
        started = true;
      }
      return d;
    };
    const yTicks = [rng.min, (rng.min + rng.max) / 2, rng.max];
    const grid = yTicks
      .map(function (v) {
        const y = yAt(v).toFixed(1);
        return (
          '<line class="tp-gridline" x1="' +
          pad.l +
          '" y1="' +
          y +
          '" x2="' +
          (pad.l + iw) +
          '" y2="' +
          y +
          '"/>' +
          '<text class="tp-ylab" x="' +
          (pad.l - 4) +
          '" y="' +
          (Number(y) + 3) +
          '" text-anchor="end">' +
          esc(fmt(v, card.kind === "yield" ? 1 : v >= 1000 ? 0 : 1)) +
          "</text>"
        );
      })
      .join("");
    const xlab = yearTicks(dates)
      .map(function (tick) {
        return (
          '<text class="tp-xlab" x="' +
          xAt(tick.i).toFixed(1) +
          '" y="' +
          (h - 6) +
          '" text-anchor="middle">' +
          esc(tick.year) +
          "</text>"
        );
      })
      .join("");
    return (
      '<svg class="tp-chart" viewBox="0 0 ' +
      w +
      " " +
      h +
      '" role="img" aria-label="' +
      esc((card.code || "") + " и средняя 200") +
      '">' +
      grid +
      '<path class="tp-sma" d="' +
      pathOf(sma) +
      '"/>' +
      '<path class="tp-line" d="' +
      pathOf(values) +
      '"/>' +
      xlab +
      "</svg>"
    );
  }

  function statLine(card) {
    const last = card.kind === "yield" ? fmt(card.last, 2) + "%" : fmt(card.last, 2);
    const chg =
      card.kind === "yield"
        ? "за год " + signed(card.chg_1y, 2) + " п.п."
        : "за год " + signed(card.chg_1y, 1) + "%";
    const side = card.side === "above" ? "выше средней" : card.side === "below" ? "ниже средней" : "у средней";
    return last + " · " + chg + ' · <span class="tp-side">' + side + "</span>";
  }

  function render(hostId) {
    const host = document.getElementById(hostId || "trendPanelHost");
    if (!host) return;
    const data = pack();
    const cards = (data && data.cards) || [];
    if (!data || !data.ok || !cards.length) {
      host.innerHTML =
        '<p class="tp-empty">' +
        esc((data && data.note) || "Нет данных панели трендов.") +
        "</p>";
      return;
    }
    const asOf = data.as_of ? String(data.as_of).split("-").reverse().join(".") : "—";
    host.innerHTML =
      '<div class="tp-head">' +
      "<div>" +
      "<h3>Панель трендов</h3>" +
      '<p class="hint">Закрытие ' +
      esc(asOf) +
      " · линия и средняя за 200 сессий · общее окно с " +
      esc(String(data.from || "2021").slice(0, 4)) +
      " года. Для доходности КБД рост линии означает рост ставки.</p>" +
      "</div>" +
      '<button type="button" class="tp-close" id="tpCloseBtn">Скрыть</button>' +
      "</div>" +
      '<div class="tp-grid">' +
      cards
        .map(function (card) {
          return (
            '<article class="tp-card" data-kind="' +
            esc(card.kind || "price") +
            '" data-side="' +
            esc(card.side || "") +
            '">' +
            '<div class="tp-card-top"><span class="tp-code">' +
            esc(card.code || "") +
            '</span><span class="tp-title">' +
            esc(card.title || "") +
            "</span></div>" +
            '<div class="tp-stat">' +
            statLine(card) +
            "</div>" +
            chartSvg(card) +
            "</article>"
          );
        })
        .join("") +
      "</div>" +
      '<div class="tp-legend"><span>Ряд</span><span class="tp-leg-sma">Средняя 200 сессий</span></div>';
    const closeBtn = document.getElementById("tpCloseBtn");
    if (closeBtn) closeBtn.addEventListener("click", function () {
      setOpen(false);
    });
  }

  function setOpen(open) {
    const host = document.getElementById("trendPanelHost");
    const btn = document.getElementById("mhTrendPanelBtn");
    if (!host) return;
    host.hidden = !open;
    host.classList.toggle("is-open", !!open);
    if (btn) {
      btn.setAttribute("aria-expanded", open ? "true" : "false");
      btn.textContent = open ? "Скрыть панель трендов" : "Панель трендов";
    }
    if (open) {
      render("trendPanelHost");
      host.scrollIntoView({ behavior: "smooth", block: "start" });
    }
  }

  function toggle() {
    const host = document.getElementById("trendPanelHost");
    setOpen(!(host && !host.hidden));
  }

  function bind() {
    const btn = document.getElementById("mhTrendPanelBtn");
    if (btn && !btn.dataset.bound) {
      btn.dataset.bound = "1";
      btn.addEventListener("click", toggle);
    }
    if (location.hash === "#trends") setOpen(true);
  }

  function init() {
    bind();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }

  TP.render = render;
  TP.toggle = toggle;
  TP.setOpen = setOpen;
  global.TrendPanel = TP;
})(typeof window !== "undefined" ? window : globalThis);
