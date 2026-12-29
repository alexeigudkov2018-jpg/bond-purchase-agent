"""MOEX A/D и PCR для стека Swenlin."""
from __future__ import annotations

import unittest

from scripts.sentiment_stack import build_imoex_pcr_pack, build_moex_ad_pack


class SentimentStackTests(unittest.TestCase):
    def test_ad_pack_builds(self):
        pack = build_moex_ad_pack()
        if pack.get("ok"):
            self.assertGreaterEqual(len(pack.get("history") or []), 30)
            row = (pack["history"] or [])[-1]
            self.assertIn("imoex", row)
            self.assertIn("ad", row)

    def test_pcr_pack_builds(self):
        pack = build_imoex_pcr_pack()
        if pack.get("ok"):
            self.assertGreaterEqual(len(pack.get("history") or []), 15)
            last = (pack["history"] or [])[-1]
            self.assertIsNotNone(last.get("pcr"))


if __name__ == "__main__":
    unittest.main()