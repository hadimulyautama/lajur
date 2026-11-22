"""Native membership authority, company lock, and closed approval interpreter."""

from __future__ import annotations

import io
import secrets
import time
from contextlib import contextmanager
from types import SimpleNamespace
from urllib.parse import urlencode

from django.db import transaction
from django.db.models import F

from lajur import accounting as ac
from lajur import approvals, asset_scheduler, inventory_metadata, security
from lajur.db import now

from .models import Company, CompanyRole, Membership


@contextmanager
def native_gateway(conn, company, application, request, gate_factory):
    # Existing path retains the identity lock and behavior.
    with _native_gateway(conn, company, application, request, gate_factory, manual_review=False):
        yield


@contextmanager
def standalone_manual_gateway_review(conn, company, application, request, gate_factory):
    """Unregistered manual-only candidate; never select from a client flag.

    A reviewed server composition must choose this function.  Existing
    routes keep native_gateway.  No provider is registered by this module.
    """
    from lajur.shared_ledger_scoped import AuthorityFencedConnection
    from .standalone_manual_fence_review import StandaloneManualFence

    if (type(conn) is not AuthorityFencedConnection
        or type(conn._authority_fence) is not StandaloneManualFence
        or request.method != 'POST' or request.path != '/documents'
        or request.POST.getlist('kind') != ['manual']
        or request.POST.getlist('upload_id') or request.FILES
        or not getattr(request, 'csrf_processing_done', False)):
        raise security.AccessDenied('Akses transaksi tidak tersedia.')
    with _native_gateway(conn, company, application, request, gate_factory, manual_review=True):
        yield


@contextmanager
def _native_gateway(conn, company, application, request, gate_factory, *, manual_review):
    # Writers acquire identity company first, then ledger company. Membership
    # administration uses the same identity lock, preventing revocation midway
    # through final approval/posting. Reads refresh but do not lock identities.
    with transaction.atomic():
        if request.method == "POST" and not manual_review:
            # Review-only; default held until the authority-owned function and
            # a verified identity role are provisioned in an isolated fixture.
            from .identity_company_lock_review import lock_company_on_identity_transaction
            lock_company_on_identity_transaction(company, request)

        def member_for(user_id):
            return (
                Membership.objects.select_related("role", "user", "company")
                .filter(
                    user_id=user_id,
                    company_id=company.pk,
                    active=True,
                    user__is_active=True,
                    company__active=True,
                    role__company_id=F("company_id"),
                )
                .first()
            )

        def resolve(user_id):
            member = member_for(user_id)
            if not member:
                return None
            writes = member.role.permissions.get("write", [])
            can_approve = member.role.base_role in {"owner", "accountant"} and (
                "*" in writes or "approvals" in writes
            )
            permission_hash = ac.canonical(member.role.permissions)
            return approvals.Identity(
                str(member.user_id),
                str(member.role_id),
                member.role.name,
                member.role.base_role,
                permission_hash,
                can_approve,
            )

        def roles():
            return {
                str(role.pk): role.name
                for role in CompanyRole.objects.filter(company=company, base_role__in=["owner", "accountant"])
                if "*" in role.permissions.get("write", [])
                or "approvals" in role.permissions.get("write", [])
            }

        def run(command, requester_id):
            from hosted_feature_guard import restricted_path
            if not isinstance(command, dict) or restricted_path(command.get("path")):
                raise security.AccessDenied("Fitur belum tersedia.")
            if (
                not isinstance(command, dict)
                or set(command) != {"transport", "path", "params", "fields"}
                or command["transport"] != "web"
                or not isinstance(command["path"], str)
                or not approvals.web_eligible(command["path"])
            ):
                raise ac.ValidationError("Interpreter hanya menerima perintah web finansial yang dikenal.")
            if (
                not isinstance(command["params"], dict)
                or not isinstance(command["fields"], dict)
                or any(
                    not isinstance(name, str)
                    or not isinstance(values, list)
                    or any(not isinstance(value, str) for value in values)
                    for name, values in command["fields"].items()
                )
            ):
                raise ac.ValidationError("Format command approval tidak valid.")
            if set(command["fields"]) & {"csrf", "csrfmiddlewaretoken", "password"} or any(
                name.startswith("_") for name in command["fields"]
            ):
                raise ac.ValidationError("Rahasia/field internal tidak boleh disimpan pada command approval.")
            member = member_for(requester_id)
            if not member or member.role.base_role not in {"owner", "accountant"}:
                raise security.AccessDenied("Membership pemohon tidak mempunyai hak posting lagi.")
            token = secrets.token_urlsafe(32)
            csrf = secrets.token_urlsafe(32)
            conn.execute(
                "INSERT INTO users(id,email,name,password_hash,role,active,created_at) VALUES(?,?,?,'django-auth-only',?,1,?) ON CONFLICT(id) DO UPDATE SET email=excluded.email,name=excluded.name,role=excluded.role,active=1",
                (
                    requester_id,
                    member.user.email,
                    member.user.name,
                    member.role.base_role,
                    member.user.date_joined.isoformat(),
                ),
            )
            conn.execute(
                "INSERT INTO sessions VALUES(?,?,?,?,?)",
                (security.digest(token), requester_id, csrf, int(time.time()) + 300, now()),
            )
            body = urlencode(command["fields"], doseq=True).encode()
            env = {
                "REQUEST_METHOD": "POST",
                "PATH_INFO": command["path"],
                "QUERY_STRING": urlencode(command["params"]),
                "wsgi.input": io.BytesIO(body),
                "CONTENT_LENGTH": str(len(body)),
                "CONTENT_TYPE": "application/x-www-form-urlencoded",
                "HTTP_COOKIE": "lajur_session=" + token,
                "HTTP_HOST": f"127.0.0.1:{request.get_port()}",
                "lajur.framework_verified": True,
                "lajur.authorize": gate_factory(SimpleNamespace(user=member.user), member),
            }
            try:
                with approvals.interpreting(conn):
                    response = application.handle(conn, env)
                if not response.status.startswith("303"):
                    raise ac.ValidationError(
                        "Perintah tidak lagi valid saat posting; ajukan ulang dari form sumber. Tidak ada transaksi parsial disimpan."
                    )
                target = dict(response.headers).get("Location", "")
                if not target.startswith("/") or target.startswith("//"):
                    raise ac.ValidationError("Hasil command bukan rute aplikasi lokal.")
                return {"location": target, "status": response.status}
            finally:
                conn.execute("DELETE FROM sessions WHERE token_hash=?", (security.digest(token),))

        def people_options():
            return [
                (str(m.user_id), m.user.name)
                for m in Membership.objects.select_related("user", "role")
                .filter(
                    company=company,
                    active=True,
                    user__is_active=True,
                    company__active=True,
                    role__company_id=F("company_id"),
                )
                .order_by("user__name", "user_id")
            ]

        def person_name(user_id):
            member = member_for(user_id)
            if not member:
                return None
            if not conn.in_transaction:
                raise ac.ValidationError("Proyeksi penugasan membutuhkan transaksi ledger.")
            conn.execute(
                "INSERT INTO users(id,email,name,password_hash,role,active,created_at) VALUES(?,?,?,'django-auth-only',?,1,?) ON CONFLICT(id) DO UPDATE SET email=excluded.email,name=excluded.name,role=excluded.role,active=1",
                (
                    str(member.user_id),
                    member.user.email,
                    member.user.name,
                    member.role.base_role,
                    member.user.date_joined.isoformat(),
                ),
            )
            return member.user.name

        def automatic_authority(user_id):
            from .asset_jobs import bound_authority

            return bound_authority(company, user_id)

        with (
            asset_scheduler.authority_scope(conn, automatic_authority),
            approvals.authority_scope(conn, resolve, roles),
            approvals.gateway_scope(conn, run),
            inventory_metadata.people_scope(conn, people_options, person_name),
        ):
            yield
