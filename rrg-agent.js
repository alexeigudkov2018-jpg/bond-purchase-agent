/**
 * RRG Multi-TF Confluence — сектора МОЕХ (M + W + D).
 * Порт Pine «RRG Multi-TF Confluence» на дневные ряды ISS (ресэмпл W/M).
 * Бенчмарк по умолчанию: IMOEX (аналог IRUS на TV).
 */
(function (global) {
  "use strict";

  const RRG = {
    version: "1.5.0",
    lastScan: null,
    lastMurphy: null,
    lastSctr: null,
    universeId: "moex_sectors_iss",
    /** market | sector */
    viewLevel: "market",
    /** код сектора при провале, напр. MOEXFN */
    viewSector: null,
    /** tactical | long — режим Мёрфи */
    murphyMode: "tactical",
    /** tactical | long — SCTR */
    sctrMode: "tactical",
    /** tactical | cycle | long | invest — SR MOEX handy */
    srHorizon: "cycle",
  };

  const DEFAULTS = {
    ratioLen: 14,
    momLen: 14,
    normLen: 45,
    tailLen: 6,
    plotScale: 2.5,
  };

  const MURPHY_MODES = {
    tactical: {
      id: "tactical",
      label: "ТАКТИКА (день)",
      hint: "Перевес на 1–3 мес",
      tf: "D",
      rocS: 21,
      rocM: 63,
      rocL: 126,
      emaLen: 50,
      normLen: 252,
      periodS: "1М",
      periodM: "3М",
      periodL: "6М",
    },
    long: {
      id: "long",
      label: "ДОЛГОСРОК (неделя)",
      hint: "Перевес на 6–24 мес",
      tf: "W",
      rocS: 4,
      rocM: 13,
      rocL: 26,
      emaLen: 40,
      normLen: 52,
      periodS: "1М",
      periodM: "3М",
      periodL: "6М",
    },
  };

  /** SCTR (StockCharts Technical Rank) — как в Pine «SCTR МОЕХ». */
  const SCTR_MODES = {
    tactical: {
      id: "tactical",
      label: "ТАКТИКА (день)",
      hint: "Входы 1–3 мес",
      tf: "D",
      emaLong: 200,
      rocLong: 125,
      emaMed: 50,
      rocMed: 20,
      rsiLen: 14,
      rsLen: 63,
      deltaPeriod: 5,
      deltaLabel: "Δ нед",
      periodHint: "за неделю",
    },
    long: {
      id: "long",
      label: "ДОЛГОСРОК (неделя)",
      hint: "Удержание 6–24 мес",
      tf: "W",
      emaLong: 150,
      rocLong: 52,
      emaMed: 40,
      rocMed: 13,
      rsiLen: 14,
      rsLen: 52,
      deltaPeriod: 4,
      deltaLabel: "Δ мес",
      periodHint: "за месяц",
    },
  };

  const SCTR_THRESH = {
    leader: 80,
    strong: 65,
    above: 55,
    below: 45,
    weak: 35,
    loser: 20,
  };

  const LINE_COLORS = {
    OG: "#e74c3c",
    FN: "#3498db",
    MM: "#95a5a6",
    CN: "#e67e22",
    TL: "#9b59b6",
    CH: "#1abc9c",
    EU: "#f1c40f",
    TN: "#16a085",
    IT: "#2ecc71",
  };

  const QUAD_COLORS = {
    Lead: "#2ecc71",
    Weaken: "#f1c40f",
    Lag: "#e74c3c",
    Improve: "#3498db",
  };

  function num(v) {
    if (v == null || v === "") return null;
    const n = typeof v === "number" ? v : Number(String(v).replace(",", "."));
    return Number.isFinite(n) ? n : null;
  }

  function sma(arr, len) {
    const out = new Array(arr.length).fill(null);
    const p = Math.max(1, len | 0);
    let sum = 0;
    let cnt = 0;
    for (let i = 0; i < arr.length; i++) {
      const v = arr[i];
      if (v != null && Number.isFinite(v)) {
        sum += v;
        cnt += 1;
      }
      if (i >= p) {
        const old = arr[i - p];
        if (old != null && Number.isFinite(old)) {
          sum -= old;
          cnt -= 1;
        }
      }
      if (i >= p - 1 && cnt === p) out[i] = sum / p;
    }
    return out;
  }

  function ema(arr, len) {
    const out = new Array(arr.length).fill(null);
    const p = Math.max(1, len | 0);
    const k = 2 / (p + 1);
    let prev = null;
    let seed = 0;
    let seedCnt = 0;
    for (let i = 0; i < arr.length; i++) {
      const v = arr[i];
      if (v == null || !Number.isFinite(v)) {
        out[i] = prev;
        continue;
      }
      if (prev == null) {
        seed += v;
        seedCnt += 1;
        if (seedCnt >= p) {
          prev = seed / seedCnt;
          out[i] = prev;
        }
        continue;
      }
      prev = v * k + prev * (1 - k);
      out[i] = prev;
    }
    return out;
  }

  function roc(arr, period) {
    const out = new Array(arr.length).fill(null);
    const p = Math.max(1, period | 0);
    for (let i = p; i < arr.length; i++) {
      const a = arr[i - p];
      const b = arr[i];
      if (a == null || b == null || !a || !Number.isFinite(a) || !Number.isFinite(b)) continue;
      out[i] = ((b - a) / a) * 100.0;
    }
    return out;
  }

  function clamp01(v) {
    if (v == null || !Number.isFinite(v)) return null;
    return Math.max(0, Math.min(100, v));
  }

  /** Wilder RSI; переживает ведущие null в ISS-рядах (новые листинги). */
  function rsi(arr, len) {
    const out = new Array(arr.length).fill(null);
    const p = Math.max(1, len | 0);
    let avgGain = null;
    let avgLoss = null;
    const seedGains = [];
    const seedLosses = [];
    for (let i = 1; i < arr.length; i++) {
      const a = arr[i - 1];
      const b = arr[i];
      if (a == null || b == null || !Number.isFinite(a) || !Number.isFinite(b)) {
        out[i] = avgGain == null ? null : out[i - 1];
        continue;
      }
      const ch = b - a;
      const gain = ch > 0 ? ch : 0;
      const loss = ch < 0 ? -ch : 0;
      if (avgGain == null) {
        seedGains.push(gain);
        seedLosses.push(loss);
        if (seedGains.length < p) continue;
        let gSum = 0;
        let lSum = 0;
        for (let k = 0; k < p; k++) {
          gSum += seedGains[k];
          lSum += seedLosses[k];
        }
        avgGain = gSum / p;
        avgLoss = lSum / p;
      } else {
        avgGain = (avgGain * (p - 1) + gain) / p;
        avgLoss = (avgLoss * (p - 1) + loss) / p;
      }
      if (!avgLoss) out[i] = 100;
      else {
        const rs = avgGain / avgLoss;
        out[i] = 100 - 100 / (1 + rs);
      }
    }
    return out;
  }

  function lastFinite(arr) {
    for (let i = arr.length - 1; i >= 0; i--) {
      if (arr[i] != null && Number.isFinite(arr[i])) return { v: arr[i], i };
    }
    return null;
  }

  function murphyVerdict(ratioUp, priceUp) {
    if (ratioUp && priceUp) return "БЫЧИЙ OUT";
    if (ratioUp && !priceUp) return "ЗАЩИТНЫЙ";
    if (!ratioUp && priceUp) return "ОТСТАЁТ";
    return "МЕДВ UNDER";
  }

  function murphyAction(v) {
    if (v === "БЫЧИЙ OUT") return "ПОКУПАЙ";
    if (v === "ЗАЩИТНЫЙ") return "защита";
    if (v === "ОТСТАЁТ") return "пропусти";
    return "ПРОДАВАЙ";
  }

  function murphyColor(v) {
    if (v === "БЫЧИЙ OUT") return "#0e7c3a";
    if (v === "ЗАЩИТНЫЙ") return "#16a085";
    if (v === "ОТСТАЁТ") return "#e67e22";
    if (v === "МЕДВ UNDER") return "#8b0000";
    return "#5d6d7e";
  }

  function diffColor(d) {
    if (d == null) return "#34495e";
    if (d >= 2) return "#0e7c3a";
    if (d >= 0.5) return "#16a085";
    if (d <= -2) return "#8b0000";
    if (d <= -0.5) return "#c0392b";
    return "#34495e";
  }

  /**
   * Соотношения секторов vs бенчмарк (Мёрфи).
   * ratio = (sec/bench) / (sec/bench)[norm] * 100
   */
  function computeMurphy(pack, modeId) {
    const mode = MURPHY_MODES[modeId] || MURPHY_MODES.tactical;
    const { dates, closes, bench } = alignSeries(pack);
    const sectors = pack.sectors || [];
    if (!dates.length || !bench || !closes[bench]) {
      return { ok: false, mode, rows: [], series: {} };
    }

    let useDates = dates;
    let benchCl = closes[bench].slice();
    const memberCloses = {};

    if (mode.tf === "W") {
      const wb = resample(dates, closes[bench], "W");
      useDates = wb.dates;
      benchCl = wb.closes;
      for (const sec of sectors) {
        const ws = resample(dates, closes[sec.code] || [], "W");
        const map = new Map();
        for (let i = 0; i < ws.dates.length; i++) map.set(ws.dates[i], ws.closes[i]);
        memberCloses[sec.code] = useDates.map((d) => (map.has(d) ? map.get(d) : null));
      }
    } else {
      for (const sec of sectors) memberCloses[sec.code] = (closes[sec.code] || []).slice();
    }

    const benchRocS = roc(benchCl, mode.rocS);
    const benchRocM = roc(benchCl, mode.rocM);
    const benchRocL = roc(benchCl, mode.rocL);
    const rows = [];
    const seriesOut = {};

    for (const sec of sectors) {
      const secCl = memberCloses[sec.code] || [];
      const raw = new Array(useDates.length).fill(null);
      for (let i = 0; i < useDates.length; i++) {
        const s = secCl[i];
        const b = benchCl[i];
        if (s == null || b == null || !b) continue;
        raw[i] = s / b;
      }
      const ratio = new Array(useDates.length).fill(null);
      for (let i = mode.normLen; i < useDates.length; i++) {
        const now = raw[i];
        const past = raw[i - mode.normLen];
        if (now == null || past == null || !past) continue;
        ratio[i] = (now / past) * 100.0;
      }
      const ratioEma = ema(ratio, mode.emaLen);
      const secRocS = roc(secCl, mode.rocS);
      const secRocM = roc(secCl, mode.rocM);
      const secRocL = roc(secCl, mode.rocL);

      const lastR = lastFinite(ratio);
      if (!lastR) continue;
      const i = lastR.i;
      const ratioNow = lastR.v;
      const emaNow = ratioEma[i];
      const ratioUp = emaNow != null ? ratioNow > emaNow : null;
      const priceRocM = secRocM[i];
      const priceUp = priceRocM != null ? priceRocM > 0 : null;
      const dS = secRocS[i] != null && benchRocS[i] != null ? secRocS[i] - benchRocS[i] : null;
      const dM = secRocM[i] != null && benchRocM[i] != null ? secRocM[i] - benchRocM[i] : null;
      const dL = secRocL[i] != null && benchRocL[i] != null ? secRocL[i] - benchRocL[i] : null;
      const verdict =
        ratioUp == null || priceUp == null ? "—" : murphyVerdict(ratioUp, priceUp);
      const action = verdict === "—" ? "—" : murphyAction(verdict);

      // Хвост ratio для мини-графика (~60 точек).
      const tail = [];
      for (let j = Math.max(0, ratio.length - 80); j < ratio.length; j++) {
        if (ratio[j] != null) tail.push({ d: useDates[j], v: ratio[j] });
      }
      seriesOut[sec.short] = tail;

      rows.push({
        code: sec.code,
        short: sec.short,
        title: sec.title,
        ratio: ratioNow,
        diffS: dS,
        diffM: dM,
        diffL: dL,
        ratioUp,
        priceUp,
        verdict,
        action,
        asof: useDates[i],
      });
    }

    rows.sort((a, b) => (b.diffM == null ? -1e9 : b.diffM) - (a.diffM == null ? -1e9 : a.diffM));
    let best = null;
    let worst = null;
    for (const r of rows) {
      if (r.diffM == null) continue;
      if (!best || r.diffM > best.diffM) best = r;
      if (!worst || r.diffM < worst.diffM) worst = r;
    }

    return {
      ok: true,
      mode,
      benchmark: bench,
      rows,
      series: seriesOut,
      best,
      worst,
      asOf: rows[0] && rows[0].asof,
      leaders: [],
    };
  }

  /**
   * Лучшие акции внутри каждого сектора (Murphy vs индекс сектора).
   * Берём topN по diffM среди строк с валидным вердиктом.
   */
  function computeMurphySectorLeaders(rootPack, modeId, topN) {
    const n = Math.max(1, (topN | 0) || 3);
    const drilldowns = (rootPack && rootPack.drilldowns) || {};
    const sectors = (rootPack && rootPack.sectors) || [];
    const out = [];
    for (const sec of sectors) {
      const pack = drilldowns[sec.code];
      if (!pack || !pack.dates || !pack.closes) {
        out.push({
          code: sec.code,
          short: sec.short,
          title: sec.title,
          benchmark: sec.code,
          leaders: [],
          missing: true,
        });
        continue;
      }
      const mur = computeMurphy(pack, modeId);
      const leaders = (mur.rows || [])
        .filter((r) => r.diffM != null && r.verdict !== "—")
        .slice(0, n)
        .map((r) => ({
          code: r.code,
          short: r.short,
          title: r.title,
          ratio: r.ratio,
          diffM: r.diffM,
          verdict: r.verdict,
          action: r.action,
        }));
      out.push({
        code: sec.code,
        short: sec.short,
        title: sec.title,
        benchmark: mur.benchmark || pack.benchmark || sec.code,
        leaders,
        missing: false,
        asOf: mur.asOf,
      });
    }
    return out;
  }

  function sctrVerdict(score) {
    if (score == null || !Number.isFinite(score)) return "—";
    if (score >= SCTR_THRESH.leader) return "ЛИДЕР";
    if (score >= SCTR_THRESH.strong) return "СИЛЬНЫЙ";
    if (score >= SCTR_THRESH.above) return "ВЫШЕ СРЕДН";
    if (score >= SCTR_THRESH.below) return "НЕЙТР";
    if (score >= SCTR_THRESH.weak) return "НИЖЕ СРЕДН";
    if (score >= SCTR_THRESH.loser) return "СЛАБЫЙ";
    return "АУТСАЙДЕР";
  }

  function sctrVerdictColor(v) {
    if (v === "ЛИДЕР") return "#0e7c3a";
    if (v === "СИЛЬНЫЙ") return "#2ecc71";
    if (v === "ВЫШЕ СРЕДН") return "#16a085";
    if (v === "НЕЙТР") return "#7f8c8d";
    if (v === "НИЖЕ СРЕДН") return "#e67e22";
    if (v === "СЛАБЫЙ") return "#e74c3c";
    if (v === "АУТСАЙДЕР") return "#8b0000";
    return "#5d6d7e";
  }

  function sctrTrend(d) {
    if (d == null || !Number.isFinite(d)) return "—";
    if (d >= 5) return "↑↑↑";
    if (d >= 2) return "↑↑";
    if (d >= 0.5) return "↑";
    if (d <= -5) return "↓↓↓";
    if (d <= -2) return "↓↓";
    if (d <= -0.5) return "↓";
    return "→";
  }

  function rsScoreFromDiff(diff) {
    if (diff == null || !Number.isFinite(diff)) return null;
    return clamp01((diff + 30.0) * 1.6667);
  }

  /** Ядро SCTR + ряд для delta (Pine f_sctr_core + RS). */
  function sctrSeries(closes, benchCloses, mode) {
    const n = Math.min(closes.length, benchCloses.length);
    const cl = closes.slice(0, n);
    const bc = benchCloses.slice(0, n);
    // Считаем только валидные точки с конца — короткие IPO/листинг ужимают окна.
    let valid = 0;
    for (let i = 0; i < n; i++) {
      if (cl[i] != null && Number.isFinite(cl[i]) && bc[i] != null && Number.isFinite(bc[i]) && bc[i]) {
        valid += 1;
      }
    }
    const emaLong = Math.min(mode.emaLong, Math.max(20, valid - 30));
    const emaMed = Math.min(mode.emaMed, Math.max(10, Math.floor(emaLong / 4)));
    const rocLong = Math.min(mode.rocLong, Math.max(10, valid - 40));
    const rocMed = Math.min(mode.rocMed, Math.max(5, Math.floor(rocLong / 4)));
    const rsLen = Math.min(mode.rsLen, Math.max(10, valid - 20));
    if (valid < 40) return new Array(n).fill(null);

    const emaL = ema(cl, emaLong);
    const emaM = ema(cl, emaMed);
    const rocL = roc(cl, rocLong);
    const rocM = roc(cl, rocMed);
    const ema12 = ema(cl, 12);
    const ema26 = ema(cl, 26);
    const ppo = new Array(n).fill(null);
    for (let i = 0; i < n; i++) {
      if (ema12[i] == null || ema26[i] == null || !ema26[i]) continue;
      ppo[i] = ((ema12[i] - ema26[i]) / ema26[i]) * 100.0;
    }
    const ppoSig = ema(ppo, 9);
    const rsiV = rsi(cl, mode.rsiLen);
    const secRocRs = roc(cl, rsLen);
    const benchRocRs = roc(bc, rsLen);
    const out = new Array(n).fill(null);

    for (let i = 0; i < n; i++) {
      const c = cl[i];
      if (c == null || !Number.isFinite(c)) continue;
      if (emaL[i] == null || !emaL[i]) continue;
      const distLong = ((c - emaL[i]) / emaL[i]) * 100.0;
      const posLong = clamp01((distLong + 25.0) * 2.0);
      if (rocL[i] == null) continue;
      const posRocL = clamp01((rocL[i] + 40.0) * 1.25);
      if (emaM[i] == null || !emaM[i]) continue;
      const distMed = ((c - emaM[i]) / emaM[i]) * 100.0;
      const posMed = clamp01((distMed + 15.0) * 3.333);
      if (rocM[i] == null) continue;
      const posRocM = clamp01((rocM[i] + 15.0) * 3.333);
      if (ppo[i] == null || ppoSig[i] == null) continue;
      const ppoHist = ppo[i] - ppoSig[i];
      const posPpo = clamp01((ppoHist + 2.0) * 25.0);
      if (rsiV[i] == null) continue;
      const posRsi = rsiV[i];
      const core =
        0.3 * posLong +
        0.15 * posRocL +
        0.15 * posMed +
        0.15 * posRocM +
        0.05 * posPpo +
        0.05 * posRsi;
      let rsDiff = null;
      if (secRocRs[i] != null && benchRocRs[i] != null) rsDiff = secRocRs[i] - benchRocRs[i];
      const rsPart = rsScoreFromDiff(rsDiff);
      if (rsPart == null) continue;
      out[i] = core + 0.15 * rsPart;
    }
    return out;
  }

  /**
   * SCTR ранги по pack (сектора или акции в drilldown).
   * Бенчмарк — pack.benchmark (IMOEX или индекс сектора).
   */
  function computeSctr(pack, modeId) {
    const mode = SCTR_MODES[modeId] || SCTR_MODES.tactical;
    const { dates, closes, bench } = alignSeries(pack);
    const sectors = pack.sectors || [];
    if (!dates.length || !bench || !closes[bench]) {
      return { ok: false, mode, rows: [], moneyIn: null, moneyOut: null };
    }

    let useDates = dates;
    let benchCl = closes[bench].slice();
    const memberCloses = {};
    if (mode.tf === "W") {
      const wb = resample(dates, closes[bench], "W");
      useDates = wb.dates;
      benchCl = wb.closes;
      for (const sec of sectors) {
        const ws = resample(dates, closes[sec.code] || [], "W");
        const map = new Map();
        for (let i = 0; i < ws.dates.length; i++) map.set(ws.dates[i], ws.closes[i]);
        memberCloses[sec.code] = useDates.map((d) => (map.has(d) ? map.get(d) : null));
      }
    } else {
      for (const sec of sectors) memberCloses[sec.code] = (closes[sec.code] || []).slice();
    }

    const rows = [];
    const seriesOut = {};
    for (const sec of sectors) {
      const secCl = memberCloses[sec.code] || [];
      const sctr = sctrSeries(secCl, benchCl, mode);
      const last = lastFinite(sctr);
      if (!last) continue;
      const i = last.i;
      const score = last.v;
      const pastIdx = i - mode.deltaPeriod;
      const past = pastIdx >= 0 ? sctr[pastIdx] : null;
      const delta = past != null ? score - past : null;
      const verdict = sctrVerdict(score);
      const tail = [];
      for (let j = Math.max(0, sctr.length - 80); j < sctr.length; j++) {
        if (sctr[j] != null) tail.push({ d: useDates[j], v: sctr[j] });
      }
      seriesOut[sec.short] = tail;
      rows.push({
        code: sec.code,
        short: sec.short,
        title: sec.title,
        sctr: score,
        delta,
        trend: sctrTrend(delta),
        verdict,
        asof: useDates[i],
      });
    }

    rows.sort((a, b) => (b.sctr == null ? -1e9 : b.sctr) - (a.sctr == null ? -1e9 : a.sctr));
    let moneyIn = null;
    let moneyOut = null;
    for (const r of rows) {
      if (r.delta == null) continue;
      if (!moneyIn || r.delta > moneyIn.delta) moneyIn = r;
      if (!moneyOut || r.delta < moneyOut.delta) moneyOut = r;
    }

    return {
      ok: true,
      mode,
      benchmark: bench,
      rows,
      series: seriesOut,
      moneyIn,
      moneyOut,
      asOf: rows[0] && rows[0].asof,
      thresholds: SCTR_THRESH,
    };
  }

  function stdev(arr, len) {
    const out = new Array(arr.length).fill(null);
    const p = Math.max(2, len | 0);
    for (let i = p - 1; i < arr.length; i++) {
      let sum = 0;
      let cnt = 0;
      for (let j = i - p + 1; j <= i; j++) {
        const v = arr[j];
        if (v != null && Number.isFinite(v)) {
          sum += v;
          cnt += 1;
        }
      }
      if (cnt < p) continue;
      const mean = sum / cnt;
      let ss = 0;
      for (let j = i - p + 1; j <= i; j++) {
        const v = arr[j];
        const d = v - mean;
        ss += d * d;
      }
      const s = Math.sqrt(ss / cnt);
      // Пол нуля: иначе RS-Mom ≈ const → stdev≈0 → точка пропадает (в Pine уходит в ±∞).
      out[i] = Math.max(s, 1e-6);
    }
    return out;
  }

  /** Дневные close → последняя сессия ISO-недели / календарного месяца. */
  function resample(dates, closes, mode) {
    const outDates = [];
    const outCloses = [];
    let bucket = null;
    let lastD = null;
    let lastC = null;
    const keyOf = (d) => {
      if (mode === "M") return d.slice(0, 7);
      // ISO week: Thursday-based year-week
      const dt = new Date(d + "T12:00:00Z");
      const day = dt.getUTCDay() || 7;
      dt.setUTCDate(dt.getUTCDate() + 4 - day);
      const yearStart = new Date(Date.UTC(dt.getUTCFullYear(), 0, 1));
      const week = Math.ceil(((dt - yearStart) / 86400000 + 1) / 7);
      return `${dt.getUTCFullYear()}-W${String(week).padStart(2, "0")}`;
    };
    for (let i = 0; i < dates.length; i++) {
      const c = closes[i];
      if (c == null || !Number.isFinite(c)) continue;
      const k = keyOf(dates[i]);
      if (bucket == null) bucket = k;
      if (k !== bucket) {
        if (lastD != null) {
          outDates.push(lastD);
          outCloses.push(lastC);
        }
        bucket = k;
      }
      lastD = dates[i];
      lastC = c;
    }
    if (lastD != null) {
      outDates.push(lastD);
      outCloses.push(lastC);
    }
    return { dates: outDates, closes: outCloses };
  }

  /**
   * RS-Ratio / RS-Momentum (нормированные), как в Pine f_rs.
   * Возвращает { x:[], y:[], dates:[] }.
   */
  function computeRs(secCloses, benchCloses, dates, opts) {
    const o = Object.assign({}, DEFAULTS, opts || {});
    const n = Math.min(secCloses.length, benchCloses.length, dates.length);
    // На коротких M-рядах ISS (~60–70 мес.) слегка ужимаем norm, иначе y/x так и не появятся.
    const warm = (o.ratioLen | 0) + (o.momLen | 0);
    const normLen = Math.min(
      o.normLen | 0,
      Math.max(20, n - warm)
    );
    const rsRaw = new Array(n).fill(null);
    for (let i = 0; i < n; i++) {
      const s = secCloses[i];
      const b = benchCloses[i];
      if (s == null || b == null || !b) continue;
      rsRaw[i] = (s / b) * 100.0;
    }
    const rsSma = sma(rsRaw, o.ratioLen);
    const rsRatio = new Array(n).fill(null);
    for (let i = 0; i < n; i++) {
      if (rsRaw[i] == null || rsSma[i] == null || !rsSma[i]) continue;
      rsRatio[i] = (100.0 * rsRaw[i]) / rsSma[i];
    }
    const momSma = sma(rsRatio, o.momLen);
    const rsMom = new Array(n).fill(null);
    for (let i = 0; i < n; i++) {
      if (rsRatio[i] == null || momSma[i] == null || !momSma[i]) continue;
      rsMom[i] = (100.0 * rsRatio[i]) / momSma[i];
    }
    const rDev = rsRatio.map((v) => (v == null ? null : v - 100.0));
    const mDev = rsMom.map((v) => (v == null ? null : v - 100.0));
    const rSd = stdev(rDev, normLen);
    const mSd = stdev(mDev, normLen);
    const x = new Array(n).fill(null);
    const y = new Array(n).fill(null);
    for (let i = 0; i < n; i++) {
      if (rDev[i] != null && rSd[i] != null) x[i] = rDev[i] / rSd[i];
      if (mDev[i] != null && mSd[i] != null) y[i] = mDev[i] / mSd[i];
    }
    return { x, y, dates: dates.slice(0, n) };
  }

  function quadrant(x, y) {
    if (x == null || y == null || !Number.isFinite(x) || !Number.isFinite(y)) return null;
    if (x > 0 && y > 0) return "Lead";
    if (x > 0 && y < 0) return "Weaken";
    if (x < 0 && y < 0) return "Lag";
    return "Improve";
  }

  function quadShort(q) {
    return q === "Lead" ? "LEAD" : q === "Weaken" ? "WEAK" : q === "Lag" ? "LAG" : q === "Improve" ? "IMPR" : "—";
  }

  function verdictLong(qM, qW) {
    if (qM === "Lead" && qW === "Lead") return "СИЛЬНЫЙ BUY";
    if (qM === "Lead" && qW === "Improve") return "BUY";
    if (qM === "Improve" && qW === "Lead") return "BUY";
    if (qM === "Lead" && qW === "Weaken") return "HOLD откат";
    if (qM === "Improve" && qW === "Improve") return "ACCUM";
    if (qM === "Lead" && qW === "Lag") return "WATCH разворот";
    if (qM === "Weaken" && qW === "Weaken") return "TRIM";
    if (qM === "Weaken" && qW === "Lead") return "HOLD старший слаб";
    if (qM === "Lag" && qW === "Lag") return "СИЛЬНЫЙ SELL";
    if (qM === "Lag" && qW === "Improve") return "WATCH разворот";
    if (qM === "Lag" && qW === "Lead") return "WATCH разворот";
    if (qM === "Improve" && qW === "Lag") return "AVOID";
    if (qM === "Improve" && qW === "Weaken") return "AVOID";
    if (qM === "Weaken" && qW === "Lag") return "AVOID";
    return "HOLD";
  }

  function verdictWeek(qW, qD) {
    if (qW === "Lead" && qD === "Lead") return "BUY DIP+";
    if (qW === "Lead" && qD === "Weaken") return "BUY DIP";
    if (qW === "Lead" && qD === "Improve") return "BUY";
    if (qW === "Lead" && qD === "Lag") return "WAIT откат";
    if (qW === "Improve" && qD === "Lead") return "BUY ранний";
    if (qW === "Improve" && qD === "Lag") return "WAIT";
    if (qW === "Improve" && qD === "Weaken") return "WAIT";
    if (qW === "Improve" && qD === "Improve") return "ACCUM";
    if (qW === "Weaken" && qD === "Lead") return "TRIM отскок";
    if (qW === "Weaken" && qD === "Weaken") return "TRIM";
    if (qW === "Weaken" && qD === "Lag") return "SELL";
    if (qW === "Weaken" && qD === "Improve") return "WAIT";
    if (qW === "Lag" && qD === "Lag") return "SELL/AVOID";
    if (qW === "Lag" && qD === "Lead") return "AVOID ловушка";
    if (qW === "Lag" && qD === "Improve") return "WATCH";
    if (qW === "Lag" && qD === "Weaken") return "AVOID";
    return "HOLD";
  }

  function confluence(qM, qW, qD) {
    const bull =
      (qM === "Lead" || qM === "Improve" ? 1 : 0) +
      (qW === "Lead" || qW === "Improve" ? 1 : 0) +
      (qD === "Lead" || qD === "Improve" ? 1 : 0);
    const bear =
      (qM === "Lag" || qM === "Weaken" ? 1 : 0) +
      (qW === "Lag" || qW === "Weaken" ? 1 : 0) +
      (qD === "Lag" || qD === "Weaken" ? 1 : 0);
    if (bull === 3) return "BULL 3/3";
    if (bear === 3) return "BEAR 3/3";
    if (bull === 2) return "BULL 2/3";
    if (bear === 2) return "BEAR 2/3";
    return "MIX";
  }

  function lastValidPair(xArr, yArr, dates) {
    for (let i = xArr.length - 1; i >= 0; i--) {
      if (xArr[i] != null && yArr[i] != null) {
        return { x: xArr[i], y: yArr[i], date: dates[i], i };
      }
    }
    return null;
  }

  function tailPairs(xArr, yArr, dates, len) {
    const out = [];
    let got = 0;
    for (let i = xArr.length - 1; i >= 0 && got < len; i--) {
      if (xArr[i] == null || yArr[i] == null) continue;
      out.push({ x: xArr[i], y: yArr[i], date: dates[i] });
      got += 1;
    }
    return out.reverse();
  }

  function alignSeries(pack) {
    const dates = pack.dates || [];
    const closes = pack.closes || {};
    const bench = pack.benchmark || "IMOEX";
    const benchArr = closes[bench] || [];
    return { dates, closes, bench, benchArr };
  }

  function scanUniverse(pack, opts) {
    const o = Object.assign({}, DEFAULTS, opts || {});
    const { dates, closes, bench, benchArr } = alignSeries(pack);
    const sectors = pack.sectors || [];
    const rows = [];

    for (const sec of sectors) {
      const code = sec.code;
      const secArr = closes[code] || [];
      if (!secArr.length || !benchArr.length) {
        rows.push({
          code,
          short: sec.short,
          title: sec.title,
          missing: true,
          qM: null,
          qW: null,
          qD: null,
        });
        continue;
      }

      const dPack = { dates, closes: secArr, bench: benchArr };
      const w = resample(dates, secArr, "W");
      const wb = resample(dates, benchArr, "W");
      const m = resample(dates, secArr, "M");
      const mb = resample(dates, benchArr, "M");

      // Align weekly/monthly by date intersection
      function pairAlign(aDates, aCl, bDates, bCl) {
        const mapB = new Map();
        for (let i = 0; i < bDates.length; i++) mapB.set(bDates[i], bCl[i]);
        const d = [];
        const sa = [];
        const sb = [];
        for (let i = 0; i < aDates.length; i++) {
          if (!mapB.has(aDates[i])) continue;
          d.push(aDates[i]);
          sa.push(aCl[i]);
          sb.push(mapB.get(aDates[i]));
        }
        return { dates: d, sec: sa, bench: sb };
      }

      const dAligned = pairAlign(dates, secArr, dates, benchArr);
      const wAligned = pairAlign(w.dates, w.closes, wb.dates, wb.closes);
      const mAligned = pairAlign(m.dates, m.closes, mb.dates, mb.closes);

      const rsD = computeRs(dAligned.sec, dAligned.bench, dAligned.dates, o);
      const rsW = computeRs(wAligned.sec, wAligned.bench, wAligned.dates, o);
      const rsM = computeRs(mAligned.sec, mAligned.bench, mAligned.dates, o);

      const lastD = lastValidPair(rsD.x, rsD.y, rsD.dates);
      const lastW = lastValidPair(rsW.x, rsW.y, rsW.dates);
      const lastM = lastValidPair(rsM.x, rsM.y, rsM.dates);

      const qD = lastD ? quadrant(lastD.x, lastD.y) : null;
      const qW = lastW ? quadrant(lastW.x, lastW.y) : null;
      const qM = lastM ? quadrant(lastM.x, lastM.y) : null;

      rows.push({
        code,
        short: sec.short,
        title: sec.title,
        missing: false,
        qM,
        qW,
        qD,
        xM: lastM && lastM.x,
        yM: lastM && lastM.y,
        xW: lastW && lastW.x,
        yW: lastW && lastW.y,
        xD: lastD && lastD.x,
        yD: lastD && lastD.y,
        asofM: lastM && lastM.date,
        asofW: lastW && lastW.date,
        asofD: lastD && lastD.date,
        tailW: tailPairs(rsW.x, rsW.y, rsW.dates, o.tailLen),
        conf: confluence(qM, qW, qD),
        vLong: verdictLong(qM, qW),
        vWeek: verdictWeek(qW, qD),
      });
    }

    const summary = {
      buy: [],
      accum: [],
      wait: [],
      trim: [],
      sell: [],
    };
    for (const r of rows) {
      if (r.missing) continue;
      if (r.conf === "BULL 3/3") summary.buy.push(r.short);
      else if (r.conf === "BULL 2/3") summary.accum.push(r.short);
      else if (r.conf === "MIX") summary.wait.push(r.short);
      else if (r.conf === "BEAR 2/3") summary.trim.push(r.short);
      else if (r.conf === "BEAR 3/3") summary.sell.push(r.short);
    }

    const result = {
      ok: true,
      asOf: new Date().toISOString(),
      benchmark: bench,
      universe: pack.universe || RRG.universeId,
      opts: o,
      rows,
      summary,
      note: pack.note || "",
    };
    // lastScan пишет только runScan: фоновый scanUniverse (радар P/S)
    // не должен считаться уже отрисованной вкладкой.
    return result;
  }

  function escapeHtml(s) {
    return String(s == null ? "" : s)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function verdictClass(v) {
    const s = String(v || "");
    if (s.includes("СИЛЬНЫЙ BUY") || s.includes("BUY DIP+")) return "rrg-v--strong-buy";
    if (s.includes("BUY") || s.includes("ACCUM")) return "rrg-v--buy";
    if (s.includes("СИЛЬНЫЙ SELL") || s.includes("SELL/AVOID")) return "rrg-v--strong-sell";
    if (s.includes("SELL") || s.includes("AVOID")) return "rrg-v--sell";
    if (s.includes("TRIM")) return "rrg-v--trim";
    if (s.includes("WATCH") || s.includes("WAIT")) return "rrg-v--watch";
    return "rrg-v--hold";
  }

  function confClass(c) {
    if (c === "BULL 3/3") return "rrg-c--b3";
    if (c === "BULL 2/3") return "rrg-c--b2";
    if (c === "BEAR 3/3") return "rrg-c--s3";
    if (c === "BEAR 2/3") return "rrg-c--s2";
    return "rrg-c--mix";
  }

  function renderTable(result) {
    const body = document.getElementById("rrgTableBody");
    if (!body) return;
    const rows = (result && result.rows) || [];
    const drillable = RRG.viewLevel === "market";
    body.innerHTML = rows
      .map((r) => {
        if (r.missing) {
          return (
            `<tr><td>${escapeHtml(r.title)}</td><td class="mono">${escapeHtml(r.short)}</td>` +
            `<td colspan="6" class="rrg-miss">нет ряда ISS</td></tr>`
          );
        }
        const stockOpen = !drillable && r.short
          ? ` class="rrg-row--ticker" data-open-ticker="${escapeHtml(r.short)}" title="Открыть свечи ${escapeHtml(r.short)}"`
          : "";
        const trCls = drillable
          ? ` class="rrg-row--drill" data-rrg-sector="${escapeHtml(r.code)}" title="Открыть RRG акций сектора"`
          : stockOpen;
        const nameCell = drillable
          ? `<td class="rrg-name-drill">${escapeHtml(r.title)} <span class="rrg-drill-hint">↘</span></td>`
          : `<td>${escapeHtml(r.title)}</td>`;
        const tickerCell = !drillable && r.short
          ? `<td class="mono"><button type="button" class="ticker-link" data-open-ticker="${escapeHtml(r.short)}">${escapeHtml(r.short)}</button></td>`
          : `<td class="mono">${escapeHtml(r.short)}</td>`;
        return (
          `<tr${trCls}>` +
          nameCell +
          tickerCell +
          `<td><span class="rrg-q" style="background:${QUAD_COLORS[r.qM] || "#777"}">${quadShort(r.qM)}</span></td>` +
          `<td><span class="rrg-q" style="background:${QUAD_COLORS[r.qW] || "#777"}">${quadShort(r.qW)}</span></td>` +
          `<td><span class="rrg-q" style="background:${QUAD_COLORS[r.qD] || "#777"}">${quadShort(r.qD)}</span></td>` +
          `<td><span class="rrg-c ${confClass(r.conf)}">${escapeHtml(r.conf)}</span></td>` +
          `<td><span class="rrg-v ${verdictClass(r.vLong)}">${escapeHtml(r.vLong)}</span></td>` +
          `<td><span class="rrg-v ${verdictClass(r.vWeek)}">${escapeHtml(r.vWeek)}</span></td>` +
          `</tr>`
        );
      })
      .join("");
  }

  function renderSummary(result) {
    const el = document.getElementById("rrgSummary");
    if (!el) return;
    const s = (result && result.summary) || {};
    const cell = (label, list, cls) =>
      `<div class="rrg-sum-row ${cls}"><div class="rrg-sum-k">${label}</div>` +
      `<div class="rrg-sum-v">${list && list.length ? escapeHtml(list.join(", ")) : "—"}</div>` +
      `<div class="rrg-sum-n">${list ? list.length : 0}</div></div>`;
    el.innerHTML =
      cell("ПОКУПАЙ · BULL 3/3", s.buy, "rrg-sum--buy") +
      cell("АККУМУЛИРОВАТЬ · BULL 2/3", s.accum, "rrg-sum--accum") +
      cell("ЖДАТЬ · MIX", s.wait, "rrg-sum--wait") +
      cell("СОКРАТИТЬ · BEAR 2/3", s.trim, "rrg-sum--trim") +
      cell("ШОРТ / ИЗБЕГАТЬ · BEAR 3/3", s.sell, "rrg-sum--sell");
  }

  function renderChart(result) {
    const host = document.getElementById("rrgChart");
    if (!host) return;
    const scale = num((document.getElementById("rrgPlotScale") || {}).value) || DEFAULTS.plotScale;
    const W = Math.max(320, host.clientWidth || 640);
    const H = 420;
    const pad = 36;
    const x0 = pad;
    const y0 = pad;
    const x1 = W - pad;
    const y1 = H - pad;
    const mapX = (x) => x0 + ((x + scale) / (2 * scale)) * (x1 - x0);
    const mapY = (y) => y1 - ((y + scale) / (2 * scale)) * (y1 - y0);

    const cx = mapX(0);
    const cy = mapY(0);
    let svg =
      `<svg viewBox="0 0 ${W} ${H}" width="100%" height="${H}" class="rrg-svg" role="img" aria-label="Weekly RRG">` +
      `<rect x="${x0}" y="${y0}" width="${x1 - x0}" height="${y1 - y0}" class="rrg-frame"/>` +
      `<line x1="${cx}" y1="${y0}" x2="${cx}" y2="${y1}" class="rrg-axis"/>` +
      `<line x1="${x0}" y1="${cy}" x2="${x1}" y2="${cy}" class="rrg-axis"/>` +
      `<text x="${mapX(scale * 0.55)}" y="${mapY(scale * 0.85)}" class="rrg-quad-label" fill="${QUAD_COLORS.Lead}">LEAD</text>` +
      `<text x="${mapX(scale * 0.55)}" y="${mapY(-scale * 0.85)}" class="rrg-quad-label" fill="${QUAD_COLORS.Weaken}">WEAKEN</text>` +
      `<text x="${mapX(-scale * 0.55)}" y="${mapY(-scale * 0.85)}" class="rrg-quad-label" fill="${QUAD_COLORS.Lag}">LAG</text>` +
      `<text x="${mapX(-scale * 0.55)}" y="${mapY(scale * 0.85)}" class="rrg-quad-label" fill="${QUAD_COLORS.Improve}">IMPROVE</text>`;

    for (const r of (result && result.rows) || []) {
      if (r.missing || !r.tailW || !r.tailW.length) continue;
      const col = QUAD_COLORS[r.qW] || "#888";
      const pts = r.tailW
        .map((p) => `${mapX(Math.max(-scale, Math.min(scale, p.x))).toFixed(1)},${mapY(Math.max(-scale, Math.min(scale, p.y))).toFixed(1)}`)
        .join(" ");
      svg += `<polyline points="${pts}" fill="none" stroke="${col}" stroke-opacity="0.45" stroke-width="1.5"/>`;
      const last = r.tailW[r.tailW.length - 1];
      const lx = mapX(Math.max(-scale, Math.min(scale, last.x)));
      const ly = mapY(Math.max(-scale, Math.min(scale, last.y)));
      svg +=
        `<circle cx="${lx}" cy="${ly}" r="10" fill="${col}" stroke="#111" stroke-width="0.6"/>` +
        `<text x="${lx}" y="${ly + 3.5}" text-anchor="middle" class="rrg-dot-label">${escapeHtml(r.short)}</text>`;
    }
    svg += `</svg>`;
    host.innerHTML = svg;
  }

  function fmtPct(v, digits) {
    if (v == null || !Number.isFinite(v)) return "—";
    const d = digits == null ? 1 : digits;
    const s = v.toFixed(d);
    return (v >= 0 ? "+" : "") + s + "%";
  }

  function fmtNum(v, digits) {
    if (v == null || !Number.isFinite(v)) return "—";
    return v.toFixed(digits == null ? 1 : digits);
  }

  function lineColor(short) {
    if (LINE_COLORS[short]) return LINE_COLORS[short];
    let h = 0;
    const s = String(short || "");
    for (let i = 0; i < s.length; i++) h = (h * 31 + s.charCodeAt(i)) >>> 0;
    const hue = h % 360;
    return `hsl(${hue} 55% 48%)`;
  }

  function ratioBg(rt) {
    if (rt == null) return "#34495e";
    if (rt >= 105) return "#0e7c3a";
    if (rt >= 100) return "#16a085";
    if (rt >= 95) return "#c0392b";
    return "#8b0000";
  }

  function signedClass(v) {
    if (v == null || !Number.isFinite(v)) return "num-flat";
    if (v > 0) return "num-up";
    if (v < 0) return "num-down";
    return "num-flat";
  }

  function badgeHtml(text, color) {
    if (!text || text === "—") return "—";
    return `<span class="rrg-badge" style="--badge:${color}">${escapeHtml(text)}</span>`;
  }

  function wireLineHighlight(chartHost, tableBody) {
    if (!chartHost || !tableBody) return;
    const apply = (key) => {
      chartHost.querySelectorAll("[data-line]").forEach((el) => {
        const on = !key || el.getAttribute("data-line") === key;
        el.classList.toggle("is-dim", !!key && !on);
        el.classList.toggle("is-hot", !!key && on);
      });
      tableBody.querySelectorAll("tr[data-line-key]").forEach((tr) => {
        const on = !key || tr.getAttribute("data-line-key") === key;
        tr.classList.toggle("is-line-hot", !!key && on);
        tr.classList.toggle("is-line-dim", !!key && !on);
      });
      chartHost.querySelectorAll(".murphy-leg-item[data-line]").forEach((el) => {
        const on = !key || el.getAttribute("data-line") === key;
        el.classList.toggle("is-dim", !!key && !on);
        el.classList.toggle("is-hot", !!key && on);
      });
    };
    if (!tableBody.dataset.lineHoverWired) {
      tableBody.dataset.lineHoverWired = "1";
      tableBody.addEventListener("mouseover", (ev) => {
        const tr = ev.target && ev.target.closest ? ev.target.closest("tr[data-line-key]") : null;
        if (!tr || !tableBody.contains(tr)) return;
        apply(tr.getAttribute("data-line-key"));
      });
      tableBody.addEventListener("mouseleave", () => apply(null));
    }
    if (!chartHost.dataset.lineHoverWired) {
      chartHost.dataset.lineHoverWired = "1";
      chartHost.addEventListener("mouseover", (ev) => {
        const hit = ev.target && ev.target.closest ? ev.target.closest("[data-line]") : null;
        if (!hit || !chartHost.contains(hit)) return;
        apply(hit.getAttribute("data-line"));
      });
      chartHost.addEventListener("mouseleave", () => apply(null));
    }
  }

  function renderMurphy(result) {
    const body = document.getElementById("murphyTableBody");
    const modeEl = document.getElementById("murphyModeLabel");
    const footBest = document.getElementById("murphyBest");
    const footWorst = document.getElementById("murphyWorst");
    const thS = document.getElementById("murphyThS");
    const thM = document.getElementById("murphyThM");
    const thL = document.getElementById("murphyThL");
    const entity = document.getElementById("murphyColEntity");
    if (!body) return;

    const mode = (result && result.mode) || MURPHY_MODES[RRG.murphyMode] || MURPHY_MODES.tactical;
    if (modeEl) modeEl.textContent = `${mode.label}  ·  ${mode.hint}`;
    if (thS) thS.textContent = mode.periodS;
    if (thM) thM.textContent = mode.periodM;
    if (thL) thL.textContent = mode.periodL;
    if (entity) entity.textContent = RRG.viewLevel === "sector" ? "Бумага" : "Сектор";

    const rows = (result && result.rows) || [];
    body.innerHTML = rows
      .map((r, idx) => {
        const rank =
          idx === 0 ? "1" : idx === 1 ? "2" : idx === 2 ? "3" : String(idx + 1);
        const rankCls =
          idx === 0 ? "murphy-rank--1" : idx === 1 ? "murphy-rank--2" : idx === 2 ? "murphy-rank--3" : "";
        const vCol = murphyColor(r.verdict);
        const lineKey = r.short || r.code || "";
        const tickerTd =
          RRG.viewLevel === "sector" && r.short
            ? `<td class="mono" title="${escapeHtml(r.title)}"><button type="button" class="ticker-link" data-open-ticker="${escapeHtml(r.short)}">${escapeHtml(r.short)}</button></td>`
            : `<td class="mono" title="${escapeHtml(r.title)}">${escapeHtml(r.short)}</td>`;
        const trOpen =
          RRG.viewLevel === "sector" && r.short
            ? ` data-open-ticker="${escapeHtml(r.short)}" title="Открыть свечи ${escapeHtml(r.short)}"`
            : "";
        return (
          `<tr data-line-key="${escapeHtml(lineKey)}"${trOpen}>` +
          `<td class="murphy-rank ${rankCls}">${rank}</td>` +
          tickerTd +
          `<td class="murphy-ratio mono">${fmtNum(r.ratio, 1)}</td>` +
          `<td class="murphy-diff mono ${signedClass(r.diffS)}">${fmtPct(r.diffS, 1)}</td>` +
          `<td class="murphy-diff mono ${signedClass(r.diffM)}">${fmtPct(r.diffM, 1)}</td>` +
          `<td class="murphy-diff mono ${signedClass(r.diffL)}">${fmtPct(r.diffL, 1)}</td>` +
          `<td class="murphy-verdict">${badgeHtml(r.verdict, vCol)}</td>` +
          `<td class="murphy-verdict">${badgeHtml(r.action, vCol)}</td>` +
          `</tr>`
        );
      })
      .join("");

    const pm = mode.periodM;
    if (footBest) {
      if (result && result.best) {
        footBest.textContent =
          `СИЛЬНЕЕ РЫНКА: ${result.best.short} (${fmtPct(result.best.diffM, 1)} за ${pm})`;
      } else footBest.textContent = "СИЛЬНЕЕ РЫНКА: —";
    }
    if (footWorst) {
      if (result && result.worst) {
        footWorst.textContent =
          `СЛАБЕЕ РЫНКА: ${result.worst.short} (${fmtPct(result.worst.diffM, 1)} за ${pm})`;
      } else footWorst.textContent = "СЛАБЕЕ РЫНКА: —";
    }

    renderMurphyChart(result);
    renderMurphyLeaders(result);
  }

  function renderMurphyLeaders(result) {
    const host = document.getElementById("murphyLeaders");
    if (!host) return;
    const groups = (result && result.leaders) || [];
    if (RRG.viewLevel !== "market" || !groups.length) {
      host.hidden = true;
      host.innerHTML = "";
      return;
    }
    host.hidden = false;
    const mode = (result && result.mode) || MURPHY_MODES[RRG.murphyMode] || MURPHY_MODES.tactical;
    const cards = groups
      .map((g) => {
        const rows =
          g.missing || !g.leaders.length
            ? `<div class="murphy-lead-empty">нет рядов ISS</div>`
            : g.leaders
                .map((r, i) => {
                  const vCol = murphyColor(r.verdict);
                  return (
                    `<div class="murphy-lead-row" data-open-ticker="${escapeHtml(r.short)}" title="Открыть свечи ${escapeHtml(r.title || r.short)}">` +
                    `<span class="murphy-lead-rank">${i + 1}</span>` +
                    `<button type="button" class="mono murphy-lead-ticker ticker-link" data-open-ticker="${escapeHtml(r.short)}" title="Открыть свечи ${escapeHtml(r.title || r.short)}">${escapeHtml(r.short)}</button>` +
                    `<span class="murphy-lead-diff mono ${signedClass(r.diffM)}">${fmtPct(r.diffM, 1)}</span>` +
                    `${badgeHtml(r.verdict, vCol)}` +
                    `</div>`
                  );
                })
                .join("");
        return (
          `<div class="murphy-lead-card" data-sector="${escapeHtml(g.code)}">` +
          `<button type="button" class="murphy-lead-head" data-rrg-sector="${escapeHtml(g.code)}" title="Открыть RRG акций">` +
          `<span class="murphy-lead-sec">${escapeHtml(g.short)}</span>` +
          `<span class="murphy-lead-title">${escapeHtml(g.title)}</span>` +
          `<span class="murphy-lead-go">↘</span>` +
          `</button>` +
          `<div class="murphy-lead-body">${rows}</div>` +
          `</div>`
        );
      })
      .join("");
    host.innerHTML =
      `<div class="murphy-lead-cap">Лучшие акции внутри сектора · vs индекс сектора · ${escapeHtml(mode.periodM)}</div>` +
      `<div class="murphy-lead-grid">${cards}</div>`;
  }

  function renderMurphyChart(result) {
    const host = document.getElementById("murphyChart");
    if (!host) return;
    const series = (result && result.series) || {};
    const keys = Object.keys(series);
    if (!keys.length) {
      host.innerHTML = `<div class="murphy-empty">Нет данных для линий ratio</div>`;
      return;
    }

    let minV = 100;
    let maxV = 100;
    let maxN = 0;
    for (const k of keys) {
      const arr = series[k] || [];
      maxN = Math.max(maxN, arr.length);
      for (const p of arr) {
        if (p.v < minV) minV = p.v;
        if (p.v > maxV) maxV = p.v;
      }
    }
    const padY = Math.max(2, (maxV - minV) * 0.08);
    minV -= padY;
    maxV += padY;
    if (maxV - minV < 4) {
      minV = 98;
      maxV = 102;
    }

    const W = Math.max(320, host.clientWidth || 640);
    const H = 180;
    const padL = 40;
    const padR = 12;
    const padT = 14;
    const padB = 24;
    const x0 = padL;
    const y0 = padT;
    const x1 = W - padR;
    const y1 = H - padB;
    const mapX = (i, n) => x0 + (n <= 1 ? 0 : (i / (n - 1)) * (x1 - x0));
    const mapY = (v) => y1 - ((v - minV) / (maxV - minV)) * (y1 - y0);

    const y100 = mapY(100);
    const y110 = mapY(110);
    const y90 = mapY(90);

    let svg =
      `<svg viewBox="0 0 ${W} ${H}" width="100%" height="${H}" class="murphy-svg" role="img" aria-label="Sector ratios vs benchmark">` +
      `<rect x="${x0}" y="${y0}" width="${x1 - x0}" height="${y1 - y0}" class="murphy-frame"/>`;
    if (y110 >= y0 && y110 <= y1) {
      svg += `<line x1="${x0}" y1="${y110}" x2="${x1}" y2="${y110}" class="murphy-guide murphy-guide--up"/>`;
    }
    if (y90 >= y0 && y90 <= y1) {
      svg += `<line x1="${x0}" y1="${y90}" x2="${x1}" y2="${y90}" class="murphy-guide murphy-guide--dn"/>`;
    }
    svg +=
      `<line x1="${x0}" y1="${y100}" x2="${x1}" y2="${y100}" class="murphy-base"/>` +
      `<text x="${x0 - 6}" y="${y100 + 3}" text-anchor="end" class="murphy-axis-label">100</text>`;

    for (const k of keys) {
      const arr = series[k] || [];
      if (arr.length < 2) continue;
      const col = lineColor(k);
      const pts = arr
        .map((p, i) => `${mapX(i, arr.length).toFixed(1)},${mapY(p.v).toFixed(1)}`)
        .join(" ");
      const last = arr[arr.length - 1];
      const lx = mapX(arr.length - 1, arr.length);
      const ly = mapY(last.v);
      svg +=
        `<g class="murphy-line" data-line="${escapeHtml(k)}">` +
        `<polyline points="${pts}" fill="none" stroke="${col}" stroke-width="1.8"/>` +
        `<circle cx="${lx}" cy="${ly}" r="3.2" fill="${col}"/>` +
        `<text x="${lx - 4}" y="${ly - 6}" text-anchor="end" class="murphy-line-label" fill="${col}">${escapeHtml(k)}</text>` +
        `</g>`;
    }
    svg += `</svg>`;

    const legend = keys
      .map(
        (k) =>
          `<span class="murphy-leg-item" data-line="${escapeHtml(k)}"><i style="background:${lineColor(k)}"></i>${escapeHtml(k)}</span>`
      )
      .join("");
    host.innerHTML = svg + `<div class="murphy-legend">${legend}</div>`;
    wireLineHighlight(host, document.getElementById("murphyTableBody"));
  }

  function runMurphy() {
    const pack = getPack();
    if (!pack || !pack.dates || !pack.closes) {
      RRG.lastMurphy = null;
      renderMurphy(null);
      renderSrHandy();
      runSctr();
      return null;
    }
    const sel = document.getElementById("murphyMode");
    if (sel) RRG.murphyMode = sel.value === "long" ? "long" : "tactical";
    const result = computeMurphy(pack, RRG.murphyMode);
    // На уровне рынка — лидеры акций внутри каждого сектора (drilldowns).
    if (RRG.viewLevel === "market") {
      const root = getRootPack();
      result.leaders = computeMurphySectorLeaders(root, RRG.murphyMode, 3);
    } else {
      result.leaders = [];
    }
    RRG.lastMurphy = result;
    renderMurphy(result);
    renderSrHandy();
    runSctr();
    return result;
  }

  function renderSctrChart(result) {
    const host = document.getElementById("sctrChart");
    if (!host) return;
    const series = (result && result.series) || {};
    const keys = Object.keys(series);
    if (!keys.length) {
      host.innerHTML = `<div class="murphy-empty">Нет данных SCTR</div>`;
      return;
    }
    let minV = 0;
    let maxV = 100;
    for (const k of keys) {
      for (const p of series[k] || []) {
        if (p.v < minV) minV = p.v;
        if (p.v > maxV) maxV = p.v;
      }
    }
    minV = Math.max(0, minV - 2);
    maxV = Math.min(100, maxV + 2);
    if (maxV - minV < 10) {
      minV = 0;
      maxV = 100;
    }
    const W = Math.max(320, host.clientWidth || 640);
    const H = 180;
    const padL = 36;
    const padR = 12;
    const padT = 12;
    const padB = 22;
    const x0 = padL;
    const y0 = padT;
    const x1 = W - padR;
    const y1 = H - padB;
    const mapX = (i, n) => x0 + (n <= 1 ? 0 : (i / (n - 1)) * (x1 - x0));
    const mapY = (v) => y1 - ((v - minV) / (maxV - minV)) * (y1 - y0);
    const th = (result && result.thresholds) || SCTR_THRESH;
    let svg =
      `<svg viewBox="0 0 ${W} ${H}" width="100%" height="${H}" class="sctr-svg" role="img" aria-label="SCTR — насколько сектор или бумага технически сильнее рынка">` +
      `<rect x="${x0}" y="${y0}" width="${x1 - x0}" height="${y1 - y0}" class="murphy-frame"/>`;
    const guides = [
      [th.leader, "#2ecc71"],
      [50, "#7f8c8d"],
      [th.loser, "#e74c3c"],
    ];
    for (const [lv, col] of guides) {
      if (lv < minV || lv > maxV) continue;
      const y = mapY(lv);
      svg += `<line x1="${x0}" y1="${y}" x2="${x1}" y2="${y}" stroke="${col}" stroke-opacity="0.45" stroke-dasharray="4 4"/>`;
    }
    for (const k of keys) {
      const arr = series[k] || [];
      if (arr.length < 2) continue;
      const col = lineColor(k);
      const pts = arr
        .map((p, i) => `${mapX(i, arr.length).toFixed(1)},${mapY(p.v).toFixed(1)}`)
        .join(" ");
      const last = arr[arr.length - 1];
      svg +=
        `<g class="sctr-line" data-line="${escapeHtml(k)}">` +
        `<polyline points="${pts}" fill="none" stroke="${col}" stroke-width="1.6"/>` +
        `<text x="${mapX(arr.length - 1, arr.length) - 2}" y="${mapY(last.v) - 4}" text-anchor="end" class="murphy-line-label" fill="${col}">${escapeHtml(k)}</text>` +
        `</g>`;
    }
    svg += `</svg>`;
    host.innerHTML = svg;
    wireLineHighlight(host, document.getElementById("sctrTableBody"));
  }

  function renderSctr(result) {
    const body = document.getElementById("sctrTableBody");
    const modeEl = document.getElementById("sctrModeLabel");
    const thDelta = document.getElementById("sctrThDelta");
    const entity = document.getElementById("sctrColEntity");
    const footIn = document.getElementById("sctrMoneyIn");
    const footOut = document.getElementById("sctrMoneyOut");
    const block = document.getElementById("sctrBlock");
    if (!body) return;

    const mode = (result && result.mode) || SCTR_MODES[RRG.sctrMode] || SCTR_MODES.tactical;
    if (modeEl) modeEl.textContent = `${mode.label}  ·  ${mode.hint}`;
    if (thDelta) thDelta.textContent = mode.deltaLabel;
    if (entity) entity.textContent = RRG.viewLevel === "sector" ? "Бумага" : "Сектор";

    const drillable = RRG.viewLevel === "market";
    const rows = (result && result.rows) || [];
    body.innerHTML = rows
      .map((r, idx) => {
        const rank = String(idx + 1);
        const rankCls =
          idx === 0 ? "murphy-rank--1" : idx === 1 ? "murphy-rank--2" : idx === 2 ? "murphy-rank--3" : "";
        const vCol = sctrVerdictColor(r.verdict);
        const lineKey = r.short || r.code || "";
        const trAttrs = drillable
          ? ` class="sctr-row--drill" data-line-key="${escapeHtml(lineKey)}" data-rrg-sector="${escapeHtml(r.code)}" title="Провал: SCTR + RRG + Мёрфи по акциям"`
          : r.short
            ? ` class="sctr-row--ticker" data-line-key="${escapeHtml(lineKey)}" data-open-ticker="${escapeHtml(r.short)}" title="Открыть свечи ${escapeHtml(r.short)}"`
            : ` data-line-key="${escapeHtml(lineKey)}"`;
        const nameCell = drillable
          ? `<td class="mono sctr-name-drill">${escapeHtml(r.short)} <span class="rrg-drill-hint">↘</span></td>`
          : r.short
            ? `<td class="mono"><button type="button" class="ticker-link" data-open-ticker="${escapeHtml(r.short)}">${escapeHtml(r.short)}</button></td>`
            : `<td class="mono">${escapeHtml(r.short)}</td>`;
        const deltaTxt =
          r.delta == null ? "—" : (r.delta >= 0 ? "+" : "") + Number(r.delta).toFixed(0);
        return (
          `<tr${trAttrs}>` +
          `<td class="murphy-rank ${rankCls}">${rank}</td>` +
          nameCell +
          `<td class="murphy-ratio mono">${fmtNum(r.sctr, 0)}</td>` +
          `<td class="murphy-diff mono ${signedClass(r.delta)}">${deltaTxt}</td>` +
          `<td>${escapeHtml(r.trend)}</td>` +
          `<td class="murphy-verdict">${badgeHtml(r.verdict, vCol)}</td>` +
          `</tr>`
        );
      })
      .join("");

    const ph = mode.periodHint;
    if (footIn) {
      footIn.textContent =
        result && result.moneyIn
          ? `ВХОДЯТ ДЕНЬГИ: ${result.moneyIn.short} (${result.moneyIn.delta >= 0 ? "+" : ""}${Number(result.moneyIn.delta).toFixed(0)} ${ph})`
          : "ВХОДЯТ ДЕНЬГИ: —";
    }
    if (footOut) {
      footOut.textContent =
        result && result.moneyOut
          ? `ВЫХОДЯТ ДЕНЬГИ: ${result.moneyOut.short} (${Number(result.moneyOut.delta).toFixed(0)} ${ph})`
          : "ВЫХОДЯТ ДЕНЬГИ: —";
    }
    if (block) block.hidden = false;
    renderSctrChart(result);
  }

  function runSctr() {
    const pack = getPack();
    if (!pack || !pack.dates || !pack.closes) {
      RRG.lastSctr = null;
      renderSctr(null);
      return null;
    }
    const sel = document.getElementById("sctrMode");
    if (sel) RRG.sctrMode = sel.value === "long" ? "long" : "tactical";
    const result = computeSctr(pack, RRG.sctrMode);
    RRG.lastSctr = result;
    renderSctr(result);
    return result;
  }

  function getSrMoexPack() {
    const data =
      (typeof DATA !== "undefined" && DATA) ||
      global.DATA ||
      {};
    return data.sr_moex || null;
  }

  function srSignalClass(sig) {
    const s = String(sig || "").toUpperCase();
    if (s === "BUY+") return "sr-handy-sig--buyplus";
    if (s === "BUY") return "sr-handy-sig--buy";
    if (s === "SELL+") return "sr-handy-sig--sellplus";
    if (s === "SELL") return "sr-handy-sig--sell";
    return "sr-handy-sig--hold";
  }

  function srRowClass(sig) {
    const s = String(sig || "").toUpperCase();
    if (s === "BUY+") return "sr-handy-row--buyplus";
    if (s === "BUY") return "sr-handy-row--buy";
    if (s === "SELL+") return "sr-handy-row--sellplus";
    if (s === "SELL") return "sr-handy-row--sell";
    return "";
  }

  /** Live акции из Murphy-лидеров, иначе статический список Pine. */
  function stocksLabelForSector(code, fallback) {
    const leaders = (RRG.lastMurphy && RRG.lastMurphy.leaders) || [];
    const g = leaders.find((x) => x.code === code);
    if (g && g.leaders && g.leaders.length) {
      return {
        text: g.leaders.map((r) => r.short).join("/"),
        live: true,
      };
    }
    return { text: fallback || "—", live: false };
  }

  function renderSrHandy() {
    const block = document.getElementById("srHandyBlock");
    const body = document.getElementById("srHandyBody");
    const verdictEl = document.getElementById("srHandyVerdict");
    const cycleEl = document.getElementById("srHandyCycle");
    const noteEl = document.getElementById("srHandyNote");
    const subEl = document.getElementById("srHandySub");
    if (!block || !body) return;

    // На провале в акции компактный SR прячем — фокус на бумагах сектора.
    if (RRG.viewLevel === "sector") {
      block.hidden = true;
      return;
    }
    block.hidden = false;

    const pack = getSrMoexPack();
    const sel = document.getElementById("srHandyHorizon");
    if (sel) RRG.srHorizon = sel.value || "cycle";
    if (!pack || !pack.cycle) {
      body.innerHTML = `<tr><td colspan="6">Нет DATA.sr_moex — пересоберите dashboard.</td></tr>`;
      if (verdictEl) verdictEl.innerHTML = "";
      if (cycleEl) cycleEl.innerHTML = "";
      return;
    }

    const c = pack.cycle || {};
    const horizons = pack.horizons || {};
    const h = horizons[RRG.srHorizon] || horizons.cycle || { rows: [], label: "", top3: [] };
    const posPct = c.cycle_pos == null ? "—" : `${(100 * c.cycle_pos).toFixed(0)}%`;
    const top3 =
      (h.top3 || [])
        .map((r) => {
          const st = stocksLabelForSector(r.code || "", r.top_stocks);
          return `${r.title} (${st.text})`;
        })
        .join(", ") || "—";

    if (subEl) {
      subEl.textContent = `${pack.model || "SR MOEX v1.0"} · ${h.label || RRG.srHorizon}`;
    }
    if (verdictEl) {
      verdictEl.innerHTML =
        `<div class="sr-phase">ФАЗА: ${escapeHtml(c.phase || "—")}</div>` +
        `<div>${escapeHtml(c.recommendation || "")}</div>` +
        `<div class="sr-top3">ТОП-3: ${escapeHtml(top3)}</div>`;
    }
    if (cycleEl) {
      const dir = c.delta_dir || "—";
      cycleEl.innerHTML =
        `<div class="cell"><span class="k">RUSFAR</span><span class="v">${fmtNum(c.rate, 2)}% · ${escapeHtml(c.asof || "")}</span></div>` +
        `<div class="cell"><span class="k">Δ 60д</span><span class="v">${c.delta_60 == null ? "—" : ((c.delta_60 >= 0 ? "+" : "") + Number(c.delta_60).toFixed(2) + " п.п.")} (${fmtNum(c.delta_pct_60, 1)}%) · ${escapeHtml(dir)}</span></div>` +
        `<div class="cell"><span class="k">Позиция цикла</span><span class="v">${escapeHtml(posPct)}</span></div>` +
        `<div class="cell"><span class="k">Кривая</span><span class="v">${escapeHtml((c.curve && c.curve.shape) || "—")}</span></div>`;
    }

    body.innerHTML = (h.rows || [])
      .map((row) => {
        const st = stocksLabelForSector(row.code, row.top_stocks);
        const score =
          row.score == null || !Number.isFinite(row.score) ? "—" : Number(row.score).toFixed(2);
        const stockParts = String(st.text || "")
          .split(/[\/,\s]+/)
          .map((p) => p.trim())
          .filter(Boolean);
        const stocksHtml = stockParts.length
          ? stockParts
              .map((tk) => {
                const cls = st.live ? "live ticker-link" : "ticker-link";
                return `<button type="button" class="${cls}" data-open-ticker="${escapeHtml(tk)}" title="Открыть свечи ${escapeHtml(tk)}">${escapeHtml(tk)}</button>`;
              })
              .join(" / ")
          : "—";
        return (
          `<tr class="${srRowClass(row.signal)}">` +
          `<td>${escapeHtml(row.rank)}</td>` +
          `<td>${escapeHtml(row.title)}</td>` +
          `<td class="mono">${escapeHtml(row.alias || row.code)}</td>` +
          `<td class="mono"><strong>${score}</strong></td>` +
          `<td><span class="${srSignalClass(row.signal)}">${escapeHtml(row.signal)}</span></td>` +
          `<td class="sr-handy-stocks">${stocksHtml}</td>` +
          `</tr>`
        );
      })
      .join("");

    if (noteEl) {
      noteEl.textContent =
        `${pack.model || "SR MOEX"} · ${h.label || ""} · RS=${h.rs || "?"} / MOM=${h.mom || "?"} / ACC=${h.accel || "?"} · ` +
        `зелёные тикеры — live Murphy top-3 vs индекс сектора. Полный блок: вкладка 4.`;
    }
  }

  function readOptsFromUi() {
    const g = (id, def) => {
      const el = document.getElementById(id);
      const v = el ? num(el.value) : null;
      return v == null ? def : v;
    };
    return {
      ratioLen: g("rrgRatioLen", DEFAULTS.ratioLen) | 0,
      momLen: g("rrgMomLen", DEFAULTS.momLen) | 0,
      normLen: g("rrgNormLen", DEFAULTS.normLen) | 0,
      tailLen: g("rrgTailLen", DEFAULTS.tailLen) | 0,
      plotScale: g("rrgPlotScale", DEFAULTS.plotScale),
    };
  }

  function setStatus(msg) {
    const el = document.getElementById("rrgStatus");
    if (el) el.textContent = msg;
  }

  function getRootPack() {
    // В dashboard DATA объявлен как const — не свойство window.
    const data =
      (typeof DATA !== "undefined" && DATA) ||
      global.DATA ||
      {};
    return data.rrg || null;
  }

  /** Активный пакет: рынок или drilldown сектора. */
  function getPack() {
    const root = getRootPack();
    if (!root) return null;
    if (RRG.viewLevel === "sector" && RRG.viewSector) {
      const d = root.drilldowns && root.drilldowns[RRG.viewSector];
      if (d && d.dates && d.closes) {
        return Object.assign({}, d, {
          universe: "sector_" + RRG.viewSector,
          drillable: false,
        });
      }
    }
    return Object.assign({}, root, { drillable: true });
  }

  function updateChrome(pack) {
    const p = pack || getPack() || {};
    const title = document.getElementById("rrgTitle");
    const hint = document.getElementById("rrgHint");
    const crumb = document.getElementById("rrgBreadcrumb");
    const back = document.getElementById("rrgBackBtn");
    const col0 = document.getElementById("rrgColEntity");
    const meta = document.getElementById("rrgMeta");
    const howto = document.getElementById("rrgHowTo");
    const layer = document.getElementById("rrgLayerBlock");
    if (RRG.viewLevel === "sector") {
      if (title) title.textContent = `RRG · ${p.title || p.short || RRG.viewSector} · акции`;
      if (hint)
        hint.textContent =
          `Провал в сектор: RRG и Мёрфи по бумагам vs индекс ${p.benchmark || RRG.viewSector}.`;
      if (howto) {
        howto.setAttribute("hidden", "");
        const helpBtn = document.querySelector('button.help-q[data-help="rrgHowTo"]');
        if (helpBtn) helpBtn.setAttribute("aria-expanded", "false");
      }
      if (layer) {
        const head = layer.querySelector(".rrg-layer-head");
        if (head) head.hidden = true;
      }
      if (crumb) {
        crumb.hidden = false;
        crumb.innerHTML =
          `<button type="button" class="rrg-crumb-link" id="rrgCrumbMarket">Сектора МОЕХ</button>` +
          ` <span class="rrg-crumb-sep">/</span> ` +
          `<span>${escapeHtml(p.title || RRG.viewSector)}</span>`;
      }
      if (back) back.hidden = false;
      if (col0) col0.textContent = "Бумага";
      if (meta)
        meta.textContent =
          "Бенчмарк — индекс сектора. ← Сектора возвращает на рынок. BULL 3/3 = согласие M+W+D.";
    } else {
      if (title) title.textContent = "RRG Multi-TF · Сектора МОЕХ";
      if (hint)
        hint.textContent =
          "Четыре слоя. Сверху вниз: ① макро → ② RRG → ③ Мёрфи → ④ SCTR. Клик по сектору — подвал: SCTR/RRG/Мёрфи по акциям.";
      // howto stays collapsed under "?" — do not auto-expand on market view
      if (howto) howto.setAttribute("hidden", "");
      if (layer) {
        const head = layer.querySelector(".rrg-layer-head");
        if (head) head.hidden = false;
      }
      if (crumb) {
        crumb.hidden = true;
        crumb.innerHTML = "";
      }
      if (back) back.hidden = true;
      if (col0) col0.textContent = "Сектор";
      if (meta)
        meta.textContent =
          "LEAD / IMPROVE / WEAKEN / LAG — квадранты RRG. Нет MERETR (девелопмент есть только в ①). Источник: DATA.rrg.";
    }
  }

  function enterSector(code) {
    const root = getRootPack();
    if (!root || !root.drilldowns || !root.drilldowns[code]) {
      setStatus(`Нет drilldown для ${code}`);
      return;
    }
    RRG.viewLevel = "sector";
    RRG.viewSector = code;
    runScan();
  }

  function exitSector() {
    RRG.viewLevel = "market";
    RRG.viewSector = null;
    runScan();
  }

  function runScan() {
    const pack = getPack();
    if (!pack || !pack.dates || !pack.closes) {
      setStatus("Нет DATA.rrg — пересоберите dashboard.");
      return null;
    }
    const opts = readOptsFromUi();
    const uni = document.getElementById("rrgUniverse");
    if (uni && RRG.viewLevel === "market") {
      RRG.universeId = uni.value || pack.universe || "moex_sectors_iss";
    }
    updateChrome(pack);
    setStatus("Считаю RRG M+W+D…");
    const result = scanUniverse(pack, opts);
    result.viewLevel = RRG.viewLevel;
    result.viewSector = RRG.viewSector;
    RRG.lastScan = result;
    renderTable(result);
    renderSummary(result);
    renderChart(result);
    runMurphy();
    const n = result.rows.filter((r) => !r.missing).length;
    const unit = RRG.viewLevel === "sector" ? "бумаг" : "секторов";
    const mRows = (RRG.lastMurphy && RRG.lastMurphy.rows) || [];
    const sRows = (RRG.lastSctr && RRG.lastSctr.rows) || [];
    setStatus(
      `Готово · ${n} ${unit} · Мёрфи ${mRows.length} · SCTR ${sRows.length} · бенчмарк ${result.benchmark} · ${opts.ratioLen}/${opts.momLen}/${opts.normLen} · не совет`
    );
    return result;
  }

  function wireUi() {
    if (typeof document === "undefined") return;
    const btn = document.getElementById("rrgScanBtn");
    if (btn && !btn._rrgWired) {
      btn._rrgWired = true;
      btn.addEventListener("click", () => runScan());
    }
    const back = document.getElementById("rrgBackBtn");
    if (back && !back._rrgWired) {
      back._rrgWired = true;
      back.addEventListener("click", () => exitSector());
    }
    const crumb = document.getElementById("rrgBreadcrumb");
    if (crumb && !crumb._rrgWired) {
      crumb._rrgWired = true;
      crumb.addEventListener("click", (ev) => {
        const btn = ev.target && ev.target.closest ? ev.target.closest("#rrgCrumbMarket") : null;
        if (btn) exitSector();
      });
    }
    const table = document.getElementById("rrgTable");
    if (table && !table._rrgDrillWired) {
      table._rrgDrillWired = true;
      table.addEventListener("click", (ev) => {
        const openHit = ev.target && ev.target.closest ? ev.target.closest("[data-open-ticker]") : null;
        if (openHit && table.contains(openHit)) {
          const tk = openHit.getAttribute("data-open-ticker");
          if (tk && typeof global.openCandlesTicker === "function") {
            global.openCandlesTicker(tk, "equities");
            ev.preventDefault();
            return;
          }
        }
        const tr = ev.target && ev.target.closest ? ev.target.closest("tr[data-rrg-sector]") : null;
        if (!tr || RRG.viewLevel !== "market") return;
        const code = tr.getAttribute("data-rrg-sector");
        if (code) enterSector(code);
      });
    }
    const murphyMode = document.getElementById("murphyMode");
    if (murphyMode && !murphyMode._rrgWired) {
      murphyMode._rrgWired = true;
      murphyMode.addEventListener("change", () => {
        RRG.murphyMode = murphyMode.value === "long" ? "long" : "tactical";
        runMurphy();
      });
    }
    const leaders = document.getElementById("murphyLeaders");
    if (leaders && !leaders._rrgDrillWired) {
      leaders._rrgDrillWired = true;
      leaders.addEventListener("click", (ev) => {
        const openHit = ev.target && ev.target.closest ? ev.target.closest("[data-open-ticker]") : null;
        if (openHit && leaders.contains(openHit)) {
          const tk = openHit.getAttribute("data-open-ticker");
          if (tk && typeof global.openCandlesTicker === "function") {
            global.openCandlesTicker(tk, "equities");
            ev.preventDefault();
            ev.stopPropagation();
            return;
          }
        }
        const btn = ev.target && ev.target.closest ? ev.target.closest("[data-rrg-sector]") : null;
        if (!btn || RRG.viewLevel !== "market") return;
        const code = btn.getAttribute("data-rrg-sector");
        if (code) enterSector(code);
      });
    }
    const srHorizon = document.getElementById("srHandyHorizon");
    if (srHorizon && !srHorizon._rrgWired) {
      srHorizon._rrgWired = true;
      srHorizon.addEventListener("change", () => {
        RRG.srHorizon = srHorizon.value || "cycle";
        renderSrHandy();
      });
    }
    const srOpen = document.getElementById("srHandyOpenTab");
    if (srOpen && !srOpen._rrgWired) {
      srOpen._rrgWired = true;
      srOpen.addEventListener("click", () => {
        const btn = document.querySelector('button[data-tab="fractions"]');
        if (btn) btn.click();
      });
    }
    const sctrMode = document.getElementById("sctrMode");
    if (sctrMode && !sctrMode._rrgWired) {
      sctrMode._rrgWired = true;
      sctrMode.addEventListener("change", () => {
        RRG.sctrMode = sctrMode.value === "long" ? "long" : "tactical";
        runSctr();
      });
    }
    const sctrTable = document.getElementById("sctrTable");
    if (sctrTable && !sctrTable._rrgDrillWired) {
      sctrTable._rrgDrillWired = true;
      sctrTable.addEventListener("click", (ev) => {
        const openHit = ev.target && ev.target.closest ? ev.target.closest("[data-open-ticker]") : null;
        if (openHit && sctrTable.contains(openHit)) {
          const tk = openHit.getAttribute("data-open-ticker");
          if (tk && typeof global.openCandlesTicker === "function") {
            global.openCandlesTicker(tk, "equities");
            ev.preventDefault();
            return;
          }
        }
        const tr = ev.target && ev.target.closest ? ev.target.closest("tr[data-rrg-sector]") : null;
        if (!tr || RRG.viewLevel !== "market") return;
        const code = tr.getAttribute("data-rrg-sector");
        if (code) enterSector(code);
      });
    }
    const murphyTable = document.getElementById("murphyTable");
    if (murphyTable && !murphyTable._openTickerWired) {
      murphyTable._openTickerWired = true;
      murphyTable.addEventListener("click", (ev) => {
        const openHit = ev.target && ev.target.closest ? ev.target.closest("[data-open-ticker]") : null;
        if (!openHit || !murphyTable.contains(openHit)) return;
        const tk = openHit.getAttribute("data-open-ticker");
        if (tk && typeof global.openCandlesTicker === "function") {
          global.openCandlesTicker(tk, "equities");
          ev.preventDefault();
        }
      });
    }
    const srBody = document.getElementById("srHandyBody");
    if (srBody && !srBody._openTickerWired) {
      srBody._openTickerWired = true;
      srBody.addEventListener("click", (ev) => {
        const openHit = ev.target && ev.target.closest ? ev.target.closest("[data-open-ticker]") : null;
        if (!openHit || !srBody.contains(openHit)) return;
        const tk = openHit.getAttribute("data-open-ticker");
        if (tk && typeof global.openCandlesTicker === "function") {
          global.openCandlesTicker(tk, "equities");
          ev.preventDefault();
        }
      });
    }
    ["rrgRatioLen", "rrgMomLen", "rrgNormLen", "rrgTailLen", "rrgPlotScale", "rrgUniverse"].forEach((id) => {
      const el = document.getElementById(id);
      if (el && !el._rrgWired) {
        el._rrgWired = true;
        el.addEventListener("change", () => {
          if (RRG.lastScan) runScan();
        });
      }
    });
  }

  function init() {
    wireUi();
  }

  function summaryPainted() {
    const summary = document.getElementById("rrgSummary");
    const body = document.getElementById("rrgTableBody");
    return !!(summary && summary.children.length && body && body.children.length);
  }

  function ensureRendered() {
    init();
    if (!RRG.lastScan || !summaryPainted()) runScan();
    else {
      renderTable(RRG.lastScan);
      renderSummary(RRG.lastScan);
      renderChart(RRG.lastScan);
      if (RRG.lastMurphy) {
        renderMurphy(RRG.lastMurphy);
        renderSrHandy();
      } else runMurphy();
      if (RRG.lastSctr) renderSctr(RRG.lastSctr);
      else runSctr();
    }
  }

  function runTests() {
    const results = [];
    const assert = (name, ok, detail) => {
      results.push({ name, ok: !!ok, detail: detail || "" });
      console.log(`[RRG.test] ${ok ? "PASS" : "FAIL"} ${name}${detail ? " — " + detail : ""}`);
    };

    assert("quad_lead", quadrant(0.5, 0.2) === "Lead");
    assert("quad_weaken", quadrant(0.5, -0.2) === "Weaken");
    assert("quad_lag", quadrant(-0.5, -0.2) === "Lag");
    assert("quad_improve", quadrant(-0.5, 0.2) === "Improve");
    assert("verdict_strong_buy", verdictLong("Lead", "Lead") === "СИЛЬНЫЙ BUY");
    assert("verdict_bear", verdictLong("Lag", "Lag") === "СИЛЬНЫЙ SELL");
    assert("conf_bull3", confluence("Lead", "Improve", "Lead") === "BULL 3/3");
    assert("conf_bear3", confluence("Lag", "Weaken", "Lag") === "BEAR 3/3");
    assert("conf_bull2", confluence("Lead", "Lag", "Improve") === "BULL 2/3");
    // При трёх валидных квадрантах MIX недостижим (каждый LEAD/IMPR или LAG/WEAK).
    assert("conf_mix_partial", confluence(null, "Lead", "Lag") === "MIX");

    // Synthetic rising sector vs flat bench → positive RS over time.
    // Нужно ≥ ~4г дневных точек, чтобы monthly norm_len=45 набрался.
    const dates = [];
    const bench = [];
    const sec = [];
    // ~8 лет календарных дней → ≥72 месяца после ресэмпла (warmup RS+Mom+Norm).
    for (let i = 0; i < 3000; i++) {
      const d = new Date(Date.UTC(2014, 0, 1 + i));
      dates.push(d.toISOString().slice(0, 10));
      bench.push(100);
      sec.push(100 + i * 0.05);
    }
    const rs = computeRs(sec, bench, dates, { ratioLen: 14, momLen: 14, normLen: 45 });
    const last = lastValidPair(rs.x, rs.y, rs.dates);
    assert("rs_has_point", !!last, last ? `${last.x.toFixed(2)},${last.y.toFixed(2)}` : "null");
    const w = resample(dates, sec, "W");
    assert("resample_w_shorter", w.dates.length < dates.length && w.dates.length > 10, String(w.dates.length));
    const m = resample(dates, sec, "M");
    assert("resample_m_shorter", m.dates.length < w.dates.length, String(m.dates.length));

    const pack = {
      benchmark: "IMOEX",
      sectors: [{ code: "MOEXOG", short: "OG", title: "Нефтегаз" }],
      dates,
      closes: { IMOEX: bench, MOEXOG: sec },
    };
    const scan = scanUniverse(pack, DEFAULTS);
    assert("scan_ok", scan.ok && scan.rows.length === 1, scan.rows[0] && scan.rows[0].conf);
    assert(
      "scan_has_quads",
      !!(scan.rows[0].qD && scan.rows[0].qW && scan.rows[0].qM),
      JSON.stringify({ qD: scan.rows[0].qD, qW: scan.rows[0].qW, qM: scan.rows[0].qM })
    );

    // Drilldown pack: stocks vs sector index.
    const stock = sec.map((v, i) => v + Math.sin(i / 17) * 2);
    const drillPack = {
      benchmark: "MOEXFN",
      title: "Финансы",
      sectors: [
        { code: "SBER", short: "SBER", title: "Сбер" },
        { code: "VTBR", short: "VTBR", title: "ВТБ" },
      ],
      dates,
      closes: { MOEXFN: sec, SBER: stock, VTBR: bench },
    };
    const drill = scanUniverse(drillPack, DEFAULTS);
    assert("drill_scan_rows", drill.rows.length === 2, String(drill.rows.length));
    assert("drill_bench", drill.benchmark === "MOEXFN");

    // Murphy: линейный рост vs flat → ratio>100, цена↑; ratio может быть ниже EMA (ОТСТАЁТ).
    const mur = computeMurphy(pack, "tactical");
    assert("murphy_ok", mur.ok && mur.rows.length === 1, String(mur.rows.length));
    assert(
      "murphy_ratio_gt_100",
      mur.rows[0].ratio != null && mur.rows[0].ratio > 100,
      mur.rows[0] && String(mur.rows[0].ratio)
    );
    assert(
      "murphy_price_up",
      mur.rows[0].priceUp === true,
      mur.rows[0] && String(mur.rows[0].priceUp)
    );
    assert("murphy_best", mur.best && mur.best.short === "OG", mur.best && mur.best.short);

    // Ускоряющийся сектор → ratio↑ EMA → БЫЧИЙ OUT.
    const accel = [];
    for (let i = 0; i < 3000; i++) accel.push(100 * Math.pow(1.00035, i));
    const bullPack = {
      benchmark: "IMOEX",
      sectors: [{ code: "MOEXOG", short: "OG", title: "Нефтегаз" }],
      dates,
      closes: { IMOEX: bench, MOEXOG: accel },
    };
    const murBull = computeMurphy(bullPack, "tactical");
    assert(
      "murphy_bull_out",
      murBull.rows[0] && murBull.rows[0].verdict === "БЫЧИЙ OUT",
      murBull.rows[0] && murBull.rows[0].verdict
    );

    const murW = computeMurphy(pack, "long");
    assert("murphy_long_ok", murW.ok && murW.rows.length === 1, String(murW.rows && murW.rows.length));
    assert(
      "murphy_verdict_fn",
      murphyVerdict(true, false) === "ЗАЩИТНЫЙ" && murphyAction("МЕДВ UNDER") === "ПРОДАВАЙ"
    );

    const rootWithDrill = {
      benchmark: "IMOEX",
      sectors: [
        { code: "MOEXFN", short: "FN", title: "Финансы" },
        { code: "MOEXOG", short: "OG", title: "Нефтегаз" },
      ],
      dates,
      closes: { IMOEX: bench, MOEXFN: sec, MOEXOG: accel },
      drilldowns: {
        MOEXFN: drillPack,
        MOEXOG: {
          benchmark: "MOEXOG",
          title: "Нефтегаз",
          sectors: [{ code: "ROSN", short: "ROSN", title: "Роснефть" }],
          dates,
          closes: { MOEXOG: accel, ROSN: accel.map((v) => v * 1.01) },
        },
      },
    };
    const leaders = computeMurphySectorLeaders(rootWithDrill, "tactical", 2);
    assert("murphy_leaders_n", leaders.length === 2, String(leaders.length));
    assert(
      "murphy_leaders_fn",
      leaders[0].leaders.length >= 1 && leaders[0].short === "FN",
      JSON.stringify(leaders[0].leaders.map((x) => x.short))
    );

    // SCTR: ускоряющийся сектор vs flat bench → высокий ранг / не аутсайдер.
    const sctr = computeSctr(bullPack, "tactical");
    assert("sctr_ok", sctr.ok && sctr.rows.length === 1, String(sctr.rows.length));
    assert(
      "sctr_score_range",
      sctr.rows[0].sctr != null && sctr.rows[0].sctr >= 0 && sctr.rows[0].sctr <= 100,
      String(sctr.rows[0] && sctr.rows[0].sctr)
    );
    assert(
      "sctr_not_loser",
      sctr.rows[0].verdict !== "АУТСАЙДЕР" && sctr.rows[0].verdict !== "СЛАБЫЙ",
      sctr.rows[0] && sctr.rows[0].verdict
    );
    assert("sctr_verdict_fn", sctrVerdict(85) === "ЛИДЕР" && sctrVerdict(10) === "АУТСАЙДЕР");
    const sctrW = computeSctr(bullPack, "long");
    assert("sctr_long_ok", sctrW.ok && sctrW.rows.length === 1, String(sctrW.rows && sctrW.rows.length));
    const sctrDrill = computeSctr(drillPack, "tactical");
    assert("sctr_drill_rows", sctrDrill.rows.length === 2, String(sctrDrill.rows.length));

    const passed = results.filter((r) => r.ok).length;
    return { passed, failed: results.length - passed, total: results.length, results };
  }

  RRG.scanUniverse = scanUniverse;
  RRG.enterSector = enterSector;
  RRG.exitSector = exitSector;
  RRG.computeRs = computeRs;
  RRG.computeMurphy = computeMurphy;
  RRG.computeMurphySectorLeaders = computeMurphySectorLeaders;
  RRG.computeSctr = computeSctr;
  RRG.renderSrHandy = renderSrHandy;
  RRG.runSctr = runSctr;
  RRG.resample = resample;
  RRG.quadrant = quadrant;
  RRG.verdictLong = verdictLong;
  RRG.verdictWeek = verdictWeek;
  RRG.confluence = confluence;
  RRG.murphyVerdict = murphyVerdict;
  RRG.sctrVerdict = sctrVerdict;
  RRG.runScan = runScan;
  RRG.runMurphy = runMurphy;
  RRG.init = init;
  RRG.ensureRendered = ensureRendered;
  RRG.runTests = runTests;
  RRG.DEFAULTS = DEFAULTS;
  RRG.MURPHY_MODES = MURPHY_MODES;
  RRG.SCTR_MODES = SCTR_MODES;

  global.RrgAgent = RRG;

  if (typeof document !== "undefined") {
    if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
    else init();
  }
})(typeof window !== "undefined" ? window : globalThis);
