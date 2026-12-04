"""Lightweight local admin authentication.

A single admin password, stored as a salted hash in data/admin_auth.json.
Set or change it with:

    python3 -m app.importer.cli set-admin-password

Admin API routes require a logged-in session (signed cookie). This is
deliberately simple: Mo runs on a private local network and the goal is to
stop casual/accidental library changes, not to resist targeted attack.
"""

from __future__ import annotations

from werkzeug.security import check_password_hash, generate_password_hash

from .importer.paths import DATA_DIR, read_json, write_json_atomic

ADMIN_AUTH_PATH = DATA_DIR / 'admin_auth.json'


def is_configured() -> bool:
    record = read_json(ADMIN_AUTH_PATH, {})
    return bool(record.get('password_hash'))


def set_password(password: str) -> None:
    if not password or len(password) < 4:
        raise ValueError('Password must be at least 4 characters')
    # pbkdf2 instead of werkzeug's scrypt default: scrypt is unavailable in
    # Python builds linked against LibreSSL (e.g. macOS system Python).
    write_json_atomic(ADMIN_AUTH_PATH, {
        'password_hash': generate_password_hash(password, method='pbkdf2:sha256'),
    })


def verify_password(password: str) -> bool:
    record = read_json(ADMIN_AUTH_PATH, {})
    stored = record.get('password_hash')
    if not stored:
        return False
    return check_password_hash(stored, password or '')
