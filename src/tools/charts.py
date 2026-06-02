"""Python-side Plotly chart generation.

Each function returns a Plotly figure as a JSON-serializable dict
(`fig.to_plotly_json()`) ready to ship across SSE to the React layer,
which hydrates it with `Plotly.newPlot` on the client.

Why Plotly server-side + JS render (not matplotlib PNG, not pure-JS charts):
    * Plotly figures interleave Python data prep (pandas/pandas-ta-classic
      already lives here) with a fully-spec'd JSON wire format — no PNG
      re-renders on resize, no data round-trips.
    * Interactive on the client (hover, zoom, range slider) at zero extra
      Python cost.
    * The same theme tokens used by the editorial UI (paper cream, ink, the
      single ink-red accent) are baked into a `_layout` helper so charts
      compose into the brief without visual collision.
"""
from __future__ import annotations

from typing import Any

import pandas as pd
import pandas_ta_classic as pta

# --- Theme tokens — match the React app's tailwind.config.ts exactly ----
PAPER = "#F7F4ED"
INK = "#101113"
INK_SOFT = "#1f2227"
INK_MUTED = "#6b6f78"
INK_FAINT = "#a7aab1"
RULE = "rgba(16,17,19,0.10)"
MASTHEAD = "#962d22"
GAIN = "#1f7a4d"
LOSS = "#a8201a"
GRID = "rgba(16,17,19,0.06)"

_FONT = dict(family='"JetBrains Mono", ui-monospace, monospace', color=INK, size=11)


def _layout(*, height: int = 280, show_legend: bool = True) -> dict[str, Any]:
    """Common editorial layout. Paper canvas, hairline axes, no chartjunk."""
    return dict(
        paper_bgcolor=PAPER,
        plot_bgcolor=PAPER,
        font=_FONT,
        height=height,
        margin=dict(l=44, r=20, t=10, b=34),
        hovermode="x unified",
        hoverlabel=dict(bgcolor=PAPER, bordercolor=INK, font=dict(family=_FONT["family"], color=INK, size=11)),
        showlegend=show_legend,
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.0,
            xanchor="right",
            x=1.0,
            font=dict(family='"Inter", sans-serif', size=10, color=INK_MUTED),
            bgcolor="rgba(0,0,0,0)",
            bordercolor="rgba(0,0,0,0)",
        ),
        xaxis=dict(
            showgrid=False,
            zeroline=False,
            showline=True,
            linecolor=RULE,
            ticks="outside",
            tickcolor=RULE,
            tickfont=dict(color=INK_MUTED, size=10),
            rangeslider=dict(visible=False),
        ),
        yaxis=dict(
            showgrid=True,
            gridcolor=GRID,
            zeroline=False,
            showline=False,
            tickfont=dict(color=INK_MUTED, size=10),
            tickformat=",.2f",
        ),
    )


# ---------------------------------------------------------------------------
# Charts
# ---------------------------------------------------------------------------
def price_with_bands(history: pd.DataFrame, symbol: str) -> dict[str, Any] | None:
    """Closing price + Bollinger Bands(20,2) + 50- and 200-day SMAs.

    Editorial look: ink line for price, faint shaded band for Bollinger,
    dashed mid-tone for the 200-SMA. No candlesticks — prices read cleanly
    against the paper background, and the user came here for context, not
    intraday OHLC scrutiny.
    """
    if history is None or history.empty or "Close" not in history.columns:
        return None

    df = history.dropna(subset=["Close"]).tail(180).copy()
    if df.empty:
        return None

    df["BB_M"] = pta.sma(df["Close"], length=20)
    bb = pta.bbands(df["Close"], length=20, std=2)
    if bb is not None and not bb.empty:
        df["BB_U"] = bb.filter(like="BBU_").iloc[:, 0]
        df["BB_L"] = bb.filter(like="BBL_").iloc[:, 0]
    df["SMA50"] = pta.sma(df["Close"], length=50)
    df["SMA200"] = pta.sma(df["Close"], length=200)

    x = df.index.strftime("%Y-%m-%d").tolist()
    fig = {
        "data": [
            # Bollinger shaded region — upper band invisible line, lower band
            # filled to next y. Two-trace technique for a translucent fill.
            {
                "x": x,
                "y": df.get("BB_U", pd.Series(dtype=float)).where(df.get("BB_U").notna(), None).tolist(),
                "type": "scatter",
                "mode": "lines",
                "line": {"color": "rgba(0,0,0,0)", "width": 0},
                "name": "BB upper",
                "showlegend": False,
                "hoverinfo": "skip",
            },
            {
                "x": x,
                "y": df.get("BB_L", pd.Series(dtype=float)).where(df.get("BB_L").notna(), None).tolist(),
                "type": "scatter",
                "mode": "lines",
                "line": {"color": "rgba(0,0,0,0)", "width": 0},
                "fill": "tonexty",
                "fillcolor": "rgba(150,45,34,0.06)",
                "name": "Bollinger (20,2)",
                "hoverinfo": "skip",
            },
            {
                "x": x,
                "y": df["Close"].tolist(),
                "type": "scatter",
                "mode": "lines",
                "name": "Close",
                "line": {"color": INK, "width": 1.6},
                "hovertemplate": "<b>%{x}</b>  %{y:,.2f}<extra></extra>",
            },
            {
                "x": x,
                "y": df["SMA50"].where(df["SMA50"].notna(), None).tolist(),
                "type": "scatter",
                "mode": "lines",
                "name": "SMA 50",
                "line": {"color": INK_MUTED, "width": 1, "dash": "solid"},
                "hovertemplate": "%{y:,.2f}<extra>SMA 50</extra>",
            },
            {
                "x": x,
                "y": df["SMA200"].where(df["SMA200"].notna(), None).tolist(),
                "type": "scatter",
                "mode": "lines",
                "name": "SMA 200",
                "line": {"color": MASTHEAD, "width": 1, "dash": "dash"},
                "hovertemplate": "%{y:,.2f}<extra>SMA 200</extra>",
            },
        ],
        "layout": _layout(height=320),
    }
    fig["layout"]["title"] = {
        "text": f"{symbol} · price with 20-day Bollinger band",
        "font": {"family": '"Newsreader", Georgia, serif', "color": INK, "size": 13},
        "x": 0,
        "y": 0.98,
        "xanchor": "left",
    }
    fig["layout"]["margin"]["t"] = 36
    return fig


def rsi_chart(history: pd.DataFrame, symbol: str) -> dict[str, Any] | None:
    """RSI(14) with 30/70 reference bands."""
    if history is None or history.empty or "Close" not in history.columns:
        return None
    close = history["Close"].dropna().tail(180)
    if close.empty:
        return None
    rsi = pta.rsi(close, length=14)
    if rsi is None or rsi.dropna().empty:
        return None

    x = close.index.strftime("%Y-%m-%d").tolist()
    fig = {
        "data": [
            # Overbought / oversold shading
            {
                "x": [x[0], x[-1], x[-1], x[0]],
                "y": [70, 70, 100, 100],
                "type": "scatter",
                "mode": "lines",
                "fill": "toself",
                "fillcolor": "rgba(168,32,26,0.06)",
                "line": {"color": "rgba(0,0,0,0)"},
                "name": "Overbought",
                "showlegend": False,
                "hoverinfo": "skip",
            },
            {
                "x": [x[0], x[-1], x[-1], x[0]],
                "y": [0, 0, 30, 30],
                "type": "scatter",
                "mode": "lines",
                "fill": "toself",
                "fillcolor": "rgba(31,122,77,0.06)",
                "line": {"color": "rgba(0,0,0,0)"},
                "name": "Oversold",
                "showlegend": False,
                "hoverinfo": "skip",
            },
            {
                "x": x,
                "y": rsi.where(rsi.notna(), None).tolist(),
                "type": "scatter",
                "mode": "lines",
                "name": "RSI (14)",
                "line": {"color": INK, "width": 1.4},
                "hovertemplate": "<b>%{x}</b>  %{y:.1f}<extra></extra>",
            },
        ],
        "layout": _layout(height=200, show_legend=False),
    }
    fig["layout"]["yaxis"]["range"] = [0, 100]
    fig["layout"]["yaxis"]["tickvals"] = [0, 30, 50, 70, 100]
    fig["layout"]["title"] = {
        "text": f"{symbol} · RSI (14)",
        "font": {"family": '"Newsreader", Georgia, serif', "color": INK, "size": 13},
        "x": 0,
        "y": 0.98,
        "xanchor": "left",
    }
    fig["layout"]["margin"]["t"] = 36
    return fig


def macd_chart(history: pd.DataFrame, symbol: str) -> dict[str, Any] | None:
    """MACD(12,26,9) line + signal + histogram."""
    if history is None or history.empty or "Close" not in history.columns:
        return None
    close = history["Close"].dropna().tail(180)
    macd_df = pta.macd(close, fast=12, slow=26, signal=9)
    if macd_df is None or macd_df.empty:
        return None
    line = macd_df.filter(like="MACD_").iloc[:, 0]
    signal = macd_df.filter(like="MACDs_").iloc[:, 0]
    hist = macd_df.filter(like="MACDh_").iloc[:, 0]

    x = close.index.strftime("%Y-%m-%d").tolist()
    hist_colors = [GAIN if v is not None and v >= 0 else LOSS for v in hist.tolist()]

    fig = {
        "data": [
            {
                "x": x,
                "y": hist.where(hist.notna(), None).tolist(),
                "type": "bar",
                "name": "Histogram",
                "marker": {"color": hist_colors, "opacity": 0.55},
                "hovertemplate": "%{y:.3f}<extra>histogram</extra>",
            },
            {
                "x": x,
                "y": line.where(line.notna(), None).tolist(),
                "type": "scatter",
                "mode": "lines",
                "name": "MACD",
                "line": {"color": INK, "width": 1.4},
                "hovertemplate": "%{y:.3f}<extra>MACD</extra>",
            },
            {
                "x": x,
                "y": signal.where(signal.notna(), None).tolist(),
                "type": "scatter",
                "mode": "lines",
                "name": "Signal",
                "line": {"color": MASTHEAD, "width": 1.2, "dash": "dash"},
                "hovertemplate": "%{y:.3f}<extra>signal</extra>",
            },
        ],
        "layout": _layout(height=200),
    }
    fig["layout"]["title"] = {
        "text": f"{symbol} · MACD (12, 26, 9)",
        "font": {"family": '"Newsreader", Georgia, serif', "color": INK, "size": 13},
        "x": 0,
        "y": 0.98,
        "xanchor": "left",
    }
    fig["layout"]["margin"]["t"] = 36
    return fig


def build_charts(history: pd.DataFrame, symbol: str) -> list[dict[str, Any]]:
    """All charts for a ticker. Each entry is `{title, kind, spec}`."""
    out: list[dict[str, Any]] = []
    for kind, builder in (
        ("price", price_with_bands),
        ("rsi", rsi_chart),
        ("macd", macd_chart),
    ):
        spec = builder(history, symbol)
        if spec is not None:
            out.append({"title": spec["layout"]["title"]["text"], "kind": kind, "spec": spec})
    return out
