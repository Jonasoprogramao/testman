# execution.py

import datetime


def simulate_order(side: str, qty: float, symbol: str, price: float | None = None):
    """
    Simulador de ordem. NÃO ENVIA NADA PARA A MEXC.
    Serve só para debug/visual.

    side: "LONG" ou "SHORT"
    """
    now = datetime.datetime.utcnow().isoformat()

    desc = f"[SIMULAÇÃO] {now} UTC -> {side} {qty} contratos em {symbol}"
    if price is not None:
        desc += f" @ {price}"

    return desc
