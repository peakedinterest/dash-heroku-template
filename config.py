"""Application configuration.

Centralizes environment-driven settings so the same codebase runs on local
SQLite today and Heroku Postgres later with no code change.
"""
import os

from dotenv import load_dotenv

# Load a local .env if present (no-op in production where vars come from the host).
load_dotenv()

BASE_DIR = os.path.abspath(os.path.dirname(__file__))


def database_uri():
    """Return a SQLAlchemy-compatible database URL.

    Defaults to a local SQLite file. Heroku Postgres exposes DATABASE_URL as
    ``postgres://...`` but SQLAlchemy 1.4+/2.x only accept ``postgresql://``,
    so we rewrite the scheme.
    """
    url = os.environ.get("DATABASE_URL", "").strip()
    if not url:
        return "sqlite:///" + os.path.join(BASE_DIR, "incidents.db")
    if url.startswith("postgres://"):
        url = url.replace("postgres://", "postgresql://", 1)
    return url


def _is_production():
    return os.environ.get("APP_ENV", "development").lower() == "production"


def _secret_key():
    key = os.environ.get("SECRET_KEY")
    if key:
        return key
    if _is_production():
        raise RuntimeError(
            "SECRET_KEY must be set in production. Generate one with "
            "`python -c \"import secrets; print(secrets.token_hex(32))\"`."
        )
    # Development-only fallback. Stable within a process so sessions survive reloads.
    return "dev-insecure-secret-key-do-not-use-in-production"


class Config:
    SECRET_KEY = _secret_key()

    SQLALCHEMY_DATABASE_URI = database_uri()
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # Session cookie hardening. Secure cookies require HTTPS, so only enable in prod.
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = _is_production()

    # Attachment storage
    STORAGE_BACKEND = os.environ.get("STORAGE_BACKEND", "local")
    UPLOAD_DIR = os.path.join(BASE_DIR, os.environ.get("UPLOAD_DIR", "uploads"))
    MAX_UPLOAD_BYTES = int(os.environ.get("MAX_UPLOAD_BYTES", 5 * 1024 * 1024))
    ALLOWED_UPLOAD_EXTENSIONS = {".png", ".jpg", ".jpeg", ".gif", ".pdf"}

    # Reject oversized request bodies at the Flask layer too.
    MAX_CONTENT_LENGTH = MAX_UPLOAD_BYTES + 1024 * 1024  # upload cap + slack for form fields
