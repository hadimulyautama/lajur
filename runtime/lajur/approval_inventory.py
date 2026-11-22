"""Fail-closed approval inventory validation. No inventory is installed."""
import hashlib
import json
import re
from dataclasses import dataclass
from threading import Lock

from psycopg import sql
from psycopg.pq import TransactionStatus

class InventoryHeld(Exception):
    """The dependency inventory cannot safely be used."""


_inventory_lock = Lock()
_inventory_bytes = None


def _validate_manifest(raw, expected_sha256):
    if (not isinstance(raw, bytes) or not isinstance(expected_sha256, str)
            or not re.fullmatch(r"[0-9a-f]{64}", expected_sha256)
            or hashlib.sha256(raw).hexdigest() != expected_sha256):
        raise InventoryHeld("approval inventory fingerprint mismatch")
    try:
        manifest = json.loads(raw)
        if set(manifest) != {"version", "schema", "apply_allowed", "tables", "excluded_names", "excluded_prefix", "dependency_tables", "base_sha256", "source_manifest_sha256"}:
            raise ValueError("invalid inventory keys")
        names = manifest["tables"]
        excluded = set(manifest["excluded_names"])
        expected = [name for name in names if name not in excluded and not name.startswith(manifest["excluded_prefix"])]
        if (manifest["version"] != 1 or manifest["schema"] != "lajur_ledger"
                or manifest["apply_allowed"] is not False
                or names != sorted(set(names))
                or expected != manifest["dependency_tables"]
                or any(not isinstance(name, str) or not re.fullmatch(r"[a-z_][a-z_0-9]*", name) for name in names)):
            raise ValueError("invalid inventory")
    except (KeyError, ValueError, TypeError, AttributeError) as exc:
        raise InventoryHeld("approval inventory invalid") from exc
    return manifest


@dataclass(frozen=True, repr=False)
class ApprovedInventory:
    """Immutable bytes and digest from reviewed server composition only.

    This is a data contract, not proof of the source's trustworthiness.
    """
    raw: bytes
    sha256: str

    def __post_init__(self):
        _validate_manifest(self.raw, self.sha256)


def _install_inventory(inventory):
    """Called once by trusted server composition, never from a request."""
    global _inventory_bytes
    if type(inventory) is not ApprovedInventory:
        raise InventoryHeld("approval inventory unavailable")
    _validate_manifest(inventory.raw, inventory.sha256)
    with _inventory_lock:
        if _inventory_bytes is not None:
            raise InventoryHeld("approval inventory already configured")
        _inventory_bytes = inventory.raw


def load_manifest():
    """Default deny; return a fresh object to prevent caller mutation."""
    if _inventory_bytes is None:
        raise InventoryHeld("approval inventory unavailable")
    return json.loads(_inventory_bytes)


def validate_inventory(raw, expected_role, expected_company):
    """Validate one tenant in an existing transaction; never alter privileges.

    Caller must hold the application company-writer lock throughout inventory
    and the subsequent hash/decision. This preflight alone does not prove that
    requirement, the policies' semantics, or SQLite/PG hash equivalence.
    """
    manifest = load_manifest()
    if raw.info.transaction_status != TransactionStatus.INTRANS:
        raise InventoryHeld("active transaction required")
    try:
        binding = raw.execute("SELECT session_user,current_user,lajur_private.current_company()::text").fetchone()
        if binding != (expected_role, expected_role, expected_company):
            raise InventoryHeld("binding mismatch")
        rows = raw.execute("""SELECT c.relname, c.relkind, c.relrowsecurity, c.relforcerowsecurity,
          pg_catalog.pg_has_role(current_user,c.relowner,'MEMBER'),
          pg_catalog.has_table_privilege(current_user,c.oid,'SELECT'),
          EXISTS(SELECT 1 FROM pg_catalog.pg_attribute a WHERE a.attrelid=c.oid AND a.attname='company_id' AND a.attnotnull AND a.atttypid='pg_catalog.uuid'::regtype AND NOT a.attisdropped),
          EXISTS(SELECT 1 FROM pg_catalog.pg_attribute a WHERE a.attrelid=c.oid AND a.attname='_lajur_rowid' AND a.attnotnull AND a.atttypid='pg_catalog.int8'::regtype AND NOT a.attisdropped),
          EXISTS(SELECT 1 FROM pg_catalog.aclexplode(COALESCE(c.relacl,pg_catalog.acldefault('r',c.relowner))) p WHERE p.grantee=0)
          FROM pg_catalog.pg_class c JOIN pg_catalog.pg_namespace n ON n.oid=c.relnamespace
          WHERE n.nspname='lajur_ledger' AND c.relkind IN ('r','p') ORDER BY c.relname""").fetchall()
        if [row[0] for row in rows] != manifest["tables"]:
            raise InventoryHeld("table inventory mismatch")
        needed = set(manifest["dependency_tables"])
        for name, kind, rls, forced, member, readable, company, rowid, public in rows:
            if kind not in ("r", "p") or not rls or not forced or member or not company or public:
                raise InventoryHeld("unsafe table metadata")
            if name in needed and (not readable or not rowid):
                raise InventoryHeld("dependency inaccessible")
        for name in manifest["dependency_tables"]:
            query = sql.SQL("SELECT EXISTS(SELECT 1 FROM {}.{} WHERE company_id=%s GROUP BY _lajur_rowid HAVING _lajur_rowid IS NULL OR count(*)>1)").format(
                sql.Identifier("lajur_ledger"), sql.Identifier(name))
            if raw.execute(query, (expected_company,)).fetchone() != (False,):
                raise InventoryHeld("unstable dependency order")
        return tuple(manifest["dependency_tables"])
    except InventoryHeld:
        raise
    except Exception as exc:
        raise InventoryHeld("inventory unavailable") from exc
