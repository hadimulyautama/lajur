"""Deterministic fake-only provider adapters. No HTTP client, credentials, or live activation."""

from __future__ import annotations

import json
import sqlite3
from typing import Any

from . import accounting as ac
from . import banking
from .db import audit, now, transaction, uid
from .security import AccessDenied, require_role

PROVIDERS = {
    "payment_connect": "Payment Connect — simulasi",
    "gateway": "Payment Gateway — simulasi",
    "e_meterai": "E-meterai — SIMULASI TIDAK SAH",
}
SIMULATION_LABEL = "SIMULASI DATA SINTETIS — BELUM TERVERIFIKASI LIVE"
STAMP_LABEL = "SIMULASI TIDAK SAH"


def _allowed(data: dict[str, Any], keys: set[str]) -> None:
    if set(data) - keys:
        raise ac.ValidationError(
            "Field tidak didukung. Kredensial, endpoint dan aktivasi live tidak diterima adapter simulasi."
        )
    if data.get("mode", "synthetic") != "synthetic":
        raise ac.ValidationError("Hanya mode synthetic; aktivasi live dinonaktifkan.")


def _flag(value: Any) -> bool:
    if value in (True, 1, "1", "true", "on"):
        return True
    if value in (False, 0, "0", "false", "off", "", None):
        return False
    raise ac.ValidationError("Nilai pilihan harus aktif/nonaktif.")


def _provider(conn: sqlite3.Connection, name: str, *, enabled: bool = True) -> sqlite3.Row:
    if name not in PROVIDERS:
        raise ac.ValidationError("Adapter provider tidak dikenal.")
    row = conn.execute("SELECT * FROM provider_settings WHERE provider=?", (name,)).fetchone()
    if not row or (enabled and not row["simulation_enabled"]):
        raise ac.ValidationError("Adapter simulasi ini dinonaktifkan.")
    if row["live_enabled"] or row["mode"] != "synthetic":
        raise ac.ValidationError("Konfigurasi provider melanggar batas synthetic-only.")
    return row


def settings(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    return [
        dict(row) | {"name": PROVIDERS[row["provider"]], "label": SIMULATION_LABEL}
        for row in conn.execute("SELECT * FROM provider_settings ORDER BY provider")
    ]


def configure_provider(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor, "admin")
    _allowed(data, {"provider", "enabled", "mode"})
    name = str(data.get("provider", ""))
    with transaction(conn):
        if result := ac.replay(conn, actor, "provider.configure", key, data):
            return result
        current = _provider(conn, name, enabled=False)
        enabled = _flag(data.get("enabled"))
        revision = current["revision"] + 1
        conn.execute(
            "UPDATE provider_settings SET simulation_enabled=?,revision=?,updated_at=? WHERE provider=?",
            (int(enabled), revision, now(), name),
        )
        conn.execute(
            "INSERT INTO provider_setting_versions VALUES(?,?,?,?,?,?)",
            (uid(), name, revision, int(enabled), actor["id"], now()),
        )
        audit(
            conn,
            actor["id"],
            "provider.simulation.configured",
            "provider",
            name,
            {"simulation_enabled": enabled, "live_enabled": False, "revision": revision},
        )
        ac.remember(conn, actor, "provider.configure", key, data, name)
        return name


def _source(data: dict[str, Any]) -> str:
    source = ac.text(data.get("source_id") or uid(), "ID kasus sintetis", 80)
    return source if source.startswith("SIM-") else "SIM-" + source


def _source_replay(
    conn: sqlite3.Connection, provider: str, kind: str, source: str, data: dict[str, Any]
) -> str | None:
    previous = conn.execute(
        "SELECT * FROM provider_requests WHERE provider=? AND kind=? AND source_id=?",
        (provider, kind, source),
    ).fetchone()
    if previous:
        if previous["request_hash"] != ac.canonical(data):
            raise ac.ValidationError("ID kasus sintetis sudah dipakai dengan payload berbeda.")
        return str(previous["event_id"])
    return None


def _event(
    conn: sqlite3.Connection,
    actor: sqlite3.Row,
    provider: str,
    kind: str,
    source: str,
    effective: str,
    status: str,
    amount: int,
    fee: int,
    reference: str,
    payload: dict[str, Any],
    data: dict[str, Any],
    trade_id: str | None = None,
    document_id: str | None = None,
) -> str:
    identity = uid()
    payload = {
        **payload,
        "label": STAMP_LABEL if kind == "stamp" else SIMULATION_LABEL,
        "legal_effect": False,
        "mode": "synthetic",
    }
    conn.execute(
        "INSERT INTO provider_events VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,'synthetic',?,?)",
        (
            identity,
            provider,
            kind,
            source,
            effective,
            status,
            amount,
            fee,
            amount - fee,
            reference,
            trade_id,
            document_id,
            json.dumps(payload, sort_keys=True),
            actor["id"],
            now(),
        ),
    )
    conn.execute(
        "INSERT INTO provider_requests VALUES(?,?,?,?,?)",
        (provider, kind, source, ac.canonical(data), identity),
    )
    audit(
        conn,
        actor["id"],
        "provider.simulated." + kind,
        "provider_event",
        identity,
        {
            "provider": provider,
            "kind": kind,
            "source_id": source,
            "amount_minor": amount,
            "mode": "synthetic",
            "legal_effect": False,
        },
    )
    return identity


def simulate_payment(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor)
    _allowed(
        data, {"provider", "date", "amount", "status", "reference", "source_id", "trade_document_id", "mode"}
    )
    name = str(data.get("provider", "gateway"))
    if name == "e_meterai":
        raise ac.ValidationError("Adapter e-meterai hanya untuk preview simulasi tidak sah.")
    with transaction(conn):
        if result := ac.replay(conn, actor, "provider.payment", key, data):
            return result
        _provider(conn, name)
        source = _source(data)
        previous = _source_replay(conn, name, "payment", source, data)
        if previous:
            ac.remember(conn, actor, "provider.payment", key, data, previous)
            return previous
        effective = ac.iso_date(data.get("date"))
        amount = ac.money(data.get("amount"))
        status = str(data.get("status", "pending"))
        if status not in {"pending", "paid", "failed"}:
            raise ac.ValidationError("Status awal simulasi harus pending, paid, atau failed.")
        trade_id = data.get("trade_document_id") or None
        if (
            trade_id
            and not conn.execute(
                "SELECT 1 FROM trade_documents WHERE id=? AND kind='invoice' AND side='sale' AND status='posted'",
                (trade_id,),
            ).fetchone()
        ):
            raise ac.ValidationError("Tagihan penjualan aktif tidak ditemukan pada perusahaan ini.")
        identity = _event(
            conn,
            actor,
            name,
            "payment",
            source,
            effective,
            status,
            amount,
            0,
            ac.text(data.get("reference", ""), "Referensi simulasi", 500, False),
            {"invoice_settled": False},
            data,
            trade_id,
        )
        ac.remember(conn, actor, "provider.payment", key, data, identity)
        return identity


def status_at(conn: sqlite3.Connection, event_id: str, as_of: str | None = None) -> str:
    end = ac.iso_date(as_of) if as_of else "9999-12-31"
    row = conn.execute("SELECT * FROM provider_events WHERE id=?", (event_id,)).fetchone()
    if not row:
        raise ac.ValidationError("Event simulasi tidak ditemukan.")
    if row["effective_date"] > end:
        return "not_yet_effective"
    result = row["initial_status"]
    transition = conn.execute(
        "SELECT next_status FROM provider_transitions WHERE event_id=? AND effective_date<=? ORDER BY effective_date DESC,rowid DESC LIMIT 1",
        (event_id, end),
    ).fetchone()
    if transition:
        result = transition["next_status"]
    settlement = conn.execute(
        "SELECT s.*,e.effective_date FROM provider_settlement_allocations a JOIN provider_settlements s ON s.event_id=a.settlement_event_id JOIN provider_events e ON e.id=s.event_id WHERE a.payment_event_id=? AND e.effective_date<=?",
        (event_id, end),
    ).fetchone()
    if settlement:
        reversal = conn.execute(
            "SELECT 1 FROM provider_settlement_reversals WHERE settlement_event_id=? AND effective_date<=?",
            (settlement["event_id"], end),
        ).fetchone()
        return "settlement_reversed" if reversal else "settled"
    if (
        row["kind"] == "settlement"
        and conn.execute(
            "SELECT 1 FROM provider_settlement_reversals WHERE settlement_event_id=? AND effective_date<=?",
            (event_id, end),
        ).fetchone()
    ):
        return "reversed"
    return str(result)


def transition_payment(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor)
    _allowed(data, {"event_id", "date", "status", "description", "mode"})
    with transaction(conn):
        if result := ac.replay(conn, actor, "provider.transition", key, data):
            return result
        event_id = str(data.get("event_id", ""))
        event = conn.execute(
            "SELECT * FROM provider_events WHERE id=? AND kind='payment'", (event_id,)
        ).fetchone()
        if not event:
            raise ac.ValidationError("Kasus pembayaran sintetis tidak ditemukan.")
        _provider(conn, event["provider"])
        current = status_at(conn, event_id)
        target = str(data.get("status", ""))
        if current != "pending" or target not in {"paid", "failed", "cancelled"}:
            raise ac.ValidationError(
                "Transisi hanya dari pending ke paid/failed/cancelled; tidak ada aktivitas provider nyata."
            )
        effective = ac.iso_date(data.get("date"))
        latest = (
            conn.execute(
                "SELECT MAX(effective_date) FROM provider_transitions WHERE event_id=?", (event_id,)
            ).fetchone()[0]
            or event["effective_date"]
        )
        if effective < latest:
            raise ac.ValidationError("Transisi tidak boleh mendahului event terakhir.")
        conn.execute(
            "INSERT INTO provider_transitions VALUES(?,?,?,?,?,?,?,?)",
            (
                uid(),
                event_id,
                current,
                target,
                effective,
                ac.text(data.get("description") or "Transisi simulasi", "Keterangan", 500),
                actor["id"],
                now(),
            ),
        )
        audit(
            conn,
            actor["id"],
            "provider.simulated.transition",
            "provider_event",
            event_id,
            {"previous": current, "next": target, "date": effective, "mode": "synthetic"},
        )
        ac.remember(conn, actor, "provider.transition", key, data, event_id)
        return event_id


def _mock_account(conn: sqlite3.Connection, role: str, code: str, name: str, kind: str) -> str:
    row = conn.execute("SELECT id FROM accounts WHERE system_role=?", (role,)).fetchone()
    if row:
        return ac.account(conn, row["id"], kind)["id"]
    candidate = code
    index = 1
    while conn.execute("SELECT 1 FROM accounts WHERE code=?", (candidate,)).fetchone():
        index += 1
        candidate = code + "-SIM-" + str(index)
    identity = uid()
    conn.execute(
        "INSERT INTO accounts(id,code,name,kind,system_role,created_at) VALUES(?,?,?,?,?,?)",
        (identity, candidate, name, kind, role, now()),
    )
    return identity


def simulate_settlement(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor)
    _allowed(
        data,
        {
            "event_id",
            "event_ids",
            "date",
            "fee",
            "post_mock",
            "bank_account_id",
            "source_id",
            "reference",
            "mode",
        },
    )
    post_mock = _flag(data.get("post_mock"))
    if post_mock:
        require_role(actor, "admin")
    with transaction(conn):
        if result := ac.replay(conn, actor, "provider.settlement", key, data):
            return result
        event_ids = data.get("event_ids") or [str(data.get("event_id", ""))]
        if (
            not isinstance(event_ids, list)
            or not 1 <= len(event_ids) <= 100
            or any(not isinstance(x, str) for x in event_ids)
            or len(set(event_ids)) != len(event_ids)
        ):
            raise ac.ValidationError("Pilih 1–100 kasus pembayaran sintetis unik.")
        payments = [
            conn.execute(
                "SELECT * FROM provider_events WHERE id=? AND kind='payment'", (identity,)
            ).fetchone()
            for identity in event_ids
        ]
        if any(x is None for x in payments):
            raise ac.ValidationError("Kasus pembayaran tidak ditemukan pada perusahaan ini.")
        name = payments[0]["provider"]
        _provider(conn, name)
        if any(x["provider"] != name for x in payments):
            raise ac.ValidationError("Settlement harus menggunakan satu adapter yang sama.")
        source = _source(data)
        previous = _source_replay(conn, name, "settlement", source, data)
        if previous:
            ac.remember(conn, actor, "provider.settlement", key, data, previous)
            return previous
        effective = ac.iso_date(data.get("date"))
        for payment in payments:
            if status_at(conn, payment["id"]) != "paid":
                raise ac.ValidationError(
                    "Hanya kasus paid yang belum dialokasikan dapat disimulasikan settlement-nya."
                )
            latest = (
                conn.execute(
                    "SELECT MAX(effective_date) FROM provider_transitions WHERE event_id=?", (payment["id"],)
                ).fetchone()[0]
                or payment["effective_date"]
            )
            if effective < latest:
                raise ac.ValidationError("Settlement tidak boleh mendahului pembayaran/transisi.")
        gross = sum(x["amount_minor"] for x in payments)
        fee = ac.money(data.get("fee", "0"), positive=False)
        if gross > ac.MAX_MINOR or fee >= gross:
            raise ac.ValidationError("Fee harus di bawah nilai settlement dan nominal tidak melampaui batas.")
        ledger = None
        bank_id = None
        if post_mock:
            require_role(actor, "admin")
            bank_id = banking._bank(
                conn, str(data.get("bank_account_id") or ac.system_account(conn, "bank"))
            )["id"]
            suspense = _mock_account(
                conn,
                "provider_mock_suspense",
                "2385",
                "Dana Simulasi Provider Belum Dialokasikan",
                "liability",
            )
            description = "SIMULASI settlement provider — tidak melunasi tagihan"
            ledger = ac.create_document(conn, actor, "manual", effective, description, gross)
            lines = [(bank_id, gross - fee, 0, description), (suspense, 0, gross, description)]
            if fee:
                lines.append(
                    (
                        _mock_account(
                            conn, "provider_mock_fee", "6160", "Beban Simulasi Provider", "expense"
                        ),
                        fee,
                        0,
                        description,
                    )
                )
            ac.post(conn, ledger, lines)
        identity = _event(
            conn,
            actor,
            name,
            "settlement",
            source,
            effective,
            "settled",
            gross,
            fee,
            ac.text(data.get("reference", ""), "Referensi simulasi", 500, False),
            {"post_mock": post_mock, "invoice_settled": False, "payment_event_ids": event_ids},
            data,
        )
        conn.execute(
            "INSERT INTO provider_settlements VALUES(?,?,?,?)", (identity, ledger, bank_id, int(post_mock))
        )
        for payment in payments:
            conn.execute(
                "INSERT INTO provider_settlement_allocations VALUES(?,?,?)",
                (payment["id"], identity, payment["amount_minor"]),
            )
        ac.remember(conn, actor, "provider.settlement", key, data, identity)
        return identity


def reverse_settlement(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor)
    _allowed(data, {"event_id", "date", "reason", "source_id", "mode"})
    with transaction(conn):
        if result := ac.replay(conn, actor, "provider.reverse", key, data):
            return result
        original = conn.execute(
            "SELECT e.*,s.ledger_document_id,s.post_mock FROM provider_events e JOIN provider_settlements s ON s.event_id=e.id WHERE e.id=?",
            (data.get("event_id"),),
        ).fetchone()
        if not original:
            raise ac.ValidationError("Settlement simulasi aktif tidak ditemukan.")
        if original["post_mock"]:
            require_role(actor, "admin")
        source = _source(data)
        previous = _source_replay(conn, original["provider"], "settlement_reversal", source, data)
        if previous:
            ac.remember(conn, actor, "provider.reverse", key, data, previous)
            return previous
        if status_at(conn, original["id"]) != "settled":
            raise ac.ValidationError("Settlement simulasi aktif tidak ditemukan.")
        _provider(conn, original["provider"])
        effective = ac.iso_date(data.get("date"))
        if effective < original["effective_date"]:
            raise ac.ValidationError("Pembalik sebelum tanggal settlement.")
        reason = ac.text(data.get("reason", ""), "Alasan pembalik", 500)
        ledger = None
        if original["post_mock"]:
            require_role(actor, "admin")
            if conn.execute(
                "SELECT 1 FROM bank_reconciliation_claims c JOIN journal_lines l ON c.target_kind='journal' AND c.target_id=l.id JOIN journal_entries e ON e.id=l.entry_id WHERE e.document_id=?",
                (original["ledger_document_id"],),
            ).fetchone():
                raise ac.ValidationError("Batalkan rekonsiliasi bank terlebih dahulu.")
            ledger = ac.create_document(
                conn,
                actor,
                "reversal",
                effective,
                "Pembalik SIMULASI provider: " + reason,
                original["amount_minor"],
            )
            entry = conn.execute(
                "SELECT id FROM journal_entries WHERE document_id=?", (original["ledger_document_id"],)
            ).fetchone()
            lines = conn.execute("SELECT * FROM journal_lines WHERE entry_id=?", (entry["id"],)).fetchall()
            ac.post(
                conn,
                ledger,
                [(x["account_id"], x["credit_minor"], x["debit_minor"], reason) for x in lines],
                entry["id"],
            )
            conn.execute(
                "INSERT INTO document_links VALUES(?,?,'provider_mock_reversal',?)",
                (ledger, original["ledger_document_id"], original["amount_minor"]),
            )
        identity = _event(
            conn,
            actor,
            original["provider"],
            "settlement_reversal",
            source,
            effective,
            "reversed",
            original["amount_minor"],
            original["fee_minor"],
            reason,
            {"source_settlement_id": original["id"], "post_mock": bool(original["post_mock"])},
            data,
        )
        conn.execute(
            "INSERT INTO provider_settlement_reversals VALUES(?,?,?,?)",
            (original["id"], identity, ledger, effective),
        )
        if ledger:
            conn.execute(
                "UPDATE documents SET status='void',reversed_by=? WHERE id=?",
                (ledger, original["ledger_document_id"]),
            )
        ac.remember(conn, actor, "provider.reverse", key, data, identity)
        return identity


def simulate_stamp(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor)
    _allowed(data, {"document_id", "trade_document_id", "date", "reference", "source_id", "mode"})
    with transaction(conn):
        if result := ac.replay(conn, actor, "provider.stamp", key, data):
            return result
        _provider(conn, "e_meterai")
        source = _source(data)
        previous = _source_replay(conn, "e_meterai", "stamp", source, data)
        if previous:
            ac.remember(conn, actor, "provider.stamp", key, data, previous)
            return previous
        doc_id = data.get("document_id") or None
        trade_id = data.get("trade_document_id") or None
        if bool(doc_id) == bool(trade_id):
            raise ac.ValidationError("Pilih tepat satu dokumen lokal untuk preview simulasi.")
        document = (
            conn.execute("SELECT number FROM documents WHERE id=?", (doc_id,)).fetchone()
            if doc_id
            else conn.execute("SELECT number FROM trade_documents WHERE id=?", (trade_id,)).fetchone()
        )
        if not document:
            raise ac.ValidationError("Dokumen tidak ditemukan pada perusahaan ini.")
        identity = _event(
            conn,
            actor,
            "e_meterai",
            "stamp",
            source,
            ac.iso_date(data.get("date")),
            "simulated_not_legal",
            0,
            0,
            ac.text(data.get("reference", ""), "Referensi", 500, False),
            {
                "watermark": STAMP_LABEL,
                "document_number": document["number"],
                "issued_legally": False,
                "cryptographic_seal": False,
            },
            data,
            trade_id,
            doc_id,
        )
        ac.remember(conn, actor, "provider.stamp", key, data, identity)
        return identity


def get_event(conn: sqlite3.Connection, event_id: str, as_of: str | None = None) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM provider_events WHERE id=?", (event_id,)).fetchone()
    if not row:
        raise ac.ValidationError("Event simulasi tidak ditemukan pada perusahaan ini.")
    item = dict(row)
    item["payload"] = json.loads(row["payload_json"])
    item["status"] = status_at(conn, event_id, as_of)
    item["label"] = STAMP_LABEL if row["kind"] == "stamp" else SIMULATION_LABEL
    item["live_verified"] = False
    item["transitions"] = [
        dict(x)
        for x in conn.execute(
            "SELECT * FROM provider_transitions WHERE event_id=? ORDER BY effective_date,rowid", (event_id,)
        )
    ]
    settlement = conn.execute("SELECT * FROM provider_settlements WHERE event_id=?", (event_id,)).fetchone()
    item["settlement"] = dict(settlement) if settlement else None
    item["reversal"] = (
        dict(x)
        if (
            x := conn.execute(
                "SELECT * FROM provider_settlement_reversals WHERE settlement_event_id=?", (event_id,)
            ).fetchone()
        )
        else None
    )
    return item


def list_events(
    conn: sqlite3.Connection, provider: str | None = None, start: str | None = None, end: str | None = None
) -> list[dict[str, Any]]:
    if provider is not None and provider not in PROVIDERS:
        raise ac.ValidationError("Provider tidak dikenal.")
    start = ac.iso_date(start) if start else "0001-01-01"
    end = ac.iso_date(end) if end else "9999-12-31"
    if start > end:
        raise ac.ValidationError("Rentang tanggal tidak valid.")
    return [
        get_event(conn, x[0], end)
        for x in conn.execute(
            "SELECT id FROM provider_events WHERE (? IS NULL OR provider=?) AND effective_date BETWEEN ? AND ? ORDER BY effective_date,rowid",
            (provider, provider, start, end),
        )
    ]


def stamp_preview(
    conn: sqlite3.Connection, actor: sqlite3.Row, event_id: str
) -> tuple[dict[str, str], bytes]:
    if not actor or not actor["active"]:
        raise AccessDenied("Autentikasi aktif diperlukan.")
    event = get_event(conn, event_id)
    if event["kind"] != "stamp":
        raise ac.ValidationError("Kasus ini bukan preview e-meterai simulasi.")
    text = f"{STAMP_LABEL}\n\nBUKAN E-METERAI RESMI. TIDAK MEMILIKI AKIBAT HUKUM.\nTidak ada tanda tangan/segel kriptografis atau penerbitan provider.\nKasus sintetis: {event['source_id']}\nDokumen lokal: {event['payload']['document_number']}\nTanggal simulasi: {event['effective_date']}\n"
    return {
        "filename": "SIMULASI-TIDAK-SAH.txt",
        "content_type": "text/plain; charset=utf-8",
        "content_disposition": 'attachment; filename="SIMULASI-TIDAK-SAH.txt"',
    }, text.encode()
