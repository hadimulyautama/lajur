"""Explicit local monthly policy. No source formula replay or implicit authority."""

from __future__ import annotations

import sqlite3
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import UTC, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from . import accounting as ac
from . import fixed_assets as assets
from .db import audit, now, transaction, uid
from .security import AccessDenied, require_role

_authority: ContextVar[tuple[int, Callable[[str], dict[str, str] | None]] | None] = ContextVar(
    "asset_scheduler_authority", default=None
)


@contextmanager
def authority_scope(
    conn: sqlite3.Connection, resolve: Callable[[str], dict[str, str] | None]
) -> Iterator[None]:
    token = _authority.set((id(conn), resolve))
    try:
        yield
    finally:
        _authority.reset(token)


def current_clock() -> datetime:
    return datetime.now(UTC)


def policy(conn: sqlite3.Connection) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM asset_scheduler_versions ORDER BY revision DESC LIMIT 1").fetchone()
    if not row:
        return {
            "revision": 0,
            "enabled": 0,
            "timezone": "Asia/Jakarta",
            "first_month": "",
            "authority_revoked": False,
        }
    return {
        **dict(row),
        "authority_revoked": bool(
            conn.execute(
                "SELECT 1 FROM asset_scheduler_revocations WHERE version_id=?", (row["id"],)
            ).fetchone()
        ),
    }


def revoke_authority(conn: sqlite3.Connection, config: dict[str, Any]) -> None:
    """Trusted runner observation; permanent until an explicit new revision."""
    with transaction(conn):
        if (
            not config["revision"]
            or conn.execute(
                "SELECT 1 FROM asset_scheduler_revocations WHERE version_id=?", (config["id"],)
            ).fetchone()
        ):
            return
        conn.execute(
            "INSERT INTO asset_scheduler_revocations VALUES(?,'authorization_revoked',?)",
            (config["id"], now()),
        )
        audit(
            conn,
            None,
            "asset.scheduler.authority_revoked",
            "asset_scheduler",
            config["id"],
            {"revision": config["revision"], "reason": "observed_membership_role_or_permissions_change"},
        )


def due_through(config: dict[str, Any], *, clock: datetime | None = None) -> str:
    clock = clock or current_clock()
    if clock.tzinfo is None:
        raise ac.ValidationError("Waktu scheduler harus memiliki zona waktu.")
    local = clock.astimezone(ZoneInfo(config["timezone"]))
    return (local.date().replace(day=1) - timedelta(days=1)).strftime("%Y-%m")


def check_authority(
    conn: sqlite3.Connection, actor: sqlite3.Row, config: dict[str, Any] | None = None
) -> dict[str, str]:
    require_role(actor, "admin")
    scope = _authority.get()
    resolved = scope[1](str(actor["id"])) if scope and scope[0] == id(conn) else None
    if not resolved or set(resolved) != {"membership_id", "authority_hash"}:
        raise AccessDenied("Otoritas owner perusahaan untuk otomatisasi tidak tersedia atau telah dicabut.")
    if config and (
        config["actor_id"] != str(actor["id"])
        or config["membership_id"] != resolved["membership_id"]
        or config["authority_hash"] != resolved["authority_hash"]
    ):
        raise AccessDenied("Membership/peran otorisasi berubah; simpan ulang konfigurasi otomatisasi.")
    return resolved


def save_policy(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    if set(data) != {"expected_revision", "enabled", "timezone", "first_month", "reason"}:
        raise ac.ValidationError("Field otomatisasi tidak didukung; perusahaan mengikuti sesi.")
    with transaction(conn):
        authority = check_authority(conn, actor)
        if previous := ac.replay(conn, actor, "asset.scheduler.policy", key, data):
            return previous
        old = policy(conn)
        if str(data["expected_revision"]) != str(old["revision"]) or type(data["enabled"]) is not bool:
            raise ac.ValidationError("Konfigurasi berubah atau nilai aktif tidak valid; muat ulang.")
        name = ac.text(data["timezone"], "Zona waktu", 100)
        try:
            ZoneInfo(name)
        except (ZoneInfoNotFoundError, ValueError):
            raise ac.ValidationError("Gunakan nama zona IANA yang valid.") from None
        first = assets._month(data["first_month"])
        reason = ac.text(data["reason"], "Alasan perubahan", 500)
        identity = uid()
        conn.execute(
            "INSERT INTO asset_scheduler_versions VALUES(?,?,?,?,?,?,?,?,?,?)",
            (
                identity,
                old["revision"] + 1,
                int(data["enabled"]),
                name,
                first,
                actor["id"],
                authority["membership_id"],
                authority["authority_hash"],
                reason,
                now(),
            ),
        )
        audit(
            conn,
            actor["id"],
            "asset.scheduler.policy",
            "asset_scheduler",
            identity,
            {
                "revision": old["revision"] + 1,
                "enabled": data["enabled"],
                "timezone": name,
                "first_month": first,
                "reason": reason,
            },
        )
        ac.remember(conn, actor, "asset.scheduler.policy", key, data, identity)
        return identity


def historical(conn: sqlite3.Connection, asset_id: str) -> bool:
    row = conn.execute(
        "SELECT a.source_record_id,d.source_system,p.registration_document_id FROM assets a JOIN asset_profiles p ON p.asset_id=a.id JOIN documents d ON d.id=p.registration_document_id WHERE a.id=?",
        (asset_id,),
    ).fetchone()
    return bool(
        row
        and (
            row[0]
            or row[1] != "synthetic"
            or conn.execute(
                "SELECT 1 FROM source_mappings WHERE target_id IN (?,?) AND posting_authority='historical_ledger' LIMIT 1",
                (asset_id, row[2]),
            ).fetchone()
        )
    )


def occurrence(conn: sqlite3.Connection, asset_id: str, month: str) -> dict[str, Any] | None:
    row = conn.execute(
        "SELECT p.event_id,e.document_id FROM asset_depreciation_periods p JOIN asset_events e ON e.id=p.event_id WHERE p.asset_id=? AND p.period_month=?",
        (asset_id, month),
    ).fetchone()
    return dict(row) if row else None


def post_occurrence(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    if set(data) != {"asset_id", "month", "revision"}:
        raise ac.ValidationError("Field otomatisasi tidak didukung.")
    with transaction(conn):
        config = policy(conn)
        check_authority(conn, actor, config if config["revision"] else None)
        if config["authority_revoked"]:
            raise ac.ValidationError("Otoritas revisi ini telah dicabut; simpan revisi konfigurasi baru.")
        if not config["enabled"] or str(config["revision"]) != str(data["revision"]):
            raise ac.ValidationError(
                "Otomatisasi nonaktif atau revisi berubah; antrekan lama tidak dapat diposting."
            )
        asset_id, month = str(data["asset_id"]), assets._month(data["month"])
        if historical(conn, asset_id):
            raise ac.ValidationError("Aset historis impor tidak direplay oleh otomatisasi.")
        if month < config["first_month"] or month > due_through(config):
            raise ac.ValidationError("Periode di luar bulan awal otomatisasi atau belum berakhir.")
        if previous := ac.replay(conn, actor, "asset.scheduler.post", key, data):
            return previous
        identity = assets.depreciate_asset(
            conn, actor, {"asset_id": asset_id, "month": month}, "auto_asset_" + asset_id + "_" + month
        )
        audit(
            conn,
            actor["id"],
            "asset.scheduler.post",
            "asset",
            asset_id,
            {
                "event_id": identity,
                "month": month,
                "revision": config["revision"],
                "policy": "local_completed_month_end_no_proration",
            },
        )
        ac.remember(conn, actor, "asset.scheduler.post", key, data, identity)
        return identity
