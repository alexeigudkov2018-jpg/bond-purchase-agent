# План работ: дашборд Martin Pring (РФ)

**Обновлено:** 2026-12-28  
**Опора:** [channel-rules.md](../channel-rules.md), шаги в `pring-steps.js`, источники pring.com/articles (IMR).

## Уже в GitHub `main` (2026-12-27)

- Стадии цикла I–VIII (1б), барометры 0–100 (1в), три длинных KST (5б), Food Model прокси (5в), кредит RUCBTRNS/RGBITR (6б), сезон секторов (7б), Total Return MCFTR vs RUONIA (7в), чеклист шага 8.
- Веса стратегии **0.55 / 0.20 / 0.25** не менялись.

## Очередь (приоритет)

| # | Задача | Источник Принга | Данные РФ | Шаг UI |
|---|--------|-----------------|-----------|--------|
| 1 | **Financial Velocity / ВВП** · **сделано 2026-12-28** | [статья, Wayback](2026-12-28-pring-financial-velocity-source.md) | RGBITR, MCFTR/IMOEX, MOEXMM; ВВП World Bank; M2 ЦБ; обороты ISS VALUE | **1г** + вкладка Макро |
| 2 | Межрыночные KST отношений (облиг/сырьё, акции/сырьё, сырьё/облиг) | IMR, стадии I–III | те же три рынка | 1б+ или 5б |
| 3 | Три KST (короткий / средний / длинный) на трёх рынках | KST System | дневки → месячные для ROC 18m | 5б расширить |
| 4 | Unstable Commodity Model | IMR | CRB, IMOEX real proxy | 5 |
| 5 | 18m ROC + порог 200%, 7m/12m MA на месячных рядах | chartbook / статьи | месячный IMOEX, ОФЗ | 5 или 1 |
| 6 | Широта: A/D + net new highs 30d | IMR / архив | MOEX A/D (есть у Larry) | 7 |
| 7 | HY vs gov «по Прингу» (KST + 9m yield) | credit spread article | RUCBHYTR с 2021 | 6б усилить |
| 8 | Дивдоходность индекса + Total Return полный | Total Return Model | ряд дивдоходности IMOEX | 7в |
| 9 | Special K (9m+ пробой) | Special K | уже частично в коде | 6 / акции |
| 10 | Памятка риска (стопы, диверсификация) | Psychology | без рядов | шаг 8 текст |

## Слой A–E (макро-карточка + шаг 1г)

| # | Индикатор | Где считается | UI |
|---|-----------|---------------|-----|
| A | Financial Velocity / GDP | `scripts/financial_velocity.py` ROC18×3 − ВВП | Макро `#fvMacroHost`, шаг **1г** |
| B | V = GDP / M2 | тот же CSV, `v_macro_yoy_smooth` | правая ось графика |
| C | Цепочка золото → сырьё → PPI → ИПЦ | RUGOLD, MOEXMM, WB PPI, ИПЦ ЦБ | карточка C |
| D | Commodity/CPI momentum | ROC12(MOEXMM) − ИПЦ | карточка D |
| E | M2 как тормоз ИПЦ | M2 г/г − ИПЦ, **не вес** 0.55/0.20/0.25 | карточка E |

Обороты бордов: `scripts/aggregate_moex_turnover.py` → `data/clean/moex_turnover_daily.csv` (VALUE IMOEX/RGBITR/RUCBITR + LQDT).

## Задача №1 — Financial Velocity / ВВП (детально)

**Цель:** воспроизвести логику статьи Принга для РФ: опережающий «приток ликвидности» vs совпадающий рост экономики.

**Расчёт (месячная шкала):**

1. Месячные цены/индексы: RGBITR, MCFTR (или IMOEX), CRB-прокси.
2. ROC **18 месяцев** по каждому рынку → composite (равный вес, если Принг не раскрывает веса в HTML).
3. SMA **6 месяцев** → `velocity_raw`.
4. ВВП РФ квартальный → повтор каждого квартала **3 месяца** → momentum ВВП (тот же тип ROC, уточнить при коде по статье).
5. `velocity_gdp = velocity_raw - gdp_momentum`.
6. Автовывод: разворот вверх / вниз + связь с IMOEX; пометка «сигнал цикла», не вход в score 0.55/0.20/0.25.

**Инженерия:**

- `scripts/pring_velocity.py` или блок в `pring_cycle.py` + поля в `pring_strategy_inputs.json`.
- Сбор ВВП: новый clean CSV (Росстат API / ручной seed + refresh).
- Тесты: фикстура на 24+ месяцев синтетики, знак серии при известных ROC.
- `pring-steps.js`: шаг `1g`, график velocity/GDP и IMOEX, блок «Что это / Решение».
- `build_dashboard.py`: инлайн без смены весов.

**Критерий готовности:** на вкладке 12 в панели Принга виден шаг 1г, числа обновляются с daily-run, в заметке указан Wayback-URL источника.

## Не в плане (пока)

- **Financial Velocity** с живого сайта — 404; формула только из Wayback / IMR.
- Светский тренд 96m, Financial Velocity через M2 отдельно от статьи — не смешивать без сверки.
- Origin `main` не целевой; публикация — GitHub `main` только.

## Ссылки

- Источник velocity: [2026-12-28-pring-financial-velocity-source.md](2026-12-28-pring-financial-velocity-source.md)
- Живой список IMR: https://www.pring.com/articles/