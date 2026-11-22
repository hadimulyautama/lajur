"""Import only local synthetic registry identities/hashes into native Django models."""

from __future__ import annotations

import json
import uuid
from contextlib import closing
from pathlib import Path

from django.conf import settings
from django.db import transaction
from django.utils.dateparse import parse_datetime

from lajur.tenancy import initialize_registry

from .models import AuditEvent, Company, CompanyRole, Membership, User


def import_registry(directory: Path) -> dict:
    pg = (directory / "postgres-runtime.json").exists()
    if settings.DATABASES["default"]["ENGINE"].endswith("postgresql") and not pg:
        raise ValueError("Konfigurasi domain PostgreSQL wajib tersedia; bootstrap ditutup.")
    registry = initialize_registry(directory, bootstrap=directory / "lajur.sqlite3")
    with closing(registry.connection()) as source, transaction.atomic():
        for person in source.execute("SELECT * FROM users"):
            legacy = str(person["password_hash"])
            if legacy.startswith("scrypt$"):
                legacy = "legacy_" + legacy
            else:
                # Never silently turn an unavailable password into a usable one.
                legacy = "!not-importable"
            User.objects.get_or_create(
                pk=person["id"],
                defaults={
                    "email": person["email"].lower(),
                    "name": person["name"],
                    "password": legacy,
                    "is_active": bool(person["active"]),
                    "date_joined": parse_datetime(person["created_at"]),
                },
            )
        for company in source.execute("SELECT * FROM companies"):
            Company.objects.get_or_create(
                pk=company["id"],
                defaults={
                    "name": company["name"],
                    "storage_key": company["storage_key"],
                    "storage_backend": "postgresql" if pg else "sqlite_fixture",
                    "active": bool(company["active"]),
                    "created_at": parse_datetime(company["created_at"]),
                },
            )
        for role in source.execute("SELECT * FROM company_roles"):
            CompanyRole.objects.get_or_create(
                company_id=role["company_id"],
                name=role["name"],
                defaults={
                    "id": uuid.uuid5(uuid.NAMESPACE_URL, f"lajur-role:{role['company_id']}:{role['name']}"),
                    "base_role": role["base_role"],
                    "permissions": json.loads(role["permissions_json"]),
                },
            )
        for member in source.execute("SELECT * FROM memberships"):
            role = CompanyRole.objects.get(company_id=member["company_id"], name=member["role_name"])
            Membership.objects.get_or_create(
                user_id=member["user_id"],
                company_id=member["company_id"],
                defaults={
                    "id": uuid.uuid5(
                        uuid.NAMESPACE_URL, f"lajur-member:{member['company_id']}:{member['user_id']}"
                    ),
                    "role": role,
                    "active": bool(member["active"]),
                    "created_at": parse_datetime(member["created_at"]),
                },
            )
        AuditEvent.objects.create(
            action="native.bootstrap.synthetic",
            payload={"companies": Company.objects.count(), "real_data": False},
        )
    result = {
        "runtime": "django",
        "identity_storage": "native ORM",
        "companies": [
            {"id": str(x.id), "name": x.name, "storage_key": x.storage_key}
            for x in Company.objects.order_by("name")
        ],
        "users": [{"id": str(x.id), "email": x.email} for x in User.objects.order_by("email")],
    }
    if (directory / "postgres-runtime.json").exists():
        from lajur.postgres_store import ensure_company_imported

        migrations = []
        for company in Company.objects.all():
            source = (directory / company.storage_key).resolve()
            if not source.is_relative_to(directory.resolve()) or not source.is_file():
                raise ValueError("Penyimpanan bootstrap perusahaan tidak valid.")
            migrations.append(ensure_company_imported(source, str(company.id), directory))
            if company.storage_backend != "postgresql":
                company.storage_backend = "postgresql"
                company.save(update_fields=["storage_backend"])
        result["domain_backend"] = "postgresql"
        result["synthetic_domain_bootstrap"] = migrations
        AuditEvent.objects.create(
            action="native.domain_bootstrap.synthetic",
            payload={"companies": len(migrations), "real_data": False},
        )
    else:
        result["domain_backend"] = "sqlite-per-company"
    return result
