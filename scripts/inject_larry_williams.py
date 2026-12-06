#!/usr/bin/env python3
"""Inject Larry Williams tab assets into dashboard.html / index.html.

Idempotent: re-running replaces previous injected blocks marked with
LARRY_WILLIAMS_* comments.

Usage:
  python3 scripts/inject_larry_williams.py
  python3 scripts/inject_larry_williams.py --target dashboard.html
  python3 scripts/inject_larry_williams.py --target index.html
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
JS_PATH = ROOT / "larry-williams.js"
CSS_PATH = ROOT / "larry-williams.css"

TAB_BUTTON = (
    '  <button type="button" data-tab="larry">6. Индикаторы Ларри Уильямса</button>\n'
)

TAB_HTML = r'''<!-- LARRY_WILLIAMS_TAB_BEGIN -->
<section class="panel" id="tab-larry">
  <div class="lw-board">
    <div class="lw-head">
      <div>
        <h2>Индикаторы Ларри Уильямса</h2>
        <p class="hint">Сканер + панели по тикеру + MOEX A/D по вселенной акций терминала. Не совет.</p>
      </div>
      <div class="lw-controls">
        <label for="lwDynamicSelect">5-я панель</label>
        <select id="lwDynamicSelect">
          <option value="willtrend">WillTrend (цена)</option>
          <option value="vixfix">VIXFIX</option>
          <option value="wad">WAD (A/D цены)</option>
          <option value="pinch">Pinch / Paunch</option>
          <option value="willval">WillVal</option>
          <option value="cycle">Cycle Forecast</option>
          <option value="mfi">Money Flow Index</option>
        </select>
      </div>
    </div>
    <details class="lw-howto">
      <summary>Как читать индикаторы</summary>
      <ul>
        <li><strong>WillTrend</strong> — typical price на шкале цены; смотреть, где close относительно линии.</li>
        <li><strong>True Seasonal DETREND(1г / 10л)</strong> — сезонная волна по календарю после снятия тренда; 10л сглаженнее.</li>
        <li><strong>MFI(14)</strong> — денежный поток 0–100; &lt;20 перепроданность, &gt;80 перекупленность.</li>
        <li><strong>VIXFIX</strong> — (макс. close за 22 − Low) / макс. close × 100; пики = «страх».</li>
        <li><strong>WAD (A/D цены)</strong> — кумулятив Williams Accumulation/Distribution по OHLC тикера (без объёма). Дивергенция с ценой важнее уровня.</li>
        <li><strong>WillVal</strong> — где close в 20-дневном диапазоне хай–лоу (0–100).</li>
        <li><strong>Pinch / Paunch</strong> — сжатие BB внутри KC / импульс после сжатия.</li>
        <li><strong>Cycle Forecast</strong> — доминирующий лаг цикла по цене.</li>
        <li><strong>MOEX A/D</strong> — кумулятив advances−declines по акциям терминала (не NYSE). Дивергенции с индексом/тикером.</li>
      </ul>
    </details>
    <div class="lw-scanner-bar">
      <button type="button" id="lwScanBtn">Сканировать все тикеры</button>
      <span id="lwScanStatus">Сигналы: не сканировано</span>
    </div>
    <div id="lwTickers" class="lw-tickers" hidden></div>
    <div class="lw-signal-wrap">
      <table class="lw-signal-table" id="lwSignalTable">
        <thead>
          <tr><th>Тикер</th><th>Сигнал</th><th>Статус</th><th>MFI</th></tr>
        </thead>
        <tbody id="lwSignalBody"></tbody>
      </table>
    </div>
    <div class="lw-pane-toggles" id="lwPaneToggles">
      <span class="lw-pane-toggles-label">Панели:</span>
      <label><input type="checkbox" data-lw-pane="season1" checked> Сезонность 1г</label>
      <label><input type="checkbox" data-lw-pane="season10" checked> Сезонность 10л</label>
      <label><input type="checkbox" data-lw-pane="mfi" checked> Money Flow</label>
      <label><input type="checkbox" data-lw-pane="dynamic" checked> 5-я панель</label>
      <label><input type="checkbox" data-lw-pane="breadth" checked> MOEX A/D</label>
    </div>
    <div class="lw-pane" data-lw-pane="price">
      <div class="lw-pane-h"><span>Цена OHLC</span><span id="lwPriceMeta">панель 1</span></div>
      <div class="lw-chart" id="lwPrice"></div>
    </div>
    <div class="lw-pane" data-lw-pane="season1">
      <div class="lw-pane-h"><span>True Seasonal · DETREND(1г)</span><span>панель 2</span></div>
      <div class="lw-chart" id="lwSeason1"></div>
    </div>
    <div class="lw-pane" data-lw-pane="season10">
      <div class="lw-pane-h"><span>True Seasonal · DETREND(10л)</span><span>панель 3</span></div>
      <div class="lw-chart" id="lwSeason10"></div>
    </div>
    <div class="lw-pane" data-lw-pane="mfi">
      <div class="lw-pane-h"><span>Money Flow Index (14)</span><span>панель 4</span></div>
      <div class="lw-chart" id="lwMfi"></div>
    </div>
    <div class="lw-pane" data-lw-pane="dynamic">
      <div class="lw-pane-h"><span id="lwDynamicLabel">WillTrend</span><span>панель 5</span></div>
      <div class="lw-chart" id="lwDynamic"></div>
      <p id="lwCycleNote" class="lw-pane-note"></p>
    </div>
    <div class="lw-pane" data-lw-pane="breadth">
      <div class="lw-pane-h"><span>MOEX Advance/Decline</span><span id="lwBreadthMeta">панель 6</span></div>
      <div class="lw-chart" id="lwBreadth"></div>
      <p id="lwBreadthNote" class="lw-pane-note"></p>
    </div>
    <div id="lwVerdict" class="lw-verdict lw-verdict--wait" data-tone="wait">
      <div class="lw-verdict-badge" id="lwVerdictBadge">ЖДАТЬ</div>
      <div class="lw-verdict-k" id="lwVerdictTitle">Вердикт системы</div>
      <div class="lw-verdict-v" id="lwVerdictDetail">Выберите тикер — сводка появится здесь.</div>
    </div>
  </div>
</section>
<!-- LARRY_WILLIAMS_TAB_END -->
'''

TAB_HOOK = (
    '  if (id === "larry" && window.LarryWilliams) {\n'
    "    requestAnimationFrame(() => {\n"
    "      LarryWilliams.ensureCharts();\n"
    "      const list = (DATA.candles && DATA.candles.tickers) || [];\n"
    '      LarryWilliams.renderTicker(LarryWilliams.currentTicker || list[0] || "SBER");\n'
    "    });\n"
    "  }\n"
)


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def inject_into(target: Path) -> None:
    if not target.exists():
        raise SystemExit(f"missing {target}")
    html = _read(target)
    js = _read(JS_PATH)
    css = _read(CSS_PATH)

    # Tab button
    if 'data-tab="larry"' not in html:
        html = html.replace(
            "</nav>",
            TAB_BUTTON + "</nav>",
            1,
        ) if "</nav>" in html else html.replace(
            'data-tab="ps"',
            'data-tab="ps"',
        )

    # Replace or insert tab HTML
    if "LARRY_WILLIAMS_TAB_BEGIN" in html:
        html = re.sub(
            r"<!-- LARRY_WILLIAMS_TAB_BEGIN -->.*?<!-- LARRY_WILLIAMS_TAB_END -->",
            TAB_HTML.strip(),
            html,
            count=1,
            flags=re.S,
        )
    else:
        html = html.replace("<footer", TAB_HTML + "\n<footer", 1)

    # CSS: rules only into existing style
    css_block = f"/* LARRY_WILLIAMS_CSS_BEGIN */\n{css}\n/* LARRY_WILLIAMS_CSS_END */"
    if "LARRY_WILLIAMS_CSS_BEGIN" in html:
        html = re.sub(
            r"/\* LARRY_WILLIAMS_CSS_BEGIN \*/.*?/\* LARRY_WILLIAMS_CSS_END \*/",
            lambda _m: css_block,
            html,
            count=1,
            flags=re.S,
        )
    else:
        html = html.replace("</style>", css_block + "\n</style>", 1)

    # JS
    js_block = f"<!-- LARRY_WILLIAMS_SCRIPT_BEGIN -->\n<script>\n{js}\n</script>\n<!-- LARRY_WILLIAMS_SCRIPT_END -->"
    if "LARRY_WILLIAMS_SCRIPT_BEGIN" in html:
        html = re.sub(
            r"<!-- LARRY_WILLIAMS_SCRIPT_BEGIN -->.*?<!-- LARRY_WILLIAMS_SCRIPT_END -->",
            lambda _m: js_block,
            html,
            count=1,
            flags=re.S,
        )
    else:
        html = html.rstrip() + "\n" + js_block + "\n"

    if "LarryWilliams.ensureCharts" not in html and "openTab" in html:
        # best-effort hook — build_dashboard embeds its own
        pass

    target.write_text(html, encoding="utf-8")
    print(f"injected Larry Williams into {target}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--target", action="append", default=[])
    args = parser.parse_args()
    targets = [Path(t) for t in args.target] if args.target else [ROOT / "dashboard.html", ROOT / "index.html"]
    for t in targets:
        inject_into(t if t.is_absolute() else ROOT / t)


if __name__ == "__main__":
    main()
