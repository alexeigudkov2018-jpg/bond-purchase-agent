"""Отдельное окно стратегии Принга. Дашборд Pages использует тот же расчёт.

Запуск:
    pip install streamlit pandas numpy
    streamlit run pring_app.py
"""

from __future__ import annotations

import pandas as pd
import streamlit as st

from scripts.pring_strategy import (
    DEFAULT_BASKET,
    DEFAULT_THRESHOLD,
    DIFF_SMA,
    DIFF_SMOOTH,
    KST_ROC,
    KST_SIGNAL,
    KST_SMA,
    LOCKED_WEIGHTS,
    MF_ROC,
    MF_SMA,
    RATE_CHOICE,
    _metrics,
    _series_from_map,
    align_rate,
    build_indicators,
    build_payload,
    choose_rate,
    kst_frame,
    load_inputs,
    positions_from_score,
    prepared_basket,
    roc,
    score_series,
    sma,
)


def _fmt_pct(value) -> str:
    if value is None:
        return "метрики не найдены"
    return f"{value * 100:.1f}%"


def _fmt_num(value, digits=2) -> str:
    if value is None:
        return "метрики не найдены"
    return f"{value:.{digits}f}"


def _locked_metrics(frame: pd.DataFrame, threshold: float) -> dict:
    """Метрики только на зафиксированных весах, без перебора сетки."""
    ready = frame.dropna(subset=["close", "kst_sig", "mf_sig", "diff_sig"]).copy()
    if ready.empty:
        return {"in_sample": None, "out_of_sample": None}
    score = score_series(ready, LOCKED_WEIGHTS)
    pos = positions_from_score(score, threshold)
    return {
        "in_sample": _metrics(ready.loc[:"2020-12-31", "close"], pos.loc[:"2020-12-31"]),
        "out_of_sample": _metrics(ready.loc["2021-01-01":, "close"], pos.loc["2021-01-01":]),
    }


def _aligned_extra(inputs: dict, name: str, index: pd.DatetimeIndex) -> pd.Series:
    extras = inputs.get("extras") or {}
    raw = extras.get(name) or {}
    series = _series_from_map(raw) if isinstance(raw, dict) else pd.Series(dtype=float)
    if series.empty and isinstance(raw, list):
        return pd.Series(dtype=float)
    return align_rate(series, index)


def main() -> None:
    st.set_page_config(page_title="Стратегия Мартина Принга", layout="wide")
    st.title("Стратегия Мартина Принга")
    st.caption("Рынок РФ · IMOEX и корзина Мосбиржи")
    inputs = load_inputs()
    if not inputs.get("imoex"):
        st.error("Нет data/derived/pring_strategy_inputs.json. Сначала: python -m scripts.pring_strategy --dashboard")
        return

    with st.sidebar:
        rate = st.selectbox("Прокси-ставка", ["ruonia", "ofz1y", "key"], format_func=lambda x: {"ruonia": "RUONIA", "ofz1y": "ОФЗ 1Y", "key": "Ключевая ставка"}[x])
        threshold = st.number_input("Порог Score", min_value=0.05, max_value=0.9, value=DEFAULT_THRESHOLD, step=0.05)
        tickers = st.text_input("Корзина", ",".join(DEFAULT_BASKET))
        kst_roc = st.text_input("ROC KST", ",".join(str(x) for x in KST_ROC))
        kst_sma = st.text_input("SMA KST", ",".join(str(x) for x in KST_SMA))
        signal = st.number_input("Signal SMA", min_value=2, value=KST_SIGNAL)
        mf_roc = st.number_input("ROC Money Flow", min_value=2, value=MF_ROC)
        mf_sma = st.number_input("SMA Money Flow", min_value=2, value=MF_SMA)
        diff_sma = st.number_input("SMA Diffusion", min_value=2, value=DIFF_SMA)
        diff_smooth = st.number_input("Сглаживание Diffusion", min_value=1, value=DIFF_SMOOTH)
        refresh = st.button("Обновить")

    if refresh or "pring_pack" not in st.session_state:
        st.session_state["pring_pack"] = build_payload(inputs, prefer_rate=rate, threshold=float(threshold))
        st.session_state["pring_metrics"] = None
        st.session_state["pring_metrics_at"] = st.session_state["pring_pack"].get("metrics_as_of")
    pack = st.session_state["pring_pack"]
    params = {
        "kst_roc": [int(x) for x in kst_roc.split(",") if x.strip()],
        "kst_sma": [int(x) for x in kst_sma.split(",") if x.strip()],
        "kst_signal": int(signal),
        "mf_roc": int(mf_roc),
        "mf_sma": int(mf_sma),
        "diff_sma": int(diff_sma),
        "diff_smooth": int(diff_smooth),
    }
    names = [x.strip().upper() for x in tickers.split(",") if x.strip()]

    imoex = _series_from_map(inputs.get("imoex"))
    basket = prepared_basket({k: _series_from_map(v) for k, v in (inputs.get("basket") or {}).items()})
    rates = {k: _series_from_map(v) for k, v in (inputs.get("rates") or {}).items()}
    try:
        rate_id, rate_series, notes = choose_rate(rates, rate)
    except RuntimeError as exc:
        st.warning(str(exc))
        return
    frame, warnings = build_indicators(imoex, rate_series, basket, names, params)
    for note in notes + warnings:
        st.warning(note)

    # Веса берутся только из зафиксированного набора, без подмены дефолтом сетки.
    weights = LOCKED_WEIGHTS
    score = score_series(frame, weights)
    pos = positions_from_score(score, float(threshold))
    last = frame.dropna(subset=["kst_sig", "mf_sig", "diff_sig"]).iloc[-1]
    signal_name = "LONG" if pos.iloc[-1] > 0 else "SHORT" if pos.iloc[-1] < 0 else "NEUTRAL"
    st.subheader(signal_name)
    st.write(
        f"Срез {frame.dropna().index[-1].date()} · Score {float(score.dropna().iloc[-1]):.2f} · "
        f"IMOEX {float(last['close']):.2f} · ставка {rate_id}"
    )

    with st.expander("Описание стратегии и метрики", expanded=False):
        st.markdown(
            f"""
**Название:** Стратегия Мартина Принга (Martin Pring Strategy)

**Рынок:** РФ (IMOEX + корзина акций Мосбиржи)

**Тип:** Моментум + межрыночный режим + широта рынка

**Логика:** единый балл Score = w_kst×KST_sig + w_mf×MF_sig + w_diff×Diff_sig, где каждый сигнал нормирован в [−1; +1].

**Индикаторы:**
- KST (ROC 10/15/20/30, SMA 10/10/10/15, Signal 9)
- Pring Money Flow (IMOEX / RUONIA, ROC 9, SMA 6)
- Diffusion (доля акций корзины выше SMA 40, сглаживание 10)

**Правило:** LONG при Score > +порог, SHORT при Score < −порог, иначе NEUTRAL. Порог сейчас {threshold:.2f}, по умолчанию 0.3.

**Прокси-ставка:** RUONIA. {RATE_CHOICE["why"]}

**Риски:** структурный слом рынка РФ после 2022; шум Diffusion на малой корзине; веса — результат ранее проведённого бэктеста, не гарантия доходности.
"""
        )
        st.dataframe(
            pd.DataFrame(
                [
                    {"Индикатор": "KST", "Вес": weights[0], "Роль": "Основной сигнал моментума"},
                    {"Индикатор": "Money Flow", "Вес": weights[1], "Роль": "Фильтр режима"},
                    {"Индикатор": "Diffusion", "Вес": weights[2], "Роль": "Подтверждение широты"},
                ]
            ),
            hide_index=True,
        )
        metrics = st.session_state.get("pring_metrics") or {
            "in_sample": (pack.get("backtest") or {}).get("in_sample"),
            "out_of_sample": (pack.get("backtest") or {}).get("out_of_sample"),
        }
        rows = []
        for label, key in (("In-sample (2015–2020)", "in_sample"), ("Out-of-sample (2021–2026)", "out_of_sample")):
            item = metrics.get(key) or {}
            rows.append(
                {
                    "Период": label,
                    "CAGR": _fmt_pct(item.get("cagr")) if item else "метрики не найдены",
                    "Sharpe": _fmt_num(item.get("sharpe")) if item else "метрики не найдены",
                    "MaxDD": _fmt_pct(item.get("maxdd")) if item else "метрики не найдены",
                    "Win Rate": _fmt_pct(item.get("win_rate")) if item else "метрики не найдены",
                    "Сделок": item.get("trades") if item else "метрики не найдены",
                }
            )
        st.dataframe(pd.DataFrame(rows), hide_index=True)
        st.caption("Последний расчёт: " + str(st.session_state.get("pring_metrics_at") or pack.get("metrics_as_of") or "—"))
        if st.button("Пересчитать метрики"):
            with st.spinner("Считаю метрики на зафиксированных весах…"):
                st.session_state["pring_metrics"] = _locked_metrics(frame, float(threshold))
                st.session_state["pring_metrics_at"] = pd.Timestamp.now(tz="Europe/Moscow").strftime("%Y-%m-%d %H:%M МСК")
            st.rerun()

    chart = frame[["close", "kst", "kst_signal", "mom_mf", "mom_px", "diffusion"]].dropna()
    st.line_chart(chart[["close"]], height=240)
    st.line_chart(chart[["kst", "kst_signal"]], height=240)
    st.line_chart(chart[["mom_mf", "mom_px"]], height=240)
    st.line_chart(chart[["diffusion"]], height=240)

    extras = pack.get("inputs") or {}
    idx = frame.index

    with st.expander("Confidence Ratio", expanded=False):
        cr_risk = st.text_input("Рискованный актив", "IMOEX")
        cr_safe = st.text_input("Безопасный актив", "RGBI")
        cr_roc = st.number_input("ROC Ratio", min_value=2, value=10)
        cr_sma = st.number_input("SMA Ratio", min_value=2, value=50)
        cr_look = st.number_input("Окно локального максимума", min_value=5, value=20)
        risk = imoex.reindex(idx) if cr_risk.upper() == "IMOEX" else _aligned_extra(inputs, cr_risk.lower(), idx)
        safe = _aligned_extra(inputs, cr_safe.lower(), idx)
        if risk.dropna().empty:
            st.warning("Рискованный ряд недоступен, взят IMOEX.")
            risk = imoex.reindex(idx)
        if safe.dropna().shape[0] < 60:
            st.warning("RGBI недоступен, пробую RGBITR.")
            safe = _aligned_extra(inputs, "rgbitr", idx)
        if safe.dropna().shape[0] < 60:
            st.warning("Ряды ОФЗ недоступны.")
        else:
            ratio = risk / safe.replace(0, pd.NA)
            ratio_sma = sma(ratio, int(cr_sma))
            ratio_roc = roc(ratio, int(cr_roc))
            regime = "Risk-On" if float(ratio.iloc[-1]) > float(ratio_sma.iloc[-1]) and float(ratio_roc.iloc[-1]) > 0 else "Risk-Off"
            st.write(regime)
            look = int(cr_look)
            if imoex.iloc[-1] >= imoex.iloc[-look:].max() and ratio.iloc[-1] < ratio.iloc[-look:].max():
                st.warning("Дивергенция: IMOEX обновил локальный максимум, а Confidence Ratio — нет.")
            st.line_chart(pd.DataFrame({"Ratio": ratio, "SMA": ratio_sma}))
            st.line_chart(pd.DataFrame({"ROC": ratio_roc}))

    with st.expander("Pring Bottom Fisher", expanded=False):
        bf_smooth = st.number_input("SMA Bottom Fisher", min_value=2, value=10)
        bf_buy = st.number_input("Порог покупки", value=-20.0)
        bf_sell = st.number_input("Порог продажи", value=20.0)
        spring = pd.Series(0.0, index=idx)
        winter = pd.Series(0.0, index=idx)
        total = pd.Series(0.0, index=idx)
        for ticker in names:
            series = basket.get(ticker, pd.Series(dtype=float)).reindex(idx).ffill()
            if series.dropna().shape[0] < 60:
                st.warning(f"{ticker}: мало цен для Bottom Fisher")
                continue
            kf = kst_frame(series)
            rising = kf["kst"] > kf["kst"].shift(1)
            falling = kf["kst"] < kf["kst"].shift(1)
            spring += ((kf["kst"] > kf["signal"]) & rising).astype(float)
            winter += ((kf["kst"] < kf["signal"]) & falling).astype(float)
            total += kf["kst"].notna().astype(float)
        raw = ((winter - spring) / total.replace(0, pd.NA)) * 100.0
        fisher = -raw  # инверсия шкалы для отображения
        fisher_sma = sma(fisher, int(bf_smooth))
        st.line_chart(pd.DataFrame({"Bottom Fisher": fisher, "SMA": fisher_sma}))
        last_f = fisher.dropna()
        if len(last_f) >= 2 and last_f.iloc[-1] < bf_buy and last_f.iloc[-1] > last_f.iloc[-2]:
            st.success("Сигнал покупки: значение ниже порога и разворот вверх.")
        elif len(fisher_sma.dropna()) >= 2 and fisher.iloc[-2] < fisher_sma.iloc[-2] and fisher.iloc[-1] >= fisher_sma.iloc[-1]:
            st.info("Bottom Fisher пересёк SMA снизу вверх.")
        st.caption(f"Уровни {bf_buy:.0f} / {bf_sell:.0f}")

    with st.expander("Bond Yield Momentum", expanded=False):
        ym_weekly = st.checkbox("Недельный ROC 52", value=True)
        ym_roc_w = st.number_input("ROC недель", min_value=2, value=52)
        ym_roc_d = st.number_input("ROC дней", min_value=2, value=252)
        ym_hi = st.number_input("Зона перекупленности", value=40.0)
        ym_lo = st.number_input("Зона перепроданности", value=-40.0)
        yields = _aligned_extra(inputs, "ofz10y", idx)
        source = "ОФЗ 10Y"
        if yields.dropna().shape[0] < 60:
            rgbi = _aligned_extra(inputs, "rgbi", idx)
            if rgbi.dropna().shape[0] >= 60:
                yields = 10000 / rgbi.replace(0, pd.NA)
                source = "инверсия RGBI"
                st.warning("Доходности 10Y нет, взят инвертированный RGBI.")
            else:
                st.warning("Нет доходности ОФЗ и нет RGBI.")
        if yields.dropna().shape[0] >= 60:
            if ym_weekly:
                weekly = yields.resample("W-FRI").last().dropna()
                mom = roc(weekly, int(ym_roc_w)).reindex(idx).ffill()
            else:
                mom = roc(yields, int(ym_roc_d))
            st.write(source)
            st.line_chart(yields.rename("Доходность"))
            st.line_chart(mom.rename("ROC"))
            if mom.dropna().shape[0] >= 2:
                prev, cur = float(mom.dropna().iloc[-2]), float(mom.dropna().iloc[-1])
                if prev >= ym_hi and cur < prev:
                    st.success("Разворот ROC из зоны перекупленности вниз — благоприятно для акций.")
                elif prev <= ym_lo and cur > prev:
                    st.warning("Разворот ROC из зоны перепроданности вверх — неблагоприятно для акций.")
            st.caption(f"Зоны {ym_hi:.0f} / {ym_lo:.0f}")
            # Простое двойное дно/вершина: две соседние впадины или вершины в пределах 5%.
            series = yields.dropna()
            lows = series[(series.shift(1) > series) & (series.shift(-1) > series)]
            highs = series[(series.shift(1) < series) & (series.shift(-1) < series)]
            if len(lows) >= 2:
                a, b = float(lows.iloc[-2]), float(lows.iloc[-1])
                if max(a, b) and abs(a - b) / max(a, b) <= 0.05:
                    neck = float(series.loc[lows.index[-2]:lows.index[-1]].max())
                    if float(series.iloc[-1]) > neck:
                        st.info("Двойное дно доходности, шея пробита вверх.")
                    else:
                        st.info("Двойное дно доходности, шея ещё не пробита.")
            elif len(highs) >= 2:
                a, b = float(highs.iloc[-2]), float(highs.iloc[-1])
                if max(a, b) and abs(a - b) / max(a, b) <= 0.05:
                    neck = float(series.loc[highs.index[-2]:highs.index[-1]].min())
                    if float(series.iloc[-1]) < neck:
                        st.info("Двойная вершина доходности, шея пробита вниз.")
                    else:
                        st.info("Двойная вершина доходности, шея ещё не пробита.")

    with st.expander("Inflation/Deflation Ratio + KST Ratio", expanded=False):
        inf_num = st.text_input("Числитель", "MOEXOG")
        inf_den = st.text_input("Знаменатель", "RGBI")
        num = _aligned_extra(inputs, "brent" if inf_num.upper() == "BRENT" else inf_num.lower(), idx)
        den = imoex.reindex(idx) if inf_den.upper() == "IMOEX" else _aligned_extra(inputs, inf_den.lower(), idx)
        if num.dropna().shape[0] < 60:
            st.warning("Сырьевой ряд недоступен, пробую MOEXOG.")
            num = _aligned_extra(inputs, "moexog", idx)
        if den.dropna().shape[0] < 60:
            st.warning("Знаменатель недоступен, пробую RGBI, затем IMOEX.")
            den = _aligned_extra(inputs, "rgbi", idx)
            if den.dropna().shape[0] < 60:
                den = imoex.reindex(idx)
        if num.dropna().shape[0] >= 60 and den.dropna().shape[0] >= 60:
            ratio = num / den.replace(0, pd.NA)
            kf = kst_frame(ratio.dropna())
            st.line_chart(ratio.rename("Ratio"))
            st.line_chart(kf)
            if ratio.dropna().shape[0] >= 2 and float(ratio.dropna().iloc[-1]) > float(ratio.dropna().iloc[-2]) and float(kf["kst"].dropna().iloc[-1]) > 0:
                st.success("Ratio разворачивается вверх и KST Ratio > 0.")
            else:
                st.write("Инфляционный импульс не подтверждён.")


if __name__ == "__main__":
    main()
