/* Вкладка 12 — Индексы и акции */
(function () {
  "use strict";

  function escapeHtml(s) {
    return String(s == null ? "" : s)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function fmtNum(v, digits) {
    if (v == null || Number.isNaN(Number(v))) return "—";
    return Number(v).toFixed(digits == null ? 2 : digits);
  }

  function vsClass(label) {
    if (!label) return "";
    if (String(label).indexOf("над") >= 0) return "above";
    if (String(label).indexOf("под") >= 0) return "below";
    return "";
  }

  function pageData() {
    return (
      (typeof DATA !== "undefined" && DATA) ||
      (typeof window !== "undefined" && window.DATA) ||
      null
    );
  }

  function renderGuide(obj) {
    return (
      '<div class="is-guide">' +
      '<div class="is-guide-row"><span class="is-guide-k">Что смотреть</span><span>' +
      escapeHtml(obj.look || "—") +
      "</span></div>" +
      '<div class="is-guide-row is-guide-bias"><span class="is-guide-k">Куда смотреть</span><span>' +
      escapeHtml(obj.bias || "—") +
      "</span></div>" +
      '<div class="is-guide-row is-guide-avoid"><span class="is-guide-k">Чего не делать</span><span>' +
      escapeHtml(obj.avoid || "—") +
      "</span></div>" +
      "</div>"
    );
  }

  function renderSnapshot(rows) {
    const body = (rows || [])
      .map(function (r) {
        const cls = vsClass(r.vs_ma200);
        return (
          "<tr>" +
          "<td>" +
          escapeHtml(r.id) +
          "</td>" +
          '<td class="num">' +
          fmtNum(r.last) +
          "</td>" +
          '<td class="num">' +
          fmtNum(r.ma200) +
          "</td>" +
          '<td class="num">' +
          fmtNum(r.dist_sma200) +
          "%</td>" +
          '<td class="num">' +
          fmtNum(r.roc37) +
          "%</td>" +
          '<td class="' +
          cls +
          '">' +
          escapeHtml(r.vs_ma200 || "—") +
          "</td>" +
          "<td>" +
          escapeHtml(r.verdict || "—") +
          "</td>" +
          "</tr>"
        );
      })
      .join("");
    return (
      '<div class="is-snapshot-wrap"><table class="is-snapshot">' +
      "<thead><tr><th>Тикер</th><th>Last</th><th>MA200</th><th>Dist%</th><th>ROC37%</th><th>vs MA200</th><th>Вывод</th></tr></thead>" +
      "<tbody>" +
      body +
      "</tbody></table></div>"
    );
  }

  function renderGrid(cards) {
    return (
      '<div class="is-grid">' +
      (cards || [])
        .map(function (c) {
          if (c.error) {
            return (
              '<article class="is-card"><h4>' +
              escapeHtml(c.id) +
              "</h4><p class=\"hint\">" +
              escapeHtml(c.error) +
              "</p></article>"
            );
          }
          return (
            '<article class="is-card" data-id="' +
            escapeHtml(c.id) +
            '">' +
            "<h4>" +
            escapeHtml(c.title || c.id) +
            "</h4>" +
            '<div class="is-card-host">' +
            (c.svg || "") +
            "</div>" +
            renderGuide(c) +
            "</article>"
          );
        })
        .join("") +
      "</div>"
    );
  }

  function optionsFromUniverse(universe, selected) {
    return (universe || [])
      .map(function (u) {
        const id = u.id || u;
        return (
          '<option value="' +
          escapeHtml(id) +
          '"' +
          (id === selected ? " selected" : "") +
          ">" +
          escapeHtml(id) +
          "</option>"
        );
      })
      .join("");
  }

  function rebuildCompareAndFocus(data) {
    const focusSel = document.getElementById("isFocusSel");
    const aSel = document.getElementById("isCompareA");
    const bSel = document.getElementById("isCompareB");
    if (!focusSel || !aSel || !bSel) return;
    const focusId = focusSel.value;
    const a = aSel.value;
    const b = bSel.value;
    // Client-side: swap focus SVG from prebuilt grid/focus if ids match; otherwise show note.
    const focusHost = document.getElementById("isFocusHost");
    const compareBox = document.getElementById("isCompareBox");
    const focus = data.focus || {};
    const grid = data.grid || [];
    if (focusHost) {
      const byId = data.focus_by_id || {};
      const picked = byId[focusId] || (focus.id === focusId ? focus : null);
      if (picked && picked.svg) {
        focusHost.innerHTML = picked.svg + renderGuide(picked);
      } else {
        const card = grid.find(function (c) {
          return c.id === focusId;
        });
        if (card && card.svg) {
          focusHost.innerHTML = card.svg + renderGuide(card);
        } else {
          focusHost.innerHTML = '<p class="hint">Нет SVG для ' + escapeHtml(focusId) + "</p>";
        }
      }
    }
    if (compareBox) {
      const ca = grid.find(function (c) {
        return c.id === a;
      });
      const cb = grid.find(function (c) {
        return c.id === b;
      });
      let verdict = data.compare && data.compare.verdict ? data.compare.verdict : "";
      if (ca && cb && ca.dist_sma200 != null && cb.dist_sma200 != null) {
        const da = Number(ca.dist_sma200);
        const db = Number(cb.dist_sma200);
        if (da > db + 1) {
          verdict =
            ca.id +
            " сильнее относительно MA200, чем " +
            cb.id +
            " (" +
            fmtNum(da) +
            "% vs " +
            fmtNum(db) +
            "%). Смотреть " +
            ca.id +
            ".";
        } else if (db > da + 1) {
          verdict =
            cb.id +
            " сильнее относительно MA200, чем " +
            ca.id +
            " (" +
            fmtNum(db) +
            "% vs " +
            fmtNum(da) +
            "%). Смотреть " +
            cb.id +
            ".";
        } else {
          verdict = ca.id + " и " + cb.id + " близки по Dist SMA200 — явного лидера силы нет.";
        }
      }
      compareBox.innerHTML =
        "<strong>Сравнение " +
        escapeHtml(a) +
        " vs " +
        escapeHtml(b) +
        ":</strong> " +
        escapeHtml(verdict) +
        "<br/>" +
        escapeHtml(a) +
        ": " +
        escapeHtml((ca && ca.vs_ma200) || "—") +
        ", Dist " +
        fmtNum(ca && ca.dist_sma200) +
        "%, ROC " +
        fmtNum(ca && ca.roc37) +
        "% · " +
        escapeHtml(b) +
        ": " +
        escapeHtml((cb && cb.vs_ma200) || "—") +
        ", Dist " +
        fmtNum(cb && cb.dist_sma200) +
        "%, ROC " +
        fmtNum(cb && cb.roc37) +
        "%";
    }
  }

  function mount() {
    const root = document.getElementById("isRoot");
    if (!root) return;
    const data = (pageData() && pageData().indicesStocks) || null;
    if (!data) {
      root.innerHTML = '<p class="hint">Нет данных вкладки «Индексы и акции». Пересоберите дашборд.</p>';
      return;
    }
    const universe = data.universe || [];
    const focusId = (data.focus && data.focus.id) || "IMOEX";
    const pair = (data.compare && data.compare.pair) || ["IMOEX", "SBER"];

    const rules = (data.reading_rules || [])
      .map(function (r) {
        return "<li>" + escapeHtml(r) + "</li>";
      })
      .join("");

    root.innerHTML =
      '<div class="is-verdict">' +
      "<h3>" +
      escapeHtml(data.breadth || "Скан индексов и акций") +
      "</h3>" +
      '<p class="is-now-do"><strong>Сейчас по сегментам:</strong> ' +
      escapeHtml(data.now_do || "") +
      "</p>" +
      "</div>" +
      '<div class="is-meta-bar">' +
      "<span>Срез: <b>" +
      escapeHtml(data.as_of || "—") +
      "</b></span>" +
      "<span>MA50 / MA200 / ROC(37) · Dist from SMA200</span>" +
      "<span>" +
      escapeHtml(data.source || "MOEX ISS") +
      "</span>" +
      "</div>" +
      '<ol class="is-rules">' +
      rules +
      "</ol>" +
      '<div class="is-controls">' +
      '<label>Focus <select id="isFocusSel">' +
      optionsFromUniverse(universe, focusId) +
      "</select></label>" +
      '<label>Сравнить A <select id="isCompareA">' +
      optionsFromUniverse(universe, pair[0]) +
      "</select></label>" +
      '<label>B <select id="isCompareB">' +
      optionsFromUniverse(universe, pair[1]) +
      "</select></label>" +
      "</div>" +
      renderSnapshot(data.snapshot) +
      '<h3 class="is-section-title">Focus · Dist from SMA(200)</h3>' +
      '<div id="isFocusHost" class="is-focus-host"></div>' +
      '<div id="isCompareBox" class="is-compare"></div>' +
      '<h3 class="is-section-title">Сетка 3×3 · Close + MA50/MA200 + ROC(37)</h3>' +
      renderGrid(data.grid) +
      '<p class="is-disclaimer">' +
      escapeHtml(data.disclaimer || "Не является ИИР.") +
      "</p>";

    rebuildCompareAndFocus(data);
    ["isFocusSel", "isCompareA", "isCompareB"].forEach(function (id) {
      const el = document.getElementById(id);
      if (el) {
        el.addEventListener("change", function () {
          rebuildCompareAndFocus(data);
        });
      }
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", mount);
  } else {
    mount();
  }
})();
