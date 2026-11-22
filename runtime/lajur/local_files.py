from __future__ import annotations

import csv
import hashlib
import io
import os
import re
import sqlite3
import stat
import unicodedata
from pathlib import Path
from typing import Any
from urllib.parse import quote

from . import accounting as ac
from .db import audit, now, transaction, uid
from .security import AccessDenied, require_role

MAX_BYTES = 10 * 1024 * 1024
UNAVAILABLE_NOTICE = "Unggah lampiran belum tersedia untuk uji internal."
MIMES = {
    ".pdf": "application/pdf",
    ".txt": "text/plain; charset=utf-8",
    ".csv": "text/csv; charset=utf-8",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
}


def upload_unavailable(conn: object) -> bool:
    """Mirror the shared-ledger upload hold; leave local SQLite unchanged."""
    if isinstance(conn, sqlite3.Connection):
        return False
    from .shared_ledger_scoped import SharedLedgerConnection
    return isinstance(conn, SharedLedgerConnection)


def _actor(actor: sqlite3.Row | None) -> None:
    if actor is None or not actor["active"] or actor["role"] not in {"owner", "accountant", "viewer"}:
        raise AccessDenied("Silakan masuk untuk mengakses lampiran perusahaan ini.")


def _root(conn: sqlite3.Connection, storage_root: Path | str | None, *, existing: bool = False) -> Path:
    if storage_root is None:
        database = next((row[2] for row in conn.execute("PRAGMA database_list") if row[1] == "main"), "")
        if not database:
            raise ac.ValidationError("Lampiran membutuhkan database perusahaan berbasis file.")
        path = Path(database).parent / "attachments"
    else:
        path = Path(storage_root)
    if path.is_symlink():
        raise ac.ValidationError("Root penyimpanan tidak boleh berupa symlink.")
    if existing:
        # Explicit server-provided roots must already be provisioned; reading
        # an attachment must never create or chmod a mount.
        if not path.is_dir():
            raise ac.ValidationError("Root penyimpanan belum tersedia.")
    else:
        path.mkdir(mode=0o700, parents=True, exist_ok=True)
        path.chmod(0o700)
    return path.resolve()


def _filename(value: str) -> str:
    filename = unicodedata.normalize("NFKC", str(value))
    if (
        not filename
        or len(filename) > 180
        or filename.startswith(".")
        or any(ch in filename for ch in "/\\:")
        or any(ord(ch) < 32 or ord(ch) == 127 for ch in filename)
        or filename in {".", ".."}
    ):
        raise ac.ValidationError("Nama berkas tidak valid; path dan karakter kontrol ditolak.")
    if Path(filename).suffix.lower() not in MIMES:
        raise ac.ValidationError("Hanya PDF pasif, TXT/CSV UTF-8, PNG, JPEG, dan WebP yang diizinkan.")
    return filename


def _validate_content(filename: str, content: bytes) -> str:
    if not isinstance(content, bytes) or not 1 <= len(content) <= MAX_BYTES:
        raise ac.ValidationError("Berkas wajib berisi 1 byte sampai 10 MiB.")
    suffix = Path(filename).suffix.lower()
    lowered = content.lower()
    if any(marker in lowered for marker in [b"<script", b"<svg", b"<!doctype html", b"<html"]):
        raise ac.ValidationError("Konten aktif HTML/SVG/script ditolak.")
    if suffix in {".txt", ".csv"}:
        try:
            decoded = content.decode("utf-8-sig")
        except UnicodeError:
            raise ac.ValidationError("Berkas teks harus UTF-8.") from None
        if "\x00" in decoded:
            raise ac.ValidationError("NUL dalam teks ditolak.")
        if suffix == ".csv":
            try:
                rows = csv.reader(io.StringIO(decoded), strict=True)
                for row in rows:
                    for cell in row:
                        value = cell.lstrip()
                        if value.startswith(("=", "+", "@")) or re.match(r"^-[A-Za-z]", value):
                            raise ac.ValidationError("Formula spreadsheet aktif pada CSV ditolak.")
            except csv.Error:
                raise ac.ValidationError("CSV tidak valid.") from None
    elif suffix == ".pdf":
        if not content.startswith(b"%PDF-") or b"%%EOF" not in content[-1024:]:
            raise ac.ValidationError("Signature PDF tidak valid.")
        if any(
            token in lowered
            for token in [
                b"/javascript",
                b"/js",
                b"/launch",
                b"/openaction",
                b"/embeddedfile",
                b"/richmedia",
                b"/acroform",
            ]
        ):
            raise ac.ValidationError("PDF aktif, formulir, atau embedded file ditolak.")
    elif suffix == ".png":
        if not content.startswith(b"\x89PNG\r\n\x1a\n") or not content.endswith(b"IEND\xaeB`\x82"):
            raise ac.ValidationError("Signature PNG tidak valid.")
    elif suffix in {".jpg", ".jpeg"}:
        if not content.startswith(b"\xff\xd8\xff") or not content.endswith(b"\xff\xd9"):
            raise ac.ValidationError("Signature JPEG tidak valid.")
    elif suffix == ".webp":
        if (
            len(content) < 12
            or content[:4] != b"RIFF"
            or content[8:12] != b"WEBP"
            or int.from_bytes(content[4:8], "little") + 8 != len(content)
        ):
            raise ac.ValidationError("Signature WebP tidak valid.")
    return MIMES[suffix]


def _blob_path(root: Path, digest: str, *, create: bool = True) -> Path:
    if not re.fullmatch(r"[a-f0-9]{64}", digest):
        raise ac.ValidationError("Hash arsip tidak valid.")
    directory = root / digest[:2]
    if directory.is_symlink():
        raise ac.ValidationError("Direktori arsip tidak boleh berupa symlink.")
    if create:
        directory.mkdir(mode=0o700, exist_ok=True)
    elif not directory.is_dir():
        raise ac.ValidationError("Direktori arsip tidak tersedia.")
    path = directory / digest
    if path.is_symlink() or path.parent.resolve() != directory or root not in path.resolve().parents:
        raise ac.ValidationError("Path arsip tidak valid.")
    return path


def _read_blob(blob: Path) -> bytes:
    try:
        fd = os.open(blob, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
        with os.fdopen(fd, "rb") as source:
            metadata = os.fstat(source.fileno())
            if not stat.S_ISREG(metadata.st_mode) or not 1 <= metadata.st_size <= MAX_BYTES:
                raise ac.ValidationError("Ukuran/tipe berkas arsip tidak valid.")
            content = source.read(MAX_BYTES + 1)
            if len(content) > MAX_BYTES:
                raise ac.ValidationError("Berkas arsip melebihi 10 MiB.")
            return content
    except OSError:
        raise ac.ValidationError("Berkas arsip tidak dapat dibaca dengan aman.") from None


def _attach(
    conn: sqlite3.Connection,
    actor: sqlite3.Row,
    document_id: str,
    filename: str,
    content_bytes: bytes,
    key: str,
    storage_root: Path | str | None = None,
    *,
    trade_target: bool = False,
    inventory_target: bool = False,
) -> str:
    require_role(actor)
    if trade_target and inventory_target:
        raise ac.ValidationError("Satu lampiran hanya boleh memiliki satu jenis target.")
    filename = _filename(filename)
    content_type = _validate_content(filename, content_bytes)
    sha = hashlib.sha256(content_bytes).hexdigest()
    payload = {
        "document_id": document_id,
        "target_kind": "trade" if trade_target else "inventory" if inventory_target else "ledger",
        "filename": filename,
        "sha256": sha,
        "length": len(content_bytes),
    }
    with transaction(conn):
        if result := ac.replay(conn, actor, "attachment.add", key, payload):
            return result
        ledger_id: str | None = document_id
        if trade_target:
            target = conn.execute(
                "SELECT ledger_document_id FROM trade_documents WHERE id=?", (document_id,)
            ).fetchone()
            if not target:
                raise ac.ValidationError("Dokumen perdagangan tidak ditemukan pada perusahaan ini.")
            ledger_id = target["ledger_document_id"]
            previous = conn.execute(
                "SELECT a.id FROM attachments a JOIN attachment_trade_targets t ON t.attachment_id=a.id WHERE t.trade_document_id=? AND a.filename=? AND a.content_sha256=?",
                (document_id, filename, sha),
            ).fetchone()
        elif inventory_target:
            target = conn.execute(
                "SELECT journal_document_id FROM inventory_operations WHERE id=? AND state='posted'",
                (document_id,),
            ).fetchone()
            if not target:
                raise ac.ValidationError("Operasi inventori tidak ditemukan pada perusahaan ini.")
            ledger_id = target["journal_document_id"]
            previous = conn.execute(
                "SELECT a.id FROM attachments a JOIN attachment_inventory_targets t ON t.attachment_id=a.id WHERE t.operation_id=? AND a.filename=? AND a.content_sha256=?",
                (document_id, filename, sha),
            ).fetchone()
        else:
            if not conn.execute("SELECT 1 FROM documents WHERE id=?", (document_id,)).fetchone():
                raise ac.ValidationError("Dokumen lampiran tidak ditemukan pada perusahaan ini.")
            previous = conn.execute(
                "SELECT a.id FROM attachments a WHERE a.document_id=? AND a.filename=? AND a.content_sha256=? AND NOT EXISTS(SELECT 1 FROM attachment_trade_targets t WHERE t.attachment_id=a.id) AND NOT EXISTS(SELECT 1 FROM attachment_inventory_targets i WHERE i.attachment_id=a.id)",
                (document_id, filename, sha),
            ).fetchone()
        if previous:
            ac.remember(conn, actor, "attachment.add", key, payload, previous["id"])
            return str(previous["id"])
        root = _root(conn, storage_root)
        blob = _blob_path(root, sha)
        if blob.exists():
            if hashlib.sha256(_read_blob(blob)).hexdigest() != sha:
                raise ac.ValidationError("Arsip yang sudah ada gagal validasi hash.")
        else:
            flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
            fd = os.open(blob, flags, 0o600)
            with os.fdopen(fd, "wb") as output:
                output.write(content_bytes)
                output.flush()
                os.fsync(output.fileno())
        attachment_id = uid()
        conn.execute(
            "INSERT INTO attachments VALUES(?,?,NULL,?,?,?,?)",
            (attachment_id, ledger_id, filename, sha, len(content_bytes), str(blob.relative_to(root))),
        )
        conn.execute(
            "INSERT INTO attachment_info VALUES(?,?,?,?)", (attachment_id, content_type, actor["id"], now())
        )
        if trade_target:
            conn.execute("INSERT INTO attachment_trade_targets VALUES(?,?)", (attachment_id, document_id))
        if inventory_target:
            conn.execute("INSERT INTO attachment_inventory_targets VALUES(?,?)", (attachment_id, document_id))
        audit(
            conn,
            actor["id"],
            "attachment.added",
            "trade_document" if trade_target else "inventory_operation" if inventory_target else "document",
            document_id,
            {
                "attachment_id": attachment_id,
                "filename": filename,
                "sha256": sha,
                "bytes": len(content_bytes),
            },
        )
        ac.remember(conn, actor, "attachment.add", key, payload, attachment_id)
        return attachment_id


def attach_document(
    conn: sqlite3.Connection,
    actor: sqlite3.Row,
    document_id: str,
    filename: str,
    content_bytes: bytes,
    key: str,
    storage_root: Path | str | None = None,
) -> str:
    return _attach(conn, actor, document_id, filename, content_bytes, key, storage_root)


def attach_trade_document(
    conn: sqlite3.Connection,
    actor: sqlite3.Row,
    trade_document_id: str,
    filename: str,
    content_bytes: bytes,
    key: str,
    storage_root: Path | str | None = None,
) -> str:
    return _attach(
        conn, actor, trade_document_id, filename, content_bytes, key, storage_root, trade_target=True
    )


def attach_inventory_operation(
    conn: sqlite3.Connection,
    actor: sqlite3.Row,
    operation_id: str,
    filename: str,
    content_bytes: bytes,
    key: str,
    storage_root: Path | str | None = None,
) -> str:
    return _attach(
        conn, actor, operation_id, filename, content_bytes, key, storage_root, inventory_target=True
    )


def read_attachment(
    conn: sqlite3.Connection,
    actor: sqlite3.Row | None,
    attachment_id: str,
    storage_root: Path | str | None = None,
) -> tuple[dict[str, Any], bytes]:
    _actor(actor)
    item = conn.execute(
        "SELECT a.*,i.content_type,i.created_at,t.trade_document_id,d.number trade_number,it.operation_id inventory_operation_id FROM attachments a JOIN attachment_info i ON i.attachment_id=a.id LEFT JOIN attachment_trade_targets t ON t.attachment_id=a.id LEFT JOIN trade_documents d ON d.id=t.trade_document_id LEFT JOIN attachment_inventory_targets it ON it.attachment_id=a.id WHERE a.id=?",
        (attachment_id,),
    ).fetchone()
    if not item:
        raise ac.ValidationError("Lampiran tidak ditemukan pada perusahaan ini.")
    root = _root(conn, storage_root, existing=storage_root is not None)
    expected = f"{item['content_sha256'][:2]}/{item['content_sha256']}"
    if item["archive_path"] != expected:
        raise ac.ValidationError("Metadata path arsip tidak valid.")
    blob = _blob_path(root, item["content_sha256"], create=False)
    if not blob.is_file():
        raise ac.ValidationError("Berkas arsip tidak tersedia.")
    content = _read_blob(blob)
    if (
        len(content) != item["byte_length"]
        or len(content) > MAX_BYTES
        or hashlib.sha256(content).hexdigest() != item["content_sha256"]
    ):
        raise ac.ValidationError("Isi arsip gagal pemeriksaan ukuran/hash.")
    metadata = dict(item)
    filename = _filename(metadata["filename"])
    ascii_name = re.sub(r"[^A-Za-z0-9._ -]", "_", filename)
    metadata["content_disposition"] = (
        f"attachment; filename=\"{ascii_name}\"; filename*=UTF-8''{quote(filename, safe='')}"
    )
    return metadata, content


def list_attachments(
    conn: sqlite3.Connection,
    actor: sqlite3.Row | None,
    document_id: str | None = None,
    *,
    target_kind: str | None = None,
) -> list[dict[str, Any]]:
    _actor(actor)
    if target_kind not in {None, "ledger", "trade", "inventory"}:
        raise ac.ValidationError("Jenis target lampiran tidak valid.")
    return [
        dict(row)
        for row in conn.execute(
            """SELECT a.*,i.content_type,i.created_at,COALESCE(td.number,d.number,it.operation_id) number,
        t.trade_document_id,td.number trade_number,it.operation_id inventory_operation_id,
        CASE WHEN it.attachment_id IS NOT NULL THEN 'inventory' WHEN t.attachment_id IS NOT NULL THEN 'trade' ELSE 'ledger' END target_kind
        FROM attachments a JOIN attachment_info i ON i.attachment_id=a.id
        LEFT JOIN documents d ON d.id=a.document_id LEFT JOIN attachment_trade_targets t ON t.attachment_id=a.id
        LEFT JOIN trade_documents td ON td.id=t.trade_document_id LEFT JOIN attachment_inventory_targets it ON it.attachment_id=a.id
        WHERE (? IS NULL OR (? IS NULL AND (a.document_id=? OR t.trade_document_id=? OR it.operation_id=?))
          OR (?='ledger' AND a.document_id=?) OR (?='trade' AND t.trade_document_id=?)
          OR (?='inventory' AND it.operation_id=?))
        AND (? IS NULL OR CASE WHEN it.attachment_id IS NOT NULL THEN 'inventory' WHEN t.attachment_id IS NOT NULL THEN 'trade' ELSE 'ledger' END=?)
        ORDER BY i.created_at DESC,a.id""",
            (
                document_id,
                target_kind,
                document_id,
                document_id,
                document_id,
                target_kind,
                document_id,
                target_kind,
                document_id,
                target_kind,
                document_id,
                target_kind,
                target_kind,
            ),
        )
    ]
