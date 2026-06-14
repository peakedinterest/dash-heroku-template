"""Pluggable attachment storage.

A small abstraction so today's local-disk store can be swapped for S3/object
storage later without touching call sites or the DB schema (Attachment.storage_key
holds an opaque key for either backend).
"""
import os
import uuid
from abc import ABC, abstractmethod

from werkzeug.utils import secure_filename

from config import Config


class StorageError(Exception):
    pass


class StorageBackend(ABC):
    @abstractmethod
    def save(self, data, filename, content_type=None):
        """Persist bytes and return an opaque storage_key."""

    @abstractmethod
    def open(self, storage_key):
        """Return (directory, filename) for serving, or raise StorageError."""


class LocalStorage(StorageBackend):
    def __init__(self, root):
        self.root = root
        os.makedirs(self.root, exist_ok=True)

    def save(self, data, filename, content_type=None):
        safe = secure_filename(filename) or "file"
        key = f"{uuid.uuid4().hex}_{safe}"
        path = os.path.join(self.root, key)
        # Guard against any path escaping the upload root.
        if not os.path.abspath(path).startswith(os.path.abspath(self.root)):
            raise StorageError("Invalid storage path.")
        with open(path, "wb") as f:
            f.write(data)
        return key

    def open(self, storage_key):
        path = os.path.join(self.root, storage_key)
        if not os.path.abspath(path).startswith(os.path.abspath(self.root)):
            raise StorageError("Invalid storage key.")
        if not os.path.exists(path):
            raise StorageError("File not found.")
        return self.root, storage_key


_backend = None


def get_storage():
    """Factory keyed on Config.STORAGE_BACKEND. Add 's3' here later."""
    global _backend
    if _backend is not None:
        return _backend
    if Config.STORAGE_BACKEND == "local":
        _backend = LocalStorage(Config.UPLOAD_DIR)
    else:
        raise StorageError(f"Unknown STORAGE_BACKEND: {Config.STORAGE_BACKEND}")
    return _backend


def validate_upload(data, filename):
    """Raise StorageError if the file violates the extension/size policy."""
    ext = os.path.splitext(secure_filename(filename))[1].lower()
    if ext not in Config.ALLOWED_UPLOAD_EXTENSIONS:
        raise StorageError(
            f"File type {ext or '(none)'} not allowed. "
            f"Allowed: {', '.join(sorted(Config.ALLOWED_UPLOAD_EXTENSIONS))}."
        )
    if len(data) > Config.MAX_UPLOAD_BYTES:
        raise StorageError(
            f"File exceeds size limit of {Config.MAX_UPLOAD_BYTES} bytes."
        )
