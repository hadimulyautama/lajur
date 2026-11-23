"""Own-project, Unix-socket-only PostgreSQL lifecycle and synthetic ledger migration."""
# ruff: noqa: S603
# Fixed local PostgreSQL binaries, validated owned directories, argv only; no shell or remote DSN.

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shlex
import shutil
import sqlite3
import subprocess
from pathlib import Path
from typing import Any
from uuid import UUID

import psycopg

from lajur.db import ROOT
from lajur.postgres_store import (
    BOOTSTRAP_ROLE,
    _parameters,
    import_company,
    install_schema,
    runtime_config,
    write_runtime_config,
)


def initialize_runtime(storage_root: Path) -> dict[str, Any]:
    os.umask(0o077)
    storage_root = storage_root.resolve()
    storage_root.mkdir(parents=True, exist_ok=True, mode=0o700)
    runtime = storage_root / "postgres"
    runtime.mkdir(exist_ok=True, mode=0o700)
    data, log = runtime / "data", runtime / "server.log"
    digest = hashlib.sha256(str(storage_root).encode()).hexdigest()[:14]
    socket = Path("/tmp") / ("lajur-pg-" + digest)  # noqa: S108 — 0700 + owner/symlink checks below.
    socket.mkdir(exist_ok=True, mode=0o700)
    if socket.is_symlink() or socket.stat().st_uid != os.getuid() or socket.stat().st_mode & 0o077:
        raise ValueError("Socket directory must be private and owned by this OS user")
    binaries = Path(shutil.which("pg_ctl") or "").parent
    if not (binaries / "initdb").is_file():
        binaries = Path("/opt/homebrew/opt/postgresql@18/bin")
    if not (binaries / "initdb").is_file():
        raise RuntimeError("PostgreSQL binaries are unavailable")
    config = {
        "format": "lajur-postgres-runtime-v1",
        "host": str(socket),
        "port": 55447,
        "dbname": "postgres",
        "data_dir": str(data),
        "binaries": str(binaries),
        "sources": {},
    }
    path = storage_root / "postgres-runtime.json"
    if path.exists():
        previous = runtime_config(storage_root)
        if previous["data_dir"] != str(data) or previous["host"] != str(socket):
            raise ValueError("Existing runtime config does not belong to this storage root")
        config.update(previous)
    environment = {key: value for key, value in os.environ.items() if not key.startswith("PG")}
    if not data.exists():
        result = subprocess.run(
            [
                str(binaries / "initdb"),
                "-D",
                str(data),
                "--auth-local=trust",
                "--auth-host=reject",
                "--username=" + BOOTSTRAP_ROLE,
                "--encoding=UTF8",
                "--no-locale",
            ],
            capture_output=True,
            text=True,
            env=environment,
            timeout=60,
            check=False,
        )  # noqa: S603
        if result.returncode:
            raise RuntimeError("Private PostgreSQL initialization failed: " + result.stderr)
    elif not (data / "PG_VERSION").exists():
        raise ValueError("Refusing to overwrite a non-PostgreSQL directory")
    status = subprocess.run(
        [str(binaries / "pg_ctl"), "-D", str(data), "status"],
        capture_output=True,
        env=environment,
        check=False,
    )  # noqa: S603
    if status.returncode:
        options = shlex.join(
            [
                "-c",
                "listen_addresses=",
                "-c",
                "unix_socket_directories=" + str(socket),
                "-c",
                "unix_socket_permissions=0700",
                "-c",
                "port=" + str(config["port"]),
                "-c",
                "max_connections=80",
            ]
        )
        result = subprocess.run(
            [str(binaries / "pg_ctl"), "-D", str(data), "-l", str(log), "-o", options, "-w", "start"],
            capture_output=True,
            text=True,
            env=environment,
            timeout=30,
            check=False,
        )  # noqa: S603
        if result.returncode:
            raise RuntimeError("Private PostgreSQL start failed: " + result.stderr + result.stdout)
    write_runtime_config(storage_root, config)
    with psycopg.connect(**_parameters(config, BOOTSTRAP_ROLE)) as connection:
        listener = connection.execute("SHOW listen_addresses").fetchone()
        if not listener or listener[0] != "":
            raise RuntimeError("Refusing a PostgreSQL listener that is not Unix-socket-only")
    installed = install_schema(config)
    config["schema_scripts"] = [
        hashlib.sha256(path.read_bytes()).hexdigest()
        for path in [ROOT / "lajur/schema.sql", *sorted((ROOT / "lajur/migrations").glob("*.sql"))]
    ]
    write_runtime_config(storage_root, config)
    return {"status": "ready", "storage_root": str(storage_root), "socket_only": True, **installed}


def stop_runtime(storage_root: Path) -> None:
    storage_root = storage_root.resolve()
    config = runtime_config(storage_root)
    if Path(config["data_dir"]).resolve() != storage_root / "postgres" / "data":
        raise ValueError("Refusing to stop a cluster outside this storage root")
    result = subprocess.run(
        [str(Path(config["binaries"]) / "pg_ctl"), "-D", config["data_dir"], "-w", "-m", "fast", "stop"],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )  # noqa: S603
    if (
        result.returncode
        and "no server running" not in result.stderr
        and "does not exist" not in result.stderr
    ):
        raise RuntimeError("Private PostgreSQL stop failed: " + result.stderr)


def create_company(company_id: str, storage_root: Path, name: str = "Perusahaan Sintetis") -> dict[str, Any]:
    """Initialize generated synthetic defaults, then copy them to actual PostgreSQL."""
    from lajur.db import connect, initialize
    from lajur.seed import seed

    company_id = str(UUID(company_id))
    fixture_dir = storage_root / "postgres" / "generated-fixtures"
    fixture_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
    fixture = fixture_dir / (company_id + ".sqlite3")
    initialize(fixture)
    with connect(fixture) as connection:
        seed(connection)
        connection.execute("UPDATE company SET name=? WHERE id=1", (name,))
    return import_company(fixture, company_id, storage_root)


def migrate_workspace(storage_root: Path, registry_path: Path | None = None) -> list[dict[str, Any]]:
    registry_path = registry_path or storage_root / "identity.sqlite3"
    if not registry_path.is_file():
        raise ValueError("Synthetic workspace registry not found; pass an explicit trusted registry path")
    registry = sqlite3.connect(f"file:{registry_path.resolve()}?mode=ro", uri=True)
    registry.row_factory = sqlite3.Row
    results = []
    try:
        for company in registry.execute("SELECT * FROM companies ORDER BY id"):
            source = (registry_path.parent / company["storage_key"]).resolve()
            if not source.is_relative_to(registry_path.parent.resolve()) or not source.is_file():
                raise ValueError("Registry contains an invalid synthetic ledger path")
            results.append(import_company(source, company["id"], storage_root))
    finally:
        registry.close()
    return results


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["start", "stop", "status", "migrate", "new-synthetic"])
    parser.add_argument("--root", type=Path, default=ROOT / ".local" / "workspace")
    parser.add_argument("--registry", type=Path)
    parser.add_argument("--company")
    args = parser.parse_args()
    if args.action == "start":
        print(json.dumps(initialize_runtime(args.root)))
    elif args.action == "stop":
        stop_runtime(args.root)
        print("Owned PostgreSQL runtime stopped; data preserved")
    elif args.action == "migrate":
        print(json.dumps(migrate_workspace(args.root, args.registry)))
    elif args.action == "new-synthetic":
        if not args.company:
            parser.error("--company UUID required")
        print(json.dumps(create_company(args.company, args.root)))
    else:
        config = runtime_config(args.root)
        with psycopg.connect(**_parameters(config, BOOTSTRAP_ROLE)) as connection:
            version = connection.execute("SHOW server_version").fetchone()
            listener = connection.execute("SHOW listen_addresses").fetchone()
            print(
                json.dumps(
                    {
                        "server": version[0] if version else "unknown",
                        "listen_addresses": listener[0] if listener else "unknown",
                        "socket_only": True,
                    }
                )
            )


if __name__ == "__main__":
    main()
