/**
 * Лупа для статических SVG: зум/пан по оси времени (X).
 * Кнопки: 6м / 1г / всё / сброс. Колесо и drag при активной лупе.
 */
(function () {
  "use strict";

  // Только непосредственные хосты SVG — не внешние карточки (.is-card),
  // иначе появляется вторая панель лупы.
  var HOST_SEL =
    ".bp-chart-host, .is-focus-host, .is-card-host, .is-gallery-card, " +
    ".ce-chart-host, .rl-chart-host, .zw-chart-host, " +
    ".rrg-chart-host, .rrg-chart-wrap, .murphy-host, .sctr-host, " +
    "[data-svg-lupa], .svg-lupa-wrap";

  // Доля ширины viewBox ≈ окно истории (правый край якорь).
  var PRESET_FRAC = { "6m": 0.16, "1y": 0.32, all: 1 };

  function parseViewBox(svg) {
    var raw = (svg.getAttribute("viewBox") || "").trim().split(/[\s,]+/);
    if (raw.length >= 4) {
      return {
        x: parseFloat(raw[0]) || 0,
        y: parseFloat(raw[1]) || 0,
        w: parseFloat(raw[2]) || 1,
        h: parseFloat(raw[3]) || 1,
      };
    }
    return {
      x: 0,
      y: 0,
      w: parseFloat(svg.getAttribute("width")) || 720,
      h: parseFloat(svg.getAttribute("height")) || 360,
    };
  }

  function setViewBox(svg, vb) {
    svg.setAttribute(
      "viewBox",
      vb.x.toFixed(2) + " " + vb.y.toFixed(2) + " " + vb.w.toFixed(2) + " " + vb.h.toFixed(2)
    );
  }

  function clampX(vb, base) {
    var w = Math.min(Math.max(vb.w, base.w * 0.06), base.w);
    var x = Math.min(Math.max(vb.x, base.x), base.x + base.w - w);
    return { x: x, y: base.y, w: w, h: base.h };
  }

  function preset(base, key) {
    var frac = PRESET_FRAC[key];
    if (frac == null) frac = 1;
    var w = base.w * frac;
    return clampX({ x: base.x + base.w - w, y: base.y, w: w, h: base.h }, base);
  }

  function pickSvg(host) {
    var svg = host.querySelector(
      "svg.bp-dual, svg.bp-svg, svg.is-card-svg, svg.rrg-svg, svg.murphy-svg, svg.sctr-svg, svg"
    );
    if (!svg || svg.classList.contains("bp-spark")) return null;
    return svg;
  }

  function ensureToolbar(host) {
    var bar = host.querySelector(":scope > .svg-lupa-bar");
    if (bar) return bar;
    bar = document.createElement("div");
    bar.className = "svg-lupa-bar";
    bar.innerHTML =
      '<button type="button" class="svg-lupa-toggle" title="Включить лупу">🔍 Лупа</button>' +
      '<button type="button" data-preset="6m" title="Последние ~6 месяцев">6м</button>' +
      '<button type="button" data-preset="1y" title="Последний ~1 год">1г</button>' +
      '<button type="button" data-preset="all" title="Вся история на графике">всё</button>' +
      '<button type="button" data-preset="reset" title="Сброс к 1 году">↺</button>' +
      '<span class="svg-lupa-hint">колесо · drag по времени</span>';
    host.insertBefore(bar, host.firstChild);
    return bar;
  }

  function enhanceHost(host) {
    if (!host) return;
    // Лупа + рисование в одной панели (хаб настроения).
    if (host.classList && host.classList.contains("chart-draw-host")) return;
    if (host.querySelector && host.querySelector(":scope > .chart-draw-toolbar")) return;
    // Клиентская лупа по рядам (BPI) — не трогаем viewBox.
    if (host.getAttribute("data-series-lupa") === "1") return;
    if (host.closest && host.closest('[data-series-lupa="1"]')) return;
    var svg = pickSvg(host);
    if (!svg) return;
    if (svg.closest && svg.closest('[data-series-lupa="1"]')) return;

    // Новый SVG после remount — перепривязать.
    if (svg.dataset.lupaBound === "1" && host.dataset.svgLupaReady === "1") return;

    var oldBar = host.querySelector(":scope > .svg-lupa-bar");
    if (oldBar && svg.dataset.lupaBound !== "1") oldBar.remove();

    host.classList.add("svg-lupa-host");
    host.dataset.svgLupaReady = "1";
    svg.dataset.lupaBound = "1";

    // База — исходный viewBox до зума (из атрибута в разметке).
    var baseAttr = svg.getAttribute("data-lupa-base");
    var base;
    if (baseAttr) {
      try {
        base = JSON.parse(baseAttr);
      } catch (e) {
        base = null;
      }
    }
    if (!base) {
      base = parseViewBox(svg);
      svg.setAttribute("data-lupa-base", JSON.stringify(base));
    }

    // Стартуем с полной ширины — иначе ось/подписи слева обрезаются.
    var cur = { x: base.x, y: base.y, w: base.w, h: base.h };
    setViewBox(svg, cur);

    var bar = ensureToolbar(host);
    var lupaOn = false;
    var dragging = false;
    var lastX = 0;

    function apply(next) {
      cur = clampX(next, base);
      setViewBox(svg, cur);
    }

    function setLupa(on) {
      lupaOn = !!on;
      host.classList.toggle("svg-lupa-on", lupaOn);
      var btn = bar.querySelector(".svg-lupa-toggle");
      if (btn) btn.classList.toggle("active", lupaOn);
    }

    bar.onclick = function (ev) {
      var t = ev.target && ev.target.closest ? ev.target.closest("button") : null;
      if (!t || !bar.contains(t)) return;
      if (t.classList.contains("svg-lupa-toggle")) {
        setLupa(!lupaOn);
        return;
      }
      var p = t.getAttribute("data-preset");
      if (p === "reset") apply(preset(base, "1y"));
      else if (p === "6m" || p === "1y" || p === "all") apply(preset(base, p));
      setLupa(true);
    };

    svg.onwheel = function (ev) {
      if (!lupaOn && !ev.altKey) return;
      ev.preventDefault();
      ev.stopPropagation();
      var rect = svg.getBoundingClientRect();
      var mx = (ev.clientX - rect.left) / Math.max(rect.width, 1);
      var factor = ev.deltaY < 0 ? 0.82 : 1.22;
      var nw = cur.w * factor;
      var nx = cur.x + mx * (cur.w - nw);
      apply({ x: nx, y: base.y, w: nw, h: base.h });
      if (!lupaOn) setLupa(true);
    };

    svg.onpointerdown = function (ev) {
      if (!lupaOn || ev.button !== 0) return;
      dragging = true;
      lastX = ev.clientX;
      try {
        svg.setPointerCapture(ev.pointerId);
      } catch (e) {}
      host.classList.add("svg-lupa-dragging");
    };
    svg.onpointermove = function (ev) {
      if (!dragging) return;
      var rect = svg.getBoundingClientRect();
      var dx = ((ev.clientX - lastX) / Math.max(rect.width, 1)) * cur.w;
      lastX = ev.clientX;
      apply({ x: cur.x - dx, y: base.y, w: cur.w, h: base.h });
    };
    function endDrag(ev) {
      if (!dragging) return;
      dragging = false;
      host.classList.remove("svg-lupa-dragging");
      try {
        if (ev && ev.pointerId != null) svg.releasePointerCapture(ev.pointerId);
      } catch (e) {}
    }
    svg.onpointerup = endDrag;
    svg.onpointercancel = endDrag;
  }

  function scan(root) {
    var scope = root && root.querySelectorAll ? root : document;
    if (root && root.matches && root.matches(HOST_SEL)) enhanceHost(root);
    var hosts = scope.querySelectorAll ? scope.querySelectorAll(HOST_SEL) : [];
    Array.prototype.forEach.call(hosts, enhanceHost);
    var naked = scope.querySelectorAll
      ? scope.querySelectorAll(
          "svg.rrg-svg, svg.murphy-svg, svg.sctr-svg, svg.bp-dual, svg.is-card-svg"
        )
      : [];
    Array.prototype.forEach.call(naked, function (svg) {
      if (svg.classList.contains("bp-spark")) return;
      if (svg.closest && svg.closest('[data-series-lupa="1"]')) return;
      if (svg.closest && svg.closest(".chart-draw-host")) return;
      var parent = svg.parentElement;
      if (!parent) return;
      if (parent.closest && parent.closest('[data-series-lupa="1"]')) return;
      if (!parent.classList.contains("svg-lupa-host") && !parent.matches(HOST_SEL)) {
        parent.classList.add("svg-lupa-wrap");
        parent.setAttribute("data-svg-lupa", "1");
      }
      enhanceHost(parent);
    });
  }

  var timer = null;
  function observe() {
    if (!document.body) return;
    new MutationObserver(function () {
      if (timer) clearTimeout(timer);
      timer = setTimeout(function () {
        scan(document);
      }, 80);
    }).observe(document.body, { childList: true, subtree: true });
  }

  window.SvgLupa = { scan: scan, enhanceHost: enhanceHost };

  function boot() {
    scan(document);
    observe();
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot);
  else boot();
})();
