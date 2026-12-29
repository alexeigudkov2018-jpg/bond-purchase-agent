"""Панель стратегии Принга живёт на вкладке индексов, без новой вкладки."""
from __future__ import annotations

import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class PringDashboardTests(unittest.TestCase):
    def test_payload_matches_imoex_close(self):
        payload = json.loads((ROOT / "data" / "derived" / "pring_strategy.json").read_text(encoding="utf-8"))
        self.assertEqual(payload["as_of"], payload["latest"]["as_of"])
        self.assertIn(payload["latest"]["signal"], {"LONG (акции)", "ЗАЩИТА: ОФЗ", "ЗАЩИТА: КЭШ"})
        self.assertNotIn("SHORT", payload["latest"]["signal"])
        self.assertEqual(payload["params"]["threshold"], 0.5)
        self.assertEqual(payload["weights"]["w_kst"], 0.55)
        weights = payload["weights"]
        self.assertAlmostEqual(weights["w_kst"] + weights["w_mf"] + weights["w_diff"], 1.0)
        self.assertEqual(payload["rate"]["id"], "ruonia")
        self.assertEqual(weights["w_kst"], 0.55)
        self.assertEqual(weights["w_mf"], 0.20)
        self.assertEqual(weights["w_diff"], 0.25)
        self.assertTrue(payload["backtest"].get("locked"))
        self.assertIn("2022", payload["disclaimer"])

    def test_sentiment_hub_on_indices_tab(self):
        js = (ROOT / "indices-stocks.js").read_text(encoding="utf-8")
        sh = (ROOT / "sentiment-hub.js").read_text(encoding="utf-8")
        self.assertIn("isSentimentHub", js)
        self.assertIn("isBpiHost", js)
        self.assertIn("isSentimentPositionHost", js)
        self.assertIn("isSentimentFearHost", js)
        self.assertIn("isSentimentPcrHost", js)
        self.assertIn("isSentimentAdHost", js)
        self.assertIn("data-sh-panel=\"pcr\"", js)
        self.assertIn('data-sh-panel="fear"', js)
        self.assertIn("SentimentHub.mount", js)
        self.assertIn("futoiSentiment", sh)
        self.assertIn("isSentimentVerdict", sh)
        draw = (ROOT / "chart-draw-overlay.js").read_text(encoding="utf-8")
        self.assertIn("ChartDrawOverlay", draw)

    def test_panel_stays_on_indices_tab(self):
        js = (ROOT / "indices-stocks.js").read_text(encoding="utf-8")
        pring = (ROOT / "pring-strategy.js").read_text(encoding="utf-8")
        html = (ROOT / "scripts" / "build_dashboard.py").read_text(encoding="utf-8")
        self.assertIn("Стратегия Мартина Принга", js)
        self.assertIn("isPringPanel", js)
        self.assertIn("Описание стратегии и метрики", pring)
        self.assertIn("Пересчитать метрики", pring)
        self.assertIn("held.fillna(0)", pring)
        self.assertIn("2015-01-01", pring)
        self.assertIn("2020-12-31", pring)
        self.assertIn("Confidence Ratio", pring)
        self.assertIn("Pring Bottom Fisher", pring)
        self.assertIn("Bond Yield Momentum", pring)
        self.assertIn("Inflation/Deflation Ratio", pring)
        self.assertIn("Сырьё (композит) vs ОФЗ (нормировано, база 100)", pring)
        self.assertIn("Ratio (сырьё / ОФЗ)", pring)
        self.assertIn("KST Ratio (моментум отношения)", pring)
        self.assertIn("Как читать", pring)
        self.assertIn("pringInfPlot", pring)
        self.assertIn("dash: \"dot\"", pring)
        self.assertIn("COMPOSITE", pring)
        self.assertIn("MOEXMM", pring)
        self.assertIn("ЗАЩИТА", pring)
        self.assertIn("bf_basket", pring)
        self.assertNotIn("Подобрать веса", pring)
        self.assertIn("pringRefresh", pring)
        self.assertIn("PringSteps", pring)
        steps = (ROOT / "pring-steps.js").read_text(encoding="utf-8")
        self.assertIn("1. Макро и LEI", steps)
        self.assertIn("2б. Bond Net New High (РФ)", steps)
        self.assertIn("3б. Ruble Diffusion (РФ)", steps)
        self.assertIn("CNY/RUB", steps)
        self.assertIn("Показывать фоновые пары", steps)
        self.assertIn("1б. Шесть стадий цикла", steps)
        self.assertIn("1в. Барометры Принга", steps)
        self.assertIn("1г. Темп рынков vs экономика", steps)
        self.assertNotIn("Financial Velocity", steps)
        self.assertIn(
            "Темп рынков — насколько облигации, акции и сырьё растут быстрее экономики",
            steps,
        )
        self.assertIn("Куда течёт", steps)
        fv_js = (ROOT / "financial-velocity.js").read_text(encoding="utf-8")
        fv_py = (ROOT / "scripts" / "financial_velocity.py").read_text(encoding="utf-8")
        self.assertIn("акции, ОФЗ, корп. облигации, денежный рынок", fv_js)
        self.assertIn(
            "Темп рынков — насколько облигации, акции и сырьё растут быстрее экономики",
            fv_js,
        )
        self.assertIn("Доля биржи в деньгах страны", fv_py)
        self.assertNotIn("Fin/M2", fv_js)
        self.assertNotIn(">TQBR ", fv_js)
        self.assertIn("5б. Три KST цикла", steps)
        self.assertIn("5в. Food Model", steps)
        self.assertIn("6б. Кредитный спред", steps)
        self.assertIn("7б. Сезон секторов", steps)
        self.assertIn("7в. Total Return", steps)
        self.assertIn("8. Итог: Стратегия Мартина Принга", steps)
        self.assertIn("Настроение · Swenlin", steps)
        self.assertIn("sh-position", steps)
        self.assertIn("Позиционирование", steps)
        self.assertIn("PCR · MIX", steps)
        sh = (ROOT / "sentiment-hub.js").read_text(encoding="utf-8")
        self.assertIn("mountPringEmbed", sh)
        self.assertIn("Что это.", steps)
        self.assertIn("GCHE", steps)
        self.assertIn("0.55 / 0.20 / 0.25", steps)
        self.assertIn("СТЕРЕТЬ", steps)
        self.assertIn("Bond Net New High", steps)
        self.assertIn("RUGBITR1Y", steps)
        self.assertIn("sessionStorage", steps)
        self.assertIn("Commodity/Bond Ratio", steps)
        self.assertIn("Линия тренда", steps)
        self.assertIn("Вертикаль", steps)
        self.assertIn("Увеличить", steps)
        self.assertIn("Далее", steps)
        self.assertIn('data-pring-range="6m"', steps)
        self.assertIn('data-pring-range="1y"', steps)
        self.assertIn('data-pring-range="all"', steps)
        self.assertIn("оси цены и индикаторов вместе", steps)
        self.assertIn("KST валют", steps)
        self.assertIn("KST металлов", steps)
        self.assertIn("diffusionFast", steps)
        self.assertIn("Сводка шагов 1–7", steps)
        self.assertIn("Решение.", steps)
        self.assertIn("False breaks", steps)
        self.assertIn("test of low", steps)
        self.assertIn("Special K", steps)
        self.assertIn("drawline", steps)
        self.assertIn('chart("IMOEX"', pring)
        self.assertLess(pring.find('chart("IMOEX"'), pring.find('chart("KST"'))
        render_src = pring[pring.find("function render("):]
        self.assertLess(
            render_src.find("Сводный сигнал · "),
            render_src.find("descriptionBlock("),
        )
        self.assertIn('data-tab="indices"', html)
        self.assertNotIn('data-tab="pring"', html)
        workflow = (ROOT / ".github" / "workflows" / "update-dashboard.yml").read_text(encoding="utf-8")
        self.assertIn("scripts.pring_strategy --dashboard", workflow)
        self.assertIn("git pull --rebase origin main", workflow)
        self.assertIn("scripts.aggregate_moex_turnover", workflow)
        self.assertIn("scripts.financial_velocity", workflow)


if __name__ == "__main__":
    unittest.main()
