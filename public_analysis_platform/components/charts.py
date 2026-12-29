"""Plotly charts for single-article probability breakdown and user dashboard."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go


def build_probability_bar_chart(neutral_prob: float, manipulative_prob: float) -> go.Figure:
    """Create a horizontal bar chart comparing Neutral vs Manipulative probabilities."""
    labels = ["Neutral", "Manipulative"]
    values = [round(neutral_prob * 100.0, 2), round(manipulative_prob * 100.0, 2)]
    bar_colors = ["#15803d", "#c2410c"]

    fig = go.Figure(
        data=[
            go.Bar(
                x=values,
                y=labels,
                orientation="h",
                marker_color=bar_colors,
                text=[f"{v:.1f}%" for v in values],
                textposition="auto",
            )
        ]
    )
    fig.update_layout(
        title="Model Class Probability Distribution",
        xaxis=dict(title="Predicted Probability (%)", range=[0, 105]),
        yaxis=dict(autorange="reversed"),
        height=240,
        margin=dict(l=20, r=20, t=42, b=32),
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
    )
    return fig


def build_dashboard_distribution_chart(analyses: list[dict]) -> go.Figure:
    """Create a class count bar chart strictly from the user's saved Firestore analyses."""
    neutral_count = sum(1 for a in analyses if str(a.get("predicted_label")) == "Neutral")
    manip_count = sum(1 for a in analyses if str(a.get("predicted_label")) == "Manipulative")

    fig = go.Figure(
        data=[
            go.Bar(
                x=["Neutral", "Manipulative"],
                y=[neutral_count, manip_count],
                marker_color=["#15803d", "#c2410c"],
                text=[neutral_count, manip_count],
                textposition="auto",
            )
        ]
    )
    fig.update_layout(
        title="Your Saved Predictions Breakdown",
        yaxis=dict(title="Articles", dtick=1),
        height=300,
        margin=dict(l=20, r=20, t=45, b=30),
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
    )
    return fig


def build_dashboard_timeline_chart(analyses: list[dict]) -> go.Figure:
    """Plot provisional bias scores across the user's saved analyses over time."""
    rows = []
    for item in reversed(analyses):
        date_str = str(item.get("analysis_date", ""))[:19].replace("T", " ")
        title_short = str(item.get("article_title") or "Untitled")[:24]
        rows.append(
            {
                "Label": f"{date_str} ({title_short})",
                "Score": float(item.get("provisional_bias_score", 0.0)),
                "Prediction": str(item.get("predicted_label", "Neutral")),
            }
        )
    df = pd.DataFrame(rows)
    colors = ["#15803d" if p == "Neutral" else "#c2410c" for p in df["Prediction"]]
    fig = go.Figure(
        data=[
            go.Scatter(
                x=df["Label"],
                y=df["Score"],
                mode="lines+markers",
                line=dict(color="#0d7377", width=2),
                marker=dict(color=colors, size=9),
            )
        ]
    )
    fig.update_layout(
        title="Provisional Bias Score Trend (0.0 – 5.0)",
        yaxis=dict(title="Provisional Score", range=[0, 5.2]),
        xaxis=dict(showticklabels=False, title="Saved Analyses (Chronological)"),
        height=300,
        margin=dict(l=20, r=20, t=45, b=30),
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
    )
    return fig
