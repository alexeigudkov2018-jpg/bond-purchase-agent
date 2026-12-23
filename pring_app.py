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
    KST_ROC,
    KST_SIGNAL,
    KST_SMA,
    DIFF_SMA,
    DIFF_SMOOTH,
    MF_ROC,
    MF_SMA,
    RATE_CHOICE,
    build_indicators,
    build_payload,
    load_inputs,
    positions_from_score,
    score_series,
)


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
    from scripts.pring_strategy import _series_from_map, align_rate, choose_rate, prepared_basket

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
    weights = pack["weights"]
    w = (weights["w_kst"], weights["w_mf"], weights["w_diff"])
    score = score_series(frame, w)
    pos = positions_from_score(score, float(threshold))
    last = frame.dropna(subset=["kst_sig", "mf_sig", "diff_sig"]).iloc[-1]
    signal_name = "LONG" if pos.iloc[-1] > 0 else "SHORT" if pos.iloc[-1] < 0 else "NEUTRAL"
    st.subheader(signal_name)
    st.write(
        f"Срез {frame.dropna().index[-1].date()} · Score {float(score.dropna().iloc[-1]):.2f} · "
        f"IMOEX {float(last['close']):.2f} · ставка {rate_id}"
    )
    chart = frame[["kst", "kst_signal", "mom_mf", "mom_px", "diffusion"]].dropna()
    st.line_chart(chart[["kst", "kst_signal"]], height=240)
    st.line_chart(chart[["mom_mf", "mom_px"]], height=240)
    st.line_chart(chart[["diffusion"]], height=240)
    st.write("Веса", weights)
    st.dataframe(pd.DataFrame(pack["backtest"]["top10"]))
    with st.expander("Описание стратегии"):
        st.markdown(
            f"""
**Название:** Стратегия Мартина Принга (Martin Pring Strategy)

**Рынок:** РФ (IMOEX + корзина акций Мосбиржи)

**Тип:** Моментум + межрыночный режим + широта рынка

**Суть:** KST, Pring Money Flow (IMOEX / {rate_id}) и Diffusion складываются в Score.

**Сигнал:** LONG при Score > +{threshold:.2f}, SHORT при Score < −{threshold:.2f}, иначе NEUTRAL.

**Прокси-ставка:** {RATE_CHOICE["why"]}

**Риски:** рынок РФ изменился после 2022 года; ступенчатая ставка запаздывает; корзина короче 20 бумаг шумна; веса бэктеста не гарантируют будущую доходность.
"""
        )


if __name__ == "__main__":
    main()
