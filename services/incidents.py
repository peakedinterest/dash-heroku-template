"""Incident query/creation helpers with built-in site scoping.

All read paths funnel through ``visible_incidents_query`` so a reporter can
never see incidents outside their assigned sites. Admins are unscoped.
"""
from datetime import datetime

import pandas as pd

from db import db
from models import Area, Incident, Site, STATUSES


def accessible_site_ids(user):
    """Return the site ids a user may act on, or None for unrestricted (admin)."""
    if user.is_admin:
        return None
    return user.site_ids


def user_can_access_site(user, site_id):
    if user.is_admin:
        return True
    return site_id in user.site_ids


def sites_for_user(user):
    """Sites a user may select from (all sites for admins)."""
    if user.is_admin:
        return Site.query.order_by(Site.name).all()
    if not user.site_ids:
        return []
    return (
        Site.query.filter(Site.id.in_(user.site_ids))
        .order_by(Site.name)
        .all()
    )


def areas_for_site(site_id):
    return Area.query.filter_by(site_id=site_id).order_by(Area.name).all()


def visible_incidents_query(user, filters=None):
    """Build a filtered, site-scoped Incident query.

    ``filters`` is an optional dict with keys: site_id, status, severity,
    category, search, date_from, date_to.
    """
    query = Incident.query
    site_ids = accessible_site_ids(user)
    if site_ids is not None:
        if not site_ids:
            # Reporter with no assigned sites sees nothing.
            return query.filter(db.false())
        query = query.filter(Incident.site_id.in_(site_ids))

    filters = filters or {}

    if filters.get("site_id"):
        query = query.filter(Incident.site_id == filters["site_id"])
    if filters.get("status"):
        query = query.filter(Incident.status == filters["status"])
    if filters.get("severity"):
        query = query.filter(Incident.severity == filters["severity"])
    if filters.get("category"):
        query = query.filter(Incident.category == filters["category"])
    if filters.get("search"):
        like = f"%{filters['search']}%"
        query = query.filter(
            db.or_(
                Incident.title.ilike(like),
                Incident.description.ilike(like),
                Incident.location_detail.ilike(like),
            )
        )
    if filters.get("date_from"):
        query = query.filter(Incident.occurred_at >= filters["date_from"])
    if filters.get("date_to"):
        query = query.filter(Incident.occurred_at <= filters["date_to"])

    return query.order_by(Incident.occurred_at.desc())


def get_incident_for_user(user, incident_id):
    """Return an incident only if the user may view it, else None."""
    incident = db.session.get(Incident, incident_id)
    if incident is None:
        return None
    if not user_can_access_site(user, incident.site_id):
        return None
    return incident


def can_edit_incident(user, incident):
    """Owner or admin may edit; both must still have site access."""
    if not user_can_access_site(user, incident.site_id):
        return False
    return user.is_admin or incident.reporter_id == user.id


def create_incident(user, data):
    """Create an incident, enforcing site access. ``data`` is a validated dict."""
    site_id = int(data["site_id"])
    if not user_can_access_site(user, site_id):
        raise PermissionError("You are not assigned to this site.")

    incident = Incident(
        title=data["title"],
        description=data["description"],
        occurred_at=data["occurred_at"],
        site_id=site_id,
        area_id=data.get("area_id"),
        location_detail=data.get("location_detail"),
        category=data["category"],
        severity=data["severity"],
        status=data.get("status", "open"),
        involved_persons=data.get("involved_persons"),
        witnesses=data.get("witnesses"),
        reporter_id=user.id,
    )
    db.session.add(incident)
    db.session.commit()
    return incident


def update_status(user, incident, new_status):
    if new_status not in STATUSES:
        raise ValueError("Invalid status.")
    if not can_edit_incident(user, incident):
        raise PermissionError("Not permitted to edit this incident.")
    incident.status = new_status
    db.session.commit()
    return incident


def incidents_dataframe(user, filters=None):
    """Return visible incidents as a pandas DataFrame for charts/CSV."""
    rows = visible_incidents_query(user, filters).all()
    records = []
    for inc in rows:
        records.append(
            {
                "id": inc.id,
                "title": inc.title,
                "occurred_at": inc.occurred_at,
                "site": inc.site.name if inc.site else "",
                "area": inc.area.name if inc.area else "",
                "location_detail": inc.location_detail or "",
                "category": inc.category,
                "severity": inc.severity,
                "status": inc.status,
                "involved_persons": inc.involved_persons or "",
                "witnesses": inc.witnesses or "",
                "reporter": inc.reporter.username if inc.reporter else "",
                "created_at": inc.created_at,
            }
        )
    columns = [
        "id", "title", "occurred_at", "site", "area", "location_detail",
        "category", "severity", "status", "involved_persons", "witnesses",
        "reporter", "created_at",
    ]
    return pd.DataFrame(records, columns=columns)
