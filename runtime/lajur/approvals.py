"""Immutable company approval requests; verified financial effects before commit.

A trusted gateway supplies a fresh company authority resolver and a closed
command interpreter. Neither payloads nor headers can grant execution proof.
Direct service/API/job postings remain gated when a configured policy applies.
"""

from __future__ import annotations

import hashlib
import json
import re
import sqlite3
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from typing import Any

from . import accounting as ac
from .db import audit, now, transaction, uid
from .security import AccessDenied, require_role

KINDS = frozenset({"invoice", "payment", "expense", "manual", "reversal", "opening"})


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _hash(value: Any) -> str:
    return hashlib.sha256(_json(value).encode()).hexdigest()


@dataclass(frozen=True)
class Identity:
    user_id: str
    role_id: str
    role_name: str
    base_role: str
    permission_hash: str
    can_approve: bool

    @property
    def digest(self) -> str:
        return _hash([self.user_id, self.role_id, self.base_role, self.permission_hash, self.can_approve])


@dataclass(frozen=True)
class Authority:
    connection_id: int
    resolve: Callable[[str], Identity | None]
    roles: Callable[[], dict[str, str]]


@dataclass(frozen=True)
class Proof:
    connection_id: int
    mode: str
    effects_hash: str = ""
    request_id: str = ""
    policy_id: str = ""


_authority: ContextVar[Authority | None] = ContextVar("approval_authority", default=None)
_proof: ContextVar[Proof | None] = ContextVar("approval_proof", default=None)


@contextmanager
def authority_scope(
    conn: sqlite3.Connection, resolve: Callable[[str], Identity | None], roles: Callable[[], dict[str, str]]
) -> Iterator[None]:
    token = _authority.set(Authority(id(conn), resolve, roles))
    try:
        yield
    finally:
        _authority.reset(token)


def identity(conn: sqlite3.Connection, user_id: str) -> Identity:
    authority = _authority.get()
    if not authority or authority.connection_id != id(conn):
        raise AccessDenied("Konteks membership approval tepercaya tidak tersedia; tindakan ditutup.")
    result = authority.resolve(user_id)
    if not result or result.user_id != user_id:
        raise AccessDenied("Membership/peran perusahaan tidak lagi aktif.")
    return result


def policy(conn: sqlite3.Connection) -> dict[str, Any] | None:
    row = conn.execute("SELECT * FROM approval_policy_versions ORDER BY revision DESC LIMIT 1").fetchone()
    return {**dict(row), "rules": json.loads(row["rules_json"])} if row else None


def save_policy(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor, "admin")
    required = {"expected_revision", "enabled", "rules", "reason"}
    if not required <= set(data) or set(data) - required - {"amount_basis"}:
        raise ac.ValidationError("Field kebijakan approval tidak didukung; perusahaan berasal dari sesi.")
    with transaction(conn):
        if previous := ac.replay(conn, actor, "approval.policy", key, data):
            return previous
        who = identity(conn, actor["id"])
        if who.base_role != "owner":
            raise AccessDenied("Hanya owner perusahaan aktif dapat mengubah kebijakan approval.")
        amount_basis = data.get("amount_basis", "document_total")
        if amount_basis not in {"document_total", "debit_volume"}:
            raise ac.ValidationError("Pilih dasar nominal nilai dokumen atau volume debit jurnal.")
        current = policy(conn)
        revision = current["revision"] if current else 0
        if str(data["expected_revision"]) != str(revision) or type(data["enabled"]) is not bool:
            raise ac.ValidationError("Kebijakan berubah atau nilai enabled tidak valid; muat ulang.")
        authority = _authority.get()
        assert authority
        roles = authority.roles()
        rules = data["rules"]
        if not isinstance(rules, list) or len(rules) > 20 or data["enabled"] and not rules:
            raise ac.ValidationError("Kebijakan aktif memerlukan 1–20 aturan ambang nominal.")
        parsed, combinations = [], set()
        for rule in rules:
            if not isinstance(rule, dict) or set(rule) != {"minimum", "kinds", "steps"}:
                raise ac.ValidationError("Aturan memerlukan minimum, jenis posting dan urutan peran.")
            minimum = ac.money(rule["minimum"], positive=False)
            kinds, steps = rule["kinds"], rule["steps"]
            if (
                not isinstance(kinds, list)
                or not kinds
                or len(set(kinds)) != len(kinds)
                or not set(kinds) <= KINDS
            ):
                raise ac.ValidationError("Jenis posting approval tidak valid.")
            if (
                not isinstance(steps, list)
                or not 1 <= len(steps) <= 5
                or any(role not in roles for role in steps)
            ):
                raise ac.ValidationError("Pilih 1–5 peran yang tersedia pada perusahaan aktif.")
            for kind in kinds:
                if (kind, minimum) in combinations:
                    raise ac.ValidationError("Ambang dan jenis posting yang sama tidak boleh ambigu.")
                combinations.add((kind, minimum))
            parsed.append(
                {
                    "amount_basis": amount_basis,
                    "minimum_minor": minimum,
                    "kinds": sorted(kinds),
                    "steps": steps,
                    "role_names": [roles[role] for role in steps],
                }
            )
        result = uid()
        conn.execute(
            "INSERT INTO approval_policy_versions VALUES(?,?,?,?,?,?,?)",
            (
                result,
                revision + 1,
                int(data["enabled"]),
                _json(parsed),
                ac.text(data["reason"], "Alasan kebijakan", 500),
                actor["id"],
                now(),
            ),
        )
        audit(
            conn,
            actor["id"],
            "approval.policy.revised",
            "approval_policy",
            result,
            {
                "revision": revision + 1,
                "enabled": data["enabled"],
                "threshold_basis": amount_basis,
            },
        )
        ac.remember(conn, actor, "approval.policy", key, data, result)
        return result


def enabled(conn: sqlite3.Connection) -> bool:
    current = policy(conn)
    return bool(current and current["enabled"])


def nonposting_before(conn: sqlite3.Connection) -> tuple[int, int] | None:
    if not conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='goods_amendments'"
    ).fetchone():
        return None
    return (
        conn.execute("SELECT COALESCE(MAX(rowid),0) FROM goods_amendments").fetchone()[0],
        conn.execute("SELECT COALESCE(MAX(rowid),0) FROM goods_agreement_events").fetchone()[0],
    )


def nonposting_effects(conn: sqlite3.Connection, boundary: tuple[int, int] | None) -> list[dict[str, Any]]:
    if boundary is None:
        return []
    grouped: dict[str, dict[str, Any]] = {}
    for raw in conn.execute(
        "SELECT effective_date,'amend' kind,snapshot_json FROM goods_amendments WHERE rowid>? UNION ALL SELECT effective_date,kind,snapshot_json FROM goods_agreement_events WHERE rowid>?",
        boundary,
    ):
        snapshot = json.loads(raw["snapshot_json"])
        root = snapshot["root_id"]
        item = grouped.setdefault(
            root,
            {
                "date": raw["effective_date"],
                "kind": "manual",
                "total_minor": 0,
                "lines": [],
                "nonposting_exposure_minor": 0,
                "nonposting_actions": [],
            },
        )
        exposure = max(snapshot["old_gross_minor"], snapshot["new_gross_minor"])
        item["date"] = max(item["date"], raw["effective_date"])
        item["total_minor"] = item["nonposting_exposure_minor"] = max(item["total_minor"], exposure)
        item["nonposting_actions"] = sorted(set([*item["nonposting_actions"], raw["kind"]]))
    return list(grouped.values())


def effects(
    conn: sqlite3.Connection, boundary: int, nonposting_boundary: tuple[int, int] | None = None
) -> list[dict[str, Any]]:
    result = []
    for entry in conn.execute(
        "SELECT e.id,e.effective_date,d.kind,d.total_minor FROM journal_entries e JOIN documents d ON d.id=e.document_id WHERE e.rowid>? AND e.state='posted'",
        (boundary,),
    ):
        # Account code/kind also stabilizes accounts created inside a rolled-back
        # simulation. Existing-account identity is covered by dependencies.
        lines = [
            dict(row)
            for row in conn.execute(
                "SELECT a.code,a.kind,l.debit_minor,l.credit_minor FROM journal_lines l JOIN accounts a ON a.id=l.account_id WHERE l.entry_id=? ORDER BY a.code,l.debit_minor,l.credit_minor",
                (entry["id"],),
            )
        ]
        result.append(
            {
                "date": entry["effective_date"],
                "kind": entry["kind"],
                "total_minor": entry["total_minor"],
                "lines": lines,
            }
        )
    result.extend(nonposting_effects(conn, nonposting_boundary))
    return sorted(result, key=_json)


def _rule(
    current: dict[str, Any] | None, financial: list[dict[str, Any]]
) -> tuple[dict[str, Any] | None, int]:
    amounts = {
        "document_total": sum(entry["total_minor"] for entry in financial),
        "debit_volume": sum(line["debit_minor"] for entry in financial for line in entry["lines"])
        + sum(entry.get("nonposting_exposure_minor", 0) for entry in financial),
    }
    if not current or not current["enabled"] or not financial:
        return None, amounts["document_total"]
    kinds = {entry["kind"] for entry in financial}
    matches = [
        rule
        for rule in current["rules"]
        if set(rule["kinds"]) & kinds
        and amounts[rule.get("amount_basis", "debit_volume")] >= rule["minimum_minor"]
    ]
    selected = max(matches, key=lambda rule: (rule["minimum_minor"], len(rule["steps"]))) if matches else None
    return selected, amounts[selected.get("amount_basis", "debit_volume")] if selected else amounts[
        "document_total"
    ]


def dependencies(conn: sqlite3.Connection) -> str:
    excluded = {
        "users",
        "sessions",
        "login_attempts",
        "audit_events",
        "idempotency_keys",
        "schema_versions",
        "sqlite_sequence",
        # Immutable inbound bytes have no financial effect. Exact referenced proof
        # is validated by requester/intent/hash in the command probe/execution.
        "adjustment_uploads",
        # User-owned reconciliation choices are nonfinancial. Commands bind
        # the exact draft revision; finalization revalidates source lines and
        # writes the ordinary reconciliation groups/claims (still dependencies).
        "bank_selection_drafts",
        "bank_selection_versions",
        "bank_selection_statements",
        "bank_selection_journals",
        "bank_selection_seals",
    }
    digest = hashlib.sha256()
    for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"):
        table = row[0]
        if table in excluded or table.startswith("approval_"):
            continue
        if not re.fullmatch(r"[a-z_][a-z_0-9]*", table):
            raise ac.ValidationError("Nama tabel dependency tidak valid.")
        digest.update(table.encode())
        for record in conn.execute('SELECT * FROM "' + table + '" ORDER BY rowid'):  # noqa: S608 — schema-derived trusted identifier, validated above.
            digest.update(_json(dict(record)).encode())
    return digest.hexdigest()


class _ProbeRollback(Exception):
    pass


def _probe(
    conn: sqlite3.Connection, command: dict[str, Any], runner: Callable[[], Any]
) -> tuple[Any, list[dict[str, Any]], dict[str, Any]]:
    result: Any = None
    review: dict[str, Any] = {}
    financial: list[dict[str, Any]] = []
    proof = _proof.set(Proof(id(conn), "probe"))
    try:
        try:
            with transaction(conn):
                boundary = int(
                    conn.execute("SELECT COALESCE(MAX(rowid),0) FROM journal_entries").fetchone()[0]
                )
                nonposting_boundary = nonposting_before(conn)
                result = runner()
                from .budgets import guard_commit as guard_budget

                guard_budget(conn, boundary)
                financial = effects(conn, boundary, nonposting_boundary)
                review = review_snapshot(conn, command, boundary)
                raise _ProbeRollback()
        except _ProbeRollback:
            pass
    finally:
        _proof.reset(proof)
    return result, financial, review


@dataclass(frozen=True)
class Submission:
    request_id: str | None
    result: Any = None


def submit(
    conn: sqlite3.Connection,
    actor: sqlite3.Row,
    command: dict[str, Any],
    key: str,
    runner: Callable[[], Any],
    successful: Callable[[Any], bool] = lambda result: True,
) -> Submission:
    require_role(actor)
    if not re.fullmatch(r"[a-zA-Z0-9_-]{16,100}", key):
        raise ac.ValidationError("Kunci permintaan approval tidak valid.")
    encoded, command_hash = _json(command), _hash(command)
    if len(encoded.encode()) > 65536:
        raise ac.ValidationError("Payload approval terlalu besar.")
    proof_token = None
    try:
        with transaction(conn):
            requester = identity(conn, actor["id"])
            prior = conn.execute(
                "SELECT * FROM approval_request_keys WHERE actor_id=? AND key=?", (actor["id"], key)
            ).fetchone()
            if prior:
                if prior["command_hash"] != command_hash:
                    raise ac.ValidationError(
                        "Intent approval telah dipakai dengan isi berbeda. Mulai form baru."
                    )
                return Submission(prior["request_id"])
            dependency = dependencies(conn)
            result, financial, review = _probe(conn, command, runner)
            if not successful(result):
                return Submission(None, result)
            current = policy(conn)
            selected, amount = _rule(current, financial)
            if not selected:
                proof_token = _proof.set(Proof(id(conn), "below_threshold", _hash(financial)))
                return Submission(None, runner())
            assert current
            request_id = uid()
            conn.execute(
                "INSERT INTO approval_requests VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                (
                    request_id,
                    actor["id"],
                    requester.digest,
                    current["id"],
                    encoded,
                    command_hash,
                    dependency,
                    _hash(financial),
                    amount,
                    _json(selected),
                    now(),
                ),
            )
            conn.execute("INSERT INTO approval_review_snapshots VALUES(?,?)", (request_id, _json(review)))
            conn.execute(
                "INSERT INTO approval_request_keys VALUES(?,?,?,?)",
                (actor["id"], key, command_hash, request_id),
            )
            audit(
                conn,
                actor["id"],
                "approval.requested",
                "approval_request",
                request_id,
                {
                    "policy_id": current["id"],
                    "amount_minor": amount,
                    "posting": False,
                    "command_hash": command_hash,
                },
            )
            return Submission(request_id)
    finally:
        if proof_token is not None:
            _proof.reset(proof_token)


def get_request(conn: sqlite3.Connection, request_id: str) -> dict[str, Any]:
    raw = conn.execute("SELECT * FROM approval_requests WHERE id=?", (request_id,)).fetchone()
    if not raw:
        raise ac.ValidationError("Permintaan approval tidak ditemukan pada perusahaan aktif.")
    result = dict(raw)
    result["command"] = json.loads(raw["command_json"])
    review = conn.execute(
        "SELECT payload_json FROM approval_review_snapshots WHERE request_id=?", (request_id,)
    ).fetchone()
    result["review"] = json.loads(review[0]) if review else None
    result["rule"] = json.loads(raw["rule_json"])
    decisions = [
        dict(row)
        for row in conn.execute(
            "SELECT * FROM approval_decisions WHERE request_id=? ORDER BY rowid", (request_id,)
        )
    ]
    result["decisions"] = decisions
    execution = conn.execute("SELECT * FROM approval_executions WHERE request_id=?", (request_id,)).fetchone()
    current = policy(conn)
    result["policy_current"] = bool(current and current["id"] == result["policy_id"])
    chosen: list[dict[str, Any]] = []
    used = {result["requester_id"]}
    for index, role in enumerate(result["rule"]["steps"]):
        valid = None
        for event in decisions:
            if event["decision"] != "approve" or event["step"] != index or event["actor_id"] in used:
                continue
            try:
                who = identity(conn, event["actor_id"])
            except AccessDenied:
                continue
            if who.role_id == role and who.can_approve and who.digest == event["authority_hash"]:
                valid = event
                break
        if not valid:
            break
        chosen.append(valid)
        used.add(valid["actor_id"])
    result["approved_steps"] = chosen
    result["next_step"] = len(chosen)
    result["execution"] = json.loads(execution["result_json"]) if execution else None
    result["status"] = (
        "executed"
        if execution
        else "cancelled"
        if any(d["decision"] == "cancel" for d in decisions)
        else "rejected"
        if any(d["decision"] == "reject" for d in decisions)
        else "stale_policy"
        if not result["policy_current"]
        else "approved"
        if len(chosen) == len(result["rule"]["steps"])
        else "pending"
    )
    return result


def decide(
    conn: sqlite3.Connection, actor: sqlite3.Row, request_id: str, data: dict[str, Any], key: str
) -> str:
    require_role(actor)
    if set(data) != {"decision", "reason", "expected_step"}:
        raise ac.ValidationError("Field keputusan approval tidak didukung.")
    payload = {"request_id": request_id, **data}
    with transaction(conn):
        if previous := ac.replay(conn, actor, "approval.decide", key, payload):
            return previous
        who = identity(conn, actor["id"])
        item = get_request(conn, request_id)
        decision = data["decision"]
        if item["status"] not in {"pending", "approved"} or str(data["expected_step"]) != str(
            item["next_step"]
        ):
            raise ac.ValidationError(
                "Status/tahap approval berubah. Muat ulang; permintaan terminal memerlukan form baru."
            )
        if decision == "cancel":
            if who.user_id != item["requester_id"]:
                raise AccessDenied("Hanya pemohon dapat membatalkan permintaannya.")
        elif decision in {"approve", "reject"}:
            if dependencies(conn) != item["dependency_hash"]:
                raise ac.ValidationError(
                    "Data sumber berubah sejak pengajuan; ajukan ulang sebelum keputusan baru."
                )
            if who.user_id == item["requester_id"] or not who.can_approve:
                raise AccessDenied(
                    "Pemohon tidak dapat menyetujui/menolak permintaan sendiri; izin approval wajib aktif."
                )
            if (
                item["status"] == "approved"
                or who.role_id != item["rule"]["steps"][item["next_step"]]
                or any(d["actor_id"] == who.user_id for d in item["approved_steps"])
            ):
                raise AccessDenied("Urutan peran/segregasi approver tidak sesuai.")
        else:
            raise ac.ValidationError("Keputusan harus approve, reject atau cancel.")
        reason = ac.text(data["reason"], "Catatan keputusan", 500)
        conn.execute(
            "INSERT INTO approval_decisions VALUES(?,?,?,?,?,?,?,?,?)",
            (
                uid(),
                request_id,
                item["next_step"],
                who.user_id,
                who.role_id,
                who.digest,
                decision,
                reason,
                now(),
            ),
        )
        audit(
            conn,
            who.user_id,
            "approval." + decision,
            "approval_request",
            request_id,
            {"step": item["next_step"], "role_id": who.role_id, "reason": reason},
        )
        ac.remember(conn, actor, "approval.decide", key, payload, request_id)
        return request_id


def execute(
    conn: sqlite3.Connection,
    actor: sqlite3.Row,
    request_id: str,
    runner: Callable[[dict[str, Any], str], Any],
    key: str,
) -> Any:
    require_role(actor)
    token = None
    try:
        with transaction(conn):
            item = get_request(conn, request_id)
            executor = identity(conn, actor["id"])
            if executor.user_id != item["requester_id"] and not executor.can_approve:
                raise AccessDenied("Hak mengeksekusi approval tidak tersedia.")
            requester = identity(conn, item["requester_id"])
            if requester.digest != item["requester_authority_hash"]:
                raise AccessDenied("Role/izin pemohon berubah; ajukan permintaan baru.")
            if item["execution"] is not None:
                return item["execution"]
            if item["status"] != "approved":
                raise ac.ValidationError("Seluruh level approval segar wajib tersedia sebelum posting.")
            if dependencies(conn) != item["dependency_hash"]:
                raise ac.ValidationError(
                    "Data pembukuan/master/kebijakan berubah sejak pengajuan; ajukan ulang agar approver menilai nilai terbaru."
                )
            # Interpreter is supplied by the trusted gateway, never a dotted
            # function path or callback selected by a client payload.
            token = _proof.set(
                Proof(id(conn), "execute", item["effects_hash"], item["id"], item["policy_id"])
            )
            result = runner(item["command"], item["requester_id"])
            conn.execute(
                "INSERT INTO approval_executions VALUES(?,?,?,?)",
                (request_id, executor.user_id, _json(result), now()),
            )
            audit(
                conn,
                executor.user_id,
                "approval.executed",
                "approval_request",
                request_id,
                {
                    "requester_id": item["requester_id"],
                    "command_hash": item["command_hash"],
                    "execution_key": key,
                },
            )
            return result
    finally:
        if token is not None:
            _proof.reset(token)


def guard_commit(
    conn: sqlite3.Connection, boundary: int, nonposting_boundary: tuple[int, int] | None = None
) -> None:
    current = policy(conn)
    if not current or not current["enabled"]:
        return
    financial = effects(conn, boundary, nonposting_boundary)
    selected, _ = _rule(current, financial)
    if not financial:
        return
    proof = _proof.get()
    if proof and proof.connection_id == id(conn) and proof.mode == "probe":
        return
    if proof and proof.connection_id == id(conn) and proof.effects_hash == _hash(financial):
        if proof.mode == "below_threshold" and not selected:
            return
        if proof.mode == "execute" and selected and proof.policy_id == current["id"]:
            item = get_request(conn, proof.request_id)
            # The execution row is already recorded in this same transaction;
            # decisions and identity still revalidate through the locked gateway.
            if (
                item["status"] == "executed"
                and item["command_hash"] == _hash(item["command"])
                and item["next_step"] == len(item["rule"]["steps"])
                and identity(conn, item["requester_id"]).digest == item["requester_authority_hash"]
            ):
                return
    if selected:
        raise ac.ValidationError(
            "Posting memerlukan approval perusahaan; gunakan pengajuan immutable melalui gateway. Tidak ada jurnal parsial disimpan."
        )


@dataclass(frozen=True)
class Gateway:
    connection_id: int
    run: Callable[[dict[str, Any], str], dict[str, Any]]


_gateway: ContextVar[Gateway | None] = ContextVar("approval_gateway", default=None)
_interpreting: ContextVar[frozenset[int]] = ContextVar("approval_interpreting", default=frozenset())


@contextmanager
def gateway_scope(
    conn: sqlite3.Connection, runner: Callable[[dict[str, Any], str], dict[str, Any]]
) -> Iterator[None]:
    token = _gateway.set(Gateway(id(conn), runner))
    try:
        yield
    finally:
        _gateway.reset(token)


@contextmanager
def interpreting(conn: sqlite3.Connection) -> Iterator[None]:
    token = _interpreting.set(_interpreting.get() | {id(conn)})
    try:
        yield
    finally:
        _interpreting.reset(token)


def is_interpreting(conn: sqlite3.Connection) -> bool:
    return id(conn) in _interpreting.get()


def gateway_runner(conn: sqlite3.Connection) -> Callable[[dict[str, Any], str], dict[str, Any]]:
    gateway = _gateway.get()
    if not gateway or gateway.connection_id != id(conn):
        raise AccessDenied("Gateway eksekusi approval tepercaya belum tersedia.")
    return gateway.run


WEB_PREFIXES = (
    "/expense-imports",
    "/documents",
    "/trade",
    "/inventory",
    "/warehouses",
    "/assets",
    "/bank",
    "/claims",
    "/commissions",
    "/providers",
    "/settings/periods",
    "/contracts",
    "/contract-stages",
    "/goods-contracts",
    "/goods-stages",
    "/goods-executions",
    "/billing-groups",
)


def web_eligible(path: str) -> bool:
    return any(path == prefix or path.startswith(prefix + "/") for prefix in WEB_PREFIXES)


def may_view(conn: sqlite3.Connection, actor: sqlite3.Row, item: dict[str, Any]) -> bool:
    who = identity(conn, actor["id"])
    return (
        who.user_id == item["requester_id"]
        or who.base_role == "owner"
        or who.can_approve
        and who.role_id in item["rule"]["steps"]
    )


FIELD_LABELS = {
    "date": "Tanggal",
    "due_date": "Jatuh tempo",
    "description": "Keterangan",
    "reason": "Alasan",
    "amount": "Nominal",
    "account_id": "Akun",
    "bank_account_id": "Rekening kas / bank",
    "contact_id": "Kontak",
    "product_id": "Produk/jasa",
    "warehouse_id": "Gudang",
    "upload_id": "Bukti lampiran immutable",
    "invoice_id": "Invoice sumber",
    "advance_id": "Uang muka sumber",
    "quantity": "Kuantitas",
    "actual_quantity": "Jumlah aktual",
    "unit_name": "Satuan",
    "price": "Harga satuan",
    "discount": "Diskon",
    "tax_rate": "Tarif pajak",
    "kind": "Jenis dokumen",
    "side": "Sisi",
    "as_of": "Tanggal pelaksanaan",
    "max_runs": "Batas kejadian",
    "shipping": "Ongkos kirim",
    "withholding": "Pajak dipotong",
    "proceeds": "Hasil pelepasan",
    "cost": "Harga perolehan",
    "salvage": "Nilai residu",
    "note": "Catatan",
}


def review_snapshot(conn: sqlite3.Connection, command: dict[str, Any], boundary: int) -> dict[str, Any]:
    """Human review is captured BEFORE probe rollback, never rebuilt from new masters."""
    fields = command.get("fields") or command.get("data") or {}
    values = []
    for name, raw in fields.items():
        if name in {"key", "csrf", "csrfmiddlewaretoken", "form_key"} or re.search(
            r"password|secret|token", name, re.I
        ):
            continue
        bare = name.removeprefix("line_")
        rendered = []
        for value in raw if isinstance(raw, list) else [raw]:
            display = str(value)
            row = None
            if bare == "upload_id" and value:
                from .adjustment_uploads import read

                proof, _ = read(conn, value)
                display = (
                    proof["filename"]
                    + " · SHA256 "
                    + proof["content_sha256"]
                    + " · "
                    + str(proof["byte_length"])
                    + " byte"
                )
            elif bare in {"account_id", "bank_account_id"}:
                row = conn.execute("SELECT code,name FROM accounts WHERE id=?", (value,)).fetchone()
            elif bare == "contact_id":
                row = conn.execute("SELECT code,name FROM contacts WHERE id=?", (value,)).fetchone()
            elif bare == "product_id":
                row = conn.execute("SELECT sku code,name FROM products WHERE id=?", (value,)).fetchone()
            elif bare == "warehouse_id":
                row = conn.execute(
                    "SELECT code,name FROM inventory_warehouses WHERE id=?", (value,)
                ).fetchone()
            elif bare in {"invoice_id", "advance_id"}:
                row = conn.execute(
                    "SELECT number code,description name FROM trade_documents WHERE id=?", (value,)
                ).fetchone()
            if row:
                display = row["code"] + " · " + row["name"]
            elif bare in {
                "amount",
                "price",
                "discount",
                "shipping",
                "withholding",
                "proceeds",
                "cost",
                "salvage",
            } and re.fullmatch(r"\d+(\.\d{1,2})?", display):
                display = ac.amount_display(ac.money(display, positive=False))
            elif bare == "tax_rate":
                display += "%"
            elif bare == "kind":
                display = {
                    "expense": "Biaya",
                    "invoice": "Tagihan",
                    "manual": "Jurnal",
                    "payment": "Pembayaran",
                    "quote": "Penawaran",
                    "order": "Pemesanan",
                    "delivery": "Pengiriman",
                }.get(display, display)
            elif bare == "side":
                display = {"sale": "Penjualan", "purchase": "Pembelian"}.get(display, display)
            rendered.append(display)
        values.append(
            {"label": FIELD_LABELS.get(bare, bare.replace("_", " ").capitalize()), "values": rendered}
        )
    journals = []
    for row in conn.execute(
        "SELECT e.id,e.effective_date,d.number,d.description,d.total_minor FROM journal_entries e JOIN documents d ON d.id=e.document_id WHERE e.rowid>? AND e.state='posted' ORDER BY e.rowid",
        (boundary,),
    ):
        lines = [
            dict(line)
            for line in conn.execute(
                "SELECT a.code,a.name,l.debit_minor,l.credit_minor FROM journal_lines l JOIN accounts a ON a.id=l.account_id WHERE l.entry_id=? ORDER BY a.code,l.debit_minor,l.credit_minor",
                (row["id"],),
            )
        ]
        journals.append(
            {
                "date": row["effective_date"],
                "preview_number": row["number"],
                "description": row["description"],
                "total_minor": row["total_minor"],
                "lines": lines,
            }
        )
    review = {
        "policy": "immutable_human_review_from_probe",
        "company_name": conn.execute("SELECT name FROM company WHERE id=1").fetchone()[0],
        "fields": values,
        "journals": journals,
    }
    if str(command.get("path", "")).startswith(("/goods-stages/", "/goods-executions/")):
        from .goods_review import snapshot as goods_snapshot

        if goods := goods_snapshot(conn, str(command["path"]), fields):
            review["goods"] = goods
    if str(command.get("path", "")).startswith("/goods-contracts/") and str(command.get("path", "")).endswith(
        ("/amend", "/lifecycle")
    ):
        keys = fields.get("key", [])
        if isinstance(keys, list) and len(keys) == 1:
            record = conn.execute(
                "SELECT action,result_id FROM idempotency_keys WHERE key=? AND action IN('goods.amend','goods.agreement.transition')",
                (keys[0],),
            ).fetchone()
            if record:
                table = "goods_amendments" if record["action"] == "goods.amend" else "goods_agreement_events"
                event = conn.execute(
                    "SELECT snapshot_json,reason,effective_date FROM " + table + " WHERE id=?",  # noqa: S608 — fixed two-table allowlist
                    (record["result_id"],),
                ).fetchone()  # noqa: S608 — fixed two-table allowlist
                if event:
                    review["goods_lifecycle"] = {
                        **json.loads(event["snapshot_json"]),
                        "date": event["effective_date"],
                        "reason": event["reason"],
                        "action": record["action"],
                    }
    if command.get("path") == "/inventory/counts/new":
        from .stocktakes import get as get_stocktake

        keys = fields.get("key", [])
        if isinstance(keys, list) and len(keys) == 1:
            result = conn.execute(
                "SELECT result_id FROM idempotency_keys WHERE key=? AND action='inventory.stocktake'",
                (keys[0],),
            ).fetchone()
            if result:
                item = get_stocktake(conn, result[0])
                review["stocktake"] = {
                    "number": item["number"],
                    "date": item["effective_date"],
                    "warehouse": item["metadata"]["warehouse_name"],
                    "lines": [
                        {
                            "sku": line["product"]["sku"],
                            "name": line["product"]["name"],
                            "unit": line["product"]["unit"],
                            "recorded_quantity_milli": line["recorded_quantity_milli"],
                            "actual_quantity_milli": line["actual_quantity_milli"],
                            "delta_milli": line["delta_milli"],
                            "value_delta_minor": line["value_delta_minor"],
                            "input_quantity": line["input_quantity"],
                            "input_unit": line["input_unit"],
                        }
                        for line in item["lines"]
                    ],
                }
    return review
