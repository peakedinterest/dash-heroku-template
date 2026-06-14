"""ORM models for the security incident recorder.

Designed to be Postgres-portable: no SQLite-specific types, opaque storage keys
for attachments, and structured Site/Area references instead of free-text only.
"""
from datetime import datetime

from flask_login import UserMixin
from werkzeug.security import check_password_hash, generate_password_hash

from db import db

# Categories and enumerations kept as module constants so forms, validation,
# and charts share a single source of truth.
ROLES = ("reporter", "admin")
CATEGORIES = ("theft", "trespassing", "vandalism", "access_violation", "other")
SEVERITIES = ("low", "medium", "high", "critical")
STATUSES = ("open", "investigating", "closed")


# Many-to-many: which sites a user is assigned to (scopes reporters).
user_sites = db.Table(
    "user_sites",
    db.Column("user_id", db.Integer, db.ForeignKey("users.id"), primary_key=True),
    db.Column("site_id", db.Integer, db.ForeignKey("sites.id"), primary_key=True),
)


class User(UserMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False, index=True)
    email = db.Column(db.String(255), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False, default="reporter")
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    sites = db.relationship("Site", secondary=user_sites, back_populates="users")
    incidents = db.relationship(
        "Incident", back_populates="reporter", foreign_keys="Incident.reporter_id"
    )

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    @property
    def is_admin(self):
        return self.role == "admin"

    @property
    def site_ids(self):
        return [s.id for s in self.sites]

    def __repr__(self):
        return f"<User {self.username} ({self.role})>"


class Site(db.Model):
    __tablename__ = "sites"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    address = db.Column(db.String(255))
    city = db.Column(db.String(120))
    region = db.Column(db.String(120))
    postal_code = db.Column(db.String(20))
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    areas = db.relationship(
        "Area", back_populates="site", cascade="all, delete-orphan"
    )
    users = db.relationship("User", secondary=user_sites, back_populates="sites")
    incidents = db.relationship("Incident", back_populates="site")

    def __repr__(self):
        return f"<Site {self.name}>"


class Area(db.Model):
    __tablename__ = "areas"

    id = db.Column(db.Integer, primary_key=True)
    site_id = db.Column(db.Integer, db.ForeignKey("sites.id"), nullable=False)
    name = db.Column(db.String(120), nullable=False)

    site = db.relationship("Site", back_populates="areas")
    incidents = db.relationship("Incident", back_populates="area")

    def __repr__(self):
        return f"<Area {self.name}>"


class Incident(db.Model):
    __tablename__ = "incidents"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=False)
    occurred_at = db.Column(db.DateTime, nullable=False)

    site_id = db.Column(db.Integer, db.ForeignKey("sites.id"), nullable=False, index=True)
    area_id = db.Column(db.Integer, db.ForeignKey("areas.id"), nullable=True)
    location_detail = db.Column(db.String(255))

    category = db.Column(db.String(50), nullable=False)
    severity = db.Column(db.String(20), nullable=False, default="medium")
    status = db.Column(db.String(20), nullable=False, default="open", index=True)

    involved_persons = db.Column(db.Text)
    witnesses = db.Column(db.Text)

    reporter_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    site = db.relationship("Site", back_populates="incidents")
    area = db.relationship("Area", back_populates="incidents")
    reporter = db.relationship(
        "User", back_populates="incidents", foreign_keys=[reporter_id]
    )
    attachments = db.relationship(
        "Attachment", back_populates="incident", cascade="all, delete-orphan"
    )

    def __repr__(self):
        return f"<Incident #{self.id} {self.title!r} [{self.status}]>"


class Attachment(db.Model):
    __tablename__ = "attachments"

    id = db.Column(db.Integer, primary_key=True)
    incident_id = db.Column(
        db.Integer, db.ForeignKey("incidents.id"), nullable=False
    )
    filename = db.Column(db.String(255), nullable=False)
    # Opaque key: a path under UPLOAD_DIR now, an object-store key later.
    storage_key = db.Column(db.String(512), nullable=False)
    content_type = db.Column(db.String(100))
    size_bytes = db.Column(db.Integer)
    uploaded_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    uploaded_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)

    incident = db.relationship("Incident", back_populates="attachments")
    uploader = db.relationship("User", foreign_keys=[uploaded_by])

    def __repr__(self):
        return f"<Attachment {self.filename}>"
