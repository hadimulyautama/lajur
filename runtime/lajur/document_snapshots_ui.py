"""Private immutable document logos, behind the ordinary document tenant gate."""

from __future__ import annotations

import re
import sqlite3
from typing import Any

from .configuration_ui import UIResult
from .document_snapshots import logo_for
from .security import AccessDenied


def dispatch(
    conn: sqlite3.Connection,
    path: str,
    params: dict[str, str],
    user: sqlite3.Row,
    csrf: str,
    method: str,
    values: dict[str, Any],
) -> UIResult | None:
    del params, csrf, values
    match = re.fullmatch(r"/(documents|trade)/([^/]+)/snapshot-logo", path)
    if not match:
        return None
    if not user or not user["active"] or user["role"] not in {"owner", "accountant", "viewer"}:
        raise AccessDenied("Keanggotaan aktif perusahaan dokumen diperlukan.")
    if method != "GET":
        return UIResult(status="405 Method Not Allowed", headers=[("Allow", "GET")])
    content_type, content = logo_for(conn, "financial" if match[1] == "documents" else "trade", match[2])
    extension = "png" if content_type == "image/png" else "jpg"
    return UIResult(
        body=content,
        content_type=content_type,
        headers=[
            ("Content-Disposition", f'inline; filename="company-logo.{extension}"'),
            ("X-Content-Type-Options", "nosniff"),
            ("Cache-Control", "private, no-store"),
        ],
    )
