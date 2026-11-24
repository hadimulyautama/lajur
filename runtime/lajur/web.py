from __future__ import annotations

import hmac
import io
import json
import logging
import mimetypes
import os
import re
import secrets
import sqlite3
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from email import policy
from email.parser import BytesParser
from http.cookies import CookieError, SimpleCookie
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlencode

from . import __version__, security, views
from . import accounting as ac
from .db import ROOT, audit, connect, transaction

LOG = logging.getLogger("lajur")
MASTERS = {"accounts", "contacts", "products"}
DOC_KINDS = {"invoice", "expense", "manual"}


@dataclass
class Response:
    body: str | bytes = ""
    status: str = "200 OK"
    headers: list[tuple[str, str]] = field(default_factory=list)
    content_type: str = "text/html; charset=utf-8"
    stream: Iterable[bytes] | None = None


def redirect(url: str) -> Response:
    return Response(status="303 See Other", headers=[("Location", url)])


class Application:
    def __init__(self, database: Path, port: int = 8765):
        self.database = database
        self.hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}
        self.instance = secrets.token_hex(16)

    def __call__(self, environ: dict[str, Any], start_response: Callable[..., Any]) -> Iterable[bytes]:
        factory = environ.get("lajur.connection_factory")
        conn = factory() if callable(factory) else connect(self.database)
        try:
            from .ui_permissions import read_scope, write_scope

            gate = environ.get("lajur.authorize")

            def may_write(path: str, params: dict[str, str], values: dict[str, Any]) -> bool:
                try:
                    if path == environ.get("PATH_INFO"):
                        current = parse_qs(
                            str(environ.get("QUERY_STRING", "")), keep_blank_values=True, max_num_fields=30
                        )
                        if any(len(items) != 1 for items in current.values()):
                            return False
                        params = {**{key: items[0] for key, items in current.items()}, **params}
                    if not callable(gate):
                        return False
                    gate(conn, "POST", path, params, values)
                    return True
                except (security.AccessDenied, ac.ValidationError, LookupError, ValueError):
                    return False

            def may_read(path: str, params: dict[str, str], values: dict[str, Any]) -> bool:
                try:
                    if not callable(gate):
                        return False
                    gate(conn, "GET", path, params, values)
                    return True
                except (security.AccessDenied, ac.ValidationError, LookupError, ValueError):
                    return False

            with (
                write_scope(may_write if callable(gate) else None),
                read_scope(may_read if callable(gate) else None),
            ):
                response = self.handle(conn, environ)
        except Exception as error:
            from .shared_ledger_scoped import CommitOutcomeUnknown
            if isinstance(error, CommitOutcomeUnknown):
                # A committed transaction cannot be ruled out. Never issue the
                # generic message claiming no transaction was saved.
                LOG.warning('ledger_commit_outcome_unknown')
                raise
            LOG.exception("Kesalahan aplikasi")
            response = Response(
                "Kesalahan internal. Tidak ada transaksi parsial yang disimpan.",
                "500 Internal Server Error",
                content_type="text/plain; charset=utf-8",
            )
        finally:
            if environ.get("lajur.connection_owned", True):
                conn.close()
        raw = response.body.encode() if isinstance(response.body, str) else response.body
        headers = [
            ("Content-Type", response.content_type),
            ("Cache-Control", "no-store"),
            ("X-Content-Type-Options", "nosniff"),
            ("Referrer-Policy", "same-origin"),
            ("X-Frame-Options", "DENY"),
            (
                "Content-Security-Policy",
                "default-src 'none'; manifest-src 'self'; script-src 'self'; connect-src 'self'; style-src 'self'; img-src 'self'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'",
            ),
            ("Permissions-Policy", "camera=(), microphone=(), geolocation=()"),
        ]
        if response.stream is None:
            headers.append(("Content-Length", str(len(raw))))
        start_response(response.status, headers + response.headers)
        return response.stream if response.stream is not None else [raw]

    def handle(self, conn: sqlite3.Connection, env: dict[str, Any]) -> Response:
        host = str(env.get("HTTP_HOST", ""))
        if host not in self.hosts:
            return Response("Host tidak diizinkan.", "400 Bad Request")
        method = env.get("REQUEST_METHOD", "GET")
        path = str(env.get("PATH_INFO", "/"))
        if method not in {"GET", "POST"}:
            return Response("Metode tidak diizinkan.", "405 Method Not Allowed", [("Allow", "GET, POST")])
        if path == "/health" and method == "GET":
            return Response(
                json.dumps(
                    {"app": "lajur", "version": __version__, "pid": os.getpid(), "instance": self.instance}
                ),
                content_type="application/json",
            )
        try:
            query_multi = parse_qs(
                str(env.get("QUERY_STRING", "")), keep_blank_values=True, max_num_fields=30
            )
            if any(len(v) != 1 for v in query_multi.values()):
                return Response("Parameter berulang tidak valid.", "400 Bad Request")
            params = {k: v[0] for k, v in query_multi.items()}
        except ValueError:
            return Response("Parameter tidak valid.", "400 Bad Request")
        if path.startswith("/static/") and method == "GET":
            filename = path.removeprefix("/static/")
            if filename not in {
                "app.css",
                "app.js",
                "favicon.svg",
                "manifest.webmanifest",
                "lajur-icon-180.png",
                "lajur-icon-192.png",
                "lajur-icon-512.png",
                "layouts.css",
                "live-profit.js",
                "billing-print.css",
                "expense-print.css",
                "bank-print.css",
                "coa-print.css",
            }:
                return Response("Tidak ditemukan.", "404 Not Found")
            mime = ("application/manifest+json" if filename == "manifest.webmanifest"
                    else mimetypes.guess_type(filename)[0] or "application/octet-stream")
            return Response((ROOT / "lajur" / "static" / filename).read_bytes(), content_type=mime)
        cookies = SimpleCookie()
        try:
            cookies.load(str(env.get("HTTP_COOKIE", "")))
        except CookieError:
            pass
        token = cookies["lajur_session"].value if "lajur_session" in cookies else ""
        # Server-created context is separate from all incoming WSGI values.
        # With no context, local and legacy session handling remains unchanged.
        from .standalone_bridge_context import current as standalone_session
        try:
            trusted = standalone_session(conn)
        except security.AccessDenied:
            return Response("Akses perusahaan tidak tersedia.", "403 Forbidden")
        if trusted is None:
            current_session = security.session(conn, token)
            user = (
                conn.execute(
                    "SELECT * FROM users WHERE id=? AND active=1", (current_session["user_id"],)
                ).fetchone()
                if current_session
                else None
            )
        else:
            current_session, user = trusted
        csrf = str(current_session["csrf"]) if current_session else ""
        values: dict[str, Any] = {}
        if method == "POST":
            origin = env.get("HTTP_ORIGIN")
            if (
                not env.get("lajur.framework_verified")
                and origin
                and origin not in {f"http://{allowed}" for allowed in self.hosts}
            ):
                return Response("Asal permintaan tidak diizinkan.", "403 Forbidden")
            try:
                content_type = str(env.get("CONTENT_TYPE", ""))
                from .adjustment_uploads import accepts_upload

                multipart = content_type.split(";")[0] == "multipart/form-data" and (
                    path in {"/files/upload", "/expense-imports/new"} or accepts_upload(path)
                )
                if content_type.split(";")[0] != "application/x-www-form-urlencoded" and not multipart:
                    return Response("Gunakan form aplikasi.", "415 Unsupported Media Type")
                length = int(env.get("CONTENT_LENGTH") or "0")
                limit = 10 * 1024 * 1024 + 65536 if multipart else 65536
                if length < 0 or length > limit:
                    return Response("Form melebihi batas ukuran.", "413 Content Too Large")
                raw_bytes = env["wsgi.input"].read(length)
                uploaded: list[dict[str, Any]] = []
                if multipart:
                    message = BytesParser(policy=policy.default).parsebytes(
                        ("Content-Type: " + content_type + "\r\nMIME-Version: 1.0\r\n\r\n").encode()
                        + raw_bytes
                    )
                    if not message.is_multipart() or message.defects:
                        raise ValueError()
                    fields: dict[str, list[str]] = {}
                    for part in message.iter_parts():
                        name = part.get_param("name", header="content-disposition")
                        if not isinstance(name, str) or not name or part.is_multipart():
                            raise ValueError()
                        content = part.get_payload(decode=True)
                        if not isinstance(content, bytes):
                            raise ValueError()
                        upload_filename = part.get_filename()
                        if upload_filename is not None:
                            if not upload_filename and not content:
                                continue
                            if len(uploaded) >= 1:
                                raise ValueError()
                            uploaded.append(
                                {
                                    "name": name,
                                    "filename": upload_filename,
                                    "content": content,
                                    "content_type": part.get_content_type(),
                                }
                            )
                        else:
                            if len(content) > 65536:
                                raise ValueError()
                            fields.setdefault(name, []).append(content.decode("utf-8"))
                else:
                    fields = parse_qs(raw_bytes.decode("utf-8"), keep_blank_values=True, max_num_fields=500)
                multi_fields = {"event_ids"} if re.fullmatch(r"/providers/[^/]+/settle", path) else set()
                if any(
                    len(v) != 1 and not k.startswith("line_") and k not in multi_fields
                    for k, v in fields.items()
                ):
                    raise ValueError()
                if any(k.startswith("_") for k in fields):
                    raise ValueError()
                values = {
                    k: v[0]
                    for k, v in fields.items()
                    if not k.startswith("line_") and k not in multi_fields and k != "csrfmiddlewaretoken"
                }
                if any(k.startswith("line_") or k in multi_fields for k in fields):
                    values["_columns"] = {
                        k: v for k, v in fields.items() if k.startswith("line_") or k in multi_fields
                    }
                if uploaded:
                    values["_files"] = uploaded
                if not env.get("lajur.framework_verified") and (
                    not csrf or not hmac.compare_digest(csrf.encode(), str(values.get("csrf", "")).encode())
                ):
                    return Response(
                        "Sesi form kedaluwarsa atau CSRF tidak valid. Muat ulang halaman.", "403 Forbidden"
                    )
                if values.get("kind") == "invoice":
                    names = ["product_id", "quantity", "price"]
                elif values.get("kind") == "manual":
                    names = ["account_id", "debit", "credit"]
                elif values.get("kind") == "expense" and any(k.startswith("line_") for k in fields):
                    names = ["account_id", "amount", "description", "tax_id"]
                else:
                    names = []
                if names:
                    columns = [fields.get("line_" + name, []) for name in names]
                    if len({len(column) for column in columns}) != 1:
                        raise ValueError()
                    values["lines"] = [
                        dict(zip(names, row, strict=True)) for row in zip(*columns, strict=True)
                    ]
            except (ValueError, UnicodeError):
                return Response("Form tidak valid.", "400 Bad Request")
        if path == "/login":
            if user:
                return redirect("/")
            if method == "GET":
                extra = []
                if not current_session:
                    token, csrf = security.new_session(conn)
                    extra = [self.cookie(token)]
                return Response(views.layout(conn, "Masuk", views.login(csrf), None, csrf), headers=extra)
            try:
                # Password verification and session issuance serialize with CLI password reset.
                # Otherwise a reset can revoke sessions between these steps, after which an
                # already-verified old password could create a fresh, unrevoked session.
                with transaction(conn):
                    person = security.authenticate(
                        conn,
                        str(values.get("email", "")),
                        str(values.get("password", "")),
                        str(env.get("REMOTE_ADDR", "local")),
                    )
                    if person:
                        conn.execute("DELETE FROM sessions WHERE token_hash=?", (security.digest(token),))
                        new_token, _ = security.new_session(conn, person["id"])
            except security.AccessDenied as exc:
                return Response(
                    views.layout(conn, "Masuk", views.login(csrf), None, csrf, error=str(exc)),
                    "429 Too Many Requests",
                )
            if not person:
                return Response(
                    views.layout(
                        conn,
                        "Masuk",
                        views.login(csrf),
                        None,
                        csrf,
                        error="Email atau kata sandi tidak sesuai.",
                    ),
                    "401 Unauthorized",
                )
            response = redirect("/")
            response.headers.append(self.cookie(new_token))
            return response
        if not user:
            return redirect("/login") if method == "GET" else Response("Silakan masuk.", "401 Unauthorized")
        if path == "/logout" and method == "POST":
            with transaction(conn):
                audit(conn, user["id"], "logout", "user", user["id"], {})
                conn.execute("DELETE FROM sessions WHERE token_hash=?", (security.digest(token),))
            response = redirect("/login")
            response.headers.append(
                ("Set-Cookie", "lajur_session=; Path=/; HttpOnly; SameSite=Strict; Max-Age=0")
            )
            return response
        try:
            if gate := env.get("lajur.authorize"):
                gate(conn, method, path, params, values)
            from . import approvals

            # The authenticated/gated file is persisted NONPOSTING before the
            # command probe. Approval descriptors contain only an immutable ID.
            if method == "POST" and accepts_upload(path) and values.get("_files"):
                from . import adjustment_uploads

                try:
                    upload = values["_files"][0]
                    if upload["name"] != "proof":
                        raise ac.ValidationError("Gunakan field bukti lampiran penyesuaian.")
                    if path == "/documents" and values.get("kind") != "expense":
                        raise ac.ValidationError(
                            "Bukti awal pada rute dokumen ini hanya tersedia untuk Biaya."
                        )
                    upload_id = adjustment_uploads.stage(
                        conn,
                        user,
                        str(values.get("key", "")),
                        upload["filename"],
                        upload["content"],
                        purpose="expense" if path == "/documents" else "inventory",
                    )
                    values["upload_id"] = upload_id
                    fields["upload_id"] = [upload_id]
                except ac.ValidationError as exc:
                    values["_upload_error"] = str(exc)
                values.pop("_files", None)

            if (
                method == "POST"
                and approvals.web_eligible(path)
                and not values.get("_files")
                and not values.get("_upload_error")
                and not approvals.is_interpreting(conn)
                and approvals.enabled(conn)
            ):
                # Field arrays came from the validated parser above. CSRF and
                # credentials never become part of the persisted command.
                descriptor: dict[str, Any] = {
                    "transport": "web",
                    "path": path,
                    "params": params,
                    "fields": {
                        name: content
                        for name, content in fields.items()
                        if name not in {"csrf", "csrfmiddlewaretoken"}
                    },
                }
                encoded = urlencode(descriptor["fields"], doseq=True).encode()

                def original_command() -> Response:
                    cloned = {
                        **env,
                        "wsgi.input": io.BytesIO(encoded),
                        "CONTENT_LENGTH": str(len(encoded)),
                        "CONTENT_TYPE": "application/x-www-form-urlencoded",
                    }
                    with approvals.interpreting(conn):
                        return self.handle(conn, cloned)

                submission = approvals.submit(
                    conn,
                    user,
                    descriptor,
                    str(values.get("key", "")),
                    original_command,
                    successful=lambda result: int(result.status.split()[0]) < 400,
                )
                return (
                    redirect("/approvals/" + submission.request_id)
                    if submission.request_id
                    else submission.result
                )

            from . import (
                approvals_ui,
                asset_corrections_ui,
                asset_reads_ui,
                billing_sandbox_ui,
                budgets_ui,
                combined_billing_ui,
                commerce_policy_ui,
                configuration_ui,
                document_snapshots_ui,
                enhancements_ui,
                expense_imports_ui,
                goods_contracts_ui,
                history_ui,
                integrations_ui,
                inventory_corrections_ui,
                layout_ui,
                master_workflows_ui,
                operations_ui,
                periods_ui,
                product_profiles_ui,
                product_search_ui,
                progress_billing_ui,
                providers_ui,
                reconciliation_selection_ui,
                reports_ui,
            )

            if path in {"/accounts/tree", "/accounts/print"}:
                if method != "GET":
                    return Response(
                        "Navigasi dan cetak akun hanya dibaca melalui GET.",
                        "405 Method Not Allowed",
                        [("Allow", "GET")],
                    )
                from . import coa_reads

                if path == "/accounts/print":
                    return Response(stream=coa_reads.printing(conn, params))
                return Response(
                    views.layout(conn, "Pohon akun", coa_reads.tree(conn, params), user, csrf, "Bagan akun")
                )

            if method == "GET" and (
                path == "/catalog/laba-rugi-live-dashboard"
                or (path == "/reports" and params.get("report") == "live_profit")
            ):
                return redirect(
                    "/live-profit?"
                    + urlencode({key: value for key, value in params.items() if key in {"start", "end"}})
                )

            if path in {"/scope.csv", "/scope.json"}:
                if method != "GET":
                    return Response(
                        "Unduhan cakupan hanya tersedia melalui GET.",
                        "405 Method Not Allowed",
                        [("Allow", "GET")],
                    )
                extension = "csv" if path == "/scope.csv" else "json"
                content = (ROOT / "docs" / ("coverage-matrix." + extension)).read_bytes()
                return Response(
                    content,
                    headers=[
                        ("Content-Disposition", 'attachment; filename="lajur-coverage.' + extension + '"')
                    ],
                    content_type="text/csv; charset=utf-8"
                    if extension == "csv"
                    else "application/json; charset=utf-8",
                )

            if method == "GET" and (
                path == "/expenses/print" or re.fullmatch(r"/documents/[^/]+/print", path)
            ):
                from . import expense_print

                if path == "/expenses/print":
                    return Response(
                        "",
                        content_type="text/html; charset=utf-8",
                        stream=expense_print.listing(conn, params),
                    )
                return Response(expense_print.document(conn, path.split("/")[2]))

            if match := re.fullmatch(r"/expense-proofs/uploads/([^/]+)/download", path):
                if method != "GET":
                    return Response(
                        "Unduhan bukti hanya tersedia melalui GET.",
                        "405 Method Not Allowed",
                        [("Allow", "GET")],
                    )
                from .expense_proofs import download

                meta, content = download(conn, user, match[1])
                return Response(
                    content,
                    headers=[
                        ("Content-Disposition", meta["content_disposition"]),
                        ("Cache-Control", "private, no-store"),
                    ],
                    content_type=meta["content_type"],
                )

            for dispatcher in [
                asset_reads_ui.dispatch,
                reconciliation_selection_ui.dispatch,
                product_profiles_ui.dispatch,
                product_search_ui.dispatch,
                approvals_ui.dispatch,
                asset_corrections_ui.dispatch,
                history_ui.dispatch,
                document_snapshots_ui.dispatch,
                expense_imports_ui.dispatch,
                inventory_corrections_ui.dispatch,
                integrations_ui.dispatch,
                billing_sandbox_ui.dispatch,
                budgets_ui.dispatch,
                combined_billing_ui.dispatch,
                goods_contracts_ui.dispatch,
                progress_billing_ui.dispatch,
                operations_ui.dispatch,
                configuration_ui.dispatch,
                enhancements_ui.dispatch,
                layout_ui.dispatch,
                commerce_policy_ui.dispatch,
                master_workflows_ui.dispatch,
                providers_ui.dispatch,
                periods_ui.dispatch,
                reports_ui.dispatch,
            ]:
                operational = dispatcher(conn, path, params, user, csrf, method, values)
                if operational is not None:
                    if operational.redirect:
                        return redirect(operational.redirect)
                    if (stream := getattr(operational, "stream", None)) is not None:
                        return Response(
                            status=operational.status,
                            headers=operational.headers,
                            content_type=operational.content_type or "application/octet-stream",
                            stream=stream,
                        )
                    if operational.body is not None:
                        return Response(
                            operational.body,
                            operational.status,
                            operational.headers,
                            operational.content_type or "application/octet-stream",
                        )
                    return Response(
                        views.layout(
                            conn,
                            operational.title,
                            operational.content,
                            user,
                            csrf,
                            operational.current,
                            request_path=path,
                            request_params={**params, **values},
                        ),
                        operational.status,
                        operational.headers,
                    )
            if method == "POST":
                authority = env.get("lajur.authorize")

                def authorize_master_module(module: str) -> None:
                    if not callable(authority):
                        raise security.AccessDenied(
                            "Otoritas perusahaan untuk pelacakan stok belum tersedia."
                        )
                    target = (
                        path if module == "masters" else "/inventory/new" if module == "inventory" else ""
                    )
                    if not target:
                        raise security.AccessDenied("Modul otorisasi master tidak valid.")
                    authority(conn, "POST", target, {}, values)

                return self.mutate(
                    conn,
                    path,
                    user,
                    values,
                    authorize_module=authorize_master_module if callable(authority) else None,
                )
            if path in {"/documents/new", "/master/new"}:
                security.require_role(user)
                kind = params.get("kind", "invoice" if path == "/documents/new" else "")
                if kind not in (DOC_KINDS if path == "/documents/new" else MASTERS):
                    raise LookupError()
                from .ui_permissions import can_write

                target = "/documents" if path == "/documents/new" else "/master/" + kind
                permission_values: dict[str, Any] = {"kind": kind}
                if path == "/master/new" and kind == "products":
                    # Opening a form permits an explicit nonstock choice even
                    # when the company default requires inventory authority.
                    permission_values["track_stock"] = False
                if not can_write(target, permission_values):
                    raise security.AccessDenied(
                        "Peran perusahaan ini tidak memiliki izin membuat dokumen/master."
                    )
                intent = params.get("intent", "")
                if not intent:
                    return redirect(
                        path + "?" + urlencode({"kind": kind, "intent": secrets.token_urlsafe(24)})
                    )
                if not re.fullmatch(r"[a-zA-Z0-9_-]{16,100}", intent):
                    raise ac.ValidationError("Identitas form tidak valid. Mulai melalui navigasi.")
                previous = conn.execute(
                    "SELECT result_id FROM idempotency_keys WHERE key=? AND actor_id=? AND action=?",
                    (intent, user["id"], kind),
                ).fetchone()
                if previous:
                    destination = (
                        "/documents/" + previous["result_id"] if path == "/documents/new" else "/" + kind
                    )
                    return redirect(destination + "?saved=1")
            title, content, current = self.page(conn, path, params, user, csrf)
            return Response(
                views.layout(
                    conn,
                    title,
                    content,
                    user,
                    csrf,
                    current,
                    request_path=path,
                    request_params=params,
                    notice="Tersimpan. Jurnal dan histori diperbarui." if params.get("saved") == "1" else "",
                )
            )
        except security.AccessDenied as exc:
            return Response(
                views.layout(
                    conn,
                    "Akses ditolak",
                    views.page_heading("HAK AKSES", "Akses dibatasi", str(exc)),
                    user,
                    csrf,
                    error=str(exc),
                ),
                "403 Forbidden",
            )
        except (ac.ValidationError, sqlite3.IntegrityError) as exc:
            error = (
                str(exc)
                if isinstance(exc, ac.ValidationError)
                else "Kode sudah digunakan atau relasi data tidak valid. Periksa form dan coba lagi."
            )
            if method == "POST":
                if path == "/documents" and values.get("kind") in DOC_KINDS:
                    content = views.transaction_form(
                        conn,
                        csrf,
                        str(values["kind"]),
                        values,
                        actor=user,
                        expense_error=values.get("kind") == "expense",
                        manual_error=values.get("kind") == "manual",
                    )
                elif path.startswith("/master/") and path.split("/")[-1] in MASTERS:
                    content = views.master_form(conn, csrf, path.split("/")[-1], values)
                elif path == "/settings":
                    content = views.settings(conn, user, csrf, values)
                elif path.startswith("/documents/") and len(path.split("/")) == 4:
                    content = views.document_detail(conn, user, csrf, path.split("/")[2], values)
                else:
                    content = views.page_heading("VALIDASI", "Permintaan tidak disimpan", error)
            else:
                account_error = path in {
                    "/accounts",
                    "/accounts/export.csv",
                    "/accounts/tree",
                    "/accounts/print",
                } or path.startswith("/master/accounts")
                reset_path = (
                    "/master/accounts"
                    if path.startswith("/master/accounts")
                    else "/accounts/tree"
                    if path == "/accounts/tree"
                    else "/accounts"
                )
                content = views.page_heading(
                    "VALIDASI",
                    "Periksa pilihan Anda",
                    error,
                    views.link(
                        reset_path if account_error else "/reports",
                        "Reset filter akun" if account_error else "Reset laporan",
                        "button secondary",
                    ),
                )
            return Response(
                views.layout(
                    conn,
                    "Periksa form",
                    content,
                    user,
                    csrf,
                    error=error,
                    focus_error=method == "POST" and path == "/documents" and values.get("kind") in {"expense", "manual"},
                    error_id="manual-form-error" if values.get("kind") == "manual" else "expense-form-error",
                    request_path=path,
                    request_params={**params, **values},
                ),
                "422 Unprocessable Content",
            )
        except LookupError:
            return Response(
                views.layout(
                    conn,
                    "Tidak ditemukan",
                    views.page_heading(
                        "404", "Halaman tidak ditemukan", "Gunakan navigasi untuk kembali ke ruang kerja."
                    ),
                    user,
                    csrf,
                ),
                "404 Not Found",
            )

    @staticmethod
    def cookie(token: str) -> tuple[str, str]:
        # Secure is unavailable on plain loopback HTTP. Server refuses external bind and Host values.
        return (
            "Set-Cookie",
            f"lajur_session={token}; Path=/; HttpOnly; SameSite=Strict; Max-Age={security.SESSION_AGE}",
        )

    def page(
        self, conn: sqlite3.Connection, path: str, params: dict[str, str], user: sqlite3.Row, csrf: str
    ) -> tuple[str, str, str]:
        if path == "/":
            return "Ringkasan", views.dashboard(conn, user), "Ringkasan"
        if path == "/documents":
            kind = params.get("kind")
            from .standalone_bridge_context import current as standalone_session
            if standalone_session(conn) is not None:
                if kind != 'manual':raise LookupError()
                from .manual_pilot_views import listing
                return 'Jurnal umum', listing(conn), 'Jurnal umum'
            if kind and kind not in DOC_KINDS:
                raise LookupError()
            current = {"invoice": "Histori tagihan", "expense": "Biaya", "manual": "Jurnal umum"}.get(
                kind or "", ""
            )
            title = "Histori tagihan" if kind == "invoice" else "Dokumen"
            return title, views.documents(conn, user, kind, params), current
        if path == "/documents/new":
            security.require_role(user)
            kind = params.get("kind", "invoice")
            if kind not in DOC_KINDS:
                raise LookupError()
            return (
                "Transaksi baru",
                views.transaction_form(conn, csrf, kind, {"key": params.get("intent")}, actor=user),
                "",
            )
        if path.startswith("/documents/") and len(path.split("/")) == 3:
            doc_id = path.split("/")[2]
            if not conn.execute("SELECT 1 FROM documents WHERE id=?", (doc_id,)).fetchone():
                raise LookupError()
            from .standalone_bridge_context import current as standalone_session
            if standalone_session(conn) is not None:
                from .manual_pilot_views import detail
                return 'Detail jurnal', detail(conn, doc_id), ''
            return "Detail dokumen", views.document_detail(conn, user, csrf, doc_id, params=params), ""
        if path.removeprefix("/") in MASTERS:
            kind = path[1:]
            title = {"accounts": "Bagan akun", "contacts": "Kontak", "products": "Produk"}[kind]
            return title, views.master_list(conn, user, kind, params.get("q", "")[:200], params), title
        if path == "/master/new" and params.get("kind") in MASTERS:
            security.require_role(user)
            return (
                "Tambah master",
                views.master_form(conn, csrf, params["kind"], {"key": params.get("intent")}),
                "",
            )
        if path == "/reports":
            return "Laporan", views.reports(conn, params), "Laporan"
        if path == "/settings":
            return "Pengaturan", views.settings(conn, user, csrf), "Pengaturan"
        if path == "/audit":
            return "Jejak audit", views.audit_view(conn, params), "Jejak audit"
        if path == "/scope":
            return "Cakupan & tahap", views.scope_view(), "Cakupan & tahap"
        raise LookupError()

    def mutate(
        self,
        conn: sqlite3.Connection,
        path: str,
        user: sqlite3.Row,
        values: dict[str, Any],
        *,
        authorize_module: Callable[[str], None] | None = None,
    ) -> Response:
        key = str(values.get("key", ""))
        data = {k: v for k, v in values.items() if k not in {"csrf", "key"}}
        if path == "/documents":
            if values.get("_upload_error"):
                raise ac.ValidationError(str(values["_upload_error"]))
            if values.get("upload_id") and values.get("kind") != "expense":
                raise ac.ValidationError("Bukti awal pada rute dokumen ini hanya tersedia untuk Biaya.")
            if values.get("kind") == "expense":
                from .operations_ui import _editor_metadata

                data = _editor_metadata(data)
                data.pop("number_display", None)
            handlers = {
                "invoice": ac.create_invoice,
                "expense": ac.create_expense,
                "manual": ac.create_manual,
            }
            if values.get("kind") not in handlers:
                raise LookupError()
            result = handlers[values["kind"]](conn, user, data, key)
            return redirect("/documents/" + result + "?saved=1")
        if path.startswith("/documents/") and len(path.split("/")) == 4:
            _, _, doc_id, action = path.split("/")
            if not conn.execute("SELECT 1 FROM documents WHERE id=?", (doc_id,)).fetchone():
                raise LookupError()
            if action == "payment":
                data["invoice_id"] = doc_id
                ac.create_payment(conn, user, data, key)
                return redirect("/documents/" + doc_id + "?saved=1")
            if action == "reverse":
                data["document_id"] = doc_id
                ac.reverse_document(conn, user, data, key)
                return redirect("/documents/" + doc_id + "?saved=1")
        if path.startswith("/master/") and path.split("/")[-1] in MASTERS:
            kind = path.split("/")[-1]
            ac.create_master(conn, user, kind, data, key, authorize_module=authorize_module)
            return redirect("/" + kind + "?saved=1")
        if path == "/settings":
            ac.update_settings(conn, user, data, key)
            return redirect("/settings?saved=1")
        raise LookupError()
