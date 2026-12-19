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
  function siteMeta() {
    return global.SITE_META || {
      name: "Market Terminal · Millimeter Gann",
      shortName: "MARKET TERMINAL · MILLIMETER GANN",
      publication: "АЛЬМАНАХ",
      copyrightYear: 2026,
      contactLabel: "",
    };
  }
  function legalPack() {
    return global.SITE_LEGAL || {};
  }
  function legal() {
    return legalPack().iir || data().disclaimer || "Информация носит информационно-аналитический характер и не является индивидуальной инвестиционной рекомендацией (ИИР) в смысле ст. 6.1-1 Федерального закона от 22.04.1996 № 39-ФЗ «О рынке ценных бумаг».";
  }
  function legalFooterHtml() {
    const packLegal = legalPack();
    const meta = siteMeta();
    const bits = [legal(), packLegal.trademarks, packLegal.sources].filter(Boolean);
    bits.push("© " + (meta.copyrightYear || "") + " " + (meta.name || "") + (meta.contactLabel ? " · " + meta.contactLabel : ""));
    return bits.map((text) => "<p class=\"legal\">" + esc(text) + "</p>").join("");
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
    lines.push((siteMeta().name || "Инвестиционный Альманах") + " · Выпуск " + monthStamp());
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
    lines.push("Барометр по методике Ярдени: " + (((m.yd.verdict || {}).title) || "н/д") + ". " + (((m.yd.verdict || {}).text) || ""));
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
    lines.push(global.SiteMeta && SiteMeta.legalExport ? SiteMeta.legalExport() : legal());
    return lines.join("\n");
  }

  function issueHtml(coverUrl) {
    const m = issueModel();
    const news = m.news.map((ev) => "<li><strong>" + esc(ev.date || "") + "</strong> " + esc(ev.short_label || ev.ticker || "") + " — " + esc(ev.thesis || "") + "</li>").join("");
    const leaders = m.leaders.length
      ? m.leaders.map((row) => "<li><strong>" + esc(row.ticker) + "</strong> · " + esc(row.label) + (row.vcp && row.pivot ? " · pivot " + esc(fmt(row.pivot)) : "") + "</li>").join("")
      : "<li>Лидеров Минервини на текущем срезе нет.</li>";
    const season = ((m.season.favorites_next) || []).slice(0, 6).map((r) => "<li>" + esc(r.id || "") + " · " + esc(r.title || "") + " · Win " + esc(fmt(r.win, 0)) + "%</li>").join("") || "<li>н/д</li>";
    const bonds = m.bonds.map((b) => "<li>" + esc(b.shortname || b.secid || "") + " · YTM " + esc(fmt(b.ytm)) + "%</li>").join("") || "<li>н/д</li>";
    const divs = m.divs.map((d) => "<li>" + esc(d.ticker) + " · " + esc(fmt(d.div_yield_pct, 1)) + "%</li>").join("") || "<li>н/д</li>";
    const cover = coverUrl
      ? "<section class=\"cover-page\"><img src=\"" + coverUrl + "\" alt=\"Обложка выпуска\"></section>"
      : "";
    return "<!doctype html><html lang=\"ru\"><head><meta charset=\"utf-8\"><title>" + esc(siteMeta().name || "Альманах") + " · " + esc(monthStamp()) + "</title>"
      + "<style>@page{size:A4;margin:0} body{margin:0;background:#fff;color:#1c1915;font:15px/1.45 Georgia,serif} .cover-page{width:210mm;height:297mm;page-break-after:always;break-after:page;overflow:hidden} .cover-page img{display:block;width:210mm;height:297mm;object-fit:cover} .sheet{max-width:180mm;margin:0 auto;padding:16mm 14mm} h1{font-size:28px;margin:0 0 6px} h2{font-size:18px;margin:22px 0 8px;border-bottom:1px solid #b89856;padding-bottom:4px} .kicker{letter-spacing:.08em;text-transform:uppercase;font:12px/1.3 sans-serif;color:#5c4f38} .legal{font:12px/1.4 sans-serif;color:#5c4f38} .printbar{position:sticky;top:0;background:#fff;padding:8px 14mm} button{font:14px sans-serif;padding:6px 10px} @media print{.printbar{display:none}}</style></head><body>"
      + "<div class=\"printbar\"><button type=\"button\" onclick=\"window.print()\">🖨 Сохранить в PDF / Печать</button></div>"
      + cover
      + "<div class=\"sheet\">"
      + "<div class=\"kicker\">" + esc(siteMeta().name || "Инвестиционный Альманах") + " · Выпуск " + esc(monthStamp()) + "</div>"
      + "<h1>Сводка рынка РФ</h1><p>Дата среза: " + esc(asof() || "н/д") + "</p>"
      + legalFooterHtml()
      + "<h2>1. Итоги месяца</h2><p>IMOEX " + esc(fmt(m.kpi.imoex && m.kpi.imoex.value)) + " (" + esc(pct(m.kpi.imoex && m.kpi.imoex.day_pct)) + "), RGBI " + esc(fmt(m.kpi.rgbitr && m.kpi.rgbitr.value)) + ", КБД 10Y " + esc(fmt(m.kpi.ofz10 && m.kpi.ofz10.value)) + "%, RVI " + esc(fmt(m.kpi.rvi && m.kpi.rvi.value)) + ". USD/RUB " + esc(fmt(m.usd && m.usd.close)) + ", золото " + esc(fmt(m.gold && m.gold.close)) + ".</p><ul>" + news + "</ul>"
      + "<h2>2. Макро-диагностика</h2><p>Матрица Далио: квадрант " + esc(m.q.id || "н/д") + " · " + esc(m.q.title || "") + ". Приоритетные активы: " + esc((m.q.assets || []).join(", ") || "н/д") + ". Поворот ликвидности Дракенмиллера: " + esc(m.druck.label || "н/д") + ". Барометр по методике Ярдени: " + esc(((m.yd.verdict || {}).title) || "н/д") + ". Композитный индекс РФ: " + esc(fmt(m.ci.value, 1)) + "/100.</p>"
      + "<h2>3. Внутренняя структура рынка</h2><p>" + esc((m.bpi.verdict && (m.bpi.verdict.title || m.bpi.verdict.now_do)) || "Ширина BPI — на вкладке индексов.") + "</p><ul>" + leaders + "</ul>"
      + "<h2>4. Окно возможностей</h2><p>Сезонные фавориты следующего месяца</p><ul>" + season + "</ul><p>Лучшие ОФЗ</p><ul>" + bonds + "</ul><p>Дивидендные акции</p><ul>" + divs + "</ul>"
      + "<h2>5. План действий · Табло 2026–2032</h2><p>" + esc(m.stage.title || m.plan.step || "н/д") + ". Взносы: ОФЗ " + esc(m.stage.ofz_pct != null ? m.stage.ofz_pct : "—") + "% / акции " + esc(m.stage.equity_pct != null ? m.stage.equity_pct : "—") + "%. Фокус: " + esc((m.stage.focus || []).join(", ") || "н/д") + ". " + esc(m.stage.rule || "") + "</p>"
      + legalFooterHtml() + "</div></body></html>";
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
    const coverUrl = renderCoverCanvas(coverOptions({ format: "a4" })).toDataURL("image/png");
    const html = issueHtml(coverUrl);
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

  const COVER_FORMATS = {
    social: { w: 1080, h: 1350, label: "telegram" },
    a4: { w: 1240, h: 1754, label: "a4" },
  };
  const coverState = {
    format: "social",
    theme: "dark",
    title: "",
    subtitle: "",
    titleDirty: false,
    subtitleDirty: false,
  };

  function prevClose(ticker) {
    const bars = (((data().candles || {}).bars) || {})[ticker] || [];
    if (bars.length < 2) return null;
    const prev = num(bars[bars.length - 2].close);
    const last = num(bars[bars.length - 1].close);
    if (prev == null || last == null || !prev) return null;
    return { close: last, pct: (100 * (last - prev)) / prev, date: bars[bars.length - 1].time };
  }

  function shortBreadthStatus(title, bpi) {
    const raw = String(title || "");
    const head = raw.split("·")[0].trim();
    const band = raw.match(/\([^)]+\)/);
    if (head && band) return head + " " + band[0];
    if (head) return head;
    if (bpi == null) return "Ширина рынка: н/д";
    if (bpi < 30) return "Крайняя слабость (<30%)";
    if (bpi < 50) return "Медвежий контроль (<50%)";
    if (bpi < 70) return "Бычий перевес (>50%)";
    return "Сильная ширина (>70%)";
  }

  function breadthSnapshot() {
    const bp = data().bullishPercent || {};
    const market = bp.market || {};
    const bpi = num(market.bpi);
    const nsi = num((pack().nsi || {}).nsi);
    const allBonds = ((pack().table_c || {}).bonds) || [];
    const ofz = allBonds.filter((b) => String(b.bucket || "").toLowerCase() === "ofz" || String(b.shortname || "").indexOf("ОФЗ") === 0);
    const top = ofz.slice().sort((a, b) => (num(b.ytm) || -1) - (num(a.ytm) || -1))[0];
    const leader = (bp.sectors || []).slice().sort((a, b) => (num(b.bpi) || -1) - (num(a.bpi) || -1))[0];
    const status = shortBreadthStatus((market.regime_title || (bp.verdict || {}).title), bpi);
    const leaderText = leader && leader.title
      ? "Лидер сектора: " + leader.title + " " + fmt(leader.bpi, 0) + "%"
      : "Лидер сектора: н/д";
    return {
      line: "Бычий процент: " + (bpi == null ? "н/д" : fmt(bpi, 1) + "%")
        + " · Новостной NSI: " + (nsi == null ? "н/д" : String(Math.round(nsi)))
        + " · Топ ОФЗ: " + (top && num(top.ytm) != null ? fmt(top.ytm, 2) + "%" : "н/д"),
      caption: status + " · " + leaderText,
    };
  }

  function ofz10Change() {
    const hist = ((((data().macroRadar || {}).curve) || {}).history) || {};
    const dates = Object.keys(hist).sort();
    if (dates.length < 2) return null;
    const last = num((hist[dates[dates.length - 1]] || {}).t_10y);
    const prev = num((hist[dates[dates.length - 2]] || {}).t_10y);
    if (last == null || prev == null) return null;
    return { value: last, delta: last - prev, date: dates[dates.length - 1] };
  }

  function defaultCoverCopy() {
    const m = issueModel();
    const ci = m.ci || {};
    const title = "Инвестиционный Альманах · Выпуск " + (monthStamp() || "н/д");
    const bits = [];
    if (m.q && m.q.title) bits.push(m.q.title);
    if (ci.value != null) bits.push("композит " + fmt(ci.value, 0) + "/100");
    if (ci.regime_label) bits.push(ci.regime_label);
    let subtitle = bits.join(" · ");
    if (ci.action) subtitle += (subtitle ? ". " : "") + ci.action;
    if (!subtitle) subtitle = "Срез рынка РФ по матрице Далио и композитному индексу.";
    return { title: title, subtitle: subtitle };
  }

  function coverOptions(extra) {
    const defaults = defaultCoverCopy();
    if (!coverState.titleDirty) coverState.title = defaults.title;
    if (!coverState.subtitleDirty) coverState.subtitle = defaults.subtitle;
    return Object.assign({
      format: coverState.format,
      theme: coverState.theme,
      title: coverState.title,
      subtitle: coverState.subtitle,
    }, extra || {});
  }

  function themePaint(theme) {
    if (theme === "light") {
      return {
        bg: "#f4efe4",
        ink: "#1c1915",
        muted: "#5c4f38",
        gold: "#8a5a12",
        card: "#fffaf1",
        line: "#cbb98a",
        up: "#1b6b3a",
        down: "#a62626",
        bar: "#8a5a12",
        titleFont: "Georgia, 'Times New Roman', serif",
        bodyFont: "'Segoe UI', 'DejaVu Sans', sans-serif",
      };
    }
    return {
      bg: "#141210",
      ink: "#f3ead7",
      muted: "#cbbfa8",
      gold: "#d4b36a",
      card: "#1e1b16",
      line: "#3a3428",
      up: "#3dba7a",
      down: "#e07070",
      bar: "#3dba7a",
      titleFont: "Georgia, 'Times New Roman', serif",
      bodyFont: "'Segoe UI', 'DejaVu Sans', sans-serif",
    };
  }

  function wrapText(ctx, text, maxWidth, maxLines) {
    const words = String(text || "").split(/\s+/).filter(Boolean);
    const lines = [];
    let line = "";
    words.forEach((word) => {
      const next = line ? line + " " + word : word;
      if (ctx.measureText(next).width <= maxWidth) {
        line = next;
        return;
      }
      if (line) lines.push(line);
      line = word;
    });
    if (line) lines.push(line);
    if (lines.length <= maxLines) return lines;
    const kept = lines.slice(0, maxLines);
    let last = kept[maxLines - 1];
    while (last.length > 1 && ctx.measureText(last + "…").width > maxWidth) last = last.slice(0, -1);
    kept[maxLines - 1] = last.replace(/\s+$/, "") + "…";
    return kept;
  }

  function fitFont(ctx, text, maxWidth, start, min, weight, family) {
    let size = start;
    ctx.font = weight + " " + size + "px " + family;
    while (size > min && ctx.measureText(text).width > maxWidth) {
      size -= 1;
      ctx.font = weight + " " + size + "px " + family;
    }
    return size;
  }

  function roundRect(ctx, x, y, w, h, r) {
    const rad = Math.min(r, w / 2, h / 2);
    ctx.beginPath();
    ctx.moveTo(x + rad, y);
    ctx.arcTo(x + w, y, x + w, y + h, rad);
    ctx.arcTo(x + w, y + h, x, y + h, rad);
    ctx.arcTo(x, y + h, x, y, rad);
    ctx.arcTo(x, y, x + w, y, rad);
    ctx.closePath();
  }

  function drawCover(ctx, opt) {
    const fmtSpec = COVER_FORMATS[opt.format] || COVER_FORMATS.social;
    const W = fmtSpec.w;
    const H = fmtSpec.h;
    const t = themePaint(opt.theme);
    const m = issueModel();
    const pad = opt.format === "a4" ? 72 : 56;
    const inner = W - pad * 2;
    ctx.clearRect(0, 0, W, H);
    ctx.fillStyle = t.bg;
    ctx.fillRect(0, 0, W, H);
    ctx.fillStyle = t.gold;
    ctx.fillRect(0, 0, W, 10);
    ctx.fillRect(0, H - 10, W, 10);

    let y = pad + 8;
    ctx.fillStyle = t.gold;
    ctx.font = "700 22px " + t.bodyFont;
    const brand = siteMeta().shortName || "MARKET TERMINAL · MILLIMETER GANN";
    const brandSize = fitFont(ctx, brand, inner, 22, 16, "700", t.bodyFont);
    ctx.font = "700 " + brandSize + "px " + t.bodyFont;
    ctx.fillText(brand, pad, y);
    y += 32;
    ctx.fillStyle = t.muted;
    ctx.font = "600 20px " + t.bodyFont;
    const issueLine = (siteMeta().publication || "АЛЬМАНАХ") + " · Выпуск " + (monthStamp() || "н/д") + " · срез " + (ruDate(asof()) || "н/д");
    ctx.fillText(issueLine, pad, y);
    y += 28;
    ctx.strokeStyle = t.gold;
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.moveTo(pad, y);
    ctx.lineTo(W - pad, y);
    ctx.stroke();
    y += 54;

    const titleSize = fitFont(ctx, opt.title, inner, opt.format === "a4" ? 64 : 52, 32, "700", t.titleFont);
    ctx.fillStyle = t.ink;
    ctx.font = "700 " + titleSize + "px " + t.titleFont;
    const titleLines = wrapText(ctx, opt.title, inner, 3);
    titleLines.forEach((line) => {
      ctx.fillText(line, pad, y);
      y += titleSize + 10;
    });
    y += 8;
    ctx.fillStyle = t.muted;
    ctx.font = "400 26px " + t.bodyFont;
    wrapText(ctx, opt.subtitle, inner, 4).forEach((line) => {
      ctx.fillText(line, pad, y);
      y += 34;
    });
    y += 18;

    const usd = prevClose("USDRUBF");
    const gold = prevClose("GLDRUBF");
    const ofz = ofz10Change();
    const quotes = [
      { k: "IMOEX", v: fmt(m.kpi.imoex && m.kpi.imoex.value), ch: m.kpi.imoex && m.kpi.imoex.day_pct, kind: "pct" },
      { k: "КБД 10Y · ОФЗ", v: fmt(m.kpi.ofz10 && m.kpi.ofz10.value) + "%", ch: ofz ? ofz.delta : null, kind: "pp" },
      { k: "USD/RUB", v: fmt(usd && usd.close), ch: usd && usd.pct, kind: "pct" },
      { k: "Золото · GLDRUBF", v: fmt(gold && gold.close, 0), ch: gold && gold.pct, kind: "pct" },
    ];
    const gap = 16;
    const qw = (inner - gap) / 2;
    const qh = opt.format === "a4" ? 168 : 148;
    quotes.forEach((q, i) => {
      const col = i % 2;
      const row = Math.floor(i / 2);
      const x = pad + col * (qw + gap);
      const yy = y + row * (qh + gap);
      ctx.fillStyle = t.card;
      roundRect(ctx, x, yy, qw, qh, 16);
      ctx.fill();
      ctx.strokeStyle = t.line;
      ctx.lineWidth = 1.5;
      ctx.stroke();
      ctx.fillStyle = t.muted;
      ctx.font = "600 20px " + t.bodyFont;
      ctx.fillText(q.k, x + 22, yy + 36);
      ctx.fillStyle = t.ink;
      const valueSize = fitFont(ctx, q.v, qw - 44, 46, 28, "700", t.bodyFont);
      ctx.font = "700 " + valueSize + "px " + t.bodyFont;
      ctx.fillText(q.v, x + 22, yy + 92);
      const ch = num(q.ch);
      let chText = "н/д";
      if (ch != null) {
        const sign = ch > 0 ? "+" : "";
        chText = q.kind === "pp"
          ? sign + ch.toFixed(2).replace(".", ",") + " п.п."
          : sign + ch.toFixed(2).replace(".", ",") + "%";
      }
      ctx.fillStyle = ch == null ? t.muted : (ch > 0 ? t.up : (ch < 0 ? t.down : t.muted));
      ctx.font = "700 24px " + t.bodyFont;
      ctx.fillText(chText, x + 22, yy + 128);
    });
    y += qh * 2 + gap + 28;

    ctx.fillStyle = t.gold;
    ctx.font = "700 22px " + t.bodyFont;
    ctx.fillText("МАКРО-ПУЛЬС И ПЛАН", pad, y);
    y += 18;

    const ciVal = num(m.ci && m.ci.value);
    const plaques = [
      {
        k: "Авторский Композитный Индекс РФ",
        v: (ciVal == null ? "н/д" : fmt(ciVal, 0) + " / 100"),
        s: (m.ci && m.ci.regime_label) || "",
        bar: ciVal,
      },
      {
        k: "Режим Рэя Далио и Дракенмиллер",
        v: (m.q && m.q.title) || "н/д",
        s: String((m.druck && m.druck.label) || "Ликвидность: н/д").replace(/^Дракенмиллер:\s*/, ""),
      },
      {
        k: "Торговый план · Табло 2026–2032",
        v: ((m.stage && m.stage.title) || "н/д") + " · " + (m.stage && m.stage.ofz_pct != null ? m.stage.ofz_pct : "—") + "% ОФЗ / " + (m.stage && m.stage.equity_pct != null ? m.stage.equity_pct : "—") + "% Акции",
        s: "Фокус: " + (((m.stage && m.stage.focus) || []).join(", ") || "н/д"),
      },
      {
        k: "Ширина рынка, новости и ставки",
        v: breadthSnapshot().line,
        s: breadthSnapshot().caption,
        goldTitle: true,
      },
    ];
    const footY = H - pad + 8;
    const areaTop = y + (opt.format === "a4" ? 16 : 12);
    const areaBottom = footY - (opt.format === "a4" ? 42 : 34);
    const gapP = opt.format === "a4" ? 16 : 12;
    const ph = Math.max(108, (areaBottom - areaTop - gapP * (plaques.length - 1)) / plaques.length);
    plaques.forEach((p, idx) => {
      const cardY = areaTop + idx * (ph + gapP);
      ctx.fillStyle = t.card;
      roundRect(ctx, pad, cardY, inner, ph, 16);
      ctx.fill();
      ctx.strokeStyle = t.line;
      ctx.stroke();
      ctx.fillStyle = p.goldTitle ? t.gold : t.muted;
      ctx.font = "600 18px " + t.bodyFont;
      ctx.fillText(p.k, pad + 22, cardY + ph * 0.26);
      ctx.fillStyle = t.ink;
      const vSize = fitFont(ctx, p.v, inner - 44, opt.format === "a4" ? 34 : 30, 18, "700", t.bodyFont);
      ctx.font = "700 " + vSize + "px " + t.bodyFont;
      ctx.fillText(p.v, pad + 22, cardY + ph * 0.52);
      if (p.bar != null) {
        const bx = pad + 22;
        const by = cardY + ph * 0.64;
        const bw = inner - 44;
        ctx.fillStyle = t.line;
        roundRect(ctx, bx, by, bw, 12, 6);
        ctx.fill();
        const fill = Math.max(0, Math.min(100, p.bar)) / 100 * bw;
        ctx.fillStyle = p.bar < 35 ? t.down : (p.bar > 65 ? t.up : t.gold);
        roundRect(ctx, bx, by, Math.max(12, fill), 12, 6);
        ctx.fill();
        ctx.fillStyle = t.muted;
        ctx.font = "500 18px " + t.bodyFont;
        ctx.fillText(p.s, pad + 22, cardY + ph * 0.88);
      } else {
        ctx.fillStyle = t.muted;
        ctx.font = "500 20px " + t.bodyFont;
        wrapText(ctx, p.s, inner - 44, 2).forEach((line, lineIdx) => {
          ctx.fillText(line, pad + 22, cardY + ph * 0.78 + lineIdx * 24);
        });
      }
    });

    ctx.fillStyle = t.muted;
    ctx.font = "500 18px " + t.bodyFont;
    const foot = (legalPack().cover || "Информационно-аналитический материал · Не является ИИР, 39-ФЗ");
    const footSize = fitFont(ctx, foot, inner, 18, 14, "500", t.bodyFont);
    ctx.font = "500 " + footSize + "px " + t.bodyFont;
    ctx.fillText(foot, pad, H - pad + 8);
  }

  function renderCoverCanvas(opt) {
    const spec = COVER_FORMATS[opt.format] || COVER_FORMATS.social;
    const canvas = document.createElement("canvas");
    canvas.width = spec.w;
    canvas.height = spec.h;
    const ctx = canvas.getContext("2d");
    ctx.imageSmoothingEnabled = true;
    drawCover(ctx, opt);
    return canvas;
  }

  function paintCoverPreview() {
    const canvas = document.getElementById("apCoverCanvas");
    if (!canvas) return;
    const full = renderCoverCanvas(coverOptions());
    canvas.width = full.width;
    canvas.height = full.height;
    const ctx = canvas.getContext("2d");
    ctx.drawImage(full, 0, 0);
    canvas.dataset.format = coverState.format;
    canvas.dataset.theme = coverState.theme;
  }

  function syncCoverForm() {
    const title = document.getElementById("apCoverTitle");
    const subtitle = document.getElementById("apCoverSubtitle");
    coverOptions();
    if (title && document.activeElement !== title) title.value = coverState.title;
    if (subtitle && document.activeElement !== subtitle) subtitle.value = coverState.subtitle;
    document.querySelectorAll("#apCover input[name='apCoverFormat']").forEach((el) => {
      el.checked = el.value === coverState.format;
    });
    document.querySelectorAll("#apCover input[name='apCoverTheme']").forEach((el) => {
      el.checked = el.value === coverState.theme;
    });
  }

  function ensureCoverModal() {
    let box = document.getElementById("apCover");
    if (box) return box;
    box = document.createElement("div");
    box.id = "apCover";
    box.innerHTML = "<div class=\"ap-cover-card\" role=\"dialog\" aria-labelledby=\"apCoverHead\">"
      + "<h3 id=\"apCoverHead\">🎨 Генератор обложки / инфографики</h3>"
      + "<div class=\"ap-cover-grid\"><div class=\"ap-cover-controls\">"
      + "<fieldset><legend>Формат</legend>"
      + "<label><input type=\"radio\" name=\"apCoverFormat\" value=\"social\"> 📱 Пост Telegram / VK (1080 × 1350)</label>"
      + "<label><input type=\"radio\" name=\"apCoverFormat\" value=\"a4\"> 📰 Обложка Альманаха А4 (1240 × 1754)</label>"
      + "</fieldset>"
      + "<fieldset><legend>Тема</legend>"
      + "<label><input type=\"radio\" name=\"apCoverTheme\" value=\"dark\"> 🌙 Тёмный терминал</label>"
      + "<label><input type=\"radio\" name=\"apCoverTheme\" value=\"light\"> 📜 Журнальный светлый</label>"
      + "</fieldset>"
      + "<label>Заголовок<input type=\"text\" id=\"apCoverTitle\"></label>"
      + "<label>Подзаголовок<textarea id=\"apCoverSubtitle\" rows=\"3\"></textarea></label>"
      + "<div class=\"ap-cover-actions\">"
      + "<button type=\"button\" id=\"apCoverDownload\">⬇ Скачать обложку (PNG)</button>"
      + "<button type=\"button\" id=\"apCoverClose\">Закрыть</button>"
      + "</div></div>"
      + "<div class=\"ap-cover-preview\"><canvas id=\"apCoverCanvas\" width=\"1080\" height=\"1350\"></canvas></div>"
      + "</div></div>";
    document.body.appendChild(box);
    box.addEventListener("click", (event) => {
      if (event.target === box || event.target.id === "apCoverClose") box.classList.remove("is-on");
    });
    box.addEventListener("change", (event) => {
      const el = event.target;
      if (el.name === "apCoverFormat") coverState.format = el.value;
      if (el.name === "apCoverTheme") coverState.theme = el.value;
      paintCoverPreview();
    });
    const title = box.querySelector("#apCoverTitle");
    const subtitle = box.querySelector("#apCoverSubtitle");
    title.addEventListener("input", () => {
      coverState.title = title.value;
      coverState.titleDirty = true;
      paintCoverPreview();
    });
    subtitle.addEventListener("input", () => {
      coverState.subtitle = subtitle.value;
      coverState.subtitleDirty = true;
      paintCoverPreview();
    });
    box.querySelector("#apCoverDownload").addEventListener("click", downloadCover);
    return box;
  }

  function openCoverGenerator() {
    const box = ensureCoverModal();
    syncCoverForm();
    paintCoverPreview();
    box.classList.add("is-on");
  }

  function downloadCover() {
    const opt = coverOptions();
    const canvas = renderCoverCanvas(opt);
    const spec = COVER_FORMATS[opt.format] || COVER_FORMATS.social;
    const name = "almanac-cover-" + (monthStamp() || "issue") + "-" + spec.label + "-" + opt.theme + ".png";
    canvas.toBlob((blob) => {
      if (!blob) {
        toast("Не удалось собрать PNG");
        return;
      }
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = name;
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 1500);
      toast("Обложка сохранена");
    }, "image/png");
  }

  function init() {
    bind("almanacPrintIssue", openIssue);
    bind("almanacCopyIssue", copyIssue);
    bind("almanacSocialPost", copyPost);
    bind("mhSocialPost", copyPost);
    bind("almanacCoverGen", openCoverGenerator);
    bind("mhCoverGen", openCoverGenerator);
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();

  AP.issueText = issueText;
  AP.issueHtml = issueHtml;
  AP.socialPost = socialPost;
  AP.openIssue = openIssue;
  AP.copyPost = copyPost;
  AP.renderCoverCanvas = renderCoverCanvas;
  AP.coverOptions = coverOptions;
  AP.openCoverGenerator = openCoverGenerator;
  global.AlmanacPublish = AP;
})(typeof window !== "undefined" ? window : global);
