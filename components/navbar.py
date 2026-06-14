"""Role-aware top navigation, rebuilt per request from the current user."""
from dash import dcc, html
from flask_login import current_user

LINK_STYLE = {
    "color": "#e2e8f0",
    "textDecoration": "none",
    "marginRight": "1.25rem",
    "fontSize": "0.95rem",
}


def make_navbar():
    if not current_user.is_authenticated:
        return html.Div()

    links = [
        dcc.Link("Incidents", href="/app/incidents", style=LINK_STYLE),
        dcc.Link("New incident", href="/app/incidents/new", style=LINK_STYLE),
        dcc.Link("Dashboard", href="/app/dashboard", style=LINK_STYLE),
    ]
    if current_user.is_admin:
        links.append(dcc.Link("Sites", href="/app/sites", style=LINK_STYLE))
        # Plain Flask route (not a Dash page) -> use html.A.
        links.append(
            html.A("Add user", href="/register", style=LINK_STYLE)
        )

    return html.Div(
        [
            html.Div(
                [
                    html.Span(
                        "🛡 Security Incident Recorder",
                        style={"fontWeight": "700", "color": "#fff", "marginRight": "2rem"},
                    ),
                    *links,
                ],
                style={"display": "flex", "alignItems": "center", "flexWrap": "wrap"},
            ),
            html.Div(
                [
                    html.Span(
                        f"{current_user.username} ({current_user.role})",
                        style={"color": "#94a3b8", "marginRight": "1rem", "fontSize": "0.9rem"},
                    ),
                    html.A("Log out", href="/logout", style=LINK_STYLE),
                ],
                style={"display": "flex", "alignItems": "center"},
            ),
        ],
        style={
            "display": "flex",
            "justifyContent": "space-between",
            "alignItems": "center",
            "padding": "0.75rem 1.5rem",
            "background": "#0f172a",
            "flexWrap": "wrap",
        },
    )
