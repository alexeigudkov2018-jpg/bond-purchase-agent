# Прогресс: недельные отчёты Пламмер / MOEX

**Обновлено:** 2026-12-20 23:10 UTC (cron `0 23 * * 0`)

## Cron 2026-12-20

| Параметр | Значение |
|----------|----------|
| Обработано в этом запуске | 0 новых (очередь закрыта); проверка обновления SBER–NVTK — **не завершена** (ISS: таймаут на полной выгрузке свечей с 2016) |
| Актуальные файлы | все **58** тикеров: `*_2026-12-20.md` + png, собраны **2026-12-20 ~16:21 UTC** |
| Следующий полный цикл | дата отчёта **2026-12-27**, с **SBER** (первые 5 за запуск) |

## Очередь (58 тикеров)

1-й эшелон: SBER, GAZP, LKOH, ROSN, NVTK, GMKN, PLZL, TATN, SNGS, MTSS, CHMF, MGNT, PHOR, TRNFP, YDEX, X5, OZON, MOEX, AFLT, VTBR, ALRS, RTKM, RUAL, CBOM, T

2-й эшелон: NLMK, MAGN, MTLR, SIBN, BANE, HYDR, MSRS, MRKC, MRKV, MRKU, MRKP, MRKZ, LSNG, MSNG, OGKB, FEES, UPRO, ENPG, UGLD, CNRU, AKRN, APTK, BSPB, DOMRF, RAGR, KMAZ, NMTP, RASP, PIKK, SMLT, ASTR, SOFL, NKNC

## Готово на 2026-12-20

Все **58** тикеров: `TICKER_2026-12-20.md`, `TICKER_2026-12-20_plummer.png`, `TICKER_2026-12-20_fibo.png`.

Сводка: [index](../notes/slices/2026-12-20-plummer-all-tickers-index.md) · [journal.md](../notes/slices/2026-12-20-plummer-journal.md) · **[journal.pdf](../notes/slices/2026-12-20-plummer-journal.pdf)**

## Запуск

```bash
python3 scripts/moex_weekly_plummer_report.py TICKER [TICKER ...] --date YYYY-MM-DD
```