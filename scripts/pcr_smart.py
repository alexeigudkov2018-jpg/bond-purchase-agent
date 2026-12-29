"""Смарт-PCR: SUM(Put,10)/SUM(Call,10) для MIX + RSI-прокси для пробелов."""
from __future__ import annotations

import numpy as np
import pandas as pd

PCR_WIN = 10


def calculate_smart_pcr(
    df_imoex: pd.DataFrame, df_options: pd.DataFrame | None = None
) -> pd.DataFrame:
    """
    df_imoex: колонки date, close; опционально high, low, open.
    df_options: date, put_vol, call_vol (из mix_options_pcr_daily.csv).
    """
    df = df_imoex.copy()
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df = df.dropna(subset=["date"]).sort_values("date").reset_index(drop=True)
    if df.empty:
        return pd.DataFrame(
            columns=["date", "close", "put_vol", "call_vol", "pcr10", "is_proxy"]
        )

    for col in ("high", "low", "open"):
        if col not in df.columns:
            df[col] = df["close"]
    df["close"] = pd.to_numeric(df["close"], errors="coerce")
    df["high"] = pd.to_numeric(df["high"], errors="coerce").fillna(df["close"])
    df["low"] = pd.to_numeric(df["low"], errors="coerce").fillna(df["close"])

    delta = df["close"].diff()
    gain = delta.where(delta > 0, 0.0).ewm(alpha=1 / 14, adjust=False).mean()
    loss = (-delta.where(delta < 0, 0.0)).ewm(alpha=1 / 14, adjust=False).mean()
    rs = gain / loss.replace(0, np.nan)
    rsi = 100 - (100 / (1 + rs))
    rsi = rsi.fillna(50)

    span = (df["high"] - df["low"]).replace(0, np.nan)
    daily_drop = (df["high"] - df["close"]) / span
    drop_smooth = daily_drop.fillna(0.5).rolling(10, min_periods=1).mean()

    raw_proxy = 1.0 + ((50 - rsi) * 0.011) + ((drop_smooth - 0.5) * 0.25)
    df["pcr_proxy"] = raw_proxy.rolling(5, min_periods=1).mean().clip(0.65, 1.45)

    opt = (
        df_options.copy()
        if df_options is not None and not df_options.empty
        else pd.DataFrame(columns=["date", "put_vol", "call_vol"])
    )
    if not opt.empty:
        opt["date"] = pd.to_datetime(opt["date"], errors="coerce")
        opt["put_vol"] = pd.to_numeric(opt["put_vol"], errors="coerce")
        opt["call_vol"] = pd.to_numeric(opt["call_vol"], errors="coerce")
    else:
        opt = pd.DataFrame(columns=["date", "put_vol", "call_vol"])

    df = df.merge(opt[["date", "put_vol", "call_vol"]], on="date", how="left")

    sum_put_10 = df["put_vol"].rolling(PCR_WIN, min_periods=1).sum()
    sum_call_10 = df["call_vol"].rolling(PCR_WIN, min_periods=1).sum()
    valid_days = df["put_vol"].notna().rolling(PCR_WIN, min_periods=1).sum()

    df["pcr_real"] = np.where(
        (valid_days >= 3) & (sum_call_10 > 10),
        (sum_put_10 / sum_call_10).clip(0.45, 1.75),
        np.nan,
    )

    df["pcr10"] = df["pcr_real"].fillna(df["pcr_proxy"]).round(3)
    df["is_proxy"] = df["pcr_real"].isna()

    df["date"] = df["date"].dt.strftime("%Y-%m-%d")
    return df[
        ["date", "close", "put_vol", "call_vol", "pcr10", "is_proxy"]
    ].copy()