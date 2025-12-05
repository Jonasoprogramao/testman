# grok_client.py

import requests
import datetime
import pandas as pd
from . import config
from .data_store import store
from . import indicators


def build_market_snapshot(tf: str) -> pd.DataFrame:
    df = store.get_klines(tf)
    if df is None or df.empty:
        return df

    df = indicators.add_indicators(df)
    return df.tail(100)  # limita tamanho do snapshot


def analyze_with_grok(tf: str, symbol: str) -> str:
    df = build_market_snapshot(tf)
    if df is None or df.empty:
        return "Sem dados suficientes para análise."

    ticker = store.get_ticker()
    trades = store.get_trades()

    dados = df.reset_index().round(5).to_dict("records")
    now = datetime.datetime.utcnow().isoformat()

    prompt = f"""
Você é o GRUG, trader de futuros perpétuos na MEXC.

Par: {symbol}
Timeframe: {tf}
Horário UTC: {now}

Último ticker:
{ticker}

Alguns dos últimos trades:
{trades[:10]}

Últimos candles (com indicadores) em JSON:
{dados}

Faça uma análise profissional em português:
- Tendência principal (alta/baixa/lateral)
- Leitura de EMA20, RSI, MACD
- Qual o contexto: scalp, day trade, swing
- Pontos de atenção (volatilidade, liquidez, compressão, rompimento)
- Quando faz sentido operar e quando é melhor ficar de fora
- Conclusão com viés: LONG / SHORT / NEUTRO (NÃO é recomendação)
    """

    payload = {
        "model": "grok-2-latest",
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.6,
    }

    try:
        r = requests.post(
            "https://api.x.ai/v1/chat/completions",
            json=payload,
            headers={"Authorization": f"Bearer {config.API_KEY_DO_GROK}"},
            timeout=25,
        )
        data = r.json()
        return data["choices"][0]["message"]["content"]
    except Exception as e:
        return f"Erro na análise do Grok: {e}"
