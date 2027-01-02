/**
 * Калькуляторы по акциям (вкладка 15): продажа, дивиденды, ИИС-3, прогрессивный НДФЛ.
 * Вычет на взнос ИИС-3 — только при включённом переключателе.
 */
(function (global) {
  "use strict";

  const IIS_CAP = 400000;
  const IIS_GAIN_EXEMPT = 30_000_000;
  const LDV_LIMIT_PER_YEAR = 3_000_000;
  const PROGRESSIVE_THRESHOLD = 2_400_000;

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
    return v.toFixed(d == null ? 2 : d).replace(".", ",") + "%";
  }
  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, (ch) => ({
      "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
    }[ch]));
  }

  function taxRateFrac(mode) {
    if (mode === "ndfl15") return 0.15;
    return 0.13;
  }

  /** 4. Прогрессивная шкала НДФЛ по базе за год (операции с ЦБ). */
  function progressiveTax(annualBase) {
    const base = Math.max(0, num(annualBase) || 0);
    if (base <= PROGRESSIVE_THRESHOLD) {
      return {
        tax: base * 0.13,
        effectivePct: base > 0 ? 13 : 0,
        marginalPct: 13,
        overThreshold: 0,
      };
    }
    const tax = PROGRESSIVE_THRESHOLD * 0.13 + (base - PROGRESSIVE_THRESHOLD) * 0.15;
    return {
      tax,
      effectivePct: base > 0 ? (tax / base) * 100 : 0,
      marginalPct: 15,
      overThreshold: base - PROGRESSIVE_THRESHOLD,
    };
  }

  function taxOnGain(gain, mode) {
    if (!(gain > 0)) return 0;
    if (mode === "progressive") return progressiveTax(gain).tax;
    return gain * taxRateFrac(mode);
  }

  /** 1. Чистая прибыль от продажи с ЛДВ. */
  function stockSaleProfit(input) {
    const buy = num(input.buyPrice);
    const sell = num(input.sellPrice);
    const qty = Math.max(1, Math.round(num(input.qty) || 1));
    const feePct = Math.max(0, num(input.feePct) || 0);
    const fullYears = Math.max(0, Math.floor(num(input.holdingYears) || 0));
    const onIisEver = !!input.onIisEver;
    const taxMode = input.taxMode || "ndfl13";
    if (buy == null || sell == null) return null;
    const buyTotal = buy * qty;
    const sellTotal = sell * qty;
    const feeBuy = buyTotal * (feePct / 100);
    const feeSell = sellTotal * (feePct / 100);
    const grossProfit = sellTotal - buyTotal - feeBuy - feeSell;
    const ldvEligible = fullYears >= 3 && !onIisEver && grossProfit > 0;
    const ldvLimit = ldvEligible ? LDV_LIMIT_PER_YEAR * fullYears : 0;
    const ldvApplied = ldvEligible ? Math.min(grossProfit, ldvLimit) : 0;
    const taxableGain = Math.max(0, grossProfit - ldvApplied);
    const ndfl = taxOnGain(taxableGain, taxMode);
    const netProfit = grossProfit - ndfl;
    const invested = buyTotal + feeBuy;
    const netYieldPct = invested > 0 ? (netProfit / invested) * 100 : null;
    return {
      buyTotal,
      sellTotal,
      feeBuy,
      feeSell,
      grossProfit,
      ldvEligible,
      ldvLimit,
      ldvApplied,
      taxableGain,
      ndfl,
      netProfit,
      netYieldPct,
      fullYears,
      onIisEver,
    };
  }

  /** 2. Дивиденды после НДФЛ. */
  function dividendYieldCalc(input) {
    const invest = Math.max(0, num(input.invest) || 0);
    const dps = num(input.dps);
    const qty = Math.max(0, Math.round(num(input.qty) || 0));
    const price = num(input.price);
    let shares = qty;
    if (!shares && invest > 0 && price > 0) shares = Math.floor(invest / price);
    if (!shares) shares = 0;
    const basis = invest > 0 ? invest : shares * (price || 0);
    const gross = dps != null && shares > 0 ? shares * dps : null;
    const tr = taxRateFrac(input.taxMode || "ndfl13");
    const tax = gross != null ? gross * tr : null;
    const net = gross != null && tax != null ? gross - tax : null;
    const yieldNetPct = basis > 0 && net != null ? (net / basis) * 100 : null;
    return { shares, basis, gross, tax, net, yieldNetPct, taxRate: tr };
  }

  function iisContributionRefund(annualContrib, taxRateFracVal) {
    const base = Math.min(Math.max(0, annualContrib), IIS_CAP);
    return base * taxRateFracVal;
  }

  /** 3. ИИС-3 (вычет на взнос — отдельный флаг). */
  function iis3Projection(input) {
    const annualContrib = Math.min(Math.max(0, num(input.annualContrib) || 0), IIS_CAP);
    const years = Math.max(5, Math.round(num(input.years) || 5));
    const yieldPct = num(input.yieldPct) || 12;
    const taxRateFracVal = input.taxRate === "15" ? 0.15 : 0.13;
    const useDeduction = !!input.useDeduction;
    const r = yieldPct / 100;
    let balance = 0;
    let totalContrib = 0;
    let totalRefund = 0;
    const refundsByYear = [];
    for (let y = 1; y <= years; y++) {
      balance = (balance + annualContrib) * (1 + r);
      totalContrib += annualContrib;
      const ref = useDeduction ? iisContributionRefund(annualContrib, taxRateFracVal) : 0;
      totalRefund += ref;
      refundsByYear.push(ref);
    }
    const gain = Math.max(0, balance - totalContrib);
    const taxableGain = Math.max(0, gain - IIS_GAIN_EXEMPT);
    const taxOnGainAmt = taxableGain * taxRateFracVal;
    const balanceAfterIis = balance - taxOnGainAmt;
    const effNoDed =
      totalContrib > 0 && years > 0
        ? (Math.pow(balanceAfterIis / totalContrib, 1 / years) - 1) * 100
        : null;
    const wealthWithDed = balanceAfterIis + totalRefund;
    const effWithDed =
      useDeduction && totalContrib > 0 && years > 0
        ? (Math.pow(wealthWithDed / totalContrib, 1 / years) - 1) * 100
        : null;
    return {
      totalContrib,
      balanceBeforeTax: balance,
      gain,
      taxOnGain: taxOnGainAmt,
      balanceAfterIis,
      totalRefund,
      refundsByYear,
      wealthNoDed: balanceAfterIis,
      wealthWithDed,
      effNoDed,
      effWithDed,
      useDeduction,
    };
  }

  const state = { panel: "sale", iisDeduction: false, compareDeduction: false };

  function metric(k, v) {
    return `<div class="st-calc-metric"><span class="k">${esc(k)}</span><span class="v">${v}</span></div>`;
  }

  function paintSale() {
    const out = document.getElementById("stSaleOut");
    if (!out) return;
    const r = stockSaleProfit({
      buyPrice: num(document.getElementById("stSaleBuy").value),
      sellPrice: num(document.getElementById("stSaleSell").value),
      qty: num(document.getElementById("stSaleQty").value),
      feePct: num(document.getElementById("stSaleFee").value),
      holdingYears: num(document.getElementById("stSaleYears").value),
      taxMode: document.getElementById("stSaleTax").value,
      onIisEver: document.getElementById("stSaleIis").checked,
    });
    if (!r) {
      out.innerHTML = "<p class=\"hint\">Укажите цены покупки и продажи.</p>";
      return;
    }
    const ldvNote = r.ldvEligible
      ? "ЛДВ: " + rub(r.ldvApplied) + " из лимита " + rub(r.ldvLimit)
      : r.onIisEver
        ? "ЛДВ не применяется (бумага на ИИС с 2025)"
        : r.fullYears < 3
          ? "ЛДВ: нужно > 3 полных лет"
          : "ЛДВ не применима";
    out.innerHTML =
      metric("Валовая прибыль", rub(r.grossProfit)) +
      metric("Комиссии", rub(r.feeBuy + r.feeSell)) +
      metric("Налоговая база", rub(r.taxableGain)) +
      metric("ЛДВ", ldvNote) +
      metric("НДФЛ", rub(r.ndfl)) +
      metric("Чистая прибыль", rub(r.netProfit)) +
      metric("Чистая доходность", pct(r.netYieldPct));
  }

  function paintDiv() {
    const out = document.getElementById("stDivOut");
    if (!out) return;
    const r = dividendYieldCalc({
      invest: num(document.getElementById("stDivInvest").value),
      dps: num(document.getElementById("stDivDps").value),
      qty: num(document.getElementById("stDivQty").value),
      price: num(document.getElementById("stDivPrice").value),
      taxMode: document.getElementById("stDivTax").value,
    });
    out.innerHTML =
      metric("Акций в расчёте", String(r.shares)) +
      metric("Дивиденды брутто", rub(r.gross)) +
      metric("НДФЛ с дивидендов", rub(r.tax)) +
      metric("Чистые дивиденды", rub(r.net)) +
      metric("Доходность на капитал", pct(r.yieldNetPct));
  }

  function paintIis() {
    const out = document.getElementById("stIisOut");
    const warn = document.getElementById("stIisWarn");
    if (!out) return;
    const useDed = !!(document.getElementById("stIisDedToggle") && document.getElementById("stIisDedToggle").checked);
    state.iisDeduction = useDed;
    const r = iis3Projection({
      annualContrib: num(document.getElementById("stIisContrib").value),
      yieldPct: num(document.getElementById("stIisYield").value),
      years: num(document.getElementById("stIisYears").value),
      taxRate: document.getElementById("stIisTax").value,
      useDeduction: useDed,
    });
    const refundYears =
      useDed && r.refundsByYear.length
        ? '<p class="st-calc-lead">Возврат по годам: ' +
          r.refundsByYear.map((v, i) => i + 1 + "-й: " + rub(v)).join(" · ") +
          "</p>"
        : "";
    const extra = useDed
      ? metric("Суммарный возврат вычета", rub(r.totalRefund)) +
        metric("Итого с вычетом", rub(r.wealthWithDed)) +
        metric("Эффективная доходность С вычетом", pct(r.effWithDed)) +
        refundYears
      : "";
    out.innerHTML =
      metric("Взносы за срок", rub(r.totalContrib)) +
      metric("Налог на доход (до льготы 30 млн ₽)", rub(r.taxOnGain)) +
      metric("На счёте БЕЗ вычета", rub(r.wealthNoDed)) +
      metric("Эффективная доходность БЕЗ вычета", pct(r.effNoDed)) +
      extra;
    if (warn) {
      warn.hidden = !useDed;
      if (useDed) {
        warn.textContent =
          "Вычет на взнос — возврат из уплаченного НДФЛ. Нужен официальный доход и 3-НДФЛ. При досрочном закрытии счёта вычет вернуть.";
      }
    }
  }

  function paintProg() {
    const out = document.getElementById("stProgOut");
    if (!out) return;
    const r = progressiveTax(num(document.getElementById("stProgBase").value));
    out.innerHTML =
      metric("Налог", rub(r.tax)) +
      metric("Ставка на превышение 2,4 млн ₽", pct(r.marginalPct, 0)) +
      metric("Эффективная ставка", pct(r.effectivePct)) +
      metric("База сверх порога", rub(r.overThreshold));
  }

  function panelSale() {
    return `<div class="st-calc-panel" data-st-panel="sale">
      <p class="st-calc-lead">Прибыль от продажи на брокерском счёте. ЛДВ: 3 млн ₽ × полных лет владения (не на ИИС с 2025).</p>
      <div class="st-calc-form">
        <label>Цена покупки, ₽<input id="stSaleBuy" type="number" min="0" step="0.01" value="250"></label>
        <label>Цена продажи, ₽<input id="stSaleSell" type="number" min="0" step="0.01" value="320"></label>
        <label>Количество<input id="stSaleQty" type="number" min="1" value="100"></label>
        <label>Комиссия, %<input id="stSaleFee" type="number" min="0" step="0.01" value="0.05"></label>
        <label>Полных лет владения<input id="stSaleYears" type="number" min="0" max="40" value="4"></label>
        <label>НДФЛ<select id="stSaleTax">
          <option value="ndfl13">13%</option><option value="ndfl15">15%</option><option value="progressive">Прогрессивная</option>
        </select></label>
        <label class="st-calc-check"><input type="checkbox" id="stSaleIis" /> Бумага учитывалась на ИИС (ЛДВ нет)</label>
      </div>
      <div class="st-calc-grid" id="stSaleOut"></div>
    </div>`;
  }

  function panelDiv() {
    return `<div class="st-calc-panel" data-st-panel="div" hidden>
      <p class="st-calc-lead">Дивиденды облагаются НДФЛ; ЛДВ не распространяется.</p>
      <div class="st-calc-form">
        <label>Сумма вложений, ₽<input id="stDivInvest" type="number" value="100000" step="1000"></label>
        <label>Цена акции, ₽ (для расчёта лотов)<input id="stDivPrice" type="number" value="250" step="0.01"></label>
        <label>Дивиденд на акцию, ₽<input id="stDivDps" type="number" value="30" step="0.01"></label>
        <label>Количество акций<input id="stDivQty" type="number" min="0" placeholder="авто"></label>
        <label>НДФЛ<select id="stDivTax"><option value="ndfl13">13%</option><option value="ndfl15">15%</option></select></label>
      </div>
      <div class="st-calc-grid" id="stDivOut"></div>
    </div>`;
  }

  function panelIis() {
    return `<div class="st-calc-panel" data-st-panel="iis" hidden>
      <p class="st-calc-lead">ИИС-3 отделён от брокерского счёта. Сначала сценарий <strong>без</strong> вычета на взнос.</p>
      <div class="st-calc-form">
        <label>Взнос в год, ₽<input id="stIisContrib" type="number" max="400000" value="400000" step="10000"></label>
        <label>Доходность, %<input id="stIisYield" type="number" value="12" step="0.1"></label>
        <label>Срок, лет (≥5)<input id="stIisYears" type="number" min="5" value="5"></label>
        <label>НДФЛ<select id="stIisTax"><option value="13">13%</option><option value="15">15%</option></select></label>
        <label class="st-calc-toggle"><input type="checkbox" id="stIisDedToggle" /> Учитывать вычет на взнос (52/60 тыс. ₽/год)</label>
      </div>
      <p class="st-calc-warn" id="stIisWarn" hidden></p>
      <div class="st-calc-grid" id="stIisOut"></div>
    </div>`;
  }

  function panelProg() {
    return `<div class="st-calc-panel" data-st-panel="prog" hidden>
      <p class="st-calc-lead">Совокупная налоговая база по операциям с ценными бумагами за год (упрощённо).</p>
      <div class="st-calc-form">
        <label>База за год, ₽<input id="stProgBase" type="number" value="3000000" step="10000"></label>
      </div>
      <div class="st-calc-grid" id="stProgOut"></div>
    </div>`;
  }

  function paintCompare() {
    const out = document.getElementById("stCmpOut");
    const warn = document.getElementById("stCmpWarn");
    if (!out || !global.LdvIisCompare) return;
    const dedEl = document.getElementById("stCmpDedToggle");
    const useDed = dedEl ? dedEl.checked : false;
    state.compareDeduction = useDed;
    const r = LdvIisCompare.compareLdvIis3({
      profit: num(document.getElementById("stCmpProfit").value),
      fullYears: num(document.getElementById("stCmpYears").value),
      annualContrib: num(document.getElementById("stCmpContrib").value),
      yieldPct: num(document.getElementById("stCmpYield").value),
      taxRate: document.getElementById("stCmpTax").value,
      useDeduction: useDed,
      onIisEver: document.getElementById("stCmpIisEver").checked,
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
        '<p class="st-calc-warn">Если бумага хоть раз была на ИИС, ЛДВ к ней не применить (с 2025 года).</p>'
      );
    }
  }

  function panelCompare() {
    return `<div class="st-calc-panel" data-st-panel="compare" hidden>
      <h4 class="st-calc-subh">Что выгоднее: ЛДВ или ИИС-3?</h4>
      <p class="st-calc-lead">Сравнение налога с <strong>прибыли от продажи</strong> (дивиденды и купоны — отдельно).</p>
      <div class="st-calc-form">
        <label>Прибыль от продажи, ₽<input id="stCmpProfit" type="number" value="5000000" step="10000"></label>
        <label>Срок владения, лет<input id="stCmpYears" type="number" min="0" value="4"></label>
        <label>Взнос ИИС в год, ₽<input id="stCmpContrib" type="number" max="400000" value="400000" step="10000"></label>
        <label>Доходность портфеля, %<input id="stCmpYield" type="number" value="10" step="0.1"></label>
        <label>НДФЛ<select id="stCmpTax"><option value="13">13%</option><option value="15">15%</option></select></label>
        <label class="st-calc-check"><input type="checkbox" id="stCmpIisEver" /> Бумага хоть раз была на ИИС</label>
        <label class="st-calc-toggle"><input type="checkbox" id="stCmpDedToggle" /> Учитывать вычет на взнос ИИС (52/60 тыс. ₽/год)</label>
      </div>
      <p class="st-calc-warn" id="stCmpWarn" hidden></p>
      <div id="stCmpOut" class="ldv-iis-block"></div>
      <aside class="st-calc-demo">
        <p><strong>Пример:</strong> При прибыли 5 млн ₽ и сроке владения 4 года: ЛДВ освобождает 12 млн ₽ — налог 0. ИИС-3 БЕЗ вычета на взнос освобождает доход до 30 млн ₽ при закрытии — налог 0. Если вы НЕ подаёте на вычет на взнос, сценарии А и Б сопоставимы. Если вы подаёте на вычет (есть официальный доход), ИИС-3 даёт дополнительно 52–60 тыс. ₽/год возврата — но это не «доходность», а возврат вашего же НДФЛ. При досрочном закрытии счёта вычет придётся вернуть.</p>
      </aside>
    </div>`;
  }

  function panelHowto() {
    return `<details class="st-calc-howto"><summary>Как пользоваться</summary>
      <ol>
        <li>Для продажи укажите полных лет владения — при &gt;3 лет ЛДВ может обнулить налог с прибыли.</li>
        <li>Дивиденды: налог всегда, ЛДВ не помогает.</li>
        <li>ИИС-3: сначала без вычета; включите переключатель только если подаёте на вычет.</li>
        <li>Крупная прибыль и долгий срок — сравните ЛДВ и ИИС-3 во вкладке «ЛДВ vs ИИС».</li>
      </ol>
    </details>`;
  }

  function bindInputs(host) {
    host.querySelectorAll("input, select").forEach((el) => {
      const run = () => {
        if (state.panel === "sale") paintSale();
        if (state.panel === "div") paintDiv();
        if (state.panel === "iis") paintIis();
        if (state.panel === "prog") paintProg();
        if (state.panel === "compare") paintCompare();
      };
      el.addEventListener("input", run);
      el.addEventListener("change", run);
    });
    const ded = host.querySelector("#stIisDedToggle");
    if (ded) {
      ded.checked = false;
      ded.addEventListener("change", paintIis);
    }
    const cmpDed = host.querySelector("#stCmpDedToggle");
    if (cmpDed) {
      cmpDed.checked = false;
      cmpDed.addEventListener("change", paintCompare);
    }
  }

  function setPanel(id) {
    state.panel = id;
    const body = document.getElementById("stCalcBody");
    if (!body) return;
    body.querySelectorAll("[data-st-panel]").forEach((p) => {
      p.hidden = p.getAttribute("data-st-panel") !== id;
    });
    document.querySelectorAll("#stCalcTabs [data-st-calc-tab]").forEach((btn) => {
      btn.classList.toggle("active", btn.getAttribute("data-st-calc-tab") === id);
    });
    if (id === "sale") paintSale();
    if (id === "div") paintDiv();
    if (id === "iis") paintIis();
    if (id === "prog") paintProg();
    if (id === "compare") paintCompare();
  }

  function renderShell() {
    const root = document.getElementById("stCalcSuite");
    if (!root || root.dataset.rendered === "1") return;
    root.dataset.rendered = "1";
    root.innerHTML =
      '<div class="st-calc-head">' +
      "<h3>Калькуляторы по акциям · налоги РФ</h3>" +
      '<nav class="st-calc-tabs" id="stCalcTabs" role="tablist">' +
      '<button type="button" class="active" data-st-calc-tab="sale">Продажа и ЛДВ</button>' +
      '<button type="button" data-st-calc-tab="div">Дивиденды</button>' +
      '<button type="button" data-st-calc-tab="iis">ИИС-3</button>' +
      '<button type="button" data-st-calc-tab="prog">Прогрессивный НДФЛ</button>' +
      '<button type="button" data-st-calc-tab="compare">ЛДВ или ИИС-3?</button>' +
      "</nav></div>" +
      '<div id="stCalcBody">' +
      panelSale() +
      panelDiv() +
      panelIis() +
      panelProg() +
      panelCompare() +
      "</div>" +
      panelHowto();
    document.getElementById("stCalcTabs").addEventListener("click", (ev) => {
      const btn = ev.target.closest("[data-st-calc-tab]");
      if (!btn) return;
      setPanel(btn.getAttribute("data-st-calc-tab"));
    });
    bindInputs(document.getElementById("stCalcBody"));
  }

  function mount() {
    renderShell();
    setPanel(state.panel || "sale");
  }

  const api = {
    stockSaleProfit,
    dividendYieldCalc,
    iis3Projection,
    progressiveTax,
    mount,
  };
  global.StockCalculators = api;
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  if (typeof document !== "undefined") {
    const boot = () => mount();
    if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot);
    else boot();
    const calcTab = document.querySelector('button[data-tab="calc"]');
    if (calcTab && !calcTab.dataset.stCalcWired) {
      calcTab.dataset.stCalcWired = "1";
      calcTab.addEventListener("click", () => mount());
    }
  }
})(typeof window !== "undefined" ? window : global);