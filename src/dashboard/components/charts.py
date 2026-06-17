"""Plotly 图表构建器 — Apple 风格浅色主题。"""

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from src.utils.i18n import t

# ── Apple-Design Color Palette ─────────────────────────────────────
COLORS = {
    "primary": "#0066cc",
    "primary_light": "#2997ff",
    "ink": "#1d1d1f",
    "muted": "#7a7a7a",
    "hairline": "#e0e0e0",
    "soft_divider": "#f0f0f0",
    "api": "#0066cc",
    "local": "#5e5ce6",
    "deepseek-v4-pro": "#0066cc",
    "deepseek-v4-flash": "#2997ff",
    "deepseek-8b-local": "#5e5ce6",
}

DONUT_SEQUENCE = [
    "#0066cc", "#2997ff", "#5e5ce6", "#1d1d1f", "#7a7a7a",
    "#333333", "#0071e3", "#40a9ff", "#e0e0e0", "#cccccc",
]

LIGHT_TEMPLATE = {
    "plot_bgcolor": "rgba(0,0,0,0)",
    "paper_bgcolor": "rgba(0,0,0,0)",
    "font": {
        "color": "#7a7a7a",
        "family": "-apple-system, BlinkMacSystemFont, SF Pro Text, Segoe UI, Roboto, sans-serif",
        "size": 13,
    },
    "title": {"font": {"color": "#1d1d1f", "size": 15, "family": "SF Pro Display, -apple-system, sans-serif"}},
    "xaxis": {
        "gridcolor": "#f0f0f0",
        "linecolor": "#e0e0e0",
        "zerolinecolor": "#f0f0f0",
        "title_font": {"color": "#7a7a7a"},
    },
    "yaxis": {
        "gridcolor": "#f0f0f0",
        "linecolor": "#e0e0e0",
        "zerolinecolor": "#f0f0f0",
        "title_font": {"color": "#7a7a7a"},
    },
    "legend": {"font": {"color": "#7a7a7a"}},
    "margin": {"t": 50, "b": 30, "l": 30, "r": 30},
    "colorway": DONUT_SEQUENCE,
}


def _apply_light(fig: go.Figure, **overrides) -> go.Figure:
    """Apply the light theme template and any per-chart overrides."""
    merged = {**LIGHT_TEMPLATE, **overrides}
    fig.update_layout(**merged)
    return fig


def daily_cost_chart(df: pd.DataFrame) -> go.Figure:
    """Area chart of daily costs with Action Blue + muted secondary."""
    if df.empty:
        return _empty_chart(t("chart_no_daily_data"))
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=df["date"], y=df["api_cost"],
        mode="lines", name=t("trace_api_cost"),
        fill="tozeroy", line={"color": COLORS["api"], "width": 2, "shape": "spline"},
        fillcolor="rgba(0,102,204,0.08)",
    ))
    fig.add_trace(go.Scatter(
        x=df["date"], y=df["local_cost"],
        mode="lines", name=t("trace_local_cost"),
        fill="tonexty", line={"color": COLORS["local"], "width": 2, "shape": "spline"},
        fillcolor="rgba(94,92,230,0.06)",
    ))
    return _apply_light(fig,
        title=t("chart_daily_cost_trend"),
        xaxis_title="", yaxis_title=t("chart_cost_rmb"),
        hovermode="x unified", legend={"orientation": "h", "y": 1.12},
        height=380,
    )


def model_pie_chart(df: pd.DataFrame) -> go.Figure:
    """Thin-ring donut chart showing session distribution by model."""
    if df.empty:
        return _empty_chart(t("chart_no_session_data"))
    fig = px.pie(
        df, values="count", names="model",
        title=t("chart_sessions_by_model"),
        color="model",
        color_discrete_sequence=DONUT_SEQUENCE,
        hole=0.68,
    )
    fig.update_traces(
        marker={"line": {"color": "#ffffff", "width": 1.5}},
        textinfo="percent", textfont={"color": "#7a7a7a", "size": 12},
    )
    return _apply_light(fig, height=380)


def daily_sessions_bar(df: pd.DataFrame) -> go.Figure:
    """Bar chart of daily session counts."""
    if df.empty:
        return _empty_chart(t("chart_no_daily_data"))
    fig = px.bar(
        df, x="date", y="sessions",
        title=t("chart_daily_sessions"),
        labels={"sessions": t("chart_sessions"), "date": ""},
    )
    fig.update_traces(marker_color=COLORS["api"], marker_line_width=0,
                      marker={"cornerradius": 4})
    return _apply_light(fig, height=380)


def project_bar_chart(df: pd.DataFrame) -> go.Figure:
    """Horizontal bar chart of cost by project."""
    if df.empty:
        return _empty_chart(t("chart_no_project_data"))
    fig = px.bar(
        df.sort_values("total_cost"), x="total_cost", y="project",
        orientation="h", title=t("chart_cost_by_project"),
        labels={"total_cost": t("total_cost_rmb"), "project": t("col_project")},
        text_auto=".4f",
    )
    fig.update_traces(marker_color=COLORS["api"], marker_line_width=0,
                       textfont_color="#7a7a7a", marker={"cornerradius": 4})
    return _apply_light(fig, height=380)


def model_comparison_bar(comparisons: list[dict]) -> go.Figure:
    """Grouped bar chart comparing model costs for a given token volume."""
    if not comparisons:
        return _empty_chart(t("chart_no_comparison_data"))
    df = pd.DataFrame(comparisons)
    fig = px.bar(
        df, x="model", y="cost_rmb",
        title=t("chart_cost_comparison_model"),
        color="model",
        color_discrete_sequence=DONUT_SEQUENCE,
        text_auto=".6f",
    )
    fig.update_traces(textfont_color="#7a7a7a", marker={"cornerradius": 4})
    return _apply_light(fig, height=380, showlegend=False)


def savings_by_type_bar(df: pd.DataFrame) -> go.Figure:
    """Bar chart of potential savings by optimization rule type."""
    if df.empty:
        return _empty_chart(t("chart_no_optimization_data"))
    fig = px.bar(
        df.sort_values("total_savings"), x="total_savings", y="rule_type",
        orientation="h", title=t("chart_potential_savings_rule"),
        labels={"total_savings": t("chart_savings_rmb"), "rule_type": t("chart_rule_type")},
        text_auto=".4f",
    )
    fig.update_traces(marker_color=COLORS["local"], marker_line_width=0,
                       textfont_color="#7a7a7a", marker={"cornerradius": 4})
    return _apply_light(fig, height=320)


def tool_frequency_bar(df: pd.DataFrame) -> go.Figure:
    """Bar chart of tool call frequency."""
    if df.empty:
        return _empty_chart(t("chart_no_tool_usage"))
    fig = px.bar(
        df.sort_values("calls"), x="calls", y="tool",
        orientation="h", title=t("chart_tool_frequency"),
        labels={"calls": t("chart_call_count"), "tool": t("chart_tool")},
        text_auto=True,
    )
    fig.update_traces(marker_color=COLORS["deepseek-v4-pro"], marker_line_width=0,
                       textfont_color="#7a7a7a", marker={"cornerradius": 4})
    return _apply_light(fig, height=380)


def anomaly_scatter(df: pd.DataFrame, threshold: float = 2.5) -> go.Figure:
    """Scatter plot of z-scores by session with anomaly threshold line."""
    if df.empty:
        return _empty_chart(t("chart_no_anomalies"))
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=list(range(len(df))), y=df["z_score"],
        mode="markers",
        marker={
            "size": 10,
            "color": ["#ff3b30" if z > threshold else "#0066cc" for z in df["z_score"]],
            "line": {"width": 1, "color": "rgba(255,255,255,0.8)"},
        },
        text=df["session"],
        hovertemplate="Session: %{text}<br>Z-Score: %{y:.2f}<br>Value: %{customdata}<extra></extra>",
        customdata=df["value"],
        name="Sessions",
    ))
    fig.add_hline(
        y=threshold, line_dash="dash", line_color="#ff3b30",
        annotation_text=t("chart_threshold_line", threshold=threshold),
        annotation_font_color="#ff3b30",
    )
    return _apply_light(fig,
        title=t("chart_anomaly_title"),
        xaxis_title=t("chart_session_index"),
        yaxis_title=t("chart_zscore"),
        height=420,
    )


def tool_latency_bar(df: pd.DataFrame) -> go.Figure:
    """Bar chart of average tool latency per tool type."""
    if df.empty:
        return _empty_chart(t("chart_no_tool_latency"))
    fig = px.bar(
        df.sort_values("avg_latency_ms"), x="avg_latency_ms", y="tool",
        orientation="h", title=t("chart_tool_latency"),
        labels={"avg_latency_ms": t("chart_avg_latency_ms"), "tool": t("chart_tool")},
        text_auto=".1f",
    )
    fig.update_traces(marker_color="#f59e0b", marker_line_width=0,
                       textfont_color="#7a7a7a", marker={"cornerradius": 4})
    return _apply_light(fig, height=380)


def savings_trend_chart(df: pd.DataFrame) -> go.Figure:
    """Line + bar chart of cumulative applied savings over time."""
    if df.empty:
        return _empty_chart(t("chart_no_savings"))
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=df["date"], y=df["cumulative_savings"],
        mode="lines", name=t("trace_cumulative_savings"),
        fill="tozeroy",
        line={"color": COLORS["local"], "width": 2, "shape": "spline"},
        fillcolor="rgba(94,92,230,0.06)",
    ))
    fig.add_trace(go.Bar(
        x=df["date"], y=df["daily_savings"],
        name=t("trace_daily_savings"),
        marker_color=COLORS["api"],
        marker={"cornerradius": 3},
    ))
    return _apply_light(fig,
        title=t("chart_applied_savings"),
        xaxis_title="",
        yaxis_title=t("chart_savings_rmb"),
        hovermode="x unified",
        height=380,
    )


def routing_pie(df: pd.DataFrame) -> go.Figure:
    """Thin-ring donut chart of model routing decisions."""
    if df.empty:
        return _empty_chart(t("chart_no_routing"))
    fig = px.pie(
        df, values="count", names="model",
        title=t("chart_routing_decisions"),
        color="model",
        color_discrete_sequence=DONUT_SEQUENCE,
        hole=0.68,
    )
    fig.update_traces(
        marker={"line": {"color": "#ffffff", "width": 1.5}},
        textinfo="percent", textfont={"color": "#7a7a7a", "size": 12},
    )
    return _apply_light(fig, height=380)


def attribution_bar_chart(df: pd.DataFrame, dimension: str) -> go.Figure:
    """Horizontal bar chart for cost attribution by dimension."""
    if df.empty:
        return _empty_chart(t("chart_no_attribution"))
    label_col = "model" if "model" in df.columns else df.columns[0]
    fig = px.bar(
        df.sort_values("total_cost_rmb"),
        x="total_cost_rmb", y=label_col,
        orientation="h",
        title=t("chart_cost_attribution", dimension=dimension.replace("_", " ").title()),
        labels={"total_cost_rmb": t("chart_cost_rmb"), label_col: ""},
        text_auto=".4f",
    )
    fig.update_traces(marker_color=COLORS["deepseek-v4-pro"], marker_line_width=0,
                       textfont_color="#7a7a7a", marker={"cornerradius": 4})
    return _apply_light(fig, height=420)


def period_comparison_chart(data: list[dict]) -> go.Figure:
    """Grouped bar chart: current vs previous period per group."""
    if not data:
        return _empty_chart(t("chart_no_period_comparison"))
    fig = go.Figure()
    groups = [d["group_key"] for d in data]
    fig.add_trace(go.Bar(name=t("trace_current_period"), x=groups,
                         y=[d["current_period_value"] for d in data],
                         marker_color=COLORS["api"],
                         marker={"cornerradius": 3}))
    fig.add_trace(go.Bar(name=t("trace_previous_period"), x=groups,
                         y=[d["previous_period_value"] for d in data],
                         marker_color="#e0e0e0",
                         marker={"cornerradius": 3}))
    return _apply_light(fig,
        title=t("chart_period_comparison"),
        yaxis_title=t("chart_value_rmb"),
        barmode="group",
        height=420,
        legend={"orientation": "h", "y": 1.12},
    )


def forecast_chart(historical_df: pd.DataFrame, forecast_data: list[dict]) -> go.Figure:
    """Line chart: historical actuals + forecasted values with confidence band."""
    if historical_df.empty and not forecast_data:
        return _empty_chart(t("chart_no_forecast"))
    fig = go.Figure()
    if not historical_df.empty:
        fig.add_trace(go.Scatter(
            x=historical_df["date"], y=historical_df["total_cost"],
            mode="lines", name=t("trace_historical"),
            line={"color": COLORS["api"], "width": 2, "shape": "spline"},
        ))
    if forecast_data:
        valid = [p for p in forecast_data if p.get("method") != "insufficient"]
        if valid:
            dates = [p["date"] for p in valid]
            preds = [p["predicted_cost"] for p in valid]
            ci_lo = [p.get("ci_lower", p["predicted_cost"]) for p in valid]
            ci_hi = [p.get("ci_upper", p["predicted_cost"]) for p in valid]
            fig.add_trace(go.Scatter(
                x=dates, y=preds,
                mode="lines", name=t("trace_forecast"),
                line={"color": "#ff3b30", "width": 2, "dash": "dash", "shape": "spline"},
            ))
            fig.add_trace(go.Scatter(
                x=dates + dates[::-1], y=ci_hi + ci_lo[::-1],
                fill="toself", fillcolor="rgba(255,59,48,0.06)",
                line={"color": "rgba(255,255,255,0)"},
                name=t("trace_95ci"),
            ))
    return _apply_light(fig,
        title=t("chart_cost_forecast"),
        xaxis_title="", yaxis_title=t("chart_cost_rmb"),
        hovermode="x unified",
        height=420,
        legend={"orientation": "h", "y": 1.12},
    )


def _empty_chart(message: str) -> go.Figure:
    """Return a chart with a placeholder message."""
    fig = go.Figure()
    fig.add_annotation(
        text=message, x=0.5, y=0.5, showarrow=False,
        font={"size": 14, "color": "#7a7a7a"},
    )
    fig.update_layout(
        height=220,
        xaxis={"visible": False}, yaxis={"visible": False},
        margin={"t": 10, "b": 10, "l": 10, "r": 10},
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
    )
    return fig


def budget_gauge_chart(df: pd.DataFrame) -> go.Figure:
    """Horizontal bar chart showing each budget's spend vs limit, color-coded by status."""
    if df.empty:
        return _empty_chart(t("chart_no_budgets"))
    colors = {"ok": COLORS["api"], "warning": "#f59e0b",
              "critical": "#ff3b30", "disabled": "#7a7a7a"}
    fig = go.Figure()
    for _, row in df.iterrows():
        pct = min(row.get("spend_pct", 0), 100)
        status = row.get("status", "ok")
        fig.add_trace(go.Bar(
            y=[row["name"]], x=[pct], orientation="h",
            name=row["name"],
            marker_color=colors.get(status, "#7a7a7a"),
            marker={"cornerradius": 4},
            text=f"{pct:.1f}%",
            textposition="auto",
            textfont={"color": "#ffffff" if pct > 50 else "#1d1d1f"},
            hovertemplate=(
                f"<b>{row['name']}</b><br>"
                f"Spend: {row['current_spend_rmb']:.4f}<br>"
                f"Limit: {row['monthly_limit_rmb']:.2f}<br>"
                f"Status: {status}<extra></extra>"
            ),
        ))
    return _apply_light(fig,
        title=t("chart_budget_health"),
        xaxis={"title": t("chart_spend_pct"), "range": [0, 110],
                    "gridcolor": "#f0f0f0", "linecolor": "#e0e0e0"},
        yaxis={"title": ""},
        height=200 + len(df) * 40,
        showlegend=False,
    )


def burn_down_chart(df: pd.DataFrame, monthly_limit: float | None = None) -> go.Figure:
    """Daily cumulative spend with optional ideal burn line."""
    if df.empty:
        return _empty_chart(t("chart_no_burn_down"))
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=df["date"], y=df["cumulative_cost"],
        mode="lines", name=t("trace_actual_cumulative"),
        line={"color": "#ff3b30", "width": 2, "shape": "spline"},
    ))
    fig.add_trace(go.Bar(
        x=df["date"], y=df["daily_cost"],
        name=t("trace_daily_spend"),
        marker_color=COLORS["api"],
        marker={"cornerradius": 3},
    ))
    if monthly_limit and monthly_limit > 0:
        days_in_month = 30
        days_so_far = list(range(1, len(df) + 1))
        ideal = [monthly_limit * d / days_in_month for d in days_so_far]
        fig.add_trace(go.Scatter(
            x=df["date"], y=ideal,
            mode="lines", name=t("trace_ideal_burn"),
            line={"color": COLORS["local"], "dash": "dash", "width": 2},
        ))
    return _apply_light(fig,
        title=t("chart_monthly_burn_down"),
        xaxis_title="", yaxis_title=t("chart_spend_rmb"),
        hovermode="x unified",
        height=380,
    )
