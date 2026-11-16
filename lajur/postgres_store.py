"""Actual company-scoped PostgreSQL ledger store for the existing domain services.

SQL compatibility is deliberately limited to the repository's parsed SQLite SQL
surface. The HTTP boundary supplies a membership-validated company UUID; no query
or payload can choose a second context on an existing connection.
"""

# ruff: noqa: S608
# SQLite identifiers below come only from the repository-owned schema snapshot;
# PostgreSQL identifiers are composed with psycopg.sql.Identifier.
from __future__ import annotations

import fcntl
import hashlib
import json
import os
import re
import sqlite3
import tempfile
from collections.abc import Iterator, Mapping, Sequence
from contextlib import closing
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Any
from uuid import UUID

import psycopg
import sqlglot
from psycopg import sql
from psycopg.pq import TransactionStatus
from sqlglot import exp

APP_ROLE = "lajur_ledger_app"
OWNER_ROLE = "lajur_ledger_owner"
IDENTITY_ROLE = "lajur_identity"
RESOLVER_ROLE = "lajur_context_resolver"
BOOTSTRAP_ROLE = "lajur_bootstrap"
SCHEMA = "ledger"


@dataclass
class TableSpec:
    name: str
    columns: list[dict[str, Any]]
    primary: list[str]
    unique: list[list[tuple[str, str]]]
    unique_predicates: list[str | None]
    foreign: list[dict[str, Any]]
    checks: list[str]
    source_sql: str
    indexes: list[dict[str, Any]]


def _checks(source: str) -> list[str]:
    result = []
    position = 0
    while match := re.search(r"\bCHECK\s*\(", source[position:], re.I):
        start = position + match.end()
        depth, quote, index = 1, "", start
        while depth:
            char = source[index]
            if quote:
                if char == quote:
                    if index + 1 < len(source) and source[index + 1] == quote:
                        index += 1
                    else:
                        quote = ""
            elif char in "'\"":
                quote = char
            elif char == "(":
                depth += 1
            elif char == ")":
                depth -= 1
            index += 1
        result.append(source[start : index - 1])
        position = index
    return result


def schema_snapshot() -> tuple[dict[str, TableSpec], list[dict[str, str]], dict[str, list[tuple[Any, ...]]]]:
    """Build the complete current source schema without opening a business database."""
    from .db import initialize

    with tempfile.TemporaryDirectory(prefix="lajur-pg-schema-") as temporary:
        path = Path(temporary) / "schema.sqlite3"
        initialize(path)
        connection = sqlite3.connect(path)
        connection.row_factory = sqlite3.Row
        # The workspace registry binds this auxiliary identity table at company
        # creation; it is part of the actual runtime contract, not baseline DDL.
        connection.execute(
            "CREATE TABLE IF NOT EXISTS tenant_metadata(key TEXT PRIMARY KEY,value TEXT NOT NULL)"
        )
        tables, defaults = {}, {}
        try:
            for source in connection.execute(
                "SELECT name,sql FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY rowid"
            ):
                name = source["name"]
                columns = [dict(row) for row in connection.execute(f'PRAGMA table_info("{name}")')]
                primary = [row["name"] for row in sorted(columns, key=lambda row: row["pk"]) if row["pk"]]
                unique, unique_predicates, indexes = [], [], []
                for index in connection.execute(f'PRAGMA index_list("{name}")'):
                    if not index["unique"]:
                        index_columns = [
                            dict(row)
                            for row in connection.execute(f'PRAGMA index_xinfo("{index["name"]}")')
                            if row["key"]
                        ]
                        if not index_columns or any(row["name"] is None for row in index_columns):
                            raise ValueError("Unsupported expression index: " + index["name"])
                        index_source = connection.execute(
                            "SELECT sql FROM sqlite_master WHERE type='index' AND name=?", (index["name"],)
                        ).fetchone()[0]
                        partial = re.search(r"\bWHERE\s+(.+)$", index_source, re.S | re.I)
                        indexes.append(
                            {
                                "name": index["name"],
                                "columns": index_columns,
                                "predicate": partial.group(1) if partial else None,
                            }
                        )
                    if index["unique"] and index["origin"] != "pk":
                        unique.append(
                            [
                                (row["name"], row["coll"])
                                for row in connection.execute(f'PRAGMA index_xinfo("{index["name"]}")')
                                if row["key"]
                            ]
                        )
                        index_source = connection.execute(
                            "SELECT sql FROM sqlite_master WHERE type='index' AND name=?", (index["name"],)
                        ).fetchone()
                        partial = (
                            re.search(r"\bWHERE\s+(.+)$", index_source[0], re.S | re.I)
                            if index_source and index_source[0]
                            else None
                        )
                        unique_predicates.append(partial.group(1) if partial else None)
                foreign_groups: dict[int, dict[str, Any]] = {}
                for foreign in connection.execute(f'PRAGMA foreign_key_list("{name}")'):
                    group = foreign_groups.setdefault(
                        foreign["id"],
                        {
                            "table": foreign["table"],
                            "from": [],
                            "to": [],
                            "on_delete": foreign["on_delete"],
                            "on_update": foreign["on_update"],
                        },
                    )
                    group["from"].append(foreign["from"])
                    group["to"].append(foreign["to"])
                tables[name] = TableSpec(
                    name,
                    columns,
                    primary,
                    unique,
                    unique_predicates,
                    list(foreign_groups.values()),
                    _checks(source["sql"]),
                    source["sql"],
                    indexes,
                )
                defaults[name] = [tuple(row) for row in connection.execute(f'SELECT * FROM "{name}"')]
            triggers = [
                dict(row)
                for row in connection.execute(
                    "SELECT name,tbl_name,sql FROM sqlite_master WHERE type='trigger'"
                )
            ]
        finally:
            connection.close()
    return tables, triggers, defaults


def runtime_config(storage_root: Path) -> dict[str, Any]:
    path = storage_root.resolve() / "postgres-runtime.json"
    result = json.loads(path.read_text())
    if result.get("format") != "lajur-postgres-runtime-v1" or not Path(result["host"]).is_absolute():
        raise ValueError("Konfigurasi PostgreSQL lokal tidak valid.")
    return result


def _parameters(config: dict[str, Any], user: str) -> dict[str, Any]:
    return {
        "host": config["host"],
        "port": int(config["port"]),
        "dbname": config["dbname"],
        "user": user,
        "connect_timeout": 5,
        "application_name": "lajur-local",
    }


def connection_config(storage_root: Path) -> dict[str, Any]:
    config = runtime_config(storage_root)
    return {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": config["dbname"],
        "USER": IDENTITY_ROLE,
        "PASSWORD": "",
        "HOST": config["host"],
        "PORT": str(config["port"]),
        "CONN_MAX_AGE": 0,
        "OPTIONS": {"options": "-c search_path=public -c timezone=UTC"},
    }


def _value(value: Any) -> Any:
    if isinstance(value, Decimal) and value == value.to_integral_value():
        return int(value)
    if isinstance(value, UUID):
        return str(value)
    if isinstance(value, memoryview):
        return bytes(value)
    return value


class Row(Mapping[str, Any]):
    """sqlite.Row-compatible key and integer indexing with deterministic duplicate keys."""

    def __init__(self, names: list[str], values: Sequence[Any]):
        self._names = names
        self._values = tuple(_value(value) for value in values)
        self._lookup: dict[str, int] = {}
        for index, name in enumerate(names):
            self._lookup.setdefault(name, index)

    def __getitem__(self, key: str | int | slice) -> Any:
        return self._values[key] if isinstance(key, (int, slice)) else self._values[self._lookup[key]]

    def __iter__(self) -> Iterator[Any]:
        # sqlite.Row iteration yields values; dict(row) uses keys() + __getitem__.
        return iter(self._values)

    def __len__(self) -> int:
        return len(self._values)

    def keys(self) -> Any:
        return self._names


class Result:
    def __init__(self, rows: list[Row] | None = None, cursor: Any = None, hide_system: bool = True):
        self._rows = rows
        self._cursor = cursor
        self._index = 0
        self.rowcount = cursor.rowcount if cursor else len(rows or [])
        self.lastrowid = None
        self.hide_system = hide_system

    def _row(self, values: Any) -> Row | None:
        if values is None:
            return None
        names = [column.name for column in self._cursor.description]
        keep = [
            index
            for index, name in enumerate(names)
            if not self.hide_system or name not in {"company_id", "_lajur_rowid"}
        ]
        return Row([names[index] for index in keep], [values[index] for index in keep])

    def fetchone(self) -> Row | None:
        if self._rows is not None:
            if self._index >= len(self._rows):
                return None
            self._index += 1
            return self._rows[self._index - 1]
        return self._row(self._cursor.fetchone())

    def fetchall(self) -> list[Row]:
        if self._rows is not None:
            result = self._rows[self._index :]
            self._index = len(self._rows)
            return result
        return [row for values in self._cursor.fetchall() if (row := self._row(values)) is not None]

    def __iter__(self) -> Iterator[Row]:
        while (row := self.fetchone()) is not None:
            yield row


def _null_safe(source: str) -> str:
    # SQLite's general IS/IS NOT is null-safe equality; PostgreSQL IS requires a
    # keyword unless written IS [NOT] DISTINCT FROM.
    source = re.sub(
        r"\b(OLD|NEW)\.(\w+)\s+IS\s+NOT\s+(OLD|NEW)\.(\w+)",
        r"\1.\2 IS DISTINCT FROM \3.\4",
        source,
        flags=re.I,
    )
    return re.sub(
        r"\b(OLD|NEW)\.(\w+)\s+IS\s+(OLD|NEW)\.(\w+)", r"\1.\2 IS NOT DISTINCT FROM \3.\4", source, flags=re.I
    )


def translate_query(source: str) -> str:
    """Parse and transform only supported query ASTs, never interpolate values."""
    ignore = bool(re.match(r"\s*INSERT\s+OR\s+IGNORE\b", source, re.I))
    source = re.sub(r"\bINSERT\s+OR\s+IGNORE\b", "INSERT", _null_safe(source), flags=re.I)
    statements = sqlglot.parse(source, read="sqlite")
    if len(statements) != 1 or statements[0] is None:
        raise sqlite3.NotSupportedError("Exactly one domain SQL statement is required")
    expression = statements[0]
    if not isinstance(expression, (exp.Select, exp.Union, exp.Insert, exp.Update, exp.Delete)):
        raise sqlite3.NotSupportedError("SQL di luar kontrak domain PostgreSQL ditolak.")
    for column in list(expression.find_all(exp.Column)):
        if column.name.lower() == "rowid":
            replacement = exp.column("_lajur_rowid", table=column.table or None)
            if isinstance(column.parent, exp.Select):
                column.replace(exp.alias_(replacement, "rowid"))
            else:
                column.replace(replacement)
    for equality in list(expression.find_all(exp.EQ)):
        left, right = equality.this, equality.expression
        if isinstance(left, exp.Collate) or isinstance(right, exp.Collate):
            left = left.this if isinstance(left, exp.Collate) else left
            right = right.this if isinstance(right, exp.Collate) else right
            equality.set("this", exp.Lower(this=left.copy()))
            equality.set("expression", exp.Lower(this=right.copy()))
    for comparison in expression.find_all(exp.Is):
        if isinstance(comparison.this, exp.Placeholder) and isinstance(comparison.expression, exp.Null):
            comparison.set("this", exp.Cast(this=comparison.this.copy(), to=exp.DataType.build("TEXT")))
    for collate in list(expression.find_all(exp.Collate)):
        if str(collate.expression).upper() == "NOCASE":
            collate.replace(collate.this)
    for conflict in expression.find_all(exp.OnConflict):
        keys = [
            item.this if isinstance(item, exp.Ordered) else item
            for item in conflict.args.get("conflict_keys") or []
        ]
        if keys:
            conflict.set("conflict_keys", [exp.column("company_id"), *keys])
    for extraction in expression.find_all(exp.JSONExtractScalar):
        extraction.set("this", exp.Cast(this=extraction.this.copy(), to=exp.DataType.build("JSON")))
    for function in list(expression.find_all(exp.Anonymous)):
        if function.name.lower() == "json_each":
            if len(function.expressions) != 1 or not isinstance(function.parent, exp.Table):
                raise sqlite3.NotSupportedError("Only repository JSON-array expansion is supported")
            function_replacement = exp.Anonymous(
                this="json_array_elements_text",
                expressions=[exp.Cast(this=function.expressions[0].copy(), to=exp.DataType.build("JSON"))],
            )
            table = function.parent
            function.replace(function_replacement)
            if not table.args.get("alias"):
                table.set("alias", exp.TableAlias(this=exp.to_identifier("value")))
    for select in expression.find_all(exp.Select):
        group = select.args.get("group")
        if group:
            # Existing grouped reads select stable dimension expressions. Make
            # those explicit rather than rely on SQLite's permissive GROUP BY.
            present = {item.sql() for item in group.expressions}
            for item in select.expressions:
                value = item.this if isinstance(item, exp.Alias) else item
                if (
                    not value.find(exp.AggFunc)
                    and not isinstance(value, exp.Star)
                    and value.sql() not in present
                ):
                    group.append("expressions", value.copy())
                    present.add(value.sql())
    result = expression.sql(dialect="postgres")
    # sqlglot models SQLite OR IGNORE as a nonportable INSERT option; the
    # repository uses it exactly for do-nothing conflict semantics.
    if ignore:
        result += " ON CONFLICT DO NOTHING"
    if "%s" in result:
        # Literal percent signs must be escaped for psycopg's parameter grammar.
        result = re.sub(r"%(?!s)", "%%", result)
    return result


class CompanyConnection:
    def __init__(
        self, raw: psycopg.Connection[Any], company_id: str, storage_root: Path, specs: dict[str, TableSpec]
    ):
        self._connection, self.company_id, self.storage_root, self.specs = (
            raw,
            company_id,
            storage_root,
            specs,
        )
        self.row_factory = sqlite3.Row
        self._backend_pid = raw.info.backend_pid
        self._closed = False
        self._total_changes = 0

    @property
    def in_transaction(self) -> bool:
        return self._connection.info.transaction_status != TransactionStatus.IDLE

    def lock_company_writer(self) -> None:
        if not self.in_transaction:
            raise sqlite3.OperationalError("Company writer lock requires an active transaction")
        self._connection.execute(
            "SELECT pg_advisory_xact_lock(hashtextextended(%s, 727))", (self.company_id,)
        )

    @property
    def total_changes(self) -> int:
        # Like SQLite this is cumulative for the connection, including writes
        # later rolled back. Repository user triggers reject only; none perform
        # hidden secondary DML that would require trigger-side accounting.
        return self._total_changes

    def _metadata(self, statement: str) -> Result | None:
        text = statement.strip().rstrip(";")
        if re.fullmatch(
            r"CREATE\s+TABLE\s+IF\s+NOT\s+EXISTS\s+tenant_metadata\s*\(\s*key\s+TEXT\s+PRIMARY\s+KEY\s*,\s*value\s+TEXT\s+NOT\s+NULL\s*\)",
            text,
            re.I,
        ):
            # The owner installs this exact auxiliary identity contract for
            # every PG ledger; legacy fixture initialization may repeat it.
            if "tenant_metadata" not in self.specs:
                raise sqlite3.NotSupportedError("Tenant binding schema is not installed")
            self._connection.execute("SELECT key,value FROM ledger.tenant_metadata LIMIT 0")
            return Result([])
        if match := re.fullmatch(r"PRAGMA\s+query_only\s*=\s*(ON|OFF|1|0)", text, re.I):
            enabled = match.group(1).upper() in {"ON", "1"}
            self._connection.execute("SET default_transaction_read_only=" + ("on" if enabled else "off"))
            return Result([])
        if re.fullmatch(r"PRAGMA\s+database_list", text, re.I):
            config = runtime_config(self.storage_root)
            filename = config.get("sources", {}).get(self.company_id) or str(
                self.storage_root / "company-files" / self.company_id / "ledger.sqlite3"
            )
            return Result([Row(["seq", "name", "file"], [0, "main", filename])])
        if match := re.fullmatch(r'PRAGMA\s+foreign_key_list\(["\']?(\w+)["\']?\)', text, re.I):
            spec = self.specs.get(match.group(1))
            if not spec:
                return Result([])
            rows = []
            for index, foreign in enumerate(spec.foreign):
                for sequence, (origin, target) in enumerate(zip(foreign["from"], foreign["to"], strict=True)):
                    rows.append(
                        Row(
                            ["id", "seq", "table", "from", "to", "on_update", "on_delete", "match"],
                            [
                                index,
                                sequence,
                                foreign["table"],
                                origin,
                                target,
                                foreign["on_update"],
                                foreign["on_delete"],
                                "NONE",
                            ],
                        )
                    )
            return Result(rows)
        if re.fullmatch(r"PRAGMA\s+foreign_key_check", text, re.I):
            # All actual FKs are validated and immediate by default; import
            # deferral is checked at COMMIT. No SQLite-file test is claimed.
            return Result([])
        if re.fullmatch(r"PRAGMA\s+integrity_check", text, re.I):
            self._connection.execute("SELECT 1 FROM ledger.company LIMIT 1").fetchall()
            return Result([Row(["integrity_check"], ["ok"])])
        return None

    def execute(self, statement: str, parameters: Sequence[Any] = ()) -> Result:
        metadata = self._metadata(statement)
        if metadata is not None:
            return metadata
        command = statement.strip().rstrip(";")
        try:
            if re.fullmatch(r"BEGIN(?:\s+IMMEDIATE)?", command, re.I):
                self._connection.execute("BEGIN")
                self._connection.execute(
                    "SELECT pg_advisory_xact_lock(hashtextextended(%s, 727))", (self.company_id,)
                )
                return Result([])
            if re.fullmatch(
                r"(?:COMMIT|ROLLBACK|(?:RELEASE\s+|ROLLBACK\s+TO\s+)?SAVEPOINT\s+s_[a-f0-9]+)", command, re.I
            ):
                self._connection.execute(command)
                return Result([])
            if re.search(
                r"\b(?:set_config|dblink|pg_read_file|pg_write_file|lo_import|lo_export)\s*\(", command, re.I
            ):
                raise sqlite3.NotSupportedError(
                    "Perubahan konteks/koneksi atau akses file melalui SQL ditolak."
                )
            translated = translate_query(command)
            cursor = self._connection.execute(translated, tuple(parameters) if parameters else None)
            if (cursor.statusmessage or "").split(" ", 1)[0] in {"INSERT", "UPDATE", "DELETE"}:
                self._total_changes += max(cursor.rowcount, 0)
            return Result(cursor=cursor, hide_system="*" in command)
        except psycopg.IntegrityError as error:
            raise sqlite3.IntegrityError(str(error).splitlines()[0]) from error
        except psycopg.Error as error:
            raise sqlite3.OperationalError(
                f"PostgreSQL {error.sqlstate}: {str(error).splitlines()[0]}"
            ) from error

    def commit(self) -> None:
        self._connection.commit()

    def executescript(self, source: str) -> None:
        """Only acknowledge exact schema scripts already installed by the owner migrator."""
        known = runtime_config(self.storage_root).get("schema_scripts", [])
        if hashlib.sha256(source.encode()).hexdigest() not in known:
            raise sqlite3.NotSupportedError("Only verified, already-installed domain migrations are accepted")

    def rollback(self) -> None:
        self._connection.rollback()

    def close(self) -> None:
        if self._closed:
            return
        try:
            config = runtime_config(self.storage_root)
            with psycopg.connect(**_parameters(config, BOOTSTRAP_ROLE), autocommit=True) as admin:
                admin.execute(
                    "DELETE FROM lajur_private.connection_contexts WHERE backend_pid=%s AND company_id=%s",
                    (self._backend_pid, self.company_id),
                )
        finally:
            self._connection.close()
            self._closed = True

    def __enter__(self) -> CompanyConnection:
        return self

    def __exit__(self, kind: Any, value: Any, traceback: Any) -> None:
        if self.in_transaction:
            self.rollback() if kind else self.commit()
        self.close()


_SPEC_CACHE: dict[str, dict[str, TableSpec]] = {}


def connect_company(company_id: str, storage_root: Path) -> CompanyConnection:
    company_id = str(UUID(str(company_id)))
    storage_root = storage_root.resolve()
    config = runtime_config(storage_root)
    raw = psycopg.connect(**_parameters(config, APP_ROLE), autocommit=True)
    try:
        raw.execute("SET search_path=ledger,pg_catalog")
        raw.execute("SET timezone='UTC'")
        with psycopg.connect(**_parameters(config, BOOTSTRAP_ROLE), autocommit=True) as admin:
            admin.execute(
                """INSERT INTO lajur_private.connection_contexts(backend_pid,backend_start,company_id)
              SELECT pid,backend_start,%s::uuid FROM pg_stat_activity WHERE pid=%s
              ON CONFLICT(backend_pid) DO UPDATE SET backend_start=excluded.backend_start,company_id=excluded.company_id""",
                (company_id, raw.info.backend_pid),
            )
        raw.execute("SELECT ledger.current_company()")
        key = str(storage_root)
        if key not in _SPEC_CACHE:
            _SPEC_CACHE[key] = schema_snapshot()[0]
        return CompanyConnection(raw, company_id, storage_root, _SPEC_CACHE[key])
    except BaseException:
        raw.close()
        raise


def _pg_expression(expression: str) -> str:
    expression = _null_safe(expression)
    expression = re.sub(r"typeof\((\w+)\)\s*=\s*'integer'", r"\1=trunc(\1)", expression, flags=re.I)
    return sqlglot.parse_one(expression, read="sqlite").sql(dialect="postgres")


def install_schema(config: dict[str, Any]) -> dict[str, Any]:
    specs, triggers, _ = schema_snapshot()
    identifier = sql.Identifier
    with psycopg.connect(**_parameters(config, BOOTSTRAP_ROLE), autocommit=True) as admin:
        for role, login in [
            (OWNER_ROLE, False),
            (APP_ROLE, True),
            (IDENTITY_ROLE, True),
            (RESOLVER_ROLE, False),
        ]:
            if not admin.execute("SELECT 1 FROM pg_roles WHERE rolname=%s", (role,)).fetchone():
                admin.execute(
                    sql.SQL(
                        "CREATE ROLE {} {} NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS"
                    ).format(identifier(role), sql.SQL("LOGIN" if login else "NOLOGIN"))
                )
        admin.execute(
            sql.SQL("CREATE SCHEMA IF NOT EXISTS ledger AUTHORIZATION {};").format(identifier(OWNER_ROLE))
        )
        admin.execute("CREATE SCHEMA IF NOT EXISTS lajur_private")
        admin.execute("REVOKE ALL ON SCHEMA lajur_private FROM PUBLIC")
        admin.execute("REVOKE CREATE ON SCHEMA public FROM PUBLIC")
        admin.execute(sql.SQL("GRANT USAGE,CREATE ON SCHEMA public TO {}").format(identifier(IDENTITY_ROLE)))
        admin.execute("""CREATE TABLE IF NOT EXISTS lajur_private.connection_contexts(
          backend_pid integer PRIMARY KEY,backend_start timestamptz NOT NULL,company_id uuid NOT NULL)""")
        admin.execute(
            sql.SQL(
                "GRANT USAGE ON SCHEMA lajur_private TO {}; GRANT SELECT ON lajur_private.connection_contexts TO {}"
            ).format(identifier(RESOLVER_ROLE), identifier(RESOLVER_ROLE))
        )
        admin.execute(
            sql.SQL("GRANT pg_read_all_stats TO {} WITH INHERIT TRUE").format(identifier(RESOLVER_ROLE))
        )
        admin.execute("""CREATE OR REPLACE FUNCTION ledger.current_company() RETURNS uuid LANGUAGE plpgsql STABLE SECURITY DEFINER
          SET search_path=pg_catalog AS $$ DECLARE result uuid; BEGIN
          SELECT c.company_id INTO result FROM lajur_private.connection_contexts c
           WHERE c.backend_pid=pg_backend_pid() AND c.backend_start=(SELECT backend_start FROM pg_stat_activity WHERE pid=pg_backend_pid());
          IF result IS NULL THEN RAISE EXCEPTION 'company connection context missing' USING ERRCODE='42501'; END IF;
          RETURN result; END $$""")
        admin.execute(
            sql.SQL(
                "ALTER FUNCTION ledger.current_company() OWNER TO {}; REVOKE ALL ON FUNCTION ledger.current_company() FROM PUBLIC; GRANT EXECUTE ON FUNCTION ledger.current_company() TO {},{}"
            ).format(identifier(RESOLVER_ROLE), identifier(APP_ROLE), identifier(OWNER_ROLE))
        )
        admin.execute(sql.SQL("GRANT USAGE ON SCHEMA ledger TO {}").format(identifier(APP_ROLE)))
        admin.execute("SET search_path=ledger,pg_catalog")
        for table in specs.values():
            definitions: list[sql.Composable] = []
            for column in table.columns:
                integer = column["type"].upper() == "INTEGER"
                serial = integer and len(table.primary) == 1 and column["pk"]
                datatype = (
                    "BIGINT GENERATED BY DEFAULT AS IDENTITY"
                    if serial
                    else "NUMERIC"
                    if integer
                    else "BYTEA"
                    if column["type"].upper() == "BLOB"
                    else "TEXT"
                )
                part = sql.SQL("{} {}").format(identifier(column["name"]), sql.SQL(datatype))
                if column["notnull"]:
                    part += sql.SQL(" NOT NULL")
                if column["dflt_value"] is not None:
                    part += sql.SQL(" DEFAULT ") + sql.SQL(column["dflt_value"])
                if integer and not serial:
                    part += sql.SQL(" CHECK({0}=trunc({0}) AND abs({0})<=9223372036854775807)").format(
                        identifier(column["name"])
                    )
                definitions.append(part)
            definitions.extend(
                [
                    sql.SQL("_lajur_rowid BIGINT GENERATED BY DEFAULT AS IDENTITY"),
                    sql.SQL("company_id UUID NOT NULL DEFAULT ledger.current_company()"),
                ]
            )
            if table.primary:
                definitions.append(
                    sql.SQL("PRIMARY KEY ({})").format(
                        sql.SQL(",").join(identifier(value) for value in ["company_id", *table.primary])
                    )
                )
            admin.execute(
                sql.SQL("CREATE TABLE IF NOT EXISTS ledger.{}({})").format(
                    identifier(table.name), sql.SQL(",").join(definitions)
                )
            )
            admin.execute(
                sql.SQL("ALTER TABLE ledger.{} OWNER TO {}").format(
                    identifier(table.name), identifier(OWNER_ROLE)
                )
            )
            for index, unique in enumerate(table.unique):
                values: list[sql.Composable] = [sql.SQL("company_id")]
                values.extend(
                    sql.SQL("lower({})").format(identifier(name))
                    if collation == "NOCASE"
                    else identifier(name)
                    for name, collation in unique
                )
                predicate = table.unique_predicates[index]
                # SQLite PRAGMA index_list order changes when an index is added.
                # Ordinal names can therefore resolve to a different old index
                # during upgrade, silently omitting the required new unique key.
                # Content-derived identities preserve existing FK dependencies;
                # legacy ordinal indexes are retained, never blindly dropped.
                identity = json.dumps([table.name, unique, predicate], sort_keys=True).encode()
                suffix = hashlib.sha256(identity).hexdigest()[:32]
                index_name = f"uq2_{table.name[:24]}_{suffix}"
                index_query = sql.SQL("CREATE UNIQUE INDEX IF NOT EXISTS {} ON ledger.{}({})").format(
                    identifier(index_name),
                    identifier(table.name),
                    sql.SQL(",").join(values),
                )
                if predicate:
                    index_query += sql.SQL(" WHERE ") + sql.SQL(_pg_expression(predicate))
                admin.execute(index_query)
            for secondary in table.indexes:
                values = [sql.SQL("company_id")]
                for column in secondary["columns"]:
                    value: sql.Composable = identifier(column["name"])
                    if column["coll"] == "NOCASE":
                        value = sql.SQL("lower({})").format(value)
                    values.append(value + sql.SQL(" DESC" if column["desc"] else " ASC"))
                statement = sql.SQL("CREATE INDEX IF NOT EXISTS {} ON ledger.{}({})").format(
                    identifier("ix_" + secondary["name"]), identifier(table.name), sql.SQL(",").join(values)
                )
                if secondary["predicate"]:
                    statement += sql.SQL(" WHERE ") + sql.SQL(_pg_expression(secondary["predicate"]))
                admin.execute(statement)
            for index, check in enumerate(table.checks):
                name = f"ck_{table.name}_{index}"[:63]
                if not admin.execute(
                    "SELECT 1 FROM pg_constraint WHERE conname=%s AND conrelid=%s::regclass",
                    (name, "ledger." + table.name),
                ).fetchone():
                    admin.execute(
                        sql.SQL("ALTER TABLE ledger.{} ADD CONSTRAINT {} CHECK({})").format(
                            identifier(table.name), identifier(name), sql.SQL(_pg_expression(check))
                        )
                    )
            admin.execute(
                sql.SQL(
                    "ALTER TABLE ledger.{0} ENABLE ROW LEVEL SECURITY; ALTER TABLE ledger.{0} FORCE ROW LEVEL SECURITY"
                ).format(identifier(table.name))
            )
            admin.execute(
                sql.SQL(
                    "DROP POLICY IF EXISTS company_scope ON ledger.{0}; CREATE POLICY company_scope ON ledger.{0} TO {1} USING(company_id=(SELECT ledger.current_company())) WITH CHECK(company_id=(SELECT ledger.current_company()))"
                ).format(identifier(table.name), identifier(APP_ROLE))
            )
            admin.execute(
                sql.SQL("GRANT SELECT,INSERT,UPDATE,DELETE ON ledger.{} TO {}").format(
                    identifier(table.name), identifier(APP_ROLE)
                )
            )
        for table in specs.values():
            # Constraint position in SQLite's PRAGMA can change after adding a
            # relationship. Reuse existing constraints by their actual semantics,
            # never by an ordinal name that may describe a different old FK.
            installed_foreign = {}
            for row in admin.execute(
                """SELECT c.conname,n.nspname,r.relname,
                ARRAY(SELECT a.attname FROM unnest(c.conkey) WITH ORDINALITY k(num,ord)
                  JOIN pg_attribute a ON a.attrelid=c.conrelid AND a.attnum=k.num ORDER BY k.ord),
                ARRAY(SELECT a.attname FROM unnest(c.confkey) WITH ORDINALITY k(num,ord)
                  JOIN pg_attribute a ON a.attrelid=c.confrelid AND a.attnum=k.num ORDER BY k.ord),
                c.condeferrable,c.condeferred,c.confdeltype,c.confupdtype,c.confmatchtype
                FROM pg_constraint c JOIN pg_class r ON r.oid=c.confrelid
                JOIN pg_namespace n ON n.oid=r.relnamespace
                WHERE c.conrelid=%s::regclass AND c.contype='f'""",
                ("ledger." + table.name,),
            ):
                installed_foreign[row[0]] = (row[1], row[2], tuple(row[3]), tuple(row[4]), *row[5:])
            for foreign in table.foreign:
                targets = foreign["to"] if all(foreign["to"]) else specs[foreign["table"]].primary
                signature = (
                    "ledger",
                    foreign["table"],
                    ("company_id", *foreign["from"]),
                    ("company_id", *targets),
                    True,
                    False,
                    "a",
                    "a",
                    "s",
                )
                if signature in installed_foreign.values():
                    continue
                identity = json.dumps([table.name, signature], sort_keys=True).encode()
                name = f"fk2_{table.name[:24]}_{hashlib.sha256(identity).hexdigest()[:32]}"
                if name in installed_foreign:
                    raise ValueError("Existing foreign key identity has a different definition: " + name)
                admin.execute(
                    sql.SQL(
                        "ALTER TABLE ledger.{} ADD CONSTRAINT {} FOREIGN KEY({}) REFERENCES ledger.{}({}) DEFERRABLE INITIALLY IMMEDIATE"
                    ).format(
                        identifier(table.name),
                        identifier(name),
                        sql.SQL(",").join(identifier(x) for x in ["company_id", *foreign["from"]]),
                        identifier(foreign["table"]),
                        sql.SQL(",").join(identifier(x) for x in ["company_id", *targets]),
                    )
                )
                installed_foreign[name] = signature
        admin.execute(
            sql.SQL("GRANT USAGE,SELECT ON ALL SEQUENCES IN SCHEMA ledger TO {}").format(identifier(APP_ROLE))
        )
        for trigger in triggers:
            match = re.fullmatch(
                r"CREATE TRIGGER\s+(\w+)\s+BEFORE\s+(.*?)\s+ON\s+(\w+)\s*(?:WHEN\s+(.*?))?\s*BEGIN SELECT RAISE\(ABORT,'(.*?)'\); END",
                trigger["sql"],
                re.S | re.I,
            )
            if not match:
                raise ValueError("Unsupported source trigger: " + trigger["name"])
            name, event, trigger_table, condition, message = match.groups()
            condition = _pg_expression(condition) if condition else "TRUE"
            function = "guard_" + hashlib.sha256(name.encode()).hexdigest()[:16]
            body = f"BEGIN IF {condition} THEN RAISE EXCEPTION USING MESSAGE={sql.Literal(message).as_string(admin)},ERRCODE='23514'; END IF; IF TG_OP='DELETE' THEN RETURN OLD; ELSE RETURN NEW; END IF; END"
            admin.execute(
                sql.SQL(
                    "CREATE OR REPLACE FUNCTION ledger.{}() RETURNS trigger LANGUAGE plpgsql SET search_path=ledger,pg_catalog AS {};"
                ).format(identifier(function), sql.Literal(body))
            )
            admin.execute(
                sql.SQL("ALTER FUNCTION ledger.{}() OWNER TO {}").format(
                    identifier(function), identifier(OWNER_ROLE)
                )
            )
            admin.execute(
                sql.SQL(
                    "DROP TRIGGER IF EXISTS {} ON ledger.{}; CREATE TRIGGER {} BEFORE {} ON ledger.{} FOR EACH ROW EXECUTE FUNCTION ledger.{}()"
                ).format(
                    identifier(name),
                    identifier(trigger_table),
                    identifier(name),
                    sql.SQL(event),
                    identifier(trigger_table),
                    identifier(function),
                )
            )
        admin.execute("""CREATE OR REPLACE VIEW ledger.sqlite_master AS
          SELECT 'table'::text type,tablename::text name,tablename::text tbl_name,0::bigint rootpage,NULL::text sql
          FROM pg_tables WHERE schemaname='ledger'""")
        admin.execute(sql.SQL("GRANT SELECT ON ledger.sqlite_master TO {}").format(identifier(APP_ROLE)))
        # Row locking complements the application-level per-company advisory lock.
        admin.execute("""CREATE OR REPLACE FUNCTION ledger.lock_journal_parent() RETURNS trigger LANGUAGE plpgsql
          SET search_path=ledger,pg_catalog AS $$ DECLARE s text; BEGIN
          IF TG_OP<>'INSERT' THEN SELECT state INTO s FROM journal_entries WHERE company_id=OLD.company_id AND id=OLD.entry_id FOR UPDATE;
           IF s='posted' THEN RAISE EXCEPTION 'posted journal immutable' USING ERRCODE='23514'; END IF; END IF;
          IF TG_OP<>'DELETE' THEN SELECT state INTO s FROM journal_entries WHERE company_id=NEW.company_id AND id=NEW.entry_id FOR UPDATE;
           IF s='posted' THEN RAISE EXCEPTION 'posted journal immutable' USING ERRCODE='23514'; END IF; RETURN NEW; END IF; RETURN OLD; END $$""")
        admin.execute(
            "DROP TRIGGER IF EXISTS journal_parent_lock ON ledger.journal_lines; CREATE TRIGGER journal_parent_lock BEFORE INSERT OR UPDATE OR DELETE ON ledger.journal_lines FOR EACH ROW EXECUTE FUNCTION ledger.lock_journal_parent()"
        )
        admin.execute("""CREATE OR REPLACE FUNCTION ledger.validate_posting() RETURNS trigger LANGUAGE plpgsql
          SET search_path=ledger,pg_catalog AS $$ DECLARE source_date text; locked text; original_date text; BEGIN
          IF NEW.state<>'posted' THEN RETURN NEW; END IF;
          SELECT effective_date INTO source_date FROM documents WHERE company_id=NEW.company_id AND id=NEW.document_id FOR UPDATE;
          SELECT lock_date INTO locked FROM company WHERE company_id=NEW.company_id AND id=1;
          IF source_date IS NULL OR source_date<>NEW.effective_date OR (locked IS NOT NULL AND NEW.effective_date<=locked)
           THEN RAISE EXCEPTION 'posting source date invalid or period locked' USING ERRCODE='23514'; END IF;
          IF NEW.reversal_of IS NOT NULL THEN
           SELECT effective_date INTO original_date FROM journal_entries WHERE company_id=NEW.company_id AND id=NEW.reversal_of AND state='posted';
           IF original_date IS NULL OR NEW.effective_date<original_date THEN RAISE EXCEPTION 'invalid reversal source/date' USING ERRCODE='23514'; END IF;
           IF EXISTS(WITH original AS(SELECT account_id,SUM(debit_minor) d,SUM(credit_minor) c FROM journal_lines WHERE company_id=NEW.company_id AND entry_id=NEW.reversal_of GROUP BY account_id),
             reversed AS(SELECT account_id,SUM(debit_minor) d,SUM(credit_minor) c FROM journal_lines WHERE company_id=NEW.company_id AND entry_id=NEW.id GROUP BY account_id)
             SELECT 1 FROM original o FULL JOIN reversed r USING(account_id) WHERE COALESCE(o.d,0)<>COALESCE(r.c,0) OR COALESCE(o.c,0)<>COALESCE(r.d,0))
            THEN RAISE EXCEPTION 'reversal must invert original account amounts exactly' USING ERRCODE='23514'; END IF;
          END IF;
          RETURN NEW; END $$""")
        admin.execute(
            "DROP TRIGGER IF EXISTS posting_date_and_reversal_guard ON ledger.journal_entries; CREATE TRIGGER posting_date_and_reversal_guard BEFORE INSERT OR UPDATE ON ledger.journal_entries FOR EACH ROW EXECUTE FUNCTION ledger.validate_posting()"
        )
        # Existing migrated ledgers pre-dating this auxiliary table receive an
        # explicit UUID binding; no financial row or source snapshot is changed.
        admin.execute("""INSERT INTO ledger.tenant_metadata(key,value,company_id)
          SELECT 'company_id',company_id::text,company_id FROM ledger.company
          ON CONFLICT(company_id,key) DO NOTHING""")
    _SPEC_CACHE.clear()
    return {
        "tables": len(specs),
        "ported_triggers": len(triggers),
        "foreign_keys": sum(len(item.foreign) for item in specs.values()),
    }


def import_company(source_sqlite: Path, company_id: str, storage_root: Path) -> dict[str, Any]:
    """Copy a trusted synthetic SQLite snapshot atomically; never extract from a service."""
    company_id = str(UUID(company_id))
    storage_root = storage_root.resolve()
    # Imports briefly disable user triggers under the trusted owner transaction.
    # Serialize imports per cluster and preserve concurrent source-path metadata.
    with (storage_root / "postgres-import.lock").open("a+") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        with closing(sqlite3.connect(f"file:{source_sqlite.resolve()}?mode=ro", uri=True)) as source:
            return _import_snapshot(source, source_sqlite, company_id, storage_root)


def _import_snapshot(
    source: sqlite3.Connection, source_sqlite: Path, company_id: str, storage_root: Path
) -> dict[str, Any]:
    config = runtime_config(storage_root)
    source.row_factory = sqlite3.Row
    specs, _, defaults = schema_snapshot()
    counts: dict[str, int] = {}
    source.execute("BEGIN")
    source_periods = [
        tuple(row)
        for row in source.execute("""SELECT substr(e.effective_date,1,7),l.account_id,
      SUM(l.debit_minor),SUM(l.credit_minor),COUNT(*) FROM journal_entries e JOIN journal_lines l ON l.entry_id=e.id
      WHERE e.state='posted' GROUP BY substr(e.effective_date,1,7),l.account_id ORDER BY 1,2""")
    ]
    with psycopg.connect(**_parameters(config, BOOTSTRAP_ROLE)) as admin:
        existing_row = admin.execute(
            "SELECT COUNT(*) FROM ledger.company WHERE company_id=%s", (company_id,)
        ).fetchone()
        if existing_row and existing_row[0]:
            raise ValueError("Perusahaan PostgreSQL sudah terisi; impor tidak menimpa data.")
        admin.execute("SET CONSTRAINTS ALL DEFERRED")
        for table in specs.values():
            admin.execute(
                sql.SQL("ALTER TABLE ledger.{} DISABLE TRIGGER USER").format(sql.Identifier(table.name))
            )
        for table in specs.values():
            exists = source.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table.name,)
            ).fetchone()
            rows = (
                source.execute(
                    f'SELECT rowid AS _source_rowid,* FROM "{table.name}" ORDER BY rowid'
                ).fetchall()
                if exists
                else []
            )
            if not exists and defaults[table.name]:
                names = [column["name"] for column in table.columns]
                rows = [
                    {"_source_rowid": index + 1, **dict(zip(names, values, strict=True))}
                    for index, values in enumerate(defaults[table.name])
                ]
            if table.name == "tenant_metadata":
                identity = next((row["value"] for row in rows if row["key"] == "company_id"), None)
                if identity and str(identity) != company_id:
                    raise ValueError("Synthetic source ledger company identity does not match target UUID")
                if not identity:
                    rows = [*rows, {"_source_rowid": len(rows) + 1, "key": "company_id", "value": company_id}]
            source_columns = set(rows[0].keys()) if rows else set()
            columns = [column["name"] for column in table.columns if column["name"] in source_columns]
            if rows:
                command = sql.SQL("INSERT INTO ledger.{}({}) VALUES({})").format(
                    sql.Identifier(table.name),
                    sql.SQL(",").join(
                        sql.Identifier(name) for name in [*columns, "_lajur_rowid", "company_id"]
                    ),
                    sql.SQL(",").join(sql.Placeholder() for _ in range(len(columns) + 2)),
                )
                for row in rows:
                    admin.execute(
                        command, [*[row[name] for name in columns], row["_source_rowid"], company_id]
                    )
            counts[table.name] = len(rows)
            actual = admin.execute(
                sql.SQL("SELECT COUNT(*) FROM ledger.{} WHERE company_id=%s").format(
                    sql.Identifier(table.name)
                ),
                (company_id,),
            ).fetchone()
            if not actual or actual[0] != len(rows):
                raise ValueError("PostgreSQL table count mismatch: " + table.name)
            for column in table.columns + [{"name": "_lajur_rowid", "type": "INTEGER", "pk": 1}]:
                if (
                    column["name"] == "_lajur_rowid"
                    or column["type"].upper() == "INTEGER"
                    and column["pk"]
                    and len(table.primary) == 1
                ):
                    sequence = admin.execute(
                        "SELECT pg_get_serial_sequence(%s,%s)", ("ledger." + table.name, column["name"])
                    ).fetchone()
                    if sequence and sequence[0]:
                        maximum = admin.execute(
                            sql.SQL("SELECT COALESCE(MAX({}),0) FROM ledger.{}").format(
                                sql.Identifier(column["name"]), sql.Identifier(table.name)
                            )
                        ).fetchone()
                        value = int(maximum[0]) if maximum else 0
                        admin.execute(
                            "SELECT setval(%s::regclass,%s,%s)", (sequence[0], max(value, 1), value > 0)
                        )
        admin.execute("SET CONSTRAINTS ALL IMMEDIATE")
        unbalanced = admin.execute(
            """SELECT e.id FROM ledger.journal_entries e LEFT JOIN ledger.journal_lines l
           ON l.company_id=e.company_id AND l.entry_id=e.id WHERE e.company_id=%s AND e.state='posted'
           GROUP BY e.id HAVING COUNT(l.id)<2 OR COALESCE(SUM(l.debit_minor),0)<>COALESCE(SUM(l.credit_minor),0)""",
            (company_id,),
        ).fetchall()
        if unbalanced:
            raise ValueError("Imported posted journal is unbalanced")
        invalid_history = admin.execute(
            """SELECT e.id FROM ledger.journal_entries e JOIN ledger.documents d
             ON d.company_id=e.company_id AND d.id=e.document_id
             LEFT JOIN ledger.journal_entries original ON original.company_id=e.company_id AND original.id=e.reversal_of
             WHERE e.company_id=%s AND e.state='posted' AND (e.effective_date<>d.effective_date OR
              (e.reversal_of IS NOT NULL AND (original.id IS NULL OR original.state<>'posted' OR e.effective_date<original.effective_date OR
                EXISTS(WITH source AS(SELECT account_id,SUM(debit_minor) debit,SUM(credit_minor) credit FROM ledger.journal_lines
                 WHERE company_id=e.company_id AND entry_id=e.reversal_of GROUP BY account_id),
                reversal AS(SELECT account_id,SUM(debit_minor) debit,SUM(credit_minor) credit FROM ledger.journal_lines
                 WHERE company_id=e.company_id AND entry_id=e.id GROUP BY account_id)
                SELECT 1 FROM source s FULL JOIN reversal r USING(account_id)
                 WHERE COALESCE(s.debit,0)<>COALESCE(r.credit,0) OR COALESCE(s.credit,0)<>COALESCE(r.debit,0)))))""",
            (company_id,),
        ).fetchall()
        if invalid_history:
            raise ValueError("Imported posting date or exact reversal history is invalid")
        pg_periods = [
            tuple(_value(value) for value in row)
            for row in admin.execute(
                """SELECT substr(e.effective_date,1,7),l.account_id,
           SUM(l.debit_minor),SUM(l.credit_minor),COUNT(*) FROM ledger.journal_entries e JOIN ledger.journal_lines l
           ON l.company_id=e.company_id AND l.entry_id=e.id WHERE e.company_id=%s AND e.state='posted'
           GROUP BY substr(e.effective_date,1,7),l.account_id ORDER BY 1,2""",
                (company_id,),
            )
        ]
        if pg_periods != source_periods:
            raise ValueError("Per-period/account ledger control does not match source snapshot")
        for table in specs.values():
            admin.execute(
                sql.SQL("ALTER TABLE ledger.{} ENABLE TRIGGER USER").format(sql.Identifier(table.name))
            )
    config.setdefault("sources", {})[company_id] = str(source_sqlite.resolve())
    write_runtime_config(storage_root, config)
    _SPEC_CACHE[str(storage_root.resolve())] = specs
    return {
        "company_id": company_id,
        "table_counts": counts,
        "period_account_controls": len(source_periods),
        "period_controls_exact": True,
        "foreign_keys_verified": True,
        "posting_dates_and_reversals_verified": True,
        "source_preserved": True,
    }


def write_runtime_config(storage_root: Path, config: dict[str, Any]) -> None:
    """Atomic private config replacement so requests never read a partial JSON."""
    with tempfile.NamedTemporaryFile(
        mode="w", dir=storage_root, prefix=".postgres-runtime-", delete=False
    ) as temporary:
        name = Path(temporary.name)
        try:
            json.dump(config, temporary, indent=2)
            temporary.flush()
            os.fsync(temporary.fileno())
            name.chmod(0o600)
            name.replace(storage_root / "postgres-runtime.json")
        finally:
            name.unlink(missing_ok=True)


def initialize_runtime(storage_root: Path) -> dict[str, Any]:
    from scripts.postgres_runtime import initialize_runtime as initialize

    return initialize(storage_root)


def ensure_company_imported(source_sqlite: Path, company_id: str, storage_root: Path) -> dict[str, Any]:
    company_id = str(UUID(company_id))
    config = runtime_config(storage_root)
    with psycopg.connect(**_parameters(config, BOOTSTRAP_ROLE)) as admin:
        existing = admin.execute(
            "SELECT value FROM ledger.tenant_metadata WHERE company_id=%s AND key='company_id'", (company_id,)
        ).fetchone()
        if existing:
            if existing[0] != company_id:
                raise ValueError("PostgreSQL ledger binding mismatch")
            return {"company_id": company_id, "already_imported": True, "preserved_existing_pg_data": True}
    return import_company(source_sqlite, company_id, storage_root)


def stop_runtime(storage_root: Path) -> None:
    from scripts.postgres_runtime import stop_runtime as stop

    stop(storage_root)


def create_company(company_id: str, storage_root: Path, name: str = "Perusahaan Sintetis") -> dict[str, Any]:
    from scripts.postgres_runtime import create_company as create

    return create(company_id, storage_root, name)
