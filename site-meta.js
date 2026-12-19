/* Единая конфигурация бренда и юридические тексты публичного сайта */
(function (global) {
  "use strict";

  const SITE_META = {
    name: "Market Terminal · Millimeter Gann",
    shortName: "MARKET TERMINAL · MILLIMETER GANN",
    subtitle: "Справочно-образовательный срез рынка РФ: индексы, ОФЗ, акции и альманах на одной миллиметровке.",
    publication: "АЛЬМАНАХ",
    channelNick: "Market Terminal",
    channelUrl: "https://alexeigudkov2018-jpg.github.io/bond-purchase-agent/",
    copyrightYear: 2026,
    contact: "https://github.com/alexeigudkov2018-jpg/bond-purchase-agent",
    contactLabel: "GitHub · bond-purchase-agent",
  };

  const LEGAL = {
    iir: "Информация, графики и расчёты носят исключительно справочно-образовательный характер и не являются индивидуальной инвестиционной рекомендацией (ИИР) в смысле ст. 6.1-1 Федерального закона от 22.04.1996 № 39-ФЗ «О рынке ценных бумаг». Все инвестиционные решения принимаются пользователем самостоятельно на свой риск.",
    trademarks: "Упоминаемые в материалах имена авторов и названия методик/индикаторов (Gann, Wyckoff, Elliott, Williams, Dalio, Yardeni, Boroden, Plummer, Kennedy, Ehlers, Minervini и др.) используются исключительно в информационных и образовательных целях для обозначения применяемых математических моделей; все права на соответствующие имена и зарегистрированные товарные знаки принадлежат их законным правообладателям.",
    sources: "Источники данных: открытые данные Московской биржи (moex.com) и Банка России (cbr.ru). Котировки, кривые и статистика приводятся в справочно-образовательных целях и могут запаздывать относительно биржевого потока.",
    cover: "Информационно-аналитический материал · Не является ИИР, 39-ФЗ",
  };

  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, (ch) => ({
      "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
    }[ch]));
  }

  function link(href, label) {
    if (!href) return esc(label || "");
    return "<a href=\"" + esc(href) + "\" target=\"_blank\" rel=\"noopener noreferrer\">" + esc(label || href) + "</a>";
  }

  function pages() {
    const year = SITE_META.copyrightYear;
    const name = SITE_META.name;
    return {
      terms: {
        title: "Пользовательское соглашение",
        html: "<p>Настоящее соглашение определяет условия использования сайта «" + esc(name) + "».</p>"
          + "<p>Сайт публикует справочно-образовательные обзоры, графики и расчёты по открытым рыночным данным. Материалы не являются индивидуальной инвестиционной рекомендацией, офертой, поручением брокеру или предложением купить либо продать финансовые инструменты.</p>"
          + "<p>" + esc(LEGAL.iir) + "</p>"
          + "<p>Пользователь самостоятельно оценивает применимость материалов, проверяет исходные данные и несёт риск любых решений, принятых на их основе. Администрация сайта не оказывает брокерских, депозитарных или консультационных услуг и не принимает распоряжения по счетам.</p>"
          + "<p>Открытые данные Московской биржи и Банка России могут отображаться с задержкой, пропусками или последующими уточнениями. Расчётные индикаторы являются авторской интерпретацией математических моделей и не гарантируют результат.</p>"
          + "<p>Продолжая пользоваться сайтом, пользователь подтверждает, что ознакомился с этим соглашением, политикой конфиденциальности и отказом от ИИР.</p>",
      },
      privacy: {
        title: "Политика конфиденциальности",
        html: "<p>Сайт «" + esc(name) + "» — статическая аналитическая витрина. Для просмотра материалов регистрация и учётная запись не требуются.</p>"
          + "<p>Сайт не запрашивает паспортные данные, брокерские реквизиты и платёжную информацию и не продаёт персональные данные третьим лицам.</p>"
          + "<p>В браузере могут сохраняться только локальные настройки интерфейса, например выбранная тема оформления. Эти записи остаются на устройстве пользователя и не отправляются на сервер сайта.</p>"
          + "<p>Хостинг GitHub Pages может вести технические журналы запросов в объёме, необходимом для работы и защиты сервиса. Такие журналы обрабатываются по правилам площадки размещения.</p>"
          + "<p>По вопросам обработки данных можно обратиться через " + link(SITE_META.contact, SITE_META.contactLabel) + ".</p>",
      },
      about: {
        title: "О проекте / Редакция",
        html: "<p>«" + esc(name) + "» — редакционный аналитический терминал о рынке РФ. Редакция собирает открытые ряды Московской биржи и Банка России и показывает их вместе с учебными моделями режимов, ширины рынка и структуры портфеля.</p>"
          + "<p>Цель проекта — дать читателю прозрачный срез данных и понятный язык описания рыночного режима. Публикации альманаха, карточки для соцсетей и расчёты терминала готовятся как справочно-образовательный материал.</p>"
          + "<p>" + esc(LEGAL.trademarks) + "</p>"
          + "<p>Канал: " + link(SITE_META.channelUrl, SITE_META.channelNick) + ". Связь: " + link(SITE_META.contact, SITE_META.contactLabel) + ".</p>"
          + "<p>© " + esc(year) + " " + esc(name) + ".</p>",
      },
    };
  }

  function legalExport() {
    return [
      LEGAL.iir,
      LEGAL.trademarks,
      LEGAL.sources,
      "© " + SITE_META.copyrightYear + " " + SITE_META.name + " · " + SITE_META.contactLabel,
    ].join("\n\n");
  }

  function paintHeader() {
    const h1 = document.querySelector("header.app h1");
    const note = document.querySelector("header.app p.note");
    if (h1) h1.textContent = SITE_META.name;
    if (note) note.textContent = SITE_META.subtitle;
    if (document.title) document.title = SITE_META.shortName;
  }

  function ensureModal() {
    let box = document.getElementById("siteLegalModal");
    if (box) return box;
    box = document.createElement("div");
    box.id = "siteLegalModal";
    box.innerHTML = "<div class=\"site-legal-card\" role=\"dialog\" aria-modal=\"true\" aria-labelledby=\"siteLegalTitle\">"
      + "<h3 id=\"siteLegalTitle\"></h3><div id=\"siteLegalBody\"></div>"
      + "<button type=\"button\" id=\"siteLegalClose\">Закрыть</button></div>";
    document.body.appendChild(box);
    box.addEventListener("click", (event) => {
      if (event.target === box || event.target.id === "siteLegalClose") box.classList.remove("is-on");
    });
    document.addEventListener("keydown", (event) => {
      if (event.key === "Escape") box.classList.remove("is-on");
    });
    return box;
  }

  function openPage(key) {
    const page = pages()[key];
    if (!page) return;
    const box = ensureModal();
    const title = document.getElementById("siteLegalTitle");
    const body = document.getElementById("siteLegalBody");
    if (title) title.textContent = page.title;
    if (body) body.innerHTML = page.html;
    box.classList.add("is-on");
  }

  function paintFooter() {
    const foot = document.getElementById("foot");
    if (!foot) return;
    foot.innerHTML = "<div class=\"site-disclaimer\" id=\"siteDisclaimer\">"
      + "<div class=\"site-disclaimer-k\">Важное уведомление</div>"
      + "<p>" + esc(LEGAL.iir) + "</p>"
      + "<p>" + esc(LEGAL.trademarks) + "</p>"
      + "<p>" + esc(LEGAL.sources) + "</p>"
      + "</div>"
      + "<div class=\"site-legal-bar\">"
      + "<span>© " + esc(SITE_META.copyrightYear) + " " + esc(SITE_META.name) + "</span>"
      + "<span>" + link(SITE_META.channelUrl, SITE_META.channelNick) + "</span>"
      + "<span>" + link(SITE_META.contact, SITE_META.contactLabel) + "</span>"
      + "<button type=\"button\" data-legal=\"terms\">Пользовательское соглашение</button>"
      + "<button type=\"button\" data-legal=\"privacy\">Политика конфиденциальности</button>"
      + "<button type=\"button\" data-legal=\"about\">О проекте / Редакция</button>"
      + "</div>";
    foot.querySelectorAll("[data-legal]").forEach((btn) => {
      btn.addEventListener("click", () => openPage(btn.getAttribute("data-legal")));
    });
  }

  function paint() {
    paintHeader();
    paintFooter();
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", paint);
  else paint();

  global.SITE_META = SITE_META;
  global.SITE_LEGAL = LEGAL;
  global.SiteMeta = {
    meta: SITE_META,
    legal: LEGAL,
    paint: paint,
    openPage: openPage,
    legalExport: legalExport,
  };
})(typeof window !== "undefined" ? window : global);
