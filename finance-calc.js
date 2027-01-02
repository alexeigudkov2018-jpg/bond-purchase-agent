/**
 * Финансовые калькуляторы терминала: вложение в облигацию и акцию,
 * усреднение, перекладка, налог и капитал под цель.
 */
(function (global) {
  "use strict";

  const DEFAULT_AMOUNT = 100000;
  const BROKER_FEE = 0.0005;
  const TAX_COST = 0.001;
  const IIS_CAP = 400000;
  const LOT_FALLBACK = {
    SBER: 10, SBERP: 10, GAZP: 10, LKOH: 1, ROSN: 1, NVTK: 1, GMKN: 10, PLZL: 1,
    YDEX: 1, T: 1, TATN: 1, TATNP: 1, SURG: 100, SNGSP: 100, CHMF: 1, NLMK: 10,
    MAGN: 10, ALRS: 10, MOEX: 10, VTBR: 10000, OZON: 1, HEAD: 1, RUAL: 10, MTSS: 10,
    RTKM: 10, RTKMP: 10, IRAO: 100, HYDR: 1000, FEES: 10000, AFLT: 10, PIKK: 1,
    MOEXOG: 1,
  };

  const state = {
    bondAmount: DEFAULT_AMOUNT,
    bondTax: "none",
    stockAmount: DEFAULT_AMOUNT,
    stockYears: 1,
    stockTax: "ndfl13",
    stockGrowth: 8,
    stockTicker: "",
    bond: null,
    lots: {},
    tool: "average",
  };

  function num(v) {
    const n = typeof v === "number" ? v : parseFloat(String(v == null ? "" : v).replace(",", "."));
    return Number.isFinite(n) ? n : null;
  }
  function rub(v) {
    if (v == null || !Number.isFinite(v)) return "—";
    return Math.round(v).toLocaleString("ru-RU") + " ₽";
  }
  function pct(v) {
    if (v == null || !Number.isFinite(v)) return "—";
    return v.toFixed(2).replace(".", ",") + "%";
  }
  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, (ch) => ({
      "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
    }[ch]));
  }
  function data() {
    return global.DATA || {};
  }
  function taxRate(mode) {
    if (mode === "ndfl15") return 0.15;
    if (mode === "ndfl13" || mode === "ldv") return 0.13;
    return 0;
  }
  function gainTaxRate(mode, years) {
    if (mode === "none" || mode === "iis3") return 0;
    // ЛДВ: 0% НДФЛ на рост цены при удержании от 3 лет.
    if (years >= 3 && (mode === "ldv" || mode === "ndfl13" || mode === "ndfl15")) return 0;
    if (mode === "ndfl15") return 0.15;
    return 0.13;
  }
  function divTaxRate(mode) {
    if (mode === "none" || mode === "iis3") return 0;
    if (mode === "ndfl15") return 0.15;
    return 0.13;
  }
  function yearsUntil(iso) {
    if (!iso) return null;
    const end = new Date(String(iso).slice(0, 10) + "T12:00:00Z");
    if (Number.isNaN(end.getTime())) return null;
    const days = (end.getTime() - Date.now()) / 86400000;
    return Math.max(0.08, days / 365.25);
  }
  function lastClose(ticker) {
    const bars = (((data().candles || {}).bars) || {})[ticker] || [];
    if (!bars.length) return null;
    return num(bars[bars.length - 1].close);
  }
  function lotSize(ticker) {
    const t = String(ticker || "").toUpperCase();
    if (state.lots[t]) return state.lots[t];
    return LOT_FALLBACK[t] || 1;
  }
  function divRow(ticker) {
    const items = ((data().stock_div || {}).items) || {};
    return items[ticker] || null;
  }
  function fundRow(ticker) {
    const items = ((data().stock_fund || {}).items) || {};
    if (items[ticker]) return items[ticker];
    if (ticker === "SBERP" && items.SBER) return items.SBER;
    return null;
  }
  function median(values) {
    const xs = (values || []).filter((v) => v != null && Number.isFinite(v)).slice().sort((a, b) => a - b);
    if (!xs.length) return null;
    const mid = Math.floor(xs.length / 2);
    return xs.length % 2 ? xs[mid] : (xs[mid - 1] + xs[mid]) / 2;
  }
  function floorPaper(ticker) {
    const papers = ((data().ps_floor || {}).papers) || [];
    return papers.find((p) => p.t === ticker) || null;
  }
  function cpiYoy() {
    const pack = data().yardeniMacro || {};
    const inputs = pack.inputs || pack;
    return num(inputs.cpi_yoy);
  }
  function keyRate() {
    const pack = data().yardeniMacro || {};
    const inputs = pack.inputs || {};
    return num(inputs.key_rate) || 14;
  }
  function rusfarRate() {
    const pack = data().fortsBasis || {};
    const rusfar = num(pack.rusfar);
    if (rusfar != null && rusfar > 1) return rusfar;
    return keyRate();
  }
  function canonTicker(raw) {
    const text = String(raw || "").trim().toUpperCase();
    if (!text) return "";
    return text.split(/[\s,/;|→+\-–—]+/).map((part) => part.trim()).filter(Boolean)[0] || "";
  }
  function sectorOf(ticker) {
    const map = ((data().rrg || {}).ticker_sector) || {};
    return map[ticker] || null;
  }
  function stockPs(ticker) {
    const rows = data().ps_screener || [];
    for (let i = 0; i < rows.length; i++) {
      if (String(rows[i].ticker || "").toUpperCase() === ticker && num(rows[i].ps) > 0) return num(rows[i].ps);
    }
    const paper = floorPaper(ticker);
    const ps = paper && num(paper.ps);
    return ps > 0 ? ps : null;
  }
  function sectorMedianPs(sector) {
    if (!sector) return null;
    const map = ((data().rrg || {}).ticker_sector) || {};
    const vals = [];
    const seen = {};
    (data().ps_screener || []).forEach((row) => {
      const t = String(row.ticker || "").toUpperCase();
      const ps = num(row.ps);
      if (t && ps > 0 && map[t] === sector) {
        vals.push(ps);
        seen[t] = true;
      }
    });
    if (vals.length < 3) {
      (((data().ps_floor || {}).papers) || []).forEach((paper) => {
        const t = String(paper.t || "").toUpperCase();
        const ps = num(paper.ps);
        if (t && !seen[t] && ps > 0 && map[t] === sector) vals.push(ps);
      });
    }
    return vals.length >= 3 ? median(vals) : null;
  }
  function fairQuote(ticker, price) {
    const fund = fundRow(ticker) || {};
    const profit = num(fund.net_income_ltm_bn);
    const roe = num(fund.roe_pct);
    const pe = num(fund.pe);
    const ratio = num(fund.pe_median_ratio);
    const histN = num(fund.pe_hist_n) || 0;
    const financial = sectorOf(ticker) === "MOEXFN" || ticker === "SBERP";
    if (price > 0 && profit > 0 && roe != null && pe > 0 && ratio > 0 && histN >= 200) {
      return {
        price: price * ratio,
        method: financial ? "по ROE/PE" : "по медиане P/E",
        step: 1,
      };
    }
    if (price > 0 && financial && profit > 0 && roe > 0 && pe > 0) {
      const eps = price / pe;
      const bvps = eps / (roe / 100);
      const fairPb = roe / Math.max(keyRate(), 1);
      if (bvps > 0 && fairPb > 0) {
        return { price: bvps * fairPb, method: "по ROE/PE", step: 1 };
      }
    }
    const thinOrLoss = !(profit > 0) || roe == null || !(histN >= 200 && ratio > 0);
    if (thinOrLoss) {
      const ps = stockPs(ticker);
      const med = sectorMedianPs(sectorOf(ticker));
      if (price > 0 && ps > 0 && med > 0) {
        return { price: price * (med / ps), method: "по P/S сектора", step: 2 };
      }
    }
    return { price: null, method: "мало данных", step: 3 };
  }

  function bondDirty(bond) {
    const face = num(bond && bond.FACEVALUE) || 1000;
    const pricePct = num(bond && bond.PRICEPCT);
    const clean = pricePct != null ? face * pricePct / 100 : face;
    const nkd = num(bond && bond.ACCRUEDINT) || 0;
    const lot = num(bond && bond.LOTSIZE) || 1;
    return { face, clean, nkd, lot, dirty: clean + nkd };
  }
  function bondBlob(bond) {
    return [bond && bond.SECID, bond && bond.SHORTNAME, bond && bond.NAME, bond && bond.SECNAME, bond && bond.BONDTYPE, bond && bond.COUPON_DETAILS]
      .map((part) => String(part || "").toLowerCase())
      .join(" ");
  }
  function isFloaterBond(bond) {
    if (!bond) return false;
    const period = num(bond.COUPONPERIOD);
    const blob = bondBlob(bond);
    const secid = String(bond.SECID || "").toUpperCase();
    const named = blob.includes("флоат") || blob.includes("переменн") || blob.includes("плавающ") ||
      blob.includes("float") || blob.includes(" офз-пк") || blob.includes("офз пк") || /^SU290/.test(secid);
    if (period === -1 || named) return true;
    const coupon = num(bond.COUPONVALUE);
    const pctYear = num(bond.COUPONPERCENT);
    const unfixed = (coupon == null || coupon === 0) && (pctYear == null || pctYear === 0);
    return unfixed && named;
  }
  function floaterPremium(bond) {
    const blob = bondBlob(bond).replace(",", ".");
    const hit = blob.match(/(?:кс|ключев\w*|ruonia|rusfar|ставк\w*)\s*\+\s*(\d+(?:\.\d+)?)/);
    if (hit) return num(hit[1]);
    const spread = num(bond && (bond.FLOAT_SPREAD != null ? bond.FLOAT_SPREAD : bond.SPREAD));
    return spread;
  }
  function floaterAnnualPct(bond) {
    const last = num(bond && bond.COUPONPERCENT);
    if (last != null && last > 0) return last;
    const base = rusfarRate();
    const premium = floaterPremium(bond);
    if (premium != null) return base + premium;
    return base;
  }
  function couponPerBond(bond) {
    const face = num(bond && bond.FACEVALUE) || 1000;
    let period = num(bond && bond.COUPONPERIOD);
    if (isFloaterBond(bond)) {
      if (!(period > 0)) period = 91;
      const rate = floaterAnnualPct(bond);
      const coupon = rate != null ? (rate / 100) * face * period / 365.25 : 0;
      return { coupon: coupon || 0, period, floater: true, rate };
    }
    let coupon = num(bond && bond.COUPONVALUE);
    if (!(period > 0)) period = 182;
    if (coupon == null || coupon === 0) {
      const pctYear = num(bond && bond.COUPONPERCENT);
      const freq = period > 0 ? 365.25 / period : 2;
      coupon = pctYear != null && pctYear > 0 ? (pctYear / 100) * face / Math.max(1, freq) : 0;
    }
    return { coupon: coupon || 0, period, floater: false, rate: null };
  }
  function bondInvestment(bond, amount, taxMode) {
    const px = bondDirty(bond);
    const lotCost = px.dirty * px.lot;
    const lots = lotCost > 0 ? Math.floor(amount / lotCost) : 0;
    const qty = lots * px.lot;
    const spent = qty * px.dirty;
    const cash = amount - spent;
    const years = yearsUntil(bond && (bond.OFFERDATE || bond.MATDATE)) || 1;
    const body = qty * (px.face - px.clean);
    const cp = couponPerBond(bond);
    const pays = Math.max(1, Math.round(years * 365.25 / Math.max(1, cp.period)));
    const couponsGross = qty * cp.coupon * pays;
    const couponTax = taxMode === "none" || taxMode === "iis3" ? 0 : taxRate(taxMode === "ldv" ? "ndfl13" : taxMode);
    const bodyTax = gainTaxRate(taxMode, years);
    const couponsNet = couponsGross * (1 - couponTax);
    const bodyNet = body > 0 ? body * (1 - bodyTax) : body;
    // Грязная цена уже включает НКД; к погашению приходит номинал плюс купоны горизонта.
    const endPlain = cash + qty * px.face + couponsNet - (body > 0 ? body * bodyTax : 0);
    const annual = cagrPct(endPlain, amount, years);
    let qtyRe = qty;
    let pocket = cash;
    for (let i = 0; i < pays; i++) {
      pocket += qtyRe * cp.coupon * (1 - couponTax);
      if (px.dirty > 0 && pocket > 0) {
        qtyRe += pocket / px.dirty;
        pocket = 0;
      }
    }
    const reBody = qtyRe * (px.face - px.clean);
    const endRe = pocket + qtyRe * px.face - (reBody > 0 ? reBody * bodyTax : 0);
    const eff = cagrPct(endRe, amount, years);
    return {
      qty, lots, spent, cash, years, body, bodyNet, couponsGross, couponsNet,
      endPlain, annual, endRe, eff, dirty: px.dirty, clean: px.clean, nkd: px.nkd, face: px.face,
      floater: !!cp.floater, floaterRate: cp.rate,
    };
  }
  function cagrPct(end, amount, years) {
    if (!(amount > 0) || !(years > 0) || !(end > 0)) return null;
    return (Math.pow(end / amount, 1 / years) - 1) * 100;
  }

  function stockInvestment(ticker, amount, years, taxMode, growthPct) {
    const price = lastClose(ticker) || num((divRow(ticker) || {}).price);
    const lot = lotSize(ticker);
    const lotCost = price != null ? price * lot : 0;
    const lots = lotCost > 0 ? Math.floor(amount / lotCost) : 0;
    const shares = lots * lot;
    const spent = shares * (price || 0);
    const cash = amount - spent;
    const div = divRow(ticker) || {};
    const dps = num(div.forecast_dps_rub) != null ? num(div.forecast_dps_rub) : (price && num(div.div_yield_pct) != null ? price * num(div.div_yield_pct) / 100 : 0);
    const fair = fairQuote(ticker, price);
    const fairPrice = fair.price;
    const scenarios = [
      { id: "side", title: "Боковик (только дивиденды)", growth: 0 },
      { id: "base", title: "Базовый рост", growth: growthPct / 100 },
      {
        id: "fair",
        title: "Возврат к справедливому P/E (в 1-й год + рост далее)",
        growth: growthPct / 100,
        fairPrice: fairPrice,
      },
    ].map((sc) => scenarioResult(sc, { price, shares, cash, amount, years, taxMode, dps }));
    return {
      price, lot, lots, shares, spent, cash, dps, fairPrice,
      fairMethod: fair.method, fairStep: fair.step, scenarios,
    };
  }
  function scenarioResult(sc, ctx) {
    if (sc.growth == null || !Number.isFinite(sc.growth)) {
      return {
        id: sc.id, title: sc.title, growth: null, endPx: null,
        endNo: null, cagrNo: null, endRe: null, cagrRe: null, divCash: null, na: true,
      };
    }
    const g = sc.growth;
    const dTax = divTaxRate(ctx.taxMode);
    const gTax = gainTaxRate(ctx.taxMode, ctx.years);
    const price0 = ctx.price || 0;
    const pxAt = (year) => {
      if (sc.id === "fair") {
        if (sc.fairPrice == null || !Number.isFinite(sc.fairPrice)) return null;
        if (year <= 1) return sc.fairPrice;
        return sc.fairPrice * Math.pow(1 + g, year - 1);
      }
      return price0 * Math.pow(1 + g, year);
    };
    const endPx = pxAt(ctx.years);
    if (endPx == null) {
      return {
        id: sc.id, title: sc.title, growth: null, endPx: null,
        endNo: null, cagrNo: null, endRe: null, cagrRe: null, divCash: null, na: true,
      };
    }
    let divCash = 0;
    for (let y = 1; y <= ctx.years; y++) {
      const px = pxAt(y);
      const dpsY = price0 > 0 ? (ctx.dps || 0) * (px / price0) : (ctx.dps || 0);
      divCash += ctx.shares * dpsY * (1 - dTax);
    }
    const gain = ctx.shares * (endPx - price0);
    const gainTax = gain > 0 ? gain * gTax : 0;
    const endNo = ctx.cash + ctx.shares * endPx + divCash - gainTax;
    const cagrNo = cagrPct(endNo, ctx.amount, ctx.years);

    let sh = ctx.shares;
    let basis = ctx.shares * price0;
    for (let y = 1; y <= ctx.years; y++) {
      const px = pxAt(y);
      const dpsY = price0 > 0 ? (ctx.dps || 0) * (px / price0) : (ctx.dps || 0);
      const div = sh * dpsY * (1 - dTax);
      if (px > 0) {
        sh += div / px;
        basis += div;
      }
    }
    const gain2 = sh * endPx - basis;
    const endRe = ctx.cash + sh * endPx - (gain2 > 0 ? gain2 * gTax : 0);
    const cagrRe = cagrPct(endRe, ctx.amount, ctx.years);
    return {
      id: sc.id, title: sc.title, growth: g, endPx,
      endNo, cagrNo, endRe, cagrRe, divCash,
    };
  }

  function averagePrice(lots, avg, addLots, addPrice) {
    const q1 = Math.max(0, lots);
    const q2 = Math.max(0, addLots);
    const total = q1 + q2;
    if (!(total > 0)) return null;
    return (q1 * avg + q2 * addPrice) / total;
  }
  function lotsToBreakeven(lots, avg, addPrice, target) {
    if (!(target > addPrice) || !(avg > target)) return null;
    return lots * (avg - target) / (target - addPrice);
  }
  function harvestSave(profit, loss, rate) {
    const used = Math.min(Math.max(0, profit), Math.max(0, loss));
    const tax = used * rate;
    const cost = Math.max(0, loss) * TAX_COST;
    return { used, tax, cost, net: tax - cost };
  }
  function iisDeduction(contribution, rate) {
    const base = Math.min(Math.max(0, contribution), IIS_CAP);
    return { base, refund: base * rate };
  }
  function futureCapital(start, monthly, years, annualRate) {
    const r = annualRate / 100;
    const points = [];
    let value = start;
    points.push(value);
    for (let y = 1; y <= years; y++) {
      for (let m = 0; m < 12; m++) value = value * (1 + r / 12) + monthly;
      points.push(value);
    }
    return points;
  }
  function switchResult(amount, depositRate, taxMode, targetAnnual, years) {
    const fee = amount * BROKER_FEE;
    const tax = taxMode === "iis3" ? 0 : taxRate(taxMode);
    const dep = amount * Math.pow(1 + (depositRate / 100) * (1 - tax), years);
    const tgt = (amount - fee) * Math.pow(1 + (targetAnnual / 100) * (1 - tax), years);
    const diff = tgt - dep;
    const edge = (targetAnnual - depositRate) / 100 * (1 - tax);
    const months = edge > 0 ? BROKER_FEE / edge * 12 : null;
    return { dep, tgt, diff, months, fee };
  }

  function metric(label, value) {
    return `<div class="fc-metric"><span class="k">${esc(label)}</span><span class="v">${esc(value)}</span></div>`;
  }
  function example(text) {
    return `<div class="fc-example"><strong>💡 Как пользоваться и простой пример в рублях.</strong> ${text}</div>`;
  }

  async function refreshBondQuote(bond) {
    if (!bond || !bond.SECID || bond._fcQuoted) return bond;
    try {
      const url = "https://iss.moex.com/iss/engines/stock/markets/bonds/securities/" +
        encodeURIComponent(bond.SECID) + ".json?iss.meta=off&iss.only=securities,marketdata" +
        "&securities.columns=SECID,SHORTNAME,LOTSIZE,FACEVALUE,ACCRUEDINT,PREVPRICE,COUPONVALUE,COUPONPERCENT,COUPONPERIOD" +
        "&marketdata.columns=SECID,LAST,LCLOSEPRICE";
      const raw = await fetch(url).then((r) => r.json());
      const sec = ((raw.securities || {}).data || [])[0] || [];
      const cols = ((raw.securities || {}).columns) || [];
      const idx = (name) => cols.indexOf(name);
      if (idx("ACCRUEDINT") >= 0 && sec[idx("ACCRUEDINT")] != null) bond.ACCRUEDINT = num(sec[idx("ACCRUEDINT")]);
      if (idx("LOTSIZE") >= 0 && sec[idx("LOTSIZE")] != null) bond.LOTSIZE = num(sec[idx("LOTSIZE")]) || 1;
      if (bond.PRICEPCT == null && idx("PREVPRICE") >= 0) bond.PRICEPCT = num(sec[idx("PREVPRICE")]);
      if (idx("SHORTNAME") >= 0 && sec[idx("SHORTNAME")]) bond.SHORTNAME = sec[idx("SHORTNAME")];
      if (idx("COUPONVALUE") >= 0 && sec[idx("COUPONVALUE")] != null) bond.COUPONVALUE = num(sec[idx("COUPONVALUE")]);
      if (idx("COUPONPERCENT") >= 0 && sec[idx("COUPONPERCENT")] != null) bond.COUPONPERCENT = num(sec[idx("COUPONPERCENT")]);
      if (idx("COUPONPERIOD") >= 0 && sec[idx("COUPONPERIOD")] != null) bond.COUPONPERIOD = num(sec[idx("COUPONPERIOD")]);
      bond._fcQuoted = true;
    } catch (e) {
      bond._fcQuoted = true;
    }
    return bond;
  }
  async function refreshLot(ticker) {
    const t = String(ticker || "").toUpperCase();
    if (!t || state.lots[t]) return lotSize(t);
    try {
      const url = "https://iss.moex.com/iss/engines/stock/markets/shares/securities/" +
        encodeURIComponent(t) + ".json?iss.meta=off&iss.only=securities&securities.columns=SECID,LOTSIZE";
      const raw = await fetch(url).then((r) => r.json());
      const cols = ((raw.securities || {}).columns) || [];
      const row = ((raw.securities || {}).data || [])[0] || [];
      const lot = num(row[cols.indexOf("LOTSIZE")]);
      if (lot) state.lots[t] = lot;
    } catch (e) {}
    return lotSize(t);
  }

  function localBond(row) {
    if (!row) return null;
    return {
      SECID: row.secid || row.SECID,
      SHORTNAME: row.shortname || row.SHORTNAME,
      FACEVALUE: num(row.facevalue) || 1000,
      PRICEPCT: num(row.price_pct != null ? row.price_pct : row.PRICEPCT),
      EFFECTIVEYIELD: num(row.ytm != null ? row.ytm : row.EFFECTIVEYIELD),
      COUPONPERCENT: num(row.coupon_percent),
      COUPONVALUE: num(row.coupon_value),
      COUPONPERIOD: num(row.coupon_period) != null ? num(row.coupon_period) : 182,
      MATDATE: row.matdate || row.MATDATE || null,
      OFFERDATE: row.offerdate || row.OFFERDATE || null,
      ACCRUEDINT: num(row.accruedint) || 0,
      LOTSIZE: num(row.lotsize) || 1,
    };
  }
  function localBonds() {
    return (data().bonds || []).map(localBond).filter((b) => b && b.SECID);
  }

  function bondHost() {
    let host = document.getElementById("fcBondHost");
    if (host) return host;
    const chart = document.getElementById("baChart");
    if (!chart || !chart.parentNode) return null;
    host = document.createElement("div");
    host.id = "fcBondHost";
    chart.parentNode.insertBefore(host, chart.nextSibling);
    return host;
  }
  function stockHost() {
    let host = document.getElementById("fcStockHost");
    if (host) return host;
    const screen = document.getElementById("psScreen");
    if (!screen || !screen.parentNode) return null;
    host = document.createElement("div");
    host.id = "fcStockHost";
    screen.parentNode.insertBefore(host, screen.nextSibling);
    return host;
  }

  function renderBondCard() {
    const host = bondHost();
    if (!host) return;
    if (!state.bond) {
      const rows = localBonds();
      state.bond = rows.find((row) => row.COUPONVALUE) || rows[0] || null;
    }
    const bond = state.bond;
    if (!bond) return;
    const calc = bondInvestment(bond, state.bondAmount, state.bondTax);
    const choices = localBonds();
    if (bond.SECID && !choices.some((row) => row.SECID === bond.SECID)) choices.unshift(bond);
    host.innerHTML = `<div class="fc-card" id="fcBondCard">
      <h3>Калькулятор вложения · ${esc(bond.SECID)} ${esc(bond.SHORTNAME || "")}</h3>
      <p class="fc-hint">Цена покупки = чистая цена + НКД. Лот облигации обычно 1 бумага. Горизонт — до оферты или погашения. Список ниже берётся из таблицы терминала, клик по строке сканера тоже подставляет выпуск.</p>
      ${calc.floater ? `<p class="fc-note">Режим флоатера (по текущей ставке ~${calc.floaterRate != null ? calc.floaterRate.toFixed(1).replace(".", ",") : "—"}% год.)</p>` : ""}
      <div class="fc-form">
        <label>Выпуск
          <select id="fcBondPick">${choices.map((row) => `<option value="${esc(row.SECID)}"${row.SECID === bond.SECID ? " selected" : ""}>${esc(row.SECID)} · ${esc(row.SHORTNAME || "")}</option>`).join("")}</select>
        </label>
        <label>Сумма, ₽<input id="fcBondAmount" type="number" min="1000" step="1000" value="${state.bondAmount}"></label>
        <label>Налог
          <select id="fcBondTax">
            <option value="none">Без налога</option>
            <option value="ndfl13">НДФЛ 13%</option>
            <option value="ndfl15">НДФЛ 15%</option>
            <option value="ldv">ЛДВ 3 года</option>
            <option value="iis3">ИИС-3</option>
          </select>
        </label>
      </div>
      <div class="fc-grid">
        ${metric("Купится бумаг", String(calc.qty))}
        ${metric("Цена с НКД", rub(calc.dirty) + " · НКД " + rub(calc.nkd))}
        ${metric("Остаток кэша", rub(calc.cash))}
        ${metric("Прирост тела к номиналу", rub(calc.body))}
        ${metric(calc.floater ? "Купоны флоатера чистыми, без реинвеста" : "Купоны чистыми, без реинвеста", rub(calc.couponsNet) + " · итог " + rub(calc.endPlain))}
        ${metric("Без реинвеста, % годовых", pct(calc.annual))}
        ${metric("С реинвестом купонов", rub(calc.endRe))}
        ${metric("Эффективные % годовых", pct(calc.eff))}
      </div>
      ${example("100 000 ₽, бумага по 980 ₽ и НКД 20 ₽: грязная цена 1 000 ₽, покупается 100 бумаг. Если номинал 1 000 ₽, тело к погашению не растёт. Купон 35 ₽ дважды в год — около 7 000 ₽ в год до налога.")}
    </div>`;
    const tax = document.getElementById("fcBondTax");
    if (tax) tax.value = state.bondTax;
    const pick = host.querySelector("#fcBondPick");
    if (pick) pick.addEventListener("change", (ev) => {
      const next = choices.find((row) => row.SECID === ev.target.value);
      if (next) state.bond = next;
      renderBondCard();
    });
    host.querySelector("#fcBondAmount").addEventListener("change", (ev) => {
      state.bondAmount = Math.max(1000, num(ev.target.value) || DEFAULT_AMOUNT);
      renderBondCard();
    });
    tax.addEventListener("change", (ev) => {
      state.bondTax = ev.target.value;
      renderBondCard();
    });
  }

  function renderStockCard() {
    const host = stockHost();
    const ticker = state.stockTicker;
    if (!host || !ticker) return;
    const calc = stockInvestment(ticker, state.stockAmount, state.stockYears, state.stockTax, state.stockGrowth);
    const rows = calc.scenarios.map((sc) => `<tr>
      <td>${esc(sc.title)}</td>
      <td class="num">${sc.na ? "н/д" : rub(sc.endNo)}</td>
      <td class="num">${sc.na ? "н/д" : pct(sc.cagrNo)}</td>
      <td class="num">${sc.na ? "н/д" : rub(sc.endRe)}</td>
      <td class="num">${sc.na ? "н/д" : pct(sc.cagrRe)}</td>
    </tr>`).join("");
    const fairText = calc.fairPrice != null
      ? rub(calc.fairPrice) + " (" + calc.fairMethod + ")"
      : "— (мало данных)";
    host.innerHTML = `<div class="fc-card" id="fcStockCard">
      <h3>Калькулятор вложения · ${esc(ticker)}</h3>
      <p class="fc-hint">Полные лоты по LOTSIZE ${calc.lot}. Цена ${calc.price != null ? calc.price.toFixed(2) + " ₽" : "нет в свечах"}. Дивиденд на акцию ${calc.dps ? calc.dps.toFixed(2) + " ₽" : "нет данных"}. Рост цены — сложный процент, в столбце «% год.» — CAGR. С 3 лет рост цены считается с льготой ЛДВ. Дивиденд растёт вместе с ценой сценария.</p>
      <div class="fc-form">
        <label>Сумма, ₽<input id="fcStockAmount" type="number" min="1000" step="1000" value="${state.stockAmount}"></label>
        <label>Горизонт
          <select id="fcStockYears">
            <option value="1">1 год</option>
            <option value="3">3 года</option>
            <option value="5">5 лет</option>
          </select>
        </label>
        <label>Налог
          <select id="fcStockTax">
            <option value="ndfl13">НДФЛ 13%</option>
            <option value="ndfl15">НДФЛ 15%</option>
            <option value="ldv">ЛДВ 3 года</option>
            <option value="iis3">ИИС-3</option>
          </select>
        </label>
        <label>Свой прогноз роста цены в год: ${state.stockGrowth}%
          <input id="fcStockGrowth" type="range" min="-10" max="30" step="1" value="${state.stockGrowth}">
        </label>
      </div>
      <div class="fc-grid">
        ${metric("Полных лотов", String(calc.lots))}
        ${metric("Акций", String(calc.shares))}
        ${metric("Остаток кэша", rub(calc.cash))}
        ${metric("Справедливая цена", fairText)}
      </div>
      <table class="grid"><thead><tr><th>Сценарий</th><th>Без реинвеста</th><th>% год.</th><th>С реинвестом</th><th>% год.</th></tr></thead><tbody>${rows}</tbody></table>
      ${example("100 000 ₽ и Сбер по 250 ₽ при лоте 10: один лот стоит 2 500 ₽, покупается 40 лотов, остатка нет. Если дивиденд 30 ₽, за год без роста цены приходит около 12 000 ₽ до налога.")}
    </div>`;
    document.getElementById("fcStockYears").value = String(state.stockYears);
    document.getElementById("fcStockTax").value = state.stockTax;
    document.getElementById("fcStockAmount").addEventListener("change", (ev) => {
      state.stockAmount = Math.max(1000, num(ev.target.value) || DEFAULT_AMOUNT);
      renderStockCard();
    });
    document.getElementById("fcStockYears").addEventListener("change", (ev) => {
      state.stockYears = num(ev.target.value) || 1;
      renderStockCard();
    });
    document.getElementById("fcStockTax").addEventListener("change", (ev) => {
      state.stockTax = ev.target.value;
      renderStockCard();
    });
    document.getElementById("fcStockGrowth").addEventListener("input", (ev) => {
      state.stockGrowth = num(ev.target.value) || 0;
      renderStockCard();
    });
  }

  function showBond(bond) {
    const local = localBonds().find((row) => row.SECID === (bond && bond.SECID));
    const merged = Object.assign({}, local || {}, bond || {});
    if (local) {
      ["COUPONVALUE", "COUPONPERCENT", "COUPONPERIOD", "MATDATE", "FACEVALUE", "ACCRUEDINT", "PRICEPCT", "EFFECTIVEYIELD"].forEach((key) => {
        if (merged[key] == null || merged[key] === "") merged[key] = local[key];
      });
    }
    state.bond = merged;
    renderBondCard();
    refreshBondQuote(state.bond).then(() => {
      if (state.bond && bond && state.bond.SECID === bond.SECID) renderBondCard();
    });
  }
  function showStock(ticker) {
    const t = canonTicker(ticker);
    if (!t) return;
    state.stockTicker = t;
    renderStockCard();
    refreshLot(t).then(() => {
      if (state.stockTicker === t) renderStockCard();
    });
  }

  function isStockTicker(t) {
    return /^[A-Z]{3,6}$/.test(t) && t !== "IMOEX" && t !== "RGBI" && t !== "RGBITR" && t !== "RVI" && !/^MOEX[A-Z]{2}$/.test(t);
  }
  function tickerOptions(selected) {
    const bars = ((data().candles || {}).bars) || {};
    const tickers = Object.keys(bars).filter((t) => isStockTicker(t)).sort();
    return tickers.map((t) => `<option value="${t}"${t === selected ? " selected" : ""}>${t}</option>`).join("");
  }
  function supportLevels(ticker) {
    const bars = (((data().candles || {}).bars) || {})[ticker] || [];
    const price = lastClose(ticker);
    if (!bars.length || price == null) return { gann: null, boroden: null, price };
    const win = bars.slice(-120);
    let hi = -Infinity, lo = Infinity;
    win.forEach((b) => { hi = Math.max(hi, b.high); lo = Math.min(lo, b.low); });
    let gann = lo;
    for (let i = 0; i <= 8; i++) {
      const level = lo + (hi - lo) * (i / 8);
      if (level <= price) gann = level;
    }
    let boroden = null;
    for (let i = bars.length - 3; i >= 2; i--) {
      if (bars[i].low <= bars[i - 1].low && bars[i].low <= bars[i + 1].low) {
        boroden = bars[i].low;
        break;
      }
    }
    return { gann, boroden, price };
  }

  function renderTools() {
    const root = document.getElementById("fcTools");
    if (!root) return;
    root.querySelectorAll("[data-fc-tool]").forEach((btn) => {
      btn.classList.toggle("active", btn.getAttribute("data-fc-tool") === state.tool);
    });
    const host = document.getElementById("fcToolBody");
    if (!host) return;
    if (state.tool === "average") host.innerHTML = averageHtml();
    else if (state.tool === "switch") host.innerHTML = switchHtml();
    else if (state.tool === "tax") host.innerHTML = taxHtml();
    else host.innerHTML = goalHtml();
    bindTool(host);
    if (state.tool === "goal") drawGoalChart();
  }

  function averageHtml() {
    return `<div class="fc-card">
      <h3>Усреднение и выход в ноль</h3>
      <div class="fc-form">
        <label>Акция<select id="fcAvgTicker">${tickerOptions("SBER")}</select></label>
        <label>Лотов сейчас<input id="fcAvgLots" type="number" min="1" step="1" value="10"></label>
        <label>Средняя входа, ₽<input id="fcAvgPrice" type="number" min="0" step="0.01" value="300"></label>
        <label>Цена докупки, ₽<input id="fcAddPrice" type="number" min="0" step="0.01" value="250"></label>
        <label>Лотов докупить<input id="fcAddLots" type="number" min="0" step="1" value="10"></label>
        <label>Цена отскока, ₽<input id="fcBounce" type="number" min="0" step="0.01" value="275"></label>
      </div>
      <div class="fc-actions">
        <button type="button" data-fc-fill="price">Текущая цена</button>
        <button type="button" data-fc-fill="gann">Поддержка Ганна</button>
        <button type="button" data-fc-fill="boroden">Поддержка Бороден</button>
      </div>
      <div class="fc-grid" id="fcAvgOut"></div>
      ${example("10 лотов Сбера по 300 ₽ и докупка 10 лотов по 250 ₽ дают среднюю 275 ₽. Чтобы выйти в ноль, цене нужно вырасти на 10%, а без докупки — на 20%.")}
    </div>`;
  }
  function paintAverage() {
    const lots = num(document.getElementById("fcAvgLots").value) || 0;
    const avg = num(document.getElementById("fcAvgPrice").value) || 0;
    const addLots = num(document.getElementById("fcAddLots").value) || 0;
    const addPrice = num(document.getElementById("fcAddPrice").value) || 0;
    const bounce = num(document.getElementById("fcBounce").value) || 0;
    const next = averagePrice(lots, avg, addLots, addPrice);
    const up = next ? (next / addPrice - 1) * 100 : null;
    const need = lotsToBreakeven(lots, avg, addPrice, bounce);
    const out = document.getElementById("fcAvgOut");
    if (!out) return;
    const oldUp = addPrice > 0 && avg > 0 ? (avg / addPrice - 1) * 100 : null;
    out.innerHTML = metric("Новая средняя", next != null ? next.toFixed(2) + " ₽" : "—")
      + metric("Рост до безубытка", pct(up))
      + metric("Без докупки рост до нуля", pct(oldUp))
      + metric("Лотов докупить под цену отскока", need != null ? need.toFixed(2) : "отскок должен быть выше докупки и ниже средней");
  }

  function ofzOptions() {
    const scan = global.BondAgent && BondAgent.lastScan && BondAgent.lastScan.bonds;
    const rows = Array.isArray(scan) && scan.length ? scan : localBonds();
    return rows.slice(0, 40).map((b) => {
      const id = b.SECID || b.secid;
      const ytm = num(b.EFFECTIVEYIELD != null ? b.EFFECTIVEYIELD : b.ytm);
      return `<option value="bond:${esc(id)}" data-ytm="${ytm == null ? "" : ytm}">${esc(id)} · ${ytm == null ? "—" : ytm.toFixed(2) + "%"}</option>`;
    }).join("");
  }
  function stockSwitchOptions() {
    const bars = ((data().candles || {}).bars) || {};
    return Object.keys(bars).filter((t) => isStockTicker(t)).sort().map((t) => {
      const yld = num((divRow(t) || {}).div_yield_pct);
      return `<option value="stock:${t}" data-ytm="${yld == null ? "" : yld}">${t} · див. ${yld == null ? "—" : yld.toFixed(1) + "%"}</option>`;
    }).join("");
  }
  function switchHtml() {
    return `<div class="fc-card">
      <h3>Перекладка: вклад / фонд ликвидности ↔ ОФЗ ↔ акции</h3>
      <div class="fc-form">
        <label>Сумма, ₽<input id="fcSwAmount" type="number" value="100000" step="1000"></label>
        <label>Ставка вклада, %<input id="fcSwDep" type="number" value="${keyRate()}" step="0.1"></label>
        <label>Налог
          <select id="fcSwTax"><option value="ndfl13">НДФЛ 13%</option><option value="ndfl15">НДФЛ 15%</option><option value="iis3">ИИС-3</option></select>
        </label>
        <label>Куда переложить
          <select id="fcSwTarget">${ofzOptions()}${stockSwitchOptions()}</select>
        </label>
      </div>
      <div class="fc-grid" id="fcSwOut"></div>
      ${example("100 000 ₽ на вкладе 14% после налога 13% дают около 12 180 ₽ за год. Если ОФЗ обещает 16% и комиссия брокера 0,05%, перекладка отыгрывает комиссию примерно за месяц. Для акции в расчёт берётся дивидендная доходность из таблицы терминала.")}
    </div>`;
  }
  function targetYield(select) {
    const opt = select.options[select.selectedIndex];
    const raw = select.value || "";
    if (raw.indexOf("stock:") === 0) {
      const d = divRow(raw.slice(6)) || {};
      return num(d.div_yield_pct) || 0;
    }
    return num(opt && opt.getAttribute("data-ytm")) || 0;
  }
  function paintSwitch() {
    const amount = num(document.getElementById("fcSwAmount").value) || DEFAULT_AMOUNT;
    const dep = num(document.getElementById("fcSwDep").value) || 0;
    const tax = document.getElementById("fcSwTax").value;
    const yld = targetYield(document.getElementById("fcSwTarget"));
    const one = switchResult(amount, dep, tax, yld, 1);
    const bits = [1, 2, 3].map((years) => {
      const res = switchResult(amount, dep, tax, yld, years);
      return metric("Разница за " + years + " г.", rub(res.diff));
    }).join("");
    document.getElementById("fcSwOut").innerHTML =
      metric("Комиссия 0,05%", rub(one.fee))
      + bits
      + metric("Окупаемость комиссии", one.months != null ? one.months.toFixed(1) + " мес." : "новая ставка не выше вклада");
  }

  function taxHtml() {
    return `<div class="fc-card">
      <h3>Налоговая оптимизация</h3>
      <h4>Блок А · сальдирование убытков</h4>
      <div class="fc-form">
        <label>Прибыль за год, ₽<input id="fcTaxProfit" type="number" value="80000"></label>
        <label>Бумажный убыток, ₽<input id="fcTaxLoss" type="number" value="50000"></label>
        <label>НДФЛ<select id="fcTaxRate"><option value="0.13">13%</option><option value="0.15">15%</option></select></label>
      </div>
      <div class="fc-grid" id="fcTaxOut"></div>
      <h4>Блок Б · ИИС-3</h4>
      <div class="fc-form">
        <label>Взнос за год, ₽<input id="fcIisSum" type="number" value="400000"></label>
        <label>Ставка вычета<select id="fcIisRate"><option value="0.13">13%</option><option value="0.15">15%</option></select></label>
        <label>Доход на ИИС за 5 лет, ₽<input id="fcIisGain" type="number" value="180000"></label>
      </div>
      <div class="fc-grid" id="fcIisOut"></div>
      ${example("Прибыль 80 000 ₽ и убыток 50 000 ₽ при 13%: налог уменьшается на 6 500 ₽. Продажа и обратный откуп стоят около 0,1%, то есть 50 ₽ с каждых 50 000 ₽. Взнос 400 000 ₽ на ИИС-3 возвращает 52 000 ₽ при ставке 13%, а налог с дохода не берётся после 5 лет.")}
    </div>`;
  }
  function paintTax() {
    const profit = num(document.getElementById("fcTaxProfit").value) || 0;
    const loss = num(document.getElementById("fcTaxLoss").value) || 0;
    const rate = num(document.getElementById("fcTaxRate").value) || 0.13;
    const save = harvestSave(profit, loss, rate);
    document.getElementById("fcTaxOut").innerHTML =
      metric("Убыток в зачёт", rub(save.used))
      + metric("Экономия налога", rub(save.tax))
      + metric("Спред и комиссия ~0,1%", rub(save.cost))
      + metric("Живыми рублями", rub(save.net));
    const sum = num(document.getElementById("fcIisSum").value) || 0;
    const iisRate = num(document.getElementById("fcIisRate").value) || 0.13;
    const gain = num(document.getElementById("fcIisGain").value) || 0;
    const ded = iisDeduction(sum, iisRate);
    document.getElementById("fcIisOut").innerHTML =
      metric("База вычета, до 400 000 ₽", rub(ded.base))
      + metric("Возврат налога", rub(ded.refund))
      + metric("Налог с дохода без льготы", rub(gain * iisRate))
      + metric("После 5 лет на ИИС-3", "0 ₽ налога с дохода");
  }

  function goalHtml() {
    const infl = cpiYoy();
    return `<div class="fc-card">
      <h3>Пассивный доход и капитал под цель</h3>
      <div class="fc-form">
        <label>Стартовый капитал, ₽<input id="fcGoalStart" type="number" value="1000000" step="10000"></label>
        <label>Пополнение в месяц, ₽<input id="fcGoalAdd" type="number" value="30000" step="1000"></label>
        <label>Срок, лет<input id="fcGoalYears" type="number" min="1" max="30" value="6"></label>
        <label>Доходность, %<input id="fcGoalRate" type="number" value="16" step="0.1"></label>
        <label>Инфляция, %<input id="fcGoalInfl" type="number" value="${infl == null ? 7.3 : infl}" step="0.1"></label>
      </div>
      <p class="fc-note">Инфляция подставлена из ИПЦ г/г${infl == null ? "" : ": " + infl.toFixed(2) + "%"} . Срок 6 лет — план альманаха 2026–2032.</p>
      <div class="fc-grid" id="fcGoalOut"></div>
      <canvas class="fc-chart" id="fcGoalChart" width="900" height="220"></canvas>
      ${example("1 000 000 ₽, плюс 30 000 ₽ каждый месяц, 16% годовых и инфляция 7,3%. Через 6 лет на счёте будет заметно больше номинальных рублей, но сегодняшняя покупательная сила меньше. «Зарплата» — это 4% реального капитала, делённые на 12.")}
    </div>`;
  }
  function goalSeries() {
    const start = num(document.getElementById("fcGoalStart").value) || 0;
    const add = num(document.getElementById("fcGoalAdd").value) || 0;
    const years = Math.max(1, Math.round(num(document.getElementById("fcGoalYears").value) || 6));
    const rate = num(document.getElementById("fcGoalRate").value) || 0;
    const infl = num(document.getElementById("fcGoalInfl").value) || 0;
    const nom = futureCapital(start, add, years, rate);
    const real = nom.map((v, i) => v / Math.pow(1 + infl / 100, i));
    return { nom, real, years, infl };
  }
  function paintGoal() {
    if (!document.getElementById("fcGoalOut")) return;
    const s = goalSeries();
    const lastNom = s.nom[s.nom.length - 1];
    const lastReal = s.real[s.real.length - 1];
    const salary = lastReal * 0.04 / 12;
    document.getElementById("fcGoalOut").innerHTML =
      metric("Капитал номинальный", rub(lastNom))
      + metric("В сегодняшних рублях", rub(lastReal))
      + metric("Зарплата в месяц сегодня", rub(salary));
    drawGoalChart();
  }
  function drawGoalChart() {
    const canvas = document.getElementById("fcGoalChart");
    if (!canvas) return;
    const s = goalSeries();
    const ctx = canvas.getContext("2d");
    const w = canvas.width, h = canvas.height;
    ctx.clearRect(0, 0, w, h);
    const max = Math.max.apply(null, s.nom.concat(s.real)) || 1;
    const x = (i) => 36 + i * ((w - 50) / Math.max(1, s.years));
    const y = (v) => h - 24 - (v / max) * (h - 40);
    function line(arr, color) {
      ctx.beginPath();
      arr.forEach((v, i) => { if (i) ctx.lineTo(x(i), y(v)); else ctx.moveTo(x(i), y(v)); });
      ctx.strokeStyle = color;
      ctx.lineWidth = 2;
      ctx.stroke();
    }
    line(s.nom, "#1D3E6E");
    line(s.real, "#8A5A12");
    ctx.fillStyle = "#1D3E6E";
    ctx.fillText("номинал", 40, 16);
    ctx.fillStyle = "#8A5A12";
    ctx.fillText("сегодняшние рубли", 120, 16);
  }

  function bindTool(host) {
    host.querySelectorAll("input,select").forEach((el) => {
      el.addEventListener("input", () => {
        if (state.tool === "average") paintAverage();
        if (state.tool === "switch") paintSwitch();
        if (state.tool === "tax") paintTax();
        if (state.tool === "goal") paintGoal();
      });
    });
    host.querySelectorAll("[data-fc-fill]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const ticker = document.getElementById("fcAvgTicker").value;
        const lv = supportLevels(ticker);
        const kind = btn.getAttribute("data-fc-fill");
        const price = kind === "gann" ? lv.gann : kind === "boroden" ? lv.boroden : lv.price;
        if (price != null) document.getElementById("fcAddPrice").value = Number(price).toFixed(2);
        paintAverage();
      });
    });
    if (state.tool === "average") paintAverage();
    if (state.tool === "switch") paintSwitch();
    if (state.tool === "tax") paintTax();
    if (state.tool === "goal") paintGoal();
  }

  function init() {
    const nav = document.getElementById("fcTools");
    if (nav && !nav.dataset.wired) {
      nav.dataset.wired = "1";
      nav.addEventListener("click", (ev) => {
        const btn = ev.target.closest("[data-fc-tool]");
        if (!btn) return;
        state.tool = btn.getAttribute("data-fc-tool");
        renderTools();
      });
    }
    renderTools();
    if (global.StockCalculators && typeof StockCalculators.mount === "function") {
      StockCalculators.mount();
    }
    renderBondCard();
    const bondsTab = document.querySelector('button[data-tab="bonds"]');
    if (bondsTab && !bondsTab.dataset.fcWired) {
      bondsTab.dataset.fcWired = "1";
      bondsTab.addEventListener("click", () => renderBondCard());
    }
    const table = document.getElementById("psTable");
    if (table && !table.dataset.fcWired) {
      table.dataset.fcWired = "1";
      table.addEventListener("click", (ev) => {
        if (ev.target.closest("[data-radar-star], [data-sn-ps]")) return;
        const hit = ev.target.closest("[data-open-ticker]");
        if (!hit) return;
        const ticker = hit.getAttribute("data-open-ticker");
        showStock(ticker);
        if (typeof global.selectPs === "function") global.selectPs(ticker, false);
      });
    }
  }

  const api = {
    bondInvestment, stockInvestment, averagePrice, lotsToBreakeven, harvestSave,
    iisDeduction, futureCapital, switchResult, showBond, showStock, init, state,
  };
  global.FinanceCalc = api;
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  if (typeof document !== "undefined") {
    if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
    else init();
  }
})(typeof window !== "undefined" ? window : global);
