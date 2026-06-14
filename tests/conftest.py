"""Pytest fixtures.

Point the app at a temporary SQLite file *before* importing it, so the
configured engine uses the test database.
"""
import os
import tempfile

import pytest

# Configure the environment before app import so Config picks it up.
_db_fd, _db_path = tempfile.mkstemp(suffix=".db")
os.close(_db_fd)
os.environ["DATABASE_URL"] = "sqlite:///" + _db_path
os.environ["SECRET_KEY"] = "test-secret"
os.environ["APP_ENV"] = "development"

from app import server as _server  # noqa: E402
from db import db  # noqa: E402
from models import Site, User  # noqa: E402


@pytest.fixture
def app():
    _server.config.update(TESTING=True, WTF_CSRF_ENABLED=False)
    with _server.app_context():
        db.drop_all()
        db.create_all()

        site_a = Site(name="Site A", city="Townsville")
        site_b = Site(name="Site B", city="Otherton")
        db.session.add_all([site_a, site_b])
        db.session.flush()

        admin = User(username="admin", email="admin@example.com", role="admin")
        admin.set_password("password123")
        admin.sites = [site_a]

        reporter = User(username="rep", email="rep@example.com", role="reporter")
        reporter.set_password("password123")
        reporter.sites = [site_a]

        other = User(username="rep2", email="rep2@example.com", role="reporter")
        other.set_password("password123")
        other.sites = [site_b]

        db.session.add_all([admin, reporter, other])
        db.session.commit()

        yield _server

        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def ids(app):
    """Convenience: return commonly used record ids within the app context."""
    return {
        "site_a": Site.query.filter_by(name="Site A").one().id,
        "site_b": Site.query.filter_by(name="Site B").one().id,
        "admin": User.query.filter_by(username="admin").one().id,
        "rep": User.query.filter_by(username="rep").one().id,
        "rep2": User.query.filter_by(username="rep2").one().id,
    }


def login(client, username, password="password123"):
    return client.post(
        "/login",
        data={"username": username, "password": password},
        follow_redirects=False,
    )
