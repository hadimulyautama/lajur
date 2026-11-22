"""Immutable, nonposting inbound proof, bound to company, requester and form intent.

Local synthetic adapter stores the bounded bytes in the tenant ledger. It never
creates a filesystem path or sends data externally. Production retention/object
storage remains an operational design gate, not a claimed integration.
"""

from __future__ import annotations

import hashlib
import re
import sqlite3
from typing import Any
from urllib.parse import quote

from . import accounting as ac
from . import local_files
from .db import audit, now, transaction, uid
from .security import AccessDenied, require_role

ROOT = "/inventory/adjustment-batches"


def accepts_upload(path: str) -> bool:
    return path in {ROOT + "/new", "/inventory/counts/new", "/documents"} or bool(
        re.fullmatch(ROOT + r"/[^/]+/correct", path)
    )


def _intent(key: str) -> str:
    if not isinstance(key, str) or not 16 <= len(key) <= 200:
        raise ac.ValidationError("Intent formulir lampiran tidak valid.")
    return hashlib.sha256(key.encode()).hexdigest()


def stage(
    conn: sqlite3.Connection,
    actor: sqlite3.Row,
    key: str,
    filename: str,
    content: bytes,
    *,
    purpose: str = "inventory",
) -> str:
    require_role(actor)
    if purpose not in {"inventory", "expense"}:
        raise ac.ValidationError("Tujuan bukti tidak valid.")
    intent = _intent(key)
    filename = local_files._filename(filename)
    mime = local_files._validate_content(filename, content)
    digest = hashlib.sha256(content).hexdigest()
    with transaction(conn):
        old = conn.execute(
            "SELECT id FROM adjustment_uploads WHERE owner_user_id=? AND intent_sha256=? AND filename=? AND content_sha256=?",
            (actor["id"], intent, filename, digest),
        ).fetchone()
        if old:
            return str(old[0])
        identity = uid()
        conn.execute(
            "INSERT INTO adjustment_uploads VALUES(?,?,?,?,?,?,?,?,?)",
            (identity, actor["id"], intent, filename, mime, digest, len(content), content, now()),
        )
        audit(
            conn,
            actor["id"],
            "expense.proof.staged" if purpose == "expense" else "inventory.adjustment.proof.staged",
            "adjustment_upload",
            identity,
            {"filename": filename, "sha256": digest, "bytes": len(content), "posting": False},
        )
        return identity


def read(conn: sqlite3.Connection, identity: str) -> tuple[dict[str, Any], bytes]:
    row = conn.execute("SELECT * FROM adjustment_uploads WHERE id=?", (identity,)).fetchone()
    if not row:
        raise ac.ValidationError("Bukti penyesuaian tidak ditemukan pada perusahaan aktif.")
    meta = dict(row)
    content = bytes(meta.pop("content_bytes"))
    filename = local_files._filename(meta["filename"])
    mime = local_files._validate_content(filename, content)
    if (
        len(content) != meta["byte_length"]
        or hashlib.sha256(content).hexdigest() != meta["content_sha256"]
        or mime != meta["content_type"]
    ):
        raise ac.ValidationError("Hash/ukuran/tipe bukti penyesuaian tidak valid.")
    safe = re.sub(r"[^A-Za-z0-9._ -]", "_", filename)
    meta["content_disposition"] = (
        f"attachment; filename=\"{safe}\"; filename*=UTF-8''{quote(filename, safe='')}"
    )
    return meta, content


def owned(
    conn: sqlite3.Connection, actor: sqlite3.Row, identity: str, key: str | None = None
) -> dict[str, Any]:
    meta, _ = read(conn, identity)
    if meta["owner_user_id"] != actor["id"]:
        raise AccessDenied("Bukti belum diposting hanya dapat dipakai pemohon asal.")
    if key is not None and meta["intent_sha256"] != _intent(key):
        raise ac.ValidationError("Bukti berasal dari intent formulir lain; unggah ulang pada formulir ini.")
    return meta


def link(conn: sqlite3.Connection, actor: sqlite3.Row, identity: str, key: str, batch_id: str) -> None:
    require_role(actor)
    owned(conn, actor, identity, key)
    batch = conn.execute(
        "SELECT created_by FROM inventory_adjustment_batches WHERE id=?", (batch_id,)
    ).fetchone()
    if not batch or batch[0] != actor["id"]:
        raise AccessDenied("Bukti hanya ditautkan oleh pemohon pada kelompok yang dibuatnya.")
    conn.execute("INSERT INTO adjustment_batch_proofs VALUES(?,?,?)", (identity, batch_id, now()))
    audit(
        conn,
        actor["id"],
        "inventory.adjustment.proof.linked",
        "adjustment_batch",
        batch_id,
        {"upload_id": identity},
    )


def proofs(conn: sqlite3.Connection, batch_id: str) -> list[dict[str, Any]]:
    return [
        dict(row)
        for row in conn.execute(
            "SELECT u.id,u.filename,u.content_sha256,u.byte_length,u.content_type FROM adjustment_batch_proofs p JOIN adjustment_uploads u ON u.id=p.upload_id WHERE p.batch_id=? ORDER BY p.created_at,u.id",
            (batch_id,),
        )
    ]


def download(conn: sqlite3.Connection, actor: sqlite3.Row, identity: str) -> tuple[dict[str, Any], bytes]:
    # Controller additionally requires CURRENT inventory+files read permissions.
    local_files._actor(actor)
    meta, content = read(conn, identity)
    linked = conn.execute(
        "SELECT 1 FROM adjustment_batch_proofs WHERE upload_id=? UNION SELECT 1 FROM stocktake_proofs WHERE upload_id=?",
        (identity, identity),
    ).fetchone()
    if not linked and meta["owner_user_id"] != actor["id"]:
        raise AccessDenied("Bukti belum diposting hanya dapat dibaca pemohon asal.")
    return meta, content


def approval_proof(conn: sqlite3.Connection, item: dict[str, Any]) -> str | None:
    command = item["command"]
    if command.get("transport") != "web" or not accepts_upload(str(command.get("path", ""))):
        return None
    if command.get("path") == "/documents" and command.get("fields", {}).get("kind") != ["expense"]:
        return None
    values = command.get("fields", {}).get("upload_id", [])
    if not isinstance(values, list) or len(values) != 1 or not values[0]:
        return None
    meta, _ = read(conn, values[0])
    keys = command.get("fields", {}).get("key", [])
    if (
        meta["owner_user_id"] != item["requester_id"]
        or len(keys) != 1
        or meta["intent_sha256"] != _intent(keys[0])
    ):
        raise AccessDenied("Bukti tidak cocok dengan pemohon/intent pengajuan.")
    return str(values[0])
