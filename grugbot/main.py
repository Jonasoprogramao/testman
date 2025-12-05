# main.py (versão organizada)

import os

import dash
from dash import html, dcc, Input, Output, State
import plotly.graph_objects as go
import pandas as pd

from . import config, indicators, grok_client, alerts, execution
from .data_store import store
from .ws_futures import FuturesWSClient

# =====================================================
# INICIAR WS
# =====================================================

ws_client = FuturesWSClient(config.DEFAULT_SYMBOL)
ws_client.start()

# =====================================================
# DASH APP
# =====================================================

external_stylesheets = [
    # tema dark bem simples, só CSS (não precisa instalar nada extra)
    "https://cdnjs.cloudflare.com/ajax/libs/bootswatch/4.5.2/darkly/bootstrap.min.css"
]

app = dash.Dash(__name__, external_stylesheets=external_stylesheets)
app.title = "GRUG FUTURES PRO"

app.layout = html.Div(
    style={"backgroundColor": "#111111", "color": "#EEEEEE", "minHeight": "100vh", "padding": "10px"},
    children=[
        # ===================== HEADER =====================
        html.Div(
            style={
                "display": "flex",
                "alignItems": "center",
                "justifyContent": "space-between",
                "marginBottom": "10px",
            },
            children=[
                html.H3("GRUG FUTURES PRO — MEXC Futures Tick-by-Tick", style={"margin": 0}),
                html.Div(
                    style={"display": "flex", "alignItems": "center", "gap": "15px"},
                    children=[
                        html.Div(
                            [
                                html.Label("Timeframe:", style={"marginBottom": 0}),
                                dcc.Dropdown(
                                    id="tf",
                                    options=[{"label": tf, "value": tf} for tf in config.SUPPORTED_TIMEFRAMES],
                                    value="1m",
                                    clearable=False,
                                    style={"width": "110px", "color": "#000"},
                                ),
                            ]
                        ),
                        html.Div(
                            [
                                html.Label("Qtd simulada (contratos):", style={"marginBottom": 0}),
                                dcc.Input(
                                    id="sim-qty",
                                    type="number",
                                    value=1.0,
                                    step=0.1,
                                    style={"width": "100px", "color": "#000"},
                                ),
                            ]
                        ),
                        html.Div(
                            [
                                html.Button(
                                    "Simular LONG",
                                    id="btn-long",
                                    n_clicks=0,
                                    className="btn btn-success btn-sm",
                                    style={"marginRight": "5px"},
                                ),
                                html.Button(
                                    "Simular SHORT",
                                    id="btn-short",
                                    n_clicks=0,
                                    className="btn btn-danger btn-sm",
                                ),
                            ]
                        ),
                    ],
                ),
            ],
        ),

        # ===================== MAIN BODY =====================
        html.Div(
            style={"display": "flex", "gap": "10px"},
            children=[
                # --------- COLUNA ESQUERDA (GRÁFICOS) ----------
                html.Div(
                    style={"flex": "3", "backgroundColor": "#181818", "padding": "5px", "borderRadius": "6px"},
                    children=[
                        dcc.Graph(id="chart-main", style={"height": "55vh"}),
                        dcc.Graph(id="chart-rsi", style={"height": "18vh", "marginTop": "5px"}),
                        dcc.Graph(id="chart-macd", style={"height": "22vh", "marginTop": "5px"}),
                    ],
                ),

                # --------- COLUNA DIREITA (PAINEL) ----------
                html.Div(
                    style={
                        "flex": "1.2",
                        "backgroundColor": "#181818",
                        "padding": "8px",
                        "borderRadius": "6px",
                        "maxHeight": "90vh",
                        "overflowY": "auto",
                        "fontFamily": "monospace",
                        "fontSize": "11px",
                    },
                    children=[
                        html.H5("Painel de Mercado", style={"marginTop": 0}),
                        html.Pre(id="ticker-panel"),

                        html.Hr(style={"borderColor": "#333"}),
                        html.H6("Orderbook (DOM)"),
                        html.Pre(id="dom-panel"),

                        html.Hr(style={"borderColor": "#333"}),
                        html.H6("Tape (últimos trades)"),
                        html.Pre(id="tape-panel"),

                        html.Hr(style={"borderColor": "#333"}),
                        html.H6("Alertas"),
                        html.Pre(id="alerts-panel"),

                        html.Hr(style={"borderColor": "#333"}),
                        html.H6("Execuções simuladas"),
                        html.Pre(id="exec-log"),

                        html.Hr(style={"borderColor": "#333"}),
                        html.H6("Análise do Grok"),
                        html.Button(
                            "Rodar Grok",
                            id="btn-grok",
                            n_clicks=0,
                            className="btn btn-primary btn-sm",
                            style={"marginBottom": "5px"},
                        ),
                        html.Pre(id="grok-panel", style={"whiteSpace": "pre-wrap"}),

                        html.Hr(style={"borderColor": "#333"}),
                        html.Button(
                            "ENCERRAR BOT",
                            id="btn-stop",
                            n_clicks=0,
                            className="btn btn-danger btn-sm",
                        ),
                        html.Div(id="stop-msg", style={"marginTop": "5px"}),
                    ],
                ),
            ],
        ),

        dcc.Interval(id="tick", interval=1000, n_intervals=0),
    ],
)

# =====================================================
# HELPERS DE GRÁFICO
# =====================================================


def build_main_fig(df: pd.DataFrame):
    if df is None or df.empty:
        return go.Figure(
            layout=go.Layout(
                template="plotly_dark",
                paper_bgcolor="#181818",
                plot_bgcolor="#181818",
            )
        )

    df = df.copy()
    df["time"] = pd.to_datetime(df["t"], unit="s")

    fig = go.Figure()

    fig.add_trace(
        go.Candlestick(
            x=df["time"],
            open=df["open"],
            high=df["high"],
            low=df["low"],
            close=df["close"],
            increasing_line_color="#00ff66",
            decreasing_line_color="#ff3355",
            name="Preço",
        )
    )

    if "ema20" in df.columns:
        fig.add_trace(
            go.Scatter(
                x=df["time"],
                y=df["ema20"],
                mode="lines",
                line=dict(color="#ffaa00", width=2),
                name="EMA20",
            )
        )

    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="#181818",
        plot_bgcolor="#181818",
        xaxis_rangeslider_visible=False,
        uirevision="main",
        margin=dict(l=40, r=10, t=40, b=30),
        xaxis=dict(showgrid=False),
        yaxis=dict(showgrid=True, gridcolor="#333333"),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    )

    return fig


def build_rsi_fig(df: pd.DataFrame):
    if df is None or df.empty or "rsi" not in df.columns:
        return go.Figure(
            layout=go.Layout(
                template="plotly_dark",
                paper_bgcolor="#181818",
                plot_bgcolor="#181818",
            )
        )

    df = df.copy()
    df["time"] = pd.to_datetime(df["t"], unit="s")

    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=df["time"],
            y=df["rsi"],
            line=dict(color="#00e5ff"),
            name="RSI",
        )
    )
    fig.add_hline(y=70, line_dash="dot", line_color="#ff6666")
    fig.add_hline(y=30, line_dash="dot", line_color="#66ff66")

    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="#181818",
        plot_bgcolor="#181818",
        uirevision="rsi",
        margin=dict(l=40, r=10, t=20, b=30),
        yaxis=dict(range=[0, 100], showgrid=True, gridcolor="#333333"),
        xaxis=dict(showgrid=False),
        showlegend=False,
    )

    return fig


def build_macd_fig(df: pd.DataFrame):
    if df is None or df.empty or "macd" not in df.columns:
        return go.Figure(
            layout=go.Layout(
                template="plotly_dark",
                paper_bgcolor="#181818",
                plot_bgcolor="#181818",
            )
        )

    df = df.copy()
    df["time"] = pd.to_datetime(df["t"], unit="s")

    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=df["time"],
            y=df["macd"],
            line=dict(color="#ffae00"),
            name="MACD",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=df["time"],
            y=df["macd_sig"],
            line=dict(color="#4da6ff"),
            name="Signal",
        )
    )
    fig.add_trace(
        go.Bar(
            x=df["time"],
            y=df["macd_hist"],
            name="Hist",
            marker_color="#888888",
        )
    )

    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="#181818",
        plot_bgcolor="#181818",
        uirevision="macd",
        margin=dict(l=40, r=10, t=20, b=30),
        xaxis=dict(showgrid=False),
        yaxis=dict(showgrid=True, gridcolor="#333333"),
        showlegend=False,
    )

    return fig


# =====================================================
# CALLBACK PRINCIPAL — ATUALIZAÇÃO TICK-BY-TICK
# =====================================================

@app.callback(
    Output("chart-main", "figure"),
    Output("chart-rsi", "figure"),
    Output("chart-macd", "figure"),
    Output("ticker-panel", "children"),
    Output("dom-panel", "children"),
    Output("tape-panel", "children"),
    Output("alerts-panel", "children"),
    Input("tick", "n_intervals"),
    Input("tf", "value"),
)
def update_every_second(_, tf):
    df = store.get_klines(tf)
    df = indicators.add_indicators(df)

    fig_main = build_main_fig(df)
    fig_rsi = build_rsi_fig(df)
    fig_macd = build_macd_fig(df)

    # ticker
    t = store.get_ticker()
    ticker_text = repr(t)

    # dom
    ob = store.get_orderbook()
    bids = ob["bids"][: config.ORDERBOOK_LEVELS]
    asks = ob["asks"][: config.ORDERBOOK_LEVELS]

    dom_lines = ["Bids (price, contracts, qty):"]
    for b in bids:
        dom_lines.append(f"{b[0]:>10} | {b[1]:>10} | {b[2]:>10}")
    dom_lines.append("")
    dom_lines.append("Asks (price, contracts, qty):")
    for a in asks:
        dom_lines.append(f"{a[0]:>10} | {a[1]:>10} | {a[2]:>10}")

    dom_text = "\n".join(dom_lines)

    # tape
    trades = store.get_trades()
    tape_lines = []
    for tr in trades[: config.MAX_TRADES]:
        tape_lines.append(
            f"{tr['t']} | p={tr['p']} v={tr['v']} T={tr['T']} O={tr['O']} M={tr['M']}"
        )
    tape_text = "\n".join(tape_lines)

    # alerts
    alert_list = alerts.build_alerts(df)
    alerts_text = "\n".join(alert_list)

    return fig_main, fig_rsi, fig_macd, ticker_text, dom_text, tape_text, alerts_text


# =====================================================
# CALLBACK EXECUÇÃO SIMULADA
# =====================================================

@app.callback(
    Output("exec-log", "children"),
    Input("btn-long", "n_clicks"),
    Input("btn-short", "n_clicks"),
    State("sim-qty", "value"),
    State("exec-log", "children"),
    prevent_initial_call=True,
)
def simulate_exec(n_long, n_short, qty, current_log):
    ctx = dash.callback_context
    if not ctx.triggered:
        return current_log

    btn_id = ctx.triggered[0]["prop_id"].split(".")[0]

    df = store.get_klines("1m")
    last_price = df["close"].iloc[-1] if df is not None and not df.empty else None

    if btn_id == "btn-long":
        log_line = execution.simulate_order("LONG", qty, config.DEFAULT_SYMBOL, last_price)
    else:
        log_line = execution.simulate_order("SHORT", qty, config.DEFAULT_SYMBOL, last_price)

    if not current_log:
        return log_line
    return f"{log_line}\n{current_log}"


# =====================================================
# CALLBACK GROK
# =====================================================

@app.callback(
    Output("grok-panel", "children"),
    Input("btn-grok", "n_clicks"),
    State("tf", "value"),
    prevent_initial_call=True,
)
def run_grok(n, tf):
    return grok_client.analyze_with_grok(tf, config.DEFAULT_SYMBOL)


# =====================================================
# CALLBACK STOP
# =====================================================

@app.callback(
    Output("stop-msg", "children"),
    Input("btn-stop", "n_clicks"),
    prevent_initial_call=True,
)
def stop_app(n):
    os._exit(0)


# =====================================================
# RUN (se rodar direto main.py)
# =====================================================

if __name__ == "__main__":
    app.run(debug=True)
