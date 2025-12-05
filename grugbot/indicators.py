# indicators.py

import pandas as pd
import talib


def add_indicators(df: pd.DataFrame) -> pd.DataFrame:
    """
    Recebe DF com colunas open, high, low, close, volume, t
    Retorna DF com EMA20, RSI, MACD, MACD signal, MACD hist.
    """
    if df is None or df.empty:
        return df

    df = df.copy()
    close = df["close"].values

    df["ema20"] = talib.EMA(close, 20)
    df["rsi"] = talib.RSI(close, 14)
    macd, macd_sig, macd_hist = talib.MACD(close)
    df["macd"] = macd
    df["macd_sig"] = macd_sig
    df["macd_hist"] = macd_hist

    return df
