"""Macro Radar payload: OFZ curve history + key-rate step series."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import build_dashboard as bd  # noqa: E402


def test_ofz_curve_history_has_slope():
    hist = bd.build_ofz_curve_history()
    assert len(hist) > 100
    last = hist[max(hist)]
    assert "t_2y" in last and "t_10y" in last
    # Current high-rate regime: classic fixed OFZ 2y near teens
    sample = hist.get("2026-11-20") or last
    assert 5 < sample["t_2y"] < 25
    assert 5 < sample["t_10y"] < 25


def test_key_rate_series_steps():
    series = bd.build_key_rate_series()
    assert len(series) > 200
    assert series.get("2026-07-27") == 14.0 or series.get("2026-07-28") == 14.0
    # Before first hike from 4.25
    early = [v for d, v in series.items() if d < "2021-03-22"]
    if early:
        assert min(early) <= 4.5


def test_macro_radar_payload_shape():
    series = bd.load_index_series()
    curve = bd.load_curve()
    bars, _ = bd.load_bars(["IMOEX", "RGBI", "USDRUBF", "CNYRUBF"])
    pack = bd.build_macro_radar_payload(series, bars, curve)
    assert pack["rgbi"]
    assert pack["imoex"]
    assert pack["keyRate"]
    assert pack["curve"]["slope"]
    assert pack["curve"]["latest"]
    assert pack.get("curve", {}).get("historySize", 0) > 100
    assert pack["usdrub"]
    assert abs(sum(pack["weights"].values()) - 1.0) < 1e-9
