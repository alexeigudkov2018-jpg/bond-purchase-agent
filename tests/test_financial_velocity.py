"""Financial Velocity CSV + dashboard payload."""
from __future__ import annotations

import csv
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]


def test_financial_velocity_payload_from_fixture(tmp_path: Path, monkeypatch) -> None:
    from scripts import financial_velocity as fv

    csv_path = tmp_path / "financial_velocity.csv"
    rows = []
    for i, month in enumerate(pd.date_range("2021-01-01", periods=24, freq="MS")):
        rows.append(
            {
                "month": month.strftime("%Y-%m"),
                "m2_bn": 50000 + i * 100,
                "gdp_nominal_bn": 120000,
                "v_macro": 2.4,
                "v_macro_yoy": 1.0 + i * 0.1,
                "v_macro_yoy_smooth": 1.0 + i * 0.08,
                "gdp_yoy": 5.0,
                "stock_turnover_bn": 800,
                "imoex_proxy_bn": 30,
                "fin_liquidity_ratio": 0.02,
                "fin_pring_composite": 10.0 + i * 0.2,
                "fin_pring_net": 5.0 + i * 0.15,
            }
        )
    with csv_path.open("w", encoding="utf-8", newline="") as fh:
        fh.write("# updated_at=2026-01-01 phase=2\n")
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    monkeypatch.setattr(fv, "OUT_CSV", csv_path)
    payload = fv.build_dashboard_payload(refresh=False)
    assert payload.get("ok") is True
    assert len(payload.get("series") or []) == 24
    assert payload.get("verdict", {}).get("phase_id") in (0, 1, 2, 3, 4)


def test_classify_phase_import() -> None:
    from scripts.financial_velocity import _classify_phase

    assert _classify_phase(0.5, 1.0, None)[0] == 1
    assert _classify_phase(0.2, 3.0, None)[0] == 2


def test_inflation_and_m2_brake() -> None:
    from scripts.financial_velocity import _commodity_cpi, _inflation_chain, _m2_brake

    chain = _inflation_chain(20.0, 1.0, 4.0, 5.0)
    assert chain["stage"] == "золото ведёт"
    low = _commodity_cpi(-2.0, 10.0)
    assert low["spread"] is not None and low["spread"] < -8
    brake = _m2_brake(4.0, 8.0)
    assert brake["braking"] is True
    assert "денежная масса" in brake["text"].lower() or "Денежная масса" in brake["text"]


def test_destination_plain_russian() -> None:
    from scripts.financial_velocity import _destination

    name, hint = _destination(1200, 780, 170, 0, 0.05)
    assert name == "акции"
    assert "TQBR" not in hint
    assert "Fin/M2" not in hint
    assert "акциями" in hint
    assert "Доля биржи в деньгах страны" in hint
    assert "56%" in hint or "оборот" in hint
    ofz, ofz_hint = _destination(100, 800, 50, 10, 0.30)
    assert ofz == "ОФЗ"
    assert "TQOB" not in ofz_hint
    assert "высокая" in ofz_hint