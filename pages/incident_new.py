"""Create a new incident, with site/area dropdowns scoped to the user."""
import base64
from datetime import datetime

import dash
from dash import Input, Output, State, callback, dcc, html
from flask_login import current_user

from db import db
from models import Attachment, CATEGORIES, SEVERITIES
from services.incidents import areas_for_site, create_incident, sites_for_user
from services.storage import StorageError, get_storage, validate_upload

dash.register_page(__name__, path="/incidents/new", name="New incident")

FIELD = {"marginBottom": "1rem"}
LABEL = {"fontWeight": "600", "display": "block", "marginBottom": "0.25rem"}
INPUT = {"width": "100%", "padding": "0.5rem", "boxSizing": "border-box"}
CARD = {"background": "#fff", "borderRadius": "10px", "padding": "1.5rem",
        "maxWidth": "720px", "boxShadow": "0 1px 6px rgba(0,0,0,0.06)"}


def _opts(values):
    return [{"label": v.replace("_", " ").title(), "value": v} for v in values]


def layout(**kwargs):
    if not current_user.is_authenticated:
        return html.Div("Please log in.")

    sites = sites_for_user(current_user)
    if not sites:
        return html.Div(
            "You are not assigned to any site yet. Ask an administrator to assign you.",
            style={**CARD, "color": "#991b1b"},
        )
    site_options = [{"label": s.name, "value": s.id} for s in sites]

    return html.Div(
        [
            html.H2("Report a new incident"),
            html.Div(
                [
                    html.Div([html.Label("Title *", style=LABEL),
                              dcc.Input(id="in-title", type="text", style=INPUT)], style=FIELD),
                    html.Div([html.Label("Description *", style=LABEL),
                              dcc.Textarea(id="in-description",
                                           style={**INPUT, "height": "120px"})], style=FIELD),
                    html.Div(
                        [
                            html.Div([html.Label("Date & time occurred *", style=LABEL),
                                      dcc.Input(id="in-occurred", type="datetime-local",
                                                style=INPUT)],
                                     style={"flex": "1 1 220px"}),
                            html.Div([html.Label("Category *", style=LABEL),
                                      dcc.Dropdown(id="in-category", options=_opts(CATEGORIES))],
                                     style={"flex": "1 1 180px"}),
                            html.Div([html.Label("Severity *", style=LABEL),
                                      dcc.Dropdown(id="in-severity", options=_opts(SEVERITIES),
                                                   value="medium")],
                                     style={"flex": "1 1 150px"}),
                        ],
                        style={"display": "flex", "gap": "1rem", "flexWrap": "wrap", **FIELD},
                    ),
                    html.Div(
                        [
                            html.Div([html.Label("Site *", style=LABEL),
                                      dcc.Dropdown(id="in-site", options=site_options)],
                                     style={"flex": "1 1 220px"}),
                            html.Div([html.Label("Area", style=LABEL),
                                      dcc.Dropdown(id="in-area", placeholder="(select a site first)")],
                                     style={"flex": "1 1 220px"}),
                            html.Div([html.Label("Location detail", style=LABEL),
                                      dcc.Input(id="in-location-detail", type="text", style=INPUT)],
                                     style={"flex": "1 1 220px"}),
                        ],
                        style={"display": "flex", "gap": "1rem", "flexWrap": "wrap", **FIELD},
                    ),
                    html.Div([html.Label("People involved", style=LABEL),
                              dcc.Textarea(id="in-involved",
                                           style={**INPUT, "height": "60px"})], style=FIELD),
                    html.Div([html.Label("Witnesses", style=LABEL),
                              dcc.Textarea(id="in-witnesses",
                                           style={**INPUT, "height": "60px"})], style=FIELD),
                    html.Div(
                        [
                            html.Label("Attachments (photos / PDF)", style=LABEL),
                            dcc.Upload(
                                id="in-upload",
                                multiple=True,
                                children=html.Div(["Drag & drop or ", html.A("select files")]),
                                style={"border": "1px dashed #94a3b8", "borderRadius": "6px",
                                       "padding": "1rem", "textAlign": "center",
                                       "color": "#475569"},
                            ),
                            html.Div(id="in-upload-preview",
                                     style={"fontSize": "0.85rem", "color": "#475569",
                                            "marginTop": "0.5rem"}),
                        ],
                        style=FIELD,
                    ),
                    html.Button("Create incident", id="in-submit", n_clicks=0,
                                style={"background": "#2563eb", "color": "#fff", "border": "none",
                                       "padding": "0.65rem 1.5rem", "borderRadius": "6px",
                                       "cursor": "pointer", "fontSize": "1rem"}),
                    html.Div(id="in-message", style={"marginTop": "1rem", "fontWeight": "600"}),
                ],
                style=CARD,
            ),
        ]
    )


@callback(
    Output("in-area", "options"),
    Input("in-site", "value"),
)
def populate_areas(site_id):
    if not site_id:
        return []
    return [{"label": a.name, "value": a.id} for a in areas_for_site(site_id)]


@callback(
    Output("in-upload-preview", "children"),
    Input("in-upload", "filename"),
)
def preview_files(filenames):
    if not filenames:
        return ""
    return "Selected: " + ", ".join(filenames)


@callback(
    Output("in-message", "children"),
    Output("in-title", "value"),
    Input("in-submit", "n_clicks"),
    State("in-title", "value"),
    State("in-description", "value"),
    State("in-occurred", "value"),
    State("in-category", "value"),
    State("in-severity", "value"),
    State("in-site", "value"),
    State("in-area", "value"),
    State("in-location-detail", "value"),
    State("in-involved", "value"),
    State("in-witnesses", "value"),
    State("in-upload", "contents"),
    State("in-upload", "filename"),
    prevent_initial_call=True,
)
def submit(n_clicks, title, description, occurred, category, severity, site_id,
           area_id, location_detail, involved, witnesses, contents, filenames):
    if not current_user.is_authenticated:
        return _err("Please log in."), dash.no_update

    missing = [name for name, val in
               [("title", title), ("description", description), ("date occurred", occurred),
                ("category", category), ("severity", severity), ("site", site_id)] if not val]
    if missing:
        return _err("Missing required fields: " + ", ".join(missing)), dash.no_update

    try:
        occurred_dt = datetime.fromisoformat(occurred)
    except (TypeError, ValueError):
        return _err("Invalid date/time."), dash.no_update

    data = {
        "title": title, "description": description, "occurred_at": occurred_dt,
        "category": category, "severity": severity, "site_id": site_id,
        "area_id": area_id, "location_detail": location_detail,
        "involved_persons": involved, "witnesses": witnesses,
    }

    try:
        incident = create_incident(current_user, data)
    except PermissionError as exc:
        return _err(str(exc)), dash.no_update

    # Persist attachments (validation per file; bad files are skipped with a note).
    saved, skipped = _save_attachments(incident, contents, filenames)

    msg = [html.Span(f"✔ Incident #{incident.id} created.", style={"color": "#15803d"})]
    if saved:
        msg.append(html.Span(f" {saved} file(s) attached.", style={"color": "#15803d"}))
    if skipped:
        msg.append(html.Span(" Skipped: " + "; ".join(skipped), style={"color": "#b91c1c"}))
    msg.append(dcc.Link(" Open incident →", href=f"/app/incidents/{incident.id}",
                        style={"marginLeft": "0.5rem"}))
    return html.Div(msg), ""


def _save_attachments(incident, contents, filenames):
    if not contents:
        return 0, []
    storage = get_storage()
    saved, skipped = 0, []
    for content, filename in zip(contents, filenames or []):
        try:
            _, b64 = content.split(",", 1)
            raw = base64.b64decode(b64)
            validate_upload(raw, filename)
            key = storage.save(raw, filename)
            db.session.add(Attachment(
                incident_id=incident.id, filename=filename, storage_key=key,
                size_bytes=len(raw), uploaded_by=current_user.id,
            ))
            saved += 1
        except (StorageError, ValueError) as exc:
            skipped.append(f"{filename} ({exc})")
    if saved:
        db.session.commit()
    return saved, skipped


def _err(text):
    return html.Span(text, style={"color": "#b91c1c"})
