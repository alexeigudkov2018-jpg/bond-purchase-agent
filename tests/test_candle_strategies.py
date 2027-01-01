"""Candle tab: seven strategy presets, Plummer lab, collapsed notes, fresh loops."""

from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class CandleStrategyTests(unittest.TestCase):
    def setUp(self):
        self.src = (ROOT / "scripts" / "build_dashboard.py").read_text(encoding="utf-8")

    def test_seven_presets_and_plummer_name(self):
        self.assertIn('data-strategy="plummer"', self.src)
        self.assertIn("Стратегия Тони Пламмера (Циклы, Вибрация и 3-фазный импульс)", self.src)
        self.assertIn("Цели движения", self.src)
        self.assertNotIn("Планнер", self.src)
        self.assertIn('name === "kennedy"', self.src)
        self.assertIn("Стратегия Кеннеди (Волны + Дончиан + RSI/%R)", self.src)
        self.assertIn("Тренд без шума (Heikin-Ashi + Jurik RSX)", self.src)
        self.assertIn("elliottOn = true; donchOn = true; rsiStochOn = true; pctROn = true; pctRFastOn = true;", self.src)
        self.assertNotIn("pctRFastOn = false;", self.src)
        self.assertIn("быстрый %R(5) и медленный %R(20)", self.src)
        self.assertIn("kennedyOn = true; haOn = true; rsxOn = true;", self.src)
        self.assertNotIn("elliottOn = true; kennedyOn = true; haOn = true; rsxOn = true; pctROn = true; rsiStochOn = true;", self.src)
        self.assertNotIn("elliottOn = true; plummerOn = true; kennedyOn = true", self.src)
        self.assertIn("function paneAxisPoints(bars, values)", self.src)
        self.assertIn("rsxLine.setData(paneAxisPoints(bars, pack.rsx));", self.src)
        self.assertIn("Сценарий А (ранний разворот волны 2/4/C)", self.src)
        self.assertIn("Сценарий Б (трендовый пробой)", self.src)
        self.assertIn("закрытия свечи Heikin-Ashi обратно ниже EMA(9)", self.src)
        self.assertIn("#rsxChart, #optChart, #leiChart, #cciChart { height: 152px;", self.src)
        self.assertIn("gannSwingOn = true; gannFanOn = true; gann9On = true; gann18On = true;", self.src)
        self.assertIn("function gannFanUnit(bars, start)", self.src)
        self.assertIn("const unit = gannFanUnit(bars, start);", self.src)
        self.assertIn("веер 1×1 по цене и времени окна", self.src)
        fan = self.src.split("if (gannFanOn)", 1)[1].split("if (gannBoxOn)", 1)[0]
        self.assertNotIn("notePricePoint", fan)
        self.assertNotIn("gannBoxOn = true;", self.src)
        self.assertIn("ближайшего уровня сетки 1/8 и квадрата 9", self.src)
        self.assertNotIn("barSpacing: 18, rightOffset: 6", self.src)
        self.assertIn("donchOn = true; hillOn = true; madhOn = true;", self.src)
        self.assertIn('id="btnMadh"', self.src)
        self.assertIn("Подвал: Ehlers MADH", self.src)
        self.assertIn("plummerOn = true; rsiStochOn = true;", self.src)

    def test_plummer_bands_and_trade_plan(self):
        self.assertIn("band(1.618)", self.src)
        self.assertIn("Ф1", self.src)
        self.assertIn("Торговый план по активной стратегии", self.src)
        self.assertIn("(hi - lo) * (hillOn ? 0.14 : 0.08)", self.src)
        self.assertIn('id="btnPlummer618"', self.src)

    def test_explanations_collapsed_and_stale_loops_hidden(self):
        self.assertIn('<summary id="explainTitle">Пояснения · индикаторы</summary>', self.src)
        self.assertNotIn("<details open>", self.src)
        self.assertIn("timedelta(days=14)", self.src)
        from scripts.build_dashboard import parse_soros_loops
        self.assertEqual(parse_soros_loops(), [])

    def test_volume_basement_has_no_second_candles(self):
        js = (ROOT / "vol-terrain.js").read_text(encoding="utf-8")
        self.assertNotIn("// Candles", js)
        self.assertIn("подвал: 3D объём", js)
        basement = js.split("function drawBasementCandles3D", 1)[1]
        self.assertNotIn("VWAP \" + lastPt.v.toFixed(2)", basement)
        clusters = (ROOT / "zone-clusters.js").read_text(encoding="utf-8")
        self.assertIn("autoscaleInfoProvider: () => null", clusters)
        self.assertIn("lastValueVisible: false", clusters)

    def test_channel_midline_styles_and_axis_drag(self):
        self.assertIn("CHANNEL_WIDTHS = [1, 2, 3]", self.src)
        self.assertIn("function paintChannel(surf, item, index)", self.src)
        self.assertIn("mid.applyOptions({ lineStyle: 2 });", self.src)
        self.assertIn("axisPressedMouseMove: { time: true, price: true }", self.src)
        self.assertIn("function priceScaleIsManual(chart)", self.src)
        self.assertIn("if (priceChart && priceScaleIsManual(priceChart)) return;", self.src)
        radar = (ROOT / "macro-radar.js").read_text(encoding="utf-8")
        self.assertIn("function fitLeiPaneScale(aligned)", radar)
        self.assertIn("fitLeiPaneScale(aligned);", radar)
        self.assertIn("function sanitizeCandleBars(bars)", self.src)
        self.assertIn("sanitizeCandleBars((candleData.bars && candleData.bars[ticker]) || [])", self.src)
        self.assertIn("if (!Number.isFinite(low) || !Number.isFinite(high) || low <= 0 || high <= 0) continue;", self.src)
        self.assertIn("chartBars(ticker)", radar)
        genesis = self.src.split("function applyGenesisFtPriceMas(bars)", 1)[1].split("function computeKennedyWeeklyPrimary", 1)[0]
        self.assertLess(genesis.find("priceSeries.setData(candlesColoredBySma10(bars, sma10))"), genesis.find("kennedySeries.sma40 = kennedyPriceLine"))
        self.assertIn("function syncCandleTfButtons()", self.src)

    def test_radar_news_toggle_and_draw_pop(self):
        self.assertIn('id="btnToggleRadarNews"', self.src)
        self.assertIn('id="btnStructureOverlay"', self.src)
        self.assertIn("__CHART_LAB_SCRIPTS__", self.src)
        self.assertIn("tickerCombo", self.src)
        self.assertIn("terminalRadarNewsHidden", self.src)
        self.assertIn("function radarMarkersFromRows(rows, bars)", self.src)
        self.assertIn("function popLastDrawingForActive()", self.src)
        self.assertIn('id="btnDrawUndo"', self.src)
        undo = self.src.split("const undoBtn = document.getElementById(\"btnDrawUndo\")", 1)[1].split("const clearBtn", 1)[0]
        self.assertIn("popLastDrawingForActive()", undo)
        clear = self.src.split("const clearBtn = document.getElementById(\"btnClearDraw\")", 1)[1].split("const undoPs", 1)[0]
        self.assertIn("clearDrawingsForActive()", clear)
        self.assertIn('id="btnToggleTickerGrid"', self.src)

    def test_shelf_dark_hill_and_kennedy_weekly(self):
        html = self.src
        self.assertLess(html.find('id="volRocBox"'), html.find('id="zcBox"'))
        self.assertLess(html.find('id="zcBox"'), html.find('id="rsiStochBox"'))
        self.assertIn('id="btnKennedyWeekly"', html)
        self.assertIn('id="btnKenStrRsi"', html)
        self.assertIn('id="btnKenStrCandle"', html)
        self.assertIn('id="btnKenStrMacd"', html)
        self.assertIn("function isKennedyWeeklyMode()", html)
        self.assertIn("function hillUsesWeeklyBars()", html)
        self.assertIn("hist.length >= 200 ? hist : (bars || [])", html)
        hub = (ROOT / "sentiment-hub.css").read_text(encoding="utf-8")
        self.assertIn('[data-theme="dark"]', hub)
        self.assertIn("color: var(--ink, #d7e0ea)", hub)
        bpi = (ROOT / "bullish-percent.css").read_text(encoding="utf-8")
        self.assertIn('[data-theme="dark"]', bpi)


if __name__ == "__main__":
    unittest.main()
