/**
 * Флоатеры корпоративов AAA/AA — отдельный режим вкладки «Агент по облигациям».
 * Рейтинги из DATA.bondRatings; скан ISS через BondAgent.loadBoardUniverse.
 */
(function (global) {
  "use strict";

  const BOARDS = ["TQOB", "TQCB"];
  const MIN_AVG_VOL = 1_000_000;

  const BFA = {
    version: "1.0.0",
    agentMode: "classic",
    scanning: false,
    lastScan: null,
    minSpreadBp: -50,
    hideWide: false,
  };

  function BA() {
    return global.BondAgent;
  }

  function ratingsPack() {
    const data = global.DATA || {};
    if (Array.isArray(data.bondRatings)) return data.bondRatings;
    if (data.bondRatings && Array.isArray(data.bondRatings.ratings)) return data.bondRatings.ratings;
    return [];
  }

  function ratesPack() {
    const data = global.DATA || {};
    if (data.bondRates && typeof data.bondRates === "object") return data.bondRates;
    return {};
  }

  function normGrade(v) {
    const s = String(v || "").toUpperCase().replace(/\s+/g, "");
    if (!s) return "";
    if (s.startsWith("AAA")) return "AAA";
    if (s.startsWith("AA")) return "AA";
    return s.slice(0, 3);
  }

  function isAaaAaRating(r) {
    const a = normGrade(r && r.acra);
    const e = normGrade(r && r.expert_ra);
    return a === "AAA" || a === "AA" || e === "AAA" || e === "AA";
  }

  function matchIssuerRating(row) {
    const agent = BA();
    if (!agent) return null;
    const blob = agent.textOf(row.SHORTNAME, row.NAME, row.SECNAME).toLowerCase();
    const list = ratingsPack();
    for (const r of list) {
      const key = String(r.issuer_key || "").toLowerCase();
      const name = String(r.issuer_name || "").toLowerCase();
      if ((key && blob.includes(key)) || (name && blob.includes(name))) {
        if (isAaaAaRating(r)) return r;
      }
    }
    return null;
  }

  function isIssAnomaly(row) {
    const agent = BA();
    if (!agent) return false;
    const ytm = agent.num(row.EFFECTIVEYIELD != null ? row.EFFECTIVEYIELD : row.YIELD);
    if (ytm != null && (ytm <= 5 || ytm >= 25)) return true;
    const blob = agent.textOf(row.SHORTNAME, row.NAME, row.SECNAME).toUpperCase();
    return blob.includes("СУБ");
  }

  function floaterScore(b) {
    const agent = BA();
    let score = 50;
    const sp = agent ? agent.num(b.spread_key_bp) : Number(b.spread_key_bp);
    if (sp != null && Number.isFinite(sp)) {
      if (sp <= 120) score += 25;
      else if (sp <= 220) score += 8;
      else if (sp > 350) score -= 28;
    }
    const vol = agent ? agent.num(b.AVG_VOLUME_20D_BLN) : Number(b.AVG_VOLUME_20D_BLN);
    if (vol != null && vol >= 0.5) score += 12;
    if (normGrade(b.acra) === "AAA" || normGrade(b.expert_ra) === "AAA") score += 8;
    return Math.max(0, Math.min(100, Math.round(score)));
  }

  function fmtOfferDate(row) {
    const raw = row.OFFERDATE || row.offerdate || row.NEXTCOUPON || "";
    if (!raw) return "—";
    const s = String(raw).slice(0, 10);
    if (/^\d{4}-\d{2}-\d{2}$/.test(s)) {
      return s.split("-").reverse().join(".");
    }
    return s || "—";
  }

  function spreadClass(bp) {
    const agent = BA();
    const n = agent ? agent.num(bp) : Number(bp);
    if (n == null || !Number.isFinite(n)) return "bfa-spread--mid";
    if (n <= 120) return "bfa-spread--tight";
    if (n <= 280) return "bfa-spread--mid";
    return "bfa-spread--wide";
  }

  function fmtPct(v, digits) {
    const agent = BA();
    const n = agent ? agent.num(v) : Number(v);
    if (n == null || !Number.isFinite(n)) return "—";
    return n.toFixed(digits == null ? 2 : digits).replace(".", ",") + "%";
  }

  function fmtBp(v) {
    const agent = BA();
    const n = agent ? agent.num(v) : Number(v);
    if (n == null || !Number.isFinite(n)) return "—";
    return Math.round(n) + " б.п.";
  }

  function setStatus(msg) {
    const el = document.getElementById("bfaScanStatus");
    if (el) el.textContent = msg || "";
  }

  function setAgentMode(mode) {
    const next = mode === "floaters_aaa" ? "floaters_aaa" : "classic";
    BFA.agentMode = next;
    const classic = document.getElementById("baClassicPanel");
    const flo = document.getElementById("baFloatersAaaPanel");
    const modeHost = document.getElementById("baAgentMode");
    if (classic) classic.hidden = next !== "classic";
    if (flo) flo.hidden = next !== "floaters_aaa";
    if (modeHost) {
      modeHost.querySelectorAll("button[data-ba-agent]").forEach((btn) => {
        const on = btn.getAttribute("data-ba-agent") === next;
        btn.classList.toggle("active", on);
        btn.setAttribute("aria-pressed", on ? "true" : "false");
      });
    }
    if (next === "floaters_aaa" && (!BFA.lastScan || !BFA.lastScan.ok) && !BFA.scanning) {
      scanFloatersAaa().catch(() => {});
    }
  }

  function embeddedSnapshotRows() {
    const data = global.DATA || {};
    return Array.isArray(data.bondFloatersAaaSnapshot) ? data.bondFloatersAaaSnapshot : [];
  }

  function applySnapshotResult(rows, rates, elapsedMs, note) {
    const tight = rows.filter((r) => {
      const agent = BA();
      const n = agent ? agent.num(r.spread_key_bp) : Number(r.spread_key_bp);
      return n != null && n <= 120;
    }).length;
    const wide = rows.filter((r) => {
      const agent = BA();
      const n = agent ? agent.num(r.spread_key_bp) : Number(r.spread_key_bp);
      return n != null && n > 280;
    }).length;
    BFA.lastScan = {
      ok: true,
      asOf: new Date().toISOString(),
      elapsedMs: elapsedMs || 0,
      bonds: rows,
      rates,
      fromSnapshot: true,
      verdict: {
        title: note || "Снимок сборки",
        body: rows.length + " флоатеров AAA/AA (данные MOEX на момент пересборки дашборда).",
        tight,
        wide,
      },
    };
    setStatus(`Снимок: ${rows.length} флоатеров · ${BFA.lastScan.elapsedMs} мс`);
    renderFloatersTable(rows);
    renderVerdict(BFA.lastScan.verdict);
    renderFloaterScenario(rows.slice(0, 12));
    return BFA.lastScan;
  }

  async function scanFloatersAaa() {
    const agent = BA();
    if (!agent) throw new Error("BondAgent не загружен");
    if (BFA.scanning) return BFA.lastScan;
    BFA.scanning = true;
    const t0 = Date.now();
    const rates = ratesPack();
    const keyRate = agent.num(rates.key_rate);
    const ruonia = agent.num(rates.ruonia_avg);
    const embedded = embeddedSnapshotRows();
    try {
      setStatus("Загрузка TQOB / TQCB (флоатеры AAA/AA)…");
      const maps = [];
      for (const board of BOARDS) {
        maps.push(await agent.loadBoardUniverse(board));
      }
      const merged = new Map();
      for (const m of maps) {
        for (const [secid, row] of m.entries()) {
          const prev = merged.get(secid);
          if (!prev) {
            merged.set(secid, Object.assign({}, row, { boards: (row.boards || []).slice() }));
            continue;
          }
          prev.VALTODAY = (prev.VALTODAY || 0) + (row.VALTODAY || 0);
          if (prev.YIELD == null && row.YIELD != null) prev.YIELD = row.YIELD;
          if (!(prev.DURATION > 0) && row.DURATION > 0) prev.DURATION = row.DURATION;
        }
      }
      const universe = Array.from(merged.values());
      const pre = [];
      for (const row of universe) {
        if (agent.couponType(row) !== "float") continue;
        const isOfz = agent.isOfzSecid(row);
        let rating = matchIssuerRating(row);
        if (!rating && isOfz) {
          rating = {
            issuer_key: "ofz_pk",
            issuer_name: "Минфин РФ",
            acra: "AAA",
            expert_ra: "AAA",
            forecast: "стабильный",
          };
        }
        if (!rating) continue;
        pre.push({ row, rating, isOfz: !!isOfz });
      }
      setStatus(`Кандидатов AAA/AA: ${pre.length}. Доходности и оборот…`);
      await agent.mapPool(pre, 3, async (item) => {
        const row = item.row;
        try {
          row.AVG_VOLUME_20D = await agent.getAverageVolume(row.SECID);
        } catch (e) {
          row.AVG_VOLUME_20D = null;
        }
        try {
          await agent.enrichYields(row);
        } catch (e) {
          /* best-effort */
        }
        return item;
      });

      const rows = [];
      for (const item of pre) {
        const row = item.row;
        const avg = agent.num(row.AVG_VOLUME_20D);
        const dayVol = agent.num(row.VALTODAY);
        const liq = avg != null ? avg : dayVol;
        if (!item.isOfz && liq != null && liq < MIN_AVG_VOL) continue;
        let ytm = agent.num(row.EFFECTIVEYIELD != null ? row.EFFECTIVEYIELD : row.YIELD);
        if (ytm == null && item.isOfz) {
          ytm = agent.num(row.YIELD);
        }
        if (ytm == null) continue;
        if (isIssAnomaly(row)) continue;
        const spreadKey = keyRate != null ? (ytm - keyRate) * 100 : null;
        const spreadRuonia = ruonia != null ? (ytm - ruonia) * 100 : null;
        if (BFA.hideWide && spreadKey != null && spreadKey > 350) continue;
        const disp = agent.toDisplayRow(row, {
          bucket: "aaa_aa",
          type: "Флоатер",
          typeKey: "float",
          grade: { key: "aaa", label: "AAA/AA" },
        });
        rows.push(
          Object.assign({}, disp, {
            issuer_key: item.rating.issuer_key,
            acra: item.rating.acra,
            expert_ra: item.rating.expert_ra,
            forecast: item.rating.forecast,
            key_rate: keyRate,
            ruonia_avg: ruonia,
            spread_key_bp: spreadKey,
            spread_ruonia_bp: spreadRuonia,
          })
        );
      }
      rows.sort((a, b) => (agent.num(b.spread_key_bp) ?? 1e9) - (agent.num(a.spread_key_bp) ?? 1e9));

      const tight = rows.filter((r) => agent.num(r.spread_key_bp) != null && r.spread_key_bp <= 120).length;
      const wide = rows.filter((r) => agent.num(r.spread_key_bp) != null && r.spread_key_bp > 280).length;
      let verdictTitle = "Нейтрально";
      let verdictBody = "Смотрите спред к ключевой и RUONIA; данные ISS best-effort.";
      if (rows.length && tight >= Math.max(2, Math.ceil(rows.length * 0.35))) {
        verdictTitle = "Узкие спреды к ключевой";
        verdictBody = `${tight} из ${rows.length} флоатеров ≤ 120 б.п. к ключевой — премия к ПК сжата.`;
      } else if (wide >= Math.max(2, Math.ceil(rows.length * 0.4))) {
        verdictTitle = "Широкие спреды";
        verdictBody = `${wide} выпусков > 280 б.п. к ключевой — проверьте базу купона и ликвидность.`;
      }

      BFA.lastScan = {
        ok: true,
        asOf: new Date().toISOString(),
        elapsedMs: Date.now() - t0,
        bonds: rows,
        rates,
        verdict: { title: verdictTitle, body: verdictBody, tight, wide },
      };
      setStatus(`Готово: ${rows.length} флоатеров · ${BFA.lastScan.elapsedMs} мс`);
      renderFloatersTable(rows);
      renderVerdict(BFA.lastScan.verdict);
      renderFloaterScenario(rows.slice(0, 12));
      return BFA.lastScan;
    } catch (err) {
      const msg = String(err && err.message ? err.message : err);
      if (embedded.length) {
        return applySnapshotResult(embedded, rates, Date.now() - t0, "ISS недоступен · снимок сборки");
      }
      BFA.lastScan = { ok: false, error: msg, bonds: [] };
      setStatus("Ошибка: " + msg);
      renderFloatersTable([]);
      throw err;
    } finally {
      BFA.scanning = false;
    }
  }

  function renderVerdict(v) {
    const host = document.getElementById("bfaVerdict");
    if (!host || !v) return;
    host.innerHTML =
      "<strong>" +
      (v.title || "—") +
      "</strong><span>" +
      (v.body || "") +
      "</span>";
  }

  function renderFloatersTable(rows) {
    const body = document.getElementById("bfaBody");
    if (!body) return;
    if (!rows.length) {
      body.innerHTML = '<tr><td colspan="14" class="hint">Нет строк — нажмите «Сканировать флоатеры» или ослабьте фильтры.</td></tr>';
      return;
    }
    body.innerHTML = rows
      .map((b) => {
        const sk = spreadClass(b.spread_key_bp);
        const sr = spreadClass(b.spread_ruonia_bp);
        return (
          "<tr>" +
          "<td>" +
          (b.SECID || "") +
          "</td>" +
          "<td>" +
          (b.SHORTNAME || "") +
          "</td>" +
          "<td>" +
          (b.issuer_key || "") +
          "</td>" +
          "<td>" +
          (b.acra || "—") +
          " / " +
          (b.expert_ra || "—") +
          "</td>" +
          '<td class="num">' +
          fmtPct(b.EFFECTIVEYIELD, 2) +
          "</td>" +
          '<td class="num ' +
          sk +
          '">' +
          fmtBp(b.spread_key_bp) +
          "</td>" +
          '<td class="num ' +
          sr +
          '">' +
          fmtBp(b.spread_ruonia_bp) +
          "</td>" +
          '<td class="num">' +
          fmtOfferDate(b) +
          "</td>" +
          '<td class="num">' +
          floaterScore(b) +
          "</td>" +
          '<td class="num">' +
          (b.DURATION != null ? (b.DURATION / 365.25).toFixed(2) : "—") +
          "</td>" +
          '<td class="num">' +
          (b.AVG_VOLUME_20D_BLN != null ? b.AVG_VOLUME_20D_BLN.toFixed(2) : "—") +
          "</td>" +
          "<td>" +
          (b.forecast || "—") +
          "</td>" +
          "<td>" +
          (b.NOTE || "") +
          "</td>" +
          "</tr>"
        );
      })
      .join("");
  }

  function readScenarioKeyDelta() {
    const el = document.getElementById("bfaKeyDelta");
    const agent = BA();
    const n = el && agent ? agent.num(el.value) : 0;
    return n != null ? n : 0;
  }

  function renderFloaterScenario(rows) {
    const host = document.getElementById("baFloaterScenario");
    if (!host) return;
    const rates = ratesPack();
    const agent = BA();
    const baseKey = agent ? agent.num(rates.key_rate) : null;
    const delta = readScenarioKeyDelta();
    const scenKey = baseKey != null ? baseKey + delta : null;
    const head =
      '<div class="bfa-scenario"><h3>Сценарий по ключевой ставке</h3>' +
      '<div class="bfa-scenario-grid">' +
      '<label>Сдвиг ключевой, п.п.<input type="range" id="bfaKeyDelta" min="-3" max="2" step="0.25" value="' +
      delta +
      '" /><span id="bfaKeyDeltaLbl">' +
      (delta >= 0 ? "+" : "") +
      delta.toFixed(2).replace(".", ",") +
      "</span></label>" +
      "<label>База (DATA)<span>" +
      fmtPct(baseKey, 2) +
      "</span></label>" +
      "<label>Сценарий<span>" +
      fmtPct(scenKey, 2) +
      "</span></label>" +
      "</div>";
    if (!rows || !rows.length) {
      host.innerHTML = head + '<p class="hint">Таблица сценария появится после скана.</p></div>';
      wireScenarioSlider();
      return;
    }
    const body = rows
      .map((b) => {
        const ytm = agent.num(b.EFFECTIVEYIELD);
        const spread = scenKey != null && ytm != null ? (ytm - scenKey) * 100 : null;
        return (
          "<tr><td>" +
          (b.SHORTNAME || b.SECID) +
          '</td><td class="num">' +
          fmtPct(ytm, 2) +
          '</td><td class="num ' +
          spreadClass(spread) +
          '">' +
          fmtBp(spread) +
          "</td></tr>"
        );
      })
      .join("");
    host.innerHTML =
      head +
      '<table class="bfa-table"><thead><tr><th>Выпуск</th><th class="num">YTM</th><th class="num">Спред к сценарию</th></tr></thead><tbody>' +
      body +
      '</tbody></table><p class="hint">При снижении ключевой спред к ПК сжимается, если YTM на бирже не переоценён. Не ИИР.</p></div>';
    wireScenarioSlider(rows);
  }

  function wireScenarioSlider(rows) {
    const slider = document.getElementById("bfaKeyDelta");
    const lbl = document.getElementById("bfaKeyDeltaLbl");
    if (!slider) return;
    const list = rows || (BFA.lastScan && BFA.lastScan.bonds) || [];
    slider.oninput = () => {
      const v = Number(slider.value);
      if (lbl) lbl.textContent = (v >= 0 ? "+" : "") + v.toFixed(2).replace(".", ",");
      renderFloaterScenario(list.slice(0, 12));
    };
  }

  function init() {
    const modeHost = document.getElementById("baAgentMode");
    if (modeHost && !modeHost.dataset.bfaWired) {
      modeHost.dataset.bfaWired = "1";
      modeHost.querySelectorAll("button[data-ba-agent]").forEach((btn) => {
        btn.addEventListener("click", () => setAgentMode(btn.getAttribute("data-ba-agent")));
      });
    }
    const scanBtn = document.getElementById("bfaScanBtn");
    if (scanBtn && !scanBtn.dataset.bfaWired) {
      scanBtn.dataset.bfaWired = "1";
      scanBtn.addEventListener("click", () => {
        scanFloatersAaa().catch((e) => console.error("[BondFloatersAaa]", e));
      });
    }
    const hideWide = document.getElementById("bfaHideWide");
    if (hideWide && !hideWide.dataset.bfaWired) {
      hideWide.dataset.bfaWired = "1";
      hideWide.addEventListener("change", () => {
        BFA.hideWide = !!hideWide.checked;
        if (BFA.lastScan && BFA.lastScan.ok) scanFloatersAaa().catch(() => {});
      });
    }
    setAgentMode(BFA.agentMode);
  }

  BFA.init = init;
  BFA.setAgentMode = setAgentMode;
  BFA.scanFloatersAaa = scanFloatersAaa;
  BFA.renderFloaterScenario = renderFloaterScenario;
  BFA.matchIssuerRating = matchIssuerRating;
  BFA.spreadClass = spreadClass;

  if (global.BondAgent) {
    global.BondAgent.floatersAaa = BFA;
    global.BondAgent.baFloatersAaaMode = false;
    const origSet = BFA.setAgentMode;
    BFA.setAgentMode = function (mode) {
      global.BondAgent.baFloatersAaaMode = mode === "floaters_aaa";
      return origSet(mode);
    };
  }

  global.BondFloatersAaa = BFA;

  if (typeof document !== "undefined") {
    const boot = () => init();
    if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot);
    else boot();
  }
})(typeof window !== "undefined" ? window : globalThis);