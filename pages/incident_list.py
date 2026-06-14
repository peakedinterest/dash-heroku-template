"""Incident list with search/filter, site-scoped to the current user."""
import urllib.parse

import dash
from dash import Input, Output, callback, dash_table, dcc, html
from flask_login import current_user

from models import CATEGORIES, SEVERITIES, STATUSES
from services.incidents import incidents_dataframe, sites_for_user

dash.register_page(__name__, path="/incidents", name="Incidents")

CARD = {
    "background": "#fff",
    "borderRadius": "10px",
    "padding": "1.25rem",
    "boxShadow": "0 1px 6px rgba(0,0,0,0.06)",
}


def _opts(values):
    return [{"label": v.replace("_", " ").title(), "value": v} for v in values]


def layout(**kwargs):
    if not current_user.is_authenticated:
        return html.Div("Please log in.")

    site_options = [{"label": s.name, "value": s.id} for s in sites_for_user(current_user)]

    filters = html.Div(
        [
            dcc.Input(
                id="flt-search",
                type="text",
                placeholder="Search title / description / location…",
                debounce=True,
                style={"flex": "2 1 220px", "padding": "0.5rem"},
            ),
            dcc.Dropdown(id="flt-site", options=site_options, placeholder="Site",
                         style={"flex": "1 1 150px"}),
            dcc.Dropdown(id="flt-status", options=_opts(STATUSES), placeholder="Status",
                         style={"flex": "1 1 130px"}),
            dcc.Dropdown(id="flt-severity", options=_opts(SEVERITIES), placeholder="Severity",
                         style={"flex": "1 1 130px"}),
            dcc.Dropdown(id="flt-category", options=_opts(CATEGORIES), placeholder="Category",
                         style={"flex": "1 1 150px"}),
        ],
        style={"display": "flex", "gap": "0.75rem", "flexWrap": "wrap",
               "alignItems": "center", "marginBottom": "1rem"},
    )

    return html.Div(
        [
            html.Div(
                [
                    html.H2("Incidents", style={"margin": 0}),
                    html.A("⬇ Export CSV", id="export-link", href="/app/incidents/export.csv",
                           style={"alignSelf": "center", "color": "#2563eb",
                                  "textDecoration": "none", "fontWeight": "600"}),
                ],
                style={"display": "flex", "justifyContent": "space-between",
                       "marginBottom": "1rem"},
            ),
            filters,
            html.Div(
                dash_table.DataTable(
                    id="incident-table",
                    columns=[
                        {"name": "ID", "id": "id"},
                        {"name": "Title", "id": "title"},
                        {"name": "Occurred", "id": "occurred"},
                        {"name": "Site", "id": "site"},
                        {"name": "Area", "id": "area"},
                        {"name": "Category", "id": "category"},
                        {"name": "Severity", "id": "severity"},
                        {"name": "Status", "id": "status"},
                        {"name": "Reporter", "id": "reporter"},
                    ],
                    data=[],
                    page_size=15,
                    sort_action="native",
                    style_cell={"padding": "0.5rem", "fontSize": "0.9rem",
                                "textAlign": "left", "fontFamily": "sans-serif"},
                    style_header={"fontWeight": "700", "background": "#f1f5f9"},
                    style_data_conditional=[
                        {"if": {"filter_query": '{severity} = "critical"', "column_id": "severity"},
                         "color": "#b91c1c", "fontWeight": "700"},
                        {"if": {"filter_query": '{severity} = "high"', "column_id": "severity"},
                         "color": "#c2410c", "fontWeight": "600"},
                        {"if": {"filter_query": '{status} = "closed"', "column_id": "status"},
                         "color": "#15803d"},
                    ],
                ),
                style=CARD,
            ),
            html.P(
                "Tip: click a row's ID to open it.",
                style={"color": "#64748b", "fontSize": "0.85rem"},
            ),
            html.Div(id="open-incident-link"),
        ]
    )


def _filters_dict(search, site, status, severity, category):
    return {
        "search": search or None,
        "site_id": site or None,
        "status": status or None,
        "severity": severity or None,
        "category": category or None,
    }


@callback(
    Output("incident-table", "data"),
    Output("export-link", "href"),
    Input("flt-search", "value"),
    Input("flt-site", "value"),
    Input("flt-status", "value"),
    Input("flt-severity", "value"),
    Input("flt-category", "value"),
)
def refresh_table(search, site, status, severity, category):
    if not current_user.is_authenticated:
        return [], "/app/incidents/export.csv"

    filters = _filters_dict(search, site, status, severity, category)
    df = incidents_dataframe(current_user, filters)

    data = []
    for _, row in df.iterrows():
        occurred = row["occurred_at"]
        data.append(
            {
                "id": int(row["id"]),
                "title": row["title"],
                "occurred": occurred.strftime("%Y-%m-%d %H:%M") if occurred is not None else "",
                "site": row["site"],
                "area": row["area"],
                "category": row["category"].replace("_", " ").title(),
                "severity": row["severity"].title(),
                "status": row["status"].title(),
                "reporter": row["reporter"],
            }
        )

    query = {k: v for k, v in filters.items() if v}
    href = "/app/incidents/export.csv"
    if query:
        href += "?" + urllib.parse.urlencode(query)
    return data, href


@callback(
    Output("open-incident-link", "children"),
    Input("incident-table", "active_cell"),
    Input("incident-table", "data"),
)
def open_incident(active_cell, data):
    if not active_cell or not data:
        return ""
    row = data[active_cell["row"]]
    incident_id = row["id"]
    return dcc.Link(
        f"➡ Open incident #{incident_id}",
        href=f"/app/incidents/{incident_id}",
        style={"display": "inline-block", "marginTop": "0.75rem",
               "fontWeight": "600", "color": "#2563eb"},
    )
