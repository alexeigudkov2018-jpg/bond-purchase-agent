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
        <p class="hint">Пять синхронизированных панелей: цена, True Seasonal DETREND(1)/DETREND(10), Money Flow Index и динамическая панель. Вердикт = сезонность + деньги + WillVal. Не совет.</p>
      </div>
      <div class="lw-controls">
        <label for="lwDynamicSelect">5-я панель</label>
        <select id="lwDynamicSelect">
          <option value="willtrend">WillTrend (цена)</option>
          <option value="willval">WillVal</option>
          <option value="vixfix">VIXFIX</option>
          <option value="pinch">Pinch / Paunch</option>
          <option value="cycle">Cycle Forecast</option>
          <option value="mfi">Money Flow Index</option>
        </select>
      </div>
    </div>
    <div id="lwTickers" class="lw-tickers"></div>
    <div class="lw-pane">
      <div class="lw-pane-h"><span>Цена OHLC</span><span id="lwPriceMeta">панель 1</span></div>
      <div class="lw-chart" id="lwPrice"></div>
    </div>
    <div class="lw-pane">
      <div class="lw-pane-h"><span>True Seasonal · DETREND(1г)</span><span>панель 2</span></div>
      <div class="lw-chart" id="lwSeason1"></div>
    </div>
    <div class="lw-pane">
      <div class="lw-pane-h"><span>True Seasonal · DETREND(10л)</span><span>панель 3</span></div>
      <div class="lw-chart" id="lwSeason10"></div>
    </div>
    <div class="lw-pane">
      <div class="lw-pane-h"><span>Money Flow Index (14)</span><span>панель 4</span></div>
      <div class="lw-chart" id="lwMfi"></div>
    </div>
    <div class="lw-pane">
      <div class="lw-pane-h"><span id="lwDynamicLabel">WillTrend</span><span>панель 5</span></div>
      <div class="lw-chart" id="lwDynamic"></div>
      <p id="lwCycleNote"></p>
    </div>
    <div id="lwVerdict">
      <div class="lw-verdict-k">Вердикт системы</div>
      <div class="lw-verdict-v">Выберите тикер — сводка появится здесь.</div>
    </div>
  </div>
</section>
<!-- LARRY_WILLIAMS_TAB_END -->
'''

TAB_HOOK = (
    '  if (id === "larry" && window.LarryWilliams) {\n'
    "    requestAnimationFrame(() => {\n"
    "      LarryWilliams.ensureCharts();\n"
    "      LarryWilliams.renderTicker(LarryWilliams.currentTicker || currentTicker || \"SBER\");\n"
    "    });\n"
    "  }\n"
)


def _strip_block(text: str, begin: str, end: str) -> str:
    pattern = re.compile(
        re.escape(begin) + r".*?" + re.escape(end) + r"\n?",
        re.DOTALL,
    )
    return pattern.sub("", text)


def _inline_js() -> str:
    source = JS_PATH.read_text(encoding="utf-8")
    source = source.replace("</script>", "<\\/script>").replace("</Script>", "<\\/Script>")
    return (
        "<!-- LARRY_WILLIAMS_SCRIPT_BEGIN -->\n"
        f"<script>\n{source}\n</script>\n"
        "<!-- LARRY_WILLIAMS_SCRIPT_END -->\n"
    )


def _inline_css() -> str:
    css = CSS_PATH.read_text(encoding="utf-8")
    return (
        "<!-- LARRY_WILLIAMS_CSS_BEGIN -->\n"
        f"<style>\n{css}\n</style>\n"
        "<!-- LARRY_WILLIAMS_CSS_END -->\n"
    )


def inject(path: Path) -> None:
    if not path.exists():
        raise FileNotFoundError(path)
    if not JS_PATH.exists() or not CSS_PATH.exists():
        raise FileNotFoundError("larry-williams.js / larry-williams.css missing at repo root")

    html = path.read_text(encoding="utf-8")
    html = _strip_block(html, "<!-- LARRY_WILLIAMS_CSS_BEGIN -->", "<!-- LARRY_WILLIAMS_CSS_END -->")
    html = _strip_block(html, "<!-- LARRY_WILLIAMS_TAB_BEGIN -->", "<!-- LARRY_WILLIAMS_TAB_END -->")
    html = _strip_block(html, "<!-- LARRY_WILLIAMS_SCRIPT_BEGIN -->", "<!-- LARRY_WILLIAMS_SCRIPT_END -->")
    html = _strip_block(html, "<!-- LARRY_WILLIAMS_TAB_HOOK_BEGIN -->", "<!-- LARRY_WILLIAMS_TAB_HOOK_END -->")

    # CSS before </style> of main block or before </head>
    if "</head>" in html:
        html = html.replace("</head>", _inline_css() + "</head>", 1)
    else:
        html = _inline_css() + html

    # Tab button
    if 'data-tab="larry"' not in html:
        if 'data-tab="almanac"' in html:
            html = html.replace(
                '<button type="button" data-tab="almanac">5. Сводка Альманаха</button>',
                '<button type="button" data-tab="almanac">5. Сводка Альманаха</button>\n' + TAB_BUTTON.rstrip("\n"),
                1,
            )
        elif "</nav>" in html:
            html = html.replace("</nav>", TAB_BUTTON + "</nav>", 1)

    # Tab section before footer or before last </section> close area
    if 'id="tab-larry"' not in html:
        if '<footer' in html:
            html = html.replace("<footer", TAB_HTML + "\n<footer", 1)
        elif "</body>" in html:
            html = html.replace("</body>", TAB_HTML + "\n</body>", 1)

    # Tab switch hook
    hook = (
        "<!-- LARRY_WILLIAMS_TAB_HOOK_BEGIN -->\n"
        + TAB_HOOK
        + "<!-- LARRY_WILLIAMS_TAB_HOOK_END -->\n"
    )
    marker = 'if (id === "candles" && currentTicker)'
    if "LarryWilliams.ensureCharts" not in html and marker in html:
        html = html.replace(marker, hook + marker, 1)
    elif "LarryWilliams.ensureCharts" not in html and 'data-tab="' in html:
        # Fallback: inject before resizeAllCharts boot if present
        html = html.replace("renderKpi();", hook + "renderKpi();", 1)

    # Script before </body>
    if "</body>" in html:
        html = html.replace("</body>", _inline_js() + "</body>", 1)
    else:
        html += "\n" + _inline_js()

    path.write_text(html, encoding="utf-8")
    print(f"injected Larry Williams → {path.relative_to(ROOT)} ({path.stat().st_size} bytes)")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--target",
        action="append",
        default=[],
        help="HTML file to patch (repeatable). Defaults: dashboard.html and index.html if present.",
    )
    args = parser.parse_args()
    targets = [ROOT / t for t in args.target] if args.target else []
    if not targets:
        for name in ("dashboard.html", "index.html"):
            p = ROOT / name
            if p.exists():
                targets.append(p)
    if not targets:
        raise SystemExit("no dashboard.html / index.html to patch")
    for path in targets:
        inject(path)


if __name__ == "__main__":
    main()
