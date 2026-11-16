"""Company-scoped billing previews. No subscription, financial posting or access grants."""

from __future__ import annotations

import calendar
import json
import re
import sqlite3
from datetime import date, timedelta
from typing import Any

from . import accounting as ac
from .db import audit, now, transaction, uid
from .security import AccessDenied, require_role

LABEL = "SIMULASI TIDAK SAH — SANDBOX BILLING LOKAL"
POLICY = "Flat per bulan kalender, tanpa prorata/pajak; bukan tagihan Kledo atau langganan SaaS nyata."


def _tenant(conn: sqlite3.Connection) -> str:
    try:
        row = conn.execute("SELECT value FROM tenant_metadata WHERE key='company_id'").fetchone()
    except sqlite3.OperationalError:
        raise AccessDenied("Konteks perusahaan terikat diperlukan.") from None
    if not row or not row[0]:
        raise AccessDenied("Konteks perusahaan terikat diperlukan.")
    return str(row[0])


def _read(actor: sqlite3.Row | None) -> None:
    if not actor or not actor["active"] or actor["role"] not in {"owner", "accountant", "viewer"}:
        raise AccessDenied("Autentikasi aktif diperlukan.")


def _shape(data: Any, fields: set[str]) -> None:
    if not isinstance(data, dict) or set(data) - fields:
        raise ac.ValidationError(
            "Field sandbox tidak didukung; perusahaan, credential, hak akses dan aktivasi live tidak dapat dipilih."
        )


def _month(value: Any) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}", value):
        raise ac.ValidationError("Periode harus YYYY-MM.")
    ac.iso_date(value + "-01")
    return value


def _integer(value: Any, label: str, minimum: int, maximum: int) -> int:
    raw = str(value)
    if type(value) is bool or not re.fullmatch(r"[0-9]{1,2}", raw) or not minimum <= int(raw) <= maximum:
        raise ac.ValidationError(label + " di luar batas sandbox.")
    return int(raw)


def _flag(value: Any) -> bool:
    if type(value) is bool:
        return value
    if value is not None and not isinstance(value, str):
        raise ac.ValidationError("Pilihan pratinjau lokal harus aktif/nonaktif.")
    if value in {"1", "on", "true"}:
        return True
    if value in {"0", "off", "false", "", None}:
        return False
    raise ac.ValidationError("Pilihan pratinjau lokal harus aktif/nonaktif.")


def _money(value: Any) -> int:
    if not isinstance(value, str):
        raise ac.ValidationError("Nominal sandbox harus teks desimal tepat, tanpa float.")
    return ac.money(value, positive=False)


def config(conn: sqlite3.Connection, actor: sqlite3.Row) -> dict[str, Any]:
    _read(actor)
    company = _tenant(conn)
    row = conn.execute(
        "SELECT v.* FROM billing_sandbox_settings s JOIN billing_sandbox_versions v ON v.id=s.version_id WHERE s.id=1"
    ).fetchone()
    value = (
        dict(row)
        if row
        else {
            "id": None,
            "revision": 0,
            "plan_label": "Sandbox Lokal",
            "monthly_minor": 0,
            "currency": "IDR",
            "billing_day": 1,
            "due_days": 0,
            "start_month": date.today().isoformat()[:7],
            "preview_enabled": 0,
        }
    )
    return value | {
        "company_id": company,
        "live_enabled": False,
        "subscription_active": False,
        "paid": False,
        "label": LABEL,
        "policy": POLICY,
        "feature_grants": False,
    }


def configure_plan(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor, "admin")
    _shape(
        data,
        {
            "revision",
            "plan_label",
            "monthly_amount",
            "currency",
            "billing_day",
            "due_days",
            "start_month",
            "preview_enabled",
        },
    )
    with transaction(conn):
        if prior := ac.replay(conn, actor, "billing_sandbox.configure", key, data):
            return prior
        current = config(conn, actor)
        if str(data.get("revision", "")) != str(current["revision"]):
            raise ac.ValidationError("Konfigurasi sandbox telah berubah. Muat ulang form.")
        if data.get("currency", "IDR") != "IDR":
            raise ac.ValidationError("Sandbox hanya mendukung IDR tanpa FX.")
        values = (
            uid(),
            current["revision"] + 1,
            ac.text(data.get("plan_label", ""), "Nama sandbox", 100),
            _money(data.get("monthly_amount", "0.00")),
            "IDR",
            _integer(data.get("billing_day", "1"), "Tanggal pratinjau", 1, 28),
            _integer(data.get("due_days", "0"), "Hari jatuh tempo simulasi", 0, 60),
            _month(data.get("start_month")),
            int(_flag(data.get("preview_enabled"))),
            actor["id"],
            now(),
        )
        conn.execute("INSERT INTO billing_sandbox_versions VALUES(?,?,?,?,?,?,?,?,?,?,?)", values)
        conn.execute(
            "INSERT INTO billing_sandbox_settings VALUES(1,?,?) ON CONFLICT(id) DO UPDATE SET version_id=excluded.version_id,revision=excluded.revision",
            (values[0], values[1]),
        )
        audit(
            conn,
            actor["id"],
            "billing_sandbox.configured",
            "billing_sandbox_version",
            str(values[0]),
            {
                "revision": values[1],
                "monthly_minor": values[3],
                "external_charge": False,
                "feature_grants": False,
            },
        )
        ac.remember(conn, actor, "billing_sandbox.configure", key, data, str(values[0]))
        return str(values[0])


def create_preview(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor, "admin")
    _shape(data, {"month", "description"})
    with transaction(conn):
        if prior := ac.replay(conn, actor, "billing_sandbox.preview", key, data):
            return prior
        settings = config(conn, actor)
        if not settings["id"] or not settings["preview_enabled"]:
            raise ac.ValidationError(
                "Konfigurasi pratinjau lokal belum diaktifkan; langganan/live tetap tidak aktif."
            )
        month = _month(data.get("month"))
        if month < settings["start_month"]:
            raise ac.ValidationError("Periode mendahului awal sandbox yang dikonfigurasi.")
        first = date.fromisoformat(month + "-01")
        last = first.replace(day=calendar.monthrange(first.year, first.month)[1])
        invoice_date = first.replace(day=settings["billing_day"])
        try:
            due = invoice_date + timedelta(days=settings["due_days"])
        except OverflowError:
            raise ac.ValidationError("Tanggal jatuh tempo melampaui batas kalender.") from None
        description = ac.text(
            data.get("description") or "Pratinjau biaya bulanan lokal — bukan tagihan nyata",
            "Keterangan",
            500,
        )
        request_hash = ac.canonical(
            {"config_version_id": settings["id"], "month": month, "description": description}
        )
        existing = conn.execute(
            "SELECT * FROM billing_sandbox_previews WHERE period_month=? AND config_version_id=?",
            (month, settings["id"]),
        ).fetchone()
        if existing:
            if existing["request_sha256"] != request_hash:
                raise ac.ValidationError(
                    "Periode/versi sandbox sudah dipakai dengan keterangan berbeda; preview lama immutable."
                )
            identity = str(existing["id"])
        else:
            identity = uid()
            number = "SIM-BILL-" + month.replace("-", "") + "-R" + str(settings["revision"])
            conn.execute(
                "INSERT INTO billing_sandbox_previews VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    identity,
                    number,
                    settings["id"],
                    month,
                    first.isoformat(),
                    last.isoformat(),
                    invoice_date.isoformat(),
                    due.isoformat(),
                    description,
                    settings["monthly_minor"],
                    request_hash,
                    actor["id"],
                    now(),
                ),
            )
            audit(
                conn,
                actor["id"],
                "billing_sandbox.previewed",
                "billing_sandbox_preview",
                identity,
                {
                    "period": month,
                    "total_minor": settings["monthly_minor"],
                    "external_charge": False,
                    "journal_posted": False,
                    "label": LABEL,
                },
            )
        ac.remember(conn, actor, "billing_sandbox.preview", key, data, identity)
        return identity


def get_preview(
    conn: sqlite3.Connection, actor: sqlite3.Row, identity: str, as_of: str | None = None
) -> dict[str, Any]:
    _read(actor)
    company = _tenant(conn)
    row = conn.execute(
        "SELECT p.*,v.revision config_revision,v.plan_label,v.monthly_minor configured_monthly_minor,v.currency,v.billing_day,v.due_days,v.start_month FROM billing_sandbox_previews p JOIN billing_sandbox_versions v ON v.id=p.config_version_id WHERE p.id=?",
        (identity,),
    ).fetchone()
    if not row:
        raise ac.ValidationError("Preview sandbox tidak ditemukan pada perusahaan ini.")
    result = dict(row)
    end = ac.iso_date(as_of) if as_of else "9999-12-31"
    payments = [
        dict(x)
        for x in conn.execute(
            "SELECT p.*,r.effective_date reversal_date,r.reason reversal_reason FROM billing_sandbox_payments p LEFT JOIN billing_sandbox_payment_reversals r ON r.payment_id=p.id WHERE p.preview_id=? ORDER BY p.effective_date,p.rowid",
            (identity,),
        )
    ]
    active = [
        p
        for p in payments
        if p["effective_date"] <= end and (not p["reversal_date"] or p["reversal_date"] > end)
    ]
    paid = sum(p["amount_minor"] for p in active)
    void = conn.execute("SELECT * FROM billing_sandbox_voids WHERE preview_id=?", (identity,)).fetchone()
    effective = result["invoice_date"] <= end
    voided = bool(void and void["effective_date"] <= end)
    status = (
        "simulation_not_effective"
        if not effective
        else "simulation_void"
        if voided
        else "simulation_zero_not_chargeable"
        if not result["total_minor"]
        else "simulation_paid"
        if paid == result["total_minor"]
        else "simulation_partial"
        if paid
        else "simulation_unpaid"
    )
    result.update(
        {
            "company_id": company,
            "status": status,
            "paid_minor": paid,
            "open_minor": result["total_minor"] - paid if effective and not voided else 0,
            "paid": False,
            "simulated_paid": status == "simulation_paid",
            "pay_date": max((p["effective_date"] for p in active), default=None),
            "payments": payments,
            "void": dict(void) if void else None,
            "as_of": end,
            "label": LABEL,
            "policy": POLICY,
            "external_charge": False,
            "subscription_active": False,
            "feature_grants": False,
            "journal_posted": False,
        }
    )
    return result


def _effective(conn: sqlite3.Connection, preview: dict[str, Any], value: Any) -> str:
    effective = ac.iso_date(value)
    latest = max(
        [
            preview["invoice_date"],
            *[p["effective_date"] for p in preview["payments"]],
            *[p["reversal_date"] for p in preview["payments"] if p["reversal_date"]],
        ]
    )
    if effective < latest:
        raise ac.ValidationError(
            "Tanggal simulasi tidak boleh mendahului histori preview/pembayaran/pembalik."
        )
    if preview["status"] in {"simulation_void", "simulation_not_effective"}:
        raise ac.ValidationError("Preview tidak aktif untuk tindakan simulasi.")
    return effective


def simulate_payment(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor, "admin")
    _shape(data, {"preview_id", "date", "amount", "description"})
    with transaction(conn):
        if prior := ac.replay(conn, actor, "billing_sandbox.payment", key, data):
            return prior
        preview = get_preview(conn, actor, str(data.get("preview_id", "")))
        effective = _effective(conn, preview, data.get("date"))
        amount = _money(data.get("amount"))
        if not amount or amount > preview["open_minor"]:
            raise ac.ValidationError(
                "Nominal pembayaran simulasi harus positif dan tidak melebihi sisa; preview nol tidak ditagih."
            )
        description = ac.text(
            data.get("description") or "Pembayaran SIMULASI, tidak ada uang dipindahkan", "Keterangan", 500
        )
        identity = uid()
        conn.execute(
            "INSERT INTO billing_sandbox_payments VALUES(?,?,?,?,?,?,?)",
            (identity, preview["id"], effective, amount, description, actor["id"], now()),
        )
        audit(
            conn,
            actor["id"],
            "billing_sandbox.payment_simulated",
            "billing_sandbox_preview",
            preview["id"],
            {
                "payment_id": identity,
                "amount_minor": amount,
                "external_charge": False,
                "journal_posted": False,
            },
        )
        ac.remember(conn, actor, "billing_sandbox.payment", key, data, identity)
        return identity


def reverse_payment(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor, "admin")
    _shape(data, {"preview_id", "payment_id", "date", "reason"})
    with transaction(conn):
        if prior := ac.replay(conn, actor, "billing_sandbox.reverse", key, data):
            return prior
        preview = get_preview(conn, actor, str(data.get("preview_id", "")))
        payment = next(
            (p for p in preview["payments"] if p["id"] == data.get("payment_id") and not p["reversal_date"]),
            None,
        )
        if not payment:
            raise ac.ValidationError("Pembayaran simulasi aktif tidak ditemukan pada preview ini.")
        effective = _effective(conn, preview, data.get("date"))
        reason = ac.text(data.get("reason", ""), "Alasan pembalik simulasi", 500)
        conn.execute(
            "INSERT INTO billing_sandbox_payment_reversals VALUES(?,?,?,?,?,?)",
            (payment["id"], preview["id"], effective, reason, actor["id"], now()),
        )
        audit(
            conn,
            actor["id"],
            "billing_sandbox.payment_reversed",
            "billing_sandbox_preview",
            preview["id"],
            {"payment_id": payment["id"], "external_charge": False},
        )
        ac.remember(conn, actor, "billing_sandbox.reverse", key, data, payment["id"])
        return str(payment["id"])


def void_preview(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor, "admin")
    _shape(data, {"preview_id", "date", "reason"})
    with transaction(conn):
        if prior := ac.replay(conn, actor, "billing_sandbox.void", key, data):
            return prior
        preview = get_preview(conn, actor, str(data.get("preview_id", "")))
        effective = _effective(conn, preview, data.get("date"))
        if preview["paid_minor"]:
            raise ac.ValidationError("Balikkan semua pembayaran simulasi sebelum membatalkan preview.")
        reason = ac.text(data.get("reason", ""), "Alasan pembatalan simulasi", 500)
        conn.execute(
            "INSERT INTO billing_sandbox_voids VALUES(?,?,?,?,?)",
            (preview["id"], effective, reason, actor["id"], now()),
        )
        audit(
            conn,
            actor["id"],
            "billing_sandbox.preview_voided",
            "billing_sandbox_preview",
            preview["id"],
            {"external_charge": False, "reason": reason},
        )
        ac.remember(conn, actor, "billing_sandbox.void", key, data, preview["id"])
        return str(preview["id"])


def list_previews(
    conn: sqlite3.Connection, actor: sqlite3.Row, as_of: str | None = None
) -> list[dict[str, Any]]:
    _read(actor)
    _tenant(conn)
    return [
        get_preview(conn, actor, x[0], as_of)
        for x in conn.execute("SELECT id FROM billing_sandbox_previews ORDER BY period_month DESC,rowid DESC")
    ]


def versions(conn: sqlite3.Connection, actor: sqlite3.Row) -> list[dict[str, Any]]:
    _read(actor)
    _tenant(conn)
    return [dict(x) for x in conn.execute("SELECT * FROM billing_sandbox_versions ORDER BY revision")]


def download_preview(
    conn: sqlite3.Connection, actor: sqlite3.Row, identity: str
) -> tuple[dict[str, str], bytes]:
    preview = get_preview(conn, actor, identity)
    content = (
        LABEL
        + "\nBUKAN TAGIHAN KLEDO / LANGGANAN / FAKTUR PAJAK / BUKTI BAYAR.\n"
        + POLICY
        + "\n\n"
        + json.dumps(
            {
                k: preview[k]
                for k in [
                    "number",
                    "invoice_date",
                    "description",
                    "period_start",
                    "period_end",
                    "due_date",
                    "total_minor",
                    "paid_minor",
                    "open_minor",
                    "pay_date",
                    "status",
                    "paid",
                    "simulated_paid",
                    "plan_label",
                    "config_revision",
                    "external_charge",
                    "subscription_active",
                    "feature_grants",
                    "journal_posted",
                ]
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    filename = preview["number"] + "-SIMULASI-TIDAK-SAH.txt"
    return {
        "filename": filename,
        "content_type": "text/plain; charset=utf-8",
        "content_disposition": 'attachment; filename="' + filename + '"',
    }, content.encode()
