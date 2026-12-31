# Agents · bond-purchase-agent

## Терминал не должен «урезаться»

Перед изменением `scripts/build_dashboard.py` или merge крупных веток:

```bash
python3 scripts/verify_terminal_integrity.py
```

После изменений сборщика — снова. Подробно: **`docs/TERMINAL_INTEGRATION.md`**.

## Ветки

- **Интеграция терминала:** `cursor/candles-journal-6590` (PR #174) — полная сборка masters-rf + журнал на свечах.
- **Не брать за базу** `cursor/dashboard-candles-sync-6590` для задач с Pring / sentiment / masters (урезанный сборщик).
- **`demos/`** — только образцы; в дашборд вносить после явной команды пользователя.

## Сборка dashboard (если нужна полная пересборка)

```bash
export PYTHONPATH=.
SKIP_ISS_CANDLES=1 SKIP_FUNDAMENTALS_FETCH=1 SKIP_PAGES_PUBLISH=1 python3 -m scripts.build_dashboard
```

Долго (~10–15 мин без SKIP). Для CI см. `.github/workflows/update-dashboard.yml`.

## Тесты (быстрые)

```bash
pytest tests/test_terminal_integrity.py -q
```

## Пользовательские предпочтения

См. также `/cursor/stores/user/memory/global/topics/behavior.md` (Pages на GitHub `main`, дизайн «Архив 1954» / «Миллиметровка», без упоминания StockCharts в RF-контенте).