"""Complete master-contact export; no financial documents or balances."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterable, Iterator
from typing import Any

from . import configuration as cfg
from . import master_workflows as mw

COLUMNS = [
    (name, name)
    for name in [
        "kind",
        "email",
        "address",
        "active",
        "master_revision",
        "profile_revision",
        "metadata_json",
        "profile_json",
        "groups_json",
        "master_versions_json",
        "profile_versions_json",
    ]
]


def records(conn: sqlite3.Connection, source: Iterable[dict[str, Any]]) -> Iterator[dict[str, Any]]:
    for record in source:
        identity = record["id"]
        base = cfg.get_master(conn, "contacts", identity)
        profile = mw.get_profile(conn, "contact", identity)
        versions = [
            {
                "revision": row["revision"],
                "recorded_utc": row["created_at"],
                "actor_id": row["actor_id"],
                "snapshot": json.loads(row["snapshot_json"]),
            }
            for row in conn.execute(
                "SELECT * FROM master_versions WHERE entity_kind='contacts' AND entity_id=? ORDER BY revision",
                (identity,),
            )
        ]
        groups = [
            {**mw.get_profile(conn, "group", group), "versions": mw.history(conn, "group", group)}
            for group in profile["payload"].get("group_ids", [])
        ]
        extra = {
            "metadata_json": base["metadata"],
            "profile_json": profile["payload"],
            "groups_json": groups,
            "master_versions_json": versions,
            "profile_versions_json": mw.history(conn, "contact", identity),
        }
        yield {
            **record,
            "active": int(base["active"]),
            "master_revision": base["revision"],
            "profile_revision": profile["revision"],
            **{key: json.dumps(value, ensure_ascii=False, sort_keys=True) for key, value in extra.items()},
        }
