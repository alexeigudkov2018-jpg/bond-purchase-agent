/**
 * Bond Agent — сканер надёжных/ликвидных облигаций MOEX ISS + «Двойной сигнал».
 * Рейтинг AAA/AA/A — эвристика по белому списку (ISS не отдаёт рейтинги бесплатно).
 */
(function (global) {
  "use strict";

  const BA = {
    version: "1.0.0",
    lastScan: null,
    scanning: false,
  };

  const ISS = "https://iss.moex.com/iss";
  /** Котировальные борды + PACT (крупные обороты аукциона) для суммы VALTODAY. */
  const BOARDS = ["TQOB", "TQCB", "PACT"];
  const QUOTE_BOARDS = new Set(["TQOB", "TQCB"]);
  const PAGE = 100;
  const YTM_MIN = 14.0;
  const YTM_MAX = 20.0;
  /** Жёсткий порог ликвидности: 5 млрд ₽ оборота за сессию. */
  const MIN_VALTODAY = 5_000_000_000;

  /** Корпоративные AAA/AA (белый список). */
  const WHITE_AAA_AA = [
    "сбербанк",
    "сбер",
    "газпром",
    "роснефть",
    "лукойл",
    "ржд",
    "фосагро",
    "норникель",
    "норильский",
    "атомэнергопром",
    "псб",
    "промсвязьбанк",
    "дом.рф",
    "дом рф",
    "аижк",
  ];

  /** Корпоративные A с госучастием. */
  const WHITE_A_STATE = [
    "аэрофлот",
    "почта россии",
    "ростелеком",
    "русгидро",
    "интер рао",
    "интерао",
  ];

  function num(v) {
    if (v == null || v === "") return null;
    const n = typeof v === "number" ? v : Number(String(v).replace(",", "."));
    return Number.isFinite(n) ? n : null;
  }

  function isFinitePos(v) {
    const n = num(v);
    return n != null && Number.isFinite(n);
  }

  function textOf() {
    return Array.prototype.map.call(arguments, (x) => String(x || "")).join(" ").toLowerCase();
  }

  function rowsToObjects(block) {
    if (!block || !Array.isArray(block.columns) || !Array.isArray(block.data)) return [];
    return block.data.map((row) => {
      const o = {};
      for (let i = 0; i < block.columns.length; i++) o[block.columns[i]] = row[i];
      return o;
    });
  }

  async function sleep(ms) {
    return new Promise((resolve) => setTimeout(resolve, ms));
  }

  async function issFetch(pathAndQuery) {
    const url = pathAndQuery.startsWith("http") ? pathAndQuery : `${ISS}${pathAndQuery}`;
    let lastErr = null;
    for (let attempt = 0; attempt < 4; attempt++) {
      try {
        const res = await fetch(url, {
          method: "GET",
          credentials: "omit",
          headers: { Accept: "application/json" },
        });
        if (!res.ok) throw new Error(`MOEX ISS HTTP ${res.status} · ${url}`);
        return await res.json();
      } catch (err) {
        lastErr = err;
        await sleep(400 * Math.pow(2, attempt));
      }
    }
    throw lastErr || new Error("MOEX ISS fetch failed");
  }

  /**
   * Пагинация securities+marketdata по борду.
   * Возвращает Map SECID → агрегат (сумма VALTODAY по бордам, лучшие котировки).
   */
  async function loadBoardUniverse(board, onProgress) {
    const bySec = new Map();
    let start = 0;
    for (;;) {
      const q =
        `/engines/stock/markets/bonds/boards/${board}/securities.json` +
        `?iss.meta=off&iss.only=securities,marketdata` +
        `&securities.columns=SECID,BOARDID,SHORTNAME,SECNAME,NAME,COUPONPERIOD,BONDTYPE,BONDSUBTYPE,COUPON_DETAILS,FACEVALUE,ISIN` +
        `&marketdata.columns=SECID,BOARDID,VALTODAY,VALTODAY_RUR,YIELD,DURATION,ZSPREAD,NUMTRADES` +
        `&start=${start}`;
      const raw = await issFetch(q);
      const secs = rowsToObjects(raw.securities);
      const mds = rowsToObjects(raw.marketdata);
      if (!secs.length && !mds.length) break;

      const secMap = new Map(secs.map((s) => [s.SECID, s]));
      for (const md of mds) {
        const sec = secMap.get(md.SECID) || {};
        const prev = bySec.get(md.SECID) || null;
        const val = normalizeValtoday(md.VALTODAY_RUR != null ? md.VALTODAY_RUR : md.VALTODAY, sec.FACEVALUE);
        const ytm = num(md.YIELD);
        const isQuoteBoard = QUOTE_BOARDS.has(board);
        const merged = {
          SECID: md.SECID,
          BOARDID: (prev && QUOTE_BOARDS.has(prev.BOARDID) ? prev.BOARDID : null) || (isQuoteBoard ? board : null) || (prev && prev.BOARDID) || board,
          SHORTNAME: sec.SHORTNAME || (prev && prev.SHORTNAME) || md.SECID,
          NAME: sec.SECNAME || sec.NAME || (prev && prev.NAME) || "",
          COUPONPERIOD: num(sec.COUPONPERIOD) != null ? num(sec.COUPONPERIOD) : prev && prev.COUPONPERIOD,
          BONDTYPE: sec.BONDTYPE || (prev && prev.BONDTYPE) || "",
          COUPON_DETAILS: sec.COUPON_DETAILS || (prev && prev.COUPON_DETAILS) || "",
          FACEVALUE: num(sec.FACEVALUE) != null ? num(sec.FACEVALUE) : prev && prev.FACEVALUE,
          ISIN: sec.ISIN || (prev && prev.ISIN) || "",
          VALTODAY: (prev ? prev.VALTODAY : 0) + (val || 0),
          YIELD: isQuoteBoard && ytm != null ? ytm : prev && prev.YIELD,
          DURATION: isQuoteBoard && num(md.DURATION) != null ? num(md.DURATION) : prev && prev.DURATION,
          ZSPREAD: isQuoteBoard && num(md.ZSPREAD) != null ? num(md.ZSPREAD) : prev && prev.ZSPREAD,
          boards: (prev ? prev.boards : []).concat([board]),
        };
        if (merged.YIELD == null && ytm != null) merged.YIELD = ytm;
        if (!(merged.DURATION > 0) && num(md.DURATION) > 0) merged.DURATION = num(md.DURATION);
        if (merged.ZSPREAD == null && num(md.ZSPREAD) != null) merged.ZSPREAD = num(md.ZSPREAD);
        bySec.set(md.SECID, merged);
      }

      start += Math.max(secs.length, mds.length, PAGE);
      if (onProgress) onProgress({ board, start, size: bySec.size });
      if (secs.length < PAGE && mds.length < PAGE) break;
      if (start > 20000) break;
    }
    return bySec;
  }

  /**
   * VALTODAY на ISS — рубли оборота. Эвристика «% номинала ×10» из ТЗ
   * включается только если значение похоже на процент (0;100] и рядом есть VOLTODAY.
   */
  function normalizeValtoday(raw, facevalue, voltoday) {
    const v = num(raw);
    if (v == null) return null;
    if (v < 0) return null;
    const face = num(facevalue) || 1000;
    const vol = num(voltoday);
    // Редкий случай: VALTODAY отдан как % номинала при известном объёме в штуках.
    if (vol != null && vol > 0 && v > 0 && v <= 100 && face >= 100) {
      return v * 10;
    }
    return v;
  }

  function couponType(row) {
    const cp = num(row.COUPONPERIOD);
    const blob = textOf(row.SHORTNAME, row.NAME, row.BONDTYPE, row.COUPON_DETAILS);
    const floatName =
      blob.includes("флоатер") ||
      blob.includes("переменн") ||
      blob.includes("плавающ") ||
      blob.includes("float");
    if (cp === -1 || floatName) return "float";
    if (cp != null && cp > 0) return "fixed";
    if (cp === 0) return "discount";
    return null;
  }

  function issuerAllowed(row) {
    const secid = String(row.SECID || "");
    if (secid.startsWith("SU")) return { ok: true, bucket: "ofz", reason: "ОФЗ (SU)" };

    const blob = textOf(row.SHORTNAME, row.NAME);
    for (const key of WHITE_AAA_AA) {
      if (blob.includes(key)) return { ok: true, bucket: "aaa_aa", reason: `белый список AAA/AA · ${key}` };
    }
    for (const key of WHITE_A_STATE) {
      if (blob.includes(key)) return { ok: true, bucket: "a_state", reason: `A госучастие · ${key}` };
    }
    return { ok: false, bucket: "reject", reason: "нет в белом списке надёжности" };
  }

  function passesHardFilters(row) {
    const cp = num(row.COUPONPERIOD);
    // Null/NaN guards — бумага отбрасывается. -1 (флоатер) допустим.
    if (cp == null) return { ok: false, reason: "COUPONPERIOD null/NaN" };

    const kind = couponType(row);
    if (kind === "discount") return { ok: false, reason: "дисконтная (COUPONPERIOD=0)" };
    if (kind !== "float" && kind !== "fixed") return { ok: false, reason: "неизвестный тип купона" };

    const issuer = issuerAllowed(row);
    if (!issuer.ok) return { ok: false, reason: issuer.reason };

    const ytm = num(row.EFFECTIVEYIELD != null ? row.EFFECTIVEYIELD : row.YIELD);
    if (ytm == null || !Number.isFinite(ytm)) return { ok: false, reason: "EFFECTIVEYIELD/YIELD null/NaN" };
    if (ytm < YTM_MIN || ytm > YTM_MAX) return { ok: false, reason: `YTM ${ytm} вне 14–20%` };

    const z = num(row.ZSPREADBP);
    if (z == null || !Number.isFinite(z)) return { ok: false, reason: "ZSPREADBP null/NaN" };
    if (!(z > 0)) return { ok: false, reason: `ZSPREADBP ${z} ≤ 0` };

    const ySpread = num(row.YSPREAD);
    if (ySpread != null && Number.isFinite(ySpread) && !(ySpread > 0)) {
      return { ok: false, reason: `YSPREAD ${ySpread} ≤ 0` };
    }

    const val = num(row.VALTODAY);
    if (val == null || !Number.isFinite(val)) return { ok: false, reason: "VALTODAY null/NaN" };
    if (val < MIN_VALTODAY) return { ok: false, reason: `VALTODAY ${val} < 5 млрд` };

    return {
      ok: true,
      kind,
      issuer,
      ytm,
      zSpreadBp: z,
      ySpread: ySpread,
      valtoday: val,
    };
  }

  /** Подтягивает EFFECTIVEYIELD / ZSPREADBP / DURATION / GSPREADBP из marketdata_yields. */
  async function enrichYields(row) {
    const url =
      `/engines/stock/markets/bonds/securities/${encodeURIComponent(row.SECID)}.json` +
      `?iss.meta=off&iss.only=marketdata_yields,marketdata`;
    const raw = await issFetch(url);
    const yields = rowsToObjects(raw.marketdata_yields);
    const mds = rowsToObjects(raw.marketdata);

    // Prefer TQOB/TQCB yield row with non-null EFFECTIVEYIELD.
    const prefer = (board) => yields.find((y) => y.BOARDID === board && num(y.EFFECTIVEYIELD) != null);
    const yrow = prefer("TQOB") || prefer("TQCB") || yields.find((y) => num(y.EFFECTIVEYIELD) != null) || yields[0];

    if (yrow) {
      row.EFFECTIVEYIELD = num(yrow.EFFECTIVEYIELD);
      row.ZSPREADBP = num(yrow.ZSPREADBP);
      row.GSPREADBP = num(yrow.GSPREADBP);
      const dur = num(yrow.DURATION);
      if (dur != null && dur > 0) row.DURATION = dur;
      // YSPREAD нет в бесплатном ISS — оставляем null, если не появится в ответе.
      if ("YSPREAD" in yrow) row.YSPREAD = num(yrow.YSPREAD);
    }

    // Fallback: marketdata.ZSPREAD (% пункта) → bp приближённо, только если yields пусты.
    if (row.ZSPREADBP == null) {
      const mdPrefer = (board) => mds.find((m) => m.BOARDID === board && num(m.ZSPREAD) != null);
      const md = mdPrefer("TQOB") || mdPrefer("TQCB") || mds.find((m) => num(m.ZSPREAD) != null);
      if (md && num(md.ZSPREAD) != null) {
        // marketdata.ZSPREAD часто в пунктах доходности (0.91 ≈ 91 б.п.).
        row.ZSPREADBP = Math.round(num(md.ZSPREAD) * 100);
        row._zSpreadApprox = true;
      }
    }
    if (row.EFFECTIVEYIELD == null && row.YIELD != null) row.EFFECTIVEYIELD = num(row.YIELD);
    return row;
  }

  async function mapPool(items, limit, worker) {
    const out = new Array(items.length);
    let i = 0;
    async function run() {
      while (i < items.length) {
        const idx = i++;
        out[idx] = await worker(items[idx], idx);
      }
    }
    const n = Math.max(1, Math.min(limit, items.length || 1));
    await Promise.all(Array.from({ length: n }, () => run()));
    return out;
  }

  /**
   * Главный сканер. Возвращает отсортированный по YTM↓ массив облигаций.
   */
  async function scanBonds(options) {
    const opts = options || {};
    const onProgress = typeof opts.onProgress === "function" ? opts.onProgress : null;
    const minVal = num(opts.minValtoday) != null ? num(opts.minValtoday) : MIN_VALTODAY;

    if (BA.scanning) throw new Error("scanBonds уже выполняется");
    BA.scanning = true;
    const t0 = Date.now();
    try {
      setStatus("Загрузка TQOB / TQCB с MOEX ISS…");
      const maps = [];
      for (const board of BOARDS) {
        maps.push(await loadBoardUniverse(board, onProgress));
      }

      // Merge boards by SECID (sum VALTODAY).
      const merged = new Map();
      for (const m of maps) {
        for (const [secid, row] of m.entries()) {
          const prev = merged.get(secid);
          if (!prev) {
            merged.set(secid, { ...row, boards: row.boards.slice() });
            continue;
          }
          prev.VALTODAY += row.VALTODAY || 0;
          prev.boards = prev.boards.concat(row.boards);
          if (prev.YIELD == null && row.YIELD != null) prev.YIELD = row.YIELD;
          if (!(prev.DURATION > 0) && row.DURATION > 0) prev.DURATION = row.DURATION;
          if (prev.ZSPREAD == null && row.ZSPREAD != null) prev.ZSPREAD = row.ZSPREAD;
          if (!prev.NAME && row.NAME) prev.NAME = row.NAME;
        }
      }

      const universe = Array.from(merged.values());
      setStatus(`Всего выпусков: ${universe.length}. Предфильтр купон / эмитент / оборот…`);

      // Cheap prefilter before per-SECID yield enrichment.
      const pre = [];
      for (const row of universe) {
        const kind = couponType(row);
        if (kind !== "float" && kind !== "fixed") continue;
        if (!issuerAllowed(row).ok) continue;
        const ytm = num(row.YIELD);
        if (ytm == null || ytm < YTM_MIN || ytm > YTM_MAX) continue;
        if (num(row.VALTODAY) == null || row.VALTODAY < minVal) continue;
        if (num(row.COUPONPERIOD) == null) continue;
        pre.push(row);
      }

      setStatus(`Кандидатов после предфильтра: ${pre.length}. Доходности / спреды…`);
      await mapPool(pre, 4, async (row) => {
        try {
          await enrichYields(row);
        } catch (e) {
          row._enrichError = String(e && e.message ? e.message : e);
        }
        return row;
      });

      const passed = [];
      const rejected = [];
      for (const row of pre) {
        // Apply runtime minVal override into check via temp copy.
        const checkRow = { ...row };
        const verdict = passesHardFilters(checkRow);
        // Re-check liquidity with override (passesHardFilters uses MIN_VALTODAY constant).
        if (verdict.ok && num(row.VALTODAY) < minVal) {
          rejected.push({ SECID: row.SECID, reason: `VALTODAY < порога ${minVal}` });
          continue;
        }
        if (!verdict.ok) {
          // If only ZSPREADBP failed because enrichment missing, count as reject.
          rejected.push({ SECID: row.SECID, reason: verdict.reason });
          continue;
        }
        passed.push({
          SECID: row.SECID,
          SHORTNAME: row.SHORTNAME,
          NAME: row.NAME,
          type: verdict.kind === "float" ? "Флоатер" : "Простая",
          typeKey: verdict.kind,
          EFFECTIVEYIELD: verdict.ytm,
          DURATION: num(row.DURATION),
          ZSPREADBP: verdict.zSpreadBp,
          YSPREAD: verdict.ySpread,
          VALTODAY: verdict.valtoday,
          VALTODAY_BLN: verdict.valtoday / 1e9,
          COUPONPERIOD: num(row.COUPONPERIOD),
          bucket: verdict.issuer.bucket,
          board: row.BOARDID,
          zSpreadApprox: !!row._zSpreadApprox,
        });
      }

      passed.sort((a, b) => b.EFFECTIVEYIELD - a.EFFECTIVEYIELD);

      const result = {
        ok: true,
        asOf: new Date().toISOString(),
        elapsedMs: Date.now() - t0,
        universe: universe.length,
        prefiltered: pre.length,
        rejected: rejected.length,
        bonds: passed,
        minValtoday: minVal,
        warning:
          "Рейтинг (AAA/AA/A) определяется эвристически через белый список, так как MOEX ISS API не отдаёт рейтинги бесплатно. Для точного рейтинга нужна подписка ЦКИ (/iss/cci/rating/).",
      };
      BA.lastScan = result;
      setStatus(
        `Готово: ${passed.length} бумаг · YTM 14–20% · оборот ≥ ${(minVal / 1e9).toFixed(1)} млрд · ${result.elapsedMs} мс`
      );
      renderBondTable(passed);
      renderWarning(result.warning);
      return result;
    } catch (err) {
      const msg = String(err && err.message ? err.message : err);
      setStatus(`Ошибка сканера: ${msg}`);
      console.error("[BondAgent.scanBonds]", err);
      BA.lastScan = { ok: false, error: msg, bonds: [] };
      renderBondTable([]);
      throw err;
    } finally {
      BA.scanning = false;
    }
  }

  /**
   * Двойной сигнал: акция «Купить» vs безрисковая облигация с высоким YTM.
   */
  function checkDoubleSignal(bondYTM, stockSignal) {
    const ytm = num(bondYTM);
    const sig = String(stockSignal || "").toLowerCase();
    const isBuy =
      sig === "buy" ||
      sig === "купить" ||
      sig.includes("покуп") ||
      sig === "🟢";

    if (!isBuy || ytm == null || !(ytm > 15)) {
      return { active: false, hint: "" };
    }
    const hint = `Сравните: акция дает потенциал роста, но ОФЗ с YTM ${ytm.toFixed(1)}% — безрисковая альтернатива`;
    return { active: true, hint, bondYTM: ytm };
  }

  function bestBondYtm(bonds) {
    const list = bonds || (BA.lastScan && BA.lastScan.bonds) || [];
    let best = null;
    for (const b of list) {
      const y = num(b.EFFECTIVEYIELD);
      if (y == null) continue;
      if (best == null || y > best) best = y;
    }
    // Fallback: КБД 10Y из KPI терминала, если сканер пуст (часто при G-спреде ≤ 0 у ОФЗ).
    if (best == null && global.DATA && DATA.kpi && DATA.kpi.ofz10) {
      best = num(DATA.kpi.ofz10.value);
    }
    return best;
  }

  function applyDoubleSignalToUi(stockSignal) {
    const el = document.getElementById("baDoubleSignal");
    if (!el) return;
    const ytm = bestBondYtm();
    const ds = checkDoubleSignal(ytm, stockSignal);
    if (!ds.active) {
      el.hidden = true;
      el.textContent = "";
      return;
    }
    el.hidden = false;
    el.textContent = ds.hint;
  }

  function setStatus(text) {
    const el = document.getElementById("baScanStatus");
    if (el) el.textContent = text;
  }

  function renderWarning(text) {
    const el = document.getElementById("baRatingWarning");
    if (el) el.textContent = text || "";
  }

  function fmtYtm(v) {
    const n = num(v);
    return n == null ? "—" : n.toFixed(2) + "%";
  }

  function fmtDur(v) {
    const n = num(v);
    if (n == null) return "—";
    // DURATION с ISS в днях.
    if (n > 400) return (n / 365).toFixed(2) + " г";
    return n.toFixed(0) + " д";
  }

  function fmtBp(v) {
    const n = num(v);
    return n == null ? "—" : n.toFixed(0);
  }

  function fmtBln(v) {
    const n = num(v);
    return n == null ? "—" : n.toFixed(2);
  }

  function escapeHtml(s) {
    return String(s == null ? "" : s)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function renderBondTable(bonds) {
    const body = document.getElementById("baBondBody");
    const empty = document.getElementById("baBondEmpty");
    if (!body) return;
    const rows = Array.isArray(bonds) ? bonds : [];
    if (!rows.length) {
      body.innerHTML = "";
      if (empty) {
        empty.hidden = false;
        empty.textContent =
          "Нет бумаг после жёстких фильтров (YTM 14–20%, G-спред > 0, оборот ≥ 5 млрд ₽, белый список).";
      }
      return;
    }
    if (empty) empty.hidden = true;
    body.innerHTML = rows
      .map((b) => {
        const typeCls = b.typeKey === "float" ? "ba-type--float" : "ba-type--fixed";
        return (
          `<tr data-secid="${escapeHtml(b.SECID)}">` +
          `<td class="mono">${escapeHtml(b.SECID)}</td>` +
          `<td>${escapeHtml(b.SHORTNAME)}</td>` +
          `<td><span class="ba-type ${typeCls}">${escapeHtml(b.type)}</span></td>` +
          `<td class="num">${fmtYtm(b.EFFECTIVEYIELD)}</td>` +
          `<td class="num">${fmtDur(b.DURATION)}</td>` +
          `<td class="num">${fmtBp(b.ZSPREADBP)}${b.zSpreadApprox ? "*" : ""}</td>` +
          `<td class="num">${b.YSPREAD == null ? "—" : fmtBp(b.YSPREAD)}</td>` +
          `<td class="num">${fmtBln(b.VALTODAY_BLN)}</td>` +
          `</tr>`
        );
      })
      .join("");
  }

  function wireUi() {
    const btn = typeof document !== "undefined" ? document.getElementById("baScanBtn") : null;
    if (btn && typeof btn.addEventListener === "function" && !btn._baWired) {
      btn._baWired = true;
      btn.addEventListener("click", () => {
        scanBonds().catch(() => {});
      });
    }
    renderWarning(
      "Рейтинг (AAA/AA/A) определяется эвристически через белый список, так как MOEX ISS API не отдаёт рейтинги бесплатно. Для точного рейтинга нужна подписка ЦКИ (/iss/cci/rating/)."
    );
  }

  function init() {
    wireUi();
  }

  // --- lightweight self-tests (no network) ---
  function runTests() {
    const results = [];
    const assert = (name, ok, detail) => {
      results.push({ name, ok: !!ok, detail: detail || "" });
      console.log(`[BondAgent.test] ${ok ? "PASS" : "FAIL"} ${name}${detail ? " — " + detail : ""}`);
    };

    assert("floater_by_period", couponType({ COUPONPERIOD: -1, SHORTNAME: "X" }) === "float");
    assert("floater_by_name", couponType({ COUPONPERIOD: 182, SHORTNAME: "Сбер Флоатер 1" }) === "float");
    assert("fixed_coupon", couponType({ COUPONPERIOD: 182, SHORTNAME: "ОФЗ 26218" }) === "fixed");
    assert("discount_drop", couponType({ COUPONPERIOD: 0, SHORTNAME: "DISC" }) === "discount");

    assert("ofz_su", issuerAllowed({ SECID: "SU26218RMFS6", SHORTNAME: "ОФЗ 26218" }).ok);
    assert("sber_white", issuerAllowed({ SECID: "RU000A0JX0J0", SHORTNAME: "Сбербанк 001P" }).ok);
    assert("aeroflot_a", issuerAllowed({ SECID: "RU000A0JX0J1", SHORTNAME: "Аэрофлот 001P" }).ok);
    assert("junk_reject", !issuerAllowed({ SECID: "RU000A0JUNK", SHORTNAME: "ООО Ромашка" }).ok);

    const good = passesHardFilters({
      SECID: "SU26249RMFS1",
      SHORTNAME: "ОФЗ 26249",
      NAME: "ОФЗ-ПД",
      COUPONPERIOD: 182,
      EFFECTIVEYIELD: 16.2,
      ZSPREADBP: 12,
      YSPREAD: null,
      VALTODAY: 6e9,
    });
    assert("pass_ofz_liquid", good.ok, good.reason || good.kind);

    const badZ = passesHardFilters({
      SECID: "SU26218RMFS6",
      SHORTNAME: "ОФЗ 26218",
      COUPONPERIOD: 182,
      EFFECTIVEYIELD: 16.0,
      ZSPREADBP: -30,
      VALTODAY: 6e9,
    });
    assert("reject_neg_zspread", !badZ.ok, badZ.reason);

    const badNull = passesHardFilters({
      SECID: "SU26218RMFS6",
      SHORTNAME: "ОФЗ 26218",
      COUPONPERIOD: 182,
      EFFECTIVEYIELD: null,
      ZSPREADBP: 10,
      VALTODAY: 6e9,
    });
    assert("reject_null_ytm", !badNull.ok, badNull.reason);

    const ds = checkDoubleSignal(16.5, "Купить");
    assert("double_signal_buy", ds.active && ds.hint.includes("16.5%"), ds.hint);
    const ds2 = checkDoubleSignal(16.5, "sell");
    assert("double_signal_no_sell", !ds2.active);

    const passed = results.filter((r) => r.ok).length;
    return { passed, failed: results.length - passed, total: results.length, results };
  }

  BA.scanBonds = scanBonds;
  BA.checkDoubleSignal = checkDoubleSignal;
  BA.applyDoubleSignalToUi = applyDoubleSignalToUi;
  BA.renderBondTable = renderBondTable;
  BA.couponType = couponType;
  BA.issuerAllowed = issuerAllowed;
  BA.passesHardFilters = passesHardFilters;
  BA.normalizeValtoday = normalizeValtoday;
  BA.runTests = runTests;
  BA.init = init;
  BA.MIN_VALTODAY = MIN_VALTODAY;
  BA.YTM_MIN = YTM_MIN;
  BA.YTM_MAX = YTM_MAX;

  global.BondAgent = BA;
  global.scanBonds = scanBonds;
  global.checkDoubleSignal = checkDoubleSignal;

  if (typeof document !== "undefined") {
    if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
    else init();
  }
})(typeof window !== "undefined" ? window : globalThis);
