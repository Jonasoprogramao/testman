# backend.py
import os
import asyncio
import json
import threading
import time
from typing import Dict, Any, List

import pandas as pd
import numpy as np
import talib
import websocket
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse
import requests
import math

# ===================== CONFIG =====================

MEXC_WS_ENDPOINT = "wss://contract.mexc.com/edge"
SYMBOL = "BTC_USDT"

TIMEFRAMES = {
    "1m": "Min1",
    "5m": "Min5",
    "15m": "Min15",
    "30m": "Min30",
}

MAX_CANDLES = 500
MAX_TRADES = 60
ORDERBOOK_LEVELS = 15

# ===================== GROK (xAI) =====================

# Agora a API key NÃO fica hardcoded no código.
# Defina a variável de ambiente GROK_API_KEY no sistema / servidor.
GROK_API_KEY = os.getenv("GROK_API_KEY")
GROK_URL = "https://api.x.ai/v1/chat/completions"

if not GROK_API_KEY:
    # Só um aviso no log; o endpoint /grok vai tratar isso também.
    print(
        "[AVISO] Variável de ambiente GROK_API_KEY não está definida. "
        "As chamadas ao endpoint /grok vão falhar até que você configure."
    )


# ===================== HELPERS =====================


def safe_float(v):
    """Converte valores numéricos para float normal ou None (para JSON)."""
    if v is None:
        return None
    try:
        if isinstance(v, (float, np.floating, int, np.integer)):
            if math.isnan(float(v)) or math.isinf(float(v)):
                return None
            return float(v)
        return float(v)
    except Exception:
        return None


# ===================== STATE (STORE) =====================


class MarketStore:
    def __init__(self):
        self.lock = threading.Lock()
        self.klines: Dict[str, pd.DataFrame] = {
            tf: pd.DataFrame(
                columns=["t", "open", "high", "low", "close", "volume"]
            )
            for tf in TIMEFRAMES.keys()
        }
        self.trades: List[Dict[str, Any]] = []
        self.orderbook: Dict[str, Any] = {"bids": [], "asks": [], "ts": None}
        self.ticker: Dict[str, Any] = {}

    # ---- kline ----
    def update_kline(self, interval: str, data: Dict[str, Any]):
        tf = None
        for k, v in TIMEFRAMES.items():
            if v == interval:
                tf = k
                break
        if tf is None:
            return

        with self.lock:
            df = self.klines[tf]
            start_time = int(data["t"])
            row = {
                "t": start_time,
                "open": float(data["o"]),
                "high": float(data["h"]),
                "low": float(data["l"]),
                "close": float(data["c"]),
                "volume": float(data.get("v", data.get("q", 0.0))),
            }

            idx = df.index[df["t"] == start_time].tolist()
            if idx:
                df.iloc[idx[0]] = row
            else:
                df = pd.concat([df, pd.DataFrame([row])], ignore_index=True)
                if len(df) > MAX_CANDLES:
                    df = df.iloc[-MAX_CANDLES:].reset_index(drop=True)

            self.klines[tf] = df

    def get_kline_df(self, tf: str) -> pd.DataFrame:
        with self.lock:
            return self.klines[tf].copy()

    # ---- trades ----
    def add_trades(self, trades: List[Dict[str, Any]]):
        with self.lock:
            for t in trades:
                self.trades.insert(0, t)
            self.trades = self.trades[:MAX_TRADES]

    def get_trades(self) -> List[Dict[str, Any]]:
        with self.lock:
            return list(self.trades)

    # ---- orderbook ----
    def update_orderbook(self, bids, asks, ts):
        with self.lock:
            self.orderbook = {
                "bids": bids,
                "asks": asks,
                "ts": ts,
            }

    def get_orderbook(self) -> Dict[str, Any]:
        with self.lock:
            return {
                "bids": list(self.orderbook["bids"]),
                "asks": list(self.orderbook["asks"]),
                "ts": self.orderbook["ts"],
            }

    # ---- ticker ----
    def update_ticker(self, data: Dict[str, Any]):
        with self.lock:
            self.ticker = data

    def get_ticker(self) -> Dict[str, Any]:
        with self.lock:
            return dict(self.ticker)


store = MarketStore()

# ===================== MEXC WS CLIENT =====================


def _on_message(ws, msg):
    try:
        data = json.loads(msg)
    except Exception:
        # Se o servidor mandar algo comprimido ou inválido, simplesmente ignora
        return

    channel = data.get("channel")

    if channel == "push.kline":
        k = data.get("data", {})
        interval = k.get("interval")
        if interval:
            store.update_kline(interval, k)

    elif channel == "push.deal":
        trades = data.get("data", [])
        if trades:
            store.add_trades(trades)

    elif channel == "push.depth":
        d = data.get("data", {})
        bids = d.get("bids", [])
        asks = d.get("asks", [])
        ts = data.get("ts")
        store.update_orderbook(bids, asks, ts)

    elif channel == "push.ticker":
        d = data.get("data", {})
        store.update_ticker(d)


def _on_error(ws, err):
    print("MEXC WS error:", err)


def _on_close(ws, *args):
    print("MEXC WS closed!")


def _on_open(ws):
    print("MEXC WS connected:", SYMBOL)

    # Trades (deal) — força resposta em texto (sem gzip)
    ws.send(
        json.dumps(
            {
                "method": "sub.deal",
                "param": {"symbol": SYMBOL},
                "gzip": False,
            }
        )
    )

    # Orderbook (depth) — resposta em texto
    ws.send(
        json.dumps(
            {
                "method": "sub.depth",
                "param": {"symbol": SYMBOL},
                "gzip": False,
            }
        )
    )

    # Ticker — resposta em texto
    ws.send(
        json.dumps(
            {
                "method": "sub.ticker",
                "param": {"symbol": SYMBOL},
                "gzip": False,
            }
        )
    )

    # Klines para todos os timeframes configurados — resposta em texto
    for tf, interval in TIMEFRAMES.items():
        ws.send(
            json.dumps(
                {
                    "method": "sub.kline",
                    "param": {"symbol": SYMBOL, "interval": interval},
                    "gzip": False,
                }
            )
        )


def start_mex_ws():
    def run():
        while True:
            try:
                ws = websocket.WebSocketApp(
                    MEXC_WS_ENDPOINT,
                    on_message=_on_message,
                    on_error=_on_error,
                    on_close=_on_close,
                    on_open=_on_open,
                )
                # Ping nativo do protocolo WS pra manter conexão viva
                ws.run_forever(ping_interval=25, ping_timeout=10)
            except Exception as e:
                print("MEXC WS fatal, retry in 5s:", e)
                time.sleep(5)

    t = threading.Thread(target=run, daemon=True)
    t.start()


# ===================== INDICADORES =====================


def add_indicators(df: pd.DataFrame) -> pd.DataFrame:
    if df is None or df.empty:
        return df
    df = df.copy()
    close = df["close"].values.astype(float)
    df["ema20"] = talib.EMA(close, 20)
    df["rsi"] = talib.RSI(close, 14)
    macd, macd_sig, macd_hist = talib.MACD(close)
    df["macd"] = macd
    df["macd_sig"] = macd_sig
    df["macd_hist"] = macd_hist
    return df


# ===================== GROK =====================


def run_grok_analysis(tf: str) -> str:
    if not GROK_API_KEY:
        return (
            "GROK_API_KEY não configurada no servidor. "
            "Defina a variável de ambiente GROK_API_KEY para usar esta função."
        )

    df = store.get_kline_df(tf)
    if df.empty:
        return "Sem dados suficientes."

    df = add_indicators(df)
    dados = df.tail(80).round(5).to_dict("records")
    ticker = store.get_ticker()

    prompt = f"""
Você é GRUG, trader de futuros na MEXC.
Analise o par {SYMBOL} no timeframe {tf}.

Ticker atual:
{json.dumps(ticker, ensure_ascii=False)}

Candles recentes com indicadores:
{json.dumps(dados, ensure_ascii=False)}

Faça um relatório em tópicos:
- Tendência
- Força (RSI, MACD)
- Contexto (scalp / day trade / swing)
- Riscos
- Viés (LONG / SHORT / NEUTRO) — sem recomendação absoluta.
"""

    payload = {
        "model": "grok-2-latest",
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.6,
    }

    try:
        r = requests.post(
            GROK_URL,
            json=payload,
            headers={"Authorization": f"Bearer {GROK_API_KEY}"},
            timeout=25,
        )
        data = r.json()
        choices = data.get("choices")
        if not choices:
            return f"Erro do Grok: {data}"
        return choices[0]["message"]["content"]
    except Exception as e:
        return f"Erro ao falar com Grok: {e}"


# ===================== FASTAPI + WEBSOCKET PARA O FRONT =====================

app = FastAPI()

app.mount("/static", StaticFiles(directory="static"), name="static")


@app.get("/")
async def root():
    return HTMLResponse(open("static/index.html", "r", encoding="utf-8").read())


clients: List[WebSocket] = []


@app.websocket("/ws")
async def ws_endpoint(ws: WebSocket):
    await ws.accept()
    clients.append(ws)

    mode = 3
    tf = "1m"

    try:
        while True:
            # recebe comandos do front (modo, timeframe) sem travar o loop
            try:
                msg = await asyncio.wait_for(ws.receive_text(), timeout=0.01)
                data = json.loads(msg)
                mode = int(data.get("mode", mode))
                tf = data.get("tf", tf)
            except asyncio.TimeoutError:
                pass

            df = store.get_kline_df(tf)
            df = add_indicators(df)

            candles = []
            if not df.empty:
                for _, row in df.tail(200).iterrows():
                    candles.append(
                        {
                            "time": int(row["t"]),  # segundos (epoch) vindos da MEXC
                            "open": safe_float(row["open"]),
                            "high": safe_float(row["high"]),
                            "low": safe_float(row["low"]),
                            "close": safe_float(row["close"]),
                            "ema20": safe_float(row.get("ema20")),
                            "rsi": safe_float(row.get("rsi")),
                            "macd": safe_float(row.get("macd")),
                            "macd_sig": safe_float(row.get("macd_sig")),
                            "macd_hist": safe_float(row.get("macd_hist")),
                            "volume": safe_float(row.get("volume")),
                        }
                    )

            ob = store.get_orderbook()
            trades = store.get_trades()
            ticker = store.get_ticker()

            payload = {
                "mode": mode,
                "tf": tf,
                "candles": candles,
                "orderbook": {
                    "bids": ob["bids"][:ORDERBOOK_LEVELS],
                    "asks": ob["asks"][:ORDERBOOK_LEVELS],
                },
                "trades": trades[:MAX_TRADES],
                "ticker": ticker,
            }

            try:
                text = json.dumps(payload, ensure_ascii=False, allow_nan=False)
            except ValueError as e:
                # Se sobrar algum NaN, loga e pula esse frame
                print("JSON NaN error:", e)
                await asyncio.sleep(0.2)
                continue

            await ws.send_text(text)
            await asyncio.sleep(0.15)  # ~6-7 updates/s

    except WebSocketDisconnect:
        print("Cliente desconectado")
    finally:
        if ws in clients:
            clients.remove(ws)


@app.get("/grok")
async def grok_api(tf: str = "1m"):
    text = await asyncio.to_thread(run_grok_analysis, tf)
    return {"text": text}


# ===================== STARTUP =====================


@app.on_event("startup")
async def _startup():
    start_mex_ws()


# ===================== MAIN =====================

if __name__ == "__main__":
    import uvicorn

    uvicorn.run("backend:app", host="0.0.0.0", port=8000, reload=True)
