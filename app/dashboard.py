"""Streamlit dashboard for the claims and loss ratio analysis.

    streamlit run app/dashboard.py

Reads the CSVs written by src/run_analysis.py, so run that first.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

RESULTS = Path(__file__).resolve().parent.parent / "reports" / "results"

# Fixed categorical order: a channel keeps its color on every chart.
BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"
CHANNEL_COLORS = {"direct_app": BLUE, "agent": ORANGE, "comparison_site": AQUA}
INK, INK_2, GRID = "#191919", "#666666", "#e6e6e6"

st.set_page_config(page_title="Auto Claims & Loss Ratio", layout="wide")


@st.cache_data
def load(name: str) -> pd.DataFrame:
    return pd.read_csv(RESULTS / f"{name}.csv")


def style(fig: go.Figure, height: int = 360) -> go.Figure:
    fig.update_layout(
        height=height,
        margin=dict(l=10, r=10, t=40, b=10),
        plot_bgcolor="white",
        paper_bgcolor="white",
        font=dict(color=INK, size=13),
        legend=dict(orientation="h", y=1.08, x=0, font=dict(color=INK_2)),
        hoverlabel=dict(bgcolor="white", font_color=INK),
    )
    fig.update_xaxes(showgrid=False, linecolor=GRID, tickfont=dict(color=INK_2))
    fig.update_yaxes(gridcolor=GRID, zeroline=False, tickfont=dict(color=INK_2))
    return fig


overview = load("01_portfolio_overview")
segments = load("02_loss_ratio_by_segment")
coverage = load("03_coverage_frequency_severity")
retention = load("04_retention")
cohorts = load("05_cohort_retention")
ops = load("06_claim_operations")
concentration = load("07_loss_concentration")
trend = load("08_monthly_trend")

st.title("Personal Auto: Claims & Loss Ratio Review")
st.caption("Synthetic book of 40,000 customers, policy years 2023–2025. As of 31 Dec 2025.")

# ------------------------------------------------------------------ KPI tiles
total_ep = overview.earned_premium_m.sum()
total_inc = overview.incurred_m.sum()
latest = overview.iloc[-1]
prior = overview.iloc[-2]
c1, c2, c3, c4 = st.columns(4)
c1.metric("Earned premium (3 yrs)", f"${total_ep:,.1f}M")
c2.metric("Incurred losses (3 yrs)", f"${total_inc:,.1f}M")
c3.metric(
    f"Loss ratio {int(latest.year)}",
    f"{latest.loss_ratio_pct:.1f}%",
    f"{latest.loss_ratio_pct - prior.loss_ratio_pct:+.1f} pts vs {int(prior.year)}",
    delta_color="inverse",
)
c4.metric(f"Claims per 100 car-years {int(latest.year)}", f"{latest.frequency_per_100:.1f}")

tab_trend, tab_seg, tab_cov, tab_ret, tab_ops = st.tabs(
    ["Trend", "Segments", "Coverages", "Retention", "Claims operations"]
)

# ------------------------------------------------------------------ trend
with tab_trend:
    fig = go.Figure()
    fig.add_scatter(x=trend.month_start, y=trend.loss_ratio_pct, name="Monthly",
                    mode="lines", line=dict(color="#b6d5f8", width=2))
    fig.add_scatter(x=trend.month_start, y=trend.loss_ratio_12m_pct, name="Rolling 12 months",
                    mode="lines", line=dict(color=BLUE, width=2))
    fig.update_layout(title="Loss ratio by month (%)", hovermode="x unified")
    st.plotly_chart(style(fig), width="stretch")
    st.caption(
        "The last two months look better than they are: injury claims take weeks to be "
        "reported, so recent months are still missing claims that have already happened."
    )
    st.dataframe(overview, hide_index=True, width="stretch")

# ------------------------------------------------------------------ segments
with tab_seg:
    labels = {
        "state": "State", "driver_age_band": "Driver age", "vehicle_type": "Vehicle",
        "channel": "Sales channel", "coverage": "Coverage", "business_type": "New vs renewal",
    }
    seg_type = st.radio("Break down by", list(labels), format_func=labels.get, horizontal=True)
    d = segments[segments.segment_type == seg_type].sort_values("loss_ratio_pct")
    book_lr = total_inc / total_ep * 100

    fig = px.bar(d, x="loss_ratio_pct", y="segment", orientation="h",
                 hover_data=["frequency_per_100", "severity", "avg_premium",
                             "indicated_rate_change_pct"])
    fig.update_traces(marker_color=BLUE, marker_line_width=0)
    fig.add_vline(x=book_lr, line_dash="dot", line_color=INK_2)
    fig.update_layout(title=f"Loss ratio by {labels[seg_type].lower()} (%) · dotted line = "
                            f"book average {book_lr:.1f}%",
                      xaxis_title=None, yaxis_title=None, bargap=0.35)
    st.plotly_chart(style(fig, 80 + 45 * len(d)), width="stretch")
    st.dataframe(d.drop(columns="segment_type"), hide_index=True, width="stretch")

# ------------------------------------------------------------------ coverages
with tab_cov:
    left, right = st.columns(2)
    fig = px.bar(coverage.sort_values("frequency_per_100"), x="frequency_per_100",
                 y="coverage_type", orientation="h")
    fig.update_traces(marker_color=BLUE)
    fig.update_layout(title="Claims per 100 car-years", xaxis_title=None, yaxis_title=None,
                      bargap=0.35)
    left.plotly_chart(style(fig), width="stretch")

    fig = px.bar(coverage.sort_values("mean_severity"), x="mean_severity",
                 y="coverage_type", orientation="h")
    fig.update_traces(marker_color=BLUE)
    fig.update_layout(title="Average cost per paid claim ($)", xaxis_title=None,
                      yaxis_title=None, bargap=0.35)
    right.plotly_chart(style(fig), width="stretch")
    st.dataframe(coverage, hide_index=True, width="stretch")

    st.subheader("How concentrated are losses?")
    st.dataframe(concentration, hide_index=True, width="stretch")

# ------------------------------------------------------------------ retention
with tab_ret:
    r = retention.copy()
    r["claim"] = r.had_paid_claim.map({True: "had a paid claim", False: "no claim"})
    r["year"] = r.expiry_year.astype(str)
    fig = px.bar(r, x="year", y="retention_pct", color="channel", barmode="group",
                 facet_col="claim", color_discrete_map=CHANNEL_COLORS,
                 category_orders={"channel": list(CHANNEL_COLORS)},
                 hover_data=["eligible_terms"])
    fig.update_traces(marker_line_color="white", marker_line_width=2)
    fig.for_each_annotation(lambda a: a.update(text=a.text.split("=")[-1]))
    fig.update_layout(title="Renewal rate by expiry year (%)", yaxis_title=None)
    fig.update_xaxes(title=None)
    st.plotly_chart(style(fig, 400), width="stretch")

    st.subheader("Customer cohorts: share still insured at each term")
    pivot = cohorts.pivot(index="cohort", columns="term_number", values="pct_of_cohort")
    pivot.columns = [f"Term {c}" for c in pivot.columns]
    st.dataframe(pivot.style.format("{:.1f}%", na_rep="–"), width="stretch")

# ------------------------------------------------------------------ ops
with tab_ops:
    fig = px.bar(ops.sort_values("avg_report_lag_days"), x="avg_report_lag_days",
                 y="coverage_type", orientation="h")
    fig.update_traces(marker_color=BLUE)
    fig.update_layout(title="Average days from accident to claim report", xaxis_title=None,
                      yaxis_title=None, bargap=0.35)
    st.plotly_chart(style(fig), width="stretch")
    st.dataframe(ops, hide_index=True, width="stretch")
