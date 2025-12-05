# data_store.py

import threading
import pandas as pd
from collections import deque
from typing import Dict, Any, List, Optional
from . import config


class MarketDataStore:
    """
    Guarda todos os dados vindos do WebSocket:
    - klines por timeframe
    - orderbook
    - trades (tape)
    - ticker (preço, variação, etc.)
    """

    def __init__(self):
        self._lock = threading.Lock()

        # dict[tf_str] -> DataFrame candles
        self._klines: Dict[str, pd.DataFrame] = {
            tf: pd.DataFrame(
                columns=["open", "high", "low", "close", "volume", "a", "q", "t"]
            )
            for tf in config.SUPPORTED_TIMEFRAMES
        }

        # orderbook simples: listas [price, qty, num_orders]
        self._orderbook = {
            "bids": [],
            "asks": [],
            "ts": None,
        }

        # trades recentes
        self._trades: deque = deque(maxlen=config.MAX_TRADES)

        # ticker atual
        self._ticker: Dict[str, Any] = {}

    # ========= KLINES =========

    def update_kline(self, tf: str, kline: Dict[str, Any]):
        """
        Atualiza ou insere um candle no timeframe escolhido.
        Espera campos: o,c,h,l,q,a,t (da doc de sub.kline) :contentReference[oaicite:7]{index=7}
        """
        with self._lock:
            df = self._klines[tf]

            # chave é o 't' (startTime em segundos)
            k_t = kline["t"]
            idx = df.index[df["t"] == k_t].tolist()

            row = {
                "open": float(kline["o"]),
                "high": float(kline["h"]),
                "low": float(kline["l"]),
                "close": float(kline["c"]),
                "volume": float(kline.get("v", kline.get("q", 0.0))),
                "a": float(kline.get("a", 0.0)),
                "q": float(kline.get("q", 0.0)),
                "t": int(k_t),
            }

            if idx:
                df.iloc[idx[0]] = row
            else:
                df = pd.concat([df, pd.DataFrame([row])], ignore_index=True)

            # limita tamanho
            if len(df) > config.MAX_CANDLES:
                df = df.iloc[-config.MAX_CANDLES :].reset_index(drop=True)

            self._klines[tf] = df

    def get_klines(self, tf: str) -> pd.DataFrame:
        with self._lock:
            return self._klines[tf].copy()

    # ========= ORDERBOOK =========

    def update_orderbook(self, bids, asks, ts: int):
        with self._lock:
            self._orderbook = {
                "bids": bids,
                "asks": asks,
                "ts": ts,
            }

    def get_orderbook(self) -> Dict[str, Any]:
        with self._lock:
            return {
                "bids": list(self._orderbook["bids"]),
                "asks": list(self._orderbook["asks"]),
                "ts": self._orderbook["ts"],
            }

    # ========= TRADES (TAPE) =========

    def add_trades(self, trades: List[Dict[str, Any]]):
        """
        trades: lista com campos p, v, t, T, O, M etc. :contentReference[oaicite:8]{index=8}
        """
        with self._lock:
            for t in trades:
                self._trades.appendleft(t)

    def get_trades(self) -> List[Dict[str, Any]]:
        with self._lock:
            return list(self._trades)

    # ========= TICKER =========

    def update_ticker(self, data: Dict[str, Any]):
        with self._lock:
            self._ticker = data

    def get_ticker(self) -> Dict[str, Any]:
        with self._lock:
            return dict(self._ticker)


# Singleton global
store = MarketDataStore()
