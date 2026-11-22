"""Expense links over the existing immutable, company-local staged evidence pool.

The legacy pool table retains its name for compatibility. A receipt is bound to
requester and intent before approval; linking is part of expense recognition.
No filesystem paths, external send or mutable attachment replacement is used.
"""

from __future__ import annotations

import sqlite3
from typing import Any

from . import accounting as ac
from . import adjustment_uploads, local_files
from .db import audit, now
from .security import AccessDenied, require_role


def link(conn: sqlite3.Connection, actor: sqlite3.Row, upload_id: str, key: str, document: str) -> None:
    require_role(actor)
    adjustment_uploads.owned(conn, actor, upload_id, key)
    row = conn.execute(
        "SELECT created_by FROM documents WHERE id=? AND kind='expense'", (document,)
    ).fetchone()
    if not row or row[0] != actor["id"]:
        raise AccessDenied("Bukti hanya dapat ditautkan ke biaya yang dibuat pemohon asal.")
    used = conn.execute(
        "SELECT 1 FROM adjustment_batch_proofs WHERE upload_id=? UNION ALL SELECT 1 FROM stocktake_proofs WHERE upload_id=? UNION ALL SELECT 1 FROM expense_proofs WHERE upload_id=?",
        (upload_id, upload_id, upload_id),
    ).fetchone()
    if used:
        raise ac.ValidationError("Bukti sudah ditautkan. Unggah bukti baru dengan intent dokumen baru.")
    conn.execute("INSERT INTO expense_proofs VALUES(?,?,?)", (upload_id, document, now()))
    audit(conn, actor["id"], "expense.proof.linked", "document", document, {"upload_id": upload_id})


def proofs(conn: sqlite3.Connection, document: str) -> list[dict[str, Any]]:
    return [
        dict(row)
        for row in conn.execute(
            "SELECT u.id,u.filename,u.content_sha256,u.byte_length,u.content_type FROM expense_proofs p JOIN adjustment_uploads u ON u.id=p.upload_id WHERE p.document_id=? ORDER BY p.created_at,u.id",
            (document,),
        )
    ]


def download(conn: sqlite3.Connection, actor: sqlite3.Row, upload_id: str) -> tuple[dict[str, Any], bytes]:
    local_files._actor(actor)
    meta, content = adjustment_uploads.read(conn, upload_id)
    if not conn.execute("SELECT 1 FROM expense_proofs WHERE upload_id=?", (upload_id,)).fetchone():
        adjustment_uploads.owned(conn, actor, upload_id)
    return meta, content
