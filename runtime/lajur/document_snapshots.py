"""Frozen company/contact identity for newly created documents; never a backfill.

Central native profile projection is supplied by trusted ORM after tenant binding.
Old documents without source party snapshots are explicitly legacy/unknown.
"""

from __future__ import annotations

import base64
import hashlib
import json
import re
import sqlite3
from typing import Any
from uuid import UUID

from . import accounting as ac
from .db import now, transaction

COMPANY_FIELDS = {
    "name": 200,
    "email": 254,
    "phone": 40,
    "billing_address": 2000,
    "shipping_address": 2000,
    "country": 80,
    "tax_number": 32,
}
LEGACY_NOTICE = "Identitas historis perusahaan/kontak belum tersedia; tidak diisi mundur dari profil kini."


def _encoded(value: dict[str, Any]) -> tuple[str, str]:
    text = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return text, hashlib.sha256(text.encode()).hexdigest()


def _uuid(value: Any) -> str | None:
    if value is None:
        return None
    try:
        return str(UUID(str(value)))
    except (ValueError, TypeError, AttributeError):
        raise ac.ValidationError("Identitas profil/logo tidak valid.") from None


def sync_company_projection(conn: sqlite3.Connection, payload: dict[str, Any]) -> dict[str, Any]:
    """Internal bridge, never called with HTTP values or a user-selected company."""
    allowed = {
        *COMPANY_FIELDS,
        "company_id",
        "revision",
        "profile_version_id",
        "logo_id",
        "logo_sha256",
        "logo_content_type",
        "logo_bytes",
        "logo_width",
        "logo_height",
    }
    if set(payload) - allowed:
        raise ac.ValidationError("Field projection profil tidak didukung.")
    binding = conn.execute("SELECT value FROM tenant_metadata WHERE key='company_id'").fetchone()
    company_id = _uuid(payload.get("company_id"))
    if not company_id or not binding or company_id != binding[0]:
        raise ac.ValidationError("Projection profil harus cocok dengan perusahaan koneksi yang diotorisasi.")
    revision = payload.get("revision")
    if type(revision) is not int or revision < 0:
        raise ac.ValidationError("Revisi profil harus integer nonnegatif.")
    profile: dict[str, Any] = {}
    for field, maximum in COMPANY_FIELDS.items():
        value = payload.get(field, "")
        if not isinstance(value, str) or len(value) > maximum or "\x00" in value:
            raise ac.ValidationError("Field profil perusahaan tidak valid: " + field)
        profile[field] = value
    if not profile["name"].strip():
        raise ac.ValidationError("Nama projection perusahaan wajib diisi.")
    logo_id = _uuid(payload.get("logo_id"))
    logo_bytes = payload.get("logo_bytes")
    logo_sha = payload.get("logo_sha256")
    logo_type = payload.get("logo_content_type")
    width, height = payload.get("logo_width"), payload.get("logo_height")
    if logo_id:
        if (
            not isinstance(logo_bytes, bytes)
            or not 1 <= len(logo_bytes) <= 1048576
            or logo_type not in {"image/png", "image/jpeg"}
            or type(width) is not int
            or type(height) is not int
            or not 1 <= width <= 3000
            or not 1 <= height <= 3000
            or logo_sha != hashlib.sha256(logo_bytes).hexdigest()
            or (logo_type == "image/png" and not logo_bytes.startswith(b"\x89PNG\r\n\x1a\n"))
            or (logo_type == "image/jpeg" and not logo_bytes.startswith(b"\xff\xd8\xff"))
        ):
            raise ac.ValidationError(
                "Logo projection harus PNG/JPEG tersanitasi dengan hash dan ukuran cocok."
            )
    elif logo_bytes or logo_sha or logo_type or width or height:
        raise ac.ValidationError("Metadata logo tidak boleh terpisah dari identitas logo.")
    profile.update(
        company_id=company_id,
        revision=revision,
        profile_version_id=_uuid(payload.get("profile_version_id")),
        origin="native_company_profile",
        logo_id=logo_id,
        logo_sha256=logo_sha,
        logo_content_type=logo_type,
    )
    text, digest = _encoded(profile)
    current = conn.execute("SELECT * FROM ledger_company_profile_projection WHERE singleton=1").fetchone()
    if current and (
        current["revision"] > revision
        or (current["revision"] == revision and current["version_sha256"] == digest)
    ):
        return current_company(conn)
    with transaction(conn):
        current = conn.execute("SELECT * FROM ledger_company_profile_projection WHERE singleton=1").fetchone()
        if current and current["revision"] > revision:
            return current_company(conn)
        if current and current["revision"] == revision and current["version_sha256"] == digest:
            return current_company(conn)
        if current and current["revision"] == revision and current["version_sha256"] != digest:
            raise ac.ValidationError("Revisi profil yang sama tidak boleh menunjuk isi berbeda.")
        if logo_id:
            assert isinstance(logo_bytes, bytes)
            conn.execute(
                "INSERT OR IGNORE INTO document_logo_blobs VALUES(?,?,?,?,?,?,?)",
                (
                    logo_sha,
                    base64.b64encode(logo_bytes).decode(),
                    logo_type,
                    len(logo_bytes),
                    width,
                    height,
                    now(),
                ),
            )
        conn.execute(
            "INSERT OR IGNORE INTO ledger_company_profile_versions VALUES(?,?,?,?,?,?)",
            (digest, revision, profile["profile_version_id"], text, logo_sha, now()),
        )
        conn.execute(
            "INSERT INTO ledger_company_profile_projection VALUES(1,?,?,?) ON CONFLICT(singleton) DO UPDATE SET revision=excluded.revision,version_sha256=excluded.version_sha256,updated_at=excluded.updated_at",
            (revision, digest, now()),
        )
    return {**profile, "projection_sha256": digest}


def current_company(conn: sqlite3.Connection) -> dict[str, Any]:
    row = conn.execute(
        "SELECT v.* FROM ledger_company_profile_projection p JOIN ledger_company_profile_versions v ON v.payload_sha256=p.version_sha256 WHERE p.singleton=1"
    ).fetchone()
    if row:
        profile = json.loads(row["profile_json"])
        if _encoded(profile)[1] != row["payload_sha256"]:
            raise ac.ValidationError("Integritas snapshot profil perusahaan tidak cocok.")
        return {**profile, "projection_sha256": row["payload_sha256"]}
    company = conn.execute("SELECT name FROM company WHERE id=1").fetchone()
    return {
        **{key: "" for key in COMPANY_FIELDS},
        "name": company[0] if company else "Perusahaan Sintetis",
        "revision": None,
        "profile_version_id": None,
        "origin": "local_ledger_at_creation",
        "logo_id": None,
        "logo_sha256": None,
        "logo_content_type": None,
        "projection_sha256": None,
    }


def _contact(conn: sqlite3.Connection, contact_id: str | None) -> dict[str, Any] | None:
    if not contact_id:
        return None
    contact = conn.execute("SELECT * FROM contacts WHERE id=?", (contact_id,)).fetchone()
    if not contact:
        raise ac.ValidationError("Kontak snapshot tidak ditemukan pada perusahaan ini.")
    profile = conn.execute(
        "SELECT revision,payload_json FROM master_workflow_profiles WHERE entity_kind='contact' AND entity_id=?",
        (contact_id,),
    ).fetchone()
    extension = conn.execute(
        "SELECT revision,metadata_json FROM master_extensions WHERE entity_kind='contacts' AND entity_id=?",
        (contact_id,),
    ).fetchone()
    base_revision = extension["revision"] if extension else 0
    base_version = conn.execute(
        "SELECT id FROM master_versions WHERE entity_kind='contacts' AND entity_id=? AND revision=?",
        (contact_id, base_revision),
    ).fetchone()
    profile_version = conn.execute(
        "SELECT id FROM master_workflow_versions WHERE entity_kind='contact' AND entity_id=? AND revision=?",
        (contact_id, profile["revision"] if profile else 0),
    ).fetchone()
    return {
        **dict(contact),
        "base_revision": base_revision,
        "base_version_id": base_version[0] if base_version else None,
        "metadata": json.loads(extension["metadata_json"]) if extension else {},
        "profile_revision": profile["revision"] if profile else 0,
        "profile_version_id": profile_version[0] if profile_version else None,
        "profile": json.loads(profile["payload_json"]) if profile else {},
    }


def _freeze_created(
    conn: sqlite3.Connection,
    family: str,
    document_id: str,
    contact_id: str | None,
    policy: str = "local_creation",
) -> None:
    # Internal creation hooks only. Reads and migrations never call this function.
    if family not in {"financial", "trade"} or policy not in {"local_creation", "legacy_unknown"}:
        raise ac.ValidationError("Kebijakan snapshot dokumen tidak valid.")
    if policy == "legacy_unknown":
        identity = _legacy(contact_id)
    else:
        identity = {
            "status": "captured_at_creation",
            "notice": "",
            "company": current_company(conn),
            "contact": _contact(conn, contact_id),
        }
    text, digest = _encoded(identity)
    company = identity["company"]
    table = "financial_document_parties" if family == "financial" else "trade_document_parties"
    conn.execute(
        f"INSERT INTO {table} VALUES(?,?,?,?,?,?,?)",
        (
            document_id,
            text,
            digest,
            identity["status"],
            company.get("projection_sha256"),
            company.get("logo_sha256"),
            now(),
        ),
    )  # noqa: S608 — internal fixed family allowlist.


def _legacy(contact_id: str | None) -> dict[str, Any]:
    return {
        "status": "legacy_unknown",
        "notice": LEGACY_NOTICE,
        "company": {
            "name": "Identitas perusahaan historis belum tersedia",
            "origin": "legacy_unknown",
            "projection_sha256": None,
            "logo_sha256": None,
        },
        "contact": {
            "id": contact_id,
            "name": "Identitas kontak historis belum tersedia",
            "address": "",
            "profile": {},
        }
        if contact_id
        else None,
    }


def identity_for(conn: sqlite3.Connection, family: str, document_id: str) -> dict[str, Any]:
    if family not in {"financial", "trade"}:
        raise ac.ValidationError("Jenis snapshot dokumen tidak didukung.")
    parent, column, table = (
        ("documents", "document_id", "financial_document_parties")
        if family == "financial"
        else ("trade_documents", "trade_document_id", "trade_document_parties")
    )
    source = conn.execute(f"SELECT contact_id FROM {parent} WHERE id=?", (document_id,)).fetchone()  # noqa: S608 — fixed internal allowlist.
    if not source:
        raise ac.ValidationError("Dokumen snapshot tidak ditemukan pada perusahaan ini.")
    row = conn.execute(f"SELECT * FROM {table} WHERE {column}=?", (document_id,)).fetchone()  # noqa: S608 — fixed internal allowlist.
    if not row:
        return _legacy(source[0])
    identity = json.loads(row["identity_json"])
    if _encoded(identity)[1] != row["identity_sha256"] or identity["status"] != row["status"]:
        raise ac.ValidationError("Integritas snapshot identitas dokumen tidak cocok.")
    return {**identity, "identity_sha256": row["identity_sha256"], "captured_at": row["captured_at"]}


def contact_address(identity: dict[str, Any]) -> str:
    contact = identity.get("contact") or {}
    structured = contact.get("profile", {}).get("billing_address", {})
    if any(value for key, value in structured.items() if key != "country"):
        return ", ".join(value for value in structured.values() if value)
    return str(contact.get("address", ""))


def logo_for(conn: sqlite3.Connection, family: str, document_id: str) -> tuple[str, bytes]:
    identity = identity_for(conn, family, document_id)
    digest = identity["company"].get("logo_sha256")
    if not digest or not re.fullmatch(r"[a-f0-9]{64}", digest):
        raise LookupError()
    row = conn.execute("SELECT * FROM document_logo_blobs WHERE sha256=?", (digest,)).fetchone()
    if not row:
        raise ac.ValidationError("Logo historis tidak tersedia pada perusahaan ini.")
    content = base64.b64decode(row["content_base64"], validate=True)
    if len(content) != row["byte_length"] or hashlib.sha256(content).hexdigest() != digest:
        raise ac.ValidationError("Integritas logo historis tidak cocok.")
    return row["content_type"], content
