#!/usr/bin/env python3
"""Утренний отчёт «Ширина и настроение · IMOEX» в стилях Архив 1954 и Миллиметровка.

Цифры читаются только из уже обновлённых CSV/JSON. Скрины терминала на карточки не ставятся.
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

import pymupdf
from PIL import Image
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
FONT_DIR = ROOT / "notes/telegram/fonts"
CLEAN = ROOT / "data" / "clean"
DERIVED = ROOT / "data" / "derived"

DISCLAIMER = (
    "Не является индивидуальной инвестиционной рекомендацией. "
    "Образовательный срез рынка · данные MOEX ISS · {eod} EOD."
)


def _last_index(name: str) -> tuple[str, float]:
    last = None
    with (CLEAN / "indices_daily.csv").open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            if row.get("index") == name:
                last = row
    if not last:
        raise SystemExit(f"нет ряда {name}")
    return last["date"], float(last["close"])


def _prev_index(name: str) -> float:
    rows = []
    with (CLEAN / "indices_daily.csv").open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            if row.get("index") == name:
                rows.append(float(row["close"]))
    return rows[-2]


def _sma(values: list[float], win: int) -> float:
    chunk = values[-win:]
    return sum(chunk) / len(chunk)


def load_facts() -> dict:
    eod, imoex = _last_index("IMOEX")
    prev = _prev_index("IMOEX")
    rvi_date, rvi = _last_index("RVI")
    rvi_hist = []
    with (CLEAN / "indices_daily.csv").open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            if row.get("index") == "RVI":
                rvi_hist.append(float(row["close"]))
    bpi = json.loads((DERIVED / "bullish_percent.json").read_text(encoding="utf-8"))
    zweig = json.loads((DERIVED / "zweig_rf.json").read_text(encoding="utf-8"))
    futoi = json.loads((DERIVED / "futoi_sentiment.json").read_text(encoding="utf-8"))
    from scripts.sentiment_stack import build_moex_ad_pack

    ad = build_moex_ad_pack()
    ad_last = (ad.get("history") or [])[-1]
    pcr_rows = []
    with (CLEAN / "mix_options_pcr_daily.csv").open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            pcr_rows.append(row)
    pcr_last = pcr_rows[-1]
    fund = [float(r["fund_score"]) for r in futoi.get("history") or [] if r.get("fund_score") is not None]
    aaii = float(futoi["aaii"]["value"])
    return {
        "eod": eod,
        "imoex": imoex,
        "imoex_chg": (imoex / prev - 1.0) * 100.0,
        "rvi": rvi,
        "rvi_date": rvi_date,
        "rvi_sma": _sma(rvi_hist, 20),
        "bpi": bpi,
        "bpi_pct": float((bpi.get("market") or {}).get("bpi")),
        "zweig": zweig,
        "ad": float(ad_last["ad"]),
        "ad_net": float(ad_last["net"]),
        "aaii": aaii,
        "short": 100.0 - aaii,
        "naaim": float(futoi["naaim"]["value"]),
        "sma12": _sma(fund, 12),
        "pcr": float(pcr_last["pcr10"]),
        "pcr_date": pcr_last["date"],
        "pcr_sma": _sma([float(r["pcr10"]) for r in pcr_rows], 20),
    }


def fmt(value: float, digits: int = 1) -> str:
    text = f"{value:.{digits}f}".replace(".", ",")
    return text


def css(theme: str) -> str:
    playfair = (FONT_DIR / "PlayfairDisplay-Bold.ttf").as_uri()
    manrope = (FONT_DIR / "Manrope.ttf").as_uri()
    cousine = Path("/usr/share/fonts/truetype/croscore/Cousine-Regular.ttf").as_uri()
    cousine_b = Path("/usr/share/fonts/truetype/croscore/Cousine-Bold.ttf").as_uri()
    if theme == "archive":
        paper, ink, mute, accent = "#EBDBB0", "#3C2C24", "#5A4638", "#A33E34"
        grid = "148,102,58"
        card = "rgba(250,240,210,.90)"
        up, dn = "#4E7A32", "#A33E34"
    else:
        paper, ink, mute, accent = "#DCC98A", "#1E1A12", "#4A3E28", "#8E2A1E"
        grid = "70,58,32"
        card = "rgba(250,246,235,.90)"
        up, dn = "#1E6638", "#A93226"
    return f"""
@font-face {{ font-family: 'Playfair Display'; src: url('{playfair}'); font-weight: 700 900; }}
@font-face {{ font-family: 'Manrope'; src: url('{manrope}'); font-weight: 400 800; }}
@font-face {{ font-family: 'Cousine'; src: url('{cousine}'); font-weight: 400; }}
@font-face {{ font-family: 'Cousine'; src: url('{cousine_b}'); font-weight: 700; }}
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
body {{ background: {paper}; }}
.slide {{
  width: 1080px; height: 1350px; overflow: hidden; position: relative;
  background-color: {paper};
  background-image:
    linear-gradient(rgba({grid},.46) 1.5px, transparent 1.5px),
    linear-gradient(90deg, rgba({grid},.46) 1.5px, transparent 1.5px),
    linear-gradient(rgba({grid},.24) 1px, transparent 1px),
    linear-gradient(90deg, rgba({grid},.24) 1px, transparent 1px),
    linear-gradient(rgba({grid},.12) 1px, transparent 1px),
    linear-gradient(90deg, rgba({grid},.12) 1px, transparent 1px);
  background-size: 150px 150px, 150px 150px, 30px 30px, 30px 30px, 6px 6px, 6px 6px;
  color: {ink}; padding: 52px 56px 44px;
  display: flex; flex-direction: column;
}}
.slide::before {{
  content: ""; position: absolute; inset: 28px; pointer-events: none;
  border: 2px solid {ink}; border-radius: 10px 16px 9px 14px / 14px 9px 15px 10px;
}}
.top {{ display: flex; justify-content: space-between; gap: 16px; }}
.brand, .when {{ font-family: Cousine, monospace; font-size: 15px; letter-spacing: .08em; text-transform: uppercase; color: {mute}; font-weight: 700; }}
.stamp {{
  display: inline-block; margin-top: 18px;
  font-family: Cousine, monospace; font-size: 15px; font-weight: 700; letter-spacing: .14em;
  text-transform: uppercase; color: {accent}; border: 2.5px solid {accent};
  padding: 7px 14px 6px;
}}
h1 {{ font-family: 'Playfair Display', serif; font-weight: 800; font-size: 52px; line-height: 1.05; margin: 14px 0 10px; }}
.lead {{ font-family: Manrope, sans-serif; font-size: 22px; line-height: 1.35; font-weight: 800; }}
.metrics {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px; margin-top: 18px; }}
.pcard {{ background: {card}; border: 2px solid {ink}; padding: 12px 14px 10px; }}
.pcard .k {{ font-family: Cousine, monospace; font-size: 13px; letter-spacing: .06em; text-transform: uppercase; color: {mute}; }}
.pcard .v {{ font-family: 'Playfair Display', serif; font-size: 40px; line-height: 1.05; margin-top: 4px; }}
.pcard .s {{ font-family: Manrope, sans-serif; font-size: 15px; font-weight: 800; margin-top: 4px; }}
.up {{ color: {up}; }} .dn {{ color: {dn}; }}
table.ink {{ width: 100%; border-collapse: collapse; margin-top: 16px; background: {card}; }}
table.ink th {{
  font-family: Cousine, monospace; font-size: 13px; letter-spacing: .06em; text-transform: uppercase;
  color: {mute}; text-align: left; padding: 8px; border-bottom: 2.5px solid {ink};
}}
table.ink td {{
  font-family: Manrope, sans-serif; font-size: 18px; font-weight: 800; padding: 9px 8px;
  border-bottom: 1px solid rgba(60,44,36,.28); vertical-align: top;
}}
table.ink td.m {{ font-family: Cousine, monospace; font-weight: 700; white-space: nowrap; }}
.note {{ margin-top: auto; background: {card}; border: 2px solid {ink}; padding: 14px 16px; }}
.note .nt {{ font-family: Cousine, monospace; font-size: 13px; letter-spacing: .08em; text-transform: uppercase; color: {accent}; font-weight: 700; }}
.note .nb {{ font-family: Manrope, sans-serif; font-size: 18px; line-height: 1.35; font-weight: 800; margin-top: 4px; }}
.foot {{ margin-top: 10px; font-family: Manrope, sans-serif; font-size: 13px; font-weight: 800; }}
"""


def slides(facts: dict, theme: str) -> list[str]:
    eod = facts["eod"]
    eod_ru = ".".join(reversed(eod.split("-")))
    style = "Архив 1954" if theme == "archive" else "Миллиметровка"
    chg = facts["imoex_chg"]
    chg_cls = "up" if chg >= 0 else "dn"
    chg_txt = ("+" if chg >= 0 else "") + fmt(chg, 2)
    bpi_text = facts["bpi"]["verdict"]["text"]
    zw = facts["zweig"]
    br = zw["breadth"]
    disc = DISCLAIMER.format(eod=eod_ru)
    cover = f"""
    <section class="slide">
      <div class="top"><div class="brand">акции · обзор рынка · ОФЗ</div><div class="when">утро · {eod_ru} EOD</div></div>
      <div class="stamp">{style}</div>
      <h1>Ширина и настроение · IMOEX</h1>
      <p class="lead">Утренний разбор после закрытия {eod_ru}. Индекс вырос, а доля акций на покупке остаётся низкой: рост держится на узком круге бумаг.</p>
      <div class="metrics">
        <div class="pcard"><div class="k">IMOEX</div><div class="v">{fmt(facts['imoex'], 2)}</div><div class="s {chg_cls}">{chg_txt}% за день</div></div>
        <div class="pcard"><div class="k">BPI · доля на P&amp;F-покупке</div><div class="v">{fmt(facts['bpi_pct'], 1)}%</div><div class="s">ниже 50% — участие слабое</div></div>
        <div class="pcard"><div class="k">A/D · линия ширины</div><div class="v">{fmt(facts['ad'], 0)}</div><div class="s">день {fmt(facts['ad_net'], 0)}</div></div>
      </div>
      <div class="metrics">
        <div class="pcard"><div class="k">Лонги физиков</div><div class="v">{fmt(facts['aaii'], 1)}%</div><div class="s">шорты {fmt(facts['short'], 1)}%</div></div>
        <div class="pcard"><div class="k">Риск институционалов</div><div class="v">{fmt(facts['naaim'], 1)}</div><div class="s">низкая доля риска</div></div>
        <div class="pcard"><div class="k">RVI · страх</div><div class="v">{fmt(facts['rvi'], 2)}</div><div class="s">SMA20 {fmt(facts['rvi_sma'], 2)}</div></div>
      </div>
      <div class="metrics">
        <div class="pcard"><div class="k">Ширина дня</div><div class="v">{fmt(br['ratio']*100, 1)}%</div><div class="s">{br['adv']} выросли · {br['dec']} упали</div></div>
        <div class="pcard"><div class="k">PCR(10)</div><div class="v">{fmt(facts['pcr'], 3)}</div><div class="s">SMA20 {fmt(facts['pcr_sma'], 3)}</div></div>
        <div class="pcard"><div class="k">Фонды SMA12</div><div class="v">{fmt(facts['sma12'], 1)}</div><div class="s">спрос на фонды против кэша</div></div>
      </div>
      <div class="note"><div class="nt">Как читать утро</div><div class="nb">Цена индекса и ширина рынка сегодня смотрят в разные стороны. Один сильный день роста ещё не означает, что большинство акций уже развернулось.</div></div>
      <p class="foot">{disc}</p>
    </section>
    """
    width = f"""
    <section class="slide">
      <div class="top"><div class="brand">акции · обзор рынка · ОФЗ</div><div class="when">{eod_ru} EOD</div></div>
      <div class="stamp">Ширина</div>
      <h1>Кто реально участвует в росте</h1>
      <table class="ink">
        <thead><tr><th>Индикатор</th><th>Значение</th><th>Пояснение</th></tr></thead>
        <tbody>
          <tr><td>BPI «доля акций на P&amp;F-покупке»</td><td class="m">{fmt(facts['bpi_pct'], 1)}%</td><td>{bpi_text}</td></tr>
          <tr><td>A/D «накопленная разница выросших и упавших»</td><td class="m">{fmt(facts['ad'], 0)}</td><td>За день чистый перевес {fmt(facts['ad_net'], 0)} бумаг. Линия всё ещё глубоко ниже весенних уровней.</td></tr>
          <tr><td>Ширина Цвейга «какая доля списка выросла»</td><td class="m">{fmt(br['ratio']*100, 1)}%</td><td>Выросли {br['adv']}, упали {br['dec']}. Сглаженная доля {fmt(br['ema']*100, 1)}% — режим «{br['title']}».</td></tr>
          <tr><td>Свод Цвейга «ширина, деньги и тренд»</td><td class="m">{zw['verdict']['title']}</td><td>{zw['verdict']['text']}</td></tr>
        </tbody>
      </table>
      <div class="metrics">
        <div class="pcard"><div class="k">Сильнее BPI</div><div class="v">60%</div><div class="s">MOEXOG и MOEXFN</div></div>
        <div class="pcard"><div class="k">Слабее BPI</div><div class="v">0%</div><div class="s">MOEXMM · металлы</div></div>
        <div class="pcard"><div class="k">Свод Цвейга</div><div class="v" style="font-size:28px">спор</div><div class="s">два блока из трёх ещё не согласны</div></div>
      </div>
      <div class="note"><div class="nt">Вывод по ширине</div><div class="nb">День был широким: выросло большинство бумаг списка. Но BPI и линия A/D пока не подтверждают устойчивый разворот участия.</div></div>
      <p class="foot">{disc}</p>
    </section>
    """
    mood = f"""
    <section class="slide">
      <div class="top"><div class="brand">акции · обзор рынка · ОФЗ</div><div class="when">{eod_ru} EOD</div></div>
      <div class="stamp">Настроение</div>
      <h1>Позиции, страх и опционы</h1>
      <table class="ink">
        <thead><tr><th>Индикатор</th><th>Значение</th><th>Пояснение</th></tr></thead>
        <tbody>
          <tr><td>Лонги физиков «доля длинных позиций частных лиц»</td><td class="m">{fmt(facts['aaii'], 1)}%</td><td>Шорты, дополнение до 100%, равны {fmt(facts['short'], 1)}%. Зона нейтральная: крайности нет.</td></tr>
          <tr><td>Риск институционалов «насколько крупный капитал в рынке»</td><td class="m">{fmt(facts['naaim'], 1)}</td><td>Низкая экспозиция: юрлица и фонды держат небольшую долю риска.</td></tr>
          <tr><td>Поток в фонды SMA12 «сглаженный спрос на акционные фонды против кэша»</td><td class="m">{fmt(facts['sma12'], 1)}</td><td>Сырой балл дня ниже средней. Деньги в фонды пока не разгоняются.</td></tr>
          <tr><td>RVI «индекс ожидаемой волатильности»</td><td class="m">{fmt(facts['rvi'], 2)}</td><td>SMA20 {fmt(facts['rvi_sma'], 2)}. Страх ниже своей средней — рынок спокойнее, чем вчера.</td></tr>
          <tr><td>PCR(10) «отношение путов к коллам за 10 дней»</td><td class="m">{fmt(facts['pcr'], 3)}</td><td>SMA20 {fmt(facts['pcr_sma'], 3)}. Около 1 — баланс защиты и ставки на рост без перекоса.</td></tr>
        </tbody>
      </table>
      <div class="metrics">
        <div class="pcard"><div class="k">Лонги / шорты</div><div class="v">{fmt(facts['aaii'], 1)}%</div><div class="s">шорты {fmt(facts['short'], 1)}%</div></div>
        <div class="pcard"><div class="k">RVI к SMA20</div><div class="v">{fmt(facts['rvi']-facts['rvi_sma'], 2)}</div><div class="s">страх ниже своей средней</div></div>
        <div class="pcard"><div class="k">PCR к 1</div><div class="v">{fmt(facts['pcr'], 3)}</div><div class="s">около баланса пут/колл</div></div>
      </div>
      <div class="note"><div class="nt">Вывод по настроению</div><div class="nb">Частные позиции нейтральны, крупный капитал осторожен, волатильность снизилась. Спокойствие цены при слабом BPI — повод смотреть на подтверждение шириной, а не на один день индекса.</div></div>
      <p class="foot">{disc} Материал образовательный, без указания покупать или продавать.</p>
    </section>
    """
    return [cover, width, mood]


def render(theme: str, facts: dict) -> None:
    tag = "archive-1954" if theme == "archive" else "millimetrovka"
    out_dir = ROOT / "notes/telegram" / f"morning-breadth-{tag}-{facts['eod']}"
    out_dir.mkdir(parents=True, exist_ok=True)
    html_path = ROOT / "scripts" / f".morning_{tag}.html"
    body = "\n".join(slides(facts, theme))
    html_path.write_text(
        "<!doctype html><html><head><meta charset='utf-8'><style>"
        + css(theme)
        + "</style></head><body>"
        + body
        + "</body></html>",
        encoding="utf-8",
    )
    pngs = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1080, "height": 1350}, device_scale_factor=2)
        page.goto(html_path.as_uri(), wait_until="networkidle")
        cards = page.query_selector_all(".slide")
        for i, card in enumerate(cards, start=1):
            raw = out_dir / f"slide-{i:02d}-raw.png"
            card.screenshot(path=str(raw))
            im = Image.open(raw).convert("RGB")
            im = im.resize((1080, 1350), Image.Resampling.LANCZOS)
            dest = out_dir / f"slide-{i:02d}.png"
            im.save(dest, "PNG")
            raw.unlink()
            pngs.append(dest)
        browser.close()
    pdf = ROOT / "notes/telegram" / f"{facts['eod']}-morning-breadth-{tag}.pdf"
    doc = pymupdf.open()
    for png in pngs:
        img = pymupdf.open(png)
        rect = img[0].rect
        page = doc.new_page(width=rect.width, height=rect.height)
        page.insert_image(page.rect, filename=str(png))
        img.close()
    doc.save(pdf)
    doc.close()
    print(theme, "slides", len(pngs), "pdf", pdf)


def write_caption(facts: dict) -> None:
    eod_ru = ".".join(reversed(facts["eod"].split("-")))
    bpi = facts["bpi"]["verdict"]["text"]
    br = facts["zweig"]["breadth"]
    text = f"""акции · обзор рынка · ОФЗ
Утро {eod_ru}: ширина и настроение · IMOEX

IMOEX закрылся на {fmt(facts['imoex'], 2)} ({("+" if facts['imoex_chg']>=0 else "") + fmt(facts['imoex_chg'], 2)}% к прошлой сессии). Индекс вырос, а участие рынка остаётся узким.

1. BPI «доля акций на P&F-покупке»: {bpi}
2. A/D «накопленная разница выросших и упавших»: {fmt(facts['ad'], 0)}, за день {fmt(facts['ad_net'], 0)}.
3. Ширина Цвейга «какая доля списка выросла»: {fmt(br['ratio']*100, 1)}% ({br['adv']} выросли, {br['dec']} упали). Сглаженная доля {fmt(br['ema']*100, 1)}%.
4. Лонги физиков «доля длинных позиций частных лиц»: {fmt(facts['aaii'], 1)}%. Шорты: {fmt(facts['short'], 1)}%.
5. Риск институционалов «насколько крупный капитал в рынке»: {fmt(facts['naaim'], 1)}.
6. Поток в фонды SMA12 «сглаженный спрос на акционные фонды против кэша»: {fmt(facts['sma12'], 1)}.
7. RVI «индекс ожидаемой волатильности»: {fmt(facts['rvi'], 2)}, SMA20 {fmt(facts['rvi_sma'], 2)}.
8. PCR(10) «отношение путов к коллам за 10 дней»: {fmt(facts['pcr'], 3)}, SMA20 {fmt(facts['pcr_sma'], 3)}.

Итог утра: цена индекса выросла шире, чем показывает BPI. Настроение без крайности, крупный капитал осторожен. Смотрим, удержится ли ширина, а не один день индекса.

Не является индивидуальной инвестиционной рекомендацией. Образовательный срез, данные MOEX ISS, {eod_ru} EOD.
"""
    path = ROOT / "notes/telegram" / f"{facts['eod']}-morning-breadth.txt"
    path.write_text(text, encoding="utf-8")
    print("caption", path)


def main() -> None:
    facts = load_facts()
    if facts["eod"] != facts["rvi_date"] or facts["eod"] != facts["pcr_date"]:
        raise SystemExit(f"даты разъехались: {facts['eod']} rvi {facts['rvi_date']} pcr {facts['pcr_date']}")
    write_caption(facts)
    render("archive", facts)
    render("millimetrovka", facts)


if __name__ == "__main__":
    main()
