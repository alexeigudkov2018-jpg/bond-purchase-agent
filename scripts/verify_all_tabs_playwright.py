#!/usr/bin/env python3
"""Smoke: все 17 вкладок терминала открываются без JS-фатала."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ART = Path("/opt/cursor/artifacts")

TABS = [
    ("macro", "1. Макро-Радар"),
    ("candles", "2. Свечи"),
    ("ofz", "3. ОФЗ"),
    ("ps", "4. P/S"),
    ("fractions", "5. SR MOEX"),
    ("almanac", "6. Альманах"),
    ("larry", "7. Ларри"),
    ("bonds", "8. Облигации"),
    ("rrg", "9. RRG"),
    ("risk", "10. Лестница"),
    ("credit", "11. Кредит"),
    ("indices", "12. Индексы"),
    ("sentiment", "13. Настроение"),
    ("chartlab", "14. Конструктор"),
    ("calc", "15. Калькуляторы"),
    ("masters", "16. Эталоны"),
    ("fundamentals", "17. Фундаментал"),
]


def main() -> int:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("playwright missing", file=sys.stderr)
        return 1

    ART.mkdir(parents=True, exist_ok=True)
    url = f"file://{ROOT / 'index.html'}"
    errors: list[str] = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        page.goto(url, wait_until="load", timeout=180_000)
        page.wait_for_timeout(5000)

        for tab_id, label in TABS:
            btn = page.locator(f'button[data-tab="{tab_id}"]')
            if not btn.count():
                errors.append(f"missing tab button {tab_id}")
                continue
            btn.click()
            page.wait_for_timeout(1500)
            panel = page.locator(f"#tab-{tab_id}")
            if not panel.count():
                errors.append(f"missing panel tab-{tab_id}")
            elif not panel.evaluate("el => el.classList.contains('active')"):
                errors.append(f"panel not active: {tab_id}")

        path = ART / "all-tabs-smoke.png"
        page.screenshot(path=str(path), full_page=False)
        browser.close()

    if errors:
        print("FAIL", *errors, sep="\n")
        return 1
    print("ok: all", len(TABS), "tabs", path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())