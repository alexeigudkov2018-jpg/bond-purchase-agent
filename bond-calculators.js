/**
 * Калькуляторы облигаций на вкладке «Агент по облигациям» (налоги РФ, ИИС-3).
 * Вычет на взнос ИИС-3 — только при явном включении переключателя.
 */
(function (global) {
  "use strict";

  const IIS_CAP = 400000;
  const IIS_GAIN_EXEMPT = 30_000_000;

  function num(v) {
    const n = typeof v === "number" ? v : parseFloat(String(v == null ? "" : v).replace(",", "."));
    return Number.isFinite(n) ? n : null;
  }
  function rub(v) {
    if (v == null || !Number.isFinite(v)) return "—";
    return Math.round(v).toLocaleString("ru-RU") + " ₽";
  }
  function pct(v, d) {
    if (v == null || !Number.isFinite(v)) return "—";
    const dec = d == null ? 2 : d;
    return v.toFixed(dec).replace(".", ",") + "%";
  }
  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, (ch) => ({
      "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
    }[ch]));
  }

  /** Ставка НДФЛ с купонов (прогрессивная — упрощённо 13% на весь поток в калькуляторе). */
  function couponTaxRate(mode) {
    if (mode === "none") return 0;
    if (mode === "ndfl15") return 0.15;
    if (mode === "progressive") return 0.13;
    return 0.13;
  }

  /**
   * 1. Чистая доходность к погашению/оферте на одну бумагу (или на вложенные рубли).
   */
  function netYieldToMaturity(input) {
    const face = Math.max(1, num(input.face) || 1000);
    const pricePct = num(input.pricePct);
    let clean = num(input.priceRub);
    if (clean == null) clean = face * ((pricePct != null ? pricePct : 100) / 100);
    const nkd = Math.max(0, num(input.nkd) || 0);
    const dirty = clean + nkd;
    const feePct = Math.max(0, num(input.feePct) || 0);
    const feeBuy = dirty * (feePct / 100);
    const invested = dirty + feeBuy;
    const days = Math.max(1, Math.round(num(input.days) || 365));
    const years = days / 365.25;
    const payPerYear = Math.max(1, Math.round(num(input.paymentsPerYear) || 2));
    const couponAnnual = Math.max(0, num(input.couponAnnual) || 0);
    const couponPay = (face * (couponAnnual / 100)) / payPerYear;
    const periodDays = 365.25 / payPerYear;
    const nCoupons = Math.max(0, Math.floor(days / periodDays));
    const couponsGross = couponPay * nCoupons;
    const bodyGain = face - clean;
    const tr = couponTaxRate(input.taxMode);
    const couponTax = couponsGross * tr;
    const bodyTax = input.taxMode !== "none" && bodyGain > 0 ? bodyGain * tr : 0;
    const totalTax = couponTax + bodyTax;
    const grossRub = couponsGross + bodyGain - feeBuy;
    const netRub = grossRub - totalTax;
    const grossFactor = (invested + couponsGross + bodyGain - feeBuy) / invested;
    const netFactor = (invested + netRub) / invested;
    const grossYieldAnnual =
      grossFactor > 0 && years > 0 ? (Math.pow(grossFactor, 1 / years) - 1) * 100 : null;
    const netYieldAnnual =
      netFactor > 0 && years > 0 ? (Math.pow(netFactor, 1 / years) - 1) * 100 : null;
    return {
      face,
      clean,
      nkd,
      dirty,
      invested,
      feeBuy,
      nCoupons,
      couponPay,
      couponsGross,
      bodyGain,
      couponTax,
      bodyTax,
      totalTax,
      grossRub,
      netRub,
      grossYieldAnnual,
      netYieldAnnual,
      years,
    };
  }

  /** 2. Капитал под целевой купонный поток. */
  function passiveIncomeTarget(input) {
    const target = Math.max(0, num(input.target) || 0);
    const period = input.period === "quarter" ? "quarter" : "month";
    const annualNet = period === "month" ? target * 12 : target * 4;
    const y = Math.max(0.01, num(input.yieldPct) || 12);
    const tr = couponTaxRate(input.taxMode);
    const grossYield = y / 100;
    const capital = annualNet / (grossYield * (1 - tr));
    const avgFace = Math.max(1, num(input.avgFace) || 1000);
    const bonds = Math.ceil(capital / avgFace);
    return { capital, bonds, annualNet, annualGrossCoupon: annualNet / Math.max(1e-9, 1 - tr), yieldPct: y, taxRate: tr };
  }

  /** 3. Реинвестирование купонов vs копилка. */
  function couponReinvestment(input) {
    const start = Math.max(0, num(input.start) || 100000);
    const y = Math.max(0, num(input.yieldPct) || 14);
    const years = Math.max(0.25, num(input.years) || 5);
    const freq = Math.max(1, Math.round(num(input.freqPerYear) || 2));
    const tr = couponTaxRate(input.taxMode);
    const periods = Math.round(years * freq);
    const r = y / 100 / freq;
    let pocket = 0;
    for (let i = 0; i < periods; i++) {
      const c = start * r;
      pocket += c * (1 - tr);
    }
    const endNoReinvest = start + pocket;
    let bal = start;
    for (let i = 0; i < periods; i++) {
      const c = bal * r;
      bal += c * (1 - tr);
    }
    const cagrNo = years > 0 && start > 0 ? (Math.pow(endNoReinvest / start, 1 / years) - 1) * 100 : null;
    const cagrRe = years > 0 && start > 0 ? (Math.pow(bal / start, 1 / years) - 1) * 100 : null;
    return { start, endNoReinvest, endReinvest: bal, cagrNo, cagrRe, periods, taxRate: tr };
  }

  /** Возврат по вычету типа А (до 52/60 тыс. при полном взносе 400 000 ₽). */
  function iisContributionRefund(annualContrib, taxRateFrac) {
    const base = Math.min(Math.max(0, annualContrib), IIS_CAP);
    return base * taxRateFrac;
  }

  /** 5. ИИС-3: вычет на взнос учитывается только если useDeduction === true. */
  function iis3Projection(input) {
    const annualContrib = Math.min(Math.max(0, num(input.annualContrib) || 0), IIS_CAP);
    const years = Math.max(5, Math.round(num(input.years) || 5));
    const yieldPct = num(input.yieldPct) || 12;
    const taxRateFrac = input.taxRate === "15" ? 0.15 : 0.13;
    const useDeduction = !!input.useDeduction;
    const r = yieldPct / 100;
    let balance = 0;
    let totalContrib = 0;
    let totalRefund = 0;
    const refundsByYear = [];
    for (let y = 1; y <= years; y++) {
      balance = (balance + annualContrib) * (1 + r);
      totalContrib += annualContrib;
      const ref = useDeduction ? iisContributionRefund(annualContrib, taxRateFrac) : 0;
      totalRefund += ref;
      refundsByYear.push(ref);
    }
    const gain = Math.max(0, balance - totalContrib);
    const taxableGain = Math.max(0, gain - IIS_GAIN_EXEMPT);
    const taxOnGain = taxableGain * taxRateFrac;
    const balanceAfterIis = balance - taxOnGain;
    const effNoDed =
      totalContrib > 0 && years > 0
        ? (Math.pow(balanceAfterIis / totalContrib, 1 / years) - 1) * 100
        : null;
    const wealthNoDed = balanceAfterIis;
    const wealthWithDed = balanceAfterIis + totalRefund;
    const effWithDed =
      useDeduction && totalContrib > 0 && years > 0
        ? (Math.pow(wealthWithDed / totalContrib, 1 / years) - 1) * 100
        : null;
    return {
      totalContrib,
      balanceBeforeTax: balance,
      gain,
      taxOnGain,
      balanceAfterIis,
      totalRefund,
      refundsByYear,
      wealthNoDed,
      wealthWithDed,
      effNoDed,
      effWithDed,
      useDeduction,
      taxRateFrac,
    };
  }

  function bondToYtmInputs(bond) {
    if (!bond) return null;
    const face = num(bond.FACEVALUE) || 1000;
    const pricePct = num(bond.PRICEPCT);
    const couponAnnual =
      num(bond.COUPONPERCENT) != null && num(bond.COUPONPERCENT) > 0
        ? num(bond.COUPONPERCENT)
        : (() => {
            const cv = num(bond.COUPONVALUE);
            const period = num(bond.COUPONPERIOD) || 182;
            if (cv != null && cv > 0) return (cv * (365.25 / period) / face) * 100;
            return num(bond.EFFECTIVEYIELD);
          })();
    const period = num(bond.COUPONPERIOD) || 182;
    const payPerYear = period > 0 ? Math.max(1, Math.round(365.25 / period)) : 2;
    let days = num(bond._baCalcDays);
    if (days == null) {
      const end = bond.OFFERDATE || bond.MATDATE;
      if (end) {
        const d = new Date(String(end).slice(0, 10) + "T12:00:00Z");
        if (!Number.isNaN(d.getTime())) days = Math.max(1, (d.getTime() - Date.now()) / 86400000);
      }
    }
    return {
      face,
      pricePct,
      nkd: num(bond.ACCRUEDINT) || 0,
      couponAnnual,
      paymentsPerYear: payPerYear,
      days: days || 365,
      feePct: 0.05,
      taxMode: "ndfl13",
    };
  }

  const state = { panel: "ytm", iisDeduction: false, compareDeduction: false };

  function metric(k, v) {
    return `<div class="ba-calc-metric"><span class="k">${esc(k)}</span><span class="v">${v}</span></div>`;
  }

  function readYtmForm() {
    return {
      pricePct: num(document.getElementById("baYtmPricePct") && document.getElementById("baYtmPricePct").value),
      priceRub: num(document.getElementById("baYtmPriceRub") && document.getElementById("baYtmPriceRub").value),
      face: num(document.getElementById("baYtmFace") && document.getElementById("baYtmFace").value),
      nkd: num(document.getElementById("baYtmNkd") && document.getElementById("baYtmNkd").value),
      autoNkd: !!(document.getElementById("baYtmAutoNkd") && document.getElementById("baYtmAutoNkd").checked),
      couponAnnual: num(document.getElementById("baYtmCoupon") && document.getElementById("baYtmCoupon").value),
      paymentsPerYear: num(document.getElementById("baYtmPay") && document.getElementById("baYtmPay").value),
      days: num(document.getElementById("baYtmDays") && document.getElementById("baYtmDays").value),
      feePct: num(document.getElementById("baYtmFee") && document.getElementById("baYtmFee").value),
      taxMode: (document.getElementById("baYtmTax") && document.getElementById("baYtmTax").value) || "ndfl13",
    };
  }

  function paintYtm() {
    const out = document.getElementById("baYtmOut");
    if (!out) return;
    const raw = readYtmForm();
    if (raw.autoNkd && raw.nkd == null) raw.nkd = 0;
    const r = netYieldToMaturity(raw);
    out.innerHTML =
      metric("Грязная доходность, % год.", pct(r.grossYieldAnnual)) +
      metric("Чистая доходность, % год.", pct(r.netYieldAnnual)) +
      metric("Купоны брутто", rub(r.couponsGross)) +
      metric("Налог (купон + тело)", rub(r.totalTax)) +
      metric("Итог в ₽ на 1 бумагу", rub(r.netRub)) +
      metric("Вложение (грязная + комиссия)", rub(r.invested));
  }

  function paintPassive() {
    const out = document.getElementById("baPassiveOut");
    if (!out) return;
    const r = passiveIncomeTarget({
      target: num(document.getElementById("baPassiveTarget").value),
      period: document.getElementById("baPassivePeriod").value,
      yieldPct: num(document.getElementById("baPassiveYield").value),
      taxMode: document.getElementById("baPassiveTax").value,
      avgFace: num(document.getElementById("baPassiveFace").value),
    });
    out.innerHTML =
      metric("Необходимый капитал", rub(r.capital)) +
      metric("Около бумаг (ном. 1000 ₽)", String(r.bonds)) +
      metric("Чистый купонный поток / год", rub(r.annualNet)) +
      metric("Купоны до налога / год", rub(r.annualGrossCoupon));
  }

  function paintReinvest() {
    const out = document.getElementById("baReinvOut");
    if (!out) return;
    const r = couponReinvestment({
      start: num(document.getElementById("baReinvStart").value),
      yieldPct: num(document.getElementById("baReinvYield").value),
      freqPerYear: num(document.getElementById("baReinvFreq").value),
      years: num(document.getElementById("baReinvYears").value),
      taxMode: document.getElementById("baReinvTax").value,
    });
    out.innerHTML =
      metric("Без реинвеста", rub(r.endNoReinvest) + " · " + pct(r.cagrNo) + " год.") +
      metric("С реинвестом купонов", rub(r.endReinvest) + " · " + pct(r.cagrRe) + " год.") +
      metric("НДФЛ с купонов", pct(r.taxRate * 100, 0));
  }

  function paintIis() {
    const out = document.getElementById("baIisOut");
    const warn = document.getElementById("baIisWarn");
    if (!out) return;
    const useDed = !!(document.getElementById("baIisDedToggle") && document.getElementById("baIisDedToggle").checked);
    state.iisDeduction = useDed;
    const r = iis3Projection({
      annualContrib: num(document.getElementById("baIisContrib").value),
      yieldPct: num(document.getElementById("baIisYield").value),
      years: num(document.getElementById("baIisYears").value),
      taxRate: document.getElementById("baIisTax").value,
      useDeduction: useDed,
    });
    const refundYears =
      useDed && r.refundsByYear.length
        ? '<p class="ba-calc-lead">Возврат НДФЛ по годам: ' +
          r.refundsByYear.map((v, i) => i + 1 + "-й: " + rub(v)).join(" · ") +
          "</p>"
        : "";
    const refundLine = useDed
      ? metric("Суммарный возврат вычета", rub(r.totalRefund)) +
        metric("Итого с вычетом (счёт + возвраты)", rub(r.wealthWithDed)) +
        metric("Эффективная доходность С вычетом", pct(r.effWithDed)) +
        refundYears
      : "";
    out.innerHTML =
      metric("Взносы за срок", rub(r.totalContrib)) +
      metric("На счёте (после льготы до 30 млн ₽)", rub(r.wealthNoDed)) +
      metric("Налог на доход без льготы ИИС", rub(r.taxOnGain)) +
      metric("Эффективная годовая БЕЗ вычета", pct(r.effNoDed)) +
      refundLine;
    if (warn) {
      warn.hidden = !useDed;
      if (useDed) {
        warn.textContent =
          "Вычет на взнос — возврат из уже уплаченного НДФЛ. Нужен официальный доход и подача 3-НДФЛ. При досрочном закрытии счёта вычет придётся вернуть.";
      }
    }
  }

  function panelYtm() {
    return `<div class="ba-calc-panel" data-ba-calc-panel="ytm">
      <p class="ba-calc-lead">Доходность на одну бумагу к дате оферты/погашения. НКД увеличивает сумму покупки; купоны рублёвых бумаг РФ облагаются НДФЛ (совокупная база за год).</p>
      <div class="ba-calc-form">
        <label>Цена, % номинала<input id="baYtmPricePct" type="number" min="1" max="200" step="0.01" value="98"></label>
        <label>или цена, ₽<input id="baYtmPriceRub" type="number" min="0" step="0.01" placeholder="авто"></label>
        <label>Номинал, ₽<input id="baYtmFace" type="number" min="1" value="1000"></label>
        <label>НКД, ₽<input id="baYtmNkd" type="number" min="0" step="0.01" value="15"></label>
        <label class="ba-calc-check"><input type="checkbox" id="baYtmAutoNkd" /> если НКД пустой — считать 0</label>
        <label>Купон, % год.<input id="baYtmCoupon" type="number" min="0" step="0.01" value="16"></label>
        <label>Выплат в год<input id="baYtmPay" type="number" min="1" max="12" value="2"></label>
        <label>Дней до погашения<input id="baYtmDays" type="number" min="1" value="730"></label>
        <label>Комиссия, %<input id="baYtmFee" type="number" min="0" step="0.01" value="0.05"></label>
        <label>НДФЛ
          <select id="baYtmTax">
            <option value="ndfl13">13%</option>
            <option value="ndfl15">15%</option>
            <option value="progressive">Прогрессивная (≈13%)</option>
            <option value="none">Без налога (модель)</option>
          </select>
        </label>
      </div>
      <div class="ba-calc-grid" id="baYtmOut"></div>
    </div>`;
  }

  function panelPassive() {
    return `<div class="ba-calc-panel" data-ba-calc-panel="passive" hidden>
      <p class="ba-calc-lead">Сколько капитала нужно, чтобы получать заданный купонный поток после НДФЛ. ЛДВ на купоны не распространяется.</p>
      <div class="ba-calc-form">
        <label>Цель, ₽
          <input id="baPassiveTarget" type="number" min="1000" step="1000" value="50000">
        </label>
        <label>Период
          <select id="baPassivePeriod"><option value="month">В месяц</option><option value="quarter">В квартал</option></select>
        </label>
        <label>Средняя купонная доходность портфеля, %<input id="baPassiveYield" type="number" min="0.1" step="0.1" value="14"></label>
        <label>НДФЛ
          <select id="baPassiveTax"><option value="ndfl13">13%</option><option value="ndfl15">15%</option></select>
        </label>
        <label>Средний номинал, ₽<input id="baPassiveFace" type="number" value="1000"></label>
      </div>
      <p class="ba-calc-warn">⚠ Купоны облагаются НДФЛ; льгота долгосрочного владения на купоны не действует.</p>
      <div class="ba-calc-grid" id="baPassiveOut"></div>
    </div>`;
  }

  function panelReinvest() {
    return `<div class="ba-calc-panel" data-ba-calc-panel="reinvest" hidden>
      <p class="ba-calc-lead">Сравнение: купоны на отдельный счёт или немедленное реинвестирование (после НДФЛ с каждого купона).</p>
      <div class="ba-calc-form">
        <label>Начальная сумма, ₽<input id="baReinvStart" type="number" value="500000" step="10000"></label>
        <label>Купонная доходность, %<input id="baReinvYield" type="number" value="14" step="0.1"></label>
        <label>Частота (раз/год)<input id="baReinvFreq" type="number" min="1" max="12" value="2"></label>
        <label>Срок, лет<input id="baReinvYears" type="number" min="1" max="40" value="5"></label>
        <label>НДФЛ<select id="baReinvTax"><option value="ndfl13">13%</option><option value="ndfl15">15%</option></select></label>
      </div>
      <div class="ba-calc-grid" id="baReinvOut"></div>
    </div>`;
  }

  function panelTaxInfo() {
    return `<div class="ba-calc-panel" data-ba-calc-panel="taxinfo" hidden>
      <div class="ba-calc-info">
        <h4>ЛДВ (льгота долгосрочного владения)</h4>
        <ul>
          <li>Только прибыль от <strong>продажи</strong> или <strong>погашения</strong> (разница цены и номинала/покупки), не купоны.</li>
          <li>Владение более 3 лет; лимит освобождения 3 млн ₽ за каждый полный год владения.</li>
          <li>С 2025 г.: не применяется к облигациям, которые хоть раз учитывались на ИИС.</li>
        </ul>
        <h4>ИИС-3</h4>
        <ul>
          <li>Вычет на взнос: до 400 000 ₽ взноса в год → возврат до 52 000 ₽ (13%) или 60 000 ₽ (15%).</li>
          <li>Вычет — возврат из <strong>уже уплаченного</strong> НДФЛ; нужен официальный доход и ежегодная 3-НДФЛ.</li>
          <li>Освобождение инвестиционного дохода до 30 млн ₽ при закрытии после минимального срока (5 лет для счетов 2024–2026).</li>
          <li>Купоны на ИИС-3 всё равно могут облагаться налогом вне льготы на доход по закрытию — уточняйте свой режим у брокера.</li>
        </ul>
      </div>
    </div>`;
  }

  function panelIis() {
    return `<div class="ba-calc-panel" data-ba-calc-panel="iis" hidden>
      <p class="ba-calc-lead">Счёт ИИС-3 отделён от доходности конкретной облигации. Сначала смотрите сценарий <strong>без</strong> вычета на взнос.</p>
      <div class="ba-calc-form">
        <label>Взнос в год, ₽ (макс. 400 000)<input id="baIisContrib" type="number" min="0" max="400000" step="10000" value="400000"></label>
        <label>Доходность портфеля, %<input id="baIisYield" type="number" value="12" step="0.1"></label>
        <label>Срок, лет (≥5)<input id="baIisYears" type="number" min="5" max="30" value="5"></label>
        <label>Ставка НДФЛ
          <select id="baIisTax"><option value="13">13%</option><option value="15">15%</option></select>
        </label>
        <label class="ba-calc-toggle"><input type="checkbox" id="baIisDedToggle" /> Учитывать вычет на взнос (52/60 тыс. ₽/год)</label>
      </div>
      <p class="ba-calc-warn" id="baIisWarn" hidden></p>
      <div class="ba-calc-grid" id="baIisOut"></div>
    </div>`;
  }

  function paintCompare() {
    const out = document.getElementById("baCmpOut");
    const warn = document.getElementById("baCmpWarn");
    if (!out || !global.LdvIisCompare) return;
    const dedEl = document.getElementById("baCmpDedToggle");
    const useDed = dedEl ? dedEl.checked : false;
    state.compareDeduction = useDed;
    const r = LdvIisCompare.compareLdvIis3({
      profit: num(document.getElementById("baCmpProfit").value),
      fullYears: num(document.getElementById("baCmpYears").value),
      annualContrib: num(document.getElementById("baCmpContrib").value),
      yieldPct: num(document.getElementById("baCmpYield").value),
      taxRate: document.getElementById("baCmpTax").value,
      useDeduction: useDed,
      onIisEver: document.getElementById("baCmpIisEver").checked,
    });
    out.innerHTML = LdvIisCompare.buildCompareHtml(r, esc, rub);
    if (warn) {
      if (useDed) {
        warn.hidden = false;
        warn.textContent =
          "Вычет на взнос — возврат из уплаченного НДФЛ. Требуется официальный доход и ежегодная подача 3-НДФЛ. При досрочном закрытии счёта вычет придётся вернуть.";
      } else {
        warn.hidden = true;
        warn.textContent = "";
      }
    }
    if (r && r.onIisEver) {
      out.insertAdjacentHTML(
        "beforeend",
        '<p class="ba-calc-warn">Если облигация хоть раз была на ИИС, ЛДВ к ней не применить (с 2025 года).</p>'
      );
    }
  }

  function panelCompare() {
    return `<div class="ba-calc-panel" data-ba-calc-panel="compare" hidden>
      <h4 class="ba-calc-subh">Что выгоднее: ЛДВ или ИИС-3?</h4>
      <p class="ba-calc-lead">Сравнение налога с <strong>прибыли от продажи / погашения</strong> (купонный поток считается отдельно).</p>
      <div class="ba-calc-form">
        <label>Прибыль от продажи/погашения, ₽<input id="baCmpProfit" type="number" value="5000000" step="10000"></label>
        <label>Срок владения, лет<input id="baCmpYears" type="number" min="0" value="4"></label>
        <label>Взнос ИИС в год, ₽<input id="baCmpContrib" type="number" max="400000" value="400000" step="10000"></label>
        <label>Доходность портфеля, %<input id="baCmpYield" type="number" value="10" step="0.1"></label>
        <label>НДФЛ<select id="baCmpTax"><option value="13">13%</option><option value="15">15%</option></select></label>
        <label class="ba-calc-check"><input type="checkbox" id="baCmpIisEver" /> Бумага хоть раз была на ИИС</label>
        <label class="ba-calc-toggle"><input type="checkbox" id="baCmpDedToggle" /> Учитывать вычет на взнос ИИС (52/60 тыс. ₽/год)</label>
      </div>
      <p class="ba-calc-warn" id="baCmpWarn" hidden></p>
      <div id="baCmpOut" class="ldv-iis-block"></div>
      <aside class="ba-calc-demo">
        <p><strong>Пример:</strong> При прибыли 5 млн ₽ и сроке владения 4 года: ЛДВ освобождает 12 млн ₽ — налог 0. ИИС-3 БЕЗ вычета на взнос освобождает доход до 30 млн ₽ при закрытии — налог 0. Если вы НЕ подаёте на вычет на взнос, сценарии А и Б сопоставимы. Если вы подаёте на вычет (есть официальный доход), ИИС-3 даёт дополнительно 52–60 тыс. ₽/год возврата — но это не «доходность», а возврат вашего же НДФЛ. При досрочном закрытии счёта вычет придётся вернуть.</p>
      </aside>
    </div>`;
  }

  function panelHowto() {
    return `<details class="ba-calc-howto">
      <summary>Как пользоваться</summary>
      <ol>
        <li>Введите цену покупки и НКД — НКД увеличивает вложение при покупке, но возвращается в первом купоне.</li>
        <li>Ориентируйтесь на <strong>чистую доходность</strong>, а не на YTM в приложении брокера — там часто нет налогов и комиссий.</li>
        <li>При удержании до погашения ЛДВ не освобождает купоны — НДФЛ с купонов всё равно.</li>
        <li>В калькуляторе ИИС-3 сначала результат <strong>без</strong> вычета; затем включите переключатель, если подаёте на вычет и есть официальный доход.</li>
      </ol>
    </details>`;
  }

  function bindPanel(host) {
    host.querySelectorAll("input, select").forEach((el) => {
      el.addEventListener("input", () => {
        if (state.panel === "ytm") paintYtm();
        if (state.panel === "passive") paintPassive();
        if (state.panel === "reinvest") paintReinvest();
        if (state.panel === "iis") paintIis();
        if (state.panel === "compare") paintCompare();
      });
      el.addEventListener("change", () => {
        if (state.panel === "ytm") paintYtm();
        if (state.panel === "passive") paintPassive();
        if (state.panel === "reinvest") paintReinvest();
        if (state.panel === "iis") paintIis();
        if (state.panel === "compare") paintCompare();
      });
    });
    const ded = host.querySelector("#baIisDedToggle");
    if (ded) {
      ded.checked = state.iisDeduction;
      ded.addEventListener("change", paintIis);
    }
    const cmpDed = host.querySelector("#baCmpDedToggle");
    if (cmpDed) {
      cmpDed.checked = false;
      cmpDed.addEventListener("change", paintCompare);
    }
    paintYtm();
    paintPassive();
    paintReinvest();
    paintIis();
    paintCompare();
  }

  function setPanel(id) {
    state.panel = id;
    const host = document.getElementById("baCalcBody");
    if (!host) return;
    host.querySelectorAll("[data-ba-calc-panel]").forEach((p) => {
      p.hidden = p.getAttribute("data-ba-calc-panel") !== id;
    });
    document.querySelectorAll("#baCalcTabs [data-ba-calc-tab]").forEach((btn) => {
      btn.classList.toggle("active", btn.getAttribute("data-ba-calc-tab") === id);
    });
    if (id === "ytm") paintYtm();
    if (id === "passive") paintPassive();
    if (id === "reinvest") paintReinvest();
    if (id === "iis") paintIis();
    if (id === "compare") paintCompare();
  }

  function renderShell() {
    const root = document.getElementById("baCalcSuite");
    if (!root || root.dataset.rendered === "1") return;
    root.dataset.rendered = "1";
    root.innerHTML =
      '<div class="ba-calc-head">' +
      "<h3>Калькуляторы облигаций · налоги РФ</h3>" +
      '<nav class="ba-calc-tabs" id="baCalcTabs" role="tablist">' +
      '<button type="button" class="active" data-ba-calc-tab="ytm" role="tab">Чистая YTM</button>' +
      '<button type="button" data-ba-calc-tab="passive" role="tab">Пассивный доход</button>' +
      '<button type="button" data-ba-calc-tab="reinvest" role="tab">Реинвест купонов</button>' +
      '<button type="button" data-ba-calc-tab="taxinfo" role="tab">Налоговые льготы</button>' +
      '<button type="button" data-ba-calc-tab="iis" role="tab">ИИС-3</button>' +
      '<button type="button" data-ba-calc-tab="compare" role="tab">ЛДВ или ИИС-3?</button>' +
      "</nav></div>" +
      '<div id="baCalcBody">' +
      panelYtm() +
      panelPassive() +
      panelReinvest() +
      panelTaxInfo() +
      panelIis() +
      panelCompare() +
      "</div>" +
      panelHowto();
    document.getElementById("baCalcTabs").addEventListener("click", (ev) => {
      const btn = ev.target.closest("[data-ba-calc-tab]");
      if (!btn) return;
      setPanel(btn.getAttribute("data-ba-calc-tab"));
    });
    bindPanel(document.getElementById("baCalcBody"));
  }

  function prefillFromBond(bond) {
    renderShell();
    const inp = bondToYtmInputs(bond);
    if (!inp) return;
    const set = (id, v) => {
      const el = document.getElementById(id);
      if (el && v != null) el.value = String(v);
    };
    set("baYtmPricePct", inp.pricePct);
    set("baYtmFace", inp.face);
    set("baYtmNkd", inp.nkd);
    set("baYtmCoupon", inp.couponAnnual);
    set("baYtmPay", inp.paymentsPerYear);
    set("baYtmDays", Math.round(inp.days));
    set("baYtmFee", inp.feePct);
    setPanel("ytm");
    paintYtm();
  }

  function mount() {
    renderShell();
  }

  const api = {
    netYieldToMaturity,
    passiveIncomeTarget,
    couponReinvestment,
    iis3Projection,
    iisContributionRefund,
    bondToYtmInputs,
    mount,
    prefillFromBond,
  };
  global.BondCalculators = api;
  if (typeof module !== "undefined" && module.exports) module.exports = api;
})(typeof window !== "undefined" ? window : global);