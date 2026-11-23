from __future__ import annotations

from pathlib import Path
from typing import Any

from django.conf import settings

from lajur.db import connect
from lajur.security import AccessDenied


def open_ledger(company):
    state = Path(settings.LAJUR_STATE_DIR).resolve()
    conn: Any
    if company.storage_backend == "postgresql" or settings.DATABASES["default"]["ENGINE"].endswith(
        "postgresql"
    ):
        if not (state / "postgres-runtime.json").is_file():
            raise AccessDenied("Konfigurasi PostgreSQL perusahaan tidak tersedia; akses ditutup.")
        from lajur.postgres_store import connect_company

        try:
            conn = connect_company(str(company.id), state)
        except Exception as exc:
            raise AccessDenied("Penyimpanan PostgreSQL perusahaan tidak tersedia.") from exc
    else:
        if company.storage_backend != "sqlite_fixture":
            raise AccessDenied("Backend perusahaan tidak valid.")
        path = (state / company.storage_key).resolve()
        if (
            not path.is_relative_to(state)
            or path.suffix != ".sqlite3"
            or not path.is_file()
            or path.name in {"identity.sqlite3", "django-identity.sqlite3"}
        ):
            raise AccessDenied("Penyimpanan perusahaan tidak valid.")
        conn = connect(path)
    try:
        row = conn.execute("SELECT value FROM tenant_metadata WHERE key='company_id'").fetchone()
        if not row or row[0] != str(company.id):
            raise AccessDenied("Identitas penyimpanan perusahaan tidak cocok.")
        from lajur.document_snapshots import sync_company_projection

        from .company_profile_services import projection_payload

        sync_company_projection(conn, projection_payload(company))
    except Exception as exc:
        conn.close()
        if isinstance(exc, AccessDenied):
            raise
        raise AccessDenied("Binding penyimpanan perusahaan tidak tersedia.") from exc
    except BaseException:
        conn.close()
        raise
    return conn
