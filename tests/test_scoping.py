"""Site-scoping and incident-permission logic (the security-critical core)."""
from datetime import datetime

import pytest

from models import User
from services import incidents as svc
from services.export import incidents_to_csv


def _user(username):
    return User.query.filter_by(username=username).one()


def _make(user, site_id, **over):
    data = {
        "title": over.get("title", "Incident"),
        "description": "desc",
        "occurred_at": over.get("occurred_at", datetime(2026, 6, 1, 9, 0)),
        "category": over.get("category", "theft"),
        "severity": over.get("severity", "medium"),
        "site_id": site_id,
        "area_id": None,
        "location_detail": None,
        "involved_persons": None,
        "witnesses": None,
        "status": over.get("status", "open"),
    }
    return svc.create_incident(user, data)


def test_reporter_cannot_create_for_unassigned_site(app, ids):
    rep = _user("rep")  # assigned to Site A only
    with pytest.raises(PermissionError):
        _make(rep, ids["site_b"])


def test_reporter_only_sees_own_sites(app, ids):
    admin = _user("admin")
    _make(admin, ids["site_a"], title="A-incident")
    _make(admin, ids["site_b"], title="B-incident")

    rep = _user("rep")  # Site A
    titles = {i.title for i in svc.visible_incidents_query(rep).all()}
    assert "A-incident" in titles
    assert "B-incident" not in titles


def test_admin_sees_all_sites(app, ids):
    admin = _user("admin")
    _make(admin, ids["site_a"], title="A-incident")
    _make(admin, ids["site_b"], title="B-incident")
    titles = {i.title for i in svc.visible_incidents_query(admin).all()}
    assert {"A-incident", "B-incident"} <= titles


def test_get_incident_blocks_cross_site_access(app, ids):
    admin = _user("admin")
    inc = _make(admin, ids["site_b"], title="B-only")
    rep = _user("rep")  # Site A
    assert svc.get_incident_for_user(rep, inc.id) is None
    assert svc.get_incident_for_user(admin, inc.id) is not None


def test_reporter_cannot_edit_others_incident(app, ids):
    admin = _user("admin")
    inc = _make(admin, ids["site_a"], title="owned-by-admin")
    rep = _user("rep")  # same site, but not owner
    assert svc.can_edit_incident(rep, inc) is False
    with pytest.raises(PermissionError):
        svc.update_status(rep, inc, "closed")


def test_admin_can_update_status(app, ids):
    admin = _user("admin")
    inc = _make(admin, ids["site_a"])
    svc.update_status(admin, inc, "investigating")
    assert inc.status == "investigating"


def test_invalid_status_rejected(app, ids):
    admin = _user("admin")
    inc = _make(admin, ids["site_a"])
    with pytest.raises(ValueError):
        svc.update_status(admin, inc, "bogus")


def test_filters_apply(app, ids):
    admin = _user("admin")
    _make(admin, ids["site_a"], title="theft one", category="theft")
    _make(admin, ids["site_a"], title="vandal one", category="vandalism")
    out = svc.visible_incidents_query(admin, {"category": "vandalism"}).all()
    assert len(out) == 1
    assert out[0].category == "vandalism"


def test_csv_export_contains_rows(app, ids):
    admin = _user("admin")
    _make(admin, ids["site_a"], title="csv-row")
    df = svc.incidents_dataframe(admin)
    csv_bytes = incidents_to_csv(df)
    assert b"csv-row" in csv_bytes
    assert b"title" in csv_bytes  # header
