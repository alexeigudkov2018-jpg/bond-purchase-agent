# Оценка рынка

Скрипт `scripts/market_valuation.py` строит график цены IMOEX или акции Мосбиржи
относительно собственных исторических квантилей P/E: 25-й, 50-й и 75-й процентили.
Ориентиры США 10/15/20 не используются.

## Установка

```bash
pip install pandas requests matplotlib plotly
```

## Запуск

```bash
python3 scripts/market_valuation.py
python3 scripts/market_valuation.py --ticker SBER --years 5
python3 scripts/market_valuation.py --ticker IMOEX --eps-csv data/eps.csv
python3 scripts/market_valuation.py --ticker IMOEX --pe-csv data/pe.csv
python3 scripts/market_valuation.py --spx
python3 scripts/market_valuation.py --compare
python3 scripts/market_valuation.py --dashboard
```

`--dashboard` пересчитывает ряд IMOEX по CSV дашборда и пишет
`data/derived/market_valuation.json`. Этот ряд открывается на вкладке
«Индексы и акции» кнопкой «Оценка рынка · IMOEX». Дата среза совпадает
с закрытием IMOEX на дашборде.

`--spx` строит американский аналог для сравнения: S&P 500 и фиксированный коридор
P/E 20 / 15 / 10. Прибыль берётся из ряда Шиллера, цены — дневные закрытия S&P 500.
На IMOEX уровни 20/15/10 не переносятся. `--compare` рисует оба графика рядом.

Каждый запуск заново загружает цены с MOEX ISS и пересчитывает EPS, P/E и квантили.
Результат пишется в `output/valuation/market_valuation_<TICKER>.png` и `.html`.

## Обновление по расписанию

```bash
python3 scripts/market_valuation.py --ticker IMOEX --schedule --interval-hours 24
```

Пример cron на будни после закрытия основной сессии:

```cron
30 19 * * 1-5 cd /path/to/bond-purchase-agent && python3 scripts/market_valuation.py --ticker IMOEX
```

Если ISS или Smart-Lab недоступны, скрипт печатает предупреждение и берёт последние
сохранённые данные из `data/raw/valuation/`.
