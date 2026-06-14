"""Shared SQLAlchemy instance.

Kept in its own module so models and the app factory can import it without
creating circular imports.
"""
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()
