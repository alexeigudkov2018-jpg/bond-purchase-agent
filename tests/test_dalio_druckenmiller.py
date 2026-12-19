"""Dalio 4-regime matrix and Druckenmiller liquidity turn."""

from __future__ import annotations

import unittest

from scripts.dalio_druckenmiller import (
    DRUCK_SQUEEZE,
    DRUCK_TURN,
    build_dalio_druckenmiller,
)


def _series(values, start="2026-01-01"):
    rows = []
    for i, value in enumerate(values):
        rows.append({"d": f"2026-01-{i + 1:02d}" if i < 28 else f"2026-02-{i - 27:02d}", "v": value})
    return rows


class DalioDruckenmillerTests(unittest.TestCase):
    def _payloads(self, *, credit, boom, boom_sma, bei, cpi, excess, spread, composite):
        yardeni = {
            "history": {
                "cpi": [{"month": f"2026-{i + 1:02d}", "cpi_yoy": v} for i, v in enumerate(cpi)],
                "m2": [
                    {"month": f"2026-{i + 1:02d}", "m2_yoy": excess[i] + cpi[min(i, len(cpi) - 1)]}
                    for i in range(len(excess))
                ],
            },
            "indicators": [
                {
                    "id": "boom_bust",
                    "vs_sma50": boom[-1] - boom_sma,
                    "chart": {
                        "series": [{"d": f"2026-11-{i + 1:02d}", "v": v} for i, v in enumerate(boom)],
                        "sma50": [{"d": "2026-11-28", "v": boom_sma}],
                    },
                },
                {"id": "money_fountain", "chart": {"bars": []}},
            ],
        }
        pulse = {
            "indicators": [
                {
                    "id": "credit_impulse",
                    "chart": {"bars": [{"d": f"2026-{i + 1:02d}", "v": v} for i, v in enumerate(credit)]},
                },
                {
                    "id": "breakeven",
                    "chart": {"bei": [{"d": f"2026-10-{i + 1:02d}", "v": v} for i, v in enumerate(bei)]},
                },
                {
                    "id": "rate_expectations",
                    "chart": {"series": _series(spread)},
                },
            ]
        }
        comp = {
            "as_of": "2026-12-18",
            "latest": {"value": composite[-1], "regime": "bear" if composite[-1] < 35 else "neutral"},
            "series": [{"d": f"2026-11-{i + 1:02d}", "composite": v} for i, v in enumerate(composite)],
        }
        return yardeni, pulse, comp

    def test_stagflation_quadrant(self):
        y, p, c = self._payloads(
            credit=[-0.2, -0.8],
            boom=[80, 78, 74],
            boom_sma=79,
            bei=[8.0] * 10 + [8.4] * 12,
            cpi=[6.5, 7.1],
            excess=[6.0, 5.2, 4.8],
            spread=[0.1] * 41,
            composite=[40] * 20 + [30] * 21,
        )
        pack = build_dalio_druckenmiller(y, p, c)
        self.assertTrue(pack["ok"])
        self.assertEqual(pack["growth"]["direction"], "down")
        self.assertEqual(pack["inflation"]["direction"], "up")
        self.assertEqual(pack["quadrant"]["id"], 3)
        self.assertIn("LQDT", pack["quadrant"]["assets"])
        self.assertIn("GLDRUBF", pack["quadrant"]["assets"])

    def test_goldilocks_quadrant(self):
        y, p, c = self._payloads(
            credit=[-0.4, 0.3],
            boom=[70, 74, 82],
            boom_sma=76,
            bei=[9.0] * 10 + [8.2] * 12,
            cpi=[7.2, 6.6],
            excess=[4.0, 4.4, 5.1],
            spread=[0.4] * 20 + [0.1] * 21,
            composite=[40] * 20 + [48] * 21,
        )
        pack = build_dalio_druckenmiller(y, p, c)
        self.assertEqual(pack["quadrant"]["id"], 1)
        self.assertEqual(pack["quadrant"]["assets"][:2], ["SBER", "T"])

    def test_druckenmiller_turn_up_when_contraction_slows(self):
        # Composite still weak and falling, but the 20-session drop is smaller than the prior drop.
        composite = [50] * 10 + [42] * 20 + [36] * 10 + [32] * 11
        # 41 points: last vs 20 ago vs 40 ago.
        spread = [0.0] * 21 + [0.4] * 10 + [0.55] * 10
        y, p, c = self._payloads(
            credit=[-0.2, -0.9],
            boom=[80, 76, 71],
            boom_sma=78,
            bei=[8.2] * 22,
            cpi=[6.4, 6.5],
            excess=[6.4, 5.0, 4.7],
            spread=spread,
            composite=composite,
        )
        pack = build_dalio_druckenmiller(y, p, c)
        self.assertEqual(pack["druckenmiller"]["code"], "turn_up")
        self.assertEqual(pack["druckenmiller"]["label"], DRUCK_TURN)

    def test_druckenmiller_squeeze_when_contraction_accelerates(self):
        composite = [48] * 11 + [44] * 10 + [36] * 10 + [24] * 10
        spread = [0.0] * 21 + [0.1] * 10 + [0.8] * 10
        y, p, c = self._payloads(
            credit=[-0.1, -0.7],
            boom=[79, 75, 70],
            boom_sma=77,
            bei=[8.0] * 22,
            cpi=[6.2, 6.3],
            excess=[6.2, 5.4, 4.0],
            spread=spread,
            composite=composite,
        )
        pack = build_dalio_druckenmiller(y, p, c)
        self.assertEqual(pack["druckenmiller"]["code"], "squeeze")
        self.assertEqual(pack["druckenmiller"]["label"], DRUCK_SQUEEZE)


if __name__ == "__main__":
    unittest.main()
