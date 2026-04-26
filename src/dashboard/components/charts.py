"""Reusable Plotly chart components for the dashboard."""

from typing import Any

import plotly.express as px
import plotly.graph_objects as go


CHART_THEME = {
    "paper_bgcolor": "rgba(0,0,0,0)",
    "plot_bgcolor": "rgba(0,0,0,0)",
    "font": {"color": "#e2e8f0", "family": "Inter, sans-serif"},
    "margin": {"l": 40, "r": 20, "t": 40, "b": 40},
}

COLORS = ["#3b82f6", "#8b5cf6", "#06b6d4", "#22c55e", "#f59e0b", "#ef4444", "#ec4899", "#6366f1"]
RISK_COLORS = {"low": "#22c55e", "medium": "#f59e0b", "high": "#ef4444", "critical": "#dc2626"}


def risk_pie_chart(distribution: dict, title: str = "Risk Distribution") -> go.Figure:
    """Pie chart for risk level distribution."""
    labels = list(distribution.keys())
    values = list(distribution.values())
    colors = [RISK_COLORS.get(l, "#6b7280") for l in labels]

    fig = go.Figure(data=[go.Pie(
        labels=[l.title() for l in labels],
        values=values,
        marker=dict(colors=colors),
        hole=0.4,
        textinfo="label+percent",
    )])
    fig.update_layout(title=title, **CHART_THEME, height=350, showlegend=True)
    return fig


def category_bar_chart(data: list[dict], title: str = "Transactions by Category") -> go.Figure:
    """Horizontal bar chart for category breakdown."""
    if not data:
        fig = go.Figure()
        fig.update_layout(title=title, **CHART_THEME, height=350)
        return fig

    categories = [d["category"] for d in data][:10]
    counts = [d["count"] for d in data][:10]

    fig = go.Figure(data=[go.Bar(
        x=counts, y=categories, orientation="h",
        marker_color=COLORS[0],
    )])
    fig.update_layout(title=title, **CHART_THEME, height=350, yaxis=dict(autorange="reversed"))
    return fig


def trend_line_chart(data: list[dict], x_key: str, y_keys: list[str], title: str = "Trend") -> go.Figure:
    """Line chart for trends over time."""
    fig = go.Figure()
    for i, key in enumerate(y_keys):
        fig.add_trace(go.Scatter(
            x=[d[x_key] for d in data],
            y=[d.get(key, 0) for d in data],
            mode="lines+markers",
            name=key.replace("_", " ").title(),
            line=dict(color=COLORS[i % len(COLORS)], width=2),
        ))
    fig.update_layout(title=title, **CHART_THEME, height=350, xaxis_title="Date", hovermode="x unified")
    return fig


def amount_histogram(amounts: list[float], title: str = "Amount Distribution") -> go.Figure:
    """Histogram of transaction amounts."""
    fig = go.Figure(data=[go.Histogram(x=amounts, nbinsx=50, marker_color=COLORS[0])])
    fig.update_layout(title=title, **CHART_THEME, height=300, xaxis_title="Amount", yaxis_title="Count")
    return fig


def risk_score_gauge(score: float, title: str = "Avg Risk Score") -> go.Figure:
    """Gauge chart for risk score."""
    color = "#22c55e" if score < 25 else "#f59e0b" if score < 50 else "#ef4444" if score < 75 else "#dc2626"
    fig = go.Figure(go.Indicator(
        mode="gauge+number",
        value=score,
        title={"text": title, "font": {"size": 14, "color": "#e2e8f0"}},
        gauge={
            "axis": {"range": [0, 100], "tickcolor": "#64748b"},
            "bar": {"color": color},
            "bgcolor": "rgba(100,116,139,0.2)",
            "steps": [
                {"range": [0, 25], "color": "rgba(34,197,94,0.15)"},
                {"range": [25, 50], "color": "rgba(245,158,11,0.15)"},
                {"range": [50, 75], "color": "rgba(239,68,68,0.15)"},
                {"range": [75, 100], "color": "rgba(220,38,38,0.15)"},
            ],
        },
        number={"font": {"color": "#e2e8f0"}},
    ))
    fig.update_layout(**CHART_THEME, height=250)
    return fig


def heatmap_chart(data: list[dict], title: str = "Transaction Heatmap") -> go.Figure:
    """Time-based heatmap: day of week vs hour."""
    import numpy as np
    matrix = np.zeros((7, 24))
    for d in data:
        dow = int(d.get("day_of_week", 0))
        hour = int(d.get("hour", 0))
        matrix[dow][hour] = d.get("count", 0)

    days = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]
    hours = [f"{h:02d}:00" for h in range(24)]

    fig = go.Figure(data=go.Heatmap(
        z=matrix, x=hours, y=days,
        colorscale="Blues", showscale=True,
    ))
    fig.update_layout(title=title, **CHART_THEME, height=350)
    return fig
