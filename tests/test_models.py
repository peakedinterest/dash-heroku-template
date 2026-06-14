from datetime import datetime

from config import database_uri
from db import db
from models import Area, Attachment, Incident, Site, User


def test_password_round_trip(app):
    u = User.query.filter_by(username="admin").one()
    assert u.check_password("password123")
    assert not u.check_password("wrong")


def test_incident_defaults(app):
    site = Site.query.filter_by(name="Site A").one()
    rep = User.query.filter_by(username="rep").one()
    inc = Incident(title="T", description="D", occurred_at=datetime.utcnow(),
                   site_id=site.id, category="theft", reporter_id=rep.id)
    db.session.add(inc)
    db.session.commit()
    assert inc.status == "open"
    assert inc.severity == "medium"


def test_site_area_cascade(app):
    site = Site(name="Cascade Site")
    site.areas = [Area(name="Zone 1"), Area(name="Zone 2")]
    db.session.add(site)
    db.session.commit()
    assert Area.query.filter_by(site_id=site.id).count() == 2
    db.session.delete(site)
    db.session.commit()
    assert Area.query.filter_by(site_id=site.id).count() == 0


def test_incident_attachment_cascade(app):
    site = Site.query.filter_by(name="Site A").one()
    rep = User.query.filter_by(username="rep").one()
    inc = Incident(title="T", description="D", occurred_at=datetime.utcnow(),
                   site_id=site.id, category="theft", reporter_id=rep.id)
    inc.attachments = [Attachment(filename="a.png", storage_key="k1", uploaded_by=rep.id)]
    db.session.add(inc)
    db.session.commit()
    inc_id = inc.id
    db.session.delete(inc)
    db.session.commit()
    assert Attachment.query.filter_by(incident_id=inc_id).count() == 0


def test_database_uri_postgres_rewrite(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgres://u:p@host:5432/db")
    assert database_uri() == "postgresql://u:p@host:5432/db"


def test_database_uri_default_sqlite(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    assert database_uri().startswith("sqlite:///")
