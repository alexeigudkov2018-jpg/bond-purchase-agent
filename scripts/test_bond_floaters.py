"""Минимальные тесты данных флоатеров AAA/AA."""

from __future__ import annotations

import csv
import tempfile
import unittest
from pathlib import Path

from scripts.bond_floaters_data import (
    append_floaters_daily,
    load_ratings,
    load_rates,
    update_rates_from_cbr,
)

ROOT = Path(__file__).resolve().parents[1]


class BondFloatersDataTests(unittest.TestCase):
    def test_ratings_csv_schema(self):
        path = ROOT / "data" / "bonds" / "ratings.csv"
        self.assertTrue(path.exists())
        rows = load_ratings(path)
        self.assertGreaterEqual(len(rows), 10)
        need = {"issuer_key", "issuer_name", "acra", "expert_ra", "forecast", "updated_at"}
        self.assertTrue(need.issubset(set(rows[0].keys())))
        keys = {r["issuer_key"] for r in rows}
        for must in ("sber", "vtb", "gazprom", "lukoil"):
            self.assertIn(must, keys)

    def test_update_rates_from_key_events(self):
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            events = t / "events.csv"
            events.write_text(
                "date,rate_old,rate_new,decision,source_url\n"
                "2026-07-27,14.25,14,cut,https://example\n",
                encoding="utf-8",
            )
            rates_path = t / "rates.csv"
            out = update_rates_from_cbr(rates_path=rates_path, key_events_path=events, ruonia_fallback=15.5)
            self.assertEqual(out["key_rate"], 14.0)
            self.assertEqual(out["ruonia_avg"], 15.5)
            loaded = load_rates(rates_path)
            self.assertEqual(loaded["key_rate"], 14.0)

    def test_append_dedupes_date_secid(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "floaters_daily.csv"
            append_floaters_daily(
                [{"date": "2026-01-01", "SECID": "RU000A123", "SHORTNAME": "A", "ytm": 16.0}],
                path=path,
            )
            append_floaters_daily(
                [{"date": "2026-01-01", "SECID": "RU000A123", "SHORTNAME": "A2", "ytm": 17.0}],
                path=path,
            )
            with path.open(encoding="utf-8", newline="") as fh:
                rows = list(csv.DictReader(fh))
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["ytm"], "17.0")


if __name__ == "__main__":
    unittest.main()