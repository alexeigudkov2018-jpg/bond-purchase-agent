"""Отдельное окно стратегии Принга. Дашборд Pages использует тот же расчёт.

Запуск:
    pip install streamlit pandas numpy
    streamlit run pring_app.py
"""

from __future__ import annotations

import pandas as pd
import streamlit as st

from scripts.pring_steps import BNH_ALIASES, BNH_DEFAULT, RD_PAIRS, bond_net_new_high, ruble_diffusion
from scripts.pring_strategy import (
    BF_BASKET,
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
    regime_positions,
    backtest_regime,
    prepared_basket,
    prepared_bf,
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


def _step_chart(title: str, frame: pd.DataFrame) -> None:
    """Компактный график шага. Если Plotly есть, линии можно править."""
    st.caption(title)
    try:
        import plotly.graph_objects as go
        from plotly.subplots import make_subplots
    except Exception:
        st.line_chart(frame)
        return
    cols = list(frame.columns)
    fig = make_subplots(rows=len(cols), cols=1, shared_xaxes=True, vertical_spacing=0.04)
    for i, col in enumerate(cols, start=1):
        fig.add_trace(
            go.Scatter(x=frame.index, y=frame[col], name=col, mode="lines", line={"width": 1.25}),
            row=i,
            col=1,
        )
    fig.update_layout(height=160 * len(cols), margin={"l": 40, "r": 12, "t": 24, "b": 24}, dragmode="zoom")
    st.plotly_chart(fig, use_container_width=True, config={"editable": True, "displaylogo": False})
    if st.button("СТЕРЕТЬ", key="erase-" + title):
        st.caption("Пользовательские рисунки сброшены вместе с перерисовкой графика.")


def _render_step(step: str, inputs: dict, pack: dict) -> None:
    """Экраны 1–7 и шаг 2б. Шаг 8 оставляет исходные панели стратегии без изменений."""
    extras = inputs.get("extras") or {}
    st.subheader(step)
    for note in inputs.get("step_notes") or []:
        st.warning(note)
    sma_n = st.number_input("SMA", min_value=2, value=50, key="step-sma")
    roc_n = st.number_input("ROC", min_value=2, value=52, key="step-roc")

    def series(name: str) -> pd.Series:
        return _series_from_map(extras.get(name) or {})

    def panel(title: str, close: pd.Series) -> None:
        if close.dropna().shape[0] < 30:
            st.warning(title + ": ряда нет, показан запасной вариант если он задан.")
            return
        frame = pd.DataFrame({"цена": close})
        frame["SMA"] = close.rolling(int(sma_n)).mean()
        frame["ROC"] = close.pct_change(int(roc_n)) * 100
        kst = kst_frame(close.dropna())
        frame["KST"] = kst["kst"]
        _step_chart(title, frame.dropna(how="all"))

    if step.startswith("1."):
        st.write("LEI берётся из того же расчёта, что Макро-Радар: ставка, наклон КБД, RGBI, IMOEX, USD/RUB.")
        key = series("kbd10y")
        spread = series("kbdspread")
        rate = _series_from_map((inputs.get("rates") or {}).get("key"))
        c1, c2, c3 = st.columns(3)
        c1.metric("КБД 10Y", _fmt_num(None if key.dropna().empty else float(key.dropna().iloc[-1])))
        c2.metric("Спред КБД", _fmt_num(None if spread.dropna().empty else float(spread.dropna().iloc[-1])))
        c3.metric("Ставка ЦБ", _fmt_num(None if rate.dropna().empty else float(rate.dropna().iloc[-1])))
        st.caption("Значение LEI, изменение 1m/6m и режим Мёрфи считаются на вкладке Макро-Радар дашборда.")
    elif step.startswith("2."):
        panel("RUONIA", _series_from_map((inputs.get("rates") or {}).get("ruonia")))
        panel("Ключевая ставка ЦБ", _series_from_map((inputs.get("rates") or {}).get("key")))
        panel("Доходность ОФЗ", series("ofz10y") if not series("ofz10y").empty else series("kbd10y"))
    elif "Bond Net New High" in step:
        _render_bnh(inputs)
    elif "Ruble Diffusion" in step:
        _render_rd(inputs)
    elif step.startswith("3."):
        usd = series("usdrub")
        cny = series("cnyrub")
        if cny.dropna().shape[0] < 30:
            st.warning("CNY/RUB недоступен, запасной ряд — EUR/RUB или USD/RUB.")
            cny = series("eurrub") if series("eurrub").dropna().shape[0] >= 30 else usd
        panel("USD/RUB", usd)
        panel("CNY/RUB", cny)
    elif step.startswith("4."):
        panel("Мировое золото", series("xau") if not series("xau").empty else series("gldrub"))
        panel("Золото РФ", series("gldrub"))
        panel("Серебро", series("xag") if not series("xag").empty else series("slvrub"))
    elif step.startswith("5."):
        brent = series("brent")
        metal = series("moexmm")
        parts = [s / s.dropna().iloc[0] for s in (brent, metal) if s.dropna().shape[0] >= 30]
        if not parts:
            st.warning("CRB-прокси недоступен.")
        else:
            crb = sum(parts) / len(parts)
            panel("CRB Composite", crb * 100)
            rgbi = series("rgbi")
            if rgbi.dropna().shape[0] >= 30:
                ratio = (crb.reindex(rgbi.index).ffill() / rgbi.replace(0, pd.NA)).dropna()
                panel("Commodity/Bond Ratio + ROC", ratio)
                panel("Inflation/Deflation Ratio", ratio)
    elif step.startswith("6."):
        imoex = _series_from_map(inputs.get("imoex"))
        rgbi = series("rgbi")
        if rgbi.dropna().shape[0] >= 30:
            panel("Confidence Ratio", (imoex / rgbi).dropna())
        panel("IMOEX", imoex)
    elif step.startswith("7."):
        st.write("Diffusion и Bottom Fisher остаются на шаге 8 вместе с макро-радаром дашборда.")
    st.caption((pack or {}).get("disclaimer") or "")


def _bnh_series(inputs: dict, ticker: str) -> tuple[str, pd.Series]:
    """Взять запрошенный индекс или живой алиас Мосбиржи."""
    extras = inputs.get("extras") or {}
    anchor = _series_from_map(extras.get("rgbi") or {})
    last_needed = None if anchor.dropna().empty else anchor.dropna().index.max()
    for name in BNH_ALIASES.get(ticker, (ticker,)):
        series = _series_from_map(extras.get(name.lower()) or {})
        clean = series.dropna()
        if clean.shape[0] < 80:
            continue
        if last_needed is not None and clean.index.max() < last_needed - pd.Timedelta(days=7):
            continue
        return name, series
    return ticker, _series_from_map(extras.get(ticker.lower()) or {})


def _render_bnh(inputs: dict) -> None:
    """Отдельный шаг широты облигаций. Веса стратегии здесь не участвуют."""
    extras = inputs.get("extras") or {}
    for note in inputs.get("bnh_notes") or []:
        st.warning(note)
    basket_text = st.text_input("Корзина", ", ".join(BNH_DEFAULT), key="bnh-basket")
    window = int(st.number_input("Окно, сессий (52 недели = 252)", min_value=20, value=252, key="bnh-window"))
    smooth = int(st.number_input("SMA", min_value=2, value=10, key="bnh-sma"))
    hi = float(st.number_input("Зона +", value=20.0, key="bnh-hi"))
    lo = float(st.number_input("Зона -", value=-20.0, key="bnh-lo"))
    use_q = st.checkbox("Зоны по квантилям 20/80", value=False, key="bnh-q")
    bench = st.selectbox("Бенчмарк", ["RGBI", "RUABITR"], key="bnh-bench")
    bench_sma = int(st.number_input("SMA бенчмарка", min_value=2, value=50, key="bnh-bench-sma"))
    show_bottom = st.checkbox("Нижняя панель", value=True, key="bnh-bottom")

    names = [part.strip().upper() for part in basket_text.replace(";", ",").split(",") if part.strip()]
    loaded: dict[str, pd.Series] = {}
    for name in names:
        resolved, series = _bnh_series(inputs, name)
        if series.dropna().shape[0] < window:
            st.warning(f"{name}: индекс недоступен или короче окна, пропущен.")
            continue
        if resolved != name:
            st.warning(f"{name}: на ISS ряда нет, взят {resolved}.")
        loaded[resolved] = series
    if len(loaded) < 2:
        rgbi = _series_from_map(extras.get("rgbi") or {})
        if rgbi.dropna().shape[0] >= window:
            st.warning("Индексов облигаций мало, Bond Net New High падает на RGBI.")
            loaded = {"RGBI": rgbi}
    frame = bond_net_new_high(loaded, window=window, smooth=smooth)
    if frame.empty or frame["bnh"].dropna().empty:
        st.error("Bond Net New High не посчитан: нет рядов корзины.")
        return
    if use_q:
        lo = float(frame["bnh"].quantile(0.2))
        hi = float(frame["bnh"].quantile(0.8))
    last = frame.dropna(subset=["bnh"]).iloc[-1]
    zone = "перепроданность" if last["bnh"] <= lo else ("перекупленность" if last["bnh"] >= hi else "нейтрально")
    signal = "нет сигнала"
    ready = frame.dropna(subset=["bnh", "sma"])
    if len(ready) >= 3:
        tail = ready.iloc[-16:]
        prev = ready.iloc[-2]
        now = ready.iloc[-1]
        was_low = bool((tail["bnh"].iloc[:-1] <= lo).any())
        was_high = bool((tail["bnh"].iloc[:-1] >= hi).any())
        cross_up = prev["bnh"] <= prev["sma"] and now["bnh"] > now["sma"]
        cross_down = prev["bnh"] >= prev["sma"] and now["bnh"] < now["sma"]
        if was_low and now["bnh"] > prev["bnh"] and cross_up:
            signal = "разворот вверх из -20 (покупка)"
        elif was_high and now["bnh"] < prev["bnh"] and cross_down:
            signal = "разворот вниз из +20"
    improving = last["bnh"] >= (last["sma"] if pd.notna(last["sma"]) else 0)
    meaning = (
        "широта облигаций улучшается → давление на ставки вниз → для акций благоприятно."
        if improving
        else "широта облигаций ухудшается → давление на ставки вверх → для акций неблагоприятно."
    )
    st.markdown(f"**Bond Net New High: {last['bnh']:.1f}, SMA({smooth}): {last['sma']:.1f}, зона: {zone}.**")
    st.markdown(f"**Сигнал: {signal}.**")
    st.markdown(f"**Что это значит: {meaning}**")
    st.caption(f"Дата последнего бара: {frame.index[-1].date()} · загружено индексов: {len(loaded)} из {len(names)}")

    bench_series = _series_from_map(extras.get(bench.lower()) or {})
    if bench_series.dropna().shape[0] < 40:
        bench_series = _series_from_map(extras.get("rgbi") or {})
        st.warning("Бенчмарк недоступен, показан RGBI.")
    draw_key = f"pring_draw:2b:{bench}"
    st.session_state.setdefault("pring_draw", {})
    st.session_state["pring_draw"][draw_key] = {
        "basket": names,
        "window": window,
        "sma": smooth,
        "hi": hi,
        "lo": lo,
        "bench": bench,
    }
    try:
        import plotly.graph_objects as go
        from plotly.subplots import make_subplots
    except Exception:
        st.line_chart(frame[["bnh", "sma"]])
        return
    rows = 3 if show_bottom else 2
    fig = make_subplots(rows=rows, cols=1, shared_xaxes=True, vertical_spacing=0.04)
    fig.add_trace(go.Scatter(x=bench_series.index, y=bench_series, name=bench, mode="lines", line={"width": 1.15, "color": "#1a2744"}), row=1, col=1)
    fig.add_trace(
        go.Scatter(
            x=bench_series.index,
            y=bench_series.rolling(bench_sma).mean(),
            name=f"SMA {bench_sma}",
            mode="lines",
            line={"width": 1.0, "dash": "dot", "color": "#b89856"},
        ),
        row=1,
        col=1,
    )
    fig.add_trace(go.Scatter(x=frame.index, y=frame["bnh"], name="Bond Net New High", mode="lines", line={"width": 1.2, "color": "#1565c0"}), row=2, col=1)
    fig.add_trace(go.Scatter(x=frame.index, y=frame["sma"], name=f"SMA {smooth}", mode="lines", line={"width": 1.0, "dash": "dot", "color": "#1a2744"}), row=2, col=1)
    fig.add_hrect(y0=hi, y1=100, fillcolor="rgba(140,47,47,0.12)", line_width=0, row=2, col=1)
    fig.add_hrect(y0=-100, y1=lo, fillcolor="rgba(30,122,70,0.12)", line_width=0, row=2, col=1)
    fig.add_hline(y=0, line_dash="dot", line_color="#b0a48c", row=2, col=1)
    if show_bottom:
        fig.add_trace(go.Scatter(x=frame.index, y=frame["high_share"], name="Доля новых максимумов", mode="lines", line={"width": 1.1, "color": "#1e7a46"}), row=3, col=1)
        fig.add_trace(go.Scatter(x=frame.index, y=frame["low_share"], name="Доля новых минимумов", mode="lines", line={"width": 1.1, "color": "#8c2f2f"}), row=3, col=1)
        fig.add_trace(
            go.Scatter(
                x=frame.index,
                y=frame["bnh"].diff(52),
                name="Изменение за 52",
                mode="lines",
                line={"width": 1.05, "dash": "dot", "color": "#1a3f66"},
            ),
            row=3,
            col=1,
        )
    fig.update_layout(height=150 * rows + 40, margin={"l": 40, "r": 12, "t": 24, "b": 24}, dragmode="zoom")
    st.plotly_chart(
        fig,
        use_container_width=True,
        config={"editable": True, "displaylogo": False, "modeBarButtonsToAdd": ["drawline", "drawopenpath", "drawrect", "eraseshape"]},
        key=draw_key,
    )
    if st.button("СТЕРЕТЬ", key="erase-bnh"):
        st.session_state["pring_draw"].pop(draw_key, None)
        st.caption("Пользовательские рисунки сброшены вместе с перерисовкой графика.")


def _render_rd(inputs: dict) -> None:
    """Диффузия рубля. CNY/RUB — основная пара, USD/RUB — подтверждение."""
    extras = inputs.get("extras") or {}
    basket_text = st.text_input(
        "Корзина",
        "CNY/RUB, USD/RUB, EUR/RUB, GBP/RUB, JPY/RUB, HKD/RUB, TRY/RUB, KZT/RUB",
        key="rd-basket",
    )
    sma_n = int(st.number_input("SMA пар", min_value=2, value=40, key="rd-sma"))
    smooth = int(st.number_input("SMA diffusion", min_value=2, value=10, key="rd-smooth"))
    hi = float(st.number_input("Зона перекупленности", value=80.0, key="rd-hi"))
    lo = float(st.number_input("Зона перепроданности", value=20.0, key="rd-lo"))
    roc_n = int(st.number_input("ROC", min_value=2, value=52, key="rd-roc"))
    show_back = st.checkbox("Показывать фоновые пары", value=False, key="rd-back")
    for note in inputs.get("rd_notes") or []:
        background = any(name in note for name in ("EUR/RUB", "GBP/RUB", "JPY/RUB", "HKD/RUB", "TRY/RUB", "KZT/RUB"))
        if background and not show_back and "недоступна" not in note:
            continue
        st.warning(note)
    key_by_name = {label: key for label, key, _code, _nom in RD_PAIRS}
    names = [part.strip().upper() for part in basket_text.split(",") if part.strip()]
    loaded: dict[str, pd.Series] = {}
    for name in names:
        if not show_back and name not in ("CNY/RUB", "USD/RUB"):
            continue
        key = key_by_name.get(name)
        series = _series_from_map(extras.get(key) or {}) if key else pd.Series(dtype=float)
        if series.dropna().shape[0] < sma_n:
            st.warning(f"{name}: пара недоступна, пропущена.")
            continue
        loaded[name] = series
    if len(loaded) < 2:
        st.warning("Для Ruble Diffusion нужно минимум две пары, использованы доступные.")
    frame = ruble_diffusion(loaded, sma_n=sma_n, smooth=smooth)
    if frame.empty or frame["diffusion"].dropna().empty:
        st.error("Ruble Diffusion не посчитан.")
        return
    last = frame.dropna(subset=["diffusion"]).iloc[-1]
    zone = "перепроданность" if last["diffusion"] < lo else ("перекупленность" if last["diffusion"] > hi else "нейтрально")

    def _above(name: str):
        series = loaded.get(name)
        if series is None or series.dropna().shape[0] < sma_n:
            return None
        clean = series.dropna()
        return bool(clean.iloc[-1] > clean.rolling(sma_n).mean().iloc[-1])

    cny_up = _above("CNY/RUB")
    usd_up = _above("USD/RUB")
    diverged = cny_up is not None and usd_up is not None and cny_up != usd_up
    signal = "нет сигнала"
    ready = frame.dropna(subset=["diffusion"])
    if len(ready) >= 2:
        prev = ready.iloc[-2]
        now = ready.iloc[-1]
        # Разворот только с предыдущего бара внутри зоны.
        if prev["diffusion"] < lo and now["diffusion"] > prev["diffusion"]:
            signal = "разворот вверх"
        elif prev["diffusion"] > hi and now["diffusion"] < prev["diffusion"]:
            signal = "разворот вниз"
    weak = last["diffusion"] >= (last["sma"] if pd.notna(last["sma"]) else 50)
    st.markdown(f"**Ruble Diffusion: {last['diffusion']:.1f}, SMA({smooth}): {last['sma']:.1f}, зона: {zone}.**")
    st.markdown(
        "**CNY/RUB (основная): "
        + ("нет данных" if cny_up is None else ("выше" if cny_up else "ниже"))
        + f" SMA({sma_n}) → рубль "
        + ("без оценки" if cny_up is None else ("слабеет" if cny_up else "укрепляется"))
        + " к юаню.**"
    )
    st.markdown(
        "**USD/RUB (дополнительная): "
        + ("нет данных" if usd_up is None else ("выше" if usd_up else "ниже"))
        + f" SMA({sma_n}) → "
        + ("нет сравнения" if cny_up is None or usd_up is None else ("дивергенция с CNY/RUB" if diverged else "подтверждает CNY/RUB"))
        + ".**"
    )
    st.markdown("**Дивергенция CNY/RUB vs USD/RUB: " + ("нет данных" if cny_up is None or usd_up is None else ("есть" if diverged else "нет")) + ".**")
    st.markdown(f"**Сигнал: {signal}.**")
    st.markdown(
        "**Что это значит для акций/сырья: "
        + (
            "рубль слабеет к корзине → рублёвая цена сырья выше, экспортёрам легче."
            if weak
            else "рубль укрепляется к корзине → рублёвая цена сырья ниже, импорт дешевле."
        )
        + "**"
    )
    st.caption(f"Дата последнего бара: {frame.dropna(subset=['diffusion']).index[-1].date()} · загружено пар: {len(loaded)} из {2 if not show_back else len(names)}")

    draw_key = "pring_draw:3b:ruble"
    st.session_state.setdefault("pring_draw", {})
    st.session_state["pring_draw"][draw_key] = {"basket": names, "sma": sma_n, "smooth": smooth, "back": show_back}
    try:
        import plotly.graph_objects as go
        from plotly.subplots import make_subplots
    except Exception:
        st.line_chart(frame[["diffusion", "sma"]])
        return
    fig = make_subplots(rows=3, cols=1, shared_xaxes=True, vertical_spacing=0.04)
    for name, series in loaded.items():
        main = name == "CNY/RUB"
        clean = series.dropna()
        base = float(clean.iloc[0]) if not clean.empty else None
        fig.add_trace(
            go.Scatter(
                x=series.index,
                y=(series / base * 100.0) if base else series,
                name=name,
                mode="lines",
                line={"width": 1.7 if main else 1.05, "color": "#0b57d0" if main else "#1a2744", "dash": "solid" if main else "dot"},
            ),
            row=1,
            col=1,
        )
        fig.add_trace(
            go.Scatter(
                x=series.index,
                y=(series.rolling(sma_n).mean() / base * 100.0) if base else series,
                name="SMA " + name,
                mode="lines",
                line={"width": 1.0, "dash": "dot", "color": "#d97706" if main else "#b89856"},
            ),
            row=1,
            col=1,
        )
    fig.add_trace(go.Scatter(x=frame.index, y=frame["diffusion"], name="Ruble Diffusion", mode="lines", line={"width": 1.25, "color": "#1565c0"}), row=2, col=1)
    fig.add_trace(go.Scatter(x=frame.index, y=frame["sma"], name=f"SMA {smooth}", mode="lines", line={"width": 1.0, "dash": "dot"}), row=2, col=1)
    fig.add_hrect(y0=hi, y1=100, fillcolor="rgba(140,47,47,0.12)", line_width=0, row=2, col=1)
    fig.add_hrect(y0=0, y1=lo, fillcolor="rgba(30,122,70,0.12)", line_width=0, row=2, col=1)
    fig.add_hline(y=50, line_dash="dot", row=2, col=1)
    # Процентный ROC и KST на ступенчатой diffusion взрываются у нуля.
    fig.add_trace(
        go.Scatter(
            x=frame.index,
            y=frame["diffusion"].diff(roc_n),
            name=f"Изменение за {roc_n}",
            mode="lines",
            line={"width": 1.15, "color": "#1a2744"},
        ),
        row=3,
        col=1,
    )
    fig.add_hline(y=0, line_dash="dot", row=3, col=1)
    fig.update_layout(height=520, margin={"l": 40, "r": 12, "t": 24, "b": 24}, dragmode="zoom")
    st.plotly_chart(
        fig,
        use_container_width=True,
        config={"editable": True, "displaylogo": False, "modeBarButtonsToAdd": ["drawline", "drawopenpath", "drawrect", "eraseshape"]},
        key=draw_key,
    )
    if st.button("СТЕРЕТЬ", key="erase-rd"):
        st.session_state["pring_draw"].pop(draw_key, None)
        st.caption("Пользовательские рисунки сброшены вместе с перерисовкой графика.")


def main() -> None:
    st.set_page_config(page_title="Стратегия Мартина Принга", layout="wide")
    st.title("Стратегия Мартина Принга")
    st.caption("Рынок РФ · IMOEX и корзина Мосбиржи")
    @st.cache_data(show_spinner=False)
    def _cached_inputs() -> dict:
        return load_inputs()

    inputs = _cached_inputs()
    if not inputs.get("imoex"):
        st.error("Нет data/derived/pring_strategy_inputs.json. Сначала: python -m scripts.pring_strategy --dashboard")
        return

    with st.sidebar:
        rate = st.selectbox("Прокси-ставка", ["ruonia", "ofz1y", "key"], format_func=lambda x: {"ruonia": "RUONIA", "ofz1y": "ОФЗ 1Y", "key": "Ключевая ставка"}[x])
        threshold = st.number_input("Порог Score", min_value=0.1, max_value=0.9, value=DEFAULT_THRESHOLD, step=0.05)
        st.caption("Порог 0.5–0.6 уменьшает число сделок и повышает качество сигналов. Порог 0.3 — более агрессивный режим.")
        defense = st.selectbox("Защитный актив при Score <= порога", ["ofz", "cash"], format_func=lambda x: "ОФЗ (RGBI)" if x == "ofz" else "Кэш (0%)")
        long_only = st.checkbox("Только LONG / защита (без шортов)", value=True)
        cr_filter = st.checkbox("LONG только при Risk-On", value=False)
        tickers = st.text_input("Корзина Diffusion", ",".join(DEFAULT_BASKET))
        bf_tickers = st.text_input("Корзина Bottom Fisher", ",".join(BF_BASKET))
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
    step = st.radio(
        "Разбор рынка сверху вниз",
        [
            "1. Макро и LEI",
            "2. Деньги и ставки",
            "2б. Bond Net New High (РФ)",
            "3. Валюты",
            "3б. Ruble Diffusion (РФ)",
            "4. Золото и серебро",
            "5. Сырьё и инфляция (CRB)",
            "6. Облигации vs Акции",
            "7. Широта рынка",
            "8. Итог: Стратегия Мартина Принга",
        ],
        horizontal=False,
    )
    if not step.startswith("8."):
        _render_step(step, inputs, pack)
        return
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
    last = frame.dropna(subset=["kst_sig", "mf_sig", "diff_sig"]).iloc[-1]
    last_score = float(score.dropna().iloc[-1])
    rgbi = _aligned_extra(inputs, "rgbi", frame.index)
    defense_used = defense
    if defense_used == "ofz" and rgbi.dropna().shape[0] < 60:
        st.warning("RGBI недоступен: защита переключена на кэш.")
        defense_used = "cash"
    risk_on = True
    if cr_filter:
        # Опциональный фильтр: LONG только если Confidence Ratio в Risk-On.
        cr_safe = rgbi if rgbi.dropna().shape[0] >= 60 else _aligned_extra(inputs, "rgbitr", frame.index)
        if cr_safe.dropna().shape[0] >= 60:
            cr_ratio = imoex.reindex(frame.index) / cr_safe.replace(0, pd.NA)
            cr_sma = sma(cr_ratio, 50)
            cr_roc = roc(cr_ratio, 10)
            risk_on = float(cr_ratio.iloc[-1]) > float(cr_sma.iloc[-1]) and float(cr_roc.iloc[-1]) > 0
        else:
            st.warning("Confidence Ratio недоступен, фильтр Risk-On не применён.")
    if long_only:
        pos = regime_positions(score, float(threshold))
        long_ok = last_score > float(threshold) and (risk_on or not cr_filter)
        signal_name = "LONG (акции)" if long_ok else ("ЗАЩИТА: КЭШ" if defense_used == "cash" else "ЗАЩИТА: ОФЗ")
    else:
        pos = positions_from_score(score, float(threshold))
        signal_name = "LONG" if pos.iloc[-1] > 0 else "SHORT" if pos.iloc[-1] < 0 else "NEUTRAL"
    st.subheader(signal_name)
    st.write(
        f"Срез {frame.dropna().index[-1].date()} · Score {last_score:.2f} · порог {float(threshold):.2f} · "
        f"защита {'кэш' if defense_used == 'cash' else 'ОФЗ'} · IMOEX {float(last['close']):.2f} · ставка {rate_id}"
    )
    if cr_filter:
        st.caption("Фильтр Confidence Ratio включён: LONG только вместе с Risk-On.")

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

**Правило:** стратегия используется как фильтр режима: LONG при Score > +порог, иначе защита (кэш или ОФЗ). Шорты отключены. Защитный актив выбирается в UI. Порог сейчас {threshold:.2f}, по умолчанию 0.5.

**Сырьевой числитель:** составной индекс MOEXOG + MOEXMM, знаменатель RGBI.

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
        bt = st.session_state.get("pring_metrics") or (pack.get("backtest") or {})
        rows = []
        for defense_key, defense_label in (("cash", "Кэш"), ("ofz", "ОФЗ")):
            block = bt.get(defense_key) or {}
            for label, key in (("In-sample (2015–2020)", "in_sample"), ("Out-of-sample (2021–2026)", "out_of_sample")):
                item = block.get(key) or {}
                rows.append({
                    "Защита": defense_label,
                    "Порог": bt.get("threshold", threshold),
                    "Период": label,
                    "CAGR": _fmt_pct(item.get("cagr")) if item else "метрики не найдены",
                    "Sharpe": _fmt_num(item.get("sharpe"), 3) if item else "метрики не найдены",
                    "MaxDD": _fmt_pct(item.get("maxdd")) if item else "метрики не найдены",
                    "Win Rate": _fmt_pct(item.get("win_rate")) if item else "метрики не найдены",
                    "Сделок": item.get("trades") if item else "метрики не найдены",
                    "% времени в акциях": _fmt_pct(item.get("time_in_stocks")) if item else "метрики не найдены",
                    "% времени в защите": _fmt_pct(item.get("time_in_defense")) if item else "метрики не найдены",
                })
        st.dataframe(pd.DataFrame(rows), hide_index=True)
        thr_rows = []
        for level in ("0.3", "0.5", "0.6"):
            block = (bt.get("thresholds") or {}).get(level) or {}
            for defense_key, defense_label in (("cash", "Кэш"), ("ofz", "ОФЗ")):
                part = block.get(defense_key) or {}
                for label, key in (("In-sample (2015–2020)", "in_sample"), ("Out-of-sample (2021–2026)", "out_of_sample")):
                    item = part.get(key) or {}
                    thr_rows.append({
                        "Защита": defense_label,
                        "Порог": float(level),
                        "Период": label,
                        "CAGR": _fmt_pct(item.get("cagr")) if item else "метрики не найдены",
                        "Sharpe": _fmt_num(item.get("sharpe"), 3) if item else "метрики не найдены",
                        "MaxDD": _fmt_pct(item.get("maxdd")) if item else "метрики не найдены",
                        "Win Rate": _fmt_pct(item.get("win_rate")) if item else "метрики не найдены",
                        "Сделок": item.get("trades") if item else "метрики не найдены",
                    })
        st.caption("Пороги 0.3 / 0.5 / 0.6 на тех же весах")
        st.dataframe(pd.DataFrame(thr_rows), hide_index=True)
        buy = bt.get("buy_hold") or {}
        st.dataframe(
            pd.DataFrame(
                [
                    {
                        "Период": "In-sample (2015–2020)",
                        "CAGR": _fmt_pct((buy.get("in_sample") or {}).get("cagr")),
                        "Sharpe": _fmt_num((buy.get("in_sample") or {}).get("sharpe"), 3),
                        "MaxDD": _fmt_pct((buy.get("in_sample") or {}).get("maxdd")),
                    },
                    {
                        "Период": "Out-of-sample (2021–2026)",
                        "CAGR": _fmt_pct((buy.get("out_of_sample") or {}).get("cagr")),
                        "Sharpe": _fmt_num((buy.get("out_of_sample") or {}).get("sharpe"), 3),
                        "MaxDD": _fmt_pct((buy.get("out_of_sample") or {}).get("maxdd")),
                    },
                ]
            ),
            hide_index=True,
        )
        st.caption("Последний расчёт: " + str(st.session_state.get("pring_metrics_at") or pack.get("metrics_as_of") or "—"))
        if st.button("Пересчитать метрики"):
            with st.spinner("Считаю метрики на зафиксированных весах…"):
                st.session_state["pring_metrics"] = backtest_regime(frame, rgbi, float(threshold))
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
        bf_names = [x.strip().upper() for x in bf_tickers.split(",") if x.strip()]
        bf_map = prepared_bf({k: _series_from_map(v) for k, v in (inputs.get("basket") or {}).items()})
        loaded = 0
        for ticker in bf_names:
            series = bf_map.get(ticker, pd.Series(dtype=float)).reindex(idx).ffill()
            if series.dropna().shape[0] < 60:
                st.warning(f"{ticker}: мало цен для Bottom Fisher")
                continue
            loaded += 1
            kf = kst_frame(series)
            rising = kf["kst"] > kf["kst"].shift(1)
            falling = kf["kst"] < kf["kst"].shift(1)
            spring += ((kf["kst"] > kf["signal"]) & rising).astype(float)
            winter += ((kf["kst"] < kf["signal"]) & falling).astype(float)
            total += kf["kst"].notna().astype(float)
        st.write(f"Загружено {loaded} из {len(bf_names)}")
        if loaded < 10:
            st.warning("Корзина менее 10 бумаг — Bottom Fisher шумен, результаты ненадёжны")
        elif loaded < 15:
            st.info("Корзина менее 15 бумаг — возможен повышенный шум")
        else:
            st.success(f"Корзина достаточна ({loaded} бумаг)")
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
        inf_num = st.selectbox(
            "Числитель",
            ["COMPOSITE", "MOEXOG", "MOEXMM", "BRENT"],
            format_func=lambda x: "Составной (MOEXOG + MOEXMM)" if x == "COMPOSITE" else x,
        )
        w_og = st.number_input("Вес MOEXOG", min_value=0.0, max_value=1.0, value=0.5, step=0.05)
        w_mm = st.number_input("Вес MOEXMM", min_value=0.0, max_value=1.0, value=0.5, step=0.05)
        inf_den = st.text_input("Знаменатель", "RGBI")
        if inf_num == "COMPOSITE":
            og = _aligned_extra(inputs, "moexog", idx)
            mm = _aligned_extra(inputs, "moexmm", idx)
            if og.dropna().shape[0] < 60 and mm.dropna().shape[0] >= 60:
                st.warning("MOEXOG недоступен, составной ряд взят по MOEXMM.")
                num = mm / mm.dropna().iloc[0]
            elif mm.dropna().shape[0] < 60 and og.dropna().shape[0] >= 60:
                st.warning("MOEXMM недоступен, составной ряд взят по MOEXOG.")
                num = og / og.dropna().iloc[0]
            elif og.dropna().shape[0] >= 60 and mm.dropna().shape[0] >= 60:
                scale = w_og + w_mm if (w_og + w_mm) else 1.0
                num = (w_og / scale) * (og / og.dropna().iloc[0]) + (w_mm / scale) * (mm / mm.dropna().iloc[0])
            else:
                st.warning("MOEXOG и MOEXMM недоступны.")
                num = og
        else:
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
            ratio = (num / den.replace(0, pd.NA)).astype(float)
            kf = kst_frame(ratio.dropna())
            ratio_sma = ratio.rolling(50).mean()
            st.caption("Inflation/Deflation Ratio (Composite: MOEXOG + MOEXMM) / RGBI" if inf_num == "COMPOSITE" else f"Inflation/Deflation Ratio ({inf_num}) / {inf_den}")
            try:
                import plotly.graph_objects as go
                from plotly.subplots import make_subplots
            except Exception:
                go = None
            if go is None:
                st.line_chart(pd.DataFrame({"Сырьё": num, "ОФЗ": den}))
                st.line_chart(pd.DataFrame({"Ratio": ratio, "SMA50": ratio_sma}))
                st.line_chart(kf)
            else:
                fig = make_subplots(rows=3, cols=1, shared_xaxes=True, vertical_spacing=0.06, subplot_titles=(
                    "Сырьё (композит) vs ОФЗ (нормировано, база 100)",
                    "Отношение Сырьё / ОФЗ (Ratio) + SMA(50)",
                    "KST Ratio + Signal (нулевая линия)",
                ))
                base_num = num / num.dropna().iloc[0] * 100
                base_den = den / den.dropna().iloc[0] * 100
                fig.add_trace(go.Scatter(x=base_num.index, y=base_num, name="Сырьё, база 100", line={"color": "#111111", "width": 1.25}), row=1, col=1)
                fig.add_trace(go.Scatter(x=base_den.index, y=base_den, name="ОФЗ, база 100", opacity=0.8, line={"color": "#d97706", "width": 1.0, "dash": "dot"}), row=1, col=1)
                fig.add_trace(go.Scatter(x=ratio.index, y=ratio, name="Ratio", line={"color": "#1565c0", "width": 1.25}), row=2, col=1)
                fig.add_trace(go.Scatter(x=ratio_sma.index, y=ratio_sma, name="SMA(50)", opacity=0.8, line={"color": "#6b7280", "width": 1.0, "dash": "dashdot"}), row=2, col=1)
                fig.add_trace(go.Scatter(x=kf.index, y=kf["kst"], name="KST Ratio (моментум отношения)", line={"color": "#1a2744", "width": 1.25}), row=3, col=1)
                fig.add_trace(go.Scatter(x=kf.index, y=kf["signal"], name="Signal (SMA 9)", opacity=0.8, line={"color": "#b91c1c", "width": 1.0, "dash": "dot"}), row=3, col=1)
                fig.add_hline(y=0, row=3, col=1)
                fig.add_hrect(y0=20, y1=60, fillcolor="rgba(30,122,70,0.12)", line_width=0, row=3, col=1)
                fig.add_hrect(y0=-60, y1=-20, fillcolor="rgba(185,28,28,0.12)", line_width=0, row=3, col=1)
                fig.update_yaxes(title_text="Ratio (сырьё / ОФЗ)", row=2, col=1)
                fig.update_layout(height=680, dragmode="zoom", legend={"orientation": "h"})
                st.plotly_chart(fig, use_container_width=True, config={"editable": True, "displaylogo": False})
                if st.button("СТЕРЕТЬ", key="erase-inflation"):
                    st.caption("Пользовательские рисунки сброшены вместе с перерисовкой графика.")
            clean = ratio.dropna()
            last = float(clean.iloc[-1])
            ch3 = (last / float(clean.iloc[-64]) - 1) * 100 if len(clean) > 64 else None
            ch12 = (last / float(clean.iloc[-253]) - 1) * 100 if len(clean) > 253 else None
            since = clean[clean.index >= "2021-01-01"]
            peak = float(since.max()) if not since.empty else None
            drop = (last / peak - 1) * 100 if peak else None
            k_last = float(kf["kst"].dropna().iloc[-1])
            s_last = float(kf["signal"].dropna().iloc[-1])
            crossed = False
            if kf["kst"].dropna().shape[0] > 1 and kf["signal"].dropna().shape[0] > 1:
                prev = float(kf["kst"].dropna().iloc[-2] - kf["signal"].dropna().iloc[-2])
                now_gap = k_last - s_last
                crossed = prev == 0 or now_gap == 0 or prev * now_gap < 0
            if k_last > 0 and k_last > s_last:
                regime = "инфляционный импульс подтверждён"
            elif len(clean) > 1 and last > float(clean.iloc[-2]):
                regime = "разворот вверх"
            else:
                regime = "инфляционный импульс не подтверждён"
            stronger = ch3 is not None and ch3 >= 0
            st.markdown(f"**Ratio сейчас: {last:.4f}, изменение за 3м: {ch3:.2f}%, за 12м: {ch12:.2f}%.**" if ch3 is not None and ch12 is not None else f"**Ratio сейчас: {last:.4f}.**")
            st.write(f"Максимум с 2021: {peak:.4f}, текущее падение от максимума: {drop:.2f}%.")
            st.write(f"KST Ratio: {k_last:.2f} ({'выше' if k_last > 0 else 'ниже'} нуля), Signal: {s_last:.2f}, пересечение: {'да' if crossed else 'нет'}.")
            st.write(f"Режим: {regime}.")
            st.write("Что это значит: " + ("сырьё сильнее ОФЗ; для сырьевых акций (LKOH, GAZP, GMKN) фон благоприятный." if stronger else "сырьё слабее ОФЗ; для сырьевых акций (LKOH, GAZP, GMKN) фон неблагоприятный."))
            st.write(f"Дата последнего бара: {clean.index[-1].strftime('%Y-%m-%d')}.")
            with st.expander("Как читать"):
                st.write("Панель A: кто растёт быстрее — сырьё или ОФЗ.")
                st.write("Панель B: отношение сырьё/ОФЗ. Рост = инфляционный импульс, падение = дезинфляционный.")
                st.write("Панель C: KST Ratio — скорость изменения отношения. Выше нуля и выше Signal = импульс подтверждён.")


if __name__ == "__main__":
    main()
