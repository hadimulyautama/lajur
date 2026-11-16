"""Local API authentication, scope intersection and fixed financial projections."""

from __future__ import annotations

import hashlib
import re
import secrets
from dataclasses import dataclass
from datetime import timedelta
from typing import Any
from uuid import UUID

from django.conf import settings
from django.db import transaction
from django.db.models import F
from django.utils import timezone

from lajur import accounting as ac
from lajur import trade
from lajur.db import transaction as ledger_transaction

from .api_models import ApiGrant
from .models import AuditEvent, Company, Membership

SCOPES = {
    "accounts.read": ("masters", False),
    "contacts.read": ("masters", False),
    "products.read": ("masters", False),
    "journals.read": ("accounting", False),
    "reports.read": ("reports", False),
    "sales.read": ("sales", False),
    "sales.write": ("sales", True),
    "purchase.read": ("purchase", False),
    "purchase.write": ("purchase", True),
}
SELECTORS = {
    "company_id",
    "tenant_id",
    "company",
    "database",
    "storage_key",
    "db_path",
    "api_key",
    "access_token",
    "token",
}


class ApiError(Exception):
    def __init__(self, message: str, status: int = 400):
        self.message, self.status = message, status
        super().__init__(message)


def money(value: int) -> str:
    sign = "-" if value < 0 else ""
    return f"{sign}{abs(value) // 100}.{abs(value) % 100:02}"


def quantity(value: int) -> str:
    return f"{value // 1000}.{value % 1000:03}"


def _fresh(actor_id, company_id):
    member = (
        Membership.objects.select_related("role", "company", "user")
        .filter(
            user_id=actor_id,
            user__is_active=True,
            company_id=company_id,
            active=True,
            company__active=True,
            role__company_id=F("company_id"),
        )
        .first()
    )
    if not member:
        raise ApiError("Membership perusahaan tidak aktif.", 403)
    return member


def permits(member, scope: str) -> bool:
    module, write = SCOPES[scope]
    allowed = member.role.permissions.get("write" if write else "read", [])
    return (module in allowed or "*" in allowed) and (
        not write or member.role.base_role in {"owner", "accountant"}
    )


@dataclass
class ApiContext:
    member: Any
    grant: Any = None

    def require(self, scope: str) -> None:
        # Refresh before every action, including after waiting for a domain lock.
        self.member = _fresh(self.member.user_id, self.member.company_id)
        if self.grant is not None:
            self.grant = ApiGrant.objects.filter(
                pk=self.grant.pk,
                actor_id=self.member.user_id,
                company_id=self.member.company_id,
                revoked_at__isnull=True,
                expires_at__gt=timezone.now(),
            ).first()
            if self.grant is None:
                raise ApiError("Grant telah dicabut atau kedaluwarsa.", 403)
        if not permits(self.member, scope) or (self.grant is not None and scope not in self.grant.scopes):
            raise ApiError("Scope atau peran saat ini tidak mengizinkan tindakan ini.", 403)


def authenticate_api(request) -> ApiContext:
    authorization = request.headers.get("Authorization")
    if authorization is not None:
        if not settings.LAJUR_API_GRANTS_ENABLED:
            raise ApiError("Bearer grant lokal belum diaktifkan.", 403)
        if not re.fullmatch(r"Bearer lajur_v1_[A-Za-z0-9_-]{40,100}", authorization):
            raise ApiError("Bearer credential tidak valid.", 401)
        token = authorization.removeprefix("Bearer ")
        grant = ApiGrant.objects.filter(secret_hash=hashlib.sha256(token.encode()).hexdigest()).first()
        if not grant or grant.revoked_at or grant.expires_at <= timezone.now():
            raise ApiError("Bearer credential tidak valid atau kedaluwarsa.", 401)
        return ApiContext(_fresh(grant.actor_id, grant.company_id), grant)
    if not request.user.is_authenticated:
        raise ApiError("Autentikasi diperlukan.", 401)
    selected = getattr(request, "company_membership", None)
    if not selected:
        raise ApiError("Pilih perusahaan aktif pada sesi.", 403)
    return ApiContext(_fresh(request.user.pk, selected.company_id))


def _owner(user, company_id):
    member = _fresh(user.pk, company_id)
    allowed = member.role.permissions.get("write", [])
    if member.role.base_role != "owner" or ("configuration" not in allowed and "*" not in allowed):
        raise ApiError("Pemilik aktif dengan izin konfigurasi diperlukan.", 403)
    return member


def issue_grant(user, company_id, label: str, scopes: list[str], hours: int, acknowledgement: str, key: str):
    if not settings.LAJUR_API_GRANTS_ENABLED:
        raise ApiError("Penerbitan bearer grant dinonaktifkan pada konfigurasi lokal.", 403)
    if acknowledgement != "LOCAL_SCOPED_ACCESS" or type(hours) is not int or not 1 <= hours <= 720:
        raise ApiError("Persetujuan tindakan dan masa berlaku 1–720 jam wajib.")
    if (
        not isinstance(scopes, list)
        or not scopes
        or len(scopes) != len(set(scopes))
        or any(scope not in SCOPES for scope in scopes)
    ):
        raise ApiError("Scope wajib dipilih dari kontrak API lokal.")
    if not re.fullmatch(r"[A-Za-z0-9_-]{16,100}", key):
        raise ApiError("Kunci tindakan penerbitan tidak valid.")
    label = ac.text(label, "Label grant", 100)
    with transaction.atomic():
        company = Company.objects.select_for_update().get(pk=company_id)
        member = _owner(user, company.pk)
        if any(not permits(member, scope) for scope in scopes):
            raise ApiError("Scope melebihi hak pemilik saat ini.", 403)
        if ApiGrant.objects.filter(company=company, actor=user, request_key=key).exists():
            raise ApiError(
                "Tindakan ini sudah menerbitkan grant; secret tidak dapat ditampilkan ulang. Cabut grant jika perlu.",
                409,
            )
        token = "lajur_v1_" + secrets.token_urlsafe(40)
        grant = ApiGrant.objects.create(
            company=company,
            actor=user,
            request_key=key,
            label=label,
            secret_hash=hashlib.sha256(token.encode()).hexdigest(),
            prefix=token[:16],
            scopes=sorted(scopes),
            expires_at=timezone.now() + timedelta(hours=hours),
        )
        AuditEvent.objects.create(
            actor=user,
            company=company,
            action="native.api.grant.issued",
            payload={
                "grant_id": str(grant.pk),
                "scopes": sorted(scopes),
                "expires_at": grant.expires_at.isoformat(),
            },
        )
        return grant, token


def revoke_grant(user, company_id, grant_id):
    with transaction.atomic():
        Company.objects.select_for_update().get(pk=company_id)
        _owner(user, company_id)
        grant = (
            ApiGrant.objects.select_for_update()
            .filter(pk=grant_id, company_id=company_id, actor=user)
            .first()
        )
        if not grant:
            raise ApiError("Grant tidak ditemukan.", 404)
        if not grant.revoked_at:
            grant.revoked_at = timezone.now()
            grant.save(update_fields=["revoked_at"])
            AuditEvent.objects.create(
                actor=user,
                company_id=company_id,
                action="native.api.grant.revoked",
                payload={"grant_id": str(grant.pk)},
            )


def reject_selectors(data, depth=0):
    if depth > 20:
        raise ApiError("Payload terlalu bertingkat.")
    if isinstance(data, dict):
        if SELECTORS.intersection(data):
            raise ApiError("Selector perusahaan, path dan credential pada payload/query ditolak.")
        for value in data.values():
            reject_selectors(value, depth + 1)
    elif isinstance(data, list):
        for value in data:
            reject_selectors(value, depth + 1)


def pagination(params):
    try:
        limit = int(params.get("limit", "50"))
        if not 1 <= limit <= 100:
            raise ValueError
        cursor = str(UUID(params["cursor"])) if params.get("cursor") else ""
    except (ValueError, TypeError, AttributeError):
        raise ApiError("Limit wajib 1–100; cursor wajib UUID yang valid.") from None
    return limit, cursor


def master_read(conn, resource: str, identity: str | None, params):
    queries = {
        "accounts": "SELECT id,code,name,kind,system_role FROM accounts",
        "contacts": "SELECT id,code,name,kind,email,address FROM contacts",
        "products": "SELECT id,sku,name,unit,price_minor,revenue_account_id FROM products",
    }
    query = queries[resource]
    if identity:
        row = conn.execute(query + " WHERE id=?", (identity,)).fetchone()
        if not row:
            raise ApiError("Data tidak ditemukan.", 404)
        rows, more, cursor = [dict(row)], False, None
    else:
        limit, after = pagination(params)
        records = conn.execute(query + " WHERE id>? ORDER BY id LIMIT ?", (after, limit + 1)).fetchall()
        more = len(records) > limit
        rows = [dict(row) for row in records[:limit]]
        cursor = rows[-1]["id"] if more else None
    for row in rows:
        if resource == "products":
            row["price"] = money(row.pop("price_minor"))
    return (
        {"data": rows[0] if identity else rows, "pagination": {"next_cursor": cursor, "has_more": more}}
        if not identity
        else {"data": rows[0]}
    )


def invoice_projection(document):
    result = {
        field: document[field]
        for field in [
            "id",
            "number",
            "side",
            "kind",
            "effective_date",
            "due_date",
            "contact_id",
            "description",
            "status",
        ]
    }
    for field in ["subtotal_minor", "tax_minor", "shipping_minor", "withholding_minor", "total_minor"]:
        result[field.removesuffix("_minor")] = money(document[field])
    if "lines" in document:
        result["lines"] = [
            {
                "id": line["id"],
                "product_id": line["product_id"],
                "quantity": quantity(line["quantity_milli"]),
                "price": money(line["unit_price_minor"]),
                "total": money(line["net_minor"] + line["tax_minor"]),
            }
            for line in document["lines"]
        ]
    return result


def invoice_read(conn, side, identity, params):
    if identity:
        row = conn.execute(
            "SELECT id FROM trade_documents WHERE id=? AND side=? AND kind='invoice'", (identity, side)
        ).fetchone()
        if not row:
            raise ApiError("Tagihan tidak ditemukan.", 404)
        return {"data": invoice_projection(trade.get_document(conn, identity))}
    limit, after = pagination(params)
    rows = conn.execute(
        "SELECT * FROM trade_documents WHERE side=? AND kind='invoice' AND id>? ORDER BY id LIMIT ?",
        (side, after, limit + 1),
    ).fetchall()
    data = [invoice_projection(dict(row)) for row in rows[:limit]]
    more = len(rows) > limit
    return {"data": data, "pagination": {"next_cursor": data[-1]["id"] if more else None, "has_more": more}}


def _validate_decimals(data):
    for field in ["shipping", "withholding", "amount", "quantity", "price", "discount", "tax_rate"]:
        if field in data and not isinstance(data[field], str):
            raise ApiError("Nilai uang/kuantitas wajib string desimal, bukan angka JSON.")


def trade_write(context, conn, side: str, kind: str, data, key: str):
    # Same lock order as native UI/role administration. Refresh membership and
    # grant AFTER waiting, and hold authority stable through the ledger commit.
    module = "purchase" if side == "purchase" else "sales"
    with transaction.atomic():
        Company.objects.select_for_update().get(pk=context.member.company_id)
        context.require(module + ".write")
        return _trade_write_locked(context, conn, side, kind, data, key)


def _trade_write_locked(context, conn, side: str, kind: str, data, key: str):
    if not re.fullmatch(r"[A-Za-z0-9_-]{16,100}", key):
        raise ApiError("Header Idempotency-Key wajib 16–100 karakter aman.")
    reject_selectors(data)
    allowed = (
        {"date", "contact_id", "description", "due_date", "warehouse_id", "shipping", "withholding", "lines"}
        if kind == "invoices"
        else {"date", "contact_id", "description", "allocations"}
    )
    if not isinstance(data, dict) or set(data) - allowed:
        raise ApiError("Payload mengandung field yang tidak didukung kontrak lokal.")
    required = (
        {"date", "contact_id", "description", "lines"}
        if kind == "invoices"
        else {"date", "contact_id", "allocations"}
    )
    if not required.issubset(data) or any(
        not isinstance(value, str) for field, value in data.items() if field not in {"lines", "allocations"}
    ):
        raise ApiError("Field wajib hilang atau scalar JSON bukan string.")
    data = dict(data)
    for field in ["contact_id", "warehouse_id"]:
        if field in data:
            try:
                data[field] = str(UUID(data[field]))
            except (ValueError, TypeError, AttributeError):
                raise ApiError("Relasi wajib UUID yang valid.") from None
    _validate_decimals(data)
    lines = data.get("lines" if kind == "invoices" else "allocations")
    if not isinstance(lines, list) or not 1 <= len(lines) <= 50:
        raise ApiError("Payload memerlukan 1–50 baris.")
    line_fields = (
        {"product_id", "quantity", "price", "discount", "tax_rate", "tax_id", "account_id"}
        if kind == "invoices"
        else {"invoice_id", "amount"}
    )
    prepared = []
    required_line = {"product_id", "quantity", "price"} if kind == "invoices" else {"invoice_id", "amount"}
    for line in lines:
        if (
            not isinstance(line, dict)
            or set(line) - line_fields
            or not required_line.issubset(line)
            or any(not isinstance(value, str) for value in line.values())
        ):
            raise ApiError("Field baris tidak didukung, wajib hilang, atau bukan string.")
        line = dict(line)
        for field in ["product_id", "invoice_id", "account_id", "tax_id"]:
            if line.get(field):
                try:
                    line[field] = str(UUID(line[field]))
                except (ValueError, TypeError, AttributeError):
                    raise ApiError("Relasi baris wajib UUID yang valid.") from None
        _validate_decimals(line)
        prepared.append(line)
    data["lines" if kind == "invoices" else "allocations"] = prepared
    module = "purchase" if side == "purchase" else "sales"
    context.require(module + ".write")
    with ledger_transaction(conn):
        actor = context.member.user
        conn.execute(
            "INSERT INTO users(id,email,name,password_hash,role,active,created_at) VALUES(?,?,?,'django-auth-only',?,1,?) ON CONFLICT(id) DO UPDATE SET email=excluded.email,name=excluded.name,role=excluded.role,active=1",
            (
                str(actor.pk),
                actor.email,
                actor.name,
                context.member.role.base_role,
                actor.date_joined.isoformat(),
            ),
        )
        local_actor = conn.execute("SELECT * FROM users WHERE id=?", (str(actor.pk),)).fetchone()
        payload = {**data, "side": side}
        domain_key = "api-" + kind + "-" + hashlib.sha256(key.encode()).hexdigest()
        identity = (trade.create_invoice if kind == "invoices" else trade.create_payment)(
            conn, local_actor, payload, domain_key
        )
        document = trade.get_document(conn, identity)
        if kind == "invoices":
            return {"data": invoice_projection(document)}
        return {
            "data": {
                "id": identity,
                "side": side,
                "kind": "payment",
                "total": money(document["total_minor"]),
                "status": document["status"],
            }
        }
