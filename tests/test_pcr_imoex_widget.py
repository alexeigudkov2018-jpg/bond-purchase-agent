"""Smoke checks for PCR widget toolbar markup (no browser)."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "pcr-imoex-widget.js"


def test_pcr_widget_toolbar_has_modes_and_actions():
    text = JS.read_text(encoding="utf-8")
    assert 'data-mode="osc"' in text
    assert 'data-mode="hist"' in text
    assert 'data-mode="vol"' in text
    assert "Объёмы Put/Call" in text
    assert 'data-act="undo"' in text
    assert 'data-act="clear"' in text
    assert "drawPcrBarHist" in text
    assert "resetLayout" in text