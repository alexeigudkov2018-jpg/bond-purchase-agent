/**
 * Сравнение ЛДВ (брокер) vs ИИС-3: налог с прибыли от продажи / погашения.
 * Вычет на взнос ИИС — только при useDeduction: true.
 */
(function (global) {
  "use strict";

  const LDV_LIMIT_PER_YEAR = 3_000_000;
  const IIS_GAIN_EXEMPT = 30_000_000;
  const IIS_CAP = 400000;

  function num(v) {
    const n = typeof v === "number" ? v : parseFloat(String(v == null ? "" : v).replace(",", "."));
    return Number.isFinite(n) ? n : null;
  }

  /**
   * @returns сценарии А/Б/В, экономия, тексты выводов
   */
  function compareLdvIis3(input) {
    const profit = Math.max(0, num(input.profit) || 0);
    const fullYears = Math.max(0, Math.floor(num(input.fullYears) || 0));
    const annualContrib = Math.min(IIS_CAP, Math.max(0, num(input.annualContrib) || 0));
    const taxRate = input.taxRate === "15" || input.taxRate === 0.15 ? 0.15 : 0.13;
    const useDeduction = !!input.useDeduction;
    const onIisEver = !!input.onIisEver;

    const baselineTax = profit > 0 ? profit * taxRate : 0;

    const ldvEligible = fullYears >= 3 && !onIisEver;
    const ldvLimit = ldvEligible ? LDV_LIMIT_PER_YEAR * fullYears : 0;
    const taxableA = ldvEligible ? Math.max(0, profit - ldvLimit) : profit;
    const taxA = taxableA * taxRate;

    const iisTermOk = fullYears >= 5;
    // Сценарий Б: освобождение до 30 млн при закрытии (учебно; при сроке < 5 лет — сноска в UI).
    const taxableB = Math.max(0, profit - IIS_GAIN_EXEMPT);
    const taxB = taxableB * taxRate;

    const refundPerYear = useDeduction ? annualContrib * taxRate : 0;
    const totalRefund = useDeduction ? refundPerYear * fullYears : 0;
    const taxC = taxB;

    const saveA = baselineTax - taxA;
    const saveB = baselineTax - taxB;
    const saveC = saveB + totalRefund;

    const pick = (a, b) => {
      if (Math.abs(a - b) < 0.5) return "tie";
      return a > b ? "first" : "second";
    };
    const winnerAB = pick(saveA, saveB);
    const winnerAC = useDeduction ? pick(saveA, saveC) : null;

    const ldvTax0UpTo = ldvEligible ? ldvLimit : 0;
    const iisTax0UpTo = iisTermOk ? IIS_GAIN_EXEMPT : 0;

    return {
      profit,
      fullYears,
      annualContrib,
      taxRate,
      useDeduction,
      onIisEver,
      baselineTax,
      ldvEligible,
      ldvLimit,
      taxA,
      iisTermOk,
      taxB,
      taxC,
      totalRefund,
      refundPerYear,
      saveA,
      saveB,
      saveC,
      winnerAB,
      winnerAC,
      ldvTax0UpTo,
      iisTax0UpTo,
    };
  }

  /** HTML метрик и выводов (esc, rub — из калькулятора). */
  function buildCompareHtml(r, esc, rub) {
    if (!r) return "<p class=\"hint\">Укажите прибыль и срок.</p>";
    const lines = [];
    lines.push(
      '<div class="ldv-iis-metric">' +
        '<span class="k">Сценарий А · брокер + ЛДВ</span>' +
        "<span class=\"v\">НДФЛ с продажи: " + rub(r.taxA) +
        (r.ldvEligible
          ? " (лимит ЛДВ " + rub(r.ldvLimit) + ")"
          : r.onIisEver
            ? " · ЛДВ недоступна (бумага на ИИС)"
            : " · ЛДВ с 3 полных лет") +
        "</span></div>"
    );
    lines.push(
      '<div class="ldv-iis-metric">' +
        '<span class="k">Сценарий Б · ИИС-3 без вычета на взнос</span>' +
        "<span class=\"v\">НДФЛ с продажи: " + rub(r.taxB) +
        " (освобождение до " + rub(IIS_GAIN_EXEMPT) + " при закрытии" +
        (r.iisTermOk ? ")" : " · нужен минимум 5 лет на счёте)") +
        "</span></div>"
    );
    if (r.useDeduction) {
      lines.push(
        '<div class="ldv-iis-metric">' +
          '<span class="k">Сценарий В · ИИС-3 с вычетом на взнос</span>' +
          "<span class=\"v\">НДФЛ с продажи: " + rub(r.taxC) +
          " + возврат " + rub(r.totalRefund) + " за " + r.fullYears + " лет</span></div>"
      );
    }
    lines.push(
      '<div class="ldv-iis-metric">' +
        '<span class="k">Экономия vs полная ставка (А)</span><span class="v">' + rub(r.saveA) + "</span></div>"
    );
    lines.push(
      '<div class="ldv-iis-metric">' +
        '<span class="k">Экономия vs полная ставка (Б)</span><span class="v">' + rub(r.saveB) + "</span></div>"
    );
    if (r.useDeduction) {
      lines.push(
        '<div class="ldv-iis-metric">' +
          '<span class="k">Экономия с учётом возвратов (В)</span><span class="v">' + rub(r.saveC) + "</span></div>"
      );
    }

    const verdict = [];
    if (r.winnerAB === "tie") {
      verdict.push("Без вычета на взнос: сценарии А и Б дают одинаковую экономию на налоге с продажи.");
    } else if (r.winnerAB === "first") {
      verdict.push("Без вычета: <strong>брокер + ЛДВ</strong> экономит больше на налоге с продажи, чем ИИС-3 без вычета.");
    } else {
      verdict.push("Без вычета: <strong>ИИС-3 (без вычета на взнос)</strong> экономит больше на налоге с продажи, чем ЛДВ на брокере.");
    }
    if (r.useDeduction && r.winnerAC) {
      if (r.winnerAC === "tie") {
        verdict.push("С вычетом на взнос: налоговая экономия А и В сопоставима (учтён возврат НДФЛ).");
      } else if (r.winnerAC === "first") {
        verdict.push("С вычетом: <strong>ЛДВ на брокере</strong> выгоднее, чем ИИС-3 с возвратами на взнос.");
      } else {
        verdict.push("С вычетом: <strong>ИИС-3 с вычетом на взнос</strong> даёт большую суммарную выгоду (возвраты + льгота на доход).");
      }
    }

    if (r.ldvEligible && r.iisTermOk) {
      verdict.push(
        "При сроке " + r.fullYears + " лет налог 0 по ЛДВ на прибыль до " + rub(r.ldvTax0UpTo) +
          "; на ИИС-3 — до " + rub(r.iisTax0UpTo) + " при закрытии после 5 лет."
      );
      if (r.profit > r.ldvTax0UpTo && r.profit <= r.iisTax0UpTo) {
        verdict.push("При прибыли в этом диапазоне выгоднее ИИС-3 по налогу с продажи.");
      }
      if (r.profit <= r.ldvTax0UpTo) {
        verdict.push("При текущей прибыли оба сценария обнуляют налог с продажи (при соблюдении условий).");
      }
    } else if (r.ldvEligible && !r.iisTermOk) {
      verdict.push("Срок меньше 5 лет: ЛДВ может работать, а льгота ИИС-3 при закрытии — нет; сравнивайте А vs Б.");
    } else if (!r.ldvEligible && r.iisTermOk) {
      verdict.push("ЛДВ недоступна (срок &lt; 3 лет или бумага на ИИС) — ориентируйтесь на ИИС-3 или полный НДФЛ на брокере.");
    }

    verdict.push(
      "Дивиденды и купоны облагаются НДФЛ в любом случае; ЛДВ их не освобождает."
    );
    verdict.push(
      "Если вы <strong>не подаёте</strong> на вычет на взнос (нет официального дохода / не хотите 3-НДФЛ) — ориентируйтесь на сравнение <strong>А vs Б</strong>. Вычет — возврат из уже уплаченного НДФЛ, не автоматическая льгота."
    );

    return (
      '<div class="ldv-iis-grid">' + lines.join("") + "</div>" +
      '<div class="ldv-iis-verdict">' + verdict.map((t) => "<p>" + t + "</p>").join("") + "</div>"
    );
  }

  const api = { compareLdvIis3, buildCompareHtml, LDV_LIMIT_PER_YEAR, IIS_GAIN_EXEMPT, IIS_CAP };
  global.LdvIisCompare = api;
  if (typeof module !== "undefined" && module.exports) module.exports = api;
})(typeof window !== "undefined" ? window : global);