"""Company registry and database-per-company isolation for the local modular monolith.

Only this boundary resolves a ledger location. Domain services never accept a path or
company selector from request data. PostgreSQL is the commercial target, not this demo.
"""

from __future__ import annotations

import json
import secrets
import sqlite3
from collections.abc import Callable, Iterable
from contextlib import closing
from http.cookies import CookieError, SimpleCookie
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs

from . import accounting as ac
from . import security, views
from .db import DEFAULT_DB, ROOT, audit, connect, initialize, now, transaction, uid
from .web import Application, Response, redirect

REGISTRY_SCHEMA = """
CREATE TABLE IF NOT EXISTS users(id TEXT PRIMARY KEY,email TEXT UNIQUE COLLATE NOCASE NOT NULL,
 name TEXT NOT NULL,password_hash TEXT NOT NULL,active INTEGER NOT NULL DEFAULT 1,created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS companies(id TEXT PRIMARY KEY,name TEXT NOT NULL,storage_key TEXT UNIQUE NOT NULL,
 active INTEGER NOT NULL DEFAULT 1,created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS company_roles(company_id TEXT NOT NULL REFERENCES companies(id),name TEXT NOT NULL,
 base_role TEXT NOT NULL CHECK(base_role IN ('owner','accountant','viewer')),permissions_json TEXT NOT NULL,
 PRIMARY KEY(company_id,name));
CREATE TABLE IF NOT EXISTS memberships(user_id TEXT NOT NULL REFERENCES users(id),company_id TEXT NOT NULL REFERENCES companies(id),
 role_name TEXT NOT NULL,active INTEGER NOT NULL DEFAULT 1,created_at TEXT NOT NULL,
 PRIMARY KEY(user_id,company_id),FOREIGN KEY(company_id,role_name) REFERENCES company_roles(company_id,name));
CREATE TABLE IF NOT EXISTS sessions(token_hash TEXT PRIMARY KEY,user_id TEXT REFERENCES users(id),csrf TEXT NOT NULL,
 expires_at INTEGER NOT NULL,created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS session_companies(token_hash TEXT PRIMARY KEY REFERENCES sessions(token_hash) ON DELETE CASCADE,
 company_id TEXT NOT NULL REFERENCES companies(id));
CREATE TABLE IF NOT EXISTS login_attempts(id INTEGER PRIMARY KEY,identity_hash TEXT NOT NULL,attempted_at INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS audit_events(sequence INTEGER PRIMARY KEY AUTOINCREMENT,actor_id TEXT REFERENCES users(id),
 action TEXT NOT NULL,entity_type TEXT NOT NULL,entity_id TEXT NOT NULL,payload_json TEXT NOT NULL,created_at TEXT NOT NULL);
CREATE TRIGGER IF NOT EXISTS registry_audit_no_update BEFORE UPDATE ON audit_events BEGIN SELECT RAISE(ABORT,'Audit append-only'); END;
CREATE TRIGGER IF NOT EXISTS registry_audit_no_delete BEFORE DELETE ON audit_events BEGIN SELECT RAISE(ABORT,'Audit append-only'); END;
"""
MODULES = {
    "approvals",
    "accounting",
    "sales",
    "purchase",
    "inventory",
    "assets",
    "bank",
    "files",
    "staging",
    "configuration",
    "reports",
    "masters",
    "audit",
    "users",
}


class Registry:
    def __init__(self, directory: Path):
        self.directory = directory.resolve()
        self.path = self.directory / "identity.sqlite3"

    def connection(self) -> sqlite3.Connection:
        return connect(self.path)

    def ledger_path(self, company: sqlite3.Row) -> Path:
        # storage_key is registry data, never request input. Validate even registry corruption.
        path = (self.directory / company["storage_key"]).resolve()
        if not path.is_relative_to(self.directory) or path == self.path or path.suffix != ".sqlite3":
            raise security.AccessDenied("Lokasi perusahaan tidak valid.")
        if not path.is_file():
            raise security.AccessDenied("Penyimpanan perusahaan tidak tersedia.")
        return path

    def membership(self, conn: sqlite3.Connection, user_id: str, company_id: str) -> sqlite3.Row | None:
        return conn.execute(
            """SELECT m.*,c.name company_name,c.storage_key,r.base_role,r.permissions_json
          FROM memberships m JOIN companies c ON c.id=m.company_id JOIN company_roles r
          ON r.company_id=m.company_id AND r.name=m.role_name
          WHERE m.user_id=? AND m.company_id=? AND m.active=1 AND c.active=1""",
            (user_id, company_id),
        ).fetchone()

    def memberships(self, conn: sqlite3.Connection, user_id: str) -> list[sqlite3.Row]:
        return conn.execute(
            """SELECT m.*,c.name company_name,r.base_role FROM memberships m
          JOIN companies c ON c.id=m.company_id JOIN company_roles r ON r.company_id=m.company_id AND r.name=m.role_name
          WHERE m.user_id=? AND m.active=1 AND c.active=1 ORDER BY c.name""",
            (user_id,),
        ).fetchall()

    def validate_ledger(self, conn: sqlite3.Connection, company_id: str) -> None:
        row = conn.execute("SELECT value FROM tenant_metadata WHERE key='company_id'").fetchone()
        if not row or row[0] != company_id:
            raise security.AccessDenied("Identitas penyimpanan perusahaan tidak cocok.")

    def authorize(self, membership: sqlite3.Row, module: str, write: bool = False) -> None:
        permissions = json.loads(membership["permissions_json"])
        allowed = permissions.get("write" if write else "read", [])
        if module not in allowed and "*" not in allowed:
            raise security.AccessDenied("Peran perusahaan ini tidak mengizinkan tindakan tersebut.")

    def sync_session(
        self, ledger: sqlite3.Connection, identity: sqlite3.Row, membership: sqlite3.Row, current: sqlite3.Row
    ) -> None:
        self.validate_ledger(ledger, membership["company_id"])
        with transaction(ledger):
            ledger.execute(
                """INSERT INTO users(id,email,name,password_hash,role,active,created_at)
                VALUES(?,?,?,'central-auth-only',?,1,?) ON CONFLICT(id) DO UPDATE SET
                email=excluded.email,name=excluded.name,role=excluded.role,active=1""",
                (
                    identity["id"],
                    identity["email"],
                    identity["name"],
                    membership["base_role"],
                    identity["created_at"],
                ),
            )
            ledger.execute(
                """INSERT INTO sessions VALUES(?,?,?,?,?) ON CONFLICT(token_hash) DO UPDATE SET
                user_id=excluded.user_id,csrf=excluded.csrf,expires_at=excluded.expires_at""",
                (
                    current["token_hash"],
                    identity["id"],
                    current["csrf"],
                    current["expires_at"],
                    current["created_at"],
                ),
            )


def initialize_registry(
    directory: Path = DEFAULT_DB.parent, *, bootstrap: Path | None = DEFAULT_DB
) -> Registry:
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    registry = Registry(directory)
    with closing(registry.connection()) as central:
        central.executescript(REGISTRY_SCHEMA)
        central.execute("PRAGMA journal_mode=WAL")
        if central.execute("SELECT 1 FROM companies LIMIT 1").fetchone():
            return registry
        if bootstrap is None:
            bootstrap = directory / "lajur.sqlite3"
        initialize(bootstrap)
        with closing(connect(bootstrap)) as ledger:
            if not ledger.execute("SELECT 1 FROM company").fetchone():
                raise RuntimeError("Local demo bootstrap is unavailable in this candidate")
            identities = ledger.execute("SELECT * FROM users").fetchall()
            first_id, second_id = uid(), uid()
            second_path = directory / "companies" / second_id / "ledger.sqlite3"
            second_path.parent.mkdir(mode=0o700, parents=True)
            # A deliberate adversarial fixture: identical IDs, business codes and names in two DBs.
            with closing(connect(second_path)) as second:
                ledger.backup(second)
                second.execute("UPDATE company SET name='Studio Contoh Timur' WHERE id=1")
                owner = second.execute("SELECT * FROM users WHERE role='owner' LIMIT 1").fetchone()
                ac.create_manual(
                    second,
                    owner,
                    {
                        "date": "2026-10-15",
                        "description": "Modal pembeda perusahaan kedua sintetis",
                        "lines": [
                            {"account_id": ac.system_account(second, "bank"), "debit": "777", "credit": "0"},
                            {
                                "account_id": ac.system_account(second, "capital"),
                                "debit": "0",
                                "credit": "777",
                            },
                        ],
                    },
                    uid(),
                )
            with transaction(central):
                for person in identities:
                    central.execute(
                        "INSERT INTO users VALUES(?,?,?,?,?,?)",
                        (
                            person["id"],
                            person["email"],
                            person["name"],
                            person["password_hash"],
                            person["active"],
                            person["created_at"],
                        ),
                    )
                for company_id, name, path in [
                    (first_id, "Studio Contoh Nusantara", bootstrap),
                    (second_id, "Studio Contoh Timur", second_path),
                ]:
                    relative = str(path.resolve().relative_to(directory.resolve()))
                    central.execute(
                        "INSERT INTO companies VALUES(?,?,?,1,?)", (company_id, name, relative, now())
                    )
                    for role in ["owner", "accountant", "viewer"]:
                        permissions = {"read": ["*"], "write": ["*"] if role != "viewer" else []}
                        central.execute(
                            "INSERT INTO company_roles VALUES(?,?,?,?)",
                            (company_id, role, role, json.dumps(permissions)),
                        )
                    for person in identities:
                        # The same identity is deliberately a viewer in company B.
                        role = person["role"] if company_id == first_id else "viewer"
                        central.execute(
                            "INSERT INTO memberships VALUES(?,?,?,1,?)",
                            (person["id"], company_id, role, now()),
                        )
                    with closing(connect(path)) as company_db:
                        company_db.execute(
                            "CREATE TABLE IF NOT EXISTS tenant_metadata(key TEXT PRIMARY KEY,value TEXT NOT NULL)"
                        )
                        company_db.execute(
                            "INSERT INTO tenant_metadata VALUES('company_id',?)", (company_id,)
                        )
                        company_db.execute("UPDATE users SET password_hash='central-auth-only'")
                second_owner_id = uid()
                second_password = secrets.token_urlsafe(24)
                central.execute(
                    "INSERT INTO users VALUES(?,?,?,?,1,?)",
                    (
                        second_owner_id,
                        "pemilik-timur@demo.local",
                        "Pemilik Timur",
                        security.password_hash(second_password),
                        now(),
                    ),
                )
                central.execute(
                    "INSERT INTO memberships VALUES(?,?,'owner',1,?)", (second_owner_id, second_id, now())
                )
                owner_file = directory / "initial-owner-timur.txt"
                with owner_file.open("x") as handle:
                    handle.write(
                        "Akun lokal sintetis perusahaan Timur\nEmail: pemilik-timur@demo.local\nKata sandi: "
                        + second_password
                        + "\n"
                    )
                owner_file.chmod(0o600)
                audit(
                    central,
                    None,
                    "registry.initialized.synthetic",
                    "registry",
                    "local",
                    {"companies": 2, "real_data": False},
                )
    return registry


def route_module(path: str, params: dict[str, str]) -> str:
    if path.startswith("/product-lookup/"):
        from .product_search import SCOPES

        scope = path.rsplit("/", 1)[-1]
        return SCOPES.get(scope, ("accounting", ""))[0]
    if path == "/inventory/plans/priority":
        return "configuration"
    if path == "/approvals/policy":
        return "configuration"
    if path.startswith("/approvals"):
        return "approvals"
    if path == "/budgets/revise":
        return "configuration"
    if path.startswith("/budgets"):
        return "reports"
    if path.startswith(
        ("/contracts", "/contract-stages", "/goods-contracts", "/goods-stages", "/goods-executions")
    ):
        return "sales"
    if path.startswith("/billing-groups"):
        return "purchase" if params.get("side") == "purchase" else "sales"
    if path.startswith("/trade"):
        return "purchase" if params.get("side", "purchase") == "purchase" else "sales"
    for prefix, module in [
        ("/live-profit", "reports"),
        ("/layouts/reports", "reports"),
        ("/layouts/barcodes", "inventory"),
        ("/layouts", "configuration"),
        ("/master/racks", "inventory"),
        ("/quotas", "inventory"),
        ("/variants", "inventory"),
        ("/commissions", "sales"),
        ("/providers", "bank"),
        ("/claims", "accounting"),
        ("/expense-proofs", "accounting"),
        ("/expense-imports", "accounting"),
        ("/expenses", "accounting"),
        ("/shipping", "sales"),
        ("/inventory", "inventory"),
        ("/warehouses", "inventory"),
        ("/assets", "assets"),
        ("/bank", "bank"),
        ("/files", "files"),
        ("/staging", "staging"),
        ("/configuration", "configuration"),
        ("/integration-contracts", "configuration"),
        ("/billing-sandbox", "configuration"),
        ("/templates", "configuration"),
        ("/settings", "configuration"),
        ("/reports", "reports"),
        ("/catalog", "reports"),
        ("/audit", "audit"),
        ("/master", "masters"),
        ("/accounts", "masters"),
        ("/contacts", "masters"),
        ("/products", "masters"),
    ]:
        if path.startswith(prefix):
            return module
    return "accounting"


def required_modules(
    ledger: sqlite3.Connection,
    path: str,
    params: dict[str, str],
    values: dict[str, Any],
) -> set[str]:
    """Resolve module permissions from payload AND actual company-local objects.

    Both native and SQLite wrappers use this function. Client-declared side may
    add a permission requirement; it cannot replace a referenced object's side.
    """
    fallback = route_module(path, params)
    if path == "/master/products":
        from .product_policy import tracking_decision

        return {"masters", "inventory"} if tracking_decision(ledger, values)["effective"] else {"masters"}
    if path.startswith("/expense-imports"):
        return {"accounting", "staging"}
    if path.startswith("/expense-proofs/") or (
        path == "/documents" and (values.get("_files") or values.get("upload_id"))
    ):
        return {"accounting", "files"}
    if path.startswith(("/inventory/adjustment-batches", "/inventory/counts")) and (
        values.get("_files") or values.get("upload_id") or "/uploads/" in path
    ):
        return {"inventory", "files"}
    if path.startswith("/billing-groups"):
        combined_modules = {fallback}
        side = values.get("side")
        if side in {"sale", "purchase"}:
            combined_modules.add("sales" if side == "sale" else "purchase")
        pieces = path.strip("/").split("/")
        group = (
            ledger.execute("SELECT side FROM billing_groups WHERE id=?", (pieces[1],)).fetchone()
            if len(pieces) > 1
            else None
        )
        if group:
            # The actual object determines authority; a forged query-side may
            # add a requirement but cannot replace the source side.
            actual = "sales" if group[0] == "sale" else "purchase"
            combined_modules = (
                {actual} if not params.get("side") and not side else combined_modules | {actual}
            )
        columns = values.get("_columns", {})
        raw_ids = columns.get("line_invoice_id", []) if isinstance(columns, dict) else []
        if not isinstance(raw_ids, list) or len(raw_ids) > 50 or len(params.get("selected", "")) > 1850:
            raise security.AccessDenied("Maksimal50 invoice dalam konsolidasi.")
        identities = list(raw_ids)
        identities += params.get("selected", "").split(",") if params.get("selected") else []
        if len(identities) > 50:
            raise security.AccessDenied("Maksimal50 invoice dalam konsolidasi.")
        for identity in identities:
            invoice = ledger.execute("SELECT side FROM trade_documents WHERE id=?", (identity,)).fetchone()
            if invoice:
                combined_modules.add("sales" if invoice[0] == "sale" else "purchase")
        return combined_modules
    if path.startswith("/history/contacts/"):
        if "/documents" not in path:
            return {"masters"}
        return {
            "masters",
            "accounting"
            if params.get("source") == "ledger"
            else "purchase"
            if params.get("side") == "purchase"
            else "sales",
        }
    if not path.startswith(("/trade", "/shipping")):
        return {fallback}
    modules: set[str] = set()
    side = values.get("side") or params.get("side")
    if isinstance(side, str) and side in {"sale", "purchase"}:
        modules.add("purchase" if side == "purchase" else "sales")
    parts = path.strip("/").split("/")
    candidates = [parts[1]] if len(parts) > 1 else []
    candidates += [
        str(values.get(name) or params.get(name))
        for name in [
            "invoice_id",
            "source_id",
            "document_id",
            "advance_id",
            "payment_id",
            "trade_document_id",
        ]
        if values.get(name) or params.get(name)
    ]
    columns = values.get("_columns", {})
    if isinstance(columns, dict):
        for column, items in columns.items():
            if column in {"line_invoice_id", "line_document_id", "line_source_id"} and isinstance(
                items, list
            ):
                candidates += [str(item) for item in items]
    for name, selected in values.items():
        if selected and name.startswith(("doc_", "alloc_")):
            candidates.append(name.split("_", 1)[1])
    for allocation in values.get("allocations", []) if isinstance(values.get("allocations"), list) else []:
        if isinstance(allocation, dict) and allocation.get("invoice_id"):
            candidates.append(str(allocation["invoice_id"]))
    if path == "/trade/bulk" and values.get("filters_json"):
        try:
            filters = json.loads(str(values["filters_json"]))
        except (ValueError, TypeError):
            raise security.AccessDenied("Filter otorisasi aksi massal tidak valid.") from None
        if not isinstance(filters, dict) or any(not isinstance(value, str) for value in filters.values()):
            raise security.AccessDenied("Filter otorisasi aksi massal tidak valid.")
        if filters.get("side") in {"sale", "purchase"}:
            modules.add("purchase" if filters["side"] == "purchase" else "sales")
    for candidate in candidates:
        row = ledger.execute("SELECT side FROM trade_documents WHERE id=?", (candidate,)).fetchone()
        if row:
            modules.add("purchase" if row["side"] == "purchase" else "sales")
    if path.startswith("/trade/schedules"):
        modules.add("purchase")
    for parameter in ["job_id", "schedule_id"]:
        if (
            values.get(parameter)
            and ledger.execute(
                "SELECT 1 FROM trade_schedules WHERE id=?", (str(values[parameter]),)
            ).fetchone()
        ):
            modules.add("purchase")
    return modules or {fallback}


def auth_html(title: str, content: str, error: str = "") -> str:
    message = f'<div class="alert error" role="alert">{views.h(error)}</div>' if error else ""
    return (
        '<!doctype html><html lang="id"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>'
        + views.h(title)
        + ' · Lajur</title><link rel="stylesheet" href="/static/app.css"><script defer src="/static/app.js"></script></head><body><main class="login-main">'
        + message
        + content
        + "</main></body></html>"
    )


class TenantApplication:
    def __init__(self, registry: Registry, port: int = 8873):
        self.registry = registry
        self.port = port
        self.hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}
        self.instance = secrets.token_hex(16)

    def __call__(self, env: dict[str, Any], start_response: Callable[..., Any]) -> Iterable[bytes]:
        with closing(self.registry.connection()) as conn:
            try:
                result = self.handle(conn, env)
                if isinstance(result, tuple):
                    app, company_env = result
                    return app(company_env, start_response)
            except security.AccessDenied as error:
                result = Response(
                    auth_html(
                        "Akses dibatasi",
                        views.page_heading("PERUSAHAAN", "Akses dibatasi", str(error)),
                        str(error),
                    ),
                    "403 Forbidden",
                )
            except (ac.ValidationError, ValueError, sqlite3.IntegrityError) as error:
                result = Response(
                    auth_html(
                        "Periksa permintaan",
                        views.page_heading(
                            "VALIDASI", "Permintaan tidak disimpan", "Periksa form dan coba lagi."
                        ),
                        str(error),
                    ),
                    "422 Unprocessable Content",
                )
        raw = result.body.encode() if isinstance(result.body, str) else result.body
        headers = [
            ("Content-Type", result.content_type),
            ("Content-Length", str(len(raw))),
            ("Cache-Control", "no-store"),
            ("X-Content-Type-Options", "nosniff"),
            ("Referrer-Policy", "same-origin"),
            ("X-Frame-Options", "DENY"),
            (
                "Content-Security-Policy",
                "default-src 'none'; script-src 'self'; connect-src 'self'; style-src 'self'; img-src 'self'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'",
            ),
        ]
        start_response(result.status, headers + result.headers)
        return [raw]

    def handle(
        self, conn: sqlite3.Connection, env: dict[str, Any]
    ) -> Response | tuple[Application, dict[str, Any]]:
        if env.get("HTTP_HOST", "") not in self.hosts:
            return Response("Host tidak diizinkan.", "400 Bad Request")
        path = str(env.get("PATH_INFO", "/"))
        method = str(env.get("REQUEST_METHOD", "GET"))
        if method not in {"GET", "POST"}:
            return Response("Metode tidak diizinkan.", "405 Method Not Allowed")
        if path == "/health":
            return Response(
                json.dumps(
                    {
                        "app": "lajur",
                        "version": "0.2.0",
                        "pid": __import__("os").getpid(),
                        "instance": self.instance,
                        "tenancy": "database-per-company",
                    }
                ),
                content_type="application/json",
            )
        if path.startswith("/static/") and method == "GET":
            name = path.removeprefix("/static/")
            if name not in {"app.css", "app.js", "favicon.svg", "bank-print.css", "live-profit.js"}:
                return Response("Tidak ditemukan.", "404 Not Found")
            mime = {
                "app.css": "text/css",
                "app.js": "application/javascript",
                "live-profit.js": "application/javascript",
                "favicon.svg": "image/svg+xml",
                "bank-print.css": "text/css",
            }[name]
            return Response((ROOT / "lajur/static" / name).read_bytes(), content_type=mime)
        params = {
            k: v[0]
            for k, v in parse_qs(
                str(env.get("QUERY_STRING", "")), keep_blank_values=True, max_num_fields=30
            ).items()
        }
        try:
            cookies = SimpleCookie(str(env.get("HTTP_COOKIE", "")))
        except CookieError:
            return Response("Cookie tidak valid.", "400 Bad Request")
        token = cookies["lajur_session"].value if "lajur_session" in cookies else ""
        current = security.session(conn, token)
        identity = (
            conn.execute("SELECT * FROM users WHERE id=? AND active=1", (current["user_id"],)).fetchone()
            if current
            else None
        )
        csrf = current["csrf"] if current else ""
        central_route = path in {"/login", "/logout", "/companies/switch", "/company/users", "/company/roles"}
        values: dict[str, str] = {}
        if method == "POST" and central_route:
            if env.get("HTTP_ORIGIN") and env["HTTP_ORIGIN"] not in {f"http://{h}" for h in self.hosts}:
                raise security.AccessDenied("Origin tidak diizinkan.")
            if str(env.get("CONTENT_TYPE", "")).split(";")[0] != "application/x-www-form-urlencoded":
                return Response("Gunakan form aplikasi.", "415 Unsupported Media Type")
            length = int(env.get("CONTENT_LENGTH") or 0)
            if not 0 <= length <= 65536:
                return Response("Form terlalu besar.", "413 Content Too Large")
            columns = parse_qs(
                env["wsgi.input"].read(length).decode(), keep_blank_values=True, max_num_fields=100
            )
            if any(len(v) != 1 for v in columns.values()):
                raise ac.ValidationError("Field berulang tidak valid.")
            values = {k: v[0] for k, v in columns.items()}
            if not csrf or not secrets.compare_digest(csrf.encode(), values.get("csrf", "").encode()):
                raise security.AccessDenied("CSRF tidak valid. Muat ulang form.")
        if path == "/login":
            if identity:
                return redirect("/")
            if method == "GET":
                extra = []
                if not current:
                    token, csrf = security.new_session(conn)
                    extra.append(Application.cookie(token))
                return Response(auth_html("Masuk", views.login(csrf)), headers=extra)
            try:
                with transaction(conn):
                    person = security.authenticate(
                        conn,
                        values.get("email", ""),
                        values.get("password", ""),
                        str(env.get("REMOTE_ADDR", "local")),
                    )
                    if person:
                        memberships = self.registry.memberships(conn, person["id"])
                        if not memberships:
                            raise security.AccessDenied("Tidak ada membership perusahaan aktif.")
                        conn.execute("DELETE FROM sessions WHERE token_hash=?", (security.digest(token),))
                        new_token, _ = security.new_session(conn, person["id"])
                        conn.execute(
                            "INSERT INTO session_companies VALUES(?,?)",
                            (security.digest(new_token), memberships[0]["company_id"]),
                        )
                if not person:
                    return Response(
                        auth_html("Masuk", views.login(csrf), "Email atau kata sandi tidak sesuai."),
                        "401 Unauthorized",
                    )
                response = redirect("/")
                response.headers.append(Application.cookie(new_token))
                return response
            except security.AccessDenied as error:
                return Response(auth_html("Masuk", views.login(csrf), str(error)), "429 Too Many Requests")
        if not identity or not current:
            return redirect("/login") if method == "GET" else Response("Silakan masuk.", "401 Unauthorized")
        if path == "/logout" and method == "POST":
            with transaction(conn):
                audit(conn, identity["id"], "logout", "user", identity["id"], {})
                conn.execute("DELETE FROM sessions WHERE token_hash=?", (current["token_hash"],))
            response = redirect("/login")
            response.headers.append(
                ("Set-Cookie", "lajur_session=; Path=/; HttpOnly; SameSite=Strict; Max-Age=0")
            )
            return response
        active = conn.execute(
            "SELECT company_id FROM session_companies WHERE token_hash=?", (current["token_hash"],)
        ).fetchone()
        membership = self.registry.membership(conn, identity["id"], active[0]) if active else None
        if path == "/companies/switch" and method == "POST":
            selected = self.registry.membership(conn, identity["id"], values.get("company_id", ""))
            if not selected:
                raise security.AccessDenied("Anda bukan anggota aktif perusahaan tersebut.")
            with transaction(conn):
                conn.execute("DELETE FROM sessions WHERE token_hash=?", (current["token_hash"],))
                new_token, _ = security.new_session(conn, identity["id"])
                conn.execute(
                    "INSERT INTO session_companies VALUES(?,?)",
                    (security.digest(new_token), selected["company_id"]),
                )
                audit(conn, identity["id"], "company.switched", "company", selected["company_id"], {})
            response = redirect("/")
            response.headers.append(Application.cookie(new_token))
            return response
        if path == "/companies" and method == "GET":
            cards = ""
            for item in self.registry.memberships(conn, identity["id"]):
                cards += (
                    '<section class="panel editor"><h2>'
                    + views.h(item["company_name"])
                    + "</h2><p>Peran perusahaan: "
                    + views.h(item["role_name"])
                    + '</p><form method="post" action="/companies/switch">'
                    + views.hidden(csrf)
                    + '<input type="hidden" name="company_id" value="'
                    + views.h(item["company_id"])
                    + '"><button class="button primary" type="submit">Buka perusahaan</button></form></section>'
                )
            return Response(
                auth_html(
                    "Perusahaan Anda",
                    '<section><a class="brand" href="/">Lajur.</a><h1>Perusahaan Anda</h1><p>Hak akses diperiksa terpisah untuk setiap membership.</p>'
                    + cards
                    + "</section>",
                )
            )
        if not membership:
            raise security.AccessDenied("Membership perusahaan aktif sudah dicabut. Pilih perusahaan lain.")
        if params.get("company_id") and params["company_id"] != membership["company_id"]:
            raise security.AccessDenied("Perusahaan ditentukan oleh sesi tervalidasi, bukan parameter URL.")
        company = conn.execute("SELECT * FROM companies WHERE id=?", (membership["company_id"],)).fetchone()
        path_to_ledger = self.registry.ledger_path(company)
        with closing(connect(path_to_ledger)) as ledger:
            self.registry.sync_session(ledger, identity, membership, current)
        if path in {"/company/users", "/company/roles"}:
            return self.manage_members(conn, path, method, identity, membership, csrf, values)

        def authorize_domain(
            ledger: sqlite3.Connection,
            request_method: str,
            request_path: str,
            request_params: dict[str, str],
            request_values: dict[str, Any],
        ) -> None:
            if request_values.get("company_id") and request_values["company_id"] != membership["company_id"]:
                raise security.AccessDenied("Perusahaan tidak boleh diganti melalui payload transaksi.")
            for required_module in required_modules(ledger, request_path, request_params, request_values):
                self.registry.authorize(membership, required_module, request_method == "POST")

        child_env = dict(env)
        child_env["lajur.authorize"] = authorize_domain
        return Application(path_to_ledger, self.port), child_env

    def manage_members(
        self,
        conn: sqlite3.Connection,
        path: str,
        method: str,
        identity: sqlite3.Row,
        membership: sqlite3.Row,
        csrf: str,
        values: dict[str, str],
    ) -> Response:
        self.registry.authorize(membership, "users", method == "POST")
        if membership["base_role"] != "owner":
            raise security.AccessDenied(
                "Hanya pemilik pada perusahaan ini yang dapat mengelola anggota/peran."
            )
        company_id = membership["company_id"]
        if method == "POST":
            with transaction(conn):
                if path == "/company/roles":
                    name = ac.text(values.get("name", ""), "Nama peran", 60)
                    if name in {"owner", "accountant", "viewer"}:
                        raise ac.ValidationError("Peran sistem tidak dapat ditulis ulang.")
                    reads = [x.strip() for x in values.get("read_modules", "").split(",") if x.strip()]
                    writes = [x.strip() for x in values.get("write_modules", "").split(",") if x.strip()]
                    if not set(reads + writes).issubset(MODULES):
                        raise ac.ValidationError("Nama modul izin tidak valid.")
                    base = values.get("base_role", "accountant")
                    if base not in {"accountant", "viewer"} or (base == "viewer" and writes):
                        raise ac.ValidationError("Peran dasar tidak sesuai izin tulis.")
                    conn.execute(
                        "INSERT INTO company_roles VALUES(?,?,?,?) ON CONFLICT(company_id,name) DO UPDATE SET base_role=excluded.base_role,permissions_json=excluded.permissions_json",
                        (company_id, name, base, json.dumps({"read": reads, "write": writes})),
                    )
                    audit(
                        conn,
                        identity["id"],
                        "role.updated",
                        "company",
                        company_id,
                        {"role": name, "read": reads, "write": writes},
                    )
                else:
                    email = ac.text(values.get("email", ""), "Email", 254).lower()
                    role = values.get("role", "viewer")
                    if not conn.execute(
                        "SELECT 1 FROM company_roles WHERE company_id=? AND name=?", (company_id, role)
                    ).fetchone():
                        raise ac.ValidationError("Peran bukan milik perusahaan ini.")
                    person = conn.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
                    if not person:
                        if "@" not in email:
                            raise ac.ValidationError("Email tidak valid.")
                        user_id = uid()
                        hashed = security.password_hash(values.get("password", ""))
                        conn.execute(
                            "INSERT INTO users VALUES(?,?,?,?,1,?)",
                            (user_id, email, ac.text(values.get("name", ""), "Nama"), hashed, now()),
                        )
                    else:
                        user_id = person["id"]
                    old = conn.execute(
                        "SELECT * FROM memberships WHERE company_id=? AND user_id=?", (company_id, user_id)
                    ).fetchone()
                    active_member = 0 if values.get("active") == "0" else 1
                    if old and old["role_name"] == "owner" and (role != "owner" or not active_member):
                        count = conn.execute(
                            "SELECT COUNT(*) FROM memberships WHERE company_id=? AND role_name='owner' AND active=1",
                            (company_id,),
                        ).fetchone()[0]
                        if count <= 1:
                            raise ac.ValidationError("Perusahaan harus memiliki minimal satu pemilik aktif.")
                    conn.execute(
                        "INSERT INTO memberships VALUES(?,?,?,?,?) ON CONFLICT(user_id,company_id) DO UPDATE SET role_name=excluded.role_name,active=excluded.active",
                        (user_id, company_id, role, active_member, now()),
                    )
                    audit(
                        conn,
                        identity["id"],
                        "membership.updated",
                        "company",
                        company_id,
                        {"user_id": user_id, "role": role, "active": active_member},
                    )
            return redirect(path)
        members = conn.execute(
            "SELECT u.name,u.email,m.role_name,m.active FROM memberships m JOIN users u ON u.id=m.user_id WHERE m.company_id=? ORDER BY u.name",
            (company_id,),
        ).fetchall()
        roles = conn.execute(
            "SELECT * FROM company_roles WHERE company_id=? ORDER BY name", (company_id,)
        ).fetchall()
        content = '<section><a href="/">← Kembali ke pembukuan</a>' + views.page_heading(
            "MEMBERSHIP PERUSAHAAN",
            membership["company_name"],
            "Tidak ada peran global yang memberi akses ke perusahaan lain.",
        )
        content += views.table(
            ["Nama", "Email", "Peran", "Aktif"],
            [
                [views.h(x["name"]), views.h(x["email"]), views.h(x["role_name"]), views.h(x["active"])]
                for x in members
            ],
        )
        content += (
            '<form class="panel editor" method="post" action="/company/users">'
            + views.hidden(csrf)
            + "<h2>Tambah / atur anggota lokal</h2>"
            + views.input_field("Email", "email", type_="email")
            + views.input_field("Nama (pengguna baru)", "name", required=False)
            + views.input_field(
                "Password lokal baru (pengguna baru, minimal 12 karakter)",
                "password",
                type_="password",
                required=False,
            )
            + views.select("Peran perusahaan", "role", [(r["name"], r["name"]) for r in roles])
            + views.select("Status membership", "active", [("1", "Aktif"), ("0", "Nonaktif")], "1")
            + '<button class="button primary" type="submit">Simpan membership</button><p>Tidak mengirim undangan/email. Password pengguna yang sudah ada tidak diubah oleh form ini.</p></form>'
        )
        content += (
            '<form class="panel editor" method="post" action="/company/roles">'
            + views.hidden(csrf)
            + "<h2>Peran perusahaan khusus</h2>"
            + views.input_field("Nama peran", "name")
            + views.select("Peran dasar", "base_role", [("accountant", "Akuntan"), ("viewer", "Peninjau")])
            + views.input_field("Modul baca (pisahkan koma)", "read_modules", ",".join(sorted(MODULES)))
            + views.input_field("Modul tulis (pisahkan koma)", "write_modules", required=False)
            + '<button class="button primary" type="submit">Simpan peran</button><p>Modul: '
            + views.h(", ".join(sorted(MODULES)))
            + "</p></form>"
            + views.table(
                ["Peran", "Dasar", "Izin"],
                [
                    [views.h(r["name"]), views.h(r["base_role"]), views.h(r["permissions_json"])]
                    for r in roles
                ],
            )
            + "</section>"
        )
        return Response(auth_html("Anggota & peran", content))
