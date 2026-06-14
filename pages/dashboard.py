"""Dashboard: KPI cards + Plotly charts, scoped and filterable by site."""
import dash
import pandas as pd
import plotly.express as px
from dash import Input, Output, callback, dcc, html
from flask_login import current_user

from models import SEVERITIES, STATUSES
from services.incidents import incidents_dataframe, sites_for_user

dash.register_page(__name__, path="/dashboard", name="Dashboard")

CARD = {"background": "#fff", "borderRadius": "10px", "padding": "1rem",
        "boxShadow": "0 1px 6px rgba(0,0,0,0.06)"}
SEVERITY_COLORS = {"low": "#16a34a", "medium": "#ca8a04", "high": "#ea580c",
                   "critical": "#dc2626"}


def _kpi(label, value, color="#0f172a"):
    return html.Div(
        [html.Div(value, style={"fontSize": "1.8rem", "fontWeight": "700", "color": color}),
         html.Div(label, style={"color": "#64748b", "fontSize": "0.85rem"})],
        style={**CARD, "flex": "1 1 160px", "textAlign": "center"},
    )


def layout(**kwargs):
    if not current_user.is_authenticated:
        return html.Div("Please log in.")
    site_options = [{"label": s.name, "value": s.id} for s in sites_for_user(current_user)]
    return html.Div(
        [
            html.Div(
                [
                    html.H2("Dashboard", style={"margin": 0}),
                    dcc.Dropdown(id="dash-site", options=site_options, placeholder="All sites",
                                 style={"width": "260px"}),
                ],
                style={"display": "flex", "justifyContent": "space-between",
                       "alignItems": "center", "marginBottom": "1rem"},
            ),
            html.Div(id="dash-kpis",
                     style={"display": "flex", "gap": "1rem", "flexWrap": "wrap",
                            "marginBottom": "1.25rem"}),
            html.Div(
                [
                    html.Div(dcc.Graph(id="chart-time"), style={**CARD, "flex": "1 1 480px"}),
                    html.Div(dcc.Graph(id="chart-severity"), style={**CARD, "flex": "1 1 320px"}),
                ],
                style={"display": "flex", "gap": "1rem", "flexWrap": "wrap",
                       "marginBottom": "1rem"},
            ),
            html.Div(
                [
                    html.Div(dcc.Graph(id="chart-category"), style={**CARD, "flex": "1 1 320px"}),
                    html.Div(dcc.Graph(id="chart-status"), style={**CARD, "flex": "1 1 280px"}),
                    html.Div(dcc.Graph(id="chart-site"), style={**CARD, "flex": "1 1 320px"}),
                ],
                style={"display": "flex", "gap": "1rem", "flexWrap": "wrap"},
            ),
        ]
    )


def _empty_fig(title):
    fig = px.scatter(title=title)
    fig.add_annotation(text="No data", showarrow=False, font={"size": 14})
    fig.update_layout(margin={"l": 30, "r": 20, "t": 40, "b": 30})
    return fig


@callback(
    Output("dash-kpis", "children"),
    Output("chart-time", "figure"),
    Output("chart-severity", "figure"),
    Output("chart-category", "figure"),
    Output("chart-status", "figure"),
    Output("chart-site", "figure"),
    Input("dash-site", "value"),
)
def render_dashboard(site_id):
    if not current_user.is_authenticated:
        raise dash.exceptions.PreventUpdate

    filters = {"site_id": site_id} if site_id else None
    df = incidents_dataframe(current_user, filters)

    # KPI cards
    total = len(df)
    open_count = int((df["status"] == "open").sum()) if total else 0
    this_month = 0
    avg_close = "—"
    if total:
        now = pd.Timestamp.utcnow().tz_localize(None)
        occurred = pd.to_datetime(df["occurred_at"])
        this_month = int(((occurred.dt.month == now.month) &
                          (occurred.dt.year == now.year)).sum())
    kpis = [
        _kpi("Total incidents", total),
        _kpi("Open", open_count, "#dc2626"),
        _kpi("This month", this_month),
        _kpi("Closed", int((df["status"] == "closed").sum()) if total else 0, "#15803d"),
    ]

    if not total:
        empty = _empty_fig("")
        return kpis, empty, empty, empty, empty, empty

    # Incidents over time (weekly)
    ts = df.copy()
    ts["occurred_at"] = pd.to_datetime(ts["occurred_at"])
    over_time = (ts.set_index("occurred_at").resample("W").size()
                 .reset_index(name="count"))
    fig_time = px.line(over_time, x="occurred_at", y="count", markers=True,
                       title="Incidents over time (weekly)")

    # By severity (ordered)
    sev = (df["severity"].value_counts()
           .reindex(SEVERITIES, fill_value=0).reset_index())
    sev.columns = ["severity", "count"]
    fig_sev = px.bar(sev, x="severity", y="count", color="severity",
                     color_discrete_map=SEVERITY_COLORS, title="By severity")
    fig_sev.update_layout(showlegend=False)

    # By category
    cat = df["category"].value_counts().reset_index()
    cat.columns = ["category", "count"]
    cat["category"] = cat["category"].str.replace("_", " ").str.title()
    fig_cat = px.bar(cat, x="count", y="category", orientation="h", title="By category")

    # By status (donut)
    stat = (df["status"].value_counts()
            .reindex(STATUSES, fill_value=0).reset_index())
    stat.columns = ["status", "count"]
    fig_status = px.pie(stat, names="status", values="count", hole=0.45,
                        title="By status")

    # By site
    site_counts = df["site"].value_counts().reset_index()
    site_counts.columns = ["site", "count"]
    fig_site = px.bar(site_counts, x="count", y="site", orientation="h",
                      title="Incidents by site")

    for fig in (fig_time, fig_sev, fig_cat, fig_status, fig_site):
        fig.update_layout(margin={"l": 40, "r": 20, "t": 40, "b": 30}, height=320)

    return kpis, fig_time, fig_sev, fig_cat, fig_status, fig_site
