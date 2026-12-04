"""Interactive charts with shared scale, color and hover conventions."""

import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots


GREEN = "#587689"
ORANGE = "#667de0"
GOLD = "#738bcc"
INK = "#354255"
GRID = "#d6dde7"


def format_chart(fig, y_title, x_title="Date (UTC)", height=310, legend=False):
    fig.update_layout(
        height=height, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=5, r=6, t=28 if legend else 10, b=5),
        font=dict(family="Inter, Arial, sans-serif", color=INK, size=12),
        hovermode="x unified", showlegend=legend,
        legend=dict(orientation="h", y=1.08, x=0, yanchor="bottom"),
        hoverlabel=dict(bgcolor="#202a39", bordercolor="#202a39", font_color="#ffffff"),
    )
    fig.update_xaxes(title_text=x_title, showgrid=False, automargin=True, linecolor=GRID, showline=True)
    fig.update_yaxes(title_text=y_title, gridcolor=GRID, zeroline=False, automargin=True)
    return fig


def close_chart(view, candles=False, average=None):
    if candles:
        chart = go.Figure(go.Candlestick(
            x=view["Date"], open=view["Open"], high=view["High"], low=view["Low"], close=view["Price"],
            name="OHLC", increasing_line_color="#358a8c", decreasing_line_color="#b85d66",
        ))
        chart.update_xaxes(rangeslider_visible=False)
    else:
        chart = go.Figure(go.Scatter(
            x=view["Date"], y=view["Price"], name="Close", mode="lines+markers" if len(view) < 3 else "lines",
            line=dict(color=GREEN, width=2.8), hovertemplate="$%{y:,.2f}<extra>Close</extra>",
        ))
    active = view.loc[view["Regime"].eq("Volatile")]
    chart.add_scatter(
        x=active["Date"], y=active["Price"], mode="markers", name="Volatile day",
        marker=dict(color=ORANGE, size=6, line=dict(color="#ffffff", width=1)),
        hovertemplate="<extra>Volatile day</extra>", hoverinfo="skip",
    )
    if average is not None:
        chart.add_scatter(x=view["Date"], y=average, name="Moving average", mode="lines",
                          line=dict(color=GOLD, width=2, dash="dot"), hovertemplate="$%{y:,.2f}<extra></extra>")
    chart.update_yaxes(tickprefix="$", separatethousands=True)
    return format_chart(chart, "Price (USD)", height=350, legend=True)


def drawdown_chart(view, values):
    chart = go.Figure(go.Scatter(
        x=view["Date"], y=values, mode="lines", fill="tozeroy",
        line=dict(color=GOLD, width=2), fillcolor="rgba(110,137,196,0.19)",
        hovertemplate="%{y:.2f}%<extra>Below peak</extra>",
    ))
    return format_chart(chart, "Drawdown (%)", height=300)


def scenario_chart(current, baseline):
    chart = go.Figure()
    for values, name, color, dash in [(baseline, "Saved run", GOLD, "dash"),
                                      (current, "Current run", GREEN, "solid")]:
        chart.add_scatter(x=values["Day"], y=values["Volatile"], name=name, mode="lines",
                          line=dict(color=color, width=2.5, dash=dash),
                          hovertemplate="%{y:.2f}<extra></extra>")
    return format_chart(chart, "Price index", x_title="Simulation day", legend=True)


def range_chart(view):
    chart = go.Figure()
    for label, color in [("Low", GREEN), ("High", GOLD)]:
        chart.add_scatter(
            x=view["Date"], y=view[label], name=label, mode="lines+markers" if len(view) < 3 else "lines",
            line=dict(color=color, width=2), fill="tonexty" if label == "High" else None,
            fillcolor="rgba(110,137,196,0.16)", hovertemplate="$%{y:,.2f}<extra></extra>",
        )
    chart.update_yaxes(tickprefix="$", separatethousands=True)
    return format_chart(chart, "Price (USD)", legend=True)


def volume_chart(view):
    chart = make_subplots(specs=[[{"secondary_y": True}]])
    chart.add_bar(
        x=view["Date"], y=view["Volume"], name="Volume", marker_color="#7691a7",
        hovertemplate="%{y:,.0f} BTC<extra></extra>", secondary_y=False,
    )
    chart.add_scatter(
        x=view["Date"], y=view["Return"].abs(), name="Absolute return", mode="lines+markers",
        line=dict(color=ORANGE, width=1.5), marker=dict(size=4),
        hovertemplate="%{y:.2f}%<extra></extra>", secondary_y=True,
    )
    format_chart(chart, None, legend=True)
    chart.update_yaxes(title_text="Volume (BTC)", secondary_y=False, rangemode="tozero")
    chart.update_yaxes(title_text="|Return| (%)", secondary_y=True, showgrid=False, rangemode="tozero")
    return chart


def volatility_chart(view):
    chart = go.Figure()
    chart.add_scatter(
        x=view["Date"], y=view["Rolling volatility"], mode="lines", name="7-day volatility",
        line=dict(color="#8c9e93", width=1.5), hovertemplate="%{y:.2f}%<extra></extra>",
    )
    for label, color, symbol in [("Stable", GREEN, "circle"), ("Volatile", ORANGE, "diamond")]:
        rows = view.loc[view["Regime"].eq(label)]
        chart.add_scatter(
            x=rows["Date"], y=rows["Rolling volatility"], mode="markers", name=label,
            marker=dict(color=color, size=7, symbol=symbol), hovertemplate="%{y:.2f}%<extra></extra>",
        )
    chart.update_yaxes(rangemode="tozero", ticksuffix="%")
    return format_chart(chart, "Daily volatility (%)", legend=True)


def simulation_chart(values, compare=False, overlay=True):
    chart = make_subplots(rows=1, cols=2, shared_yaxes=True, horizontal_spacing=0.12,
                          subplot_titles=("Stable · 20% swing", "Volatile · full swing")) if compare else go.Figure()
    for index, (label, color) in enumerate([("Stable", GREEN), ("Volatile", ORANGE)], start=1):
        position = {"row": 1, "col": index} if compare else {}
        chart.add_scatter(
            x=values["Day"], y=values[label], name=label, mode="lines", line=dict(color=color, width=2.7),
            hovertemplate="%{y:.2f}<extra></extra>", **position,
        )
        if overlay and (compare or index == 2):
            chart.add_scatter(
                x=values["Day"], y=values["Drift only"], name="Drift only", mode="lines",
                line=dict(color="#62746a", width=1.5, dash="dash"), hovertemplate="%{y:.2f}<extra></extra>",
                showlegend=not compare, **position,
            )
    format_chart(chart, "Price index", x_title="Simulation day", height=310 if compare else 390, legend=not compare)
    if compare:
        chart.update_layout(margin_t=37)
        chart.update_yaxes(title_text=None, col=2)
        bounds = values[["Stable", "Volatile"] + (["Drift only"] if overlay else [])].to_numpy()
        lo, hi = np.min(bounds), np.max(bounds)
        pad = max((hi - lo) * 0.08, 1)
        chart.update_yaxes(range=[max(0, lo - pad), hi + pad])
    return chart
