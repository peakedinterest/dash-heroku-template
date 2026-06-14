"""Application entry point.

Builds the Flask ``server`` (exposed for gunicorn as ``app:server``), attaches
SQLAlchemy + migrations + auth, then mounts a Dash multi-page app under /app/.
"""
import os

import dash
from dash import html
from flask import Flask
from flask_migrate import Migrate

import auth
import models  # noqa: F401  (registers models with SQLAlchemy)
from auth import csrf
from config import Config
from db import db

# ---------------------------------------------------------------------------
# Flask server
# ---------------------------------------------------------------------------
server = Flask(__name__)
server.config.from_object(Config)

db.init_app(server)
migrate = Migrate(server, db)
auth.init_app(server)

# Register plain-Flask file routes (CSV export, downloads) before Dash mounts so
# these specific rules take precedence over Dash's catch-all page route.
import routes  # noqa: E402

routes.init_app(server)

# ---------------------------------------------------------------------------
# Dash app mounted under /app/
# ---------------------------------------------------------------------------
app = dash.Dash(
    __name__,
    server=server,
    use_pages=True,
    url_base_pathname="/app/",
    suppress_callback_exceptions=True,
    title="Security Incident Recorder",
)

# Import pages so they register themselves via dash.register_page.
import pages  # noqa: E402,F401
from components.navbar import make_navbar  # noqa: E402


def _app_layout():
    # A function layout is re-evaluated per request, so the navbar reflects the
    # currently logged-in user.
    return html.Div(
        [
            make_navbar(),
            html.Div(dash.page_container, style={"padding": "1.5rem"}),
        ]
    )


app.layout = _app_layout


def _exempt_dash_from_csrf():
    """Dash callback POSTs are same-origin JSON AJAX and carry no CSRF token.

    Exempt Dash's own endpoints from Flask-WTF CSRF while keeping the
    server-rendered auth forms protected.
    """
    seen = set()
    for rule in server.url_map.iter_rules():
        if rule.rule.startswith("/_dash") or rule.rule.startswith("/app/"):
            view = server.view_functions.get(rule.endpoint)
            if view is not None and rule.endpoint not in seen:
                csrf.exempt(view)
                seen.add(rule.endpoint)


_exempt_dash_from_csrf()


def init_db():
    """Create tables without migrations (handy for local/demo bootstrapping)."""
    with server.app_context():
        os.makedirs(Config.UPLOAD_DIR, exist_ok=True)
        db.create_all()


if __name__ == "__main__":
    init_db()
    app.run(debug=True, port=8050)
