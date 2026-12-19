/* Печатный выпуск альманаха и ежедневный пост для соцсетей */
(function (global) {
  "use strict";

  const AP = global.AlmanacPublish || {};

  function data() {
    try { if (typeof DATA !== "undefined" && DATA) return DATA; } catch (e) {}
    return global.DATA || {};
  }
  function num(v) {
    const n = Number(v);
    return Number.isFinite(n) ? n : null;
  }
  function fmt(v, d) {
    const n = num(v);
    if (n == null) return "н/д";
    return n.toFixed(d == null ? 2 : d).replace(".", ",");
  }
  function pct(v) {
    const n = num(v);
    if (n == null) return "н/д";
    return (n > 0 ? "+" : "") + n.toFixed(2).replace(".", ",") + "%";
  }
  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, (ch) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[ch]));
  }
  function lastBar(ticker) {
    const bars = (((data().candles || {}).bars) || {})[ticker] || [];
    return bars.length ? bars[bars.length - 1] : null;
  }
  function legal() {
    return data().disclaimer || "Информация носит информационно-аналитический характер и не является индивидуальной инвестиционной рекомендацией (ИИР) в смысле ст. 6.1-1 Федерального закона от 22.04.1996 № 39-ФЗ «О рынке ценных бумаг».";
  }
  function pack() {
    return data().almanac_issue || {};
  }
  function compositeLatest() {
    const p = data().compositeIndex || {};
    return p.latest || {};
  }
  function dalioPack() {
    return data().dalioMatrix || {};
  }
  function scanLeaders() {
    if (!global.Minervini) return [];
    const scanned = Minervini.scan(data());
    return (scanned.leaders || []).slice(0, 8);
  }
  function monthStamp() {
    const nsi = pack().nsi || {};
    return nsi.month || String((data().kpi || {}).updated_at || "").slice(0, 7) || "";
  }
  function asof() {
    const kpi = data().kpi || {};
    return (kpi.imoex && kpi.imoex.date) || kpi.updated_at || "";
  }
  function ruDate(iso) {
    const s = String(iso || "").slice(0, 10);
    const m = s.match(/^(\d{4})-(\d{2})-(\d{2})$/);
    return m ? m[3] + "." + m[2] + "." + m[1] : s;
  }

  function issueModel() {
    const kpi = data().kpi || {};
    const gold = lastBar("GLDRUBF");
    const usd = lastBar("USDRUBF");
    const ci = compositeLatest();
    const dalio = dalioPack();
    const q = dalio.quadrant || {};
    const druck = dalio.druckenmiller || {};
    const yd = data().yardeniMacro || {};
    const plan = pack().plan || {};
    const stage = plan.stage || {};
    const leaders = scanLeaders();
    const season = data().seasonality || {};
    const allBonds = ((pack().table_c || {}).bonds) || [];
    const ofz = allBonds.filter((b) => String(b.bucket || "").toLowerCase() === "ofz" || String(b.shortname || "").indexOf("ОФЗ") === 0);
    const bonds = (ofz.length ? ofz : allBonds).slice(0, 5);
    const divs = (((pack().table_c || {}).dividends) || []).slice(0, 5);
    const news = (pack().month_news || []).slice(0, 6);
    const bpi = data().bullishPercent || {};
    return { kpi, gold, usd, ci, dalio, q, druck, yd, plan, stage, leaders, season, bonds, divs, news, bpi };
  }

  function issueText() {
    const m = issueModel();
    const lines = [];
    lines.push("Инвестиционный Альманах · Выпуск " + monthStamp());
    lines.push("Дата среза: " + (asof() || "н/д"));
    lines.push(legal());
    lines.push("");
    lines.push("1. Итоги месяца");
    lines.push("IMOEX " + fmt(m.kpi.imoex && m.kpi.imoex.value) + " (" + pct(m.kpi.imoex && m.kpi.imoex.day_pct) + "), RGBI " + fmt(m.kpi.rgbitr && m.kpi.rgbitr.value) + " (" + pct(m.kpi.rgbitr && m.kpi.rgbitr.day_pct) + "), КБД 10Y " + fmt(m.kpi.ofz10 && m.kpi.ofz10.value) + "%, RVI " + fmt(m.kpi.rvi && m.kpi.rvi.value) + ".");
    lines.push("USD/RUB " + fmt(m.usd && m.usd.close, 2) + ", золото GLDRUBF " + fmt(m.gold && m.gold.close, 2) + ".");
    m.news.forEach((ev) => lines.push("- " + (ev.date || "") + " " + (ev.short_label || ev.ticker || "") + " — " + (ev.thesis || "")));
    lines.push("");
    lines.push("2. Макро-диагностика");
    lines.push("Квадрант Далио: " + (m.q.id || "н/д") + " · " + (m.q.title || "") + ". Активы: " + ((m.q.assets || []).join(", ") || "н/д") + ".");
    lines.push("Поворот ликвидности Дракенмиллера: " + (m.druck.label || "н/д") + ".");
    lines.push("Барометр Ярдени: " + (((m.yd.verdict || {}).title) || "н/д") + ". " + (((m.yd.verdict || {}).text) || ""));
    lines.push("Композитный индекс РФ: " + fmt(m.ci.value, 1) + "/100 · " + (m.ci.regime_label || "") + ".");
    lines.push("");
    lines.push("3. Внутренняя структура рынка");
    lines.push("BPI: " + ((m.bpi.verdict && (m.bpi.verdict.title || m.bpi.verdict.now_do)) || "см. вкладку индексов") + ".");
    if (!m.leaders.length) lines.push("Лидеров Минервини (≥6/8 или VCP) на текущем срезе нет.");
    m.leaders.forEach((row) => lines.push("- " + row.ticker + " · " + row.label + (row.vcp && row.pivot ? " · pivot " + fmt(row.pivot) : "")));
    lines.push("");
    lines.push("4. Окно возможностей");
    ((m.season.favorites_next) || []).slice(0, 6).forEach((r) => lines.push("- " + (r.id || "") + " " + (r.title || "") + " · Win " + fmt(r.win, 0) + "%"));
    m.bonds.forEach((b) => lines.push("- ОФЗ " + (b.shortname || b.secid || "") + " · YTM " + fmt(b.ytm) + "%"));
    m.divs.forEach((d) => lines.push("- " + d.ticker + " · див. " + fmt(d.div_yield_pct, 1) + "%"));
    lines.push("");
    lines.push("5. План действий · Табло 2026–2032");
    lines.push((m.stage.title || m.plan.step || "н/д") + ". Взносы: ОФЗ " + (m.stage.ofz_pct != null ? m.stage.ofz_pct : "—") + "% / акции " + (m.stage.equity_pct != null ? m.stage.equity_pct : "—") + "%.");
    lines.push("Фокус: " + ((m.stage.focus || []).join(", ") || "н/д") + ".");
    lines.push(m.stage.rule || "");
    lines.push("");
    lines.push(legal());
    return lines.join("\n");
  }

  function issueHtml() {
    const m = issueModel();
    const news = m.news.map((ev) => "<li><strong>" + esc(ev.date || "") + "</strong> " + esc(ev.short_label || ev.ticker || "") + " — " + esc(ev.thesis || "") + "</li>").join("");
    const leaders = m.leaders.length
      ? m.leaders.map((row) => "<li><strong>" + esc(row.ticker) + "</strong> · " + esc(row.label) + (row.vcp && row.pivot ? " · pivot " + esc(fmt(row.pivot)) : "") + "</li>").join("")
      : "<li>Лидеров Минервини на текущем срезе нет.</li>";
    const season = ((m.season.favorites_next) || []).slice(0, 6).map((r) => "<li>" + esc(r.id || "") + " · " + esc(r.title || "") + " · Win " + esc(fmt(r.win, 0)) + "%</li>").join("") || "<li>н/д</li>";
    const bonds = m.bonds.map((b) => "<li>" + esc(b.shortname || b.secid || "") + " · YTM " + esc(fmt(b.ytm)) + "%</li>").join("") || "<li>н/д</li>";
    const divs = m.divs.map((d) => "<li>" + esc(d.ticker) + " · " + esc(fmt(d.div_yield_pct, 1)) + "%</li>").join("") || "<li>н/д</li>";
    return "<!doctype html><html lang=\"ru\"><head><meta charset=\"utf-8\"><title>Альманах " + esc(monthStamp()) + "</title>"
      + "<style>@page{size:A4;margin:16mm} body{margin:0;background:#fff;color:#1c1915;font:15px/1.45 Georgia,serif} .sheet{max-width:180mm;margin:0 auto;padding:12mm 8mm} h1{font-size:28px;margin:0 0 6px} h2{font-size:18px;margin:22px 0 8px;border-bottom:1px solid #b89856;padding-bottom:4px} .kicker{letter-spacing:.08em;text-transform:uppercase;font:12px/1.3 sans-serif;color:#5c4f38} .legal{font:12px/1.4 sans-serif;color:#5c4f38} .printbar{position:sticky;top:0;background:#fff;padding:8px 0} button{font:14px sans-serif;padding:6px 10px} @media print{.printbar{display:none}}</style></head><body><div class=\"sheet\">"
      + "<div class=\"printbar\"><button type=\"button\" onclick=\"window.print()\">🖨 Сохранить в PDF / Печать</button></div>"
      + "<div class=\"kicker\">Инвестиционный Альманах · Выпуск " + esc(monthStamp()) + "</div>"
      + "<h1>Сводка рынка РФ</h1><p>Дата среза: " + esc(asof() || "н/д") + "</p>"
      + "<p class=\"legal\">" + esc(legal()) + "</p>"
      + "<h2>1. Итоги месяца</h2><p>IMOEX " + esc(fmt(m.kpi.imoex && m.kpi.imoex.value)) + " (" + esc(pct(m.kpi.imoex && m.kpi.imoex.day_pct)) + "), RGBI " + esc(fmt(m.kpi.rgbitr && m.kpi.rgbitr.value)) + ", КБД 10Y " + esc(fmt(m.kpi.ofz10 && m.kpi.ofz10.value)) + "%, RVI " + esc(fmt(m.kpi.rvi && m.kpi.rvi.value)) + ". USD/RUB " + esc(fmt(m.usd && m.usd.close)) + ", золото " + esc(fmt(m.gold && m.gold.close)) + ".</p><ul>" + news + "</ul>"
      + "<h2>2. Макро-диагностика</h2><p>Матрица Далио: квадрант " + esc(m.q.id || "н/д") + " · " + esc(m.q.title || "") + ". Приоритетные активы: " + esc((m.q.assets || []).join(", ") || "н/д") + ". Поворот ликвидности Дракенмиллера: " + esc(m.druck.label || "н/д") + ". Барометр Ярдени: " + esc(((m.yd.verdict || {}).title) || "н/д") + ". Композитный индекс РФ: " + esc(fmt(m.ci.value, 1)) + "/100.</p>"
      + "<h2>3. Внутренняя структура рынка</h2><p>" + esc((m.bpi.verdict && (m.bpi.verdict.title || m.bpi.verdict.now_do)) || "Ширина BPI — на вкладке индексов.") + "</p><ul>" + leaders + "</ul>"
      + "<h2>4. Окно возможностей</h2><p>Сезонные фавориты следующего месяца</p><ul>" + season + "</ul><p>Лучшие ОФЗ</p><ul>" + bonds + "</ul><p>Дивидендные акции</p><ul>" + divs + "</ul>"
      + "<h2>5. План действий · Табло 2026–2032</h2><p>" + esc(m.stage.title || m.plan.step || "н/д") + ". Взносы: ОФЗ " + esc(m.stage.ofz_pct != null ? m.stage.ofz_pct : "—") + "% / акции " + esc(m.stage.equity_pct != null ? m.stage.equity_pct : "—") + "%. Фокус: " + esc((m.stage.focus || []).join(", ") || "н/д") + ". " + esc(m.stage.rule || "") + "</p>"
      + "<p class=\"legal\">" + esc(legal()) + "</p></div></body></html>";
  }

  function socialPost() {
    const m = issueModel();
    const leaders = m.leaders.slice(0, 2);
    const bestBond = m.bonds[0];
    const focus = leaders.length
      ? leaders.map((row) => row.ticker + " " + row.label + (row.vcp && row.pivot ? ", pivot " + fmt(row.pivot) : "")).join("; ")
      : "лидеров Минервини на срезе нет";
    const bond = bestBond ? ((bestBond.shortname || bestBond.secid || "ОФЗ") + " · YTM " + fmt(bestBond.ytm) + "%") : "ОФЗ н/д";
    return [
      "📊 Итоги дня на рынке РФ · " + ruDate(asof()),
      "",
      "Главные цифры",
      "IMOEX " + fmt(m.kpi.imoex && m.kpi.imoex.value) + " (" + pct(m.kpi.imoex && m.kpi.imoex.day_pct) + ")",
      "RGBI " + fmt(m.kpi.rgbitr && m.kpi.rgbitr.value) + " (" + pct(m.kpi.rgbitr && m.kpi.rgbitr.day_pct) + ")",
      "КБД 10Y " + fmt(m.kpi.ofz10 && m.kpi.ofz10.value) + "%",
      "USD/RUB " + fmt(m.usd && m.usd.close),
      "Золото " + fmt(m.gold && m.gold.close),
      "",
      "Сигнал дня",
      "Композитный индекс: " + fmt(m.ci.value, 0) + "/100",
      "Квадрант Далио: " + (m.q.id || "н/д") + " · " + (m.q.title || ""),
      "Новостной NSI: " + ((pack().nsi && pack().nsi.nsi != null) ? pack().nsi.nsi : "н/д"),
      "",
      "Фокус дня",
      focus,
      "Лучшая ОФЗ: " + bond,
      "",
      "Не является ИИР (39-ФЗ)",
      "#инвестиции #мосбиржа #офз #акции #аналитика",
    ].join("\n");
  }

  function toast(text) {
    let node = document.getElementById("apToast");
    if (!node) {
      node = document.createElement("div");
      node.id = "apToast";
      document.body.appendChild(node);
    }
    node.textContent = text;
    node.classList.add("is-on");
    clearTimeout(toast._t);
    toast._t = setTimeout(() => node.classList.remove("is-on"), 2200);
  }

  function showPreview(text) {
    let box = document.getElementById("apPreview");
    if (!box) {
      box = document.createElement("div");
      box.id = "apPreview";
      box.innerHTML = "<div class=\"ap-preview-card\"><strong>Превью поста</strong><pre id=\"apPreviewText\"></pre><button type=\"button\" id=\"apPreviewClose\">Закрыть</button></div>";
      document.body.appendChild(box);
      box.addEventListener("click", (event) => {
        if (event.target.id === "apPreview" || event.target.id === "apPreviewClose") box.classList.remove("is-on");
      });
    }
    const pre = document.getElementById("apPreviewText");
    if (pre) pre.textContent = text;
    box.classList.add("is-on");
  }

  async function copyText(text) {
    try {
      if (navigator.clipboard && navigator.clipboard.writeText) {
        await navigator.clipboard.writeText(text);
        return true;
      }
    } catch (e) {}
    const area = document.createElement("textarea");
    area.value = text;
    document.body.appendChild(area);
    area.select();
    let ok = false;
    try { ok = document.execCommand("copy"); } catch (e) {}
    area.remove();
    return ok;
  }

  function openIssue() {
    const html = issueHtml();
    const win = window.open("", "_blank");
    if (!win) {
      toast("Окно печати заблокировано браузером");
      return;
    }
    win.document.open();
    win.document.write(html);
    win.document.close();
  }

  async function copyIssue() {
    const ok = await copyText(issueText());
    toast(ok ? "Текст выпуска скопирован" : "Не удалось скопировать текст");
  }

  async function copyPost() {
    const text = socialPost();
    const ok = await copyText(text);
    showPreview(text);
    toast(ok ? "Пост скопирован в буфер!" : "Не удалось скопировать пост");
  }

  function bind(id, fn) {
    const el = document.getElementById(id);
    if (el && !el.dataset.wired) {
      el.dataset.wired = "1";
      el.addEventListener("click", fn);
    }
  }

  function init() {
    bind("almanacPrintIssue", openIssue);
    bind("almanacCopyIssue", copyIssue);
    bind("almanacSocialPost", copyPost);
    bind("mhSocialPost", copyPost);
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();

  AP.issueText = issueText;
  AP.issueHtml = issueHtml;
  AP.socialPost = socialPost;
  AP.openIssue = openIssue;
  AP.copyPost = copyPost;
  global.AlmanacPublish = AP;
})(typeof window !== "undefined" ? window : global);
