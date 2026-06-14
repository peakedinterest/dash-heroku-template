"""Admin-only: manage Sites, Areas, and user→site assignments."""
import dash
from dash import Input, Output, State, callback, dcc, html
from flask_login import current_user

from db import db
from models import Area, Site, User

dash.register_page(__name__, path="/sites", name="Sites")

CARD = {"background": "#fff", "borderRadius": "10px", "padding": "1.25rem",
        "boxShadow": "0 1px 6px rgba(0,0,0,0.06)", "marginBottom": "1.25rem"}
LABEL = {"fontWeight": "600", "display": "block", "marginBottom": "0.25rem"}
INPUT = {"width": "100%", "padding": "0.5rem", "boxSizing": "border-box",
         "marginBottom": "0.6rem"}
BTN = {"background": "#2563eb", "color": "#fff", "border": "none",
       "padding": "0.5rem 1.1rem", "borderRadius": "6px", "cursor": "pointer"}


def _admin_only():
    return current_user.is_authenticated and current_user.is_admin


def _site_options():
    return [{"label": s.name, "value": s.id} for s in Site.query.order_by(Site.name).all()]


def _sites_overview():
    sites = Site.query.order_by(Site.name).all()
    if not sites:
        return html.P("No sites yet.", style={"color": "#64748b"})
    items = []
    for s in sites:
        areas = ", ".join(a.name for a in s.areas) or "no areas"
        users = ", ".join(u.username for u in s.users) or "no users assigned"
        items.append(
            html.Li([
                html.Strong(s.name),
                html.Span(f"  ({s.city or '—'})", style={"color": "#64748b"}),
                html.Div(f"Areas: {areas}", style={"fontSize": "0.85rem", "color": "#475569"}),
                html.Div(f"Users: {users}", style={"fontSize": "0.85rem", "color": "#475569"}),
            ], style={"marginBottom": "0.6rem"})
        )
    return html.Ul(items)


def layout(**kwargs):
    if not _admin_only():
        return html.Div("Administrators only.", style={**CARD, "color": "#991b1b"})

    user_options = [{"label": f"{u.username} ({u.role})", "value": u.id}
                    for u in User.query.order_by(User.username).all()]

    return html.Div(
        [
            html.H2("Sites & areas"),
            html.Div(id="sites-overview", children=_sites_overview(), style=CARD),

            html.Div(
                [
                    html.H3("Add a site"),
                    dcc.Input(id="site-name", placeholder="Site name *", type="text", style=INPUT),
                    dcc.Input(id="site-address", placeholder="Address", type="text", style=INPUT),
                    html.Div(
                        [
                            dcc.Input(id="site-city", placeholder="City", type="text",
                                      style={**INPUT, "flex": 1}),
                            dcc.Input(id="site-region", placeholder="Region", type="text",
                                      style={**INPUT, "flex": 1}),
                            dcc.Input(id="site-postal", placeholder="Postal code", type="text",
                                      style={**INPUT, "flex": 1}),
                        ],
                        style={"display": "flex", "gap": "0.6rem"},
                    ),
                    html.Button("Add site", id="site-add", n_clicks=0, style=BTN),
                    html.Div(id="site-msg", style={"marginTop": "0.6rem", "fontWeight": "600"}),
                ],
                style=CARD,
            ),

            html.Div(
                [
                    html.H3("Add an area to a site"),
                    dcc.Dropdown(id="area-site", options=_site_options(),
                                 placeholder="Select site", style={"marginBottom": "0.6rem"}),
                    dcc.Input(id="area-name", placeholder="Area / zone name *", type="text",
                              style=INPUT),
                    html.Button("Add area", id="area-add", n_clicks=0, style=BTN),
                    html.Div(id="area-msg", style={"marginTop": "0.6rem", "fontWeight": "600"}),
                ],
                style=CARD,
            ),

            html.Div(
                [
                    html.H3("Assign user to sites"),
                    dcc.Dropdown(id="assign-user", options=user_options,
                                 placeholder="Select user", style={"marginBottom": "0.6rem"}),
                    dcc.Dropdown(id="assign-sites", options=_site_options(), multi=True,
                                 placeholder="Select sites", style={"marginBottom": "0.6rem"}),
                    html.Button("Save assignment", id="assign-save", n_clicks=0, style=BTN),
                    html.Div(id="assign-msg", style={"marginTop": "0.6rem", "fontWeight": "600"}),
                    html.P("Note: admins can access all sites regardless of assignment.",
                           style={"color": "#64748b", "fontSize": "0.85rem"}),
                ],
                style=CARD,
            ),
        ]
    )


def _ok(text):
    return html.Span(text, style={"color": "#15803d"})


def _err(text):
    return html.Span(text, style={"color": "#b91c1c"})


@callback(
    Output("site-msg", "children"),
    Output("sites-overview", "children", allow_duplicate=True),
    Input("site-add", "n_clicks"),
    State("site-name", "value"),
    State("site-address", "value"),
    State("site-city", "value"),
    State("site-region", "value"),
    State("site-postal", "value"),
    prevent_initial_call=True,
)
def add_site(n, name, address, city, region, postal):
    if not _admin_only():
        raise dash.exceptions.PreventUpdate
    if not name:
        return _err("Site name is required."), dash.no_update
    db.session.add(Site(name=name, address=address, city=city, region=region,
                        postal_code=postal))
    db.session.commit()
    return _ok(f"Site '{name}' added."), _sites_overview()


@callback(
    Output("area-msg", "children"),
    Output("sites-overview", "children", allow_duplicate=True),
    Input("area-add", "n_clicks"),
    State("area-site", "value"),
    State("area-name", "value"),
    prevent_initial_call=True,
)
def add_area(n, site_id, name):
    if not _admin_only():
        raise dash.exceptions.PreventUpdate
    if not site_id or not name:
        return _err("Select a site and enter an area name."), dash.no_update
    db.session.add(Area(site_id=int(site_id), name=name))
    db.session.commit()
    return _ok(f"Area '{name}' added."), _sites_overview()


@callback(
    Output("assign-msg", "children"),
    Output("sites-overview", "children", allow_duplicate=True),
    Input("assign-save", "n_clicks"),
    State("assign-user", "value"),
    State("assign-sites", "value"),
    prevent_initial_call=True,
)
def assign_user(n, user_id, site_ids):
    if not _admin_only():
        raise dash.exceptions.PreventUpdate
    if not user_id:
        return _err("Select a user."), dash.no_update
    user = db.session.get(User, int(user_id))
    if user is None:
        return _err("User not found."), dash.no_update
    user.sites = Site.query.filter(Site.id.in_(site_ids or [])).all()
    db.session.commit()
    return _ok(f"Updated site assignments for {user.username}."), _sites_overview()
