/**
 * Bond Agent — сканер надёжных/ликвидных облигаций MOEX ISS + «Двойной сигнал».
 * Рейтинг AAA/AA/A — эвристика по белому списку (ISS не отдаёт рейтинги бесплатно).
 */
(function (global) {
  "use strict";

  const BA = {
    version: "1.10.0",
    lastScan: null,
    scanning: false,
    debugMode: false,
    /** Активный тенор-пресет: short2|short3|mid5|mid7|floater|strict|null */
    tenorPreset: "strict",
    /** all | ofz | corp */
    universeMode: "ofz",
  };
  /** Порог ⚠ спреда для 1–2 эшелона, б.п. */
  const SPREAD_WARN_BP = 700;
  /** Резкое расширение спреда за ~20 сессий, б.п. */
  const SPREAD_WIDEN_BP = 120;

  const ISS = "https://iss.moex.com/iss";
  /** Котировальные борды + PACT (крупные обороты аукциона) для суммы VALTODAY. */
  const BOARDS = ["TQOB", "TQCB", "PACT"];
  const QUOTE_BOARDS = new Set(["TQOB", "TQCB"]);
  const PAGE = 100;
  const YTM_MIN = 14.0;
  const YTM_MAX = 24.0;
  /** @deprecated однодневный VALTODAY больше не порог ликвидности. */
  const MIN_VALTODAY = 5_000_000_000;
  /** Средний дневной оборот (VALUE) за ~20 торговых дней — пресет «Строгий». */
  const MIN_AVG_VOLUME_20D = 30_000_000;
  /** Мягкий порог оборота для теноров / флоатеров: 0.01 млрд ₽/день. */
  const SOFT_AVG_VOLUME_20D = 10_000_000;
  /** Корпоративы: объём в обращении ISSUESIZEPLACED×FACEVALUE ≥ 3 млрд ₽. */
  const MIN_CORP_OUTSTANDING_RUB = 3_000_000_000;
  /** Корпоративы: только 1–2 уровень листинга (3 — отсев «мусора»). */
  const CORP_LISTLEVELS = new Set([1, 2]);
  const AVG_VOL_CACHE_PREFIX = "ba:avgvol:v1:";
  const AVG_VOL_CACHE_TTL_MS = 24 * 60 * 60 * 1000;
  /** Общий JSON-кэш ISS (борды, yields) — 24ч, localStorage. */
  const ISS_CACHE_PREFIX = "ba:iss:v1:";
  const ISS_CACHE_TTL_MS = 24 * 60 * 60 * 1000;
  /** Макс. дюрация по умолчанию (лет). ISS DURATION — в днях. */
  const DEFAULT_MAX_DURATION_YEARS = 10;
  /** По умолчанию G-спред строго > 0 б.п. */
  const DEFAULT_MIN_ZSPREAD_BP = 0;
  /** Верхняя граница G/Z-спреда в стандартных тенорах, б.п. */
  const SOFT_MAX_ZSPREAD_BP = 550;
  /** Верхняя граница G/Z-спреда в пресете «Строгий», б.п. */
  const STRICT_MAX_ZSPREAD_BP = 350;
  /**
   * Пресеты «короткие → средние»: мягкий оборот; whitelist только у «Строгий».
   * minZSpreadBp: порог «≥» в б.п.; maxZSpreadBp: потолок «допустимого» G-спреда.
   */
  const TENOR_PRESETS = {
    short2: {
      id: "short2",
      label: "Короткие ≤2г",
      maxDurationYears: 2,
      ytmMin: 12,
      ytmMax: YTM_MAX,
      minAvgVolume20d: SOFT_AVG_VOLUME_20D,
      minZSpreadBp: -50,
      maxZSpreadBp: SOFT_MAX_ZSPREAD_BP,
      zSpreadStrictGt: false,
      requireWhitelist: false,
    },
    short3: {
      id: "short3",
      label: "≤3г",
      maxDurationYears: 3,
      ytmMin: 12,
      ytmMax: YTM_MAX,
      minAvgVolume20d: SOFT_AVG_VOLUME_20D,
      minZSpreadBp: -40,
      maxZSpreadBp: SOFT_MAX_ZSPREAD_BP,
      zSpreadStrictGt: false,
      requireWhitelist: false,
    },
    mid5: {
      id: "mid5",
      label: "≤5г",
      maxDurationYears: 5,
      ytmMin: 13,
      ytmMax: YTM_MAX,
      minAvgVolume20d: SOFT_AVG_VOLUME_20D,
      minZSpreadBp: -25,
      maxZSpreadBp: SOFT_MAX_ZSPREAD_BP,
      zSpreadStrictGt: false,
      requireWhitelist: false,
    },
    mid7: {
      id: "mid7",
      label: "Средние ≤7г",
      maxDurationYears: 7,
      ytmMin: 13,
      ytmMax: YTM_MAX,
      minAvgVolume20d: SOFT_AVG_VOLUME_20D,
      minZSpreadBp: -15,
      maxZSpreadBp: SOFT_MAX_ZSPREAD_BP,
      zSpreadStrictGt: false,
      requireWhitelist: false,
    },
    strict: {
      id: "strict",
      label: "Строгий",
      maxDurationYears: 10,
      ytmMin: YTM_MIN,
      ytmMax: YTM_MAX,
      minAvgVolume20d: MIN_AVG_VOLUME_20D,
      minZSpreadBp: DEFAULT_MIN_ZSPREAD_BP,
      maxZSpreadBp: STRICT_MAX_ZSPREAD_BP,
      zSpreadStrictGt: true,
      requireWhitelist: true,
    },
    floater: {
      id: "floater",
      label: "Только флоатеры (ПК)",
      maxDurationYears: 10,
      ytmMin: null,
      ytmMax: null,
      skipYtmBand: true,
      floatersOnly: true,
      universeMode: "all",
      minAvgVolume20d: SOFT_AVG_VOLUME_20D,
      minZSpreadBp: -100,
      maxZSpreadBp: SOFT_MAX_ZSPREAD_BP,
      zSpreadStrictGt: false,
      requireWhitelist: false,
    },
  };

  /** Корпоративные AAA/AA (белый список). Alias: WHITELIST_AAA_AA. */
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
    "металлоинвест",
    "металлоинв",
    "полиметалл",
    "сибур",
    "еврохим",
    "eurochem",
  ];
  const WHITELIST_AAA_AA = WHITE_AAA_AA;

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

  function cacheGetJson(key) {
    try {
      if (typeof localStorage === "undefined") return null;
      const raw = localStorage.getItem(ISS_CACHE_PREFIX + key);
      if (!raw) return null;
      const obj = JSON.parse(raw);
      if (!obj || obj.ts == null || obj.v == null) return null;
      if (Date.now() - Number(obj.ts) > ISS_CACHE_TTL_MS) return null;
      return obj.v;
    } catch (e) {
      return null;
    }
  }

  function cacheSetJson(key, value) {
    try {
      if (typeof localStorage === "undefined") return;
      localStorage.setItem(
        ISS_CACHE_PREFIX + key,
        JSON.stringify({ v: value, ts: Date.now() })
      );
    } catch (e) {
      /* quota / private mode */
    }
  }

  async function issFetch(pathAndQuery, opts) {
    const url = pathAndQuery.startsWith("http") ? pathAndQuery : `${ISS}${pathAndQuery}`;
    const useCache = !(opts && opts.noCache);
    if (useCache) {
      const cached = cacheGetJson(url);
      if (cached != null) return cached;
    }
    let lastErr = null;
    for (let attempt = 0; attempt < 4; attempt++) {
      try {
        const res = await fetch(url, {
          method: "GET",
          credentials: "omit",
          headers: { Accept: "application/json" },
        });
        if (!res.ok) throw new Error(`MOEX ISS HTTP ${res.status} · ${url}`);
        const json = await res.json();
        if (useCache) cacheSetJson(url, json);
        return json;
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
        `&securities.columns=SECID,BOARDID,SHORTNAME,SECNAME,NAME,COUPONPERIOD,COUPONPERCENT,COUPONVALUE,NEXTCOUPON,BONDTYPE,BONDSUBTYPE,COUPON_DETAILS,FACEVALUE,ISIN,LISTLEVEL,ISSUESIZEPLACED,ISSUESIZE,OFFERDATE,MATDATE` +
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
          COUPONPERCENT: num(sec.COUPONPERCENT) != null ? num(sec.COUPONPERCENT) : prev && prev.COUPONPERCENT,
          COUPONVALUE: num(sec.COUPONVALUE) != null ? num(sec.COUPONVALUE) : prev && prev.COUPONVALUE,
          NEXTCOUPON: sec.NEXTCOUPON || (prev && prev.NEXTCOUPON) || null,
          BONDTYPE: sec.BONDTYPE || (prev && prev.BONDTYPE) || "",
          COUPON_DETAILS: sec.COUPON_DETAILS || (prev && prev.COUPON_DETAILS) || "",
          FACEVALUE: num(sec.FACEVALUE) != null ? num(sec.FACEVALUE) : prev && prev.FACEVALUE,
          ISIN: sec.ISIN || (prev && prev.ISIN) || "",
          LISTLEVEL: num(sec.LISTLEVEL) != null ? num(sec.LISTLEVEL) : prev && prev.LISTLEVEL,
          ISSUESIZEPLACED:
            num(sec.ISSUESIZEPLACED) != null ? num(sec.ISSUESIZEPLACED) : prev && prev.ISSUESIZEPLACED,
          ISSUESIZE: num(sec.ISSUESIZE) != null ? num(sec.ISSUESIZE) : prev && prev.ISSUESIZE,
          OFFERDATE: sec.OFFERDATE || (prev && prev.OFFERDATE) || null,
          MATDATE: sec.MATDATE || (prev && prev.MATDATE) || null,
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

  /** Режим вселенной: all | ofz | corp. По умолчанию ofz. */
  function getUniverseMode(opts) {
    if (opts && opts.universeMode) return String(opts.universeMode);
    if (opts && opts.ofzOnly === true) return "ofz";
    if (opts && opts.ofzOnly === false) return "all";
    if (typeof document !== "undefined" && typeof document.querySelector === "function") {
      const active = document.querySelector("#baUniverseMode button.active[data-ba-mode]");
      if (active) return active.getAttribute("data-ba-mode") || BA.universeMode || "ofz";
    }
    return BA.universeMode || "ofz";
  }

  /** Совместимость со старыми вызовами / тестами. */
  function getOfzOnly(opts) {
    return getUniverseMode(opts) === "ofz";
  }

  function isOfzSecid(row) {
    return String((row && row.SECID) || "").startsWith("SU");
  }

  function gradeFromBucket(bucket) {
    if (bucket === "ofz") return { key: "ofz", label: "ОФЗ" };
    if (bucket === "aaa_aa") return { key: "aaa", label: "AAA/AA" };
    if (bucket === "a_state") return { key: "a", label: "A" };
    return { key: "bbb", label: "BBB/Без рейтинга" };
  }

  function looksAmortizing(row) {
    const blob = textOf(row && row.SHORTNAME, row && row.NAME, row && row.BONDTYPE, row && row.COUPON_DETAILS);
    return (
      blob.includes("амортиз") ||
      blob.includes("аморт") ||
      blob.includes("amort") ||
      blob.includes("погаш. част")
    );
  }

  function issuerAllowed(row, opts) {
    const mode = getUniverseMode(opts);
    const ofz = isOfzSecid(row);
    if (ofz) {
      if (mode === "corp") return { ok: false, bucket: "reject", reason: "режим: только корпораты" };
      return { ok: true, bucket: "ofz", reason: "ОФЗ (SU)" };
    }
    if (mode === "ofz") return { ok: false, bucket: "reject", reason: "только ОФЗ (SU)" };

    const blob = textOf(row.SHORTNAME, row.NAME);
    for (const key of WHITE_AAA_AA) {
      if (blob.includes(key)) return { ok: true, bucket: "aaa_aa", reason: `белый список AAA/AA · ${key}` };
    }
    for (const key of WHITE_A_STATE) {
      if (blob.includes(key)) return { ok: true, bucket: "a_state", reason: `A госучастие · ${key}` };
    }
    // Стандартные теноры: LISTLEVEL 1|2 + объём ≥ 3 млрд; whitelist только в «Строгий».
    const needWhite = !!(opts && opts.requireWhitelist);
    if (needWhite) {
      return { ok: false, bucket: "reject", reason: "нет в белом списке надёжности" };
    }
    return { ok: true, bucket: "bbb", reason: "LISTLEVEL/объём без whitelist" };
  }

  function offerDaysLeft(row, now) {
    const od = parseIssDate(row && row.OFFERDATE);
    if (!od) return null;
    const base = now instanceof Date ? now : new Date();
    const ms = od.getTime() - Date.UTC(base.getUTCFullYear(), base.getUTCMonth(), base.getUTCDate());
    return ms / 86400000;
  }

  function hideNearOfferEnabled(opts) {
    if (opts && opts.hideNearOffer != null) return !!opts.hideNearOffer;
    if (typeof document === "undefined") return false;
    const el = document.getElementById("baHideNearOffer");
    return !!(el && el.checked);
  }

  function spreadWarnInfo(row) {
    const ll = num(row && row.LISTLEVEL);
    const gBp = num(row && row.GSPREADBP);
    const zBp = num(row && row.ZSPREADBP);
    const spreadBp = gBp != null ? gBp : zBp;
    const tier12 = ll === 1 || ll === 2;
    const high = tier12 && spreadBp != null && spreadBp > SPREAD_WARN_BP;
    const widen = num(row && row.SPREAD_WIDEN_BP);
    const widened = widen != null && widen >= SPREAD_WIDEN_BP;
    if (!high && !widened) return null;
    const bits = [];
    if (high) bits.push(`G>${SPREAD_WARN_BP}б.п.`);
    if (widened) bits.push(`+${Math.round(widen)}б.п./20д`);
    return { warn: true, label: "⚠ Спред", detail: bits.join(" · "), spreadBp, widen };
  }

  /** Объём в обращении, ₽ = ISSUESIZEPLACED × FACEVALUE (бесплатные поля ISS). */
  function issueOutstandingRub(row) {
    const placed = num(row && row.ISSUESIZEPLACED);
    const face = num(row && row.FACEVALUE);
    if (placed == null || face == null) return null;
    if (placed < 0 || face < 0) return null;
    return placed * face;
  }

  /** YYYY-MM-DD → Date UTC midnight; иначе null. */
  function parseIssDate(v) {
    if (v == null || v === "") return null;
    const s = String(v).trim();
    const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(s);
    if (!m) return null;
    const d = new Date(Date.UTC(+m[1], +m[2] - 1, +m[3]));
    return Number.isNaN(d.getTime()) ? null : d;
  }

  /**
   * Примечание по оферте: если OFFERDATE есть и до неё < 1 года — предупреждение.
   * Бумагу не отбрасываем.
   */
  function offerNote(row, now) {
    const od = parseIssDate(row && row.OFFERDATE);
    if (!od) return null;
    const base = now instanceof Date ? now : new Date();
    const ms = od.getTime() - Date.UTC(base.getUTCFullYear(), base.getUTCMonth(), base.getUTCDate());
    if (ms < 0) return "Оферта прошла / сегодня";
    const days = ms / 86400000;
    if (days >= 365) return null;
    const months = Math.max(1, Math.round(days / 30.4375));
    if (months >= 12) return "Оферта через <1 г";
    return `Оферта через ${months} мес`;
  }

  /**
   * Корп. фильтры (бесплатный ISS): LISTLEVEL ∈ {1,2}, объём ≥ 3 млрд ₽.
   * Для ОФЗ (SU) и режима ofzOnly — не применяются.
   */
  function passesCorpListingFilters(row, opts) {
    if (isOfzSecid(row)) return { ok: true, skipped: true };
    if (getUniverseMode(opts) === "ofz") return { ok: true, skipped: true };

    const ll = num(row.LISTLEVEL);
    if (ll == null || !CORP_LISTLEVELS.has(ll)) {
      return { ok: false, reason: `LISTLEVEL ${ll == null ? "null" : ll} ∉ {1,2}` };
    }
    const outstanding = issueOutstandingRub(row);
    if (outstanding == null) {
      return { ok: false, reason: "ISSUESIZEPLACED×FACEVALUE null/NaN" };
    }
    if (outstanding < MIN_CORP_OUTSTANDING_RUB) {
      return {
        ok: false,
        reason: `объём в обращении ${(outstanding / 1e9).toFixed(2)} млрд < 3 млрд`,
      };
    }
    return { ok: true, listLevel: ll, outstandingRub: outstanding };
  }

  function getYtmRange(opts) {
    const o = opts || {};
    if (o.skipYtmBand) return { min: null, max: null, skipped: true };
    let min = num(o.ytmMin);
    let max = num(o.ytmMax);
    if (typeof document !== "undefined") {
      if (min == null) min = num((document.getElementById("baYtmMin") || {}).value);
      if (max == null) max = num((document.getElementById("baYtmMax") || {}).value);
    }
    if (min == null || !Number.isFinite(min)) min = YTM_MIN;
    if (max == null || !Number.isFinite(max)) max = YTM_MAX;
    if (min > max) {
      const t = min;
      min = max;
      max = t;
    }
    return { min, max, skipped: false };
  }

  function passesHardFilters(row, opts) {
    const o = opts || {};
    const cp = num(row.COUPONPERIOD);
    // Null/NaN guards — бумага отбрасывается. -1 (флоатер) допустим.
    if (cp == null) return { ok: false, reason: "COUPONPERIOD null/NaN" };

    const kind = couponType(row);
    if (kind === "discount") return { ok: false, reason: "дисконтная (COUPONPERIOD=0)" };
    if (kind !== "float" && kind !== "fixed") return { ok: false, reason: "неизвестный тип купона" };
    if (o.floatersOnly && kind !== "float") {
      return { ok: false, reason: "пресет: только флоатеры" };
    }

    const issuer = issuerAllowed(row, o);
    if (!issuer.ok) return { ok: false, reason: issuer.reason };

    const corp = passesCorpListingFilters(row, o);
    if (!corp.ok) return { ok: false, reason: corp.reason };

    if (hideNearOfferEnabled(o)) {
      const days = offerDaysLeft(row);
      if (days != null && days >= 0 && days < 182.625) {
        return { ok: false, reason: `оферта через ${(days / 30.4375).toFixed(1)} мес < 6 мес` };
      }
    }

    const skipYtm = !!o.skipYtmBand || (kind === "float" && !!o.skipYtmBandForFloat);
    const ytmRange = getYtmRange(o);
    const ytm = num(row.EFFECTIVEYIELD != null ? row.EFFECTIVEYIELD : row.YIELD);
    if (!skipYtm) {
      if (ytm == null || !Number.isFinite(ytm)) return { ok: false, reason: "EFFECTIVEYIELD/YIELD null/NaN" };
      if (ytm < ytmRange.min || ytm > ytmRange.max) {
        return { ok: false, reason: `YTM ${ytm} вне ${ytmRange.min}–${ytmRange.max}%` };
      }
    }

    const z = num(row.ZSPREADBP);
    if (z == null || !Number.isFinite(z)) return { ok: false, reason: "ZSPREADBP null/NaN" };
    const minZ =
      num(o.minZSpreadBp) != null ? num(o.minZSpreadBp) : DEFAULT_MIN_ZSPREAD_BP;
    const zStrict = o.zSpreadStrictGt === false ? false : true;
    if (zStrict) {
      if (!(z > minZ)) return { ok: false, reason: `ZSPREADBP ${z} ≤ ${minZ}` };
    } else if (z < minZ) {
      return { ok: false, reason: `ZSPREADBP ${z} < ${minZ}` };
    }

    const gBp = num(row.GSPREADBP);
    const spreadForCap = gBp != null ? gBp : z;
    const maxZ =
      num(o.maxZSpreadBp) != null ? num(o.maxZSpreadBp) : null;
    if (maxZ != null && Number.isFinite(maxZ) && spreadForCap != null && spreadForCap > maxZ) {
      return {
        ok: false,
        reason: `G/Z-спред ${spreadForCap} > ${maxZ} б.п.`,
      };
    }

    const ySpread = num(row.YSPREAD);
    if (ySpread != null && Number.isFinite(ySpread)) {
      if (zStrict) {
        if (!(ySpread > 0)) return { ok: false, reason: `YSPREAD ${ySpread} ≤ 0` };
      } else if (ySpread < minZ) {
        return { ok: false, reason: `YSPREAD ${ySpread} < ${minZ}` };
      }
    }

    const avgVol = num(row.AVG_VOLUME_20D);
    if (avgVol == null || !Number.isFinite(avgVol)) {
      return { ok: false, reason: "AVG_VOLUME_20D null/NaN" };
    }
    const minAvg =
      num(o.minAvgVolume20d) != null ? num(o.minAvgVolume20d) : MIN_AVG_VOLUME_20D;
    if (avgVol < minAvg) {
      return { ok: false, reason: `ср. оборот 20д ${avgVol} < ${minAvg}` };
    }

    const notes = [];
    const offer = offerNote(row);
    if (offer) notes.push(offer);
    const amort = !!(row.AMORTIZING || looksAmortizing(row));
    if (amort) notes.push("Аморт.");

    return {
      ok: true,
      kind,
      issuer,
      corp,
      ytm,
      zSpreadBp: z,
      gSpreadBp: num(row.GSPREADBP),
      ySpread: ySpread,
      valtoday: num(row.VALTODAY),
      avgVolume20d: avgVol,
      outstandingRub: issueOutstandingRub(row),
      amortizing: amort,
      note: notes.join(" · "),
      grade: gradeFromBucket(issuer.bucket),
      spreadWarn: spreadWarnInfo({
        LISTLEVEL: row.LISTLEVEL,
        GSPREADBP: row.GSPREADBP,
        ZSPREADBP: z,
        SPREAD_WIDEN_BP: row.SPREAD_WIDEN_BP,
      }),
    };
  }

  function isoDateUTC(d) {
    const y = d.getUTCFullYear();
    const m = String(d.getUTCMonth() + 1).padStart(2, "0");
    const day = String(d.getUTCDate()).padStart(2, "0");
    return `${y}-${m}-${day}`;
  }

  function historyWindow() {
    const till = new Date();
    const from = new Date(till.getTime());
    // Календарное окно ~28 дней, чтобы набрать до 20 торговых сессий.
    from.setUTCDate(from.getUTCDate() - 28);
    return { from: isoDateUTC(from), till: isoDateUTC(till) };
  }

  function cacheGetAvgVol(secid) {
    try {
      if (typeof localStorage === "undefined") return null;
      const raw = localStorage.getItem(AVG_VOL_CACHE_PREFIX + secid);
      if (!raw) return null;
      const obj = JSON.parse(raw);
      if (!obj || obj.v == null || !obj.ts) return null;
      if (Date.now() - Number(obj.ts) > AVG_VOL_CACHE_TTL_MS) return null;
      return num(obj.v);
    } catch (e) {
      return null;
    }
  }

  function cacheSetAvgVol(secid, value, meta) {
    try {
      if (typeof localStorage === "undefined") return;
      localStorage.setItem(
        AVG_VOL_CACHE_PREFIX + secid,
        JSON.stringify({
          v: value,
          ts: Date.now(),
          days: meta && meta.days,
          from: meta && meta.from,
          till: meta && meta.till,
        })
      );
    } catch (e) {
      /* quota / private mode */
    }
  }

  /**
   * Средний оборот VALUE (₽) за торговые дни с ненулевым объёмом.
   * Кеш localStorage 24ч. Дни с VALUE=0 не входят в знаменатель.
   */
  async function getAverageVolume(SECID) {
    const secid = String(SECID || "").trim();
    if (!secid) return null;

    const cached = cacheGetAvgVol(secid);
    if (cached != null) return cached;

    const { from, till } = historyWindow();
    // Суммируем VALUE по календарным дням (все борды); берём до 20 последних торговых дней с оборотом > 0.
    const byDate = new Map();
    let start = 0;
    for (;;) {
      const q =
        `/history/engines/stock/markets/bonds/securities/${encodeURIComponent(secid)}.json` +
        `?from=${from}&till=${till}&iss.meta=off&iss.only=history,history.cursor` +
        `&history.columns=TRADEDATE,BOARDID,VALUE,NUMTRADES&start=${start}`;
      const raw = await issFetch(q);
      const rows = rowsToObjects(raw.history);
      if (!rows.length) break;
      for (const r of rows) {
        const dt = r.TRADEDATE;
        const v = num(r.VALUE) || 0;
        if (!dt) continue;
        byDate.set(dt, (byDate.get(dt) || 0) + v);
      }
      const cursor = rowsToObjects(raw["history.cursor"])[0];
      const total = cursor ? num(cursor.TOTAL) : null;
      const page = rows.length;
      start += page;
      if (page < 100) break;
      if (total != null && start >= total) break;
      if (start > 5000) break;
    }

    const traded = Array.from(byDate.entries())
      .filter(([, v]) => v > 0)
      .sort((a, b) => (a[0] < b[0] ? 1 : a[0] > b[0] ? -1 : 0))
      .slice(0, 20);

    if (!traded.length) {
      cacheSetAvgVol(secid, 0, { days: 0, from, till });
      return 0;
    }
    const sum = traded.reduce((acc, [, v]) => acc + v, 0);
    const avg = sum / traded.length;
    cacheSetAvgVol(secid, avg, { days: traded.length, from, till });
    return avg;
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

  function toDisplayRow(row, extras) {
    const kind = couponType(row);
    const ytm = num(row.EFFECTIVEYIELD != null ? row.EFFECTIVEYIELD : row.YIELD);
    let zBp = num(row.ZSPREADBP);
    let zApprox = !!row._zSpreadApprox;
    if (zBp == null && num(row.ZSPREAD) != null) {
      // marketdata.ZSPREAD — пункты доходности (0.91) → б.п.
      zBp = Math.round(num(row.ZSPREAD) * 100);
      zApprox = true;
    }
    const gBp = num(row.GSPREADBP);
    const val = num(row.VALTODAY);
    const avg = num(row.AVG_VOLUME_20D);
    const outstanding = issueOutstandingRub(row);
    const bucket = (extras && extras.bucket) || (isOfzSecid(row) ? "ofz" : "bbb");
    const grade = (extras && extras.grade) || gradeFromBucket(bucket);
    const amortizing = !!(extras && extras.amortizing != null ? extras.amortizing : looksAmortizing(row));
    const noteParts = [];
    const baseNote = extras && extras.NOTE != null ? extras.NOTE : extras && extras.note != null ? extras.note : offerNote(row);
    if (baseNote) noteParts.push(baseNote);
    if (amortizing && noteParts.indexOf("Аморт.") < 0) noteParts.push("Аморт.");
    const spreadWarn =
      (extras && extras.spreadWarn) ||
      spreadWarnInfo({
        LISTLEVEL: row.LISTLEVEL,
        GSPREADBP: gBp,
        ZSPREADBP: zBp,
        SPREAD_WIDEN_BP: row.SPREAD_WIDEN_BP,
      });
    return Object.assign(
      {
        SECID: row.SECID,
        SHORTNAME: row.SHORTNAME,
        NAME: row.NAME,
        type: kind === "float" ? "Флоатер" : kind === "fixed" ? "Простая" : kind === "discount" ? "Дисконт" : "—",
        typeKey: kind || "unknown",
        EFFECTIVEYIELD: ytm,
        DURATION: num(row.DURATION),
        ZSPREADBP: zBp,
        GSPREADBP: gBp,
        YSPREAD: num(row.YSPREAD),
        VALTODAY: val,
        VALTODAY_BLN: val == null ? null : val / 1e9,
        AVG_VOLUME_20D: avg,
        AVG_VOLUME_20D_BLN: avg == null ? null : avg / 1e9,
        LISTLEVEL: num(row.LISTLEVEL),
        ISSUESIZEPLACED: num(row.ISSUESIZEPLACED),
        FACEVALUE: num(row.FACEVALUE),
        ISSUE_OUTSTANDING_RUB: outstanding,
        ISSUE_OUTSTANDING_BLN: outstanding == null ? null : outstanding / 1e9,
        OFFERDATE: row.OFFERDATE || null,
        MATDATE: row.MATDATE || null,
        NEXTCOUPON: row.NEXTCOUPON || null,
        COUPONPERCENT: num(row.COUPONPERCENT),
        COUPONVALUE: num(row.COUPONVALUE),
        NOTE: noteParts.join(" · "),
        COUPONPERIOD: num(row.COUPONPERIOD),
        board: row.BOARDID,
        zSpreadApprox: zApprox,
        amortizing,
        grade,
        gradeKey: grade.key,
        gradeLabel: grade.label,
        spreadWarn,
        SPREAD_WIDEN_BP: num(row.SPREAD_WIDEN_BP),
        bucket,
        debug: false,
      },
      extras || {}
    );
  }

  /**
   * Главный сканер. Возвращает отсортированный по YTM↓ массив облигаций.
   * options.debug / чекбокс baDebugAll — без жёстких фильтров (проверка загрузки данных).
   */
  async function scanBonds(options) {
    const opts = options || {};
    const onProgress = typeof opts.onProgress === "function" ? opts.onProgress : null;
    const preset =
      (opts.tenorPreset && TENOR_PRESETS[opts.tenorPreset]) ||
      (BA.tenorPreset && TENOR_PRESETS[BA.tenorPreset]) ||
      TENOR_PRESETS.strict;
    const minAvg =
      num(opts.minAvgVolume20d) != null
        ? num(opts.minAvgVolume20d)
        : num(preset.minAvgVolume20d) != null
          ? num(preset.minAvgVolume20d)
          : MIN_AVG_VOLUME_20D;
    const minZSpreadBp =
      num(opts.minZSpreadBp) != null
        ? num(opts.minZSpreadBp)
        : num(preset.minZSpreadBp) != null
          ? num(preset.minZSpreadBp)
          : DEFAULT_MIN_ZSPREAD_BP;
    const maxZSpreadBp =
      num(opts.maxZSpreadBp) != null
        ? num(opts.maxZSpreadBp)
        : num(preset.maxZSpreadBp) != null
          ? num(preset.maxZSpreadBp)
          : null;
    const zSpreadStrictGt =
      opts.zSpreadStrictGt != null
        ? !!opts.zSpreadStrictGt
        : preset.zSpreadStrictGt !== false;
    const requireWhitelist =
      opts.requireWhitelist != null
        ? !!opts.requireWhitelist
        : preset.requireWhitelist === true;
    const maxDurYears =
      num(opts.maxDurationYears) != null ? num(opts.maxDurationYears) : getMaxDurationYears();
    const universeMode = getUniverseMode(Object.assign({}, preset, opts));
    const ofzOnly = universeMode === "ofz";
    const skipYtmBand = !!(opts.skipYtmBand || preset.skipYtmBand);
    const floatersOnly = !!(opts.floatersOnly || preset.floatersOnly);
    const hideNearOffer = hideNearOfferEnabled(opts);
    const ytmRange = getYtmRange(Object.assign({}, opts, { skipYtmBand }));
    const debug =
      opts.debug === true ||
      BA.debugMode === true ||
      (typeof document !== "undefined" &&
        document.getElementById("baDebugAll") &&
        document.getElementById("baDebugAll").checked);

    if (BA.scanning) throw new Error("scanBonds уже выполняется");
    BA.scanning = true;
    const t0 = Date.now();
    try {
      setStatus("Загрузка TQOB / TQCB / PACT с MOEX ISS…");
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

      // --- Debug mode: show all quotes with YTM / G-spread / turnover (no hard filters) ---
      if (debug) {
        setStatus(`DEBUG: без фильтров · ${universe.length} выпусков…`);
        const all = universe
          .map((row) => toDisplayRow(row, { debug: true, bucket: "debug" }))
          .filter((r) => r.EFFECTIVEYIELD != null || r.VALTODAY != null || r.ZSPREADBP != null);
        all.sort((a, b) => (num(b.EFFECTIVEYIELD) || -1e9) - (num(a.EFFECTIVEYIELD) || -1e9));
        const result = {
          ok: true,
          debug: true,
          asOf: new Date().toISOString(),
          elapsedMs: Date.now() - t0,
          universe: universe.length,
          prefiltered: universe.length,
          rejected: 0,
          bonds: all,
          filteredBonds: [],
          minAvgVolume20d: minAvg,
          warning:
            "DEBUG: жёсткие фильтры отключены. Рейтинг по-прежнему эвристический (белый список / ЦКИ).",
        };
        BA.lastScan = result;
        setStatus(`DEBUG: показано ${all.length} / ${universe.length} · ${result.elapsedMs} мс`);
        renderBondTable(all, { debug: true });
        renderWarning(result.warning);
        return result;
      }

      const modeLabel =
        universeMode === "ofz"
          ? "только ОФЗ (SU)"
          : universeMode === "corp"
            ? requireWhitelist
              ? "только корп. whitelist"
              : "только корп. LISTLEVEL 1|2"
            : requireWhitelist
              ? "ОФЗ + корп. whitelist"
              : "ОФЗ + корп. LISTLEVEL 1|2";
      setStatus(
        `Всего выпусков: ${universe.length}. Предфильтр · ${modeLabel}${floatersOnly ? " · флоатеры" : ""}…`
      );

      // Cheap prefilter (без однодневного VALTODAY) → затем ср. оборот 20д + yields.
      // Корп.: LISTLEVEL 1|2 и объём ≥ 3 млрд — до тяжёлых ISS-запросов.
      // Whitelist — только пресет «Строгий».
      const scanOptsBase = {
        universeMode,
        ofzOnly,
        skipYtmBand,
        floatersOnly,
        hideNearOffer,
        requireWhitelist,
        ytmMin: ytmRange.min,
        ytmMax: ytmRange.max,
        minAvgVolume20d: minAvg,
        minZSpreadBp,
        maxZSpreadBp,
        zSpreadStrictGt,
      };
      const pre = [];
      for (const row of universe) {
        const kind = couponType(row);
        if (kind !== "float" && kind !== "fixed") continue;
        if (floatersOnly && kind !== "float") continue;
        if (!issuerAllowed(row, scanOptsBase).ok) continue;
        if (!passesCorpListingFilters(row, scanOptsBase).ok) continue;
        if (hideNearOffer) {
          const days = offerDaysLeft(row);
          if (days != null && days >= 0 && days < 182.625) continue;
        }
        if (!skipYtmBand) {
          const ytm = num(row.YIELD);
          if (ytm == null || ytm < ytmRange.min || ytm > ytmRange.max) continue;
        }
        if (num(row.COUPONPERIOD) == null) continue;
        pre.push(row);
      }

      setStatus(`Кандидатов: ${pre.length}. Ср. оборот 20д (кеш 24ч) + доходности…`);
      await mapPool(pre, 3, async (row, idx) => {
        try {
          row.AVG_VOLUME_20D = await getAverageVolume(row.SECID);
        } catch (e) {
          row.AVG_VOLUME_20D = null;
          row._volError = String(e && e.message ? e.message : e);
        }
        if (onProgress) onProgress({ phase: "avgvol", idx, size: pre.length, secid: row.SECID });
        // Не тянем yields для заведомо неликвидных — экономия ISS.
        if (num(row.AVG_VOLUME_20D) != null && row.AVG_VOLUME_20D >= minAvg) {
          try {
            await enrichYields(row);
          } catch (e) {
            row._enrichError = String(e && e.message ? e.message : e);
          }
        }
        return row;
      });

      const passed = [];
      const rejected = [];
      for (const row of pre) {
        const checkRow = { ...row };
        const verdict = passesHardFilters(checkRow, scanOptsBase);
        if (verdict.ok && num(row.AVG_VOLUME_20D) < minAvg) {
          rejected.push({ SECID: row.SECID, reason: `AVG_VOLUME_20D < порога ${minAvg}` });
          continue;
        }
        if (!verdict.ok) {
          rejected.push({ SECID: row.SECID, reason: verdict.reason });
          continue;
        }
        const durY = durationYears(row.DURATION);
        if (durY == null) {
          rejected.push({ SECID: row.SECID, reason: "DURATION null/NaN" });
          continue;
        }
        if (durY > maxDurYears) {
          rejected.push({
            SECID: row.SECID,
            reason: `дюрация ${durY.toFixed(2)} г > макс ${maxDurYears}`,
          });
          continue;
        }
        passed.push(
          toDisplayRow(
            {
              ...row,
              EFFECTIVEYIELD: verdict.ytm != null ? verdict.ytm : row.EFFECTIVEYIELD != null ? row.EFFECTIVEYIELD : row.YIELD,
              ZSPREADBP: verdict.zSpreadBp,
              GSPREADBP: verdict.gSpreadBp != null ? verdict.gSpreadBp : row.GSPREADBP,
              YSPREAD: verdict.ySpread,
              VALTODAY: verdict.valtoday,
              AVG_VOLUME_20D: verdict.avgVolume20d,
            },
            {
              bucket: verdict.issuer.bucket,
              type: verdict.kind === "float" ? "Флоатер" : "Простая",
              typeKey: verdict.kind,
              NOTE: verdict.note || "",
              amortizing: verdict.amortizing,
              grade: verdict.grade,
              spreadWarn: verdict.spreadWarn,
            }
          )
        );
      }

      passed.sort((a, b) => b.EFFECTIVEYIELD - a.EFFECTIVEYIELD);

      const result = {
        ok: true,
        debug: false,
        asOf: new Date().toISOString(),
        elapsedMs: Date.now() - t0,
        universe: universe.length,
        prefiltered: pre.length,
        rejected: rejected.length,
        bonds: passed,
        filteredBonds: passed,
        minAvgVolume20d: minAvg,
        maxDurationYears: maxDurYears,
        ofzOnly,
        universeMode,
        skipYtmBand,
        floatersOnly,
        hideNearOffer,
        ytmMin: ytmRange.min,
        ytmMax: ytmRange.max,
        tenorPreset: preset.id,
        minZSpreadBp,
        maxZSpreadBp,
        requireWhitelist,
        zSpreadStrictGt,
        warning:
          "Рейтинг (AAA/AA/A) — эвристика по белому списку (ISS не отдаёт ACRA/RAEX). Корп. в тенорах: LISTLEVEL 1|2 + объём ≥ 3 млрд ₽; whitelist только в «Строгий». Флоатеры (ПК): без жёсткой полосы YTM. Ликвидность: ср. VALUE ~20д.",
      };
      BA.lastScan = result;
      const ytmLbl = skipYtmBand ? "YTM off" : `YTM ${ytmRange.min}–${ytmRange.max}%`;
      setStatus(
        `Готово: ${passed.length} · ${preset.label} · ${modeLabel} · ${ytmLbl} · оборот ≥ ${(minAvg / 1e9).toFixed(2)} млрд · G≥${minZSpreadBp}б.п.${maxZSpreadBp != null ? `…${maxZSpreadBp}` : ""} · дюр. ≤ ${maxDurYears} г · ${result.elapsedMs} мс`
      );
      renderBondTable(passed);
      renderWarning(result.warning);
      try {
        applyCompareSignalsToUi();
      } catch (e) {}
      return result;
    } catch (err) {
      const msg = String(err && err.message ? err.message : err);
      setStatus(`Ошибка сканера: ${msg}`);
      console.error("[BondAgent.scanBonds]", err);
      BA.lastScan = { ok: false, error: msg, bonds: [], filteredBonds: [], debug: false };
      renderBondTable([]);
      throw err;
    } finally {
      BA.scanning = false;
    }
  }

  function filteredBondList() {
    const scan = BA.lastScan;
    if (!scan || !scan.ok) return null;
    if (scan.debug) return [];
    if (Array.isArray(scan.filteredBonds)) return scan.filteredBonds;
    if (Array.isArray(scan.bonds)) return scan.bonds;
    return null;
  }

  function bestBondRow(bonds) {
    const list = bonds || filteredBondList() || [];
    let best = null;
    for (const b of list) {
      const y = num(b.EFFECTIVEYIELD);
      if (y == null) continue;
      if (!best || y > num(best.EFFECTIVEYIELD)) best = b;
    }
    return best;
  }

  function bestBondYtm(bonds) {
    const b = bestBondRow(bonds);
    return b ? num(b.EFFECTIVEYIELD) : null;
  }

  /** Лучший сигнал «Купить» из сканера акций (вкладка Larry Williams). */
  function bestBuyStockSignal() {
    const lw = global.LarryWilliams;
    const map = lw && lw.scanResults ? lw.scanResults : null;
    if (!map) return null;
    let best = null;
    Object.keys(map).forEach((ticker) => {
      const sig = map[ticker];
      if (!sig || sig.tone !== "buy") return;
      const pot = num(sig.potentialPct);
      const row = {
        ticker: ticker || sig.ticker || "",
        potentialPct: pot,
        mfi: num(sig.mfi),
        label: sig.label,
        detail: sig.detail,
      };
      if (
        !best ||
        (row.potentialPct != null && (best.potentialPct == null || row.potentialPct > best.potentialPct)) ||
        (row.potentialPct == null && best.potentialPct == null && (row.mfi == null || (best.mfi != null && row.mfi < best.mfi)))
      ) {
        best = row;
      }
    });
    return best;
  }

  /**
   * Сравнение лучшего «Купить» по акциям с лучшей YTM облигаций.
   * edge = потенциал акции (%) − YTM ОФЗ (%).
   * edge < 5 → риск акции не оправдан; edge > 10 → акция интереснее по потенциалу.
   */
  function compareSignals(stockSignal, bondRow) {
    const stock = stockSignal || bestBuyStockSignal();
    const bond = bondRow || bestBondRow();
    const filtered = filteredBondList();

    if (!stock) {
      return { active: false, mode: "none", hint: "", empty: false };
    }

    if (filtered && filtered.length === 0) {
      return {
        active: true,
        mode: "empty",
        empty: true,
        hint: "Нет подходящих облигаций для сравнения (фильтры не пройдены)",
        stock,
        bond: null,
        edge: null,
      };
    }

    if (!bond) {
      return { active: false, mode: "none", hint: "", empty: false, stock };
    }

    const stockPot = num(stock.potentialPct);
    const bondYtm = num(bond.EFFECTIVEYIELD);
    if (stockPot == null || bondYtm == null) {
      // Fallback к простому двойному сигналу без численного потенциала.
      if (bondYtm != null && bondYtm > 15) {
        return {
          active: true,
          mode: "basic",
          empty: false,
          stock,
          bond,
          edge: null,
          hint: `Сравните: акция дает потенциал роста, но ОФЗ с YTM ${bondYtm.toFixed(1)}% — безрисковая альтернатива`,
        };
      }
      return { active: false, mode: "none", hint: "", empty: false, stock, bond };
    }

    const edge = stockPot - bondYtm;
    let mode = "balanced";
    let hint = `Сопоставимо: потенциал ${stock.ticker || "акции"} +${stockPot.toFixed(1)}% vs ОФЗ ${bondYtm.toFixed(1)}% (Δ ${edge >= 0 ? "+" : ""}${edge.toFixed(1)} п.п.)`;
    if (edge < 5) {
      mode = "bond_better";
      hint = "Риск акции не оправдан: ОФЗ дает почти столько же, но без риска";
    } else if (edge > 10) {
      mode = "stock_better";
      hint = "Акция интереснее ОФЗ по потенциалу, но требует мониторинга";
    }

    return {
      active: true,
      mode,
      empty: false,
      hint,
      stock,
      bond,
      edge,
      stockPotentialPct: stockPot,
      bondYTM: bondYtm,
    };
  }

  /**
   * Двойной сигнал (совместимость): акция «Купить» vs YTM облигации.
   * Делегирует в compareSignals() при наличии сканов.
   */
  function checkDoubleSignal(bondYTM, stockSignal) {
    const sig = String(stockSignal || "").toLowerCase();
    const isBuy =
      sig === "buy" ||
      sig === "купить" ||
      sig.includes("покуп") ||
      sig === "🟢";

    if (!isBuy && !bestBuyStockSignal()) {
      return { active: false, hint: "", empty: false };
    }

    const cmp = compareSignals(
      isBuy ? bestBuyStockSignal() || { potentialPct: null, ticker: "", tone: "buy" } : bestBuyStockSignal(),
      bondYTM != null ? { EFFECTIVEYIELD: bondYTM } : bestBondRow()
    );
    return {
      active: cmp.active,
      empty: !!cmp.empty,
      hint: cmp.hint,
      bondYTM: cmp.bondYTM != null ? cmp.bondYTM : num(bondYTM),
      mode: cmp.mode,
      edge: cmp.edge,
    };
  }

  function applyCompareSignalsToUi() {
    const el = document.getElementById("baDoubleSignal");
    if (!el) return;
    const cmp = compareSignals();
    if (!cmp.active) {
      el.hidden = true;
      el.textContent = "";
      el.classList.toggle("ba-double--empty", false);
      el.classList.toggle("ba-double--bond", false);
      el.classList.toggle("ba-double--stock", false);
      return;
    }
    el.hidden = false;
    el.textContent = cmp.hint;
    el.classList.toggle("ba-double--empty", cmp.mode === "empty");
    el.classList.toggle("ba-double--bond", cmp.mode === "bond_better");
    el.classList.toggle("ba-double--stock", cmp.mode === "stock_better");
  }

  function applyDoubleSignalToUi(stockSignal) {
    // Предпочитаем полный compareSignals (лучший Buy + лучшая YTM).
    if (bestBuyStockSignal() || (stockSignal && /куп|buy/i.test(String(stockSignal)))) {
      applyCompareSignalsToUi();
      return;
    }
    const el = document.getElementById("baDoubleSignal");
    if (!el) return;
    const ytm = bestBondYtm();
    const ds = checkDoubleSignal(ytm, stockSignal);
    if (!ds.active) {
      el.hidden = true;
      el.textContent = "";
      el.classList.toggle("ba-double--empty", false);
      return;
    }
    el.hidden = false;
    el.textContent = ds.hint;
    el.classList.toggle("ba-double--empty", !!ds.empty);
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

  /** DURATION ISS → годы. Значения > 40 считаем днями. */
  function durationYears(duration) {
    const d = num(duration);
    if (d == null || !Number.isFinite(d) || d < 0) return null;
    if (d > 40) return d / 365.25;
    return d;
  }

  function getMaxDurationYears() {
    if (typeof document === "undefined") return DEFAULT_MAX_DURATION_YEARS;
    const el = document.getElementById("baMaxDuration");
    const v = el ? num(el.value) : null;
    if (v == null || !(v > 0)) return DEFAULT_MAX_DURATION_YEARS;
    return v;
  }

  function fmtDur(v) {
    const y = durationYears(v);
    if (y == null) return "—";
    return y.toFixed(2) + " г";
  }

  /**
   * G-спред из ISS приходит в базисных пунктах (ZSPREADBP=300 → 3.00%).
   * Никогда не печатаем «300.00%».
   */
  function fmtGSpreadPct(v) {
    const n = num(v);
    if (n == null) return "—";
    return (n / 100).toFixed(2) + "%";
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

  function renderBondTable(bonds, opts) {
    const body = document.getElementById("baBondBody");
    const empty = document.getElementById("baBondEmpty");
    const wrap = document.getElementById("baBondTable");
    if (!body) return;
    const rows = Array.isArray(bonds) ? bonds : [];
    const debug = !!(opts && opts.debug);
    if (wrap) wrap.classList.toggle("ba-table--debug", debug);
    if (!rows.length) {
      body.innerHTML = "";
      if (empty) {
        empty.hidden = false;
        empty.textContent = debug
          ? "DEBUG: ISS не вернул строк с YTM/оборотом."
          : "Нет бумаг после фильтров (YTM / G-спред / оборот / дюрация / ОФЗ или корп. LISTLEVEL+объём). Попробуйте пресет «Короткие ≤2г».";
      }
      return;
    }
    if (empty) empty.hidden = true;
    body.innerHTML = rows
      .map((b) => {
        const typeCls =
          b.typeKey === "float" ? "ba-type--float" : b.typeKey === "fixed" ? "ba-type--fixed" : "ba-type--other";
        const note = b.NOTE || "";
        const grade = b.grade || gradeFromBucket(b.bucket);
        const gradeCls = `ba-grade ba-grade--${escapeHtml(grade.key || "bbb")}`;
        const warn = b.spreadWarn
          ? `<span class="ba-spread-warn" title="${escapeHtml(b.spreadWarn.detail || "")}">${escapeHtml(b.spreadWarn.label || "⚠ Спред")}</span>`
          : "";
        return (
          `<tr data-secid="${escapeHtml(b.SECID)}">` +
          `<td class="mono">${escapeHtml(b.SECID)}</td>` +
          `<td>${escapeHtml(b.SHORTNAME)}${warn}</td>` +
          `<td><span class="${gradeCls}">${escapeHtml(grade.label || "—")}</span></td>` +
          `<td><span class="ba-type ${typeCls}">${escapeHtml(b.type)}</span></td>` +
          `<td class="num">${fmtYtm(b.EFFECTIVEYIELD)}</td>` +
          `<td class="num">${fmtDur(b.DURATION)}</td>` +
          `<td class="num">${fmtGSpreadPct(b.GSPREADBP != null ? b.GSPREADBP : b.ZSPREADBP)}${b.zSpreadApprox ? "*" : ""}</td>` +
          `<td class="num">${b.YSPREAD == null ? "—" : fmtGSpreadPct(b.YSPREAD)}</td>` +
          `<td class="num">${fmtBln(b.VALTODAY_BLN)}</td>` +
          `<td class="num">${fmtBln(b.AVG_VOLUME_20D_BLN)}</td>` +
          `<td class="num">${b.LISTLEVEL == null ? "—" : escapeHtml(String(b.LISTLEVEL))}</td>` +
          `<td class="num">${fmtBln(b.ISSUE_OUTSTANDING_BLN)}</td>` +
          `<td class="ba-note${note ? " ba-note--warn" : ""}">${escapeHtml(note)}</td>` +
          `</tr>`
        );
      })
      .join("");
    markActiveBondRow();
  }

  const BOND_CHART_BOARDS = ["TQOB", "TQCB", "TQOD", "TQOE", "TQIR"];
  let bondChartRange = "1y";
  let bondChartBond = null;
  let bondChartToken = 0;
  let bondPriceChart = null;
  let bondYieldChart = null;
  let bondPriceSeries = null;
  let bondPriceKind = "";
  let bondYieldSeries = null;
  let bondCbdPriceLine = null;
  let bondChartSyncing = false;

  function pageCurvePoints() {
    try {
      const data =
        (typeof DATA !== "undefined" && DATA) ||
        (typeof global !== "undefined" && global.DATA) ||
        null;
      const pts = data && data.curve && Array.isArray(data.curve.points) ? data.curve.points : [];
      const macro =
        data && data.macroRadar && data.macroRadar.curve && Array.isArray(data.macroRadar.curve.latest)
          ? data.macroRadar.curve.latest
          : [];
      const fromMacro = macro
        .map((p) => ({
          years: num(p.years != null ? p.years : p.tenor_years),
          ytm: num(p.ytm != null ? p.ytm : p.value),
        }))
        .filter((p) => p.years != null && p.ytm != null);
      const fromCurve = pts
        .map((p) => ({ years: num(p.years), ytm: num(p.ytm) }))
        .filter((p) => p.years != null && p.ytm != null);
      return (fromCurve.length ? fromCurve : fromMacro).sort((a, b) => a.years - b.years);
    } catch (e) {
      return [];
    }
  }

  /** Линейная интерполяция КБД ОФЗ по дюрации (лет). */
  function ofzYieldAtDuration(years) {
    const y = num(years);
    if (y == null || !(y >= 0)) return null;
    const pts = pageCurvePoints();
    if (!pts.length) return null;
    if (y <= pts[0].years) return pts[0].ytm;
    if (y >= pts[pts.length - 1].years) return pts[pts.length - 1].ytm;
    for (let i = 1; i < pts.length; i++) {
      const a = pts[i - 1];
      const b = pts[i];
      if (y >= a.years && y <= b.years) {
        const t = (y - a.years) / Math.max(1e-9, b.years - a.years);
        return a.ytm + t * (b.ytm - a.ytm);
      }
    }
    return null;
  }

  function clearCbdPriceLine() {
    if (bondYieldSeries && bondCbdPriceLine && typeof bondYieldSeries.removePriceLine === "function") {
      try {
        bondYieldSeries.removePriceLine(bondCbdPriceLine);
      } catch (e) {}
    }
    bondCbdPriceLine = null;
  }

  function applyCbdPriceLine(bond) {
    clearCbdPriceLine();
    if (!bondYieldSeries || typeof bondYieldSeries.createPriceLine !== "function") return null;
    const years = durationYears(bond && bond.DURATION);
    const ytm = ofzYieldAtDuration(years);
    if (ytm == null || !Number.isFinite(ytm)) return null;
    const title = `КБД ${ytm.toFixed(2)}%`;
    bondCbdPriceLine = bondYieldSeries.createPriceLine({
      price: ytm,
      color: cssColor("--muted", "#5C4F38"),
      lineWidth: 1,
      lineStyle: 2,
      axisLabelVisible: true,
      title,
    });
    return { years, ytm, title };
  }

  function fmtIssDateRu(v) {
    const d = parseIssDate(v);
    if (!d) return "—";
    const dd = String(d.getUTCDate()).padStart(2, "0");
    const mm = String(d.getUTCMonth() + 1).padStart(2, "0");
    return `${dd}.${mm}.${d.getUTCFullYear()}`;
  }

  function couponTypeLabel(bond) {
    if (!bond) return "—";
    if (bond.typeKey === "float" || bond.type === "Флоатер") return "флоатер";
    if (bond.typeKey === "fixed" || bond.type === "Простая") return "фикс";
    return bond.type || "—";
  }

  function nextEventLabel(bond) {
    const offer = parseIssDate(bond && bond.OFFERDATE);
    const mat = parseIssDate(bond && bond.MATDATE);
    if (offer && mat) {
      if (offer.getTime() <= mat.getTime()) return `оферта ${fmtIssDateRu(bond.OFFERDATE)}`;
      return `погашение ${fmtIssDateRu(bond.MATDATE)}`;
    }
    if (offer) return `оферта ${fmtIssDateRu(bond.OFFERDATE)}`;
    if (mat) return `погашение ${fmtIssDateRu(bond.MATDATE)}`;
    return "оферта/погашение —";
  }

  function renderBondChartParams(bond) {
    const el = typeof document !== "undefined" ? document.getElementById("baChartParams") : null;
    if (!el) return;
    if (!bond) {
      el.textContent = "";
      return;
    }
    const face = num(bond.FACEVALUE) || 1000;
    const couponPct = num(bond.COUPONPERCENT);
    let couponRub = num(bond.COUPONVALUE);
    if (couponRub == null && couponPct != null) {
      // приближение: % годовых × номинал / частота; без частоты — просто % от номинала / 2
      const period = num(bond.COUPONPERIOD);
      const freq = period && period > 0 ? 365.25 / period : 2;
      couponRub = (couponPct / 100) * face / Math.max(1, freq);
    }
    const rubLbl = couponRub == null ? "—" : `${couponRub.toFixed(2)} ₽`;
    const pctLbl = couponPct == null ? "—" : `${couponPct.toFixed(2)}% год.`;
    const pay = bond.NEXTCOUPON ? fmtIssDateRu(bond.NEXTCOUPON) : "—";
    el.textContent =
      `Купон ${rubLbl} · ${pctLbl} · выплата ${pay} · ${couponTypeLabel(bond)} · ${nextEventLabel(bond)}` +
      (bond.amortizing ? " · Аморт." : "");
  }

  /**
   * Оценка расширения спреда: YIELDCLOSE − КБД(дюрация) сейчас vs ~20 сессий назад.
   */
  function estimateSpreadWiden(bars, bond) {
    const years = durationYears(bond && bond.DURATION);
    const cbd = ofzYieldAtDuration(years);
    if (cbd == null || !bars || bars.length < 5) return null;
    const withY = bars.filter((b) => b.yield != null);
    if (withY.length < 5) return null;
    const last = withY[withY.length - 1];
    const prev = withY[Math.max(0, withY.length - 21)];
    const lastSp = (last.yield - cbd) * 100;
    const prevSp = (prev.yield - cbd) * 100;
    return lastSp - prevSp;
  }

  function chartRangeWindow(id, now) {
    const till = now ? new Date(now.getTime()) : new Date();
    const from = new Date(till.getTime());
    if (id === "6m") from.setUTCMonth(from.getUTCMonth() - 6);
    else if (id === "3y") from.setUTCFullYear(from.getUTCFullYear() - 3);
    else from.setUTCFullYear(from.getUTCFullYear() - 1);
    return { from: isoDateUTC(from), till: isoDateUTC(till) };
  }

  function pickBondDay(rows) {
    let best = null;
    let bestRank = 99;
    let bestValue = -1;
    (rows || []).forEach((row) => {
      const idx = BOND_CHART_BOARDS.indexOf(row && row.BOARDID);
      const rank = idx < 0 ? 50 : idx;
      const value = num(row && row.VALUE) || 0;
      if (!best || rank < bestRank || (rank === bestRank && value > bestValue)) {
        best = row;
        bestRank = rank;
        bestValue = value;
      }
    });
    return best;
  }

  function bondBar(row) {
    if (!row || !row.TRADEDATE) return null;
    const close = num(row.CLOSE);
    const legal = num(row.LEGALCLOSEPRICE);
    const wap = num(row.WAPRICE);
    const px = close != null ? close : legal != null ? legal : wap;
    if (px == null) return null;
    const open = num(row.OPEN);
    const high = num(row.HIGH);
    const low = num(row.LOW);
    const ranged = close != null && open != null && high != null && low != null;
    return {
      time: String(row.TRADEDATE).slice(0, 10),
      open: ranged ? open : px,
      high: ranged ? high : px,
      low: ranged ? low : px,
      close: ranged ? close : px,
      ranged,
      yield: num(row.YIELDCLOSE),
    };
  }

  function bondSeries(rows) {
    const byDate = new Map();
    (rows || []).forEach((row) => {
      const day = String((row && row.TRADEDATE) || "").slice(0, 10);
      if (!day) return;
      const list = byDate.get(day) || [];
      list.push(row);
      byDate.set(day, list);
    });
    const bars = [];
    Array.from(byDate.keys())
      .sort()
      .forEach((day) => {
        const bar = bondBar(pickBondDay(byDate.get(day)));
        if (bar) bars.push(bar);
      });
    return bars;
  }

  function markActiveBondRow() {
    if (typeof document === "undefined") return;
    const secid = bondChartBond && bondChartBond.SECID;
    document.querySelectorAll("#baBondBody tr").forEach((tr) => {
      tr.classList.toggle("ba-row--active", !!secid && tr.getAttribute("data-secid") === secid);
    });
  }

  function setBondChartStatus(text) {
    const el = typeof document !== "undefined" ? document.getElementById("baChartStatus") : null;
    if (el) el.textContent = text || "";
  }

  function bondSpreadNote(bond) {
    const z = !bond || bond.ZSPREADBP == null ? "—" : fmtGSpreadPct(bond.ZSPREADBP);
    const y = !bond || bond.YSPREAD == null ? "—" : fmtGSpreadPct(bond.YSPREAD);
    const star = bond && bond.zSpreadApprox ? "*" : "";
    return `Срез таблицы, не линия: G-спред ${z}${star}, Y-спред ${y}.`;
  }

  function cssColor(name, fallback) {
    if (typeof document === "undefined" || !document.documentElement) return fallback;
    const value = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
    return value || fallback;
  }

  function bondChartOptions(height) {
    if (typeof chartBase === "function") {
      const base = chartBase(height);
      base.handleScroll = { mouseWheel: true, pressedMouseMove: true, horzTouchDrag: true, vertTouchDrag: false };
      base.handleScale = { mouseWheel: true, pinch: true, axisPressedMouseMove: true, axisDoubleClickReset: true };
      return base;
    }
    return {
      height,
      layout: { background: { color: "#FCF8E3" }, textColor: "#1C1915", fontSize: 11 },
      grid: {
        vertLines: { color: "rgba(160,125,58,0.35)" },
        horzLines: { color: "rgba(160,125,58,0.35)" },
      },
      rightPriceScale: { borderColor: "#B89856" },
      timeScale: { borderColor: "#B89856" },
      handleScroll: { mouseWheel: true, pressedMouseMove: true, horzTouchDrag: true, vertTouchDrag: false },
      handleScale: { mouseWheel: true, pinch: true, axisPressedMouseMove: true },
    };
  }

  function bondCandleColors() {
    const up = cssColor("--up", "#1b6b3a");
    const down = cssColor("--down", "#8c2f2f");
    return {
      upColor: up,
      downColor: down,
      borderUpColor: up,
      borderDownColor: down,
      wickUpColor: up,
      wickDownColor: down,
      priceFormat: { type: "price", precision: 3, minMove: 0.001 },
    };
  }

  function bondYieldColor() {
    const theme = typeof document !== "undefined" ? document.documentElement.getAttribute("data-theme") : "";
    return theme === "dark" || theme === "night" ? "#8eb4e8" : "#1f4b99";
  }

  function resizeBondCharts() {
    const priceEl = document.getElementById("baPrice");
    const yieldEl = document.getElementById("baYield");
    if (bondPriceChart && priceEl) bondPriceChart.applyOptions({ width: priceEl.clientWidth || priceEl.offsetWidth });
    if (bondYieldChart && yieldEl) bondYieldChart.applyOptions({ width: yieldEl.clientWidth || yieldEl.offsetWidth });
  }

  function ensureBondCharts() {
    if (bondPriceChart && bondYieldChart) return true;
    if (typeof LightweightCharts === "undefined" || typeof document === "undefined") return false;
    const priceEl = document.getElementById("baPrice");
    const yieldEl = document.getElementById("baYield");
    if (!priceEl || !yieldEl) return false;
    bondPriceChart = LightweightCharts.createChart(priceEl, bondChartOptions(320));
    bondYieldChart = LightweightCharts.createChart(yieldEl, bondChartOptions(150));
    bondPriceSeries = bondPriceChart.addCandlestickSeries(bondCandleColors());
    bondPriceKind = "candle";
    bondYieldSeries = bondYieldChart.addLineSeries({
      color: bondYieldColor(),
      lineWidth: 2,
      priceFormat: { type: "price", precision: 2, minMove: 0.01 },
    });
    bondPriceChart.timeScale().subscribeVisibleTimeRangeChange((range) => {
      if (bondChartSyncing || !range || !bondYieldChart) return;
      bondChartSyncing = true;
      try {
        bondYieldChart.timeScale().setVisibleRange(range);
      } catch (err) {
        bondYieldChart.timeScale().fitContent();
      }
      bondChartSyncing = false;
    });
    if (!ensureBondCharts._resizeWired) {
      ensureBondCharts._resizeWired = true;
      window.addEventListener("resize", resizeBondCharts);
      const themeBtn = document.getElementById("themeToggle");
      if (themeBtn) {
        themeBtn.addEventListener("click", () => {
          if (!bondPriceChart) return;
          bondPriceChart.applyOptions(bondChartOptions(320));
          bondYieldChart.applyOptions(bondChartOptions(150));
          if (bondYieldSeries) bondYieldSeries.applyOptions({ color: bondYieldColor() });
          if (bondPriceKind === "candle" && bondPriceSeries) bondPriceSeries.applyOptions(bondCandleColors());
        });
      }
    }
    return true;
  }

  function paintBondSeries(bars, bond) {
    const panel = typeof document !== "undefined" ? document.getElementById("baChart") : null;
    if (panel) panel.hidden = false;
    if (bond) {
      bondChartBond = bond;
      markActiveBondRow();
      const title = document.getElementById("baChartTitle");
      const note = document.getElementById("baChartNote");
      if (title) title.textContent = `${bond.SECID || ""}${bond.SHORTNAME ? " · " + bond.SHORTNAME : ""}`;
      renderBondChartParams(bond);
      if (note) note.textContent = bondSpreadNote(bond);
    }
    if (!ensureBondCharts()) {
      setBondChartStatus("Библиотека графика не загрузилась.");
      return;
    }
    resizeBondCharts();
    const list = bars || [];
    const ranged = list.length > 0 && list.every((bar) => bar.ranged);
    const kind = ranged ? "candle" : "line";
    if (kind !== bondPriceKind) {
      bondPriceChart.removeSeries(bondPriceSeries);
      bondPriceSeries = kind === "candle"
        ? bondPriceChart.addCandlestickSeries(bondCandleColors())
        : bondPriceChart.addLineSeries({
            color: cssColor("--ink", "#1C1915"),
            lineWidth: 2,
            priceFormat: { type: "price", precision: 3, minMove: 0.001 },
          });
      bondPriceKind = kind;
    }
    if (kind === "candle") {
      bondPriceSeries.setData(list.map((bar) => ({
        time: bar.time,
        open: bar.open,
        high: bar.high,
        low: bar.low,
        close: bar.close,
      })));
    } else {
      bondPriceSeries.setData(list.map((bar) => ({ time: bar.time, value: bar.close })));
    }
    bondYieldSeries.setData(list.filter((bar) => bar.yield != null).map((bar) => ({
      time: bar.time,
      value: bar.yield,
    })));
    const cbd = bond ? applyCbdPriceLine(bond) : null;
    if (bond && list.length) {
      const widen = estimateSpreadWiden(list, bond);
      if (widen != null) bond.SPREAD_WIDEN_BP = widen;
      bond.spreadWarn = spreadWarnInfo(bond);
    }
    if (list.length) {
      bondPriceChart.timeScale().fitContent();
      const last = list[list.length - 1];
      const yld = last.yield == null ? "—" : `${last.yield.toFixed(2)}%`;
      const cbdLbl = cbd && cbd.ytm != null ? `, КБД ${cbd.ytm.toFixed(2)}%` : "";
      setBondChartStatus(
        `Последняя сессия ${last.time}: цена ${last.close.toFixed(3)}% номинала, доходность ${yld}${cbdLbl}.`
      );
    } else {
      setBondChartStatus("В истории ISS нет закрытий за это окно.");
    }
    requestAnimationFrame(resizeBondCharts);
  }

  async function fetchBondHistory(secid, from, till) {
    const rows = [];
    let start = 0;
    for (;;) {
      const q =
        `/history/engines/stock/markets/bonds/securities/${encodeURIComponent(secid)}.json` +
        `?from=${from}&till=${till}&iss.meta=off&iss.only=history,history.cursor` +
        `&history.columns=TRADEDATE,BOARDID,OPEN,HIGH,LOW,CLOSE,LEGALCLOSEPRICE,WAPRICE,YIELDCLOSE,VALUE` +
        `&start=${start}`;
      const raw = await issFetch(q);
      const page = rowsToObjects(raw.history);
      if (!page.length) break;
      rows.push.apply(rows, page);
      const cursor = rowsToObjects(raw["history.cursor"])[0];
      const total = cursor ? num(cursor.TOTAL) : null;
      start += page.length;
      if (page.length < 100) break;
      if (total != null && start >= total) break;
      if (start > 20000) break;
      await sleep(200);
    }
    return rows;
  }

  async function enrichBondCouponDetails(bond) {
    if (!bond || !bond.SECID) return bond;
    if (bond.COUPONPERCENT != null && bond.NEXTCOUPON && bond.COUPONVALUE != null && bond.amortizing != null) {
      return bond;
    }
    try {
      const q =
        `/securities/${encodeURIComponent(bond.SECID)}.json` +
        `?iss.meta=off&iss.only=description,bonds`;
      const raw = await issFetch(q);
      const desc = rowsToObjects(raw.description);
      const byName = {};
      desc.forEach((r) => {
        if (r && r.name) byName[String(r.name).toUpperCase()] = r.value;
      });
      const pick = (...keys) => {
        for (const k of keys) {
          if (byName[k] != null && byName[k] !== "") return byName[k];
        }
        return null;
      };
      if (bond.COUPONPERCENT == null) bond.COUPONPERCENT = num(pick("COUPONPERCENT", "COUPONPERCENTAGE"));
      if (bond.COUPONVALUE == null) bond.COUPONVALUE = num(pick("COUPONVALUE", "COUPONVALUEP"));
      if (!bond.NEXTCOUPON) bond.NEXTCOUPON = pick("NEXTCOUPON", "COUPONDATE") || bond.NEXTCOUPON;
      if (!bond.OFFERDATE) bond.OFFERDATE = pick("OFFERDATE") || bond.OFFERDATE;
      if (!bond.MATDATE) bond.MATDATE = pick("MATDATE") || bond.MATDATE;
      if (bond.FACEVALUE == null) bond.FACEVALUE = num(pick("FACEVALUE"));
      const amortFlag = pick("AMORTIZATIONFLAG", "ISAMORTIZED");
      if (amortFlag != null) {
        const s = String(amortFlag).toLowerCase();
        bond.amortizing = s === "1" || s === "true" || s === "y" || s === "yes";
      } else if (bond.amortizing == null) {
        bond.amortizing = looksAmortizing(bond);
      }
    } catch (e) {
      if (bond.amortizing == null) bond.amortizing = looksAmortizing(bond);
    }
    return bond;
  }

  async function showBondChart(bond) {
    if (!bond || !bond.SECID) return;
    const token = ++bondChartToken;
    bondChartBond = bond;
    markActiveBondRow();
    const panel = document.getElementById("baChart");
    if (panel) panel.hidden = false;
    const title = document.getElementById("baChartTitle");
    const note = document.getElementById("baChartNote");
    if (title) title.textContent = `${bond.SECID}${bond.SHORTNAME ? " · " + bond.SHORTNAME : ""}`;
    renderBondChartParams(bond);
    if (note) note.textContent = bondSpreadNote(bond);
    document.querySelectorAll("#baChartRanges button").forEach((btn) => {
      btn.classList.toggle("active", btn.getAttribute("data-ba-range") === bondChartRange);
    });
    const windowRange = chartRangeWindow(bondChartRange);
    setBondChartStatus(`История ISS ${windowRange.from} — ${windowRange.till}…`);
    try {
      await enrichBondCouponDetails(bond);
      if (token !== bondChartToken) return;
      renderBondChartParams(bond);
      const rows = await fetchBondHistory(bond.SECID, windowRange.from, windowRange.till);
      if (token !== bondChartToken) return;
      paintBondSeries(bondSeries(rows), bond);
      if (note) {
        const warn = bond.spreadWarn;
        note.textContent =
          bondSpreadNote(bond) + (warn ? ` ${warn.label}${warn.detail ? " · " + warn.detail : ""}` : "");
      }
    } catch (err) {
      if (token !== bondChartToken) return;
      setBondChartStatus(err && err.message ? err.message : "Не удалось прочитать историю ISS.");
    }
  }

  function wireBondChart() {
    if (typeof document === "undefined") return;
    const body = document.getElementById("baBondBody");
    if (body && !body._baChartWired) {
      body._baChartWired = true;
      body.addEventListener("click", (event) => {
        const tr = event.target && event.target.closest ? event.target.closest("tr") : null;
        if (!tr) return;
        const secid = tr.getAttribute("data-secid");
        if (!secid) return;
        const scan = BA.lastScan;
        const pool = scan ? (scan.debug ? scan.bonds : scan.bonds) : [];
        const bond = (pool || []).find((row) => row.SECID === secid) || { SECID: secid };
        showBondChart(bond);
      });
    }
    const ranges = document.getElementById("baChartRanges");
    if (ranges && !ranges._baChartWired) {
      ranges._baChartWired = true;
      ranges.addEventListener("click", (event) => {
        const btn = event.target && event.target.closest ? event.target.closest("button") : null;
        const id = btn && btn.getAttribute("data-ba-range");
        if (!id || !bondChartBond) return;
        bondChartRange = id;
        showBondChart(bondChartBond);
      });
    }
  }

  function markTenorButtons(activeId) {
    if (typeof document === "undefined") return;
    document.querySelectorAll("[data-ba-tenor]").forEach((btn) => {
      btn.classList.toggle("active", btn.getAttribute("data-ba-tenor") === activeId);
    });
  }

  function markUniverseModeButtons(mode) {
    if (typeof document === "undefined") return;
    const m = mode || BA.universeMode || "ofz";
    document.querySelectorAll("#baUniverseMode button[data-ba-mode]").forEach((btn) => {
      btn.classList.toggle("active", btn.getAttribute("data-ba-mode") === m);
    });
  }

  function setUniverseMode(mode, runScan) {
    const next = mode === "all" || mode === "corp" || mode === "ofz" ? mode : "ofz";
    BA.universeMode = next;
    markUniverseModeButtons(next);
    if (runScan !== false && BA.lastScan && BA.lastScan.ok && !BA.scanning) {
      return scanBonds(collectScanOpts());
    }
    return Promise.resolve(null);
  }

  function collectScanOpts(extra) {
    const preset = TENOR_PRESETS[BA.tenorPreset] || TENOR_PRESETS.strict;
    const skipYtmBand = !!preset.skipYtmBand;
    const yr = getYtmRange({ skipYtmBand, ytmMin: preset.ytmMin, ytmMax: preset.ytmMax });
    const universeMode = preset.universeMode || BA.universeMode || getUniverseMode();
    return Object.assign(
      {
        debug: BA.debugMode,
        tenorPreset: preset.id,
        maxDurationYears: getMaxDurationYears(),
        universeMode,
        ofzOnly: universeMode === "ofz",
        skipYtmBand,
        floatersOnly: !!preset.floatersOnly,
        hideNearOffer: hideNearOfferEnabled(),
        ytmMin: yr.min,
        ytmMax: yr.max,
        minAvgVolume20d: preset.minAvgVolume20d,
        minZSpreadBp: preset.minZSpreadBp,
        maxZSpreadBp: preset.maxZSpreadBp,
        zSpreadStrictGt: preset.zSpreadStrictGt,
        requireWhitelist: !!preset.requireWhitelist,
      },
      extra || {}
    );
  }

  /** Кнопки коротких/средних теноров: ставят дюрацию, YTM и мягкие пороги. */
  function applyTenorPreset(id, runScan) {
    const preset = TENOR_PRESETS[id] || TENOR_PRESETS.strict;
    BA.tenorPreset = preset.id;
    markTenorButtons(preset.id);
    if (preset.universeMode) {
      BA.universeMode = preset.universeMode;
      markUniverseModeButtons(BA.universeMode);
    }
    if (typeof document !== "undefined") {
      const dur = document.getElementById("baMaxDuration");
      const yMin = document.getElementById("baYtmMin");
      const yMax = document.getElementById("baYtmMax");
      if (dur) dur.value = String(preset.maxDurationYears);
      if (preset.skipYtmBand) {
        if (yMin) yMin.value = "";
        if (yMax) yMax.value = "";
      } else {
        if (yMin && preset.ytmMin != null) yMin.value = String(preset.ytmMin);
        if (yMax && preset.ytmMax != null) yMax.value = String(preset.ytmMax);
      }
    }
    if (runScan !== false) {
      return scanBonds(collectScanOpts());
    }
    return Promise.resolve(null);
  }

  function wireUi() {
    const btn = typeof document !== "undefined" ? document.getElementById("baScanBtn") : null;
    if (btn && typeof btn.addEventListener === "function" && !btn._baWired) {
      btn._baWired = true;
      btn.addEventListener("click", () => {
        const debugEl = document.getElementById("baDebugAll");
        BA.debugMode = !!(debugEl && debugEl.checked);
        scanBonds(collectScanOpts()).catch(() => {});
      });
    }
    const dbg = typeof document !== "undefined" ? document.getElementById("baDebugAll") : null;
    if (dbg && typeof dbg.addEventListener === "function" && !dbg._baWired) {
      dbg._baWired = true;
      dbg.addEventListener("change", () => {
        BA.debugMode = !!dbg.checked;
      });
    }
    function rescanIfNeeded() {
      if (BA.lastScan && BA.lastScan.ok && !BA.scanning) {
        scanBonds(collectScanOpts()).catch(() => {});
      }
    }
    if (typeof document !== "undefined") {
      document.querySelectorAll("[data-ba-tenor]").forEach((el) => {
        if (el._baWired) return;
        el._baWired = true;
        el.addEventListener("click", () => {
          const id = el.getAttribute("data-ba-tenor");
          applyTenorPreset(id, true).catch(() => {});
        });
      });
      markTenorButtons(BA.tenorPreset || "strict");
    }
    if (typeof document !== "undefined") {
      const modeHost = document.getElementById("baUniverseMode");
      if (modeHost && !modeHost._baWired) {
        modeHost._baWired = true;
        markUniverseModeButtons(BA.universeMode || "ofz");
        modeHost.addEventListener("click", (event) => {
          const btn = event.target && event.target.closest ? event.target.closest("button[data-ba-mode]") : null;
          if (!btn) return;
          setUniverseMode(btn.getAttribute("data-ba-mode"), true).catch(() => {});
        });
      }
      const hideOffer = document.getElementById("baHideNearOffer");
      if (hideOffer && !hideOffer._baWired) {
        hideOffer._baWired = true;
        hideOffer.addEventListener("change", rescanIfNeeded);
      }
    }
    const dur = typeof document !== "undefined" ? document.getElementById("baMaxDuration") : null;
    if (dur && typeof dur.addEventListener === "function" && !dur._baWired) {
      dur._baWired = true;
      if (dur.value === "" || dur.value == null) dur.value = String(DEFAULT_MAX_DURATION_YEARS);
      dur.addEventListener("change", rescanIfNeeded);
    }
    ["baYtmMin", "baYtmMax"].forEach((id) => {
      const el = typeof document !== "undefined" ? document.getElementById(id) : null;
      if (el && typeof el.addEventListener === "function" && !el._baWired) {
        el._baWired = true;
        if (id === "baYtmMin" && (el.value === "" || el.value == null)) el.value = String(YTM_MIN);
        if (id === "baYtmMax" && (el.value === "" || el.value == null)) el.value = String(YTM_MAX);
        el.addEventListener("change", rescanIfNeeded);
      }
    });
    renderWarning(
      "Рейтинг (AAA/AA/A) определяется эвристически через белый список, так как MOEX ISS API не отдаёт рейтинги бесплатно. Для точного рейтинга нужна подписка ЦКИ (/iss/cci/rating/)."
    );
    wireBondChart();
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

    assert("ofz_su", issuerAllowed({ SECID: "SU26218RMFS6", SHORTNAME: "ОФЗ 26218" }, { ofzOnly: true }).ok);
    assert(
      "sber_blocked_ofz_only",
      !issuerAllowed({ SECID: "RU000A0JX0J0", SHORTNAME: "Сбербанк 001P" }, { ofzOnly: true }).ok
    );
    assert(
      "sber_white",
      issuerAllowed({ SECID: "RU000A0JX0J0", SHORTNAME: "Сбербанк 001P" }, { ofzOnly: false }).ok
    );
    assert("aeroflot_a", issuerAllowed({ SECID: "RU000A0JX0J1", SHORTNAME: "Аэрофлот 001P" }, { ofzOnly: false }).ok);
    assert("sibur_white", issuerAllowed({ SECID: "RU000A0SIB", SHORTNAME: "СибурХолдинг 001P" }, { ofzOnly: false }).ok);
    assert(
      "metalloinvest_white",
      issuerAllowed({ SECID: "RU000A0MET", SHORTNAME: "Металлоинвест БО" }, { ofzOnly: false }).ok
    );
    assert("eurochem_white", issuerAllowed({ SECID: "RU000A0EUR", SHORTNAME: "ЕвроХим 002P" }, { ofzOnly: false }).ok);
    assert("polymetal_white", issuerAllowed({ SECID: "RU000A0POL", SHORTNAME: "Полиметалл 001P" }, { ofzOnly: false }).ok);
    assert(
      "junk_ok_without_whitelist",
      issuerAllowed({ SECID: "RU000A0JUNK", SHORTNAME: "ООО Ромашка" }, { ofzOnly: false, requireWhitelist: false }).ok
    );
    assert(
      "junk_reject_strict_whitelist",
      !issuerAllowed({ SECID: "RU000A0JUNK", SHORTNAME: "ООО Ромашка" }, { ofzOnly: false, requireWhitelist: true }).ok
    );
    assert("tenor_no_whitelist", TENOR_PRESETS.short2.requireWhitelist === false);
    assert("strict_requires_whitelist", TENOR_PRESETS.strict.requireWhitelist === true);
    assert("soft_avg_vol_10m", TENOR_PRESETS.short2.minAvgVolume20d === 10_000_000);
    assert("strict_avg_vol_30m", TENOR_PRESETS.strict.minAvgVolume20d === 30_000_000);
    assert("ytm_max_default_24", YTM_MAX === 24);
    assert("soft_max_gspread_550", TENOR_PRESETS.mid5.maxZSpreadBp === 550);
    assert("strict_max_gspread_350", TENOR_PRESETS.strict.maxZSpreadBp === 350);
    assert("gspread_fmt_bp", fmtGSpreadPct(300) === "3.00%", fmtGSpreadPct(300));
    assert("gspread_fmt_neg", fmtGSpreadPct(-27) === "-0.27%", fmtGSpreadPct(-27));

    const good = passesHardFilters({
      SECID: "SU26249RMFS1",
      SHORTNAME: "ОФЗ 26249",
      NAME: "ОФЗ-ПД",
      COUPONPERIOD: 182,
      EFFECTIVEYIELD: 16.2,
      ZSPREADBP: 12,
      YSPREAD: null,
      VALTODAY: 0.5e9,
      AVG_VOLUME_20D: 1.2e9,
    });
    assert("pass_ofz_liquid", good.ok, good.reason || good.kind);

    const badZ = passesHardFilters({
      SECID: "SU26218RMFS6",
      SHORTNAME: "ОФЗ 26218",
      COUPONPERIOD: 182,
      EFFECTIVEYIELD: 16.0,
      ZSPREADBP: -30,
      AVG_VOLUME_20D: 2e9,
    });
    assert("reject_neg_zspread", !badZ.ok, badZ.reason);

    const badNull = passesHardFilters({
      SECID: "SU26218RMFS6",
      SHORTNAME: "ОФЗ 26218",
      COUPONPERIOD: 182,
      EFFECTIVEYIELD: null,
      ZSPREADBP: 10,
      AVG_VOLUME_20D: 2e9,
    });
    assert("reject_null_ytm", !badNull.ok, badNull.reason);

    const badVol = passesHardFilters({
      SECID: "SU26218RMFS6",
      SHORTNAME: "ОФЗ 26218",
      COUPONPERIOD: 182,
      EFFECTIVEYIELD: 16.0,
      ZSPREADBP: 10,
      AVG_VOLUME_20D: 5_000_000,
    });
    assert("reject_low_avg_vol", !badVol.ok, badVol.reason);

    const softCorp = passesHardFilters(
      {
        SECID: "RU000A0JUNK",
        SHORTNAME: "ООО Ромашка 001P",
        COUPONPERIOD: 182,
        EFFECTIVEYIELD: 18.0,
        ZSPREADBP: 80,
        GSPREADBP: 90,
        AVG_VOLUME_20D: 12_000_000,
        FACEVALUE: 1000,
        ISSUESIZEPLACED: 5_000_000,
        LISTLEVEL: 1,
      },
      {
        universeMode: "corp",
        ofzOnly: false,
        requireWhitelist: false,
        ytmMin: 12,
        ytmMax: 24,
        minAvgVolume20d: 10_000_000,
        minZSpreadBp: -50,
        maxZSpreadBp: 550,
        zSpreadStrictGt: false,
      }
    );
    assert("corp_without_whitelist_ok", softCorp.ok, softCorp.reason);

    const highSpread = passesHardFilters(
      {
        SECID: "RU000A0JX0J0",
        SHORTNAME: "Сбербанк 001P",
        COUPONPERIOD: 182,
        EFFECTIVEYIELD: 18.0,
        ZSPREADBP: 400,
        GSPREADBP: 600,
        AVG_VOLUME_20D: 50_000_000,
        FACEVALUE: 1000,
        ISSUESIZEPLACED: 5_000_000,
        LISTLEVEL: 1,
      },
      {
        universeMode: "corp",
        ofzOnly: false,
        requireWhitelist: false,
        ytmMin: 12,
        ytmMax: 24,
        minAvgVolume20d: 10_000_000,
        minZSpreadBp: -50,
        maxZSpreadBp: 550,
        zSpreadStrictGt: false,
      }
    );
    assert("corp_gspread_cap_550", !highSpread.ok, highSpread.reason);

    const ds = checkDoubleSignal(16.5, "Купить");
    // Without a completed empty scan, classic compare hint when YTM>15.
    assert("double_signal_buy", ds.active && ds.hint.includes("16.5%"), ds.hint);
    const ds2 = checkDoubleSignal(16.5, "sell");
    assert("double_signal_no_sell", !ds2.active);

    BA.lastScan = { ok: true, debug: false, bonds: [], filteredBonds: [] };
    const dsEmpty = checkDoubleSignal(null, "Купить");
    assert(
      "double_signal_empty_filters",
      dsEmpty.active && dsEmpty.empty && dsEmpty.hint.includes("фильтры не пройдены"),
      dsEmpty.hint
    );

    assert("duration_years_days", Math.abs(durationYears(1095) - 3) < 0.02, String(durationYears(1095)));
    assert("duration_years_short", durationYears(5) === 5, String(durationYears(5)));
    const yr = getYtmRange({ ytmMin: 12, ytmMax: 18 });
    assert("ytm_range_manual", yr.min === 12 && yr.max === 18, JSON.stringify(yr));
    const lowOk = passesHardFilters(
      {
        SECID: "SU26218RMFS6",
        SHORTNAME: "ОФЗ 26218",
        COUPONPERIOD: 182,
        EFFECTIVEYIELD: 13.5,
        ZSPREADBP: 10,
        AVG_VOLUME_20D: 2e9,
      },
      { ofzOnly: true, ytmMin: 12, ytmMax: 20 }
    );
    assert("ytm_manual_allows_13_5", lowOk.ok, lowOk.reason);

    const softZ = passesHardFilters(
      {
        SECID: "SU29020RMFS3",
        SHORTNAME: "ОФЗ 29020",
        COUPONPERIOD: 182,
        EFFECTIVEYIELD: 14.5,
        ZSPREADBP: -20,
        AVG_VOLUME_20D: 0.2e9,
      },
      {
        ofzOnly: true,
        ytmMin: 12,
        ytmMax: 20,
        minAvgVolume20d: 0.15e9,
        minZSpreadBp: -50,
        zSpreadStrictGt: false,
      }
    );
    assert("tenor_soft_allows_neg_z", softZ.ok, softZ.reason);
    assert("tenor_preset_short2", TENOR_PRESETS.short2.maxDurationYears === 2);

    // Корп. фильтры: LISTLEVEL / объём; ОФЗ их не касаются.
    const corpBase = {
      SECID: "RU000A0JX0J0",
      SHORTNAME: "Сбербанк 001P",
      COUPONPERIOD: 182,
      EFFECTIVEYIELD: 16.0,
      ZSPREADBP: 20,
      AVG_VOLUME_20D: 2e9,
      FACEVALUE: 1000,
      ISSUESIZEPLACED: 5_000_000,
      LISTLEVEL: 1,
    };
    const corpOk = passesHardFilters(corpBase, { ofzOnly: false });
    assert("corp_list1_size_ok", corpOk.ok, corpOk.reason);
    const corpL3 = passesHardFilters({ ...corpBase, LISTLEVEL: 3 }, { ofzOnly: false });
    assert("corp_list3_reject", !corpL3.ok && /LISTLEVEL/.test(corpL3.reason || ""), corpL3.reason);
    const corpTiny = passesHardFilters(
      { ...corpBase, ISSUESIZEPLACED: 500_000 },
      { ofzOnly: false }
    );
    assert(
      "corp_small_issue_reject",
      !corpTiny.ok && /объём/.test(corpTiny.reason || ""),
      corpTiny.reason
    );
    const ofzNoList = passesHardFilters(
      {
        SECID: "SU26218RMFS6",
        SHORTNAME: "ОФЗ 26218",
        COUPONPERIOD: 182,
        EFFECTIVEYIELD: 16.0,
        ZSPREADBP: 10,
        AVG_VOLUME_20D: 2e9,
      },
      { ofzOnly: true }
    );
    assert("ofz_skips_corp_listing", ofzNoList.ok, ofzNoList.reason);

    const now = new Date(Date.UTC(2026, 11, 2)); // 2026-12-02
    const noteNear = offerNote({ OFFERDATE: "2027-06-02" }, now);
    assert("offer_note_6m", noteNear === "Оферта через 6 мес", noteNear);
    const noteFar = offerNote({ OFFERDATE: "2028-12-02" }, now);
    assert("offer_note_far_null", noteFar == null, String(noteFar));
    assert(
      "outstanding_rub",
      issueOutstandingRub({ ISSUESIZEPLACED: 3_000_000, FACEVALUE: 1000 }) === 3e9
    );

    // compareSignals: edge = stockPot - bondYtm
    BA.lastScan = {
      ok: true,
      debug: false,
      bonds: [{ SECID: "SU1", SHORTNAME: "ОФЗ", EFFECTIVEYIELD: 17 }],
      filteredBonds: [{ SECID: "SU1", SHORTNAME: "ОФЗ", EFFECTIVEYIELD: 17 }],
    };
    const cmpLow = compareSignals({ ticker: "SBER", potentialPct: 8, tone: "buy" });
    assert(
      "compare_bond_better",
      cmpLow.mode === "bond_better" && cmpLow.hint.includes("Риск акции не оправдан"),
      cmpLow.hint
    );
    const cmpHigh = compareSignals({ ticker: "SBER", potentialPct: 28, tone: "buy" });
    assert(
      "compare_stock_better",
      cmpHigh.mode === "stock_better" && cmpHigh.hint.includes("Акция интереснее ОФЗ"),
      cmpHigh.hint
    );
    BA.lastScan = null;

    const series = bondSeries([
      { TRADEDATE: "2026-11-02", BOARDID: "TQCB", CLOSE: 1, OPEN: 1, HIGH: 1, LOW: 1, YIELDCLOSE: 9, VALUE: 10 },
      { TRADEDATE: "2026-11-02", BOARDID: "TQOB", CLOSE: 80.097, OPEN: 80.298, HIGH: 80.49, LOW: 79.951, YIELDCLOSE: 16.6, VALUE: 5 },
      { TRADEDATE: "2026-11-03", BOARDID: "TQOB", LEGALCLOSEPRICE: 79.966, WAPRICE: 79.952, YIELDCLOSE: 16.64, VALUE: 1 },
    ]);
    assert("bond_prefers_tqob", series[0] && series[0].close === 80.097 && series[0].ranged === true, String(series[0] && series[0].close));
    assert("bond_fallback_close", series[1] && series[1].close === 79.966 && series[1].ranged === false);
    assert("bond_yield", series[0] && series[0].yield === 16.6 && series[1] && series[1].yield === 16.64);
    const win = chartRangeWindow("1y", new Date(Date.UTC(2026, 11, 8)));
    assert("range_1y", win.from === "2025-12-08" && win.till === "2026-12-08", JSON.stringify(win));
    const half = chartRangeWindow("6m", new Date(Date.UTC(2026, 11, 8)));
    assert("range_6m", half.from === "2026-06-08" && half.till === "2026-12-08", JSON.stringify(half));

    const floatSkip = passesHardFilters(
      {
        SECID: "RU000A0FLT1",
        SHORTNAME: "Сбер Флоатер 1",
        COUPONPERIOD: -1,
        EFFECTIVEYIELD: 8.0,
        ZSPREADBP: 10,
        AVG_VOLUME_20D: 0.5e9,
        LISTLEVEL: 1,
        FACEVALUE: 1000,
        ISSUESIZEPLACED: 5_000_000,
      },
      {
        universeMode: "corp",
        ofzOnly: false,
        skipYtmBand: true,
        floatersOnly: true,
        minAvgVolume20d: 0.2e9,
        minZSpreadBp: -50,
        zSpreadStrictGt: false,
      }
    );
    assert("floater_skip_ytm_band", floatSkip.ok, floatSkip.reason);

    const nearOfferHide = passesHardFilters(
      {
        SECID: "SU26218RMFS6",
        SHORTNAME: "ОФЗ 26218",
        COUPONPERIOD: 182,
        EFFECTIVEYIELD: 16.0,
        ZSPREADBP: 10,
        AVG_VOLUME_20D: 2e9,
        OFFERDATE: "2027-03-01",
      },
      { universeMode: "ofz", ofzOnly: true, hideNearOffer: true }
    );
    assert("hide_offer_lt_6m", !nearOfferHide.ok, nearOfferHide.reason);

    const gradeAaa = gradeFromBucket("aaa_aa");
    assert("grade_aaa_label", gradeAaa.label === "AAA/AA", gradeAaa.label);
    const warnHi = spreadWarnInfo({ LISTLEVEL: 1, ZSPREADBP: 850 });
    assert("spread_warn_700", !!(warnHi && warnHi.warn), JSON.stringify(warnHi));

    // Synthetic curve for CBD interp (no page DATA in node tests).
    const prevData = global.DATA;
    global.DATA = {
      curve: {
        points: [
          { years: 1, ytm: 14 },
          { years: 2, ytm: 15 },
          { years: 5, ytm: 16 },
          { years: 10, ytm: 17 },
        ],
      },
    };
    const mid = ofzYieldAtDuration(3.5);
    assert("cbd_interp_3_5", mid != null && Math.abs(mid - 15.5) < 0.05, String(mid));
    global.DATA = prevData;

    assert("amort_token", looksAmortizing({ SHORTNAME: "Выпуск амортиз." }) === true);
    assert("tenor_preset_floater", !!TENOR_PRESETS.floater && TENOR_PRESETS.floater.skipYtmBand === true);

    const passed = results.filter((r) => r.ok).length;
    return { passed, failed: results.length - passed, total: results.length, results };
  }

  BA.scanBonds = scanBonds;
  BA.checkDoubleSignal = checkDoubleSignal;
  BA.compareSignals = compareSignals;
  BA.applyDoubleSignalToUi = applyDoubleSignalToUi;
  BA.applyCompareSignalsToUi = applyCompareSignalsToUi;
  BA.renderBondTable = renderBondTable;
  BA.couponType = couponType;
  BA.issuerAllowed = issuerAllowed;
  BA.passesHardFilters = passesHardFilters;
  BA.passesCorpListingFilters = passesCorpListingFilters;
  BA.issueOutstandingRub = issueOutstandingRub;
  BA.offerNote = offerNote;
  BA.parseIssDate = parseIssDate;
  BA.normalizeValtoday = normalizeValtoday;
  BA.getAverageVolume = getAverageVolume;
  BA.bondSeries = bondSeries;
  BA.pickBondDay = pickBondDay;
  BA.chartRangeWindow = chartRangeWindow;
  BA.paintBondSeries = paintBondSeries;
  BA.showBondChart = showBondChart;
  BA.MIN_CORP_OUTSTANDING_RUB = MIN_CORP_OUTSTANDING_RUB;
  BA.durationYears = durationYears;
  BA.getMaxDurationYears = getMaxDurationYears;
  BA.getOfzOnly = getOfzOnly;
  BA.getUniverseMode = getUniverseMode;
  BA.setUniverseMode = setUniverseMode;
  BA.getYtmRange = getYtmRange;
  BA.applyTenorPreset = applyTenorPreset;
  BA.TENOR_PRESETS = TENOR_PRESETS;
  BA.fmtGSpreadPct = fmtGSpreadPct;
  BA.WHITELIST_AAA_AA = WHITELIST_AAA_AA;
  BA.ofzYieldAtDuration = ofzYieldAtDuration;
  BA.gradeFromBucket = gradeFromBucket;
  BA.spreadWarnInfo = spreadWarnInfo;
  BA.looksAmortizing = looksAmortizing;
  BA.renderBondChartParams = renderBondChartParams;
  BA.runTests = runTests;
  BA.init = init;
  BA.MIN_VALTODAY = MIN_VALTODAY;
  BA.MIN_AVG_VOLUME_20D = MIN_AVG_VOLUME_20D;
  BA.DEFAULT_MAX_DURATION_YEARS = DEFAULT_MAX_DURATION_YEARS;
  BA.YTM_MIN = YTM_MIN;
  BA.YTM_MAX = YTM_MAX;

  global.BondAgent = BA;
  global.scanBonds = scanBonds;
  global.checkDoubleSignal = checkDoubleSignal;
  global.compareSignals = compareSignals;

  if (typeof document !== "undefined") {
    if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
    else init();
  }
})(typeof window !== "undefined" ? window : globalThis);

