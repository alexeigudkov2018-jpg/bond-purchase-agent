/* Эшелоны ликвидности MOEX для пикера свечей и панели Роуленда. */
(function (global) {
  "use strict";

  var TIER1 = {
    SBER: 1, SBERP: 1, GAZP: 1, LKOH: 1, ROSN: 1, NVTK: 1, GMKN: 1, PLZL: 1, YDEX: 1, T: 1,
    TATN: 1, TATNP: 1, SURG: 1, SNGSP: 1, CHMF: 1, NLMK: 1, MAGN: 1, ALRS: 1, MOEX: 1, VTBR: 1,
    MGNT: 1, MTSS: 1, FIVE: 1, IRAO: 1, OZON: 1, PHOR: 1, RUAL: 1, HEAD: 1
  };

  function tierOf(ticker) {
    if (!ticker) return "—";
    if (ticker === "IMOEX" || ticker === "RGBITR10Y" || String(ticker).indexOf("MOEX") === 0) return "индекс";
    return TIER1[ticker] ? "1" : "2";
  }

  function tierLabel(ticker) {
    var t = tierOf(ticker);
    if (t === "индекс") return "индекс";
    return "эшелон " + t;
  }

  function pickerLabel(ticker) {
    if (!ticker) return "";
    if (tierOf(ticker) === "индекс" && ticker === "IMOEX") return "IMOEX · индекс";
    if (tierOf(ticker) === "индекс") return ticker + " · индекс";
    return ticker + " · " + tierLabel(ticker);
  }

  global.CandleTiers = {
    TIER1: TIER1,
    tierOf: tierOf,
    tierLabel: tierLabel,
    pickerLabel: pickerLabel
  };
})(typeof window !== "undefined" ? window : globalThis);