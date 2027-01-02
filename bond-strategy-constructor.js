/**
 * Конструктор облигационных стратегий и лестниц (вкладка 15 · Калькуляторы).
 * Данные: BondAgent / DATA.bonds / bondFloatersAaaSnapshot.
 */
(function (global) {
  "use strict";

  const STRATEGIES = {
    ladder: {
      id: "ladder",
      label: "Лестница (Bond Ladder)",
      edu: {
        essence:
          "Капитал делится на равные «ступени» с разными сроками погашения или оферты. Когда первая ступень закрывается, вы реинвестируете выручку в новую дальнюю ступень и сохраняете форму лестницы.",
        when:
          "На рынке РФ — когда важна предсказуемая ликвидность по годам: часть денег всегда возвращается в известные даты, без единого «пика» погашения.",
        pros: "Сглаживание реинвестиционного риска по срокам, понятный план cash-flow.",
        risks: "Доходность «средняя по ступеням»; при резком падении ставки дальние ступени могут быть дороже при продлении.",
      },
    },
    barbell: {
      id: "barbell",
      label: "Штанга (Barbell)",
      edu: {
        essence: "Половина капитала — в короткие защитные бумаги и флоатеры, половина — в длинные ОФЗ-ПД (7–15 лет) под ставку на снижение кривой.",
        when:
          "Когда ключевая ставка на плато или ожидается снижение КБД, но вы не хотите полностью терять защиту от обратного сценария.",
        pros: "Часть портфеля быстро реагирует на ставку (флоатеры), часть — даёт ценовой выигрыш при падении доходностей.",
        risks: "Длинное плечо чувствительно к росту ставки; короткое крыло — более низкая номинальная доходность.",
      },
    },
    bullet: {
      id: "bullet",
      label: "Пуля (Bullet)",
      edu: {
        essence: "Все средства подбираются в выпуски с погашением или офертой в одном целевом году.",
        when: "Цель с конкретной датой: образование, ипотечный платёж, крупная покупка через 1–5 лет.",
        pros: "Простая привязка к календарю, минимум «размазанных» сроков.",
        risks: "Концентрация на одном горизонте; реинвестиционный риск в одну точку времени.",
      },
    },
    coupon: {
      id: "coupon",
      label: "Купонная зарплата",
      edu: {
        essence: "Подбор бумаг с разными месяцами выплат купонов, чтобы денежный поток в течение года был максимально ровным.",
        when: "Нужен ежемесячный (или почти ежемесячный) приток купонов без продажи тела.",
        pros: "Психологически понятный «зарплатный» график, меньше необходимости продавать выпуски.",
        risks: "Доля эмитентов может вырасти; доходность не максимальна, приоритет — расписание.",
      },
    },
    shield: {
      id: "shield",
      label: "Защитный щит (флоатеры)",
      edu: {
        essence: "Портфель из ОФЗ-ПК и корпоративных флоатеров AAA/AA: купон привязан к ключевой ставке / индексу.",
        when: "Сценарий «ставка ЦБ высокая или может вырасти» — защита номинального денежного потока.",
        pros: "Купон подстраивается под денежный рынок; ниже риск падения реальной ставки по купону.",
        risks: "При снижении ключевой ставки купоны сожмутся; корпоративы несут кредитный риск даже при AA.",
      },
    },
  };

  const state = {
    strategy: "ladder",
    amount: 100_000,
    base: "balanced",
    ladderSteps: 4,
    bulletYear: 3,
    taxMode: "none",
    iisLdv: false,
    universe: [],
    universeNote: "",
    building: false,
  };

  function BA() {
    return global.BondAgent;
  }

  function BC() {
    return global.BondCalculators;
  }

  function num(v) {
    const agent = BA();
    if (agent && agent.num) return agent.num(v);
    const n = typeof v === "number" ? v : parseFloat(String(v == null ? "" : v).replace(",", "."));
    return Number.isFinite(n) ? n : null;
  }

  function rub(v) {
    if (v == null || !Number.isFinite(v)) return "—";
    return Math.round(v).toLocaleString("ru-RU") + " ₽";
  }

  function pct(v, d) {
    if (v == null || !Number.isFinite(v)) return "—";
    return v.toFixed(d == null ? 2 : d).replace(".", ",") + "%";
  }

  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, (ch) => ({
      "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
    }[ch]));
  }

  function ratingsList() {
    const data = global.DATA || {};
    if (Array.isArray(data.bondRatings)) return data.bondRatings;
    return [];
  }

  function normGrade(v) {
    const s = String(v || "").toUpperCase().replace(/\s+/g, "");
    if (!s) return "";
    if (s.startsWith("AAA")) return "AAA";
    if (s.startsWith("AA")) return "AA";
    return s.slice(0, 3);
  }

  function matchRatingByText(blob) {
    const b = String(blob || "").toLowerCase();
    for (const r of ratingsList()) {
      const key = String(r.issuer_key || "").toLowerCase();
      const name = String(r.issuer_name || "").toLowerCase();
      if ((key && b.includes(key)) || (name && b.includes(name))) {
        if (normGrade(r.acra) === "AAA" || normGrade(r.acra) === "AA" || normGrade(r.expert_ra) === "AAA" || normGrade(r.expert_ra) === "AA") {
          return r;
        }
      }
    }
    return null;
  }

  function parseDate(s) {
    const agent = BA();
    if (agent && agent.parseIssDate) return agent.parseIssDate(s);
    if (!s) return null;
    const t = String(s).slice(0, 10);
    const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(t);
    if (m) return new Date(Date.UTC(+m[1], +m[2] - 1, +m[3]));
    return null;
  }

  function isOfzSecid(secid) {
    const agent = BA();
    if (agent && agent.isOfzSecid) return agent.isOfzSecid({ SECID: secid });
    return /^SU\d/i.test(String(secid || ""));
  }

  function couponTypeOf(row) {
    const agent = BA();
    if (agent && agent.couponType) return agent.couponType(row);
    const cp = num(row.COUPONPERIOD != null ? row.COUPONPERIOD : row.coupon_period);
    const name = String(row.SHORTNAME || row.shortname || "").toLowerCase();
    if (cp != null && cp < 0) return "float";
    if (name.includes("флоат") || name.includes("floater") || name.includes("пк")) return "float";
    return "fixed";
  }

  function horizonYears(row) {
    const agent = BA();
    let dur = row.DURATION != null ? num(row.DURATION) : num(row.duration_years);
    if (dur != null && dur > 50) dur = dur / 365.25;
    if (dur != null && dur > 0) return dur;
    const offer = parseDate(row.OFFERDATE || row.offerdate);
    const mat = parseDate(row.MATDATE || row.matdate);
    const end = offer && mat && offer < mat ? offer : mat || offer;
    if (!end) return null;
    const now = new Date();
    const days = (end.getTime() - now.getTime()) / 86400000;
    return days > 0 ? days / 365.25 : null;
  }

  function issRowFromData(b) {
    return {
      SECID: b.secid,
      SHORTNAME: b.shortname,
      NAME: b.issuer,
      FACEVALUE: num(b.facevalue) || 1000,
      LOTSIZE: num(b.lotsize) || 1,
      PRICEPCT: num(b.price_pct),
      ACCRUEDINT: num(b.accruedint),
      EFFECTIVEYIELD: num(b.ytm),
      YIELD: num(b.ytm),
      DURATION: num(b.duration_years) != null ? num(b.duration_years) * 365.25 : null,
      COUPONPERCENT: num(b.coupon_percent),
      COUPONVALUE: num(b.coupon_value),
      COUPONPERIOD: num(b.coupon_period),
      MATDATE: b.matdate || "",
      OFFERDATE: b.offerdate || "",
      NEXTCOUPON: "",
      bucket: b.bucket || "",
      rating: b.rating || "",
    };
  }

  function snapshotFloatRows() {
    const data = global.DATA || {};
    const rows = Array.isArray(data.bondFloatersAaaSnapshot) ? data.bondFloatersAaaSnapshot : [];
    return rows.map((r) => ({
      SECID: r.secid || r.SECID,
      SHORTNAME: r.shortname || r.SHORTNAME,
      NAME: r.name || r.NAME,
      FACEVALUE: num(r.facevalue) || 1000,
      LOTSIZE: 1,
      PRICEPCT: num(r.price_pct),
      ACCRUEDINT: num(r.accruedint),
      EFFECTIVEYIELD: num(r.ytm),
      YIELD: num(r.ytm),
      DURATION: num(r.duration_years) != null ? num(r.duration_years) * 365.25 : null,
      COUPONPERCENT: num(r.coupon_percent),
      COUPONPERIOD: -1,
      MATDATE: r.matdate || "",
      OFFERDATE: r.offerdate || "",
      NEXTCOUPON: r.next_coupon || "",
    }));
  }

  function normalizeUniverseEntry(row) {
    const secid = String(row.SECID || row.secid || "").trim();
    if (!secid) return null;
    const ofz = isOfzSecid(secid);
    const ctype = couponTypeOf(row);
    const isFloat = ctype === "float";
    const ratingRow = matchRatingByText(
      [row.SHORTNAME, row.NAME, row.NAMEOLD, row.issuer, row.rating].join(" ")
    );
    let grade = "—";
    if (ofz) grade = isFloat ? "ОФЗ-ПК · AAA" : "ОФЗ-ПД · AAA";
    else if (ratingRow) grade = `Корп · ${normGrade(ratingRow.acra) || normGrade(ratingRow.expert_ra)}`;
    else if (row.rating) grade = String(row.rating);
    const ytm = num(row.EFFECTIVEYIELD != null ? row.EFFECTIVEYIELD : row.YIELD);
    if (ytm == null || ytm < 5 || ytm > 30) return null;
    const hy = horizonYears(row);
    if (hy == null || hy < 0.2 || hy > 25) return null;
    const face = num(row.FACEVALUE) || 1000;
    const pricePct = num(row.PRICEPCT);
    const price = pricePct != null ? face * (pricePct / 100) : face;
    const nkd = Math.max(0, num(row.ACCRUEDINT) || 0);
    const lot = Math.max(1, Math.round(num(row.LOTSIZE) || 1));
    const dirtyLot = price * lot + nkd * lot;
    const liq = num(row.AVG_VOLUME_20D) || num(row.VALTODAY) || 1e6;
    const taxMode = effectiveTaxMode();
    const net = BA() && BA().netYtm ? BA().netYtm(row, taxMode) : ytm * (taxMode === "ndfl13" ? 0.87 : taxMode === "ndfl15" ? 0.85 : 1);
    const month =
      parseDate(row.NEXTCOUPON) ||
      parseDate(row.next_coupon) ||
      matMonthFallback(row);
    return {
      secid,
      shortname: row.SHORTNAME || row.shortname || secid,
      ofz,
      float: isFloat,
      corpAa: !!ratingRow && !ofz,
      grade,
      ytm,
      netYtm: net != null ? net : ytm,
      hy,
      face,
      pricePct: pricePct != null ? pricePct : 100,
      nkd,
      lot,
      dirtyLot,
      liq,
      row,
      couponMonth: month ? month.getUTCMonth() : null,
      matLabel: fmtMatOffer(row),
    };
  }

  function matMonthFallback(row) {
    const mat = parseDate(row.MATDATE || row.matdate);
    return mat;
  }

  function fmtMatOffer(row) {
    const o = parseDate(row.OFFERDATE || row.offerdate);
    const m = parseDate(row.MATDATE || row.matdate);
    const end = o && m && o < m ? o : m || o;
    if (!end) return "—";
    const d = end.toISOString().slice(0, 10).split("-").reverse().join(".");
    return o && m && o < m ? d + " (оферта)" : d;
  }

  function effectiveTaxMode() {
    if (state.taxMode === "iis3" && state.iisLdv) return "iis3";
    return state.taxMode;
  }

  function belongsBase(b, base) {
    if (base === "ofz") return b.ofz && !b.float;
    if (base === "floaters") return b.float;
    if (base === "corp") return b.corpAa;
    return true;
  }

  function fallbackBases(base) {
    if (base === "corp") return ["corp", "floaters", "ofz"];
    if (base === "floaters") return ["floaters", "ofz", "corp"];
    if (base === "ofz") return ["ofz", "floaters", "corp"];
    return ["balanced"];
  }

  function pickBest(cands, usedSecids) {
    const list = cands
      .filter((b) => b && !usedSecids.has(b.secid))
      .sort((a, b) => (num(b.liq) || 0) - (num(a.liq) || 0) || (num(b.netYtm) || 0) - (num(a.netYtm) || 0));
    return list[0] || null;
  }

  function filterHorizon(universe, minY, maxY) {
    return universe.filter((b) => b.hy >= minY && b.hy <= maxY);
  }

  function allocateBond(b, budget, note) {
    if (!b || !(budget > 0)) return null;
    const unit = b.dirtyLot;
    if (!(unit > 0)) return null;
    let lots = Math.floor(budget / unit);
    if (lots < 1) return null;
    const spent = lots * unit;
    return {
      stepRole: note.stepRole || "—",
      secid: b.secid,
      name: b.shortname,
      grade: b.grade,
      pricePct: b.pricePct,
      nkd: b.nkd * b.lot * lots,
      lots,
      spent,
      share: 0,
      netYtm: b.netYtm,
      ytm: b.ytm,
      dur: b.hy,
      matLabel: b.matLabel,
      bond: b,
      fallbackNote: note.fallbackNote || "",
    };
  }

  function buildLadder(universe, amount, steps, base) {
    const n = Math.max(3, Math.min(5, Math.round(steps) || 4));
    const perStep = amount / n;
    const used = new Set();
    const lines = [];
    const notes = [];
    const bases = fallbackBases(base);
    for (let i = 0; i < n; i++) {
      const targetMin = i + 0.35;
      const targetMax = i + 1.35;
      let picked = null;
      let fallbackNote = "";
      for (const bx of bases) {
        const pool =
          bx === "balanced"
            ? filterHorizon(universe, targetMin, targetMax)
            : filterHorizon(
                universe.filter((b) => belongsBase(b, bx)),
                targetMin,
                targetMax
              );
        picked = pickBest(pool, used);
        if (picked) {
          if (bx !== base && base !== "balanced") {
            fallbackNote = `Ступень ${i + 1}г: в режиме «${baseLabel(base)}» не хватило бумаг — добрано из «${baseLabel(bx)}».`;
            notes.push(fallbackNote);
          }
          break;
        }
      }
      if (!picked) {
        picked = pickBest(filterHorizon(universe, targetMin, targetMax + 0.5), used);
        if (picked) notes.push(`Ступень ${i + 1}г: расширен диапазон срока из‑за нехватки ликвидных выпусков.`);
      }
      if (picked) {
        used.add(picked.secid);
        const line = allocateBond(picked, perStep, {
          stepRole: `Ступень ~${i + 1} г`,
          fallbackNote,
        });
        if (line) lines.push(line);
      }
    }
    return { lines, notes };
  }

  function buildBarbell(universe, amount, base) {
    const half = amount / 2;
    const used = new Set();
    const notes = [];
    const shortPool = universe.filter((b) => b.hy <= 1.5 && (b.float || b.hy <= 1.2));
    const longPool = universe.filter((b) => b.ofz && !b.float && b.hy >= 7 && b.hy <= 15);
    let s = pickBest(shortPool.filter((b) => belongsBase(b, base) || base === "balanced"), used);
    if (!s) {
      s = pickBest(shortPool, used);
      notes.push("Короткое крыло: добрано вне строгого фильтра состава.");
    }
    let l = pickBest(longPool, used);
    if (!l) {
      l = pickBest(universe.filter((b) => b.ofz && b.hy >= 5), used);
      notes.push("Длинное крыло: нет идеального 7–15г ОФЗ — взята ближайшая ликвидная ОФЗ-ПД.");
    }
    const lines = [];
    if (s) {
      used.add(s.secid);
      const line = allocateBond(s, half, { stepRole: "Короткое крыло / флоатер" });
      if (line) lines.push(line);
    }
    if (l) {
      used.add(l.secid);
      const line = allocateBond(l, half, { stepRole: "Длинное крыло ОФЗ" });
      if (line) lines.push(line);
    }
    return { lines, notes };
  }

  function buildBullet(universe, amount, year, base) {
    const y = Math.max(1, Math.min(5, Math.round(year) || 3));
    const minY = y - 0.45;
    const maxY = y + 0.55;
    const used = new Set();
    const notes = [];
    const bases = fallbackBases(base);
    let picked = null;
    for (const bx of bases) {
      const pool =
        bx === "balanced"
          ? filterHorizon(universe, minY, maxY)
          : filterHorizon(
              universe.filter((b) => belongsBase(b, bx)),
              minY,
              maxY
            );
      picked = pickBest(pool, used);
      if (picked) {
        if (bx !== base && base !== "balanced") {
          notes.push(`Цель ${y}г: добор из «${baseLabel(bx)}».`);
        }
        break;
      }
    }
    const lines = [];
    if (picked) {
      const line = allocateBond(picked, amount, { stepRole: `Пуля · ~${y} г` });
      if (line) lines.push(line);
    } else notes.push(`Не найден выпуск в окне ${y} года — попробуйте «Сбалансированный микс».`);
    return { lines, notes };
  }

  function buildCouponSalary(universe, amount, base) {
    const perMonth = amount / 12;
    const used = new Set();
    const lines = [];
    const notes = [];
    const pool = universe.filter((b) => (base === "balanced" ? true : belongsBase(b, base)));
    for (let m = 0; m < 12; m++) {
      const monthCandidates = pool.filter((b) => b.couponMonth === m);
      let picked = pickBest(monthCandidates.length ? monthCandidates : pool, used);
      if (picked && picked.couponMonth !== m) {
        notes.push(`Месяц ${m + 1}: нет купона в календаре — взят ближайший ликвидный выпуск.`);
      }
      if (picked) {
        used.add(picked.secid);
        const line = allocateBond(picked, perMonth, { stepRole: `Купон · мес ${m + 1}` });
        if (line) lines.push(line);
      }
    }
    return { lines, notes };
  }

  function buildShield(universe, amount) {
    const pool = universe.filter((b) => b.float && (b.ofz || b.corpAa));
    const used = new Set();
    const n = Math.min(5, Math.max(3, pool.length >= 5 ? 5 : pool.length || 3));
    const per = amount / n;
    const lines = [];
    const notes = [];
    for (let i = 0; i < n; i++) {
      const picked = pickBest(pool, used);
      if (!picked) break;
      used.add(picked.secid);
      const line = allocateBond(picked, per, { stepRole: `Флоатер ${i + 1}` });
      if (line) lines.push(line);
    }
    if (lines.length < n) notes.push("Недостаточно флоатеров AAA/AA — добавьте режим «Сбалансированный микс» или обновите скан.");
    return { lines, notes };
  }

  function baseLabel(base) {
    return (
      {
        ofz: "Только ОФЗ",
        floaters: "Только флоатеры",
        corp: "Корпораты AAA/AA",
        balanced: "Сбалансированный микс",
      }[base] || base
    );
  }

  function runStrategy(universe) {
    const amount = Math.max(10_000, num(state.amount) || 100_000);
    const base = state.base || "balanced";
  let pack;
    if (state.strategy === "ladder") pack = buildLadder(universe, amount, state.ladderSteps, base);
    else if (state.strategy === "barbell") pack = buildBarbell(universe, amount, base);
    else if (state.strategy === "bullet") pack = buildBullet(universe, amount, state.bulletYear, base);
    else if (state.strategy === "coupon") pack = buildCouponSalary(universe, amount, base);
    else pack = buildShield(universe, amount);
    const lines = pack.lines || [];
    const notes = (pack.notes || []).slice();
    const spent = lines.reduce((s, l) => s + l.spent, 0);
    lines.forEach((l) => {
      l.share = spent > 0 ? (l.spent / spent) * 100 : 0;
    });
    let wYtm = 0;
    let wDur = 0;
    lines.forEach((l) => {
      wYtm += (l.netYtm || 0) * l.spent;
      wDur += (l.dur || 0) * l.spent;
    });
    const avgNet = spent > 0 ? wYtm / spent : null;
    const avgDur = spent > 0 ? wDur / spent : null;
    const coupon12 = estimateCoupon12(lines);
    const rates = (global.DATA && global.DATA.bondRates) || {};
    return {
      lines,
      notes,
      spent,
      cashLeft: Math.max(0, amount - spent),
      amount,
      avgNet,
      avgDur,
      coupon12,
      rates,
    };
  }

  function estimateCoupon12(lines) {
    const agent = BA();
    let gross = 0;
    const tax = effectiveTaxMode();
    const tr = tax === "ndfl13" ? 0.13 : tax === "ndfl15" ? 0.15 : 0;
    lines.forEach((l) => {
      const b = l.bond;
      const faceTotal = b.face * b.lot * l.lots;
      const cPct = num(b.row.COUPONPERCENT) || l.ytm;
      gross += faceTotal * (cPct / 100);
    });
    const net = gross * (1 - tr);
    return { gross, net, perMonth: net / 12 };
  }

  function mergeUniverse() {
    const map = new Map();
    const scan = BA() && BA().lastScan;
    if (scan && scan.ok && Array.isArray(scan.bonds)) {
      scan.bonds.forEach((row) => {
        const n = normalizeUniverseEntry(row);
        if (n) map.set(n.secid, n);
      });
    }
    const data = global.DATA || {};
    if (Array.isArray(data.bonds)) {
      data.bonds.forEach((b) => {
        const n = normalizeUniverseEntry(issRowFromData(b));
        if (n && !map.has(n.secid)) map.set(n.secid, n);
      });
    }
    snapshotFloatRows().forEach((row) => {
      const n = normalizeUniverseEntry(row);
      if (n) map.set(n.secid, n);
    });
    return Array.from(map.values());
  }

  async function ensureUniverse() {
    let uni = mergeUniverse();
    if (uni.length >= 12) {
      state.universeNote = `Готово: ${uni.length} выпусков (скан и/или срез DATA).`;
      state.universe = uni;
      return uni;
    }
    const agent = BA();
    if (agent && agent.scanBonds && !agent.scanning) {
      setStatus("Подтягиваем котировки MOEX (как на вкладке «Облигации»)…");
      try {
        await agent.scanBonds({
          tenorPreset: "mid5",
          universeMode: "all",
          requireWhitelist: false,
          zSpreadStrictGt: false,
          minZSpreadBp: -80,
        });
      } catch (e) {
        /* best-effort */
      }
      uni = mergeUniverse();
    }
    state.universeNote =
      uni.length >= 8
        ? `После загрузки ISS: ${uni.length} выпусков.`
        : `Мало данных (${uni.length}): откройте вкладку «Облигации» и нажмите «Скан», затем пересчитайте.`;
    state.universe = uni;
    return uni;
  }

  function setStatus(msg) {
    const el = document.getElementById("bscStatus");
    if (el) el.textContent = msg || "";
  }

  function paintEdu() {
    const host = document.getElementById("bscEdu");
    if (!host) return;
    const s = STRATEGIES[state.strategy] || STRATEGIES.ladder;
    const e = s.edu;
    host.innerHTML =
      `<h4>Суть стратегии</h4><p>${esc(e.essence)}</p>` +
      `<h4>Когда применять на рынке РФ</h4><p>${esc(e.when)}</p>` +
      `<h4>Плюсы и риски</h4><p><strong>Плюсы:</strong> ${esc(e.pros)}<br><strong>Риски:</strong> ${esc(e.risks)}</p>`;
  }

  function paintCharts(result) {
    const c1 = document.getElementById("bscChartSteps");
    const c2 = document.getElementById("bscChartCoupons");
    if (!c1 || !c2) return;
    const dpr = global.devicePixelRatio || 1;
    [c1, c2].forEach((cv) => {
      const w = cv.clientWidth || 360;
      const h = 160;
      cv.width = w * dpr;
      cv.height = h * dpr;
      const ctx = cv.getContext("2d");
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      ctx.clearRect(0, 0, w, h);
    });
    const ctx1 = c1.getContext("2d");
    const w1 = c1.clientWidth || 360;
    const h1 = 160;
    const lines = result.lines || [];
    const maxSpent = Math.max(...lines.map((l) => l.spent), 1);
    const barW = Math.max(18, (w1 - 40) / Math.max(lines.length, 1) - 8);
    lines.forEach((l, i) => {
      const bh = (l.spent / maxSpent) * (h1 - 50);
      const x = 24 + i * (barW + 8);
      const y = h1 - 28 - bh;
      ctx1.fillStyle = "rgba(27, 107, 58, 0.75)";
      ctx1.fillRect(x, y, barW, bh);
      ctx1.fillStyle = "#333";
      ctx1.font = "10px sans-serif";
      ctx1.save();
      ctx1.translate(x + barW / 2, h1 - 8);
      ctx1.rotate(-0.5);
      ctx1.fillText(l.secid.slice(0, 8), 0, 0);
      ctx1.restore();
    });
    const ctx2 = c2.getContext("2d");
    const w2 = c2.clientWidth || 360;
    const h2 = 160;
    const months = new Array(12).fill(0);
    lines.forEach((l) => {
      const m = l.bond.couponMonth;
      const pay = (l.bond.face * l.bond.row.COUPONPERCENT) / 100 / 12;
      if (m != null && m >= 0 && m < 12) months[m] += pay * l.lots * l.bond.lot;
      else for (let k = 0; k < 12; k++) months[k] += pay * l.lots * l.bond.lot * 0.08;
    });
    const maxM = Math.max(...months, 1);
    months.forEach((v, i) => {
      const bh = (v / maxM) * (h2 - 40);
      const x = 20 + i * ((w2 - 40) / 12);
      ctx2.fillStyle = "rgba(184, 152, 86, 0.85)";
      ctx2.fillRect(x, h2 - 24 - bh, (w2 - 40) / 12 - 3, bh);
      ctx2.fillStyle = "#333";
      ctx2.font = "9px sans-serif";
      ctx2.fillText(String(i + 1), x + 2, h2 - 6);
    });
  }

  function verdictText(result) {
    const strat = STRATEGIES[state.strategy].label;
    const rates = result.rates || {};
    const key = rates.key_rate != null ? pct(rates.key_rate, 2) : "—";
    const ruonia = rates.ruonia_avg != null ? pct(rates.ruonia_avg, 2) : "—";
    const steps =
      state.strategy === "ladder"
        ? `На сумму ${rub(result.amount)} собрано ${result.lines.length} ступеней. При погашении первой ступени реинвестируйте выручку в новый выпуск на самом дальнем горизонте, чтобы сохранить «лестницу».`
        : state.strategy === "barbell"
          ? "Следите за разницей доходностей короткого и длинного крыльев: при снижении ключевой ставки длинные ОФЗ обычно растут в цене сильнее."
          : state.strategy === "bullet"
            ? "Держите бумагу до оферты/погашения в целевом году; заранее оцените альтернативу ролла за 2–3 месяца до даты."
            : state.strategy === "coupon"
              ? "Купоны — ваш «зарплатный» поток; тело портфеля можно не трогать, пока эмитенты выполняют обязательства."
              : "При росте ключевой ставки ЦБ купоны флоатеров, как правило, подстраиваются вверх; при снижении — поток уменьшится.";
    return (
      `<p><strong>Стратегия:</strong> ${esc(strat)}. <strong>Состав:</strong> ${esc(baseLabel(state.base))}, налог: ${esc(taxLabel())}.</p>` +
      `<p>${esc(steps)}</p>` +
      `<p>Ориентиры рынка: ключевая ставка ЦБ ${key}, RUONIA ${ruonia}. При изменении ставки пересоберите портфель или сместите акцент (флоатеры ↔ длинные ОФЗ).</p>` +
      `<p class="hint"><em>Материал носит образовательный характер и не является индивидуальной инвестиционной рекомендацией (ИИР).</em></p>`
    );
  }

  function taxLabel() {
    if (state.taxMode === "none") return "Без налога (учебно)";
    if (state.taxMode === "ndfl13") return "НДФЛ 13%";
    if (state.taxMode === "ndfl15") return "НДФЛ 15%";
    return state.iisLdv ? "ИИС-3 + ЛДВ (вкл.)" : "ИИС-3 (купон без НДФЛ, ЛДВ выкл.)";
  }

  function paintResult(result) {
    const cards = document.getElementById("bscCards");
    const tbody = document.getElementById("bscTableBody");
    const notes = document.getElementById("bscNotes");
    const verdict = document.getElementById("bscVerdict");
    if (!cards || !tbody) return;
    cards.innerHTML =
      metric("Фактическая покупка", rub(result.spent)) +
      metric("Остаток кэша", rub(result.cashLeft)) +
      metric("Ср. чистая YTM", pct(result.avgNet, 2)) +
      metric("Ср. дюрация", result.avgDur != null ? result.avgDur.toFixed(2).replace(".", ",") + " лет" : "—") +
      metric("Купон 12 мес (нетто)", rub(result.coupon12.net)) +
      metric("Купон / мес", rub(result.coupon12.perMonth));
    tbody.innerHTML = result.lines
      .map(
        (l) =>
          `<tr><td>${esc(l.stepRole)}</td><td class="mono">${esc(l.secid)}</td><td>${esc(l.name)}</td>` +
          `<td>${esc(l.grade)}</td><td>${pct(l.pricePct, 2)}</td><td>${rub(l.nkd)}</td>` +
          `<td>${l.lots}</td><td>${rub(l.spent)}</td><td>${pct(l.share, 1)}</td>` +
          `<td>${pct(l.netYtm, 2)}</td><td>${esc(l.matLabel)}</td></tr>`
      )
      .join("");
    const noteLines = result.notes || [];
    if (state.universeNote) noteLines.unshift(state.universeNote);
    notes.innerHTML = noteLines.length
      ? "<strong>Как и почему собран портфель:</strong><ul>" + noteLines.map((n) => `<li>${esc(n)}</li>`).join("") + "</ul>"
      : "";
    if (verdict) verdict.innerHTML = verdictText(result);
    paintCharts(result);
    global.__bscLastResult = result;
  }

  function metric(k, v) {
    return `<div class="bsc-metric"><div class="k">${esc(k)}</div><div class="v">${esc(v)}</div></div>`;
  }

  async function recalc() {
    if (state.building) return;
    state.building = true;
    setStatus("Сбор универсума…");
    try {
      const uni = await ensureUniverse();
      if (uni.length < 3) {
        setStatus("Недостаточно выпусков для автосборки.");
        paintResult({ lines: [], notes: ["Нет данных."], spent: 0, cashLeft: state.amount, amount: state.amount, avgNet: null, avgDur: null, coupon12: { gross: 0, net: 0, perMonth: 0 }, rates: {} });
        return;
      }
      setStatus(`Считаем портфель из ${uni.length} выпусков…`);
      const result = runStrategy(uni);
      setStatus(`Готово · вложено ${rub(result.spent)} из ${rub(result.amount)}`);
      paintResult(result);
    } finally {
      state.building = false;
    }
  }

  function copyPortfolio() {
    const r = global.__bscLastResult;
    if (!r || !r.lines || !r.lines.length) return;
    const text = r.lines
      .map(
        (l) =>
          `${l.secid}\t${l.name}\t${l.lots} шт.\t${Math.round(l.spent)} ₽\tYTM ${l.netYtm != null ? l.netYtm.toFixed(2) : ""}%`
      )
      .join("\n");
    const blob = text;
    if (global.navigator && navigator.clipboard) {
      navigator.clipboard.writeText(blob).catch(() => {});
    }
  }

  function pngExport() {
    const host = document.getElementById("bscExportHost");
    if (!host) return;
    if (global.html2canvas) {
      global.html2canvas(host, { scale: 2, backgroundColor: "#fffdf6" }).then((canvas) => {
        const a = document.createElement("a");
        a.href = canvas.toDataURL("image/png");
        a.download = "bond-strategy-portfolio.png";
        a.click();
      });
      return;
    }
    const c1 = document.getElementById("bscChartSteps");
    if (c1) {
      const a = document.createElement("a");
      a.href = c1.toDataURL("image/png");
      a.download = "bond-strategy-steps.png";
      a.click();
    }
  }

  function renderShell() {
    const root = document.getElementById("bscSuite");
    if (!root || root.dataset.rendered === "1") return;
    root.dataset.rendered = "1";
    const stratBtns = Object.values(STRATEGIES)
      .map(
        (s) =>
          `<button type="button" data-bsc-strategy="${s.id}" class="${s.id === state.strategy ? "active" : ""}">${esc(s.label)}</button>`
      )
      .join("");
    root.innerHTML =
      `<h3>Конструктор облигационных стратегий и лестниц (база 100&nbsp;000&nbsp;₽)</h3>` +
      `<p class="bsc-sub">ОФЗ-ПД/ПК, флоатеры и корпораты AAA/AA из справочника рейтингов. Ключевая ставка и RUONIA — из <span class="mono">DATA.bondRates</span>, кривая КБД — на макро-вкладке. Если скан на вкладке «Облигации» ещё не запускался, конструктор подтянет котировки сам.</p>` +
      `<nav class="bsc-strategy-tabs" id="bscStratTabs">${stratBtns}</nav>` +
      `<div class="bsc-edu" id="bscEdu"></div>` +
      `<div class="bsc-controls">` +
      `<label>Сумма, ₽<input type="number" id="bscAmount" min="10000" step="1000" value="100000" /></label>` +
      `<div class="bsc-presets" id="bscPresets">` +
      `<button type="button" data-bsc-amt="100000">100&nbsp;000 ₽</button>` +
      `<button type="button" data-bsc-amt="300000">300&nbsp;000 ₽</button>` +
      `<button type="button" data-bsc-amt="500000">500&nbsp;000 ₽</button>` +
      `<button type="button" data-bsc-amt="1000000">1&nbsp;000&nbsp;000 ₽</button>` +
      `</div>` +
      `<label>Состав портфеля<select id="bscBase">` +
      `<option value="ofz">Только ОФЗ (госбумаги)</option>` +
      `<option value="floaters">Только флоатеры (ОФЗ-ПК + AAA/AA)</option>` +
      `<option value="corp">Корпораты AAA/AA</option>` +
      `<option value="balanced" selected>Сбалансированный микс</option>` +
      `</select></label>` +
      `<label id="bscLadderLabel">Ступеней лестницы<select id="bscLadderSteps"><option value="3">3</option><option value="4" selected>4</option><option value="5">5</option></select></label>` +
      `<label id="bscBulletLabel" hidden>Целевой год<select id="bscBulletYear"><option value="1">1</option><option value="2">2</option><option value="3" selected>3</option><option value="5">5</option></select></label>` +
      `<label>Налог<select id="bscTax">` +
      `<option value="none" selected>Без налога</option>` +
      `<option value="ndfl13">НДФЛ 13%</option>` +
      `<option value="ndfl15">НДФЛ 15%</option>` +
      `<option value="iis3">ИИС-3</option>` +
      `</select></label>` +
      `<label class="bsc-toggle-row" id="bscLdvWrap" hidden><input type="checkbox" id="bscLdv" /> ЛДВ на ИИС-3</label>` +
      `<button type="button" id="bscRecalc" class="primary">Собрать портфель</button>` +
      `</div>` +
      `<div class="bsc-status" id="bscStatus"></div>` +
      `<div id="bscExportHost">` +
      `<div class="bsc-cards" id="bscCards"></div>` +
      `<div class="bsc-table-wrap"><table class="bsc-table"><thead><tr>` +
      `<th>Ступень</th><th>Тикер</th><th>Название</th><th>Тип/рейтинг</th><th>Цена %</th><th>НКД</th><th>Лоты</th><th>С НКД ₽</th><th>Доля</th><th>Чист. YTM</th><th>Купон/погаш.</th>` +
      `</tr></thead><tbody id="bscTableBody"></tbody></table></div>` +
      `<div class="bsc-charts">` +
      `<div class="bsc-chart-box"><h4>Капитал по ступеням</h4><canvas id="bscChartSteps" width="400" height="160"></canvas></div>` +
      `<div class="bsc-chart-box"><h4>Купоны по месяцам (оценка, 12 мес)</h4><canvas id="bscChartCoupons" width="400" height="160"></canvas></div>` +
      `</div>` +
      `</div>` +
      `<div class="bsc-actions">` +
      `<button type="button" id="bscPng">📷 PNG</button>` +
      `<button type="button" id="bscCopy">📋 Скопировать состав портфеля</button>` +
      `</div>` +
      `<div class="bsc-notes" id="bscNotes"></div>` +
      `<div class="bsc-verdict" id="bscVerdict"></div>`;

    root.querySelector("#bscStratTabs").addEventListener("click", (ev) => {
      const btn = ev.target.closest("[data-bsc-strategy]");
      if (!btn) return;
      state.strategy = btn.getAttribute("data-bsc-strategy");
      root.querySelectorAll("[data-bsc-strategy]").forEach((b) => b.classList.toggle("active", b === btn));
      paintEdu();
      toggleStrategyFields();
      recalc();
    });
    root.querySelector("#bscPresets").addEventListener("click", (ev) => {
      const btn = ev.target.closest("[data-bsc-amt]");
      if (!btn) return;
      const v = num(btn.getAttribute("data-bsc-amt"));
      state.amount = v || 100000;
      const inp = document.getElementById("bscAmount");
      if (inp) inp.value = String(state.amount);
      recalc();
    });
    const bindRecalc = () => recalc();
    ["bscAmount", "bscBase", "bscLadderSteps", "bscBulletYear", "bscTax", "bscLdv"].forEach((id) => {
      const el = document.getElementById(id);
      if (!el) return;
      el.addEventListener("change", () => {
        state.amount = num(document.getElementById("bscAmount").value) || 100000;
        state.base = document.getElementById("bscBase").value;
        state.ladderSteps = num(document.getElementById("bscLadderSteps").value) || 4;
        state.bulletYear = num(document.getElementById("bscBulletYear").value) || 3;
        state.taxMode = document.getElementById("bscTax").value;
        state.iisLdv = document.getElementById("bscLdv").checked;
        const ldvWrap = document.getElementById("bscLdvWrap");
        if (ldvWrap) ldvWrap.hidden = state.taxMode !== "iis3";
        bindRecalc();
      });
      if (id === "bscAmount") el.addEventListener("input", el.onchange || bindRecalc);
    });
    document.getElementById("bscRecalc").addEventListener("click", bindRecalc);
    document.getElementById("bscPng").addEventListener("click", pngExport);
    document.getElementById("bscCopy").addEventListener("click", copyPortfolio);
    paintEdu();
    toggleStrategyFields();
  }

  function toggleStrategyFields() {
    const ladder = document.getElementById("bscLadderLabel");
    const bullet = document.getElementById("bscBulletLabel");
    if (ladder) ladder.hidden = state.strategy !== "ladder";
    if (bullet) bullet.hidden = state.strategy !== "bullet";
  }

  function mount() {
    renderShell();
    recalc();
  }

  const api = { mount, recalc, runStrategy, ensureUniverse };
  global.BondStrategyConstructor = api;

  function boot() {
    const tab = document.querySelector('button[data-tab="calc"]');
    if (tab) {
      tab.addEventListener("click", () => {
        mount();
      });
    }
    const panel = document.getElementById("tab-calc");
    if (panel && panel.classList.contains("active")) mount();
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot);
  else boot();
})(typeof window !== "undefined" ? window : global);