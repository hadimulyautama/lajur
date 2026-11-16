from __future__ import annotations

import json
import os
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from django_runtime.bootstrap import import_registry
from django_runtime.models import User


class Command(BaseCommand):
    help = "Import synthetic local registry UUID identities and existing password hashes without reading password files."

    def add_arguments(self, parser):
        parser.add_argument(
            "--qa",
            action="store_true",
            help="Only a marker-protected temporary QA workspace; password via environment only.",
        )

    def handle(self, *args, **options):
        state = Path(settings.LAJUR_STATE_DIR).resolve()
        password = None
        if options["qa"]:
            if (
                state == (Path(settings.BASE_DIR) / ".local").resolve()
                or not (state / ".qa-workspace").is_file()
            ):
                raise CommandError("QA bootstrap requires an explicitly marked temporary workspace.")
            password = os.environ.get("LAJUR_QA_PASSWORD", "")
            if not 12 <= len(password) <= 256:
                raise CommandError(
                    "QA password must be provided through LAJUR_QA_PASSWORD, minimum 12 characters."
                )
        result = import_registry(state)
        if password:
            with transaction.atomic():
                for user in User.objects.filter(
                    email__in=["pemilik@demo.local", "lihat@demo.local", "pemilik-timur@demo.local"]
                ):
                    user.set_password(password)
                    user.save(update_fields=["password"])
            result["qa"] = True
        self.stdout.write(json.dumps(result, ensure_ascii=False))
