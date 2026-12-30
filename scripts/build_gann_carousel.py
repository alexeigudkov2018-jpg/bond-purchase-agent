#!/usr/bin/env python3
"""Carousel 1080×1350 — Миллиметровка Ганна, вечер 30.12.2026.

Цифры только из среза 29.12 EOD / сборки 30.12. Скрины терминала на карточки
не ставятся: данные перенесены в таблицы и схемы.
"""
from __future__ import annotations

import json
from pathlib import Path

import pymupdf
from PIL import Image
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
FONT_DIR = ROOT / "notes/telegram/fonts"
OUT_DIR = ROOT / "notes/telegram/carousel-gann-2026-12-30"
OUT_PDF = ROOT / "notes/telegram/2026-12-30-vecher-karusel.pdf"
OUT_MD = ROOT / "notes/telegram/2026-12-30-gann-vecher.md"
HTML_PATH = ROOT / "scripts/.gann_carousel_render.html"
TOTAL = 14

DISCLAIMER = (
    "Не является индивидуальной инвестиционной рекомендацией. "
    "Образовательный срез рынка · данные MOEX ISS · 29.12.2026 EOD."
)


def css() -> str:
    playfair = (FONT_DIR / "PlayfairDisplay-Bold.ttf").as_uri()
    manrope = (FONT_DIR / "Manrope.ttf").as_uri()
    cousine = Path("/usr/share/fonts/truetype/croscore/Cousine-Regular.ttf").as_uri()
    cousine_b = Path("/usr/share/fonts/truetype/croscore/Cousine-Bold.ttf").as_uri()
    return f"""
@font-face {{ font-family: 'Playfair Display'; src: url('{playfair}'); font-weight: 700 900; }}
@font-face {{ font-family: 'Manrope'; src: url('{manrope}'); font-weight: 400 800; }}
@font-face {{ font-family: 'Cousine'; src: url('{cousine}'); font-weight: 400; }}
@font-face {{ font-family: 'Cousine'; src: url('{cousine_b}'); font-weight: 700; }}
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
body {{ background: #cfc6ae; }}
.slide {{
  width: 1080px; height: 1350px; overflow: hidden; position: relative;
  background-color: #F2EBD7;
  background-image:
    linear-gradient(rgba(52,96,116,.42) 1.5px, transparent 1.5px),
    linear-gradient(90deg, rgba(52,96,116,.42) 1.5px, transparent 1.5px),
    linear-gradient(rgba(52,96,116,.22) 1px, transparent 1px),
    linear-gradient(90deg, rgba(52,96,116,.22) 1px, transparent 1px),
    linear-gradient(rgba(52,96,116,.115) 1px, transparent 1px),
    linear-gradient(90deg, rgba(52,96,116,.115) 1px, transparent 1px);
  background-size: 150px 150px, 150px 150px, 30px 30px, 30px 30px, 6px 6px, 6px 6px;
  color: #26221A; padding: 52px 56px 44px;
  display: flex; flex-direction: column;
}}
.slide::before {{
  content: ""; position: absolute; inset: 28px; z-index: 3; pointer-events: none;
  border: 2px solid rgba(38,34,26,.75);
  border-radius: 10px 16px 9px 14px / 14px 9px 15px 10px;
}}
.slide::after {{
  content: ""; position: absolute; inset: 0; z-index: 2; pointer-events: none;
  background-image: url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='260' height='260'><filter id='n'><feTurbulence type='fractalNoise' baseFrequency='0.9' numOctaves='2' stitchTiles='stitch'/><feColorMatrix type='matrix' values='0 0 0 0 0.36 0 0 0 0 0.30 0 0 0 0 0.20 0 0 0 0.055 0'/></filter><rect width='260' height='260' filter='url(%23n)'/></svg>"),
    radial-gradient(1300px 900px at 50% 38%, transparent 58%, rgba(96,64,24,.15) 100%);
}}
.slide > * {{ position: relative; z-index: 4; }}
.top {{ display: flex; justify-content: space-between; align-items: baseline; gap: 16px; }}
.brand, .when {{ font-family: Cousine, monospace; font-size: 15px; letter-spacing: .12em; text-transform: uppercase; }}
.when {{ color: #6B5B40; letter-spacing: .04em; text-transform: none; }}
.sec {{ display: flex; align-items: center; gap: 14px; margin: 16px 0 10px; }}
.stamp {{
  font-family: Cousine, monospace; font-size: 14.5px; font-weight: 700; letter-spacing: .16em;
  text-transform: uppercase; color: #A93226; border: 2.5px solid #A93226;
  padding: 7px 14px 6px; transform: rotate(-2deg);
  box-shadow: 0 0 0 3px rgba(169,50,38,.16); background: rgba(250,246,235,.5);
}}
.secname {{ font-family: Cousine, monospace; font-size: 15px; letter-spacing: .08em; text-transform: uppercase; color: #6B5B40; }}
h1 {{ font-family: 'Playfair Display', serif; font-weight: 800; font-size: 54px; line-height: 1.05; margin: 6px 0 10px; }}
h1.cover {{ font-size: 84px; }}
h1 em {{ font-style: normal; color: #A93226; }}
.lead {{ font-family: Manrope, sans-serif; font-size: 20px; line-height: 1.4; font-weight: 700; color: #26221A; }}
.emblem {{ display: flex; align-items: center; gap: 14px; margin-top: 14px; }}
.emblem svg {{ width: 54px; height: 54px; }}
.metrics {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 14px; margin-top: 16px; }}
.metrics.two {{ grid-template-columns: repeat(2, 1fr); }}
.pcard {{
  background: rgba(250,246,235,.82); border: 2px solid #26221A;
  border-radius: 8px 12px 7px 11px / 11px 7px 12px 8px;
  padding: 12px 14px 10px; box-shadow: 3px 4px 0 rgba(38,34,26,.14);
}}
.pcard:nth-child(odd) {{ transform: rotate(-.3deg); }}
.pcard:nth-child(even) {{ transform: rotate(.35deg); }}
.pcard .k {{ font-family: Cousine, monospace; font-size: 13px; letter-spacing: .08em; text-transform: uppercase; color: #6B5B40; }}
.pcard .v {{ font-family: 'Playfair Display', serif; font-size: 42px; line-height: 1.05; margin-top: 4px; }}
.pcard .s {{ font-family: Manrope, sans-serif; font-size: 14px; font-weight: 700; color: #26221A; margin-top: 4px; }}
.up {{ color: #1E6638; }} .dn {{ color: #A93226; }} .neu {{ color: #22557A; }}
table.ink {{ width: 100%; border-collapse: collapse; margin-top: 12px; background: rgba(250,246,235,.78); }}
table.ink th {{
  font-family: Cousine, monospace; font-size: 13px; letter-spacing: .08em; text-transform: uppercase;
  color: #6B5B40; text-align: left; padding: 8px 8px; border-bottom: 2.5px solid #26221A;
}}
table.ink td {{
  font-family: Manrope, sans-serif; font-size: 17px; font-weight: 700; color: #26221A; padding: 8px 8px;
  border-bottom: 1px solid rgba(38,34,26,.28); vertical-align: top;
}}
table.ink.roomy td {{ font-size: 20px; padding: 14px 8px; }}
table.ink tr:last-child td {{ border-bottom: 2px solid #26221A; }}
table.ink td.m {{ font-family: Cousine, monospace; font-weight: 700; }}
.note {{
  margin-top: auto; position: relative; background: rgba(250,246,235,.88);
  border: 2px solid #26221A; border-radius: 8px 12px 7px 11px / 11px 7px 12px 8px;
  padding: 16px 18px 14px 22px;
}}
.note::before {{
  content: ""; position: absolute; left: 14px; top: -8px; width: 14px; height: 14px;
  border-radius: 50%; background: #A93226; border: 1.5px solid #26221A;
}}
.note .nt {{ font-family: Cousine, monospace; font-size: 13px; letter-spacing: .1em; text-transform: uppercase; color: #A93226; font-weight: 700; }}
.note .nb {{ font-family: Manrope, sans-serif; font-size: 18px; line-height: 1.35; font-weight: 700; color: #26221A; margin-top: 4px; }}
.quotes {{ margin-top: 12px; background: rgba(250,246,235,.86); border: 2px solid #26221A; padding: 10px 14px; }}
.quotes p {{ font-family: Manrope, sans-serif; font-size: 15px; line-height: 1.35; font-weight: 700; color: #26221A; margin: 0 0 6px; }}
.quotes p:last-child {{ margin: 0; }}
.foot {{
  margin-top: 14px; border-top: 2px solid #26221A; padding-top: 8px;
  display: flex; justify-content: space-between; gap: 16px; align-items: flex-end;
}}
.foot .d {{ font-family: Cousine, monospace; font-size: 13px; line-height: 1.35; color: #6B5B40; max-width: 820px; }}
.foot .n {{ font-family: Cousine, monospace; font-size: 17px; font-weight: 700; }}
.route {{ font-family: Cousine, monospace; font-size: 16px; margin-top: auto; padding-top: 18px; line-height: 1.45; }}
.slide.cover .note {{ margin-top: 14px; }}
.slide.finale .note {{ margin-top: 12px; }}
.tags.low {{ margin-top: auto; }}
.route b {{ color: #A93226; }}
.gauge {{ margin-top: 22px; background: rgba(250,246,235,.8); border: 2px solid #26221A; padding: 42px 28px 28px; }}
.track {{ position: relative; height: 4px; background: #26221A; margin: 48px 8px 64px; }}
.tick {{ position: absolute; top: -12px; width: 2px; height: 28px; background: #26221A; }}
.tick.sm {{ height: 20px; top: -8px; }}
.ticklab {{ position: absolute; top: 22px; font-family: Cousine, monospace; font-size: 13px; transform: translateX(-50%); }}
.thr {{ position: absolute; top: -34px; width: 0; border-left: 2px dashed #A93226; height: 42px; }}
.thrlab {{ position: absolute; top: -52px; font-family: Cousine, monospace; font-size: 13px; color: #A93226; transform: translateX(-50%); }}
.dot {{ position: absolute; top: -11px; width: 26px; height: 26px; border-radius: 50%; border: 2px solid #26221A; transform: translateX(-50%); }}
.dotlab {{ position: absolute; top: 20px; font-family: Cousine, monospace; font-size: 14px; font-weight: 700; transform: translateX(-50%); }}
.weights {{ display: flex; height: 28px; border: 2px solid #26221A; margin-top: 8px; }}
.weights span {{ display: flex; align-items: center; justify-content: center; color: #26221A; font-family: Cousine, monospace; font-size: 13px; font-weight: 700; border-right: 2px solid #26221A; }}
.weights span:last-child {{ border-right: 0; }}
.bars {{ position: relative; height: 560px; margin-top: 8px; background: rgba(250,246,235,.7); border: 2px solid #26221A; }}
.axis {{ position: absolute; left: 28px; right: 28px; top: 250px; height: 3.5px; background: #26221A; }}
.zerolab {{ position: absolute; left: 36px; top: 226px; font-family: Cousine, monospace; font-size: 14px; font-weight: 700; }}
.gapline {{ position: absolute; border-top: 2px dashed #6B5B40; }}
.gaplab {{ position: absolute; font-family: Cousine, monospace; font-size: 13px; font-weight: 700; color: #26221A; background: rgba(250,246,235,.9); padding: 0 4px; }}
.bcol {{ position: absolute; top: 0; bottom: 0; width: 18%; }}
.bar {{ position: absolute; left: 18%; right: 18%; border: 2.5px solid; }}
.bar.pos {{ background: repeating-linear-gradient(45deg, rgba(30,102,56,.9) 0 2.5px, rgba(30,102,56,.14) 2.5px 8px); border-color: #1E6638; }}
.bar.neg {{ background: repeating-linear-gradient(-45deg, rgba(169,50,38,.9) 0 2.5px, rgba(169,50,38,.14) 2.5px 8px); border-color: #A93226; }}
.bval {{ position: absolute; left: 0; right: 0; text-align: center; font-family: 'Playfair Display', serif; font-size: 28px; }}
.btick {{ position: absolute; left: 0; right: 0; text-align: center; font-family: Cousine, monospace; font-size: 14px; font-weight: 700; }}
.quad {{ display: grid; grid-template-columns: 1.15fr .85fr; gap: 16px; margin-top: 8px; }}
.qbox {{ position: relative; height: 560px; border: 3px solid #26221A; background: rgba(250,246,235,.55); }}
.qbox .cx, .qbox .cy {{ position: absolute; background: transparent; }}
.qbox .cx {{ left: 0; right: 0; top: 50%; border-top: 2.5px dashed rgba(38,34,26,.5); }}
.qbox .cy {{ top: 0; bottom: 0; left: 50%; border-left: 2.5px dashed rgba(38,34,26,.5); }}
.ql {{ position: absolute; font-family: Cousine, monospace; font-size: 14px; font-weight: 700; letter-spacing: .08em; }}
.pt {{ position: absolute; width: 26px; height: 26px; border-radius: 50%; border: 2px solid #26221A; }}
.ptlab {{ position: absolute; font-family: Cousine, monospace; font-size: 14px; font-weight: 700; }}
.ladder {{ display: flex; align-items: flex-end; gap: 16px; height: 280px; margin-top: 10px; padding: 0 8px 28px; border-bottom: 3.5px solid #26221A; }}
.step {{ flex: 1; border: 2.5px solid #26221A; position: relative; }}
.step .nm {{ position: absolute; top: -32px; left: 0; right: 0; text-align: center; font-family: 'Playfair Display', serif; font-size: 26px; }}
.step .rl {{ position: absolute; left: 8px; right: 8px; bottom: 10px; text-align: center; font-family: Cousine, monospace; font-size: 13px; color: #26221A; font-weight: 700; letter-spacing: .06em; background: rgba(250,246,235,.88); padding: 2px 0; }}
.diodes {{ display: flex; gap: 18px; margin-top: 12px; }}
.dio {{ width: 106px; height: 106px; border-radius: 50%; border: 2.5px solid #26221A; position: relative; }}
.dio.on {{ border-color: #1E6638; background: repeating-linear-gradient(45deg, rgba(30,102,56,.9) 0 2.5px, rgba(30,102,56,.14) 2.5px 8px); }}
.dio.off::after {{ content: ""; position: absolute; left: 12px; right: 12px; top: 50%; border-top: 3px solid #A93226; transform: rotate(-38deg); }}
.dio.mid {{ border-color: #22557A; background: repeating-linear-gradient(45deg, rgba(34,85,122,.55) 0 2.5px, rgba(34,85,122,.12) 2.5px 8px); }}
.diolab {{ font-family: Cousine, monospace; font-size: 13px; text-align: center; margin-top: 6px; }}
.checks {{ display: flex; gap: 6px; align-items: center; }}
.ck {{ width: 22px; height: 22px; border-radius: 50%; border: 2px solid #1E6638; background: #1E6638; }}
.ck.off {{ background: transparent; border-color: #6B5B40; }}
.vcp {{ font-family: Cousine, monospace; font-size: 12px; color: #A93226; border: 2px solid #A93226; padding: 2px 6px; transform: rotate(-3deg); display: inline-block; }}
.ruler {{ position: relative; height: 210px; margin: 22px 10px 8px; }}
.rbase {{ position: absolute; left: 0; right: 0; top: 138px; height: 4.5px; background: #26221A; }}
.rtick {{ position: absolute; top: 130px; width: 2px; height: 22px; background: #26221A; }}
.rlab {{ position: absolute; top: 156px; font-family: Cousine, monospace; font-size: 14px; transform: translateX(-50%); }}
.floor {{ position: absolute; top: 36px; height: 106px; border-left: 2.5px dashed #A93226; }}
.now {{ position: absolute; top: 52px; width: 18px; height: 18px; border-radius: 50%; background: #22557A; border: 2px solid #26221A; transform: translateX(-50%); }}
.plumb {{ position: absolute; top: 70px; height: 68px; border-left: 2.5px dashed #22557A; }}
.bracket {{ position: absolute; top: 96px; height: 22px; border-top: 2.5px solid #22557A; border-left: 2.5px solid #22557A; border-right: 2.5px solid #22557A; }}
.fridge {{ display: flex; flex-direction: column; gap: 10px; margin-top: 8px; }}
.frow {{ display: flex; gap: 12px; align-items: center; background: rgba(250,246,235,.86); border: 2px solid #26221A; padding: 10px 12px; }}
.frow:nth-child(odd) {{ transform: rotate(-.3deg); }}
.frow:nth-child(even) {{ transform: rotate(.3deg); }}
.fnum {{ font-family: 'Playfair Display', serif; font-size: 32px; -webkit-text-stroke: 1.4px #26221A; color: transparent; width: 36px; }}
.pin {{ width: 12px; height: 12px; border-radius: 50%; background: #A93226; }}
.pin.b {{ background: #22557A; }}
.tags {{ display: flex; flex-wrap: wrap; gap: 8px; margin-top: 10px; }}
.tags span {{ font-family: Cousine, monospace; font-size: 13px; border: 1.5px solid #26221A; padding: 4px 8px; }}
.cap {{ font-family: Cousine, monospace; font-size: 13px; font-weight: 700; color: #26221A; margin-top: 6px; }}
.scheme {{ margin-top: 12px; background: rgba(250,246,235,.72); border: 2.5px solid #26221A; padding: 6px 8px 4px; }}
.scheme svg {{ width: 100%; height: auto; display: block; }}
.fact {{ margin-top: 14px; background: rgba(250,246,235,.78); border: 2.5px solid #26221A; padding: 18px 20px 16px; }}
.fact .row {{ display: flex; justify-content: space-between; align-items: baseline; gap: 16px; padding: 12px 0; border-bottom: 1px solid rgba(38,34,26,.28); }}
.fact .row:last-child {{ border-bottom: 0; }}
.fact .k {{ font-family: Cousine, monospace; font-size: 15px; font-weight: 700; }}
.fact .v {{ font-family: 'Playfair Display', serif; font-size: 36px; }}
"""


def foot(n: int) -> str:
    return (
        f'<div class="foot"><div class="d">{DISCLAIMER}</div>'
        f'<div class="n">{n:02d} / {TOTAL:02d}</div></div>'
    )


def head(section: str | None = None) -> str:
    sec = ""
    if section:
        sec = (
            '<div class="sec"><div class="stamp">MOEX ISS</div>'
            f'<div class="secname">—— {section}</div></div>'
        )
    return (
        '<div class="top"><div class="brand">Акции · обзор рынка · ОФЗ</div>'
        '<div class="when">Миллиметровка Ганна · вечер 30.12.2026</div></div>'
        + sec
    )


def note(title: str, text: str) -> str:
    return f'<div class="note"><div class="nt">{title}</div><div class="nb">{text}</div></div>'


def slide(inner: str, n: int, cls: str = "") -> str:
    klass = f"slide {cls}".strip()
    return f'<section class="{klass}">{inner}{foot(n)}</section>'


def kst_scheme() -> str:
    """SVG-схема по ряду терминала. Рисуем только если закрытие совпадает со срезом."""
    data = json.loads((ROOT / "data/derived/pring_strategy.json").read_text(encoding="utf-8"))
    chart = data["chart"]
    if chart["dates"][-1] != "2026-12-29" or round(float(chart["close"][-1]), 2) != 2161.74:
        raise SystemExit("ряд Pring не совпадает с закрытием среза 2161,74")
    n = 90
    close = [float(v) for v in chart["close"][-n:]]
    kst = [float(v) for v in chart["kst"][-n:]]
    sig = [float(v) for v in chart["kst_signal"][-n:]]
    left, right = 58, 760

    def xpos(i: int) -> float:
        return left + (right - left) * i / (n - 1)

    def ypos(vals: list[float], top: float, bot: float) -> list[float]:
        lo, hi = min(vals), max(vals)
        span = (hi - lo) or 1.0
        return [bot - 10 - (v - lo) / span * (bot - top - 20) for v in vals]

    py = ypos(close, 36, 196)
    ky = ypos(kst + sig + [0.0], 236, 400)
    kst_y, sig_y, zero_y = ky[:n], ky[n : 2 * n], ky[-1]
    price_pts = " ".join(f"{xpos(i):.1f},{py[i]:.1f}" for i in range(n))
    kst_pts = " ".join(f"{xpos(i):.1f},{kst_y[i]:.1f}" for i in range(n))
    sig_pts = " ".join(f"{xpos(i):.1f},{sig_y[i]:.1f}" for i in range(n))
    last_x = xpos(n - 1)
    # подписи справа, зазор не меньше 18 px
    labs = [("KST около −84", kst_y[-1]), ("Signal около −85", sig_y[-1])]
    labs.sort(key=lambda item: item[1])
    if labs[1][1] - labs[0][1] < 18:
        mid = (labs[0][1] + labs[1][1]) / 2
        labs[0] = (labs[0][0], mid - 10)
        labs[1] = (labs[1][0], mid + 10)
    kst_lab = "".join(
        f'<text x="{last_x + 12:.1f}" y="{y + 4:.1f}" font-family="Cousine" font-size="15" fill="#26221A">{name}</text>'
        for name, y in labs
    )
    return (
        '<div class="scheme"><svg viewBox="0 0 960 430" role="img" aria-label="IMOEX и KST, схема без масштаба">'
        '<rect x="8" y="8" width="944" height="414" fill="none" stroke="#26221A" stroke-width="2.5"/>'
        '<text x="24" y="28" font-family="Cousine" font-size="14" fill="#6B5B40">IMOEX · закрытие</text>'
        f'<polyline points="{price_pts}" fill="none" stroke="#26221A" stroke-width="4"/>'
        f'<circle cx="{last_x:.1f}" cy="{py[-1]:.1f}" r="7" fill="#F2EBD7" stroke="#26221A" stroke-width="2.5"/>'
        f'<text x="{last_x + 14:.1f}" y="{py[-1] + 5:.1f}" font-family="Cousine" font-size="16" fill="#26221A">2161,74</text>'
        '<text x="24" y="226" font-family="Cousine" font-size="14" fill="#6B5B40">KST и Signal</text>'
        f'<line x1="48" y1="{zero_y:.1f}" x2="742" y2="{zero_y:.1f}" stroke="#26221A" stroke-width="1.6" stroke-dasharray="6 5"/>'
        f'<text x="748" y="{zero_y + 5:.1f}" font-family="Cousine" font-size="14" fill="#26221A">0</text>'
        f'<polyline points="{sig_pts}" fill="none" stroke="#22557A" stroke-width="2.6" stroke-dasharray="7 5"/>'
        f'<polyline points="{kst_pts}" fill="none" stroke="#A93226" stroke-width="3"/>'
        f'<circle cx="{last_x:.1f}" cy="{kst_y[-1]:.1f}" r="6" fill="#A93226" stroke="#26221A" stroke-width="1.5"/>'
        + kst_lab
        + f'<text x="24" y="416" font-family="Cousine" font-size="13" fill="#6B5B40">{chart["dates"][-n]} — {chart["dates"][-1]} · 90 сессий</text>'
        + "</svg></div>"
    )


def build_html() -> str:
    slides: list[str] = []

    slides.append(slide(
        head()
        + '<div class="emblem"><svg viewBox="0 0 54 54" fill="none" stroke="#22557A" stroke-width="2.4">'
        + '<rect x="6" y="8" width="42" height="38"/><path d="M6 20h42M6 32h42M18 8v38M30 8v38M42 8v38"/>'
        + '<path d="M12 40 L24 28 L34 33 L46 16"/></svg>'
        + '<div class="secname">Срез терминала · MOEX ISS · EOD 29.12</div></div>'
        + '<h1 class="cover">LONG на тонком <em>льду</em></h1>'
        + '<p class="lead">Score <b>0,51</b> при пороге 0,50. Ширина роста <b>1,3%</b>. Модели — линейки, не пророчества.</p>'
        + '<div class="metrics">'
        + '<div class="pcard"><div class="k">IMOEX</div><div class="v">2161,74</div><div class="s">+0,1% · 29.12</div></div>'
        + '<div class="pcard"><div class="k">Signal</div><div class="v up">LONG</div><div class="s">формальный режим акций</div></div>'
        + '<div class="pcard"><div class="k">Diffusion</div><div class="v dn">1,3%</div><div class="s">узкое участие</div></div>'
        + '<div class="pcard"><div class="k">Score</div><div class="v">0,51</div><div class="s">порог 0,50</div></div>'
        + '<div class="pcard"><div class="k">KST</div><div class="v dn">−84</div><div class="s">около, импульс в минусе</div></div>'
        + '<div class="pcard"><div class="k">RUONIA</div><div class="v neu" style="font-size:28px">13,75–13,97%</div><div class="s">фон ликвидности среза</div></div>'
        + '</div>'
        + '<div class="route">Маршрут: Принг <b>→</b> судьи <b>→</b> KST <b>→</b> KPI <b>→</b> лестница <b>→</b> RRG <b>→</b> сектора <b>→</b> Ярдени <b>→</b> Минервини <b>→</b> P/S</div>'
        + note("Зачем этот вечер", "LONG формальный, рост точечный. Чихни — и режим сменится."),
        1,
        "cover",
    ))

    slides.append(slide(
        head("1 · Принг")
        + "<h1>Формальный LONG,<br>ширина <em>1,3%</em></h1>"
        + '<p class="lead">Сводный сигнал шага 8 по IMOEX на 29.12.2026.</p>'
        + '<table class="ink"><thead><tr><th>Показатель</th><th>Слово</th><th>Пояснение</th></tr></thead><tbody>'
        + '<tr><td class="m">Signal</td><td class="up">LONG</td><td>формальный перевес акций над кэшем и ОФЗ</td></tr>'
        + '<tr><td class="m">Score</td><td>0,51</td><td>порог смены режима — 0,50</td></tr>'
        + '<tr><td class="m">KST</td><td class="dn">−84</td><td>около; Signal около −85, импульс ещё в минусе</td></tr>'
        + '<tr><td class="m">Diffusion</td><td class="dn">узко</td><td>1,3% бумаг корзины в росте</td></tr>'
        + '<tr><td class="m">Money Flow</td><td class="up">бычий</td><td>фильтр денежного потока за лонг</td></tr>'
        + '<tr><td class="m">IMOEX</td><td>2161,74</td><td>+0,1% к 28.12; неделя ≈ −0,1%; YTD ≈ −21,6%</td></tr>'
        + "</tbody></table>"
        + note("Сухой вывод", "LONG, в котором участвует 1,3% бумаг, формально поёт. Праздника не чувствуется."),
        2,
    ))

    slides.append(slide(
        head("2 · три судьи")
        + "<h1>Кто набрал <em>0,51</em></h1>"
        + '<table class="ink"><thead><tr><th>Судья</th><th>Вес</th><th>Сегодня</th></tr></thead><tbody>'
        + '<tr><td class="m">KST</td><td class="m">55%</td><td class="dn">− импульс</td></tr>'
        + '<tr><td class="m">Money Flow</td><td class="m">20%</td><td class="up">+ поток</td></tr>'
        + '<tr><td class="m">Diffusion</td><td class="m">25%</td><td class="dn">узко</td></tr>'
        + "</tbody></table>"
        + '<div class="weights"><span style="width:55%;background:repeating-linear-gradient(45deg,rgba(169,50,38,.9) 0 2.5px,rgba(169,50,38,.16) 2.5px 8px)">KST 55%</span>'
        + '<span style="width:20%;background:repeating-linear-gradient(45deg,rgba(30,102,56,.9) 0 2.5px,rgba(30,102,56,.16) 2.5px 8px)">MF 20%</span>'
        + '<span style="width:25%;background:repeating-linear-gradient(45deg,rgba(34,85,122,.85) 0 2.5px,rgba(34,85,122,.16) 2.5px 8px)">Diff 25%</span></div>'
        + '<div class="gauge"><div class="track">'
        + '<div class="tick" style="left:0%"></div><div class="ticklab" style="left:0%">0</div>'
        + '<div class="tick sm" style="left:12.5%"></div><div class="tick sm" style="left:25%"></div><div class="tick sm" style="left:37.5%"></div>'
        + '<div class="tick" style="left:50%"></div><div class="ticklab" style="left:42%">0,50</div>'
        + '<div class="tick sm" style="left:62.5%"></div><div class="tick sm" style="left:75%"></div><div class="tick sm" style="left:87.5%"></div>'
        + '<div class="thr" style="left:50%;height:48px;top:-40px"></div><div class="thrlab" style="left:50%">порог</div>'
        + '<div class="dot" style="left:51%;background:#1E6638"></div><div class="dotlab" style="left:64%">score 0,51</div>'
        + '<div class="tick" style="left:100%"></div><div class="ticklab" style="left:100%">1</div>'
        + "</div></div>"
        + '<p class="lead" style="margin-top:18px;text-align:center">Выше 0,50 — режим акций. Сейчас 0,51: край, не запас.</p>'
        + note("Порог", "Выше 0,50 — режим акций. Ниже — приоритет защиты. Сейчас край, не запас."),
        3,
    ))

    slides.append(slide(
        head("3 · IMOEX и KST")
        + "<h1>Цена выше,<br>импульс <em>под нулём</em></h1>"
        + '<table class="ink"><thead><tr><th>Слой</th><th>Слово</th><th>Как читать</th></tr></thead><tbody>'
        + '<tr><td class="m">IMOEX</td><td class="up">+0,1%</td><td>закрытие 2161,74 чуть выше 28.12</td></tr>'
        + '<tr><td class="m">KST</td><td class="dn">под 0</td><td>около −84, ниже нуля</td></tr>'
        + '<tr><td class="m">Signal</td><td class="dn">−85</td><td>около; KST рядом, разгона нет</td></tr>'
        + "</tbody></table>"
        + kst_scheme()
        + '<div class="cap">Схема по мотивам терминала · шаг день · без масштаба · красный KST, пунктир Signal</div>'
        + note("Чтение", "Это выход из перепроданности, не разгон. Ждём KST вверх через Signal и Score выше 0,50."),
        4,
    ))

    slides.append(slide(
        head("4 · KPI")
        + "<h1>Сверка <em>терминала</em></h1>"
        + '<div class="metrics two">'
        + '<div class="pcard"><div class="k">IMOEX</div><div class="v">2161,74</div><div class="s">29.12.2026 · +0,10%</div></div>'
        + '<div class="pcard"><div class="k">RGBITR</div><div class="v">777,50</div><div class="s">тотальный доход ОФЗ · 29.12</div></div>'
        + '<div class="pcard"><div class="k">КБД 10Y</div><div class="v neu">17,29%</div><div class="s">дата в KPI — 25.12</div></div>'
        + '<div class="pcard"><div class="k">RVI</div><div class="v">34,41</div><div class="s">ожидаемая волатильность · 29.12</div></div>'
        + "</div>"
        + '<table class="ink"><thead><tr><th>Показатель</th><th>Слово</th><th>Пояснение</th></tr></thead><tbody>'
        + '<tr><td class="m">SBER</td><td class="m">274,34</td><td>закрытие 29.12, якорь ликвидности</td></tr>'
        + '<tr><td class="m">Даты</td><td>сходятся</td><td>KPI и свеча совпадают с EOD 29.12</td></tr>'
        + "</tbody></table>"
        + note("Как читать", "КБД в шапке датирована 25.12 — это дата ряда, не ошибка закрытия акций."),
        5,
    ))

    slides.append(slide(
        head("5 · лестница рисков")
        + "<h1>Якорь спит,<br>верхушка <em>точечно</em></h1>"
        + '<div class="ladder">'
        + '<div class="step" style="height:70px;background:repeating-linear-gradient(45deg,rgba(34,85,122,.85) 0 2.5px,rgba(34,85,122,.14) 2.5px 8px)"><div class="nm">SBER</div><div class="rl">ЯКОРЬ</div></div>'
        + '<div class="step" style="height:120px;background:repeating-linear-gradient(45deg,rgba(30,102,56,.85) 0 2.5px,rgba(30,102,56,.14) 2.5px 8px)"><div class="nm">YDEX</div><div class="rl">ПЛАТФОРМА</div></div>'
        + '<div class="step" style="height:180px;background:repeating-linear-gradient(45deg,rgba(140,105,32,.9) 0 2.5px,rgba(140,105,32,.16) 2.5px 8px)"><div class="nm">OZON</div><div class="rl">РОСТ</div></div>'
        + '<div class="step" style="height:240px;background:repeating-linear-gradient(45deg,rgba(169,50,38,.88) 0 2.5px,rgba(169,50,38,.14) 2.5px 8px)"><div class="nm">VKCO</div><div class="rl">БЕТА</div></div>'
        + "</div>"
        + '<div class="cap">Высота ступени — порядок риска, не доходность. Риск ↑</div>'
        + '<table class="ink"><thead><tr><th>Ratio</th><th>Last</th><th>SMA40</th><th>Vs SMA</th></tr></thead><tbody>'
        + '<tr><td class="m">YDEX/SBER</td><td class="m">11,398</td><td class="m">12,483</td><td class="dn">ниже</td></tr>'
        + '<tr><td class="m">OZON/YDEX</td><td class="m">1,106</td><td class="m">0,941</td><td class="up">выше</td></tr>'
        + '<tr><td class="m">VKCO/SBER</td><td class="m">0,830</td><td class="m">0,641</td><td class="up">выше</td></tr>'
        + "</tbody></table>"
        + note("Офисная вечеринка", "SBER тихо сидит, YDEX в стороне, OZON и VKCO танцуют вдвоём. Низкий ratio ≠ покупка."),
        6,
    ))

    # perf bars: axis at 250px, 87.8% -> 180px, bars sit on the axis
    cols = [("OZON", 87.8), ("SBER", 8.9), ("YDEX", -9.5), ("VKCO", -39.6)]
    bars = ['<div class="axis"></div><div class="zerolab">0%</div>']
    ozon_top = 250 - 180
    vkco_bot = 253.5 + 39.6 / 87.8 * 180
    for i, (name, pct) in enumerate(cols):
        h = abs(pct) / 87.8 * 180
        left = 6 + i * 23
        sign = "+" if pct > 0 else "−"
        shown = f"{sign}{abs(pct):.1f}%".replace(".", ",")
        if pct >= 0:
            bar = f'<div class="bar pos" style="top:{250 - h:.1f}px;height:{h:.1f}px"></div>'
            val = f'<div class="bval" style="top:{250 - h - 40:.1f}px">{shown}</div>'
            tick = f'<div class="btick" style="top:268px">{name}</div>'
        else:
            bar = f'<div class="bar neg" style="top:253.5px;height:{h:.1f}px"></div>'
            val = f'<div class="bval" style="top:{253.5 + h + 8:.1f}px">{shown}</div>'
            tick = f'<div class="btick" style="top:226px">{name}</div>'
        bars.append(f'<div class="bcol" style="left:{left}%">{bar}{val}{tick}</div>')
    bars.append(
        f'<div class="gapline" style="left:94%;width:4%;top:{ozon_top:.1f}px"></div>'
        f'<div class="gapline" style="left:94%;width:4%;top:{vkco_bot:.1f}px"></div>'
        f'<div class="gapline" style="left:97.5%;width:0;height:{vkco_bot - ozon_top:.1f}px;top:{ozon_top:.1f}px;border-top:0;border-left:2px dashed #6B5B40"></div>'
        f'<div class="gaplab" style="left:62%;top:36px">разрыв 127,4 п.п.</div>'
    )
    slides.append(slide(
        head("6 · perf с 01.08.2024")
        + "<h1>OZON тянет,<br>VKCO <em>в хвосте</em></h1>"
        + '<div class="bars">' + "".join(bars) + "</div>"
        + '<div class="cap">Столбцы от нулевой оси · высота пропорциональна доходности среза</div>'
        + note("Разрыв", "Лидер +87,8% и хвост −39,6%. Высокая бета не равна длинной доходности."),
        7,
    ))

    # RRG schematic by weekly quadrant only
    pts = [
        ("CH", "impr", 28, 28),
        ("FN", "lead", 62, 22),
        ("IT", "lead", 78, 34),
        ("CN", "lead", 68, 40),
        ("EU", "lead", 58, 42),
        ("OG", "lag", 22, 68),
        ("MM", "lag", 34, 78),
        ("TN", "lag", 18, 80),
        ("TL", "lag", 40, 64),
    ]
    colors = {"lead": "#1E6638", "lag": "#A93226", "impr": "#22557A", "weak": "#6B5B40"}
    dots = []
    for code, q, x, y in pts:
        dots.append(
            f'<div class="pt" style="left:{x}%;top:{y}%;background:{colors[q]}"></div>'
            f'<div class="ptlab" style="left:calc({x}% + 32px);top:calc({y}% - 2px)">{code}</div>'
        )
    slides.append(slide(
        head("7 · RRG неделя")
        + "<h1>Финансы ведут,<br>сырьё <em>отстаёт</em></h1>"
        + '<div class="quad"><div class="qbox"><div class="cx"></div><div class="cy"></div>'
        + '<div class="ql" style="left:12px;top:10px;color:#22557A">IMPR</div>'
        + '<div class="ql" style="right:12px;top:10px;color:#1E6638">LEAD</div>'
        + '<div class="ql" style="left:12px;bottom:10px;color:#A93226">LAG</div>'
        + '<div class="ql" style="right:12px;bottom:10px;color:#6B5B40">WEAK</div>'
        + "".join(dots)
        + "</div><div>"
        + '<table class="ink"><thead><tr><th>Код</th><th>W</th><th>Согласие</th></tr></thead><tbody>'
        + '<tr><td class="m">FN</td><td class="up">LEAD</td><td>BULL 3/3</td></tr>'
        + '<tr><td class="m">IT</td><td class="up">LEAD</td><td>BULL 3/3</td></tr>'
        + '<tr><td class="m">CN</td><td class="up">LEAD</td><td>BULL 2/3</td></tr>'
        + '<tr><td class="m">EU</td><td class="up">LEAD</td><td>BEAR 2/3</td></tr>'
        + '<tr><td class="m">CH</td><td class="neu">IMPR</td><td>BEAR 2/3</td></tr>'
        + '<tr><td class="m">OG</td><td class="dn">LAG</td><td>BEAR 2/3</td></tr>'
        + '<tr><td class="m">MM</td><td class="dn">LAG</td><td>BEAR 2/3</td></tr>'
        + '<tr><td class="m">TN</td><td class="dn">LAG</td><td>BEAR 2/3</td></tr>'
        + '<tr><td class="m">TL</td><td class="dn">LAG</td><td>BULL 2/3</td></tr>'
        + "</tbody></table></div></div>"
        + '<div class="cap">Схема по меткам W среза · координаты терминала не переносились</div>'
        + note("Квадранты", "LEAD — лидеры недели, LAG — хвост, IMPR — улучшаются. Точка идёт по часовой."),
        8,
    ))

    slides.append(slide(
        head("8 · SR MOEX")
        + "<h1>Кто тянет <em>отрасль</em></h1>"
        + '<table class="ink roomy"><thead><tr><th>#</th><th>Сектор</th><th>Score</th><th>Сигнал</th><th>Лидеры</th></tr></thead><tbody>'
        + '<tr><td class="m">1</td><td>IT</td><td class="m up">1,39</td><td class="up">BUY+</td><td>YDEX · OZON · POSI</td></tr>'
        + '<tr><td class="m">2</td><td>Металлы</td><td class="m up">1,09</td><td class="up">BUY</td><td>GMKN · CHMF · NLMK</td></tr>'
        + '<tr><td class="m">3</td><td>Финансы</td><td class="m up">0,80</td><td class="up">BUY</td><td>SBER · VTBR · TCSG</td></tr>'
        + '<tr><td class="m">4</td><td>Электроэн.</td><td class="m">0,54</td><td>HOLD</td><td>IRAO · HYDR · FEES</td></tr>'
        + '<tr><td class="m">5</td><td>Химия</td><td class="m">0,15</td><td>HOLD</td><td>PHOR · AKRN · NKNC</td></tr>'
        + '<tr><td class="m">6</td><td>Нефтегаз</td><td class="m">0,09</td><td>HOLD</td><td>LKOH · ROSN · GAZP</td></tr>'
        + '<tr><td class="m">7</td><td>Потреб.</td><td class="m dn">−0,46</td><td>HOLD</td><td>MGNT · X5 · LENT</td></tr>'
        + '<tr><td class="m">8</td><td>Девелопмент</td><td class="m dn">−0,93</td><td class="dn">SELL</td><td>PIKK · SMLT · LSRG</td></tr>'
        + '<tr><td class="m">9</td><td>Транспорт</td><td class="m dn">−1,44</td><td class="dn">SELL</td><td>AFLT · FLOT · NMTP</td></tr>'
        + '<tr><td class="m">10</td><td>Телеком</td><td class="m dn">−2,95</td><td class="dn">SELL+</td><td>MTSS · RTKM</td></tr>'
        + "</tbody></table>"
        + note("Вердикт среза", "Фокус модели: металлы и нефтегаз. Слабые: телеком, транспорт, девелопмент. RUSFAR 13,72%."),
        9,
    ))

    slides.append(slide(
        head("9 · Ярдени · РФ")
        + "<h1>Макро без <em>драмы</em></h1>"
        + '<p class="lead">1 из 4 бычьих — нейтральный макро-фон.</p>'
        + '<div class="diodes">'
        + '<div><div class="dio off"></div><div class="diolab">Бум/спад<br>bear</div></div>'
        + '<div><div class="dio mid"></div><div class="diolab">E/P vs КБД<br>neutral</div></div>'
        + '<div><div class="dio mid"></div><div class="diolab">М2−ИПЦ<br>neutral</div></div>'
        + '<div><div class="dio on"></div><div class="diolab">Ширина<br>bull</div></div>'
        + "</div>"
        + '<table class="ink"><thead><tr><th>Блок</th><th>Слово</th><th>Пояснение</th></tr></thead><tbody>'
        + '<tr><td class="m">Бум/спад</td><td class="dn">72,57</td><td>bear · сырьё слабее своего фона</td></tr>'
        + '<tr><td class="m">E/P vs КБД</td><td class="neu">+0,25</td><td>neutral · п.п.</td></tr>'
        + '<tr><td class="m">М2−ИПЦ</td><td class="neu">+4,61</td><td>neutral · п.п.</td></tr>'
        + '<tr><td class="m">Ширина</td><td class="up">0,0785</td><td>bull · MCXSM / MOEXBC</td></tr>'
        + "</tbody></table>"
        + '<div class="quotes">'
        + "<p>«Бум/спад» — реальная цена сырья: корзина MOEXMM и Brent в рублях к ИПЦ. 72,57 и зона bear: спрос охлаждается.</p>"
        + "<p>«E/P vs КБД» — прибыль акций против доходности ОФЗ около 10 лет. +0,25 п.п.: акции не выглядят ни дешёвыми, ни дорогими к ставке.</p>"
        + "<p>«М2−ИПЦ» — денежный фонтан: рост денежной массы минус инфляция. +4,61 п.п.: деньги есть, но фонтан не разгон.</p>"
        + "<p>«Ширина» — кто участвует: MCXSM к MOEXBC. 0,0785 и bull: малые бумаги не отстают от широкого рынка так, как в узком росте.</p>"
        + "</div>"
        + note("Зачем", "Светофор макро для акций и ОФЗ. Сейчас согласия нет: ширина бычья, сырьё охлаждается."),
        10,
    ))

    slides.append(slide(
        head("10 · Минервини")
        + "<h1>Сильные акции,<br>не <em>аутсайдеры</em></h1>"
        + '<p class="lead">Trend Template — 8 правил. Фильтр среза: ≥6/8 или VCP.</p>'
        + '<table class="ink roomy"><thead><tr><th>Правило</th><th>Слово</th><th>Смысл</th></tr></thead><tbody>'
        + '<tr><td class="m">1–2</td><td>SMA</td><td>цена и средние 150/200 выстроены бычье</td></tr>'
        + '<tr><td class="m">3–5</td><td>тренд</td><td>SMA200 растёт, цена выше SMA50</td></tr>'
        + '<tr><td class="m">6–7</td><td>52 нед</td><td>+25% от дна и не глубже −25% от хая</td></tr>'
        + '<tr><td class="m">8</td><td>RS</td><td>относительная сила к рынку</td></tr>'
        + '<tr><td class="m">VCP</td><td>сжатие</td><td>узкий диапазон у pivot</td></tr>'
        + "</tbody></table>"
        + note("Метод", "Ищем силу тренда, не «дешёвый хвост». Учебный фильтр, не сделка."),
        11,
    ))

    def dots(score: int) -> str:
        return '<div class="checks">' + "".join(
            f'<span class="ck{"" if i < score else " off"}"></span>' for i in range(8)
        ) + f'<span class="m" style="font-family:Cousine;margin-left:8px">{score}/8</span></div>'

    slides.append(slide(
        head("11 · лидеры среза")
        + "<h1>Пять имён <em>фильтра</em></h1>"
        + '<p class="lead">На 30.12 в фильтре 5 имён. Верх списка — CNRU.</p>'
        + '<table class="ink roomy"><thead><tr><th>Тикер</th><th>Счёт</th><th>RS</th></tr></thead><tbody>'
        + f'<tr><td class="m">CNRU <span class="vcp">VCP</span></td><td>{dots(7)}</td><td class="m">97</td></tr>'
        + f'<tr><td class="m">POSI</td><td>{dots(7)}</td><td class="m">94</td></tr>'
        + f'<tr><td class="m">LKOH</td><td>{dots(6)}</td><td class="m">89</td></tr>'
        + f'<tr><td class="m">OZON</td><td>{dots(6)}</td><td class="m">92</td></tr>'
        + f'<tr><td class="m">VKCO</td><td>{dots(6)}</td><td class="m">100</td></tr>'
        + "</tbody></table>"
        + note("Срез", "CNRU 7/8 + VCP. Остальные 6/8 или 7/8 без штампа сжатия. Не призыв покупать."),
        12,
    ))

    # P/S ruler: axis 0..4 drawn only as scale for two known points
    slides.append(slide(
        head("12 · P/S")
        + "<h1>Полюс у <em>пола</em> ряда</h1>"
        + '<p class="lead">P/S — капитализация к выручке. Сравниваем бумагу с её собственным полом, не с соседом.</p>'
        + '<div class="ruler"><div class="rbase"></div>'
        + '<div class="rtick" style="left:0%"></div><div class="rlab" style="left:0%">0</div>'
        + '<div class="rtick" style="left:25%"></div><div class="rlab" style="left:25%">1</div>'
        + '<div class="rtick" style="left:50%"></div><div class="rlab" style="left:50%">2</div>'
        + '<div class="rtick" style="left:75%"></div><div class="rlab" style="left:75%">3</div>'
        + '<div class="rtick" style="left:100%"></div><div class="rlab" style="left:100%">4</div>'
        + '<div class="now" style="left:39.75%"></div>'
        + '<div class="plumb" style="left:39.75%"></div>'
        + '<div class="floor" style="left:75.5%"></div>'
        + '<div class="bracket" style="left:39.75%;width:35.75%"></div>'
        + '<div class="cap" style="position:absolute;left:28%;top:24px">PLZL ≈ 1,59</div>'
        + '<div class="cap" style="position:absolute;left:62%;top:4px;color:#A93226">пол ≈ 3,02</div>'
        + '<div class="cap" style="position:absolute;left:46%;top:74px;color:#22557A">≈ 53% пола</div>'
        + "</div>"
        + '<table class="ink"><thead><tr><th>Показатель</th><th>Слово</th><th>Пояснение</th></tr></thead><tbody>'
        + '<tr><td class="m">PLZL P/S</td><td class="m">≈ 1,59</td><td>текущее значение среза</td></tr>'
        + '<tr><td class="m">Пол ряда</td><td class="m">≈ 3,02</td><td>собственный минимум ряда</td></tr>'
        + '<tr><td class="m">К полу</td><td class="m">≈ 53%</td><td>текущее / пол, зона наблюдения</td></tr>'
        + "</tbody></table>"
        + '<div class="cap">Линейка по двум точкам среза · шкала 0–4 · без масштаба ряда</div>'
        + note("Не сигнал", "Ниже своего пола — наблюдение. Это не команда покупать."),
        13,
    ))

    slides.append(slide(
        head("итог")
        + "<h1>Шесть строк<br>на <em>холодильник</em></h1>"
        + '<div class="fridge">'
        + '<div class="frow"><span class="pin"></span><span class="fnum">1</span><span>Принг — LONG формальный, Diffusion 1,3%.</span></div>'
        + '<div class="frow"><span class="pin b"></span><span class="fnum">2</span><span>Лестница — OZON/YDEX выше SMA; SBER сильнее YDEX.</span></div>'
        + '<div class="frow"><span class="pin"></span><span class="fnum">3</span><span>RRG — финансы LEAD, сырьё LAG.</span></div>'
        + '<div class="frow"><span class="pin b"></span><span class="fnum">4</span><span>Ярдени — 1 из 4 бычьих, нейтральный фон.</span></div>'
        + '<div class="frow"><span class="pin"></span><span class="fnum">5</span><span>Минервини — CNRU 7/8 + VCP.</span></div>'
        + '<div class="frow"><span class="pin b"></span><span class="fnum">6</span><span>P/S — PLZL около 53% своего пола.</span></div>'
        + "</div>"
        + '<table class="ink"><thead><tr><th>Слово вечера</th><th>Смысл</th></tr></thead><tbody>'
        + '<tr><td class="m">Diffusion</td><td>доля бумаг корзины в росте</td></tr>'
        + '<tr><td class="m">RRG LEAD</td><td>сектор ведёт неделю по относительной силе</td></tr>'
        + '<tr><td class="m">Пол ряда</td><td>свой минимум P/S, не сосед по таблице</td></tr>'
        + "</tbody></table>"
        + '<div class="tags low"><span>#акции</span><span>#обзоррынка</span><span>#ОФЗ</span><span>#вечернийсрез</span></div>'
        + note("39-ФЗ", "Образовательный срез. Решения — на вашей стороне."),
        14,
        "finale",
    ))

    return (
        "<!DOCTYPE html><html lang='ru'><head><meta charset='utf-8'><style>"
        + css()
        + "</style></head><body>"
        + "\n".join(slides)
        + "</body></html>"
    )


def render() -> list[Path]:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    HTML_PATH.write_text(build_html(), encoding="utf-8")
    paths: list[Path] = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1080, "height": 1350}, device_scale_factor=2)
        page.goto(HTML_PATH.as_uri())
        page.evaluate("document.fonts.ready")
        page.wait_for_timeout(600)
        overflow = page.evaluate(
            """() => {
              const bad = [];
              document.querySelectorAll('section.slide').forEach((slide, i) => {
                const limit = slide.getBoundingClientRect().bottom - 44;
                slide.querySelectorAll('.foot, table, .note, .pcard, h1, .lead, .bars, .qbox, .gauge, .quotes, .fact, .ruler, .ladder, .scheme, .route').forEach((el) => {
                  const r = el.getBoundingClientRect();
                  if (r.bottom > limit + 1 && !el.classList.contains('foot')) {
                    bad.push({slide: i+1, cls: el.className, bottom: Math.round(r.bottom), limit: Math.round(limit)});
                  }
                });
              });
              return bad;
            }"""
        )
        if overflow:
            print("OVERFLOW", json.dumps(overflow, ensure_ascii=False))
        sections = page.locator("section.slide")
        for i in range(sections.count()):
            raw = OUT_DIR / f"slide-{i+1:02d}-2x.png"
            sections.nth(i).screenshot(path=str(raw))
            im = Image.open(raw).convert("RGB")
            out = OUT_DIR / f"slide-{i+1:02d}.png"
            im.resize((1080, 1350), Image.Resampling.LANCZOS).save(out, "PNG")
            raw.unlink()
            paths.append(out)
        browser.close()
    return paths


def to_pdf(paths: list[Path]) -> None:
    doc = pymupdf.open()
    for png in paths:
        page = doc.new_page(width=1080, height=1350)
        page.insert_image(page.rect, filename=str(png))
    doc.save(str(OUT_PDF), garbage=4, deflate=True)
    doc.close()


def write_md() -> None:
    OUT_MD.write_text(
        """# Миллиметровка Ганна · вечер 30.12.2026

Данные EOD 29.12.2026. Цифры только из среза. Не является индивидуальной инвестиционной рекомендацией.

## 01 · Обложка

| Показатель | Значение |
|---|---|
| IMOEX | 2161,74 · +0,1% |
| Signal | LONG |
| Score | 0,51 · порог 0,50 |
| Diffusion | 1,3% |
| KST | около −84 |
| RUONIA | около 13,75–13,97% |

## 02 · Принг

| Показатель | Слово | Пояснение |
|---|---|---|
| Signal | LONG | формальный перевес акций |
| Score | 0,51 | порог 0,50 |
| KST | около −84 | Signal около −85 |
| Diffusion | узко | 1,3% |
| Money Flow | бычий | фильтр за лонг |
| IMOEX | 2161,74 | +0,1% · неделя ≈ −0,1% · YTD ≈ −21,6% |

## 03 · Три судьи

| Судья | Вес | Сегодня |
|---|---|---|
| KST | 55% | импульс в минусе |
| Money Flow | 20% | поток бычий |
| Diffusion | 25% | ширина узкая |

## 04 · IMOEX и KST

Цена чуть выше: 2161,74, +0,1%. KST около −84, под нулём. Signal около −85. На карточке схема ряда терминала без масштаба.

## 05 · KPI

| Показатель | Значение | Дата |
|---|---|---|
| IMOEX | 2161,74 | 29.12.2026 |
| RGBITR | 777,50 | 29.12.2026 |
| КБД 10Y | 17,29% | 25.12.2026 |
| RVI | 34,41 | 29.12.2026 |
| SBER | 274,34 | 29.12.2026 |

## 06 · Лестница

| Ratio | Last | SMA40 | Vs SMA |
|---|---|---|---|
| YDEX/SBER | 11,398 | 12,483 | ниже |
| OZON/YDEX | 1,106 | 0,941 | выше |
| VKCO/SBER | 0,830 | 0,641 | выше |

## 07 · Perf с 01.08.2024

| Тикер | Perf |
|---|---|
| OZON | +87,8% |
| SBER | +8,9% |
| YDEX | −9,5% |
| VKCO | −39,6% |

## 08 · RRG неделя

Координаты терминала на карточку не переносились. Метки W:

| Код | W | Согласие |
|---|---|---|
| FN | LEAD | BULL 3/3 |
| IT | LEAD | BULL 3/3 |
| CN | LEAD | BULL 2/3 |
| EU | LEAD | BEAR 2/3 |
| CH | IMPR | BEAR 2/3 |
| OG | LAG | BEAR 2/3 |
| MM | LAG | BEAR 2/3 |
| TN | LAG | BEAR 2/3 |
| TL | LAG | BULL 2/3 |

## 09 · SR MOEX

| # | Сектор | Score | Сигнал | Лидеры |
|---|---|---|---|---|
| 1 | IT | 1,39 | BUY+ | YDEX · OZON · POSI |
| 2 | Металлы | 1,09 | BUY | GMKN · CHMF · NLMK |
| 3 | Финансы | 0,80 | BUY | SBER · VTBR · TCSG |
| 4 | Электроэнергетика | 0,54 | HOLD | IRAO · HYDR · FEES |
| 5 | Химия | 0,15 | HOLD | PHOR · AKRN · NKNC |
| 6 | Нефтегаз | 0,09 | HOLD | LKOH · ROSN · GAZP |
| 7 | Потребсектор | −0,46 | HOLD | MGNT · X5 · LENT |
| 8 | Девелопмент | −0,93 | SELL | PIKK · SMLT · LSRG |
| 9 | Транспорт | −1,44 | SELL | AFLT · FLOT · NMTP |
| 10 | Телеком | −2,95 | SELL+ | MTSS · RTKM |

RUSFAR 13,72%.

## 10 · Ярдени

1 из 4 бычьих.

| Блок | Значение | Зона |
|---|---|---|
| Бум/спад | 72,57 | bear |
| E/P vs КБД | +0,25 | neutral |
| М2−ИПЦ | +4,61 | neutral |
| Ширина | 0,0785 | bull |

## 11–12 · Минервини

| Тикер | Счёт | RS |
|---|---|---|
| CNRU | 7/8 · VCP | 97 |
| POSI | 7/8 | 94 |
| LKOH | 6/8 | 89 |
| OZON | 6/8 | 92 |
| VKCO | 6/8 | 100 |

## 13 · P/S

PLZL P/S ≈ 1,59 · пол ряда ≈ 3,02 · ≈ 53% пола.

## 14 · Холодильник

1. Принг — LONG формальный, Diffusion 1,3%.
2. Лестница — OZON/YDEX выше SMA; SBER сильнее YDEX.
3. RRG — финансы LEAD, сырьё LAG.
4. Ярдени — 1 из 4 бычьих.
5. Минервини — CNRU 7/8 + VCP.
6. P/S — PLZL около 53% своего пола.

#акции #обзоррынка #ОФЗ #вечернийсрез
""",
        encoding="utf-8",
    )


def main() -> None:
    paths = render()
    to_pdf(paths)
    write_md()
    print(OUT_PDF, OUT_PDF.stat().st_size, "slides", len(paths))


if __name__ == "__main__":
    main()
