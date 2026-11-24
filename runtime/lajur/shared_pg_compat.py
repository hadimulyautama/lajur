"""Restricted PostgreSQL domain compatibility; no installer or bootstrap."""
from __future__ import annotations
import re
import sqlite3
from collections.abc import Iterator, Mapping, Sequence
from decimal import Decimal
from pathlib import Path
from typing import Any
from uuid import UUID
import psycopg
import sqlglot
from psycopg.pq import TransactionStatus
from sqlglot import exp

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

    def __enter__(self) -> CompanyConnection:
            return self

    def __exit__(self, kind: Any, value: Any, traceback: Any) -> None:
            if self.in_transaction:
                self.rollback() if kind else self.commit()
            self.close()
