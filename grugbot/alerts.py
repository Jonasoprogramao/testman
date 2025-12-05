# alerts.py

import pandas as pd


def build_alerts(df: pd.DataFrame):
    """
    Retorna uma lista de strings com alertas simples com base no RSI, MACD etc.
    """
    alerts = []
    if df is None or df.empty:
        return ["Sem dados suficientes para alertas."]

    last = df.iloc[-1]

    rsi = last.get("rsi")
    macd = last.get("macd")
    macd_sig = last.get("macd_sig")

    if rsi is not None:
        if rsi > 70:
            alerts.append("⚠️ RSI acima de 70 (sobrecomprado).")
        elif rsi < 30:
            alerts.append("⚠️ RSI abaixo de 30 (sobrevendido).")

    if macd is not None and macd_sig is not None:
        if macd > macd_sig:
            alerts.append("📈 MACD acima da signal (viés altista).")
        elif macd < macd_sig:
            alerts.append("📉 MACD abaixo da signal (viés baixista).")

    if not alerts:
        alerts.append("✅ Nenhum alerta crítico no momento.")

    return alerts
