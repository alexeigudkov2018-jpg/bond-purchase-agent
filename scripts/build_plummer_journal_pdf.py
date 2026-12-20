#!/usr/bin/env python3
"""PDF журнала Пламмера из reports/ + notes/slices/*-journal.md (через HTML → Chrome)."""
from __future__ import annotations

import argparse
import html
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from moex_weekly_plummer_report import NAMES, TIER1, TIER2  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
SLICES = ROOT / "notes" / "slices"
CHROME = "/usr/local/bin/google-chrome"


def between(text: str, start: str, end: str) -> str:
    i = text.find(start)
    if i < 0:
        return ""
    i += len(start)
    j = text.find(end, i) if end else len(text)
    return text[i:j].strip()


def md_table_to_html(block: str) -> str:
    lines = [ln.strip() for ln in block.splitlines() if ln.strip().startswith("|")]
    if len(lines) < 2:
        return f"<pre>{html.escape(block)}</pre>"
    rows = []
    for i, ln in enumerate(lines):
        if re.match(r"^\|[-\s|]+\|$", ln):
            continue
        cells = [c.strip() for c in ln.strip("|").split("|")]
        tag = "th" if i == 0 else "td"
        rows.append("<tr>" + "".join(f"<{tag}>{html.escape(c)}</{tag}>" for c in cells) + "</tr>")
    return "<table>" + "".join(rows) + "</table>"


def prose_to_html(block: str) -> str:
    out = []
    for para in block.split("\n\n"):
        para = para.strip()
        if not para:
            continue
        if para.startswith("|"):
            out.append(md_table_to_html(para))
        elif para.startswith("- "):
            items = [ln[2:].strip() for ln in para.splitlines() if ln.startswith("- ")]
            out.append("<ul>" + "".join(f"<li>{html.escape(x)}</li>" for x in items) + "</ul>")
        else:
            out.append(f"<p>{html.escape(para)}</p>")
    return "\n".join(out)


def img_tag(path: Path, alt: str) -> str:
    if not path.exists():
        return f"<p><em>Нет файла: {html.escape(str(path))}</em></p>"
    uri = path.resolve().as_uri()
    return f'<figure><img src="{uri}" alt="{html.escape(alt)}"><figcaption>{html.escape(alt)}</figcaption></figure>'


def build_html(date: str) -> Path:
    tickers = TIER1 + TIER2
    out_html = SLICES / f"{date}-plummer-journal.html"
    body = []
    body.append(f"<h1>Журнал Пламмера MOEX — {html.escape(date)}</h1>")
    body.append("<p>Недельные свечи MOEX ISS · памятка Пламмера · 58 тикеров.</p>")
    body.append("<nav><ul>")
    for t in tickers:
        body.append(f'<li><a href="#t-{t.lower()}">{html.escape(t)}</a></li>')
    body.append("</ul></nav>")
    for t in tickers:
        md_path = REPORTS / f"{t}_{date}.md"
        name = NAMES.get(t, t)
        body.append(f'<section class="ticker" id="t-{t.lower()}">')
        body.append(f"<h2>{html.escape(t)} — {html.escape(name)}</h2>")
        if not md_path.exists():
            body.append("<p><em>Отчёт не найден</em></p></section>")
            continue
        text = md_path.read_text(encoding="utf-8")
        body.append("<h3>Слайд 1 — цикл 0–C</h3>")
        body.append(img_tag(REPORTS / f"{t}_{date}_plummer.png", f"{t} — разметка"))
        b1 = between(text, "## Часть 1. Паттерн вибрации Пламмера\n\n", "## Часть 2.")
        b1 = re.sub(r"!\[Пламмер\]\([^)]+\)\s*", "", b1)
        body.append(prose_to_html(b1))
        body.append("<h3>Слайд 2 — Фибоначчи</h3>")
        body.append(img_tag(REPORTS / f"{t}_{date}_fibo.png", f"{t} — Фибо"))
        b2 = between(text, "## Часть 2. Сетка Фибоначчи (тот же цикл, без каналов)\n\n", "## Часть 3.")
        b2 = re.sub(r"!\[Фибоначчи\]\([^)]+\)\s*", "", b2)
        body.append(prose_to_html(b2))
        fund = between(text, "## Часть 3. Фундаментальный обзор\n\n", "---")
        if fund:
            body.append("<h3>Фундаментал (выдержка)</h3>")
            body.append(prose_to_html("\n\n".join(fund.splitlines()[:12])))
        body.append("</section>")
    body.append("<footer><p><em>Материал не является индивидуальной инвестиционной рекомендацией.</em></p></footer>")
    css = """
    @page { size: A4 landscape; margin: 12mm; }
    body { font-family: "DejaVu Sans", Arial, sans-serif; font-size: 11pt; color: #111; }
    h1 { font-size: 20pt; }
    h2 { page-break-before: always; margin-top: 0; border-bottom: 2px solid #1565c0; padding-bottom: 4px; }
    h3 { color: #333; margin-top: 14px; }
    nav ul { columns: 4; font-size: 9pt; }
    section.ticker { page-break-after: always; }
    figure { margin: 8px 0; text-align: center; }
    figure img { max-width: 100%; max-height: 420px; object-fit: contain; }
    figcaption { font-size: 9pt; color: #555; }
    table { border-collapse: collapse; margin: 8px 0; font-size: 10pt; }
    th, td { border: 1px solid #ccc; padding: 4px 8px; }
    th { background: #f5f5f5; }
    footer { margin-top: 24px; font-size: 9pt; }
    """
    doc = f"""<!DOCTYPE html><html lang="ru"><head><meta charset="utf-8">
    <title>Журнал Пламмера {html.escape(date)}</title>
    <style>{css}</style></head><body>{"".join(body)}</body></html>"""
    out_html.write_text(doc, encoding="utf-8")
    return out_html


def html_to_pdf(html_path: Path, pdf_path: Path) -> None:
    cmd = [
        CHROME,
        "--headless=new",
        "--disable-gpu",
        "--no-sandbox",
        "--disable-dev-shm-usage",
        "--run-all-compositor-stages-before-draw",
        "--virtual-time-budget-for-load=60000",
        f"--print-to-pdf={pdf_path.resolve()}",
        html_path.resolve().as_uri(),
    ]
    subprocess.run(cmd, check=True, timeout=900)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--date", default="2026-12-20")
    args = p.parse_args()
    html_path = build_html(args.date)
    pdf_path = SLICES / f"{args.date}-plummer-journal.pdf"
    html_to_pdf(html_path, pdf_path)
    print(pdf_path)


if __name__ == "__main__":
    main()