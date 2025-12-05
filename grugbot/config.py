# config.py

# === GROK ===
API_KEY_DO_GROK = "COLOQUE_SUA_KEY_AQUI"

# === MEXC FUTURES WS ===
MEXC_WS_ENDPOINT = "wss://contract.mexc.com/edge"  # endpoint oficial WS futures

# Par padrão (linear perp)
DEFAULT_SYMBOL = "BTC_USDT"

# Timeframes suportados (Dash) -> intervalos usados no sub.kline da MEXC
# doc: Min1, Min5, Min15, Min30, Min60, Hour4, ... :contentReference[oaicite:5]{index=5}
TIMEFRAME_TO_INTERVAL = {
    "1m": "Min1",
    "5m": "Min5",
    "10m": "Min10",   # MEXC NÃO tem Min10 oficial – vamos usar Min5 ou Min15 como aproximação se necessário
    "15m": "Min15",
    "30m": "Min30",
    "1h": "Min60",
    "4h": "Hour4",
}

# Para evitar complicação com Min10 (não existe oficialmente), podemos mapear 10m -> Min5 (2 candles)
TF_FALLBACK = {
    "10m": "Min5",  # simplificação (você pode depois construir 10m agregando 2 candles de 5m)
}

SUPPORTED_TIMEFRAMES = list(TIMEFRAME_TO_INTERVAL.keys())

# quantidade máxima de candles mantidos em memória por timeframe
MAX_CANDLES = 500

# quantos níveis de livro mostrar
ORDERBOOK_LEVELS = 10

# quantos trades manter na tape
MAX_TRADES = 40
