#!/usr/bin/env python3
from __future__ import annotations

import argparse
import getpass
import importlib
import logging
import os
import signal
import sqlite3
import sys
import tempfile
import threading
from pathlib import Path
from socketserver import ThreadingMixIn
from types import FrameType
from typing import Any
from wsgiref.simple_server import WSGIRequestHandler, WSGIServer, make_server

from lajur import accounting as ac
from lajur.db import DEFAULT_DB, audit, connect, initialize, transaction
from lajur.security import password_hash
from lajur.seed import seed
from lajur.web import Application


class LocalServer(ThreadingMixIn, WSGIServer):
    daemon_threads = True


class LocalRequestHandler(WSGIRequestHandler):
    def log_request(self, code: int | str = "-", size: int | str = "-") -> None:
        # Requests carrying credentials in a rejected query must not leak to
        # the local access log. Omit every query, not only known secret keys.
        path = self.path.split("?", 1)[0]
        path = "".join(char if 32 <= ord(char) < 127 else "?" for char in path)
        self.log_message('"%s %s %s" %s %s', self.command, path, self.request_version, str(code), str(size))


def request_stop(_number: int, _frame: FrameType | None) -> None:
    raise KeyboardInterrupt


def main() -> None:
    os.umask(0o077)
    parser = argparse.ArgumentParser(description="Lajur — akuntansi lokal, data sintetis saja")
    parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("init", help="Buat database sintetis; tidak mengubah database yang sudah diisi")
    serve = sub.add_parser("serve")
    serve.add_argument("--port", type=int, default=8873)
    serve.add_argument(
        "--no-local-jobs",
        action="store_true",
        help="Nonaktifkan pemroses jadwal pembelian lokal pada proses ini.",
    )
    serve.add_argument(
        "--fixture-only",
        action="store_true",
        help="Isolated single-company test fixture; not commercial mode",
    )
    create = sub.add_parser("create-user")
    create.add_argument("--email", required=True)
    create.add_argument("--name", required=True)
    create.add_argument("--role", choices=["owner", "accountant", "viewer"], required=True)
    create.add_argument("--company", help="Company ID required for local membership provisioning")
    reset = sub.add_parser("reset-password")
    reset.add_argument("--email", required=True)
    sub.add_parser("check", help="Bangun DB sementara dan periksa integritas serta laporan")
    sub.add_parser("companies", help="Daftar perusahaan untuk provisioning OS lokal")
    args = parser.parse_args()
    if args.command == "init":
        initialize(args.db)
        with connect(args.db) as conn:
            created = seed(conn, args.db.parent / "initial-owner.txt")
        from lajur.tenancy import initialize_registry

        initialize_registry(args.db.parent, bootstrap=args.db)
        print("Database sintetis dibuat." if created else "Database sudah terisi; tidak di-reset.")
        print(f"Database: {args.db}")
        print(f"Kredensial pemilik awal: {args.db.parent / 'initial-owner.txt'} (lokal, izin 0600)")
    elif args.command == "check":
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "check.sqlite3"
            initialize(path)
            with connect(path) as conn:
                seed(conn)
                assert conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
                assert not conn.execute("PRAGMA foreign_key_check").fetchall()
                trial = ac.trial_balance(conn, "2020-01-01", "2026-12-31")
                assert sum(x["closing"] for x in trial) == 0
                assert sum(x["debit"] for x in trial) == sum(x["credit"] for x in trial)
        print("PASS · schema, seed sintetis, integrity_check, foreign_key_check, neraca saldo")
    elif args.command in {"create-user", "reset-password"}:
        if (args.db.parent / "postgres-runtime.json").exists() or (
            args.db.parent / "django-identity.sqlite3"
        ).exists():
            sys.exit(
                "Identitas native aktif. Kelola anggota di /company/users; reset native memakai django_manage.py changepassword <email>."
            )
        password = getpass.getpass("Kata sandi baru (min. 12 karakter): ")
        if password != getpass.getpass("Ulangi kata sandi: "):
            sys.exit("Kata sandi tidak cocok.")
        from lajur.tenancy import initialize_registry

        registry = initialize_registry(args.db.parent, bootstrap=args.db)
        with registry.connection() as conn, transaction(conn):
            if args.command == "create-user":
                if (
                    not args.company
                    or not conn.execute(
                        "SELECT 1 FROM companies WHERE id=? AND active=1", (args.company,)
                    ).fetchone()
                ):
                    sys.exit("Pilih --company ID aktif; lihat manage.py companies.")
                from lajur.db import now, uid

                person = conn.execute(
                    "SELECT id FROM users WHERE email=?", (args.email.lower().strip(),)
                ).fetchone()
                created_id = person["id"] if person else uid()
                if not person:
                    conn.execute(
                        "INSERT INTO users VALUES(?,?,?,?,1,?)",
                        (created_id, args.email.lower().strip(), args.name, password_hash(password), now()),
                    )
                conn.execute(
                    "INSERT INTO memberships VALUES(?,?,?,1,?) ON CONFLICT(user_id,company_id) DO UPDATE SET role_name=excluded.role_name,active=1",
                    (created_id, args.company, args.role, now()),
                )
                audit(
                    conn,
                    None,
                    "membership.created.cli",
                    "company",
                    args.company,
                    {"user_id": created_id, "role": args.role},
                )
            else:
                person = conn.execute("SELECT id FROM users WHERE email=?", (args.email.lower(),)).fetchone()
                if not person:
                    sys.exit("Pengguna tidak ditemukan.")
                conn.execute(
                    "UPDATE users SET password_hash=? WHERE id=?", (password_hash(password), person["id"])
                )
                conn.execute("DELETE FROM sessions WHERE user_id=?", (person["id"],))
                audit(conn, None, "password.reset.cli", "user", person["id"], {})
        print("Pengguna diperbarui. Tidak ada kredensial dikirim ke layanan eksternal.")
    elif args.command == "companies":
        from lajur.tenancy import initialize_registry

        registry = initialize_registry(args.db.parent, bootstrap=args.db)
        with registry.connection() as conn:
            for company in conn.execute("SELECT id,name FROM companies WHERE active=1 ORDER BY name"):
                print(company["id"] + "  " + company["name"])
    elif args.command == "serve":
        if not args.fixture_only and args.db.name != "lajur.sqlite3":
            sys.exit(
                "Runtime native memakai direktori state dengan nama snapshot lajur.sqlite3; gunakan nama itu atau --fixture-only untuk fixture tunggal."
            )
        if not args.db.exists():
            sys.exit("Jalankan python3 manage.py init terlebih dahulu.")
        if not 1024 <= args.port <= 65535:
            sys.exit("Port harus 1024–65535.")
        initialize(args.db)
        logging.basicConfig(level=logging.INFO)
        app: Any
        if args.fixture_only:
            app = Application(args.db, args.port)
        else:
            from scripts.native_runtime import application

            app = application(args.db.parent)
        with make_server(
            "127.0.0.1", args.port, app, server_class=LocalServer, handler_class=LocalRequestHandler
        ) as server:
            stopped = threading.Event()
            worker: threading.Thread | None = None
            if not args.fixture_only and not args.no_local_jobs:
                from django.conf import settings  # type: ignore[import-untyped]

                jobs = importlib.import_module("django_runtime.local_jobs")

                settings.LAJUR_LOCAL_JOBS_ENABLED = True
                worker = threading.Thread(
                    target=jobs.worker_loop,
                    args=(stopped,),
                    kwargs={"interval": 60},
                    daemon=True,
                    name="lajur-local-jobs",
                )
                worker.start()
            signal.signal(signal.SIGTERM, request_stop)
            print(f"Lajur lokal: http://127.0.0.1:{args.port} (hanya loopback)", flush=True)
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                print("\nServer dihentikan.")
            finally:
                stopped.set()
                server.server_close()
                if worker:
                    worker.join(timeout=5)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, sqlite3.IntegrityError) as error:
        sys.exit(str(error))
