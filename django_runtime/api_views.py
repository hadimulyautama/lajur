"""Bounded JSON API. Session writes use native CSRF; bearer never falls back."""

from __future__ import annotations

import json
import re
import secrets
import sqlite3
from contextlib import closing

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.http import HttpResponseForbidden, JsonResponse
from django.middleware.csrf import CsrfViewMiddleware
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

from lajur import accounting as ac
from lajur.security import AccessDenied

from . import api_service as service
from .api_models import ApiGrant
from .models import AuditEvent
from .store import open_ledger
from .views import _native


def _error(message, status):
    return JsonResponse({"error": {"message": message, "status": status}, "api_version": "v1"}, status=status)


def _csrf_target(request):
    return None


def _uuid(value):
    from uuid import UUID

    try:
        return str(UUID(value))
    except (ValueError, TypeError, AttributeError):
        raise service.ApiError("ID wajib UUID yang valid.") from None


def _json(request):
    if request.content_type != "application/json" or len(request.body) > 65536:
        raise service.ApiError(
            "Payload wajib application/json maksimal 64 KiB.", 413 if len(request.body) > 65536 else 415
        )
    try:

        def unique_pairs(pairs):
            data = {}
            for name, value in pairs:
                if name in data:
                    raise ValueError("duplicate")
                data[name] = value
            return data

        data = json.loads(
            request.body,
            object_pairs_hook=unique_pairs,
            parse_constant=lambda value: (_ for _ in ()).throw(ValueError("constant")),
        )
        # JSON escapes can decode to lone surrogates, while numeric exponents
        # can overflow despite parse_constant. Reject both before any ledger work.
        json.dumps(data, ensure_ascii=False, allow_nan=False).encode("utf-8")
    except (UnicodeError, ValueError, RecursionError):
        raise service.ApiError("JSON tidak valid atau mengandung kunci duplikat.") from None
    if not isinstance(data, dict):
        raise service.ApiError("Payload JSON wajib object.")
    return data


@csrf_exempt
@require_http_methods(["GET", "POST"])
def api_dispatch(request, resource=""):
    context = None
    try:
        if any(len(values) != 1 for _, values in request.GET.lists()):
            raise service.ApiError("Parameter berulang ditolak.")
        params = dict(request.GET.items())
        service.reject_selectors(params)
        context = service.authenticate_api(request)
        if request.method == "POST" and context.grant is None:
            failure = CsrfViewMiddleware(lambda req: None).process_view(request, _csrf_target, (), {})
            if failure is not None:
                return _error("Token native CSRF tidak valid.", 403)
        if resource == "openapi.json" and request.method == "GET":
            return JsonResponse(openapi_document())
        master = re.fullmatch(r"(accounts|contacts|products)(?:/([^/]+))?", resource)
        invoice = re.fullmatch(r"trade/(sale|purchase)/(invoices|payments)(?:/([^/]+))?", resource)
        if request.method == "GET" and master:
            name, identity = master.groups()
            context.require(name + ".read")
            if set(params) - {"limit", "cursor"}:
                raise service.ApiError("Parameter tidak didukung.")
            with closing(open_ledger(context.member.company)) as conn:
                result = service.master_read(conn, name, _uuid(identity) if identity else None, params)
        elif request.method == "GET" and resource == "journals":
            context.require("journals.read")
            if set(params) - {"limit", "cursor"}:
                raise service.ApiError("Parameter tidak didukung.")
            limit, cursor = service.pagination(params)
            with closing(open_ledger(context.member.company)) as conn:
                rows = conn.execute(
                    "SELECT id,document_id,effective_date,description,reversal_of FROM journal_entries WHERE state='posted' AND id>? ORDER BY id LIMIT ?",
                    (cursor, limit + 1),
                ).fetchall()
                data = []
                for row in rows[:limit]:
                    entry = dict(row)
                    entry["lines"] = [
                        {
                            "account_id": line["account_id"],
                            "debit": service.money(line["debit_minor"]),
                            "credit": service.money(line["credit_minor"]),
                            "description": line["description"],
                        }
                        for line in conn.execute(
                            "SELECT account_id,debit_minor,credit_minor,description FROM journal_lines WHERE entry_id=? ORDER BY id",
                            (row["id"],),
                        )
                    ]
                    data.append(entry)
                more = len(rows) > limit
                result = {
                    "data": data,
                    "pagination": {"next_cursor": data[-1]["id"] if more else None, "has_more": more},
                }
        elif request.method == "GET" and resource == "reports/trial-balance":
            context.require("reports.read")
            if (
                set(params) - {"start", "end", "limit", "cursor"}
                or not params.get("start")
                or not params.get("end")
            ):
                raise service.ApiError("Laporan memerlukan start/end ISO; hanya limit/cursor opsional.")
            limit, cursor = service.pagination(params)
            with closing(open_ledger(context.member.company)) as conn:
                rows = sorted(
                    ac.trial_balance(conn, params["start"], params["end"]), key=lambda row: row["id"]
                )
                page = [row for row in rows if row["id"] > cursor][: limit + 1]
                data = [
                    {
                        **{field: row[field] for field in ["id", "code", "name", "kind"]},
                        **{
                            field: service.money(row[field])
                            for field in ["opening", "debit", "credit", "closing"]
                        },
                    }
                    for row in page[:limit]
                ]
                result = {
                    "data": data,
                    "period": {"start": params["start"], "end": params["end"]},
                    "totals": {
                        field: service.money(sum(row[field] for row in rows))
                        for field in ["debit", "credit", "closing"]
                    },
                    "pagination": {
                        "next_cursor": data[-1]["id"] if len(page) > limit else None,
                        "has_more": len(page) > limit,
                    },
                }
        elif invoice:
            side, kind, identity = invoice.groups()
            module = "purchase" if side == "purchase" else "sales"
            if request.method == "GET" and kind == "invoices":
                context.require(module + ".read")
                if set(params) - {"limit", "cursor"}:
                    raise service.ApiError("Parameter tidak didukung.")
                with closing(open_ledger(context.member.company)) as conn:
                    result = service.invoice_read(conn, side, _uuid(identity) if identity else None, params)
            elif request.method == "POST" and not identity:
                if params:
                    raise service.ApiError("POST tidak menerima parameter query.")
                data = _json(request)
                context.require(module + ".write")
                with closing(open_ledger(context.member.company)) as conn:
                    result = service.trade_write(
                        context, conn, side, kind, data, request.headers.get("Idempotency-Key", "")
                    )
            else:
                raise service.ApiError("Metode/resource tidak tersedia pada kontrak lokal.", 405)
        else:
            raise service.ApiError("Endpoint tidak tersedia pada kontrak API lokal.", 404)
        AuditEvent.objects.create(
            actor=context.member.user,
            company=context.member.company,
            action="native.api.write" if request.method == "POST" else "native.api.read",
            payload={
                "resource": resource,
                "authentication": "bearer" if context.grant else "session",
                "grant_id": str(context.grant.pk) if context.grant else None,
            },
        )
        return JsonResponse({"api_version": "v1", **result}, status=201 if request.method == "POST" else 200)
    except service.ApiError as error:
        return _error(error.message, error.status)
    except (ac.ValidationError, ValidationError) as error:
        return _error("; ".join(error.messages) if isinstance(error, ValidationError) else str(error), 422)
    except (IntegrityError, sqlite3.IntegrityError):
        return _error("Relasi data perusahaan tidak valid; perubahan dibatalkan.", 422)
    except AccessDenied:
        return _error("Akses data perusahaan tidak valid.", 403)


@require_http_methods(["GET", "POST"])
def api_settings(request):
    member = getattr(request, "company_membership", None)
    if not request.user.is_authenticated or not member:
        return HttpResponseForbidden("Pilih perusahaan aktif.")
    try:
        service._owner(request.user, member.company_id)
    except service.ApiError as failure:
        return HttpResponseForbidden(failure.message)
    token, error, status = None, "", 200
    try:
        service.reject_selectors(dict(request.GET.items()))
        service.reject_selectors(dict(request.POST.items()))
        if request.method == "POST":
            if set(request.POST) - {
                "action",
                "label",
                "scopes",
                "hours",
                "acknowledgement",
                "key",
                "grant_id",
                "csrfmiddlewaretoken",
            } or any(len(values) != 1 and name != "scopes" for name, values in request.POST.lists()):
                raise service.ApiError("Field tindakan grant tidak valid atau berulang.")
            if request.POST.get("action") == "issue":
                grant, token = service.issue_grant(
                    request.user,
                    member.company_id,
                    request.POST.get("label", ""),
                    request.POST.getlist("scopes"),
                    int(request.POST.get("hours", "0")),
                    request.POST.get("acknowledgement", ""),
                    request.POST.get("key", ""),
                )
            elif request.POST.get("action") == "revoke":
                service.revoke_grant(request.user, member.company_id, _uuid(request.POST.get("grant_id", "")))
            else:
                raise service.ApiError("Tindakan grant tidak dikenal.")
    except service.ApiError as failure:
        error, status = failure.message, failure.status
    except (ValueError, ac.ValidationError):
        error, status = "Label atau masa berlaku tidak valid.", 422
    return _native(
        request,
        "api_settings",
        {
            "title": "API lokal",
            "current_page": "api",
            "enabled": settings.LAJUR_API_GRANTS_ENABLED,
            "token_once": token,
            "error": error,
            "key": secrets.token_urlsafe(24),
            "scopes": sorted(service.SCOPES),
            "grants": ApiGrant.objects.filter(company_id=member.company_id, actor=request.user).order_by(
                "-created_at"
            )[:100],
        },
        status,
    )


def openapi_document():
    # The checked-in contract describes only routes implemented here, not the source API.
    from pathlib import Path

    return json.loads((Path(settings.BASE_DIR) / "docs/api-v1.openapi.json").read_text())
