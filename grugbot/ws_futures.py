# ws_futures.py

import json
import threading
import websocket
from . import config
from .data_store import store


class FuturesWSClient:
    def __init__(self, symbol: str):
        self.symbol = symbol
        self.ws = None
        self.thread = None

    def _on_message(self, ws, msg):
        try:
            data = json.loads(msg)
        except Exception:
            return

        channel = data.get("channel")

        # TAPE / TRADES (push.deal)
        if channel == "push.deal":
            trades = data.get("data", [])
            store.add_trades(trades)

        # ORDERBOOK (push.depth)
        elif channel == "push.depth":
            d = data.get("data", {})
            bids = d.get("bids", [])
            asks = d.get("asks", [])
            ts = data.get("ts")
            store.update_orderbook(bids, asks, ts)

        # KLINE (push.kline)
        elif channel == "push.kline":
            k = data.get("data", {})
            interval = k.get("interval")
            tf = self._interval_to_tf(interval)
            if tf:
                store.update_kline(tf, k)

        # TICKER (push.ticker)
        elif channel == "push.ticker":
            d = data.get("data", {})
            store.update_ticker(d)

    def _interval_to_tf(self, interval: str):
        # ex: "Min1" -> "1m"
        inv = {v: k for k, v in config.TIMEFRAME_TO_INTERVAL.items()}
        return inv.get(interval)

    def _on_error(self, ws, err):
        print("WS error:", err)

    def _on_close(self, ws, *args):
        print("WS closed, tentando reconectar...")

    def _on_open(self, ws):
        print("WS conectado:", self.symbol)

        # subs:
        # trades
        ws.send(json.dumps({
            "method": "sub.deal",
            "param": {"symbol": self.symbol},
        }))

        # depth
        ws.send(json.dumps({
            "method": "sub.depth",
            "param": {"symbol": self.symbol},
        }))

        # ticker
        ws.send(json.dumps({
            "method": "sub.ticker",
            "param": {"symbol": self.symbol},
        }))

        # klines multi-timeframe (apenas os timeframes mapeáveis)
        for tf, interval in config.TIMEFRAME_TO_INTERVAL.items():
            # se for um intervalo que não existe (Min10, etc.), pule
            if interval.startswith("Min10"):
                continue
            ws.send(json.dumps({
                "method": "sub.kline",
                "param": {
                    "symbol": self.symbol,
                    "interval": interval,
                },
                "gzip": False,
            }))

    def start(self):
        def run():
            while True:
                try:
                    self.ws = websocket.WebSocketApp(
                        config.MEXC_WS_ENDPOINT,
                        on_message=self._on_message,
                        on_error=self._on_error,
                        on_close=self._on_close,
                        on_open=self._on_open,
                    )
                    self.ws.run_forever(ping_interval=20, ping_timeout=10)
                except Exception as e:
                    print("WS fatal error, retrying in 5s:", e)
                import time
                time.sleep(5)

        self.thread = threading.Thread(target=run, daemon=True)
        self.thread.start()
