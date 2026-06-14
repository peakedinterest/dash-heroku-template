"""Plain Flask routes for file-style responses (CSV export, attachment download).

These live on the Flask server (not Dash) because streaming a file back to the
browser is cleaner as a normal HTTP response. They sit under /app/ so the auth
gate protects them, and they enforce site scoping explicitly.
"""
from flask import Response, abort, request, send_from_directory
from flask_login import current_user, login_required

from models import Attachment
from services.export import incidents_to_csv
from services.incidents import (
    get_incident_for_user,
    incidents_dataframe,
)
from services.storage import StorageError, get_storage


def init_app(server):
    @server.route("/app/incidents/export.csv")
    @login_required
    def export_incidents():
        filters = {
            "search": request.args.get("search"),
            "site_id": request.args.get("site_id", type=int),
            "status": request.args.get("status"),
            "severity": request.args.get("severity"),
            "category": request.args.get("category"),
        }
        df = incidents_dataframe(current_user, filters)
        csv_bytes = incidents_to_csv(df)
        return Response(
            csv_bytes,
            mimetype="text/csv",
            headers={"Content-Disposition": "attachment; filename=incidents.csv"},
        )

    @server.route("/app/incidents/file/<path:storage_key>")
    @login_required
    def download_attachment(storage_key):
        attachment = Attachment.query.filter_by(storage_key=storage_key).first()
        if attachment is None:
            abort(404)
        # Must have access to the incident's site to download its evidence.
        incident = get_incident_for_user(current_user, attachment.incident_id)
        if incident is None:
            abort(403)
        try:
            directory, name = get_storage().open(storage_key)
        except StorageError:
            abort(404)
        return send_from_directory(
            directory, name, as_attachment=True, download_name=attachment.filename
        )
