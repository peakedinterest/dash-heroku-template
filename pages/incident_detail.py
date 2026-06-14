"""Incident detail: view, edit (owner/admin), status workflow, attachments."""
import dash
from dash import Input, Output, State, callback, dcc, html
from flask_login import current_user

from db import db
from models import CATEGORIES, SEVERITIES, STATUSES
from services.incidents import can_edit_incident, get_incident_for_user, update_status

dash.register_page(__name__, path_template="/incidents/<incident_id>", name="Incident detail")

CARD = {"background": "#fff", "borderRadius": "10px", "padding": "1.5rem",
        "maxWidth": "760px", "boxShadow": "0 1px 6px rgba(0,0,0,0.06)"}
LABEL = {"fontWeight": "600", "display": "block", "marginBottom": "0.25rem"}
INPUT = {"width": "100%", "padding": "0.5rem", "boxSizing": "border-box"}


def _opts(values):
    return [{"label": v.replace("_", " ").title(), "value": v} for v in values]


def _row(label, value):
    return html.Div(
        [html.Span(label, style={"fontWeight": "600", "color": "#475569",
                                 "display": "inline-block", "width": "160px"}),
         html.Span(value or "—")],
        style={"marginBottom": "0.4rem"},
    )


def layout(incident_id=None, **kwargs):
    if not current_user.is_authenticated:
        return html.Div("Please log in.")
    try:
        incident_id = int(incident_id)
    except (TypeError, ValueError):
        return html.Div("Invalid incident id.")

    incident = get_incident_for_user(current_user, incident_id)
    if incident is None:
        return html.Div("Incident not found or not accessible.",
                        style={**CARD, "color": "#991b1b"})

    editable = can_edit_incident(current_user, incident)

    attachments = incident.attachments
    if attachments:
        attach_children = [
            html.Li(html.A(a.filename, href=f"/app/incidents/file/{a.storage_key}"))
            for a in attachments
        ]
        attach_block = html.Ul(attach_children)
    else:
        attach_block = html.P("No attachments.", style={"color": "#64748b"})

    edit_panel = html.Div()
    if editable:
        edit_panel = html.Div(
            [
                html.H3("Update"),
                html.Label("Status", style=LABEL),
                html.Div(
                    [
                        dcc.Dropdown(id="dt-status", options=_opts(STATUSES),
                                     value=incident.status,
                                     style={"flex": "1 1 200px"}),
                        html.Button("Save status", id="dt-save-status", n_clicks=0,
                                    style={"background": "#2563eb", "color": "#fff",
                                           "border": "none", "padding": "0.5rem 1rem",
                                           "borderRadius": "6px", "cursor": "pointer"}),
                    ],
                    style={"display": "flex", "gap": "0.75rem", "alignItems": "center",
                           "marginBottom": "1rem"},
                ),
                html.Label("Severity", style=LABEL),
                dcc.Dropdown(id="dt-severity", options=_opts(SEVERITIES),
                             value=incident.severity, style={"marginBottom": "0.75rem"}),
                html.Label("Category", style=LABEL),
                dcc.Dropdown(id="dt-category", options=_opts(CATEGORIES),
                             value=incident.category, style={"marginBottom": "0.75rem"}),
                html.Label("Description", style=LABEL),
                dcc.Textarea(id="dt-description", value=incident.description,
                             style={**INPUT, "height": "100px", "marginBottom": "0.75rem"}),
                html.Label("Location detail", style=LABEL),
                dcc.Input(id="dt-location-detail", value=incident.location_detail or "",
                          type="text", style={**INPUT, "marginBottom": "0.75rem"}),
                html.Button("Save changes", id="dt-save-fields", n_clicks=0,
                            style={"background": "#0f766e", "color": "#fff", "border": "none",
                                   "padding": "0.5rem 1rem", "borderRadius": "6px",
                                   "cursor": "pointer"}),
                html.Div(id="dt-message", style={"marginTop": "0.75rem", "fontWeight": "600"}),
            ],
            style={**CARD, "marginTop": "1.5rem"},
        )

    return html.Div(
        [
            dcc.Store(id="dt-incident-id", data=incident.id),
            dcc.Link("← Back to incidents", href="/app/incidents",
                     style={"color": "#2563eb"}),
            html.H2(f"#{incident.id} — {incident.title}"),
            html.Div(
                [
                    _row("Status", html.Span(incident.status.title(), id="dt-status-badge")),
                    _row("Severity", incident.severity.title()),
                    _row("Category", incident.category.replace("_", " ").title()),
                    _row("Occurred", incident.occurred_at.strftime("%Y-%m-%d %H:%M")),
                    _row("Site", incident.site.name if incident.site else "—"),
                    _row("Area", incident.area.name if incident.area else "—"),
                    _row("Location detail", incident.location_detail),
                    _row("Reporter", incident.reporter.username if incident.reporter else "—"),
                    _row("People involved", incident.involved_persons),
                    _row("Witnesses", incident.witnesses),
                    html.Div([html.Span("Description", style={"fontWeight": "600",
                                                              "color": "#475569"}),
                              html.P(incident.description,
                                     style={"whiteSpace": "pre-wrap"})],
                             style={"marginTop": "0.75rem"}),
                    html.H3("Attachments"),
                    attach_block,
                ],
                style=CARD,
            ),
            edit_panel,
        ]
    )


@callback(
    Output("dt-status-badge", "children"),
    Output("dt-message", "children", allow_duplicate=True),
    Input("dt-save-status", "n_clicks"),
    State("dt-incident-id", "data"),
    State("dt-status", "value"),
    prevent_initial_call=True,
)
def save_status(n_clicks, incident_id, new_status):
    if not current_user.is_authenticated:
        raise dash.exceptions.PreventUpdate
    incident = get_incident_for_user(current_user, incident_id)
    if incident is None:
        raise dash.exceptions.PreventUpdate
    try:
        update_status(current_user, incident, new_status)
    except (PermissionError, ValueError) as exc:
        return dash.no_update, html.Span(str(exc), style={"color": "#b91c1c"})
    return new_status.title(), html.Span(f"Status updated to {new_status}.",
                                         style={"color": "#15803d"})


@callback(
    Output("dt-message", "children"),
    Input("dt-save-fields", "n_clicks"),
    State("dt-incident-id", "data"),
    State("dt-severity", "value"),
    State("dt-category", "value"),
    State("dt-description", "value"),
    State("dt-location-detail", "value"),
    prevent_initial_call=True,
)
def save_fields(n_clicks, incident_id, severity, category, description, location_detail):
    if not current_user.is_authenticated:
        raise dash.exceptions.PreventUpdate
    incident = get_incident_for_user(current_user, incident_id)
    if incident is None:
        raise dash.exceptions.PreventUpdate
    if not can_edit_incident(current_user, incident):
        return html.Span("Not permitted to edit this incident.", style={"color": "#b91c1c"})
    if severity not in SEVERITIES or category not in CATEGORIES:
        return html.Span("Invalid severity or category.", style={"color": "#b91c1c"})
    if not description:
        return html.Span("Description cannot be empty.", style={"color": "#b91c1c"})
    incident.severity = severity
    incident.category = category
    incident.description = description
    incident.location_detail = location_detail or None
    db.session.commit()
    return html.Span("Changes saved.", style={"color": "#15803d"})
