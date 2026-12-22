# Правила bond-purchase-agent

- Ежедневное обновление Мосбиржи доводит каждый живой индекс дашборда до того же закрытия, что и IMOEX. Это касается `indices_daily.csv`, `breadth_indices_daily.csv`, `credit_indices_daily.csv` и `indices_rotation_daily.csv`, включая MOEXBC, MCXSM, RTSI, IMOEXCNY, MCFTR, MOEXIT, MOEXRE, RVI, RUSFAR, RUGBITR10Y, RUCBHYTR и RUCBTRNS.
- MOEXTL в эту сверку не входит: ряд снят с торгов и оборвался 2026-03-19.
- Если после `scripts/refresh_moex_daily.py` живой индекс отстаёт от IMOEX, ежедневная задача останавливается и не публикует устаревший срез.
- Правки пушатся только в GitHub `main`. Pull request в Origin `main` не создаётся, Origin `main` не пушится и не сливается.
- После обновления CSV в `data/clean`, `data/fundamentals.csv` или `data/derived` workflow сам пересобирает `dashboard.html` и `index.html`. Ежедневный прогон тоже всегда заканчивается этой пересборкой.
