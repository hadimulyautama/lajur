from __future__ import annotations

import hashlib
import hmac
import secrets
import sqlite3
import time

from .db import audit, now, transaction, uid

SESSION_AGE = 8 * 60 * 60


class AccessDenied(Exception):
    pass


def password_hash(password: str) -> str:
    if len(password) < 12 or len(password) > 256:
        raise ValueError("Kata sandi harus 12–256 karakter.")
    salt = secrets.token_hex(16)
    derived = hashlib.scrypt(password.encode(), salt=salt.encode(), n=16384, r=8, p=1).hex()
    return f"scrypt${salt}${derived}"


def verify_password(password: str, stored: str) -> bool:
    if len(password) > 256:
        return False
    _, salt, expected = stored.split("$")
    actual = hashlib.scrypt(password.encode(), salt=salt.encode(), n=16384, r=8, p=1).hex()
    return hmac.compare_digest(actual, expected)


def digest(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def create_user(conn: sqlite3.Connection, email: str, name: str, password: str, role: str) -> str:
    if role not in {"owner", "accountant", "viewer"} or "@" not in email:
        raise ValueError("Email atau peran tidak valid.")
    user_id = uid()
    conn.execute(
        "INSERT INTO users VALUES(?,?,?,?,?,1,?)",
        (user_id, email.lower().strip(), name, password_hash(password), role, now()),
    )
    return user_id


def require_role(actor: sqlite3.Row, permission: str = "write") -> None:
    permitted = {"owner"} if permission == "admin" else {"owner", "accountant"}
    if not actor["active"] or actor["role"] not in permitted:
        raise AccessDenied("Peran Anda tidak diizinkan melakukan tindakan ini.")


def new_session(conn: sqlite3.Connection, user_id: str | None = None) -> tuple[str, str]:
    token, csrf = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
    conn.execute("DELETE FROM sessions WHERE expires_at<?", (int(time.time()),))
    conn.execute(
        "INSERT INTO sessions VALUES(?,?,?,?,?)",
        (digest(token), user_id, csrf, int(time.time()) + SESSION_AGE, now()),
    )
    return token, csrf


def session(conn: sqlite3.Connection, token: str) -> sqlite3.Row | None:
    return conn.execute(
        "SELECT * FROM sessions WHERE token_hash=? AND expires_at>?", (digest(token), int(time.time()))
    ).fetchone()


def authenticate(conn: sqlite3.Connection, email: str, password: str, remote: str) -> sqlite3.Row | None:
    email = email.lower().strip()[:254]
    identities = [digest(email), digest(remote)]
    epoch = int(time.time())
    with transaction(conn):
        conn.execute("DELETE FROM login_attempts WHERE attempted_at<?", (epoch - 900,))
        for identity in identities:
            count = conn.execute(
                "SELECT COUNT(*) FROM login_attempts WHERE identity_hash=? AND attempted_at>?",
                (identity, epoch - 900),
            ).fetchone()[0]
            if count >= 10:
                raise AccessDenied("Terlalu banyak percobaan. Coba lagi dalam 15 menit.")
        user = conn.execute("SELECT * FROM users WHERE email=? AND active=1", (email,)).fetchone()
        # Perform equal-cost password work for unknown identities as well.
        stored = user["password_hash"] if user else "scrypt$unregistered$" + "0" * 128
        valid = verify_password(password, stored)
        if valid and user:
            conn.execute("DELETE FROM login_attempts WHERE identity_hash=?", (identities[0],))
            audit(conn, user["id"], "login", "user", user["id"], {})
            return user
        for identity in identities:
            conn.execute(
                "INSERT INTO login_attempts(identity_hash,attempted_at) VALUES(?,?)", (identity, epoch)
            )
    return None
