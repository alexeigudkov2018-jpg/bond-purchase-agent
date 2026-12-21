/* FORTS базис · вменённая ставка · фандинг вечных — DATA.fortsBasis */
(function (global) {
  "use strict";

  const FB = global.FortsBasis || {};

  function pageData() {
    try {
      if (typeof DATA !== "undefined" && DATA) return DATA;
    } catch (_) {}
    return global.DATA || {};
  }

  function pack() {
    return pageData().fortsBasis || null;
  }

  function esc(v) {
    return String(v == null ? "" : v)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function fmtNum(v, digits) {
    if (v == null || v === "" || Number.isNaN(Number(v))) return "—";
    const n = Number(v);
    const d = digits == null ? 2 : digits;
    return n.toLocaleString("ru-RU", {
      minimumFractionDigits: d,
      maximumFractionDigits: d,
    });
  }

  function fmtPct(v, digits) {
    if (v == null || v === "" || Number.isNaN(Number(v))) return "—";
    const n = Number(v);
    const sign = n > 0 ? "+" : "";
    return sign + fmtNum(n, digits == null ? 2 : digits) + "%";
  }

  function toneClass(v, hot) {
    if (v == null || Number.isNaN(Number(v))) return "fb-na";
    const n = Number(v);
    const thr = hot == null ? 0.12 : hot;
    if (n >= thr) return "fb-pos";
    if (n <= -thr) return "fb-neg";
    return "fb-neu";
  }

  function skewClass(skew) {
    if (skew === "long") return "fb-long";
    if (skew === "short") return "fb-short";
    if (skew === "neutral") return "fb-neutral";
    return "fb-na";
  }

  function howtoHtml() {
    return (
      '<details class="fb-howto" id="fbHowto">' +
      "<summary>? Как работает система базиса и фандинга</summary>" +
      "<div>" +
      "<p>Базис показывает, насколько фьючерс дороже или дешевле спота. " +
      "Это не «прогноз цены», а снимок перекоса плечей и стоимости денег на FORTS.</p>" +
      "<h4>Контанго и бэквордация</h4>" +
      "<ul>" +
      "<li><strong>Контанго</strong> — фьючерс выше спота (базис &gt; 0). Часто норма для carry, " +
      "но сильный плюс у вечного = толпа в лонге с плечом.</li>" +
      "<li><strong>Бэквордация</strong> — фьючерс ниже спота (базис &lt; 0). " +
      "На макро часто хедж крупных игроков; на акциях — топливо для выноса вверх при сигнале покупки.</li>" +
      "</ul>" +
      "<h4>Вменённая ставка и RUSFAR</h4>" +
      "<ul>" +
      "<li>Для квартального: <span class=\"mono\">((Ф/С)−1)×(365/дней)×100%</span>. " +
      "Ближний контракт выбирается динамически по ASSETCODE (MIX / Si / CNY / GOLD) " +
      "и ближайшей LASTTRADEDATE; если до экспирации &lt; 3 торговых дней — берётся следующий квартал.</li>" +
      "<li>Спред к RUSFAR = вменённая − RUSFAR. Если вменённая заметно выше денежного рынка — " +
      "перегрев лонгов, плечи дорогие. Если сильно ниже — хедж-давление / бэквордация.</li>" +
      "</ul>" +
      "<h4>Вечные фьючерсы и фандинг</h4>" +
      "<ul>" +
      "<li>Вечный (однодневный с автопролонгацией) почти не «дотягивает» до экспирации — " +
      "его базис отражает перекос лонг/шорт «здесь и сейчас».</li>" +
      "<li>Годовой эквивалент фандинга ≈ базис% × 365 — удобный масштаб, не обещание доходности.</li>" +
      "<li>На акциях (SBERF, GAZPF и др.): сильный плюс — опасно докупать на хаях; " +
      "сильный минус — фильтр «не мешать» бычьему сигналу.</li>" +
      "</ul>" +
      "<h4>Как использовать как фильтр</h4>" +
      "<ul>" +
      "<li>Сигнал покупки + базис сильно плюс → снизить размер / не брать плечо.</li>" +
      "<li>Сигнал покупки + базис минус → перекос шортов может усилить движение вверх.</li>" +
      "<li>Около нуля → смотрите технику, RRG, дивиденды и качество эмитента.</li>" +
      "</ul>" +
      "<p class=\"fb-disc\">Материал не является индивидуальной инвестиционной рекомендацией (не ИИР).</p>" +
      "</div></details>"
    );
  }

  function macroTableHtml(p) {
    const rows = p.macro || [];
    if (!rows.length) {
      return '<p class="fb-empty">Нет макро-строк FORTS (soft-fail или пустой снимок).</p>';
    }
    const body = rows
      .map(function (r) {
        const spot = (r.spot && r.spot.px) != null ? r.spot.px : null;
        const perp = r.perpetual || {};
        const q = r.quarterly || null;
        const verd = r.verdict || {};
        const futLbl =
          (perp.secid || "—") +
          (q && q.secid ? " / " + q.secid : "");
        const basis =
          perp.basis_pct != null
            ? perp.basis_pct
            : q && q.basis_pct != null
              ? q.basis_pct
              : null;
        const implied = q && q.implied_ann != null ? q.implied_ann : null;
        const spread = q && q.spread_rusfar != null ? q.spread_rusfar : null;
        const code = verd.code || "na";
        return (
          '<tr class="fb-row-' +
          esc(code) +
          '">' +
          '<td class="fb-asset">' +
          esc(r.title || r.id) +
          "</td>" +
          '<td class="num">' +
          esc(fmtNum(spot, 2)) +
          "</td>" +
          "<td>" +
          esc(futLbl) +
          "</td>" +
          '<td class="num ' +
          toneClass(basis) +
          '">' +
          esc(fmtPct(basis, 2)) +
          "</td>" +
          '<td class="num">' +
          esc(fmtPct(implied, 1)) +
          "</td>" +
          '<td class="num ' +
          toneClass(spread, 3) +
          '">' +
          esc(spread == null ? "—" : (spread > 0 ? "+" : "") + fmtNum(spread, 1) + " п.п.") +
          "</td>" +
          '<td class="fb-verdict"><strong>' +
          esc(verd.title || "—") +
          "</strong>" +
          esc(verd.text || "") +
          "</td>" +
          "</tr>"
        );
      })
      .join("");
    return (
      '<div class="fb-table-wrap"><table class="fb-table"><thead><tr>' +
      "<th>Актив</th><th class=\"num\">Спот</th><th>Вечный / Кварт.</th>" +
      "<th class=\"num\">Базис %</th><th class=\"num\">Вменённая (% год.)</th>" +
      "<th class=\"num\">Спред к RUSFAR</th><th>Вердикт / Что делать</th>" +
      "</tr></thead><tbody>" +
      body +
      "</tbody></table></div>"
    );
  }

  function equityTableHtml(p) {
    const rows = p.equities || [];
    if (!rows.length) {
      return (
        '<p class="fb-empty">Активных вечных фьючерсов на акции терминала сейчас нет ' +
        "(или ISS soft-fail). Колонка «Фьюч. базис» появится, когда на FORTS будет *F.</p>"
      );
    }
    const body = rows
      .map(function (r) {
        const verd = r.verdict || {};
        const skew = verd.skew || "na";
        return (
          '<tr class="fb-row-' +
          esc(verd.code || "na") +
          '">' +
          '<td class="fb-asset">' +
          esc(r.ticker) +
          " / " +
          esc(r.fut_secid) +
          "</td>" +
          '<td class="num">' +
          esc(fmtNum(r.spot, 2)) +
          "</td>" +
          '<td class="num">' +
          esc(fmtNum(r.fut, 2)) +
          "</td>" +
          '<td class="num ' +
          toneClass(r.basis_pct) +
          '">' +
          esc(fmtPct(r.basis_pct, 2)) +
          "</td>" +
          "<td>" +
          esc(
            skew === "long"
              ? "лонги"
              : skew === "short"
                ? "шорты"
                : skew === "neutral"
                  ? "нейтрально"
                  : "—"
          ) +
          "</td>" +
          '<td class="fb-verdict">' +
          esc(verd.text || verd.title || "—") +
          "</td>" +
          "</tr>"
        );
      })
      .join("");
    return (
      '<div class="fb-table-wrap"><table class="fb-table"><thead><tr>' +
      "<th>Акция / Фьючерс</th><th class=\"num\">Спот</th><th class=\"num\">Фьючерс</th>" +
      "<th class=\"num\">Базис %</th><th>Перекос</th><th>Что делать</th>" +
      "</tr></thead><tbody>" +
      body +
      "</tbody></table></div>"
    );
  }

  function sentimentPack() {
    return pageData().futoiSentiment || null;
  }

  function fmtShare(v) {
    if (v == null || Number.isNaN(Number(v))) return "—";
    return fmtNum(v, 1) + "%";
  }

  function sensorHtml(block, kind) {
    const value = block && block.value != null ? Number(block.value) : null;
    const zone = (block && block.zone) || {};
    const width = value == null ? 0 : Math.max(0, Math.min(100, value));
    return (
      '<div class="fb-sensor fb-sensor-' +
      esc(kind) +
      " fb-zone-" +
      esc(zone.id || "na") +
      '">' +
      '<div class="fb-sensor-k">' +
      esc(kind === "naaim" ? "Институционалы" : kind === "aaii" ? "Физики" : (block && block.label) || kind) +
      "</div>" +
      '<div class="fb-sensor-v">' +
      (kind === "naaim" ? fmtNum(value, 1) : fmtShare(value)) +
      "</div>" +
      '<div class="fb-sensor-z">' +
      esc(zone.title || "нет данных") +
      "</div>" +
      '<div class="fb-sensor-bar"><i style="width:' +
      width +
      '%"></i></div>' +
      '<p class="fb-sensor-h">' +
      esc(zone.hint || "") +
      "</p>" +
      '<p class="fb-sensor-w">' +
      esc((block && block.what) || "") +
      "</p>" +
      "</div>"
    );
  }

  function fmtInt(v) {
    if (v == null || v === "" || Number.isNaN(Number(v))) return "—";
    return Math.round(Number(v)).toLocaleString("ru-RU");
  }

  function positionsTableHtml(s) {
    const legs = (s && s.legs) || [];
    if (!legs.length) return "";
    const body = legs
      .map(function (leg) {
        return (
          "<tr><td class=\"fb-asset\">" +
          esc(leg.label || leg.asset || "") +
          "</td><td class=\"num\">" +
          fmtInt(leg.fiz_long) +
          "</td><td class=\"num\">" +
          fmtInt(leg.fiz_short) +
          "</td><td class=\"num\">" +
          fmtInt(leg.yur_long) +
          "</td><td class=\"num\">" +
          fmtInt(leg.yur_short) +
          "</td><td class=\"num\">" +
          fmtShare(leg.fiz_long_share) +
          "</td><td class=\"num\">" +
          fmtShare(leg.yur_long_share) +
          "</td></tr>"
        );
      })
      .join("");
    return (
      '<div class="fb-table-wrap"><table class="fb-table fb-pos-table">' +
      "<thead><tr><th>Фьючерс</th>" +
      '<th class="num">Физ лонг</th><th class="num">Физ шорт</th>' +
      '<th class="num">Юр лонг</th><th class="num">Юр шорт</th>' +
      '<th class="num">Лонг физ</th><th class="num">Лонг юр</th>' +
      "</tr></thead><tbody>" +
      body +
      "</tbody></table></div>" +
      '<p class="fb-sensor-w">Контракты из дневной таблицы открытых позиций Мосбиржи, все серии актива. Доли считаются от суммы лонга и шорта.</p>'
    );
  }

  function barColor(kind, value) {
    if (value == null || Number.isNaN(Number(value))) return "#b0a890";
    const n = Number(value);
    if (kind === "aaii") {
      if (n > 75) return "#8c2f2f";
      if (n < 35) return "#1b6b3a";
      return "#b89856";
    }
    if (n >= 80) return "#8c2f2f";
    if (n <= 40) return "#1b6b3a";
    return "#3d6f8c";
  }

  function sentimentChartHtml(s) {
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
      '<svg class="fb-sent-chart" viewBox="0 0 ' +
      W +
      " " +
      H +
      '" role="img" aria-label="IMOEX, физики и институционалы">';
    const divs = Array.isArray(s && s.divergences) ? s.divergences : [];
    const paneScale = {};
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
      paneScale[pane.key] = { yAt: yAt, lo: lo, hi: hi };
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
        '" class="fb-sent-lbl">' +
        esc(pane.title) +
        "</text>";
      svg +=
        '<text x="' +
        (L - 6) +
        '" y="' +
        (pane.top + 10) +
        '" text-anchor="end" class="fb-sent-ax">' +
        fmtNum(hi, 0) +
        "</text>";
      svg +=
        '<text x="' +
        (L - 6) +
        '" y="' +
        (pane.bot - 2) +
        '" text-anchor="end" class="fb-sent-ax">' +
        fmtNum(lo, 0) +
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
          const y = yAt(Math.max(lo, Math.min(hi, v)));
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
            '"><title>' +
            esc(p.date + " · " + pane.title + " " + fmtNum(v, 1)) +
            "</title></rect>";
        });
      }
    });
    divs.forEach(function (mark) {
        const i1 = Number(mark.i1);
        const i2 = Number(mark.i2);
        if (!Number.isFinite(i1) || !Number.isFinite(i2)) return;
        const color = mark.kind === "bull" ? "#1b6b3a" : "#8c2f2f";
        const label =
          (mark.kind === "bull"
            ? "бычья дивергенция: физики ниже, институционалы выше"
            : "медвежья дивергенция: физики выше, институционалы ниже") +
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
          svg +=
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
            '" stroke-width="1.2" stroke-dasharray="3 2"/>';
          svg +=
            '<circle cx="' +
            x1.toFixed(1) +
            '" cy="' +
            y1.toFixed(1) +
            '" r="2.4" fill="#fff" stroke="' +
            color +
            '" stroke-width="1.2"><title>' +
            esc(label) +
            "</title></circle>";
          svg +=
            '<circle cx="' +
            x2.toFixed(1) +
            '" cy="' +
            y2.toFixed(1) +
            '" r="3.2" fill="' +
            color +
            '"><title>' +
            esc(label) +
            "</title></circle>";
        });
    });
    svg +=
      '<text x="' +
      L +
      '" y="' +
      (H - 2) +
      '" class="fb-sent-ax">' +
      esc(hist[0].date) +
      "</text>";
    svg +=
      '<text x="' +
      (W - R) +
      '" y="' +
      (H - 2) +
      '" text-anchor="end" class="fb-sent-ax">' +
      esc(hist[hist.length - 1].date) +
      "</text>";
    svg += "</svg>";
    return (
      '<div class="fb-sent-chart-wrap">' +
      svg +
      '<p class="fb-sensor-w">Сверху IMOEX, ниже дневные физики и институционалы. Пунктир: 35 и 75 для физиков, 40 и 80 для институционалов. Зелёная метка — физики ниже, институционалы выше. Красная — физики выше, институционалы ниже.</p>' +
      "</div>"
    );
  }

  function retailPack() {
    return pageData().retailFlows || null;
  }

  function fmtBln(v) {
    if (v == null || Number.isNaN(Number(v))) return "—";
    return fmtNum(v, 1) + " млрд";
  }

  function fmtNavBln(v) {
    if (v == null || Number.isNaN(Number(v))) return "—";
    return fmtNum(Number(v) / 1e9, 1);
  }

  function signedBln(v) {
    if (v == null || Number.isNaN(Number(v))) return "—";
    const n = Number(v) / 1e9;
    const sign = n > 0 ? "+" : "";
    return sign + fmtNum(n, 1);
  }

  function retailFlowsHtml() {
    const p = retailPack();
    if (!p || !p.ok) {
      return (
        '<div class="fb-retail" id="fbRetailFlows"><p class="fb-empty">' +
        esc((p && p.note) || "Нет месячного среза потоков розницы.") +
        "</p></div>"
      );
    }
    const moex = p.moex || {};
    const cbr = p.cbr || {};
    const funds = p.funds || {};
    const rgbi = p.rgbi || {};
    const stockLine = ((moex.stocks || [])
      .map(function (row) {
        return esc(row.name) + " " + fmtNum(row.weight, 1) + "%";
      })
      .join(" · "));
    const bpifLine = ((moex.bpifs || [])
      .slice(0, 6)
      .map(function (row) {
        return esc(row.ticker) + " " + fmtNum(row.weight, 1) + "%";
      })
      .join(" · "));
    const fundRows = ((funds.items || [])
      .map(function (row) {
        return (
          "<tr><td class=\"fb-asset\">" +
          esc(row.ticker || "") +
          "</td><td>" +
          esc(row.kind === "equity" ? "акции" : "денежный рынок") +
          "</td><td class=\"num\">" +
          fmtNavBln(row.nav) +
          "</td><td class=\"num\">" +
          signedBln(row.flow) +
          "</td><td class=\"num\">" +
          esc(row.date || "—") +
          "</td></tr>"
        );
      })
      .join(""));
    return (
      '<div class="fb-retail" id="fbRetailFlows">' +
      '<div class="fb-head"><h3>Потоки розницы и фондов</h3>' +
      '<span class="fb-meta">' +
      esc(moex.period || cbr.period || p.as_of || "") +
      (p.stale ? " · кэш" : "") +
      "</span></div>" +
      '<p class="fb-sensor-h">Физики и институционалы остаются двумя отдельными датчиками выше. Ниже месячные срезы Мосбиржи и Банка России, дневная СЧА фондов и позиции RGBI.</p>' +
      '<div class="fb-retail-grid">' +
      '<div class="fb-retail-card">' +
      "<h4>Мосбиржа · частные инвесторы</h4>" +
      '<p class="fb-retail-lead">' +
      esc(moex.period || "месяц н/д") +
      (moex.published_at ? " · релиз " + esc(String(moex.published_at).slice(0, 10)) : "") +
      "</p>" +
      '<div class="fb-table-wrap"><table class="fb-table"><tbody>' +
      "<tr><td>Вложения в бумаги</td><td class=\"num\">" +
      fmtBln(moex.invest_bln) +
      "</td></tr>" +
      "<tr><td>Облигации</td><td class=\"num\">" +
      fmtBln(moex.bonds_bln) +
      "</td></tr>" +
      "<tr><td>Акции</td><td class=\"num\">" +
      fmtBln(moex.equities_bln) +
      "</td></tr>" +
      "<tr><td>Фонды</td><td class=\"num\">" +
      fmtBln(moex.funds_bln) +
      "</td></tr>" +
      "<tr><td>Инвесторы / счета</td><td class=\"num\">" +
      (moex.investors_mln == null ? "—" : fmtNum(moex.investors_mln, 1) + " млн") +
      " / " +
      (moex.accounts_mln == null ? "—" : fmtNum(moex.accounts_mln, 1) + " млн") +
      "</td></tr>" +
      "<tr><td>Доля оборота акции / облигации / FORTS</td><td class=\"num\">" +
      fmtShare(moex.equity_turnover_share) +
      " / " +
      fmtShare(moex.bond_turnover_share) +
      " / " +
      fmtShare(moex.forts_turnover_share) +
      "</td></tr>" +
      "</tbody></table></div>" +
      (stockLine ? '<p class="fb-sensor-w">Народный портфель: ' + stockLine + "</p>" : "") +
      (bpifLine ? '<p class="fb-sensor-w">БПИФы в портфеле: ' + bpifLine + "</p>" : "") +
      "</div>" +
      '<div class="fb-retail-card">' +
      "<h4>Банк России · кто покупал</h4>" +
      '<p class="fb-retail-lead">' +
      esc(cbr.period || "месяц н/д") +
      "</p>" +
      '<div class="fb-table-wrap"><table class="fb-table"><tbody>' +
      "<tr><td>Розница, акции вторичный рынок</td><td class=\"num\">" +
      fmtBln(cbr.retail_equity_net_bln) +
      "</td></tr>" +
      "<tr><td>Предыдущий месяц</td><td class=\"num\">" +
      fmtBln(cbr.retail_equity_prev_bln) +
      "</td></tr>" +
      "<tr><td>С начала года / прошлый год</td><td class=\"num\">" +
      fmtBln(cbr.retail_equity_ytd_bln) +
      " / " +
      fmtBln(cbr.retail_equity_prev_year_bln) +
      "</td></tr>" +
      "<tr><td>Акции первичный + вторичный</td><td class=\"num\">" +
      fmtBln(cbr.retail_equity_primary_secondary_bln) +
      "</td></tr>" +
      "<tr><td>Корп. облигации / ОФЗ / депозиты</td><td class=\"num\">" +
      fmtBln(cbr.retail_corp_bonds_bln) +
      " / " +
      fmtBln(cbr.retail_ofz_bln) +
      " / " +
      fmtBln(cbr.retail_deposits_bln) +
      "</td></tr>" +
      "<tr><td>НФО / СЗКО / нефинансы, акции</td><td class=\"num\">" +
      fmtBln(cbr.nfo_equity_bln) +
      " / " +
      fmtBln(cbr.szko_equity_bln) +
      " / " +
      fmtBln(cbr.nonfin_equity_bln) +
      "</td></tr>" +
      "</tbody></table></div>" +
      '<p class="fb-sensor-w">Обзор рисков финансовых рынков. Нетто-покупки розницы на вторичных биржевых торгах акциями.</p>' +
      "</div>" +
      "</div>" +
      '<div class="fb-retail-card">' +
      "<h4>СЧА фондов · акции против денежного рынка</h4>" +
      '<p class="fb-retail-lead">СЧА ' +
      esc(funds.as_of || "—") +
      " · доля фондов акций " +
      fmtShare(funds.equity_share) +
      " · приток акций " +
      signedBln(funds.equity_flow) +
      " млрд · денежный рынок " +
      signedBln(funds.cash_flow) +
      " млрд</p>" +
      '<div class="fb-table-wrap"><table class="fb-table"><thead><tr>' +
      "<th>Фонд</th><th>Тип</th><th class=\"num\">СЧА, млрд</th><th class=\"num\">Оценка притока, млрд</th><th class=\"num\">Дата</th>" +
      "</tr></thead><tbody>" +
      fundRows +
      "</tbody></table></div>" +
      '<p class="fb-sensor-w">Приток оценён по изменению СЧА за вычетом переоценки пая. Это соседний срез к обороту фондов у институционалов.</p>' +
      "</div>" +
      '<div class="fb-retail-card">' +
      "<h4>RGBI · открытые позиции юрлиц и физлиц</h4>" +
      '<p class="fb-retail-lead">позиции ' +
      esc(rgbi.as_of || "—") +
      " · лонг юр " +
      fmtShare(rgbi.yur_long_share) +
      " · лонг физ " +
      fmtShare(rgbi.fiz_long_share) +
      "</p>" +
      '<div class="fb-table-wrap"><table class="fb-table fb-pos-table"><thead><tr>' +
      "<th>Группа</th><th class=\"num\">Лонг</th><th class=\"num\">Шорт</th><th class=\"num\">Доля лонга</th>" +
      "</tr></thead><tbody>" +
      "<tr><td class=\"fb-asset\">Юрлица</td><td class=\"num\">" +
      fmtInt(rgbi.yur_long) +
      "</td><td class=\"num\">" +
      fmtInt(rgbi.yur_short) +
      "</td><td class=\"num\">" +
      fmtShare(rgbi.yur_long_share) +
      "</td></tr>" +
      "<tr><td class=\"fb-asset\">Физлица</td><td class=\"num\">" +
      fmtInt(rgbi.fiz_long) +
      "</td><td class=\"num\">" +
      fmtInt(rgbi.fiz_short) +
      "</td><td class=\"num\">" +
      fmtShare(rgbi.fiz_long_share) +
      "</td></tr>" +
      "</tbody></table></div>" +
      '<p class="fb-sensor-w">Фьючерс на индекс ОФЗ RGBI из той же дневной таблицы Мосбиржи. В датчики физиков и институционалов входят фьючерсы на индекс акций.</p>' +
      "</div>" +
      '<p class="fb-disc">' +
      esc(p.disclaimer || "Не является индивидуальной инвестиционной рекомендацией.") +
      "</p>" +
      "</div>"
    );
  }

  function sentimentHtml() {
    const s = sentimentPack();
    if (!s || !s.ok) {
      return (
        '<div class="fb-sentiment"><p class="fb-empty">' +
        esc((s && s.note) || "Нет среза физиков и институционалов.") +
        "</p>" +
        retailFlowsHtml() +
        "</div>"
      );
    }
    const naaim = s.naaim || {};
    const extra =
      "Юрлица лонг " +
      fmtShare(naaim.yur_long_share) +
      " · фонды акций / LQDT " +
      (naaim.fund_ratio == null ? "—" : fmtNum(naaim.fund_ratio, 3)) +
      (s.fund_as_of ? " · фонды " + s.fund_as_of : "");
    return (
      '<div class="fb-sentiment" id="fbSentimentRf">' +
      '<div class="fb-head"><h3>Сентимент · физики и институционалы</h3>' +
      '<span class="fb-meta">позиции ' +
      esc(s.as_of || "—") +
      (s.stale ? " · кэш" : "") +
      "</span></div>" +
      '<div class="fb-sensor-row">' +
      sensorHtml(s.aaii, "aaii") +
      sensorHtml(s.naaim, "naaim") +
      "</div>" +
      '<p class="fb-sensor-w">' +
      esc(extra) +
      "</p>" +
      '<p class="fb-sensor-h">' +
      esc(s.delay_note || "") +
      " Физики выше 75% — эйфория, ниже 35% — пессимизм. Институционалы выше 80 — высокая экспозиция, ниже 40 — низкая.</p>" +
      positionsTableHtml(s) +
      sentimentChartHtml(s) +
      retailFlowsHtml() +
      "</div>"
    );
  }

  function fillBriefSensors() {
    const s = sentimentPack();
    const aaii = s && s.aaii ? s.aaii : null;
    const naaim = s && s.naaim ? s.naaim : null;
    const aVal = document.getElementById("mhBriefAaii");
    const aSub = document.getElementById("mhBriefAaiiSub");
    const nVal = document.getElementById("mhBriefNaaim");
    const nSub = document.getElementById("mhBriefNaaimSub");
    if (aVal) aVal.textContent = aaii && aaii.value != null ? fmtShare(aaii.value) : "—";
    if (aSub) {
      aSub.textContent =
        ((aaii && aaii.zone && aaii.zone.title) || "нет данных") +
        (s && s.as_of ? " · позиции " + s.as_of : "");
    }
    if (nVal) nVal.textContent = naaim && naaim.value != null ? fmtNum(naaim.value, 1) : "—";
    if (nSub) {
      nSub.textContent =
        ((naaim && naaim.zone && naaim.zone.title) || "нет данных") +
        (s && s.as_of ? " · позиции " + s.as_of : "");
    }
  }

  function renderMacro(host) {
    const node = typeof host === "string" ? document.getElementById(host) : host;
    if (!node) return;
    fillBriefSensors();
    const p = pack();
    if (!p || !p.ok) {
      node.innerHTML =
        '<div class="fb-card"><div class="fb-head"><h3>Базис фьючерсов и Ликвидность FORTS</h3></div>' +
        sentimentHtml() +
        '<p class="fb-empty">' +
        esc((p && p.note) || "Нет данных FORTS (soft-fail).") +
        "</p>" +
        howtoHtml() +
        "</div>";
      return;
    }
    const rusfar =
      p.rusfar != null
        ? "RUSFAR " + fmtNum(p.rusfar, 2) + "%" + (p.rusfar_asof ? " · " + p.rusfar_asof : "")
        : "RUSFAR н/д";
    node.innerHTML =
      '<div class="fb-card" id="fbMacroCard">' +
      '<div class="fb-head">' +
      "<h3>Базис фьючерсов и Ликвидность FORTS</h3>" +
      '<span class="fb-meta">' +
      esc(p.as_of || "") +
      (p.stale ? " · кэш" : "") +
      " · " +
      esc(rusfar) +
      "</span>" +
      "</div>" +
      sentimentHtml() +
      macroTableHtml(p) +
      howtoHtml() +
      '<p class="fb-disc">' +
      esc(p.disclaimer || "Не является индивидуальной инвестиционной рекомендацией.") +
      "</p>" +
      "</div>";
  }

  function renderEquitySummary(host) {
    const node = typeof host === "string" ? document.getElementById(host) : host;
    if (!node) return;
    const p = pack();
    if (!p || !p.ok) {
      node.innerHTML =
        '<div class="fb-ps-block"><h3>Перекос толпы во фьючерсах на акции</h3>' +
        '<p class="fb-empty">' +
        esc((p && p.note) || "Нет данных.") +
        "</p>" +
        howtoHtml() +
        "</div>";
      return;
    }
    node.innerHTML =
      '<div class="fb-ps-block" id="fbEquityCard">' +
      '<div class="fb-head">' +
      "<h3>Перекос толпы во фьючерсах на акции</h3>" +
      '<span class="fb-meta">' +
      esc(p.as_of || "") +
      " · вечные FORTS</span>" +
      "</div>" +
      equityTableHtml(p) +
      howtoHtml() +
      "</div>";
  }

  function lookupScreener(ticker) {
    const p = pack();
    const map = (p && p.screener) || {};
    const raw = String(ticker || "").trim().toUpperCase();
    if (!raw) return null;
    if (map[raw] && map[raw].basis_pct != null) return map[raw];
    const parts = raw.split(/[\s,/;|+→\-–—]+/).map(function (x) {
      return x.trim();
    }).filter(Boolean);
    for (let i = 0; i < parts.length; i++) {
      const part = parts[i];
      if (map[part] && map[part].basis_pct != null) return map[part];
      if (part.endsWith("P") && map[part.slice(0, -1)] && map[part.slice(0, -1)].basis_pct != null) {
        return map[part.slice(0, -1)];
      }
    }
    return null;
  }

  function cellHtml(ticker) {
    const row = lookupScreener(ticker);
    if (!row || row.basis_pct == null) {
      return '<span class="fb-cell fb-na" title="нет вечного на FORTS">—</span>';
    }
    const skew = row.skew || "na";
    const title =
      (row.fut_secid || "") +
      " · базис " +
      fmtPct(row.basis_pct, 2) +
      (row.funding_ann != null ? " · funding≈" + fmtPct(row.funding_ann, 0) + " год." : "");
    return (
      '<span class="fb-cell ' +
      skewClass(skew) +
      '" title="' +
      esc(title) +
      '">' +
      esc(fmtPct(row.basis_pct, 2)) +
      "</span>"
    );
  }

  function renderAll() {
    fillBriefSensors();
    renderMacro("fbMacroHost");
    renderEquitySummary("fbEquityHost");
  }

  function init() {
    renderAll();
    // Основной скрипт таблицы P/S отрабатывает раньше инлайна FortsBasis —
    // перерисуем колонку «Фьюч. базис» после готовности модуля.
    if (typeof renderPsTable === "function") {
      try {
        renderPsTable();
      } catch (_) {}
    }
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }

  FB.pack = pack;
  FB.renderMacro = renderMacro;
  FB.renderEquitySummary = renderEquitySummary;
  FB.renderAll = renderAll;
  FB.cellHtml = cellHtml;
  FB.howtoHtml = howtoHtml;
  global.FortsBasis = FB;
})(typeof window !== "undefined" ? window : globalThis);
