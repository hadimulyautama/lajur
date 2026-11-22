"""Resumable local empty-company provisioning; never seeds financial transactions."""

from __future__ import annotations

import fcntl
import hashlib
import json
import os
import re
import uuid
from contextlib import closing
from pathlib import Path

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction

from lajur import accounting as ac
from lajur.db import audit, connect, initialize, now, uid
from lajur.db import transaction as ledger_transaction

from .models import AuditEvent, Company, CompanyCreationRequest, CompanyRole, Membership, User

ACCOUNTS = [
    ("1100", "Bank Operasional", "asset", "bank"),
    ("1200", "Piutang Usaha", "asset", "receivable"),
    ("1500", "Peralatan", "asset", None),
    ("1590", "Akumulasi Penyusutan", "asset", None),
    ("2100", "Utang Usaha", "liability", "payable"),
    ("3100", "Modal Pemilik", "equity", "capital"),
    ("4100", "Pendapatan Jasa", "revenue", "revenue"),
    ("6100", "Beban Operasional", "expense", "expense"),
    ("6200", "Beban Penyusutan", "expense", None),
]


def _empty_ledger(state: Path, company: Company, actor: User) -> Path:
    path = (state / company.storage_key).resolve()
    if not path.is_relative_to(state) or path.name != "ledger.sqlite3":
        raise ValidationError("Penyimpanan perusahaan tidak valid.")
    initialize(path)
    with closing(connect(path)) as conn, ledger_transaction(conn):
        conn.execute("CREATE TABLE IF NOT EXISTS tenant_metadata(key TEXT PRIMARY KEY,value TEXT NOT NULL)")
        binding = conn.execute("SELECT value FROM tenant_metadata WHERE key='company_id'").fetchone()
        existing = conn.execute("SELECT name FROM company WHERE id=1").fetchone()
        if binding:
            if binding[0] != str(company.id) or not existing:
                raise ValidationError("Identitas pembukuan perusahaan tidak cocok.")
            return path
        if existing:
            raise ValidationError("Penyimpanan sudah berisi pembukuan lain.")
        conn.execute("INSERT INTO company VALUES(1,?,'IDR','AVERAGING',NULL,NULL,?)", (company.name, now()))
        conn.execute(
            "INSERT INTO users(id,email,name,password_hash,role,active,created_at) VALUES(?,?,?,'django-auth-only','owner',1,?)",
            (str(actor.id), actor.email, actor.name, actor.date_joined.isoformat()),
        )
        for code, name, kind, role in ACCOUNTS:
            conn.execute(
                "INSERT INTO accounts(id,code,name,kind,system_role,created_at) VALUES(?,?,?,?,?,?)",
                (uid(), code, name, kind, role, now()),
            )
        conn.execute("INSERT INTO tenant_metadata VALUES('company_id',?)", (str(company.id),))
        audit(
            conn,
            str(actor.id),
            "company.initialized.empty",
            "company",
            "1",
            {"synthetic": True, "transactions": 0, "source_imported": False},
        )
    return path


def provision_company(actor: User, name: str, key: str) -> Company:
    name = ac.text(name, "Nama perusahaan", 200)
    if not re.fullmatch(r"[A-Za-z0-9_-]{16,100}", key):
        raise ValidationError("Kunci form tidak valid. Muat ulang daftar perusahaan.")
    request_hash = hashlib.sha256(json.dumps({"name": name}, sort_keys=True).encode()).hexdigest()
    state = Path(settings.LAJUR_STATE_DIR).resolve()
    lock_dir = state / "company-creation-locks"
    lock_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    lock_name = hashlib.sha256((str(actor.pk) + ":" + key).encode()).hexdigest()
    descriptor = os.open(lock_dir / (lock_name + ".lock"), os.O_CREAT | os.O_RDWR, 0o600)
    with os.fdopen(descriptor, "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        with transaction.atomic():
            actor = User.objects.select_for_update().get(pk=actor.pk)
            if not actor.is_active:
                raise ValidationError("Identitas tidak aktif.")
            creation = (
                CompanyCreationRequest.objects.select_for_update()
                .select_related("company")
                .filter(actor=actor, key=key)
                .first()
            )
            if creation:
                if creation.request_hash != request_hash:
                    raise ValidationError("Kunci form telah digunakan untuk nama perusahaan berbeda.")
                if creation.status == "completed":
                    return creation.company
            else:
                backend = (
                    "postgresql"
                    if (state / "postgres-runtime.json").exists()
                    or settings.DATABASES["default"]["ENGINE"].endswith("postgresql")
                    else "sqlite_fixture"
                )
                identifier = uuid.uuid4()
                company = Company.objects.create(
                    id=identifier,
                    name=name,
                    storage_key=f"companies/{identifier}/ledger.sqlite3",
                    storage_backend=backend,
                    active=False,
                )
                creation = CompanyCreationRequest.objects.create(
                    actor=actor, key=key, request_hash=request_hash, company=company
                )
            company = creation.company
        try:
            if company.storage_backend == "postgresql" and not (state / "postgres-runtime.json").is_file():
                raise ValidationError(
                    "Konfigurasi PostgreSQL tidak tersedia; pembuatan dapat dicoba kembali."
                )
            source = _empty_ledger(state, company, actor)
            if company.storage_backend == "postgresql":
                from lajur.postgres_store import ensure_company_imported

                ensure_company_imported(source, str(company.id), state)
            with transaction.atomic():
                creation = CompanyCreationRequest.objects.select_for_update().get(pk=creation.pk)
                for base in ["owner", "accountant", "viewer"]:
                    role, _ = CompanyRole.objects.get_or_create(
                        company=company,
                        name=base,
                        defaults={
                            "base_role": base,
                            "permissions": {"read": ["*"], "write": [] if base == "viewer" else ["*"]},
                        },
                    )
                    if base == "owner":
                        Membership.objects.get_or_create(user=actor, company=company, defaults={"role": role})
                company.active = True
                company.save(update_fields=["active"])
                creation.status = "completed"
                creation.save(update_fields=["status", "updated_at"])
                AuditEvent.objects.create(
                    actor=actor,
                    company=company,
                    action="native.company.created.empty",
                    payload={
                        "request_id": str(creation.id),
                        "financial_transactions": 0,
                        "storage_backend": company.storage_backend,
                    },
                )
            return company
        except Exception as exc:
            CompanyCreationRequest.objects.filter(pk=creation.pk).update(status="failed")
            if isinstance(exc, ValidationError):
                raise
            raise ValidationError(
                "Pembuatan belum selesai. Kirim kembali form yang sama untuk mencoba ulang dengan aman."
            ) from exc
