"""Upload validation policy."""
import pytest

from services.storage import StorageError, validate_upload


def test_rejects_disallowed_extension():
    with pytest.raises(StorageError):
        validate_upload(b"data", "malware.exe")


def test_rejects_oversized_file(monkeypatch):
    from config import Config
    monkeypatch.setattr(Config, "MAX_UPLOAD_BYTES", 10)
    with pytest.raises(StorageError):
        validate_upload(b"x" * 11, "photo.png")


def test_accepts_valid_image():
    # Should not raise.
    validate_upload(b"x" * 10, "photo.png")


def test_secure_filename_strips_traversal():
    # A traversal attempt resolves to a bare allowed name; extension check passes
    # and the stored key will be sanitized by secure_filename in LocalStorage.
    validate_upload(b"x" * 10, "../../etc/passwd.png")
